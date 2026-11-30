# Search slow log, indexing slow log và nhật ký hệ thống

Khi Elasticsearch chậm, một chỉ số latency tổng thể thường chưa đủ để xác định nguyên nhân. Một request search có thể mất thời gian ở coordinator, chờ thread pool, thực thi query trên shard, fetch document, truyền dữ liệu qua mạng hoặc chờ ứng dụng xử lý response. Một bulk indexing có thể chậm do queue, mapping, ingest pipeline, disk I/O, refresh, merge hoặc replica. Nhật ký phù hợp giúp thu hẹp phạm vi điều tra và nối hoạt động trên node với request từ ứng dụng.

Elasticsearch có nhiều loại log phục vụ những câu hỏi khác nhau. Search slow log ghi thời gian xử lý search ở từng shard; indexing slow log ghi thao tác index document chậm; server log ghi sự kiện vận hành, cảnh báo và lỗi của node. Ở các phiên bản/deployment hỗ trợ query logging, query log cung cấp góc nhìn thời gian request search ở coordinator và bao phủ nhiều ngôn ngữ truy vấn. Các loại log này bổ sung cho nhau, không nên xem một loại là bằng chứng đầy đủ cho toàn bộ đường đi của request.

## 1. Phân biệt các loại nhật ký Elasticsearch

| Loại log | Phạm vi ghi nhận | Dùng để trả lời câu hỏi |
| --- | --- | --- |
| Search slow log | Thời gian query phase và fetch phase trên từng shard | Shard nào xử lý chậm? Pha query hay fetch tốn thời gian? |
| Indexing slow log | Thao tác index từng document vượt ngưỡng trên index | Document/index nào có thao tác ghi chậm? |
| Query log | Thời gian request query ở coordinator, nếu phiên bản/deployment hỗ trợ | Request search tổng thể mất bao lâu, do user nào và query nào? |
| Server log | Sự kiện runtime, cluster coordination, node, shard, transport và lỗi | Điều gì đang xảy ra trong node hoặc cluster? |
| Deprecation log | API, setting hoặc hành vi deprecated được sử dụng | Cần sửa gì trước khi nâng cấp major version? |
| Audit log | Sự kiện xác thực, phân quyền và hành động bảo mật | Ai được phép hoặc bị từ chối thực hiện hành động nào? |

Slow log chỉ ghi các thao tác vượt ngưỡng. Nó không đo toàn bộ thời gian client nhìn thấy. Ví dụ, request có thể chờ lâu trong queue trước khi được xử lý, hoặc mất thời gian trên mạng và phía ứng dụng, nhưng từng shard vẫn xử lý nhanh hơn ngưỡng slow log. Query log ở các phiên bản hỗ trợ ghi thời gian request do Elasticsearch đo ở coordinator, giúp lấp một phần khoảng trống này.

## 2. Search slow log

Search slow log giúp phát hiện shard xử lý query hoặc fetch chậm. Elasticsearch đánh giá thời gian ở cấp shard và ghi riêng hai pha:

- **Query phase:** shard thực hiện query, tính điểm, chọn top document và chuẩn bị thông tin kết quả.
- **Fetch phase:** shard lấy nội dung document cho các hit đã được chọn để trả về coordinator.

Một search request phân tán có thể tạo nhiều slow log entries trên nhiều shard. Tổng thời gian của các entry không nhất thiết bằng thời gian request ở client vì shard có thể chạy song song, coordinator còn thực hiện merge kết quả và request còn chịu queue/network overhead.

### 2.1. Cấu hình ngưỡng search slow log

Search slow log được cấu hình bằng index settings. Các ngưỡng có bốn cấp độ từ ít chi tiết đến nhiều chi tiết: `warn`, `info`, `debug`, `trace`. Mặc định tất cả ngưỡng là `-1`, nghĩa là tắt slow logging.

Ví dụ bật log cho query phase và fetch phase trên index `orders-2026.11`:

```http
PUT orders-2026.11/_settings
{
  "index.search.slowlog.threshold.query.warn": "10s",
  "index.search.slowlog.threshold.query.info": "5s",
  "index.search.slowlog.threshold.query.debug": "2s",
  "index.search.slowlog.threshold.query.trace": "500ms",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.search.slowlog.threshold.fetch.info": "800ms",
  "index.search.slowlog.threshold.fetch.debug": "500ms",
  "index.search.slowlog.threshold.fetch.trace": "200ms",
  "index.search.slowlog.include.user": true
}
```

Các giá trị chỉ là ví dụ để minh họa thứ tự ngưỡng. Chọn ngưỡng theo baseline và mục tiêu điều tra. Nếu đặt threshold quá thấp trên index có lưu lượng lớn, số lượng log có thể tăng nhanh và tạo thêm tải cho node cùng hệ thống thu thập log.

`index.search.slowlog.include.user: true` yêu cầu Elasticsearch đưa metadata `user.*` và `auth.type` vào entry nếu thông tin xác thực có sẵn. Điều này giúp truy vết service account hoặc user phát sinh query, nhưng cần bảo vệ các trường danh tính trong hệ thống log tập trung.

### 2.2. Đọc search slow log

Search slow log được ghi dưới logger tương ứng với query hoặc fetch phase, thường có tên như `index.search.slowlog.query` và `index.search.slowlog.fetch`. Một entry JSON có thể chứa các trường sau:

```json
{
  "@timestamp": "2026-11-29T10:15:20.123Z",
  "log.level": "WARN",
  "log.logger": "index.search.slowlog.query",
  "elasticsearch.cluster.name": "orders-prod",
  "elasticsearch.node.name": "es-data-02",
  "elasticsearch.slowlog.message": "[orders-2026.11][2]",
  "elasticsearch.slowlog.took": "2.4s",
  "elasticsearch.slowlog.took_millis": 2400,
  "elasticsearch.slowlog.search_type": "QUERY_THEN_FETCH",
  "elasticsearch.slowlog.total_shards": 1,
  "elasticsearch.slowlog.total_hits": "100 hits",
  "elasticsearch.slowlog.id": "orders-api:request-8f2a",
  "elasticsearch.slowlog.source": "{\"query\":{\"term\":{\"status\":\"paid\"}}}",
  "user.name": "svc-orders-api",
  "user.realm": "native"
}
```

Đây là ví dụ chuẩn hóa để minh họa, không phải cam kết mọi phiên bản đều phát ra đầy đủ các trường với đúng cấu trúc này. Hãy đọc raw JSON từ cluster thực tế và kiểm tra logger, `took`, index/shard, query source, opaque ID và user metadata nếu có.

Nếu query phase chậm, điều tra độ chọn lọc của query, mapping/analyzer, số shard, segment, cache, aggregation và CPU. Nếu fetch phase chậm, kiểm tra số lượng hit, kích thước `_source`, stored fields, doc values, network transfer, page cache và kích thước response. Cũng cần so sánh request `size`, `from`, sort và các field được trả về.

### 2.3. Bật search slow log cho index mới

Slow log thresholds là index settings. Với các index được tạo liên tục theo ngày hoặc theo rollover, hãy đặt chúng trong index template để index mới nhận cấu hình tự động.

```http
PUT _index_template/orders-slowlog-template
{
  "index_patterns": ["orders-*"],
  "priority": 200,
  "template": {
    "settings": {
      "index.search.slowlog.threshold.query.warn": "10s",
      "index.search.slowlog.threshold.query.info": "5s",
      "index.search.slowlog.threshold.fetch.warn": "1s",
      "index.search.slowlog.include.user": true
    }
  }
}
```

Kiểm tra các template đang tồn tại để tránh ghi đè cấu hình hoặc tạo template có priority không phù hợp. Template chỉ ảnh hưởng index được tạo sau khi template có hiệu lực; các index đã tồn tại cần cập nhật riêng bằng Update Index Settings API.

### 2.4. Xem và tắt ngưỡng search slow log

Đọc setting hiện tại:

```http
GET _all/_settings?expand_wildcards=all&filter_path=*.settings.index.*.slowlog
```

Tắt các ngưỡng đã bật bằng cách đặt lại `-1`:

```http
PUT orders-2026.11/_settings
{
  "index.search.slowlog.threshold.query.warn": "-1",
  "index.search.slowlog.threshold.query.info": "-1",
  "index.search.slowlog.threshold.query.debug": "-1",
  "index.search.slowlog.threshold.query.trace": "-1",
  "index.search.slowlog.threshold.fetch.warn": "-1",
  "index.search.slowlog.threshold.fetch.info": "-1",
  "index.search.slowlog.threshold.fetch.debug": "-1",
  "index.search.slowlog.threshold.fetch.trace": "-1"
}
```

Sau khi điều tra xong, tắt các ngưỡng tạm thời để tránh ghi log không cần thiết. Giữ lại cấu hình trong template nếu tổ chức chủ động muốn theo dõi liên tục một số index quan trọng.

## 3. Indexing slow log

Indexing slow log ghi thao tác index document vượt ngưỡng. Khác với search slow log vốn tách query và fetch phase, indexing slow log sử dụng ngưỡng `index` cho thao tác indexing.

Ví dụ bật log cho index `orders-2026.11`:

```http
PUT orders-2026.11/_settings
{
  "index.indexing.slowlog.threshold.index.warn": "10s",
  "index.indexing.slowlog.threshold.index.info": "5s",
  "index.indexing.slowlog.threshold.index.debug": "2s",
  "index.indexing.slowlog.threshold.index.trace": "500ms",
  "index.indexing.slowlog.include.user": true,
  "index.indexing.slowlog.source": "1000",
  "index.indexing.slowlog.reformat": true
}
```

`index.indexing.slowlog.include.user` bổ sung `user.*` và `auth.type` khi có thông tin xác thực. `index.indexing.slowlog.source` quy định số ký tự `_source` được ghi vào log. Mặc định Elasticsearch ghi 1000 ký tự đầu tiên. Đặt `false` hoặc `0` để không ghi source; đặt `true` để ghi toàn bộ source bất kể kích thước.

Không nên ghi toàn bộ source trong production nếu chưa đánh giá dữ liệu nhạy cảm và dung lượng. Document có thể chứa email, số điện thoại, địa chỉ, token nghiệp vụ hoặc thông tin cá nhân. Chỉ tăng số ký tự trong một khoảng điều tra có kiểm soát và bảo đảm quyền truy cập log tương ứng.

