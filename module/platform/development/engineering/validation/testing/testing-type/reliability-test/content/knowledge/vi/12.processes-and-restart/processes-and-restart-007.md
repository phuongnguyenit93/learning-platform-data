# Restart loop và tác động của nhiều tiến trình cùng khởi động

Một tiến trình có thể khởi động thành công khi chạy riêng lẻ nhưng thất bại khi cả hệ thống cùng khởi động. Khi database, cache, message broker, worker và API được restart gần như đồng thời, chúng có thể cùng kết nối lại, chạy migration, nạp cache, khôi phục queue và thực hiện health check. Tải khởi động tăng đột biến khiến dependency chưa sẵn sàng bị quá tải; các tiến trình phụ thuộc timeout rồi bị restart; vòng restart tiếp theo lại tạo thêm tải. Một sự cố ban đầu có thể biến thành restart loop hoặc startup storm kéo dài.

Restart loop là trạng thái một process liên tục thoát hoặc bị hệ thống khởi động lại mà không đạt được trạng thái phục vụ ổn định. Startup storm là hiện tượng nhiều process hoặc instance cùng khởi động và tranh chấp CPU, memory, I/O, network, connection, lock hoặc dependency trong một khoảng thời gian ngắn. Hai hiện tượng có thể khuếch đại nhau: restart loop làm tăng số lần khởi động; startup storm làm mỗi lần khởi động khó thành công hơn.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Tiến trình và khởi động lại, nội dung hướng dẫn cách phân tích restart loop, xác định nguyên nhân process thoát, đo tác động của nhiều tiến trình cùng khởi động, thiết kế startup có backoff/jitter và giới hạn concurrency, đồng thời kiểm chứng readiness, dữ liệu, dependency và khả năng phục hồi bằng các chỉ số vận hành.

## 1. Phân biệt restart loop và startup storm

Hai khái niệm liên quan nhưng mô tả hai vấn đề khác nhau.

| Hiện tượng | Dấu hiệu | Hệ quả |
|---|---|---|
| Restart loop | Một process/instance khởi động, lỗi rồi thoát hoặc bị restart lặp lại | Không đạt readiness, tăng restart count, log lặp |
| Startup storm | Nhiều process/instance khởi động đồng thời | CPU, I/O, connection và dependency bị burst |
| Dependency startup race | Process phụ thuộc vào dịch vụ chưa sẵn sàng | Startup timeout, retry dồn dập hoặc thoát sớm |
| Cascading restart | Lỗi ở một dependency khiến nhiều consumer lần lượt restart | Blast radius lan rộng qua dependency graph |
| Crash loop do probe | Probe đánh dấu process chưa sẵn sàng là unhealthy rồi restart | Startup bị cắt ngang trước khi hoàn tất |
| Resource exhaustion khi boot | Nhiều process cùng nạp dữ liệu/cache hoặc mở connection | OOM, throttling, disk saturation hoặc connection rejection |

Một process có thể restart liên tục dù không có startup storm, ví dụ lỗi cấu hình hoặc thiếu secret. Nhiều process cũng có thể tạo startup storm nhưng cuối cùng đều phục hồi, dù thời gian sẵn sàng kéo dài. Kiểm thử cần nhận diện đúng cơ chế thay vì gộp mọi lần restart thành một lỗi chung.

### 1.1. Restart do process tự thoát và restart do supervisor

Process có thể tự thoát vì lỗi khởi tạo, uncaught exception, panic, lỗi cấu hình, thiếu file hoặc dependency không sẵn sàng. Supervisor/orchestrator cũng có thể dừng và tạo lại process khi health check thất bại, container bị OOM-kill, node drain hoặc deployment thay đổi.

Hai nguồn này có dấu vết khác nhau. Cần thu thập exit code/signal, termination reason, restart policy, probe result, event từ supervisor, process start time và log cuối trước khi thoát. Chỉ nhìn restart count không đủ để kết luận process crash do bug.

### 1.2. Restart loop có thể tự hết hoặc kéo dài

Một số process thất bại tạm thời rồi khởi động thành công khi dependency phục hồi. Một số process luôn thất bại do lỗi deterministic như cấu hình sai, schema mismatch hoặc quyền truy cập. Có process chỉ thành công sau nhiều lần retry, nhưng restart policy bên ngoài lại reset trạng thái retry và khiến nó bắt đầu lại từ đầu.

Kiểm thử phải đo số lần restart, khoảng cách giữa các lần, thời gian đến readiness và nguyên nhân mỗi lần thoát. Cần phân biệt process đang retry nội bộ với supervisor tạo process mới; hai lớp retry lồng nhau có thể làm thời gian phục hồi khó dự đoán.

## 2. Vòng đời khởi động của một tiến trình

Một service thường đi qua nhiều bước trước khi nhận traffic:

1. Supervisor tạo process/container.
2. Runtime nạp binary, thư viện và cấu hình.
3. Process kiểm tra biến môi trường, secret, certificate và file mount.
4. Process khởi tạo thread pool, connection pool và telemetry.
5. Process kết nối dependency như database, cache hoặc broker.
6. Process kiểm tra schema/version và khôi phục state cục bộ.
7. Process nạp cache hoặc đồng bộ dữ liệu cần thiết.
8. Process đăng ký membership, lease hoặc consumer subscription nếu có.
9. Readiness đạt và traffic được chuyển đến process.

