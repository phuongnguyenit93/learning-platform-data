# Đo tốc độ ingest, thời gian phản hồi và tỷ lệ bị từ chối

Khi ghi dữ liệu vào Elasticsearch, chỉ nhìn số document đã gửi hoặc thời gian chạy tổng thể sẽ không cho biết cụm đang xử lý tốt đến đâu. Một phép đo hữu ích cần trả lời đồng thời ba câu hỏi: hệ thống chấp nhận được bao nhiêu thao tác ghi trong một giây, mỗi yêu cầu mất bao lâu để hoàn tất, và có bao nhiêu thao tác bị từ chối do quá tải.

Bài này dùng từ *ingest* theo nghĩa rộng là đưa dữ liệu vào Elasticsearch, bao gồm Bulk API và ingest pipeline nếu pipeline được bật. Các chỉ số pipeline được tách riêng để có thể xác định thời gian hoặc lỗi phát sinh ở bước biến đổi dữ liệu.

## 1. Ba nhóm chỉ số cần theo dõi

| Nhóm | Chỉ số | Cách hiểu |
|---|---|---|
| Tốc độ ghi | Successful operations/s | Số thao tác ghi được xác nhận thành công trong một giây |
| Tốc độ dữ liệu | Successful payload bytes/s | Số byte payload được ghi thành công trong một giây |
| Thời gian phản hồi | p50, p95, p99 bulk latency | Phân vị thời gian từ lúc client gửi một Bulk request đến khi nhận phản hồi |
| Áp lực ghi | Queue, active, rejected | Số tác vụ đang chạy, đang chờ và bị từ chối trong write thread pool |
| Lỗi ghi | Item errors, index failures | Lỗi mapping, validation, conflict hoặc lỗi xử lý khác |
| Ingest pipeline | Count, time, failed, current | Số lần chạy, thời gian xử lý, số lần lỗi và số lần đang chạy của pipeline |

### Throughput

Throughput cho biết hệ thống xử lý được bao nhiêu thao tác ghi trong một đơn vị thời gian:

```text
successful_ops_per_second =
    số thao tác ghi thành công / thời gian đo (giây)
```

Với workload ghi document, có thể báo cáo thêm document/second. Nếu workload gồm cả index, update và delete, hãy ghi rõ đang đếm loại thao tác nào. Không gộp các loại thao tác khác nhau vào một con số mà không mô tả cách đếm.

Để đo tốc độ dữ liệu:

```text
successful_payload_bytes_per_second =
    tổng byte payload của thao tác thành công / thời gian đo (giây)
```

Số byte nên lấy từ client hoặc load generator, nơi biết chính xác kích thước request. Dung lượng segment hoặc `store.size_in_bytes` của Elasticsearch không phải số byte đầu vào: dữ liệu được nén, tạo segment, merge và nhân bản theo replica.

### Response time

Với Bulk API, một HTTP response đại diện cho cả batch. Hãy đo thời gian round-trip của từng Bulk request ở phía client và lưu histogram để tính:

- **p50**: một nửa số request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p95**: 95% số request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99**: 99% số request hoàn tất trong thời gian này hoặc nhanh hơn.

p95 và p99 cho thấy độ trễ ở phần đuôi mà giá trị trung bình thường che khuất. Ghi kèm số document và kích thước byte của mỗi batch vì batch lớn thường có latency cao hơn batch nhỏ. Nếu cần đo thời gian xử lý từ lúc ứng dụng nhận sự kiện đến lúc xác nhận cho người gọi, hãy đo thêm end-to-end latency ở tầng ứng dụng; Bulk request latency không bao gồm toàn bộ thời gian chờ trong hàng đợi của ứng dụng.

### Rejection rate

Rejection là thao tác ghi bị Elasticsearch từ chối khi một thành phần không thể tiếp nhận thêm công việc, thường do write thread pool hoặc indexing pressure. Rejection thường xuất hiện dưới dạng HTTP 429 hoặc lỗi item có status 429 và loại lỗi như `es_rejected_execution_exception`.

```text
rejection_rate_percent =
    số thao tác bị từ chối / tổng số thao tác đã thử gửi × 100
```

