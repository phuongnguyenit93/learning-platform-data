# Vì sao một đặc tả tương đương vẫn có thể tạo kế hoạch khác?

Trong lập trình khai báo, người viết mô tả kết quả hoặc các ràng buộc cần thỏa mãn; executor quyết định cách thực hiện. Vì thế, cùng một ý định logic có thể được triển khai bằng nhiều kế hoạch vật lý khác nhau. Một truy vấn có thể dùng index scan hoặc sequential scan, hash join hoặc nested-loop join; một pipeline có thể chạy tuần tự hoặc song song; một constraint solver có thể chọn thứ tự biến khác nhau; một reconciler có thể áp dụng các thay đổi theo thứ tự khác nhau.

Điều này không tự động có nghĩa hệ thống sai. Nếu các kế hoạch giữ nguyên hợp đồng quan sát được, khác biệt chỉ nằm ở cách thực hiện và chi phí. Tuy nhiên, “hai đặc tả tương đương” cần được định nghĩa cẩn thận: tương đương về tập kết quả, thứ tự, lỗi, tác dụng phụ, độ chính xác số học hay trạng thái cuối cùng? Một số phép biến đổi chỉ giữ một phần các thuộc tính đó.

Kế hoạch có thể khác vì optimizer nhìn thấy thống kê, tham số, index, partition, tài nguyên, phiên bản engine hoặc trạng thái runtime khác nhau. Hiểu những yếu tố này giúp phân biệt một thay đổi plan hợp lệ với regression hiệu năng hoặc thay đổi semantics ngoài ý muốn.

## 1. Đặc tả khai báo không cố định thuật toán thực thi

Ví dụ một yêu cầu truy vấn:

```sql
SELECT c.customer_id, SUM(o.total) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= DATE '2026-01-01'
GROUP BY c.customer_id;
```

Đặc tả nói rằng hệ thống cần doanh thu đã thanh toán theo khách hàng từ một thời điểm. Nó không chỉ định phải đọc bảng nào trước, dùng index nào, chọn thuật toán join nào hay phân phối phép tổng hợp ra sao.

Với cùng đặc tả, executor có thể chọn:

- Đọc `orders` bằng sequential scan hoặc index range scan.
- Lọc đơn hàng trước khi join hoặc kết hợp filter trong scan.
- Dùng hash join, merge join hoặc nested-loop join.
- Aggregate trước một phần ở worker rồi merge, hoặc aggregate sau join.
- Chạy một phần plan song song hoặc tuần tự.

Đây là một lợi ích của khai báo: người viết tập trung vào kết quả và constraint, còn engine có thể thích nghi với dữ liệu và môi trường. Đổi lại, không thể giả định source code luôn ánh xạ tới cùng một thuật toán vật lý.

## 2. Phân biệt ba loại tương đương

Trước khi so sánh plan, cần nói rõ điều gì phải giống nhau.

| Loại tương đương | Điều phải được giữ | Ví dụ |
|---|---|---|
| Syntactic equivalence | Cùng cấu trúc hoặc cùng cách viết sau chuẩn hóa | Hai biểu thức có AST chuẩn hóa giống nhau |
| Logical/denotational equivalence | Cùng ý nghĩa theo semantics của ngôn ngữ | Hai query trả cùng multiset hàng trên mọi input hợp lệ |
| Observational equivalence | Caller quan sát được cùng hành vi theo hợp đồng | Kết quả, ordering được cam kết, lỗi và effect được giữ |

Hai SQL query có thể khác cú pháp nhưng tương đương về multiset kết quả. Hai plan vật lý có thể khác operator nhưng vẫn thực hiện cùng logical plan. Ngược lại, hai query nhìn gần giống nhau có thể khác kết quả vì `NULL`, duplicate, outer join hoặc `LIMIT`.

### 2.1. Tương đương phụ thuộc vào miền input

Hai biểu thức có thể tương đương chỉ khi một số điều kiện được bảo đảm. Ví dụ loại một join có thể đúng nếu foreign key được enforce và khóa phía được join là unique. Nếu dữ liệu thực tế tình cờ không có orphan row nhưng database không enforce constraint, phép loại join chưa được chứng minh cho mọi trạng thái hợp lệ.

Hãy ghi rõ điều kiện tiền đề của phép rewrite: constraint, nullability, uniqueness, type range, function purity hoặc ordering guarantee.

### 2.2. Tương đương chính xác và tương đương xấp xỉ

Một số hệ thống cho phép approximate query, approximate aggregate hoặc solver trả nghiệm bất kỳ thỏa constraint. Khi đó hợp đồng có thể cho phép sai số hoặc nhiều kết quả hợp lệ. Phải phân biệt rõ tolerance được khai báo với sai khác ngoài hợp đồng; không gọi một phép tính approximate là exact equivalence.

## 3. Logical plan và physical plan

Logical plan biểu diễn ý nghĩa các phép toán độc lập với cách triển khai. Physical plan chọn operator và tài nguyên cụ thể.

