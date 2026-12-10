# Kiểm tra database restart cùng phục hồi connection pool

Database restart là một sự cố có thể làm mất đồng thời nhiều kết nối mà ứng dụng đang giữ trong connection pool. Khi database dừng, restart hoặc chuyển sang trạng thái nhận kết nối trở lại, các connection cũ có thể đã bị đóng, timeout hoặc trở thành stale. Nếu nhiều instance ứng dụng cùng phát hiện lỗi rồi mở kết nối mới trong một khoảng ngắn, database vừa khởi động có thể bị quá tải bởi connection storm. Ngược lại, nếu pool giữ connection hỏng quá lâu hoặc ứng dụng không thử lại đúng cách, dịch vụ vẫn lỗi dù database đã hoạt động.

Kiểm thử cần đánh giá toàn bộ chuỗi: database ngừng nhận kết nối, request đang chạy bị ảnh hưởng, pool loại bỏ connection không còn dùng được, ứng dụng tạo connection mới có giới hạn, workload phục hồi và dữ liệu vẫn đúng. Một database process chuyển sang `ready` chưa chứng minh user journey đã phục hồi; connection pool có thể chưa được làm mới, transaction đang dở có thể chưa được đối soát và queue có thể còn backlog.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Thực hành tổng hợp, nội dung hướng dẫn cách kiểm tra database restart cùng phục hồi connection pool, xác định trạng thái kết nối trước/sau restart, xử lý stale connection và transaction không rõ kết quả, giới hạn reconnect/retry, đo RTO/RPO và thu thập bằng chứng từ góc nhìn người dùng lẫn database.

## 1. Mục tiêu và phạm vi của bài kiểm thử

Một connection pool giữ và tái sử dụng các kết nối database để giảm chi phí thiết lập kết nối cho từng request. Pool thường quản lý số connection tối thiểu/tối đa, thời gian chờ lấy connection, thời gian sống, kiểm tra tính hợp lệ và cách tạo connection mới khi cần.

Khi database restart, các connection đang được pool giữ có thể rơi vào một trong các trạng thái:

- Connection đã bị database đóng nhưng pool chưa biết.
- TCP socket vẫn còn ở phía client nhưng đường truyền hoặc server session đã mất.
- Connection đang thực hiện query bị reset hoặc timeout.
- Transaction đã commit nhưng response bị mất, khiến ứng dụng không biết kết quả.
- Connection được trả về pool sau lỗi nhưng chưa được loại bỏ.
- Connection mới được mở trước khi database sẵn sàng nhận workload bình thường.

Mục tiêu của bài kiểm thử là xác minh:

1. Ứng dụng nhận biết và xử lý lỗi connection theo đúng hợp đồng.
2. Pool loại bỏ connection hỏng và không tiếp tục cấp phát connection stale.
3. Reconnect diễn ra có giới hạn, có backoff/jitter và không tạo connection storm.
4. Request mới phục hồi trong mục tiêu SLI/SLO và RTO đã định.
5. Transaction đang chạy được phân loại đúng; retry không tạo duplicate side effect.
6. Database và pool đạt trạng thái ổn định sau restart, không còn backlog hoặc connection leak.
7. Dữ liệu đã xác nhận trước sự cố được bảo toàn theo mục tiêu RPO.

### 1.1. Phân biệt database restart, database failover và connection pool restart

Các kịch bản này có tác động khác nhau:

| Kịch bản | Điều thay đổi | Rủi ro chính |
|---|---|---|
| Database process restart | Process/server database dừng rồi khởi động lại | Session cũ bị đóng, recovery log, thời gian startup |
| Database host restart | Host/VM/container bị khởi động lại | Network reset, storage attach, DNS/IP và thời gian readiness |
| Database failover | Quyền primary chuyển sang node khác | Role transition, replication lag, fencing, read/write routing |
| Connection pool restart | Ứng dụng hoặc pool bị khởi tạo lại | Reconnect burst, cold pool, tăng latency lúc warm-up |
| Network interruption | Đường giữa ứng dụng và database bị gián đoạn | Stale socket, timeout, connection state không đồng nhất |

Một bài restart database có thể bao gồm một số tác động giống failover, nhưng không nên gọi mọi restart là failover. Nếu database giữ nguyên node và chỉ restart process, không có chuyển quyền primary. Nếu primary chuyển sang replica, cần thêm kiểm tra quorum, fencing, replication và consistency.

### 1.2. Phạm vi cần mô tả trước khi chạy

Ghi rõ database engine/version, topology, primary/replica, connection pool implementation, driver version, số application instance, pool size, transaction mode, TLS/proxy path và loại workload. Những thông tin này quyết định cách connection cũ bị phát hiện và cách pool tạo connection mới.