`index.indexing.slowlog.reformat` mặc định là `true`, giúp chuyển source thành một dòng log. Đặt `false` sẽ giữ định dạng ban đầu của document, có thể tạo entry nhiều dòng và làm phức tạp việc parse/ship log.

### 3.1. Indexing slow log không phải Bulk API latency log

Indexing slow log ghi thao tác document trên index. Một Bulk API request có thể chứa nhiều document, có thể thành công một phần và chịu thêm thời gian ở client, coordinator, queue hoặc network. Một bulk request chậm không nhất thiết tạo một indexing slow log entry tương ứng với toàn bộ thời gian bulk.

Khi bulk latency tăng, hãy đối chiếu:

- Thời gian từng item và lỗi trong response Bulk API.
- Indexing slow log để xác định thao tác document/shard chậm.
- Thread pool `write` và queue/rejections.
- Indexing pressure, ingest pipeline, mapping và dynamic field.
- Refresh, translog, merge, replica và disk I/O.
- `X-Opaque-Id` hoặc request ID trong log ứng dụng để nối request với hoạt động Elasticsearch.

### 3.2. Tắt indexing slow log

Đặt các threshold về `-1`; đồng thời có thể đặt `source` về `false` để chắc chắn không ghi document source:

```http
PUT orders-2026.11/_settings
{
  "index.indexing.slowlog.threshold.index.warn": "-1",
  "index.indexing.slowlog.threshold.index.info": "-1",
  "index.indexing.slowlog.threshold.index.debug": "-1",
  "index.indexing.slowlog.threshold.index.trace": "-1",
  "index.indexing.slowlog.source": false
}
```

## 4. Logger level và nơi lưu slow log

Index settings quyết định thao tác nào đủ chậm để tạo event ở một cấp độ. Cấu hình logger quyết định event ở cấp độ đó có được ghi ra file hay không. Hai lớp này phải tương thích.

Elasticsearch dùng Log4j 2. Trong cấu hình mặc định, các logger slow log được đặt ở mức `TRACE` để những event được tạo theo threshold có thể được ghi ra file. Nếu logger bị nâng lên `WARN`, các entry `INFO`, `DEBUG` và `TRACE` sẽ bị lọc dù index settings đã cấu hình threshold tương ứng.

Slow log được ghi vào các file JSON riêng trong thư mục log của node, thường có hậu tố:

- Search: `*_index_search_slowlog.json`.
- Indexing: `*_index_indexing_slowlog.json`.

Tên file và đường dẫn thực tế phụ thuộc cluster name, `path.logs`, bản phân phối và cấu hình logging. Trong cấu hình mặc định, file được rolling theo kích thước; Elastic Docs hiện mô tả mặc định slow log rolling file ở mức 1 GB và tối đa bốn bản backup. Hãy kiểm tra `log4j2.properties` của đúng bản cài đặt trước khi giả định chính sách rotation.

### 4.1. Tại sao không nên chỉnh Log4j2 tùy tiện?

Elastic khuyến nghị giữ cấu hình Log4j 2 mặc định được đóng gói cùng Elasticsearch. Việc tự sửa appender, layout hoặc rollover có thể làm mất log, thay đổi schema hoặc khiến bản nâng cấp khó áp dụng.

Chỉ chỉnh `log4j2.properties` khi có yêu cầu rõ ràng về nơi lưu, rotation hoặc layout và đã kiểm thử trên môi trường tương ứng. Nếu chỉ cần tăng/giảm độ chi tiết của một logger, ưu tiên cơ chế dynamic logger level khi phù hợp.

### 4.2. Thay đổi logger level động

Có thể thay đổi mức logger bằng Cluster Settings API với tiền tố `logger.`. Ví dụ bật DEBUG cho hoạt động shard recovery trong thời gian điều tra:

```http
PUT _cluster/settings
{
  "transient": {
    "logger.org.elasticsearch.indices.recovery": "DEBUG"
  }
}
```

Tên logger phải đúng package/class cần điều tra. Chỉ bật DEBUG hoặc TRACE theo hướng dẫn cụ thể, trong thời gian ngắn và theo dõi dung lượng log. Không lọc bỏ INFO hoặc các mức cao hơn trên toàn cluster vì có thể mất thông tin cần để hiểu hành vi và xử lý sự cố.

Khôi phục mức mặc định sau khi điều tra:

```http
PUT _cluster/settings
{
  "transient": {
    "logger.org.elasticsearch.indices.recovery": null
  }
}
```

Đặt `null` xóa override transient để logger quay lại cấu hình mặc định hoặc cấu hình cấp thấp hơn đang áp dụng. Nếu đã dùng `persistent`, cần xóa đúng scope tương ứng.

## 5. Query logging: góc nhìn request search tổng thể

Ở các phiên bản/deployment hỗ trợ query logging, Elasticsearch có cơ chế ghi một entry cho mỗi query request đủ điều kiện. Theo tài liệu Elastic hiện hành, tính năng này được đánh dấu Stack Preview từ Elasticsearch 9.4 trở lên và không khả dụng trên Serverless; phạm vi triển khai có thể thay đổi theo phiên bản. Hãy xác nhận availability trong tài liệu của phiên bản và loại deployment trước khi dùng.

