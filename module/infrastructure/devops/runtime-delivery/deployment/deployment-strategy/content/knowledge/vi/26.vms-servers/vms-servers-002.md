# Triển khai cuốn chiếu theo nhóm và rút máy khỏi bộ cân bằng tải

Với một cụm máy chủ ảo (VM) đang phục vụ production, cập nhật từng máy một hoặc từng nhóm nhỏ giúp dịch vụ tiếp tục hoạt động trong khi phần mềm mới được triển khai. Tuy nhiên, trước khi dừng dịch vụ hoặc thay image/package trên một VM, máy đó cần được rút khỏi bộ cân bằng tải (load balancer, LB). LB phải ngừng đưa request mới tới máy, các kết nối hiện hữu cần được drain trong giới hạn thời gian, rồi máy mới được cập nhật, kiểm tra và đưa trở lại pool.

Triển khai cuốn chiếu (rolling deployment) chỉ an toàn khi còn đủ capacity phục vụ trong suốt quá trình. Việc rút máy khỏi LB cũng không tự động kết thúc các kết nối đang mở; HTTP keep-alive, HTTP/2, WebSocket, TCP session và request dài có thể tiếp tục tồn tại. Ứng dụng, LB và automation phải phối hợp để hoàn tất công việc đang chạy, tránh request reset, xử lý trùng hoặc mất dữ liệu.

Bài này hướng dẫn tổ chức rollout theo batch trên VM/server, tính headroom, kiểm tra sức khỏe, deregister/drain target, cập nhật máy, xác minh phiên bản mới rồi đăng ký lại vào LB. Các nguyên tắc có thể áp dụng với cloud instance group, autoscaling group, virtual machine scale set, máy chủ vật lý hoặc cụm HAProxy/Nginx; tên thao tác cụ thể phụ thuộc nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích rolling deployment theo nhóm và vai trò của load balancer.
2. Tính batch size và capacity dự phòng để không làm cụm quá tải khi rút máy.
3. Phân biệt health check, deregistration, connection draining và shutdown ứng dụng.
4. Thiết kế trình tự drain → update → verify → register lại cho từng VM.
5. Xử lý HTTP keep-alive, HTTP/2, WebSocket, TCP connection và background job.
6. Dùng startup/readiness/health checks để quyết định khi nào VM được nhận traffic.
7. Tự động hóa rollout có giới hạn batch, pause, timeout và rollback.
8. Bảo đảm tương thích dữ liệu/cấu hình khi phiên bản cũ và mới cùng tồn tại.
9. Quan sát release theo version, instance, LB target health, latency và error rate.

## 1. Rolling deployment trên cụm VM là gì?

### 1.1. Cụm máy chủ phía sau load balancer

Một mô hình phổ biến gồm client, load balancer và một pool nhiều VM cùng chạy dịch vụ:

```text
                 +--------------------+
Clients -------->| Load Balancer      |
                 | health + routing   |
                 +---------+----------+
                           |
             +-------------+-------------+
             |             |             |
          +--v--+       +--v--+       +--v--+
          | VM1 |       | VM2 |       | VM3 |
          | v1  |       | v1  |       | v1  |
          +-----+       +-----+       +-----+
```

Rolling deployment thay phiên bản trên một nhóm nhỏ VM trong khi các VM còn lại tiếp tục phục vụ. Khi VM trong batch đã được cập nhật và vượt qua kiểm tra, nó được đưa lại vào LB pool; sau đó mới chuyển sang batch kế tiếp.

### 1.2. Các trạng thái của một VM trong rollout

Một VM thường đi qua các trạng thái logic:

| Trạng thái | Ý nghĩa | Có nhận request mới? |
| --- | --- | --- |
| `IN_SERVICE` | Đã đăng ký và khỏe trong LB pool | Có |
| `DRAINING` | Đang rút khỏi pool, chờ kết nối/công việc hiện hữu | Không nên nhận luồng mới; hành vi còn tùy LB và connection đã mở |
| `DEREGISTERED` | Đã bị loại khỏi tập target được chọn | Không qua routing thông thường |
| `UPDATING` | Cài package, thay image hoặc cập nhật cấu hình | Không |
| `STARTING` | Dịch vụ mới đang khởi động/warm-up | Không |
| `VERIFYING` | Đang chạy smoke test và health checks | Chưa |
| `IN_SERVICE` | Đã đăng ký lại và nhận traffic có kiểm soát | Có |

Đây là state model khái niệm; tên trạng thái trong AWS, Azure, Google Cloud hoặc LB tự quản lý có thể khác nhau. Automation cần phân biệt “đã yêu cầu deregister” với “LB đã hoàn tất drain”.

### 1.3. Mục tiêu của rolling deployment

- Duy trì đủ capacity và availability trong lúc thay máy.
- Giới hạn số VM bị ảnh hưởng cùng lúc.
- Phát hiện lỗi ở batch nhỏ trước khi lan ra toàn cụm.
- Xác minh máy mới khỏe trước khi đưa trở lại phục vụ.
- Có điểm dừng và đường rollback rõ ràng.
- Giữ tương thích giữa phiên bản cũ/mới và dữ liệu dùng chung.

Rolling deployment giảm blast radius nhưng không tự bảo đảm zero downtime. Nếu batch quá lớn, LB drain sai, health check quá lỏng hoặc capacity dự phòng không đủ, người dùng vẫn có thể gặp lỗi.

### 1.4. Rolling theo nhóm trong bốn chiến lược triển khai

| Chiến lược | Cách thay VM/server | Vai trò của load balancer | Downtime và tài nguyên |
| --- | --- | --- | --- |
| **Recreate** | Rút toàn bộ máy cũ, dừng chúng rồi triển khai phiên bản mới | LB có thể không còn target healthy trong khoảng chuyển đổi nếu không có pool dự phòng | Đơn giản, ít cần capacity song song nhưng có nguy cơ downtime |
| **Rolling Update** | Rút từng máy hoặc batch nhỏ, cập nhật rồi đưa lại vào pool | Deregister/drain từng batch; giữ các target còn lại phục vụ | Thường giảm downtime; cần đủ headroom và tương thích version trong giai đoạn overlap |
| **Blue-Green** | Dựng pool VM mới song song với pool cũ | Chuẩn bị target group/pool mới, kiểm tra rồi chuyển routing; giữ pool cũ cho rollback | Cần capacity gần gấp đôi trong giai đoạn song song; cutover nhanh nếu đã warm-up |
| **Canary** | Dựng một số VM candidate nhỏ hoặc một pool riêng | Chuyển một phần traffic theo weight/cohort, tăng dần khi gate đạt | Tốn thêm capacity cho candidate; giảm blast radius nhưng cần routing và quan sát chi tiết |

