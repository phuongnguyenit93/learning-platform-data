# Duyệt bằng vòng lặp, Iterator và Iterable

> **Chương:** Collections trong Java  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; sử dụng Java Collections và Stream API. Người học phân biệt batch, streaming, xử lý phân tán, đồng thời làm việc với trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **vòng lặp theo chỉ số** (`for`), **enhanced for** (`for-each`), `Iterator<E>` và `Iterable<E>` theo trách nhiệm, mức kiểm soát và điều kiện sử dụng.
2. Giải thích hợp đồng `hasNext()`, `next()`, `remove()`, `forEachRemaining()` và vì sao `next()` phải báo `NoSuchElementException` khi hết phần tử.
3. Chọn cách duyệt phù hợp với `ArrayList`, `LinkedList`, `Set` và các *view* của `Map`; không giả định mọi collection có chỉ số hoặc thứ tự ổn định.
4. Biết khi nào có thể **xóa phần tử bằng chính Iterator**, khi nào `UnsupportedOperationException` hoặc `ConcurrentModificationException` có thể xuất hiện.
5. Tự cài đặt `Iterable<Payment>` với iterator lọc lười (*lazy filtering*), bảo đảm hai lần gọi `hasNext()` liên tiếp không bỏ phần tử và mỗi lần `iterator()` có thể bắt đầu lượt duyệt mới khi nguồn hỗ trợ.
6. Viết ví dụ Java 17 so `SUM/COUNT` theo khách hàng qua `for` chỉ số, enhanced for, `Iterator`, custom `Iterable` và Stream API; đối chiếu kết quả thay vì chỉ so tốc độ.
7. Nhận diện ranh giới giữa **duyệt trong bộ nhớ**, đọc dữ liệu theo chunk, đọc stream liên tục và xử lý phân tán: thứ tự, bộ nhớ, backpressure, checkpoint, retry và đóng tài nguyên.
8. Thiết kế kiểm thử cho tập rỗng, null, mutation, iterator hết phần tử, dữ liệu sai, thứ tự, iterator dùng một lần và các sai lệch tổng hợp.

## 2. “Duyệt” là một hợp đồng truy cập dữ liệu, không chỉ là cú pháp vòng lặp

Trong pipeline `DATA_PROCESSING`, một tập thanh toán có thể trải qua:

```text
source → validate → filter(PAID) → normalize(amount)
       → groupBy(customerId) → SUM / COUNT → output
```

Ở từng bước, cần trả lời:

- Dữ liệu hiện là **List trong RAM**, một `Set`, một `Map` hay kết quả đọc theo lô?
- Có cần **vị trí chỉ số** để gắn `sourceOrdinal`/đối soát, hay chỉ cần từng phần tử?
- Dữ liệu có thể bị **xóa/sửa trong lúc duyệt** không?
- Mỗi phần tử có thể được đọc **nhiều lượt** hay chỉ một lượt?
- Có cần tạm dừng, hủy, đóng file/network cursor hoặc lưu checkpoint khi lỗi?
- Thứ tự duyệt có ảnh hưởng kết quả, ví dụ `first/last`, top K hay `SUM/COUNT` theo khóa?

Hai đoạn Java cùng trả tổng đúng trên một `ArrayList` nhỏ vẫn có thể khác biệt lớn khi đổi sang `LinkedList`, `HashSet` hoặc một nguồn lazy không thể duyệt lại.

### Bốn cách diễn đạt thường gặp

```java
List<String> ids = List.of("p-01", "p-02", "p-03");

// 1. Chỉ số (List có get(index)).
for (int i = 0; i < ids.size(); i++) {
    System.out.println(i + ": " + ids.get(i));
}

// 2. Enhanced for, không cần chỉ số.
for (String id : ids) {
    System.out.println(id);
}

// 3. Iterator điều khiển thủ công bước tiến.
Iterator<String> it = ids.iterator();
while (it.hasNext()) {
    System.out.println(it.next());
}

// 4. Iterable là đối tượng CUNG CẤP Iterator cho for-each.
Iterable<String> iterable = ids;
for (String id : iterable) {
    System.out.println(id);
}
```

Đây là các đoạn minh họa cần `import java.util.List;` và `import java.util.Iterator;`. Ở ví dụ cuối, `Iterable` **không** phải cú pháp thứ tư để di chuyển con trỏ: nó là **giao diện của nguồn có thể cung cấp iterator**.

## 3. Bản đồ quan hệ giữa các API

```mermaid
flowchart TD
    I["Iterable<E>"] -->|iterator()| T["Iterator<E>"]
    T --> H["hasNext()"]
    T --> N["next()"]
    T --> R["remove() (tùy hỗ trợ)"]
    T --> F["forEachRemaining()"]
    I --> C["Collection<E>"]
    C --> L["List<E>"]
    C --> S["Set<E>"]
    C --> Q["Queue<E>"]
    M["Map<K,V> không extends Iterable"] --> K["keySet()"]
    M --> V["values()"]
    M --> E["entrySet()"]
    K --> I
    V --> I
    E --> I
    L --> LI["listIterator() → ListIterator<E>"]
```

Mô hình trên thể hiện quan hệ quan trọng:

- `Iterable<T>` là interface có phương thức chính `Iterator<T> iterator()`. Nó cũng có các phương thức mặc định như `forEach` và `spliterator`.
- `Iterator<T>` giữ **trạng thái của một lượt duyệt**. Nó biết phần tử kế tiếp, cho phép `hasNext` và `next`; `remove` chỉ hoạt động nếu implementation hỗ trợ.
- `Collection<T>` kế thừa `Iterable<T>`; `List`, `Set`, `Queue` là các interface con của Collection.
- `Map<K,V>` **không phải `Collection` hay `Iterable`**. Muốn duyệt phải chọn `keySet()`, `values()` hoặc `entrySet()`.
- `ListIterator<T>` mở rộng Iterator với khả năng duyệt ngược, quản lý vị trí con trỏ và một số thao tác chỉnh sửa List có điều kiện.

Vì vậy:

```java
// Hợp lệ nếu iterable cung cấp Iterator:
for (String id : List.of("p-01", "p-02")) { /* ... */ }

// Không hợp lệ: Iterator không tự là Iterable:
// for (String id : List.of("p-01").iterator()) { /* ... */ }

// Không hợp lệ: Map không trực tiếp là Iterable:
// for (var entry : Map.of("c-01", 1)) { /* ... */ }
```

**Ngoại lệ về cú pháp for-each:** enhanced `for` còn dùng trực tiếp được với **mảng** (`String[]`, `int[]`) dù mảng không implement `Iterable`. Đối với mảng, Java có cơ chế duyệt riêng; không giả định compiler luôn gọi `iterator()`.

## 4. Vòng lặp chỉ số: khi cần vị trí và truy cập ngẫu nhiên

```java
List<String> ids = List.of("p-01", "p-02", "p-03");
for (int i = 0; i < ids.size(); i++) {
    String id = ids.get(i);
    System.out.println("index=" + i + ", id=" + id);
}
```

### Phù hợp khi nào?

- Đầu vào là `List` có truy cập theo chỉ số hiệu quả, như `ArrayList`.
- Cần so sánh phần tử `i` và `i+1`, duyệt theo bước nhảy, giữ hoặc in chỉ số nguồn.
- Cần xử lý một dải `[fromInclusive,toExclusive)` đã định nghĩa rõ để chia chunk batch.
- Muốn duyệt ngược theo chỉ số trên `ArrayList`.

### Vấn đề hiệu năng của LinkedList

Với `ArrayList`, `get(i)` thường có chi phí `O(1)`, nên duyệt N phần tử theo chỉ số là `O(N)`.

Với `LinkedList`, `get(i)` phải tìm vị trí từ đầu hoặc cuối danh sách, có thể tốn `O(N)` mỗi lần. Khi lặp toàn bộ chỉ số 0…N−1, tổng chi phí có thể thành **`O(N²)`**.

