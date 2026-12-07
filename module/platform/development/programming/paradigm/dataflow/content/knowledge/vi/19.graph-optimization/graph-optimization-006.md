# Kết hợp từng phần trước khi trao đổi dữ liệu

Trong một đồ thị dataflow phân tán, dữ liệu thường phải đi qua mạng để tới worker sở hữu cùng khóa hoặc cùng nhóm. Nếu mỗi record đều được gửi riêng, chi phí truyền tải, serialize, deserialize và xử lý ở reducer có thể lớn hơn nhiều so với phép tính thực tế. Một cách tối ưu quan trọng là **kết hợp các record cùng khóa ngay tại nơi chúng đang được xử lý**, rồi chỉ gửi kết quả từng phần qua mạng.

Kỹ thuật này thường được gọi là local aggregation, map-side aggregation hoặc combiner. Thay vì gửi hàng nghìn giao dịch riêng lẻ cho cùng một cửa hàng, worker có thể tính tổng và số lượng giao dịch tại chỗ, sau đó gửi một cặp **(sum, count)** cho cửa hàng đó. Worker đích tiếp tục kết hợp các kết quả từng phần để tạo kết quả cuối.

Kết hợp cục bộ có thể giảm mạnh lượng dữ liệu trao đổi, nhưng chỉ an toàn khi phép tổng hợp có thể được chia nhỏ và hợp nhất theo đúng quy tắc đại số. Bài thuộc chương **Tối ưu đồ thị** của module DATAFLOW_PROGRAMMING, tập trung vào vị trí đặt combiner trong graph, điều kiện associative/commutative, trạng thái tổng hợp có thể merge, giới hạn bộ nhớ, xử lý skew và ví dụ Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nên kết hợp dữ liệu tại worker trước network shuffle.
2. Phân biệt batching, compression, deduplication và partial aggregation.
3. Thiết kế graph có local combiner trước exchange và final aggregation sau exchange.
4. Xác định phép tổng hợp có associative, commutative và identity phù hợp hay không.
5. Biểu diễn average bằng cặp sum/count và các aggregate khác bằng trạng thái từng phần.
6. Nhận diện phép tính không thể gộp tùy ý như thứ tự nối chuỗi, exact median hoặc state transition phụ thuộc thứ tự.
7. Ước lượng lợi ích dựa trên số record đầu vào, số key cục bộ và kích thước partial state.
8. Giới hạn bộ nhớ của local aggregation bằng flush, spill và bounded state.
9. Xử lý hot key, high cardinality, window, retry và duplicate.
10. Viết ví dụ Java 17 thực hiện local aggregation rồi merge kết quả từng phần.

## 2. Vì sao kết hợp trước khi trao đổi dữ liệu?

Giả sử ba worker đọc dữ liệu bán hàng và cần tính tổng doanh thu theo cửa hàng. Cùng một cửa hàng có thể xuất hiện hàng nghìn lần trên mỗi worker.

Nếu gửi từng record qua mạng, reducer nhận tất cả giao dịch rồi mới cộng. Nếu kết hợp cục bộ, mỗi worker chỉ gửi một partial aggregate cho mỗi cửa hàng xuất hiện tại worker đó.

~~~mermaid
flowchart LR
    subgraph W1["Worker 1"]
        A1["Order records"] --> C1["Local combine"]
        C1 --> P1["Partial by store"]
    end
    subgraph W2["Worker 2"]
        A2["Order records"] --> C2["Local combine"]
        C2 --> P2["Partial by store"]
    end
    subgraph W3["Worker 3"]
        A3["Order records"] --> C3["Local combine"]
        C3 --> P3["Partial by store"]
    end
    P1 --> X["Network exchange<br/>partition by store"]
    P2 --> X
    P3 --> X
    X --> R["Final aggregate"]
    R --> O["Result"]
~~~

Ví dụ, cửa hàng S-01 có 10.000 giao dịch:
- Worker 1 giữ 4.000 giao dịch.
- Worker 2 giữ 3.500 giao dịch.
- Worker 3 giữ 2.500 giao dịch.

Không cần gửi 10.000 giao dịch nếu mục tiêu chỉ là tính tổng và số lượng. Mỗi worker có thể gửi một partial state; reducer hợp nhất ba partial state để có tổng cuối.

### 2.1. Chi phí được giảm

Kết hợp cục bộ có thể giảm:

- Số record truyền qua network exchange.
- Byte phải serialize và deserialize.
- Số lần reducer thực hiện thao tác cập nhật.
- Số message, request hoặc batch phải gửi.
- Áp lực lên network, queue và downstream operator.

Phép tính local combine tiêu tốn CPU và bộ nhớ tại worker nguồn. Tối ưu chỉ có lợi khi chi phí kết hợp nhỏ hơn chi phí truyền và xử lý các record riêng lẻ.

