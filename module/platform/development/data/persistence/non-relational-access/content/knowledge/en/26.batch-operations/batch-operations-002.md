# Chọn kích thước lô theo số bản ghi, số byte và giới hạn dịch vụ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **batch size theo số operation**, **kích thước payload đã serialize theo byte**, **giới hạn của từng dịch vụ/SDK** và **số request đang chạy đồng thời**.
- Xây dựng một bộ chia lô chỉ phát ra batch thỏa cả giới hạn `maxOperations`, `maxRequestBytes`, `maxItemBytes`, thời gian chờ gom lô và ngân sách bộ nhớ.
- Phân biệt **giới hạn cứng**, **ngưỡng cảnh báo cấu hình được** và **kích thước tối ưu theo benchmark**; không nhầm mức tối đa API với mức nên dùng hằng ngày.
- So sánh batching và các nguy cơ riêng của MongoDB, Redis pipelining, Cassandra CQL `BATCH`, Neo4j `UNWIND`, DynamoDB `BatchWriteItem`/`BatchGetItem`, Elasticsearch/OpenSearch Bulk API.
- Viết Java 17 và AWS SDK for Java 2.x để tạo batch, đo byte UTF-8, gửi request, xử lý partial success và retry **đúng subset**.
- Tính toán độ trễ, throughput, memory pressure, retry amplification, chi phí và mức độ phân phối theo partition/shard.
- Thiết kế bounded queue, concurrency cap, backpressure, adaptive batch sizing, idempotency, checkpoint và DLQ cho workload có lỗi.
- Kiểm thử giới hạn sát biên, Unicode, một item quá lớn, mạng timeout, 429, response thiếu và kết quả ghi chưa rõ.

## 1. Một lô 1.000 bản ghi có thể nhỏ, hoặc quá lớn

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập các mô hình NoSQL như MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph), đồng thời cần hiểu chỉ mục, nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi. Chương **Thao tác hàng loạt** giải quyết một câu hỏi cốt lõi: **gửi bao nhiêu thao tác trong một lần gọi SDK là vừa?**

Xét ba workload:

~~~text
Workload A: 1.000 key-value nhỏ, mỗi value 120 byte.
Workload B: 1.000 JSON documents, mỗi document 64 KiB.
Workload C: 10 JSON documents, mỗi document khoảng 1.5 MiB.
~~~

Số bản ghi tương tự nhau không đồng nghĩa số byte, memory, thời gian xử lý, số shard/partition hay read/write capacity tương đương.

| Workload | Số bản ghi | Payload dữ liệu ước tính (chưa gồm giao thức) | Rủi ro |
| --- | ---: | ---: | --- |
| A | 1.000 | Khoảng 117 KiB | Nhiều round trips nếu quá nhỏ |
| B | 1.000 | Khoảng 62,5 MiB | Bulk/HTTP payload lớn, RAM, timeout |
| C | 10 | Khoảng 15 MiB | Ít bản ghi nhưng request vẫn lớn |

Ví dụ tính với `1 KiB = 1.024 byte`, `1 MiB = 1.048.576 byte`; đây là **kích thước phần dữ liệu minh họa**, không phải kích thước thực trên wire. Còn phải tính action metadata, JSON/BSON encoding, headers, escape, base64, compression, object allocations và response.

Nếu chỉ đặt `maxRecords=1000`, workload B có thể gửi request rất lớn; nếu chỉ đặt `maxBytes=5MiB`, DynamoDB `BatchWriteItem` vẫn có thể bị từ chối vì **vượt số operations**. Vì vậy batch phải thỏa **nhiều điều kiện cùng lúc**.

### 1.1. Câu trả lời ngắn

Một batch hợp lệ và đáng dùng phải thỏa:

1. **Không vượt giới hạn số operations/keys của API.**
2. **Không vượt giới hạn byte của request** theo cách provider tính, kể cả overhead.
3. **Không chứa một item vượt giới hạn riêng của item/document.**
4. **Không vượt giới hạn memory/concurrency của tiến trình Java.**
5. **Không khiến latency, throughput hoặc mức độ throttling vượt SLO.**
6. **Không vi phạm thứ tự, transaction, partition hoặc idempotency của nghiệp vụ.**

Một batch có thể **hợp lệ theo API** mà vẫn **quá lớn theo hiệu năng**. Một batch nhỏ có thể **nhanh hơn tổng thể** vì giảm contention, GC, chi phí retry và tail latency.

### 1.2. Sơ đồ quyết định

~~~mermaid
flowchart TB
    A[Nhận operation kế tiếp] --> B{Item hợp lệ và không quá maxItemBytes?}
    B -->|Không| Q[Quarantine / reject item, không chặn vô hạn]
    B -->|Có| C[Đo bytes sau serialize]
    C --> D{Thêm item có vượt count hoặc bytes?}
    D -->|Có| E[Flush batch hiện tại, rồi bắt đầu batch mới]
    D -->|Không| F[Thêm item]
    E --> F
    F --> G{Đủ count/bytes hoặc đến maxWait?}
    G -->|Có| H[Flush qua bounded in-flight queue]
    G -->|Không| I[Đợi item tiếp theo]
    H --> J[Kiểm từng operation outcome và checkpoint]
~~~

Trước khi chạy batcher, phải có **backpressure** để không phát ra hàng trăm batch cùng lúc khi downstream không theo kịp.

## 2. Ngôn ngữ đo lường: bản ghi, byte, request, transaction

### 2.1. Một “record” không nhất thiết là một server operation

| Công việc | Một đơn vị đếm hợp lý |
| --- | --- |
| MongoDB `insertMany` | Một document insert |
| MongoDB `bulkWrite` | Một `WriteModel`, có thể `UpdateOneModel`... |
| Redis pipeline | Một command + reply dự kiến |
| Cassandra `BatchStatement` | Một CQL mutation statement trong batch |
| Neo4j `UNWIND $rows` | Một row input; một query có thể tạo nhiều mutation |
| DynamoDB `BatchWriteItem` | Một `PutRequest` hoặc `DeleteRequest` |
| DynamoDB `BatchGetItem` | Một primary-key lookup |
| Search Bulk | Một `index/create/update/delete` action; không phải một dòng NDJSON |

**Đếm operations theo semantics API**, không đếm số `\n` trong NDJSON hoặc số đối tượng Java lồng nhau.

### 2.2. Các loại kích thước phải phân biệt

| Kích thước | Ví dụ | Dùng vào việc gì? |
| --- | --- | --- |
| Logical source | Số ký tự trong JSON gốc | Ước tính thô, **không đủ** để kiểm limit |
| Encoded item | BSON/document/AttributeValue/JSON của một item | Kiểm `maxItemBytes` |
| Encoded request | Action metadata + item + separator/protocol | Kiểm `maxRequestBytes` |
| Network wire | Encoded body + protocol framing + compression | Đo bandwidth thực |
| Server decoded size | Sau giải nén/parse/index overhead | Có thể chịu giới hạn server riêng |
| Memory footprint | DTO + serializer buffers + request + response | Kiểm heap/buffers và in-flight |

Không có một phép tính byte chung cho mọi SDK. Ví dụ DynamoDB item lưu trữ và request ở dạng **DynamoDB JSON** có kích thước khác nhau; MongoDB gửi BSON, search Bulk dùng NDJSON; Redis dùng RESP.

### 2.3. Java `String.length()` không đo UTF-8 bytes

~~~java
import java.nio.charset.StandardCharsets;

String value = "Bơm nhiệt độ";
int javaCodeUnits = value.length();
int wireBytes = value.getBytes(StandardCharsets.UTF_8).length;
~~~

Hai con số có thể khác nhau. Với emoji, ký tự tiếng Việt và Unicode đa byte, **số UTF-16 code units** không bằng số byte UTF-8; với BSON hoặc giao thức có metadata khác, `getBytes(UTF_8)` của một field vẫn chưa đủ để suy ra toàn bộ request.

### 2.4. Giới hạn cứng, cấu hình và khuyến nghị benchmark

Ba loại giá trị:

- **Hard service limit:** API sẽ từ chối request vượt ngưỡng; ví dụ `BatchWriteItem` có giới hạn số `PutRequest/DeleteRequest`.
- **Configurable warning/failure threshold:** hành vi phụ thuộc cấu hình server; ví dụ Cassandra cảnh báo batch nhiều phân vùng khi quá ngưỡng cấu hình.
- **Operational tuning target:** kích cỡ do **nhóm ứng dụng benchmark** chọn để đạt throughput/latency/error budget. Có thể thấp hơn giới hạn hard hàng chục lần.

Một cấu hình `maxBatch=500` tự chọn **không phải quota của provider**. Ngược lại, `maxWriteBatchSize=100000` do MongoDB công bố **không phải lời khuyên nên luôn gửi 100.000 writes**.

## 3. Công thức ra quyết định và các ràng buộc đồng thời

### 3.1. Số phần tử tối đa chỉ là điều kiện cần

Giả sử một operation `i` sau encode có kích thước `b_i` byte, còn phần khung request có kích thước `H`.

Với batch gồm `n` operations:

\[
B_{\text{request}} = H + \sum_{i=1}^{n} b_i
\]

Điều kiện để gửi:

\[
n \leq N_{\max}, \quad
B_{\text{request}} \leq B_{\max}, \quad
b_i \leq b_{\max} \ \forall i
\]

Ngoài ra có **ngân sách in-flight**:

\[
K \times M_{\text{perBatch}} + M_{\text{queues}} + M_{\text{runtime}}
\leq M_{\text{safeBudget}}
\]

Trong đó `K` là số batch đang gửi đồng thời và `M_perBatch` thường **lớn hơn** `B_request`, vì Java có buffers/objects và còn giữ response.

### 3.2. Không dùng một hằng số “max records” độc lập

Nếu các items có kích thước gần bằng `\(\bar b\)`, ước tính:

\[
N_{\text{safe}} \leq
\min\left(
N_{\max},
\left\lfloor\frac{B_{\max}-H}{\bar b}\right\rfloor
\right)
\]

**Nhưng** đây là ước tính sơ bộ, không thay bộ đo byte thực khi dữ liệu có phân phối lệch. Một outlier có thể gấp hàng trăm lần p50.

Ví dụ:

~~~text
maxRecords = 500
maxRequestBytes = 5 MiB
overhead reserve = 64 KiB
estimated average operation = 40 KiB

Ước lượng:
  floor((5 MiB - 64 KiB) / 40 KiB) = 126 operations

Quyết định:
  min(500, 126) = 126
~~~

Số 126 chỉ đúng nếu `40 KiB` là kích thước byte trên wire dự kiến phù hợp. Batcher production phải **đo từng operation** trước khi thêm vào lô, hoặc có bộ ước lượng bảo thủ được kiểm chứng.

### 3.3. Thêm deadline gom lô

Nếu nguồn chỉ gửi 1 event/giây và `maxRecords=500`, đợi đủ 500 events có thể khiến event đầu **đợi khoảng 500 giây**. Không phù hợp một SLO ingestion 10 giây.

Do đó flush khi xảy ra **bất kỳ** điều kiện:

~~~text
count >= maxRecords
OR encodedBytes >= maxRequestBytes (có headroom)
OR elapsedSinceFirstItem >= maxWait
OR source boundary / shutdown / checkpoint barrier
~~~

Một `maxWait=500 ms` chỉ là ví dụ, phải đo từ **thời điểm phần tử đầu được thêm vào batch**; nếu dùng timer không reset đúng, một batch có thể được giữ quá lâu.

### 3.4. Công thức throughput và latency cơ bản

Gọi:

- `N`: số operations trong batch.
- `T(N)`: thời gian xử lý và nhận phản hồi một batch.
- `K`: số batch in-flight.

Một gần đúng khi có pipeline ổn định:

\[
\text{throughput} \approx \frac{N \cdot K}{T(N)}
\]

Nhưng `T(N)` tăng theo kích thước batch, contention, index/partition load và retries; `K` không thể tăng mãi. Với một nguồn phát chậm, thời gian **chờ gom đủ batch** còn làm tăng end-to-end latency.

### 3.5. Độ trễ đầu hàng (head-of-line blocking)

Một batch chứa 199 records nhỏ và một record 3 MiB. Record lớn có thể:

- Làm serialize/request lâu hơn.
- Bị validation lỗi, yêu cầu split/retry.
- Kéo dài thời gian ACK của 199 records tốt.
- Tiêu tốn response buffer khi gửi đồng thời với batch khác.

Hãy đặt **maxItemBytes** và chính sách oversize riêng, không để một record có vấn đề chặn mãi toàn luồng.

## 4. Giới hạn phải áp cho chính xác loại API

### 4.1. Ma trận đối chiếu

