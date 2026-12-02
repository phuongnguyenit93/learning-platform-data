# Giới hạn thay đổi collection trong khi đang duyệt

> **Collections trong Java · DATA_PROCESSING** — Một pipeline dữ liệu thường bắt đầu bằng `List` bản ghi đầu vào, dùng `Set` để nhận diện trùng, `Map` để tra cứu tham chiếu và một `Map` khác để gom nhóm/tổng hợp. Khi đang duyệt những collection này, việc thêm, xóa hoặc thay phần tử có thể làm bộ duyệt mất tính nhất quán, ném `ConcurrentModificationException`, bỏ qua dữ liệu hoặc tạo tổng hợp sai. **“Concurrent” trong tên exception không đồng nghĩa luôn có nhiều thread**: lỗi có thể xảy ra ngay trong một thread. Bài học giải thích chính xác giới hạn thay đổi collection khi duyệt, cách lựa chọn API an toàn với Java 17, và tác động tới **chuẩn hóa, lọc, biến đổi, join, dedup, aggregate, batch, streaming, xử lý phân tán và kiểm chứng kết quả** trong module **DATA_PROCESSING**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thay đổi cấu trúc collection** với **thay thế giá trị của phần tử** và **thay đổi nội dung đối tượng** đang nằm trong collection.
2. Giải thích vì sao `for-each` sử dụng `Iterator`, tại sao xóa/thêm phần tử trực tiếp trong lúc duyệt thường làm iterator `fail-fast`, và vì sao cơ chế này **không phải bảo đảm phát hiện mọi lỗi**.
3. Sử dụng đúng `Iterator.remove()`, `ListIterator.remove()/set()/add()` và `Collection.removeIf()`; xác định thời điểm phải chuyển sang **lọc tạo collection mới**.
4. Biết giới hạn của `List.replaceAll()`, `Map.Entry.setValue()`, các view `keySet()/values()/entrySet()` và `subList()`.
5. Tuân thủ yêu cầu **non-interference**, **stateless behavior** của Stream API, đặc biệt khi dùng `stream()`, `parallelStream()`, `forEach()`, `peek()` và collector.
6. Phân biệt collection **không sửa được**, **view chỉ đọc**, **snapshot**, **collection đồng bộ hóa** và **concurrent collection**; tránh nhầm “không bị exception” với “dữ liệu nhất quán”.
7. Viết chương trình Java 17 xử lý dữ liệu nguồn gồm invalid, duplicate, filtered, unmatched, join và group mà **không sửa collection đang được duyệt trái hợp đồng**.
8. Thiết kế state của batch, micro-batch, streaming và distributed pipeline sao cho cập nhật/xóa bản ghi, retraction, checkpoint, retry và publication không phá bất biến.
9. Thiết lập phép kiểm thử chứng minh **bao phủ đầu vào, kết quả lọc, đếm trùng, nhóm, số tiền, cấu trúc collection và tình huống concurrency**.
10. Chọn giải pháp theo nhu cầu: **lọc tại chỗ**, **tạo collection mới**, **snapshot trước khi duyệt**, **lock trong phạm vi ngắn** hay **cấu trúc dữ liệu concurrent**.

## 2. Tình huống mở đầu: muốn xóa dòng không hợp lệ khỏi danh sách

Giả sử một stage nhận:

```java
List<String> eventIds = new ArrayList<>(
    List.of("E01", "INVALID", "E02", "E03")
);
```

Một cách viết dễ mắc lỗi:

```java
// SAI: đang duyệt bằng Iterator ẩn nhưng xóa qua List.
for (String id : eventIds) {
    if ("INVALID".equals(id)) {
        eventIds.remove(id);
    }
}
```

Cú pháp `for (String id : eventIds)` tương đương về ý tưởng với:

```java
Iterator<String> iterator = eventIds.iterator();
while (iterator.hasNext()) {
    String id = iterator.next();
    // body ...
}
```

Khi gọi `eventIds.remove(id)`, chương trình thay đổi cấu trúc của `ArrayList` **ngoài con đường kiểm soát của iterator đang hoạt động**. Lần gọi tiếp theo của iterator có thể phát hiện collection bị thay đổi và ném `ConcurrentModificationException`.

**Điểm quan trọng:** không dựa vào việc exception **chắc chắn** được ném. Hành vi phát hiện là cơ chế **best-effort**; ví dụ nào tình cờ không ném exception vẫn là thiết kế không an toàn. Nó có thể kết thúc vòng lặp sớm, duyệt thiếu phần tử hoặc gây lỗi khi dữ liệu/triển khai thay đổi.

### 2.1. Hai cách sửa nhanh

**Nếu chủ đích là xóa trực tiếp trong collection đang giữ:**

```java
eventIds.removeIf("INVALID"::equals);
```

**Nếu muốn giữ bản gốc để kiểm toán và dùng danh sách mới:**

```java
List<String> validIds = eventIds.stream()
    .filter(id -> !"INVALID".equals(id))
    .toList();
```

Trong Java 17, `Stream.toList()` trả về danh sách **không hỗ trợ thao tác sửa cấu trúc**, rất phù hợp để truyền kết quả rõ ràng qua stage. Nếu cần danh sách mutable, tạo rõ:

```java
List<String> mutable = new ArrayList<>(validIds);
```

Hai phương án đều đúng trong phạm vi thích hợp nhưng **không tương đương về side effect**: `removeIf` thay đổi list gốc, còn `filter(...).toList()` không thay đổi list nguồn.

## 3. Điều gì được tính là thay đổi cấu trúc?

Với nhiều triển khai như `ArrayList`, thay đổi cấu trúc (*structural modification*) là thay đổi có khả năng ảnh hưởng cách iterator đi qua cấu trúc, đặc biệt **thêm/xóa phần tử** hoặc thay đổi kích thước.

| Thao tác | Ví dụ | Thường là structural đối với `ArrayList`? | Khi đang duyệt |
|---|---|---|---|
| Thêm phần tử | `list.add(x)` | **Có** | Không gọi trực tiếp ngoài iterator |
| Xóa theo phần tử/chỉ số | `list.remove(x)` | **Có** | Dùng iterator/removeIf hoặc cách khác phù hợp |
| Xóa hết | `list.clear()` | **Có nếu thay đổi nội dung** | Không dùng trong một vòng duyệt đang hoạt động |
| Thay phần tử tại chỉ số | `list.set(i,x)` | **Không**, trong `ArrayList` | Không làm thay đổi kích thước, nhưng vẫn cần xem semantics |
| Thay trường của object | `order.setAmount(...)` | Collection có thể không đổi cấu trúc | Vẫn là side effect, dễ làm hỏng state |
| Đổi thứ tự | `Collections.sort(list)` | Không nhất thiết đổi kích thước | Không được giả định iterator đang duyệt sẽ nhất quán |
| Thêm/xóa qua `ListIterator` | `it.add(x)`, `it.remove()` | Có nhưng do iterator quản lý | Được hỗ trợ theo hợp đồng của list/iterator |
| Thay qua `ListIterator` | `it.set(x)` | Không đổi kích thước | Được hỗ trợ khi đã `next()/previous()` đúng |
| Thay giá trị map | `entry.setValue(v)` | Không đổi số key ở `HashMap` | Có thể hợp lệ nếu entry/map hỗ trợ |
| Thêm/xóa key map | `map.put(newKey,v)`, `map.remove(k)` | **Có** đối với `HashMap` | Tránh khi đang duyệt view của cùng map |

**Không suy diễn quy tắc của `ArrayList` cho mọi `Collection`.** `LinkedList`, `HashSet`, `HashMap`, các collection immutable, synchronized hoặc concurrent có hợp đồng iterator và thao tác sửa khác nhau. Hãy đọc API của loại thật đang sử dụng.

### 3.1. Thay giá trị phần tử vẫn có thể phá nghĩa nghiệp vụ

```java
// List không đổi kích thước nhưng object bên trong có thể đổi.
// Nếu Order là mutable, hành vi này có thể gây sai khi aggregate.
for (Order order : orders) {
    order.setAmount(order.getAmount().add(fee));
}
```

Không có `ConcurrentModificationException` **không chứng minh** kết quả đúng. Nếu một stream hoặc worker khác đang đọc `amount` đồng thời, nó có thể thấy dữ liệu trước hoặc sau sửa. Nếu object là key của `HashMap`/`HashSet` và các trường dùng trong `equals/hashCode` bị sửa, việc tra cứu hoặc dedup sau đó có thể hỏng.

**Khuyến nghị cho pipeline:** ưu tiên `record`/value object bất biến và tạo bản ghi mới khi normalize/enrich, thay vì đổi object được nhiều stage dùng chung.

### 3.2. Fail-fast là cơ chế cảnh báo, không phải lock

Nhiều iterator của `ArrayList`, `HashMap` và `HashSet` được thiết kế **fail-fast**, thường theo cơ chế đếm thay đổi cấu trúc. Tuy nhiên:

- Exception có thể xuất hiện chỉ với **một thread**.
- Exception có thể **không xuất hiện** trong mọi lịch thực thi.
- Cơ chế fail-fast **không đảm bảo an toàn thread** hoặc an toàn dữ liệu.
- `try/catch (ConcurrentModificationException)` rồi tiếp tục không phải giải pháp correctness.
- Không được viết thuật toán mà “nếu iterator không báo lỗi thì input chắc chắn nhất quán”.

