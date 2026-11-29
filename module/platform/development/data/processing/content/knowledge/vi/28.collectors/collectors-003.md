# Dùng toMap với quy tắc hợp nhất khóa trùng

Trong một pipeline Java xử lý dữ liệu thanh toán, hai bản ghi có thể mang cùng `(tenantId, orderId)` nhưng khác **revision**: bản đầu tạo đơn 100 VND, bản sau sửa thành 150 VND, và một delivery tiếp theo gửi lại bản sửa. Nếu dùng `Collectors.toMap(Order::key, Function.identity())` mà không nói rõ cách xử lý khóa trùng, chương trình sẽ **ném `IllegalStateException`** ngay khi gặp một khóa đã có. Nếu “sửa” bằng cách lấy tùy tiện bản đầu hoặc bản cuối theo thứ tự đến, hệ thống có thể **ghi lùi trạng thái**, sai doanh thu hoặc khác kết quả khi xử lý song song.

Trọng tâm của bài là **`Collectors.toMap` có merge function**: chọn khóa nghiệp vụ đúng, quyết định điều gì xảy ra khi một key có nhiều values, phân biệt **duplicate**, **revision mới**, **revision cũ** và **conflict**, đồng thời giữ kết quả **xác định, có thể đối soát và an toàn khi retry**.

Bài thuộc chương **Collector** của module **DATA_PROCESSING**. Kiến thức được áp dụng cho pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** bằng **Java 17, Collections và Stream API**, với các lưu ý riêng cho **batch, streaming, xử lý phân tán, state, cửa sổ thời gian, backpressure, lỗi và bảo đảm kết quả**.

## 1. Hiểu đúng bản chất của khóa trùng

Giả sử log có những thay đổi:

```text
tenant=T1, order=O1, revision=1, status=PAID, amount=100
tenant=T1, order=O1, revision=2, status=PAID, amount=150
tenant=T1, order=O1, revision=2, status=PAID, amount=150  (delivery lặp)
tenant=T2, order=O1, revision=1, status=PAID, amount=300
```

Nếu mục tiêu là **trạng thái hiện hành của từng đơn**:

```text
T1/O1 -> revision 2, PAID 150
T2/O1 -> revision 1, PAID 300
```

Nếu mục tiêu là **lịch sử tất cả thay đổi**, một `Map<OrderKey, Change>` chứa một value cho mỗi đơn **không đủ**, vì nó cố tình chỉ giữ một change. Phải chọn map key, value và ngữ nghĩa merge theo yêu cầu dữ liệu.

### 1.1. Phân biệt những hiện tượng cùng bị gọi là “trùng”

| Tình huống | Ví dụ | Bản chất | Quyết định đúng theo hợp đồng mẫu |
| --- | --- | --- | --- |
| **Duplicate delivery** | T1/O1/rev2/150 xuất hiện hai lần giống nhau | Cùng logical change gửi lặp | Chỉ một hiệu ứng, ghi nhận delivery lặp |
| **New revision** | Rev1/100 rồi rev2/150 | Thay đổi nghiệp vụ hợp lệ | Chọn revision mới cho latest state |
| **Stale revision** | Rev1 đến sau rev2 | Cũ về thứ tự nghiệp vụ | Không ghi lùi latest state |
| **Conflicting revision** | Hai bản rev2, một 150, một 999 | Cùng key và version nhưng payload khác | Dừng/cách ly conflict, không âm thầm chọn |
| **Cross-tenant same ID** | T1/O1 và T2/O1 | Hai đơn **khác nhau** | Key phải chứa tenantId |
| **Invalid input** | Amount âm hoặc timestamp sai | Sai hợp đồng trước khi merge | REJECTED có sourceRef và reason |
| **Multiple facts per group** | Nhiều đơn cùng ngày và tenant | Đóng góp hợp lệ của các đơn khác nhau | Cộng `count/sum`, **không** chọn một đơn |
| **Join 1–N** | Một fact khớp ba dimension rows | Cardinality do join tạo ra | Theo hợp đồng join, không tùy tiện “giữ bản cuối” |

**Không thể dùng một merge function cho mọi bảng.** Trên latest order state, “revision cao hơn thắng” có thể đúng; trên aggregate, “cộng tất cả giá trị hợp lệ” mới đúng; trên bản đồ cấu hình, “khóa trùng là lỗi” đôi khi là chính sách an toàn nhất.

### 1.2. Phải đặt đúng danh tính khóa

```java
record OrderKey(String tenantId, String orderId) {}
record RevisionKey(OrderKey key, int revision) {}
```

`OrderKey` dùng cho latest state. `RevisionKey` dùng khi cần xác minh **mỗi revision chỉ có một nội dung canonical**. Trong Java, `record` tự cung cấp `equals` và `hashCode` theo thành phần, nên phù hợp làm key khi các thành phần đã được chuẩn hóa và không bị mutate.

Nếu dùng `orderId` đơn độc, T1/O1 và T2/O1 sẽ va chạm dù là hai đơn khác nhau. Nếu dùng `(tenantId, orderId, sourceOffset)` cho latest state, cùng một đơn có thể thành nhiều keys, khiến không còn giải quyết revision đúng cách.

### 1.3. “Trùng key” không nhất thiết là “dữ liệu xấu”

Một stream biến đổi thành `Map<GroupKey, Stats>` có thể mong đợi **hàng triệu records cùng `GroupKey`** và phải merge bằng phép cộng. Ngược lại, khi biến danh sách cấu hình có key duy nhất thành map, **bất kỳ duplicate key nào** cũng có thể là bug cấu hình.

Trước khi viết `toMap`, hỏi:

1. Một key tượng trưng cho **đơn vị nghiệp vụ nào**?
2. Mỗi key có được phép có nhiều records không?
3. Nếu có, đó là **nhiều revisions, nhiều deliveries, hay nhiều đóng góp độc lập**?
4. Cần giữ **latest**, **first**, **sum**, **min/max**, **list**, hay **báo lỗi**?
5. Thứ tự đến có phải thứ tự nghiệp vụ được bảo đảm không?
6. Có cần xử lý song song, phân vùng và phát lại không?

## 2. Các overload của `Collectors.toMap`

Java 17 cung cấp các dạng phổ biến:

```java
// 1) Mặc định: duplicate key -> IllegalStateException.
Collectors.toMap(keyMapper, valueMapper)

// 2) Có merge function.
Collectors.toMap(keyMapper, valueMapper, mergeFunction)

// 3) Có merge function và nhà cung cấp loại Map.
Collectors.toMap(
    keyMapper, valueMapper, mergeFunction, mapSupplier)
```

### 2.1. Dạng hai đối số: dùng khi key thật sự duy nhất

```java
record Product(String code, int price) {}

Map<String, Integer> byCode = List.of(
    new Product("A", 100),
    new Product("B", 200)
).stream().collect(
    Collectors.toMap(Product::code, Product::price)
);
```

Đoạn code trên là minh họa cách dùng `toMap` khi `code` duy nhất. Nếu thêm một sản phẩm có `code="A"`, collector sẽ ném `IllegalStateException`. Đây là hành vi hữu ích khi business contract **cấm khóa trùng**, không phải lúc nào cũng cần “sửa” bằng cách thêm merge function.

Đoạn mã rút gọn dùng local record trong một phương thức Java 17, được khai báo **trước khi sử dụng**. Trong chương trình hoàn chỉnh, cũng có thể khai báo record ở cấp lớp như phần 7.

### 2.2. Dạng ba đối số: hợp nhất khi cùng key

```java
Map<String, Integer> merged = List.of(
    new Product("A", 100),
    new Product("A", 200),
    new Product("B", 50)
).stream().collect(
    Collectors.toMap(
        Product::code,
        Product::price,
        Integer::sum
    )
);

// merged: A=300, B=50
```

`Integer::sum` đúng **nếu** hai records là **hai đóng góp cần cộng**. Nó **sai** nếu record A/200 là **giá mới thay giá cũ**, vì cộng thành 300 không phản ánh phiên bản hiện hành.

### 2.3. Dạng bốn đối số: chọn kiểu Map rõ ràng

```java
Map<String, Integer> sorted = products.stream().collect(
    Collectors.toMap(
        Product::code,
        Product::price,
        Integer::sum,
        TreeMap::new
    )
);
```

`TreeMap::new` giúp kết quả duyệt theo thứ tự khóa khi keys có natural ordering nhất quán. Có thể dùng `LinkedHashMap::new` để giữ thứ tự duyệt trong trường hợp cần theo encounter order **và stream/collector thực sự duy trì hợp đồng đó**; không dùng giả định thứ tự của `HashMap` làm tie-break nghiệp vụ.

### 2.4. Merge function nhận gì?

Kiểu tham số merge:

```java
BinaryOperator<V> mergeFunction
```

Nó nhận **hai values** cùng key đang được gộp:

```java
(existingValue, incomingValue) -> mergedValue
```

Nhưng đừng suy rằng đối số thứ nhất **luôn là record đến sớm hơn** trong mọi chế độ: khi dùng stream song song, framework có thể gộp **hai map kết quả trung gian**. Cách gọi gộp phụ thuộc cây thực thi. Một merge function chỉ đúng nếu **hợp đồng của nó không dựa vào lịch scheduling** hoặc nếu bạn cố tình dùng một pipeline tuần tự có encounter order được bảo đảm và nêu rõ giới hạn.

### 2.5. Bản chất Map merge và giá trị `null`

Collector phải tạo value cho key và hợp nhất qua map. Trong Java 17, các overload `toMap` thông thường **không nên nhận valueMapper trả `null`**: có thể gây `NullPointerException`; và một merge function trả `null` có ngữ nghĩa xóa mapping theo `Map.merge`. Đừng dùng `null` để biểu diễn “không đủ điều kiện” hoặc “lookup chưa có”:

```java
// Không nên: trả null để bỏ dữ liệu.
Collectors.toMap(
    Event::key,
    event -> event.isEligible() ? event : null,
    (a, b) -> a
);

// Nên: phân loại/filter trước khi đưa vào toMap.
eligibleEvents.stream().collect(
    Collectors.toMap(
        Event::key,
        Function.identity(),
        mergePolicy
    )
);
```

Với lỗi parse, tách nhánh `REJECTED` có reason và sourceRef; với dimension chưa sẵn sàng, tách `PENDING` và retry theo hợp đồng, không tùy tiện gán value null rồi bỏ mất event.

## 3. Chọn merge function theo ý nghĩa nghiệp vụ

### 3.1. “Giữ bản đầu” và “giữ bản sau”

Hai lambda dễ thấy:

```java
(oldValue, newValue) -> oldValue  // giữ đối số đầu
(oldValue, newValue) -> newValue  // giữ đối số sau
```

Chúng có thể phù hợp khi bạn có một **encounter order tuần tự, rõ ràng** và hợp đồng cố ý chọn bản đầu/bản cuối theo thứ tự nguồn. Nhưng trong event processing:

- Offset lớn hơn **không mặc nhiên là revision mới hơn** nếu có nhiều source partitions, CDC replay hoặc event đến trễ;
- “Đến sau” phụ thuộc mạng và lịch worker khi phân tán;
- Retry thay đổi số lần nhìn thấy một bản;
- Với parallel stream, phép chọn dựa vào vị trí gộp có thể không phản ánh business time.

Nếu yêu cầu “latest revision”, hãy **so sánh revision thực sự**, không chọn đối số `newValue` chỉ vì tên biến là “new”.

### 3.2. Chọn revision lớn nhất

Một quy tắc khi key là `OrderKey` và value chứa `revision`:

```java
(a, b) -> a.revision() > b.revision() ? a : b
```

Quy tắc này **chưa đủ** nếu revision bằng nhau nhưng payload khác nhau. Trả `b` trong trường hợp bằng nhau có thể âm thầm che conflict. Nên kiểm:

```java
static Change newest(Change a, Change b) {
    if (a.revision() > b.revision()) return a;
    if (b.revision() > a.revision()) return b;
    if (!a.equals(b)) {
        throw new IllegalStateException(
            "CONFLICT_SAME_ORDER_AND_REVISION");
    }
    return a;
}
```

**Một bẫy sâu hơn:** nếu stream chứa hai bản **revision 1 khác payload** và một bản revision 2, phép max revision có thể bỏ cả hai rev1 trước khi chúng từng được so sánh trực tiếp; tùy cây kết hợp, **conflict ở revision thấp có thể bị che**. Vì vậy, nếu hợp đồng bắt buộc phát hiện mọi conflict lịch sử, hãy **kiểm nhất quán từng `(OrderKey, revision)` trước**, sau đó mới chọn revision lớn nhất theo OrderKey. Chương trình phần 7 sử dụng chính chiến lược **hai bước `toMap`** này.

### 3.3. Cộng đóng góp

Với dữ liệu **append-only**, đã được chống trùng và mỗi record là một đóng góp:

```java
record Stats(long count, BigDecimal sum) {
    Stats plus(Stats other) {
        return new Stats(
            Math.addExact(count, other.count),
            sum.add(other.sum)
        );
    }
}

Map<GroupKey, Stats> aggregate = paidEvents.stream().collect(
    Collectors.toMap(
        Event::group,
        e -> new Stats(1, e.amount()),
        Stats::plus,
        TreeMap::new
    )
);
```

Ở đây duplicate `GroupKey` là **bình thường** vì nhiều fact cùng đóng góp vào một nhóm. `Stats::plus` phù hợp vì cộng số lượng và số tiền có tính kết hợp theo phạm vi giá trị đã chốt. `Math.addExact` phát hiện tràn `long` của count thay vì lặng lẽ quay vòng.

**Quan trọng:** nếu input là changelog gồm `-old/+new`, không cộng toàn bộ revisions như những giao dịch mới. Trước khi aggregate phải giải quyết entity state, retraction và điều kiện đóng góp.

### 3.4. Chọn cực trị

```java
// Giữ giá trị lớn nhất của mỗi key.
(a, b) -> a.compareTo(b) >= 0 ? a : b
```

Phép max phù hợp khi value là score bất biến và đầu ra chỉ cần cực trị. Nhưng nếu các candidate có **cùng score mà khác identity**, phải có tie-break ổn định hoặc giữ cả danh sách theo yêu cầu. Với dữ liệu có correction làm mất bản hiện là cực trị, chỉ giữ max cũ **không đủ để tìm max mới** nếu đã loại bỏ những bản còn lại.

### 3.5. Nối chuỗi hoặc gộp List

```java
(left, right) -> left + "," + right
```

Kết quả phụ thuộc thứ tự, và `String` nối lặp tạo nhiều allocations. Với nhiều giá trị một key, `Collectors.groupingBy(..., mapping(..., toList()))` hoặc một collector phù hợp thường dễ đọc hơn. Nếu cần gộp thật sự theo thứ tự, phải định nghĩa **order key**, không trông chờ tình cờ vào thứ tự kết hợp khi chạy parallel.

### 3.6. Không tự merge khi khóa trùng phải là lỗi

Ví dụ bảng cấu hình mỗi `ruleCode` chỉ được có một định nghĩa. Nếu có hai bản:

```text
ruleCode=VAT_RATE -> 5%
ruleCode=VAT_RATE -> 8%
```

Việc chọn tùy ý một bản là **lỗi dữ liệu nguy hiểm**. Giữ `toMap(keyMapper,valueMapper)` để fail-fast, hoặc cung cấp merge function **ném lỗi có business key và context**. Nếu cần biết sourceRef của cả hai bản, value nên mang metadata hoặc làm bước validation riêng trước.

## 4. Hợp nhất đúng khi dùng stream song song và dữ liệu phân tán

Khi dùng `stream().parallel()` hoặc `parallelStream()`, các giá trị có thể được gom trong **nhiều map trung gian**, sau đó kết hợp. Do đó merge function thường phải có những tính chất sau để kết quả độc lập cách chia partition:

### 4.1. Tính kết hợp (*associativity*)

Với phép gộp `merge`:

```text
merge(merge(a,b),c) == merge(a,merge(b,c))
```

Ví dụ cộng số nguyên trong miền không tràn và cộng `BigDecimal` chính xác theo cùng đơn vị có tính kết hợp về **giá trị toán học**. Phép trừ không có tính kết hợp:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Không dùng `(a,b)->a-b` làm merger của collector song song nếu đang mong một kết quả xác định độc lập thứ tự ghép.

### 4.2. Tính giao hoán (*commutativity*)

```text
merge(a,b) == merge(b,a)
```

Nếu stream/collector không giữ thứ tự hoặc dữ liệu đến từ nhiều partitions, việc hai candidate nào đi vào đối số trái/phải có thể thay đổi. `max(revision)` có tính giao hoán khi **mỗi revision có payload được xác minh duy nhất**; `(a,b)->a` không giao hoán nếu `a≠b`.

Trong một collector có thứ tự encounter được bảo đảm, một phép gộp kết hợp nhưng không giao hoán đôi khi vẫn có ý nghĩa (chẳng hạn nối chuỗi theo thứ tự), nhưng **không được giả định** quy tắc đó áp dụng cho `toConcurrentMap`, distributed shuffle hoặc replay out-of-order.

### 4.3. Tính lũy đẳng (*idempotence*)

```text
merge(a,a) == a
```

Đối với việc chọn **latest entity state**, tính này hữu ích: delivery lặp của cùng revision và payload không làm đổi trạng thái. Trong khi đó phép **cộng** không lũy đẳng:

```text
sum(100,100) = 200, không phải 100
```

Vì vậy, **phải dedup ở đúng tầng** trước khi dùng `Stats::plus`. Một reducer cộng tiền có thể đúng với hai giao dịch khác nhau cùng giá 100 VND nhưng sai nếu đó là **hai delivery của cùng giao dịch**.

### 4.4. Bảng lựa chọn tính chất

| Merge rule | Kết hợp | Giao hoán | Lũy đẳng | Phù hợp với |
| --- | --- | --- | --- | --- |
| `BigDecimal::add` (giá trị chính xác, đã dedup) | Có về giá trị | Có | **Không** | Sum đóng góp độc lập |
| `Math.max` | Có | Có | Có | Giữ max khi không có retraction |
| `min/max theo revision duy nhất` | Có | Có | Có | Latest state từ changelog |
| `(a,b)->a` | Có | **Không** | Có | First encounter với hợp đồng thứ tự chặt |
| `(a,b)->b` | Có | **Không** | Có | Last encounter với hợp đồng thứ tự chặt |
| `(a,b)->a-b` | **Không** | Không | Không | Không phù hợp merger song song |
| `String::concat` | Có | Thường không | Không | Nối theo thứ tự rõ ràng |
| Kiểm equal payload ở cùng revision, nếu khác thì throw | Có trên các dữ liệu hợp lệ | Có trên các dữ liệu hợp lệ | Có | Dedup và phát hiện conflict |

**Lưu ý kỹ thuật:** với `double`/`float`, phép cộng dấu phẩy động có thể **không kết hợp chính xác** do rounding, kể cả khi cộng số thực về mặt toán học có tính kết hợp. Với tiền, dùng `BigDecimal` và hợp đồng scale/rounding thống nhất; với số lượng, cân nhắc `Math.addExact` và quy tắc xử lý overflow.

### 4.5. Vấn đề conflict bị che khi dùng chỉ một lần `toMap`

Giả sử ba bản của cùng đơn:

```text
O1/rev1/amount=100
O1/rev1/amount=999     (CONFLICT)
O1/rev2/amount=150
```

Nếu chỉ dùng `toMap(Change::key, identity(), maxRevision)`, một luồng xử lý có thể gộp rev1/100 với rev2/150 **trước**, làm giá trị rev1/100 biến mất; sau đó rev1/999 cũng bị loại bởi rev2/150 mà **không bao giờ** được so trực tiếp với rev1/100.

**Thiết kế đúng khi cần kiểm toàn lịch sử:**

1. Chuẩn hóa, từ chối input lỗi.
2. Gom theo **`RevisionKey=(OrderKey,revision)`** bằng merge bắt buộc payload canonical giống nhau; cùng revision khác payload phải báo conflict.
3. Sau khi xác nhận mỗi revision có **một** nội dung, gom tiếp theo **`OrderKey`**, chọn revision lớn nhất.
4. Từ latest state đã xác định, lọc `PAID`, gom nhóm và tổng hợp.

```mermaid
flowchart TD
    A["Raw changes"] --> B["Normalize/validate"]
    B -->|"Invalid"| Q["REJECTED + audit"]
    B -->|"Valid"| C["toMap(RevisionKey, Change, strictSameRevision)"]
    C -->|"Different payload same revision"| X["CONFLICT / quarantine / block"]
    C -->|"Consistent revisions"| D["toMap(OrderKey, Change, highestRevision)"]
    D --> E["Latest state by order"]
    E --> F["Filter PAID"]
    F --> G["toMap(GroupKey, Stats, Stats::plus)"]
    G --> H["Reconcile / publish"]
```

Không dùng `try/catch` quanh cả `collect` rồi tiếp tục bỏ qua conflict tùy ý. Nếu có conflict trong dữ liệu nguồn, phải quyết định cách cách ly và chặn/phát bản sơ bộ theo hợp đồng. **Một collector ném exception có thể khiến cả lần collect chưa có kết quả sử dụng được**; một pipeline muốn skip có audit per-record nên phân loại rõ ở bước trước hoặc theo cửa sổ dữ liệu.

## 5. `toMap` và các collector liên quan: chọn API phù hợp

| Bài toán | Collector phù hợp | Cảnh báo |
| --- | --- | --- |
| Key duy nhất, trùng là lỗi | `toMap(key,value)` | Duplicate gây `IllegalStateException` |
| Một value hiện hành/key | `toMap(key, value, mergePolicy)` | Quy tắc revision/conflict phải rõ |
| Chọn loại map/sắp key | `toMap(key,value,merge,TreeMap::new)` | Comparator key phải nhất quán |
| Nhiều value mỗi key | `groupingBy(key, mapping(..., toList()))` | Bộ nhớ list có thể là O(N) |
| Sum/count theo key | `toMap(key, singletonStats, Stats::plus)` hoặc `groupingBy` | Dedup và độ chính xác số trước |
| Tổng tiền đơn giản | `groupingBy(key, reducing(...))` | Phải xử lý null/scale/quy tắc cộng |
| Map key sang tập unique values | `groupingBy(key, mapping(..., toSet()))` | Set equality là hợp đồng riêng |
| Map cần concurrent update | `toConcurrentMap(...)` | Phải xét associativity, ordering, conflicts và side effects |
| Chỉ cần danh sách entries theo thứ tự | `toList()` rồi `sorted` | Không mặc định map giữ order nghiệp vụ |
| Multi-map có cập nhật/rút bản cũ | State store/index có revision | Một `toMap` thuần batch không thay full streaming state |

### 5.1. Khi nào nên dùng `groupingBy`?

Giả sử cần **giữ lịch sử thay đổi**, không phải chỉ latest state:

```java
Map<OrderKey, List<Change>> history = changes.stream()
    .collect(Collectors.groupingBy(Change::key));
```

Sau đó có thể kiểm những giá trị cùng revision, xét quy tắc revision, phân tích audit. Tuy nhiên, nó giữ **tất cả** values, bộ nhớ có thể O(N) và không phù hợp trực tiếp cho unbounded streaming nếu không có retention/state backend.

Nếu cần **một latest value per key**, `toMap` với merge function phù hợp hơn khi không cần giữ lịch sử sau kiểm tra. Nếu cần **detect conflict trên mọi revision** và **latest state**, hai lần `toMap` giúp vừa kiểm vừa chọn.

### 5.2. Những điều `toMap` không tự bảo đảm

- Không tự chuẩn hóa timestamp, tiền, tenant ID hoặc Unicode/case.
- Không biết delivery nào là duplicate nghiệp vụ.
- Không giữ source offset, audit reason hay version bên ngoài value.
- Không tự bảo đảm tính bền vững qua crash hoặc source replay.
- Không tự bảo đảm Map được truy cập thread-safe sau khi collect.
- Không thể biến một phép merge sai thành đúng bằng cách chọn `TreeMap`.
- Không tự giải quyết join một–nhiều, event-time window hay correction đã công bố.
- Không bảo đảm kết quả đã qua full source coverage và đủ pending.

## 6. Bộ dữ liệu xuyên suốt: latest order state và tổng doanh thu

Một nguồn hữu hạn có **20 delivery**. Mỗi raw change mang `(tenantId,orderId,revision,status,amountVnd,eventTime)`. Quy tắc:

- Tenant/order key được chuẩn hóa bằng `trim`; trong ví dụ IDs có phân biệt chữ hoa chữ thường như đã ghi.
- Revision là số nguyên **không âm**. Revision cao hơn thay thế revision thấp hơn; đến trễ không ghi lùi.
- Một `RevisionKey` chỉ có một payload canonical; bản lặp y hệt là duplicate delivery, bản cùng revision nhưng khác nội dung là conflict.
- `status` chuẩn hóa về `PAID` hoặc `CANCELLED`; `amountVnd` là số nguyên không âm theo VND.
- `eventTime` parse từ ISO-8601 có offset thành `Instant`; business day theo `Asia/Ho_Chi_Minh`.
- Latest order chỉ đóng góp vào doanh thu nếu **trạng thái cuối là PAID**; CANCELLED không tạo doanh thu hiện hành.
- Group doanh thu `(businessDay,tenantId)` và tính `count/sum` từ **latest state**, không cộng tất cả revisions.

