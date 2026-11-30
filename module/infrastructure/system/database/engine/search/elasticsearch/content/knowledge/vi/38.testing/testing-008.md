# Kiểm thử tải, soak test và dữ liệu phân bố lệch

Bài học thuộc chương **Kiểm thử** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Một bài kiểm thử hiệu năng Elasticsearch có giá trị phải mô phỏng được dữ liệu, tốc độ ghi, mẫu truy vấn và cách người dùng truy cập trong thực tế. Benchmark chỉ chạy với dữ liệu đồng đều và tải ngắn có thể cho kết quả đẹp nhưng bỏ sót hot shard, tenant lớn, truy vấn phổ biến, merge kéo dài hoặc suy giảm bộ nhớ sau nhiều giờ. Bài học này xây dựng phương pháp kiểm thử tải, soak test và dữ liệu phân bố lệch, sau đó dùng số liệu node/shard để giải thích nguyên nhân khi hệ thống chậm.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt load test, stress test, spike test, capacity test và soak test.
- Xây dựng workload đại diện cho indexing, search, aggregation và hỗn hợp đọc/ghi.
- Chọn mô hình open-loop hoặc closed-loop và hiểu ảnh hưởng đến latency.
- Thiết kế dữ liệu đồng đều, Zipf, hot-key, tenant skew và phân bố kích thước document.
- Chuẩn bị môi trường, load generator, SLO và baseline có thể lặp lại.
- Dùng Elasticsearch Rally để chạy benchmark theo track/challenge.
- Theo dõi throughput, p50/p95/p99, error rate, queue, heap, disk và shard metrics.
- Phát hiện hot node, hot shard, routing skew và query skew.
- Thiết kế soak test đủ dài để phát hiện suy giảm tích lũy.
- Phân tích kết quả, xác định bottleneck và kiểm chứng thay đổi tối ưu.
- Lập báo cáo benchmark có thể so sánh giữa các lần chạy.

## 1. Vì sao cần kiểm thử tải riêng cho Elasticsearch?

### 1.1. Benchmark chức năng không nói lên khả năng chịu tải

Một truy vấn trả về đúng document trong vài mili giây khi chỉ có một người dùng chưa chứng minh hệ thống có thể phục vụ hàng trăm request đồng thời. Khi tải tăng, các thành phần bắt đầu cạnh tranh:

- Search và indexing cùng dùng CPU, heap, disk và network.
- Mỗi request có thể fan-out đến nhiều shard.
- Một shard hoặc node nhận phần lớn request có thể trở thành điểm nghẽn.
- Refresh, segment merge và replica recovery tạo thêm I/O.
- Aggregation cardinality cao có thể làm tăng heap và thời gian reduce.
- Queue đầy dẫn đến rejected request và retry ở tầng ứng dụng.
- GC, cache churn hoặc disk saturation có thể làm latency tăng dần.

Vì vậy, kiểm thử tải cần quan sát cả response của ứng dụng và trạng thái bên trong Elasticsearch.

### 1.2. Hiệu năng là đặc tính của workload

Không tồn tại một con số QPS độc lập với workload. 2.000 truy vấn mỗi giây có thể nhẹ nếu mỗi truy vấn chỉ lọc một field keyword trên ít shard, nhưng rất nặng nếu mỗi truy vấn chạy nested aggregation trên nhiều shard và trả về nhiều bucket.

Khi báo cáo benchmark, luôn mô tả:

- Số document và tổng dung lượng dữ liệu.
- Mapping, analyzer, shard/replica và index settings.
- Phân bố document theo tenant, key và thời gian.
- Tỷ lệ indexing, update, delete, search và aggregation.
- Kích thước bulk, page size, concurrency và tốc độ đến.
- Cache state, refresh interval và thời gian warm-up.
- Phần cứng, phiên bản Elasticsearch, JVM và topology.
- Mục tiêu latency, throughput và error rate.

Không so sánh hai lần chạy nếu các điều kiện này khác nhau mà không ghi rõ.

## 2. Các loại kiểm thử hiệu năng

| Loại kiểm thử | Mục đích | Cách tạo tải | Điều cần quan sát |
|---|---|---|---|
| Load test | Đánh giá ở mức tải dự kiến | Tăng dần tới tải mục tiêu | SLO, throughput, queue và lỗi |
| Stress test | Tìm giới hạn hoặc điểm gãy | Tăng vượt tải dự kiến | Saturation, 429, timeout, recovery |
| Spike test | Đánh giá phản ứng với đột biến | Tăng tải nhanh rồi giảm | Queue buildup, autoscaling, recovery |
| Soak test | Phát hiện suy giảm theo thời gian | Giữ tải ổn định trong thời gian dài | Heap, GC, segment, disk, lag |
| Capacity test | Xác định tải tối đa thỏa SLO | Thử nhiều mức tải và cấu hình | Throughput cực đại có latency đạt chuẩn |
| Scalability test | Đo hiệu quả khi tăng tài nguyên | Tăng node/CPU/RAM hoặc shard song song | Throughput tăng bao nhiêu so với tài nguyên |

Một hệ thống có thể vượt qua load test 15 phút nhưng thất bại sau 8 giờ vì segment merge backlog, disk tăng, cache churn hoặc consumer backlog. Soak test bổ sung góc nhìn thời gian mà benchmark ngắn không thể thay thế.

## 3. Xác định SLO và tiêu chí dừng

### 3.1. Chuyển yêu cầu nghiệp vụ thành chỉ số đo

Ví dụ một search service có yêu cầu:

| Chỉ số | Mục tiêu minh họa |
|---|---:|
| Search latency p95 | ≤ 150 ms |
| Search latency p99 | ≤ 400 ms |
| Indexing visibility lag p95 | ≤ 5 s |
| Search throughput | ≥ 1.500 request/s |
| Bulk ingestion | ≥ 30.000 document/s |
| HTTP 429 và 5xx | < 0,1% |
| Error do mapping/schema | 0 |
| Cluster health | Không red trong steady state |

Các con số chỉ minh họa. SLO thực tế phải xuất phát từ trải nghiệm người dùng, SLA của hệ thống và ngân sách tài nguyên.

### 3.2. Đo latency theo percentile

Không dùng riêng latency trung bình. Nếu 99 request mất 20 ms và một request mất 5 giây, trung bình có thể vẫn thấp nhưng người dùng bị ảnh hưởng rõ rệt.

