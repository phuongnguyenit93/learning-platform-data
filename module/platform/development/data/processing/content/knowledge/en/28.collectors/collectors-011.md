# Thiết kế Collector với supplier, accumulator, combiner và finisher

> **Chương:** Collector  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Thiết kế một `Collector<T,A,R>` đúng hợp đồng của Java Stream API: tạo container qua `supplier`, đưa từng phần tử vào bằng `accumulator`, hợp nhất kết quả từng nhánh bằng `combiner` và chuyển sang đầu ra qua `finisher`. Học viên hiểu tính kết hợp, phần tử đơn vị, ranh giới mutable/immutable, `Collector.Characteristics` và cách kiểm chứng khi chạy tuần tự, song song hoặc chuyển sang xử lý dữ liệu phân tán.

Một pipeline nhận các sự kiện thanh toán, cần gom tổng tiền theo ngày/sản phẩm và chống bản tin được giao lại. Khi dữ liệu còn ít, một vòng `for` và `HashMap` có thể đủ. Khi chuyển sang `parallelStream()`, cùng logic thường sai nếu nhiều threads cập nhật chung một `HashMap` hoặc nếu mỗi nhánh tính một phần rồi **combiner làm mất thông tin**. Một Collector tự thiết kế cho phép diễn đạt rõ bốn trách nhiệm; tuy vậy **API không thay ta thiết kế quy tắc nghiệp vụ, xử lý replay hay commit nguồn**.

Bài này xây dựng Collector minh họa trên Java 17 với 12 thông điệp nguồn, 9 sự kiện logic, 3 bản phát lại, 7 khoản thanh toán được chọn và tổng **275,00 USD**. Dữ liệu được chia thành nhiều nhánh rồi hợp nhất nhưng phải cho **cùng kết quả**. Từ ví dụ đó, ta phân biệt việc gộp trên Stream hữu hạn với xử lý batch, event streams, window, backpressure và hệ phân tán.

## 1. Collector là giao thức tích lũy, không chỉ là `toList()`

Trong Java Stream API, một `Collector<T,A,R>` mô tả cách biến các phần tử loại `T` thành kết quả loại `R` thông qua một trạng thái tích lũy trung gian loại `A`.

- **T — input element:** Mỗi sự kiện, bản ghi hoặc dòng đã chuẩn hóa.
- **A — mutable accumulation type:** Bộ chứa tạm để nhận nhiều phần tử và gộp partial results.
- **R — result type:** Đầu ra cuối cùng được consumer sử dụng; có thể khác A.

Các Collector sẵn có như `Collectors.toList()`, `groupingBy()`, `counting()`, `mapping()`, `partitioningBy()`, `summarizingInt()` và `teeing()` đều che đi ít nhất một phần giao thức này. Khi không Collector nào sẵn có thể hiện đầy đủ yêu cầu, có thể dùng `Collector.of(...)`.

### Bốn hàm chính

| Thành phần | Kiểu hàm | Trách nhiệm | Câu hỏi thiết kế |
| --- | --- | --- | --- |
| **supplier** | `Supplier<A>` | Tạo container tích lũy mới | Một nhánh có trạng thái rỗng hợp lệ chưa? |
| **accumulator** | `BiConsumer<A,T>` | Đưa một phần tử vào state của nhánh | Bản ghi lỗi, replay, xung đột đi đâu? |
| **combiner** | `BinaryOperator<A>` | Gộp hai trạng thái tích lũy cùng loại | Có bảo toàn tổng/khóa và không phụ thuộc cách chia nhánh không? |
| **finisher** | `Function<A,R>` | Biến state đã hoàn chỉnh thành kết quả | Đầu ra có bất biến, đủ metadata và không lộ state dùng chung không? |

Có thể tạo bằng:

~~~java
Collector<T, A, R> collector = Collector.of(
    supplier,
    accumulator,
    combiner,
    finisher
);
~~~

Đối với Collector có trạng thái đầu ra chính là container A, còn có overload dùng ba hàm với *identity finish*. Không nên sử dụng overload ba hàm chỉ vì ngắn hơn nếu thực tế cần kiểm tra, tính toán hoặc đóng băng state để trả R.

### Một Collector hoạt động như thế nào?

~~~mermaid
flowchart TD
    S["Stream<T> hữu hạn"] --> P["Chia thành các nhánh logic"]
    P --> A["supplier -> A1"]
    P --> B["supplier -> A2"]
    P --> C["supplier -> A3"]
    A --> AA["accumulator(A1, T)"]
    B --> BB["accumulator(A2, T)"]
    C --> CC["accumulator(A3, T)"]
    AA --> M["combiner(A1, A2) -> A12"]
    BB --> M
    M --> N["combiner(A12, A3) -> A123"]
    CC --> N
    N --> F["finisher(A123) -> R"]
~~~

Đây là mô hình khái niệm. JVM **không hứa** có đúng ba nhánh hoặc gọi combiner một lần trên mọi luồng. Một stream tuần tự có thể chỉ dùng một container; một stream song song có thể dùng nhiều containers/combiner calls. Code phải đúng **dù cách phân chia và thứ tự gộp khác nhau** trong phạm vi các bảo đảm của Collector.

## 2. Khi nào tự tạo Collector thay vì dùng Collector có sẵn?

Bắt đầu bằng giải pháp đơn giản. Nếu chỉ cần tổng giá trị:

~~~java
BigDecimal total = payments.stream()
    .map(Payment::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Nếu chỉ cần nhóm theo khóa:

~~~java
Map<String, Long> counts = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::productId,
        Collectors.counting()
    ));
~~~

Nếu mỗi input là một event khác biệt và cần tổng theo sản phẩm:

~~~java
Map<String, BigDecimal> sums = payments.stream()
    .collect(Collectors.toMap(
        Payment::productId,
        Payment::amount,
        BigDecimal::add
    ));
~~~

Ba ví dụ trên **không tự khử trùng lặp theo eventId**. Hai payments cùng productId vẫn phải được cộng nếu chúng là hai events độc lập, nhưng một bản phát lại của cùng eventId thì không được cộng lần thứ hai.

Tự thiết kế Collector có ích khi cần kết hợp nhiều yêu cầu trong một hợp đồng, chẳng hạn:

1. Đếm số source messages thực sự xuất hiện trong snapshot.
2. Nhận diện logical event identity và replay trùng payload.
3. Từ chối cùng identity có payload mâu thuẫn.
4. Lọc `PAID` và `USD` theo quy tắc đã chốt.
5. Gom `sum` và `count` theo nhóm ngày/sản phẩm.
6. Trả báo cáo bất biến, có audit counts, deterministic key ordering.
7. Hợp nhất partial states từ nhiều nhánh đúng như thực thi tuần tự.

**Không mặc nhiên tạo Collector riêng để “tối ưu hiệu năng”.** Thiết kế sai có thể tăng bộ nhớ, khó kiểm thử và giảm tốc độ. Hãy ưu tiên Collector sẵn có khi biểu diễn đầy đủ nghiệp vụ.

### Khác biệt giữa `collect(Collector)` và `reduce(...)`

`reduce` hướng tới một phép kết hợp giá trị theo identity/accumulator/combiner; thông thường cần tránh mutate identity dùng chung. `collect` hỗ trợ **mutable reduction**, trong đó accumulator được phép thay đổi container A riêng của nhánh; combiner gộp các containers.

Một anti-pattern:

~~~java
List<String> bad = stream.reduce(
    new ArrayList<String>(),
    (list, item) -> {
        list.add(item);   // MUTATE identity trong reduce
        return list;
    },
    (a, b) -> {
        a.addAll(b);
        return a;
    }
);
~~~

Code này vi phạm cách dùng reduce với identity mutable, đặc biệt nguy hiểm trong parallel reduction. Với danh sách, dùng `collect(Collectors.toList())` hoặc `Collector.of(ArrayList::new, List::add, ...)` với combiner đúng.

## 3. Supplier: Tạo một bộ chứa rỗng, độc lập và đúng kiểu

`supplier` là nhà máy tạo state:

~~~java
Supplier<Map<String, BigDecimal>> supplier =
    HashMap::new;
~~~

Hợp đồng quan trọng:

- Mỗi lần gọi phải tạo **container độc lập** nếu Collector không được định nghĩa theo cơ chế concurrent shared state.
- Container mới phải thể hiện **phần tử đơn vị** của phép gộp: không có records, không có tiền cộng sẵn, không có conflicts giả.
- Đừng lấy Map/List dùng chung qua static field rồi trả lại trong mỗi lần supplier.
- Không tạo state trỏ tới một cache mutable ngoài Collector nếu nhiều nhánh có thể cùng thay đổi.
- Không mở tài nguyên khó đóng (socket, DB transaction) ngay trong supplier nếu không có vòng đời đóng/rollback rõ.

### Supplier sai: Trả cùng một Map

~~~java
Map<String, Long> shared = new HashMap<>();

Supplier<Map<String, Long>> wrong = () -> shared;

// Các partial branches có thể nhận CHÍNH cùng Map.
// Combiner lúc đó có thể tự cộng Map với bản thân.
~~~

Với Collector thông thường, Stream framework có thể tạo nhiều containers. Nếu chúng thật ra là một instance, các partials không độc lập, có race khi parallel và combiner không còn hợp lệ.

### Supplier đúng với state chuyên biệt

