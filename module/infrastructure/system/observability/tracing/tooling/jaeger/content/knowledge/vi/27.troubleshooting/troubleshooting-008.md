# Dữ liệu đã ghi nhưng chưa tìm được do refresh, thời gian, chỉ mục hoặc tenant

## Mục tiêu

Một trace có thể đã được ứng dụng export thành công nhưng vẫn chưa xuất hiện trong Jaeger UI hoặc Query API. Tình huống này không nhất thiết có nghĩa trace bị mất. Dữ liệu đi qua nhiều giai đoạn: SDK export, OTLP receiver tiếp nhận, pipeline xử lý, storage ghi nhận, backend làm dữ liệu có thể tìm kiếm, rồi Query service thực hiện truy vấn trong đúng khoảng thời gian, index và tenant.

Jaeger v2 dựa trên OpenTelemetry Collector framework và có thể dùng Elasticsearch, OpenSearch, Cassandra hoặc backend khác. Mỗi backend có semantics về write acknowledgement, search visibility, index lifecycle và query khác nhau. Vì vậy, cần xác định chính xác backend cùng cấu hình đang chạy trước khi kết luận.

Bài học này hướng dẫn điều tra bốn nhóm nguyên nhân thường gặp:

- **Refresh:** storage đã nhận và ghi document nhưng index chưa refresh để Search nhìn thấy.
- **Thời gian:** truy vấn dùng sai đơn vị, timezone, khoảng thời gian hoặc span timestamp bị lệch clock.
- **Chỉ mục:** Query đọc sai alias/index, rollover/retention loại index khỏi tập tìm kiếm, hoặc mapping/indexing có lỗi.
- **Tenant:** request truy vấn thiếu tenant context hoặc đang dùng tenant khác với nơi dữ liệu được ghi.

Sau bài học, bạn có thể phân biệt write acknowledgement với search visibility, xác minh trace theo Trace ID, kiểm tra refresh và index aliases, đối chiếu thời gian, kiểm tra tenant routing và xử lý lỗi mapping mà không tạo tải không cần thiết cho storage.

## Luồng dữ liệu và các mốc xác nhận

Không nên dùng một thông báo “export thành công” làm bằng chứng rằng trace đã có thể Search. Hãy phân biệt các mốc sau:

| Mốc | Điều đã xảy ra | Điều chưa được bảo đảm |
|---|---|---|
| SDK export thành công | SDK đã gửi batch tới OTLP endpoint và nhận phản hồi thành công | Storage đã ghi hoặc Query đã tìm thấy trace |
| Collector nhận request | OTLP receiver chấp nhận request | Exporter downstream đã ghi dữ liệu |
| Kafka producer được xác nhận | Broker đã xác nhận record theo producer/ack policy | Ingester đã consume và ghi vào storage |
| Storage write được xác nhận | Backend đã chấp nhận thao tác ghi theo write mode | Document đã hiển thị trong Search index |
| Index refresh hoàn tất | Document trở nên có thể tìm kiếm qua Search | Query đang đọc đúng index/tenant/time range |
| Query trả trace | Query service tìm được trace trong phạm vi truy vấn | Mọi span của trace đều đã đến hoặc được lưu |

```mermaid
flowchart LR
    A[OTel SDK] --> B[OTLP Receiver]
    B --> C[Collector pipeline]
    C --> D{Có Kafka buffer?}
    D -->|Có| E[Kafka topic]
    E --> F[Jaeger Ingester]
    D -->|Không| G[Storage exporter]
    F --> H[(Trace storage)]
    G --> H
    H --> I[Index refresh / Search visibility]
    I --> J[Jaeger Query]
    J --> K[UI / Query API]
```

Nếu kiến trúc dùng Kafka, một trace có thể đã nằm trong topic trong khi Ingester vẫn còn lag. Nếu storage exporter chạy async, pipeline có thể đã báo thành công trước khi bulk write hoàn tất. Nếu backend là Elasticsearch/OpenSearch, bulk write được xác nhận vẫn có thể đi trước thời điểm document xuất hiện trong Search.

## Bước đầu tiên: xác minh bằng Trace ID

