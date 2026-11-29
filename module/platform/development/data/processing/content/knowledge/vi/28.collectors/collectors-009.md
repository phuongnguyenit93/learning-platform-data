# Hoàn thiện kết quả bằng collectingAndThen

> **Chương:** Collector  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời kiểm soát trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline nhận đơn hàng, tra cứu khách hàng, nhóm doanh thu rồi trả báo cáo. Khi thu thập, cấu trúc mutable như `ArrayList`, `HashMap` hoặc accumulator `(count,sum)` rất tiện để cập nhật. Tuy nhiên, bên sử dụng kết quả có thể cần một **snapshot không sửa được**, được sắp xếp, kiểm tra bất biến và có metadata rõ ràng. Nếu trả thẳng collection mutable, code phía sau dễ thay đổi dữ liệu báo cáo; nếu sao chép quá sớm, phép cộng và xử lý song song có thể khó khăn.

`Collectors.collectingAndThen(downstream,finisher)` giải quyết chính xác ranh giới này: **thu thập theo một collector đã có, sau đó áp một bước hoàn thiện lên kết quả mà collector ấy tạo ra**.

```java
List<String> ids = Stream.of("o3", "o1", "o2")
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        list -> {
            list.sort(Comparator.naturalOrder());
            return List.copyOf(list);
        }
    ));
// ["o1", "o2", "o3"], không thể add/remove/set.
```

**Điều cần nhớ:** finisher không chạy trên từng phần tử như `map`. Nó được áp vào kết quả của collector tại **đúng phạm vi**: toàn bộ lần collect, hoặc riêng từng nhóm nếu nằm dưới `groupingBy`. Kết quả trong RAM dù immutable vẫn chưa phải dữ liệu đã commit hay publish.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `Collector<T,A,R>` và chữ ký `collectingAndThen` với kết quả sau hoàn thiện `RR`.
2. Phân biệt supplier, accumulator, combiner và finisher khi chạy tuần tự hoặc song song.
3. Hiểu characteristic `IDENTITY_FINISH` bị loại khỏi collector bọc bằng `collectingAndThen`.
4. Kết hợp `toList`, `toCollection`, `mapping`, `groupingBy`, `partitioningBy`, `counting`, `reducing` và `maxBy`.
5. Tạo list/map unmodifiable, sort, tính average từ sum/count, kiểm tra invariant và đóng gói DTO nghiệp vụ.
6. Phân biệt finisher **mỗi group** với finisher **toàn report**.
7. Nhận biết null, empty, thứ tự, shallow immutability, mutability, chi phí sao chép và khả năng parallel.
8. Viết ví dụ Java 17 gồm tham chiếu khách hàng, dedup order, grouping nhiều chiều, finisher và đối soát.
9. Giải thích ranh giới finisher trong batch/streaming/distributed, retry/checkpoint và publication.
10. Thiết kế kiểm thử, metric và xử lý lỗi cho kết quả đã hoàn thiện nhưng chưa commit.

## 2. Cấu trúc một Collector

`Collector<T,A,R>` dùng ba kiểu:

- `T` là kiểu phần tử đầu vào.
- `A` là accumulator state; thường mutable và thuộc quyền quản lý của reduction.
- `R` là kiểu kết quả cuối sau khi hoàn tất.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `supplier()` | Tạo accumulator mới | `ArrayList::new`, `SummaryAcc::new` |
| `accumulator()` | Đưa một phần tử vào state | `list.add(e)`, `acc.add(e)` |
| `combiner()` | Gộp hai partial accumulators | `left.addAll(right); return left` |
| `finisher()` | Chuyển accumulator thành result | `List.copyOf`, `acc.freeze()` |

```mermaid
flowchart LR
    S["Stream of T"] --> A["Accumulate partial A"]
    A --> C["Combine partial A"]
    C --> F["Finish A to R"]
    F --> R["Final result R"]
```

Không được giả định combiner luôn chạy một lần hay supplier chỉ được gọi một lần. Với stream song song, framework có thể tạo nhiều partial accumulators. Collector đúng cần **fresh supplier**, accumulator với ownership phù hợp và combiner giữ nguyên ý nghĩa phép tổng hợp.

## 3. Chữ ký của collectingAndThen

```java
public static <T, A, R, RR> Collector<T, A, RR>
    collectingAndThen(
        Collector<T, A, R> downstream,
        Function<R, RR> finisher
    )
```

- `downstream` nhận `T` và hoàn thiện thành `R`.
- Hàm `finisher` nhận **R cuối**, biến nó thành `RR`.
- Collector được trả lại có đầu vào `T` và kết quả `RR`.
- Có thể đổi kiểu: `List<T> → Report`, `Optional<Order> → String`, `SummaryAcc → Summary`, `Map<K,V> → Snapshot`.

### Không nhầm với map

```java
List<String> a = Stream.of(" hcm ", " hn ")
    .map(String::strip)
    .toList();

List<String> b = Stream.of(" hcm ", " hn ")
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        list -> list.stream().map(String::strip).toList()
    ));
```

`map` là phép biến đổi **từng input**; finisher của B chạy trên **danh sách đã thu**. Đẩy toàn bộ phép biến đổi per-element vào finisher có thể materialize thừa một list và khó tách lỗi dữ liệu theo record.

### Finisher chạy ở đâu?

```text
stream.collect(collectingAndThen(...))
  → finisher cho kết quả cuối của lần collect

groupingBy(key, collectingAndThen(...))
  → finisher cho từng key có group

collectingAndThen(groupingBy(...), Map::copyOf)
  → finisher nhận toàn map đã hoàn thiện
```

Khi song song, kết quả các partial accumulators thường được combine trước khi áp finisher. Không dùng finisher để làm hành động cần thực hiện mỗi phần tử.

## 4. Characteristics và IDENTITY_FINISH

`Collector.Characteristics.IDENTITY_FINISH` cho phép xem accumulation result đã chính là final result. `Collector.of(supplier,accumulator,combiner)` ba tham số có identity finish.

```java
Collector<String, ?, List<String>> result =
    Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf
    );
```

Do phải chuyển accumulator mutable thành output unmodifiable, collector bọc bằng `collectingAndThen` **không giữ `IDENTITY_FINISH`**.

| Characteristic | Ý nghĩa | Khi bọc |
| --- | --- | --- |
| `IDENTITY_FINISH` | Có thể bỏ finisher dạng identity | Bị loại |
| `UNORDERED` | Collector không cần encounter order | Giữ từ downstream khi có |
| `CONCURRENT` | Cho phép accumulate đồng thời theo contract | Không tự xuất hiện; phụ thuộc downstream |

Một finisher dùng `List.copyOf` **không** biến collector có mutable accumulator dùng sai thành thread-safe. Nếu finisher cần thứ tự, downstream và nguồn phải có ordering phù hợp.

## 5. List kết quả: chọn đúng hợp đồng

```java
List<String> result = ids.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf
    ));
```

| Cách lấy kết quả | Khả năng sửa | Null policy |
| --- | --- | --- |
| `Stream.toList()`, Java 16+ | Không sửa được | Java 17 cho phép null |
| `Collectors.toList()` | **Không cam kết** mutability/type | Không dùng làm validator |
| `Collectors.toUnmodifiableList()` | Không sửa được | Từ chối null |
| `collectingAndThen(toList(),List::copyOf)` | Không sửa được | Từ chối null ở finisher |
| `toCollection(ArrayList::new)` | Mutable ArrayList | ArrayList nhận null |
| `Collections.unmodifiableList(backing)` | Unmodifiable **view** | Backing thay thì view cũng đổi |
| `List.copyOf(source)` | Unmodifiable snapshot cấu trúc | Từ chối null |

