# Giới hạn thời gian chờ theo từng dependency

Một request của ứng dụng thường đi qua nhiều dependency: database, cache, dịch vụ xác thực, API nội bộ, message broker hoặc nhà cung cấp bên ngoài. Nếu một dependency chậm, request có thể giữ thread, connection, worker slot và bộ nhớ lâu hơn dự kiến. Khi nhiều request cùng chờ, hệ thống cạn tài nguyên và một sự cố cục bộ có thể lan sang các thành phần khác. Timeout được đặt đúng cách giúp giới hạn thời gian một thao tác chờ, bảo vệ tài nguyên và để hệ thống chuyển sang retry, fallback hoặc trả lỗi trong thời hạn mà caller chấp nhận.

Một timeout chung cho toàn ứng dụng thường không đủ. Mỗi dependency có đặc tính latency, độ tin cậy, kiểu giao tiếp và mức độ quan trọng khác nhau. Thời gian chờ lấy connection từ pool không giống thời gian kết nối TCP; thời gian đọc một response nhỏ không giống tải một object lớn; một lời gọi cache có thể cần budget ngắn hơn truy vấn database. Cần đặt giới hạn theo dependency và operation, đồng thời giữ tổng thời gian xử lý trong deadline của request đầu cuối.

Bài học này hướng dẫn phân biệt timeout với deadline, chia ngân sách thời gian cho từng dependency, truyền deadline qua nhiều service, kiểm soát retry và cancellation, chọn timeout theo phân bố latency, quan sát timeout theo từng pha và xây kịch bản kiểm thử. Mục tiêu là chứng minh dependency chậm không giữ tài nguyên vô hạn, không tạo retry storm và không khiến hệ thống vượt quá thời gian phản hồi đã cam kết.

## 1. Timeout và deadline khác nhau thế nào?

Timeout giới hạn thời gian chờ cho một thao tác cụ thể. Deadline là thời điểm muộn nhất mà toàn bộ operation còn được phép hoàn tất. Một request có thể có deadline tổng 2 giây nhưng gọi lần lượt cache, inventory và payment với timeout riêng. Tổng các timeout không được vượt deadline còn lại.

| Khái niệm | Phạm vi | Ví dụ |
|---|---|---|
| Connect timeout | Thiết lập kết nối | Tối đa 150 ms để kết nối tới database |
| Pool acquire timeout | Chờ lấy connection/worker | Tối đa 80 ms chờ connection trong pool |
| Read timeout | Chờ dữ liệu phản hồi | Tối đa 400 ms không nhận được dữ liệu |
| Request timeout | Một lần gọi dependency | Một HTTP call phải hoàn tất trong 500 ms |
| Attempt timeout | Một lần thử trong chuỗi retry | Mỗi attempt tối đa 300 ms |
| Overall deadline | Toàn bộ operation | Request phải kết thúc trước 2 giây |

Một request timeout không nhất thiết hủy công việc ở phía server. Caller có thể ngừng chờ trong khi dependency vẫn tiếp tục truy vấn hoặc ghi dữ liệu. Vì vậy, timeout cần được kết hợp với cancellation, idempotency và cơ chế kiểm tra trạng thái operation.

### 1.1. Timeout không phải là bằng chứng operation thất bại

Nếu caller mất response sau khi dependency đã commit, kết quả ở phía server có thể thành công dù caller nhận timeout. Trước khi retry một thao tác có side effect, cần truy vấn operation ID hoặc dùng idempotency key ổn định. Không tạo operation mới chỉ vì response đến muộn.

### 1.2. Deadline là ngân sách dùng chung

Khi một service gọi service khác, service con phải nhận phần thời gian còn lại. Nếu mỗi hop đặt lại timeout 2 giây, chuỗi 5 hop có thể kéo dài gần 10 giây dù caller chỉ chờ 2 giây. Deadline cần được truyền xuyên suốt thay vì khởi tạo lại ở từng tầng.

## 2. Bắt đầu từ thời hạn phản hồi đầu cuối

Trước khi chọn timeout cho dependency, xác định thời hạn mà caller hoặc SLO yêu cầu. Ví dụ, API có latency budget 1.5 giây ở p99. Ngân sách này phải bao gồm:

- Nhận request, xác thực và validate.
- Xử lý nội bộ và lập kế hoạch.
- Chờ connection pool.
- Gọi các dependency.
- Retry nếu được phép.
- Serialize response và trả về caller.
- Khoảng dự phòng cho scheduling, network và biến động.

