# Chọn mức gây lỗi tại lời gọi, tiến trình, container hoặc mạng

*Chương: Gây lỗi có kiểm soát*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy đánh giá cách dịch vụ duy trì chất lượng khi dependency suy giảm, process dừng, host hoặc container gặp lỗi, mạng bị gián đoạn và dữ liệu cần được phục hồi. Fault injection tạo ra một điều kiện lỗi có chủ đích để kiểm tra cơ chế phát hiện, cô lập, xử lý và phục hồi. Một quyết định quan trọng khi thiết kế thử nghiệm là **chọn đúng mức gây lỗi**: tại một lời gọi, trong tiến trình, ở cấp container hay trên đường mạng.

Mỗi mức tác động vào một ranh giới khác nhau và tạo ra loại bằng chứng khác nhau. Làm chậm một lời gọi database có thể kiểm tra timeout và retry của client; dừng process có thể kiểm tra xử lý công việc đang dang dở; dừng container có thể kiểm tra chính sách restart và điều phối; tạo network partition có thể kiểm tra timeout, quorum và hành vi khi các node không liên lạc được. Chọn mức quá rộng có thể làm nhiều thành phần hỏng cùng lúc, khiến nguyên nhân khó xác định. Chọn mức quá hẹp có thể không kích hoạt cơ chế mà nhóm muốn kiểm chứng.

Bài học này trình bày cách phân biệt bốn mức fault injection, chọn mức theo giả thuyết và failure mode, giới hạn blast radius, thu thập bằng chứng và xác minh trạng thái sau khi gỡ lỗi.

## 1. Bốn mức gây lỗi và ranh giới tác động

### 1.1. Gây lỗi tại lời gọi (call-level)

Call-level injection tác động vào một lần gọi hoặc một ranh giới giao tiếp cụ thể giữa hai thành phần. Điểm inject thường nằm trong client wrapper, test double, proxy ứng dụng hoặc lớp trung gian có thể nhận diện request.

Các tình huống có thể mô phỏng:

- Một lời gọi dependency bị trì hoãn thêm một khoảng thời gian.
- Một request cụ thể timeout hoặc bị từ chối.
- Dependency trả lỗi 5xx, 429 hoặc một mã lỗi nghiệp vụ đã định.
- Response bị thiếu trường, sai schema hoặc chứa giá trị không hợp lệ.
- Kết nối bị đóng trước khi client nhận response.
- Response bị mất sau khi thao tác phía server có thể đã commit.
- Chỉ một tỷ lệ request hoặc một nhóm khóa/tenant nhận lỗi.
- Một dependency trả kết quả cũ hoặc lỗi tạm thời theo kịch bản.

Call-level thường có phạm vi hẹp và dễ lặp lại. Nó phù hợp để kiểm tra logic timeout, retry, circuit breaker, fallback, idempotency và xử lý trạng thái không xác định ở service gọi.

Giới hạn: mô phỏng lỗi tại lời gọi không nhất thiết kiểm tra được network stack, DNS, TLS, socket thật, process restart hoặc hành vi nội bộ của dependency. Nếu stub trả timeout ngay trong ứng dụng, nhóm chưa chứng minh được client xử lý đúng khi TCP connection thực sự bị reset.

### 1.2. Gây lỗi ở cấp tiến trình (process-level)

Process-level injection tác động vào một tiến trình đang chạy. Mục tiêu là kiểm tra hành vi khi process bị dừng, treo, thiếu tiến triển hoặc khởi động lại.

Các tình huống thường gặp:

- Dừng process đột ngột khi đang xử lý request.
- Gửi tín hiệu shutdown để kiểm tra graceful termination.
- Buộc process thoát do điều kiện lỗi có kiểm soát.
- Tạm dừng hoặc làm chậm tiến trình để kiểm tra timeout và watchdog.
- Tạo áp lực tài nguyên trong process để kiểm tra memory/worker exhaustion.
- Khởi động lại worker trong khi có message đang được xử lý.
- Kiểm tra restart loop và thời gian từ khởi động đến readiness.

Process-level phù hợp để xác minh:

- Request hoặc message đang xử lý có bị mất hay được retry an toàn không?
- Trạng thái chỉ nằm trong bộ nhớ có được tái tạo không?
- Supervisor có phát hiện process dừng và khởi động lại không?
- Readiness có chỉ bật sau khi process thực sự sẵn sàng không?
- Công việc dang dở có thể được tiếp tục mà không tạo duplicate effect không?
- Một worker lỗi có ảnh hưởng đến process hoặc luồng khác không?

Giới hạn: dừng một process không tự kiểm tra được việc container runtime hoặc orchestrator thay thế container, placement sang node khác hay xử lý volume. Những hành vi đó thuộc phạm vi container hoặc hạ tầng.

### 1.3. Gây lỗi ở cấp container (container-level)

Container-level injection tác động vào đơn vị triển khai được runtime hoặc orchestrator quản lý. Một container có thể chứa một process chính hoặc nhiều process phụ trợ tùy kiến trúc.

Các tình huống có thể kiểm tra:

- Dừng hoặc xóa một container trong môi trường thử.
- Làm container bị restart theo chính sách đã cấu hình.
- Áp dụng giới hạn CPU hoặc memory để kiểm tra throttling/OOM behavior.
- Đưa container vào trạng thái không sẵn sàng để kiểm tra readiness và traffic routing.
- Kiểm tra container bị eviction hoặc reschedule trong kịch bản được phép.
- Kiểm tra volume mount, filesystem hoặc dữ liệu ephemeral khi container được tạo lại.
- Kiểm tra sidecar hoặc process phụ trợ khi container unit thay đổi.

