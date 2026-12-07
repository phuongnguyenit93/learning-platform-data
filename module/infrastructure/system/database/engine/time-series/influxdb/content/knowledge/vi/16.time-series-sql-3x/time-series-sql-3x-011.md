# EXPLAIN, EXPLAIN ANALYZE và đọc kế hoạch thực thi khi được hỗ trợ

> **Chương:** SQL thời gian (3.x)  
> **Phạm vi:** Dùng EXPLAIN để xem cách InfluxDB 3 dự định thực hiện truy vấn; dùng EXPLAIN ANALYZE để đo truy vấn thực tế; đọc logical plan, physical plan, scan nodes, filter pushdown, deduplication, aggregation, repartition và runtime metrics. Phân biệt SQL plan của InfluxDB 3 với EXPLAIN/EXPLAIN ANALYZE của InfluxQL.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa logical plan, physical plan và runtime metrics.
2. Chọn EXPLAIN, EXPLAIN VERBOSE, EXPLAIN ANALYZE hay EXPLAIN ANALYZE VERBOSE.
3. Hiểu EXPLAIN không chạy câu SELECT, trong khi EXPLAIN ANALYZE thực thi truy vấn để thu thập số đo.
4. Đọc kết quả SQL plan dạng bảng gồm plan_type và plan.
5. Đọc cây physical plan từ leaf nodes lên root node, theo chiều dữ liệu đi lên.
6. Nhận biết các node ParquetExec, RecordBatchesExec, DeduplicateExec, FilterExec, ProjectionExec, AggregateExec, RepartitionExec và SortExec.
7. Dùng output_rows, bytes_scanned, elapsed_compute, pruning metrics và thời gian scan để tìm nút thắt.
8. Phân biệt plan của SQL (DataFusion) với plan iterator/cursor của InfluxQL.
9. Đối chiếu khác biệt giữa InfluxDB 3 Core, Enterprise và các dịch vụ Cloud/Clustered; không mặc định mọi phiên bản có cùng chi tiết plan.

## 2. Vì sao cần xem execution plan?

Một câu SQL có thể ngắn nhưng phải đọc nhiều file Parquet, quét nhiều row groups, khử trùng lặp dữ liệu giữa phần đã persist và dữ liệu mới ingest, phân phối lại hàng giữa nhiều partition rồi mới aggregate hoặc sort. Execution plan giúp nhìn thấy những bước đó.

Ví dụ dashboard lấy nhiệt độ trung bình mỗi thiết bị trong 15 phút:

~~~sql
SELECT
    site,
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY site, device_id
ORDER BY device_id;
~~~

Kết quả có thể chỉ vài chục hàng. Tuy nhiên, nếu bộ máy phải đọc nhiều file, nhiều cột, dữ liệu trùng vùng thời gian hoặc sắp xếp một tập lớn trước khi trả kết quả, query vẫn có thể chậm.

Execution plan trả lời các câu hỏi:

- Nguồn dữ liệu nào được đọc?
- Những cột nào được lấy từ storage?
- Điều kiện thời gian/tag được đẩy xuống scan hay lọc sau khi đọc?
- Có bao nhiêu nhánh scan chạy song song?
- Có phải khử trùng lặp giữa file Parquet và dữ liệu ingest gần đây không?
- Aggregate có được chia thành partial và final stages không?
- Có bước sort hoặc repartition tốn kém không?
- Bao nhiêu hàng được tạo ở mỗi bước và mất bao lâu?

Plan là công cụ chẩn đoán. Nó không tự sửa query, không đảm bảo một plan cụ thể luôn nhanh hơn và không thay thế việc kiểm tra kết quả đúng nghiệp vụ.

## 3. Ba lớp thông tin: logical, physical và runtime

| Lớp | Trả lời câu hỏi | Nội dung thường thấy |
|---|---|---|
| Logical plan | SQL được diễn giải thành các thao tác logic nào? | TableScan, Filter, Projection, Aggregate, Sort |
| Physical plan | Các thao tác logic được triển khai bằng execution nodes nào? | ParquetExec, FilterExec, AggregateExec, RepartitionExec |
| Runtime metrics | Khi thực thi, mỗi bước đã xử lý bao nhiêu dữ liệu và mất bao lâu? | output_rows, bytes_scanned, elapsed_compute, scan/open times |

Có thể hình dung:

~~~mermaid
flowchart TD
    A["SQL statement"] --> B["Logical plan"]
    B --> C["Optimizer"]
    C --> D["Physical plan"]
    D --> E["Execute"]
    E --> F["Runtime metrics"]
    F --> G["Phân tích scan, filter, aggregate, sort"]
~~~

Logical plan mô tả ý định của truy vấn sau khi parse và phân tích. Physical plan cho biết engine định dùng những node nào để thực hiện. Runtime metrics chỉ xuất hiện khi query thực sự chạy, ví dụ với EXPLAIN ANALYZE.

Không đồng nhất logical plan với physical plan. Hai truy vấn có thể có cùng logical plan nhưng physical plan khác nhau do dữ liệu, phân vùng, trạng thái ingest, cấu hình hoặc phiên bản engine.

## 4. EXPLAIN và EXPLAIN ANALYZE khác nhau thế nào?

### 4.1. EXPLAIN — xem kế hoạch, không thực thi SELECT

Trong SQL của InfluxDB 3:

~~~sql
EXPLAIN
SELECT
    site,
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY site, device_id;
~~~

EXPLAIN trả logical plan và physical plan. Nó không chạy câu SELECT, nên không có runtime counters thực tế cho lần thực thi đó. Đây là bước đầu ít tốn kém để xem projection, filter, scan, aggregate và sort được lập kế hoạch ra sao.

### 4.2. EXPLAIN VERBOSE — thêm chi tiết kế hoạch

~~~sql
EXPLAIN VERBOSE
SELECT
    device_id,
    max(temperature_c) AS peak_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY device_id;
~~~

VERBOSE yêu cầu thêm chi tiết. Nội dung có thể gồm thông tin bổ sung của plan và danh sách file scan. Dùng khi plan thường bị rút gọn hoặc cần điều tra sâu hơn. Kết quả verbose có thể dài, chứa đường dẫn file nội bộ và nên được làm sạch trước khi chia sẻ ra ngoài tổ chức.

### 4.3. EXPLAIN ANALYZE — chạy truy vấn và đo runtime

~~~sql
EXPLAIN ANALYZE
SELECT
    site,
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY site, device_id;
~~~

EXPLAIN ANALYZE thực thi statement rồi trả plan có gắn runtime metrics như số hàng đầu ra và thời gian xử lý. Đây là cách kiểm tra query đã thực sự làm gì trên dữ liệu hiện tại.

### 4.4. EXPLAIN ANALYZE VERBOSE — đo và xem chi tiết sâu

~~~sql
EXPLAIN ANALYZE VERBOSE
SELECT
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY device_id
ORDER BY device_id;
~~~

Biến thể này thực thi truy vấn, trả runtime metrics, các intermediate physical plans và thông tin chi tiết hơn, ví dụ đường dẫn các file Parquet đã scan. Dùng khi cần hiểu optimizer đã thêm/bỏ node nào hoặc cần điều tra file-level behavior.

### 4.5. Chọn lệnh theo mục đích

| Nhu cầu | Lệnh | Có thực thi SELECT? |
|---|---|---:|
| Xem cấu trúc logic và vật lý | EXPLAIN | Không |
| Xem thêm chi tiết plan | EXPLAIN VERBOSE | Không |
| Đo số hàng/thời gian thực tế | EXPLAIN ANALYZE | Có |
| Đo và xem intermediate plans/file details | EXPLAIN ANALYZE VERBOSE | Có |

**Cảnh báo vận hành:** EXPLAIN ANALYZE thực thi truy vấn. Hãy chỉ chạy trên SELECT có time range và projection đã kiểm soát, nhất là trên dữ liệu production. Không dùng nó như một lệnh “chỉ xem plan” và không thử với truy vấn nặng trên phạm vi lịch sử rất lớn khi chưa ước lượng chi phí.

## 5. Chạy EXPLAIN bằng CLI

Với InfluxDB 3 Core, ví dụ dùng CLI và chỉ định database:

~~~bash
influxdb3 query \
  --database sensor_lab \
  "EXPLAIN
   SELECT device_id, avg(temperature_c)
   FROM factory_metrics
   WHERE time >= now() - INTERVAL '15 minutes'
   GROUP BY device_id"
~~~

Đo runtime:

~~~bash
influxdb3 query \
  --database sensor_lab \
  "EXPLAIN ANALYZE
   SELECT device_id, avg(temperature_c)
   FROM factory_metrics
   WHERE time >= now() - INTERVAL '15 minutes'
   GROUP BY device_id"
~~~

Đối với InfluxDB 3 Enterprise, Core và các dịch vụ Cloud, host, token, database và API/query interface phụ thuộc sản phẩm. Dùng đúng endpoint/CLI/client được tài liệu của deployment hướng dẫn; không copy host mặc định của Core sang Cloud.

Nếu chạy InfluxQL trên CLI hỗ trợ language option, chỉ định rõ dialect:

~~~bash
influxdb3 query \
  --database sensor_lab \
  --language influxql \
  'EXPLAIN SELECT MEAN("temperature_c") FROM "factory_metrics" WHERE time >= now() - 15m'
~~~

Không trộn cú pháp SQL như INTERVAL '15 minutes' vào InfluxQL. InfluxQL dùng duration literal như 15m và có plan format khác.

## 6. Đọc EXPLAIN report của SQL

Kết quả SQL EXPLAIN thường có hai cột:

| plan_type | Ý nghĩa |
|---|---|
| logical_plan | Cây thao tác logic |
| physical_plan | Cây execution nodes thực tế được lập kế hoạch |

Ví dụ rút gọn:

~~~text
plan_type       plan
logical_plan    Projection: device_id, AVG(temperature_c)
                  Aggregate: groupBy=[device_id]
                    TableScan: factory_metrics projection=[device_id, temperature_c]

physical_plan   ProjectionExec
                  AggregateExec: mode=FinalPartitioned
                    RepartitionExec: partitioning=Hash(device_id)
                      AggregateExec: mode=Partial
                        ParquetExec: projection=[device_id, temperature_c]
~~~

Đây là ví dụ minh họa cấu trúc, không phải output cố định cho mọi release hoặc dataset.

### 6.1. Đọc cây từ dưới lên

Plan thường được trình bày như cây lộn ngược:

- Các node thụt vào sâu nhất là leaf nodes, nơi bắt đầu lấy dữ liệu.
- Dữ liệu đi từ leaf lên các node cha.
- Root node ở trên cùng đại diện cho bước cuối cùng tạo kết quả.

Đừng đọc cây từ root xuống như một danh sách tuần tự từ trên xuống. Để hiểu luồng dữ liệu, bắt đầu từ các scan nodes ở dưới và đi lên từng node.

### 6.2. Logical plan: các node thường gặp

| Node logic | Ý nghĩa | Câu hỏi cần đặt ra |
|---|---|---|
| TableScan | Đọc một table/measurement | Có giới hạn thời gian và cột cần thiết không? |
| Filter | Lọc hàng theo điều kiện | Điều kiện thời gian/tag có được đưa gần scan không? |
| Projection | Chọn/tính cột đầu ra | Có đang lấy thừa cột không? |
| Aggregate | GROUP BY và hàm tổng hợp | Có gom đúng dimensions không? |
| Sort | Sắp xếp kết quả | ORDER BY có thực sự cần thiết không? |

Logical plan cho thấy engine đã hiểu câu SQL như thế nào. Ví dụ, nếu truy vấn yêu cầu AVG theo device_id, cần thấy Aggregate với groupBy phù hợp; nếu điều kiện WHERE bị thiếu trong plan, hãy kiểm tra lại SQL và cách viết predicate.

## 7. Physical plan: các node đọc và xử lý dữ liệu

Physical plan là nơi thấy engine dự định đọc storage và biến đổi các batch dữ liệu như thế nào.

### 7.1. ParquetExec — đọc file đã persist

ParquetExec là scan node đọc dữ liệu từ file Parquet trong object storage. Đây thường là nguồn dữ liệu lịch sử đã được persist.

Thông tin quan trọng:

- file_groups: cách các file được chia thành nhóm xử lý; các nhóm có thể được đọc song song.
- projection: danh sách cột mà scan cần đọc/trả lên.
- predicate: điều kiện lọc được gắn với scan nếu planner hỗ trợ.
- pruning_predicate: điều kiện dùng thống kê file/row group để bỏ qua dữ liệu không thể khớp.
- output_ordering: thứ tự dữ liệu mà scan có thể bảo toàn.

Nếu query chỉ cần time, device_id và temperature_c, projection chỉ nên yêu cầu những cột đó. SELECT * trên table rộng làm tăng số cột phải đọc và xử lý.

### 7.2. RecordBatchesExec — dữ liệu mới ingest chưa persist

Trong các plan có node này, RecordBatchesExec đọc các record batches mới ingest nhưng chưa được ghi thành file Parquet. Đây là đường dữ liệu gần realtime/leading edge.

Sự hiện diện của node không tự động là lỗi. Query có thể cần đọc đồng thời:

- Parquet files chứa dữ liệu đã persist.
- Record batches chứa dữ liệu mới.

Nếu hai nguồn có khoảng thời gian chồng lấn, planner có thể thêm bước deduplication trước khi trả kết quả.

### 7.3. DeduplicateExec — xử lý dữ liệu vùng thời gian chồng lấn

DeduplicateExec loại các bản ghi trùng lặp giữa những nguồn scan có thể chồng lấn, ví dụ Parquet files và dữ liệu chưa persist từ ingester.

Không kết luận có duplicate thực tế chỉ vì plan có DeduplicateExec. Node này có thể được thêm vì:

- File Parquet có time ranges chồng lấn nhau.
- Dữ liệu mới ingest trùng vùng thời gian với file đã persist.
- Compactor chưa hợp nhất nhiều file nhỏ/overlap.

Nếu plan có nhiều nhánh DeduplicateExec và query chậm, kiểm tra file overlap, compaction và workload của compactor trước khi quy lỗi cho câu SQL.

### 7.4. FilterExec — lọc hàng

FilterExec áp dụng predicate lên dữ liệu. Cần phân biệt:

- Filter được thể hiện trong scan node: storage/scan có thể dùng predicate để giới hạn dữ liệu đọc.
- FilterExec nằm phía trên scan: một bước lọc được thực hiện sau khi scan đã tạo input rows.

Một predicate có thể vừa tham gia pruning ở scan vừa có FilterExec để bảo đảm điều kiện chính xác. Vì vậy chỉ nhìn thấy FilterExec không đủ để kết luận pushdown thất bại; hãy xem thêm predicate, pruning_predicate và runtime metrics.

### 7.5. ProjectionExec — chọn hoặc tính cột

ProjectionExec tạo các cột cần cho bước tiếp theo. So sánh projection ở scan với SELECT list:

- Nếu scan đọc nhiều cột hơn kết quả cần, kiểm tra SELECT *, biểu thức hoặc điều kiện khiến cột đó cần thiết.
- Projection gần scan giúp giảm dữ liệu truyền qua các node tiếp theo.
- Projection ở root thường tạo shape cuối cùng của kết quả.

### 7.6. AggregateExec — tổng hợp song song

AggregateExec thường có nhiều mode:

- Partial: mỗi partition/stream tính aggregate một phần.
- FinalPartitioned: tổng hợp kết quả partial sau khi dữ liệu đã được phân phối theo group key.