Không phải service nào cũng cần mọi bước. Thứ tự và điều kiện hoàn tất phải được định nghĩa theo hợp đồng của service.

### 2.1. Startup thành công khác với process đang sống

Process có thể đang chạy nhưng chưa sẵn sàng. Ví dụ, API đã mở HTTP port nhưng database connection pool chưa có connection hợp lệ; worker đã chạy nhưng chưa lấy được partition assignment; node cache đã khởi động nhưng chưa tải xong dữ liệu cần thiết.

Tách các trạng thái:

- `STARTING`: process đang thực hiện khởi tạo.
- `INITIALIZED`: cấu hình và thành phần cục bộ đã nạp xong.
- `DEPENDENCIES_READY`: dependency bắt buộc đáp ứng hợp đồng.
- `RECOVERING`: đang khôi phục state, replay log hoặc warm cache.
- `READY`: có thể nhận loại workload đã định nghĩa.
- `DEGRADED`: phục vụ được một phần nhưng một số capability không đạt.
- `STOPPING`: ngừng nhận việc mới và xử lý công việc đang chạy.

Readiness cần gắn với capability. Một service có thể sẵn sàng phục vụ read nhưng chưa sẵn sàng phục vụ write; nếu vậy cần routing và SLI riêng thay vì một boolean `healthy` mơ hồ.

### 2.2. Startup probe, liveness và readiness

- **Startup probe** cho phép process có thời gian khởi tạo ban đầu trước khi liveness bắt đầu áp dụng đầy đủ.
- **Liveness probe** trả lời process có cần được restart để thoát khỏi trạng thái không thể tiến triển hay không.
- **Readiness probe** trả lời process có nên nhận traffic/công việc mới hay không.

Nếu dùng liveness để kiểm tra dependency bên ngoài, database tạm chậm có thể khiến hàng loạt API bị restart dù process vẫn hoạt động. Sau đó các API cùng khởi động lại và tạo thêm tải lên database đang yếu. Readiness thường phù hợp hơn để loại instance khỏi traffic khi dependency chưa sẵn sàng; liveness nên tập trung vào khả năng tiến triển nội tại của process.

### 2.3. Startup timeout phải phản ánh thời gian khởi tạo thực tế

Startup timeout quá ngắn làm process bị giết khi vẫn đang recovery hợp lệ. Timeout quá dài làm lỗi deterministic bị phát hiện chậm. Đo phân bố startup duration theo cold/warm start, kích thước dữ liệu, node type và trạng thái dependency; chọn budget cùng điều kiện timeout rõ ràng.

Không tăng timeout chỉ để che một process bị deadlock. Nếu process không tiến triển, cần telemetry về phase, progress marker và watchdog để phân biệt startup chậm với startup treo.

## 3. Dependency startup race và thứ tự khởi động

Một service thường phụ thuộc vào nhiều thành phần. Ví dụ API cần secret/config, database và cache; worker cần broker, database và lease authority. Nếu process khởi động trước dependency, nó có thể thất bại hoặc lặp request kết nối.

Một dependency graph đơn giản:

```mermaid
flowchart TD
    S[Secrets và cấu hình] --> D[Database]
    S --> B[Message broker]
    D --> A[API service]
    B --> W[Worker]
    D --> W
    A --> G[Gateway nhận traffic]
    W --> Q[Queue được xử lý]
```

Graph cho thấy quan hệ phụ thuộc logic, nhưng không nhất thiết yêu cầu toàn bộ hệ thống khởi động theo một thứ tự tuần tự. Nhiều thành phần có thể khởi động song song nếu có retry có giới hạn, readiness đúng và không tạo tải vượt capacity.

### 3.1. Wait-for-dependency có deadline

Một process có thể chờ dependency bắt buộc trước khi đánh dấu ready. Việc chờ cần có deadline, backoff và phân loại lỗi. Không dùng vòng lặp kết nối vô hạn với delay cố định rất ngắn.

Ví dụ pseudocode:

```text
deadline = monotonic_now() + startup_budget
attempt = 0

while monotonic_now() < deadline:
    result = probe_required_dependency()
    if result.ready:
        initialize_dependent_component()
        break

    delay = min(max_delay, base_delay * 2^attempt)
    wait(random_between(0, delay))
    attempt += 1
else:
    report_startup_timeout(dependency, last_error)
    exit_with_classified_reason()
```

Đây là pseudocode minh họa. Deadline nên dùng monotonic clock; backoff phải có giới hạn và jitter. Lỗi cấu hình/credential thường không nên retry như lỗi mạng tạm thời.

### 3.2. Dependency readiness và dependency liveness

Dependency có thể đang sống nhưng chưa sẵn sàng cho workload. Database process có thể mở port trong lúc recovery log; broker có thể nhận kết nối nhưng chưa hoàn tất leader election; cache có thể trả ping nhưng chưa tải state.