Với Bulk request bị HTTP 429 ở cấp request, tính toàn bộ document trong batch là các thao tác bị từ chối ở lần thử đó. Với phản hồi Bulk có `errors: true`, đếm riêng từng item có status 429.

Nếu client retry, hãy lưu cả số lần thử và kết quả cuối cùng. Rejection rate theo lần thử phản ánh áp lực mà Elasticsearch đã gặp, kể cả khi retry sau đó thành công. Tỷ lệ lỗi cuối cùng sau retry là một chỉ số khác, phản ánh số thao tác không hoàn tất được. Hai tỷ lệ này trả lời hai câu hỏi khác nhau.

## 2. Thu thập số liệu từ client và Elasticsearch

Không có một API phía server nào thay thế được toàn bộ số liệu phía client. Client biết request bắt đầu và kết thúc lúc nào, batch có bao nhiêu document, kích thước payload bao nhiêu byte, và thao tác nào đã được xác nhận thành công. Elasticsearch cung cấp bộ đếm nội bộ để kiểm chứng throughput và tìm nguyên nhân gây nghẽn.

Sơ đồ các điểm đo:

```mermaid
flowchart LR
    LG[Load generator hoặc ứng dụng] -->|Bulk NDJSON| ES[Elasticsearch]
    LG --> CM[Client metrics: throughput, latency, item status]
    ES --> IS[Index stats: index_total, index_failed]
    ES --> TP[Thread pool: active, queue, rejected]
    ES --> IP[Indexing pressure]
    ES --> ING[Ingest pipeline stats]
    CM --> R[Báo cáo phép đo]
    IS --> R
    TP --> R
    IP --> R
    ING --> R
```

### Đo ở phía client

Với mỗi Bulk request, nên ghi ít nhất:

- Thời điểm bắt đầu và thời điểm nhận response, dùng đồng hồ monotonic để tính duration.
- Số document hoặc thao tác trong batch.
- Kích thước NDJSON theo byte.
- HTTP status, thời gian round-trip và số lần retry.
- Số item thành công, item bị từ chối (429), item lỗi dữ liệu (ví dụ 400), conflict (ví dụ 409) và các lỗi còn lại.
- Số thao tác đang chờ trong hàng đợi của ứng dụng, nếu ứng dụng có queue.

Dùng histogram cho latency thay vì chỉ ghi trung bình. Ghi nhãn theo workload, index, kích thước batch và mức concurrency để có thể so sánh các lần chạy. Tránh đưa document ID hoặc giá trị dữ liệu cá nhân vào metric label vì chúng tạo cardinality cao và có thể làm lộ dữ liệu.

Ví dụ gửi một batch bằng curl:

```bash
curl -sS -X POST "$ES_URL/orders/_bulk" \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary @batch.ndjson \
  -w '\nhttp_code=%{http_code} total_time_s=%{time_total}\n'
```

File `batch.ndjson` phải dùng định dạng NDJSON: mỗi action và document nằm trên một dòng riêng, và file kết thúc bằng ký tự newline. Lệnh trên hữu ích để kiểm tra một batch và quan sát thời gian của request. Để có p50/p95/p99 đáng tin cậy, cần thu thập duration của nhiều request từ load generator hoặc ứng dụng rồi tính histogram trên toàn bộ cửa sổ đo.

### Đọc index statistics

API index stats cung cấp bộ đếm tích lũy về hoạt động indexing:

```http
GET /orders/_stats/indexing?filter_path=indices.*.primaries.indexing.index_total,indices.*.primaries.indexing.index_time_in_millis,indices.*.primaries.indexing.index_failed,indices.*.primaries.indexing.index_current
```

Các field thường dùng:

- `index_total`: tổng số thao tác index được ghi nhận.
- `index_time_in_millis`: tổng thời gian xử lý indexing tích lũy.
- `index_failed`: số thao tác index thất bại.
- `index_current`: số thao tác indexing đang được xử lý tại thời điểm lấy mẫu.

Dùng phần `primaries` khi muốn theo dõi hoạt động trên primary shard. Phần `total` bao gồm cả primary và replica, vì vậy không thể so sánh trực tiếp với số document ứng dụng gửi nếu chưa thống nhất cách đếm.