## 4. Dùng `Iterator.remove()` khi cần xóa ngay lúc duyệt

`Iterator.remove()` xóa **phần tử cuối cùng được trả về bởi `next()`**, theo đúng cơ chế của iterator. Đây là cách chuẩn cho nhiều mutable collection.

```java
List<String> ids = new ArrayList<>(
    List.of("E01", "DROP", "E02", "DROP", "E03")
);

Iterator<String> iterator = ids.iterator();
while (iterator.hasNext()) {
    String id = iterator.next();
    if ("DROP".equals(id)) {
        iterator.remove();
    }
}
System.out.println(ids);
// [E01, E02, E03]
```

### 4.1. Các quy tắc không được quên

1. Phải gọi `next()` (hoặc phương thức trả về phần tử phù hợp của iterator chuyên biệt) trước khi gọi `remove()`.
2. Với `Iterator` thông thường, chỉ được gọi `remove()` **một lần cho mỗi lần `next()`**.
3. Gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp thường gây `IllegalStateException` nếu thao tác được hỗ trợ.
4. Không phải mọi iterator cho phép remove. Một iterator trên immutable list hoặc snapshot của `CopyOnWriteArrayList` có thể ném `UnsupportedOperationException`.
5. Nếu **thread/iterator khác** đồng thời sửa collection, việc bạn dùng `Iterator.remove()` của iterator hiện tại **không làm toàn bộ collection tự động thread-safe**.
6. Iterator đã tạo trước đó ở nơi khác có thể trở nên không hợp lệ sau thao tác xóa này.

### 4.2. Khi nào phù hợp?

`Iterator.remove()` hữu ích khi:

- Bạn đã có vòng lặp và muốn xóa vài phần tử trong một mutable collection.
- Quyết định xóa phụ thuộc vào kiểm tra phức tạp hoặc cần ghi lý do từng dòng.
- Bạn cần thao tác tuần tự, đơn luồng, với một collection thuộc quyền sở hữu của stage hiện tại.

**Không** dùng xóa tại chỗ nếu nguồn còn được dùng cho audit, replay, đối soát hoặc một stage khác đang đọc.

## 5. `ListIterator` khi cần thêm, xóa hoặc thay thế có điều khiển

`ListIterator` mở rộng `Iterator` cho `List`, cho phép di chuyển hai chiều và hỗ trợ:

- `remove()`: xóa phần tử cuối được trả về theo hợp đồng.
- `set(x)`: thay phần tử cuối được trả về bởi `next()/previous()`.
- `add(x)`: chèn phần tử tại vị trí con trỏ hiện tại của iterator.

Ví dụ:

```java
List<String> stages = new ArrayList<>(
    List.of("parse", "join")
);

ListIterator<String> it = stages.listIterator();
while (it.hasNext()) {
    String stage = it.next();
    if ("parse".equals(stage)) {
        it.set("normalize");
        it.add("validate");
    }
}

System.out.println(stages);
// [normalize, validate, join]
```

Sau `next()` nhận `"parse"`:

1. `set("normalize")` thay phần tử vừa được duyệt.
2. `add("validate")` chèn phần tử sau vị trí đã duyệt, trước `"join"`.
3. Lần `next()` tiếp theo đi tới `"join"` theo vị trí con trỏ sau `add()`; không tự quay lại phần tử vừa thêm.

### 5.1. Ràng buộc trạng thái của `ListIterator`

- `set()` chỉ hợp lệ sau `next()/previous()` phù hợp và khi chưa có thao tác `remove()/add()` làm mất trạng thái tham chiếu gần nhất.
- `add()` không cần đã gọi `next()`, nhưng chỉ dùng được nếu list hỗ trợ thao tác thêm.
- `set()` và `add()` vẫn thay đổi dữ liệu gốc; không phù hợp nếu bạn muốn pipeline **thuần hàm**.
- `List.of(...)` trả list không sửa được, do đó `ListIterator.set/add/remove` sẽ không thể dùng như với `ArrayList`.
- Thêm/xóa có thể làm một **iterator khác** trên cùng list bị fail-fast.

### 5.2. Khi nào tránh `ListIterator`?

Nếu một bản ghi đầu vào có thể tạo **0, 1 hoặc nhiều bản ghi đầu ra** (*flatMap*), dùng cấu trúc dữ liệu mới thường dễ kiểm chứng hơn:

```java
List<OutputRow> expanded = source.stream()
    .flatMap(row -> transformToMany(row).stream())
    .toList();
```

`OutputRow` và `transformToMany` là tên minh họa. Trong pipeline join và normalize, tạo output mới thể hiện rõ **fan-out**, trong khi chèn vào list đang duyệt dễ tạo nguy cơ xử lý lại chính phần tử mới chèn hoặc phát sinh vòng lặp không dừng nếu điều kiện không được quản lý.

## 6. `removeIf()`, `replaceAll()` và cách lọc bằng collection mới

### 6.1. `removeIf`: xóa tại chỗ theo predicate

```java
List<String> ids = new ArrayList<>(
    List.of("E01", "DROP", "E02", "DROP", "E03")
);
ids.removeIf("DROP"::equals);
System.out.println(ids);
// [E01, E02, E03]
```

Đây là lựa chọn gọn để loại hàng loạt phần tử **nếu được phép thay đổi list gốc**. Hàm predicate nên **không tự sửa chính list đó**, không thực hiện I/O bất thường và không phụ thuộc state thay đổi không kiểm soát.

**Lưu ý:** `removeIf` không biến một `List.of(...)` thành mutable; nếu cần xóa phần tử, tạo `new ArrayList<>(original)`. Hành vi từ chối thao tác trên collection không sửa được phụ thuộc hợp đồng triển khai và tình huống predicate; đừng dựa vào ngoại lệ cụ thể như một cơ chế kiểm tra dữ liệu.

### 6.2. `replaceAll`: thay từng giá trị, không đổi kích thước

```java
List<String> statuses = new ArrayList<>(
    List.of(" paid ", " cancelled ")
);
statuses.replaceAll(s ->
    s.strip().toUpperCase(Locale.ROOT)
);
System.out.println(statuses);
// [PAID, CANCELLED]
```

`replaceAll` thích hợp khi **mỗi input tương ứng đúng một output** cùng số lượng phần tử, và stage sở hữu list mutable đó. Hàm `UnaryOperator` không được cố ý thêm/xóa phần tử khỏi chính list trong lúc `replaceAll` duyệt.

Trong xử lý dữ liệu, thường tốt hơn là tạo một list kết quả kiểu mới:

```java
List<String> normalized = rawStatuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
```

Không sửa bản gốc giúp lưu nguyên raw data để đối soát, debug và replay.

### 6.3. Hai bước “xác định rồi áp dụng”

Nếu điều kiện xóa phức tạp, có thể lấy **tập định danh cần xóa** trước, sau đó sửa collection trong **giai đoạn khác**.

```java
Set<String> expiredIds = sessions.entrySet().stream()
    .filter(e -> e.getValue().expired())
    .map(Map.Entry::getKey)
    .collect(Collectors.toSet());

// Sau khi duyệt/thu thập xong:
expiredIds.forEach(sessions::remove);
```

`sessions` và kiểu value có phương thức `expired()` ở đây là dữ liệu minh họa. Phương pháp này tránh vừa **traverse cùng map** vừa trực tiếp `remove` trong vòng lặp, nhưng nếu có **writer đồng thời**, trạng thái có thể đổi giữa hai giai đoạn. Khi phải bảo đảm xóa có điều kiện theo version, dùng lock/transaction/atomic `computeIfPresent` tương ứng, không giả định hai bước tự động là giao dịch.

### 6.4. Lọc mới thay vì xóa tại chỗ

```java
List<Order> accepted = source.stream()
    .filter(this::isAccepted)
    .toList();
```

Cách tạo list mới có lợi khi:

- Cần giữ dữ liệu đầu vào và phân loại các dòng bị loại.
- Stage khác có thể đồng thời đọc nguồn.
- Muốn so input/output để phát hiện mất bản ghi.
- Muốn state immutable, dễ checkpoint và retry.
- Pipeline phân tán cần sự kiện có danh tính/lineage rõ ràng.

**`filter` không xóa khỏi source.** Đây là khác biệt ngữ nghĩa quan trọng, không chỉ khác cú pháp.

## 7. Khi đang duyệt `Map` hoặc `Set`

### 7.1. Không thêm/xóa khóa trực tiếp trong vòng `entrySet`

```java
Map<String, Integer> counts = new HashMap<>();
counts.put("P0", 3);
counts.put("P1", 0);
counts.put("P2", 5);

// SAI: xóa key trực tiếp khỏi HashMap khi đang duyệt entrySet.
for (Map.Entry<String, Integer> e : counts.entrySet()) {
    if (e.getValue() == 0) {
        counts.remove(e.getKey());
    }
}
```

`entrySet()`, `keySet()`, `values()` của nhiều `Map` là **view được liên kết với map nguồn**. Xóa qua `counts.remove(...)` trong khi iterator của view còn hoạt động có thể làm iterator fail-fast.

**Đúng khi map mutable và iterator hỗ trợ:**

```java
Iterator<Map.Entry<String, Integer>> it =
    counts.entrySet().iterator();
while (it.hasNext()) {
    if (it.next().getValue() == 0) {
        it.remove();
    }
}
```

**Hoặc đơn giản khi mục tiêu chỉ là loại các entry:**