Container-level phù hợp khi giả thuyết liên quan đến:

- Restart policy, liveness/readiness probe và orchestration.
- Load balancer loại instance không healthy khỏi traffic.
- Scheduler đưa workload sang node khác.
- Capacity còn lại khi mất một replica.
- Giới hạn tài nguyên và hành vi khi container bị OOM kill.
- Vòng đời volume, secret/config mount và dữ liệu tạm.
- Rolling replacement hoặc phục hồi của deployment.

Giới hạn: container stop không giống host failure. Các container khác trên cùng host có thể vẫn chạy. Một lần restart container cũng không chứng minh được khả năng chịu lỗi khi cả node hoặc zone mất.

### 1.4. Gây lỗi ở cấp mạng (network-level)

Network-level injection tác động vào đường truyền hoặc khả năng định tuyến giữa các thành phần. Fault có thể áp dụng theo hướng, endpoint, port, subnet, node hoặc một tỷ lệ traffic.

Các tình huống phổ biến:

- Tăng latency hoặc jitter.
- Mất một tỷ lệ packet.
- Giới hạn băng thông.
- Reset hoặc từ chối kết nối.
- Chặn kết nối một chiều hoặc hai chiều.
- Tạo partition giữa hai node hoặc hai nhóm node.
- Làm DNS lookup chậm hoặc không phân giải được.
- Tạo lỗi kết nối trong quá trình TLS handshake.
- Chỉ làm suy giảm một tuyến hoặc một vùng mạng.

Network-level phù hợp để kiểm tra:

- Timeout và deadline end-to-end.
- Retry, backoff và circuit breaker trong điều kiện mạng không ổn định.
- Hành vi khi request đến server nhưng response không quay về.
- Quorum, leader election và split-brain prevention.
- Kết nối lại, DNS refresh và endpoint failover.
- Tác động của latency, packet loss và bandwidth saturation.
- Khả năng duy trì các luồng độc lập khi một đường mạng lỗi.

Giới hạn: network fault có thể ảnh hưởng đồng thời nhiều request, service và dependency. Nếu phạm vi không giới hạn, một lỗi mạng nhỏ có thể lan thành outage rộng. Cần chọn chính xác điểm inject và hướng tác động.

### 1.5. Sơ đồ các lớp tác động

~~~mermaid
flowchart TD
    A["Client / caller"] -->|Call-level fault| B["Một lời gọi cụ thể"]
    B --> C["Process ứng dụng"]
    C -->|Process-level fault| D["Process dừng / treo / restart"]
    C --> E["Container runtime"]
    E -->|Container-level fault| F["Container stop / eviction / resource limit"]
    C --> G["Network path"]
    G -->|Network-level fault| H["Latency / loss / reset / partition"]
    C --> I["Dependency"]
    D --> J["Quan sát failure và phục hồi"]
    F --> J
    H --> J
    B --> J
~~~

Sơ đồ chỉ mô tả điểm tác động chính. Trong một hệ thống thật, một fault ở lớp thấp hơn có thể làm biểu hiện lỗi xuất hiện ở lớp cao hơn. Ví dụ network partition có thể làm process timeout; container restart có thể làm caller thấy connection reset.

## 2. Chọn mức fault theo giả thuyết cần kiểm chứng

Không chọn mức injection chỉ vì công cụ hỗ trợ dễ dàng. Hãy bắt đầu từ failure cần ngăn chặn, sau đó suy ngược đến fault tối thiểu đủ kích hoạt cơ chế liên quan.

Ví dụ:

- Nếu muốn kiểm tra retry có giới hạn khi API ngoài trả 503, chọn call-level.
- Nếu muốn biết worker có xử lý an toàn message đang dang dở khi bị crash, chọn process-level.
- Nếu muốn xác minh orchestrator thay container và readiness routing đúng, chọn container-level.
- Nếu muốn kiểm tra hai node không thể liên lạc và không tạo split-brain, chọn network-level.

### 2.1. Ma trận chọn nhanh

| Câu hỏi cần trả lời | Mức nên bắt đầu | Bằng chứng trọng tâm |
|---|---|---|
| Client xử lý timeout/5xx/429 đúng không? | Call-level | Retry count, deadline, circuit breaker, response và transaction state |
| Response bị mất sau khi server commit thì sao? | Call-level hoặc network-level có kiểm soát | Transaction ID, idempotency, trạng thái commit và truy vấn lại |
| Worker crash giữa lúc xử lý message có làm mất/trùng tác vụ không? | Process-level | Process event, message ID, acknowledgement và business effect |
| Supervisor có restart process và readiness đúng không? | Process-level | Exit reason, restart timeline, readiness và probe |
| Orchestrator có thay container và chuyển traffic không? | Container-level | Container event, scheduler, endpoint membership và probe |
| Workload có được reschedule khi container/node unit bị loại không? | Container-level; node-level nếu cần xác minh host loss | Placement, capacity, service availability và resource state |
| Service xử lý packet loss hoặc latency thế nào? | Network-level | RTT, retransmission, timeout, client/server trace |
| Cluster có giữ quorum khi hai nhóm node bị partition không? | Network-level | Membership, term/epoch, quorum, leader và write result |
| DNS/TLS hoặc route lỗi có được phát hiện đúng không? | Network-level | DNS/TLS event, connection error, endpoint và alert |