```java
List<String> linked = new LinkedList<>();
// ... nạp nhiều phần tử ...

// Không nên chọn dạng này cho LinkedList lớn:
for (int i = 0; i < linked.size(); i++) {
    use(linked.get(i));
}

// Duyệt tuần tự bằng Iterator/enhanced for phù hợp hơn:
for (String item : linked) {
    use(item);
}
```

Đây là pseudocode: `use` phải là hàm được khai báo trong ứng dụng, cần import `List` và `LinkedList`.

**Không kết luận “for chỉ số luôn nhanh hơn for-each”.** Độ phức tạp của cấu trúc dữ liệu và chi phí xử lý bên trong thường quan trọng hơn cú pháp.

### Lỗi chỉ số khi xóa phần tử

```java
List<String> ids = new ArrayList<>(
    List.of("bad-1", "bad-2", "ok"));

for (int i = 0; i < ids.size(); i++) {
    if (ids.get(i).startsWith("bad-")) {
        ids.remove(i);
    }
}
```

Sau khi xóa ở vị trí i, phần tử phía sau **dịch về i**, nhưng vòng lặp lại tăng i, nên có thể bỏ qua phần tử kế tiếp. Dùng `Iterator.remove()`, `removeIf()` hoặc giải pháp chỉ số được kiểm soát nếu thực sự cần mutate.

## 5. Enhanced for: cú pháp đơn giản cho Iterable và mảng

```java
List<String> ids = List.of("p-01", "p-02");
for (String id : ids) {
    System.out.println(id);
}
```

Khi biểu thức sau dấu `:` có kiểu `Iterable`, trình biên dịch về mặt ngữ nghĩa sử dụng một `Iterator` để lấy các phần tử. Điều đó mang lại:

- Không phải quản lý biến `i`, `hasNext` hay `next`.
- Hoạt động cho `List`, `Set`, collection view của `Map` và custom `Iterable`.
- Rất hợp với thao tác chỉ **đọc/validate/tổng hợp** theo từng phần tử.
- Không cho truy cập trực tiếp iterator đang được dùng để gọi `remove` an toàn.

### Biến lặp không phải vị trí sửa phần tử trong Collection

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "p-02"));
for (String id : ids) {
    id = id.toUpperCase(); // Chỉ gán lại biến id.
}
// Danh sách ids vẫn chứa "p-01", "p-02".
```

Với object mutable, gọi `id.setSomething(...)` có thể sửa trạng thái object, nhưng việc đó **khác** gán lại biến tham chiếu. Trong pipeline dữ liệu nên ưu tiên tạo record/DTO bất biến mới thay vì sửa object shared đang được các worker khác đọc.

### Không xóa trực tiếp khỏi danh sách bằng for-each

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "drop", "p-02"));

// KHÔNG NÊN: sửa cấu trúc List từ ngoài Iterator của for-each.
for (String id : ids) {
    if ("drop".equals(id)) {
        ids.remove(id);
    }
}
```

Với `ArrayList`, điều này **có thể ném `ConcurrentModificationException`**, nhưng không phải mọi trường hợp đều ném một cách chắc chắn hoặc ngay lập tức. Đừng dựa vào việc ví dụ nhỏ “chạy qua không lỗi” để coi cách sửa này hợp lệ.

**Nguyên tắc:** enhanced for khi chỉ duyệt; muốn xóa có kiểm soát thì dùng explicit `Iterator` hoặc `removeIf` trên collection hỗ trợ.

## 6. Iterator: đối tượng quản lý một lượt duyệt

Hợp đồng cốt lõi:

```java
Iterator<String> it = List.of("a", "b").iterator();
while (it.hasNext()) {
    String value = it.next();
    System.out.println(value);
}
```

| Phương thức | Vai trò | Chú ý |
|---|---|---|
| `hasNext()` | Báo có phần tử kế tiếp hay không | Không tiêu thụ phần tử trong iterator thông thường; nhiều lần gọi liên tiếp không nên bỏ qua phần tử |
| `next()` | Trả phần tử tiếp theo và di chuyển con trỏ | Ném `NoSuchElementException` khi không còn |
| `remove()` | Xóa khỏi collection gốc phần tử cuối cùng do `next()` trả, nếu được hỗ trợ | Không phải mọi iterator cho phép; chỉ gọi theo state machine của nó |
| `forEachRemaining(action)` | Tiếp tục duyệt các phần tử còn lại với `Consumer` | Dùng chính iterator và tiêu thụ những phần tử còn lại; callback có thể ném lỗi |

### Chuyển trạng thái của Iterator

```text
Iterator mới tạo: đứng trước phần tử đầu
    hasNext() ──► true / false
    next()    ──► lấy phần tử và tiến một bước
    remove()  ──► xóa phần tử vừa lấy (nếu hỗ trợ)
    next()    ──► tiếp tục tới phần tử sau
    ...
    hasNext() ──► false
    next()    ──► NoSuchElementException
```

**Không gọi `next()` hai lần cho cùng một điều kiện**:

```java
// SAI Ý ĐỊNH: tiêu thụ tới hai phần tử trong mỗi vòng.
while (it.hasNext()) {
    if (matches(it.next())) {
        process(it.next());
    }
}
```

Đây là pseudocode với `matches` và `process` giả định đã khai báo. Mỗi lần `next()` là **một bước tiến**; phần tử kiểm tra có thể khác phần tử xử lý. Đúng hơn:

```java
while (it.hasNext()) {
    String value = it.next();
    if (matches(value)) {
        process(value);
    }
}
```

### Kết thúc iterator không tự bắt đầu lại

`Iterator` đại diện cho **một lượt duyệt**; sau khi hết, muốn duyệt lại một List thông thường phải gọi `list.iterator()` để lấy iterator mới. Tự giữ iterator cũ rồi gọi `next()` lần nữa không reset vị trí.

## 7. Iterator.remove: xóa có kiểm soát khỏi Collection mutable

Ví dụ loại các giao dịch không thuộc tập tính doanh thu:

```java
List<Payment> paidOnly = new ArrayList<>(source);
Iterator<Payment> it = paidOnly.iterator();

while (it.hasNext()) {
    Payment payment = it.next();
    if (payment.status() != Status.PAID) {
        it.remove();
    }
}
```

Đây là pseudocode vì `Payment`, `Status` và `source` cần được định nghĩa (bản hoàn chỉnh ở mục 12).

**Điều kiện quan trọng:**

- `Iterator.remove()` mặc định có thể ném `UnsupportedOperationException`; implementation phải hỗ trợ thay đổi cấu trúc.
- `List.of(...)` tạo List không sửa được; gọi `remove` qua iterator của nó không được cho phép.
- Trong ví dụ dùng `new ArrayList<>(source)` vì muốn thay đổi **bản sao**, giữ nguồn gốc để đối soát.
- Không gọi `remove()` trước `next()`; không gọi hai lần `remove()` liên tiếp nếu không có `next()` ở giữa: sẽ gặp `IllegalStateException` nếu `remove` được hỗ trợ.
- Xóa bằng `it.remove()` thay đổi collection đang duyệt theo cách iterator cho phép; xóa cùng lúc từ một đường khác thì không có bảo đảm đó.
- Iterator không bảo đảm an toàn đa luồng chỉ vì nó có `remove()`.

### Khi chỉ muốn lọc đơn giản

```java
List<String> working = new ArrayList<>(
    List.of("ok-1", "drop", "ok-2"));
working.removeIf("drop"::equals);
// working = ["ok-1", "ok-2"]
```

`removeIf` có ngữ nghĩa xóa in-place và phải được collection hỗ trợ. Nếu muốn **giữ nguồn bất biến** và tạo một tập mới, dùng `stream().filter(...).toList()` hoặc tạo List riêng qua vòng lặp; không sửa input chỉ để tiết kiệm vài dòng code.

## 8. Iterable: nguồn cung cấp Iterator, không phải Iterator

`Iterable<T>` khai báo:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
    // forEach(...) và spliterator(...) có implementation mặc định.
}
```

Đoạn trên là hình thức rút gọn để giải thích interface tiêu chuẩn; không tạo lại interface `java.lang.Iterable` trong ứng dụng.

Một class custom có thể implement `Iterable` mà không cần implement toàn bộ `Collection`:

```java
final class ThreeIds implements Iterable<String> {
    @Override
    public Iterator<String> iterator() {
        return List.of("p-01", "p-02", "p-03").iterator();
    }
}

