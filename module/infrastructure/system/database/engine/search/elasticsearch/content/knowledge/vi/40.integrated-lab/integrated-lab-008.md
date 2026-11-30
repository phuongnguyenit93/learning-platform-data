# Đo tải tìm kiếm và ingest để chọn cấu hình shard phù hợp

Cấu hình shard ảnh hưởng trực tiếp đến cách Elasticsearch phân phối dữ liệu, xử lý truy vấn và tiếp nhận document. Quá ít primary shard có thể giới hạn khả năng phân phối workload hoặc làm một shard trở nên quá lớn. Quá nhiều shard làm tăng chi phí quản lý, metadata, segment, recovery và hoạt động nền. Replica có thể tăng khả năng phục vụ tìm kiếm và tính sẵn sàng, nhưng mỗi lần ghi cũng phải được áp dụng lên các bản sao.

Vì vậy, không nên chọn số shard chỉ theo số node hoặc một quy tắc cố định. Bài thực hành này xây dựng một phép đo có kiểm soát cho cả search và ingest, thay đổi số primary shard theo từng vòng, thu thập metric và chọn cấu hình đáp ứng SLO với dư địa vận hành.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Giải thích vai trò của primary shard và replica shard đối với search, ingest và khả năng chịu lỗi.
- Chuẩn bị dữ liệu, mapping và workload đủ đại diện để benchmark.
- So sánh nhiều cấu hình primary shard trong cùng điều kiện.
- Đo throughput ingest, search throughput, p50/p95/p99 latency và tỷ lệ lỗi.
- Đọc metric của node, shard, thread pool, indexing, search và merge để giải thích kết quả.
- Chọn số primary shard và replica dựa trên dữ liệu đo được, kích thước dữ liệu dự kiến và yêu cầu vận hành.

## 1. Cơ sở về shard cần nhớ trước khi đo

Một index được chia thành các primary shard. Mỗi primary shard là một phần dữ liệu độc lập và có thể được phân phối lên các data node khác nhau. Elasticsearch dùng shard để chia công việc indexing và search, đồng thời phân phối dữ liệu qua cluster.

Replica shard là bản sao của primary shard. Replica giúp duy trì khả năng phục vụ khi node gặp sự cố và có thể nhận truy vấn tìm kiếm. Khi ghi document, Elasticsearch phải đảm bảo thao tác được áp dụng trên primary và các replica theo cơ chế replication, vì vậy tăng replica thường làm tăng công việc ghi và dung lượng lưu trữ.

| Thành phần | Ảnh hưởng chính | Điều cần quan sát trong benchmark |
| --- | --- | --- |
| Primary shard | Phân vùng dữ liệu và song song hóa indexing/search | Throughput ingest, search latency, kích thước shard, phân bố tải |
| Replica shard | Dự phòng dữ liệu và thêm shard copy có thể phục vụ search | Search throughput, tính sẵn sàng, chi phí ghi và dung lượng |
| Data node | Cung cấp CPU, RAM, heap, disk và network cho shard | CPU, heap, disk I/O, network, số shard trên node |
| Coordinating node | Nhận request, phân phối truy vấn và tổng hợp kết quả | CPU, latency đầu-cuối, lượng request đồng thời |

Với một index có `P` primary shard và `R` replica trên mỗi primary, tổng số shard copy cần phân bổ là:

`Shard copies = P × (1 + R)`

Ví dụ, 4 primary shard và 1 replica tạo ra 8 shard copy. Các bản sao của cùng một shard không được đặt trên cùng một node. Khả năng phân bổ còn phụ thuộc số data node, allocation awareness, tier và dung lượng còn trống.

### Tại sao số shard ảnh hưởng đến hiệu năng?

Khi search, Elasticsearch thường gửi phần truy vấn tới các shard liên quan, sau đó tổng hợp kết quả. Tăng số shard có thể tăng mức song song, nhưng cũng làm tăng số tác vụ phân phối, phản hồi trung gian, segment và công việc merge. Với truy vấn nhỏ hoặc index ít dữ liệu, chi phí điều phối có thể lớn hơn lợi ích song song.

Khi ingest, nhiều primary shard có thể cho phép ghi song song trên nhiều node và shard. Tuy nhiên, mỗi shard có segment, buffer, translog và công việc merge riêng. Quá nhiều shard nhỏ tạo overhead và có thể làm throughput giảm.

