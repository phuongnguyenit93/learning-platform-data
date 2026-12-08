# Khả năng đọc, ghi, tìm kiếm và tổng hợp phụ thuộc khác nhau giữa backend

Jaeger v2 có thể lưu trace trên nhiều loại backend, nhưng việc cùng triển khai giao diện Jaeger không có nghĩa mọi backend có cùng khả năng đọc, ghi, tìm kiếm và tổng hợp. Mỗi loại cơ sở dữ liệu có mô hình dữ liệu, cách lập chỉ mục, cơ chế xác nhận ghi, retention và khả năng mở rộng riêng. Những khác biệt này ảnh hưởng trực tiếp đến việc tra cứu Trace ID, tìm trace theo service/tag/thời gian, hiển thị đồ thị phụ thuộc, xử lý tải cao và chẩn đoán mất dữ liệu.

Cassandra phù hợp với mô hình key-value phân tán và có lợi thế khi đọc trace theo ID, nhưng khả năng tìm kiếm tổng quát bị giới hạn bởi cách Jaeger xây dựng index và lọc ở phía ứng dụng. Elasticsearch và OpenSearch cung cấp khả năng tìm kiếm, lọc và aggregation mạnh hơn nhờ index tài liệu, nhưng cần quản lý shard, bulk writes, refresh và vòng đời index. Badger lưu bền vững trên đĩa cục bộ nhưng chỉ phù hợp một node; memory storage rất tiện cho demo nhưng mất dữ liệu khi tiến trình dừng. ClickHouse là backend dạng cột có tiềm năng phân tích dữ liệu lớn nhưng vẫn ở trạng thái experimental trong Jaeger v2.23. Kafka đóng vai trò buffer giữa collector và storage thật, không phải nơi Jaeger Query trực tiếp tìm trace.

Bài học này so sánh backend theo bốn nhóm thao tác: ghi trace, đọc trace, tìm kiếm và tổng hợp. Bạn sẽ học cách chọn backend theo tải và yêu cầu vận hành, hiểu những khác biệt về độ bền dữ liệu và khả năng tìm kiếm, phân biệt raw trace storage với dependency/metrics aggregation, và kiểm tra từng lớp khi trace đã được ingest nhưng không thể truy vấn như mong đợi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt write, read-by-ID, search và aggregation trong vòng đời trace.
- Giải thích vì sao backend khác nhau có thể cho kết quả truy vấn và chi phí vận hành khác nhau.
- So sánh memory, Badger, Cassandra, Elasticsearch, OpenSearch và ClickHouse.
- Phân biệt Kafka buffer với backend lưu trữ mà Query đọc.
- Hiểu ảnh hưởng của index, shard, bulk write, refresh và TTL.
- Phân biệt dữ liệu đã được backend xác nhận ghi với dữ liệu đã xuất hiện trong kết quả tìm kiếm.
- Giải thích vì sao dependency graph cần công việc tổng hợp riêng với distributed storage.
- Phân biệt metrics backend của SPM với trace storage.
- Mô tả các service trong gRPC Remote Storage API dành cho backend tùy chỉnh.
- Thiết kế kiểm tra write/read/search/aggregation và chẩn đoán lỗi theo từng lớp.

## 1. Bốn nhóm thao tác của storage

Khi một ứng dụng gửi span đến Jaeger, dữ liệu đi qua collector pipeline và storage exporter. Sau đó Jaeger Query đọc dữ liệu để phục vụ Search, Trace details, Dependencies hoặc các API. Có thể chia vòng đời này thành bốn nhóm thao tác:

| Thao tác | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Write | Backend nhận và lưu span như thế nào? | Ghi batch span qua OTLP pipeline |
| Read | Có thể đọc lại trace bằng định danh nào? | Lấy trace theo Trace ID |
| Search | Có thể tìm trace bằng điều kiện nào và chi phí ra sao? | Service, operation, tag, thời gian, duration |
| Aggregation | Có thể tổng hợp dữ liệu thành cấu trúc nào? | Service dependency graph, RED metrics |

Bốn thao tác này liên quan nhưng không đồng nhất. Một backend có thể ghi trace nhanh nhưng tìm kiếm theo nhiều tag tốn kém. Một backend có thể lưu dữ liệu bền vững nhưng kết quả chỉ xuất hiện trong Search sau chu kỳ refresh. Một hệ thống có thể đọc được từng trace nhưng chưa có dữ liệu dependency graph vì job tổng hợp chưa chạy.

```mermaid
flowchart LR
    A["Ứng dụng OTLP"] --> B["Collector pipeline"]
    B --> C["Storage exporter"]
    C --> D["Trace backend"]
    D --> E["Read by Trace ID"]
    D --> F["Search theo service/tag/time"]
    D --> G["Aggregation jobs hoặc Query"]
    E --> H["Jaeger Query / UI"]
    F --> H
    G --> H
```

### Write không đồng nghĩa với searchable

Một span có thể đã được backend xác nhận ghi nhưng chưa xuất hiện trong kết quả tìm kiếm. Ví dụ Elasticsearch xác nhận bulk request đã ghi bền vững, nhưng document chưa được đưa vào search view cho đến lần refresh index tiếp theo. Ngược lại, một write có thể được collector chấp nhận trước khi backend thực sự xác nhận lưu nếu pipeline dùng queue hoặc chế độ ghi bất đồng bộ.

Khi điều tra “đã gửi trace nhưng không tìm thấy”, cần xác định chính xác điểm cuối cùng đã xác nhận thành công: receiver, processor, exporter, backend write, refresh/index và Query. Chỉ nhìn HTTP response từ OTLP receiver không chứng minh span đã bền vững và có thể tìm kiếm.

### Read by ID khác search

Read by ID thường bắt đầu từ một định danh cụ thể và có thể dùng key hoặc partitioning trực tiếp. Search cần tìm các trace thỏa nhiều điều kiện trên một tập dữ liệu rộng hơn. Vì vậy, backend tối ưu cho key lookup chưa chắc tối ưu cho truy vấn kết hợp service, operation, tag và thời gian.

### Aggregation là lớp riêng