for (String id : new ThreeIds()) {
    System.out.println(id);
}
```

Ở đây `iterator()` tạo một iterator mới mỗi lần, nên hai lượt for-each đều đọc ba ID. Nhưng **giao diện `Iterable` không tự hứa rằng mọi nguồn đều có thể phát lại**: nếu implementation bọc socket, cursor một lần hoặc hàng đợi tiêu thụ, việc gọi `iterator()` hai lần có thể không hợp lệ hoặc không trả cùng dữ liệu.

### Thiết kế một Iterable dùng được nhiều lần

Nếu muốn contract “duyệt lại được”, cần:

1. Nguồn nền ổn định (ví dụ snapshot/List bất biến).
2. Mỗi `iterator()` tạo trạng thái duyệt riêng, không chia sẻ biến con trỏ tiến độ.
3. Quy tắc lọc/biến đổi có thể tái hiện hoặc được chốt version.
4. Không phụ thuộc vào trạng thái network/cursor đã bị tiêu thụ.

Ngược lại, nếu chỉ một lượt, phải **nêu rõ** “single-use” trong API và xác định ai sở hữu tài nguyên/đóng cursor.

## 9. Iterator lọc lười: hasNext phải giữ lại phần tử đã tìm

Muốn trả về chỉ các payment `PAID` mà không tạo sẵn một `List` mới, ta có thể xây một `Iterable<Payment>` lọc lười. Đây là cách hiểu sâu về quan hệ giữa Iterable và Iterator.

### Sai lầm phổ biến

```java
// PSEUDOCODE SAI: hasNext() tiêu thụ phần tử nhưng không lưu lại.
boolean hasNext() {
    while (source.hasNext()) {
        if (isPaid(source.next())) {
            return true;
        }
    }
    return false;
}

Payment next() {
    return source.next(); // Đây có thể là phần tử SAU payment PAID!
}
```

Nếu `hasNext()` đã gọi `source.next()` để tìm payment hợp lệ, phương thức `next()` của iterator lọc phải **trả lại chính phần tử đã tìm**, không lấy thêm một phần tử mới.

### Bất biến của bộ đệm một phần tử

```text
hasNext():
  nếu đã có buffered → true
  nếu chưa: tìm payment PAID, lưu buffered và đánh dấu ready
  nếu hết → false

next():
  gọi hasNext() để chắc còn phần tử
  lấy buffered làm kết quả
  xóa trạng thái buffered/ready
  trả payment đã tìm
```

Do đó:

```text
it.hasNext() → true  (tìm e-01, lưu)
it.hasNext() → true  (không tìm thêm)
it.next()    → e-01  (đúng phần tử đã lưu)
it.hasNext() → ...   (tìm tiếp)
```

Mẫu code hoàn chỉnh có `PaidIterable` nằm ở mục 12. Bộ đệm thêm là **`O(1)` phần tử**, không phải một bản sao của toàn bộ tập đã lọc. Nhưng nguồn List trong RAM vẫn đã giữ tất cả phần tử; “lazy filtering” **không tự làm tổng RAM của nguồn bằng O(1)**.

## 10. Duyệt các cấu trúc Collection theo đặc tính thực tế

| Cấu trúc | Có chỉ số? | Thứ tự thường dùng | Cách duyệt phù hợp |
|---|---|---|---|
| `ArrayList<E>` | Có; `get(i)` hiệu quả | Encounter order theo vị trí List | Indexed for, enhanced for, Iterator |
| `LinkedList<E>` | Có qua List nhưng `get(i)` tốn tìm vị trí | Thứ tự List | Enhanced for, Iterator hoặc ListIterator |
| `HashSet<E>` | Không | **Không cam kết thứ tự ổn định** | Enhanced for, Iterator |
| `LinkedHashSet<E>` | Không | Thứ tự chèn (đối với dùng thông thường) | Enhanced for, Iterator |
| `TreeSet<E>` | Không | Theo comparator/natural order | Enhanced for, Iterator |
| `ArrayDeque<E>` | Không có `get(i)` | Duyệt theo thứ tự deque định nghĩa | Iterator; dùng `poll` khi muốn **tiêu thụ hàng đợi** |
| `HashMap<K,V>` | Không; Map không Iterable | **Không cam kết thứ tự** | `entrySet()`, `keySet()`, `values()` |
| `LinkedHashMap<K,V>` | Không | Insertion order hoặc access order theo cấu hình | `entrySet()` |
| `TreeMap<K,V>` | Không | Theo comparator/natural order của key | `entrySet()` |

### Map cần chọn dữ liệu đang duyệt

```java
Map<String, BigDecimal> totals = Map.of(
    "c-01", new BigDecimal("115.00"),
    "c-02", new BigDecimal("25.00"));