Replica thường hữu ích cho search read throughput và khả năng chịu lỗi. Replica không phải cách trực tiếp để tăng tốc indexing: mọi thao tác ghi vẫn cần được replication. Kết quả thực tế phụ thuộc workload, tài nguyên và cách Elasticsearch phân phối request, vì vậy phải đo riêng cả ingest-only, search-only và mixed workload.

### Một số điều không thể thay đổi tùy ý

Số primary shard được xác định khi tạo index. Có thể thay đổi số replica động, nhưng không thể chỉ cập nhật `number_of_shards` trên index đã tồn tại để chuyển từ 4 primary sang 8 primary. Muốn đổi số primary shard, cần lập kế hoạch dùng split, shrink hoặc reindex sang index mới theo điều kiện tương thích của phiên bản.

Do đó, phép benchmark cần tạo index mới cho từng ứng viên primary shard và nạp cùng một bộ dữ liệu vào từng index.

## 2. Xác định câu hỏi và tiêu chí đo

Trước khi chạy benchmark, ghi rõ câu hỏi cần trả lời. Ví dụ:

- Cấu hình nào đạt ít nhất 2.000 document/giây khi ingest?
- Ở 150 truy vấn/giây, p95 search latency có thấp hơn 200 ms không?
- Khi search và ingest đồng thời, p99 latency có vượt ngưỡng nghiệp vụ không?
- Thêm một replica có cải thiện search throughput đủ để bù chi phí ghi và storage không?
- Cấu hình có còn đáp ứng khi dữ liệu tăng gấp đôi hoặc khi một node bảo trì không?

Không chọn một cấu hình chỉ vì nó có throughput cao nhất trong một lần chạy. Kết quả phải đáp ứng đồng thời yêu cầu dữ liệu, SLO, tính sẵn sàng, chi phí và dư địa tăng trưởng.

### Các chỉ số cần thu thập

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Ingest | Documents/second, MB/second, bulk latency | Tốc độ ghi và độ trễ của luồng ingest |
| Ingest | Rejected, failed items, retry count | Áp lực hoặc lỗi khi ghi |
| Search | Queries/second, p50, p95, p99 latency | Năng lực và độ trễ truy vấn |
| Search | Timeout, failed shard, partial result | Độ tin cậy của kết quả |
| Node | CPU, heap, GC, disk I/O, network | Tài nguyên và điểm nghẽn của node |
| Shard | Store size, document count, segment count, shard distribution | Kích thước và độ cân bằng dữ liệu |
| Thread pool | Active, queue, rejected, completed | Tình trạng nghẽn ở các nhóm tác vụ |
| Cluster | Health, relocation, pending tasks, recovery | Trạng thái cluster trong lúc đo |

Ghi lại thời điểm bắt đầu/kết thúc, version, số node, loại máy, storage, số shard, replica, refresh interval, mapping, dataset và công cụ tạo tải. Nếu thiếu các thông tin này, kết quả giữa hai lần chạy khó so sánh.

## 3. Chuẩn bị môi trường benchmark

Dùng môi trường thử nghiệm có topology và cấu hình gần với production. Không tạo tải benchmark trên cluster production đang phục vụ người dùng vì phép đo có thể làm tăng latency và gây từ chối request.

Giữ cố định các điều kiện sau trong một vòng so sánh:

- Cùng Elasticsearch version và cùng loại node, CPU, RAM, disk, network.
- Cùng số data node và coordinating node.
- Cùng mapping, analyzer, ingest pipeline và dữ liệu.
- Cùng refresh interval, translog policy và các setting liên quan.
- Cùng bulk size, concurrency, query mix và thời gian chạy.
- Cùng trạng thái replica khi so sánh primary shard count.
- Không chạy snapshot, relocation, reindex hoặc tác vụ bảo trì khác trong lúc đo.

Nếu dùng một cluster cho nhiều ứng viên, chạy lần lượt từng cấu hình, xóa index thử nghiệm cũ sau khi đã lưu kết quả và chờ cluster ổn định. Không để tất cả index ứng viên cùng chiếm tài nguyên trong lúc đo. Nếu có đủ hạ tầng, các cluster thử nghiệm giống nhau có thể giúp so sánh song song, nhưng cần đảm bảo chúng thực sự tương đương.

### Chọn workload đại diện

