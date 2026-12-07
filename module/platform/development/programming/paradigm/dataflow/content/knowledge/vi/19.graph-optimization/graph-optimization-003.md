# Đẩy phép lọc và chọn trường về gần nguồn

Một pipeline dataflow thường đọc dữ liệu từ nguồn, giải mã bản ghi, lọc các bản ghi không cần thiết, chọn những trường phục vụ phép tính rồi mới chuyển dữ liệu qua mạng hoặc sang operator tiếp theo. Nếu filter và projection nằm quá xa nguồn, hệ thống phải đọc, giải mã, lưu buffer và truyền nhiều dữ liệu hơn mức cần thiết. **Predicate pushdown** đưa điều kiện lọc về phía nguồn; **projection pushdown** yêu cầu nguồn chỉ trả các trường cần dùng.

Hai phép tối ưu này giảm lượng dữ liệu đi qua pipeline, giảm network traffic, memory pressure và CPU dành cho các operator phía sau. Khi nguồn có partition pruning, index, statistics hoặc columnar storage, chúng còn có thể giảm cả lượng dữ liệu vật lý phải đọc. Tuy nhiên, đẩy phép toán xuống nguồn chỉ đúng khi nguồn thực hiện cùng semantics với pipeline và connector thực sự hỗ trợ phép toán đó.

Bài thuộc chương **Tối ưu đồ thị** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích predicate/projection pushdown, cách optimizer biến đổi logical plan, khả năng của source connector, residual filter, phụ thuộc trường qua biểu thức, giới hạn ngữ nghĩa ở join/aggregate/limit/window, cost/selectivity, dữ liệu columnar và streaming. Ví dụ Java 17 xây logical plan nhỏ và đẩy filter cùng projection vào scan khi source hỗ trợ.

## 1. Vì sao cần đưa phép toán về gần nguồn?

Giả sử source có 10 triệu event. Mỗi record sau deserialize chiếm khoảng 1.200 byte, nhưng downstream chỉ cần 2 trường và chỉ giữ lại 8% event.

Nếu pipeline đọc tất cả record rồi truyền nguyên bản ghi qua mạng:
- Dữ liệu chuyển tiếp xấp xỉ 12 GB.
- 9,2 triệu record bị loại ở operator phía sau.
- CPU, buffer và network đã được dùng cho dữ liệu không đóng góp vào kết quả.

Nếu source có thể lọc trước khi gửi và chỉ trả các trường cần thiết, lượng dữ liệu chuyển tiếp có thể giảm đáng kể. Giả sử hai trường được chọn có tổng kích thước trung bình 96 byte, dữ liệu downstream nhận xấp xỉ:

\[
10{,}000{,}000 \times 0.08 \times 96
= 76{,}800{,}000 \text{ bytes}
\]

Tức khoảng 76,8 MB, thấp hơn nhiều so với 12 GB trong ví dụ. Đây là phép tính minh họa cho bytes được chuyển tiếp; lượng I/O vật lý giảm bao nhiêu còn phụ thuộc định dạng lưu trữ, index, partition metadata và khả năng lọc tại source.

~~~mermaid
flowchart LR
    subgraph Before["Trước tối ưu"]
      A["Source: 10 triệu record<br/>1.200 B/record"] --> B["Deserialize toàn bộ"]
      B --> C["Filter: giữ 8%"]
      C --> D["Project: giữ 2 trường"]
      D --> E["Downstream"]
    end
    subgraph After["Sau tối ưu"]
      F["Source scan"] --> G["Filter tại source<br/>giữ 8%"]
      G --> H["Project tại source<br/>2 trường"]
      H --> I["Downstream"]
    end
~~~

Mục tiêu không phải luôn đẩy mọi operator xuống source. Mục tiêu là đưa những phép toán **có thể thực hiện tương đương và có lợi** về gần nơi dữ liệu được đọc nhất.

## 2. Predicate pushdown là gì?

Predicate là biểu thức Boolean dùng để quyết định một record có được giữ lại hay không. Predicate pushdown đưa biểu thức này vào source scan hoặc connector để nguồn loại bỏ record trước khi chuyển nó cho phần còn lại của graph.

Ví dụ logical plan ban đầu:

~~~sql
SELECT event_id, tenant_id
FROM events
WHERE event_type = 'click'
  AND tenant_id = 'tenant-7';
~~~

Một plan chưa tối ưu có thể là:

~~~mermaid
flowchart TD
    S["Scan events: đọc mọi cột, mọi record"]
    F["Filter event_type='click' AND tenant_id='tenant-7'"]
    P["Project event_id, tenant_id"]
    N["Network / downstream"]
    S --> F --> P --> N
~~~

Sau pushdown:

~~~mermaid
flowchart TD
    S["Source scan"]
    F["Pushed predicate<br/>event_type='click' AND tenant_id='tenant-7'"]
    P["Pushed projection<br/>event_id, tenant_id"]
    N["Network / downstream"]
    S --> F --> P --> N
~~~

