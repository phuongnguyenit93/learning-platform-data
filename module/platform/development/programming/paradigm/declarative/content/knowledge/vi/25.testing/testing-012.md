# Đánh giá hiệu năng bằng dữ liệu đại diện cho độ lệch và quy mô thực tế

Một chương trình khai báo có thể chạy rất nhanh trên vài chục dòng dữ liệu nhưng chậm đi hàng trăm lần khi đưa vào production. Nguyên nhân thường không nằm ở cú pháp SQL, Java Stream hay DSL, mà ở hình dạng dữ liệu và workload: phân phối giá trị lệch, một số khóa có quá nhiều bản ghi, cardinality khác dự kiến, dữ liệu có tương quan, cache không còn vừa bộ nhớ hoặc nhiều request cùng tranh chấp tài nguyên.

Đánh giá hiệu năng có ý nghĩa khi dữ liệu thử nghiệm phản ánh được những đặc tính chi phối chi phí thực tế. Chỉ tăng số dòng theo cách đồng đều chưa đủ. Một tập dữ liệu lớn nhưng phân phối hoàn toàn khác production vẫn có thể làm optimizer chọn sai join order, bỏ qua hot key, ước lượng sai số nhóm hoặc đánh giá thấp áp lực bộ nhớ.

Bài học này trình bày cách xây dựng dữ liệu và workload đại diện, mô phỏng độ lệch và quy mô, đo hiệu năng của các chương trình khai báo, đọc kết quả benchmark và tránh những kết luận sai từ dữ liệu thử nghiệm quá đơn giản.

## 1. Vì sao dữ liệu đại diện quyết định kết quả benchmark?

Hiệu năng của một query hoặc pipeline phụ thuộc vào nhiều yếu tố:

- Số lượng record và tổng kích thước dữ liệu.
- Số giá trị phân biệt (cardinality) của từng field.
- Mức độ tập trung dữ liệu vào một số giá trị (skew).
- Tương quan giữa các field.
- Tỷ lệ null, duplicate và record không hợp lệ.
- Phân bố độ dài chuỗi, kích thước payload và số phần tử lồng nhau.
- Thứ tự dữ liệu, locality và khả năng tận dụng index/cache.
- Tốc độ đến, burst, concurrency và tỷ lệ read/write.

Ví dụ một query join hai bảng theo customer_id:

~~~sql
SELECT c.segment, COUNT(*)
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

Nếu test data phân phối đều, mỗi customer có gần như cùng số order. Nhưng production có thể có một nhóm nhỏ khách hàng tạo ra phần lớn đơn hàng. Hai tập dữ liệu có cùng số dòng vẫn có thể tạo ra:

- Kích thước hash bucket rất khác.
- Một số partition lớn bất thường.
- Data skew trong distributed join hoặc aggregate.
- Memory pressure và spill khác nhau.
- Thời gian xử lý tail partition khác nhau.

Một benchmark tốt cần trả lời hai câu hỏi riêng:

1. Engine xử lý được quy mô nào trong điều kiện xác định?
2. Engine xử lý được hình dạng dữ liệu thực tế đến mức nào?

## 2. Phân biệt correctness fixture và performance dataset

Fixture kiểm thử tính đúng thường nhỏ, dễ đọc và nhắm vào một quy tắc cụ thể. Performance dataset cần đủ lớn và có phân phối phù hợp để bộc lộ chi phí CPU, memory, I/O, network và scheduling.

| Thuộc tính | Correctness fixture | Performance dataset |
|---|---|---|
| Mục tiêu | Xác nhận semantics | Đo chi phí và khả năng mở rộng |
| Kích thước | Nhỏ, tối thiểu | Nhiều mức từ vừa đến gần production |
| Phân phối | Chọn để phân biệt hành vi | Mô phỏng phân phối thực tế |
| Duplicates/null | Tạo theo từng case | Theo tỷ lệ và tương quan quan sát được |
| Expected result | Thường liệt kê chính xác | Có thể dùng oracle, invariant hoặc checksum |
| Reproducibility | Input cố định | Seed, generator version, workload cố định |
| Thời gian chạy | Ngắn | Đủ warm-up và đo steady state |

Không dùng một bộ dữ liệu khổng lồ để thay thế mọi unit test. Ngược lại, không dùng vài trăm record để kết luận optimizer có thể xử lý hàng trăm triệu record.

Performance dataset vẫn cần kiểm tra correctness. Nếu benchmark nhanh vì engine bỏ sót record hoặc loại duplicate sai, con số throughput không có giá trị.

## 3. Xác định workload trước khi sinh dữ liệu

Không nên bắt đầu bằng việc tạo một bảng lớn rồi tìm query để chạy. Hãy xác định các operation và cách chúng được sử dụng:

- Scan toàn bộ hay lookup theo key?
- Filter có selectivity thấp hay cao?
- Join một-nhiều, nhiều-nhiều hay gần one-to-one?
- Aggregate theo key có cardinality nhỏ hay lớn?
- Sort toàn bộ hay top-k?
- Stream liên tục hay batch theo lịch?
- Rule engine đánh giá một fact hay nhiều fact tương tác?
- Constraint solver giải một mô hình nhỏ hay nhiều biến và nhiều ràng buộc?
- Desired-state controller reconcile một resource hay hàng nghìn resource mỗi vòng?