```mermaid
flowchart TD
    A[Declarative specification] --> B[Parse and validate]
    B --> C[Logical plan]
    C --> D[Logical rewrites]
    D --> E[Cost-based optimizer]
    E --> F[Physical plan]
    F --> G[Executor]
    G --> H[Result]
```

Ví dụ logical plan:

```text
Aggregate(customer_id, SUM(total))
  Join(customers.customer_id = orders.customer_id)
    Scan(customers)
    Filter(status = 'PAID')
      Scan(orders)
```

Một physical plan có thể dùng hash join với sequential scan; plan khác dùng nested loop với index lookup. Cả hai có thể thực hiện cùng logical plan.

### 3.1. Logical rewrite và physical choice khác nhau

Logical rewrite thay đổi cấu trúc biểu diễn nhưng phải giữ semantics, ví dụ đẩy filter xuống gần scan hoặc gộp hai filter. Physical choice chọn cách thực hiện một logical operator, ví dụ hash aggregate hay sort-based aggregate.

Một optimizer thường xen kẽ hai loại bước: rewrite làm thay đổi không gian plan, rồi cost model đánh giá các ứng viên vật lý.

### 3.2. Một logical plan có nhiều physical implementation

`Join(A, B)` không chỉ có một cách chạy. Nếu A nhỏ, nested loop có thể tốt; nếu hai phía lớn, hash join có thể phù hợp; nếu dữ liệu đã được sắp xếp theo join key, merge join có thể giảm công việc. Executor chọn theo đặc điểm dữ liệu và tài nguyên.

## 4. Cost-based optimization: chọn kế hoạch theo chi phí ước lượng

Cost-based optimizer tạo hoặc khảo sát một số plan ứng viên, ước lượng chi phí rồi chọn plan có cost thấp theo mô hình của engine.

Cost có thể kết hợp:

- Số page hoặc byte cần đọc.
- Số hàng qua mỗi operator.
- CPU cho predicate, hash, sort và aggregate.
- Random I/O so với sequential I/O.
- Network transfer giữa node.
- Memory cần giữ hash table hoặc sort buffer.
- Chi phí spill ra disk.
- Parallel startup và coordination overhead.
- Chi phí mở connection hoặc gọi remote service.

Các con số cost thường là đơn vị nội bộ tương đối, không phải cam kết trực tiếp về milliseconds. Hai plan có cost 100 và 120 không nhất thiết chạy trong thời gian tương ứng 100 ms và 120 ms.

### 4.1. Vì sao cùng query lại chọn plan khác?

Cost model có thể nhận input khác nhau dù SQL text không đổi:

- Table lớn lên hoặc phân bố dữ liệu thay đổi.
- Statistics được refresh hoặc trở nên stale.
- Index mới được tạo hoặc index cũ bị xóa.
- Cấu hình memory, parallelism hoặc I/O thay đổi.
- Engine version thay đổi cost model hoặc thuật toán search.
- Parameter value khác làm selectivity khác.
- Cache nóng/lạnh hoặc workload đồng thời khác.

Optimizer có thể chọn plan khác vì nó đang tối ưu một bài toán chi phí khác.

## 5. Cardinality estimation: dự đoán số hàng trung gian

Cardinality là số hàng mà một operator dự kiến tạo ra. Ước lượng cardinality ảnh hưởng mạnh tới lựa chọn join, aggregate và scan.

Giả sử bảng `orders` có 10 triệu hàng. Optimizer ước lượng predicate `status = 'PAID'` giữ lại 5%:

\[
10{,}000{,}000 \times 0.05 = 500{,}000\text{ hàng}
\]

Nếu tỷ lệ thực tế là 70%, output là 7 triệu hàng. Sai số lớn có thể khiến optimizer chọn nested loop hoặc memory allocation không phù hợp.

### 5.1. Statistics hỗ trợ ước lượng

Engine có thể dùng:

- Tổng số hàng và số page.
- Distinct value count.
- Null fraction.
- Histogram và most-common values.
- Correlation giữa giá trị và thứ tự vật lý.
- Statistics theo partition.
- Extended statistics cho một số quan hệ giữa nhiều cột.

Statistics không phải dữ liệu đầy đủ. Histogram có thể không mô tả đúng skew hoặc tương quan phức tạp giữa cột.

### 5.2. Correlation giữa các predicate

Nếu `country = 'VN'` và `currency = 'VND'` thường xuất hiện cùng nhau, giả định độc lập giữa hai cột có thể ước lượng sai số hàng. Engine có thể nhân selectivity của từng predicate như thể chúng độc lập, dù thực tế tương quan mạnh.

Extended statistics hoặc histogram đa chiều có thể cải thiện estimate, nhưng không loại bỏ mọi sai số.

### 5.3. Estimate sai không được làm kết quả sai

Cardinality estimate là thông tin để chọn plan. Nó không phải chứng minh rằng các hàng ngoài estimate không tồn tại. Nếu estimate sai, query đúng vẫn phải trả đủ kết quả; chỉ plan có thể kém hiệu quả.

## 6. Join order và không gian tìm kiếm

Với nhiều bảng, số cách kết hợp join tăng rất nhanh. Optimizer cần chọn thứ tự join và thuật toán phù hợp.

