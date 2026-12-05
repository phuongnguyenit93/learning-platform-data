# Tạo, truy cập và cập nhật EnumMap

## 1. EnumMap giải quyết vấn đề gì?

Trong Java, `EnumMap<K, V>` là một cách triển khai `Map` chuyên dụng khi **mọi khóa thuộc cùng một kiểu `enum`**. `EnumMap` có từ Java 5 và vẫn hữu ích trong Java hiện đại: ánh xạ trạng thái đơn hàng sang số lượng, quyền xử lý sang cấu hình, mức ưu tiên sang thời hạn, hoặc loại sự kiện sang bộ xử lý.

Khác với `HashMap`, `EnumMap` biết trước toàn bộ miền khóa thông qua kiểu `enum`. Bên trong, nó sử dụng cấu trúc dựa trên mảng để lưu các ánh xạ, nên gọn và có các thao tác cơ bản với chi phí hằng số. Việc duyệt ánh xạ luôn theo **thứ tự khai báo các hằng enum**, không phụ thuộc thứ tự chèn.

Trong chương “EnumSet và EnumMap”, hãy nhớ:

| Nhu cầu | Kiểu phù hợp | Ví dụ |
| --- | --- | --- |
| Lưu **tập các hằng enum** (có/không) | `EnumSet<Permission>` | Những quyền được cấp cho một vai trò |
| Lưu **giá trị ứng với từng hằng enum** | `EnumMap<Permission, Boolean>` hoặc `EnumMap<Permission, Rule>` | Quyền nào được cấu hình quy tắc nào |

Nếu chỉ cần thông tin “quyền có xuất hiện hay không”, `EnumSet` thường diễn đạt đúng ý hơn `EnumMap<Permission, Boolean>`. Bài này tập trung vào **tạo, đọc và thay đổi ánh xạ bằng `EnumMap`**.

Sau bài học, bạn có thể:

- Khởi tạo `EnumMap` rỗng hoặc sao chép từ map khác và hiểu các điều kiện của constructor.
- Đọc ánh xạ với `get`, `getOrDefault`, `containsKey` và phân biệt khóa vắng mặt với giá trị `null`.
- Thêm, thay, xóa hoặc cập nhật tích lũy bằng `put`, `replace`, `remove`, `merge`, `computeIfAbsent`.
- Duyệt ánh xạ đúng thứ tự, quản lý bản sao và nhận biết vấn đề khi dùng chung giữa nhiều luồng.

## 2. Định nghĩa enum và tạo EnumMap rỗng

Giả sử hệ thống có các trạng thái đơn hàng:

```java
enum OrderState {
    NEW,
    PAID,
    SHIPPING,
    COMPLETED,
    CANCELLED
}
```

Ta tạo một `EnumMap` lưu số đơn hàng ở mỗi trạng thái:

```java
import java.util.EnumMap;

EnumMap<OrderState, Integer> counts =
        new EnumMap<>(OrderState.class);

System.out.println(counts.isEmpty()); // true
System.out.println(counts.size());    // 0
```

`OrderState.class` cho biết **kiểu khóa cụ thể** ngay cả khi map chưa chứa phần tử. `EnumMap` không tự tạo ánh xạ cho tất cả hằng: ban đầu, cả năm trạng thái đều **chưa có entry**. Nếu yêu cầu nghiệp vụ muốn mỗi trạng thái bắt đầu ở `0`, hãy chủ động khởi tạo:

```java
for (OrderState state : OrderState.values()) {
    counts.put(state, 0);
}

System.out.println(counts.size()); // 5
```

Vì đã tạo ánh xạ cho cả năm trạng thái, `size()` bằng 5. Còn với map rỗng ban đầu, `get(OrderState.NEW)` trả `null`, chứ không tự trả `0`.

**Lưu ý cú pháp:** `EnumMap` có từ Java 5; toán tử suy luận kiểu `<>` (diamond) trong ví dụ là cú pháp từ Java 7. Nếu cần biên dịch bằng trình biên dịch Java 5, viết `new EnumMap<OrderState, Integer>(OrderState.class)`. Trong Java hiện đại, cách viết `<>` ngắn hơn và vẫn biểu diễn đúng cùng một kiểu.

### 2.1. Các constructor quan trọng

