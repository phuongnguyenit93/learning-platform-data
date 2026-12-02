# Kiểm thử lỗi node, timeout, retry và phục hồi snapshot

Một cụm Elasticsearch có thể tiếp tục phục vụ khi một node dừng, nhưng khả năng chịu lỗi phụ thuộc vào số node, vai trò của từng node, replica, quorum bầu cluster manager và trạng thái shard tại thời điểm sự cố. Ở phía ứng dụng, timeout cũng không luôn có nghĩa thao tác ghi chưa xảy ra: server có thể đã nhận và xử lý request trong khi response bị mất trên đường về. Nếu kiểm thử chỉ với cluster một node và các request thành công, những lỗi quan trọng này sẽ không được phát hiện.

Kiểm thử độ bền cần chủ động tạo lỗi trong môi trường cô lập, quan sát hành vi của cluster và ứng dụng, sau đó xác minh dữ liệu vẫn đúng sau phục hồi. Với Elasticsearch, các nhóm cần kiểm tra gồm lỗi node, mất quorum, shard không được cấp phát, timeout ở nhiều lớp, retry có tính idempotent, snapshot thất bại và restore sang một môi trường khác.

## 1. Mục tiêu và phạm vi kiểm thử

Một bộ kiểm thử tốt cần trả lời được bốn câu hỏi:

1. **Availability:** khi một node hoặc một thành phần bị lỗi, thao tác đọc và ghi nào vẫn hoạt động? Cluster chuyển sang trạng thái nào?
2. **Correctness:** sau khi retry hoặc node quay lại, document có bị mất, nhân đôi, lùi version hoặc cập nhật hai lần không?
3. **Recoverability:** shard có được phục hồi và snapshot có thể restore thành công trong thời gian mục tiêu không?
4. **Operability:** hệ thống có log, metric, alert và checkpoint đủ để xác định phạm vi ảnh hưởng và tiếp tục đồng bộ không?

Hãy định nghĩa tiêu chí trước khi chạy thử. Ví dụ: mất một data node không làm mất primary có bản replica; một request timeout được retry không tạo document trùng; sau khi node quay lại, shard trở về trạng thái mong muốn; snapshot đã báo `SUCCESS` có thể restore và vượt qua kiểm tra dữ liệu.

Không dùng cụm production để thử dừng node, ngắt mạng, làm đầy đĩa hoặc xóa index. Hãy dùng cluster dùng riêng cho kiểm thử, dữ liệu tổng hợp và snapshot repository riêng. Các thao tác fault injection có thể làm mất khả năng ghi hoặc khiến shard không được cấp phát trong thời gian dài.

## 2. Chuẩn bị topology kiểm thử có khả năng chịu lỗi

Cluster một node chỉ phù hợp để kiểm thử chức năng cơ bản. Nó không thể chứng minh failover hoặc khả năng phục hồi shard từ replica. Để kiểm tra quorum và node failure, cần nhiều node có vai trò phù hợp.

Một topology lab phổ biến là ba node master-eligible và ít nhất hai hoặc ba node có vai trò data. Trong môi trường nhỏ, các node có thể kiêm nhiều vai trò. Điều quan trọng là có ít nhất ba master-eligible node để kiểm tra việc duy trì quorum khi mất một node, cùng với replica được phân bổ trên node khác primary.

Ví dụ cấu hình khái niệm:

| Node | Vai trò minh họa | Mục đích kiểm thử |
|---|---|---|
| `es-node-1` | master, data, ingest | Giữ dữ liệu và tham gia bầu cluster manager |
| `es-node-2` | master, data, ingest | Kiểm tra mất một node và replica promotion |
| `es-node-3` | master, data, ingest | Duy trì quorum khi một node dừng |

Với index cần kiểm thử:

```http
PUT /products-fault-test
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  },
  "mappings": {
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "source_version": { "type": "long" },
      "name": { "type": "text" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "updated_at": { "type": "date" }
    }
  }
}
```

Đặt số replica và số shard theo topology thật của bài test. Một replica phải nằm trên node khác primary; Elasticsearch không đặt primary và replica của cùng shard trên cùng một node. Với index có một replica, cluster cần ít nhất hai node data phù hợp để có thể đạt trạng thái green.

Trước khi tạo lỗi, ghi lại trạng thái ban đầu:

```http
GET /_cluster/health?pretty
GET /_cat/nodes?v
GET /_cat/shards/products-fault-test?v
GET /_cluster/pending_tasks
```

Chỉ bắt đầu khi cluster đã ổn định, shard được cấp phát đầy đủ và dữ liệu baseline đã được ghi nhận. Lưu lại số document, tập khóa kiểm thử, source version và một số document mẫu để so sánh sau phục hồi.

## 3. Hiểu trạng thái cluster và shard khi có lỗi