Query logging có thể ghi Query DSL, ES|QL, EQL và SQL; tài liệu hiện hành cũng liệt kê PromQL theo trạng thái triển khai riêng. Khác với slow log, query log đo thời gian request ở coordinator, có thể chứa query text, index expressions, user, `X-Opaque-Id`, trace ID và thông tin lỗi. Query log không ghi thao tác indexing.

### 5.1. Bật query logging khi được hỗ trợ

Ví dụ cấu hình bằng Cluster Settings API:

```http
PUT _cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": true,
    "elasticsearch.querylog.threshold": "1s",
    "elasticsearch.querylog.include.user": true,
    "elasticsearch.querylog.include.system_indices": false
  }
}
```

`elasticsearch.querylog.enabled` bật tính năng. `elasticsearch.querylog.threshold` giới hạn các request được ghi theo thời gian; đặt giá trị lớn hơn 0 để chỉ ghi request đạt hoặc vượt ngưỡng. Nếu threshold bằng 0, mọi request đều đủ điều kiện theo ngưỡng và có thể tạo lượng log rất lớn. `include.user` điều khiển metadata người dùng; `include.system_indices` điều khiển việc ghi query chỉ nhắm đến system indices.

Query log được ghi ở coordinator node trong file `*_querylog.json`. Cơ chế ghi bất đồng bộ nhằm giảm ảnh hưởng lên việc thực thi query, nhưng nếu lượng request vượt khả năng ghi log thì một số entry có thể bị drop. Khi có dấu hiệu drop hoặc volume cao, tăng threshold để chỉ giữ các query có giá trị điều tra.

### 5.2. Query log và slow log khác nhau thế nào?

| Tiêu chí | Search slow log | Query log |
| --- | --- | --- |
| Đo thời gian | Shard-level query/fetch phase | Request-level do Elasticsearch đo ở coordinator |
| Phạm vi query | Search operations được hỗ trợ bởi slow log | Query DSL, ES|QL, EQL, SQL và loại khác theo phiên bản |
| Phạm vi indexing | Không | Không |
| Cấu hình | Index-level, tách query/fetch, nhiều threshold level | Cluster-level, một threshold chính |
| Số entry | Có thể nhiều entry cho một request vì từng shard | Một entry cho request tại coordinator |
| Giới hạn | Không thể hiện queue/network/client delay đầy đủ | Không đo toàn bộ thời gian từ client qua mạng và xử lý ở ứng dụng |
| Availability | Stack deployments hỗ trợ slow log | Phụ thuộc phiên bản/deployment; hiện được đánh dấu Preview 9.4+ trong tài liệu tham khảo |

Với search, query logging là hướng thống nhất hơn khi môi trường đã hỗ trợ. Search slow log vẫn hữu ích để soi riêng query/fetch phase trên shard và là lựa chọn cần biết khi vận hành các phiên bản chưa hỗ trợ query log. Indexing slow log vẫn cần cho các thao tác ghi chậm.

### 5.3. Tắt query logging sau điều tra

```http
PUT _cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": false
  }
}
```

Nếu dùng `transient` thay vì `persistent`, xóa đúng setting ở scope đã cấu hình. Kiểm tra lại cluster settings và xác nhận file query log không tiếp tục tăng ngoài khoảng thời gian dự kiến.

## 6. Nhật ký hệ thống (server logs)

Server log ghi hoạt động của tiến trình Elasticsearch. Đây là nguồn chính để điều tra node không khởi động, cluster formation, master election, shard allocation, recovery, transport, circuit breaker, lỗi plugin, cảnh báo JVM và các sự kiện vận hành khác.

### 6.1. JSON log và Elastic Common Schema

Các bản Elasticsearch hiện đại sử dụng JSON logging theo Elastic Common Schema (ECS) cho phần lớn log. Một dòng thường là một JSON object, có các trường như:

Từ Elasticsearch 8.0, server JSON logs tuân theo ECS; slow logs và deprecation logs không còn phát ra bản plaintext. Nếu pipeline cũ parse plaintext hoặc schema tùy chỉnh của phiên bản trước, cần cập nhật parser và mapping trước khi nâng cấp. Server logs vẫn có thể có định dạng plaintext tùy cấu hình, nhưng nên ưu tiên JSON ECS để chuẩn hóa.

| Trường | Ý nghĩa |
| --- | --- |
| `@timestamp` | Thời điểm phát log |
| `log.level` | Mức độ `INFO`, `WARN`, `ERROR`... |
| `log.logger` | Logger phát thông điệp |
| `message` | Nội dung log |
| `ecs.version` | Phiên bản schema ECS |
| `service.name` | Tên service theo schema |
| `elasticsearch.cluster.name` | Tên cluster |
| `elasticsearch.node.name` | Tên node |
| `process.thread.name` | Thread phát log |
| `error.type`, `error.message`, `error.stack_trace` | Thông tin lỗi nếu có |

Ví dụ log server đã rút gọn:

```json
{
  "@timestamp": "2026-11-29T10:15:20.123Z",
  "log.level": "WARN",
  "log.logger": "org.elasticsearch.cluster.routing.allocation",
  "message": "High disk watermark exceeded on node [es-data-02]",
  "service.name": "elasticsearch",
  "elasticsearch.cluster.name": "orders-prod",
  "elasticsearch.node.name": "es-master-01",
  "process.thread.name": "elasticsearch[es-master-01][clusterApplierService#updateTask][T#1]"
}
```