Mức đầu tiên nên là mức hẹp nhất có thể kiểm chứng giả thuyết. Khi logic ở ranh giới đó đã rõ, mở rộng sang lớp thực thi hoặc hạ tầng để xác minh các cơ chế bên dưới.

### 2.2. Quy tắc chọn mức

Có thể dùng chuỗi quyết định sau:

1. **Failure nằm ở hợp đồng của một lời gọi?** Bắt đầu bằng call-level.
2. **Cần kiểm tra trạng thái trong bộ nhớ hoặc công việc đang xử lý khi process chết?** Chọn process-level.
3. **Cần kiểm tra runtime/orchestrator, restart policy, readiness hoặc placement?** Chọn container-level.
4. **Cần kiểm tra giao tiếp giữa node, route, DNS, packet hoặc partition?** Chọn network-level.
5. **Cần kiểm tra nhiều lớp cùng lúc?** Trước tiên chạy từng fault đơn để có baseline nhân quả, rồi mới thiết kế tình huống kết hợp.

Không nên inject fault ở nhiều lớp cùng lúc trong lần đầu. Nếu vừa dừng container, vừa chặn network và vừa làm dependency timeout, nhóm sẽ khó xác định cơ chế nào gây failure hoặc cơ chế nào đã ngăn tác động.

## 3. Gây lỗi tại lời gọi

### 3.1. Chọn đúng lời gọi và loại response

Xác định chính xác service gọi, dependency, operation, endpoint hoặc loại message. Ghi rõ điều kiện chọn request, chẳng hạn chỉ một route, một tenant thử nghiệm, một request ID hoặc một tỷ lệ nhỏ request.

Các loại fault có thể dùng:

| Fault | Mục tiêu kiểm thử | Điều cần quan sát |
|---|---|---|
| Latency injection | Deadline, timeout và queue behavior | Call duration, pool wait, end-to-end latency |
| Timeout | Xử lý kết quả không nhận được | Retry, cancellation, transaction lookup |
| 5xx | Lỗi tạm thời phía dependency | Backoff, retry budget, circuit breaker |
| 429/throttling | Tôn trọng quota và Retry-After | Retry timing, request amplification |
| Response sai schema | Validation và contract handling | Error classification, fallback, alert |
| Response thiếu trường | Xử lý dữ liệu không đầy đủ | Default behavior, business invariant |
| Connection close | Xử lý kết nối bị ngắt | Retry safety, trạng thái thao tác |
| Response bị mất sau commit | Trạng thái giao dịch không xác định | Idempotency, lookup by transaction ID |

Call-level injection nên có một mã scenario để log và trace nhận diện được. Nếu chỉ một số request bị inject, cần ghi tổng số request đủ điều kiện, số request được chọn và số request thực sự bị tác động.

### 3.2. Timeout không đồng nghĩa thao tác chưa xảy ra

Một trường hợp quan trọng là server đã thực hiện commit nhưng response không đến được client. Client thấy timeout và không biết kết quả cuối cùng. Nếu retry thao tác không idempotent, có thể tạo giao dịch trùng.

Kịch bản cần xác minh:

1. Gửi thao tác với transaction ID hoặc idempotency key duy nhất.
2. Cho server thực hiện theo luồng bình thường.
3. Tạo fault làm response bị trì hoãn hoặc mất ở ranh giới trả về.
4. Xác minh client không tự suy luận rằng thao tác chắc chắn thất bại.
5. Tra cứu trạng thái theo định danh trước khi retry.
6. Xác minh cuối cùng chỉ có một tác dụng phụ nghiệp vụ hợp lệ.

Bằng chứng cần có request ID, transaction ID, commit position, response status, retry count và bản ghi cuối cùng. Đây là lý do call-level test có thể rất hữu ích cho correctness dù không mô phỏng network stack thật.

### 3.3. Xác minh retry và circuit breaker

Không chỉ kiểm tra rằng client có retry. Cần xác minh:

- Retry chỉ áp dụng với lỗi được phân loại là retryable.
- Số lần retry có giới hạn.
- Backoff và jitter tránh đồng loạt gọi lại.
- Deadline tổng thể vẫn được tôn trọng.
- Request không retry sau khi thao tác không idempotent đã có kết quả không rõ.
- Circuit breaker mở theo ngưỡng, chặn lời gọi mới và phục hồi theo chính sách.
- Fallback có dữ liệu và trạng thái phù hợp với hợp đồng.
- Metric thể hiện retry, breaker state và fallback rate.

Nếu retry làm số request đến dependency tăng gấp nhiều lần, cơ chế bảo vệ có thể biến lỗi nhỏ thành quá tải. Hãy theo dõi cả call count và tổng request nghiệp vụ.

### 3.4. Khi nào call-level chưa đủ?

Call-level không đủ nếu giả thuyết phụ thuộc vào:

- Socket thật bị reset hoặc half-open.
- DNS hoặc TLS handshake.
- Packet loss hoặc network partition.
- Process chết khi giữ lock hoặc xử lý request.
- Container bị runtime chấm dứt.
- Database replica chuyển vai trò hoặc mất quorum.

Khi đó, chuyển sang network, process hoặc container-level. Giữ lại cùng luồng nghiệp vụ và transaction ID để có thể so sánh kết quả.

## 4. Gây lỗi ở cấp tiến trình

### 4.1. Chọn loại process fault

Process-level có thể kiểm tra nhiều trạng thái khác nhau; không nên coi tất cả là một loại crash.

