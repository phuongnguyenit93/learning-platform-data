# Đánh giá nút thắt ở cơ sở dữ liệu, hàng đợi hoặc dịch vụ bên ngoài

## 1. Vì sao phải tìm đúng nút thắt trước khi mở rộng?

Khi ứng dụng xử lý chậm, tăng số Pod thường là phản xạ đầu tiên. Với workload chạy trên Kubernetes, có thể tăng replica, dùng Horizontal Pod Autoscaler (HPA) hoặc bổ sung node. Cách này chỉ cải thiện thông lượng nếu tầng ứng dụng thực sự là nơi giới hạn khả năng xử lý.

Một request thường đi qua nhiều thành phần: ingress, API, connection pool, database, queue, consumer và dịch vụ bên ngoài. Nếu database đã chạm giới hạn kết nối hoặc một API bên ngoài đang rate-limit, tăng replica của API có thể làm số request đồng thời tới dependency tăng mạnh hơn. Hệ thống khi đó tốn thêm CPU và memory nhưng độ trễ tổng thể tiếp tục tăng.

Bài toán cần giải quyết là xác định **thành phần nào đang giới hạn thông lượng hoặc làm tăng độ trễ**, sau đó chọn cách xử lý phù hợp:

- Tăng năng lực ở chính thành phần đang bão hòa.
- Giảm lượng công việc hoặc chi phí xử lý trên mỗi request.
- Điều tiết tốc độ gửi việc tới dependency.
- Tách workload, cache hoặc xử lý bất đồng bộ khi phù hợp.
- Giới hạn mở rộng tầng gọi để không khuếch đại quá tải ở tầng dưới.

Trong module điều phối container, Kubernetes giúp điều chỉnh số Pod và tài nguyên. Nhưng quyết định scale cần dựa trên số liệu của toàn bộ đường đi request, bao gồm database, hàng đợi và dịch vụ bên ngoài.

## 2. Nhìn toàn bộ đường đi của request

Một dịch vụ có thể có nhiều tầng và mỗi tầng có năng lực khác nhau:

```mermaid
flowchart LR
    U[Client] --> I[Ingress / Gateway]
    I --> A[API Pods]
    A --> P[Connection pool]
    P --> D[(Database)]
    A --> Q[Message queue]
    Q --> C[Consumer Pods]
    C --> D
    A --> X[External service]
```

Ví dụ API có thể xử lý 2.000 request/giây khi chỉ đọc cache. Nhưng nếu mỗi request cần một truy vấn database và database chỉ duy trì ổn định 700 truy vấn/giây ở độ trễ mục tiêu, thông lượng hữu ích của API sẽ bị giới hạn bởi database. Tương tự, API có thể nhận message nhanh hơn consumer xử lý; queue sẽ tích lũy backlog.

Cần phân biệt ba đại lượng:

- **Throughput:** số request, transaction hoặc message hoàn thành trong một đơn vị thời gian.
- **Latency:** thời gian từ lúc bắt đầu tới khi hoàn thành; nên theo dõi p50, p95 và p99 thay vì chỉ trung bình.
- **Concurrency:** số thao tác đang được xử lý đồng thời.

Khi một thành phần tiến gần giới hạn, thời gian chờ thường tăng nhanh trước khi throughput giảm rõ rệt. Vì vậy, chỉ nhìn CPU trung bình hoặc số request nhận vào là không đủ.

### Luật Little và backlog

Trong một hệ thống ổn định, định luật Little mô tả quan hệ:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): tốc độ công việc đến/hoàn thành trung bình trong trạng thái ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Nếu tốc độ đến vượt tốc độ xử lý trong một khoảng đủ dài, hệ thống không còn trạng thái ổn định và backlog tăng. Một queue có thể hấp thụ burst ngắn, nhưng không thể giải quyết tình trạng tải vào liên tục lớn hơn năng lực xử lý.

Ví dụ, consumer xử lý 800 message/giây trong khi producer gửi 1.000 message/giây. Backlog tăng xấp xỉ 200 message mỗi giây. Tăng consumer chỉ có ích nếu database, API hoặc tài nguyên mà consumer phụ thuộc vẫn còn capacity.

## 3. Các dấu hiệu giúp khoanh vùng bottleneck

Theo dõi số liệu theo từng tầng và cùng một khoảng thời gian. Một chỉ số đơn lẻ hiếm khi đủ để kết luận.