Tập dữ liệu nên có kích thước, phân bố field, độ dài text, tỷ lệ document cập nhật và số lượng document gần với hệ thống thực. Nếu dữ liệu thử quá nhỏ, toàn bộ index có thể nằm trong cache và không thể hiện hành vi khi cluster phải đọc disk.

Workload search nên gồm các truy vấn thật: full-text, term/filter, range, sort, aggregation, pagination và các truy vấn nặng nhất. Workload ingest nên dùng đúng kích thước document, bulk size, pipeline và tốc độ phát sinh dữ liệu dự kiến.

Nếu dùng Elasticsearch Rally, hãy tạo track riêng mô tả corpus và operations cho bulk indexing cùng các truy vấn nghiệp vụ. Track mặc định hữu ích để kiểm tra công cụ, nhưng không thay thế dữ liệu và query của hệ thống đang triển khai.

### Ma trận cấu hình thử

Chọn một nhóm ứng viên vừa đủ để thấy xu hướng. Ví dụ:

| Lần thử | Primary shard | Replica | Mục đích |
| --- | ---: | ---: | --- |
| A | 1 | 1 | Mốc ít shard |
| B | 2 | 1 | Tăng song song |
| C | 4 | 1 | Ứng viên trung bình |
| D | 8 | 1 | Kiểm tra chi phí khi shard count cao hơn |

Các con số trên chỉ là ma trận minh họa. Chọn ứng viên theo dung lượng dữ liệu, số data node, giới hạn dịch vụ và cách phân vùng hiện tại. Giữ replica bằng 1 khi so sánh primary shard để cô lập tác động của số primary.

Sau khi chọn được một hoặc hai cấu hình primary tốt, chạy vòng thứ hai để so sánh replica 0, 1 và 2 nếu topology và dịch vụ cho phép. Không thay đổi primary và replica cùng lúc trong một phép thử, vì sẽ khó xác định nguyên nhân kết quả thay đổi.

## 4. Tạo index thử nghiệm

Ví dụ dưới đây tạo index sản phẩm với 4 primary shard và 1 replica. Tạo index tương tự cho các ứng viên khác, chỉ thay `number_of_shards`; giữ nguyên mapping và các setting còn lại.

```http
PUT /products-p4
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": { "keyword": { "type": "keyword" } }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "available": { "type": "boolean" },
      "created_at": { "type": "date" },
      "tags": { "type": "keyword" }
    }
  }
}
```

Tạo index `products-p1`, `products-p2` và `products-p8` theo cùng cấu trúc. Đợi replica được allocate và cluster ổn định trước khi bắt đầu phép đo search. Nếu replica chưa được cấp phát, kết quả benchmark sẽ không phản ánh cấu hình dự kiến.

Kiểm tra trạng thái:

```http
GET /_cluster/health
GET /_cat/shards/products-p4?v
GET /_cat/indices/products-p4?v
```

## 5. Nạp cùng một bộ dữ liệu cho từng ứng viên

Dùng Bulk API để giảm overhead request. Mỗi document nên có ID ổn định để đối soát và tránh tạo bản ghi khác nhau giữa các ứng viên.

```http
POST /products-p4/_bulk
{"index":{"_id":"p-000001"}}
{"product_id":"p-000001","title":"Wireless noise cancelling headphones","description":"Over-ear audio device with active noise cancellation","category":"audio","price":129.90,"available":true,"created_at":"2026-10-01T10:00:00Z","tags":["wireless","headphones"]}
{"index":{"_id":"p-000002"}}
{"product_id":"p-000002","title":"Mechanical keyboard","description":"Compact keyboard with tactile switches","category":"accessories","price":89.50,"available":true,"created_at":"2026-10-02T10:00:00Z","tags":["keyboard","mechanical"]}
```

Đây là hai document minh họa; benchmark thực tế cần corpus đủ lớn và đại diện. Bulk request phải dùng định dạng NDJSON, mỗi action và document nằm trên dòng riêng, kết thúc bằng newline. Gửi cùng corpus vào từng index ứng viên.

Ghi lại:

- Tổng số document dự kiến và số document thực sự được index.
- Kích thước corpus theo byte và dung lượng index sau ingest.
- Bulk size theo document và byte.
- Số request đồng thời, số lần retry và số item lỗi.
- Thời gian hoàn tất và tốc độ document/giây, MB/giây.