```java
counts.entrySet().removeIf(e -> e.getValue() == 0);
```

Việc `removeIf` hoạt động phụ thuộc collection/view thật có hỗ trợ thao tác sửa hay không.

### 7.2. `Map.Entry.setValue` không phải thêm/xóa key

```java
Map<String, Integer> quota = new LinkedHashMap<>();
quota.put("P0", 1);
quota.put("P1", 2);

for (Map.Entry<String, Integer> e : quota.entrySet()) {
    e.setValue(e.getValue() * 10);
}
System.out.println(quota);
// {P0=10, P1=20}
```

Với `LinkedHashMap` mutable, `setValue` cập nhật **giá trị của key hiện có** mà không đổi số key. Tuy nhiên:

- Không phải mọi map hoặc entry cho phép `setValue`; ví dụ entry trên map immutable có thể không hỗ trợ.
- Cập nhật value trong khi **một thread khác đọc** chưa làm thao tác ấy an toàn đồng thời.
- Không thay đổi **chính key** được dùng để hash/so sánh trong khi key đang nằm trong map.
- Không dùng `map.put(newKey,...)` bên trong vòng duyệt và suy rằng vì đã dùng `entrySet` nên an toàn.

### 7.3. `Map.forEach` cũng có hợp đồng riêng

```java
// Không nên thêm/xóa key của chính HashMap trong action:
map.forEach((key, value) -> {
    if (shouldDrop(key, value)) {
        map.remove(key);
    }
});
```

`forEach` không phải một “vòng lặp đặc biệt cho phép sửa mọi thứ”. Với `HashMap`, thay đổi cấu trúc trong action có thể gây lỗi fail-fast; với concurrent map, hành vi duyệt khác, nhưng vẫn cần xác định tập kết quả mong muốn.

### 7.4. `HashSet` và cấu trúc khóa

`HashSet` dùng ngữ nghĩa tập hợp; khi xóa phần tử đang duyệt, dùng iterator của set hoặc `removeIf` tương ứng. **Không sửa trường tham gia `equals/hashCode` của phần tử mutable khi nó đã nằm trong set.**

Ví dụ nguy hiểm:

```java
// Giả sử MutableKey.hashCode() phụ thuộc trường id:
Set<MutableKey> keys = new HashSet<>();
MutableKey key = new MutableKey("E01");
keys.add(key);
key.setId("E02");  // có thể làm sai việc contains/remove về sau
```

Đây không nhất thiết là structural modification của `HashSet`, nhưng làm **bất biến hash** bị phá. Đối với dedup, dùng khóa bất biến như `String` hoặc `record EventKey(String source,String eventId)`.

## 8. `subList`, backed view và vòng đời của dữ liệu nguồn

`List.subList(from,to)` thường tạo **view có liên kết với list gốc**, không phải một snapshot độc lập.

```java
List<String> all = new ArrayList<>(
    List.of("E01", "E02", "E03", "E04")
);
List<String> page = all.subList(1, 3);
// page nhìn thấy [E02, E03] trong phạm vi của all.
```

Nếu bạn thay đổi cấu trúc `all` ở ngoài `page`, hành vi tiếp theo của `page` có thể **không được xác định theo hợp đồng**, thường có thể ném `ConcurrentModificationException`. Không xem `subList` như một bản copy độc lập.

**Muốn có snapshot của một đoạn:**

```java
List<String> pageSnapshot =
    List.copyOf(all.subList(1, 3));
```

Với dữ liệu có thể bị sửa trong lúc copy, bản copy này **không tự mang tính nguyên tử**; phải có cơ chế đồng bộ hoặc dữ liệu nguồn bất biến.

### 8.1. Các view của map liên kết với map gốc

`map.keySet()` và `map.values()` có thể thay đổi khi map gốc thay đổi. Một bản lưu vào biến:

```java
Set<String> keys = map.keySet();
```

không phải một snapshot ổn định nếu map tiếp tục được cập nhật. Nếu cần tập key cố định tại thời điểm xử lý:

```java
Set<String> keysSnapshot = Set.copyOf(map.keySet());
```

Tuy nhiên `Set.copyOf` có ngữ nghĩa tập hợp, không đảm bảo giữ thứ tự iteration. Nếu đầu ra cần sắp xếp ổn định, dùng `new TreeSet<>(map.keySet())` với comparator thích hợp hoặc sort trước khi publish.

### 8.2. Immutable collection không đồng nghĩa deep immutability

`List.of(...)`, `List.copyOf(...)` và kết quả `Stream.toList()` không hỗ trợ sửa cấu trúc qua các API thông thường. Nhưng nếu phần tử là đối tượng mutable, chính đối tượng đó **vẫn có thể đổi giá trị**.

```java
record Holder(List<String> items) { }

List<String> mutableItems = new ArrayList<>(
    List.of("E01")
);
Holder holder = new Holder(mutableItems);
mutableItems.add("E02");

// holder.items() vẫn thấy [E01, E02] vì record giữ tham chiếu.
```

Muốn record giữ snapshot phần tử, tạo copy trong constructor:

```java
record Holder(List<String> items) {
    Holder {
        items = List.copyOf(items);
    }
}
```

Ngay cả cách này vẫn là **shallow copy** với phần tử object mutable. Đối với pipeline, nên dùng immutable record cho từng bản ghi và snapshot danh sách khi chuyển quyền sở hữu.

## 9. Stream API: yêu cầu non-interference và stateless

Stream API có thể duyệt source một lần, theo chuỗi thao tác như:

```java
List<NormalizedOrder> normalized = rawOrders.stream()
    .map(this::normalize)
    .filter(this::valid)
    .toList();
```

Với nhiều nguồn stream **không được thiết kế cho thay đổi đồng thời**, behavioral parameter của stream (`map`, `filter`, `peek`, `forEach`...) cần **không can thiệp vào source** (*non-interfering*) và thường **không giữ state thay đổi** (*stateless*).

### 9.1. Ví dụ vi phạm non-interference

```java
// SAI: filter sửa chính source đang được stream duyệt.
List<String> ids = new ArrayList<>(
    List.of("E01", "DROP", "E02")
);
List<String> result = ids.stream()
    .filter(id -> {
        if ("DROP".equals(id)) {
            ids.remove(id); // can thiệp vào source stream
        }
        return true;
    })
    .toList();
```

Không bảo đảm rằng lỗi sẽ được phát hiện rõ; vấn đề gốc là code phụ thuộc vào việc **thay đổi nguồn trong lúc pipeline đang sử dụng nguồn ấy**.

**Đúng:**

```java
List<String> result = ids.stream()
    .filter(id -> !"DROP".equals(id))
    .toList();
```

Nếu ý định là xóa khỏi `ids`, hãy hoàn thành traversal rồi gọi `ids.removeIf(...)` trong một giai đoạn riêng.

### 9.2. Side effect trong `peek` không phải thiết kế dữ liệu đầu ra

```java
List<String> accepted = new ArrayList<>();

// SAI, đặc biệt nguy hiểm với parallelStream:
source.parallelStream()
    .filter(this::isValid)
    .peek(accepted::add)
    .count();
```

Vấn đề:

- `ArrayList.add` không an toàn khi nhiều thread cùng gọi.
- `peek` vốn phù hợp cho quan sát/debug, **không** nên quyết định correctness của pipeline.
- Một số phép tối ưu stream có thể làm các thao tác trung gian không được thực hiện theo cách bạn tưởng (chẳng hạn đếm trên một số nguồn đã biết kích thước và không đổi kết quả cardinality).
- Thứ tự tác dụng phụ và lịch thực thi có thể thay đổi.

**Đúng:**

```java
List<String> accepted = source.parallelStream()
    .filter(this::isValid)
    .toList();
```

Framework chịu trách nhiệm tạo/ghép kết quả của terminal operation. Nếu cần tổng hợp dữ liệu, dùng `collect`/`reduce` với accumulator/combiner đúng hợp đồng, không tự thêm vào shared `ArrayList` từ mỗi thread.

### 9.3. Biến đếm mutable trong lambda

```java
// KHÔNG AN TOÀN với parallel stream:
int[] counter = {0};
source.parallelStream().forEach(x -> counter[0]++);
```

`counter[0]++` gồm đọc, tăng và ghi, **không phải phép cập nhật atomic**. Ngay cả khi dùng `AtomicInteger`, tạo side effect liên tục có thể làm pipeline khó tái lập, gây contention, và không sửa được các vấn đề về grain, dedup và join.

**Đúng cho đếm phần tử:**

```java
long count = source.parallelStream()
    .filter(this::isValid)
    .count();
```

**Đúng cho gom nhóm:**

```java
Map<String, Long> byRegion =
    source.parallelStream()
        .filter(this::isValid)
        .collect(Collectors.groupingBy(
            this::regionOf,
            Collectors.counting()
        ));
```

Với phép tổng hợp song song, phải xác định accumulator/combiner không làm sai nghĩa nghiệp vụ. Ví dụ `AVG` cần ghép `(sum,count)`, không lấy trung bình các average từng partition nếu số bản ghi khác nhau.

### 9.4. `Stream.toList()` trong Java 17

`Stream.toList()` (có từ Java 16) trả về `List` **không sửa được** bằng `add/remove/set`. Điều này hữu ích để khóa kết quả stage sau khi transform.

