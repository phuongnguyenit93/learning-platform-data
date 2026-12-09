# Vật hóa, tái sử dụng kết quả và các đánh đổi bộ nhớ

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vật hóa (materialization) và phân biệt nó với lazy evaluation, cache và materialized view.
- Nhận diện điểm mà một pipeline chuyển từ xử lý từng phần tử sang giữ kết quả trong bộ nhớ hoặc storage.
- Phân biệt operator có thể pipeline với operator thường cần giữ trạng thái hoặc toàn bộ tập dữ liệu.
- Hiểu cách Java Stream trì hoãn intermediate operation và tạo kết quả khi có terminal operation.
- Hiểu vì sao database có thể pipeline operator, tạo temporary structure hoặc ghi kết quả trung gian ra đĩa.
- Đánh giá chi phí tính toán lại so với chi phí lưu và đọc lại kết quả.
- Chọn phạm vi, thời gian sống và định dạng vật hóa phù hợp.
- Kiểm soát cache invalidation, freshness, concurrency và snapshot consistency.
- Giảm memory pressure bằng partitioning, batching, streaming, spill-to-disk và backpressure.
- Đo lường và kiểm thử lợi ích của việc tái sử dụng kết quả.

## 1. Vật hóa là gì?

Trong một chương trình khai báo, ta mô tả tập kết quả hoặc chuỗi phép biến đổi mong muốn. Engine có thể trì hoãn việc tính toán cho tới khi có nơi cần kết quả. Khi kết quả được tạo ra và giữ lại dưới một dạng có thể đọc lại, ta gọi đó là **vật hóa** (*materialization*).

Ví dụ pipeline:

~~~text
Orders
  |
  v
Filter: status = PAID
  |
  v
Project: customerId, total
  |
  v
Aggregate: sum(total) by customerId
  |
  v
Result
~~~

Engine có thể truyền từng phần tử qua Filter và Project mà không lưu toàn bộ kết quả trung gian. Nhưng nếu kết quả aggregate cần được dùng nhiều lần, engine hoặc ứng dụng có thể lưu nó vào collection, temporary table, cache hoặc một view được duy trì.

Vật hóa tạo ra một ranh giới nơi kết quả trung gian trở thành dữ liệu được giữ lại.

### 1.1. Vì sao cần vật hóa?

Vật hóa có thể hữu ích khi:

- Một phép biến đổi tốn kém được dùng lại nhiều lần.
- Nhiều consumer cần cùng một kết quả.
- Kết quả cần được truy cập ngẫu nhiên hoặc duyệt nhiều lần.
- Phép toán phía sau cần nhìn toàn bộ tập dữ liệu.
- Cần tách hai giai đoạn xử lý để điều phối, retry hoặc kiểm tra.
- Kết quả cần được giữ qua nhiều request hoặc nhiều lần chạy.
- Muốn giảm tải cho nguồn dữ liệu bằng cách lưu một read model.

Ví dụ, một báo cáo tính tổng doanh thu theo khách hàng từ hàng triệu đơn hàng. Nếu nhiều dashboard cùng yêu cầu kết quả đó, việc tính lại toàn bộ phép tổng hợp mỗi lần có thể tốn CPU và I/O. Có thể vật hóa kết quả tổng hợp để các dashboard đọc lại.

### 1.2. Vật hóa có chi phí

Kết quả được lưu lại cần tài nguyên:

- RAM nếu giữ trong heap hoặc memory buffer.
- Disk nếu ghi ra temporary file hoặc temporary table.
- Network nếu chuyển sang cache hoặc service khác.
- CPU để serialize, deserialize, copy hoặc refresh.
- Thời gian để quản lý vòng đời và invalidation.

Do đó, vật hóa không phải lúc nào cũng nhanh hơn. Nó đổi chi phí tính toán lặp lại lấy chi phí lưu trữ, đọc lại và quản lý trạng thái.

## 2. Phân biệt lazy evaluation, materialization và cache

Ba khái niệm thường xuất hiện cùng nhau nhưng trả lời những câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Hành vi |
|---|---|---|
| Lazy evaluation | Khi nào phép tính chạy? | Trì hoãn tới khi có nhu cầu kết quả |
| Materialization | Kết quả được giữ ở đâu và dưới dạng nào? | Tạo collection, buffer, temporary table hoặc dữ liệu lưu trữ |
| Cache | Có thể tái sử dụng kết quả của lần tính trước không? | Lưu kết quả để tránh tính lại trong một phạm vi và thời gian xác định |

Một phép tính có thể lazy nhưng không materialize toàn bộ kết quả. Một phép tính có thể materialize nhưng không phải cache, chẳng hạn tạo một list chỉ để duyệt một lần. Cache thường có vật hóa, nhưng thêm quy tắc key, lifetime, invalidation và reuse.

### 2.1. Lazy không có nghĩa là miễn phí

Lazy pipeline tránh thực hiện công việc trước khi cần, nhưng khi terminal operation được gọi, công việc vẫn phải chạy.

Ví dụ:

~~~java
Stream<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> enrich(order));
~~~

