# Cung cấp hợp đồng chạy dịch vụ, tác vụ nền và công việc theo lịch

## 1. Nền tảng thực thi là một sản phẩm nội bộ, không chỉ là một cụm máy chủ

Trong một **Internal Developer Platform (IDP)**, lập trình viên mong đợi có thể chọn một lộ trình chuẩn, tạo ứng dụng, xin tài nguyên và triển khai mà không phải tự học toàn bộ Kubernetes, CI/CD, IAM, mạng, quan sát và quy trình vận hành. Đội nền tảng không nên chỉ đưa ra một cluster rồi yêu cầu các đội tự giải quyết mọi khác biệt về cách chạy ứng dụng.

Một năng lực trọng tâm của IDP là **runtime platform**: cung cấp một **hợp đồng chạy (runtime contract)** rõ ràng giữa ứng dụng và nền tảng. Hợp đồng xác định ứng dụng phải tuân thủ những điều kiện nào để được vận hành và nền tảng bảo đảm cung cấp những khả năng nào trong phạm vi được công bố.

Ví dụ, đội Checkout có ba thành phần:

- `orders-api`: nhận HTTP request và trả kết quả với độ trễ thấp.
- `payment-events-worker`: tiêu thụ sự kiện từ hàng đợi, xử lý bất đồng bộ.
- `daily-reconciliation`: chạy đối soát một lần theo lịch mỗi ngày.

Cả ba cần image đáng tin cậy, định danh service, log, secret, quota, cảnh báo và cách triển khai. Nhưng mô hình xử lý, health, retry, scaling và tiêu chí thành công **khác nhau đáng kể**. Một hợp đồng “container có cổng 8080” không đủ diễn đạt cho worker hoặc scheduled job.

**Ý tưởng chính:** developer mô tả **ý định chạy workload**; nền tảng chuyển ý định đó thành tài nguyên phù hợp, thực thi guardrails và trả thông tin vận hành có thể kiểm chứng. Hợp đồng cần rõ những gì được chuẩn hóa, những gì ứng dụng sở hữu và trường hợp nào phải có ngoại lệ.

### Sau bài học, bạn có thể

1. Phân biệt online service, background worker và scheduled job theo hành vi thực thi.
2. Thiết kế hợp đồng khai báo chung cùng các trường riêng cho từng loại workload.
3. Xác định startup, health, shutdown, retry, concurrency, idempotency và deadline chính xác.
4. Nối runtime contract với service catalog, project template, self-service API, policy và quan sát.
5. Thiết kế luồng tạo/triển khai và xác minh trạng thái thực tế trong các môi trường.
6. Đánh giá tính an toàn, chi phí, độ tin cậy và trải nghiệm developer qua tiêu chí nghiệm thu.

## 2. Ba kiểu workload, ba ngữ nghĩa vận hành

| Thuộc tính | Online service | Background worker | Scheduled job |
| --- | --- | --- | --- |
| Trigger | Request HTTP/gRPC hoặc kết nối trực tiếp | Message/event/task trong queue/stream | Lịch, sự kiện thời gian hoặc lệnh kích hoạt |
| Hành vi | Thường chạy liên tục, phục vụ request | Poll/subscribe, xử lý nhiều nhiệm vụ | Tạo một lần chạy có điểm bắt đầu/kết thúc |
| Đầu vào | Request với timeout, identity, schema | Message với ID, payload và metadata | Thời điểm lịch, cửa sổ dữ liệu, tham số lần chạy |
| Thành công | Request xử lý đúng theo hợp đồng | Message được xử lý và ack đúng semantics | Run hoàn tất trước deadline với kết quả có thể đối chiếu |
| Failure | Error response, timeout, crash | Retry, requeue, dead-letter, poison message | Retry có giới hạn, job failed, lịch chạy kế tiếp |
| Health | Readiness/liveness, latency/error | Liveness, kết nối broker, backlog/lag và tiến độ | Trạng thái run gần nhất, duration, missed deadlines |
| Scaling | Theo CPU, traffic hoặc metric phù hợp | Theo queue depth, lag, throughput, giới hạn downstream | Theo số lần chạy song song và quota |
| Dừng | Ngừng nhận request, drain, shutdown | Ngừng nhận message, hoàn tất hoặc bàn giao in-flight | Cho run hoàn tất, hủy/timeout theo policy |
| Vấn đề đặc thù | Traffic routing, rollout, backpressure | Delivery semantics, idempotency, DLQ | Timezone/DST, trùng lịch, missed runs |

Cả ba là các **lớp ứng dụng được IDP hỗ trợ**, không phải ba loại tài nguyên Kubernetes cố định. Nền tảng có thể dùng Kubernetes Deployment/Job/CronJob, serverless, queue consumer service hay hệ thống scheduler được quản lý. **Hợp đồng cần ổn định với developer** trong khi cơ chế triển khai có thể thay đổi có kiểm soát.

### Không nhầm phương thức chạy với ngôn ngữ lập trình

Một chương trình Node.js có thể chạy như API, worker hoặc job. Loại workload được xác định bởi **hành vi và giao ước thực thi**, không phải framework hay tên thư mục. Cùng một repository thậm chí có thể có nhiều workload với identity, resource profile và deployment lifecycle riêng.

## 3. Runtime contract gồm những tầng nào?

Một runtime contract hữu ích không chỉ là sơ đồ cấu trúc YAML. Nó gồm tối thiểu bốn tầng:

1. **Declarative interface:** developer khai báo loại workload, artifact, cổng, nguồn event, lịch chạy và giới hạn tài nguyên thông qua template, manifest hoặc API.
2. **Behavioral obligations:** ứng dụng phải khởi động, phục vụ probe, xử lý tín hiệu dừng, ack message, thoát bằng exit code hoặc phát telemetry theo kiểu workload.
3. **Platform guarantees:** nền tảng cung cấp identity, runtime được hỗ trợ, tài nguyên theo quota, logging/monitoring, networking, rollout, policy và phương thức xem trạng thái.
4. **Operational boundaries:** ai chịu trách nhiệm khi lỗi, phạm vi SLO, hỗ trợ, version compatibility, deprecation và ngoại lệ.

### Phân biệt ý định, kết quả mong muốn và quan sát thực

| Lớp | Ví dụ cho `orders-api` | Nguồn dữ liệu |
| --- | --- | --- |
| **Intent** | “Chạy HTTP API, port 8080, profile small, private ingress” | Manifest/runtime contract do đội ứng dụng khai báo |
| **Desired state** | Replica 2, image digest D2, route đã kiểm soát | GitOps hoặc control plane của nền tảng |
| **Observed state** | 2/2 ready, route nhận traffic, image D2 đã deploy | Kubernetes/provider, health và telemetry |
| **Service outcome** | Request thành công, độ trễ nằm trong SLO | Metrics, traces và phép kiểm thử |

Manifest đúng schema **không chứng minh** workload đã chạy. Container ở trạng thái `Running` cũng **chưa chứng minh** request nghiệp vụ thành công. Khi hiển thị “Ready” trong portal, nền tảng phải công bố điều kiện nào đã được kiểm tra.

### Hợp đồng nên có phần chung và phần chuyên biệt

Phần chung gồm `serviceRef`, `ownerRef`, artifact image đã duyệt, environment, identity, cấu hình/secret references, resource profile, telemetry và rollout policy. Phần chuyên biệt gồm `http` cho online service, `queue` cho worker hoặc `schedule` cho job.

