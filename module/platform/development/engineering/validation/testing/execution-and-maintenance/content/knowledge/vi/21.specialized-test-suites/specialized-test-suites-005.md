# Điều phối khởi tạo, khôi phục trong kiểm thử độ tin cậy

Kiểm thử độ tin cậy không chỉ xác nhận hệ thống hoạt động khi mọi dependency đều khỏe. Nó còn kiểm tra cách dịch vụ khởi động, phát hiện trạng thái chưa sẵn sàng, chịu lỗi, phục hồi và tiếp tục xử lý đúng sau khi sự cố kết thúc. Nếu test bắt đầu trước khi môi trường ổn định hoặc xác nhận phục hồi chỉ bằng việc process chạy lại, kết quả dễ bị sai lệch.

Một kịch bản reliability test cần có bộ điều phối quản lý vòng đời rõ ràng: chuẩn bị baseline, khởi tạo dependency theo quan hệ phụ thuộc, chờ readiness, thực hiện hành động gây lỗi trong phạm vi cho phép, quan sát phản ứng, khôi phục và xác minh các invariant nghiệp vụ. Mỗi bước có timeout, điều kiện chuyển trạng thái, bằng chứng và hành động bù khi thất bại.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, điều phối khởi tạo và khôi phục giúp các kịch bản kiểm thử độ tin cậy có thể lặp lại, đo được thời gian phục hồi và truy vết được tác động của lỗi. Bài học này trình bày cách thiết kế lifecycle orchestration cho môi trường kiểm thử tích hợp, hệ thống phân tán và pipeline CI/CD.

## 1. Mục tiêu của điều phối trong reliability test

Điều phối (orchestration) là việc quản lý thứ tự, trạng thái, thời gian và quyền sở hữu của các thành phần tham gia một kịch bản kiểm thử. Nó có thể điều khiển service, container, database, broker, mock server, fault injector, workload generator và bộ thu thập bằng chứng.

Một bộ điều phối cần trả lời:

- Thành phần nào phải khởi động trước thành phần nào?
- Khi nào một service thực sự sẵn sàng nhận traffic?
- Điều kiện nào cho phép bắt đầu workload hoặc fault injection?
- Khi lỗi xảy ra, hệ thống cần giữ lại trạng thái nào để điều tra?
- Khôi phục bằng restart, failover, rollback hay restore?
- Tiêu chí nào chứng minh hệ thống đã phục hồi về trạng thái chấp nhận được?
- Nếu chính bộ điều phối hoặc runner gặp lỗi, ai sẽ cleanup tài nguyên còn lại?

Mục tiêu cuối cùng không chỉ là làm cho test pass. Test cần chứng minh hệ thống đáp ứng các mục tiêu đã định, chẳng hạn duy trì chức năng thiết yếu khi một dependency mất kết nối, khôi phục trong giới hạn RTO và không mất dữ liệu vượt quá RPO.

## 2. Phân biệt startup, readiness, liveness và recovery

Các tín hiệu vòng đời có ý nghĩa khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Startup | Process/container đã bắt đầu chạy chưa? | PID tồn tại, container ở trạng thái running |
| Readiness | Service có thể nhận loại traffic cần kiểm thử chưa? | API báo ready, schema đã migrate |
| Liveness | Process có còn hoạt động và tiến triển không? | Health endpoint không bị deadlock |
| Dependency health | Các dependency bắt buộc có đáp ứng không? | Database query, broker metadata request thành công |
| Business readiness | Hệ thống đã sẵn sàng xử lý nghiệp vụ cần test chưa? | Có thể tạo order và nhận kết quả hợp lệ |
| Recovery | Sau sự cố, chức năng và dữ liệu đã trở lại trạng thái chấp nhận được chưa? | Request thành công, backlog được xử lý, invariant dữ liệu đúng |

Process đang chạy không đồng nghĩa service đã sẵn sàng. Một API có thể mở port nhưng chưa kết nối database, chưa nạp cache hoặc chưa hoàn thành migration. Tương tự, health endpoint có thể trả 200 trong khi luồng nghiệp vụ quan trọng vẫn lỗi.

Kubernetes phân biệt startup, readiness và liveness probe. Startup probe cho ứng dụng thời gian khởi động; readiness quyết định pod có nên nhận traffic; liveness phát hiện container cần được khởi động lại. Không dùng liveness để phản ứng với mọi dependency outage, vì restart liên tục có thể làm sự cố nặng hơn. Hãy chọn probe theo điều kiện mà nó thực sự cần xác minh.

## 3. Xác định mục tiêu và tiêu chí pass trước khi chạy

Một reliability test cần mô tả rõ sự cố giả lập, phạm vi tác động, hành vi mong đợi và điều kiện phục hồi.

Ví dụ một kịch bản kiểm tra database failover:

- Baseline: API tạo và truy vấn record thành công.
- Fault: primary database mất khả năng phục vụ trong môi trường test cô lập.
- Expected behavior: ứng dụng phát hiện lỗi, chuyển sang replica/primary mới theo cơ chế đã cấu hình.
- Recovery criteria: API tiếp tục xử lý request, dữ liệu đã commit còn nguyên, không phát sinh record trùng ngoài hợp đồng.
- Time objective: thời gian phục hồi không vượt RTO đã định.
- Evidence: thời điểm fault, health transition, failover event, request result, database role và reconciliation report.

Không bắt đầu bằng câu “service phải tự phục hồi”. Chuyển yêu cầu thành assertion có thể quan sát: endpoint nào phải hoạt động, request nào được chấp nhận, dữ liệu nào phải còn, backlog nào phải về ngưỡng và thời gian được đo từ mốc nào.

## 4. Thiết kế lifecycle của một kịch bản

Một lifecycle phổ biến:

~~~mermaid
flowchart TD
    A["Create run and ownership metadata"] --> B["Preflight and baseline checks"]
    B --> C["Start dependencies in order"]
    C --> D["Wait for readiness gates"]
    D --> E["Run baseline workload"]
    E --> F["Capture baseline evidence"]
    F --> G["Inject bounded fault"]
    G --> H["Observe degraded behavior"]
    H --> I["Trigger or await recovery"]
    I --> J["Wait for recovery gates"]
    J --> K["Verify data and business invariants"]
    K --> L["Capture final evidence"]
    L --> M["Cleanup run-owned resources"]
    M --> N["Publish execution summary"]
~~~

Mỗi bước cần có input và output xác định, owner chịu trách nhiệm, deadline riêng và deadline tổng, điều kiện hoàn tất, failure category, diagnostics cần thu thập và hành động bù hoặc cleanup.

Bộ điều phối không nên coi mọi lỗi là cùng một loại. Startup timeout, dependency unavailable, assertion failure, recovery timeout và cleanup failure cần được ghi riêng để người vận hành biết phần nào của lifecycle đã không đạt.

## 5. Xác định dependency graph và thứ tự khởi tạo

Hệ thống phân tán thường có quan hệ phụ thuộc. Ví dụ API phụ thuộc database và broker; worker phụ thuộc broker; gateway phụ thuộc API; test workload phụ thuộc gateway.

Biểu diễn quan hệ này thành directed acyclic graph (DAG) nếu không có dependency cycle:

~~~text
Database ───────┐
                ├──> API service ───> Gateway ───> Test workload
Message broker ─┘          │
                           └──> Background worker
Mock provider ────────────────────────────────┘
~~~

Khởi động theo thứ tự topo: dependency nền tảng trước, service phụ thuộc sau, workload cuối cùng. Các dependency độc lập có thể khởi động song song, nhưng chỉ chuyển sang bước tiếp theo khi các readiness gate cần thiết đã pass.

Nếu dependency graph có vòng phụ thuộc, cần giải quyết bằng bootstrap mode, service discovery, delayed initialization hoặc một thành phần điều phối trung gian. Không giải quyết vòng lặp bằng sleep dài vì thứ tự và thời gian khởi động vẫn không được bảo đảm.

## 6. Preflight trước khi khởi tạo

Preflight xác nhận môi trường đủ điều kiện để chạy kịch bản và không còn trạng thái từ run trước gây nhiễu.

Kiểm tra tối thiểu:

- Run ID, commit/build ID, test suite revision và environment đã được cấp.
- Quyền tạo/xóa resource đúng namespace.
- Port, volume, schema, queue, tenant và test account chưa bị run khác chiếm.
- Image, binary và dependency version đúng với cấu hình.
- Secret được cấp từ nguồn quản lý, không ghi vào log.
- Fault injector trỏ đúng target trong môi trường test.
- Clock/time synchronization đủ phù hợp để đo thứ tự sự kiện.
- Log collector và artifact storage sẵn sàng.
- Không có job cũ còn giữ lock hoặc tài nguyên của cùng namespace.

Nếu preflight không đạt, dừng trước khi gây lỗi. Không tự động reset môi trường dùng chung để “làm sạch”; chỉ cleanup resource mà run hiện tại sở hữu hoặc chuyển cho owner xử lý.

## 7. Tạo run context và resource namespace

Mỗi lần chạy cần một context chứa định danh và cấu hình bất biến:

~~~yaml
run:
  id: REL-RUN-241
  build: 4.8.0-rc2
  commit: 8f31a2c
  environment: reliability-test
  worker: worker-02
  scenario: database-primary-failover

resources:
  namespace: qa-rel-run-241
  database_schema: qa_rel_run_241
  queue_prefix: qa.rel-run-241
  artifact_prefix: reliability/REL-RUN-241

timeouts:
  startup_seconds: 120
  readiness_seconds: 90
  fault_observation_seconds: 45
  recovery_seconds: 180
  cleanup_seconds: 60
~~~

Đây là cấu hình minh họa, không chứa credential. Mọi resource tạo ra cần được gắn run ID hoặc owner label. Cấu hình được chụp vào metadata khi bắt đầu để các bước sau không tự đọc lại một giá trị mutable khác giữa chừng.