| Nền tảng / API | Giới hạn/tính chất cần nhớ | Không suy diễn thành |
| --- | --- | --- |
| **DynamoDB `BatchWriteItem`** | Tối đa **25 put/delete**, body tối đa **16 MB**, item tối đa **400 KB khi lưu**; không hỗ trợ update | 25 items là batch tối ưu trong mọi workload; một batch atomic |
| **DynamoDB `BatchGetItem`** | Tối đa **100 keys**, response tối đa **16 MB**; có `UnprocessedKeys` | Luôn nhận 100 items trong một response |
| **MongoDB bulk writes** | Server/driver có `maxWriteBatchSize`, mặc định **100.000** trong tài liệu được đối chiếu; driver có thể tự chia | Nên gom 100.000 writes làm một đơn vị vận hành hoặc một transaction |
| **MongoDB BSON document** | Mỗi document tối đa **16 MiB** | Toàn bulk request mặc nhiên chỉ được 16 MiB |
| **Redis pipelining** | Không có quota count chung nên dùng cố định; server buffer replies, tài liệu lấy **10.000 commands** làm ví dụ chia lô | 10.000 là giới hạn hard hay pipeline atomic |
| **Cassandra `BATCH`** | Không dùng như tối ưu bulk throughput đa phân vùng; ngưỡng warn/fail đa phân vùng có cấu hình | `BATCH` tương đương transaction SQL hoặc batch càng lớn càng nhanh |
| **Neo4j `UNWIND`** | Batch rows qua parameter và transaction, chọn theo memory/locks/query cost | Có quota 1.000 rows cố định cho mọi Cypher |
| **Elasticsearch Bulk** | NDJSON, HTTP request max theo cấu hình; Elasticsearch mặc định `http.max_content_length=100mb` trong tài liệu | Nên gửi các bulk 100 MB |

Nguồn chính thức: [DynamoDB BatchWriteItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html), [BatchGetItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html), [MongoDB limits](https://www.mongodb.com/docs/manual/reference/limits/), [MongoDB BSON](https://www.mongodb.com/docs/manual/core/document/), [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Cassandra config](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html), [Elasticsearch networking settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings).

**Giới hạn phụ thuộc phiên bản, deployment, proxy/gateway và cấu hình.** Bảng là điểm xuất phát để kiểm tra, không thay thế contract hiện hành trong môi trường production.

### 4.2. Giới hạn của SDK có thể thấp hơn hoặc khác server

Một SDK có thể:

- Tự chia 250.000 MongoDB operations thành nhiều server batches.
- Giới hạn số thao tác/byte ở helper `BulkIngester`.
- Có retry tự động khiến một call ứng dụng tạo nhiều network attempts.
- Có connection pool và pending request queue riêng.
- Serialize payload thành kiểu JSON/RESP/BSON khác cách ứng dụng đo.

**Client-side max count** là một guardrail; **server hard limit** là lớp khác. Không nên đưa mọi limit về một cấu hình `batch.size=1000`.

### 4.3. Giới hạn riêng của item không biến mất khi chia lô

Ví dụ một document MongoDB lớn hơn giới hạn BSON; chia 1.000 documents thành 10 batches **không chữa được** document quá lớn. Tương tự, một item DynamoDB vượt giới hạn kích thước item thì gửi đơn lẻ vẫn có thể bị từ chối.

Cần có đường:

~~~text
one item > provider item limit
  -> reject / quarantine with reason
  -> sửa schema, object storage reference hoặc mô hình dữ liệu
  -> không retry vô hạn trong batch nhỏ hơn
~~~

### 4.4. Compression không phải cửa thoát mọi giới hạn

Một payload HTTP 120 MiB có thể nén còn 10 MiB, nhưng server có thể kiểm `max_content_length` **sau giải nén**. MongoDB/DynamoDB cũng có quy tắc tính kích thước không nhất thiết theo `Content-Length` nén.

Phải xác định limit tính theo **uncompressed request body, serialized item, decoded document** hay buffer riêng; không lấy `gzipBytes` thay cho limit bất kỳ.

## 5. Chiến lược chọn kích thước: ít item, nhiều byte và dữ liệu lệch

### 5.1. Chọn `maxCount` từ API và use case

Ví dụ:

~~~text
DynamoDB BatchWriteItem:
  hardMaxOperations = 25
  operationalTarget = 20
~~~

Một target 20 có thể để dư biên và thuận tiện monitoring; nó **không** phải khuyến nghị AWS. Nếu mỗi item chỉ vài trăm bytes và throughput đều, có thể benchmark target gần hard limit; nếu các items lớn hoặc WCU/hot key cao, có thể giảm.

### 5.2. Chọn `maxBytes` từ body thực

Ví dụ search Bulk:

~~~text
maxRequestBytes = 5 MiB
maxOperations = 500
maxSingleOperationBytes = 1 MiB
maxWait = 1 second
~~~

Đây là **cấu hình khởi điểm để benchmark**, không phải giới hạn chính thức của Elasticsearch/OpenSearch. Tài liệu Elastic khuyến nghị benchmark bằng cách tăng dần số documents và tránh request quá lớn gây memory pressure; ngay cả khi HTTP cho phép 100 MB, request thực tế thường nên **nhỏ hơn đáng kể**, tùy dữ liệu và cluster.

### 5.3. Lượng overhead không cố định

Ví dụ Bulk NDJSON:

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"tenantId":"shop-a","name":"Bơm công nghiệp"}
~~~

Một `index` action có:

1. Action metadata line.
2. Source JSON line.
3. Hai newline bắt buộc.
4. Có thể thêm routing/version/conditional metadata.

Một `delete` chỉ có metadata line. Do đó **trung bình bytes/operation thay đổi theo action mix**, không chỉ kích thước document.

### 5.4. P50 không thể bảo vệ P99

Giả sử:

~~~text
p50 item = 2 KiB
p95 item = 32 KiB
p99 item = 350 KiB
max item = 1.2 MiB
~~~

Nếu lấy `maxCount = 5MiB / 2KiB`, được khoảng 2.560 items; nhưng một batch chứa nhiều outliers sẽ vượt max request bytes.

Hướng đúng:

- Dùng percentile để **dự đoán/đặt batch khởi điểm**.
- Dùng actual serialized bytes để **kiểm cứng khi thêm từng operation**.
- Có `maxItemBytes` và dòng lỗi oversize.
- Theo dõi `batchPayloadBytes` và `batchOperations` để điều chỉnh.

### 5.5. Kích thước tối ưu phụ thuộc cả chi phí retry

Một batch lớn:

- Giảm round trips.
- Tăng bytes/ack latency.
- Tăng memory in-flight.
- Khi whole-request outcome unknown, phạm vi cần đối soát lớn hơn.
- Có thể tạo **retry subset lớn** khi provider quá tải.

Một batch nhỏ:

- Tăng overhead request.
- Dễ cô lập lỗi và giới hạn latency.
- Có thể làm throughput thấp nếu network RTT chiếm chủ đạo.

Tìm **điểm cân bằng** qua benchmark và đo p95/p99, không lấy lớn nhất làm mặc định.

## 6. Benchmark có phương pháp, không đo một giá trị duy nhất

### 6.1. Bộ dữ liệu phải đại diện

Tạo workload có:

- Phân phối item sizes (p50/p95/p99/outliers).
- Tỷ lệ insert/update/delete/lookup giống production.
- Phân phối khóa giữa partitions/shards, có **hot key**.
- JSON fields, nested arrays, embeddings và Unicode như thật.
- Tỷ lệ lỗi mapping, duplicate, delete-missing và concurrency thực tế.
- Source rate đều, rate burst và giai đoạn idle.

Nếu chỉ thử 1.000 items đều 1 KB trên một key nóng, kết quả không ngoại suy được sang 10 triệu documents 20 KB phân tán hoặc Graph traversal.

### 6.2. Chạy ma trận theo count và bytes

Ví dụ hai trục:

| `maxOperations` | `maxRequestBytes` | In-flight |
| ---: | ---: | ---: |
| 50 | 1 MiB | 1 |
| 100 | 2 MiB | 1 |
| 200 | 4 MiB | 2 |
| 400 | 8 MiB | 2 |
| 800 | 8 MiB | 4 |

Những hàng trên là **trường hợp thử nghiệm**, chỉ chọn nếu không vượt **hard limits của API cụ thể**. Tuyệt đối không dùng hàng `maxOperations=800` cho `BatchWriteItem` DynamoDB, vốn có hard limit 25 operations.

### 6.3. Đo chỉ số nào?

| Chỉ số | Ý nghĩa |
| --- | --- |
| `ops_per_second` | Throughput thành công thực, không chỉ đã gửi |
| `bytes_per_second` | Bandwidth payload/broker/store |
| p50/p95/p99 end-to-end latency | Bao gồm thời gian chờ gom lô và retry |
| p50/p95/p99 request latency | Thời gian riêng của SDK/network |
| `batch_size_count/bytes` | Phân phối count/bytes thực mỗi batch |
| `flush_reason` | Count/bytes/maxWait/shutdown/checkpoint |
| `inflight_batches` | Áp lực đồng thời |
| Memory/heap/GC time | Memory amplification của encode/response |
| 429/5xx/timeout rate | Quá tải và lỗi tạm thời |
| `partial_failure_ratio` | Tỷ lệ lỗi từng item |
| retries and DLQ | Lượng work bị phát lại và phải sửa |
| source backlog / freshness lag | Độ trễ pipeline |
| cost per million successful operations | Hiệu quả kinh tế |

Không lấy số operations **được submit** chia thời gian rồi báo throughput thành công nếu một phần batch trả lỗi hoặc retry sau đó.

### 6.4. Tìm plateau và giới hạn vận hành

Với search indexing, một cách thử:

~~~text
50 ops -> 100 -> 200 -> 400 -> ...
Giữ bytes cap và concurrency có cận.
~~~

Khi throughput tăng không đáng kể, nhưng p99 latency/heap/429 tăng, nên **dừng tăng batch size**. Nếu hai cấu hình gần nhau về throughput, ưu tiên cấu hình nhỏ hơn nếu nó giảm memory, tail latency và rủi ro retry.

### 6.5. Không benchmark bằng cách phá tải production

Chạy ở môi trường được cấp phép, có quota/budget rõ và workload đại diện. Nếu phải chạy canary production, cần rate limit/kill switch và đo ảnh hưởng đến traffic chính. Không Scan/reindex toàn bộ dữ liệu nguồn hay delete collections để reset test khi chưa có quyền.

## 7. Lựa chọn batch theo memory và concurrency

### 7.1. Tính upper bound sơ bộ

Một giới hạn vận hành:

~~~text
Safe Java memory for in-flight batch buffers = 256 MiB
Max encoded bytes per batch = 8 MiB
Estimated memory multiplier per batch = 3x

Estimated in-flight memory per batch = 24 MiB
Safe concurrent batches by buffer budget = floor(256/24) = 10
~~~

Nhưng 10 chỉ là **upper bound lý thuyết**, chưa trừ buffers của SDK, threads, responses, retry queue, GC và phần heap khác. Hãy chọn thấp hơn và đo với profiling; **memory multiplier 3x** là giả định thử nghiệm, không phải hằng số Java.

### 7.2. Chỗ chiếm bộ nhớ không chỉ ở request body

~~~text
Queue<DTO> in application
  -> serialized bytes
  -> SDK model objects
  -> HTTP client outbound buffers
  -> provider response (per-item statuses)
  -> retry envelopes
~~~

Nếu giữ cả năm bản copy của một batch 8 MiB, mức dùng heap và direct memory có thể lớn hơn 8 MiB nhiều lần.

### 7.3. Bounded queue + backpressure

~~~mermaid
flowchart LR
    S[Kafka / Outbox / API source] --> I[Bounded intake queue]
    I --> B[Batcher count + byte + maxWait]
    B --> G[Semaphore in-flight slots]
    G --> D[(NoSQL service)]
    D --> O[Per-item outcomes]
    O --> R[Durable retry queue]
    O --> Q[DLQ / quarantine]
    O --> C[Source checkpoint]
~~~

Khi hết slots hoặc queue đầy, **tạm giảm nhận nguồn** hay áp flow control, không spawn futures vô hạn. Với dữ liệu đã durable trong Kafka/outbox, nên dùng source retention/replay thay vì giữ mọi payload trong RAM.

### 7.4. Adaptive batch size: thay đổi có kiểm soát

Một policy gợi ý:

~~~text
Nếu p95 latency thấp, 429≈0, backlog đang cao:
  tăng maxOperations một bước nhỏ (không vượt hard limit)

Nếu 429/timeout/memory pressure tăng:
  giảm in-flight và/hoặc maxBytes, tăng backoff

Nếu low traffic:
  flush sớm theo maxWait để đạt freshness SLO
~~~