Không nên bắt developer nhập hàng trăm tham số Kubernetes ở form tạo dự án. Phần lớn cấu hình phải có **mặc định an toàn** và một số extension point được kiểm soát; các quyết định nhạy cảm phải do policy engine áp dụng.

## 4. Thiết kế hợp đồng khai báo bằng cấu trúc phân loại workload

Dưới đây là ví dụ **schema nội bộ do một tổ chức tự định nghĩa**, không phải YAML có sẵn của Backstage, Kubernetes hay một sản phẩm cụ thể. Nó minh họa cách nhận một hợp đồng thống nhất và có trường riêng theo workload.

### 4.1. Online service

~~~yaml
# runtime-service.yaml - ví dụ hợp đồng của IDP
apiVersion: idp.example/v1
kind: RuntimeWorkload
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  workloadType: onlineService
  environment: dev
  artifact:
    image: registry.example.internal/checkout/orders-api
    digest: "sha256:<digest-da-kiem-chung>"
  execution:
    runtimeProfile: small
    replicas:
      min: 2
      max: 6
  identity:
    serviceAccountRef: orders-api-dev
  network:
    exposure: internal
    http:
      port: 8080
      readinessPath: /readyz
      livenessPath: /healthz
  observability:
    serviceName: orders-api
    profile: standard-http
~~~

Các tên domain, image và digest là **placeholder minh họa**. Một hệ thống thực cần resolve digest từ artifact đã kiểm định, kiểm tra quota và mapping tới profile được duyệt, thay vì tin mọi field trong manifest. Nếu ứng dụng chạy trong Kubernetes, các probe phải trỏ đúng cổng và hành vi mà ứng dụng cung cấp.

### 4.2. Background worker

~~~yaml
apiVersion: idp.example/v1
kind: RuntimeWorkload
metadata:
  name: payment-events-worker
  ownerRef: group:default/team-checkout
spec:
  workloadType: backgroundWorker
  environment: dev
  artifact:
    image: registry.example.internal/checkout/payment-worker
    digest: "sha256:<digest-da-kiem-chung>"
  execution:
    runtimeProfile: small
    scaling:
      metric: queueBacklog
      minReplicas: 1
      maxReplicas: 8
      targetMessagesPerReplica: 20
  queue:
    bindingRef: checkout-payment-events-dev
    deliveryAssumption: at-least-once
    processingTimeoutSeconds: 120
    maxAttempts: 5
    deadLetterBindingRef: checkout-payment-events-dlq-dev
  identity:
    serviceAccountRef: payment-worker-dev
  observability:
    serviceName: payment-events-worker
    profile: standard-worker
~~~

Trong ví dụ này, `bindingRef` chỉ trỏ một binding đã được cấp và kiểm tra quyền ở provisioning API. Nền tảng phải định nghĩa semantics của broker thực sự. Trường `deliveryAssumption` là mô tả hợp đồng xử lý của ứng dụng, **không thể tự biến broker thành bảo đảm at-least-once** nếu triển khai và cấu hình không phù hợp.

### 4.3. Scheduled job

~~~yaml
apiVersion: idp.example/v1
kind: RuntimeWorkload
metadata:
  name: daily-reconciliation
  ownerRef: group:default/team-finance
spec:
  workloadType: scheduledJob
  environment: dev
  artifact:
    image: registry.example.internal/finance/reconciliation
    digest: "sha256:<digest-da-kiem-chung>"
  execution:
    runtimeProfile: batch-small
    timeoutSeconds: 1800
    retryLimit: 2
  schedule:
    cron: "0 2 * * *"
    timeZone: Etc/UTC
    concurrency: Forbid
    missedStartPolicy: skip-after-deadline
    startDeadlineSeconds: 600
  observability:
    serviceName: daily-reconciliation
    profile: standard-batch
~~~

Một trường như `missedStartPolicy` ở đây là phần **hợp đồng IDP tự định nghĩa**. Nếu backend triển khai bằng Kubernetes CronJob, phải map sang các khả năng được controller hỗ trợ và công bố giới hạn thực tế; đừng giả định mọi provider đều hỗ trợ cùng chính sách.

### Kiểm tra schema phân biệt theo loại

| `workloadType` | Trường bắt buộc | Trường không nên chấp nhận |
| --- | --- | --- |
| `onlineService` | `network.http.port`, probe contract và rollout strategy | `schedule.cron`, DLQ-only settings |
| `backgroundWorker` | `queue.bindingRef`, completion/ack semantics, retry policy | HTTP public ingress mặc định, cron |
| `scheduledJob` | `schedule.cron` hoặc cơ chế trigger hợp lệ, timeout, concurrency | Ingress phục vụ request liên tục, queue consumer autoscale |
| Tất cả | Owner, artifact, identity, resource profile, môi trường, telemetry | Quyền tùy ý vượt policy hoặc giá trị không thuộc schema |

API cần **từ chối các tổ hợp mâu thuẫn** thay vì lặng lẽ bỏ qua trường. Version schema và compatibility phải được công bố, vì khi triển khai IDP sang engine khác các giới hạn có thể thay đổi.

## 5. Online service: hợp đồng phục vụ request và vòng đời tiến trình

Đối với HTTP/gRPC service, platform thường bảo đảm một endpoint triển khai có thể được route theo policy và quan sát được trạng thái. Ứng dụng phải có hành vi rõ về startup, health, timeout và graceful termination.

### 5.1. Startup, readiness và liveness

- **Startup:** tiến trình nạp cấu hình, xác thực yêu cầu tối thiểu, khởi tạo listener và hoàn tất công việc khởi động. Startup probe có thể bảo vệ giai đoạn khởi động chậm trong engine hỗ trợ.
- **Readiness:** cho biết instance hiện **có thể nhận request mới** hay chưa. Khi draining hoặc chưa sẵn sàng, nên báo không ready để route/load balancer ngừng gửi traffic mới theo cơ chế của nền tảng.
- **Liveness:** cho biết tiến trình đang ở trạng thái cần restart để phục hồi. Không nên biến liveness thành phép gọi trực tiếp một database chập chờn rồi gây restart hàng loạt khi dependency outage.
- **Business health:** metrics và synthetic/contract tests xác minh request quan trọng hoạt động, khác với việc một probe trả HTTP 200.

Ví dụ với Kubernetes, các probe có cấu hình và semantics khác nhau. Hợp đồng IDP nên mô tả **đường dẫn hoặc phép kiểm tra được ứng dụng cung cấp** và **mục tiêu** của từng probe, thay vì chỉ yêu cầu mọi dịch vụ có file YAML.

### 5.2. Nhận và xử lý tín hiệu dừng

Một quy trình dừng an toàn thường gồm:

1. Instance nhận tín hiệu chuẩn bị ngừng (`SIGTERM` hoặc sự kiện tương đương).
2. Ứng dụng chuyển readiness sang không sẵn sàng và ngừng nhận yêu cầu mới.
3. Các request đang xử lý được hoàn tất hoặc kết thúc theo deadline đã công bố.
4. Ứng dụng flush telemetry và đóng kết nối trong thời gian cho phép.
5. Tiến trình thoát; nếu quá thời hạn, runtime có thể buộc dừng.

**Không phải mọi load balancer đều ngừng gửi traffic ngay khi readiness đổi.** Cần phối hợp lifecycle hooks, connection draining, idle timeout và thời gian grace phù hợp provider; kiểm thử bằng traffic thực thay vì chỉ lý thuyết.

### 5.3. Một ví dụ Deployment trên Kubernetes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
~~~