```java
List<String> normalized = raw.stream()
    .map(String::strip)
    .toList();

// normalized.add("E03"); // UnsupportedOperationException
List<String> working = new ArrayList<>(normalized);
working.removeIf(String::isBlank);
```

Ngược lại, đừng dựa vào `Collectors.toList()` luôn trả đúng `ArrayList` mutable: API không hứa cụ thể loại list, khả năng sửa hay thread-safety. Khi cần mutable list rõ ràng, dùng:

```java
List<String> working = raw.stream()
    .map(String::strip)
    .collect(Collectors.toCollection(ArrayList::new));
```

### 9.5. Java Stream khác hệ thống xử lý sự kiện streaming

`java.util.stream.Stream` là API xử lý một nguồn phần tử trong JVM, thường hữu hạn. Nó **không tự có** checkpoint, broker offset, event-time watermark, distributed state hay cơ chế retry/ack.

Một hệ thống xử lý luồng liên tục có thể dùng Java Collections **bên trong operator**, nhưng vẫn phải tự hoặc nhờ engine quản lý:

- Snapshot/keyed state.
- Thứ tự và thời gian event.
- Checkpoint, source progress và sink commit.
- Idempotency khi replay.
- Backpressure và trạng thái worker khi failover.

Vì vậy quy tắc “không sửa collection lúc stream đang duyệt” chỉ là **một phần** của tính đúng data pipeline, không phải toàn bộ bảo đảm xử lý streaming.

## 10. Concurrent collection: không ném CME vẫn có thể đọc không nhất quán

### 10.1. `Collections.synchronizedList` và iteration

`Collections.synchronizedList` cung cấp wrapper đồng bộ cho những thao tác được hỗ trợ. Tuy nhiên **duyệt bằng iterator vẫn cần đồng bộ ngoài** theo đúng monitor của wrapper:

```java
List<String> shared = Collections.synchronizedList(
    new ArrayList<>()
);

shared.add("E01");
shared.add("E02");

synchronized (shared) {
    for (String id : shared) {
        process(id);
    }
}
```

Điều kiện: mọi writer phải dùng **đúng wrapper/quy tắc đồng bộ**, không sửa list nền qua tham chiếu ngoài. Khóa bao trọn một lời gọi network chậm có thể gây nghẽn; nếu không cần giữ khóa trong lúc xử lý, **chụp snapshot ngắn**:

```java
List<String> snapshot;
synchronized (shared) {
    snapshot = List.copyOf(shared);
}
snapshot.forEach(this::process);
```

`process` ở hai ví dụ là phương thức nghiệp vụ minh họa. Snapshot không cập nhật các phần tử được thêm sau thời điểm copy; điều đó là **có chủ đích**, phải phù hợp semantics của stage. Với phần tử mutable, cần copy sâu hoặc dữ liệu bất biến.

### 10.2. `ConcurrentHashMap` và iterator weakly consistent

`ConcurrentHashMap` hỗ trợ truy cập đồng thời theo hợp đồng. Iterator của view thường **weakly consistent**, không theo kiểu fail-fast thông thường.

```java
ConcurrentHashMap<String, Long> counts =
    new ConcurrentHashMap<>();
counts.put("Bắc", 10L);

for (Map.Entry<String, Long> e : counts.entrySet()) {
    // Thread khác có thể đang put/remove.
    // Không có bảo đảm đây là một snapshot nguyên tử toàn map.
    observe(e);
}
```

`observe` là hàm minh họa.

Điều **không được suy ra**:

- Không ném `ConcurrentModificationException` ≠ snapshot nhất quán.
- Một iterator có thể thấy **một phần** cập nhật đang diễn ra, không nhất thiết toàn bộ hoặc theo thứ tự thời gian nghiệp vụ.
- Tổng hợp `counts.values().stream().mapToLong(...).sum()` trong lúc writer cập nhật có thể không tương ứng với **một thời điểm logic** của toàn map.
- Concurrent map không tự đem lại exactly-once, transaction giữa các key, event-time ordering hay idempotency bền vững.

Để tạo báo cáo có thể đối soát, cần **mốc snapshot/checkpoint**, khóa/giao thức publication hoặc mô hình state có version; không chỉ đổi `HashMap` thành `ConcurrentHashMap`.

### 10.3. Dùng atomic update đúng grain

Một cách hợp lý để cộng số lần theo key trong map concurrent:

```java
ConcurrentHashMap<String, Long> eventCounts =
    new ConcurrentHashMap<>();

eventCounts.merge("Bắc", 1L, Long::sum);
```

`merge` giúp cập nhật theo **một key** mà không thực hiện read-then-write thủ công thiếu đồng bộ. Nhưng:

- Một event bị redeliver vẫn có thể `merge` hai lần nếu không có **eventId dedup**.
- Hai group keys cần thay đổi nguyên tử cùng nhau (chẳng hạn retraction chuyển vùng) không được giải quyết chỉ bởi hai lần `merge` riêng.
- Remapping function phải tuân theo hợp đồng của concurrent map, không tự cập nhật cùng map theo cách đệ quy/phụ thuộc để tránh lỗi hoặc deadlock/contension.
- Trạng thái RAM không bền vững sau restart.

### 10.4. `CopyOnWriteArrayList`: snapshot iterator

`CopyOnWriteArrayList` tạo bản copy mảng nền khi có thao tác sửa nhất định; iterator làm việc trên **snapshot tại thời điểm được tạo**.

```java
CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>(List.of("A", "B"));

Iterator<String> it = listeners.iterator();
listeners.add("C");

List<String> observed = new ArrayList<>();
it.forEachRemaining(observed::add);

System.out.println(observed); // [A, B]
System.out.println(listeners); // [A, B, C]
```

Không có CME thông thường ở iterator snapshot, nhưng:

- Iterator cũ **không** thấy phần tử mới C.
- `Iterator.remove()` trên iterator của `CopyOnWriteArrayList` **không hỗ trợ**.
- Chi phí copy khiến cấu trúc này thường phù hợp với **đọc nhiều, sửa ít**, ví dụ danh sách cấu hình/listener; không phù hợp để cập nhật liên tục hàng triệu event hoặc window state.

### 10.5. Khi cần snapshot nhất quán đa key

Đọc một `ConcurrentHashMap` sang `new HashMap<>(...)` trong lúc các writer vẫn cập nhật **không tự biến kết quả thành một snapshot tuyến tính tại một thời điểm**. Nếu report phải bảo đảm tất cả group/count/sum thuộc cùng một mốc, sử dụng một trong các hướng:

- Lock hoặc read/write lock bảo vệ **toàn bộ bất biến liên quan**, copy nhanh rồi thả khóa.
- Double-buffer và **atomic swap** state bất biến.
- State backend checkpoint nhất quán của streaming engine.
- Database transaction với isolation phù hợp.
- Versioned snapshot/MVCC và công bố generation sau reconciliation.

Chọn theo latency/throughput, semantics nghiệp vụ và khả năng mở rộng; không có một collection Java “tự làm hết” mọi bài toán distributed consistency.

## 11. Duyệt nhiều collection có liên quan: vấn đề lớn hơn CME

### 11.1. Join tham chiếu khi dữ liệu bị cập nhật giữa chừng

Giả sử enrich sự kiện thanh toán:

```java
Map<String, String> customerRegion = new HashMap<>();
customerRegion.put("C01", "Bắc");
customerRegion.put("C02", "Nam");
```

Nếu stage khác sửa `C01 → "Nam"` khi batch đang chạy, nửa batch có thể dùng reference cũ, nửa sau dùng reference mới. Không cần CME mới xảy ra lỗi: `HashMap.put` thay giá trị key hiện có có thể không đổi cấu trúc, nhưng kết quả join **không nhất quán**.

Giải pháp:

- Dùng **reference snapshot bất biến** cho toàn batch/generation.
- Với dữ liệu thay đổi theo thời gian, dùng **temporal join** theo hiệu lực `[validFrom,validTo)` hoặc reference version trong hợp đồng.
- Khi cập nhật reference snapshot, build/công bố generation mới hoặc áp dụng correction với lineage.
- Đừng gán region mặc định để che lookup thiếu dữ liệu.

### 11.2. Dedup state khi input có bản cập nhật

`Set<String> seenIds` giúp nhận diện eventId đã thấy trong RAM, nhưng:

- Nếu cùng eventId xuất hiện ở hai partition, cần dedup ở phạm vi global phù hợp.
- Nếu same ID nhưng payload khác, phải phát hiện **CONFLICT**, không âm thầm bỏ.
- Nếu xử lý song song, `HashSet.add` không an toàn khi nhiều thread gọi đồng thời.
- Nếu streaming replay sau crash, `seenIds` chỉ trong RAM có thể mất; cần checkpoint/unique constraint/idempotency.
- Nếu key TTL ngắn hơn cửa sổ replay, bản cũ có thể bị tính lại.
- Nếu dữ liệu là update của cùng `orderId`, distinct eventId **không** giải quyết chọn business version và rút đóng góp cũ.

Một concurrent set có thể giúp một thao tác `add` atomic trong JVM, nhưng không tự chứng minh nguồn, output và checkpoint đạt exactly-once.

### 11.3. Aggregate khi sửa cùng `Map` đang duyệt

Sai hướng:

```java
for (Map.Entry<GroupKey, Totals> e : totals.entrySet()) {
    // Có thể tạo group mới khi đang duyệt chính totals.
    totals.put(computeNewKey(e.getKey()), e.getValue());
}
```