for (Map.Entry<String, BigDecimal> entry : totals.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

Muốn dùng cả key và value, `entrySet()` thường phù hợp hơn việc lặp `keySet()` rồi `get(key)` lần nữa; đặc biệt khi cấu trúc Map có chi phí lookup đáng kể. Không gắn ý nghĩa “giao dịch đầu tiên” cho phần tử đầu một `HashMap`.

### Order là một phần của hợp đồng kết quả

`SUM` và `COUNT` với `BigDecimal` chính xác có thể không phụ thuộc thứ tự duyệt. Nhưng `first`, `last`, chọn latest revision, top K với tie-break, window event time và serialization snapshot **có thể phụ thuộc thứ tự**. Nếu cần file đầu ra ổn định, hãy sort theo comparator được quy định:

```java
new TreeMap<>(totals).forEach((key, amount) ->
    System.out.println(key + "=" + amount));
```

`TreeMap` sắp theo key cho output, không tự chọn quy tắc “event đầu tiên” của nguồn.

## 11. Độ phức tạp: chọn cách duyệt theo cả nguồn và thao tác

Gọi N là số phần tử cần duyệt; bảng dưới giả định không có callback nặng, không có I/O hay mutation:

| Phương án | Cấu trúc ví dụ | Chi phí tổng thường gặp | Bộ nhớ phụ |
|---|---|---|---|
| `for (i) + get(i)` | `ArrayList` | `O(N)` | `O(1)` |
| `for (i) + get(i)` | `LinkedList` | Có thể `O(N²)` | `O(1)` |
| Enhanced for / Iterator | `ArrayList/LinkedList` | `O(N)` | `O(1)` cho iterator |
| Enhanced for / Iterator | `HashSet` | Phụ thuộc cấu trúc và kích thước bảng băm; không gán cứng O(N) theo số entry khi capacity rất lớn | `O(1)` iterator |
| `entrySet()` | `HashMap` | Duyệt theo bảng băm; không có thứ tự | `O(1)` iterator |
| Iterator lọc lười | List nguồn + predicate O(1) | `O(N)` | `O(1)` bộ đệm |
| `stream().filter(...).toList()` | List nguồn | `O(N)` cho filter | `O(K)` cho K phần tử kết quả |
| `removeIf` trên `ArrayList` | Mutable ArrayList | Thường hiệu quả một lượt duyệt + nén | Phụ thuộc implementation |

**Lưu ý:** bảng nói về duyệt trong RAM. Nếu mỗi `process(payment)` gọi HTTP mất 100 ms, chi phí I/O thường áp đảo khác biệt giữa `for` và `Iterator`. Với `groupBy`, bộ nhớ cho map trạng thái phụ thuộc số khóa, **không phải** bộ nhớ bản thân iterator.

### Thế nào là “một lượt qua dữ liệu”?

Một lượt duyệt chỉ cho phép xử lý từng phần tử nếu toàn bộ thông tin cần thiết có thể cập nhật tăng dần, ví dụ `SUM/COUNT`. Muốn xác định top K, median, join hoặc dedup chính xác có thể cần giữ trạng thái phụ; bản thân đổi `for` sang `Iterator` **không xóa chi phí thuật toán**.

## 12. Java 17 hoàn chỉnh: năm con đường duyệt, một kết quả SUM/COUNT

Ví dụ này dùng tám giao dịch đã chuẩn hóa; chỉ giao dịch `PAID` mới đóng góp vào báo cáo theo `customerId`.

**Dữ liệu đầu vào và hợp đồng:**

- Tám `Payment` với `paymentId` riêng biệt, amount USD không âm và có đúng hai chữ số thập phân.
- Hai payment `PENDING` được validate nhưng **không** tính vào doanh thu.
- Sáu payment `PAID` có tổng `150.00 USD`, mỗi khách `c-01`, `c-02` và `c-03` có hai payment.
- Nguồn `List.of(...)` bất biến; các bản ghi `record` cũng bất biến.
- Các cách duyệt phải đưa ra **cùng `Map<String,Stats>`**, không được phụ thuộc thứ tự task/Map. Dùng Java Stream làm một phép đối chiếu và có thêm đáp án tính tay.
- Ví dụ `Iterator.remove` chỉ sửa `new ArrayList<>(source)`, không sửa nguồn chuẩn.

Lưu thành `CollectionTraversalExample.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class CollectionTraversalExample {
    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    record Summary(Map<String, Stats> byCustomer) {}

    static void validate(Payment payment) {
        if (payment == null
                || payment.paymentId() == null
                || payment.paymentId().isBlank()
                || payment.customerId() == null
                || payment.customerId().isBlank()
                || payment.status() == null
                || payment.amountUsd() == null
                || payment.amountUsd().signum() < 0
                || payment.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static final class Accumulator {
        private final Map<String, Stats> totals = new HashMap<>();

        void acceptPaid(Payment payment) {
            if (payment.status() == Status.PAID) {
                totals.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1L),
                    Stats::plus
                );
            }
        }

        Summary snapshot() {
            return new Summary(Map.copyOf(totals));
        }
    }

    // 1. Indexed for trên List; phù hợp ArrayList.
    static Summary indexedFor(List<Payment> rows) {
        Accumulator a = new Accumulator();
        for (int i = 0; i < rows.size(); i++) {
            Payment p = rows.get(i);
            validate(p);
            a.acceptPaid(p);
        }
        return a.snapshot();
    }

    // 2. Enhanced for dựa vào Iterable.
    static Summary enhancedFor(Iterable<Payment> rows) {
        Accumulator a = new Accumulator();
        for (Payment p : rows) {
            validate(p);
            a.acceptPaid(p);
        }
        return a.snapshot();
    }

    // 3. Explicit Iterator.
    static Summary iteratorWhile(Iterable<Payment> rows) {
        Accumulator a = new Accumulator();
        Iterator<Payment> it = rows.iterator();
        while (it.hasNext()) {
            Payment p = it.next(); // Đúng một lần mỗi vòng.
            validate(p);
            a.acceptPaid(p);
        }
        return a.snapshot();
    }

    // 4. Custom Iterable lọc PAID lười;
    // mỗi iterator() tạo một trạng thái duyệt độc lập.
    static final class PaidIterable implements Iterable<Payment> {
        private final List<Payment> source;

        PaidIterable(List<Payment> source) {
            this.source = List.copyOf(source);
        }

        @Override
        public Iterator<Payment> iterator() {
            Iterator<Payment> base = source.iterator();

            return new Iterator<>() {
                private Payment buffered;
                private boolean ready;

                @Override
                public boolean hasNext() {
                    if (ready) {
                        return true;
                    }
                    while (base.hasNext()) {
                        Payment candidate = base.next();
                        validate(candidate);
                        if (candidate.status() == Status.PAID) {
                            buffered = candidate;
                            ready = true;
                            return true;
                        }
                    }
                    return false;
                }

                @Override
                public Payment next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException();
                    }
                    Payment result = buffered;
                    buffered = null;
                    ready = false;
                    return result;
                }
                // remove() không override: mặc định không hỗ trợ.
            };
        }
    }

    // 5. Stream API làm oracle độc lập về cách duyệt.
    static Summary streamReference(List<Payment> rows) {
        Map<String, Stats> result = rows.stream()
            .peek(CollectionTraversalExample::validate)
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toMap(
                Payment::customerId,
                p -> new Stats(p.amountUsd(), 1L),
                Stats::plus
            ));
        return new Summary(Map.copyOf(result));
    }

    static Payment p(
            String id, String customer, Status status,
            String amountUsd) {
        return new Payment(
            id, customer, status, new BigDecimal(amountUsd)
        );
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            p("p-01", "c-01", Status.PAID, "100.00"),
            p("p-02", "c-02", Status.PAID, "20.00"),
            p("p-03", "c-01", Status.PENDING, "999.00"),
            p("p-04", "c-01", Status.PAID, "15.00"),
            p("p-05", "c-03", Status.PAID, "7.50"),
            p("p-06", "c-01", Status.PENDING, "30.00"),
            p("p-07", "c-03", Status.PAID, "2.50"),
            p("p-08", "c-02", Status.PAID, "5.00")
        );

        Summary indexResult = indexedFor(source);
        Summary forEachResult = enhancedFor(source);
        Summary iteratorResult = iteratorWhile(source);
        PaidIterable paidView = new PaidIterable(source);
        Summary lazyResult = enhancedFor(paidView);
        Summary secondPass = enhancedFor(paidView);
        Summary oracle = streamReference(source);

        // Lọc in-place trên BẢN SAO bằng Iterator.remove().
        List<Payment> mutable = new ArrayList<>(source);
        Iterator<Payment> it = mutable.iterator();
        while (it.hasNext()) {
            Payment payment = it.next();
            validate(payment);
            if (payment.status() != Status.PAID) {
                it.remove();
            }
        }
        Summary afterRemoval = enhancedFor(mutable);

        // Kiểm tra hasNext() gọi hai lần không nuốt phần tử.
        Iterator<Payment> check = paidView.iterator();
        if (!check.hasNext() || !check.hasNext()
                || !"p-01".equals(check.next().paymentId())) {
            throw new AssertionError("ITERATOR_LOOKAHEAD_BROKEN");
        }

        if (!indexResult.equals(oracle)
                || !forEachResult.equals(oracle)
                || !iteratorResult.equals(oracle)
                || !lazyResult.equals(oracle)
                || !secondPass.equals(oracle)
                || !afterRemoval.equals(oracle)
                || mutable.size() != 6
                || !new Stats(new BigDecimal("115.00"), 2L)
                    .equals(oracle.byCustomer().get("c-01"))
                || !new Stats(new BigDecimal("25.00"), 2L)
                    .equals(oracle.byCustomer().get("c-02"))
                || !new Stats(new BigDecimal("10.00"), 2L)
                    .equals(oracle.byCustomer().get("c-03"))) {
            throw new AssertionError("TRAVERSAL_MISMATCH");
        }

        long paidCount = oracle.byCustomer().values().stream()
            .mapToLong(Stats::count).sum();
        BigDecimal paidSum = oracle.byCustomer().values().stream()
            .map(Stats::sumUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
        if (paidCount != 6
                || paidSum.compareTo(new BigDecimal("150.00")) != 0) {
            throw new AssertionError("TOTAL_MISMATCH");
        }

        System.out.println("Input=" + source.size()
            + " Paid=" + paidCount
            + " Filtered=" + (source.size() - paidCount));
        System.out.println("Five traversal paths match=true");
        System.out.println("Mutable after Iterator.remove="
            + mutable.size());
        new TreeMap<>(oracle.byCustomer()).forEach((customer, stats) ->
            System.out.println(customer + " sum="
                + stats.sumUsd().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Paid total=" + paidSum.toPlainString());
        System.out.println("Reconciled=true");
    }
}
```

Kết quả dự kiến:

```text
Input=8 Paid=6 Filtered=2
Five traversal paths match=true
Mutable after Iterator.remove=6
c-01 sum=115.00 count=2
c-02 sum=25.00 count=2
c-03 sum=10.00 count=2
Paid total=150.00
Reconciled=true
```

Trong ví dụ này, “năm con đường” gồm `indexedFor`, `enhancedFor`, `iteratorWhile`, `PaidIterable` và `streamReference`; còn lượt thứ hai qua `PaidIterable` và bản lọc bằng `Iterator.remove` là các phép kiểm tra bổ sung.
## 13. Giải thích ví dụ: một kết quả nhưng các cơ chế duyệt khác nhau

| Cách duyệt | Cơ chế | Có sửa nguồn không? |
|---|---|---|
| `indexedFor` | `rows.get(i)` với chỉ số | Không |
| `enhancedFor` | Iterator được tạo từ Iterable | Không |
| `iteratorWhile` | Gọi `hasNext()` và `next()` trực tiếp | Không |
| `PaidIterable` | Iterator lọc lười có buffer riêng | Không |
| `streamReference` | Stream `filter` rồi `Collectors.toMap` | Không |
| `Iterator.remove` | Xóa từ `ArrayList` bản sao | **Có**, nhưng chỉ trong bản sao |

Trong ví dụ:

\[
\mathrm{recordsRead}=8=\mathrm{recordsPaid}(6)+\mathrm{recordsPending}(2).
\]

\[
\sum_k\mathrm{groupCount}[k]=6,\qquad
\sum_k\mathrm{groupSum}[k]=115+25+10=150.00.
\]

Một lỗi bỏ sót payment c-01 và cộng trùng payment c-02 có thể không đổi tổng tiền chung nếu hai amount bằng nhau. Vì thế phải so **tập khóa và `SUM/COUNT` từng khách**, không chỉ toàn bộ `SUM`.

### Đọc lại được nhờ tạo iterator mới

`PaidIterable.iterator()` tạo `Iterator<Payment> base` mới ngay trong mỗi lần gọi. Hai lượt `enhancedFor(paidView)` do đó không chia sẻ vị trí con trỏ. Nếu lưu duy nhất một iterator trong field rồi trả lại nó cho mọi lời gọi `iterator()`, lượt thứ hai có thể không trả dữ liệu nào.

### Vì sao `hasNext()` phải giữ bộ đệm?

Khi `hasNext()` gặp phần tử PAID, nó đặt vào `buffered` và đánh dấu `ready`. Lần `hasNext()` tiếp theo trả true **mà không gọi thêm `base.next()`**; `next()` lấy ra chính phần tử buffer. Sau `next()`, biến `ready` chuyển false và vòng duyệt mới tìm phần tử tiếp theo. Đó là điều kiện để không nuốt phần tử chỉ vì client kiểm tra `hasNext()` nhiều lần.

### Điều các phép kiểm tra không chứng minh

- Đây là nguồn `List.of` bất biến, không phải cursor mạng. Một iterator đọc file hay HTTP có thể phát sinh I/O ngay trong `hasNext()`.
- `List.copyOf(source)` tạo bản sao danh sách không sửa được, nhưng **không deep-copy** object mutable bên trong; dữ liệu mẫu dùng record chứa giá trị bất biến.
- Các cách duyệt đều validate mọi payment; nếu chuyển `validate` sau `filter`, có thể âm thầm không kiểm tra PENDING sai schema. Đây là thay đổi hợp đồng xử lý.
- `PaidIterable` không hỗ trợ `remove()`; iterator mặc định ném `UnsupportedOperationException`.
- `Map.copyOf` không đảm bảo thứ tự iterator; vì vậy xuất báo cáo dùng `TreeMap` để có key order ổn định.

## 14. ListIterator: đi ngược và chỉnh danh sách có điều kiện

`ListIterator<E>` mở rộng `Iterator<E>` dành riêng cho `List`, có:

- `hasPrevious()` và `previous()` để duyệt ngược.
- `nextIndex()` và `previousIndex()` để biết vị trí con trỏ.
- `set(E)` để thay phần tử vừa truy cập, nếu implementation hỗ trợ.
- `add(E)` để chèn tại vị trí con trỏ khi cho phép.
- `remove()` để xóa phần tử vừa truy cập theo state machine của iterator.

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "p-02", "p-03"));
ListIterator<String> cursor = ids.listIterator();

