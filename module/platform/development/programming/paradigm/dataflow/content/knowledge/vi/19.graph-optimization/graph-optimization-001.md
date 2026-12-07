# Bảo toàn ngữ nghĩa khi thay đổi cấu trúc đồ thị

## Mục tiêu bài học

Trong **Dataflow Programming**, một chương trình được biểu diễn bằng đồ thị các operator và cạnh dữ liệu. Tối ưu đồ thị có thể gộp nhiều operator, loại bỏ bước trung gian, đổi thứ tự xử lý, chia một node thành nhiều worker hoặc thay đổi cách nối các nhánh. Những thay đổi này có thể giảm số lần gọi hàm, số lần serialize, lượng dữ liệu trung gian và độ trễ.

Tuy nhiên, một đồ thị nhanh hơn chưa chắc là một đồ thị đúng. Hai cấu trúc chỉ có thể thay thế nhau khi chúng giữ nguyên hành vi mà ứng dụng được phép quan sát. **Bảo toàn ngữ nghĩa (semantics-preserving graph rewrite)** là điều kiện để runtime thay đổi cấu trúc thực thi mà không làm thay đổi kết quả theo contract của pipeline.

Sau bài học, người học có thể:

- Mô tả ngữ nghĩa của graph bằng input/output, multiplicity, ordering, state và side effect.
- Phân biệt tương đương cấu trúc với tương đương hành vi quan sát được.
- Áp dụng các phép rewrite như fusion, elimination, pushdown, reordering và common-subexpression elimination.
- Xác định điều kiện an toàn cho operator thuần, operator có state và operator có side effect.
- Nhận diện các rủi ro liên quan đến concurrency, backpressure, cancellation, exception và checkpoint.
- Viết luật rewrite có precondition và postcondition rõ ràng.
- Kiểm chứng graph tối ưu bằng differential testing, property-based testing và invariant.
- Đánh giá lợi ích hiệu năng cùng chi phí state, buffer và network sau rewrite.

## 1. Cấu trúc đồ thị và ngữ nghĩa của pipeline

Một dataflow graph có thể được mô hình hóa:

\[
G = (V, E)
\]

Trong đó:

- V là tập operator hoặc actor.
- E là tập cạnh truyền dữ liệu giữa các operator.
- Mỗi operator có input contract, output contract và có thể có state.
- Mỗi cạnh có thể quy định kiểu dữ liệu, thứ tự, capacity, partition và cơ chế backpressure.

Ví dụ:

~~~mermaid
flowchart LR
    S["Source"] --> M["Map: normalize"]
    M --> F["Filter: valid"]
    F --> A["Aggregate"]
    A --> K["Sink"]
~~~

Runtime có thể thay đổi graph thành cấu trúc khác:

~~~mermaid
flowchart LR
    S["Source"] --> X["Fused normalize + filter"]
    X --> A["Aggregate"]
    A --> K["Sink"]
~~~

Số node đã thay đổi, nhưng câu hỏi quan trọng là: với cùng input và cùng contract, pipeline mới có tạo ra hành vi tương đương hay không?

### Hành vi quan sát được gồm những gì?

Tùy ứng dụng, các thành phần sau có thể thuộc semantics:

| Thành phần | Câu hỏi cần giữ đúng |
|---|---|
| Giá trị | Output có cùng nội dung và kiểu dữ liệu không? |
| Multiplicity | Mỗi record xuất hiện đúng số lần không? |
| Ordering | Thứ tự nào được contract bảo đảm? |
| Timing | Window, deadline, watermark hoặc event-time có thay đổi không? |
| Error | Lỗi nào được phát ra, ở record nào và theo quy tắc nào? |
| Side effect | Ghi database, gửi message hoặc cập nhật state có xảy ra đúng số lần không? |
| State | Trạng thái sau mỗi bước có tương đương không? |
| Cancellation | Hủy downstream có dừng hoặc hoàn tất upstream theo cùng contract không? |
| Resource/flow control | Buffer, demand và backpressure có còn đáp ứng giới hạn đã cam kết không? |

Không phải mọi metric vận hành đều cần giống nhau. CPU time, số lần gọi hàm hoặc số byte shuffle thường được phép thay đổi vì đó là mục tiêu tối ưu. Nhưng nếu latency hoặc ordering là một phần của SLA/nghiệp vụ, chúng trở thành ràng buộc phải kiểm tra.