Không giả định mọi driver có cùng semantics. Một số pool kiểm tra connection khi borrow, một số dựa vào keepalive hoặc validation query; một số driver có thể tự reconnect ở tầng protocol nhưng không thể tự khôi phục transaction đã mất. Kiểm thử phải dựa trên cấu hình thực tế.

## 2. Vòng đời connection trong pool

Một pool thường quản lý các trạng thái như:

- **Idle:** connection đang nằm trong pool và chưa được request sử dụng.
- **Borrowed/In use:** connection được cấp cho một request hoặc transaction.
- **Creating:** pool đang mở connection mới.
- **Validating:** pool kiểm tra connection trước khi cấp phát hoặc khi trả về.
- **Evicting/Closing:** connection bị loại khỏi pool và đóng.
- **Broken:** connection đã gặp lỗi và không được tái sử dụng.

Luồng bình thường:

1. Request yêu cầu một connection.
2. Pool cấp một connection idle hợp lệ hoặc tạo mới nếu còn capacity.
3. Ứng dụng thực hiện query/transaction.
4. Ứng dụng commit/rollback theo kết quả.
5. Connection được trả về pool nếu còn dùng được; nếu lỗi, nó phải bị loại bỏ.

Khi database restart, trạng thái mà pool lưu có thể khác trạng thái thực của server. Pool có thể vẫn đánh dấu một connection là idle trong khi server đã đóng session. Lỗi chỉ xuất hiện khi request tiếp theo dùng connection đó.

### 2.1. Connection validation

Validation giúp phát hiện connection không còn sử dụng được trước khi cấp cho request. Cơ chế có thể gồm:

- Driver-level `isValid` hoặc ping nhẹ.
- Validation query do pool thực hiện.
- TCP keepalive hoặc protocol heartbeat.
- Kiểm tra tuổi connection và thời điểm idle.
- Kiểm tra trạng thái lỗi được driver đánh dấu sau lần sử dụng trước.

Validation không bảo đảm connection sẽ còn khỏe ở thời điểm query tiếp theo. Database có thể restart ngay sau khi validation thành công. Vì vậy, ứng dụng vẫn phải xử lý lỗi ở mọi thao tác và không được coi validation là thay thế cho error handling.

Validation query cũng có chi phí. Nếu mỗi request đều gửi một query kiểm tra, tải database có thể tăng đáng kể. Cần chọn cơ chế và tần suất theo driver/pool, đo overhead và xác minh behavior sau restart.

### 2.2. Idle timeout và maximum lifetime

Pool thường có cấu hình giới hạn thời gian connection được giữ idle hoặc tổng tuổi connection. Những giới hạn này giúp loại bỏ connection quá cũ trước khi proxy, firewall hoặc database đóng chúng. Nếu connection lifetime dài hơn giới hạn ở tầng mạng, pool có thể cấp một socket đã bị middlebox loại bỏ.

Đặt lifetime không đúng có thể tạo churn: nhiều connection hết hạn gần như đồng thời và pool mở lại một burst lớn. Có thể dùng lifetime jitter nếu pool hỗ trợ hoặc phân tán thời điểm tạo connection. Ngưỡng phải phù hợp với database, proxy và chính sách hạ tầng.

### 2.3. Pool size và queue chờ

Pool có `max_size` quá lớn có thể làm database cạn worker/session khi nhiều instance cùng mở pool. Pool quá nhỏ có thể tạo queue chờ dài và tăng latency. Sau restart, nếu mọi instance cùng cố phục hồi đến max size ngay lập tức, database có thể bị quá tải ngay khi vừa sẵn sàng.

Hãy tính tổng connection tiềm năng:

\[
Connections_{potential} = Instances \times PoolMaxPerInstance + OtherClients
\]

Đây là ước lượng capacity, cần cộng thêm migration, monitoring, admin, worker và các service khác dùng cùng database. Không chỉ nhìn max pool của một instance.

## 3. Những lỗi connection thường xuất hiện khi database restart

Lỗi phụ thuộc vào thời điểm restart, driver, protocol, transaction và tầng network.

| Lỗi quan sát | Nguyên nhân có thể | Hành vi ứng dụng cần xác minh |
|---|---|---|
| Connection reset/refused | Server đóng socket hoặc chưa lắng nghe | Pool loại connection và thử lại theo budget |
| Connection timeout | Database chưa ready, network drop hoặc backlog | Timeout hữu hạn, không treo thread vô hạn |
| Broken pipe/socket closed | Client ghi lên connection đã bị đóng | Không tái sử dụng connection hỏng |
| Authentication/handshake error | Credential, TLS hoặc service chưa sẵn sàng | Phân loại lỗi cấu hình với lỗi tạm thời |
| Too many connections | Reconnect burst hoặc pool capacity quá lớn | Backpressure, pool sizing và retry control |
| Query cancelled/interrupted | Database restart làm query bị dừng | Transaction state được xác định hoặc giữ unresolved |
| Serialization/deadlock error | Transaction cạnh tranh hoặc retry sau recovery | Chỉ retry theo loại lỗi và transaction semantics |
| Read-only/role error | Kết nối đến node chưa là primary hoặc role chưa cập nhật | Routing/role validation trước write |