| Loại fault | Mô tả | Cơ chế cần xác minh |
|---|---|---|
| Graceful shutdown | Process nhận tín hiệu dừng và có thời gian hoàn tất | Ngừng nhận việc mới, hoàn tất/nhả tác vụ, đóng kết nối |
| Abrupt termination | Process bị kết thúc đột ngột | Supervisor restart, xử lý in-flight và recovery |
| Hang/freeze | Process còn sống nhưng không tiến triển | Watchdog, timeout, health detection |
| Worker starvation | Một nhóm worker không được cấp tài nguyên | Pool sizing, queue limit, fairness |
| Memory pressure | Process tiến gần giới hạn bộ nhớ | OOM behavior, leak detection, restart |
| Restart loop | Process liên tục khởi động rồi lỗi | Backoff, alert, readiness và rollback |

Chọn đúng loại fault theo giả thuyết. Nếu muốn kiểm tra graceful shutdown, không dùng abrupt kill. Nếu muốn kiểm tra crash recovery, một lần shutdown sạch có thể không tạo ra trạng thái dang dở cần quan sát.

### 4.2. Công việc đang xử lý và trạng thái trong bộ nhớ

Trước khi inject, ghi lại request hoặc message đang xử lý, transaction ID, checkpoint, acknowledgement state và thời điểm bắt đầu. Sau restart, kiểm tra:

- Tác vụ chưa xác nhận có được giao lại không?
- Tác vụ đã commit nhưng chưa ack có bị xử lý lại an toàn không?
- Lock, lease hoặc distributed ownership có được giải phóng?
- Cache trong process có được tái tạo hoặc làm mới?
- Request in-flight có trả lỗi theo hợp đồng không?
- Process mới có nhận traffic trước khi đủ dependency không?

Với worker bất đồng bộ, cần phân biệt message đã nhận, đang xử lý, đã commit tác dụng phụ và đã ack. Việc restart giữa các bước có thể tạo duplicate hoặc missing effect nếu thứ tự commit/ack không được thiết kế đúng.

### 4.3. Readiness và thời gian phục hồi

Process running không đồng nghĩa service ready. Xác minh các trạng thái:

- Process được tạo.
- Runtime và cấu hình đã nạp.
- Dependency cần thiết kết nối được.
- Migration hoặc warm-up hoàn tất.
- Consumer đã tham gia group nếu cần.
- Readiness probe thành công.
- Load balancer bắt đầu gửi traffic.
- Probe nghiệp vụ hoàn tất thành công.
- SLI và latency trở về ngưỡng.

Đo RTO đến mốc nghiệp vụ đã định, không chỉ đến lúc process có PID. Nếu hệ thống có nhiều replica, xác minh capacity còn lại trong thời gian một process vắng mặt.

### 4.4. Phạm vi và giới hạn

Process-level chỉ tác động vào process được chọn. Trước khi chạy, xác nhận process ID/container identity và môi trường. Không dựa vào tên process chung có thể trùng trên nhiều host. Dùng định danh instance và run ID trong log.

Không dừng process của control plane, agent quản lý hạ tầng hoặc thành phần dùng chung nếu chúng không thuộc phạm vi được cho phép. Có sẵn cách khôi phục và người có quyền dừng thử nghiệm.

## 5. Gây lỗi ở cấp container

### 5.1. Khác biệt giữa process và container

Process là đơn vị thực thi của hệ điều hành. Container là một đơn vị cô lập và quản lý tài nguyên/tiến trình do container runtime và orchestrator quản lý. Dừng process chính có thể khiến runtime restart process hoặc đánh dấu container lỗi; xóa container có thể kích hoạt quy trình tạo container mới, reschedule hoặc cập nhật endpoint.

Vì vậy:

- Process test tập trung vào hành vi của ứng dụng và supervisor.
- Container test tập trung vào vòng đời workload, runtime, probes, restart policy, scheduling và traffic routing.
- Node/host test rộng hơn vì ảnh hưởng đến mọi workload cùng host và thuộc một failure domain khác.

### 5.2. Các tình huống container-level

- Container bị dừng hoặc thay thế.
- Container bị OOM kill do memory limit.
- CPU throttling kéo dài.
- Readiness probe thất bại và endpoint bị loại khỏi traffic.
- Container được reschedule theo chính sách.
- Container restart trong lúc consumer có message in-flight.
- Volume hoặc filesystem mount có hành vi khác sau khi container được tạo lại.
- Một replica bị loại khỏi deployment để kiểm tra capacity còn lại.

Với mỗi tình huống, ghi container ID cũ/mới, pod hoặc workload ID, node, restart reason, probe event, endpoint membership và thời điểm traffic được chuyển.

### 5.3. Xác minh orchestration

Kiểm tra:

- Runtime phát hiện container dừng hoặc unhealthy đúng không?
- Restart policy có đúng với loại exit không?
- Orchestrator có tạo replacement không?
- Scheduler chọn node có đủ capacity không?
- Readiness có ngăn traffic vào container chưa sẵn sàng không?
- Endpoint list/load balancer có cập nhật kịp thời không?
- Replica còn lại có chịu được tải không?
- Persistent volume có được mount lại đúng không?
- Dữ liệu ephemeral có mất theo thiết kế và được tái tạo không?

Một deployment có thể đạt số replica mong muốn nhưng chưa phục vụ được traffic nếu container mới chưa ready hoặc dependency chưa kết nối. Dùng probe nghiệp vụ và telemetry ingress để xác định thời điểm phục hồi thực tế.