Probe nên kiểm tra capability cần thiết, nhưng tránh tạo query nặng hoặc phụ thuộc vòng tròn. Nếu API readiness gọi một endpoint của worker mà worker lại chờ API, hệ thống có thể tạo deadlock startup.

### 3.3. Dependency optional và degraded mode

Không phải dependency nào cũng phải chặn startup. Nếu analytics hoặc recommendation không khả dụng nhưng API cốt lõi vẫn có thể phục vụ, service có thể vào `DEGRADED` và bỏ qua capability optional theo policy.

Phải xác định rõ:

- Dependency nào bắt buộc cho read/write hoặc từng endpoint.
- Capability nào có thể tắt tạm thời.
- Fallback có giới hạn thời gian và dữ liệu stale tối đa bao nhiêu.
- Khi nào degraded mode không còn an toàn và cần fail closed.
- Readiness/routing có phản ánh capability thực tế không.

## 4. Vì sao nhiều tiến trình cùng khởi động gây quá tải?

Khi nhiều process cùng khởi động, chúng không chỉ tiêu thụ CPU để chạy application code. Startup thường tạo ra burst ở nhiều tầng:

- Đọc binary, image layer, config, secret và certificate.
- Nạp file lớn, index, model hoặc cache snapshot.
- JIT compilation, class loading và runtime initialization.
- Mở connection đến database, broker, cache và control plane.
- Authentication/TLS handshake và DNS resolution.
- Chạy migration, schema check, leader election hoặc consumer rebalance.
- Khởi tạo thread pool, timer, telemetry exporter và background job.
- Replay queue, WAL hoặc local journal.
- Health check và readiness probe dồn dập.

Một node vừa restart có thể nhận thêm traffic từ autoscaler, trong khi các node cũ vẫn đang retry dependency. Nếu tất cả hành động đồng thời, tài nguyên bị tranh chấp và startup duration tăng. Startup chậm khiến orchestrator restart thêm process, tạo vòng khuếch đại.

### 4.1. Thundering herd

Thundering herd xảy ra khi nhiều client/process cùng phản ứng với một sự kiện rồi đồng loạt truy cập cùng resource. Ví dụ, database phục hồi và 200 application instance cùng mở connection; một cache key hết hạn khiến nhiều worker cùng nạp lại; một broker leader mới được bầu khiến nhiều consumer cùng rebalance.

Dấu hiệu:

- Connection creation rate hoặc authentication rate tăng đột ngột.
- CPU, disk I/O, network và queue depth tăng cùng lúc.
- Dependency latency tăng ngay sau khi readiness chuyển sang healthy.
- Retry count và timeout tăng theo số instance.
- Startup duration của các process sau dài hơn process đầu.
- Autoscaler thêm instance trong khi dependency đang quá tải.

### 4.2. Cascading restart

Một dependency chậm có thể khiến consumer timeout. Nếu liveness probe coi timeout dependency là process dead, consumer bị restart. Các consumer mới lại tạo connection/retry và làm dependency yếu hơn. Sự kiện lan theo dependency graph.

Để kiểm tra cascading restart, theo dõi thứ tự event giữa dependency và consumer. Nếu nhiều service restart sau cùng một lỗi dependency, xác định restart là nguyên nhân gốc hay phản ứng phụ. Tắt một probe hoặc tăng timeout có thể làm triệu chứng biến mất nhưng không giải quyết capacity/retry storm.

### 4.3. Resource contention lúc startup

Startup storm có thể làm:

- CPU throttling và run queue tăng.
- Memory pressure, page fault và OOM kill.
- Disk queue, image extraction và log replay chậm.
- File descriptor/socket exhaustion.
- Database session/connection limit bị chạm.
- Broker rebalance hoặc leader election kéo dài.
- Lock contention trên migration/schema initialization.
- DNS/control-plane request bị backlog.

Phải đo cả process-level và node/dependency-level. Một process có thể bị OOM-kill do tổng memory của node tăng, dù memory riêng của nó thấp hơn limit.

## 5. Chính sách restart và backoff

Supervisor/orchestrator thường có restart policy: luôn restart, restart khi exit code khác 0 hoặc không tự restart. Chính sách cần phù hợp với loại process và failure mode.

### 5.1. Restart policy không thay thế xử lý lỗi

Restart hữu ích khi process bị crash hoặc rơi vào trạng thái không thể phục hồi. Nhưng restart lặp lại một lỗi cấu hình deterministic không tạo tiến triển. Nếu process thoát vì dependency tạm thời, restart policy có thể giúp nhưng phải phối hợp với retry/backoff và readiness.

Phân loại exit reason:

- Lỗi cấu hình/credential/schema không tương thích: thường cần dừng và báo lỗi rõ, chờ sửa.
- Dependency tạm thời không sẵn sàng: retry có deadline hoặc để supervisor restart với backoff.
- Process crash bất thường: restart có giới hạn/tần suất và giữ crash evidence.
- OOM/resource limit: xử lý capacity hoặc leak; restart đơn thuần có thể lặp lại.
- Shutdown có chủ đích/deployment: không nên bị hiểu là crash.

### 5.2. Exponential backoff