Ví dụ ba bảng:

```sql
SELECT ...
FROM orders o
JOIN customers c ON c.id = o.customer_id
JOIN regions r ON r.id = c.region_id
WHERE r.code = 'SOUTH';
```

Một plan có thể join `orders` với `customers` trước rồi join `regions`. Plan khác lọc `regions` theo `code`, join với `customers` để thu tập khách hàng nhỏ, rồi mới join `orders`.

### 6.1. Commutativity và associativity có điều kiện

Inner join quan hệ thường có tính giao hoán và kết hợp theo bag semantics khi điều kiện và null behavior phù hợp. Điều này mở ra nhiều thứ tự join tương đương.

Outer join, lateral/correlated operation, volatile expression và side effect có thể hạn chế hoặc ngăn đổi thứ tự. Không được áp dụng luật đại số của inner join cho mọi loại join.

### 6.2. Exhaustive search và heuristic

Với query nhỏ, optimizer có thể khảo sát nhiều join order. Với query lớn, không gian tìm kiếm quá lớn; engine dùng dynamic programming có giới hạn, greedy search, genetic algorithm hoặc heuristic khác.

Hai phiên bản optimizer có thể khảo sát tập ứng viên khác nhau hoặc dừng ở thời điểm khác, dẫn tới physical plan khác dù đặc tả không đổi.

### 6.3. Tie-breaking và tính ổn định

Nếu hai plan có cost gần bằng nhau, engine có thể chọn theo tie-break nội bộ, thứ tự duyệt ứng viên hoặc trạng thái runtime. Thay đổi nhỏ trong phiên bản engine có thể làm plan đổi mà không có thay đổi rõ rệt trong query.

## 7. Scan strategy: sequential, index và bitmap

Một nguồn dữ liệu có thể được đọc theo nhiều cách:

| Strategy | Phù hợp khi | Trade-off |
|---|---|---|
| Sequential/table scan | Đọc phần lớn bảng hoặc dữ liệu lưu liên tục | Có thể đọc nhiều page không cần thiết |
| Index scan | Predicate chọn lọc cao và index phù hợp | Random I/O có thể đắt khi phải lấy nhiều hàng |
| Bitmap index/heap scan | Kết hợp nhiều điều kiện hoặc đọc tập hàng trung bình | Cần xây bitmap và truy cập heap |
| Partition scan | Chỉ một số partition liên quan | Cần metadata và predicate cho phép pruning |

Index tồn tại không có nghĩa optimizer luôn nên dùng. Nếu predicate giữ lại phần lớn bảng, sequential scan có thể rẻ hơn nhiều lần lookup ngẫu nhiên.

### 7.1. Selectivity và điểm hòa vốn

Selectivity là tỷ lệ hàng được giữ sau predicate. Khi selectivity thấp, index thường hấp dẫn; khi selectivity cao, table scan có thể tốt hơn. Điểm hòa vốn phụ thuộc kích thước hàng, clustering, storage, cache và engine.

### 7.2. Index coverage

Nếu index chứa đủ các cột cần cho output và predicate, engine có thể dùng index-only/covering scan trong một số điều kiện. Nếu phải quay lại table cho từng hàng, lợi ích có thể giảm.

## 8. Join algorithm: hash, merge và nested loop

Các thuật toán join khác nhau về chi phí và điều kiện sử dụng.

### 8.1. Nested-loop join

Với mỗi hàng bên ngoài, engine tìm hàng phù hợp ở bên trong. Nó có thể hiệu quả khi outer side rất nhỏ và inner side có index tốt. Nếu outer side lớn và inner lookup tốn kém, tổng số lần tìm có thể rất cao.

### 8.2. Hash join

Engine xây hash table từ một phía rồi dò phía còn lại. Nó thường phù hợp với equi-join khi một phía đủ nhỏ để giữ hash table trong memory. Nếu memory thiếu, có thể partition/spill ra disk và chi phí tăng.

### 8.3. Merge join

Hai phía được đọc theo thứ tự join key rồi merge. Nếu dữ liệu đã có thứ tự phù hợp, merge join có thể tránh sort; nếu chưa, chi phí sort có thể lớn.

### 8.4. Cùng kết quả, khác tài nguyên

Ba thuật toán có thể trả cùng kết quả cho cùng điều kiện join, nhưng khác CPU, I/O, memory và latency. Khi dữ liệu hoặc index thay đổi, lựa chọn tối ưu cũng có thể đổi.

## 9. Aggregate, sort và materialization

Một phép aggregate có thể dùng hash aggregation hoặc sort-based aggregation. Một query cần `ORDER BY` có thể sort toàn bộ dữ liệu hoặc dùng top-N nếu chỉ cần một phần đầu. CTE/subquery có thể được inline hoặc materialize tùy engine và semantics.