Khi có Trace ID từ log ứng dụng hoặc response context, hãy thử truy vấn trực tiếp theo ID trước khi tìm theo service, operation và thời gian. Cách này giảm số điều kiện có thể lọc nhầm kết quả.

```bash
curl --fail --silent --show-error \
  'https://jaeger.example.internal/api/traces/4bf92f3577b34da6a3ce929d0e0e4736'
```

Thay hostname bằng Query endpoint thực tế. Nếu deployment có base path, authentication hoặc tenant header, thêm các thành phần đó đúng theo cấu hình. Dùng nguyên Trace ID do SDK hoặc Jaeger trả về; không cắt ngắn, không tự thêm dấu gạch nối và không nhầm Span ID với Trace ID.

Nếu lookup theo Trace ID tìm thấy trace nhưng Search theo service không thấy, tập trung vào filter service, operation, time range, tags và tenant. Nếu cả lookup trực tiếp lẫn Search đều không thấy, điều tra write pipeline, refresh, index/alias và retention.

Một trace có thể đến từng phần. Trace ID lookup tìm được một số span không có nghĩa mọi span đã đến. Kiểm tra số span, start/end time, parent-child và các service tham gia để xác định trace còn thiếu dữ liệu hay chỉ bị Search filter loại bỏ.

## Phân biệt browser refresh với storage index refresh

Từ “refresh” có thể chỉ hai hành động khác nhau:

| Hành động | Tác dụng | Không làm gì |
|---|---|---|
| Refresh trang Jaeger UI | Chạy lại truy vấn từ trình duyệt | Không ép storage ghi hoặc refresh index |
| Refresh index Elasticsearch/OpenSearch | Công bố các thay đổi đã index để Search có thể nhìn thấy | Không tạo lại span đã bị drop hoặc ghi thất bại |

Nếu document đã được ghi nhưng index chưa refresh, nhấn nút refresh của trình duyệt có thể vẫn trả kết quả rỗng. Browser chỉ gửi lại query; thời điểm document xuất hiện phụ thuộc storage refresh behavior.

### Elasticsearch/OpenSearch là near-real-time search

Elasticsearch và OpenSearch tách thao tác index document khỏi thời điểm document có thể tìm kiếm. Document được thêm vào buffer/translog trước; một lần refresh tạo searchable segment để Search nhìn thấy thay đổi. Trong cấu hình mặc định thường gặp, `index.refresh_interval` là khoảng một giây, nhưng cấu hình thực tế có thể khác. Nếu refresh interval được tăng lên, thời gian chờ tìm thấy document cũng tăng theo.

Jaeger không ép refresh sau mỗi span write vì refresh liên tục làm giảm throughput indexing và tăng chi phí segment/merge. Vì vậy, trong chế độ ghi sync, một span có thể được storage xác nhận trước tối đa khoảng một refresh interval rồi mới xuất hiện trong Search. Với OpenSearch, shard idle và cấu hình `index.search.idle.after` cũng có thể ảnh hưởng thời điểm refresh; lần Search đầu sau khi shard idle có thể phải chờ refresh.

Ví dụ kiểm tra refresh interval của index:

```http
GET /jaeger-span-*/_settings?filter_path=*.settings.index.refresh_interval,*.settings.index.search.idle.after
```

Tên index/prefix ở trên chỉ là ví dụ. Hãy dùng pattern thực tế trong Jaeger storage config và kiểm tra index đang nhận dữ liệu. Không sửa refresh interval để khắc phục một trace đơn lẻ trước khi xác định write path và tải indexing.

### Khi nào kiểm tra refresh thủ công?

Trong môi trường test hoặc khi cần xác minh giả thuyết, quản trị viên có quyền có thể gọi refresh cho index liên quan:

```http
POST /jaeger-span-*/_refresh
```

Nếu trace xuất hiện sau thao tác này, vấn đề có khả năng nằm ở search visibility/refresh timing. Đây là thao tác chẩn đoán có chi phí; không chạy liên tục hoặc sau mỗi batch trong production. Với workload index lớn, refresh thường xuyên tạo nhiều segment nhỏ và tăng merge overhead.

