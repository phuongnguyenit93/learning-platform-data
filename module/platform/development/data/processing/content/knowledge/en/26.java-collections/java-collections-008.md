# Chọn collection bất biến tại ranh giới công đoạn

Trong pipeline DATA_PROCESSING, một `List<Order>` có thể đi qua nhiều công đoạn: đọc dữ liệu → chuẩn hóa → lọc → biến đổi → làm giàu bằng bảng tham chiếu → nhóm/tổng hợp → ghi kết quả. Khi một công đoạn chuyển collection cho công đoạn tiếp theo, câu hỏi không chỉ là **dùng `ArrayList` hay `HashMap`**, mà là: **bên nhận có được sửa dữ liệu của bên gửi không, bên gửi còn được thay đổi dữ liệu sau khi bàn giao không, và lúc retry/checkpoint có thể tái lập đúng cùng một snapshot không?**

Ví dụ, bộ lọc giữ một `List` được bọc bằng `Collections.unmodifiableList` nhưng công đoạn đọc vẫn tiếp tục `add` vào `ArrayList` gốc. Từ góc nhìn người nhận, danh sách tưởng “bất biến” bỗng có thêm phần tử. Hoặc một `Map<String,List<Payment>>` được `Map.copyOf`, nhưng các `ArrayList` nằm bên trong vẫn sửa được; thống kê của batch có thể thay đổi sau khi đã được xác nhận. Khi chạy song song, đây không chỉ là chuyện thiết kế API: nó có thể tạo **race, sai số liệu, tái hiện không được lỗi và checkpoint lệch trạng thái**.

Bài trong chương **Collections trong Java** giải thích cách **chọn collection bất biến tại ranh giới công đoạn** bằng Java 17, Java Collections và Stream API. Người học phân biệt **view chỉ đọc**, **bản chụp bất biến** và **bất biến sâu**, nhận diện nơi vẫn được phép dùng collection mutable nội bộ, xây API chuyển giao rõ ràng và áp dụng vào batch, streaming, processing state, window/join và xử lý phân tán.

> **Nguyên tắc:** bên trong một công đoạn, dùng collection mutable có kiểm soát khi nó phục vụ thuật toán. **Trước khi chuyển giao quyền sở hữu** cho công đoạn khác, hãy tạo một snapshot bất biến đúng mức: cố định cấu trúc collection, cố định các phần tử có trạng thái nghiệp vụ, gắn version/provenance và quy định cách tạo phiên bản kế tiếp. “Không có setter cho list” chưa đủ để khẳng định snapshot không đổi.

## 1. Ranh giới công đoạn là gì?

Một ranh giới xuất hiện khi dữ liệu thay đổi **chủ sở hữu hoặc vòng đời**:

```text
SOURCE/DECODER (mutable buffers)
     |
     |  publish validated snapshot
     v
NORMALIZE (local temporary ArrayList)
     |
     |  StageBatch<CanonicalOrder>
     v
FILTER / TRANSFORM (immutable inputs)
     |
     |  List<EnrichedOrder> + referenceSnapshotId
     v
JOIN / ENRICH (local hash index)
     |
     |  immutable enriched batch
     v
GROUP / WINDOW (mutable private accumulator)
     |
     |  Map<GroupKey, FinalTotal> snapshot
     v
SINK / CHECKPOINT (versioned, idempotent publication)
```

Những ranh giới đáng lưu ý:

- **Giữa hai hàm trong cùng thread:** vẫn nên dùng immutable input khi cần hợp đồng API rõ, nhưng không nhất thiết phải sao chép mọi cấu trúc trung gian.
- **Giữa producer và consumer trên executor/queue:** cần snapshot không bị sửa sau `submit`, đồng thời có cơ chế *safe publication* giữa các thread.
- **Giữa batch và lưu staging/checkpoint:** cần bản được đóng băng theo snapshot/version, có thể serialize và kiểm checksum.
- **Giữa keyed state và output changelog:** mutable accumulator nội bộ có thể tiếp tục chạy, nhưng kết quả v1 đã phát phải giữ nguyên khi state phát triển thành v2.
- **Giữa các worker phân tán:** serialize/deserialization và quyền sở hữu state quyết định tính nhất quán; `List.copyOf` trong JVM không tạo checkpoint bền hoặc atomic network delivery.

Một API tốt nói được **ai tạo, ai sở hữu, ai được cập nhật, thời điểm dữ liệu được đóng băng và phiên bản nào được sử dụng**.

## 2. “Bất biến” có nhiều mức khác nhau

| Mức | Ví dụ | Cấu trúc collection đổi được? | Phần tử bên trong đổi được? |
|---|---|---|---|
| **Mutable collection** | `ArrayList<Order>`, `HashMap<Key,State>` | Có | Tùy kiểu phần tử |
| **Unmodifiable view** | `Collections.unmodifiableList(list)` | Không **qua view** | Có thể đổi **qua list gốc** hoặc object phần tử |
| **Unmodifiable snapshot nông** | `List.copyOf(list)` | Không | Có nếu phần tử mutable |
| **Immutable elements + snapshot** | `List.copyOf(listOfImmutableRecords)` | Không | Không, nếu mọi record và trường lồng đều bất biến |
| **Deep immutable snapshot** | Copy cấu trúc và mọi mutable child cần thiết | Không | Không qua bất kỳ alias còn truy cập được |
| **Persisted snapshot** | Artifact immutable + manifest/commit marker | Theo hợp đồng lưu trữ | Đòi serialization/version/commit và reader pin đúng bản |

**Unmodifiable** chỉ nói API collection không cho phép một số thao tác sửa. **Immutable snapshot** còn đòi **giá trị quan sát được** không đổi trong vòng đời snapshot; nếu element mutable hoặc backing storage vẫn bị sửa, điều này không đạt.

### Phản ví dụ: view không phải ảnh chụp

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");           // Vẫn được phép: source là mutable.
System.out.println(view);  // [A, B, C] -> view thay đổi theo source.

try {
    view.add("D");
} catch (UnsupportedOperationException expected) {
    // View ngăn sửa QUA view, không ngăn nguồn gốc bị sửa.
}
```

Nếu bàn giao `view` qua queue tới thread khác trong khi thread nguồn tiếp tục sửa `source`, thiếu đồng bộ có thể dẫn đến **race hoặc hành vi quan sát không ổn định**; wrapper không làm `ArrayList` bên dưới trở thành thread-safe.

### Chụp cấu trúc bằng `List.copyOf`

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> snapshot = List.copyOf(source);

source.add("C");
if (!snapshot.equals(List.of("A", "B"))) {
    throw new AssertionError("Snapshot unexpectedly changed");
}

try {
    snapshot.add("D");
    throw new AssertionError("Mutation should fail");
} catch (UnsupportedOperationException expected) {
    // Không thể thêm phần tử qua snapshot.
}
```

Điều `List.copyOf` bảo đảm ở đây là **cấu trúc snapshot không đổi**. Nó không hứa sẽ tạo một instance vật lý mới trong mọi trường hợp; với đầu vào đã unmodifiable phù hợp, runtime có thể tái sử dụng object. Code không được dựa vào `snapshot != source` để chứng minh isolation, mà phải dựa vào **hợp đồng bất biến của object**.

## 3. Chọn công cụ Java 17 phù hợp

| Công cụ | Kết quả | Null? | Điều cần nhớ |
|---|---|---|---|
| `List.of(...)` | List unmodifiable có phần tử cố định | Không cho phần tử `null` | Tạo danh sách trực tiếp từ giá trị đã biết |
| `List.copyOf(source)` | List snapshot unmodifiable | Không cho phần tử `null` | Snapshot **nông**; phần tử vẫn là tham chiếu |
| `Set.of(...)` | Set unmodifiable | Không cho `null` | Lặp giá trị khi khởi tạo sẽ ném lỗi |
| `Set.copyOf(source)` | Set unmodifiable | Không cho `null` | Có thể loại giá trị trùng; không dùng để phát hiện trùng |
| `Map.of(...)` / `Map.ofEntries(...)` | Map unmodifiable | Không cho key/value `null` | Khóa trùng trong factory gây lỗi |
| `Map.copyOf(source)` | Map snapshot unmodifiable | Không cho key/value `null` | Shallow; value mutable vẫn mutable |
| `Collections.unmodifiableList(source)` | Read-only **view** | Theo nguồn | Alias mutable còn sống ⇒ view còn thay đổi |
| `Collections.unmodifiableMap(source)` | Read-only **view** | Theo nguồn | Không freeze key/value mutable |
| `new ArrayList<>(source)` | Copy cấu trúc nhưng **mutable** | Có thể giữ `null` | Cần bọc/snapshot khi publish |
| `Stream.toList()` (Java 16+) | List unmodifiable theo encounter order, nếu có | Có thể chứa `null` | Không bảo đảm concrete type hay modifiability |
| `Collectors.toUnmodifiableList()` | List unmodifiable | Không cho `null` | Hữu ích ở stream terminal |
| `Collectors.toList()` | Không cam kết type/mutability cụ thể | Phụ thuộc collector contract | **Không** xem là immutable boundary |

Trong Java 17, `List.of`/`copyOf`, `Set.of`/`copyOf` và `Map.of`/`copyOf` là API standard library; không phụ thuộc thư viện third-party. Chọn công cụ theo **ngữ nghĩa**, không theo cảm giác “tên có chữ immutable”.

### Những ngoại lệ cần chủ động xử lý

```java
import java.util.List;
import java.util.Map;
import java.util.Set;

List.of("A", null);         // NullPointerException
List.copyOf(java.util.Arrays.asList("A", null)); // NullPointerException
Set.of("A", "A");           // IllegalArgumentException
Map.of("k", 1, "k", 2);     // IllegalArgumentException

Set<String> unique = Set.copyOf(List.of("A", "A"));
// unique.size() == 1; duplicate không gây exception ở Set.copyOf.
```

