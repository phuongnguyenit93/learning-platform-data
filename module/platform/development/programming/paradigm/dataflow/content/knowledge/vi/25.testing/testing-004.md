# Kiểm thử thuộc tính và bất biến trên nhiều dạng đầu vào

Một pipeline dataflow thường xử lý rất nhiều tổ hợp dữ liệu, thứ tự đến, cách chia partition và trạng thái vận hành. Kiểm thử bằng vài ví dụ cố định có thể xác nhận một trường hợp cụ thể, nhưng khó phát hiện lỗi chỉ xuất hiện khi key bị lệch phân phối, event đến trễ, batch được chia theo cách khác hoặc một partial result được merge theo thứ tự khác.

Property-based testing bổ sung một cách tiếp cận: thay vì chỉ đưa một input đã chọn và kiểm tra một output đã biết, ta mô tả **thuộc tính mà chương trình phải giữ với mọi input hợp lệ**, rồi sinh nhiều input để thử thuộc tính đó. Khi phát hiện lỗi, framework có thể thu nhỏ input thành một trường hợp đơn giản hơn để dễ tái hiện và sửa.

Trong dataflow, các thuộc tính thường xuất phát từ semantics của graph: phép aggregate phải giữ tổng, chia partition không được đổi kết quả, dữ liệu của hai window không được trộn, publisher không phát vượt demand, retry không làm side effect bị nhân đôi và phục hồi từ checkpoint phải tương đương với chạy liên tục theo cùng input.

Bài thuộc chương **Kiểm thử** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào property-based testing, generator và shrinking, các luật đại số của aggregate, metamorphic/differential testing, graph invariants, window, backpressure, concurrency, retry/recovery và ví dụ Java 17 với jqwik.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt example-based testing với property-based testing.
2. Viết thuộc tính kiểm thử dựa trên contract của transform và dataflow graph.
3. Sinh dữ liệu hợp lệ có phân phối đa dạng, gồm empty input, boundary, duplicate, hot key và late event.
4. Dùng shrinking để tìm input nhỏ nhất làm lộ lỗi.
5. Kiểm tra associativity, identity, commutativity và partition invariance của aggregate.
6. Dùng metamorphic testing khi không có expected output dễ tính.
7. So sánh kết quả pipeline với reference model tuần tự.
8. Kiểm tra key isolation, window boundaries, conservation và ordering.
9. Kiểm tra demand, signal serialization và cancellation trong Reactive Streams.
10. Kiểm tra retry, checkpoint và replay bằng state-machine hoặc model-based testing.
11. Tạo test concurrency có thể tái lập thay vì phụ thuộc vào sleep.
12. Tổ chức property tests trong CI và quản lý seed, số lần thử, runtime.

## 2. Example-based và property-based testing

Example-based testing chọn một input cụ thể và kiểm tra kết quả mong đợi:

~~~java
@Test
void sumsTwoOrdersForOneStore() {
    List<Order> orders = List.of(
        new Order("O-1", "S-01", 100),
        new Order("O-2", "S-01", 200)
    );

    assertEquals(
        Map.of("S-01", 300L),
        aggregate(orders)
    );
}
~~~

Test này hữu ích vì nó dễ đọc và mô tả một ví dụ nghiệp vụ. Nhưng nó chưa kiểm tra:
- Input rỗng.
- Một store có hàng nghìn order.
- Nhiều store và key phân phối lệch.
- Thứ tự record thay đổi.
- Dữ liệu được chia thành nhiều partition.
- Giá trị sát giới hạn số nguyên.
- Record bị duplicate hoặc retry.

Property-based testing mô tả một quy tắc tổng quát. Ví dụ: kết quả tổng hợp theo store không phụ thuộc vào cách chia input thành partition, miễn phép merge đáp ứng contract.

| Cách kiểm thử | Input | Điều được xác minh |
| --- | --- | --- |
| Example-based | Một vài ví dụ được chọn | Kết quả cụ thể của từng ví dụ |
| Property-based | Nhiều input được sinh tự động | Một thuộc tính tổng quát trên miền input |
| Metamorphic | Input và biến đổi có quan hệ | Quan hệ giữa output trước/sau biến đổi |
| Differential | Cùng input chạy qua hai implementation | Hai kết quả phải tương đương |
| Model-based | Chuỗi hành động trên state machine | Implementation tuân theo mô hình trạng thái |

Các cách này bổ sung cho nhau. Property-based testing không làm example-based testing trở nên thừa; các ví dụ nghiệp vụ quan trọng vẫn cần test riêng.

## 3. Property là một hợp đồng có thể kiểm tra

Một property cần xác định rõ:

1. Miền input hợp lệ.
2. Điều kiện hoặc tiền đề.
3. Kết quả hoặc quan hệ cần đúng.
4. Cách so sánh.
5. Các giới hạn số học, thời gian hoặc trạng thái.

Ví dụ với aggregate tổng tiền:

- Input là danh sách order có amount không âm và tổng không vượt miền long.
- Mỗi order được tính đúng một lần.
- Output là map từ storeId tới tổng amount.
- Tổng các value trong output bằng tổng amount của input.
- Thay đổi thứ tự hoặc cách chia partition không làm đổi map kết quả.

Một property không phải là câu khẳng định mơ hồ như “pipeline luôn đúng”. Nó phải được diễn đạt thành điều kiện mà test runner có thể kiểm tra.

~~~mermaid
flowchart TD
    G["Generator tạo input"] --> P["Chạy implementation"]
    P --> A["Đánh giá property"]
    A -->|"Pass"| N["Sinh input tiếp theo"]
    A -->|"Fail"| S["Shrinking counterexample"]
    S --> R["Lưu seed và regression case"]
    R --> N
~~~

### 3.1. Tiền đề phải phản ánh contract

Nếu aggregate chỉ hỗ trợ amount không âm, generator cần tạo dữ liệu theo miền đó. Nếu muốn kiểm tra overflow, hãy tạo một property riêng xác minh hệ thống báo lỗi hoặc dùng kiểu số rộng hơn theo policy.

Không nên để generator tạo dữ liệu ngoài contract rồi kết luận implementation sai khi nó từ chối input hợp lệ theo thiết kế.

Ngược lại, cũng không nên giới hạn generator quá chặt khiến những trường hợp rủi ro không bao giờ xuất hiện. Miền input phải bao gồm cả trường hợp hợp lệ ở biên và những input không hợp lệ mà API phải reject.

## 4. Generator: sinh dữ liệu có chủ đích

Generator quyết định property test khám phá được những trường hợp nào. Một generator tốt vừa tạo dữ liệu đa dạng, vừa giữ được cấu trúc hợp lệ cần thiết.

Với dataflow, dữ liệu có thể gồm:
- Record nghiệp vụ: Order, Payment, SensorEvent.
- Key: storeId, customerId, partitionKey.
- Timestamp: đúng ranh giới window, trước/sau watermark, late event.
- Phân phối: đều, skew, một hot key, nhiều key hiếm.
- Lịch sử: event duplicate, reorder, retry và failure.
- Cấu hình graph: số partition, parallelism, buffer capacity.
- Chuỗi thao tác: request, cancel, checkpoint, restart.

### 4.1. Bao phủ các kích thước quan trọng

Generator danh sách nên tạo:
- Empty list.
- Một phần tử.
- Kích thước sát batch boundary.
- Kích thước lớn hơn một partition.
- Nhiều record cùng key.
- Mỗi record một key.
- Duplicate event ID.
- Giá trị bằng 0 và giá trị gần giới hạn.

Không chỉ sinh danh sách có kích thước đồng đều. Phân phối size nên có cả trường hợp nhỏ, vừa và lớn.

### 4.2. Sinh dữ liệu skew

Dữ liệu thực tế thường không phân phối đều. Ví dụ một cửa hàng có thể chiếm phần lớn order. Nếu generator chỉ chia key đồng đều, test khó phát hiện hot-key bottleneck hoặc logic phụ thuộc vào phân phối.

Có thể tạo các nhóm:
- Uniform: mọi key có xác suất gần nhau.
- Zipf-like: một số key xuất hiện thường xuyên.
- Single hot key: phần lớn record thuộc một key.
- High cardinality: hầu hết record có key riêng.
- Empty partition: một số partition không có record.

### 4.3. Sinh timestamp quanh ranh giới

Với window một phút, các timestamp quan trọng là:
- Ngay trước window boundary.
- Chính xác tại boundary.
- Ngay sau boundary.
- Trước watermark.
- Sau watermark nhưng trong allowed lateness.
- Sau allowed lateness.

Nếu chỉ sinh timestamp ngẫu nhiên trong ngày, test có thể hiếm khi rơi đúng ranh giới gây lỗi off-by-one.

## 5. Shrinking: thu nhỏ input làm lộ lỗi

Khi property thất bại, framework có thể thử giảm input để tìm một trường hợp nhỏ hơn nhưng vẫn làm property sai. Quá trình đó gọi là shrinking.

Ví dụ một test thất bại với:
- 800 order.
- 23 store.
- 12 partition.
- Một vài duplicate event.

Shrinking có thể rút về:
- 3 order.
- 2 store.
- 2 partition.
- Một duplicate cụ thể gây sai kết quả.

Input nhỏ giúp xác định nguyên nhân nhanh hơn và biến failure thành regression test rõ ràng.

### 5.1. Generator phải hỗ trợ shrinking có ý nghĩa

Một generator tạo object phức tạp bằng random byte rồi parse thành event có thể khó shrink. Tốt hơn là xây object từ các trường có domain rõ:
- ID từ một tập chuỗi nhỏ.
- Amount trong miền số có giới hạn.
- Timestamp từ offset quanh boundary.
- Key từ một tập hữu hạn để dễ tạo collision/skew.