Rolling theo batch là cách cập nhật dần pool hiện có. Blue-Green và Canary cũng có thể chạy trên VM/server nhưng thường cần pool/target group hoặc routing weight riêng. Dù chọn chiến lược nào, rút target khỏi LB và xử lý connection đang mở vẫn cần được thiết kế rõ ràng.

## 2. Tính batch size và capacity dự phòng

### 2.1. Không chỉ chọn batch theo số lượng máy

Giả sử cụm có 10 VM giống nhau, mỗi máy có thể phục vụ 100 request/giây ở mức tải đã kiểm chứng. Nếu rút 3 máy cùng lúc, capacity còn lại tối đa khoảng 700 request/giây. Nếu tải thực tế là 650 request/giây, các máy còn lại chỉ còn ít headroom; một spike nhỏ có thể làm latency tăng hoặc queue đầy.

Batch size phải dựa trên:

- Số VM đang healthy và thực sự nhận traffic.
- Capacity đo được của mỗi VM ở mức latency/SLO chấp nhận được.
- Traffic hiện tại, peak load và biến động trong cửa sổ rollout.
- Mức dự phòng cho lỗi bất ngờ hoặc một VM khác bị unhealthy.
- Thời gian drain/update/verify và tốc độ khôi phục nếu batch fail.

### 2.2. Công thức ước lượng đơn giản

Với VM đồng nhất, đặt:

- (N): số VM healthy trước khi rollout.
- (b): số VM rút khỏi LB trong một batch.
- (C): capacity an toàn của một VM, đo ở mức SLO mục tiêu.
- (D): demand dự kiến trong giai đoạn rollout.
- (u_{max}): utilization tối đa mong muốn trên các VM còn phục vụ, ví dụ 0,7.

Điều kiện capacity tối thiểu:

\[
(N-b) \times C \times u_{max} \ge D
\]

Suy ra batch size tối đa theo ước lượng:

\[
b \le N - \frac{D}{C \times u_{max}}
\]

Lấy phần nguyên phù hợp và trừ thêm headroom cho sự cố. Đây chỉ là mô hình đơn giản; cần tính cả phân phối traffic, connection concurrency, CPU/memory, dependency bottleneck và capacity không đồng nhất.

### 2.3. Ví dụ tính batch

Giả sử có 12 VM healthy, mỗi VM phục vụ an toàn 80 request/giây; demand dự kiến trong giờ rollout là 500 request/giây; mục tiêu utilization tối đa là 70%.

Capacity an toàn của một VM theo utilization mục tiêu là (80 \times 0,7 = 56) request/giây. Cần ít nhất:

\[
\lceil 500 / 56 \rceil = 9\ VM
\]

Do đó chỉ nên rút tối đa 3 VM cùng lúc theo mô hình này. Nếu muốn dự phòng thêm một VM bất ngờ lỗi, batch ban đầu nên nhỏ hơn, ví dụ 1–2 VM, rồi đánh giá lại theo metrics.

### 2.4. VM không đồng nhất

Nếu VM có loại instance hoặc capacity khác nhau, không dùng phép nhân đơn giản `số VM × capacity trung bình`. Tính tổng capacity an toàn của các target còn lại:

\[
\sum_{i \in Healthy\ targets\ after\ drain} C_i \times u_i \ge D
\]

Trong đó (C_i) là capacity đã đo của từng target và (u_i) là utilization ceiling tương ứng. Nếu LB phân phối theo weight, hãy dùng weight thực tế trong tính toán. Một VM lớn không nhất thiết tương đương hai VM nhỏ trong mọi workload.

### 2.5. Chọn batch size theo rủi ro

| Cách chia batch | Khi phù hợp | Rủi ro/đổi lại |
| --- | --- | --- |
| Một VM mỗi lần | Dịch vụ critical, release rủi ro cao, capacity hạn chế | Rollout lâu hơn nhưng blast radius nhỏ |
| 10–20% pool | Cụm đủ headroom, đã có test và telemetry tốt | Cần theo dõi capacity sau mỗi batch |
| 25–33% pool | Chỉ khi capacity và rollback đã kiểm chứng | Một lỗi có thể ảnh hưởng một phần lớn traffic |
| Toàn bộ pool | Không còn là rolling theo nhóm; phù hợp hơn với downtime có kế hoạch | Có thể gây gián đoạn toàn dịch vụ |

Không có tỷ lệ batch cố định phù hợp mọi cụm. Bắt đầu nhỏ, đo thời gian và tác động thực tế, sau đó mới cân nhắc tăng batch.

## 3. Health check: máy đã sẵn sàng phục vụ chưa?

### 3.1. Phân biệt process health và service readiness

Một process có thể đang chạy nhưng chưa sẵn sàng nhận traffic: config chưa nạp, cache chưa warm, listener chưa bind hoặc connection pool chưa khởi tạo. Ngược lại, một dependency optional có thể lỗi nhưng service vẫn phục vụ được một số route.

Nên tách:

- **Liveness/process check:** process có phản hồi và không deadlock không?
- **Readiness check:** instance có thể nhận loại traffic đã cam kết không?
- **Dependency diagnostics:** database/cache/queue/API ngoài đang khỏe đến đâu?
- **Synthetic smoke test:** luồng nghiệp vụ cơ bản có thực hiện được không?

Không nên để LB health check gọi một chuỗi dependency sâu và nặng trên mỗi lần probe. Dependency dùng chung bị chậm có thể làm toàn bộ VM bị loại khỏi pool cùng lúc.

### 3.2. LB active health check

