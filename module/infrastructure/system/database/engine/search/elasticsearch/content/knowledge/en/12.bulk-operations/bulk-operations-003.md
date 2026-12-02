# Chọn kích thước batch theo số tài liệu và dung lượng

## 1. Vì sao không thể chỉ đếm số document?

Khi nhập dữ liệu vào Elasticsearch, **Bulk API** cho phép gửi nhiều thao tác trong một HTTP request. Gom nhiều thao tác thường giảm chi phí kết nối, HTTP headers, xác thực và điều phối request. Tuy nhiên, một batch có 1.000 document nhỏ có thể chỉ vài trăm KB, trong khi 1.000 document có mô tả dài, nested objects hoặc vector có thể chiếm hàng chục hay hàng trăm MB.

Vì vậy, kích thước batch phải được giới hạn theo **hai chiều đồng thời**:

- **Số thao tác/document:** tránh một request chứa quá nhiều item, khiến xử lý, response và retry kéo dài.
- **Dung lượng payload:** tránh một request quá lớn, tiêu tốn RAM ở client/server, vượt giới hạn HTTP hoặc tạo áp lực bộ nhớ và indexing.

Trong bài này, “batch size” là lượng dữ liệu của **một Bulk request**. Nó không đồng nghĩa với số luồng ghi đồng thời, số shard hay refresh interval. Các tham số đó tương tác với nhau nhưng cần được điều chỉnh riêng.

Bài thuộc chương **Thao tác hàng loạt** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Bulk API với lập chỉ mục document, mapping/analyzer, Query DSL, shard, refresh/merge, xử lý lỗi và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Tính dung lượng thực của NDJSON request, bao gồm metadata, source và newline.
2. Chọn giới hạn theo **max operations** và **max bytes**, flush khi đạt một trong hai ngưỡng.
3. Benchmark nhiều cấu hình để tìm điểm cân bằng throughput, latency, bộ nhớ và tỷ lệ lỗi.
4. Điều chỉnh số request đồng thời và backpressure khi Elasticsearch trả 429.
5. Xử lý partial failures, retry có chọn lọc và timeout không rõ kết quả.
6. Tích hợp chiến lược batch vào Java hoặc Spring Data Elasticsearch mà vẫn quan sát được kết quả từng item.

**Nguyên tắc xuyên suốt:** không có một con số batch tối ưu cho mọi cluster. Hãy bắt đầu bằng một giới hạn bảo thủ, đo trên dữ liệu thật đại diện, rồi tăng từng bước cho tới khi throughput không còn cải thiện hoặc một chỉ số quan trọng bắt đầu xấu đi.

## 2. Bulk API nhận những gì?

Bulk API nhận một chuỗi **NDJSON** (*Newline Delimited JSON*). Mỗi dòng là một JSON object; các dòng action và document đi theo cặp tùy loại thao tác. Body không phải JSON array và phải kết thúc bằng ký tự newline.

~~~http
POST /products/_bulk
Content-Type: application/x-ndjson

{"index":{"_id":"p-101"}}
{"title":"Tai nghe Bluetooth","price":1290000}
{"index":{"_id":"p-102"}}
{"title":"Loa Bluetooth mini","price":890000}
{"delete":{"_id":"p-103"}}
~~~

Các action phổ biến:

| Action | Số dòng NDJSON | Ý nghĩa |
|---|---:|---|
| **index** | 2 | Metadata chỉ định index/ID/routing, tiếp theo là toàn bộ document |
| **create** | 2 | Tạo document mới; thất bại nếu ID đã tồn tại |
| **update** | 2 | Metadata, tiếp theo là object chứa doc, script hoặc upsert phù hợp |
| **delete** | 1 | Chỉ cần metadata action, không có dòng source theo sau |

**Một operation không nhất thiết tương ứng một dòng.** Khi tính số thao tác, đếm action; khi tính dung lượng, đếm **tất cả byte của mọi dòng**.

Ví dụ một update có thể gồm:

~~~ndjson
{"update":{"_index":"products","_id":"p-101"}}
{"doc":{"price":1190000}}
~~~

Trong khi delete chỉ có:

~~~ndjson
{"delete":{"_index":"products","_id":"p-103"}}
~~~

Nếu chỉ đếm dòng document mà bỏ metadata, ước lượng payload sẽ thấp hơn thực tế. Metadata còn tăng khi có index, id, routing, pipeline, version hoặc điều kiện concurrency.

### 2.1. Bulk request và bulk response

Bulk API thường trả một response tổng thể có trường:

- **took:** thời gian xử lý ở phía Elasticsearch.
- **errors:** có ít nhất một item thất bại hay không.
- **items:** kết quả theo từng action, gồm status và có thể có error.

Ví dụ:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "p-101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "p-102",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution"
        }
      }
    }
  ]
}
~~~

Đây là **response minh họa**. Điều quan trọng là HTTP 200 của request Bulk **không bảo đảm tất cả item thành công**. Client phải đọc errors và từng phần tử items, sau đó chỉ retry những item có lỗi tạm thời.

### 2.2. Bulk không phải transaction

Một request có thể chứa nhiều action, nhưng không có nghĩa tất cả được commit như một transaction ACID duy nhất. Một số item có thể thành công, số khác thất bại. Vì vậy:

- Không đánh dấu toàn batch thành công chỉ dựa vào HTTP 200.
- Không retry toàn bộ batch một cách mù quáng khi một vài item lỗi.
- Ghi nhận kết quả từng document/action để có thể retry hoặc đối soát.
- Thiết kế ID và version phù hợp để xử lý tình huống client mất kết nối sau khi server đã xử lý một phần hoặc toàn bộ request.

## 3. Đo kích thước batch theo hai giới hạn

