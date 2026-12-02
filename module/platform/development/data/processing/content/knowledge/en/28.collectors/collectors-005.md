# Phân nhóm bằng partitioningBy

## 1. Khi nào dữ liệu nên được chia thành đúng hai nhánh?

Trong module **DATA_PROCESSING**, pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng **Java Collections và Stream API**. Không phải mọi quyết định đều cần nhóm theo hàng chục khóa. Nhiều bước chỉ cần trả lời **một điều kiện có đúng hay không**:

- Đơn hàng đã `CONFIRMED` hay chưa?
- Record đã đạt ngưỡng chất lượng để đi tiếp hay cần xem xét?
- Event nằm trong khoảng thời gian của một batch/window hay ngoài khoảng đó?
- Kết quả kiểm tra có được phép công bố hay phải giữ lại?
- Gói tin có được định tuyến vào nhánh ưu tiên hay nhánh thông thường?

Khi cần **hai nhóm bổ sung cho nhau** dựa trên cùng một điều kiện boolean, Java cung cấp collector:

~~~java
Collectors.partitioningBy(predicate)
~~~

Nó dùng `Predicate<T>` để tạo một `Map<Boolean, List<T>>`, trong đó:

- `true` là những phần tử thỏa điều kiện;
- `false` là những phần tử không thỏa điều kiện.

Khác với chỉ dùng `filter`, `partitioningBy` **giữ cả hai nhánh trong kết quả**. Điều này hữu ích cho việc đối soát: những record không đủ điều kiện **không tự biến mất** khỏi khả năng quan sát của pipeline.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Dùng cả hai overload của `Collectors.partitioningBy` trong Java 17.
2. Hiểu vì sao kết quả luôn có hai khóa `Boolean.TRUE` và `Boolean.FALSE`, ngay cả khi một nhánh rỗng.
3. Lựa chọn giữa `partitioningBy`, `filter` và `groupingBy` theo **grain dữ liệu** và mục tiêu xử lý.
4. Kết hợp downstream collectors như `counting`, `mapping`, `reducing`, `groupingBy` và `collectingAndThen`.
5. Giữ đúng các bất biến **số dòng, số tiền, thứ tự và tính duy nhất**.
6. Tránh biến các record **invalid** hoặc **duplicate** thành “nhánh false” mà không có chính sách.
7. Hiểu chi phí materialization, xử lý song song, batch, streaming và xử lý phân tán.
8. Kiểm thử việc phân nhánh, gộp partial và công bố kết quả.

## 2. Mô hình của `partitioningBy`

Với tập hữu hạn `D` và điều kiện `p(x)`, hai tập kết quả:

\[
D_{\mathrm{true}}=\{x\in D\mid p(x)\},\quad
D_{\mathrm{false}}=\{x\in D\mid \neg p(x)\}.
\]

Nếu mỗi phần tử được đánh giá một lần theo **một quy tắc ổn định**, chúng tạo thành một phân hoạch:

\[
D_{\mathrm{true}}\cap D_{\mathrm{false}}=\varnothing
\]

và:

\[
D_{\mathrm{true}}\cup D_{\mathrm{false}}=D.
\]

Do đó:

\[
|D|=|D_{\mathrm{true}}|+|D_{\mathrm{false}}|.
\]

Đây là **bất biến bảo toàn số lượng** quan trọng nhất của bài. Nhưng nó chỉ nói rằng các phần tử **đã đưa vào collector** được phân nhánh. Nó **không chứng minh** reader đã đọc đủ source partitions, đã loại duplicate đúng hoặc record không hợp lệ đã được xử lý đúng chính sách.

~~~mermaid
flowchart TD
    A["Input đã validate và chốt snapshot"] --> B["Predicate: điều kiện nghiệp vụ?"]
    B -->|true| C["Nhánh đạt điều kiện"]
    B -->|false| D["Nhánh không đạt"]
    C --> E["Downstream collector cho true"]
    D --> F["Downstream collector cho false"]
    E --> G["Map<Boolean, D>"]
    F --> G
    G --> H["Đối soát true + false"]
    H --> I["Publish hoặc định tuyến tiếp"]
~~~

`D` ở `Map<Boolean,D>` là **kiểu kết quả downstream**, không nhất thiết là danh sách bản ghi.

### 2.1. Mọi phần tử đầu vào thuộc đúng một nhánh

Predicate có kiểu:

~~~java
@FunctionalInterface
interface Predicate<T> {
    boolean test(T value);
}
~~~

`boolean` chỉ có hai giá trị. Không có trạng thái thứ ba “unknown” trong một `Predicate` thông thường. Nếu trường dùng để xác định điều kiện là `null` hoặc bị lỗi parse, cần xử lý **trước collector** hoặc thiết kế mô hình phân loại có thêm trạng thái; không được tự động coi “không tính được” là `false` rồi gọi đó là dữ liệu không đạt điều kiện nghiệp vụ.

### 2.2. Cùng một điều kiện áp dụng cho hai nhánh

Một collector như `partitioningBy(Order::isConfirmed)` không chạy hai bộ lọc độc lập. Trong một lần collect, nó dùng cùng predicate để quyết định mỗi phần tử thuộc nhánh nào. Điều này giảm nguy cơ hai filter được viết khác nhau, khiến một record bị thiếu cả hai nhánh hoặc thuộc cả hai nhánh.

Vẫn cần bảo đảm predicate **thuần, ổn định và không can thiệp nguồn**. Nếu predicate dựa vào `Random`, thời gian hệ thống đang thay đổi hoặc một biến mutable chung, các lần chạy lại có thể phân loại khác nhau.

## 3. Hai overload chính trong Java 17

### 3.1. `partitioningBy(Predicate)`

Chữ ký khái niệm:

~~~java
static <T> Collector<T, ?, Map<Boolean, List<T>>>
partitioningBy(Predicate<? super T> predicate)
~~~

Ví dụ đơn giản:

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

Map<Boolean, List<Integer>> partitioned =
        numbers.stream()
               .collect(Collectors.partitioningBy(
                       n -> n % 2 == 0));

System.out.println(partitioned.get(true));  // [2, 4, 6]
System.out.println(partitioned.get(false)); // [1, 3, 5]
~~~

`true` là số chẵn; `false` là số lẻ. Viết `get(true)` sử dụng autoboxing tới `Boolean.TRUE`, không có khác biệt nghiệp vụ.

### 3.2. `partitioningBy(Predicate, downstream)`

Chữ ký khái niệm:

~~~java
static <T, D, A> Collector<T, ?, Map<Boolean, D>>
partitioningBy(
        Predicate<? super T> predicate,
        Collector<? super T, A, D> downstream)
~~~

Downstream quyết định **làm gì với mỗi nhánh**: giữ danh sách, đếm, cộng, chọn min/max, biến đổi phần tử hoặc nhóm thêm.

Đếm số chẵn/lẻ:

~~~java
Map<Boolean, Long> counts = numbers.stream()
        .collect(Collectors.partitioningBy(
                n -> n % 2 == 0,
                Collectors.counting()));

System.out.println(counts.get(true));  // 3
System.out.println(counts.get(false)); // 3
~~~

Tính tổng bằng downstream:

~~~java
Map<Boolean, Integer> sums = numbers.stream()
        .collect(Collectors.partitioningBy(
                n -> n % 2 == 0,
                Collectors.summingInt(Integer::intValue)));

System.out.println(sums.get(true));  // 12
System.out.println(sums.get(false)); // 9
~~~

**Lưu ý:** những ví dụ số nhỏ này an toàn về miền số. Khi xử lý tiền, cần kiểu số, currency/scale và chính sách overflow rõ ràng; `summingInt` hoặc `summingLong` không thay được bảo đảm kiểm tra tràn tùy nghiệp vụ.

### 3.3. Kết quả luôn có hai khóa, kể cả khi rỗng

Theo hợp đồng của `Collectors.partitioningBy`, map kết quả **luôn có mapping cho cả `false` và `true`**. Giá trị mỗi khóa là kết quả downstream của nhánh tương ứng, ngay cả khi nhánh đó không có phần tử.

~~~java
Map<Boolean, List<Integer>> empty =
        Stream.<Integer>empty().collect(
                Collectors.partitioningBy(x -> x > 0));

System.out.println(empty.containsKey(true));  // true
System.out.println(empty.containsKey(false)); // true
System.out.println(empty.get(true));          // []
System.out.println(empty.get(false));         // []

Map<Boolean, Long> onlyPositive =
        Stream.of(1, 2, 3).collect(
                Collectors.partitioningBy(
                        x -> x > 0,
                        Collectors.counting()));

System.out.println(onlyPositive.get(true));  // 3
System.out.println(onlyPositive.get(false)); // 0
~~~

Điểm này khác một số cách `groupingBy` trên khóa Boolean khi **nhóm không có phần tử có thể không xuất hiện**. Do đó code đọc `partitioned.get(false)` có thể dựa vào sự tồn tại của hai khóa, nhưng **không nên dựa vào khả năng mutable, loại map cụ thể hoặc iteration order** của map trả về.

### 3.4. Không tự suy ra map/list có thể sửa

Java không bảo đảm kiểu cụ thể, khả năng mutable, serializable hay thread-safety cho map kết quả của `partitioningBy`. Cũng không nên xem các danh sách downstream là một hợp đồng mutable lâu dài chỉ vì một phiên bản JDK cho phép thao tác sửa. Nếu muốn một immutable snapshot do bạn kiểm soát, hãy kết hợp dữ liệu bất biến với `List.copyOf`/`Map.copyOf` ở thời điểm bàn giao phù hợp.

## 4. So sánh với `filter` và `groupingBy`

| Tiêu chí | `filter` | `partitioningBy` | `groupingBy` |
| --- | --- | --- | --- |
| Mục đích | Chỉ giữ phần tử thỏa điều kiện | Giữ **hai nhánh true/false** | Gom theo khóa tùy ý |
| Output thường gặp | `Stream<T>`, sau terminal có `List<T>` | `Map<Boolean, List<T>>` hoặc downstream result | `Map<K, List<T>>` hoặc downstream result |
| Nhánh không đạt | Không đi tiếp trong stream | Có mặt ở `false` | Phụ thuộc classifier/key |
| Số nhóm | Không phải API tạo nhóm | Luôn đúng 2 Boolean keys | Theo số khóa đã gặp |
| Nhóm rỗng | Không có | Có giá trị downstream cho cả hai keys | Thường chỉ tạo nhóm cho keys xuất hiện |
| Downstream riêng | Terminal của stream còn lại | Một downstream collector áp trên từng nhánh | Downstream collector áp trên từng khóa |
| Phù hợp | Chỉ cần dữ liệu hợp lệ | Cần cả accepted/rejected hoặc hai summaries | Nhiều tenant, region, status, window |
| Bẫy | Có thể mất lineage của phần bị loại | False không giải thích *vì sao* bị loại | Khóa `null` cần chính sách rõ; group cardinality có thể lớn |