Backoff tăng khoảng chờ giữa các lần thử để tránh retry quá nhanh. Một dạng cơ bản:

\[
delay_n = min(maxDelay, baseDelay \times 2^n)
\]

Nếu mọi process dùng cùng base và không có jitter, chúng vẫn có thể retry theo nhịp đồng bộ. Thêm jitter phân tán thời điểm retry.

### 5.3. Jitter

Full jitter có thể chọn delay ngẫu nhiên trong khoảng từ 0 đến giới hạn backoff hiện tại. Equal jitter hoặc decorrelated jitter là những lựa chọn khác. Cần chọn theo semantics và quan sát retry load; không chỉ thêm random delay mà không có giới hạn tổng.

Ví dụ pseudocode:

```text
cap = min(max_delay, base_delay * 2^attempt)
sleep_for = random_between(0, cap)
wait(sleep_for)
```

Khi cần tái hiện test, lưu random seed và schedule. Trong production, seed nên tránh đồng bộ giữa các instance; trong test deterministic, seed có thể được cố định để replay.

### 5.4. Reset backoff đúng lúc

Một số supervisor reset backoff sau khi process chạy ổn định đủ lâu; nếu reset ngay khi process mở port nhưng chưa sẵn sàng, restart loop có thể tiếp tục với delay nhỏ. Xác định điều kiện reset dựa trên readiness/stable period phù hợp, không chỉ process tồn tại trong vài giây.

### 5.5. Giới hạn tổng retry budget

Retry ở nhiều lớp có thể nhân lên. Ví dụ supervisor restart process, process retry dependency, driver retry connection và request handler retry query. Mỗi lớp cần deadline/budget rõ; tổng số lần thử và thời gian không được vượt mức cho phép. Ghi attempt ID và nguyên nhân để không nhầm một logical operation với nhiều attempt.

## 6. Điều phối startup và giới hạn concurrency

Không nhất thiết phải khởi động mọi process tuần tự. Mục tiêu là phân phối tải startup trong giới hạn capacity và bảo đảm dependency bắt buộc sẵn sàng trước khi consumer sử dụng.

### 6.1. Staggered startup

Staggered startup phân tán thời điểm khởi động giữa các instance. Có thể dùng:

- Rollout theo batch nhỏ.
- Max unavailable/max surge được giới hạn.
- Startup delay có jitter.
- Queue hoặc semaphore giới hạn số process cùng warm-up.
- Rate limit cho connection creation, migration và cache load.
- Warm-up theo mức tải thay vì mở toàn bộ capacity ngay lập tức.

Staggering làm giảm burst nhưng kéo dài thời gian toàn cụm sẵn sàng. Cần cân bằng với RTO và capacity dự phòng.

### 6.2. Concurrency limit theo loại công việc

Không chỉ giới hạn số process. Một process có thể mở nhiều connection, chạy nhiều migration hoặc nạp cache song song. Tách budget cho:

- Process/container startup.
- Database connection creation.
- Schema migration/initialization.
- Cache/model warm-up.
- Queue replay/consumer catch-up.
- Background reconciliation.

Một semaphore ở mỗi instance không tạo ra global limit nếu có hàng trăm instance. Cần global coordinator/rate limit hoặc capacity partitioning nếu dependency có giới hạn toàn cụm.

### 6.3. Autoscaling trong lúc dependency suy yếu

Autoscaler dựa trên queue depth hoặc CPU có thể tăng số instance khi dependency đang chậm. Điều này làm nhiều process cùng khởi động và mở thêm connection, khiến dependency yếu hơn.

Kiểm thử cần xác minh scaling policy có giới hạn max replicas, scale-up stabilization, connection budget và tín hiệu dependency saturation. Có thể tách scaling của frontend và worker, hoặc giảm consumer concurrency khi broker/database chậm.

### 6.4. Rollout batch và capacity headroom

Khi restart cả cụm, không phải lúc nào cũng có thể giữ đủ capacity. Nếu restart theo batch, các instance còn lại phải chịu tải tăng. Trước khi bắt đầu, xác minh headroom của CPU, memory, connection và throughput; nếu capacity còn lại không đáp ứng workload, batch size cần giảm hoặc workload phải được giới hạn.

## 7. Khởi tạo state, migration và tác vụ singleton

Nhiều process cùng khởi động có thể cùng chạy migration, tạo index, seed dữ liệu hoặc rebuild cache. Một số tác vụ cần chạy một lần cho mỗi release/cluster, không phải một lần trên mỗi process.

### 7.1. Migration cạnh tranh

Nếu nhiều instance cùng phát hiện schema version cũ rồi chạy migration, chúng có thể tranh lock, tạo DDL trùng hoặc làm database quá tải. Thiết kế cần:

- Migration runner có owner rõ ràng hoặc lock/lease có fencing.
- Migration idempotent khi có thể.
- Schema version và trạng thái migration được lưu bền vững.
- Timeout và xử lý khi process chết giữa migration.
- Tương thích schema giữa phiên bản cũ/mới trong rollout.
- Kiểm tra trạng thái migration trước khi ứng dụng nhận traffic.

Không dùng một boolean trong memory của từng process để bảo đảm migration chỉ chạy một lần trên toàn cụm.