~~~java
static final class State {
    long rawCount;
    final Map<String, BigDecimal> amounts = new HashMap<>();
}

Supplier<State> correct = State::new;
~~~

Dù dùng class mutable riêng, cần hiểu **khóa Map là gì**. Nếu nó là productId, cộng từng payment vào Map là aggregation, không phải dedup eventId. Nếu nó là eventId, cần kiểm tra canonical payload khi trùng.

### Có thể supplier được gọi mấy lần?

Không nên assert “supplier luôn gọi một lần”. Trong một thực thi tuần tự điển hình có thể là một lần; trong `parallelStream()`, framework có thể tạo nhiều states. Đừng sinh business operation ID bằng việc increment counter trong supplier rồi coi số lần gọi là số business partitions hay số source tasks.

## 4. Accumulator: Nhận một phần tử và cập nhật state của nhánh

`accumulator` có dạng:

~~~java
BiConsumer<State, Payment> accumulator =
    (state, event) -> state.accept(event);
~~~

Nhiệm vụ của nó là **kết hợp một phần tử đầu vào vào state tích lũy**, theo đúng hợp đồng identity, validation và aggregation.

### Dữ liệu sai và dữ liệu trùng khác nhau

| Input tình huống | Ứng xử thường đúng | Không nên |
| --- | --- | --- |
| Event thiếu eventId | Invalid/quarantine hoặc fail | Cho vào Map với một khóa null chung |
| Hai eventId khác nhau, cùng product | Hai contributions độc lập | Giữ một vì productId trùng |
| Cùng eventId, cùng canonical payload | Replay; một logical event | Cộng tiền lần thứ hai |
| Cùng eventId, payload khác | Conflict hoặc versioned correction | First/last-wins im lặng |
| `status=PENDING` đúng schema | Filter/route theo hợp đồng | Gán lỗi kỹ thuật |
| Bản `PAID` không thuộc USD branch | Filter/route | SUM USD chung EUR |
| Amount null/sai định dạng | Validation error | Bỏ qua bằng exception swallow |
| EventTime muộn | Áp window/late policy | Mặc nhiên gọi bản ghi poison |

Trong code minh họa của bài, input đã được **chuẩn hóa** trước `collect`. Accumulator chỉ đếm source messages và hợp nhất bản ghi theo **logical event key**. Finisher sẽ quyết định lọc và tổng hợp từ tập eventIds unique.

### Accumulator không nên chứa side effects bên ngoài

~~~java
// Anti-pattern:
accumulator = (state, event) -> {
    paymentApi.charge(event);  // Không idempotent
    state.count++;
};
~~~

Nếu pipeline được chạy lại từ source hoặc framework chia nhánh khác, việc charge không có protocol có thể nhân effects. Thay vào đó, Collector tạo **kết quả dữ liệu**; phần ghi sink cần một bước riêng có idempotency key, transaction/outbox hoặc giao thức commit thích hợp.

### Accumulator không phải nơi ghi source offset

Một lời gọi accumulator thành công chỉ chứng minh phần tử được đưa vào container **trong lần tính này**. Nếu process crash trước sink/checkpoint, kết quả có thể mất. Không ACK broker hoặc đánh dấu file chunk COMMITTED ngay trong callback nếu chưa có cam kết bền vững.

## 5. Combiner: Bộ phận dễ sai nhất khi chuyển sang song song

`combiner` nhận hai states A và trả về một state A thể hiện đúng **hợp** của contributions trong hai states.

Ví dụ khi state chứa Map product → sum:

~~~java
BinaryOperator<Map<String, BigDecimal>> combine =
    (left, right) -> {
        right.forEach((key, amount) ->
            left.merge(key, amount, BigDecimal::add));
        return left;
    };
~~~

Phần quan trọng là **gộp toàn bộ right vào left và trả left**, không đơn giản trả left rồi làm mất right.

### Các combiner sai thường gặp

~~~java
// Sai: bỏ mọi dữ liệu của right.
(left, right) -> left

// Sai: chỉ cộng tổng toàn cục, bỏ số dòng/keys
// khi business report còn yêu cầu counts.
(left, right) -> {
    left.total = left.total.add(right.total);
    return left;
}

// Sai: append list replays không chống duplicate
// khi hai partials có cùng logical eventId.
(left, right) -> {
    left.events.addAll(right.events);
    return left;
}
~~~

Một combiner không được “chỉ chạy được trên fixture không trùng khóa giữa nhánh”. Chính **cross-partition duplicate** thường là điểm quan trọng nhất cần kiểm thử.

### Vì sao combiner có thể mutate left?

Trong Collector không có đặc tính `CONCURRENT`, framework quản lý các accumulation containers và ghép partial results theo hợp đồng, nên combiner kiểu mutate-left-return-left là mẫu phổ biến. Nhưng điều đó **không cho phép** dùng một shared state từ supplier hoặc để consumer khác cùng sửa left ngoài pipeline.

Nếu state chứa object mutable nested như `Map<Key,List<Event>>`, khi merge phải rõ có cần copy, giữ ownership và tránh các alias khiến hai partial states cùng trỏ một List. `List.addAll` lên một list được chia sẻ với nơi khác có thể làm sai state.

### Tính kết hợp của phép merge

Với các states hợp lệ A, B, C, phép gộp cần tương đương về kết quả:

\[
(A\oplus B)\oplus C \equiv A\oplus(B\oplus C).
\]

Khi accumulator và combiner dùng phép toán khác semantics, kết quả tuần tự và song song có thể không bằng nhau dù không có exception.

- BigDecimal exact sum (không rounding trung gian): phù hợp cho tổng tiền cùng currency.
- Count dùng `Math.addExact`: phát hiện tràn số, không âm thầm wrap.
- Chọn sourceVersion lớn nhất: phù hợp nếu cùng version có payload không mâu thuẫn.
- First-arrival-wins: phụ thuộc thứ tự partials, thường không phù hợp với dữ liệu phân tán.
- Chọn maximum price: **không** tương đương latest version, vì giá có thể giảm.

## 6. Finisher: Biến state nội bộ thành đầu ra có hợp đồng

`finisher` có dạng:

~~~java
Function<State, Report> finisher = State::finish;
~~~

Finisher có thể:

- Tính metrics cuối từ state tích lũy.
- Kiểm tra raw/unique/replay và số records được chọn/lọc.
- Gom theo business group key sau dedup.
- Sắp xếp key ổn định để dễ đối chiếu và serialize.
- Trả immutable Map/report để downstream không sửa dữ liệu đã chốt.
- Tạo metadata như inputSnapshotId, ruleVersion và currency nếu những giá trị này đã được pin.

Finisher **không nên** làm điều gì làm mất sự đúng đắn nếu framework chọn một merge tree khác. Nó được gọi sau khi đã có state toàn cục cho một phép `collect`; không nên giả định nó sẽ được gọi mỗi phần tử.

### Không trả trực tiếp mutable Map nếu cần snapshot bất biến

~~~java
// Không nên trong pipeline cần output bất biến:
Function<State, Map<String, BigDecimal>> leaky =
    state -> state.amounts;

// Tốt hơn: trả một bản sao không thể sửa
// (vẫn cần bảo đảm các values cũng immutable).
Function<State, Map<String, BigDecimal>> frozen =
    state -> Map.copyOf(state.amounts);
~~~

`Map.copyOf` không giữ iteration order được cam kết; nếu cần xuất theo key order, dùng `Collections.unmodifiableSortedMap(new TreeMap<>(...))`. Immutable Map chỉ bảo vệ **mapping**, còn các object value mutable bên trong có thể vẫn bị sửa. `BigDecimal` là immutable, nên phù hợp.

### `IDENTITY_FINISH` chỉ đúng khi finisher thực sự là identity

Không đánh dấu Collector có đặc tính `IDENTITY_FINISH` khi A là một mutable State và R là immutable Report. Framework có thể bỏ qua finisher theo đặc tính ấy, dẫn đến kiểu/kết quả sai. Nếu dùng `Collector.of(supplier, accumulator, combiner, finisher)` thì **đừng** tự thêm `IDENTITY_FINISH` trừ khi thật sự có identity finish hợp lệ.

## 7. Hợp đồng Collector: Identity, associativity và equivalence

Collector phải được thiết kế sao cho chia/ghép không đổi kết quả về mặt nghiệp vụ.

### 7.1. Identity của supplier

Với một container A đang tích lũy và một container mới E = supplier.get():

\[
\operatorname{combine}(A,E)\equiv A,
\]

và E không chứa dữ liệu “đã xử lý” giả. Với counter, E có count 0; với Map, E rỗng; với BigDecimal sum, E có tổng 0.00 (nếu đã được dùng làm đơn vị).

### 7.2. Associativity và phân chia nguồn

Ví dụ input [E01,E02,E03,E04] có thể được gộp:

~~~text
Partitioning 1:  [E01,E02,E03,E04]
Partitioning 2:  [E01,E02] + [E03,E04]
Partitioning 3:  [E01] + [E02] + [E03,E04]
~~~

Sau khi dùng accumulator trong mỗi nhánh và combiner, finisher phải trả cùng business summary, cùng unique event IDs và cùng totals. Nếu Collector có khai báo `UNORDERED`, còn phải bảo đảm order không ảnh hưởng kết quả; nếu không khai báo, framework có trách nhiệm giữ những ràng buộc order thích hợp.