| Tầng | Chỉ số cần xem | Dấu hiệu có thể chỉ ra nút thắt |
|---|---|---|
| API / ứng dụng | Request rate, p95/p99, in-flight requests, CPU, throttling, memory, thread/event-loop saturation | Request chờ trong process; CPU hoặc concurrency chạm giới hạn |
| Connection pool | Pool size, active/idle, pending acquire, wait time, timeout | Request chờ lấy connection dù database chưa dùng hết CPU |
| Database | Active connections, connection limit, query latency, lock wait, deadlock, CPU, IOPS, disk latency, replication lag | Query chậm, lock contention hoặc tài nguyên DB bão hòa |
| Queue | Queue depth, oldest message age, enqueue/dequeue rate, consumer lag, retry/DLQ count | Tốc độ xử lý thấp hơn tốc độ gửi việc |
| Consumer | Processing rate, processing time, in-flight, error/retry, CPU/memory, downstream wait | Consumer chậm do xử lý hoặc đang đợi dependency |
| External service | Latency, timeout, 429/5xx, quota, concurrent request, circuit breaker state | Provider giới hạn tốc độ hoặc không đáp ứng |
| Kubernetes | Desired/Ready replicas, Pending Pods, HPA decisions, node allocatable, restarts, events | Tầng ứng dụng thiếu Pod hoặc không thể schedule thêm |

Khi phân tích, đối chiếu cùng timestamp giữa request latency, pool wait, database query time, queue age và external API latency. Ví dụ:

- API p99 tăng, pool acquire wait tăng, database query latency ổn định: có thể pool quá nhỏ hoặc connection bị giữ quá lâu.
- API p99 tăng, query latency và lock wait cùng tăng: nghiêng về bottleneck ở database.
- API phản hồi nhanh nhưng queue oldest age tăng: producer đang đẩy việc nhanh hơn consumer xử lý.
- Consumer processing time tăng cùng external API p99 và 429: dependency bên ngoài có thể là giới hạn.
- CPU API thấp nhưng in-flight requests cao và request đang chờ external API: scale API theo CPU có thể không giải quyết được vấn đề.

## 4. Đánh giá bottleneck ở cơ sở dữ liệu

Database thường giới hạn ứng dụng qua kết nối, CPU, I/O, khóa, transaction hoặc năng lực replication. Không nên mặc định mọi truy vấn chậm đều do thiếu CPU.

### 4.1. Connection pool và giới hạn kết nối

Ứng dụng thường dùng connection pool để tái sử dụng kết nối thay vì mở kết nối mới cho từng request. Pool quá nhỏ có thể khiến request chờ lấy connection. Pool quá lớn có thể làm database phải quản lý quá nhiều session, tăng memory, context switching và contention.

Một điều quan trọng trong môi trường Kubernetes: số connection tiềm năng thường tăng theo số replica ứng dụng.

Ví dụ:

- HPA có thể scale API từ 4 lên 20 Pod.
- Mỗi Pod cấu hình pool tối đa 30 connection.
- Nếu tất cả Pod đều mở hết pool, API có thể yêu cầu tới 600 connection, chưa tính worker, migration job, monitoring và các service khác.

Công thức ước lượng giới hạn kết nối tiềm năng:

\[
C_{\text{app}} = R_{\max} \times P_{\max}
\]

Trong đó \(R_{\max}\) là số replica tối đa và \(P_{\max}\) là pool tối đa mỗi Pod. Tổng kết nối tới database còn phải cộng các workload khác và phần dành cho quản trị/hệ thống.

Ví dụ Deployment có HPA tối đa 16 replica và pool tối đa 20:

\[
16 \times 20 = 320 \text{ connections}
\]

Nếu database chỉ cho phép 250 kết nối ứng dụng, cấu hình này có thể gây quá tải khi HPA scale lên. Cần đặt pool và giới hạn replica dựa trên ngân sách kết nối chung, không chỉ dựa trên một Pod.

### 4.2. Phân biệt pool exhaustion với database saturation

| Quan sát | Khả năng | Hướng kiểm tra |
|---|---|---|
| Pool active chạm max, pending acquire tăng; DB CPU thấp, query nhanh | Pool nhỏ, connection bị giữ lâu hoặc leak | Thời gian giữ connection, transaction chưa commit, code path |
| Pool active cao, DB CPU cao và query latency tăng | Database thực sự bão hòa hoặc truy vấn đắt | Query plan, CPU, I/O, index, số truy vấn |
| DB connection chạm limit, nhiều connection idle | Pool tổng quá lớn hoặc pool không tái sử dụng hiệu quả | Tổng pool theo replica, idle timeout, proxy/pooler |
| Lock wait tăng, CPU chưa cao | Transaction tranh chấp cùng dữ liệu | Lock graph, transaction duration, access pattern |
| Disk latency/IOPS cao | Storage là nút thắt | I/O profile, index, vacuum/checkpoint, storage tier |
| Replication lag tăng | Replica không theo kịp hoặc liên kết replication chậm | WAL/binlog rate, network, replica apply rate |

Một pool bị đầy không tự động chứng minh database đã hết năng lực. Có thể ứng dụng giữ connection trong lúc gọi dịch vụ bên ngoài hoặc thực hiện công việc không cần database. Hãy kiểm tra thời gian connection được mượn và thời gian thực thi query riêng biệt.

### 4.3. Query, lock và transaction

Các nguyên nhân thường gặp:

- Truy vấn thiếu index hoặc dùng index không phù hợp.
- N+1 query khiến một request phát sinh quá nhiều round trip.
- Transaction giữ lock lâu do thực hiện logic ngoài database trước khi commit.
- Nhiều worker cập nhật cùng một row hoặc key nóng.
- Truy vấn quét bảng lớn, sort/hash spill ra disk.
- Batch quá lớn làm tăng lock duration, WAL hoặc transaction log.
- Read replica bị lag hoặc query phân phối không phù hợp.

Cách kiểm tra:

1. Xác định nhóm query chiếm nhiều thời gian hoặc nhiều lượt thực thi.
2. Đo riêng execution time và thời gian chờ connection.
3. Xem execution plan bằng công cụ phù hợp của database.
4. Kiểm tra lock wait, deadlock, transaction age và query đang chạy.
5. Đối chiếu IOPS, disk latency, buffer/cache behavior và replication lag.
6. Thử tối ưu query/index hoặc rút ngắn transaction trước khi tăng replica ứng dụng.

Không chạy `EXPLAIN ANALYZE` trên query ghi hoặc truy vấn nặng ở production nếu chưa hiểu tác động; một số hệ quản trị thực thi câu lệnh khi dùng tùy chọn này. Dùng bản sao dữ liệu, staging hoặc phương pháp quan sát an toàn khi cần.

### 4.4. Hướng xử lý khi database là bottleneck

- Tối ưu query, index và transaction trước khi tăng số caller.
- Đặt pool size theo ngân sách connection tổng của database.
- Cân nhắc connection pooler/proxy nếu phù hợp với database và transaction semantics.
- Cache dữ liệu đọc nhiều, ít thay đổi nếu yêu cầu nhất quán cho phép.
- Dùng read replica cho workload đọc khi database hỗ trợ và ứng dụng chấp nhận replication lag.
- Tách read/write hoặc workload OLTP/analytics để giảm tranh chấp.
- Điều tiết concurrency của API và consumer để giữ database trong vùng ổn định.
- Scale vertical hoặc nâng storage tier khi đã xác định CPU/RAM/I/O là giới hạn và phương án đó phù hợp.
- Chỉ sharding/partition dữ liệu khi đã hiểu key distribution, cross-shard query và chi phí vận hành.

Tăng API replica trong lúc database bão hòa thường chỉ làm số connection, query và lock contention tăng. Đây là ví dụ điển hình của scaling sai tầng.

## 5. Đánh giá bottleneck ở hàng đợi

Queue tách tốc độ nhận việc khỏi tốc độ xử lý. Điều này giúp hấp thụ burst, nhưng backlog sẽ tăng nếu consumer không theo kịp producer.

### 5.1. Đọc queue bằng nhiều chỉ số

Không chỉ xem queue depth. Cần theo dõi:

- **Queue depth:** số message đang chờ.
- **Oldest message age:** tuổi của message cũ nhất; phản ánh mức trễ thực tế.
- **Enqueue rate:** tốc độ producer gửi message.
- **Dequeue/ack rate:** tốc độ consumer hoàn tất message.
- **Consumer lag:** độ chênh giữa vị trí producer và consumer, nếu hệ thống queue cung cấp khái niệm này.
- **Processing time:** thời gian xử lý một message.
- **In-flight/unacked:** message đã giao nhưng chưa được acknowledge.
- **Retry và dead-letter rate:** message lỗi lặp lại hoặc bị chuyển vào DLQ.

Một queue depth cao nhưng oldest age thấp có thể là burst vừa xảy ra và consumer đang xử lý tốt. Ngược lại, depth nhỏ nhưng oldest age tăng liên tục có thể báo hiệu một số message bị kẹt hoặc consumer không xử lý được một partition.

### 5.2. Ước lượng thời gian drain backlog

Nếu backlog hiện tại là \(B\), tốc độ xử lý bền vững là \(\mu\) và tốc độ message mới đến là \(\lambda\), khi \(\mu > \lambda\), thời gian gần đúng để xóa backlog là:

\[
T_{\text{drain}} \approx \frac{B}{\mu - \lambda}
\]

Ví dụ backlog 120.000 message, consumer xử lý 1.500 message/giây và producer tiếp tục gửi 900 message/giây:

\[
T_{\text{drain}} \approx \frac{120000}{1500 - 900} = 200 \text{ giây}
\]

Đây là ước lượng khi tốc độ đến và xử lý tương đối ổn định. Nếu consumer lỗi, retry hoặc tải thay đổi, thời gian thực tế có thể dài hơn.

### 5.3. Tăng consumer có luôn tăng throughput?

Không. Khả năng song song bị giới hạn bởi:

- Số partition hoặc shard của queue.
- Mức concurrency mà broker cho phép.
- Thứ tự xử lý bắt buộc theo key/partition.
- CPU, memory và thời gian xử lý của consumer.
- Năng lực database hoặc external service mà consumer gọi.
- Lock contention và giới hạn connection pool ở downstream.