Nếu chạy lại ingest trên cùng index, thao tác `index` với ID cũ sẽ ghi đè document và không còn đo được luồng tạo mới giống lần đầu. Hãy tạo index mới cho mỗi lần lặp hoặc dùng bộ ID mới theo kế hoạch. Không trộn kết quả của lần tạo mới với lần cập nhật document.

### Giữ refresh và replica nhất quán

Refresh interval ảnh hưởng đến độ trễ xuất hiện document trong search và chi phí refresh/segment. Giữ cùng giá trị cho mọi ứng viên. Nếu workload production là ingest liên tục với refresh mỗi giây, benchmark chính phải dùng cấu hình tương ứng.

Có thể thực hiện thêm một phép đo bulk load theo lô với `refresh_interval: -1`, sau đó bật lại refresh trước khi đo search. Ghi rõ đây là bài đo batch load riêng; không dùng kết quả này đại diện cho ingest realtime.

Không giảm replica về 0 trong một số ứng viên nhưng giữ replica 1 ở các ứng viên khác. Nếu muốn đo replica 0, chạy thành một vòng so sánh riêng và hiểu rằng cấu hình này không có bản sao dự phòng cho index đó.

## 6. Xây dựng workload tìm kiếm

Tạo một tập truy vấn cố định và phân phối chúng theo tỷ lệ gần với traffic thực. Ví dụ, workload sản phẩm có thể gồm full-text search, lọc theo category/availability, range giá, sort theo thời gian và aggregation theo category.

Truy vấn full-text kết hợp filter:

```http
POST /products-p4/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless noise cancelling",
            "fields": ["title^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price": { "lte": 200 } } }
      ]
    }
  },
  "sort": ["_score", { "created_at": "desc" }]
}
```

Truy vấn aggregation:

```http
POST /products-p4/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    },
    "average_price": {
      "avg": { "field": "price" }
    }
  }
}
```

Chạy workload bằng Elasticsearch Rally, k6, JMeter hoặc một client có thể điều khiển concurrency và ghi lại latency. Dùng cùng query mix, tham số, số client, thời gian warm-up và thời gian đo cho tất cả ứng viên.

Đo riêng hai trạng thái cache nếu chúng có ý nghĩa với hệ thống:

- Warm cache: chạy warm-up trước, sau đó đo khi query và data thường dùng đã được cache.
- Cold hoặc ít cache: bắt đầu từ trạng thái cache ít được sử dụng theo quy trình thử nghiệm có thể lặp lại.

Không dùng thao tác xóa cache tùy tiện làm đại diện cho production nếu production không có hành vi đó. Ghi rõ trạng thái cache để người đọc hiểu phép đo.

## 7. Chạy benchmark theo từng giai đoạn

Thực hiện theo trình tự để xác định shard count và replica ảnh hưởng đến từng loại tải như thế nào.

### Giai đoạn A: Baseline và xác nhận dữ liệu

1. Ghi lại cluster health, node metrics, shard allocation và cấu hình index.
2. Nạp corpus giống nhau vào index ứng viên.
3. Refresh index và kiểm tra document count.
4. Xác nhận mapping, shard size, replica allocation và không có shard relocation.
5. Chạy một số query thủ công để kiểm tra kết quả đúng.

### Giai đoạn B: Đo ingest riêng

Chạy bulk indexing với cùng bulk size và concurrency. Bắt đầu ở concurrency thấp, tăng từng bước cho đến khi đạt throughput mục tiêu hoặc thấy dấu hiệu bão hòa. Không tăng đồng thời bulk size, số client và refresh interval vì sẽ không biết yếu tố nào tạo ra thay đổi.

Theo dõi documents/second, MB/second, bulk latency, failed items, retry, write thread pool queue/rejected, indexing pressure, CPU, heap, disk I/O và merge. Nếu queue hoặc rejection tăng liên tục, mức tải hiện tại có thể vượt khả năng xử lý bền vững.

### Giai đoạn C: Đo search riêng

Sau khi dữ liệu đã ổn định, chạy workload tìm kiếm theo concurrency đã định. Thực hiện warm-up giống nhau cho từng ứng viên. Ghi QPS, p50, p95, p99, timeout, failed shard, CPU, heap, search thread pool queue/rejected và disk read.