Dependency graph và RED metrics không tự động xuất hiện chỉ vì raw trace đã được lưu. Chúng cần cơ chế tính toán và lưu dữ liệu dẫn xuất: tính on-demand, batch job, streaming job, metrics connector hoặc truy vấn aggregation của backend. Cần kiểm tra cả raw trace và dữ liệu tổng hợp.

## 2. Ma trận capability của các backend

Bảng sau tóm tắt đặc tính vận hành của các backend Jaeger v2.23. Đây là định hướng so sánh, không phải benchmark tuyệt đối; throughput và latency thực tế phụ thuộc workload, schema, cấu hình, phần cứng và phiên bản database.

| Backend | Ghi trace | Đọc trace | Tìm kiếm | Tổng hợp và giới hạn chính |
|---|---|---|---|---|
| Memory | Ghi trực tiếp vào RAM | Đọc trace còn trong RAM | Tìm trên tập trace trong bộ nhớ | Dependency graph có thể tính on-demand; mất dữ liệu khi tiến trình dừng |
| Badger | Ghi vào local disk | Đọc từ embedded key-value store | Phù hợp node đơn; không có năng lực scale-out | Không chia sẻ local store giữa collector/query độc lập nếu không qua remote storage |
| Cassandra | Ghi phân tán qua CQL | Đọc theo Trace ID hiệu quả | Search được Jaeger xây trên key-value/index phụ, hạn chế hơn ES/OS | TTL native; dependency graph cần job riêng với distributed storage |
| Elasticsearch | Bulk document writes | Đọc theo ID và truy vấn index | Search/filter mạnh theo index và mapping | Aggregation linh hoạt; cần quản lý shard, refresh, rollover và durability mode |
| OpenSearch | Bulk document writes, cùng implementation với Elasticsearch | Đọc theo ID và truy vấn index | Search/filter mạnh, hỗ trợ analytics | Phù hợp distributed search; cần quản lý index, shard, retention và write mode |
| ClickHouse | Ghi vào bảng dạng cột, có materialized views | Đọc bằng truy vấn trên bảng | Có tiềm năng query/analytics trên tập dữ liệu lớn | Experimental trong Jaeger v2.23; schema có thể thay đổi |
| Kafka | Ghi message vào topic | Ingester đọc message từ topic | Không phải backend Search của Jaeger Query | Buffer và điểm nối post-processing; cần một trace backend phía sau |

Jaeger v2.23 coi Cassandra, Elasticsearch và OpenSearch là các distributed storage backend chính; ClickHouse là experimental. Tài liệu Jaeger khuyến nghị OpenSearch thay cho Cassandra cho triển khai production quy mô lớn, chủ yếu do khác biệt về search và chi phí index/write amplification. Lựa chọn vẫn phải dựa trên workload và năng lực vận hành của tổ chức.

## 3. Memory: đơn giản, nhanh để bắt đầu, không bền vững

Memory storage giữ trace trong RAM của tiến trình Jaeger. Nó không cần database bên ngoài và thuận tiện cho local development, demo hoặc kiểm thử luồng OTLP → Query.

Ví dụ:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: local_memory
```

### Khả năng theo từng thao tác

- **Write:** collector ghi span vào bộ nhớ của tiến trình. Không có bước commit bền vững xuống database.
- **Read:** Query đọc các trace hiện đang được giữ trong RAM.
- **Search:** điều kiện tìm kiếm chỉ có thể khớp với tập trace hiện có trong bộ nhớ.
- **Aggregation:** dependency graph có thể được tính on-demand từ các trace trong memory khi người dùng mở trang Dependencies.

### Giới hạn

Dữ liệu mất khi tiến trình thoát hoặc restart. Memory storage không được thiết kế cho production workload. Có thể đặt `max_traces` để giới hạn số trace giữ trong RAM; khi trace bị loại khỏi bộ nhớ, người dùng không thể đọc hoặc tìm chúng nữa.

Memory phù hợp khi mục tiêu là kiểm tra nhanh một cấu hình hoặc minh họa tính năng. Nó không phù hợp khi cần retention dài hạn, nhiều replica Query/Collector độc lập hoặc khả năng phục hồi sau restart.

### Khi nào chọn?

- Local development hoặc workshop.
- Demo một luồng OTLP đơn giản.
- Kiểm thử cấu hình và instrumentation.
- Môi trường tạm thời không yêu cầu giữ trace.

Không dùng memory storage làm căn cứ đo retention, durability hoặc khả năng scale của hệ thống production.

## 4. Badger: lưu bền vững trên local disk, giới hạn một node

Badger là embedded key-value database được nhúng trong Jaeger binary. Dữ liệu lưu trên filesystem nên có thể tồn tại qua lần restart của tiến trình, khác với memory storage.

### Khả năng theo từng thao tác

- **Write:** Jaeger ghi vào local database trên đĩa.
- **Read:** Jaeger đọc dữ liệu từ cùng local store.
- **Search:** khả năng truy vấn bị giới hạn bởi mô hình và phạm vi một node; không nên xem nó như một search cluster phân tán.
- **Aggregation:** không tự cung cấp dependency aggregation phân tán; các nhu cầu tổng hợp cần được xem xét theo topology và khả năng storage cụ thể.

### Ràng buộc triển khai quan trọng

Badger chỉ phù hợp triển khai một node và không thể scale ngang để tăng dung lượng hoặc throughput. Local database không tự được chia sẻ giữa hai tiến trình Jaeger riêng biệt. Nếu bật Badger trong collector, tiến trình Query độc lập không thể tự truy cập cùng local store; tài liệu Jaeger nêu hai cách dùng thực tế:

- All-in-one, nơi collector và query dùng cùng tiến trình.
- Kết hợp với Remote Storage component để công bố backend qua gRPC.

Cấu hình Badger cần volume bền vững và quyền filesystem đúng cho user chạy Jaeger. Nếu container được thay thế nhưng volume không được mount lại, dữ liệu có thể không còn ở vị trí mà tiến trình mới đọc.

### Khi nào chọn?

Badger phù hợp với môi trường đơn node cần dữ liệu tồn tại qua restart nhưng không có nhu cầu scale ngang. Nếu cần nhiều collector/query replica hoặc storage phân tán, hãy chọn backend phù hợp hơn.

## 5. Cassandra: key-value phân tán và tìm kiếm do Jaeger xây dựng

Cassandra là distributed database theo mô hình wide-column/key-value. Jaeger dùng schema riêng để lưu span và các thông tin phục vụ truy vấn. Cassandra có thể phân phối dữ liệu trên nhiều node, hỗ trợ replication và TTL ở database.

### Khả năng theo từng thao tác

- **Write:** Jaeger ghi span và các index phụ vào Cassandra qua CQL. Một lần ingest có thể phát sinh nhiều lần ghi, không chỉ một bản ghi span.
- **Read:** đọc trace theo Trace ID là thế mạnh của mô hình key-value.
- **Search:** truy vấn theo service, operation, thời gian và tag được Jaeger xây trên các index/query phụ; backend không có khả năng search tổng quát như Elasticsearch/OpenSearch.
- **Aggregation:** dependency graph không nên được dựng bằng cách quét toàn bộ Cassandra mỗi lần mở UI; cần công việc tổng hợp riêng.

### Vì sao search có trade-off?

Cassandra tối ưu cho truy vấn theo partition/key đã biết. Một truy vấn tìm mọi trace có một tag hoặc kết hợp nhiều điều kiện không giống việc đọc một trace theo ID. Jaeger phải duy trì index phụ cho service name, operation name và tag, sau đó kết hợp/lọc ở phía backend Jaeger. Tài liệu FAQ của Jaeger cảnh báo cách này có thể bị giới hạn và đôi khi cho kết quả không nhất quán so với search trên OpenSearch.

Việc index thêm service, operation và từng tag làm tăng write amplification. Vì vậy, mặc dù một thao tác ghi đơn lẻ có thể nhanh, tổng chi phí ghi trace có thể cao hơn kỳ vọng khi số lượng tag lớn.

### TTL và schema

Cassandra hỗ trợ TTL native. Jaeger cấu hình thời gian sống cho trace và dependency data qua schema. Ví dụ minh họa:

```yaml
extensions:
  jaeger_storage:
    backends:
      cassandra_store:
        cassandra:
          schema:
            create: true
            keyspace: jaeger_dc1
            datacenter: dc1
            trace_ttl: 48h
            dependencies_ttl: 48d
            compaction_window: 2h
            replication_factor: 3