| Operator choice | Điều kiện có thể thuận lợi | Chi phí cần xem |
|---|---|---|
| Hash aggregate | Số nhóm vừa phải, memory đủ | Hash table, spill, skew |
| Sort aggregate | Input đã sắp xếp hoặc sort có thể tái sử dụng | Sort cost, memory, disk spill |
| Full sort | Cần toàn bộ kết quả theo thứ tự | O(n log n) so sánh theo mô hình thông thường |
| Top-N | Chỉ cần một số lượng nhỏ kết quả đầu | Heap/selection và tie semantics |
| Materialize | Kết quả trung gian được dùng nhiều lần hoặc cần ranh giới | Memory/disk, thời gian ghi và đọc lại |
| Inline | Có thể tối ưu xuyên qua query boundary | Có thể lặp tính toán nếu dùng nhiều lần |

Không có operator luôn tốt hơn. Optimizer cần ước lượng số nhóm, kích thước dữ liệu, khả năng spill và số lần dùng lại.

## 10. Parameter sensitivity và bind values

Hai lần chạy cùng SQL text nhưng parameter khác nhau có thể cần plan khác.

Ví dụ:

```sql
SELECT *
FROM orders
WHERE customer_id = $1;
```

Nếu `$1` là khách hàng có 3 đơn, index lookup có thể tốt. Nếu `$1` là khách hàng có 40% tổng số đơn, scan theo vùng dữ liệu lớn có thể tốt hơn.

### 10.1. Generic plan và custom plan

Một số engine có thể chọn plan chung cho prepared statement hoặc tạo plan dựa trên parameter cụ thể. Generic plan giảm chi phí planning và có thể tái sử dụng; custom plan có thể phù hợp hơn với parameter có phân bố lệch.

Lựa chọn phụ thuộc engine, cấu hình và lịch sử thực thi. Không nên giả định prepared statement luôn dùng một plan cố định hoặc luôn tối ưu theo parameter hiện tại.

### 10.2. Parameter sniffing/peeking

Một số engine quan sát giá trị parameter khi compile để ước lượng selectivity. Nếu plan được cache rồi dùng cho parameter có phân bố rất khác, plan có thể kém hiệu quả. Đây là một dạng parameter-sensitive plan problem.

### 10.3. Không nhúng literal tùy tiện để ép plan

Thay parameter bằng literal có thể làm optimizer nhìn thấy giá trị cụ thể, nhưng cũng ảnh hưởng plan cache, security và parse overhead. Dùng parameter binding để tránh injection; chỉ điều chỉnh chiến lược plan khi đã đo và hiểu trade-off.

## 11. Schema, index và constraint làm thay đổi không gian plan

Plan phụ thuộc cấu trúc vật lý và metadata:

- Index mới mở ra access path khác.
- Partitioning tạo khả năng partition pruning.
- Unique constraint chứng minh cardinality tối đa của join.
- Foreign key được enforce có thể hỗ trợ join elimination trong trường hợp phù hợp.
- Nullability ảnh hưởng outer join và predicate reasoning.
- Columnar storage hoặc clustering làm thay đổi chi phí đọc.
- Materialized view có thể trở thành nguồn thay thế nếu engine hỗ trợ rewrite.

Khi schema migration thêm index hoặc thay constraint, plan có thể đổi ngay cả khi query text không đổi. Đây thường là thay đổi có chủ đích, nhưng vẫn cần đo workload thực tế.

## 12. Statistics, data skew và cập nhật dữ liệu

Dữ liệu không phân bố đồng đều. Một `status` có thể có giá trị `PAID` chiếm 95% và các trạng thái khác chỉ chiếm phần nhỏ. Một `customer_id` có thể sở hữu phần lớn đơn hàng trong khi đa số khách hàng chỉ có vài đơn.

Nếu statistics chỉ dùng trung bình, optimizer có thể đánh giá sai các giá trị phổ biến hoặc hiếm.

### 12.1. Histograms và most-common values

Histogram mô tả phân bố theo khoảng; most-common-value statistics mô tả các giá trị nổi bật. Chúng giúp estimate tốt hơn cho một số predicate, nhưng có giới hạn về số bucket và dữ liệu tương quan.

### 12.2. Partition statistics

Phân bố giữa partition có thể khác nhau. Global statistics có thể che giấu một partition nóng hoặc một vùng dữ liệu đặc biệt. Engine cần statistics phù hợp với cách pruning và scan.

### 12.3. Khi nào cần refresh statistics?

Sau bulk load, delete/update lớn, thay đổi phân bố hoặc partition maintenance, hãy cân nhắc cập nhật statistics theo cơ chế của DBMS. Không refresh liên tục một cách mù quáng; cần theo dõi độ lệch giữa estimated rows và actual rows.

## 13. Runtime conditions và adaptive execution

Một số executor có thể điều chỉnh plan khi đã quan sát được dữ liệu thực tế.

Ví dụ:

- Chuyển join strategy khi build side lớn hơn ước lượng.
- Dynamic partition pruning khi join key chỉ biết lúc runtime.
- Điều chỉnh số worker hoặc batch size.
- Chọn nhánh thực thi dựa trên cardinality thực tế.
- Re-optimize một phần plan sau khi stage trước hoàn tất.

