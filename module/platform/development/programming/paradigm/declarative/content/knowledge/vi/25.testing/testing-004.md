# Kiểm thử dựa trên thuộc tính thay vì chỉ vài ví dụ cố định

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt kiểm thử theo ví dụ với kiểm thử dựa trên thuộc tính (property-based testing).
- Chuyển quy tắc của một hệ thống khai báo thành các property có thể kiểm tra.
- Thiết kế generator tạo dữ liệu đa dạng, có cấu trúc và có chủ đích.
- Hiểu shrinking, seed và cách tái hiện lỗi do input được sinh tự động.
- Kiểm tra invariant của query, stream pipeline, DSL, constraint solver và desired-state reconciler.
- Dùng metamorphic testing khi không có oracle dễ viết cho mọi input.
- So sánh kết quả giữa interpreter, optimizer và backend bằng differential testing.
- Kiểm tra các thuộc tính về thứ tự, multiplicity, null, thời gian và side effect.
- Kết hợp property-based testing với example-based, boundary, integration và regression tests.
- Xây dựng bộ test có thể tái lập, chẩn đoán được và phản ánh semantics của hệ thống.

## 1. Vì sao vài ví dụ cố định chưa đủ?

Kiểm thử theo ví dụ (example-based testing) chọn một số input cụ thể và xác nhận output mong đợi.

Ví dụ kiểm tra một hàm lọc đơn hàng:

~~~java
@Test
void returnsPaidOrdersAboveThreshold() {
    List<Order> input = List.of(
        new Order("A", new BigDecimal("120"), Status.PAID),
        new Order("B", new BigDecimal("80"), Status.PAID),
        new Order("C", new BigDecimal("150"), Status.PENDING)
    );

    List<Order> result = filterPaidAbove(input, new BigDecimal("100"));

    assertEquals(List.of("A"), result.stream().map(Order::id).toList());
}
~~~

Test này hữu ích vì nó mô tả một tình huống dễ hiểu. Nhưng nó chỉ kiểm tra một tập dữ liệu nhỏ:

- Không có danh sách rỗng.
- Không có nhiều đơn hàng cùng giá trị.
- Không có threshold bằng 0.
- Không có số thập phân có scale khác nhau.
- Không có dữ liệu sát ngưỡng.
- Không có danh sách lớn hoặc thứ tự ngẫu nhiên.

Một lỗi có thể chỉ xuất hiện khi input có hình dạng hiếm mà người viết test chưa nghĩ tới.

Property-based testing bổ sung một cách tiếp cận khác: mô tả một quy luật phải đúng với nhiều input trong miền được xác định, rồi để framework sinh nhiều trường hợp kiểm tra quy luật đó.

### 1.1. Ví dụ và property trả lời hai câu hỏi khác nhau

- Example-based test hỏi: "Với input này, output có đúng như mong đợi không?"
- Property-based test hỏi: "Với mọi input hợp lệ trong miền được sinh, quy luật này có còn đúng không?"

Hai cách bổ sung cho nhau. Ví dụ cố định dễ đọc, dễ gắn với yêu cầu cụ thể. Property test khám phá nhiều kết hợp input và thường tìm được trường hợp biên mà người viết không dự đoán trước.

## 2. Property-based testing là gì?

Một property là phát biểu có thể kiểm tra về hành vi của chương trình.

Ví dụ với hàm sort:

- Kết quả có thứ tự không giảm.
- Kết quả chứa đúng các phần tử đầu vào, kể cả phần tử trùng lặp.
- Sắp xếp một kết quả đã sắp xếp lần nữa không làm thay đổi kết quả.
- Độ dài không đổi.

Với hàm filter:

- Mọi phần tử kết quả đều thỏa predicate.
- Kết quả chỉ chứa phần tử có trong input.
- Thứ tự tương đối được giữ nếu contract quy định filter ổn định.
- Lọc với predicate luôn đúng trả lại toàn bộ input.

Với query optimizer:

- Plan sau tối ưu cho kết quả tương đương plan trước tối ưu.
- Predicate pushdown không thay đổi tập kết quả khi phép biến đổi hợp lệ.
- Projection pushdown vẫn giữ đủ field cần cho các operator phía sau.

Với desired-state reconciler:

- Reconcile đưa actual state gần desired state hơn theo contract.
- Reconcile lặp lại khi đã đạt desired state không tạo thay đổi không cần thiết.
- Resource ngoài phạm vi quản lý không bị thay đổi.

### 2.1. Property cần có miền áp dụng

Không nên viết property tuyệt đối khi quy tắc chỉ đúng dưới một số giả định.

Ví dụ "sort luôn giữ thứ tự phần tử" chỉ đúng nếu API cam kết stable sort. "filter(P).filter(Q) tương đương filter(P AND Q)" cần predicate thuần, cùng semantics null và cùng nguồn dữ liệu.