Các dòng có exception ở trên **là minh họa những lời gọi sẽ ném lỗi** và không nên chạy liên tiếp khi chưa `try/catch`. Đặc biệt, nếu duplicate event ID là vi phạm data contract, `Set.copyOf` có thể **che giấu số lần xuất hiện**; hãy kiểm uniqueness trước khi chuyển sang Set.

### Encounter order không đồng nghĩa thứ tự ổn định ở mọi collection

- `List.copyOf` và `Stream.toList()` giữ thứ tự phần tử của list/stream có encounter order.
- `Set.copyOf`/`Set.of` không cam kết iteration order ổn định để làm serialization canonical.
- `Map.copyOf` không cam kết encounter order theo insertion order của `LinkedHashMap`.
- Khi output hash/manifest/checksum đòi determinism, hãy **sort theo business key** trước khi serialize hoặc dùng immutable **ordered snapshot** với thứ tự được bảo đảm rõ.

Đừng dùng kết quả iteration của `HashMap` để tạo một checksum nghiệp vụ rồi giả định hash giống nhau qua phiên bản JVM, số worker hoặc lần rebuild.

## 4. `Arrays.asList` và `Collections.unmodifiable*` thường gây hiểu nhầm

`Arrays.asList(array)` tạo danh sách **fixed-size được backed bởi array**:

```java
import java.util.Arrays;
import java.util.List;

String[] codes = {"A", "B"};
List<String> fixedSize = Arrays.asList(codes);
codes[0] = "C";
if (!fixedSize.get(0).equals("C")) {
    throw new AssertionError("List should reflect array changes");
}

fixedSize.set(1, "D");  // Được phép: phần tử trong array đổi.
// fixedSize.add("E") sẽ ném UnsupportedOperationException.
List<String> stable = List.copyOf(fixedSize);
codes[1] = "E";
if (!stable.equals(List.of("C", "D"))) {
    throw new AssertionError("Copied snapshot should be stable");
}
```

**Fixed-size không có nghĩa immutable.** Một `List` không cho `add/remove` nhưng cho `set` vẫn có thể gây sai dữ liệu ở công đoạn tiếp theo.

### Khi nào một unmodifiable view vẫn hữu ích?

Một view có ích khi:

- Nguồn backing collection **chỉ thuộc về một owner** và không bị sửa trong thời gian view được dùng.
- Một API muốn giảm khả năng caller trực tiếp sửa một collection mutable nội bộ, nhưng contract **cố ý cho phép quan sát cập nhật**.
- Có synchronization/protocol rõ ràng cho nguồn và reader; view **không** tự bổ sung synchronization.

Ví dụ dashboard quan sát một **live view** có thể muốn thấy cập nhật. Nhưng một stage output cần tái lập và retry nhất quán **không được** dùng live view chưa chốt làm snapshot.

Một wrapper trên `new ArrayList<>(source)` có thể tạo **snapshot cấu trúc**:

```java
List<String> frozenStructure =
    java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(source)
    );
```

Tuy nhiên, đây vẫn là **shallow snapshot** và có thể chứa mutable elements. Với collection đầu vào không chứa null và phần tử immutable, `List.copyOf` ngắn gọn hơn. Nếu cần cho phép null có nghĩa nghiệp vụ, hãy dùng kiểu **Optional hoặc value object biểu diễn MISSING**; đừng giả định `List.copyOf` nhận null.

## 5. Bất biến nông không bảo vệ được phần tử mutable

Đây là lỗi nghiêm trọng khi mỗi record chứa trạng thái mutable:

```java
import java.util.ArrayList;
import java.util.List;

final class MutableOrder {
    final String orderId;
    long amountCents;

    MutableOrder(String orderId, long amountCents) {
        this.orderId = orderId;
        this.amountCents = amountCents;
    }
}

MutableOrder order = new MutableOrder("O1", 1000L);
List<MutableOrder> snapshot = List.copyOf(List.of(order));
order.amountCents = 9000L;

if (snapshot.get(0).amountCents != 9000L) {
    throw new AssertionError("The element was still mutable");
}
```

List không thay đổi số lượng hoặc tham chiếu, nhưng **giá trị đơn hàng đã đổi** sau khi “bàn giao”. Nếu snapshot đã được tính checksum, ghi vào outbox hoặc gửi tới một thread khác, lần đọc sau có thể thấy số khác.

### Dùng record bất biến cho phần tử

```java
import java.util.List;
import java.util.Objects;

record OrderAmount(String orderId, long amountCents) {
    OrderAmount {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank() || amountCents < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
    }
}

List<OrderAmount> stable = List.copyOf(
    List.of(new OrderAmount("O1", 1000L))
);

// Không có setter để sửa số tiền trong OrderAmount.
// Muốn amount mới, tạo OrderAmount("O1", 9000L)
// và một StageBatch version mới.
```

**Record không mặc nhiên bất biến sâu.** Record với các thành phần là `long`, `String`, `Instant`, các record con chỉ chứa dữ liệu immutable... có thể là immutable value object. Nhưng record chứa `List` mutable, `Map` mutable, `Date`, `byte[]` hoặc một object nghiệp vụ mutable thì **chỉ có các field reference là final**, nội dung bên trong vẫn sửa được.

## 6. Bất biến của nested collections: `Map<Key,List<Row>>`

Một `Map.copyOf` chỉ freeze **cấu trúc map**, không tự freeze mỗi list value:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> t1 = new ArrayList<>(List.of("E1"));
Map<String, List<String>> mutableIndex = new HashMap<>();
mutableIndex.put("T1", t1);
Map<String, List<String>> shallow = Map.copyOf(mutableIndex);

t1.add("E2"); // shallow.get("T1") nay chứa E2.
shallow.get("T1").add("E3"); // Được phép vì value là ArrayList.
```

Muốn **một snapshot cấu trúc lồng nhau** cho một map có key/value không null:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static <K, V> Map<K, List<V>> freezeGrouped(
        Map<K, ? extends List<? extends V>> mutable) {
    Map<K, List<V>> copy = new HashMap<>();
    for (var entry : mutable.entrySet()) {
        copy.put(entry.getKey(), List.copyOf(entry.getValue()));
    }
    return Map.copyOf(copy);
}
```

Đây là hàm **copy hai tầng collection**, không tự copy các object `V`. Nếu `V` là immutable record, nó có thể đủ. Nếu `V` là `MutableOrder`, mỗi row vẫn có thể đổi; cần **deep copy/convert từng row** sang value object immutable trước khi freeze.

### Snapshot không thay thế kiểm uniqueness

Nếu `Map<Key,List<Row>>` được dùng cho join N:1, một key có hai row là **lỗi hợp đồng**. Dùng `List.copyOf` để freeze không sửa được cardinality sai. Ngược lại, với join N:M, danh sách nhiều row là hợp lệ; phải giữ **toàn bộ match và identity của từng row**, không ép map thành `Map<Key,Row>` rồi bỏ bớt.

### Map key cũng phải ổn định

Một object mutable dùng làm khóa `HashMap` có thể đổi `hashCode/equals` sau khi thêm vào map, khiến `get` không tìm thấy. `Map.copyOf` không tự chuyển một key mutable thành immutable key.

Trong DATA_PROCESSING, nên dùng khóa như:

```java
record JoinKey(String tenantId, String sku) {}
record GroupKey(String tenantId, String category,
                java.time.Instant windowStart,
                java.time.Instant windowEnd) {}
```

Từng trường cần được validate, chuẩn hóa và chỉ dùng giá trị immutable, để **khóa join/group không đổi giữa lúc hash, checkpoint và lookup**.

## 7. Defensive copy phải thực hiện ở cả đầu vào lẫn đầu ra

Chỉ copy ở constructor nhưng getter trả tham chiếu mutable sẽ làm lộ state; chỉ copy ở getter nhưng constructor giữ tham chiếu mutable cũng không đủ.

### Mẫu sai với record có `List`

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeBatch(List<String> eventIds) {}
List<String> source = new ArrayList<>(List.of("e1"));
UnsafeBatch bad = new UnsafeBatch(source);
source.add("e2");
// bad.eventIds() đã bị thay đổi, dù record không có setter.
```

### Mẫu đúng khi element immutable

```java
import java.util.List;
import java.util.Objects;

record EventId(String value) {
    EventId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank eventId");
        }
    }
}

record EventBatch(
    String batchId, String sourceSnapshotId, List<EventId> eventIds
) {
    EventBatch {
        Objects.requireNonNull(batchId, "batchId");
        Objects.requireNonNull(sourceSnapshotId, "sourceSnapshotId");
        eventIds = List.copyOf(eventIds);
    }
}
```

Ở compact constructor của record, gán lại tham số `eventIds` làm **field được khởi tạo bằng bản snapshot** sau khi constructor kết thúc. Getter record trả `List` unmodifiable; `EventId` có `String` immutable nên caller không sửa được cấu trúc hoặc nội dung.

### Mẫu có array: cả constructor lẫn getter đều cần copy

```java
import java.util.Objects;

final class BinaryPayload {
    private final byte[] bytes;

    BinaryPayload(byte[] source) {
        this.bytes = Objects.requireNonNull(source).clone();
    }

    byte[] copyBytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}