```mermaid
flowchart TD
    A[Initial plan] --> B[Execute first stage]
    B --> C[Observe actual rows and resource use]
    C --> D{Estimate still valid?}
    D -->|Yes| E[Continue current plan]
    D -->|No| F[Adapt remaining plan]
    F --> G[Continue execution]
    E --> G
```

Adaptive execution có thể làm physical plan cuối khác plan ban đầu. Đây là hành vi dự kiến nếu engine công bố capability đó và bảo đảm semantics.

### 13.1. Adaptive plan không phải lúc nào cũng nhanh hơn

Việc thu thập runtime metrics và đổi plan cũng có overhead. Nếu thay đổi xảy ra quá muộn hoặc thông tin quan sát không đại diện cho phần dữ liệu còn lại, adaptive strategy có thể không cải thiện latency.

### 13.2. Cần quan sát initial và final plan

Khi chẩn đoán, hãy phân biệt plan optimizer dự kiến ban đầu với plan thực tế sau adaptive decisions. Chỉ xem initial plan có thể bỏ qua operator đã được thay thế khi chạy.

## 14. Parallelism và phân phối công việc

Một plan có thể chạy tuần tự trên một worker hoặc phân tán qua nhiều worker. Số worker được chọn phụ thuộc:

- Kích thước dữ liệu và số partition.
- CPU và memory sẵn có.
- Workload đồng thời.
- Chi phí serialize và network exchange.
- Operator có thể parallelize hay không.
- Ordering và effect contract.

Parallelism cao có thể giảm wall-clock time nhưng tăng coordination, memory và contention. Với query nhỏ, overhead khởi động worker có thể lớn hơn lợi ích.

### 14.1. Parallel plan có thể thay đổi thứ tự kết quả

Nếu không có `ORDER BY`, SQL không bảo đảm thứ tự hàng. Parallel scan hoặc exchange có thể làm thứ tự quan sát khác giữa các lần chạy. Nếu cần ordering, phải khai báo rõ và dùng tie-breaker khi cần kết quả ổn định.

### 14.2. Parallel aggregate và floating point

Partial aggregate rồi merge có thể cộng các số floating-point theo thứ tự khác với tuần tự. Do phép cộng floating-point không có tính kết hợp chính xác, kết quả có thể khác ở bit thấp. Với tiền tệ hoặc kết quả cần exactness, chọn kiểu số và reduction semantics phù hợp.

## 15. Kết quả không có thứ tự và các trường hợp dễ hiểu nhầm là plan bug

SQL trả về một bag/multiset hàng; không có thứ tự xác định nếu không có `ORDER BY` ở query block thích hợp.

Ví dụ:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
LIMIT 10;
```

Hai lần chạy có thể trả 10 hàng khác nhau vì engine được tự do chọn bất kỳ 10 hàng phù hợp khi không có ordering. Điều đó không nhất thiết là plan sai.

Nếu yêu cầu 10 đơn mới nhất:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

Tie-breaker `order_id` giúp thứ tự xác định nếu `order_id` unique. Chỉ `ORDER BY created_at` vẫn có thể để các hàng trùng timestamp đổi thứ tự.

## 16. Các phép rewrite có thể không còn tương đương khi có NULL hoặc duplicate

Optimizer phải tôn trọng semantics cụ thể của ngôn ngữ.

### 16.1. SQL bag semantics

SQL thường giữ duplicate trừ khi có `DISTINCT`. Một rewrite thay `UNION ALL` bằng `UNION`, hoặc thêm distinct không cần thiết, có thể làm mất duplicate và đổi kết quả.

### 16.2. Three-valued logic

Điều kiện với `NULL` có thể cho `UNKNOWN`. Các phép biến đổi boolean phải dùng truth table ba giá trị, không áp dụng luật hai giá trị một cách máy móc.

### 16.3. Outer join

Di chuyển predicate từ `WHERE` sang `ON` hoặc ngược lại có thể làm thay đổi hàng được giữ lại. Join elimination cần constraint được enforce và điều kiện nullability rõ.

Ví dụ, hai truy vấn sau không tương đương:

```sql
-- Chỉ giữ customer có ít nhất một paid order.
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';

-- Giữ mọi customer; cột order là NULL nếu không có paid order.
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

Ở truy vấn đầu, hàng không có order được mở rộng thành `NULL` rồi bị `WHERE o.status = 'PAID'` loại bỏ. Ở truy vấn thứ hai, điều kiện giới hạn match của phía phải, nên customer không có paid order vẫn được giữ. Optimizer chỉ được chuyển predicate khi chứng minh được hai dạng có cùng semantics trong ngữ cảnh cụ thể.

### 16.4. Volatile và effectful function

`random()`, clock function, sequence access hoặc UDF có side effect có thể thay đổi kết quả theo số lần và thứ tự đánh giá. Optimizer cần biết volatility/effect category trước khi inline, fold, duplicate hoặc loại lời gọi.

## 17. Thứ tự đánh giá và lỗi quan sát được

Hai biểu thức có thể cho cùng kết quả khi không lỗi nhưng khác hành vi khi một biểu thức ném exception.

Ví dụ:

```text
denominator != 0 and (100 / denominator) > 2
```

