# Chọn toList, toSet hoặc toCollection

> **Chương:** Collector  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn `Collectors.toList()`, `Collectors.toSet()` hoặc `Collectors.toCollection(supplier)` theo yêu cầu **giữ bản trùng, thứ tự, cấu trúc dữ liệu, tính sửa được và thao tác tiếp theo**.
2. Phân biệt `stream.collect(Collectors.toList())` và `stream.toList()` trong Java 17, cũng như `toUnmodifiableList()`, `toUnmodifiableSet()` và `toCollection(ArrayList::new)`.
3. Giải thích `Set` xác định phần tử trùng bằng `equals/hashCode` (hoặc comparator đối với `TreeSet`), không mặc nhiên dựa vào business key như `eventId`, `paymentId` hay `(paymentId,revision)`.
4. Dùng `LinkedHashSet` để giữ thứ tự chèn, `TreeSet` để sắp theo comparator, `ArrayList` để có danh sách mutable, và nhận diện các hạn chế của `HashSet`/`ArrayDeque`.
5. Viết Java 17 đối chiếu việc thu thập 10 delivery chứa các bản phát lại: 9 PAID delivery, 6 PAID event duy nhất; kiểm chứng `SUM/COUNT` theo khách hàng bằng oracle vòng lặp độc lập.
6. Hiểu các rủi ro của `null`, `BigDecimal.equals`, duplicate ID nhưng payload khác, thứ tự trong parallel Stream và collector supplier trả đối tượng shared.
7. Phân biệt **thu thập kết quả trong bộ nhớ** với dedup bền vững, checkpoint, retry, phát lại, tính đúng của aggregate và công bố báo cáo.
8. Thiết kế kiểm thử, phép đối soát và tiêu chí chọn collector cho batch, streaming và xử lý phân tán.

## 2. Bài toán dẫn nhập: cùng một Stream nhưng ba kết quả khác nhau

Pipeline `DATA_PROCESSING` đọc các sự kiện thanh toán theo thứ tự nguồn:

```text
e-01 PAID 100.00
e-02 PAID  20.00
e-01 PAID 100.00   ← redelivery của e-01
e-03 PAID  40.00
e-04 PAID   5.00
e-03 PAID  40.00   ← redelivery của e-03
e-05 PAID  12.50
e-06 PAID   7.50
e-07 PENDING 999.00
e-05 PAID  12.50   ← redelivery của e-05
```

Nếu chỉ lọc `PAID`:

```java
Stream<Payment> paid = deliveries.stream()
    .filter(p -> p.status() == Status.PAID);
```

và thu thập thành List, ta nhận **9 phần tử**: giữ cả ba bản phát lại. Nếu thu thập thành Set theo `equals/hashCode` của Java `record Payment`, có thể nhận **6 phần tử** trong dữ liệu mẫu vì các redelivery ở đây là các đối tượng có toàn bộ trường tương đương. Nếu dùng `toCollection(LinkedHashSet::new)`, vẫn là **6 phần tử**, nhưng thứ tự gặp đầu tiên được giữ trong một `LinkedHashSet`.

**Không được suy rằng Set luôn khử trùng lặp đúng nghiệp vụ**: trường hợp hai bản ghi cùng `eventId` nhưng amount khác sẽ được xử lý khác đi tùy kiểu phần tử và comparator. Collector quyết định cấu trúc kết quả; quy tắc dedup nghiệp vụ phải được định nghĩa riêng.

```mermaid
flowchart TD
    S["Stream<Payment> đã lọc PAID"] --> T{"Chọn Collector"}
    T --> L["Collectors.toList(): giữ 9 deliveries"]
    T --> E["Collectors.toSet(): 6 values khác nhau theo equals/hashCode"]
    T --> C["Collectors.toCollection(LinkedHashSet::new): 6 values, giữ thứ tự chèn"]
    L --> A["Nếu SUM trực tiếp: có nguy cơ cộng trùng"]
    E --> B["Nếu equals đúng hợp đồng: tránh các bản sao giống hệt"]
    C --> D["Thứ tự ổn định từ encounter order, nhưng vẫn cần business identity"]
```

## 3. Bảng quyết định ban đầu

| Mục tiêu | Lựa chọn thường phù hợp | Điều không được suy diễn |
|---|---|---|
| Giữ mọi phần tử, kể cả trùng | `Collectors.toList()` | Không có cam kết List trả về là `ArrayList` hoặc mutable |
| Giữ phần tử duy nhất theo equality của kiểu | `Collectors.toSet()` | Không cam kết thứ tự, loại Set, mutability hay đúng business key |
| Cần List mutable cụ thể | `Collectors.toCollection(ArrayList::new)` | Không tự giúp dedup hoặc bảo đảm thread-safe |
| Cần thứ tự gặp đầu tiên và uniqueness theo `equals` | `Collectors.toCollection(LinkedHashSet::new)` | Chỉ có ý nghĩa encounter order khi nguồn có thứ tự |
| Cần sắp theo một comparator | `Collectors.toCollection(() -> new TreeSet<>(comparator))` | Comparator định nghĩa cả thứ tự **và** phần tử bị xem là trùng |
| Cần queue/deque để xử lý tiếp | `Collectors.toCollection(ArrayDeque::new)` | `ArrayDeque` không nhận `null` và không tự là bounded queue |
| Cần List không sửa được trong Java 17 | `stream.toList()` hoặc `Collectors.toUnmodifiableList()` | Hai API có chính sách `null`/triển khai khác nhau; không coi chúng là `Collectors.toList()` |
| Cần dedup theo `eventId` rồi tổng hợp | Collector vào `Map<eventId,Payment>` với conflict policy, hoặc ledger | Chỉ chọn Set không đủ khi record cùng ID khác payload |

## 4. Collectors.toList(): giữ phần tử, không cam kết loại/mutability

`Collectors.toList()` thu thập các phần tử từ Stream vào một List mới theo **encounter order** khi nguồn có thứ tự:

```java
List<String> ids = Stream.of("p-01", "p-02", "p-01")
    .collect(Collectors.toList());
// Ba phần tử, có cả "p-01" lặp lại.
```

### Đặc tính quan trọng

- **Giữ duplicate**: nếu Stream có N phần tử sau filter, List chứa N phần tử.
- **Giữ encounter order** cho Stream có order; không có contract thứ tự nghiệp vụ nếu nguồn tự nó unordered.
- **Không cam kết** loại implementation, tính sửa được, serializable hoặc thread-safe của List trả về.
- Với pipeline chỉ đọc kết quả, `List` có thể là abstraction phù hợp. Nếu code sau cần `add/remove/set`, **đừng dựa vào việc hiện tại JDK trả một ArrayList có thể sửa**.

Ví dụ phụ thuộc vào mutability không được bảo đảm:

```java
List<String> ids = stream.collect(Collectors.toList());
ids.add("p-03"); // Không có bảo đảm API rằng thao tác này sẽ được phép.
```

*Đoạn này là minh họa sự phụ thuộc nguy hiểm; `stream` cần được khai báo.*

Nếu chắc chắn cần `ArrayList` mutable, hãy chọn:

```java
ArrayList<String> ids = Stream.of("p-01", "p-02")
    .collect(Collectors.toCollection(ArrayList::new));
ids.add("p-03"); // Hợp lệ với ArrayList do chính supplier tạo ra.
```

### toList không loại bản phát lại

Nếu `Payment e-01` được broker giao hai lần, `toList()` sẽ giữ cả hai. Một bước `SUM(amountUsd)` trên List trả về có thể làm tăng doanh thu hai lần. **Đây không phải lỗi của Collector**: nó đúng với hợp đồng “giữ tất cả phần tử”; lỗi là không xác định đơn vị nghiệp vụ trước aggregation.

## 5. Stream.toList() và Collectors.toUnmodifiableList(): không nhầm tên

Từ Java 16, `Stream<T>` có terminal operation `toList()`:

```java
List<String> fixed = Stream.of("p-01", "p-02")
    .toList();
// fixed.add("p-03"); // Ném UnsupportedOperationException.
```

`Stream.toList()` trả List **không sửa được**. Nó giữ encounter order khi Stream có thứ tự. Không có cam kết về class cụ thể hay identity của List. Không được coi nó là `new ArrayList`.

`Collectors.toUnmodifiableList()` (Java 10+) cũng trả List không sửa được:

```java
List<String> fixed = Stream.of("p-01", "p-02")
    .collect(Collectors.toUnmodifiableList());
```

### Khác biệt khi gặp null

`Collectors.toUnmodifiableList()` từ chối phần tử `null` theo contract và có thể ném `NullPointerException` khi thu thập. `Stream.toList()` có thể chứa `null` trong kết quả không sửa được trên Java 17. `Collectors.toList()` **không có bảo đảm API chung về null policy**.

Ví dụ Java 17:

```java
List<String> values = Stream.<String>of("a", null, "b").toList();
// List không sửa được, vẫn có thể chứa phần tử null.

// Ví dụ này phải ném NullPointerException:
// Stream.<String>of("a", null, "b")
//     .collect(Collectors.toUnmodifiableList());
```

Trong pipeline thực, không nên dùng việc collector có thể chứa null làm cơ chế bỏ qua validation. Chốt `null` là dữ liệu lỗi, giá trị thiếu hợp lệ hay record cần quarantine **trước khi chọn collector**.

### Bốn kiểu kết quả không đồng nghĩa

| Biểu thức | Mutability được hứa | Bản trùng | Thứ tự (với nguồn ordered) |
|---|---|---|---|
| `collect(Collectors.toList())` | **Không được cam kết** | Giữ | Encounter order |
| `stream.toList()` | Không sửa được | Giữ | Encounter order |
| `collect(Collectors.toUnmodifiableList())` | Không sửa được, từ chối null | Giữ | Encounter order |
| `collect(Collectors.toCollection(ArrayList::new))` | Mutable theo `ArrayList` | Giữ | Encounter order |

Nếu cần một **snapshot không thể thay đổi cấu trúc**, chọn API bất biến phù hợp với null policy. Nếu cần working collection để lọc/xóa, chọn supplier cụ thể hoặc tạo bản sao `new ArrayList<>(...)`.

## 6. Collectors.toSet(): uniqueness theo equality, không giữ order

`Collectors.toSet()` thu thập các phần tử duy nhất vào Set:

```java
Set<String> ids = Stream.of("e-01", "e-02", "e-01")
    .collect(Collectors.toSet());
// Có hai phần tử "e-01" và "e-02".
```

Với `Set` dựa trên equality, tính trùng dùng `equals/hashCode`. Nhưng contract của `Collectors.toSet()` **không bảo đảm** class Set, mutability, serializability, thread safety hay iteration order; nó là **unordered collector**.

### Vì sao không dùng Set làm danh sách có thứ tự?

```java
Set<String> ids = Stream.of("c-02", "c-01", "c-03")
    .collect(Collectors.toSet());
for (String id : ids) {
    System.out.println(id);
}
```

Không viết unit test mong chính xác thứ tự `c-02,c-01,c-03`. Việc một lần chạy ra thứ tự giống đầu vào chỉ là chi tiết tình cờ, không phải hợp đồng.

Nếu cần **duy nhất + thứ tự gặp đầu tiên**, chọn `LinkedHashSet` qua `toCollection`. Nếu cần **duy nhất + thứ tự so sánh**, chọn `TreeSet` và comparator đúng nghĩa.

### Tập hợp unique khác dedup nghiệp vụ

Java `record Payment` so `equals` dựa trên tất cả thành phần. Hai bản ghi có cùng `eventId` nhưng `amountUsd` khác nhau sẽ **không equals**, nên `toSet` có thể giữ **cả hai**; nếu dùng chúng như hai thanh toán khác nhau thì báo cáo sai.

Ngược lại, một `TreeSet` với comparator chỉ so `eventId` có thể bỏ một trong hai bản ghi xung đột mà **không báo lỗi**. Điều đúng thường là có một bước **kiểm tra xung đột cùng business ID** thay vì ngầm lấy một phiên bản.

## 7. toCollection: tự quyết định cấu trúc dữ liệu đích

`Collectors.toCollection(Supplier<C>)` dùng supplier để tạo collection mới, đưa các phần tử vào collection và trả chính loại collection đó:

```java
ArrayList<String> mutable = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(ArrayList::new));
// [b,a,b] và được phép add/remove.

LinkedHashSet<String> orderedUnique = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(LinkedHashSet::new));
// Duyệt theo thứ tự [b,a], phần tử trùng được giữ một lần.

TreeSet<String> sortedUnique = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(TreeSet::new));
// Duyệt theo thứ tự [a,b].

ArrayDeque<String> deque = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(ArrayDeque::new));
// Duyệt theo thứ tự chèn; vẫn có 3 phần tử.
```

### Ý nghĩa của Supplier

Collector phải có khả năng tạo **collection độc lập**, đặc biệt khi Stream chạy song song. Không được trả cùng một biến mutable shared trong supplier:

```java
List<String> shared = new ArrayList<>();

// KHÔNG ĐÚNG: supplier luôn trả cùng List, gây state shared.
// stream.parallel().collect(
//     Collectors.toCollection(() -> shared));
```

Đây không phải cách làm collector “dùng ít bộ nhớ”; nó vi phạm kỳ vọng về container mới và có thể gây race, nhân bản, mất dữ liệu hoặc sai khi combiner hoạt động.

### Chọn collection theo thao tác tiếp theo

| Đích | Khi nên chọn | Trường hợp cần chú ý |
|---|---|---|
| `ArrayList` | Mutable List, cần index/get/sort/sửa bản sao | Không thread-safe; trùng được giữ |
| `LinkedList` | API yêu cầu List/Deque với thao tác đầu-cuối | `get(i)` liên tiếp có thể O(N²); overhead node |
| `LinkedHashSet` | Unique theo equality, giữ insertion/encounter order | Tốn bộ nhớ hơn HashSet, không sort |
| `TreeSet` | Unique và sắp theo comparator | Comparator quyết định cả định danh “trùng”, có chi phí O(log U) mỗi chèn |
| `ArrayDeque` | Xử lý FIFO/LIFO trong RAM | Cho phép duplicate, từ chối null, không là queue bounded |
| `PriorityQueue` | Lấy phần tử ưu tiên | Iterator không sắp thứ tự ưu tiên; phải `poll()` để lấy theo comparator |

**Dừng ở yêu cầu nghiệp vụ trước khi chọn tốc độ.** Nhanh hơn một ít nhưng vô tình bỏ bản ghi hợp lệ hoặc xếp sai thứ tự sẽ làm hỏng kết quả.

## 8. Thứ tự, trùng lặp và tính ổn định của dữ liệu

Giả sử Stream có **encounter order**:

```text
[e-03, e-01, e-03, e-02]
```

| Collector | Nội dung logic | Thứ tự duyệt được cam kết |
|---|---|---|
| `toList()` | Bốn phần tử, kể cả e-03 lặp | Encounter order |
| `toSet()` | Ba ID khác nhau | Không |
| `toCollection(LinkedHashSet::new)` | Ba ID, bỏ e-03 thứ hai | e-03, e-01, e-02 |
| `toCollection(TreeSet::new)` | Ba ID | e-01, e-02, e-03 |
| `toCollection(ArrayDeque::new)` | Bốn phần tử | Theo trình tự thêm, kể cả duplicate |

Nếu source vốn là `HashSet` hoặc `HashMap.keySet()`, **không có encounter order theo nghiệp vụ để bảo toàn**. `LinkedHashSet` chỉ giữ thứ tự mà source cung cấp, không biến một nguồn unordered thành thứ tự deterministic.

Muốn đầu ra ổn định cho checksum hoặc đối soát, chọn comparator theo hợp đồng, ví dụ `(businessDay, customerId, paymentId)`, rồi sort. Không suy rằng Set bất kỳ sẽ lưu “first event” theo event time.

### Tính đúng của distinct phụ thuộc khóa

`distinct()` trên Stream cũng dùng `equals/hashCode` (và có trạng thái), nên:

```java
List<String> uniqueInEncounterOrder = Stream.of(
    "e-03", "e-01", "e-03", "e-02")
    .distinct()
    .toList();
// [e-03, e-01, e-02] với Stream ordered.
```

Tuy nhiên, `distinct()` không tự đồng nghĩa với dedup theo `eventId` của một `Payment` có nhiều trường. Phải chuẩn hóa danh tính business và xử lý payload conflicts riêng.

## 9. Java 17: dataset có phát lại và kết quả đếm kỳ vọng

Tập sự kiện chuẩn có **7 event logic** (6 PAID, 1 PENDING). Source delivery chứa thêm ba bản sao PAID:

| eventId | customerId | status | amountUsd | Delivery count | Hiệu lực hợp lệ |
|---|---|---|---:|---:|---:|
| e-01 | c-01 | PAID | 100.00 | 2 | 1 |
| e-02 | c-01 | PAID | 20.00 | 1 | 1 |
| e-03 | c-02 | PAID | 40.00 | 2 | 1 |
| e-04 | c-02 | PAID | 5.00 | 1 | 1 |
| e-05 | c-03 | PAID | 12.50 | 2 | 1 |
| e-06 | c-03 | PAID | 7.50 | 1 | 1 |
| e-07 | c-01 | PENDING | 999.00 | 1 | 0 |

Đếm theo tầng:

```text
source deliveries         = 10
PAID deliveries           = 9
PENDING deliveries        = 1
unique PAID events        = 6
replayed PAID deliveries  = 3
```

Nếu cộng trực tiếp chín PAID delivery, tổng sẽ bị cộng thêm `100.00+40.00+12.50=152.50`, tức:

\[
\mathrm{naivePaidAmount}=337.50,\quad
\mathrm{correctPaidAmount}=185.00.
\]