### 3.1. Giới hạn số thao tác

Giới hạn số operation giúp tránh request có quá nhiều item. Một request với 100.000 document nhỏ vẫn có thể tạo response rất dài, thời gian xử lý khó dự đoán và chi phí retry lớn.

### 3.2. Giới hạn byte của payload

Kích thước payload phải tính theo **byte UTF-8 của NDJSON đã serialize**, không phải số ký tự nhìn thấy hoặc kích thước riêng của trường _source.

Công thức khái niệm:

~~~text
payload_bytes =
  tổng byte UTF-8 của từng action metadata line
  + tổng byte UTF-8 của các source/update lines
  + byte newline kết thúc từng dòng
~~~

Với action delete, không có source line. Với index/create/update, cần tính cả metadata và dòng nội dung tương ứng.

Không tính bằng số ký tự Unicode. Ví dụ tiếng Việt có dấu và emoji có thể chiếm nhiều byte UTF-8 hơn một ký tự ASCII. Cách chắc chắn nhất là đo **buffer NDJSON sau serialization**.

### 3.3. Batch phải flush khi đạt điều kiện nào trước?

Một bộ gom batch thường có ít nhất hai giới hạn:

~~~text
max_operations = 1.000
max_payload_bytes = 8 MiB

Thêm operation mới khi:
  operations + 1 <= max_operations
  VÀ
  payload_bytes + operation_bytes <= max_payload_bytes

Nếu một giới hạn bị chạm:
  gửi batch hiện tại
  bắt đầu batch mới
~~~

Có thể bổ sung **flush interval** để không giữ batch quá lâu khi lưu lượng thấp. Ví dụ nếu chưa đủ số operation hoặc byte sau 1 giây, gửi batch hiện tại để giảm độ trễ chờ.

| Điều kiện flush | Giải quyết vấn đề |
|---|---|
| Đạt max operations | Giới hạn số item và response |
| Đạt max payload bytes | Giới hạn bộ nhớ và kích thước HTTP request |
| Đạt flush interval | Không để batch nhỏ chờ quá lâu khi traffic thấp |
| Shutdown/drain | Gửi phần buffer còn lại trước khi ứng dụng đóng có kiểm soát |

**Không đợi đồng thời cả hai ngưỡng.** Nếu chỉ flush khi vừa đủ 1.000 document **và** vừa đủ 8 MiB, một trong hai điều kiện có thể không bao giờ đạt và dữ liệu bị giữ trong buffer quá lâu.

### 3.4. Ví dụ vì sao chỉ giới hạn document count là nguy hiểm

Giả sử hai tập dữ liệu:

| Tập | Số document | Kích thước trung bình mỗi document | Source bytes ước lượng |
|---|---:|---:|---:|
| A: sản phẩm gọn | 1.000 | 1 KB | khoảng 1 MB |
| B: nội dung dài | 1.000 | 80 KB | khoảng 80 MB |

Hai batch đều có 1.000 document, nhưng tập B còn phải cộng metadata action và newline; payload có thể tiến gần giới hạn HTTP, chưa tính response và bộ nhớ tạm. Nếu document chứa nested arrays, text dài hoặc vector, chênh lệch có thể lớn hơn nữa.

**Kết luận:** count cap kiểm soát số item; byte cap kiểm soát kích thước request. Cần cả hai.

## 4. Chọn ngưỡng khởi đầu

Tài liệu Elasticsearch khuyên tăng dần kích thước Bulk request và đo điểm mà hiệu năng không còn cải thiện. Không có một giá trị cố định đúng cho mọi workload, bởi chi phí còn phụ thuộc mapping, analyzer, ingest pipeline, số shard, kích thước document, replica, disk và mức song song.

Một điểm bắt đầu thực dụng cho **benchmark** có thể là:

| Tham số | Giá trị khởi đầu minh họa | Cách hiểu |
|---|---:|---|
| Max operations | 500–1.000 | Giới hạn số action trong một request |
| Max payload | 5 MiB | Giới hạn byte NDJSON đã serialize |
| Flush interval | 1 giây | Gửi batch chưa đầy khi traffic thấp |
| Concurrent bulk requests | 1 | Baseline đơn giản trước khi tăng song song |
| Retry | Có giới hạn | Chỉ retry lỗi tạm thời, có backoff |
| Refresh | Mặc định, không ép mỗi batch | Tránh tăng refresh/segment không cần thiết |

Đây là **cấu hình thử nghiệm**, không phải khuyến nghị production cố định. Khi document rất nhỏ, 1.000 action có thể chỉ chiếm vài trăm KB; khi document lớn, 100 action có thể đã đạt giới hạn byte. Chọn ngưỡng nhỏ hơn trước nếu chưa biết phân bố kích thước.

### 4.1. Một số mức thử nghiệm theo byte

Có thể benchmark lần lượt các mức như:

- 512 KiB
- 1 MiB
- 2 MiB
- 5 MiB
- 10 MiB
- 15 MiB

Kết hợp với giới hạn operation riêng. Tăng từng mức, giữ nguyên corpus, mapping và concurrency trong một lượt so sánh. Nếu throughput đã bão hòa ở 5 MiB, tăng lên 10 MiB có thể chỉ làm tăng latency và bộ nhớ mà không mang thêm lợi ích.

### 4.2. Đừng dùng hard limit làm mục tiêu

Trong Elasticsearch tự quản lý, giới hạn HTTP request mặc định phổ biến là **100 MB** qua setting http.max_content_length. Reverse proxy, load balancer, dịch vụ managed hoặc Serverless có thể áp dụng giới hạn thấp hơn hoặc khác. Cần xác minh cấu hình thực tế.