Ba trạng thái health có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Cách diễn giải khi kiểm thử |
|---|---|---|
| `green` | Tất cả primary và replica được cấp phát | Cluster có đủ shard copy theo cấu hình hiện tại |
| `yellow` | Tất cả primary được cấp phát nhưng còn replica chưa được cấp phát | Dữ liệu primary có thể truy cập, khả năng dự phòng đã giảm |
| `red` | Có ít nhất một primary chưa được cấp phát | Một phần dữ liệu có thể không đọc hoặc ghi được |

Mất một data node có thể khiến cluster chuyển từ green sang yellow nếu primary hoặc replica trên node đó không còn bản sao dự phòng. Nếu primary mất nhưng replica còn hoạt động, Elasticsearch có thể promote replica thành primary mới. Trong quá trình chuyển đổi, một số request có thể thất bại hoặc timeout.

Mất quorum master-eligible node ảnh hưởng đến khả năng bầu và duy trì cluster manager. Với ba node master-eligible, đa số là hai. Mất một node vẫn có thể duy trì quorum; mất hai node khiến node còn lại không thể tự duy trì cluster manager. Data node có thể vẫn còn tiến trình và dữ liệu cục bộ, nhưng điều đó không có nghĩa cluster tiếp tục nhận thay đổi cluster state bình thường.

Không kết luận dữ liệu đã mất chỉ từ trạng thái yellow hoặc red. Hãy kiểm tra shard cụ thể, node rời cluster, allocation explanation và snapshot. Đồng thời, không coi yellow là trạng thái bình thường lâu dài nếu SLA yêu cầu replica đầy đủ.

## 4. Kiểm thử lỗi data node và replica promotion

Mục tiêu của bài test này là xác minh một node data dừng đột ngột không làm mất dữ liệu đã được xác nhận khi còn một bản sao shard khả dụng.

### Các bước thực hiện

1. Ghi một tập document có ID xác định vào index có ít nhất một replica.
2. Chờ refresh và ghi lại số lượng, ID cùng source version.
3. Dừng một node data trong cluster lab. Có thể dùng thao tác stop service/container để mô phỏng dừng có kiểm soát; dùng kill hoặc ngắt máy ảo để mô phỏng crash đột ngột trong một bài test riêng.
4. Theo dõi cluster health, node list và shard allocation.
5. Thử đọc các document đã ghi, thực hiện một số truy vấn tìm kiếm và thử ghi mới theo chính sách availability mong muốn.
6. Khởi động lại node và chờ shard recovery hoàn tất.
7. Đối chiếu document count, tập ID, version và checksum với baseline.

Ví dụ khi chạy cluster bằng Docker Compose, thay tên service bằng tên trong file compose của lab:

```bash
docker compose stop es-node-2
docker compose ps

# Sau khi hoàn tất quan sát lỗi:
docker compose start es-node-2
```

Chỉ chạy các lệnh này trong project lab dùng riêng. Nếu cần mô phỏng crash, có thể dùng cơ chế kill container hoặc fault injection của nền tảng kiểm thử; ghi rõ đó là một kịch bản khác với graceful shutdown.

### Điều cần xác minh

- Node bị dừng biến mất khỏi danh sách node đang tham gia.
- Cluster health chuyển trạng thái phù hợp với vị trí primary/replica.
- Nếu primary mất và replica đủ điều kiện, một replica được promote.
- Các document đã được xác nhận trước sự cố vẫn có thể đọc theo tiêu chí durability của bài test.
- Khi node quay lại, shard được khôi phục hoặc đồng bộ lại và không tạo hai bản primary.
- Sau khi recovery hoàn tất, cluster trở về trạng thái mong đợi và số liệu đối soát không bị lệch.

Một request ghi có thể thành công trong lúc một node đã rời cluster nếu primary và các shard copy cần thiết vẫn sẵn sàng. Nhưng không nên giả định mọi request đều thành công trong giai đoạn failover. Hãy lưu tỷ lệ lỗi, latency và số lần retry để đo khoảng gián đoạn thực tế.

## 5. Kiểm thử mất primary, mất replica và mất quorum

Ba kịch bản này có kết quả khác nhau và nên được kiểm tra riêng.

### Mất node đang giữ primary

Chọn shard có primary trên node sẽ dừng, xác định node đang giữ replica của shard đó rồi dừng node primary. Xác minh replica được promote và document vẫn đọc được. Sau khi node cũ quay lại, Elasticsearch có thể khôi phục nó thành replica hoặc phân bổ shard theo allocation policy.

Nếu không có replica khả dụng, primary có thể chuyển sang unassigned và cluster health thành red. Không được tự động cấp phát một shard rỗng để làm cluster green vì hành động đó có thể làm mất dữ liệu. Hãy phục hồi node chứa dữ liệu, khôi phục từ bản sao phù hợp hoặc restore snapshot theo runbook.