```

Giá trị trên chỉ minh họa cấu trúc; keyspace, datacenter, replication factor, TTL và compaction window phải được thiết kế theo topology thực tế. Không dùng replication factor 3 nếu cluster không có đủ node/rack theo kế hoạch replication.

### Khi nào chọn?

Cassandra có thể phù hợp khi tổ chức đã vận hành Cassandra tốt, cần phân tán dữ liệu và có workload ưu tiên đọc trace theo ID. Nếu người dùng thường xuyên tìm kiếm bằng nhiều tag, service và điều kiện kết hợp, cần đánh giá kỹ giới hạn search và chi phí index trước khi chọn.

## 6. Elasticsearch: search index, bulk write và quản lý độ bền

Elasticsearch lưu span dưới dạng document trong index. Jaeger dùng mapping riêng và các index phục vụ span, service, operation và dependency. Mô hình này giúp Query tận dụng khả năng search/filter và aggregation của Elasticsearch.

### Khả năng theo từng thao tác

- **Write:** Jaeger dùng Elasticsearch Bulk API để ghi span theo batch.
- **Read:** có thể đọc document và truy vấn trace theo Trace ID.
- **Search:** index hỗ trợ tìm kiếm theo service, operation, time, tag và các điều kiện khác hiệu quả hơn mô hình key-value thuần.
- **Aggregation:** Elasticsearch hỗ trợ aggregation; Jaeger cũng có thể dùng backend này cho một số nhu cầu metrics/SPM trực tiếp theo cấu hình.

### Hai write mode

Jaeger v2.23 hỗ trợ `async` và `sync`:

| Chế độ | Hành vi | Trade-off |
|---|---|---|
| `async` (mặc định) | Append span vào buffer phía client; worker nền gửi Bulk request sau | Throughput và latency pipeline tốt hơn, nhưng lỗi flush có thể chỉ được log/count sau khi pipeline đã báo chấp nhận |
| `sync` | Mỗi batch chờ Bulk API xác nhận; lỗi trả về pipeline | Lỗi ghi có thể kích hoạt retry/back-pressure, đổi lại thêm latency mỗi batch |

Ví dụ:

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: fail
          bulk_processing:
            max_bytes: 5000000
```

Ở chế độ async, pipeline có thể đã chuyển tiếp sau khi đưa span vào buffer. Nếu lần flush sau thất bại, sender không nhận được lỗi để retry. Ở chế độ sync, Jaeger chờ Elasticsearch acknowledge request và có thể trả lỗi khi document không được lưu.

### Durability khác search visibility

Một Bulk response thành công thường xác nhận document đã được backend ghi bền vững theo cấu hình translog, nhưng không đồng nghĩa document đã xuất hiện trong Search. Khả năng tìm kiếm phụ thuộc refresh interval của index; mặc định Elasticsearch thường refresh theo chu kỳ khoảng một giây. Jaeger không ép refresh sau mỗi write vì forced refresh làm giảm throughput.

Vì vậy có thể xảy ra tình huống:

1. Collector gửi span.
2. Elasticsearch trả Bulk success.
3. Span đã bền vững.
4. Query ngay lập tức chưa tìm thấy span.
5. Sau refresh, Search thấy document.

Khi điều tra độ trễ ingest, cần phân biệt khoảng trễ refresh bình thường với write failure thực sự.

### Poison pill và document lỗi

Một span có attribute type xung đột mapping có thể bị Elasticsearch từ chối liên tục. Trong sync mode, `poison_pill_handling` quyết định:

- `fail`: batch trả lỗi để retry; dữ liệu lỗi có thể chặn các span phía sau cho đến khi sửa mapping hoặc xử lý document.
- `drop`: document bị từ chối bị loại và ghi log; pipeline có thể tiếp tục nhưng span đó bị mất.
- Dead-letter pipeline: chuyển span bị từ chối sang nhánh xử lý riêng nếu topology được cấu hình hỗ trợ.