### 4.1. Chỉ cần nhánh đạt thì `filter` là tự nhiên

~~~java
List<Order> confirmed = orders.stream()
        .filter(o -> o.status() == Status.CONFIRMED)
        .toList();
~~~

Nếu nhánh không đạt hoàn toàn không cần xuất hiện trong output và đã có ledger/reason code riêng để kiểm toán, `filter` thường rõ ràng. Không cần xây `Map<Boolean,List<Order>>` chỉ để lấy một nhánh.

### 4.2. Cần cả hai nhánh thì `partitioningBy` diễn đạt đúng hơn

~~~java
Map<Boolean, List<Order>> split =
        orders.stream().collect(
                Collectors.partitioningBy(
                        o -> o.status() == Status.CONFIRMED));

List<Order> confirmed = split.get(true);
List<Order> notConfirmed = split.get(false);
~~~

Một lần collect giữ cả danh sách. Nếu dữ liệu lớn và downstream chỉ cần **count/sum**, hãy dùng downstream reduction để tránh giữ toàn bộ records trong RAM.

### 4.3. Nhiều trạng thái thì `groupingBy` có ý nghĩa hơn

Nếu `Status` có `CONFIRMED`, `CANCELED`, `PENDING`, và cần **phân biệt từng nguyên nhân**, dùng:

~~~java
Map<Status, Long> byStatus = orders.stream()
        .collect(Collectors.groupingBy(
                Order::status,
                Collectors.counting()));
~~~

`partitioningBy(o -> o.status() == CONFIRMED)` chỉ cho biết **đủ điều kiện / không đủ điều kiện**. Nó không phân biệt bao nhiêu đơn `CANCELED` với `PENDING`. Nếu cần cả tổng quan boolean lẫn lý do chi tiết, dùng thêm một phép phân loại theo status hoặc lưu ledger theo reason codes.

### 4.4. Có thể lồng `groupingBy` bên trong `partitioningBy`

~~~java
Map<Boolean, Map<String, Long>> byBranchAndRegion =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.groupingBy(
                        Order::region,
                        Collectors.counting())));
~~~

Kết quả có hai nhánh Boolean, mỗi nhánh chứa map đếm theo vùng. Cách lồng này có ích khi cần so **đạt/không đạt theo tenant/vùng**, nhưng complexity và bộ nhớ tăng theo số lượng nhóm thực tế. Phải chốt business grain trước khi nhóm; một join 1:N có thể khiến một đơn bị tính thành nhiều contributions dù hai nhánh vẫn cân về **số dòng sau join**.

## 5. Thiết kế predicate đúng nghĩa vụ nghiệp vụ

### 5.1. Predicate nên nói rõ điều kiện nào đang được đo

So sánh:

~~~java
o -> o.status() == Status.CONFIRMED
~~~

với:

~~~java
o -> o.status() == Status.CONFIRMED
        && o.amountCents() >= 0
        && o.region() != null
~~~

Dạng thứ hai trộn **validity của schema**, **quy tắc nghiệp vụ** và có thể **quality policy** vào cùng một cờ. Nếu false tăng, không biết vì status hay vì lỗi dữ liệu. Thường nên:

1. **Validate và normalize** input (null, số âm nếu không hợp lệ, currency, timestamp, schema version).
2. **Chọn current entity/khử trùng** theo grain nếu nguồn có revision/duplicate.
3. Dùng predicate cho quyết định **duy nhất của bước này** (ví dụ status CONFIRMED).
4. Đối soát true/false với số record đã vào collector.
5. Giữ reason codes cho các nhánh không hợp lệ/không được chọn theo policy.

### 5.2. Short-circuit có ích nhưng không thay validation

~~~java
Predicate<Order> eligible =
        o -> o.status() == Status.CONFIRMED
                && o.amountCents() >= 0;
~~~

`&&` được short-circuit: điều kiện thứ hai không chạy khi điều kiện đầu false. Nhưng nếu `o == null`, `o.status()` sẽ ném `NullPointerException`. Một predicate:

~~~java
o -> o != null && o.status() == Status.CONFIRMED
~~~

có thể tránh exception, nhưng nó xếp phần tử null vào nhánh false. **Điều đó chỉ đúng nếu hợp đồng phân loại cho phép null là “không đạt điều kiện”**. Với quality gate yêu cầu quarantine dữ liệu hỏng, cần phân loại trước thay vì che lỗi vào false.

### 5.3. Predicate không được làm mutate state nguồn

Không dùng:

~~~java
// Sai: mỗi lần test thay đổi đối tượng hoặc counter chung.
o -> {
    auditRows.add(o);   // shared mutable side effect
    return o.isConfirmed();
}
~~~

Trong parallel stream, side effect có thể chạy đồng thời, gây data race hoặc thứ tự khác. Một predicate phụ thuộc `AtomicInteger.incrementAndGet()` để “chọn mỗi đơn thứ ba” cũng sẽ phân nhánh theo scheduling chứ không theo source cut.

Predicate tốt thường là **deterministic, non-interfering, không phụ thuộc mutable shared state**; giá trị liên quan (ví dụ `ruleVersion`, cutoff time, threshold) nên được chốt trong contract trước khi collect.

### 5.4. Predicate dựa vào thời gian phải chốt mốc tham chiếu

Đừng viết một predicate “còn trong 24 giờ qua” bằng cách gọi `Instant.now()` cho từng record nếu muốn retry/repartition cho cùng kết quả:

~~~java
// Chốt mốc một lần khi bắt đầu logical run.
Instant runCut = Instant.parse("2026-11-30T00:00:00Z");
Predicate<Event> recent =
        e -> !e.eventTime().isBefore(
                runCut.minus(Duration.ofHours(24)))
                && e.eventTime().isBefore(runCut);
~~~

Cần import `java.time.*` và xác định time semantics tương ứng. **Event time** khác thời điểm đọc hoặc ingestion time; với lịch ngày ở `Asia/Ho_Chi_Minh`, dùng `LocalDate.atStartOfDay(ZoneId)` khi tính khoảng `[start,end)`, không mặc nhiên dùng 24 giờ UTC cho mọi ngày nghiệp vụ.

## 6. Ví dụ dữ liệu: đơn hàng được chia theo CONFIRMED

Giả sử một batch chứa **12 đơn hiện hành đã validate, không duplicate**, chia ở ba source partitions `P0,P1,P2`. Mỗi dòng đại diện **một trạng thái đơn** tại một source cut đã chốt. `amountCents` thuộc cùng currency, số tiền không âm.

| Partition | Order | Tenant | Region | Amount cents | Status | Nhánh |
| --- | --- | --- | --- | ---: | --- | --- |
| P0 | O01 | A | HCM | 1000 | CONFIRMED | true |
| P0 | O02 | A | HN | 2000 | CONFIRMED | true |
| P0 | O03 | A | HCM | 500 | CANCELED | false |
| P0 | O04 | A | HCM | 0 | CONFIRMED | true |
| P1 | O05 | B | HN | 3000 | CONFIRMED | true |
| P1 | O06 | B | HN | 1000 | CANCELED | false |
| P1 | O07 | B | HN | 4000 | CONFIRMED | true |
| P1 | O08 | B | HCM | 1500 | CONFIRMED | true |
| P2 | O09 | A | HN | 1000 | CONFIRMED | true |
| P2 | O10 | A | HCM | 500 | CONFIRMED | true |
| P2 | O11 | B | HCM | 700 | PENDING | false |
| P2 | O12 | B | HN | 2500 | CONFIRMED | true |

Nhánh `true` có **9 đơn**, tổng **15.500 cents**. Nhánh `false` có **3 đơn**, tổng **2.200 cents**. Toàn bộ 12 dòng có tổng amount:

\[
15500+2200=17700.
\]

Lưu ý: `false.sum=2200` là **tổng amount trên những đơn không thuộc báo cáo CONFIRMED**, không được cộng nó vào doanh thu đã xác nhận nếu contract chỉ lấy nhánh true. Giữ tổng false chỉ nhằm kiểm chứng/quan sát và minh họa downstream reduction; với record `CANCELED`, số tiền cũ có thể không có ý nghĩa doanh thu hiện hành.

### 6.1. Kết quả theo partition

| Partition | True count | True sum | False count | False sum |
| --- | ---: | ---: | ---: | ---: |
| P0 | 3 | 3000 | 1 | 500 |
| P1 | 3 | 8500 | 1 | 1000 |
| P2 | 3 | 4000 | 1 | 700 |
| **Toàn bộ** | **9** | **15500** | **3** | **2200** |

Kiểm chứng:

\[
9+3=12
\]

và

\[
3000+8500+4000=15500,\quad 500+1000+700=2200.
\]

### 6.2. Nhánh true sau khi nhóm theo tenant/region

| GroupKey | Các đơn true | Sum cents | Count |
| --- | --- | ---: | ---: |
| (A,HCM) | O01, O04, O10 | 1500 | 3 |
| (A,HN) | O02, O09 | 3000 | 2 |
| (B,HCM) | O08 | 1500 | 1 |
| (B,HN) | O05, O07, O12 | 9500 | 3 |
| **Tổng** | 9 đơn true | **15500** | **9** |

Tính trung bình cho nhánh true phải dựa trên `sum/count`:

\[
average_{\mathrm{true}}=15500/9\approx1722.22\ \text{cents/đơn}.
\]

Không lấy trung bình không trọng số của bốn average nhóm. Đơn O04 có `amount=0` vẫn phải tăng `count`; nếu lọc những amount bằng 0 thay vì status, sum có thể đúng nhưng count bị thấp.

## 7. Downstream collectors: không phải lúc nào cũng giữ hai danh sách