Không dùng namespace chỉ dựa trên branch name. Hai commit hoặc hai worker trên cùng branch có thể chạy song song. Dùng run ID, worker ID hoặc một ID duy nhất do CI cấp.

## 8. Khởi tạo theo dependency graph

Bộ điều phối nên thực hiện các dependency độc lập song song, còn dependency có quan hệ phải chờ theo thứ tự.

Ví dụ:

1. Tạo network, volume và namespace.
2. Khởi động database và message broker.
3. Chờ database nhận truy vấn và broker nhận metadata request.
4. Chạy migration/seed theo đúng version.
5. Khởi động service API và worker.
6. Chờ readiness của API và worker.
7. Khởi động gateway, mock provider và telemetry collector.
8. Chạy smoke transaction.
9. Chỉ sau khi smoke transaction pass mới cho phép fault injection.

Không coi lệnh start trả về thành công là readiness. Lệnh start chỉ xác nhận yêu cầu khởi tạo đã được chấp nhận. Bộ điều phối cần kiểm tra trạng thái thực tế của dependency và service.

Nếu một dependency không thể khởi tạo, dừng các nhánh phụ thuộc vào nó, giữ diagnostics và cleanup các resource đã cấp theo dependency graph ngược.

## 9. Readiness gate nhiều tầng

Một readiness gate nên xác minh đủ điều kiện mà bước kế tiếp cần, không chỉ kiểm tra một port.

Có thể chia thành các tầng:

1. **Process gate:** process/container tồn tại và không restart loop.
2. **Network gate:** DNS, port và TLS handshake hoạt động.
3. **Dependency gate:** database, broker, cache hoặc provider đáp ứng.
4. **Application gate:** health endpoint báo ready và không còn startup task bắt buộc.
5. **Business gate:** một giao dịch smoke nhỏ hoàn tất và dữ liệu được đọc lại đúng.
6. **Observability gate:** log/metric/event collector nhận được dữ liệu của run.

Không phải test nào cũng cần toàn bộ tầng. Chọn gate theo mục tiêu của scenario. Ví dụ test failover database cần kiểm tra role/replication state trước khi tạo workload, trong khi test startup degradation có thể cố ý bắt đầu workload khi một dependency chưa ready.

Readiness gate phải là điều kiện quan sát được, có timeout và có thông báo cụ thể khi thất bại.

## 10. Chờ readiness bằng polling có deadline

Sleep cố định tạo ra hai vấn đề: chờ lâu hơn cần thiết khi service lên nhanh, hoặc bắt đầu test quá sớm khi service lên chậm. Dùng polling với deadline tổng và khoảng chờ có backoff.

Pseudocode:

~~~java
long deadlineNanos = System.nanoTime() + startupTimeout.toNanos();
long delayMs = 200;

while (true) {
    long remainingNanos = deadlineNanos - System.nanoTime();

    if (remainingNanos <= 0) {
        throw new StartupTimeoutException(serviceName);
    }

    ReadinessResult result = probe.check(
        Duration.ofNanos(Math.min(
            remainingNanos, Duration.ofSeconds(3).toNanos()
        ))
    );

    if (result.isReady()) {
        return;
    }

    if (result.isPermanentFailure()) {
        throw new StartupException(result.reason());
    }

    long waitNanos = Math.min(
        TimeUnit.MILLISECONDS.toNanos(delayMs),
        Math.max(1L, deadlineNanos - System.nanoTime())
    );
    TimeUnit.NANOSECONDS.sleep(waitNanos);
    delayMs = Math.min(delayMs * 2, 2000);
}
~~~

Đây là pseudocode Java, giả định đã import Duration và TimeUnit. Probe phải áp dụng request timeout được truyền vào để một lần kiểm tra không vượt deadline. Dùng System.nanoTime cho elapsed time để việc điều chỉnh wall clock không làm lệch deadline; nếu thread bị interrupt, chuyển tín hiệu đó thành cancellation của phase và giữ nguyên trạng thái interrupt theo quy ước của runner. Trong triển khai thực tế, ghi lại từng trạng thái probe, thời gian phản hồi và failure reason. Không retry vô hạn hoặc tăng startup timeout chỉ để pipeline xanh.

## 11. Health check trong Docker Compose và Kubernetes

Docker Compose có thể dùng healthcheck để xác định container đã đạt điều kiện kiểm tra; dependency có thể khai báo **condition: service_healthy** để chờ service được đánh dấu healthy trước khi khởi động service phụ thuộc.

~~~yaml
services:
  database:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test_user -d test_db"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    build: .
    depends_on:
      database:
        condition: service_healthy
~~~

Healthcheck cần xác minh điều kiện thực sự cần cho API. **pg_isready** kiểm tra PostgreSQL có chấp nhận kết nối hay không; nó không chứng minh schema migration, quyền truy cập hoặc dữ liệu seed đã sẵn sàng. Những điều kiện đó cần gate bổ sung ở application/test harness.

Trong Kubernetes:

- Startup probe cho ứng dụng thời gian hoàn tất khởi động.
- Readiness probe quyết định pod có nhận traffic qua Service hay không.
- Liveness probe phát hiện container cần restart khi process không còn hoạt động đúng.

Readiness không nên phụ thuộc tất cả hệ thống bên ngoài theo cách khiến toàn bộ pod bị loại khỏi traffic trong một outage mà ứng dụng được thiết kế để degrade gracefully. Probe phải phản ánh đúng chính sách vận hành của service.

## 12. Baseline trước khi đưa lỗi vào

Baseline là trạng thái tham chiếu để so sánh hành vi trước, trong và sau fault injection.

Trước khi gây lỗi:

- Gửi một workload đại diện cho chức năng cần kiểm tra.
- Ghi throughput, latency và error rate.
- Kiểm tra database replication/role và broker consumer lag nếu liên quan.
- Lưu số lượng record, checksum hoặc business invariant cần đối chiếu.
- Ghi health status của từng service.
- Xác nhận collector đã nhận log, metric và trace.
- Xác nhận không còn lỗi setup hoặc cleanup từ bước trước.

Baseline cần đủ ổn định trong một khoảng thời gian hoặc số request đã định. Nếu baseline đã lỗi, không tiếp tục fault injection vì sẽ không phân biệt được lỗi có sẵn với tác động của fault.

## 13. Lập kế hoạch fault injection có giới hạn

Fault injection phải là một bước có chủ đích, có target, duration, blast radius và điều kiện dừng.

Mô tả fault bằng cấu hình:

~~~yaml
fault:
  id: FAULT-DB-01
  type: database-primary-unavailable
  target: database-primary
  duration_seconds: 30
  scope: test-namespace-only
  expected_behavior:
    - api-degrades-with-bounded-errors
    - failover-starts
  abort_if:
    - target-outside-test-namespace
    - unrelated-service-error-rate-exceeds-threshold
    - control-plane-unreachable
~~~

Chỉ chạy fault trên môi trường được cấp riêng hoặc có cơ chế giới hạn target đáng tin cậy. Xác minh target bằng resource ID/label trước khi thực thi. Không dùng tên service chung nếu có thể trỏ nhầm production hoặc môi trường của nhóm khác.

Đặt abort condition độc lập với test assertion. Nếu lỗi vượt blast radius, bộ điều phối phải dừng fault injection và chuyển sang recovery/cleanup khẩn cấp.

## 14. Đồng bộ workload và fault injection

Fault cần được đưa vào đúng cửa sổ đo lường. Nếu fault xảy ra trước khi workload bắt đầu, test có thể không đo được hành vi degrade. Nếu workload kết thúc trước fault, scenario không có giá trị.

Một trình tự:

1. Chờ readiness gates pass.
2. Bắt đầu workload và xác nhận lưu lượng ổn định.
3. Ghi baseline window.
4. Đánh dấu fault start event.
5. Kích hoạt fault.
6. Tiếp tục workload trong observation window.
7. Ghi fault end event.
8. Bắt đầu hoặc chờ recovery.
9. Tiếp tục workload qua recovery window.
10. Dừng workload và tổng hợp kết quả.

Mỗi request nên mang run ID, scenario ID và correlation ID để phân biệt request trước fault, trong fault và sau recovery. Dùng monotonic clock để đo duration trong runner; đồng bộ timestamp UTC để nối log từ nhiều service.

## 15. Phân biệt degraded mode và total outage

Không phải mọi reliability test đều kỳ vọng hệ thống tiếp tục phục vụ toàn bộ chức năng. Một số chức năng có thể bị giới hạn khi dependency mất.

Ví dụ:

- Khi cache mất, API có thể truy vấn database chậm hơn nhưng vẫn trả dữ liệu đúng.
- Khi broker mất, API có thể từ chối command cần publish event hoặc ghi vào transactional outbox để gửi sau.
- Khi dịch vụ khuyến nghị mất, luồng mua hàng cốt lõi vẫn có thể hoạt động.
- Khi một replica mất, traffic được chuyển sang replica khác.

Kịch bản cần định nghĩa chức năng thiết yếu, chức năng có thể degrade và lỗi được chấp nhận. Assertion nên đo error budget trong fault window, không chỉ yêu cầu mọi request đều thành công.

Không coi fallback là thành công nếu nó trả dữ liệu stale hoặc bỏ mất side effect mà hợp đồng nghiệp vụ yêu cầu.

## 16. Lựa chọn chiến lược recovery

Recovery action phụ thuộc loại lỗi và kiến trúc hệ thống.

| Recovery strategy | Tác động | Điều cần xác minh |
|---|---|---|
| Restart process/container | Khởi tạo lại process | Readiness, state khôi phục, không restart loop |
| Recreate instance | Tạo instance mới | Config/volume/identity đúng |
| Failover | Chuyển sang replica/leader khác | Role mới, replication lag, write availability |
| Rollback | Quay về version/config trước | Compatibility và dữ liệu đã ghi |
| Restore backup/snapshot | Phục hồi dữ liệu từ bản sao | RPO, consistency và thời gian restore |
| Replay message/event | Xử lý lại backlog | Idempotency, ordering và duplicate handling |
| Rebuild cache/index | Tái tạo derived state | Dữ liệu nguồn đúng và cache warm-up |
| Compensating action | Hoàn tác nghiệp vụ bằng hành động bù | Business invariant và audit trail |