while (cursor.hasNext()) {
    String id = cursor.next();
    if (id.equals("p-02")) {
        cursor.set("p-02-reviewed");
    }
}
while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
// p-03, p-02-reviewed, p-01
```

Cần import `List`, `ArrayList` và `ListIterator`. Với `List.of` bất biến, `set`/`add`/`remove` không được hỗ trợ.

`set` chỉ hợp lệ sau một lần `next` hoặc `previous` phù hợp, chưa bị vô hiệu hóa bởi `add` hay `remove`. Không thể gọi `remove` hai lần cho cùng phần tử. Khi chỉ muốn map tất cả phần tử sang bản mới, dùng `stream().map(...).toList()` hoặc tạo List mới thay vì sửa collection trong khi duyệt.

**Không dùng ListIterator chỉ vì kỳ vọng nó luôn nhanh hơn enhanced for**; lợi ích của nó nằm ở quyền di chuyển hai chiều và chỉnh một List mutable có kiểm soát.

## 15. Duyệt Map: keySet, values, entrySet và tính đúng của khóa

`Map<K,V>` không implement `Iterable`. Ba collection view có thể dùng trong enhanced for:

```java
Map<String, Integer> counts = new HashMap<>();
counts.put("c-01", 2);
counts.put("c-02", 1);

for (String key : counts.keySet()) {
    System.out.println(key);
}
for (Integer count : counts.values()) {
    System.out.println(count);
}
for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    System.out.println(entry.getKey() + ":" + entry.getValue());
}
```

Với `HashMap` mutable, `keySet()`, `values()` và `entrySet()` là view liên kết với Map nền. Xóa entry bằng iterator của view có thể xóa entry tương ứng khỏi Map khi được hỗ trợ. `Map.Entry.setValue` cũng có thể cập nhật value tùy implementation, **không** được mặc định làm với `Map.of` bất biến.

Khi cần cả key và value, ưu tiên `entrySet()`. Đừng tách key và value sang hai danh sách rồi sort độc lập và ghép theo vị trí: thứ tự hai danh sách có thể không còn tương ứng.

### Không đoán thứ tự của HashMap

`HashMap` không cam kết iteration order. Nếu báo cáo phải có key order xác định, viết:

```java
for (Map.Entry<String, Integer> entry
        : new TreeMap<>(counts).entrySet()) {
    System.out.println(entry.getKey() + "," + entry.getValue());
}
```

`LinkedHashMap` có thể giữ insertion order hoặc access order theo cách cấu hình; `TreeMap` sắp theo comparator/natural order. Ngay cả khi đã sort key, đó chưa phải quy tắc “event đầu tiên” hay “revision cuối” theo nghiệp vụ.

## 16. Structural modification và ConcurrentModificationException

**Structural modification** thường là thêm/xóa entry hoặc thay đổi cấu trúc collection, khác với sửa trạng thái nội bộ của object.

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "p-02", "p-03"));
Iterator<String> iterator = ids.iterator();

iterator.next();
ids.add("p-04"); // Sửa List bên ngoài Iterator.
iterator.next();  // Có thể ném ConcurrentModificationException.
```

Nhiều iterator của `ArrayList`/`HashMap` hoạt động kiểu **fail-fast best-effort**: chúng *có thể* phát hiện structural modification không hợp lệ và ném `ConcurrentModificationException`. Đây **không phải** cơ chế đồng bộ hoặc bảo đảm phát hiện mọi race.

Không được bắt rồi bỏ qua lỗi này để tiếp tục công bố số liệu như đã duyệt đủ. Một iterator dừng giữa chừng có thể bỏ mất payment trong báo cáo.

