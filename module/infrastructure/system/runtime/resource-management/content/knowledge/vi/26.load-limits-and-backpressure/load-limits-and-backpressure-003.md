# Giới hạn theo request, người dùng, tenant và downstream

## Mục tiêu

Một service có thể nhận traffic ở mức trung bình nhưng vẫn quá tải khi một request tạo quá nhiều công việc, một người dùng gửi burst lớn, một tenant chiếm phần lớn capacity hoặc một dependency chậm làm request giữ tài nguyên lâu hơn. Vì vậy, giới hạn tải cần áp dụng ở nhiều chiều và tại đúng nơi tài nguyên bị tiêu thụ.

Rate limit chỉ giới hạn tốc độ yêu cầu đến. Nó không tự giới hạn số request đang chạy, kích thước payload, số lần fan-out, thời gian giữ connection hoặc lượng công việc dồn vào queue. Một hệ thống an toàn thường kết hợp request budget, per-user quota, per-tenant fairness, global service capacity và downstream bulkhead.

Sau bài học, người học có thể:

- Phân biệt rate limit, concurrency limit, queue limit và request work limit.
- Đặt giới hạn theo request, user, tenant, route và dependency.
- Chọn token bucket, leaky bucket, fixed window hoặc sliding window.
- Kết hợp quota theo tốc độ với giới hạn công việc đang chạy.
- Thiết kế fairness và reserved capacity giữa tenant.
- Bảo vệ downstream bằng bulkhead, timeout và bounded queue.
- Phối hợp local limit với quota toàn cluster.
- Xử lý việc từ chối admission, Retry-After và retry amplification.
- Giới hạn cardinality của key và trạng thái rate limiter.
- Theo dõi saturation, rejection, queue wait và resource utilization.

Các ví dụ dùng Java và pseudocode. Thuật toán cụ thể, tính nguyên tử và semantics timeout phụ thuộc thư viện hoặc datastore được chọn. Mọi ngưỡng trong bài là số minh họa; cần xác nhận bằng load test và ngân sách tài nguyên của hệ thống.

## 1. Vì sao một giới hạn duy nhất không đủ?

Giả sử API cho phép 100 request mỗi giây. Mười request lớn có thể tạo hàng nghìn subrequest, giữ nhiều buffer và chiếm connection lâu. Ngược lại, một user có thể gửi burst 100 request cùng lúc dù tốc độ trung bình theo phút thấp.

Các giới hạn bảo vệ những thứ khác nhau:

| Loại giới hạn | Kiểm soát | Ví dụ |
| --- | --- | --- |
| Request work limit | Chi phí tối đa của một request | Page size, payload bytes, fan-out |
| Rate limit | Tốc độ request mới | 50 request/giây/user |
| Concurrency limit | Số operation đồng thời | Tối đa 8 request đang chạy/tenant |
| Queue limit | Số công việc chờ | Tối đa 200 task trong queue |
| Resource limit | Tài nguyên đang bị chiếm | 20 connection tới downstream |
| Tenant quota | Phần capacity của tenant | 30% capacity tổng |
| Global limit | Tổng tải service | 500 request đồng thời |

Một request chỉ được admission nếu được tất cả limiter áp dụng cho phép và còn đủ deadline/resource budget.

## 2. Xác định tài nguyên cần bảo vệ

Trước khi đặt con số, xác định bottleneck:

- CPU: số phép tính, kích thước batch, thuật toán có cost cao.
- Heap: số object, payload bytes, queue và cache.
- Off-heap/direct memory: buffer, TLS, native allocator.
- Thread: worker đang chạy, task đang chờ và thread bị block.
- File/socket: số descriptor và connection đồng thời.
- Connection pool: connection tới HTTP upstream hoặc database.
- Downstream: concurrency, request rate, quota hoặc throughput của dependency.

Không phải mọi request đều có chi phí giống nhau. Endpoint tìm kiếm có thể tiêu thụ CPU và memory nhiều hơn endpoint đọc một object nhỏ. Một tenant có thể có workload batch dài hơn workload tương tác.

Đặt limit dựa trên resource thực sự bị tiêu thụ, sau đó kiểm chứng rằng các limit phối hợp không tạo bottleneck mới ở tầng khác.

## 3. Phân biệt rate, concurrency và queue

Rate là số yêu cầu được chấp nhận trong một đơn vị thời gian. Concurrency là số yêu cầu đang thực thi tại một thời điểm. Queue là số yêu cầu đã được nhận nhưng chưa thể thực thi.

Little's Law cho hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó L là số công việc trung bình trong hệ thống, lambda là throughput trung bình và W là thời gian trung bình trong hệ thống.

Nếu service xử lý 100 request/giây và mỗi request mất trung bình 200 ms:

\[
L = 100 \times 0.2 = 20
\]

Trung bình có khoảng 20 request đang ở trong hệ thống. Nếu thời gian xử lý tăng lên 1 giây mà throughput đến vẫn là 100 request/giây, nhu cầu concurrency trung bình tăng lên 100.