Các bộ đếm này là giá trị tích lũy. Lấy snapshot ở đầu và cuối cửa sổ đo rồi tính delta. Không lấy giá trị hiện tại làm throughput tức thời. Nếu node khởi động lại, index bị xóa hoặc counter bị reset trong cửa sổ đo, hãy loại bỏ cửa sổ đó hoặc chia thành các khoảng hợp lệ.

### Theo dõi write thread pool

Lấy thống kê thread pool trên các node:

```http
GET /_nodes/stats/thread_pool?filter_path=nodes.*.name,nodes.*.thread_pool.*.active,nodes.*.thread_pool.*.queue,nodes.*.thread_pool.*.rejected,nodes.*.thread_pool.*.completed
```

Quan sát các field:

- `active`: số worker đang thực thi tác vụ.
- `queue`: số tác vụ đang chờ.
- `rejected`: tổng số tác vụ đã bị từ chối kể từ khi node khởi động.
- `completed`: tổng số tác vụ đã hoàn tất.

Trong các phiên bản Elasticsearch hiện đại, write thread pool thường là nơi cần xem khi điều tra indexing. Tên pool có thể thay đổi theo phiên bản và loại tác vụ; truy vấn toàn bộ `thread_pool.*` trước, sau đó xác định pool liên quan đến thao tác ghi trên cụm đang chạy. Không giả định mọi phiên bản đều có cùng danh sách pool.

`queue` và `active` là ảnh chụp tại thời điểm truy vấn. `rejected` và `completed` là counter tích lũy; cần tính delta giữa hai snapshot. Một queue ngắn tại thời điểm lấy mẫu không chứng minh rằng trước đó không có nghẽn.

Lưu ý đơn vị đếm: `thread_pool.rejected` đếm task bị từ chối, không nhất thiết đếm số document. Một task có thể đại diện cho cả Bulk request chứa nhiều item. Dùng kết quả item phía client để tính rejection rate theo document/thao tác; dùng thread-pool counter để theo dõi áp lực ở phía server.

### Theo dõi indexing pressure

Indexing pressure giúp quan sát bộ nhớ mà Elasticsearch sử dụng cho hoạt động ghi và số lần từ chối do áp lực bộ nhớ:

```http
GET /_nodes/stats/indexing_pressure
```

Theo dõi bộ nhớ hiện tại, giới hạn bộ nhớ và các counter rejection ở coordinating, primary và replica nếu phiên bản đang dùng cung cấp các field đó. Khi 429 tăng nhưng write queue không tăng tương ứng, indexing pressure là một nơi cần kiểm tra.

### Theo dõi ingest pipeline

Nếu request đi qua ingest pipeline, lấy thống kê pipeline ở cấp node:

```http
GET /_nodes/stats/ingest
```

Các chỉ số tổng quát gồm số lần xử lý, thời gian xử lý tích lũy, số lần đang xử lý và số lần thất bại. Dùng delta của counter trong cùng cửa sổ đo. Nếu throughput giảm đồng thời thời gian pipeline tăng, hãy kiểm tra processor tốn CPU hoặc thao tác gọi dịch vụ bên ngoài trong pipeline.

## 3. Quy trình thực hiện một phép đo có thể lặp lại

### Chuẩn bị workload

Trước khi chạy, ghi lại cấu hình ảnh hưởng trực tiếp đến tốc độ ghi:

- Phiên bản Elasticsearch, số node và vai trò node.
- Số primary shard, số replica và cách phân bổ shard.
- Mapping, analyzer, ingest pipeline và kích thước document.
- `refresh_interval`, chính sách refresh và yêu cầu về độ mới dữ liệu.
- Cấu hình phần cứng, dung lượng đĩa, loại storage, heap và giới hạn tài nguyên.
- Mức tải search hoặc tác vụ nền đang chạy cùng thời điểm.

Dùng dữ liệu đại diện cho production về kích thước, phân bố field, mapping và tỷ lệ document mới so với update. Nếu dùng dữ liệu nhỏ hoặc lặp lại một vài ID, kết quả có thể không đại diện cho workload thật.