### Tương đương quan sát được

Hai graph G1 và G2 tương đương theo một contract C nếu với mọi input hợp lệ và mọi trạng thái ban đầu được contract cho phép, các trace quan sát được của chúng nằm trong cùng tập hành vi được chấp nhận:

\[
Traces(G1, C) = Traces(G2, C)
\]

Với graph có concurrency hoặc nondeterminism, không nhất thiết một lần chạy phải có cùng interleaving. Điều cần giữ là tập trace hợp lệ theo contract. Nếu contract chỉ yêu cầu kết quả cuối cùng, thứ tự phát có thể được tự do; nếu contract yêu cầu FIFO theo key, mọi rewrite phải giữ thứ tự đó.

### Ví dụ: cùng giá trị nhưng khác semantics

Hai pipeline có thể tạo cùng danh sách output trong một lần chạy, nhưng khác hành vi khi có lỗi:

~~~text
Graph A:
  map -> filter -> sink

Graph B:
  fused map-filter -> sink
~~~

Nếu map ném exception với một record, Graph A có thể ghi nhận lỗi tại map stage; Graph B có thể ghi nhận tại fused operator. Nếu contract quan sát stage/error metadata, hai graph chưa chắc tương đương. Nếu map có side effect, fusion còn có thể thay đổi số lần thực hiện side effect khi runtime retry.

## 2. Điều kiện nền tảng trước khi rewrite

Trước khi áp dụng một luật tối ưu, cần mô tả operator đủ rõ:

- **Purity:** operator có thay đổi state bên ngoài hoặc phụ thuộc dữ liệu mutable không?
- **Determinism:** cùng input và state có luôn tạo cùng output không?
- **Totality:** operator có xác định kết quả cho mọi input hợp lệ, hay có thể throw?
- **Cardinality:** một input tạo 0, 1 hay nhiều output?
- **Ordering:** operator có giữ thứ tự đầu vào không?
- **Statefulness:** operator có giữ state qua nhiều record hoặc nhiều lần firing không?
- **Effects:** operator có ghi, gửi, log, gọi API hoặc phát metric có ý nghĩa nghiệp vụ không?
- **Time dependence:** operator có đọc clock, timer, watermark hoặc deadline không?
- **Concurrency contract:** operator có an toàn khi được gọi đồng thời không?

### Pure và deterministic operator

Một operator thuần chỉ phụ thuộc vào input được cung cấp và không tạo side effect quan sát được. Nếu deterministic, cùng input sẽ cho cùng output.

Ví dụ phù hợp:

~~~java
static int normalizePrice(int cents) {
    return Math.max(0, cents);
}
~~~

Ví dụ không thuần:

~~~java
static long nextSequence() {
    return globalCounter.incrementAndGet();
}
~~~

Kết quả của hàm thứ hai phụ thuộc state bên ngoài và số lần gọi. Gộp, nhân bản hoặc loại bỏ lời gọi có thể làm thay đổi sequence.

### Total và partial function

Một hàm total có kết quả xác định cho mọi input thuộc domain. Một hàm partial có thể lỗi hoặc không xác định với một số input.

~~~java
static int divide(int a, int b) {
    return a / b; // b = 0 gây ArithmeticException.
}
~~~

Reordering hai phép tính có thể làm thay đổi exception nào xuất hiện trước. Eliminate một phép tính có thể làm mất exception vốn được quan sát. Nếu error behavior thuộc contract, chỉ dùng luật rewrite khi giữ nguyên điều kiện và thứ tự phát lỗi.

## 3. Fusion: gộp các operator liên tiếp

**Operator fusion** gộp nhiều node thành một node lớn hơn để giảm overhead truyền dữ liệu trung gian, allocation, scheduling và serialization.

Ví dụ:

~~~mermaid
flowchart LR
    A["Source"] --> B["Map f"]
    B --> C["Filter p"]
    C --> D["Map g"]
    D --> E["Sink"]
~~~

Sau fusion:

~~~mermaid
flowchart LR
    A["Source"] --> F["Fused: map f + filter p + map g"]
    F --> E["Sink"]
~~~

Về giá trị, pipeline ban đầu:

\[
map(g) \circ filter(p) \circ map(f)
\]

có thể được thực hiện trong một vòng lặp:

~~~text
for each input x:
  y = f(x)
  if p(y):
    emit g(y)
~~~

### Khi fusion an toàn?

Fusion thường an toàn về kết quả khi:

- Các operator được fusion có semantics tương thích và không cần boundary riêng.
- Thứ tự gọi f, p và g được giữ nguyên.
- Operator không có side effect cần quan sát theo từng stage, hoặc side effect được giữ đúng.
- Exception, cancellation và retry được xử lý theo contract tương đương.
- Fusion không phá ordering, state isolation hoặc resource ownership.

### Lợi ích hiệu năng

- Giảm object trung gian và allocation.
- Giảm số lần enqueue/dequeue giữa stage.
- Giảm scheduling và context switching.
- Có thể giảm serialization khi các node trước đó nằm ở process khác.
- Tăng cơ hội tối ưu vòng lặp và vectorization.

### Fusion có thể làm thay đổi điều gì?

| Thay đổi | Rủi ro |
|---|---|
| Bỏ queue giữa hai node | Backpressure và buffering boundary thay đổi |
| Gộp hai worker stage | Mức song song giảm hoặc tăng tùy scheduler |
| Gộp exception boundary | Error stage và retry scope thay đổi |
| Chia sẻ object thay vì serialize | Mutable object có thể bị sửa ngoài dự kiến |
| Gộp lifecycle | Resource cleanup/cancellation có thời điểm khác |
| Bỏ metrics ở node cũ | Dashboard hoặc alert dựa trên metric stage bị thay đổi |

Fusion phải giữ các boundary có ý nghĩa. Có thể fusion phần compute thuần nhưng giữ queue, transaction hoặc checkpoint barrier tại ranh giới cần thiết.

## 4. Elimination: loại bỏ operator không cần thiết

Graph thường có node identity, projection dư thừa hoặc node không ảnh hưởng đến output. Loại bỏ chúng có thể giảm overhead.

### Identity elimination

Nếu operator trả lại đúng input và không có side effect:

\[
map(identity)(x) = x
\]

thì có thể bỏ node identity.

~~~mermaid
flowchart LR
    A["Source"] --> I["Identity"]
    I --> B["Next operator"]
~~~

thành:

~~~mermaid
flowchart LR
    A["Source"] --> B["Next operator"]
~~~

Điều kiện: identity không clone object, không validate, không đo metric được contract yêu cầu, không thay đổi ownership và không tạo synchronization boundary.

### Dead-node elimination

Một node không có đường đi tới output quan sát được có thể được loại bỏ nếu nó không có side effect cần giữ:

~~~mermaid
flowchart TD
    S["Source"] --> A["Required transform"] --> O["Output"]
    S --> D["Unused branch"]
~~~

Nhánh D chỉ có thể bỏ nếu nó không ghi audit, cập nhật state, phát alert, giữ resource hoặc là subscriber được contract yêu cầu.

### Projection elimination

Nếu một node chỉ chọn các cột mà downstream không sử dụng, có thể loại bỏ field không cần thiết sớm hơn. Nhưng cần giữ:

- Field dùng cho join key, partition key hoặc state key.
- Field dùng cho error reporting, audit hoặc lineage.
- Field cần cho late correction/replay.
- Field được output contract yêu cầu.

### Common subexpression elimination

Nếu hai nhánh tính cùng biểu thức thuần và deterministic trên cùng input, có thể tính một lần rồi chia sẻ kết quả:

~~~mermaid
flowchart TD
    S["Input"] --> F1["Compute f(x)"]
    S --> F2["Compute f(x)"]
    F1 --> A["Branch A"]
    F2 --> B["Branch B"]
~~~

thành:

~~~mermaid
flowchart TD
    S["Input"] --> F["Compute f(x) once"]
    F --> A["Branch A"]
    F --> B["Branch B"]
~~~

Điều kiện an toàn:

- f thuần và deterministic.
- Cả hai nhánh dùng cùng input version và cùng context.
- Chia sẻ output không tạo mutable aliasing ngoài contract.
- Việc tính một lần không làm thay đổi error/retry semantics mà ứng dụng quan sát.

Không áp dụng cho hàm đọc clock, random không seed, global counter, I/O hoặc function phụ thuộc mutable state nếu chưa có semantics riêng.

## 5. Reordering: thay đổi thứ tự operator