### 5.4. Resource limit và OOM

Container limit có thể làm CPU bị throttling hoặc process bị OOM kill. Kiểm thử cần ghi rõ limit, request, memory usage, CPU throttling, exit reason và restart count.

Không giảm resource limit trên workload dùng chung hoặc production nếu chưa được cho phép. Dùng một workload thử riêng với giới hạn đã định. Nếu mục tiêu là kiểm tra memory leak, cần phân biệt leak trong process với OOM do giới hạn container quá thấp.

## 6. Gây lỗi ở cấp mạng

### 6.1. Chọn điểm inject

Network fault có thể được áp dụng tại nhiều điểm:

- Client-side network namespace.
- Proxy hoặc service mesh giữa hai service.
- Network interface của một node thử.
- Route giữa hai subnet hoặc zone.
- DNS resolver hoặc lớp phân giải tên.
- Gateway hoặc load balancer.
- Đường truyền giữa primary và replica.

Điểm inject quyết định thành phần nào nhìn thấy lỗi. Chặn outbound từ client có thể khác với chặn inbound đến server; tạo partition một chiều có thể khác với cắt cả hai hướng.

Ghi rõ nguồn, đích, protocol, port, hướng, tỷ lệ traffic và thời gian. Nếu chỉ muốn thử một dependency, giới hạn fault theo endpoint đó thay vì chặn toàn bộ network của node.

### 6.2. Các loại network fault

| Fault | Biểu hiện | Điều cần kiểm tra |
|---|---|---|
| Latency | Request đến hoặc response về chậm | Deadline, timeout, queue và tail latency |
| Jitter | Độ trễ dao động giữa các packet/request | Buffering, timeout stability và retry |
| Packet loss | Một phần packet bị mất | Retransmission, connection reset và throughput |
| Bandwidth limit | Tốc độ truyền bị giới hạn | Backpressure, queue và response time |
| Connection reset | Kết nối bị đóng bất ngờ | Reconnect, retry và transaction outcome |
| One-way partition | Chỉ một hướng giao tiếp bị chặn | Heartbeat, acknowledgement và trạng thái không chắc chắn |
| Two-way partition | Hai phía không liên lạc được | Quorum, leader election và split-brain prevention |
| DNS failure | Không phân giải được hoặc trả endpoint cũ | Resolver, cache TTL và endpoint refresh |
| TLS failure | Handshake hoặc certificate validation thất bại | Error classification, alert và kết nối an toàn |

### 6.3. Partition và tính nhất quán

Network partition đặc biệt quan trọng với hệ thống phân tán. Hai nhóm node có thể không trao đổi heartbeat hoặc replication message. Nếu cả hai phía tiếp tục nhận ghi mà không có cơ chế quorum/ownership phù hợp, dữ liệu có thể phân nhánh.

Xác định trước chính sách của hệ thống:

- Nhóm node nào có quyền tiếp tục ghi?
- Khi không đạt quorum, thao tác nào phải từ chối?
- Node bị cô lập có được phép phục vụ đọc không?
- Leader/lease/term được xác định và hết hạn ra sao?
- Sau khi mạng nối lại, dữ liệu được đồng bộ hoặc giải quyết xung đột thế nào?
- Có thể chứng minh không có split-brain bằng log và state nào?

Không kết luận cluster an toàn chỉ vì endpoint vẫn trả response. Cần kiểm tra leader identity, epoch/term, quorum, write result và đối soát dữ liệu sau khi partition kết thúc.

### 6.4. Lỗi DNS và TLS

DNS failure có thể khiến client tiếp tục dùng địa chỉ cũ, không kết nối được hoặc phân giải chậm. TLS failure có thể xuất hiện khi certificate hết hạn, hostname không khớp hoặc handshake bị gián đoạn.

Chụp resolver, DNS response, TTL, endpoint được chọn, TLS handshake result và certificate metadata cần thiết. Không tắt xác minh certificate để làm thử nghiệm thành công. Mục tiêu là xác minh client từ chối kết nối không hợp lệ và cảnh báo có đủ ngữ cảnh.

## 7. So sánh phạm vi và rủi ro giữa các mức

| Thuộc tính | Call-level | Process-level | Container-level | Network-level |
|---|---|---|---|---|
| Phạm vi thường gặp | Một lời gọi/operation | Một process | Một container/workload | Một luồng hoặc vùng mạng |
| Khả năng lặp lại | Cao nếu điều kiện chọn ổn định | Cao nếu định danh process rõ | Phụ thuộc orchestrator và placement | Phụ thuộc topology và điểm inject |
| Cơ chế thường kiểm tra | Retry, timeout, fallback | Crash recovery, in-flight work | Restart, readiness, scheduling | Timeout, quorum, reconnect |
| Tác động đến dữ liệu | Có thể tạo trạng thái commit không rõ | Có thể làm mất state trong memory | Có thể ảnh hưởng volume/ephemeral state | Có thể tạo trạng thái ghi/ack không rõ |
| Blast radius | Thường hẹp | Một process và caller liên quan | Một workload unit, có thể ảnh hưởng replica capacity | Có thể rộng nếu điểm inject không giới hạn |
| Bằng chứng chính | Call trace, retry, transaction | Process event, restart, task state | Container event, probe, scheduler | Network telemetry, membership, route |
| Điều chưa chứng minh | Hạ tầng/giao thức thật | Orchestration và host failure | Mất host/zone | Logic nội bộ process khi crash |