Không mặc định restart là recovery. Restart có thể làm mất in-memory state, kích hoạt replay hoặc tạo duplicate side effect. Test cần xác minh kết quả sau recovery, không chỉ xác nhận lệnh restart trả về thành công.

## 17. Recovery orchestration theo state machine

Recovery nên có trạng thái riêng và điều kiện chuyển rõ:

~~~mermaid
stateDiagram-v2
    [*] --> Healthy
    Healthy --> FaultInjected
    FaultInjected --> Degraded: observe expected impact
    Degraded --> RecoveryRequested: fault removed or action triggered
    RecoveryRequested --> Recovering: recovery accepted
    Recovering --> Verifying: components report ready
    Verifying --> Recovered: business and data checks pass
    Verifying --> RecoveryFailed: invariant or deadline failed
    Recovering --> RecoveryFailed: recovery timeout
    RecoveryFailed --> ManualIntervention
    Recovered --> [*]
~~~

Mỗi transition cần event, timestamp, actor và evidence reference. Không chuyển từ Recovering sang Recovered chỉ vì container ở trạng thái running. Cần pass các recovery gate về dependency, business operation, dữ liệu và backlog.

Nếu recovery action có thể chạy lại, thiết kế idempotent. Nếu không idempotent, bộ điều phối phải kiểm tra trạng thái hiện tại trước khi phát lệnh lần nữa.

## 18. Readiness sau recovery khác readiness ban đầu

Sau recovery, service có thể trả health 200 nhưng vẫn còn backlog, cache lạnh, replica chưa đồng bộ hoặc worker chưa xử lý hết event. Recovery gate cần kiểm tra cả trạng thái phục vụ lẫn trạng thái ổn định.

Ví dụ các gate:

- Instance mới đã được đăng ký trong service discovery.
- Readiness probe pass liên tục trong số lần hoặc khoảng thời gian quy định.
- Database primary/leader đúng role và replication lag dưới ngưỡng.
- Broker consumer group hoạt động, backlog giảm theo hướng mong đợi.
- Cache/index được warm hoặc có thể rebuild an toàn.
- API smoke transaction hoàn tất.
- Không có duplicate hoặc missing business event.
- Error rate và latency trở lại ngưỡng chấp nhận.
- Không còn recovery task hoặc migration bắt buộc đang chạy.

Có thể yêu cầu readiness ổn định qua một observation window thay vì chỉ một probe thành công. Ngưỡng phải phù hợp SLA và đặc tính hệ thống; không chờ “mọi metric bằng 0” nếu đó không phải điều kiện thực tế.

## 19. Đo RTO và RPO

RTO (Recovery Time Objective) là mục tiêu thời gian tối đa để khôi phục dịch vụ sau sự cố. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu.

Trong test, cần xác định mốc đo:

- Fault start: thời điểm lỗi thực sự được áp dụng.
- Detection time: thời điểm hệ thống phát hiện lỗi.
- Recovery start: thời điểm recovery được kích hoạt.
- Service restored: thời điểm chức năng cần thiết hoạt động lại.
- Stable recovery: thời điểm hệ thống duy trì trạng thái ổn định theo gate.
- Data recovery point: mốc dữ liệu mới nhất được xác nhận còn tồn tại sau recovery.

Ví dụ:

~~~text
fault_started_at       = 10:00:00
fault_detected_at      = 10:00:08
recovery_started_at    = 10:00:12
service_restored_at    = 10:00:47
stable_recovery_at     = 10:01:05

detection_time         = 8 s
recovery_duration      = 35 s
time_to_stable         = 65 s
~~~

Phải định nghĩa RTO tính đến service restored hay stable recovery. Cả hai có thể được báo cáo để tránh hiểu nhầm. RPO được đo bằng đối chiếu record/event đã xác nhận trước fault với dữ liệu còn lại sau recovery; không suy ra RPO chỉ từ thời gian restart.

## 20. Kiểm tra tính toàn vẹn dữ liệu sau recovery

Một service có thể sẵn sàng nhưng dữ liệu đã mất, trùng hoặc ở trạng thái không nhất quán. Sau recovery, kiểm tra invariant nghiệp vụ:

- Mọi transaction đã xác nhận commit trước fault còn tồn tại.
- Record không bị nhân đôi ngoài semantics được công bố.
- Quan hệ foreign key hoặc aggregate consistency còn hợp lệ.
- Event đã phát có thể đối chiếu với trạng thái nghiệp vụ.
- Không có command được xác nhận nhưng bị mất side effect.
- Outbox/inbox không còn trạng thái pending bất thường.
- Sequence/version không lùi hoặc tạo gap trái hợp đồng.
- Checksum hoặc count theo namespace phù hợp với baseline.