Một cấu hình có QPS cao nhưng p99 vượt SLO vẫn không đạt yêu cầu. Đọc cả phân vị latency và lỗi, không chỉ lấy thời gian trung bình.

### Giai đoạn D: Đo tải hỗn hợp

Chạy đồng thời ingest và search theo tỷ lệ traffic dự kiến. Đây thường là phép đo gần production nhất vì hai luồng cạnh tranh CPU, heap, disk, network và thread pool.

Quan sát search latency khi ingest tăng, ingest throughput khi search tăng và số lần request bị từ chối. Nếu search-only và ingest-only đều tốt nhưng mixed workload suy giảm mạnh, cần xem lại capacity, refresh/merge, shard distribution hoặc cách tách workload.

### Giai đoạn E: So sánh replica

Giữ primary shard count đã chọn và thay đổi replica. Có thể cập nhật replica động:

```http
PUT /products-p4/_settings
{
  "index": {
    "number_of_replicas": 2
  }
}
```

Đợi cluster hoàn tất allocation và trở lại trạng thái mong muốn trước khi đo. So sánh search throughput, p95/p99, ingest throughput, storage và khả năng phân phối shard copy. Replica count cao hơn có thể tăng khả năng phục vụ đọc nhưng cũng làm tăng dung lượng và công việc replication khi ghi.

### Giai đoạn F: Lặp lại và kiểm soát sai số

Chạy mỗi ứng viên nhiều lần với cùng quy trình, lưu kết quả từng lần và so sánh median cùng độ phân tán. Nếu thứ tự chạy có thể ảnh hưởng cache hoặc trạng thái cluster, thay đổi thứ tự ứng viên giữa các vòng. Đợi merge và recovery ổn định trước khi bắt đầu lần kế tiếp.

## 8. Thu thập metric từ Elasticsearch

Dùng API và cat API để quan sát trạng thái trong lúc chạy và ngay sau khi kết thúc.

```http
GET /_cluster/health
GET /_cat/nodes?v&h=name,roles,cpu,heap.percent,ram.percent,disk.used_percent
GET /_cat/shards/products-p4?v
GET /_cat/indices/products-p4?v
GET /products-p4/_stats?level=shards
GET /_cat/thread_pool?v
GET /_nodes/stats/indices,jvm,process,os,fs,thread_pool,breaker,indexing_pressure
```

Tùy phiên bản, có thể truy vấn thêm indexing pressure hoặc các metric cụ thể khác. Chỉ yêu cầu metric được phiên bản cluster hỗ trợ và quyền của user cho phép.

Các dấu hiệu cần chú ý:

- CPU cao kéo dài trên data node: có thể query, aggregation, indexing hoặc merge đang tranh chấp compute.
- Heap và GC tăng mạnh: có thể có nhiều shard/segment, request nặng hoặc áp lực bộ nhớ.
- Write queue/rejected tăng: ingest vượt khả năng xử lý tại thời điểm đo.
- Search queue/rejected tăng: search concurrency hoặc chi phí query vượt capacity.
- Disk I/O và merge tăng: segment merge hoặc ghi dữ liệu đang tạo điểm nghẽn.
- Shard size lệch lớn: có thể do dữ liệu phân bố không đều, custom routing hoặc hot shard.
- Shard relocation/recovery diễn ra trong lúc đo: kết quả không phản ánh trạng thái ổn định.

Kết hợp metric cluster với metric từ load generator. Elasticsearch ghi nhận hoạt động nội bộ, còn client cho biết thời gian người dùng thực sự chờ, request timeout và lỗi mạng.

## 9. Bảng ghi kết quả

Ghi kết quả của từng ứng viên vào một bảng thống nhất. Các ô số liệu dưới đây là nơi điền số đo thực tế, không phải giá trị mặc định.

| Primary | Replica | Ingest docs/s | Search QPS | p95 search | p99 search | Rejected | Shard size lớn nhất |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | — | — | — | — | — | — |
| 2 | 1 | — | — | — | — | — | — |
| 4 | 1 | — | — | — | — | — | — |
| 8 | 1 | — | — | — | — | — | — |

Bổ sung bảng ghi cấu hình và điều kiện:

| Thuộc tính | Giá trị cần ghi |
| --- | --- |
| Elasticsearch version | Version chính xác của cluster |
| Node topology | Số node, role, CPU, RAM, heap, disk |
| Dataset | Số document, kích thước corpus, dung lượng index |
| Mapping và pipeline | Hash/version hoặc bản lưu cấu hình |
| Ingest workload | Bulk size, concurrency, refresh interval |
| Search workload | Query mix, concurrency, warm-up và thời gian đo |
| Cluster state | Health, relocation, recovery và node condition |

Đừng chỉ ghi kết quả tốt nhất. Lưu cả lần chạy lỗi, timeout và lý do loại bỏ ứng viên để quyết định có thể được review và tái hiện.

## 10. Cách chọn cấu hình shard

Chọn cấu hình theo thứ tự ưu tiên sau:

1. Loại các cấu hình không đáp ứng tính đúng đắn, yêu cầu tương thích hoặc giới hạn dịch vụ.
2. Loại cấu hình không đạt SLO ingest và search trong mixed workload.
3. Loại cấu hình có rejection, timeout, heap/GC hoặc disk pressure không ổn định.
4. So sánh chi phí, dung lượng, recovery time và khả năng chịu lỗi của các ứng viên còn lại.
5. Chọn cấu hình có dư địa cho peak load và tăng trưởng dữ liệu dự kiến.

Không mặc định cấu hình có nhiều primary shard nhất là nhanh nhất. Cũng không chọn số shard thấp nhất nếu một shard quá lớn, ingest không phân phối được hoặc recovery vượt RTO.

### Ước lượng ban đầu theo dung lượng

Có thể dùng công thức sau để tạo ứng viên ban đầu:

`Primary shard count ≈ ceil(primary data size / target shard size)`

Ví dụ minh họa: nếu primary data dự kiến là 240 GB và mục tiêu thử nghiệm là khoảng 30 GB mỗi primary shard, ứng viên ban đầu là 8 primary shard. Đây chỉ là điểm xuất phát để benchmark; target shard size cần được kiểm chứng theo workload, phần cứng, thời gian recovery và khuyến nghị phù hợp với phiên bản.

Nếu dữ liệu tăng trưởng nhanh, tính dung lượng trong thời hạn lập kế hoạch và kiểm tra cả giai đoạn reindex/merge. Một shard quá lớn có thể kéo dài recovery và làm tăng phạm vi ảnh hưởng khi shard gặp vấn đề.

### Đánh giá theo số node

Shard copy phải được phân bổ trên các node phù hợp và replica của cùng primary không nằm trên cùng node. Số node ảnh hưởng đến khả năng đặt replica, phân phối tải và dung lượng mỗi node, nhưng không có quy tắc đơn giản rằng mỗi node phải có một số shard cố định.

Kiểm tra allocation awareness theo zone/rack nếu cluster có nhiều vùng lỗi. Đảm bảo mỗi shard copy được phân phối theo yêu cầu sẵn sàng và không dồn một phần dữ liệu lên node có disk hoặc CPU đã bão hòa.

### Nhận diện hot shard

Tổng throughput của cluster có thể che giấu một shard nóng. Custom routing, tenant lớn, khóa phân vùng không đều hoặc document tập trung vào một khoảng key có thể khiến một primary nhận phần lớn traffic.

So sánh document count, store size, indexing/search stats và node placement theo từng shard. Nếu phân bố không đều, tăng số shard không chắc giải quyết được vấn đề; cần kiểm tra routing key, dữ liệu và phân phối request.

## 11. Ví dụ diễn giải kết quả

Giả sử một phép đo cho thấy cấu hình 2 primary shard có ingest throughput tốt, nhưng p95 search vượt SLO khi chạy aggregation đồng thời. Cấu hình 4 primary shard có throughput ingest thấp hơn một chút nhưng p95/p99 đạt mục tiêu, không có rejection và shard size cân bằng. Cấu hình 8 primary shard không tăng đáng kể QPS nhưng heap và merge overhead cao hơn.

Trong trường hợp này, 4 primary shard có thể là ứng viên phù hợp hơn nếu chi phí và dung lượng nằm trong giới hạn. Tiếp theo cần thử replica 1 và 2 để xem có cải thiện search concurrency trong mixed workload mà không làm ingest giảm quá mức hay không. Đây là ví dụ về cách suy luận, không phải số liệu benchmark thực tế hoặc khuyến nghị cố định cho mọi cluster.