Kết quả chuẩn theo khách hàng sau dedup nghiệp vụ:

| customerId | SUM(amountUsd) | COUNT(PAID events) |
|---|---:|---:|
| c-01 | 120.00 | 2 |
| c-02 | 45.00 | 2 |
| c-03 | 20.00 | 2 |
| **Tổng** | **185.00** | **6** |

**Một Set duy nhất có thể tình cờ cho kết quả đúng** trong dataset này vì duplicate delivery giống hệt mọi trường record. Nhưng source thật có thể có correction, event version hoặc cùng ID xung đột, nên phải nêu rõ định danh và phạm vi bảo đảm.

## 10. Java 17 hoàn chỉnh: so ba collector và oracle nghiệp vụ

Chương trình sau không dùng dependency ngoài Java SE 17:

- `Payment` là record bất biến; `amountUsd` là `BigDecimal` với scale 2.
- `deliveries` có 10 lượt nhận, bao gồm 3 bản phát lại PAID giống hệt.
- `Collectors.toList()`, `Collectors.toSet()`, `toCollection(ArrayList::new)`, `toCollection(LinkedHashSet::new)`, `toCollection(TreeSet::new)`, `toCollection(ArrayDeque::new)` và `Stream.toList()` được so về kích thước và ngữ nghĩa.
- Dữ liệu chuẩn `uniquePaidReference` do người học nhìn thấy tường minh; `summarize` dùng vòng lặp và `Map.merge` để so độc lập với cách thu thập.
- Chương trình cố tình so **tổng sai** nếu lấy tất cả delivery, rồi xác nhận danh sách unique từ `LinkedHashSet`/`toSet` khớp kết quả chuẩn.
- Đây là **minh họa trong RAM**, không thay thế transaction/idempotent ledger của sink thực.

Lưu thành `CollectorChoiceExample.java`:

```java
import java.math.BigDecimal;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedSet;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class CollectorChoiceExample {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal amountUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                amountUsd.add(other.amountUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null || p.eventId().isBlank()
                || p.paymentId() == null || p.paymentId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static Payment p(
            String eventId,
            String customerId,
            Status status,
            String amount) {
        return new Payment(
            eventId, "payment-" + eventId, customerId,
            status, new BigDecimal(amount));
    }

    static Map<String, Stats> summarize(
            Iterable<Payment> records) {
        Map<String, Stats> totals = new HashMap<>();
        for (Payment payment : records) {
            validate(payment);
            if (payment.status() == Status.PAID) {
                totals.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1L),
                    Stats::plus
                );
            }
        }
        return Map.copyOf(totals);
    }

    static BigDecimal total(
            Map<String, Stats> totals) {
        return totals.values().stream()
            .map(Stats::amountUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
    }

    static long count(
            Map<String, Stats> totals) {
        return totals.values().stream()
            .mapToLong(Stats::count)
            .sum();
    }

    static void assertEqual(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Payment e1 = p("e-01", "c-01", Status.PAID, "100.00");
        Payment e2 = p("e-02", "c-01", Status.PAID, "20.00");
        Payment e3 = p("e-03", "c-02", Status.PAID, "40.00");
        Payment e4 = p("e-04", "c-02", Status.PAID, "5.00");
        Payment e5 = p("e-05", "c-03", Status.PAID, "12.50");
        Payment e6 = p("e-06", "c-03", Status.PAID, "7.50");
        Payment e7 = p("e-07", "c-01", Status.PENDING, "999.00");

        List<Payment> deliveries = List.of(
            e1, e2, e1, e3, e4, e3, e5, e6, e7, e5);
        deliveries.forEach(CollectorChoiceExample::validate);

        List<Payment> paidList = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toList());
        Set<Payment> paidSet = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toSet());
        ArrayList<Payment> mutableList = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(ArrayList::new));
        LinkedHashSet<Payment> orderedSet = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(LinkedHashSet::new));
        SortedSet<Payment> sortedSet = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(() ->
                new TreeSet<>(Comparator.comparing(Payment::eventId))));
        ArrayDeque<Payment> deque = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(ArrayDeque::new));
        List<Payment> readOnlyList = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .toList();

        List<Payment> uniquePaidReference =
            List.of(e1, e2, e3, e4, e5, e6);
        Map<String, Stats> oracle = summarize(uniquePaidReference);
        Map<String, Stats> fromOrderedSet = summarize(orderedSet);
        Map<String, Stats> fromPlainSet = summarize(paidSet);
        Map<String, Stats> fromAllDeliveries = summarize(paidList);

        assertEqual(deliveries.size() == 10,
            "SOURCE_DELIVERIES");
        assertEqual(paidList.size() == 9
                && mutableList.size() == 9
                && deque.size() == 9
                && readOnlyList.size() == 9, "LIST_DUPLICATES");
        assertEqual(paidSet.size() == 6
                && orderedSet.size() == 6
                && sortedSet.size() == 6, "SET_UNIQUE");

        assertEqual(new ArrayList<>(orderedSet)
                .equals(uniquePaidReference), "LINKED_HASH_ORDER");
        assertEqual(new ArrayList<>(sortedSet)
                .equals(uniquePaidReference), "SORTED_SET_ORDER");
        assertEqual(paidSet.equals(new HashSet<>(uniquePaidReference)),
            "SET_CONTENT");

        assertEqual(fromOrderedSet.equals(oracle)
                && fromPlainSet.equals(oracle), "UNIQUE_AGGREGATE");
        assertEqual(!fromAllDeliveries.equals(oracle),
            "MISSING_DUPLICATE_EFFECT");
        assertEqual(count(oracle) == 6
                && total(oracle).compareTo(
                    new BigDecimal("185.00")) == 0, "ORACLE_TOTAL");
        assertEqual(count(fromAllDeliveries) == 9
                && total(fromAllDeliveries).compareTo(
                    new BigDecimal("337.50")) == 0, "NAIVE_TOTAL");
        assertEqual(new Stats(new BigDecimal("120.00"), 2L)
                .equals(oracle.get("c-01"))
                && new Stats(new BigDecimal("45.00"), 2L)
                    .equals(oracle.get("c-02"))
                && new Stats(new BigDecimal("20.00"), 2L)
                    .equals(oracle.get("c-03")),
            "GROUP_RECONCILIATION");

        System.out.println(
            "Deliveries=10 PaidDeliveries=9 UniquePaid=6");
        System.out.println(
            "toList=9 toSet=6 LinkedHashSet=6"
            + " TreeSet=6 ArrayDeque=9");
        System.out.println(
            "NaiveAmount=" + total(fromAllDeliveries).toPlainString()
            + " CorrectAmount=" + total(oracle).toPlainString());
        new TreeMap<>(oracle).forEach((customerId, stats) ->
            System.out.println(customerId
                + " sum=" + stats.amountUsd().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Matches oracle=true");
    }
}
```

Kết quả dự kiến:

```text
Deliveries=10 PaidDeliveries=9 UniquePaid=6
toList=9 toSet=6 LinkedHashSet=6 TreeSet=6 ArrayDeque=9
NaiveAmount=337.50 CorrectAmount=185.00
c-01 sum=120.00 count=2
c-02 sum=45.00 count=2
c-03 sum=20.00 count=2
Matches oracle=true
```

Đây là kết quả **kiểm chứng ngữ nghĩa**. Code không benchmark, không gọi database, không ACK broker; dữ liệu nằm trong một JVM. Một kết quả đúng trong RAM không tự chứng minh exactly-once effect sau crash hoặc trên nhiều node.
## 11. Mổ xẻ ví dụ: khác nhau ở kết quả và hợp đồng

### `toList` giữ mọi lượt nhận

`paidList` có chín phần tử. `summarize(paidList)` cố tình làm một phép tính sai nghiệp vụ: nó nhìn mỗi delivery như một payment độc lập. Các event `e-01`, `e-03` và `e-05` có mặt hai lần, nên số lượng PAID tăng từ 6 lên 9, tổng từ 185.00 lên 337.50.

Đây là lý do **không thể dùng `COUNT(Stream elements)` làm `COUNT(unique payments)`** nếu source có redelivery.

### `toSet` khử các record giống hệt theo equality

`paidSet` có sáu phần tử, vì trong ví dụ mọi redelivery là cùng `Payment` hoặc có nội dung tương đương hoàn toàn. Tuy nhiên, **không có cam kết về thứ tự duyệt** của `paidSet`. Chương trình so `paidSet.equals(new HashSet<>(reference))`, không so `new ArrayList<>(paidSet)` với thứ tự đầu vào.

### `LinkedHashSet` bảo toàn thứ tự gặp đầu tiên

`orderedSet` trả các sự kiện theo thứ tự lần gặp đầu tiên: `e-01,e-02,e-03,e-04,e-05,e-06`. Lần gặp sau của `e-01` không được chèn thêm và cũng không di chuyển vị trí `e-01` sang cuối.