Chỉ khai báo paidOrders chưa buộc pipeline xử lý tất cả đơn hàng. Khi gọi terminal operation như count, collect hoặc forEach, engine mới tiêu thụ stream.

Lazy evaluation có thể tránh tính phần tử không cần thiết, nhưng cũng có thể khiến cùng một phép tính được thực hiện lại nếu ứng dụng tạo nhiều pipeline tương tự.

### 2.2. Materialization không mặc nhiên tạo cache dùng chung

~~~java
List<OrderSummary> summaries = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary)
    .toList();
~~~

toList tạo một danh sách kết quả được giữ trong bộ nhớ. Đây là materialization. Nhưng nếu một request khác chạy cùng pipeline, nó không tự động dùng lại danh sách này.

Muốn tái sử dụng giữa các request, cần một cơ chế cache hoặc storage có key và chính sách lifetime.

### 2.3. Cache không mặc nhiên bảo đảm dữ liệu mới nhất

Cache có thể trả kết quả đã được tính từ trạng thái cũ. Tốc độ đọc tăng lên nhưng hệ thống cần xác định mức stale data có thể chấp nhận.

Một cache đúng về hiệu năng nhưng sai về semantics có thể làm nghiệp vụ hiển thị số dư, quyền truy cập hoặc tồn kho lỗi thời.

## 3. Pipeline streaming và operator cần giữ trạng thái

Một execution engine thường có thể kết hợp nhiều operator thành pipeline.

Ví dụ:

~~~text
Source
  |
  v
Filter
  |
  v
Map
  |
  v
Consumer
~~~

Mỗi phần tử được đọc, lọc, biến đổi rồi chuyển tiếp. Không cần giữ toàn bộ intermediate result.

Đây là kiểu thực thi streaming hoặc pipelined execution.

### 3.1. Stateless operator

Một operator stateless xử lý từng phần tử mà không cần giữ trạng thái phụ thuộc các phần tử trước.

Ví dụ:

- Filter theo một điều kiện trên từng record.
- Map chuyển đổi một record.
- Projection chỉ chọn một số field.
- Kiểm tra một predicate thuần.

Các operator này thường dễ pipeline và có memory footprint nhỏ.

### 3.2. Stateful operator

Một operator stateful cần giữ thông tin qua nhiều phần tử.

Ví dụ:

- Sort cần biết thứ tự của toàn bộ tập hoặc một vùng dữ liệu.
- Group by cần tích lũy nhóm và aggregate state.
- Distinct cần nhớ các giá trị đã gặp.
- Window operation cần giữ dữ liệu trong cửa sổ.
- Join có thể cần giữ một phía để ghép với phía còn lại.

Các operator này thường cần buffer, hash table, sort structure hoặc state store.

### 3.3. Blocking operator

Blocking operator thường cần nhận đủ một phần lớn hoặc toàn bộ input trước khi phát ra kết quả hoàn chỉnh.

Ví dụ sort toàn bộ tập dữ liệu:

~~~text
Input rows
    |
    v
Collect / sort
    |
    v
Sorted rows
    |
    v
Next operator
~~~

Sort có thể không trả hàng đầu tiên cho consumer cho đến khi đã đọc và sắp xếp phần lớn input.

Không phải mọi stateful operator đều phải giữ toàn bộ dữ liệu. Một số aggregate có thể giữ state nhỏ theo nhóm; window có thể giữ một vùng giới hạn; top-N có thể dùng heap kích thước N thay vì sort toàn bộ. Cần xem thuật toán cụ thể.

## 4. Vật hóa trong Java Stream

Java Stream là ví dụ rõ về lazy intermediate operation và terminal operation.

~~~java
List<String> names = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
~~~

Có thể phân loại:

| Thành phần | Vai trò |
|---|---|
| stream() | Tạo stream từ nguồn |
| filter | Intermediate operation, lazy |
| map | Intermediate operation, lazy |
| distinct | Intermediate operation, cần nhớ phần tử đã thấy |
| sorted | Intermediate operation, cần buffer/sort |
| toList | Terminal operation, tiêu thụ stream và vật hóa kết quả |

Stream không phải collection. Một stream thường chỉ được tiêu thụ một lần. Sau terminal operation, không thể tái sử dụng cùng stream object để chạy một terminal operation khác.

### 4.1. Materialize để dùng nhiều lần

Nếu cần duyệt kết quả nhiều lần:

~~~java
List<OrderSummary> summaries = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary)
    .toList();

long count = summaries.size();

BigDecimal total = summaries.stream()
    .map(OrderSummary::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Pipeline đầu tiên chạy một lần và tạo list. Các thao tác sau dùng lại list đó.

Lợi ích là không cần lọc và chuyển đổi orders lần nữa. Chi phí là giữ toàn bộ summaries trong heap cho tới khi không còn tham chiếu.

### 4.2. Không materialize nếu chỉ cần một lần tổng hợp

Nếu chỉ cần đếm và tính tổng, có thể dùng collector hoặc reduce mà không giữ từng summary:

~~~java
record OrderTotals(long count, BigDecimal total) {
    OrderTotals combine(OrderTotals other) {
        return new OrderTotals(
            count + other.count(),
            total.add(other.total())
        );
    }
}
~~~

~~~java
OrderTotals totals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> new OrderTotals(1, order.total()))
    .reduce(
        new OrderTotals(0, BigDecimal.ZERO),
        OrderTotals::combine
    );
