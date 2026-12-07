# Đổi thứ tự phép biến đổi khi thỏa điều kiện

> **Ý chính:** Đổi thứ tự các phép biến đổi trong dataflow có thể giảm lượng dữ liệu, số lần tính toán, network shuffle và state cần giữ. Tuy nhiên, hai đồ thị chỉ tương đương khi việc đổi thứ tự bảo toàn kết quả quan sát được: giá trị đầu ra, multiplicity, thứ tự nếu có ý nghĩa, lỗi, state transition và side effect. Tối ưu đúng bắt đầu từ điều kiện tương đương, sau đó mới dùng thống kê chi phí để chọn thứ tự có lợi.

Bài học thuộc chương **Tối ưu đồ thị** của module **DATAFLOW_PROGRAMMING**. Nội dung liên hệ phép biến đổi đồ thị với pipeline, ghép luồng, lập lịch, xử lý phân tán và cách hiện thực bằng CompletableFuture hoặc Reactive Streams. Trọng tâm là hiểu các quy tắc đại số như filter pushdown, projection pushdown, map/filter reordering, fusion và join reordering; đồng thời nhận diện các giới hạn do state, side effect, thứ tự sự kiện, event time và concurrency.

## 1. Vì sao đổi thứ tự phép biến đổi có ích?

Một pipeline thường gồm nhiều operator nối tiếp nhau. Mỗi operator nhận dữ liệu, thực hiện một phép biến đổi rồi chuyển kết quả sang operator tiếp theo.

Ví dụ:

~~~mermaid
flowchart LR
    S["Source<br/>1,000,000 orders"] --> M["Normalize"]
    M --> F["Filter PAID"]
    F --> E["Enrich customer"]
    E --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

Nếu chỉ 5% đơn hàng có trạng thái PAID, pipeline trên vẫn normalize một triệu record trước khi loại 95% record. Nếu điều kiện PAID có thể kiểm tra trực tiếp từ dữ liệu nguồn và phép normalize không thay đổi trường status, có thể đưa filter lên trước:

~~~mermaid
flowchart LR
    S["Source<br/>1,000,000 orders"] --> F["Filter PAID<br/>50,000 remain"]
    F --> M["Normalize"]
    M --> E["Enrich customer"]
    E --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

Khi đó, các bước normalize và enrich chỉ xử lý phần dữ liệu cần thiết. Lợi ích có thể gồm:

- Giảm số record đi qua các operator phía sau.
- Giảm CPU và allocation.
- Giảm bytes phải serialize và truyền qua network.
- Giảm kích thước queue, buffer và state.
- Giảm số request tới database hoặc service bên ngoài.

Tối ưu này chỉ hợp lệ khi predicate vẫn có cùng ý nghĩa trước và sau phép normalize. Nếu normalize thay đổi status, hoặc filter phụ thuộc vào dữ liệu do enrich tạo ra, đổi thứ tự sẽ làm thay đổi kết quả.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa tính tương đương giữa hai thứ tự operator.
2. Nhận diện điều kiện để đổi thứ tự filter, map, projection và aggregate.
3. Hiểu khi nào có thể fusion operator hoặc đổi thứ tự join.
4. Dùng selectivity, cardinality, row width và cost để chọn kế hoạch tốt.
5. Nhận diện ràng buộc từ side effect, exception, state, ordering và event time.
6. Kiểm chứng tối ưu bằng differential testing, metric và benchmark.

## 2. Tính tương đương là điều kiện đầu tiên

Gọi `G` là graph ban đầu và `G'` là graph sau tối ưu. Một phép đổi thứ tự an toàn cần bảo đảm:

\[
\llbracket G \rrbracket(I) = \llbracket G' \rrbracket(I)
\]

với mọi input `I` nằm trong miền mà hợp đồng của pipeline hỗ trợ.

Trong thực tế, “bằng nhau” cần được định nghĩa rõ. Tùy ứng dụng, có thể phải bảo toàn:

- Giá trị và schema của output.
- Số lần xuất hiện của mỗi record (multiplicity).
- Thứ tự output nếu downstream quan sát thứ tự.
- State sau khi xử lý cùng chuỗi event.
- Lỗi được phát ra và điều kiện khiến lỗi xảy ra.
- Side effect như ghi database, gửi message hoặc gọi API.
- Timestamp, watermark, window assignment và semantics của late event.

Nếu pipeline chỉ là phép tính thuần trên một tập hợp không có thứ tự, điều kiện có thể đơn giản hơn. Nếu pipeline là stream có state, side effect và ordering, điều kiện tương đương phải xét toàn bộ hành vi quan sát được.

### 2.1. Các giả định giúp tối ưu dễ hơn

Những quy tắc đại số thường dựa trên một số giả định:

- Operator là pure function: cùng input luôn cho cùng output.
- Operator không sửa object dùng chung hoặc trạng thái ngoài.
- Predicate/map không phụ thuộc thời điểm thực thi hoặc thứ tự gọi.
- Không có multiplicity bị thay đổi ngoài quy tắc đã nêu.
- Không có ordering contract bị phá vỡ.
- Các giá trị môi trường như clock, random và response bên ngoài đã được cố định hoặc đưa thành input.

Khi một giả định không đúng, phải chứng minh lại quy tắc cho trường hợp cụ thể thay vì áp dụng máy móc.

## 3. Đổi thứ tự hai filter

Hai filter liên tiếp có thể viết:

~~~text
input -> filter(p) -> filter(q) -> output
~~~

Với predicate thuần và không phát sinh lỗi phụ thuộc thứ tự, điều kiện giữ lại một record là `p(x) && q(x)`. Do phép AND có tính giao hoán, có thể đổi:

~~~text
input -> filter(q) -> filter(p) -> output
~~~

Tập record được giữ lại giống nhau. Tuy nhiên, thứ tự đánh giá predicate có thể thay đổi. Nếu một predicate có side effect, đọc clock, gọi service hoặc ném exception trên một số input, hai pipeline có thể quan sát khác nhau.

### 3.1. Chọn filter có chi phí thấp và độ chọn lọc cao

Khi cả hai filter đều pure và total, thứ tự có thể chọn theo chi phí. Một heuristic thường dùng là đưa filter rẻ và loại được nhiều record lên trước.

Gọi:

- `c_p`: chi phí đánh giá predicate p trên một record.
- `s_p`: tỷ lệ record còn lại sau predicate p.
- `c_q`: chi phí predicate q.
- `s_q`: tỷ lệ record còn lại sau q.

Chi phí kỳ vọng cho thứ tự p rồi q gần:

\[
C_{p \rightarrow q} = c_p + s_p c_q
\]

Chi phí cho q rồi p gần:

\[
C_{q \rightarrow p} = c_q + s_q c_p
\]

Ví dụ p tốn 1 đơn vị và chỉ giữ 10% record; q tốn 5 đơn vị và giữ 80%. Đặt p trước giúp phần lớn record không phải chạy predicate q đắt hơn.

Đây là mô hình gần đúng. Nó giả định chi phí và selectivity ổn định, không tính correlation giữa predicate, cache, batching và chi phí lập lịch. Hãy đo trên workload đại diện.

## 4. Đẩy filter qua map

Đây là một quy tắc rất hữu ích nhưng cũng dễ áp dụng sai.

Pipeline ban đầu:

~~~text
input -> map(f) -> filter(q)
~~~

Pipeline sau khi đẩy filter lên trước:

~~~text
input -> filter(p) -> map(f)
~~~

Hai pipeline tương đương khi predicate p trên input được định nghĩa sao cho:

\[
p(x) \iff q(f(x))
\]

Ngoài ra, cần bảo đảm việc bỏ qua phép f với record bị filter không làm mất side effect hoặc lỗi mà pipeline ban đầu có thể quan sát.

### 4.1. Trường hợp có thể đẩy filter

Giả sử `normalize` chỉ chuẩn hóa khoảng trắng trong tên, không thay đổi `status`:

~~~java
orders.stream()
    .map(this::normalize)
    .filter(order -> order.status().equals("PAID"))
    .toList();
~~~

Có thể đổi thành:

~~~java
orders.stream()
    .filter(order -> order.status().equals("PAID"))
    .map(this::normalize)
    .toList();
~~~

Điều kiện là `normalize` không thay đổi status và không có side effect/error cần được thực hiện cho các record bị loại. Khi đó filter trước giúp tránh normalize các record không được giữ.

### 4.2. Trường hợp không thể đẩy filter

Nếu map thay đổi status:

~~~text
map(normalizeStatus) -> filter(status == PAID)
~~~

thì kiểm tra status trước map có thể cho kết quả khác. Ví dụ map chuyển `"paid"` thành `"PAID"`. Record có status ban đầu là "paid" chỉ được giữ sau normalize.

Một cách khác là tính predicate tương đương trên input:

\[
p(x) = q(f(x))
\]

Nhưng chỉ làm được nếu có thể biểu diễn p mà không cần thực hiện toàn bộ f và p giữ đúng semantics.

### 4.3. Filter phụ thuộc vào enrich

Nếu `enrich` lấy hạng khách hàng từ service ngoài và predicate kiểm tra hạng đó, không thể đẩy filter lên trước enrich khi dữ liệu hạng chưa tồn tại. Có thể đẩy một predicate sơ bộ dựa trên field có sẵn, nhưng phải bảo đảm nó không loại nhầm record đáng lẽ được giữ.