Predicate được gửi trong scan request. Connector hoặc storage engine áp dụng điều kiện và chỉ trả các row phù hợp.

### 2.1. Những dạng predicate thường có thể pushdown

Tùy source, các biểu thức sau thường có cơ hội được hỗ trợ:
- So sánh cột với literal: `status = 'active'`.
- So sánh số: `amount >= 100`.
- Khoảng giá trị: `created_at >= t1 AND created_at < t2`.
- `IS NULL` hoặc `IS NOT NULL`.
- `IN (...)` với tập giá trị có giới hạn.
- Một số phép Boolean `AND`, `OR`, `NOT`.
- Prefix/range condition phù hợp với index hoặc partition key.

Một connector có thể hỗ trợ `=`, nhưng không hỗ trợ regex, UDF hoặc mọi kiểu cast. Optimizer phải hỏi capability thay vì giả định mọi predicate đều push được.

### 2.2. Filter pushdown không nhất thiết giảm storage scan

Nếu file Parquet có row-group statistics, predicate có thể loại cả row group mà không đọc toàn bộ page. Nếu source là database có index, query planner có thể chọn index scan. Nếu source là Kafka và connector lọc trong consumer, broker vẫn phải truyền message tới consumer; lợi ích chủ yếu nằm ở deserialize, operator và network nội bộ phía sau.

Cần phân biệt:
- **Source-side filtering:** connector hoặc hệ lưu trữ áp dụng điều kiện.
- **Partition pruning:** bỏ partition không thể chứa row phù hợp.
- **Row-group/page pruning:** bỏ vùng dữ liệu nhờ statistics.
- **Executor-side filtering:** consumer đọc record rồi mới loại; đây chưa phải pushdown thực sự xuống source.

## 3. Projection pushdown là gì?

Projection là phép chọn trường hoặc tính biểu thức từ một tập trường đầu vào. Projection pushdown yêu cầu source chỉ đọc/trả các cột mà downstream cần.

Ví dụ query chỉ dùng `event_id`, `tenant_id` và `event_type`, trong khi schema có thêm `payload`, `debug_blob`, `headers`, `raw_json`:

~~~sql
SELECT event_id, tenant_id
FROM events
WHERE event_type = 'click';
~~~

Source không nhất thiết phải giải mã hoặc truyền `debug_blob` và `raw_json` nếu định dạng/connector hỗ trợ đọc cột chọn lọc.

### 3.1. Cột cần giữ không chỉ là cột đầu ra

Optimizer phải phân tích toàn bộ dependency của downstream. Một cột có thể không xuất hiện trong output cuối nhưng vẫn cần để:
- Đánh giá residual filter ở executor.
- Thực hiện join key.
- Tính group key hoặc aggregate.
- Sắp xếp hoặc phân trang.
- Tính event-time window và watermark.
- Deduplicate theo business key.
- Kiểm tra version, partition hoặc routing.
- Thực hiện biểu thức map/derive.
- Ghi log lỗi hoặc dead-letter theo contract.

Ví dụ, nếu source không hỗ trợ filter `event_type = 'click'`, filter vẫn chạy ở executor. Khi đó `event_type` phải được giữ trong projection dù output cuối không trả trường này.

### 3.2. Required-column analysis

Optimizer thường đi ngược từ output tới source:
1. Lấy các trường được output yêu cầu.
2. Tìm dependency của biểu thức project.
3. Bổ sung trường dùng trong residual filter.
4. Bổ sung join/group/order/window keys.
5. Tiếp tục ánh xạ dependency qua các operator.
6. Gửi tập trường tối thiểu mà source có thể trả.

Đây là phân tích backward dataflow: từ nơi tiêu thụ dữ liệu truy ngược về nơi tạo dữ liệu.

## 4. Kết hợp predicate và projection pushdown

Hai phép tối ưu thường được áp dụng cùng nhau. Predicate quyết định **row nào** được giữ; projection quyết định **field nào** được giữ.

Ví dụ:
- Source có 20 cột.
- Filter cần `event_type` và `tenant_id`.
- Output cần `event_id` và `tenant_id`.
- Source hỗ trợ filter trên `event_type`, `tenant_id` và hỗ trợ projection.

Connector có thể đánh giá `event_type` và `tenant_id` nội bộ, nhưng chỉ trả `event_id` và `tenant_id` cho executor. Trường `event_type` không cần xuất hiện ở downstream nếu filter đã được thực hiện hoàn toàn tại source.

Nếu connector chỉ hỗ trợ một phần predicate, phần còn lại trở thành residual filter và các cột liên quan phải được trả về.

| Thành phần | Source hỗ trợ đầy đủ | Source chỉ hỗ trợ một phần |
| --- | --- | --- |
| Predicate | Gửi toàn bộ predicate xuống scan | Push phần hỗ trợ, giữ residual filter |
| Projection | Chỉ trả output columns | Trả output columns cộng residual-filter columns |
| Correctness | Source semantics phải tương đương | Executor tiếp tục áp dụng residual condition |
| Plan | Scan có pushed filters và selected columns | Scan có pushed subset, Filter còn lại ở executor |