Không nhầm refresh với flush. Refresh làm dữ liệu có thể Search; flush liên quan tới commit/translog và durability. Một thao tác không thay thế thao tác còn lại.

## Xác minh write mode trước khi kết luận dữ liệu đã ghi

Jaeger Elasticsearch/OpenSearch storage có write mode `async` và `sync`.

| Write mode | Hành vi | Hệ quả khi trace chưa tìm thấy |
|---|---|---|
| `async` | Span được đưa vào client-side buffer; worker ghi bulk ở nền. Pipeline có thể trả về trước khi bulk write hoàn tất | Kiểm tra log, metric bulk failures và buffer flush; upstream có thể đã nhận ACK dù storage write sau đó thất bại |
| `sync` | Batch chờ phản hồi bulk write; lỗi ghi được trả về pipeline | Nếu bulk ACK thành công nhưng Search chưa thấy, kiểm tra refresh, index/alias, thời gian và tenant |

Trong tài liệu Jaeger v2.23, `async` là mặc định của Elasticsearch storage. Async tăng throughput nhưng một lỗi flush có thể chỉ được log/counter ghi nhận sau khi pipeline đã chuyển tiếp; upstream không nhận lỗi để retry. Sync chờ bulk response và trả lỗi nếu span không được persist, nhưng Search vẫn phụ thuộc refresh interval.

Với OpenSearch, Jaeger dùng cùng implementation với Elasticsearch cho phần lớn write mode và poison-pill behavior. Với Cassandra hoặc backend khác, không áp dụng máy móc refresh/index assumptions của Elasticsearch/OpenSearch; kiểm tra semantics của backend tương ứng.

### Nếu có Kafka buffer

Khi Collector ghi Kafka, một ACK từ Kafka producer chỉ xác nhận broker đã nhận record theo cấu hình producer/replication. Ingester vẫn cần consume record, chuyển đổi và ghi storage. Kiểm tra:

- Consumer group đang hoạt động và partition được assign.
- Consumer lag có tăng hay đang giảm.
- Ingester có lỗi decode, exporter retry hoặc storage rejection không.
- Offset đã tiến qua record chứa Trace ID chưa.
- Storage write mode là async hay sync.

Nếu lag tăng, tìm trace trong Kafka topic hoặc dùng consumer diagnostics theo quy trình vận hành; đừng chỉ tăng refresh interval hoặc gọi refresh index. Index refresh không thể làm document xuất hiện nếu Ingester chưa ghi nó.

## Kiểm tra khoảng thời gian và timestamp

Jaeger Search API nhận `start` và `end` theo Unix epoch microseconds (µs), không phải seconds hay milliseconds. Truyền sai đơn vị có thể làm query trỏ tới thời điểm cách xa dữ liệu thực tế.

Ví dụ khoảng từ `2025-01-01T00:00:00Z` tới `2025-01-01T01:00:00Z`:

```text
start = 1735689600000000
end   = 1735693200000000
```

Ví dụ gọi Search API:

```bash
curl --get 'https://jaeger.example.internal/api/traces' \
  --data-urlencode 'service=checkout-api' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'limit=20'
```

Kiểm tra các lỗi phổ biến:

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Unix seconds thay vì microseconds | Timestamp chỉ khoảng 10 chữ số | Nhân epoch seconds với 1.000.000 |
| Unix milliseconds thay vì microseconds | Timestamp khoảng 13 chữ số | Nhân epoch milliseconds với 1.000 |
| Timezone sai | Query lệch đúng vài giờ | Chuyển thời gian đầu vào sang UTC trước khi tính epoch |
| Start/end đảo ngược | `start` lớn hơn `end` | Kiểm tra input và thứ tự tham số |
| Cửa sổ quá hẹp | Trace bắt đầu ngay ngoài ranh giới | Mở rộng time range để kiểm tra |
| Duration filter quá chặt | Trace ID lookup có dữ liệu nhưng Search không trả kết quả | Bỏ `minDuration`/`maxDuration`, rồi thêm lại từng điều kiện |
| Service/operation không khớp | Search rộng tìm thấy nhưng filter cụ thể không thấy | Kiểm tra `service.name` và span name thực tế |

### Clock skew giữa các service