Nếu mọi cấu hình đều không đạt SLO, không nên tiếp tục tăng shard một cách mù quáng. Hãy xem lại query, mapping, refresh interval, bulk size, hardware, tier, routing và capacity. Có thể điểm nghẽn nằm ở aggregation, disk, network hoặc ứng dụng tạo tải.

## 12. Các lỗi thường gặp khi benchmark

**Dùng corpus quá nhỏ.** Kết quả dễ bị chi phối bởi cache và không thể hiện disk, merge hoặc recovery. Hãy dùng dữ liệu có kích thước đại diện.

**Thay nhiều biến cùng lúc.** Nếu thay primary, replica, refresh interval và bulk size trong cùng lần chạy, không thể kết luận yếu tố nào cải thiện hiệu năng. Mỗi vòng chỉ thay biến đang nghiên cứu.

**So sánh index có mapping khác nhau.** Analyzer hoặc field type khác nhau có thể làm thay đổi dung lượng và query cost. Giữ mapping đồng nhất.

**Đo khi cluster đang recovery hoặc relocation.** Các hoạt động này tiêu thụ tài nguyên và làm kết quả thiếu ổn định. Chờ cluster đạt trạng thái kiểm thử.

**Chỉ đo search hoặc ingest riêng.** Production thường chạy đồng thời. Cần có mixed workload để tìm tranh chấp tài nguyên.

**Chỉ nhìn average latency.** Average có thể che giấu tail latency. Theo dõi p95, p99 và timeout.

**Tăng replica để giải quyết mọi vấn đề.** Replica tăng khả năng đọc và chịu lỗi, nhưng tăng storage và chi phí replication. Xác minh bằng phép đo riêng.

**Chạy lại trên index đã có dữ liệu mà không kiểm soát ID.** Bulk có thể trở thành update thay vì insert. Tạo index mới hoặc ID mới cho từng vòng.

**Dùng kết quả một lần chạy làm quyết định cuối.** Cache, merge và background activity có thể làm sai lệch. Lặp lại và lưu độ phân tán kết quả.

## 13. Checklist hoàn thành lab

- [ ] Đã ghi lại version, topology, tài nguyên và trạng thái cluster.
- [ ] Đã chọn corpus đại diện và lưu mapping, template, pipeline.
- [ ] Đã tạo các index ứng viên với primary shard count khác nhau.
- [ ] Đã giữ replica, refresh interval và workload giống nhau khi so sánh primary shard.
- [ ] Đã xác nhận dữ liệu và shard allocation trước khi đo.
- [ ] Đã đo ingest-only, search-only và mixed workload.
- [ ] Đã thu thập throughput, p50/p95/p99, lỗi, rejected, node và shard metrics.
- [ ] Đã lặp lại các lần chạy và ghi điều kiện thử nghiệm.
- [ ] Đã thử replica count riêng sau khi chọn primary shard ứng viên.
- [ ] Đã kiểm tra hot shard, dung lượng shard và khả năng recovery.
- [ ] Đã chọn cấu hình đáp ứng SLO, chi phí và dư địa tăng trưởng.
- [ ] Đã lưu bảng kết quả và lý do chọn cấu hình để có thể tái hiện.

## 14. Tài liệu tham khảo

Đối chiếu API, setting và công cụ benchmark với phiên bản Elasticsearch đang sử dụng. Các khuyến nghị về kích thước shard hoặc giới hạn tài nguyên chỉ nên dùng làm điểm bắt đầu; kết quả trên workload đại diện mới là căn cứ chọn cấu hình.

- [Elasticsearch shard sizing guidance](https://www.elastic.co/guide/en/elasticsearch/reference/current/size-your-shards.html)
- [Elasticsearch index modules and shard settings](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules.html)
- [Indexing statistics API](https://www.elastic.co/guide/en/elasticsearch/reference/current/indices-stats.html)
- [Nodes stats API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-nodes-stats.html)
- [Cat shards API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat-shards.html)
- [Elasticsearch Rally](https://esrally.readthedocs.io/)

Kết quả benchmark nên được xem là một phần của quyết định thiết kế index. Hãy chọn số primary shard theo kích thước dữ liệu và khả năng song song hóa, chọn replica theo yêu cầu đọc và tính sẵn sàng, rồi xác nhận cả hai bằng search, ingest và mixed workload trong điều kiện có thể lặp lại.