byte[] input = {1, 2, 3};
BinaryPayload payload = new BinaryPayload(input);
input[0] = 9;
byte[] observed = payload.copyBytes();
observed[1] = 8;
if (payload.copyBytes()[0] != 1
        || payload.copyBytes()[1] != 2) {
    throw new AssertionError("Mutable bytes escaped");
}
```

**Đừng dùng record chứa `byte[]` rồi mặc định `equals` so nội dung bytes.** Mặc định so sánh component array dùng reference identity, không phải `Arrays.equals`. Nếu cần value semantics theo byte, thiết kế class bất biến có `Arrays.equals/hashCode` phù hợp hoặc lưu digest và chính sách xác minh; vẫn phải copy mảng khi nhận/trả.

## 8. Stream API: terminal operation nào tạo boundary bất biến?

Trong Java 17, Stream API thường kết thúc bằng `collect` hoặc `toList`. Nhưng **không được suy** tính bất biến từ việc pipeline viết theo kiểu hàm.

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("  sku-a ", "SKU-B", "sku-a");

List<String> immutable = source.stream()
    .map(String::strip)
    .map(String::toUpperCase)
    .toList(); // Java 17: unmodifiable list.

List<String> alsoImmutable = source.stream()
    .map(String::strip)
    .collect(Collectors.toUnmodifiableList());

List<String> unspecifiedMutability = source.stream()
    .map(String::strip)
    .collect(Collectors.toList());

// Không coi unspecifiedMutability là boundary bất biến:
// Collectors.toList() không cam kết kết quả có/không có setter.
```

**Lưu ý:**

- `Stream.toList()` giữ encounter order khi nguồn có encounter order, nhưng không cam kết concrete list type và có thể chứa `null`. `Collectors.toUnmodifiableList()` không chấp nhận `null`.
- Các thao tác trung gian `map/filter` là lazy; chỉ khi terminal operation thực thi mới có danh sách kết quả. Đừng giữ Stream có nguồn mutable rồi bắt đầu xử lý sau khi thread khác sửa nguồn.
- Không dựa vào `Collectors.toList()` hiện tại thường trả `ArrayList` như một hợp đồng API; đặc tả không bảo đảm loại, thread safety hay mutability.
- Dùng `toList()` trên `Stream<MutableOrder>` cũng chỉ đóng băng **cấu trúc list**, không đóng băng từng `MutableOrder`.

### Đảm bảo lambda không sửa input chia sẻ

```java
// SAI nếu input được chia sẻ hoặc stream chạy song song:
// sourceOrders.parallelStream().forEach(row -> sharedMap.put(...));

// Tốt hơn với phép biến đổi thuần:
// var normalized = inputSnapshot.rows().stream()
//     .map(this::normalizeIntoImmutableRecord)
//     .toList();
```

Các hàm `map` nên **không có side effect** trên shared state, đặc biệt khi dùng `parallelStream`. Một collection đầu ra unmodifiable không làm các side effect trong lambda trở thành thread-safe hoặc idempotent. Với collector song song, accumulator/combiner phải tuân thủ đúng hợp đồng associativity và không lộ mutable state cho stage khác trước khi hoàn tất.

### Group bằng collector rồi freeze cả map lẫn list

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Row(String group, String eventId) {}
List<Row> input = List.of(
    new Row("A", "e1"),
    new Row("A", "e2"),
    new Row("B", "e3")
);

// groupingBy thường tạo map + list mutable; phải freeze trước bàn giao.
Map<String, List<Row>> working =
    input.stream().collect(Collectors.groupingBy(Row::group));

Map<String, List<Row>> groups = new HashMap<>();
working.forEach((group, rows) ->
    groups.put(group, List.copyOf(rows))
);
Map<String, List<Row>> snapshot = Map.copyOf(groups);

working.get("A").clear(); // Không làm thay đổi snapshot.
if (snapshot.get("A").size() != 2) {
    throw new AssertionError("Nested snapshot was not isolated");
}
```

Để có code ngắn hơn, có thể dùng `Collectors.collectingAndThen` ở đúng mức:

```java
import static java.util.stream.Collectors.*;

Map<String, List<Row>> groupedSnapshot = input.stream()
    .collect(collectingAndThen(
        groupingBy(Row::group, toUnmodifiableList()),
        Map::copyOf
    ));
```

**Không phải mọi downstream collector đều cho trạng thái bất biến sâu.** Với grouping thành `Map<Key,MutableSummary>`, `Map.copyOf` vẫn giữ cùng `MutableSummary`; cần chuyển sang immutable `Summary` trước khi xuất kết quả.

### Map collector phải kiểm collision

```java
import java.util.Map;
import java.util.stream.Collectors;

record Reference(String tenant, String sku, String category) {}
record RefKey(String tenant, String sku) {}

var catalog = List.of(
    new Reference("T1", "SKU-A", "BOOK"),
    new Reference("T2", "SKU-A", "DEVICE")
);

Map<RefKey, Reference> byKey = catalog.stream()
    .collect(Collectors.toUnmodifiableMap(
        r -> new RefKey(r.tenant(), r.sku()),
        r -> r
    ));
```

`Collectors.toUnmodifiableMap` không chấp nhận null keys/values và **ném `IllegalStateException` nếu trùng key mà không có merge function**. Trong hợp đồng Catalog N:1, đó có thể là lựa chọn **tốt hơn** dùng một merge function “lấy bản mới nhất” không có version/tie-break. Với N:M, phải đổi cấu trúc thành `Map<Key,List<Reference>>`, giữ đủ các match.

## 9. Ví dụ Java 17 đầy đủ: snapshot bất biến qua normalize → enrich → aggregate

Ví dụ tiếp theo có thể đặt toàn bộ trong một file **`ImmutablePipelineDemo.java`** và chạy bằng Java 17. Dữ liệu có ba đơn hàng của hai tenant, Catalog N:1 theo `(tenantId,sku)`, hai cửa sổ giờ và ba kết quả nhóm. Mỗi boundary dùng immutable record + `List.copyOf`/`Map.copyOf`, trong khi stage tổng hợp dùng `HashMap` **cục bộ** để cộng hiệu quả.

Các hợp đồng:

1. **RawOrder** thuộc một snapshot nguồn; `sourceSnapshotId` ổn định qua retry.
2. **Normalize** tạo `CanonicalOrder` mới, validate/dedup `eventId` trong batch, chuẩn hóa `sku` theo `Locale.ROOT`.
3. **Enrich** tra `CatalogSnapshot` N:1 bất biến và **fail** nếu thiếu reference; bài đang chọn chính sách không phát kết quả thiếu reference, production có thể dùng reject/LEFT JOIN riêng.
4. **Aggregate** chia theo tenant, category và cửa sổ giờ UTC; dùng `Math.multiplyExact` và `Math.addExact` cho tiền.
5. **Publish** nhận `AggregationSnapshot` với input/reference provenance; sink còn cần idempotency/version/checkpoint ở hệ thật.

### 9.1. Mã chạy độc lập

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ImmutablePipelineDemo {
    private ImmutablePipelineDemo() {}

    record RawOrder(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents, Instant eventTime
    ) {
        RawOrder {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(eventTime, "eventTime");
            if (eventId.isBlank() || tenantId.isBlank()
                    || sku.isBlank() || units <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record JoinKey(String tenantId, String sku) {
        JoinKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid join key");
            }
        }
    }

    record CanonicalOrder(
        String eventId, JoinKey key, long units,
        long unitPriceCents, Instant eventTime
    ) {}

    record EnrichedOrder(CanonicalOrder order, String category) {}

    record GroupKey(
        String tenantId, String category,
        Instant windowStart, Instant windowEnd
    ) {}

    record Totals(long eventCount, long totalCents) {}

    record StageBatch<T>(
        String sourceSnapshotId, String transformVersion, List<T> rows
    ) {
        StageBatch {
            Objects.requireNonNull(sourceSnapshotId, "sourceSnapshotId");
            Objects.requireNonNull(transformVersion, "transformVersion");
            rows = List.copyOf(rows); // Defensive snapshot tại boundary.
        }
    }

    record CatalogSnapshot(
        String referenceSnapshotId, Map<JoinKey, String> categories
    ) {
        CatalogSnapshot {
            Objects.requireNonNull(referenceSnapshotId);
            categories = Map.copyOf(categories);
        }
    }

    record AggregationSnapshot(
        String sourceSnapshotId, String transformVersion,
        String referenceSnapshotId, Map<GroupKey, Totals> totals
    ) {
        AggregationSnapshot {
            Objects.requireNonNull(sourceSnapshotId);
            Objects.requireNonNull(transformVersion);
            Objects.requireNonNull(referenceSnapshotId);
            totals = Map.copyOf(totals);
        }
    }

    static StageBatch<CanonicalOrder> normalize(
            StageBatch<RawOrder> input) {
        Set<String> seen = new HashSet<>();
        List<CanonicalOrder> normalized = new ArrayList<>();

        for (RawOrder raw : input.rows()) {
            // Dedup theo eventId trong CHÍNH batch, không theo amount.
            if (!seen.add(raw.eventId())) {
                throw new IllegalStateException(
                    "Duplicate eventId: " + raw.eventId()
                );
            }
            JoinKey key = new JoinKey(
                raw.tenantId().strip(),
                raw.sku().strip().toUpperCase(Locale.ROOT)
            );
            normalized.add(new CanonicalOrder(
                raw.eventId(), key,
                raw.units(), raw.unitPriceCents(), raw.eventTime()
            ));
        }
        return new StageBatch<>(
            input.sourceSnapshotId(),
            input.transformVersion(),
            normalized
        );
    }

    static StageBatch<EnrichedOrder> enrich(
            StageBatch<CanonicalOrder> canonical,
            CatalogSnapshot reference) {
        List<EnrichedOrder> enriched = canonical.rows().stream()
            .map(row -> {
                String category = reference.categories().get(row.key());
                if (category == null) {
                    throw new IllegalStateException(
                        "Missing catalog key: " + row.key()
                    );
                }
                return new EnrichedOrder(row, category);
            })
            .toList(); // Unmodifiable danh sách, element là record.

        return new StageBatch<>(
            canonical.sourceSnapshotId(),
            canonical.transformVersion(),
            enriched
        );
    }

    static AggregationSnapshot aggregate(
            StageBatch<EnrichedOrder> rows,
            CatalogSnapshot reference) {
        Map<GroupKey, Totals> acc = new HashMap<>();
        for (EnrichedOrder enriched : rows.rows()) {
            CanonicalOrder order = enriched.order();
            Instant start =
                order.eventTime().truncatedTo(ChronoUnit.HOURS);
            GroupKey key = new GroupKey(
                order.key().tenantId(),
                enriched.category(),
                start, start.plus(1, ChronoUnit.HOURS)
            );
            long amount = Math.multiplyExact(
                order.units(), order.unitPriceCents()
            );
            acc.merge(
                key, new Totals(1L, amount),
                (left, right) -> new Totals(
                    Math.addExact(
                        left.eventCount(), right.eventCount()
                    ),
                    Math.addExact(
                        left.totalCents(), right.totalCents()
                    )
                )
            );
        }
        // Không trả acc mutable cho bên nhận.
        return new AggregationSnapshot(
            rows.sourceSnapshotId(), rows.transformVersion(),
            reference.referenceSnapshotId(), acc
        );
    }

    public static void main(String[] args) {
        Instant at = Instant.parse("2026-11-28T10:15:00Z");
        List<RawOrder> mutableInput = new ArrayList<>(List.of(
            new RawOrder("e1", "T1", " sku-a ", 2, 500, at),
            new RawOrder("e2", "T1", "SKU-B", 1, 2000, at),
            new RawOrder("e3", "T2", "SKU-A", 3, 100, at)
        ));
        StageBatch<RawOrder> input = new StageBatch<>(
            "source-S1", "transform-v1", mutableInput
        );

        Map<JoinKey, String> mutableCatalog = new HashMap<>();
        mutableCatalog.put(new JoinKey("T1", "SKU-A"), "BOOK");
        mutableCatalog.put(new JoinKey("T1", "SKU-B"), "OFFICE");
        mutableCatalog.put(new JoinKey("T2", "SKU-A"), "DEVICE");
        CatalogSnapshot catalog =
            new CatalogSnapshot("catalog-v1", mutableCatalog);

        // Nguồn thay đổi SAU khi chuyển giao.
        mutableInput.clear();
        mutableCatalog.clear();

        if (input.rows().size() != 3
                || catalog.categories().size() != 3) {
            throw new AssertionError("Input alias leaked");
        }
        StageBatch<CanonicalOrder> canonical = normalize(input);
        StageBatch<EnrichedOrder> enriched = enrich(canonical, catalog);

        ExecutorService workers = Executors.newFixedThreadPool(2);
        AggregationSnapshot result;
        try {
            // Dữ liệu chia sẻ qua executor không bị producer sửa.
            result = CompletableFuture.supplyAsync(
                () -> aggregate(enriched, catalog), workers
            ).join();
        } finally {
            workers.shutdown();
        }

        Instant start = at.truncatedTo(ChronoUnit.HOURS);
        Totals books = result.totals().get(
            new GroupKey("T1", "BOOK", start,
                         start.plus(1, ChronoUnit.HOURS))
        );
        Totals office = result.totals().get(
            new GroupKey("T1", "OFFICE", start,
                         start.plus(1, ChronoUnit.HOURS))
        );
        Totals device = result.totals().get(
            new GroupKey("T2", "DEVICE", start,
                         start.plus(1, ChronoUnit.HOURS))
        );

        if (result.totals().size() != 3
                || !books.equals(new Totals(1, 1000))
                || !office.equals(new Totals(1, 2000))
                || !device.equals(new Totals(1, 300))
                || !result.referenceSnapshotId().equals("catalog-v1")) {
            throw new AssertionError("Incorrect pipeline output");
        }

        try {
            result.totals().clear();
            throw new AssertionError("Result should be immutable");
        } catch (UnsupportedOperationException expected) {
            // Map kết quả không cho phép sửa cấu trúc.
        }
        System.out.println("3 immutable groups, total=3300 cents.");
    }
}
```