Điều này phù hợp khi cần **unique + first-encounter order** trên một Stream có encounter order ổn định. Không được suy diễn rằng lần gặp đầu tiên chính là **event sớm nhất theo event time** hoặc version nghiệp vụ mới nhất.

### `TreeSet` dùng comparator để sort và xác định trùng

`sortedSet` so theo `Payment::eventId`, nên sắp tăng dần theo chuỗi ID. Trong dữ liệu mẫu, các ID đã theo thứ tự tự nhiên, nên List từ TreeSet trùng với oracle. Nhưng comparator theo eventId **bỏ qua customer/status/amount**, do đó cùng ID nhưng payload mâu thuẫn có nguy cơ bị coi như một phần tử và **che mất conflict**. Không dùng ví dụ này làm bảo đảm dedup nghiệp vụ.

### `ArrayDeque` giữ tất cả bản phát lại

`deque` có chín phần tử sau khi lọc PAID: deque là cấu trúc queue/deque, không phải Set. Có thể dùng nó làm buffer xử lý tuần tự trong RAM nhưng bản thân nó không tạo durable queue, không có dung lượng giới hạn và không tự chống replay.

### Vì sao kiểm tra per-key?

Giả sử một lỗi vô tình chuyển `e-02` (20.00) từ c-01 sang c-02. Tổng toàn cục vẫn là 185.00, nhưng số tiền từng khách sẽ sai. Chương trình vì thế kiểm tra riêng:

```text
c-01 = (sum=120.00,count=2)
c-02 = (sum= 45.00,count=2)
c-03 = (sum= 20.00,count=2)
```

Chỉ so số phần tử Set hoặc tổng tiền toàn cục **không đủ** để chứng minh báo cáo hợp lệ.

## 12. Business identity khác Java equality: cùng eventId, payload khác

Một bản phát lại đúng thường có **cùng `eventId` và cùng business payload**. Nhưng hệ thực có thể xuất hiện:

```text
(eventId=e-01, customer=c-01, amount=100.00)
(eventId=e-01, customer=c-01, amount=900.00)
```

Hai record này **không bằng nhau** theo `record Payment.equals`, vì `amountUsd` khác nhau. `Collectors.toSet()` có thể giữ cả hai; nếu tổng hợp cả hai sẽ thành 1.000.00 thay vì xử lý một xung đột.

Ngược lại, nếu dùng `TreeSet` comparator chỉ theo `eventId`, comparator coi chúng là bằng nhau và Set **giữ một bản**, làm mất chứng cứ payload mâu thuẫn.

### Chọn Map theo business key và kiểm tra payload

Một lựa chọn khi input là snapshot nhỏ trong RAM:

```java
// Đặt bên trong class CollectorChoiceExample ở mục 10.
Map<String, Payment> byEventId = deliveries.stream()
    .collect(Collectors.toMap(
        Payment::eventId,
        java.util.function.Function.identity(),
        (previous, incoming) -> {
            if (!previous.equals(incoming)) {
                throw new IllegalStateException(
                    "EVENT_ID_PAYLOAD_CONFLICT");
            }
            return previous; // Duplicate cùng payload được phép.
        },
        java.util.LinkedHashMap::new
    ));
```

Ở đây:

1. Khóa là `eventId`, thay vì toàn bộ object.
2. Hai bản sao cùng payload chỉ tạo một giá trị cho ID.
3. Nếu cùng ID nhưng có nội dung khác, chương trình **fail có chủ đích**, không im lặng chọn “bản đầu” hoặc “bản cuối”.
4. `LinkedHashMap` giữ thứ tự chèn của key trong nguồn ordered, hữu ích cho điều tra/đối chiếu.
5. Phải xác định phạm vi key: `(source,eventId)`, `(consumer,eventId)` hoặc `(paymentId,revision)` có thể phù hợp hơn eventId trần trong hệ nhiều nguồn.
6. Đây vẫn là state trong RAM, **không** bảo vệ commit tại DB nếu tiến trình crash và source replay.

### Trùng hợp lệ khác correction

Một `paymentId=p-01` có `revision=1` amount 100 và `revision=2` amount 120 không nhất thiết là lỗi ID trùng. Đây có thể là hai **thay đổi hợp lệ** trên cùng payment. Nếu report biểu diễn trạng thái hiện hành, cần rút đóng góp rev1 rồi thêm rev2 và lưu latest revision; dùng Set trên paymentId để bỏ rev2 sẽ làm sai.

**Quy tắc:** trước khi chọn collector khử trùng, phải định nghĩa **đơn vị nghiệp vụ, version và chính sách xung đột**.

## 13. BigDecimal và đặc tính equality: 1.0 không phải 1.00 theo equals

Một chi tiết khó trong Java:

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true: giá trị số bằng nhau.
System.out.println(a.equals(b));          // false: scale khác nhau.
```

- `BigDecimal.compareTo` so giá trị số, không bắt buộc cùng scale.
- `BigDecimal.equals` xét **cả value và scale**, nên `1.0` khác `1.00` theo equals.
- `HashSet<BigDecimal>` dùng `equals/hashCode`, có thể chứa **cả hai**.
- `TreeSet<BigDecimal>` theo natural order dùng `compareTo`, thường giữ **một** vì comparator coi hai giá trị bằng nhau.

```java
Set<BigDecimal> hashValues = Stream.of(
    new BigDecimal("1.0"),
    new BigDecimal("1.00")
).collect(Collectors.toSet());

TreeSet<BigDecimal> sortedValues = Stream.of(
    new BigDecimal("1.0"),
    new BigDecimal("1.00")
).collect(Collectors.toCollection(TreeSet::new));

// Với ngữ nghĩa được nêu: hashValues có 2, sortedValues có 1.
```

### Đừng dùng Set giá tiền để dedup payment

Hai payment độc lập cùng amount 100.00 là **hai payment**, không phải một. Nếu thu thập `payment.amountUsd` thành `Set<BigDecimal>` rồi `SUM`, sẽ loại bỏ các payment có amount trùng và làm thiếu doanh thu.

Trong tài chính nên:
- Quy định `currency`, scale và rounding trước khi tính toán.
- Dùng `BigDecimal` hoặc minor units với kiểm soát overflow.
- Dùng **business ID** để dedup transaction/event, không dùng amount làm định danh.
- Hiểu rằng chuẩn hóa scale thay đổi equality của giá trị nhưng không tự thay đổi danh tính payment.

## 14. HashSet, LinkedHashSet và TreeSet: cùng interface, ba ý nghĩa

| Đặc điểm | `HashSet` | `LinkedHashSet` | `TreeSet` |
|---|---|---|---|
| Uniqueness | `equals/hashCode` | `equals/hashCode` | Comparator hoặc natural ordering trả 0 |
| Thứ tự duyệt | Không cam kết | Thứ tự chèn/encounter | Thứ tự comparator |
| Tìm/thêm trung bình | Thường O(1) | Thường O(1) + liên kết thứ tự | O(log U) |
| Bộ nhớ | Dựa vào hash table | Hash table và liên kết thứ tự | Cấu trúc cây có node |
| Có cần comparator? | Không | Không | Có nếu kiểu không `Comparable` |
| Null | Tùy Set/implementation | Tùy Set/implementation | Thường từ chối với comparator/natural order không hỗ trợ |
| Phù hợp | Unique không cần order | Unique và first-encounter order | Unique theo tiêu chí so sánh và sorted iteration |

`U` là số phần tử unique. Độ phức tạp trung bình của hash structure giả định hash distribution đủ tốt; với key xấu/collision và chi phí equality lớn, thời gian khác kỳ vọng.

### Comparator nhất quán với equals

Một comparator lý tưởng cho `SortedSet` nên nhất quán với `equals` nếu muốn giữ **Set contract theo equals**. Nếu comparator chỉ nhìn một số trường:

```java
Comparator<Payment> byEventId =
    Comparator.comparing(Payment::eventId);
```

thì hai `Payment` cùng eventId nhưng amount khác nhau được `TreeSet` coi là “trùng” theo comparator, dù `Payment.equals` trả false. Java cho phép dùng comparator như vậy trong một số trường hợp, nhưng kết quả Set có hành vi không nhất quán với định nghĩa `Set` dựa trên `equals`. Khi cần cả sort và phát hiện conflict, hãy **validate uniqueness bằng business-key Map trước**, sau đó sort các bản ghi đã được chấp nhận.

### Equality của phần tử phải ổn định trong Set

Nếu object nằm trong `HashSet` mà những trường tham gia `equals/hashCode` bị thay đổi trong khi còn ở Set, thao tác `contains/remove` có thể sai. Nên dùng record/DTO bất biến và normalize trước khi thêm vào Set. Không mutate business key của phần tử đã được hash.

## 15. toCollection với Supplier: loại đích và lifecycle

Chữ ký rút gọn:

```java
<T, C extends Collection<T>> Collector<T, ?, C>
toCollection(Supplier<C> collectionFactory)
```

Đây là minh họa chữ ký, không phải code định nghĩa lại `Collectors`. Supplier được dùng để tạo container thu thập; `toCollection` trả một Collection với kiểu theo factory.

### Chọn ArrayList khi cần chỉnh sửa tiếp

```java
ArrayList<String> working = Stream.of("a", "b", "c")
    .collect(Collectors.toCollection(ArrayList::new));