Với queue chia partition, số consumer hữu ích trong một consumer group có thể bị giới hạn bởi số partition. Tăng consumer vượt số partition có thể không tăng throughput; một số consumer sẽ idle. Với queue có thứ tự theo key, cần giữ nguyên thứ tự trong phạm vi key/partition.

Nếu consumer xử lý mỗi message bằng một lần ghi database và database đã bão hòa, tăng consumer sẽ làm nhiều query đồng thời hơn và khiến backlog/latency downstream tệ hơn.

### 5.4. Backpressure và xử lý message lỗi

Backpressure là cơ chế làm chậm hoặc giới hạn producer/consumer khi downstream không theo kịp. Các cách thường dùng:

- Giới hạn số message in-flight trên mỗi consumer.
- Giới hạn concurrency xử lý message.
- Tạm dừng hoặc giảm tốc producer khi queue age vượt ngưỡng.
- Dùng retry có exponential backoff và jitter.
- Đặt giới hạn số lần retry; chuyển message lỗi dai dẳng sang dead-letter queue (DLQ).
- Phân loại lỗi transient và permanent để tránh retry vô ích.
- Dùng idempotency key vì message có thể được giao lại theo delivery semantics của broker.
- Chỉ acknowledge sau khi side effect đã được ghi nhận theo thiết kế transaction phù hợp.

Không dùng retry vô hạn với chu kỳ ngắn. Khi dependency đang lỗi, retry đồng loạt có thể tạo retry storm và làm dịch vụ phục hồi chậm hơn.

## 6. Đánh giá bottleneck ở dịch vụ bên ngoài

Dịch vụ ngoài có thể là payment gateway, identity provider, email/SMS provider, API đối tác, cloud API hoặc hệ thống SaaS. Ứng dụng không kiểm soát trực tiếp capacity của chúng.

### 6.1. Các giới hạn thường gặp

- **Rate limit:** giới hạn số request theo giây/phút, tenant, API key hoặc endpoint.
- **Concurrency limit:** giới hạn số request đang xử lý đồng thời.
- **Quota theo ngày/tháng:** giới hạn tổng lượng sử dụng.
- **Latency tăng:** provider vẫn trả thành công nhưng chậm hơn.
- **Timeout/5xx:** provider quá tải hoặc không sẵn sàng.
- **429 Too Many Requests:** client đã vượt giới hạn hoặc cần giảm tốc theo chính sách provider.
- **Giới hạn payload/connection:** request lớn, TLS handshake hoặc connection churn làm giảm hiệu quả.

Cần phân biệt lỗi provider với lỗi mạng từ cluster tới provider. Kiểm tra DNS, egress, NAT gateway, connection reuse, TLS, proxy và NetworkPolicy nếu có.

### 6.2. Retry có thể khuếch đại quá tải

Giả sử API nhận 1.000 request/giây và mỗi request gọi provider một lần. Nếu provider bắt đầu trả timeout, ứng dụng retry thêm hai lần, tổng số call có thể tăng tới 3.000/giây trong giai đoạn lỗi. Nhiều Pod cùng retry theo lịch giống nhau có thể tạo đợt tải dồn dập.

Thiết kế retry nên:

- Chỉ retry lỗi có khả năng tạm thời; không retry lỗi xác thực hoặc request không hợp lệ.
- Đặt timeout hữu hạn cho từng lần gọi.
- Dùng exponential backoff kèm jitter.
- Tôn trọng `Retry-After` khi provider trả về.
- Giới hạn tổng thời gian và số lần retry theo request.
- Dùng retry budget để retry không chiếm phần lớn capacity.
- Bảo đảm thao tác retry an toàn bằng idempotency key hoặc API semantics phù hợp.

### 6.3. Circuit breaker, bulkhead, cache và fallback

| Cơ chế | Mục đích | Lưu ý |
|---|---|---|
| Circuit breaker | Ngừng gọi dependency tạm thời khi tỷ lệ lỗi vượt ngưỡng; sau đó thử lại có kiểm soát | Cần state closed/open/half-open và ngưỡng phù hợp |
| Bulkhead | Giới hạn concurrency/connection riêng cho từng dependency | Ngăn một provider chiếm hết thread hoặc connection |
| Timeout | Giới hạn thời gian chờ | Phải đặt theo latency budget và deadline toàn request |
| Cache | Giảm số lần gọi provider | Chỉ dùng nếu dữ liệu có thể stale trong giới hạn chấp nhận |
| Fallback | Cho phép chế độ suy giảm khi dependency lỗi | Không trả kết quả giả thành công cho thao tác quan trọng |
| Rate limiter | Điều tiết tốc độ call theo quota | Phối hợp giới hạn toàn service, không chỉ từng Pod |

Circuit breaker không sửa được provider. Nó bảo vệ hệ thống gọi khỏi tiếp tục dồn tải và giúp fail fast. Khi breaker half-open, chỉ gửi số request thử nghiệm giới hạn để tránh một đợt traffic lớn quay lại cùng lúc.

## 7. Timeout và latency budget theo chuỗi dependency