- p50: độ trễ của request ở giữa phân bố.
- p95: 95% request hoàn tất không vượt quá giá trị này.
- p99: thể hiện tail latency và các request chậm hiếm hơn.
- max: hữu ích để tìm outlier nhưng rất nhạy với số mẫu.

Báo cáo percentile theo từng operation class: term lookup, full-text search, aggregation, bulk indexing, update và delete. Không gộp tất cả thành một con số nếu các loại request có chi phí rất khác nhau.

### 3.3. Throughput phải đi cùng lỗi

Throughput là số operation hoàn tất trong một đơn vị thời gian. Cần phân biệt:

- Offered load: số request load generator cố gửi.
- Accepted load: số request server tiếp nhận.
- Successful throughput: số operation thành công.
- Completed throughput: số operation kết thúc, gồm cả lỗi.

Nếu hệ thống trả 429 nhanh, completed throughput có thể tăng trong khi successful throughput giảm. Vì vậy, không tuyên bố benchmark đạt mục tiêu chỉ dựa trên số request/giây.

### 3.4. Điều kiện dừng

Đặt tiêu chí dừng trước khi chạy:

- Error rate hoặc 429 vượt ngưỡng trong một cửa sổ liên tục.
- p99 vượt SLO trong nhiều cửa sổ đo.
- Heap/GC hoặc disk pressure tiến gần ngưỡng vận hành.
- Cluster chuyển red hoặc shard không hoạt động.
- Queue tiếp tục tăng mà không có dấu hiệu drain.
- Load generator hoặc network đã trở thành bottleneck.
- Tác vụ test ảnh hưởng hệ thống dùng chung ngoài phạm vi cho phép.

Một bài stress test cần có giới hạn rõ ràng và runbook dừng tải. Không cố chứng minh điểm gãy bằng cách làm hỏng môi trường production.

## 4. Mô hình phát tải: open-loop và closed-loop

### 4.1. Closed-loop

Trong mô hình closed-loop, client gửi request, chờ response rồi mới gửi request tiếp theo. Số request đồng thời được giữ gần cố định.

Ưu điểm:

- Dễ mô phỏng một số client có thời gian chờ giữa các request.
- Dễ kiểm soát concurrency.
- Dễ dùng trong benchmark cơ bản.

Hạn chế: khi server chậm, client tự giảm tốc độ gửi request. Hệ thống có thể đang quá tải nhưng benchmark không duy trì được offered load ban đầu. Đây là một dạng che khuất queueing và coordinated omission.

### 4.2. Open-loop

Trong mô hình open-loop, load generator gửi request theo lịch hoặc tốc độ đến đã định trước, không đợi request trước hoàn tất mới quyết định thời điểm gửi request tiếp theo.

Ưu điểm:

- Mô phỏng được arrival rate độc lập với response time.
- Phơi bày queue buildup khi server không theo kịp.
- Phù hợp với hệ thống nhận event/traffic liên tục.

Hạn chế:

- Có thể tạo backlog rất lớn nếu không giới hạn queue ở client.
- Load generator phải đủ năng lực gửi request.
- Cần ghi lại request bị trễ hoặc không gửi được vì generator quá tải.

Chọn mô hình theo hành vi thực tế. Nếu người dùng gửi truy vấn sau khi xem kết quả, closed-loop có thể đại diện cho một phần workload. Nếu event stream đến liên tục từ nhiều producer, open-loop thường phù hợp hơn.

### 4.3. Coordinated omission

Nếu client chỉ đo latency sau khi gửi request mới, những khoảng thời gian server bị treo có thể không được phản ánh đúng vì client cũng ngừng gửi. Khi server phục hồi, benchmark có thể báo latency thấp hơn trải nghiệm thực tế.

Để giảm sai lệch:

- Ghi scheduled arrival time và actual send time.
- Đo latency từ thời điểm request đáng lẽ phải được gửi, nếu công cụ hỗ trợ.
- Dùng arrival-rate executor hoặc mô hình open-loop khi phù hợp.
- Theo dõi generator queue và missed iterations.
- Không để client tự giảm tải mà không ghi nhận.

## 5. Thiết kế workload đại diện

### 5.1. Chia workload thành operation class

Ví dụ search platform cho catalog và đơn hàng:

| Operation | Tỷ trọng minh họa | Đặc điểm |
|---|---:|---|
| Exact lookup theo ID | 20% | GET hoặc term query |
| Full-text search | 35% | Match/multi_match, filter |
| Filter và sort | 20% | Range, keyword, date sort |
| Aggregation | 10% | Terms, date histogram, metrics |
| Bulk indexing | 10% | Batch document liên tục |
| Update/delete | 5% | Cập nhật trạng thái, xóa |

Tỷ lệ phải phản ánh production traffic. Có thể xây dựng nhiều profile: search-heavy, ingest-heavy, balanced và reporting-heavy.

### 5.2. Tạo truy vấn đa dạng

Không lặp một query duy nhất trong toàn bộ benchmark nếu production có nhiều loại truy vấn. Cần thay đổi:

- Query term và độ dài chuỗi.
- Filter selectivity: rất hẹp, trung bình và rộng.
- Khoảng thời gian: một giờ, một ngày, nhiều tháng.
- Số lượng kết quả và page size.
- Sort field và sort direction.
- Aggregation cardinality và bucket count.
- Tenant ID và category.
- Tỷ lệ query cache hit/miss.
- Query theo dữ liệu mới và dữ liệu cũ.

Truy vấn lặp lại có thể tận dụng cache mạnh hơn workload thực tế. Cần benchmark cả hot cache và cold/warm cache theo mục tiêu.

### 5.3. Trộn indexing và search

Trong production, indexing và search thường chạy đồng thời. Chạy riêng từng loại giúp xác định giới hạn cơ bản, nhưng không thể đại diện cho cạnh tranh tài nguyên.

Một profile hỗn hợp có thể gồm:

- 65% search requests.
- 25% bulk indexing.
- 5% update/delete.
- 5% aggregation/reporting.

Các tỷ lệ này chỉ là ví dụ. Giữ cùng profile khi so sánh các cấu hình để kết quả có ý nghĩa.

## 6. Thiết kế dữ liệu: kích thước và độ đa dạng

### 6.1. Corpus phải giống production

Một corpus nhỏ dễ nằm trong filesystem cache và không thể hiện áp lực disk/merge. Một corpus chỉ có vài giá trị keyword sẽ làm aggregation khác hẳn dữ liệu cardinality cao.