Đây là **đoạn minh họa**, chưa phải manifest production hoàn chỉnh. Cần thay digest thật; cấu hình filesystem, user của image, CPU limits, Service/Ingress, NetworkPolicy, service account, security profile và các giá trị probe phải theo policy cụ thể. `runAsNonRoot` chỉ hoạt động nếu image tương thích; `allowPrivilegeEscalation: false` không tự giải quyết mọi yêu cầu bảo mật.

### 5.4. Những trường hợp biên

- Service giữ WebSocket/stream lâu cần shutdown và routing phù hợp; thời gian grace ngắn có thể cắt kết nối.
- API thực hiện thao tác ghi cần idempotency hoặc transaction hợp lệ khi client retry sau timeout.
- Service có dependency chậm trong startup cần tránh loop restart liên tục.
- Ingress public cần xác thực, TLS, rate limit, WAF hoặc guardrail mạng theo mức dữ liệu, không tự cho public chỉ vì application có HTTP port.

## 6. Background worker: hợp đồng xử lý tác vụ bất đồng bộ

Worker thường **không nhận traffic HTTP như online service**. Nó nhận nhiệm vụ từ queue/stream, xử lý side effect rồi xác nhận kết quả với broker. Runtime contract phải quy định cách xử lý bản tin bị lặp, lỗi tạm thời, lỗi không thể phục hồi và shutdown.

### 6.1. Delivery semantics và trách nhiệm của ứng dụng

Phần lớn luồng tiêu thụ bất đồng bộ cần chuẩn bị cho **message bị giao lại**. Ví dụ worker ghi kết quả vào database nhưng bị crash trước khi xác nhận message; broker có thể gửi lại message đó. Nếu handler tăng số dư hoặc gửi email lần nữa mà không kiểm tra idempotency, nghiệp vụ bị lặp.

Nên thiết kế với giả định **at-least-once hoặc semantics thực tế đã được broker công bố**, xác nhận message sau khi commit side effect và dùng idempotency key cho thao tác nghiệp vụ. Không được hứa “exactly once” end-to-end chỉ vì broker có transaction hoặc idempotent producer: hiệu lực đối với database, API downstream và email vẫn phải được chứng minh.

~~~mermaid
sequenceDiagram
    participant Q as Queue/Broker
    participant W as Worker
    participant DB as Business Store
    Q->>W: Message (messageId, businessKey)
    W->>DB: Kiểm tra idempotency / xử lý trong transaction
    DB-->>W: Committed hoặc already processed
    W->>Q: Ack sau khi xác nhận commit
    Note over W,Q: Crash trước Ack có thể dẫn tới redelivery
~~~

### 6.2. Retry và dead-letter policy

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Lỗi mạng tạm thời | Retry với backoff/jitter trong số lần được phép |
| Dependency quá tải | Giảm concurrency/backpressure; không flood retry |
| Message sai schema vĩnh viễn | Quarantine hoặc DLQ với reason code có kiểm soát |
| Side effect đã commit, Ack thất bại | Redelivery không tạo tác dụng nghiệp vụ trùng |
| Worker crash giữa nhiệm vụ | Broker lease/visibility timeout hoặc recovery semantics xử lý lại |
| Message vượt hạn xử lý | Timeout, retry hoặc đưa tới luồng điều tra theo policy |
| Queue trống lâu | Worker không bị coi là unhealthy chỉ vì không có message |

DLQ không phải thùng rác có thể bỏ qua. Cần owner, alert, retention, cách xem nội dung có phân quyền và quy trình **replay có kiểm soát**. Replay không được gây side effect trùng hoặc bỏ qua rule bảo mật.

### 6.3. Pseudocode xử lý idempotent

~~~typescript
// Ví dụ minh họa; interface queue và kho lưu phụ thuộc triển khai.
async function processMessage(message: PaymentMessage) {
  const key = message.businessEventId;

  // Thao tác lưu trạng thái nghiệp vụ phải có bảo vệ uniqueness/transaction.
  const result = await businessStore.applyOnce(key, async (tx) => {
    return tx.recordPaymentEvent(message.payload);
  });

  if (!result.committed && !result.alreadyApplied) {
    throw new Error("Uncertain business transaction outcome");
  }
}

async function onDelivery(delivery: QueueDelivery) {
  try {
    await processMessage(delivery.message);
    await delivery.ack();
  } catch (error) {
    await delivery.retryOrDeadLetter(error); // Policy hữu hạn ở broker/worker
  }
}
~~~

Đây là **pseudocode**, không phải API cụ thể của Kafka, RabbitMQ, SQS hay thư viện nào. `applyOnce` phải thật sự áp dụng uniqueness/transaction ở nơi có side effect; cách `ack`, visibility timeout và chuyển DLQ thay đổi theo broker. Với side effect ở nhiều hệ thống, cân nhắc transactional outbox, workflow state và reconciliation thay cho một transaction tưởng tượng bao trùm tất cả.

### 6.4. Worker shutdown và scaling

Khi scale down hoặc deploy version mới, worker nên:

1. Ngừng lấy message mới, tạm dừng consumer/polling phù hợp broker.
2. Cho nhiệm vụ đang chạy hoàn thành trong grace period hoặc hủy theo điểm checkpoint an toàn.
3. Ack/nack/requeue đúng hợp đồng; cập nhật lease nếu xử lý lâu và broker cho phép.
4. Flush log/telemetry, đóng kết nối và thoát.
5. Khi khởi động lại, xử lý message được giao lại một cách idempotent.

Autoscaling dựa trên queue depth có thể giảm backlog, nhưng không được tăng concurrency vô hạn nếu database/downstream chỉ chịu được mức nhỏ. Một vài broker còn yêu cầu partition assignment, rebalance hoặc giới hạn consumer group. Platform cần hỗ trợ extension point theo nguồn queue và chính sách riêng của đội ứng dụng.

## 7. Scheduled job: hợp đồng thời gian, kết thúc và chạy lặp an toàn

**Scheduled job** khác online service vì mỗi run có điểm bắt đầu/kết thúc, trạng thái thành công/thất bại và thời điểm kỳ vọng. Khác worker, nó không nhất thiết chờ message; scheduler kích hoạt một instance công việc theo lịch đã công bố.

### 7.1. Hợp đồng lịch chạy phải rõ hơn biểu thức cron

Ít nhất cần xác định:

- **Schedule expression** và **múi giờ** được hiểu theo provider thực tế.
- **Deadline bắt đầu:** nếu scheduler bị gián đoạn, một run trễ bao lâu còn có ý nghĩa?
- **Concurrency policy:** cho phép các run gối nhau, bỏ run mới hay thay run cũ.
- **Timeout/deadline của run:** công việc tối đa được chạy bao lâu?
- **Retry limit/backoff:** lỗi transient được thử lại thế nào; retry có tạo side effect lặp?
- **Idempotency/run key:** một logical period như ngày đối soát có thể bị trigger hai lần.
- **History/retention:** logs, result, output artifact và job objects được giữ bao lâu?
- **Manual trigger/backfill:** ai được chạy lại ngày cũ và giới hạn tác động?

Các từ “mỗi ngày lúc 02:00” chưa đủ để phân biệt ngày ở UTC, giờ địa phương và tình huống đổi giờ mùa hè (**DST**). Khi cần nhất quán tuyệt đối về bucket dữ liệu, chọn múi giờ và period key tường minh, có quy tắc xử lý giờ bị lặp hoặc bị bỏ.