| Cấu trúc/tình huống | Cần nhớ |
|---|---|
| `Iterator.remove` của `ArrayList` mutable | Hỗ trợ xóa phần tử vừa đọc theo contract |
| `list.remove` khi đang enhanced for | Có nguy cơ CME; không dùng như thao tác xóa hợp lệ |
| `List.of`, `Map.of` | Không hỗ trợ thao tác sửa cấu trúc |
| `Arrays.asList(array)` | Kích thước cố định; `set` thường hỗ trợ, `add/remove` không |
| `Collections.unmodifiableList(mutable)` | Không cho sửa qua wrapper; backing mutable có thể vẫn thay đổi từ tham chiếu khác |
| `List.copyOf(mutable)` | Tạo List không sửa được, nhưng không deep-copy phần tử |
| `CopyOnWriteArrayList` | Iterator quan sát snapshot tại lúc tạo, không hỗ trợ `Iterator.remove`; nhiều write gây chi phí copy |
| `ConcurrentHashMap` | Iterator weakly consistent; không phải snapshot nguyên tử hoặc sorted order |
| `Collections.synchronizedList` | Cần cùng khóa ngoài khi duyệt; wrapper không làm nguyên cả vòng lặp trở thành atomic |

### Ví dụ đồng bộ khi duyệt synchronizedList

```java
List<String> synchronizedIds =
    Collections.synchronizedList(new ArrayList<>());

// Mọi đường truy cập khác phải tuân thủ cùng giao thức khóa.
synchronized (synchronizedIds) {
    for (String id : synchronizedIds) {
        System.out.println(id);
    }
}
```

Cần import `Collections`, `List`, `ArrayList`. Nếu nơi khác giữ tham chiếu backing list và sửa mà không dùng cùng khóa, ví dụ không đủ an toàn. Không giữ khóa dài qua HTTP I/O nếu có thể tránh; thay bằng snapshot bất biến, queue hoặc một cấu trúc concurrent phù hợp.

## 17. Iterable.forEach, Iterator.forEachRemaining và Stream.forEach

```java
List<String> ids = List.of("p-01", "p-02", "p-03");

ids.forEach(System.out::println);

Iterator<String> it = ids.iterator();
it.next(); // Đã lấy p-01.
it.forEachRemaining(System.out::println); // p-02, p-03.

ids.stream().forEach(System.out::println);
```

Khác biệt:

- `Iterable.forEach` theo mặc định dùng iterator của Iterable; implementation có thể override.
- `Iterator.forEachRemaining` tiêu thụ **phần còn lại của đúng iterator đang dùng**; nó không khởi động lại lượt duyệt.
- `Stream.forEach` là **terminal operation** của Stream. Không reuse Stream sau terminal operation.
- Với `parallelStream()`, `forEach` không bảo đảm encounter order. Nếu Stream có encounter order và cần giữ nó, `forEachOrdered` có thể phù hợp hơn nhưng ảnh hưởng khả năng song song.
- Không đưa side effect như tăng một shared `long`, sửa `HashMap` không đồng bộ hay append file vào `parallelStream().forEach` rồi giả định kết quả an toàn.

`Stream` dùng các intermediate operation lười như `filter`/`map` và terminal operation như `collect`, `count`. `Iterator` lại cung cấp cơ chế lấy từng phần tử qua `next`. `Collection` có thể tạo được cả iterator lẫn stream, nhưng hai abstraction không đồng nhất.

```java
Stream<String> stream = ids.stream().filter(x -> !x.isBlank());
long count = stream.count();
// stream.forEach(...); // Sai: Stream đã tiêu thụ.
```

Cần import `java.util.stream.Stream`. Khi muốn tính lại từ List ổn định, tạo `ids.stream()` mới.

## 18. Iterable single-use và vòng đời của tài nguyên

Một List trong RAM thường có thể tạo iterator mới. Nhưng một Iterable được viết để bọc file reader, database cursor, HTTP pagination, broker consumer hoặc queue tiêu thụ **có thể chỉ hỗ trợ một lượt duyệt**.

Nếu nguồn chỉ dùng một lần, API phải mô tả điều đó và quyết định rõ lời gọi `iterator()` thứ hai làm gì (ví dụ từ chối với `IllegalStateException`), thay vì âm thầm trả lại iterator đã hết và khiến báo cáo đếm thành 0.

### Iterator không tự đóng tài nguyên

`java.util.Iterator` **không kế thừa `AutoCloseable`**. Enhanced for không tự biết đóng HTTP connection/file cursor của một implementation tùy biến. Cần quyền sở hữu tài nguyên rõ ràng:

```java
// Pseudocode: cursor do repository.openCursor() trả
// được thiết kế implement AutoCloseable + hasNext/next.
try (var cursor = repository.openCursor(snapshotId)) {
    while (cursor.hasNext()) {
        Payment payment = cursor.next();
        process(payment);
    }
}
```

Trong code thực, `repository`, `snapshotId` và `process` phải được khai báo. Một cursor ở xa có thể tốn I/O ngay trong `hasNext()`; cần timeout, cancellation, bounded buffer, quyền truy cập và xử lý lỗi.

### Tái hiện được sau retry không?

Nếu iterator đọc trang API, page token không gắn snapshot hoặc kết quả API thay đổi giữa hai lượt, gọi `iterator()` lần nữa có thể trả tập bản ghi khác. Muốn chạy lại để đối soát, giữ `sourceSnapshotId`, cursor/page version hoặc key-based pagination với hợp đồng ổn định; không đồng nhất “có iterator mới” với “cùng tập dữ liệu cũ”.

## 19. Batch theo chunk: iterator chỉ giải quyết việc duyệt trong một phạm vi

```text
Immutable source snapshot
      ↓
Reader chia bounded chunk theo rows và bytes
      ↓
Iterable<Payment> của từng chunk
      ↓
for-each/Iterator: validate → filter → SUM/COUNT
      ↓
Partial result + source range + checksum
      ↓
Merge đủ chunk → đối soát → publish report version
```

Iterator có thể duyệt đúng một chunk nhưng **không** tự bảo đảm các chunk:

1. Bao phủ input không có gap hoặc overlap.
2. Cùng source snapshot, schema/rule/reference version.
3. Không được merge hai lần do task retry/speculative attempt.
4. Không bị publish khi còn một chunk chưa xong.
5. Có checksum/record count đủ để đối soát.

### Chỉ số trong List không phải byte offset của nguồn

Sau khi filter, `index=3` của một `List` mới không đủ để chỉ ra record gốc. Nếu cần ghi lỗi chính xác, hãy mang provenance:

```text
sourceId, sourceVersion, sourceRecordOrdinal
chunkId, byteOffset/physicalLine (nếu parser hỗ trợ)
paymentId, ruleVersion, stageId
```

CSV quoted multiline có logical record index khác physical line; ký tự UTF-8 có số byte khác với `String.length()` (đơn vị UTF-16). Không suy byte offset từ index trên List sau normalize/filter.

### Giới hạn bộ nhớ vẫn phụ thuộc phép toán

Iterator lọc lười có thể chỉ thêm bộ đệm O(1) phần tử, nhưng nếu nguồn đã là `List` trong RAM hoặc `groupBy` phải giữ `U` khóa, tổng bộ nhớ không trở thành O(1):

\[
\mathrm{memory}\approx\mathrm{chunkBuffer}
+\mathrm{groupState}(U)+\mathrm{pendingOutput}.
\]

Nếu khóa nhiều hoặc dữ liệu không vừa RAM, cân nhắc partial aggregate, spill, giới hạn chunk hoặc phân tán; chỉ đổi `for` sang Iterator không giải quyết thiết kế đó.
## 20. Streaming: vòng lặp có thể không kết thúc và không tự cấp checkpoint

Một stream sự kiện có thể **không có điểm kết thúc**. Nếu custom Iterable bọc broker consumer hoặc socket, `hasNext()` có thể chờ bản ghi mới và enhanced for có thể chạy liên tục:

```java
// Pseudocode: liveEvents là nguồn có thể chờ vô hạn.
for (Payment payment : liveEvents) {
    process(payment);
}
```

**Duyệt tới phần tử kế tiếp không đồng nghĩa hoàn tất xử lý ở sink.** Cần chốt:

- Vòng lặp bị hủy/shutdown bằng cách nào; ai đóng consumer/cursor?
- Khi downstream chậm hơn upstream, có bounded queue/backpressure không?
- Error sau `next()` có giữ được khả năng replay record không?
- Khi nào ACK/checkpoint: sau xử lý trong RAM hay sau sink commit an toàn?
- Sự kiện thuộc cửa sổ nào theo `eventTime`, và làm gì nếu đến muộn?
- Có phải giữ thứ tự trên từng payment/key cho `UPSERT/DELETE` không?

