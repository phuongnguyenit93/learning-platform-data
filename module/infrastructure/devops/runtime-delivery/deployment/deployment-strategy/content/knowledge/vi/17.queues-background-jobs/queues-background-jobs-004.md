# Ngừng nhận tác vụ mới và xử lý xong công việc đang thực thi trước khi dừng

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, queue worker thường chạy liên tục để nhận message, thực hiện tác vụ nền rồi xác nhận đã xử lý. Khi triển khai phiên bản mới, scale down hoặc thay node, worker cần dừng có kiểm soát: ngừng nhận tác vụ mới, hoàn tất những tác vụ đang chạy trong giới hạn thời gian, xác nhận kết quả đúng thời điểm và đóng kết nối an toàn.

Nếu tiến trình bị dừng ngay khi đang xử lý, một tác vụ có thể bị mất, chạy hai lần hoặc để lại dữ liệu ở trạng thái nửa chừng. Nếu worker tiếp tục nhận message trong lúc đang shutdown, nó có thể nhận thêm công việc mà không còn đủ thời gian hoàn tất. Vì vậy, graceful shutdown phải phối hợp giữa ứng dụng, queue broker, cơ chế ack/lease, orchestrator và logic nghiệp vụ.

Bài học này giải thích trình tự drain worker, cách xử lý tác vụ đang thực thi, khác biệt ack giữa các loại queue, timeout và retry, tín hiệu SIGTERM, cấu hình Kubernetes, autoscaling và quy trình kiểm thử trong lúc rollout.

## 1. Vì sao queue worker cần graceful shutdown?

Web server thường có thể từ chối request mới rồi đợi request đang xử lý kết thúc. Queue worker có thêm trạng thái của message: broker đã giao message cho worker chưa, message đã được xác nhận chưa, lease/visibility timeout còn bao lâu và kết quả nghiệp vụ đã commit chưa.

Một chu trình xử lý phổ biến:

1. Worker lấy message từ queue.
2. Broker đánh dấu message đang được giao hoặc bắt đầu visibility/lease timeout.
3. Worker thực hiện tác vụ, có thể gọi database hoặc dịch vụ bên ngoài.
4. Worker lưu kết quả bền vững.
5. Worker gửi ACK, xóa message hoặc commit offset để broker không giao lại.

Nếu worker ACK trước khi lưu kết quả, tiến trình có thể chết sau ACK và công việc bị mất. Nếu lưu kết quả xong nhưng chết trước ACK, broker có thể giao lại message và tác vụ chạy lần hai. Do đó, graceful shutdown không thể tự tạo exactly-once processing; nó phải kết hợp thứ tự commit/ACK đúng, idempotency và cơ chế retry.

Các mục tiêu của shutdown có kiểm soát:

- Không nhận thêm công việc sau khi bắt đầu drain.
- Cho tác vụ đang chạy hoàn tất nếu có thể trong thời gian cho phép.
- Không ACK công việc chưa hoàn tất hoặc chưa lưu bền vững.
- Nếu không thể hoàn tất, để broker giao lại theo cơ chế an toàn.
- Không làm mất trạng thái, tạo side effect trùng hoặc vượt giới hạn thời gian dừng.
- Giải phóng connection, consumer, lock và tài nguyên theo đúng thứ tự.

## 2. Vòng đời shutdown của worker

Nên mô hình hóa worker thành các trạng thái rõ ràng:

| Trạng thái | Hành vi |
|---|---|
| `RUNNING` | Nhận message mới và xử lý theo concurrency đã cấu hình |
| `DRAINING` | Từ chối nhận message mới; tiếp tục theo dõi các tác vụ đang chạy |
| `STOPPING` | Đã hết thời gian drain hoặc mọi tác vụ đã kết thúc; dừng consumer và đóng tài nguyên |
| `EXITED` | Tiến trình kết thúc với trạng thái phù hợp |

```mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> DRAINING: SIGTERM / scale down
    DRAINING --> STOPPING: In-flight = 0
    DRAINING --> STOPPING: Deadline reached / checkpoint
    STOPPING --> EXITED: Close connections and exit
    EXITED --> [*]
```

