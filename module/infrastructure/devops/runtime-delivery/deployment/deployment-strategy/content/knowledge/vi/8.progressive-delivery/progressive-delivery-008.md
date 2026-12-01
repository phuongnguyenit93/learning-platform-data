# Quản lý trạng thái quy trình khi người điều phối hoặc controller khởi động lại

**Chương: Phát hành tăng dần**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Progressive Delivery điều phối một bản phát hành qua nhiều bước: triển khai phiên bản mới, chuyển một phần traffic, quan sát chỉ số, chờ phê duyệt, tăng tỷ lệ traffic, hoàn tất hoặc rollback. Quy trình có thể kéo dài từ vài phút đến nhiều giờ và thường phụ thuộc vào nhiều hệ thống như Kubernetes API, ingress, service mesh, metrics provider, hệ thống phê duyệt và CI/CD orchestrator.

Nếu người điều phối hoặc controller khởi động lại giữa chừng, quy trình phải tiếp tục từ trạng thái đã lưu và trạng thái thực tế của hệ thống. Một controller mới không được giả định rằng các thao tác trước đó chưa xảy ra; cũng không được lặp lại side effect một cách mù quáng. Bài học này trình bày cách lưu checkpoint bền vững, khôi phục bằng reconciliation, xử lý thao tác lặp, phối hợp nhiều replica controller và xác minh rollback sau khi tiến trình khởi động lại.

## 1. Vì sao quy trình phát hành cần trạng thái bền vững?

Một quy trình Progressive Delivery có thể đi qua các bước:

1. Tạo workload phiên bản mới.
2. Chờ Pod Ready và đạt điều kiện Available.
3. Chuyển traffic đến Canary ở tỷ lệ nhỏ.
4. Thu thập metrics và chạy Analysis.
5. Tạm dừng để chờ thời gian quan sát hoặc phê duyệt.
6. Tăng traffic theo từng bước.
7. Chuyển toàn bộ traffic sang phiên bản mới.
8. Giữ phiên bản cũ trong cửa sổ rollback rồi kết thúc release.

Trong khi quy trình đang chạy, tiến trình điều phối có thể bị restart vì nâng cấp, lỗi bộ nhớ, node mất kết nối, Pod bị reschedule hoặc leader controller thay đổi. Nếu tiến trình chỉ lưu vị trí bước hiện tại trong RAM, toàn bộ thông tin đó sẽ mất khi process kết thúc.

Ví dụ: controller đã gọi load balancer chuyển Canary từ 10% lên 25%, nhưng bị crash trước khi ghi nhận bước mới. Khi controller chạy lại, nó có thể thấy trạng thái nội bộ vẫn là 10%. Nếu gửi lại lệnh tăng traffic mà không kiểm tra trạng thái thực tế, hệ thống có thể thực hiện sai hoặc phát sinh một lần chuyển không mong muốn.

Trạng thái quy trình cần được lưu ở nơi tồn tại độc lập với vòng đời của process:

- Kubernetes API, thông qua custom resource và trường status.
- Database bền vững của CI/CD orchestrator.
- Kho trạng thái của hệ thống progressive delivery.
- Hệ thống event/checkpoint có cơ chế lưu và đọc lại đáng tin cậy.

Không nên coi biến trong bộ nhớ, timer của process, local file trong container hoặc thứ tự message trong một worker là nguồn trạng thái duy nhất.

## 2. Phân biệt desired state và observed state

Một hệ thống điều phối tốt tách biệt **trạng thái mong muốn** và **trạng thái đã quan sát**.

- **Desired state:** người dùng hoặc pipeline yêu cầu hệ thống đạt điều gì, ví dụ release 2.8.0, Canary weight 25%, cần chờ Analysis thành công.
- **Observed state:** những gì controller xác minh được từ Kubernetes, load balancer, metrics provider và các hệ thống phụ trợ.
- **Checkpoint:** dấu mốc bền vững cho biết quy trình đã hoàn tất đến đâu, lần cập nhật nào được xử lý và thao tác nào đang chờ xác minh.

Ví dụ về các trường trạng thái có thể lưu:

| Nhóm | Trường ví dụ | Mục đích |
|---|---|---|
| Nhận diện release | release ID, image digest, commit SHA | Xác định chính xác bản phát hành đang xử lý |
| Desired state | target version, target weight, strategy steps | Mục tiêu mà controller phải đạt |
| Tiến trình | phase, current step, step attempt | Vị trí logic của quy trình |
| Checkpoint | last completed step, operation ID, checkpoint time | Phục hồi sau crash và nhận diện thao tác đã thực hiện |
| Observed state | observedGeneration, observed weight, Ready replicas | Ghi nhận trạng thái thực tế đã kiểm tra |
| Analysis | query window, result ID, sample count, decision | Tiếp tục hoặc xác minh bước đánh giá |
| Pause/approval | pause reason, deadline, approval reference | Khôi phục trạng thái chờ |
| Rollback | stable revision, rollback phase, result | Theo dõi phục hồi |
| Lỗi | condition, reason, message, retry count | Chẩn đoán và quyết định retry hoặc dừng |

Với Kubernetes custom resource, `spec` thường biểu diễn desired state; `status` phản ánh tiến trình và observed state do controller cập nhật. Trường `status.observedGeneration` giúp nhận biết controller đã xử lý phiên bản spec nào. Nếu `metadata.generation` mới hơn observedGeneration, controller biết rằng còn thay đổi cấu hình chưa được xử lý.

Không lưu secret, token hoặc credential nhạy cảm vào status. Chỉ lưu tham chiếu đến Secret hoặc hệ thống quản lý credential.

## 3. Mô hình trạng thái của một release

Một state machine rõ ràng giúp controller biết bước nào được phép thực hiện tiếp theo và điều kiện nào khiến quy trình dừng.

Ví dụ các phase:

| Phase | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Preparing | Tạo và kiểm tra workload mới | Workload tồn tại, cấu hình đúng |
| WaitingForReady | Chờ Pod mới sẵn sàng | Readiness và availability đạt yêu cầu |
| ShiftingTraffic | Điều chỉnh tỷ lệ traffic | Traffic provider xác nhận weight mong muốn |
| Analyzing | Thu thập và đánh giá metrics | Analysis đạt ngưỡng hoặc có kết quả Fail |
| Paused | Tạm dừng chờ thời gian hoặc phê duyệt | Hết thời gian chờ hoặc approval hợp lệ |
| Promoting | Tăng traffic hoặc chuyển toàn bộ | Các bước trước đã đạt |
| Verifying | Kiểm tra sau cutover | SLO và chỉ số nghiệp vụ ổn định |
| RollingBack | Chuyển traffic về bản ổn định | Stable target đã được xác minh |
| Completed | Release hoàn tất | Traffic, workload và điều kiện kết thúc đã đúng |
| RolledBack | Release kết thúc bằng việc phục hồi phiên bản ổn định | Stable được xác minh và release mới đã dừng |
| Failed | Quy trình không thể tiếp tục tự động | Cần can thiệp hoặc quyết định xử lý |

Sơ đồ minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Preparing
    Preparing --> WaitingForReady
    WaitingForReady --> ShiftingTraffic: Pod đạt điều kiện
    ShiftingTraffic --> Analyzing: Weight được xác minh
    Analyzing --> Paused: Cần chờ hoặc phê duyệt
    Analyzing --> Promoting: Metrics đạt
    Paused --> Analyzing: Tiếp tục đánh giá
    Paused --> Promoting: Approval hợp lệ
    Promoting --> ShiftingTraffic: Còn bước tăng weight
    Promoting --> Verifying: Đã chuyển toàn bộ
    Verifying --> Completed: SLO ổn định
    Analyzing --> RollingBack: Metrics thất bại
    Verifying --> RollingBack: Có lỗi sau cutover
    RollingBack --> Failed: Rollback không thể xác minh
    RollingBack --> RolledBack: Stable được phục hồi
    Completed --> [*]
    RolledBack --> [*]
~~~

State machine cần xác định rõ các chuyển tiếp hợp lệ. Ví dụ, không thể chuyển từ Preparing thẳng sang Completed nếu chưa có bằng chứng workload đã sẵn sàng và traffic đang ở đúng phiên bản. Khi controller restart, nó đọc phase đã lưu, quan sát tài nguyên thực tế rồi tiếp tục reconcile đến trạng thái hợp lệ tiếp theo.

Tên phase không phải bằng chứng rằng thao tác đã thành công. Nếu status ghi `ShiftingTraffic`, controller vẫn phải truy vấn traffic provider để xác minh tỷ lệ thực tế.