Không dành toàn bộ deadline cho dependency đầu tiên. Nếu phần xử lý nội bộ và response cần 200 ms, thì ngân sách dependency phải thấp hơn deadline tổng tương ứng.

### 2.1. Phân biệt latency budget với timeout cấu hình

Latency budget là phần thời gian nghiệp vụ có thể sử dụng. Timeout cấu hình là giới hạn kỹ thuật được áp dụng cho một operation. Timeout nên được suy ra từ budget, không chọn độc lập theo thói quen.

### 2.2. Chọn deadline theo caller

Một API đồng bộ cho người dùng có thể có deadline ngắn. Một job nền có thể được phép chạy lâu hơn nhưng vẫn cần timeout cho từng dependency và deadline tổng cho job. Không dùng cùng một cấu hình cho interactive request, batch job và background worker nếu chúng có yêu cầu khác nhau.

## 3. Chia ngân sách cho dependency tuần tự và song song

Các dependency có thể được gọi tuần tự hoặc song song. Cách chia budget phải phản ánh đồ thị thực thi.

### 3.1. Dependency tuần tự

Nếu A phải hoàn tất trước B, tổng thời gian gần bằng tổng thời gian của từng bước cộng thời gian xử lý nội bộ:

\[
T_{total} \approx T_A + T_B + T_{local}
\]

Ví dụ: đọc hồ sơ khách hàng mất tối đa 200 ms, sau đó gọi dịch vụ hạn mức mất tối đa 350 ms, xử lý nội bộ cần 100 ms. Deadline phải đủ cho tổng ngân sách và phần dự phòng.

### 3.2. Dependency song song

Nếu A và B chạy song song và cả hai đều bắt buộc, thời gian chờ gần bằng dependency chậm nhất:

\[
T_{parallel} \approx \max(T_A, T_B) + T_{join}
\]

Nếu chỉ một kết quả là đủ, có thể dùng điều kiện hoàn tất theo quorum hoặc first-success, nhưng phải định nghĩa rõ cách hủy các lời gọi còn lại.

### 3.3. Fan-out làm tăng rủi ro tail latency

Khi một request gọi nhiều dependency song song, xác suất ít nhất một dependency chậm tăng theo số nhánh. Một dependency có p99 tốt vẫn có thể làm request đầu cuối chậm khi fan-out rộng. Cần đo latency theo từng nhánh và tổng request, không suy ra end-to-end latency từ một dependency riêng.

### 3.4. Dự phòng cho join và xử lý nội bộ

Không đặt timeout dependency đúng bằng deadline tổng. Caller cần thời gian để xử lý kết quả, hủy nhánh còn lại, ghi log và trả response. Giữ một khoảng reserve có chủ đích.

## 4. Đặt timeout riêng cho từng dependency

Một cấu hình timeout nên được định nghĩa theo dependency và operation:

| Dependency/operation | Timeout cần xem xét | Lý do |
|---|---|---|
| Cache get | Ngắn | Thường là đường đọc nhanh, có fallback hoặc miss path |
| Database query | Theo loại query | Query đơn giản và báo cáo lớn có profile khác nhau |
| Database pool acquire | Ngắn và có giới hạn | Tránh giữ request chờ khi pool cạn |
| Identity/token endpoint | Theo latency và quota | Tránh làm startup hoặc request chờ vô hạn |
| Internal HTTP read | Theo SLO của service đích | Có thể truyền deadline từ caller |
| Payment write | Theo provider contract | Cần xử lý unknown outcome và idempotency |
| Object storage upload | Theo kích thước và throughput | Một timeout cố định có thể không phù hợp mọi object |
| Broker publish | Theo confirmation semantics | Timeout không chứng minh message chưa được nhận |

Không nhất thiết mỗi hostname có một timeout duy nhất. Một dependency có thể có nhiều operation với chi phí và mức độ quan trọng khác nhau. Cần tránh cấu hình quá chi tiết đến mức không thể quản lý; nhóm theo operation class khi semantics tương đương.

## 5. Phân biệt timeout theo từng pha của kết nối

Một lời gọi mạng có nhiều giai đoạn:

1. DNS resolution.
2. Chờ connection từ pool.
3. TCP connect.
4. TLS handshake và xác thực.
5. Gửi request.
6. Chờ response header hoặc first byte.
7. Đọc response body.
8. Deserialize và xử lý kết quả.