### 9.2. Tại sao đây là boundary bất biến?

| Công đoạn | Dữ liệu mutable dùng nội bộ | Dữ liệu đã đóng băng khi bàn giao |
|---|---|---|
| Source | `mutableInput` | `StageBatch<RawOrder>` có `List.copyOf` |
| Reference loader | `mutableCatalog` | `CatalogSnapshot` có `Map.copyOf` |
| Normalize | `HashSet` kiểm duplicate, `ArrayList` build output | `StageBatch<CanonicalOrder>` |
| Enrich | Local `Stream` + lookup | `StageBatch<EnrichedOrder>` |
| Aggregate | `HashMap<GroupKey,Totals>` cục bộ | `AggregationSnapshot` có `Map.copyOf` |
| Async executor | Thread pool nhận reference tới snapshots | Các object không bị producer sửa sau submit |

Mọi row trong ví dụ là record chỉ gồm `String`, `long`, `Instant` hoặc các record con cũng chứa immutable values. Không có `byte[]`, `Date`, mutable list trong record hay reference tới mutable state. Vì vậy **shallow copy của collection đã đủ cho cấu trúc value object cụ thể này**.

Ngược lại, nếu `RawOrder` chứa `Map<String,Object> attributes` có object mutable, chỉ `List.copyOf` ở `StageBatch` **không còn đủ**. Phải chuyển attributes sang schema typed immutable và defensive-copy các nhánh nested trước boundary.

### 9.3. Điều ví dụ không chứng minh

- Không có snapshot/checkpoint bền hoặc serialization qua network; `List.copyOf` chỉ là hợp đồng object trong Java heap.
- Không có idempotent sink/transaction; `AggregationSnapshot` có thể được ghi lặp nếu nguồn replay, trừ khi sink dùng stable result key/output version.
- `HashSet` chỉ phát hiện duplicate **trong batch**, không chống replay cùng eventId ở batch khác.
- Không có late-event, CDC UPDATE/DELETE, sliding/session windows hoặc out-of-order revision; ứng dụng thật cần keyed state, watermark/timer và retraction/version guard.
- Thiếu catalog là **lỗi** trong bài toán này, không phải lựa chọn duy nhất: LEFT JOIN có thể xuất unmatched với status riêng.
- Không có backpressure hoặc spill; input nhỏ, giữ toàn bộ trong RAM. Với dữ liệu lớn cần chunk, bounded buffer và stream processing phù hợp.

### 9.4. Vì sao không chuyển mọi stage thành immutable update một phần tử?

Nếu mỗi event append vào `List.copyOf(old + new)`, việc sao chép có thể tốn O(n) mỗi lần, dẫn tới tổng O(n²) cho n event trong cách cài đặt đơn giản. Ví dụ chọn **mutable accumulator độc quyền trong một stage**, rồi snapshot **một lần tại ranh giới batch/window**. Đây là điểm cân bằng giữa tính rõ ràng và hiệu năng.

## 10. Đóng băng đúng thời điểm: trước async handoff

Một phản ví dụ với task bất đồng bộ:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> work = new ArrayList<>(List.of("E1"));
var future = CompletableFuture.supplyAsync(() -> work.size());
work.add("E2");
// future có thể đọc 1 hoặc 2; ArrayList bị chia sẻ không đồng bộ.
```

Giá trị `future.join()` **không có kết quả xác định** cho nghiệp vụ: task có thể chạy trước/sau sửa, và đọc/ghi chung `ArrayList` không đồng bộ còn tạo data race.

Chốt snapshot **trước** khi submit:

```java
List<String> immutableWork = List.copyOf(work);
var safeFuture = CompletableFuture.supplyAsync(
    () -> immutableWork.size()
);
work.add("E3");
int size = safeFuture.join(); // Bằng kích thước khi snapshot được tạo.
```

Với `immutableWork` chỉ chứa `String` immutable, một thread khác không thể thay nội dung snapshot qua alias. Nhưng việc chia sẻ `List<MutableRecord>` vẫn không an toàn; cần đóng băng **phần tử** trước.

### Safe publication và Java Memory Model

Trong Java, việc dùng một cấu trúc immutable **không thay thế** cơ chế chuyển giao reference giữa thread một cách an toàn. Dùng `ExecutorService.submit`/`execute`, `BlockingQueue.put/take`, `CompletableFuture`, `volatile` hoặc synchronization đúng theo hợp đồng **happens-before** của công cụ tương ứng.

- Tạo object/collection snapshot xong rồi submit task; các thao tác trước `ExecutorService.submit` được công bố đến task theo memory consistency effects của `ExecutorService`.
- Không viết một reference tới buffer chưa hoàn tất vào shared plain field và cho thread khác polling không đồng bộ; `final` fields có semantics đặc biệt nhưng không tạo giao thức handoff hoàn chỉnh cho toàn state.
- Sau khi submit immutable snapshot, producer **không được sửa mutable object nào vẫn được snapshot tham chiếu**.
- Không dùng `Collections.synchronizedList` như một deep immutable snapshot: nó cung cấp đồng bộ cho những thao tác qua wrapper, nhưng backing values còn thay đổi và iteration có quy tắc synchronization riêng.
- Đối với mutable keyed state, có thể dùng single-writer owner, lock hoặc atomic `ConcurrentHashMap.compute`, rồi **copy sang immutable output** trước khi chia sẻ rộng.

### Ranh giới chuyển giữa hai thread và giữa hai máy khác nhau

`List.copyOf` tạo object trong JVM. Qua network, ta serialize dữ liệu thành bytes; nơi nhận cần deserialize/validate schema và tạo **new immutable objects** cho boundary của nó. Việc một thread không sửa object cục bộ **không** tự bảo đảm request gửi qua mạng chỉ một lần, đến đúng thứ tự hoặc checkpoint nhất quán.

## 11. Mutable accumulator nội bộ, immutable result bên ngoài

Một công đoạn tổng hợp có thể cần cập nhật hàng triệu lần. Bắt nó tạo một `Map.copyOf` mới sau **mỗi event** có thể tốn thời gian/bộ nhớ không cần thiết. Thiết kế thường là:

```text
Operator ownership (single-writer hoặc phối hợp khóa)
    |
    +-- mutable map/keyed state
    +-- process event 1,2,3,... trong một boundary
    +-- validate count/sum/dedup/version
    |
    +--> freeze immutable result snapshot vN
           |
           +--> publish to sink
           +--> handoff to another thread
           +--> serialize checkpoint/output
    |
    +-- tiếp tục xử lý events -> state vN+1
         snapshot vN phải còn nguyên
