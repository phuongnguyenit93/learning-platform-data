# Kiểu an toàn động với `Collections.checkedCollection` và các biến thể

## 1. Vì sao cần kiểm tra kiểu ở runtime?

Generics giúp compiler kiểm tra kiểu phần tử của collection ngay khi biên dịch. Ví dụ `List<String>` chỉ nhận chuỗi qua những lời gọi được kiểm tra kiểu thông thường. Nhưng trong ứng dụng Java thực tế, một collection có thể được chia sẻ qua **raw type**, API cũ chưa dùng generics, reflection hoặc một ranh giới tích hợp không giữ được thông tin kiểu. Khi một đường ghi bỏ qua kiểm tra generic, dữ liệu sai kiểu có thể lọt vào collection và chỉ gây `ClassCastException` khi đọc phần tử về sau.

Java cung cấp nhóm phương thức `Collections.checked...` để thêm **kiểm tra kiểu động** lên một collection hoặc map. Nhóm API này được đưa vào từ Java 5, vẫn có giá trị trong Java hiện đại khi cần tạo ranh giới an toàn với code legacy hoặc code không kiểm tra generic đầy đủ.

Ví dụ:

```java
List<String> names = new ArrayList<>();
List<String> checked = Collections.checkedList(names, String.class);
```

Khi code dùng raw type cố chèn một số nguyên qua `checked`, wrapper sẽ kiểm tra kiểu ở runtime và ném `ClassCastException` ngay tại thao tác chèn.

**Điểm cốt lõi:** checked wrapper giúp phát hiện dữ liệu sai kiểu **tại đường ghi đi qua wrapper**. Nó không làm generic được reify hoàn toàn, không tự sửa dữ liệu sai đã tồn tại và không ngăn được một alias khác ghi trực tiếp vào collection nền.

Sau bài học, bạn cần:

1. Chọn đúng biến thể `checkedCollection`, `checkedList`, `checkedSet`, `checkedQueue` hoặc `checkedMap`.
2. Hiểu cách truyền `Class<E>` làm type token để kiểm tra phần tử, khóa và giá trị.
3. Phân biệt collection wrapper với collection nền và các alias đang giữ.
4. Nhận biết giới hạn của kiểm tra kiểu khi phần tử là generic lồng nhau như `List<String>`.
5. Chọn đúng giữa checked, unmodifiable và synchronized wrappers.
6. Áp dụng kiểm tra động tại ranh giới tích hợp, đồng thời giữ generic type-safe ở code mới.

## 2. Cơ chế của checked wrapper

Các phương thức trong `java.util.Collections` tạo một **view có kiểm tra kiểu** bao quanh collection hoặc map hiện có. Chúng không tạo một bản sao độc lập.

```java
Collection<String> backing = new ArrayList<>();
Collection<String> checked =
        Collections.checkedCollection(backing, String.class);

checked.add("hello");       // Hợp lệ.
checked.add("world");       // Hợp lệ.
// checked.add(42);         // Lỗi biên dịch nếu gọi qua kiểu generic đúng.
```

Hai tham chiếu `backing` và `checked` cùng nhìn vào một dữ liệu nền:

- Thêm qua `checked` sẽ cập nhật collection nền.
- Xóa qua `checked` cũng xóa khỏi collection nền.
- Thay đổi qua một alias khác trỏ trực tiếp vào collection nền cũng được nhìn thấy qua `checked`.
- Wrapper không tự sao chép, làm sạch hoặc xác thực toàn bộ dữ liệu đã có.

### 2.1. Kiểm tra xảy ra tại runtime