### Mất node giữ replica

Khi replica mất nhưng primary còn, cluster thường chuyển yellow. Kiểm tra đọc/ghi tiếp tục theo chính sách, sau đó xác minh replica được tạo lại khi node quay lại hoặc shard được chuyển sang node khác. Đây là bài test cho khả năng duy trì dịch vụ khi redundancy giảm.

### Mất quorum cluster manager

Với ba master-eligible node, dừng hai node để kiểm tra node còn lại không thể duy trì quorum. Không cố ép node đơn lẻ thành cluster mới hoặc chạy lệnh bootstrap cluster lần nữa trên dữ liệu hiện hữu. Khởi động lại các node đã dừng và chờ cluster hình thành lại từ metadata đã lưu.

Các assertion cần có:

- Cluster manager được bầu lại khi còn đủ quorum.
- Khi mất quorum, cluster không tạo hai cluster manager độc lập cho cùng cluster.
- Sau khi quorum trở lại, metadata index, mapping, alias và allocation policy vẫn nhất quán.
- Các thao tác ghi trong giai đoạn mất quorum có kết quả được xác định rõ: thành công, thất bại hoặc không rõ do timeout và cần kiểm tra lại.

Đừng chỉ kiểm tra một HTTP endpoint. Hãy quan sát log cluster manager, node membership, pending tasks và trạng thái shard để phân biệt lỗi kết nối client với lỗi bầu cluster manager.

## 6. Kiểm thử shard allocation và recovery

Sau khi node dừng, Elasticsearch cần quyết định shard nào được cấp phát, shard nào cần phục hồi và node nào đủ điều kiện nhận shard. Kết quả phụ thuộc replica count, allocation awareness, disk watermark, shard allocation filtering và cluster settings.

Các API hữu ích:

```http
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/health?wait_for_no_relocating_shards=true&timeout=60s
GET /_cluster/allocation/explain
```

Khi cần giải thích một shard cụ thể, gửi thông tin shard và index trong request body:

```http
POST /_cluster/allocation/explain
Content-Type: application/json

{
  "index": "products-fault-test",
  "shard": 0,
  "primary": false
}
```

Allocation explain có thể cho biết node bị loại do disk watermark, allocation filtering, awareness, shard limit hoặc các điều kiện khác. Đọc nguyên nhân trước khi thay đổi setting. Không bật allocation mọi shard bằng một cấu hình rộng chỉ để làm health xanh.

### Kiểm thử disk watermark

Elasticsearch dùng disk watermark để hạn chế cấp phát shard khi node thiếu dung lượng và có thể áp dụng read-only block cho index khi chạm flood-stage. Trong lab, có thể kiểm thử bằng volume nhỏ được cô lập hoặc điều chỉnh threshold tạm thời theo phiên bản Elasticsearch đang chạy.

Không làm đầy ổ đĩa máy thật để mô phỏng. Ghi lại setting trước và sau bài test, xác minh allocation explain và block được gỡ đúng quy trình sau khi điều kiện dung lượng đã được khắc phục. Cần kiểm tra cả hành vi ứng dụng khi ghi bị từ chối và cảnh báo dung lượng.

### Kiểm thử allocation awareness

Nếu cluster triển khai trên nhiều zone hoặc rack, cấu hình awareness giúp phân bổ shard copy trên các failure domain khác nhau. Bài test cần dừng một zone hoặc một nhóm node có cùng thuộc tính awareness, sau đó xác minh primary và replica không bị gom vào cùng failure domain còn lại ngoài chính sách cho phép.

Nếu cluster có forced awareness, một số replica có thể không được cấp phát khi một zone mất. Yellow trong tình huống đó có thể là hành vi mong muốn để giữ phân tán khi zone quay lại. Đánh giá theo thiết kế availability, không chỉ theo màu health.

## 7. Kiểm thử timeout ở client và server

Timeout có thể phát sinh ở nhiều lớp. Phân biệt chúng giúp chọn cách retry đúng.

| Loại timeout | Nơi phát sinh | Điều cần kiểm tra |
|---|---|---|
| Connect timeout | Client không thiết lập được kết nối | DNS, TCP, TLS, endpoint và khả năng node nhận kết nối |
| Client/request timeout | Client chờ response quá thời hạn | Server có thể vẫn đang xử lý; kết quả ghi có thể chưa rõ |
| Search timeout | Truy vấn vượt giới hạn thực thi | Response có thể đánh dấu `timed_out` hoặc chứa kết quả shard chưa đầy đủ |
| Shard availability timeout | Không đủ shard copy hoạt động theo yêu cầu | `wait_for_active_shards` và trạng thái replica |
| Cluster manager timeout | API cần cluster state nhưng không nhận được trong thời hạn | Quorum, pending tasks và trạng thái cluster manager |
| Application deadline | Request vượt SLA tổng của dịch vụ | Tổng thời gian queue, retry, Elasticsearch và xử lý sau ghi |