### 7.1. `counting`: đếm cả true và false

~~~java
Map<Boolean, Long> counts = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::isConfirmed,
                Collectors.counting()));

long accepted = counts.get(true);
long notAccepted = counts.get(false);
~~~

Bất biến cơ bản: `accepted + notAccepted == orders.size()` **khi `orders` là tập snapshot đã vào collector**. Với streaming source vô hạn, đây chỉ là kiểm tra một **micro-batch/source-cut hữu hạn**, không phải tổng vĩnh viễn.

### 7.2. `mapping`: chỉ giữ những ID hoặc trường cần thiết

~~~java
Map<Boolean, List<String>> ids = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::isConfirmed,
                Collectors.mapping(
                        Order::orderId,
                        Collectors.toList())));
~~~

Kết quả có các `List<String>` ID, không giữ toàn bộ `Order` trong output. Tuy nhiên `Collectors.toList()` không có cam kết API về kiểu list/mutability cụ thể. Nếu downstream cần snapshot chỉ đọc, có thể dùng `collectingAndThen(Collectors.toList(), List::copyOf)` khi tất cả ID không null.

### 7.3. `summingLong`: tổng mỗi nhánh

~~~java
Map<Boolean, Long> amountByBranch =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.summingLong(
                            Order::amountCents)));
~~~

`summingLong` phù hợp về cú pháp nhưng **không tự kiểm tra overflow**. Với số tiền tài chính và nhiều worker, có thể dùng một downstream accumulator `(sum,count)` với `Math.addExact` hoặc kiểu `BigInteger`/`BigDecimal` phù hợp hợp đồng.

### 7.4. `reducing`: giữ state tổng hợp bất biến

Định nghĩa:

~~~java
record Totals(long sumCents, long count) {
    Totals plus(Totals other) {
        return new Totals(
                Math.addExact(sumCents, other.sumCents()),
                Math.addExact(count, other.count()));
    }
}
~~~

Rồi:

~~~java
Map<Boolean, Totals> totals =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.reducing(
                        new Totals(0L, 0L),
                        o -> new Totals(o.amountCents(), 1L),
                        Totals::plus)));
~~~

Điều kiện: `Totals(0,0)` là identity, `plus` kết hợp trên miền số học **không tràn**, và map mỗi record sang đúng một `Totals(amount,1)`. `Math.addExact` giúp **phát hiện** overflow chứ không tự cho phép mọi thứ tự cộng với các giá trị lớn có hủy nhau; nếu cần loại bỏ phụ thuộc miền `long`, dùng kiểu số lớn hơn.

### 7.5. `groupingBy` lồng trong `partitioningBy`

~~~java
Map<Boolean, Map<GroupKey, Long>> groupedCounts =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.groupingBy(
                        o -> new GroupKey(
                                o.tenantId(), o.region()),
                        Collectors.counting())));
~~~

Khi chỉ có một kết quả cần đọc cho nhánh true, `groupedCounts.get(true)` trả map các nhóm đã xuất hiện ở true. Nếu không có phần tử true nào, nhánh true vẫn tồn tại nhưng **map nhóm bên trong có thể rỗng**, không tự chứa mọi `GroupKey` khả dĩ.

### 7.6. `collectingAndThen`: đóng kết quả tại ranh giới handoff

~~~java
Map<Boolean, List<Order>> snapshots =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        List::copyOf)));
~~~

Mỗi nhánh được kết thúc bằng `List.copyOf`, tạo list unmodifiable. Nhưng **đó vẫn là shallow copy phần tử**; nếu `Order` có trường mutable, dữ liệu nghiệp vụ vẫn có thể thay đổi nội tại. Trong ví dụ về immutable record, cách này phù hợp để bàn giao list giữa các stages trong một JVM.

### 7.7. `maxBy`: xử lý nhánh rỗng bằng Optional

~~~java
Map<Boolean, Optional<Order>> largest =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.maxBy(
                        Comparator.comparingLong(
                                Order::amountCents))));
~~~

Nhánh không có đơn nào trả `Optional.empty()`; nó vẫn là **giá trị** của Boolean key đó. Nếu có nhiều đơn bằng số tiền lớn nhất và cần chọn một đơn có thẩm quyền, thêm comparator/tie-breaker như `orderId` hoặc `sourceSequence` theo quy tắc nghiệp vụ. Không dựa vào thứ tự hoàn thành task trong parallel reduction.


## 8. Hợp đồng downstream: những điều kiện phải giữ khi chạy song song

Một collector không chỉ là hàm biến List thành Map. Khi `stream.parallel()`, Java có thể **chia input thành các phần**, mỗi phần có một state trung gian, rồi dùng combiner gộp chúng.

Với `Collectors.partitioningBy(predicate, downstream)`, mỗi nhánh có một downstream accumulation state. Để kết quả đúng, downstream cần tuân thủ hợp đồng Collector và phép merge phù hợp.

### 8.1. Supplier, accumulator, combiner, finisher

Một `Collector<T,A,R>` có bốn vai trò chính:

| Thành phần | Chức năng |
| --- | --- |
| **supplier** | Tạo một accumulation container mới |
| **accumulator** | Thêm một phần tử T vào container A |
| **combiner** | Gộp hai containers A khi parallel |
| **finisher** | Chuyển A thành result R nếu cần |

Các thành phần cần có **identity và tính kết hợp tương thích**, không phá nguồn đang duyệt. Không được tùy tiện dùng một global mutable map hoặc array bên ngoài rồi để mọi tasks cùng sửa.

### 8.2. Dùng collector mutable đúng cách

`Collectors.reducing` với immutable `Totals` dễ hiểu, nhưng có thể tạo một object `Totals` cho nhiều lần cộng. Với một tập lớn, có thể dùng **custom downstream collector** có accumulation state mutable **riêng cho từng container**, ví dụ:

~~~java
static final class TotalsBuffer {
    long sum;
    long count;

    void add(Order o) {
        sum = Math.addExact(sum, o.amountCents());
        count = Math.addExact(count, 1L);
    }

    TotalsBuffer merge(TotalsBuffer other) {
        sum = Math.addExact(sum, other.sum);
        count = Math.addExact(count, other.count);
        return this;
    }

    Totals finish() {
        return new Totals(sum, count);
    }
}

// Trích đoạn nằm trong một class có định nghĩa Order và Totals.
Collector<Order, TotalsBuffer, Totals> collector =
        Collector.of(
                TotalsBuffer::new,
                TotalsBuffer::add,
                TotalsBuffer::merge,
                TotalsBuffer::finish);

Map<Boolean, Totals> result = orders.parallelStream()
        .collect(Collectors.partitioningBy(
                Order::isConfirmed, collector));
~~~

Điều quan trọng:

- Mỗi `TotalsBuffer` thuộc về việc tích lũy của collector, **không phải một biến static dùng chung**.
- `merge` gộp hai states theo đúng `sum/count` và trả container kết quả.
- Không thêm đặc tính `CONCURRENT` chỉ vì muốn “nhanh hơn”: nếu một container bị nhiều thread đồng thời mutate, các trường `long` trên không có synchronization.
- Không đưa buffer đang mutable cho consumer như kết quả hoàn chỉnh; `finisher` tạo immutable `Totals`.
- `Math.addExact` phát hiện overflow; giả thiết số tiền cùng currency và miền phép cộng hợp lệ vẫn phải được bảo vệ.
- Source object `Order` không bị sửa trong accumulator/predicate.

Với số group ít (đặc biệt chỉ có hai Boolean keys), mutable downstream accumulator có thể tiết kiệm allocation. Nhưng cũng cần đo contention, overhead của parallel tasks và số phần tử; không mặc định nhanh hơn `reducing`.

### 8.3. Một `partitioningBy` không thay thế phân loại có nhiều trạng thái

Hai Boolean keys không thể biểu diễn đồng thời `INVALID`, `DUPLICATE`, `FILTERED` và `ELIGIBLE` như bốn nhánh tách biệt mà không mất thông tin. Có thể dùng `partitioningBy` **sau** những bước khác:

~~~text
Raw rows
    -> validate / quarantine invalid
    -> dedup or select current revision
    -> partitioningBy(Order::isConfirmed)
         true  -> summarize confirmed
         false -> summarize not-confirmed
~~~

Nếu cần kiểm toán đầy đủ, ledger có thể là:

\[
scanned=invalid+duplicate+notConfirmed+confirmed,
\]

theo thứ tự phân loại đã chọn và với các nhóm **không giao nhau**. Khi đó `partitioningBy` chỉ bảo toàn `confirmed+notConfirmed` **trên input đã validate và dedup**, không trực tiếp trên mọi raw record.

## 9. Ví dụ Java 17 tự chứa: chia hai nhánh, đối soát và gộp partition

Ví dụ này mô phỏng batch `orders-cut-2026-11-29` gồm ba partition nguồn. Nó kiểm tra:

1. **Manifest coverage:** có đúng `P0,P1,P2` và đúng số dòng từng partition được kỳ vọng theo fixture.
2. **Entity uniqueness:** một `(tenantId,orderId)` chỉ xuất hiện một lần trong snapshot current-state.
3. **Default collector:** chia List<Order> thành hai nhóm true/false.
4. **Downstream counting:** có 9 true và 3 false, tổng là 12.
5. **Downstream reducing:** true `(15500,9)`, false `(2200,3)`.
6. **Nested grouping:** nhánh true chia theo tenant/region có bốn nhóm đúng bảng tham chiếu.
7. **Parallel equivalence:** result từ `parallelStream()` tương đương result tuần tự.
8. **Partition merge:** tính hai Totals trên mỗi source partition rồi merge thành result toàn bộ.
9. **Empty branch:** hai khóa Boolean luôn tồn tại ngay cả khi collector nhận input rỗng.
10. **Retry/duplicate partition:** một source partition lặp ID bị chặn trước khi gộp.

**Phạm vi minh họa:** mọi record đã được normalize và được xác định là một current-state order duy nhất. Chưa có database, actual source manifest, durable checkpoint hoặc sink transaction. Những kiểm tra hardcoded trong `main` là **bộ dữ liệu tham chiếu để học**, không thay thế một nguồn control totals có thẩm quyền trong production.

### 9.1. Lưu thành `PartitioningByExample.java`

~~~java
import java.util.*;
import java.util.stream.*;