Với eventual consistency, cần đợi tới deadline đã định trước khi kết luận dữ liệu thiếu. Lưu cả thời điểm truy vấn và trạng thái trung gian. Không kéo dài chờ vô hạn để cuối cùng nhận được kết quả đúng.

## 21. Khôi phục backlog và message bất đồng bộ

Sau broker outage hoặc worker restart, message có thể được giao lại, xử lý trùng hoặc nằm trong backlog. Recovery gate nên quan sát:

- Queue depth hoặc consumer lag.
- Số message đang in-flight.
- Redelivery count và dead-letter count.
- Tốc độ xử lý backlog.
- Idempotency key/event ID.
- Thứ tự theo partition/key nếu hệ thống cam kết.
- Trạng thái outbox/inbox và retry queue.

Không chỉ chờ queue depth bằng 0 nếu hệ thống liên tục nhận message mới. Có thể đặt ngưỡng lag, tốc độ drain hoặc thời gian ổn định. Xác minh message quan trọng của test run đã đạt trạng thái terminal và business state tương ứng đúng.

## 22. Failover, leader election và split brain

Với hệ thống có leader/primary, failover cần xác minh node mới thực sự nắm quyền và node cũ không tiếp tục ghi đồng thời.

Các kiểm tra:

- Một leader hợp lệ được bầu theo cơ chế của hệ thống.
- Node cũ bị fencing hoặc mất quyền ghi.
- Client cập nhật endpoint/connection tới leader mới.
- Replication lag và dữ liệu đã commit nằm trong giới hạn.
- Request trong thời gian chuyển đổi có kết quả được phân loại rõ.
- Không có hai writer cùng nhận quyền trong cùng phạm vi dữ liệu.
- Sau khi node cũ trở lại, nó rejoin đúng quy trình và không ghi đè dữ liệu mới.

Không kết luận failover thành công chỉ từ việc node replica được promote. Cần kiểm tra hành vi client và dữ liệu sau khi chuyển đổi. Split brain là lỗi nghiêm trọng cần có assertion riêng nếu kiến trúc có nguy cơ này.

## 23. Rollback và restore cần kiểm soát dữ liệu

Rollback version và restore backup là hai thao tác khác nhau. Rollback đổi code/config; restore đưa dữ liệu về một snapshot hoặc recovery point. Cả hai có thể gây mất thay đổi đã ghi sau checkpoint.

Trước khi chạy:

- Lưu snapshot hoặc baseline theo quy trình test.
- Ghi version/schema và compatibility matrix.
- Xác định dữ liệu nào có thể mất theo RPO.
- Đảm bảo restore target là namespace test.
- Kiểm tra quyền và dung lượng.
- Lưu checksum/manifest của backup.

Sau khi chạy:

- Xác minh schema/version.
- Đối chiếu dữ liệu đã commit.
- Kiểm tra migration có thể chạy tiếp hay không.
- Xác minh service và consumer đọc đúng dữ liệu.
- Ghi rõ record nào được phục hồi, mất hoặc cần replay.

Không restore snapshot vào database dùng chung hoặc production. Dùng environment cô lập và xác minh target identity trước lệnh restore.

## 24. Recovery của chính test harness và orchestrator

Bộ điều phối cũng có thể crash, timeout hoặc mất kết nối. Nếu toàn bộ lifecycle chỉ tồn tại trong memory của runner, runner mất sẽ làm mất trạng thái resource và bước recovery.

Thiết kế controller bền vững cần:

- Lưu run state và resource ID vào store bên ngoài.
- Ghi event sau mỗi transition quan trọng.
- Dùng lease/heartbeat cho resource owner.
- Cho phép resume từ checkpoint đã xác minh.
- Đặt deadline cho từng phase và toàn run.
- Phân biệt retry transition với tạo resource mới.
- Có janitor xử lý resource mồ côi khi lease hết hạn.
- Lưu artifact liên tục thay vì đợi cuối run.

Khi resume, đọc trạng thái thực tế của resource trước khi lặp lại lệnh create/start/restore. Không giả định lệnh trước thất bại chỉ vì runner không nhận được response; resource có thể đã được tạo thành công.

## 25. Idempotency, ownership và fencing trong orchestration

Các thao tác orchestration có thể bị gửi lại do network timeout hoặc runner retry. Vì vậy, create/start/stop/cleanup cần có semantics rõ.

- Dùng run ID làm idempotency key cho thao tác tạo resource.
- Ghi resource ID ngay sau khi tạo.
- Kiểm tra resource đã tồn tại trước khi tạo lại.
- Chỉ owner hiện tại được phép stop/delete resource.
- Dùng lease có expiry để tránh owner bị mất vẫn giữ quyền.
- Dùng fencing token/version nếu stale controller có thể tiếp tục ghi.
- Cleanup theo ID hoặc label đầy đủ, không theo tên rộng.
- Lưu action result và retry count.