Một request có thể gọi tuần tự nhiều dependency. Nếu mỗi dependency dùng timeout riêng quá lớn, tổng thời gian request có thể vượt SLA của API.

Ví dụ request có deadline 2 giây:

- Xác thực nội bộ: 100 ms.
- Database: 500 ms.
- External payment API: 900 ms.
- Logic và serialization: 200 ms.
- Phần còn lại cho network/retry: 300 ms.

Tổng ngân sách đã là 2 giây. Không nên cho mỗi dependency retry ba lần với timeout 2 giây vì request có thể tồn tại lâu hơn deadline và giữ tài nguyên không cần thiết.

Một số nguyên tắc:

- Truyền deadline/cancellation context xuyên suốt call chain nếu framework hỗ trợ.
- Timeout downstream phải nhỏ hơn thời gian còn lại của request.
- Tránh giữ database connection trong lúc chờ external API.
- Không retry một thao tác đã quá deadline hoặc không rõ trạng thái commit.
- Dùng idempotency để xử lý trường hợp timeout nhưng provider đã thực hiện side effect.

Đặc biệt, timeout không chứng minh thao tác ở phía provider chưa xảy ra. Ví dụ payment API có thể đã trừ tiền nhưng response bị mất. Client cần truy vấn trạng thái hoặc gửi lại cùng idempotency key theo hợp đồng provider.

## 8. Thu thập telemetry để tìm bottleneck

### 8.1. Metrics

Các metric nên gắn với service/dependency và phân biệt thành công, lỗi, timeout, retry. Ví dụ tên metric dưới đây mang tính quy ước, cần điều chỉnh theo hệ thống giám sát:

```text
http_server_requests_total{service="orders-api",status="2xx"}
http_server_request_duration_seconds{service="orders-api"}
db_pool_active_connections{service="orders-api"}
db_pool_pending_acquires{service="orders-api"}
db_query_duration_seconds{database="orders"}
queue_messages_ready{queue="orders"}
queue_oldest_message_age_seconds{queue="orders"}
consumer_messages_processed_total{consumer="orders-worker"}
external_request_duration_seconds{dependency="payment"}
external_requests_total{dependency="payment",status="429"}
```

Theo dõi histogram để tính percentile; không lấy trung bình của percentile từ các Pod rồi coi đó là percentile toàn service. Hệ thống metrics cần aggregate histogram buckets hoặc dùng native histogram phù hợp.

Tránh dùng user ID, order ID, raw URL hoặc message ID làm label có cardinality cao. Những giá trị này phù hợp hơn với trace/log có kiểm soát.

### 8.2. Distributed tracing

Trace giúp nhìn thời gian từng span trong một request:

```text
HTTP POST /orders                 1,420 ms
  validate request                  20 ms
  acquire DB connection             15 ms
  query inventory                   90 ms
  call payment provider           1,180 ms
  persist order                    100 ms
  serialize response                15 ms
```

Trong ví dụ, phần lớn thời gian nằm ở payment provider. Tăng API replica sẽ không làm provider trả nhanh hơn. Cần xem provider latency, quota, retry và khả năng xử lý bất đồng bộ.

Trace cần ghi dependency name, operation, status, retry count và timeout. Không đưa password, token, payment data hoặc payload nhạy cảm vào span attribute.

### 8.3. Log và correlation

Dùng trace ID/request ID để nối log API, consumer và dependency. Log cần cho biết:

- Request/operation nào đang chờ dependency.
- Pool acquire wait và query execution time.
- Số lần retry, lý do retry và backoff.
- Queue message ID ở dạng an toàn hoặc correlation ID.
- External provider status/latency và quota header nếu không nhạy cảm.
- Kết quả circuit breaker và fallback.

Log một lỗi cho mỗi retry có thể tạo noise lớn; nên phân biệt attempt log với final failure và có sampling/rate limit.

## 9. Kubernetes scaling có thể tác động tới dependency như thế nào?

HPA có thể tăng replica dựa trên CPU/memory hoặc custom/external metrics. Tuy nhiên, CPU không phải lúc nào cũng phản ánh bottleneck:

- API Pod chờ database hoặc external API có thể dùng CPU thấp trong khi latency rất cao.
- Consumer CPU thấp nhưng queue oldest age tăng vì database insert bị chậm.
- CPU tăng cao có thể là do retry storm, serialization hoặc xử lý payload lớn; scale thêm Pod có thể tăng tổng retry.
- HPA scale dựa trên queue depth có thể hữu ích cho consumer, nhưng cần giới hạn concurrency và bảo vệ downstream.

HPA dùng resource requests để tính utilization phần trăm cho CPU/memory utilization targets. Nếu requests khai báo không đúng, tín hiệu scale có thể sai hoặc không có utilization phù hợp.