| Cách tạo | Khi dùng | Điều cần nhớ |
| --- | --- | --- |
| `new EnumMap<>(OrderState.class)` | Tạo map mới, ban đầu rỗng | Khuyến nghị khi đã biết kiểu khóa |
| `new EnumMap<>(existingEnumMap)` | Sao chép một `EnumMap` | Hoạt động ngay cả khi map nguồn rỗng |
| `new EnumMap<>(existingMap)` | Tạo từ một `Map` khác | Nếu nguồn **không phải `EnumMap`**, nguồn phải có ít nhất một entry để suy ra kiểu khóa |

Ví dụ độc lập:

```java
EnumMap<OrderState, String> labels =
        new EnumMap<>(OrderState.class);
labels.put(OrderState.NEW, "Mới tạo");

// Tạo bản sao EnumMap có cùng kiểu khóa.
EnumMap<OrderState, String> copied = new EnumMap<>(labels);
copied.put(OrderState.PAID, "Đã thanh toán");

System.out.println(labels.containsKey(OrderState.PAID)); // false
System.out.println(copied.containsKey(OrderState.PAID)); // true
```

Đây là **bản sao nông** (*shallow copy*): cấu trúc ánh xạ độc lập, nhưng các đối tượng làm giá trị vẫn có thể được dùng chung nếu `V` là kiểu tham chiếu có thể thay đổi.

Một trường hợp dễ mắc lỗi:

```java
import java.util.HashMap;
import java.util.Map;

Map<OrderState, Integer> empty = new HashMap<>();

// new EnumMap<>(empty);
// Ném IllegalArgumentException khi chạy vì map nguồn rỗng
// và không phải EnumMap; không suy ra được kiểu enum từ dữ liệu.

EnumMap<OrderState, Integer> safe = new EnumMap<>(OrderState.class);
safe.putAll(empty); // an toàn, map vẫn rỗng
```

## 3. Truy cập dữ liệu trong EnumMap

Một `EnumMap` triển khai giao diện `Map<K,V>`, vì vậy bạn vẫn sử dụng các thao tác quen thuộc:

```java
EnumMap<OrderState, Integer> counts =
        new EnumMap<>(OrderState.class);
counts.put(OrderState.NEW, 3);
counts.put(OrderState.PAID, 7);

Integer paid = counts.get(OrderState.PAID);  // 7
Integer missing = counts.get(OrderState.COMPLETED); // null
boolean hasNew = counts.containsKey(OrderState.NEW); // true
boolean hasDone = counts.containsKey(OrderState.COMPLETED); // false
boolean hasSeven = counts.containsValue(7); // true

int completed = counts.getOrDefault(OrderState.COMPLETED, 0); // 0
int numberOfMappedStates = counts.size(); // 2, không phải 5
```

Các phương thức có ý nghĩa khác nhau:

| Phương thức | Kết quả |
| --- | --- |
| `get(key)` | Giá trị tương ứng, hoặc `null` nếu không có ánh xạ |
| `getOrDefault(key, fallback)` | `fallback` khi không có ánh xạ |
| `containsKey(key)` | Có entry cho khóa đó hay không |
| `containsValue(value)` | Có ít nhất một entry mang giá trị tương ứng hay không |
| `size()`, `isEmpty()` | Số entry hiện có và map có rỗng hay không |

### 3.1. Khóa `null` và giá trị `null` khác nhau

`EnumMap` **không cho phép khóa `null`**, nhưng **cho phép giá trị `null`**:

```java
EnumMap<OrderState, String> notes =
        new EnumMap<>(OrderState.class);

notes.put(OrderState.NEW, null); // hợp lệ

System.out.println(notes.get(OrderState.NEW));          // null
System.out.println(notes.containsKey(OrderState.NEW));  // true
System.out.println(notes.containsKey(OrderState.PAID)); // false
System.out.println(notes.get(OrderState.PAID));         // null

// notes.put(null, "unknown"); // ném NullPointerException
```

`get(...)` trả về `null` trong **hai trường hợp**: không có khóa hoặc có khóa nhưng giá trị là `null`. Nếu hai trường hợp mang ý nghĩa nghiệp vụ khác nhau, phải gọi `containsKey` để phân biệt.

```java
// Khóa NEW tồn tại với giá trị null:
String newNote = notes.getOrDefault(OrderState.NEW, "Chưa có");
System.out.println(newNote); // null, không phải "Chưa có"

// Khóa PAID không tồn tại:
String paidNote = notes.getOrDefault(OrderState.PAID, "Chưa có");
System.out.println(paidNote); // "Chưa có"
```