Một read timeout có thể chỉ giới hạn thời gian giữa các lần đọc dữ liệu, không giới hạn tổng thời gian tải body. Một số client có timeout cho cả call; một số client chỉ có connect/read timeout. Phải hiểu semantics thư viện đang dùng.

### 5.1. DNS timeout

DNS resolver có thể retry hoặc dùng cache. Nếu DNS chậm, thời gian kết nối bị tiêu thụ trước khi TCP connect bắt đầu. Kiểm tra DNS timeout, cache TTL và resolver retry để không làm request vượt deadline.

### 5.2. Pool acquire timeout

Nếu connection pool cạn, request có thể chờ trước khi gửi bất kỳ byte nào đến dependency. Chỉ đặt connect/read timeout mà không giới hạn pool wait vẫn có thể làm request treo lâu. Theo dõi pool wait riêng.

### 5.3. Connect và TLS timeout

Connect timeout giới hạn thời gian thiết lập socket. TLS handshake có thể cần giới hạn riêng tùy client. Khi dependency không thể nhận kết nối, timeout ngắn giúp giải phóng request nhanh hơn, nhưng phải tránh quá ngắn với network path hợp lệ.

### 5.4. Response header và body timeout

Dependency có thể trả header nhanh rồi gửi body rất chậm. Đặt giới hạn cho cả thời gian đến byte đầu tiên và tổng thời gian đọc body khi phù hợp. Với stream hoặc upload dài, dùng idle timeout và overall deadline theo semantics của operation.

## 6. Chọn giá trị timeout dựa trên dữ liệu latency

Không chọn timeout chỉ bằng một con số tròn hoặc bằng thời gian trung bình. Dùng latency distribution của dependency trong điều kiện tải đại diện:

- p50 cho hành vi thường gặp.
- p90/p95 để hiểu phần đuôi phổ biến.
- p99 hoặc cao hơn cho tail latency.
- Max/timeout count để nhận diện stall dài.
- Phân bố theo operation, payload, zone và thời điểm.

Timeout quá thấp gây false timeout: dependency có thể hoàn tất hợp lệ nhưng caller đã bỏ cuộc. Timeout quá cao giữ tài nguyên lâu và làm chậm phát hiện dependency failure.

### 6.1. Kết hợp SLO và tail latency

Nếu SLO end-to-end yêu cầu p99 dưới một giây, không thể đặt mỗi dependency timeout một giây rồi mong tổng request đạt SLO. Cần chia ngân sách nhỏ hơn và tính đến fan-out, local processing cùng retry.

### 6.2. Dùng baseline ở nhiều mức tải

Latency khi tải thấp có thể khác xa latency khi dependency gần saturation. Đo ở tải bình thường, tải cao nhưng hợp lệ và giai đoạn recovery. Timeout cần bảo vệ hệ thống ở điều kiện mục tiêu mà không che giấu saturation.

### 6.3. Tránh điều chỉnh timeout để che vấn đề capacity

Nếu p99 tăng vì connection pool hoặc database bị bão hòa, tăng timeout có thể chỉ làm nhiều request chờ hơn và tăng concurrency đang bị giữ. Tìm nguyên nhân queueing và resource saturation trước khi nới giới hạn.

## 7. Truyền deadline qua nhiều service

Khi service A gọi B rồi B gọi C, deadline tổng cần được truyền theo request context. Mỗi hop tính thời gian còn lại:

\[
T_{remaining} = T_{deadline} - T_{now}
\]

Service con đặt timeout không vượt thời gian còn lại sau khi trừ phần xử lý cần thiết. Nếu remaining budget đã hết, không bắt đầu lời gọi mới.

### 7.1. Truyền absolute deadline hay remaining duration?

Một giao thức có thể truyền absolute deadline hoặc remaining timeout. Absolute deadline thuận tiện khi các máy đồng bộ clock tốt; remaining duration tránh một số vấn đề lệch wall clock nhưng cần trừ thời gian đã tiêu thụ ở mỗi hop. Dùng cơ chế chuẩn của framework/protocol và không tự tạo header không thống nhất.

### 7.2. Clock skew

Không dùng wall clock không đồng bộ để tính deadline xuyên máy mà không tính sai số. Trong một process, dùng monotonic clock để đo duration. Khi truyền deadline qua network, cần hiểu framework chuyển đổi timestamp/duration ra sao.

### 7.3. Không reset deadline tại mỗi hop

