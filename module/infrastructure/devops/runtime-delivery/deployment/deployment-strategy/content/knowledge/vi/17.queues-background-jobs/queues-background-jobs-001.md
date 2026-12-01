# Nhận diện khác biệt giữa triển khai dịch vụ nhận HTTP và consumer hàng đợi

> **Chương: Hàng đợi và tác vụ nền.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này phân biệt hai loại workload khi phát hành: **dịch vụ nhận request HTTP** và **consumer lấy message từ hàng đợi để xử lý nền**. Chúng có thể dùng cùng Deployment strategy, nhưng cơ chế phân phối công việc, shutdown, xác nhận xử lý và rollback khác nhau.

## 1. Hai loại workload, hai cách nhận công việc

### Dịch vụ nhận HTTP

Một HTTP service thường nhận request từ load balancer, Ingress, API gateway hoặc client trực tiếp. Router chọn một instance đủ điều kiện, instance xử lý request và trả response trong thời gian kết nối. Khi rollout, mục tiêu là:

- Ngừng gửi request mới tới instance sắp dừng.
- Cho request và kết nối đang chạy hoàn tất hoặc đóng theo deadline.
- Đưa instance mới vào routing sau khi startup và readiness đạt.
- Giữ error rate, latency và capacity trong SLO.

### Consumer hàng đợi

Queue consumer chủ động kết nối tới broker, nhận message, xử lý rồi xác nhận (acknowledge/commit) để broker biết message đã được xử lý theo semantics của hệ thống. Broker hoặc consumer group quyết định message/partition được giao cho worker nào. Khi rollout, mục tiêu là:

- Ngừng lấy message mới từ consumer sắp dừng.
- Hoàn tất, checkpoint hoặc để message được giao lại an toàn.
- Chỉ ack/commit khi kết quả đã được ghi bền vững theo hợp đồng.
- Tránh mất message, xử lý trùng ngoài kiểm soát hoặc làm sai thứ tự.
- Giữ queue lag và thời gian hoàn tất công việc trong ngưỡng.

Điểm khác biệt cốt lõi: HTTP thường được điều phối bằng routing tới backend; queue consumer nhận công việc thông qua cơ chế delivery, acknowledgement, offset và partition của broker. Đổi Service selector hoặc readiness của Pod không tự dừng consumer đang poll queue.

## 2. So sánh trực tiếp HTTP service và queue consumer

| Tiêu chí | HTTP service | Queue consumer |
| --- | --- | --- |
| Nguồn công việc | Client/gateway gửi request | Broker giao message hoặc consumer poll |
| Cơ chế phân phối | Load balancer, Ingress, Service mesh, client routing | Queue, subscription, consumer group, partition |
| Đơn vị được điều phối | Request hoặc connection tùy tầng | Message, batch, partition hoặc lease |
| Tín hiệu sẵn sàng | Readiness để router chọn backend | Ứng dụng sẵn sàng kết nối và nhận message; broker không tự hiểu Kubernetes readiness |
| Ngừng nhận việc mới | Rút endpoint/route, đóng listener hoặc ngừng accept | Pause/stop polling, cancel subscription hoặc ngừng fetch |
| Công việc đang chạy | In-flight HTTP request/stream | In-flight message, batch, partition task |
| Xác nhận hoàn tất | Trả response; client có thể retry nếu timeout | Ack, commit offset hoặc xóa message khỏi queue |
| Khi process chết giữa xử lý | Client có thể timeout và gửi lại | Broker thường redeliver hoặc consumer đọc lại tùy cơ chế ack/offset |
| Nguy cơ trùng | Retry request sau timeout | Redelivery, rebalance, retry và commit/ack không đúng thời điểm |
| Thứ tự | Thường không có thứ tự toàn cục giữa request | Có thể có thứ tự theo queue/partition/key, tùy broker |
| Metric chính | RPS, 4xx/5xx, latency, active connections | Queue lag, oldest message age, in-flight, ack rate, retry, DLQ |
| Autoscaling | RPS, concurrency, CPU, latency | Queue depth/lag, oldest age, processing rate, partition count |
| Rollback | Chuyển route về phiên bản ổn định | Cần tương thích message, dữ liệu đã commit và side effect đã thực hiện |

## 3. Vì sao readiness của Pod không đủ để điều khiển consumer?

Với HTTP service, readiness probe thường phản ánh việc Pod có nên nhận request mới qua Kubernetes Service hay không. Khi readiness thất bại, EndpointSlice được cập nhật và các proxy có thể ngừng chọn Pod sau thời gian lan truyền.