Mẫu partial → repartition → final là cách xử lý song song bình thường, không phải dấu hiệu lỗi. Khi số group rất lớn hoặc cardinality cao, chi phí repartition và final aggregation có thể tăng.

### 7.7. RepartitionExec — phân phối lại streams

RepartitionExec chia hoặc phân phối lại dữ liệu giữa các partitions:

- RoundRobinBatch: phân phối batches luân phiên để tăng song song.
- Hash: đưa các hàng có cùng group key về cùng partition để aggregate/join theo khóa.

Repartition có thể cần thiết để xử lý song song, nhưng shuffle dữ liệu cũng tốn thời gian và network/compute. Nếu runtime metrics cho thấy repartition/fetch time lớn, xem lại số rows đầu vào, group cardinality và các bước trước đó.

### 7.8. SortExec và SortPreservingMergeExec

SortExec sắp xếp dữ liệu theo ORDER BY. SortPreservingMergeExec hợp nhất các streams đã có thứ tự thành output có thứ tự chung.

Sort trên tập lớn có thể đắt. Chỉ yêu cầu ORDER BY khi consumer cần thứ tự đó; giới hạn time range và projection trước khi sort. Nếu storage đã có ordering phù hợp, planner có thể bảo toàn thứ tự thay vì sort lại toàn bộ, nhưng phải đọc plan thực tế.

### 7.9. UnionExec và EmptyExec

- UnionExec có thể hợp nhất các streams song song từ nhiều scan branches. Nó không nhất thiết biểu thị câu lệnh SQL UNION của người dùng.
- EmptyExec có thể xuất hiện khi không có dữ liệu phù hợp với time range/predicate. Đây có thể là kết quả hợp lệ, không nhất thiết là lỗi query.

## 8. Đọc runtime metrics từ EXPLAIN ANALYZE

SQL EXPLAIN ANALYZE gắn metrics vào các physical nodes. Tên và tập metrics có thể thay đổi theo phiên bản, node và sản phẩm; không phải mọi plan đều có mọi trường.

| Metric | Ý nghĩa | Dùng để chẩn đoán |
|---|---|---|
| output_rows | Số hàng node tạo ra | Phát hiện bước tạo quá nhiều dữ liệu trung gian |
| elapsed_compute | Thời gian compute được ghi nhận ở node | Tìm node tốn xử lý |
| bytes_scanned | Byte dữ liệu được scan | Ước lượng lượng đọc từ storage |
| row_groups_pruned_statistics | Số row groups bị loại nhờ statistics | Đánh giá pruning theo min/max metadata |
| row_groups_pruned_bloom_filter | Row groups bị loại nhờ bloom filter | Kiểm tra hiệu quả bloom pruning khi được dùng |
| page_index_rows_filtered | Rows bị loại nhờ page index | Đánh giá page-index filtering |
| pushdown_rows_filtered | Rows bị loại bởi pushdown filter | Kiểm tra filter tại scan |
| time_elapsed_opening | Thời gian mở file/nguồn | Nhận biết overhead nhiều file nhỏ hoặc object-store latency |
| time_elapsed_processing | Thời gian xử lý | Phân biệt processing với opening/scanning |
| time_elapsed_scanning_total | Thời gian scan được ghi nhận | Xem chi phí đọc dữ liệu |
| repart_time | Thời gian repartition | Tìm chi phí phân phối lại |
| fetch_time / send_time | Thời gian lấy/gửi dữ liệu giữa các stages | Xem chi phí liên kết giữa partitions |
| file_open_errors / file_scan_errors | Lỗi mở hoặc scan file | Kiểm tra storage và tính toàn vẹn file |

### 8.1. Đọc metrics theo từng node

Đừng chỉ nhìn tổng thời gian query. Xem node nào tạo nhiều rows, node nào đọc nhiều bytes, node nào mở file lâu và node nào repartition/sort nặng.

Ví dụ:

- ParquetExec có bytes_scanned cao: query đọc nhiều dữ liệu; xem time range, predicate, projection và file/row-group pruning.
- FilterExec output_rows giảm rất mạnh so với input: filter có tác dụng, nhưng nếu scan bytes vẫn lớn thì cần kiểm tra khả năng pruning tại scan.
- AggregateExec giảm hàng triệu input rows xuống vài trăm groups: aggregation đang giảm output, nhưng chi phí scan vẫn phải tính riêng.
- SortExec có nhiều output rows và elapsed_compute cao: cân nhắc bỏ ORDER BY, thu hẹp input hoặc giảm độ rộng kết quả.
- RepartitionExec có fetch_time/repart_time cao: kiểm tra kích thước input, group key và mức độ song song.

### 8.2. Không cộng máy móc thời gian các node

Các node có thể chạy song song hoặc lồng trong pipeline. Runtime metric ở node con/cha có thể phản ánh các giai đoạn liên quan hoặc thời gian chờ/đọc dữ liệu khác nhau. Không cộng tất cả elapsed_compute để suy ra wall-clock latency nếu tài liệu của metric không định nghĩa phép cộng đó.

Hãy so sánh query-level elapsed time (nếu có), từng node, số rows và bytes. Lặp benchmark trên cùng điều kiện trước khi kết luận.

### 8.3. File list có thể bị rút gọn

EXPLAIN và EXPLAIN ANALYZE có thể cắt bớt danh sách file khi query đọc nhiều file. Dùng EXPLAIN ANALYZE VERBOSE khi cần xem paths và intermediate plans đầy đủ hơn. Không coi danh sách file hiển thị ngắn là bằng chứng query chỉ đọc một vài file.