Nếu mỗi service đặt lại timeout mặc định, chuỗi gọi có thể vượt thời hạn của caller. Deadline gốc cần được giữ trong context, kể cả khi service có timeout mặc định riêng cho request đến trực tiếp.

## 8. Ví dụ chia budget cho API nhiều dependency

Giả sử API tạo đơn có deadline tổng 1.2 giây. Nó cần kiểm tra inventory, xác thực payment và ghi order. Một budget minh họa:

| Công đoạn | Budget tối đa |
|---|---:|
| Validate và xử lý nội bộ | 100 ms |
| Inventory check | 250 ms |
| Payment authorization | 400 ms |
| Persist order | 200 ms |
| Response, scheduling và reserve | 250 ms |
| Tổng | 1.200 ms |

Nếu inventory và payment chạy song song, có thể phân bổ khác, nhưng phải tính dependency chậm nhất và join. Nếu payment timeout, API cần xác định operation có unknown outcome hay chưa được gửi; không tự động ghi order như thể payment thất bại chắc chắn.

Các con số chỉ minh họa cách lập ngân sách. Giá trị thực tế cần dựa trên SLO, latency distribution, provider contract và mức độ quan trọng của từng bước.

## 9. Timeout cho database và connection pool

Database client thường có nhiều giới hạn độc lập:

- Pool acquire timeout.
- Connect timeout.
- Login/authentication timeout.
- Statement/query timeout.
- Transaction timeout.
- Socket/read timeout.
- Overall request deadline.

Một query timeout không nhất thiết hủy transaction hoặc statement ở server ngay lập tức. Kiểm tra driver và database semantics để biết cancellation có được gửi và server có dừng công việc hay không.

### 9.1. Pool wait và pool exhaustion

Khi pool cạn, request chờ connection. Đặt pool acquire timeout ngắn hơn phần budget còn lại cho query. Nếu không lấy được connection, trả lỗi có phân loại thay vì chờ đến khi deadline tổng đã hết.

### 9.2. Statement timeout

Statement timeout bảo vệ database khỏi query chạy quá lâu. Chọn theo loại query và workload. Một báo cáo batch có thể cần giới hạn khác API interactive. Dùng timeout per operation class và giới hạn concurrency cho query nặng.

### 9.3. Transaction timeout

Transaction dài giữ lock và connection. Nếu caller timeout nhưng transaction vẫn chạy, contention có thể tiếp tục. Kiểm thử cần xác minh transaction bị rollback/cancel theo chính sách và không để lock tồn tại quá lâu.

### 9.4. Không che giấu deadlock bằng timeout dài

Deadlock cần được phát hiện và xử lý theo semantics database. Timeout quá dài khiến transaction và lock giữ lâu; timeout quá ngắn có thể hủy query hợp lệ. Theo dõi deadlock riêng thay vì gộp mọi lỗi thành timeout.

## 10. Timeout cho HTTP/gRPC và API nội bộ

Với HTTP client, phân biệt connect, response/read, call timeout và overall deadline. Với gRPC, deadline nên được truyền qua RPC context để server biết thời gian còn lại.

Các điểm cần xác minh:

- Timeout của client có bao gồm DNS, connect và TLS không?
- Response timeout là idle timeout hay overall body timeout?
- Deadline có được truyền đến server downstream không?
- Server có dừng công việc khi client cancel không?
- Proxy/service mesh có timeout riêng không?
- Retry ở SDK, proxy và application có chồng lặp không?
- Streaming call có idle timeout và max duration không?

Nếu service mesh có timeout 800 ms nhưng application client chờ 1.5 giây, caller có thể thấy lỗi từ proxy trước khi application timeout. Ghi rõ timeout owner ở từng lớp và đảm bảo chúng không mâu thuẫn.

## 11. Timeout cho thao tác ghi và unknown outcome

Với thao tác đọc, timeout thường có thể trả lỗi và thử lại theo policy. Với thao tác ghi, caller có thể không biết server đã commit hay chưa.

Ví dụ, payment provider nhận authorization nhưng response bị mất. Caller timeout. Nếu gửi authorization mới với ID khác, có thể tạo hai authorization.

Thiết kế an toàn:

- Dùng operation ID/idempotency key ổn định.
- Truy vấn trạng thái operation sau timeout nếu API hỗ trợ.
- Phân biệt not-sent, rejected, committed và unknown.
- Không retry side effect với identity mới.
- Có reconciliation cho trạng thái unknown kéo dài.
- Ghi provider reference và correlation ID.