Nếu có invariant giữa các field, generator cần giữ invariant đó khi shrink. Ví dụ endTime phải lớn hơn startTime; shrinking độc lập hai field có thể tạo input không hợp lệ.

### 5.2. Giữ lại counterexample

Khi property thất bại, lưu:
- Seed hoặc replay information của framework.
- Input đã shrink.
- Phiên bản code và config.
- Partition count, parallelism và scheduler setting.
- Failure message và stack trace.

Sau đó thêm một regression test cố định nếu lỗi có ý nghĩa nghiệp vụ quan trọng.

## 6. Kiểm tra các luật đại số của aggregate

Một aggregate phân tán thường tính kết quả từng phần rồi merge. Vì runtime có thể chia input theo nhiều cách, phép merge cần đáp ứng các luật tương ứng với semantics.

### 6.1. Associativity

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Tính kết hợp cho phép đổi cách nhóm partial result mà không đổi kết quả.

Ví dụ sum:
- (10 + 20) + 30 = 10 + (20 + 30).
- Count có tính chất tương tự nếu không overflow.
- Min/max có thể merge theo phép min/max với identity phù hợp.

### 6.2. Identity

Một phần tử e là identity khi:

\[
a \oplus e = e \oplus a = a
\]

Ví dụ:
- Sum: 0.
- Count: 0.
- Concatenation: chuỗi rỗng, nhưng thứ tự ghép vẫn cần được giữ.
- Set union: tập rỗng.

Identity sai có thể làm kết quả sai khi partition rỗng hoặc runtime khởi tạo accumulator.

### 6.3. Commutativity

\[
a \oplus b = b \oplus a
\]

Commutativity hữu ích khi partial result có thể đến theo thứ tự khác nhau. Nếu phép toán không giao hoán, runtime cần bảo toàn thứ tự hoặc partial state phải mang đủ metadata để khôi phục thứ tự.

### 6.4. Idempotency là luật riêng

\[
a \oplus a = a
\]

Idempotency giúp cùng một thao tác lặp lại không đổi kết quả. Sum không idempotent: cộng cùng partial hai lần sẽ nhân đôi tổng.

Do đó, associative và commutative không tự bảo vệ aggregate khỏi duplicate. Retry cần event identity, deduplication hoặc transactional sink theo contract.

### 6.5. Floating-point cần policy riêng

Phép cộng số thực dấu phẩy động có thể sai khác nhỏ theo thứ tự do rounding. Property test không nên mặc định so sánh double bằng equals nếu thuật toán cho phép sai số.

Chọn một policy:
- So sánh theo tolerance đã được xác định.
- Dùng BigDecimal với scale/rounding rõ ràng.
- Dùng integer unit nếu miền giá trị phù hợp.
- Dùng thuật toán deterministic nếu cần kết quả tái lập bit-for-bit.

## 7. Java 17 và jqwik: kiểm tra partition invariance

jqwik là framework property-based testing tích hợp với JUnit Platform. Ví dụ dưới đây kiểm tra tổng doanh thu theo cửa hàng không đổi khi input được chia thành nhiều partition rồi merge.

~~~mermaid
flowchart LR
    I["Same generated input"] --> A["Sequential reference"]
    I --> B["Partition 1..N"]
    B --> C["Local partial aggregates"]
    C --> D["Merge partials"]
    A --> E["Compare maps"]
    D --> E
~~~