Tránh thay cả `maxOps`, `maxBytes`, concurrency và timeout cùng lúc rồi không biết nguyên nhân. Chọn một controller ổn định, có min/max/hysteresis, theo dõi metric, rollback nhanh; không tăng batch chỉ vì p50 tốt trong khi p99 xấu.

## 8. MongoDB: bulkWrite, ordered/unordered và driver splitting

### 8.1. `bulkWrite` không đồng nghĩa transaction toàn lô

MongoDB Java Sync Driver có:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.WriteModel;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.List;

void writeBatch(MongoCollection<Document> collection) {
    List<WriteModel<Document>> commands = List.of(
        new InsertOneModel<>(new Document("_id", "p-01")
                .append("name", "Bơm")),
        new UpdateOneModel<>(
                Filters.eq("_id", "p-02"),
                Updates.set("status", "ACTIVE")));

    collection.bulkWrite(
            commands,
            new BulkWriteOptions().ordered(false));
}
~~~

`bulkWrite` gộp nhiều write operations; mặc định **không** biến toàn batch thành một ACID transaction. `ordered(true)` (mặc định) có thể dừng xử lý operations sau lỗi; `ordered(false)` cho phép hệ tiếp tục operations khác, có thể thực thi/reorder tùy khả năng driver/server/sharding.

Nếu yêu cầu transaction đa document, phải dùng **MongoDB session/transaction** với giới hạn tài nguyên/lifecycle riêng; đừng chọn ordered bulk và gọi nó là transaction.

### 8.2. Tài liệu công bố trần `maxWriteBatchSize`, không phải target

MongoDB hiện tài liệu hóa `maxWriteBatchSize` mặc định **100.000** và driver có thể chia một danh sách lớn thành các server batches. Nhưng:

- Giới hạn 16 MiB của **một BSON document** là một ràng buộc khác.
- Driver/server còn có giới hạn message và encoded protocol.
- Một `bulkWrite` gồm 50.000 writes có thể gây heap, locks, retry recovery và tail latency lớn dù được tự chia thành nhiều sub-batches.
- Ordered/unordered ảnh hưởng kết quả khi có lỗi; cần đọc các write errors và indexes phù hợp.

**Ứng dụng vẫn nên chia một batch vận hành vừa phải** theo encoded bytes, operations và deadline, không ủy hết quản lý backlog cho driver.

### 8.3. Chú ý `MongoBulkWriteException`

~~~java
import com.mongodb.MongoBulkWriteException;

try {
    collection.bulkWrite(commands,
            new BulkWriteOptions().ordered(false));
} catch (MongoBulkWriteException ex) {
    ex.getWriteErrors().forEach(error -> {
        int operationIndex = error.getIndex();
        // Map operationIndex về original WriteModel/eventId.
        // Không coi cả batch thất bại.
    });
    // Còn cần xem write concern error và các thao tác
    // chưa thực hiện/không rõ kết quả theo contract.
}
~~~

Không chỉ dùng `getWriteErrors().size()` rồi suy tất cả operations khác đã durable. `writeConcern`/network failure và retries có contract riêng. Nếu ordered bulk dừng khi lỗi đầu, operations phía sau có thể **chưa chạy**; không tự coi chúng là success.

### 8.4. Batch theo khóa nóng, shard và transaction duration

Nếu nhiều writes cùng `_id` hoặc một shard key nóng, batch lớn có thể gây contention. Nếu batch gồm nhiều aggregate có thứ tự, `ordered(false)` có thể làm mất yêu cầu business ordering; cần per-key version guard/partitioned worker thay vì hy vọng thứ tự list Java được giữ.

### 8.5. Mẫu xử lý oversize

Document vượt BSON document limit phải được sửa schema, tách blob ra GridFS/object storage hoặc lưu metadata/reference phù hợp. **Không** khắc phục bằng việc chỉ hạ số documents mỗi batch còn 1.

## 9. Redis: pipeline giảm round trips nhưng phải giới hạn reply buffers

### 9.1. Pipeline là tối ưu giao tiếp, không tự thành transaction

Redis pipelining gửi nhiều commands mà không chờ reply từng command, sau đó nhận kết quả:

~~~text
Không pipeline:
  SET key1 -> wait ACK
  SET key2 -> wait ACK
  SET key3 -> wait ACK

Pipeline:
  SET key1
  SET key2
  SET key3
  <- read replies
~~~

Điều này giúp giảm tác động của network round-trip latency. Nhưng **pipelining không tự atomic**: command khác có thể được xen vào theo semantics của server/connection, và có thể có command thành công, command khác lỗi. Cần kiểm từng reply.

Muốn một nhóm thao tác Redis có semantics `MULTI/EXEC` hoặc Lua script, phải dùng cơ chế tương ứng; **đừng xem pipeline tự động tương đương `MULTI`**.

### 9.2. Vì sao pipeline quá dài gây tăng RAM?

Redis cần buffer replies đang chờ client đọc. Với hàng trăm nghìn GET returning large values, không chỉ commands mà cả responses có thể chiếm memory đáng kể.

Tài liệu Redis lấy ví dụ **chia lô khoảng 10.000 commands**, đọc replies rồi gửi lô tiếp theo để hạn chế response buffer. Con số này là **ví dụ hướng dẫn**, không phải hard limit áp dụng cho mọi workload; GET value 1 MiB và SET key nhỏ không tương đương nhau.

### 9.3. Lettuce async pipeline minh họa

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

void sendCommands(
        StatefulRedisConnection<String, String> connection,
        List<String> keys) throws Exception {

    RedisAsyncCommands<String, String> async = connection.async();
    List<RedisFuture<String>> replies = new ArrayList<>();

    // Chỉ làm với connection dành riêng cho batch này.
    connection.setAutoFlushCommands(false);
    try {
        for (String key : keys) {
            replies.add(async.set(key, "ACTIVE"));
        }
        connection.flushCommands();

        // Phải kiểm tra từng reply và xử lý timeout.
        for (RedisFuture<String> reply : replies) {
            String status = reply.get(2, TimeUnit.SECONDS);
            if (!"OK".equals(status)) {
                throw new IllegalStateException(
                    "Redis command did not return OK");
            }
        }
    } finally {
        // Khôi phục chế độ flush, không để connection bị kẹt.
        connection.setAutoFlushCommands(true);
    }
}
~~~

Ví dụ dùng API Lettuce 6.x kiểu synchronous Java và **giả định `keys` đã được batcher giới hạn** theo count/bytes, có connection riêng không bị dùng đồng thời từ thread khác. `setAutoFlushCommands(false)` tác động ở cấp connection; đừng chỉnh nó trên connection dùng chung các request không liên quan rồi gây “mất” flush.

Nếu timeout sau khi gửi, một số SET có thể đã thực hiện. Dùng deterministic SET cho cache khác với `INCR`/`LPUSH` có thể tạo hiệu ứng lặp; retry cần xét semantics từng command.

### 9.4. Redis Cluster và khóa phân tán

Với Redis Cluster, keys có thể thuộc các hash slots/nodes khác nhau. Client có thể định tuyến/pipeline theo node tùy API, nhưng:

- Không mặc định mọi command trong pipeline nằm cùng một atomic boundary.
- Các thao tác đa key `MGET`, `MSET`, `EVAL` hoặc `MULTI` có ràng buộc slot/cross-slot theo hệ đang dùng.
- Không dùng key hash tag tùy tiện để dồn mọi tenant vào một hot slot.
- Phải đo response bytes và memory riêng cho GET lớn.

### 9.5. Giới hạn theo reply bytes, không chỉ command count

Một pipeline 500 `GET` có thể tạo phản hồi lớn hơn pipeline 5.000 `SET`:

~~~text
500 GET x 128 KiB value ~ 62.5 MiB data replies.
5.000 SET x "OK" reply ~ rất nhỏ so với trường hợp trên.
~~~

Giữ đồng thời ba ngưỡng: **maxCommands, maxExpectedReplyBytes, maxInFlight/timeout**. Với cache read, cân nhắc `MGET` khi phù hợp key distribution và giới hạn payload; không gom tất cả keys toàn hệ vào một request.

## 10. Cassandra: `BATCH` có ý nghĩa về mutation, không phải bulk throughput mặc định

### 10.1. BATCH nhiều phân vùng có thể tệ hơn các writes thường

Ví dụ không nên làm chỉ vì “ít network calls hơn”:

~~~cql
BEGIN BATCH
  INSERT INTO telemetry_by_device_day
    (tenant_id, device_id, day, ts, value)
    VALUES ('a', 'pump-01', '2026-11-29', 100, 43.0);
  INSERT INTO telemetry_by_device_day
    (tenant_id, device_id, day, ts, value)
    VALUES ('a', 'pump-02', '2026-11-29', 100, 44.0);
  INSERT INTO telemetry_by_device_day
    (tenant_id, device_id, day, ts, value)
    VALUES ('b', 'pump-90', '2026-11-29', 100, 45.0);
APPLY BATCH;
~~~

Đây là ví dụ schema/giá trị CQL minh họa; kiểu `day`, `ts` cần khớp table thật. Ba rows thuộc nhiều partition keys, nên logged batch có thể tạo thêm **batchlog/coordinator work**. Cassandra BATCH không được thiết kế làm công cụ tăng throughput đa partition như JDBC batch.

### 10.2. Single-partition và multi-partition khác nhau

| Cách viết | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Nhiều mutations cùng partition | Có thể cần atomicity trong partition/use case | Partition rộng, payload/locks/tombstones |
| Logged batch nhiều partitions | Khi cần cùng nhóm mutation được batchlog bảo vệ theo semantics | Coordinator/batchlog overhead; không phải full isolation SQL |
| Unlogged batch nhiều partitions | Rất thận trọng; không bảo đảm cùng kiểu atomicity | Partial application sau failure |
| Counter batch | Chỉ cho use case counter theo contract | Counter updates không idempotent, retry có thể cộng lại |
| Nhiều async prepared statements | Workload độc lập nhiều partition | Cần in-flight cap, backpressure và error handling |

Đừng lấy chữ **BATCH** trong Cassandra để suy “all-or-nothing SQL transaction cho nhiều query đọc/ghi tùy ý”. Cassandra CQL BATCH chỉ hỗ trợ các mutation statement theo quy tắc, có isolation giới hạn và có đặc tính thứ tự/timestamp khác SQL.

### 10.3. Ngưỡng warning không phải batch size mục tiêu

Theo cấu hình Cassandra được tài liệu hóa, `batch_size_warn_threshold` mặc định **5 KiB** và `batch_size_fail_threshold` mặc định **50 KiB** cho **multi-partition batch** ở bản cấu hình tương ứng. Ngưỡng này có thể thay đổi theo version/deployment; còn có cảnh báo unlogged batch trải qua nhiều partitions.

Không suy:

~~~text
50 KiB là hard quota chung cho mọi Cassandra batch.
~~~

Hãy kiểm cấu hình cluster thực và hiểu ngưỡng phụ thuộc loại batch. Một logged batch lớn nhiều partitions vẫn có thể gây vấn đề dù bạn tăng fail threshold lên; tăng ngưỡng chỉ dời điểm cảnh báo/từ chối, **không làm giảm coordinator cost**.

### 10.4. Java Driver 4 — batch cùng partition

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

record Reading(
        Instant timestamp,
        double temperatureC) {}

void insertSamePartition(
        CqlSession session, String tenantId, String deviceId,
        LocalDate day, List<Reading> readings) {

    PreparedStatement prepared = session.prepare("""
        INSERT INTO telemetry_by_device_day
        (tenant_id, device_id, day, ts, temperature_c)
        VALUES (?, ?, ?, ?, ?)
        """);

    var batch = BatchStatement.builder(DefaultBatchType.UNLOGGED);
    for (Reading reading : readings) {
        BoundStatement bound = prepared.bind(
            tenantId, deviceId, day,
            reading.timestamp(), reading.temperatureC());
        batch.addStatement(bound);
    }
    session.execute(batch.build());
}
~~~

Ví dụ minh họa một batch đã được giới hạn trước, **mọi row phải thuộc cùng partition** theo schema `(tenant_id, device_id, day)` giả định; kiểm data model thực và Java Driver/codec `LocalDate` tương ứng. Không coi `UNLOGGED` là lựa chọn tốt mặc định cho nhiều partition hoặc mọi invariant. Với lượng telemetry lớn, cân nhắc nhiều prepared asynchronous writes với bounded concurrency.

### 10.5. Đặc tính timestamp và thứ tự

Cassandra có conflict resolution theo timestamp. Nếu hai mutations cùng column có timestamp bằng nhau, **thứ tự viết statements trong CQL BATCH không tự quy định thứ tự trạng thái cuối** theo trực giác “dòng dưới thắng”. Nếu workflow cần bảo đảm version/order, chọn timestamp/idempotency semantics và mô hình khóa phù hợp, không nhồi mutations vào một BATCH.