working.remove("b");
working.add("d");
// Có thể sửa vì factory trả ArrayList mới.
```

Trường hợp như filter-in-place hoặc sắp xếp là lý do rõ ràng để chọn `ArrayList::new`. Nhưng nếu cần giữ bản gốc bất biến để audit, nên tạo working copy và không sửa dữ liệu nguồn.

### Chọn LinkedHashSet khi cần giữ thứ tự đầu tiên

```java
LinkedHashSet<String> firstEncounter = Stream.of(
    "e-03", "e-01", "e-03", "e-02")
    .collect(Collectors.toCollection(LinkedHashSet::new));
// Iteration order: e-03, e-01, e-02.
```

Đây là **first encountered in Stream**, không mặc định là bản nghiệp vụ “earliest event time”. Nếu muốn earliest theo timestamp, phải có eventTime và quy tắc tie-break.

### Chọn TreeSet với comparator rõ

```java
TreeSet<String> sorted = Stream.of("b", "c", "a")
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(Comparator.naturalOrder())));
// a,b,c.
```

Nếu phần tử là `Payment` và comparator chỉ theo customerId, TreeSet sẽ giữ tối đa **một Payment/customer**, có thể loại vô số payment hợp lệ. Comparator phải tương ứng đúng đơn vị uniqueness mong muốn hoặc dùng bước sort **sau** khi đã xác định tập phần tử hợp lệ.

### Chọn ArrayDeque khi muốn xử lý tuần tự tiếp

```java
ArrayDeque<String> workQueue = Stream.of("p-01", "p-02", "p-01")
    .collect(Collectors.toCollection(ArrayDeque::new));

while (!workQueue.isEmpty()) {
    String id = workQueue.removeFirst();
    System.out.println(id);
}
```

Có ba ID được xử lý; duplicate vẫn tồn tại. `ArrayDeque` không hỗ trợ null, không đồng bộ nhiều thread và không có dung lượng cố định như `ArrayBlockingQueue`. Đừng dùng nó như durable broker hoặc bounded backpressure queue.

## 16. Chọn toCollection theo thứ tự của thao tác phía sau

Người học đôi khi chọn collection chỉ dựa trên terminal operation mà quên **việc tiếp theo**:

```mermaid
flowchart TD
    A["Stream kết quả đã validate"] --> B{"Cần gì tiếp theo?"}
    B -->|Đọc tất cả và giữ duplicate| L["List: toList hoặc Stream.toList"]
    B -->|Unique không cần thứ tự| S["toSet"]
    B -->|Unique và first-encounter order| H["toCollection(LinkedHashSet::new)"]
    B -->|Sort và uniqueness theo comparator| T["toCollection(TreeSet supplier)"]
    B -->|Sửa/xóa phần tử trong working copy| M["toCollection(ArrayList::new)"]
    B -->|FIFO/LIFO trong RAM| Q["toCollection(ArrayDeque::new)"]
    B -->|Dedup theo eventId + báo conflict| D["Map/ledger theo business key"]
    D --> R["Kiểm tra mọi payload conflict trước aggregate"]
```

Một vài lỗi quy ước:
- Cần `List` mutable nhưng dùng `Stream.toList()` → gọi `remove/add` sẽ ném exception.
- Cần unique theo `paymentId` nhưng dùng `toSet` trên full `Payment` record → vẫn giữ record cùng ID khác payload.
- Cần sorted output nhưng dùng `Collectors.toSet()` → thứ tự chưa xác định.
- Cần bản đồ `customerId → SUM/COUNT` nhưng giữ toàn bộ hàng trong List trước khi group → có thể tốn RAM không cần thiết.
- Cần 10 bản ghi đầu tiên của nguồn nhưng duyệt Set → không còn nghĩa “đầu tiên” đáng tin nếu Set không giữ encounter order.
- Muốn mutate nhưng chỉ tạo wrapper unmodifiable trên một List mutable khác → có thể vẫn bị thay đổi qua tham chiếu nền, không phải snapshot bền vững.

## 17. Bất biến Collection và defensive copy

“Không sửa được” khác với “toàn bộ object bên trong cũng bất biến”:

```java
record MutableHolder(StringBuilder content) {}

MutableHolder holder = new MutableHolder(
    new StringBuilder("before"));
List<MutableHolder> view = Stream.of(holder).toList();

holder.content().append("-after");
// view vẫn không cho thêm/xóa phần tử,
// nhưng nội dung StringBuilder bên trong holder đã thay đổi.
```

`Stream.toList()` và `List.copyOf()` không deep-copy các object mutable. Với pipeline có nhiều worker, nên ưu tiên record thật sự bất biến tới các thành phần bên trong hoặc tạo bản sao sâu khi cần.

### Snapshot khác view

`Collections.unmodifiableList(existingMutableList)` tạo wrapper từ chối sửa qua wrapper, nhưng nếu code khác còn tham chiếu `existingMutableList` thì dữ liệu nền có thể đổi.

Ngược lại, `List.copyOf(existingMutableList)` trả List không sửa được chứa các phần tử hiện tại, miễn không có null; các thay đổi cấu trúc về sau ở source List không xuất hiện trong List kết quả. Tuy nhiên, các object mutable trong List vẫn cần bảo vệ riêng.

### Muốn snapshot theo phiên bản

Đối với báo cáo batch, một List không sửa được trong RAM **không** đồng nghĩa snapshot nguồn bền vững qua restart. Cần source snapshot/object version, schema/rule version, manifest và checksum để tái tạo đúng kết quả. Java Collection không làm nhiệm vụ durable snapshot.

## 18. Chính sách null và phần tử lỗi

Trong dữ liệu thực, một `null` có thể có nhiều nghĩa:
- Một record lỗi do parse không thành công.
- Một giá trị trường thiếu hợp lệ nhưng được phép.
- Một lookup không tìm thấy tham chiếu.
- Một mapper sai trả null thay vì `Optional.empty()` hoặc error type.

### Không dùng collector như công cụ validation

```java
List<String> values = Stream.of("a", null, "b")
    .filter(java.util.Objects::nonNull)
    .toList();
```

Đoạn này hợp lệ **chỉ khi nghiệp vụ cho phép bỏ phần tử null**. Trong một báo cáo doanh thu, việc âm thầm xóa payment null có thể làm mất dữ liệu và xuất báo cáo sai.

Nếu null là lỗi, phải tạo error record có source locator, stage và rule version hoặc fail job theo quality policy.

### Null behavior khác nhau theo collector

| Collector/đích | Chính sách cần nhớ |
|---|---|
| `Stream.toList()` trong Java 17 | Kết quả không sửa được; có thể chứa null |
| `Collectors.toUnmodifiableList()` | Từ chối null |
| `Collectors.toUnmodifiableSet()` | Từ chối null |
| `Collectors.toList()` và `toSet()` | Không có bảo đảm chung cho mọi implementation về khả năng chấp nhận null |
| `toCollection(ArrayList::new)` | ArrayList cho phép null |
| `toCollection(LinkedHashSet::new)` | LinkedHashSet cho phép một null |
| `toCollection(ArrayDeque::new)` | ArrayDeque từ chối null |
| `toCollection(TreeSet::new)` | Tùy comparator; natural ordering thường không chấp nhận null |

Nếu dùng `TreeSet` với comparator `Comparator.nullsFirst(...)` hoặc tương đương thì null policy có thể khác. Cần xác định rule trước, không dựa vào việc một collection nhất định ném exception làm cơ chế quality control.

### Phân biệt empty và invalid

Một `Stream` rỗng có thể là dữ liệu hợp lệ không có phần tử. Một record PENDING được filter khỏi doanh thu là thao tác nghiệp vụ, không phải dữ liệu lỗi. Một bản ghi không parse được và một lookup HTTP timeout **không** được coi như phần tử rỗng nếu hệ phải xử lý lại hoặc quarantine.

## 19. Thứ tự khi dùng parallel Stream

Một Stream có encounter order như `List.stream()` có thể dùng `parallelStream()`. Với Collector phù hợp, thư viện Stream tạo nhiều kết quả tích lũy cục bộ rồi merge; **không cần tự chia sẻ một ArrayList/HashSet mutable giữa các thread**.

### Thứ tự và các collectors

- `Collectors.toList()` và `toCollection(ArrayList::new)` tích lũy theo encounter order được quy định khi nguồn có thứ tự, dù implementation có thể thực hiện song song.
- `Collectors.toSet()` là **unordered collector**, nên không có cam kết thứ tự duyệt Set.
- `toCollection(LinkedHashSet::new)` được thiết kế để tích lũy theo encounter order của nguồn ordered, nhưng đừng giả định “first” có nghĩa source event-time nhỏ nhất.
- Với nguồn unordered như `HashSet` hoặc sau `unordered()`, thứ tự đầu ra tùy nguồn và cách thực thi.
- `forEach` trên parallel stream không đảm bảo encounter order; `forEachOrdered` nếu cần có thể giảm khả năng song song.

### Đừng dùng supplier shared trong parallel collect

```java
List<String> shared = new ArrayList<>();