### 2.2. Batching không giống aggregation

| Kỹ thuật | Thay đổi gì? | Ví dụ |
| --- | --- | --- |
| **Batching** | Đóng gói nhiều record vào một lần gửi | Gửi 500 record trong một request |
| **Compression** | Giảm số byte biểu diễn dữ liệu | Nén payload bằng gzip |
| **Deduplication** | Loại bản ghi trùng theo identity | Bỏ event có eventId đã thấy |
| **Partial aggregation** | Thay nhiều record cùng nhóm bằng trạng thái tổng hợp | 500 giao dịch thành một cặp sum/count |

Batching vẫn truyền toàn bộ record logic. Compression chỉ thay đổi biểu diễn byte. Deduplication loại dữ liệu trùng theo quy tắc. Partial aggregation tóm tắt nhiều record thành một trạng thái có thể merge.

## 3. Vị trí của combiner trong dataflow graph

Một graph điển hình cho aggregation phân tán có các bước:

1. Đọc record từ source.
2. Chuyển record thành cặp key/value cần tổng hợp.
3. Lọc hoặc chiếu các trường cần thiết.
4. Kết hợp cục bộ theo key.
5. Partition và shuffle partial state theo key.
6. Hợp nhất partial state tại worker đích.
7. Phát kết quả cuối tới sink.

~~~mermaid
flowchart TD
    S["Source partitions"] --> M["Map / extract key and value"]
    M --> F["Filter and projection"]
    F --> L["Local combiner"]
    L --> P["Partition by key"]
    P --> N["Network shuffle"]
    N --> G["Global merge / reduce"]
    G --> O["Sink"]
~~~

Combiner thường được đặt sau khi đã xác định key và giá trị cần tổng hợp, nhưng trước bước trao đổi dữ liệu tốn kém. Worker nguồn chỉ kết hợp các record mà nó đang sở hữu. Các partial state của cùng key từ nhiều worker vẫn phải được gửi tới cùng reducer hoặc state owner để merge cuối.

### 3.1. Key của aggregate phải được xác định đầy đủ

Nếu tính doanh thu theo **(storeId, day)**, combiner phải giữ cả hai thành phần trong key. Chỉ nhóm theo storeId rồi gộp nhiều ngày sẽ làm mất ranh giới nghiệp vụ.

Với window streaming, key thường bao gồm:

**(groupKey, windowStart, windowEnd)**

Không gộp partial state thuộc hai window khác nhau nếu sink cần kết quả riêng cho từng window. Với session window, khi session được nối hoặc mở rộng, runtime cần cập nhật identity và lifecycle của state theo semantics session.

### 3.2. Không đẩy combiner qua ranh giới làm thay đổi ý nghĩa

Combiner chỉ được đặt trước exchange nếu những operator đứng trước nó đã tạo ra đúng tập record và key cần tổng hợp.

Ví dụ:
- Filter theo điều kiện từng giao dịch phải chạy trước khi cộng tổng nếu giao dịch không hợp lệ cần bị loại.
- Projection có thể bỏ các trường không cần thiết trước khi combine để giảm payload.
- Filter theo tổng doanh thu phải chạy sau aggregate, vì chưa có tổng thì không thể đánh giá điều kiện.
- Side effect cần chạy cho từng record không thể bị thay thế bằng một lần chạy trên partial aggregate.

Tối ưu graph phải bảo toàn semantics, không chỉ giảm số node hoặc số record.

## 4. Điều kiện đại số để kết hợp an toàn

Một aggregate phân tán thường biểu diễn trạng thái từng phần bằng một phép merge. Để có thể chia dữ liệu thành nhiều nhóm, tính riêng rồi hợp nhất, phép merge cần các tính chất phù hợp.

### 4.1. Associativity — tính kết hợp

Phép merge có tính kết hợp nếu:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Điều này cho phép hệ thống chia dữ liệu thành các nhóm khác nhau và chọn thứ tự đặt dấu ngoặc khi hợp nhất mà vẫn có cùng kết quả theo semantics của phép toán.

Phép cộng số nguyên không tràn có tính kết hợp. Phép cộng chuỗi số thực dấu phẩy động có thể cho sai khác nhỏ do làm tròn, nên không hoàn toàn associative trong máy tính.

### 4.2. Commutativity — tính giao hoán

Phép merge có tính giao hoán nếu:

\[
a \oplus b = b \oplus a
\]

Nếu các partial state có thể đến theo thứ tự bất kỳ, tính giao hoán giúp kết quả không phụ thuộc thứ tự đến. Với các phép merge không giao hoán, hệ thống phải giữ metadata và thứ tự đầu vào cần thiết.