### 10.6. Batch đúng partition nhưng quá lớn vẫn nguy hiểm

Ngay cả khi cùng một partition, một batch gồm 100.000 telemetry rows có thể tạo payload, coordinator/replica pressure và p99 latency lớn. Batching không phải lý do để xây **wide partition** vô hạn; time bucketing, clustering key, compaction, TTL và query patterns vẫn là quyết định nền.

## 11. Neo4j: `UNWIND` và transaction theo batches

### 11.1. `UNWIND` gom rows vào một query

Ví dụ tạo/cập nhật một số device:

~~~cypher
UNWIND $rows AS row
MERGE (d:Device {key: row.key})
SET d.status = row.status,
    d.sourceVersion = row.sourceVersion
RETURN count(d) AS processed
~~~

Một query với `UNWIND $rows` giúp tránh một HTTP/Bolt round trip trên mỗi row, nhưng:

- `rows` lớn tốn bộ nhớ client/server, query planner/execution state.
- Một transaction lớn giữ locks và transaction state dài.
- `MERGE` cần unique constraint ở khóa business để tránh duplicates dưới concurrent writes.
- Không tự bảo vệ stale events nếu chỉ `SET sourceVersion` bằng giá trị bất kỳ.
- Một callback managed transaction có thể được **gọi lại** khi lỗi retryable; không đặt email/HTTP side effect trong callback.

### 11.2. Java Driver managed write

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;
import java.util.List;
import java.util.Map;

record DeviceWrite(
        String key, String status, long sourceVersion) {}

long upsertDeviceChunk(
        Driver driver, List<DeviceWrite> records) {
    List<Map<String, Object>> rows = records.stream()
        .map(d -> Map.<String, Object>of(
            "key", d.key(),
            "status", d.status(),
            "sourceVersion", d.sourceVersion()))
        .toList();

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        return session.executeWrite(tx ->
            tx.run("""
                UNWIND $rows AS row
                MERGE (d:Device {key: row.key})
                SET d.status = row.status,
                    d.sourceVersion = row.sourceVersion
                RETURN count(d) AS processed
                """, Values.parameters("rows", rows))
              .single().get("processed").asLong());
    }
}
~~~

Ví dụ **không** bao gồm version guard; chỉ dùng làm mẫu truyền danh sách rows. Khi có concurrent updates cùng device, cần conditional/version-safe flow được kiểm chứng với Neo4j concurrency semantics, và không đưa cùng device v7/v8 vào nhiều in-flight batches không có ordering.

### 11.3. `CALL { ... } IN TRANSACTIONS`: commit từng nhóm

Neo4j có thể chia một lượng lớn input rows thành các **inner transactions**:

~~~cypher
UNWIND $rows AS row
CALL (row) {
    MERGE (d:Device {key: row.key})
    SET d.status = row.status
} IN TRANSACTIONS OF 500 ROWS
~~~

Lưu ý quan trọng:

- Theo Neo4j Cypher hiện đại, `CALL {...} IN TRANSACTIONS` phải chạy trong **implicit/auto-commit transaction**, ví dụ `Session.run(...)`, **không** đặt trong `session.executeWrite(tx -> ...)`.
- Mỗi inner transaction có thể commit riêng. Nếu batch sau lỗi, **các batch đã commit trước không tự rollback**.
- `500 ROWS` là **batch size do ứng dụng chọn**, không phải limit hard; mặc định hiện hành trong tài liệu được đối chiếu có thể là 1.000 rows nếu không chỉ định.
- Khi chạy nhiều inner transactions đồng thời theo khả năng của phiên bản, thứ tự và deadlocks cần kiểm chứng riêng.
- Đừng trả cursor chưa tiêu thụ rồi đóng session; `.consume()`/result lifecycle phải đúng.

Tài liệu: [Neo4j CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/) và [Java Driver implicit transactions](https://neo4j.com/docs/java-manual/current/query-advanced/).

### 11.4. Chọn giữa transaction dài và batches có partial commit

| Thiết kế | Lợi ích | Giới hạn |
| --- | --- | --- |
| Một managed transaction `UNWIND` 200 rows | Một transaction boundary ngắn, code rõ | Retry callback có thể chạy lại toàn khối |
| `CALL ... IN TRANSACTIONS OF 500 ROWS` cho import lớn | Commit từng khối, giảm long-running transaction | Partial commits và cần checkpoint/repair |
| Mỗi row một managed transaction | Dễ cô lập lỗi | Round trips và overhead cao |

Không chọn size chỉ theo “số row”; một row tạo 1 node khác với một row tạo 1.000 relationships hoặc traverse nhiều hops.

## 12. DynamoDB: hai loại Batch API có quota khác nhau

### 12.1. `BatchWriteItem`: count và request bytes

Theo AWS DynamoDB API Reference:

- **Tối đa 25** `PutRequest`/`DeleteRequest` trong một call.
- Tối đa **16 MB request**; representation của item trong DynamoDB JSON có thể lớn hơn kích thước item khi lưu.
- **400 KB mỗi item khi lưu**.
- Không hỗ trợ `UpdateItem` hoặc condition expressions theo từng put/delete.
- Không atomic cho **toàn bộ 25 operations**, dù mỗi put/delete là một thao tác riêng có atomicity.
- Có thể trả `UnprocessedItems`, cần retry **chỉ subset chưa được xử lý**.

Một request chứa nhiều operation đối với **cùng primary key của cùng table** có thể không hợp lệ; đừng ném hai update liên tiếp của cùng item vào cùng BatchWriteItem rồi trông chờ thứ tự ổn định.

### 12.2. AWS SDK for Java 2.x — tạo request

~~~java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

void putTwoOrders(DynamoDbClient dynamo) {
    WriteRequest first = WriteRequest.builder()
        .putRequest(PutRequest.builder().item(Map.of(
            "PK", AttributeValue.builder().s("TENANT#shop-a").build(),
            "SK", AttributeValue.builder().s("ORDER#o-101").build(),
            "status", AttributeValue.builder().s("NEW").build()
        )).build()).build();

    WriteRequest second = WriteRequest.builder()
        .putRequest(PutRequest.builder().item(Map.of(
            "PK", AttributeValue.builder().s("TENANT#shop-a").build(),
            "SK", AttributeValue.builder().s("ORDER#o-102").build(),
            "status", AttributeValue.builder().s("NEW").build()
        )).build()).build();

    BatchWriteItemRequest request = BatchWriteItemRequest.builder()
        .requestItems(Map.of("Orders", List.of(first, second)))
        .build();

    BatchWriteItemResponse response =
            dynamo.batchWriteItem(request);

    if (!response.unprocessedItems().isEmpty()) {
        // Durable handoff, bounded backoff và retry đúng
        // response.unprocessedItems(), không retry toàn batch.
    }
}
~~~

Đoạn này chưa triển khai retry/queue; nó cố ý nêu đúng cơ chế `UnprocessedItems`. Một response HTTP thành công **không chứng minh mọi item đã xử lý**. Phải xét throttling, quota và policy retry của AWS SDK trước khi tạo vòng retry bên ngoài.

### 12.3. `BatchGetItem` không đảm bảo trả đủ 100 keys

Một call có thể yêu cầu tối đa **100 primary keys** và trả tối đa **16 MB**; có thể trả `UnprocessedKeys` vì capacity, response size hoặc giới hạn đọc từng partition, và response items không bảo đảm đúng thứ tự keys đầu vào.

Một ứng dụng phải:

1. Map items theo primary key, không theo vị trí.
2. Phân biệt **không có item** với **key chưa xử lý**.
3. Retry chỉ `UnprocessedKeys` với backoff.
4. Giới hạn overall deadline, page/round count.
5. Chọn consistency mode theo table/index API thực.

Nếu cần `ConditionExpression` cho write hoặc transaction nhiều items theo invariant, `BatchWriteItem` không thay được `TransactWriteItems`/`UpdateItem`. Mỗi API có quota và semantics riêng.

### 12.4. Vì sao 25 items có thể vẫn quá nhiều?

Ví dụ 25 items mỗi item 300 KB khi lưu:

~~~text
25 * 300 KB ~ 7.5 MB dữ liệu item
+ DynamoDB JSON request overhead
+ WCU cho những item write và index updates
~~~

Đây có thể là request hợp lệ theo count, nhưng tiêu thụ capacity cao và có thể gây `UnprocessedItems`. Nếu tất cả cùng partition key nóng, cũng có thể tạo bottleneck. Giảm batch count không làm đổi business hot key, nhưng giúp điều tiết load và giới hạn retry amplification.

### 12.5. Lập kế hoạch theo đúng serializer

Với DynamoDB, `Map<String, AttributeValue>` và body DynamoDB JSON có overhead về tên attributes/types. **Không lấy `String.length()` của giá trị item rồi so với 16 MB request limit**. Dùng API/protocol marshaller phù hợp hoặc estimator được kiểm thử; giữ headroom, và bảo vệ `maxItemBytes` theo **cách tính kích thước item của DynamoDB**.

## 13. Elasticsearch và OpenSearch: Bulk theo NDJSON, bytes và partial errors

### 13.1. Mỗi action đóng góp số dòng khác nhau

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"name":"Bơm","status":"ACTIVE"}
{"delete":{"_index":"products-v3","_id":"shop-a|p-02"}}
~~~

Đoạn trên có **hai operations và ba dòng NDJSON**, với **newline cuối**. Do đó:

~~~text
maxOperations = number of actions
maxBytes = UTF-8 bytes of all action/source lines
           + newlines (and applicable transport overhead)
~~~

Không đếm số JSON lines như số actions. Một batch gồm 500 deletes thường nhỏ hơn batch 500 index documents lớn.

### 13.2. Giới hạn request vs mục tiêu benchmark

Elasticsearch có cấu hình `http.max_content_length` mặc định `100mb` trong tài liệu networking (với giới hạn xét body trước nén), nhưng **100 MB không phải kích thước được khuyên dùng**.

Hướng dẫn Elastic về tối ưu indexing khuyến nghị thử tăng số docs/size cho đến khi throughput đạt plateau và tránh bulk quá lớn gây memory pressure; không có một số `maxOperations` cố định tốt cho mọi cluster.

Ví dụ operational limits để thử:

~~~text
maxOperations = 500
maxRequestBytes = 5 MiB
maxSingleDocumentBytes = 1 MiB
maxWait = 1 second
maxInFlightBulks = 2
~~~

Các số này là **cấu hình mẫu, không phải quota sản phẩm**.

### 13.3. `errors=true` và status từng item

~~~json
{
  "errors": true,
  "items": [
    {"index":{"_id":"p-01","status":201}},
    {"index":{"_id":"p-02","status":400,
       "error":{"type":"mapper_parsing_exception"}}},
    {"index":{"_id":"p-03","status":429,
       "error":{"type":"es_rejected_execution_exception"}}}
  ]
}
~~~

Kết quả có thể là:

- `p-01`: thành công, không retry.
- `p-02`: lỗi mapping, cần sửa payload/schema/DLQ.
- `p-03`: có thể retry subset sau backoff, giảm áp lực.

Một bulk HTTP 200 có thể có `errors=true`. Khi response mất, có thể không biết tài liệu nào đã áp; cần deterministic `_id`, source version, idempotency/reconciliation.

### 13.4. Điều chỉnh count và concurrent workers cùng nhau

Nếu nâng batch từ 500 lên 2.000 operations và đồng thời nâng in-flight từ 2 lên 16, tải có thể tăng **nhiều lần**, 429/GC và indexing pressure cao hơn dù throughput cuối không tăng.

Benchmark **từng trục**, theo dõi response bytes, per-item errors, p99 latency, merge pressure và source-to-search lag. Không retry toàn bulk khi chỉ một phần item lỗi.

### 13.5. `refresh` không thay batch size

Bulk thành công có thể chưa search-visible cho đến refresh. `refresh=true` mỗi batch có thể tạo segment pressure và làm throughput xấu đi; `refresh=wait_for` tăng độ trễ ACK theo điều kiện refresh. Quyết định refresh theo freshness SLO, không dùng nó như cách “sửa” vấn đề chọn lô.

## 14. Một bảng cấu hình thống nhất chỉ có thể chứa những giới hạn chung

### 14.1. Config ở tầng batcher

~~~yaml
batching:
  maxOperations: 500
  maxRequestBytes: 5242880
  maxEncodedOperationBytes: 1048576
  maxWaitMillis: 1000
  maxInFlightBatches: 2
  maxQueuedOperations: 10000
  maxAttempts: 6
~~~

Đây là cấu hình **ví dụ cho một search Bulk worker**, không áp thẳng cho DynamoDB BatchWriteItem hay Cassandra. Khi chạy DynamoDB, cấu hình phải được **validate/clip theo hard API limits**. Khi chạy Redis, thêm `maxExpectedReplyBytes`; khi chạy time-series, cần `maxPoints`, time bucket và duplicate semantics.