| # | OrderKey | Rev | Status | Amount VND | Ngày nghiệp vụ | Ý nghĩa |
| ---: | --- | ---: | --- | ---: | --- | --- |
| 1 | T1/O1 | 1 | PAID | 100 | 28/11 | Bản đầu |
| 2 | T1/O2 | 1 | PAID | 200 | 28/11 | Bản đầu |
| 3 | T2/O1 | 1 | PAID | 300 | 28/11 | Khác tenant |
| 4 | T1/O1 | 2 | PAID | 150 | 29/11 | Revision mới |
| 5 | T1/O1 | 2 | ` paid ` | 150 | 29/11 | Duplicate rev2, cùng `Instant` |
| 6 | T1/O2 | 2 | CANCELLED | 200 | 29/11 | Rút đóng góp rev1 |
| 7 | T1/O3 | 1 | PAID | 75 | 29/11 | Bản đầu |
| 8 | T2/O1 | 2 | PAID | 350 | 29/11 | Revision mới |
| 9 | T2/O2 | 1 | PAID | 120 | 28/11 | Bản đầu |
| 10 | T2/O2 | 2 | PAID | 130 | 29/11 | Revision mới |
| 11 | T1/O4 | 1 | PAID | 90 | **28/11** | Bản cuối của O4 |
| 12 | T1/O4 | 0 | PAID | 80 | **27/11** | Revision cũ đến sau |
| 13 | T2/O3 | 1 | CANCELLED | 400 | 29/11 | Hợp lệ nhưng không đóng góp |
| 14 | T1/O5 | 1 | PAID | **-20** | 29/11 | REJECTED: amount âm |
| 15 | T2/O4 | 1 | PAID | 40 | Không parse được | REJECTED: timestamp sai |
| 16 | T1/O6 | 1 | PAID | 60 | 29/11 | Bản hợp lệ |
| 17 | T1/O6 | 1 | ` paid ` | 60 | 29/11 | Duplicate cùng `Instant` |
| 18 | T1/O3 | 2 | PAID | 95 | 29/11 | Thay rev1/75 |
| 19 | T2/O2 | 3 | CANCELLED | 130 | 29/11 | Rút mọi đóng góp T2/O2 |
| 20 | T2/O5 | 1 | PAID | 500 | **28/11** | Hợp lệ |

### 6.1. Các lớp số lượng khác nhau

```text
rawDeliveries = 20
invalidRaw = 2
validDeliveries = 18
exactDuplicateRevisionDeliveries = 2
distinctRevisionKeys = 16
distinctOrderKeys = 9
olderNonLatestRevisions = 7
latestPAIDOrders = 6
latestCANCELLEDOrders = 3

20 = 18 + 2
18 = 16 + 2
16 = 9 + 7
9 = 6 + 3
```

**Không cộng 18 valid deliveries thành 18 đơn PAID**: chúng gồm những revisions cũ, bản gửi lặp và các đơn đã CANCELLED. Không dùng `status="PAID"` trên từng raw delivery để tính tổng cuối trước khi giải quyết latest entity state.

### 6.2. Latest state cần thu được

| OrderKey | Revision cuối | Status cuối | Amount cuối | Business day |
| --- | ---: | --- | ---: | --- |
| T1/O1 | 2 | PAID | 150 | 29/11 |
| T1/O2 | 2 | CANCELLED | 200 | 29/11 |
| T1/O3 | 2 | PAID | 95 | 29/11 |
| T1/O4 | 1 | PAID | 90 | 28/11 |
| T1/O6 | 1 | PAID | 60 | 29/11 |
| T2/O1 | 2 | PAID | 350 | 29/11 |
| T2/O2 | 3 | CANCELLED | 130 | 29/11 |
| T2/O3 | 1 | CANCELLED | 400 | 29/11 |
| T2/O5 | 1 | PAID | 500 | 28/11 |

### 6.3. Tổng hợp từ latest state

| GroupKey (ngày, tenant) | Latest PAID count | Latest PAID sum VND |
| --- | ---: | ---: |
| 2026-11-28 / T1 | 1 | 90 |
| 2026-11-28 / T2 | 1 | 500 |
| 2026-11-29 / T1 | 3 | 305 |
| 2026-11-29 / T2 | 1 | 350 |
| **Tổng** | **6** | **1.245** |

Ví dụ này đồng thời làm rõ hai loại merge:

- **Theo OrderKey:** chọn **revision lớn nhất** (và kiểm xung đột cùng revision từ trước), không cộng amount của revisions.
- **Theo GroupKey:** cộng `Stats(count,sum)` của **sáu latest PAID**; nhiều đơn khác nhau cùng ngày/tenant phải được cộng.

## 7. Java 17: hai tầng `toMap`, phát hiện conflict và đối soát

Chương trình sau tự chứa, sử dụng Java 17, `record`, `Collectors.toMap`, `Function.identity`, `TreeMap`, `BigDecimal` và `Stream API`. Nó minh họa:

1. **Parse/normalize** 20 delivery thành 18 bản hợp lệ và 2 bản `REJECTED` có lý do.
2. **`toMap(RevisionKey, Change, strictSameRevision)`**: giữ một payload canonical cho mỗi revision, chấp nhận 2 delivery trùng giống nhau và phát hiện xung đột.
3. **`toMap(OrderKey, Change, newestRevision)`**: chọn latest revision trên 9 đơn, **không dùng arrival order**.
4. **`toMap(GroupKey, Stats, Stats::plus, TreeMap::new)`**: tính doanh thu từ 6 latest PAID, tạo 4 nhóm.
5. Kiểm thử `toMap` hai đối số **thực sự ném lỗi** khi cùng OrderKey xuất hiện nhiều lần; tiêm một `RevisionKey` xung đột và kiểm lỗi.
6. Đối chiếu kết quả tuần tự, đảo thứ tự nguồn và stream song song; kiểm golden counters và mọi group.

**Ranh giới triển khai:** Demo chỉ giữ map/audit trong RAM, không tạo Kafka consumer, database transaction, durable checkpoint hoặc event-time window trigger. `parallelStream` chỉ minh họa **tính đúng của collector trên tập hữu hạn**, không là giải pháp giữ trạng thái phân tán.

### 7.1. Mã nguồn hoàn chỉnh

