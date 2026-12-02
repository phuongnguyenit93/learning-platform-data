# Đánh giá sức chứa của cơ sở dữ liệu và dịch vụ dùng chung

## 1. Vì sao phải đánh giá dependency dùng chung trước khi triển khai?

Một ứng dụng có thể đủ CPU và bộ nhớ để tạo thêm replica nhưng vẫn không thể mở rộng an toàn nếu database, cache, message broker hoặc API dùng chung đã gần đạt giới hạn. Khi triển khai phiên bản mới, số replica, số kết nối và lưu lượng gọi đến các dependency có thể tăng tạm thời. Nếu không tính phần tải phát sinh này, rollout có thể làm quá tải một hệ thống mà nhiều dịch vụ khác cũng đang sử dụng.

Đánh giá sức chứa dependency (shared-service capacity assessment) là quá trình xác định liệu các dịch vụ phụ thuộc có đủ năng lực tiếp nhận tải hiện tại, tải tăng thêm và tải chuyển tiếp trong suốt lần triển khai hay không. Việc đánh giá cần xem xét cả tài nguyên vật lý, giới hạn cấu hình, hiệu năng, quota, độ trễ, khả năng mở rộng và mức dự phòng.

Ví dụ, một dịch vụ orders-api có 10 replica, mỗi replica duy trì pool tối đa 30 kết nối database. Khi rollout, phiên bản cũ và mới có thể cùng tồn tại. Nếu mỗi phiên bản tạm thời có 10 replica, nhu cầu kết nối lý thuyết có thể đạt 600 kết nối, chưa tính worker, migration, tác vụ quản trị và dịch vụ khác. Database có thể vẫn còn CPU nhưng đã hết connection slot; hoặc vẫn nhận được kết nối nhưng độ trễ truy vấn tăng vì storage I/O bão hòa.

Cần trả lời các câu hỏi:

- Database còn bao nhiêu connection slot có thể cấp cho ứng dụng?
- Throughput và concurrency hiện tại có gần giới hạn CPU, I/O, lock hoặc transaction log không?
- Cache có đủ bộ nhớ, băng thông và khả năng chịu miss khi replica mới khởi động không?
- Broker có thể tiếp nhận lượng message và consumer mới mà không tăng backlog vượt ngưỡng không?
- API dùng chung còn quota, rate limit và concurrency budget cho đợt triển khai không?
- Các dependency có đủ capacity khi phiên bản cũ và mới cùng chạy, retry tăng hoặc cache bị làm nóng lại không?
- Có thể phát hiện sớm quá tải và dừng rollout trước khi ảnh hưởng lan sang dịch vụ khác không?

Capacity của dependency là một phần của capacity end-to-end. Một dịch vụ chỉ mở rộng an toàn khi cả ứng dụng và các hệ thống mà nó phụ thuộc đều có đủ năng lực.

## 2. Lập bản đồ dependency và quyền sử dụng capacity

Trước khi tính toán, cần xác định dependency nào được sử dụng trong từng request path và workload. Một dịch vụ có thể dùng chung một database với nhiều API, dùng chung Redis với các nhóm khác, hoặc gọi một API bên ngoài có quota theo tài khoản.

Bản đồ dependency nên ghi:

| Thông tin | Nội dung cần thu thập |
|---|---|
| Dependency | Tên database, cache, broker, API hoặc dịch vụ nền tảng |
| Owner | Nhóm chịu trách nhiệm và kênh liên hệ vận hành |
| Consumer | Các ứng dụng, worker, job và môi trường đang sử dụng |
| Kiểu sử dụng | Đồng bộ, bất đồng bộ, đọc, ghi, stream hoặc batch |
| Giới hạn | Connection, QPS, concurrency, memory, IOPS, quota hoặc storage |
| Mức ưu tiên | Critical, important, optional hoặc best-effort theo nghiệp vụ |
| SLO | Availability, latency, throughput và độ mới dữ liệu |
| Cách mở rộng | Tăng instance, shard, partition, node, quota hoặc giới hạn pool |
| Cách quan sát | Dashboard, metric, log, trace, alert và audit |
| Thời gian cấp thêm capacity | Thời gian scale, chuyển shard, tăng quota hoặc nâng cấp |

Không nên chỉ hỏi một nhóm rằng database còn khỏe không. Cần biết consumer nào đang dùng database, mỗi consumer dùng bao nhiêu kết nối, lưu lượng tăng theo thời điểm nào và có những batch job nào chạy cùng lúc.