// SAI: shared collection dùng lại cho mọi accumulator.
// var result = values.parallelStream().collect(
//     Collectors.toCollection(() -> shared));
```

Đúng hơn là mỗi accumulator được cấp **container mới** bằng `ArrayList::new`, để Collector/combiner làm việc theo contract. Nếu muốn concurrent aggregation, đánh giá `toConcurrentMap`, `groupingByConcurrent` hoặc cấu trúc phù hợp với key/effect, thay vì cố biến `toCollection` thành concurrent bằng cách dùng cùng Set.

### Parallel không giải quyết dedup bền vững

Một Set tạo ở mỗi task partition có thể loại các bản trùng **trong partition đó**, nhưng cùng `eventId` ở partition khác vẫn có thể được xem là mới nếu kết quả được ghi trực tiếp ra sink. Phải thiết kế merge/dedup toàn phạm vi và commit hợp lệ; `parallelStream()` không tự cung cấp exactly-once effect.
## 20. Downstream collector trong groupingBy: List, Set hay LinkedHashSet cho từng nhóm?

Các collector này không chỉ được dùng ở terminal của một Stream. Chúng còn có thể là **downstream collector** trong `groupingBy`, `mapping`, `filtering`, `flatMapping` hoặc `partitioningBy`.

Giả sử dùng dữ liệu `deliveries` ở mục 10.

### Giữ tất cả eventId theo khách (kể cả bản phát lại)

```java
Map<String, List<String>> allIdsByCustomer = deliveries.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.mapping(
            Payment::eventId,
            Collectors.toList()
        )
    ));
```

Với c-01, danh sách là `[e-01,e-02,e-01]`. Kết quả phản ánh **delivery log**, không phải danh sách payment duy nhất.

### Thu thập ID unique theo khách

```java
Map<String, Set<String>> uniqueIdsByCustomer = deliveries.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.mapping(
            Payment::eventId,
            Collectors.toSet()
        )
    ));
```

c-01 có hai eventId là e-01/e-02; không được dựa vào thứ tự iterate Set. Lưu ý: điều này **chỉ khử trùng theo ID**, không kiểm tra cùng ID có payload khác.

### Cần thứ tự khách và thứ tự event đầu tiên

```java
Map<String, LinkedHashSet<String>> orderedUniqueIds =
    deliveries.stream()
        .filter(p -> p.status() == Status.PAID)
        .collect(Collectors.groupingBy(
            Payment::customerId,
            java.util.LinkedHashMap::new,
            Collectors.mapping(
                Payment::eventId,
                Collectors.toCollection(LinkedHashSet::new)
            )
        ));
```

`LinkedHashMap` giữ thứ tự nhóm được gặp, `LinkedHashSet` giữ thứ tự event ID đầu tiên **bên trong nhóm**. Đây là lựa chọn khi đầu ra cần deterministic encounter order từ một nguồn ordered ổn định.

### Phân biệt ba độ đo

Với c-01:
- `COUNT(deliveries) = 3`.
- `COUNT(unique eventId) = 2`.
- `SUM(amount by unique effective event) = 120.00`.

Cả ba có thể là metric hợp lệ tùy mục đích. Nếu quan sát retry, cần số delivery. Nếu lập báo cáo doanh thu, cần số effect nghiệp vụ. Đừng chọn `toSet` chỉ để làm kết quả đẹp hơn mà vô tình xóa chứng cứ retry.

### Khi không cần giữ từng event trong Map

Nếu chỉ cần `SUM/COUNT` per key, giữ `Map<customerId,Stats>` qua `groupingBy`/`reducing` hoặc `toMap` với merge là đủ sau khi đã xác định sự kiện unique. **Không nhất thiết** tạo `Map<customerId,List<Payment>>`, vì List có thể tăng tới toàn bộ N event và gây tốn RAM.

## 21. Độ phức tạp và ngân sách bộ nhớ

Gọi:
- `N`: số phần tử đầu vào sau filter.
- `U`: số giá trị unique theo equality/comparator.
- `K`: số nhóm đầu ra cần giữ khi tổng hợp.

| Collector/đích | Chi phí thời gian thường gặp | Bộ nhớ kết quả | Điểm cân nhắc |
|---|---|---|---|
| `toList()` / `toCollection(ArrayList::new)` | Thường O(N) | O(N) tham chiếu/phần tử | Giữ mọi duplicate |
| `toSet()` trên hash-based Set | Trung bình O(N) nếu hash hiệu quả | O(U) | Không giữ thứ tự; kiểu Set không cam kết |
| `toCollection(LinkedHashSet::new)` | Trung bình O(N) | O(U) + liên kết thứ tự | Giữ first encounter |
| `toCollection(TreeSet::new)` | O(N log U) theo comparator | O(U) | Thứ tự xác định nhưng có nguy cơ comparator gộp business record |
| `toCollection(ArrayDeque::new)` | Thường O(N) | O(N) | Queue trong RAM, có duplicate |
| `groupingBy(key, downstream toList)` | Tùy key/Map; thường xử lý từng input | O(N+K) | Giữ mọi phần tử trong từng nhóm |
| `groupingBy + aggregate Stats` | Tùy Map, thường một lượt | O(K) | Không giữ từng event nếu không cần audit riêng |

Đây là **ước lượng theo cấu trúc điển hình**, không phải benchmark của một JDK cụ thể. Chi phí hashing, equality, comparator, resize, boxing, GC và phân phối key làm thay đổi throughput thực.

### Một Set không tự giải quyết vấn đề bộ nhớ

Nếu 10 triệu event đều unique thì `U≈N`, Set vẫn phải giữ hàng triệu phần tử. Nếu cần dedup trên nguồn lớn, cân nhắc:
- Partition theo business key và xử lý từng phần.
- External sort/merge hoặc state store có disk/TTL.
- Local pre-aggregation trước shuffle.
- Source ledger/ID store theo replay horizon.
- Bounded chunk và output staging có manifest.
- Approximate structures **chỉ** khi nghiệp vụ chấp nhận false positive/khác biệt; không dùng Bloom filter một mình để bỏ payment có thể hợp lệ.

### Parallel có thể tăng bộ nhớ tạm

Stream parallel có thể tạo nhiều accumulator cục bộ rồi kết hợp. Tổng bộ nhớ đỉnh có thể lớn hơn lần tuần tự, dù collector trả kết quả cuối cùng như nhau. Đo memory/GC với input, key distribution và số thread thực; không khẳng định parallel luôn nhanh hơn.

## 22. Batch: khi nào cần giữ tất cả row, khi nào cần unique set?

Một batch có thể đọc các file CSV/Parquet rồi tổng hợp theo khách. Chọn collector nên dựa trên **mục tiêu từng stage**:

```mermaid
flowchart LR
    S[(Immutable input snapshot)] --> V["Parse + validate"]
    V --> R["Raw valid delivery list cho audit (nếu cần)"]
    V --> I["Business ID check / conflict handling"]
    I --> F["Filter PAID"]
    F --> G["groupBy + SUM/COUNT"]
    G --> M["Reconcile + immutable report manifest"]
    M --> P[(Published version)]