Timeout là trạng thái của việc chờ response, không phải kết quả nghiệp vụ cuối cùng.

## 12. Retry phải nằm trong deadline tổng

Retry làm tăng xác suất thành công khi lỗi transient, nhưng cũng tăng tải và thời gian. Mỗi attempt cần timeout riêng, còn toàn bộ chuỗi retry phải tuân theo deadline tổng.

Một quy tắc đơn giản:

~~~text
remaining = deadline - now
if remaining <= reserve:
    stop

attempt_timeout = min(configured_attempt_timeout, remaining - reserve)
call_dependency(attempt_timeout)
~~~

Đây là pseudocode minh họa; implementation cần dùng monotonic clock và cancellation context của runtime.

### 12.1. Exponential backoff và jitter

Khoảng chờ retry có thể tăng dần và thêm jitter để các caller không retry cùng lúc. Tổng thời gian của attempt và delay phải nằm trong deadline. Nếu không còn budget, dừng retry.

### 12.2. Retry budget

Giới hạn số lần retry hoặc tỷ lệ retry so với request gốc. Nếu mỗi tầng tự retry 3 lần và có 4 tầng, một request logic có thể tạo rất nhiều attempt. Đặt một owner rõ cho retry và đo attempt amplification.

### 12.3. Chỉ retry lỗi phù hợp

Timeout, connection reset hoặc 503 có thể transient, nhưng cần xem operation semantics. Validation error, permission denied hoặc lỗi nghiệp vụ thường không nên retry. HTTP 429 có thể yêu cầu tôn trọng Retry-After.

### 12.4. Không retry khi deadline đã hết

Một attempt mới không có cơ hội hoàn tất nếu remaining budget thấp hơn thời gian tối thiểu cần thiết. Dừng sớm và trả lỗi có nguyên nhân rõ, thay vì gửi request chắc chắn bị bỏ dở.

## 13. Cancellation và công việc phía server

Khi caller timeout, client nên cancel request nếu protocol hỗ trợ. Server và dependency client cần truyền cancellation xuống các công việc con.

Kiểm tra:

- Thread hoặc task có nhận cancellation signal không?
- Database query có được cancel không?
- HTTP downstream call có bị hủy không?
- Stream/body reader có được đóng không?
- Connection có trở về pool ở trạng thái hợp lệ không?
- Background task có tiếp tục chạy sau khi caller bỏ cuộc không?
- Nếu không thể cancel side effect, operation có thể được truy vấn không?

Cancellation là tín hiệu hợp tác; không phải mọi thư viện hoặc server đều dừng ngay. Cần kiểm thử actual behavior và theo dõi công việc còn chạy sau timeout.

### 13.1. Orphan work

Orphan work là công việc tiếp tục tiêu thụ tài nguyên sau khi caller không còn chờ kết quả. Nhiều orphan request có thể làm dependency quá tải. Đo số task còn active sau client timeout và thời gian đến khi chúng kết thúc.

### 13.2. Không cancel công việc bền vững đã được chấp nhận

Một job đã được ghi bền vững vào queue có thể cần tiếp tục dù HTTP caller disconnect. Phân biệt request computation có thể cancel với operation đã được chấp nhận theo hợp đồng. Trả response timeout không nên xóa một job đã commit.

## 14. Hedged request và tail latency

Hedged request gửi một bản gọi bổ sung nếu attempt đầu quá chậm, thường đến replica khác. Cách này có thể giảm tail latency cho một số thao tác đọc idempotent, nhưng tăng tải và có thể làm dependency yếu hơn.

Chỉ cân nhắc khi:

- Có replica hoặc endpoint độc lập.
- Operation đọc an toàn và không tạo side effect.
- Có ngưỡng delay dựa trên latency distribution.
- Hủy attempt thừa khi có kết quả hợp lệ.
- Có quota và metric cho hedge.
- Dependency còn headroom.

Không dùng hedging như retry vô hạn. Với thao tác ghi, chỉ dùng nếu protocol và idempotency bảo vệ rõ ràng.

## 15. Timeout, circuit breaker và bulkhead phối hợp

Ba cơ chế bảo vệ các phần khác nhau:

- Timeout giới hạn thời gian một call chờ.
- Circuit breaker ngừng gửi call khi dependency liên tục thất bại.
- Bulkhead giới hạn số tài nguyên/in-flight call mà dependency có thể chiếm.