Trong khi `put(null, value)` ném `NullPointerException`, việc hỏi `containsKey(null)` hoặc gọi `get(null)` chỉ cho kết quả tương ứng với khóa không có; không được dựa vào các lời gọi này để kiểm tra tính hợp lệ của khóa truyền vào ứng dụng. Hãy kiểm tra `null` ở ranh giới API nếu `null` là dữ liệu đầu vào không hợp lệ.

## 4. Thêm, thay thế và xóa ánh xạ

### 4.1. `put`, `putAll`, `replace`

```java
EnumMap<OrderState, String> labels =
        new EnumMap<>(OrderState.class);

String previous = labels.put(OrderState.NEW, "Mới tạo");
// previous == null: chưa có ánh xạ trước đó

labels.put(OrderState.PAID, "Đã thanh toán");
String old = labels.put(OrderState.NEW, "Đang chờ xử lý");
// old = "Mới tạo"; put đã thay giá trị

boolean replaced = labels.replace(
        OrderState.NEW, "Đang chờ xử lý", "Chờ xác nhận");
// true: chỉ thay khi giá trị hiện tại bằng giá trị dự kiến

String former = labels.replace(OrderState.PAID, "Thanh toán xong");
// former = "Đã thanh toán"
```

`put` thêm hoặc ghi đè giá trị và trả về **giá trị cũ**; giá trị cũ bằng `null` không đủ để chứng minh trước đó chưa tồn tại entry. `replace(key, value)` chỉ thay khi khóa đã có ánh xạ; `replace(key, oldValue, newValue)` chỉ thay khi giá trị khớp với `oldValue`.

Gộp dữ liệu từ map khác:

```java
EnumMap<OrderState, String> incoming =
        new EnumMap<>(OrderState.class);
incoming.put(OrderState.SHIPPING, "Đang giao");
incoming.put(OrderState.NEW, "Vừa tiếp nhận");

labels.putAll(incoming);
// Thêm SHIPPING và ghi đè NEW; những khóa khác giữ nguyên.
```

### 4.2. `remove`, `clear`, `putIfAbsent`

```java
labels.remove(OrderState.CANCELLED); // không có khóa: không thay đổi

boolean removed = labels.remove(
        OrderState.NEW, "Vừa tiếp nhận");
// true nếu khóa hiện có đúng giá trị chỉ định

labels.putIfAbsent(OrderState.COMPLETED, "Hoàn tất");
labels.clear(); // loại bỏ tất cả entry
System.out.println(labels.isEmpty()); // true
```

`putIfAbsent` coi khóa đang ánh xạ đến `null` giống như chưa có giá trị, nên có thể ghi một giá trị mới vào khóa đó. Tương tự, `remove(key, value)` giúp tránh xóa nhầm khi giá trị đã thay đổi so với dự kiến, nhưng các phép kiểm tra và cập nhật nhiều bước vẫn cần đồng bộ thích hợp nếu có truy cập đồng thời.

## 5. Cập nhật tích lũy bằng merge và compute

Các phương thức mặc định của `Map` từ Java 8 như `merge`, `computeIfAbsent`, `compute` giúp biểu đạt nhiều thao tác cập nhật ngắn gọn. Chúng vẫn dùng được với `EnumMap` hiện đại.

### 5.1. Đếm số lần xuất hiện với `merge`

```java
EnumMap<OrderState, Integer> counts =
        new EnumMap<>(OrderState.class);

counts.merge(OrderState.NEW, 1, Integer::sum);
counts.merge(OrderState.NEW, 1, Integer::sum);
counts.merge(OrderState.PAID, 1, Integer::sum);

System.out.println(counts.get(OrderState.NEW));  // 2
System.out.println(counts.get(OrderState.PAID)); // 1
```

`merge(key, incoming, remappingFunction)` hoạt động như sau:

1. Nếu khóa chưa có ánh xạ hoặc đang ánh xạ tới `null`, ghi `incoming` (tham số `incoming` phải khác `null`).
2. Nếu đã có giá trị khác `null`, gọi hàm gộp với `(oldValue, incoming)` rồi ghi kết quả.
3. Nếu hàm gộp trả về `null`, xóa ánh xạ cho khóa đó.

Với bộ đếm rất lớn, phép cộng `int` có thể tràn. Có thể sử dụng `Math::addExact` để phát hiện tràn bằng `ArithmeticException`, hoặc chọn `Long` khi miền giá trị yêu cầu rộng hơn.