Mô tả corpus bằng:

- Tổng số document.
- Tổng kích thước source.
- Số field và mapping complexity.
- Số nested objects trên mỗi document.
- Độ dài text và phân bố token.
- Cardinality của keyword fields.
- Phân bố timestamp.
- Tỷ lệ document mới/cũ.
- Tỷ lệ insert/update/delete.
- Tỷ lệ document lớn và nhỏ.

Khi kiểm thử scale, nên tạo dataset đủ lớn để đại diện cho working set của workload, thay vì chỉ chọn số document tròn đẹp.

### 6.2. Kích thước document không đồng nhất

Document có payload 1 KB và document có payload 200 KB tạo chi phí serialize, network, indexing và storage khác nhau. Một corpus chỉ gồm document nhỏ có thể đánh giá quá cao throughput khi production chứa blob metadata hoặc nested arrays lớn.

Hãy tạo nhóm kích thước theo phân bố thực tế, ví dụ:

| Nhóm | Tỷ lệ minh họa | Kích thước source |
|---|---:|---:|
| Nhỏ | 70% | 1–4 KB |
| Trung bình | 25% | 4–32 KB |
| Lớn | 5% | 32–256 KB |

Theo dõi bytes/s và documents/s cùng lúc. Throughput document cao chưa chắc đồng nghĩa băng thông hoặc indexing work cao.

## 7. Dữ liệu phân bố lệch là gì?

Dữ liệu phân bố lệch (skewed data distribution) xảy ra khi số lượng document, kích thước document hoặc tần suất truy cập không phân bố đồng đều giữa các key, tenant, shard hay khoảng thời gian.

Skew có thể tồn tại ở nhiều lớp:

1. **Volume skew:** một số tenant hoặc key có nhiều document hơn hẳn phần còn lại.
2. **Access skew:** một số document, tenant hoặc query được truy cập thường xuyên hơn.
3. **Routing skew:** custom routing khiến nhiều document đi vào cùng shard.
4. **Temporal skew:** phần lớn ghi tập trung vào index hoặc shard mới nhất.
5. **Size skew:** một số document lớn hơn nhiều so với phần còn lại.
6. **Query skew:** một nhóm truy vấn đắt tiền chiếm phần lớn CPU/search time.
7. **Shard/node skew:** số lượng document, dung lượng hoặc hoạt động giữa shard/node khác nhau.

Một dataset có số document đồng đều vẫn có thể có access skew nếu 10% document nhận 90% request. Ngược lại, volume skew chưa chắc tạo hot shard nếu routing và workload phân bố phù hợp.

## 8. Các phân bố cần kiểm thử

### 8.1. Uniform distribution

Mỗi key có xác suất được chọn gần bằng nhau. Đây là baseline tốt để kiểm tra giới hạn tổng thể nhưng thường không đủ để đại diện cho production.

### 8.2. Zipf distribution

Zipf tạo ra một số ít key rất phổ biến và nhiều key ít phổ biến. Xếp hạng key theo tần suất, xác suất chọn key hạng k tỷ lệ nghịch với k mũ s:

```text
P(key_rank = k) = (1 / k^s) / H(N, s)
```

Trong đó N là số key, s điều khiển độ lệch và H là tổng chuẩn hóa. Giá trị s càng lớn thì một nhóm key đầu càng chiếm nhiều lượt truy cập.

Không có một giá trị s phù hợp cho mọi hệ thống. Hãy lấy histogram production hoặc chọn nhiều mức skew để kiểm tra độ nhạy.

### 8.3. Hot-key distribution

Một hoặc vài key nhận phần lớn traffic. Ví dụ một tenant rất lớn, một sản phẩm nổi bật hoặc một order được nhiều service đọc liên tục.

Hot-key test hữu ích để phát hiện (đặc biệt với GET theo ID hoặc custom routing đưa key về shard cố định):

- Một shard nhận nhiều request hơn.
- Một routing key làm lệch primary shard.
- Một document bị update liên tục.
- Locking/version conflict ở ứng dụng.
- Cache hit cao che khuất chi phí truy vấn cold.

### 8.4. Tenant skew

Ví dụ 1% tenant lớn nhất chiếm 50% document hoặc request, trong khi phần còn lại chia đều phần còn lại. Hệ thống multi-tenant cần test cả tenant lớn, tenant nhỏ và tenant mới.

Các câu hỏi cần trả lời:

- Một tenant có thể chiếm bao nhiêu dung lượng?
- Routing theo tenant có dồn dữ liệu vào ít shard không?
- Query tenant lớn có page size/aggregation lớn hơn không?
- Tenant nóng có ảnh hưởng latency tenant khác không?
- Rate limit và quota có hoạt động đúng không?

### 8.5. Temporal skew

Với log, event hoặc time-series, dữ liệu mới thường nhận phần lớn write traffic. Nếu mọi producer ghi vào write index hiện tại, primary shard của index đó có thể nóng hơn các index cũ đang chỉ đọc.

Kiểm thử cần có cả giai đoạn rollover, index mới, ingest burst và search trên dữ liệu lịch sử.

## 9. Skew và shard routing

### 9.1. Routing mặc định

Nếu không truyền routing tùy chỉnh, Elasticsearch dùng document ID để xác định shard đích trong index. Với ID phân bố tốt, document thường được phân tán tương đối đều.

### 9.2. Custom routing

Ứng dụng có thể dùng routing key để đưa các document liên quan đến cùng shard, ví dụ routing theo tenant ID. Điều này có thể giảm số shard cần truy vấn khi tìm dữ liệu của một tenant.

Tuy nhiên, nếu một tenant có traffic hoặc dữ liệu vượt trội, shard nhận routing key của tenant đó có thể trở thành hot shard. Nhiều tenant nhỏ và một tenant khổng lồ không phải lúc nào cũng phù hợp với cùng chiến lược routing.

Ví dụ ghi document với routing:

```http
PUT /products/_doc/P-1001?routing=tenant-42
{
  "tenantId": "tenant-42",
  "productId": "P-1001",
  "name": "Mechanical Keyboard"
}
```

Truy vấn cùng routing key:

```http
GET /products/_search?routing=tenant-42
{
  "query": {
    "term": {
      "tenantId": "tenant-42"
    }
  }
}
```