Bảng mô tả phạm vi thường gặp. Blast radius thực tế phụ thuộc dependency dùng chung, topology và cách fault được áp dụng. Một call-level proxy dùng chung có thể ảnh hưởng nhiều service; một network rule áp dụng cho một endpoint riêng có thể có phạm vi hẹp hơn.

## 8. Thiết kế thử nghiệm theo từng mức

### 8.1. Bắt đầu với baseline

Trước fault injection, chạy cùng luồng nghiệp vụ trong điều kiện bình thường. Ghi:

- Build, config, topology và số replica.
- Request mix, tải, concurrency và thời lượng.
- SLI, latency p95/p99 và throughput.
- Tài nguyên process/container/host.
- Dependency health, connection pool và queue.
- Transaction inventory hoặc message ID.
- Probe nghiệp vụ và invariant dữ liệu.

Baseline giúp phân biệt ảnh hưởng do fault với biến động nền. Nếu hệ thống đã bất thường trước khi inject, kết quả cần được đánh dấu hoặc điều tra trước.

### 8.2. Viết giả thuyết cho một mức fault

Mỗi kịch bản nên ghi:

1. Failure cần ngăn chặn hoặc quan sát.
2. Mức injection và thành phần đích.
3. Điều kiện chọn request/process/container/network path.
4. Cường độ, tỷ lệ, thời gian và thời điểm bắt đầu.
5. Error trung gian dự kiến.
6. Hành vi dịch vụ được phép và bị cấm.
7. Metric, log, trace và dữ liệu cần chụp.
8. Điều kiện dừng và cách gỡ fault.
9. Tiêu chí phục hồi và đối soát.

Ví dụ: “Khi một lời gọi inventory timeout trong tối đa 2 giây, service đặt hàng phải kết thúc request trong deadline tổng, không retry quá hai lần, không tạo đơn trùng và ghi rõ trạng thái nếu kết quả commit chưa xác định.”

### 8.3. Chạy một fault đơn trước

Chỉ thay đổi một biến fault trong lần chạy ban đầu. Ví dụ, tăng latency một dependency nhưng không đồng thời dừng process hoặc chặn network. Điều này giúp xác định chuỗi nhân quả và kiểm tra cơ chế ở đúng lớp.

Sau khi đã hiểu từng fault đơn, có thể kiểm tra tương tác có căn cứ, ví dụ database latency kết hợp một process restart. Khi kết hợp, ghi rõ thứ tự, thời điểm và mục tiêu của từng fault.

### 8.4. Ghi timeline thống nhất

Mỗi lần chạy cần run ID và fault ID. Ghi các mốc:

- Baseline bắt đầu/kết thúc.
- Fault được bật.
- Error đầu tiên xuất hiện.
- Failure tại ranh giới dịch vụ.
- Alert được kích hoạt.
- Mitigation/failover bắt đầu.
- Injector được gỡ.
- Service restored.
- Fully recovered.
- Đối soát dữ liệu hoàn tất.

Dùng timestamp UTC để nối log giữa các thành phần và clock monotonic để đo duration trong cùng một process. Nếu clock skew tồn tại, ghi độ bất định.

## 9. Ví dụ chọn mức theo tình huống thực tế

### Ví dụ 1: API thanh toán bị timeout

**Câu hỏi:** Khi payment provider không trả response đúng hạn, hệ thống có tránh gửi thanh toán trùng không?

- **Mức phù hợp đầu tiên:** call-level.
- **Fault:** timeout hoặc mất response sau khi provider có thể đã xử lý.
- **Error dự kiến:** trạng thái giao dịch phía client là unknown.
- **Failure cần ngăn:** tạo hai lần charge hoặc báo thành công giả.
- **Bằng chứng:** payment ID, idempotency key, request/trace ID, provider response, transaction status.
- **Tiêu chí đạt:** client tra cứu trạng thái hoặc retry an toàn; chỉ có một charge hợp lệ.

Nếu cần xác minh TCP reset thật, mở rộng sang network-level. Không dùng process kill nếu giả thuyết chỉ liên quan đến response timeout.

### Ví dụ 2: Worker chết khi xử lý message

**Câu hỏi:** Khi consumer process dừng sau khi ghi dữ liệu nhưng trước khi acknowledgement, message được giao lại có tạo tác dụng phụ trùng không?

- **Mức phù hợp:** process-level.
- **Fault:** dừng worker ở điểm đã định trong luồng xử lý.
- **Error dự kiến:** message chưa được ack nhưng business write có thể đã commit.
- **Failure cần ngăn:** duplicate effect hoặc message bị mất.
- **Bằng chứng:** message ID, offset, transaction ID, process exit, redelivery count và bản ghi đích.
- **Tiêu chí đạt:** message được xử lý lại an toàn, dữ liệu cuối cùng đúng một lần theo semantics nghiệp vụ.

Nếu muốn kiểm tra orchestrator tự thay container sau khi process crash, bổ sung container-level ở một lần chạy riêng.

### Ví dụ 3: Một replica container bị loại khỏi traffic

**Câu hỏi:** Khi một container ứng dụng bị restart, load balancer có ngừng gửi traffic đến nó và các replica còn lại có đủ capacity không?