```java
counts.merge(OrderState.NEW, 1, Math::addExact);
```

### 5.2. Khởi tạo theo nhu cầu với `computeIfAbsent`

Ví dụ gom danh sách mã đơn theo trạng thái:

```java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;

EnumMap<OrderState, List<String>> idsByState =
        new EnumMap<>(OrderState.class);

idsByState.computeIfAbsent(
        OrderState.PAID, state -> new ArrayList<>()
).add("ORD-101");

idsByState.computeIfAbsent(
        OrderState.PAID, state -> new ArrayList<>()
).add("ORD-102");

System.out.println(idsByState.get(OrderState.PAID));
// [ORD-101, ORD-102]
```

Hàm tạo danh sách mới chỉ được gọi nếu khóa hiện **chưa có giá trị khác `null`**. Nếu hàm trả về `null`, `computeIfAbsent` không ghi giá trị mới.

### 5.3. `compute` và giá trị trả về `null`

```java
counts.compute(OrderState.PAID, (state, oldCount) ->
        oldCount == null ? 1 : oldCount + 1);
```

`compute` cho phép cập nhật cả khi khóa vắng mặt; `oldCount` khi đó bằng `null`. Nếu hàm tính toán trả về `null`, entry sẽ bị xóa (nếu có). Không dùng `compute` khi hàm cập nhật có tác dụng phụ khó hoàn tác hoặc khi chưa xử lý rõ trường hợp giá trị cũ là `null`.

## 6. Duyệt EnumMap và hiểu thứ tự

`EnumMap` duyệt khóa theo **thứ tự khai báo trong kiểu `enum`**, kể cả khi chèn entry theo thứ tự khác.

```java
EnumMap<OrderState, String> captions =
        new EnumMap<>(OrderState.class);

captions.put(OrderState.COMPLETED, "Hoàn thành");
captions.put(OrderState.NEW, "Mới");
captions.put(OrderState.SHIPPING, "Đang giao");

for (OrderState state : captions.keySet()) {
    System.out.println(state);
}
// NEW
// SHIPPING
// COMPLETED
```

`entrySet()` thích hợp khi cần **cả khóa lẫn giá trị**:

```java
for (java.util.Map.Entry<OrderState, String> entry
        : captions.entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

Các phương thức `keySet()`, `values()`, `entrySet()` trả về **view gắn với map gốc**, không phải bản sao tách biệt. Xóa qua view có thể ảnh hưởng map; thêm/xóa entry trong map cũng ảnh hưởng nội dung quan sát được từ view.

Iterator của `EnumMap` là **weakly consistent**: nếu map thay đổi trong lúc duyệt, iterator không ném `ConcurrentModificationException`, nhưng **không bảo đảm sẽ phản ánh đầy đủ hoặc nhất quán các thay đổi đó**. Tránh vừa duyệt vừa thay đổi dữ liệu khi logic cần kết quả cố định; hãy tạo bản sao trước khi duyệt hoặc thiết kế lại luồng cập nhật.

Không sử dụng `ordinal()` làm khóa lưu trữ bền vững hay API bên ngoài. Vị trí các hằng có thể thay đổi khi sửa mã nguồn; thứ tự duyệt của `EnumMap` cũng đổi theo thứ tự khai báo mới.

## 7. Ví dụ ứng dụng hoàn chỉnh: đếm trạng thái đơn hàng

Đây là một lớp Java độc lập có thể lưu thành `OrderStateCounter.java`. Lớp sử dụng `EnumMap` để lưu số lượng theo trạng thái, kiểm tra đầu vào, cộng dồn và cung cấp bản chụp chỉ đọc.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

public final class OrderStateCounter {
    public enum OrderState {
        NEW, PAID, SHIPPING, COMPLETED, CANCELLED
    }

    private final EnumMap<OrderState, Integer> counts =
            new EnumMap<>(OrderState.class);

    public void record(OrderState state) {
        Objects.requireNonNull(state, "state");
        // Phát hiện tràn số thay vì cộng int rồi âm thầm quay vòng.
        counts.merge(state, 1, Math::addExact);
    }

    public int countOf(OrderState state) {
        Objects.requireNonNull(state, "state");
        return counts.getOrDefault(state, 0);
    }

    public Map<OrderState, Integer> snapshot() {
        // Sao chép trước khi cung cấp view chỉ đọc.
        return Collections.unmodifiableMap(new EnumMap<>(counts));
    }

    public static void main(String[] args) {
        OrderStateCounter counter = new OrderStateCounter();
        counter.record(OrderState.PAID);
        counter.record(OrderState.NEW);
        counter.record(OrderState.PAID);

        System.out.println(counter.countOf(OrderState.PAID)); // 2
        System.out.println(counter.countOf(OrderState.SHIPPING)); // 0
        System.out.println(counter.snapshot()); // {NEW=1, PAID=2}
    }
}
```