```

Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;

record Stats(long count, long cents) {}

Map<String, Stats> working = new HashMap<>();
working.merge("BOOK", new Stats(1, 1000),
    (a, b) -> new Stats(
        Math.addExact(a.count(), b.count()),
        Math.addExact(a.cents(), b.cents())
    ));

Map<String, Stats> version1 = Map.copyOf(working);
working.merge("BOOK", new Stats(1, 2000),
    (a, b) -> new Stats(
        Math.addExact(a.count(), b.count()),
        Math.addExact(a.cents(), b.cents())
    ));
Map<String, Stats> version2 = Map.copyOf(working);

if (!version1.get("BOOK").equals(new Stats(1, 1000))
        || !version2.get("BOOK").equals(new Stats(2, 3000))) {
    throw new AssertionError("Published snapshot was modified");
}
```

Đoạn mã an toàn vì `Stats` là immutable record; nếu thay value bằng `LongAdder` hoặc một accumulator mutable và `Map.copyOf(working)`, **cả hai bản map vẫn có thể trỏ tới cùng accumulator đang tăng**. Hãy **chuyển mutable counters thành `Stats` snapshot** trước khi publish.

### Tính nhất quán giữa nhiều key

Nếu một worker giữ `HashMap` và thread khác gọi `Map.copyOf` cùng lúc worker đang update, việc sao chép **không tự tạo ảnh chụp nhất quán**: có thể gặp race, exception hoặc kết quả pha trộn. Tạo snapshot:

- Bên trong **cùng thread owner** tại một ranh giới xử lý;
- Hoặc khi đang giữ lock/read-write lock phù hợp;
- Hoặc bằng cơ chế state backend snapshot/COW mà runtime bảo đảm;
- Hoặc bằng immutable persistent state/atomic root reference khi thiết kế đúng.

**Không gọi `Map.copyOf` từ một thread phụ rồi cho rằng nó là atomic snapshot của một map mutable đang bị sửa đồng thời.**

### Snapshot là một phiên bản, không phải “dừng mọi thay đổi mãi mãi”

Một pipeline streaming có thể tạo immutable output v1, v2, v3 cho cùng window khi có late events. Bất biến nghĩa là **v1 không đổi sau khi phát**, không có nghĩa **không được phát v2**. Sink dùng result key + version để xác định phiên bản đang có hiệu lực; không cộng cả ba version như ba khoản tiền độc lập.

## 12. List hay Map? Chọn theo phép xử lý và contract

Không nên đổi mọi collection thành `Set` để “chống trùng” hoặc `Map` để “tra nhanh”. Chọn **mô hình nghiệp vụ** trước:

| Nhu cầu | Collection nội bộ | Boundary snapshot | Rủi ro cần xét |
|---|---|---|---|
| Giữ thứ tự event trong batch | `ArrayList<Event>` | `List.copyOf` | Element immutable, encounter order ổn định |
| Tra reference N:1 | `HashMap<JoinKey,Ref>` | `Map.copyOf` | Phát hiện duplicate key, đúng tenant/version |
| Join N:M | `Map<Key,ArrayList<Ref>>` | `Map<Key,List<Ref>>` freeze từng list | Không bỏ match hợp lệ |
| Dedup event IDs | `HashSet<EventId>` | `Set.copyOf` nếu cần publish state | Set chỉ giữ identity, không giữ số lần duplicate |
| Group by window | `Map<GroupKey,MutableStats>` | `Map<GroupKey,Stats>` immutable | Chốt snapshot đúng watermark/version |
| Sorted report | `TreeMap<Key,Result>` | Immutable sorted sequence hoặc guarded ordered view | `Map.copyOf` không bảo toàn thứ tự |
| Pending join | `Map<Key,Deque<Pending>>` | Deep immutable pending snapshot | Không mất event/time/version |
| Top-K | `PriorityQueue<Candidate>` | `List.copyOf` sau sort theo comparator | Queue iteration không phải sorted output |
| Per-key latest CDC | `HashMap<EntityKey,VersionedEntity>` | `Map.copyOf` với immutable values | Revision guard và tombstone |
| Multi-value mapping | `Map<Key, List<Value>>` | Nested immutable map/list | Mutable elements vẫn nguy hiểm |

### `HashMap` không được “giữ nguyên” bằng cách public API chỉ trả `Map`

Một phương thức trả kiểu `Map<K,V>` có thể trả reference tới `HashMap` nội bộ:

```java
final class UnsafeCatalog {
    private final Map<String, String> rows = new HashMap<>();
    Map<String, String> export() { return rows; } // Lộ mutable state.
}
```

Đổi chữ ký thành `Map<String,String>` không hạn chế caller `put/clear`. Có hai hướng đúng tùy hợp đồng:

```java
final class CatalogStore {
    private final Map<String, String> working = new HashMap<>();

    synchronized void put(String key, String value) {
        working.put(key, value);
    }

    synchronized Map<String, String> snapshot() {
        return Map.copyOf(working);
    }
}
```

Ở ví dụ này, `synchronized` bảo đảm thao tác `put` và snapshot không đồng thời **trong cùng store**; `String` values immutable. Nhưng callback khác nhận trực tiếp `working` hoặc mutation không qua lock sẽ phá bảo đảm. Trong production, bám vào ownership protocol và snapshot version, không chỉ một method `synchronized` rời rạc.

### Tránh biến event stream thành `Set` nếu duplicate có ý nghĩa

Hai bản ghi có cùng `amount=1000` nhưng eventId khác nhau là hai giao dịch hợp lệ. Hai lần giao lại cùng `eventId` là duplicate delivery, có thể cần dedup. Nếu chuyển `List<Order>` thành `Set<Order>` theo `equals` toàn record, kết quả phụ thuộc cách `equals/hashCode` định nghĩa và có thể **không tương ứng với business event identity**.

Hợp đồng dedup phải tách:

- **Delivery identity** hoặc source position;
- **Business event identity**;
- **Entity ID/revision**;
- **Content equality**.

Bất biến collection giữ nguyên dữ liệu được nhận; nó không quyết định bản nào là duplicate nghiệp vụ.

## 13. Incremental và CDC: tạo phiên bản mới, không sửa bản đã công bố

Giả sử projection trạng thái khách hàng có:

```text
entity=KH01, revision=5, tier=STANDARD
entity=KH02, revision=2, tier=GOLD
```

Khi CDC update `KH01` lên revision 6, không nên lấy object `Customer` mutable từ snapshot v5 rồi sửa `tier` trực tiếp. Làm vậy có thể khiến **snapshot v5** trong cache/report thay đổi ngoài ý muốn.

### Immutable after-image với revision guard

```java
import java.util.HashMap;
import java.util.Map;

record CustomerState(long revision, String tier, boolean deleted) {}

Map<String, CustomerState> current = new HashMap<>();
current.put("KH01", new CustomerState(5, "STANDARD", false));

Map<String, CustomerState> snapshotV5 = Map.copyOf(current);

CustomerState incoming = new CustomerState(6, "GOLD", false);
current.compute("KH01", (key, old) -> {
    if (old != null && incoming.revision() <= old.revision()) {
        // Trong ví dụ không tự cho cùng revision khác payload ghi đè.
        return old;
    }
    return incoming;
});
Map<String, CustomerState> snapshotV6 = Map.copyOf(current);

if (!snapshotV5.get("KH01").tier().equals("STANDARD")
        || !snapshotV6.get("KH01").tier().equals("GOLD")) {
    throw new AssertionError("Historical version was changed");
}
```

**Đây chỉ là ví dụ local** về snapshot. Với CDC đúng, cần kiểm riêng:

1. **Cùng revision + cùng event/payload** ⇒ replay không tạo hiệu lực mới.
2. **Cùng revision + payload khác** ⇒ CONFLICT, không âm thầm bỏ qua.
3. **Revision thấp hơn** ⇒ stale, không ghi lùi.
4. **Revision cao hơn nhưng thiếu chuỗi patch** ⇒ có thể cần gap detection/replay.
5. **DELETE/tombstone** ⇒ giữ revision fence để UPSERT cũ không làm entity sống lại.

Nếu lưu `Map.copyOf(current)` trước khi consumer checkpoint/commit sink, phiên bản trong RAM có thể được chụp đúng nhưng **chưa bền**; cần snapshot/commit protocol tương ứng với source offset và output.

### Khi group key thay đổi

Một entity chuyển từ category BOOK sang MEDIA và amount từ 1.000 lên 1.500 cent cần:

```text
old contribution: BOOK  +1000
new contribution: MEDIA +1500

atomic transition hoặc idempotent effect ledger:
  BOOK  -1000
  MEDIA +1500
  entity revision -> 6
```

Hai snapshot `Map.copyOf` trước/sau chuyển chỉ giúp **consumer không thấy object mutable bị sửa**, nhưng **không tự tạo atomicity xuyên hai group hoặc hai sinks**. Đảm bảo chuyển đóng góp và version state bằng transaction/keyed state checkpoint/outbox theo runtime. Bất biến là nền tảng cho replay/diff, không thay thế giao dịch.

## 14. Streaming: event-time window và bản kết quả bất biến

Một streaming operator có thể giữ `HashMap<WindowKey,MutableAccumulator>` và xử lý event liên tục. Chỉ tại ranh giới phát **INITIAL**, **UPDATE**, **FINAL**, nó tạo snapshot:

```text
Input events            Window state                 Emitted immutable result
e1 at 10:01 --------> count=1,total=1000
e2 at 10:04 --------> count=2,total=3000
watermark 10:05 ------------------------------------> v1 INITIAL  (2,3000)
late e3 at 10:03 ---> count=3,total=4000
watermark 10:06 ------------------------------------> v2 UPDATE   (3,4000)
watermark 10:07 ------------------------------------> v3 FINAL    (3,4000)
```

Bản v1 đã phát **phải ở mãi (2,3000)** khi operator nội bộ cập nhật state thành (3,4000). Nếu v1 giữ tham chiếu tới `MutableAccumulator`, sink đang serialize v1 có thể nhìn thấy 3/4000 và báo sai version.

### Value object cho kết quả cửa sổ

```java
import java.time.Instant;
import java.util.Map;

record WindowKey(
    String tenantId, String group,
    Instant startInclusive, Instant endExclusive
) {}

record WindowResult(
    long resultVersion, long eventCount,
    long totalCents, boolean isFinal
) {}

record WindowPublication(
    String sourceSnapshotId,
    String transformVersion,
    Map<WindowKey, WindowResult> values
) {
    WindowPublication {
        values = Map.copyOf(values);
    }
}
```

Một `WindowPublication` dùng `Map.copyOf` bảo vệ cấu trúc map; `WindowKey` và `WindowResult` là record với immutable fields. Dù vậy, một cửa sổ bị trigger có thể có update tiếp; mỗi update phải tạo **`WindowResult` mới với version mới**. Khi ghi vào sink, dùng `(tenant,group,start,end)` làm result key và `resultVersion` làm version guard; **không cộng tổng của v1, v2 và v3**.

### Allowed lateness là hợp đồng, không phải thời gian xóa map tùy tiện

Khi watermark/allowed lateness cho phép correction, operator phải giữ state hoặc thông tin cần tái tính cho đến mốc đúng. Nếu quá hạn thì phải có late/rejected/backfill path. Bất biến collection không cho biết **khi nào được dọn state**; đó là chính sách thời gian nghiệp vụ.

### Tách checkpoint state với output snapshot

Một **immutable emitted result** dùng cho sink và một **checkpointed keyed state** là hai mục tiêu khác nhau:

- Output snapshot cần version/payload ổn định cho idempotent publish/retry.
- Checkpoint cần state + source offsets + watermark/timers + dedup/revision markers nhất quán.
- Nếu operator crash sau khi sink đã ghi v2 nhưng trước checkpoint, v2 có thể phát lại; sink phải xử lý idempotency/version.
- Nếu checkpoint tiến trước khi output v2 được lưu an toàn, có thể mất correction.

Không coi `Map.copyOf` là checkpoint bền: đó chỉ là object snapshot trong Java heap.

## 15. Join/enrichment: reference snapshot và input snapshot phải khớp

Một công đoạn join thường có hai đầu vào:

```text
Order batch (source-S1) --------+
                               |-- enrich --> output
Catalog reference (catalog-v3)-+
```

Nếu Catalog đang được cập nhật khi join chạy, chỉ copy input orders bất biến **chưa đủ**. Công đoạn cần **reference snapshot bất biến có ID**. Ví dụ worker A đọc Catalog v3 và worker B đọc Catalog v4 cho cùng batch, output có thể khác theo worker dù fact giống nhau.

### Bọc catalog với snapshot ID

```java
import java.util.Map;
import java.util.Objects;

record CatalogVersion(
    String version, Map<JoinKey, String> categoryByKey
) {
    CatalogVersion {
        Objects.requireNonNull(version);
        categoryByKey = Map.copyOf(categoryByKey);
    }
}
```

Đây là snippet giả định `JoinKey` đã được định nghĩa ở bài hoặc trong class sử dụng; `JoinKey` phải là immutable key và dùng cùng tenant/namespace ở hai phía. Snapshot ID **không tự kiểm chứng toàn bộ content**; trong hệ phân tán cần checksum, schema/transform version và protocol tải/activate snapshot nhất quán.

### Không “freeze” một bảng sai cardinality

Nếu catalog được kỳ vọng N:1 nhưng hai bản ghi cùng `(tenant,sku)` tồn tại, việc `Collectors.toMap` dùng merge function lấy “last” theo encounter order không xác định **không làm dữ liệu đúng**. Nên fail/quarantine theo data contract hoặc dùng quy tắc tie-break version/effective time rõ.

Với join N:M, group values thành `List<Reference>`, freeze từng list và giữ **row identity**; không ép về một value. Bất biến làm output có thể tái lập hơn, nhưng không thay thế kiểm join fan-out, skew và count/bytes.

### Broadcast join và mutable reference

Một broadcast hash index nhiều worker có thể dùng bản sao immutable:

- Mọi worker nhận **cùng version/hash** của reference.
- Mỗi worker xây/chốt index tại boundary; không dùng live mutable map đang refresh nửa chừng.
- Khi reference đổi v3→v4, tạo snapshot mới rồi **atomic activation** theo epoch/barrier.
- Những event cần join as-of v3 vẫn dùng v3 theo event-time policy, không bị kéo sang v4 chỉ vì object reference trong cache đổi.

Nếu reference chứa customer data/tenant-specific fields, việc broadcast snapshot còn phải tuân quyền truy cập và bảo vệ dữ liệu; immutable không đồng nghĩa an toàn về quyền riêng tư.

## 16. Batch và incremental: snapshot đầu vào khác checkpoint tiến độ

Với batch hữu hạn, stage có thể nhận `List<CanonicalOrder>` đã snapshot rồi xử lý từng chunk. Nhưng một chunk có thể **tính xong trong RAM** mà chưa **ghi output bền**. Điều này dẫn đến ba loại “bất biến” khác:

| Thành phần | Bằng chứng cần thiết | Chỉ `List.copyOf` có đủ không? |
|---|---|---|
| Input stage không bị sửa | Immutable elements + snapshot + safe handoff | Có thể đủ trong cùng JVM |
| Intermediate artifact bền | Serialization/manifest/checksum/version đã commit | Không |
| Output sink có hiệu lực một lần | Stable result key, idempotency/transaction, receipt | Không |
| Source progress/chunk checkpoint | Persisted offset/range sau các nghĩa vụ cần thiết | Không |

Ví dụ:

```text
Source snapshot S1, chunk [100,200)
   |
   v
StageBatch canonical (immutable trong RAM)
   |
   v
StageBatch enriched (immutable, reference catalog-v3)
   |
   v
Output staging (có manifest/checksum)
   |
   v
Sink commit result (stable runId/chunkId/version)
   |
   v
Checkpoint nextOffset=200
```

Nếu worker chết sau khi sink commit mà trước checkpoint, chunk `[100,200)` sẽ được đọc lại; collection immutable giúp **cùng input tạo lại cùng value**, nhưng **sink còn phải chống ghi lặp**. Nếu checkpoint đi trước sink và worker chết, dữ liệu có thể bị mất. Không đánh dấu chunk “DONE” chỉ vì `Stream.toList()` đã hoàn tất.

### Một batch cần coverage, không chỉ snapshot immutable

Giả sử có các chunk:

```text
[0,100)   DONE
[100,200) RUNNING
[200,300) DONE
[300,400) DONE
```

Việc mỗi chunk giữ `List.copyOf` không chứng minh đầu vào `[100,400)` đã hoàn tất. Muốn nâng checkpoint tuần tự, **frontier liên tục** chỉ được đến 100. Với snapshot đầu ra có nhiều part, manifest phải xác nhận đủ tất cả phần bắt buộc; không lấy `maxCompletedOffset=400` làm bằng chứng không có lỗ hổng.

### Thay đổi source/reference snapshot giữa replay

Nếu một chunk được replay với cùng `chunkId` nhưng Catalog đã đổi từ v3 sang v4, phép enrich có thể cho output khác. Một snapshot immutable giúp cố định version **trong một attempt**, còn hệ cần giữ/pin reference version **giữa nhiều attempts** hoặc chủ động tạo một run/correction mới. Nếu cùng output key nhưng payload khác, báo conflict/version change theo contract, không âm thầm overwrite.

## 17. Phân tán: immutable payload và protocol truyền dữ liệu

Khi worker A gửi stage output sang worker B:

```text
Worker A                            Worker B
  StageBatch immutable
       |
  serialize(schema v3)
       |
       +--- network message -------> deserialize + validate
                                      |
                                      v
                                 immutable records
                                      |
                                      v
                                 keyed state / sink
```

Những điều collection snapshot trong Java **không tự bảo đảm**:

1. **Không mất/lặp gói tin:** network/broker có thể retry, giao lại hoặc mất khi chưa có ack bền.
2. **Không đổi thứ tự:** event-time hoặc entity revision có thể khác thứ tự arrival; `List.copyOf` không sắp xếp.
3. **Không sai schema/serialization:** một record mới thêm trường/đổi đơn vị tiền phải được validate version.
4. **Không tạo owner duy nhất:** hai worker có thể cùng xử lý key do rescale/split-brain; cần epoch/fencing/state ownership.
5. **Không có global atomic snapshot:** `Map.copyOf` ở worker A và B tại hai thời điểm khác nhau không thành snapshot cluster nhất quán.
6. **Không tạo backpressure:** producer vẫn có thể tạo snapshot nhanh hơn worker tiêu thụ, khiến queue/heap tăng.

### Đóng băng trước serialize và giữ source provenance

Với một message vận chuyển:

```text
StageMessage {
  messageId
  sourceSnapshotId
  sourcePartition
  sourceOffsetRange
  schemaVersion
  transformVersion
  referenceSnapshotId
  ownerEpoch
  payloadChecksum
  payloadRows[immutable values]
}
```

Reader deserializes rồi tạo immutable stage objects, kiểm field bắt buộc, null, units và version. `messageId` ổn định giúp dedup việc giao lại; `ownerEpoch` ngăn stale writer nếu sink kiểm, còn `sourceOffsetRange` giúp tiến độ. Bản thân metadata **không đủ** nếu thiếu transaction/ack/retention phù hợp.

### Không dùng iteration order của map làm giao thức

Nếu serialize `Map.copyOf` bằng cách duyệt các entry theo order chưa được bảo đảm, hai worker có thể tạo byte stream khác nhau cho **cùng dữ liệu logic**. Một cách ổn định:

```java
import java.util.Comparator;
import java.util.Map;

record Key(String tenant, String category) {}
Map<Key, Long> totals = Map.of(
    new Key("T1", "BOOK"), 1000L,
    new Key("T2", "DEVICE"), 300L
);

var sortedEntries = totals.entrySet().stream()
    .sorted(Comparator
        .comparing((Map.Entry<Key, Long> e) -> e.getKey().tenant())
        .thenComparing(e -> e.getKey().category()))
    .toList();
// Serializer có thể ghi sortedEntries theo canonical format.
```

Serializer còn phải chuẩn hóa encoding, numeric precision, null representation, timestamp/timezone, schema version và escape rules; sort entry **chỉ giải quyết một phần** tính xác định. Với key có field `null`, comparator cũng cần policy rõ, không dựa vào NPE.

## 18. Hiệu năng và bộ nhớ: immutable không có nghĩa luôn copy cả thế giới

Việc chụp một `List` n phần tử bằng cách copy cấu trúc có chi phí thường tỷ lệ với số phần tử, trong khi element có thể được **dùng chung an toàn** khi thật sự immutable. Deep copy toàn bộ object graph trên mỗi stage có thể gây:

- Tăng CPU để cấp phát và duyệt hàng triệu đối tượng.
- Tăng heap/GC và retention vì nhiều phiên bản cùng sống.
- Tăng serialization/network nếu mỗi stage tái đóng gói dữ liệu lớn.
- Tăng độ trễ của window/keyed state có hot key.
- Tăng checkpoint size khi dùng snapshot không phù hợp.

**Không giải bài toán này bằng cách trả lại mutable backing list cho mọi người.** Thay vào đó chọn **ranh giới snapshot có giá trị nghiệp vụ**, không snapshot cho từng dòng.

### Bốn lựa chọn tối ưu

| Tình huống | Cách làm thường phù hợp | Cảnh báo |
|---|---|---|
| Batches kích thước vừa | Build mutable cục bộ rồi `List.copyOf` khi xong | Phải kiểm element immutable |
| Streaming nhiều sự kiện | Mutable keyed state có owner; emit immutable value snapshot khi trigger | Checkpoint/state consistency |
| Snapshot nhiều version lớn | Immutable persistent data structures/structural sharing nếu có giải pháp phù hợp | Không tự có trong Java Collections tiêu chuẩn |
| File/buffer quá lớn | Chunks immutable có bounded count/bytes, staging/manifest bền | Không giữ tất cả chunks/futures trong RAM |
| Lookup reference dùng lại | Bản `Map` immutable pin theo catalog version | Cache eviction/retention và quyền truy cập |
| Group lớn | Local mutable accumulation/partial merge rồi immutable result | Map merge phải đúng toán học và overflow |

Các thư viện persistent collections có thể hỗ trợ structural sharing, nhưng **không cần dùng khi code Java 17 đơn giản đã đáp ứng**. Nếu sử dụng ngoài standard library, phải đánh giá version, semantics, serialization và memory. Structural sharing chỉ an toàn khi **không có mutable child bị chia sẻ**.

### Copy-on-write không phải lựa chọn mặc định cho high-throughput

`CopyOnWriteArrayList` tạo bản sao mảng khi sửa, phù hợp kiểu workload **đọc rất nhiều, sửa ít** (ví dụ danh sách handler/config). Nó **không** phù hợp mặc định cho một stream liên tục thêm hàng trăm nghìn events vì chi phí sao chép mỗi mutation. Cũng không tự bảo vệ mutable elements bên trong.

### Đánh giá định lượng

Giả sử một batch có `n=1.000.000` immutable records. Nếu mỗi stage tạo một `List.copyOf`, ít nhất các cấu trúc list và tham chiếu phải được quản lý, trong khi object records có thể được reuse. Nếu giữ cả input và ba snapshots cùng lúc, memory overhead đáng kể dù không deep-copy từng record. Benchmark cần đo:

- Peak heap, allocation rate, GC pause, retention của snapshots.
- Copy/serialization time tại boundary, CPU và throughput commit bền.
- Queue bytes/age, backpressure và số snapshots đang in-flight.
- Kích thước bản build/reference map, fan-out join và group cardinality.
- Checkpoint size/recovery time, không chỉ tốc độ `map` trong RAM.

Một số trường hợp dùng `List.copyOf` có thể **tái sử dụng list đã immutable**; đừng suy overhead chính xác bằng `n × 8 bytes` mà không đo JVM layout, compressed references và lifetime thật.

## 19. Null, duplicate, order và schema cần được giải quyết trước khi freeze

Snapshot bất biến là **cam kết không đổi về sau**, không phải một phép validation hoàn chỉnh. Những lỗi phải phát hiện trước hoặc trong quá trình freeze:

| Vấn đề | Ví dụ | Chính sách rõ ràng |
|---|---|---|
| Null trong List | Bản ghi nguồn chưa parse xong | Reject/null-safe model; `List.copyOf` không nhận null |
| Null Map value | LEFT JOIN không tìm reference | Dùng `Optional`/result status hoặc kiểu nullable trong row đã định nghĩa; `Map.copyOf` không nhận null value |
| Duplicate eventId | Broker giao lại | Kiểm unique theo event identity; không dùng `Set.copyOf` để âm thầm giảm count |
| Duplicate dimension key N:1 | Hai Catalog rows cùng tenant+sku | Fail hoặc tie-break theo version có kiểm chứng |
| Join N:M | Một fact có nhiều reference hợp lệ | Giữ list nhiều match, không ép map single value |
| Record có mutable child | `record Row(byte[] data)` | Defensive deep copy hoặc immutable wrapper |
| Hash key mutable | Thay key sau `HashMap.put` | Dùng immutable value key |
| Source đổi giữa copy | Producer sửa `ArrayList` đồng thời | Copy trong owner/synchronization, không copy race |
| Order không rõ | `HashMap`, `Set.copyOf` | Sort canonical trước serialize hoặc giữ ordered snapshot phù hợp |
| Timestamp khác timezone | Group window lệch | Dùng `Instant`/UTC và window contract |
| Units tiền không nhất quán | 100.0 đồng vs 100 cents | Canonical units, precision, validation |
| Schema/version mismatch | Consumer hiểu trường mới theo schema cũ | Versioned schema, reject/migrate có chủ đích |

### Mẫu diễn đạt trạng thái thiếu dữ liệu

Nếu một field `category` có thể không match trong LEFT JOIN, có thể tạo value object:

```java
import java.util.Objects;

sealed interface CategoryLookup
    permits FoundCategory, MissingCategory {}

record FoundCategory(String value) implements CategoryLookup {
    FoundCategory {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Empty category");
        }
    }
}
record MissingCategory(String reason) implements CategoryLookup {}
```

Khi đó mỗi `EnrichedOrder` chứa một `CategoryLookup` thay vì chèn `null` vào `Map.copyOf`. Có thể kiểm rõ FOUND/MISSING, tách unmatched branch, và không vô tình biến missing thành category có tên `"UNKNOWN"` nếu nghiệp vụ không cho phép. Với Java 17, sealed interfaces và records là các tính năng ngôn ngữ tiêu chuẩn; class names ở đây chỉ dùng làm value model cho stage.

### Không xóa dữ liệu sai chỉ để `List.copyOf` chạy được

`raw.stream().filter(Objects::nonNull).toList()` có thể làm loss input nếu null record là **lỗi phải được thống kê/giải quyết**. Trước khi bỏ, phải phân loại, lưu rejected/quarantine theo contract, và chỉ checkpoint khi nhánh lỗi đã xử lý an toàn. Một snapshot “sạch” nhưng bỏ input âm thầm không phải output đúng.

## 20. Kiểm thử collection boundary: alias, race và replay

Một bài test chỉ gọi `snapshot.add` rồi thấy `UnsupportedOperationException` **không đủ**. Cần chứng minh **người khác không thể sửa giá trị qua alias**, không có lỗ hổng ở nested values, và khi replay từ cùng snapshot/version, output có thể đối soát.

### Ma trận kiểm thử