Không nên thiết kế batch sát ngưỡng 100 MB. Hãy dùng khoảng an toàn thấp hơn đáng kể, ví dụ vài MiB đến khoảng 10–15 MiB khi benchmark ban đầu. Một request nhỏ hơn hard limit vẫn có thể gây áp lực lớn nếu gửi đồng thời nhiều request.

### 4.3. Một document lớn hơn byte cap thì sao?

Nếu một operation đơn lẻ đã vượt max_payload_bytes:

1. Không chia tùy tiện JSON document thành nhiều mảnh NDJSON vì sẽ làm hỏng cú pháp/action.
2. Xác định trường nào làm document quá lớn: mô tả, mảng nested, log stack trace, base64 hoặc vector.
3. Cân nhắc lưu blob lớn ở object storage và chỉ index metadata/URL có kiểm soát.
4. Nếu document phải giữ nguyên, gửi riêng một request đơn **chỉ khi** kích thước vẫn dưới giới hạn dịch vụ và được chấp thuận.
5. Nếu vượt giới hạn HTTP, cần thiết kế lại dữ liệu hoặc đường ingest; tăng batch size không giải quyết được.

## 5. Tính byte đúng cách

### 5.1. Đo file NDJSON thực tế

Ví dụ Bash tạo một request nhỏ:

~~~bash
cat > products-batch.ndjson <<'NDJSON'
{"index":{"_index":"products","_id":"p-101"}}
{"title":"Tai nghe Bluetooth chống ồn","price":1290000}
{"index":{"_index":"products","_id":"p-102"}}
{"title":"Loa Bluetooth mini","price":890000}
{"delete":{"_index":"products","_id":"p-103"}}
NDJSON

# Đếm byte thực tế, bao gồm newline cuối file
wc -c < products-batch.ndjson

# Gửi nguyên byte NDJSON; không để curl chuyển đổi newline
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_bulk?filter_path=took,errors,items.*.status,items.*.error" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @products-batch.ndjson
~~~

wc -c đo byte, khác với wc -m đo ký tự theo locale. Dùng --data-binary để giữ nguyên newline và byte của NDJSON. Request Bulk phải có newline cuối.

### 5.2. Ví dụ tính dung lượng

Giả sử một batch gồm:

- 800 action index.
- Mỗi metadata line trung bình 45 byte.
- Mỗi source line trung bình 2.400 byte UTF-8.
- Mỗi operation có hai newline.

Ước lượng:

~~~text
metadata = 800 × 45      = 36.000 bytes
source   = 800 × 2.400   = 1.920.000 bytes
newline  = 800 × 2       = 1.600 bytes

payload  ≈ 1.957.600 bytes
         ≈ 1,87 MiB
~~~

Đây là phép tính minh họa. Thực tế phải đo byte của JSON serializer, vì dấu escape, field động, routing và các metadata tùy chọn làm kích thước thay đổi.

### 5.3. Dùng kích thước p95/p99 để lập kế hoạch

Kích thước trung bình có thể che giấu document rất lớn. Hãy đo:

- Trung bình (mean).
- Trung vị (p50).
- p95 và p99.
- Kích thước lớn nhất.
- Tỷ lệ document vượt các ngưỡng như 64 KiB, 256 KiB, 1 MiB.

Ví dụ nếu mean là 2 KiB nhưng p99 là 200 KiB, batch 1.000 document có thể biến động mạnh. Một **byte-based packer** dùng kích thước serialized thực tế sẽ an toàn hơn việc nhân count với mean.

## 6. Thuật toán gom batch theo count và bytes

### 6.1. Pseudocode

~~~text
buffer = empty
operation_count = 0
payload_bytes = 0

for each operation:
    serialized_lines = serialize_as_ndjson(operation)
    operation_bytes = utf8_byte_length(serialized_lines)

    if operation_bytes > max_payload_bytes:
        handle_oversized_operation(operation)
        continue

    if operation_count == max_operations
       OR payload_bytes + operation_bytes > max_payload_bytes:
        flush(buffer)
        buffer = empty
        operation_count = 0
        payload_bytes = 0

    append serialized_lines to buffer
    operation_count += 1
    payload_bytes += operation_bytes

    if operation_count == max_operations
       OR payload_bytes >= max_payload_bytes:
        flush(buffer)
        buffer = empty
        operation_count = 0
        payload_bytes = 0

on flush timer:
    if buffer is not empty:
        flush(buffer)

on graceful shutdown:
    flush(buffer)
    wait for in-flight requests
~~~

Điểm quan trọng:

- Tính operation_bytes sau khi serializer tạo **đúng các dòng NDJSON**.
- Một update là một operation nhưng có hai dòng; delete là một operation với một dòng.
- Nếu operation tiếp theo vượt byte cap, gửi buffer hiện tại trước rồi đưa operation đó vào batch mới.
- Nếu operation đơn lẻ lớn hơn cap, đưa vào luồng xử lý oversized/quarantine hoặc xử lý riêng theo chính sách.
- Timer flush không thay thế count/byte cap; nó chỉ giới hạn thời gian chờ.
- Buffer và hàng đợi phải có giới hạn; nếu downstream chậm, không tiếp tục nhận dữ liệu vô hạn vào RAM.

### 6.2. Mô hình cấu hình

Một cấu hình minh họa:

~~~yaml
bulk:
  max-operations: 1000
  max-payload-bytes: 5242880   # 5 MiB
  flush-interval: 1s
  max-concurrent-requests: 1
  retry:
    max-attempts: 5
    initial-backoff: 200ms
    max-backoff: 10s
  backpressure:
    queue-capacity: 4
    pause-on-429: true
~~~

Các tên khóa ở trên là **cấu hình ứng dụng minh họa**, không phải setting Elasticsearch chuẩn. Khi triển khai, đặt tên và đơn vị rõ ràng; byte nên là số nguyên, không dựa vào parse chuỗi mơ hồ.