## 5. Logical plan và physical plan

Optimizer thường làm việc trên logical plan trước khi chọn physical execution.

- **Logical plan** mô tả ý nghĩa: Scan, Filter, Project, Join, Aggregate.
- **Physical plan** mô tả cách thực thi: index scan, columnar scan, vectorized filter, hash join, network exchange.
- **Source pushdown request** là phần predicate/projection được connector chấp nhận.

Ví dụ:

~~~text
Logical:
Project[event_id, tenant_id]
  Filter[event_type = 'click']
    Scan[events, columns = all]

Optimized logical:
Project[event_id, tenant_id]
  Scan[events,
       pushedFilter = event_type = 'click',
       columns = {event_id, tenant_id}]

Physical:
ColumnarSourceScan(
  predicate = event_type = 'click',
  readColumns = {event_id, tenant_id}
)
~~~

Một source có thể nhận predicate nhưng physical engine vẫn chọn full scan vì table nhỏ hoặc selectivity thấp. Pushdown làm điều kiện có sẵn tại source; cost-based planner quyết định cách source thực thi nó.

## 6. Connector capabilities và residual filter

Không phải nguồn nào cũng hỗ trợ cùng tập phép toán. Connector nên công bố khả năng rõ ràng.

Ví dụ capability:
- Hỗ trợ filter trên các cột cụ thể.
- Hỗ trợ toán tử `=`, `<`, `<=`, `IN`, `IS NULL`.
- Hỗ trợ Boolean `AND`/`OR`.
- Hỗ trợ projection.
- Hỗ trợ cast hoặc function cụ thể.
- Hỗ trợ limit/top-N.
- Hỗ trợ aggregate pushdown.
- Hỗ trợ predicate trên partition key.

### 6.1. Push toàn bộ hay push một phần?

Giả sử predicate:

~~~sql
status = 'active'
AND normalize(email) = 'user@example.com'
~~~

Connector hỗ trợ so sánh `status`, nhưng không hỗ trợ hàm `normalize`. Optimizer có thể:
1. Push `status = 'active'`.
2. Giữ `normalize(email) = ...` làm residual filter.
3. Yêu cầu source trả thêm `email`.
4. Executor đánh giá phần residual sau khi nhận row.

Nếu bỏ residual condition chỉ vì một phần predicate đã push, kết quả sẽ chứa row không hợp lệ. Nếu push một predicate không tương đương, kết quả có thể thiếu row.

### 6.2. Không pushdown cũng là một quyết định hợp lệ

Giữ filter ở executor khi:
- Connector không công bố capability.
- Predicate có UDF không thể serialize.
- Source semantics khác semantics của runtime.
- Chi phí gửi predicate hoặc gọi remote query lớn hơn lợi ích.
- Predicate phụ thuộc state chỉ có sau operator.
- Cần giữ thứ tự hoặc side effect cụ thể.

Optimizer phải bảo toàn correctness trước, sau đó mới tối ưu performance.

## 7. Tính tương đương ngữ nghĩa trước khi pushdown

Predicate pushdown là phép biến đổi chương trình. Nó chỉ hợp lệ khi kết quả quan sát được trước và sau biến đổi tương đương theo contract.

### 7.1. Null và three-valued logic

SQL dùng ba giá trị logic: TRUE, FALSE và UNKNOWN. Điều kiện `column = 10` trên NULL cho UNKNOWN; row không được giữ bởi WHERE.

Nếu source dùng null semantics khác, ví dụ coi NULL như 0 hoặc empty string, pushdown có thể thay đổi tập row. Optimizer cần biết semantics của connector và kiểu dữ liệu.

### 7.2. Cast, overflow và precision

Các hệ thống có thể khác nhau về:
- Cast chuỗi sang số.
- Làm tròn decimal.
- Tràn integer.
- So sánh timestamp và timezone.
- Collation/case sensitivity của string.
- NaN và floating-point comparisons.

Ví dụ `amount > 10.0` có thể khác khi một bên dùng decimal chính xác còn bên kia chuyển sang binary floating point. Không pushdown nếu không chứng minh được phép so sánh tương đương hoặc nếu connector hỗ trợ mode tương thích rõ ràng.

### 7.3. Hàm không xác định và side effect

Các hàm như random, current time hoặc UDF có side effect không nên được di chuyển tùy tiện. Nếu filter dùng `random() < 0.1`, việc đánh giá tại source và executor có thể tạo tập row khác nhau. Nếu hàm gửi audit event, việc pushdown còn có thể thay đổi số lần side effect.

Thông thường chỉ push deterministic, side-effect-free predicates mà optimizer có thể serialize và source đánh giá theo semantics tương đương.

### 7.4. Error behavior

Một cast có thể ném lỗi ở executor nhưng source lại trả NULL, hoặc ngược lại. Pushdown có thể thay đổi record nào gây lỗi, thời điểm lỗi và cách pipeline dead-letter. Nếu error behavior thuộc contract nghiệp vụ, phải giữ vị trí đánh giá hoặc dùng mode tương thích.