## 5. Đẩy projection xuống sớm

Projection chọn một tập field từ record. Ví dụ record đơn hàng có 30 field nhưng downstream chỉ cần `orderId`, `storeId` và `amount`.

Nếu các operator phía sau không dùng field còn lại, có thể projection sớm để giảm kích thước record:

~~~mermaid
flowchart LR
    S["Wide source record"] --> P["Project 3 fields"]
    P --> F["Filter"]
    F --> J["Join"]
    J --> A["Aggregate"]
~~~

Lợi ích đặc biệt rõ khi record đi qua network shuffle, disk spill hoặc state backend. Ít field hơn thường có nghĩa ít bytes serialize, ít memory và ít I/O hơn.

### 5.1. Điều kiện projection pushdown

Chỉ loại field khi chắc chắn nó không được dùng bởi:

- Predicate ở operator phía sau.
- Join key hoặc grouping key.
- Sort/order key.
- Window/timestamp assignment.
- State transition.
- Sink/output contract.
- Error handling, audit hoặc trace cần field đó.

Một query planner có thể đẩy projection xuống source để chỉ đọc các cột cần thiết. Với source connector, điều này có thể giảm I/O ngay từ storage.

### 5.2. Projection và schema evolution

Trong pipeline lâu dài, downstream có thể thêm field mới hoặc schema thay đổi. Projection cần gắn với schema/version rõ ràng. Nếu bỏ field mà một phiên bản consumer vẫn cần, tối ưu có thể làm hỏng tương thích.

## 6. Map fusion và filter fusion

Fusion kết hợp nhiều operator liên tiếp thành một operator lớn hơn để giảm overhead và tránh tạo intermediate collection.

### 6.1. Map fusion

Hai phép map:

~~~text
map(f) -> map(g)
~~~

Có thể hợp thành:

~~~text
map(g composed with f)
~~~

Tức:

\[
g(f(x)) = (g \circ f)(x)
\]

Ví dụ chuyển đơn hàng sang dạng chuẩn rồi lấy amount:

~~~java
orders.stream()
    .map(this::normalize)
    .map(this::toAmount)
    .toList();
~~~

Có thể kết hợp thành một hàm:

~~~java
orders.stream()
    .map(order -> toAmount(normalize(order)))
    .toList();
~~~

Fusion giảm số lần gọi operator và có thể tránh intermediate object. Nhưng nếu cần quan sát metric riêng, retry riêng hoặc checkpoint boundary giữa hai bước, fusion có thể làm thay đổi khả năng vận hành và phục hồi.

### 6.2. Filter fusion

~~~text
filter(p) -> filter(q)
~~~

Có thể kết hợp thành:

~~~text
filter(x -> p(x) && q(x))
~~~

Kết quả giữ lại giống nhau nếu p và q thuần, total và thứ tự đánh giá không có ý nghĩa quan sát được. Trong ngôn ngữ có short-circuit, biểu thức AND vẫn đánh giá p trước q; nếu đổi thành q trước p thì cần bảo đảm cả hai an toàn.

### 6.3. Fusion và operator boundary

Fusion có thể giúp giảm:
- Queue và scheduling overhead.
- Serialization giữa operator cùng process.
- Intermediate collection.
- Số lần dispatch mỗi record.

Nhưng fusion cũng có thể:
- Giảm khả năng scale từng stage độc lập.
- Làm khó quan sát bottleneck ở từng operator.
- Tăng kích thước task và thời gian xử lý không nhường CPU.
- Gộp chung failure scope, retry và checkpoint boundary.
- Khiến một bước chậm giữ tài nguyên của bước khác.

Không phải mọi operator liền nhau đều nên fuse. Runtime có thể giữ boundary tại network exchange, stateful operator hoặc điểm cần isolation.

## 7. Đổi thứ tự filter và aggregate

Filter trước aggregate thường giúp giảm số record phải tổng hợp:

~~~text
filter(status == PAID) -> groupBy(storeId).sum(amount)
~~~

Điều này tương ứng với tổng doanh thu của các đơn đã thanh toán theo cửa hàng.

Nếu aggregate chạy trước filter, hệ thống có thể đã gộp các trạng thái khác nhau vào cùng tổng; sau đó không còn đủ thông tin để loại đơn chưa thanh toán.

### 7.1. Filter trên group result

Một trường hợp khác là lọc sau aggregate:

~~~text
groupBy(storeId).sum(amount) -> filter(total > 1000000)
~~~

Đây là điều kiện trên kết quả group, tương tự HAVING. Không thể đẩy nguyên predicate `total > 1000000` xuống trước aggregate vì mỗi record riêng lẻ không có giá trị total của group.