Nếu chỉ có timeout dài, nhiều request vẫn có thể đồng thời chờ đến hết timeout. Nếu chỉ có breaker, các call đang in-flight vẫn có thể treo. Nếu chỉ có bulkhead, request có thể chờ slot vô hạn nếu không có pool acquire timeout.

Một cấu hình hoàn chỉnh thường cần:

- Overall deadline.
- Pool/concurrency acquire timeout.
- Per-attempt timeout.
- Retry budget và backoff.
- Circuit breaker threshold/open duration.
- Bulkhead concurrency limit.
- Cancellation propagation.

Các giới hạn cần được phối hợp để không tạo khoảng trống hoặc vòng lặp retry.

## 16. Timeout cho cache, object storage và broker

### 16.1. Cache

Cache thường được dùng trong đường đọc nhanh. Timeout cần ngắn để tránh cache backend chậm làm mọi request chờ lâu. Nếu cache timeout, fallback đọc source chỉ nên thực hiện khi source còn capacity và operation cho phép.

### 16.2. Object storage

Upload/download có thời lượng phụ thuộc kích thước, băng thông và retry multipart. Cần phân biệt timeout của từng part, idle timeout và overall operation deadline. Nếu upload timeout, kiểm tra multipart state trước khi khởi động lại để tránh orphan part hoặc object không hoàn chỉnh.

### 16.3. Message broker

Publish timeout không chứng minh message chưa được nhận. Dùng message ID ổn định, producer confirmation semantics và idempotent consumer. Consumer processing timeout cần được phân biệt với visibility timeout hoặc ack deadline của broker.

### 16.4. Identity provider

Token request hoặc JWKS refresh bị chậm có thể làm nhiều request đồng thời chờ. Cache key material hợp lệ theo TTL, single-flight refresh và giới hạn concurrency để tránh refresh storm. Không tiếp tục dùng credential hết hạn chỉ để vượt timeout.

## 17. Quan sát timeout theo dependency và pha

Một metric timeout tổng không đủ để tìm nguyên nhân. Theo dõi:

- Timeout count/rate theo dependency và operation.
- Latency histogram và percentile.
- Pool acquire wait và pool exhaustion.
- DNS/connect/TLS/read/body duration.
- Overall deadline exceeded.
- Remaining budget tại mỗi hop.
- Retry attempts, delay và retry amplification.
- Cancellation requested/acknowledged.
- Orphan task count và duration.
- Circuit breaker state và rejection.
- Bulkhead queue/rejection.
- Downstream saturation và server-side completion.

### 17.1. Phân biệt caller timeout và server timeout

Caller có thể timeout trước khi server kết thúc. Gắn trace/correlation ID để so sánh client duration, server duration và downstream duration. Nếu server tiếp tục chạy lâu sau client timeout, cần đánh giá cancellation và resource leak.

### 17.2. Ghi nhận remaining budget

Log hoặc trace có thể ghi remaining budget khi bắt đầu mỗi downstream call. Điều này cho biết service có gọi dependency với quá ít thời gian còn lại hay không. Không ghi dữ liệu nhạy cảm trong trace.

### 17.3. Metric theo instance và phiên bản

Timeout behavior có thể khác do cấu hình giữa phiên bản hoặc zone. Gắn service version, dependency name và operation class; tránh label có cardinality vô hạn như request ID.

## 18. Chọn timeout và ngưỡng theo policy có version

Timeout nên được quản lý như cấu hình có owner:

- Dependency và operation class.
- Connect/pool/read/call timeout.
- Overall deadline.
- Retry attempts và backoff.
- Cancellation behavior.
- Version và thời điểm thay đổi.
- SLO hoặc latency distribution làm căn cứ.

Không đặt timeout tùy tiện trong nhiều file hoặc nhiều client wrapper. Một nguồn cấu hình rõ ràng giúp tránh service A dùng 300 ms còn service B gọi cùng dependency với 5 giây mà không có lý do.

### 18.1. Thay đổi an toàn

Khi giảm timeout, theo dõi false timeout và error rate. Khi tăng timeout, theo dõi in-flight request, pool occupancy và resource saturation. Rollout cấu hình theo nhóm nhỏ nếu tác động lớn.

### 18.2. Timeout khác nhau theo operation