Trong test scope, thêm dependency jqwik tương thích với JUnit Platform theo build của dự án. Ví dụ sử dụng các API jqwik phổ biến: @Property, @ForAll, @Provide và Arbitraries.

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.constraints.IntRange;
import net.jqwik.api.constraints.LongRange;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AggregationProperties {
    record Order(String id, String storeId, long amountCents) {}

    @Provide
    Arbitrary<List<Order>> orders() {
        return Arbitraries.integers()
            .between(0, 10_000)
            .list()
            .ofMinSize(0)
            .ofMaxSize(200)
            .map(amounts ->
                IntStream.range(0, amounts.size())
                    .mapToObj(index ->
                        new Order(
                            "O-" + index,
                            "S-" + (index % 7),
                            amounts.get(index)
                        )
                    )
                    .toList()
            );
    }

    static Map<String, Long> aggregateSequential(List<Order> orders) {
        Map<String, Long> totals = new HashMap<>();

        for (Order order : orders) {
            totals.merge(
                order.storeId(),
                order.amountCents(),
                (left, right) -> Math.addExact(left, right)
            );
        }

        return totals;
    }

    static Map<String, Long> aggregateByPartition(
            List<Order> orders,
            int partitionCount) {

        if (partitionCount < 1) {
            throw new IllegalArgumentException(
                "partitionCount must be positive"
            );
        }

        List<Map<String, Long>> partials = new ArrayList<>();
        for (int i = 0; i < partitionCount; i++) {
            partials.add(new HashMap<>());
        }

        for (int index = 0; index < orders.size(); index++) {
            Order order = orders.get(index);
            int partition = index % partitionCount;

            partials.get(partition).merge(
                order.storeId(),
                order.amountCents(),
                (left, right) -> Math.addExact(left, right)
            );
        }

        Map<String, Long> result = new HashMap<>();

        for (Map<String, Long> partial : partials) {
            partial.forEach((storeId, sum) ->
                result.merge(
                    storeId,
                    sum,
                    (left, right) -> Math.addExact(left, right)
                )
            );
        }

        return result;
    }

    @Property(tries = 300)
    void resultDoesNotDependOnPartitionCount(
            @ForAll("orders") List<Order> orders,
            @ForAll @IntRange(min = 1, max = 16) int partitionCount) {

        assertEquals(
            aggregateSequential(orders),
            aggregateByPartition(orders, partitionCount)
        );
    }

    @Property
    void totalIsConserved(@ForAll("orders") List<Order> orders) {
        long inputTotal = orders.stream()
            .mapToLong(Order::amountCents)
            .sum();

        long outputTotal = aggregateSequential(orders)
            .values()
            .stream()
            .mapToLong(Long::longValue)
            .sum();

        assertEquals(inputTotal, outputTotal);
    }

    @Property
    void sumIsAssociative(
            @ForAll @LongRange(min = 0, max = 1_000_000) long a,
            @ForAll @LongRange(min = 0, max = 1_000_000) long b,
            @ForAll @LongRange(min = 0, max = 1_000_000) long c) {

        long left = Math.addExact(Math.addExact(a, b), c);
        long right = Math.addExact(a, Math.addExact(b, c));

        assertEquals(left, right);
    }

    @Property
    void zeroIsIdentity(
            @ForAll @LongRange(min = 0, max = Long.MAX_VALUE) long value) {

        assertEquals(value, Math.addExact(value, 0));
        assertEquals(value, Math.addExact(0, value));
    }

    @Property
    void groupedResultDoesNotDependOnInputOrder(
            @ForAll("orders") List<Order> orders) {

        List<Order> reversed = new ArrayList<>(orders);
        Collections.reverse(reversed);

        assertEquals(
            aggregateSequential(orders),
            aggregateSequential(reversed)
        );
    }
}
~~~

Generator giới hạn tối đa 200 order và amount không quá 10.000 cents, nên tổng trong ví dụ không thể overflow long. Đây là một tiền đề có chủ đích để property tập trung kiểm tra partitioning. Overflow cần được kiểm tra bằng property riêng.

### 7.1. Property đang chứng minh điều gì?

- resultDoesNotDependOnPartitionCount: chia input thành 1 đến 16 partition không đổi kết quả.
- totalIsConserved: tổng input bằng tổng output sau grouping.
- groupedResultDoesNotDependOnInputOrder: đảo thứ tự record không đổi map tổng hợp vì phép cộng có tính giao hoán trong miền số được chọn.

Đây là ví dụ local mô phỏng partial aggregation. Nó chưa kiểm tra network shuffle, worker failure hoặc concurrency thật; các lớp đó cần test riêng.

## 8. Metamorphic testing khi khó biết expected output

Đôi khi không dễ viết một oracle tính kết quả đúng cho input lớn. Metamorphic testing kiểm tra quan hệ giữa output của input ban đầu và output sau một biến đổi có ý nghĩa.

Ví dụ với aggregate theo key:

| Biến đổi input | Quan hệ output cần giữ |
| --- | --- |
| Đảo thứ tự record | Map sum theo key không đổi |
| Chia input thành batch nhỏ rồi merge | Kết quả bằng xử lý toàn bộ |
| Thêm record có amount bằng 0 | Tổng không đổi, key có thể xuất hiện tùy semantics |
| Thêm record cho key mới | Chỉ output của key đó thay đổi |
| Đổi thứ tự partition | Kết quả không đổi nếu merge commutative |
| Thêm duplicate event | Kết quả tăng theo contract hoặc không đổi nếu stage dedupe theo event ID |

Không phải mọi phép biến đổi đều phải giữ output. Test cần xác định đúng quan hệ mong đợi.

### 8.1. Ví dụ normalize idempotency

Nếu normalize là phép chuẩn hóa chuỗi, có thể kiểm tra:

\[
normalize(normalize(x)) = normalize(x)
\]

Ví dụ trim và chuyển mã về dạng chuẩn nên không tiếp tục thay đổi khi chạy lần hai. Nếu normalize có ý nghĩa khác, không được áp dụng property này một cách máy móc.

### 8.2. Tính bất biến theo batch boundary

Một pipeline batch có thể nhận cùng tập input dưới dạng:
- Một batch duy nhất.
- Nhiều batch nhỏ.
- Các batch có kích thước ngẫu nhiên.