### Search timeout

Có thể dùng tham số `timeout` để giới hạn thời gian tìm kiếm ở Elasticsearch:

```http
GET /products-fault-test/_search?timeout=100ms&allow_partial_search_results=false
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Kiểm tra các trường `timed_out`, `_shards.total`, `_shards.successful`, `_shards.skipped` và `_shards.failed`. Nếu ứng dụng yêu cầu kết quả đầy đủ, hãy quyết định rõ có chấp nhận partial result hay phải trả lỗi. Không diễn giải một response có `timed_out: true` như một kết quả tìm kiếm hoàn chỉnh.

### Timeout khi chờ shard hoạt động

Tham số `wait_for_active_shards` điều khiển số shard copy cần hoạt động trước khi thao tác ghi tiếp tục. Có thể kiểm thử với `all` khi một replica bị dừng:

```http
PUT /products-fault-test/_doc/timeout-case-1?wait_for_active_shards=all&timeout=5s
Content-Type: application/json

{
  "tenant_id": "tenant-7",
  "product_id": "timeout-case-1",
  "source_version": 1,
  "name": "Timeout test",
  "price": 100000
}
```

Khi không đủ shard copy hoạt động trong thời hạn, request có thể thất bại trước khi thao tác ghi bắt đầu. Hãy kiểm tra response và đọc lại document để xác định trạng thái. `wait_for_active_shards` là điều kiện chờ ban đầu; nó không thay thế kiểm tra kết quả replication sau khi write.

### Client timeout sau khi server đã nhận request

Đây là trường hợp khó nhất: Elasticsearch có thể đã ghi document, nhưng response bị trễ hoặc mất trước khi tới client. Client nhìn thấy timeout và không biết chắc thao tác đã hoàn tất chưa.

Hãy mô phỏng bằng proxy có thể trì hoãn hoặc cắt response sau khi request đã được chuyển tiếp. Sau timeout, kiểm tra document bằng `_id` hoặc khóa nghiệp vụ, đọc source version và quyết định retry. Với thao tác ghi trạng thái đầy đủ, dùng document ID ổn định và version nguồn. Với phép cộng dồn, cần event ID hoặc cơ chế dedupe để tránh áp dụng hai lần.

## 8. Kiểm thử retry và idempotency

Retry là cần thiết khi gặp lỗi tạm thời, nhưng retry không được làm thay đổi kết quả nghiệp vụ. Hãy thử nhiều tình huống thay vì chỉ kiểm tra client có gửi request lại.

| Tình huống | Kết quả mong đợi |
|---|---|
| Connection reset trước khi server nhận request | Retry có thể thực hiện lại thao tác |
| Timeout sau khi server đã ghi | Retry không tạo document trùng hoặc làm lặp side effect |
| HTTP 429 do quá tải | Backoff, jitter và giảm tốc; không retry dồn dập |
| HTTP 503 trong lúc node failover | Retry trong budget, sau đó tiếp tục hoặc báo lỗi rõ ràng |
| Mapping error 400 | Không retry vô hạn; cách ly hoặc trả lỗi dữ liệu |
| Version conflict 409 | So sánh source version/event ID và áp dụng chính sách |
| Bulk response có item thành công và item thất bại | Chỉ retry item có thể retry |

### Dùng document ID ổn định và external version

Với event chứa toàn bộ trạng thái entity, có thể ghi bằng `_id` xác định và external version:

```http
PUT /products-fault-test/_doc/product-1007?version=42&version_type=external
Content-Type: application/json

{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 42,
  "name": "Mechanical Keyboard",
  "price": 1290000
}
```

Gửi lại cùng version với `version_type=external` có thể nhận version conflict. Điều đó không tự chứng minh dữ liệu sai; đọc document hiện tại để xác định event đã được áp dụng hoặc trạng thái đã tiến lên version mới hơn. Nếu dùng `external_gte`, cùng version có thể ghi lại; chỉ dùng khi cùng version luôn mang payload giống hệt.

Không dùng một script tăng số lượng hoặc cộng tiền rồi retry như thể thao tác đó idempotent. Ví dụ `quantity += 1` sẽ tăng hai lần nếu request đầu đã thành công nhưng response bị mất. Hãy lưu event ID đã áp dụng, dùng sequence có điều kiện hoặc tái tạo trạng thái từ nguồn.

### Retry có backoff và giới hạn

Một chính sách retry cần có số lần thử tối đa, tổng thời gian tối đa, exponential backoff và jitter. Ví dụ minh họa:

```text
attempt = 0
while attempt < max_attempts:
    result = send_request()
    if result.success:
        return SUCCESS
    if not is_retryable(result):
        return PERMANENT_FAILURE
    delay = min(max_delay, base_delay * 2^attempt)
    sleep(random(0, delay))
    attempt += 1