### 14.2. Capability/limit adapter phải trả rõ

~~~java
record BatchServiceLimits(
        int maxOperations,
        long maxRequestBytes,
        long maxEncodedOperationBytes,
        boolean partialItemResults,
        boolean atomicAcrossBatch,
        String semanticsVersion) {}
~~~

`maxOperations` trong record chỉ nên được điền bằng **verified hard cap hoặc internal policy** với tên/nguồn rõ. Nếu provider không có hard count cap đã xác minh, đừng lấy 500 tự chọn làm “giới hạn cứng của SDK”; giữ `ServiceCapabilities` và `OperationalPolicy` tách biệt.

### 14.3. Ma trận quyết định theo yêu cầu

| Tình huống | Giới hạn chi phối | Hướng giải |
| --- | --- | --- |
| DynamoDB 26 puts nhỏ | Hard count 25 | Chia 25 + 1 |
| DynamoDB 12 items rất lớn | Request bytes/item size/WCU | Đo đúng API representation; có thể chia nhỏ |
| MongoDB 10.000 docs 5 KB | Driver, serialized bytes, latency | Chia operational batches nhỏ rồi benchmark |
| Redis 1.000 GET values 1 MiB | Reply bytes/memory | Chia nhỏ, streaming/scan pattern phù hợp |
| Cassandra 200 writes nhiều partitions | Coordinator/batchlog/partition semantics | Tránh một CQL logged batch to; async writes bounded |
| Neo4j 1 triệu nodes | Transaction memory/locks | Batches có checkpoint, `CALL ... IN TRANSACTIONS` khi phù hợp |
| Search 500 docs p99 1 MiB | NDJSON bytes/heap/429 | Byte cap và per-item oversize path |

### 14.4. Điều chỉnh theo từng tenant/index

Một tenant tạo 80% traffic có thể dùng hết batcher capacity. Cân nhắc fair queue hoặc token bucket **theo tenant/index/partition workload**:

~~~text
Queue tenant A -> quota/concurrency group A
Queue tenant B -> quota/concurrency group B
Shared max in-flight -> provider global budget
~~~

Không giữ mutex toàn hệ lâu đến mức một tenant hot làm mọi tenant chờ. Nhưng tách queue không tự sửa hot shard/partition key; data modeling vẫn cần thiết.

## 15. Kiểm toán chi phí và các hệ quả theo partition

### 15.1. Số requests ít hơn không tự là chi phí thấp hơn

Một batch lớn có thể giảm network overhead nhưng:

- DynamoDB vẫn tính WCU/RCU theo item/mode/index.
- MongoDB vẫn ghi journal và cập nhật indexes theo data.
- Cassandra có coordinator/batchlog/compaction/replica costs.
- Redis server vẫn thực thi từng command và buffer replies.
- Neo4j vẫn giữ locks/query execution state.
- Elasticsearch vẫn cần index segments, refresh/merge và replicas.

Do đó bài toán tối ưu là **giá trên operation thành công với latency/reliability SLO**, không chỉ giá per HTTP request.

### 15.2. Chunking không sửa một partition key nóng

~~~text
1.000.000 writes -> cùng DynamoDB partition key / Redis hot key
~~~

Chia thành 2.000 requests x 500 vẫn đưa tổng tải tới **cùng hot key**, thậm chí API hard limit có thể thấp hơn 500. Cần xét key distribution, bucket/shard, throughput allocation, batching theo partition và data access patterns.

### 15.3. Cùng byte budget, độ phức tạp thao tác khác nhau

Một Neo4j row tạo một node nhỏ khác với một row traverse hàng trăm relationships rồi tạo nhiều cạnh. Một Cassandra write vào partition nhỏ khác với update trên partition quá rộng. Một document Elasticsearch có nested fields và ingest pipeline script đắt hơn document thuần.

**Byte cap là bảo vệ resource, không phải bộ dự báo CPU chính xác.** Với workload phức tạp, bổ sung heuristic `costUnits` hoặc phân loại operations, không chỉ ấn định byte size.

### 15.4. Quan sát chi phí retry

Ví dụ:

~~~text
Original batch 500 items:
  470 success
  30 throttled

Nếu retry toàn batch:
  500 additional operations issued

Nếu retry đúng subset:
  30 additional operations issued
~~~

Retry cả batch tạo **470 operations thừa**, có thể gây write amplification, conflict và stale overwrite. Khi SDK không cung cấp per-item outcome tin cậy, phải dựa vào idempotency và đối soát, chứ không mặc định “retry cả batch luôn vô hại”.

## 16. Java 17: bộ chia lô theo cả count và UTF-8 bytes

### 16.1. Yêu cầu của bộ chia lô

Ví dụ sau là **NDJSON batcher cho search Bulk**, không phải một batcher chung có thể bê nguyên sang DynamoDB/BSON/RESP.

Contract:

- Input là một operation `index` với event ID, document ID và source object.
- **Mỗi operation được serialize trước khi cộng bytes**.
- Dữ liệu encode gồm metadata line, source line và newline.
- `maxOperations` và `maxRequestBytes` đều phải thỏa.
- Một operation quá `maxEncodedOperationBytes` được **reject riêng**, không tự gửi request oversize.
- Khi thêm operation mới mà batch hiện tại sẽ vượt một giới hạn, **flush batch cũ trước**, rồi thêm operation mới.
- Có method `flush()` cho `maxWait`, shutdown và checkpoint barrier do caller quyết định.
- Sink chỉ được xác nhận xử lý khi có contract success/per-item outcome/durable handoff rõ.
- Không tích lũy danh sách toàn bộ source events trong RAM.

### 16.2. Kiểu dữ liệu và ngưỡng

~~~java
import java.util.List;
import java.util.Map;

record IndexCommand(
        String eventId,
        String trustedIndex,
        String documentId,
        Map<String, Object> source) {}

record BatchLimits(
        int maxOperations,
        long maxRequestBytes,
        long maxEncodedOperationBytes) {

    BatchLimits {
        if (maxOperations < 1
                || maxRequestBytes < 1
                || maxEncodedOperationBytes < 1
                || maxEncodedOperationBytes > maxRequestBytes) {
            throw new IllegalArgumentException(
                    "Invalid limits");
        }
    }
}

record OutboundBatch(
        List<String> eventIds,
        byte[] ndjson) {}

@FunctionalInterface
interface BatchSink {
    void send(OutboundBatch batch) throws Exception;
}
~~~

`trustedIndex` phải xuất phát từ cấu hình/allowlist của server; không nhận một index bất kỳ từ HTTP client. `OutboundBatch` chỉ là payload ở tầng transport, **không xác định transaction semantics của Elasticsearch/OpenSearch**.

### 16.3. Encoder: đo bytes chính xác cho NDJSON body

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayOutputStream;
import java.util.Map;
import java.util.Objects;

final class NdjsonOperationEncoder {
    private final ObjectMapper mapper = new ObjectMapper();

    byte[] encode(IndexCommand operation) throws Exception {
        Objects.requireNonNull(operation);
        if (operation.eventId() == null
                || operation.eventId().isBlank()
                || operation.documentId() == null
                || operation.documentId().isBlank()
                || operation.trustedIndex() == null
                || operation.trustedIndex().isBlank()
                || operation.source() == null) {
            throw new IllegalArgumentException(
                    "Invalid index operation");
        }

        Map<String, Object> action = Map.of(
                "index", Map.of(
                    "_index", operation.trustedIndex(),
                    "_id", operation.documentId()));

        var out = new ByteArrayOutputStream();
        out.writeBytes(mapper.writeValueAsBytes(action));
        out.write('\n');
        out.writeBytes(mapper.writeValueAsBytes(
                operation.source()));
        out.write('\n');
        return out.toByteArray();
    }
}
~~~

`ObjectMapper.writeValueAsBytes` tạo JSON dưới dạng UTF-8 và xử lý escape nội dung; `ByteArrayOutputStream.writeBytes` có trong JDK 11+. **Không** cộng `source.toString().length()` để thay `encode`.

Trong hệ thống thực, nếu sink dùng một serializer khác, byte limit phải được đo theo **serializer thực sự dùng để gửi**. Nếu SDK thêm metadata/routing/version fields, chúng cũng phải được đưa vào phép tính.

### 16.4. Batcher với state nhỏ có cận

~~~java
import java.io.ByteArrayOutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class NdjsonBatcher {
    private final BatchLimits limits;
    private final NdjsonOperationEncoder encoder;
    private final BatchSink sink;

    private final ByteArrayOutputStream body =
            new ByteArrayOutputStream();
    private final List<String> eventIds = new ArrayList<>();

    NdjsonBatcher(
            BatchLimits limits,
            NdjsonOperationEncoder encoder,
            BatchSink sink) {
        this.limits = Objects.requireNonNull(limits);
        this.encoder = Objects.requireNonNull(encoder);
        this.sink = Objects.requireNonNull(sink);
    }

    synchronized void add(IndexCommand operation) throws Exception {
        byte[] next = encoder.encode(operation);

        if (next.length > limits.maxEncodedOperationBytes()
                || next.length > limits.maxRequestBytes()) {
            throw new IllegalArgumentException(
                "Single operation exceeds byte limit: "
                + operation.eventId());
        }

        boolean wouldExceedCount =
                eventIds.size() + 1 > limits.maxOperations();
        boolean wouldExceedBytes =
                (long) body.size() + next.length
                    > limits.maxRequestBytes();

        if (!eventIds.isEmpty()
                && (wouldExceedCount || wouldExceedBytes)) {
            flush();
        }

        body.writeBytes(next);
        eventIds.add(operation.eventId());

        if (eventIds.size() == limits.maxOperations()
                || body.size() == limits.maxRequestBytes()) {
            flush();
        }
    }

    synchronized void flush() throws Exception {
        if (eventIds.isEmpty()) {
            return;
        }

        OutboundBatch batch = new OutboundBatch(
                List.copyOf(eventIds),
                body.toByteArray());

        // Nếu sink ném exception, dữ liệu trong batcher vẫn còn
        // để caller có thể xử lý unknown outcome.
        sink.send(batch);
        body.reset();
        eventIds.clear();
    }
}
~~~

**Giới hạn có chủ đích của ví dụ:**

1. `synchronized` bảo đảm state không bị truy cập đồng thời, nhưng `sink.send(...)` **blocking trong lock**. Trong pipeline throughput cao, tách bounded producer queue, batcher thread và async in-flight semaphore; không áp mẫu này trực tiếp trên request threads.
2. `flush()` thành công chỉ có nghĩa **sink đã trả bình thường**. Sink production phải chịu trách nhiệm parse per-item results và durable handoff; nếu chỉ gọi HTTP 200 rồi trả, nó **chưa đạt contract**.
3. Nếu sink timeout sau khi server đã nhận batch, giữ payload rồi gửi lại có thể **phát lại operations**. Phải có stable event IDs, deterministic document IDs và source versions/ordering.
4. Đo NDJSON body chưa tính HTTP headers/TLS/frame. Với Elasticsearch `http.max_content_length`, cần xác định đúng giới hạn body uncompressed; với API khác phải thay encoder.
5. `ByteArrayOutputStream` tăng capacity nội bộ khi append; memory peak có thể lớn hơn body bytes. Cần đặt giới hạn byte đủ an toàn với heap và thử bằng profiler.
6. Đối với maxWait, caller phải gọi `flush()` từ scheduler có kiểm soát; snippet không tự chạy timer.
7. Một event quá lớn bị reject; caller phải chuyển quarantine/DLQ có log an toàn, không bỏ event một cách im lặng.

### 16.5. Điều kiện biên phải chính xác

Ví dụ:

~~~text
maxOperations = 3
maxRequestBytes = 100

operation A = 30 bytes
operation B = 30 bytes
operation C = 45 bytes
operation D = 20 bytes

add A: batch [A] 30
add B: batch [A,B] 60
add C: 60+45 >100 -> flush [A,B], start [C] 45
add D: batch [C,D] 65
shutdown -> flush [C,D]
~~~

Hai batches thỏa count và byte limit; không gửi batch `[A,B,C]` dù count đúng 3, vì vượt bytes.

### 16.6. Vì sao phải có `maxEncodedOperationBytes`?

Một event quá lớn:

~~~text
maxRequestBytes = 5 MiB
maxEncodedOperationBytes = 1 MiB
actual encoded single operation = 9 MiB
~~~

Không có cách chia nào giúp một operation 9 MiB vừa vào request 5 MiB. Đường hợp lệ phải là reject/quarantine hoặc đổi schema/split document ở cấp nghiệp vụ, **không** thử gửi lại một operation y nguyên cho đến khi hết retry budget.