public final class PartitioningByExample {
    private PartitioningByExample() {}

    public enum Status { CONFIRMED, CANCELED, PENDING }

    public record Order(
            String orderId,
            String tenantId,
            String region,
            long amountCents,
            Status status) {

        public Order {
            if (orderId == null || orderId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || region == null || region.isBlank()
                    || status == null || amountCents < 0) {
                throw new IllegalArgumentException(
                        "Invalid normalized order");
            }
        }

        public boolean isConfirmed() {
            return status == Status.CONFIRMED;
        }
    }

    public record OrderKey(
            String tenantId, String orderId) {}

    public record GroupKey(
            String tenantId, String region) {}

    public record Partition(
            String id, List<Order> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                        "Blank partition ID");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other, "other");
            return new Totals(
                    Math.addExact(
                            sumCents, other.sumCents()),
                    Math.addExact(
                            count, other.count()));
        }
    }

    private static final Totals ZERO =
            new Totals(0L, 0L);

    public static Map<Boolean, Totals> summarize(
            Stream<Order> source) {
        return source.collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.reducing(
                        ZERO,
                        o -> new Totals(
                                o.amountCents(), 1L),
                        Totals::plus)));
    }

    private static Map<Boolean, Map<GroupKey, Totals>>
    byBranchAndGroup(Stream<Order> source) {

        return source.collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.groupingBy(
                        o -> new GroupKey(
                            o.tenantId(), o.region()),
                        Collectors.reducing(
                            ZERO,
                            o -> new Totals(
                                o.amountCents(), 1L),
                            Totals::plus))));
    }

    // Simulate a separately defined input manifest:
    // each partition has exactly four current-state rows.
    private static final Map<String, Integer> MANIFEST =
            Map.of("P0", 4, "P1", 4, "P2", 4);

    public static void validateSnapshot(
            List<Partition> partitions) {

        Objects.requireNonNull(partitions, "partitions");

        Set<String> ids = new HashSet<>();
        Set<OrderKey> entities = new HashSet<>();

        for (Partition p : partitions) {
            if (!ids.add(p.id())) {
                throw new IllegalStateException(
                        "Repeated source partition " + p.id());
            }

            Integer expectedRows = MANIFEST.get(p.id());
            if (expectedRows == null
                    || p.rows().size() != expectedRows) {
                throw new IllegalStateException(
                        "Unexpected rows/partition: " + p.id());
            }

            for (Order o : p.rows()) {
                if (!entities.add(new OrderKey(
                        o.tenantId(), o.orderId()))) {
                    throw new IllegalStateException(
                            "Repeated current-state entity "
                                    + o.orderId());
                }
            }
        }

        if (!ids.equals(MANIFEST.keySet())) {
            throw new IllegalStateException(
                    "Missing source partition");
        }
    }

    private static Order row(
            String id,
            String tenant,
            String region,
            long cents,
            Status status) {
        return new Order(id, tenant, region, cents, status);
    }

    public static List<Partition> sample() {
        return List.of(
            new Partition("P0", List.of(
                row("O01", "A", "HCM", 1000,
                        Status.CONFIRMED),
                row("O02", "A", "HN", 2000,
                        Status.CONFIRMED),
                row("O03", "A", "HCM", 500,
                        Status.CANCELED),
                row("O04", "A", "HCM", 0,
                        Status.CONFIRMED))),
            new Partition("P1", List.of(
                row("O05", "B", "HN", 3000,
                        Status.CONFIRMED),
                row("O06", "B", "HN", 1000,
                        Status.CANCELED),
                row("O07", "B", "HN", 4000,
                        Status.CONFIRMED),
                row("O08", "B", "HCM", 1500,
                        Status.CONFIRMED))),
            new Partition("P2", List.of(
                row("O09", "A", "HN", 1000,
                        Status.CONFIRMED),
                row("O10", "A", "HCM", 500,
                        Status.CONFIRMED),
                row("O11", "B", "HCM", 700,
                        Status.PENDING),
                row("O12", "B", "HN", 2500,
                        Status.CONFIRMED))));
    }

    // Merge partials from disjoint, authoritative partitions.
    public static Map<Boolean, Totals> mergePartitions(
            List<Partition> partitions) {

        validateSnapshot(partitions);

        Map<Boolean, Totals> all = new HashMap<>();
        all.put(true, ZERO);
        all.put(false, ZERO);

        for (Partition part : partitions) {
            Map<Boolean, Totals> local =
                    summarize(part.rows().stream());

            all.merge(
                    true, local.get(true), Totals::plus);
            all.merge(
                    false, local.get(false), Totals::plus);
        }

        return Map.copyOf(all);
    }

    private static Totals sumGroups(
            Map<GroupKey, Totals> groups) {
        return groups.values().stream()
                .reduce(ZERO, Totals::plus);
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Partition> partitions = sample();
        validateSnapshot(partitions);

        List<Order> orders = partitions.stream()
                .flatMap(p -> p.rows().stream())
                .toList();

        Map<Boolean, List<Order>> split = orders.stream()
                .collect(Collectors.partitioningBy(
                        Order::isConfirmed));

        Map<Boolean, Long> counts = orders.stream()
                .collect(Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.counting()));

        Map<Boolean, Totals> sequential =
                summarize(orders.stream());
        Map<Boolean, Totals> parallel =
                summarize(orders.parallelStream());
        Map<Boolean, Totals> fromPartitions =
                mergePartitions(partitions);

        Map<Boolean, Map<GroupKey, Totals>> grouped =
                byBranchAndGroup(orders.parallelStream());

        // Projection: save only IDs, not Order references.
        Map<Boolean, List<String>> ids = orders.stream()
                .collect(Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.mapping(
                        Order::orderId, Collectors.toList())));

        // A snapshot with unmodifiable lists per branch.
        Map<Boolean, List<Order>> readOnlyBranches =
                orders.stream().collect(
                    Collectors.partitioningBy(
                        Order::isConfirmed,
                        Collectors.collectingAndThen(
                            Collectors.toList(),
                            List::copyOf)));

        // Both Boolean keys exist even for empty input.
        Map<Boolean, Long> empty = Stream.<Order>empty()
                .collect(Collectors.partitioningBy(
                        Order::isConfirmed,
                        Collectors.counting()));

        // Max with deterministic tie-break by orderId.
        Comparator<Order> byAmountThenId =
                Comparator.comparingLong(
                        Order::amountCents)
                    .thenComparing(Order::orderId);

        Map<Boolean, Optional<Order>> largest =
                orders.stream().collect(
                    Collectors.partitioningBy(
                        Order::isConfirmed,
                        Collectors.maxBy(byAmountThenId)));

        Map<Boolean, Totals> expectedTotals =
                Map.of(
                    true, new Totals(15500L, 9L),
                    false, new Totals(2200L, 3L));

        Map<GroupKey, Totals> expectedTrueGroups =
                Map.of(
                    new GroupKey("A", "HCM"),
                        new Totals(1500L, 3L),
                    new GroupKey("A", "HN"),
                        new Totals(3000L, 2L),
                    new GroupKey("B", "HCM"),
                        new Totals(1500L, 1L),
                    new GroupKey("B", "HN"),
                        new Totals(9500L, 3L));

        check(orders.size() == 12,
                "Wrong source row count");
        check(split.containsKey(true)
                        && split.containsKey(false),
                "Missing Boolean partition");
        check(split.get(true).size() == 9
                        && split.get(false).size() == 3,
                "Wrong branch sizes");
        check(counts.equals(Map.of(true, 9L, false, 3L)),
                "Wrong downstream counts");
        check(sequential.equals(expectedTotals),
                "Wrong sum/count by branch");
        check(parallel.equals(sequential),
                "Parallel result differs");
        check(fromPartitions.equals(sequential),
                "Merged partition totals differ");

        check(grouped.get(true).equals(expectedTrueGroups),
                "Wrong groups inside true branch");
        check(sumGroups(grouped.get(true))
                        .equals(sequential.get(true)),
                "True groups contradict total");
        check(sumGroups(grouped.get(false))
                        .equals(sequential.get(false)),
                "False groups contradict total");

        check(ids.get(true).size() == 9
                        && ids.get(false).size() == 3,
                "Projected IDs lost rows");
        check(readOnlyBranches.get(true).size() == 9,
                "Read-only branch lost rows");
        check(empty.containsKey(true)
                        && empty.containsKey(false)
                        && empty.get(true) == 0L
                        && empty.get(false) == 0L,
                "Empty partition contract violated");

        check(largest.get(true).orElseThrow()
                        .orderId().equals("O07"),
                "Wrong confirmed max");
        check(largest.get(false).orElseThrow()
                        .orderId().equals("O06"),
                "Wrong not-confirmed max");

        boolean duplicatePartitionRejected = false;
        try {
            validateSnapshot(List.of(
                    partitions.get(0),
                    partitions.get(1),
                    partitions.get(1)));
        } catch (IllegalStateException expected) {
            duplicatePartitionRejected = true;
        }
        check(duplicatePartitionRejected,
                "Duplicate source partition was accepted");

        long rawAmount = orders.stream()
                .map(Order::amountCents)
                .reduce(0L, Math::addExact);
        long branchAmount = Math.addExact(
                sequential.get(true).sumCents(),
                sequential.get(false).sumCents());
        check(rawAmount == 17700L
                        && rawAmount == branchAmount,
                "Physical input sum not conserved");

        System.out.println("RAW_ROWS=" + orders.size());
        System.out.println(
                "TRUE_COUNT=" + counts.get(true));
        System.out.println(
                "FALSE_COUNT=" + counts.get(false));
        System.out.println(
                "TRUE_SUM_CENTS="
                        + sequential.get(true).sumCents());
        System.out.println(
                "FALSE_SUM_CENTS="
                        + sequential.get(false).sumCents());
        System.out.println(
                "BRANCHES=" + sequential.size());
        System.out.println(
                "TRUE_GROUPS=" + grouped.get(true).size());
        System.out.println(
                "PARALLEL_EQ_SEQUENTIAL="
                        + parallel.equals(sequential));
        System.out.println(
                "PARTITIONS_EQ_SEQUENTIAL="
                        + fromPartitions.equals(sequential));
        System.out.println(
                "EMPTY_KEYS_BOTH_PRESENT="
                        + empty.keySet().equals(Set.of(true, false)));
        System.out.println(
                "DUPLICATE_PARTITION_REJECTED="
                        + duplicatePartitionRejected);

        Comparator<GroupKey> groupOrder =
                Comparator.comparing(GroupKey::tenantId)
                        .thenComparing(GroupKey::region);

        grouped.get(true).entrySet().stream()
                .sorted(Map.Entry.comparingByKey(groupOrder))
                .forEach(e -> System.out.println(
                        e.getKey() + "=" + e.getValue()));

        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.2. Kết quả kỳ vọng của `main`