### 7.2. Singleton job và leader election

Một tác vụ như compact dữ liệu, seed hoặc rebuild index có thể cần một owner duy nhất. Dùng coordinator/lease phù hợp và fencing tại resource để process cũ không tiếp tục ghi sau khi lease hết hạn. Khi process restart, phải xác minh lease cũ được giải phóng/hết hạn và job mới tiếp tục an toàn.

### 7.3. Idempotent initialization

Khởi tạo có thể bị gọi lại sau crash. Các bước nên an toàn khi chạy nhiều lần: tạo resource bằng upsert/conditional create, kiểm tra version trước migration, ghi marker completion và xử lý partial state. Idempotency không có nghĩa bỏ qua mọi lỗi; cần xác minh kết quả thực tế sau lần chạy trước.

### 7.4. Cache warm-up và state replay

Nếu nhiều instance cùng nạp toàn bộ dataset, database/object storage có thể bị burst. Có thể warm theo shard, giới hạn concurrency, dùng snapshot hoặc lazy loading. Cần phân biệt cache warm-up bắt buộc cho readiness với warm-up tối ưu hiệu năng; không nên chặn toàn bộ service vì cache optional chưa đầy.

## 8. Graceful shutdown và restart an toàn

Restart không chỉ là startup. Shutdown không an toàn có thể làm mất message, transaction hoặc state cần khôi phục.

Một trình tự graceful shutdown thường gồm:

1. Đánh dấu instance không nhận traffic mới (readiness false).
2. Ngừng nhận message/job mới.
3. Chờ request đang chạy trong grace period.
4. Commit hoặc rollback transaction theo hợp đồng.
5. ACK/negative ACK message đúng semantics.
6. Flush telemetry/log cần thiết.
7. Release lease/lock và đóng connection pool.
8. Thoát process trước termination deadline.

Nếu grace period quá ngắn, supervisor có thể kill process giữa transaction. Nếu quá dài, rollout hoặc failover chậm. Cần đo shutdown duration và xử lý force kill có chủ đích.

### 8.1. Signal và process tree

Trong môi trường có supervisor, process chính có thể sinh child process. Khi restart, phải xác định signal nào được gửi, child process có nhận signal không, và process group có bị dọn sạch không. Orphan process còn chạy có thể tiếp tục giữ port, lock hoặc connection, khiến instance mới khởi động thất bại.

### 8.2. In-flight request và message

Test cần giữ request hoặc message đang chạy tại thời điểm shutdown, rồi kiểm tra kết quả sau restart. Một message chỉ được ACK khi side effect đã bền vững theo contract; nếu crash trước ACK, redelivery cần được xử lý idempotent. Một request client timeout không chứng minh transaction đã rollback.

## 9. Thiết kế kịch bản kiểm thử restart loop

Mỗi test cần xác định nguyên nhân restart, điều kiện dừng và oracle. Dùng môi trường cô lập với run ID và dữ liệu thử nghiệm.

### 9.1. Process thoát vì lỗi deterministic

Tạo một cấu hình thử sai có chủ đích hoặc một startup dependency thiếu. Xác minh process báo lỗi rõ, restart policy không tạo vòng lặp không giới hạn và alert phân biệt config failure với dependency outage.

### 9.2. Dependency chậm hoặc không sẵn sàng

Làm dependency trả timeout/refused trong một cửa sổ. Quan sát process chờ theo backoff/deadline, readiness giữ false và liveness không kích hoạt restart hàng loạt nếu process vẫn tiến triển. Khi dependency phục hồi, process cần tiếp tục và đạt readiness.

### 9.3. Liveness probe quá nhạy

Tiêm latency/CPU pressure trong lúc startup. Xác minh probe không restart process trước khi startup budget hợp lý kết thúc. Đồng thời bảo đảm probe vẫn phát hiện process thực sự treo sau khi đã qua startup phase.

### 9.4. Crash sau khi tạo một phần state

Cho process crash sau khi tạo resource hoặc ghi một phần marker nhưng trước khi hoàn tất initialization. Restart process và xác minh initialization idempotent, partial state được reconcile, không tạo duplicate hoặc bỏ qua bước còn thiếu.

### 9.5. Backoff reset sai

Cho process khởi động đủ để liveness pass nhưng chưa đạt readiness, sau đó crash. Xác minh restart backoff không bị reset quá sớm và không tạo chu kỳ restart dày.

## 10. Thiết kế kịch bản nhiều tiến trình cùng khởi động

Startup storm test cần tạo được số process và điều kiện đồng thời đại diện, đồng thời giới hạn blast radius.

### 10.1. Baseline

Trước khi restart:

- Ghi số process/instance và trạng thái ready.
- Ghi dependency topology, connection/session count và capacity limit.
- Ghi CPU, memory, disk I/O, network, queue depth và request latency.
- Ghi pool size, cache state, migration version và consumer lag.
- Chạy workload baseline và kiểm tra data marker.

### 10.2. Đồng loạt restart có kiểm soát