LB thường kiểm tra target theo interval, timeout, success/failure threshold và path/port đã cấu hình. Cần biết:

- Probe đi tới port/path nào?
- Probe chạy từ đâu và có bị firewall/network policy chặn không?
- Bao nhiêu lần thất bại thì target bị unhealthy?
- Bao nhiêu lần thành công thì target healthy lại?
- Có warm-up/slow-start sau khi target healthy không?
- Khi không còn healthy target, LB fail-open, trả lỗi hay dùng hành vi nào?

Hành vi phụ thuộc sản phẩm và cấu hình. Kiểm thử bằng cách làm một target lỗi có kiểm soát trong staging, quan sát target state và routing thực tế.

### 3.3. Readiness endpoint nên nhẹ và nhanh

Ví dụ endpoint `/ready` có thể kiểm tra:

- Ứng dụng đã hoàn tất startup.
- Listener và router nội bộ hoạt động.
- Config bắt buộc hợp lệ.
- Instance không ở trạng thái drain.
- Connection pool thiết yếu đã khởi tạo và chưa bị đóng.

Nếu một dependency là điều kiện bắt buộc để xử lý mọi request an toàn, có thể đưa trạng thái dependency vào readiness theo policy có timeout và hysteresis. Nếu service có degraded mode hoặc fallback, hãy cân nhắc giữ Ready và xử lý lỗi theo route.

### 3.4. Slow start và warm-up

Sau khi target healthy, LB có thể gửi traffic dần thay vì đưa toàn bộ weight ngay lập tức. Tính năng thường được gọi là slow start, warm-up hoặc gradual weight ramp tùy LB. Nó hữu ích khi ứng dụng cần:

- Nạp cache hoặc JIT compilation.
- Tạo connection pool tới database.
- Load model/config lớn.
- Làm nóng local index hoặc data structure.

Slow start không thay thế readiness. Target phải thực sự sẵn sàng trước khi bắt đầu nhận traffic; sau đó tăng traffic theo capacity đã đo.

## 4. Rút máy khỏi load balancer và connection draining

### 4.1. Deregister khác với terminate

Deregister/remove khỏi pool là thao tác yêu cầu LB ngừng chọn target cho traffic mới. Terminate/shutdown là dừng VM hoặc service. Hai việc cần tách:

1. Đánh dấu target `DRAINING` hoặc bắt đầu deregistration.
2. LB ngừng phân phối request/connection mới theo semantics của nó.
3. Kết nối hiện hữu được cho thời gian hoàn tất theo drain timeout.
4. Ứng dụng ngừng nhận công việc mới và xử lý công việc đang chạy.
5. Xác minh active connection/request đã về mức an toàn.
6. Dừng service hoặc cập nhật máy.

Nếu terminate VM trước khi LB hoàn tất drain, request đang xử lý có thể bị reset. Nếu chỉ deregister nhưng application tiếp tục nhận task từ queue/scheduler, workload nền vẫn có thể bắt đầu công việc mới trong lúc máy sắp dừng.

### 4.2. Connection draining là gì?

Connection draining (hay deregistration delay/connection termination policy tùy nền tảng) cho phép các kết nối đang tồn tại hoàn tất trong một khoảng thời gian sau khi target được rút khỏi pool. LB không nên đưa luồng mới vào target, nhưng có thể giữ kết nối cũ tới khi:

- Request hiện tại hoàn tất.
- Client đóng connection.
- Hết drain timeout.
- Ứng dụng chủ động gửi tín hiệu đóng hoặc LB buộc kết thúc theo policy.

Drain timeout phải phù hợp với request/stream duration. Nếu timeout quá ngắn, người dùng thấy reset/5xx; quá dài, rollout kéo dài và target giữ tài nguyên. Với kết nối vô hạn như WebSocket, cần có giới hạn session hoặc cơ chế reconnect/resume.

### 4.3. Keep-alive và HTTP/2

HTTP keep-alive có thể tái sử dụng TCP connection cho nhiều request. Rút target khỏi pool thường không tự đóng connection đã được proxy/client mở. HTTP/2 multiplex nhiều stream trên một connection; đóng socket ngay có thể cắt nhiều request.

Ứng dụng/proxy cần graceful shutdown ở tầng protocol:

- Ngừng accept connection mới.
- Không nhận stream/request mới trên connection cũ theo policy.
- Với HTTP/2/gRPC, dùng GOAWAY/graceful stop nếu framework hỗ trợ.
- Cho request đang chạy hoàn tất tới deadline.
- Trả response hoặc close code phù hợp để client reconnect.

### 4.4. WebSocket, TCP và session affinity

WebSocket/TCP session có thể sống lâu. Session affinity/sticky session có thể tiếp tục gửi request của một client về target cũ nếu LB/proxy giữ mapping. Khi drain:

- Xác định sticky session có bị giữ trong thời gian deregistration không.
- Gửi thông báo reconnect nếu giao thức ứng dụng hỗ trợ.
- Lưu session state bên ngoài VM nếu cần resume.
- Đặt max connection/session lifetime.
- Có retry/backoff và idempotency cho thao tác có side effect.

Không giả định mọi LB có cùng cách xử lý sticky session hoặc WebSocket trong drain. Kiểm tra tài liệu sản phẩm và thử nghiệm trên đúng loại LB.

### 4.5. Drain background job

Nếu VM vừa phục vụ HTTP vừa chạy worker, việc rút khỏi LB không dừng queue consumer. Cần thêm quy trình riêng:

1. Ngừng nhận message/task mới.
2. Hoàn tất task đang chạy hoặc lưu checkpoint.
3. Ack sau khi kết quả đã commit.
4. Release/nack task dang dở hoặc để visibility timeout theo broker.
5. Đóng consumer và xác minh không còn lease do worker cũ giữ.

HTTP target state và worker consumer state là hai mặt phẳng riêng; rollout chỉ hoàn tất khi cả hai đã drain đúng cách.

### 4.6. Graceful stop với systemd trên Linux

Trên VM Linux, systemd thường quản lý vòng đời service. Ứng dụng cần xử lý SIGTERM; systemd chờ service dừng trong `TimeoutStopSec`, sau đó có thể gửi SIGKILL nếu process vẫn còn. Ví dụ unit file tối giản:

```ini
[Service]
ExecStart=/opt/orders-api/bin/orders-api
KillSignal=SIGTERM
TimeoutStopSec=45s
Restart=on-failure
```

`TimeoutStopSec` là giới hạn cho quá trình stop do systemd quản lý; nó không thay thế LB deregistration delay. Hãy bảo đảm thời gian stop của ứng dụng nhỏ hơn khoảng drain/deadline mà orchestration dành cho VM. Nếu ứng dụng chạy nhiều process con, kiểm tra `KillMode` và cách supervisor forward signal để tránh process con sống sót sau khi service chính đã dừng.

## 5. Trình tự rolling deployment cho một batch

### 5.1. Quy trình chuẩn

Với từng batch, thực hiện theo thứ tự:

1. **Preflight:** xác minh capacity, release artifact, backup/rollback và health của toàn pool.
2. **Select batch:** chọn VM theo zone/rack/failure domain để không rút quá nhiều máy cùng vùng.
3. **Deregister:** yêu cầu LB rút target khỏi traffic mới.
4. **Wait for drain:** chờ trạng thái deregister/draining và connection/task count về ngưỡng an toàn.
5. **Stop service:** dừng service theo graceful shutdown; xác minh process thoát.
6. **Update:** cài package, thay image/snapshot hoặc cập nhật config theo immutable release.
7. **Start:** khởi động service, kiểm tra startup và local readiness.
8. **Verify:** chạy health checks, smoke test và business check trên target chưa nhận traffic công khai.
9. **Register:** đưa target trở lại LB pool.
10. **Warm up:** dùng slow start hoặc tăng weight từ từ nếu có.
11. **Observe:** theo dõi error rate, latency, capacity và business metrics đủ lâu.
12. **Continue:** chỉ chuyển sang batch tiếp theo khi gate đạt.

### 5.2. Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant R as Rollout Controller
    participant LB as Load Balancer
    participant VM as VM trong batch
    participant APP as Application
    R->>LB: Deregister target
    LB-->>R: Target draining / deregistering
    LB->>LB: Ngừng chọn target cho traffic mới
    VM->>APP: Bắt đầu drain
    APP->>APP: Hoàn tất request/stream/task hiện hữu
    APP-->>R: Drain complete
    R->>VM: Stop service và update artifact
    R->>VM: Start service
    VM->>APP: Startup + readiness + smoke test
    APP-->>R: Healthy
    R->>LB: Register target
    LB->>LB: Health check + slow start
    LB-->>R: Target in service
    R->>R: Observe quality gate trước batch tiếp theo
```

Sơ đồ là luồng logic. API và state cụ thể của LB khác nhau; rollout controller cần chờ xác nhận trạng thái thay vì chỉ gửi lệnh rồi giả định đã xong.

### 5.3. Chọn thứ tự VM trong batch

Không nhất thiết cập nhật theo thứ tự tên máy. Cần xét:

- Availability zone, rack, subnet hoặc failure domain.
- Vai trò leader/follower hoặc primary/replica.
- Shard/partition ownership.
- Loại instance và capacity.
- Phiên bản runtime/OS hoặc hardware khác nhau.
- VM đang giữ session/task dài hoặc có maintenance riêng.

Tránh rút cùng lúc toàn bộ VM trong một zone hoặc các node cùng giữ một shard quan trọng. Nếu workload có leader election, cần chuyển leader/failover có kiểm soát trước khi update node đang giữ vai trò primary.

### 5.4. Không cập nhật batch kế tiếp khi chưa có bằng chứng

Các điều kiện tối thiểu trước khi tiếp tục:

- Tất cả target trong batch đã healthy và được LB nhận.
- Request count thực tế tăng trên target mới.
- Error rate/latency không vượt quality gate.
- Capacity còn đủ headroom.
- Không có task/message bị mất hoặc redelivery bất thường.
- Business smoke test và data invariant đạt.
- Không có dấu hiệu config drift hoặc digest không đúng.

Nếu metric chưa đủ mẫu hoặc telemetry bị stale, giữ rollout ở trạng thái hold; không coi thiếu dữ liệu là pass.

## 6. Tự động hóa rollout theo batch

### 6.1. Các tham số policy

Một rollout policy nên khai báo:

| Tham số | Ý nghĩa |
| --- | --- |
| `batchSize` | Số hoặc tỷ lệ VM cập nhật cùng lúc |
| `maxUnavailable` | Số VM tối đa được phép không phục vụ |
| `minHealthyTargets` | Số target tối thiểu phải healthy trước/sau mỗi batch |
| `drainTimeout` | Thời gian tối đa chờ connection/task drain |
| `startupTimeout` | Thời gian tối đa chờ service mới khởi động |
| `healthThreshold` | Số lần probe thành công/thất bại cần thiết |
| `observationWindow` | Thời gian theo dõi sau khi batch trở lại pool |
| `minRequestSamples` | Số request tối thiểu để đánh giá chất lượng |
| `failureAction` | Pause, rollback batch, rollback release hoặc roll-forward |
| `zonePolicy` | Giới hạn số VM bị rút trong từng failure domain |

Tên field có thể khác trong công cụ orchestration. Policy cần version hóa và review như code.

### 6.2. Pseudocode rollout controller

```text
assert all_targets_healthy()
assert capacity_after_batch(batch_size) >= required_headroom
assert release_artifact_is_approved()

for batch in batches:
    assert healthy_target_count() >= min_healthy_targets
    assert failure_domains_are_respected(batch)

    for vm in batch:
        lb.deregister(vm)
        wait_until(lb.target_state(vm) == DRAINING_OR_DEREGISTERED,
                   timeout=drain_timeout)
        wait_until(vm.inflight_requests() == 0
                   and vm.active_tasks() == 0,
                   timeout=drain_timeout)
        vm.graceful_stop()
        vm.install(approved_artifact_digest)
        vm.start()
        wait_until(vm.local_readiness(), timeout=startup_timeout)
        run_smoke_and_business_checks(vm)
        lb.register(vm)
        wait_until(lb.target_healthy(vm), timeout=health_timeout)

    observe(metrics, observation_window, min_request_samples)
    decision = evaluate_quality_gate()

    if decision == PASS:
        continue
    if decision in [HOLD, UNKNOWN]:
        pause_rollout()
        require_more_evidence()
    else:
        pause_rollout()
        execute_approved_recovery_plan()
        break