return RETRY_EXHAUSTED
```

Các lỗi như connection reset, 429, 502, 503 hoặc 504 thường có thể retry tùy ngữ cảnh. Lỗi mapping 400, quyền truy cập 401/403 hoặc index không tồn tại 404 cần xử lý nguyên nhân. Version conflict 409 phải được phân loại theo logic ứng dụng. Tránh retry đồng thời ở nhiều lớp mà không có retry budget chung vì số request thực tế có thể tăng theo cấp số nhân.

## 9. Kiểm thử Bulk API khi có lỗi từng item

Bulk API có thể trả response thành công ở tầng HTTP trong khi một số item bị từ chối. Bài test phải kiểm tra `errors` và từng item response.

```http
POST /products-fault-test/_bulk
Content-Type: application/x-ndjson

{"index":{"_id":"bulk-ok-1"}}
{"product_id":"bulk-ok-1","name":"Valid item","price":100000}
{"index":{"_id":"bulk-bad-1"}}
{"product_id":"bulk-bad-1","name":"Invalid item","price":"not-a-number"}
```

Với mapping đã khai báo `price` là số, item sai kiểu có thể trả mapping error trong khi item hợp lệ được ghi. Xác minh consumer chỉ retry item tạm thời, đưa item dữ liệu lỗi vào luồng xử lý lỗi và không gửi lại item thành công một cách không cần thiết.

Khi client timeout trong lúc bulk đang chạy, kết quả từng item có thể không được client nhận. Retry batch phải dựa trên ID ổn định, version nguồn và idempotency. Không dựa vào giả định toàn bộ batch hoặc thất bại hoặc thành công cùng lúc.

## 10. Kiểm thử snapshot repository

Snapshot là bản backup logic của index và metadata được Elasticsearch quản lý trong repository. Snapshot có tính incremental ở cấp segment; nhiều snapshot có thể chia sẻ dữ liệu segment để giảm dung lượng. Không tự sao chép thư mục dữ liệu node đang chạy để tạo backup.

Với filesystem repository trong lab, cấu hình đường dẫn repository trong `path.repo` trên các node liên quan và mount cùng một thư mục dùng chung. Sau khi cấu hình, restart node theo quy trình phù hợp rồi đăng ký repository:

```http
PUT /_snapshot/lab-repo
Content-Type: application/json

{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots",
    "compress": true
  }
}
```

Xác minh repository:

```http
POST /_snapshot/lab-repo/_verify
```

Sau đó tạo snapshot cho tập index kiểm thử:

```http
PUT /_snapshot/lab-repo/products-before-failure?wait_for_completion=true
Content-Type: application/json

{
  "indices": "products-fault-test",
  "include_global_state": false,
  "ignore_unavailable": false
}
```

Kiểm tra trạng thái snapshot:

```http
GET /_snapshot/lab-repo/products-before-failure
GET /_snapshot/lab-repo/products-before-failure/_status
```

Chỉ xem snapshot là hợp lệ khi trạng thái hoàn tất thành công và số shard failed bằng 0 theo yêu cầu bài test. Lưu lại thời điểm, số shard, số document kỳ vọng, repository và tên snapshot.

### Các lỗi repository cần mô phỏng

- Repository path không được khai báo trong `path.repo`.
- Node không có quyền đọc/ghi thư mục repository.
- Shared filesystem không được mount giống nhau trên các node.
- Repository tạm thời không truy cập được.
- Node hoặc cluster manager dừng khi snapshot đang chạy.
- Snapshot bị hủy hoặc thất bại giữa chừng.

Sau mỗi lỗi, kiểm tra snapshot state và repository health. Không restore một snapshot đang chạy hoặc đã thất bại như thể đó là backup hoàn chỉnh. Khắc phục nguyên nhân, tạo snapshot mới và xác minh lại. Không xóa file bên trong repository bằng thao tác filesystem thủ công vì có thể làm hỏng metadata và các snapshot incremental liên quan.

Một repository chỉ nên có một cluster ghi tại một thời điểm. Nếu cần kiểm thử restore từ cluster khác, đăng ký repository trên cluster phục hồi ở chế độ read-only. Không để hai cluster cùng ghi vào một filesystem repository.

## 11. Kiểm thử restore snapshot sang index hoặc cluster khác

Kiểm thử backup chỉ hoàn chỉnh khi đã restore thành công. Restore nên được thử trong môi trường cô lập hoặc cluster phục hồi để tránh ghi đè dữ liệu đang phục vụ.

Nếu restore vào cùng cluster, index cùng tên không được tồn tại ở trạng thái open. Để giảm rủi ro, có thể đổi tên index lúc restore:

```http
POST /_snapshot/lab-repo/products-before-failure/_restore?wait_for_completion=true
Content-Type: application/json