~~~text
RAW_ROWS=12
TRUE_COUNT=9
FALSE_COUNT=3
TRUE_SUM_CENTS=15500
FALSE_SUM_CENTS=2200
BRANCHES=2
TRUE_GROUPS=4
PARALLEL_EQ_SEQUENTIAL=true
PARTITIONS_EQ_SEQUENTIAL=true
EMPTY_KEYS_BOTH_PRESENT=true
DUPLICATE_PARTITION_REJECTED=true
GroupKey[tenantId=A, region=HCM]=Totals[sumCents=1500, count=3]
GroupKey[tenantId=A, region=HN]=Totals[sumCents=3000, count=2]
GroupKey[tenantId=B, region=HCM]=Totals[sumCents=1500, count=1]
GroupKey[tenantId=B, region=HN]=Totals[sumCents=9500, count=3]
CHECKS=PASS
~~~

`Map<Boolean,...>` không cam kết thứ tự duyệt hai Boolean keys, nên chương trình **in từng metric theo key** rồi chủ động sort GroupKey khi xuất danh sách nhóm. Vì `List<Order>` đầu vào là ordered, ví dụ `ids.get(true)` cũng giữ encounter order cho collector có hành vi ordered thích hợp; không lấy thứ tự này làm business revision order nếu nguồn thực tế đã unordered.

### 9.3. Ý nghĩa của từng bước kiểm tra

- `split` chứng minh `partitioningBy` giữ cả hai nhánh.
- `counts` chứng minh `9+3=12`; chỉ là bất biến **input đã vào collector**.
- `summarize` dùng downstream `reducing` tạo trạng thái `Totals` gồm sum/count.
- `byBranchAndGroup` minh họa **lồng collectors**; kiểm tra per-group phát hiện sai phân bổ mà tổng toàn cục có thể không phát hiện.
- `parallel` so đầu ra theo giá trị với xử lý tuần tự; không dùng thứ tự iterating `Map`.
- `fromPartitions` tổng hợp partials có cùng logic; `validateSnapshot` ngăn thiếu/trùng source partition và current-order key trong fixture.
- `readOnlyBranches` tạo list không cho sửa trực tiếp, nhưng dữ liệu sâu vẫn phải đủ bất biến.
- `empty` chứng minh collector trả **cả hai khóa** khi không có record.
- `largest` minh họa xử lý `Optional` và tie-breaker.
- Kiểm tra tổng amount 17.700 chứng minh sum của hai nhánh bằng sum của những dòng đã đọc; **không** phải một chứng cứ độc lập rằng nguồn nghiệp vụ đã đầy đủ.

### 9.4. Ranh giới mà ví dụ không giải quyết

- Một danh sách Java bất biến và `Map.copyOf` **không phải snapshot dữ liệu nguồn bền vững**.
- `MANIFEST` được hardcode theo fixture; production cần manifest/offset ranges/checksums có thẩm quyền từ hệ thống nguồn.
- Không có event-time windows, watermark, grace period, state TTL hoặc late data correction trong code.
- Không có actual database sink, atomic publication, transaction hay source checkpoint.
- Snapshot mẫu không chứa duplicate/revision; production phải xử lý chúng theo entity grain **trước** khi tính tổng.
- Code không chứng minh mọi workload có hiệu năng tốt hơn với `parallelStream`; nó chỉ kiểm chứng ngữ nghĩa với bộ dữ liệu đã cho.
- Kết quả `CHECKS=PASS` trong code là kiểm thử của ví dụ, **không phải Content QA chuyên môn STEP 6**.

## 10. Những bẫy khi thay downstream collector

### 10.1. Đừng nhầm `counting` với `summingLong`

~~~java
Map<Boolean, Long> countByFlag =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.counting()));
~~~

`countByFlag.get(true)` là số **record** true, không phải tổng amount. Nếu muốn giá trị tiền, `summingLong` hoặc `Totals` cần được áp riêng. Trong ví dụ, `count=9` và `sum=15500` là hai chỉ số độc lập; đơn amount 0 minh họa rõ vì sao chúng khác nhau.

### 10.2. `averagingLong` trả double, không trả `(sum,count)`

~~~java
Map<Boolean, Double> averages =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.averagingLong(
                        Order::amountCents)));
~~~

`averagingLong` thuận tiện để xem average của một nhánh hữu hạn, nhưng không nên dùng **average mỗi partition rồi cộng/average chúng** để suy global average. Khi cần merge/retry/window updates, giữ `Totals(sum,count)` và chia **sau khi gộp**.

Ví dụ:

\[
Average_{\mathrm{true}}=\frac{15500}{9}\approx 1722.22.
\]

Nếu số lượng record của hai source partitions khác nhau, average của averages sẽ lệch về phía partition nhỏ. Một downstream chỉ trả `double` cũng đã bỏ mất denominator cần thiết để đối soát.

### 10.3. Downstream không làm cho nhánh false trở thành lý do từ chối

`false` có thể gồm CANCELED, PENDING, hoặc những trạng thái hợp lệ khác. Nếu muốn báo cáo đầy đủ:

~~~java
Map<Boolean, Map<Status, Long>> reasons =
        orders.stream().collect(
            Collectors.partitioningBy(
                Order::isConfirmed,
                Collectors.groupingBy(
                    Order::status,
                    Collectors.counting())));
~~~

Dù vậy, tên “reasons” chỉ có nghĩa **lý do không được xác nhận theo status**, không phải lỗi dữ liệu chung. Dữ liệu invalid/null đã phải đi nhánh quality validation riêng.

### 10.4. Không lưu `Map<Boolean,List<Order>>` vô thời hạn nếu chỉ cần summary

Mỗi nhánh List có thể giữ tham chiếu tới mọi `Order`. Với hàng triệu record, điều này tốn bộ nhớ và tăng áp lực GC. Nếu mục đích chỉ là thống kê hai nhóm:

~~~java
Map<Boolean, Totals> compact =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.reducing(
                        ZERO,
                        o -> new Totals(o.amountCents(), 1),
                        Totals::plus)));
~~~

Bộ nhớ cho kết quả chỉ có **hai Totals**, không tăng theo số record đầu vào; nhưng bản thân source `orders` và object trung gian vẫn có chi phí. Nếu downstream là nested grouping, bộ nhớ tăng theo số **GroupKey** có mặt, không chỉ theo hai Boolean keys.

### 10.5. Downstream mutable state không có nghĩa an toàn nếu dùng global state

`collect` cho phép mutable accumulation **theo đúng hợp đồng Collector**. Nhưng code dưới đây không an toàn trong parallel stream:

~~~java
Map<String, Long> global = new HashMap<>();

orders.parallelStream().forEach(o -> {
    String branch = o.isConfirmed() ? "true" : "false";
    global.merge(branch, 1L, Long::sum);
});
~~~

`HashMap` không thread-safe cho cập nhật đồng thời. Dùng `partitioningBy(...,counting())` để framework quản lý accumulation/combining theo đúng abstraction. Nếu chuyển sang `ConcurrentHashMap` cũng chưa giải quyết tính đúng của source cut, duplicate, delivery semantics hoặc atomic snapshot.


## 11. Batch processing: phân nhánh không thể thay bước đối soát nguồn

Ở batch hữu hạn, `partitioningBy` rất tiện để lấy danh sách đạt/không đạt trong **một lần xử lý tập đã đọc**. Nhưng cần phân biệt:

1. **Đã đọc bao nhiêu raw records?**
2. **Bao nhiêu record qua validation?**
3. **Bao nhiêu record bị dedup hoặc chọn revision khác?**
4. **Bao nhiêu phần tử còn lại vào collector?**
5. **Bao nhiêu phần tử phân vào true/false?**
6. **Bao nhiêu output rows được công bố?**

Đặc biệt, output có thể là **hai summaries** (hai Boolean keys) dù 12 records đã vào collector; không được nhầm số dòng output với số dòng nguồn.

### 11.1. Ledger đúng phạm vi

Giả sử raw source có 15 dòng vật lý:

~~~text
rawScanned        = 15
invalid           = 1
duplicate         = 2
normalizedUnique  = 12
partitionTrue     = 9
partitionFalse    = 3
~~~

Hai đẳng thức cần kiểm chứng độc lập:

\[
15=1+2+12
\]

và

\[
12=9+3.
\]

**Đây là ví dụ ledger mở rộng**, không phải `sample()` có 15 dòng. `sample()` trong Java ở mục 9 đã nhận trực tiếp **12 current-state orders hợp lệ**, không có invalid hay duplicate.

Những lỗi thường gặp:

- Đếm `invalid` cả ở nhánh false **và** một nhánh quarantine riêng, khiến tổng cộng hai lần.
- Bỏ duplicate nhưng không ghi `duplicateCount`, khiến số input/accepted không giải thích được.
- Dùng `falseCount` như tên gọi “tất cả dữ liệu lỗi” dù false chỉ biểu diễn `status!=CONFIRMED`.
- Không có source manifest rồi lấy `true+false==rows.size()` làm bằng chứng đã đọc đủ file.

### 11.2. Batch có nhiều source partitions

Nếu input gồm P0/P1/P2:

~~~text
P0 -> partitioningBy(predicate, reducing(Totals))
P1 -> partitioningBy(predicate, reducing(Totals))
P2 -> partitioningBy(predicate, reducing(Totals))
                         |
                         v
                  Merge true with true,
                  false with false
                         |
                         v
                Global reconciliation
~~~

Khi merge, **không** gọi lại predicate trên **partial Totals**; partial đã là summaries của những record được phân nhánh. Chỉ dùng phép gộp `Totals::plus` đúng kiểu.

Đoạn ý tưởng:

~~~java
Map<Boolean, Totals> result = new HashMap<>();
result.put(true, new Totals(0, 0));
result.put(false, new Totals(0, 0));