### 7.2. Ví dụ Kubernetes CronJob

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.internal/finance/reconcile@sha256:REPLACE_WITH_REAL_DIGEST
              resources:
                requests:
                  cpu: 100m
                  memory: 128Mi
                limits:
                  memory: 512Mi
              securityContext:
                runAsNonRoot: true
                allowPrivilegeEscalation: false
~~~

Đoạn YAML minh họa **các trường Kubernetes phổ biến khi phiên bản cụm hỗ trợ**; cần kiểm tra version/controller, image digest, identity, network và quota thực tế. Với `concurrencyPolicy: Forbid`, một lần chạy theo lịch có thể bị **bỏ qua** khi run trước vẫn còn hoạt động; điều này khác với xếp hàng mọi run đến khi được chạy. `Replace` có thể làm gián đoạn run trước; `Allow` có thể chạy chồng nhau. Không chính sách nào tự cung cấp exactly-once business processing.

### 7.3. Thiết kế idempotency theo kỳ nghiệp vụ

Nếu đối soát doanh thu ngày 2026-12-01, job nên dùng business key như `reconciliation:2026-12-01` và một bản ghi trạng thái duy nhất cho logical run. Khi scheduler trigger lặp hoặc người vận hành backfill, workflow kiểm tra run đã hoàn tất, đang chạy hay có thể replay. Cần phân biệt:

- **Scheduled time:** thời điểm lẽ ra phải khởi động.
- **Actual start time:** thời điểm execution thật bắt đầu.
- **Business period:** khoảng dữ liệu cần xử lý, có thể khác cả hai thời điểm trên.

Dùng `now()` để suy ngày nghiệp vụ ở từng retry có thể khiến cùng một run xử lý hai ngày khác nhau qua mốc nửa đêm. Nên truyền/ghi **period key bất biến** khi tạo run, có timezone rõ.

### 7.4. “Chạy thành công” không chỉ là exit code 0

Một job có thể exit 0 dù chỉ xử lý một phần dữ liệu hoặc không xuất output theo hợp đồng. Đội ứng dụng cần xác định invariant nghiệp vụ, số record mong đợi, checksum hoặc watermark và cách báo cáo hoàn tất. Nền tảng nên ghi `runId`, start/end, exit status, retry count, deadline và kết quả nghiệp vụ có thể quan sát, nhưng không tự nhận biết tính đúng đắn của đối soát nếu thiếu hợp đồng từ owner.

## 8. Một mô hình lifecycle chung nhưng có tiêu chí cuối khác nhau

Platform có thể cung cấp state model để dễ hiển thị trên portal; tuy nhiên cần phân biệt **trạng thái cấp phát**, **trạng thái rollout** và **trạng thái thực thi một nhiệm vụ**.

~~~mermaid
flowchart TD
    A[Runtime request] --> B[Validate owner, quota, policy]
    B --> C[Resolve image, config, identity]
    C --> D[Reconcile desired resource]
    D --> E{Kind?}
    E -->|onlineService| F[Rollout + readiness + routing]
    E -->|backgroundWorker| G[Consumer running + broker connectivity]
    E -->|scheduledJob| H[Schedule registered + test run nếu yêu cầu]
    F --> I[Observe service traffic SLI]
    G --> J[Observe lag, retries, DLQ]
    H --> K[Observe mỗi run, lateness, completion]
~~~

Nền tảng nên công bố các trạng thái như `ACCEPTED`, `VALIDATED`, `PROVISIONING`, `CONFIGURED`, `ACTIVE`, `DEGRADED`, `FAILED` theo **định nghĩa từng workload**. Ví dụ:

- Online service có thể chỉ được coi `ACTIVE` khi endpoint/route và replicas đã vượt qua readiness theo contract.
- Worker có thể `ACTIVE` khi consumer đã khởi động đúng binding, nhưng điều đó không chứng minh message nghiệp vụ xử lý thành công; cần SLI riêng.
- Scheduled job có thể `SCHEDULED` khi lịch đã đăng ký, trong khi run đầu tiên chưa tới; không nên gắn “RUN_SUCCESS” giả.

Một scheduled job **không có pod chạy giữa hai lịch** là bình thường, khác với một Deployment API bị mất toàn bộ replicas. Vì vậy rule cảnh báo và trạng thái không được áp dụng chung một cách máy móc.

## 9. Tài nguyên, placement, isolation và autoscaling theo workload

Cung cấp runtime có trách nhiệm nghĩa là nền tảng phải quản lý quota, placement và mức cô lập hợp lý; developer chỉ chọn một số **resource profile** đã được duyệt thay vì yêu cầu mọi khả năng cloud.

| Khía cạnh | Online service | Worker | Scheduled job |
| --- | --- | --- | --- |
| Requests/limits | Dựa vào load và latency | Dựa vào cost/task và throughput | Dựa vào peak memory, run duration |
| Scale | Replicas/HPA dựa CPU/traffic/custom metrics | Queue depth/lag, max concurrency, downstream capacity | Parallelism, concurrency policy và job quota |
| Availability | Nhiều replicas, zone/pod spread khi có SLO | Consumer group và khả năng phục hồi | Retry có hạn, lịch dự phòng/backfill |
| Capacity guardrail | Traffic limit và scale max | Broker/downstream protection | Concurrent run cap, per-run deadline |
| Placement | Region, topology, network | Gần broker/dữ liệu, network policy | Batch pool riêng hoặc ưu tiên thấp theo chính sách |
| Chi phí | Idle capacity và autoscale | Polling/scale-to-zero phù hợp semantics | Thời lượng × tài nguyên mỗi run |

### Resource profile là hợp đồng, không phải “một size cho mọi thứ”

Ví dụ `small` có thể map thành CPU/memory requests và limits mặc định, nhưng phải có **mức hợp lệ theo workload**, cảnh báo overcommit và khả năng yêu cầu ngoại lệ. Một `batch-small` có deadline dài khác với một API `small` yêu cầu latency thấp; chi phí/priority phải được quyết định theo chính sách.

Với Kubernetes, **requests** chủ yếu ảnh hưởng scheduling và chia sẻ tài nguyên; **limits** giới hạn mức sử dụng theo cơ chế thực tế của CPU/memory. Không nên viết rằng setting CPU limit luôn cải thiện hiệu năng; một limit quá thấp có thể gây throttling và tăng latency.

### Scale-to-zero không áp dụng giống nhau

Worker có thể scale-to-zero nếu queue scaler và broker integration bảo đảm không mất thông báo, nhưng có cold start/latency. Online service có thể hỗ trợ scale-to-zero trong một số runtime, song SLO và tính sẵn sàng phải được xem xét. Scheduled job vốn chỉ chạy khi được kích hoạt; không nên đặt một “min replicas = 1” chung khiến job chạy liên tục ngoài lịch.

## 10. Service identity, configuration, secret và network là hợp đồng chung

Một IDP không nên để template tự điền cloud credential hoặc tạo secret tĩnh trong repository. **Workload identity** và **secret references** phải được quyết định qua policy, provisioning và provider.

### Giao ước tối thiểu

- Mỗi workload có danh tính workload riêng theo môi trường, không dùng token admin chung.
- Chỉ được truy cập những queue, database, bucket, API và secret đúng owner/scope.
- Credential ngắn hạn hoặc federation/workload identity khi môi trường hỗ trợ; không nhúng private key vào image.
- Config và secret tách biệt. Config có thể khai báo trong repo; secret value nằm ở secret manager hoặc cơ chế được bảo vệ.
- Network egress/ingress có mặc định an toàn. Worker và job không cần public ingress chỉ vì chạy container.
- Phân loại dữ liệu ảnh hưởng đến region, log retention, volume encryption và quyền quan sát.