### 4.3. Identity — phần tử đơn vị

Một phần tử e là identity nếu:

\[
a \oplus e = e \oplus a = a
\]

Ví dụ:
- Sum: identity là 0.
- Count: identity là 0.
- Min trên miền số có cận phù hợp: identity là giá trị lớn nhất được phép.
- Max: identity là giá trị nhỏ nhất được phép.

Ba tính chất trên tạo thành monoid. Đây là cấu trúc hữu ích để xây dựng aggregate có thể chia nhỏ, kết hợp và xử lý cả nhóm rỗng.

### 4.4. Idempotency là tính chất khác

Một phép merge idempotent nếu:

\[
a \oplus a = a
\]

Phép hợp tập hợp có tính chất này; phép cộng thì không. Partial aggregation không tự bảo đảm chống duplicate. Nếu cùng partial sum được giao hai lần, reducer sẽ cộng hai lần.

Vì vậy:
- Associativity giúp thay đổi cách nhóm.
- Commutativity giúp thay đổi thứ tự.
- Identity giúp xử lý nhóm rỗng.
- Idempotency giúp merge lặp cùng state không làm thay đổi kết quả.

Không được nhầm lẫn bốn tính chất này.

## 5. Những aggregate có thể kết hợp từng phần

| Aggregate | Partial state | Merge | Ghi chú |
| --- | --- | --- | --- |
| Sum | sum | Cộng hai sum | Chú ý overflow và floating-point |
| Count | count | Cộng hai count | Dùng integer đủ rộng |
| Min | minimum | Lấy min | Cần identity phù hợp |
| Max | maximum | Lấy max | Cần identity phù hợp |
| Average | (sum, count) | Cộng sum và count | Không lấy trung bình các average một cách trực tiếp |
| Variance | (count, mean, M2) | Merge thống kê từng phần | Dùng công thức ổn định |
| Exact distinct | Tập giá trị | Hợp hai tập | Có thể rất tốn bộ nhớ |
| Approximate distinct | Sketch có thể merge | Merge sketch | Chấp nhận sai số đã định nghĩa |
| Top-K | Tập ứng viên K phần tử | Hợp ứng viên rồi lấy K | Cần cùng thứ tự và tie-breaker |
| Histogram | Mảng bucket/count | Cộng từng bucket | Các worker phải dùng cùng ranh giới bucket |

### 5.1. Average phải giữ sum và count

Giả sử worker A có các giá trị 10 và 20; worker B có giá trị 100.

- Average A = 15.
- Average B = 100.
- Trung bình của hai average là 57,5.
- Average thực tế của ba giá trị là 43,33.

Không thể lấy trung bình không trọng số của các average từng phần khi số lượng record ở mỗi nhóm khác nhau.

Partial state đúng là **(sum, count)**:

\[
average = \frac{\sum partialSum}{\sum partialCount}
\]

### 5.2. Variance có thể merge mà không giữ mọi record

Để tính phương sai, một partial state có thể giữ:
- n: số mẫu.
- mean: trung bình.
- M2: tổng bình phương độ lệch so với mean.

Khi merge hai nhóm A và B:

\[
n = n_A + n_B
\]

\[
\delta = mean_B - mean_A
\]

\[
mean = mean_A + \delta \frac{n_B}{n}
\]

\[
M2 = M2_A + M2_B + \delta^2 \frac{n_A n_B}{n}
\]

Sau đó phương sai mẫu là M2 / (n - 1) khi n > 1. Cách này cho phép tính thống kê phân tán mà không cần truyền từng mẫu về một reducer.

### 5.3. Exact distinct và approximate distinct

Exact distinct có thể dùng set cục bộ rồi hợp các set. Cách này đúng nhưng nếu số giá trị duy nhất lớn, partial state có thể gần bằng kích thước dữ liệu ban đầu.

Các sketch như HyperLogLog lưu cấu trúc nhỏ hơn để ước lượng số phần tử duy nhất và có phép merge. Đổi lại, kết quả là xấp xỉ; cần hiểu sai số và precision của cấu trúc.

## 6. Các phép tính không thể gộp tùy ý

Không phải phép tính nào cũng có thể thay nhiều record bằng một giá trị tổng hợp.

| Phép tính | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| Median chính xác | Median của các median từng phần không phải median toàn cục | Giữ dữ liệu cần thiết hoặc dùng quantile sketch |
| Nối chuỗi theo thứ tự | Merge không giao hoán nếu mất thứ tự | Giữ sequence/range và ghép theo thứ tự |
| First/last event | Phải biết thứ tự có thẩm quyền | Giữ timestamp/sequence cùng payload |
| Top-K không có tie-breaker ổn định | Kết quả có thể khác khi thứ tự đến thay đổi | Định nghĩa total order và tie-breaker |
| State transition có điều kiện | Kết quả phụ thuộc state trước đó | Giữ thứ tự theo key hoặc mô hình hóa transition |
| Phép tính có side effect từng record | Gộp có thể bỏ qua side effect | Thực hiện side effect riêng, chỉ aggregate phần phù hợp |