Một workload mix cần mô tả tỷ lệ operation. Ví dụ:

| Nhóm operation | Tỷ lệ request minh họa |
|---|---:|
| Lookup theo ID | 45% |
| Filter theo thời gian và trạng thái | 25% |
| Join và aggregate | 20% |
| Report/sort nặng | 5% |
| Reconcile/update | 5% |

Đây chỉ là ví dụ. Tỷ lệ phải được lấy từ log/trace đã tổng hợp hoặc yêu cầu tải của hệ thống đang đánh giá.

### Workload shape quan trọng như data shape

Hai benchmark dùng cùng database và cùng dữ liệu có thể cho kết quả khác nếu:

- Một benchmark chạy một query lặp lại, benchmark kia chạy nhiều query khác nhau.
- Một benchmark chỉ có một client, benchmark kia có nhiều client đồng thời.
- Một benchmark dùng parameter cố định, benchmark kia dùng nhiều giá trị parameter.
- Một benchmark đọc lặp một vùng dữ liệu nhỏ, benchmark kia truy cập toàn bộ dataset.
- Một benchmark chạy tuần tự, benchmark kia có burst và queue.

Hãy ghi rõ query mix, parameter distribution, arrival rate, concurrency và thời gian chạy.

## 4. Quy mô dữ liệu: từ smoke tới production-like

Nên xây dựng nhiều mức quy mô thay vì chỉ một dataset:

| Mức | Mục tiêu | Đặc điểm |
|---|---|---|
| Smoke | Kiểm tra harness và pipeline | Rất nhỏ, chạy nhanh |
| Development | So sánh logic và phát hiện lỗi cơ bản | Nhỏ đến vừa |
| Scale test | Tìm điểm tăng chi phí | Nhiều bậc kích thước |
| Production-like | Mô phỏng tải thường gặp | Phân phối, cardinality và concurrency gần thực tế |
| Stress/limit | Tìm giới hạn và failure mode | Vượt tải dự kiến có kiểm soát |

### Tăng quy mô theo bậc

Ví dụ có thể chạy 100 nghìn, 1 triệu, 10 triệu rồi 100 triệu record nếu hạ tầng cho phép. Mục đích là quan sát đường cong chi phí:

- Thời gian tăng tuyến tính hay nhanh hơn tuyến tính?
- Memory có tăng theo số record hay theo số nhóm?
- Query có bắt đầu spill sau một ngưỡng?
- Một operator có trở thành bottleneck?
- Concurrency có làm throughput bão hòa?

Không suy rộng hiệu năng từ một kích thước duy nhất. Một thuật toán có overhead thấp trên dataset nhỏ có thể mất lợi thế khi working set vượt RAM.

### Scale-up và scale-out

Scale-up tăng CPU, RAM hoặc tốc độ storage trên một node. Scale-out tăng số node/worker. Benchmark cần tách hai trường hợp vì chi phí network, shuffle, serialization và coordination chỉ xuất hiện rõ khi phân tán.

Với engine phân tán, chạy 1, 2, 4, 8 worker có thể cho biết:

- Throughput có tăng gần tuyến tính không?
- Có bottleneck ở coordinator không?
- Partition có cân bằng không?
- Shuffle bytes tăng ra sao?
- Có hot partition hoặc straggler không?

## 5. Cardinality và selectivity

Cardinality là số lượng giá trị phân biệt của một field hoặc số nhóm mà operation tạo ra. Selectivity là tỷ lệ record được giữ lại sau một điều kiện lọc.

Ví dụ:

- status có 4 giá trị.
- country_code có 200 giá trị.
- customer_id có 5 triệu giá trị.
- Một query lọc status='PAID' và chỉ giữ 30% số dòng: selectivity là 0,30.

Cardinality và selectivity ảnh hưởng:

- Kích thước hash table.
- Số group trong aggregate.
- Khả năng dùng index.
- Kích thước kết quả join.
- Bộ nhớ cho distinct/sort.
- Chất lượng cardinality estimate của optimizer.

### Thiết kế dataset theo cardinality

Không chỉ chọn số dòng. Hãy xác định cardinality từng cột:

| Field | Cardinality dự kiến | Ý nghĩa |
|---|---:|---|
| status | 4 | Low cardinality |
| region | 30 | Nhóm địa lý |
| product_id | 100.000 | Trung bình/cao |
| customer_id | 5.000.000 | Cao |
| event_id | Gần số dòng | Gần unique |

Cardinality có thể khác theo thời gian hoặc tenant. Một tenant lớn có thể chiếm phần lớn customer_id và event volume.

### Selectivity theo nhiều mức

Với cùng query, tạo parameter để kiểm tra:

- Rất chọn lọc: 0,01% record.
- Chọn lọc vừa: 1-10%.
- Ít chọn lọc: 50%.
- Gần như toàn bộ: 95-100%.

Optimizer có thể chọn index scan khi selectivity thấp và sequential scan khi selectivity cao. Một benchmark chỉ kiểm tra một mức selectivity sẽ bỏ lỡ khả năng plan thay đổi theo parameter.