Nếu transform không phụ thuộc ranh giới batch, kết quả cuối phải tương đương. Property này phát hiện lỗi accumulator bị reset sai hoặc partial state bị merge thiếu.

## 9. Differential testing với reference model

Differential testing chạy cùng input qua hai implementation độc lập rồi so sánh kết quả.

Ví dụ:
- Reference model: xử lý tuần tự trong một vòng lặp đơn giản.
- Implementation cần kiểm tra: xử lý song song theo partition.
- Cả hai nhận cùng event list.
- Kết quả được chuẩn hóa trước khi so sánh.

Reference model nên đơn giản và dễ kiểm tra. Không nên sao chép nguyên thuật toán của implementation vào reference, nếu không hai bên có thể cùng mắc một lỗi.

### 9.1. Reference model cho window

Có thể viết một model đơn giản:
1. Gán event vào window bằng công thức rõ ràng.
2. Group theo key và window.
3. Tính aggregate tuần tự.
4. So sánh với output của pipeline thực tế.

Test tạo event quanh boundary, late event và event bị reorder. Nếu pipeline chạy phân tán có trigger nhiều lần, cần chuẩn hóa pane/update thành kết quả cuối theo đúng sink semantics trước khi so sánh.

### 9.2. Reference model cho state machine

Với operator có state, model giữ một state nhỏ trong bộ nhớ và áp dụng từng event theo quy tắc nghiệp vụ. Sau mỗi event, so sánh state/output của implementation với model.

Model không cần hiệu năng cao; nó cần dễ hiểu, có semantics độc lập và đủ chính xác cho miền input được sinh.

## 10. Kiểm tra bất biến của graph và transform

Một dataflow graph có thể kiểm tra nhiều thuộc tính ngoài output cuối.

### 10.1. Filter

Nếu filter loại record không hợp lệ:
- Mọi output phải thỏa predicate.
- Output phải là tập con của input theo event identity.
- Record hợp lệ không bị mất hoặc nhân đôi nếu contract yêu cầu exactly one output.
- Thứ tự được giữ nếu transform có order-preserving contract.

### 10.2. Map và flatMap

Với map:
- Số phần tử output bằng input nếu không có drop/error.
- Mỗi output tương ứng đúng input.
- Không sửa payload input nếu contract yêu cầu immutable.

Với flatMap:
- Output có thể nhiều hoặc không có phần tử cho mỗi input.
- Tổng output count phải nằm trong giới hạn theo generator hoặc contract.
- Thứ tự con phải đúng nếu API cam kết order.

### 10.3. Conservation law

Ở một boundary sau khi pipeline đã drain, có thể kiểm tra:

\[
accepted = emitted + filtered + failed
\]

Công thức chỉ đúng nếu ba nhóm loại trừ nhau và bao phủ toàn bộ event được chấp nhận. Trong pipeline có buffer hoặc retry, cần phân biệt:
- Logical event count.
- Processing attempt count.
- In-flight event count.
- Duplicate delivery count.

Trong lúc pipeline đang chạy, phải tính cả in-flight/buffered event. Không dùng công thức đơn giản nếu chưa xác định semantics của metric.

### 10.4. Key isolation

Một event có key A không được làm thay đổi state aggregate của key B. Property test có thể:
- Tạo hai tập event với hai key tách biệt.
- Chạy riêng và chạy chung.
- So sánh state/output của từng key.
- Thêm event cho A và xác nhận output B không đổi.

## 11. Kiểm tra partitioning và skew

Một pipeline phân tán có thể cho kết quả đúng nhưng hiệu năng rất kém khi key bị lệch. Property testing có thể kiểm tra cả correctness lẫn giới hạn cấu trúc.

Các thuộc tính nên xét:
- Mọi record cùng key được route theo partition rule đã định.
- Kết quả aggregate không đổi khi partition count thay đổi.
- Empty partition không làm mất identity hoặc tạo output sai.
- Hot key không làm thay đổi kết quả.
- High cardinality không làm vượt giới hạn state đã đặt.
- Salting hai tầng cho kết quả tương đương aggregate theo key gốc nếu phép merge cho phép.

Không nên yêu cầu property test thời gian chạy tuyệt đối trên CI vì hiệu năng phụ thuộc máy. Có thể kiểm tra số lượng partial, số key, dung lượng state và các giới hạn logic; benchmark hiệu năng nên có môi trường riêng.

## 12. Kiểm tra window và event time

Windowing là nguồn lỗi thường gặp vì timestamp, boundary, watermark và late-data policy tương tác với nhau.

Với fixed window độ dài W và offset O, cần xác định chính xác quy tắc gán timestamp vào window. Test các điểm:
- Timestamp ngay trước boundary.
- Timestamp đúng boundary.
- Timestamp ngay sau boundary.
- Timestamp âm hoặc epoch đặc biệt nếu domain cho phép.
- Event đến trước/sau watermark.
- Event đến trong và ngoài allowed lateness.