Một lỗi connection không đồng nghĩa transaction chắc chắn rollback. Nếu server đã commit nhưng response bị mất, client có thể thấy timeout trong khi dữ liệu đã được ghi. Đây là lý do không thể retry mù mọi thao tác ghi.

## 4. Trạng thái transaction khi kết nối bị mất

Khi database restart giữa transaction, client có thể không biết transaction đã commit hay chưa. Cần phân biệt các mốc:

- Query đã gửi nhưng server chưa xử lý.
- Server đã thực hiện một phần nhưng chưa commit.
- Commit đã được database ghi bền vững nhưng ACK chưa tới client.
- Client nhận ACK commit và trả kết quả cho người dùng.
- Transaction đã replicate theo durability contract.

Nếu mất kết nối trước khi nhận kết quả commit, operation có thể ở trạng thái `UNKNOWN`. Retry cùng nghiệp vụ có thể tạo duplicate nếu thao tác không idempotent.

### 4.1. Idempotency và transaction marker

Với thao tác ghi có thể được retry, dùng idempotency key hoặc operation ID duy nhất. Database có thể lưu key cùng kết quả trong cùng transaction để lần retry trả lại kết quả cũ thay vì thực hiện side effect lần nữa.

Một bài test nên tạo manifest ngoài database gồm:

- Operation ID và idempotency key.
- Payload/giá trị mong đợi hoặc checksum.
- Thời điểm gửi, trạng thái ACK và transaction marker.
- Kết quả được quan sát ở client.

Sau restart, đọc lại database và đối chiếu manifest để phân loại committed, missing, duplicate hoặc unresolved. Không lấy log client làm nguồn duy nhất cho biết transaction đã commit.

### 4.2. Không retry mọi lỗi một cách tự động

Retry có thể phù hợp với lỗi kết nối tạm thời khi operation có idempotency. Nhưng retry một transaction có kết quả commit không rõ có thể tạo duplicate. Với lỗi không retry được, trả lỗi rõ ràng và cung cấp cách tra cứu operation status.

Retry policy cần định nghĩa:

- Lỗi nào được retry và lỗi nào phải fail fast.
- Số attempt tối đa và tổng deadline.
- Backoff và jitter.
- Idempotency requirement.
- Cách xử lý operation có kết quả chưa xác định.
- Khi nào circuit breaker mở hoặc workload bị backpressure.

## 5. Database readiness và pool recovery

Process database đã chạy không có nghĩa database đã sẵn sàng cho workload. Startup có thể gồm recovery log, crash recovery, replay journal, mount storage, apply configuration, warm cache, khởi tạo replication và mở listener.

Một readiness check nên phản ánh khả năng phục vụ đúng loại traffic. Với ứng dụng ghi, cần xác minh database đang ở role có quyền ghi và có thể hoàn tất một phép kiểm tra phù hợp. Không dùng health check chỉ kiểm tra TCP port nếu database chưa sẵn sàng nhận transaction.

### 5.1. Readiness, liveness và startup probe

- **Liveness:** process có còn sống và có thể tiếp tục chạy không?
- **Readiness:** instance có đủ điều kiện nhận traffic hoặc connection mới không?
- **Startup probe:** tiến trình có hoàn tất giai đoạn khởi động trong thời hạn cho phép không?

Ba tín hiệu này phục vụ mục đích khác nhau. Nếu liveness probe quá nhạy, orchestrator có thể restart database liên tục trong lúc crash recovery đang diễn ra. Nếu readiness quá sớm, ứng dụng có thể mở connection trước khi database hoàn tất recovery.

### 5.2. Connection pool không nên warm-up đồng loạt vô hạn

Sau khi database ready, các application instance có thể cùng tạo connection mới. Nếu có 50 instance, mỗi instance mở 30 connection ngay lập tức, database phải xử lý 1.500 handshake và authentication cùng lúc, ngoài workload phục hồi.

Biện pháp kiểm soát:

- Giới hạn số connection được tạo đồng thời trên mỗi pool.
- Dùng exponential backoff có jitter khi tạo connection thất bại.
- Warm-up tăng dần theo mức tải và capacity database.
- Không tạo min-idle connection ở mọi instance cùng thời điểm nếu không cần.
- Giới hạn queue chờ lấy connection và trả lỗi có kiểm soát khi quá tải.
- Dùng circuit breaker/backpressure để bảo vệ database trong giai đoạn startup.

### 5.3. Pool validation sau restart