Trình tự khuyến nghị:

1. Nhận tín hiệu dừng và chuyển trạng thái nội bộ sang `DRAINING`.
2. Đánh dấu worker không sẵn sàng nhận thêm việc nếu có health/readiness endpoint.
3. Hủy đăng ký consumer hoặc pause việc lấy message mới ở broker.
4. Giữ các tác vụ đang chạy, theo dõi số lượng in-flight và thời gian còn lại.
5. Khi tác vụ hoàn tất, commit kết quả rồi ACK/commit offset theo semantics của broker.
6. Nếu hết deadline, checkpoint tác vụ có thể tiếp tục; nếu không thể checkpoint, không ACK để broker có thể giao lại.
7. Đóng consumer/channel/client connection, giải phóng lease/lock và kết thúc tiến trình.

Điểm quan trọng: readiness false chỉ giúp ngừng nhận traffic qua một số cơ chế routing. Nó không tự hủy subscription hoặc ngừng poll queue. Worker phải chủ động dừng consumer ở broker.

## 3. Ngừng nhận tác vụ mới trước khi drain

Khi bắt đầu shutdown, worker cần đóng cổng nhận việc mới trước. Tùy hệ thống queue, thao tác có thể là cancel subscription, pause partition consumption hoặc dừng gọi API receive.

Các bước cần bảo đảm:

- Không gọi `ReceiveMessage`, `poll`, `basic.consume` hoặc API lấy việc mới sau khi chuyển sang `DRAINING`.
- Nếu broker đang có delivery chưa xử lý trong buffer cục bộ, quyết định rõ có tiếp tục xử lý hay trả lại broker.
- Giới hạn prefetch/concurrency để số tác vụ đang chạy không vượt khả năng drain trong grace period.
- Không đóng kết nối broker ngay khi có in-flight message nếu đóng kết nối sẽ làm mất trạng thái hoặc cắt tác vụ chưa hoàn tất.
- Không dùng sleep cố định làm cơ chế drain duy nhất; phải theo dõi số tác vụ đang chạy và deadline thực tế.

Nếu worker nhận message theo batch, cần phân biệt message đã được broker giao với message thực sự bắt đầu xử lý. Những message đã được giao nhưng chưa bắt đầu có thể được requeue/release nếu thư viện và broker hỗ trợ; tránh để chúng nằm trong bộ nhớ tiến trình rồi bị mất khi shutdown.

## 4. Xử lý tác vụ đang thực thi

### 4.1. Tác vụ ngắn

Với tác vụ ngắn, worker có thể đợi các handler hiện tại hoàn tất. Mỗi handler phải báo trạng thái kết thúc để bộ điều phối drain giảm bộ đếm in-flight.

Ví dụ, worker có concurrency 8 và đang chạy 3 tác vụ khi nhận SIGTERM. Nó ngừng nhận message mới, đợi ba tác vụ hoàn tất, ACK từng message sau khi kết quả đã commit, rồi đóng kết nối và thoát.

### 4.2. Tác vụ dài

Tác vụ có thể kéo dài vài phút hoặc vài giờ không nên dựa vào việc đợi vô hạn. Thiết kế cần một hoặc nhiều cơ chế:

- **Checkpoint:** lưu tiến độ bền vững tại các ranh giới an toàn để worker khác tiếp tục.
- **Lease/heartbeat:** gia hạn quyền xử lý khi tác vụ còn sống; không để lease hết hạn trong lúc worker vẫn tiếp tục ghi dữ liệu.
- **Cooperative cancellation:** truyền cancellation token để handler dừng tại điểm an toàn.
- **Resume token:** lưu vị trí xử lý hoặc cursor để lần chạy sau tiếp tục.
- **Bounded execution:** giới hạn thời gian tối đa cho một tác vụ và chia công việc lớn thành các bước nhỏ.

Nếu không thể hoàn tất trước deadline, worker nên dừng tại checkpoint, lưu tiến độ và để message được retry theo giao thức. Không ACK một tác vụ mới chỉ hoàn thành một phần nếu nghiệp vụ yêu cầu toàn bộ tác vụ phải hoàn tất trước khi xác nhận.