Khi dùng custom routing, phải dùng cùng routing value cho get/update/delete và search phù hợp. Sai routing có thể khiến document không được tìm thấy dù vẫn tồn tại.

### 9.3. Một shard nóng ảnh hưởng toàn index

Khi search fan-out qua nhiều shard, coordinating node phải chờ phản hồi từ các shard cần thiết để tổng hợp kết quả. Một shard chậm có thể kéo dài latency của toàn request.

Với routing search vào một shard, request giảm fan-out nhưng nếu shard đó chứa tenant nóng, chính shard đó có thể bị quá tải. Tối ưu routing là trade-off giữa fan-out và phân bố tải.

Search không truyền routing thường fan-out đến các shard liên quan và Elasticsearch có thể chọn giữa các shard copies để phân phối search load. Vì vậy, access skew chỉ tạo hot shard rõ rệt khi mẫu truy cập/routing tập trung vào một shard hoặc khi một shard có dữ liệu/query cost cao hơn các shard còn lại; hot query đơn thuần không đồng nghĩa luôn có hot shard.

### 9.4. Không sửa skew bằng cách tăng shard tùy tiện

Tăng primary shard có thể tăng khả năng phân phối indexing song song cho index mới, nhưng cũng tăng chi phí cluster state, heap, file handles, search fan-out và merge. Số primary shard của index hiện có không thể thay đổi trực tiếp bằng update settings; cần thiết kế index mới và reindex hoặc dùng split khi đáp ứng điều kiện.

Trước khi đổi shard count, xác định bottleneck nằm ở số shard, routing, node hardware, query shape hay write concurrency.

## 10. Chuẩn bị môi trường kiểm thử

### 10.1. Tách môi trường

Ưu tiên cluster benchmark riêng có cấu hình tương đương production. Nếu dùng staging:

- Không chạy benchmark phá hủy index đang được nhóm khác sử dụng.
- Dùng index và alias có prefix riêng.
- Giới hạn tài nguyên và thời gian chạy.
- Thông báo cho người vận hành.
- Có phương án dừng tải và dọn dữ liệu test.
- Không dùng dữ liệu cá nhân nhạy cảm nếu chưa được phép.

Một số track benchmark có thể tự xóa và tạo index. Đọc challenge trước khi chạy, đặc biệt khi dùng custom track.

### 10.2. Giữ cấu hình nhất quán

Ghi lại:

- Elasticsearch version và plugin.
- Số node theo role và data tier.
- CPU, RAM, heap, disk type/IOPS và network.
- Số primary/replica shard.
- Mapping, analyzer và index template.
- Refresh interval, replica count và translog settings.
- JVM, GC và OS.
- Security/TLS và đường đi qua load balancer.
- Phiên bản client và cấu hình connection pool.

Nếu thay đổi một biến, ghi rõ biến đó. Tránh thay đồng thời shard count, refresh interval, heap và bulk size vì sẽ không biết yếu tố nào tạo ra kết quả.

### 10.3. Kiểm tra load generator

Load generator có thể trở thành bottleneck trước Elasticsearch. Theo dõi CPU, memory, network, socket, connection pool và scheduler của máy phát tải.

Nếu generator chỉ dùng 30% CPU nhưng missed iterations tăng, kiểm tra cấu hình arrival-rate, client timeout và connection limit. Với cluster lớn, có thể cần nhiều load driver host.

## 11. Dùng Elasticsearch Rally

### 11.1. Rally là gì?

Elasticsearch Rally là công cụ benchmark chuyên dụng. Rally dùng:

- **Track:** mô tả corpus, index/data stream, operations và workload.
- **Challenge:** lịch thực thi các task của track.
- **Car:** cấu hình Elasticsearch được benchmark.
- **Race:** một lần chạy benchmark với metadata và metrics.
- **Telemetry:** thu thập thêm chỉ số trong quá trình chạy.

Track có thể dùng sẵn từ repository hoặc tự định nghĩa bằng file JSON. Custom track phù hợp khi cần mô phỏng mapping, dữ liệu, query và skew riêng của hệ thống.

### 11.2. Chạy custom track trên cluster benchmark

Ví dụ thư mục tracks/catalog-skew chứa track JSON, mapping và dữ liệu:

```bash
esrally race   --track-path=./tracks/catalog-skew   --challenge=mixed-read-write   --user-tags="scenario:zipf-hot-tenant,build:baseline"
```

Tên challenge phải tồn tại trong track. Kiểm tra track trước khi chạy:

```bash
esrally info --track-path=./tracks/catalog-skew
```

Nếu benchmark cluster từ xa, dùng pipeline benchmark-only và khai báo target hosts:

```bash
esrally race   --track-path=./tracks/catalog-skew   --challenge=mixed-read-write   --pipeline=benchmark-only   --target-hosts=es-data-01:9200,es-data-02:9200   --client-options="use_ssl:true,verify_certs:true,ca_certs:'/path/to/ca.pem'"   --user-tags="scenario:zipf-hot-tenant,build:baseline"
```

Với cluster có xác thực, cấu hình API key hoặc thông tin xác thực bằng client options và secret được bảo vệ. Không tắt xác minh TLS để né lỗi certificate. Kiểm tra cú pháp tùy chọn theo phiên bản Rally đang dùng.

### 11.3. Custom track cho skew

Một custom track có thể định nghĩa:

- Bulk operation nạp corpus có tenant distribution.
- Search operation lấy query parameter từ nguồn phân bố Zipf.
- Update operation tập trung vào hot key.
- Aggregation operation trên field cardinality cao.
- Task mix với clients và thời gian warm-up/measurement.
- Challenge baseline uniform và challenge skewed.

Dữ liệu nên được sinh trước hoặc từ parameter source có seed cố định. Nếu mỗi lần chạy tạo phân bố khác nhau, việc so sánh hai cấu hình sẽ kém tin cậy.

### 11.4. Đọc kết quả Rally

Sau mỗi race, lưu:

- Rally version, track revision, challenge, car và Elasticsearch version.
- User tags mô tả cấu hình.
- Throughput và latency percentile theo task.
- Error rate.
- Indexing metrics, merge/refresh và query metrics.
- Telemetry liên quan đến node và JVM.

Có thể liệt kê race và so sánh các lần chạy bằng chức năng tương ứng của Rally. Luôn giữ track revision và corpus version để kết quả có thể tái lập.

## 12. Xây dựng kế hoạch load test