## 6. Skew và heavy hitters

Skew là tình trạng dữ liệu không phân bố đồng đều. Heavy hitter là một giá trị hoặc nhóm nhỏ có tần suất xuất hiện rất cao.

Ví dụ phân phối order theo customer:

| Nhóm customer | Tỷ lệ customer | Tỷ lệ order |
|---|---:|---:|
| Khách hàng thường | 95% | 45% |
| Khách hàng hoạt động nhiều | 4% | 30% |
| Heavy hitters | 1% | 25% |

Một số ít customer tạo ra một phần lớn đơn hàng. Nếu generator chỉ dùng phân phối đều, test sẽ không mô phỏng được hot key.

### Skew ảnh hưởng join

Giả sử join theo customer_id. Nếu một customer có 10 triệu order, partition chứa key đó có thể lớn hơn nhiều partition khác. Hash partition theo key không thể chia một key duy nhất sang nhiều partition mà vẫn giữ join semantics đơn giản.

Hậu quả:

- Một worker nhận nhiều dữ liệu hơn.
- Một task trở thành straggler.
- Hash table phình to.
- Spill xảy ra ở một worker trước các worker khác.
- Tổng thời gian bị quyết định bởi partition chậm nhất.

### Skew ảnh hưởng aggregate

Aggregate theo một key nóng có thể khiến một group nhận phần lớn record. Partial aggregation có thể giảm lượng dữ liệu shuffle, nhưng group state vẫn cần được kết hợp đúng.

### Các cách mô phỏng skew

- Một số key có tần suất lớn hơn nhiều key khác.
- Phân phối Zipf cho popularity theo rank.
- Phân phối Pareto hoặc log-normal cho kích thước/volume có đuôi dài.
- Một tenant hoặc region chiếm phần lớn traffic.
- Một trạng thái phổ biến áp đảo các trạng thái khác.

Không cần ép một phân phối toán học vào mọi domain. Nếu có histogram thực tế, hãy dùng nó. Nếu không, chọn một số mức skew có chủ đích và ghi rõ đây là stress profile.

## 7. Uniform, normal, log-normal và Zipf

Các phân phối giúp tạo dữ liệu có hình dạng khác nhau:

| Phân phối | Đặc điểm | Dùng để mô phỏng |
|---|---|---|
| Uniform | Mọi giá trị gần như đồng xác suất | Baseline cân bằng |
| Normal | Tập trung quanh trung bình | Đo kích thước/độ lệch quanh tâm khi phù hợp |
| Log-normal | Nhiều giá trị nhỏ, một số rất lớn | Payload, thời lượng, volume có đuôi phải |
| Zipf | Một số rank đầu xuất hiện rất thường xuyên | Hot keys, popularity, truy cập sản phẩm |
| Pareto | Một phần nhỏ chiếm tỷ lệ lớn tổng volume | Workload heavy-tail |

Normal distribution không phù hợp cho mọi field. ID thường không có ý nghĩa normal; status là categorical; size có thể lệch phải; request count có thể theo Zipf hoặc burst process.

### Zipf cho hot keys

Trong Zipf, xác suất chọn key giảm theo rank:

~~~text
P(rank = k) proportional to 1 / k^s
~~~

Tham số s càng lớn thì xác suất càng tập trung vào một số key đầu. Khi benchmark, nên ghi s, số key và seed để tái lập.

### Đuôi dài

Nếu mọi payload đều có 100 byte, benchmark không đại diện cho hệ thống có một số payload nhiều MB. Phân phối log-normal hoặc empirical histogram có thể tạo ra một nhóm payload lớn, làm lộ memory allocation, serialization và network bottleneck.

## 8. Tương quan giữa các field

Một lỗi phổ biến khi sinh dữ liệu tổng hợp là chọn từng cột độc lập. Dữ liệu thực tế thường có tương quan:

- Customer ở một region thường có currency tương ứng.
- Product thuộc category ảnh hưởng giá và tỷ lệ hoàn hàng.
- Order status tương quan với thời điểm tạo và payment timestamp.
- Tenant lớn có nhiều user và event hơn.
- Payload lớn có thể tập trung ở một loại event.

Nếu status, timestamp và amount được sinh độc lập, query kết hợp ba điều kiện có thể có selectivity rất khác production.

### Ví dụ tương quan

~~~text
customer.region = "NORTH"
    -> currency = "VND"
    -> product mix = mostly domestic
    -> average order value = lower range
~~~

Generator nên tạo entity trước, sau đó sinh các field phụ thuộc theo rule hoặc conditional distribution. Không nên chọn mọi field bằng random độc lập.

### Tương quan ảnh hưởng optimizer

Optimizer có thể ước lượng selectivity bằng cách nhân xác suất độc lập của các predicate. Nếu field tương quan mạnh, estimate có thể sai đáng kể.

Ví dụ status='CANCELLED' thường tập trung ở một số region. Ước lượng độc lập giữa status và region có thể đánh giá thấp hoặc cao số dòng thực tế. Benchmark cần có case tương quan để kiểm tra plan quality và cardinality estimation.