```

Đây là pseudocode, không phải CLI/API của một LB cụ thể. Trong triển khai thật, mỗi thao tác cần idempotency, retry giới hạn, timeout và lưu state bền vững để controller có thể resume sau khi chính controller bị restart.

### 6.3. Ví dụ Ansible theo batch

Ansible hỗ trợ `serial` để chạy play theo từng nhóm host. Ví dụ cấu trúc minh họa:

```yaml
---
- name: Rolling update application VMs
  hosts: app_servers
  become: true
  serial: 2
  max_fail_percentage: 0
  any_errors_fatal: true

  tasks:
    - name: Request target deregistration and drain
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lb-admin
          - deregister-and-wait
          - "{{ inventory_hostname }}"
          - "--timeout"
          - "120"
      delegate_to: localhost

    - name: Stop application gracefully
      ansible.builtin.systemd:
        name: orders-api
        state: stopped

    - name: Install approved package version
      ansible.builtin.package:
        name: orders-api
        state: present
        version: "{{ approved_package_version }}"

    - name: Start application
      ansible.builtin.systemd:
        name: orders-api
        state: started
        enabled: true

    - name: Wait for local readiness
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        status_code: 200
      register: readiness
      retries: 30
      delay: 2
      until: readiness.status == 200

    - name: Register target and wait for LB health
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lb-admin
          - register-and-wait
          - "{{ inventory_hostname }}"
      delegate_to: localhost