for (Partition part : committedPartitions) {
    Map<Boolean, Totals> partial =
            summarize(part.rows().stream());
    result.merge(true, partial.get(true), Totals::plus);
    result.merge(false, partial.get(false), Totals::plus);
}
~~~

Các `committedPartitions` phải **không chồng lặp và bao phủ đủ source cut**. Chỉ phép gộp đúng toán học chưa bảo đảm các partial đến từ đúng manifest hoặc đúng rule version.

### 11.3. Khi nào lưu cả List true/false?

- Cần **route từng record** sang hai downstream sinks khác nhau.
- Cần audit/troubleshoot những record false và còn đủ memory.
- Cần tách lô nhỏ để xử lý riêng ngay sau khi collect.

Khi chỉ cần counters, amount summaries hoặc một vài nhóm, hãy sử dụng downstream collectors để tránh giữ mọi record. Với input rất lớn, materialize toàn bộ `Map<Boolean,List<Order>>` có thể là một quyết định không cần thiết và gây áp lực heap/backpressure.

### 11.4. Publication phải có ranh giới riêng

Giả sử `true` được gửi sang sink chính, `false` sang audit store. Nếu ghi `true` thành công rồi `false` thất bại, job không thể tự tuyên bố cả hai output đã commit thành công. Cần chính sách:

- Có bắt buộc lưu false/audit bền vững trước khi commit source offset không?
- Có cần transaction nhiều sinks hoặc cơ chế outbox/checkpoint không?
- Retry có làm append duplicate ở một sink không?
- Kết quả true có được công bố FINAL khi ledger false chưa persist không?

**Hai nhánh trong một Map không tự tạo một transaction hai sinks.**

## 12. Streaming và micro-batch: `partitioningBy` là phép tính trên một tập đã chốt

Một **Java Stream** tạo từ một List hữu hạn có thể dùng `partitioningBy` ngay. Nhưng một event stream sống lâu thường có:

- Source offsets và phân vùng log.
- Keyed state, revision, dedup, TTL.
- Event time, processing time và watermark.
- Cửa sổ thời gian, allowed lateness, timer.
- Checkpoint/restore và logic sink commit.

Java `Collectors.partitioningBy` **không tự cung cấp** các thành phần đó.

### 12.1. Phân nhánh mỗi micro-batch

Một micro-batch có thể chứa 1.000 event đã parse. Sau validation, dùng:

~~~java
Map<Boolean, Totals> batchTotals =
        batch.stream().collect(
            Collectors.partitioningBy(
                Event::isEligible,
                Collectors.reducing(
                    new Totals(0, 0),
                    e -> new Totals(
                            e.amountCents(), 1),
                    Totals::plus)));
~~~

Đoạn code là **ý tưởng** với `Event` có các phương thức cần thiết và `Totals` được định nghĩa trước đó.

Nếu `batchTotals.get(true)` là **đóng góp mới**, có thể gộp với state trước bằng phép cộng khi input ranges không trùng và nghiệp vụ là additive. Nếu nó là **ảnh trạng thái hiện hành của cùng entity đã xử lý trước**, cộng lần nữa sẽ double-count.

### 12.2. Retries và duplicate events

Giả sử event E01 ở micro-batch 10 được xử lý xong nhưng checkpoint thất bại, sau restart engine nhận lại E01.

~~~text
Batch 10 (attempt 1): E01 -> true, +1000
Batch 10 (attempt 2): E01 -> true, +1000
~~~

`partitioningBy` đưa E01 vào true đúng cả hai lần, nhưng **không có idempotency** giữa hai attempts. Nếu reducer cộng cả hai partial, output tăng thừa 1000.

Giải pháp phụ thuộc source/state/sink: event-ID dedup, source offset và state checkpoint nhất quán, keyed update có revision guard hoặc transactional/idempotent sink. Một phép `collect` hợp lệ không giải quyết được duplication của dữ liệu **ngoài phạm vi lần collect**.

### 12.3. Event-time window cần chọn mốc đầu và cuối

Với cửa sổ:

\[
W=[startInclusive,endExclusive),
\]

một predicate event time:

~~~java
Predicate<Event> inWindow =
        e -> !e.eventTime().isBefore(start)
                && e.eventTime().isBefore(end);
~~~

chỉ cho phép chia **tập event hữu hạn đang có** thành hai nhóm “nằm trong/ngoài window”. Nó không quản lý watermark hoặc bổ sung event đến muộn từ tương lai. Nếu giữ quá nhiều windows, dùng keyed state/window API thích hợp, không quét toàn bộ historical events rồi `partitioningBy` lại mỗi giây.

Một event nằm đúng `endExclusive` thuộc window kế tiếp, không thuộc window hiện tại. Nếu phân theo ngày ở `Asia/Ho_Chi_Minh`, chốt `ZoneId` và chuyển mốc ngày sang `Instant` có thứ tự; không so chuỗi ngày hoặc lấy `Instant.now()` khác nhau giữa workers.

### 12.4. Late data và correction

Một window đã phát `trueCount=50`, sau đó nhận late event hợp lệ:

- Nếu policy cho phép update: state cần tăng count và xuất bản result version mới hoặc delta có operation ID.
- Nếu beyond-grace: side-output/quarantine hoặc backfill/correction theo contract.
- Nếu event là **revision của entity cũ**: cần retract contribution cũ và áp contribution mới, không chỉ cộng vào true.
- Nếu trạng thái đổi `CANCELED→CONFIRMED`: một entity chuyển từ false sang true; cần giải quyết state trước khi cập nhật counters.

Hai Boolean summaries tính từ **mỗi micro-batch** không phải tự nhiên là current totals của một window. Cần nhất quán giữa source positions, keyed state và output publication.

### 12.5. Backpressure và memory

`partitioningBy(Predicate)` với downstream `toList()` sẽ giữ references tới mọi record của batch. Nếu producer tạo batch nhanh hơn consumer gửi cả true/false xuống sinks, queue lớn có thể gây out-of-memory. Cần giới hạn kích thước batch, bounded queue, rate limiting và downstream aggregation gọn, thay vì materialize toàn bộ lịch sử vô hạn.

## 13. Xử lý phân tán: Boolean partition khác physical partition

Tên **`partitioningBy`** dễ gây nhầm với **partitioning dữ liệu theo shard** trong distributed systems.

| Khái niệm | Ý nghĩa |
| --- | --- |
| `Collectors.partitioningBy` | Chia những phần tử **trong một Java Stream** thành hai Boolean groups |
| Source partition | Shard/log partition/file-range do hệ thống nguồn quản lý |
| Key partition/shuffle | Chuyển records cùng key đến worker owner để join/dedup/group |
| Output partition | Cách sink lưu hoặc phân vùng file/bảng kết quả |
| Business partition | Phạm vi như tenant, date hoặc region |

`Collectors.partitioningBy` không tự điều phối nhiều JVM, không tạo Kafka partitions, không phân phối dữ liệu theo hash key, và không đảm bảo tất cả records của một entity đến cùng worker.

### 13.1. False/true của worker không phải full global result

Worker A có thể có:

~~~text
sourcePartition P0 -> {true: (3000,3), false: (500,1)}
~~~

Worker B:

~~~text
sourcePartition P1 -> {true: (8500,3), false: (1000,1)}
~~~

Worker C:

~~~text
sourcePartition P2 -> {true: (4000,3), false: (700,1)}
~~~

Chỉ sau khi coordinator xác minh đủ `P0,P1,P2` và gộp mỗi partial **đúng một lần**, kết quả mới là:

~~~text
{true: (15500,9), false: (2200,3)}
~~~

Nếu P2 thiếu, các partial còn lại có thể tự cân bằng nhưng global result vẫn thiếu. Nếu P1 retry tạo hai partial cùng scope, cộng cả hai sẽ làm tăng sai cả sum và count.

### 13.2. Sum/count có tính kết hợp nhưng không idempotent

Với `Totals(sum,count)`:

\[
(s_1,c_1)\oplus(s_2,c_2)
=(s_1+s_2,c_1+c_2).
\]

Trong miền số chính xác không overflow, phép gộp là associative và có identity `(0,0)`. Nhưng:

\[
x\oplus x \neq x
\]

nói chung, vì một partial bị cộng hai lần thành **hai đóng góp**. Do đó phải phân biệt:

- **Associativity:** đổi cách đặt ngoặc gộp mà không đổi kết quả.
- **Commutativity:** đổi thứ tự partial mà không đổi kết quả.
- **Idempotency:** xử lý lại cùng logical partial mà **không** thay kết quả đã commit.

`partitioningBy` không cung cấp idempotency xuyên các lần chạy. Nó chỉ xác định hai nhánh trong từng lần collect.

### 13.3. Repartition và hot key

Nếu rescale tách P1 thành P1a/P1b, coordinator phải cập nhật manifest/generation để không gộp P1 cũ **cùng lúc** với hai phần mới có cùng dữ liệu.

Nếu một vùng/tenant có 90% records, nested `groupingBy` có thể gặp hot key khi giảm các partial theo region. `partitioningBy` chỉ có hai Boolean buckets và không giải quyết skew theo business key. Có thể cần local pre-aggregation, partitioner theo entity key, load regulation và chiến lược sharding; khi làm vậy vẫn phải giữ phép gộp và correction semantics.

### 13.4. Fencing writer cũ

Worker A mất lease sau pause dài, worker B tiếp quản source partition và publish result version mới. A tỉnh lại và cố commit partial cũ. Nếu sink/coordinator không kiểm tra owner epoch, source cut và result version, A có thể ghi đè dữ liệu mới. Kiểm tra `Map<Boolean,Totals>` nội bộ của A là đúng **không chứng minh A còn quyền công bố**.

## 14. Hiệu năng và memory: downstream collector quyết định nhiều hơn hai khóa Boolean

Với input n record, đánh giá predicate thường có chi phí tuyến tính theo n, cộng thêm chi phí downstream. Nhưng allocation và state phụ thuộc mạnh vào **collector phía dưới**.