Idempotent cleanup cho phép gọi lại khi runner không chắc lệnh xóa đã thành công. Tuy nhiên, “resource không tồn tại” chỉ được coi là thành công khi đã xác minh đúng target và không có resource khác cùng tên do owner khác tạo.

## 26. Thu thập observability xuyên suốt lifecycle

Một reliability run cần nối được sự kiện từ bộ điều phối tới service và dependency.

Metadata nên có:

- run_id, scenario_id, phase và attempt.
- commit/build/image digest.
- environment và resource namespace.
- fault_id, target và thời điểm bắt đầu/kết thúc.
- service instance, pod/container ID và node.
- correlation ID, trace ID và request ID.
- recovery action, actor và kết quả.
- readiness probe result và health transition.
- artifact reference và cleanup summary.

Thu thập log, metric, trace và event. Các metric quan trọng có thể gồm startup duration, readiness duration, detection time, error rate, latency, restart count, failover duration, replication lag, queue lag, recovery duration và orphan resource count.

Không ghi secret, token hoặc payload nhạy cảm. Redact ở collector trước khi lưu artifact. Dùng UTC timestamp để liên kết hệ thống, đồng thời dùng monotonic clock tại runner để đo elapsed duration.

## 27. Dừng khẩn cấp và abort condition

Fault injection cần có điều kiện abort độc lập với assertion của test. Dừng fault ngay khi:

- Target không còn nằm trong namespace được cấp.
- Control plane hoặc fault injector mất khả năng xác định target.
- Lỗi lan sang service ngoài phạm vi.
- Error rate hoặc latency vượt ngưỡng an toàn đã định.
- Data loss hoặc corruption vượt giới hạn cho phép.
- Recovery không bắt đầu trong thời hạn.
- Có dấu hiệu split brain hoặc nhiều writer.
- Bộ điều phối mất quyền kiểm soát tài nguyên.

Abort flow nên ngừng fault, kích hoạt recovery action an toàn, thu diagnostics và ghi trạng thái ABORTED hoặc SAFETY_STOP. Không đánh dấu pass chỉ vì hệ thống cuối cùng hoạt động lại; scenario đã bị dừng vì điều kiện an toàn không đạt.

## 28. Cleanup sau kịch bản

Cleanup cần chạy cả khi test pass, fail, timeout hoặc abort.

Thứ tự tham khảo:

1. Ngừng workload generator.
2. Gỡ fault injection và xác minh target trở lại bình thường.
3. Chờ operation đang xử lý đạt trạng thái terminal hoặc ghi nhận pending.
4. Thu diagnostics cuối trước khi xóa dependency.
5. Đóng consumer, subscription, connection và listener.
6. Xóa resource thuộc run theo dependency graph ngược.
7. Xác minh resource đã được giải phóng.
8. Lưu cleanup summary và ID còn sót.
9. Đóng log/trace collector.
10. Tổng hợp execution summary.

Không xóa database hoặc queue trước khi thu bằng chứng cần thiết. Nếu cleanup lỗi, giữ test result làm kết quả chính và ghi cleanup failure riêng. Dùng TTL/janitor để xử lý resource còn lại nếu runner đã mất.

## 29. Ví dụ orchestration end-to-end

Một kịch bản kiểm tra worker phục hồi sau broker outage có thể chạy như sau:

1. Tạo run context, namespace broker và database schema riêng.
2. Khởi động database và broker; chờ readiness.
3. Khởi động API và worker; xác minh consumer subscription đã active.
4. Gửi baseline command và xác nhận business record cùng event tương ứng.
5. Bắt đầu workload ổn định và lưu queue lag, latency, error rate.
6. Dừng broker trong phạm vi test namespace theo fault plan.
7. Tiếp tục gửi request theo hợp đồng degrade đã định; ghi nhận accepted/rejected rõ ràng.
8. Khởi động lại broker hoặc chuyển sang node dự phòng theo scenario.
9. Chờ broker readiness, consumer reconnect và backlog bắt đầu drain.
10. Xác minh event quan trọng được xử lý, không mất record đã commit và duplicate được xử lý theo idempotency contract.
11. Đợi lag/error rate trở về ngưỡng ổn định trong recovery window.
12. Thu thập log, metric, trace và cleanup resource của run.

Kịch bản cần phân biệt command được API xác nhận trước outage với command bị từ chối trong outage. Chỉ những thao tác đã được chấp nhận theo hợp đồng mới được dùng để đánh giá data loss. Nếu API trả 202, phải theo dõi operation tới trạng thái terminal thay vì coi accepted là completed.

## 30. Những lỗi thường gặp

**Chỉ đợi container running:** test bắt đầu khi service chưa sẵn sàng. Dùng readiness gate theo dependency và business flow.

**Dùng sleep cố định:** thời gian khởi động thay đổi theo tải. Poll có deadline và ghi trạng thái probe.

**Dùng liveness để kiểm tra dependency:** dependency outage làm container restart liên tục. Phân biệt liveness và readiness.