Nếu thêm key mới, iterator của map có thể fail-fast. Nếu chỉ ghi đè key cũ, phép tính vẫn có thể không xác định do thay đổi giá trị trong lúc xử lý. Nên tách hai giai đoạn:

```java
Map<GroupKey, Totals> next = new HashMap<>();
for (Map.Entry<GroupKey, Totals> e : totals.entrySet()) {
    GroupKey key = computeNewKey(e.getKey());
    next.merge(key, e.getValue(), Totals::merge);
}
// Xác minh và thay cả state sau khi duyệt xong.
```

`GroupKey`, `Totals` và `computeNewKey` là các kiểu/hàm minh họa. Nếu các nhóm mới có thể hội tụ, `merge` cần phép kết hợp đúng; đối với tiền, tránh `double` khi cần chính xác.

### 11.4. Queue/buffer dùng chung không phải list tùy ý

Trong streaming worker có nhiều thread, nếu cần luồng producer→consumer, nên dùng abstraction đúng như `BlockingQueue` với capacity, backpressure, cancellation và chính sách ack. Việc liên tục duyệt và xóa từ một `ArrayList` dùng chung bằng index rất dễ tạo race và chi phí O(n) cho dịch chuyển phần tử.

**Thread-safe queue cũng không bảo đảm source ACK và sink commit nhất quán**; đó là một hợp đồng khác ở tầng dữ liệu.

## 12. Chương trình Java 17: xử lý pipeline mà không can thiệp collection nguồn

Chương trình dưới đây độc lập, dùng Java 17 tiêu chuẩn. Nó gồm:

1. Minh họa ba kiểu cập nhật an toàn của collection mutable: `Iterator.remove`, `removeIf`, `ListIterator.set/add` và `Map.Entry.setValue`.
2. Khai báo source bằng `List.of` để **không thể xóa raw event một cách vô tình**.
3. Dùng `Stream API` để parse/normalize và phân loại lỗi, **không sửa source**.
4. Dùng `LinkedHashMap` để global dedup theo eventId **trong khi duyệt list khác**, tránh sửa collection đang duyệt.
5. Dùng `filter(...).toList()` và `Map.of` reference snapshot để giữ các stage đầu ra riêng biệt.
6. Gom nhóm `(businessDate,region)` từ event time bằng `ZoneId.of("Asia/Ho_Chi_Minh")`, cộng `BigDecimal` chính xác.
7. Đối soát tất cả nhánh và kiểm tra hai cách lọc (stream và `removeIf` trên bản copy) cho cùng tập.

### 12.1. Dữ liệu ví dụ

Mọi timestamp dưới đây là **UTC**; ngày nghiệp vụ được tính theo `Asia/Ho_Chi_Minh` (UTC+7 trong các mốc mẫu). Source gồm 12 dòng:

| Event | Customer | Status | Amount (VND) | Event time UTC | Kết quả |
|---|---|---|---:|---|---|
| E01 | C01 | PAID | 100000 | 01/11 09:00 | Bắc, 01/11 |
| E02 | C02 | PAID | 80000 | 01/11 09:01 | Nam, 01/11 |
| E03 | C01 | CANCELLED | 40000 | 01/11 09:03 | FILTERED |
| E04 | C02 | PAID | `"bad"` | 01/11 09:04 | INVALID |
| E05 | C01 | PAID | 50000 | 01/11 18:00 | Bắc, 02/11 |
| E06 | C02 | PAID | 70000 | 01/11 18:15 | Nam, 02/11 |
| `" e02 "` | C02 | `" paid "` | 80000 | 01/11 09:01 | DUPLICATE E02 |
| E07 | C99 | PAID | 20000 | 01/11 09:02 | UNMATCHED |
| E08 | C01 | PAID | 30000 | 02/11 04:00 | Bắc, 02/11 |
| E09 | C02 | PAID | 60000 | 01/11 20:00 | Nam, 02/11 |
| E10 | C01 | PAID | 20000 | 01/11 10:00 | Bắc, 01/11 |
| E11 | C02 | PAID | 90000 | 02/11 05:00 | Nam, 02/11 |

Tập sau chuẩn hóa cần có **11 parsed valid, 1 invalid, 1 duplicate, 10 unique, 1 filtered, 9 paid, 1 unmatched, 8 included**. Báo cáo có bốn nhóm và doanh thu **500.000 VND**.

### 12.2. Mã Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class SafeCollectionIterationDemo {
    record RawEvent(
        String eventId, String customerId, String statusText,
        String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String customerId, String status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(Event event) implements ParseResult {}
    record Bad(String eventId, String reason)
        implements ParseResult {}

    record Included(Event event, String region) {}
    record GroupKey(LocalDate businessDate, String region) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue())
            );
        }
    }

    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static final Map<String, String> REGIONS = Map.of(
        "C01", "Bắc", "C02", "Nam"
    );

    static String normalize(String value) {
        return value == null
            ? "" : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) {
            return new Bad("?", "NULL_ROW");
        }
        String id = normalize(raw.eventId());
        String customer = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id.isBlank()) {
            return new Bad("?", "MISSING_EVENT_ID");
        }
        if (customer.isBlank()) {
            return new Bad(id, "MISSING_CUSTOMER");
        }
        if (!status.equals("PAID")
                && !status.equals("CANCELLED")) {
            return new Bad(id, "INVALID_STATUS");
        }
        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+")) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip()
        );
        if (amount.signum() <= 0) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        if (raw.occurredAtText() == null
                || raw.occurredAtText().isBlank()) {
            return new Bad(id, "MISSING_TIME");
        }
        try {
            Instant time = OffsetDateTime.parse(
                raw.occurredAtText().strip()
            ).toInstant();
            return new Good(
                new Event(id, customer, status, amount, time)
            );
        } catch (DateTimeParseException ex) {
            return new Bad(
                id, "INVALID_OR_MISSING_OFFSET"
            );
        }
    }

    static RawEvent raw(
        String id, String customer, String status,
        String amount, String time
    ) {
        return new RawEvent(
            id, customer, status, amount, time
        );
    }

    static void demonstrateSafeMutation() {
        List<String> viaIterator = new ArrayList<>(
            List.of("E01", "DROP", "E02", "DROP", "E03")
        );
        Iterator<String> it = viaIterator.iterator();
        while (it.hasNext()) {
            if ("DROP".equals(it.next())) {
                it.remove();
            }
        }
        System.out.println(
            "iteratorRemoved=" + viaIterator
        );

        List<String> viaRemoveIf = new ArrayList<>(
            List.of("E01", "DROP", "E02", "DROP", "E03")
        );
        viaRemoveIf.removeIf("DROP"::equals);
        System.out.println(
            "removeIf=" + viaRemoveIf
        );

        List<String> stages = new ArrayList<>(
            List.of("parse", "join")
        );
        ListIterator<String> edit = stages.listIterator();
        while (edit.hasNext()) {
            String stage = edit.next();
            if ("parse".equals(stage)) {
                edit.set("normalize");
                edit.add("validate");
            }
        }
        System.out.println(
            "listIterator=" + stages
        );

        Map<String, Integer> quota = new LinkedHashMap<>();
        quota.put("P0", 1);
        quota.put("P1", 2);
        for (Map.Entry<String, Integer> entry
                : quota.entrySet()) {
            entry.setValue(entry.getValue() * 10);
        }
        System.out.println("mapValues=" + quota);
    }

    public static void main(String[] args) {
        demonstrateSafeMutation();

        // Source là list không sửa được. Giữ raw cho audit.
        List<RawEvent> source = List.of(
            raw("E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:00Z"),
            raw("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:00Z"),
            raw("E03", "C01", "CANCELLED", "40000",
                "2026-11-01T09:03:00Z"),
            raw("E04", "C02", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            raw("E05", "C01", "PAID", "50000",
                "2026-11-01T18:00:00Z"),
            raw("E06", "C02", "PAID", "70000",
                "2026-11-01T18:15:00Z"),
            raw(" e02 ", "C02", " paid ", "80000",
                "2026-11-01T09:01:00Z"),
            raw("E07", "C99", "PAID", "20000",
                "2026-11-01T09:02:00Z"),
            raw("E08", "C01", "PAID", "30000",
                "2026-11-02T04:00:00Z"),
            raw("E09", "C02", "PAID", "60000",
                "2026-11-01T20:00:00Z"),
            raw("E10", "C01", "PAID", "20000",
                "2026-11-01T10:00:00Z"),
            raw("E11", "C02", "PAID", "90000",
                "2026-11-02T05:00:00Z")
        );

        // Không sửa source trong các lambda.
        List<ParseResult> parsed = source.stream()
            .map(SafeCollectionIterationDemo::parse)
            .toList();

        List<Bad> invalid = parsed.stream()
            .filter(p -> p instanceof Bad)
            .map(p -> (Bad) p)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(p -> p instanceof Good)
            .map(p -> ((Good) p).event())
            .toList();

        // Duyệt "valid"; chỉ thay đổi một map riêng.
        // Không sửa collection đang được duyệt.
        Map<String, Event> uniqueById = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event previous = uniqueById.putIfAbsent(
                event.eventId(), event
            );
            if (previous == null) {
                continue;
            }
            if (!previous.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID " + event.eventId()
                );
            }
            duplicates++;
        }

        List<Event> unique =
            List.copyOf(uniqueById.values());

        // So sánh lọc tạo mới với xóa từ BẢN COPY mutable.
        List<Event> paid = unique.stream()
            .filter(e -> "PAID".equals(e.status()))
            .toList();

        List<Event> paidInPlace = new ArrayList<>(unique);
        paidInPlace.removeIf(
            e -> !"PAID".equals(e.status())
        );
        boolean filterEquivalent =
            paid.equals(paidInPlace);

        List<Event> unmatched = paid.stream()
            .filter(e -> !REGIONS.containsKey(
                e.customerId()
            ))
            .toList();

        List<Included> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    REGIONS.get(e.customerId())
                )
                .map(region -> new Included(e, region))
                .stream()
            )
            .toList();

        // Dữ liệu để group không được sửa lẫn trong stream.
        Map<GroupKey, Totals> report =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    e.event().occurredAt()
                        .atZone(BUSINESS_ZONE).toLocalDate(),
                    e.region()
                ),
                e -> new Totals(
                    1L, e.event().amountVnd()
                ),
                Totals::merge,
                () -> new TreeMap<>(
                    Comparator.comparing(
                        GroupKey::businessDate
                    ).thenComparing(GroupKey::region)
                )
            ));

        long reportCount = report.values().stream()
            .mapToLong(Totals::count)
            .sum();
        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        int filtered = unique.size() - paid.size();
        System.out.printf(
            "sourceRows=%d valid=%d invalid=%d " +
            "duplicates=%d unique=%d filtered=%d " +
            "paid=%d unmatched=%d included=%d " +
            "groups=%d%n",
            source.size(), valid.size(), invalid.size(),
            duplicates, unique.size(), filtered,
            paid.size(), unmatched.size(),
            included.size(), report.size()
        );
        System.out.println(
            "filterEquivalent=" + filterEquivalent
        );

        report.forEach((key, total) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                key.businessDate(), key.region(),
                total.count(),
                total.revenue().toPlainString()
            )
        );
        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString()
        );
        invalid.forEach(b ->
            System.out.println(
                "REJECT " + b.eventId() + " " + b.reason()
            )
        );
        unmatched.forEach(e ->
            System.out.println(
                "UNMATCHED " + e.eventId()
            )
        );

        // Đối soát ranh giới từng stage và số tiền.
        if (!filterEquivalent
                || source.size() != valid.size()
                    + invalid.size()
                || valid.size() != duplicates
                    + unique.size()
                || unique.size() != filtered
                    + paid.size()
                || paid.size() != unmatched.size()
                    + included.size()
                || reportCount != included.size()
                || revenue.compareTo(
                    new BigDecimal("500000")
                ) != 0
                || report.size() != 4) {
            throw new AssertionError(
                "RECONCILIATION_FAILED"
            );
        }
    }
}
```

### 12.3. Kết quả dự kiến

```text
iteratorRemoved=[E01, E02, E03]
removeIf=[E01, E02, E03]
listIterator=[normalize, validate, join]
mapValues={P0=10, P1=20}
sourceRows=12 valid=11 invalid=1 duplicates=1 unique=10 filtered=1 paid=9 unmatched=1 included=8 groups=4
filterEquivalent=true
2026-11-01 | Bắc | count=2 | revenue=120000
2026-11-01 | Nam | count=1 | revenue=80000
2026-11-02 | Bắc | count=2 | revenue=80000
2026-11-02 | Nam | count=3 | revenue=220000
reportCount=8 reportRevenue=500000
REJECT E04 INVALID_AMOUNT
UNMATCHED E07
```

### 12.4. Diễn giải nguồn và kết quả

**Giai đoạn 1 — Raw và parse**

```text
sourceRows = 12
valid = 11
invalid = 1: E04 có amount="bad"
```

`source` vẫn giữ nguyên **12 dòng**, kể cả E04 lỗi, nhờ đó có thể truy vết hoặc chạy lại. `parsed` và các danh sách stage sau là kết quả mới, không xóa dữ liệu nguồn.

**Giai đoạn 2 — Dedup và filter**

```text
valid = 11
duplicates = 1 (bản E02 thứ hai cùng payload sau normalize)
unique = 10
filtered = 1 (E03 CANCELLED)
paid = 9
```

`uniqueById` được cập nhật trong lúc duyệt **list `valid`**, không phải đang duyệt `uniqueById.entrySet()`. Vì vậy thao tác `putIfAbsent` trong vòng lặp đó không phải lỗi sửa collection đang được duyệt.

**Giai đoạn 3 — Join và phân loại thiếu tham chiếu**

```text
paid = 9
unmatched = 1: E07 / customer C99
included = 8
```

Reference snapshot `REGIONS` là `Map.of` bất biến. Không có thread khác thay region của C01 giữa lúc group E01 và E10. Nếu thiếu khách, chương trình ghi nhóm `unmatched` riêng chứ không tự gán vùng mặc định.

**Giai đoạn 4 — Nhóm theo ngày nghiệp vụ**

```text
2026-11-01 Bắc:
  E01 100000 + E10 20000 = 120000 (2)