Ví dụ này minh họa cấu trúc ECS, không phải một thông điệp cố định mà mọi phiên bản sẽ phát ra. Khi log có exception, JSON object có thể được trải qua nhiều dòng vì stack trace được ghi thành một JSON array tiếp theo. Collector phải hỗ trợ cách ghi này, không nên luôn giả định mỗi dòng vật lý là một JSON document độc lập trong mọi tình huống.

### 6.2. Các nhóm sự kiện thường gặp

| Nhóm | Ví dụ tình huống | Dấu hiệu cần tìm |
| --- | --- | --- |
| Startup/configuration | Node không khởi động | Setting sai, JVM option không hợp lệ, plugin lỗi, quyền file |
| Cluster coordination | Node không join hoặc master thay đổi liên tục | Discovery, voting configuration, network partition, cluster UUID |
| Shard allocation | Shard unassigned hoặc relocation lặp lại | Disk watermark, allocation decider, tier, node role |
| Recovery | Peer recovery hoặc snapshot recovery thất bại | Repository, network, disk, shard corruption, recovery throttle |
| Indexing | Mapping exception, rejected execution | Mapping, ingest pipeline, write thread pool, indexing pressure |
| Search | Search rejection, timeout, breaker | Search queue, CPU, heap, query, shard fan-out |
| Transport/network | Node disconnect hoặc request timeout | TLS, firewall, DNS, network latency, connection reset |
| JVM/resource | GC pause, OOM, native thread failure | Heap, native memory, thread count, container limit |
| Security | Authentication/authorization error | Realm, certificate, role, API key, audit event |

Đọc server log theo một khoảng thời gian và một node cụ thể. Một lỗi xuất hiện trên coordinator có thể là hậu quả của shard node khác; hãy tìm cùng request ID, task ID, shard ID hoặc timestamp trên các node liên quan.

### 6.3. Tìm vị trí log theo cách triển khai

Đường dẫn log phụ thuộc deployment:

- **Self-managed:** thường nằm dưới `path.logs` trong cấu hình node; tên file dựa trên cluster name và cấu hình Log4j2.
- **Docker:** log có thể được đưa ra stdout/stderr để container runtime hoặc logging driver thu thập.
- **Kubernetes/ECK:** có thể xem container logs bằng công cụ Kubernetes và thu thập bằng Elastic Agent/Fluent Bit hoặc pipeline tổ chức.
- **Elastic Cloud:** dùng phần Logs and metrics/monitoring của deployment và các công cụ quan sát được cung cấp bởi dịch vụ.

Không giả định mọi deployment có cùng file path hoặc quyền truy cập filesystem. Trước khi viết collector, xác định nguồn log, định dạng, rotation, thời gian lưu và phương thức truy cập thực tế.

## 7. Deprecation log và chuẩn bị nâng cấp

Deprecation log ghi thông điệp khi ứng dụng sử dụng API hoặc tính năng đã bị deprecated. Đây là nguồn quan trọng để chuẩn bị nâng cấp major version, vì API hiện vẫn hoạt động có thể bị loại bỏ trong phiên bản kế tiếp.

Elasticsearch ghi deprecation messages vào log directory. Mức `CRITICAL` thường biểu thị tính năng dự kiến bị loại bỏ trong major version tiếp theo; mức `WARN` biểu thị cảnh báo ít khẩn cấp hơn và có thể bị loại bỏ trong tương lai. Cấu trúc và mức độ cụ thể cần đọc theo phiên bản.

Quy trình xử lý deprecation:

1. Thu thập deprecation log từ tất cả node và môi trường.
2. Nhóm theo API, logger, index, ứng dụng và caller.
3. Xác định phiên bản đích và tính năng thay thế.
4. Sửa client/application hoặc cấu hình, triển khai lên staging.
5. Chạy integration test và xác nhận thông điệp đã biến mất.
6. Theo dõi lại trong production trước khi nâng cấp.

Không tắt deprecation logging chỉ để làm sạch log; cần xử lý nguyên nhân sử dụng tính năng cũ. Có thể dùng Upgrade Assistant nếu môi trường cung cấp để bổ sung kiểm tra trước nâng cấp.

## 8. Thu thập và phân tích log tập trung

Trong cluster nhiều node, việc SSH từng node để tìm log không hiệu quả. Hãy chuyển server log, slow log, query log và deprecation log đến hệ thống tập trung bằng Elastic Agent, Filebeat, Logstash hoặc công cụ quan sát của tổ chức.

Luồng thu thập tham khảo:

```mermaid
flowchart LR
    A[Elasticsearch nodes] --> B[Log shipper]
    C[Applications / API Gateway] --> B
    B --> D[Central logging]
    D --> E[Parse ECS and enrich]
    E --> F[Search and dashboards]
    E --> G[Alerts and incident response]
```

### 8.1. Ví dụ Filebeat filestream

Ví dụ sau thu thập server JSON log và slow log JSON từ một self-managed node. Thay đường dẫn theo `path.logs` thực tế và điều chỉnh pattern theo tên file đang dùng:

```yaml
filebeat.inputs:
  - type: filestream
    id: elasticsearch-server
    paths:
      - /var/log/elasticsearch/*_server.json
    parsers:
      - ndjson:
          target: ""
          add_error_key: true

  - type: filestream
    id: elasticsearch-slowlog
    paths:
      - /var/log/elasticsearch/*_index_*_slowlog.json
    parsers:
      - ndjson:
          target: ""
          add_error_key: true
```

Slow log và server log có thể có file rotation/compression khác nhau. Kiểm tra collector xử lý file đang ghi, file đã rotate, file gzip và multiline exception phù hợp. Với Docker/Kubernetes, có thể thu thập stdout/stderr thay vì đọc file node.

### 8.2. Chuẩn hóa và giữ ngữ cảnh

Các trường nên được giữ hoặc bổ sung khi ingest:

- Cluster name/UUID, node name/ID, host và deployment.
- Timestamp UTC, log level, logger, message và stack trace.
- Index, shard, phase, duration và query source nếu có.
- User, realm, auth type nếu được bật và phù hợp với chính sách.
- `X-Opaque-Id`, trace ID, task ID và parent task ID.
- Dataset hoặc log category để phân biệt server, search slow, indexing slow, query và deprecation.

Giữ raw event để có thể parse lại khi schema thay đổi. Tránh chuyển tất cả trường thành text; các trường thời gian, duration, log level, index, user và node cần mapping phù hợp cho filter, sort và aggregation.

### 8.3. Theo dõi collector và mất log

Một dashboard chỉ hiển thị log mới không chứng minh mọi node đều đang gửi log. Cần giám sát:

- Số node dự kiến và số node thực sự gửi event.
- Thời điểm event mới nhất theo từng node và dataset.
- Collector errors, backpressure, retry, registry/state và lỗi parse.
- Dung lượng disk của node nguồn và đích lưu trữ.
- Rotation/retention, quyền đọc file, TLS và authentication.
- Chênh lệch event count giữa nguồn và đích nếu có thể đo.

Tạo alert khi một node ngừng gửi log lâu hơn ngưỡng cho phép. Đặc biệt, khi cluster đang gặp sự cố, log shipper không được âm thầm dừng vì hết dung lượng hoặc không đọc được file.

## 9. Tương quan log với request và task

Để nối slow log với application log, client nên truyền `X-Opaque-Id` duy nhất cho mỗi request hoặc nghiệp vụ. Elasticsearch tự đưa opaque ID vào một số log liên quan, bao gồm search slow log và query log trong các phiên bản hỗ trợ. Với query log, trace ID cũng có thể xuất hiện nếu client cung cấp và môi trường hỗ trợ.

Ví dụ request:

```http
POST orders-*/_search
X-Opaque-Id: orders-api:request-8f2a
Content-Type: application/json

{
  "size": 20,
  "query": {
    "term": {
      "status": "paid"
    }
  }
}
```

Giá trị opaque ID không nên chứa token, password, email hoặc thông tin cá nhân. Nên có request ID ở gateway và application log để điều tra được cả lỗi trước khi request đến Elasticsearch.

Task ID giúp nối request với task con hoặc thao tác nền. Khi điều tra, kết hợp log với Task Management API, thread pool, node hot threads và cluster health thay vì chỉ dựa vào một thông điệp.

## 10. API hỗ trợ chẩn đoán khi đọc log

### 10.1. Kiểm tra slow log settings

```http
GET _all/_settings?expand_wildcards=all&filter_path=*.settings.index.*.slowlog
```

### 10.2. Kiểm tra thread pool

```http
GET _cat/thread_pool?v&s=t,n&h=type,name,node_name,pool_size,active,queue,rejected,completed
```

Queue tăng và rejected tăng có thể chỉ ra node đang quá tải hoặc workload vượt khả năng xử lý. Đối chiếu với slow log để xem thao tác nặng là nguyên nhân hay chỉ là triệu chứng.

### 10.3. Xem hot threads

```http
GET _nodes/hot_threads
```

Hot threads giúp quan sát thread đang tiêu thụ CPU hoặc mắc ở một đường thực thi nào đó tại thời điểm lấy mẫu. Nó không tự chỉ ra một request cụ thể; hãy đối chiếu timestamp, node, thread name và Task Management API.

### 10.4. Xem task đang chạy

```http
GET _tasks?human=true&detailed=true
GET _tasks?human=true&detailed=true&actions=indices:*search*
GET _tasks?human=true&detailed=true&actions=indices:*write*
```

Tìm task có `running_time_in_nanos` cao, node thực thi, action và trạng thái. Một số loại query như ES|QL, EQL hoặc SQL có cách biểu diễn task khác; dùng API và tài liệu tương ứng với loại query đang điều tra.

### 10.5. Xem cluster health và node stats

```http
GET _cluster/health?pretty
GET _cat/nodes?v&s=cpu:desc
GET _nodes/stats/jvm,process,os,thread_pool,indices
```

Đối chiếu heap/GC, CPU, filesystem, thread pool, indexing/search metrics và trạng thái shard. Nếu log báo lỗi allocation, dùng allocation explain để tìm quyết định khiến shard không thể phân bổ.

### 10.6. Dùng Profile API đúng mục đích

Sau khi xác định một query cụ thể có vấn đề, Profile API giúp phân tích thời gian các thành phần query trên shard. Profile tạo thêm overhead và thay đổi cách thực thi, vì vậy thường phù hợp để điều tra query đại diện ở staging hoặc trong một lần kiểm tra có kiểm soát. Không dùng kết quả Profile làm phép đo latency production thông thường.