## 17. Java: đo byte theo đúng giao thức, không dùng một encoder cho mọi kho

### 17.1. Interface estimator có phân biệt schema

~~~java
interface SerializedOperationSizer<T> {
    long measure(T operation) throws Exception;
}
~~~

Đây là interface tiện ích, nhưng chỉ đúng nếu implementation hiểu **wire/request format**. Những trường hợp cần adapter riêng:

| Adapter | Cách tính cần xem |
| --- | --- |
| Search Bulk | NDJSON action + source lines + newline, metadata |
| MongoDB | BSON document/write command envelope/driver splitting |
| DynamoDB | DynamoDB JSON representation và stored item size riêng |
| Redis | RESP command bytes, expected reply bytes |
| Cassandra | Encoded CQL values/protocol/partition distribution |
| Neo4j | Bolt parameter values, query rows/transaction work |

Không thể lấy `ObjectMapper.writeValueAsBytes(dto)` làm ước lượng đáng tin cho một DynamoDB item có `AttributeValue` nested hoặc BSON document có binary subtype khác.

### 17.2. Đo actual bytes và estimated bytes riêng

Một pipeline trưởng thành có thể có:

~~~text
estimatedBytesBeforeEnqueue
actualEncodedBytesAtBatching
actualContentLengthAtHttp
responseBytes
memoryBytesInFlight
~~~

Nếu estimatedBytes luôn thấp hơn actual 30%, cần điều chỉnh estimator/headroom. **Server limit phải kiểm bằng đúng byte domain**. Những request encoding có compression/protocol framing có thể tạo nhiều metric khác nhau, không ép chúng bằng nhau.

### 17.3. Không giữ hai bản full dataset để đếm bytes

Sai:

~~~java
List<LargeDocument> all = loadAllMillions();
long totalBytes = all.stream()
    .mapToLong(d -> serialize(d).length)
    .sum();
sendAllInOneBatch(all);
~~~

Cách này có thể tốn RAM khổng lồ và không cho phép backpressure. Thay bằng:

~~~text
Stream/page source records
  -> validate & serialize ONE operation
  -> append to bounded active batch
  -> flush on count/byte/time
  -> backpressure if no in-flight slot
~~~

Khi dùng `Iterable`, JDBC cursor, MongoDB change stream hay Kafka poll, quản lý lifecycle và checkpoint sao cho dữ liệu chưa xử lý không mất khi batcher crash.

### 17.4. Size cap nên có headroom

Ví dụ server max HTTP body 100 MB không có nghĩa đặt `maxRequestBytes=100MB` rồi gửi đến ranh giới. Network client, proxy/gateway, server version và các metadata khác có thể có limits riêng; chọn target thấp hơn được benchmark. Với protocol limit theo **raw request bytes**, headroom phải là chênh lệch có ý nghĩa so với cách tính thực, không phải một `-1024` ngẫu nhiên khi document sizes biến động rất lớn.

## 18. Partial failures, retries và idempotency theo từng lô

### 18.1. Trạng thái ở cấp batch khác cấp item

~~~mermaid
flowchart TB
    A[Batch submitted] --> B{Transport response usable?}
    B -->|Không| U[Whole-batch outcome UNKNOWN]
    B -->|Có| C{Có per-item result?}
    C -->|Có| D[Map exact event IDs to outcomes]
    C -->|Không| E[Inspect API-level success contract]
    D --> S[Success -> mark processed]
    D --> R[Retryable -> durable delayed retry subset]
    D --> P[Permanent -> DLQ/quarantine]
    D --> F[Conflict -> version/fingerprint reconciliation]
    U --> I[Idempotent replay / check source and sink]
~~~

Không coi `request success=true` là đồng nghĩa `n` business operations thành công nếu API có partial response semantics. Cũng không gọi mọi item là failed khi ACK biến mất; một phần có thể đã được áp.

### 18.2. Các trường hợp phân loại

| Outcome | Ví dụ | Hành động |
| --- | --- | --- |
| Đã áp dụng | MongoDB write success, DynamoDB item absent from Unprocessed, search item 2xx | Ghi durable success |
| Chưa xử lý do capacity | DynamoDB `UnprocessedItems`/`UnprocessedKeys` | Retry đúng subset |
| Lỗi dữ liệu | Search 400 mapper parsing, MongoDB invalid document | DLQ/sửa schema/source |
| Xung đột | Duplicate ID, version/CAS conflict | Đối soát, không retry vô điều kiện |
| Tạm thời quá tải | 429/503/throttling | Backoff + jitter, giảm concurrency |
| Không có response đáng tin | Transport timeout sau khi gửi | Unknown outcome và replay-safe reconciliation |
| Per-item result không correlate được | Thiếu item/ID mismatch | Fail closed, không checkpoint success |

### 18.3. Gửi lại toàn batch có thể đổi thứ tự kết quả

~~~text
Batch A: entity e-1 version=7
Batch B: entity e-1 version=8

A timeout, B success, rồi A retry.
~~~

Nếu sink chỉ upsert `_id=e-1`, version 7 có thể ghi đè version 8. **Batching không bảo vệ event order** khi worker có nhiều in-flight requests. Dùng native version guard/conditional write nếu có, per-key ordering và reconciliation.

### 18.4. SDK retries + outer retries

Ví dụ:

~~~text
SDK retries 3 attempts
worker retries 4 attempts
queue redelivery 2 times
~~~

Tổng network attempts có thể nhân lớn nếu không có budget thống nhất. Lập sơ đồ **ai retry ở đâu**, log attempts/elapsed time, áp jitter, max age, deadline và pause nguồn khi overload. Không tách SDK retry khỏi application retry mà không quan sát hậu quả.

### 18.5. `status=404` không phải lúc nào cũng giống nhau

Trong một bulk search:

- `delete` trả 404 có thể được coi desired-state success khi mục tiêu “document không tồn tại”.
- `update` trả 404 có thể chỉ ra event đến trước create hoặc document bị mất.

Trong batch get, key không trả item có thể là **not found**; nhưng `UnprocessedKeys` là **chưa đọc được**, không được cộng vào số `notFound`.

### 18.6. Không dùng retry để chữa oversized item

Nếu kích thước một operation vượt hard limit: retry 100 lần vẫn không làm nhỏ document. Reject/DLQ với safe metadata; sửa schema, split entity, externalize blob hoặc giảm data phù hợp. Với request 413 do **tổng batch** quá lớn, có thể split thành batches nhỏ hơn, nhưng nếu từng item đã quá lớn thì phải xử lý riêng.

## 19. Checkpoint và durable handoff trong luồng batch

### 19.1. Offset chưa được giải quyết không thể bị “nhảy qua”

Ví dụ Kafka partition:

~~~text
offset 100: success
offset 101: permanent mapping error -> DLQ durable OK
offset 102: retryable 429 -> chưa enqueue retry thành công
offset 103: success
~~~

Không commit Kafka offset 104 nếu 102 chưa được xử lý hoặc chưa có **durable handoff** đảm bảo trách nhiệm retry sau crash. Kafka offset commit là mốc **liên tục**, không đánh dấu mỗi offset riêng để broker tự redeliver một lỗ hổng ở giữa.

### 19.2. Đảm bảo một sự kiện không mất khi process chết

Một thứ tự:

1. Nhận event ở nguồn có khả năng replay.
2. Xác định `eventId` và payload hash/version.
3. Tạo batch từ một lượng events có cận.
4. Gửi batch, nhận/đối soát kết quả từng item.
5. Persist success/retry/DLQ state theo policy.
6. **Chỉ sau** durable handling mới advance source checkpoint.

Nếu crash giữa bước 4 và 5, event có thể được giao lại; idempotency là bắt buộc. Nếu crash giữa bước 5 và 6, cũng có thể replay; cần dedup theo event ID/operation ID.

### 19.3. Không chia lô cắt ngang một invariant có transaction

Một business operation có ba writes phải commit cùng nhau ở một database có transaction:

~~~text
Create order header
Reserve inventory
Create audit record
~~~

Nếu tách ba writes thành các batches khác nhau và checkpoint từng phần, có thể phá invariant. Chọn **transaction boundary** theo business trước, rồi tối ưu batching **bên trong** phạm vi được phép. Khi cần nhiều stores, dùng saga/outbox/compensation, không hứa all-or-nothing xuyên MongoDB/Redis/Cassandra/Neo4j.

### 19.4. Backfill vs realtime

Backfill hàng triệu records nên có:

- Checkpoint theo partition/range/segment.
- `maxBatchBytes`, `maxBatchOperations`, concurrency cap.
- Resume không tái ghi stale version.
- Phân luồng/priority để không chiếm hết resource của realtime traffic.
- Sampling/checksum/source version đối soát.
- Đo source-to-sink lag và remaining work.

Không giữ một transaction hoặc một HTTP request mở suốt quá trình backfill; chia chunks nhưng công bố **partial progress** và repair path.

## 20. Mở rộng: chọn batch theo thời gian, khóa và tenant

### 20.1. Kết hợp ba trigger flush

Một batcher thường cần:

~~~text
count threshold: max 500 operations
byte threshold: max 5 MiB actual encoded bytes
time threshold: max 1 second since first operation
~~~

Các giá trị là ví dụ. Ở lưu lượng cao, count/bytes thường chạm trước; khi lưu lượng thấp, maxWait tránh chờ quá lâu. Nếu yêu cầu business latency p99 200 ms, `maxWait=1 second` đã sai ngay cả trước khi xét network.

### 20.2. Grouping theo partition/shard có đánh đổi

Gom theo shard/partition:

- Có thể tăng locality và giúp giảm cross-partition coordinator work.
- Có thể giảm latency khi operation cùng phân vùng phù hợp.
- Nhưng có thể làm một shard/key nóng tắc nghẽn và giảm fairness.
- Việc shuffle/group có thể làm sai thứ tự sự kiện nếu không theo aggregate key.

Không gom theo `tenant` nếu hệ có một tenant rất lớn khiến những tenant nhỏ luôn phải chờ; dùng fairness/quotas và giới hạn từng lane.

### 20.3. Không giữ batch đang mở vì một tenant không đủ lưu lượng

Nếu batcher có một buffer riêng cho mỗi tenant và 10.000 tenants ít traffic, 10.000 buffers/timers có thể tốn memory rất lớn. Cần expiry/eviction, flush sau maxWait, bound số active batches, hoặc batching nhiều tenant khi provider cho phép và security contract không cấm.

### 20.4. Record count và bytes không thay transaction cost

Với Neo4j, batch 100 rows mỗi row tạo 100 relationships khác rất xa batch 100 simple property sets. Với Cassandra, cùng 100 statements nhưng span 100 partitions khác single partition. Với Redis, cùng 100 commands nhưng MGET replies 200 MiB khác SET replies vài bytes.

Có thể thêm `estimatedCostUnits` và routing key để scheduler chọn batch, nhưng luôn giữ **hard byte/count limits** như lớp bảo vệ độc lập.

### 20.5. Batch sớm và batch trễ theo SLO

Nếu API tương tác cần response trong 300 ms, có thể:

- Ghi nguồn authoritative bằng transaction nhanh.
- Durable enqueue sự kiện.
- Trả `202 Accepted` hoặc trạng thái nguồn đã commit theo contract.
- Worker gom events sau, với maxWait/throughput riêng.

Không giữ HTTP request chờ batch đạt 500 items chỉ vì muốn tối ưu chi phí network; tác vụ nền có SLO khác với đường người dùng.

## 21. Kiểm thử bộ chia lô: byte sát biên, Unicode và kết quả thiếu

### 21.1. Tầng kiểm thử

| Tầng | Có thể chứng minh | Không chứng minh được |
| --- | --- | --- |
| Unit test Java | Không vượt count/byte, newline, order, oversize, flush | Server quotas/transport/performance |
| Adapter contract test | Mapping response, subset retry, error categories | Replica/shard pressure thực |
| Provider integration | API limits, SDK serialization, partial error semantics | Throughput ở cluster lớn |
| Load/fault test | p99 latency, memory, 429, retries, source lag, restart | Tất cả failure modes chỉ từ một lần chạy |

Đừng tuyên bố `BatchWriteItem` đã an toàn chỉ vì mock SDK trả `200`. Cần kiểm `UnprocessedItems` thực, 400/429, item limit và các trường hợp nguồn phát lại.

### 21.2. Unit test count threshold