- **Mức phù hợp:** container-level.
- **Fault:** dừng hoặc thay thế một container trong deployment thử nghiệm.
- **Error dự kiến:** số endpoint ready giảm, capacity tạm thời giảm.
- **Failure cần ngăn:** traffic tiếp tục gửi vào container chưa ready hoặc luồng quan trọng vượt SLO.
- **Bằng chứng:** container ID, readiness transition, endpoint list, replica count, request rate và latency.
- **Tiêu chí đạt:** traffic chỉ đến instance ready, service duy trì trong giới hạn và replica mới phục vụ sau khi probe đạt.

Nếu cần xác minh cả node bị mất, đây là bài thử host-level riêng.

### Ví dụ 4: Hai node database bị phân vùng mạng

**Câu hỏi:** Khi primary và standby không liên lạc được, hệ thống có ngăn hai phía cùng nhận ghi không?

- **Mức phù hợp:** network-level.
- **Fault:** partition có hướng và phạm vi được kiểm soát giữa các node thử.
- **Error dự kiến:** replication lag, heartbeat mất hoặc quorum thay đổi.
- **Failure cần ngăn:** split-brain, ghi xung đột hoặc acknowledged write bị mất ngoài RPO.
- **Bằng chứng:** network event, leader term, quorum, LSN, transaction inventory và reconciliation.
- **Tiêu chí đạt:** chỉ phía được phép tiếp tục ghi; sau khi nối lại, dữ liệu hội tụ và RPO/RTO được xác minh.

Đây là kịch bản có tác động lớn, cần môi trường có topology phù hợp và phạm vi được cho phép rõ ràng.

## 10. Kiểm soát blast radius và điều kiện dừng

Fault injection phải có giới hạn rõ ràng. Trước khi chạy, xác định:

- Environment, cluster, namespace, tenant và node được phép tác động.
- Service, dependency, endpoint, process hoặc container đích.
- Tỷ lệ request hoặc số replica tối đa chịu ảnh hưởng.
- Cường độ và thời gian fault tối đa.
- Traffic hoặc dữ liệu thử nghiệm được phép.
- Người theo dõi và người có quyền dừng.
- Cách tắt injector, rollback rule và khôi phục trạng thái.
- Các hệ thống dùng chung có thể bị ảnh hưởng gián tiếp.

### 10.1. Điều kiện dừng có thể quan sát

Ví dụ điều kiện dừng:

- Error rate của luồng quan trọng vượt ngưỡng an toàn.
- Latency p99 vượt giới hạn trong cửa sổ xác định.
- Số replica ready thấp hơn mức tối thiểu.
- Queue age hoặc backlog vượt giới hạn.
- Có dấu hiệu mất dữ liệu, duplicate effect hoặc sai invariant.
- Fault lan sang tenant, endpoint hoặc node ngoài phạm vi.
- Telemetry mất khiến không thể quan sát tác động.
- Injector không thể được gỡ hoặc trạng thái phục hồi không rõ.

Mỗi điều kiện cần gắn hành động cụ thể: dừng injector, khôi phục route, ngừng phát tải hoặc gọi người vận hành. Không bắt đầu thử nghiệm nếu chưa kiểm tra được đường dừng.

### 10.2. Kiểm tra sau khi gỡ fault

Sau khi tắt injector, xác minh:

- Rule hoặc proxy đã trở về trạng thái ban đầu.
- Process/container đã ổn định và readiness đúng.
- Endpoint và route đã được cập nhật.
- Dependency kết nối lại và replication bắt kịp.
- Retry queue và backlog được xử lý.
- Giao dịch pending được tra cứu hoặc replay an toàn.
- Không có dữ liệu thiếu, trùng hoặc sai invariant.
- SLI và latency trở về ngưỡng đã định.
- Không còn alert hoặc restart loop do fault thử nghiệm.

Ghi thời điểm service restored và fully recovered riêng nếu backlog hoặc đồng bộ dữ liệu còn tồn tại sau khi API hoạt động lại.

## 11. Bằng chứng cần thu theo từng mức

| Mức injection | Bằng chứng tại điểm inject | Bằng chứng ở SUT | Bằng chứng phục hồi |
|---|---|---|---|
| Call-level | Call ID, fault ID, loại response, latency/timeout | Retry, breaker, fallback, trace và transaction state | Kết quả giao dịch, call success, queue và SLI |
| Process-level | PID, signal/exit reason, thời điểm dừng | In-flight request, worker state, restart và readiness | Process ready, message/request được xử lý đúng, dữ liệu đối soát |
| Container-level | Container ID, runtime event, resource limit | Pod/endpoint membership, scheduler, probe và replica capacity | Container replacement, traffic routing, service probe và volume/data |
| Network-level | Source/destination, direction, rule, latency/loss/partition | Connection error, RTT, retry, quorum và leader state | Connectivity restored, replica convergence, transaction reconciliation |

Gắn run ID và fault ID vào metric/log/trace nếu công cụ hỗ trợ. Lưu cả dữ liệu thô và cấu hình injector. Nếu không có bằng chứng rằng fault đã thực sự được áp dụng, không thể kết luận thử nghiệm đã kiểm tra đúng điều kiện.

## 12. Mẫu đặc tả fault injection theo mức

Mẫu YAML sau giúp mô tả một kịch bản đơn. Chọn một mức injection chính cho mỗi lần chạy và thay placeholder bằng giá trị đã xác nhận.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  scenario: "<failure-hypothesis>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

injection:
  level: "call | process | container | network"
  target: "<specific-call-process-container-or-network-path>"
  fault_type: "<timeout-crash-restart-latency-partition...>"
  selector: "<request-id, instance-id, container-id or flow>"
  magnitude: "<latency, loss rate, resource limit or action>"
  duration: "<maximum duration>"
  start_condition: "<trigger condition>"
  fault_id: "<unique-fault-id>"