2026-11-01 Nam:
  E02 80000 = 80000 (1)

2026-11-02 Bắc:
  E05 50000 + E08 30000 = 80000 (2)

2026-11-02 Nam:
  E06 70000 + E09 60000 + E11 90000
  = 220000 (3)

SUM(count) = 2 + 1 + 2 + 3 = 8
SUM(revenue) = 120000 + 80000 + 80000 + 220000
             = 500000 VND
```

E05 lúc `2026-11-01T18:00:00Z` tương ứng 01:00 ngày 02/11 theo `Asia/Ho_Chi_Minh`, nên thuộc nhóm **ngày 02/11**, không phải 01/11. Thời gian nghiệp vụ khác thời điểm worker thực thi và khác giờ hệ thống mặc định.

### 12.5. Vì sao ví dụ cố ý không dùng `parallelStream` cho toàn pipeline?

- Dữ liệu chỉ có 12 dòng; gọi `parallelStream` không có lợi ích hiệu năng rõ.
- Chương trình cần thể hiện bước phân loại, dedup và đối soát theo thứ tự logic một cách dễ kiểm chứng.
- `LinkedHashMap` trong vòng dedup là state mutable **nội bộ một thread**, không được chia sẻ giữa các worker nếu chuyển sang parallel stream mà không thay thiết kế.
- Khi xử lý nhiều partition song song, cần cách kết hợp partial state và dedup **toàn cục** trước khi cộng tiền; không đơn giản đổi `valid.stream()` thành `valid.parallelStream()` rồi thêm các lambda thay shared map.

### 12.6. Giới hạn của chương trình

1. Source và kết quả đều ở RAM; chương trình **không** có persistence, broker, checkpoint hoặc transaction sink thật.
2. `List.of` chỉ giữ các tham chiếu record immutable; record chứa `BigDecimal` và `Instant` là các kiểu bất biến phù hợp ở ví dụ. Với element mutable, một list không sửa được **không đảm bảo bất biến sâu**.
3. Dedup theo eventId trên một JVM. Với source đa partition/cluster, phải bảo đảm **global key ownership** hoặc dùng state store/unique constraint có thể phục hồi.
4. Cùng ID nhưng payload khác dẫn tới `CONFLICTING_EVENT_ID`; không tự chọn bản mới nhất khi không có business version contract.
5. `CANCELLED` là event bị lọc trong ví dụ KPI PAID, không biểu diễn hoàn tiền/retraction của một đơn từng thanh toán.
6. `REGIONS` cố định trong một snapshot; hệ thống thực có thể cần temporal join hoặc version tham chiếu.
7. `TreeMap` chỉ phục vụ thứ tự in kết quả có thể tái lập. Nó không làm thay đổi sự đúng của phép group, nhưng tránh phụ thuộc thứ tự `HashMap` không được bảo đảm.
8. Các ví dụ `Iterator.remove`, `ListIterator` và `Map.Entry.setValue` hoạt động trên collection mutable **do code tự sở hữu**. Không thể áp dụng cho mọi nguồn immutable/concurrent.
9. Không dùng `try/catch ConcurrentModificationException` để “khôi phục” vòng lặp; thiết kế loại bỏ sự can thiệp ngay từ đầu.
10. Đây là ví dụ minh họa kiến thức STEP 4; chưa biên dịch, benchmark hoặc QA học thuật theo quy trình STEP 6.

## 13. Từ Java Collections đến batch, micro-batch và streaming

### 13.1. Batch: tránh sửa danh sách manifest đang được duyệt

Một batch có manifest các file/partition:

```text
manifest = [P0, P1, P2, P3]
```

Nếu worker xử lý P1 xong rồi `manifest.remove("P1")` trong vòng duyệt manifest, chương trình vừa có nguy cơ iterator fail-fast, vừa làm mất danh sách **đầu vào phải hoàn tất** để đối soát.

Thiết kế tốt hơn:

- Manifest đầu vào bất biến theo run/snapshot.
- Bảng tiến độ riêng: `partitionId → STAGED/ACCEPTED/FAILED`.
- Mỗi attempt ghi partial riêng vào staging.
- Coordinator chỉ accept một winner mỗi logical partition.
- Công bố khi `acceptedPartitions == manifestPartitions` và đối soát đủ.

Không nên xóa partition khỏi manifest để biểu thị đã xử lý xong. **“Danh sách việc còn lại”** có thể là một collection dẫn xuất; **“phạm vi nguồn phải bao phủ”** nên giữ bất biến.

### 13.2. Micro-batch: stage phải có state và checkpoint rõ

Micro-batch có thể dùng List/Map cho một đợt hữu hạn, nhưng state tiếp diễn qua nhiều đợt:

```text
batch 1: thêm E01 vào dedup state
checkpoint chưa commit
crash
batch 1 replay: E01 xuất hiện lại
```

Dù mọi vòng lặp Java đều hợp lệ, kết quả vẫn có thể bị cộng hai lần nếu state và source position không được checkpoint/commit nhất quán. Cần tách rõ:

- **Collection traversal safety:** thao tác duyệt không bị can thiệp.
- **Processing state safety:** cập nhật dedup/aggregate đúng khi replay.
- **Publication safety:** sink idempotent hoặc transactional, không cộng duplicate.
- **Recovery safety:** checkpoint tương ứng với offset và result version.

### 13.3. Streaming: collection trong state backend có vòng đời khác list local

Một operator keyed aggregation có thể giữ:

```text
seenEventIds
orderId → latestVersion
(window,region) → (sum,count)
timers + watermark
sourcePosition
```

Nếu worker duyệt một map window đang mở để phát output rồi cùng lúc xóa state đã hết TTL, có thể làm iterator không an toàn, hoặc **bỏ nhóm chưa công bố**. Cần dùng:

- Snapshot danh sách key đến hạn, sau đó commit/evict theo protocol.
- Timer/event-time state API của engine, thay vì tự xoay HashMap không đồng bộ.
- Version/mutationId để update/retraction đúng.
- Checkpoint nhất quán khi failover.
- Quy định lateness/state TTL dựa trên event time, không chỉ dựa vào thời điểm collection bị duyệt.

**Watermark không phải iterator cursor.** Watermark biểu thị tiến triển event time theo chính sách engine, còn iterator cursor chỉ là vị trí duyệt cấu trúc dữ liệu trong JVM.

### 13.4. Distributed: một collection local không tự thành state toàn cụm

Một `ConcurrentHashMap` trên Worker A không tự biết Worker B đã nhận eventId E02. Khi repartition/rescale:

- Cần phân phối theo eventId hoặc key ownership.
- Cần chuyển/restore state theo checkpoint.
- Cần fencing writer cũ không còn quyền.
- Cần dedup xuyên partition nếu cùng eventId xuất hiện nhiều nguồn.
- Cần một kết quả accepted per logical task khi có retry/speculation.
- Cần merge partial có phép kết hợp hợp lệ và output generation nhất quán.

Lỗi “vừa duyệt vừa xóa list” và lỗi “đếm trùng khi node chết” khác tầng, nhưng cùng có thể khiến báo cáo bị sai. Phải bảo vệ **cả hai**.

## 14. Kiểm chứng khi thay đổi collection

### 14.1. Các phép kiểm thử tại JVM

| Kịch bản | Cách thực hiện | Điều cần xác minh |
|---|---|---|
| Xóa trong `for-each` bằng `list.remove` | Test minh họa có kiểm soát | Đây là thiết kế sai; không phụ thuộc chắc chắn có exception |
| Dùng `Iterator.remove` | Xóa 2 phần tử `DROP` | Giữ đúng E01/E02/E03 |
| `Iterator.remove` trước `next` | Gọi không đúng thứ tự | Có thể nhận `IllegalStateException` theo hợp đồng |
| Xóa hai lần trên một `next` | `it.remove(); it.remove();` | Không hợp lệ |
| `removeIf` trên mutable list | Loại các phần tử theo predicate | Kết quả như filter thuần túy |
| `ListIterator.set/add` | Thay parse, thêm validate | Thứ tự ổn định [normalize, validate, join] |
| `Map.Entry.setValue` trên mutable map | Nhân quota 10 lần | Không đổi tập key |
| `Map.remove` khi duyệt `entrySet` | Code sai cần loại khỏi production | Không dựa vào CME như test duy nhất |
| `subList` và sửa parent | Thay đổi cấu trúc parent | Không xem view là snapshot |
| `Stream.toList()` | Thử `add/remove` | Danh sách đầu ra không sửa được |
| `List.copyOf` | Copy từ mutable source | Không thấy thay đổi cấu trúc của source sau copy |
| `CopyOnWriteArrayList` | Add sau khi tạo iterator | Iterator cũ không thấy phần tử mới |
| Concurrent update | Nhiều writer/reader trên `HashMap` | Phải từ chối thiết kế thiếu đồng bộ |
| `ConcurrentHashMap` | Writer thay key khi reader duyệt | Không ném CME không đồng nghĩa snapshot nhất quán |
| Stream side effect | Viết shared `ArrayList` trong `parallelStream` | Thay bằng collector/immutable output |
| Stream stateful behavior | Dùng counter chung trong `map/filter` | Kết quả không được phụ thuộc thứ tự thread |

**Không dùng test “phải ném ConcurrentModificationException” làm bằng chứng duy nhất.** API cho phép cơ chế phát hiện best-effort; test phù hợp là kiểm tra **kết quả, bất biến, snapshot, giao thức đồng bộ và tính tái lập**.

### 14.2. Đối soát data pipeline

Với demo:

```text
sourceRows = valid + invalid
12         = 11 + 1