Ví dụ, không thể thay 100 yêu cầu thanh toán bằng một yêu cầu tổng số tiền nếu mỗi giao dịch cần xác thực, ghi audit và có thể bị từ chối riêng.

### 6.1. Top-K có thể dùng ứng viên cục bộ

Nếu mục tiêu là top-K toàn cục theo cùng một thứ tự xác định, mỗi worker chỉ cần gửi top-K cục bộ của mình. Một phần tử nằm trong top-K toàn cục không thể đứng ngoài top-K của partition chứa nó, vì khi đó đã có ít nhất K phần tử trong cùng partition xếp trước nó.

Reducer hợp tất cả ứng viên cục bộ rồi lấy top-K cuối. Cần định nghĩa tie-breaker ổn định, ví dụ **(score DESC, itemId ASC)**, để kết quả tái lập khi điểm bằng nhau.

## 7. Ví dụ hai giai đoạn: tổng hợp doanh thu theo cửa hàng

Giả sử dữ liệu được chia thành hai partition:

| Partition | Store | Amount |
| --- | --- | ---: |
| P1 | S-01 | 10 |
| P1 | S-01 | 20 |
| P1 | S-02 | 8 |
| P2 | S-01 | 30 |
| P2 | S-02 | 12 |
| P2 | S-02 | 10 |

Nếu gửi từng record qua mạng, reducer nhận sáu record. Nếu local combine theo store:
- P1 gửi S-01 → (30, 2) và S-02 → (8, 1).
- P2 gửi S-01 → (30, 1) và S-02 → (22, 2).

Reducer chỉ cần merge bốn partial state:

| Store | Partial sum | Partial count | Final sum | Final count | Average |
| --- | ---: | ---: | ---: | ---: | ---: |
| S-01 | 30 + 30 | 2 + 1 | 60 | 3 | 20 |
| S-02 | 8 + 22 | 1 + 2 | 30 | 3 | 10 |

Số record logic phải shuffle giảm từ 6 xuống 4 trong ví dụ nhỏ. Với hàng triệu giao dịch và vài chục key trên mỗi worker, mức giảm có thể lớn hơn nhiều.

~~~mermaid
flowchart TD
    P1["P1: S-01 10,20; S-02 8"] --> C1["Combine: S-01 (30,2)<br/>S-02 (8,1)"]
    P2["P2: S-01 30; S-02 12,10"] --> C2["Combine: S-01 (30,1)<br/>S-02 (22,2)"]
    C1 --> R["Merge partial states by store"]
    C2 --> R
    R --> O["S-01: (60,3)<br/>S-02: (30,3)"]
~~~

## 8. Java 17: local combine và final merge