## 9. Ví dụ đọc một physical plan

Giả sử một query tính trung bình theo device có plan rút gọn:

~~~text
ProjectionExec
  AggregateExec: mode=FinalPartitioned, gby=[device_id]
    RepartitionExec: partitioning=Hash(device_id)
      AggregateExec: mode=Partial, gby=[device_id]
        FilterExec: site = 'hcm' AND time >= ...
          ParquetExec: projection=[device_id, site, time, temperature_c]
~~~

Đọc từ leaf lên root:

1. ParquetExec đọc các cột cần thiết từ file.
2. FilterExec áp dụng điều kiện site/time nếu predicate không được xử lý hoàn toàn ở scan; kiểm tra thêm predicate/pruning_predicate của ParquetExec.
3. AggregateExec Partial tính trung bình từng partition.
4. RepartitionExec hash theo device_id để các phần cùng group được xử lý cùng nhau.
5. AggregateExec FinalPartitioned hợp nhất kết quả partial.
6. ProjectionExec tạo cột đầu ra cuối.

Nếu plan thay đổi thành nhiều ParquetExec branches, UnionExec và DeduplicateExec, đó có thể là cách engine hợp nhất file đã persist với data mới ingest và xử lý overlap. Hãy đọc các nhánh riêng, không giả định mỗi node là một bước tuần tự đơn luồng.

## 10. Nhận biết filter pushdown và data pruning

Một trong những mục tiêu chính khi đọc plan là xác định điều kiện WHERE có giúp scan bỏ qua dữ liệu không cần thiết hay chỉ lọc sau khi đã đọc.

### 10.1. Projection pruning

Projection pruning giới hạn các cột cần đọc:

~~~sql
SELECT time, device_id, temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm';
~~~

Nếu plan scan chỉ có projection gồm time, device_id, temperature_c và site, đó là tín hiệu query không cần đọc các field khác. Nếu projection có hàng chục/hàng trăm cột, kiểm tra SELECT list, biểu thức và điều kiện.

### 10.2. Predicate pushdown và pruning

Trong physical plan, kiểm tra các thông tin ở ParquetExec:

- predicate: điều kiện được áp dụng ở scan.
- pruning_predicate: điều kiện dùng metadata để loại file hoặc row groups không thể khớp.
- row_groups_pruned_statistics: số row groups bị bỏ qua nhờ statistics.
- page_index_rows_filtered và pushdown_rows_filtered: các số liệu lọc nếu engine phát sinh chúng.

Ví dụ logical plan có thể biểu diễn đầy đủ filter:

~~~text
TableScan: factory_metrics
  projection=[device_id, site, time, temperature_c]
  full_filters=[time >= ..., site = 'hcm']
~~~

Điều này cho thấy planner biết điều kiện cần áp dụng. Nhưng để biết có bao nhiêu dữ liệu thực sự được bỏ qua, cần physical plan và runtime metrics; logical filter một mình không chứng minh scan bytes thấp.

### 10.3. FilterExec không tự động có nghĩa pushdown thất bại

Engine có thể vẫn giữ FilterExec để bảo đảm kết quả đúng sau khi scan đã dùng predicate/statistics để loại bớt dữ liệu. Hãy đọc đồng thời:

1. Filter trong logical plan.
2. predicate/pruning_predicate trong scan node.
3. số row groups bị pruned.
4. bytes_scanned và output_rows.

Nếu scan không có predicate/pruning hữu ích và FilterExec nhận input lớn, thử viết điều kiện đơn giản hơn, thêm time range và chỉ định tag/field cần thiết; sau đó chạy lại EXPLAIN ANALYZE.

## 11. Nhận biết các nút thắt thường gặp

| Dấu hiệu trong plan/metrics | Nguyên nhân có thể | Việc cần kiểm tra |
|---|---|---|
| Nhiều ParquetExec/file groups | Time range rộng, nhiều file nhỏ hoặc nhiều partition | Giới hạn time range, xem file layout và compaction |
| Nhiều RecordBatchesExec | Query đọc dữ liệu ingest gần đây từ ingester | Thường là bình thường; đối chiếu latency và tốc độ persist |
| Nhiều DeduplicateExec | Các file hoặc ingester batches có vùng thời gian overlap | Kiểm tra compaction, file overlap và workload compactor |
| Projection chứa quá nhiều cột | SELECT * hoặc query cần nhiều field | Chỉ chọn cột cần thiết |
| Scan bytes lớn, output rows nhỏ | Filter không đủ chọn lọc hoặc pruning kém | Kiểm tra time predicate, tag predicate, projection và pruning metrics |
| SortExec xử lý nhiều rows | ORDER BY trên tập lớn | Bỏ sort nếu không cần, thu hẹp dữ liệu trước sort |
| RepartitionExec có fetch/repart time cao | Shuffle dữ liệu lớn hoặc group cardinality cao | Kiểm tra group keys, số rows đầu vào và aggregate strategy |
| AggregateExec Final nhận nhiều groups | Cardinality cao hoặc group dimensions quá chi tiết | Xác nhận tag dimensions có thực sự cần trong GROUP BY |
| EmptyExec | Không có dữ liệu khớp query | Xác nhận time range, table, tag values và dữ liệu đã ingest |
| file_open_errors/file_scan_errors khác 0 | Lỗi truy cập hoặc đọc file | Kiểm tra storage, permissions, file health và logs |