Pool cần loại bỏ connection cũ khi driver báo lỗi. Một số pool có thể kiểm tra khi borrow, một số đóng các connection đang idle khi phát hiện lỗi hoặc khi nhận event từ driver. Cần kiểm tra thực tế:

1. Connection idle trước restart có bị phát hiện là stale không?
2. Connection đang được borrow có được đánh dấu broken sau lỗi không?
3. Connection broken có được trả lại pool hay bị loại bỏ?
4. Request tiếp theo có nhận connection mới không?
5. Pool có tạo connection mới vượt max size hoặc vượt concurrency budget không?
6. Khi database chưa ready, pool có retry vô hạn hay chờ theo backoff?

Không chỉ kiểm tra pool size cuối cùng. Cần đo số connection đang active/idle/creating/pending và tỷ lệ acquire failure theo thời gian.

## 6. Connection storm và retry storm

Connection storm xảy ra khi nhiều client đồng thời tạo kết nối mới, thường sau restart hoặc network recovery. Retry storm xảy ra khi nhiều request lỗi và retry đồng thời, làm tăng tải lên database hoặc ứng dụng.

Hai hiện tượng có thể khuếch đại lẫn nhau:

1. Database restart làm connection cũ hỏng.
2. Nhiều request đồng thời thất bại.
3. Pool tạo connection mới trong khi database đang recovery.
4. Kết nối thất bại, request retry ngay lập tức.
5. Mỗi retry tạo thêm connection acquire hoặc query.
6. Database vừa ready bị quá tải bởi handshake, authentication và query burst.
7. Readiness/latency suy giảm, dẫn tới thêm timeout và retry.

### 6.1. Exponential backoff và jitter

Exponential backoff tăng khoảng chờ giữa các lần retry. Jitter thêm biến thiên để các client không retry cùng thời điểm.

Ví dụ minh họa:

```text
base_delay = 200 ms
max_delay = 5 s
attempt = 0

while attempt < max_attempts and before_deadline():
    try:
        return acquire_connection_and_execute()
    catch retryable_connection_error:
        delay = min(max_delay, base_delay * 2^attempt)
        wait(random_between(0, delay))
        attempt += 1

fail_with_controlled_error()
```

Đây là pseudocode, không phải cấu hình khuyến nghị cho mọi driver. Thời gian retry phải nằm trong deadline request/session; không để backoff vượt quá thời gian người dùng chấp nhận.

### 6.2. Giới hạn tổng concurrency

Giới hạn pool từng instance có thể chưa đủ nếu số instance lớn. Cần tính tổng connection budget toàn cụm và capacity còn lại cho admin, migration, monitoring, replication và background jobs.

Có thể dùng:

- Max pool size theo instance.
- Giới hạn connection creation concurrency.
- Queue có giới hạn và acquire timeout.
- Global rate limit cho reconnect hoặc warm-up.
- Bulkhead tách workload đọc/ghi hoặc workload nền.
- Circuit breaker khi database chưa ready hoặc lỗi vượt ngưỡng.

### 6.3. Tránh retry lồng nhau

Driver, pool, service client và job runner có thể mỗi tầng tự retry. Nếu mỗi tầng cho phép 3 attempt, một operation có thể tạo số lần gọi lớn hơn nhiều dự kiến. Cần hiểu retry ở từng lớp và đặt một deadline/budget chung.

## 7. Kế hoạch đo SLI/SLO, RTO và RPO

Database restart test cần đo từ góc nhìn ứng dụng và người dùng, không chỉ thời gian process restart.

Các SLI hữu ích:

- Tỷ lệ request database acquire thành công.
- Tỷ lệ request nghiệp vụ hoàn tất đúng trong deadline.
- Connection acquire latency p50/p95/p99.
- Query latency và transaction latency.
- Số connection lỗi, stale connection và reconnect.
- Số retry, timeout và operation unresolved.
- Thời gian từ database restart đến readiness.
- Thời gian từ first user impact đến user-facing recovery.
- Queue/backlog và replication lag sau phục hồi.

### 7.1. Định nghĩa RTO thực tế

RTO actual nên đo từ thời điểm user-facing impact bắt đầu đến khi capability quan trọng phục hồi theo tiêu chí đã định.

\[
RTO_{actual} = t_{user\_recovered} - t_{first\_impact}
\]

`user_recovered` không phải thời điểm database process báo ready. Nó cần bao gồm connection pool đã cấp được connection mới, request nghiệp vụ hoàn tất đúng và các điều kiện phục hồi cần thiết đạt ngưỡng.

Có thể phân rã:

| Giai đoạn | Mốc quan sát |
|---|---|
| Database stop/start | Process stop và start event |
| Crash recovery | Database hoàn tất recovery log |
| Database readiness | Readiness probe đạt và role đúng |
| Pool detection | Pool nhận biết connection cũ hỏng |
| Pool rebuild | Connection mới được tạo và validation thành công |
| First success | Request nghiệp vụ đầu tiên hoàn tất đúng |
| Stable recovery | SLI đạt ngưỡng liên tục, backlog/lag được xử lý |