### 12.1. Window isolation

Event thuộc window A không được cộng vào window B. Nếu thay event timestamp nhưng giữ key, output chỉ được chuyển giữa các window theo quy tắc đã định.

### 12.2. Watermark monotonicity

Watermark của một nguồn thường tiến về phía trước theo semantics của runner. Property test có thể xác minh model không làm watermark lùi và late event được xử lý theo policy.

Không nên giả định watermark là thời điểm tuyệt đối không còn event cũ. Hệ thống cần kiểm tra allowed lateness và late-data handling.

### 12.3. Trigger và pane

Một window có thể phát nhiều pane. Property cần xác định so sánh:
- Mỗi pane riêng.
- Kết quả cuối cùng sau khi merge update.
- Delta giữa các pane.
- Upsert snapshot theo key/window.

Nếu sink lưu snapshot nhưng test cộng các snapshot như delta, expected result sẽ sai. Test phải dùng đúng output semantics.

## 13. Kiểm tra backpressure và demand

Với Flow/Reactive Streams, có thể kiểm tra các bất biến:

1. Tổng số onNext không vượt demand đã cấp.
2. request(n) với n dương làm demand tăng theo contract.
3. request(0) hoặc số âm dẫn tới onError theo contract.
4. Không phát onNext sau terminal signal.
5. Chỉ một terminal signal được phát.
6. Callback của cùng subscriber không chồng lấn.
7. Cancel khiến publisher ngừng phát theo thời gian hợp lý.
8. Buffer không vượt capacity nếu publisher cam kết bounded buffering.

### 13.1. Kiểm tra demand bằng trace

Sinh một chuỗi hành động:
- request(2).
- Publisher nhận một item.
- request(1).
- Publisher nhận thêm hai item.
- cancel.
- Producer tiếp tục submit.

Model tính demand còn lại sau từng action. Implementation phải không phát vượt số lượng đã yêu cầu và phải tuân thủ cancellation.

### 13.2. Kiểm tra callback serialization

Dùng counter tăng khi vào callback và giảm khi thoát. Thu thập maximum concurrent callbacks; property là giá trị tối đa không vượt 1 cho một subscriber.

Dùng barrier/latch để nhiều producer bắt đầu cùng lúc. Không dùng sleep để cố tạo race vì kết quả phụ thuộc scheduler và máy chạy test.

## 14. Kiểm tra retry, duplicate và idempotency

Một pipeline có thể nhận cùng event nhiều lần do retry, redelivery hoặc replay. Property phải xuất phát từ contract của stage:

- Nếu stage dedupe theo eventId, output logical event không tăng khi cùng event được gửi lại.
- Nếu stage là sum thuần, duplicate sẽ làm tổng tăng; đây không phải lỗi của sum.
- Nếu sink hỗ trợ idempotent upsert, ghi cùng eventId nhiều lần phải tạo cùng trạng thái cuối.
- Nếu sink dùng delta, duplicate cần được dedupe hoặc transactionally guarded.

### 14.1. Retry không được nhầm với exactly-once

Property test có thể tạo trace:
- Process event.
- Giả lập timeout trước khi ack.
- Replay event.
- Commit kết quả.
- Restart worker.

Kết quả cuối phải tuân theo guarantee được thiết kế. Không thể yêu cầu exactly-once end-to-end nếu source/sink hoặc side effect bên ngoài không cung cấp cơ chế tương ứng.

### 14.2. Idempotency key

Một idempotency key nên ổn định qua retry và không phụ thuộc worker instance. Nếu key thay đổi mỗi lần retry, deduplication không thể nhận diện cùng logical operation.

Test nên thay đổi:
- Worker ID.
- Retry count.
- Processing order.
- Batch boundary.
Nhưng giữ logical event ID để kiểm tra tính idempotent.

## 15. Kiểm tra checkpoint và recovery

Checkpoint/recovery có thể kiểm thử bằng cách so sánh hai kịch bản:
1. Chạy toàn bộ input liên tục.
2. Chạy một phần, tạo checkpoint, khởi động lại từ checkpoint rồi chạy phần còn lại.

Kết quả cuối phải tương đương nếu checkpoint contract bảo đảm điều đó.

### 15.1. Các vị trí failure cần thử

- Trước khi xử lý event.
- Sau khi cập nhật state nhưng trước khi checkpoint commit.
- Sau khi source offset được đọc nhưng trước khi sink commit.
- Sau khi sink ghi nhưng trước khi ack.
- Trong lúc restore.
- Khi state schema hoặc partition count thay đổi.

Không phải mọi hệ thống đều bảo đảm cùng hành vi tại mọi điểm failure. Test phải dựa vào transaction/checkpoint semantics thực tế.

### 15.2. State migration

Nếu state schema thay đổi, property test nên:
- Tạo state cũ từ input.
- Serialize bằng schema cũ.
- Migrate/restore sang schema mới.
- Tiếp tục xử lý cùng suffix input.
- So sánh với chạy từ đầu bằng schema mới.