Lưu thành `ToMapMergeDemo.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ToMapMergeDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record Raw(
        int sequence, String tenantId, String orderId,
        int revision, String status, String amountVnd,
        String eventTime
    ) {
        String sourceRef() {
            return "source#" + sequence;
        }
    }

    record OrderKey(String tenantId, String orderId)
            implements Comparable<OrderKey> {
        @Override
        public int compareTo(OrderKey other) {
            int byTenant =
                tenantId.compareTo(other.tenantId);
            return byTenant != 0
                ? byTenant : orderId.compareTo(other.orderId);
        }
    }

    record RevisionKey(OrderKey orderKey, int revision) {}

    record Change(
        OrderKey key, int revision, String status,
        BigDecimal amountVnd, Instant eventTime
    ) {}

    record Parsed(
        String sourceRef, Change change, String errorCode
    ) {
        boolean accepted() {
            return change != null;
        }
    }

    record GroupKey(LocalDate day, String tenantId)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0
                ? byDay : tenantId.compareTo(other.tenantId);
        }
    }

    record Stats(long count, BigDecimal sum) {
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) {
            super(code);
        }
    }

    static final class RevisionConflict extends RuntimeException {
        RevisionConflict(RevisionKey key) {
            super("CONFLICTING_SAME_REVISION:" + key);
        }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Change normalize(Raw raw) {
        String tenant = required(
            raw.tenantId(), "MISSING_TENANT");
        String order = required(
            raw.orderId(), "MISSING_ORDER_ID");
        if (raw.revision() < 0) {
            throw new DataProblem("NEGATIVE_REVISION");
        }
        String status = required(
            raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Ví dụ chỉ chấp nhận VND nguyên không âm.
        String amountText = required(
            raw.amountVnd(), "MISSING_AMOUNT");
        if (!amountText.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        return new Change(
            new OrderKey(tenant, order), raw.revision(),
            status, amount, time);
    }

    static Parsed parse(Raw raw) {
        try {
            return new Parsed(
                raw.sourceRef(), normalize(raw), null);
        } catch (DataProblem invalid) {
            return new Parsed(
                raw.sourceRef(), null, invalid.getMessage());
        }
    }

    static RevisionKey revisionKey(Change value) {
        return new RevisionKey(value.key(), value.revision());
    }

    // Bước 1: cùng OrderKey + revision PHẢI có cùng payload.
    static Change strictSameRevision(Change a, Change b) {
        if (!revisionKey(a).equals(revisionKey(b))
                || !a.equals(b)) {
            throw new RevisionConflict(revisionKey(a));
        }
        return a; // Lũy đẳng với delivery trùng canonical.
    }

    static Map<RevisionKey, Change> byRevision(
            Stream<Change> validChanges) {
        return validChanges.collect(Collectors.toMap(
            ToMapMergeDemo::revisionKey,
            Function.identity(),
            ToMapMergeDemo::strictSameRevision,
            HashMap::new
        ));
    }

    // Bước 2: chỉ nhận dữ liệu đã qua kiểm cùng revision.
    // Khi đó mọi OrderKey có tối đa một payload ở mỗi rev.
    static Change newestRevision(Change a, Change b) {
        if (!a.key().equals(b.key())) {
            throw new IllegalArgumentException(
                "MERGE_DIFFERENT_ORDERS");
        }
        if (a.revision() > b.revision()) return a;
        if (b.revision() > a.revision()) return b;
        return strictSameRevision(a, b);
    }

    static Map<OrderKey, Change> latestByOrder(
            Stream<Change> distinctRevisions) {
        return distinctRevisions.collect(Collectors.toMap(
            Change::key,
            Function.identity(),
            ToMapMergeDemo::newestRevision,
            TreeMap::new
        ));
    }

    static GroupKey groupOf(Change change) {
        LocalDate day = change.eventTime()
            .atZone(BUSINESS_ZONE).toLocalDate();
        return new GroupKey(day, change.key().tenantId());
    }

    // Bước 3: các latest PAID là những đóng góp độc lập.
    static Map<GroupKey, Stats> paidGroups(
            Stream<Change> latestStates) {
        return latestStates
            .filter(c -> c.status().equals("PAID"))
            .collect(Collectors.toMap(
                ToMapMergeDemo::groupOf,
                c -> new Stats(1, c.amountVnd()),
                Stats::plus,
                TreeMap::new
            ));
    }

    static long groupCount(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .mapToLong(Stats::count).sum();
    }

    static BigDecimal groupSum(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static Raw raw(
            int seq, String tenant, String order, int revision,
            String status, String amount, String eventTime) {
        return new Raw(
            seq, tenant, order, revision,
            status, amount, eventTime);
    }

    static List<Raw> source() {
        return List.of(
            raw(1, "T1", "O1", 1, "PAID", "100",
                "2026-11-28T09:00:00+07:00"),
            raw(2, "T1", "O2", 1, "PAID", "200",
                "2026-11-28T10:00:00+07:00"),
            raw(3, "T2", "O1", 1, "PAID", "300",
                "2026-11-28T11:00:00+07:00"),
            raw(4, "T1", "O1", 2, "PAID", "150",
                "2026-11-29T01:00:00+07:00"),
            // Cùng Instant với #4, status đã normalize như nhau.
            raw(5, "T1", "O1", 2, " paid ", "150",
                "2026-11-28T18:00:00Z"),
            raw(6, "T1", "O2", 2, "CANCELLED", "200",
                "2026-11-29T02:00:00+07:00"),
            raw(7, "T1", "O3", 1, "PAID", "75",
                "2026-11-29T07:00:00+07:00"),
            raw(8, "T2", "O1", 2, "PAID", "350",
                "2026-11-29T09:00:00+07:00"),
            raw(9, "T2", "O2", 1, "PAID", "120",
                "2026-11-28T23:59:00+07:00"),
            raw(10, "T2", "O2", 2, "PAID", "130",
                "2026-11-29T00:01:00+07:00"),
            raw(11, "T1", "O4", 1, "PAID", "90",
                "2026-11-28T15:00:00+07:00"),
            // Rev0 tới sau rev1: không được ghi lùi latest state.
            raw(12, "T1", "O4", 0, "PAID", "80",
                "2026-11-27T12:00:00+07:00"),
            raw(13, "T2", "O3", 1, "CANCELLED", "400",
                "2026-11-29T10:00:00+07:00"),
            raw(14, "T1", "O5", 1, "PAID", "-20",
                "2026-11-29T10:10:00+07:00"),
            raw(15, "T2", "O4", 1, "PAID", "40",
                "2026-13-99"),
            raw(16, "T1", "O6", 1, "PAID", "60",
                "2026-11-29T11:00:00+07:00"),
            // Bản lặp của #16, cùng Instant.
            raw(17, "T1", "O6", 1, " paid ", "60",
                "2026-11-29T04:00:00Z"),
            raw(18, "T1", "O3", 2, "PAID", "95",
                "2026-11-29T13:00:00+07:00"),
            raw(19, "T2", "O2", 3, "CANCELLED", "130",
                "2026-11-29T14:00:00+07:00"),
            raw(20, "T2", "O5", 1, "PAID", "500",
                "2026-11-28T21:00:00+07:00")
        );
    }

    static void checkGroup(
            Map<GroupKey, Stats> groups,
            String day, String tenant,
            long expectedCount, String expectedSum) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant);
        Stats result = groups.get(key);
        if (result == null
                || result.count() != expectedCount
                || result.sum().compareTo(
                    new BigDecimal(expectedSum)) != 0) {
            throw new IllegalStateException(
                "GROUP_GOLDEN_MISMATCH:" + key);
        }
    }

    static void checkOrder(
            Map<OrderKey, Change> latest,
            String tenant, String order, int revision,
            String status, String amount) {
        Change actual = latest.get(
            new OrderKey(tenant, order));
        if (actual == null
                || actual.revision() != revision
                || !actual.status().equals(status)
                || actual.amountVnd().compareTo(
                    new BigDecimal(amount)) != 0) {
            throw new IllegalStateException(
                "ORDER_GOLDEN_MISMATCH:"
                    + tenant + "/" + order);
        }
    }

    // Oracle riêng trên List của từng order, sau khi mọi revision
    // đã được kiểm đồng nhất. Không gọi newestRevision.
    static Map<OrderKey, Change> fullSortOracle(
            Map<RevisionKey, Change> byRev) {
        Map<OrderKey, List<Change>> grouped =
            byRev.values().stream()
                .collect(Collectors.groupingBy(Change::key));
        Map<OrderKey, Change> baseline = new TreeMap<>();
        for (Map.Entry<OrderKey, List<Change>> item
                : grouped.entrySet()) {
            Change newest = item.getValue().stream()
                .max(Comparator.comparingInt(
                    Change::revision))
                .orElseThrow();
            baseline.put(item.getKey(), newest);
        }
        return baseline;
    }

    static void checkExpectedFailures(
            List<Change> validChanges,
            Map<RevisionKey, Change> byRev) {
        boolean defaultDuplicateFailed = false;
        try {
            // Không có merge: duplicate theo OrderKey là lỗi.
            validChanges.stream().collect(Collectors.toMap(
                Change::key, Function.identity()));
        } catch (IllegalStateException duplicate) {
            defaultDuplicateFailed = true;
        }
        if (!defaultDuplicateFailed) {
            throw new IllegalStateException(
                "DEFAULT_TOMAP_SHOULD_FAIL");
        }

        Change original = byRev.get(new RevisionKey(
            new OrderKey("T1", "O1"), 2));
        if (original == null) {
            throw new IllegalStateException(
                "MISSING_CONFLICT_TEST_SOURCE");
        }
        Change conflicting = new Change(
            original.key(), original.revision(),
            original.status(), new BigDecimal("999"),
            original.eventTime());
        List<Change> broken = new ArrayList<>(validChanges);
        broken.add(conflicting);

        boolean conflictDetected = false;
        try {
            byRevision(broken.stream());
        } catch (RevisionConflict conflict) {
            conflictDetected = true;
        }
        if (!conflictDetected) {
            throw new IllegalStateException(
                "REVISION_CONFLICT_SHOULD_FAIL");
        }
        System.out.println(
            "DEFAULT_TOMAP_DUPLICATE=THROWS_EXPECTED");
        System.out.println(
            "SAME_REVISION_CONFLICT=DETECTED_EXPECTED");
    }

    static void checkDeterministic(
            List<Change> valid,
            Map<RevisionKey, Change> expectedRevision,
            Map<OrderKey, Change> expectedLatest,
            Map<GroupKey, Stats> expectedGroups) {
        List<Change> reversed = new ArrayList<>(valid);
        Collections.reverse(reversed);

        Map<RevisionKey, Change> reverseRevision =
            byRevision(reversed.stream());
        Map<OrderKey, Change> reverseLatest =
            latestByOrder(reverseRevision.values().stream());
        Map<GroupKey, Stats> reverseGroups =
            paidGroups(reverseLatest.values().stream());

        Map<RevisionKey, Change> parallelRevision =
            byRevision(valid.parallelStream());
        Map<OrderKey, Change> parallelLatest =
            latestByOrder(
                parallelRevision.values().parallelStream());
        Map<GroupKey, Stats> parallelGroups =
            paidGroups(parallelLatest.values().parallelStream());

        if (!expectedRevision.equals(reverseRevision)
                || !expectedRevision.equals(parallelRevision)
                || !expectedLatest.equals(reverseLatest)
                || !expectedLatest.equals(parallelLatest)
                || !expectedGroups.equals(reverseGroups)
                || !expectedGroups.equals(parallelGroups)) {
            throw new IllegalStateException(
                "ORDER_OR_PARALLEL_MISMATCH");
        }
        System.out.println("REVERSE_AND_PARALLEL=PASS");
    }

    static void checkGolden(
            List<Raw> source, List<Parsed> parsed,
            List<Change> valid,
            Map<RevisionKey, Change> byRev,
            Map<OrderKey, Change> latest,
            Map<GroupKey, Stats> groups) {
        long rejected = parsed.stream()
            .filter(p -> !p.accepted()).count();
        long paid = latest.values().stream()
            .filter(c -> c.status().equals("PAID")).count();
        long cancelled = latest.values().stream()
            .filter(c -> c.status().equals("CANCELLED")).count();

        if (source.size() != 20
                || parsed.size() != source.size()
                || valid.size() != 18
                || rejected != 2
                || byRev.size() != 16
                || latest.size() != 9
                || valid.size() - byRev.size() != 2
                || byRev.size() - latest.size() != 7
                || paid != 6 || cancelled != 3
                || groups.size() != 4
                || groupCount(groups) != 6
                || groupSum(groups).compareTo(
                    new BigDecimal("1245")) != 0) {
            throw new IllegalStateException(
                "COUNTER_GOLDEN_MISMATCH");
        }

        checkOrder(latest, "T1", "O1", 2, "PAID", "150");
        checkOrder(latest, "T1", "O2", 2, "CANCELLED", "200");
        checkOrder(latest, "T1", "O3", 2, "PAID", "95");
        checkOrder(latest, "T1", "O4", 1, "PAID", "90");
        checkOrder(latest, "T1", "O6", 1, "PAID", "60");
        checkOrder(latest, "T2", "O1", 2, "PAID", "350");
        checkOrder(latest, "T2", "O2", 3, "CANCELLED", "130");
        checkOrder(latest, "T2", "O3", 1, "CANCELLED", "400");
        checkOrder(latest, "T2", "O5", 1, "PAID", "500");

        checkGroup(groups, "2026-11-28", "T1", 1, "90");
        checkGroup(groups, "2026-11-28", "T2", 1, "500");
        checkGroup(groups, "2026-11-29", "T1", 3, "305");
        checkGroup(groups, "2026-11-29", "T2", 1, "350");

        if (!latest.equals(fullSortOracle(byRev))) {
            throw new IllegalStateException(
                "LATEST_STATE_ORACLE_MISMATCH");
        }
    }

    public static void main(String[] args) {
        List<Raw> input = source();
        List<Parsed> parsed = input.stream()
            .map(ToMapMergeDemo::parse)
            .toList();
        List<Change> valid = parsed.stream()
            .map(Parsed::change)
            .filter(Objects::nonNull)
            .toList();

        Map<RevisionKey, Change> byRev =
            byRevision(valid.stream());
        Map<OrderKey, Change> latest =
            latestByOrder(byRev.values().stream());
        Map<GroupKey, Stats> groups =
            paidGroups(latest.values().stream());

        checkGolden(input, parsed, valid, byRev, latest, groups);
        checkExpectedFailures(valid, byRev);
        checkDeterministic(valid, byRev, latest, groups);

        System.out.printf(
            "RAW=%d VALID=%d REJECTED=%d"
            + " SAME_REVISION_DUPLICATES=%d"
            + " DISTINCT_REVISIONS=%d%n",
            input.size(), valid.size(),
            parsed.stream()
                .filter(p -> !p.accepted()).count(),
            valid.size() - byRev.size(), byRev.size());
        System.out.printf(
            "LATEST_ORDERS=%d PAID=%d CANCELLED=%d%n",
            latest.size(),
            latest.values().stream()
                .filter(c -> c.status().equals("PAID"))
                .count(),
            latest.values().stream()
                .filter(c -> c.status().equals("CANCELLED"))
                .count());
        groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(), stats.count(),
                stats.sum().toPlainString()));
        System.out.printf(
            "TOTAL_COUNT=%d TOTAL_AMOUNT=%s%n",
            groupCount(groups), groupSum(groups).toPlainString());
        System.out.println("GOLDEN_RECONCILIATION=PASS");
    }
}
```

### 7.2. Cách chạy và kết quả dự kiến

Trên môi trường có Java 17, lưu đoạn `public class` trên đúng tên file rồi chạy:

```text
javac ToMapMergeDemo.java
java ToMapMergeDemo
```

```text
DEFAULT_TOMAP_DUPLICATE=THROWS_EXPECTED
SAME_REVISION_CONFLICT=DETECTED_EXPECTED
REVERSE_AND_PARALLEL=PASS
RAW=20 VALID=18 REJECTED=2 SAME_REVISION_DUPLICATES=2 DISTINCT_REVISIONS=16
LATEST_ORDERS=9 PAID=6 CANCELLED=3
2026-11-28 | T1 | count=1 sum=90 VND
2026-11-28 | T2 | count=1 sum=500 VND
2026-11-29 | T1 | count=3 sum=305 VND
2026-11-29 | T2 | count=1 sum=350 VND
TOTAL_COUNT=6 TOTAL_AMOUNT=1245
GOLDEN_RECONCILIATION=PASS
```

### 7.3. Những điểm chính trong mã

- `Parsed` phân biệt bản **REJECTED do parse/validation** với `Change` đủ hợp đồng để đi vào collector. Trong ứng dụng thật, phải lưu audit/quarantine bền trước khi chốt source progress.
- `strictSameRevision` kiểm toàn bộ các fields canonical của cùng revision. Hai bản #4/#5 và #16/#17 có raw text khác nhưng sau chuẩn hóa tạo **`Change` bằng nhau**, nên chỉ một revision value được giữ.
- `newestRevision` không dùng `eventTime` hay thứ tự nhận làm thứ tự revision. O4/rev0 đến sau O4/rev1 vẫn không ghi lùi.
- `TreeMap::new` làm thứ tự output theo `GroupKey` có quy tắc, không thay đổi quy tắc merge dữ liệu.
- `paidGroups` chỉ nhận **latest state** PAID, nên T1/O2 và T2/O2 đã CANCELLED **không còn doanh thu**.
- `checkDeterministic` đảo nguồn và dùng parallel streams để kiểm **tính độc lập thứ tự** trên bộ dữ liệu hợp lệ. Nó không phải benchmark đa lõi hoặc test lỗi hạ tầng.
- `checkExpectedFailures` chứng minh `toMap` mặc định **fail trên duplicate key** và merger nghiêm ngặt **phát hiện cùng revision khác payload**.

### 7.4. Giới hạn có chủ ý

1. Để bài dễ kiểm chứng, dữ liệu nằm trong `List` hữu hạn; `Map` và audit được giữ trong RAM, không có durable checkpoint, broker hay database transaction.
2. `byRevision` giữ **mỗi revision**, không chỉ latest order, nên bộ nhớ O(R) với R là số distinct `RevisionKey` trong scope; không dùng nguyên dạng này cho stream vô hạn nếu không có retention/compaction.
3. Demo **chặn khi có revision conflict**, không tự chọn tùy tiện bản “thắng”; production cần quy trình quarantine, alert, nguồn đối chiếu và replay nếu muốn tiếp tục xử lý dữ liệu khác.
4. Counter “7 historical revisions” là **phân loại sau khi biết latest state tại cutoff**, không phải đếm số stale arrivals theo thời điểm thực tế.
5. `TreeMap` và `HashMap` không bảo đảm cùng Map instance được nhiều thread sửa an toàn. Parallel collection ở đây dùng collector có cơ chế kết hợp map trung gian; không đồng nghĩa an toàn khi một Map đang được các task khác cập nhật trực tiếp.
6. Bản ví dụ không giữ `sourceRef` trong `Change` vì mục đích so payload canonical; production nên giữ lineage/audit ở cấu trúc riêng hoặc value có định danh nguồn, nhưng không đưa **sourceRef của delivery** vào phép so bằng nhau của **logical revision**.
7. `Collectors.toMap` giải bài toán **snapshot tính lại từ nguồn**, không tự phát correction/retraction cho sink khi latest state thay đổi qua nhiều micro-batch.

## 8. Khi nào dùng `toMap`, khi nào dùng `Map.merge` hoặc `groupingBy`?

Cả `Collectors.toMap` và `Map.merge` đều làm việc với các giá trị có cùng key, nhưng chúng có **vai trò vận hành khác nhau**:

- `Collectors.toMap` là collector tạo map **từ một Stream** theo chính sách merge, thuận tiện cho **batch/snapshot hữu hạn** và pipeline từ Collections.
- `Map.merge(key, value, remappingFunction)` là phương thức cập nhật **một map đang có** ở mỗi bước; có ích trong vòng lặp tuần tự hoặc state cục bộ.
- `Collectors.groupingBy` phân nhóm records và có thể giữ tất cả values hoặc áp một downstream collector như `counting`, `mapping`, `reducing`, `summingLong`.

### 8.1. Cùng phép tính, hai cách viết

```java
// Cách 1: Stream + toMap.
Map<String, Long> countByStatus = statuses.stream()
    .collect(Collectors.toMap(
        Function.identity(),
        status -> 1L,
        Long::sum
    ));

// Cách 2: for-loop + Map.merge.
Map<String, Long> countByStatus2 = new HashMap<>();
for (String status : statuses) {
    countByStatus2.merge(status, 1L, Long::sum);
}
```

Trong cả hai cách, việc lặp status là **nhiều đóng góp hợp lệ** cho một bộ đếm, nên cộng là đúng. Nhưng nếu status là một bản revision và mỗi key chỉ cần state cuối, phải thay bằng quy tắc revision chứ không cộng số lượng thông tin không cùng ý nghĩa.

### 8.2. `Map.merge` cũng không phải một transaction đa trường

Trong state streaming:

```text
latestOrderByKey
groupCountByKey
groupSumByKey
sourceOffset
```

Một revision có thể đòi **rút** đóng góp cũ ở nhóm A, **thêm** đóng góp mới ở nhóm B rồi cập nhật latest state và source progress. Dù mỗi `Map.merge` đơn lẻ có vẻ đúng, nhiều thao tác trên **nhiều maps** không tự nguyên tử. Crash ở giữa có thể để doanh thu thiếu/thừa.

Vì vậy, khi xử lý stateful stream thật:

- Chọn một owner/partition theo `OrderKey` hoặc một giao thức nhất quán;
- Tính ra **state transition** và các delta `-old/+new`;
- Ghi state, checkpoint và side effects bằng transaction/changelog/idempotency phù hợp;
- Đừng giả định `ConcurrentHashMap.merge` làm toàn bộ chuỗi cập nhật nhiều map trở thành atomic.

### 8.3. `groupingBy` không tự thay dedup

```java
Map<OrderKey, List<Change>> changesByOrder =
    validChanges.stream()
        .collect(Collectors.groupingBy(Change::key));
```

Danh sách của một `OrderKey` có thể chứa rev1, rev2, bản gửi lặp rev2 và conflict rev1. `groupingBy` chỉ **tập hợp lại**, không tự định nghĩa rằng bản nào là latest, bản nào là duplicate hay sai.

Nếu bạn muốn **một danh sách lịch sử để audit**, nó thích hợp nhưng tiêu tốn nhiều bộ nhớ. Nếu bạn cần **một latest value theo key**, hai tầng `toMap` của bài có thể loại bớt lịch sử sau khi xác minh.

### 8.4. `toConcurrentMap` không đơn giản là “toMap nhanh hơn”

`Collectors.toConcurrentMap` thu thập vào một `ConcurrentMap`, có các overload tương tự với merge function. Tuy nhiên:

- Collector concurrent thường **không duy trì encounter order** như một thuật toán chọn “bản sau” dựa trên thứ tự input.
- Merge function cần an toàn nếu bị gọi khi nhiều phần dữ liệu tương tác; tránh side effects và state ngoài collector.
- Kết quả muốn độc lập thời điểm scheduling nên dùng phép gộp có tính kết hợp/giao hoán theo **ngữ nghĩa đầu ra**.
- `ConcurrentMap` không tạo durable state, transaction với sink hay ordered revision processing.
- Với số key ít nhưng một key rất nóng, contention có thể làm concurrent collection chậm hơn local collect + merge.

Với số tiền tài chính, muốn bảo đảm phép cộng đúng và không trùng, vấn đề chính vẫn là **logical identity, revision, phạm vi đóng góp và idempotency**, không phải chỉ việc đổi collection sang concurrent.

## 9. Duplicate, conflict và null key: các chi tiết dễ bị bỏ qua

### 9.1. `equals` và `hashCode` định nghĩa khái niệm “cùng key”

Hai đối tượng key có thể in giống nhau nhưng không bằng nhau nếu class không định nghĩa equality đúng. Ngược lại, key là record sẽ so theo mọi thành phần:

```java
record OrderKey(String tenantId, String orderId) {}

new OrderKey("T1", "O1")
    .equals(new OrderKey("T1", "O1")); // true

new OrderKey("T1", "O1")
    .equals(new OrderKey("T2", "O1")); // false
```

Chuẩn hóa identity phải nhất quán: nếu tenant IDs trong hợp đồng **không phân biệt hoa/thường**, cần canonical hóa trước khi làm key. Nếu IDs **có phân biệt** thì không được tự lower-case. Nếu dùng key đối tượng **mutable** rồi thay trường ảnh hưởng `hashCode` sau khi đưa vào `HashMap`, việc tra cứu có thể hỏng.

### 9.2. `TreeMap` còn cần thứ tự key nhất quán

`TreeMap` dùng `compareTo` hoặc comparator để xác định khóa cùng vị trí. Nếu comparator trả 0 cho hai key **khác nhau theo `equals`**, `TreeMap` có thể coi chúng là cùng một key và gộp không mong muốn.

Ví dụ sai:

```java
Comparator<OrderKey> wrong =
    Comparator.comparing(OrderKey::orderId);

// T1/O1 và T2/O1 có orderId bằng nhau;
// TreeMap theo comparator này coi chúng là cùng key.
```

Hãy so **mọi thành phần thuộc identity**, hoặc sử dụng natural ordering nhất quán như `OrderKey.compareTo` trong chương trình.

### 9.3. Khóa `null` không phải một business key

Không nên chuyển bản thiếu `tenantId` thành `new OrderKey("UNKNOWN",orderId)` nếu hợp đồng không cho phép: nhiều bản sai có thể bị **gộp nhầm vào một “khách không xác định”**. Nếu field key thiếu, đưa bản ghi vào nhánh **REJECTED** hoặc **PENDING** theo nguyên nhân; chỉ sau khi có identity hợp lệ mới dùng `toMap`.

`HashMap` có thể hỗ trợ một null key ở API Map, nhưng việc dựa vào null key trong một collector/Map supplier khác là **không portable** và không bảo đảm đúng nghiệp vụ. `TreeMap` theo natural ordering không chấp nhận null key thông thường. Chuẩn hóa và kiểm đầu vào trước khi collect giúp loại bỏ sự mơ hồ này.

### 9.4. Side effects bên trong merge function

Không nên:

```java
// Không an toàn/khó dự đoán khi collect song song.
(a, b) -> {
    duplicateCount++;       // shared mutable side effect
    externalDb.update(a);   // gọi DB khi đang merge
    return a;
}
```

Merge function có thể được gọi:

- Khi thêm vào map tạm của một phần Stream;
- Khi kết hợp các map trung gian;
- Với số lần và thứ tự không phải business event sequence;
- Lặp lại toàn bộ nếu một job bị restart.

Nếu cần thống kê duplicate/conflict theo **mọi delivery** và lưu audit, nên làm bước parse/classification rõ ràng với sourceRef, hoặc dùng state machine chuyên dụng. `toMap` là nơi tạo **kết quả gộp**, không phải một sink side-effect đáng tin cậy.

### 9.5. Không che conflict bằng “chọn bản tốt nhất” sai cách

Giả sử hai bản cùng revision:

```text
T1/O1 rev=2 amount=150
T1/O1 rev=2 amount=999
```

Chọn max(amount) rồi coi “latest” là 999 có thể sai nghiêm trọng. Revision bằng nhau nên **không có căn cứ nghiệp vụ để coi amount 999 mới hơn**. Hợp đồng đúng nên ghi conflict và yêu cầu nguồn có phiên bản sửa mới, hoặc thủ tục giải quyết có audit.

## 10. Batch hữu hạn: từ snapshot tới kết quả được công bố

Trong batch, nguồn đã chốt là tập file, bảng hoặc source offset vector. Một pipeline có thể:

```text
Input snapshot S
  -> normalize/validate
  -> by RevisionKey (dedup + conflict check)
  -> by OrderKey (highest revision)
  -> join reference snapshot (nếu cần)
  -> filter PAID
  -> toMap(GroupKey, Stats, Stats::plus)
  -> compare with full recompute/golden dataset
  -> stage manifest / publish outputVersion
```

### 10.1. Vì sao cần đóng phạm vi đầu vào?

Nếu baseline đọc tới:

```text
p0 nextOffset=100
p1 nextOffset=200
```

nhưng bản candidate chỉ có `p1 nextOffset=190`, hai map latest state có thể khác nhau vì candidate **chưa nhận revision mới ở p1**. Không được kết luận `toMap` chọn sai khi hai nhánh không có **cùng source snapshot/offset vector, schema, rule version, reference snapshot, timezone**.

Batch snapshot đúng nên kiểm:

- Không thiếu/nhân offset trong khoảng đã chốt trên từng partition hoặc file/chunk manifest;
- Input raw sai được phân loại đầy đủ và quarantine/audit cần thiết đã ghi bền;
- Conflict được xử lý theo chính sách trước khi gọi output `FINAL`;
- Duplicate delivery không tạo thêm logical effect;
- Latest entity state và aggregates khớp với nguồn tham chiếu;
- Không còn `PENDING` bắt buộc trước khi công bố.

### 10.2. Không biến việc thu thập thành cơ chế “bỏ xấu rồi im lặng”

Nếu một record bị parse lỗi trước collector, ví dụ nguồn có 20 bản nhưng 2 bản invalid như mẫu, kết quả latest state phải mang thông tin:

```text
sourceDeliveries=20
validDeliveries=18
rejected=2
distinctRevisionKeys=16
latestOrders=9
latestPaid=6
totalVnd=1245
```

Các chỉ số **độc lập về ngữ nghĩa**, không thể rút một chỉ số chỉ từ `map.size()`. Khi xuất bản báo cáo, cần công bố **phạm vi đã xử lý và các quyết định**, chứ không chỉ một `Map` cuối.

## 11. Streaming: collector không thay thế trạng thái tăng dần

Trong một batch hữu hạn, ta có thể gom toàn bộ change log rồi tính lại latest state bằng hai lần `toMap`. Với một **stream liên tục**, thay vì gom mọi record từ đầu lịch sử mỗi giây, hệ thường giữ một keyed state:

```text
latestState[OrderKey]
seenRevisionPayload[RevisionKey] hoặc nguồn kiểm conflict tương đương
aggregate[GroupKey] / window state
source checkpoint/offset vector
output version + idempotency
```

Mục tiêu nghiệp vụ không đổi: latest state theo revision; nhưng **thời điểm cập nhật state**, **xử lý duplicate** và **rút đóng góp cũ** phải được xác định rõ.

### 11.1. Không thể chỉ cộng kết quả `toMap` mới vào tổng cũ

Xét T1/O1:

```text
Trước micro-batch:
  latest = rev1 PAID 100, day=28/11
  aggregate(day=28,T1) đóng góp +1,+100

Micro-batch mới nhận:
  rev2 PAID 150, day=29/11
```

Nếu chỉ chạy `toMap` trên micro-batch rev2 rồi `Stats::plus` vào aggregate hiện tại:

```text
day=28,T1 vẫn +1,+100
day=29,T1 thêm +1,+150
=> cùng order bị tính 2 lần
```

Thay vào đó, cần state transition:

```text
old = latestByOrder[T1/O1]     // rev1 PAID 100 ngày 28
incoming = rev2 PAID 150 ngày 29

if incoming.rev > old.rev:
    retract old contribution:
        day28/T1: count -= 1, sum -= 100
    apply new contribution:
        day29/T1: count += 1, sum += 150
    latestByOrder[T1/O1] = incoming
```

Nếu rev2 đổi sang CANCELLED, chỉ rút đóng góp cũ mà không thêm PAID mới. Nếu rev2 chỉ sửa amount 100→150 trong **cùng nhóm**, có thể áp delta net +50, nhưng vẫn phải giữ count đúng. Nếu đổi cả ngày/segment, phải cập nhật **hai group keys**.

**Những thao tác này phải nhất quán khi retry/crash.** `Collectors.toMap` không tự giữ old state, điều phối delta hoặc phát changelog.

### 11.2. Revision bằng nhau và thứ tự lệch

Trong streaming, một source event rev5 có thể đến **trước** rev4 do partitioning hoặc retry. Nếu contract cho phép áp latest-by-version:

- Rev5 trở thành latest state;
- Rev4 đến sau được nhận diện là **stale** đối với latest hiện tại;
- Nhưng cùng rev4 có payload xung đột trước đó vẫn có thể cần điều tra nếu contract yêu cầu toàn bộ lịch sử nhất quán;
- Không tự coi rev4 là “invalid” chỉ vì đến trễ;
- Nếu revision phải **liên tục** không bỏ số (rev3→rev4→rev5), có thể cần giữ `PENDING_GAP` để không áp rev5 sớm.