Có thể đẩy thêm predicate trên input nếu đó là điều kiện cần và đủ để loại toàn bộ group, nhưng phải chứng minh tương đương.

### 7.2. Partial aggregation trước shuffle

Với phép tổng hợp có thể merge, runtime có thể tổng hợp cục bộ trước khi shuffle theo key:

~~~mermaid
flowchart LR
    A["Input partition 0"] --> L0["Local sum by store"]
    B["Input partition 1"] --> L1["Local sum by store"]
    C["Input partition 2"] --> L2["Local sum by store"]
    L0 --> S["Shuffle partial sums"]
    L1 --> S
    L2 --> S
    S --> G["Global merge by store"]
~~~

Ví dụ sum, count, min và max thường có thể chia thành partial aggregate rồi merge. Average phải giữ cả sum và count; không lấy trung bình không trọng số của các average cục bộ.

Với exact distinct count, median hoặc top-K, cần thuật toán/structure có merge semantics phù hợp. Không thể giả định mọi aggregate đều associative.

## 8. Đổi thứ tự join

Trong graph có nhiều join, thứ tự join có thể làm thay đổi kích thước intermediate result rất lớn.

Giả sử có ba nguồn:

- Orders: 10 triệu record.
- Customers: 100 nghìn record.
- Regions: 100 record.

Nếu join Orders với Customers tạo 10 triệu record rồi join Regions, kết quả trung gian có thể lớn. Nếu planner có thể join Customers với Regions trước để tạo bảng nhỏ hơn, sau đó join Orders, chi phí có thể thấp hơn.

~~~mermaid
flowchart TD
    O["Orders<br/>10M"] --> J1["Join"]
    C["Customers<br/>100K"] --> J1
    J1 --> R["Join"]
    G["Regions<br/>100"] --> R
    R --> X["Output"]
~~~

Kế hoạch khác:

~~~mermaid
flowchart TD
    C["Customers<br/>100K"] --> J1["Join"]
    G["Regions<br/>100"] --> J1
    J1 --> R["Small dimension result"]
    O["Orders<br/>10M"] --> J2["Join"]
    R --> J2
    J2 --> X["Output"]
~~~

### 8.1. Khi nào inner join có thể đổi thứ tự?

Với inner equi-join, phép kết hợp thường có tính associativity về kết quả quan hệ nếu:
- Dùng cùng join condition tương ứng.
- Giữ đúng multiplicity của record.
- Null semantics và kiểu dữ liệu được bảo toàn.
- Không có side effect trong biểu thức join.
- Không có limit/order/window chen giữa làm thay đổi tập record.
- Không làm mất field cần thiết cho join tiếp theo.

Join commutativity cũng có thể đúng về tập cặp kết quả khi đổi phía trái/phải và đổi điều kiện tương ứng, nhưng schema/output column order có thể cần ánh xạ lại.

### 8.2. Outer join cần cẩn thận

Left outer join bảo toàn record phía trái ngay cả khi không có match. Đổi thứ tự thành right join hoặc inner join có thể làm thay đổi record null-extended.

Ví dụ:

~~~sql
SELECT *
FROM customers c
LEFT JOIN payments p ON p.customer_id = c.id
WHERE p.status = 'SETTLED';
~~~

Predicate trong WHERE loại các dòng mà payment là NULL, nên hành vi gần với inner join. Nếu đẩy predicate vào ON hoặc đổi join order, cần xem chính xác semantics mong muốn. Không được áp dụng quy tắc inner join cho outer join một cách máy móc.

### 8.3. Cost-based join ordering

Planner thường ước lượng:
- Cardinality của mỗi input.
- Selectivity của join key.
- Kích thước record sau projection.
- Khả năng broadcast một phía nhỏ.
- Network shuffle và skew.
- Memory cần cho hash table hoặc sort.
- State cần giữ cho streaming join.

Ước lượng sai có thể chọn kế hoạch tệ. Dữ liệu thực tế lệch so với statistics, correlation giữa key hoặc hot key có thể khiến intermediate result lớn hơn dự kiến.

## 9. Đổi thứ tự các phép biến đổi độc lập

Hai operator độc lập có thể được chạy song song hoặc đổi thứ tự khi không có dependency dữ liệu và không tạo side effect chung.

Ví dụ hai nhánh cùng đọc một event:

~~~mermaid
flowchart TD
    E["Order event"] --> A["Compute tax"]
    E --> B["Compute shipping"]
    A --> C["Combine result"]
    B --> C
~~~

Tax và shipping có thể tính song song nếu:
- Chỉ đọc input bất biến.
- Không ghi chung state không đồng bộ.
- Kết quả combine không phụ thuộc thứ tự hoàn tất.
- Lỗi một nhánh được xử lý theo hợp đồng rõ.
- Không có tài nguyên dùng chung gây race hoặc giới hạn concurrency.