Một property tốt cần nói rõ:

- Input nào được xem là hợp lệ?
- Điều kiện tiền đề là gì?
- Kết quả hoặc invariant nào phải đúng?
- Có giới hạn về thứ tự, multiplicity, precision hoặc side effect không?

## 3. Chuyển yêu cầu khai báo thành property

Một hệ thống khai báo thường nhận một mô tả như query, rule, constraint hoặc desired state rồi để engine thực thi. Vì vậy, test nên tập trung vào semantics của mô tả và bảo đảm engine không làm sai ý nghĩa.

Quy trình:

1. Viết quy tắc bằng ngôn ngữ nghiệp vụ.
2. Xác định miền input và các giả định.
3. Xác định output hoặc invariant cần giữ.
4. Chọn cách tạo input đại diện.
5. Viết oracle độc lập hoặc một quan hệ giữa nhiều lần chạy.
6. Sinh nhiều input và kiểm tra property.
7. Khi có lỗi, giữ seed và input đã thu nhỏ để tái hiện.
8. Chuyển lỗi tìm được thành regression test cố định.

Ví dụ yêu cầu: "Query lấy các đơn hàng đã thanh toán có tổng tiền lớn hơn hoặc bằng ngưỡng".

Có thể viết thành property:

~~~text
For every generated dataset and threshold:
  every returned order is PAID
  every returned order has total >= threshold
  no qualifying input order is omitted
  no input order is duplicated by the query engine
~~~

Nếu query contract không đảm bảo thứ tự, property không nên so sánh list theo vị trí. Cần so sánh theo multiset hoặc quy định ORDER BY.

## 4. Generator: tạo input có chủ đích

Generator tạo dữ liệu để framework kiểm tra property. Generator tốt cần sinh cả trường hợp phổ biến lẫn trường hợp biên, đồng thời giữ được invariant của domain khi muốn kiểm tra logic sau bước tạo dữ liệu.

### 4.1. Sinh giá trị nguyên và số thập phân

Ví dụ với jqwik:

~~~java
@Provide
Arbitrary<Integer> quantities() {
    return Arbitraries.integers().between(-10, 1000);
}
~~~

Nếu muốn chỉ sinh số lượng hợp lệ:

~~~java
@Provide
Arbitrary<Integer> validQuantities() {
    return Arbitraries.integers().between(1, 1000);
}
~~~

Nếu chỉ sinh input hợp lệ, test có thể bỏ sót khả năng từ chối dữ liệu sai. Thường nên có hai nhóm generator:

- Generator hợp lệ để kiểm tra hành vi bình thường và invariant.
- Generator không hợp lệ để kiểm tra validation và error handling.

Với tiền, nên dùng BigDecimal hoặc kiểu tiền miền có scale/currency rõ ràng thay vì double.

### 4.2. Sinh object theo domain

Giả sử có:

~~~java
enum Status {
    PENDING,
    PAID,
    CANCELLED
}

record Order(
    String id,
    BigDecimal total,
    Status status
) {}
~~~

Một generator jqwik có thể kết hợp các generator trường:

~~~java
@Provide
Arbitrary<Order> orders() {
    return Combinators.combine(
        Arbitraries.strings().alpha()
            .ofMinLength(1).ofMaxLength(12),
        Arbitraries.bigDecimals()
            .between(BigDecimal.ZERO, new BigDecimal("100000")),
        Arbitraries.of(Status.values())
    ).as(Order::new);
}
~~~

Để sinh danh sách:

~~~java
@Provide
Arbitrary<List<Order>> datasets() {
    return orders().list().ofMaxSize(100);
}
~~~

Generator này tạo danh sách có thể rỗng và có kích thước tối đa 100. Nếu cần kiểm tra duplicate ID, dữ liệu không theo thứ tự hoặc dataset lớn, hãy tạo generator chuyên biệt cho các cấu trúc đó.

### 4.3. Generator phải phản ánh miền thực tế

Một generator chỉ tạo chuỗi ASCII ngắn sẽ không kiểm tra được Unicode, chuỗi dài hoặc ký tự escape. Một generator chỉ tạo số dương sẽ không kiểm tra validation từ chối số âm.

Cần xem generator như một phần của thiết kế test:

- Tập giá trị có đại diện cho dữ liệu production không?
- Có tạo được boundary value không?
- Có tạo được tổ hợp trường tương tác không?
- Có tạo được dữ liệu sai cấu trúc không?
- Có sinh được kích thước lớn và phân phối lệch không?

### 4.4. Sinh cấu trúc có quan hệ

Một số input không thể sinh độc lập từng field:

- startDate phải trước endDate.
- Tổng dòng hàng phải bằng total.
- Node trong graph phải tham chiếu ID tồn tại.
- Event phải có timestamp và partition key.
- Constraint solver cần tập ràng buộc có thể thỏa hoặc không thể thỏa.

Có thể sinh một seed đơn giản rồi dẫn xuất các field phụ thuộc từ seed. Cách này giữ invariant và tránh tạo phần lớn input vô nghĩa.

## 5. Shrinking: thu nhỏ input gây lỗi

Khi framework tìm thấy một input làm property thất bại, nó thường thử thu nhỏ input để tìm ví dụ đơn giản hơn vẫn tái hiện lỗi. Quá trình này gọi là shrinking.

Ví dụ lỗi chỉ xuất hiện với một danh sách 80 phần tử. Framework có thể giảm dần thành:

~~~text
[Order A, Order B, Order C, ..., Order 80]
                  |
                  v
       [Order A, Order C, Order 17]
                  |
                  v
              [Order 17]
~~~

Nếu lỗi vẫn xuất hiện với một phần tử, việc hiểu nguyên nhân thường dễ hơn nhiều.

Với số nguyên, shrinker có thể thử 0, 1 hoặc giá trị gần hơn. Với chuỗi, nó có thể rút ngắn chuỗi hoặc giảm độ phức tạp. Với object, nó có thể shrink từng component.

### 5.1. Vì sao shrinking quan trọng?

Không có shrinking, property test có thể tìm ra lỗi nhưng đưa ra input rất lớn và khó đọc. Shrinking biến lỗi ngẫu nhiên thành một ví dụ nhỏ, có thể chuyển thành regression test.

### 5.2. Generator và shrinker phải phối hợp

Nếu generator tạo dữ liệu có invariant liên trường, shrinker cần giữ invariant đó hoặc có cách shrink theo cấu trúc.

Ví dụ nếu generator tạo khoảng thời gian start trước end, shrink độc lập hai timestamp có thể tạo khoảng không hợp lệ. Khi đó cần shrink một giá trị rồi dẫn xuất giá trị còn lại, hoặc dùng type biểu diễn khoảng thời gian hợp lệ.

Không nên dùng filter quá nhiều để loại input không hợp lệ sau khi sinh. Filter quá chặt có thể làm framework phải thử rất nhiều lần và giảm hiệu quả khám phá.

## 6. Seed, reproducibility và số lần thử

Property-based testing thường dùng random seed để tạo input. Khi test thất bại, framework nên cung cấp seed hoặc dữ liệu mẫu để chạy lại.

Cần giữ:

- Framework và phiên bản.
- Seed.
- Số lần thử.
- Input đã thu nhỏ.
- Environment hoặc clock ảnh hưởng kết quả.
- Version của code và schema.

Không nên dựa vào randomness không kiểm soát từ Math.random() hoặc thời gian thực trong property. Hãy dùng generator của framework và clock có thể điều khiển.

Số lần thử lớn hơn có thể tăng cơ hội tìm lỗi nhưng cũng tăng thời gian chạy. Nên phân bổ:

- Ít lần thử hơn cho test chạy trong mỗi commit.
- Nhiều lần thử hơn cho nightly hoặc pipeline chuyên sâu.
- Tập regression cố định cho lỗi đã tìm thấy.

Tăng số lần thử không thay thế chất lượng generator và property.

## 7. Ví dụ jqwik: kiểm tra một quy luật tổng quát

Ví dụ đơn giản: đảo danh sách hai lần phải trả về danh sách ban đầu.

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ListProperties {

    @Property
    void reversingTwiceReturnsOriginal(@ForAll List<Integer> values) {
        List<Integer> once = new ArrayList<>(values);
        Collections.reverse(once);

        List<Integer> twice = new ArrayList<>(once);
        Collections.reverse(twice);

        assertEquals(values, twice);
    }
}
~~~

Framework sinh nhiều danh sách, gồm cả danh sách rỗng, một phần tử, phần tử trùng nhau và danh sách dài hơn. Property không cần liệt kê từng ví dụ.

### 7.1. Test tính chất idempotent

Một phép chuẩn hóa có thể cần tính chất:

~~~text
normalize(normalize(x)) = normalize(x)
~~~

Ví dụ:

~~~java
@Property
void normalizationIsIdempotent(@ForAll("rawNames") String input) {
    String once = normalize(input);
    String twice = normalize(once);

    assertEquals(once, twice);
}
~~~

Provider rawNames có thể dùng Arbitraries.strings().alpha().ofMinLength(0).ofMaxLength(40) trong ví dụ này. Property phù hợp nếu normalize được định nghĩa là canonicalization ổn định. Nếu lần chạy thứ hai có chủ ý thay đổi thêm dữ liệu, property không phù hợp và cần sửa contract.

## 8. Property cho query và filter engine