Lựa chọn phải phù hợp yêu cầu không mất dữ liệu và quy trình xử lý lỗi. Không đặt drop chỉ để pipeline xanh nếu tổ chức cần giữ mọi span.

### Index lifecycle

Jaeger hỗ trợ time-based indices, manual rollover và Elasticsearch ILM. Cần thiết kế:

- Số shard và replica lúc tạo index.
- Daily/hourly index hoặc alias rollover.
- Retention và cleanup.
- Mapping và template.
- Read/write aliases nếu dùng rollover.

Index lifecycle ảnh hưởng cả chi phí ghi, tốc độ tìm kiếm và khả năng giữ trace cũ. Nếu index bị xóa khỏi read alias hoặc bị retention cleanup, trace sẽ không còn tìm thấy dù ứng dụng đã gửi thành công trước đó.

## 7. OpenSearch: search phân tán với implementation tương tự Elasticsearch

OpenSearch là distributed search/analytics engine mà Jaeger hỗ trợ trực tiếp. Trong Jaeger v2, implementation OpenSearch tương tự Elasticsearch; phần lớn thảo luận về bulk write mode và poison-pill handling cũng áp dụng.

### Khả năng theo từng thao tác

- **Write:** ghi span qua bulk document indexing.
- **Read:** truy xuất trace theo ID và đọc span từ index.
- **Search:** tận dụng index để lọc service, operation, tag, time và các điều kiện truy vấn.
- **Aggregation:** có thể dùng aggregation và analytics; Jaeger Query cũng hỗ trợ một số chức năng metrics trực tiếp khi cấu hình đúng.

Tài liệu Jaeger v2.23 liệt kê OpenSearch 1.x, 2.x và 3.x là các phiên bản được hỗ trợ. Hãy kiểm tra compatibility matrix của đúng release Jaeger và backend đang triển khai trước khi nâng cấp.

### Vì sao Jaeger khuyến nghị OpenSearch cho quy mô lớn?

FAQ của Jaeger so sánh OpenSearch với Cassandra ở hai điểm:

- OpenSearch cung cấp search mạnh hơn, trong khi Cassandra buộc Jaeger xây dựng nhiều phần search ở phía ứng dụng trên key-value/index phụ.
- Cassandra có thể ghi từng thao tác nhanh, nhưng index phụ cho service, operation và tags làm tăng write amplification. Tổng throughput thực tế có thể không vượt OpenSearch như suy đoán từ tốc độ một write đơn lẻ.

Đây là khuyến nghị của dự án Jaeger cho triển khai quy mô lớn, không phải bảo đảm OpenSearch luôn tốt hơn trong mọi workload. Cần benchmark với kích thước span, số attributes, số service, retention và truy vấn thực tế.

### Cấu hình tham khảo

```yaml
extensions:
  jaeger_storage:
    backends:
      os_store:
        opensearch:
          server_urls:
            - http://opensearch:9200
          # Bổ sung TLS, authentication, index và timeout
          # theo môi trường triển khai.
  jaeger_query:
    storage:
      traces: os_store
```

Không sao chép cấu hình mẫu rồi bỏ qua xác thực, TLS, shard hoặc retention. Trong production, endpoint, credentials và chứng thư phải được quản lý theo chính sách bảo mật của cluster.

## 8. ClickHouse: backend phân tích dạng cột còn experimental

ClickHouse là cơ sở dữ liệu dạng cột, tối ưu cho ingestion throughput cao và truy vấn nhanh trên tập dữ liệu lớn. Mô hình cột, nén dữ liệu và vectorized execution có thể phù hợp với trace analytics.

Jaeger v2.23 hỗ trợ ClickHouse ở trạng thái experimental. Schema có thể thay đổi phá vỡ tương thích giữa các phiên bản. Tài liệu phiên bản này liệt kê ClickHouse 26.x.

### Khả năng theo từng thao tác

- **Write:** Jaeger ghi span vào các bảng; một số bảng phụ được cập nhật qua materialized views khi span mới đến.
- **Read:** Query đọc dữ liệu từ bảng và schema của Jaeger.
- **Search:** có tiềm năng truy vấn phân tích trên tập dữ liệu lớn, nhưng cần kiểm tra những query được backend Jaeger hỗ trợ trong release cụ thể.
- **Aggregation:** ClickHouse mạnh về analytics và aggregation ở cấp database; tuy nhiên không suy luận rằng mọi Jaeger aggregation hoặc dependency graph đều tự động được hỗ trợ như Elasticsearch/OpenSearch.

Ví dụ cấu hình/khởi chạy cần dùng file sample đúng phiên bản Jaeger. Schema có thể được tạo tự động khi bật `create_schema: true`; bảng và materialized views được tạo theo cấu hình.

### Khi nào cân nhắc?

ClickHouse đáng thử khi workload cần ingestion lớn và phân tích dữ liệu dạng cột. Vì backend vẫn experimental trong Jaeger v2.23, chỉ nên dùng sau khi thử nghiệm tương thích, hiệu năng, backup/restore, upgrade và schema migration. Không chọn làm backend production chỉ dựa trên benchmark ClickHouse độc lập mà chưa kiểm tra Jaeger Query và Jaeger storage implementation.

## 9. Kafka: buffer giữa collector và storage thật

Kafka thường xuất hiện trong sơ đồ Jaeger nhưng không nên nhầm với trace storage backend mà Query trực tiếp tìm kiếm. Kafka là message broker trung gian: collector gửi trace data vào topic, ingester đọc message và ghi vào backend lưu trữ thực tế.

```mermaid
flowchart LR
    A["Ứng dụng"] --> B["Jaeger Collector"]
    B -->|Kafka exporter| C["Kafka topic"]
    C -->|Kafka receiver| D["Jaeger Ingester"]
    D --> E["Cassandra / Elasticsearch / OpenSearch / ..."]
    E --> F["Jaeger Query"]
```

### Vai trò của Kafka

- Hấp thụ burst khi collector nhận trace nhanh hơn storage trong thời gian ngắn.
- Tách tốc độ ingest khỏi tốc độ ghi backend.
- Cho phép scale ingester theo partitions.
- Cung cấp điểm nối cho post-processing data pipeline.
- Giữ message theo retention của Kafka để consumer có thể đọc lại trong giới hạn offset/retention.