### Phân loại mức độ phụ thuộc

- **Critical synchronous:** dependency phải phản hồi để hoàn thành request chính, ví dụ database ghi đơn hàng.
- **Shared high-impact:** dependency được nhiều dịch vụ dùng chung; một sự cố có thể ảnh hưởng nhiều sản phẩm.
- **Asynchronous:** broker hoặc queue nhận công việc để xử lý sau.
- **Optional:** dependency phục vụ tính năng có thể tạm giảm hoặc tắt.
- **External quota-bound:** API bên ngoài có giới hạn theo tài khoản, tenant, key hoặc thời gian.

Một dependency optional với một endpoint có thể là critical với endpoint khác. Phân loại phải dựa trên request path và hợp đồng nghiệp vụ, không chỉ dựa vào tên công nghệ.

### Capacity dùng chung cần có chủ sở hữu

Nếu nhiều nhóm cùng dùng một database hoặc cache, mỗi nhóm không thể tự xem phần capacity còn trống là tài nguyên dành riêng cho mình. Cần có ngân sách theo consumer hoặc quota theo workload, cùng quy trình đăng ký thay đổi tải. Việc thêm replica cho một dịch vụ có thể làm giảm headroom của các dịch vụ khác dù bản thân dịch vụ đó chưa chạm giới hạn.

## 3. Các chiều capacity cần đo

Capacity không phải một con số duy nhất. Mỗi loại dependency có nhiều giới hạn và điểm nghẽn khác nhau.

| Chiều capacity | Ví dụ chỉ số | Khi gần giới hạn |
|---|---|---|
| Kết nối | Active connections, pool wait, rejected connections | Request chờ kết nối hoặc bị từ chối |
| Concurrency | In-flight requests, active queries, worker threads | Queue nội bộ và latency tăng |
| Throughput | QPS, TPS, messages/sec, bytes/sec | Không xử lý kịp tốc độ đầu vào |
| Latency | p50, p95, p99, queue wait | SLO bị vi phạm dù throughput chưa giảm |
| CPU | Utilization, run queue, throttling | Query hoặc xử lý request chậm |
| Memory | Working set, cache hit, eviction, OOM | Cache miss, GC hoặc eviction tăng |
| Storage I/O | IOPS, throughput, latency, queue depth | Truy vấn đọc/ghi chậm |
| Lock/transaction | Lock wait, deadlock, long transaction | Các request chờ nhau và backlog tăng |
| Network | Throughput, packet loss, connection tracking | Kết nối timeout hoặc truyền dữ liệu chậm |
| Quota | Connection cap, API rate limit, storage quota | Yêu cầu mới bị throttled hoặc từ chối |
| Durability/replication | WAL/redo growth, replication lag | Replica trễ, failover hoặc phục hồi khó khăn |

Một hệ thống có thể còn capacity ở một chiều nhưng đã nghẽn ở chiều khác. Ví dụ database CPU chỉ 45% nhưng connection pool wait cao do giới hạn connection; cache còn bộ nhớ nhưng network throughput đã đạt trần; broker còn disk nhưng partition leader quá tải.

Nên đo cả giá trị hiện tại, peak, xu hướng, phân vị latency và thời gian duy trì trạng thái gần ngưỡng. Một đỉnh ngắn có thể khác với tình trạng bão hòa kéo dài, nhưng đỉnh đúng vào thời gian rollout vẫn có thể gây lỗi.

## 4. Đánh giá capacity kết nối database

Kết nối database là một giới hạn dễ bị bỏ qua khi tăng replica. Mỗi tiến trình ứng dụng có thể duy trì một connection pool. Khi số tiến trình tăng, tổng số kết nối tiềm năng tăng theo.

Nếu:

- R là số replica có thể chạy đồng thời.
- P là kích thước pool tối đa trên mỗi replica.
- W là số kết nối của worker hoặc tác vụ nền.
- O là kết nối từ các consumer khác.
- A là phần kết nối dành riêng cho quản trị và tác vụ vận hành; phần này được trừ khỏi giới hạn tổng khi xác định ngân sách ứng dụng.

Thì nhu cầu kết nối tiềm năng có thể ước lượng:

\[
C_{\text{potential}} = R \times P + W + O
\]

Ngân sách dành cho ứng dụng cần nhỏ hơn giới hạn kết nối hữu dụng của database:

\[
C_{\text{potential}} \le C_{\text{app-budget}}
\]