Query engine nhận một mô tả khai báo rồi trả về tập kết quả. Có thể kiểm tra các property độc lập với cách engine thực thi.

### 8.1. Mọi kết quả phải thỏa predicate

Với query lọc đơn hàng PAID và total >= threshold:

~~~text
For every order in result:
  order.status = PAID
  order.total >= threshold
~~~

Đây là soundness: engine không trả về bản ghi không thỏa điều kiện.

### 8.2. Không bỏ sót kết quả hợp lệ

Property thứ hai:

~~~text
For every input order:
  if order satisfies predicate
  then it appears in result with the same multiplicity
~~~

Đây là completeness đối với semantics query đã định nghĩa. Chỉ kiểm tra soundness có thể bỏ sót trường hợp engine trả về danh sách rỗng cho mọi input.

### 8.3. Bảo toàn multiplicity

SQL dùng bag semantics trong nhiều truy vấn: duplicate row có thể tồn tại nếu không dùng DISTINCT. Vì vậy, property cần phân biệt set với multiset.

Nếu input có hai order giống hệt nhau về các field được chọn, query có thể trả hai row tương ứng. Không nên so kết quả bằng Set nếu contract cần giữ duplicate.

### 8.4. Thứ tự kết quả

Nếu query không có ORDER BY, SQL không bảo đảm thứ tự hàng. Test không nên khẳng định một thứ tự cụ thể.

Nếu contract có ORDER BY, kiểm tra:

- Thứ tự tăng/giảm đúng.
- Tie-breaker có được định nghĩa không.
- Null ordering có rõ không.
- Các row bằng nhau theo sort key có cần stable order không?

Property test cần phản ánh contract, không áp đặt hành vi tình cờ của một database.

### 8.5. Ví dụ kiểm tra bằng reference model

Một cách là so engine với một triển khai tham chiếu đơn giản:

~~~java
@Property
void queryMatchesReference(
        @ForAll("datasets") List<Order> rows,
        @ForAll("thresholds") BigDecimal threshold) {

    List<Order> expected = new ArrayList<>();

    for (Order order : rows) {
        if (order.status() == Status.PAID
                && order.total().compareTo(threshold) >= 0) {
            expected.add(order);
        }
    }

    List<Order> actual = queryEngine.findPaidAtLeast(rows, threshold);

    assertEquals(frequencies(expected), frequencies(actual));
}
~~~

Ở đây frequencies tạo map từ giá trị tới số lần xuất hiện, giúp so multiset mà không phụ thuộc thứ tự. Reference model nên đơn giản và độc lập với engine đang kiểm tra; nếu dùng cùng thuật toán, hai bên có thể cùng mắc một lỗi.

Trong test class, datasets có thể dùng provider đã định nghĩa ở phần Generator; threshold và hàm đếm tần suất có thể viết như sau:

~~~java
@Provide
Arbitrary<BigDecimal> thresholds() {
    return Arbitraries.bigDecimals()
        .between(BigDecimal.ZERO, new BigDecimal("100000"));
}

static <T> Map<T, Long> frequencies(List<T> values) {
    return values.stream().collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));
}
~~~

Ví dụ cần import Map, List, Function và Collectors từ Java standard library cùng các annotation/API của jqwik. Nếu query backend trả kết quả theo thứ tự không xác định, so multiset như trên; nếu query contract có ORDER BY, hãy kiểm tra thứ tự riêng.

## 9. Metamorphic testing cho hệ thống khai báo

Một số hệ thống không dễ có oracle cho mọi input. Ví dụ query optimizer có nhiều plan hợp lệ và output có thể rất lớn.

Metamorphic testing kiểm tra quan hệ giữa output của nhiều lần chạy sau khi biến đổi input hoặc biểu thức theo một quy tắc đã biết.

### 9.1. Lọc liên tiếp và lọc kết hợp

Với predicate thuần P và Q:

~~~text
filter(Q, filter(P, rows))
=
filter(P AND Q, rows)
~~~

Property này giúp kiểm tra semantics của filter và optimizer.

Điều kiện:

- P và Q thuần, không side effect.
- Cùng null semantics.
- Cùng nguồn dữ liệu và snapshot.
- Thứ tự và multiplicity được bảo toàn như contract.

Nếu predicate có side effect hoặc lỗi có thể quan sát được, thứ tự đánh giá có thể khác và phép biến đổi không còn tương đương.

### 9.2. Thêm điều kiện lọc không làm kết quả lớn hơn

Với cùng semantics:

~~~text
size(filter(P AND Q, rows))
<=
size(filter(P, rows))
~~~

Property này không cần biết chính xác kết quả, nhưng có thể bắt được lỗi khiến filter kết hợp trả thêm bản ghi.

### 9.3. Sort idempotence

~~~text
sort(sort(rows)) = sort(rows)
~~~