## 9. Join fanout và phân phối quan hệ

Độ lớn của join phụ thuộc cardinality và fanout:

- One-to-one: mỗi key có tối đa một match ở mỗi phía.
- One-to-many: một key bên trái có nhiều match bên phải.
- Many-to-many: cả hai phía có nhiều record cùng key.

Ví dụ một customer có 3 profile rows và 20 order rows do dữ liệu lịch sử chưa deduplicate. Join trực tiếp có thể tạo 60 dòng cho key đó. Một benchmark chỉ có one-to-one không thể bộc lộ vấn đề fanout.

### Thông tin nên đo trước benchmark

- Số distinct join key mỗi phía.
- Tỷ lệ key không có match.
- Phân phối số match trên mỗi key.
- Maximum và percentile của fanout.
- Số duplicate business key.
- Tỷ lệ null join key.

### Query cần benchmark

~~~sql
SELECT c.region, SUM(o.total)
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.created_at >= :start_time
GROUP BY c.region;
~~~

Thay đổi phân phối customer_id, created_at và region có thể làm cardinality intermediate khác nhau dù tổng row count giữ nguyên.

## 10. Locality, ordering và cache behavior

Hai file có cùng dữ liệu nhưng thứ tự vật lý khác nhau có thể tạo thời gian xử lý khác:

- Dữ liệu đã cluster theo join key.
- Dữ liệu được append theo thời gian.
- Index có locality tốt.
- Key ngẫu nhiên làm tăng random I/O.
- Một working set nhỏ vừa cache.
- Một working set lớn hơn cache nhiều lần.

Benchmark cần phân biệt:

### Warm cache và cold cache

Warm-cache benchmark đo trường hợp dữ liệu/metadata thường đã được cache. Cold-cache benchmark đo trường hợp cần đọc từ storage hoặc khởi tạo cache.

Không gọi benchmark là cold-cache nếu chỉ restart client mà không làm sạch cache liên quan. Cần mô tả cache nào được reset: application cache, OS page cache, database buffer pool, JVM JIT hoặc connector cache.

### Clustered và randomized data

Tạo hai dataset cùng distribution nhưng khác ordering:

- Clustered theo key/time.
- Randomized/shuffled.

So sánh để hiểu lợi ích locality và độ nhạy của access path. Nếu production ingest theo thời gian, dataset random hoàn toàn có thể đánh giá sai compression và range scan.

## 11. Phân phối thời gian và burst

Workload thực tế thường không đến đều:

- Giờ cao điểm.
- Batch job chạy cùng thời điểm.
- Burst do retry hoặc reconnect.
- Seasonal event.
- Một tenant phát sinh đột biến.
- Event đến muộn hoặc sai thứ tự.

Benchmark với fixed rate đều có ích cho baseline, nhưng cần thêm burst profile:

~~~text
steady: 500 requests/second
burst:  2,000 requests/second for 30 seconds
idle:   100 requests/second
~~~

Các con số chỉ là ví dụ minh họa. Chọn rate theo SLO và traffic quan sát được.

### Temporal data shape

Với event/query theo thời gian, dữ liệu nên có:

- Timestamps phân bố theo khoảng.
- Hot window với nhiều event.
- Late/out-of-order events.
- Khoảng thời gian không có event.
- Duplicate event ID do retry.
- Một số tenant/partition có burst riêng.

Điều này giúp đánh giá window aggregation, watermark, incremental computation và state store.

## 12. Sinh dữ liệu tổng hợp có kiểm soát

Synthetic data hữu ích khi dữ liệu thật không thể chia sẻ hoặc cần tạo quy mô lớn hơn. Nhưng generator cần được thiết kế theo domain và có thể tái lập.

### Generator theo schema và quan hệ

Một generator nên khai báo:

- Số entity và record.
- Cardinality của field.
- Distribution cho từng field.
- Quan hệ giữa các bảng.
- Tỷ lệ null và duplicate.
- Tỷ lệ record không hợp lệ nếu đang test validation.
- Thời gian và ordering.
- Seed và version generator.

### Tạo key và quan hệ tham chiếu

Tạo customers trước, sau đó tạo orders tham chiếu customer_id. Nếu cần orphan records, sinh một tỷ lệ nhỏ có kiểm soát để test validation hoặc left join.

### Ví dụ SQL profile

Trước khi chạy benchmark, thu thập profile:

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT customer_id) AS customer_cardinality,
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS null_customer_rows
FROM orders;
~~~

FILTER trong aggregate có thể khác cú pháp theo dialect. Với database không hỗ trợ, dùng SUM(CASE WHEN ... THEN 1 ELSE 0 END).

Đo top keys:

~~~sql
SELECT customer_id, COUNT(*) AS frequency
FROM orders
GROUP BY customer_id
ORDER BY frequency DESC
FETCH FIRST 20 ROWS ONLY;
~~~

Đo percentiles hoặc histogram theo công cụ và dialect của database. Không chỉ ghi average; cần biết p50, p95, p99 và max của số record mỗi key.

### Generator phải kiểm tra chính nó

Sau khi sinh, chạy profiling để xác nhận:

- Row count đúng.
- Cardinality đúng trong sai số cho phép.
- Skew đúng profile mục tiêu.
- Correlation được giữ.
- Referential integrity đúng.
- Null/duplicate ratio đúng.
- Tổng kích thước gần mục tiêu.

Không tin rằng generator tạo đúng phân phối chỉ vì code có tên zipf hoặc lognormal. Đo output thực tế.

## 13. Dùng production data một cách an toàn

Dữ liệu production thường là nguồn tốt nhất để hiểu distribution và correlation, nhưng có thể chứa thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu nhạy cảm.

Các cách tiếp cận:

- Dùng aggregate statistics thay vì row-level records.
- Mask hoặc tokenize identifier.
- Generalize timestamp hoặc địa chỉ khi cần.
- Loại bỏ payload và field không cần cho workload.
- Giữ phân phối và quan hệ mà không giữ giá trị nhận dạng.
- Tạo synthetic records dựa trên histogram/correlation đã tổng hợp.

Anonymization cần được đánh giá theo nguy cơ tái nhận dạng. Hash một email không tự động biến dữ liệu thành vô danh nếu không gian giá trị nhỏ hoặc có thể dò ngược.

### Những đặc tính cần giữ khi ẩn danh

Nếu benchmark join theo customer_id, thay identifier bằng token ổn định để cùng một customer vẫn join được. Nếu mỗi record được thay bằng ID random độc lập, join cardinality và fanout sẽ bị phá hỏng.

Nếu cần đo range query, có thể cần giữ quan hệ thứ tự hoặc phân phối thời gian nhưng làm dịch/chuyển đổi mốc theo cách bảo toàn khoảng cách có chủ đích. Hãy ghi rõ transformation và các đặc tính nó làm thay đổi.

## 14. Workload cho SQL và query optimizer

SQL benchmark nên bao gồm nhiều shape:

| Query shape | Điều cần bộc lộ |
|---|---|
| Point lookup | Index lookup và cache |
| Range scan | Ordering, partition pruning và I/O |
| Low-selectivity filter | Scan strategy |
| High-selectivity filter | Index/bitmap/filter pushdown |
| One-to-many join | Fanout |
| Many-to-many join | Intermediate row explosion |
| Group by low cardinality | Một số group lớn |
| Group by high cardinality | Nhiều group và hash memory |
| Sort/top-k | Memory, spill và limit optimization |
| Multi-predicate query | Correlation và estimate |

### Đọc execution plan

~~~sql
EXPLAIN ANALYZE
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

So sánh:

- Estimated rows và actual rows.
- Estimated cost và elapsed time.
- Scan type và partition pruning.
- Join order và join algorithm.
- Sort/hash spill.
- Rows removed by filter.
- Bytes read và buffer hit/miss nếu database cung cấp.

Sai lệch lớn giữa estimated và actual cardinality là tín hiệu cần xem lại statistics hoặc correlation assumptions.

### Parameter-sensitive plan

Một query với status hiếm có thể phù hợp index scan; status phổ biến có thể phù hợp sequential scan. Benchmark nên chạy nhiều parameter value theo distribution thực tế, không chỉ một giá trị cố định.

## 15. Workload cho Java Stream và pipeline

Java Stream benchmark phụ thuộc vào:

- Collection size.
- Object size và layout.
- Primitive hay boxed value.
- Tỷ lệ filter pass.
- Chi phí function map.
- Stateful operation như sorted/distinct.
- Sequential hay parallel.
- Allocation và garbage collection.

### Các profile nên có

- Dataset nhỏ vừa cache.
- Dataset lớn hơn LLC/heap working set.
- Filter selectivity thấp và cao.
- Duplicate rate thấp và cao.
- Object nhẹ và object chứa payload lớn.
- Sorted và randomized input.
- Pipeline map/filter đơn giản và pipeline có state.

### JMH benchmark

JMH giúp kiểm soát warm-up, measurement iteration và fork:

~~~java
@State(Scope.Thread)
public class StreamBenchmark {
    @Param({"1000", "1000000"})
    int size;

    List<Integer> values;

    @Setup
    public void setup() {
        values = IntStream.range(0, size)
            .boxed()
            .toList();
    }

    @Benchmark
    public long sequentialFilterMap() {
        return values.stream()
            .filter(value -> (value & 7) == 0)
            .mapToLong(value -> value * 3L)
            .sum();
    }
}
~~~

Đây là baseline minh họa với phân phối đều theo range. Muốn mô phỏng skew, hãy tạo dataset trong setup theo distribution có chủ đích và giữ seed cố định. Không tạo dữ liệu trong phần benchmark method nếu mục tiêu là đo pipeline.

### Tránh benchmark sai

- Không chỉ chạy một lần.
- Không bỏ warm-up với JIT runtime.
- Không dùng kết quả chưa được consume.
- Không để dead-code elimination loại phép tính.
- Không so sequential và parallel với dataset quá nhỏ.
- Không tạo object/test data trong vùng đo nếu không thuộc workload.
- Không chỉ báo average; xem distribution và allocation.

## 16. Workload cho logic engine và constraint solver

Với rule engine và constraint solver, row count không phải thước đo duy nhất. Chi phí có thể phụ thuộc mạnh vào cấu trúc đồ thị, số biến, số ràng buộc, độ chặt của constraint và mức độ tương tác.