Ví dụ tham chiếu secret trong Deployment Kubernetes:

~~~yaml
env:
  - name: PAYMENT_API_ENDPOINT
    value: "https://payment.internal.example"
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payment-worker-credentials
        key: token
~~~

Đây là một ví dụ cơ chế **đọc secret từ Kubernetes Secret**, không có nghĩa đây luôn là lựa chọn bảo mật tốt nhất: Kubernetes Secret vẫn cần encryption at rest, RBAC, quyền tạo/sửa, rotation và chính sách phân phối phù hợp. Nếu có workload identity gọi API không cần static token, nên cân nhắc tránh token dài hạn.

### Không coi cấu hình ở template là policy enforcement

Nếu template sinh `runAsNonRoot`, một đội có thể sửa manifest sau đó. Nền tảng phải dùng CI policy, admission/IAM/network/provider rules phù hợp để **chặn thay đổi trái chính sách tại điểm áp dụng**. Tương tự, request API có `ownerRef` hợp lệ về cú pháp chưa chứng minh caller được tạo tài nguyên cho đội đó.

## 11. Artifact, deployment và ranh giới giữa build với run

Runtime contract chỉ có ý nghĩa nếu biết **artifact nào thực sự được chạy**. Một project template có thể sinh `Dockerfile` và workflow, nhưng platform runtime nên nhận artifact đã build/scan/approve với định danh bất biến.

### Chuỗi phát hành đề xuất

1. Đội ứng dụng thay source, chạy test và build image/package.
2. CI kiểm tra dependency, secret, policy, provenance/SBOM theo quy định.
3. Artifact được push lên registry và được định danh bằng **digest/immutable revision**.
4. CD hoặc GitOps ghi desired state cho đúng environment cùng config/identity được duyệt.
5. Runtime reconcile artifact vào hạ tầng, xác minh rollout, health/lag/job registration tùy loại.
6. Portal hiển thị version source, artifact digest, desired/observed state và đường tới log/dashboard.
7. Trong canary/rollback, việc chuyển revision phải đi theo quyền và chính sách từng môi trường.

### Tránh “build lại” trong runtime provisioning

Một luồng `create workload` không nên tự ý cài package từ internet và build source bằng quyền cluster-admin. Tách build môi trường untrusted khỏi deploy môi trường được bảo vệ giúp có provenance, khả năng tái lập và giới hạn phạm vi credential. Nếu IDP cung cấp source-to-image, quá trình build vẫn cần sandbox và hợp đồng đầu ra rõ, không trộn tùy tiện với hành động cấp quyền production.

### Khả năng rollback theo loại workload

- API: có thể rollback image khi lỗi, nhưng phải xem API/data compatibility và request đang xử lý.
- Worker: phiên bản mới/cũ có thể xử lý chung một queue trong rollout; cần schema message và khả năng tiêu thụ tương thích.
- Scheduled job: rollback image chỉ ảnh hưởng run tương lai nếu chưa được kích hoạt; run đang xử lý và output đã ghi cần cơ chế phục hồi riêng.

**Rollback code không tự rollback dữ liệu hoặc side effects**. Cần xử lý migration database, ack message và output batch bằng quy trình ứng dụng/đội sở hữu.

## 12. Kết nối runtime contract với project templates và self-service API

Ở tầng trải nghiệm, developer không cần biết mọi chi tiết resource, nhưng cần nhìn thấy lựa chọn và kết quả có ý nghĩa.

### Một luồng tạo runtime workload

~~~mermaid
sequenceDiagram
    participant D as Developer Portal
    participant A as Self-service API
    participant P as Policy + Identity
    participant T as Template/Runtime Registry
    participant C as Control Plane
    participant R as Runtime Provider
    participant S as Service Catalog
    D->>A: Create workload (kind, owner, profile)
    A->>P: Validate caller + scope + quota
    A->>T: Resolve supported contract/template version
    T-->>A: Version + approved capabilities
    A->>C: Operation ID + desired workload
    C->>R: Reconcile resources with scoped identity
    R-->>C: Provider resource IDs + observed status
    C->>S: Register/update component & links
    C-->>A: Operation state + actual outputs
    A-->>D: Repo/deployment/catalog/dashboard URLs
~~~

### Cấu trúc API minh họa

~~~json
{
  "templateId": "node-http-service",
  "service": {
    "name": "orders-api",
    "ownerRef": "group:default/team-checkout"
  },
  "runtime": {
    "kind": "onlineService",
    "environment": "dev",
    "profile": "small",
    "exposure": "internal"
  },
  "idempotencyKey": "request-8127"
}
~~~

Đây là schema **nội bộ minh họa**. Backend phải kiểm tra identity thật thay vì tin `ownerRef` từ request, xác nhận resource profile/visibility được phép và trả `operationId` có trạng thái. Khi một bước như catalog registration lỗi sau khi Deployment đã có, API phải hiển thị **partial failure** và hỗ trợ retry an toàn thay vì tạo lại mọi tài nguyên.

### Output contract cho developer

| Output | Vì sao cần |
| --- | --- |
| `serviceRef` / catalog entity | Tìm owner, tài liệu, dependency và lifecycle |
| `workloadId` / provider resource ID | Hỗ trợ vận hành, reconciliation, audit |
| `environment` và `revision` | Biết workload nào đang được triển khai |
| Endpoint/queue binding/schedule ref | Tương ứng loại workload, không suy đoán URL |
| CI/CD run link | Xem build, policy và rollout |
| Logs, metrics, traces, dashboard | Điều tra và đo hoạt động |
| Current operation status | Biết đang cấp phát, chờ, ready hay failed |
| Runbook và support route | Người chịu trách nhiệm khi sự cố xảy ra |

Dữ liệu output phải lấy từ provider/catalog đã đọc lại, **không tạo URL bằng cách nối chuỗi rồi tuyên bố sẵn sàng**.

## 13. Service catalog như một bảng điều khiển vòng đời runtime

Service catalog không chỉ là danh sách repository. Nó nên giúp developer và đội vận hành hiểu **một service có những workload nào**, ai sở hữu, trạng thái môi trường, phụ thuộc và đường xử lý sự cố.

### Đề xuất mô hình entity

Một component nghiệp vụ có thể liên kết tới nhiều runtime workload. Ví dụ:

~~~text
Component: checkout-platform
Owner: team-checkout
Repository: example-org/checkout-platform

Workloads:
  - orders-api
    kind: onlineService
    envs: dev, staging, production
    ingress: internal
    status: healthy
  - payment-events-worker
    kind: backgroundWorker
    envs: dev, production
    queue: checkout-payment-events
    status: running, lag monitored
  - daily-reconciliation
    kind: scheduledJob
    envs: dev, production
    schedule: 02:00 UTC
    status: scheduled, last run outcome available
~~~

Đây là **cách trình bày khái niệm**, không khẳng định một catalog sản phẩm cụ thể hỗ trợ các trường trên mặc định. Có thể cần custom entity kinds, relations hoặc annotations có schema. Catalog metadata nên liên kết đến nguồn sự thật provider để tránh tình trạng repo ghi “healthy” từ tuần trước trong khi runtime đang lỗi.

### Những liên kết nên có

- Ownership và runtime support profile.
- API route hoặc queue/job binding, với quyền xem phù hợp.
- Deployment revision, current image digest, workload configuration version.
- Logs/traces/metrics, alerts, SLO và incident runbooks.
- Dependency và data classification/region.
- Template/contract version đang dùng và deprecation notice.