### 7.3. Equivalence của kết quả

Hai containers có thể có `HashMap` với iteration order khác nhưng tạo **cùng result** theo business keys/values. Không so `toString()` của một HashMap để chứng minh tính đúng. Hãy so:

- Tập logical eventIds và canonical payload.
- Số raw deliveries, replays và conflicts.
- Tập group keys và từng (sum,count).
- Tổng toàn cục, currency, source snapshot và ruleVersion.
- Tính bất biến/không lộ mutable accumulator.

### 7.4. Combiner không được phụ thuộc lịch chạy

Những lựa chọn đáng ngờ:

~~~java
// Không được dùng "worker nào hoàn tất sau thì thắng".
(left, right) -> System.nanoTime() % 2 == 0
    ? left : right

// Không được tự cộng double rồi cam kết bitwise
// identical trên mọi cây gộp nếu phép cộng không
// kết hợp chính xác theo floating-point.
(left, right) -> left + right
~~~

Phép cộng double có thể cho khác biệt làm tròn theo merge tree. Với tiền nên dùng `BigDecimal` có scale/rule rõ hoặc số nguyên minor units có kiểm tra overflow. Tránh gọi API/clock/random trong combiner.

## 8. Fixture: Sự kiện thanh toán có replay nằm ở nhiều nhánh

Để kiểm chứng supplier, accumulator, combiner và finisher, dùng **một snapshot bất biến** của ngày 2026-11-28 UTC, tenant SHOP. Mỗi sự kiện chuẩn hóa có eventId, productId, status, currency và amount.

Business identity là `(tenant,eventId)`. Hai dòng cùng identity và **cùng canonical payload** là replay; cùng identity nhưng payload khác là conflict, không phải hai khoản thanh toán độc lập.

### 8.1. Nguồn 12 thông điệp

| Raw row | eventId | Product | Status | Currency | Amount | Diễn giải |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | E01 | A | PAID | USD | 100.00 | Unique, được chọn |
| 2 | E02 | A | PAID | USD | 40.00 | Unique, được chọn |
| 3 | E03 | B | PAID | USD | 50.00 | Unique, được chọn |
| 4 | E04 | B | PENDING | USD | 90.00 | Unique, không thuộc PAID |
| 5 | E05 | B | PAID | USD | 30.00 | Unique, được chọn |
| 6 | E06 | C | PAID | USD | 20.00 | Unique, được chọn |
| 7 | E07 | A | PAID | EUR | 60.00 | Unique, không thuộc USD |
| 8 | E08 | C | PAID | USD | 10.00 | Unique, được chọn |
| 9 | E09 | B | PAID | USD | 25.00 | Unique, được chọn |
| 10 | E03 | B | PAID | USD | 50.00 | Replay E03 |
| 11 | E01 | A | PAID | USD | 100.00 | Replay E01 |
| 12 | E05 | B | PAID | USD | 30.00 | Replay E05 |

Cùng product B có ba sự kiện thanh toán **E03, E05 và E09** hợp lệ. Đó không phải lỗi trùng khóa productId; phải cộng cả ba **sau khi dedup theo eventId**.

### 8.2. Kết quả kỳ vọng

| Đại lượng | Giá trị |
| --- | ---: |
| Raw source messages | 12 |
| Unique logical events | 9 |
| Exact replays | 3 |
| Unique events được chọn (PAID, USD) | 7 |
| Unique events bị lọc (PENDING/EUR) | 2 |
| Nhóm output | 3 |
| Tổng đã chọn (USD) | 275.00 |

| (Ngày, productId, currency) | Accepted count | Sum USD |
| --- | ---: | ---: |
| (2026-11-28, A, USD) | 2 | 140.00 |
| (2026-11-28, B, USD) | 3 | 105.00 |
| (2026-11-28, C, USD) | 2 | 30.00 |
| **Tổng** | **7** | **275.00** |

Các bất biến:

\[
N_{\mathrm{raw}}=N_{\mathrm{unique}}+N_{\mathrm{replay}}=9+3=12,
\]

\[
N_{\mathrm{unique}}=N_{\mathrm{accepted}}+N_{\mathrm{filtered}}=7+2=9,
\]

\[
140.00+105.00+30.00=275.00\ \mathrm{USD}.
\]

**Không cộng tiền EUR vào USD.** Không tính lại E01/E03/E05 vì chúng được giao lại; cũng không xem E04 ở trạng thái PENDING là lỗi dữ liệu.

### 8.3. Vì sao giữ mọi unique event trong accumulator?

Ví dụ ưu tiên **tính đúng và khả năng kiểm chứng**. State giữ một Map `EventKey -> Event`; combiner hợp nhất theo identity; finisher mới phân nhóm và sum. Nhờ đó, replay nằm ở **hai partial states khác nhau** vẫn chỉ tạo một contribution.

Đổi lại bộ nhớ xấp xỉ \(O(U)\), với U là số unique eventIds. Với dataset rất lớn, cần external dedup/inbox/keyed state hoặc một nguồn đã được bảo đảm dedup trước khi dùng Collector gọn hơn. **Không được cộng các partial sums rồi chỉ hợp Map unique ở cuối**: hai branches đã cộng E03 riêng thì không thể tự xóa double count nếu không có contribution tracking/retraction.

## 9. Java 17: Triển khai Collector bốn thành phần

Đoạn mã tự chứa dưới đây minh họa đầy đủ bốn hàm. Lưu thành `FourPartCollectorDemo.java`, sử dụng Java 17 và không cần thư viện bên ngoài. Code phân biệt raw count, số eventId duy nhất, replay, filtered và accepted; phép gộp cho kết quả giống nhau dù chia nhiều nhánh.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.stream.Collector;

public class FourPartCollectorDemo {
    enum Status { PAID, PENDING }

    record EventKey(String tenant, String eventId) {}

    record Event(
        EventKey key, LocalDate day, String product,
        Status status, String currency, BigDecimal amount
    ) {}