### Logic/rule engine

Tạo profile theo:

- Số fact.
- Số rule.
- Số predicate mỗi rule.
- Số join giữa fact pattern.
- Tỷ lệ rule match.
- Số fact trùng.
- Hot entity được nhiều rule tham chiếu.
- Tần suất cập nhật fact.

Một dataset có nhiều fact nhưng mỗi fact độc lập có thể dễ hơn dataset nhỏ với nhiều quan hệ nối chéo.

### Constraint solver

Tạo profile theo:

- Số biến và domain size.
- Số constraint.
- Constraint density.
- Tỷ lệ SAT/UNSAT.
- Mức độ khó của instance.
- Symmetry và số nghiệm.
- Mức độ chặt của constraint.
- Thời gian timeout và memory limit.

Không benchmark solver chỉ bằng số constraint. Hai model có cùng số biến/ràng buộc có thể khác độ khó nhiều bậc.

### Bộ instance

Chia thành:

- Instance dễ có nghiệm.
- Instance khó có nghiệm.
- Instance vô nghiệm do xung đột cục bộ.
- Instance vô nghiệm cần suy luận sâu.
- Instance nhiều nghiệm.
- Instance timeout/UNKNOWN theo budget.

Ghi lại model generator, seed, solver version, configuration và trạng thái SAT/UNSAT/UNKNOWN. Không tính UNKNOWN như một nghiệm hoặc như UNSAT.

## 17. Workload cho desired-state controller

Desired-state engine cần benchmark theo số resource và mức độ drift:

- Không có drift: phần lớn reconcile là no-op.
- Drift nhỏ: một tỷ lệ thấp resource cần update.
- Drift lớn: nhiều resource lệch cấu hình.
- Resource churn: tạo/xóa liên tục.
- Duplicate events: cùng notification đến nhiều lần.
- API latency cao hoặc lỗi tạm thời.
- Một tenant/namespace có số resource vượt trội.

### Những chỉ số cần đo

- Reconcile cycles/second.
- Thời gian một vòng reconcile.
- Số API call trên mỗi resource.
- Tỷ lệ no-op/create/update/delete.
- Queue depth và work backlog.
- Retry và error rate.
- Thời gian hội tụ sau một thay đổi.
- API throttling và rate-limit wait.

Nếu desired và observed state đã khớp, controller nên có chi phí thấp. Nếu một resource thay đổi, không nên tính lại hoặc cập nhật toàn bộ resource không liên quan trừ khi semantics yêu cầu.

## 18. Đo throughput, latency và resource

Không có một metric duy nhất mô tả hiệu năng.

| Metric | Câu hỏi |
|---|---|
| Throughput | Xử lý được bao nhiêu request/record mỗi giây? |
| p50 latency | Trường hợp điển hình nhanh đến đâu? |
| p95/p99 latency | Tail request chậm đến mức nào? |
| CPU utilization | Có bị giới hạn bởi compute không? |
| Peak/steady memory | Working set có vừa giới hạn không? |
| Allocation/GC | Runtime có tạo quá nhiều object không? |
| I/O throughput | Storage có phải bottleneck không? |
| Network bytes/latency | Shuffle hoặc remote source có đắt không? |
| Queue depth | Workload có tích tụ không? |
| Error/timeout rate | Tải có làm giảm độ tin cậy không? |

### Throughput và latency có quan hệ

Khi concurrency tăng, throughput thường tăng tới điểm bão hòa. Sau đó queue và latency có thể tăng nhanh trong khi throughput gần như không tăng.

Vì vậy, benchmark cần ghi cả offered load, completed throughput, concurrency và latency. Nếu client tự giảm tốc khi server chậm, test có thể che giấu overload.

### Tail latency

Average có thể che giấu một số partition hoặc request rất chậm. Với distributed query, tổng query thường chờ worker chậm nhất. Hãy đo p95/p99 và thời gian của từng stage/partition nếu công cụ hỗ trợ.

## 19. Benchmark protocol có thể tái lập

Một protocol cần ghi:

- Dataset version và generator version.
- Row count, cardinality, skew profile và data size.
- Workload mix và parameter distribution.
- Hardware/VM/container limits.
- Runtime, database, JVM và engine versions.
- Index, partition và statistics state.
- Cache condition.
- Warm-up duration.
- Measurement duration và số lần lặp.
- Concurrency và arrival rate.
- Seed và configuration.

### Warm-up và steady state

JIT compilation, connection pool, query plan cache và storage cache có thể khiến các lần chạy đầu chậm hơn. Định nghĩa rõ có đo cold start hay steady state.

### Lặp và báo cáo phân phối

Chạy đủ nhiều lần để quan sát variance. Báo median, p95/p99 hoặc confidence interval phù hợp; ghi cả số lần lặp và cách loại outlier nếu có. Không xóa outlier chỉ vì nó làm kết quả xấu.

### Open-loop và closed-loop load