Trace phân tán thường được tạo bởi nhiều process hoặc node. Nếu đồng hồ không đồng bộ, span có thể mang timestamp sớm hoặc muộn hơn thời điểm request thực sự xảy ra. Một query window quá hẹp có thể loại trace hoặc một phần span.

Kiểm tra NTP/chrony hoặc time synchronization của node/container host. So sánh timestamp ở root span, downstream spans và log timestamp. Nếu một child span có start time trước parent một khoảng bất thường, điều đó có thể chỉ ra clock skew hoặc propagation/context sai. Không sửa timestamp trong storage để che vấn đề đồng hồ.

### Trace đến muộn

Span có thể tới Collector/Ingester sau thời điểm request hoàn tất do batch, retry, queue hoặc network delay. Dùng một time window rộng hơn thời điểm bắt đầu request và thử Trace ID lookup. Nếu dữ liệu chỉ xuất hiện sau vài phút, đo exporter queue, Kafka lag, retry backoff và storage write latency để xác định độ trễ thực tế.

## Kiểm tra index, alias và rollover

Với Elasticsearch/OpenSearch, Jaeger lưu span trong các index theo chiến lược cấu hình. Mặc định thường dùng time-based indices theo ngày; có thể dùng hourly layout, manual rollover hoặc ILM. Khi dùng rollover, Jaeger ghi qua write alias và Query đọc qua read alias.

Trace có thể đã được ghi nhưng Query không thấy nếu:

- Write alias trỏ tới index mới nhưng read alias chưa được cập nhật.
- Rollover job tạo index nhưng chưa thêm index vào read alias.
- Read alias bị loại index mới hoặc chỉ trỏ vào index cũ.
- Query đang dùng prefix/alias khác với Collector.
- Index cho ngày/giờ của trace không tồn tại hoặc bị đóng.
- Retention/ILM/index cleaner đã xóa index hoặc loại nó khỏi read alias.
- Index mapping không tương thích khiến một số document bị từ chối.

### Kiểm tra index và aliases

```http
GET /_cat/indices/jaeger-span-*?v&s=index
GET /_cat/aliases/jaeger-span*?v
GET /_alias/jaeger-span-read
GET /_alias/jaeger-span-write
```

Tên `jaeger-span-*`, `jaeger-span-read` và `jaeger-span-write` là ví dụ phổ biến trong cấu hình Jaeger Elasticsearch rollover. Tên thật có thể thay đổi theo prefix và strategy. Kiểm tra Jaeger storage config, không đoán alias từ tên ví dụ.

Trong rollover mode, xác nhận:

1. Write alias trỏ tới đúng index đang nhận span.
2. Read alias bao gồm index vừa được rollover.
3. Index template có mapping và settings dự kiến.
4. Job rollover hoàn tất, không dừng giữa bước tạo index và cập nhật alias.
5. Job lookback/retention không loại index còn cần truy vấn.

Jaeger dùng read alias cho Query và write alias cho ghi trong rollover mode. Một rollover job tạo index mới nhưng không cập nhật read alias có thể tạo ra tình huống dữ liệu nằm trong index nhưng Search qua Jaeger không thấy.

### Kiểm tra retention

Primary storage thường có TTL/retention ngắn để kiểm soát chi phí. Dữ liệu cũ có thể đã bị index cleaner, ILM hoặc TTL xóa. Trong rollover mode, lệnh lookback có thể loại index cũ khỏi read alias trước khi index cleaner xóa dữ liệu. Nếu trace vượt retention, Query không thể tìm thấy nó trong primary storage.

Jaeger có archive storage riêng. Archive không tự động nhận mọi trace; người dùng phải chủ động lưu trace vào archive theo workflow được cấu hình. Không giả định trace biến mất khỏi primary sẽ tự động tồn tại trong archive.

## Kiểm tra mapping conflict và lỗi indexing

Storage có thể từ chối một document dù các span khác trong cùng bulk request được ghi. Ví dụ, cùng một attribute key lúc đầu được gửi dưới dạng string, sau đó lại gửi dưới dạng object/number khiến index mapping xung đột.

Với Elasticsearch sync write mode, Jaeger kiểm tra từng item trong `_bulk` response và phân biệt lỗi tạm thời với lỗi terminal:

- `429` hoặc node unavailable thường là lỗi tạm thời, pipeline có thể retry.
- Mapping/type conflict có thể là lỗi terminal; retry cùng document không sửa được mapping.
- `poison_pill_handling: fail` (mặc định ở sync mode) làm batch trả lỗi để pipeline retry; document lỗi có thể chặn các document phía sau.
- `poison_pill_handling: drop` log và loại document lỗi để batch hoàn tất; đây là quyết định chấp nhận mất span.
- Dead-letter pipeline là lựa chọn khác để chuyển document bị từ chối sang luồng xử lý riêng.

Trong async mode, `poison_pill_handling` không có tác dụng như sync mode; document bị backend từ chối được log bởi bulk buffer và không được retry theo cơ chế này. Vì vậy, phải kiểm tra storage logs và per-item bulk errors, không chỉ nhìn HTTP response của OTLP receiver.

Nếu toàn bộ bulk request bị từ chối do request quá lớn, ví dụ HTTP 413, đó là lỗi request-level chứ không phải lỗi mapping đơn lẻ. Kiểm tra kích thước bulk, span payload và giới hạn `http.max_content_length` của backend.

## Kiểm tra tenant và phạm vi truy vấn

Trong môi trường multi-tenant, cùng một Query endpoint có thể áp dụng tenant context qua header hoặc qua gateway/proxy. Nếu dữ liệu được ghi trong tenant A nhưng UI/query đang gửi tenant B, kết quả có thể rỗng dù document tồn tại.

Hãy xác minh:

- Tenant ID được gắn ở ingest path theo quy ước của hệ thống.
- Query gateway gửi đúng tenant context cho request hiện tại.
- Header tenant có đúng tên và giá trị theo cấu hình deployment.
- UI, API client, curl và automation dùng cùng tenant mapping.
- Storage routing/filter áp dụng cùng tenant khi ghi và đọc.
- Không có proxy xóa, ghi đè hoặc tự thêm tenant header sai.

Jaeger v2 có tùy chọn multi-tenancy trong Query extension. Khi bật, tenant header có thể là điều kiện chọn phạm vi request; trong một số endpoint như MCP, tài liệu Jaeger 2.23 nêu `x-tenant` là tên mặc định. Phải kiểm tra đúng endpoint và cấu hình đang dùng; không áp dụng mặc định này cho mọi API hoặc mọi phiên bản nếu chưa xác minh.

Tenant header chỉ chọn tenant, không tự chứng minh người gọi được phép truy cập tenant đó. Gateway/authenticator vẫn phải xác thực người gọi và authorize quyền truy cập. Không dùng header do client tùy ý gửi làm bằng chứng quyền.

### Phân biệt tenant mismatch với index mismatch

Nếu cùng Trace ID tìm thấy khi bỏ tenant filter hoặc qua admin route nhưng không thấy trong tenant user, kiểm tra tenant routing và authorization. Nếu không tìm thấy ở bất kỳ tenant nào, quay lại write, refresh, time và index. Không mở quyền cross-tenant chỉ để kiểm tra một trace trong production; dùng tài khoản vận hành có audit và quyền phù hợp.

## Storage backend khác nhau cần cách điều tra khác nhau

Jaeger hỗ trợ nhiều backend. Elasticsearch và OpenSearch có khái niệm index, alias và refresh; Cassandra là key-value store và có TTL/query semantics khác; các backend thử nghiệm hoặc remote storage có thể có behavior riêng.

| Backend | Khi trace không tìm thấy, ưu tiên kiểm tra |
|---|---|
| Elasticsearch | Write mode, bulk response, refresh interval, index/alias, rollover, ILM, mapping |
| OpenSearch | Write mode tương tự Jaeger Elasticsearch, refresh interval, index/alias, shard health và mapping |
| Cassandra | Write errors, consistency level, TTL, partition/key lookup và service/tag query behavior |
| ClickHouse hoặc remote storage | Connector/exporter errors, schema, query implementation, replication/visibility theo backend |
| In-memory | Process restart, instance routing và giới hạn số trace; dữ liệu không bền vững qua restart |