### Khả năng theo thao tác

| Thao tác | Kafka đảm nhiệm? |
|---|---|
| Nhận message từ collector | Có |
| Buffer và phân phối message | Có |
| Read trace theo Trace ID cho Jaeger UI | Không, cần trace backend phía sau |
| Search theo service/tag/time của Jaeger Query | Không |
| Lưu trace theo schema Jaeger để Query đọc | Không, ingester phải ghi vào storage |
| Là nguồn cho post-processing | Có |

### Delivery guarantee cần cấu hình

Với cấu hình mặc định, Kafka receiver có thể commit offset khi pipeline đã nhận record, trước khi backend storage thực sự ghi xong. Nếu backend gặp outage, Kafka có thể coi message đã được xử lý trong khi span chưa bền vững ở storage.

Để tăng độ bảo đảm, cần phối hợp receiver message marking, exporter queue `wait_for_result`, retry và write mode của storage. Với Elasticsearch/OpenSearch, tài liệu Jaeger yêu cầu write mode sync để storage trả lỗi khi write thất bại; Cassandra và ClickHouse có hành vi báo lỗi write theo thiết kế backend. Phải kiểm tra cấu hình cụ thể, không mặc định bật Kafka là dữ liệu không thể mất.

Số partition ảnh hưởng khả năng xử lý song song và batch size. Thêm ingester replica có thể tăng capacity đến giới hạn partition, nhưng không tự làm mỗi batch lớn hơn. Nếu storage là bottleneck, tăng collector replica đơn thuần không giải quyết được nguyên nhân gốc.

## 10. So sánh chi tiết theo read, write, search và aggregation

### Write: throughput và xác nhận ghi

| Backend | Đặc điểm write | Rủi ro cần hiểu |
|---|---|---|
| Memory | Ghi vào RAM | Không bền vững qua restart |
| Badger | Ghi local disk | Phụ thuộc một node và filesystem |
| Cassandra | Ghi phân tán, kèm index phụ | Write amplification từ service/operation/tag index |
| Elasticsearch | Bulk API, async hoặc sync | Async có thể che lỗi flush khỏi upstream; sync tăng latency |
| OpenSearch | Bulk write theo implementation tương tự ES | Cần tuning batch, shard, mapping và durability |
| ClickHouse | Columnar insert và materialized views | Experimental schema, cần kiểm tra đường lỗi và upgrade |
| Kafka | Ghi message vào topic | Chưa có trace search cho đến khi ingester ghi storage |

Không so sánh throughput bằng một con số chung khi chưa xác định payload size, span attributes, batch size, concurrency, replication, disk, network và durability mode. Một cấu hình tối ưu tốc độ có thể giảm khả năng phát hiện write failure hoặc tăng lượng dữ liệu cần retry.

### Read: đọc một trace và đọc lịch sử

Đọc trace theo ID là thao tác thường được dùng khi người điều tra đã có Trace ID từ log hoặc incident. Cassandra có lợi thế với truy vấn key-value này. Elasticsearch/OpenSearch cũng hỗ trợ đọc document và dựng trace từ các span được index. Memory và Badger chỉ đọc dữ liệu trong phạm vi store cục bộ của chúng.

Read performance còn phụ thuộc kích thước trace. Một trace có hàng nghìn span có thể cần đọc nhiều document/record, ghép parent-child và chuyển đổi dữ liệu sang model phục vụ UI. Vì vậy, latency không chỉ phụ thuộc vào một lookup.

### Search: khả năng lọc và index

| Điều kiện tìm kiếm | Memory | Badger | Cassandra | Elasticsearch/OpenSearch | ClickHouse |
|---|---|---|---|---|---|
| Trace ID đã biết | Có, trong tập dữ liệu còn giữ | Có, trên local store | Thế mạnh của key lookup | Có, qua index/document | Có, theo implementation |
| Service/operation | Tìm trên dữ liệu trong RAM | Giới hạn theo local store | Qua index phụ do Jaeger quản lý | Search trên index | Phụ thuộc query/schema Jaeger |
| Tag kết hợp nhiều điều kiện | Tập dữ liệu nhỏ, chi phí RAM | Phù hợp node đơn | Hạn chế hơn, có thể phải lọc phía Jaeger | Hỗ trợ search/filter mạnh | Có tiềm năng phân tích, cần kiểm chứng |
| Khoảng thời gian | Chỉ dữ liệu trong RAM | Dữ liệu trên local disk | Phụ thuộc schema/index | Time-based index và query | Phụ thuộc table/schema |
| Search quy mô lớn | Không phù hợp | Không scale ngang | Có trade-off rõ rệt | Thế mạnh chính | Tiềm năng cao nhưng experimental |

Bảng không có nghĩa mọi loại query đều được hỗ trợ giống nhau ở mọi phiên bản. Jaeger Query định nghĩa giao diện truy vấn chung, còn backend adapter phải chuyển giao diện đó thành thao tác database. Những truy vấn backend không hỗ trợ trực tiếp có thể cần index phụ, nhiều lần đọc hoặc lọc ở phía Jaeger.

### Aggregation: dependency graph và SPM

Aggregation cần được phân tích riêng:

- **Memory:** Jaeger có thể tính dependency graph on-demand từ trace còn trong RAM.
- **Cassandra/Elasticsearch/OpenSearch:** quét toàn bộ distributed storage mỗi lần mở Dependencies quá tốn kém; dùng Spark Dependencies batch job hoặc Flink streaming jobs experimental để tạo graph.
- **ClickHouse:** database có khả năng analytical aggregation, nhưng cần kiểm tra Jaeger integration cụ thể; không tự giả định dependency graph được sinh và lưu theo cùng cơ chế.
- **Custom remote storage:** nếu muốn Query tải dependency graph từ backend tùy chỉnh, backend phải triển khai `DependencyReader`.
- **SPM metrics:** có thể được tạo bằng SpanMetrics Connector và lưu ở Prometheus-compatible backend, hoặc cấu hình trực tiếp Elasticsearch/OpenSearch làm metrics backend theo tính năng Jaeger.