- **Closed-loop:** client gửi request tiếp theo sau khi request trước hoàn tất. Cách này phù hợp để đo throughput ở một số mức concurrency, nhưng khi server chậm, tốc độ gửi tự giảm nên có thể che giấu hàng đợi và latency ở mức tải mục tiêu.
- **Open-loop:** request được phát theo lịch hoặc arrival rate định trước, độc lập với thời gian hoàn tất request trước. Cách này giúp quan sát hệ thống khi offered load được giữ ổn định, kể cả lúc server bắt đầu quá tải.

Với open-loop, cần ghi thời điểm request dự kiến được gửi và thời điểm thực sự gửi/hoàn tất để tránh coordinated omission: khoảng thời gian client bị chặn không phát request có thể khiến histogram bỏ sót latency mà người dùng đáng lẽ phải chịu. Load generator cũng phải đủ năng lực; nếu chính client benchmark bị bão hòa, kết quả không còn phản ánh server.

### A/B so sánh

Khi so optimizer version A và B:

- Dùng cùng dataset và workload.
- Giữ phần cứng và configuration tương đương.
- Đổi thứ tự chạy hoặc xen kẽ A/B để giảm bias theo thời gian.
- Kiểm tra result equivalence.
- Ghi plan diff và resource diff.

## 20. Phân tích scaling và bottleneck

Vẽ hoặc ghi bảng thời gian/throughput theo dataset size và concurrency.

### Nhận diện dấu hiệu

- CPU cao, I/O thấp: compute-bound hoặc serialization.
- I/O cao, CPU thấp: storage-bound.
- Network cao: shuffle/remote source/partition exchange.
- Memory tăng nhanh: hash state, high cardinality hoặc materialization.
- GC cao: allocation pressure hoặc object churn.
- Một worker chậm: skew hoặc data locality.
- Queue tăng liên tục: offered load vượt capacity.
- Plan thay đổi bất ngờ: statistics hoặc parameter sensitivity.

### Amdahl và giới hạn song song

Thêm worker không làm mọi phần nhanh lên. Một phần tuần tự như planning, coordinator, single hot key hoặc commit có thể giới hạn speedup. Benchmark scale-out cần đo utilization từng worker và phần công việc không song song hóa.

### Đừng chỉ nhìn tổng runtime

Một query chậm có thể do scan, join, sort, network hoặc sink. Explain Analyze, stage metrics và per-partition stats giúp định vị bottleneck trước khi thay optimizer rule.

## 21. Sampling và bảo toàn tính đại diện

Sampling giúp thu nhỏ dữ liệu production, nhưng sample ngẫu nhiên đơn giản có thể làm mất heavy hitters, rare categories hoặc quan hệ hiếm nhưng quan trọng.

### Random sampling

Phù hợp khi muốn ước lượng phân phối tổng thể và dữ liệu không có nhiều nhóm hiếm cần giữ.

### Stratified sampling

Chia theo tenant, region, status hoặc size bucket rồi lấy mẫu trong từng nhóm. Cách này giữ được nhóm nhỏ có ý nghĩa.

### Heavy-hitter preservation

Giữ toàn bộ hoặc một tỷ lệ lớn của top keys, sau đó lấy mẫu phần còn lại. Nếu bỏ top key, benchmark join/aggregate có thể trở nên quá dễ.

### Referential sampling

Khi lấy mẫu bảng có quan hệ foreign key, cần lấy các bản ghi liên quan để join vẫn có cardinality thực tế. Lấy mẫu hai bảng độc lập có thể phá tỷ lệ match.

### Ghi rõ sampling method

Dataset benchmark phải đi kèm mô tả:

- Sampling frame.
- Sampling ratio.
- Stratification key.
- Heavy hitter policy.
- Cách bảo toàn quan hệ.
- Những distribution bị thay đổi.

Không gọi một sample là representative nếu không đo lại các thống kê sau sampling.

## 22. So sánh dữ liệu tổng hợp và dữ liệu thật

| Tiêu chí | Synthetic | Production-derived/anonymized |
|---|---|---|
| Quy mô tùy chỉnh | Rất linh hoạt | Phụ thuộc nguồn |
| Privacy | Dễ kiểm soát hơn nếu không dùng record thật | Cần anonymization và đánh giá rủi ro |
| Phân phối | Chỉ đúng nếu generator được thiết kế tốt | Thường phản ánh thực tế hơn |
| Correlation | Phải mô hình hóa | Có thể giữ từ dữ liệu nguồn |
| Rare event | Có thể chủ động tạo | Có thể thiếu nếu sample nhỏ |
| Reproducibility | Seed/version rõ | Cần snapshot và transformation version |

Thực tế thường kết hợp hai cách: dùng statistics tổng hợp từ production để hiệu chỉnh generator, sau đó tạo synthetic dataset ở nhiều quy mô.

## 23. Những sai lầm thường gặp

**Chỉ tăng row count nhưng giữ phân phối đều.** Không mô phỏng hot key, skew và fanout. Thêm profile lệch có kiểm soát.

**Sinh các cột độc lập.** Làm mất correlation và khiến selectivity estimate sai. Dùng conditional generator.

**Chỉ benchmark một parameter.** Không phát hiện parameter-sensitive plan. Chọn parameter theo distribution.