Không chạy lệnh `_refresh` trên Cassandra hoặc backend không hỗ trợ Elasticsearch/OpenSearch API. Không áp dụng giả định index prefix, mapping hoặc alias cho storage không dùng index.

## Quy trình khoanh vùng theo thứ tự

Thực hiện theo thứ tự để không thay đổi storage trước khi biết dữ liệu dừng ở giai đoạn nào.

1. **Ghi lại Trace ID:** lấy ID từ log/context và xác nhận định dạng đầy đủ.
2. **Thử Trace ID lookup:** gọi `/api/traces/{traceID}` với đúng endpoint, auth và tenant context.
3. **Mở rộng time range:** dùng UTC epoch microseconds; tạm bỏ duration/tags filters.
4. **Kiểm tra ingest path:** xác nhận Collector nhận span và exporter không báo lỗi.
5. **Nếu có Kafka:** kiểm tra producer ACK, consumer lag, partition và Ingester write.
6. **Xác định write mode:** phân biệt async buffer acceptance với sync storage ACK.
7. **Kiểm tra storage visibility:** với Elasticsearch/OpenSearch, đối chiếu refresh interval và chờ chu kỳ refresh bình thường.
8. **Kiểm tra index/alias:** xác nhận index đang nhận dữ liệu nằm trong tập index mà Query đọc.
9. **Kiểm tra retention/mapping:** tìm lỗi bulk item, rejected document, ILM/cleaner và TTL.
10. **Kiểm tra tenant:** xác nhận ingest và Query đang dùng cùng tenant context.
11. **Đối chiếu kết quả:** so sánh Query API, UI, backend diagnostics và canary trace.
12. **Ghi nhận nguyên nhân:** write failure, delay, filter sai, index routing, retention hay tenant mismatch.

## Ví dụ truy vấn và lệnh chẩn đoán

### Gọi Trace ID endpoint

```bash
curl --fail --silent --show-error \
  -H 'Authorization: Bearer <query-token>' \
  -H 'x-tenant: payments' \
  'https://jaeger.example.internal/api/traces/4bf92f3577b34da6a3ce929d0e0e4736'
```

Header `x-tenant` chỉ là ví dụ; chỉ gửi nếu deployment yêu cầu đúng header này. Token là placeholder, không ghi credential thật vào shell history hoặc runbook.

### Search với time range rộng

```bash
curl --get 'https://jaeger.example.internal/api/traces' \
  -H 'Authorization: Bearer <query-token>' \
  -H 'x-tenant: payments' \
  --data-urlencode 'service=checkout-api' \
  --data-urlencode 'start=1735686000000000' \
  --data-urlencode 'end=1735696800000000' \
  --data-urlencode 'limit=50'
```

Ví dụ dùng cửa sổ rộng hơn một giờ để kiểm tra ranh giới thời gian. Thay service, timestamp và tenant theo môi trường. Nếu Query trả kết quả sau khi bỏ operation/tags/duration filter, thêm lại từng điều kiện để tìm filter không khớp.

### Kiểm tra storage indices và refresh

```bash
curl --fail --silent --show-error \
  'https://opensearch.example.internal/_cat/indices/jaeger-span-*?v&s=index'

curl --fail --silent --show-error \
  'https://opensearch.example.internal/_cat/aliases/jaeger-span*?v'

curl --fail --silent --show-error \
  'https://opensearch.example.internal/jaeger-span-*/_settings?filter_path=*.settings.index.refresh_interval'
```

Các lệnh chỉ dành cho Elasticsearch/OpenSearch và cần quyền phù hợp. Trong production, dùng endpoint nội bộ, TLS và credential từ secret manager; không bật public access để tiện chẩn đoán.

### Kiểm tra log của Jaeger components

Tìm các dấu hiệu:

- OTLP receiver rejected/refused request.
- Exporter retry, queue full hoặc send failure.
- Kafka producer error, consumer lag hoặc Ingester offset stall.
- Elasticsearch/OpenSearch bulk item rejection, mapping conflict, 429, 413 hoặc unavailable shard.
- Index rollover/ILM/cleaner job failure.
- Query error, timeout hoặc tenant/auth rejection.