### 4.3. Tác vụ có side effect bên ngoài

Gửi email, thanh toán, tạo shipment hoặc gọi API đối tác có thể đã thành công dù worker không nhận được response. Khi shutdown hoặc timeout, không thể giả định request thất bại chỉ vì client bị ngắt.

Nên dùng idempotency key hoặc business operation ID để lần retry không tạo side effect trùng. Nếu đối tác hỗ trợ tra cứu trạng thái theo request ID, worker có thể xác minh kết quả trước khi gửi lại. Với chuỗi nhiều bước, dùng state machine hoặc saga để biết bước nào đã commit và bước nào cần bù trừ.

## 5. ACK, NACK, offset và visibility timeout

Mỗi broker có semantics khác nhau. Worker phải ACK theo đúng thời điểm dữ liệu nghiệp vụ đã được lưu bền vững.

| Queue/broker | Dừng nhận việc mới | Xác nhận tác vụ hoàn tất | Khi shutdown trước khi hoàn tất |
|---|---|---|---|
| RabbitMQ | Cancel consumer (`basic.cancel`) và ngừng xử lý delivery mới | ACK message sau khi commit kết quả | NACK/requeue nếu phù hợp hoặc đóng channel để unacked delivery được requeue; tránh ACK sớm |
| Amazon SQS | Ngừng gọi `ReceiveMessage` | Gọi `DeleteMessage` sau khi xử lý thành công | Để visibility timeout hết hạn hoặc điều chỉnh visibility theo chính sách; retry phải idempotent |
| Apache Kafka | Pause/stop poll, xử lý rebalance và dừng nhận record mới | Commit offset sau khi xử lý; chỉ commit đến offset liên tục đã hoàn tất trong từng partition | Không commit vượt qua record chưa xử lý; khi consumer rời group, record chưa commit có thể được giao lại |
| Redis Streams | Ngừng `XREADGROUP`/nhận entry mới | `XACK` sau khi hoàn tất | Entry chưa ACK còn trong Pending Entries List; consumer khác có thể claim theo idle time và chính sách phục hồi |
| Azure Service Bus | Ngừng nhận message mới hoặc đóng receiver sau khi drain | Complete message sau khi xử lý thành công | Abandon/defer hoặc để lock hết hạn; lock renewal phải dừng đúng lúc |

### 5.1. RabbitMQ

Khi nhận tín hiệu drain, gọi cancel consumer để broker không gửi thêm delivery mới. Các message đã giao và chưa ACK vẫn thuộc trạng thái unacked. Worker tiếp tục xử lý chúng; khi kết quả đã commit thì ACK. Nếu hết thời gian mà chưa thể hoàn tất, có thể NACK với requeue hoặc đóng channel để broker requeue unacked delivery theo cấu hình. Cần xem xét dead-letter policy và số lần redelivery để tránh vòng lặp vô hạn.

Prefetch giới hạn số message broker có thể giao trước nhưng chưa được ACK. Đặt prefetch phù hợp giúp giới hạn lượng việc in-flight cần drain.

### 5.2. Amazon SQS

SQS dùng visibility timeout để tạm ẩn message sau khi worker nhận. Worker ngừng gọi `ReceiveMessage`, tiếp tục hoàn tất message đã nhận và gọi `DeleteMessage` sau khi commit kết quả. Với tác vụ dài, cần gia hạn visibility timeout trước khi hết hạn. Nếu shutdown không thể hoàn tất, không xóa message; để nó hiển thị lại sau visibility timeout hoặc điều chỉnh visibility theo kế hoạch để worker khác nhận sớm hơn.

Không để visibility timeout hết hạn trong khi worker cũ vẫn tiếp tục xử lý không kiểm soát; một worker khác có thể nhận cùng message. Dùng idempotency và heartbeat/lease để giảm nguy cơ chạy đồng thời.

### 5.3. Apache Kafka