## 11. Search task watchdog và hot threads tự động

Một số phiên bản Elasticsearch cung cấp Search Task Watchdog để ghi hot threads khi search task chạy quá lâu. Watchdog có thể theo dõi coordinator task và shard-level search operation; mặc định tính năng này có thể bị tắt.

Các setting thường được mô tả trong Search Settings:

| Setting | Vai trò |
| --- | --- |
| `search.task_watchdog.enabled` | Bật/tắt watchdog |
| `search.task_watchdog.coordinator_threshold` | Ngưỡng task trên coordinator |
| `search.task_watchdog.data_node_threshold` | Ngưỡng search task trên data node |
| `search.task_watchdog.interval` | Chu kỳ kiểm tra |
| `search.task_watchdog.cooldown_period` | Khoảng thời gian tối thiểu giữa các lần log trên node |

Ví dụ bật watchdog và chọn ngưỡng điều tra:

```http
PUT _cluster/settings
{
  "persistent": {
    "search.task_watchdog.enabled": true,
    "search.task_watchdog.coordinator_threshold": "5s",
    "search.task_watchdog.data_node_threshold": "5s",
    "search.task_watchdog.interval": "1s",
    "search.task_watchdog.cooldown_period": "30s"
  }
}
```

Các giá trị cần được kiểm tra theo phiên bản. Chu kỳ quá ngắn hoặc ngưỡng quá thấp có thể tăng chi phí quan sát và tạo log nhiều khi cluster đang quá tải. Watchdog là tín hiệu hỗ trợ; hãy kết hợp với query log/slow log, task, thread pool và metrics.

## 12. Quy trình điều tra search chậm

Khi người dùng báo search latency tăng, có thể đi theo trình tự:

1. Xác định request ID, endpoint, thời gian bắt đầu và index/data stream được truy vấn.
2. So sánh client latency với thời gian request ở gateway và Elasticsearch.
3. Nếu query logging có sẵn, tìm entry theo opaque ID, user, index, duration và outcome.
4. Nếu chưa có query logging, dùng search slow log để xác định shard và query/fetch phase vượt ngưỡng.
5. Kiểm tra số shard được gọi, shard có thời gian bất thường và node đang xử lý.
6. Đối chiếu thread pool queue/rejections, hot threads, task duration, CPU, heap/GC, disk và network.
7. Nếu query phase chậm, xem query DSL, filter selectivity, aggregation, sort, mapping, analyzer và shard distribution.
8. Nếu fetch phase chậm, xem `_source`, stored fields, số lượng hit, doc values, response size và page cache.
9. Chạy Profile API với query đại diện trong môi trường phù hợp để phân tích thành phần query.
10. Ghi lại thay đổi, kiểm tra bằng benchmark cùng dữ liệu/tải và tắt logging/watchdog tạm thời sau điều tra.

Không kết luận một query là nguyên nhân chỉ vì nó xuất hiện trong slow log. Slow log cho biết thao tác vượt ngưỡng; node có thể đang chậm vì CPU, disk hoặc queue dùng chung. So sánh với baseline và các chỉ số cùng thời điểm.

## 13. Quy trình điều tra indexing chậm

Khi bulk/indexing throughput giảm:

1. Lấy request ID/opaque ID và kiểm tra thời gian từng Bulk API request ở client.
2. Đọc response Bulk để xác định item nào thất bại, retry hoặc bị reject.
3. Kiểm tra indexing slow log trên index liên quan để xác định thao tác document chậm.
4. Xem write thread pool queue/rejections và indexing pressure.
5. Kiểm tra ingest pipeline, mapping update, dynamic fields, analyzer và document size.
6. Kiểm tra refresh interval, translog, segment merge, replica count, disk I/O và recovery.
7. Xem node hot threads và server log để tìm lỗi mapping, circuit breaker, disk watermark hoặc transport.
8. Thử thay đổi batch size/concurrency hoặc pipeline trong staging và đo throughput, latency, rejection.
9. Tắt source logging hoặc giảm ngưỡng sau khi thu đủ bằng chứng.

Indexing slow log không thay thế metrics về throughput và backpressure. Cần theo dõi số document/second, bytes/second, rejected operations, bulk latency, queue và disk/merge activity.

## 14. Quản lý dung lượng và dữ liệu nhạy cảm trong log

Slow log và query log có thể chứa query text, user metadata, index name, opaque ID và đôi khi cả document source. Các thông tin này có thể tiết lộ cấu trúc dữ liệu, thông tin cá nhân hoặc logic nghiệp vụ.

Áp dụng các nguyên tắc sau:

- Chỉ bật threshold và event cần thiết cho mục tiêu điều tra.
- Tránh `index.indexing.slowlog.source: true` trong production trừ khi có kế hoạch bảo vệ rõ ràng.
- Không bật request body logging hoặc query logging ở threshold 0 trong thời gian dài nếu chưa đánh giá volume.
- Phân quyền đọc log riêng; không cấp quyền rộng như quyền đọc index nghiệp vụ.
- Dùng TLS khi ship log và mã hóa storage theo chính sách.
- Đặt retention, rollover và archive; theo dõi dung lượng disk.
- Che hoặc loại bỏ trường nhạy cảm trong pipeline khi chính sách yêu cầu, nhưng giữ raw evidence ở vùng lưu trữ được kiểm soát nếu cần.
- Đồng bộ thời gian giữa Elasticsearch, gateway, ứng dụng và hệ thống log tập trung.