## 8. Các ranh giới operator cần thận trọng

Một số phép toán không cho phép đẩy filter qua một cách tùy tiện.

### 8.1. Project và alias

Với:

~~~sql
SELECT amount * tax_rate AS tax
FROM invoices
WHERE tax > 100;
~~~

Predicate trên alias `tax` cần được ánh xạ về biểu thức `amount * tax_rate > 100`. Chỉ push nếu source hỗ trợ biểu thức đó và phép biến đổi giữ nguyên null, precision, overflow và error semantics.

### 8.2. Limit và Top-N

Với `LIMIT 10`, filter trước limit và filter sau limit có thể trả kết quả khác nhau. Nếu source lấy 10 row đầu rồi executor lọc, có thể còn 3 row; nếu filter trước rồi lấy 10 row, có thể trả 10 row. Thứ tự operator phải được giữ đúng.

### 8.3. Sort

Filter có thể được đẩy qua sort trong một số trường hợp vì loại bỏ row trước sort không làm thay đổi thứ tự tương đối của các row còn lại. Nhưng khi kết hợp limit/top-N, phân trang hoặc nondeterministic tie-breaking, cần phân tích riêng.

### 8.4. Aggregate và Group By

Filter trên cột đầu vào có thể push trước aggregate nếu nó mang nghĩa WHERE. Filter trên kết quả aggregate là HAVING và không thể biến thành WHERE một cách tổng quát.

~~~sql
SELECT tenant_id, COUNT(*)
FROM events
WHERE event_type = 'click'
GROUP BY tenant_id
HAVING COUNT(*) > 100;
~~~

`event_type = 'click'` có thể push xuống scan. `COUNT(*) > 100` phụ thuộc kết quả group nên vẫn là filter sau aggregate, trừ khi source hỗ trợ aggregate/HAVING pushdown tương đương.

### 8.5. Join

Với inner join, filter chỉ tham chiếu cột của một phía thường có thể đẩy về phía đó. Với outer join, filter ở WHERE có thể loại row NULL-extended và làm thay đổi outer join thành inner-like behavior. Đẩy filter qua outer join cần chứng minh điều kiện và vị trí filter vẫn tương đương.

### 8.6. Window và event time

Filter có thể ảnh hưởng tập event được đưa vào window. Nếu predicate loại bỏ event-time field hoặc event cần thiết cho watermark/timer, pipeline có thể đóng window khác thời điểm hoặc tạo kết quả sai.

Giữ các trường event time, partition key và metadata cần cho watermark. Chỉ đẩy filter trước window khi semantics của event-time, late event và allowed lateness vẫn được bảo toàn.

## 9. Cost, selectivity và thứ tự filter

Một predicate pushdown có thể giảm dữ liệu downstream, nhưng không phải lúc nào cũng giảm tổng chi phí.

Các yếu tố cần xem:
- Selectivity: tỷ lệ row còn lại sau filter.
- Predicate evaluation cost: chi phí tính điều kiện.
- Source scan cost: đọc file, index hoặc partition.
- Network transfer cost.
- Decode/deserialize cost.
- Remote query latency và request overhead.
- Cache locality và khả năng vectorization.
- Số lần source phải gọi hoặc mở cursor.

Selectivity thường được biểu diễn:

\[
selectivity = \frac{rows\_after\_filter}{rows\_before\_filter}
\]

Selectivity càng nhỏ, filter càng loại nhiều row. Nhưng một predicate phức tạp có thể tốn CPU hơn lượng network tiết kiệm được, đặc biệt nếu source phải gọi remote UDF cho từng row.

### 9.1. Chọn thứ tự điều kiện

Trong executor, điều kiện rẻ và có selectivity cao thường nên được đánh giá sớm để giảm số row đi qua điều kiện đắt hơn. Tuy nhiên, không được đổi thứ tự các biểu thức có side effect hoặc có thể ném lỗi nếu thứ tự lỗi là một phần contract.

Nếu source có index trên `tenant_id`, predicate tenant có thể giảm scan mạnh hơn predicate `event_type`. Cost model nên dựa trên statistics và physical source capabilities, không chỉ số lượng điều kiện.

### 9.2. Ước lượng lợi ích

Có thể ước lượng:

~~~text
benefit =
    downstreamBytesSaved
  + downstreamCpuSaved
  + networkCostSaved
  - sourcePredicateCost
  - remoteCallOverhead
~~~

Đây là mô hình khái niệm. Planner thực tế cần đơn vị cost thống nhất hoặc trọng số theo workload.

## 10. Ví dụ thực tế: lọc click event và chỉ lấy trường cần thiết

Giả sử event source có schema:

| Cột | Vai trò |
| --- | --- |
| `event_id` | ID event cần output |
| `tenant_id` | Filter và output |
| `event_type` | Filter |
| `event_time` | Dùng cho window |
| `payload` | Không cần cho phép tính này |
| `debug_blob` | Không cần |
| `raw_json` | Không cần |