{
  "indices": "products-fault-test",
  "include_global_state": false,
  "ignore_unavailable": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restored-$1",
  "index_settings": {
    "index.number_of_replicas": 0
  }
}
```

Thay đổi replica trong ví dụ chỉ để phù hợp cluster restore nhỏ; không dùng cấu hình này như mặc định production. Nếu restore sang cluster khác, đăng ký repository đã chia sẻ ở chế độ read-only và kiểm tra khả năng tương thích phiên bản theo chính sách Elasticsearch đang dùng.

Sau restore, xác minh:

1. Restore response và trạng thái từng shard không có lỗi ngoài dự kiến.
2. Index được tạo với tên dự kiến và trạng thái open.
3. Mapping, analyzer, settings cần thiết và alias được khôi phục đúng.
4. Số document, tập khóa, version và một số nội dung mẫu khớp baseline.
5. Truy vấn đại diện, aggregation và thao tác đọc hoạt động đúng.
6. Nếu có yêu cầu tiếp tục ghi, xác minh write alias, routing và quyền truy cập trước khi mở traffic.

`include_global_state: false` giúp tránh đưa toàn bộ cluster state từ repository vào cluster restore, nhưng đồng nghĩa các thành phần cluster-level cần thiết có thể phải được tạo lại riêng. Hãy lập danh sách index templates, component templates, ingest pipelines, ILM policies, aliases, security configuration và feature states cần phục hồi. Nếu bài test yêu cầu khôi phục cả global state hoặc feature state, hãy kiểm thử riêng trong cluster lab có kiểm soát.

Snapshot ghi nhận trạng thái shard tại thời điểm snapshot được tạo. Nếu ứng dụng cần tính nhất quán nghiệp vụ xuyên nhiều index hoặc nhiều hệ thống, snapshot Elasticsearch không tự tạo một transaction phân tán với database nguồn. Hãy phối hợp checkpoint, CDC hoặc cơ chế pause/flush phù hợp để đạt điểm nhất quán mà nghiệp vụ yêu cầu.

## 12. Kiểm thử snapshot trong lúc cluster có lỗi

Snapshot có thể chạy trong khi cluster vẫn nhận đọc/ghi, nhưng shard unavailable hoặc node failure có thể khiến snapshot không hoàn tất như mong muốn. Hãy thiết kế các bài test riêng:

| Kịch bản | Điều cần quan sát | Tiêu chí chấp nhận |
|---|---|---|
| Snapshot khi cluster green | Thời gian, shard count và trạng thái snapshot | Snapshot thành công, không thiếu shard |
| Snapshot khi một replica unavailable | Snapshot xử lý shard primary còn hoạt động ra sao | Kết quả được kiểm tra theo shard; không mặc định mọi shard copy đều phải có |
| Snapshot khi primary shard unavailable | Snapshot có báo shard lỗi không | Không đánh dấu backup đạt nếu snapshot thiếu shard cần thiết |
| Node dừng trong lúc snapshot | Trạng thái snapshot và retry nội bộ | Chỉ dùng snapshot hoàn tất thành công |
| Repository mất kết nối | Error, retry và khả năng tiếp tục tạo snapshot mới | Không coi snapshot lỗi là bản backup hợp lệ |
| Restore trên cluster khác | Tương thích phiên bản, metadata và document | Restore hoàn tất và dữ liệu vượt qua đối soát |

Sau khi node quay lại, tạo snapshot mới nếu snapshot trước không đạt tiêu chí. Không dựa vào việc repository vẫn chứa một số file để kết luận backup đã hoàn chỉnh; hãy dùng metadata và trạng thái do Elasticsearch cung cấp.

## 13. Tự động hóa kiểm thử và assertion

Các bài test cần đợi điều kiện thực tế thay vì dùng `sleep` cố định. Ví dụ, sau khi khởi động node, poll cluster health và recovery cho đến khi đạt điều kiện hoặc hết deadline. Sleep cố định có thể làm test chậm khi cluster phục hồi nhanh và không ổn định khi cluster phục hồi chậm.

Một test harness có thể chia thành các bước:

```text
arrange:
    start isolated elasticsearch cluster
    create test index with replicas
    index deterministic fixture documents
    wait until expected documents are searchable
    record baseline IDs, versions and checksums

act:
    stop one selected node
    send reads and writes during failover
    inject client timeout for selected requests
    retry requests using the production retry policy
    restart the node
    wait for shard recovery

assert:
    verify cluster health and shard allocation
    compare document IDs, versions and checksums
    verify no duplicate side effects
    create and restore a snapshot
    compare restored data with the baseline