Chọn một nhóm instance thử nghiệm, dừng/restart theo đúng profile và quan sát startup event. Không tác động tất cả node production. Tạo mức đồng thời theo các nấc để tìm capacity envelope, ví dụ 1, 2, 4, 8 rồi tăng theo budget; đây là thiết kế thử, không phải ngưỡng mặc định.

### 10.3. Quan sát dependency và process

Đo số connection tạo mỗi giây, số retry, request chờ, migration lock wait, cache query, queue replay và thời gian readiness của từng instance. Kiểm tra xem dependency có bị quá tải trước khi process đạt ready không.

### 10.4. Kiểm tra autoscaler và rollout controller

Tiêm tình huống nhiều instance restart cùng lúc hoặc node drain. Xác minh rollout batch, max surge/unavailable, backoff, autoscaling và connection budget phối hợp đúng. Nếu controller liên tục tạo instance mới trong khi dependency đang quá tải, cần có stabilization hoặc giới hạn.

### 10.5. Đo phục hồi ổn định

Không dừng phép đo khi số process ready vừa đạt mục tiêu. Theo dõi một stable window để xác minh CPU/IO, connection rate, queue lag, error rate và latency trở lại ngưỡng. Một cụm có đủ instance ready nhưng database còn saturated chưa phải đã phục hồi.

## 11. Ma trận failure mode và bằng chứng

| Kịch bản | Điều cần xác minh | Bằng chứng |
|---|---|---|
| Config invalid | Process fail rõ, không restart vô hạn | Exit reason, restart count, config error và alert |
| Dependency unavailable | Retry có deadline/backoff, readiness false | Attempt timeline, dependency error, readiness state |
| Dependency phục hồi | Process đạt ready mà không cần restart liên tục | First success, restart count, startup duration |
| Liveness quá nhạy | Startup không bị kill trước budget | Probe event, startup phase và termination reason |
| Nhiều process boot cùng lúc | Dependency không bị connection storm | Connection rate, sessions, queue và DB latency |
| Migration contention | Chỉ owner hợp lệ chạy migration | Lock owner, schema version, migration history |
| Cache warm-up storm | Source load và concurrency nằm trong budget | Cache miss, rebuild count, source QPS |
| Queue replay đồng loạt | Consumer catch-up không làm broker/DB quá tải | Consumer lag, rebalance, processing rate |
| Process crash giữa init | Restart an toàn và initialization idempotent | State marker, duplicate resource và recovery log |
| Graceful shutdown timeout | In-flight work không mất/nhân đôi ngoài contract | Signal, drain duration, transaction/message marker |
| Autoscale trong dependency outage | Không khuếch đại tải khi dependency saturated | Replica count, scaling event, dependency saturation |
| Repeated restart | Không có leak hoặc restart cadence bất thường | FD/socket/thread/memory trend và restart timeline |

## 12. SLI/SLO và chỉ số cần theo dõi

Chỉ số nên bao phủ startup, dependency, process lifecycle và user journey.

| Nhóm | Metric/event | Câu hỏi |
|---|---|---|
| Process lifecycle | Start count, restart count, exit reason, uptime | Process có ổn định hay đang lặp? |
| Startup | Startup duration, phase duration, time to readiness | Khởi động chậm ở bước nào? |
| Probe | Startup/liveness/readiness result và failure count | Probe có phản ánh đúng trạng thái? |
| Dependency | Connect latency, error rate, retry count, readiness | Dependency có bị burst hoặc quá tải? |
| Resource | CPU throttling, memory/OOM, disk queue, FD/socket | Startup có làm cạn tài nguyên? |
| Connection | Creation rate, active sessions, acquire wait | Có connection storm không? |
| Initialization | Migration duration, lock wait, cache warm-up, replay | Công việc khởi tạo nào gây contention? |
| Workload | Request success, latency p95/p99, queue age | Người dùng có bị ảnh hưởng? |
| Recovery | First success, stable recovery, backlog drain | Dịch vụ phục hồi thực tế khi nào? |
| Data correctness | Missing/duplicate marker, version, unresolved operation | Restart có làm sai dữ liệu? |

### 12.1. Startup time và recovery time

Đo riêng:

\[
T_{startup} = t_{ready} - t_{process\_start}
\]

\[
T_{recovery} = t_{stable\_user\_success} - t_{first\_impact}
\]

Startup duration của một process không bằng RTO của service. Một instance có thể ready nhanh nhưng cần thêm thời gian để đủ capacity, queue drain và user journey ổn định.

### 12.2. Restart rate và restart amplification

Theo dõi restart trên mỗi instance và toàn cụm theo cửa sổ. Nếu một sự kiện dependency outage làm mỗi instance restart nhiều lần, số process start có thể tăng theo cấp số nhân so với số instance ban đầu.

Một tỷ lệ mô tả đơn giản có thể là:

\[
Restart\ amplification = \frac{Total\ process\ starts\ during\ incident}{Affected\ instances}
\]

Đây là chỉ số mô tả mức lặp, không thay thế phân tích nguyên nhân. Cần ghi rõ cửa sổ incident và tính cả process start trước/sau nếu có retry.

### 12.3. SLI/SLO theo capability