## 4. Lưu checkpoint đúng thời điểm

Checkpoint phải được ghi ở nơi bền vững và có đủ thông tin để process mới tiếp tục. Với mỗi bước có side effect, nên lưu ý định thao tác, thực hiện thao tác theo cách idempotent, xác minh kết quả rồi ghi nhận hoàn tất.

Một mẫu trình tự:

1. Đọc release và checkpoint hiện tại.
2. Tạo operation ID ổn định cho bước cần thực hiện.
3. Ghi trạng thái bước đang chạy cùng operation ID.
4. Gọi hệ thống đích bằng operation ID hoặc idempotency key nếu API hỗ trợ.
5. Đọc lại trạng thái thực tế từ hệ thống đích.
6. Nếu trạng thái đã đạt mục tiêu, ghi checkpoint hoàn tất.
7. Nếu chưa đạt, retry có giới hạn hoặc chuyển sang trạng thái lỗi cần xử lý.

Ví dụ checkpoint:

~~~yaml
status:
  phase: ShiftingTraffic
  releaseID: release-2026-11-30-042
  currentStep: 3
  lastCompletedStep: 2
  operation:
    id: release-2026-11-30-042-step-3
    type: SetCanaryWeight
    desiredWeight: 25
    state: AwaitingVerification
  observed:
    trafficWeight: 10
    stableRevision: "sha256:stable-image-digest"
    canaryRevision: "sha256:canary-image-digest"
  observedGeneration: 7
  conditions:
    - type: Progressing
      status: "True"
      reason: WaitingForTrafficVerification
~~~

Đây là cấu trúc minh họa cho một custom resource; field thực tế phải theo schema của controller đang sử dụng. `desiredWeight: 25` biểu diễn mục tiêu, còn `observed.trafficWeight: 10` cho biết controller chưa xác minh được hệ thống đã chuyển sang 25%.

Không ghi checkpoint hoàn tất trước khi thao tác được xác minh. Ngược lại, nếu chỉ ghi checkpoint sau thao tác mà không có operation ID ổn định, crash ở giữa có thể khiến controller không biết nên retry hay bỏ qua.

Với database, cập nhật checkpoint nên dùng transaction và optimistic concurrency. Với Kubernetes API, cập nhật status phải xử lý conflict do `resourceVersion` thay đổi; đọc lại resource mới nhất, tính lại trạng thái rồi thử ghi lại thay vì ghi đè status của controller khác.

## 5. Reconciliation: cách controller tiếp tục sau restart

Controller Kubernetes hoạt động theo mô hình reconciliation. Nó không phụ thuộc vào việc process nhớ chính xác đã chạy callback nào trước đó; mỗi lần reconcile, nó đọc desired state, quan sát actual state rồi xác định hành động cần thiết.

Quy trình khôi phục tổng quát:

1. Controller mới khởi động và đăng ký watches hoặc bắt đầu đồng bộ cache.
2. Controller đọc lại custom resource hoặc workflow record từ kho bền vững.
3. Controller đọc các resource liên quan như Deployment, ReplicaSet, Pod, Service, Ingress hoặc traffic route.
4. Controller truy vấn hệ thống metrics và trạng thái analysis nếu bước đó đang hoạt động.
5. So sánh trạng thái thực tế với mục tiêu và checkpoint đã lưu.
6. Nếu thao tác trước đã thành công nhưng checkpoint chưa kịp ghi, controller nhận diện trạng thái đích và đánh dấu bước hoàn tất.
7. Nếu thao tác chưa xảy ra, controller thực hiện lại theo operation ID.
8. Nếu trạng thái mâu thuẫn hoặc không thể xác minh, controller dừng ở condition rõ ràng để tránh thực hiện một hành động không an toàn.

Pseudocode:

~~~text
reconcile(release):
    desired = readDesiredState(release)
    checkpoint = readPersistedStatus(release)
    actual = observeKubernetesAndTrafficProvider(release)

    if desired.generation != checkpoint.observedGeneration:
        validateNewDesiredState(desired, actual)

    step = determineNextStep(desired, checkpoint, actual)

    if step.requiresExternalAction:
        operationID = stableOperationID(release.id, step.id)
        persistOperationIntent(operationID, step.target)

        applyIdempotently(operationID, step.target)
        actual = observeKubernetesAndTrafficProvider(release)

        if actual.matches(step.target):
            persistStepCompleted(operationID, actual)
        else:
            persistWaitingOrFailure(operationID, actual)

    scheduleNextReconcile()