Rate limit không đủ khi service time tăng. Concurrency limit giúp giới hạn số tài nguyên bị giữ; queue limit giới hạn lượng công việc tích lũy khi capacity đã đầy.

## 4. Giới hạn công việc ngay trong một request

Request work limit ngăn một request hợp lệ về mặt xác thực nhưng tạo ra lượng công việc không hợp lý.

Ví dụ:

- Giới hạn body size và số phần tử trong payload.
- Giới hạn page size và số trang tối đa cho một lần export.
- Giới hạn số ID được truy vấn trong một batch.
- Giới hạn số downstream call được fan-out.
- Giới hạn độ sâu hoặc số node khi xử lý cây/graph.
- Giới hạn số file, số dòng hoặc số byte được giải nén.
- Giới hạn thời gian CPU hoặc deadline cho thuật toán.

Ví dụ API tìm kiếm có thể giới hạn:

| Tham số | Giới hạn minh họa |
| --- | ---: |
| Page size | 100 record |
| Filter conditions | 20 |
| Sort fields | 5 |
| Search depth | 3 |
| Downstream fan-out | 4 service |
| Response bytes | 2 MiB |

Các con số phải dựa trên query plan, payload và SLA thực tế. Kiểm tra sớm trước khi cấp phát buffer lớn hoặc khởi chạy fan-out.

## 5. Giới hạn theo request cost thay vì chỉ đếm request

Nếu các request có chi phí khác nhau, có thể gán cost unit:

- Read một record: 1 unit.
- Search nhiều điều kiện: 5 units.
- Export: 20 units.
- Batch lớn: cost tỷ lệ số item hoặc byte.

Ví dụ:

\[
C_{\text{request}} =
C_{\text{base}} +
N_{\text{items}} \times C_{\text{item}}
\]

Admission chỉ chấp nhận khi request cost không vượt budget còn lại.

Cost unit là mô hình gần đúng, không thay thế đo CPU, memory hoặc downstream usage. Hiệu chỉnh cost bằng profiling và telemetry; nếu một endpoint thay đổi implementation, cost model cũng cần review.

Không để client tự gửi cost và được tin cậy. Server tính cost từ route, payload đã validate và policy nội bộ.

## 6. Rate limit theo user

Per-user rate limit giúp ngăn một danh tính gửi quá nhiều request và bảo vệ quota chung.

Key nên dựa trên identity đã xác thực, ví dụ:

- Subject/user ID từ access token đã verify.
- API key đã được xác thực và ánh xạ tới principal.
- Service account ID.

Không tin một header tùy ý như X-User-Id nếu client có thể tự đặt. Không dùng email hoặc thông tin cá nhân làm metric label.

Ví dụ policy:

| User tier | Rate | Burst |
| --- | ---: | ---: |
| Basic | 10 request/giây | 20 |
| Standard | 30 request/giây | 60 |
| Premium | 100 request/giây | 200 |

Rate và burst phải được cấu hình theo SLA và capacity. Một user có thể hợp lệ ở rate limit nhưng vẫn chiếm concurrency nếu request chạy rất lâu; nên kết hợp per-user in-flight cap.

## 7. Giới hạn đồng thời theo user

Per-user concurrency cap giới hạn số request đang thực thi cùng lúc cho một user.

Ví dụ:

- User basic: tối đa 2 request đồng thời.
- User standard: tối đa 5.
- User premium: tối đa 10.

Khi đạt cap, request mới có thể bị từ chối ngay hoặc chờ một khoảng ngắn có giới hạn. Không xếp hàng vô hạn theo user.

Concurrency limit hữu ích với endpoint tạo report, export, search nặng hoặc các operation giữ resource lâu. Nó cũng ngăn một user mở hàng trăm request song song dù rate limiter theo cửa sổ vẫn cho phép burst.

Nếu giới hạn được thực hiện trong từng JVM, user có thể nhận thêm quota khi request được phân phối sang replica khác. Cần xác định rõ đây là local cap hay global cap.

## 8. Giới hạn theo tenant và fairness

Tenant là một đơn vị phân bổ capacity nghiệp vụ. Một tenant lớn có thể tạo nhiều user và service account; chỉ giới hạn theo user sẽ không ngăn tổng traffic của tenant chiếm hết capacity.

Per-tenant policy có thể gồm:

- Request rate.
- Concurrent request.
- Tổng byte hoặc cost unit.
- Số job nền đang chạy.
- Số downstream operation.
- Queue depth và thời gian chờ.

Ví dụ budget tổng 100 concurrency:

| Tenant class | Quota minh họa |
| --- | ---: |
| Shared/basic tenants | 40 |
| Business tenants | 40 |
| Reserved/priority capacity | 15 |
| Operational headroom | 5 |

Không để mỗi tenant tự giả định rằng họ được dùng toàn bộ quota global. Tenant quota phải cộng lại không vượt budget service, trừ phần reserve được định nghĩa rõ.