Nếu DSL bảo đảm short-circuit trái sang phải, phép chia không được đánh giá khi denominator bằng 0. Nếu optimizer đổi thứ tự hai vế mà không chứng minh an toàn, chương trình có thể bắt đầu ném lỗi.

Với SQL, thứ tự đánh giá biểu thức không phải lúc nào cũng được bảo đảm chỉ vì điều kiện được viết từ trái sang phải. Không nên dựa vào predicate order để bảo vệ một phép cast hoặc phép chia có thể lỗi; hãy dùng construct an toàn theo dialect hoặc dữ liệu đã được xác thực.

## 18. Plan cache và plan stability

Engine có thể cache execution plan để tránh planning lặp. Plan cache giúp giảm CPU planning nhưng cũng có thể khiến plan không còn phù hợp khi dữ liệu, statistics, schema hoặc parameter distribution thay đổi.

### 18.1. Invalidation plan cache

Plan có thể bị invalidated khi:

- Schema hoặc dependency thay đổi.
- Index bị drop hoặc thay đổi.
- Statistics được cập nhật.
- Function hoặc extension được thay thế.
- Engine phát hiện cached plan không còn hợp lệ.

Chi tiết phụ thuộc DBMS. Không nên giả định mọi thay đổi đều tự động invalidation ngay hoặc cùng cách.

### 18.2. Plan stability không phải mục tiêu tuyệt đối

Giữ nguyên plan có thể hữu ích cho workload nhạy cảm, nhưng plan cũ có thể trở nên kém hiệu quả khi dữ liệu lớn lên. Mục tiêu chính là giữ semantics và đáp ứng performance objective, không phải cố định mọi operator bất kể hoàn cảnh.

### 18.3. Plan baseline và hint

Một số hệ thống cho phép lưu baseline, profile hoặc hint để hướng optimizer. Đây là công cụ điều hành có rủi ro: hint có thể trở nên lỗi thời sau schema/data change, hoặc khóa plan không còn phù hợp. Chỉ dùng sau khi đo, ghi rõ lý do và có cơ chế rà soát.

## 19. Khác biệt plan giữa các engine và phiên bản

Cùng một SQL hoặc DSL có thể được thực thi bởi engine khác nhau. Chúng có thể khác:

- Feature và operator được hỗ trợ.
- Cost model và statistics format.
- Quy tắc rewrite và join enumeration.
- Index access method.
- Null, collation, timezone hoặc numeric semantics.
- Parallelism, vectorization và distributed exchange.
- Runtime adaptation và plan cache.

Ngay cả cùng engine, nâng version có thể thay đổi optimizer. Vì thế, portability không có nghĩa mọi engine tạo cùng physical plan; nó có nghĩa chúng đáp ứng cùng language contract và semantics trong phạm vi đã cam kết.

### 19.1. SQL dialect và compatibility

Hai DBMS có thể chấp nhận cùng một phần SQL nhưng khác cách triển khai hoặc một số semantics. Kiểm tra syntax compatibility thôi chưa đủ; cần test null, ordering, decimal, timezone, isolation và function behavior.

### 19.2. Versioned execution profile

Có thể ghi lại engine version, capability profile, planner settings và schema revision cùng plan fingerprint để biết plan được tạo trong điều kiện nào.

## 20. Java Stream: cùng pipeline, execution strategy khác

Java Stream cho phép cùng một pipeline chạy tuần tự hoặc song song:

```java
long sequential = orders.stream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalInCents)
    .sum();

long parallel = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalInCents)
    .sum();
```

Với phép tính số nguyên không overflow và các function thuần, hai pipeline có thể cho cùng tổng. Nhưng parallel execution có thể có overhead và thứ tự xử lý khác. Nếu lambda sửa shared mutable state, dựa vào thứ tự side effect hoặc không thread-safe, kết quả có thể sai.

Một pipeline khai báo không đảm bảo strategy chạy giống nhau giữa stream sequential, parallel hoặc implementation khác. Cần tuân thủ contract về statelessness, non-interference và associativity của reduction.

## 21. Logic engine và constraint solver: cùng bài toán, khác chiến lược tìm kiếm

### 21.1. Logic/rule engine

Một tập rule có thể được đánh giá theo forward chaining, backward chaining, agenda strategy hoặc incremental evaluation. Nếu semantics xác định tập fact cuối cùng nhưng không quy định thứ tự firing, các engine có thể tạo chuỗi thực thi khác nhau.

Nếu rule có side effect hoặc kết quả phụ thuộc thứ tự firing, cần xác định rõ execution semantics hoặc yêu cầu rule thuần/idempotent. Không thể giả định mọi chiến lược rule evaluation đều tương đương trong presence of effects.

### 21.2. Constraint solver

Một tập constraint có thể được giải bằng variable ordering, propagation strategy, branching heuristic và search algorithm khác nhau. Các solver có thể tìm nghiệm khác nhau nhưng đều thỏa constraint. Nếu có objective, nghiệm phải đáp ứng mục tiêu tối ưu theo semantics và tolerance đã công bố.