Với queue consumer, broker thường duy trì kết nối và subscription riêng. Nếu readiness chuyển sang false nhưng ứng dụng vẫn tiếp tục poll hoặc broker vẫn gửi message trên connection hiện có, consumer vẫn nhận việc. Kubernetes không tự gọi lệnh pause consumer chỉ vì readiness probe thất bại.

Một worker có thể dùng readiness để báo trạng thái với Deployment controller hoặc hệ thống quan sát, nhưng phải có logic ứng dụng nối trạng thái đó với broker:

1. Chuyển worker sang drain mode.
2. Ngừng poll/fetch hoặc gửi lệnh pause subscription/partition.
3. Chờ hoặc xử lý in-flight message.
4. Ack/commit theo đúng semantics.
5. Đóng connection và kết thúc process.

Readiness của worker nên biểu diễn khả năng nhận thêm công việc, còn liveness biểu diễn process có còn khỏe hay không. Khi worker đang drain bình thường, liveness thường vẫn phải thành công; nếu liveness fail vì worker không còn nhận message, kubelet có thể restart worker giữa lúc xử lý.

## 4. Shutdown an toàn của HTTP service

Một HTTP service thường cần phối hợp:

1. Chuyển readiness sang false để ngừng chọn Pod cho request mới.
2. Chờ EndpointSlice, Ingress, service mesh hoặc load balancer cập nhật.
3. Ngừng accept connection/request mới.
4. Hoàn tất request đang chạy trong deadline.
5. Gửi tín hiệu đóng phù hợp với giao thức: đóng keep-alive, HTTP/2 GOAWAY, graceful stop cho gRPC hoặc close frame cho WebSocket.
6. Đóng connection pool và tài nguyên; kết thúc trước khi hết termination grace period.

Ví dụ Kubernetes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

Manifest là ví dụ; `/internal/drain` phải do ứng dụng triển khai và bảo vệ. Handler chuyển readiness sang false, ngừng nhận request mới và đợi request hiện tại theo deadline. `preStop` dùng một phần của `terminationGracePeriodSeconds`, không phải thời gian cộng thêm. Cần căn chỉnh thời gian hook, propagation và graceful shutdown với timeout của load balancer.

## 5. Shutdown an toàn của queue consumer

Consumer cần một quy trình drain theo semantics của broker và ứng dụng. Mẫu tổng quát:

```text
Nhận SIGTERM / yêu cầu drain
          |
          v
Đặt trạng thái DRAINING
          |
          v
Ngừng poll / fetch / nhận delivery mới
          |
          v
Đếm và chờ in-flight message
          |
          v
Xử lý xong và ghi kết quả bền vững?
       /                  \
     Có                    Không / hết deadline
      |                              |
      v                              v
Ack / commit đúng          Không ack hoặc không commit
thứ tự và semantics        phần chưa hoàn tất
      |                              |
      +---------------+--------------+
                      |
                      v
Đóng consumer, connection và process
```

Các bước cần chú ý:

- Dừng nhận message mới trước khi bắt đầu chờ in-flight.
- Không ack trước khi dữ liệu/kết quả đã commit bền vững.
- Nếu hết deadline, để message chưa hoàn tất được redeliver hoặc đọc lại.
- Dùng idempotency key để một message được giao lại không tạo side effect trùng.
- Ghi nhận message đang xử lý, thời gian drain và lý do force shutdown.
- Không để process bị SIGKILL trước khi hoàn tất hoặc bàn giao trạng thái an toàn.

### 5.1. Ack sau khi xử lý hay ack trước?

Với broker hỗ trợ acknowledgement thủ công, mô hình thường an toàn hơn là xử lý và commit kết quả trước, sau đó mới ack. Nếu process chết sau khi commit kết quả nhưng trước ack, message có thể được giao lại; idempotency giúp xử lý lần hai mà không nhân đôi side effect.

Nếu ack trước khi ghi kết quả, process có thể chết sau ack nhưng trước khi commit, khiến broker coi message đã xong trong khi nghiệp vụ chưa được lưu. Điều này tạo nguy cơ mất công việc.

Không có một bảo đảm exactly-once tổng quát chỉ nhờ broker. Cần xem xét transaction, outbox/inbox, idempotency, deduplication và semantics của hệ thống đích.

## 6. Khác biệt theo loại broker

Không thể dùng cùng một shutdown handler cho mọi broker. Cần hiểu cách broker giao việc và xác nhận tiến độ.

### 6.1. RabbitMQ và queue acknowledgement

Với RabbitMQ, consumer nhận delivery và gửi acknowledgement sau khi xử lý. Khi shutdown:

- Ngừng consumer subscription/cancel consumer để broker không giao thêm message mới cho consumer đó.
- Xử lý các delivery đang in-flight.
- Ack message đã hoàn tất; nack/requeue hoặc để connection đóng làm message chưa ack được requeue theo cấu hình.
- Đóng channel/connection sạch.
- Kiểm soát prefetch để giới hạn số message in-flight trên mỗi consumer.

Nếu dùng auto-ack, broker có thể coi message đã được giao là hoàn tất trước khi ứng dụng xử lý xong; process chết có thể làm mất message. Với công việc quan trọng, cần hiểu rõ trade-off và thường cân nhắc manual acknowledgement.

### 6.2. Apache Kafka và consumer group

Kafka consumer đọc record theo partition và quản lý offset. Khi rollout:

- Các instance trong cùng consumer group chia nhau partition.
- Khi member rời/được thêm, group có thể rebalance và partition được gán lại.
- Consumer cần dừng poll mới, xử lý record đang chạy và commit offset phù hợp trước khi rời group.
- Với xử lý bất đồng bộ, không commit offset vượt qua record chưa hoàn tất ở partition đó.
- Rebalance có thể làm record được xử lý lại nếu offset chưa commit; handler cần idempotent.

Kafka không ack từng message theo cùng cách RabbitMQ. Offset commit biểu diễn vị trí consumer đã xác nhận xử lý. Với một partition, nếu record offset 101 chưa hoàn tất mà consumer commit offset 105, lần đọc lại có thể bỏ qua record chưa xử lý. Phải quản lý thứ tự hoàn tất và commit offset an toàn.

Nếu dùng consumer group ID khác cho phiên bản mới, group mới thường đọc lại toàn bộ luồng theo offset riêng, không phải chỉ nhận một phần message. Đây là điểm quan trọng khi thiết kế Canary consumer.

### 6.3. Amazon SQS và visibility timeout

Với SQS, message được ẩn trong visibility timeout sau khi consumer nhận. Nếu xử lý xong, consumer xóa message; nếu không xóa trước khi timeout, message có thể xuất hiện lại và được consumer khác nhận.

Khi shutdown:

- Ngừng nhận message mới.
- Đợi in-flight message hoàn tất trong deadline.
- Xóa message sau khi kết quả đã được commit.
- Nếu thời gian xử lý dài, gia hạn visibility timeout theo heartbeat và giới hạn hợp lý.
- Nếu shutdown trước khi hoàn tất, không xóa message; để message được giao lại.

Visibility timeout quá ngắn gây redelivery khi worker vẫn đang xử lý. Quá dài làm phục hồi chậm khi worker chết. Cần căn chỉnh với thời gian xử lý thực tế và cơ chế gia hạn.

## 7. Triển khai HTTP service và consumer bằng các chiến lược khác nhau

Các chiến lược Recreate, Rolling Update, Blue-Green và Canary đều có thể dùng cho cả hai loại workload, nhưng cách điều khiển khác nhau.

| Chiến lược | HTTP service | Queue consumer |
| --- | --- | --- |
| Recreate | Dừng instance cũ rồi khởi chạy bản mới; có thể gây gián đoạn nếu không có replica khác | Dừng consumer cũ rồi chạy consumer mới; queue tiếp tục giữ message nhưng backlog tăng trong lúc không có worker |
| Rolling Update | Thay Pod từng bước; readiness và connection draining bảo vệ request | Consumer cũ/mới có thể cùng chạy; cần tương thích message, group rebalance và xử lý in-flight |
| Blue-Green | Hai pool cùng chạy; router chuyển request sang Green | Hai pool worker không được tự động xử lý cùng một luồng độc lập nếu tạo duplicate; cần kiểm soát group/queue, lease hoặc dừng pool cũ trước |
| Canary | Chia một phần request/user sang phiên bản mới | Không thể mặc định chia 5% message bằng HTTP weight; phải thiết kế routing theo key/partition/queue hoặc shadow consumer an toàn |

### 7.1. Recreate

**HTTP:** nếu chỉ có một replica, thời gian giữa lúc dừng bản cũ và bản mới Ready có thể gây downtime. Nếu có nhiều replica khác ở phía sau Service, dịch vụ có thể tiếp tục phục vụ nhưng capacity giảm.

**Consumer:** queue giữ message trong khi không có consumer, vì vậy thường không mất message chỉ vì worker dừng, nếu broker được cấu hình bền vững và producer có cơ chế publish phù hợp. Tuy nhiên, queue lag/oldest message age tăng; các deadline nghiệp vụ có thể bị trễ. Khi khởi động lại, worker mới phải xử lý backlog và có thể cần tăng concurrency có kiểm soát.

### 7.2. Rolling Update