## 9. Fairness giữa tenant

Fairness giúp một tenant không chiếm toàn bộ tài nguyên khiến tenant khác bị starvation.

Các chiến lược:

- Fixed quota: mỗi tenant có giới hạn riêng.
- Weighted fair sharing: quota theo trọng số hoặc tier.
- Reserved capacity: dành phần capacity cho workload quan trọng.
- Work-conserving sharing: tenant nhàn rỗi có thể nhường capacity chưa dùng cho tenant khác.
- Priority queue: công việc quan trọng được xử lý trước theo policy.

Fixed quota dễ dự đoán nhưng có thể để capacity nhàn rỗi. Work-conserving sharing tận dụng tốt hơn nhưng cần global scheduler hoặc cơ chế borrow/return có giới hạn.

Không để tenant mượn reserve vô thời hạn. Đặt lease, expiry hoặc giới hạn borrow và bảo đảm capacity ưu tiên có thể được thu hồi theo quy tắc rõ ràng.

## 10. Tenant key phải được xác thực và ổn định

Tenant ID thường đến từ token, API key hoặc gateway context. Phải xác minh tenant membership trước khi áp dụng quota.

Không dùng trực tiếp giá trị tenant do request body cung cấp nếu người gọi có thể giả mạo. Nếu một user có quyền truy cập nhiều tenant, xác định quota theo tenant context đã được authorize cho request đó.

Chuẩn hóa key:

- Dùng internal tenant identifier ổn định.
- Giới hạn độ dài và định dạng.
- Không dùng display name có thể đổi.
- Không đưa raw tenant ID vào metric label nếu cardinality lớn.
- Có chính sách cho tenant đã bị disable hoặc xóa.

Nếu tenant ID không hợp lệ, từ chối trước khi tạo rate-limiter state để tránh key churn.

## 11. Token bucket

Token bucket cho phép một tốc độ trung bình cùng burst hữu hạn.

Bucket có:

- Capacity B: số token tối đa.
- Refill rate r: số token được thêm mỗi giây.
- Current tokens T: số token hiện tại.
- Last refill time: mốc monotonic dùng để tính thời gian trôi qua.

Khi request cost là c:

1. Tính thời gian đã trôi qua từ lần refill trước.
2. Bổ sung token theo refill rate, không vượt capacity.
3. Nếu còn ít nhất c token, trừ c và chấp nhận.
4. Nếu không đủ, từ chối hoặc tính thời gian chờ theo policy.

Nếu request cost lớn hơn bucket capacity B, request không thể được chấp nhận dù chờ bao lâu. Từ chối ngay hoặc xử lý bằng một quota riêng cho workload lớn; không trả Retry-After giả định rằng token sẽ tích lũy vượt B.

~~~text
                 refill r tokens/sec
                         |
                         v
                 +---------------+
                 | Token bucket  |
                 | capacity = B  |
                 | tokens = T    |
                 +-------+-------+
                         |
                  request cost c
                         |
             +-----------+-----------+
             |                       |
          T >= c                   T < c
             |                       |
          accept                  reject/wait
             |                       |
         T = T - c              Retry-After
~~~

Token bucket phù hợp khi cần cho phép burst ngắn nhưng vẫn giới hạn tốc độ dài hạn.

## 12. Công thức refill token bucket

Nếu refill rate là r token/giây và thời gian đã trôi qua là delta:

\[
T_{\text{new}} =
\min(B,\ T_{\text{old}} + r \times \Delta t)
\]

Sau đó request được chấp nhận nếu:

\[
T_{\text{new}} \geq C_{\text{request}}
\]

Thời gian cần chờ gần đúng khi thiếu token:

\[
T_{\text{wait}} =
\frac{C_{\text{request}} - T_{\text{new}}}{r}
\]

Nếu refill rate bằng 0 và token không đủ, request không thể tự được admission bằng cách chờ; phải từ chối hoặc thay đổi policy.

Trong triển khai thật, tránh dùng floating-point không kiểm soát cho phép tính token nếu sai số có thể tạo quota vượt. Có thể lưu fixed-point integer hoặc dùng implementation đã được kiểm chứng.

## 13. Fixed window và burst tại ranh giới cửa sổ

Fixed window đếm số request trong từng khoảng thời gian cố định:

- Tối đa 100 request từ 10:00:00 đến 10:00:59.
- Counter reset ở 10:01:00.

Nhược điểm là burst ở ranh giới. Client có thể gửi 100 request ngay cuối cửa sổ và 100 request ngay đầu cửa sổ tiếp theo, tạo gần 200 request trong một khoảng rất ngắn.

Fixed window đơn giản và rẻ, phù hợp khi policy chấp nhận burst theo boundary. Nếu cần giới hạn burst chính xác hơn, dùng token bucket hoặc sliding window.

## 14. Sliding window

Sliding window tính request trong một khoảng thời gian trượt thay vì reset cứng theo phút.

Các cách triển khai:

- Log từng timestamp: chính xác nhưng tốn memory theo số request.
- Counter theo các sub-window: tiết kiệm hơn nhưng xấp xỉ.
- Sliding window counter: kết hợp current và previous window theo tỷ lệ thời gian.

Sliding window giảm burst boundary nhưng có chi phí lưu state và đồng bộ cao hơn fixed window. Với cardinality lớn, log từng request cho mỗi key có thể tạo memory tăng theo traffic.

Chọn độ chính xác phù hợp với policy. Không cần lưu mọi timestamp nếu counter theo bucket nhỏ đã đáp ứng yêu cầu.

Limiter chạy trong một JVM nên dùng monotonic clock để tính refill interval. Sliding window phân tán cần một nguồn thời gian nhất quán cho các lần cập nhật; không so sánh raw nanoTime từ nhiều process. Nếu dùng timestamp từ datastore, thao tác đọc thời gian và cập nhật counter nên nằm trong cùng transaction/script, đồng thời xử lý trường hợp clock bị điều chỉnh lùi theo policy đã chọn.

## 15. Leaky bucket và smoothing

Leaky bucket xử lý request theo tốc độ đầu ra ổn định. Công việc đến nhanh hơn khả năng xử lý sẽ được xếp vào queue hoặc bị từ chối khi queue đầy.

Token bucket thường cho burst trong giới hạn; leaky bucket hướng tới làm mượt tốc độ xử lý.

Queue phải bounded. Leaky bucket với queue vô hạn chỉ chuyển overload thành latency và memory growth.

Dùng smoothing khi downstream cần tốc độ đều hoặc khi batch producer có thể gửi burst lớn. Với request tương tác có deadline ngắn, từ chối sớm có thể tốt hơn xếp hàng.

## 16. Rate limit không thay thế concurrency limit

Giả sử service cho phép 20 request/giây. Nếu mỗi request mất 10 giây, concurrency có thể tiến tới khoảng:

\[
L = 20 \times 10 = 200
\]

Rate vẫn đúng policy nhưng 200 operation có thể cùng giữ connection, buffer hoặc thread.

Kết hợp:

- Rate limit để giới hạn tốc độ admission.
- Concurrency limit để giới hạn operation đang chạy.
- Queue limit để giới hạn lượng công việc chờ.
- Deadline để giới hạn thời gian giữ công việc.

Chỉ chấp nhận request khi tất cả các giới hạn tương ứng đều cho phép.

## 17. Global service concurrency cap

Service cần một giới hạn tổng để bảo vệ process và dependency.

Ví dụ Java dùng Semaphore:

~~~java
Semaphore serviceSlots = new Semaphore(200);

if (!serviceSlots.tryAcquire()) {
    throw new ServiceOverloadedException();
}
try {
    handleRequest();
} finally {
    serviceSlots.release();
}
~~~

Ví dụ này giới hạn concurrency trong một JVM. Nếu có 5 replica, tổng potential là 1.000 permit. Để giữ global cap 200, phải chia quota theo replica hoặc dùng coordinator/limiter phân tán.

Permit chỉ được release đúng một lần khi operation thật sự kết thúc. Nếu caller timeout nhưng task vẫn chạy, không release permit sớm khi task vẫn giữ resource hoặc đang thực thi.

## 18. Downstream bulkhead

Một service có thể phụ thuộc nhiều downstream:

- Database.
- Payment provider.
- Search service.
- Object storage.
- Identity provider.

Nếu tất cả dùng chung một executor hoặc semaphore, dependency chậm có thể chiếm hết worker và làm các dependency khác bị starvation.

Tạo bulkhead riêng theo dependency hoặc nhóm route:

~~~text
Incoming requests
       |
       v
Service admission
       |
       +------> Database bulkhead ----> Database
       |
       +------> Search bulkhead ------> Search service
       |
       +------> Payment bulkhead -----> Payment provider
~~~

Mỗi bulkhead có concurrency cap, queue policy, timeout và metrics riêng. Tổng capacity vẫn phải nằm trong ngân sách thread, connection và memory của service.

## 19. Giới hạn theo downstream request rate và concurrency

Dependency có thể có hai loại quota:

- Rate quota: ví dụ 500 API calls/giây.
- Concurrent quota: ví dụ tối đa 40 request đồng thời.

Service phải tuân thủ cả hai. Nếu downstream giới hạn theo API key, áp dụng limiter theo đúng credential/quota scope. Nếu nhiều service dùng chung key, quota cần được chia giữa các service.

Một limiter cục bộ ở mỗi replica có thể nhân quota. Nếu 4 replica đều cho phép 100 calls/giây, downstream có thể nhận 400 calls/giây.

Khi quota downstream là global, dùng centralized rate limit, static partition có headroom hoặc gateway hỗ trợ quota toàn cục.

## 20. Giới hạn fan-out trong một request

Một request tổng hợp có thể gọi nhiều dependency hoặc gọi cùng dependency nhiều lần. Giới hạn request rate bên ngoài không kiểm soát được fan-out.