Một API có thể đạt readiness nhưng một số endpoint vẫn không hoạt động do dependency optional. Định nghĩa SLI theo user journey hoặc capability cần bảo vệ. Ví dụ read availability, write availability, message processing success và recovery duration có thể có mục tiêu khác nhau.

## 13. Ví dụ: 100 worker cùng khởi động sau broker restart

Giả sử một hệ thống có 100 worker, mỗi worker mở 4 connection đến broker và database, sau đó bắt đầu consume partition. Broker restart làm các connection cũ bị đóng. Khi broker ready, 100 worker cùng reconnect, authenticate, subscribe và rebalance.

Nếu mỗi worker retry ngay lập tức, broker nhận burst 100 reconnect cùng lúc, database nhận thêm các query khởi tạo và consumer group liên tục rebalance. Một số worker timeout, bị supervisor restart, rồi lại tạo thêm reconnect. Dịch vụ có thể kéo dài thời gian xử lý backlog dù broker đã hoạt động.

### 13.1. Thiết kế thử nghiệm

1. Tạo broker/database test riêng và queue có marker.
2. Khởi động 100 worker với cấu hình concurrency hiện tại.
3. Ghi baseline connection, subscription, consumer lag và processing rate.
4. Restart broker trong khi workload đang chạy.
5. Quan sát reconnect burst, rebalance, worker restart và database load.
6. Đối chiếu message đã ACK, message redelivered và side effect.
7. Đo thời gian consumer group ổn định và backlog drain.

### 13.2. Thử biện pháp giảm burst

Chạy lại cùng workload với startup jitter, giới hạn số reconnect đồng thời và backoff. So sánh connection creation rate, broker CPU, rebalance count, worker restart count, queue age và user-facing recovery.

Không chỉ đánh giá số worker ready. Một worker có thể ready nhưng chưa được assign partition; một consumer group có thể báo stable trong khi backlog còn tăng nhanh hơn tốc độ xử lý.

### 13.3. Tiêu chí đạt

- Không có restart loop kéo dài.
- Reconnect rate nằm trong capacity budget.
- Consumer group không rebalance liên tục.
- Message đã ACK không bị mất; duplicate side effect được ngăn theo contract.
- Queue age và backlog giảm về ngưỡng trong RTO mục tiêu.
- Worker đạt readiness và processing capability thực tế.
- Không còn connection, thread hoặc subscription mồ côi sau cleanup.

## 14. Ví dụ: nhiều API cùng khởi động sau database restart

Một cụm có 30 API instance, mỗi instance có pool tối đa 15 connection. Database có giới hạn connection dùng chung với các worker và công cụ quản trị. Khi database restart, toàn bộ API cùng mở pool lại.

Nếu mỗi instance lập tức tạo đủ 15 connection, cụm có thể yêu cầu tối đa 450 connection mới, chưa tính worker. Database vừa recovery có thể không đủ CPU để xử lý authentication và query warm-up.

### 14.1. Kiểm tra cấu hình

- Tổng pool max trên toàn cụm.
- Min idle và pool initialization behavior.
- Connection creation concurrency per instance.
- Retry/backoff/jitter.
- Acquire timeout và request deadline.
- Readiness behavior khi database chưa sẵn sàng.
- Autoscaler/rollout behavior trong outage.

### 14.2. Kịch bản

1. Đưa API cluster vào tải ổn định và ghi connection baseline.
2. Restart database trong môi trường thử nghiệm.
3. Giữ request workload theo profile đã định.
4. Ghi pool stale/evicted, connection creation và DB sessions.
5. Khi database ready, đo tốc độ pool warm-up và first successful request.
6. Xác minh transaction marker, duplicate và error budget.
7. So sánh với cấu hình staggered startup và reconnect limit.

### 14.3. Diễn giải

Nếu database ready sau 20 giây nhưng API request chỉ ổn định sau 90 giây, RTO user-facing không phải 20 giây. Cần phân tích phần thời gian còn lại đến từ pool warm-up, retry storm, queue, capacity hay probe. Nếu một phần instance ready quá sớm và nhận traffic rồi trả lỗi, readiness contract cần được điều chỉnh.

## 15. Quy trình kiểm thử và điều tra restart loop

1. **Xác định process và owner:** service, supervisor/orchestrator, instance count và restart policy.
2. **Ghi dependency graph:** dependency bắt buộc/optional, readiness và capacity limit.
3. **Đo baseline:** startup phase, resource, connection, queue, workload và SLI.
4. **Thu exit evidence:** exit code/signal, probe event, OOM, log cuối và supervisor event.
5. **Phân loại restart:** process crash, probe restart, deployment, node failure hay dependency timeout.
6. **Tiêm fault đơn lẻ:** dependency outage, startup delay, resource pressure hoặc process crash.
7. **Tạo startup concurrency:** restart theo batch hoặc đồng thời trong scope thử nghiệm.
8. **Quan sát backoff/jitter:** retry rate, restart cadence và dependency load.
9. **Kiểm tra state initialization:** migration, cache, queue replay, lease và idempotency.
10. **Đo recovery:** readiness, first user success, stable window, RTO/RPO và backlog drain.
11. **Cleanup:** gỡ fault, dừng process con, xóa fixture và xác minh resource baseline.
12. **Báo cáo:** timeline, root cause, SLI/SLO, evidence và action item.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Restart loop hoặc startup storm] --> B[Thu exit reason và dependency graph]
    B --> C[Đo baseline process/resource/SLI]
    C --> D[Tiêm fault và điều phối startup]
    D --> E[Quan sát retry, backoff, probe và dependency load]
    E --> F[Kiểm tra state initialization và data correctness]
    F --> G[Đo readiness và user-facing recovery]
    G --> H{Ổn định trong mục tiêu?}
    H -->|Không| I[Phân loại root cause và điều chỉnh]
    I --> C
    H -->|Có| J[Cleanup, đối soát và lưu evidence]