**HTTP:** Kubernetes có thể tạo Pod mới trước khi xóa Pod cũ. Readiness quyết định Pod mới có được đưa vào endpoint hay không; Pod cũ cần drain request trước khi kết thúc.

**Consumer:** Pod mới có thể tham gia consumer group trong khi Pod cũ vẫn hoạt động. Broker có thể phân phối lại partition hoặc delivery. Cần bảo đảm phiên bản cũ và mới cùng hiểu message schema trong khoảng overlap; giới hạn số consumer mới để không gây rebalance liên tục hoặc vượt capacity database.

Với Kafka, scale/rollout member của cùng group thường kích hoạt rebalance. Với RabbitMQ, nhiều consumer cùng queue sẽ cạnh tranh nhận delivery; prefetch và ack quyết định lượng message mỗi worker giữ. Không thể lấy `maxUnavailable: 0` của Deployment làm bảo đảm không mất message hoặc không duplicate.

### 7.3. Blue-Green

**HTTP:** Blue phục vụ request, Green được kiểm thử rồi router chuyển traffic. Rollback có thể đổi router về Blue nếu Blue còn tương thích với dữ liệu hiện tại.

**Consumer:** cần xác định cách Green nhận message. Nếu Blue và Green dùng cùng queue hoặc cùng Kafka consumer group, chúng có thể cùng chia việc trong giai đoạn overlap. Nếu Green dùng consumer group riêng trên cùng Kafka topic, Green có thể đọc lại toàn bộ stream và thực hiện side effect lần nữa. Nếu cả hai cùng bind một queue theo kiểu fanout, một message có thể được nhân bản tới cả hai queue.

Muốn cutover có kiểm soát, có thể:

1. Chặn nhận message mới ở Blue.
2. Chờ in-flight xử lý xong và commit/ack.
3. Xác minh offset/queue state và dữ liệu.
4. Cho Green bắt đầu consume.
5. Theo dõi lag, duplicate, lỗi schema và business outcome.

Nếu cần Blue và Green cùng chạy, phải thiết kế semantics rõ ràng: cùng một logical consumer group để chia partition, lease/fencing cho job độc quyền hoặc shadow read-only không tạo side effect.

### 7.4. Canary

**HTTP:** gateway/service mesh có thể route một tỷ lệ request tới Canary; response Canary được trả cho những request đó.

**Consumer:** broker thường phân phối theo message, partition hoặc competing consumer, không phải theo tỷ lệ HTTP request. Với Kafka, một canary group riêng thường đọc toàn bộ topic độc lập; nó không tự nhận 5% record. Với RabbitMQ, thêm consumer vào cùng queue cũng không bảo đảm chính xác 5% message vì prefetch, tốc độ xử lý và dispatch ảnh hưởng phân phối.

Các cách thiết kế Canary consumer:

- Route một tập key/tenant/partition xác định tới consumer mới.
- Tạo queue/topic riêng cho nhóm message thử nghiệm.
- Dùng deterministic sampling theo message key và bảo đảm message chỉ được một phiên bản xử lý nghiệp vụ.
- Chạy shadow consumer đọc bản sao, không commit side effect vào hệ thống thật.

Phải đảm bảo thứ tự theo key, không để cùng một aggregate bị xử lý đồng thời bởi hai version trái contract. Nếu sample message được nhân bản, consumer shadow phải read-only hoặc dùng sink riêng.

## 8. Tương thích message trong thời gian rollout

Consumer rollout thường có mixed-version window: producer mới và cũ, consumer mới và cũ có thể cùng hoạt động. Hãy lập ma trận:

| Producer | Consumer cũ | Consumer mới | Điều kiện |
| --- | --- | --- | --- |
| Producer v1 | Supported | Supported | Consumer mới đọc được message v1 |
| Producer v2 additive | Supported nếu tolerant reader | Supported | Consumer cũ bỏ qua field mới an toàn |
| Producer v2 đổi semantics | Không mặc định supported | Supported | Cần versioned event, adapter hoặc chuyển đổi |

Các nguyên tắc:

- Thêm field optional trước; không đổi semantics âm thầm.
- Giữ consumer đọc được message cũ trong thời gian queue/retry/DLQ còn chứa chúng.
- Version hóa event khi thay đổi contract.
- Dùng schema registry hoặc contract test nếu hệ thống hỗ trợ.
- Chỉ xóa parser cũ sau khi message cũ đã hết retention hoặc được chuyển đổi có kiểm chứng.
- Giữ idempotency và ordering semantics qua phiên bản.

### 8.1. Expand-contract cho event schema