Ví dụ HPA dùng CPU:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
      policies:
        - type: Percent
          value: 50
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
```

Ví dụ này chỉ thể hiện cơ chế HPA; ngưỡng 65% và giới hạn replica cần được xác định bằng load test và ngân sách dependency. Với custom/external metrics, có thể scale consumer theo queue age hoặc backlog, nhưng cần bảo đảm metric adapter, scaling behavior và giới hạn downstream được cấu hình đúng.

KEDA có thể dùng event source/queue metric để kích hoạt scale workload theo backlog. Dù dùng HPA hay KEDA, autoscaling chỉ thay đổi số Pod; nó không tự tăng capacity database hoặc quota của provider.

### Ngăn scale-out gây quá tải tầng dưới

- Đặt `maxReplicas` theo ngân sách connection và request downstream.
- Giới hạn pool/concurrency trên mỗi Pod.
- Dùng bulkhead và rate limiter theo dependency.
- Scale consumer theo backlog nhưng giới hạn số consumer hữu ích theo partition và DB capacity.
- Dùng stabilization window để tránh scale lên/xuống liên tục khi metric dao động.
- Tách HPA cho API và consumer; không dùng một tín hiệu CPU để scale mọi tầng.
- Theo dõi tác động sau mỗi lần scale: throughput hữu ích, p95/p99, error rate và downstream saturation.

## 10. Quyết định scale ở đúng tầng

| Dấu hiệu chính | Nút thắt có thể nằm ở | Hành động nên đánh giá trước |
|---|---|---|
| API CPU cao, event loop/thread pool bão hòa, dependency ổn định | API compute | Tối ưu code/CPU, sau đó scale API replica |
| Pool wait cao nhưng DB query time thấp | Pool hoặc connection lifecycle | Kiểm tra pool size, connection leak, transaction duration |
| DB CPU/I/O/query latency/lock wait cao | Database | Tối ưu query/index/transaction, giới hạn caller, sau đó tăng DB capacity phù hợp |
| Queue age tăng, consumer throughput thấp, DB còn capacity | Consumer compute/concurrency | Tăng consumer có kiểm soát hoặc tối ưu xử lý message |
| Queue age tăng, consumer đang chờ DB và DB bão hòa | Database downstream | Giảm consumer concurrency, xử lý DB bottleneck |
| External 429 tăng và provider latency cao | External provider/quota | Rate limit, backoff, cache, bulkhead, xin quota hoặc thay đổi hợp đồng |
| API p99 tăng, external span chiếm phần lớn thời gian | External dependency | Timeout/deadline, circuit breaker, async/fallback nếu nghiệp vụ cho phép |
| Tất cả tầng đều tăng latency | Tải tổng, network hoặc nhiều bottleneck liên tiếp | Trace end-to-end, kiểm tra network và load pattern |

Một hệ thống có thể có bottleneck nối tiếp: database chậm làm pool đầy, pool đầy làm API chờ, API chờ làm request in-flight tăng và HPA scale. Khi giải quyết bottleneck đầu tiên, bottleneck kế tiếp có thể lộ ra. Vì vậy cần đo lại sau mỗi thay đổi.

## 11. Quy trình điều tra bottleneck trong production

1. **Xác định triệu chứng và phạm vi.** Request nào chậm, endpoint nào, tenant/region nào, từ khi nào? Xác định p95/p99, error rate và throughput.
2. **Kiểm tra thay đổi gần đây.** Deployment, config, HPA, database schema/index, queue consumer, provider quota hoặc network.
3. **Theo trace end-to-end.** Xác định span chiếm nhiều thời gian và dependency nào có wait/retry.
4. **Đối chiếu metrics từng tầng.** API CPU/concurrency, pool wait, DB query/lock/I/O, queue age/lag, external latency/429.
5. **Phân biệt saturation với contention.** Một thành phần có thể chưa dùng hết CPU nhưng đang chờ lock, pool, quota hoặc connection.
6. **Tính tác động của scale-out.** Dự báo tổng connection, consumer concurrency, external calls và chi phí tài nguyên ở số replica tối đa.
7. **Thay đổi một yếu tố có kiểm soát.** Giới hạn concurrency, tối ưu query, điều chỉnh pool hoặc tăng capacity đúng tầng.
8. **Quan sát kết quả.** So sánh throughput hữu ích, p95/p99, error, queue age và downstream saturation trước/sau.
9. **Chuẩn bị rollback.** Nếu lỗi tăng hoặc downstream vượt ngưỡng, quay về cấu hình trước và giữ lại telemetry phục vụ phân tích.

Các lệnh Kubernetes hỗ trợ xác định trạng thái workload:

```bash
# Xem replica và HPA hiện tại
kubectl get deployment orders-api -n production
kubectl get hpa -n production
kubectl describe hpa orders-api -n production

# Xem CPU/memory Pod và node (cần metrics-server)
kubectl top pods -n production
kubectl top nodes

# Xem consumer và Pod
kubectl get deployment orders-worker -n production
kubectl get pods -n production -l app=orders-worker -o wide