Điều này kiểm tra migration giữ đúng ý nghĩa state, không chỉ kiểm tra bytes có parse được.

## 16. Model-based testing cho chuỗi hành động

Một operator stateful hoặc publisher có thể được mô hình hóa bằng state machine nhỏ.

Ví dụ subscription:
- NEW.
- SUBSCRIBED.
- ACTIVE.
- CANCELLED.
- COMPLETED.
- FAILED.

Các hành động:
- subscribe.
- request(n).
- onNext.
- cancel.
- close.
- fail.

Generator sinh chuỗi action hợp lệ hoặc cố ý không hợp lệ. Sau mỗi action, test so sánh trạng thái implementation với model.

### 16.1. Ví dụ invariant của subscription

- onSubscribe chỉ xảy ra trước các signal khác.
- Sau CANCELLED không có onNext mới được phát theo contract.
- Sau COMPLETED/FAILED không có signal tiếp theo.
- Demand không âm và không phát vượt demand.
- Terminal signal không quá một lần.

Model-based testing đặc biệt hữu ích khi bug phụ thuộc vào thứ tự request/cancel/close và nhiều thread.

## 17. Kiểm thử concurrency có thể tái lập

Random thread scheduling không đủ để chứng minh thread safety. Một test chạy nhiều lần không thấy race không có nghĩa race không tồn tại.

Các kỹ thuật:
- CountDownLatch hoặc CyclicBarrier để đồng bộ điểm bắt đầu.
- Executor có số worker nhỏ để làm lộ starvation.
- Controlled executor để quyết định task nào được chạy tiếp.
- Atomic counter để phát hiện callback overlap.
- Stress test lặp lại với nhiều seed.
- JCStress hoặc công cụ chuyên biệt khi kiểm tra memory model/primitive concurrency.

Không nên dùng Thread.sleep để đoán task đã chạy. Dùng latch, future completion hoặc hook quan sát được.

### 17.1. Test một invariant cụ thể

Ví dụ subscriber callback:
- Tạo nhiều producer.
- Chặn chúng tại barrier.
- Cho tất cả submit cùng lúc.
- Subscriber tăng active callback counter khi vào.
- Subscriber giảm counter trong finally.
- Sau terminal signal, assert max active bằng 1.

Test này xác minh serialization. Nó không xác minh thứ tự nghiệp vụ; muốn kiểm tra thứ tự, cần sequence number và assertion riêng.

## 18. Failure injection và chaos-style properties

Ngoài dữ liệu đầu vào, có thể sinh lỗi vận hành:
- Delay ngẫu nhiên.
- Timeout.
- Exception trong transform.
- Sink reject.
- Source duplicate.
- Worker restart.
- Out-of-order delivery.
- Buffer full.
- Cancellation trong lúc xử lý.

Mục tiêu không phải làm hệ thống thất bại ngẫu nhiên cho vui. Mỗi failure phải gắn với một contract: retry bao nhiêu lần, event có được giữ không, terminal state ra sao, cleanup có chạy không.

### 18.1. Tách lỗi dữ liệu và lỗi hạ tầng

Dữ liệu không hợp lệ có thể được route sang dead-letter output. Lỗi hạ tầng có thể cần retry hoặc fail job. Property test cần kiểm tra từng loại được phân loại đúng, không biến mọi exception thành một fallback thành công.

## 19. Reproducibility, seed và CI

Property-based testing dùng dữ liệu sinh tự động nên cần khả năng tái lập.

Lưu:
- Seed hoặc replay token của framework.
- Số lần thử.
- Generator version.
- Test code revision.
- Config/partition/parallelism.
- Shrunk counterexample.

### 19.1. Chia test theo thời gian chạy

| Nhóm | Cách chạy |
| --- | --- |
| Unit examples | Mỗi commit |
| Property tests nhanh | Mỗi commit với số lần thử vừa phải |
| Property tests mở rộng | Nightly hoặc CI chuyên biệt |
| Concurrency stress | Nightly, release candidate |
| Integration/recovery | Môi trường có broker/storage hoặc runner thật |
| Load/benchmark | Môi trường hiệu năng riêng |

Không tăng số lần thử vô hạn trong mọi build. Chọn budget phù hợp và giữ lại seed thất bại để replay nhanh.

### 19.2. Regression từ counterexample

Khi property test tìm thấy lỗi, tạo test cố định từ counterexample đã shrink. Điều này giúp lỗi từng xuất hiện ngẫu nhiên trở thành một ví dụ ổn định chạy trong mọi build.