Điều kiện là comparator có tính nhất quán và sort key không thay đổi giữa hai lần chạy.

### 9.4. Projection và field dependency

Nếu query chỉ trả field A và B, thay đổi field C không được làm thay đổi kết quả, miễn C không tham gia filter, join, ordering, authorization hoặc side effect.

Đây là property hữu ích để phát hiện query engine vô tình phụ thuộc vào field không liên quan.

## 10. Kiểm tra optimizer bằng equivalence property

Optimizer biến đổi execution plan nhằm giảm chi phí nhưng phải giữ semantics.

Ví dụ:

~~~text
Plan A: Scan -> Filter -> Project
Plan B: Scan -> Project-needed-fields -> Filter -> Project
~~~

Hai plan chỉ tương đương nếu projection giữ lại mọi field mà filter và operator sau đó cần.

### 10.1. Original plan và optimized plan

Có thể sinh dataset và query ngẫu nhiên, sau đó kiểm tra:

~~~text
execute(originalPlan, data)
=
execute(optimizedPlan, data)
~~~

Đây là property cốt lõi của optimizer.

### 10.2. Predicate pushdown

Đẩy filter gần source có thể giảm dữ liệu trung gian:

~~~text
Scan -> Join -> Filter
~~~

có thể đổi thành:

~~~text
Scan -> Filter -> Join
~~~

Nhưng chỉ hợp lệ khi predicate chỉ tham chiếu field của một phía, không làm thay đổi outer join semantics và không có side effect.

### 10.3. Join reorder

Inner join thường có tính kết hợp về mặt quan hệ dưới các giả định phù hợp, nhưng outer join, null semantics và duplicate behavior làm biến đổi phức tạp hơn.

Không nên kiểm tra property "đổi thứ tự join luôn giống nhau". Hãy giới hạn vào nhóm phép join và điều kiện mà optimizer thực sự chứng minh được.

### 10.4. Differential testing

Nếu có nhiều execution backend:

- Interpreter.
- SQL backend.
- In-memory engine.
- Distributed engine.

Có thể chạy cùng query và generated dataset qua từng backend rồi so sánh kết quả theo semantics chung.

Cần chuẩn hóa các khác biệt có chủ đích như row order, decimal precision, timezone và null handling. Nếu không, test có thể báo lỗi giả hoặc bỏ qua lỗi thật.

## 11. Property cho Java Stream và collection pipeline

Một pipeline Java Stream có thể được kiểm tra bằng các tính chất tổng quát.

Filter:

- Kết quả chỉ chứa phần tử thỏa predicate.
- Không tạo thêm phần tử.
- Giữ thứ tự tương đối nếu nguồn và contract yêu cầu.
- Predicate luôn true giữ nguyên input.
- Predicate luôn false trả danh sách rỗng.

Map:

- Số phần tử đầu ra bằng số phần tử đầu vào nếu mapper không loại bỏ phần tử.
- Mỗi output tương ứng với mapper của input cùng vị trí nếu pipeline giữ order.
- Mapper thuần được áp dụng theo semantics đã định nghĩa.

Distinct:

- Không còn hai phần tử bằng nhau theo equality contract.
- Mọi giá trị xuất hiện trong output đều xuất hiện ở input.
- Kết quả có thể giữ thứ tự gặp đầu tiên tùy loại stream và API.

Reduce:

- Kết quả tương đương với phép gộp theo contract.
- Identity phải là phần tử trung hòa.
- Combiner phải tương thích với accumulator khi chạy song song.

### 11.1. Associativity và parallel reduction

Parallel reduction chia input thành nhiều partition rồi combine kết quả.

Nếu phép combine không có tính kết hợp:

~~~text
combine(combine(a, b), c)
!=
combine(a, combine(b, c))
~~~

thì kết quả có thể phụ thuộc cách chia partition.

Ví dụ cộng số nguyên không overflow có tính kết hợp. Cộng floating-point có thể khác ở sai số làm tròn khi đổi thứ tự. Một reducer có side effect hoặc phụ thuộc thứ tự thường không phù hợp cho parallel stream.

Property test có thể sinh nhiều cách partition và xác minh kết quả nằm trong tolerance hoặc bằng nhau theo contract.

## 12. Property cho DSL và AST

DSL có parser, AST, type checker và evaluator. Có thể kiểm tra các tầng bằng property riêng.

### 12.1. Parse rồi pretty-print rồi parse lại

Với AST hợp lệ:

~~~text
parse(prettyPrint(ast)) = normalize(ast)
~~~

Nếu formatter chuẩn hóa whitespace hoặc dấu ngoặc, không nhất thiết source text giống hệt. Điều cần giữ là cấu trúc và semantics AST.

### 12.2. Round-trip serialization

Nếu AST được serialize thành JSON hoặc binary schema:

~~~text
decode(encode(ast)) = ast
~~~

Cần kiểm tra cả version, optional field, enum và node lồng nhau.

### 12.3. Type checker soundness

Nếu type checker xác nhận expression có kiểu BOOLEAN, evaluator phải trả giá trị Boolean hoặc lỗi runtime đã được định nghĩa rõ, không được trả một kiểu bất ngờ.

Property này có thể kiểm tra bằng generated AST hợp lệ và generated environment phù hợp schema.

### 12.4. AST invariant

Ví dụ:

- UnaryExpr luôn có một operand khác null.
- BinaryExpr luôn có left và right khác null.
- Operator phải phù hợp arity.
- Field reference phải resolve được trong symbol table.
- Typed AST phải có result type cho mọi node.

Có thể sinh AST ngẫu nhiên theo grammar rồi xác minh invariant trước khi chạy.

## 13. Property cho constraint solver và logic rules

Một constraint solver nhận biến và ràng buộc rồi tìm solution hoặc xác định không có solution theo semantics của solver.

Property cơ bản:

- Mọi solution trả về phải thỏa tất cả constraints.
- Nếu solver báo UNSAT, không có solution trong miền đã mô hình hóa.
- Nếu solver báo SAT, ít nhất một assignment hợp lệ được trả về.
- Nếu solver có optimization objective, kết quả phải thỏa constraints và objective không kém hơn nghiệm tham chiếu trong miền nhỏ có thể vét cạn.

### 13.1. Kiểm tra soundness và completeness

Soundness: solver không trả nghiệm sai.

Completeness: nếu có nghiệm trong phạm vi solver cam kết xử lý, solver không kết luận sai là không có nghiệm.

Kiểm tra completeness đầy đủ có thể khó với miền lớn. Có thể sinh miền nhỏ, vét cạn độc lập rồi so kết quả solver.

### 13.2. Kiểm tra logic rules

Với luật suy diễn, có thể kiểm tra:

- Mọi kết luận đều được suy ra từ facts và rules.
- Thêm một fact không liên quan không làm mất kết luận cũ nếu logic có tính monotonicity.
- Chạy rule engine lại không tạo duplicate effect ngoài contract.
- Thứ tự rule không làm thay đổi closure nếu engine cam kết semantics không phụ thuộc thứ tự.

Không giả định mọi rule engine đều monotonic. Negation, absence check hoặc rule có side effect có thể làm thay đổi tính chất này.

## 14. Property cho desired-state reconciliation

Một controller declarative so sánh desired state với actual state rồi tạo action để đưa hệ thống gần trạng thái mong muốn.

### 14.1. Idempotence

Nếu actual đã bằng desired:

~~~text
reconcile(desired, desired) = no-op
~~~

Nếu reconcile hoàn tất thành desired state, chạy lại không nên tạo thay đổi không cần thiết trong lần tiếp theo, nếu môi trường không đổi.

### 14.2. Convergence

Với tập trạng thái và giả định dependency ổn định, lặp reconcile cần tiến tới desired state hoặc báo trạng thái không thể hội tụ.

Không nên khẳng định mọi reconciler luôn hội tụ. External controller, resource quota, dependency lỗi hoặc hai controller xung đột có thể ngăn hội tụ.

### 14.3. Non-interference

Thay đổi desired state của resource A không nên thay đổi resource B nếu chúng không có quan hệ dependency theo contract.

Property này phát hiện controller dùng selector hoặc ownership scope quá rộng.

### 14.4. Drift correction

Nếu actual state bị sửa ngoài controller, lần reconcile sau cần phát hiện và sửa drift theo policy.

Nếu field được đánh dấu unmanaged hoặc user-owned, reconciler không nên ghi đè thay đổi đó. Property phải phản ánh ownership model.

## 15. Property về thời gian và stream window

Stream processing có nhiều quy tắc phụ thuộc timestamp, watermark và late event. Có thể kiểm tra:

- Mỗi event được gán đúng window theo boundary.
- Event ở end boundary của window nửa mở thuộc window kế tiếp.
- Tổng count qua các tumbling window bằng số event được chấp nhận, nếu không drop late event và không deduplicate.
- Sliding window chỉ gán event vào các window có khoảng thời gian chứa timestamp.
- Event bị từ chối sau allowed lateness không làm thay đổi aggregate đã đóng.
- Khi chấp nhận late event, output revision phản ánh aggregate mới.
- Replay cùng input và watermark schedule tạo kết quả xác định nếu engine cam kết deterministic.

### 15.1. Property phải nói rõ duplicate semantics

Nếu stream có at-least-once delivery, một event có thể được nhận nhiều lần. Tổng count có thể đếm duplicate trừ khi pipeline deduplicate theo event ID hoặc sink có idempotency.