Nếu một nhánh cập nhật tồn kho và nhánh kia tính giá dựa trên tồn kho mới, chúng không độc lập. Phải giữ dependency hoặc xác định snapshot/version mà mỗi nhánh sử dụng.

## 10. Những phép biến đổi không thể tùy tiện đổi thứ tự

Một số operator có semantics phụ thuộc thứ tự hoặc state:

| Operator | Vì sao nhạy với thứ tự |
| --- | --- |
| **Limit/take/first** | Đổi thứ tự filter hoặc sort có thể đổi record được chọn |
| **Sort/orderBy** | Xác định thứ tự quan sát được |
| **Distinct/deduplicate** | Phụ thuộc key, window và thời hạn giữ state |
| **Window** | Phụ thuộc timestamp, watermark và window assignment |
| **Stateful map** | Mỗi output phụ thuộc state trước đó |
| **Join** | Phụ thuộc loại join, key, multiplicity và thời gian |
| **Side effect** | Thứ tự gọi/ghi có thể quan sát được |
| **Retry** | Có thể lặp thao tác hoặc thay đổi timing |
| **Checkpoint/barrier** | Xác định điểm nhất quán và phục hồi |

Ví dụ:

~~~text
sortBy(timestamp) -> take(10)
~~~

không tương đương với:

~~~text
take(10) -> sortBy(timestamp)
~~~

Pipeline thứ nhất chọn 10 record sớm nhất theo timestamp; pipeline thứ hai chỉ sort 10 record đầu tiên đến.

Tương tự, `distinct` trước window có thể khác `distinct` trong từng window. Cần nêu rõ phạm vi deduplication và retention.

## 11. Side effect, exception và thứ tự đánh giá

Một phép map có thể không thuần nếu nó:
- Ghi log phụ thuộc vào thứ tự.
- Gửi email hoặc publish message.
- Tăng counter dùng chung.
- Đọc clock hoặc random.
- Gọi API có kết quả thay đổi theo thời điểm.
- Sửa object mutable được chia sẻ.

Trong các trường hợp này, đổi thứ tự có thể thay đổi số lần gọi, thứ tự gọi hoặc kết quả ngoài.

Exception cũng là hành vi quan sát được. Nếu `map(f)` có thể ném lỗi, đẩy filter lên trước có thể khiến một số input không còn chạy qua f và do đó không còn phát sinh lỗi đó. Điều này có thể là tối ưu hợp lệ nếu lỗi trên record bị loại không thuộc hợp đồng output; nhưng không hợp lệ nếu hệ thống yêu cầu phát hiện mọi lỗi dữ liệu nguồn.

Cần xác định rõ lỗi nào là một phần của semantics, lỗi nào được phép bỏ qua do record không còn thuộc output.

## 12. Floating-point và phép toán không kết hợp

Các optimizer thường muốn đổi thứ tự phép cộng hoặc chia một aggregate thành nhiều partial aggregate. Điều này an toàn với một số kiểu số nguyên trong miền không tràn, nhưng không luôn đúng với số thực dấu phẩy động.

Ví dụ:

\[
(a+b)+c \ne a+(b+c)
\]

do rounding của floating-point. Khi thay đổi thứ tự merge giữa các partition, tổng có thể lệch ở các chữ số cuối.

Các lưu ý:

- Dùng integer minor units cho tiền nếu miền giá trị cho phép.
- Dùng decimal với precision/scale được định nghĩa nếu cần quy tắc làm tròn thập phân.
- Nếu chấp nhận sai số, xác định tolerance thay vì so sánh bit-for-bit.
- Với phép toán có overflow, xác định rõ semantics wrap, exception hoặc saturation.
- Khi cần kết quả tái lập, dùng thứ tự reduction ổn định hoặc thuật toán cộng bù phù hợp.

Tính kết hợp trên lý thuyết của toán học không tự động đồng nghĩa với tính kết hợp của implementation và kiểu dữ liệu đang dùng.

## 13. Event time, watermark và window trong stream

Trong stream processing, đổi thứ tự operator có thể làm thay đổi thời điểm window phát kết quả và cách phân loại late event.

Ví dụ:

~~~text
assignTimestamp -> watermark -> window -> aggregate
~~~

Nếu di chuyển một operator làm thay đổi timestamp hoặc delay giữa các stage, watermark có thể đến window khác thời điểm. Điều đó ảnh hưởng:
- Khi nào window được emit.
- Event nào được xem là late.
- Allowed lateness và cleanup.
- State retention và checkpoint.
- Số lần sink nhận update/retraction.