Điểm quan trọng của ví dụ:

- Đọc trạng thái chưa từng xuất hiện trả về `0` qua `getOrDefault`, không tạo entry mới.
- `merge` thực hiện phép cộng dồn; `Math.addExact` giúp phát hiện bộ đếm vượt miền `int`.
- `snapshot()` sao chép dữ liệu trước khi bọc bằng `Collections.unmodifiableMap`. Thay đổi sau đó trên `counts` không làm thay đổi bản chụp đã trả về.
- Vì `Integer` bất biến, bản chụp có ý nghĩa ổn định cho ví dụ này. Với kiểu giá trị có thể thay đổi, bản sao `EnumMap` vẫn là bản sao nông.
- Ví dụ trên giả định một luồng hoặc có cơ chế đồng bộ bao quanh từ bên ngoài. `EnumMap` không tự bảo đảm an toàn khi nhiều luồng đồng thời cập nhật.

## 8. Đồng thời, sao chép và dữ liệu chia sẻ

`EnumMap` **không phải cấu trúc thread-safe**. Khi có nhiều luồng truy cập và ít nhất một luồng ghi, cần đồng bộ bên ngoài hoặc dùng giải pháp phù hợp với thiết kế xử lý đồng thời.

Ví dụ tạo wrapper đồng bộ:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

Map<OrderState, Integer> shared = Collections.synchronizedMap(
        new EnumMap<OrderState, Integer>(OrderState.class));
```

Wrapper đồng bộ cung cấp các thao tác được đồng bộ theo hợp đồng của nó. Nếu thao tác ứng dụng gồm **nhiều bước** (ví dụ đọc rồi quyết định cập nhật) hoặc muốn duyệt ổn định, cần tự đồng bộ trên chính wrapper trong toàn bộ khối:

```java
synchronized (shared) {
    int previous = shared.getOrDefault(OrderState.NEW, 0);
    shared.put(OrderState.NEW, Math.addExact(previous, 1));
}

synchronized (shared) {
    for (Map.Entry<OrderState, Integer> entry : shared.entrySet()) {
        System.out.println(entry);
    }
}
```

Không nên xem tính chất iterator weakly consistent là bảo đảm an toàn luồng. Nếu xử lý song song là yêu cầu trọng tâm, thiết kế riêng bộ đếm đồng thời hoặc cấu trúc như `ConcurrentHashMap<EnumKey, ...>` có thể thích hợp hơn; lựa chọn cụ thể phụ thuộc tính nguyên tử và tần suất cập nhật.

Với dữ liệu chỉ đọc, có thể sử dụng bản sao riêng:

```java
EnumMap<OrderState, Integer> copy = new EnumMap<>(counts);
Map<OrderState, Integer> readOnly =
        Collections.unmodifiableMap(new EnumMap<>(counts));