Kafka lưu vị trí consumer đã commit theo partition. Khi shutdown, consumer ngừng poll hoặc pause partition, hoàn tất các record đã nhận và commit offset chỉ sau khi xử lý thành công. Nếu xử lý song song trong một partition, không được commit offset vượt qua record chưa hoàn tất ở phía trước; nếu không, record đó có thể bị bỏ qua sau restart.

Khi consumer rời group, rebalance có thể chuyển partition sang consumer khác. Cần xử lý callback revoke/assign theo client library, dừng nhận record mới, hoàn tất hoặc hủy có kiểm soát các record đang chạy và commit offset an toàn. Không giữ partition quá lâu khiến rebalance hoặc group stability bị ảnh hưởng.

### 5.4. Redis Streams và các broker có pending/lock

Với Redis Streams consumer group, message đã nhận nhưng chưa `XACK` nằm trong Pending Entries List. Khi worker dừng, consumer khác có thể claim message sau thời gian idle phù hợp. Cần đặt quy tắc claim, kiểm tra consumer cũ còn sống không và bảo đảm tác vụ idempotent.

Với broker dùng lock/lease, dừng gia hạn khi tác vụ đã kết thúc hoặc khi worker nhường quyền. Nếu lease hết hạn trước khi handler dừng, hai worker có thể cùng thực hiện một tác vụ.

## 6. Thời hạn drain và thứ tự timeout

Graceful shutdown phải có deadline hữu hạn. Nếu chờ vô hạn, deployment có thể treo; nếu deadline quá ngắn, tác vụ đang chạy bị ngắt liên tục.

Các mốc thời gian cần phối hợp:

- `T_stop_accept`: thời gian để ngừng nhận delivery mới.
- `T_drain`: thời gian cho các tác vụ in-flight hoàn tất hoặc checkpoint.
- `T_cleanup`: thời gian đóng consumer, database pool, telemetry và connection.
- `T_grace`: thời gian orchestrator cho phép tiến trình kết thúc trước khi kill cưỡng bức.

Mục tiêu là:

\[
T_{stop\_accept}+T_{drain}+T_{cleanup}<T_{grace}
\]

Ví dụ, Kubernetes cho `terminationGracePeriodSeconds: 90`. Worker dành tối đa 5 giây để hủy consumer, 70 giây để drain, 10 giây để đóng kết nối và giữ 5 giây dự phòng. Nếu tác vụ thường kéo dài 15 phút, không thể giải quyết bằng cách chỉ tăng grace period lên một con số tùy ý; cần checkpoint, lease hoặc tách tác vụ thành bước nhỏ.

Khi deadline gần hết:

1. Ngừng bắt đầu công việc mới nếu chưa làm.
2. Yêu cầu handler checkpoint hoặc cancellation tại ranh giới an toàn.
3. ACK chỉ các tác vụ đã commit đầy đủ.
4. Với tác vụ chưa hoàn tất, để broker retry/requeue theo semantics đã chọn.
5. Ghi log/metric về tác vụ bị chuyển giao và kết thúc trước khi bị SIGKILL.

## 7. Triển khai trên Kubernetes

Kubernetes gửi tín hiệu dừng đến container khi Pod bị xóa hoặc thay thế. Ứng dụng cần bắt SIGTERM, thực hiện drain và thoát trước khi hết `terminationGracePeriodSeconds`. Nếu tiến trình không thoát đúng hạn, container runtime có thể kết thúc nó cưỡng bức.