**`List.copyOf` và `Map.copyOf` chỉ bất biến nông:** nếu một value là `MutableOrder`, người giữ tham chiếu khác vẫn có thể thay nội dung của nó. Dùng record với `String`, `BigDecimal`, `Instant`, defensive copy cho collection lồng nhau nếu cần deep immutability.

Nếu chỉ muốn list read-only và không cần logic hoàn thiện, dùng `Stream.toList()` thường rõ hơn. Dùng `collectingAndThen` khi cần thêm sort, validation, summary hoặc DTO cuối.
## 6. Hoàn thiện danh sách đã sắp xếp

```java
List<String> sortedIds = ids.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        values -> {
            values.sort(Comparator.naturalOrder());
            return List.copyOf(values);
        }
    ));
```

Finisher có thể sửa **working accumulator** trước khi trả immutable result. Nếu cần sort từng record theo amount, hãy có comparator ổn định và tie-break ID/revision để kết quả tái lập. Không dựa vào thứ tự ngẫu nhiên của `HashMap` hoặc completion order của worker.

### Top-K không nên luôn gom và sort toàn bộ

```java
List<Order> top3 = orders.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        all -> {
            all.sort(byAmountDescending);
            return List.copyOf(
                all.subList(0, Math.min(3, all.size()))
            );
        }
    ));
```

Đây là snippet theo ngữ cảnh. Nó giữ N records, sort O(N log N), rồi lấy T=3. Nếu N rất lớn và T nhỏ, bounded heap O(N log T) thời gian/O(T) bộ nhớ thường tốt hơn. Finisher là **vị trí chuyển đổi kết quả**, không phải lời hứa tối ưu thuật toán.

## 7. Validation sau khi thu thập

```java
record BatchResult(List<String> ids, long count) {}

BatchResult report = ids.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        list -> {
            Set<String> unique = new HashSet<>(list);
            if (unique.size() != list.size()) {
                throw new IllegalStateException(
                    "Duplicate business IDs");
            }
            return new BatchResult(
                List.copyOf(list), list.size()
            );
        }
    ));
```

Cần import `Set` và `HashSet`. Trong phạm vi hữu hạn, kiểm uniqueness tại finisher có thể hợp lý, nhưng dựng Set sẽ tốn O(D) state. Với dữ liệu không giới hạn hoặc nhiều partition, một Set RAM không đủ giải quyết replay/dedup bền.

| Kiểm tra | Vị trí nên dùng |
| --- | --- |
| Parse amount/region một record | `map` sang typed validation decision trước collect |
| Sort/copy result | Finisher của list |
| Average count/sum của một group | Finisher của downstream group |
| Đủ expected groups, tổng count/amount | Finisher ngoài grouping hoặc validation stage |
| Có đủ source partitions/offsets | Source manifest/barrier ngoài collector |
| Sink commit/ack nguồn | Transaction/checkpoint protocol ngoài collector |
| Gửi email/webhook | Durable outbox/worker riêng |

Nếu finisher ném exception vì invariant sai, terminal collect thất bại. **Side effect đã thực hiện ở `map`, `peek` hoặc collector không tự rollback.** Hãy giữ biến đổi/finisher thuần và tách ghi bền sang giai đoạn sau.

## 8. Kết hợp `mapping`, `groupingBy` và `collectingAndThen`

Bài toán: nhóm order theo region, mỗi nhóm có danh sách ID đã sort và không thể sửa.

```java
Map<String, List<String>> idsByRegion =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.collectingAndThen(
                Collectors.mapping(
                    Order::orderId,
                    Collectors.toCollection(ArrayList::new)
                ),
                ids -> {
                    ids.sort(Comparator.naturalOrder());
                    return List.copyOf(ids);
                }
            )
        ));
```

Cơ chế:

1. `groupingBy` phân nhóm theo khóa.
2. `mapping` chuyển mỗi `Order` thành ID.
3. `toCollection` giữ danh sách tạm cho một nhóm.
4. **Finisher bên trong** sort và tạo danh sách unmodifiable **cho từng nhóm**.

Map bên ngoài vẫn không được đảm bảo unmodifiable. Muốn đóng băng cấu trúc ngoài:

```java
Map<String, List<String>> immutable =
    orders.stream()
        .collect(Collectors.collectingAndThen(
            Collectors.groupingBy(
                Order::region,
                Collectors.collectingAndThen(
                    Collectors.mapping(
                        Order::orderId,
                        Collectors.toCollection(ArrayList::new)
                    ),
                    ids -> {
                        ids.sort(Comparator.naturalOrder());
                        return List.copyOf(ids);
                    }
                )
            ),
            Map::copyOf
        ));
```

**Finisher bên trong** chạy theo từng group; **finisher bên ngoài** chạy trên map đã hoàn thiện. `Map.copyOf` không cam kết iteration order, nên muốn xuất CSV có thứ tự thì sort entries trước khi in.

## 9. Một group vắng mặt không được tự tạo

Một sai lầm phổ biến là viết `if(count==0) throw` trong finisher từng group rồi tin rằng nó sẽ phát hiện group thiếu. `groupingBy` chỉ tạo key khi có phần tử thuộc key. Nếu group HN/VND bắt buộc nhưng không có input, **không có finisher nào được gọi cho key ấy**.

```mermaid
flowchart TD
    I["N records"] --> G["groupingBy key"]
    G --> A["Group A accumulator"]
    G --> B["Group B accumulator"]
    A --> FA["Finisher A"]
    B --> FB["Finisher B"]
    FA --> M["Map of finished groups"]
    FB --> M
    M --> V["Outer finisher with expected manifest"]
```

Để kiểm tra **đủ group**, cần `expectedKeys` hoặc manifest ở finisher ngoài hoặc bước đối soát. Để kiểm tra `sum,count,average` trong một group, finisher bên trong là đúng phạm vi.

### Map copy không phải deep freeze

`Map.copyOf(map)` khóa cấu trúc map nhưng không làm `List<MutableOrder>` hay `MutableSummary` trong value trở thành bất biến. Nếu cần snapshot sâu, hãy hoàn thiện **từng value** trước, rồi hoàn thiện **map ngoài**.

## 10. `partitioningBy` có nhánh rỗng

`partitioningBy(predicate,downstream)` tạo hai nhánh Boolean trong kết quả, kể cả khi một nhánh không có phần tử.

```java
Map<Boolean, List<Integer>> result =
    Stream.of(2, 4, 6)
        .collect(Collectors.partitioningBy(
            n -> n % 2 == 0,
            Collectors.collectingAndThen(
                Collectors.toList(), List::copyOf
            )
        ));
// true=[2,4,6], false=[].
```

Nếu dùng `maxBy` + `Optional::orElseThrow` trong downstream của `partitioningBy`, nhánh trống có thể làm finisher ném. Điều đó chỉ hợp lý nếu business contract bắt cả hai nhánh không rỗng. Khác biệt cần nhớ: **`groupingBy` không tạo group cho khóa vắng mặt, còn `partitioningBy` tạo cả hai nhánh**.

## 11. Hoàn thiện `Optional` sau `maxBy`

```java
String biggestId = orders.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.maxBy(
            Comparator.comparing(Order::amount)
        ),
        max -> max.map(Order::orderId)
            .orElse("NONE")
    ));
```

`maxBy` cho `Optional<Order>`; finisher chuyển sang `String` theo empty policy. Nếu stream rỗng có ý nghĩa, dùng `Optional<String>` hoặc một typed result có reason. Nếu luôn phải có winner, `orElseThrow` có thể hợp lệ nhưng phải có test đầu vào rỗng.