```

Trong code test, nên tách fault injector khỏi assertion. Test phải biết chính xác node nào được dừng, thời điểm nào request được gửi và cách khôi phục node ngay cả khi assertion thất bại. Dùng cleanup hook hoặc `try/finally` để khởi động lại tài nguyên lab và đóng client.

Các assertion quan trọng gồm:

- Cluster có đủ node và quorum theo kịch bản.
- Primary/replica allocation phù hợp với replica count và failure domain.
- Số lượng document và tập `_id` đúng sau retry và recovery.
- Source version không giảm sau khi event cũ được replay.
- Các update dạng delta không bị áp dụng lặp.
- Search response không bị `timed_out` hoặc partial ngoài chính sách.
- Bulk item errors được phân loại chính xác.
- Snapshot state thành công, shard failed bằng 0 và restore được kiểm tra dữ liệu.
- Thời gian failover, recovery, snapshot và restore nằm trong ngưỡng mục tiêu.

Nếu dùng Testcontainers hoặc Docker Compose, mỗi test suite nên tạo cluster dùng riêng và dọn đúng tài nguyên do test tạo. Không dùng chung một repository snapshot có writer từ nhiều cluster chạy đồng thời. Với fault injection ở tầng mạng, có thể đặt proxy như Toxiproxy giữa client và Elasticsearch để tạo latency, reset hoặc mất kết nối có kiểm soát.

## 14. Ma trận kiểm thử đề xuất

Ma trận sau có thể dùng làm bộ test nền cho một pipeline ingest:

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| NODE-01 | Dừng một data node có replica | Replica promotion hoặc allocation diễn ra; dữ liệu đã xác nhận vẫn đọc được |
| NODE-02 | Dừng node đang giữ primary | Replica được promote nếu khả dụng; không tạo hai primary |
| NODE-03 | Dừng node giữ replica | Cluster có thể yellow; primary vẫn phục vụ theo chính sách |
| NODE-04 | Mất quorum master-eligible | Không hình thành cluster manager độc lập; metadata được bảo toàn khi quorum trở lại |
| SHARD-01 | Node quay lại sau sự cố | Shard recovery hoàn tất và cluster đạt trạng thái mong đợi |
| SHARD-02 | Allocation bị chặn bởi disk watermark | Allocation explain nêu đúng nguyên nhân; cảnh báo và phục hồi hoạt động |
| TIMEOUT-01 | Search timeout | Client nhận diện `timed_out` hoặc lỗi partial theo chính sách |
| TIMEOUT-02 | Client timeout sau khi write được xử lý | Retry không tạo duplicate hoặc lặp side effect |
| TIMEOUT-03 | Không đủ active shard copies | Request chờ rồi trả kết quả phù hợp; trạng thái document được xác minh |
| RETRY-01 | HTTP 429/503 | Backoff, jitter, retry budget và backpressure hoạt động |
| RETRY-02 | Mapping error 400 | Không retry vô hạn; message được phân loại là lỗi dữ liệu |
| RETRY-03 | Bulk response có item thành công và thất bại | Chỉ retry item phù hợp, giữ nguyên ID/version |
| SNAP-01 | Snapshot repository hợp lệ | Snapshot hoàn tất và shard failed bằng 0 |
| SNAP-02 | Repository permission hoặc mount lỗi | Snapshot thất bại rõ ràng, không được đánh dấu backup hợp lệ |
| SNAP-03 | Node dừng trong lúc snapshot | Trạng thái snapshot được kiểm tra; tạo lại snapshot nếu cần |
| RESTORE-01 | Restore sang tên index mới | Mapping, dữ liệu và alias cần thiết được xác minh |
| RESTORE-02 | Restore sang cluster khác | Repository read-only, tương thích phiên bản và dữ liệu đúng |
| RECOVERY-01 | Restore sau khi mất dữ liệu lab | RTO/RPO đo được và dữ liệu vượt qua đối soát |

Không phải mọi sản phẩm cần chạy toàn bộ ma trận ở mỗi commit. Có thể chạy test chức năng và retry ngắn trong CI; chạy node failure, snapshot/restore và network partition trong lịch integration hoặc pre-release. Những bài test dài cần giữ log, cluster state và kết quả đối soát làm artifact.

## 15. Đo RTO, RPO và khả năng phục hồi

Hai chỉ số giúp biến kiểm thử phục hồi thành tiêu chí đo được:

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để dịch vụ trở lại mức hoạt động yêu cầu sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc khoảng thời gian dữ liệu tối đa có thể chấp nhận mất khi phục hồi.

Đo RTO từ lúc bắt đầu sự cố đến lúc các thao tác quan trọng đạt lại tiêu chí availability và latency. Đừng chỉ đo thời gian node process khởi động; shard recovery, cluster state publication, cache warm-up và consumer catch-up có thể kéo dài hơn.

Đo RPO bằng cách so sánh dữ liệu đã được xác nhận ở nguồn với dữ liệu có thể khôi phục sau sự cố. Với snapshot, RPO phụ thuộc lịch snapshot và trạng thái snapshot thành công gần nhất. Với CDC/outbox, RPO còn phụ thuộc retention và checkpoint đã lưu. Một snapshot tạo gần thời điểm sự cố nhưng chưa hoàn tất không làm RPO tốt hơn.

Ví dụ bảng ghi nhận kết quả:

| Lần chạy | Kịch bản | RTO đo được | RPO đo được | Kết quả |
|---|---|---:|---:|---|
| `run-001` | Mất một data node | 42 giây | 0 document đã xác nhận | PASS |
| `run-002` | Restore snapshot lab | 6 phút 20 giây | 15 phút | PASS theo ngưỡng giả định |

Các số trong bảng chỉ minh họa cách ghi nhận. Mỗi hệ thống cần đặt ngưỡng RTO/RPO từ yêu cầu nghiệp vụ và đo trên dữ liệu, phần cứng, topology và tải gần với production.

## 16. Những lỗi thường gặp khi kiểm thử

- **Chỉ dùng cluster một node:** không kiểm chứng được quorum, failover hoặc replica recovery. Hãy tạo topology nhiều node cho các bài test chịu lỗi.
- **Không có replica nhưng kỳ vọng node failure không mất dữ liệu:** nếu primary là bản duy nhất và node mất, cluster có thể red. Hãy kiểm thử đúng theo durability policy.
- **Chỉ kiểm tra cluster health:** green không chứng minh payload đúng hoặc không có duplicate. Hãy đối soát ID, version và checksum.
- **Coi timeout là request chưa chạy:** server có thể đã ghi xong. Hãy đọc trạng thái document và retry idempotent.
- **Retry mọi lỗi:** mapping, quyền và lỗi nghiệp vụ không tự hết khi gửi lại. Hãy phân loại lỗi.
- **Retry toàn bộ Bulk request:** có thể gửi lại item đã thành công. Hãy xử lý từng item response.
- **Dùng sleep cố định:** test dễ flaky và kéo dài. Hãy poll điều kiện có deadline.
- **Tạo snapshot nhưng không restore:** chưa chứng minh backup có thể phục hồi. Hãy có bài restore định kỳ.
- **Dùng repository chung cho nhiều cluster ghi:** có nguy cơ làm hỏng repository. Chỉ một cluster ghi; cluster khác đọc ở chế độ read-only.
- **Restore global state tùy tiện:** có thể ghi đè cấu hình cluster đích. Hãy xác định rõ cần khôi phục index hay toàn bộ state.
- **Không đối soát sau recovery:** shard có thể green nhưng dữ liệu vẫn thiếu do lỗi ở tầng ứng dụng. Hãy so sánh với baseline hoặc nguồn chuẩn.
- **Chạy fault injection trên production:** có thể gây gián đoạn ngoài dự kiến. Hãy giới hạn trong môi trường cô lập và có cleanup.

## 17. Checklist trước khi kết thúc bài kiểm thử

1. Topology có đủ master-eligible node, data node và replica để kiểm tra failure mode mục tiêu chưa?
2. Baseline document ID, source version, count và checksum đã được lưu chưa?
3. Đã kiểm tra riêng mất data node, mất primary, mất replica và mất quorum chưa?
4. Đã quan sát shard allocation, recovery, pending tasks và allocation explain chưa?
5. Đã phân biệt connect timeout, client timeout, search timeout và shard availability timeout chưa?
6. Retry có budget, backoff, jitter và idempotency chưa?
7. Bulk API có được kiểm tra theo từng item response chưa?
8. Snapshot repository đã verify và snapshot có trạng thái thành công, không thiếu shard chưa?
9. Đã restore snapshot trong môi trường cô lập và kiểm tra mapping, alias, count, key, version chưa?
10. Đã đo RTO/RPO và đối soát dữ liệu sau recovery chưa?
11. Fault injector và tài nguyên lab có được cleanup ngay cả khi test thất bại chưa?
12. Log, metric, alert và kết quả test có đủ để tái hiện sự cố chưa?

Kiểm thử lỗi node, timeout, retry và snapshot chỉ có giá trị khi chứng minh được cả khả năng tiếp tục phục vụ lẫn tính đúng đắn của dữ liệu sau phục hồi. Kết hợp topology nhiều node, fault injection có kiểm soát, retry idempotent, snapshot có restore thực tế và đối soát theo ID/version sẽ giúp xác nhận Elasticsearch đáp ứng được mục tiêu availability, durability và recovery của hệ thống.