**Max revision** trả lời “bản có số phiên bản lớn nhất”, không tự chứng minh đã thấy đầy đủ mọi revision trung gian. Khi business rule phụ thuộc vào từng delta chuyển trạng thái, việc thiếu rev4 có thể quan trọng dù rev5 có số cao hơn.

### 11.3. State TTL và khả năng phát lại

Hai key maps có thể tăng không giới hạn:

```text
seenRevisionPayload: số order × số revisions
latestByOrder: số order đang lưu
```

Nếu source có thể replay dữ liệu sau 7 ngày, xóa dedup state sau 1 giờ có thể làm một duplicate được coi là event mới. Nếu muốn vừa hạn chế RAM vừa đảm bảo không phát lại hiệu ứng:

- Lưu state vào backend bền có TTL/compaction theo retention/contract;
- Gắn version/watermark/source cutoff để biết khi nào một revision không cần giữ;
- Giữ khả năng full rebuild từ source gốc nếu cần điều tra conflict lịch sử;
- Định nghĩa chính sách cho duplicate đến sau TTL, không âm thầm coi là giao dịch mới.

**Một Map lớn trong một JVM không phải giải pháp vô hạn cho changelog.** Kiểm soát cardinality là một phần thiết kế xử lý dữ liệu.

### 11.4. Event time và cửa sổ thời gian

Một payment có `eventTime=10:07`, được xử lý lúc 10:20 do phụ thuộc 503 chậm. Với cửa sổ dài 10 phút, trượt 5 phút, event có thể thuộc:

```text
[10:00,10:10)
[10:05,10:15)
```

Nếu `toMap(GroupKey,Stats,Stats::plus)` dùng `processingTime` thay `eventTime`, cả hai cửa sổ có thể bị gán sai. Nếu window đã phát `FINAL` rồi có revision mới hợp lệ, phải theo allowed-lateness/correction policy:

1. Xác định **window memberships cũ** của latest state cũ;
2. Rút đóng góp cũ ở các cửa sổ đó;
3. Tính memberships mới theo **event time** của revision mới;
4. Áp đóng góp mới;
5. Công bố output version/correction để downstream không đếm hai lần.

Với sliding windows, một logical PAID event có thể đóng góp **một lần ở mỗi window nó thuộc**. `sum(window.count)` có thể lớn hơn số logical PAID events; đó không nhất thiết là duplicate.

### 11.5. Watermark không tự sửa một merge sai

Watermark giúp engine quyết định mức tiến triển của **event time** theo giả định nguồn và chính sách lateness. Nó **không** giải quyết:

- Bản cùng revision xung đột payload;
- Thiếu identity hoặc source offset;
- Amount cộng trùng vì retry;
- Reference dimension chưa có;
- Hai updates cho cùng state được xử lý song song không nhất quán.

Cần phân biệt điều kiện **window đã đủ để chốt** với điều kiện **input đã được hợp nhất đúng**.

## 12. Phân tán: cùng key, ownership và merge partial

### 12.1. Phân vùng theo khóa phù hợp

Nếu latest state có khóa `(tenantId,orderId)` thì mọi revision của cùng đơn cần cùng **logical owner/state** hoặc một giao thức chia sẻ state bảo đảm đúng:

```mermaid
flowchart LR
    S["Source partitions"] --> N["Normalize / validate"]
    N --> R["Repartition by OrderKey"]
    R --> W0["Worker 0: latest order state"]
    R --> W1["Worker 1: latest order state"]
    R --> W2["Worker 2: latest order state"]
    W0 --> D["PAID contributions / correction deltas"]
    W1 --> D
    W2 --> D
    D --> G["Repartition / merge by GroupKey"]
    G --> O["Output / publication"]
```

Nguồn có thể chia theo source offset, event ID hoặc tenant; **source partition và state partition không nhất thiết trùng nhau**. Nếu một order bị phân sang hai owner chỉ vì event ID khác nhau, hai map riêng có thể cùng cho rằng bản mình là latest, rồi phát hai đóng góp.

### 12.2. Local `toMap` + merge toàn cục

Giả sử các worker xử lý **cùng một source snapshot**, có các bản:

```text
Worker A: T1/O1 rev1=100
Worker B: T1/O1 rev2=150
```

Nếu mỗi worker tính local `Map<OrderKey,Change>` rồi coordinator gom hai map bằng **cùng phép `newestRevision`**, global latest có thể đúng **khi đã kiểm mọi revision-key conflicts trước** và source coverage đầy đủ.

Tuy nhiên, nếu có conflict ở một revision cũ:

```text
Worker A: T1/O1 rev1=100 và rev2=150
Worker B: T1/O1 rev1=999
```

Worker A chỉ xuất **local latest rev2=150** thì coordinator có thể **không bao giờ thấy** rev1=100 để so với rev1=999. Vì vậy, “local latest” trước bước kiểm **toàn bộ `RevisionKey`** có thể che lỗi.

Thiết kế an toàn:

- Bước đầu phân phối hoặc reduce theo **`RevisionKey`**, xác minh mỗi logical revision có payload canonical nhất quán.
- Sau đó reduce theo **`OrderKey`** để lấy max revision, có thể merge partial mà không bỏ qua conflict chưa kiểm.
- Cuối cùng tính các group contributions, merge theo `GroupKey` và publish sau khi kiểm đủ source/partial coverage.

### 12.3. Sum partial không có idempotency có thể cộng trùng

Hai workers tạo partial:

```text
p0 / group G: count=2,sum=150
p1 / group G: count=3,sum=275

merge đúng: count=5,sum=425
```

Nếu p1 timeout rồi gửi lại partial cùng logic, coordinator merge hai lần:

```text
count=2+3+3=8
sum=150+275+275=700
```

`Stats::plus` hoàn toàn đúng về toán học, nhưng **input partial bị nhân đôi**. Cần định danh:

```text
logicalPartialId = (sourceSnapshot, partition,
                    startOffset, endOffset,
                    groupKey, ruleVersion)
attemptId        = ID của lần thử ghi partial
commitStatus     = STAGED | COMMITTED | ABORTED
```

Chỉ một **winning committed attempt** được góp vào tổng, có checkpoint/source progress và sink idempotency phù hợp. Không dùng `attemptId` làm business identity nếu retry cùng một logical partial.

### 12.4. Chọn kiểu Map không tạo transaction phân tán

`TreeMap::new` tạo thứ tự duyệt kết quả trong JVM; `ConcurrentHashMap` giúp truy cập concurrent trên một process theo hợp đồng API; `Collectors.toConcurrentMap` có cách gom concurrent. Không cấu trúc nào trong số này tự cung cấp:

- **Durable key ownership** sau worker crash;
- Rebalance/fencing giữa owner cũ và mới;
- Checkpoint đồng nhất source-state-sink;
- Dedup xuyên nhiều worker hoặc source partitions;
- Atomic publication nhiều output files/tables;
- Source replay sau hết retention.

Những việc trên cần broker/state backend/metadata store và giao thức triển khai riêng.

### 12.5. Đừng gộp thứ tự arrival với thứ tự nghiệp vụ

`Collectors.toMap(...,(a,b)->b)` trên từng worker có thể chọn bản “đến cuối trong worker”, sau đó coordinator chọn “đến cuối ở coordinator”. Không có một **thứ tự toàn cục** khi nhiều partitions ghi đồng thời, trừ khi hệ thống định nghĩa và bảo đảm nó. Dùng `revision`/`logical sequence` phù hợp nghiệp vụ, giải quyết tie/conflict và kiểm nguồn đầy đủ trước khi chọn latest.

## 13. Hiệu năng, bộ nhớ và điều tiết tải

### 13.1. `toMap` giữ bao nhiêu dữ liệu?

Với N input records, U distinct keys, collector trả một Map có **U entries**. Chi phí chạy thường phụ thuộc:

- Hash/equality/comparator của key;
- Chi phí tạo value và gộp duplicate;
- Số keys, số collision/hash bucket, độ lớn object;
- Phân bố hot keys, tải bộ nhớ và khả năng GC;
- Trong parallel, chi phí tạo/gộp những map tạm.

Với `HashMap` phân bố hash phù hợp, lookup/insert thường gần O(1) trung bình; dùng `TreeMap` có thứ tự key thường O(log U) mỗi thao tác. Các ước lượng này không bao gồm **source I/O, parse, database joins, checkpoint** hay độ trễ sink.

Chương trình hai tầng của bài có:

```text
R = số distinct RevisionKey
U = số distinct OrderKey
G = số GroupKey của latest PAID

byRevision entries = R
latestByOrder entries = U
paidGroups entries = G

additional collection state ~ O(R + U + G)
```

Ở bộ dữ liệu 20 delivery: `R=16`, `U=9`, `G=4`. Đây là số lượng **đối tượng logic**, không phải số byte thực: `String`, `BigDecimal`, map nodes, `Instant` và allocator overhead vẫn tốn RAM. `parsed` và `valid` trong demo còn giữ danh sách đầu vào để đối soát; production streaming cần thiết kế state/retention khác.

### 13.2. Một triệu keys là vấn đề khác một hot key

| Phân bố | Triệu chứng | Hướng xử lý |
| --- | --- | --- |
| **Nhiều keys duy nhất** | Map cardinality tăng, heap/GC và checkpoint lớn | TTL/state store/sharding/compaction |
| **Một key cực nóng** | Nhiều revisions/events đụng cùng owner | Thứ tự/owner theo key, giảm side effects, điều tiết tải |
| **Mỗi key có nhiều duplicate** | Merge liên tục, audit/dedup lớn | Dedup sớm, metric theo reason, retention đúng |
| **Nhiều GroupKeys** | `paidGroups` tốn RAM | Partition/spill/aggregate theo scope |
| **Join có fanout** | Input một record tạo nhiều values cùng group | Kiểm join cardinality trước merge |
| **Parallel quá mạnh** | Nhiều map tạm và combiner tốn CPU/memory | Benchmark, giới hạn parallelism/task slots |
| **Sink chậm** | Batch stage và queue tăng | Backpressure/durable backlog, không tăng threads mù |

Không thể chỉ nhìn `Map.size()` để kết luận hợp nhất đúng hay tài nguyên an toàn. Hai triệu events với một key chỉ tạo `latestByOrder.size()==1`, nhưng queue, audit hoặc trạng thái lịch sử có thể cực lớn.

### 13.3. Backpressure và retry

Giả sử nguồn phát 12.000 records/s nhưng sink chỉ hoàn tất kết quả tương đương 8.000 records/s:

```text
backlogGrowth = 12.000 - 8.000 = 4.000 records/s
after 60 seconds ≈ 240.000 records chưa hoàn tất
```

Việc dùng `toMap` hiệu quả hơn một thuật toán gom nhóm khác **không tự tăng công suất sink**. Cần:

- Bounded in-flight records/bytes, không tạo vô hạn futures hoặc task queues;
- Điều tiết nguồn pull/push theo hợp đồng, giữ dữ liệu bắt buộc trong log/inbox bền;
- Retry có budget và backoff+jitter; tránh khi 503/429 khiến hệ tạo thêm nhiều request;
- State store/heap/GC quota và checkpoint đủ nhanh;
- Quy tắc chuyển pending/quarantine bền trước khi tiến source offset;
- Kiểm tra source retention còn đủ để replay/backfill sau khi lỗi.

**Không được ACK nguồn sớm rồi chỉ giữ result map trong RAM** nếu hợp đồng yêu cầu không mất giao dịch. Nếu crash giữa ACK và sink, bản ghi có thể mất dù code `toMap` không có duplicate.

### 13.4. Streaming state không được sửa ngay trong collector bằng side effects

Một đoạn code kiểu:

```java
changes.parallelStream().collect(Collectors.toMap(
    Change::key,
    Function.identity(),
    (left, right) -> {
        database.incrementTotal(right.amountVnd());
        return newestRevision(left, right);
    }
));
```

không bảo đảm “mỗi change tạo đúng một hiệu ứng”. Số lần gọi merger phụ thuộc cách combine; thêm một revision có thể khiến merge được gọi lại cho cùng intermediate result. Đặt I/O hay cập nhật global mutable state trong merge làm khó retry/đối soát, và sai khi collection fail giữa chừng.

Thay vào đó, **collect thành state/decision thuần** rồi thực thi side effect theo logical identity cùng transaction/idempotency, hoặc dùng keyed state machine nếu là streaming dài hạn.

## 14. Bảo đảm kết quả và công bố output sau `toMap`

Một `Map` đã tạo thành công có thể vẫn sai về phạm vi nguồn. Giả sử bản rev2 của T1/O1 bị mất vì commit offset quá sớm: `toMap` vẫn trả T1/O1/rev1=100 không có exception, nhưng latest đúng theo nguồn đầy đủ phải là rev2=150.

**Collector correctness** khác **end-to-end completeness**.