```

- **Stage audit:** có thể cần giữ mọi delivery, gồm duplicate, để thấy retry/đọc trùng.
- **Stage dedup:** cần business ID, policy xung đột/version; Set theo full record có thể không đủ.
- **Stage grouping:** nếu chỉ cần tổng, không bắt buộc giữ danh sách toàn bộ payment.
- **Stage publish:** cần version, source snapshot, rule/config và chunk manifest; `List`/`Set` trong RAM không phải output publication.
- **Stage error:** dữ liệu không parse được phải vào error record/quarantine theo hợp đồng, không bị loại khỏi Stream một cách âm thầm.

### Chunk retry

Giả sử chunk C-07 được worker A và B xử lý do retry/speculation:
 
```text
C-07/attempt-A: paid=500, amount=20000.00
C-07/attempt-B: paid=500, amount=20000.00
```

Nếu coordinator nối tất cả partial vào List rồi `SUM`, kết quả thành amount 40000.00. Nếu dùng Set trên `Stats`, hai partial tình cờ bằng nhau sẽ bị gộp, **nhưng hai chunk độc lập khác nhau có cùng Stats cũng có thể bị gộp sai**.

Cần logical identity `(jobId,sourceSnapshotId,chunkId)` và attempt identity riêng. Chọn đúng **một partial hợp lệ/chunk**, đối soát input coverage rồi mới merge. Không dùng equality của tổng tiền làm định danh chunk.

### Đối soát coverage

Khi tập source đã validate và dedup, nếu mỗi PAID event đóng góp đúng một nhóm:

\[
\mathrm{recordsRead}
=\mathrm{recordsValid}+\mathrm{recordsRejected},
\]

\[
\mathrm{recordsValid}
=\mathrm{uniqueEvents}+\mathrm{duplicateDeliveries}
\]

**chỉ** khi mọi delivery hợp lệ được phân loại đúng một trong hai tập; ngoài ra phải tính trạng thái pending/in-flight nếu có.

Sau filter:

\[
\sum_{\mathrm{customers}}\mathrm{groupCount}
=\mathrm{uniquePaidEvents}.
\]

Dữ liệu có correction/CDC, join một-nhiều hay window xuất nhiều bản cần quy tắc đối soát khác, không áp máy móc các công thức trên.

## 23. Streaming: Java Stream terminal collection khác streaming engine

`Stream<T>` trong Java Collections là abstraction tính toán pipeline trên nguồn hữu hạn hoặc có giới hạn trong từng lượt; nó **không tự cung cấp**:
- Watermark/event-time window.
- Broker offset hay checkpoint bền vững.
- State partition trên nhiều node.
- Retry, failover, fencing hoặc replay.
- Exactly-once effect tại sink.
- Backpressure xuyên mạng.
- Retention cho dedup state.

Một luồng vô hạn không thể `collect(toList())` hoặc `collect(toSet())` toàn bộ mà không giới hạn: memory có thể tăng tới cạn kiệt hoặc terminal operation không bao giờ hoàn tất.

### Thu thập theo window hoặc micro-batch

```text
Kafka/source events
    ↓
Bounded window/chunk (with event-time & source positions)
    ↓
validate → dedup → aggregate
    ↓
commit state/sink according to protocol
    ↓