Với hai order cùng amount, comparator chỉ theo amount có thể chưa định nghĩa winner tái lập. Thêm tie-break theo ID/revision:

```java
Comparator<Order> ranking =
    Comparator.comparing(Order::amount)
        .thenComparing(Order::orderId);
```

Theo comparator này, `maxBy` chọn ID lớn hơn khi amount bằng nhau. Nếu nghiệp vụ muốn ưu tiên ID nhỏ hơn, định nghĩa comparator theo ý đó.

## 12. Count, sum rồi average ở finisher

Tính average chính xác cần giữ `(sum,count)`, không lấy average của các worker rồi chia đều.

```text
worker A: count=100, sum=1000, avg=10
worker B: count=1,   sum=100,  avg=100
```

\[
\operatorname{avg}=\frac{1000+100}{100+1}
=\frac{1100}{101}\approx 10.89.
\]

Trung bình các average `(10+100)/2=55` là sai.

```java
record Summary(long count, BigDecimal sum, BigDecimal avg) {}

static final class Acc {
    long count;
    BigDecimal sum = new BigDecimal("0.00");

    void add(BigDecimal amount) {
        count = Math.addExact(count, 1L);
        sum = sum.add(amount);
    }

    Acc combine(Acc other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Summary freeze() {
        if (count == 0) {
            throw new IllegalStateException("Empty group");
        }
        return new Summary(
            count, sum,
            sum.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP
            )
        );
    }
}
```

Snippet cần import `BigDecimal`, `RoundingMode` và nằm trong class. Scale 2 và `HALF_UP` là policy minh họa; dữ liệu tài chính thật cần quy tắc rounding/precision và currency version cụ thể.

```java
Collector<BigDecimal, ?, Summary> collector =
    Collectors.collectingAndThen(
        Collector.of(
            Acc::new,
            Acc::add,
            Acc::combine
        ),
        Acc::freeze
    );
```

`Collector.of` ba tham số có identity finish ở accumulator; `collectingAndThen` tạo result `Summary` với finisher mới. Nếu input rỗng, `freeze` trên đây ném theo policy; hãy dùng empty summary hoặc Optional nếu rỗng hợp lệ.
## 13. Java 17: ví dụ tổng hợp, finisher và đối soát

Ví dụ chạy độc lập, không cần DB/broker: **5 dòng customer reference** (một c1/RETAIL lặp giống hệt) thành **4 khách hàng unique**; **11 dòng orders** có một replay o02, một CANCELLED, một PAID không tìm thấy customer c9, còn **8 đơn hàng được nhận** vào **4 groups** theo `(region,currency,segment)`.

Một collector dùng `MutableSummary` và finisher để xuất `Summary(count,sum,average)`; collector khác dùng `mapping` để sắp xếp và đóng băng danh sách order ID từng group; finisher ngoài đóng băng toàn Map. Các bất biến được đối chiếu với `Collectors.counting()` và tổng tiền theo currency.

**Giới hạn:** chương trình chỉ xử lý một batch trong RAM. Đây không phải kiểm chứng durability hay exactly-once xuyên crash. Các phần sau tách riêng sink/transaction/checkpoint.