Một kế hoạch cơ bản nên chạy theo thứ tự:

1. **Sanity:** tải nhỏ, xác minh dữ liệu và query đúng.
2. **Warm-up:** chạy workload để khởi động JVM, filesystem cache và query path.
3. **Baseline:** đo tải thấp và cấu hình chuẩn.
4. **Ramp-up:** tăng arrival rate hoặc concurrency theo từng nấc.
5. **Steady state:** giữ tải mục tiêu đủ lâu để percentile ổn định.
6. **Stress:** vượt tải mục tiêu đến ngưỡng dừng đã định.
7. **Recovery:** giảm tải về mức bình thường và quan sát queue drain.
8. **Soak:** giữ tải đại diện trong thời gian dài.
9. **Skew scenarios:** lặp lại workload với distribution lệch.
10. **Compare:** so sánh từng scenario với baseline.

Không nhất thiết mọi bài test phải chạy toàn bộ các bước. Tách bài test theo câu hỏi cần trả lời để kết quả dễ phân tích.

### 12.1. Ramp-up

Ví dụ tăng tải search:

| Giai đoạn | Offered load | Thời lượng |
|---|---:|---:|
| Warm-up | 100 req/s | 5 phút |
| Step 1 | 300 req/s | 5 phút |
| Step 2 | 600 req/s | 5 phút |
| Step 3 | 900 req/s | 10 phút |
| Step 4 | 1.200 req/s | 15 phút |
| Step 5 | 1.500 req/s | 20 phút |

Đây chỉ là lịch mẫu. Mỗi bước cần đủ thời gian để quan sát p95/p99, queue và GC; nếu tải chưa ổn định, không nên lấy số liệu của bước đó làm kết luận.

### 12.2. Steady state

Trong giai đoạn steady state, giữ workload ổn định. Không thay shard, refresh interval hoặc replica count giữa chừng. Ghi metrics theo cửa sổ cố định, ví dụ 1 phút, để có thể đối chiếu các thành phần.

### 12.3. Recovery

Khi giảm tải, quan sát:

- Thread pool queue có giảm về gần 0 không?
- Rejected counter có ngừng tăng không?
- Bulk backlog có xử lý hết không?
- JVM heap có quay về vùng ổn định sau GC không?
- Merge backlog và disk I/O có hạ xuống không?
- p95/p99 có trở về baseline không?

Một cluster vẫn trả được request khi tải giảm nhưng queue không drain có thể đang mang backlog kéo dài.

## 13. Thiết kế soak test

### 13.1. Soak test kiểm tra điều gì?

Soak test giữ workload gần mức production trong thời gian đủ dài để bộc lộ vấn đề tích lũy:

- Heap tăng dần hoặc GC pause kéo dài.
- Segment count và merge backlog tăng.
- Disk utilization tăng nhanh hơn dự kiến.
- Request cache/fielddata cache churn.
- Thread pool queue tăng theo chu kỳ.
- Bulk consumer lag tăng dần.
- Index rollover hoặc lifecycle job tạo spike.
- Memory leak trong client, ingest pipeline hoặc plugin.
- Retry storm sau lỗi tạm thời.

Soak test cần kéo dài qua các chu kỳ vận hành có liên quan, chẳng hạn rollover, snapshot, merge, backup hoặc giờ cao điểm. Thời lượng 6–24 giờ có thể là điểm khởi đầu cho lab dài hạn, nhưng workload và chu kỳ thực tế mới quyết định thời gian cần thiết.

### 13.2. Chọn tải soak

Không dùng tải cực đại làm soak mặc định. Chọn tải đại diện cho steady production hoặc mức cao kéo dài đã được thống nhất. Giữ tỷ lệ đọc/ghi, query distribution, document size và tenant skew giống thực tế.

### 13.3. Theo dõi xu hướng, không chỉ snapshot

Chụp metrics ở đầu, giữa và cuối soak; tốt hơn là thu thập theo chu kỳ liên tục. So sánh:

- Heap after GC theo thời gian.
- GC count và GC time.
- Segment count và merge time.
- Disk used và translog.
- Search/indexing queue.
- Rejected requests.
- p95/p99 và throughput.
- Consumer lag và indexing delay.

Một metric dao động lên xuống theo chu kỳ không nhất thiết là lỗi. Điều đáng quan tâm là xu hướng tăng không hồi phục hoặc baseline sau mỗi chu kỳ ngày càng xấu.

### 13.4. Kết thúc soak và recovery

Sau khi dừng tải, tiếp tục quan sát một khoảng thời gian. Ghi lại thời gian queue drain, merge backlog giảm và latency quay lại mức bình thường. Soak test chưa hoàn tất nếu chỉ dừng load generator rồi kết luận.

## 14. Kịch bản dữ liệu lệch

### 14.1. Scenario matrix

Tạo nhiều profile với cùng tổng số document và tổng offered load:

| Scenario | Volume distribution | Access distribution | Routing |
|---|---|---|---|
| U: Uniform | Đều | Đều | Default ID |
| Z: Zipf | Đều | Zipf | Default ID |
| H: Hot tenant | Một tenant rất lớn | Tập trung tenant đó | Tenant routing |
| R: Routing skew | Đều | Đều | Nhiều key trùng một routing value |
| T: Temporal | Ghi vào index mới | Tập trung dữ liệu mới | Time-based index |
| S: Size skew | Nhiều document nhỏ, ít document rất lớn | Hỗn hợp | Default ID |

Tách volume skew và access skew để biết nguyên nhân. Nếu vừa đổi dữ liệu vừa đổi query mix, sẽ khó xác định yếu tố nào làm cluster chậm.

### 14.2. Ví dụ tenant skew

Giả sử có 10.000 tenant:

- 9.000 tenant nhỏ, mỗi tenant 100 document.
- 900 tenant vừa, mỗi tenant 2.000 document.
- 100 tenant lớn, mỗi tenant 100.000 document.

Tổng document bị chi phối bởi nhóm tenant lớn. Sau đó tạo access distribution riêng: một số tenant nhận phần lớn search traffic.

Đây là ví dụ có thể dùng để thử giới hạn. Trong thực tế, lấy histogram từ production hoặc dữ liệu đã ẩn danh để tránh chọn tỷ lệ không thực tế.

### 14.3. Tạo Zipf query mix

Với N key và tham số s, chọn key theo phân bố Zipf. Dùng seed cố định cho mỗi run để tái lập. Ghi tần suất từng key trong workload để xác nhận generator thực sự tạo ra skew mong muốn.