### Thứ tự đọc không phải thứ tự event time

```text
Offset nguồn 10 → eventTime=10:04
Offset nguồn 11 → eventTime=10:01
Offset nguồn 12 → eventTime=10:07
```

Iterator có thể giữ thứ tự **do nguồn trả**, nhưng không tự sort theo event time. Với tumbling window 5 phút `[10:00,10:05)`, hai sự kiện đầu thuộc cùng window dù offset 11 được nhận sau offset 10. Không dùng `Instant.now()` làm thời gian nghiệp vụ chỉ vì callback đến muộn.

### Hãy phân biệt ba loại tiến độ

1. **Java iterator position:** trạng thái trong RAM của `next()`.
2. **Source offset/checkpoint:** tiến độ nguồn có thể dùng để phục hồi/replay.
3. **Sink effective commit:** bản ghi đã tạo một đóng góp có hiệu lực theo giao thức.

Nếu worker bị crash sau sink commit trước ACK, offset có thể được phát lại. Nếu chỉ tăng `SUM += amount` mà không có idempotency, báo cáo cộng trùng. Nếu ACK sớm trước khi output bền vững, có thể mất dữ liệu. Giao diện `Iterator` không cung cấp lời giải cho các vấn đề đó.

## 21. Đồng thời và phân tán: không chia sẻ iterator thường giữa nhiều worker

Iterator của `ArrayList` không có hợp đồng thread-safe khi hai thread cùng gọi `hasNext/next` hay một thread sửa collection trong khi thread kia đang duyệt. Một chương trình “cho hai task cùng lấy một iterator” không tự biến thành một scheduler đúng:

```java
// Pseudocode KHÔNG NÊN dùng để chia tải:
Iterator<Payment> shared = source.iterator();
executor.submit(() -> consume(shared));
executor.submit(() -> consume(shared));
```

Trong đoạn trên `source`, `executor` và `consume` là biến/hàm giả định. Kể cả khi khóa bao quanh `next()`, còn phải quản lý kết quả đang xử lý, lỗi, checkpoint, ordering và quyền sở hữu công việc.

### Chọn theo phạm vi

| Mục tiêu | Cách tổ chức |
|---|---|
| List nhỏ, xử lý tuần tự | Enhanced for hoặc Iterator |
| Batch nhiều chunk độc lập | Một iterator/nguồn chunk cho mỗi worker; không chia sẻ cùng cursor |
| Producer/consumer trong JVM | `BlockingQueue` có dung lượng; signal kết thúc và lỗi rõ |
| CPU-bound nhiều lõi | Partition dữ liệu, local `SUM/COUNT`, merge partial |
| I/O-bound tra cứu dịch vụ | Giới hạn in-flight, rate và timeout, không tạo queue vô hạn |
| Stateful stream theo key | Một owner phù hợp, version/ordering, checkpoint |
| Cụm nhiều node | Task ID/attempt ID, source/shuffle partition và một kết quả hiệu lực được commit |

### Parallel Stream không thay thế sink protocol

```java
long paid = source.parallelStream()
    .filter(p -> p.status() == Status.PAID)
    .count();
```

Java có thể phân chia công việc theo `Spliterator` và thực thi song song, nhưng `parallelStream()` không bảo đảm quota API, output order, idempotent sink, retry hay checkpoint. Không sửa `HashMap` dùng chung bên trong `parallelStream().forEach` nếu chưa có giao thức đồng bộ hoặc collector phù hợp.

**Phân phối công việc lệch** cũng cần được tính: nếu một key nóng chiếm phần lớn payment, tăng số worker không tự phân tán state theo cùng key. Đây là vấn đề partitioning/aggregation độc lập với cú pháp iterator.

## 22. Kiểm chứng kết quả: đúng traversal chưa đủ đúng nghiệp vụ

Đối với một pipeline `validate → filter → groupBy → SUM/COUNT`, cần kiểm tra nhiều tầng:

1. **Coverage:** mỗi record của snapshot được xét; xác định duplicate logic và record bị reject.
2. **Validation:** nguồn `PENDING` vẫn được validate nếu hợp đồng yêu cầu, không lọc trước khi kiểm tra schema.
3. **Filter:** chỉ payment `PAID` đóng góp; không biến dữ liệu lỗi thành amount 0.
4. **Grouping:** `customerId` được normalize và dùng cùng khóa ở mọi cách duyệt.
5. **Numeric:** `BigDecimal` với scale/currency nhất quán; count có kiểm soát overflow.
6. **Order:** `first/last`, latest revision, top K và output snapshot phải có quy tắc encounter/source order rõ.
7. **Mutation:** không sửa cấu trúc collection ngoài Iterator đang duyệt; tránh shared mutable input.
8. **Retry:** mỗi event/chunk có hiệu lực đúng một lần sau crash.
9. **Resources:** bounded memory, đóng cursor và điều tiết downstream.
10. **Publication:** nguồn/nhóm/checkpoint/manifest và phiên bản rule đủ để tái hiện.

### Bất biến của ví dụ Java 17

```text
recordsRead       = 8
recordsValidated  = 8
recordsPaid       = 6
recordsPending    = 2

groupCount(c-01)  = 2
groupCount(c-02)  = 2
groupCount(c-03)  = 2

SUM(c-01)         = 115.00 USD
SUM(c-02)         =  25.00 USD
SUM(c-03)         =  10.00 USD
overall SUM       = 150.00 USD
```

Phải so tập `customerId`, `SUM/COUNT` theo từng khóa và các ID đã tính. Một record có thể bị bỏ còn record khác bị cộng trùng với cùng amount, làm tổng chung **vẫn khớp nhưng kết quả sai**.

## 23. Ma trận kiểm thử Iterator và Iterable

| Ca | Tình huống | Kỳ vọng |
|---|---|---|
| Nguồn rỗng | `List.of()` | `hasNext=false`, `next` ném `NoSuchElementException` |
| Một payment PAID | Một phần tử | `next` trả một lần, sau đó hết |
| Toàn PENDING | Nhiều record không thuộc filter | `PaidIterable` trả rỗng, vẫn validate tất cả |
| Payment hợp lệ ở cuối | `PENDING,PENDING,PAID` | Iterator tìm đến phần tử cuối |
| Payment bị lọc ở cuối | `PAID,PENDING` | Không trả phần tử rác |
| Gọi nhiều `hasNext` | Ba lần trước `next` | Không bỏ phần tử đã buffer |
| `next` sau khi hết | Không còn phần tử | `NoSuchElementException` |
| Hai lượt qua Iterable | Cùng List snapshot | Kết quả giống nhau, iterator độc lập |
| Hai iterator xen kẽ | `itA,itB` từ PaidIterable | Mỗi con trỏ giữ vị trí riêng |
| `remove` trước `next` | ArrayList iterator mutable | `IllegalStateException` |
| `remove` hai lần | Không có `next` ở giữa | `IllegalStateException` |
| `remove` trên `List.of`/PaidIterable | Không hỗ trợ | `UnsupportedOperationException` |
| `Iterator.remove` trên bản sao | Hai PENDING liên tiếp | Xóa đủ, giữ nguyên List gốc |
| Xóa trực tiếp trong for-each | `ArrayList` mutable | Không coi là hợp lệ, có thể CME |
| Duyệt LinkedList bằng chỉ số | List lớn | Phát hiện nguy cơ `O(N²)` |
| HashMap output order | Không sort | Không cam kết thứ tự |
| Sorted output | `TreeMap` | Có thứ tự theo comparator |
| Payment null | List cho phép null | Validation fail theo contract |
| Amount sai scale | `10.0` thay `10.00` | `INVALID_PAYMENT` theo demo |
| Trùng paymentId | Hai message cùng event | Cần dedup nghiệp vụ, iterator không tự xử lý |
| Source bị mutate đồng thời | Writer và reader ArrayList | Không dựa vào fail-fast để bảo đảm tính đúng |
| CopyOnWriteArrayList thay đổi | Iterator tạo trước write | Quan sát snapshot theo contract |
| Đọc file/API rồi lỗi | Cursor dở dang | Đóng tài nguyên và có đường replay |
| Chunk retry hai lần | Hai attempt cùng chunk | Chỉ một partial/chunk được commit |
| Event time đến lệch thứ tự | Offset không cùng eventTime | Bucket theo eventTime và late policy |