Nếu nhiều nghiệm cùng tối ưu, solver có thể trả nghiệm khác giữa các lần chạy trừ khi có tie-break hoặc deterministic mode. Timeout/`UNKNOWN` không được diễn giải thành `UNSAT`.

### 21.3. Desired-state reconciler

Hai reconciler có thể áp dụng resource theo thứ tự khác nhau nhưng hội tụ về cùng desired state nếu dependency và idempotency được mô hình hóa đúng. Nếu resource phụ thuộc nhau, thứ tự hoặc readiness condition vẫn quan trọng. Cùng manifest không đảm bảo cùng sequence API call hoặc cùng thời điểm hội tụ.

## 22. Đọc và so sánh execution plan

Khi plan thay đổi, hãy so sánh có cấu trúc thay vì chỉ nhìn một dòng operator.

Thông tin nên thu thập:

- Query/specification fingerprint.
- Engine version và capability profile.
- Schema/index/partition revision.
- Statistics timestamp hoặc digest.
- Parameter class hoặc giá trị đã được che theo chính sách.
- Planner configuration và parallelism.
- Estimated rows/cost ở mỗi node.
- Actual rows, loops, buffers, bytes và timing nếu có.
- Initial plan và final/adaptive plan.

### 22.1. Estimated rows so với actual rows

Chênh lệch lớn ở một node thường là dấu hiệu cardinality estimate sai. Hãy tìm node đầu tiên có estimate lệch đáng kể; sai số ở node sớm có thể lan sang join order và memory estimate phía sau.

### 22.2. Plan fingerprint

Plan fingerprint có thể chuẩn hóa cấu trúc operator để nhận diện thay đổi. Fingerprint nên bỏ thông tin không ổn định như địa chỉ bộ nhớ hoặc thời gian chạy, nhưng giữ các yếu tố quan trọng như scan type, join order, predicate placement và distribution exchange.

Không nên coi hai fingerprint khác nhau là regression tự động. Cần kết hợp actual metrics và correctness.

## 23. Explain và Analyze: biết công cụ đang làm gì

Trong nhiều DBMS, `EXPLAIN` hiển thị plan ước lượng mà không thực hiện query. `EXPLAIN ANALYZE` thực thi query để thu số hàng và thời gian thực tế; cú pháp và khả năng khác nhau theo engine.

Với PostgreSQL, ví dụ:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT customer_id, COUNT(*)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

`ANALYZE` thực sự chạy statement. Với DML, nó có thể thay đổi dữ liệu. Nếu cần thử DML, hãy dùng môi trường an toàn và transaction có thể rollback, đồng thời nhớ một số effect ngoài transaction hoặc sequence không nhất thiết được hoàn tác. Không chạy analyze trên workload production nhạy cảm mà chưa đánh giá tải và tác dụng phụ.

## 24. Điều tra plan regression có phương pháp

Khi query đột nhiên chậm, đừng bắt đầu bằng việc thêm hint. Trước tiên xác định điều kiện đã đổi.

Một quy trình điều tra:

1. Xác nhận query text/specification và parameter class có giống trước không.
2. So sánh engine version, schema, index và partition.
3. Kiểm tra thời điểm cập nhật statistics và data distribution.
4. Lấy estimated plan và actual plan trong môi trường phù hợp.
5. Tìm node đầu tiên có cardinality estimate sai lớn.
6. Kiểm tra scan, join order, join algorithm, sort, spill và parallelism.
7. Đối chiếu cache state, concurrency, memory và network.
8. Xác minh semantics và output trước khi thay đổi query hoặc hint.
9. Thử refresh statistics, thêm index hoặc điều chỉnh query trên workload đại diện.
10. Ghi lại baseline và theo dõi sau khi triển khai.

### 24.1. Phân biệt planning regression và runtime regression

Planning regression là optimizer chọn plan khác hoặc tốn nhiều thời gian planning hơn. Runtime regression có thể xảy ra dù plan giống nhau vì I/O, lock, cache, network hoặc workload thay đổi. Cần đo cả planning time và execution time.

### 24.2. Đừng so sánh trên snapshot khác nhau

Nếu dữ liệu thay đổi giữa hai lần benchmark, output và plan có thể khác vì cardinality hoặc phân bố khác. Dùng snapshot hoặc dataset cố định để so sánh optimizer; sau đó kiểm tra thêm workload gần production.

## 25. Plan reproducibility và kết quả reproducibility

Hai khái niệm này khác nhau:

- **Plan reproducibility:** cùng input/configuration tạo cùng hoặc tương đương physical plan.
- **Result reproducibility:** cùng specification và cùng snapshot/context tạo cùng kết quả theo semantics.

Result reproducibility thường quan trọng hơn. Plan có thể khác nhưng kết quả vẫn đúng. Ngược lại, plan giống nhau không bảo đảm kết quả giống nếu dữ liệu, parameter, clock, random seed hoặc external state khác.

Để tăng khả năng tái lập, có thể lưu:

- Source specification và revision.
- Parameter values hoặc parameter class đã bảo vệ.
- Snapshot/transaction timestamp hoặc dataset digest.
- Engine version và capability profile.
- Schema và statistics revision.
- Planner settings và plan fingerprint.
- Random seed/clock injection nếu semantics có yếu tố không xác định.