## 7. Benchmark để chọn batch size

### 7.1. Giữ các điều kiện so sánh giống nhau

Một benchmark công bằng phải giữ cố định:

- Cùng tập document và thứ tự dữ liệu.
- Cùng mapping, analyzer, ingest pipeline và target index.
- Cùng số primary shard/replica, routing và refresh policy.
- Cùng client, network, TLS, máy chạy benchmark.
- Cùng số request đồng thời trong một vòng thử.
- Cùng cách xử lý response và retry.

Nếu thay batch size đồng thời với số luồng, refresh interval và số shard, bạn không biết yếu tố nào làm throughput thay đổi.

### 7.2. Ma trận thử nghiệm

Ví dụ ma trận khởi đầu:

| Run | Max operations | Max payload | Concurrent requests |
|---|---:|---:|---:|
| A | 250 | 1 MiB | 1 |
| B | 500 | 2 MiB | 1 |
| C | 1.000 | 5 MiB | 1 |
| D | 2.000 | 10 MiB | 1 |
| E | 4.000 | 15 MiB | 1 |

Đây là **các điểm thử**, không phải các batch bắt buộc. Byte cap có thể flush trước khi đủ số operation. Nếu document lớn, giảm count cap hoặc byte cap. Nếu document nhỏ, có thể cần tăng operation cap để đạt đủ payload.

Chạy warm-up, sau đó đo mỗi cấu hình nhiều lần. Ghi nhận trung vị và phân vị, không chỉ lấy một lượt nhanh nhất.

### 7.3. Metrics cần thu thập

| Chỉ số | Đơn vị | Dùng để quyết định |
|---|---|---|
| Indexing throughput | documents/s và MiB/s | Tốc độ xử lý thực tế |
| Bulk request latency | p50/p95/p99 ms | Batch lớn có làm request chậm hơn không |
| Client end-to-end latency | ms | Bao gồm serialize, queue, network, retry và response |
| took | ms | Thời gian server báo cho bulk request |
| Error rate | % | Mapping errors, conflicts, 429, timeout |
| Retry count | số lần | Mức độ cluster bị quá tải hoặc mạng không ổn định |
| Client memory | MiB/GB | Buffer và request in-flight |
| JVM heap/GC | %, pause time | Áp lực bộ nhớ server |
| Indexing pressure | bytes/rejections | Áp lực indexing ở node |
| Write thread-pool queue/rejections | số lượng | Khả năng tiếp nhận request |
| Disk I/O và merge time | bytes/s, ms | Chi phí segment/merge |
| Search p95/p99 | ms | Ingest có làm giảm chất lượng phục vụ đọc không |

Đo cả **documents/s** và **MiB/s**. Nếu chỉ dùng documents/s, batch có document nhỏ sẽ trông nhanh hơn dù lượng dữ liệu xử lý ít hơn.

### 7.4. Tìm điểm bão hòa

~~~mermaid
flowchart TD
    A["Chọn batch count + byte cap nhỏ"] --> B["Chạy benchmark với concurrency cố định"]
    B --> C["Đo throughput, latency, errors, memory"]
    C --> D{"Throughput còn tăng rõ rệt?"}
    D -->|Có| E{"p95, memory, 429 vẫn ổn?"}
    E -->|Có| F["Tăng một nấc batch size"]
    F --> B
    E -->|Không| G["Giảm batch hoặc concurrency"]
    G --> H["Chọn cấu hình ổn định trước điểm nghẽn"]
    D -->|Không| H
~~~

Nếu throughput tăng từ 1 MiB lên 5 MiB nhưng gần như không đổi từ 5 MiB lên 10 MiB, trong khi p95 tăng gấp đôi, 5 MiB có thể là điểm phù hợp hơn. Hãy ưu tiên cấu hình ổn định, có headroom cho tải cao điểm.

### 7.5. Benchmark ghi không được bỏ qua search workload

Elasticsearch thường vừa nhận indexing vừa phục vụ search. Batch lớn có thể tăng CPU, I/O, merge và heap, khiến truy vấn của người dùng chậm hơn. Sau khi tìm được cấu hình ghi tốt nhất trong môi trường rảnh, chạy lại với **tải search đại diện** và kiểm tra p95/p99 của cả hai luồng.

## 8. Batch size, concurrency và memory là ba núm khác nhau

Batch size điều chỉnh lượng dữ liệu trong một request. Concurrency điều chỉnh số request đang in-flight. Hai tham số này nhân với nhau tạo lượng dữ liệu đang chờ xử lý.

Ví dụ:

~~~text
max_payload_per_request = 5 MiB
concurrent_requests     = 4

payload in-flight tối thiểu có thể xấp xỉ:
4 × 5 MiB = 20 MiB
~~~

Con số thực tế còn lớn hơn vì client có thể giữ buffer nguồn, object đã serialize, response, retry queue và overhead. Phía Elasticsearch còn cần memory để parse request, indexing buffer, queue và xử lý shard.

| Dấu hiệu | Hướng điều chỉnh đầu tiên |
|---|---|
| Request nhỏ, overhead HTTP cao, cluster còn dư tài nguyên | Tăng batch bytes/count từng bước |
| Batch vừa phải nhưng 429 tăng khi concurrency cao | Giảm concurrency hoặc thêm backpressure |
| Client heap tăng do giữ nhiều buffer | Giảm số batch in-flight, giới hạn queue |
| Server indexing pressure/rejections tăng | Giảm tốc độ gửi; xem shard/node và workload |
| p95 bulk tăng nhưng throughput không tăng | Giảm batch hoặc concurrency |
| Search p95 tăng trong lúc ingest | Giảm tải ingest, xem refresh/merge và resource contention |
| Một shard nóng hơn rõ rệt | Kiểm tra routing, phân bố document và write load |