Trong đó C_app-budget được tính sau khi dành chỗ cho hệ thống, quản trị, monitoring, migration và các kết nối dự phòng. Không nên dùng toàn bộ max_connections làm ngân sách cho một ứng dụng.

### Tính cả phiên bản cũ và mới

Trong rolling hoặc blue-green deployment, cần dùng số replica tối đa có thể tồn tại đồng thời, không chỉ số replica cuối cùng. Nếu 10 replica cũ và 10 replica mới cùng chạy, pool tối đa có thể tăng gấp đôi. Nếu mỗi replica chỉ mở kết nối khi có tải, mức sử dụng thực tế có thể thấp hơn, nhưng startup hoặc traffic chuyển nhanh có thể làm nhiều pool cùng mở kết nối.

Ví dụ:

- 8 replica hiện tại, pool tối đa 20 kết nối.
- Surge tối đa 2 replica.
- 4 worker, mỗi worker dùng tối đa 5 kết nối.
- Các consumer khác đang dùng 80 kết nối.
- Ngân sách hữu dụng cho toàn bộ consumer trong phép tính là 300 kết nối.

Trong rollout, số replica tối đa là 10. Nhu cầu tiềm năng:

\[
10 \times 20 + 4 \times 5 + 80 = 300
\]

Mức này đã dùng hết ngân sách hữu dụng trong phép tính, không còn headroom cho biến động, tác vụ migration hoặc tăng tải. Kế hoạch cần giảm pool, giảm surge, điều chỉnh consumer khác hoặc tăng capacity trước khi triển khai.

### Pool size không nên đặt theo cảm tính

Pool quá nhỏ có thể khiến request chờ kết nối dù database còn khả năng xử lý. Pool quá lớn có thể tạo quá nhiều truy vấn đồng thời, tăng context switching, lock contention và memory usage ở database. Cần chọn pool dựa trên throughput mục tiêu, latency, số replica, thời gian giữ kết nối và khả năng xử lý đồng thời của database.

Theo định luật Little, trong trạng thái ổn định:

\[
L = \lambda \times W
\]

Trong đó L là số request trung bình đang ở trong hệ thống, λ là throughput trung bình và W là thời gian xử lý trung bình. Quan hệ này giúp ước lượng concurrency cần thiết, nhưng không có nghĩa phải tạo đúng số connection bằng concurrency ở mọi thời điểm. Cần xét thời gian query thực sự giữ connection, transaction, pool wait và giới hạn database.

### Connection pooler và multiplexing

Một proxy hoặc pooler có thể ghép nhiều client connection vào số backend connection nhỏ hơn, tùy chế độ pooling và đặc tính transaction/session. Cần kiểm tra tính tương thích với prepared statement, session variable, temporary table, transaction và advisory lock. Pooler không tạo thêm capacity xử lý cho database; nó giúp quản lý kết nối hiệu quả hơn và giảm overhead khi client connection nhiều.

Theo dõi tối thiểu:

- Active, idle và waiting connections.
- Pool acquisition latency và timeout.
- Số connection theo service, version và workload.
- Database connection rejection.
- Thời gian giữ connection và transaction.
- Số connection mở trong startup/rollout.

## 5. Đánh giá throughput, query và tài nguyên database

Connection count chỉ cho biết có bao nhiêu phiên kết nối, không cho biết database có xử lý kịp công việc hay không. Một vài truy vấn nặng có thể làm database quá tải dù số kết nối thấp; nhiều truy vấn nhẹ có thể đạt throughput cao với connection pool vừa phải.

### Throughput và concurrency

Cần đo QPS/TPS, active queries, query latency theo phân vị, transaction rate và tỷ lệ lỗi. Đánh giá riêng read và write vì chúng có thể cạnh tranh các tài nguyên khác nhau. Một phiên bản mới có thể thêm query, thay index usage hoặc tăng số lần gọi database trên mỗi request.

### Query plan và index

Trước khi phát hành, xem xét các query mới hoặc query đã thay đổi:

- Có sử dụng index phù hợp không?
- Có phát sinh full table scan trên bảng lớn không?
- Số row đọc so với số row trả về có hợp lý không?
- Có sort, join hoặc aggregation tốn bộ nhớ không?
- Query plan có thay đổi theo dữ liệu hoặc thống kê không?
- Có nguy cơ lock dài hoặc deadlock khi ghi không?