Yêu cầu: đếm số click event theo tenant trong từng phút.

Một plan hợp lý:
1. Source filter `event_type = 'click'` nếu connector hỗ trợ.
2. Source chỉ trả `tenant_id`, `event_time` và `event_id` nếu downstream cần event identity.
3. Executor đưa record vào tumbling window theo `event_time`.
4. Aggregate theo tenant.
5. Output count theo window.

Không được loại `event_time` chỉ vì nó không xuất hiện trong bảng kết quả; nó cần cho window assignment và watermark. `event_type` có thể không cần trả nếu source đã áp dụng filter hoàn toàn.

### 10.1. Khi source không hỗ trợ event_type filter

Nếu source không thể filter:
- Scan vẫn phải trả `event_type`.
- Executor giữ residual Filter.
- Projection chỉ loại các trường khác.
- Sau filter, record mới đi vào window operator.

Đây vẫn là projection pushdown có ích dù predicate chưa push được.

### 10.2. Khi source hỗ trợ filter nhưng không hỗ trợ projection

Source có thể loại row sớm nhưng vẫn trả toàn bộ cột. Pipeline tiết kiệm CPU downstream và network do ít row hơn, nhưng chưa giảm bytes trên mỗi row. Optimizer nên ghi nhận từng pushdown capability riêng biệt.

## 11. Java 17: logical-plan optimizer đơn giản

Ví dụ sau minh họa hai quy tắc:
- Đẩy Filter trực tiếp trên Scan xuống source khi predicate deterministic và connector hỗ trợ toàn bộ biểu thức.
- Truyền required columns từ Project ngược xuống Scan. Nếu Filter còn ở executor, các cột dùng trong predicate cũng được giữ lại.