| Downstream | State/output cần giữ | Đánh đổi |
| --- | --- | --- |
| Không downstream tường minh | Hai `List<T>` chứa các references | Cần giữ mọi phần tử, thuận tiện route |
| `counting()` | Hai counters | Rất gọn, không giữ record |
| `summingLong()` | Hai long sums | Gọn nhưng cần xét overflow |
| `reducing(Totals)` | Hai aggregate states + objects trung gian | Dễ chứng minh sum/count đúng |
| Custom `Collector.of` cho mutable buffer | Hai buffers nội bộ + finished states | Giảm allocation có thể, cần combiner đúng |
| `mapping(...,toList())` | Hai lists của giá trị chiếu | Có thể giảm retained payload nhưng vẫn O(n) |
| `groupingBy(...)` | Hai maps với tổng số group keys | Memory tăng theo key cardinality |
| `maxBy(...)` | Hai `Optional<T>` | Không giữ mọi record; cần tie-breaker |
| `collectingAndThen(toList(),List::copyOf)` | Hai lists đã chốt | Thêm copy, shallow, cần memory |

### 14.1. Không mặc định `parallelStream()` nhanh hơn

`parallelStream()` có chi phí chia task, scheduling, combining và memory. Với input vài chục hoặc vài trăm dòng, overhead có thể lớn hơn lợi ích. Với millions records, hiệu quả còn phụ thuộc:

- Độ phức tạp predicate.
- Chi phí per-record mapping/validation.
- Kiểu nguồn và khả năng split.
- Số cores, contention với tasks khác.
- Memory allocation của downstream reducer.
- Cardinality/hot keys trong nested grouping.
- Yêu cầu giữ encounter order.
- Throughput downstream và backpressure.
- Overflow/rounding khi thay merge tree.

Không lấy một ví dụ 12 records làm benchmark cho production. Đo trên workload thực tế, warmup JVM, kiểm tra GC/allocation, p95 latency và **đối soát cùng kết quả** trước khi so tốc độ.

### 14.2. Hai lần `filter` so với một lần `partitioningBy`

Nếu cần cả hai nhánh, bạn có thể viết:

~~~java
List<Order> yes = orders.stream()
        .filter(Order::isConfirmed)
        .toList();

List<Order> no = orders.stream()
        .filter(o -> !o.isConfirmed())
        .toList();
~~~

Code này duyệt input **hai lần** và đánh giá hai điều kiện. Với List bất biến và predicate thuần, kết quả hợp lệ; nếu nguồn là một stream **chỉ dùng một lần** hoặc có state/side effect, không dùng lại cùng `Stream` object cho terminal thứ hai.

`partitioningBy` thường diễn đạt rõ hơn và duyệt input một lần khi **cần cả hai nhánh**. Nhưng nếu chỉ cần nhánh true, `filter` thường rẻ/rõ hơn vì không materialize nhánh false.

### 14.3. Thứ tự phần tử

Với một **ordered stream**, mặc định phân hoạch vào List giữ encounter-order semantics của các phần tử trong mỗi nhánh khi collector/downstream phù hợp. Nhưng `Map<Boolean,...>` **không cung cấp thứ tự keys theo business meaning**. Nếu code xuất kết quả thành file deterministic, truy cập `get(false)` và `get(true)` tường minh hoặc sort output keys.

Nếu nguồn unordered hoặc sử dụng một collector có `UNORDERED` semantics, không giả output list có cùng thứ tự như một nguồn có sequence cố định. Và **thứ tự encounter** không nhất thiết là source event-time/revision order; chúng có thể khác trong streaming.

### 14.4. Chốt kết quả trước khi handoff

`Map<Boolean,List<Order>>` trong bộ nhớ có thể chứa references tới các `Order` mutable; nếu producer tiếp tục sửa objects, consumer có thể thấy giá trị thay đổi sau collect. Nếu cần snapshot đọc an toàn, dùng immutable DTOs/records và defensive copy đúng ranh giới. `List.copyOf`/`Map.copyOf` là **shallow snapshots**, không thay một giao thức source cut/transaction của engine.


## 15. Đối soát đúng: nguồn, collector và công bố là ba lớp khác nhau

Một cặp `Map<Boolean,Totals>` cân bằng có thể vẫn sai nếu một source partition bị bỏ qua hoặc một event bị tính trùng trước khi collector chạy. Nên phân biệt:

| Lớp | Bằng chứng | Phát hiện được |
| --- | --- | --- |
| **Source coverage** | Snapshot ID, manifest, source ranges, expected counts/checksums | Thiếu hoặc trùng đầu vào trước collector |
| **Collector consistency** | `trueCount+falseCount=inputCount`, tổng theo nhánh/GroupKey | Sai phân loại hoặc bỏ đóng góp trong phần đã đọc |
| **Publication consistency** | Result version, transaction, commit ID/fencing, sink readback | Output bị nhân bản, ghi dở hoặc bị writer cũ ghi đè |

Nếu raw source có 15 bản ghi vật lý, 1 invalid, 2 duplicate và 12 current-state records hợp lệ, hai phương trình có thể là:

\[
15=1+2+12,\qquad12=9+3.
\]

Đây là **tình huống mở rộng**; ví dụ Java mục 9 đã nhận trực tiếp 12 dòng current-state hợp lệ nên không có bước invalid/dedup trong code.

### 15.1. Conservation theo count và sum

\[
InputCount=TrueCount+FalseCount.
\]

Nếu mọi input row có amount cùng currency và hợp lệ về số:

\[
InputAmount=TrueAmount+FalseAmount.
\]

Trong dữ liệu mẫu:

\[
12=9+3,\qquad17700=15500+2200.
\]

Bên trong nhánh true, nếu mỗi record chỉ thuộc một `GroupKey`:

\[
\sum_g count_g=9,\quad\sum_g sum_g=15500.
\]

**Không nhầm falseAmount=2200 với doanh thu chưa xác nhận**: false chứa cả CANCELED và PENDING; muốn số tiền pending phải phân theo status chi tiết.

### 15.2. Bảo toàn tổng không chứng minh business correctness

- Bỏ một đơn amount=0: sum không đổi, count sai.
- Bỏ một đơn 1000 và đếm trùng đơn khác 1000: sum giữ nguyên, uniqueness sai.
- Chuyển đơn HCM sang HN: global trueSum không đổi, per-region sai.
- Đảo true/false hai đơn có amount như nhau: sum mỗi nhánh vẫn có thể giống, business rule sai.
- Bỏ cả P2 trước khi collector: tổng của P0/P1 vẫn cân nhưng source thiếu.

Phải phối hợp **manifest, grain, entity uniqueness, counters, per-group results và result version**. Nếu join 1:N xảy ra trước partitioning, `trueCount+falseCount` là số **dòng sau join**, không nhất thiết là số đơn duy nhất.

## 16. Ma trận kiểm thử `partitioningBy`

| Trường hợp | Điều kiện PASS |
| --- | --- |
| 1..6, predicate số chẵn | True `[2,4,6]`, false `[1,3,5]` |
| Stream rỗng | Cả hai Boolean keys tồn tại |
| Input toàn true | False nhận downstream empty value |
| Input toàn false | True nhận downstream empty value |
| `counting` trên input rỗng | Hai counts bằng 0 |
| `maxBy` trên nhánh rỗng | `Optional.empty()` |
| CANCELED, PENDING | False khi predicate là CONFIRMED |
| Element `null` không hợp lệ | Validation từ chối trước collector |
| Amount âm trái business contract | Quarantine/reject, không ngầm gộp false |
| Đơn CONFIRMED amount=0 | True count tăng 1, sum tăng 0 |
| 12 đơn mẫu | True=9, false=3 |
| True/false sums | 15500/2200 cents |
| Source amount sum | 17700=15500+2200 |
| Mapping Order → orderId | Mỗi record vào đúng một danh sách ID |
| Lồng groupingBy | 4 true GroupKeys theo bảng |
| Per-group sum/count | Khớp branch Totals |
| `collectingAndThen(toList,List.copyOf)` | Không cho sửa List nhánh trực tiếp |
| Outer `Map` iteration order | Không phụ thuộc thứ tự keys |
| `parallelStream` | Summary bằng sequential trên input đã chốt |
| Predicate có shared mutable counter | Không dùng vì không non-interfering |
| Predicate dùng clock thay đổi | Chốt source/run cut |
| Custom downstream `Collector.of` | Supplier, accumulator, combiner, finisher đúng hợp đồng |
| Long sum quá miền | Detect overflow hoặc dùng kiểu số lớn hơn |
| Average | Dùng global sum/count, không lấy average of averages |
| Source P2 thiếu | Manifest coverage FAIL |
| P1 bị đưa hai lần sau retry | Không gộp hai logical partials |
| Duplicate OrderKey | Dedup/revision hoặc chặn trước collector |
| Join 1:N | Đối soát theo grain sau join |
| Cùng amount, khác currency | Không cộng trực tiếp |
| Window event time biên exclusive | Event đúng end thuộc window sau |
| Late event sau FINAL | Correction/side output theo contract |
| Crash sau sink trước source checkpoint | Không nhân side effects khi replay |
| Writer cũ mất lease | Fencing chặn commit |
| Chuyển 4→12 worker | Cùng source cut/rule cho cùng kết quả nghiệp vụ |
| Ghi hai nhánh vào hai sinks | Không coi toàn job FINAL khi một sink bắt buộc chưa commit |

### 16.1. Property-based tests

Một bộ generator nên tạo đủ các nhóm input: rỗng, toàn true, toàn false, status pha trộn, amount 0, duplicate và null (đưa qua validation), nhiều region, hot keys, và dữ liệu có source cuts/versions khác nhau.

Các tính chất đáng kiểm:

1. **Completeness theo occurrence:** với list hợp lệ, `true.size()+false.size()==input.size()`.
2. **Disjointness:** mỗi vị trí/phần tử đầu vào được phân vào đúng một nhánh; không dùng `Set` nếu hai input occurrences bằng nhau vẫn phải được đếm riêng.
3. **Predicate agreement:** mọi phần tử true phải thỏa predicate đã chốt; false phải không thỏa.
4. **Empty group guarantee:** cả hai keys tồn tại, kể cả input rỗng.
5. **Downstream equivalence:** `counting` khớp kích thước hai Lists trên cùng snapshot.
6. **Numeric conservation:** sum hai nhánh bằng sum input trong miền số và currency hợp lệ.
7. **Group conservation:** cộng `Totals` trong nested GroupKeys bằng branch `Totals`.
8. **Permutation invariance:** với predicate thuần và sum/count giao hoán, đổi thứ tự không đổi tổng; không yêu cầu List output có thứ tự bằng nhau sau khi đảo input.
9. **Partition invariance:** chia một input thành nhiều phần không chồng rồi merge partials cho cùng tổng.
10. **Retry idempotency:** coordinator không cộng một partial đã committed lần hai; riêng `Totals::plus` không idempotent.
11. **Sequential/parallel equivalence:** so theo giá trị, không theo `Map.entrySet` order.
12. **No interference:** không mutate source/DTO trong predicate hoặc downstream.
13. **Reference stability:** cùng source cut, rule version và dimension version cho cùng kết quả.
14. **Publication safety:** result version cũ không ghi đè bản đã commit mới.