~~~

Reconcile có thể chạy nhiều lần cho cùng một release. Vì vậy, cùng một trạng thái đầu vào phải dẫn đến cùng mục tiêu và không tạo side effect trùng lặp.

Không nên viết logic theo kiểu “callback A chạy đúng một lần rồi callback B chạy một lần”. Process có thể crash sau khi A đã tạo tài nguyên nhưng trước khi ghi lại kết quả. Reconcile cần có khả năng phát hiện tài nguyên đã tồn tại và tiếp tục an toàn.

## 6. Idempotency và thao tác với hệ thống bên ngoài

Kubernetes API và các hệ thống cloud không tham gia cùng một transaction phân tán với database của orchestrator. Do đó, không thể mặc định rằng cập nhật trạng thái trong database và chuyển traffic bên ngoài sẽ thành công cùng lúc.

Một tình huống phổ biến:

- Orchestrator ghi operation intent: chuyển traffic sang 25%.
- Load balancer nhận lệnh và chuyển thành công.
- Orchestrator crash trước khi ghi checkpoint completed.
- Process mới chạy lại và thấy operation vẫn đang chờ.

Nếu API traffic provider hỗ trợ idempotency key, dùng operation ID ổn định cho lần thực hiện đó. Nếu không, truy vấn actual weight trước khi gửi lại lệnh. Không tạo operation ID mới mỗi lần retry vì hệ thống đích có thể coi đó là một thao tác mới.

| Thao tác | Cách làm idempotent |
|---|---|
| Tạo Deployment hoặc Service | Dùng tên/label ổn định, apply desired manifest và kiểm tra owner |
| Tạo AnalysisRun | Dùng tên duy nhất theo release và step, đọc kết quả trước khi tạo lại |
| Chuyển traffic weight | Ghi operation ID, đọc actual weight và chỉ điều chỉnh khi chưa đạt |
| Tạo approval request | Dùng release ID + step ID làm khóa chống tạo trùng |
| Gửi notification | Dùng notification ID và trạng thái delivery; không gửi lại tùy tiện |
| Rollback | Xác định stable revision đích, đọc traffic/workload hiện tại và áp dụng cùng mục tiêu |
| Xóa tài nguyên tạm | Kiểm tra owner reference và trạng thái release trước khi xóa |

Idempotency không đồng nghĩa mọi thao tác đều có thể lặp mà không cần kiểm tra. Ví dụ, gửi email, tạo thanh toán hoặc phát event có thể tạo side effect mỗi lần gọi. Những thao tác này cần idempotency key ở hệ thống đích hoặc một outbox/delivery record có khóa duy nhất.

Mô hình phổ biến là **at-least-once execution với idempotent effect**: controller có thể gọi lại thao tác, nhưng hệ thống đích nhận diện cùng operation ID và không thực hiện side effect lần thứ hai.

## 7. Phối hợp nhiều controller bằng leader election và fencing

Một controller có thể chạy nhiều replica để tăng tính sẵn sàng. Nếu nhiều replica cùng điều khiển một release mà không có cơ chế phối hợp, chúng có thể cùng chuyển traffic, ghi status hoặc tạo AnalysisRun.

Trong Kubernetes, leader election thường dùng Lease object:

- Một replica giữ Lease và được quyền thực hiện công việc điều phối.
- Các replica khác theo dõi Lease và chờ.
- Khi leader mất khả năng gia hạn Lease, replica khác có thể trở thành leader.
- Leader mới đọc lại trạng thái bền vững và tiếp tục reconcile.

Leader election giảm khả năng nhiều controller cùng chủ động thực hiện thao tác, nhưng không tự bảo đảm mọi request của leader cũ đã biến mất. Một request đang gửi đến cloud API có thể vẫn hoàn tất sau khi Lease hết hạn.

Với hệ thống hỗ trợ, dùng **fencing token** hoặc generation tăng dần để hệ thống đích từ chối thao tác từ leader cũ. Nếu API đích không hỗ trợ fencing, cần operation ID, kiểm tra generation và đọc trạng thái thực tế trước mỗi side effect quan trọng.