1. **Expand:** consumer mới hiểu schema cũ và mới; producer chưa phát field bắt buộc mới.
2. **Migrate:** triển khai consumer mới trên các group/region; kiểm tra message v1/v2.
3. **Switch producer:** bắt đầu phát schema mới theo policy.
4. **Observe:** theo dõi lỗi parse, DLQ, lag và consumer version.
5. **Contract:** chỉ bỏ parser/field cũ khi không còn message hoặc consumer phụ thuộc.

Không gộp thay đổi phá hủy schema với rollout consumer đầu tiên nếu còn worker cũ hoặc message đang nằm trong queue.

## 9. Kubernetes Deployment mẫu cho queue consumer

Ví dụ dưới đây thể hiện worker có thời gian graceful shutdown, readiness/liveness riêng và giới hạn tài nguyên. Ứng dụng phải tự triển khai drain logic với broker client.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-consumer
  namespace: production
spec:
  replicas: 4
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: invoice-consumer
  template:
    metadata:
      labels:
        app: invoice-consumer
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.com/team/invoice-consumer:2.8.0
          env:
            - name: QUEUE_NAME
              value: invoices
            - name: CONSUMER_GROUP
              value: invoice-workers
            - name: SHUTDOWN_DRAIN_TIMEOUT_SECONDS
              value: "90"
          startupProbe:
            exec:
              command:
                - /app/healthcheck
                - startup
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            exec:
              command:
                - /app/healthcheck
                - ready-to-consume
            periodSeconds: 5
            failureThreshold: 1
          livenessProbe:
            exec:
              command:
                - /app/healthcheck
                - alive
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Các lệnh healthcheck chỉ là ví dụ. `ready-to-consume` nên báo false khi worker chưa khởi tạo broker client hoặc đang drain, nhưng readiness false không tự pause broker delivery. Ứng dụng phải thực hiện pause/cancel subscription trong shutdown handler. Nếu dùng `preStop`, hook phải gọi drain endpoint/command có kiểm soát; không dùng sleep đơn thuần để thay thế logic consumer.

### 9.1. Pseudocode graceful shutdown

```typescript
let draining = false;

async function onSigterm() {
  if (draining) return;
  draining = true;

  // Stop taking new messages before waiting for in-flight work.
  await consumer.pauseOrCancelSubscription();

  const completed = await waitForInFlight({
    timeoutMs: 90_000
  });

  if (!completed) {
    // Do not acknowledge unfinished work.
    await consumer.leaveUnfinishedForRedelivery();
  }

  await consumer.commitCompletedWorkSafely();
  await consumer.close();
  process.exit(0);
}
```

Đây là pseudocode mô tả thứ tự, không phải API chung cho mọi broker. Kafka cần quản lý offset theo partition và record hoàn tất liên tục; RabbitMQ cần ack/nack từng delivery; SQS cần delete hoặc để visibility timeout hết hạn. Hàm `leaveUnfinishedForRedelivery` phải được hiện thực theo broker, không phải lệnh chuẩn.

## 10. Ack, offset, retry và idempotency

### 10.1. At-most-once, at-least-once và effectively-once

| Semantics | Đặc điểm | Rủi ro |
| --- | --- | --- |
| At-most-once | Message có thể không được xử lý lại sau khi xác nhận | Có thể mất công việc nếu xác nhận quá sớm |
| At-least-once | Message chưa xác nhận có thể được giao lại | Có thể xử lý trùng |
| Exactly-once/effectively-once | Phạm vi bảo đảm phụ thuộc broker, transaction và hệ thống đích | Không thể suy ra chỉ từ cấu hình consumer; side effect ngoài transaction vẫn cần idempotency |

Trong nhiều hệ thống nghiệp vụ, at-least-once kết hợp idempotent handler là lựa chọn thực tế. Handler lưu idempotency key hoặc event ID cùng với kết quả nghiệp vụ trong transaction phù hợp.

### 10.2. Ví dụ inbox/deduplication

```sql
BEGIN;

INSERT INTO processed_messages (message_id, processed_at)
VALUES ('evt-1001', CURRENT_TIMESTAMP)
ON CONFLICT (message_id) DO NOTHING;

-- Chỉ thực hiện cập nhật nghiệp vụ nếu message_id mới được ghi nhận.
-- Lưu dedup marker và kết quả nghiệp vụ trong cùng transaction.

COMMIT;
```

Đây là mẫu minh họa; cần kiểm tra kết quả insert để biết message đã được xử lý trước đó hay chưa. Nếu side effect là gọi payment/email bên ngoài database, transaction SQL không thể tự rollback cuộc gọi đó. Dùng outbox, idempotency key của đối tác và reconciliation.

### 10.3. Retry và dead-letter queue

Một message lỗi không nên retry vô hạn với tốc độ cao:

- Dùng retry có backoff và jitter.
- Phân biệt lỗi tạm thời với lỗi dữ liệu không thể xử lý.
- Giới hạn số lần retry hoặc thời gian retry.
- Chuyển message quá số lần sang DLQ/quarantine.
- Ghi nguyên nhân, message ID, schema version và consumer version.
- Có quy trình sửa dữ liệu/replay an toàn.

Trong rollout, DLQ tăng đột biến có thể chỉ ra consumer mới không hiểu message cũ. Đừng xóa DLQ để làm sạch dashboard; cần giữ bằng chứng và xử lý nguyên nhân.

## 11. Tác động của Rolling Update tới consumer capacity

Với HTTP service, `maxSurge: 1` có thể tạm tạo thêm một Pod để giữ capacity. Với consumer, thêm một Pod có thể làm tăng số consumer cạnh tranh nhận message, gây:

- Consumer group rebalance (Kafka).
- Thay đổi phân phối delivery và số message in-flight.
- Tăng database connection và downstream concurrency.
- Đổi thứ tự hoàn tất nếu cùng key được xử lý song song không đúng cách.
- Tăng tải đột ngột khi backlog lớn.

Ngược lại, `maxUnavailable: 0` không có nghĩa consumer capacity luôn được giữ nguyên. Một Pod mới có thể Ready nhưng chưa nhận partition; Pod cũ có thể mất partition trong rebalance; worker mới có thể chưa warm cache hoặc mở đủ connection.

Trước rollout, tính:

- Tổng consumer và concurrency tối đa.
- Số partition/queue và phân bố key.
- Database connection pool theo Pod.
- Downstream rate limit.
- Queue lag và thời gian drain.
- Khả năng xử lý backlog sau khi rollout xong.

### 11.1. Partition giới hạn mức song song của Kafka

Trong Kafka, số consumer active trong một group không thể vượt số partition mà vẫn có partition cho mỗi consumer; consumer dư có thể idle. Tăng replicas không luôn tăng throughput. Nếu cần tăng parallelism, phải xem xét partition count, key distribution và ordering guarantee trước khi thay đổi.

Thêm partition có thể thay đổi cách key được ánh xạ trong một số cấu hình partitioner, vì vậy phải đánh giá thứ tự và stateful processing trước khi mở rộng.

### 11.2. Autoscaling theo backlog

Queue consumer có thể scale theo queue depth, lag hoặc oldest message age. KEDA có thể dùng scaler tương ứng với broker. Tuy nhiên:

- Không scale vượt quá partition hoặc giới hạn downstream.
- Có cooldown để tránh dao động replicas.
- Tránh scale down khi có nhiều message in-flight.
- Khi rollout, phối hợp autoscaler với Deployment controller để không tạo rebalance liên tục.
- Đặt giới hạn concurrency và connection theo Pod.

## 12. Blue-Green và Canary cho consumer: các bẫy thường gặp

### 12.1. Hai consumer group độc lập không phải là chia tải

Với Kafka, nếu Blue và Green dùng hai group ID riêng trên cùng topic, mỗi group có thể đọc toàn bộ stream độc lập. Nếu cả hai ghi vào cùng database hoặc gọi cùng API, side effect có thể bị nhân đôi.

Với RabbitMQ, hai queue bind cùng exchange có thể nhận hai bản message; hai consumer cùng một queue thường cạnh tranh chia delivery. Đây là semantics khác nhau và phải phân biệt.

### 12.2. Canary không mặc định là 5% message

Không nên chỉ thêm một consumer mới rồi gọi đó là Canary 5%. Phân phối message phụ thuộc broker, partition, prefetch, tốc độ xử lý và assignment. Nếu muốn kiểm soát phần trăm:

- Chia theo key/tenant/partition đã xác định.
- Route message mới của nhóm thử nghiệm tới queue/topic riêng.
- Dùng deterministic sampling ở producer hoặc router và bảo đảm chỉ một consumer tạo side effect.
- Dùng shadow copy để so sánh nhưng không commit nghiệp vụ.

Phải kiểm tra message ordering và các message liên quan cùng aggregate có đi qua cùng phiên bản hay không.

### 12.3. Shadow consumer

Shadow consumer có thể đọc bản sao message để kiểm tra parser, schema, latency và logic. Tuy nhiên:

- Không ack/commit trên luồng production theo cách làm mất message của consumer chính.
- Không ghi database nghiệp vụ hoặc gọi external side effect.
- Dùng group/subscription và sink riêng theo semantics broker.
- Gắn nhãn shadow để loại khỏi business metric.
- Giới hạn tải để không ảnh hưởng consumer chính.