expected:
  internal_error:
    - "<expected intermediate state>"
  service_behavior:
    allowed:
      - "<allowed degraded behavior>"
    forbidden:
      - "<forbidden outcome>"
  protection:
    - "<timeout/retry/circuit-breaker/failover mechanism>"

scope:
  environment: "<namespace/cluster/zone>"
  maximum_affected_requests: "<limit>"
  maximum_affected_replicas: "<limit>"
  shared_dependencies: ["<dependency and constraint>"]

safety:
  stop_conditions:
    - "<observable stop condition>"
  stop_authority: "<role or person>"
  disable_method: "<how to remove injection>"
  recovery_runbook: "<reference>"

evidence:
  baseline: "<artifact reference>"
  injector_events: "<event reference>"
  metrics: ["<metric reference>"]
  logs_traces: ["<log/trace reference>"]
  transaction_inventory: "<reference>"
  reconciliation: "<method>"

assessment:
  injection_confirmed: "true | false"
  expected_error_observed: "true | false"
  user_visible_failure: "true | false"
  recovery_result: "pass | fail | inconclusive"
  rto_observed: "<duration>"
  rpo_observed: "<duration or not_applicable>"
  limitations: ["<evidence gap>"]
~~~

Không để giá trị true hoặc pass mặc định khi chưa có bằng chứng. Nếu một trường không áp dụng, ghi not_applicable; nếu không đo được, ghi inconclusive và giải thích.

## 13. Những sai lầm thường gặp

- **Chọn mức fault quá rộng:** chặn toàn bộ network khi chỉ muốn thử một dependency. Giới hạn theo endpoint, hướng và phạm vi cần thiết.
- **Dùng call stub để kết luận network resilience:** stub không mô phỏng socket, DNS, TLS hoặc partition thật. Chọn network-level khi giả thuyết yêu cầu.
- **Dùng process kill để kiểm tra orchestration:** process restart không chứng minh container được reschedule hoặc traffic được chuyển đúng. Chọn container-level.
- **Dùng container stop để kết luận host failure:** container khác vẫn có thể chạy trên cùng node. Dùng bài thử host-level riêng khi cần.
- **Không phân biệt graceful và abrupt termination:** hai trường hợp tạo trạng thái in-flight khác nhau. Ghi rõ loại shutdown.
- **Inject nhiều fault cùng lúc:** khó xác định nguyên nhân và hiệu quả của từng cơ chế. Chạy fault đơn trước.
- **Không xác minh fault đã được áp dụng:** injector có thể nhắm sai instance hoặc không bắt đúng request. Dùng fault ID và telemetry tại điểm inject.
- **Coi timeout là giao dịch thất bại:** server có thể đã commit nhưng response bị mất. Tra cứu trạng thái và dùng idempotency.
- **Không kiểm tra trạng thái sau khi gỡ fault:** dịch vụ có thể còn backlog, replica lag hoặc restart loop. Theo dõi đến fully recovered.
- **Bỏ qua hướng mạng:** partition một chiều và hai chiều tạo hành vi khác nhau. Ghi source, destination và direction.
- **Không có stop authority:** khi tác động vượt dự kiến không ai có quyền dừng. Xác định người chịu trách nhiệm trước khi chạy.
- **Suy rộng kết quả:** một call-level test pass không chứng minh container hoặc zone failover. Kết luận phải gắn với mức đã thử.

## 14. Checklist chọn và chạy mức fault

- [ ] Failure cần kiểm tra và giả thuyết được mô tả rõ.
- [ ] Mức call, process, container hoặc network phù hợp với cơ chế cần xác minh.
- [ ] Điểm inject, target selector, hướng và phạm vi được xác định.
- [ ] Fault type, cường độ, thời lượng và trigger có thể tái lập.
- [ ] Baseline và trạng thái dữ liệu ban đầu được lưu.
- [ ] Chỉ một fault chính được inject trong lần chạy đơn.
- [ ] Có run ID, fault ID và telemetry tại điểm inject.
- [ ] SLI, metric, log, trace và transaction state được thu thập.
- [ ] Blast radius, giới hạn tải và điều kiện dừng được phê duyệt.
- [ ] Có người theo dõi và người có quyền dừng.
- [ ] Phương pháp tắt injector và runbook phục hồi đã được xác minh.
- [ ] Sau khi gỡ fault, process/container/network và dependency trở lại đúng trạng thái.
- [ ] Giao dịch, message, queue và dữ liệu được đối soát.
- [ ] RTO/RPO và service restored/fully recovered được ghi theo tiêu chí.
- [ ] Kết luận nêu rõ mức fault đã thử và giới hạn suy rộng.

Chọn đúng mức gây lỗi giúp thí nghiệm trả lời đúng câu hỏi. Call-level kiểm tra phản ứng tại ranh giới lời gọi; process-level kiểm tra crash, trạng thái đang xử lý và restart; container-level kiểm tra vòng đời workload và orchestration; network-level kiểm tra giao tiếp, timeout và partition. Khi bắt đầu từ fault hẹp, giữ phạm vi có kiểm soát, ghi bằng chứng ở cả điểm inject lẫn ranh giới nghiệp vụ và đối soát sau phục hồi, nhóm có thể đánh giá cơ chế chịu lỗi một cách rõ ràng và tái lập.