Để thấy giá trị của wrapper, hãy xem code có raw type:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class CheckedListDemo {
    public static void main(String[] args) {
        List<String> backing = new ArrayList<>();
        List<String> safe =
                Collections.checkedList(backing, String.class);

        safe.add("An");

        // Mô phỏng một API cũ chỉ biết raw List.
        List rawView = safe;
        try {
            rawView.add(Integer.valueOf(42));
        } catch (ClassCastException rejected) {
            System.out.println("Rejected: " + rejected.getClass().getSimpleName());
        }

        System.out.println(safe); // [An]
    }
}
```

Kết quả:

```text
Rejected: ClassCastException
[An]
```

Compiler có thể phát warning về raw type ở dòng `List rawView = safe` và `rawView.add(...)`. Nhưng điều quan trọng là wrapper nhận được lời gọi thêm phần tử, kiểm tra `String.class` và từ chối số nguyên **trước khi nó đi vào backing list**.

Không có wrapper, raw collection có thể nhận số nguyên; lỗi thường chỉ lộ ra khi code đọc và compiler chèn cast ngầm về `String`.

### 2.2. Type token `Class<E>` cho biết kiểu runtime nào được chấp nhận

`Collections.checkedCollection` có dạng:

```java
public static <E> Collection<E> checkedCollection(
        Collection<E> c, Class<E> type)
```

`type` là một đối tượng `Class<E>` dùng làm **type token**. Wrapper kiểm tra phần tử có thuộc lớp được chỉ định hay không khi có thao tác thêm qua wrapper.

Ví dụ:

```java
Collection<Number> numbers =
        Collections.checkedCollection(new ArrayList<>(), Number.class);

numbers.add(Integer.valueOf(10)); // Hợp lệ.
numbers.add(Double.valueOf(2.5)); // Hợp lệ.
// numbers.add("ten");            // Bị từ chối ở compile time với kiểu đúng.
```

Nếu code legacy gọi qua raw view để chèn `String`, wrapper cũng từ chối vì `String` không phải subtype của `Number`.

Type token là một **Class runtime**, vì vậy nó phù hợp với kiểu có thể biểu diễn bằng class literal như `String.class`, `Number.class`, `Order.class`. Nó không thể biểu diễn đầy đủ tham số generic đã bị xóa.

## 3. Các biến thể của `Collections.checked...`

Java cung cấp các checked wrapper tương ứng với nhiều interface collection và map. Chọn biến thể giữ được hợp đồng của kiểu dữ liệu mà API đang công bố.

| Phương thức | Kiểu trả về | Kiểm tra |
| --- | --- | --- |
| `checkedCollection(c, type)` | `Collection<E>` | Mỗi phần tử |
| `checkedList(list, type)` | `List<E>` | Phần tử trong list |
| `checkedSet(set, type)` | `Set<E>` | Phần tử trong set |
| `checkedSortedSet(set, type)` | `SortedSet<E>` | Phần tử trong sorted set |
| `checkedNavigableSet(set, type)` | `NavigableSet<E>` | Phần tử trong navigable set |
| `checkedQueue(queue, type)` | `Queue<E>` | Phần tử trong queue |
| `checkedDeque(deque, type)` | `Deque<E>` | Phần tử trong deque |
| `checkedMap(map, keyType, valueType)` | `Map<K,V>` | Cả khóa và giá trị |
| `checkedSortedMap(map, keyType, valueType)` | `SortedMap<K,V>` | Cả khóa và giá trị |
| `checkedNavigableMap(map, keyType, valueType)` | `NavigableMap<K,V>` | Cả khóa và giá trị |

Các phương thức chuyên biệt giữ lại kiểu interface cần thiết. Ví dụ, nếu API yêu cầu `NavigableSet<E>` và code cần `lower()`, `floor()` hoặc `ceiling()`, dùng `checkedNavigableSet` thay vì hạ kiểu xuống `Collection<E>`.

### 3.1. Ví dụ checked wrappers cho các kiểu collection

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Queue;
import java.util.Set;

List<String> list = Collections.checkedList(
        new ArrayList<>(), String.class);

Set<String> set = Collections.checkedSet(
        new HashSet<>(), String.class);

Queue<String> queue = Collections.checkedQueue(
        new ArrayDeque<>(), String.class);

Deque<String> deque = Collections.checkedDeque(
        new ArrayDeque<>(), String.class);
```

Với sorted/navigable collections:

```java
import java.util.Collections;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<String> sorted = Collections.checkedNavigableSet(
        new TreeSet<>(), String.class);

sorted.add("beta");
sorted.add("alpha");

System.out.println(sorted.first()); // alpha
```

Wrapper giữ đặc tính sắp xếp của collection nền. Nó **không thay comparator** và cũng không biến một collection không có thứ tự thành collection có thứ tự.

### 3.2. Dùng checked map để kiểm tra cả key và value

`checkedMap` nhận hai type token:

```java
public static <K, V> Map<K, V> checkedMap(
        Map<K, V> m, Class<K> keyType, Class<V> valueType)
```

Ví dụ:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> backing = new HashMap<>();
Map<String, Integer> checked =
        Collections.checkedMap(backing, String.class, Integer.class);

checked.put("retryCount", 3); // Hợp lệ.

// Code raw cố đưa key/value sai kiểu sẽ bị từ chối:
Map raw = checked;
try {
    raw.put(Integer.valueOf(7), "wrong");
} catch (ClassCastException rejected) {
    System.out.println("Invalid key or value");
}
```

Cả key và value đều được kiểm tra theo type token tương ứng. Với map chứa kiểu value rộng, hãy chọn type token đúng hợp đồng: `Number.class` cho phép `Integer` và `Double`; `Integer.class` chỉ cho phép đối tượng Integer.

Các biến thể `checkedSortedMap` và `checkedNavigableMap` giữ nguyên hợp đồng sắp xếp/điều hướng của map nền, đồng thời kiểm tra kiểu key và value theo token được cung cấp.

## 4. Map views và đường ghi qua entry

Một `Map<K,V>` còn cung cấp các view như `keySet()`, `values()` và `entrySet()`. Các view do checked map cung cấp tiếp tục thuộc wrapper và phải giữ quy tắc kiểm tra khi có thao tác thay đổi hợp lệ.

Ví dụ đọc và cập nhật value qua entry:

```java
Map<String, Integer> counts = Collections.checkedMap(
        new HashMap<>(), String.class, Integer.class);

counts.put("orders", 4);

Map.Entry<String, Integer> entry =
        counts.entrySet().iterator().next();

entry.setValue(5); // Hợp lệ.
System.out.println(counts.get("orders")); // 5
```

Nếu code cũ giữ một raw `Map.Entry` rồi cố gọi `setValue("five")` trên entry được lấy từ checked map, thao tác đó phải chịu kiểm tra kiểu của checked entry view. Khi viết adapter hoặc framework, cần kiểm thử cả các đường mutation qua `entrySet()`, không chỉ `put()`.

Các view vẫn phản ánh map nền; chúng không phải bản sao. Nếu một alias khác giữ map gốc và thay đổi trực tiếp, checked map không thể kiểm tra những thao tác đi vòng qua wrapper.

## 5. Giới hạn quan trọng: alias của collection nền có thể bypass kiểm tra

Checked wrapper chỉ kiểm tra các thao tác đi qua **chính wrapper**. Nếu code vẫn giữ tham chiếu tới collection nền và ghi qua tham chiếu đó, kiểm tra bị bỏ qua.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
List<String> checked = Collections.checkedList(
        backing, String.class);

List rawBacking = backing; // Alias trực tiếp tới collection nền.
rawBacking.add(Integer.valueOf(99)); // Không đi qua checked wrapper.

// Lúc đọc qua kiểu String, cast ngầm có thể gây ClassCastException.
String value = checked.get(0);
```

Dòng `rawBacking.add(99)` không gọi phương thức trên `checked`, vì thế wrapper không có cơ hội xác thực. Khi `checked.get(0)` trả phần tử thực tế, compiler chèn cast về `String` tại caller và lỗi mới xuất hiện.

### 5.1. Cách giữ ranh giới kiểm tra

Nếu muốn wrapper thật sự bảo vệ đường ghi, cần quản lý ownership:

- Chỉ chia sẻ checked wrapper cho code có quyền sửa.
- Giữ tham chiếu collection nền ở phạm vi private, không phát tán ra ngoài.
- Tránh trả backing collection qua getter hoặc callback.
- Khi nhận collection từ bên ngoài, cân nhắc tạo bản sao có kiểm tra trước khi công bố.
- Nếu phải giữ alias vì tương thích, tài liệu hóa rõ alias nào có thể sửa và đường ghi nào không được tin cậy.

Ví dụ đóng gói backing:

```java
final class NameRegistry {
    private final List<String> backing = new ArrayList<>();
    private final List<String> names =
            Collections.checkedList(backing, String.class);

    public void add(String name) {
        names.add(name);
    }

    public List<String> view() {
        return Collections.unmodifiableList(names);
    }
}
```

Trong ví dụ này, caller chỉ nhận view không sửa được; các thao tác thêm đi qua phương thức của registry. Việc giữ backing ở private giúp không lộ alias ghi trực tiếp. Nếu cần trả về view mutable cho một thành phần tin cậy, phải xác định rõ ai sở hữu quyền sửa.

### 5.2. Wrapper không làm sạch dữ liệu đã sai kiểu

Nếu backing collection đã bị nhiễm dữ liệu trước khi tạo checked wrapper, wrapper không tự quét và loại bỏ các phần tử đó. Việc tạo wrapper không phải một bước migration dữ liệu.

Trình tự nên là:

1. Xác định nguồn dữ liệu và các alias đang giữ.
2. Nếu dữ liệu cũ có thể sai kiểu, duyệt và xác thực từng phần tử.
3. Tạo collection mới chỉ chứa dữ liệu hợp lệ.
4. Bọc collection mới bằng checked wrapper nếu vẫn cần bảo vệ ranh giới raw/legacy.
5. Không tiếp tục chia sẻ collection cũ cho đường ghi không được kiểm soát.

Ví dụ chuyển dữ liệu an toàn:

```java
List<?> incoming = obtainLegacyValues();
List<String> validated = new ArrayList<>();

for (Object value : incoming) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("Expected String");
    }
    validated.add(text);
}

List<String> checked = Collections.checkedList(
        validated, String.class);
```

Đoạn này dùng pattern matching `instanceof` trong Java hiện đại. Nếu nghiệp vụ cho phép phần tử `null`, cần thêm quy tắc riêng vì `value instanceof String` trả false với `null`.

## 6. Type erasure: kiểm tra được lớp runtime, không kiểm tra generic lồng nhau

`checkedCollection` nhận `Class<E>`, vì vậy nó có thể kiểm tra lớp runtime của mỗi phần tử. Nhưng generic type arguments thường bị xóa khi chạy. Không thể viết:

```java
// Không tồn tại class literal kiểu generic:
// List<String>.class
```

Do đó, không thể yêu cầu wrapper chuẩn kiểm tra sâu rằng mỗi phần tử là một `List<String>` thay vì `List<Integer>`.

Ví dụ:

```java
@SuppressWarnings("unchecked")
Class<List<String>> impossibleToken = (Class<List<String>>) (Class<?>) List.class;
```

Đoạn cast trên chỉ tạo ra một tham chiếu type token có kiểu generic bị ép ở compile time; đối tượng runtime vẫn là `List.class`. Nó **không chứa thông tin String** và không làm kiểm tra sâu trở nên khả thi.

Khi bọc collection các list:

```java
Collection<List<String>> groups =
        Collections.checkedCollection(
                new ArrayList<>(),
                (Class) List.class);
```

Cách ép token này chỉ minh họa giới hạn; compiler sẽ cảnh báo raw/unchecked và wrapper chỉ xác nhận phần tử là một đối tượng `List`. Một `List<Integer>` vẫn qua được kiểm tra lớp đó.

### 6.1. Muốn kiểm tra generic lồng nhau thì cần validator riêng

Nếu hợp đồng yêu cầu từng phần tử phải là `List<String>`, hãy xác thực cấu trúc và phần tử:

```java
static boolean isStringList(Object value) {
    if (!(value instanceof List<?> list)) {
        return false;
    }

    for (Object item : list) {
        if (item != null && !(item instanceof String)) {
            return false;
        }
    }
    return true;
}
```

Sau khi xác thực, có thể chuyển dữ liệu thành một cấu trúc typed mới. Nếu cần bảo vệ cả các lần ghi về sau, hãy xây một abstraction chuyên biệt có validator kiểm tra từng list được thêm vào, hoặc thiết kế API không cho phép caller sửa các list con tùy ý.

Không nên dùng một `Class<List>` rồi tuyên bố collection đã được kiểm tra là `List<String>`. **Kiểm tra raw class và kiểm tra generic arguments là hai cấp khác nhau.**

## 7. Null và checked wrappers

Type token không tự đặt chính sách cấm `null`. Việc `null` có được chấp nhận hay không còn phụ thuộc vào collection/map nền.

Về nguyên tắc, phép kiểm tra `Class.cast(null)` trả `null`; vì vậy checked wrapper không từ chối `null` chỉ vì nó không phải instance của lớp token. Sau đó, collection nền quyết định có chấp nhận `null` không.

| Collection nền | `checkedList(..., String.class).add(null)` |
| --- | --- |
| `ArrayList` | Chấp nhận `null` |
| `LinkedList` | Chấp nhận `null` |
| `CopyOnWriteArrayList` | Chấp nhận `null` |
| `TreeSet` bọc bằng checked set | Phụ thuộc quy tắc comparator/natural ordering; thường không nhận `null` |
| `ArrayDeque` bọc bằng checked deque | Từ chối `null` theo hợp đồng của deque |

Đối với map, checked wrapper kiểm tra kiểu key/value; nó không thay thế chính sách null của backing map. `HashMap` có thể chấp nhận null key/value, còn `TreeMap` với natural ordering thường không chấp nhận null key.

`null` có thể hợp lệ về mặt type token nhưng vẫn không hợp lệ theo hợp đồng collection. Khi thiết kế API, hãy quy định riêng nullability và validate nếu muốn chính sách chặt hơn.

## 8. Phân biệt checked, unmodifiable và synchronized wrappers

Các nhóm wrapper của `Collections` giải quyết những vấn đề khác nhau. Không thay thế lẫn nhau.

| Wrapper | Mục tiêu | Điều nó không làm |
| --- | --- | --- |
| `checkedList` / `checkedCollection` | Kiểm tra lớp runtime của phần tử thêm qua wrapper | Không ngăn sửa dữ liệu hợp lệ, không đồng bộ thread |
| `unmodifiableList` / `unmodifiableCollection` | Chặn thao tác sửa qua view được trả về | Không ngăn alias khác sửa backing |
| `synchronizedList` / `synchronizedCollection` | Đồng bộ các thao tác qua wrapper | Không tự bảo đảm iteration an toàn nếu không khóa đúng monitor |
| `checkedMap` | Kiểm tra kiểu key/value khi thêm qua wrapper | Không làm map bất biến hoặc thread-safe |

Có thể kết hợp nhiều wrapper khi thật sự cần, nhưng phải hiểu wrapper ngoài cùng và đường truy cập được chia sẻ.

Ví dụ checked + unmodifiable:

```java
List<String> backing = new ArrayList<>();
List<String> checked =
        Collections.checkedList(backing, String.class);
List<String> readOnly =
        Collections.unmodifiableList(checked);

checked.add("safe"); // Hợp lệ.
System.out.println(readOnly); // [safe]

// readOnly.add("other"); // UnsupportedOperationException
```

View `readOnly` không cho caller sửa qua nó; `checked` vẫn kiểm tra kiểu khi chủ sở hữu thêm dữ liệu. Tuy nhiên, nếu backing bị lộ qua alias, thay đổi trực tiếp vẫn xuất hiện ở cả hai view.

Ví dụ checked + synchronized:

```java
List<String> checked = Collections.checkedList(
        new ArrayList<>(), String.class);

List<String> shared =
        Collections.synchronizedList(checked);

shared.add("one");

synchronized (shared) {
    for (String value : shared) {
        System.out.println(value);
    }
}
```

Wrapper đồng bộ bên ngoài giúp đồng bộ các thao tác thông qua `shared`. Khi duyệt collection view, cần đồng bộ trên chính wrapper theo hợp đồng của `synchronizedList`. Nếu một luồng khác sửa backing trực tiếp mà không khóa cùng monitor, bảo đảm đồng bộ bị phá vỡ.

Nếu hệ thống cần checked, synchronized và read-only cùng lúc, hãy thiết kế thứ tự wrapper và quyền truy cập rõ ràng; tránh chia sẻ backing ra ngoài các lớp kiểm soát.

## 9. Ứng dụng thực tế: tiếp nhận dữ liệu từ API cũ

Giả sử một module hiện đại dùng `List<String>` để lưu mã sự kiện, nhưng một API cũ chỉ chấp nhận raw `Collection`. Ta có thể đặt checked wrapper làm ranh giới:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;

final class EventCodes {
    private final Collection<String> codes =
            Collections.checkedCollection(
                    new ArrayList<>(), String.class);

    public void acceptLegacy(Collection rawInput) {
        // Mỗi phần tử được thêm qua checked collection.
        codes.addAll(rawInput);
    }

    public List<String> snapshot() {
        return List.copyOf(codes);
    }
}
```

Nếu `rawInput` chứa phần tử không phải `String`, thao tác thêm qua `codes` sẽ phát hiện và từ chối. Checked wrapper kiểm tra kiểu các phần tử trước khi ủy quyền thao tác thêm tập hợp cho collection nền. Dù vậy, điều đó không biến toàn bộ xử lý nghiệp vụ thành transaction: nếu còn validation khác, lỗi I/O hoặc cập nhật nhiều cấu trúc liên quan, hãy xác thực vào collection tạm và commit theo một cơ chế nguyên tử phù hợp với hệ thống.

Ví dụ validate trước khi thêm:

```java
public void acceptLegacyAtomically(Collection<?> input) {
    List<String> validated = new ArrayList<>();

    for (Object item : input) {
        if (!(item instanceof String code)) {
            throw new IllegalArgumentException("Invalid event code");
        }
        validated.add(code);
    }

    codes.addAll(validated);
}
```

Trong môi trường nhiều luồng, thao tác validate rồi commit còn cần đồng bộ nếu trạng thái đích có quy tắc phối hợp với các cập nhật khác. Checked wrapper chỉ lo kiểm tra lớp khi ghi, không tự tạo transaction.

### 9.1. Map cấu hình có ranh giới kiểu rõ

Ví dụ map nhận cấu hình từ plugin cũ:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

final class PluginSettings {
    private final Map<String, String> values =
            Collections.checkedMap(
                    new HashMap<>(),
                    String.class,
                    String.class);

    public void putLegacy(Object key, Object value) {
        Map raw = values;
        raw.put(key, value); // Sai key/value sẽ bị từ chối.
    }

    public String get(String key) {
        return values.get(key);
    }
}
```

Với hệ thống thật, nên để compiler kiểm tra kiểu ở các API mới và dùng checked wrapper ở biên tương thích. Nếu plugin cần truyền nhiều loại cấu hình, hãy định nghĩa schema cụ thể thay vì mở rộng map thành `Map<String, Object>` rồi dựa hoàn toàn vào runtime check.