Reordering thay đổi thứ tự thực thi các node để giảm số record, giảm chi phí hoặc tăng khả năng song song. Đây là tối ưu có lợi lớn nhưng cần chứng minh các phép biến đổi tương đương.

### Kết hợp hai filter

Với hai predicate thuần, total và không side effect:

\[
filter(p) \circ filter(q)
= filter(x \mapsto q(x) \land p(x))
\]

Nếu q rẻ hơn và loại được nhiều record hơn, có thể đánh giá q trước để giảm số lần chạy p.

Tuy nhiên nếu predicate có thể throw hoặc side effect, đổi thứ tự có thể đổi predicate nào được gọi và lỗi nào xuất hiện trước. Short-circuit cũng có thể thay đổi số lần gọi.

### Push filter qua map

Xét:

~~~text
map(f) -> filter(p)
~~~

Một cách viết tương đương về giá trị là:

~~~text
filter(p composed with f) -> map(f)
~~~

Tức là kiểm tra p(f(x)) trước khi phát f(x). Nhưng phép này có thể tính f hai lần nếu implementation không giữ kết quả. Để giữ cả error semantics và tránh tính lặp, cần f thuần, deterministic và total, hoặc runtime phải materialize f(x) một lần rồi dùng lại giá trị đó. Nếu f có side effect, phụ thuộc clock hoặc mutable state, không áp dụng luật này nếu chưa có contract riêng.

### Predicate pushdown qua projection

Nếu projection bỏ cột mà predicate cần, không thể đẩy predicate sau projection nếu chưa giữ field đó. Ví dụ:

~~~sql
SELECT customer_id
FROM orders
WHERE amount > 100;
~~~

Storage có thể lọc theo amount trước khi chỉ phát customer_id. Nếu projection bỏ amount trước khi filter, điều kiện không còn đủ dữ liệu để thực hiện.

### Join reordering

Với inner join trên các điều kiện tương thích, có thể thay đổi thứ tự join để xử lý quan hệ nhỏ hoặc có selectivity cao trước:

~~~text
(A JOIN B) JOIN C
~~~

thành:

~~~text
A JOIN (B JOIN C)
~~~

Về quan hệ kết quả, hai cách có thể tương đương dưới cùng semantics và điều kiện join. Về thực thi, intermediate cardinality có thể khác rất lớn.

Không áp dụng máy móc cho outer join, anti join, limit, aggregation hoặc operator có side effect. Với outer join, đổi thứ tự có thể thay đổi cách tạo NULL-extended rows và do đó thay đổi kết quả.

## 6. Aggregate rewrite và luật kết hợp

Local aggregation hoặc tree aggregation có thể giảm dữ liệu truyền qua network:

~~~mermaid
flowchart TD
    A["Worker A partial sum"] --> R["Merge"]
    B["Worker B partial sum"] --> R
    C["Worker C partial sum"] --> R
    R --> O["Final sum"]
~~~

Phép tổng hợp có thể phân tán theo cây khi state có phép merge phù hợp.

### Associativity và commutativity

Để thay đổi cách nhóm phép tính mà vẫn giữ kết quả, thường cần:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Nếu đổi thứ tự phần tử, cần thêm:

\[
a \oplus b = b \oplus a
\]

Ví dụ số nguyên không overflow với phép cộng thỏa các luật này. Nhưng số thực dấu phẩy động có sai số làm tròn, nên:

~~~text
(a + b) + c
~~~

có thể khác:

~~~text
a + (b + c)
~~~

Nếu yêu cầu bit-for-bit reproducibility, không được tùy tiện đổi reduction tree hoặc thứ tự cộng floating point. Nếu contract cho phép sai số trong tolerance, phải định nghĩa tolerance và kiểm tra nó.

### Average cần mergeable state

Không thể lấy trung bình của các average một cách đơn giản nếu mỗi partition có số record khác nhau. Hãy truyền cặp:

~~~text
(sum, count)
~~~

Merge:

~~~text
merged.sum = left.sum + right.sum
merged.count = left.count + right.count
average = merged.sum / merged.count
~~~

### Min/max và distinct

Min/max có thể merge bằng min của các partial min khi chỉ thêm dữ liệu; nếu có delete cần state đủ để tìm cực trị kế tiếp. Distinct count không thể cộng số distinct từng partition nếu một giá trị xuất hiện ở nhiều partition; cần union set, reference count hoặc sketch có semantics phù hợp.