Nguyên tắc:

- Không coi local mutex là khóa phân tán.
- Không giả định một process chỉ có một reconcile tại một thời điểm nếu worker queue cho phép xử lý song song.
- Dùng optimistic concurrency khi cập nhật resource status.
- Giới hạn một thao tác đang chạy cho mỗi release/step nếu logic yêu cầu thứ tự.
- Controller mới phải chờ đồng bộ cache hoặc đọc trực tiếp API trước khi thực hiện thao tác có rủi ro.

## 8. Khôi phục pause, timer và approval

Progressive Delivery thường có bước chờ. Nếu dùng timer trong bộ nhớ, thời gian chờ sẽ mất khi controller restart hoặc container được reschedule.

Thay vì lưu một timer process-local, hãy lưu thời điểm bắt đầu và deadline bền vững:

~~~yaml
status:
  phase: Paused
  pause:
    reason: AnalysisWindow
    startedAt: "2026-11-30T10:00:00Z"
    resumeAt: "2026-11-30T10:15:00Z"
    approvalRequired: false
~~~

Khi controller khởi động lại:

1. Đọc phase Paused.
2. Đọc resumeAt từ kho bền vững.
3. So sánh với đồng hồ hiện tại theo UTC.
4. Nếu chưa đến hạn, lên lịch reconcile tiếp theo.
5. Nếu đã đến hạn, kiểm tra lại điều kiện liên quan rồi mới tiếp tục.

Không chỉ dựa vào timer callback đã đăng ký trước khi crash. Controller cần có thể tái tạo lịch từ timestamp đã lưu.

Với phê duyệt thủ công, lưu approval reference, người phê duyệt, thời điểm, release ID và step được phê duyệt. Khi nhận approval, xác minh nó thuộc đúng release và đúng generation. Approval cũ không nên tự động áp dụng cho một release mới hoặc cấu hình đã thay đổi.

Nếu người dùng hủy release trong lúc Paused, controller phải xử lý cancel như một chuyển trạng thái bền vững, sau đó reconcile để dừng hoặc rollback tài nguyên theo chính sách.

## 9. Khôi phục Analysis và metrics sau restart

Analysis có thể chạy trong một khoảng thời gian và phụ thuộc metrics provider. Controller restart không nên khởi tạo một cửa sổ đánh giá mới tùy tiện vì điều đó làm thay đổi mẫu số hoặc bỏ qua dữ liệu lỗi đã quan sát.

Checkpoint Analysis nên lưu:

- AnalysisRun ID hoặc tên tài nguyên duy nhất.
- Release ID và step index.
- Query, metric definition hoặc phiên bản cấu hình.
- Thời gian bắt đầu/kết thúc cửa sổ quan sát.
- Số mẫu đã thu thập.
- Kết quả và thời điểm đánh giá gần nhất.
- Trạng thái Running, Successful, Failed, Error hoặc Inconclusive theo hệ thống sử dụng.

Khi restart:

- Nếu AnalysisRun vẫn tồn tại và đang chạy, theo dõi cùng run đó.
- Nếu run đã hoàn tất, đọc lại kết quả đã lưu thay vì tạo một run mới.
- Nếu run không tồn tại nhưng operation intent đã được ghi, kiểm tra xem có thể tạo lại với cùng định danh hay không.
- Nếu metrics provider không truy vấn được, đánh dấu trạng thái chưa xác định và retry theo backoff; không coi lỗi truy vấn là kết quả thành công.
- Dùng đúng time window đã lưu để tránh đo lặp hoặc bỏ qua giai đoạn quan sát.

Kết quả Inconclusive phải được giữ nguyên ý nghĩa. Controller không được tự đổi nó thành Successful chỉ vì process vừa restart hoặc không đọc được dữ liệu cũ.

## 10. Ma trận sự cố và cách phục hồi