Giữ cấu hình cụm và dataset giống nhau giữa các lần so sánh. Nếu thay đổi replicas, refresh interval, pipeline hoặc mapping, ghi lại thay đổi đó trong kết quả vì mỗi thay đổi có thể làm throughput và latency khác đi.

### Chạy warm-up và cửa sổ đo

Một lần chạy nên có ba giai đoạn:

1. **Warm-up:** gửi tải để JVM, cache, kết nối và các thành phần liên quan đi vào trạng thái ổn định. Không đưa giai đoạn này vào kết quả chính.
2. **Steady state:** giữ tốc độ gửi và concurrency ổn định trong một khoảng đủ dài để quan sát cả indexing lẫn segment merge.
3. **Cooldown:** dừng gửi dữ liệu, quan sát queue giảm và ghi nhận thời gian hệ thống xử lý hết công việc còn tồn đọng.

Ở đầu và cuối giai đoạn steady state, chụp cùng một nhóm API stats. Cùng lúc, client ghi histogram latency, số document thành công, số lần thử, số byte và từng loại lỗi. Đồng bộ timestamp giữa hệ thống đo và máy chủ để đối chiếu log dễ hơn.

### Thay đổi tải có kiểm soát

Bắt đầu với concurrency thấp và batch vừa phải, sau đó tăng từng bước. Có thể dùng batch cỡ vài MB làm điểm bắt đầu thử nghiệm, nhưng kích thước phù hợp phụ thuộc vào document, mapping, pipeline, mạng và cụm. Tăng kích thước batch dần cho đến khi throughput không còn cải thiện hoặc latency/rejection tăng rõ rệt.

Sau khi tìm được batch size hợp lý, tăng số request đồng thời theo từng nấc. Mỗi lần chỉ thay đổi một yếu tố để biết nguyên nhân của kết quả. Dừng tăng tải khi rejection tăng liên tục, queue không thoát được hoặc p95/p99 vượt mục tiêu dịch vụ.

Không gọi refresh sau mỗi batch trong phép đo throughput thông thường. Giữ chính sách refresh giống production; nếu thử thay đổi `refresh_interval`, hãy ghi nhận đó là một cấu hình thử nghiệm riêng và chỉ áp dụng khi yêu cầu độ mới dữ liệu cho phép. Tương tự, không tắt replica trong bài đo nếu mục tiêu là dự báo hiệu năng của cụm production đang chạy replica.

## 4. Tính delta và đọc kết quả

Giả sử lấy hai snapshot cách nhau 120 giây:

| Counter | Đầu cửa sổ | Cuối cửa sổ | Delta |
|---|---:|---:|---:|
| `primaries.indexing.index_total` | 1.000.000 | 3.400.000 | 2.400.000 |
| `primaries.indexing.index_failed` | 12 | 132 | 120 |
| `write.rejected` trên các node | 40 | 1.240 | 1.200 |

Trong cửa sổ này, Elasticsearch ghi nhận thêm 2.400.000 thao tác index ở primary, 120 thao tác index thất bại và 1.200 lần write task bị từ chối. Throughput theo counter index là:

```text
2.400.000 / 120 = 20.000 thao tác index/giây
```

Đây là throughput theo counter server. Báo cáo số thao tác được client xác nhận thành công riêng từ Bulk item response; hai con số có thể khác nhau do retry, lỗi, loại thao tác, replica và thời điểm lấy snapshot. Không tự động lấy `index_total - index_failed` làm số document thành công ở client nếu chưa xác nhận semantics của counter trong phiên bản và workload đang dùng.

Nếu client ghi nhận 2.400.000 thao tác đã thử gửi trong cùng cửa sổ và 1.200 thao tác bị từ chối, rejection rate theo lần thử là:

```text
1.200 / 2.400.000 × 100 = 0,05%
```

Khi có retry, mẫu số phải đếm mọi thao tác ở mọi lần thử nếu đang tính rejection rate theo lần thử. Nếu muốn tính tỷ lệ thao tác cuối cùng thất bại, mẫu số chỉ gồm số thao tác logic ban đầu và tử số là số thao tác vẫn thất bại sau khi retry kết thúc. Hãy ghi rõ cách tính trong dashboard.