Lưu `CollectingAndThenDemo.java` và dùng Java 17+.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectingAndThenDemo {
    record Customer(String customerId, String segment) {
        Customer {
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            segment = Objects.requireNonNull(
                segment, "segment").strip()
                .toUpperCase(Locale.ROOT);
            if (!customerId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("RETAIL", "VIP").contains(segment)) {
                throw new IllegalArgumentException(
                    "Invalid customer");
            }
        }
    }

    record Order(
        String orderId,
        String customerId,
        String region,
        String currency,
        BigDecimal amount,
        String status
    ) {
        Order {
            orderId = Objects.requireNonNull(
                orderId, "orderId").strip();
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            status = Objects.requireNonNull(
                status, "status").strip()
                .toUpperCase(Locale.ROOT);
            if (!orderId.matches("[a-z0-9-]{1,32}")
                    || !customerId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("HCM", "HN").contains(region)
                    || !Set.of("VND", "USD").contains(currency)
                    || amount.signum() < 0
                    || !Set.of("PAID", "CANCELLED")
                        .contains(status)) {
                throw new IllegalArgumentException(
                    "Invalid order");
            }
        }
    }

    record GroupKey(
        String region, String currency, String segment
    ) {}

    record Enriched(Order order, Customer customer) {
        GroupKey key() {
            return new GroupKey(
                order.region(),
                order.currency(),
                customer.segment()
            );
        }
    }

    record Summary(
        long count, BigDecimal sum, BigDecimal average
    ) {
        Summary {
            if (count < 1) {
                throw new IllegalArgumentException(
                    "Summary needs nonempty group");
            }
            Objects.requireNonNull(sum, "sum");
            Objects.requireNonNull(average, "average");
        }
    }

    static final class MutableSummary {
        private long count;
        private BigDecimal sum = new BigDecimal("0.00");

        void add(Enriched row) {
            count = Math.addExact(count, 1L);
            sum = sum.add(row.order().amount());
        }

        MutableSummary combine(MutableSummary other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }

        Summary freeze() {
            if (count == 0) {
                throw new IllegalStateException(
                    "Empty group cannot create Summary");
            }
            BigDecimal average = sum.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP
            );
            return new Summary(count, sum, average);
        }
    }

    record ReferenceIndex(
        Map<String, Customer> byId,
        int duplicateEquivalent
    ) {}

    static ReferenceIndex buildIndex(
        List<Customer> referenceRows
    ) {
        Map<String, Customer> byId = new HashMap<>();
        int duplicates = 0;
        for (Customer customer : referenceRows) {
            Customer previous = byId.putIfAbsent(
                customer.customerId(), customer);
            if (previous != null) {
                if (!previous.equals(customer)) {
                    throw new IllegalStateException(
                        "Conflicting reference: "
                        + customer.customerId());
                }
                duplicates++;
            }
        }
        return new ReferenceIndex(
            Map.copyOf(byId), duplicates);
    }

    static Order order(
        String id, String customerId, String region,
        String currency, String amount, String status
    ) {
        return new Order(
            id, customerId, region, currency,
            new BigDecimal(amount), status);
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void expectUnsupported(
        Runnable action, String message
    ) {
        try {
            action.run();
        } catch (UnsupportedOperationException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Customer> referenceRows = List.of(
            new Customer("c1", "RETAIL"),
            new Customer("c2", "VIP"),
            new Customer("c3", "RETAIL"),
            new Customer("c4", "VIP"),
            new Customer("c1", "RETAIL")
        );
        ReferenceIndex reference =
            buildIndex(referenceRows);
        check(referenceRows.size() == 5
                && reference.byId().size() == 4
                && reference.duplicateEquivalent() == 1,
            "Reference index mismatch");

        List<Order> input = List.of(
            order("o01", "c1", "HCM", "VND",
                "100.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID"),
            order("o03", "c1", " hcm ", "VND",
                "50.00", "PAID"),
            order("o04", "c3", "HN", "VND",
                "70.00", "PAID"),
            order("o05", "c4", "HCM", "USD",
                "10.00", "PAID"),
            order("o06", "c2", "HCM", "VND",
                "20.00", "CANCELLED"),
            order("o07", "c9", "HCM", "VND",
                "30.00", "PAID"),
            order("o08", "c2", "HCM", "VND",
                "80.00", "PAID"),
            order("o09", "c3", "HN", "VND",
                "20.00", "PAID"),
            order("o10", "c4", "HCM", "USD",
                "5.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID")
        );

        // Sau đây phân loại rồi chạy collectingAndThen.
        Map<String, Order> seen = new HashMap<>();
        List<Enriched> accepted = new ArrayList<>();
        int replay = 0;
        int rejected = 0;
        int missingReference = 0;

        for (Order order : input) {
            Order old = seen.putIfAbsent(
                order.orderId(), order);
            if (old != null) {
                if (!old.equals(order)) {
                    throw new IllegalStateException(
                        "Conflicting order ID: "
                        + order.orderId());
                }
                replay++;
                continue;
            }

            if (order.status().equals("CANCELLED")) {
                rejected++;
                continue;
            }

            Customer customer =
                reference.byId().get(order.customerId());
            if (customer == null) {
                missingReference++;
                continue;
            }

            accepted.add(new Enriched(order, customer));
        }

        check(input.size() == 11
                && seen.size() == 10
                && replay == 1
                && rejected == 1
                && missingReference == 1
                && accepted.size() == 8,
            "Input classification mismatch");

        // Accumulator mutable, kết quả Summary immutable.
        Collector<Enriched, ?, Summary> summaryCollector =
            Collectors.collectingAndThen(
                Collector.of(
                    MutableSummary::new,
                    MutableSummary::add,
                    MutableSummary::combine
                ),
                MutableSummary::freeze
            );

        // Inner finisher theo group, outer finisher trên map.
        Map<GroupKey, Summary> summaries =
            accepted.stream().collect(
                Collectors.collectingAndThen(
                    Collectors.groupingBy(
                        Enriched::key, summaryCollector
                    ),
                    Map::copyOf
                )
            );
        check(summaries.size() == 4, "Wrong group count");

        // mapping Order -> ID, sort và freeze từng group.
        Collector<Enriched, ?, List<String>> idsCollector =
            Collectors.collectingAndThen(
                Collectors.mapping(
                    (Enriched row) ->
                        row.order().orderId(),
                    Collectors.toCollection(ArrayList::new)
                ),
                ids -> {
                    ids.sort(Comparator.naturalOrder());
                    return List.copyOf(ids);
                }
            );

        Map<GroupKey, List<String>> idsByGroup =
            accepted.stream().collect(
                Collectors.collectingAndThen(
                    Collectors.groupingBy(
                        Enriched::key, idsCollector
                    ),
                    Map::copyOf
                )
            );
        check(idsByGroup.size() == 4
                && idsByGroup.get(
                    new GroupKey("HCM", "VND", "VIP")
                ).equals(List.of("o02", "o08")),
            "Sorted IDs mismatch");

        expectUnsupported(
            () -> summaries.clear(),
            "Outer Map must reject mutation");
        expectUnsupported(
            () -> idsByGroup.get(
                new GroupKey("HCM", "VND", "VIP")
            ).add("o99"),
            "Inner List must reject mutation");

        // Oracle đếm độc lập bằng groupingBy/counting.
        Map<GroupKey, Long> countOracle =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    Enriched::key, Collectors.counting()
                ));

        long counted = 0L;
        Map<String, BigDecimal> moneyByCurrency =
            new HashMap<>();

        for (var entry : summaries.entrySet()) {
            GroupKey key = entry.getKey();
            Summary summary = entry.getValue();
            check(Objects.equals(
                    countOracle.get(key), summary.count()),
                "Map and count oracle disagree");
            counted = Math.addExact(counted, summary.count());
            moneyByCurrency.merge(
                key.currency(),
                summary.sum(),
                BigDecimal::add
            );
        }

        check(counted == accepted.size(),
            "Lost or duplicated group contributions");
        check(moneyByCurrency.get("VND").compareTo(
                new BigDecimal("520.00")) == 0
                && moneyByCurrency.get("USD").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Currency totals disagree");

        // Finisher TOÀN CỤC, sort N trước khi lấy top-3.
        List<String> top3 =
            accepted.stream().collect(
                Collectors.collectingAndThen(
                    Collectors.toCollection(ArrayList::new),
                    rows -> {
                        rows.sort(
                            Comparator.comparing(
                                (Enriched row) ->
                                    row.order().amount()
                            ).reversed()
                            .thenComparing(
                                row -> row.order().orderId()
                            )
                        );
                        return rows.stream()
                            .limit(3)
                            .map(row -> row.order().orderId())
                            .toList();
                    }
                )
            );
        check(top3.equals(List.of("o02", "o01", "o08")),
            "Wrong top3");

        // Finisher xử lý Optional khi collection rỗng.
        String largest = accepted.stream()
            .collect(Collectors.collectingAndThen(
                Collectors.maxBy(
                    Comparator.comparing(
                        (Enriched row) -> row.order().amount()
                    )
                ),
                maybe -> maybe
                    .map(row -> row.order().orderId())
                    .orElse("NONE")
            ));
        check(largest.equals("o02"), "Wrong largest");

        List<GroupKey> orderedKeys =
            new ArrayList<>(summaries.keySet());
        orderedKeys.sort(
            Comparator.comparing(GroupKey::region)
                .thenComparing(GroupKey::currency)
                .thenComparing(GroupKey::segment)
        );

        System.out.println(
            "References=5 unique=4 duplicateEquivalent=1");
        System.out.println(
            "Input=11 unique=10 replay=1 rejected=1 missing=1");
        System.out.println("Accepted=8 groups=4");

        for (GroupKey key : orderedKeys) {
            Summary s = summaries.get(key);
            System.out.println(
                key.region() + "/" + key.currency()
                + "/" + key.segment()
                + " count=" + s.count()
                + " sum=" + s.sum()
                + " avg=" + s.average()
                + " ids=" + idsByGroup.get(key)
            );
        }

        System.out.println("VND=520.00 USD=15.00");
        System.out.println(
            "Top3=" + top3 + " largest=" + largest);
        System.out.println(
            "Immutable nested output: PASS");
        System.out.println(
            "Collectors counting reconciliation: PASS");
        System.out.println("Validation: PASS");
    }
}
```

Kết quả dự kiến:

```text
References=5 unique=4 duplicateEquivalent=1
Input=11 unique=10 replay=1 rejected=1 missing=1
Accepted=8 groups=4
HCM/USD/VIP count=2 sum=15.00 avg=7.50 ids=[o05, o10]
HCM/VND/RETAIL count=2 sum=150.00 avg=75.00 ids=[o01, o03]
HCM/VND/VIP count=2 sum=280.00 avg=140.00 ids=[o02, o08]
HN/VND/RETAIL count=2 sum=90.00 avg=45.00 ids=[o04, o09]
VND=520.00 USD=15.00
Top3=[o02, o01, o08] largest=o02
Immutable nested output: PASS
Collectors counting reconciliation: PASS
Validation: PASS
```

### 13.1. Phạm vi các finisher trong demo

- `summaryCollector` tạo một `Summary` sau khi mọi `Enriched` thuộc **một group** đã được tích lũy và combine.
- `idsCollector` tạo một `List<String>` đã sort, unmodifiable, **cho từng group**.
- Finisher `Map::copyOf` bên ngoài nhận **Map hoàn chỉnh**, không chạy mỗi phần tử.
- Collector top-3 sort **toàn bộ tám accepted records**, vì vậy không tiết kiệm bộ nhớ bằng heap.
- `maxBy` tạo `Optional<Enriched>`, finisher chuyển sang ID hoặc giá trị `"NONE"` theo chính sách.

### 13.2. Vì sao demo vẫn cần dedup trước collector?

Nếu order `o02` replay được đưa vào collector hai lần, finisher vẫn hoạt động đúng **về kỹ thuật** nhưng doanh thu sẽ bị cộng thêm 200 VND. Bài toán dedup phải giải theo logical ID và conflict policy **trước khi tổng hợp**, kể cả khi source gửi lại bản giống hệt.

### 13.3. Vì sao Map không được in trực tiếp?

`Map.copyOf` không bảo đảm thứ tự keys. Mã tạo `orderedKeys` và sort bằng comparator `region/currency/segment`, cho output tái lập. Nếu nguồn là unordered/parallel, không dùng order ngẫu nhiên để giải quyết revision hay chọn winner.

### 13.4. Vì sao số tiền có hai đơn vị riêng?

Tám accepted orders có:

\[
\mathrm{VND}=150+280+90=520,\qquad
\mathrm{USD}=15.
\]

Không cộng 520 VND và 15 USD thành “535 tiền” không có currency. Average được tính **trong từng group** từ count/sum, không lấy average của các nhóm rồi chia đều.

### 13.5. Demo có đảm bảo output bền không?

Không. `Map.copyOf` và `Summary` chỉ là giá trị trong RAM. Nếu process chết trước sink commit, dữ liệu có thể mất. Nếu source ack trước commit, replay có thể không khôi phục đủ. Bước publication phải được thiết kế riêng.
## 14. Khi nào nên dùng collectingAndThen, khi nào không?

Không nên biến `collectingAndThen` thành giải pháp mặc định cho mọi terminal operation.

| Mục tiêu | Lựa chọn thường rõ nghĩa hơn |
| --- | --- |
| Chỉ cần list unmodifiable, Java 17 cho phép null | `Stream.toList()` |
| Cần list unmodifiable và không có null | `Collectors.toUnmodifiableList()` |
| Cần mutable ArrayList | `Collectors.toCollection(ArrayList::new)` |
| Cần sort và đóng băng sau collect | `collectingAndThen(toCollection(...),sortAndCopy)` |
| Chỉ cần count theo key | `groupingBy(key,counting())` |
| Chỉ cần sum theo key | `groupingBy(key,reducing(...))` |
| Cần count/sum/average DTO cuối | Accumulator `(count,sum)` + finisher |
| Cần map kết quả không thể sửa | `collectingAndThen(groupingBy(...),Map::copyOf)` |
| Cần max với chính sách empty | `collectingAndThen(maxBy(...),resolveOptional)` |
| Cần chọn top-T từ N rất lớn | Bounded heap thay vì full-sort N trong finisher |
| Cần chặn dữ liệu sai riêng từng record | Typed validation trước collect |
| Cần ghi file/DB và ack nguồn | Giao thức sink/checkpoint riêng |
| Cần giữ keyed state xuyên nhiều batch | State store/engine streaming, không chỉ collector |

Finisher hữu ích nhất khi **kết quả thu thập cần một chuyển đổi cuối có ý nghĩa nghiệp vụ**: freeze, validate, tính một đại lượng phụ thuộc toàn nhóm, gắn metadata hoặc đổi kiểu kết quả. Một phép `map` thuần cho mỗi phần tử vẫn nên nằm ở intermediate stage.

### `Collectors.teeing` là một lựa chọn khác

Trên Java 12+, `Collectors.teeing(downstream1,downstream2,merger)` cho phép thu hai đại lượng rồi hợp nhất kết quả, ví dụ count và sum. Nếu `merger` đã trả đúng DTO cuối, không nhất thiết phải bọc thêm `collectingAndThen`. Dùng cái nào làm code dễ đọc và kiểm chứng hơn.

```java
record CountAndSum(long count, BigDecimal sum) {}