| Điểm crash | Trạng thái có thể đã xảy ra | Hành động khi controller chạy lại |
|---|---|---|
| Trước khi tạo workload mới | Chưa có tài nguyên mới | Reconcile và tạo workload theo desired state |
| Sau khi tạo Deployment nhưng trước checkpoint | Deployment có thể đã tồn tại | Tìm tài nguyên theo release ID/owner; không tạo trùng |
| Trong lúc chờ Pod Ready | Pod đang khởi động hoặc bị lỗi | Đọc Pod condition, events và tiếp tục chờ hoặc báo lỗi |
| Sau khi đổi traffic nhưng trước khi ghi status | Traffic provider có thể đã đổi weight | Query actual weight; nếu đã đúng thì đánh dấu bước hoàn tất |
| Trong khi Analysis chạy | AnalysisRun có thể vẫn đang chạy | Đọc lại cùng AnalysisRun và tiếp tục theo dõi |
| Đang Paused | Deadline hoặc approval vẫn còn hiệu lực | Đọc timestamp/approval bền vững và khôi phục trạng thái chờ |
| Sau khi promote nhưng trước khi ghi Completed | Green có thể đã nhận toàn bộ traffic | Xác minh route, revision và metrics trước khi hoàn tất |
| Trong lúc rollback | Traffic hoặc workload có thể ở trạng thái trung gian | Tiếp tục rollback về stable target bằng thao tác idempotent |
| Trong lúc cleanup | Một phần tài nguyên tạm có thể đã bị xóa | Kiểm tra owner và tài nguyên còn lại rồi tiếp tục cleanup |

Không dùng trạng thái của process cũ để suy ra trạng thái hệ thống. Khi có nghi ngờ, ưu tiên quan sát hệ thống đích và giữ release ở trạng thái chờ xác minh.

## 11. Ví dụ cấu trúc checkpoint cho một progressive release

Một custom resource hoặc workflow record có thể lưu phần status theo cấu trúc minh họa:

~~~yaml
status:
  phase: Paused
  release:
    id: checkout-2026-11-30-042
    stableImage: registry.example.com/checkout@sha256:stable
    canaryImage: registry.example.com/checkout@sha256:canary
  progress:
    currentStep: 2
    lastCompletedStep: 1
    observedGeneration: 4
  traffic:
    desiredWeight: 10
    observedWeight: 10
    operationID: checkout-2026-11-30-042-traffic-10
  analysis:
    runID: checkout-2026-11-30-042-analysis-2
    state: Successful
    sampleCount: 2400
    completedAt: "2026-11-30T10:10:00Z"
  pause:
    reason: ManualApproval
    approvalReference: approval-7842
    startedAt: "2026-11-30T10:10:00Z"
  conditions:
    - type: Ready
      status: "True"
      reason: CanaryHealthy
~~~

Đây là ví dụ khái niệm, không phải schema có thể áp dụng trực tiếp cho mọi CRD. Khi thiết kế thực tế, nên:

- Đặt tên field ổn định và có versioning cho schema.
- Giữ status gọn; dữ liệu lịch sử lớn nên lưu ở hệ thống log/event hoặc database riêng.
- Ghi reference đến AnalysisRun, approval hoặc external operation thay vì nhúng toàn bộ payload.
- Cập nhật status theo resourceVersion và không ghi đè status mới hơn.
- Lưu thời điểm UTC và release ID xuyên suốt metrics, logs, traces.
- Đảm bảo status có thể được tái tạo hoặc kiểm tra chéo với actual state.

## 12. Quy trình phục hồi sau khi controller khởi động lại

Một runbook cơ bản:

**Bước 1 – Xác định controller đã hoạt động lại**

- Kiểm tra Pod và leader hiện tại.
- Xác nhận controller đã kết nối Kubernetes API và các provider cần thiết.
- Chờ informer/cache đồng bộ theo cơ chế của controller trước khi đưa ra quyết định thay đổi traffic.

**Bước 2 – Đọc checkpoint bền vững**

- Lấy release ID, phase, current step và operation ID.
- Xác định generation hiện tại và observedGeneration.
- Kiểm tra pause deadline hoặc approval reference nếu quy trình đang chờ.

**Bước 3 – Quan sát trạng thái thực tế**

- Đọc Deployment, ReplicaSet, Pod và Service.
- Đọc route/weight thực tế từ Ingress, gateway, service mesh hoặc cloud load balancer.
- Đọc trạng thái AnalysisRun và metrics provider.
- Kiểm tra release ID trên workload để tránh nhầm tài nguyên của release khác.

**Bước 4 – Reconcile**