```

`Collections.unmodifiableMap` trả về **view không cho chỉnh sửa thông qua view**, còn `new EnumMap<>(counts)` tạo cấu trúc ánh xạ độc lập. Khi gộp hai bước, ứng dụng nhận một bản chụp ánh xạ chỉ đọc. Không coi đó là bản sao sâu nếu `V` chứa đối tượng có thể thay đổi.

## 9. Sai lầm thường gặp

| Sai lầm | Vì sao sai hoặc dễ gây lỗi | Cách xử lý |
| --- | --- | --- |
| Nghĩ rằng `new EnumMap<>(Type.class)` tự có entry cho từng hằng | Constructor tạo map rỗng | Tự khởi tạo các giá trị mặc định nếu cần |
| Tạo từ một `Map` thường đang rỗng | Không suy ra được kiểu enum, ném `IllegalArgumentException` | Dùng constructor với `Type.class`, sau đó `putAll` |
| Gọi `get` rồi unbox ngay | Giá trị có thể là `null` do thiếu khóa hoặc được ghi `null` | Kiểm tra `containsKey`/`null` hoặc dùng giá trị mặc định phù hợp |
| Nghĩ `getOrDefault` thay mọi giá trị `null` | Hàm chỉ trả mặc định khi **không có ánh xạ** | Phân biệt yêu cầu “thiếu khóa” với “giá trị null” |
| Dùng khóa `null` với `put` | `EnumMap` cấm khóa `null` | Kiểm tra đầu vào trước khi ghi |
| Giả định thứ tự chèn được giữ lại | `EnumMap` theo thứ tự khai báo hằng enum | Duyệt theo enum; nếu cần thứ tự chèn, chọn cấu trúc khác |
| Xem `keySet()` hoặc `entrySet()` là bản sao | Đây là các view gắn với map | Tạo `new EnumMap<>(map)` khi cần bản sao |
| Cập nhật từ nhiều luồng mà không đồng bộ | `EnumMap` không thread-safe | Thiết kế đồng bộ hoặc chọn cấu trúc đồng thời |

Trong ứng dụng lớn, nên để API trả về `Map<OrderState, V>` nếu người gọi chỉ cần các thao tác của `Map`, còn bên trong có thể lưu bằng `EnumMap`. Cách này giữ được lợi ích của cấu trúc chuyên biệt mà không làm mọi thành phần phụ thuộc vào cách cài đặt.

## 10. Bài tập tự kiểm tra

### Bài 1: Dự đoán kết quả

```java
enum Level { LOW, MEDIUM, HIGH }

EnumMap<Level, Integer> limits = new EnumMap<>(Level.class);
limits.put(Level.HIGH, 90);
limits.put(Level.LOW, 10);
limits.put(Level.MEDIUM, null);

System.out.println(limits.size());
System.out.println(limits.getOrDefault(Level.MEDIUM, 20));
System.out.println(limits.containsKey(Level.MEDIUM));

for (Level level : limits.keySet()) {
    System.out.println(level);
}
```

**Đáp án:** `size() == 3`; `getOrDefault(MEDIUM, 20)` trả `null`, vì có entry với giá trị `null`; `containsKey(MEDIUM)` là `true`. Các khóa được in theo thứ tự `LOW`, `MEDIUM`, `HIGH`.

### Bài 2: Sao chép map rỗng

Giả sử `Map<Level, Integer> input = new HashMap<>();` và `input` rỗng. Câu `new EnumMap<>(input)` có hợp lệ hay không?

**Đáp án:** Cú pháp biên dịch được, nhưng constructor ném `IllegalArgumentException` khi chạy vì một `Map` không phải `EnumMap` đang rỗng không cung cấp đủ thông tin kiểu khóa. Viết `EnumMap<Level, Integer> output = new EnumMap<>(Level.class);` rồi `output.putAll(input);`.

### Bài 3: Cập nhật bộ đếm

Hãy xây dựng `EnumMap<Level, Integer>` đếm số lần nhận từng `Level`. Khi nhận `HIGH` ba lần và `LOW` một lần, kết quả mong muốn là `{LOW=1, HIGH=3}` khi in map.

**Gợi ý lời giải:**

```java
EnumMap<Level, Integer> frequencies = new EnumMap<>(Level.class);
frequencies.merge(Level.HIGH, 1, Integer::sum);
frequencies.merge(Level.LOW, 1, Integer::sum);
frequencies.merge(Level.HIGH, 1, Integer::sum);
frequencies.merge(Level.HIGH, 1, Integer::sum);

System.out.println(frequencies); // {LOW=1, HIGH=3}
```

Nếu sau đó muốn trả về một bản chụp không cho chỉnh sửa, dùng `Collections.unmodifiableMap(new EnumMap<>(frequencies))`.

## 11. Tài liệu tham khảo

- [Oracle Java SE 25 API — EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): constructor, thứ tự duyệt, quy tắc `null`, iteration và đồng bộ.
- [Oracle Java SE 25 API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): hợp đồng `getOrDefault`, `merge`, `compute`, `computeIfAbsent`, `putIfAbsent`.
- [Oracle Java SE 25 API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `synchronizedMap` và `unmodifiableMap`.

**Ghi nhớ:** Khi khóa là `enum` và mỗi khóa gắn với một giá trị, `EnumMap` thường là lựa chọn rõ nghĩa, gọn và hiệu quả. Để sử dụng đúng, cần phân biệt map rỗng với các khóa đã được khởi tạo, giá trị `null` với khóa vắng mặt, và bản sao độc lập với view của map gốc.