## 7. Fission và parallelization

**Fission** chia một operator thành nhiều bản sao để xử lý các partition song song:

~~~mermaid
flowchart TD
    S["Input"] --> P["Partition"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    P --> W3["Worker 3"]
    W1 --> M["Merge"]
    W2 --> M
    W3 --> M
    M --> O["Output"]
~~~

Fission có thể tăng throughput nếu công việc độc lập và đủ tài nguyên. Nhưng cần xem:

- Partition có bảo toàn key affinity không?
- Output có cần giữ thứ tự đầu vào không?
- State được chia theo key hay phải chia sẻ?
- Có thể phát duplicate khi retry/rebalance không?
- Merge có trở thành bottleneck không?
- Backpressure có truyền ngược qua từng worker không?

### Giữ thứ tự sau parallelization

Nếu mỗi record có sequence number, worker có thể hoàn thành không theo thứ tự. Khi contract yêu cầu output order, có thể gắn sequence rồi dùng reorder buffer:

~~~text
Input:       1, 2, 3, 4
Completion:  2, 1, 4, 3
Emit:        1, 2, 3, 4
~~~

Reorder buffer cần giới hạn dung lượng và timeout/gap policy. Nếu sequence 1 bị treo, các kết quả 2..N có thể bị giữ lại, tạo head-of-line blocking.

### Stateful operator không thể nhân bản tùy ý

Nếu operator giữ một counter toàn cục, chia nó thành ba bản sao sẽ tạo ba counter độc lập. Kết quả không còn bằng một counter duy nhất.

Có thể fission an toàn khi:

- State được partition theo key và mỗi key có một owner.
- Hoặc phép tính có partial state mergeable.
- Hoặc có cơ chế đồng bộ/transaction bảo toàn state transition.

## 8. Thay đổi graph có thể ảnh hưởng đến error và side effect

Một rewrite cần kiểm tra các đường lỗi chứ không chỉ đường thành công.

### Exception boundary

Gộp nhiều operator có thể đổi nơi exception được gắn nhãn, retry scope và cách dead-letter. Ví dụ lỗi ở bước enrich có thể retry riêng enrich; sau fusion với persist, runtime có thể retry cả chuỗi và lặp lại bước trước.

### Side effect và exactly-once effect

Không được loại bỏ hoặc nhân bản operator ghi database, gửi email, publish message hoặc cập nhật external state chỉ vì graph mới có ít node hơn.

Nếu một side effect nằm trong fused node và node được retry, cần idempotency key hoặc transaction để tránh tác động lặp. Exactly-once effect phụ thuộc source, checkpoint, sink và commit protocol; graph rewrite tự nó không tạo ra bảo đảm này.

### Cancellation và resource lifecycle

Fusion có thể làm thay đổi thời điểm close file, release connection, cancel upstream hoặc flush buffer. Với resource có lifecycle, phải giữ đúng quy tắc cleanup cả khi success, failure và cancellation.

### Metrics, tracing và audit

Node elimination có thể bỏ mất metric hoặc trace span mà vận hành đang dựa vào. Có thể chuyển instrumentation sang fused node, nhưng cần giữ các metric/audit có ý nghĩa và tránh đếm hai lần.

## 9. State, feedback, window và checkpoint khi rewrite

Graph có state hoặc feedback cần điều kiện chặt hơn graph thuần:

- Delay element và initial token phải giữ nguyên vị trí/ngữ nghĩa.
- Window assigner, trigger, watermark và allowed lateness không được đổi ngoài chủ đích.
- State key và partition mapping phải tương thích.
- Checkpoint barrier phải bao phủ đúng các state và in-flight records.
- State migration cần version và mapping từ node cũ sang node mới.
- Retry/replay phải không áp dụng state transition hai lần.

### Ví dụ: không được đẩy filter qua stateful counter tùy tiện

Hai pipeline:

~~~text
A: filter(valid) -> count
B: count -> filter(valid)
~~~

Không tương đương nếu count ở B quan sát cả record không hợp lệ. B chỉ có thể tương đương nếu filter sau count được định nghĩa trên một output riêng và counter không bị thay đổi bởi record invalid. Vị trí filter quyết định record nào tác động lên state.

### Ví dụ: đổi partition key

Nếu stateful operator đang partition theo customerId rồi graph rewrite đổi sang orderId, các event của cùng customer có thể đi tới state instance khác nhau. Kết quả tích lũy theo customer sẽ sai nếu không có repartition và state migration tương ứng.

### Checkpoint compatibility

Một checkpoint của graph cũ có thể chứa state theo operator ID, key group và schema cũ. Sau rewrite:

- Giữ stable operator identity nếu semantics và state layout tương thích.
- Cung cấp migration khi state schema hoặc partition thay đổi.
- Không gán state của node cũ sang node mới chỉ vì tên gần giống.
- Kiểm thử restore từ checkpoint trước rewrite.
- Có đường rollback nếu restore hoặc kết quả đối chiếu thất bại.

## 10. Luật rewrite cần có precondition và postcondition

Không nên viết optimizer rule chỉ bằng một pattern thay thế. Mỗi luật cần khai báo:

1. Pattern graph đầu vào.
2. Preconditions về purity, determinism, type, ordering, state và effects.
3. Graph thay thế.
4. Postconditions về output, multiplicity, error và state.
5. Chi phí dự kiến và lý do tối ưu.
6. Trường hợp không áp dụng.

### Ví dụ luật fusion

~~~text
Pattern:
  Map(f) -> Map(g)

Preconditions:
  f và g thuần, deterministic, cùng type contract
  không có stage boundary quan sát được
  không có state/side effect cần giữ riêng

Rewrite:
  Map(g compose f)

Postcondition:
  với mọi input hợp lệ x:
    output mới = g(f(x))
  giữ multiplicity và ordering
~~~

### Ví dụ luật identity elimination

~~~text
Pattern:
  X -> Identity -> Y

Preconditions:
  Identity không clone/mutate/validate
  không tạo side effect, metric hoặc synchronization contract

Rewrite:
  X -> Y

Postcondition:
  Y nhận cùng object/value và cùng thứ tự như trước
~~~

### Ví dụ luật local aggregation

~~~text
Pattern:
  Partitioned records -> Global aggregate

Preconditions:
  aggregate có partial state và merge function đúng
  partition delta được xử lý đủ và không duplicate
  semantics số học được chấp nhận

Rewrite:
  Local aggregate -> Merge partial states

Postcondition:
  kết quả cuối tương đương aggregate trên toàn bộ input
~~~

## 11. Kiểm chứng graph rewrite

Không nên chỉ nhìn một ví dụ thành công để kết luận luật rewrite đúng. Cần kiểm tra theo nhiều mức.

### Differential testing

Chạy cùng input qua graph gốc và graph tối ưu, sau đó so sánh:

- Output value và multiplicity.
- Ordering nếu được bảo đảm.
- Error class/code và record liên quan.
- State snapshot sau cùng.
- Side effect log hoặc sink state.
- Watermark/window output nếu có.

Với nondeterministic graph, so sánh theo contract: ví dụ tập kết quả hoặc thứ tự theo key thay vì so sánh thứ tự toàn cục không được bảo đảm.

### Property-based testing

Sinh nhiều input ngẫu nhiên gồm:

- Record bình thường, rỗng, null và boundary values.
- Duplicate và delete/retraction.
- Key skew và partition imbalance.
- Out-of-order event và late data.
- Exception tại từng operator.
- Cancellation và retry.

Kiểm tra invariant thay vì chỉ so một output cố định.

### Metamorphic testing

Nếu luật được kỳ vọng giữ semantics, áp dụng rewrite nhiều lần hoặc theo thứ tự khác nhau rồi so kết quả:

~~~text
G
G1 = rewrite_fusion(G)
G2 = rewrite_identity(G1)
G3 = rewrite_reorder(G2)

assert equivalent(G, G1)
assert equivalent(G, G2)
assert equivalent(G, G3)
~~~

### Test fault injection

Chủ động gây lỗi ở:

- Trước và sau state update.
- Trước và sau sink commit.
- Giữa hai stage đã fusion.
- Trong lúc checkpoint hoặc state migration.
- Khi queue đầy hoặc cancellation xảy ra.

Mục tiêu là phát hiện rewrite làm thay đổi retry scope, duplicate side effect hoặc khả năng phục hồi.

## 12. Java 17: so sánh pipeline gốc và pipeline đã fusion

Ví dụ sau dùng các phép tính thuần: nhân đôi giá trị, lọc giá trị lớn hơn 10 rồi cộng 1. Phiên bản tối ưu thực hiện cùng logic trong một vòng lặp, không tạo stream stage và intermediate list.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

public class GraphRewriteDemo {
    static List<Integer> original(List<Integer> input) {
        return input.stream()
            .map(value -> value * 2)
            .filter(value -> value > 10)
            .map(value -> value + 1)
            .toList();
    }

    static List<Integer> fused(List<Integer> input) {
        List<Integer> output = new ArrayList<>();
        for (int value : input) {
            int doubled = value * 2;
            if (doubled > 10) {
                output.add(doubled + 1);
            }
        }
        return List.copyOf(output);
    }

    public static void main(String[] args) {
        List<Integer> input = IntStream.rangeClosed(1, 20)
            .boxed()
            .toList();

        List<Integer> expected = original(input);
        List<Integer> actual = fused(input);

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Graph rewrite changed output: " + expected + " != " + actual
            );
        }

        System.out.println(actual);
    }
}
~~~