Một thay đổi nhỏ trong code có thể làm số query trên mỗi request tăng nhiều lần. Cần so sánh query count và thời gian database trên một giao dịch trước và sau thay đổi.

### CPU, memory và buffer cache

Database dùng CPU cho parse, planning, execution, compression, encryption và background task. Memory được dùng cho buffer/cache, sort, hash, connection và các cấu trúc nội bộ. Khi workload mới làm working set vượt bộ nhớ, cache hit giảm và storage I/O tăng. Vì vậy, cần theo dõi cache hit ratio cùng latency và I/O; một tỷ lệ cache hit đơn lẻ không đủ kết luận.

### Storage I/O và transaction log

Đọc/ghi dữ liệu, checkpoint, WAL/redo log, vacuum, compaction và backup đều tiêu thụ I/O. Một rollout có thể tạo burst do migration, index build, backfill hoặc nhiều replica cùng warm cache. Cần xác minh:

- IOPS và throughput còn dư so với peak.
- Storage latency và queue depth không gần giới hạn.
- WAL/redo generation rate và dung lượng log được quản lý.
- Replication lag không vượt ngưỡng chấp nhận.
- Migration không giữ lock quá lâu hoặc chặn request chính.
- Backup, snapshot hoặc maintenance job không trùng với thời điểm tải cao.

### Lock và transaction

Transaction dài có thể giữ lock, ngăn update hoặc vacuum, khiến query khác chờ. Khi triển khai migration, cần xem lock mode, thời gian thực thi, kích thước batch và khả năng dừng an toàn. Tránh chạy một migration lớn đồng thời với rollout nếu nó có thể làm tăng latency hoặc gây lock contention.

## 6. Đánh giá cache và dịch vụ lưu trữ dữ liệu dùng chung

Cache như Redis hoặc Memcached thường được dùng chung bởi nhiều dịch vụ. Capacity của cache không chỉ là tổng RAM mà còn gồm số kết nối, command throughput, network, eviction behavior, replication và persistence nếu được bật.

Các chỉ số cần theo dõi:

- Memory used, memory fragmentation và memory headroom.
- Cache hit/miss ratio theo keyspace hoặc chức năng.
- Evictions, expired keys và rejected writes.
- Commands/sec, latency và network throughput.
- Active clients, blocked clients và connection limit.
- Replication lag, failover state và persistence I/O.
- Hot keys, key size distribution và tốc độ tăng dữ liệu.

### Cache warm-up trong rollout

Replica mới có thể bắt đầu với local cache rỗng. Nếu nhiều replica khởi động đồng thời, chúng có thể cùng đọc một tập dữ liệu từ database và làm tăng tải đột ngột. Nếu cache dùng chung bị flush hoặc đổi namespace, cache miss có thể tăng trên toàn bộ ứng dụng.

Các biện pháp:

- Warm cache theo batch hoặc preload dữ liệu cần thiết trước khi nhận traffic lớn.
- Giới hạn concurrency của tác vụ warm-up.
- Dùng request coalescing hoặc single-flight để tránh nhiều request cùng tải một key.
- Có TTL và jitter để giảm hiện tượng hết hạn đồng loạt.
- Theo dõi hit ratio và database load khi tăng traffic.
- Không xóa cache toàn cục chỉ để phục vụ một lần rollout nếu chưa đánh giá tác động.

### Cache stampede và hot key

Cache stampede xảy ra khi nhiều request cùng lúc phát hiện một key hết hạn hoặc bị thiếu và đồng loạt gọi nguồn dữ liệu chính. Hot key khiến một shard hoặc node chịu tải lớn hơn nhiều phần còn lại. Cần có cơ chế khóa hoặc hợp nhất request, phân tán key, TTL có jitter và giới hạn tải đọc fallback.

Cache có thể giảm tải database, nhưng không nên coi cache là capacity vô hạn hoặc luôn sẵn có. Khi cache lỗi, tải có thể dồn về nguồn chính. Cần kiểm tra database có đủ headroom cho chế độ cache degraded hoặc thiết kế từ chối có kiểm soát khi nguồn chính không thể tiếp nhận thêm request.

## 7. Đánh giá message broker và queue dùng chung

Broker như Kafka, RabbitMQ hoặc các dịch vụ queue quản lý có thể bị giới hạn bởi throughput, partition, storage, network, connection, consumer concurrency và quota.

Cần đánh giá hai phía:

- **Producer:** tốc độ gửi message, kích thước message, batching, retry và số connection.
- **Broker:** bytes/sec, messages/sec, disk I/O, replication, partition leadership, network và quota.
- **Consumer:** số consumer group, concurrency, tốc độ xử lý, lag và khả năng scale.
- **Queue:** độ sâu, tuổi message cũ nhất, thời gian lưu, dead-letter và tốc độ tăng backlog.

Một rollout có thể tạo consumer mới song song với consumer cũ. Nếu cả hai cùng xử lý một subscription, cần hiểu semantics của consumer group và việc phân phối partition. Tăng số consumer vượt số partition không nhất thiết tăng throughput; nó có thể chỉ tạo consumer nhàn rỗi. Với queue, tăng consumer có thể làm downstream database quá tải nếu mỗi message gây một transaction.

### Backlog và thời gian phục hồi

Queue depth chỉ là số lượng message, chưa cho biết thời gian cần để xử lý hết. Nếu tốc độ message vào là λ_in, tốc độ xử lý là λ_out, tốc độ thay đổi backlog xấp xỉ theo:

\[
\frac{dQ}{dt} = \lambda_{\text{in}} - \lambda_{\text{out}}
\]

Nếu tốc độ vào lớn hơn tốc độ xử lý trong thời gian dài, backlog tăng. Sau khi sự cố kết thúc, consumer cần capacity dư để xử lý backlog trong thời gian chấp nhận được. Cần đo tuổi message cũ nhất và tốc độ drain, không chỉ nhìn số lượng message hiện có.

### Thay đổi consumer và tương thích message

Trong rolling deployment, producer và consumer cũ/mới có thể cùng chạy. Schema message cần tương thích trong giai đoạn chuyển tiếp. Nếu phiên bản mới phát message mà consumer cũ không hiểu, hoặc consumer mới không đọc được message cũ còn trong queue, rollout có thể gây lỗi kéo dài sau khi deploy hoàn tất.

Nên dùng schema evolution có quy tắc, kiểm tra tương thích, version metadata và kế hoạch xử lý message tồn đọng. Không xóa queue hoặc bỏ message cũ để giải quyết backlog nếu chưa có quyết định nghiệp vụ và phương án khôi phục.

## 8. Đánh giá API dùng chung và giới hạn bên ngoài

Dịch vụ xác thực, thanh toán, gửi email, SMS, geocoding hoặc API đối tác có thể giới hạn theo QPS, concurrency, tenant, API key, ngày hoặc tháng. Mỗi replica mới có thể tạo thêm request nền, health check, token refresh hoặc retry.

Cần thu thập:

- Rate limit theo tài khoản, key, endpoint và tenant.
- Concurrency limit và số request đang xử lý.
- Quota theo ngày/tháng hoặc tổng lượng sử dụng.
- Response code 429, throttling và retry-after.
- Latency, timeout và error rate.
- Chính sách burst và thời gian phục hồi quota.
- Số request do retry hoặc background job tạo ra.

Nếu API có giới hạn 100 request/giây, không nên phân bổ 100 request/giây cho từng replica rồi giả định dịch vụ sẽ chấp nhận. Cần một ngân sách toàn cục. Ví dụ, với 10 replica, giới hạn local 15 request/giây mỗi replica tạo khả năng tổng 150 request/giây, vượt quota 100. Có thể dùng rate limiter phân tán hoặc chia quota theo replica có tính đến thay đổi số replica.

### Retry amplification

Khi API ngoài trả lỗi hoặc timeout, client có thể retry. Nếu nhiều replica cùng retry, lưu lượng có thể tăng mạnh đúng lúc dependency đang suy giảm. Một request ban đầu có thể tạo nhiều lần gọi thực tế.

Cần:

- Giới hạn retry theo request và theo dependency.
- Dùng exponential backoff với jitter.
- Tuân thủ Retry-After khi có.
- Không retry lỗi không thể phục hồi như lỗi xác thực hoặc dữ liệu không hợp lệ.
- Dùng idempotency key cho thao tác ghi có thể bị gửi lại.
- Có circuit breaker và concurrency limit.
- Đặt ngân sách retry toàn dịch vụ để tránh mỗi tầng tự retry độc lập.

## 9. Tính tải tăng thêm trong quá trình rollout

Tải dependency trong rollout có thể tăng vì nhiều nguyên nhân cùng lúc:

- Phiên bản cũ và mới cùng chạy nên connection pool và request nền cộng dồn.
- Replica mới khởi động, warm cache, nạp cấu hình và tạo connection.
- Readiness check hoặc startup check gọi dependency.
- Migration, backfill hoặc tác vụ chuyển đổi dữ liệu chạy song song.
- Traffic được chuyển dần nhưng phiên bản cũ vẫn còn xử lý request dài.
- Retry tăng khi một dependency phản hồi chậm.
- Background worker được scale cùng lúc với API.
- Hai pipeline hoặc nhiều dịch vụ phát hành đồng thời.

Nên xây dựng mô hình tải theo từng giai đoạn: trước rollout, trong surge, khi chuyển traffic, trong drain và sau khi ổn định. Không chỉ lấy tải trung bình hiện tại nhân với tỷ lệ replica.

### Công thức ngân sách kết nối

Với nhiều consumer cùng dùng database:

\[
C_{\text{total}} = \sum_{i=1}^{n} (R_i \times P_i + W_i)
\]

Trong đó R_i là số replica tối đa đồng thời của consumer i, P_i là pool tối đa mỗi replica và W_i là kết nối của worker/job thuộc consumer đó. Sau đó cộng kết nối quản trị và các consumer không nằm trong danh sách triển khai để so với ngân sách hữu dụng.

### Ước lượng request rate tới dependency

Nếu mỗi request vào ứng dụng tạo trung bình k lời gọi tới dependency và ứng dụng nhận λ_app request/giây, tải dependency xấp xỉ:

\[
\lambda_{\text{dep}} = \lambda_{\text{app}} \times k
\]

Cần cộng thêm health check, background job, retry và các consumer khác. Nếu phiên bản mới tăng số lời gọi database từ 2 lên 4 trên mỗi request, cùng mức traffic có thể làm tải database tăng gấp đôi.

### Headroom và giới hạn an toàn

Không nên lập kế hoạch dùng hết capacity danh nghĩa. Cần để lại headroom cho traffic biến động, failover, backup, maintenance và consumer khác. Ngưỡng an toàn phải dựa trên SLO và đặc tính dependency. Ví dụ, một database có thể vẫn nhận connection ở mức 90% max_connections nhưng latency đã vượt SLO do CPU hoặc I/O gần bão hòa.

## 10. Kiểm tra tương thích và thứ tự thay đổi dependency

Khi ứng dụng và dependency cùng thay đổi, cần kiểm soát thứ tự. Ví dụ, thay đổi schema database có thể cần được thực hiện trước khi phiên bản mới chạy, nhưng schema phải vẫn tương thích với phiên bản cũ trong thời gian rolling. Một broker schema mới phải được consumer cũ chấp nhận trong giai đoạn chuyển tiếp.

Các nguyên tắc:

- Mở rộng schema trước, triển khai consumer hiểu cả định dạng cũ và mới, rồi mới chuyển producer; thu hẹp schema sau khi mọi consumer cũ đã biến mất.
- Tạo index hoặc thay đổi cấu trúc database theo phương pháp giảm lock và kiểm soát I/O.
- Không chạy backfill lớn cùng lúc với đợt traffic cao nếu chưa có ngân sách riêng.
- Giới hạn tốc độ migration và batch size; theo dõi replication lag và lock wait.
- Xác minh API contract, message schema và quyền truy cập trước khi tăng traffic.
- Giữ khả năng tương thích cho phiên bản cũ trong toàn bộ thời gian rollback còn được phép.

Thay đổi dependency có thể khó rollback hơn thay đổi ứng dụng. Vì vậy, nên tách các bước có tác động dữ liệu hoặc cấu trúc lớn khỏi bước thay image, và xác minh từng bước trước khi tiếp tục.

## 11. Kiểm thử tải và diễn tập trước khi phát hành

Capacity report dựa trên metric hiện tại không đủ để chứng minh dependency chịu được tải mới. Nên kiểm thử trên môi trường đại diện hoặc thực hiện thử nghiệm có giới hạn ở production theo chính sách.

Một kế hoạch kiểm thử hữu ích gồm:

1. **Baseline:** đo latency, throughput, error rate, connection, CPU, memory, I/O và queue trước thử nghiệm.
2. **Representative workload:** dùng tỷ lệ đọc/ghi, kích thước dữ liệu, query mix, message size và concurrency gần thực tế.
3. **Rollout overlap:** mô phỏng số replica cũ và mới cùng chạy, bao gồm startup và warm-up.
4. **Peak and burst:** thử tải đỉnh và đợt tăng ngắn hợp lý.
5. **Dependency degradation:** kiểm tra hành vi khi database chậm, cache miss tăng, broker lag hoặc API trả 429.
6. **Recovery:** đo thời gian phục hồi, queue drain và khả năng trở về SLO.
7. **Evidence:** lưu kết quả, cấu hình, thời điểm, giới hạn và các metric liên quan.