```

## 16. Những sai lầm thường gặp

- **Dùng liveness để kiểm tra dependency:** dependency chậm khiến nhiều process bị restart không cần thiết.
- **Đánh dấu ready khi chỉ mở port:** process chưa chắc xử lý được workload thực tế.
- **Retry vô hạn với delay cố định:** các process đồng bộ retry và tạo thundering herd.
- **Backoff không có jitter:** nhiều instance tiếp tục retry cùng nhịp.
- **Reset backoff quá sớm:** process chưa ổn định đã quay về chu kỳ restart dày.
- **Không giới hạn startup concurrency:** database, broker hoặc cache bị quá tải lúc boot.
- **Mọi process cùng chạy migration:** contention và schema race.
- **Autoscale khi dependency saturated:** tạo thêm consumer và connection trong lúc dependency yếu.
- **Không phân biệt lỗi cấu hình và lỗi tạm thời:** retry lỗi deterministic không có ích.
- **Không kiểm tra graceful shutdown:** in-flight transaction/message có thể bị mất hoặc xử lý trùng.
- **Chỉ đo process ready:** bỏ sót backlog, role, capacity và user journey.
- **Không giữ exit evidence:** restart count không giải thích nguyên nhân.
- **Không cleanup child process/resource:** process mồ côi giữ port, lock hoặc connection.
- **Kết luận phục hồi từ một lần probe:** chưa chứng minh stable window và SLO.

## 17. Báo cáo và bằng chứng

Một báo cáo có thể xem xét lại cần lưu:

- Service/build version, process topology, instance count và restart policy.
- Dependency graph, loại dependency và readiness contract.
- Startup phase, startup budget, liveness/readiness/startup probe config.
- Exit code/signal, OOM/probe/supervisor event và restart timeline.
- CPU, memory, disk I/O, network, FD/socket và queue depth.
- Connection creation/reconnect rate, sessions, pool stats và dependency latency.
- Backoff, jitter, retry budget, concurrency limit và autoscaling events.
- Migration/initialization owner, lock wait, state marker và version.
- Request/operation result, duplicate/missing marker và data correctness.
- Startup duration, first user success, stable recovery, backlog drain và RTO/RPO.
- Fault profile, target scope, kill switch và cleanup result.
- Log, trace, metrics, run ID, seed và giới hạn telemetry.

Phân biệt rõ process đã chạy, process ready và capability đã phục hồi. Báo cáo nên ghi các mốc observed trực tiếp, metric derived và estimate. Nếu clock giữa node lệch, nêu sai số và dùng sequence/correlation ID để dựng quan hệ nhân quả.

## 18. Tiêu chí hoàn tất

Một bài kiểm thử restart loop/startup storm đạt khi:

- Restart reason và nguồn restart được phân loại bằng evidence.
- Startup/readiness contract phản ánh capability cần phục vụ.
- Dependency retry có deadline, backoff và jitter phù hợp.
- Startup/reconnect/migration/cache warm-up có concurrency budget.
- Process không restart hàng loạt chỉ vì dependency tạm thời chậm.
- Initialization/migration an toàn khi process crash giữa chừng và chạy lại.
- Graceful shutdown xử lý in-flight request/message theo contract.
- Không có connection storm, resource exhaustion hoặc cascading restart vượt ngưỡng.
- User-facing SLI phục hồi trong RTO mục tiêu và duy trì stable window.
- Data marker, transaction và queue được đối soát theo RPO/correctness contract.
- Không còn process/resource mồ côi hoặc fault rule sau cleanup.
- Evidence đủ để tái hiện và so sánh giữa các lần chạy.

Không kết luận restart loop đã được xử lý chỉ vì restart count giảm trong một cửa sổ. Cần xác minh process đạt readiness, dependency ổn định, user journey thành công và dữ liệu đúng. Không kết luận startup storm đã được kiểm soát chỉ vì rollout hoàn tất; phải chứng minh connection/retry burst nằm trong capacity, queue/backlog drain và SLI phục hồi.

Restart loop và startup storm thường là kết quả của nhiều lớp cùng phản ứng với một sự kiện: process restart, probe, retry, autoscaling và dependency recovery. Khi kiểm thử riêng từng cơ chế rồi kết hợp chúng trong một kịch bản có kiểm soát, nhóm có thể xác định điểm khuếch đại, giới hạn tải khởi động, bảo vệ dependency và đo thời gian phục hồi thực tế theo mục tiêu reliability.