Property tests không thay integration/fault tests ở source broker, checkpoint và sink.

## 17. Chẩn đoán các lỗi thường gặp

### 17.1. False bị đặt tên “invalid”

Nếu `falseCount=500`, điều đó chỉ có nghĩa **500 records không thỏa predicate**, không nhất thiết là lỗi schema/nguồn. Với `Order::isConfirmed`, CANCELED/PENDING là những trạng thái hợp lệ. Đổi nhãn thành `notConfirmedCount`, và quản lý `invalidCount`/quarantine riêng.

### 17.2. Chỉ một nhánh có phần tử

Một số người đợi `map.get(false)==null` khi đầu vào toàn true. Nhưng `partitioningBy` **vẫn chứa false key**: với `toList` là List rỗng; với `counting` là 0; với `maxBy` là Optional rỗng. Đừng tạo fake Order hoặc coi null là empty result.

### 17.3. Đổi downstream làm đổi kiểu dữ liệu

Sau khi chuyển từ `partitioningBy(predicate)` sang `partitioningBy(predicate,counting())`, kiểu value đổi từ `List<T>` sang `Long`. Consumer không thể tiếp tục gọi `.size()` trên value. Dùng generic types chuẩn và kiểm thử API contract.

### 17.4. Predicate có null/side effect/clock

Nếu `Order::status` ném lỗi do null hoặc predicate tự thêm các records vào global list, `partitioningBy` không sửa được vấn đề. Validate trước, dùng predicate thuần, chốt cutoff/rule version thay vì gọi `Instant.now()` liên tục. Đừng dùng một shared counter để quyết định “mỗi record thứ N” trên parallel stream.

### 17.5. Toàn cục đúng nhưng tenant sai

`trueSum=15500` có thể đúng dù một record được đặt nhầm vùng/tenant. Kiểm tra `GroupKey` đủ chiều, so per-tenant/per-region output với control totals có thẩm quyền. Tránh phụ thuộc iteration order của `HashMap`/`Map.copyOf` khi xuất file deterministic.

### 17.6. Parallel chạy khác tuần tự

Điều tra shared mutable predicate/downstream state, source bị mutate đồng thời, combiner không đúng, duplicate/revision không ổn định, hoặc floating-point rounding. Với sum/count integer, `Math.addExact` kiểm soát overflow; nếu cần miền lớn có hủy nhau, cân nhắc `BigInteger` thay vì tin mọi cây gộp `long` luôn an toàn.

### 17.7. JVM hết RAM khi giữ hai Lists

`Map<Boolean,List<Order>>` giữ references tới tất cả records sau collect. Nếu chỉ cần counters/sums, chuyển sang `counting`/`reducing` hoặc collector riêng. Nếu cần route records, chia batch có giới hạn và dùng bounded queues/backpressure; đừng collect một event stream vô hạn vào RAM.

## 18. Bài tập thực hành có đáp án

### 18.1. Số chẵn/lẻ

~~~java
Map<Boolean, List<Integer>> result =
        List.of(2, 7, 8, 11).stream()
            .collect(Collectors.partitioningBy(
                    n -> n % 2 == 0));
~~~

**Đáp án:** `result.get(true)=[2,8]`, `result.get(false)=[7,11]` theo encounter order. Không giả outer map lặp true trước false.

### 18.2. Stream rỗng

~~~java
Map<Boolean, Long> counts = Stream.<String>empty()
        .collect(Collectors.partitioningBy(
                String::isBlank, Collectors.counting()));
~~~

**Đáp án:** Có cả `true` và `false`, mỗi giá trị bằng 0L.

### 18.3. Input chỉ true

**Hỏi:** `partitioningBy(n -> n>0)` với `[1,2,3]` có false key không?

**Đáp án:** Có; false value là List rỗng với overload mặc định.

### 18.4. 12 đơn trong bảng mẫu

**Hỏi:** Bao nhiêu `CONFIRMED`, tổng số tiền theo nhánh?

**Đáp án:** True=9 đơn, 15500 cents; false=3 đơn, 2200 cents. False không có nghĩa toàn bộ tiền 2200 là doanh thu hợp lệ.

### 18.5. Đơn amount=0

**Hỏi:** O04 được CONFIRMED nhưng amount=0 có thuộc true không?

**Đáp án:** Có, vì điều kiện là status. Nó tăng count nhưng không tăng sum.

### 18.6. Chỉ cần accepted list

**Hỏi:** Chọn `filter` hay `partitioningBy`?

**Đáp án:** `filter` tự nhiên nếu không cần nhánh false và lineage của các record bị loại đã được giải quyết ở bước khác.

### 18.7. Đếm ba trạng thái

**Hỏi:** Cần đếm CONFIRMED, CANCELED, PENDING riêng lẻ.

**Đáp án:** `groupingBy(Order::status, counting())` phù hợp hơn. `partitioningBy(Order::isConfirmed)` chỉ tạo hai nhánh; có thể lồng `groupingBy` để lấy chi tiết.

### 18.8. Nhánh rỗng và `maxBy`

**Đáp án:** Boolean key có value `Optional.empty()`, không phải null và không phải một Order giả.

### 18.9. P2 thiếu nhưng các partial còn lại cân bằng

**Đáp án:** Không được công bố FINAL; kiểm tra manifest/source ranges và control totals. `true+false=inputSeen` không chứng minh đủ nguồn.

### 18.10. P1 gửi hai partial sau retry

**Đáp án:** Chỉ một partial committed cho cùng logical partition/source cut được gộp; `Totals::plus` associative nhưng không idempotent.

### 18.11. Hai currency trong cùng nhánh true

**Đáp án:** Không cộng `amountCents` của USD và VND như cùng một đơn vị. Thêm `currency` vào grouping hoặc quy đổi theo tỷ giá/as-of version đã chốt.

### 18.12. Join 1:N tạo ba rows cho một order

**Đáp án:** Collector đếm ba **joined rows**. Nếu cần số đơn duy nhất phải giải quyết grain/cardinality trước khi tổng hợp.

### 18.13. Late event sau window FINAL

**Đáp án:** Collector trên batch cũ không tự cập nhật. Tầng streaming phải áp allowed lateness, correction version hoặc side output theo hợp đồng.

### 18.14. Hai nhánh ghi hai sinks

**Đáp án:** Collector hoàn tất không nghĩa hai sink đã commit. Cần durable staging, quality gate và giao thức commit/checkpoint/idempotency phù hợp trước khi gọi job FINAL.

## 19. Checklist trước khi áp dụng vào pipeline

- **Source:** Đã chốt snapshot/cut, manifest, expected partitions/offset ranges?
- **Grain:** Mỗi input là physical event, current entity hay joined contribution?
- **Validation:** Null, schema, currency, negative amounts đã xử lý theo policy trước collector?
- **Dedup/revision:** Một entity có bị cộng nhiều phiên bản không?
- **Predicate:** Điều kiện true/false có nghĩa nghiệp vụ chính xác và deterministic?
- **Names:** False được gọi đúng tên, không nhầm với invalid?
- **Empty:** Consumer có xử lý được hai Boolean keys khi một nhánh rỗng?
- **Downstream:** Muốn List, count, sum, grouped map, max hay immutable snapshot?
- **State:** Mutable accumulator có supplier/combiner đúng, không dùng global shared state?
- **Numerics:** Count/sum/average, overflow, currency và scale đã kiểm soát?
- **Grouping:** GroupKey có đầy đủ tenant, region, date, window, currency nếu cần?
- **Conservation:** `inputCount=trueCount+falseCount` và per-group sum/count đúng?
- **Completeness:** Đối soát với source manifest chứ không chỉ input đã đọc?
- **Parallel:** Predicate/collector non-interfering, outputs tuần tự/song song tương đương?
- **Batch:** Các partial không thiếu/trùng, retry không cộng hai attempts?
- **Streaming:** Watermark, late data, retractions, state TTL và checkpoint có hợp đồng?
- **Distributed:** Ownership, repartition, hot key, fencing được kiểm chứng?
- **Publication:** Sink true/false có commit markers và result versions phù hợp?
- **Memory:** Có cần giữ tất cả records hay chỉ summaries compact?
- **Tests:** Có test rỗng, all-true/all-false, null, amount=0, duplicate, join, overflow, crash và retry?

## 20. Tổng kết: hai nhánh Boolean không thay thế hợp đồng xử lý dữ liệu

`Collectors.partitioningBy` là lựa chọn rõ ràng khi cần **chia một tập input hữu hạn thành hai nhóm bổ sung nhau** theo một `Predicate`. Overload mặc định trả `Map<Boolean,List<T>>`; overload có downstream cho phép đếm, tính tổng, biến đổi, tìm cực trị và nhóm thêm bên trong từng nhánh. Kết quả luôn chứa **cả hai Boolean keys**, kể cả khi một nhánh rỗng.

Trong DATA_PROCESSING, giá trị lớn nhất của `partitioningBy` không chỉ là cú pháp ngắn gọn mà là khả năng giữ cả **nhánh đạt và nhánh không đạt** để định tuyến và đối soát. Tuy nhiên, collector không tự làm sạch dữ liệu, chọn revision, khử duplicate, quản lý event-time window, chịu backpressure, tạo consistent distributed snapshot hay commit hai sinks nguyên tử. Muốn kết quả đúng khi chuyển từ Java Collections/Stream API sang batch, streaming và phân tán, phải chốt **source cut, grain, predicate, downstream accumulator, source coverage, retry và publication contract**. Khi những yếu tố đó đúng, việc phân nhóm true/false mới trở thành một bước đáng tin cậy trong pipeline thay vì chỉ là một Map dễ đọc.