Với Kafka, một shadow group riêng có thể đọc stream độc lập; với RabbitMQ, cần queue riêng nhận bản copy nếu muốn cả primary và shadow đều nhận cùng message. Thiết kế này phải tính retention, throughput và quyền dữ liệu.

## 13. Rollback HTTP service và consumer khác nhau thế nào?

| Tình huống | HTTP service | Queue consumer |
| --- | --- | --- |
| Bản mới lỗi trước khi nhận traffic | Không route tới bản mới, giữ Stable | Không cho consumer mới nhận message hoặc dừng subscription |
| Bản mới lỗi khi đang xử lý | Route request mới về Stable, drain request cũ | Dừng nhận message mới; xử lý hoặc để redelivery các message chưa hoàn tất |
| Đã tạo side effect | Kiểm tra request retry và giao dịch đã commit | Kiểm tra message đã ack/commit, side effect đã tạo và duplicate |
| Rollback binary | Đổi route/image về phiên bản cũ | Chỉ chạy consumer cũ nếu nó đọc được message hiện có và dữ liệu mới |
| Queue/backlog | Không có queue backlog trực tiếp từ request, trừ hệ thống async phía sau | Backlog có thể tăng trong thời gian dừng; cần tính SLA và capacity xử lý lại |
| Schema mới | Blue phải đọc được dữ liệu do Green ghi | Consumer cũ phải hiểu message và record do consumer mới tạo |

### 13.1. Quy trình rollback consumer

1. Dừng promotion và ngừng nhận message mới ở consumer lỗi.
2. Xác định broker semantics: ack, offset, visibility timeout, partition và redelivery.
3. Chờ in-flight hoàn tất; phần chưa hoàn tất phải được giao lại hoặc giữ ở trạng thái có thể tiếp tục.
4. Kiểm tra message đã ack/commit và side effect đã thực hiện.
5. Xác nhận consumer cũ đọc được schema, trạng thái và message hiện tại.
6. Khởi chạy consumer cũ trong cùng logical subscription/group theo kế hoạch.
7. Theo dõi lag, redelivery, DLQ, duplicate và business invariant.
8. Reconcile giao dịch đã xử lý một phần; không chỉ đổi image rồi kết thúc incident.

Nếu phiên bản mới đã phát message mà consumer cũ không hiểu, có thể phải forward-fix, adapter hoặc chuyển đổi message. Rollback binary đơn thuần không đủ.

## 14. Observability riêng cho từng loại workload

### 14.1. HTTP service

- Request rate theo version/region.
- 4xx/5xx, timeout, reset và retry.
- p50/p95/p99 latency.
- Active connections và in-flight requests.
- Pod readiness/restarts, CPU/memory/throttling.
- Load balancer target health và route weight.

### 14.2. Queue consumer

- Queue depth và oldest message age.
- Consumer lag/offset lag theo group và partition.
- Messages received, processed, acked/committed.
- In-flight count và processing duration.
- Retry count, redelivery, nack và DLQ.
- Rebalance count/duration và partition assignment.
- Visibility timeout expiry hoặc unacked delivery.
- Duplicate/idempotency hit và business processing failure.
- Consumer version, group ID, queue/topic và schema version.

Metric phải gắn release/version và consumer group. Không gộp các group hoặc partition vào một con số khiến một partition bị kẹt bị che khuất.

### 14.3. Promotion gate cho consumer

Trước khi tăng replicas hoặc đưa phiên bản mới vào xử lý toàn bộ message, kiểm tra:

- Parse/contract test đạt với message cũ và mới.
- Processing success rate không giảm.
- Oldest message age và lag không tăng ngoài ngưỡng.
- DLQ/retry không tăng bất thường.
- Idempotency và ordering được giữ.
- Database/downstream đủ capacity.
- Shutdown/rebalance test không mất message.
- Rollback consumer cũ đã được thử với dữ liệu hiện tại.

## 15. Bài thực hành: rollout consumer hóa đơn

### Bối cảnh

Hệ thống có `invoice-api` nhận HTTP và `invoice-consumer` xử lý message `InvoiceRequested`. Phiên bản consumer v2.8 thay đổi cách tính thuế và thêm field `tax_region`. Queue giữ message 7 ngày; một số message lỗi có thể replay từ DLQ sau 30 ngày. Consumer chạy 4 replicas trên Kubernetes.

Nhóm dự kiến dùng Rolling Update:

- `maxSurge: 1`
- `maxUnavailable: 0`
- `terminationGracePeriodSeconds: 120`
- Thời gian xử lý p99 của message là 45 giây.
- Có một số message batch mất tới 80 giây.