Đây là optimizer minh họa cho logical plan nhỏ gồm Scan, Filter và Project. Nó không thay thế planner của database hoặc stream processor thực tế.

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class PushdownOptimizer {
    sealed interface Expr permits Column, Literal, Eq, GreaterThan, And, IsNotNull {}

    record Column(String name) implements Expr {}
    record Literal(Object value) implements Expr {}
    record Eq(Column column, Literal literal) implements Expr {}
    record GreaterThan(Column column, Literal literal) implements Expr {}
    record And(Expr left, Expr right) implements Expr {}
    record IsNotNull(Column column) implements Expr {}

    sealed interface Plan permits Scan, Filter, Project {}

    record SourceCapabilities(
        boolean projectionPushdown,
        Set<String> filterableColumns,
        Set<String> supportedOperators
    ) {
        SourceCapabilities {
            filterableColumns = Set.copyOf(filterableColumns);
            supportedOperators = Set.copyOf(supportedOperators);
        }

        boolean supports(Expr expression) {
            if (expression instanceof Eq eq) {
                return filterableColumns.contains(eq.column().name())
                    && supportedOperators.contains("EQ");
            }
            if (expression instanceof GreaterThan gt) {
                return filterableColumns.contains(gt.column().name())
                    && supportedOperators.contains("GT");
            }
            if (expression instanceof IsNotNull notNull) {
                return filterableColumns.contains(notNull.column().name())
                    && supportedOperators.contains("IS_NOT_NULL");
            }
            if (expression instanceof And and) {
                return supportedOperators.contains("AND")
                    && supports(and.left())
                    && supports(and.right());
            }
            return false;
        }
    }

    record Scan(
        String source,
        Set<String> availableColumns,
        Set<String> projectedColumns,
        List<Expr> pushedFilters,
        SourceCapabilities capabilities
    ) implements Plan {
        Scan {
            availableColumns = Set.copyOf(availableColumns);
            projectedColumns = Set.copyOf(projectedColumns);
            pushedFilters = List.copyOf(pushedFilters);
        }

        Scan withFilter(Expr filter) {
            List<Expr> next = new ArrayList<>(pushedFilters);
            next.add(filter);
            return new Scan(
                source, availableColumns, projectedColumns, next, capabilities
            );
        }

        Scan withProjection(Set<String> columns) {
            return new Scan(
                source, availableColumns, columns, pushedFilters, capabilities
            );
        }
    }

    record Filter(
        Expr predicate,
        boolean deterministic,
        Plan input
    ) implements Plan {}

    record Project(
        Map<String, Expr> outputs,
        Plan input
    ) implements Plan {
        Project {
            outputs = Map.copyOf(outputs);
        }
    }

    public static Plan optimize(Plan root) {
        Plan filtered = pushFilters(root);
        return pushProjection(filtered);
    }

    private static Plan pushFilters(Plan plan) {
        if (plan instanceof Scan) {
            return plan;
        }

        if (plan instanceof Project project) {
            return new Project(
                project.outputs(),
                pushFilters(project.input())
            );
        }

        Filter filter = (Filter) plan;
        Plan child = pushFilters(filter.input());

        if (child instanceof Scan scan
                && filter.deterministic()
                && scan.capabilities().supports(filter.predicate())) {
            return scan.withFilter(filter.predicate());
        }

        return new Filter(
            filter.predicate(),
            filter.deterministic(),
            child
        );
    }

    private static Plan pushProjection(Plan plan) {
        if (!(plan instanceof Project project)) {
            return plan;
        }

        Set<String> required = new LinkedHashSet<>();
        for (Expr expression : project.outputs().values()) {
            required.addAll(referencedColumns(expression));
        }

        return new Project(
            project.outputs(),
            pruneBelow(project.input(), required)
        );
    }

    private static Plan pruneBelow(Plan plan, Set<String> required) {
        if (plan instanceof Scan scan) {
            if (!scan.capabilities().projectionPushdown()) {
                return scan;
            }

            Set<String> selected = new LinkedHashSet<>(required);
            selected.retainAll(scan.availableColumns());
            return scan.withProjection(selected);
        }

        if (plan instanceof Filter filter) {
            Set<String> childRequired = new LinkedHashSet<>(required);
            childRequired.addAll(referencedColumns(filter.predicate()));

            return new Filter(
                filter.predicate(),
                filter.deterministic(),
                pruneBelow(filter.input(), childRequired)
            );
        }

        Project inner = (Project) plan;
        Map<String, Expr> keptOutputs = new LinkedHashMap<>();
        Set<String> childRequired = new LinkedHashSet<>();

        for (Map.Entry<String, Expr> entry : inner.outputs().entrySet()) {
            if (required.contains(entry.getKey())) {
                keptOutputs.put(entry.getKey(), entry.getValue());
                childRequired.addAll(referencedColumns(entry.getValue()));
            }
        }

        return new Project(
            keptOutputs,
            pruneBelow(inner.input(), childRequired)
        );
    }

    private static Set<String> referencedColumns(Expr expression) {
        Set<String> result = new LinkedHashSet<>();
        collectColumns(expression, result);
        return result;
    }

    private static void collectColumns(Expr expression, Set<String> result) {
        if (expression instanceof Column column) {
            result.add(column.name());
        } else if (expression instanceof Eq eq) {
            result.add(eq.column().name());
        } else if (expression instanceof GreaterThan gt) {
            result.add(gt.column().name());
        } else if (expression instanceof IsNotNull notNull) {
            result.add(notNull.column().name());
        } else if (expression instanceof And and) {
            collectColumns(and.left(), result);
            collectColumns(and.right(), result);
        }
    }

    public static void explain(Plan plan, String indent) {
        if (plan instanceof Scan scan) {
            System.out.println(indent + "Scan[" + scan.source() + "]");
            System.out.println(indent + "  columns=" + scan.projectedColumns());
            System.out.println(indent + "  pushedFilters=" + scan.pushedFilters());
        } else if (plan instanceof Filter filter) {
            System.out.println(indent + "Filter[" + filter.predicate() + "]");
            explain(filter.input(), indent + "  ");
        } else {
            Project project = (Project) plan;
            System.out.println(indent + "Project[" + project.outputs() + "]");
            explain(project.input(), indent + "  ");
        }
    }

    public static void main(String[] args) {
        SourceCapabilities capabilities = new SourceCapabilities(
            true,
            Set.of("event_type", "tenant_id"),
            Set.of("EQ", "AND")
        );

        Scan scan = new Scan(
            "events",
            Set.of(
                "event_id", "tenant_id", "event_type",
                "event_time", "payload", "debug_blob"
            ),
            Set.of(
                "event_id", "tenant_id", "event_type",
                "event_time", "payload", "debug_blob"
            ),
            List.of(),
            capabilities
        );

        Expr predicate = new And(
            new Eq(new Column("event_type"), new Literal("click")),
            new Eq(new Column("tenant_id"), new Literal("tenant-7"))
        );

        Plan logical = new Project(
            Map.of(
                "eventId", new Column("event_id"),
                "tenant", new Column("tenant_id")
            ),
            new Filter(predicate, true, scan)
        );

        System.out.println("Optimized plan:");
        explain(optimize(logical), "");
    }
}
~~~

Output khái quát:

~~~text
Optimized plan:
Project[{eventId=Column[name=event_id], tenant=Column[name=tenant_id]}]
  Scan[events]
    columns=[event_id, tenant_id]
    pushedFilters=[And[...]]
~~~

### 11.1. Vì sao event_type không nằm trong projected columns?

Trong ví dụ, source hỗ trợ đầy đủ predicate trên `event_type` và `tenant_id`. Source có thể đọc `event_type` nội bộ để đánh giá filter rồi chỉ trả `event_id` và `tenant_id`.

Nếu connector không hỗ trợ `event_type` filter, optimizer giữ Filter ở executor. Khi đó `pruneBelow` thêm `event_type` vào required columns để executor có thể đánh giá residual predicate.

### 11.2. Giới hạn của optimizer minh họa