**Đừng tăng batch size và concurrency cùng lúc.** Điều chỉnh từng biến, nếu không sẽ khó tìm nguyên nhân khi lỗi hoặc latency tăng.

## 9. Backpressure và xử lý 429

Khi Elasticsearch không tiếp nhận kịp, Bulk response có thể chứa item status **429 Too Many Requests**. Đây là tín hiệu để client giảm tốc, không phải yêu cầu tăng batch.

### 9.1. Retry với exponential backoff và jitter

Ví dụ lịch chờ minh họa:

~~~text
Attempt 1: 200 ms + random jitter
Attempt 2: 400 ms + random jitter
Attempt 3: 800 ms + random jitter
Attempt 4: 1.6 s + random jitter
...
Giới hạn max attempts và max backoff
~~~

Jitter giúp nhiều worker không retry cùng một thời điểm. Khi 429 liên tục, giảm concurrency hoặc tạm dừng nhận batch mới thay vì chỉ retry nhanh hơn.

### 9.2. Chỉ retry item có lỗi tạm thời

| Lỗi | Hành động thường phù hợp |
|---|---|
| 429 rejection | Retry item thất bại sau backoff; giảm tốc độ/concurrency |
| 502/503/504 hoặc lỗi kết nối tạm thời | Retry có giới hạn; xác minh tính idempotent nếu không rõ server đã xử lý chưa |
| 400 mapping/parsing error | Không retry mù quáng; sửa dữ liệu hoặc mapping |
| 401/403 | Dừng và sửa xác thực/quyền |
| 404 index/alias không tồn tại | Kiểm tra đích và deployment; không retry liên tục |
| 409 version conflict | Áp dụng chính sách concurrency nghiệp vụ; không retry như 429 |
| 413 payload too large | Chia nhỏ batch; kiểm tra proxy và giới hạn request |

Bulk API có thể trả HTTP 200 nhưng từng item có status khác nhau. Bộ xử lý nên tạo danh sách **failed items** từ response, phân loại theo status/error type và retry đúng nhóm.

### 9.3. Timeout không đồng nghĩa request chưa được xử lý

Nếu client timeout hoặc mất kết nối trước khi nhận response, server có thể đã xử lý một phần hoặc toàn bộ batch. Gửi lại cả batch có thể tạo tác dụng phụ:

- Index với ID xác định thường ghi lại cùng định danh, nhưng có thể tăng version và ghi lại document.
- Create có thể trả conflict nếu lần đầu đã tạo thành công.
- Delete có thể trả not found nếu lần đầu đã xóa.
- Update dùng script tăng số (counter += 1) có thể tăng hai lần nếu retry không kiểm soát.
- Document dùng ID tự sinh có thể bị nhân đôi nếu gửi lại request tạo mới.

Dùng **ID ổn định**, external version hoặc cơ chế idempotency phù hợp; lưu kết quả từng item và có quy trình reconciliation. Không thể suy ra trạng thái server chỉ từ việc client không nhận được response.

## 10. Refresh, merge và Bulk batch

Bulk API gom nhiều thao tác trong một request, nhưng **không tự làm document searchable ngay lập tức**. Khả năng tìm kiếm phụ thuộc refresh.

- Mặc định, không ép refresh trên từng Bulk request; Elasticsearch refresh theo lịch và cơ chế near real-time.
- refresh=true có thể gây thêm công việc refresh và segment; lạm dụng trên mỗi batch làm giảm throughput.
- refresh=wait_for chờ một lần refresh làm dữ liệu hiển thị; có thể tăng latency chờ, không nên nhầm với flush.
- Ghi nhiều batch nhỏ kèm refresh liên tục có thể tạo nhiều segment nhỏ và tăng merge work.
- Khi nạp dữ liệu ban đầu, có thể cân nhắc thay đổi refresh interval theo hướng dẫn vận hành và khôi phục setting sau khi nạp; phải đánh giá theo môi trường và SLO.

Một chiến lược bulk tốt phải tách **batch flush ở client** khỏi **refresh ở Elasticsearch**. Flush interval 1 giây trong BulkIngester chỉ gửi request sau một khoảng thời gian; nó không có nghĩa index refresh mỗi giây hoặc mọi document đã search được.

## 11. Routing, shard và kích thước batch

Một Bulk request có thể chứa document thuộc nhiều shard. Coordinating node phân phối từng action đến shard tương ứng. Do đó, một batch lớn có thể tạo nhiều subrequest nội bộ và chờ nhiều shard xử lý.

- **Custom routing** có thể hướng các document của cùng nhóm tới cùng shard, nhưng nếu một tenant quá lớn có thể gây hot shard.
- **Số primary shard** ảnh hưởng cách dữ liệu và tải phân bố; tăng số shard không phải cách chữa mặc định cho batch lớn.
- **Replica** tăng khả năng phục vụ đọc/khả dụng nhưng không tự chia tải ghi của một primary shard.
- **Index alias/data stream** có thể khiến action được chuyển tới index đích khác nhau theo cấu hình; phải đo trên đúng đường ghi thực tế.
- **Ingest pipeline** và analyzer nặng làm mỗi document tốn CPU hơn; batch byte nhỏ vẫn có thể chậm nếu processing cost cao.

Nếu một batch chứa nhiều document cùng routing key, chúng có thể dồn vào một shard. Khi thấy 429 hoặc latency cao, kiểm tra **shard-level skew** và routing trước khi tăng số request song song.

## 12. Lab: so sánh count cap và byte cap bằng REST API

Lab dùng index thử nghiệm, dữ liệu giả và Bulk API. Cần endpoint HTTPS, API key có quyền tạo index, bulk write, search và đọc stats phù hợp.