Ví dụ JUnit 5 dùng `IndexCommand`, `NdjsonOperationEncoder`, `NdjsonBatcher` đã định nghĩa ở mục 16:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class NdjsonBatcherTest {
    static IndexCommand cmd(String event, String name) {
        return new IndexCommand(
            event, "products-v3", event,
            Map.of("name", name, "tenantId", "shop-a"));
    }

    @Test
    void flushesAtCountBoundary() throws Exception {
        List<OutboundBatch> sent = new ArrayList<>();
        NdjsonBatcher batcher = new NdjsonBatcher(
            new BatchLimits(2, 100_000, 100_000),
            new NdjsonOperationEncoder(), sent::add);

        batcher.add(cmd("e-1", "Bơm"));
        assertEquals(0, sent.size());

        batcher.add(cmd("e-2", "Van"));
        assertEquals(1, sent.size());
        assertEquals(List.of("e-1", "e-2"),
                sent.get(0).eventIds());

        batcher.add(cmd("e-3", "Motor"));
        batcher.flush();
        assertEquals(2, sent.size());
        assertEquals(List.of("e-3"),
                sent.get(1).eventIds());
    }
}
~~~

Trong ví dụ này `BatchSink` giả `sent::add` chỉ thu batch vào memory để test; nó **không đại diện ACK của nhà cung cấp**. Production phải kiểm per-item results và durable handoff trước khi ghi checkpoint.

### 21.3. Unit test byte threshold

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void flushesBeforeExceedingByteLimit() throws Exception {
    var encoder = new NdjsonOperationEncoder();
    IndexCommand a = cmd("a-1", "Sản phẩm 🌡️");
    IndexCommand b = cmd("b-1", "Bơm nhiệt độ");

    long aBytes = encoder.encode(a).length;
    long bBytes = encoder.encode(b).length;
    long limit = aBytes + bBytes - 1;

    List<OutboundBatch> sent = new ArrayList<>();
    NdjsonBatcher batcher = new NdjsonBatcher(
        new BatchLimits(100, limit, limit),
        encoder, sent::add);

    batcher.add(a);
    batcher.add(b);
    batcher.flush();

    assertEquals(2, sent.size());
    assertEquals(List.of("a-1"), sent.get(0).eventIds());
    assertEquals(List.of("b-1"), sent.get(1).eventIds());
    assertTrue(sent.stream().allMatch(
        batch -> batch.ndjson().length <= limit));
}
~~~

Test này tập trung vào **ràng buộc byte chính xác**: `aBytes + bBytes - 1` là mức vừa đủ cho từng operation đơn lẻ nhưng không cho phép gộp cả hai. Nếu JSON serializer có thay đổi, test vẫn kiểm logic chia lô theo byte thật của encoder.

### 21.4. Unit test oversize operation

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import org.junit.jupiter.api.Test;

@Test
void rejectsOversizeSingleOperation() throws Exception {
    var sent = new ArrayList<OutboundBatch>();
    NdjsonBatcher batcher = new NdjsonBatcher(
        new BatchLimits(50, 1_000_000, 100),
        new NdjsonOperationEncoder(), sent::add);

    assertThrows(IllegalArgumentException.class,
        () -> batcher.add(cmd(
            "event-long",
            "x".repeat(10_000))));

    batcher.flush();
    assertEquals(0, sent.size());
}
~~~

Caller phải ghi một **rejection outcome** bền vững sau exception. Nếu chỉ catch lỗi rồi bỏ qua item, batcher không giúp chống mất dữ liệu.

### 21.5. Unit test lỗi sink và tính an toàn khi retry

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void keepsPayloadWhenSinkFails() throws Exception {
    AtomicInteger calls = new AtomicInteger();
    NdjsonBatcher batcher = new NdjsonBatcher(
        new BatchLimits(10, 100_000, 100_000),
        new NdjsonOperationEncoder(),
        batch -> {
            if (calls.incrementAndGet() == 1) {
                throw new IllegalStateException("transport timeout");
            }
        });

    batcher.add(cmd("event-117", "Bơm"));
    assertThrows(IllegalStateException.class, batcher::flush);

    // Lần flush sau sẽ thử gửi cùng eventId.
    batcher.flush();
    assertEquals(2, calls.get());
}
~~~

Test chứng minh payload chưa bị mất trong **bộ nhớ của batcher** khi sink ném exception. Nó **không** chứng minh process crash an toàn hoặc provider chưa áp ghi lần đầu. Trong production phải có durable queue/source replay và **stable event ID + version-aware write**.

### 21.6. Property-based / fuzz tests nên bổ sung

Sinh ngẫu nhiên:

- 0, 1, N, N+1 operations.
- UTF-8 nhiều byte, emoji, newline, dấu quote và JSON nested.
- Item sát `maxEncodedOperationBytes`, ngay trên threshold.
- Tổng bytes bằng, thấp hơn 1 và cao hơn 1 byte so với `maxRequestBytes`.
- Nhiều deletes (một dòng) xen inserts (hai dòng).
- Sink fail ở batch thứ hai hoặc sau một per-item partial failure.
- Các command cùng `_id` nhưng khác event ID/version.
- Các threads gọi `add`/`flush` gần nhau nếu bản production hỗ trợ concurrency.

Invariant chính:

~~~text
For every emitted batch:
    1 <= operations <= maxOperations
    bytes <= maxRequestBytes
    each included operation <= maxEncodedOperationBytes
    eventIds remain in submitted order

For every valid accepted input:
    included exactly once in successful emissions
    OR retained as unresolved if sink failed

For every oversized input:
    rejected with a durable error path
~~~

Không khẳng định “exactly once effect trong database” chỉ vì mỗi event được xếp vào một emitted batch một lần; transport retry và crash windows cần kiểm riêng.

### 21.7. Integration test hard limits thực tế

Một ma trận ví dụ:

| Hệ | Test |
| --- | --- |
| DynamoDB | 25 vs 26 put requests; response `UnprocessedItems`; 400 KB item boundary; request bytes |
| DynamoDB BatchGet | 100 vs 101 keys; response partial và `UnprocessedKeys` |
| MongoDB | Ordered vs unordered lỗi duplicate; bulk error indexes; driver splitting |
| Redis | Pipeline many SET/GET, reply memory, timeout và autoFlush restoration |
| Cassandra | Cùng partition vs nhiều partitions; warning/failure theo cấu hình; driver timeouts |
| Neo4j | `UNWIND` 100/1.000 rows, locks, managed retry, inner transactions partial commits |
| Elasticsearch | Bulk count/bytes, mapping 400, 429 partial error, timeout và refresh |

Không cố tạo 100 MB request để “test giới hạn” trên production; dùng môi trường cô lập và an toàn, có khả năng dừng workload.

## 22. Bài toán tính kích thước lô với số liệu thực hành

### 22.1. Bài toán A: chọn lô theo count và bytes

Giả sử một search indexer có:

~~~text
maxOperations = 400
maxRequestBytes = 4 MiB = 4.194.304 B
estimated encoded operation size = 12 KiB = 12.288 B
assume request framing already included in 12 KiB/op
~~~

Nếu kích thước đồng đều:

\[
N_{\text{byte bound}} =
\left\lfloor \frac{4194304}{12288} \right\rfloor = 341
\]

Batch nên có **tối đa 341 operations theo ước tính** dù count policy cho 400. Nếu data thực có size skew, batcher cần đo bytes từng operation và có thể flush sớm hơn.

Nếu source chỉ tạo 10 events/giây và `maxWait=1 second`, thông thường batch sẽ được flush khoảng 10 operations (phụ thuộc timing/scheduler), không đợi đủ 341.

### 22.2. Bài toán B: một outlier làm đổi batch

~~~text
maxBytes=1 MiB
Operation A=300 KiB
Operation B=300 KiB
Operation C=500 KiB
Operation D=100 KiB
~~~

Theo thứ tự:

~~~text
Batch 1: A+B = 600 KiB
Thêm C -> 1.100 KiB > 1.024 KiB, flush Batch 1.
Batch 2: C+D = 600 KiB
~~~

Nếu `maxCount=2`, vẫn là hai batches như trên; nếu `maxCount=1`, thành bốn batches. Với byte cap **đúng** theo encoded operation, không được âm thầm cộng dữ liệu chưa serialize và bỏ qua metadata.

### 22.3. Bài toán C: DynamoDB 51 items nhỏ

Nếu tất cả items hợp lệ, không trùng key và body từng nhóm không vượt 16 MB:

~~~text
51 put requests / max 25 = 3 API calls.
Grouping count: 25 + 25 + 1.
~~~

Nhưng response có thể trả `UnprocessedItems`; số network calls thực tế có thể **nhiều hơn 3**. Bài toán số lô ban đầu khác với bài toán **số attempts để xử lý thành công**.

### 22.4. Bài toán D: Cassandra 1.000 writes ở 1.000 partitions

Một developer muốn:

~~~cql
BEGIN BATCH
   -- 1.000 INSERT ở 1.000 partition keys
APPLY BATCH;
~~~

Câu hỏi: có nên làm vì giảm 999 round trips? **Không thể kết luận có lợi.** Cassandra logged batch nhiều partitions có coordinator/batchlog overhead và ngưỡng cảnh báo/fail; không phải công cụ throughput mặc định. Lựa chọn thường cần đánh giá **async prepared writes với bounded concurrency**, phân phối partition và error semantics, thay vì một batch khổng lồ.

### 22.5. Bài toán E: Redis 2.000 GET, mỗi value 100 KiB

~~~text
Potential reply data ~= 200.000 KiB ~= 195.3 MiB
~~~

Một pipeline 2.000 commands không nhỏ chỉ vì command count 2.000. Cần chia theo **expected reply bytes** và memory budget; nếu value sizes không chắc, đo telemetry/hard cap output, chứ không chỉ `maxCommands=10000`.

### 22.6. Bài toán F: chọn concurrency an toàn

Giả sử:

~~~text
Max encoded batch = 6 MiB
Measured p99 memory amplification = 3.5x
Available safe budget for in-flight = 168 MiB
~~~

Một ước lượng:

\[
\left\lfloor\frac{168}{6 \times 3.5}\right\rfloor = 8
\]

Đây là **upper bound về memory**, không phải bảo đảm provider chấp nhận 8 in-flight bulks. Nếu cluster chỉ chịu được 2 requests concurrent trước khi 429 tăng, chọn `maxInFlight=2` và điều chỉnh theo benchmark.

### 22.7. Bài toán G: khi không đủ dữ liệu để quyết định

Input:

~~~text
maxRequestBytes unknown
per-operation sizes unknown
write error behavior unknown
SDK retry attempts unknown
~~~

Không có cơ sở để chọn “500 records là tốt nhất”. Việc đúng cần làm:

1. Xác định service/version và API exact.
2. Đọc limits/capabilities và kiểm config.
3. Đo encoded operation sizes và phân phối thực.
4. Chạy benchmark từng trục với hard caps đã kiểm.
5. Xây per-item/whole-request error handling.
6. Theo dõi p99/backlog/throttling và điều chỉnh.

## 23. Tình huống tổng hợp: đồng bộ thiết bị vào ba kho

### 23.1. Nguồn dữ liệu và yêu cầu

Một hệ thống nhà máy lưu:

- **MongoDB:** hồ sơ thiết bị và trạng thái authoritative.
- **Redis:** cache trạng thái mới nhất.
- **Cassandra:** telemetry time-series.
- **Neo4j:** quan hệ device–site.
- **Elasticsearch/OpenSearch:** search projection.

Java worker nhận 200.000 sự kiện/ngày, có các đợt burst 5.000 events/giây. Mỗi sự kiện có:

~~~json
{
  "eventId": "evt-117",
  "tenantId": "factory-a",
  "deviceId": "pump-07",
  "sourceVersion": 42,
  "eventType": "DEVICE_UPDATED",
  "observedAt": "2026-11-29T08:30:00Z"
}
~~~

### 23.2. Vì sao không có một batch size áp cho mọi kho?

| Destination | Đề xuất kỹ thuật | Điều phải giữ |
| --- | --- | --- |
| MongoDB | `bulkWrite` theo count/encoded bytes, shard key và partial error | Source version, ordered/unordered semantics |
| Redis | Pipeline từng cụm commands, giới hạn reply bytes | Không retry INCR mù, TTL/cache freshness |
| Cassandra | Prepared async writes theo partition, CQL batch khi thực sự cần semantics | Partition locality, idempotent event IDs |
| Neo4j | `UNWIND` chunks/inner transactions có checkpoint | Lock/version, transaction boundary |
| Search | NDJSON Bulk theo actions+bytes, kiểm từng status | 409 stale, 429 retry subset, refresh visibility |

Một Java DTO có thể được biến đổi thành nhiều shapes khác nhau; **serialized size và năng lực phục vụ khác nhau** ở từng adapter.

### 23.3. Đường xử lý khuyến nghị

~~~mermaid
flowchart LR
    A[(MongoDB / source outbox)] --> E[Durable event stream]
    E --> C[Java coordinator]
    C --> R[Redis adapter / bounded pipeline]
    C --> T[Cassandra adapter / bounded writes]
    C --> G[Neo4j adapter / transactional chunks]
    C --> S[Search adapter / NDJSON Bulk]
    R --> O[Per-operation outcomes]
    T --> O
    G --> O
    S --> O
    O --> D[Retry queue / DLQ / reconciliation]
    D --> K[Checkpoint per destination]