### 14.1. Các tầng đối soát nên có

| Tầng | Bất biến |
| --- | --- |
| **Raw/source** | Nguồn được chốt theo snapshot/partition offset vector; không thiếu gap |
| **Parse** | `raw = valid + rejected`, reason và sourceRef cho invalid |
| **Revision identity** | `valid deliveries = distinct revisions + exact duplicate deliveries`, không có unresolved conflict |
| **Order state** | Mỗi `OrderKey` có latest revision đúng quy tắc, không ghi lùi |
| **Eligibility** | `latest orders = PAID + CANCELLED` (theo enum ví dụ) |
| **Aggregate** | `sum(GroupStats.count) = latest PAID count` |
| **Amount** | Sum BigDecimal theo **mọi GroupKey** khớp nguồn tính lại |
| **Audit** | Duplicate, stale, rejected, conflict và pending được lưu đúng hợp đồng |
| **Output** | Snapshot/manifest/checksum và source/rule/reference version thống nhất |
| **Publication** | Không public `FINAL` khi thiếu source/không xử lý hết mandatory pending |

Với ví dụ:

```text
raw=20
valid=18, rejected=2
distinctRevisionKeys=16, duplicateDeliveries=2
latestOrderKeys=9, nonLatestRevisions=7
latestPAID=6, latestCANCELLED=3
groupCountSum=6, groupAmountSum=1245
```

Nếu `groupAmountSum` đúng 1.245 nhưng nhóm T1/ngày29 thừa 50 và T2/ngày29 thiếu 50, **tổng toàn cục vẫn đúng**. Hãy so **hợp các GroupKey, count và sum theo từng key**, không chỉ một số tổng.

### 14.2. Đối soát với full rebuild

Một cách kiểm batch:

1. Lưu source snapshot hoặc vector offset được chốt và rule/reference versions.
2. Chạy nhánh A dùng hai tầng `toMap` như bài.
3. Chạy nhánh B **tách biệt** dùng `groupingBy(RevisionKey)` để phát hiện conflict, rồi `groupingBy(OrderKey)` và chọn revision lớn nhất từ danh sách, cuối cùng group/sum.
4. So latest state **mọi OrderKey** và `Stats` của **mọi GroupKey**.
5. Nếu mâu thuẫn, phát audit mismatch, không tự công bố `FINAL`.

Trong demo phần 7, `fullSortOracle` so latest state qua grouping/List và max revision, còn các golden assertions kiểm group values. Hai nhánh vẫn có thể cùng sai nếu chuẩn hóa đầu vào dùng chung sai timezone hoặc schema; với hệ quan trọng nên thêm **golden dataset và truy vấn tham chiếu độc lập**.

### 14.3. Publication có điều kiện

Một snapshot gồm nhiều output files/partitions nên qua:

```text
source cutoff
   -> normalize/validate
   -> strict RevisionKey merge
   -> latest OrderKey merge
   -> group aggregates
   -> stage output immutable
   -> coverage / counts / GroupKey / checksum checks
   -> manifest VALIDATED
   -> CAS/transaction publish currentVersion
```

Không cho dashboard đọc trực tiếp map/staging đang tính; sau publish, reader pin một output version nhất quán. Nếu việc đổi pointer bị timeout, kiểm lại **manifest/version identity** rồi retry có điều kiện, không ghi đè mù phiên bản mới hơn.

### 14.4. Changelog output khác snapshot output

Nếu pipeline xuất **snapshot tổng cuối** của 20 deliveries, kết quả tổng là 1.245 VND. Nếu xuất **changelog delta**, output có thể chứa nhiều hiệu ứng:

```text
T1/O1 rev1 -> +100 day28/T1
T1/O1 rev2 -> -100 day28/T1, +150 day29/T1
T1/O2 rev1 -> +200 day28/T1
T1/O2 rev2 -> -200 day28/T1 (CANCELLED)
...
```

**Không được cộng toàn bộ dòng delta như những giao dịch độc lập** hoặc trộn chúng với snapshot. Hợp đồng đầu ra phải khai báo `SNAPSHOT`, `UPSERT` hay `DELTA/RETRACTION`, cùng output version, idempotency key và phạm vi state.

### 14.5. Nếu có conflict chưa giải quyết

Một same-revision conflict không nên bị che bằng một `(a,b)->b` rồi công bố doanh thu. Hệ có thể:

- **BLOCKED** toàn snapshot nếu nguồn bắt buộc hoàn chỉnh;
- Chuyển **CONFLICT** vào quarantine bền, phát báo cáo `PRELIMINARY` nếu hợp đồng cho phép;
- Yêu cầu upstream phát **revision mới có identity hợp lệ** hoặc sửa source snapshot có audit;
- Recompute và publish output version mới sau khi đã giải quyết.

“Retry một bản conflict” với cùng payload và rule **không sửa được** hai định nghĩa mâu thuẫn. Ngược lại, `503` của service lookup là **lỗi tạm thời**, cần pending/retry, không được tự coi reference key không tồn tại.

## 15. Kiểm thử merge function trước khi tối ưu

Một collector có thể chạy đúng với 3 bản trên máy phát triển nhưng sai khi nguồn có hàng triệu changes hoặc khi đổi sang parallel. Nên kiểm **bất biến**, **tính chất đại số** và **ngữ nghĩa nghiệp vụ**.

### 15.1. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Không có key trùng | `toMap(key,value)` tạo map bình thường |
| Cùng key ở dạng hai-đối-số | `IllegalStateException`, không âm thầm bỏ |
| Cùng `RevisionKey`, payload canonical bằng nhau | Chỉ một revision value, duplicate counted |
| Cùng `RevisionKey`, payload khác amount/status/time | `CONFLICT`, không chọn theo arrival |
| Rev mới đến trước rev cũ | Max revision vẫn được giữ |
| Rev cũ đến sau rev mới | Không ghi lùi latest |
| Một orderId dùng cho hai tenants | Hai `OrderKey` độc lập |
| Event raw sai money/time/status | REJECTED trước `toMap` |
| Map key thiếu tenant | REJECTED/PENDING theo hợp đồng, không gộp “UNKNOWN” tùy ý |
| Hai PAID cùng `GroupKey` | `Stats::plus` cộng count/sum cả hai |
| Cùng logical PAID event gửi lại | Không cộng doanh thu lần hai |
| PAID rev1→PAID rev2 | Tính latest rev2, không cộng cả rev1 |
| PAID→CANCELLED | Trạng thái cuối không còn PAID contribution |
| Đổi business day ở revision mới | Nhóm ngày cũ được rút trong incremental state |
| `TreeMap` comparator bỏ tenant | Phát hiện collision không mong muốn |
| Value mapper trả null | Không dùng null để drop; reject/filter trước |
| Merge function trả null | Không vô tình xóa mapping |
| Merge function là phép trừ | Không dùng cho parallel reduce mong deterministic |
| `(a,b)->b` trên out-of-order source | Có thể chọn bản cũ, phải test |
| Dữ liệu đảo thứ tự | Latest/group output vẫn khớp |
| `parallelStream()` | Cùng latest/group output khi merger hợp lệ |
| Duplicate ở hai partitions | Dedupe theo business identity trước hiệu ứng |
| Conflict ở revision cũ, revision mới cùng tồn tại | **Vẫn** phát hiện conflict khi kiểm từng RevisionKey |
| Retry partial aggregate sau timeout | Chỉ một committed logical partial được cộng |
| Source còn pending/mất offset | Không tuyên bố FINAL |
| Count/sum toàn cục đúng nhưng group keys sai | Per-group reconciliation phát hiện |

### 15.2. Kiểm tra tính chất của merge

Với ba values hợp lệ `a,b,c`, có thể thử trên nhiều hoán vị và cách đặt ngoặc:

```java
// Ví dụ ý tưởng cho một merger thuần khi tất cả keys giống nhau.
Change left = newestRevision(newestRevision(a, b), c);
Change right = newestRevision(a, newestRevision(b, c));

if (!left.equals(right)) {
    throw new AssertionError("MERGE_NOT_ASSOCIATIVE");
}
```

Nhưng **đừng tự tạo test bằng ba bản cùng key rồi bỏ kiểm conflict từng revision**. Hàm max revision có thể cho cùng kết quả ở cả hai cách ghép nhưng vẫn che conflict của một revision cũ. Phải có test **bổ sung conflict detection** như `checkExpectedFailures` trong Java demo.

Với merger sum, thử các số lớn, số 0, nhiều contributors và các nhóm rỗng. Nếu dùng `double`, dùng test sai số phù hợp thay vì exact equality; với tiền chính xác theo VND, prefer `BigDecimal` hoặc số nguyên có kiểm overflow.

### 15.3. Test nguồn đảo thứ tự và parallel

Bộ kiểm tra nên so:

```text
sequential(originalSource)
sequential(reversedSource)
parallel(originalSource)
partitionedAndMerged(originalSource)
```

Những bản đã chuẩn hóa, độc lập và có revision rõ phải tạo **cùng latest state** và **cùng group aggregates**. Nếu phép gộp “last wins” phụ thuộc thứ tự thì dễ khác; nhưng một bài toán thực sự đòi encounter-order semantics có thể cố ý không cần invariant hoán vị. **Tiêu chí kiểm phải bám vào hợp đồng**, không phải áp tính giao hoán cho mọi bài toán.

### 15.4. Kiểm tra toán học không thay thế kiểm tra nguồn

Giả sử một bản rev2 bị mất trước handler; tập valid chỉ còn rev1. `toMap`, `parallelStream` và full sort trên cùng tập thiếu đều có thể **PASS**, nhưng kết quả nghiệp vụ sai. Cần **source manifest/offset vector**, audit trạng thái và full recompute từ nguồn độc lập để xác định completeness. Đây là lý do module DATA_PROCESSING phân biệt rõ **kiểm tính đúng collector** với **kiểm kết quả end-to-end**.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao sai? | Hướng sửa |
| --- | --- | --- |
| Dùng `toMap(key,value)` dù nguồn có revisions hợp lệ | Ném duplicate-key exception | Định nghĩa merge và identity trước |
| “Sửa lỗi” bằng `(a,b)->b` | Arrival order không luôn là business order | Chọn theo revision/version |
| “Sửa lỗi” bằng `(a,b)->a` | Có thể giữ bản cũ, bỏ correction | Quy tắc latest/first thực sự |
| Chọn max amount để đại diện latest | Amount cao hơn không đồng nghĩa mới hơn | Revision làm nguồn thứ tự nghiệp vụ |
| Coi cùng amount là duplicate | Hai giao dịch khác ID có thể cùng amount | Business event/revision key |
| Coi cùng orderId across tenants là một key | Gộp hai đơn không liên quan | Composite `OrderKey` gồm tenant |
| Chỉ so revision mà không kiểm payload bằng nhau khi tie | Che conflict cùng version | Strict same-revision validation |
| Chỉ kiểm tie trên kết quả latest | Conflict revision cũ có thể bị loại trước | `toMap(RevisionKey)` trước `toMap(OrderKey)` |
| Cộng mọi change amount | Double count revisions và duplicates | Latest state/retraction trước aggregate |
| Cộng `Stats` của duplicate partial retries | Hai attempts cùng logic bị cộng hai lần | Logical partial ID và commit status |
| Dùng `Map.size()` như count source | Map chỉ đếm distinct keys | Giữ raw/accepted/duplicate/rejected counters |
| Dùng `TreeMap` comparator chỉ theo orderId | Các tenants cùng ID bị coi trùng | Comparator đầy đủ, nhất quán với equals |
| Dùng mutable object làm key | Hash/equality thay đổi sau insert | Immutable record/canonical key |
| Để valueMapper trả null | NPE hoặc ngữ nghĩa khó dự đoán | Validate/filter/split pending |
| Merge trả null để “không tính” | `Map.merge` có thể xóa mapping | Filter hoặc ghi decision rõ |
| Merge sửa biến đếm toàn cục | Parallel/retry có thể đếm sai | Phân loại theo sourceRef ngoài merge |
| Merge gọi database hoặc gửi email | Side effects không có exactly-once | Pure merge, sink transaction/idempotency |
| Chọn `toConcurrentMap` và nghĩ đã giải quyết ordering | Concurrent không bảo đảm business order | Revision, ownership và rules |
| Dùng `parallelStream` khi collector không kết hợp được | Kết quả khác theo cây combine | Kiểm associativity/commutativity |
| Cộng `double` và đòi exact equality | Floating-point rounding | BigDecimal/đơn vị nguyên |
| Cho rằng Map toMap trả luôn có thứ tự | `HashMap` không bảo đảm encounter order | `TreeMap`/sorted output khi cần |
| Giữ toàn bộ `RevisionKey` mãi | RAM tăng cùng lịch sử | State store, TTL, compaction, source replay |
| Chỉ tăng threads khi sink 503 | Retry storm/backpressure xấu hơn | Retry budget + durable backlog |
| Bỏ các bản parse lỗi không audit | Không đối soát được source | REJECTED/QUARANTINE với reason |
| Coi missing reference là key vĩnh viễn không tồn tại | Có thể do join dữ liệu tới muộn | PENDING/reference snapshot policy |
| Gộp partial trước khi biết đủ partitions | Output có thể thiếu | Source coverage + publication gate |
| Công bố map khi còn unresolved conflict | Trạng thái kinh doanh không xác định | Block hoặc PRELIMINARY theo contract |