```

`lb-admin` trong ví dụ là wrapper nội bộ giả định, không phải command chuẩn của Ansible hay cloud provider. Cần thay bằng module/API chính thức của LB đang dùng và kiểm tra target state. `serial: 2` chỉ giới hạn số host Ansible xử lý cùng lúc; nó không tự tính capacity, không tự bảo đảm failure-domain policy và không thay thế quality gate sau batch. Trong production, thêm task kiểm tra SLO/capacity và pause trước khi sang nhóm kế tiếp.

### 6.4. Xử lý lỗi giữa batch

Nếu một VM không drain được, không tự ý bỏ qua và tiếp tục rút thêm máy. Dừng batch, giữ VM ở trạng thái an toàn và điều tra:

- Connection/task count có còn cao không?
- Có client giữ keep-alive hoặc WebSocket không?
- LB state có cập nhật không?
- Drain timeout có phù hợp không?
- Process có nhận SIGTERM và thoát không?
- VM có đủ disk/CPU để cài artifact không?
- Startup/health check có fail do config/dependency không?

Nếu một VM cập nhật xong nhưng không healthy, giữ nó ngoài LB, khôi phục artifact trước đó hoặc thay bằng VM mới theo recovery plan. Không đăng ký lại một máy chưa đạt readiness chỉ để đủ số target.

## 7. Rút máy khỏi LB theo từng loại hạ tầng

### 7.1. Cloud load balancer

Các cloud LB thường có thao tác deregister/detach target và tham số thời gian drain/deregistration delay. Khái niệm phổ biến:

- Target group/backend pool.
- Target health state.
- Deregistration hoặc connection draining timeout.
- Health check interval/threshold.
- Slow start hoặc gradual weight.
- Cross-zone/load distribution behavior.

Tên API và semantics khác nhau theo AWS, Azure, Google Cloud và dịch vụ cụ thể. Trước rollout, xác minh:

1. Lệnh/API deregister có đồng bộ hay chỉ trả về sau khi yêu cầu được chấp nhận?
2. Có trạng thái `draining` để chờ không?
3. Drain timeout áp dụng cho request hay connection?
4. Hết timeout thì LB đóng connection hay chỉ ngừng chờ?
5. Sticky session và WebSocket được xử lý thế nào?
6. Target healthy lại có slow start không?
7. Nếu toàn pool không healthy, LB xử lý ra sao?

Không suy luận từ tên tính năng. Kiểm tra tài liệu chính thức và thử trên staging với traffic mô phỏng.

### 7.2. HAProxy

Trong HAProxy, backend server có thể được đưa vào trạng thái drain/maint qua runtime socket hoặc cấu hình/reload tùy cách quản lý. Drain thường giữ các kết nối hiện hữu nhưng không nhận kết nối mới theo semantics của chế độ được chọn. Cần xác minh phiên bản HAProxy và cấu hình health check, persistence, timeout client/server.

Không chỉnh file config trực tiếp rồi giả định LB đã áp dụng. Xác minh cấu hình được load, runtime state, active sessions và log. Nếu reload HAProxy, hiểu rõ graceful reload và vòng đời worker cũ.

### 7.3. Nginx

Với Nginx, upstream membership và graceful reload có semantics riêng. Reload cấu hình có thể tạo worker mới trong khi worker cũ tiếp tục xử lý connection đang mở rồi thoát. Tuy nhiên, thay đổi upstream không nhất thiết rút ngay mọi connection đang tồn tại hoặc giải quyết sticky session theo ý muốn. Cần xác minh active connections, keepalive cache, upstream retry và hành vi worker shutdown.

Nếu Nginx đóng vai trò reverse proxy nội bộ trên từng VM thay vì LB tập trung, quy trình drain có thể khác. Phân biệt edge LB với local proxy trên host.

### 7.4. Cloud instance group / autoscaling group

Instance group có thể hỗ trợ rolling replacement, surge capacity, health-based replacement và lifecycle hook. Trước khi dùng cơ chế built-in, xác minh:

- Có tạo máy mới trước khi xóa máy cũ không?
- Có lifecycle hook để drain target không?
- Có giới hạn số instance unavailable hoặc surge không?
- Health check dùng LB health hay VM health?
- Có tự thay VM unhealthy trong lúc rollout không?
- Rollback có khôi phục đúng image/template revision không?

Nếu autoscaler có thể scale in trong lúc rollout, phối hợp scale-in protection hoặc maintenance policy phù hợp để tránh VM đang cập nhật bị xóa ngoài dự kiến.

## 8. Tương thích giữa phiên bản cũ và mới

### 8.1. Hai version có thể cùng tồn tại

Trong rolling deployment, một thời gian cụm có cả v1 và v2. Cả hai có thể cùng đọc/ghi database, publish message và gọi API downstream. Vì vậy, thay đổi cần backward/forward compatible trong khoảng overlap.

Kiểm tra:

- Database schema có được code cũ và mới cùng hỗ trợ không?
- API request/response có giữ contract cũ không?
- Enum/field mới có làm consumer cũ parse lỗi không?
- Cache key/serialization có tương thích không?
- Message queue có payload versioning không?
- Feature flag có thể tắt mà không làm dữ liệu mất nghĩa không?

### 8.2. Expand-migrate-contract

Một chiến lược migration thường dùng:

1. **Expand:** thêm cột/bảng/field mới theo cách code cũ vẫn hoạt động.
2. **Deploy compatible code:** code mới có thể đọc/ghi schema cũ và mới trong giai đoạn chuyển đổi.
3. **Migrate/backfill:** chuyển dữ liệu theo batch, có checkpoint và đối soát.
4. **Switch reads/writes:** chuyển sang schema/field mới khi đã đủ điều kiện.
5. **Contract:** chỉ xóa field cũ ở release sau, khi không còn consumer cũ và rollback window đã kết thúc.

Không chạy migration destructive trước khi toàn bộ VM cũ đã rút khỏi traffic và mọi worker/consumer cũ đã dừng. Ngay cả khi traffic đã chuyển, background process hoặc batch job cũ có thể còn sử dụng schema cũ.

### 8.3. Message và background worker

Nếu API v2 publish message mới nhưng worker v1 vẫn đang chạy, payload cần tương thích hoặc có versioning/adapter. Có thể triển khai consumer hỗ trợ schema mới trước producer; sau đó mới phát message mới. Khi rollback, worker cũ phải xử lý được message đã phát hoặc có quy trình chuyển đổi/replay an toàn.

### 8.4. Session và cache

Nếu session state nằm trong local memory, rút VM có thể làm mất session hoặc buộc client đăng nhập lại. Dùng shared session store hoặc token/stateless session nếu phù hợp. Cache key/serialized object cần tương thích giữa version; tránh thay format cache mà không có namespace/version hoặc rollout plan.

## 9. Quan sát rollout theo VM, batch và release

### 9.1. Metrics cần theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| Healthy target count | Số VM đang được LB coi là healthy |
| Registered/draining target count | Tiến độ rút/đưa máy vào pool |
| Request rate theo target/version | Xác nhận traffic thực sự chuyển tới máy mới |
| 4xx/5xx/timeout rate | Phát hiện lỗi theo release/route |
| p50/p95/p99 latency | Phát hiện regression latency và tail latency |
| Active connections/in-flight requests | Xác định drain đã hoàn tất chưa |
| Drain duration / forced close count | Đánh giá timeout drain |
| CPU, memory, disk, network | Phát hiện saturation trên máy còn phục vụ |
| Dependency latency/error | Phát hiện candidate làm tăng tải downstream |
| Queue lag/redelivery | Tác động tới worker/background job |
| Version/image digest | Phân biệt máy cũ và máy mới |

Metrics nên có label cardinality giới hạn như service, release version, zone và target group. ID từng request/connection phù hợp hơn với log/trace, không nên làm metric label.

### 9.2. Logs và traces

Ghi lại:

- Release ID, version, image/package digest và config revision.
- VM ID, zone, LB target ID và batch number.
- Thời điểm deregister, drain start/end, service stop/start và register.
- Hook/shutdown result, active request count và lỗi.
- Trace ID/span ID cho request bị reset, timeout hoặc retry.
- Business event và reconciliation nếu có giao dịch không rõ kết quả.

Gắn deployment event lên dashboard để đối chiếu thời điểm mỗi batch được đưa ra/vào pool với error rate, latency và capacity.

### 9.3. Quality gate sau mỗi batch

Chỉ tiếp tục khi:

- Healthy target count đạt minHealthyTargets.
- Candidate có đủ request samples và observation duration.
- Error rate và latency trong absolute threshold.
- Regression so với batch/Stable nằm trong giới hạn.
- Capacity và dependency saturation còn an toàn.
- Không có business invariant critical bị vi phạm.
- Log/metrics pipeline fresh và có version mapping đáng tin.

Nếu thiếu telemetry hoặc traffic quá thấp, trạng thái là Hold/Unknown, không phải Pass. Không mở rộng rollout dựa trên dashboard phẳng khi exporter hoặc LB metrics đang lỗi.

## 10. Rollback khi một batch không đạt

### 10.1. Rollback một VM

Nếu chỉ một VM fail startup/health:

1. Giữ VM ngoài LB.
2. Thu thập log, package/image digest, config và startup error.
3. Khôi phục artifact/config trước đó hoặc tạo VM thay thế từ image đã biết là tốt.
4. Chạy local readiness và smoke test.
5. Register lại khi target healthy.
6. Pause batch kế tiếp và điều tra nguyên nhân.

### 10.2. Regression sau khi VM đã nhận traffic

Nếu batch đã được register và bắt đầu nhận traffic nhưng error/latency vượt ngưỡng:

- Dừng rollout và ngừng promote batch tiếp theo.
- Rút candidate khỏi LB theo drain procedure.
- Chuyển traffic về các target ổn định.
- Kiểm tra request/task đang chạy và side effect.
- Rollback artifact hoặc roll-forward nếu schema/data không tương thích.
- Xác minh SLO và business invariant trước khi tiếp tục.

Không dừng VM ngay khi có alert nếu nó vẫn đang xử lý giao dịch; dùng containment và drain phù hợp để tránh tạo lỗi thứ cấp.

### 10.3. Rollback không chỉ là đổi binary

Rollback cần kiểm tra:

- Config revision có quay về đúng trạng thái không?
- Database migration có tương thích với code cũ không?
- Cache/session format có đọc được không?
- Message mới có được worker cũ hỗ trợ không?
- Side effect như payment/webhook/email đã thực hiện chưa?
- LB routing/target weights có trở lại đúng không?
- Automation/GitOps có đưa release lỗi trở lại không?

Nếu schema đã contract hoặc dữ liệu đã được ghi theo semantics mới, roll-forward/adapter có thể an toàn hơn rollback code. Giữ release identity và evidence để không vô tình tái triển khai artifact lỗi.

## 11. Các failure mode thường gặp

### 11.1. Rút quá nhiều máy cùng lúc

Batch lớn làm capacity còn lại thấp, CPU/connection pool tăng và p99 latency xấu đi. Cách xử lý là tính lại capacity theo peak demand, giảm batch và giữ reserve cho một target failure bất ngờ.

### 11.2. LB báo deregister nhưng connection vẫn còn

Deregister thường ngăn routing mới theo semantics LB, nhưng connection cũ có thể tồn tại tới hết timeout. Cần theo dõi active connection và drain state, không chỉ dựa vào lệnh deregister đã trả về.

### 11.3. Health check pass quá sớm

Port mở nhưng app chưa load config/cache hoặc chưa kết nối được dependency thiết yếu. Tách startup/readiness, chạy smoke test và chỉ register sau khi điều kiện phục vụ đạt.

### 11.4. Health check quá sâu làm cả pool unhealthy

Readiness gọi database/API ngoài; dependency dùng chung chậm làm mọi VM fail check cùng lúc. Dùng local readiness nhẹ, theo dõi dependency riêng và định nghĩa degraded mode.

### 11.5. Drain timeout ngắn hơn request dài nhất

Request upload, export hoặc transaction dài bị cắt khi LB hết drain timeout. Xác định request deadline, cho client retry an toàn hoặc chuyển workload dài sang async job; cấu hình timeout theo SLO và protocol.

### 11.6. Sticky session giữ client ở VM cũ

Client tiếp tục gửi về target đang drain do persistence/session affinity. Kiểm tra policy, thời hạn affinity và hành vi khi deregister; dùng reconnect hoặc shared session state nếu cần.

### 11.7. Automation tiếp tục dù batch fail

Pipeline có thể bỏ qua lỗi một host hoặc xem task timeout là warning rồi chạy batch sau. Cấu hình fail-fast, `max_fail_percentage`, explicit gate và trạng thái bền vững; không để controller coi `UNKNOWN` là `PASS`.

### 11.8. VM được register trước khi warm-up xong

Health endpoint trả 200 quá sớm trong khi cache lạnh hoặc pool chưa ổn định. Thêm startup readiness và slow start, theo dõi p95/p99 khi traffic tăng.

## 12. Ví dụ triển khai theo nền tảng

### 12.1. Cụm VM tự quản lý với HAProxy

Một quy trình khái niệm:

1. Dùng runtime API/socket hoặc automation được kiểm soát để đặt server vào drain.
2. Theo dõi session/connection còn lại và chờ tới ngưỡng hoặc timeout.
3. Dừng service bằng systemd với `TimeoutStopSec` phù hợp.
4. Cập nhật package/image và config.
5. Khởi động service, kiểm tra local readiness.
6. Đưa server trở lại trạng thái nhận traffic và xác minh health.

Nếu thay đổi file cấu hình HAProxy, validate config trước khi reload và xác minh runtime state sau reload. Không dùng thao tác `disable` nếu semantics của nó đóng ngay connection trong khi mục tiêu là drain.

### 12.2. Cụm VM sau cloud load balancer

Một workflow phổ biến:

1. Gọi API deregister target khỏi target group/backend pool.
2. Poll target state tới `draining`/`unused` hoặc trạng thái tương đương theo sản phẩm.
3. Chờ connection draining/deregistration delay và app in-flight count.
4. Update VM image/package.
5. Kiểm tra service, agent, health endpoint và dependency.
6. Register target trở lại.
7. Chờ health checks pass và gradual traffic warm-up.

Tên trạng thái và cách polling phải lấy từ tài liệu của cloud LB cụ thể. Một API trả thành công có thể chỉ xác nhận yêu cầu đã nhận, chưa xác nhận target đã rút khỏi traffic.

### 12.3. Instance group rolling replacement

Instance group có thể tạo VM mới từ template/image mới rồi mới giảm VM cũ. Cách này thường cần surge capacity và quota đủ lớn. Xác minh:

- Template revision và image digest mới.
- Số VM surge tối đa và unavailable tối đa.
- Health check trước khi instance được coi là available.
- Lifecycle hook để drain target cũ.
- Cách rollback template revision.

Không để autoscaler scale-in xóa VM đang giữ session hoặc task mà không có lifecycle drain.

## 13. Runbook rolling update theo batch

| Bước | Hành động | Điều kiện hoàn tất |
| --- | --- | --- |
| 1. Preflight | Xác minh release, capacity, health pool, rollback và data compatibility | Tất cả gate ban đầu pass |
| 2. Select batch | Chọn VM theo zone/rack và capacity | Không vi phạm failure-domain policy |
| 3. Deregister | Rút target khỏi LB | LB xác nhận trạng thái drain/deregister phù hợp |
| 4. Drain | Chờ connection, request và task hiện hữu | Active count về ngưỡng an toàn hoặc timeout policy được kích hoạt |
| 5. Update | Stop service và cài artifact mới | Package/image/config đúng release record |
| 6. Start/verify | Khởi động, readiness, smoke và business check | Target local healthy |
| 7. Register | Đưa target lại vào pool | LB health pass, traffic weight đúng |
| 8. Observe | Theo dõi đủ sample/window | Error/latency/capacity/business gate pass |
| 9. Continue/stop | Chuyển batch tiếp theo hoặc pause/rollback | Có quyết định và evidence |
| 10. Close | Xác minh toàn pool cùng release, lưu audit | Release record hoàn chỉnh |

### 13.1. Điều kiện dừng rollout ngay

- Healthy target count xuống dưới minHealthyTargets.
- Error rate hoặc p95/p99 vượt hard threshold.
- Dependency saturation hoặc connection pool chạm giới hạn nguy hiểm.
- Một business invariant critical bị vi phạm.
- Không thể xác minh artifact/config đang chạy.
- Drain hoặc startup timeout lặp lại trên nhiều VM.
- Telemetry pipeline mất dữ liệu khiến quality gate không đáng tin.

Khi dừng, giữ trạng thái pool ổn định, ngăn automation chạy batch kế tiếp và thông báo owner. Không tăng batch để “hoàn tất cho nhanh”.

## 14. Checklist trước, trong và sau rollout

### Trước rollout

- [ ] Artifact/version đã được kiểm thử và xác định bằng digest/checksum.
- [ ] Capacity model tính theo peak demand và headroom.
- [ ] Batch size và failure-domain policy được duyệt.
- [ ] LB health check, deregistration và drain timeout đã được kiểm thử.
- [ ] Ứng dụng hỗ trợ graceful shutdown và xử lý connection dài.
- [ ] Worker/scheduler có quy trình drain riêng.
- [ ] Database/API/message compatibility được xác minh.
- [ ] Có rollback/roll-forward plan và release owner.
- [ ] Dashboard có metrics theo VM, version, zone và target group.

### Trong rollout

- [ ] Chỉ rút một batch trong giới hạn capacity.
- [ ] Chờ xác nhận LB drain, không chỉ gửi lệnh deregister.
- [ ] Xác minh active connections/tasks trước khi stop service.
- [ ] Kiểm tra artifact/config sau update.
- [ ] Chỉ register sau local readiness và smoke test.
- [ ] Dùng slow start/weight ramp nếu cần warm-up.
- [ ] Quan sát đủ request samples và thời gian.
- [ ] Pause khi gate Hold/Unknown/Fail.

### Sau rollout

- [ ] Tất cả target healthy và chạy đúng release digest.
- [ ] Error rate/latency/capacity ổn định trên các zone.
- [ ] Queue, task, session và side effect được đối soát.
- [ ] Không còn VM ngoài dự kiến ở trạng thái drain/maintenance.
- [ ] Automation/GitOps desired state đã đồng bộ.
- [ ] Lưu release record, timeline và kết quả quality gate.
- [ ] Ghi action item nếu phát hiện false positive hoặc drain bất thường.

## 15. Bài tập thực hành

### Bài tập 1 — Tính batch size

Một pool có 15 VM, mỗi VM phục vụ an toàn 60 request/giây. Demand dự kiến trong rollout là 500 request/giây và utilization ceiling là 75%. Hãy tính số VM tối thiểu cần giữ trong pool và batch size tối đa theo mô hình đơn giản. Sau đó đề xuất batch ban đầu có thêm một VM dự phòng.

**Gợi ý:** capacity theo utilization là 45 request/giây/VM; cần ít nhất `ceil(500/45) = 12` VM. Theo mô hình, tối đa 3 VM có thể được rút; nếu dự phòng một VM lỗi, batch đầu nên nhỏ hơn, ví dụ 1–2 VM.

### Bài tập 2 — Target đã deregister nhưng request vẫn tới

Automation nhận response thành công từ API deregister. Trong 4 giây tiếp theo, VM vẫn có request. Hãy nêu ít nhất ba nguyên nhân và dữ liệu cần kiểm tra.

**Gợi ý:** API chỉ xác nhận yêu cầu; propagation tới proxy/LB chưa xong; connection keep-alive/HTTP2 đã mở; sticky session; WebSocket. Kiểm tra target state, active connection, LB access log và app in-flight count.

### Bài tập 3 — Readiness và health check

Service trên VM trả 200 ở `/health` ngay khi process chạy, nhưng cần 20 giây để warm cache và mở database pool. LB register target ngay nên p99 tăng mạnh. Hãy đề xuất health model và trình tự sửa.

**Gợi ý:** tách startup/local readiness khỏi liveness; chỉ trả Ready sau init bắt buộc; chạy smoke test; register sau readiness; dùng slow start để tăng traffic dần. Dependency diagnostics không nên tạo probe storm.

### Bài tập 4 — Request dài và drain timeout

Một export request có thể chạy 3 phút, nhưng LB drain timeout là 60 giây. Hãy đề xuất cách xử lý để giảm request reset và không giữ VM vô hạn.

**Gợi ý:** chuyển export sang async job, đặt request deadline, hỗ trợ resume/download token, hoặc chọn drain timeout phù hợp với policy. Client retry phải idempotent; không mặc định tăng timeout vô hạn.

### Bài tập 5 — Rolling update có migration

Phiên bản v2 thêm cột mới và bắt đầu ghi dữ liệu vào cột đó. Một số VM v1 vẫn đang phục vụ. Hãy xác định thứ tự migration/deploy an toàn và điều kiện rollback.

**Gợi ý:** expand schema trước, bảo đảm v1 không lỗi khi cột mới tồn tại; deploy code tương thích; backfill và đối soát; chuyển reads/writes; chỉ contract cột cũ sau khi hết VM/worker v1 và rollback window. Kiểm tra dữ liệu mới trước khi rollback code.

## Ghi nhớ

- Rolling deployment thay VM theo batch; batch size phải dựa trên capacity, peak demand và failure-domain headroom.
- Rút target khỏi LB là bước riêng trước khi stop/update VM; API deregister thành công chưa chắc drain đã hoàn tất.
- Connection draining cho request/connection hiện hữu thời gian kết thúc; HTTP/2, WebSocket và sticky session cần policy riêng.
- Readiness phải phản ánh khả năng phục vụ; health check quá sâu có thể làm cả pool bị loại khỏi routing.
- Chỉ register VM sau startup, readiness, smoke test và kiểm tra artifact/config đúng release.
- Sau mỗi batch, quan sát đủ sample/window và chỉ tiếp tục khi quality gate pass.
- VM chạy worker cần dừng nhận task, checkpoint/ack/release lease độc lập với LB drain.
- Trong giai đoạn v1/v2 cùng tồn tại, database, API, cache và message contract phải tương thích.
- Rollback phải kiểm tra schema, side effect, session, queue và desired state; không chỉ đổi binary.
- Lưu release ID, digest, batch, target state, metrics và quyết định để điều tra và audit.