    record GroupKey(
        LocalDate day, String product, String currency
    ) implements Comparable<GroupKey> {
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            if (d != 0) return d;
            int p = product.compareTo(other.product);
            return p != 0
                ? p : currency.compareTo(other.currency);
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats right) {
            return new Stats(
                sum.add(right.sum),
                Math.addExact(count, right.count)
            );
        }
    }

    record Report(
        long raw, long unique, long replay,
        long accepted, long filtered,
        SortedMap<GroupKey, Stats> groups,
        BigDecimal total
    ) {
        Report {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }
    }

    static final class State {
        long raw;
        final Map<EventKey, Event> events = new HashMap<>();

        void insert(Event e) {
            Event previous = events.putIfAbsent(
                e.key(), e
            );
            if (previous != null && !previous.equals(e)) {
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + e.key()
                );
            }
        }

        // ACCUMULATOR
        void add(Event e) {
            Objects.requireNonNull(e);
            raw = Math.addExact(raw, 1L);
            insert(e);
        }

        // COMBINER: return merged left State.
        State combine(State right) {
            if (this == right) {
                throw new IllegalArgumentException(
                    "Shared State"
                );
            }
            raw = Math.addExact(raw, right.raw);
            right.events.values().forEach(this::insert);
            return this;
        }

        // FINISHER: aggregate after global dedup.
        Report finish() {
            SortedMap<GroupKey, Stats> groups =
                new TreeMap<>();
            long accepted = 0L;

            for (Event e : events.values()) {
                if (e.status() != Status.PAID
                        || !e.currency().equals("USD")) {
                    continue;
                }
                accepted = Math.addExact(accepted, 1L);
                groups.merge(
                    new GroupKey(
                        e.day(), e.product(), e.currency()
                    ),
                    new Stats(e.amount(), 1L),
                    Stats::plus
                );
            }

            BigDecimal total = groups.values().stream()
                .map(Stats::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );

            long unique = events.size();
            return new Report(
                raw, unique,
                Math.subtractExact(raw, unique),
                accepted,
                Math.subtractExact(unique, accepted),
                groups, total
            );
        }
    }

    static Collector<Event, State, Report> collector() {
        return Collector.of(
            State::new,       // SUPPLIER
            State::add,       // ACCUMULATOR
            State::combine,   // COMBINER
            State::finish     // FINISHER
        );
    }

    static Event e(
            String id, String product, Status status,
            String currency, String amount) {
        BigDecimal money = new BigDecimal(amount)
            .setScale(2, RoundingMode.UNNECESSARY);
        if (money.signum() <= 0) {
            throw new IllegalArgumentException(
                "Non-positive amount"
            );
        }

        return new Event(
            new EventKey(
                "SHOP", id.trim().toUpperCase(Locale.ROOT)
            ),
            LocalDate.parse("2026-11-28"),
            product.trim().toUpperCase(Locale.ROOT),
            status,
            currency.trim().toUpperCase(Locale.ROOT),
            money
        );
    }

    static List<Event> fixture() {
        return List.of(
            e("E01", "A", Status.PAID, "USD", "100.00"),
            e("E02", "A", Status.PAID, "USD", "40.00"),
            e("E03", "B", Status.PAID, "USD", "50.00"),
            e("E04", "B", Status.PENDING, "USD", "90.00"),
            e("E05", "B", Status.PAID, "USD", "30.00"),
            e("E06", "C", Status.PAID, "USD", "20.00"),
            e("E07", "A", Status.PAID, "EUR", "60.00"),
            e("E08", "C", Status.PAID, "USD", "10.00"),
            e("E09", "B", Status.PAID, "USD", "25.00"),
            e("E03", "B", Status.PAID, "USD", "50.00"),
            e("E01", "A", Status.PAID, "USD", "100.00"),
            e("E05", "B", Status.PAID, "USD", "30.00")
        );
    }

    static GroupKey key(String product) {
        return new GroupKey(
            LocalDate.parse("2026-11-28"),
            product, "USD"
        );
    }

    static void verify(Report r) {
        if (r.raw() != 12 || r.unique() != 9
                || r.replay() != 3 || r.accepted() != 7
                || r.filtered() != 2
                || r.groups().size() != 3
                || !new Stats(
                    new BigDecimal("140.00"), 2
                ).equals(r.groups().get(key("A")))
                || !new Stats(
                    new BigDecimal("105.00"), 3
                ).equals(r.groups().get(key("B")))
                || !new Stats(
                    new BigDecimal("30.00"), 2
                ).equals(r.groups().get(key("C")))
                || r.total().compareTo(
                    new BigDecimal("275.00")
                ) != 0) {
            throw new AssertionError(
                "Reconciliation failed"
            );
        }
    }

    static Report onShards(
            List<Event> input, int shards) {
        List<State> partials = new ArrayList<>();
        for (int i = 0; i < shards; i++) {
            partials.add(new State());
        }
        for (int i = 0; i < input.size(); i++) {
            partials.get(i % shards).add(input.get(i));
        }

        State merged = new State();
        for (State partial : partials) {
            merged.combine(partial);
        }
        return merged.finish();
    }

    public static void main(String[] args) {
        List<Event> source = fixture();

        Report sequential = source.stream()
            .collect(collector());
        Report parallel = source.parallelStream()
            .collect(collector());

        verify(sequential);
        verify(parallel);
        if (!sequential.equals(parallel)) {
            throw new AssertionError("Parallel differs");
        }

        List<Event> shuffled = new ArrayList<>(source);
        Collections.shuffle(shuffled, new Random(2026));

        for (int n : List.of(1, 2, 3, 4, 5)) {
            if (!sequential.equals(onShards(source, n))
                    || !sequential.equals(
                        onShards(shuffled, n)
                    )) {
                throw new AssertionError(
                    "Partition-dependent result"
                );
            }
        }

        // Same eventId, different amount: reject.
        List<Event> invalid = new ArrayList<>(source);
        invalid.add(
            e("E03", "B", Status.PAID, "USD", "51.00")
        );
        boolean accumulatorConflict = false;
        try {
            invalid.stream().collect(collector());
        } catch (IllegalStateException expected) {
            accumulatorConflict = true;
        }

        // Cross-shard conflict must be rejected too.
        State left = new State();
        State right = new State();
        left.add(
            e("E03", "B", Status.PAID, "USD", "50.00")
        );
        right.add(
            e("E03", "B", Status.PAID, "USD", "51.00")
        );
        boolean combinerConflict = false;
        try {
            left.combine(right);
        } catch (IllegalStateException expected) {
            combinerConflict = true;
        }

        boolean immutableReport = false;
        try {
            sequential.groups().clear();
        } catch (UnsupportedOperationException expected) {
            immutableReport = true;
        }
        if (!accumulatorConflict
                || !combinerConflict || !immutableReport) {
            throw new AssertionError("Guard failed");
        }

        System.out.println(
            "raw=" + sequential.raw()
            + " unique=" + sequential.unique()
            + " replays=" + sequential.replay()
        );
        System.out.println(
            "accepted=" + sequential.accepted()
            + " filtered=" + sequential.filtered()
        );
        sequential.groups().forEach((g, s) ->
            System.out.println(
                g.day() + "/" + g.product()
                + "/" + g.currency()
                + " sum=" + s.sum()
                + " count=" + s.count()
            )
        );
        System.out.println(
            "grandTotal=" + sequential.total()
        );
        System.out.println(
            "parallelEqualsSequential="
            + sequential.equals(parallel)
        );
        System.out.println("testedShards=1,2,3,4,5");
        System.out.println(
            "accumulatorConflictRejected="
            + accumulatorConflict
        );
        System.out.println(
            "combinerConflictRejected="
            + combinerConflict
        );
        System.out.println(
            "immutableReport=" + immutableReport
        );
    }
}
~~~

### 9.1. Đầu ra dự kiến

~~~text
raw=12 unique=9 replays=3
accepted=7 filtered=2
2026-11-28/A/USD sum=140.00 count=2
2026-11-28/B/USD sum=105.00 count=3
2026-11-28/C/USD sum=30.00 count=2
grandTotal=275.00
parallelEqualsSequential=true
testedShards=1,2,3,4,5
accumulatorConflictRejected=true
combinerConflictRejected=true
immutableReport=true
~~~

### 9.2. Vì sao không cộng replays ở các nhánh riêng?

Nếu một eventId xuất hiện ở cả A và B, mỗi state cục bộ có thể cho rằng nó là unique trong nhánh của mình. Chỉ sau `combiner` mới biết đó là một replay xuyên nhánh.

Vì vậy:

\[
\mathrm{replays}=\mathrm{raw}-|\mathrm{globalUniqueEvents}|.
\]

Không cộng các `replayCount` cục bộ rồi coi đã bao gồm mọi cross-shard replay. Trong demo, finisher nhóm và cộng tiền **sau khi đã hợp tất cả unique keys**. Nếu cộng partial sums trước, hai nhánh có E03 sẽ cùng cộng 50.00 và tạo tổng sai, trừ khi có contribution tracking/retraction đủ mạnh.

### 9.3. Vì sao kết quả không phụ thuộc order?

`HashMap.values()` không bảo đảm thứ tự duyệt, nhưng dữ liệu đã được chuẩn hóa scale 2, phép cộng BigDecimal không làm tròn giữa chừng và `TreeMap` làm key ordering ổn định. Nếu muốn xuất chi tiết events theo thứ tự thời gian, cần thiết kế ordered list/comparator riêng, không dùng iteration order của HashMap.

### 9.4. Giới hạn ví dụ

Collector này chạy trên **collection hữu hạn trong JVM**. Nó chưa cung cấp broker ACK, state checkpoint, time-windowing, giao dịch với external sink, fencing, DLQ hoặc bền vững sau crash. Chi phí bộ nhớ của Map eventId tăng theo số unique events; production cần state store/inbox/external dedup hoặc giới hạn scope.

## 10. Các lỗi thiết kế thường gặp với bốn thành phần

Một Collector sai có thể vẫn cho kết quả đúng trên ba phần tử tuần tự. Sai sót thường chỉ lộ khi workload tăng, nhánh phân chia khác hoặc dữ liệu đến trùng.

| Thành phần | Anti-pattern | Hậu quả |
| --- | --- | --- |
| Supplier | Trả một singleton mutable State | Các nhánh chia chung state, race, double merge |
| Supplier | Khởi tạo count=1 hoặc total=100 | Identity không rỗng; mỗi nhánh cộng một khoản giả |
| Accumulator | Thực hiện payment API/DB write | Side effect không được bảo vệ khi rerun/replay |
| Accumulator | Dùng productId để dedup payment | Mất events độc lập trên cùng sản phẩm |
| Accumulator | Nuốt mọi Exception rồi bỏ record | Mất dữ liệu không có quyết định/quarantine |
| Combiner | Luôn trả left mà không hợp right | Mất records của các nhánh khác |
| Combiner | Hợp sum nhưng quên count | Tổng tiền có thể đúng, số lượng sai |
| Combiner | Cộng partial sums khi replays nằm hai nhánh | Nhân contributions |
| Combiner | Chọn record đến sau theo worker completion | Kết quả không xác định |
| Finisher | Trả shared mutable Map chưa copy | Consumer có thể sửa report |
| Finisher | Ghi dữ liệu ra sink và đánh dấu ACK | Không có transaction/protocol khôi phục |
| Characteristics | Gắn CONCURRENT cho HashMap | Data race/corrupt state |
| Characteristics | Gắn IDENTITY_FINISH dù R khác A | Bỏ qua phép chuyển/đóng băng state |
| Characteristics | Gắn UNORDERED dù report cần source order | Kết quả không đáp ứng yêu cầu |

### 10.1. Combiner phải giữ đầy đủ metadata

Nếu state chứa `sum`, `count`, `min`, `max` và `conflicts`, combiner phải hợp **mọi thành phần có ý nghĩa**. Chỉ lấy một bản report đã có `sum` rồi bỏ `count` hoặc provenance không còn tương đương với việc đưa tất cả source events vào accumulator.

Đây là lý do nên thiết kế một `State.mergeFrom()` duy nhất và dùng nó cho cả thử nghiệm partials; không sao chép hai bộ logic merge khác nhau một cách âm thầm.

### 10.2. Không dùng số lần gọi combiner làm chỉ số partitions

Số lần gọi combiner phụ thuộc cách framework triển khai reduction, số phần tử, parallelism và splitting. Một lần chạy có thể dùng ít hơn hoặc nhiều hơn số threads. Nếu cần metrics partitions của Kafka, shard count hoặc dataset coverage, lấy từ **metadata nguồn**, không từ counter được tăng trong `combiner`.

### 10.3. Finisher không được “sửa sai bằng cách bỏ bản ghi”

