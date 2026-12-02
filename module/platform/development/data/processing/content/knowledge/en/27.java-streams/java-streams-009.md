# Tổng hợp bằng reduce và các điều kiện kết hợp

## 1. Vì sao một phép `reduce` chạy đúng tuần tự lại có thể sai khi chạy song song?

Trong module **DATA_PROCESSING**, Java Collections và Stream API được dùng để chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu. Với batch, các phép tổng hợp có thể chạy trên một danh sách hữu hạn; với streaming hay xử lý phân tán, kết quả thường được tính **từng phần** rồi ghép lại. `Stream.reduce` là một phép toán nền tảng để hiểu cả ba trường hợp.

Xem ví dụ:

~~~java
List<Integer> values = List.of(10, 20, 30);
int sum = values.stream().reduce(0, Integer::sum);
System.out.println(sum); // 60
~~~

Chuyển sang `parallelStream()` vẫn cho 60 **vì phép cộng nguyên trong miền không tràn** có phần tử trung hòa 0 và tính kết hợp:

\[
(a+b)+c=a+(b+c),\qquad 0+a=a+0=a.
\]

Nhưng đổi thành phép trừ:

~~~java
int result = values.parallelStream()
        .reduce(0, (a, b) -> a - b);
~~~

không còn phép gộp đúng theo ý nghĩa “lấy 0 rồi trừ lần lượt từng phần tử”, bởi:

\[
(10-20)-30=-40,\quad 10-(20-30)=0.
\]

**Phép trừ không kết hợp**. Những partition khác nhau và cây merge khác nhau có thể tạo kết quả khác nhau. Ngay cả khi chạy tuần tự cho một kết quả có vẻ hợp lý, việc dùng `reduce` như một phép tổng hợp có thể phân rã đã sai về thiết kế.

**Mục tiêu của bài:** viết các phép `reduce` **đúng về đại số và ngữ nghĩa dữ liệu**, nhất là khi đổi encounter order, parallelism, shard, batch size, retry, cửa sổ thời gian hoặc cấu trúc merge. Ta phân biệt tính kết hợp (*associativity*) với tính giao hoán (*commutativity*), phần tử trung hòa (*identity*), accumulator/combiner, tính thuần (*purity*) và các giới hạn số học.

## 2. Mô hình: từ dãy dữ liệu đến một giá trị tổng hợp

Có thể xem `reduce` là quá trình gộp nhiều phần tử thành **một kết quả**, thông qua một quy tắc kết hợp. Với tổng tiền, quy tắc là cộng; với số đơn, là tăng bộ đếm; với tìm max, là chọn giá trị lớn hơn; với trạng thái `(sum,count)`, là cộng từng thành phần.

~~~mermaid
flowchart TD
    A["Đầu vào đã validate và lọc"] --> B["Chia các phần tử thành những đoạn"]
    B --> C["Reduce đoạn P0 -> partial0"]
    B --> D["Reduce đoạn P1 -> partial1"]
    B --> E["Reduce đoạn P2 -> partial2"]
    C --> F["Combine partials"]
    D --> F
    E --> F
    F --> G["Kiểm chứng identity, coverage, sum/count"]
    G --> H["Result có version / commit"]
~~~

Sơ đồ biểu thị *khả năng* phân rã, không khẳng định Java Stream API tạo đúng ba đoạn hay dùng cây merge cụ thể. Java có thể chia task và ghép partial theo cách khác; trong hệ phân tán, coordinator/engine có thể chọn thứ tự merge khác. **Phép gộp phải hợp lệ với mọi cách đặt dấu ngoặc mà ngữ nghĩa của bài toán cho phép.**

### 2.1. Điều kiện toán học căn bản

Với một phép gộp `⊕` và giá trị trung hòa `e`, điều kiện quan trọng là:

**Kết hợp (associativity):**

\[
(x\oplus y)\oplus z = x\oplus(y\oplus z).
\]

**Phần tử trung hòa (identity):**

\[
e\oplus x = x,\qquad x\oplus e=x.
\]

Một tập hợp với phép toán có tính kết hợp và identity thường được gọi là **monoid**. Không cần dùng thuật ngữ này để viết Java, nhưng đây là một mô hình hữu ích để kiểm tra `reduce`.

**Tính giao hoán (commutativity)** là một tính chất khác:

\[
x\oplus y=y\oplus x.
\]

Giao hoán **không phải điều kiện bắt buộc cho mọi phép reduce có thứ tự**. Ví dụ nối chuỗi là kết hợp nhưng không giao hoán: `"AB" + "C" = "ABC"`, còn `"C" + "AB" = "CAB"`. Nếu nguồn có encounter order và phép reduction bảo toàn thứ tự, nối chuỗi có thể có ngữ nghĩa hợp lệ; nếu đánh mất thứ tự hoặc trộn partial không có thứ tự, kết quả có thể đổi.

### 2.2. Tổng hợp theo nguồn và theo trạng thái

Nếu dữ liệu đầu vào là `Order` nhưng kết quả là `Totals(sum,count)`, ta cần phép:

\[
accumulate(Totals,Order)\to Totals
\]

và phép:

\[
combine(Totals,Totals)\to Totals.
\]

Chúng **khác kiểu và khác vai trò**. Một quy tắc gộp partials đúng phải khớp với cách accumulator biến một phần tử thành trạng thái. Đây là cốt lõi của overload ba tham số của `reduce`.

## 3. Ba dạng của `Stream.reduce` trong Java 17

Java 17 cung cấp ba overload:

| Dạng | Chữ ký ý tưởng | Khi dùng |
| --- | --- | --- |
| Không identity | `Optional<T> reduce(BinaryOperator<T> accumulator)` | Khi không có giá trị “mặc định” phù hợp hoặc cần phân biệt stream rỗng |
| Có identity, cùng kiểu | `T reduce(T identity, BinaryOperator<T> accumulator)` | Input và output đều là `T`; có neutral value đúng |
| Khác kiểu kết quả | `<U> U reduce(U identity, BiFunction<U,? super T,U> accumulator, BinaryOperator<U> combiner)` | Input `T`, state `U`; cần phép gộp các partial states |

Ở cả ba dạng, operation phải phù hợp với hợp đồng reduction: **associative** và **non-interfering** (không can thiệp dữ liệu nguồn); với việc thực thi song song, mọi lambda/biểu thức phải tránh state chia sẻ và không phụ thuộc thứ tự thực thi ngoài những bảo đảm của nguồn.

### 3.1. `reduce(BinaryOperator<T>)`: kết quả có thể rỗng

~~~java
Optional<Long> maximum = List.of(12L, 7L, 25L)
        .stream()
        .reduce(Long::max);

System.out.println(maximum.orElseThrow()); // 25
~~~

Nếu stream rỗng:

~~~java
Optional<Long> emptyMax = Stream.<Long>empty()
        .reduce(Long::max);
System.out.println(emptyMax.isEmpty()); // true
~~~

Với phép tìm maximum, `Optional.empty()` phân biệt **không có bản ghi** với một maximum thực sự bằng 0 hoặc `Long.MIN_VALUE`. Nếu nghiệp vụ cho phép không có dữ liệu, hãy thiết kế cách xử lý Optional rõ ràng, không ép mọi stream rỗng thành 0 mà không có hợp đồng.

**Lưu ý về null:** reduction không được dùng `null` như kết quả accumulator; trường hợp phép reduce không identity cho ra null có thể dẫn tới `NullPointerException` theo hợp đồng API. Chọn kiểu dữ liệu/value object có ý nghĩa thay vì dùng null làm tín hiệu rỗng.

### 3.2. `reduce(identity, accumulator)`: cùng kiểu đầu vào/đầu ra

~~~java
long total = Stream.of(100L, 200L, 300L)
        .reduce(0L, Math::addExact);

long product = Stream.of(2L, 3L, 4L)
        .reduce(1L, (a, b) -> Math.multiplyExact(a, b));
~~~

Số 0 là identity của phép cộng, số 1 là identity của phép nhân. **Không dùng identity = 1 cho tổng** hoặc identity = 0 cho tích nếu muốn kết quả cộng/tích thông thường.

Trường hợp stream rỗng, overload này trả **identity**:

~~~java
long emptySum = Stream.<Long>empty()
        .reduce(0L, Long::sum); // 0
~~~

Điều đó hợp lệ nếu `sum(empty)=0` theo contract. Với average, `count=0` có thể làm giá trị trung bình **không xác định**, dù sum=0 là một identity đúng.

### 3.3. `reduce(identity, accumulator, combiner)`: khác kiểu

~~~java
record Totals(long sum, long count) {
    Totals plus(Totals other) {
        return new Totals(
                Math.addExact(sum, other.sum),
                Math.addExact(count, other.count));
    }
}