### 12.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_bulk_batch_003"
~~~

Không dùng credential thật trong file lab hoặc log. Nếu index cùng tên đã tồn tại, xác minh quyền sở hữu và chọn tên khác; không xóa index có dữ liệu không rõ nguồn gốc.

### 12.2. Tạo index có mapping rõ ràng

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "title":       { "type": "text" },
        "category":    { "type": "keyword" },
        "description": { "type": "text" },
        "price":       { "type": "long" },
        "sequence":    { "type": "integer" }
      }
    }
  }'
~~~

Một primary shard và không replica giúp lab đơn giản; không dùng cấu hình này làm production recommendation. Refresh interval chỉ là setting minh họa; một số môi trường managed có giới hạn khác nhau.

### 12.3. Gửi batch nhỏ gồm ba document

~~~bash
cat > batch-small.ndjson <<'NDJSON'
{"index":{"_index":"lab_bulk_batch_003","_id":"p-101"}}
{"title":"Tai nghe Bluetooth chống ồn","category":"audio","description":"Tai nghe khong day","price":1290000}
{"index":{"_index":"lab_bulk_batch_003","_id":"p-102"}}
{"title":"Loa Bluetooth mini","category":"audio","description":"Loa di dong nho gon","price":890000}
{"index":{"_index":"lab_bulk_batch_003","_id":"p-103"}}
{"title":"Den ban thong minh","category":"home","description":"Den doc sach","price":450000}
NDJSON

wc -c < batch-small.ndjson

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_bulk?filter_path=took,errors,items.*.status,items.*.error" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @batch-small.ndjson
~~~

Ghi lại số byte thực tế và response. Nếu cả ba index action thành công, trường errors phải là false. Đây là batch nhỏ để kiểm tra đường kết nối và mapping.

### 12.4. Tạo batch lớn hơn bằng cách lặp operation

Ví dụ sau tạo một NDJSON file gồm 500 document nhỏ với ID ổn định:

~~~bash
: > batch-500.ndjson

for i in $(seq 1 500); do
  printf '{"index":{"_index":"%s","_id":"bulk-%s"}}\n' "$INDEX" "$i" >> batch-500.ndjson
  printf '{"title":"Product %s Bluetooth","category":"audio","description":"Synthetic document for batch sizing","price":100000,"sequence":%s}\n' "$i" "$i" >> batch-500.ndjson
done

# Đo byte của NDJSON sau serialize
wc -c < batch-500.ndjson

# Đếm số action index
grep -c '"index"' batch-500.ndjson

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_bulk?filter_path=took,errors,items.*.status,items.*.error" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @batch-500.ndjson
~~~

Vì mỗi document có hai dòng, grep -c '"index"' cho số action chứ không phải tổng số dòng. Đây là cách đo đơn giản cho file lab; trong ứng dụng, đếm operation ở lúc tạo action, không quét lại chuỗi JSON.

### 12.5. Kiểm tra số document và thống kê indexing

Sau khi bulk hoàn tất, gọi refresh một lần cho index lab để kết quả count/search nhìn thấy dữ liệu mới:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/indexing,refresh,merge,docs?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Kết quả count phụ thuộc batch nhỏ và batch 500 có cùng ID/đã ghi thành công. Trong lab này ID khác nhau, nên nếu cả ba document ban đầu và 500 index action đều thành công, không có thao tác khác, số document dự kiến là **503**.

### 12.6. Đo latency từ client

took trong Bulk response là thời gian phía server báo cho request. Để benchmark, còn cần đo wall-clock ở client:

~~~bash
time curl --fail-with-body --silent --show-error \
  -o bulk-response.json \
  -w 'http_status=%{http_code} total_seconds=%{time_total} size_upload=%{size_upload}\n' \
  -X POST "$ES_URL/_bulk" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @batch-500.ndjson
~~~

Đọc response file để kiểm tra errors và item status. Không coi HTTP 200 là đủ. Khi chạy lặp benchmark, dùng ID và chiến lược ghi nhất quán; nếu cần đo create mới, tạo tập ID mới hoặc reset index lab theo quy trình được kiểm soát.

### 12.7. Thử tăng byte cap nhưng giữ count cap

Tạo thêm một batch có description dài hơn (dữ liệu giả) nhưng cùng số document. Đo wc -c, client latency, throughput và response. Kết quả giúp thấy **cùng 500 document** nhưng payload lớn hơn có thể tạo latency và bộ nhớ cao hơn.

Không cần tạo payload cực lớn để vượt giới hạn server. Chỉ so các mức nhỏ và quan sát xu hướng; dừng nếu 429, timeout hoặc search latency tăng rõ rệt.

### 12.8. Dọn index lab

Chỉ chạy khi chắc chắn index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh xóa toàn bộ index. Không dùng với index nghiệp vụ hoặc index dùng chung.

## 13. Tích hợp Java và Spring Data Elasticsearch

### 13.1. Các tham số cần cấu hình ở client

Một bulk ingester ở tầng Java thường cần những nhóm cấu hình sau:

| Tham số | Ý nghĩa |
|---|---|
| Max operations | Số action tối đa trước khi flush |
| Max size | Dung lượng NDJSON tối đa của một request |
| Flush interval | Thời gian tối đa giữ batch chưa đầy |
| Max concurrent requests | Số Bulk request có thể in-flight |
| Max retries/backoff | Chính sách retry lỗi tạm thời |
| Listener/callback | Nhận response và phân loại từng item |
| Queue capacity | Giới hạn buffer đầu vào khi Elasticsearch chậm |