ACK/checkpoint source safely
```

Collector có thể dùng **bên trong một micro-batch hoặc window có giới hạn**, nhưng cần một công cụ/thiết kế khác để quản lý thời gian, lateness và checkpoint.

### Dedupe TTL và late replay

Nếu Set giữ ID trong RAM chỉ 24 giờ nhưng broker có thể replay event sau 30 ngày, cùng payment có thể được áp dụng lần hai. Không thể gọi đó là exactly-once effect vô thời hạn. Phải chốt replay horizon, retention marker, reportVersion/backfill và cách đối soát khi state bị dọn.

### Đổi thứ tự giữa các window

Một event có `eventTime=10:04` được xử lý lúc 10:08 vẫn thuộc tumbling window `[10:00,10:05)`. Nếu Set/dedup áp dụng theo `processingTime` thay vì business eventTime, event có thể bị gộp nhầm hoặc bị tính ở window khác. Tên collector không quyết định window; phải truyền đúng key, source locator và version.

## 24. Xử lý phân tán: uniqueness là toàn phạm vi hay theo partition?

Một `toSet` chạy trên **mỗi partition** chỉ bảo đảm unique theo equality trong **partition đó**. Hai bản sao `e-01` xuất hiện ở hai partition vẫn có thể có hai result độc lập. Nếu giảm từng partition thành một Set rồi đẩy kết quả vào sink như hai đóng góp riêng, vẫn có nguy cơ double-count.

### Các mức dedup

| Mức | Đơn vị | Điều nó không bảo đảm |
|---|---|---|
| Trong một Stream terminal | Một lượt collect | Không bền qua restart |
| Trong một chunk | Các record của chunk | Duplicate xuất hiện ở chunk khác |
| Trong một worker | State worker | Duplicate ở worker khác hoặc sau rescale |
| Trong một partition theo business key | Các event vào partition đó | Lỗi routing/version và replay ngoài retention |
| Trong sink transactional ledger | Khóa nghiệp vụ tại sink | Không mặc định kiểm soát các hệ sink khác |
| Toàn hệ với protocol phối hợp | Phạm vi đã khai báo | Không mở rộng vô hạn sang HTTP side effect không hỗ trợ |

### Hot key sau grouping

Một khách có 70% payment có thể làm một reducer/partition trở thành điểm nghẽn. Collector `toSet` không tự giải quyết key skew. Cân nhắc local partial aggregation, phân vùng khóa nóng có kế hoạch và merge hai cấp nếu phép toán cho phép; giữ quyền sở hữu state/version của CDC và điều kiện exactly-once effect.

### Fencing và winner

Nếu hai speculative attempt cùng ghi output, Set theo object ở từng task không quyết định attempt nào được công nhận. Cần `jobId/partitionId/attemptId`, ownership epoch/fencing, immutable partial staging và one-winner commit, sau đó atomic publication của report version.

## 25. Lỗi, chất lượng dữ liệu và điều kiện cho collector

Chọn `toList`/`toSet`/`toCollection` chỉ sau khi xác định trạng thái input:
 
| Input condition | Cách xử lý gợi ý |
|---|---|
| Record PAID hợp lệ | Đưa vào phép tổng hợp đúng theo business ID |
| Record PENDING hợp lệ | Giữ trong audit hoặc filter khỏi doanh thu theo policy |
| Duplicate delivery cùng event ID/payload | Tách metric attempt, chỉ áp một effect |
| Cùng event ID nhưng payload khác | `EVENT_ID_CONFLICT`; không mặc định lấy một |
| Amount sai định dạng | `INVALID_AMOUNT`, quarantine hoặc fail theo quality policy |
| Currency chưa normalize | Không gộp SUM nhiều currency vào một tổng |
| Amount sai scale/rounding | Áp quy tắc rõ, ghi rule version |
| Lookup reference timeout | Retry theo budget, không coi lookup rỗng |
| CustomerId bị null | Validate; `groupingBy` không nên dùng null key thiếu hợp đồng |
| Một payment chuyển customer do correction | Retract/add đúng key với revision |
| Sink commit outcome không chắc | Retry cùng idempotency key hoặc xác minh trạng thái |

### Đừng để collector “nuốt” lỗi nghiệp vụ

Nếu upstream đang:
 
```java
.filter(p -> p != null)
.distinct()
.collect(Collectors.toSet())
```

thì có thể vừa bỏ record null, vừa xóa duplicate theo equality mà **không ghi lại nguồn/cause/rule**. Hành vi đó chỉ đúng nếu hợp đồng cho phép loại cả hai loại. Trong báo cáo cần kiểm toán, hãy ghi error metrics/records cho dữ liệu bị reject và số duplicate được nhận diện, không xem “Set nhỏ đi” là đã xử lý sạch.

### Kiểm soát overflow và SUM

`COUNT` nên cân nhắc `Math.addExact` nếu cộng dồn vào `long` trong ngữ cảnh cần phát hiện overflow. Với tiền tệ, dùng `BigDecimal` hoặc minor units có kiểm soát scale/currency, không dựa vào `double` khi yêu cầu đối soát từng cent. Collector Set không sửa được sai số rounding hoặc giá tiền đọc sai.

## 26. Ma trận kiểm thử các Collector đầu ra

| Ca | Input | Điều kiện PASS |
|---|---|---|
| Stream rỗng | 0 phần tử | List/Set/Collection có 0 phần tử |
| Một phần tử | `[a]` | Cả ba giữ a |
| Hai phần tử bằng nhau | `[a,a]` | List giữ 2; Set giữ 1 |
| Hai object cùng eventId khác amount | Payload conflict | Không coi Set là business dedup tự động |
| Source ordered với duplicates | `[b,a,b]` | List `[b,a,b]`, LinkedHashSet `[b,a]` |
| HashSet source unordered | Nhiều phần tử | Không assert encounter order nghiệp vụ |
| TreeSet sorted | `[b,a,c]` | `[a,b,c]` |
| Comparator chỉ so customerId | Hai payment cùng khách | Phát hiện nguy cơ mất event hợp lệ |
| TreeSet comparator inconsistent with equals | Payment cùng ID khác payload | Không âm thầm khẳng định đúng dedup |
| `BigDecimal(1.0)` vs `BigDecimal(1.00)` | HashSet và TreeSet | Thấy sự khác nhau của equals/compareTo |
| `Collectors.toList()` mutability | Thử `add` | Không xây hợp đồng dựa vào thao tác đó |
| `Stream.toList()` mutability | Thử `add` | Ném `UnsupportedOperationException` |
| `toUnmodifiableList` gặp null | `["a",null]` | Ném `NullPointerException` |
| `ArrayList` supplier | Cần mutate | `add/remove` hợp lệ |
| `ArrayDeque` gặp null | Nguồn có null | Ném lỗi, không dùng để “validate” ngầm |
| `LinkedHashSet` giữ thứ tự | `[e3,e1,e3,e2]` | `[e3,e1,e2]` |
| Map grouped List vs Set | Gặp duplicate theo khách | Delivery count khác unique ID count |
| Parallel ordered List | Dùng `parallelStream` | Kết quả theo contract và oracle, không dùng shared supplier |
| Shared supplier sai | Trả cùng ArrayList | Test phát hiện race/sai; không dùng production |
| Input 10 deliveries ở mục 9 | 9 PAID, 1 PENDING | 6 unique PAID; 3 duplicate |
| Naive SUM | Tổng cả 9 PAID | 337.50, khác oracle |
| Unique SUM | 6 sự kiện PAID | 185.00, nhóm 120/45/20 |
| File/chunk retry | Hai attempt cùng chunk | Chỉ một partial được công nhận |
| Phát lại qua hai partition | Cùng eventId ở hai nơi | Global/business-key dedup không bị bỏ quên |
| CDC revision | v1 amount 100, v2 amount 120 | Không drop revision 2 như duplicate |
| Source nullable | Null payment | Error record rõ theo policy |
| Quá nhiều unique IDs | Set tăng mạnh | Có ngưỡng bộ nhớ/TTL/state design |
| Streaming window | Event đến muộn | Dedup key theo event-time/window/revision |
| Sink commit trước ACK | Worker crash | Replay không cộng trùng effect |
| Tạo output version | Một số chunk chưa xong | Không publish như báo cáo đủ |

### Cách tổ chức kiểm thử

**Unit test:** kiểm size, membership, encounter order, mutability theo contract, exception, comparator và `null`.

**Property-based test:** sinh nhiều List event có duplicate ngẫu nhiên, so `toSet` và `toCollection(LinkedHashSet::new)` về tập phần tử; kiểm LinkedHashSet giữ first encounter order từ nguồn có order. Khi sinh eventId conflict, bắt lỗi bằng Map merge/check thay vì coi Set là đủ.

**Integration test:** kiểm source replay, retries, chunk owner/fencing, sink commit, checkpoint và output manifest; so aggregate theo business ID/per-key với oracle độc lập.

## 27. Quy trình chọn collector cho pipeline

1. **Xác định đơn vị phần tử Stream:** delivery, business event, payment state, line item hay chunk partial.
2. **Chốt duplicate semantics:** cho phép trùng, unique theo `equals/hashCode` hay theo business ID và revision?
3. **Quyết định thứ tự:** có cần encounter order, sorted order hay không cần order?
4. **Quyết định mutability:** downstream có cần `add/remove/sort` trên collection hay chỉ đọc?
5. **Chọn collection rõ ràng:** `toList` để giữ phần tử, `toSet` cho Set unordered, `toCollection` để bảo đảm loại đích.
6. **Xử lý null/validation:** xác định null hợp lệ hay lỗi, rule version, error routing trước khi collect.
7. **Chốt numeric/key normalization:** BigDecimal scale, currency, ID canonicalization và comparator.
8. **Phân biệt State/Report:** source snapshot/record coverage và business effect là tầng khác với Java Collection RAM.
9. **Đánh giá memory:** N deliveries, U unique keys, K groups, overhead/GC và song song.
10. **Không lạm dụng terminal collection:** nếu chỉ cần aggregate per key, có thể dùng `groupingBy`/`toMap` hoặc partial aggregation trực tiếp.
11. **Bảo vệ replay:** source ACK/checkpoint sau effect an toàn, sink idempotent theo business ID/epoch.
12. **Đối soát:** count read/valid/duplicate/paid, group COUNT và per-key SUM; kiểm output version trước publish.

### Cây lựa chọn bằng lời

Nếu cần **tất cả phần tử và có thể có trùng**, chọn List. Nếu cần **loại trùng đúng theo Java equality** và không yêu cầu thứ tự, chọn `toSet`. Nếu cần **loại collection cụ thể**, chọn `toCollection` với Supplier mới: `ArrayList` khi mutable, `LinkedHashSet` khi unique + encounter order, `TreeSet` khi sorted theo comparator. Nếu yêu cầu là **business-key dedup, CDC revision, conflict detection hoặc exactly-once effect**, chọn **Map/ledger/transaction protocol**, không chỉ thay đổi một Collector.

## 28. Bài tập vận dụng

**Bài 1 — Ba collector.** Cho Stream `["b","a","b","c"]`. Thu thập bằng `toList`, `toSet`, `toCollection(LinkedHashSet::new)` và `toCollection(TreeSet::new)`. Viết thứ tự/size nào được bảo đảm và thứ tự nào không.

**Bài 2 — Tính mutable.** Tạo List bằng `collect(Collectors.toList())`, `stream.toList()` và `toCollection(ArrayList::new)`. Thử thêm/xóa, phân biệt một hành vi hiện tại của JDK với cam kết API; giải thích vì sao không dùng `toList()` khi sau đó phải `removeIf`.

**Bài 3 — Java 17.** Chạy `CollectorChoiceExample`. Thêm một lần phát lại `e-02` (20.00), dự đoán số deliveries, số unique, naive SUM và kết quả đúng. Cập nhật các assertion/expected output.

**Bài 4 — Phát hiện conflict.** Tạo event mới có `eventId=e-01` nhưng amount 900.00. So kết quả `toSet`, `TreeSet` comparator theo eventId và `Collectors.toMap` có merge kiểm tra payload. Giải thích vì sao chỉ phương án có conflict check phù hợp yêu cầu kiểm toán.

**Bài 5 — BigDecimal.** Thu thập `1.0` và `1.00` vào HashSet, TreeSet, rồi giải thích `equals` khác `compareTo`. Nêu vì sao hai payment cùng amount không thể bị gộp thành một payment.

**Bài 6 — LinkedHashSet và source order.** Cho một nguồn List theo order `e-03,e-01,e-03,e-02` và một nguồn HashSet chứa cùng ID. Tại sao `LinkedHashSet` đầu ra của nguồn List đáng tin về first encounter hơn đầu ra của nguồn HashSet?

**Bài 7 — groupingBy downstream.** Dùng dữ liệu 10 deliveries, tạo `Map<customerId,List<eventId>>` và `Map<customerId,Set<eventId>>`. Đối chiếu delivery count với số unique event cho mỗi khách; thêm `LinkedHashMap + LinkedHashSet` để giữ thứ tự.

**Bài 8 — TreeSet comparator.** Tạo Set Payment được sort theo customerId. Cho hai payment của cùng khách, quan sát việc comparator có thể khiến một payment biến mất. Thiết kế comparator hoặc tách bước sort/dedup để không loại business event hợp lệ.

**Bài 9 — ArrayDeque.** Thu thập ID đã validate vào `ArrayDeque`, dùng `removeFirst` để xử lý FIFO. Tại sao deque không được xem như broker bền vững hoặc bounded queue? Làm gì khi cần xử lý đa luồng?

**Bài 10 — Tối ưu bộ nhớ.** Một nguồn có 10 triệu record nhưng chỉ 10.000 khách. So lưu `List<Payment>` rồi groupingBy với aggregate trực tiếp vào `Map<customerId,Stats>` sau dedup. Nêu chỗ cần giữ ledger để không cộng trùng khi retry.

**Bài 11 — Batch retry.** Hai chunk khác nhau có cùng `Stats(sum=100,count=5)`, còn một chunk được chạy hai attempt. Tại sao dùng `Set<Stats>` để merge là sai? Thiết kế `(jobId,chunkId,attemptId)` và winner/manifest.

**Bài 12 — CDC.** Payment `p-01` rev1 amount 100, rev2 amount 120. Nếu Set theo paymentId chỉ giữ một bản, hậu quả là gì? Thiết kế update theo `(paymentId,revision)` và phép retract/add để kết quả hiện hành là 120.

**Bài 13 — Streaming window.** Một event được replay sau khi marker dedup TTL hết hạn, lại thuộc cửa sổ đã publish. Phân tích vì sao `collect(toSet())` trong window mới không ngăn được double effect; đề xuất sink ledger/report version/replay horizon.

**Bài 14 — Tổng hợp kiến trúc.** Thiết kế pipeline `read → validate → dedup → filter → groupBy → publish`. Chọn collection và collector cho audit, dedup, per-key aggregation, staging và output; chỉ rõ nơi Java Stream kết thúc vai trò và nơi cần transaction/checkpoint/outbox/manifest để bảo đảm kết quả.

### Ghi nhớ

**`Collectors.toList()` giữ phần tử, `Collectors.toSet()` loại trùng theo equality nhưng không hứa thứ tự, còn `Collectors.toCollection(supplier)` cho phép chọn loại Collection cụ thể như ArrayList, LinkedHashSet hoặc TreeSet.** Trong Java 17, `Stream.toList()` là List không sửa được, khác với việc `Collectors.toList()` không cam kết mutability. Chọn đúng Collector phải bắt đầu từ **đơn vị dữ liệu, điều kiện trùng, thứ tự và nhu cầu downstream**, không chỉ từ tốc độ. Với `DATA_PROCESSING`, Set không thay được business-key ledger, retry-safe commit hoặc logic correction. Hãy kiểm tra source coverage, lỗi, duplicate, `SUM/COUNT` theo khóa và phiên bản đầu ra, để việc thu thập kết quả trong RAM không che sai lệch nghiệp vụ.