Không phải hệ thống nào cũng cần pin physical plan. Với workload cần audit, có thể lưu plan thực tế và context thay vì buộc engine chạy mãi cùng một plan.

## 26. Hints, plan forcing và giới hạn của chúng

Hint có thể hướng optimizer dùng index, join order hoặc parallelism cụ thể. Plan baseline có thể giữ một plan đã được đánh giá. Chúng hữu ích khi optimizer có vấn đề đã được xác định, nhưng có thể tạo technical debt.

Trước khi dùng hint:

- Chứng minh plan hiện tại là vấn đề qua actual metrics.
- Xác định nguyên nhân: statistics, schema, cost model hay parameter sensitivity.
- Kiểm tra hint có làm mất khả năng thích nghi với dữ liệu mới không.
- Đặt phạm vi và thời hạn rà soát.
- Theo dõi khi engine/schema/data thay đổi.
- Có cách rollback nếu hint làm workload khác chậm hơn.

Không nên dùng hint để sửa semantics hoặc che một query thiếu ordering/constraint. Hint điều khiển cách thực hiện, không thay thế hợp đồng logic.

## 27. Kiểm thử tính đúng khi plan thay đổi

Một engine khai báo nên được kiểm thử với nhiều physical strategy nếu có thể cấu hình.

| Test | Điều cần xác minh |
|---|---|
| Equivalent rewrite | Các query rewrite cho cùng kết quả theo semantics |
| Multiple physical plans | Scan/join/aggregate strategy khác nhau vẫn đúng |
| Parameter classes | Giá trị hiếm/phổ biến không làm sai kết quả |
| Statistics changes | Refresh statistics có thể đổi plan nhưng không đổi kết quả |
| Schema/index migration | Plan mới vẫn đáp ứng contract |
| Parallel vs sequential | Kết quả và effect phù hợp với execution contract |
| NULL/duplicate/outer join | Các biên semantics không bị rewrite sai |
| Volatile/effectful function | Số lần và thứ tự gọi không bị đổi ngoài hợp đồng |
| Adaptive execution | Initial/final plan khác nhau vẫn giữ semantics |
| Cross-engine | Executor khác nhau đáp ứng portability profile |
| Solver alternative | Nghiệm khác nhau vẫn thỏa constraint/objective |
| Reconciler ordering | Các thứ tự apply hợp lệ đều hội tụ và idempotent |

### 27.1. Differential testing

Chạy cùng đặc tả trên hai executor hoặc hai plan strategy rồi so sánh kết quả. So sánh phải tính đến semantics: bag equality hay ordered equality, decimal precision, null, timezone và tolerance nếu là approximate result.

### 27.2. Metamorphic testing

Thay đổi cách viết nhưng giữ ý nghĩa đã chứng minh, ví dụ đổi thứ tự hai predicate thuần hoặc thay query bằng logical equivalent. Kiểm tra output không đổi. Không dùng phép rewrite chưa chứng minh cho outer join, volatile function hoặc side effect.

## 28. Checklist giải thích vì sao plan khác

1. Hai đặc tả có tương đương theo cùng một language contract không?
2. Có khác biệt về bag/ordering, `NULL`, duplicate hoặc precision không?
3. Logical plan có giống nhau hay optimizer đã rewrite khác?
4. Physical operator nào thay đổi: scan, join, aggregate, sort hay exchange?
5. Cardinality estimate và actual rows khác nhau ở đâu?
6. Statistics, histogram hoặc data skew có thay đổi không?
7. Parameter values hoặc generic/custom plan có khác không?
8. Index, partition, constraint hoặc schema revision có đổi không?
9. Engine version, cost model hoặc capability profile có khác không?
10. Memory, parallelism, cache, I/O hoặc concurrency có thay đổi không?
11. Có adaptive execution làm final plan khác initial plan không?
12. Có effect, volatile function hoặc exception khiến rewrite không an toàn không?
13. Kết quả có ordering/tie-breaker đủ xác định không?
14. Plan khác có làm output hoặc effect vi phạm contract không?
15. Đã so sánh actual metrics trên cùng snapshot/workload chưa?
16. Có cần refresh statistics, thay index, sửa query hay dùng hint có thời hạn không?
17. Đã lưu engine/configuration/plan fingerprint để tái điều tra chưa?

Một đặc tả tương đương có thể tạo kế hoạch khác vì executor tối ưu theo dữ liệu, tham số, thống kê, schema, tài nguyên và phiên bản hiện tại. Logical equivalence xác định điều gì phải giữ; cost-based và adaptive optimization chọn cách thực hiện; plan vật lý cho biết engine đã chọn gì. Muốn đánh giá đúng một thay đổi, hãy xác minh semantics trước, sau đó so sánh plan và actual metrics trên cùng workload. Mục tiêu là cho phép engine thay đổi chiến lược khi hoàn cảnh đổi mà vẫn giữ kết quả, ordering, lỗi và tác dụng phụ theo đúng hợp đồng đã cam kết.