Elasticsearch Java API Client cung cấp helper **BulkIngester** trong các phiên bản phù hợp. Helper có thể gom action theo số operation, kích thước, flush interval và số request đồng thời; API cụ thể cần đối chiếu phiên bản client đang dùng. Trong Spring Data Elasticsearch, có thể dùng bulk operations qua abstraction tương ứng, nhưng vẫn cần quản lý batch byte, kết quả từng item và retry theo chính sách ứng dụng.

### 13.2. Cấu hình ví dụ

~~~yaml
elasticsearch:
  bulk:
    max-operations: 1000
    max-payload-bytes: 5242880
    flush-interval: 1s
    max-concurrent-requests: 1
    max-retries: 5
    initial-backoff: 200ms
    max-backoff: 10s
    queue-capacity: 4
~~~

Đây là **cấu hình phía ứng dụng**, không phải setting cluster. Sau benchmark, điều chỉnh theo payload thực, heap client, tải cluster và SLA. Nếu helper client chỉ cung cấp giới hạn operation/size riêng, không tự giả định nó cũng quản lý backpressure hay retry theo đúng quy tắc nghiệp vụ; hãy đọc callback và triển khai phần còn thiếu.

### 13.3. Pseudocode xử lý response

~~~java
void handleBulkResponse(BulkResponse response) {
    for (BulkItem item : response.items()) {
        if (item.isSuccess()) {
            recordSuccess(item.id());
            continue;
        }

        int status = item.status();

        if (status == 429 || status == 503) {
            retryQueue.offer(
                item.originalOperation(),
                exponentialBackoffWithJitter()
            );
        } else if (status == 400) {
            deadLetterQueue.offer(
                item.originalOperation(),
                item.error()
            );
        } else if (status == 409) {
            resolveVersionConflict(item);
        } else {
            recordPermanentOrUnknownFailure(item);
        }
    }
}
~~~

Đây là **pseudocode**, không phải API Java có thể biên dịch nguyên trạng. Cấu trúc response/callback khác nhau theo phiên bản client; cần giữ lại operation gốc hoặc đủ dữ liệu để retry item lỗi mà không gửi lại toàn bộ batch.

### 13.4. Tính idempotency và version

Khi ghi dữ liệu từ event/CDC:

- Dùng ID document ổn định theo khóa nghiệp vụ.
- Nếu nguồn có version tăng đơn điệu, xem xét external versioning hoặc kiểm tra version ở projector.
- Tránh script update không idempotent nếu có khả năng retry sau timeout.
- Không dùng ID tự sinh cho dữ liệu cần replay mà chưa có khóa chống trùng.
- Lưu kết quả theo item, checkpoint sau khi xử lý theo chính sách delivery và chạy reconciliation định kỳ.

## 14. Chẩn đoán lỗi khi batch quá lớn hoặc quá nhỏ

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Rất nhiều request nhỏ, throughput thấp | Overhead HTTP/serialization cao | Tăng count/byte cap từng bước |
| Một batch chậm bất thường | Payload lớn, nhiều shard hoặc ingest pipeline nặng | Đo byte, phân bố shard, pipeline và item latency |
| HTTP 413 hoặc lỗi request quá lớn | Vượt giới hạn server/proxy | Chia batch nhỏ hơn, xác minh giới hạn thực tế |
| HTTP 429 hoặc item 429 | Cluster không tiếp nhận kịp | Giảm concurrency, backoff, backpressure |
| Client heap tăng nhanh | Nhiều batch lớn đang buffer/in-flight | Giảm byte cap, concurrency và queue capacity |
| JVM GC pause tăng | Áp lực memory phía client/server | Kiểm tra heap, object serialization, indexing pressure |
| errors=true dù HTTP 200 | Partial item failures | Đọc từng item và retry có chọn lọc |
| Timeout, không biết server đã ghi chưa | Response bị mất sau xử lý một phần/toàn bộ | ID ổn định, idempotency, reconciliation |
| Search chậm trong lúc bulk | CPU/I/O/merge contention, refresh quá thường xuyên | Giảm ingest rate, xem refresh và merge metrics |
| Một shard có rejection cao | Routing skew hoặc shard nóng | Kiểm tra routing key, phân bố và write load |
| Tăng batch không tăng docs/s | Đã chạm nút thắt khác | Giữ batch nhỏ hơn; tối ưu pipeline, disk, shard hoặc concurrency |
| Bulk response quá lớn | Nhiều item/metadata lỗi, response giữ trong RAM | Giảm batch, lọc response nếu phù hợp, xử lý streaming |

### 14.1. API quan sát hữu ích

Tùy quyền và deployment, có thể kiểm tra:

~~~http
GET /_nodes/stats/indexing_pressure,thread_pool,fs,indices
GET /_cat/thread_pool/write?v=true
GET /{index}/_stats/indexing,refresh,merge,docs
GET /_cat/shards/{index}?v=true
~~~

- **Indexing pressure** giúp nhận diện áp lực memory liên quan indexing.
- **Thread pool write queue/rejections** cho thấy node không tiếp nhận kịp.
- **Merge stats** giúp xem chi phí hợp nhất segment.
- **Shard stats** hỗ trợ phát hiện phân bố dung lượng/tải không đều.