Nếu có hai EventKey cùng identity nhưng amount khác, finisher không nên âm thầm lấy một event. Đó là **xung đột identity cần xử lý có chính sách**; ví dụ chủ động ném `IllegalStateException` để không công bố báo cáo thiếu nhất quán.

Trong production, có thể thay exception bằng side output conflict, nhưng khi ấy state/finisher phải giữ source identity và lý do; chỉ report phần valid theo hợp đồng cho phép partial mới được xem là thành công.

## 11. Collector.Characteristics: Lời hứa với Stream framework

Ngoài bốn hàm chính, Collector còn có các `Characteristics`. Đây không phải những tùy chọn “bật để nhanh hơn” độc lập: mỗi flag là **một cam kết ngữ nghĩa**.

| Characteristic | Ý nghĩa | Khi nào dùng được? |
| --- | --- | --- |
| `IDENTITY_FINISH` | Finisher là phép identity về kiểu và giá trị theo hợp đồng | Kết quả chính là container A, không cần chuyển sang R khác |
| `UNORDERED` | Collector không cần bảo toàn encounter order để có kết quả tương đương | Report theo Map/group mà order không có ý nghĩa nghiệp vụ |
| `CONCURRENT` | Accumulator hỗ trợ nhiều threads gọi đồng thời trên cùng result container | State, nested values và nghiệp vụ được đồng bộ đúng |

### 11.1. Vì sao ví dụ không khai báo flag nào?

~~~java
return Collector.of(
    State::new,
    State::add,
    State::combine,
    State::finish
);
~~~

Đây là lựa chọn **bảo thủ** để nhấn mạnh bốn thành phần. State dùng `HashMap` mutable, không hỗ trợ concurrent mutation trên cùng state, nên không thể khai báo `CONCURRENT`.

A là `State` còn R là `Report` bất biến, nên không được khai báo `IDENTITY_FINISH`. Kết quả nghiệp vụ thực tế không cần encounter order vì có strict eventId dedup và TreeMap/group BigDecimal; có thể cân nhắc `UNORDERED` **sau khi chứng minh mọi output cần thiết đều order-independent**, nhưng không cần bật ở ví dụ.

### 11.2. CONCURRENT không chỉ là dùng ConcurrentHashMap

~~~java
class BadState {
    final ConcurrentHashMap<String, Long> counts =
        new ConcurrentHashMap<>();
    long rawCount; // Vẫn có data race nếu ++ đồng thời
}
~~~

Thay HashMap bằng ConcurrentHashMap chưa làm mọi field trong state thread-safe. Nếu `rawCount++`, một `ArrayList` bên trong hoặc multi-field invariant còn không được bảo vệ, CONCURRENT vẫn sai.

Để khai báo CONCURRENT, cần cân nhắc:

- Mọi shared mutable fields được cập nhật an toàn.
- Các phép cập nhật nhiều field cần atomicity/invariant phù hợp.
- Logic dedup insert-if-absent không để hai threads cùng tạo hai effects.
- Finisher chỉ đọc container **sau** khi accumulation hoàn tất theo contract.
- `UNORDERED` và thứ tự nguồn có phù hợp với concurrent accumulation không.
- Nếu một số phần tử đòi ordering theo entity, việc đồng thời accumulator cùng container có thể vi phạm semantics.

Collector không CONCURRENT vẫn có thể **được xử lý song song**: framework tạo các containers độc lập rồi dùng combiner. Đây là khác biệt rất quan trọng.

### 11.3. IDENTITY_FINISH và overload ba hàm

Một ví dụ accumulator là kết quả cuối:

~~~java
Collector<String, Set<String>, Set<String>> uniqueNames =
    Collector.of(
        HashSet::new,
        Set::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Overload này có **identity finish**: container `Set` tích lũy chính là kết quả. Tuy nhiên Set được trả có thể mutable, tùy supplier. Nếu API cần immutable Set hoặc sorted report, nên dùng finisher tường minh và **không** tuyên bố IDENTITY_FINISH.

### 11.4. UNORDERED không tự khử trùng lặp

`UNORDERED` chỉ có nghĩa thứ tự gặp phần tử không quan trọng với **kết quả của Collector**. Nó không nói eventId là unique, không tự sắp xếp theo eventTime và không làm `BigDecimal.add` idempotent.

Ví dụ muốn “năm giao dịch đầu tiên theo offset” thì source order là một phần của hợp đồng; collector lưu một danh sách theo thứ tự **không thể** vô tư khai báo UNORDERED.

## 12. Dùng Collector sẵn có và tổ hợp Collector khi phù hợp

Không phải trường hợp nào cũng cần `Collector.of`. Nhiều pipeline có thể tách các bước **normalize → validate → dedup → filter → aggregate** rồi sử dụng collectors chuẩn.

### 12.1. groupingBy + downstream reducing

Sau khi input **đã được bảo đảm unique theo eventId**:

~~~java
Map<String, BigDecimal> byProduct =
    deduplicatedPayments.stream()
        .filter(p -> p.status() == Status.PAID)
        .filter(p -> p.currency().equals("USD"))
        .collect(Collectors.groupingBy(
            Payment::product,
            Collectors.mapping(
                Payment::amount,
                Collectors.reducing(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                )
            )
        ));
~~~

Đây là mẫu độc lập, dùng `Payment` theo một model đã được chuẩn hóa trong pipeline riêng; không phải class được khai báo trong `FourPartCollectorDemo`. Nó chỉ đúng sau dedup hoặc khi nguồn bảo đảm một logical event một lần.

### 12.2. CollectingAndThen cho đầu ra bất biến

~~~java
Collector<String, ?, Set<String>> immutableSet =
    Collectors.collectingAndThen(
        Collectors.toSet(),
        Set::copyOf
    );
~~~

`collectingAndThen` cho phép thêm finisher sau collector có sẵn. Khi chỉ cần chuyển mutable result sang immutable result, đây thường đơn giản hơn tự cài cả bốn hàm.

### 12.3. Filtering, mapping, flatMapping và teeing

Những downstream collectors có thể kết hợp:

- `mapping`: Trích trường trước khi collector con tích lũy.
- `filtering`: Lọc các phần tử trong một nhóm trước downstream collector; ngữ nghĩa khác hoàn toàn lọc stream trước grouping trong một số trường hợp nhóm rỗng.
- `flatMapping`: Mỗi phần tử được mở rộng thành nhiều phần tử con rồi gom.
- `teeing`: Thu thập vào hai collectors, sau đó kết hợp hai kết quả.
- `summarizingLong`, `counting`, `reducing`: Các phép thống kê chuẩn.

Tuy nhiên, `teeing` hai summaries không giải quyết cross-shard replay nếu cả hai summaries đã đếm cùng logical event hai lần trước dedup.

### 12.4. Khi nào Collector tự thiết kế đáng giá?

Nếu đầu ra bắt buộc gắn **nhiều invariants cùng một identity state** (raw/unique/replay/conflict, grouped totals, report immutable), một Collector of với `State` và các tests rõ có thể làm logic dễ kiểm soát hơn chuỗi collectors được ghép nhiều tầng khó đọc.

Ngược lại, đừng viết custom collector chỉ để thay `Collectors.counting()` khi không có nhu cầu cụ thể.

## 13. Tính kết hợp, BigDecimal và tránh average-of-averages

Combiner phải phản ánh một phép gộp ổn định trên state.

### 13.1. Sum và count

Với hai trạng thái:

\[
S_1=(\mathrm{sum}_1,\mathrm{count}_1),\quad
S_2=(\mathrm{sum}_2,\mathrm{count}_2),
\]

hợp nhất:

\[
S_1\oplus S_2=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

Phép này có identity (0,0), có tính kết hợp trên miền không tràn số và không làm tròn trung gian. Với `BigDecimal` và tiền đã pin currency/scale, kết quả đáng tin cậy hơn cộng double.

### 13.2. Trung bình không gộp bằng cách lấy trung bình của averages

Nhánh A có giá trị 10,20 nên average=15, count=2. Nhánh B có giá trị 90 nên average=90, count=1.

Lấy average của 15 và 90 ra 52.5, nhưng average đúng của ba giá trị là:

\[
(10+20+90)/3=40.
\]

Collector đúng giữ `(sum,count)` ở A và chỉ chia một lần trong finisher theo rounding policy. Không làm tròn riêng average ở từng shard rồi lấy trung bình đơn giản.

### 13.3. Phép cộng không idempotent

Với payment E03=50:

\[
50+50=100\neq50.
\]

Đó là lý do phép cộng tiền vẫn **sai** nếu event bị replay. Dedup theo EventKey là trách nhiệm khác `sum`; tính kết hợp/commutativity của sum không tự tạo idempotency.

### 13.4. Số nguyên, overflow và giá trị rỗng

`count += other.count` có thể overflow số nguyên dài khi dataset cực lớn. `Math.addExact` giúp fail rõ thay vì wrap thành giá trị âm/sai. Tương tự, phải thống nhất behavior cho null, invalid amount, negative contribution, returns/refunds và currency khác nhau.

Một Refund có amount âm **có thể hợp lệ trong bài toán khác**, nhưng ví dụ của bài chọn chỉ nhận giá trị dương để giữ fixture đơn giản. Không dùng quy tắc này như mặc định cho mọi hệ thanh toán.

### 13.5. Tính quyết định khi chạy parallel

Một parallel collector có thể duyệt phần tử ở nhiều thứ tự. Nếu accumulator lưu một mutable danh sách rồi finisher sử dụng “bản đến trước”, kết quả có thể đổi theo merge tree. Với dữ liệu cần chọn latest state, phải dựa vào authoritative version và tie-break rõ, không dựa vào thời điểm callback.

## 14. Concurrency của Collector không bằng exactly-once của pipeline

Một Collector không CONCURRENT có thể được dùng với `parallelStream()` vì các containers được phân chia. Nhưng toàn bộ xử lý vẫn trong một JVM và trên **một dữ liệu nguồn đã có trong bộ nhớ**.

~~~text
Stream parallel:
  List snapshot -> partial states -> combiner -> Report

Distributed processing:
  Source + offsets -> partitions + ownership
  -> keyed state + checkpoints -> external sinks
  -> publication/ack with recovery protocol
~~~

Để có output đúng khi restart, cần thêm:

- Stable source position cho mỗi message.
- Stable logical eventId hoặc operation key.
- Durable/incremental dedup state, không chỉ Map RAM.
- Checkpoint phù hợp với input progress và output writes.
- Idempotent sink/upsert/outbox hoặc transaction đúng phạm vi.
- Retry/quarantine cho errors có reason và recovery.
- Epoch/lease/fencing khi worker cũ mất quyền.
- Output snapshot/revision, validation và atomic publication nếu báo cáo được dùng chính thức.

**Collector tính đúng trên một snapshot không chứng minh end-to-end exactly-once.** Sau crash và source redelivery, một consumer thiếu inbox/sink idempotency vẫn có thể tạo hai business effects, dù từng lần chạy Collector cho đúng report nội bộ.

## 15. Batch: Tách read, collect, validate và publish

Một batch pipeline có thể đọc các chunks của file CSV, chuẩn hóa rồi thu thập:

~~~mermaid
flowchart TD
    I["Immutable file snapshot + checksum"] --> P["Parse + validate rows"]
    P --> D["Canonical events + identity"]
    D --> A["Chunk-local Collector states"]
    A --> C["Combiner across chunks"]
    C --> F["Finisher -> immutable Report"]
    F --> V["Check raw/unique/filtered/group totals"]
    V --> G{"Quality gate pass?"}
    G -- "Yes" --> O["Publish versioned output"]
    G -- "No" --> Q["Keep staging / quarantine / fail"]
~~~

Các điều kiện phải xác định:

1. **Chốt snapshot:** File đã được ghi xong, tên/checksum và row count ổn định.
2. **Parse trước accumulate:** Dữ liệu sai schema không biến mất âm thầm giữa Stream.
3. **Giao thức replay:** Khi cùng file chunk được chạy lại, logical output không bị append trùng.
4. **Dedup scope:** EventId có thể trùng ở hai chunks nên combiner phải thực sự xử lý cross-chunk duplicate.
5. **Computation memory:** Collector giữ Map mọi unique ids có thể vượt RAM khi file lớn.
6. **Validation:** Không chỉ so grandTotal mà đối soát count/replay/group key.
7. **Publication:** Không công bố một partial report như bản FULL khi một required chunk chưa xử lý an toàn.

### 15.1. Nếu chunk C1 lỗi nhưng C2 đã xong

~~~text
C0: committed, state valid
C1: failed before durable decision
C2: committed, state valid
C3: pending
~~~

Không lấy `maxProcessedChunk=C2` làm ranh giới an toàn rồi bỏ C1. Có thể reuse partials đã lưu bền vững nếu cùng snapshot, algorithmVersion và checksum, nhưng phải đợi đủ required chunks trước global merge/publish theo hợp đồng.

### 15.2. Streaming một file lớn không đồng nghĩa parallelStream là đủ

`parallelStream()` có thể tăng tốc tính toán trong RAM, nhưng không cung cấp external sort, spill, backpressure hay checkpoint. Với hàng triệu EventKey, Map trong Collector có memory \(O(U)\). Khi vượt budget, cần chunking hợp lý, external keyed state, database hoặc engine phân tán.

### 15.3. Tách lỗi dữ liệu với lỗi engine

Nếu cùng EventKey có hai payload khác nhau, ví dụ strict demo ném conflict; một batch production có thể ghi side output để điều tra. Nếu database/queue không sẵn sàng, đó là transient dependency failure, không nên đưa toàn bộ records hợp lệ vào data-invalid quarantine. Lỗi nào cho phép báo cáo partial phải được nêu rõ trong contract.

## 16. Streaming: State theo khóa, window và cập nhật kết quả

Java Stream API thường thu thập một stream **hữu hạn**. Một luồng sự kiện không giới hạn không nên dùng `collect` giữ mọi EventKey vô thời hạn rồi mong phương thức trả kết quả.

Một engine streaming cần state theo:

- **Business key:** tenant, productId, eventId hoặc orderId.
- **Window key:** event-time window, timezone, key và allowed lateness.
- **Version/revision:** Khi có correction, retraction hoặc source update.
- **Source progress:** Offsets từng partition để checkpoint/restore.
- **Replay/dedup horizon:** Thời gian phải nhớ event identity để không nhân kết quả.

### 16.1. Micro-batch dùng Collector thế nào?

Có thể thu thập mỗi micro-batch hữu hạn vào Report rồi cập nhật materialized view **theo revision**. Nhưng nếu E03 xuất hiện ở batch 1 và replay ở batch 2, mỗi batch Collector **không tự biết** E03 đã được áp trước đó. Cần dedup state bền vững xuyên batch hoặc idempotent sink.

~~~text
Micro-batch 1: E01, E02, E03 -> partial Report
Micro-batch 2: E03 replay, E05 -> partial Report

Cộng hai Report totals trực tiếp -> E03 bị tính hai lần.
~~~

Không dùng tổng của những Reports đã final như contributions độc lập khi tập sự kiện có thể chồng lấn.

### 16.2. Event time đến sai thứ tự

Một payment có eventTime=09:03 có thể tới sau event 09:07. Nếu window [09:00,09:05) đã phát provisional 60.00, engine có thể cần cập nhật thành 110.00 hoặc phát correction theo allowed lateness.

Collector của một List không tự tạo watermark. Nếu muốn kết quả cửa sổ chính xác theo hợp đồng, cần xử lý late events, timer/state cleanup và output revisions. Không tự lấy max eventTime của batch hiện tại làm bằng chứng đã nhận đủ mọi event cũ.

### 16.3. State TTL và bẫy phát lại

Nếu state dedup được xóa quá sớm sau window final, một replay của E03 có thể được tính là payment mới. TTL của window state, dedup identity, quarantine record và output revision không nhất thiết giống nhau; cần chọn theo replay horizon và correction SLA.

### 16.4. Backpressure và độ trễ công bố

Một collector giữ quá nhiều EventKey có thể tăng heap/GC, làm chậm downstream và upstream queue. Cần bounded ingestion, partitioning, state eviction có chính sách, pressure metrics và fallback sang persisted state. Backpressure bảo vệ tài nguyên, **không thay quy tắc dedup hoặc combiner**.

## 17. Phân tán: Collector không thay thế giao thức checkpoint và publication

Khi một pipeline DATA_PROCESSING chạy trên nhiều node, mỗi worker có thể tích lũy state cục bộ tương tự accumulator. Một coordinator hoặc downstream stage dùng luật như combiner để hợp partials. Nhưng một Java Collector **không biết network, lease, transaction, source offset hoặc durable checkpoint**.

~~~mermaid
flowchart TD
    I["Snapshot / source partitions"] --> W1["Worker A: partial state"]
    I --> W2["Worker B: partial state"]
    I --> W3["Worker C: partial state"]
    W1 --> S1["Durable partial + logical taskKey"]
    W2 --> S2["Durable partial + logical taskKey"]
    W3 --> S3["Durable partial + logical taskKey"]
    S1 --> G["Validate & combine partials"]
    S2 --> G
    S3 --> G
    G --> F["Finisher -> immutable Report"]
    F --> P["Publish after completeness barrier"]
~~~

### 17.1. Chống nhân một partial khi task được retry

Một logical task T có thể chạy attempt A1, mất ACK, rồi chạy A2. Nếu cả hai phát sum=100 và coordinator cộng thành 200 thì kết quả sai, dù combiner chỉ thực hiện phép cộng hợp lệ trên **hai object nhận được**.

Dùng identity ổn định:

~~~text
datasetScope      = daily-revenue/2026-11-28/USD
inputSnapshotId   = S42
algorithmVersion  = revenue-v3
logicalTaskKey    = partition-0-range-100-199
attempts          = A1, A2
acceptedPartial   = exactly one valid result per logical taskKey
~~~

Sau khi chọn đúng một partial cho mỗi task, vẫn cần chứng minh các logical tasks **không có eventId chồng lấn** hoặc dùng global dedup tương đương code `State.mergeFrom`.

### 17.2. Shuffling theo identity và hot keys

Nếu mọi bản mang cùng EventKey được shuffle về một keyed owner, có thể dedup tại owner trước khi aggregate theo productId. Nhưng khi đổi hashing/partition count hoặc nguồn đến từ nhiều hệ, cần migration/restore chính xác để không đưa cùng eventId vào hai state độc lập.

Một hot key có thể gây backlog, bộ nhớ và checkpoint lớn; giải pháp là chia theo nghiệp vụ, partial aggregation với merge law phù hợp, bounded queues và backpressure. Không được bỏ kiểm tra duplicate để đạt throughput.

### 17.3. Rebalance, epoch và fencing

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A epoch7
    participant B as Worker B epoch8
    participant S as State/output store
    A->>C: Lease expired
    C->>B: Assign logical task epoch8
    B->>S: Put partial with taskKey/revision
    S-->>B: Durable confirmation
    A->>S: Late write epoch7
    S-->>A: Reject stale epoch or idempotent duplicate
    B->>C: Task completed
~~~

Collector có thể trả Report đúng trên A lẫn B; chỉ **fencing ở nơi nhận** mới ngăn worker cũ ghi đè revision mới. `synchronized` trong một JVM không thay atomic conditional write/transaction trên distributed sink.

### 17.4. Source progress là một trạng thái riêng

~~~text
Partition P0:
  offset 100 -> COMMITTED, durable
  offset 101 -> COMMITTED, durable
  offset 102 -> RETRY_DEFERRED, no durable handoff
  offset 103 -> COMMITTED, durable

safeNextOffset(P0) = 102
~~~

Đã gọi accumulator cho offset 103 không đủ để ACK qua offset 102. Nếu offset 102 được chuyển sang durable retry queue có trách nhiệm và giao thức phù hợp, source có thể tiến; nhưng nghiệp vụ tại 102 vẫn đang pending, không phải SUCCESS.

### 17.5. Công bố một report nhiều shards

Một report chỉ được publish khi required shards có output hợp lệ, input/reference/algorithm versions đồng nhất, counts/sums được đối soát và manifest đầy đủ. Có thể lưu candidate revision trong staging, rồi dùng transaction/CAS để chuyển active pointer sau khi quality gate PASS.

Không publish partial report mang nhãn FULL khi còn shard lỗi. Khi rerun, đừng append lại grandTotal=275.00 như một nguồn doanh thu mới; nó là **kết quả tính lại của cùng scope**, không phải một payment event.

## 18. Đối soát, monitoring và kiểm thử từng thành phần

Một custom Collector có thể chạy đúng trên `stream()` tuần tự nhưng sai trên `parallelStream()` vì combiner không hề được gọi ở một số đường thực thi tuần tự. Cần kiểm tra **bốn hàm và tính kết hợp** riêng biệt.

### 18.1. Bất biến của fixture

\[
N_{\mathrm{raw}}=12,\quad N_{\mathrm{unique}}=9,\quad
N_{\mathrm{replay}}=3,\quad 12=9+3.
\]

\[
N_{\mathrm{accepted}}=7,\quad
N_{\mathrm{filtered}}=2,\quad 9=7+2.
\]

\[
\mathrm{count}_A+\mathrm{count}_B+\mathrm{count}_C
=2+3+2=7.
\]

\[
T_A+T_B+T_C=140.00+105.00+30.00=275.00\ \mathrm{USD}.
\]

Không chỉ kiểm tra grandTotal: một nhóm B tăng sai 10 và nhóm A giảm sai 10 sẽ vẫn giữ tổng toàn cục như cũ.

### 18.2. Các metric có ý nghĩa

| Metric | Ý nghĩa | Tránh nhầm |
| --- | --- | --- |
| raw_source_messages_total | Source records đã nhận | Không bằng unique events |
| unique_event_keys_total | EventKey phân biệt trong scope | Có canonicalization |
| exact_replays_total | Duplicates cùng payload | Đếm trên toàn scope, không chỉ cục bộ |
| same_event_conflicts_total | Cùng EventKey, payload khác | Không dùng last-write-wins |
| accepted_events_total | PAID/USD unique | Không gồm replays |
| filtered_events_total{reason} | PENDING/EUR theo policy | Reason label có cardinality hữu hạn |
| report_group_count | Số group keys | Không tự nói bao nhiêu input events |
| report_group_sum/count | Metric từng product/ngày/currency | Pin scale/units |
| collector_state_bytes | Kích thước Map/tài nguyên | Phát hiện memory pressure |
| collector_combiner_calls | Chẩn đoán hiệu năng | Không bằng source partition count |
| collector_supplier_calls | Chẩn đoán splitting | Không phải task attempts |
| merge_conflicts_total | Gộp state gặp mismatch | Cần audit/provenance |
| checkpoint_failures_total | State/progress không commit | Không ACK quá sớm |
| output_revision_committed_total | Publication đã hoàn tất | Không nhân business amount |

Không đưa eventId/raw payload vào metric labels không giới hạn. Conflict detail nên có source identity, payload hash, ruleVersion và phân quyền audit phù hợp.

### 18.3. Ma trận kiểm thử kỹ thuật

| Trường hợp | Đầu vào hoặc cách chạy | Kết quả mong đợi |
| --- | --- | --- |
| Empty stream | Không có events | Zero report, zero groups |
| Một event | E01 | Một unique, một accepted |
| Hai payment cùng product | E01, E02 | Cộng cả hai theo A |
| Replay trong cùng nhánh | E03 hai lần | Một unique, một replay |
| Replay ở hai nhánh | E03 ở A và B | Một contribution sau combine |
| Conflict trong accumulator | E03 amount 50/51 | Reject |
| Conflict trong combiner | Hai partials cùng E03 khác amount | Reject |
| Cùng id khác status | E03 PAID/PENDING | Conflict |
| Cùng id khác currency | E03 USD/EUR | Conflict |
| Cùng id khác product | E03 B/C | Conflict |
| Canonical amount 50.0/50.00 | Scale 2 trước collect | Payload giống sau normalize |
| Amount 50.005 | Scale 2 UNNECESSARY | Invalid, không round ngầm |
| PENDING unique | E04 | Filtered, không gọi poison |
| EUR unique | E07 | Filtered, không SUM chung USD |
| Supplier shared singleton | Hai nhánh cùng A | Test phát hiện vi phạm độc lập |
| Combiner bỏ right | Hai state có events khác | Conservation fail |
| Combiner quên rawCount | Two partials | Replay count sai |
| Finisher trước global dedup | E03 xuất hiện hai branches | Double count bị phát hiện |
| Finisher trả Map mutable | Mutate sau collect | Bị chặn bởi immutable report |
| Sai IDENTITY_FINISH | A là State, R là Report | Không khai báo flag |
| Sai CONCURRENT | HashMap/raw counter shared | Không được khai báo |
| Parallel ordered stream | Cùng fixture | Bằng sequential Report |
| Đổi số shards | 1, 2, 3, 4, 5 | Bằng baseline |
| Shuffle input | Seed cố định | Cùng mapping/count |
| Shard rỗng | Supplier rồi merge | Không thêm record giả |
| Merge identity left/right | Gộp State rỗng | Equivalent state |
| TreeMap output | A/B/C | Key order ổn định |
| Rerun cùng snapshot | 12 messages | Không thêm logical event mới |
| Retry cùng taskKey | Two attempts | One accepted partial |
| Sink ACK mất | Effect đã commit | Retry idempotent |
| Deferred offset giữa dải | Offset102 pending | Frontier dừng 102 |
| Worker cũ sau rebalance | Stale epoch | Sink từ chối |
| Late event trong window | EventTime cũ | Correction/late policy |
| Missing required shard | Partial report | Không publish FULL |

### 18.4. Property-based test cho combiner

Tạo ba partial states A, B, C từ một input đã pin snapshot:

\[
(A\oplus B)\oplus C \equiv A\oplus(B\oplus C).
\]

Với state rỗng E:

\[
A\oplus E\equiv A.
\]

Đổi vị trí các partitions, thử tất cả event replays và input ordering; so `Report` bằng group key, amount, count và metadata. Trên các input có cùng EventKey nhưng payload khác, mọi merge tree phải **báo conflict** chứ không chọn một bản theo lịch chạy.

Nếu dùng randomized tests, lưu seed, input snapshotId và algorithmVersion để tái hiện thất bại.

### 18.5. Fault injection

Gây lỗi lần lượt:

1. Sau supplier trước accumulator đầu tiên.
2. Giữa quá trình tích lũy records.
3. Sau khi các partials đã hoàn tất trước combine.
4. Khi combiner bắt gặp duplicate conflict.
5. Sau combine trước finisher.
6. Sau finisher trước sink write.
7. Sau sink COMMIT trước source ACK.
8. Khi consumer rebalance hoặc worker mất lease.
9. Khi một shard chưa bền vững nhưng các shards sau đã xong.
10. Sau publication pointer COMMIT trước notification/cache refresh.

**PASS** nghĩa là dữ liệu cuối vẫn đúng theo cùng scope, không có business effect bị nhân và tiến độ nguồn an toàn. Chạy lại Collector cho đúng là cần thiết nhưng **chưa đủ** bảo đảm phục hồi end-to-end.

## 19. Bài thực hành từ Collector đơn giản đến pipeline nhiều nhánh

### Bài 1 — Đếm records với bốn hàm

Tự xây `Collector<T,CountState,Long>`, trong đó State giữ count, supplier tạo 0, accumulator tăng một, combiner cộng counts và finisher trả Long.

**Đạt khi:** Empty stream trả 0; với 1.000 records, sequential và parallel đều trả 1.000; không dùng singleton state.

### Bài 2 — Tổng tiền chính xác

Tạo Collector tính sum BigDecimal trên các records đã kiểm tra cùng currency và scale, kết hợp partial sums rồi trả immutable summary.

**Đạt khi:** [10.00,20.00,30.00] cho 60.00; không cộng EUR với USD và không dùng floating-point.

### Bài 3 — Cố ý làm sai combiner

Viết combiner trả left mà không gộp right. Chạy tuần tự, song song và gọi trực tiếp combiner trên hai states có dữ liệu khác nhau.

**Đạt khi:** Nhìn ra bài test tuần tự có thể không phát hiện lỗi, còn test partials sẽ phát hiện mất contributions.

### Bài 4 — Chạy chương trình Java 17

Chạy `FourPartCollectorDemo` trên fixture 12 messages.

**Đạt khi:** Raw=12, unique=9, replay=3, accepted=7, filtered=2, total=275.00 USD, và A/B/C có đúng sum/count.

### Bài 5 — Tách replay sang hai partials

Dùng `onShards(source,2)` và đảo input để E03/E03 replay nằm trên hai nhánh khác nhau.

**Đạt khi:** Chỉ tính 50.00 của E03 một lần, replay count toàn cục đúng và Report không đổi.

### Bài 6 — Thử cùng EventKey khác payload

Thêm E03 amount=51.00; tiếp tục thử E03 với status=PENDING hoặc product=C. Kiểm tra conflict cả trong accumulator và khi combiner nhận hai states.

**Đạt khi:** Không có first/last-wins, không bỏ xung đột để report trả một tổng tưởng như hợp lệ.

### Bài 7 — Chứng minh identity và associativity

Tạo ba states A, B, C, hợp theo hai cây khác nhau và thử gộp với State rỗng.

**Đạt khi:** Report tương đương với tuần tự theo event IDs, groups, counts và amounts; kết quả không phụ thuộc merge tree.

### Bài 8 — Chống mutable output

Thử gọi `report.groups().clear()`, rồi thử tạo một report giữ tham chiếu đến Map mutable và sửa Map sau khi collect.

**Đạt khi:** Phân biệt immutable snapshot với việc chỉ trả một object tham chiếu; hiểu shallow copy và nested mutable objects.

### Bài 9 — Nhận diện Characteristics không an toàn

Xem xét Collector dùng HashMap, raw counter thường và mutable List. Đánh giá xem có thể khai báo `CONCURRENT` không; xét thêm một finisher chuyển State sang Report.

**Đạt khi:** Không khai báo CONCURRENT/IDENTITY_FINISH sai; hiểu `parallelStream()` không nhất thiết đòi CONCURRENT.

### Bài 10 — So sánh custom Collector và Collectors chuẩn

Giả định nguồn đã dedup bền vững theo eventId. Thay Collector tự thiết kế bằng `groupingBy`, `mapping`, `reducing` và `collectingAndThen`.

**Đạt khi:** Sum/count giống fixture, code dễ đọc, nhưng không nhầm việc groupingBy tự dedup events.

### Bài 11 — Average dùng sum/count

Chia [10,20,90] thành hai nhánh [10,20] và [90]; tạo Collector giữ `(sum,count)`, finisher tính mean có rounding rõ.

**Đạt khi:** Mean là 40, không phải 52.5 do average-of-averages.

### Bài 12 — Replay xuyên micro-batch

Micro-batch 1 chứa E01,E03; micro-batch 2 chứa E03 replay,E05. Dùng Collector cho từng batch rồi thiết kế state bên ngoài để tránh double count.

**Đạt khi:** Giải thích vì sao hai Reports riêng không được cộng mù, và state cần giữ EventKey qua các batches.

### Bài 13 — Trạng thái lỗi và khôi phục

Giả lập sink đã ghi E01 thành công nhưng ACK mất, khiến source gửi lại E01. Thiết kế inbox/idempotent sink hoặc outbox để tránh nhân hiệu lực nghiệp vụ.

**Đạt khi:** Phân biệt kết quả tính toán trong Collector với nguồn đã ACK, giữ source frontier an toàn.

### Bài 14 — Phân tán và logical task key

Ba workers tính partials theo shard; một task gửi hai output vì retry. Thiết kế coordinator chọn một partial hợp lệ cho mỗi logical taskKey, rồi validate/merge/publish.

**Đạt khi:** Không tính hai attempts như hai contributions; kiểm tra snapshot/version/manifest và completeness barrier.

### Bài 15 — Nâng cấp cho dữ liệu lớn

Sinh 100.000 messages có seed cố định, chèn duplicate/cross-shard conflicts và đo memory, GC, throughput. Đề xuất external dedup state/partition strategy khi `Map<EventKey,Event>` quá lớn.

**Đạt khi:** Có giới hạn tài nguyên, backpressure và khả năng tái hiện; không hy sinh business correctness để giảm RAM.

## 20. Checklist thiết kế Collector với supplier, accumulator, combiner và finisher

- [ ] Xác định rõ T (input), A (state) và R (result).
- [ ] Xác định input grain, business identity, output grain và phạm vi dữ liệu.
- [ ] Cân nhắc `Collectors` có sẵn trước khi tự cài `Collector.of`.
- [ ] Supplier tạo một container rỗng độc lập ở mỗi lần gọi.
- [ ] Supplier không trả singleton mutable State dùng chung.
- [ ] Supplier không khởi tạo khoản tiền/record giả làm mất phần tử đơn vị.
- [ ] Accumulator cập nhật state đúng theo semantics của input.
- [ ] Phân biệt source delivery/replay với logical eventId.
- [ ] Không dùng productId làm khóa dedup cho các payments độc lập.
- [ ] Cùng EventKey khác canonical payload phải được báo conflict hoặc theo version policy.
- [ ] Input invalid có lý do/quarantine phù hợp, không mất âm thầm vì catch rộng.
- [ ] Không ghi external payment effects hoặc commit offset trong accumulator.
- [ ] Combiner giữ cả left và right: event identities, sums, counts và metadata.
- [ ] Combiner xử lý duplicates xuất hiện ở **hai** partial states.
- [ ] Không cộng local replay counts mà quên cross-shard duplicates.
- [ ] Có identity container rỗng đúng khi merge.
- [ ] Merge associative trên miền dữ liệu hợp lệ.
- [ ] Không phụ thuộc arrival order hoặc thứ tự worker hoàn tất khi chọn state authoritative.
- [ ] Không dùng `HashMap` iteration order làm business event order.
- [ ] Nếu SUM là phép gộp, đã dedup hoặc có contribution tracking/retraction.
- [ ] Dùng BigDecimal/minor units và thống nhất currency, scale, rounding.
- [ ] Trung bình phải được tính từ `(sum,count)`, không average-of-averages.
- [ ] Count có giới hạn phù hợp, cân nhắc `Math.addExact` để bắt overflow.
- [ ] Finisher kiểm tra invariants và tạo result có group keys đầy đủ.
- [ ] Finisher trả immutable copy khi downstream cần output snapshot.
- [ ] Không để nested mutable Map/List bị lộ trong report.
- [ ] Không khai báo `IDENTITY_FINISH` khi finisher chuyển A sang R khác.
- [ ] Không khai báo `CONCURRENT` nếu còn bất kỳ shared mutable state không an toàn.
- [ ] Hiểu Collector không CONCURRENT vẫn có thể chạy với parallelStream.
- [ ] Chỉ khai báo `UNORDERED` khi result không phụ thuộc encounter order.
- [ ] Không dùng số supplier/combiner calls làm source partition/business count.
- [ ] Test cả stream tuần tự, song song và manual combiner merges.
- [ ] Test input rỗng, một record, tất cả filtered, replay và conflict.
- [ ] Đảo input, đổi số shards/merge tree và xác minh kết quả giống nhau.
- [ ] Đối soát raw=unique+replays; unique=accepted+filtered.
- [ ] Đối soát từng group sum/count, không chỉ grandTotal.
- [ ] Với batch, pin snapshot, checksum, ruleVersion và chunk identity.
- [ ] Không công bố report FULL khi một required chunk chưa hoàn tất.
- [ ] Với streaming, có keyed dedup state xuyên micro-batches và policy late event.
- [ ] Retention của dedup identity phù hợp replay horizon.
- [ ] Với distributed tasks, phân biệt logical taskKey và attemptId.
- [ ] Có checkpoint, safe source progress và idempotent/transactional sink phù hợp.
- [ ] Có lease/epoch/fencing để worker cũ không late-publish.
- [ ] Có bounded queues, backpressure, theo dõi state bytes và hot keys.
- [ ] Có fault injection cho sink commit, source ACK, checkpoint và publish.
- [ ] Lưu manifest/lineage của output revision, scope và phiên bản thuật toán.
- [ ] Khi rerun, không coi một Report được tính lại là business event mới.

**Điểm cốt lõi:** Một `Collector<T,A,R>` đúng không phải chỉ chạy được với `stream().collect(...)`. Nó cần **supplier tạo state độc lập, accumulator nhận từng phần tử theo hợp đồng, combiner hợp nhất các states bằng phép gộp hợp lệ, và finisher trả kết quả hoàn chỉnh, kiểm chứng được**. Java Collections và Stream API cung cấp cơ chế tính toán cho batch và parallel workloads; khi mở rộng sang streaming/phân tán, phải bổ sung **dedup state bền vững, checkpoint, fencing, điều tiết tải và công bố đầu ra** để không mất dữ liệu hoặc nhân kết quả sau replay và sự cố.