Không chỉ ghi cấu hình generator; cần đo histogram key thực tế đã gửi. Nếu load generator bị giới hạn hoặc query thất bại trước khi gửi, phân bố request quan sát được có thể khác phân bố dự định.

### 14.4. Hot document update

Một scenario khác là nhiều worker liên tục update cùng một nhóm document. Điều này kiểm tra:

- Version conflict.
- Update API throughput.
- Primary shard concentration.
- Bulk item failure và retry.
- CPU và queue ở node chứa shard liên quan.

Dùng operation có tính idempotent hoặc kiểm soát version để kết quả nghiệp vụ không bị sai khi retry.

## 15. Phát hiện hot node và hot shard

### 15.1. Kiểm tra node-level

Dùng CAT Nodes để xem CPU, heap, disk và vai trò node:

```http
GET /_cat/nodes?v&s=name&h=name,role,heap.percent,ram.percent,cpu,load_1m,disk.used_percent
```

So sánh nhiều lần theo thời gian. Một node có CPU cao trong một snapshot có thể chỉ là spike ngắn; node luôn cao hơn peer trong cả giai đoạn steady state đáng chú ý hơn.

### 15.2. Kiểm tra shard allocation

```http
GET /_cat/allocation?v&s=node&h=node,shards,disk.percent,disk.indices,disk.used
```

```http
GET /_cat/shards/products?v&s=node,index,shard
```

Đừng chỉ đếm shard. Shard có kích thước và workload khác nhau. Một node có ít shard hơn vẫn có thể nóng nếu giữ shard ghi nặng hoặc shard có document lớn.

### 15.3. Kiểm tra thread pool

```http
GET /_cat/thread_pool/search,write?v=true&s=node_name,name&h=node_name,name,active,queue,rejected,completed
```

Queue là số tác vụ đang chờ tại thời điểm chụp; rejected và completed là counter tích lũy từ khi node khởi động. Khi so sánh, lấy hai snapshot và tính delta cho counter. Queue tăng liên tục là dấu hiệu node không xử lý kịp tốc độ đến.

### 15.4. Kiểm tra node stats

```http
GET /_nodes/stats/indices,thread_pool,jvm,fs,indexing_pressure?human
```

Chỉ số cần quan sát:

- Indexing total/time, delete total/time.
- Search query/fetch total/time.
- Merge current/time/throttled time.
- Refresh total/time.
- JVM heap used/max và GC.
- Filesystem available bytes.
- Indexing pressure bytes/rejections.
- Thread pool active, queue và rejected.

### 15.5. Kiểm tra shard-level stats

```http
GET /_stats/indexing,search,merge,refresh,segments?level=shards&human
```

Shard-level stats giúp xác định shard nào có indexing/search time hoặc document count cao bất thường. Các counter tích lũy nên được so sánh bằng delta theo cửa sổ thời gian và cần lưu ý shard relocation/restart có thể làm thay đổi đối tượng so sánh.

### 15.6. Hot threads và allocation explain

Khi một node có CPU cao hoặc queue bị dồn, kiểm tra hot threads:

```http
GET /_nodes/hot_threads?threads=5&interval=500ms&snapshots=5
```

Nếu shard chưa phân bố được như mong đợi, dùng allocation explain để tìm lý do:

```http
POST /_cluster/allocation/explain
{
  "index": "products",
  "shard": 2,
  "primary": true
}
```

Allocation explain giúp giải thích quyết định allocation hiện tại. Nó không tự xác định query nào gây nóng; cần kết hợp node/shard stats và workload metrics.

## 16. Phân tích nguyên nhân skew

### 16.1. Hardware skew

Các node trong cùng data tier nên có cấu hình tương đương. CPU, RAM, heap, disk throughput hoặc network khác biệt có thể khiến một node trở thành bottleneck dù shard count cân bằng.

Kiểm tra:

- CPU cores và CPU throttling.
- Heap size và GC.
- Disk latency, IOPS và throughput.
- Network bandwidth.
- Swap và memory pressure.
- Process khác trên cùng host.
- Vai trò node và workload được gán.

### 16.2. Shard distribution skew

Các nguyên nhân phổ biến:

- Số primary shard quá ít so với write concurrency và số node.
- Custom routing tập trung dữ liệu vào một shard.
- Một index write-heavy có shard tập trung trên một nhóm node.
- Shard size không đồng đều.
- Rollover tạo index mới với write workload tập trung.
- Disk watermark hoặc allocation rule giới hạn lựa chọn node.

Elasticsearch có cơ chế cân bằng shard, nhưng không thể biến một shard nóng thành nhiều shard tự động. Cần thiết kế số shard, replica và routing phù hợp ngay từ đầu.

### 16.3. Query skew

Một số query có thể đắt hơn nhiều query khác:

- Wildcard/prefix rộng.
- Aggregation trên cardinality cao.
- Nested query với nhiều nested documents.
- Sort theo field không tối ưu.
- Script query hoặc runtime field.
- Deep pagination.
- Query fan-out qua nhiều index/shard.

Ghi nhận query class và parameter distribution. Không chỉ đo tổng search latency.

### 16.4. Indexing skew

Một số shard có thể nhận nhiều write hơn do routing, tenant hoặc hot index. Kiểm tra index total/time theo shard và node, Bulk size, replica writes, refresh, merge và indexing pressure.

Tăng bulk size có thể giảm overhead đến một điểm; bulk quá lớn làm tăng memory, latency và nguy cơ request bị từ chối. Tìm điểm phù hợp bằng benchmark thay vì đoán.

## 17. Các yếu tố ảnh hưởng đến kết quả

### 17.1. Refresh interval

Refresh làm document mới có thể được search nhìn thấy. Refresh thường xuyên có chi phí và có thể làm indexing chậm hơn. Với workload ingest-heavy, có thể thử tăng refresh interval nếu chấp nhận visibility lag.

Không vô hiệu hóa refresh rồi báo cáo search freshness như production. Nếu benchmark cần đo read-after-write, phải giữ điều kiện refresh giống yêu cầu thực tế.

### 17.2. Replica count

Replica tăng khả năng phục vụ search và độ sẵn sàng, nhưng mọi write phải được áp dụng cho replica. Benchmark với zero replica có thể tăng indexing throughput nhưng không đại diện cấu hình production.