Các giai đoạn có thể chồng lấn. Dùng timestamp thực tế, không cộng các duration trùng nhau như thể nối tiếp.

### 7.2. Định nghĩa RPO và data loss

RPO actual là khoảng dữ liệu có thể mất giữa thời điểm sự cố và recovery point mới nhất có thể phục hồi nhất quán. Với database restart đơn thuần trên cùng storage, RPO có thể bằng 0 nếu durability contract được giữ; nhưng phải xác minh bằng transaction marker. Nếu restart kéo theo failover/restore replica hoặc backup, RPO có thể khác.

Sau phục hồi, đối chiếu:

- Transaction đã ACK trước restart.
- Transaction đã commit nhưng client không nhận ACK.
- Operation đang chạy hoặc bị timeout.
- Transaction marker và sequence cuối cùng còn tồn tại.
- Duplicate hoặc side effect được tạo lại do retry.

Không kết luận RPO bằng cách nhìn replication lag trước restart. Cần đọc dữ liệu sau phục hồi và đối chiếu với manifest độc lập.

## 8. Thiết kế fault injection an toàn

Chọn cách gây restart phù hợp với môi trường thử nghiệm. Có thể dừng database process/container, restart instance qua orchestration hoặc mô phỏng network interruption giữa ứng dụng và database. Mỗi cách kiểm tra failure mode khác nhau.

Trước khi tiêm fault:

- Xác nhận target là database thử nghiệm đúng run ID.
- Xác minh có backup/restore path hoặc dữ liệu test có thể tái tạo.
- Ghi role, topology, replica lag và health baseline.
- Tạo transaction marker và manifest bên ngoài database.
- Ghi pool stats, connection ID nếu driver hỗ trợ và workload baseline.
- Chốt thời lượng fault, kill switch và tiêu chí dừng.
- Bảo đảm có người/automation chịu trách nhiệm cleanup và xác minh recovery.

Không restart database dùng chung hoặc production chỉ để chạy regression tự động. Nếu test cần tác động lên môi trường có blast radius cao, chuyển sang môi trường chuyên dụng theo quy trình vận hành.

### 8.1. Các profile fault

| Profile | Cách tạo điều kiện | Mục tiêu |
|---|---|---|
| Clean restart | Restart có kiểm soát | Pool loại connection cũ và phục hồi đúng |
| Abrupt stop | Dừng process/container đột ngột | Phát hiện lỗi connection và recovery log |
| Extended startup | Kéo dài thời gian database chưa ready | Backoff, readiness và acquire timeout |
| Network cut | Chặn đường ứng dụng-database trong thời gian định | Stale socket, timeout và reconnect |
| Restart under load | Restart khi workload đang chạy | Request impact, transaction state và RTO |
| Repeated restart | Restart nhiều lần theo lịch kiểm soát | Pool leak, resource leak và khả năng phục hồi lặp |
| Restart with long transactions | Có transaction đang mở | Rollback/unknown state và data integrity |
| Restart with many app instances | Nhiều pool cùng reconnect | Connection storm và capacity |

Mỗi lần thử nên bắt đầu bằng một profile chính để dễ quy nguyên nhân. Sau khi hiểu kết quả đơn lẻ, mới kết hợp restart với network loss, overload hoặc replica failover.

## 9. Kịch bản thực hành từng bước

### 9.1. Thiết lập baseline

1. Khởi chạy database và ứng dụng ở trạng thái bình thường.
2. Xác minh database role, readiness, connection limit và pool config.
3. Tạo một tập operation có ID duy nhất; ghi manifest ra nơi độc lập.
4. Chạy workload đại diện gồm read, write và transaction nhiều bước.
5. Ghi request success, latency, pool active/idle/pending và database sessions.
6. Xác minh dữ liệu marker đã commit và đọc lại được.

Baseline cần đủ ổn định trước khi restart. Nếu pool đã có acquire timeout hoặc database gần connection limit, kết quả fault test sẽ không phản ánh riêng tác động của restart.

### 9.2. Bắt đầu restart khi workload đang chạy

1. Ghi timestamp và fault ID.
2. Restart database theo profile đã chọn.
3. Tiếp tục phát request theo workload; không tăng tải vượt profile.
4. Thu thập lỗi acquire, reset, timeout, query failure và transaction state.
5. Ghi số operation đang pending/unresolved.
6. Quan sát database startup và readiness.
7. Khi database ready, theo dõi tốc độ pool tạo connection mới.
8. Đo request thành công đầu tiên và thời điểm SLI ổn định.

Không dừng workload ngay khi database process tắt nếu mục tiêu là đo impact người dùng. Tuy nhiên, phải có giới hạn tải và kill switch để không gây quá tải kéo dài.