Đồ thị phụ thuộc và RED metrics là dữ liệu dẫn xuất. Nếu raw trace có nhưng aggregation job/connector chưa chạy hoặc metrics backend không được tham chiếu, Search vẫn có thể hoạt động trong khi Monitor/Dependencies trống.

## 11. Dependency graph không tự động theo raw trace

Jaeger Dependencies hiển thị quan hệ caller/callee giữa các service. Với memory storage, graph có thể được tính từ các trace đang lưu trong RAM. Với distributed storage như Cassandra, Elasticsearch hoặc OpenSearch, quét toàn bộ database mỗi lần Query được gọi là quá tốn kém.

Jaeger cung cấp hai hướng tổng hợp:

- Spark Dependencies job chạy định kỳ, thường xử lý trace theo ngày UTC.
- Flink streaming jobs trong dự án jaeger-analytics, hiện được tài liệu mô tả là experimental.

Quy trình batch ở mức khái quát:

```mermaid
flowchart TD
    A["Trace storage"] --> B["Spark Dependencies job"]
    B --> C["Group spans by Trace ID"]
    C --> D["Dựng parent-child relationship"]
    D --> E["Tạo caller/callee edges"]
    E --> F["Aggregate edge count"]
    F --> G["Dependency storage"]
    G --> H["Jaeger Query / Dependencies UI"]
```

Vì đây là dữ liệu dẫn xuất, cần quan sát riêng trạng thái job, ngày UTC đã xử lý và nơi ghi kết quả. Trace search có thể hoạt động bình thường dù dependency graph chưa có dữ liệu.

Không diễn giải edge count như tổng request thật nếu trace bị sampling hoặc mất span. Graph phản ánh các quan hệ có thể suy ra từ trace được lưu và tổng hợp.

## 12. SPM metrics cũng có backend riêng

Service Performance Monitoring tổng hợp request rate, error rate và duration từ span. Jaeger v2 có thể dùng hai mô hình:

1. SpanMetrics Connector chuyển span thành metrics, export sang Prometheus hoặc backend tương thích PromQL. Jaeger Query đọc metrics backend được khai báo riêng.
2. Elasticsearch/OpenSearch có thể được dùng trực tiếp làm metrics backend để Query tính RED metrics từ trace data, không cần connector và metrics pipeline riêng.

Vì vậy, đừng mặc định trace backend và metrics backend là một. Cấu hình `jaeger_query.storage.traces` chỉ định nơi đọc trace; `jaeger_query.storage.metrics` chỉ định nơi đọc metrics. Hai tên có thể cùng trỏ một backend hoặc hai backend khác nhau tùy kiến trúc.

Nếu Search có trace nhưng Monitor không có dữ liệu, kiểm tra metrics pipeline, backend metrics, Query reference và UI configuration trước khi kết luận trace storage bị lỗi.

## 13. Primary storage và archive storage

Jaeger phân biệt primary storage và archive storage:

- **Primary:** nơi lưu tất cả trace được ingest; thường cần khả năng mở rộng và retention tương đối ngắn để kiểm soát chi phí.
- **Archive:** nơi lưu trace được người dùng chủ động lưu lại từ UI; không tự động nhận mọi trace và có thể có retention dài hơn nhiều.

Hai backend không cần cùng loại. Ví dụ primary có thể là OpenSearch còn archive là một backend khác, miễn cấu hình tương thích với Query.

Ví dụ tham chiếu:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary_store
      traces_archive: archive_store
```

Việc lưu trace vào archive là thao tác có chủ đích, không phải cơ chế thay thế backup toàn bộ primary storage. Cần xác định quy trình chọn trace, quyền truy cập, retention và khả năng khôi phục.

## 14. Custom backend qua gRPC Remote Storage API v2

Nếu tổ chức có database riêng hoặc muốn tích hợp một storage không được Jaeger hỗ trợ trực tiếp, có thể triển khai gRPC Remote Storage API v2.

Backend remote phải cung cấp các service theo nhu cầu của Jaeger:

| Service | Vai trò |
|---|---|
| `TraceService` | Nhận trace data để ghi vào backend |
| `TraceReader` | Cho phép Jaeger đọc trace từ backend |
| `DependencyReader` | Cung cấp service dependency graph |

Các service này tạo ra hợp đồng rõ ràng giữa Jaeger và storage tùy chỉnh. Một backend chỉ triển khai ghi trace mà không có `TraceReader` sẽ không đủ để Query đọc trace. Nếu không có `DependencyReader`, chức năng dependency graph không thể lấy dữ liệu từ backend đó qua giao diện này.

Tương tự, việc implement TraceReader không tự động bảo đảm backend hỗ trợ mọi truy vấn nhanh. Nhà phát triển backend phải thiết kế schema, index và query implementation phù hợp với API. Một số điều kiện có thể cần index riêng hoặc truy vấn nhiều bước.

Cấu hình Jaeger dùng storage type `grpc` và địa chỉ remote server. Ví dụ minh họa:

```yaml
extensions:
  jaeger_storage:
    backends:
      custom_store:
        grpc:
          endpoint: storage-service:17271

  jaeger_query:
    storage:
      traces: custom_store