Không nên chỉ chạy benchmark đơn giản với một query hoặc một endpoint. Workload cần phản ánh transaction, dữ liệu, index, connection pool, cache hit, background job và concurrency thật. Kiểm thử trên staging cần ghi rõ khác biệt về dữ liệu, kích thước cụm, quota và topology so với production.

### Diễn tập có giới hạn

Nếu kiểm thử trực tiếp trên production, cần đặt giới hạn lưu lượng, phạm vi tenant, thời lượng, ngưỡng tự dừng và người theo dõi. Không dùng dữ liệu khách hàng thật ngoài phạm vi được phép. Dừng thử nghiệm nếu latency, error rate, connection, backlog hoặc saturation vượt ngưỡng đã duyệt.

## 12. Theo dõi và quyết định chặn rollout

Kết quả capacity assessment nên tạo ra quyết định rõ ràng:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Dependency có đủ capacity và headroom theo kịch bản rollout | Cho phép triển khai theo kế hoạch |
| PASS WITH LIMITS | Chỉ đáp ứng khi giảm batch, surge, concurrency hoặc tốc độ chuyển traffic | Điều chỉnh kế hoạch và xác minh lại |
| BLOCKED | Một dependency vượt giới hạn hoặc không đủ headroom | Dừng rollout, bổ sung capacity hoặc giảm nhu cầu |
| UNKNOWN | Thiếu metric, quota hoặc owner xác nhận | Thu thập bằng chứng; không coi là PASS |

Các ngưỡng chặn có thể gồm:

- Connection budget sau rollout vượt ngân sách ứng dụng.
- Pool wait, rejected connections hoặc database latency đã vượt ngưỡng.
- CPU, I/O hoặc storage của database gần bão hòa kéo dài.
- Replication lag hoặc transaction log growth vượt giới hạn an toàn.
- Cache memory headroom thấp, eviction tăng hoặc hot key quá tải.
- Broker backlog hoặc tuổi message lớn nhất vượt SLO.
- API rate limit còn lại không đủ cho traffic và retry dự kiến.
- Dependency owner chưa xác nhận capacity cho thay đổi lớn.
- Dashboard hoặc metric quan trọng không có dữ liệu đủ mới.

Trong khi rollout, tiếp tục giám sát dependency. Nếu chỉ số vượt ngưỡng, dừng batch tiếp theo, giảm tốc độ chuyển traffic hoặc kích hoạt phương án đã chuẩn bị. Không chờ đến khi ứng dụng chính báo lỗi mới phản ứng.

## 13. Ví dụ end-to-end: rollout API dùng chung database và broker

Một dịch vụ fulfillment-api có 8 replica, 4 worker và dùng chung PostgreSQL cùng message broker với các dịch vụ khác. Nhóm dự kiến rollout phiên bản mới với max surge 2.

Mỗi replica API có pool tối đa 15 kết nối; mỗi worker dùng tối đa 4 kết nối. Trong rollout, API có thể đạt 10 replica. Nhu cầu kết nối của API và worker:

\[
C_{\text{app}} = 10 \times 15 + 4 \times 4 = 166
\]

Các consumer khác đang sử dụng 220 kết nối. Database có ngân sách hữu dụng 450 kết nối sau khi dành slot cho quản trị và tác vụ hệ thống. Tổng nhu cầu ước tính là 386, còn headroom 64 kết nối. Nhóm vẫn phải xác minh peak connection và pool behavior trong startup, vì các replica mới có thể mở kết nối đồng thời.

Đối với broker, phiên bản mới tăng thêm một message cho mỗi đơn hàng. Nhóm kiểm tra throughput producer, partition, consumer lag và tốc độ xử lý của worker. Nếu message rate tăng 20% mà consumer throughput không đổi, backlog có thể tích lũy. Nhóm cần kiểm tra consumer mới có thể scale mà không làm database vượt connection budget.

Trình tự thực hiện:

1. Ghi baseline database connections, query latency, CPU, I/O, replication lag và broker lag.
2. Xác minh pool max, worker connection, consumer khác và ngân sách quản trị.
3. Kiểm thử query mới và schema tương thích với phiên bản cũ.
4. Mô phỏng 2 replica surge và worker concurrency dự kiến ở staging.
5. Rollout một batch nhỏ, theo dõi pool wait, database latency và broker lag.
6. Chỉ tăng batch khi dependency vẫn trong ngưỡng và backlog không tăng mất kiểm soát.
7. Sau khi hoàn tất, xác minh tải ổn định và cập nhật baseline cho phiên bản mới.

Nếu database connection wait tăng hoặc broker lag vượt ngưỡng, nhóm dừng batch tiếp theo. Có thể giảm pool, giảm worker concurrency hoặc tốc độ rollout sau khi đánh giá tác động. Không tự động tăng số connection chỉ để hết cảnh báo, vì điều đó có thể làm database quá tải hơn.

## 14. Checklist đánh giá capacity dependency trước triển khai

**Inventory và phạm vi:**

- [ ] Liệt kê database, cache, broker, API và dịch vụ dùng chung theo từng request path.
- [ ] Xác định owner, consumer, môi trường, SLO và cách mở rộng.
- [ ] Ghi giới hạn connection, concurrency, throughput, storage và quota.
- [ ] Xác định consumer khác có thể thay đổi tải cùng thời điểm.

**Database:**

- [ ] Tính tổng pool tối đa của replica cũ và mới, worker, job và consumer khác.
- [ ] Dành riêng connection budget cho quản trị, monitoring và migration.
- [ ] Đo active/idle/waiting connection, pool wait và rejected connection.
- [ ] Kiểm tra QPS/TPS, query latency, query plan và lock contention.
- [ ] Kiểm tra CPU, memory, cache hit, IOPS, storage latency và transaction log.
- [ ] Xác minh replication lag và tác động của migration/backfill.

**Cache và broker:**

- [ ] Kiểm tra cache memory headroom, hit/miss, eviction, hot key và network.
- [ ] Đánh giá cache warm-up, stampede và tải fallback lên database.
- [ ] Kiểm tra broker throughput, partition, connection, disk và replication.
- [ ] Đo queue depth, oldest message age, consumer lag và drain rate.
- [ ] Xác minh message schema tương thích giữa producer/consumer cũ và mới.

**API và dịch vụ bên ngoài:**

- [ ] Xác định quota theo account, key, tenant, endpoint và thời gian.
- [ ] Tính request rate, concurrency, retry và background traffic toàn cục.
- [ ] Kiểm tra 429, Retry-After, timeout và circuit breaker.
- [ ] Có ngân sách retry và idempotency cho thao tác ghi.

**Kiểm thử và rollout gate:**

- [ ] Mô hình hóa tải trước, trong surge, khi chuyển traffic và sau rollout.
- [ ] Dùng workload đại diện, gồm startup, warm-up, peak và burst.
- [ ] Có ngưỡng PASS, PASS WITH LIMITS, BLOCKED và UNKNOWN.
- [ ] Xác định batch size, max surge và concurrency tối đa theo dependency.
- [ ] Có dashboard, alert, owner và phương án dừng khi vượt ngưỡng.
- [ ] Kiểm tra lại metric và quota ngay trước khi triển khai.
- [ ] Lưu kết quả đánh giá cùng change record và artifact digest.

## 15. Kết nối capacity dependency với độ tin cậy phát hành

Capacity của database và dịch vụ dùng chung quyết định liệu một phiên bản mới có thể hoạt động ổn định sau khi được tạo và nhận traffic. Replica mới làm tăng kết nối, query, cache miss, message và request tới API ngoài. Nếu chỉ kiểm tra CPU/RAM của ứng dụng, nhóm có thể bỏ qua điểm nghẽn nằm ở hệ thống dùng chung và vô tình ảnh hưởng nhiều dịch vụ.

Đánh giá tốt cần tính tải theo toàn bộ vòng đời rollout, tính cả consumer khác, kiểm tra giới hạn theo từng chiều và xác minh bằng workload đại diện. Khi dependency thiếu headroom, có thể giảm surge, batch, pool hoặc concurrency; bổ sung capacity; điều chỉnh thời điểm; hoặc dừng phát hành cho tới khi có bằng chứng an toàn.

Khi capacity được quản lý theo ngân sách có chủ sở hữu, được quan sát liên tục và gắn với điều kiện dừng rõ ràng, nhóm triển khai có thể mở rộng ứng dụng mà vẫn bảo vệ database, cache, broker và các dịch vụ dùng chung khỏi tình trạng quá tải dây chuyền.