Ví dụ Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
spec:
  replicas: 4
  selector:
    matchLabels:
      app: invoice-worker
  template:
    metadata:
      labels:
        app: invoice-worker
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example.com/invoice-worker:v2
          env:
            - name: SHUTDOWN_DRAIN_TIMEOUT_SECONDS
              value: "70"
          readinessProbe:
            httpGet:
              path: /ready
              port: 8081
            periodSeconds: 5
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8081
```

Ví dụ giả định ứng dụng có endpoint nội bộ `/internal/drain` để chuyển worker sang trạng thái DRAINING. Endpoint này phải được bảo vệ khỏi truy cập bên ngoài. Khi container nhận SIGTERM, handler tiếp tục đợi các tác vụ đang chạy trong giới hạn đã cấu hình. Thời gian chạy `preStop` được tính trong grace period; không cộng thời gian hook bên ngoài `terminationGracePeriodSeconds`.

Readiness probe có thể trả không sẵn sàng trong trạng thái DRAINING để phản ánh trạng thái worker, nhưng đối với queue consumer, hành động quan trọng vẫn là cancel/pause consumer tại broker. Readiness không thay thế thao tác đó.

### 7.1. Rolling Update và worker

Khi Deployment thay Pod theo Rolling Update, cần tính số worker có thể dừng đồng thời và năng lực còn lại của các worker khác. Cấu hình `maxUnavailable` quá lớn có thể làm giảm consumer capacity đột ngột; `maxSurge` tăng số worker mới nhưng có thể làm tăng concurrency và tải database.

Kiểm tra:

- Có đủ worker còn lại để xử lý queue trong khi Pod cũ drain.
- Worker mới không nhận cùng một partition/lease ngoài cơ chế broker cho phép.
- Prefetch, concurrency và connection pool không làm database quá tải khi surge.
- Pod mới chỉ nhận việc sau khi khởi tạo dependency và consumer thành công.
- Pod cũ dừng nhận việc trước khi kết thúc grace period.

PodDisruptionBudget có thể giúp giới hạn một số voluntary disruption thông qua eviction API, nhưng không thay thế drain trong ứng dụng và không nên coi là bảo đảm mọi rollout sẽ đợi tác vụ hoàn tất. Cần kiểm soát RollingUpdate strategy cùng lifecycle của worker.

### 7.2. Scale down và autoscaling

Autoscaler có thể giảm số replica khi queue depth thấp. Nếu chọn Pod đang xử lý tác vụ dài để scale down, worker vẫn cần graceful shutdown như khi deploy. Có thể cân nhắc scale-down stabilization window, ưu tiên Pod idle hoặc dùng termination handling của workload controller. Không chỉ dựa vào queue depth: queue có thể rỗng trong khi worker vẫn đang xử lý nhiều message đã nhận.

## 8. Ví dụ triển khai logic drain trong ứng dụng

Ví dụ TypeScript mang tính minh họa. Adapter queue cụ thể phải triển khai đúng semantics của broker đang dùng.

```typescript
let draining = false;
const inFlight = new Set<Promise<void>>();

async function handleDelivery(message: Message) {
  if (draining) {
    await queue.releaseForRedelivery(message);
    return;
  }

  const task = processIdempotently(message)
    .then(async () => {
      // ACK chỉ sau khi kết quả nghiệp vụ đã commit bền vững.
      await queue.ack(message);
    })
    .catch(async (error) => {
      await queue.retryOrDeadLetter(message, error);
    });

  inFlight.add(task);
  try {
    await task;
  } finally {
    inFlight.delete(task);
  }
}

async function shutdown(deadlineMs: number) {
  if (draining) return;
  draining = true;

  // Hủy consumer để broker không giao thêm message mới.
  await queue.cancelConsumer();

  // Chờ các handler hiện tại trong giới hạn thời gian.
  await waitForInFlightUntil(inFlight, deadlineMs);

  // Handler chưa xong phải checkpoint hoặc để broker redeliver;
  // không ACK chỉ để tiến trình thoát nhanh.
  await queue.close();
  await database.close();
}