- Nếu actual state đã đạt mục tiêu, cập nhật checkpoint hoàn tất.
- Nếu chưa đạt, thực hiện thao tác idempotent với operation ID đã lưu.
- Nếu actual state mâu thuẫn với checkpoint, giữ release ở trạng thái chờ xác minh và phát condition rõ ràng.
- Không nhảy qua bước Analysis hoặc approval bắt buộc.

**Bước 5 – Xác minh kết quả**

- Kiểm tra traffic weight và backend thực tế.
- Kiểm tra Pod Ready/Available và revision.
- Kiểm tra error rate, latency, metric nghiệp vụ và kết quả Analysis.
- Xác nhận release không phát sinh side effect trùng lặp.

**Bước 6 – Tiếp tục hoặc rollback**

- Tiếp tục bước kế tiếp nếu các điều kiện vẫn đạt.
- Giữ Paused nếu đang chờ thời gian hoặc phê duyệt.
- Chuyển sang RollingBack nếu guardrail thất bại.
- Chuyển sang Failed và yêu cầu can thiệp nếu không thể xác minh trạng thái an toàn.

## 13. Quan sát controller và phát hiện quy trình bị kẹt

Cần có telemetry để phân biệt controller đang bận, đang chờ điều kiện hợp lệ hay đã bị kẹt.

| Tín hiệu | Ý nghĩa | Điều tra |
|---|---|---|
| Reconcile count và duration | Tần suất và thời gian xử lý mỗi release | Tìm reconcile lặp quá nhanh hoặc chậm bất thường |
| Queue depth | Số release đang chờ xử lý | Kiểm tra provider chậm hoặc worker thiếu capacity |
| Last transition time | Thời điểm phase gần nhất thay đổi | Phát hiện release đứng lâu ở một phase |
| Observed generation | Spec đã được controller xử lý đến đâu | Phát hiện spec mới chưa được reconcile |
| Operation retry count | Số lần thử lại thao tác | Phân biệt lỗi tạm thời và lỗi cấu hình |
| Provider API error | Lỗi từ load balancer, metrics hoặc approval provider | Kiểm tra auth, quota, network và rate limit |
| Active analysis | Analysis đang chạy và cửa sổ đo | Phát hiện Analysis không kết thúc |
| Leader lease | Replica đang giữ quyền điều phối | Phát hiện leader thay đổi liên tục |
| Release age | Tuổi của release chưa hoàn tất | Phát hiện release vượt thời gian dự kiến |

Mỗi log và trace nên gắn release ID, operation ID, step ID, controller instance và generation. Không dùng tên Pod controller làm định danh release vì Pod có thể bị thay thế sau restart.

Một cảnh báo nên phát hiện:

- Release không đổi phase quá thời gian dự kiến.
- Operation retry vượt ngưỡng.
- ObservedGeneration tụt sau generation trong thời gian dài.
- Traffic provider không khớp desired weight.
- Analysis không trả kết quả.
- Không có leader hợp lệ hoặc leader thay đổi liên tục.
- Release đang Paused quá deadline mà không có quyết định tiếp tục/hủy.

## 14. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Lưu current step chỉ trong RAM | Restart làm mất tiến trình | Lưu checkpoint bền vững |
| Ghi Completed trước khi xác minh thao tác | Status báo thành công trong khi traffic chưa đổi | Đọc actual state rồi mới ghi hoàn tất |
| Retry mọi API call với ID mới | Tạo resource hoặc side effect trùng | Dùng operation ID ổn định và idempotency key |
| Chỉ dựa vào Lease để chống mọi thao tác trùng | Request từ leader cũ có thể vẫn hoàn tất | Dùng fencing/generation và kiểm tra trạng thái đích |
| Dùng timer process-local cho pause | Restart làm mất thời điểm tiếp tục | Lưu deadline UTC và tái tạo lịch |
| Tạo AnalysisRun mới sau mỗi restart | Mẫu và kết quả bị nhân đôi | Dùng ID duy nhất theo release/step và đọc lại run cũ |
| Ghi đè status không kiểm tra resourceVersion | Mất checkpoint mới từ controller khác | Optimistic concurrency và retry sau conflict |
| Coi lỗi metrics provider là Analysis Pass | Tăng traffic khi chưa có bằng chứng | Dùng trạng thái Error/Inconclusive và giữ rollout |
| Rollback chỉ dựa trên status cũ | Route thực tế có thể khác với checkpoint | Đọc actual route và revision trước khi rollback |
| Xóa tài nguyên không kiểm tra owner | Ảnh hưởng release khác | Dùng owner reference, release ID và finalizer phù hợp |