Ghép log theo thời gian và Trace ID nếu component có log ID. Không bật log toàn bộ payload span trong production vì attributes có thể chứa dữ liệu nhạy cảm và log volume lớn.

## Bảng troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| OTLP trả success nhưng trace chưa Search được | Receiver ACK chưa đồng nghĩa storage write/search visibility | Kiểm tra pipeline, write mode và storage logs |
| Trace xuất hiện sau một khoảng ngắn | Index refresh interval | Chờ refresh bình thường; kiểm tra interval nếu delay vượt dự kiến |
| Browser refresh vẫn không thấy trace | Storage index chưa refresh hoặc query sai điều kiện | Kiểm tra backend refresh, không chỉ reload UI |
| Trace ID lookup thấy nhưng Search không thấy | Service/operation/time/tags/duration filter sai | Bỏ filter rồi thêm lại từng điều kiện |
| Search chỉ thấy một phần span | Span đến muộn, sampler hoặc một service export lỗi | So sánh span tree, service exporters và late arrivals |
| Trace chỉ xuất hiện khi mở time range rộng | Start/end sai đơn vị, timezone hoặc clock skew | Chuyển UTC sang epoch microseconds và kiểm tra NTP |
| Trace không thấy sau Kafka ingest | Ingester chưa consume hoặc storage write chưa hoàn tất | Kiểm tra consumer lag, offset và exporter errors |
| Index mới có document nhưng Jaeger Search rỗng | Read alias chưa bao gồm index hoặc Query dùng prefix khác | Kiểm tra read/write aliases và storage config |
| Trace cũ không tìm được | Retention/ILM/index cleaner đã xóa hoặc loại index khỏi read alias | Kiểm tra retention và archive workflow |
| Một số span bị mất trong bulk | Mapping conflict hoặc poison pill | Đọc per-item bulk errors; sửa mapping hoặc dead-letter theo policy |
| Storage sync ACK thành công nhưng Search rỗng ngay lập tức | Index chưa refresh | Đợi refresh interval hoặc kiểm tra trong staging bằng refresh API |
| Trace không thấy chỉ trong tenant hiện tại | Tenant context khác hoặc header bị thiếu/ghi đè | Kiểm tra tenant header và gateway routing |
| Query trả 401/403 | Auth/tenant policy từ chối request | Kiểm tra identity, scope, tenant allowlist và proxy |
| OpenSearch query chậm sau refresh | Refresh quá thường xuyên tạo nhiều segment hoặc merge pressure | Điều chỉnh interval theo throughput/visibility SLO |
| Cassandra không tìm được theo tag | Khả năng Search khác với Elasticsearch/OpenSearch | Kiểm tra backend-specific indexing và query semantics |

## Thực hành có hướng dẫn

### Bài 1: phân biệt write ACK và search visibility

1. Dùng môi trường Jaeger test với Elasticsearch hoặc OpenSearch.
2. Gửi một trace canary và lưu Trace ID.
3. Ghi lại phản hồi OTLP và storage write mode.
4. Gọi Trace ID lookup ngay sau khi gửi, rồi thử lại sau một chu kỳ refresh.
5. So sánh kết quả với index refresh interval.
6. Thử sync và async mode trong môi trường lab nếu cấu hình cho phép; quan sát sự khác biệt của ACK và lỗi bulk.

### Bài 2: kiểm tra time range

1. Chọn timestamp UTC đã biết.
2. Chuyển sang epoch microseconds.
3. Search với khoảng thời gian hẹp.
4. Thử lại bằng milliseconds trong lab để thấy kết quả sai.
5. Mở rộng cửa sổ và kiểm tra service/operation filters.

### Bài 3: kiểm tra alias và retention

1. Liệt kê span indices và aliases.
2. Xác định write alias và read alias.
3. Kiểm tra index chứa dữ liệu canary có nằm trong read alias.
4. Xem rollover/ILM/index cleaner schedule.
5. Trong staging, mô phỏng read alias thiếu index rồi khôi phục alias đúng.

### Bài 4: kiểm tra tenant context