Những giá trị nhạy cảm như secret, token, raw payload hay dữ liệu cá nhân không nên được đưa lên catalog. Việc catalog “đã đăng ký” cũng không thay thế kiểm chứng **đã chạy đúng trạng thái**.

## 14. Quan sát theo hợp đồng: telemetry chung, tín hiệu chuyên biệt

Nền tảng nên cung cấp OpenTelemetry hoặc cơ chế chuẩn hóa signals/logs tương đương, nhưng **không áp cùng một bộ SLI cho mọi workload**.

| Workload | Signals quan trọng | Ví dụ tiêu chí cảnh báo |
| --- | --- | --- |
| API | Request rate, error rate, latency distribution, saturation, readiness | Error budget burn, latency vượt mục tiêu |
| Worker | Queue depth, oldest message age, processing duration, success/retry/DLQ, consumer lag | Lag tăng lâu, DLQ phát sinh, throughput giảm |
| Scheduled job | Scheduled vs actual start, run duration, completed/failed, missed runs, last successful logical period | Chưa hoàn thành kỳ đúng deadline |
| Chung | CPU/memory, restarts, OOM, image revision, config version, deployment errors | Resource pressure, crash loop, rollout thất bại |

**Tránh kết luận dựa trên một metric đơn lẻ.** Queue depth 0 có thể là bình thường khi không có nhiệm vụ. Job không có pod giữa hai lịch cũng là bình thường. API trả readiness 200 không chứng minh mức lỗi request nghiệp vụ nằm trong SLO.

### Ví dụ tên metric do tổ chức tự định nghĩa

~~~text
http_server_request_duration_seconds{service_name="orders-api",route="/orders"}
worker_messages_processed_total{service_name="payment-events-worker",outcome="success"}
worker_oldest_unprocessed_age_seconds{service_name="payment-events-worker"}
scheduled_job_last_success_timestamp_seconds{job_name="daily-reconciliation"}
scheduled_job_run_duration_seconds{job_name="daily-reconciliation",result="success"}
~~~

Tên và label chỉ mang tính minh họa; khi triển khai thực tế cần căn theo **semantic conventions/metric naming** của telemetry stack đang dùng. Không đưa `userId`, request ID, order ID hay message ID không giới hạn vào metric labels vì cardinality có thể bùng nổ; dùng tracing/log đã kiểm soát để liên kết chi tiết.

### Tracing xuyên kiểu workload

Một HTTP request có thể phát event cho worker, sau đó worker ghi kết quả mà scheduled job đối soát. Nếu middleware/SDK hỗ trợ, nên truyền context theo chuẩn trace context tương ứng qua broker, nhưng không để việc mất trace context làm hỏng nghiệp vụ. **Correlation ID** và business key phải được phân biệt: trace phục vụ quan sát, idempotency key phục vụ tính đúng đắn.

## 15. SLO và trách nhiệm khi workload lỗi

Runtime contract cần xác định **SLO do platform cam kết** và **SLO do service owner cam kết**. Không thể bảo đảm API business thành công chỉ nhờ Kubernetes healthy; cũng không thể quy lỗi queue provider cho business logic khi broker có sự cố.

### Phân lớp trách nhiệm

| Bề mặt | Platform Team chịu trách nhiệm chính | Application/Service Owner chịu trách nhiệm chính |
| --- | --- | --- |
| Runtime availability | Cluster/runner/service discovery theo SLO đã công bố | App handler, dependency và behavior |
| Deployment path | Control plane, GitOps/CD integration, artifact policy | Phiên bản ứng dụng và quyết định rollout |
| Resource/quotas | Profile, scheduling, capacity planning và policy | Chọn profile phù hợp, tuning app |
| HTTP behavior | Routing/load balancer infrastructure | Endpoint, readiness semantics, request correctness |
| Queue/broker integration | Broker capability, binding và metric exposure | Handler idempotency, retry semantics, DLQ triage |
| Scheduler | Cơ chế kích hoạt, lịch và trạng thái job | Tính đúng đắn từng run, deadline nghiệp vụ |
| Telemetry | Collector/backend, các mặc định và dashboard nền | Instrumentation nghiệp vụ, SLO, runbook |
| Security | Identity, admission, secret distribution, network guards | Xử lý dữ liệu, code, library và quyền cần thiết |

Một trách nhiệm có thể được chia trong tổ chức nhỏ, nhưng hợp đồng vẫn cần **ai điều tra đầu tiên**, **ai sửa nguồn lỗi** và **khi nào escalation**. Lịch trực/on-call phải dựa trên cấu hình/đội thực sự, không tự tạo từ service name.

### Ví dụ SLO có thể kiểm chứng

- Online service: trong cửa sổ được công bố, tỷ lệ request hợp lệ thành công theo định nghĩa business và độ trễ dưới ngưỡng.
- Worker: một tỷ lệ nhiệm vụ hợp lệ được xử lý trong thời gian từ enqueue đến hoàn tất; DLQ theo ngưỡng và có người điều tra.
- Scheduled job: mỗi business period cần hoàn tất trước deadline; báo nếu không có run hoặc last successful period bị tụt.
- Platform: provisioning API nhận/hoàn tất operation trong thời gian cam kết khi provider khả dụng; deployment controller phản ánh desired state đúng với giới hạn vận hành.

Không nên bịa các mức “99.9%” hay “dưới 200 ms” là cam kết mặc định của IDP. Giá trị mục tiêu phải được sản phẩm nền tảng và đội dịch vụ thống nhất theo nhu cầu, capacity và chi phí thực.

## 16. Guardrails và chính sách chạy theo loại workload

**Golden path** phải giảm rủi ro mà không làm mất quyền tự chủ. Những policy nên rõ, có lý do và thực thi tại nơi có thẩm quyền.

| Chính sách | Online service | Worker | Scheduled job |
| --- | --- | --- | --- |
| Workload identity và least privilege | Bắt buộc | Bắt buộc cho broker/downstream | Bắt buộc khi job truy cập dữ liệu |
| Approved image/provenance | Có | Có | Có |
| Resource profile/quota | Requests, replicas, autoscale max | Worker count/concurrency, queue quota | Run parallelism, timeout, compute budget |
| Network ingress | Chọn internal/public theo duyệt | Mặc định không public | Mặc định không public |
| Data classification | TLS/access/log redaction | Message payload/retention/DLQ | Output/period data/retention |
| Restart/retry guard | Tránh crash-loop và retries vô hạn | Bounded retries, poison handling | Bounded attempts, deadlines |
| Telemetry/ownership | Route/error/latency và owner | Backlog/DLQ và owner | Last run/deadline và owner |

**Policy-as-code ở CI** giúp phát hiện nhanh file cấu hình sai, nhưng authorization/quota/admission phải được áp dụng thêm ở self-service API, CD/provider và runtime nơi thao tác có side effect. Một manifest sinh từ template chuẩn có thể bị chỉnh sau đó, vì vậy không coi “file ban đầu đúng” là bằng chứng tuân thủ vĩnh viễn.

### Xử lý ngoại lệ

Một online service đặc thù có WebSocket lâu có thể cần grace period dài; một worker xử lý ML có thể cần GPU; một job đối soát có deadline sau 6 giờ. IDP nên có **extension point và approval path**: ghi lý do, owner, phạm vi, thời hạn và phép kiểm tra bổ sung. Nếu mọi yêu cầu phải đi qua ticket thủ công, platform chưa tạo được giá trị self-service thực sự.

## 17. Nâng version runtime contract mà không phá dịch vụ đang chạy