# Xem event nếu HPA hoặc Pod không scale/schedule được
kubectl get events -n production --sort-by=.lastTimestamp
```

`kubectl top` chỉ cung cấp usage hiện tại, không thay thế metrics ứng dụng, database hoặc queue. Cần dùng dashboard và tracing của từng dependency để xác định thời gian chờ.

## 12. Load test để tìm giới hạn thực tế

Load test cần mô phỏng hành vi gần với production và đo cả downstream:

- **Baseline:** tải thấp để xác định latency/throughput bình thường.
- **Step load:** tăng tải theo từng mức để thấy điểm p95/p99 bắt đầu tăng nhanh.
- **Ramp test:** tăng dần tải để quan sát khả năng scale và thời gian HPA/cluster autoscaler phản ứng.
- **Soak test:** giữ tải lâu để phát hiện pool leak, queue growth, memory leak hoặc giới hạn quota theo thời gian.
- **Burst test:** mô phỏng đợt traffic tăng ngắn và khả năng queue hấp thụ.
- **Dependency degradation:** thử latency/429/timeout ở môi trường kiểm thử để xác minh backpressure, retry và circuit breaker.

Trong mỗi lượt, ghi lại:

- Offered load (tải gửi vào) và completed throughput (tải hoàn thành).
- p50/p95/p99 latency và error rate.
- Số Pod, CPU/memory, requests/limits và HPA events.
- Pool active/pending, database query/lock/I/O.
- Queue depth, oldest age, consumer lag và DLQ.
- External request rate, latency, quota và retry.
- Tổng connection/concurrency khi đạt số replica tối đa.

Không chỉ tăng tải tới khi hệ thống sập. Cần xác định **vùng vận hành ổn định**: latency còn trong SLO, error thấp, backlog không tăng liên tục và dependency còn headroom.

## 13. Tình huống thực hành: HPA làm database quá tải hơn

Một API `orders-api` có 4 replica, mỗi Pod dùng pool tối đa 25 connection. Database ổn định ở mức 180 connection ứng dụng và đang có 80 connection từ các workload khác. HPA được cấu hình tăng API lên tối đa 12 replica khi CPU vượt 60%.

Khi traffic tăng:

1. HPA tăng API từ 4 lên 12 Pod.
2. Pool tiềm năng tăng từ 100 lên 300 connection.
3. Cộng với 80 connection từ workload khác, tổng nhu cầu tiềm năng lên tới 380, vượt ngân sách database.
4. Pool acquire wait và connection errors tăng; request API giữ lâu hơn.
5. API p99 tăng, in-flight requests tích lũy và retry từ client làm tải tăng thêm.
6. CPU API không nhất thiết tăng tương ứng vì nhiều request đang chờ database.

Phân tích: nút thắt chính nằm ở ngân sách connection/database, còn scale API đã khuếch đại áp lực.

Hướng xử lý:

1. Đặt giới hạn pool tổng theo capacity database và số replica tối đa.
2. Kiểm tra query/transaction và thời gian giữ connection; không giữ connection khi gọi external API.
3. Giảm retry không cần thiết và đặt deadline.
4. Dùng pooler nếu kiến trúc/database hỗ trợ.
5. Đánh giá read replica/cache cho workload đọc phù hợp.
6. Giới hạn HPA maxReplicas hoặc dùng metric phản ánh tải hữu ích thay vì chỉ CPU.
7. Theo dõi DB connection, query latency, API p99 và throughput sau thay đổi.

Nếu sau khi tối ưu connection mà database CPU hoặc I/O vẫn bão hòa, cần đánh giá tăng năng lực database hoặc thay đổi mô hình truy vấn. Chỉ nâng giới hạn connection mà không tăng khả năng xử lý query có thể làm database tệ hơn.

## 14. Tình huống thực hành: queue tăng dù đã tăng consumer

Một queue nhận 2.000 message/giây. Consumer hiện xử lý 1.400 message/giây và queue age tăng. Nhóm vận hành tăng gấp đôi số consumer nhưng throughput chỉ tăng lên 1.450 message/giây; database CPU và lock wait tăng cao.

Phân tích:

- Consumer không phải giới hạn duy nhất.
- Mỗi message cần ghi database; DB đã bão hòa nên thêm consumer làm tăng cạnh tranh lock và query.
- Throughput hữu ích gần như không đổi nhưng chi phí và contention tăng.

Hướng xử lý:

1. Giảm concurrency consumer về mức database xử lý ổn định.
2. Xác định query ghi chậm, lock contention và batch size.
3. Gom batch hoặc tối ưu transaction nếu bảo đảm semantics.
4. Tách partition/key nóng nếu thiết kế queue và thứ tự nghiệp vụ cho phép.
5. Đặt backpressure theo queue age và DB saturation.
6. Chỉ tăng consumer sau khi database còn headroom và load test chứng minh throughput tăng.

Queue có vai trò hấp thụ burst và tách producer/consumer; nó không làm cho database có thêm capacity.

## 15. Checklist trước khi tăng replica

Trước khi thay đổi HPA hoặc replica, hãy trả lời:

- Bottleneck đã được xác định bằng trace và metrics chưa?
- API CPU hay đang chờ pool/database/queue/provider?
- Tổng connection tiềm năng ở số replica tối đa là bao nhiêu?
- Consumer concurrency có vượt partition hoặc DB capacity không?
- External API có quota/rate limit/concurrency limit nào?
- Retry có thể nhân số call lên bao nhiêu khi dependency lỗi?
- Queue oldest age và backlog drain time có nằm trong SLO không?
- Có backpressure, timeout, circuit breaker và idempotency phù hợp không?
- HPA dùng metric nào và có phản ánh tải hữu ích không?
- Node/cluster còn capacity để schedule Pod mới không?
- Đã load test ở mức replica tối đa và kiểm tra downstream chưa?
- Có ngưỡng rollback khi error, p99 hoặc dependency saturation tăng không?

## 16. Nguyên tắc vận hành

- Đo end-to-end và tìm span/chặng giới hạn trước khi scale.
- Theo dõi p95/p99, throughput hoàn thành và concurrency, không chỉ CPU trung bình.
- Tính connection pool và external concurrency theo tổng số replica tối đa.
- Giới hạn caller khi database hoặc provider đã bão hòa.
- Queue cần quan sát depth, oldest age, enqueue/dequeue rate, lag, retry và DLQ.
- Dùng backpressure để giữ tốc độ gửi việc trong khả năng downstream.
- Retry phải có timeout, backoff, jitter, budget và idempotency phù hợp.
- Dùng circuit breaker/bulkhead để cô lập dependency chậm hoặc lỗi.
- Tách HPA theo từng workload và chọn metric phù hợp với bottleneck.
- Sau mỗi thay đổi, đo lại vì bottleneck kế tiếp có thể xuất hiện.
- Đặt SLO và capacity headroom cho dependency, không chỉ cho API Pod.

## 17. Tự kiểm tra

1. Vì sao tăng API replica có thể làm database quá tải hơn?
2. Phân biệt throughput, latency và concurrency. Vì sao cần theo dõi cả ba?
3. Nếu pool acquire wait tăng nhưng database query time thấp, cần điều tra điều gì?
4. Cách tính connection tiềm năng khi HPA có maxReplicas và mỗi Pod có pool riêng?
5. Vì sao queue depth đơn lẻ không đủ để đánh giá độ trễ xử lý?
6. Khi nào tăng consumer không làm throughput tăng?
7. Backpressure giúp gì khi producer gửi message nhanh hơn consumer xử lý?
8. Vì sao retry có thể tạo retry storm khi external provider timeout?
9. Circuit breaker và bulkhead giải quyết hai vấn đề gì?
10. Vì sao CPU-based HPA có thể không phát hiện API đang bị nghẽn ở external service?
11. Khi nào nên scale database, khi nào nên giảm concurrency của API/consumer?
12. Những số liệu nào cần so sánh trước và sau một thay đổi scaling?

**Gợi ý trả lời:**

1. Mỗi API Pod có thể tạo thêm connection và query đồng thời. Nếu database đã gần giới hạn, scale API làm tăng connection, lock và I/O contention.
2. Throughput là lượng việc hoàn thành mỗi giây; latency là thời gian hoàn thành; concurrency là số việc đang xử lý. Throughput có thể không tăng trong khi latency và in-flight tăng mạnh.
3. Kiểm tra pool max, pending acquire, thời gian giữ connection, transaction kéo dài, connection leak và code giữ connection trong lúc chờ dependency khác.
4. Lấy maxReplicas nhân pool max per Pod, sau đó cộng worker và workload khác cùng phần connection dành cho quản trị/hệ thống.
5. Depth không cho biết message cũ nhất chờ bao lâu hoặc tốc độ queue đang tăng/giảm. Cần oldest age, enqueue/dequeue rate và consumer lag.
6. Khi bị giới hạn bởi số partition, thứ tự theo key, database, external quota hoặc tài nguyên downstream.
7. Backpressure giới hạn lượng việc đang được gửi/đang xử lý để downstream có thời gian phục hồi và backlog không khuếch đại vô hạn.
8. Retry làm một request ban đầu tạo nhiều call; nhiều Pod retry cùng lúc có thể tăng tải đúng lúc provider đang yếu.
9. Circuit breaker ngừng gọi dependency lỗi trong một khoảng thời gian; bulkhead giới hạn tài nguyên/concurrency dành cho dependency để tránh nó chiếm hết năng lực của process.
10. Request chờ network/provider dùng ít CPU. HPA có thể không scale dù in-flight và latency tăng.
11. Scale database khi đã xác minh CPU/I/O/query capacity là giới hạn và có phương án phù hợp; giảm concurrency caller khi database đang bão hòa để tránh tăng contention.
12. So sánh throughput hoàn thành, p95/p99, error rate, pool wait, DB CPU/I/O/lock, queue age/lag, external latency/429, retries và tài nguyên/replica.