Logging có thể tiêu thụ CPU, disk I/O và dung lượng lưu trữ. Khi node đã quá tải, bật DEBUG/TRACE hoặc threshold thấp trên mọi index có thể làm sự cố nghiêm trọng hơn. Tăng độ chi tiết từng bước và theo dõi tác động.

## 15. Lỗi thường gặp

### Đã đặt threshold nhưng không có slow log

Kiểm tra threshold có khác `-1` không, logger level có cho phép mức log đó không, thao tác có thực sự vượt ngưỡng không và request có đi qua index/node được cấu hình không. Xác nhận đường dẫn log, file rotation và collector.

### Có slow log nhưng client latency vẫn cao hơn nhiều

Slow log đo shard-level time. Kiểm tra coordinator, queue, network, response transfer, proxy và client. Nếu phiên bản hỗ trợ, dùng query logging để quan sát thời gian request ở coordinator; vẫn phải so sánh với thời gian client.

### Indexing slow log ghi quá nhiều document source

Kiểm tra `index.indexing.slowlog.source`. Đặt về `false` hoặc `0` để tắt source logging, giảm số ký tự hoặc bật lại chỉ trong một đợt điều tra ngắn. Kiểm tra quyền truy cập và retention của log đã phát sinh.

### Không thấy INFO/DEBUG dù threshold đã cấu hình

Kiểm tra logger `index.search.slowlog` hoặc `index.indexing.slowlog.index` có bị đặt level cao hơn không. Index threshold và Log4j logger level là hai bộ lọc độc lập.

### Server log chỉ có lỗi chung, không thấy nguyên nhân

Tìm cùng timestamp trên các node khác, kiểm tra node ID, task, shard, thread pool và hot threads. Chỉ bật DEBUG cho logger cụ thể khi đã xác định thành phần cần quan sát.

### JSON parse lỗi sau khi ship log

Kiểm tra exception stack trace nhiều dòng, file rotation, gzip và parser NDJSON. Giữ raw event và kiểm thử pipeline với cả entry thường lẫn entry có exception.

### Deprecation log tăng trước nâng cấp

Nhóm thông điệp theo API/logger và caller; sửa client hoặc cấu hình; xác nhận không còn event tương ứng trong staging. Không bỏ qua chỉ vì request vẫn trả về thành công.

## 16. Checklist vận hành

- [ ] Phân biệt search slow log, indexing slow log, query log, server log, deprecation log và audit log.
- [ ] Bật search slow log riêng cho query phase và fetch phase khi cần điều tra shard.
- [ ] Bật indexing slow log cho index có vấn đề; chọn threshold phù hợp với baseline.
- [ ] Hiểu rằng indexing slow log ghi thao tác document, không đo toàn bộ Bulk API request.
- [ ] Kiểm tra Log4j logger level và đường dẫn output khi threshold đã bật nhưng không thấy log.
- [ ] Đặt slow log thresholds trong index template nếu cần áp dụng cho index mới.
- [ ] Dùng query logging khi phiên bản/deployment hỗ trợ và cần thời gian request tổng thể.
- [ ] Giữ server log ở mức INFO trở lên; chỉ bật DEBUG/TRACE có chọn lọc và tạm thời.
- [ ] Thu thập ECS JSON, giữ raw event và giám sát log shipper/rotation.
- [ ] Dùng opaque ID, trace ID, task ID để nối log với request và node.
- [ ] Theo dõi thread pool, tasks, hot threads, node stats và cluster health cùng log.
- [ ] Hạn chế source/query body, phân quyền log và thiết lập retention.
- [ ] Xử lý deprecation log trước khi nâng cấp major version.
- [ ] Tắt các cấu hình chẩn đoán tạm thời sau khi đã thu thập đủ bằng chứng.

## Tài liệu tham khảo

- [Elastic Docs: Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
- [Elastic Docs: Slow log settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log)
- [Elastic Docs: Query logging in Elasticsearch](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs)
- [Elastic Docs: Operational logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration)
- [Elastic Docs: Elasticsearch Log4j configuration](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/elasticsearch-log4j-configuration-self-managed)
- [Elastic Docs: Update Elasticsearch logging levels](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/update-elasticsearch-logging-levels)
- [Elastic Docs: Elasticsearch deprecation logs](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/elasticsearch-deprecation-logs)
- [Elastic Docs: Search settings and task watchdog](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Elastic Docs: Task queue backlog](https://www.elastic.co/docs/troubleshoot/elasticsearch/task-queue-backlog)

Slow log cho biết phần xử lý nào vượt ngưỡng ở shard hoặc index; query log, khi được hỗ trợ, cho biết thời gian request search ở coordinator; server log giải thích trạng thái và lỗi của node. Kết hợp các nguồn này với request ID, task, thread pool và metrics sẽ giúp xác định đúng nút thắt, đo tác động của thay đổi và tránh bật logging quá mức trong lúc cluster đang chịu tải.