Kết quả:

~~~text
[13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41]
~~~

### Vì sao ví dụ này an toàn?

- Các phép nhân, so sánh và cộng là deterministic với miền input đang dùng.
- Không có side effect trong map/filter.
- Vòng lặp giữ nguyên thứ tự record.
- Mỗi input tạo tối đa một output và filter loại đúng record như graph gốc.
- Không có state hoặc external I/O.

### Khi nào phép fusion trên không còn an toàn?

- Nếu map gửi request hoặc tăng global counter.
- Nếu filter đọc clock hoặc mutable configuration thay đổi giữa các lần gọi.
- Nếu runtime cần retry riêng stage map nhưng fused stage retry cả hai.
- Nếu queue giữa map và filter là boundary backpressure được contract yêu cầu.
- Nếu map có thể throw và stage/error metadata là output quan sát được.

## 13. Đánh giá lợi ích sau rewrite

Một rewrite hợp lệ vẫn cần chứng minh có ích. Đo trước và sau trên cùng workload:

| Metric | Điều cần quan sát |
|---|---|
| Throughput | Số record/giây có tăng không? |
| End-to-end latency | p50, p95, p99 thay đổi ra sao? |
| CPU time | Giảm overhead hay tăng compute? |
| Allocation/GC | Có giảm object trung gian không? |
| Queue depth | Fusion có làm mất buffer hoặc tạo queue mới không? |
| Network/shuffle bytes | Có giảm truyền tải không? |
| Backpressure time | Upstream/downstream có bị nghẽn khác đi không? |
| Error/retry rate | Retry scope có làm tăng tác động lỗi không? |
| State size/checkpoint time | State migration hoặc checkpoint có đắt hơn không? |
| Partition skew | Parallelism có làm mất cân bằng tải không? |