valid = duplicates + unique
11    = 1 + 10

unique = filtered + paid
10     = 1 + 9

paid = unmatched + included
9    = 1 + 8

SUM(report.count) = included = 8

SUM(report.revenue)
  = 120000 + 80000 + 80000 + 220000
  = 500000 VND
```

Các nhánh **loại trừ nhau** theo thứ tự pipeline. Đừng ghi một event vừa `INVALID` vừa `FILTERED` rồi cộng cả hai như hai event khác nhau.

### 14.3. Kiểm chứng nguồn không bị sửa

Khi yêu cầu giữ raw snapshot bất biến, nên có test:

- Kích thước nguồn trước/sau pipeline bằng nhau.
- Nội dung theo `(eventId, payload, sourcePosition)` không đổi.
- Invalid/filtered/unmatched được ghi đầy đủ reason.
- Không có method nhận `List` mutable từ bên ngoài rồi xóa phần tử bất ngờ.
- Kết quả group không phụ thuộc thứ tự đầu vào trừ khi hợp đồng quy định tie-break.
- Replay một eventId không làm tăng đóng góp sau dedup có phạm vi đúng.

Có thể hash/canonicalize source để so, nhưng phải dùng **input snapshot/version** thật; hai lần xử lý cùng một source bị thiếu dữ liệu vẫn có thể tạo cùng hash của phần đã đọc.

### 14.4. Kiểm thử đồng thời và tải

Nếu collection được chia sẻ giữa thread, cần test:

- Producer nhanh hơn consumer, queue đầy và backpressure.
- Worker chậm bất thường và cancellation.
- Lock contention, deadlock, long critical section.
- Sửa cấu trúc đồng thời khi có reader.
- Snapshot chụp tại đúng mốc có thẩm quyền.
- Concurrent update nhiều key và requirement atomicity giữa key.
- Retry sau timeout/commit không rõ kết quả.
- Rebalance state, checkpoint và stale writer.
- Không mất event, không cộng trùng, không vượt memory/quota.

Concurrency test không chỉ dựa vào “chạy 1.000 lần không thấy CME”. Dùng invariant, stress test, đo contention/latency, công cụ phân tích race và giao thức bảo vệ được kiểm chứng.

## 15. Chọn phương án theo yêu cầu

| Yêu cầu | Công cụ/cách làm | Lưu ý |
|---|---|---|
| Xóa phần tử khỏi list mutable ngay trong vòng duyệt | `Iterator.remove()` | Một lần cho mỗi `next`, không thread-safe |
| Xóa theo predicate trên mutable collection | `removeIf(...)` | Predicate không sửa lại chính nguồn |
| Thay/chèn trong list có kiểm soát | `ListIterator.set/add/remove` | Theo trạng thái cursor và hỗ trợ của list |
| Thay giá trị entry của mutable map | `Map.Entry.setValue` | Không thêm/xóa key; tránh update concurrent thiếu protocol |
| Lọc nhưng giữ raw input | `stream().filter(...).toList()` | Đầu ra mới, nguồn giữ nguyên |
| Chuẩn hóa mỗi bản thành một bản mới | `map(...).toList()` | Ưu tiên record immutable |
| Một input sinh nhiều outputs | `flatMap(...)` | Bảo vệ grain/fan-out |
| Snapshot cấu trúc list/map trước xử lý | `List.copyOf`, copy map/set | Shallow; cần lock/điểm snapshot đáng tin |
| Shared list với lock | `Collections.synchronizedList` + synchronized khi duyệt | Writer phải dùng đúng wrapper/monitor |
| Shared map cập nhật per key | `ConcurrentHashMap.merge/compute` | Không đảm bảo snapshot đa key |
| Danh sách listener đọc nhiều sửa ít | `CopyOnWriteArrayList` | Snapshot iterator, phí copy lớn |
| Global dedup nhiều worker | Shuffle theo key, keyed state/unique sink | Không chỉ `HashSet` local |
| Báo cáo consistent giữa các key | Checkpoint, transaction, immutable snapshot/generation | Collection concurrent riêng lẻ không đủ |
| State window/CDC/retraction | Engine state API, version/idempotency | Cần watermark, TTL, checkpoint |

## 16. Những sai lầm thường gặp

1. **“`ConcurrentModificationException` chỉ xảy ra khi có hai thread.”** Một thread tự xóa trực tiếp lúc for-each cũng có thể gặp.
2. **“Không có exception nghĩa là an toàn.”** Fail-fast chỉ best-effort.
3. **“Đã dùng `Iterator` thì có thể gọi `list.remove`.”** Phải dùng `iterator.remove` nếu sửa đúng qua iterator.
4. **“`Iterator.remove()` muốn gọi bao nhiêu lần cũng được.”** Chỉ một lần sau mỗi `next` hợp lệ.
5. **“Mọi Iterator đều cho phép remove.”** Iterator của list immutable/snapshot có thể từ chối.
6. **“`ListIterator.add` không ảnh hưởng thứ tự duyệt.”** Cursor thay đổi; cần hiểu phần tử mới nằm ở đâu.
7. **“`Map.Entry.setValue` là thêm key mới.”** Nó thay value của key hiện tại.
8. **“`keySet` là copy của các key.”** Thường là backed view.
9. **“`subList` là một danh sách độc lập.”** Thường liên kết trực tiếp với list gốc.
10. **“`List.copyOf` làm mọi object bên trong bất biến.”** Chỉ shallow copy.
11. **“`Stream.toList()` trả ArrayList mutable.”** Kết quả không hỗ trợ sửa.
12. **“`Collectors.toList()` bảo đảm trả ArrayList mutable.”** Không có bảo đảm đó.
13. **“Có thể sửa source ngay trong `filter` cho tiện.”** Vi phạm non-interference.
14. **“`peek` phù hợp để ghi kết quả bắt buộc.”** Tác dụng phụ có thể bị tối ưu/bỏ qua trong những trường hợp nhất định.
15. **“`parallelStream` cho phép nhiều thread thêm chung vào `ArrayList`.”** Không an toàn.
16. **“Chỉ đổi `HashMap` thành `ConcurrentHashMap` là có snapshot nhất quán.”** Iterator weakly consistent.
17. **“`ConcurrentHashMap.merge` giải quyết exactly-once.”** Nó không dedup event hoặc commit source/sink.
18. **“Có `synchronizedList` thì for-each không cần synchronized.”** Duyệt thường cần khóa thủ công.
19. **“`CopyOnWriteArrayList` sẽ thấy phần tử mới trong iterator cũ.”** Iterator là snapshot.
20. **“Copy một `ConcurrentHashMap` lúc writer còn chạy là snapshot transaction.”** Không có bảo đảm như vậy.
21. **“Thay đổi value trong Map không ảnh hưởng logic join.”** Reference có thể bị đổi giữa batch.
22. **“Sửa key mutable trong HashSet là vô hại.”** Có thể phá `hashCode/equals`.
23. **“Xóa bản invalid khỏi raw source là đủ xử lý lỗi.”** Mất lineage và khả năng đối soát.
24. **“Dùng iterator đúng là xử lý phân tán đúng.”** Vẫn cần checkpoint, idempotency và output commit.
25. **“Mọi state window quá hạn đều có thể evict ngay.”** Phải xét allowed lateness, correction và source replay.
26. **“Tính tổng bằng nhau chứng minh không có lỗi duyệt.”** Có thể sai ngày/vùng hay thiếu rồi nhân bản bù nhau.
27. **“Mutation không structural thì mọi thread đều đọc nhất quán.”** Data race và visibility vẫn tồn tại.
28. **“`removeIf` trên nguồn immutable là phép filter.”** Muốn kết quả mới phải dùng filter/copy.
29. **“Xóa partition khỏi manifest là cách đánh dấu completed.”** Phá phạm vi audit; hãy giữ progress riêng.
30. **“Cứ catch CME rồi thử lại vô hạn.”** Che race, không đưa state về điểm nhất quán.

## 17. Bài tập vận dụng

1. Vì sao `for-each` + `list.remove(x)` có thể lỗi ngay cả khi chương trình chỉ chạy một thread?
2. Phân biệt **structural modification**, thay element qua `set`, và thay trường object; cái nào được `ArrayList` fail-fast theo dõi?
3. Viết lại một vòng `for-each` xóa status `CANCELLED` bằng `Iterator.remove` và `removeIf`.
4. Nếu gọi `iterator.remove` trước `next`, hợp đồng iterator sẽ phản ứng thế nào?
5. Tại sao không dùng `ConcurrentModificationException` làm điều kiện kiểm tra “không có race”?
6. Thực hiện `ListIterator.set` và `add` để biến `[parse,join]` thành `[normalize,validate,join]`.
7. Có thể dùng `ListIterator.add` trên `List.of(...)` không? Vì sao?
8. Khi duyệt `HashMap.entrySet()`, hãy thay value của key đang duyệt mà không thêm/xóa key.
9. Tại sao `map.remove(key)` trong vòng `for (Entry e : map.entrySet())` là thiết kế rủi ro?
10. Phân biệt `List.copyOf(list)` với `Collections.unmodifiableList(list)` khi list gốc tiếp tục thay đổi.
11. Sau khi tạo `subList(1,3)`, nếu parent xóa một phần tử ở ngoài view thì hậu quả gì có thể xảy ra?
12. `Stream.toList()` và `Collectors.toCollection(ArrayList::new)` khác nhau thế nào về khả năng sửa kết quả?
13. Tại sao sửa source trong `filter` vi phạm non-interference kể cả khi chạy sequential stream?
14. Nếu `parallelStream().forEach(sharedArrayList::add)`, những bất biến nào có thể bị phá?
15. Tính `count` của một stream bằng terminal operation nào thay vì tăng biến chung mutable?
16. Tại sao `ConcurrentHashMap` không ném CME mà báo cáo group count vẫn có thể không nhất quán?
17. Dùng `Collections.synchronizedList`, cần giữ khóa như thế nào khi duyệt? Khi nào nên snapshot ngắn?
18. Tại sao `CopyOnWriteArrayList` thích hợp cho listener list nhưng không lý tưởng cho state thay đổi liên tục?
19. Trong demo, vì sao cập nhật `uniqueById` lúc duyệt `valid` được phép, dù cả hai đều là collection?
20. Tính lại các nhánh `12 source → 11 valid → 10 unique → 9 paid → 8 included`.
21. Từ các timestamp UTC, xác định ngày theo `Asia/Ho_Chi_Minh` của E05 và E09.
22. Tính lại doanh thu bốn nhóm: 01/11 Bắc, 01/11 Nam, 02/11 Bắc và 02/11 Nam.
23. Nếu duyệt một `Map<GroupKey,Totals>` rồi trực tiếp thêm group mới vào map, nguy cơ gì xảy ra? Hãy viết giải pháp dùng map mới.
24. Nếu reference `C01→region` đổi giữa lúc xử lý, vì sao pipeline có thể sai dù không ném CME?
25. Một bản E02 xuất hiện ở hai partition. `HashSet` local của từng worker có đảm bảo global dedup không?
26. State streaming đã ghi nhận E01 nhưng source offset rollback. Vì sao chỉ dùng concurrent collection không ngăn E01 bị cộng hai lần?
27. Hãy thiết kế một stage normalize thuần hàm từ `List<RawEvent>` sang `List<NormalizedEvent>`, có nhánh lỗi riêng.
28. Cần retention của dedup ID dài bao nhiêu nếu hệ thống cho phép replay 30 ngày nhưng state TTL chỉ bảy ngày?
29. Khi publish report từ state concurrent, làm sao biết mọi group thuộc cùng checkpoint hoặc generation?
30. Hãy viết kiểm thử xác minh raw snapshot không thay đổi trước/sau filter/aggregate.
31. Nếu source có `record` nhưng một field chứa `List<MutableItem>`, vì sao record chưa tạo deep immutability?
32. Khi parallel aggregate theo `(day,region)`, vì sao cần phép gộp partial có tính kết hợp và trạng thái đủ để tính AVG?
33. Một map concurrent đang có hai giá trị, mỗi worker chuyển 100 từ nhóm A sang B. Làm sao đảm bảo reader không thấy tổng tiền đổi tạm thời nếu contract yêu cầu snapshot nhất quán?
34. Nếu một partition đã completed, nên xóa phần tử khỏi manifest hay lưu bảng progress riêng? Giải thích đối soát nguồn.
35. Đề xuất checklist production bao phủ iteration safety, thread ownership, snapshot/reference version, dedup, checkpoint, sink idempotency và report reconciliation.

**Ghi nhớ:** **Giới hạn thay đổi collection trong khi đang duyệt** không chỉ là “tránh `ConcurrentModificationException`”. Với collection mutable thông thường, thêm/xóa phải đi qua **iterator phù hợp**, `removeIf` hoặc một giai đoạn riêng; muốn bảo toàn raw input, nên **`filter/map/flatMap` tạo kết quả mới** thay vì sửa nguồn. Với Stream API, phải giữ behavioral parameters **non-interfering/stateless**; với nhiều thread, cần lock, immutable snapshot, concurrent collection hoặc checkpoint theo đúng phạm vi, chứ không dựa vào việc không xuất hiện exception. Trong **DATA_PROCESSING**, chỉ một phép duyệt an toàn chưa đủ: để kết quả chuẩn hóa, lọc, join, dedup và tổng hợp đúng qua batch/streaming/phân tán, phải giữ **nguồn có lineage, state/offset nhất quán, idempotency và đối soát theo từng nhóm trước khi công bố**.