Khi platform phát hành `idp.example/v2`, không nên giả định các manifest `v1` sẽ tự chuyển và mọi workload vẫn tương thích. Cần **versioning, compatibility matrix và migration path**.

| Thay đổi | Rủi ro | Kế hoạch |
| --- | --- | --- |
| Đổi tên `execution.runtimeProfile` | Repo cũ không parse | API version/schema migration, alias có thời hạn |
| Đổi mặc định readiness | Pod không nhận traffic | Test với golden repos và rollout theo cohort |
| Nâng base image/toolchain | Runtime incompatibility | Build/test consumer apps, image scan |
| Đổi broker delivery policy | Message bị lặp hoặc mất tiến độ | Contract test, replay/idempotency review |
| Thay scheduler timezone | Business period có thể khác | Migration theo lịch, kiểm tra DST và period keys |
| Thay quota/autoscale defaults | Cost/latency và overload downstream | Preview ảnh hưởng, thông báo owner |
| Nâng module IaC/Helm dùng chung | Resource diff và khả năng thay thế | Plan, approval, canary, rollback/roll-forward |

**Phiên bản contract, phiên bản template, phiên bản deployment và image digest là các đối tượng khác nhau.** Nâng template chỉ tác động các lần tạo dự án tương lai trừ khi có cơ chế update riêng; nâng một API runtime trung tâm có thể ảnh hưởng consumers hiện tại ngay nếu hợp đồng không giữ tương thích.

Khi thay đổi không tương thích, nên hỗ trợ giai đoạn cùng tồn tại v1/v2, adapter có kiểm soát hoặc migration PR/codemod, có support window và telemetry đo còn bao nhiêu consumers dùng contract cũ.

## 18. Kiểm thử hợp đồng trước khi công bố golden path

Một runtime contract phải được kiểm thử **như một sản phẩm**, không chỉ kiểm tra schema có parse được. Đội nền tảng cần test cả output của template và các thao tác runtime thật trong sandbox.

### Ma trận nghiệm thu

| Kiểm tra | API | Worker | Scheduled job |
| --- | --- | --- | --- |
| Schema và input validation | Port/probe hợp lệ | Binding/concurrency hợp lệ | Cron/timezone/deadline hợp lệ |
| Build từ template | Biên dịch và test | Biên dịch và test | Biên dịch và test |
| Deploy sandbox | Endpoint/route có thật | Consumer kết nối broker test | Schedule/job đăng ký được |
| Health/lifecycle | Readiness và graceful shutdown | Drain, ack/nack/requeue | Exit code, timeout, job status |
| Failure semantics | Downstream timeout không crash-loop | Redelivery, DLQ, retry | Missed run, overlap, backfill |
| Autoscaling/quota | HPA/route test | Backlog/lag scaling, downstream cap | Parallelism và deadline |
| Security/policy | Image, identity, ingress | Queue secret, egress, DLQ access | Dữ liệu và retention |
| Observability | Request rate/error/latency | Throughput, lag, retries, DLQ | Last success, duration, deadline |
| Handoff/catalog | Endpoint và owner đúng | Queue binding/ref và owner đúng | Schedule/last run và owner đúng |
| Reconciliation | Provider timeout, rollback | Consumer crash, reconnect | Scheduler downtime/duplicate trigger |

### BDD: online service

~~~text
Given: orders-api được tạo từ approved template
And:   image đã qua policy, owner có quyền triển khai dev
When:  runtime triển khai revision mới
Then:  route chỉ gửi traffic đến instance ready
And:   ứng dụng có thể xử lý request thử theo hợp đồng
When:  instance nhận tín hiệu dừng
Then:  nó ngừng nhận request mới và xử lý in-flight trong grace period
And:   dashboard/observed revision phản ánh trạng thái thực
~~~

### BDD: background worker

~~~text
Given: payment-events-worker nhận message E với business key K
When:  handler commit side effect rồi crash trước khi Ack
Then:  broker có thể giao lại E theo semantics đang dùng
And:   handler không tạo side effect nghiệp vụ trùng với key K
When:  message lỗi vĩnh viễn và vượt retry policy
Then:  message được quarantine/DLQ và có tín hiệu vận hành
~~~

### BDD: scheduled job

~~~text
Given: daily-reconciliation chạy lúc 02:00 UTC hằng ngày
And:   run của ngày trước vẫn đang xử lý
When:  scheduler đến lịch tiếp theo với concurrency=Forbid
Then:  không có hai run chồng nhau theo policy controller
And:   trường hợp run bị bỏ/trễ được ghi nhận để đánh giá business deadline
When:  run bị trigger lại với cùng business period
Then:  ứng dụng không nhân đôi side effect cho kỳ đã xử lý
~~~

Không chạy fault injection trên môi trường production chỉ để “thử chịu lỗi”. Sử dụng broker/namespace/schedule sandbox có quyền giới hạn, cleanup tự động có điều kiện và giữ bằng chứng test đã làm sạch dữ liệu nhạy cảm.

## 19. Tình huống tổng hợp: một sản phẩm, ba runtime workloads

Giả sử đội Checkout muốn vận hành quy trình đặt hàng và thanh toán trên cùng IDP:

| Workload | Hợp đồng chủ yếu | Điều kiện bàn giao |
| --- | --- | --- |
| `orders-api` | HTTP 8080, internal route, ready/liveness, min 2 replicas, profile small | Route và 2 instances healthy; contract smoke thành công |
| `payment-events-worker` | Queue binding, at-least-once handling, retry/DLQ, scaling theo backlog | Consumer nối được broker, quyền đúng, test redelivery đạt |
| `daily-reconciliation` | Lịch 02:00 UTC, Forbid overlap, deadline, logical period key | Lịch đã đăng ký, test run hợp lệ, có cảnh báo khi run trễ/lỗi |

### Quy trình tạo và triển khai

**Bước 1 — Developer chọn golden path.** Portal cho phép chọn kiểu online, worker hoặc scheduled job. Các field hiện ra theo loại workload; owner và quota được kiểm tra bằng identity thật.

**Bước 2 — Template sinh repository.** Project template tạo source skeleton, test, CI caller, tài liệu, catalog metadata và runtime manifest. Các component chung được tham chiếu theo version, không copy toàn bộ logic nền tảng.

**Bước 3 — CI build artifact và kiểm tra chính sách.** Từ checkout sạch, dự án lint/test/build thành công; dependency và image được scan theo policy, artifact phát hành theo digest.

**Bước 4 — Self-service API nhận deployment request.** Backend kiểm tra caller, owner, environment, resource profile, queue binding/schedule, quota và manifest version. Operation ID được cấp để theo dõi bất đồng bộ.

**Bước 5 — Runtime control plane reconcile.** Với API tạo Deployment/Service/route; worker tạo consumer và binding; job đăng ký schedule. Engine có thể khác nhau nhưng giữ output contract nhất quán.

**Bước 6 — Kiểm chứng theo workload.** API kiểm tra readiness/traffic; worker kiểm tra consumer/ack test; job kiểm tra schedule/run history. IDP không gắn một cờ “Pod Running” chung cho ba workload.

**Bước 7 — Đăng ký catalog và quan sát.** Catalog cung cấp owner, artifact, tài nguyên, dashboard, runbooks. Alert cho API dựa error/latency; worker dựa lag/DLQ; job dựa missed deadline/last success.

**Bước 8 — Vận hành sau bàn giao.** Application Team sở hữu business behavior, idempotency và chất lượng kết quả; Platform Team sở hữu runtime capability, identity, policy, scaling mechanism và hỗ trợ. Hai bên phối hợp qua SLO, versioning, incident response và migration.