Đặt:

- Max downstream calls trên mỗi request.
- Max parallel calls.
- Max total response bytes.
- Max total work cost.
- Deadline chung cho toàn bộ fan-out.

Ví dụ một request lấy dashboard từ 4 service có thể gọi 4 downstream song song. Nếu cho phép 100 request/giây, hệ thống có thể tạo tới 400 downstream call/giây.

Fan-out nên bị giới hạn cả về số lượng lẫn concurrency. Không tạo CompletableFuture cho hàng nghìn item cùng lúc rồi hy vọng executor sẽ điều tiết; tạo công việc theo batch hoặc bounded concurrency.

## 21. Bounded queue và admission control

Queue hấp thụ burst ngắn khi arrival rate tạm thời cao hơn service rate. Nhưng queue giữ object, payload và request context trong heap.

Nếu queue có Q task, kích thước retained trung bình mỗi task là M:

\[
B_{\text{queue}} \approx Q \times M
\]

Ví dụ queue 2.000 task, mỗi task giữ trung bình 32 KiB:

\[
B_{\text{queue}} \approx 62.5\text{ MiB}
\]

Chưa tính object overhead, closure, trace context và buffer phụ. Queue size phải được chọn từ memory budget và deadline.

Khi queue đầy:

- Reject sớm.
- Shed low-priority work.
- Dùng caller-runs chỉ khi không gây blocking nguy hiểm cho event loop.
- Trả tín hiệu backpressure.
- Tạm dừng producer nếu protocol hỗ trợ pull/demand.

Không dùng queue vô hạn để tránh rejection. Nó biến overload thành memory pressure và latency không giới hạn.

## 22. Backpressure trong streaming và message processing

Với streaming, producer không nên đọc hoặc phát dữ liệu nhanh hơn consumer có thể xử lý.

Các cơ chế:

- Reactive Streams demand.
- Bounded channel/queue.
- Giới hạn số message in-flight.
- Giới hạn byte outstanding.
- Consumer acknowledgment trước khi producer gửi thêm.
- Pause/resume đọc socket hoặc broker khi downstream chậm.

Giới hạn số message đơn thuần chưa đủ nếu message size biến động mạnh. Cần byte budget hoặc max message size.

Với message broker, kiểm tra semantics prefetch, acknowledgment và redelivery. Prefetch lớn có thể giữ nhiều message trong memory của consumer và làm một consumer chậm chiếm nhiều message chưa xử lý.

## 23. Thứ tự admission nhiều chiều

Một request có thể đi qua nhiều limiter:

1. Xác thực identity và tenant.
2. Kiểm tra payload size và request work cost.
3. Kiểm tra per-user rate/concurrency.
4. Kiểm tra per-tenant rate/concurrency.
5. Kiểm tra global service capacity.
6. Kiểm tra downstream quota/bulkhead khi chuẩn bị gọi dependency.
7. Kiểm tra deadline còn đủ cho công việc.

Đặt các check rẻ và không tiêu thụ tài nguyên trước các bước đắt. Tuy nhiên, thứ tự cần cân nhắc fairness và atomicity.

Nếu limiter A đã trừ token nhưng limiter B từ chối, token A có được hoàn lại không? Nếu không, request bị từ chối ở B vẫn tiêu thụ quota A. Có thể chấp nhận trong policy đơn giản, nhưng phải hiểu tác động.

## 24. Reservation, commit và rollback quota

Khi nhiều limiter phải cùng chấp thuận, có thể dùng reservation:

1. Reserve quota ở các chiều cần thiết.
2. Nếu tất cả thành công, commit admission.
3. Nếu một bước thất bại, release các reservation đã lấy.
4. Nếu request được nhận nhưng sau đó hủy, release concurrency permit; token rate thường không hoàn lại trừ khi policy định nghĩa.

Rate token và concurrency permit có lifecycle khác nhau:

- Token rate biểu diễn quyền tạo thêm load trong cửa sổ thời gian; thường đã tiêu thụ khi request được nhận.
- Concurrency permit biểu diễn resource đang bị chiếm; phải trả khi operation kết thúc.

Không hoàn lại rate token tự động khi request thất bại do downstream nếu điều đó cho phép client liên tục tạo tải rồi retry mà không bị giới hạn. Chọn policy theo mục tiêu bảo vệ.

## 25. Local limiter và distributed limiter

Local limiter chạy trong một JVM:

- Latency thấp.
- Không phụ thuộc network.
- Dễ triển khai.
- Mỗi replica có state riêng.

Distributed limiter chia sẻ quota qua Redis, database, gateway hoặc control plane:

- Có thể áp dụng quota toàn cluster.
- Cần atomic update.
- Có network latency và failure mode.
- Phải xử lý key expiration, failover và consistency.

Chọn theo phạm vi quota:

| Phạm vi | Cách triển khai gợi ý |
| --- | --- |
| Một event loop/process | Local semaphore hoặc token bucket |
| Một replica | Local limiter với metric rõ ràng |
| Toàn service nhiều replica | Distributed limiter hoặc quota partition |
| Nhiều service dùng chung dependency | Gateway/shared quota coordinator |
| Nhiều region | Quota partition theo region hoặc coordinator có semantics rõ |

Không gọi local limit là global limit nếu chưa nhân với replica count và surge.

## 26. Chia quota tĩnh giữa các replica

Nếu global rate budget là 1.000 request/giây và có tối đa 5 replica, chia đều có thể cấp 200 request/giây mỗi replica.

Ưu điểm:

- Không cần distributed check trên mỗi request.
- Dễ dự đoán upper bound nếu replica maximum được kiểm soát.
- Hoạt động khi limiter service tạm thời không khả dụng.

Nhược điểm:

- Replica ít tải vẫn giữ quota chưa dùng.
- Replica nóng có thể bị throttle dù replica khác nhàn rỗi.
- Autoscaling làm thay đổi phân bổ cần coordination.
- Rolling deployment có thể làm tổng quota tăng nếu tính sai surge.

Tính quota trên số replica tối đa có thể cùng hoạt động, gồm rollout overlap. Không chia theo desired replica count nếu actual surge có thể lớn hơn.

## 27. Distributed limiter và atomicity

Distributed token bucket cần cập nhật token count và last-refill time một cách nguyên tử. Nếu đọc rồi ghi bằng hai lệnh riêng, hai request đồng thời có thể cùng thấy đủ token và cùng được admission.

Trong limiter local, last-refill time nên lấy từ monotonic clock của process. Trong limiter phân tán, dùng nguồn thời gian có thẩm quyền tại datastore hoặc coordinator ngay trong thao tác atomic. Không gửi giá trị System.nanoTime() từ client tới Redis hoặc máy khác vì origin không dùng chung. Nếu nguồn thời gian phân tán lùi, không tạo token từ delta âm và không kéo last-refill timestamp lùi theo; giữ mốc cũ, chờ clock bắt kịp và ghi metric để phát hiện clock anomaly.

Có thể dùng:

- Redis Lua script để đọc, refill và trừ token trong một thao tác.
- Transaction/atomic operation của datastore.
- API rate limiter đã hỗ trợ distributed semantics.
- Gateway quản lý quota tập trung.

Đặt TTL cho state của key để thu hồi limiter không còn hoạt động, nhưng TTL chỉ dọn state sau idle period; vẫn cần giới hạn key creation và memory của store.

Nếu distributed store chậm hoặc unavailable, policy phải rõ:

- Fail closed: từ chối khi không thể xác minh quota.
- Fail open có local emergency cap: tiếp tục trong giới hạn bảo thủ.
- Dùng quota partition đã cấp trước: replica dùng phần được phân bổ.

Không có lựa chọn chung đúng cho mọi hệ thống. Cân nhắc mức độ nhạy cảm của downstream và khả năng chịu gián đoạn.

## 28. Key cardinality và chống tạo limiter state vô hạn

Nếu mỗi request tạo limiter state cho một key mới, map hoặc Redis keyspace có thể tăng không giới hạn.

Key rủi ro:

- Raw IP với địa chỉ giả mạo hoặc churn cao.
- Request ID.
- URL đầy đủ.
- User ID chưa xác thực.
- Arbitrary tenant ID do caller gửi.
- Header hoặc query param tùy ý.

Biện pháp:

- Xác thực trước khi tạo state.
- Giới hạn key length và format.
- TTL cho state idle.
- Maximum number of active keys.
- Admission policy cho unknown key.
- Aggregate theo subnet/tier khi phù hợp và hợp pháp.
- Theo dõi key creation và eviction rate.

Không dùng TTL đơn lẻ làm hard memory cap. Một burst lớn có thể tạo rất nhiều key trước khi TTL hết hạn.

## 29. Retry có thể khuếch đại overload

Khi downstream chậm, client có thể retry. Nếu service cũng retry nội bộ, một request gốc tạo nhiều attempt:

\[
R_{\text{downstream}} =
R_{\text{incoming}} \times A_{\text{average}}
\]

Nếu incoming là 100 request/giây và trung bình mỗi request tạo 3 attempt, downstream nhận khoảng 300 attempt/giây.

Giới hạn retry:

- Retry budget theo request và theo service.
- Deadline end-to-end.
- Exponential backoff có jitter.
- Chỉ retry lỗi tạm thời và operation idempotent.
- Không retry đồng loạt khi circuit breaker đang mở.
- Giới hạn tổng attempt và concurrency retry.

Không để retry chiếm toàn bộ downstream bulkhead. Có thể dành permit riêng hoặc giới hạn retry thấp hơn traffic ban đầu.

## 30. Phản hồi khi bị rate limit hoặc overload

Chọn HTTP status theo nguyên nhân:

| Trường hợp | Phản hồi thường dùng |
| --- | --- |
| User/tenant vượt quota policy | 429 Too Many Requests |
| Service không đủ capacity tạm thời | 503 Service Unavailable |
| Payload quá lớn | 413 Content Too Large |
| Request cost hoặc tham số vượt giới hạn | 400 hoặc 422 tùy API contract |
| Dependency quá tải và không thể xử lý | 503 hoặc lỗi gateway phù hợp |

Nếu có thể tính thời gian retry, gửi Retry-After theo HTTP semantics. Không gửi giá trị chính xác tới mức tiết lộ thông tin nội bộ không cần thiết.

Thông điệp lỗi nên nêu loại limit và cách caller điều chỉnh. Không trả raw limiter key hoặc tenant state nội bộ.

## 31. Retry-After và client behavior

Client cần:

- Tôn trọng Retry-After.
- Thêm jitter để tránh mọi client retry cùng thời điểm.
- Không retry lỗi validation hoặc quota cố định.
- Giảm concurrency khi nhận 429/503 liên tục.
- Dùng deadline tổng và giới hạn số attempt.

Nếu server trả Retry-After 2 giây, client không nên retry sau 10 ms. Nếu nhiều client cùng retry ngay tại mốc 2 giây, jitter giúp phân tán burst.

Server không thể kiểm soát hoàn toàn client behavior, vì vậy vẫn cần limiter và admission control ở phía server.

## 32. Adaptive concurrency limit

Static concurrency cap dễ vận hành nhưng không phản ứng theo latency thay đổi. Adaptive limiter điều chỉnh giới hạn dựa trên tín hiệu như latency, queueing hoặc thời gian round-trip.

Một số chiến lược dùng:

- Additive increase / multiplicative decrease.
- Gradient-based concurrency control.
- Vegas-style queueing signal.
- Latency target và in-flight request count.

Ý tưởng chung:

- Khi latency ổn định và không có queueing, tăng giới hạn từ từ.
- Khi latency tăng cho thấy queueing, giảm giới hạn nhanh hơn.
- Đặt min/max cap cứng.
- Làm mượt tín hiệu để tránh dao động.

Adaptive limiter không thay thế hard resource budget. Nếu tín hiệu sai hoặc workload thay đổi mạnh, limiter có thể tăng quá mức; luôn giữ maximum an toàn và theo dõi thay đổi.

## 33. Đo lường từng chiều

Metric cần phân biệt request bị từ chối ở đâu:

| Metric | Ý nghĩa |
| --- | --- |
| admission_allowed_total | Số request được admission |
| admission_rejected_total | Tổng request bị từ chối |
| rate_limited_total | Bị từ chối do rate quota |
| concurrency_limited_total | Bị từ chối do in-flight cap |
| tenant_quota_rejected_total | Bị từ chối do tenant budget |
| downstream_bulkhead_rejected_total | Bị từ chối do dependency cap |
| queue_depth | Công việc đang chờ |
| queue_wait_seconds | Thời gian chờ queue |
| in_flight_requests | Request đang chạy |
| limiter_tokens | Token hiện có nếu phù hợp |
| limiter_key_count | Số limiter state đang tồn tại |
| downstream_in_flight | Operation đang chạy tới dependency |
| downstream_latency_seconds | Latency của dependency |

Dùng label có cardinality thấp như route template, limit dimension, tenant tier và dependency name. Không đưa raw user ID, tenant ID hoặc request ID vào label.

## 34. Dashboard và cảnh báo

Dashboard nên hiển thị:

- Arrival rate và accepted rate.
- Rejection rate theo lý do.
- In-flight request và concurrency cap.
- Queue depth và queue wait p95/p99.
- Per-tenant quota usage theo tier hoặc top-N có sampling.
- Downstream concurrency, latency và error rate.
- CPU, heap, direct memory, thread và connection pool.
- Limiter key count, state creation và eviction rate.

Cảnh báo ví dụ:

| Mức | Tín hiệu | Hành động |
| --- | --- | --- |
| Warning | Rejection rate tăng liên tục | Xác định dimension bị chạm |
| Critical | Global concurrency chạm cap và queue tăng | Shed load hoặc giảm producer |
| Dependency risk | Downstream latency và in-flight cùng tăng | Giảm bulkhead concurrency |
| Memory risk | Queue depth hoặc limiter key count tăng nhanh | Kiểm tra bound và key churn |
| Fairness risk | Một tenant dùng gần hết quota trong thời gian dài | Kiểm tra tier, burst và reserved capacity |
| Retry storm | Attempt rate tăng nhanh hơn incoming rate | Giảm retry và mở circuit breaker |

Không cảnh báo chỉ dựa vào rejection count tuyệt đối. Một số request bị từ chối có thể là hành vi mong muốn của limiter; quan sát tỷ lệ, xu hướng và tác động tới SLA.

## 35. Runbook khi service quá tải

Khi CPU, heap, thread hoặc connection pool tiến gần giới hạn:

1. Xác định request rate, accepted rate và in-flight concurrency.
2. Xem queue depth, queue wait và rejection theo dimension.
3. Xác định route hoặc request cost tạo tải cao.
4. Kiểm tra per-user và per-tenant fairness.
5. Xem downstream latency, in-flight và bulkhead saturation.
6. Giảm batch/fan-out hoặc tạm dừng workload nền.
7. Bật load shedding theo priority nếu cần.
8. Giữ deadline và retry budget; không tăng retry.
9. Kiểm tra resource utilization sau khi giảm tải.
10. Chỉ tăng limit khi capacity đã được đo và xác nhận.

Không tăng concurrency chỉ vì queue đang dài. Queue dài có thể là dấu hiệu service rate thấp hơn arrival rate; tăng concurrency có thể làm downstream chậm hơn và giữ thêm memory.

## 36. Runbook khi một tenant chiếm capacity

Khi một tenant làm ảnh hưởng tenant khác:

1. Xác minh tenant identity và quota policy.
2. Xem rate, concurrency, queue và cost theo tenant tier.
3. Xác định endpoint hoặc job tạo tải.
4. Kiểm tra request cost và fan-out.
5. Giảm admission hoặc concurrency của tenant đó theo policy.
6. Bảo vệ reserved capacity cho workload quan trọng.
7. Xác nhận các tenant khác phục hồi latency.
8. Review quota dựa trên nhu cầu và SLA thực tế.

Không block toàn bộ tenant chỉ vì một endpoint của họ vượt quota nếu policy cho phép giới hạn theo route/workload class.

## 37. Kiểm thử limiter và fairness

Kiểm thử cần bao gồm:

- Token bucket cho phép burst đúng capacity nhưng giới hạn tốc độ dài hạn.
- Fixed window boundary burst.
- Sliding window counter trong các boundary.
- Nhiều request cùng lúc tranh token.
- Concurrency permit được release khi success, exception, timeout và cancellation.
- Request bị từ chối ở limiter sau không làm rò reservation ở limiter trước.
- Tenant A tải cao không làm tenant B bị starvation.
- Replica scale up/down và rolling surge không nhân quota ngoài dự kiến.
- Distributed limiter chịu concurrent update và store timeout.
- Limiter store unavailable theo đúng fail-open/fail-closed policy.
- Key churn không làm state tăng không giới hạn.
- Downstream chậm không làm queue và retry tăng vô hạn.

Dùng clock giả cho token refill và deadline. Dùng barrier/load test để tạo contention thật. Không dùng sleep dài trong unit test để đo rate limiter nếu có thể inject ticker.

## 38. Checklist giới hạn theo request, user, tenant và downstream

- [ ] Đã xác định resource bottleneck cần bảo vệ.
- [ ] Có giới hạn payload, page size, batch size và fan-out theo request.
- [ ] Request cost được tính từ dữ liệu đã validate, không tin client.
- [ ] Per-user key dựa trên identity đã xác thực.
- [ ] Có cả rate cap và concurrency cap khi workload giữ resource lâu.
- [ ] Tenant quota được tính trong global service budget.
- [ ] Có fairness, reserved capacity và chính sách borrow rõ ràng.
- [ ] Token bucket hoặc sliding/leaky window phù hợp với burst policy.
- [ ] Queue có giới hạn số phần tử và/hoặc tổng byte.
- [ ] Có bulkhead riêng cho downstream quan trọng.
- [ ] Downstream rate và concurrency quota được tính trên toàn bộ caller.
- [ ] Fan-out và parallelism mỗi request bị giới hạn.
- [ ] Multi-limiter admission có reservation/rollback semantics rõ.
- [ ] Local quota không bị nhầm với global quota.
- [ ] Distributed limiter có atomic update và failure policy.
- [ ] Key cardinality, TTL và maximum state được kiểm soát.
- [ ] Retry có deadline, backoff, jitter và attempt budget.
- [ ] Response 429/503/413 đúng nguyên nhân và có Retry-After khi phù hợp.
- [ ] Metrics tách lý do rejection và không dùng raw ID làm label.
- [ ] Có dashboard, alert và runbook cho overload/fairness.
- [ ] Load test xác nhận SLA, resource headroom và quota ở mức replica tối đa.

Giới hạn theo request, user, tenant và downstream là một hệ thống admission nhiều chiều. Request limit kiểm soát chi phí của một operation; rate limit kiểm soát tốc độ; concurrency và queue limit kiểm soát lượng công việc đang giữ tài nguyên hoặc chờ xử lý; tenant quota bảo đảm fairness; downstream bulkhead bảo vệ dependency. Token bucket phù hợp với burst có giới hạn, còn bounded queue và backpressure ngăn overload biến thành memory growth. Khi chạy nhiều replica, phải tính quota ở phạm vi toàn cluster hoặc chia partition có headroom. Cuối cùng, theo dõi lý do rejection, queueing, downstream latency và resource utilization để điều chỉnh limit theo SLA và capacity đã kiểm chứng.