Không được đẩy một phép biến đổi qua timestamp assignment hoặc window boundary nếu chưa chứng minh timestamp và watermark semantics giữ nguyên.

Một filter có thể giảm tải trước window, nhưng nếu filter loại bỏ record đang tham gia tạo watermark hoặc nguồn watermark dựa trên dữ liệu sau filter, tiến độ event-time có thể thay đổi. Cần hiểu watermark được tạo ở đâu và runtime có watermark propagation như thế nào.

## 14. Cost-based optimization: chọn thứ tự rẻ hơn

Sau khi xác nhận phép biến đổi hợp lệ, planner mới so sánh chi phí.

Các yếu tố thường xét:

- **Cardinality:** số record vào/ra mỗi operator.
- **Selectivity:** tỷ lệ record còn lại sau filter.
- **Row width:** số bytes trung bình mỗi record.
- **CPU cost:** chi phí tính toán, parse, encode hoặc hash.
- **Network cost:** bytes shuffle, số hop và latency.
- **Memory/state cost:** buffer, hash table, cache và keyed state.
- **I/O cost:** đọc source, disk spill và ghi sink.
- **Parallelism/skew:** khả năng chia tải giữa subtask.
- **Startup/coordination cost:** chi phí tạo task, barrier và scheduling.

Một cost model đơn giản cho pipeline tuyến tính có thể ước lượng:

\[
C \approx \sum_i N_i \times c_i + \sum_j B_j \times n_j
\]

Trong đó `N_i` là số record qua operator i, `c_i` là CPU cost trung bình; `B_j` là số byte qua edge j và `n_j` là hệ số chi phí truyền tải.

Đây chỉ là mô hình khái quát. Production planner cần xét concurrency, overlap I/O, queueing, cache hit, skew, state và độ trễ tail.

### 14.1. Statistics và selectivity

Planner có thể dùng:
- Row count từ source.
- Histogram theo field/key.
- Distinct count.
- Null fraction.
- Average/max row size.
- Historical runtime metrics.
- Sampling từ luồng đang chạy.

Statistics cũ có thể dẫn tới kế hoạch sai. Nếu phân phối dữ liệu thay đổi theo giờ hoặc theo tenant, cần cập nhật thống kê hoặc dùng adaptive optimization có giới hạn.

## 15. Adaptive optimization khi workload thay đổi

Static optimization chọn plan trước khi chạy. Adaptive optimization quan sát runtime rồi thay đổi plan khi thấy cardinality, skew hoặc chi phí khác xa ước lượng.

Ví dụ planner dự đoán một dimension table nhỏ nên broadcast. Nhưng bảng tăng kích thước vượt memory budget; runtime cần chuyển sang partitioned join hoặc dừng và lập kế hoạch lại an toàn.

Khi thay đổi graph đang chạy, cần xem xét:
- Operator nào stateless, operator nào giữ state.
- Có thể drain và checkpoint ở đâu.
- In-flight message được xử lý thế nào.
- Key/partition mapping có thay đổi không.
- Có thể rollback plan mới không.
- Output và side effect có bị lặp không.

Adaptive optimization không có nghĩa đổi topology tùy ý giữa một batch đang chạy. Runtime phải có protocol chuyển đổi và consistency boundary.

## 16. Ví dụ Java: đẩy filter trước phép map đắt

Giả sử chuẩn hóa đơn hàng tốn CPU nhưng không thay đổi trạng thái thanh toán:

~~~java
List<Summary> result = orders.stream()
    .map(this::normalizeOrder)
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary)
    .toList();
~~~

Có thể viết:

~~~java
List<Summary> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(this::normalizeOrder)
    .map(this::toSummary)
    .toList();
~~~

Điều kiện là:
- `normalizeOrder` không thay đổi `status`.
- `normalizeOrder` không có side effect cần chạy trên record bị loại.
- Không yêu cầu quan sát exception từ normalize trên record không PAID.
- Các object đầu vào không bị thay đổi bởi code khác trong lúc stream chạy.

Nếu không bảo đảm các điều kiện này, giữ nguyên thứ tự hoặc tạo một predicate tương đương có chứng minh.

### 16.1. Đổi thứ tự filter theo chi phí

~~~java
List<Order> result = orders.stream()
    .filter(this::isValid)
    .filter(this::isPaid)
    .toList();
~~~

Nếu cả hai predicate thuần và không ném lỗi phụ thuộc thứ tự, có thể chạy predicate rẻ và loại nhiều record trước. Cần đo selectivity thực tế; predicate rẻ nhưng giữ gần như mọi record có thể không nên đứng trước predicate khác có chi phí thấp hơn trên tổng thể.

## 17. Ví dụ Reactor: filter pushdown trong pipeline