Tên metric và khả năng truy cập có thể khác giữa phiên bản và dịch vụ managed. Không dùng CAT API làm giao diện parse ổn định trong ứng dụng; ưu tiên JSON stats API cho giám sát tự động.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Batch 1.000 document luôn tốt | Còn phụ thuộc byte/document, mapping, shard và pipeline |
| Chỉ cần giới hạn byte | Số item quá lớn vẫn gây response/retry và thời gian xử lý dài |
| Chỉ cần giới hạn count | Document lớn có thể làm payload vượt giới hạn |
| 100 MB là kích thước batch nên dùng | Đó là giới hạn HTTP phổ biến mặc định, không phải mục tiêu hiệu năng |
| Bulk HTTP 200 nghĩa là mọi item thành công | Phải kiểm tra errors và từng items |
| Retry toàn bộ batch là an toàn | Có thể gây duplicate hoặc lặp side effects |
| Tăng concurrency luôn tăng throughput | Có thể gây 429, memory pressure và queue |
| Flush interval đồng nghĩa refresh interval | Một cái gửi request từ client; một cái làm dữ liệu searchable |
| Batch lớn sẽ giảm merge | Refresh policy, segment và workload quyết định; batch chỉ là một yếu tố |
| Count/byte cap phải cùng đạt mới flush | Chạm **một trong hai** ngưỡng là phải gửi |
| Đếm ký tự là đủ để tính payload | Cần đo byte UTF-8 của NDJSON đã serialize |
| Một batch là transaction | Các item có thể thành công/thất bại độc lập |

## 16. Checklist trước khi đưa batch size vào production

- [ ] Đã đo phân bố kích thước document bằng byte UTF-8, gồm mean/p95/p99/max.
- [ ] Có giới hạn **max operations** và **max payload bytes**.
- [ ] Đo byte sau serialization, gồm metadata, source/update và newline.
- [ ] Có flush interval và drain buffer khi shutdown có kiểm soát.
- [ ] Đã kiểm tra giới hạn HTTP của Elasticsearch, proxy và dịch vụ managed.
- [ ] Không đặt batch sát hard limit; có headroom cho biến động kích thước.
- [ ] Đã benchmark nhiều mức byte/count trên cùng corpus và mapping.
- [ ] Đo docs/s, MiB/s, p95/p99, errors, memory, indexing pressure, queue và merge.
- [ ] Điều chỉnh concurrency độc lập với batch size.
- [ ] Có bounded queue và backpressure khi Elasticsearch chậm.
- [ ] Kiểm tra errors và mọi item trong Bulk response.
- [ ] Retry chọn lọc lỗi tạm thời với exponential backoff + jitter.
- [ ] Có ID ổn định/versioning để xử lý timeout và retry.
- [ ] Không ép refresh sau mỗi batch nếu SLA không yêu cầu.
- [ ] Đã đo search latency khi ingest đồng thời với workload người dùng.
- [ ] Có logging/metrics theo batch ID và item ID, không log secret hoặc dữ liệu nhạy cảm.
- [ ] Đã thử tình huống 429, 413, mapping error, timeout và shutdown.

## 17. Bài tập tự kiểm tra

1. Vì sao hai batch cùng 1.000 document có thể khác nhau rất lớn về dung lượng?
2. Một Bulk request gồm 700 index, 200 update và 100 delete. Có bao nhiêu operation và có bao nhiêu dòng NDJSON tối thiểu nếu mỗi action hợp lệ có đúng số dòng cơ bản?
3. Tại sao phải tính cả metadata action và newline khi đặt byte cap?
4. Nếu max operations là 1.000 nhưng byte cap đạt sau 240 document, client nên làm gì?
5. Một document đơn lẻ lớn hơn max payload bytes. Vì sao không thể chia JSON tùy ý giữa hai Bulk request?
6. Khi nào nên tăng batch size, khi nào nên giảm concurrency?
7. Bulk response HTTP 200 nhưng errors=true. Hãy mô tả cách chỉ retry item 429 và giữ item 400 trong dead-letter queue.
8. Client timeout sau khi gửi request có nghĩa gì về trạng thái các document ở server? Vì sao ID ổn định quan trọng?
9. Phân biệt flushInterval của client BulkIngester với index.refresh_interval của Elasticsearch.
10. Thiết kế benchmark có ít nhất năm cấu hình batch, ghi nhận throughput, p95/p99, memory, 429 và search latency.
11. Vì sao phải đo cả documents/s và MiB/s khi document có kích thước không đồng đều?
12. Một tenant có routing key chiếm 60% lượng ghi. Tăng concurrency toàn client có thể làm vấn đề nào nặng hơn?
13. Nếu throughput không tăng từ 5 MiB lên 10 MiB nhưng latency tăng mạnh, bạn chọn cấu hình nào và vì sao?
14. Nêu chính sách retry khác nhau cho 429, 400, 409 và 413.
15. Hãy đề xuất count cap, byte cap, flush interval và concurrency cho một workload document nhỏ; giải thích cách bạn sẽ xác nhận lựa chọn bằng benchmark.

## 18. Tài liệu tham khảo chính thức

- [Elasticsearch — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): NDJSON format, action metadata, response và partial failures.
- [Elasticsearch — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): tăng dần bulk size, indexing throughput và các yếu tố ảnh hưởng.
- [Elasticsearch — Indexing pressure](https://www.elastic.co/docs/reference/elasticsearch/index-settings/pressure): cơ chế áp lực tài nguyên liên quan indexing.
- [Elasticsearch — Nodes stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): metrics node, indexing, thread pool, filesystem và indices.
- [Elasticsearch — CAT thread pool API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-thread-pool): quan sát queue và rejection trong terminal.
- [Elasticsearch Java API Client — Bulk helpers](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/bulk): BulkIngester, buffer, flush và callback trong Java.
- [Elasticsearch — Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): phân biệt hành vi refresh khi ghi.

**Ghi nhớ:** batch tốt là batch được giới hạn đồng thời theo **số operation** và **byte NDJSON thực tế**. Flush khi chạm một trong hai ngưỡng hoặc hết thời gian chờ; sau đó benchmark với concurrency và workload đọc thực tế. Throughput cao chỉ có giá trị khi latency, bộ nhớ, tỷ lệ lỗi và khả năng phục hồi vẫn nằm trong mục tiêu vận hành.