Latency được tính từ histogram ở client. Ví dụ một cửa sổ đo có p50 = 80 ms, p95 = 240 ms và p99 = 620 ms. Điều này cho thấy phần lớn batch hoàn tất nhanh, nhưng một phần nhỏ request có độ trễ cao. Cần đối chiếu các request chậm với batch size, concurrency, node nhận request và thời điểm queue tăng để tìm nguyên nhân.

## 5. Diễn giải các dấu hiệu thường gặp

| Quan sát | Khả năng cần kiểm tra | Hướng xử lý thử nghiệm |
|---|---|---|
| Throughput tăng, p95 ổn định, rejection gần 0 | Cụm còn khả năng tiếp nhận tải | Tăng tải từng bước để tìm điểm bão hòa |
| Queue và rejected tăng, p95/p99 tăng | Write pool bị quá tải hoặc có backpressure | Giảm concurrency, giảm batch size, thêm exponential backoff có jitter |
| Throughput đứng yên, rejection thấp, CPU hoặc disk cao | Nút thắt ở CPU, storage, merge hoặc pipeline | Đối chiếu node nóng, disk latency, merge và pipeline time |
| p95 tăng nhưng queue thấp | Batch lớn, mạng, coordinating node hoặc pipeline chậm | Phân nhóm latency theo kích thước batch và node |
| HTTP 200 nhưng Bulk response có `errors: true` | Một hoặc nhiều item thất bại trong batch | Đếm lỗi từng item và phân loại theo status/error type |
| 429 tăng nhưng write queue không rõ ràng | Indexing pressure hoặc một cơ chế giới hạn khác | Kiểm tra indexing pressure và nội dung lỗi trả về |
| Throughput giảm sau một thời gian chạy | Segment merge, GC, disk saturation hoặc tải nền | Kéo dài phép đo, theo dõi merge/GC/disk và so sánh sau warm-up |

Không kết luận chỉ từ một metric. Ví dụ, `queue = 0` ở một lần chụp không loại trừ việc queue đã tăng trước đó; `rejected` là counter tích lũy nên phải xem delta. Một Bulk response có HTTP 200 cũng không đảm bảo mọi item đều thành công.

## 6. Phân loại lỗi để không nhầm rejection với lỗi dữ liệu

Bulk API trả kết quả cho từng item. Một response có thể có HTTP status 200 nhưng trường `errors` là `true`, nghĩa là cần đọc từng item:

```json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "order-101",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "order-102",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution"
        }
      }
    },
    {
      "index": {
        "_id": "order-103",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field"
        }
      }
    }
  ]
}
```

Phân loại tối thiểu:

- **2xx:** item được chấp nhận thành công.
- **429:** item hoặc request bị từ chối do backpressure; có thể retry có kiểm soát.
- **400:** thường là lỗi dữ liệu hoặc mapping; sửa dữ liệu/mapping trước khi gửi lại.
- **409:** conflict; xử lý theo semantics của thao tác và yêu cầu nghiệp vụ.
- **5xx hoặc lỗi mạng:** điều tra trạng thái cụm và tính an toàn của retry.

Không retry vô hạn mọi lỗi. Với 429, dùng exponential backoff kèm jitter và giới hạn số lần retry để giảm áp lực. Với 400, retry nguyên payload thường không giải quyết được lỗi. Khi timeout hoặc mất kết nối, client có thể không biết server đã xử lý request hay chưa; dùng ID ổn định và semantics ghi phù hợp để hạn chế ghi trùng khi retry.

Không cộng `thread_pool.rejected`, indexing pressure rejection và số HTTP 429 thành một tổng duy nhất nếu chúng cùng phản ánh một thao tác bị từ chối. Chọn một nguồn làm số liệu rejection chính, thường là item/request result phía client, rồi dùng counter phía server để kiểm chứng và tìm vị trí phát sinh.

## 7. Dùng số liệu để tối ưu

Sau khi có baseline, tối ưu theo một vòng lặp có kiểm soát:

1. **Xác định mục tiêu:** đặt ngưỡng throughput tối thiểu, p95/p99 tối đa và rejection rate chấp nhận được theo yêu cầu dịch vụ.
2. **Tìm batch size:** tăng dần kích thước batch, giữ concurrency ổn định và theo dõi throughput cùng latency.
3. **Tìm concurrency:** giữ batch size đã chọn, tăng số request đồng thời đến khi throughput bão hòa hoặc dấu hiệu quá tải xuất hiện.
4. **Điều chỉnh backpressure:** nếu 429 tăng, giảm tốc độ gửi, giảm concurrency và dùng exponential backoff có jitter.
5. **Tìm nút thắt:** đối chiếu CPU, heap/GC, disk latency, shard distribution, merge, ingest pipeline và tải search chạy đồng thời.
6. **Lặp lại:** chạy nhiều lần với cùng dataset và cấu hình; báo cáo median của các lần chạy cùng khoảng dao động, thay vì chọn một lần chạy tốt nhất.

Nếu pipeline có processor tốn thời gian, đo riêng pipeline stats trước khi thay đổi cấu hình shard. Nếu một node hoặc shard nhận phần lớn write traffic, kiểm tra routing key và phân bố dữ liệu. Nếu storage hoặc merge là nút thắt, tăng concurrency thường chỉ làm queue và latency xấu thêm.

Các thay đổi như tăng `refresh_interval`, điều chỉnh replica hoặc thay đổi số primary shard có thể cải thiện throughput trong một số workload nhưng cũng ảnh hưởng độ mới dữ liệu, khả năng chịu lỗi, phân bố tải và chi phí vận hành. Thực hiện từng thay đổi riêng, ghi lại cấu hình trước/sau và kiểm tra lại các yêu cầu của ứng dụng.

## 8. Mẫu báo cáo cho mỗi lần benchmark

| Thuộc tính | Giá trị cần ghi |
|---|---|
| Thời gian và thời lượng | Thời điểm bắt đầu/kết thúc, số giây steady state |
| Cấu hình cụm | Phiên bản, node, primary/replica, tài nguyên |
| Workload | Số document, kích thước trung bình, mapping, pipeline, tỷ lệ index/update |
| Load generator | Batch size, concurrency, số client, retry policy |
| Throughput | Successful operations/s và payload bytes/s |
| Latency | p50, p95, p99 của Bulk request; nếu có, end-to-end latency |
| Rejection | Số lần thử, số thao tác bị từ chối, rejection rate |
| Lỗi cuối cùng | Số item lỗi theo HTTP status và error type |
| Server counters | Delta index_total, index_failed, thread-pool rejected/completed |
| Áp lực tài nguyên | Queue, indexing pressure, CPU, heap/GC, disk và merge |
| Kết luận | Điểm bão hòa, nút thắt quan sát được và thay đổi đã thử |

Trước khi so sánh hai lần chạy, xác nhận chúng dùng cùng dataset, cùng cách đếm, cùng thời lượng steady state và cùng cấu hình cụm. Nếu một lần chạy có search traffic, refresh policy hoặc replica khác lần còn lại, ghi rõ khác biệt đó trong báo cáo.

## 9. Những sai lệch cần tránh

- Dùng thời gian của một Bulk request để đại diện cho p95/p99 của toàn bộ workload.
- Chỉ xem HTTP status của Bulk request mà bỏ qua status từng item.
- Lấy counter tích lũy làm throughput mà không tính delta.
- Cộng các nguồn rejection có thể đang đếm cùng một sự kiện.
- Dùng dung lượng store tăng thêm làm số byte payload đã ingest.
- Dùng `index_time_in_millis` chia cho thời gian benchmark để suy ra request latency. Đây là thời gian xử lý tích lũy ở phía Elasticsearch, không phải round-trip latency của client.
- Đo quá ngắn nên chưa thấy tác động của refresh, segment merge, GC hoặc tải nền.
- Thay nhiều tham số cùng lúc khiến không xác định được thay đổi nào tạo ra kết quả.
- Không ghi nhận retry, dẫn đến throughput và rejection rate không thể giải thích.

Một benchmark tốt phải cho phép người khác chạy lại với cùng workload, đối chiếu được số liệu client với counter Elasticsearch và giải thích được vì sao throughput, latency hoặc rejection thay đổi.