### Tối ưu cục bộ có thể làm hệ thống tổng thể chậm hơn

Fusion có thể giảm overhead nhưng cũng có thể gộp nhiều stage vào một worker, làm giảm parallelism. Fission có thể tăng throughput một stage nhưng tạo shuffle/merge bottleneck. Pushdown có thể giảm byte đọc nhưng làm tăng CPU trên storage node. Mỗi rewrite phải được đánh giá trên toàn pipeline.

### Cost model

Có thể ước lượng:

\[
Cost(G) =
Compute(G) + Network(G) + Queue(G)
 + State(G) + Recovery(G)
\]

Cost model không cần chính xác tuyệt đối. Nó giúp optimizer loại các rewrite rõ ràng bất lợi trước khi benchmark hoặc chạy adaptive optimization.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ so sánh output ở đường thành công | Bỏ sót thay đổi error/retry semantics | Kiểm tra error, side effect và recovery |
| Fusion operator có side effect | Thay đổi số lần thực hiện khi retry | Giữ boundary hoặc dùng idempotency/transaction |
| Eliminate node có audit/metric | Mất thông tin vận hành hoặc nghiệp vụ | Chuyển instrumentation và giữ contract |
| Reorder predicate có thể throw | Exception xuất hiện khác thứ tự | Chỉ reorder pure/total predicate hoặc giữ thứ tự |
| Đẩy filter qua stateful operator | Record tác động lên state khác trước | Chứng minh state transition tương đương |
| Join reorder qua outer join tùy tiện | Thay đổi NULL-extended rows | Áp dụng luật riêng có điều kiện |
| Parallelize stateful node không partition state | Race/lost update | Keyed state, single owner hoặc mergeable state |
| Bỏ sequence khi fission | Output sai thứ tự | Sequence number và bounded reorder buffer |
| Đổi partition key mà không migrate state | State bị chia hoặc mất | Repartition, checkpoint và migration |
| Thay đổi window/checkpoint boundary | Late event hoặc restore sai | Giữ watermark, trigger và state mapping |
| Tối ưu theo metric cục bộ | Bottleneck chuyển sang stage khác | Đo end-to-end và toàn graph |
| Không có rollback | Rewrite lỗi ảnh hưởng production lâu | Version graph, canary và rollback plan |