Nếu giảm replica cho initial load, phải ghi rõ và khôi phục giá trị trước khi đo workload ổn định. Không dùng kết quả single-node/zero-replica để dự đoán cluster production.

### 17.3. Bulk size và concurrency

Thử nhiều kích thước bulk và số client. Đo documents/s, bytes/s, latency mỗi bulk, 429 và memory. Bulk size tối ưu phụ thuộc document size, pipeline, shard count và network.

### 17.4. Cache state

Chạy riêng:

- Cold start/cold filesystem cache nếu cần đo kịch bản sau restart.
- Warm cache sau thời gian ổn định.
- Workload có query lặp lại để đo cache benefit.
- Workload có query đa dạng để giảm cache hit.

Không xóa cache trước mọi request. Điều đó tạo workload nhân tạo và có thể gây tác động khác production.

### 17.5. Force merge

Force merge là tác vụ tốn tài nguyên. Với benchmark ingestion liên tục, không chạy force merge xen kẽ trừ khi production thực sự có tác vụ tương tự. Với bài test index read-only sau bulk load, có thể chạy force merge như một phase riêng và báo rõ.

## 18. Backpressure và hành vi khi quá tải

Một hệ thống khỏe không chỉ nhanh khi tải thấp; nó còn phải từ chối hoặc làm chậm có kiểm soát khi quá tải.

Theo dõi:

- HTTP 429 và rejected execution.
- Bulk item failures.
- Queue length và queue growth rate.
- Client retry rate.
- In-flight requests.
- Timeout và connection reset.
- Consumer lag nếu có pipeline ingest.
- Recovery time sau khi giảm tải.

Retry không có backoff có thể tạo retry storm và làm quá tải nặng hơn. Client nên dùng exponential backoff có jitter, giới hạn retry và giữ nguyên idempotency key/document ID.

Nếu Elasticsearch trả 429 liên tục, giảm concurrency hoặc tốc độ gửi trước khi tăng tài nguyên. Chỉ tăng thread pool hoặc indexing pressure sau khi xác định nguyên nhân và đánh giá rủi ro.

## 19. Phân tích và so sánh kết quả

### 19.1. So sánh baseline với contender

Mỗi thay đổi cấu hình nên có một giả thuyết:

- Tăng primary shard để phân phối indexing load.
- Điều chỉnh routing để giảm search fan-out.
- Tăng refresh interval để cải thiện indexing throughput.
- Giảm aggregation bucket để giảm heap.
- Tách search và indexing cluster nếu workload cạnh tranh kéo dài.

Chạy baseline và contender với cùng corpus, track, seed, load profile, warm-up, thời lượng và cluster hardware. Lặp lại nhiều lần nếu kết quả dao động đáng kể.

### 19.2. Bảng kết quả mẫu

| Scenario | Throughput | p95 | p99 | 429 | Node nóng nhất |
|---|---:|---:|---:|---:|---|
| Uniform | 1.500 req/s | 90 ms | 180 ms | 0 | data-02 |
| Zipf | 1.500 req/s | 145 ms | 520 ms | 0,2% | data-03 |
| Hot tenant routing | 1.200 req/s | 260 ms | 1.100 ms | 1,8% | data-03 |
| After routing redesign | 1.480 req/s | 105 ms | 240 ms | 0,05% | data-01 |

Đây là dữ liệu minh họa để trình bày báo cáo, không phải số đo của một cluster thực tế.

### 19.3. Tìm điểm bão hòa

Vẽ offered load trên trục X và successful throughput/latency trên trục Y. Trước điểm bão hòa, throughput tăng gần theo offered load. Sau điểm bão hòa, throughput tăng rất ít trong khi latency, queue và lỗi tăng nhanh.

Điểm vận hành an toàn thường nằm dưới vùng bão hòa, có headroom cho burst, recovery và thay đổi traffic.

### 19.4. Phân biệt correlation và cause

CPU tăng cùng lúc p99 tăng chưa đủ chứng minh CPU là nguyên nhân duy nhất. Cần đối chiếu:

- Node nào có CPU cao?
- Node đó giữ shard nào?
- Query/index operation nào tăng?
- Queue và rejected có tăng không?
- Disk latency có tăng không?
- Heap/GC có trùng thời điểm không?
- Load generator có đủ năng lực không?

Thay một biến và chạy lại scenario giúp xác nhận giả thuyết.

## 20. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| p99 tăng mạnh, p50 ổn định | Hot shard, query outlier, queue | So sánh shard stats, hot threads và query class |
| Một node CPU cao kéo dài | Shard/task distribution lệch | CAT nodes, CAT allocation, node stats |
| Write queue tăng và 429 xuất hiện | Indexing vượt khả năng xử lý | Bulk concurrency, replica, refresh, merge |
| Search queue tăng | Query đắt hoặc search fan-out lớn | Search stats, query profile, shard count |
| Heap tăng dần trong soak | Cache growth, aggregation, mapping hoặc leak | Heap/GC, breaker, fielddata/request cache |
| Disk tăng không đều | Shard size skew hoặc workload index lệch | CAT allocation, shard stats, filesystem |
| Throughput thấp nhưng cluster rảnh | Generator/network/connection pool bị giới hạn | Load driver CPU, sockets, missed iterations |
| Query chỉ chậm với tenant lớn | Tenant skew hoặc routing hotspot | Tenant histogram, routing, shard metrics |
| Sau giảm tải vẫn chậm | Queue/merge/recovery chưa drain | Thread pool, merge stats, recovery và disk |
| Kết quả benchmark dao động | Cache, background jobs hoặc môi trường thay đổi | Lặp race, kiểm soát warm-up và cluster state |

## 21. Bài thực hành: catalog search với Zipf và hot tenant

### 21.1. Mục tiêu lab

Tạo một benchmark gồm 3 profile:

- Uniform: tenant và query key được chọn gần đồng đều.
- Zipf: một nhóm nhỏ tenant/query key nhận phần lớn traffic.
- Hot tenant: một tenant có dữ liệu lớn và nhận phần lớn search/index traffic.

Giữ nguyên tổng số document, document size distribution và offered load để so sánh tác động của phân bố.

### 21.2. Chuẩn bị index

```http
PUT /catalog-load-v1
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "productId": { "type": "keyword" },
      "tenantId": { "type": "keyword" },
      "category": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "createdAt": { "type": "date" },
      "description": { "type": "text" }
    }
  }
}
```