process.on("SIGTERM", () => {
  void shutdown(Date.now() + 70_000);
});
```

Đây là pseudocode: `releaseForRedelivery`, `retryOrDeadLetter` và `waitForInFlightUntil` phải được cài theo broker, tránh ACK/NACK đồng thời với handler đang chạy và xử lý đúng trường hợp timeout không rõ kết quả. Trong code production, cần bảo đảm handler SIGTERM chỉ khởi chạy một lần, xử lý lỗi khi đóng tài nguyên và đặt deadline dựa trên grace period còn lại.

## 9. Quan sát trạng thái drain

Không thể đánh giá graceful shutdown chỉ bằng việc Pod đã biến mất. Cần quan sát số tác vụ, trạng thái queue và kết quả xử lý.

| Metric/log | Ý nghĩa |
|---|---|
| `worker_state` | Số worker ở RUNNING, DRAINING, STOPPING |
| `in_flight_tasks` | Số tác vụ đang chạy tại thời điểm drain |
| `drain_duration_seconds` | Thời gian từ khi bắt đầu drain đến khi thoát |
| `tasks_completed_during_drain` | Tác vụ hoàn tất trước khi dừng |
| `tasks_requeued_on_shutdown` | Tác vụ được trả lại queue hoặc chờ redelivery |
| `tasks_interrupted` | Tác vụ bị ngắt hoặc phải checkpoint |
| `ack_after_commit_failures` | Lỗi khi ACK sau khi đã commit |
| `visibility_extension_failures` | Không gia hạn được visibility/lease |
| `queue_depth` và `oldest_message_age` | Backlog và tuổi message lâu nhất |
| `redelivery_count` / `dead_letter_count` | Phát hiện retry loop hoặc poison message |
| `shutdown_deadline_exceeded` | Worker không thoát trước grace period |

Log nên có worker ID, message ID hoặc operation ID, trạng thái drain, thời gian còn lại và kết quả checkpoint. Không ghi payload nhạy cảm của message vào log.

Các dấu hiệu shutdown không an toàn:

- Pod thường xuyên kết thúc bằng SIGKILL sau grace period.
- Redelivery tăng đột biến trong mỗi lần rollout.
- Một message tạo side effect nhiều lần.
- Queue backlog hoặc oldest message age tăng mạnh khi scale down.
- Consumer mất partition/lease trong lúc handler vẫn ghi dữ liệu.
- Worker báo drain hoàn tất nhưng vẫn nhận message mới.

## 10. Phối hợp với các chiến lược triển khai

| Chiến lược | Tác động lên queue worker | Điều cần bảo đảm |
|---|---|---|
| Recreate | Dừng nhóm worker cũ rồi khởi động nhóm mới | Có đủ capacity dự phòng hoặc chấp nhận backlog; drain/lease/retry an toàn |
| Rolling Update | Thay worker theo batch, cũ và mới cùng hoạt động | Mixed-version message compatibility, concurrency và consumer rebalance đúng |
| Blue-Green | Hai nhóm worker có thể cùng tồn tại | Không để cả hai nhóm xử lý trùng cùng workload nếu không có partition/lease ownership rõ |
| Canary | Chỉ một phần worker hoặc loại job chạy phiên bản mới | Phân luồng job rõ ràng, đo lỗi theo version và có thể chuyển queue/consumer về stable |

Với worker, traffic không nhất thiết được chia bằng HTTP weight. Broker có thể phân phối message theo competing consumers, consumer group hoặc partition assignment. Nếu cần Canary, có thể route một loại message hoặc cohort sang queue/consumer group riêng; phải tránh việc cả stable và canary cùng nhận một message ngoài ý muốn.

## 11. Ví dụ thực hành: dừng invoice worker khi Rolling Update

Giả sử dịch vụ `invoice-worker` có bốn Pod, mỗi Pod concurrency 5. Một Pod đang xử lý ba invoice và chuẩn bị được thay bằng phiên bản mới.

**Bước 1 — Bắt đầu drain.** Pod nhận SIGTERM hoặc endpoint nội bộ được gọi. Worker chuyển sang DRAINING, readiness trả false và gọi cancel consumer để ngừng nhận message mới.

**Bước 2 — Theo dõi tác vụ đang chạy.** Ba invoice hiện tại tiếp tục xử lý. Worker không lấy thêm message vào buffer. Mỗi invoice dùng operation ID ổn định để chống tạo hóa đơn trùng nếu phải retry.

**Bước 3 — Hoàn tất và ACK.** Với từng invoice, worker commit kết quả vào database, ghi outbox event nếu cần gửi thông báo, sau đó ACK message. Chỉ ACK sau khi transaction nguồn đã thành công.

**Bước 4 — Xử lý tác vụ vượt deadline.** Nếu một invoice gọi hệ thống thuế ngoài quá lâu, worker kiểm tra trạng thái bằng operation ID. Nếu chưa thể xác nhận hoàn tất, lưu checkpoint hoặc để message được redeliver; không ACK mù quáng.

**Bước 5 — Đóng tài nguyên.** Khi in-flight bằng 0 hoặc đã xử lý các tác vụ chưa hoàn tất theo chính sách, worker đóng consumer, database pool và telemetry client rồi thoát trước grace period.

**Bước 6 — Xác minh sau rollout.** Kiểm tra queue depth, redelivery, duplicate invoice, oldest message age, số Pod mới Ready và lỗi theo version. Chỉ tiếp tục batch tiếp theo khi hệ thống ổn định.

## 12. Kiểm thử graceful shutdown

Nên kiểm thử ở staging với các tình huống có kiểm soát:

1. Gửi SIGTERM khi worker idle: consumer phải dừng nhận việc và tiến trình thoát nhanh.
2. Gửi SIGTERM khi đang xử lý tác vụ ngắn: tác vụ hoàn tất, commit rồi ACK.
3. Gửi SIGTERM khi tác vụ dài: worker checkpoint hoặc nhường việc an toàn trước deadline.
4. Ngắt kết nối broker khi đang xử lý: xác minh message có thể redeliver và không tạo side effect trùng.
5. Làm database timeout sau commit: retry không tạo bản ghi hoặc giao dịch thứ hai.
6. Để visibility timeout/lease gần hết: xác minh heartbeat, extension và takeover không làm hai worker cùng xử lý không kiểm soát.
7. Scale down nhiều Pod: queue vẫn có consumer capacity và backlog phục hồi trong thời gian dự kiến.
8. Buộc tiến trình không thoát đúng hạn trong môi trường thử nghiệm: xác minh cảnh báo SIGKILL và quy trình phục hồi message.
9. Rollout khi stable và canary cùng chạy: xác minh message schema tương thích và ownership không bị trùng.

Không thử nghiệm kill cưỡng bức trên production nếu chưa có kế hoạch kiểm soát tác động và phục hồi dữ liệu.

## 13. Checklist trước khi triển khai worker mới

### Nhận và dừng nhận message

- [ ] Worker có trạng thái RUNNING/DRAINING/STOPPING rõ ràng.
- [ ] SIGTERM hoặc tín hiệu tương đương kích hoạt drain đúng một lần.
- [ ] Consumer được cancel/pause trước khi chờ tác vụ đang chạy.
- [ ] Không có message mới được nhận sau thời điểm drain bắt đầu.
- [ ] Prefetch, batch size và concurrency phù hợp với thời gian drain.

### Tác vụ đang thực thi

- [ ] ACK/Complete/Delete/offset commit chỉ sau khi kết quả đã commit bền vững.
- [ ] Tác vụ dài có checkpoint, heartbeat/lease hoặc giới hạn thời gian.
- [ ] Timeout không rõ commit được xử lý bằng idempotency/tra cứu trạng thái.
- [ ] Side effect ngoài có operation ID hoặc cơ chế chống trùng.
- [ ] Tác vụ chưa hoàn tất được requeue/retry an toàn, không bị ACK sớm.

### Orchestrator và vận hành

- [ ] Grace period lớn hơn thời gian stop-accept, drain và cleanup với phần dự phòng.
- [ ] `preStop`, SIGTERM handler và readiness được phối hợp đúng.
- [ ] RollingUpdate/maxUnavailable/maxSurge không làm mất consumer capacity.
- [ ] Autoscaler xét cả in-flight task, không chỉ queue depth.
- [ ] Có metric drain duration, in-flight, redelivery, oldest message age và deadline exceeded.
- [ ] Đã diễn tập shutdown khi idle, đang xử lý và khi broker/dependency gặp lỗi.

Graceful shutdown của queue worker là quá trình ngừng nhận việc mới, hoàn tất hoặc chuyển giao an toàn những tác vụ đang chạy, rồi mới đóng tiến trình. Khi ACK đúng thời điểm, dùng idempotency, quản lý lease/timeout và đặt deadline phù hợp với orchestrator, rollout và scale down có thể diễn ra mà không làm mất hoặc nhân đôi công việc.