Không phải mọi dấu hiệu đều do câu SQL. Nhiều file nhỏ, compactor không theo kịp, storage latency hoặc workload đồng thời có thể nằm ngoài quyền kiểm soát của query author.

### 11.1. DeduplicateExec không đồng nghĩa dữ liệu đã bị ghi trùng

InfluxDB có thể đọc dữ liệu từ nhiều file Parquet có time ranges overlap và từ dữ liệu mới ingest chưa persist. DeduplicateExec giúp xử lý những vùng có thể chồng lấn.

Nếu có node này:

- Xem số lượng và nhóm file ở ParquetExec.
- Xem có RecordBatchesExec cùng tham gia không.
- Xem các nhánh nào được bao bởi DeduplicateExec.
- Đối chiếu trạng thái compaction và thời điểm ingest.

Không tự ý xóa dữ liệu hoặc đổi retention chỉ vì thấy DeduplicateExec trong plan.

### 11.2. Nhiều file nhỏ có thể làm tăng chi phí mở file

Một query đọc nhiều file nhỏ có thể mất thời gian ở bước mở file/object store dù số bytes cuối cùng không lớn. Nếu time_elapsed_opening cao, kiểm tra số lượng file, compaction và cách tổ chức dữ liệu. Với dịch vụ managed, một số thay đổi compactor/cluster thuộc quyền vận hành của nhà cung cấp.

### 11.3. Sort và repartition có thể là chi phí cần thiết

Không phải cứ có SortExec hoặc RepartitionExec là plan xấu. ORDER BY yêu cầu kết quả có thứ tự; aggregate phân tán cần đưa cùng group key về cùng partition. Hãy so sánh kích thước input, output và thời gian của node để xác định có đáng tối ưu hay không.

## 12. EXPLAIN và EXPLAIN ANALYZE của InfluxQL khác SQL plan

InfluxDB 3 hỗ trợ SQL và InfluxQL, nhưng hai dialect có mô hình query và report khác nhau. Không dùng cách đọc DataFusion physical plan để diễn giải output InfluxQL.

### 12.1. InfluxQL EXPLAIN — cost summary

Ví dụ:

~~~sql
EXPLAIN
SELECT MEAN("usage_steal")
FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z';
~~~

InfluxQL EXPLAIN phân tích và lập kế hoạch, sau đó in summary về chi phí ước lượng. Các thông tin có thể gồm:

- Expression được tính.
- Auxiliary fields.
- Số shards.
- Số series.
- Cached values.
- Số files.
- Số blocks.
- Kích thước blocks.

InfluxQL không có JOIN; vì vậy cost của truy vấn InfluxQL thường gắn với tổng số series truy cập, số iterator trên TSM files và số TSM blocks cần scan.

### 12.2. InfluxQL EXPLAIN ANALYZE — runtime tree

Ví dụ:

~~~sql
EXPLAIN ANALYZE
SELECT MEAN("usage_steal")
FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z';
~~~

InfluxQL EXPLAIN ANALYZE thực thi SELECT và trả cây thông tin hiệu năng/storage. Các thông tin thường gặp:

| Trường | Ý nghĩa |
|---|---|
| execution_time | Thời gian thực thi query, gồm đọc dữ liệu và xử lý iterator |
| planning_time | Thời gian lập kế hoạch |
| total_time | Tổng thời gian planning và execution được báo cáo |
| create_iterator | Công việc tạo/ghép iterator ở instance cục bộ |
| remote_iterator | Iterator chạy trên máy từ xa trong InfluxDB Enterprise khi có |
| cursors_ref | Reference cursors cho SELECT có function như mean()/last() |
| cursors_aux | Auxiliary cursors cho projection đơn giản |
| cursors_cond | Condition cursors cho field dùng trong WHERE |
| *_blocks_decoded | Số storage blocks được decode theo kiểu dữ liệu |
| *_blocks_size_bytes | Kích thước các blocks đã decode |

InfluxQL EXPLAIN ANALYZE không tính chi phí serialize kết quả thành JSON/CSV. Vì vậy execution_time của report không nhất thiết bằng latency mà ứng dụng đo từ lúc gửi request đến khi đọc xong toàn bộ response.

### 12.3. Planning time cũng có thể là nút thắt

InfluxQL planning phải xác định time range và shards, chọn series keys từ index theo tag predicates, nhóm series theo GROUP BY dimensions, tạo cursors/iterators rồi hợp nhất chúng. Query có nhiều series keys có thể tốn CPU và memory trong giai đoạn planning dù thời gian scan không quá lớn.

Nếu planning_time cao:

- Thu hẹp tag predicates để giảm series keys.
- Kiểm tra cardinality và GROUP BY dimensions.
- Tránh regex quá rộng nếu không cần.
- So sánh planning_time giữa các query có cùng time range nhưng khác tag filters.

### 12.4. Không trộn hai định dạng plan