## 20. Anti-pattern khi viết property test

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Generator chỉ sinh input đơn giản | Bỏ sót skew, duplicate và boundary | Thiết kế generator theo risk |
| Dùng random nhưng không lưu seed | Không tái hiện được lỗi | Lưu replay information |
| Generator tạo input không hợp lệ ngoài ý muốn | Failure không phản ánh contract | Tạo domain object có invariant |
| Property quá chung chung | Không biết điều gì phải đúng | Viết rõ tiền đề và hậu điều kiện |
| Oracle lặp lại implementation | Hai bên có thể cùng sai | Reference model độc lập |
| Shrinking phá invariant | Counterexample không còn ý nghĩa | Shrink theo cấu trúc/domain |
| Dùng sleep để test concurrency | Flaky và phụ thuộc máy | Barrier, latch, controlled executor |
| Test performance bằng CI unit test | Nhiễu do môi trường | Benchmark riêng |
| Nhầm duplicate với bug aggregate | Sai semantics | Xác định event identity và retry contract |
| So sánh floating-point bằng equals | False failure hoặc bỏ sót sai số | Tolerance hoặc kiểu số phù hợp |
| Chỉ test happy path | Bỏ qua retry, timeout, late data | Sinh failure trace |
| Test vô hạn hoặc quá nặng | CI chậm và khó bảo trì | Chia budget theo tầng |

## 21. Bài tập thực hành

Một pipeline nhận OrderEvent từ nhiều partition, lọc event hợp lệ, aggregate amount theo (storeId, one-minute window), sau đó ghi snapshot vào sink. Nguồn có thể gửi duplicate, event out-of-order và worker có thể restart.

Yêu cầu:

1. Viết property kiểm tra tổng amount không đổi khi input được chia thành số partition khác nhau.
2. Viết property kiểm tra đảo thứ tự input không đổi kết quả aggregate theo key/window.
3. Tạo generator có hot key chiếm 80% record.
4. Tạo timestamp ngay trước, đúng và sau window boundary.
5. Viết metamorphic test thêm event amount bằng 0.
6. Phân biệt property cho aggregate thuần và property cho stage dedupe theo eventId.
7. Xây reference model tuần tự để so sánh với pipeline phân tán.
8. Kiểm tra conservation law sau khi pipeline drain.
9. Kiểm tra publisher không phát vượt demand và max concurrent onNext bằng 1.
10. Sinh trace retry/replay và xác minh sink idempotency theo eventId.
11. So sánh chạy liên tục với chạy checkpoint rồi restore.
12. Thiết kế seed/replay strategy để tái hiện counterexample trong CI.

### Gợi ý đối chiếu

- Partition invariance cần aggregate state merge được và partition key/window không bị thay đổi.
- Reordering chỉ giữ kết quả nếu phép merge không phụ thuộc thứ tự.
- Hot-key generator cần giữ phân phối có chủ đích, không chỉ chọn key ngẫu nhiên đồng đều.
- Window boundary test phải dùng timestamp chính xác theo semantics inclusive/exclusive của framework.
- Thêm zero giữ sum nhưng có thể tạo key mới nếu input chứa key chưa xuất hiện; xác định contract trước khi assert map.
- Aggregate sum thuần không idempotent; dedupe stage theo eventId có thể làm replay không đổi logical result.
- Reference model nên đơn giản và độc lập với implementation cần kiểm tra.
- Conservation law phải phân biệt accepted, filtered, failed, buffered và in-flight.
- Demand test dùng request trace; callback overlap test dùng barrier và active counter.
- Checkpoint test so sánh state/output sau restore với chạy liên tục.
- Lưu seed, generator version, config và shrunk input để replay.

## 22. Ghi nhớ

- Property-based testing kiểm tra quy tắc tổng quát trên nhiều input được sinh tự động.
- Property phải có miền input, tiền đề, hậu điều kiện và cách so sánh rõ ràng.
- Generator cần bao phủ empty, boundary, duplicate, skew, late event và failure trace.
- Shrinking thu nhỏ counterexample để lỗi dễ hiểu và tái hiện.
- Aggregate phân tán cần kiểm tra associative, identity và commutativity theo contract; idempotency là luật riêng.
- Partition invariance và metamorphic testing phát hiện lỗi do chia batch, đổi thứ tự hoặc merge partial.
- Differential testing so sánh implementation với reference model độc lập.
- Graph invariants gồm conservation, key isolation, window isolation, ordering và state lifecycle.
- Reactive Streams cần kiểm tra demand, terminal signal, callback serialization và cancellation.
- Retry/checkpoint/recovery cần kiểm tra logical event identity và sink semantics.
- Concurrency test nên điều khiển lịch bằng barrier/latch thay vì dựa vào sleep.
- Seed, counterexample và generator version giúp tái lập lỗi trong CI.

Khi kiểm thử một dataflow graph, hãy xác định **những quy tắc nào phải giữ bất kể input được chia, sắp thứ tự, retry hoặc phục hồi ra sao**. Chuyển các quy tắc đó thành property có thể chạy tự động giúp tìm ra lỗi ở những trường hợp mà một bộ ví dụ cố định khó bao phủ.