Không nên viết property "mỗi event luôn được đếm đúng một lần" nếu hệ thống không có semantics exactly-once hoặc deduplication phù hợp.

### 15.2. Dùng virtual clock

Test window nên điều khiển clock và watermark giả lập. Không dùng sleep để đợi thời gian thực vì test chậm và khó tái lập.

## 16. Metamorphic testing khi không có oracle

Metamorphic testing hữu ích khi output quá lớn hoặc không dễ tính kết quả đúng độc lập.

| Biến đổi | Quan hệ mong đợi | Điều kiện |
|---|---|---|
| Sort kết quả đã sort lần nữa | Không đổi | Comparator ổn định |
| Normalize hai lần | Không đổi sau lần đầu | Normalize idempotent |
| Thêm predicate AND | Tập kết quả không lớn hơn | Predicate thuần, cùng null semantics |
| Tăng limit | Kết quả trước là prefix hoặc subset | Có ordering ổn định và cùng snapshot |
| Chạy reconcile lần nữa | No-op sau convergence | Actual/desired và dependency không đổi |
| Parse sau pretty-print | AST tương đương | Formatter bảo toàn semantics |
| Chia dataset rồi combine aggregate | Bằng aggregate toàn tập | Aggregate có phép combine hợp lệ |

Metamorphic relation phải được chứng minh từ semantics, không chỉ dựa trên trực giác.

## 17. Kiểm thử lỗi, null và boundary

Property generator cần dành sự chú ý cho các giá trị dễ gây lỗi:

- Danh sách rỗng và một phần tử.
- Duplicate.
- Null hoặc missing field nếu contract cho phép.
- Giá trị min/max.
- Số rất lớn và số âm.
- Decimal có scale khác nhau.
- Unicode, whitespace và chuỗi rất dài.
- Timestamp tại đúng ranh giới window.
- Event đến rất trễ hoặc timestamp tương lai.
- Graph có chu trình hoặc node cô lập.
- Constraint mâu thuẫn.
- AST lồng sâu.
- Query có cardinality lớn.

Không phải mọi giá trị đều phải được chấp nhận. Với input không hợp lệ, property có thể là validator từ chối an toàn, trả diagnostic đúng loại và không tạo side effect.

## 18. Kiểm thử side effect và tính xác định

Một engine khai báo có thể mô tả kết quả, nhưng execution có thể tạo side effect như ghi database, gửi message hoặc thay đổi resource.

Cần kiểm tra:

- Validation thất bại không tạo side effect.
- Retry không tạo duplicate nếu contract yêu cầu idempotency.
- Chạy lại query thuần trên cùng snapshot cho cùng kết quả.
- Cache không làm rò dữ liệu giữa tenant.
- Optimization không đổi số lần gọi effectful function nếu semantics không cho phép.
- Reconciliation chỉ sửa resource thuộc quyền sở hữu.
- Cancellation không để lại trạng thái dở dang ngoài contract.

Nếu engine cho phép effectful function, property phải mô hình hóa effect log hoặc fake boundary thay vì gọi dịch vụ thật trong mọi lần sinh input.

### 18.1. Dùng fake và model

Có thể thay database, clock, broker hoặc external API bằng fake có thể quan sát:

- Số lần gọi.
- Thứ tự gọi.
- Payload.
- Transaction commit/rollback.
- Retry và idempotency key.

Fake cần giữ semantics quan trọng của dependency. Một fake quá đơn giản có thể che lỗi concurrency hoặc transaction chỉ xuất hiện trên database thật.

## 19. Kết hợp property test với các loại test khác

Property-based testing không thay thế mọi test khác.

| Loại test | Vai trò |
|---|---|
| Example-based | Ghi lại tình huống nghiệp vụ cụ thể |
| Boundary test | Kiểm tra giá trị tại ranh giới |
| Property-based | Kiểm tra quy luật trên nhiều input |
| Metamorphic | Kiểm tra quan hệ giữa các lần chạy |
| Differential | So sánh nhiều implementation/backend |
| Integration | Kiểm tra kết hợp với database, broker hoặc framework |
| End-to-end | Kiểm tra hành vi qua toàn bộ hệ thống |
| Regression | Giữ lại lỗi đã phát hiện để tránh tái xuất hiện |
| Load/stress | Kiểm tra throughput, memory và hành vi dưới tải |

Một chiến lược thực tế là giữ example test cho các quy tắc quan trọng, property test cho invariant tổng quát, integration test cho semantics của backend và regression test cho từng lỗi đã tìm thấy.

## 20. Tổ chức property test trong CI

Không phải mọi property test đều cần chạy hàng nghìn lần trong mỗi commit.

Có thể chia:

- Pull request: bộ property nhỏ, thời gian ổn định.
- Main branch: số lần thử lớn hơn.
- Nightly: generator đa dạng, kích thước lớn và fuzzing.
- Release: chạy lại seed lỗi đã lưu và integration suite.
- Performance pipeline: benchmark riêng, không trộn với test correctness.

Khi test thất bại:

1. Lưu seed và framework version.
2. Lưu shrunk input.
3. Xác định property sai hay generator sai.
4. Tái hiện bằng regression test.
5. Sửa implementation hoặc sửa contract nếu giả định ban đầu sai.
6. Giữ property để tiếp tục kiểm tra các input khác.

Không nên thay seed liên tục để lỗi biến mất. Hãy lưu seed gây lỗi và điều tra.

## 21. Những hiểu lầm thường gặp

**"Property-based testing chỉ là chạy random nhiều lần."** Không đúng. Trọng tâm là property có ý nghĩa, miền input và generator phù hợp. Randomness chỉ là cách khám phá input.

**"Một property đúng với 1.000 input chứng minh đúng với mọi input."** Không đúng. Test cung cấp bằng chứng thực nghiệm, không phải chứng minh hình thức cho toàn miền.

**"Generator càng ngẫu nhiên càng tốt."** Không đúng. Generator cần tạo input có cấu trúc và bao phủ trường hợp quan trọng.

**"Chỉ cần sinh input hợp lệ."** Không đủ. Cần test cả validation và từ chối dữ liệu không hợp lệ.

**"Shrinking chỉ làm input ngắn hơn."** Không chỉ vậy. Shrinker cần giữ hoặc hiểu invariant của cấu trúc để ví dụ rút gọn vẫn có ý nghĩa.

**"Không cần example-based test nữa."** Không đúng. Example test ghi lại tình huống nghiệp vụ dễ đọc; property test khám phá nhiều input.

**"So sánh list kết quả luôn đúng."** Không đúng nếu query không cam kết order. Cần so theo multiset hoặc thêm ORDER BY.

**"SQL query trả cùng tập phần tử là đủ."** Chưa chắc. Duplicate, null, numeric precision và collation cũng thuộc semantics.

**"Optimizer đổi plan thì output có thể khác một chút."** Không đúng nếu query contract yêu cầu tương đương chính xác. Sai khác chỉ chấp nhận khi semantics và tolerance được công bố.

**"Reconcile phải luôn hội tụ."** Không đúng nếu dependency không ổn định, thiếu quyền hoặc có controller khác xung đột. Property cần nêu giả định.

**"Exactly-once là property mặc định của stream."** Không đúng. Cần xét source, checkpoint, sink và idempotency.

**"Test ngẫu nhiên thất bại không thể tái hiện."** Không đúng nếu lưu seed, input đã shrink và environment liên quan.

## 22. Quy trình thiết kế property test

Khi kiểm thử một engine hoặc DSL khai báo, hãy thực hiện:

1. **Đọc contract**: xác định semantics và các giả định của API.
2. **Chọn invariant**: output phải thỏa điều kiện nào?
3. **Chọn miền input**: hợp lệ, không hợp lệ, boundary hay stress.
4. **Viết generator**: giữ quan hệ giữa các field và tạo được trường hợp hiếm.
5. **Viết oracle**: reference model độc lập hoặc metamorphic relation.
6. **Xác định equality**: order, duplicate, null, precision và timezone.
7. **Chạy property**: thiết lập số lần thử và seed phù hợp.
8. **Đọc shrinking output**: tìm input nhỏ nhất có thể giải thích lỗi.
9. **Kiểm tra side effect**: bảo đảm test không gọi hệ thống thật ngoài ý muốn.
10. **Tái hiện lỗi**: thêm regression example và giữ seed.
11. **Tích hợp CI**: phân tầng test nhanh, sâu và nightly.
12. **Theo dõi chất lượng generator**: xem các nhóm input có thực sự được khám phá không.

## Kết luận

Property-based testing kiểm tra quy luật của chương trình trên nhiều input được sinh tự động. Nó đặc biệt hữu ích cho hệ thống khai báo vì query engine, optimizer, DSL interpreter, constraint solver và desired-state reconciler đều có những invariant có thể diễn đạt độc lập với cách triển khai.

Giá trị của phương pháp không nằm ở số lượng input ngẫu nhiên mà ở chất lượng property, generator và oracle. Shrinking giúp thu nhỏ lỗi; seed giúp tái hiện; metamorphic testing kiểm tra quan hệ khi không có oracle trực tiếp; differential testing phát hiện khác biệt giữa nhiều backend.

Hãy kết hợp property test với example, boundary, integration và regression tests. Khi viết property, luôn nêu rõ assumptions về null, ordering, multiplicity, precision, time và side effect. Cách đó giúp phát hiện nhiều lỗi khó đoán mà vẫn giữ kết quả test có thể giải thích và tái lập.