### Từ unit test đến integration test

**Unit test Iterator:** kiểm `hasNext/next`, end-of-stream, remove, re-iterability và hai iterator xen kẽ.

**Property test:** sinh List thanh toán khác nhau, đối chiếu `indexedFor`, `enhancedFor`, `iteratorWhile`, `PaidIterable` và Stream oracle; với `SUM/COUNT` đúng quy tắc, đổi thứ tự input không thay kết quả theo key.

**Integration test:** nguồn/chunk có replay, sink idempotent, fault injection crash sau sink commit trước ACK, kiểm `SUM/COUNT`, manifest và checkpoint. Iterator đúng chưa đủ để chứng minh công bố kết quả đúng.

## 24. Quy trình chọn cách duyệt cho một công đoạn

1. **Nhận diện nguồn:** ArrayList, LinkedList, Set, Map view, mảng, cursor hoặc stream vô hạn.
2. **Chốt quyền sở hữu:** List có được sửa không; có worker khác đang đọc/ghi không?
3. **Có cần vị trí không?** Nếu cần source ordinal, giữ metadata gốc; chỉ dùng index của List khi nó đúng đơn vị vị trí cần thiết.
4. **Chọn theo độ phức tạp:** tránh indexed get trên LinkedList lớn; tránh copy vô hạn dữ liệu.
5. **Không sửa khi không cần:** enhanced for cho chỉ đọc, Iterator.remove/removeIf cho xóa hợp lệ, tạo List mới khi muốn giữ input.
6. **Custom Iterable:** mỗi iterator có con trỏ riêng, `hasNext` không nuốt phần tử, `next` phải ném đúng lỗi ở cuối.
7. **Nguồn I/O:** có timeout, close/cancel, source locator, bounded queue và retry budget.
8. **Bài toán nhiều worker:** chia chunk/key partition độc lập, không chia sẻ iterator thường một cách tùy tiện.
9. **Ngữ nghĩa dữ liệu:** validation/filter/order/grouping/precision được giữ như hợp đồng.
10. **Bảo đảm tiến độ:** ACK/checkpoint sau durable handoff hoặc effect theo giao thức, không chỉ sau `next()`.
11. **Kiểm tra biên:** tập rỗng, một phần tử, PENDING đầu/cuối, null, lỗi schema, iterator dùng lại, concurrent mutation.
12. **Đối soát:** so tập ID, nhóm, `SUM/COUNT` và số record qua từng stage trên cùng snapshot.

## 25. Bài tập vận dụng

**Bài 1 — Chọn abstraction.** Có `ArrayList` một triệu payment, `LinkedList` một triệu ID, `HashSet` mã khách và `HashMap<String,Stats>`. Chọn indexed for, enhanced for, Iterator hoặc `entrySet` cho từng cấu trúc. Giải thích tại sao index loop có thể O(N²) với LinkedList.

**Bài 2 — Sai lầm gọi `next` hai lần.** Với `["a","b","c","d"]`, cố tình viết một `while(it.hasNext())` gọi `it.next()` trong cả điều kiện `if` và nhánh xử lý. Chỉ ra phần tử nào bị mất rồi sửa bằng biến local.

**Bài 3 — Xóa phần tử.** Dùng `ArrayList` `["x","drop","drop","y"]`, xóa hai phần tử `drop` bằng `Iterator.remove`. So với indexed for xóa trực tiếp để quan sát lỗi dịch vị trí; thử `remove` trước `next` và hai lần liên tiếp.

**Bài 4 — Iterable lọc lười.** Cài `Iterable<Integer>` chỉ trả số chẵn từ `List.of(1,2,3,4,5,6)`, có buffer. Gọi `hasNext` ba lần trước mỗi `next`; test hai iterator xen kẽ và exception khi kết thúc.

**Bài 5 — Mở rộng Java 17.** Chạy `CollectionTraversalExample`, thêm hai payment c-02 PAID `4.00` và `6.00`, cập nhật oracle và tổng kỳ vọng. Đổi thứ tự List mà giữ kết quả theo khách, trừ khi hợp đồng kinh doanh yêu cầu ordering.

**Bài 6 — ListIterator.** Dùng `ArrayList` các trạng thái `NEW,REVIEW,PAID`; thay `REVIEW` bằng `CHECKED` qua `ListIterator.set` và duyệt ngược. Giải thích lỗi khi gọi `set` trên `List.of`.

**Bài 7 — Map view.** Tạo doanh thu theo khách bằng `Map.merge` rồi duyệt `entrySet` và `TreeMap` để xuất CSV ổn định. Nêu rủi ro nếu sort riêng keys và values trước khi ghép.

**Bài 8 — Race khi duyệt.** Hai thread đọc/sửa cùng ArrayList. Vì sao `ConcurrentModificationException` không phải lock? Đề xuất snapshot bất biến, `CopyOnWriteArrayList` hoặc queue với trade-off cụ thể.

**Bài 9 — CSV và provenance.** File UTF-8 có quoted multiline; dữ liệu sau filter được đưa vào List. Tại sao index trong List không đủ nhận diện dòng nguồn? Thiết kế `RecordEnvelope` chứa source version và logical/physical position phù hợp.

**Bài 10 — Iterable single-use.** Adapter API phân trang chỉ cho phép cursor một lượt. Thiết kế trạng thái `iterator()` lần hai, timeout, close, snapshot và retry; vì sao hai lời gọi `enhancedFor(liveIterable)` có thể khác nhau?

**Bài 11 — Streaming checkpoint.** Partition có offset 100, 101, 102; 100 và 102 đã sink commit nhưng 101 còn pending. `nextOffset` an toàn bằng bao nhiêu? Sau 101 commit là bao nhiêu? Nêu vai trò idempotent sink khi 102 bị replay.

**Bài 12 — Chia chunk và đối soát.** Batch 10.000 record có 100 lỗi validation, 200 duplicate sau validation và 900 PENDING trong tập unique. Tính số PAID, viết `sum(groupCount)` dự kiến. Nếu chunk được retry hai lần, vì sao iterator đúng không ngăn total bị cộng trùng?

**Bài 13 — Stream so với Iterator.** Viết `SUM/COUNT` bằng explicit Iterator + `Map.merge` và bằng `Stream.collect`. Thử gọi `parallelStream().forEach` ghi vào shared HashMap không đồng bộ rồi giải thích nguy cơ race.

**Bài 14 — Kiểm thử hợp đồng.** Lập bộ test gồm `hasNext` nhiều lần, `next` ở cuối, `remove` không được hỗ trợ, nguồn thay đổi khi duyệt và exception lúc đọc trang tiếp. Phân biệt lỗi vi phạm Iterator contract với lỗi nguồn hay logic pipeline.

### Ghi nhớ

**`for`, enhanced `for`, `Iterator` và `Iterable` khác nhau ở cách truy cập, trạng thái con trỏ và quyền thao tác dữ liệu.** Indexed for phù hợp List truy cập ngẫu nhiên khi cần chỉ số; enhanced for đơn giản cho lượt đọc; Iterator cho phép điều khiển `hasNext/next` và xóa bằng `remove` khi hỗ trợ; Iterable mô tả cách tạo iterator chứ không tự bảo đảm nguồn được duyệt lại. Trong `DATA_PROCESSING`, phải giữ danh tính bản ghi, không sửa collection sai cách, chọn thứ tự phù hợp, quản lý I/O/backpressure/checkpoint ở tầng cần thiết và đối soát `SUM/COUNT` theo khóa. **Duyệt đúng là điều kiện cần, không thay thế tính đúng của toàn pipeline và bước công bố kết quả.**