CountAndSum result = amounts.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.reducing(
            BigDecimal.ZERO,
            BigDecimal::add
        ),
        CountAndSum::new
    ));
```

Đây là snippet theo ngữ cảnh; `amounts` là `Stream/Collection<BigDecimal>` thích hợp, import cần thiết. Nếu cần kiểm tra count/sum và tính average sau đó, có thể dùng `collectingAndThen(teeing(...),finishSummary)`, nhưng đừng thêm wrapper vô ích.

## 15. Null, empty, order và ownership

### Null policy thay đổi tại finisher

```java
List<String> withNull =
    Stream.<String>of("HCM", null, "HN")
        .collect(Collectors.collectingAndThen(
            Collectors.toCollection(ArrayList::new),
            List::copyOf
        ));
// List.copyOf ném NullPointerException.
```

Accumulator `ArrayList` nhận null, nhưng finisher `List.copyOf` từ chối. **Đây là behavior của List.copyOf, không phải một phép kiểm tra chất lượng dữ liệu đầy đủ.** Nếu region bắt buộc, hãy validate trước grouping, gắn reason và source position; đừng để record sai gây NPE mơ hồ ở cuối job.

### Empty scope có thể hợp lệ

```java
List<String> empty = Stream.<String>empty()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf
    ));
// []
```

Nhưng `collectingAndThen(maxBy(...),Optional::orElseThrow)` có thể ném khi rỗng. Phân biệt **source snapshot thực sự rỗng** với **đọc nguồn lỗi nên không fetch được event**. Cả hai có thể tạo danh sách rỗng trong RAM nhưng không có cùng ý nghĩa nghiệp vụ.

### Thứ tự

`List.copyOf` giữ encounter order của danh sách đầu vào. `Map.copyOf` **không bảo đảm** thứ tự iteration. `groupingBy` có thể dùng map không có thứ tự xác định theo contract. Muốn báo cáo có thứ tự, sort entries/rows bằng comparator có tie-break.

### Quyền sở hữu

Không trả direct reference tới mutable accumulator cho consumer khác rồi tự xem nó đã frozen. Nếu cần đưa qua nhiều thread, dùng immutable DTO, defensive copy và cơ chế publication/happens-before hợp lệ. `Map.copyOf` không tự tạo memory barrier cho các object mutable được thay đổi đồng thời.

## 16. Parallel streams và finisher có side effect

Trong `parallelStream`, framework có thể tạo nhiều accumulators, gọi combiner rồi áp finisher lên accumulation result cuối của collector tương ứng. **Số lần gọi supplier và combiner không cố định**; việc giả định chúng gọi đúng một lần là nguy hiểm.

### Các yêu cầu của accumulator và combiner

- Supplier trả state mới, không dùng `static MutableSummary` chung cho mọi task.
- Accumulator cập nhật đúng state được giao; không sửa source đang traverse.
- Combiner hợp nhất hai partials theo phép toán kết hợp, có identity phù hợp.
- Không dùng side effect ngoại vi trong `combiner` hoặc `finisher`.
- Finisher tạo result đúng, không phụ thuộc clock, random hoặc order không có cam kết.
- Không tự khai báo `CONCURRENT` khi state không thread-safe.

```java
// PHẢN VÍ DỤ: side effect không có retry/idempotency.
List<ReportRow> rows = stream.collect(
    Collectors.collectingAndThen(
        Collectors.toList(),
        list -> {
            webhookClient.send(list);
            return list;
        }
    )
);
```

Đây chỉ là snippet minh họa. Nếu webhook đã nhận nhưng phản hồi mất, collector có thể ném dù side effect đã xảy ra. Chạy lại job có thể gửi trùng. **Cách ly gửi thông báo ra durable outbox/worker riêng**; để finisher thuần tạo một giá trị dễ kiểm thử.

### Song song không tự đúng cho số thực

`BigDecimal.add` phù hợp để cộng decimal cùng currency khi có rule nhất quán. `double` có thể tạo khác biệt rounding theo merge tree. Average phải từ `sum/count`, không từ average partial đã làm tròn. Nếu có correction/retraction, cần protocol state/version ngoài collector.

## 17. Batch: hoàn thiện rồi mới stage và commit

Một batch hữu hạn có thể sử dụng collector để tạo snapshot theo phạm vi chunk:

```mermaid
flowchart TD
    I["Input snapshot/manifest"] --> P["Parse, normalize, validate"]
    P --> D["Dedup, lookup reference"]
    D --> C["Collect grouping/summaries"]
    C --> F["collectingAndThen: validate/freeze DTO"]
    F --> G{"Count, amount, identity, version PASS?"}
    G -->|No| Q["Quarantine / fail scope"]
    G -->|Yes| S["Stage output parts"]
    S --> K["Commit sink / manifest version"]
    K --> O["PUBLISHED"]