## 15. Bài tập vận dụng

### Bài 1 — Kiểm tra fusion

Cho graph Map(f) -> Filter(p) -> Map(g). Viết vòng lặp fused tương đương. Liệt kê các điều kiện về purity, ordering, exception và side effect cần có.

### Bài 2 — Reordering predicate

Hai predicate p và q đều lọc được 90% record. p tốn 10 microsecond/record, q tốn 1 microsecond/record. Nếu cả hai thuần và total, nên đánh giá predicate nào trước? Điều gì thay đổi nếu p có thể throw?

### Bài 3 — Common subexpression

Hai nhánh cùng gọi hàm calculateTax(order). Khi nào có thể tính một lần rồi chia sẻ kết quả? Phân tích nếu hàm đọc tax rate từ mutable configuration hoặc ghi audit.

### Bài 4 — Aggregate parallelization

Một stream được chia thành 4 partition để tính average. Vì sao không thể lấy trung bình cộng của bốn partial averages nếu số record mỗi partition khác nhau? Hãy thiết kế mergeable state.

### Bài 5 — Fission và ordering

Input sequence 1..6 được xử lý song song và hoàn thành theo thứ tự 2, 1, 4, 6, 3, 5. Thiết kế cách giữ output order, giới hạn reorder buffer và xử lý khi sequence 3 không bao giờ hoàn thành.

### Bài 6 — Rewrite qua stateful operator

So sánh filter(valid) -> count với count -> filter(valid). Đưa ra input làm hai graph khác kết quả và giải thích vì sao không thể đổi vị trí filter tùy tiện.

### Bài 7 — Checkpoint compatibility

Một graph được fusion hai operator có state thành một operator mới. Hãy xác định state mapping, operator identity, schema version và cách kiểm tra restore từ checkpoint cũ.

### Bài 8 — Differential testing

Thiết kế test so sánh graph gốc và graph tối ưu với duplicate, delete, exception, cancellation, late event và retry. Nêu những phần nào cần so sánh ngoài output values.

### Checklist trước khi áp dụng graph rewrite

- Contract quan sát được gồm value, multiplicity, ordering, error và timing nào?
- Operator có pure, deterministic, total và stateless không?
- Rewrite có đổi số lần gọi hoặc thứ tự gọi operator không?
- Side effect có thể lặp hoặc bị loại bỏ không?
- Queue, backpressure, cancellation và resource boundary có thay đổi không?
- State key, feedback token, window và watermark có được giữ đúng không?
- Fission có cần sequence/reorder buffer hoặc state partitioning không?
- Join/aggregate rewrite có giữ bag semantics và multiplicity không?
- Checkpoint cũ có thể restore hoặc cần migration/version mới không?
- Differential/property/fault-injection tests đã so sánh đầy đủ hành vi chưa?
- Benchmark có đo end-to-end latency, network, queue, state và recovery không?
- Có canary, graph version và rollback nếu rewrite không đạt contract không?

Bảo toàn ngữ nghĩa là điều kiện tiên quyết của tối ưu đồ thị. Fusion, elimination, reordering, aggregation và parallelization chỉ an toàn khi các precondition về purity, state, ordering, error và side effect được thỏa mãn. Mỗi luật rewrite cần nêu rõ điều kiện và hành vi phải giữ, sau đó được kiểm chứng bằng so sánh graph gốc với graph mới trên cả đường thành công lẫn lỗi. Tối ưu tốt là tối ưu giảm chi phí thực thi mà vẫn giữ nguyên contract mà downstream và người dùng đang dựa vào.