| Test | Cách thực hiện | Kỳ vọng |
|---|---|---|
| Unmodifiable view vẫn live | Bọc `ArrayList` rồi sửa list gốc | View thấy thay đổi, chỉ dùng nơi có contract live |
| List snapshot không đổi | `List.copyOf`, sau đó `source.add/clear` | Snapshot giữ nguyên nội dung |
| Mutable element còn leak | `List.copyOf(List<MutableOrder>)`, sửa một order | Test phát hiện snapshot nông |
| Immutable record | `List.copyOf(List<OrderAmount>)` | Không có đường sửa amount qua alias |
| Record có nested list | Constructor không copy vs có `List.copyOf` | Bản có copy không đổi khi input list thay |
| Map lồng List | `Map.copyOf` nhưng value `ArrayList` | Test phát hiện mutation của nested list |
| Deep nested boundary | Freeze từng list và immutable records | Thay đổi source map/list không làm snapshot đổi |
| Array payload | Sửa mảng đầu vào và mảng getter trả | Hai thay đổi không làm đổi snapshot |
| Null trong factory | `List.of/copyOf` với null | Ném lỗi; pipeline có reject policy |
| Duplicate event ID | Hai record cùng eventId | Không im lặng loại bằng `Set.copyOf` nếu cần audit |
| Duplicate catalog N:1 | Hai row cùng `JoinKey` | Fail hoặc tie-break hợp đồng; không chọn ngẫu nhiên |
| Stream terminal | `toList`, `toUnmodifiableList`, `Collectors.toList` | Hiểu đúng guarantee từng loại |
| Map ordering | `Map.copyOf(LinkedHashMap)` | Không dựa iteration order; canonical serialization |
| Race khi chụp | Producer sửa `HashMap` đồng thời snapshot | Phải có owner/lock; không copy trực tiếp khi race |
| Async handoff | Source mutable sau `submit` | Snapshot giữ giá trị khi task đọc |
| Window update | V1 INITIAL rồi v2 UPDATE | V1 không đổi, v2 phản ánh state mới |
| CDC stale revision | Revision 6 trước 5 | Không ghi lùi; snapshot cũ giữ nguyên |
| Join reference refresh | Catalog v3→v4 giữa batch | Batch pin đúng version, không trộn |
| Retry cùng input snapshot | Tính lại cùng source/reference/transform | Canonical content có thể đối soát |
| Replay cùng event ở chunk khác | Dù collections khác nhau | Sink dedup business ID hoặc reconcile đúng |
| Hot key & large groups | Nhiều state/list values | Memory bounded; không OOM do copy từng event |
| Multi-worker rescale | Chuyển owner khi state pending | Checkpoint/epoch/version đúng, không dùng stale output |

### Test thêm cho `ImmutablePipelineDemo`

Có thể đặt các dòng sau **bên trong `main` của `ImmutablePipelineDemo`**, nơi đã có `input`, `catalog` và `result`:

```java
// Snapshot source không thể bị mutate qua accessor.
try {
    input.rows().clear();
    throw new AssertionError("StageBatch leaked mutable rows");
} catch (UnsupportedOperationException expected) {
    // PASS.
}

// Snapshot reference không cho phép sửa key/value mapping.
try {
    catalog.categories().put(
        new JoinKey("T1", "SKU-A"), "WRONG"
    );
    throw new AssertionError("Reference snapshot changed");
} catch (UnsupportedOperationException expected) {
    // PASS.
}

// Tính lại trên cùng snapshot/transform/reference.
AggregationSnapshot replay = aggregate(
    enrich(normalize(input), catalog), catalog
);
if (!result.equals(replay)) {
    throw new AssertionError("Same snapshots gave different values");
}
```

Hai kết quả `result.equals(replay)` có thể so sánh theo value vì:

- `AggregationSnapshot` là record, `Map` so equality theo entry values không phụ thuộc iteration order;
- `GroupKey` và `Totals` là immutable records có value-based equality;
- Source/reference/transform versions không đổi;
- Aggregate theo số nguyên với `Math.addExact` cho một tập event giống nhau.

Tuy nhiên, **equality của object trong RAM chưa thay thế** kiểm checksum/serialization/backend commit và tính đầy đủ của source ranges. Ngoài ra, nếu thay số nguyên bằng phép cộng số thực dấu phẩy động, thứ tự reduction song song có thể ảnh hưởng kết quả do non-associativity; cần thiết kế precision/tolerance và deterministic reduction phù hợp.

### Test cạnh tranh không dựa vào `Thread.sleep`

Để kiểm một stage **không bị lộ mutable alias**, có thể tạo source, snapshot rồi dùng `CountDownLatch` để cho worker đọc **sau** khi producer cố thay source. Test này xác định lỗi alias của view, nhưng không chứng minh một mutable source được sửa đồng thời là thread-safe:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;

List<String> source = new ArrayList<>(List.of("E1"));
List<String> frozen = List.copyOf(source);
CountDownLatch go = new CountDownLatch(1);

var read = CompletableFuture.supplyAsync(() -> {
    try {
        go.await();
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(error);
    }
    return frozen.size();
});

source.add("E2");
go.countDown();
if (read.join() != 1 || source.size() != 2) {
    throw new AssertionError("Immutable handoff failed");
}
```

Thử tương tự với `Collections.unmodifiableList(source)` sẽ cho size 2 (vì view live). Cần thêm stress test **nhiều producer, nhiều consumer và mutation của nested elements** để tìm alias chưa đóng băng; với distributed processing, tiếp tục bằng test backend/serialization, restart, replay và rescale.

## 21. Checklist chọn collection bất biến tại ranh giới công đoạn

1. **Ranh giới thực sự ở đâu?** Hàm nội bộ cùng owner, queue giữa threads, message giữa workers, checkpoint hay sink?
2. **Ai sở hữu backing collection?** Sau khi bàn giao, còn một reference mutable nào từ producer có thể sửa dữ liệu không?
3. **Unmodifiable view hay immutable snapshot?** Có cần dữ liệu thay đổi live hay phải đóng băng giá trị tại một thời điểm?
4. **Collection có nested mutable values không?** `List<MutableRow>`, `Map<K,List<V>>`, array, `Date`, buffer, object graph?
5. **Constructor và getter** đã defensive-copy đầy đủ khi có mutable child chưa?
6. **Record/JoinKey/GroupKey** có thật sự immutable về cả các field lồng và stable `equals/hashCode` không?
7. **Null policy** đã có typed result/validation hay đang âm thầm bỏ dữ liệu để `List.copyOf` chạy được?
8. **Duplicate policy** đã kiểm event ID, dimension key và join multiplicity hay `Set.copyOf` đang giấu lỗi?
9. **Thứ tự kết quả** có được yêu cầu? Nếu cần checksum/serialization deterministic thì đã canonical-sort chưa?
10. **Stream collector** có bảo đảm output unmodifiable không? Có dùng `Collectors.toList` như một giả định sai không?
11. **Mutable state nội bộ** có owner/synchronization rõ? Có chụp snapshot dưới owner/lock thay vì copy trong race không?
12. **Async handoff** có đóng băng trước khi `submit`, và safe publication theo Java Memory Model không?
13. **Reference snapshot** có version/tenant/schema, được pin suốt công đoạn join và khi replay không?
14. **Batch chunks** có đủ manifest/ranges, chỉ checkpoint sau output/reject branches bền không?
15. **Streaming windows** có immutable INITIAL/UPDATE/FINAL và result version, không sửa v1 khi state tiến v2 không?
16. **CDC/entity updates** có revision guard, tombstone, before-image và retraction đúng không?
17. **Distributed message** có schema/transform/reference version, checksum và ownership epoch khi cần không?
18. **Immutable snapshot vs durable checkpoint** có được phân biệt rõ? Bản trong RAM không tự sống qua crash.
19. **Idempotent output** có stable operation/result key và xử lý retry/unknown commit, không chỉ dựa vào collection immutable không?
20. **Performance** có đo heap/GC/copy time, queue bytes, hot keys, snapshot retention và throughput commit thực không?
21. **Backpressure** có giữ số outstanding snapshots/chunks hữu hạn, tránh copy/giữ cả dataset nhiều lần không?
22. **Tests** có kiểm alias, nested copy, array getter, null, duplicate, concurrent read, replay, late events, rescale và output correctness không?

## 22. Kết luận

**Chọn collection bất biến tại ranh giới công đoạn** là cách thiết lập một hợp đồng **ai được sửa dữ liệu, khi nào dữ liệu được đóng băng và phiên bản nào được chuyển giao**. Trong Java 17, `List.copyOf`, `Map.copyOf`, `Set.copyOf`, `List.of` và `Stream.toList()` giúp tạo cấu trúc unmodifiable; nhưng **`Collections.unmodifiable*` thường chỉ là view**, còn `copyOf` là **snapshot nông** nên không bảo vệ mutable elements hoặc nested containers. Vì thế, dùng immutable value records, defensive copy và freeze theo từng tầng cần thiết trước khi publish.

Trong module DATA_PROCESSING, thiết kế thực tế thường là **mutable working state thuộc một owner** để normalize, group, join và cập nhật window hiệu quả, rồi **immutable stage output** có snapshot/version/provenance để giao cho consumer, executor, sink hoặc network serializer. Bất biến giúp tránh alias và tạo đầu ra có thể đối soát, nhưng **không tự tạo transaction, checkpoint, backpressure, idempotency hay quyền sở hữu phân tán**. Khi kết hợp đúng collection boundary với các giao thức ấy, pipeline batch/streaming/phân tán có thể mở rộng và phục hồi **mà không âm thầm thay đổi dữ liệu đã bàn giao hoặc công bố một phiên bản kết quả không nhất quán**.