- Chỉ push Filter khi nó nằm trực tiếp trên Scan sau khi tối ưu child.
- Không ánh xạ predicate qua alias hoặc biểu thức Project.
- Không chia nhỏ một AND để push riêng các conjunct được hỗ trợ.
- Không mô hình hóa Join, Aggregate, Sort, Limit hoặc Window.
- SourceCapabilities chỉ là ví dụ; connector thực tế cần biểu diễn type, null semantics, collation và function support.
- Ví dụ dùng immutable record và set để minh họa plan; planner production cần cost model, statistics, schema evolution và physical planning.

## 12. Pushdown với dữ liệu columnar

Trong row-oriented storage, đọc một row thường đưa nhiều field vào memory cùng lúc. Projection pushdown có thể giảm deserialize và object allocation nhưng chưa chắc giảm lượng byte đọc từ storage.

Trong columnar storage như Parquet hoặc ORC:
- Mỗi cột được lưu riêng theo row group/stripe.
- Reader có thể chỉ mở các column chunk cần thiết.
- Statistics có thể loại row group.
- Dictionary hoặc min/max metadata có thể hỗ trợ predicate pruning.
- Vectorized reader áp dụng filter trên batch dữ liệu.

Lợi ích có thể xuất hiện ở nhiều tầng:
1. Ít cột vật lý được đọc.
2. Ít page được giải mã.
3. Ít row được materialize.
4. Ít byte qua network.
5. Ít record tới operator downstream.

Tuy nhiên, nếu predicate không chọn lọc hoặc statistics không đủ mạnh, source vẫn phải đọc phần lớn file.

## 13. Pushdown trong streaming dataflow

Với stream vô hạn, source có thể là broker, CDC connector, socket hoặc event API. Khả năng pushdown khác batch source.

### 13.1. Filter ở source và filter ở operator

Một consumer có thể lọc ngay sau khi đọc message. Điều đó giảm tải operator phía sau nhưng không nhất thiết giảm bytes từ broker tới consumer. Broker-side filtering hoặc source API có predicate support mới có thể giảm transfer trước consumer.

Không nên gọi mọi filter đặt gần source code là source pushdown. Cần mô tả chính xác nó chạy ở broker, connector hay executor.

### 13.2. Giữ metadata phục vụ runtime

Projection trong streaming phải giữ các trường mà runtime cần:
- Event timestamp.
- Partition/offset.
- Key và routing metadata.
- Schema/version.
- Watermark/timer metadata.
- Dedupe key hoặc sequence.
- Fields dùng cho late-event policy.

Nếu bỏ các trường này quá sớm, operator có thể không thể khôi phục ordering, window assignment hoặc exactly-once state.

### 13.3. Thay đổi schema và dynamic projection

Schema có thể thay đổi khi producer thêm/bỏ field. Projection cần định nghĩa:
- Field bắt buộc bị thiếu thì fail, default hay null?
- Field đổi type có cast được không?
- Unknown field có bị bỏ qua?
- Schema version được gắn với checkpoint nào?
- Replay event cũ dùng projection/schema version nào?

Projection pushdown phải tương thích với schema evolution và restore.

## 14. Explain plan và quan sát pushdown

Một optimizer nên giải thích điều kiện nào đã push, điều kiện nào còn lại và cột nào source trả về.

Ví dụ explain:

~~~text
Project [event_id, tenant_id]
  Filter [normalize(email) = ...]   -- residual
    SourceScan [events]
      PushedFilter: status = 'active'
      ReadColumns: [event_id, tenant_id, email]
      PrunedColumns: [payload, debug_blob, raw_json]
~~~

Các số liệu nên quan sát:
- Rows/bytes source đọc.
- Rows/bytes source trả.
- Rows bị loại tại source.
- Rows bị loại bởi residual filter.
- Cột thực tế được đọc.
- Network bytes giữa stage.
- Decode CPU và allocation.
- Pushdown request count/failure.
- Source query latency.
- Partition/row-group pruning ratio.

So sánh estimated rows với actual rows để phát hiện statistics lỗi. Nếu optimizer ước lượng selectivity 1% nhưng thực tế 95%, kế hoạch có thể kém hiệu quả.

## 15. Kiểm thử correctness và hiệu năng

Pushdown phải được kiểm tra trên cả kết quả và tài nguyên.

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Predicate được source hỗ trợ | Filter biến mất khỏi executor plan và xuất hiện ở scan |
| Predicate không được hỗ trợ | Residual filter vẫn tồn tại |
| AND có một điều kiện unsupported | Không bỏ điều kiện residual |
| Cột chỉ dùng cho filter | Vẫn được đọc nếu filter chạy ở executor |
| Cột chỉ dùng cho output | Được giữ trong projection |
| Cột không được dùng | Được prune khi source hỗ trợ |
| NULL và cast | Kết quả giống plan chưa tối ưu |
| Non-deterministic UDF | Không pushdown sai semantics |
| Outer join | Không thay đổi tập row do di chuyển filter |
| Limit/Top-N | Giữ đúng thứ tự và số row |
| Event-time window | Giữ timestamp và watermark behavior |
| Schema evolution | Projection xử lý field thiếu/đổi type đúng contract |
| Source không hỗ trợ projection | Plan vẫn trả đủ cột cho executor |
| Source có index/partition metadata | Xác nhận pruning và I/O thực tế |