```

Tên trường TLS, authentication và các tùy chọn client phải theo schema của đúng phiên bản Jaeger. Remote storage server có thể chạy riêng và công bố TraceService trên port khác nếu kiến trúc yêu cầu.

## 15. Chọn backend theo workload

Không có một backend tốt nhất cho mọi trường hợp. Nên bắt đầu bằng yêu cầu đọc, ghi, tìm kiếm, retention và aggregation.

| Nhu cầu chính | Backend/kiến trúc đáng cân nhắc | Điều cần đánh giá |
|---|---|---|
| Demo hoặc local learning | Memory | Mất dữ liệu khi restart, giới hạn RAM |
| Single-node có persistence | Badger | Filesystem, backup, giới hạn scale ngang |
| Đã có Cassandra và ưu tiên trace ID lookup | Cassandra | Search nhiều điều kiện và write amplification |
| Search theo service/tag/time và analytics | Elasticsearch/OpenSearch | Index, shard, refresh, retention, bulk writes |
| Distributed search quy mô lớn theo khuyến nghị Jaeger | OpenSearch | Benchmark workload, cluster operations |
| Analytical workload dạng cột | ClickHouse | Experimental status, schema/upgrade |
| Buffer hóa ingest và tách collector/ingester | Kafka + một trace backend | Delivery guarantees, partitions, consumer lag |
| Database tùy chỉnh | gRPC Remote Storage API | TraceService, TraceReader, DependencyReader và query semantics |

### Câu hỏi trước khi chọn

1. Trace ID lookup hay search theo service/tag/time chiếm tỷ trọng lớn hơn?
2. Lưu lượng ghi trung bình và peak là bao nhiêu?
3. Mất một batch span có chấp nhận được không?
4. Cần xác nhận durable write trước khi collector báo thành công không?
5. Retention bao lâu và ai quản lý TTL/index cleanup?
6. Có cần dependency graph hoặc SPM không?
7. Có thể vận hành Spark/Flink hoặc Prometheus riêng không?
8. Có cần scale collector và query độc lập?
9. Backend có được đội vận hành hỗ trợ và nâng cấp định kỳ không?
10. Cần lưu archive cho trace quan trọng trong thời gian dài không?

Đừng chỉ chọn backend theo benchmark write. Trong hệ thống tracing, người dùng thường tìm kiếm theo service, operation, tag và thời gian khi sự cố đang diễn ra; search latency và tính nhất quán của kết quả có thể quan trọng ngang throughput ingest.

## 16. Kiểm tra capability theo từng lớp

Khi triển khai hoặc thay backend, chạy một bộ kiểm tra có thể lặp lại thay vì chỉ xác nhận Jaeger process đã khởi động.

### Kiểm tra write

- Gửi trace thử nghiệm có Trace ID biết trước.
- Kiểm tra receiver accepted/refused spans.
- Kiểm tra exporter errors, retry và queue utilization.
- Kiểm tra backend write metrics/logs.
- Với Elasticsearch, phân biệt async/sync và đọc Bulk item failures.
- Với Kafka, đối chiếu producer success, topic retention và consumer-group lag.

### Kiểm tra read

- Lấy một Trace ID vừa gửi.
- Gọi Query API v3 hoặc mở trace từ UI.
- Xác nhận đủ span và quan hệ parent-child.
- Thử trace lớn có nhiều span để quan sát latency và payload size.
- Kiểm tra quyền đọc và truy cập archive nếu có.

### Kiểm tra search

- Tìm theo service và operation.
- Tìm theo tag đã biết.
- Thu hẹp time range.
- Kết hợp hai hoặc nhiều điều kiện.
- Đối chiếu kết quả với Trace ID đã biết.
- Kiểm tra khoảng trễ giữa write acknowledgement và search visibility.

### Kiểm tra aggregation

- Mở Dependencies và xác nhận graph có dữ liệu.
- Nếu dùng distributed storage, kiểm tra Spark/Flink aggregation job.
- Nếu dùng SPM, xác nhận metrics backend có time series và Query tham chiếu đúng.
- Đối chiếu số liệu tổng hợp với raw trace và sampling policy.
- Kiểm tra dữ liệu cũ sau retention hoặc rollover.

### Bảng kết quả thử nghiệm

Có thể ghi kết quả cho từng backend trong một bảng vận hành:

| Kiểm tra | Kết quả cần ghi |
|---|---|
| Write latency | p50/p95 của thời gian export/write |
| Write failure | số span/batch lỗi, retry và dropped |
| Read-by-ID latency | p50/p95 khi truy vấn Trace ID |
| Search latency | p50/p95 theo service/tag/time |
| Search consistency | thời gian từ write acknowledgement đến khi tìm thấy |
| Dependency freshness | thời điểm job aggregation thành công gần nhất |
| Retention | thời gian trace thực sự còn truy vấn được |
| Recovery | kết quả sau restart, node failure hoặc backend outage |

Dùng cùng một bộ trace và query khi so sánh backend. Nếu thay payload, sampling rate hoặc thời gian retention giữa các lần thử, kết quả không còn tương đương.

## 17. Chẩn đoán theo triệu chứng

| Triệu chứng | Lớp có thể gặp vấn đề | Hướng kiểm tra |
|---|---|---|
| OTLP receiver trả thành công nhưng không tìm thấy trace | Exporter hoặc backend write | Kiểm tra queue, write mode, bulk errors và storage logs |
| Trace ID lookup hoạt động nhưng service search yếu/chậm | Search/index capability | Kiểm tra backend type, tag index, query plan và Cassandra client-side filtering |
| Elasticsearch đã acknowledge nhưng Search chưa thấy | Refresh/search visibility | Kiểm tra refresh interval và index state |
| Một số span bị mất khi ES write async | Async flush failure | Kiểm tra bulk buffer logs/metrics; cân nhắc sync nếu cần error propagation |
| Cassandra ghi nhiều hơn dự kiến | Index write amplification | Rà soát số tags, service/operation index và schema |
| Badger hoạt động ở collector nhưng Query độc lập không thấy trace | Local store không được chia sẻ | Dùng all-in-one hoặc Remote Storage component |
| Trace có nhưng Dependencies trống | Aggregation chưa được tạo | Kiểm tra Spark/Flink job và DependencyReader |
| Trace có nhưng Monitor trống | Metrics backend/pipeline | Kiểm tra SpanMetrics hoặc ES/OS metrics configuration |
| Kafka consumer lag tăng | Ingester hoặc storage bottleneck | Kiểm tra partitions, ingester capacity, storage latency |
| Kafka offset đã commit nhưng trace thiếu | Commit trước durability | Kiểm tra message marking, wait_for_result và storage error behavior |
| ClickHouse upgrade gây lỗi schema | Backend experimental | Đối chiếu schema/migration của đúng Jaeger release |
| Trace cũ biến mất | TTL, index cleaner hoặc retention policy | Kiểm tra TTL, rollover, ILM và cleanup job |

### Quy trình điều tra tổng quát

1. **Xác nhận dữ liệu đã vào collector.** Kiểm tra receiver và pipeline metrics.
2. **Xác định đường ghi.** Collector ghi trực tiếp, qua Kafka hay qua custom remote storage.
3. **Kiểm tra xác nhận write.** Phân biệt queue accepted, backend acknowledged và durable write.
4. **Đọc bằng Trace ID.** Nếu đọc được, backend có dữ liệu; chuyển sang điều tra Search.
5. **Thử search tối thiểu.** Bắt đầu bằng service và time range rộng, sau đó thêm từng tag.
6. **Kiểm tra index/refresh.** Đặc biệt với Elasticsearch/OpenSearch.
7. **Kiểm tra aggregation riêng.** Raw trace có thể tồn tại trong khi graph hoặc metrics chưa được tạo.
8. **Kiểm tra retention.** Xác nhận trace chưa bị TTL, rollover hoặc cleanup loại bỏ.
9. **Kiểm tra replica và topology.** Đảm bảo Query đọc đúng backend và đúng cluster mà collector ghi.
10. **Lưu bằng chứng.** Ghi Trace ID, timestamp UTC, query, backend response và log liên quan.

Không tăng collector replica ngay khi thấy span bị mất. Nếu storage là bottleneck, thêm collector có thể chỉ tăng queue và áp lực lên backend. Cần xác định điểm nghẽn ở write, index, search, ingestion queue hoặc aggregation job.

## 18. Bài thực hành: so sánh read/write/search giữa hai backend

Mục tiêu: hiểu vì sao cùng một tập trace có thể có hành vi khác nhau giữa Cassandra và OpenSearch.

**Bước 1 — Chuẩn bị bộ trace cố định.** Tạo các trace giả có cùng số span, service name, operation, tags và Trace ID đã ghi nhận. Dùng dữ liệu không chứa thông tin thật.

**Bước 2 — Ghi vào backend A.** Triển khai Jaeger v2 với Cassandra đã khởi tạo schema. Gửi cùng bộ trace qua OTLP.

**Bước 3 — Ghi vào backend B.** Dùng cấu hình Jaeger tương đương nhưng đổi sang Elasticsearch hoặc OpenSearch. Giữ nguyên payload và pipeline.

**Bước 4 — Kiểm tra write.** Đo thời gian export, write errors, retry và thời điểm backend xác nhận.

**Bước 5 — Kiểm tra read by ID.** Dùng cùng Trace ID để truy vấn từng trace, so sánh latency và số span trả về.

**Bước 6 — Kiểm tra search.** Chạy cùng điều kiện service, operation, tag và time range. So sánh thời gian truy vấn, kết quả và độ nhất quán.

**Bước 7 — Kiểm tra aggregation.** Triển khai dependency aggregation job cho distributed storage, sau đó xác nhận graph được tạo. Không so sánh graph trước khi hai backend đã được tổng hợp cùng cửa sổ thời gian.

**Bước 8 — Kiểm tra retention.** Đặt cửa sổ TTL/index cleanup trong môi trường thử nghiệm và xác nhận trace biến mất theo đúng chính sách.

**Bước 9 — Ghi nhận kết quả.** So sánh write, read, search và aggregation bằng cùng workload; ghi lại cấu hình shard, replication, TTL, index và batch.

Kết quả mong đợi: bạn hiểu trade-off của mỗi backend từ dữ liệu thực nghiệm thay vì chỉ dựa trên tuyên bố throughput hoặc một benchmark đơn lẻ.

## 19. Checklist vận hành

- [ ] Đã xác định backend nào là primary trace storage.
- [ ] Không nhầm Kafka buffer với backend mà Query đọc.
- [ ] Đã kiểm tra write acknowledgement và durability mode.
- [ ] Đã kiểm tra khả năng đọc trace theo Trace ID.
- [ ] Đã thử search theo service, operation, tag và time range.
- [ ] Đã phân biệt write success với search visibility.
- [ ] Cassandra được đánh giá theo search limitations và index write amplification.
- [ ] Elasticsearch/OpenSearch được cấu hình shard, bulk, refresh và retention phù hợp.
- [ ] Elasticsearch async/sync mode được chọn theo yêu cầu durability.
- [ ] Badger chỉ dùng trong topology phù hợp single-node hoặc remote storage.
- [ ] Memory storage không được dùng cho workload cần persistence.
- [ ] ClickHouse được xem là experimental theo Jaeger v2.23.
- [ ] Dependency graph có aggregation path rõ ràng.
- [ ] SPM có metrics backend riêng hoặc cấu hình direct query được xác minh.
- [ ] Custom backend triển khai TraceService, TraceReader và DependencyReader theo nhu cầu.
- [ ] Có kiểm tra backup/restore, TTL, rollover và recovery.
- [ ] Có dashboard theo dõi write errors, queue, read/search latency và aggregation freshness.
- [ ] Đã benchmark bằng workload đại diện của hệ thống.

## Kết luận

Khả năng đọc, ghi, tìm kiếm và tổng hợp trong Jaeger phụ thuộc vào mô hình của backend. Memory đơn giản nhưng không bền vững; Badger bền vững trên local disk nhưng chỉ phù hợp một node; Cassandra mạnh ở key lookup và phân tán nhưng search nhiều điều kiện có trade-off; Elasticsearch/OpenSearch cung cấp search và aggregation mạnh với yêu cầu quản lý index và write durability; ClickHouse có tiềm năng phân tích nhưng vẫn experimental trong Jaeger v2.23. Kafka chỉ làm buffer trước storage thật, còn dependency graph và SPM cần cơ chế tổng hợp riêng. Khi chọn hoặc chẩn đoán backend, hãy kiểm tra từng thao tác độc lập và phân biệt dữ liệu đã nhận, đã ghi bền vững, đã searchable và đã được tổng hợp.

## Tài liệu tham khảo

- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — APIs and Remote Storage API v2](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Memory Backend](https://www.jaegertracing.io/docs/2.23/storage/memory/)
- [Jaeger v2.23 — Badger Backend](https://www.jaegertracing.io/docs/2.23/storage/badger/)
- [Jaeger v2.23 — Cassandra Backend](https://www.jaegertracing.io/docs/2.23/storage/cassandra/)
- [Jaeger v2.23 — Elasticsearch Backend](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2.23 — OpenSearch Backend](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2.23 — ClickHouse Backend](https://www.jaegertracing.io/docs/2.23/storage/clickhouse/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