### 9.3. Kiểm tra pool loại bỏ connection hỏng

Sau restart, phát request sử dụng cả connection từng idle và connection đang active trước sự cố. Xác minh connection cũ bị loại hoặc lỗi được xử lý, không bị trả lại pool như connection healthy.

Đối chiếu pool metrics với database session list. Nếu pool báo idle connection nhưng database không còn session tương ứng, kiểm tra validation và eviction behavior. Nếu lỗi chỉ xuất hiện ở lần query đầu sau restart, ghi rõ stale connection detection latency.

### 9.4. Kiểm tra reconnect và warm-up

Theo dõi connection creation rate theo thời gian và theo instance. Database không nên nhận toàn bộ pool max ngay lập tức nếu chưa có capacity. Xác minh backoff/jitter phân tán reconnect và pool acquire timeout không làm request thread bị giữ vô hạn.

### 9.5. Đối soát transaction và dữ liệu

Đọc manifest độc lập, kiểm tra operation ID, trạng thái commit, duplicate và invariant. Những operation không rõ kết quả cần được query bằng idempotency key hoặc operation status endpoint. Không retry tạo lại dữ liệu trước khi xác định trạng thái của thao tác cũ.

### 9.6. Xác minh ổn định và cleanup

Tiếp tục đo trong stable window đã định. Xác minh connection pool không tiếp tục tăng/giảm bất thường, database session count nằm trong budget, queue drain, replication lag đạt ngưỡng và request latency trở về baseline. Dọn dữ liệu thử, release lock và lưu evidence trước khi đóng run.

## 10. Ma trận test cho database restart và pool recovery

| Kịch bản | Điều cần kiểm tra | Bằng chứng đạt |
|---|---|---|
| Restart khi pool có idle connections | Pool phát hiện và loại stale connection | Idle/evicted count, validation result, request outcome |
| Restart khi connection đang active | Request lỗi được phân loại và không tái sử dụng socket hỏng | Driver error, broken connection count, pool state |
| Restart giữa transaction | Transaction rollback/commit/unknown được xử lý đúng | Operation ID, commit marker, manifest reconciliation |
| Database startup chậm | Pool không reconnect vô hạn hoặc tạo storm | Connection creation rate, retry delay, acquire timeout |
| Nhiều instance reconnect cùng lúc | Tổng connection burst nằm trong capacity | Sessions, handshake rate, pool creating/pending |
| Restart lặp lại | Không rò connection, thread hoặc permit | Pool size, open file/socket, thread count và resource trend |
| Database ready nhưng role read-only | Write request không đi sai node | Role check, routing, write error và recovery |
| Connection pool vừa khởi động | Warm-up có giới hạn và không chặn service | First success, pool fill rate, request latency |
| Client timeout sau commit | Retry không tạo duplicate | Idempotency key, transaction marker, duplicate count |
| Network partition rồi phục hồi | Stale socket được thay thế và pool hội tụ | TCP errors, reconnect, pool state và SLI |
| Connection limit bị chạm | Backpressure/fail fast thay vì cạn tài nguyên | Rejected/acquire timeout, DB session count |
| Cleanup sau test bị hủy | Fault và fixture được dọn | Run manifest, janitor result, no residual sessions |

## 11. Metrics và telemetry cần thu thập

Đo ở cả application pool, database, network và user-facing request. Một lớp đơn lẻ không đủ giải thích toàn bộ recovery.

| Lớp | Metric/event | Ý nghĩa |
|---|---|---|
| Application | Request success/error, timeout, latency p95/p99 | Người dùng có hoàn tất chức năng không? |
| Pool | Active, idle, pending, max, acquire latency, acquire timeout | Pool có đủ connection và cấp phát đúng không? |
| Pool lifecycle | Created, closed, evicted, validation failed, broken | Connection cũ có được phát hiện và thay thế không? |
| Reconnect | Connection creation rate, retry count, backoff duration | Có connection storm hoặc retry storm không? |
| Database | Sessions, max connections, accept rate, startup/readiness | Database có sẵn sàng và đủ capacity không? |
| Database workload | Query latency, transaction rate, lock wait, CPU/I/O | Workload phục hồi có làm database quá tải không? |
| Network | Reset, retransmit, connect latency, DNS/TLS error | Đường kết nối có ổn định không? |
| Data | Commit marker, missing/duplicate, unresolved operation | Dữ liệu có được bảo toàn không? |
| Recovery | First success, stable recovery, queue drain, RTO/RPO | Dịch vụ phục hồi thực tế khi nào? |

Phân rã metric theo service instance, pool name, database role, region và workload class. Tránh dùng connection ID hoặc user ID làm metric label có cardinality cao; lưu chi tiết trong log/trace có kiểm soát.

### 11.1. Tính connection pool recovery time

Có thể đo một số mốc:

\[
T_{pool\_first\_valid} = t_{first\_valid\_connection} - t_{database\_ready}
\]

\[
T_{pool\_capacity} = t_{pool\_target\_capacity} - t_{database\_ready}
\]

\[
T_{user\_recovery} = t_{stable\_user\_success} - t_{first\_impact}
\]

`T_pool_first_valid` đo thời điểm pool có connection hợp lệ đầu tiên. `T_pool_capacity` đo thời gian pool đạt capacity mục tiêu nếu cần. `T_user_recovery` mới phản ánh khả năng phục vụ ổn định từ góc nhìn người dùng.

### 11.2. Connection churn

Đếm số connection được tạo/đóng trong một khoảng thời gian. Churn cao sau restart có thể là bình thường trong giai đoạn warm-up, nhưng nếu kéo dài có thể chỉ ra validation quá nhạy, max lifetime quá ngắn, network idle timeout không tương thích hoặc database liên tục reset session.

## 12. Ví dụ tính toán và tiêu chí pass/fail

Giả sử ứng dụng có 8 instance, mỗi instance `maxPoolSize=20`. Tổng pool tối đa lý thuyết là 160 connection, chưa tính worker, migration và monitoring. Database có giới hạn 250 session; nhóm dành 40 session cho tác vụ quản trị/replication và 30 session cho service khác. Budget còn lại cho ứng dụng thử nghiệm là 180, vì vậy cấu hình 160 nằm trong capacity dự kiến nhưng vẫn cần đo thực tế.

Trong bài test, database ngừng phục vụ lúc 14:00:00. Probe đầu tiên quan sát lỗi nghiệp vụ lúc 14:00:02. Database readiness đạt lúc 14:00:18. Pool tạo connection hợp lệ đầu tiên lúc 14:00:21. Request nghiệp vụ đầu tiên thành công lúc 14:00:25. SLI ổn định và queue drain đạt lúc 14:00:50.

Theo định nghĩa user recovery:

\[
RTO_{actual} = 14{:}00{:}50 - 14{:}00{:}02 = 48\ seconds
\]

Pool có connection hợp lệ đầu tiên sau 3 giây kể từ database readiness, nhưng dịch vụ chỉ được xem là phục hồi ổn định sau 48 giây từ first impact.

Giả sử manifest có 10.000 operation đã ACK trước restart. Sau phục hồi, 10.000 operation đều tồn tại đúng một lần và checksum/invariant đạt. Không có unresolved operation và không có duplicate side effect. Với phạm vi dữ liệu đã kiểm tra, bài test không quan sát thấy data loss; báo cáo vẫn cần ghi recovery point và giới hạn của oracle.

Tiêu chí pass/fail phải được định nghĩa trước:

- Không mất transaction đã ACK theo durability contract.
- Không có duplicate side effect do retry.
- RTO actual không vượt mục tiêu.
- Connection creation rate và tổng sessions không vượt budget.
- Pool không cấp connection stale sau khi đã phát hiện restart.
- Acquire timeout và request error rate nằm trong SLO.
- Stable window đạt đủ thời lượng và queue/replication lag nằm trong ngưỡng.

## 13. Những lỗi thiết kế và kiểm thử thường gặp

- **Chỉ đợi database port mở:** process có thể listen trước khi database sẵn sàng phục vụ workload.
- **Coi database ready là service recovered:** pool có thể vẫn giữ connection cũ và request chưa phục hồi.
- **Giữ connection stale trong pool:** request tiếp tục nhận socket đã bị server đóng.
- **Tạo toàn bộ pool cùng lúc:** reconnect burst làm database vừa restart bị quá tải.
- **Retry không backoff/jitter:** nhiều instance đồng loạt thử lại.
- **Retry mọi transaction:** operation đã commit nhưng ACK bị mất có thể tạo duplicate.
- **Không đặt acquire timeout:** request thread chờ pool vô hạn và làm cạn worker.
- **Pool max quá lớn:** tổng sessions của nhiều instance vượt database capacity.
- **Validation quá thường xuyên:** chính validation tạo thêm tải và latency.
- **Không kiểm tra connection đang active:** chỉ idle connection được kiểm tra nên bỏ sót transaction bị ngắt.
- **Không kiểm tra role sau failover:** write request có thể đi vào replica read-only hoặc node cũ.
- **Không đối soát dữ liệu:** HTTP success được coi là đủ dù transaction marker bị thiếu.
- **Chỉ chạy một lần restart:** bỏ sót leak hoặc churn tích lũy sau nhiều lần.
- **Không xác minh cleanup:** fault rule, worker hoặc test data còn tồn tại làm sai lần chạy sau.

## 14. Quy trình thực hiện bài kiểm thử