Nên chạy differential test: cùng input, chạy logical plan gốc và optimized plan rồi so sánh output, error behavior và side effects theo contract. Benchmark cần đo source I/O, network bytes, CPU, memory và latency; chỉ nhìn thời gian tổng có thể bỏ sót bottleneck mới.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cho rằng mọi filter đều push được | Source từ chối hoặc thay đổi semantics | Kiểm tra connector capabilities |
| Bỏ residual filter sau partial pushdown | Row không hợp lệ lọt qua | Giữ phần predicate chưa hỗ trợ |
| Prune cột chỉ vì không nằm trong output | Thiếu field cho filter/join/window | Phân tích toàn bộ required columns |
| Push UDF hoặc random function | Kết quả và side effect thay đổi | Chỉ push deterministic expression tương đương |
| Không xét NULL/cast/timezone | Kết quả khác giữa source và executor | Chuẩn hóa semantics hoặc giữ residual |
| Push filter qua outer join tùy tiện | Mất row NULL-extended | Dùng rule riêng theo join type |
| Đẩy limit trước filter | Thiếu row thỏa điều kiện | Giữ thứ tự operator |
| Cho rằng filter trong consumer giảm broker network | Ước lượng sai lợi ích | Phân biệt broker, connector và executor filtering |
| Bỏ event timestamp khi project | Window/watermark sai | Giữ runtime metadata |
| Chỉ đo rows, không đo bytes/I/O | Bỏ qua chi phí decode và storage | Đo source bytes, network và CPU |
| Không differential test | Lỗi tối ưu khó phát hiện | So sánh output/error giữa hai plan |

## 17. Bài tập tự luyện

**Bài 1 — Required columns.**

Query output cần `event_id` và `tenant_id`; residual filter dùng `event_type`; window dùng `event_time`. Source không hỗ trợ filter nhưng hỗ trợ projection. Cần yêu cầu những cột nào?

*Gợi ý:* `event_id`, `tenant_id`, `event_type`, `event_time`.

**Bài 2 — Partial pushdown.**

Predicate là `status = 'active' AND normalize(email) = 'a@example.com'`. Source chỉ hỗ trợ so sánh `status`. Plan sau tối ưu phải còn gì?

*Gợi ý:* Push `status = 'active'`; giữ `normalize(email) = ...` ở executor và vẫn đọc cột `email`.

**Bài 3 — At-most-once hay exactly-once?**

Consumer commit offset trước khi cập nhật database. Worker crash giữa hai thao tác. Semantics nào đang được thể hiện?

*Gợi ý:* At-most-once; record có thể bị mất khỏi database effect.

**Bài 4 — Duplicate window.**

Database commit thành công nhưng ACK chưa được broker ghi nhận. Điều gì xảy ra ở at-least-once?

*Gợi ý:* Message có thể được giao lại. Cần inbox hoặc idempotent sink để không lặp effect.

**Bài 5 — Outer join.**

Vì sao filter trên cột phía nullable của LEFT JOIN không thể luôn được đẩy qua join?

*Gợi ý:* Filter ở WHERE có thể loại row NULL-extended; di chuyển nó có thể thay đổi semantics.

**Bài 6 — Streaming projection.**

Output không dùng `event_time`, nhưng window operator cần timestamp này. Có thể prune cột không?

*Gợi ý:* Không trước window assignment; giữ timestamp đến khi operator đã sử dụng.

**Bài 7 — Đo lợi ích.**

Sau pushdown, số row downstream giảm 90% nhưng source bytes đọc không đổi. Điều đó có nghĩa tối ưu thất bại không?

*Gợi ý:* Không nhất thiết. Filter có thể chạy ở connector sau khi đọc file; nó vẫn giảm network/operator work nhưng không giảm physical I/O. Cần xác định mục tiêu và đo đúng tầng.

## Kết luận

**Predicate pushdown** đưa điều kiện lọc về source để giảm số row đi vào phần còn lại của graph. **Projection pushdown** đưa yêu cầu chọn trường về source để giảm số cột được đọc, giải mã và truyền. Kết hợp hai phép tối ưu giúp giảm network traffic, memory pressure và CPU downstream; với index, partition metadata hoặc columnar storage, chúng còn có thể giảm I/O vật lý.

Optimizer phải kiểm tra capability của connector, giữ residual filter khi source chỉ hỗ trợ một phần, phân tích đủ required columns và bảo toàn null, cast, error, ordering, join, aggregate, window cùng side-effect semantics. Explain plan và differential testing cho biết phép pushdown có thực sự xảy ra và có giữ nguyên kết quả hay không. Chỉ khi correctness được bảo đảm và số liệu cho thấy lợi ích, việc đẩy phép toán về gần nguồn mới là tối ưu hợp lệ.