## 15. Bài thực hành: restart controller giữa một Canary rollout

Thực hiện trong lab hoặc staging với controller có thể khởi động lại an toàn, traffic provider thử nghiệm và metrics có thể quan sát.

**Bước 1 – Tạo release**

- Tạo Stable và Canary với release ID riêng.
- Khởi động rollout với weight 5%.
- Lưu checkpoint gồm phase, step, operation ID, desired weight và observed weight.
- Xác nhận trạng thái được lưu bên ngoài process controller.

**Bước 2 – Tạo checkpoint ở bước Analysis**

- Để Canary nhận traffic.
- Khởi chạy AnalysisRun có định danh theo release và step.
- Ghi query window, sample count và AnalysisRun ID.
- Xác nhận Analysis đang chạy hoặc đã có kết quả.

**Bước 3 – Restart controller**

- Restart Pod controller trong môi trường lab.
- Nếu có nhiều replica, quan sát quá trình leader election.
- Xác nhận controller mới đọc lại release và checkpoint.
- Kiểm tra controller không tạo AnalysisRun trùng và không đổi traffic ngoài kế hoạch.

**Bước 4 – Mô phỏng crash sau side effect**

- Trong lab, tạo tình huống traffic provider đã chuyển weight nhưng checkpoint chưa ghi Completed.
- Restart controller.
- Xác nhận controller truy vấn actual weight, nhận diện thao tác đã thành công và hoàn tất checkpoint mà không thực hiện side effect trùng.

**Bước 5 – Khôi phục pause**

- Đặt release ở trạng thái Paused với resumeAt trong tương lai.
- Restart controller trong thời gian chờ.
- Xác nhận deadline vẫn được giữ và controller chỉ tiếp tục sau thời điểm hợp lệ.
- Thử approval cũ không thuộc release hiện tại và xác nhận bị từ chối.

**Bước 6 – Thử rollback**

- Tạo một lỗi có kiểm soát khiến Analysis Fail.
- Xác nhận controller chuyển sang RollingBack.
- Restart trong lúc rollback đang thực hiện.
- Xác nhận controller đọc actual traffic, tiếp tục chuyển về Stable và không lặp side effect.
- Kiểm tra metrics, route, Pod và release status sau phục hồi.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release ID | Định danh release được khôi phục |
| Checkpoint | Phase, step, operation ID và generation |
| Actual state | Pod, revision, route và traffic weight |
| Restart | Thời điểm và controller/leader mới |
| Idempotency | Số lần gọi và số side effect thực tế |
| Analysis | AnalysisRun ID, query window và kết quả |
| Pause/approval | Deadline, approval reference và quyết định |
| Rollback | Phase, thao tác, actual route và kết quả |
| Observability | Reconcile duration, retries, queue và lỗi provider |

## 16. Tiêu chí hoàn thành

Một progressive delivery workflow có khả năng phục hồi sau restart khi nhóm vận hành chứng minh được:

- Desired state, observed state và checkpoint được lưu bền vững.
- Release và từng operation có định danh ổn định.
- Controller có thể dựng lại tiến trình bằng reconciliation từ trạng thái thực tế.
- Các thao tác có side effect được thiết kế idempotent hoặc có cơ chế chống thực hiện trùng.
- Cập nhật status có optimistic concurrency và xử lý conflict.
- Nhiều replica controller được phối hợp bằng leader election; thao tác quan trọng có kiểm tra generation hoặc fencing phù hợp.
- Pause, deadline, approval và Analysis có thể khôi phục sau process restart.
- Controller không coi trạng thái chưa xác định là thành công.
- Rollback có thể tiếp tục sau restart và xác minh được route, workload, metrics và dữ liệu.
- Logs, metrics và traces có release ID, operation ID và step ID để điều tra.

Một controller có thể restart bất kỳ lúc nào mà không làm mất tiến trình nếu mọi quyết định quan trọng đều được lưu bền vững và mỗi lần reconcile đều kiểm tra lại trạng thái thật. Progressive Delivery khi đó trở thành một quy trình có thể tiếp tục, kiểm chứng và phục hồi, thay vì một chuỗi callback phụ thuộc vào vòng đời của một process.