```

**Finisher không phải transaction.** Nếu JVM chết sau khi `collectingAndThen` trả result nhưng trước `sink.commit`, output trong RAM mất. Nếu source đã được ack sớm, hệ thống có thể không replay event. Vì thế phải lưu state/decision và ack theo đúng giao thức sink/source.

### Atomic publication có thể cần manifest

Nếu báo cáo gồm 20 output parts, consumer không nên quét staging và đọc 19 part rồi coi đó là kết quả cuối. Dùng final manifest/transaction marker sau khi mọi part và checksum đạt validation. Nếu finisher của một chunk thành công, điều đó chưa chứng minh toàn bộ batch đã publish.

### Giới hạn bộ nhớ

Nếu mỗi group chứa hàng triệu IDs để sort rồi freeze, finisher có thể là nơi phát sinh peak heap lớn. Có thể dùng:

- Chunk và spill partials ra disk.
- Preaggregate `(count,sum)` thay vì giữ full List khi chỉ cần số.
- External sort/merge cho output cần thứ tự.
- Bounded heap cho top-K nhỏ.
- Quota cho `group_key_count`, bytes và oldest pending range.
- Backpressure/rejection rõ khi không đủ RAM/disk.

## 18. Streaming: finisher không quản lý watermark

Một pipeline streaming liên tục không có điểm kết thúc chung. Không thể gọi `collectingAndThen(toList(),...)` trên một nguồn vô hạn mà mong có toàn bộ list hữu hạn.

Hãy giới hạn scope: **micro-batch**, **checkpoint epoch**, hoặc **event-time window** đã có trigger.

```text
(source, partition, offset)
 → normalize/validate
 → dedup by event ID/revision
 → keyBy(region,currency,window)
 → update keyed count/sum state
 → trigger theo watermark
 → finalize snapshot version vN
 → sink upsert / checkpoint
```

### Window on-time chưa chắc là final historical result

Một cửa sổ `[10:00,10:05)` phát tổng `100`; sau đó late event hợp lệ làm tổng thành `120`. Có thể hoàn thiện snapshot v1=100 rồi v2=120, nhưng sink phải **upsert version 2** hoặc áp delta +20 đúng một lần. Nếu downstream cộng cả hai snapshot sẽ ra 220 — sai.

Finisher của một micro-batch không tự hiểu watermark/allowed lateness, TTL, replay horizon hay output version. Những trạng thái đó thuộc keyed/window state và source/sink protocol. Không dùng `takeWhile(eventTime<cutoff)` làm watermark khi event đến lệch thứ tự.

### Checkpoint không dựa trên List.size()

Ngay cả khi finisher trả đủ N records trong RAM, có thể còn offset chưa ghi bền. Không ack nguồn vượt lỗ hổng chưa giải quyết; giữ identity và quyết định durable/transaction để replay không nhân kết quả.

## 19. Phân tán: merge partials trước khi finalization

Trong hệ thống nhiều worker:

```text
Worker A -> (HCM,VND,count=2,sum=150)
Worker B -> (HCM,VND,count=3,sum=300)
Global   -> (HCM,VND,count=5,sum=450)
Finisher -> Summary(count=5,sum=450,avg=90)
```

Nếu local finisher chỉ giữ `avg` rồi bỏ count/sum, global không thể tính average đúng. Nếu local finisher giữ đủ `count,sum`, có thể thiết kế global merge bằng những trường đó rồi hoàn thiện lại.

**Tính kết hợp/giao hoán không đồng nghĩa idempotent.** Worker A retry và gửi lại cùng partial thì global cộng hai lần nếu không có logical partial identity. Dùng `(jobId,sourcePartition,range,epoch,ruleVersion)`, checkpoint và owner/fencing hoặc transaction thích hợp.

Một `parallelStream` trong một JVM không tự tạo network shuffle, distributed checkpoint hay exactly-once. Đừng gọi `Map.copyOf` hay immutable `Summary` là bằng chứng chống replay toàn cluster.

## 20. Lỗi và khôi phục tại từng ranh giới

| Nơi lỗi | Ví dụ | Quyết định an toàn |
| --- | --- | --- |
| Parse | Amount không parse được | FAILED_DATA / quarantine theo contract |
| Normalize | Region không hợp lệ | Reason rõ, không gán giá trị ngẫu nhiên |
| Reference lookup | DB timeout | Retry/budget, không coi là missing |
| Index | Cùng ID khác reference payload | Conflict/resolver version |
| Accumulator | Overflow count/invariant sai | Fail scope, không tạo summary giả |
| Combiner | Merge cùng partial hai lần | Phát hiện double count/idempotency |
| Finisher | `List.copyOf` gặp null | Validation per-record để tìm nguồn |
| Finisher | Average count=0 | Empty policy rõ |
| Finisher | Tổng không khớp | Chặn publication và đối soát |
| Sink | Ghi lỗi trước commit | Retry có giới hạn, giữ progress |
| Sink | Commit rồi mất response | COMMIT_UNKNOWN/reconcile/idempotent retry |
| Source ack | Ack trước sink commit | Nguy cơ mất đóng góp khi crash |
| Remote webhook | Timeout sau gửi | Outbox/retry với operation ID |
| Worker rebalance | Stale attempt còn gửi partial | Fencing/owner epoch |

Không bắt mọi exception từ collector rồi trả `List.of()` nếu empty result cũng là một trạng thái nghiệp vụ hợp lệ. Điều đó che mất lỗi và làm báo cáo thiếu dữ liệu nhưng nhìn như thành công.
## 21. Độ phức tạp theo N, K, D và T

Đặt:

- `N`: số accepted input records trong một phạm vi hữu hạn.
- `K`: số group keys.
- `N_g`: số phần tử thuộc một group `g`.
- `D`: số ID khác nhau cần kiểm uniqueness/dedup.
- `T`: số kết quả cần chọn top-T.
- `P`: số partial accumulators do parallel reduction tạo.
- `B`: byte thực tế của các result/payload được giữ trong bộ nhớ.

| Collector/finisher | Thời gian thường gặp | Bộ nhớ phụ |
| --- | --- | --- |
| `counting()` rồi format trong finisher | O(N), hoàn thiện O(1) | O(1) |
| `toList()` rồi `List.copyOf` | O(N) thu + O(N) copy cấu trúc khi cần | O(N) |
| `toCollection(ArrayList::new)` rồi sort/copy | O(N log N) sort | O(N) |
| `groupingBy(key,counting())` | Hash grouping O(N) kỳ vọng | O(K) |
| `groupingBy(key,summaryCollector)` | O(N) kỳ vọng nếu summary nhỏ/khóa | O(K) |
| Grouping danh sách rồi sort mỗi group | O(N + ΣN_g log N_g) | Có thể O(N) |
| Finisher ngoài `Map.copyOf` | Thêm O(K) theo cấu trúc | O(K) |
| `maxBy` rồi resolve Optional | O(N) | O(1) accumulator |
| Finisher kiểm uniqueness bằng `HashSet` | O(N) kỳ vọng | O(D) ngoài list |
| Heap top-T | O(N log T) | O(T), khác full-sort |

Các Big-O này giả định hash/comparator có chi phí hợp lý, không phải SLA latency. Khi `K≈N`, grouping ít giảm số dòng. Khi một hot group có hàng triệu IDs, sort/copy của chính group đó có thể tạo peak heap/GC đáng kể.

### Một collector gọn chưa chắc rẻ

```java
List<Order> result = orders.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        list -> {
            list.sort(orderComparator);
            return List.copyOf(list);
        }
    ));