~~~java
Flux<Summary> summaries = source
    .filter(this::isStructurallyValid)
    .map(this::normalize)
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary);
~~~

Filter đầu tiên được đặt trước normalize vì nó chỉ dùng field thô và có thể loại record sai cấu trúc trước bước tốn CPU. Filter PAID vẫn nằm sau normalize trong ví dụ này vì giả định normalize có thể chuẩn hóa status.

Nếu xác nhận normalize không thay đổi status, filter PAID cũng có thể được đẩy lên trước normalize:

~~~java
Flux<Summary> summaries = source
    .filter(this::isStructurallyValid)
    .filter(order -> order.status() == Status.PAID)
    .map(this::normalize)
    .map(this::toSummary);
~~~

Trong Reactor, operator order còn có thể ảnh hưởng scheduling, concurrency, buffering và error propagation. Các phép biến đổi thuần thường dễ tối ưu hơn, nhưng vẫn phải kiểm tra các operator như `publishOn`, `subscribeOn`, `flatMap`, `concatMap`, `onErrorResume`, `retryWhen` và `window`.

## 18. Quy trình áp dụng một graph rewrite

1. **Chọn mục tiêu:** giảm CPU, record count, bytes shuffle, state size hay latency?
2. **Mô tả semantics:** input, output, multiplicity, ordering, error và side effect.
3. **Nêu quy tắc tương đương:** viết điều kiện đại số hoặc predicate tương đương.
4. **Kiểm tra giả định:** purity, totality, immutability, key, timestamp và state.
5. **Ước lượng lợi ích:** cardinality, selectivity, row width, network và CPU.
6. **Tạo plan mới:** chỉ đổi những operator liên quan.
7. **Differential test:** chạy graph cũ và graph mới trên cùng input.
8. **Benchmark:** so throughput, p50/p95/p99, CPU, memory, network và state.
9. **Canary:** triển khai trên một phần workload nếu hệ thống hỗ trợ.
10. **Giữ khả năng rollback:** lưu plan version và metric trước/sau.

Mỗi rewrite nên có tên, điều kiện áp dụng và lý do bị từ chối. Điều này giúp planner/debugger giải thích vì sao một phép tối ưu được hoặc không được thực hiện.

## 19. Kiểm thử tính tương đương

Nên kiểm thử nhiều lớp:

### 19.1. Differential testing

Chạy graph ban đầu và graph đã tối ưu trên cùng input, so sánh output theo đúng semantics:
- Nếu output là set, so sánh tập.
- Nếu output là multiset, so sánh cả multiplicity.
- Nếu output có ordering contract, so sánh sequence.
- Nếu có state, so sánh state cuối và event/output trung gian cần thiết.
- Nếu side effect, dùng test sink ghi nhận command và thứ tự quan sát được.

### 19.2. Property-based testing

Sinh input ngẫu nhiên gồm:
- Null, empty, duplicate và giá trị biên.
- Key phân phối đều và key nóng.
- Timestamp lệch thứ tự và late event.
- Record lớn/nhỏ.
- Giá trị số gần overflow hoặc precision boundary.
- Predicate true/false theo nhiều tỷ lệ.

Kiểm tra graph gốc và graph rewrite cho cùng kết quả trên toàn bộ input được sinh.

### 19.3. Benchmark và quan sát

Không chỉ đo thời gian tổng. Cần đo:
- Records/s trước và sau mỗi operator.
- CPU time và allocation.
- Bytes shuffle và serialization time.
- Queue depth/backpressure.
- State size/checkpoint duration.
- Latency p50/p95/p99.
- Error, retry và dropped-record rate.

Một rewrite có thể tăng throughput trung bình nhưng làm p99 xấu hơn do batch lớn hoặc skew. Hãy đánh giá theo SLA của hệ thống.

## 20. Bài thực hành: tối ưu pipeline đơn hàng

Một pipeline hiện tại:

~~~mermaid
flowchart LR
    S["Source<br/>2M orders"] --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> F["Filter PAID"]
    F --> P["Project fields"]
    P --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

Thông tin workload:

- Chỉ 8% đơn hàng có status PAID.
- Normalize không thay đổi status nhưng có chi phí CPU đáng kể.
- Enrich gọi customer service và tốn network.
- Aggregate cần region và amount.
- Sink chỉ cần region, totalAmount và orderCount.
- Có một số event đến trễ; timestamp do source cung cấp.
- Enrich có thể lỗi transient; source hỗ trợ replay.

Hãy trả lời:

1. Filter PAID có thể chuyển lên trước Normalize không? Nêu các điều kiện.
2. Có thể đẩy filter lên trước Enrich không? Cần biết điều gì về predicate và enrichment?
3. Projection có thể đặt ở đâu để giảm network bytes mà vẫn giữ đủ field?
4. Có thể local pre-aggregate trước shuffle theo region không? Điều kiện merge?
5. Có thể fuse Normalize và một phép map tiếp theo không? Những boundary nào nên giữ?
6. Có thể đổi thứ tự filter và window không? Phân tích event time, watermark và late event.
7. Làm thế nào chứng minh graph mới tương đương và đo lợi ích?

<details>
<summary>Gợi ý lời giải</summary>

Filter PAID có thể đẩy lên trước Normalize vì Normalize không thay đổi status, với điều kiện nó thuần và không cần phát side effect/lỗi cho record bị loại. Có thể đẩy filter trước Enrich nếu predicate chỉ dùng field có sẵn trước Enrich và việc bỏ enrichment cho record bị loại không vi phạm hợp đồng. Nếu predicate dùng tier/region/customer attribute do service tạo ra, phải giữ filter sau Enrich hoặc xây predicate tương đương.

Projection nên loại field không dùng sau khi đã hoàn tất các predicate, join key và timestamp assignment cần thiết; trước shuffle là vị trí có thể giảm network bytes. Local pre-aggregation theo region phù hợp nếu aggregate có thể merge; giữ sum và count để tính average nếu cần. Fusion map chỉ khi pure và không cần boundary cho checkpoint, metrics hoặc isolation.

Filter và window chỉ đổi thứ tự khi window assignment, watermark progress và late-data semantics không đổi; cần kiểm thử event đến lệch thứ tự và boundary. Chạy differential test trên cùng input, so output/multiplicity/order/state, sau đó benchmark CPU, network, state, latency và error rate.

</details>

### Câu hỏi tự kiểm tra

1. **Khi nào hai graph tương đương?** Khi chúng bảo toàn mọi hành vi được hợp đồng xem là quan sát được.
2. **Điều kiện đẩy filter qua map là gì?** Predicate trước map phải tương đương với predicate sau map: p(x) khi và chỉ khi q(f(x)).
3. **Vì sao projection pushdown hữu ích?** Giảm row width, serialization, network và memory.
4. **Khi nào có thể fusion hai map?** Khi composition giữ cùng semantics và không cần boundary riêng cho state, lỗi hoặc vận hành.
5. **Vì sao outer join khó reorder hơn inner join?** Vì outer join giữ unmatched row và tạo giá trị NULL mở rộng.
6. **Có thể luôn reorder aggregate không?** Không; phép tổng hợp phải có quy tắc merge đúng và kiểu số phải giữ semantics.
7. **Vì sao đổi filter/window cần cẩn thận?** Có thể thay đổi watermark, late event, window emission và state cleanup.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Graph rewrite** | Biến đổi cấu trúc graph mà vẫn giữ semantics theo điều kiện |
| **Observational equivalence** | Hai graph không thể phân biệt qua các hành vi được phép quan sát |
| **Predicate pushdown** | Đưa filter gần source để loại record sớm |
| **Projection pushdown** | Chỉ đọc/giữ các field cần thiết |
| **Map fusion** | Kết hợp nhiều phép map thành một composition |
| **Filter fusion** | Kết hợp nhiều predicate filter |
| **Selectivity** | Tỷ lệ record còn lại sau một phép lọc |
| **Cardinality** | Số record hoặc số phần tử ước lượng |
| **Cost-based optimization** | Chọn plan theo chi phí ước lượng |
| **Join reordering** | Thay đổi thứ tự join để giảm intermediate result |
| **Partial aggregation** | Tổng hợp cục bộ rồi merge kết quả |
| **Purity** | Tính chất không có side effect và cùng input cho cùng output |
| **Total function** | Hàm có kết quả xác định cho mọi input thuộc miền khai báo |
| **Multiplicity** | Số lần một record/value xuất hiện trong output |
| **Adaptive optimization** | Điều chỉnh plan dựa trên thống kê runtime |

## 22. Kết luận

Đổi thứ tự phép biến đổi là một công cụ tối ưu mạnh vì nó có thể loại dữ liệu sớm, giảm row width, giảm shuffle, kết hợp operator và thu nhỏ intermediate result. Filter pushdown, projection pushdown, map/filter fusion, partial aggregation và join reordering đều có thể cải thiện hiệu năng khi các điều kiện tương đương được thỏa mãn.

Không có quy tắc nào được áp dụng chỉ dựa trên tên operator. Phải xét purity, exception, side effect, multiplicity, ordering, state, join type, timestamp và watermark. Sau khi chứng minh rewrite giữ semantics, hãy dùng statistics và cost model để chọn thứ tự có lợi; cuối cùng kiểm chứng bằng differential test, benchmark và metric theo từng operator.