record Order(String id, long amountCents) {}

Totals totals = orders.stream().reduce(
        new Totals(0L, 0L),
        (state, order) -> state.plus(
                new Totals(order.amountCents(), 1L)),
        Totals::plus);
~~~

Ở đây:

- `identity` có kiểu `Totals`.
- `accumulator` nhận `Totals` và `Order`, trả `Totals` mới.
- `combiner` nhận **hai `Totals`**, trả `Totals`.
- Không lambda nào mutate state cũ; `Totals` là record bất biến.
- `Math.addExact` giúp phát hiện tràn `long`, nhưng không thể thay một contract dữ liệu bảo đảm cùng currency/scale.

**Cảnh báo:** với kiểu số nguyên có dấu, mọi cách đặt dấu ngoặc trên các **số rất lớn và có hủy nhau** có thể gặp overflow trung gian theo `Math.addExact` ngay cả khi tổng toán học cuối nằm trong miền `long`. Nếu bài toán cần bảo đảm tổng mọi thứ tự gộp trong miền lớn, dùng `BigInteger`/`BigDecimal`, hoặc chứng minh chắc chắn tổng trung gian không vượt miền.

## 4. Hợp đồng chính xác của overload ba tham số

Đây là nơi nhiều lỗi `parallelStream()` phát sinh.

### 4.1. `combiner` phải kết hợp và có identity

Nếu `U` là kiểu accumulator state, với mọi trạng thái hợp lệ `u,v,w`:

\[
(u\oplus v)\oplus w=u\oplus(v\oplus w)
\]

và `identity` là neutral:

\[
identity\oplus u=u,\quad u\oplus identity=u.
\]

Với `Totals(sum,count)`, `⊕` cộng từng thành phần. Với dữ liệu trong miền không tràn, nó có tính kết hợp và neutral `Totals(0,0)`.

### 4.2. `combiner` phải tương thích với `accumulator`

Một điều kiện quan trọng của Java API là:

\[
combiner(u, accumulator(identity,t)) = accumulator(u,t)
\]

cho mọi `u` và phần tử `t` hợp lệ.

Ý nghĩa: “gộp state u với partial của một phần tử t” phải tương đương “đưa trực tiếp t vào u”.

Ví dụ đúng:

~~~java
Totals identity = new Totals(0, 0);
Totals u = new Totals(100, 2);
Order t = new Order("O03", 40);

Totals viaPartial = u.plus(
        identity.plus(new Totals(t.amountCents(), 1)));
Totals viaAccumulate = u.plus(
        new Totals(t.amountCents(), 1));

System.out.println(viaPartial.equals(viaAccumulate)); // true
~~~

Ví dụ sai khi accumulator cộng tiền nhưng combiner lại chọn `max`:

~~~java
// SAI: merge partials bằng max thay vì sum.
var bad = orders.parallelStream().reduce(
        new Totals(0, 0),
        (s, o) -> s.plus(new Totals(o.amountCents(), 1)),
        (left, right) ->
                left.sum() >= right.sum() ? left : right);
~~~

`max` có thể associative theo một cách chọn, nhưng **không tương thích** với accumulator cộng dồn. Nó làm mất đóng góp của các partition khác. **Một combiner associative chưa đủ; nó còn phải kết hợp đúng kiểu trạng thái mà accumulator tạo ra.**

### 4.3. Identity phải là giá trị trung hòa thực sự

Một lỗi khác:

~~~java
// SAI: "identity" đã chứa một đơn.
Totals wrongIdentity = new Totals(100, 1);
Totals bad = orders.parallelStream().reduce(
        wrongIdentity,
        (s, o) -> s.plus(new Totals(o.amountCents(), 1)),
        Totals::plus);
~~~

Với parallel reduce, mỗi partial có thể bắt đầu từ identity. Nếu identity đã chứa một đóng góp, kết quả bị cộng đóng góp đó nhiều lần phụ thuộc cách chia task. Ngay cả chạy tuần tự, kết quả cũng đã bị cộng thừa một lần.

### 4.4. Stateless, non-interfering và tính thuần

Reduction nên dựa trên **giá trị đầu vào** và **state do chính phép reduce tạo ra**, không phụ thuộc một `ArrayList`/`HashMap` shared mutable bên ngoài. Không mutate source collection trong khi stream đang đọc nó. Không cập nhật một biến `sum` hoặc `counter` dùng chung từ nhiều threads bên trong `map`/`reduce`.

**Không nhầm một accumulator bất biến với “bất kỳ accumulator mutable nào cũng sai”.** `collect` dùng mutable accumulation **có chủ đích**, nhưng cấp container riêng qua supplier và merge theo combiner đúng. `reduce` không bảo đảm cấp một mutable identity riêng cho mỗi task; dùng mutation ở đó rất dễ phá hợp đồng.

## 5. Điều kiện kết hợp không đồng nghĩa tính giao hoán

### 5.1. Nối chuỗi: kết hợp nhưng không giao hoán

~~~java
String text = Stream.of("A", "B", "C")
        .reduce("", String::concat);

System.out.println(text); // ABC
~~~

Nối chuỗi **associative** trên giá trị `String`:

\[
("A"+"B")+"C"="A"+("B"+"C").
\]

Nhưng `"A"+"B"` khác `"B"+"A"`. Với một **ordered stream** và reduction có encounter-order semantics, thứ tự được giữ theo hợp đồng. Nếu dùng nguồn unordered hoặc tự merge partial theo thứ tự hoàn thành RPC, thứ tự có thể khác; nếu cần output deterministic, gắn `sequence`/`comparator` và xử lý order một cách tường minh.

### 5.2. Phép trừ: không kết hợp

~~~java
int sequential = List.of(10, 20, 30).stream()
        .reduce(0, (a, b) -> a - b);
// sequential = -60
~~~

Chạy parallel không được mong đợi có kết quả giống `-60`. Cũng không dùng `(a - b)` làm combiner cho các partial sums. Nếu nghiệp vụ là **tổng số tiền có dấu**, biến từng record thành signed delta rồi **cộng** bằng một phép kết hợp hợp lệ:

~~~java
long signedTotal = deltas.stream()
        .reduce(0L, Math::addExact);
~~~

Tại đây phép toán tổng hợp là cộng. Các dấu âm đã nằm trong **dữ liệu**, không phải trong combiner.

### 5.3. Giá trị bất biến, kết hợp hợp lệ và ý nghĩa thực

Phép `Math.max` là associative và commutative, nhưng cần một domain để chọn identity. Nếu dữ liệu chỉ là `long` bất kỳ, `Long.MIN_VALUE` là identity cho max trên miền `long`, tuy nhiên kết quả max của một stream rỗng bằng `Long.MIN_VALUE` có thể gây hiểu nhầm. Dùng `OptionalLong`/`Optional<T>` khi bài toán cần phân biệt “không có giá trị”.

### 5.4. Thứ tự xử lý và tính kết hợp là hai vấn đề

Phép nối chuỗi có thể associative nhưng **không** cho phép đảo thứ tự tùy ý. Phép cộng chính xác có thể associative và commutative, nên đổi thứ tự không đổi kết quả. Phép lấy “record cuối cùng theo event time” không thể xác định chỉ bằng **thứ tự phần tử đến** khi xử lý phân tán. Cần comparator tổng và tie-breaker:

\[
latest(a,b)=
\begin{cases}
a,& (eventTime,sequence,sourceId)_a \ge (eventTime,sequence,sourceId)_b\\
b,& \text{ngược lại}.
\end{cases}
\]

Nếu comparator là một **thứ tự toàn phần** và tie-breaker ổn định, phép lấy max theo comparator có thể kết hợp và dùng như reduction; còn “last callback to arrive” không phải một thứ tự nghiệp vụ đáng tin.

## 6. Tính kết hợp của số học: các bẫy ít thấy

### 6.1. `double` không kết hợp theo số học máy

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
~~~

Trong toán học, cộng số thực kết hợp. Với IEEE-754 floating point có làm tròn sau phép cộng, kết quả phụ thuộc cây merge. `DoubleStream.sum()` có thể sử dụng kỹ thuật bù sai số nhưng **không bảo đảm bitwise reproducibility khi thay thứ tự/parallelism** trong mọi hoàn cảnh.