Ví dụ sau tính tổng, số lượng và trung bình theo cửa hàng. Mỗi partition tạo partial state cục bộ. Giai đoạn cuối hợp nhất các partial state cùng key.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class PartialAggregation {
    record Order(String storeId, BigDecimal amount) {}

    record Partial(BigDecimal sum, long count) {
        Partial merge(Partial other) {
            return new Partial(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }

        BigDecimal average() {
            if (count == 0) {
                throw new IllegalStateException("Empty aggregate");
            }
            return sum.divide(
                BigDecimal.valueOf(count),
                2,
                RoundingMode.HALF_UP
            );
        }
    }

    static Map<String, Partial> aggregateLocally(List<Order> partition) {
        Map<String, Partial> partials = new TreeMap<>();

        for (Order order : partition) {
            Partial one = new Partial(order.amount(), 1);
            partials.merge(order.storeId(), one, Partial::merge);
        }

        return new TreeMap<>(partials);
    }

    static Map<String, Partial> mergePartials(
            List<Map<String, Partial>> workerResults) {
        Map<String, Partial> totals = new TreeMap<>();

        for (Map<String, Partial> worker : workerResults) {
            worker.forEach((storeId, partial) ->
                totals.merge(storeId, partial, Partial::merge)
            );
        }

        return new TreeMap<>(totals);
    }

    public static void main(String[] args) {
        List<Order> partition1 = List.of(
            new Order("S-01", new BigDecimal("10.00")),
            new Order("S-01", new BigDecimal("20.00")),
            new Order("S-02", new BigDecimal("8.00"))
        );

        List<Order> partition2 = List.of(
            new Order("S-01", new BigDecimal("30.00")),
            new Order("S-02", new BigDecimal("12.00")),
            new Order("S-02", new BigDecimal("10.00"))
        );

        List<Map<String, Partial>> localResults = new ArrayList<>();
        localResults.add(aggregateLocally(partition1));
        localResults.add(aggregateLocally(partition2));

        Map<String, Partial> finalResults =
            mergePartials(localResults);

        finalResults.forEach((storeId, result) ->
            System.out.println(
                storeId
                    + " sum=" + result.sum()
                    + " count=" + result.count()
                    + " average=" + result.average()
            )
        );
    }
}
~~~

Kết quả:

~~~text
S-01 sum=60.00 count=3 average=20.00
S-02 sum=30.00 count=3 average=10.00
~~~

Ví dụ minh họa hai giai đoạn trong bộ nhớ. Trong hệ thống phân tán thật, localResults được serialize và gửi qua exchange tới reducer sở hữu key; reducer merge partial state theo cùng quy tắc.

### 8.1. Vì sao Partial có thể merge?

- sum merge bằng phép cộng.
- count merge bằng phép cộng.
- average chỉ được tính sau khi đã cộng toàn bộ sum và count.
- Math.addExact phát hiện count overflow thay vì âm thầm quay vòng.
- BigDecimal tránh sai số nhị phân của double cho số tiền, với scale/rounding được quy định rõ.

Phép cộng BigDecimal với scale phù hợp là phép kết hợp theo giá trị thập phân chính xác. Khi dùng số thực dấu phẩy động, kết quả có thể sai khác nhỏ theo thứ tự merge; cần chọn chính sách sai số hoặc phép tính deterministic nếu yêu cầu nghiệp vụ cần tái lập chính xác.

## 9. Ước lượng hiệu quả của local aggregation

Gọi:
- N: tổng số record đầu vào trên tất cả worker.
- K_i: số key khác nhau xuất hiện tại worker i.
- P: tổng số partial record được gửi sau local combine.
- P = Σ K_i nếu mỗi worker phát một partial cho mỗi key.

Tỷ lệ giảm số record:

\[
reduction = 1 - \frac{P}{N}
\]

Ví dụ N = 1.000.000 và P = 20.000:

\[
reduction = 1 - \frac{20.000}{1.000.000} = 98\%
\]

Đây là mức giảm số record logic, chưa chắc là mức giảm byte tương ứng. Partial state có thể lớn hơn một record đầu vào; key và metadata cũng có chi phí serialize.

### 9.1. Khi nào hiệu quả cao?

- Một worker thấy nhiều record lặp lại cùng key.
- Số key cục bộ nhỏ hơn nhiều so với số record.
- Partial state nhỏ hơn tổng payload của các record.
- Phép merge có chi phí thấp.
- Network exchange là bottleneck.

### 9.2. Khi nào lợi ích thấp?

- Key cardinality gần bằng số record.
- Mỗi key chỉ xuất hiện một lần tại mỗi worker.
- Partial state rất lớn, ví dụ set exact distinct.
- CPU worker đã bão hòa do hash map hoặc merge.
- Phần dữ liệu phải truyền có payload nhỏ hơn chi phí duy trì accumulator.

Đừng chỉ đo số record. Hãy đo byte trước/sau combine, CPU, peak state memory, spill, network throughput và thời gian hoàn tất.

## 10. High cardinality và giới hạn bộ nhớ

Local combiner thường cần một map key → accumulator. Nếu có hàng chục triệu key khác nhau, map có thể lớn hơn khả năng bộ nhớ worker.

Các cách kiểm soát:

- Giới hạn số key active.
- Giới hạn tổng byte của accumulator.
- Flush partial state khi đạt ngưỡng.
- Spill partial state ra disk.
- Chia nhỏ theo batch hoặc window.
- Dùng sketch/approximation nếu nghiệp vụ cho phép.
- Ưu tiên giữ các trường cần cho aggregate, bỏ payload không còn cần.

### 10.1. Flush theo ngưỡng

Một worker có thể flush khi:
- Số key đạt ngưỡng.
- Tổng byte của state đạt ngưỡng.
- Bộ đệm tồn tại quá lâu.
- Checkpoint bắt đầu.
- Window kết thúc hoặc state hết retention.

Sau khi flush, worker có thể xóa accumulator đã phát và bắt đầu một đợt mới. Reducer tiếp tục merge các partial state từ nhiều lần flush.

### 10.2. Delta và snapshot không được trộn lẫn

Nếu worker gửi partial **delta**, mỗi message biểu diễn phần tăng thêm kể từ lần flush trước. Reducer cộng tất cả delta một lần theo event identity/epoch.

Nếu worker gửi **snapshot tích lũy**, message mới chứa tổng kể từ đầu partition. Reducer phải thay thế snapshot cũ theo version, không cộng snapshot mới vào snapshot cũ.

Ví dụ worker gửi snapshot sum=100 rồi snapshot sum=150:
- Cộng cả hai sẽ ra 250, sai.
- Upsert snapshot version mới sẽ giữ 150, đúng.
- Nếu gửi delta, worker gửi 100 rồi delta 50; reducer cộng ra 150.

Cần định nghĩa rõ message là delta hay snapshot trước khi thiết kế retry và sink.

## 11. Hot key và data skew

Local aggregation giảm số record cùng key, nhưng không tự chia nhỏ một key quá nóng. Sau shuffle, mọi partial state của key đó vẫn có thể tới cùng reducer.

Ví dụ một cửa hàng lớn chiếm 70% giao dịch. Reducer sở hữu cửa hàng đó vẫn có thể xử lý nhiều partial hơn các reducer khác.

### 11.1. Salting và hai tầng aggregation

Một cách giảm hot key là thêm salt tạm thời vào key ở tầng đầu:

- Tầng 1: (storeId, salt) để chia một key nóng thành nhiều nhóm.
- Tầng 2: bỏ salt, merge các partial theo storeId.

~~~mermaid
flowchart LR
    I["Events for hot key"] --> S["Add salt"]
    S --> A["First-stage aggregate<br/>store + salt"]
    A --> X["Shuffle by salted key"]
    X --> B["Second-stage aggregate<br/>store"]
    B --> O["Final result"]
~~~

Salting phù hợp với aggregate mergeable như sum, count, min/max và các sketch hỗ trợ merge. Nó thêm một tầng exchange và một lần merge nữa, vì vậy chỉ nên dùng khi skew đủ lớn để bù chi phí.

Với state transition không giao hoán hoặc yêu cầu thứ tự nghiêm ngặt theo key, không thể tùy tiện salt rồi chạy song song vì sẽ làm mất thứ tự nghiệp vụ.

## 12. Local aggregation trong streaming và window

Trong stream processing, local combiner có thể giữ accumulator trong một khoảng ngắn rồi phát partial state theo chu kỳ. Tuy nhiên, nguồn không giới hạn nên state phải có lifecycle và giới hạn.

### 12.1. Aggregate theo key và window

Nếu tính số giao dịch mỗi phút theo cửa hàng, state key là:

**(storeId, windowStart, windowEnd)**

Mỗi worker chỉ kết hợp event thuộc cùng key và cùng window. Partial state được gửi tới owner của key/window để merge.

Không gộp event của hai window vào một accumulator nếu kết quả cần tách theo thời gian. Với event-time window, late event có thể tạo correction cho partial hoặc final aggregate; cần giữ version và allowed lateness.

### 12.2. Flush định kỳ không đồng nghĩa kết quả cuối

Một worker có thể flush partial mỗi 5 giây để giảm bộ nhớ và giảm độ trễ. Những partial đó là kết quả từng phần. Window chỉ được chốt khi watermark/trigger và cleanup policy của runtime cho phép.

Nếu sink nhận nhiều update cho cùng window, cần upsert theo (key, window) hoặc áp dụng delta có idempotency. Nếu mỗi flush được ghi thành một row mới mà downstream không biết semantics, kết quả có thể bị đếm lặp.

### 12.3. Backpressure khi reducer chậm

Nếu reducer không nhận partial đủ nhanh:
- Giới hạn số partial đang chờ.
- Điều tiết tốc độ flush.
- Spill partial ra durable storage.
- Giảm tốc source nếu có thể.
- Scale reducer hoặc tăng số partition nếu semantics cho phép.

Không nên giữ vô hạn mọi accumulator đã flush trong queue chỉ vì muốn tránh mất dữ liệu. Cần kết hợp backpressure, checkpoint và durable buffering.

## 13. Failure, retry và tính đúng một lần

Partial aggregation có thể làm giảm lượng dữ liệu, nhưng không tự giải quyết duplicate hoặc recovery.

Một số tình huống:
- Worker đã gửi partial nhưng chưa nhận ack rồi gửi lại.
- Reducer đã merge partial nhưng checkpoint chưa commit.
- Worker restart và replay input từ offset cũ.
- Một snapshot mới tới trước snapshot cũ.
- Hai worker cùng phát partial cho cùng partition sau rebalance.

Các cơ chế cần cân nhắc:
- Event ID hoặc partial ID ổn định.
- Partition ID, epoch và sequence.
- Checkpoint state của local accumulator.
- Transaction hoặc idempotent upsert ở sink.
- Version guard để loại snapshot cũ.
- Fencing để ngăn worker cũ tiếp tục ghi sau khi mất ownership.

### 13.1. Delta cần dedup

Với delta sum, nhận cùng delta hai lần sẽ cộng hai lần. Có thể dedup bằng partialId hoặc transaction ID, nhưng dedup state cũng cần retention đủ lâu so với thời gian replay.

### 13.2. Snapshot cần version guard

Với snapshot tích lũy, reducer chỉ áp dụng snapshot có version mới hơn. Snapshot cũ đến trễ không được ghi đè snapshot mới. Nếu mỗi partition có sequence riêng, version phải được so sánh trong phạm vi partition/aggregate tương ứng.

## 14. Tối ưu graph mà vẫn giữ semantics

Graph optimizer có thể đẩy phép combine về gần source để giảm dữ liệu phải trao đổi. Nhưng phép rewrite chỉ hợp lệ nếu kết quả tương đương với graph ban đầu.

Các câu hỏi cần kiểm tra:

1. Key group có giống nhau trước và sau rewrite không?
2. Mọi record cần thiết đã qua filter đúng thứ tự chưa?
3. Partial state có đủ thông tin để final operator tính kết quả không?
4. Merge có associative và có thứ tự phù hợp không?
5. Side effect hoặc audit per-record có bị bỏ qua không?
6. Window, event time và late-data policy có được giữ nguyên không?
7. Retry hoặc replay có làm partial bị áp dụng nhiều lần không?

### 14.1. Pushdown qua filter và projection

Filter theo thuộc tính của từng record thường phải chạy trước aggregation. Nếu cộng trước rồi mới filter từng giao dịch, hệ thống không còn dữ liệu để biết giao dịch nào cần loại.

Filter trên aggregate, ví dụ chỉ giữ cửa hàng có tổng doanh thu lớn hơn 1 triệu, phải chạy sau khi final aggregate đã được tính hoặc sau một bước có thể chứng minh đủ thông tin.

Projection có thể được đẩy xuống trước combiner nếu giữ lại key và các trường cần cho accumulator. Loại bỏ trường không cần thiết giúp giảm cả memory và network.

### 14.2. Aggregate state phải giữ đủ thông tin

Nếu downstream cần average, chỉ gửi partial average là không đủ; phải giữ sum/count. Nếu downstream cần variance, partial state cần đủ n, mean, M2 hoặc cấu trúc tương đương.

Một optimizer không được thay aggregate state bằng giá trị hiển thị cuối cùng nếu giá trị đó không thể merge chính xác.

## 15. Kiểm thử tính đúng đắn của combiner

Một cách kiểm thử mạnh là so sánh:
- Kết quả aggregate trực tiếp trên toàn bộ input.
- Kết quả chia input thành nhiều partition, combine cục bộ rồi merge cuối.

Hai kết quả phải tương đương theo semantics đã chọn.

### 15.1. Các tính chất nên kiểm tra

| Tính chất | Cách kiểm tra |
| --- | --- |
| Associativity | Merge (a ⊕ b) với c so với a với (b ⊕ c) |
| Commutativity | Merge a với b so với b với a, nếu cần |
| Identity | Merge với empty state không đổi kết quả |
| Partition invariance | Chia input thành nhiều cách khác nhau vẫn ra cùng kết quả |
| Retry behavior | Phát lại partial theo contract không làm sai kết quả |
| Bounded memory | Tăng số key vẫn giữ state trong ngưỡng hoặc spill |
| Window isolation | Không trộn partial state của hai window |
| Overflow/precision | Xử lý count overflow và sai số số thực theo policy |

Không phải aggregate nào cũng cần commutative nếu runtime bảo toàn thứ tự. Nhưng khi exchange có thể reorder, phép merge cần commutative hoặc metadata đủ để khôi phục đúng thứ tự.

### 15.2. Property-based testing

Có thể tạo ngẫu nhiên một danh sách record, chia thành số partition ngẫu nhiên, tạo local aggregate rồi merge theo thứ tự ngẫu nhiên. So sánh với kết quả tính trực tiếp.

Với floating-point, so sánh theo tolerance hoặc dùng thuật toán cộng ổn định/deterministic. Với tiền tệ, dùng kiểu thập phân và rounding policy nhất quán.

## 16. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Tổng cuối bị thiếu hoặc thừa | Partial bị mất hoặc gửi trùng | Checkpoint, partial ID, dedup và transaction |
| Average sai | Lấy trung bình của các average cục bộ | Merge sum/count rồi mới chia |
| Kết quả thay đổi theo thứ tự merge | Phép merge không commutative hoặc số thực bị rounding | Giữ thứ tự hoặc chọn aggregate deterministic |
| Bộ nhớ worker tăng liên tục | Local map giữ quá nhiều key | Bounded state, flush và spill |
| Shuffle vẫn rất lớn | Cardinality gần bằng số record | Đo reduction ratio; cân nhắc không combine |
| Một reducer vẫn quá tải | Hot key tập trung về một partition | Salting và hai tầng aggregation nếu phép toán cho phép |
| Window bị trộn | Thiếu window boundary trong key | Đưa windowStart/windowEnd vào aggregate key |
| Retry làm tổng tăng gấp đôi | Delta được áp dụng lặp | Dedup partial ID hoặc transaction |
| Snapshot cũ ghi đè kết quả mới | Không có version guard | Upsert theo epoch/sequence |
| Side effect bị mất | Gộp record trước operator cần chạy từng record | Giữ side effect trước combiner |
| Median sai | Merge median cục bộ thành median toàn cục | Giữ dữ liệu/sketch phù hợp |
| Top-K không tái lập | Không có tie-breaker ổn định | Định nghĩa total order |

## 17. Bài tập thực hành

Một nền tảng thương mại điện tử cần tính số lượng và doanh thu theo (category, hour) từ 4 partition dữ liệu. Mỗi partition có 1 triệu order; chỉ có khoảng 200 category xuất hiện trong mỗi partition.

Yêu cầu:

1. Vẽ graph từ source qua local combiner, network exchange tới final reducer.
2. Ước lượng số partial record tối đa nếu mỗi partition có đủ 200 category cho mỗi giờ đang xử lý.
3. Thiết kế partial state để tính cả count, sum và average.
4. Giải thích vì sao không thể merge average cục bộ bằng phép lấy trung bình đơn giản.
5. Nếu exact distinct customer cần tính theo category/hour, chọn cách biểu diễn partial state và đánh giá memory.
6. Nếu một category chiếm 80% order, đề xuất cách giảm hot-key skew.
7. Nếu local buffer đạt ngưỡng trước khi window kết thúc, mô tả cách flush delta và merge.
8. Nếu worker gửi lại cùng partial sau timeout, cơ chế nào ngăn doanh thu bị cộng hai lần?
9. Nêu điều kiện để optimizer đẩy filter xuống trước combiner.
10. Viết Java 17 thực hiện local aggregate và final merge theo category.

### Gợi ý đối chiếu

- Graph: source → map key/value → filter/project → local aggregate → partition/shuffle → final merge → sink.
- Với 4 partition và 200 category trong một giờ, tối đa 800 partial record cho mỗi giờ nếu mỗi partition phát một partial cho mỗi key.
- Partial state tối thiểu cho count/sum là (sum, count); average chỉ tính sau final merge.
- Exact distinct có thể giữ set cục bộ và hợp set, nhưng state có thể lớn; sketch giảm memory với sai số.
- Hot key có thể dùng salt ở tầng đầu rồi merge lại theo category/hour ở tầng hai nếu aggregate có phép merge an toàn.
- Delta cần partial ID/epoch và dedup; snapshot cần version guard/upsert.
- Filter theo từng order phải chạy trước aggregate; filter theo tổng doanh thu chạy sau aggregate.
- Kiểm thử bằng cách so sánh kết quả trực tiếp với kết quả chia partition, combine rồi merge.

## 18. Ghi nhớ

- Local aggregation thay nhiều record cùng key bằng một partial state trước network exchange.
- Combiner giảm record và byte truyền tải khi số key cục bộ nhỏ hơn nhiều số record.
- Batching đóng gói record; compression giảm byte; dedup loại record trùng; aggregation tóm tắt nhiều record.
- Merge cần associative; cần commutative nếu thứ tự có thể thay đổi; identity giúp xử lý nhóm rỗng.
- Idempotency là tính chất riêng; sum không idempotent nên duplicate vẫn cần dedup/transaction.
- Average phải giữ sum/count; variance cần state thống kê có thể merge; distinct và percentile cần cân nhắc sketch.
- Local aggregation cần bounded memory, flush/spill và chính sách rõ ràng cho delta hoặc snapshot.
- Hot key vẫn có thể làm reducer nghẽn; salting chỉ phù hợp khi aggregate có thể merge an toàn.
- Window, version, event identity và checkpoint phải được giữ qua combine/retry/recovery.
- Optimizer chỉ được push combiner qua operator khi bảo toàn key, filter, ordering và side-effect semantics.

Khi tối ưu một graph phân tán, hãy xác định **có thể tóm tắt dữ liệu tại worker nguồn bằng trạng thái nào, phép merge có bảo toàn kết quả trong mọi cách chia nhóm hay không, buffer được giới hạn ra sao và partial state được retry/commit như thế nào**. Đặt combiner đúng chỗ giúp giảm trao đổi dữ liệu mà vẫn giữ nguyên ý nghĩa của phép tính.