### Nhiệm vụ

1. Giải thích vì sao readiness false không tự ngừng consumer poll message.
2. Thiết kế trình tự SIGTERM: stop intake, drain, ack/commit và close.
3. Xác định timeout/grace period cần dựa trên trường hợp message batch 80 giây.
4. Kiểm tra khả năng consumer v2.7 đọc message có `tax_region` và record do v2.8 ghi.
5. Giải thích cách Kafka consumer group rebalance khác RabbitMQ competing consumers.
6. Đề xuất cách Canary consumer nhận một nhóm message có kiểm soát.
7. Đặt metric và điều kiện abort/rollback.

### Gợi ý lời giải

Readiness chỉ tác động tới Kubernetes endpoint và trạng thái rollout; ứng dụng phải tự pause/cancel subscription hoặc dừng poll. Khi SIGTERM, worker chuyển DRAINING, ngừng lấy message mới, đợi tối đa theo deadline, chỉ ack/commit message đã hoàn tất và để message chưa hoàn tất được redeliver/đọc lại. Grace period phải lớn hơn thời gian drain lớn nhất được cho phép cộng cleanup và biên an toàn; p99 45 giây không đủ đại diện nếu batch hợp lệ có thể kéo dài 80 giây.

Trước rollout, consumer v2.7 phải được kiểm tra với message mới và dữ liệu v2.8 đã ghi. Nếu không hiểu `tax_region` hoặc semantics mới, rollback consumer cũ có thể thất bại; cần expand-contract, mapping tương thích hoặc forward-fix. Với Kafka, cùng group ID chia partition và rebalance khi member thay đổi; group ID khác có thể đọc lại toàn bộ stream. Với RabbitMQ, consumer cùng queue cạnh tranh delivery, còn queue riêng nhận bản copy có thể tạo hai luồng xử lý. Canary phải phân nhóm message theo key/tenant/partition hoặc dùng shadow read-only; không giả định thêm Pod tương đương 5% message.

Abort nếu processing failure, DLQ, lag, duplicate hoặc data invariant vượt hard threshold. Khi rollback, kiểm tra offset/ack và side effect trước khi khởi động consumer cũ.

## 16. Checklist trước khi triển khai HTTP service

- [ ] Readiness phản ánh khả năng nhận request mới.
- [ ] Ứng dụng xử lý SIGTERM và graceful shutdown.
- [ ] Request/connection draining được kiểm tra qua Ingress/LB/service mesh.
- [ ] HTTP keep-alive, HTTP/2, gRPC và WebSocket có chính sách đóng phù hợp.
- [ ] maxSurge/maxUnavailable phù hợp capacity.
- [ ] Error rate, latency, active connections và target health có dashboard.
- [ ] Phiên bản cũ có thể đọc dữ liệu mới trong rollback window.

## 17. Checklist trước khi triển khai queue consumer

- [ ] Xác định broker và semantics ack/offset/visibility timeout.
- [ ] Có drain mode dừng poll/fetch/consumer subscription.
- [ ] In-flight message được hoàn tất hoặc để redelivery an toàn.
- [ ] Ack/commit chỉ sau khi kết quả bền vững.
- [ ] Idempotency/deduplication bảo vệ side effect khi message được giao lại.
- [ ] Kafka offset commit không vượt qua record chưa hoàn tất.
- [ ] Rebalance, prefetch, partition và concurrency đã được kiểm thử.
- [ ] Consumer cũ và mới tương thích message/schema trong giai đoạn overlap.
- [ ] Canary/Blue-Green không vô tình tạo consumer group hoặc queue độc lập xử lý trùng.
- [ ] Queue lag, oldest age, retry, redelivery, DLQ và duplicate được giám sát.
- [ ] Grace period đủ cho message/batch dài nhất được cho phép.
- [ ] Rollback đã kiểm tra message đã ack/commit và dữ liệu do phiên bản mới tạo.

## Ghi nhớ

HTTP service nhận request từ router; queue consumer nhận message từ broker. Vì vậy, triển khai HTTP tập trung vào readiness, routing và connection draining; triển khai consumer tập trung vào stop intake, in-flight message, ack/offset, redelivery, idempotency và rebalance.

Rolling Update có thể làm nhiều phiên bản consumer cùng hoạt động; điều đó chỉ an toàn khi message schema và dữ liệu tương thích. Canary cho consumer không tự động là một tỷ lệ message như weighted HTTP routing. Blue-Green worker cần kiểm soát consumer group/queue để tránh xử lý trùng. Trước khi rollback, phải biết message nào đã commit, side effect nào đã xảy ra và phiên bản cũ có thể xử lý trạng thái hiện tại hay không.