Mapping chỉ là ví dụ. Shard count và refresh interval phải được chọn theo mục tiêu lab. Không lấy 6 shard làm khuyến nghị cho mọi index.

### 21.3. Query mix

```http
POST /catalog-load-v1/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "tenantId": "tenant-042"
          }
        },
        {
          "term": {
            "category": "accessories"
          }
        },
        {
          "range": {
            "price": {
              "gte": 200000,
              "lte": 5000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "createdAt": "desc" }
  ]
}
```

Tạo thêm query aggregation theo category và price, exact lookup theo productId, cùng bulk indexing workload. Dùng generator để thay tenantId theo từng phân bố.

### 21.4. Đo trước và sau

Thu thập:

- Offered load và successful throughput.
- p50/p95/p99 theo query class.
- 429, 5xx, timeout và bulk item failures.
- Node CPU, heap, disk và thread pool queue.
- Shard document count, store size và indexing/search time.
- Consumer/load generator resource nếu có.

Chạy Uniform trước, sau đó Zipf và Hot tenant. Mỗi lần giữ cùng warm-up và measurement duration.

### 21.5. Câu hỏi phân tích

1. Zipf làm thay đổi p99 như thế nào so với Uniform?
2. Hot tenant có làm một shard hoặc node nóng lên không?
3. Nếu dùng custom routing, document distribution thay đổi ra sao?
4. Nếu bỏ custom routing, search fan-out tăng bao nhiêu?
5. Throughput giảm do CPU, disk, queue hay load generator?
6. Thay đổi nào cải thiện p99 mà không làm tăng quá nhiều shard?
7. Sau khi giảm tải, queue và p99 mất bao lâu để hồi phục?

## 22. Checklist trước, trong và sau benchmark

### Trước khi chạy

- [ ] Xác định câu hỏi benchmark và SLO.
- [ ] Chọn cluster riêng hoặc môi trường đã được cho phép.
- [ ] Ghi lại phiên bản, node, heap, disk, network và shard layout.
- [ ] Chuẩn bị corpus đủ lớn và mapping giống production.
- [ ] Chuẩn bị workload read/write/aggregation đại diện.
- [ ] Có profile Uniform, Zipf, hot-key và tenant skew.
- [ ] Dùng seed cố định để tái lập phân bố.
- [ ] Kiểm tra load generator và network.
- [ ] Xác định warm-up, measurement, ramp-up và stop conditions.
- [ ] Đọc challenge trước khi chạy Rally để hiểu thao tác tạo/xóa index.

### Trong khi chạy

- [ ] Theo dõi offered load và successful throughput.
- [ ] Thu thập p50/p95/p99 theo operation class.
- [ ] Theo dõi 429, 5xx, timeout và bulk item failures.
- [ ] Theo dõi CPU, heap, GC, disk, network.
- [ ] Theo dõi thread pool queue/rejections và indexing pressure.
- [ ] Theo dõi shard/node skew.
- [ ] Theo dõi load generator và missed iterations.
- [ ] Không thay đổi nhiều biến cấu hình cùng lúc.
- [ ] Ghi lại thời điểm rollover, merge, recovery hoặc background jobs.

### Sau khi chạy

- [ ] Dừng tải và quan sát recovery.
- [ ] Lưu Rally race ID, track revision, tags và report.
- [ ] Tính delta cho cumulative counters.
- [ ] So sánh baseline và contender cùng điều kiện.
- [ ] Xác định bottleneck dựa trên node/shard/task metrics.
- [ ] Kiểm tra dữ liệu và tính đúng đắn sau test.
- [ ] Khôi phục index settings nếu đã thay đổi cho test.
- [ ] Dọn index test và dữ liệu sinh ra theo kế hoạch.
- [ ] Ghi kết luận, giới hạn và đề xuất bước tiếp theo.

## 23. Câu hỏi ôn tập

1. Vì sao load test ngắn có thể bỏ sót lỗi chỉ xuất hiện sau nhiều giờ?
2. Open-loop và closed-loop khác nhau như thế nào?
3. Coordinated omission làm sai lệch latency ra sao?
4. Vì sao p99 quan trọng hơn latency trung bình trong một số workload?
5. Phân biệt volume skew, access skew và routing skew.
6. Zipf distribution mô phỏng hành vi người dùng nào?
7. Vì sao custom routing theo tenant có thể tạo hot shard?
8. Vì sao số shard bằng nhau không bảo đảm workload cân bằng?
9. Khi nào nên tăng shard count và vì sao không thể đổi trực tiếp primary shard count của index hiện tại?
10. Vì sao phải theo dõi cả successful throughput và offered load?
11. Một HTTP 200 từ Bulk API có đủ chứng minh mọi document đã index thành công không?
12. Soak test cần quan sát heap, merge và queue như thế nào?
13. Làm sao phân biệt Elasticsearch bottleneck với load generator bottleneck?
14. Vì sao phải giữ cùng seed, corpus và track revision khi so sánh benchmark?
15. Sau khi giảm tải, những metric nào cho biết cluster đã hồi phục?

## 24. Tài liệu tham khảo

- [Elasticsearch Rally — Command Line Reference](https://esrally.readthedocs.io/en/stable/command_line_reference.html)
- [Elasticsearch Rally — Track Reference](https://esrally.readthedocs.io/en/stable/track.html)
- [Elasticsearch Rally — Run a Benchmark](https://esrally.readthedocs.io/en/stable/race.html)
- [Elastic — Hot spotting](https://www.elastic.co/docs/troubleshoot/elasticsearch/hotspotting)
- [Elastic — Size your Elasticsearch shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards)
- [Elastic — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed)
- [Elastic — Node statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
- [Elastic — Shard request cache](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-request-cache)
- [Elastic — Index refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elastic — Indexing pressure settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-pressure-settings)

Kiểm thử tải có ý nghĩa khi nó tái tạo được tốc độ đến, dữ liệu và cách truy cập thực tế. Load test xác định khả năng đáp ứng ở tải mục tiêu; soak test phát hiện suy giảm tích lũy; skew test cho thấy cách tenant, key và routing tập trung tải vào một số shard hoặc node. Kết hợp ba góc nhìn với metrics ở cấp request, node và shard sẽ giúp xác định giới hạn thật của Elasticsearch và kiểm chứng rằng một thay đổi tối ưu cải thiện hệ thống trong điều kiện gần production.