Một query đọc key nhỏ và một export lớn có profile khác nhau. Dùng operation class có tên rõ thay vì một timeout global. Đảm bảo caller không thể tùy ý yêu cầu timeout dài vượt policy.

## 19. Kịch bản kiểm thử timeout

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Dependency phản hồi ngay dưới ngưỡng | Delay nhỏ hơn timeout | Request hoàn tất bình thường |
| Dependency vượt ngưỡng một chút | Delay lớn hơn timeout | Caller timeout đúng giới hạn |
| Connect stall | Chặn handshake hoặc accept | Connect timeout giải phóng call |
| Pool exhaustion | Giữ connection đến khi pool cạn | Acquire timeout hoạt động |
| Slow response body | Gửi header nhanh, body chậm | Read/overall body timeout đúng semantics |
| DNS delay | Làm resolver chậm trong sandbox | DNS budget không vượt deadline |
| TLS handshake delay | Làm chậm handshake | TLS timeout và error classification đúng |
| Caller deadline ngắn | Truyền deadline gần hết sang downstream | Service không reset timeout |
| Retry budget cạn | Cho dependency trả lỗi transient | Không gửi thêm attempt sau deadline |
| Cancellation | Caller disconnect hoặc cancel context | Công việc con dừng hoặc được theo dõi |
| Commit rồi mất response | Dependency commit nhưng response timeout | Operation ID/idempotency ngăn side effect trùng |
| Nhiều dependency cùng chậm | Fault nhiều nhánh trong fan-out | Tổng request vẫn nằm trong deadline |
| Timeout và recovery | Dependency chậm rồi phục hồi | Retry/probe không tạo burst thứ hai |
| Cấu hình lệch phiên bản | Một nhóm instance dùng timeout khác | Drift được phát hiện và đo theo version |

## 20. Cách chạy một bài test có thể tái lập

Một test timeout nên:

1. Tạo experiment ID và xác định dependency sandbox.
2. Ghi deadline tổng, timeout từng pha và retry policy.
3. Chạy workload baseline để đo latency bình thường.
4. Inject delay hoặc stall tại một pha xác định.
5. Gửi request có correlation ID và operation ID.
6. Đo thời gian caller chờ, server tiếp tục chạy và dependency hoàn tất.
7. Kiểm tra cancellation, connection release và orphan work.
8. Xác minh dữ liệu/side effect nếu operation có ghi.
9. Gỡ fault và xác nhận dependency phục hồi.
10. Chạy lại workload nhẹ để kiểm tra hệ thống trở về steady state.

Dùng fault proxy, test hook hoặc dependency stub để tạo delay xác định. Sleep trong test có thể giúp tạo khoảng thời gian, nhưng cần đồng bộ bằng barrier và ghi timestamp để tránh race.

### 20.1. Kiểm tra ranh giới timeout

Chạy các mức delay thấp hơn, gần bằng và cao hơn timeout. Chú ý sai số scheduling và network. Tiêu chí không nhất thiết là timeout chính xác từng millisecond, nhưng phải nằm trong tolerance đã định và không vượt deadline tổng đáng kể.

### 20.2. Kiểm tra nhiều hop

Tạo chuỗi service A gọi B gọi C. Làm C chậm và xác minh deadline được truyền đến C, B hủy hoặc kết thúc đúng hạn, A trả response trong budget. Đo cả server-side work sau khi caller đã timeout.

## 21. Ví dụ: API gọi inventory và payment

API tạo đơn có deadline 1.5 giây. Inventory check và payment authorization là hai dependency bắt buộc. Payment có latency biến động lớn hơn inventory.

Một thiết kế cần:

- Chia budget cho validate, inventory, payment, persist và response.
- Đặt pool/connect/read timeout riêng theo dependency.
- Truyền deadline còn lại xuống cả hai service.
- Không retry payment với operation ID mới.
- Nếu payment outcome unknown, truy vấn trạng thái hoặc chuyển reconciliation.
- Hủy lời gọi còn lại khi operation không thể tiếp tục và cancellation an toàn.
- Chỉ trả success sau durable state phù hợp.

### 21.1. Fault scenario

Làm inventory phản hồi sau timeout, còn payment commit nhưng response bị trì hoãn. Xác minh API không chờ quá deadline, payment không bị thực hiện hai lần khi retry và order không chuyển sang trạng thái paid nếu kết quả chưa được xác minh.

### 21.2. Evidence

Ghi end-to-end duration, remaining budget ở từng hop, timeout phase, retry count, payment operation ID, server completion time, cancellation result và reconciliation status.