~~~

Accumulator chỉ giữ count và tổng tiền thay vì toàn bộ danh sách. Với parallel stream, phép combine cần thỏa tính kết hợp để kết quả không phụ thuộc cách chia partition.

### 4.3. Collector có thể vật hóa cấu trúc lớn

Collectors.toList, groupingBy và toMap thường tạo cấu trúc lưu kết quả.

Ví dụ:

~~~java
Map<CustomerId, List<Order>> byCustomer = orders.stream()
    .collect(Collectors.groupingBy(Order::customerId));
~~~

Kết quả giữ danh sách đơn hàng của mọi khách hàng. Nếu input rất lớn, memory footprint có thể lớn hơn nhiều so với việc chỉ tính tổng theo khách hàng.

Nếu chỉ cần tổng:

~~~java
Map<CustomerId, BigDecimal> totalByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Order::total,
            BigDecimal::add
        )
    ));
~~~

Map vẫn cần memory theo số khách hàng, nhưng không cần giữ từng Order trong từng group.

### 4.4. Stream không tự cache

Mỗi lần tạo stream mới từ collection và chạy pipeline, các phép map/filter được thực hiện lại.

Không nên giữ một Stream để dùng lại:

~~~java
Stream<Order> paid = orders.stream()
    .filter(order -> order.status() == Status.PAID);
~~~

Sau khi một terminal operation tiêu thụ paid, stream đó đã được dùng. Nếu cần chạy lại, tạo stream mới từ nguồn hoặc materialize kết quả thành collection.

### 4.5. Parallel stream không loại bỏ chi phí vật hóa

Parallel stream có thể chia công việc trên nhiều worker, nhưng:

- Mỗi partition có thể giữ accumulator riêng.
- Kết quả cần combine.
- Một số collector cần đồng bộ hoặc merge.
- Object allocation và garbage collection vẫn tồn tại.
- Sorting hoặc grouping vẫn có thể cần nhiều memory.

Parallelism có thể giảm thời gian CPU-bound, nhưng không làm biến mất memory pressure. Đo throughput và allocation trước khi chọn.

## 5. Pipelining và materialization trong database

Database thường xây dựng execution plan từ query khai báo. Plan có thể gồm scan, filter, join, aggregate, sort và projection.

Ví dụ:

~~~sql
SELECT customer_id, SUM(total_amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY customer_id;
~~~

Một execution plan khái quát:

~~~text
Sort by customer_id
       |
       v
Aggregate by customer_id
       |
       v
Filter status = PAID
       |
       v
Scan orders
~~~

Engine có thể pipeline các row qua scan và filter. Aggregate giữ state theo nhóm; sort có thể cần buffer hoặc external sort.

### 5.1. Operator pipeline

Với pipeline operator:

~~~text
Table scan
    |
    v
Predicate evaluation
    |
    v
Projection
    |
    v
Aggregate consumer
~~~

Mỗi row có thể được chuyển tiếp ngay sau khi xử lý. Memory dùng cho từng row và state của operator thay vì một bản sao đầy đủ của mọi kết quả trung gian.

### 5.2. Temporary structure

Một số thuật toán cần tạo cấu trúc trung gian:

- Hash join xây hash table từ một phía.
- Hash aggregate giữ hash map theo group key.
- Sort tạo run hoặc buffer.
- Distinct nhớ các key đã thấy.
- Recursive query có thể giữ frontier hoặc visited set.

Đây là vật hóa nội bộ của execution engine. Người viết SQL không nhất thiết phải chỉ định trực tiếp từng buffer.

### 5.3. Spill-to-disk

Nếu operator cần nhiều memory hơn quota được cấp, database có thể ghi một phần dữ liệu trung gian ra đĩa rồi đọc lại khi cần.

Spill giúp tránh dùng hết RAM, nhưng thường tăng I/O và latency.

~~~text
Input
  |
  v
In-memory hash / sort
  |
  +---- fits in memory ----> Continue
  |
  +---- exceeds memory ----> Spill partitions to disk
                                  |
                                  v
                              Read / merge
                                  |
                                  v
                               Continue
~~~

Spill không phải lúc nào cũng là lỗi. Với truy vấn lớn, external sort hoặc partitioned hash join là cách xử lý hợp lệ. Tuy nhiên, spill bất ngờ có thể cho thấy cardinality estimate, memory grant hoặc query design cần được xem lại.

## 6. Vật hóa trung gian và CTE

Common Table Expression (CTE) giúp đặt tên cho một biểu thức truy vấn:

~~~sql
WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT customer_id, SUM(total_amount)
FROM paid_orders
GROUP BY customer_id;
~~~

CTE tạo ranh giới logic giúp query dễ đọc. Nhưng việc có vật hóa kết quả CTE hay không phụ thuộc database, phiên bản, loại CTE và optimizer.

Một số engine có thể inline CTE vào query plan. Một số trường hợp hoặc cú pháp cụ thể có thể yêu cầu hay gợi ý materialization. Không nên suy luận rằng cứ dùng WITH là database tạo temporary table.

### 6.1. Inline và materialize

**Inline**: optimizer hợp nhất biểu thức con vào query lớn, cho phép đẩy predicate và projection qua ranh giới.

**Materialize**: engine tính kết quả CTE một lần rồi giữ lại để các consumer đọc.

Inline có thể giúp optimizer tối ưu toàn cục. Materialize có thể tránh tính lại một biểu thức được tham chiếu nhiều lần hoặc tạo ranh giới thực thi hữu ích.

### 6.2. Khi materialize có thể bất lợi

Nếu outer query chỉ cần một phần nhỏ của CTE, materialize toàn bộ có thể tạo nhiều row trung gian không cần thiết.

Ví dụ CTE trả về hàng triệu bản ghi, nhưng consumer chỉ lọc một khách hàng. Nếu optimizer không thể push predicate qua ranh giới materialization, engine có thể phải tạo và lưu nhiều dữ liệu hơn cần thiết.

Ngược lại, nếu biểu thức rất tốn kém và được tham chiếu nhiều lần, materialization có thể tránh tính lại.

Cần xem execution plan thực tế thay vì dựa vào cảm giác từ cú pháp SQL.

## 7. Temporary table và explicit materialization

Khi muốn chủ động lưu một kết quả trung gian trong một phiên hoặc transaction, có thể dùng temporary table nếu database hỗ trợ.

~~~sql
CREATE TEMPORARY TABLE paid_order_summary AS
SELECT customer_id, SUM(total_amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Sau đó nhiều truy vấn có thể đọc lại:

~~~sql
SELECT *
FROM paid_order_summary
WHERE total > 10000;
~~~

### 7.1. Lợi ích

- Tính phép tổng hợp một lần rồi dùng nhiều lần.
- Tạo index riêng cho kết quả trung gian nếu cần.
- Tách một query phức tạp thành các bước dễ quan sát.
- Có thể giúp kiểm thử từng giai đoạn.
- Có thể giảm tải cho nguồn dữ liệu trong cùng workflow.

### 7.2. Chi phí và vòng đời

Temporary table có thể chiếm memory hoặc disk, cần cleanup và chịu giới hạn của session/transaction theo database.

Cần xác định:

- Ai tạo và ai xóa?
- Sống tới hết statement, transaction hay session?
- Có index hay không?
- Nhiều request có chia sẻ được không?
- Dữ liệu có snapshot nhất quán với truy vấn nguồn không?
- Nếu bước tạo thất bại thì workflow phục hồi thế nào?

Không dùng temporary table chỉ để tránh viết một CTE ngắn nếu không có lợi ích đo được.

## 8. Materialized view: vật hóa qua nhiều lần truy vấn

Materialized view lưu kết quả của một query dưới dạng dữ liệu có thể đọc lại.

Khác với view thông thường, view thông thường thường lưu định nghĩa truy vấn và được tính khi đọc; materialized view lưu kết quả đã tính tại một thời điểm hoặc theo một cơ chế refresh.

Ví dụ:

~~~sql
CREATE MATERIALIZED VIEW customer_sales AS
SELECT customer_id, SUM(total_amount) AS total_sales
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Dashboard có thể đọc customer_sales thay vì tổng hợp toàn bộ orders mỗi lần.

### 8.1. Lợi ích

- Giảm chi phí query lặp lại.
- Tạo read model phù hợp với dashboard.
- Có thể index kết quả vật hóa.
- Tách workload phân tích khỏi truy vấn giao dịch thường xuyên.
- Tăng khả năng dự đoán latency cho query phổ biến.

### 8.2. Refresh toàn bộ và incremental refresh

Refresh toàn bộ tính lại kết quả từ nguồn. Cách này đơn giản về semantics nhưng có thể tốn CPU và I/O.

Incremental refresh chỉ cập nhật phần bị ảnh hưởng. Nó có thể giảm chi phí nhưng cần engine hoặc pipeline theo dõi thay đổi và xử lý đúng các trường hợp update/delete.

Không phải database nào cũng hỗ trợ cùng cách refresh. Cần kiểm tra tính năng và giới hạn cụ thể.

### 8.3. Freshness và staleness

Materialized view có thể không phản ánh thay đổi mới nhất của bảng nguồn.

Cần công bố:

- Refresh theo lịch hay theo event?
- Độ trễ tối đa chấp nhận được?
- Refresh có chạy đồng thời với reader không?
- Nếu refresh thất bại, dữ liệu cũ được phục vụ bao lâu?
- Có hiển thị thời điểm dữ liệu được cập nhật không?

Nếu dữ liệu được dùng cho số dư hoặc quyền truy cập tức thời, stale materialized view có thể không phù hợp. Với báo cáo doanh thu theo ngày, độ trễ vài phút hoặc vài giờ có thể chấp nhận.

## 9. Cache kết quả và cache invalidation

Cache lưu kết quả để tái sử dụng giữa các lần yêu cầu. Một cache thường có key, value, lifetime và chính sách eviction.

~~~text
Request
   |
   v
Build cache key
   |
   v
Cache lookup
   |
   +---- Hit ----> Return cached value
   |
   +---- Miss ---> Compute result
                       |
                       v
                   Store value
                       |
                       v
                   Return result
~~~

### 9.1. Cache key phải đại diện đầy đủ input

Nếu kết quả phụ thuộc tenant, user, locale, permission hoặc filter, các yếu tố đó có thể phải nằm trong cache key.

Một cache key chỉ gồm orderId có thể sai nếu kết quả hiển thị khác nhau theo quyền hoặc tenant.

Cache key không đầy đủ có thể làm trả dữ liệu của một người dùng cho người khác. Đây là lỗi correctness và có thể là lỗi bảo mật.

### 9.2. TTL và invalidation

Có hai cách quản lý freshness phổ biến:

- TTL: entry hết hạn sau một khoảng thời gian.
- Explicit invalidation: xóa hoặc cập nhật entry khi nguồn thay đổi.

TTL dễ triển khai nhưng chỉ giới hạn stale duration, không bảo đảm luôn mới. Explicit invalidation có thể nhanh hơn nhưng cần xử lý mọi đường ghi và sự cố đồng bộ.

Một hệ thống có thể kết hợp cả hai: invalidate khi có event và đặt TTL làm giới hạn dự phòng.

### 9.3. Cache stampede

Khi một entry hết hạn, nhiều request đồng thời có thể cùng tính lại một kết quả đắt tiền.

Có thể giảm bằng:

- Single-flight hoặc request coalescing.
- Lock có thời hạn quanh quá trình refresh.
- Stale-while-revalidate nếu nghiệp vụ chấp nhận.
- Jitter TTL để tránh nhiều key hết hạn cùng lúc.
- Pre-warming các key quan trọng.

Lock phải có timeout và cơ chế xử lý worker chết; nếu không, cache refresh có thể bị kẹt.

### 9.4. Cache không phải nguồn chân lý

Cache có thể bị eviction, mất dữ liệu hoặc chứa giá trị cũ. Nguồn chân lý vẫn cần được xác định rõ.

Không nên đặt invariant quan trọng chỉ trong cache nếu cache không cung cấp consistency và durability phù hợp.

## 10. Đánh đổi bộ nhớ và tính toán lại

Vật hóa thường giảm công việc tính lại nhưng tăng memory/storage footprint.

Có thể mô hình hóa chi phí một cách khái quát:

~~~text
Cost without materialization
  = repeated computation

Cost with materialization
  = initial computation
  + write / allocation
  + storage
  + read / deserialize
  + invalidation / refresh
~~~

Nếu kết quả được dùng nhiều lần, chi phí ban đầu có thể được phân bổ cho nhiều consumer. Nhưng nếu chỉ dùng một lần hoặc kết quả rất lớn, lưu lại có thể đắt hơn tính lại.

### 10.1. Ví dụ tính lại hay giữ lại

Giả sử một phép transform tốn 8 giây và kết quả chiếm 300 MB.

- Một consumer dùng kết quả một lần: vật hóa có thể không mang lại lợi ích đáng kể.
- Năm consumer dùng lại cùng kết quả trong một khoảng ngắn: lưu lại có thể tránh bốn lần tính toán.
- Hàng trăm consumer đọc trong một ngày: cache hoặc materialized view có thể hợp lý, nếu freshness được bảo đảm.

Cần tính thêm chi phí tạo, ghi, đọc, eviction và refresh. Không nên chỉ so số lần gọi function.

### 10.2. Memory footprint

Bộ nhớ thực tế có thể lớn hơn kích thước payload:

- Object header và reference.
- Collection capacity dư.
- Hash table bucket.
- String và backing array.
- Wrapper object và boxing.
- Alignment và allocator overhead.
- Bản sao tạm khi transform hoặc serialize.

Một list 100 MB theo kích thước dữ liệu logic có thể tiêu thụ heap lớn hơn đáng kể. Cần đo bằng profiler hoặc runtime metrics.

### 10.3. Peak memory quan trọng hơn trung bình

Nếu pipeline giữ đồng thời input, intermediate result và output, peak memory có thể cao dù mỗi cấu trúc riêng lẻ có vẻ chấp nhận được.

Ví dụ:

~~~text
Input collection        400 MB
Intermediate list       350 MB
Sorted copy             350 MB
Output map              200 MB
------------------------------
Peak logical data     1,300 MB
~~~

Số liệu chỉ minh họa. Trong thực tế còn có object overhead và garbage collection.

Giảm peak memory bằng cách:

- Không giữ input nếu không cần.
- Dùng iterator hoặc stream.
- Xử lý theo batch.
- Tái sử dụng buffer an toàn.
- Chỉ project field cần thiết.
- Tránh copy collection nhiều lần.
- Dùng external sort hoặc spill khi cần.

## 11. Partitioning và batching

Nếu toàn bộ kết quả quá lớn, có thể chia thành partition hoặc batch.

### 11.1. Batch processing

Thay vì materialize hàng triệu record cùng lúc:

~~~text
Read batch 1 -> transform -> write
Read batch 2 -> transform -> write
Read batch 3 -> transform -> write
...
~~~

Memory footprint bị giới hạn gần với kích thước batch và state cần thiết.

Batch size quá nhỏ làm tăng overhead I/O và scheduling. Batch quá lớn lại gây memory pressure. Cần đo để chọn kích thước phù hợp.

### 11.2. Partitioned execution

Dữ liệu có thể được chia theo key hoặc range:

~~~text
Dataset
  |
  +--> Partition A --> Process A
  |
  +--> Partition B --> Process B
  |
  +--> Partition C --> Process C
                       |
                       v
                  Merge results
~~~

Partitioning giúp giới hạn lượng dữ liệu mỗi worker xử lý và có thể tận dụng parallelism.

Nhưng cần xử lý skew: một partition quá lớn hoặc hot key có thể làm một worker trở thành bottleneck.

### 11.3. Combine aggregate state thay vì merge toàn bộ row

Nếu phép tổng hợp có thể kết hợp, mỗi partition chỉ cần tạo aggregate state nhỏ rồi merge:

~~~text
Partition A -> count=100, sum=2500
Partition B -> count=120, sum=3100
Partition C -> count=80,  sum=1900
                     |
                     v
               Combine states
                     |
                     v
            count=300, sum=7500
~~~

Cách này giảm lượng dữ liệu trung gian cần chuyển và lưu. Phép combine phải đúng về đại số và semantics; floating-point addition có thể khác kết quả bit-level khi thứ tự cộng thay đổi.

## 12. Backpressure và giới hạn buffer

Trong pipeline bất đồng bộ, producer có thể tạo dữ liệu nhanh hơn consumer xử lý.

Nếu không giới hạn buffer, hàng đợi tăng liên tục và có thể làm cạn memory.

Backpressure là cơ chế điều tiết producer dựa trên khả năng tiêu thụ của downstream.

~~~text
Producer ---> Bounded buffer ---> Consumer
                  ^
                  |
          Demand / capacity signal
~~~

Các lựa chọn:

- Bounded queue.
- Pull-based demand.
- Flow control.
- Batch size giới hạn.
- Drop hoặc sampling nếu semantics cho phép.
- Pause/resume ingestion.

Không phải dữ liệu nào cũng được phép drop. Với event tài chính hoặc command, cần giữ đầy đủ và có thể phải làm chậm producer. Với telemetry có thể có sampling policy được công bố.

### 12.1. Buffer là một dạng materialization

Một bounded buffer giữ một phần kết quả trung gian để producer và consumer không cần chạy đồng bộ từng phần tử. Đây là vật hóa ngắn hạn.

Nếu buffer không giới hạn, memory usage có thể tăng theo tốc độ producer vượt consumer. Vì vậy, giới hạn buffer là một phần của thiết kế execution, không chỉ là chi tiết cấu hình.

## 13. Tái sử dụng kết quả trong nhiều phạm vi

Kết quả có thể được giữ ở các phạm vi khác nhau:

| Phạm vi | Ví dụ | Lifetime |
|---|---|---|
| Trong một biểu thức | Local variable | Một lần đánh giá |
| Trong một pipeline | Buffer hoặc collection | Một lần thực thi pipeline |
| Trong một request | Request-scoped memoization | Vòng đời request |
| Trong process | In-memory cache | Tới eviction/restart |
| Giữa nhiều instance | Distributed cache | Theo TTL/invalidation |
| Trong database | Temporary table | Theo session/transaction |
| Bền vững | Materialized view hoặc bảng summary | Tới refresh/update |

Phạm vi càng rộng thì cơ hội reuse càng lớn, nhưng yêu cầu về consistency, eviction, security và vận hành cũng tăng.

### 13.1. Memoization

Memoization lưu kết quả của function theo input key để lần gọi tiếp theo với cùng input có thể trả lại kết quả.

Phù hợp khi:

- Function xác định theo input.
- Function không có side effect quan sát được.
- Input có thể tạo key ổn định.
- Số lượng key có thể quản lý.

Không phù hợp nếu function phụ thuộc thời gian, random, trạng thái ngoài hoặc dữ liệu thay đổi mà key không phản ánh.

### 13.2. Reuse trong cùng execution

Nếu một expression con xuất hiện nhiều lần trong query plan, optimizer có thể cân nhắc common subexpression elimination hoặc materialization.

Tuy nhiên, chỉ reuse khi semantics cho phép. Một expression volatile hoặc có side effect không thể được tính một lần rồi dùng lại nếu điều đó làm thay đổi hành vi.

## 14. Snapshot, consistency và concurrency

Khi vật hóa kết quả, cần xác định kết quả phản ánh trạng thái dữ liệu ở thời điểm nào.

Ví dụ một query tổng hợp chạy trong lúc bảng nguồn liên tục thay đổi. Nếu từng phần dữ liệu được đọc ở snapshot khác nhau, kết quả có thể không phản ánh một trạng thái nhất quán.

### 14.1. Snapshot consistency

Database có thể cung cấp snapshot theo statement hoặc transaction tùy isolation level và engine.

Nếu nhiều truy vấn tạo các phần của một báo cáo cần cùng một snapshot, cần dùng transaction/isolation phù hợp hoặc cơ chế snapshot/export nhất quán.

### 14.2. Cache invalidation race

Một chuỗi sự kiện có thể xảy ra:

1. Request A đọc giá trị cũ từ database.
2. Request B cập nhật database và invalidate cache.
3. Request A hoàn tất muộn và ghi giá trị cũ vào cache.

Cache lại chứa dữ liệu stale dù invalidation đã chạy.

Cần cơ chế version, compare-and-set, write ordering hoặc cách đồng bộ phù hợp. TTL đơn thuần chỉ giới hạn thời gian tồn tại của entry, không loại bỏ mọi race.

### 14.3. Multi-tenant và quyền truy cập

Nếu cache kết quả truy vấn theo tenant hoặc user, key và invalidation phải phản ánh đúng ranh giới quyền.

Không tái sử dụng một kết quả đã lọc theo quyền của user A cho user B. Có thể cache dữ liệu nền chung rồi áp dụng authorization filter ở bước đọc, hoặc đưa security context vào key theo thiết kế đã kiểm tra.

## 15. Khi nào nên vật hóa?

Một số dấu hiệu cho thấy materialization có thể có lợi:

- Cùng một phép biến đổi đắt tiền được dùng nhiều lần.
- Consumer cần duyệt kết quả nhiều lần.
- Operator phía sau cần random access hoặc toàn bộ input.
- Kết quả có kích thước vừa phải và lifetime rõ.
- Chi phí tính lại lớn hơn chi phí lưu và đọc lại.
- Có cơ chế invalidation/freshness phù hợp.
- Memory budget đủ hoặc có spill strategy.

Ngược lại, nên ưu tiên streaming hoặc tính lại khi:

- Kết quả chỉ dùng một lần.
- Kết quả lớn hơn đáng kể so với memory budget.
- Phép tính rẻ.
- Dữ liệu cần luôn mới và cache invalidation khó bảo đảm.
- Pipeline có thể xử lý từng phần tử.
- Kết quả có side effect hoặc phụ thuộc trạng thái biến động.

### 15.1. Ma trận quyết định

| Câu hỏi | Nghiêng về streaming/recompute | Nghiêng về materialization |
|---|---|---|
| Số lần dùng | Một lần | Nhiều lần |
| Chi phí tính | Rẻ | Đắt |
| Kích thước kết quả | Rất lớn | Vừa phải hoặc quản lý được |
| Truy cập | Tuần tự | Nhiều lần/ngẫu nhiên |
| Freshness | Cần mới nhất | Có thể chấp nhận snapshot/stale window |
| Operator | Stateless pipeline | Sort, group, reuse, multi-consumer |
| Memory | Ngân sách thấp | Có budget hoặc spill |
| Side effect | Không thuần/khó cache | Thuần, xác định theo input |

Đây là gợi ý định hướng. Quyết định cuối cần dựa trên benchmark và yêu cầu consistency thực tế.

## 16. Đo lường trước và sau khi tối ưu

Không nên vật hóa chỉ vì nghĩ rằng lưu lại chắc chắn nhanh hơn. Hãy đo:

- CPU time.
- Wall-clock latency.
- Throughput.
- Allocation rate.
- Heap usage và peak live set.
- Garbage collection pause.
- Disk I/O và temporary spill.
- Cache hit ratio.
- Refresh duration.
- Stale data duration.
- Query rows scanned và execution plan.

### 16.1. Java

Có thể dùng profiler, Java Flight Recorder, heap histogram hoặc benchmark framework để đo allocation và latency.

Cần đo với dữ liệu có kích thước và phân phối gần production. Một list nhỏ trong unit test không đại diện cho hàng triệu record.

### 16.2. Database

Dùng EXPLAIN hoặc công cụ phân tích execution plan của database. Khi có thể, xem actual rows, estimated rows, sort method, hash memory, temporary I/O và thời gian từng operator.

Cú pháp và mức chi tiết phụ thuộc database. Một plan ước lượng không thay thế việc đo actual execution.

### 16.3. So sánh công bằng

Khi benchmark streaming và materialization:

- Dùng cùng input.
- Dùng cùng semantics và output.
- Tách thời gian setup khỏi thời gian thực thi nếu cần.
- Chạy đủ lần để giảm ảnh hưởng warm-up.
- Theo dõi GC và cache warm state.
- Đo cả peak memory lẫn latency.
- Kiểm tra kết quả có giống nhau không.

Tối ưu hiệu năng không được thay đổi kết quả hoặc consistency contract.

## 17. Kiểm thử materialization và cache

Một bộ test nên xác minh cả giá trị và vòng đời.

### 17.1. Kiểm thử reuse

- Pipeline có được tính đúng một lần khi materialize?
- Consumer thứ hai có đọc lại cùng kết quả không?
- Stream đã tiêu thụ có bị dùng lại sai không?
- Cache hit có bỏ qua phép tính đắt tiền không?

### 17.2. Kiểm thử invalidation

- Thay đổi input có làm entry hết hiệu lực không?
- TTL có hoạt động theo clock được kiểm soát không?
- Invalidation event bị trễ hoặc mất được xử lý thế nào?
- Refresh thất bại có giữ dữ liệu cũ không?
- Version cũ có ghi đè kết quả mới không?

### 17.3. Kiểm thử memory boundary

- Input lớn hơn memory budget.
- Partition skew.
- Buffer đầy.
- Consumer chậm.
- Spill-to-disk.
- Cancellation giữa batch.
- Worker thất bại khi đang ghi kết quả.

Kiểm thử phải xác minh hệ thống giới hạn memory và phục hồi đúng, không chỉ kiểm tra trường hợp chạy thành công.

### 17.4. Kiểm thử consistency

Nếu dữ liệu được materialize từ nhiều bảng hoặc partition, xác minh snapshot semantics. Với cache theo tenant, xác minh không có dữ liệu chéo tenant. Với materialized view, xác minh độ trễ refresh đáp ứng hợp đồng.

## 18. Những hiểu lầm thường gặp

**"Lazy evaluation nghĩa là kết quả được cache."** Không đúng. Lazy chỉ trì hoãn thời điểm chạy; nó không tự giữ kết quả cho lần dùng sau.

**"Materialize luôn nhanh hơn."** Không đúng. Lưu, copy, serialize và đọc lại cũng có chi phí.

**"toList chỉ là đổi kiểu Stream thành List."** Không chỉ vậy. Nó tiêu thụ stream, chạy pipeline và giữ toàn bộ kết quả trong bộ nhớ.

**"Stream có thể chạy nhiều terminal operation."** Không đúng với cùng một stream instance. Sau khi đã tiêu thụ, cần tạo stream mới hoặc giữ kết quả đã materialize.

**"CTE luôn tạo temporary table."** Không đúng. Optimizer có thể inline hoặc materialize tùy engine và điều kiện.

**"Materialized view luôn mới nhất."** Không đúng. Nó phản ánh lần refresh hoặc cơ chế cập nhật gần nhất.

**"Cache hit đồng nghĩa dữ liệu đúng."** Không đúng. Key, invalidation, authorization và freshness đều phải đúng.

**"Spill-to-disk nghĩa là query thất bại."** Không nhất thiết. Spill có thể là chiến lược thực thi hợp lệ nhưng làm tăng I/O và latency.

**"Parallel execution giảm memory."** Không bảo đảm. Nhiều partition có thể tạo accumulator và buffer đồng thời, làm peak memory tăng.

**"Chỉ cần đo thời gian là đủ."** Không đủ. Cần đo allocation, peak heap, GC, disk I/O, freshness và correctness.

**"Có thể cache mọi function."** Không đúng. Function phải có semantics xác định theo key và không có side effect không được mô hình hóa.

## 19. Quy trình lựa chọn điểm vật hóa

Khi thiết kế một pipeline hoặc query, hãy đi theo trình tự:

1. **Xác định output**: consumer cần toàn bộ collection, aggregate hay chỉ từng phần tử?
2. **Liệt kê operator**: operator nào stateless, stateful hoặc blocking?
3. **Xác định số lần dùng**: kết quả được tiêu thụ một lần hay nhiều lần?
4. **Ước lượng chi phí tính lại**: CPU, I/O và dependency bên ngoài.
5. **Ước lượng kích thước**: row count, object size, cardinality và peak memory.
6. **Chọn phạm vi lifetime**: local, pipeline, request, process, distributed cache hay persistent view.
7. **Chọn storage**: heap, bounded buffer, temporary table, disk hoặc materialized view.
8. **Xác định freshness**: snapshot, TTL, refresh schedule hoặc invalidation event.
9. **Kiểm tra consistency**: transaction, version, tenant và authorization boundary.
10. **Thiết kế giới hạn**: batch size, partition, memory quota, spill và backpressure.
11. **Đo benchmark**: latency, throughput, allocation, GC và I/O.
12. **Kiểm thử lỗi**: cache stampede, stale write, refresh failure, cancellation và retry.
13. **Theo dõi vận hành**: hit ratio, refresh lag, memory pressure và spill frequency.

## Kết luận

Vật hóa biến kết quả trung gian thành dữ liệu được giữ lại để đọc hoặc tái sử dụng. Nó khác lazy evaluation, vốn quyết định thời điểm tính toán, và khác cache hoặc materialized view, vốn bổ sung vòng đời reuse qua nhiều lần gọi hoặc nhiều request.

Pipelining phù hợp với operator có thể xử lý từng phần tử; sort, group, distinct, join và các phép toán stateful có thể cần buffer hoặc cấu trúc trung gian. Trong Java Stream, intermediate operation thường lazy, terminal operation tiêu thụ stream, còn toList và groupingBy có thể materialize kết quả lớn. Trong database, optimizer có thể pipeline, inline CTE, tạo temporary structure hoặc spill ra đĩa tùy execution plan.

Quyết định vật hóa phải cân bằng chi phí tính lại với allocation, storage, read, refresh, invalidation và peak memory. Hãy xác định số lần reuse, kích thước kết quả, freshness, snapshot và memory budget trước khi chọn cache hoặc materialized view. Đo cả latency lẫn memory/I/O và kiểm thử consistency để bảo đảm tối ưu thực thi không làm thay đổi ý nghĩa của kết quả.