### Khi có sự cố, hướng điều tra khác nhau

- **API liên tục 5xx:** kiểm tra revision mới, route/readiness, downstream, traces, error rate và có thể rollback app.
- **Worker lag tăng:** phân biệt producer traffic, worker throughput, broker outage, poison messages và giới hạn downstream. Tăng replicas bừa bãi có thể làm database quá tải.
- **Job không chạy hôm nay:** kiểm tra scheduler, timezone, concurrency/missed-start policy, quota, run history và business period; không coi “không có pod chạy ngay bây giờ” là bằng chứng lỗi.

## 20. Các phản mẫu thường gặp

| Phản mẫu | Vì sao gây vấn đề | Thiết kế thay thế |
| --- | --- | --- |
| Mọi workload là Deployment HTTP | Worker/job bị ép có ingress, cron không có run history | Hợp đồng phân loại workload |
| Chỉ kiểm tra container `Running` | Không chứng minh readiness, xử lý message hay batch success | SLI/acceptance theo loại |
| Tất cả dùng chung token cloud admin | Tăng blast radius và rủi ro rò rỉ | Workload identity và least privilege |
| Retry message vô hạn | Poison message, tải downstream và chi phí | Backoff hữu hạn, DLQ và runbook |
| Worker ack trước khi commit nghiệp vụ | Có thể mất xử lý khi crash | Ack theo business transaction semantics |
| CronJob luôn “đúng một lần” | Controller/broker không bảo đảm exactly-once side effect | Idempotency theo logical period và reconciliation |
| Liveness phụ thuộc database mọi lúc | Outage downstream có thể gây restart storm | Liveness nội bộ, readiness/degraded và metrics riêng |
| Scale chỉ theo CPU cho worker | Queue lag có thể tăng dù CPU thấp | Lag/backlog và capacity downstream |
| Mặc định public ingress | Mở bề mặt tấn công không cần thiết | Private network + explicit exposure approval |
| Đổi template là tự cập nhật runtime cũ | Snapshot và dependency được pin không tự đổi | Version inventory và migration/release riêng |
| Cùng dashboard/alert cho tất cả | Báo giả hoặc bỏ lọt lỗi nghiệp vụ | Profile telemetry per workload |
| Không có contract ownership | Sự cố giữa platform/app không ai xử lý | Handoff, runbook, SLO và escalation |

## 21. Đo trải nghiệm nhà phát triển và hiệu quả runtime platform

Đội nền tảng cần đo giá trị theo **hành trình developer**: từ chọn template, khởi tạo, build, triển khai đến vận hành. Không chỉ đếm số namespace hoặc Deployment.

| Chỉ số | Cách đo | Câu hỏi cần trả lời |
| --- | --- | --- |
| Time to first running workload | Từ yêu cầu hợp lệ đến trạng thái nghiệm thu theo workload | Golden path có giúp đi vào vận hành nhanh? |
| First deployment success rate | Tỷ lệ triển khai đầu tiên đạt acceptance | Template/runtime contract có khớp? |
| Provisioning failure rate | Lỗi theo template version, kind và step | Vấn đề ở schema, policy, provider hay artifact? |
| Time to first observable signal | Từ deploy đến log/metric/trace hoặc job result đầu tiên | Developer có tự điều tra được? |
| Runtime policy denial rate | Deny theo lý do, kind, environment | Form/default có gây khó hiểu? |
| Rollback/recovery time | Thời gian phát hiện và khôi phục sự cố triển khai | Runbook và platform control plane có hiệu quả? |
| Worker lag/DLQ visibility | % worker có metric/alert thích hợp | Có thấy được lỗi bất đồng bộ? |
| Scheduled job deadline coverage | % job có kỳ thành công/deadline được theo dõi | Công việc theo lịch có thể tin cậy? |
| Runtime resource efficiency | CPU/memory utilization, cost theo workload profile | Profile có phù hợp thực tế? |
| Developer satisfaction | Phản hồi về template, deploy, log, quota, ngoại lệ | Platform có được dùng như sản phẩm? |

Phân đoạn theo kind, template/runtime contract version, environment và owner class ở mức thích hợp; không đưa thông tin nhạy cảm hoặc high-cardinality IDs vào metric labels. Kết hợp số liệu với phỏng vấn để biết lý do chọn đường vòng ngoài golden path.

### Cách diễn giải kết quả

Nếu service deploy thành công 98% nhưng worker có tỷ lệ DLQ cao, việc tối ưu tốc độ tạo Deployment không giải quyết đúng vấn đề. Cần xem message schema, idempotency, retry và năng lực quan sát/triage. Nếu các scheduled job thường trễ deadline dù pod không lỗi, cần đánh giá quota, concurrency, thời gian chạy, missed schedule hoặc quy tắc business period.

Chỉ số runtime tốt phải phản ánh **kết quả người dùng cần**, không chỉ tài nguyên hạ tầng đã tồn tại.

## 22. Checklist thiết kế hợp đồng chạy trong IDP

### Hợp đồng và kiến trúc

- [ ] Có phân loại rõ online service, background worker và scheduled job.
- [ ] Có schema/version cho phần chung, phần riêng và các tổ hợp được hỗ trợ.
- [ ] Có contract về input, output, failure, trạng thái và trách nhiệm owner.
- [ ] Template, reusable component, artifact và runtime contract được version hóa riêng.
- [ ] Có mặc định an toàn và đường xin ngoại lệ có kiểm chứng.

### Vận hành theo workload

- [ ] Online service có startup/readiness/liveness hợp lý, graceful shutdown và route policy.
- [ ] Worker có delivery assumption, idempotency, ack timing, bounded retry, DLQ và drain.
- [ ] Scheduled job có cron/timezone, concurrency, missed-start, deadline, logical period và backfill.
- [ ] Mỗi loại có resource profile, quota, scaling policy và bảo vệ downstream phù hợp.
- [ ] Image digest, secret references, identity, network, dữ liệu và policy được kiểm tra tại điểm thực thi.

### Tích hợp và nghiệm thu

- [ ] Self-service API xác thực caller/owner, kiểm tra quota và operation idempotency.
- [ ] Control plane đọc lại provider resource IDs/observed state; không suy READY từ file manifest.
- [ ] Service catalog có owner, môi trường, revision, links và support route đúng thực tế.
- [ ] Monitoring theo loại workload: latency/error, queue lag/DLQ và scheduled job deadlines.
- [ ] Có sandbox end-to-end, failure injection, consumer tests, rollout/canary và rollback policy.
- [ ] Có chỉ số DX: first running workload, lỗi ban đầu, time to telemetry và hỗ trợ.
- [ ] Có hướng dẫn migration/deprecation khi contract hoặc runtime engine thay đổi.

**Kết luận:** cung cấp hợp đồng chạy dịch vụ, tác vụ nền và công việc theo lịch là cách Internal Developer Platform chuyển các khả năng hạ tầng phức tạp thành **giao diện tự phục vụ có cam kết rõ ràng**. Online service cần bảo đảm phục vụ request và shutdown; worker cần xử lý message an toàn, idempotent; scheduled job cần bảo đảm quy tắc lịch và kết quả của từng run. Khi hợp đồng này được gắn với template, self-service API, policy bảo vệ, catalog và telemetry, developer có thể tập trung vào nghiệp vụ trong khi nền tảng duy trì những tiêu chuẩn vận hành có thể kiểm chứng.