## 10. Những giới hạn và lỗi thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| Tạo checked wrapper sẽ sao chép collection | Wrapper là view dựa trên collection nền |
| Wrapper tự kiểm tra toàn bộ dữ liệu cũ | Kiểm tra tập trung vào các thao tác thêm qua wrapper; dữ liệu cũ không tự được làm sạch |
| Raw alias của wrapper có thể chèn sai kiểu | Raw alias trỏ tới **wrapper** vẫn bị kiểm tra lúc chạy |
| Raw alias trỏ tới backing cũng bị kiểm tra | Không; nó đi vòng qua wrapper |
| `checkedCollection(c, List.class)` bảo đảm `List<String>` | Chỉ xác nhận raw class là `List`, không xác thực type argument |
| Checked wrapper không cho `null` | Type token không tự cấm null; backing collection quyết định |
| Checked wrapper là thread-safe | Không; cần đồng bộ riêng hoặc cấu trúc concurrent phù hợp |
| Checked wrapper cũng unmodifiable | Không; thao tác sửa hợp lệ vẫn được phép |
| Unmodifiable view bảo vệ backing khỏi mọi thay đổi | Alias khác vẫn có thể sửa backing |
| Chỉ cần kiểm tra `put()` là đủ cho checked map | Cần chú ý các đường mutation qua map views và entry |
| `initialCapacity` hay type token giới hạn kích thước collection | Không; type token kiểm tra lớp, không giới hạn dung lượng |
| Dùng checked wrapper thay generic compile-time là đủ | Generics vẫn cần thiết; wrapper là lớp phòng vệ runtime tại ranh giới |

### 10.1. Khi nào không nên dùng checked wrapper?

Không cần bọc mọi collection trong ứng dụng. Tránh thêm wrapper không cần thiết khi:

- Code mới đã kiểm soát generic đầy đủ và không có raw/legacy boundary.
- Bạn cần xác thực cấu trúc sâu của dữ liệu generic, nhưng type token chỉ có thể kiểm tra raw class.
- Dữ liệu cần được chuyển đổi hoặc chuẩn hóa chứ không chỉ từ chối sai kiểu.
- Yêu cầu thực tế là giới hạn dung lượng, đồng bộ, bất biến hoặc lưu bền vững; checked wrapper không giải quyết các mục tiêu đó.
- Collection nền bị nhiều alias không kiểm soát sửa trực tiếp, làm cho ranh giới wrapper không còn ý nghĩa.

Dùng wrapper ở **ranh giới có nguy cơ mất type safety**, ví dụ adapter giữa API legacy và module generic hiện đại. Phần còn lại của code nên tiếp tục dùng generic cụ thể để compiler hỗ trợ kiểm tra.

## 11. Bài tập tự kiểm tra

### Bài 1. Raw reference trỏ vào đâu?

```java
List<String> backing = new ArrayList<>();
List<String> checked =
        Collections.checkedList(backing, String.class);

List raw1 = checked;
List raw2 = backing;
```

- `raw1.add(10)` có thể thêm số nguyên vào backing không?
- `raw2.add(10)` có thể thêm số nguyên vào backing không?

**Đáp án:** `raw1` gọi qua checked wrapper nên bị `ClassCastException`; `raw2` gọi trực tiếp backing nên có thể thêm số nguyên. Khi đọc phần tử sai kiểu qua `checked`, code có thể lỗi ở cast do compiler chèn.

### Bài 2. Generic lồng nhau

Bạn tạo `checkedCollection` cho `Collection<List<String>>` bằng `List.class`. Một phần tử `List<Integer>` có được chấp nhận không?

**Đáp án:** Có thể được chấp nhận vì token chỉ xác thực phần tử là một đối tượng `List`. Muốn kiểm tra từng phần tử trong list, cần validator riêng hoặc một abstraction có kiểm tra sâu.

### Bài 3. Map kiểm tra gì?

Với `checkedMap(map, String.class, Number.class)`:

- Key `"attempts"`, value `Integer.valueOf(3)` có hợp lệ không?
- Key `"attempts"`, value `"three"` có hợp lệ không?
- Key `Integer.valueOf(1)`, value `3` có hợp lệ không?

**Đáp án:** Cặp đầu hợp lệ; cặp thứ hai sai value; cặp thứ ba sai key. `Number.class` chấp nhận các subtype như `Integer` và `Double`.

### Bài 4. Checked khác unmodifiable thế nào?