| Đặc điểm | SQL EXPLAIN trong InfluxDB 3 | InfluxQL EXPLAIN trong InfluxDB 3 |
|---|---|---|
| Query engine | SQL/DataFusion | InfluxQL implementation của sản phẩm |
| EXPLAIN output | Logical và physical plans | Cost summary: series, shards, files, blocks |
| ANALYZE output | Physical plan kèm node metrics | Runtime tree với iterator/cursor và decoded blocks |
| Node vocabulary | ParquetExec, AggregateExec, SortExec... | create_iterator, cursor_ref, cursor_aux... |
| Đọc plan | Leaf nodes lên root node | Đọc planning/execution và iterator/cursor breakdown |

InfluxQL trong InfluxDB 3 đang được tái cấu trúc để làm việc với storage engine v3; tài liệu feature support cho biết một số tính năng vẫn đang được triển khai. Kiểm tra feature matrix của đúng product/release thay vì giả định mọi câu InfluxQL cũ đều có cùng hành vi.

## 13. Khác biệt theo sản phẩm và phiên bản

Tài liệu InfluxData hiện hành có hướng dẫn EXPLAIN/query-plan cho InfluxDB 3 Core, Enterprise, Cloud, Cloud Serverless, Cloud Dedicated và Clustered. Điều này không có nghĩa mọi sản phẩm có cùng API, cùng giới hạn, cùng quyền bật tracing hoặc cùng chi tiết runtime metrics.

| Sản phẩm | Điều cần lưu ý |
|---|---|
| InfluxDB 3 Core | Có SQL EXPLAIN và EXPLAIN ANALYZE; plan có thể thể hiện Parquet scan và dữ liệu ingest gần đây |
| InfluxDB 3 Enterprise | Có SQL plan analysis; triển khai multi-node và object storage có thể tạo plan khác Core |
| InfluxDB 3 Cloud | Dịch vụ managed dựa trên Enterprise; dùng docs/API theo Cloud |
| Cloud Serverless | Có hướng dẫn analyze query plan; dùng API/query interface và database/bucket đúng dịch vụ |
| Cloud Dedicated | Có query plan analysis; khả năng bật trace logging có thể giới hạn cho khách hàng |
| Clustered | Có query plan analysis; cluster và storage layout ảnh hưởng số scan branches/parallelism |

Các trang cú pháp không đưa ra một version floor chung cho tất cả product. Ghi nhận chính xác product, server version và client version; đối chiếu docs/release notes tương ứng. Khi một trường metric hoặc node không xuất hiện, không tự kết luận engine không tối ưu; có thể release đó không xuất metric ấy hoặc query không kích hoạt node tương ứng.

## 14. Quy trình phân tích query chậm

### Bước 1 — Lưu baseline

Ghi query gốc, database, product/version, time range, thời điểm chạy và latency quan sát được từ client.

### Bước 2 — Chạy EXPLAIN

Xem logical plan và physical plan. Xác nhận table, projection, predicates, scan branches, aggregation và sort.

### Bước 3 — Đọc scan nodes

Đếm ParquetExec/RecordBatchesExec, file groups, projection, predicate và pruning_predicate. Kiểm tra có nhiều file nhỏ hoặc nhiều vùng overlap không.

### Bước 4 — Chạy EXPLAIN ANALYZE với phạm vi có kiểm soát

Đo bytes_scanned, output_rows, elapsed_compute, opening/scanning/processing times, repartition và pruning metrics nếu được cung cấp.

### Bước 5 — Xác định node chi phí cao

Tìm scan quá rộng, filter sau scan, deduplication, aggregate cardinality lớn, sort hoặc repartition nặng. Phân biệt query cost với storage/compactor/cluster overhead.

### Bước 6 — Thay đổi một yếu tố

Ví dụ chỉ thêm tag predicate, chỉ giảm time range hoặc chỉ bỏ ORDER BY. Không thay nhiều thứ cùng lúc nếu cần biết nguyên nhân cải thiện.

### Bước 7 — Đo lại và so sánh

Giữ cùng time range và dữ liệu; chạy nhiều lần và so sánh median/p95. Đối chiếu output rows và giá trị kết quả để bảo đảm tối ưu không làm sai nghiệp vụ.

### Bước 8 — Ghi lại giới hạn

Ghi rõ product/version, cache state nếu biết, tải đồng thời, metrics không được cung cấp và phần cần quản trị viên/vendor điều tra.

## 15. Ví dụ thực hành: tối ưu một truy vấn metrics

### Query ban đầu

~~~sql
SELECT *
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 days'
ORDER BY time DESC;
~~~

Vấn đề tiềm ẩn:

- Lấy mọi cột dù dashboard chỉ cần vài trường.
- Đọc time range dài.
- Sắp xếp toàn bộ tập dữ liệu.
- Không giới hạn site hoặc device.

### Query sau khi thu hẹp

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC;
~~~

Sau đó chạy:

~~~sql
EXPLAIN
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC;
~~~

Và khi plan có vẻ hợp lý, đo runtime:

~~~sql
EXPLAIN ANALYZE
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC;
~~~

So sánh hai lần chạy:

- Projection có giảm còn ba cột không?
- Parquet scan có ít file/row groups hơn không?
- predicate/pruning_predicate có bao gồm time/site/device không?
- bytes_scanned có giảm không?
- SortExec còn cần thiết không và xử lý bao nhiêu rows?
- Kết quả có cùng ý nghĩa với dashboard không?

Không ghi một con số latency giả định vào tài liệu. Số đo phải lấy từ instance, dataset và thời điểm benchmark thực tế.