## 17. Bài tập vận dụng

**Bài 1 — Lỗi mặc định.** Với `List.of(("A",10),("A",20))` và `Collectors.toMap(key,value)` không có merger, Java sẽ làm gì? Tại sao hành vi này có thể hữu ích trong bảng cấu hình cấm duplicate keys?

**Bài 2 — Hai ý nghĩa cùng key.** Ba giao dịch khác ID cùng ngày/tenant có amount 100, 200 và 300. Khi tạo `Map<GroupKey,Stats>`, nên chọn bản mới nhất hay cộng cả ba? Count và sum đúng là bao nhiêu?

**Bài 3 — Latest revision.** T1/O1 có rev1=100, rev2=150 và bản lặp rev2=150. Dùng `toMap(OrderKey,Change,(a,b)->b)` có đúng nếu rev1 được giao sau rev2 không? Viết merge rule đúng hơn.

**Bài 4 — Conflict.** Hai change `T1/O1/rev2` với amount lần lượt 150 và 999. Tại sao `Math.max(amount)` không phải giải pháp hợp lệ? Nên báo lỗi hoặc xử lý chính sách gì?

**Bài 5 — Conflict bị che.** Có rev1/100, rev1/999, rev2/150 của cùng đơn. Hãy giải thích tại sao chỉ chạy `toMap(OrderKey, maxRevision)` có thể không phát hiện conflict rev1. Thiết kế hai tầng `toMap` như thế nào?

**Bài 6 — Composite key.** T1/O1 và T2/O1 có cùng orderId. Nếu dùng `Change::orderId` làm key thì sao? Vì sao `record OrderKey(String tenantId,String orderId)` phù hợp hơn?

**Bài 7 — Tính kết hợp.** Tính `(10-3)-2` và `10-(3-2)`. Vì sao `(a,b)->a-b` không nên dùng cho parallel collector mà muốn cùng kết quả khi đổi thứ tự combine?

**Bài 8 — Tính lũy đẳng.** Với một payment duy nhất 100 VND được gửi hai lần, `BigDecimal::add` cho ra gì nếu không dedup? Với latest revision state, quy tắc chọn bản bằng nhau có nên thay đổi state không?

**Bài 9 — Các số liệu.** Trên 20 delivery của bài, xác định số valid, rejected, duplicate revision delivery, distinct RevisionKey, distinct OrderKey, latest PAID, latest CANCELLED và tổng doanh thu PAID.

**Bài 10 — So hai nhóm.** Tại sao T1/O1/rev1 PAID100 ngày 28 không được góp vào doanh thu snapshot cuối, dù bản này hợp lệ? Nó đã bị thay bằng revision nào và group nào nhận đóng góp?

**Bài 11 — CANCELLED.** T1/O2 rev1=PAID200, rev2=CANCELLED200. Nếu cộng mọi PAID delivery vào tổng, hệ sai thế nào? Cách full rebuild và incremental retraction khác nhau ra sao?

**Bài 12 — TreeMap.** Vì sao comparator chỉ dùng `orderId` có thể gây mất dữ liệu khi hai tenants có cùng orderId? Hãy viết comparator gồm tenantId rồi orderId.

**Bài 13 — Null.** Một valueMapper trả null vì không có customer reference. Vì sao nên giữ record ở `PENDING` thay vì trả null trong `toMap`? Nếu merger trả null, `Map.merge` có ngữ nghĩa gì?

**Bài 14 — Trùng hợp pháp theo GroupKey.** Sáu latest PAID ở bốn nhóm. Nếu `toMap(GroupKey, Stats)` không cung cấp merge, điều gì xảy ra với nhóm T1/ngày29 có ba đơn? Viết merger đúng.

**Bài 15 — Reverse và parallel.** Vì sao chương trình demo so map khi đảo thứ tự và chạy parallel? Trường hợp nào kết quả có thể khác hợp pháp khi hợp đồng cố ý lấy first encounter?

**Bài 16 — Streaming correction.** T1/O1 rev1 PAID100 ngày 28 và rev2 PAID150 ngày 29. Hãy liệt kê các delta count/sum cần áp cho hai nhóm; vì sao chỉ cộng +150 không đủ?

**Bài 17 — Window.** Một event `10:07` thuộc bao nhiêu sliding windows có độ dài 10 phút và bước trượt 5 phút? Vì sao `sum(window.count)` không nhất thiết bằng số logical events duy nhất?

**Bài 18 — Phân tán.** Worker A chỉ giữ local latest rev2 của O1, worker B giữ rev1/999, trong khi A trước đó nhận rev1/100. Điều gì xảy ra nếu coordinator chỉ merge latest values? Thiết kế theo `RevisionKey` giúp gì?

**Bài 19 — Partial retry.** p0 gửi partial `(count=2,sum=150)`, p1 gửi `(count=3,sum=275)` rồi p1 retry cùng partial. Count/sum đúng là bao nhiêu, và sẽ sai thành gì nếu merge cả hai attempt?

**Bài 20 — Bộ nhớ.** Với một triệu RevisionKeys, 100.000 OrderKeys và 5.000 GroupKeys, hai tầng map và map aggregate giữ tổng cộng bao nhiêu entries logic nếu mỗi map đầy? Vì sao đây chưa phải kích thước heap thực tính bằng byte?

**Bài 21 — Backpressure.** Nguồn 12.000 records/s, sink chỉ hoàn tất 8.000 records/s. Sau 60 giây backlog ước tính tăng bao nhiêu? Dùng `toConcurrentMap` có giải quyết giới hạn sink không?

**Bài 22 — Kiểm thử.** Nêu ít nhất năm thử nghiệm tự động cần có để bảo đảm `toMap` không mất sự kiện hoặc chọn sai revision khi duplicate, conflict, out-of-order và replay.

**Bài 23 — Công bố.** Vì sao `GOLDEN_RECONCILIATION=PASS` của chương trình dùng List hữu hạn không chứng minh một job streaming đã hoàn tất trên broker? Cần những metadata và điều kiện publication nào?

**Bài 24 — So collector.** Khi cần giữ tất cả phiên bản để audit, dùng `toMap` để chọn max revision có đủ không? Nên dùng collector/state nào, và rủi ro bộ nhớ khi stream không bao giờ kết thúc là gì?

### 17.1. Gợi ý tự đối chiếu

1. `IllegalStateException`; điều đó phát hiện vi phạm uniqueness thay vì âm thầm chọn một value.
2. `Stats(count=3,sum=600)`: đây là nhiều đóng góp hợp lệ cùng GroupKey, cần `Stats::plus`.
3. Có thể sai khi rev1 đến muộn; so revision, nếu bằng thì kiểm payload canonical.
4. Cùng revision mà amount khác là conflict; phải dừng/cách ly/điều tra hoặc yêu cầu revision mới theo hợp đồng.
5. Max rev2 có thể loại cả hai rev1 trước khi so trực tiếp; gom/kiểm `RevisionKey` trước, rồi chọn max `OrderKey`.
6. Gộp nhầm hai tenants; dùng composite key immutable với equality/hash đúng.
7. Kết quả **5** và **9**, phép trừ không kết hợp.
8. Cộng ra **200** là double count; latest state nên lũy đẳng khi nhận duplicate canonical.
9. **18 valid, 2 rejected, 2 duplicate revisions, 16 distinct revisions, 9 orders, 6 latest PAID, 3 latest CANCELLED, tổng 1.245 VND.**
10. Rev2 PAID150 ngày 29 thay rev1 PAID100 ngày 28; snapshot cuối chỉ đóng góp vào ngày 29.
11. Full rebuild chọn CANCELLED rồi lọc PAID; incremental phải rút `(count=1,sum=200)` khỏi nhóm rev1.
12. Comparator so `tenantId` trước rồi `orderId`, nhất quán `equals` của `OrderKey`.
13. `PENDING` giữ lineage/retry; `Map.merge` có thể xóa mapping nếu merger trả null.
14. Duplicate GroupKey làm collector hai đối số ném exception; dùng `Stats::plus` cho các latest PAID độc lập.
15. Kiểm tính độc lập thứ tự cho max revision/sum; first-encounter có hợp đồng order thì có thể không hoán vị được.
16. Rút `(-1,-100)` ở ngày 28/T1, thêm `(+1,+150)` ở ngày 29/T1.
17. **Hai** cửa sổ: `[10:00,10:10)` và `[10:05,10:15)`; một event có hai memberships.
18. Có thể che conflict rev1; kiểm tất cả cùng RevisionKey trước khi local latest/merge.
19. Đúng `count=5,sum=425`; sai `count=8,sum=700` nếu cộng p1 hai lần.
20. **1.105.000 logical entries**, chưa gồm object/map nodes, List, String, BigDecimal, GC overhead.
21. Khoảng **240.000 records** backlog; concurrent map không tăng công suất sink hay tự cấp durability.
22. Test mặc định ném duplicate, cùng rev bằng nhau, same-rev conflict, rev cũ đến muộn, reverse+parallel, cross-tenant, null/invalid, snapshot counts.
23. Cần source snapshot/partition offset vector, source coverage, pending/quarantine/conflict status, state/sink checkpoint và output version.
24. Cần `groupingBy(OrderKey)` để lấy lịch sử hoặc audit/state store phù hợp; giữ mọi phiên bản vô hạn có thể tăng RAM/disk không giới hạn.

## 18. Checklist trước khi dùng `Collectors.toMap` trong pipeline

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| **Đơn vị key** | Tenant/order, revision, group hay event ID? |
| **Khóa trùng là gì?** | Duplicate delivery, new revision, conflict hay nhiều contribution? |
| **Equality** | `equals/hashCode`/comparator phù hợp business identity? |
| **Normalization** | Trim/case/timezone/amount/rounding trước collect? |
| **Null/invalid** | Không trả null tùy tiện; audit/quarantine/pending rõ ràng? |
| **Merge contract** | Giữ đầu/cuối, max revision, sum, max score hay throw? |
| **Version tie** | Cùng revision khác payload có được phát hiện không? |
| **Conflict lịch sử** | Có cần kiểm toàn bộ RevisionKeys trước chọn latest? |
| **Đại số** | Associativity, commutativity, idempotence phù hợp cách chạy? |
| **Parallel** | Không có side effects/shared mutable state trong merge? |
| **Map supplier** | Cần HashMap/TreeMap/LinkedHashMap và order gì? |
| **Group aggregate** | Cộng các latest eligible contributions, không cộng revisions? |
| **Streaming** | Có old-state retraction, checkpoint, TTL, late policy? |
| **Distributed** | Key ownership, global conflict/dedup và winning partial attempts? |
| **Memory** | Cardinality RevisionKey/OrderKey/GroupKey, bytes và retention? |
| **Backpressure** | Bounded queues, retry budget, durable source/pending? |
| **Reconciliation** | Raw→valid→revision→latest→group counters và per-group sum? |
| **Publication** | Chỉ phát FINAL khi source coverage/validation/pending đạt? |
| **Testing** | Golden data, reverse, parallel, same-rev conflict, crash/replay? |

### Ghi nhớ

- **`Collectors.toMap(keyMapper,valueMapper)` ném `IllegalStateException` khi khóa trùng.** Đây là tín hiệu tốt nếu khóa phải duy nhất. Nếu key trùng hợp lệ, dùng overload có `mergeFunction` và định nghĩa đúng ý nghĩa dữ liệu.
- **Không có một merger “giữ bản cuối” đúng cho mọi pipeline.** Latest entity state phải so revision/version; nhiều đóng góp độc lập vào GroupKey phải cộng `count/sum`; cùng revision khác payload phải báo **CONFLICT**.
- **Muốn phát hiện conflict ở cả revision cũ**, hãy kiểm `toMap(RevisionKey, Change, strictSameRevision)` **trước** `toMap(OrderKey, Change, newestRevision)`. Chọn max revision quá sớm có thể che mâu thuẫn lịch sử.
- **Merge song song/phân tán đòi hỏi tính chất đại số phù hợp**: kết hợp, và thường giao hoán nếu thứ tự không được bảo đảm; lũy đẳng hữu ích cho duplicate. Không gây side effect trong hàm merge, không dùng arrival order thay business version.
- **`toMap` chỉ giải bài toán gom value theo key của một tập đầu vào.** Batch, streaming và phân tán còn cần chuẩn hóa, dedup, kiểm source coverage, state/retraction, checkpoint/idempotency, điều tiết tải và publication. Một map đúng trên dữ liệu đã thấy **không chứng minh nguồn đã đầy đủ**.