**Chỉ đo average latency.** Bỏ qua tail và straggler. Ghi p95/p99 và per-stage metrics.

**Dùng working set vừa cache cho mọi bài test.** Không phát hiện storage bottleneck. Có warm/cold profile rõ.

**Đo cả thời gian sinh dữ liệu trong query benchmark.** Trộn generator cost với execution cost. Tách setup và measurement.

**So sánh hai phiên bản trên dataset khác nhau.** Kết quả không có ý nghĩa. Cố định dataset/version/seed.

**Không kiểm tra kết quả.** Query nhanh vì bỏ sót record vẫn là sai. So sánh output hoặc invariant.

**Sample độc lập các bảng liên quan.** Phá join fanout và tỷ lệ match. Sampling theo quan hệ.

**Dùng dữ liệu nhạy cảm không kiểm soát.** Benchmark không cần lộ danh tính. Dùng aggregate statistics và anonymized/synthetic data.

**Kết luận từ một lần chạy.** Bị ảnh hưởng bởi cache, background load và JIT. Lặp lại và ghi môi trường.

## 24. Quy trình xây dựng benchmark đại diện

1. Xác định quyết định cần hỗ trợ: so sánh optimizer, chọn engine, capacity planning hay tìm giới hạn.
2. Thu thập workload mix và các query/operation tiêu biểu.
3. Profile row count, cardinality, selectivity, skew, fanout, null và payload size.
4. Xác định temporal pattern, locality, cache và concurrency.
5. Chọn synthetic, anonymized production data hoặc kết hợp.
6. Sinh nhiều scale tier và workload profiles.
7. Kiểm tra thống kê dataset sau khi tạo/sampling.
8. Chạy correctness check trước benchmark.
9. Chạy warm-up/cold-start theo protocol đã chọn.
10. Đo throughput, latency distribution và resource.
11. Phân tích execution plan, skew và bottleneck.
12. Lặp lại trên cùng điều kiện và lưu artifact/configuration.
13. Viết rõ giới hạn của kết quả và những workload chưa được mô phỏng.

## 25. Ví dụ benchmark plan cho query khai báo

Giả sử hệ thống báo cáo doanh thu theo vùng và thời gian.

### Dataset profiles

| Profile | Rows | Customer cardinality | Skew | Mục tiêu |
|---|---:|---:|---|---|
| Small | 100 nghìn | 20 nghìn | Thấp | Smoke và plan sanity |
| Medium | 10 triệu | 1 triệu | Vừa | Scale trend |
| Production-like | 100 triệu | 5 triệu | Hot 1% tạo 25% order | Query behavior thực tế |
| Stress | 300 triệu | 10 triệu | Hot 0,1% tạo 40% order | Memory/skew limit |

Các con số là profile ví dụ, không phải chuẩn chung. Cần thay bằng quy mô và thống kê của hệ thống đang kiểm thử.

### Workload

- 40% query theo customer.
- 30% query theo khoảng thời gian.
- 20% group by region/status.
- 10% report join nhiều bảng.
- Parameter chọn từ distribution thực tế.
- Concurrency 1, 8, 32 và mức cao hơn theo capacity mục tiêu.

### Metrics

- p50/p95/p99 latency.
- Completed queries/second.
- CPU và memory peak.
- Rows scanned và rows returned.
- Hash/sort spill.
- Network shuffle.
- Estimated/actual cardinality.
- Error/timeout rate.

### Acceptance criteria

Định nghĩa trước ngưỡng chấp nhận theo SLO: p95 tối đa, throughput tối thiểu, memory budget, error rate và độ chính xác kết quả. Không đặt ngưỡng sau khi đã xem số liệu chỉ để hợp thức hóa kết quả.

## 26. Tự kiểm tra mức độ hiểu

1. Vì sao tăng row count đồng đều chưa đủ để tạo performance dataset đại diện?
2. Cardinality khác selectivity như thế nào?
3. Hot key ảnh hưởng hash join và aggregate ra sao?
4. Vì sao cần giữ tương quan giữa các field khi sinh dữ liệu?
5. Uniform, Zipf và log-normal phù hợp với loại dữ liệu nào?
6. Join fanout có thể làm intermediate result tăng như thế nào?
7. Phân biệt warm-cache và cold-cache benchmark.
8. Vì sao sampling độc lập hai bảng có thể phá tính đại diện?
9. Những thông tin nào cần ghi để benchmark có thể tái lập?
10. Vì sao p95/p99 và per-partition metrics quan trọng?
11. Workload solver cần mô tả gì ngoài số biến và số constraint?
12. Làm sao đánh giá desired-state controller khi phần lớn reconcile là no-op?

Đánh giá hiệu năng đáng tin cậy cần dữ liệu phản ánh cả quy mô lẫn cấu trúc. Hãy mô tả cardinality, skew, correlation, fanout, locality và temporal pattern; kết hợp chúng với workload mix và concurrency; sau đó đo latency distribution, throughput và resource trên nhiều scale tier. Dataset càng gần hành vi thật thì kết luận càng hữu ích, nhưng mọi giới hạn của sampling, generator và môi trường vẫn cần được ghi rõ để người đọc hiểu benchmark đang chứng minh điều gì.