## 16. Bài tập tự đánh giá

1. EXPLAIN khác EXPLAIN ANALYZE ở điểm nào?  
   **Đáp án:** EXPLAIN chỉ trả kế hoạch, không thực thi SELECT. EXPLAIN ANALYZE chạy truy vấn và thu runtime metrics.

2. Vì sao nên đọc physical plan từ leaf lên root?  
   **Đáp án:** Data flow bắt đầu từ scan leaf nodes rồi đi lên các node xử lý cho tới root tạo kết quả cuối.

3. ParquetExec và RecordBatchesExec khác nhau thế nào?  
   **Đáp án:** ParquetExec đọc dữ liệu đã persist trong file Parquet; RecordBatchesExec đọc dữ liệu mới ingest chưa persist khi node này có trong plan.

4. Có DeduplicateExec có chứng minh dữ liệu bị ghi trùng không?  
   **Đáp án:** Không. Nó có thể được thêm vì file/ingester ranges overlap và engine cần bảo đảm không trả bản ghi trùng.

5. Vì sao AggregateExec Partial rồi FinalPartitioned là bình thường?  
   **Đáp án:** Engine tổng hợp từng partition trước, repartition theo group key rồi hợp nhất kết quả partial để chạy song song.

6. FilterExec xuất hiện có nghĩa filter pushdown thất bại không?  
   **Đáp án:** Không nhất thiết. Cần xem predicate/pruning_predicate ở scan và runtime pruning metrics.

7. bytes_scanned thấp nhưng elapsed time cao có thể do đâu?  
   **Đáp án:** Có thể do mở nhiều file, object-store latency, repartition, sort, queue hoặc compute; cần đọc các metrics khác.

8. InfluxQL EXPLAIN có trả logical_plan/physical_plan như SQL không?  
   **Đáp án:** Không. InfluxQL EXPLAIN trả cost summary; EXPLAIN ANALYZE trả iterator/cursor runtime tree và block metrics.

9. Vì sao không cộng mọi elapsed_compute để tính latency tổng?  
   **Đáp án:** Các node có thể chạy song song hoặc có thời gian lồng nhau; tổng node time không nhất thiết bằng wall-clock time.

## 17. Checklist trước khi kết luận query đã được tối ưu

- [ ] Đã xác nhận đang chạy SQL hay InfluxQL.
- [ ] Đã ghi product/server version.
- [ ] Đã chạy EXPLAIN trước để xem plan mà không thực thi query.
- [ ] Chỉ chạy EXPLAIN ANALYZE trên SELECT có time range và projection đã kiểm soát.
- [ ] Đã đọc logical plan và physical plan riêng biệt.
- [ ] Đã đọc cây từ leaf nodes lên root.
- [ ] Đã kiểm tra scan nodes, file groups, projection và predicates.
- [ ] Đã xem deduplication và overlap nếu có.
- [ ] Đã kiểm tra filter/pruning và bytes_scanned.
- [ ] Đã xem output_rows, aggregation, repartition và sort costs.
- [ ] Đã phân biệt metrics SQL/DataFusion với iterator/cursor metrics của InfluxQL.
- [ ] Đã so sánh kết quả nghiệp vụ trước/sau thay đổi.
- [ ] Đã benchmark cùng time range/dataset và ghi rõ điều kiện đo.
- [ ] Đã ghi nhận giới hạn của product/release và metrics không có sẵn.

## 18. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — EXPLAIN command](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/).
2. [InfluxDB 3 Enterprise — EXPLAIN command](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/explain/).
3. [InfluxDB 3 Cloud — EXPLAIN command](https://docs.influxdata.com/influxdb3/cloud/reference/sql/explain/).
4. [InfluxDB Cloud Serverless — Analyze a query plan](https://docs.influxdata.com/influxdb3/cloud-serverless/query-data/troubleshoot-and-optimize/analyze-query-plan/).
5. [InfluxDB Cloud Dedicated — Analyze a query plan](https://docs.influxdata.com/influxdb3/cloud-dedicated/query-data/troubleshoot-and-optimize/analyze-query-plan/).
6. [InfluxDB Clustered — Analyze a query plan](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/analyze-query-plan/).
7. [InfluxDB 3 Core — InfluxQL EXPLAIN and EXPLAIN ANALYZE](https://docs.influxdata.com/influxdb3/core/reference/influxql/).
8. [InfluxDB 3 Enterprise — query data with SQL and InfluxQL](https://docs.influxdata.com/influxdb3/enterprise/get-started/query/).
9. [Which InfluxDB 3 should I use? — supported products and query languages](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
10. [InfluxData — How to read InfluxDB 3 query plans](https://www.influxdata.com/blog/how-read-influxdb-3-query-plans/).

**Điểm chốt:** EXPLAIN cho biết engine dự định thực hiện query ra sao; EXPLAIN ANALYZE cho biết lần thực thi đã làm gì và tốn bao nhiêu tài nguyên. Đọc scan nodes từ dưới lên, kiểm tra projection/predicate/pruning, overlap/deduplication, aggregate, repartition và sort. Với InfluxQL, dùng cách đọc cost summary và iterator/cursor riêng; không áp dụng vocabulary của DataFusion SQL plan. Luôn xác minh product/version và đo trên đúng workload trước khi kết luận.