Một `checkedList` có cho phép `add("new")` không? Một `unmodifiableList` có cho phép thao tác đó qua view không?

**Đáp án:** Checked list cho phép thêm nếu phần tử đúng kiểu và backing cho phép. Unmodifiable view từ chối mọi thao tác sửa qua view bằng `UnsupportedOperationException`.

### Bài 5. Dữ liệu cũ đã sai kiểu

Backing list đã chứa một `Integer` do raw alias chèn trước khi tạo checked wrapper. Tạo `checkedList(backing, String.class)` có tự loại phần tử đó không?

**Đáp án:** Không. Phải duyệt và xác thực/chuyển dữ liệu, tạo collection hợp lệ mới nếu cần; wrapper không phải công cụ làm sạch dữ liệu.

### Bài 6. Chọn API phù hợp

Một plugin cũ gửi các object tùy ý, nhưng module mới chỉ muốn lưu `List<String>`. Bạn nên chỉ bọc `checkedList` hay còn bước nào?

**Đáp án:** Checked wrapper là lớp bảo vệ hữu ích cho các lần thêm qua wrapper, nhưng nó chỉ kiểm tra lớp runtime và không tự chuyển object thành String. Nên xác thực từng object, chuyển đổi theo schema nếu cần, tạo list typed mới; sau đó có thể bọc checked view tại ranh giới raw tiếp tục tồn tại.

## 12. Checklist sử dụng trong ứng dụng Java hiện đại

Trước khi đưa checked wrapper vào code:

1. **Xác định ranh giới:** API hoặc module nào có thể gửi raw/unchecked data?
2. **Chọn interface đúng:** collection, list, set, queue, deque hay map/sorted map?
3. **Chọn type token:** class token có thể biểu diễn đúng lớp runtime cần chấp nhận không?
4. **Phân biệt generic lồng:** có cần xác thực `List<String>` sâu hơn chỉ `List` không?
5. **Quản lý alias:** có ai giữ backing collection và có thể ghi trực tiếp không?
6. **Kiểm tra dữ liệu cũ:** backing có thể đã nhiễm dữ liệu sai kiểu trước khi bọc không?
7. **Định nghĩa nullability:** backing cho phép null hay nghiệp vụ cần từ chối?
8. **Chọn chính sách mutation:** checked, unmodifiable, synchronized hay kết hợp?
9. **Đồng bộ:** nếu có nhiều thread, tất cả đường truy cập có dùng cùng cơ chế đồng bộ không?
10. **Kiểm thử raw boundary:** thử chèn sai kiểu qua raw view của wrapper và qua alias backing để xác nhận đúng ranh giới.
11. **Giữ generic ở code mới:** đừng thay kiểm tra compile-time bằng raw type chỉ vì đã có checked wrapper.
12. **Xem lại khi bỏ legacy:** khi không còn raw caller, có thể loại bỏ wrapper và giữ API generic thuần hơn.

## 13. Tài liệu tham khảo

- [Java SE 25 API — `java.util.Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): các phương thức `checkedCollection`, `checkedList`, `checkedSet`, `checkedQueue`, `checkedMap` và các biến thể.
- [Java SE 25 API — `Collection`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): hợp đồng thao tác thêm, xóa và view của collection.
- [Java SE 25 API — `Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): hợp đồng key, value, entry và các view.
- [Java Language Specification `4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): lý do tham số generic không được giữ đầy đủ như kiểu runtime.
- [Java Language Specification `4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): giới hạn của kiểu có thể kiểm tra ở runtime.

**Ghi nhớ:** `Collections.checked...` tạo view có kiểm tra kiểu động cho các thao tác ghi **đi qua wrapper**. Nó hữu ích khi kết nối code generic hiện đại với raw/legacy API. Wrapper không sao chép, không làm sạch dữ liệu cũ, không chặn alias ghi trực tiếp vào backing và không kiểm tra sâu generic arguments đã bị erasure. Hãy giữ generic compile-time, đặt checked wrapper đúng ranh giới và quản lý ownership của collection nền.