~~~

Sơ đồ thể hiện **nhiều projections có progress độc lập**, không hứa cross-store atomic commit. Nếu nghiệp vụ buộc tất cả hệ “cùng thành công”, cần workflow/saga và trạng thái điều phối, không thay bằng một giant batch.

### 23.4. Một bài toán vận hành

Search worker đang dùng:

~~~text
maxOperations=2.000
maxBytes=20MiB
maxInFlight=16
observed p99 request latency=5.2s
429 item rate=8%
heap busy after GC=84%
~~~

Một bản cải thiện cần thử:

1. Giảm `maxInFlight` (ví dụ còn 2–4 ở canary), không tăng workers khi bị 429.
2. Giảm max bytes và operations, ví dụ `5MiB / 500`, **nếu benchmark ủng hộ**.
3. Bật bounded retry subset với jitter.
4. Đo throughput **của items thành công**, p95/p99, GC, lag và 429.
5. Kiểm hot shards, ingest pipeline/mapping và chi phí index refresh.
6. Giữ event ID/source version để stale retries không overwrite state mới.

Đây là **hướng thí nghiệm**, không phải khẳng định một cấu hình sẽ luôn nhanh hơn. Cần dữ liệu canary trước khi áp vào production.

### 23.5. Thước đo hoàn thành

Một pipeline tốt cần:

~~~text
No batch exceeds documented hard limits.
No input event silently dropped on oversize/error.
No source checkpoint advances past unresolved work
  without durable retry/DLQ handoff.
No stale event overwrites a newer authoritative version
  without detection/reconciliation.
SLO for p99 latency, memory, throughput and projection lag met.
~~~

Chỉ giảm số HTTP calls **không đủ** chứng minh hệ thống tốt hơn.

## 24. Câu hỏi ôn tập và đáp án

### 24.1. Bộ câu hỏi

1. Tại sao `maxBatchRecords=1000` có thể đúng với Redis SET nhưng quá lớn với DynamoDB `BatchWriteItem`?
2. Nếu một JSON source `String.length()==300`, có suy ra đúng 300 bytes trên wire không?
3. Tại sao `16 MiB BSON document` của MongoDB không có nghĩa toàn `bulkWrite` chỉ được 16 MiB?
4. Một SDK có thể tự chia một danh sách thành server batches; tại sao ứng dụng vẫn nên giới hạn count/bytes?
5. `maxOperations=400`, `maxBytes=5MiB`; nếu operation mới làm vượt bytes nhưng count chưa tới 400, làm gì?
6. Một operation đơn lẻ lớn hơn maxRequestBytes, chia batch có giúp không?
7. Tại sao Redis pipeline 1.000 GET lớn có thể nguy hiểm hơn 10.000 SET nhỏ?
8. Pipelining Redis có tương đương `MULTI/EXEC` không?
9. Tại sao Cassandra BATCH nhiều partitions không tự giúp throughput?
10. `UNWIND` 500 rows trong Neo4j có nghĩa một row chỉ tạo một node không?
11. Tại sao không chạy `CALL {...} IN TRANSACTIONS` trong managed transaction callback?
12. `BatchWriteItem` hỗ trợ update có điều kiện không?
13. Tại sao `BatchGetItem` có `UnprocessedKeys` mà response vẫn thành công?
14. HTTP 200 của Elasticsearch Bulk có thể có lỗi item không?
15. `refresh=true` có phải cách tăng indexing throughput không?
16. Tại sao tăng in-flight từ 2 lên 16 cùng lúc với tăng size dễ gây 429?
17. `Count` item failures tăng nghĩa là hard limit sai hay có thể do overload/schema?
18. Nếu batch timeout, có chắc tất cả items chưa ghi không?
19. Tại sao phải gắn `eventId/sourceVersion` với mỗi operation?
20. Có thể commit Kafka offset vượt một event retryable chưa được xử lý không?
21. Khi chọn batch theo SLO p99, tại sao `maxWait` quan trọng dù count/bytes nhỏ?
22. Cách đo throughput thành công khác throughput đã submit ra sao?
23. Có nên đặt `maxBatchSize=100000` vì MongoDB hỗ trợ tối đa từng đó writes?
24. Nếu hai cấu hình cùng throughput nhưng một cái tốn heap gấp đôi, chọn cái nào?
25. Vì sao chia nhỏ lô không tự sửa lỗi hot partition key?

### 24.2. Đáp án gợi ý

1. DynamoDB `BatchWriteItem` có hard limit **25** put/delete; Redis pipeline không có cùng hard count limit đó.
2. Không; `String.length()` là UTF-16 code units, phải xét UTF-8/protocol encoding.
3. `16 MiB` là giới hạn mỗi BSON document; bulk command/driver splitting có giới hạn riêng.
4. Để kiểm memory, latency, retries, backpressure, partial errors và checkpoint.
5. Flush batch hiện tại trước, rồi thêm operation mới nếu nó hợp lệ độc lập.
6. Không; phải reject/quarantine hoặc thay mô hình dữ liệu.
7. GET trả reply values lớn, Redis phải buffer replies trong khi client chưa đọc.
8. Không. Pipeline tối ưu round trips; transaction semantics khác.
9. Logged multi-partition batch làm tăng batchlog/coordinator cost và không phải SQL transaction.
10. Không. Một row có thể khiến query traverse/create rất nhiều nodes/edges, nên cost khác nhau.
11. Vì `CALL {...} IN TRANSACTIONS` theo Neo4j chỉ hỗ trợ implicit/auto-commit transaction và có inner commits riêng.
12. Không. Nó chỉ hỗ trợ put/delete; dùng API khác khi cần conditions/update.
13. API có thể trả partial result vì throughput/size/partition handling, trả `UnprocessedKeys` để caller retry.
14. Có. Cần đọc `errors` và từng `items[i].status/error`.
15. Không. Refresh mỗi batch thường gây thêm chi phí indexing/segments; chỉ dùng khi freshness contract cần.
16. Tăng tổng in-flight bytes/workload quá nhanh, gây queue pressure, GC và throttling.
17. Có thể do mapping validation, data conflicts, pressure hoặc lỗi transport; phải phân loại.
18. Không. Write may have applied trước khi ACK mất.
19. Để correlate outcomes, dedup, version guard và replay/reconciliation.
20. Chỉ sau khi event đó có kết quả được chấp nhận hoặc đã durable handoff sang nơi xử lý khác.
21. Traffic thấp có thể không chạm count/bytes trong thời gian đáp ứng SLO.
22. Chỉ đếm những operations đã được xử lý hợp lệ, không cộng all submits khi có partial failures.
23. Không; hard cap không đồng nghĩa operational optimum.
24. Thường chọn cấu hình dùng ít memory hơn nếu còn đáp ứng latency/SLO và các chỉ số khác.
25. Phân phối khóa vẫn dồn cùng logical partition/shard; cần data model/load distribution và capacity planning.

## 25. Checklist review thiết kế lô

1. **Xác định đúng API** và loại operations/keys được phép.
2. **Phân biệt hard limit, config threshold và operational target**.
3. **Đếm đúng operation**, không đếm NDJSON lines hay số command Java giả định.
4. **Đo encoded item bytes** theo protocol/provider.
5. **Đo encoded request body bytes** và tính framing/metadata.
6. **Có `maxItemBytes`** để reject outlier không thể chia.
7. **Có `maxOperations`** không vượt service API limit.
8. **Có `maxRequestBytes` với headroom** được xác minh.
9. **Có `maxWait`** theo end-to-end freshness/latency SLO.
10. **Có cap số in-flight batches**, không tăng vô hạn.
11. **Có bounded queue/backpressure** khi provider chậm.
12. **Không giữ toàn dataset trong RAM** chỉ để đo size.
13. **Không coi compression làm biến mất uncompressed hard limit**.
14. **Không coi pipeline, bulk hay batch là transaction mặc định**.
15. **Hiểu `ordered`/`unordered` của MongoDB** và xử lý write errors.
16. **Không dùng Cassandra multi-partition BATCH như performance hack**.
17. **Không dùng Neo4j inner transactions rồi giả all-or-nothing**.
18. **Xử lý DynamoDB `UnprocessedItems`/`UnprocessedKeys`** đúng subset.
19. **Kiểm per-item statuses của search Bulk** kể cả HTTP success.
20. **Không retry successful items mù quáng** khi có partial failure.
21. **Có stable event ID, source version và idempotency** khi timeout/replay.
22. **Không checkpoint nguồn vượt unresolved events** nếu không có durable handoff.
23. **Không che oversize item bằng retry vô hạn**.
24. **Đo p95/p99 request và end-to-end latency riêng**.
25. **Đo memory/GC, queue depth, 429, retry backlog và DLQ**.
26. **Benchmark trên size distribution và partition skew đại diện**.
27. **Không thay đồng thời nhiều tuning knobs mà không có kiểm chứng**.
28. **Kiểm tenant quotas/fairness và hot partitions/shards**.
29. **Công bố data consistency/durability theo từng API**, không theo chữ batch.
30. **Có integration/fault tests** cho chính provider/version.

## Kết luận

**Kích thước lô tốt không được chọn bằng một con số bản ghi duy nhất.** Một thiết kế batch vững chắc phải kiểm soát đồng thời **số operations**, **số byte sau serialization**, **giới hạn cứng của dịch vụ**, **kích thước từng item**, **thời gian chờ gom lô** và **ngân sách in-flight memory/concurrency**. Khi các điều kiện không còn thỏa, hệ thống phải flush batch, từ chối đúng operation quá lớn hoặc điều tiết nguồn; không chờ backend từ chối rồi retry mù.

Các hệ NoSQL khác nhau có semantics riêng: MongoDB driver có thể chia `bulkWrite`, Redis pipeline buffer replies nhưng không tự atomic, Cassandra `BATCH` không phải công cụ tăng tốc writes đa phân vùng, Neo4j chia transaction theo rows có thể partial commit, DynamoDB có quota số thao tác/byte và partial unprocessed items, Elasticsearch/OpenSearch Bulk dùng NDJSON và có **lỗi riêng từng tài liệu**. Vì vậy, batcher phải dùng **capability/serializer/error mapper của đúng adapter**, còn application giữ **event ID, source version, checkpoint, retry và DLQ** để bảo vệ dữ liệu khi request timeout hoặc thành công một phần.

Cuối cùng, hãy đo **throughput của operations đã thành công, p95/p99 latency, heap/GC, throttling, chi phí và freshness lag** trên dữ liệu thật, tăng batch đến vùng lợi ích bắt đầu bão hòa rồi chọn cấu hình an toàn với SLO. **Tối đa hóa kích thước request không phải tối đa hóa hiệu quả của hệ thống.**

## Tài liệu chính thức để kiểm tra giới hạn theo phiên bản

- [DynamoDB BatchWriteItem API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html) — 25 put/delete, 16 MB request, item size, `UnprocessedItems` và atomicity.
- [DynamoDB BatchGetItem API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html) — 100 keys, 16 MB response, `UnprocessedKeys`.
- [MongoDB Limits and Thresholds](https://www.mongodb.com/docs/manual/reference/limits/) — `maxWriteBatchSize`, server limits.
- [MongoDB BSON document size](https://www.mongodb.com/docs/manual/core/document/) — giới hạn BSON document.
- [MongoDB bulkWrite](https://www.mongodb.com/docs/manual/reference/method/db.collection.bulkwrite/) — ordered/unordered và batching.
- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — giảm round trips, buffer replies và ví dụ chia lô.
- [Apache Cassandra configuration: batch thresholds](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html) — warning/failure thresholds cho batch đa phân vùng.
- [Apache Cassandra CQL DML: BATCH](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html) — logged/unlogged, atomicity/ordering.
- [Neo4j CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/) — row chunks và inner commits.
- [Neo4j Java Driver implicit transactions](https://neo4j.com/docs/java-manual/current/query-advanced/) — chạy `CALL ... IN TRANSACTIONS` đúng transaction mode.
- [Elasticsearch indexing speed guidance](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed) — benchmark batch sizes, concurrency và 429.
- [Elasticsearch HTTP request size](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings) — `http.max_content_length`.
- [Elasticsearch Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk) — NDJSON và per-item errors.

**Cảnh báo về giới hạn:** Tất cả con số service-specific trong bài là thông tin được dùng để **định hướng và kiểm tra**. Trước khi triển khai, phải đối chiếu **phiên bản dịch vụ, SDK, cấu hình node/cluster, vùng triển khai, proxy/gateway và chính sách của tổ chức**. Những giá trị được gọi là operational target hoặc benchmark example **không được trình bày như quota mặc định của nhà cung cấp**.