**Khởi động service trước dependency:** startup race làm test flaky. Dùng dependency graph và readiness gate.

**Gây fault trước baseline:** không có trạng thái tham chiếu để so sánh. Xác minh baseline trước injection.

**Fault target không giới hạn:** có thể ảnh hưởng môi trường khác. Kiểm tra namespace/owner và abort condition.

**Coi restart là recovery:** process chạy lại nhưng dữ liệu hoặc backlog chưa đúng. Kiểm tra business invariant và recovery gate.

**Không đo RTO/RPO:** không thể đánh giá mục tiêu phục hồi. Xác định mốc đo và dữ liệu tham chiếu trước khi test.

**Retry recovery action mù quáng:** tạo resource trùng hoặc làm sai trạng thái. Kiểm tra actual state và idempotency trước khi lặp.

**Bỏ qua worker backlog:** API đã healthy nhưng event chưa được xử lý. Kiểm tra consumer lag và trạng thái nghiệp vụ.

**Không bảo vệ khỏi split brain:** node cũ tiếp tục ghi sau failover. Kiểm tra fencing và quyền leader.

**Orchestrator crash làm mất resource ID:** không thể cleanup hoặc resume. Lưu run state và resource metadata bên ngoài process.

**Cleanup trước diagnostics:** mất bằng chứng. Thu log/metric/trace trước khi xóa resource.

## 31. Checklist điều phối khởi tạo và khôi phục

**Trước khi chạy**

- [ ] Xác định mục tiêu reliability, expected behavior và pass criteria.
- [ ] Có run ID, scenario ID, commit/build và namespace riêng.
- [ ] Vẽ dependency graph và thứ tự startup.
- [ ] Xác định startup/readiness/liveness/business gate.
- [ ] Cấu hình timeout từng phase và deadline tổng.
- [ ] Xác minh target fault injector và abort condition.
- [ ] Chụp baseline data, health, latency và error rate.
- [ ] Xác nhận log/metric/trace collector sẵn sàng.

**Trong khởi tạo và fault**

- [ ] Start dependency theo thứ tự và chờ readiness thực tế.
- [ ] Chạy smoke transaction trước fault injection.
- [ ] Ghi fault start/end và target identity.
- [ ] Giới hạn blast radius và theo dõi abort threshold.
- [ ] Gắn run/correlation ID vào request và event.
- [ ] Thu thập degraded behavior trong observation window.

**Trong recovery**

- [ ] Ghi recovery action, actor và thời điểm bắt đầu.
- [ ] Xác minh process, dependency và business readiness.
- [ ] Đo RTO theo mốc đã định nghĩa.
- [ ] Đối chiếu dữ liệu để đánh giá RPO.
- [ ] Kiểm tra duplicate, missing event, backlog và replication lag.
- [ ] Chờ trạng thái ổn định trong recovery window.

**Sau khi chạy**

- [ ] Thu diagnostics trước cleanup.
- [ ] Dừng workload và gỡ fault.
- [ ] Cleanup đúng resource owner theo thứ tự ngược.
- [ ] Xác minh không còn process, subscription, lock hoặc resource mồ côi.
- [ ] Lưu artifact manifest, recovery timeline và cleanup summary.
- [ ] Phân loại startup, fault, recovery và cleanup failure riêng biệt.

## 32. Nguyên tắc vận hành

Điều phối khởi tạo và khôi phục trong kiểm thử độ tin cậy cần duy trì các nguyên tắc sau:

1. **Lifecycle có trạng thái:** mọi phase có input, output, owner, deadline và điều kiện chuyển.
2. **Dependency có thứ tự:** khởi động theo graph và chỉ tiếp tục sau readiness gate phù hợp.
3. **Readiness có ý nghĩa:** phân biệt process, dependency, application và business readiness.
4. **Baseline trước fault:** xác nhận hệ thống ổn định và có dữ liệu tham chiếu.
5. **Fault có giới hạn:** target, duration, blast radius và abort condition được xác minh.
6. **Recovery có tiêu chí:** restart/failover/restore phải qua gate về chức năng và dữ liệu.
7. **RTO/RPO đo được:** định nghĩa mốc thời gian và điểm dữ liệu trước khi chạy.
8. **Orchestration có thể tiếp tục an toàn:** lưu state, resource ID, lease và action result.
9. **Bằng chứng xuyên suốt:** log, metric, trace và event được liên kết với run/scenario.
10. **Cleanup theo ownership:** thu diagnostics trước, chỉ xóa resource do run sở hữu và xác minh sau cleanup.

Khi startup, fault injection và recovery được điều phối bằng trạng thái cùng điều kiện quan sát được, reliability test có thể tái hiện cùng kịch bản, đo được thời gian phục hồi và chứng minh dữ liệu còn đúng sau sự cố. Điều đó giúp nhóm phân biệt lỗi khởi tạo, lỗi khi degrade, lỗi phục hồi và lỗi cleanup, đồng thời đưa ra quyết định bảo trì dựa trên bằng chứng của từng lần chạy.