```

Code ít dòng nhưng vẫn phải giữ và sắp toàn bộ N. Nếu chỉ cần tổng doanh thu thì nên dùng một collector aggregate nhỏ theo key; nếu chỉ cần top-10, dùng heap/partial selection phù hợp.

### Benchmark có ý nghĩa

Đo **sau khi terminal operation thực sự hoàn tất** trên cùng snapshot, cùng Java 17/JVM, warm-up và kiểm tra kết quả bằng oracle. So cả p95/p99, allocation, GC pause, peak heap, throughput, kích thước materialized output và số business contributions đã commit. Không benchmark mỗi bước dựng pipeline lazy rồi gọi đó là thời gian xử lý dữ liệu.

## 22. Quan sát hệ thống: finisher không phải chỉ số published

| Metric | Ý nghĩa |
| --- | --- |
| `raw_input_total` | Số record nguồn trong range/epoch |
| `accepted_contributions_total` | Số logical accepted events sau filter/dedup |
| `duplicate_replay_total` | Lượt raw record trùng, không tạo business effect mới |
| `duplicate_conflict_total` | Cùng identity khác payload/version |
| `reference_missing_total` | Không match trong reference snapshot đầy đủ |
| `reference_lookup_error_total` | Lookup thất bại vì hạ tầng |
| `collector_groups` | Số group keys K |
| `collector_accumulator_bytes` | Bộ nhớ accumulation state |
| `collector_finisher_duration_seconds` | Chi phí finalization |
| `collector_result_bytes` | Kích thước dữ liệu sau finisher |
| `group_size_p99` | Hot keys, sort/copy per group tốn kém |
| `collector_validation_failures_total{reason}` | Phân loại lỗi tại finisher |
| `sum_group_counts_gap` | Sai lệch giữa ΣgroupCount và accepted contributions |
| `amount_gap_by_currency` | Chênh lệch tổng tiền trước/sau aggregation |
| `parallel_combine_total` | Thông tin merge nếu được instrument |
| `sink_committed_unique_total` | Số logical contributions đã ghi bền |
| `source_checkpoint_lag` | Tiến độ nguồn chưa ack an toàn |
| `outbox_pending_total` | Nghĩa vụ gửi thông báo còn tồn |
| `watermark_lag_seconds` | Tiến độ event-time streaming |
| `manifest_publish_status` | STAGED/VALIDATED/PUBLISHED |

Một `groupingBy` có K groups có thể hoàn thiện K summaries; vì vậy **số finisher invocations không bằng số input records**. Mặt khác, một finisher có thể hoàn tất nhưng sink chưa commit. Không xem metric `collector_finished` như chứng cứ đã published.

Không dùng từng `orderId` hay `eventId` làm label time-series có cardinality cao; lưu ID chi tiết trong log/trace/audit với retention/quyền phù hợp.

## 23. Ma trận kiểm thử và fault injection

| Test | Thiết lập | Hợp đồng mong muốn |
| --- | --- | --- |
| Stream rỗng + List.copyOf | Không có phần tử | Kết quả rỗng unmodifiable |
| `counting()` + finisher | Input rỗng | 0, không âm thầm lỗi |
| `maxBy` + fallback | Input rỗng | Optional được xử lý đúng policy |
| Partition false rỗng | Mọi phần tử đều true | Không ném ngoài dự kiến |
| Group key không xuất hiện | Expected có key nhưng input không | Outer validation phát hiện thiếu |
| Classifier trả null | Region thiếu | Data validation trước collect |
| List chứa null | `List.copyOf` finisher | NPE, có kiểm soát dữ liệu upstream |
| Một group | N items cùng key | count=N, sum đúng |
| N group | Mỗi item key riêng | K=N, tài nguyên được đo |
| Mutable working accumulator | N phần tử | Final immutable DTO |
| `List.copyOf` output | Thử `add/set` | UnsupportedOperationException |
| Map ngoài unmodifiable | Thử `put/clear` | UnsupportedOperationException |
| Nested list unmodifiable | Thử `add` vào group list | UnsupportedOperationException |
| Mutable element | Thay object gốc | Nhận diện shallow immutability |
| Map iteration order | Hash input | Không dựa vào key order chưa sort |
| Sort tie-break | Hai amount bằng | Rank xác định theo comparator |
| Accumulator partial combine | Nhiều partial không trùng | count/sum merge đúng |
| Average từ partial | Count rất khác nhau | sum/count, không avg-of-avg |
| Parallel stream | N lớn, nhiều groups | Kết quả ngữ nghĩa bằng tuần tự |
| Finisher có side effect | Retry job | Test phát hiện nguy cơ duplicate, thiết kế lại |
| Duplicate event giống | Replay cùng ID/payload | Một business contribution |
| Duplicate event conflict | Cùng ID khác amount | FAIL hoặc resolver có version |
| Reference duplicate | c1/RETAIL lặp | Index giữ một, duplicate metric tăng |
| Reference conflict | c1/RETAIL và c1/VIP | Phát hiện, không ghi đè mù |
| Missing lookup | customer c9 không có | Unmatched theo policy |
| Reference timeout | DB lỗi khi tải snapshot | Không coi là missing |
| Cross-currency | USD và VND cùng region | Tách totals theo currency |
| Join one-to-many | Một order có ba matches | Fan-out count đúng, không nhân revenue sai |
| Snapshot v1/v2 | Late correction | Upsert/retraction, không cộng hai snapshots |
| Checkpoint mismatch | Source ack cao hơn durable sink | Bắt lỗi mất dữ liệu |
| Crash sau sink commit | Ack nguồn mất | Replay idempotent |
| Stale worker | Worker A gửi partial sau rebalance | Fencing ngăn áp trùng |
| Source rỗng do lỗi | Kết nối fail | Không coi batch rỗng thành công |
| Quota đầy | Một hot group rất lớn | Backpressure/spill/fail minh bạch |
| Characteristic inspection | Bọc collector IDENTITY_FINISH | Wrapper mất IDENTITY_FINISH |

### Bất biến đếm của ví dụ

Với 11 raw orders:

\[
11=8_{\mathrm{accepted}}+1_{\mathrm{rejected}}
+1_{\mathrm{missingRef}}+1_{\mathrm{replay}}.
\]

Với mỗi accepted order đóng góp **một lần cho một group**:

\[
\sum_{g\in G}\mathrm{count}(g)=8.
\]

Nếu `flatMap`, join one-to-many hoặc sliding windows, vế phải phải là **số contributions sau fan-out** chứ không nhất thiết bằng số input raw.

### Bất biến tiền tệ

\[
\sum_{g:\,\mathrm{currency}(g)=\mathrm{VND}}
\mathrm{sum}(g)=520.00,
\qquad
\sum_{g:\,\mathrm{currency}(g)=\mathrm{USD}}
\mathrm{sum}(g)=15.00.
\]

Không được gộp hai currency không có conversion policy. Nếu có correction, phải trừ/thay đóng góp cũ theo revision và event time trước khi đối soát.

### Bất biến nguồn/sink

Với một nguồn phân vùng, checkpoint không được vượt qua logical record chưa có effect/decision bền theo contract. Một collector đã hoàn thiện trong RAM không thể thay proof từ transaction/manifest; replay cùng logical identity không được nhân output đã commit.

## 24. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xem finisher là `map` mỗi record | Sai phạm vi/chi phí | Finisher nhận kết quả downstream |
| Nghĩ finisher trong grouping chạy một lần toàn job | Đặt validation sai cấp | Inner per-group, outer per-map |
| Nghĩ finisher chạy trên từng partial song song | Logic đếm sai | Tôn trọng reduction lifecycle |
| Bỏ qua combiner | Parallel count/sum sai | Phép merge associative, đúng identity |
| Giữ `IDENTITY_FINISH` sau wrapper | Hiểu sai contract | Nhận biết characteristic bị loại |
| Dùng static mutable accumulator | Lẫn state giữa runs/threads | Fresh supplier/ownership |
| Gửi HTTP/DB trong finisher | Retry gây duplicate, commit unknown | Tách sink/outbox/transaction |
| `List.copyOf` với null không validate | NPE cuối job không có reason | Per-record validation trước |
| Dùng `Map.copyOf` để deep-freeze value | Mutable elements vẫn đổi | Immutable DTO/defensive copy |
| Dựa vào Map iteration order | CSV không tái lập | Sort entries với tie-break |
| Sort N để lấy top-3 | RAM/time quá cao | Bounded heap/selection |
| Tính average từ local averages | Sai khi group sizes khác | Giữ sum/count rồi finish |
| Dùng maxBy orElseThrow khi empty hợp lệ | Lỗi không cần thiết | Optional/typed empty |
| Nghĩ missing group vẫn có finisher | Không phát hiện thiếu group | Expected set/outer validation |
| Trộn currency trong một key | Tổng tiền vô nghĩa | Composite key có currency |
| Giữ raw List khi chỉ cần count | OOM | Count/sum downstream collector |
| Catch mọi lỗi rồi trả empty List | Che mất lỗi | Fail/typed decision rõ |
| Local distinct đủ cho global | Duplicate xuyên partitions | Durable global key state |
| Retry partial rồi cộng lại | Nhân doanh thu | Logical partial ID/idempotency |
| Coi final DTO trong RAM là published | Crash mất result | Stage/commit/manifest |
| Đóng window sau lần on-time fire | Bỏ late correction | Watermark/allowed lateness/versions |

## 25. Bài tập vận dụng

Một hệ thống DATA_PROCESSING chạy Java 17 nhận order events từ 8 partitions. Mỗi record có:

```text
tenantId, orderId, revision, customerId, status,
region, currency, amount, eventTime,
sourcePartition, sourceOffset
```

Bảng customer reference có `(tenantId,customerId,segment,validFrom,referenceVersion)`. Pipeline chuẩn hóa → validate → dedup/revision resolver → reference join → grouping theo `(tenant,region,currency,5-minute-window)` → count/sum/average → validate/publish. Một số kết quả cần danh sách ID sắp xếp; số liệu cuối cần DTO không thể sửa và metadata snapshot.

Hãy thực hiện:

1. Viết chữ ký generic `collectingAndThen`, giải thích `T,A,R,RR` và khi nào finisher được gọi.
2. Viết sơ đồ supplier/accumulator/combiner/finisher trong sequential và parallel.
3. Viết collector thu ID vào `ArrayList`, sort rồi `List.copyOf`; kiểm tra `add` thất bại.
4. So collector đó với `Stream.toList` và `toUnmodifiableList`, bao gồm null policy.
5. Bọc `counting()` bằng finisher tạo `Metric(name,value)` bất biến.
6. Viết `groupingBy(region, collectingAndThen(mapping(orderId,toCollection(...)),sortAndCopy))`.
7. Bọc `groupingBy` bằng `Map::copyOf`; test cả map và value lists không sửa được.
8. Giải thích tại sao `Map.copyOf` không đảm bảo deep immutable snapshot khi value mutable.
9. Thiết kế accumulator `(count,sum)` và finisher average với `BigDecimal`/rounding policy.
10. Cho hai partial có sizes khác nhau, chứng minh average-of-averages sai.
11. Viết finisher cho `maxBy` xử lý empty và tie-break theo ID.
12. So hành vi `groupingBy` thiếu key với `partitioningBy` có nhánh rỗng.
13. Tạo `Report` record chứa source snapshot ID, rule version, groups và accepted count; validation toàn report ở finisher ngoài.
14. Chọn top-10 qua full-sort finisher và bounded heap; phân tích O(N log N) vs O(N log 10).
15. So output sequential và parallel với cùng snapshot; không dựa vào thứ tự task hoàn thành.
16. Kiểm tra characteristic `IDENTITY_FINISH` của `Collector.of` trước/sau khi bọc.
17. Phân biệt việc có thể đặt trong finisher (sort/validate/freeze) với việc không nên (HTTP/DB/ack).
18. Tạo `null` trong input rồi giải thích vì sao phải có error reason trước finisher.
19. Thiết kế policy khi group hot có hàng triệu IDs: quota, spill, partial aggregation, backpressure.
20. Chia input cho bốn worker, định nghĩa logical partial ID và cách chống double count sau retry.
21. Thiết kế cửa sổ event-time có late correction v1/v2; sink dùng upsert/retraction.
22. Đối soát raw → duplicate/rejected/missing → accepted → group contributions theo currency.
23. Thiết kế fault injection ở finisher, sink commit unknown, checkpoint và rebalance.
24. Đề xuất dashboard cho group count, finisher duration, peak heap, oldest gap, amount mismatch, replay và publish status.
25. Viết mười hai unit tests với expected outcomes cho empty/null/duplicate/parallel/mutability/average/recovery.
26. Viết một **decision record**: khi nào dùng `collectingAndThen`, khi nào collector sẵn có đủ, khi nào cần state store hoặc thuật toán ngoài bộ nhớ.

**Tiêu chí hoàn thành:** reviewer giải thích được collector tích lũy gì, finisher áp ở phạm vi nào, result có mutable hay không, phép tính count/sum/average có được đối soát, và vì sao collector hoàn tất chưa đủ để công bố kết quả bền.

## Ghi nhớ

**`Collectors.collectingAndThen(downstream,finisher)` thu bằng một collector đã có rồi hoàn thiện kết quả của collector ấy.** Finisher **không** xử lý từng phần tử như `map`. Bên trong `groupingBy` nó hoàn thiện **từng group**; bên ngoài `groupingBy` nó nhận **toàn map**.

Hãy giữ accumulation state mutable trong phạm vi sở hữu của collector, rồi xuất immutable DTO/list/map có chủ đích. `List.copyOf` và `Map.copyOf` hữu ích nhưng cần xét null, iteration order và shallow immutability. Khi tính trung bình, merge `sum/count` trước khi chia; khi chọn top-K, đừng sort toàn N nếu không cần.

Trong DATA_PROCESSING, collector giúp **hoàn thiện giá trị** chứ không thay thế source identity, reference version, watermark, checkpoint, idempotent sink hay transaction/manifest. **Đúng collector contract là một phần của pipeline đáng tin, không phải bằng chứng output đã được publish an toàn.**