1. **Xác định topology và mục tiêu:** database engine/version, role, pool/driver, số instance, capacity và SLI/SLO.
2. **Chốt RTO/RPO:** định nghĩa first impact, user recovery, transaction ACK và recovery point.
3. **Chuẩn bị fixture:** run ID, namespace/schema, operation manifest và transaction marker độc lập.
4. **Đo baseline:** database readiness, sessions, pool active/idle/pending, latency, error rate và queue.
5. **Chọn restart profile:** clean restart, abrupt stop, startup chậm, restart under load hoặc network cut.
6. **Tiêm fault:** ghi fault ID và timestamp thực tế, giữ workload trong giới hạn đã định.
7. **Theo dõi connection:** stale detection, broken/evicted connection, creation rate, acquire wait và retry.
8. **Theo dõi user journey:** request success, latency, timeout, first success và stable recovery.
9. **Đối soát dữ liệu:** transaction ACK, operation unresolved, missing/duplicate và invariant.
10. **Đánh giá capacity:** tổng session, pool churn, database CPU/I/O, lock wait và backlog.
11. **Cleanup và xác minh:** dừng workload, gỡ fault, dọn fixture, release lock và xác minh môi trường baseline.
12. **Báo cáo:** tính RTO/RPO, error rate, pool recovery và đính kèm evidence.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Topology, SLI/SLO và RTO/RPO] --> B[Fixture và transaction manifest]
    B --> C[Baseline database và pool]
    C --> D[Restart database có kiểm soát]
    D --> E[Đo lỗi request và connection]
    E --> F[Database readiness]
    F --> G[Pool loại stale và reconnect có giới hạn]
    G --> H[User journey phục hồi]
    H --> I[Đối soát transaction và stable window]
    I --> J[Cleanup và báo cáo]
```

## 15. Báo cáo kết quả và bằng chứng

Một báo cáo có thể được xem xét lại cần có:

- Database engine/version, topology, role và restart profile.
- Application build, driver/pool version, pool configuration và số instance.
- Connection budget toàn cụm, database session limit và capacity còn lại.
- Baseline pool stats, database health, workload và SLI.
- Fault ID, thời điểm restart, thời điểm database ready và role transition nếu có.
- Số connection cũ bị lỗi, validation failed, eviction và connection mới được tạo.
- Connection creation rate, acquire latency, pending waiter và acquire timeout.
- Request/attempt/operation result, retry count, timeout và user-facing latency.
- Transaction manifest, marker, missing/duplicate/unresolved và data integrity result.
- RTO actual, pool recovery time, stable window, queue drain và RPO actual.
- Log, metric, trace, database event và cleanup report.
- Sai số timestamp, giới hạn telemetry và các giả định chưa kiểm chứng.

Phân biệt `observed`, `derived` và `estimated`. Ví dụ, database readiness event là observed; RTO tính từ first impact đến stable recovery là derived; thời điểm transaction commit có thể là estimated nếu engine không cung cấp marker đáng tin cậy. Nêu rõ nguồn của từng mốc.

## 16. Tiêu chí hoàn tất

Bài kiểm thử đạt khi các điều kiện đã định trước được chứng minh bằng bằng chứng:

- Database restart/recovery hoàn tất và readiness phản ánh đúng khả năng phục vụ.
- Pool phát hiện và loại connection stale/broken.
- Connection mới được tạo theo concurrency/rate budget.
- Request acquire có timeout hữu hạn và không giữ thread vô hạn.
- Retry có backoff/jitter, deadline và idempotency phù hợp.
- Transaction đã ACK được bảo toàn; operation chưa rõ kết quả được đối soát.
- Không có duplicate side effect hoặc dữ liệu sai invariant.
- User-facing SLI phục hồi trong RTO mục tiêu và duy trì trong stable window.
- RPO được chứng minh qua recovery point và transaction marker, không chỉ dựa trên replication lag.
- Pool/database không còn churn, connection leak, queue backlog bất thường hoặc resource mồ côi.
- Fault và fixture đã được cleanup; môi trường trở về baseline.

Nếu database process đã chạy nhưng pool vẫn cấp connection stale, bài test chưa đạt. Nếu request đầu tiên thành công nhưng queue còn backlog hoặc latency tiếp tục vượt SLO, chưa thể kết luận stable recovery. Nếu client timeout nhưng transaction có thể đã commit, giữ trạng thái unresolved đến khi đối soát; không retry mù hoặc tính dữ liệu đó là mất ngay lập tức.

Kiểm tra database restart cùng phục hồi connection pool giúp chứng minh cả database và ứng dụng có thể khôi phục sau khi các session bị mất. Khi kết hợp precondition rõ ràng, fault injection có giới hạn, pool validation, reconnect có backoff, idempotency, transaction reconciliation và đo lường user-facing, nhóm có thể xác định thời gian phục hồi thực tế, bảo vệ dữ liệu và tránh biến một lần restart thành connection storm thứ hai.