Nếu cần cùng kết quả byte-for-byte sau retry/scale, phải xác định **thứ tự cộng có thể tái lập**, thuật toán ổn định và tolerance; với tiền, dùng số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` theo contract.

### 6.2. `long` có thể tràn

~~~java
long broken = Long.MAX_VALUE + 1L;
// -9223372036854775808 (wrap-around)
~~~

Phép cộng `long` Java có thể wrap khi overflow; `Math.addExact` giúp **phát hiện**:

~~~java
long safe = Math.addExact(Long.MAX_VALUE, 1L);
// ArithmeticException
~~~

Với hai số dương không vượt giới hạn ở từng bước nhưng tổng rất lớn, **không có giá trị `long` cuối hợp lệ**. Nếu có cả số âm/dương, thay cây merge có thể làm một nhánh tràn dù tổng toán học cuối hợp lệ. Dùng `BigInteger` khi cần exact sum của miền lớn độc lập khỏi cây merge.

### 6.3. `BigDecimal` và scale/rounding

`BigDecimal.add` không làm mất độ chính xác khi không áp `MathContext` làm tròn, nhưng:

- `new BigDecimal(double)` giữ chính xác giá trị nhị phân của double, không nhất thiết là giá trị thập phân người dùng nghĩ.
- `BigDecimal.valueOf(double)` thường phù hợp hơn khi phải chuyển một double đã tồn tại, nhưng **nguồn tiền nên parse từ chuỗi/số decimal theo schema**.
- `new BigDecimal("0.10")` thể hiện decimal đúng.
- `BigDecimal.equals` xét cả `scale`; `compareTo` so giá trị số.
- Nếu làm tròn mỗi partial trước khi merge, tổng có thể khác làm tròn một lần sau merge.

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.1");
System.out.println(a.equals(b));           // false
System.out.println(a.compareTo(b) == 0);    // true
System.out.println(a.add(b));               // 0.20
~~~

Với tiền, chốt currency, scale, chính sách rounding và thời điểm làm tròn; nhiều currency không thể cộng trực tiếp khi chưa có quy đổi với reference version xác định.

## 7. Khi nào dùng `reduce`, `sum`, `collect`?

| Trường hợp | API nên cân nhắc | Vì sao |
| --- | --- | --- |
| Tổng `int`/`long`/`double` đơn giản | `IntStream.sum/LongStream.sum/DoubleStream.sum` | API chuyên biệt, tránh boxing |
| Tổng có overflow guard | `reduce(0L, Math::addExact)` hoặc state exact hơn | Kiểm tra miền số |
| Max/min có thể rỗng | `reduce(BinaryOperator)` / `max()` | Optional, phân biệt không có dữ liệu |
| Tổng một loại value bất biến | `reduce(identity, op)` | Ngắn gọn, rõ monoid |
| Tổng từ record sang state khác kiểu | `reduce(U, BiFunction, BinaryOperator)` | Map phần tử thành partial state |
| Cộng vào mutable buffer/list/map | `collect(supplier,accumulator,combiner)` | API dành cho mutable reduction |
| Gom nhóm theo khóa | `Collectors.groupingBy` hoặc `toMap` có merge đúng | Tránh tự quản lý shared mutable map trong stream |
| Group + reduce state bất biến | `groupingBy(key, reducing(...))` | Thể hiện giảm state mỗi nhóm |
| Count mỗi group | `groupingBy(key,counting())` | Đơn giản khi chỉ cần count |
| Tổng theo group | `groupingBy(key,summingLong(...))` | Phù hợp khi domain và overflow policy cho phép |
| Average | `summarizingLong` hoặc state `(sum,count)` | Tránh average của average |
| Distinct entity có thể trùng giữa partition | Dedup theo key/set hoặc cấu trúc distinct phù hợp | Không cộng số distinct của partition khi tập giao nhau |
| Stateful stream window/retract | Keyed state backend + accumulator có inverse/correction | Stream API reduction trên một list không tự xử lý window |

**Không cố dùng `reduce` cho mọi bài toán.** Một phép cần mutable aggregation và nhiều output rows thường hợp hơn với `collect`. Một phép cần event-time window, source offsets, timer, lateness và checkpoint cần tầng streaming/state backend; Java Stream API ở đây chỉ xử lý **một tập đã có**.

## 8. `reduce` với mutable identity: lỗi nghiêm trọng khi parallel

Ví dụ dễ viết nhưng **sai hợp đồng**:

~~~java
// SAI: List mutable được dùng làm identity chung.
List<Integer> unsafe = source.parallelStream().reduce(
        new ArrayList<Integer>(),
        (list, item) -> {
            list.add(item);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        });
~~~

**Vì sao sai?**

1. Identity `new ArrayList<>()` là **một mutable object**, được phép bị truyền tới các nhánh/tác vụ trong cơ chế reduction; không được giả có một bản copy riêng cho từng task.
2. Accumulator mutate identity, tạo side effect và phá điều kiện neutral/stateless.
3. Combiner `addAll` khi `left` và `right` cùng tham chiếu có thể thêm list vào chính nó hoặc nhân dữ liệu.
4. Các threads có thể mutate `ArrayList` cùng lúc, gây race, mất phần tử, lỗi runtime hoặc kết quả khó dự đoán.
5. Trên stream tuần tự, code có thể cho kết quả “đúng” trong một vài test, nhưng tính đúng ở parallel không có bảo đảm.

Nếu muốn thu các phần tử thành list, dùng:

~~~java
List<Integer> values = source.parallelStream()
        .collect(Collectors.toList());
~~~

hoặc cần mutable `ArrayList` theo API:

~~~java
List<Integer> values = source.parallelStream()
        .collect(Collectors.toCollection(ArrayList::new));
~~~

`collect` dùng **supplier** cấp container thích hợp cho các nhánh, accumulator có thể mutate container riêng và combiner gộp container; vẫn phải tuân thủ các yêu cầu về non-interference, ordering và không tự dùng một global shared map ngoài collector.

Nếu muốn tổng `Totals` bất biến, `reduce` là lựa chọn rõ nghĩa:

~~~java
Totals totals = orders.parallelStream().reduce(
        new Totals(0, 0),
        (s, order) -> s.plus(new Totals(order.amountCents(), 1)),
        Totals::plus);
~~~

Trong phép này, `plus` trả một record mới, không mutate `Totals` nào đã được đưa cho task khác.


## 9. Java 17: `reduce` cho tổng tiền và số đơn, so sánh sequential/parallel/partitions

Một ví dụ thực tế của **DATA_PROCESSING** là báo cáo số đơn xác nhận và tổng tiền theo `(tenantId,region)`. Giả sử dữ liệu đã được normalize và chọn **một trạng thái hiện hành duy nhất cho mỗi đơn**, không còn duplicate hoặc revision cần xử lý trong phần input cho phép tính. Bước ở đây là **lọc `CONFIRMED`, tính `(sum,count)` và nhóm theo khóa**.

### 9.1. Input mẫu

Dữ liệu có ba partition logic `P0,P1,P2`, tổng **9 đơn nguồn**, trong đó **8 CONFIRMED** và **1 CANCELED**. Mọi số tiền được biểu diễn bằng **cents của một currency**; `amount=0` vẫn là một đơn hợp lệ và tăng count.

| Partition | ID | Tenant | Region | Amount cents | Status |
| --- | --- | --- | --- | ---: | --- |
| P0 | O01 | A | HCM | 1000 | CONFIRMED |
| P0 | O02 | A | HN | 2000 | CONFIRMED |
| P0 | O03 | A | HCM | 500 | CANCELED |
| P1 | O04 | B | HN | 3000 | CONFIRMED |
| P1 | O05 | A | HCM | 0 | CONFIRMED |
| P1 | O06 | B | HN | 4000 | CONFIRMED |
| P2 | O07 | B | HCM | 1500 | CONFIRMED |
| P2 | O08 | A | HN | 1000 | CONFIRMED |
| P2 | O09 | A | HCM | 500 | CONFIRMED |

Kết quả kỳ vọng:

| GroupKey | Sum cents | Count |
| --- | ---: | ---: |
| (A,HCM) | 1500 | 3 |
| (A,HN) | 3000 | 2 |
| (B,HCM) | 1500 | 1 |
| (B,HN) | 7000 | 2 |
| **Tổng** | **13000** | **8** |

Theo partition, các partial `(sum,count)` lần lượt là `P0=(3000,2)`, `P1=(7000,3)`, `P2=(3000,3)`. Đó là một phép đối chứng độc lập cho việc gộp `partial`.

### 9.2. Mã độc lập: lưu thành `ReductionLawsExample.java`

~~~java
import java.util.*;
import java.util.stream.*;

public final class ReductionLawsExample {
    private ReductionLawsExample() {}

    enum Status { CONFIRMED, CANCELED }

    public record Order(
            String id,
            String tenantId,
            String region,
            long amountCents,
            Status status) {
        public Order {
            if (id == null || id.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || region == null || region.isBlank()
                    || amountCents < 0 || status == null) {
                throw new IllegalArgumentException(
                        "Invalid current-order row");
            }
        }
    }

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

    public record GroupKey(
            String tenantId, String region) {}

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

    public record PartitionResult(
            String partitionId,
            Totals totals,
            Map<GroupKey, Totals> groups) {
        public PartitionResult {
            groups = Map.copyOf(
                    Objects.requireNonNull(groups, "groups"));
        }
    }

    public record Report(
            Totals totals,
            Map<GroupKey, Totals> groups,
            List<PartitionResult> partitions) {
        public Report {
            groups = Map.copyOf(groups);
            partitions = List.copyOf(partitions);
        }
    }

    private static final Totals ZERO = new Totals(0L, 0L);

    private static Totals contribution(Order order) {
        // Chỉ gọi sau filter CONFIRMED.
        if (order.status() != Status.CONFIRMED) {
            throw new IllegalArgumentException(
                    "Filtered order reached contribution");
        }
        return new Totals(order.amountCents(), 1L);
    }

    private static GroupKey key(Order order) {
        return new GroupKey(
                order.tenantId(), order.region());
    }

    // reduce(U, accumulator, combiner):
    // state U=Totals bất biến, input T=Order.
    private static Totals threeArgReduce(
            Stream<Order> eligibleStream) {
        return eligibleStream.reduce(
                ZERO,
                (state, order) ->
                        state.plus(contribution(order)),
                Totals::plus);
    }

    // reduce(T, BinaryOperator<T>):
    // map Order -> Totals trước, sau đó reduce cùng kiểu.
    private static Totals twoArgReduce(
            Stream<Order> eligibleStream) {
        return eligibleStream
                .map(ReductionLawsExample::contribution)
                .reduce(ZERO, Totals::plus);
    }

    // Collector với downstream reducing để nhóm theo khóa.
    // Không dùng một shared mutable Totals trong accumulator.
    private static Map<GroupKey, Totals> group(
            Stream<Order> eligibleStream) {
        return eligibleStream.collect(
                Collectors.groupingBy(
                    ReductionLawsExample::key,
                    Collectors.reducing(
                        ZERO,
                        ReductionLawsExample::contribution,
                        Totals::plus)));
    }

    private static List<Partition> sample() {
        return List.of(
            new Partition("P0", List.of(
                new Order("O01", "A", "HCM", 1000,
                        Status.CONFIRMED),
                new Order("O02", "A", "HN", 2000,
                        Status.CONFIRMED),
                new Order("O03", "A", "HCM", 500,
                        Status.CANCELED))),
            new Partition("P1", List.of(
                new Order("O04", "B", "HN", 3000,
                        Status.CONFIRMED),
                new Order("O05", "A", "HCM", 0,
                        Status.CONFIRMED),
                new Order("O06", "B", "HN", 4000,
                        Status.CONFIRMED))),
            new Partition("P2", List.of(
                new Order("O07", "B", "HCM", 1500,
                        Status.CONFIRMED),
                new Order("O08", "A", "HN", 1000,
                        Status.CONFIRMED),
                new Order("O09", "A", "HCM", 500,
                        Status.CONFIRMED))));
    }

    private static List<Order> eligible(
            List<Order> rows) {
        return rows.stream()
                .filter(r ->
                        r.status() == Status.CONFIRMED)
                .toList();
    }

    private static void check(
            boolean expression, String message) {
        if (!expression) {
            throw new AssertionError(message);
        }
    }

    // Đối soát tổng tất cả groups với partial total.
    private static Totals sumGroups(
            Map<GroupKey, Totals> groups) {
        return groups.values().stream()
                .reduce(ZERO, Totals::plus);
    }

    public static Report mergePartitions(
            List<Partition> partitions,
            Set<String> expectedPartitionIds) {

        Objects.requireNonNull(partitions, "partitions");
        Objects.requireNonNull(
                expectedPartitionIds, "expectedPartitionIds");
        if (expectedPartitionIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "Expected manifest cannot be empty");
        }

        Set<String> actualIds = new HashSet<>();
        for (Partition partition : partitions) {
            if (!actualIds.add(partition.id())) {
                throw new IllegalStateException(
                        "Repeated partition " + partition.id());
            }
        }
        if (!actualIds.equals(expectedPartitionIds)) {
            throw new IllegalStateException(
                    "Missing or unexpected partition");
        }

        List<PartitionResult> partials = new ArrayList<>();
        for (Partition partition : partitions) {
            List<Order> accepted =
                    eligible(partition.rows());

            Totals local =
                    threeArgReduce(accepted.stream());
            Map<GroupKey, Totals> localGroups =
                    group(accepted.stream());

            check(local.equals(sumGroups(localGroups)),
                    "Local sum/count mismatch");

            partials.add(new PartitionResult(
                    partition.id(), local, localGroups));
        }

        Totals mergedTotals = partials.stream()
                .map(PartitionResult::totals)
                .reduce(ZERO, Totals::plus);

        Map<GroupKey, Totals> mergedGroups =
                new HashMap<>();
        for (PartitionResult partial : partials) {
            for (var entry : partial.groups().entrySet()) {
                mergedGroups.merge(
                        entry.getKey(), entry.getValue(),
                        Totals::plus);
            }
        }

        check(mergedTotals.equals(sumGroups(mergedGroups)),
                "Merged group totals mismatch");

        return new Report(
                mergedTotals, mergedGroups, partials);
    }

    public static void main(String[] args) {
        List<Partition> parts = sample();
        List<Order> rows = parts.stream()
                .flatMap(p -> p.rows().stream())
                .toList();
        List<Order> accepted = eligible(rows);

        Totals sequential =
                threeArgReduce(accepted.stream());
        Totals parallel =
                threeArgReduce(accepted.parallelStream());
        Totals sameType =
                twoArgReduce(accepted.stream());
        Totals sameTypeParallel =
                twoArgReduce(accepted.parallelStream());

        // reduce(BinaryOperator) trả Optional khi input rỗng.
        Optional<Totals> maxNotRelevant =
                Stream.<Totals>empty()
                        .reduce(Totals::plus);

        // Sau filter, average phải tính từ sum/count.
        // Không lấy trung bình các average theo partition.
        double average = (double) sequential.sumCents()
                / sequential.count();

        Map<GroupKey, Totals> globalGroups =
                group(accepted.parallelStream());
        Report fromPartitions = mergePartitions(
                parts, Set.of("P0", "P1", "P2"));

        Map<GroupKey, Totals> expected = Map.of(
                new GroupKey("A", "HCM"),
                    new Totals(1500L, 3L),
                new GroupKey("A", "HN"),
                    new Totals(3000L, 2L),
                new GroupKey("B", "HCM"),
                    new Totals(1500L, 1L),
                new GroupKey("B", "HN"),
                    new Totals(7000L, 2L));

        check(rows.size() == 9 && accepted.size() == 8,
                "Unexpected source/filter counts");
        check(sequential.equals(new Totals(13000L, 8L)),
                "Wrong sequential reduction");
        check(sequential.equals(parallel),
                "Parallel reduction differs");
        check(sequential.equals(sameType)
                        && sequential.equals(sameTypeParallel),
                "Two-arg reduction differs");
        check(globalGroups.equals(expected),
                "Grouped results differ from reference");
        check(fromPartitions.groups().equals(expected)
                        && fromPartitions.totals()
                                .equals(sequential),
                "Partitioned result differs");
        check(maxNotRelevant.isEmpty(),
                "Empty reduce must return Optional.empty");
        check(average == 1625.0,
                "Incorrect weighted average");

        // Kiểm chứng compatibility law trên u và một record.
        Totals u = new Totals(100L, 2L);
        Order t = accepted.get(0);
        Totals viaPartial =
                u.plus(ZERO.plus(contribution(t)));
        Totals viaAccumulator =
                u.plus(contribution(t));
        check(viaPartial.equals(viaAccumulator),
                "Accumulator/combiner incompatibility");

        // Identity law cho một state cụ thể.
        check(ZERO.plus(u).equals(u)
                        && u.plus(ZERO).equals(u),
                "Identity is not neutral");

        // Mỗi partition chỉ có một partial được chọn.
        Map<String, Totals> expectedPartials = Map.of(
                "P0", new Totals(3000L, 2L),
                "P1", new Totals(7000L, 3L),
                "P2", new Totals(3000L, 3L));
        for (PartitionResult pr : fromPartitions.partitions()) {
            check(pr.totals().equals(
                        expectedPartials.get(pr.partitionId())),
                    "Wrong partition partial");
        }

        System.out.println("RAW_ROWS=" + rows.size());
        System.out.println("ELIGIBLE_ROWS=" + accepted.size());
        System.out.println(
                "TOTAL_SUM_CENTS=" + sequential.sumCents());
        System.out.println(
                "TOTAL_COUNT=" + sequential.count());
        System.out.println(
                "GROUPS=" + globalGroups.size());
        System.out.println(
                "PARALLEL_EQ_SEQUENTIAL="
                        + parallel.equals(sequential));
        System.out.println(
                "PARTITIONS_EQ_SEQUENTIAL="
                        + fromPartitions.totals()
                                .equals(sequential));
        System.out.println(
                "EMPTY_OPTIONAL="
                        + maxNotRelevant.isEmpty());
        System.out.println(
                "AVERAGE=" + average);

        Comparator<GroupKey> order =
                Comparator.comparing(GroupKey::tenantId)
                          .thenComparing(GroupKey::region);
        globalGroups.entrySet().stream()
                .sorted(Map.Entry.comparingByKey(order))
                .forEach(e -> System.out.println(
                        e.getKey() + "=" + e.getValue()));

        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.3. Kết quả dự kiến

~~~text
RAW_ROWS=9
ELIGIBLE_ROWS=8
TOTAL_SUM_CENTS=13000
TOTAL_COUNT=8
GROUPS=4
PARALLEL_EQ_SEQUENTIAL=true
PARTITIONS_EQ_SEQUENTIAL=true
EMPTY_OPTIONAL=true
AVERAGE=1625.0
GroupKey[tenantId=A, region=HCM]=Totals[sumCents=1500, count=3]
GroupKey[tenantId=A, region=HN]=Totals[sumCents=3000, count=2]
GroupKey[tenantId=B, region=HCM]=Totals[sumCents=1500, count=1]
GroupKey[tenantId=B, region=HN]=Totals[sumCents=7000, count=2]
CHECKS=PASS
~~~

Các nhóm được in theo comparator `tenantId` rồi `region`; code không phụ thuộc vào iteration order của `Map.copyOf` hoặc `HashMap`.

### 9.4. Phần nào đã được kiểm tra, phần nào chưa?

- `sequential` và `parallel` dùng cùng accumulator/combiner bất biến trên cùng tập eligible.
- `twoArgReduce` cho kết quả tương đương overload ba tham số sau bước `map`.
- `group(...)` sử dụng collector `groupingBy + reducing` để có state `(sum,count)` theo từng nhóm.
- `mergePartitions(...)` chọn đúng một `PartitionResult` cho từng ID thuộc expected manifest và kiểm chứng các totals.
- Check `Optional.empty()` giúp nhắc rằng reduce không identity trên stream rỗng **không phải** một con số 0.
- `average` được tính từ `sum/count` toàn cục, tránh lấy trung bình các trung bình cục bộ.
- `Order` là immutable record chứa dữ liệu hợp lệ theo hợp đồng minh họa; **bài này chưa xử lý dedup/revision, late event, các currency khác nhau hoặc snapshot input thực tế**.
- `Set.of("P0","P1","P2")` kiểm tra **tên partition** trong ví dụ. Một hệ thật cần manifest có source range, checksum và source cut có thẩm quyền; tên partition đúng chưa chứng minh đọc đủ mọi dòng.
- `check` trong RAM không thay giao thức durable checkpoint, sink commit, retry fencing và transaction của hệ phân tán.

### 9.5. Nếu thay reduce thành một shared map thì sao?

Không viết:

~~~java
// SAI: side effect vào một HashMap chung khi parallel.
Map<GroupKey, Totals> shared = new HashMap<>();
accepted.parallelStream().forEach(order ->
        shared.merge(
            new GroupKey(order.tenantId(), order.region()),
            new Totals(order.amountCents(), 1),
            Totals::plus));
~~~

`HashMap` không hỗ trợ ghi đồng thời bằng `merge` một cách thread-safe; cập nhật có thể mất hoặc làm cấu trúc map bị hỏng. Thay `HashMap` bằng `ConcurrentHashMap` có thể bảo vệ một số thao tác concurrent theo API, **nhưng không tự giải quyết source dedup, checkpoint, ordering, snapshot toàn map, hoặc đúng grain**. Với nhóm theo khóa, collector `groupingBy` là lựa chọn tự nhiên khi đầu vào hữu hạn; với stream có trạng thái lâu dài, dùng state backend/keyed operator.

## 10. `reduce` và `collect` khi cần nhiều nhóm hoặc mutable state

### 10.1. `reduce` tạo một giá trị, `collect` có thể tạo cấu trúc nhiều phần tử

Một reducer trả `Totals`; một grouping collector trả `Map<GroupKey,Totals>` gồm nhiều nhóm. Ta có thể viết functional reduce của một map bất biến, nhưng nếu mỗi record tạo **bản copy toàn map**, chi phí có thể lớn.

~~~java
// Có thể đúng về mặt ý tưởng nhưng tốn copy mỗi record.
// Không dùng cho khối lượng lớn chỉ để tránh collector.
Map<GroupKey, Totals> reduced = orders.stream()
        .reduce(
            Map.<GroupKey, Totals>of(),
            (oldMap, order) -> {
                Map<GroupKey, Totals> next =
                        new HashMap<>(oldMap);
                next.merge(
                        new GroupKey(
                            order.tenantId(), order.region()),
                        new Totals(order.amountCents(), 1),
                        Totals::plus);
                return Map.copyOf(next);
            },
            (left, right) -> {
                Map<GroupKey, Totals> next =
                        new HashMap<>(left);
                right.forEach((key, value) ->
                        next.merge(key, value, Totals::plus));
                return Map.copyOf(next);
            });
~~~

Đoạn này là một **minh họa chi phí của functional map reduction**, chưa có filter `CANCELED` và giả định dữ liệu đầu vào đều eligible. Với `N` phần tử và số group tăng nhanh, việc copy mỗi map có thể đắt hơn nhiều so với dùng collector có mutable container riêng.

### 10.2. `collect` ba tham số: supplier khác reduce identity

~~~java
Map<GroupKey, Totals> totals = accepted.parallelStream()
        .collect(
            HashMap::new,
            (map, order) ->
                    map.merge(
                        new GroupKey(
                            order.tenantId(), order.region()),
                        new Totals(order.amountCents(), 1),
                        Totals::plus),
            (left, right) ->
                    right.forEach((key, value) ->
                            left.merge(key, value, Totals::plus)));
~~~

`collect(supplier,accumulator,combiner)` được thiết kế cho mutable reduction. Supplier tạo container, accumulator cập nhật container cục bộ, combiner merge. Đoạn trên không giữ reference tới một `HashMap` global dùng chung giữa tasks. Trong production, vẫn phải tuân thủ hợp đồng của collector về concurrency và đặc biệt không mutate nguồn đang stream.

`Collectors.groupingBy` thường dễ đọc hơn và cho đúng abstraction:

~~~java
Map<GroupKey, Totals> byGroup = accepted.stream()
        .collect(Collectors.groupingBy(
                ReductionLawsExample::key,
                Collectors.reducing(
                    new Totals(0, 0),
                    ReductionLawsExample::contribution,
                    Totals::plus)));
~~~

### 10.3. `groupingByConcurrent` không phải phép tối ưu vô điều kiện

`groupingByConcurrent` là concurrent/unordered collector. Nó có thể giúp trên workload/nguồn phù hợp, nhưng:

- Nếu downstream accumulator có semantics phụ thuộc order, không được giả output giống ordered grouping.
- Độ tranh chấp trên hot key có thể tạo nút nghẽn.
- Không tự bảo đảm snapshot nhất quán nếu input/state thay đổi ngoài pipeline.
- Không thay source dedup hoặc partition ownership trong streaming phân tán.

**Chọn collector sau khi chốt semantics**, rồi benchmark với phân bố key đại diện, thay vì đổi API chỉ vì có từ `Concurrent`.

## 11. Average và tỷ lệ: đừng reduce các kết quả đã chia

Giả sử hai partition có:

| Partition | Sum | Count | Average |
| --- | ---: | ---: | ---: |
| P0 | 100 | 1 | 100 |
| P1 | 1000 | 10 | 100 |
| P2 | 90 | 3 | 30 |

Trung bình của ba average:

\[
\frac{100+100+30}{3}\approx76.67.
\]

Nhưng average của **14 bản ghi**:

\[
\frac{100+1000+90}{1+10+3}
=\frac{1190}{14}=85.
\]

Sai lệch xuất hiện vì partitions có **số lượng phần tử khác nhau**.

Trạng thái merge đúng là:

\[
Totals=(sum,count)
\]

với:

\[
(s_1,c_1)\oplus(s_2,c_2)
=(s_1+s_2,c_1+c_2).
\]

Sau khi gộp, tính:

\[
average=\frac{globalSum}{globalCount}
\]

theo chính sách số học; khi `globalCount=0`, average **không xác định** trừ khi nghiệp vụ đưa ra giá trị hiển thị riêng.

Tương tự với:

- **Error rate:** giữ `(errorCount,totalCount)`, không trung bình tỷ lệ các worker.
- **Conversion rate:** giữ `(conversions,eligibleVisits)`, định nghĩa distinct/unique visits rõ ràng.
- **Weighted average:** giữ `(sum(value·weight),sum(weight))`, kiểm soát đơn vị và overflow.
- **Variance/stddev:** cần trạng thái gộp đủ thông tin (ví dụ count/mean/M2 và thuật toán hợp lệ); không cộng các variance đã chia tùy tiện.
- **Median/quantile:** không thể lấy median của medians để ra median toàn tập; cần dữ liệu/structure có merge semantics đúng, đôi khi gần đúng có bounds.
- **Top-K:** cần comparator/tie-breaker và cấu trúc partial đủ candidate; cộng hay nối các danh sách top K một cách ngây thơ không bảo đảm đúng.


## 12. Batch và phân tán: reduce partials chỉ đúng khi bao phủ đủ nguồn

Một batch theo source manifest có thể có các partitions `P0,P1,P2`. Mỗi worker tính `Totals`, sau đó reducer gộp.

### 12.1. Điều kiện phân hoạch

Gọi `D` là tập dữ liệu đủ điều kiện, và `D_p` là tập dữ liệu đủ điều kiện của partition `p`. Để phép tổng hợp đơn giản bằng `⊕` đúng, thường cần:

\[
D=\bigcup_{p\in P}D_p,\qquad
D_p\cap D_q=\varnothing\quad\text{khi }p\ne q.
\]

Đồng thời `⊕` phải là phép kết hợp đúng với business semantics. **Có tính kết hợp không có nghĩa dữ liệu tự không trùng.** Nếu event E01 xuất hiện ở hai partitions và đã bị cộng ở cả hai, phép gộp vẫn nhất quán **về đại số** nhưng sai **về nghiệp vụ**.

### 12.2. Retry không phải một đóng góp mới

~~~text
P1 attempt-1 => Totals(7000,3), ghi thành công
ACK thất lạc
P1 attempt-2 => Totals(7000,3)
~~~

Nếu coordinator cộng cả hai:

\[
(7000,3)\oplus(7000,3)=(14000,6),
\]

thì bị tính trùng. **`plus` associative nhưng không idempotent**; `x⊕x` khác `x` trừ trường hợp đặc biệt. Cần chọn **một partial committed cho mỗi `(logicalRun,sourceCut,partitionId,ruleVersion)`**, không dùng attempt ID như khóa tạo một logical partition mới.

### 12.3. Khi rescale hoặc repartition

Nếu P1 được chia thành P1a/P1b:

- Chứng minh P1a và P1b **không chồng lặp và bao phủ đúng input P1**.
- Không merge đồng thời P1 cũ và hai phần mới nếu cả ba đại diện cùng dữ liệu.
- Bảo vệ key ownership/revision nếu record cùng entity có thể đến hai workers.
- Với output theo nhóm, merged `(sum,count)` phải khớp source cut trước khi công bố.
- Không dùng `parallelStream()` như bằng chứng engine phân tán đã có checkpoint, shuffle, state store hoặc fencing; Java Stream API là **in-process parallelism**, không phải một distributed job coordinator.

### 12.4. Nếu kết quả không khớp

So từng tầng:

1. `rawRows` theo manifest nguồn, file/range/checksum.
2. `invalid/duplicate/filtered/eligible` theo business rule.
3. `eligibleSum/eligibleCount` tại từng partition.
4. `groupedSum/groupedCount` của mỗi partition.
5. Tổng partials sau merge và keys tại output.
6. Bản output được sink publish và consumer thực sự đọc.

Một sum/count đúng từ những partitions đã được xử lý **không chứng minh** một partition bắt buộc không bị bỏ. Trong ví dụ `mergePartitions`, kiểm tra set partition IDs là lớp đầu; production phải đối chiếu **source ranges và expected row counts/checksums có thẩm quyền**.

## 13. Streaming: `Stream.reduce` không tự là stateful streaming engine

Java `Stream<T>` thường đại diện một chuỗi phần tử được duyệt và dùng terminal operation **một lần**. Nó khác với một pipeline Kafka/event stream vô hạn, có checkpoint, watermark, window và keyed state sống lâu.

### 13.1. Micro-batch reduction

Giả sử micro-batch 1 có `(sum=100,count=2)`, micro-batch 2 có `(sum=50,count=1)`. Để cập nhật current aggregate:

\[
State_2 = State_1\oplus Partial_2
=(100,2)\oplus(50,1)=(150,3).
\]

Phép cộng `Totals` phù hợp khi hai batches chứa **những đóng góp mới độc lập, không replay**. Nếu batch 2 là **ảnh tổng tuyệt đối** chứ không phải delta, cộng vào state cũ sẽ làm sai. Cần định nghĩa rõ **partial contribution**, **current state** và **snapshot**.

### 13.2. Retry hoặc event trùng trong stream

Nếu source at-least-once, cùng event có thể được phát lại. Với cộng tổng:

\[
State\oplus Contribution(E01)\oplus Contribution(E01)
\]

đếm E01 hai lần. Không thể sửa bằng cách “dùng reducer có tính kết hợp”. Cần dedup theo event ID/source offset, idempotent state update, checkpoint nhất quán hoặc giao thức sink phù hợp.

### 13.3. Update và retract khác append

Đơn O01 hiện đang `CONFIRMED`, HCM=10000. Revision sau sửa thành HCM=13000:

\[
\Delta sum=-10000+13000=+3000,\quad \Delta count=0.
\]

Nếu chuyển HCM → HN, cần:

\[
HCM: (-oldAmount,-1),\quad
HN: (+newAmount,+1).
\]

Phép gộp signed deltas vẫn có thể associative trên miền số chính xác, nhưng operator phải biết **trạng thái cũ** và **revision có thẩm quyền**. Nếu chỉ lấy mọi changelog record rồi `sum(amount)`, sẽ cộng các ảnh cũ/mới của cùng một đơn và sai.

### 13.4. Event-time windows và watermark

Với window:

\[
W=[startInclusive,endExclusive),
\]

có thể lưu `Totals` theo `(tenantId,region,windowStart)`. Khi watermark/grace policy cho phép phát bản preliminary/final, state có thể được chốt và công bố. Một event đến muộn trong grace có thể tạo **correction delta** hoặc upsert phiên bản mới; event sau grace được side-output/recompute theo policy.

**Watermark** là tín hiệu tiến độ event time theo chính sách, không là bằng chứng source offset đã commit hay một kết quả cuối vĩnh viễn. `reduce` trên một list không tự nhận biết late data, tạo timer hay xử lý checkpoint.

### 13.5. Đối soát thời điểm snapshot

Nếu một worker tính `Totals` đến offset 1200, worker khác đến offset 900, đọc hai partials rồi gọi `reduce` **không** tạo một consistent source cut. Cần mốc checkpoint/source positions phù hợp giữa workers, tránh trộn state của nhiều epoch/result versions.

## 14. `reduce` trong join, group, min/max và các phép không “cộng đơn giản”

### 14.1. Join có thể thay grain

Nếu mỗi order join với ba promotions, sau join một order có thể trở thành ba dòng `(order,promotion)`. `reduce` đếm số rows sau join sẽ trả **số cặp**, không phải số đơn unique. Phải chốt metric grain trước khi tổng hợp:

- `ordersCount` theo `OrderKey`.
- `joinedPairCount` theo `(OrderKey,PromotionKey)`.
- `revenueSum` sau join chỉ đúng nếu business rule cho phép phân bổ/nhân contribution hoặc đã dedup/pre-aggregate đúng.

Một combiner associative không sửa được **join fanout** làm nhân đôi business value.

### 14.2. Min/max với tie-breaker

Nếu cần đơn “mới nhất” theo `eventTime`, hai record có cùng timestamp phải có tie-breaker như `sourceSequence,eventId` để mọi worker chọn giống nhau. Có thể dùng `BinaryOperator.maxBy(comparator)` với comparator tạo thứ tự toàn phần theo nghiệp vụ.

Nếu comparator chỉ so amount và hai record bằng amount nhưng payload khác, kết quả khi merge partial có thể phụ thuộc thứ tự **chọn đối tượng ở tie**, đặc biệt khi order nguồn không ổn định. Chốt comparator/tie policy trước khi dùng `maxBy` làm reduction phân tán.

### 14.3. First/last theo thứ tự đến không là nguồn chân lý

~~~java
Optional<Order> lastSeen = orders.stream()
        .reduce((oldValue, newValue) -> newValue);
~~~

Trên một stream có encounter order, dạng này biểu diễn chọn phần tử cuối theo encounter order; nhưng với stream unordered hoặc partial merge ngoài engine theo thứ tự hoàn thành, **last seen** không bảo đảm latest revision. Nếu cần bản cuối theo source sequence/event time, **so key/sequence có thẩm quyền**, không dùng arrival order.

### 14.4. Distinct count

Nếu P0 có IDs `{A,B}` và P1 có `{B,C}`, cộng `distinctCount(P0)=2` và `distinctCount(P1)=2` thành 4 là sai; global distinct là 3. Trạng thái partial đúng có thể là **tập ID** với phép union (kết hợp, giao hoán, idempotent) hoặc một sketch có merge semantics và sai số đã công bố.

Chú ý: `Set union` idempotent với phần tử trùng, nhưng **không đồng nghĩa** một tổng tiền gắn mỗi ID cũng idempotent nếu thiếu quy tắc chọn/so giá trị.

### 14.5. Top-K

Lấy top-K từng partition rồi merge candidates và chọn top-K toàn cục có thể đúng trong một số trường hợp khi comparator là thứ tự toàn phần, K cố định và mỗi input record không bị xử lý trùng; nhưng không được chỉ **ghép danh sách đã sort** và tin thứ tự hoàn thành tasks là thứ tự ranking. Tie-breaker và dedup key phải đúng; với top-K sau join hoặc update/tombstone, cần xem lại state/correction.

## 15. Hiệu năng: khi nào song song giúp, khi nào làm chậm?

`parallelStream()` phân tách công việc, nhưng cũng phải trả chi phí chia task, boxing, contention, scheduling và combine.

### 15.1. Một số yếu tố ảnh hưởng

| Yếu tố | Ảnh hưởng |
| --- | --- |
| Kích thước input | Dữ liệu ít có thể không bù được overhead |
| Loại nguồn/spliterator | `ArrayList` dễ tách hơn nguồn khó chia hoặc I/O blocking |
| Chi phí mỗi phần tử | Tính toán CPU đủ lớn mới có cơ hội speedup |
| Combiner | Combiner đắt hoặc tạo bản copy lớn có thể giảm lợi ích |
| Số group/hot keys | Grouping/map merge có thể tranh chấp hoặc skew |
| Boxing | `Stream<Long>` tốn boxing hơn `LongStream` khi chỉ cộng số |
| Memory allocation | Immutable `Totals` mỗi record tạo object, cần đo GC |
| CPU availability | Dùng common ForkJoinPool có thể ảnh hưởng tasks khác |
| I/O, network, sink | Parallel CPU không tự tăng băng thông downstream |
| Encounter order | Giữ thứ tự có thể tăng chi phí; bỏ order chỉ khi business semantics cho phép |
| Floating point | Đổi cây merge có thể đổi bit kết quả |

`Stream.reduce` là một abstraction đúng về ý nghĩa tổng hợp, **không bảo đảm nhanh hơn** vòng lặp. Với chỉ một phép cộng đơn giản trên mảng `long[]`, `LongStream.of(array).sum()` có thể rẻ hơn reduce các record boxed. Với group state phong phú và nghiệp vụ nhiều bước, collector/stream giúp tổ chức code, nhưng **benchmark trên workload thật** quyết định.

### 15.2. Tránh benchmark sai

Không đo một lần run với JVM lạnh rồi kết luận parallel chậm/nhiều lần nhanh. Cần:

1. Tạo input **đại diện**, gồm phân bố group hot/cold, null/duplicate thực tế đã định nghĩa.
2. Warmup JVM và đo lặp lại.
3. Tách thời gian parse/I/O khỏi reduction nếu đang so CPU reduction.
4. Theo dõi throughput, p95/p99, allocation, GC và số thread thực tế.
5. Đối soát **cùng output** theo grain/rule/source cut trước khi so speed.
6. Đo với batch size, core count và contention tương tự production.
7. Tránh thay đồng thời algorithm, data order, types và concurrency rồi quy kết chênh lệch cho `parallelStream()`.

Một phương án chạy nhanh nhưng **đếm trùng sau retry** không phải tối ưu đúng.

## 16. Kiểm thử các điều kiện đại số của `reduce`

Trước khi đưa một reducer vào pipeline phân tán, cần test **law**, không chỉ test một danh sách nhỏ.

### 16.1. Identity law

Với `ZERO = Totals(0,0)` và một state `a` bất kỳ:

~~~java
if (!ZERO.plus(a).equals(a)
        || !a.plus(ZERO).equals(a)) {
    throw new AssertionError("Identity law failed");
}
~~~

Tạo state test có cả sum=0,count=0; sum>0,count>0; nếu domain cho phép signed correction thì thêm sum/count âm hợp lệ ở delta layer. Không dùng `new Totals(1,1)` làm identity.

### 16.2. Associativity law

~~~java
Totals a = new Totals(100, 1);
Totals b = new Totals(250, 2);
Totals c = new Totals(0, 1);

Totals left = a.plus(b).plus(c);
Totals right = a.plus(b.plus(c));

if (!left.equals(right)) {
    throw new AssertionError("Associativity failed");
}
~~~

Test này kiểm một bộ giá trị; property-based test nên sinh nhiều bộ trong **miền không overflow**. Với `double` không yêu cầu exact identity/associativity theo bit vì số học máy khác toán học; phải có policy về tolerance/reproducibility.

### 16.3. Compatibility law của overload ba tham số

~~~java
Totals u = new Totals(1000, 2);
Order t = new Order(
        "O42", "A", "HCM", 50, Status.CONFIRMED);

Totals left = u.plus(
        ZERO.plus(new Totals(t.amountCents(), 1)));
Totals right = u.plus(
        new Totals(t.amountCents(), 1));

if (!left.equals(right)) {
    throw new AssertionError("Compatibility failed");
}
~~~

Nếu combiner của bạn khác logic gộp `Totals`, hãy test chính combiner đó thay vì một phiên bản “đã sửa” như minh họa. Điều kiện tổng quát là:

\[
combiner(u,accumulator(identity,t))
=accumulator(u,t).
\]

### 16.4. Partition invariance

Lấy cùng tập eligible, chia thành các phân hoạch khác nhau rồi so:

~~~text
reduce(D) == combine(reduce(P0), reduce(P1), reduce(P2))
reduce(D) == combine(reduce(Q0), reduce(Q1))
~~~

Khi inputs không giao nhau và bao phủ đủ, hai cách phải khớp theo kiểu số và semantics. Với các phép cần bảo toàn encounter order, test phải giữ **thứ tự gốc** khi chia/merge; không tùy tiện đảo partitions.

### 16.5. Permutation invariance chỉ khi thật sự giao hoán

Nếu `⊕` cũng commutative, đổi thứ tự input/merge có thể vẫn cho kết quả. Nhưng với concat/list xây theo thứ tự, permutation invariance **không** phải yêu cầu đúng. Thay vì test tất cả permutations đều bằng nhau, test giữ encounter order và thứ tự có thẩm quyền.

### 16.6. Side-effect and interference tests

Phát hiện code phụ thuộc mutable state:

- Chạy nhiều lần parallel với input giống nhau, so output.
- Dùng `List.copyOf` của immutable records làm input kiểm chứng.
- Thử không cho mutate input trong `map/filter/reduce`.
- Kiểm tra không dùng `AtomicLong`/global mutable map làm “accumulator” ngầm khi không có hợp đồng.
- Nếu cần một collector mutable, kiểm tra supplier cấp container mới và không leak giữa tasks.
- Khi dùng `ConcurrentHashMap`, kiểm tra tính đúng của **snapshot/commit** ngoài an toàn của từng thao tác.

**Chỉ chạy lặp và thấy cùng kết quả không chứng minh không có race.** Cần kiểm tra thiết kế, phân tích code và fault/concurrency tests.

## 17. Ma trận kiểm thử dữ liệu, lỗi và boundary

| Tình huống | Điều kiện PASS |
| --- | --- |
| Stream rỗng với `reduce(BinaryOperator)` | `Optional.empty` |
| Stream rỗng với `reduce(0, sum)` | 0 theo hợp đồng |
| Stream rỗng với `Totals(0,0)` | Count=0, average không xác định |
| Một record eligible amount=0 | Count=1, sum=0 |
| Tám record eligible trong ví dụ | Sum=13000, count=8 |
| Một record CANCELED | Không vào eligible total |
| Các groups A/HCM, A/HN, B/HCM, B/HN | Sum/count khớp bảng tham chiếu |
| Identity không trung hòa | Property test FAIL |
| Combiner `max` nhưng accumulator cộng | Compatibility FAIL |
| Combiner dùng phép trừ | Associativity FAIL |
| Mutable `ArrayList` identity | Không sử dụng như valid reduce |
| Accumulator mutate input source | Từ chối thiết kế interfering |
| Sequential vs parallel trên exact sum/count | Kết quả tương đương |
| Chia lại partition 1→3→7 | Sum/count giữ nguyên với coverage đủ |
| Thiếu partition P2 | Fail source manifest coverage |
| Retry cùng partition P1 | Không tính hai partial attempts |
| Join 1:N | Không nhầm joined rows với distinct entities |
| Hai đơn cùng OrderId nhưng khác tenant | Grain phân biệt tenant |
| Revision mới của cùng đơn | Chọn current/retract cũ trước aggregate |
| Double (1e16,-1e16,1) | Nhận ra order-dependent rounding |
| Long overflow | Detect bằng `Math.addExact` hoặc số lớn hơn |
| BigDecimal scale khác | So numerical value bằng `compareTo` khi phù hợp |
| Average của partitions với counts khác | Dùng global sum/count, không average averages |
| Source record null / thiếu field | Validate theo contract trước reduce |
| Currency khác | Không cộng nếu chưa có conversion rule/version |
| Map.groupingBy có hot key | Kiểm tra correctness lẫn contention |
| Top-K có ties | Comparator total và tie-breaker |
| Window boundary đúng `endExclusive` | Event thuộc window kế tiếp |
| Late event sau final | Correction/side output theo hợp đồng |
| Source offset chưa checkpoint sau sink | Replay không nhân side effects |
| Worker cũ mất lease | Fencing từ chối commit trễ |
| Kết quả có tổng đúng nhưng group sai | Per-group reference phát hiện |
| Map output không giữ order | Sort comparator trước xuất bản |

## 18. Bài tập thực hành có đáp án

### 18.1. Identity nào đúng cho phép nhân?

~~~java
int product = List.of(2, 3, 4)
        .stream()
        .reduce(1, (a, b) -> a * b);
~~~

**Đáp án:** `1` vì `1×x=x×1=x`. Nếu chọn 0, mọi tích trở thành 0.

### 18.2. Tại sao không dùng phép trừ cho reduction phân tán?

**Đáp án:** `(a-b)-c` khác `a-(b-c)` nói chung; đổi cây merge làm kết quả thay đổi. Với nghiệp vụ tổng signed deltas, mã hóa dấu vào data rồi dùng phép cộng.

### 18.3. Vì sao `reduce(100, sum)` không biểu diễn “tổng cộng từ 100” đúng khi parallel?

**Đáp án:** Trong cơ chế chia task, identity 100 có thể tham gia vào nhiều partial; nó không là neutral của sum. Muốn cộng thêm một giá trị cơ sở 100 **một lần**, tính `reduce(0,sum)` rồi cộng 100 sau cùng, với overflow policy rõ ràng.

### 18.4. `String::concat` có hợp lệ không?

**Đáp án:** Có thể hợp lệ: phép nối `String` kết hợp và identity là chuỗi rỗng, nhưng **không giao hoán**. Khi cần thứ tự, giữ ordered source/encounter order hoặc áp sequence comparator trong pipeline phân tán; không merge tùy thứ tự RPC hoàn thành.

### 18.5. Vì sao average của các average sai?

Có `P0=(sum=100,count=1)` và `P1=(sum=1000,count=10)`.

**Đáp án:** Average toàn bộ bằng `1100/11=100`. Trong bộ số này, hai local averages đều 100 nên tính trung bình local tình cờ vẫn đúng; **đó không chứng minh quy tắc hợp lệ**. Chỉ cần thêm `P2=(sum=90,count=3)`, average của ba local averages ≈76,67, còn global average bằng `1190/14=85`. Vì vậy phải giữ `(sum,count)`.

### 18.6. Combiner có `Math.max` khi accumulator dùng cộng thì sao?

**Đáp án:** Các partial sums bị chọn bỏ theo max; mặc dù max associative, nó không tương thích với accumulator tạo tổng. Condition `combiner(u,accumulator(identity,t))=accumulator(u,t)` không thỏa nói chung.

### 18.7. `HashMap` chung trong `parallelStream().forEach` có an toàn không?

**Đáp án:** Không. Mutate chung `HashMap` trong parallel có data race. Dùng `groupingBy`/`collect` hoặc cơ chế keyed state đã chốt, thay vì shared mutable side effect.

### 18.8. `Math.addExact` có làm cộng số bất biến trong mọi thứ tự không?

**Đáp án:** Nó giúp phát hiện overflow, không biến miền `long` thành vô hạn. Với dữ liệu có hủy nhau, một cây merge có thể overflow trung gian trước khi kết quả cuối hợp lệ. `BigInteger` hoặc ràng buộc miền số có thể cần thiết.

### 18.9. Khi nào dùng `Optional<T> reduce(BinaryOperator)`?

**Đáp án:** Khi muốn phân biệt có/không có phần tử, như tìm max trên tập rỗng. Không tự thay `Optional.empty` bằng giá trị 0 nếu 0 là một giá trị nghiệp vụ có ý nghĩa.

### 18.10. Một event được replay thì associative sum có xử lý trùng không?

**Đáp án:** Không. `x+x=2x` cho tổng; associative không đồng nghĩa idempotent. Cần dedup, nguồn/log offset, transaction hoặc commit key để tránh đếm một logical event hai lần.

### 18.11. Khi source partition P2 bị thiếu, reducer vẫn cho sum/count nội bộ cân bằng. Có thể publish?

**Đáp án:** Không. Phải đối chiếu expected source manifest/cut/offset ranges. Algebraic checks chỉ chứng minh những dữ liệu **đã nhận** được tính nhất quán, không chứng minh đủ nguồn.

### 18.12. Một update của đơn chuyển HCM sang HN xử lý thế nào?

**Đáp án:** Rút đóng góp cũ khỏi HCM rồi cộng ảnh mới vào HN theo revision có thẩm quyền; chỉ giảm/cộng trực tiếp ở aggregate khi có before-state và idempotency. Nếu chỉ cộng amount sau update, báo cáo có thể giữ số tiền cũ ở HCM.

## 19. Checklist cho code review và thiết kế reduce

- **Grain:** Mỗi phần tử là event, current entity, joined row hay signed delta?
- **Filter/normalize:** Đã validate null, type, currency, timestamp, revision trước reduce?
- **Identity:** Có trung hòa cả trái và phải với mọi partial state hợp lệ?
- **Associativity:** Có thể đặt dấu ngoặc lại mà không đổi kết quả theo kiểu số và contract?
- **Compatibility:** Với overload ba tham số, combiner có tương thích với accumulator không?
- **Mutability:** Accumulator có mutate shared identity/source/global state không?
- **Order:** Phép toán cần encounter order hay commutative? Có thứ tự source có thẩm quyền?
- **Empty:** Stream rỗng cần Optional, zero state hay business error?
- **Numerics:** Long overflow, double rounding, BigDecimal scale/rounding đã xử lý?
- **Average/rate:** Có giữ numerator/denominator thay vì average tỷ lệ sớm?
- **Grouping:** Cần `groupingBy`/`collect` thay vì reduce một mutable map?
- **Parallel:** Có thử sequential/parallel và các cách chia partition?
- **Batch:** Source manifest/partitions/checksums đầy đủ và không overlap?
- **Streaming:** Checkpoint, event-time windows, retractions, late correction được giải quyết ở tầng state?
- **Distributed:** Có unique committed partial, owner fencing và retry idempotency?
- **Output:** Per-group sum/count được đối soát trước atomic/versioned publication?
- **Performance:** Đã đo parallel overhead, boxing, allocation, GC, hot key và throughput?
- **Tests:** Có property tests identity, associativity, compatibility, partition invariance và edge cases?

## 20. Tổng kết

`reduce` không đơn thuần là “lặp rồi cộng”. Nó là cách biểu diễn một **phép tổng hợp có thể phân rã và ghép lại** khi những điều kiện của nó được thỏa mãn: **phần tử trung hòa đúng, tính kết hợp đúng, accumulator/combiner tương thích và không phụ thuộc mutable shared state**. Giao hoán là điều kiện khác; nó chỉ cần khi ngữ nghĩa cho phép đảo thứ tự dữ liệu hoặc các partial.

Trong DATA_PROCESSING, những điều kiện này liên hệ trực tiếp với **Java Collections, Stream API, batch, streaming và xử lý phân tán**. Một reducer `(sum,count)` bất biến có thể dùng cho tuần tự, parallel và merge theo partition, nhưng **chưa đủ** để xử lý duplicate, revision, join fanout, late events, source completeness, checkpoint và sink commit. Chốt **grain, source cut, phiên bản, kiểu số và quyền sở hữu state**, kiểm tra các luật đại số cùng kết quả tham chiếu, rồi mới tối ưu parallelism để pipeline có kết quả **đúng, tái lập được và có thể đối soát**.