## 22. Tiêu chí đạt

Một bài kiểm thử có thể đặt các điều kiện:

- Mỗi dependency/operation có timeout rõ và owner.
- Tổng timeout không vượt deadline đầu cuối sau khi tính xử lý và reserve.
- Pool acquire, connect, TLS, read và overall call được phân biệt đúng semantics.
- Deadline được truyền qua các hop và không bị reset.
- Retry nằm trong remaining budget và có budget toàn cục.
- Timeout/cancel không để lại orphan work không kiểm soát.
- Thao tác ghi có idempotency và unknown-outcome handling.
- Dependency chậm không làm cạn thread, connection hoặc worker pool.
- Circuit breaker và bulkhead bổ trợ timeout đúng cách.
- Timeout rate, phase latency và downstream completion được quan sát.
- Khi dependency phục hồi, retry không tạo burst mới.
- SLI đầu cuối và business invariant đạt trong kịch bản đã định.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ có một timeout global | Không phù hợp từng dependency/operation | Timeout theo dependency và pha |
| Mỗi hop reset deadline | Tổng latency vượt caller budget | Truyền deadline xuyên suốt |
| Chỉ đặt read timeout | Pool wait hoặc connect có thể treo | Đặt timeout cho từng pha |
| Timeout dài để tránh lỗi | Request giữ tài nguyên lâu | Dựa trên SLO và latency distribution |
| Timeout quá ngắn | False timeout và retry không cần thiết | Đo tail latency ở tải đại diện |
| Retry không giới hạn | Retry storm và overload | Deadline, backoff, jitter, budget |
| Retry ghi với ID mới | Duplicate side effect | Idempotency key ổn định |
| Coi timeout là operation thất bại | Tạo giao dịch trùng hoặc reconciliation sai | Truy vấn trạng thái operation |
| Không truyền cancellation | Orphan work tiếp tục tiêu thụ tài nguyên | Propagate cancellation và đo kết quả |
| Chỉ đo timeout tổng | Không tìm được pha gây chậm | Metric theo DNS/pool/connect/read |
| Không tính fan-out | Một nhánh chậm phá deadline tổng | Budget theo đồ thị dependency |
| Không tính proxy/service mesh | Timeout các lớp mâu thuẫn | Lập bản đồ timeout toàn call path |

## 24. Checklist trước khi kết luận

- [ ] Deadline đầu cuối và SLO của caller được xác định.
- [ ] Đồ thị dependency tuần tự/song song được lập.
- [ ] Timeout được cấu hình theo dependency và operation.
- [ ] Pool acquire, DNS, connect, TLS, read/body và overall timeout được hiểu đúng.
- [ ] Budget có reserve cho xử lý nội bộ và response.
- [ ] Deadline được truyền qua nhiều service, không reset tại mỗi hop.
- [ ] Clock và cách tính remaining duration được xác định.
- [ ] Retry có giới hạn, backoff, jitter và retry budget.
- [ ] Side effect có operation ID/idempotency và xử lý unknown outcome.
- [ ] Cancellation được truyền xuống dependency và orphan work được đo.
- [ ] Circuit breaker, bulkhead và timeout có policy phối hợp.
- [ ] Dependency latency và timeout được đo ở nhiều mức tải.
- [ ] Kịch bản kiểm thử có delay dưới, gần và trên ngưỡng.
- [ ] Test bao gồm pool exhaustion, connection stall, slow body và nhiều hop.
- [ ] Evidence liên kết caller, service, dependency và operation.
- [ ] Sau khi gỡ fault, dependency và SLI trở lại trạng thái ổn định.

Giới hạn thời gian chờ theo từng dependency giúp request thất bại có kiểm soát khi một thành phần chậm, đồng thời bảo vệ tài nguyên để phần còn lại của hệ thống tiếp tục phục vụ. Timeout cần được chia từ deadline đầu cuối, phản ánh đúng từng pha kết nối và được truyền xuyên qua các service. Retry phải nằm trong ngân sách còn lại; cancellation cần dừng công việc không còn cần thiết; thao tác ghi phải xử lý trạng thái unknown bằng idempotency và reconciliation. Khi test đo cả thời gian caller chờ lẫn công việc phía server còn tiếp tục, nhóm có thể chứng minh timeout thực sự giới hạn blast radius thay vì chỉ đổi một lỗi chậm thành một lỗi trả về sớm.