1. Gửi trace canary trong tenant test A.
2. Query bằng tenant A và ghi lại kết quả.
3. Query bằng tenant B hoặc thiếu header trong môi trường test.
4. Xác nhận gateway/auth policy từ chối hoặc trả phạm vi dữ liệu đúng theo thiết kế.
5. Kiểm tra proxy không ghi đè tenant header.

### Bài 5: xử lý mapping rejection

1. Trong staging, tạo một attribute có kiểu không nhất quán giữa các span.
2. Quan sát bulk item rejection và Jaeger storage logs.
3. Kiểm tra behavior của sync mode và `poison_pill_handling`.
4. Sửa schema/mapping hoặc chuyển lỗi vào dead-letter pipeline theo policy.
5. Xác nhận span hợp lệ được ghi và tìm lại trong Jaeger.

**Kết quả mong đợi:** xác định được dữ liệu dừng ở giai đoạn write, refresh, time filter, index routing, retention hay tenant scope; có thể tái hiện và khắc phục trong môi trường phù hợp.

## Checklist trước khi đóng incident

- [ ] Đã lưu Trace ID đầy đủ và timestamp của request.
- [ ] Đã xác định backend storage cùng phiên bản/cấu hình.
- [ ] Đã phân biệt SDK/receiver ACK, storage write ACK và Search visibility.
- [ ] Đã kiểm tra Kafka lag nếu kiến trúc dùng Kafka.
- [ ] Đã thử Trace ID lookup trước khi thay đổi nhiều Search filters.
- [ ] `start`/`end` dùng UTC Unix epoch microseconds.
- [ ] Đã kiểm tra clock synchronization và late span delay.
- [ ] Đã kiểm tra refresh interval trên Elasticsearch/OpenSearch nếu phù hợp.
- [ ] Đã kiểm tra write mode `async`/`sync` và bulk errors.
- [ ] Read alias bao gồm index đang nhận dữ liệu.
- [ ] Rollover, ILM, index cleaner và retention không loại dữ liệu cần tìm.
- [ ] Mapping conflicts, poison pills và HTTP 413 đã được xem xét.
- [ ] Query dùng đúng tenant context và quyền truy cập.
- [ ] Không dùng tenant header như bằng chứng xác thực người gọi.
- [ ] Không chạy refresh cưỡng bức liên tục trên production.
- [ ] Đã xác nhận trace canary có thể truy vấn lại và ghi nhận thời gian visibility.
- [ ] Đã cập nhật runbook/alert nếu visibility delay hoặc index routing sai là lỗi lặp lại.

## Nguyên tắc ghi nhớ

“Đã ghi” và “đã tìm thấy” là hai trạng thái khác nhau. Trước hết xác minh Trace ID và đường ingest; sau đó kiểm tra write acknowledgement, refresh visibility, time range, index/alias, retention và tenant context. Với Elasticsearch/OpenSearch, Jaeger có thể nhận bulk ACK trước khi index refresh làm document có thể Search; với async mode, pipeline còn có thể trả trước khi bulk write hoàn tất. Query sai microseconds, index mới không nằm trong read alias hoặc tenant header không khớp đều có thể làm dữ liệu trông như biến mất. Chỉ thao tác refresh thủ công trong chẩn đoán có kiểm soát; khắc phục nguyên nhân ở đúng tầng thay vì lặp lại truy vấn hoặc ép refresh liên tục.

## Tài liệu tham khảo

- [Jaeger v2 Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) — write modes, durability so với searchability, refresh interval, poison pills, index aliases, rollover và retention.
- [Jaeger v2 OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) — OpenSearch support và cách dùng implementation tương tự Elasticsearch.
- [Jaeger v2 Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/) — backend storage, primary/archive và retention.
- [Jaeger v2 Query APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Search API và lấy trace theo Trace ID.
- [Jaeger v2 Securing Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — Query access, multi-tenancy và tenant header.
- [Jaeger FAQ](https://www.jaegertracing.io/docs/2.23/faq/) — khác biệt storage backend và lý do Search có thể không cho kết quả như mong đợi.
- [OpenSearch Refresh Index API](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/) — refresh behavior và khuyến nghị tránh refresh cưỡng bức thường xuyên.
- [OpenSearch Index Settings](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/) — `index.refresh_interval` và shard refresh behavior.
