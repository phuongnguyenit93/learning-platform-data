# Xử lý sự kiện lặp, đến sai thứ tự và kết quả bị gửi lại

Trong **Internal Developer Platform (IDP)**, một yêu cầu **Create service**, **Provision database** hoặc **Deploy** thường đi qua API, job store, queue, worker, workflow engine và hệ thống đích. Bên ngoài, developer chỉ nhìn thấy một operation; bên trong, cùng một sự kiện có thể được giao nhiều lần, các sự kiện có thể đến không theo thứ tự phát sinh, và callback báo kết quả có thể được gửi lại sau khi worker đã chuyển sang attempt khác.

Ví dụ, người dùng tạo dịch vụ `billing-api` từ template chuẩn. IDP mở yêu cầu tạo repository, cấu hình pipeline rồi triển khai image. Trong lúc thực thi:

- Outbox relay phát message `RepositoryProvisionRequested` hai lần vì mất phản hồi từ broker.
- Pipeline phát sự kiện `BuildSucceeded`, sau đó mới tới consumer một sự kiện `BuildStarted` vốn được gửi trước.
- Worker gọi provider để tạo namespace, mất kết nối trước khi nhận kết quả; provider gửi callback “đã tạo” hai lần, thậm chí sau khi job đã bắt đầu một attempt mới.

Nếu IDP áp dụng mọi message như một mệnh lệnh mới, nó có thể tạo tài nguyên trùng, hạ trạng thái `SUCCEEDED` về `RUNNING`, triển khai image cũ hoặc ghi đè kết quả của bước mới. Đây là vấn đề về **ngữ nghĩa xử lý sự kiện, nhận dạng ý định, phiên bản trạng thái và khả năng phục hồi**, không chỉ về cấu hình queue.

Bài thuộc chương **Thực thi bất đồng bộ** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, nơi nền tảng được thiết kế như **một sản phẩm nội bộ**: self-service API phải đáng tin, service catalog và template phải giữ quan hệ sở hữu, worker chỉ có quyền hạn chế, chính sách phải được kiểm tra đúng thời điểm, còn developer cần xem được tiến trình và kết quả có thể giải thích.

## 1. Phân biệt ba tình huống: duplicate, out-of-order và late result

Ba hiện tượng có thể giống nhau trong log nhưng khác cách xử lý:

| Hiện tượng | Ví dụ | Câu hỏi phải trả lời | Kiểm soát chính |
| --- | --- | --- | --- |
| **Sự kiện lặp (duplicate delivery)** | Broker giao `StepReady(job42, deploy)` hai lần | Hai message có đại diện **cùng một sự kiện/ý định** không? | Inbox dedup, idempotency, conditional claim |
| **Sự kiện đến sai thứ tự (out of order)** | `BuildSucceeded(seq=8)` đến trước `BuildStarted(seq=7)` | Thứ tự nào là cần thiết đối với thực thể này? | Per-aggregate version/sequence, trạng thái có điều kiện, gap handling |
| **Kết quả bị gửi lại hoặc đến muộn (redelivered/late result)** | Callback `ProvisionSucceeded(attempt=1)` đến sau `attempt=2` | Kết quả có còn thuộc **attempt và thế hệ công việc hiện hành** không? | Correlation/attempt ID, fencing, kiểm chứng side effect, reconciliation |

Một message trùng thường có thể bỏ qua sau khi đã ghi nhận kết quả. Một message đến **sai thứ tự** vẫn có thể chứa dữ kiện chưa xử lý và không thể luôn xóa bỏ. Một callback **đến muộn** có thể là kết quả của side effect đã thực sự xảy ra; không cho callback cũ ghi đè trạng thái cũng không đồng nghĩa có thể quên tài nguyên bên ngoài.

### Một mô hình phát sinh sự cố

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant DB as Job store + outbox
    participant Queue as Broker
    participant Worker as Worker
    participant Provider as Git/CI/Cloud provider

    Dev->>API: Create service billing-api
    API->>DB: Commit job + outbox
    DB->>Queue: Publish StepReady
    Note over DB,Queue: Relay mất ACK nên publish lại
    DB->>Queue: Publish lại cùng event
    Queue->>Worker: Delivery 1
    Queue->>Worker: Delivery 2 (trùng)
    Worker->>DB: Claim step theo trạng thái/version
    Worker->>Provider: Request operationKey ổn định
    Provider-->>Worker: Timeout, kết quả không rõ
    Note over Worker,Provider: Provider có thể đã tạo tài nguyên
    Provider-->>API: Callback SUCCEEDED attempt cũ
    Provider-->>API: Callback SUCCEEDED gửi lại
    API->>DB: Kiểm tra event, attempt, state rồi commit
~~~

Điểm bất biến cần giữ là: **một ý định được tiếp nhận có định danh rõ; mỗi thay đổi trạng thái phải có điều kiện hợp lệ; tác động bên ngoài cần khả năng nhận diện và đối soát dù thông điệp không đi theo thứ tự lý tưởng**.

## 2. Vì sao phải giả định message có thể đến nhiều lần?

Trong kiến trúc bất đồng bộ, một số nguồn gây trùng phổ biến:

1. **Broker giao lại sau khi worker chết.** Worker đã xử lý xong nhưng chết trước khi ACK; broker không biết đã hoàn thành và giao lại.
2. **Outbox relay publish lại.** Relay gửi thành công nhưng chưa ghi `published_at`; khi chạy lại, nó phát cùng event.
3. **Webhook provider retry.** Hệ thống bên ngoài gửi callback lặp khi chưa nhận HTTP 2xx hoặc theo chính sách giao lại.
4. **Client lặp request.** Portal/CLI mất HTTP response và gửi lại `POST`; nếu thiếu idempotency key, tạo nhiều job.
5. **Người vận hành replay.** Cần tái xử lý event sau khi sửa lỗi consumer hoặc khôi phục dữ liệu.
6. **Hạ tầng thay đổi.** Consumer rebalance, timeout, network partition hoặc failover gây message đang xử lý được giao cho instance khác.

Nhiều hệ thống queue cung cấp kiểu giao **at-least-once**. Ngay cả khi broker hỗ trợ một cơ chế “exactly-once” trong phạm vi broker/transaction của nó, điều đó **không tự bảo đảm** một lệnh tạo repository, gửi email hoặc tạo database ở hệ thống bên ngoài chỉ chạy một lần.

**Thiết kế an toàn:** chấp nhận có duplicate, nhận diện duplicate sớm, và khiến tác động nghiệp vụ có thể thực hiện lại an toàn.

## 3. Xác định danh tính: event ID, operation ID và business key

Muốn chống trùng đúng, cần phân biệt các loại định danh. Chúng trả lời những câu hỏi khác nhau:

| Trường | Ý nghĩa | Dùng vào việc gì? |
| --- | --- | --- |
| `eventId` | Danh tính bất biến của **một sự kiện đã phát** | Inbox dedup cùng event được giao nhiều lần |
| `operationId` / `jobId` | Danh tính của **yêu cầu self-service** đã được chấp nhận | API tra cứu, audit, gom các bước |
| `stepKey` | Tên bước trong operation | Xác định hoạt động và phụ thuộc |
| `attemptId` | Danh tính **một lần thực thi** của bước | Phân biệt callback cũ và mới |
| `businessKey` | Định danh tài nguyên/ý định nghiệp vụ | Đảm bảo resource không bị tạo trùng |
| `correlationId` | Liên kết các log/event cùng một luồng | Điều tra, tracing |
| `aggregateId` | Thực thể mà thứ tự sự kiện có nghĩa | Phân vùng và đánh số thứ tự |
| `aggregateVersion` / `sequence` | Phiên bản có thứ tự **trong phạm vi aggregate** | Chống ghi đè trạng thái cũ, phát hiện gap |
| `schemaVersion` | Phiên bản payload của sự kiện | Giải mã và tương thích consumer |
| `producerId` / `source` | Nguồn phát sự kiện | Phân biệt namespace của event ID, xác thực nguồn |

Ví dụ event envelope do IDP phát:

~~~json
{
  "eventId": "evt_18a9",
  "eventType": "StepCompleted",
  "schemaVersion": 1,
  "producer": "idp-workflow",
  "aggregateType": "Operation",
  "aggregateId": "op_billing_41",
  "aggregateVersion": 7,
  "operationId": "op_billing_41",
  "stepKey": "ensure_repository",
  "attemptId": "attempt_2",
  "businessKey": "tenant-a/billing-api/dev",
  "occurredAt": "2026-12-01T09:10:02Z",
  "correlationId": "corr_7f3",
  "payload": {
    "repositoryId": "repo_742",
    "result": "SUCCEEDED"
  }
}
~~~

Đây là **schema minh họa**. Thứ tự dựa trên `aggregateVersion` phải được cấp bởi nguồn lưu trạng thái có thể đảm bảo tăng tuần tự trong aggregate, **không lấy đơn thuần từ timestamp**. Nếu mỗi producer tự tăng bộ đếm riêng mà không có điều phối, chúng không tạo ra một chuỗi duy nhất có thể so sánh.

### Không dùng một khóa để giải quyết mọi loại trùng

- Hai lần broker giao cùng `eventId` là **delivery duplicate**.
- Hai event khác `eventId` nhưng cùng `operationId/stepKey` có thể là hai cập nhật trạng thái thực sự, hoặc hai callback mô tả cùng kết quả.
- Hai request khác `operationId` nhưng cùng `businessKey` có thể là hai ý định hợp lệ để **cập nhật** cùng service, cũng có thể là một lần tạo tài nguyên bị lặp. Cần quy tắc phiên bản, owner và intent.
- Một callback với `attemptId` cũ có thể chứa bằng chứng về side effect cần thu hồi hoặc đối soát, dù không còn được phép kết thúc attempt hiện hành.

Không nên tính hash payload rồi coi mọi message có payload giống nhau là duplicate. Hai job độc lập cùng yêu cầu kiểm tra một image digest có thể là hai nghiệp vụ hợp lệ; ngược lại, cùng một sự kiện được đóng gói khác chút ít vẫn đại diện một kết quả duy nhất. **Khóa chống trùng phải được định nghĩa theo ngữ nghĩa nghiệp vụ**.

## 4. Inbox pattern: ghi nhận sự kiện đã xử lý một cách nguyên tử

Một consumer đọc message có thể dùng **inbox** — bảng lưu event đã nhận/đã áp dụng — để không xử lý cùng event nhiều lần. Khi mọi thay đổi cần thiết đều nằm trong **cùng một database**, có thể ghi inbox và thay đổi trạng thái trong một transaction.

Ví dụ PostgreSQL rút gọn:

~~~sql
CREATE TABLE consumed_events (
    consumer_name TEXT NOT NULL,
    source        TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    operation_id  TEXT,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, source, event_id)
);

CREATE TABLE operation_steps (
    operation_id   TEXT NOT NULL,
    step_key       TEXT NOT NULL,
    status         TEXT NOT NULL,
    current_attempt TEXT,
    version        BIGINT NOT NULL DEFAULT 0,
    result_ref     TEXT,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_key)
);
~~~

Đây là schema minh họa; production cần thêm bảo vệ tenant, constraints, audit, index và retention. Cặp khóa `(consumer_name, source, event_id)` tránh việc event ID tình cờ giống nhau từ hai nguồn và tách quyền xử lý của các consumer độc lập.

Đoạn SQL giao dịch minh họa:

~~~sql
BEGIN;

-- Trả về 0 dòng nếu consumer đã commit xử lý event này.
INSERT INTO consumed_events
    (consumer_name, source, event_id, operation_id)
VALUES
    ('operation-state', :source, :event_id, :operation_id)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- Nếu insert không trả về dòng:
--   ROLLBACK hoặc COMMIT không thay đổi state, sau đó ACK message.
-- Nếu insert thành công:
--   Lock và kiểm tra transition, attempt, aggregateVersion.
SELECT status, current_attempt, version
FROM operation_steps
WHERE operation_id = :operation_id AND step_key = :step_key
FOR UPDATE;

-- Áp transition hợp lệ bằng UPDATE có điều kiện;
-- ghi audit/outbox nếu có tác động theo sau trong CÙNG transaction.

COMMIT;
~~~

**Điều kiện cốt lõi:** nếu lưu inbox trước rồi xử lý state ở một transaction khác, crash giữa hai bước có thể khiến event bị đánh dấu “đã xử lý” nhưng effect chưa được áp dụng. Inbox phải được ghi cùng thay đổi state mà nó bảo vệ, hoặc dùng một state machine inbox riêng (`RECEIVED → PROCESSING → PROCESSED`) có lease và cơ chế khôi phục rõ ràng.

Sau `COMMIT`, consumer mới ACK message. Nếu ACK thất lạc, message sẽ được giao lại và inbox sẽ phát hiện duplicate. Nếu transaction rollback, inbox không ghi thành công, event có thể được giao lại để xử lý.

### Có nên giữ mọi event ID vĩnh viễn?

Không nhất thiết. Cần chọn **retention** ít nhất phù hợp với cửa sổ redelivery, replay, archive và yêu cầu kiểm toán. Khi xóa inbox quá sớm, event cũ có thể quay lại và được coi là mới. Phương án gồm:

- Lưu mã/phiên bản cao nhất của aggregate cùng trạng thái cuối để chặn cập nhật lỗi thời.
- Lưu tombstone hoặc business operation record trong thời gian phù hợp với vòng đời tài nguyên.
- Tách audit lâu dài khỏi inbox chỉ phục vụ dedup ngắn/trung hạn.
- Re-drive dữ liệu lịch sử qua pipeline có kiểm tra version và khả năng tái dựng, thay vì xóa bảng dedup rồi phát mọi message như mới.

**Inbox chống lặp một event**, nhưng không thay thế kiểm tra tính hợp lệ của transition hoặc idempotency bên ngoài database.

## 5. Hai lớp idempotency: message và tác động nghiệp vụ

Giả sử consumer nhận hai event khác ID cùng yêu cầu tạo repository từ template cho `billing-api`. Inbox nhận cả hai vì `eventId` khác nhau. Nếu mỗi event gọi `CreateRepository` bằng tên mới, vẫn có thể tạo trùng.

Vì vậy cần hai lớp:

1. **Message deduplication:** cùng event đã xử lý thì không áp lại state transition.
2. **Business idempotency:** cùng ý định tạo/tác động tài nguyên thì hệ thống đích cho ra **cùng kết quả nghiệp vụ** hoặc kiểm tra được tài nguyên đã tồn tại đúng owner.

Ví dụ mã giả:

~~~python
async def ensure_repository(intent, operation_key):
    existing = await git_provider.find_by_service_id(
        tenant=intent.tenant,
        service_id=intent.service_id,
    )

    if existing is not None:
        verify_owner_and_template(existing, intent)
        return existing.repository_id

    try:
        created = await git_provider.create_from_template(
            service_id=intent.service_id,
            template_version=intent.template_version,
            idempotency_key=operation_key,  # Chỉ nếu provider hỗ trợ.
        )
        return created.repository_id
    except RepositoryAlreadyExists:
        existing = await git_provider.find_by_service_id(
            tenant=intent.tenant,
            service_id=intent.service_id,
        )
        verify_owner_and_template(existing, intent)
        return existing.repository_id
~~~

Việc `find → create` không nguyên tử trên hai request song song nếu provider không có unique constraint/idempotency. Nên dùng định danh ổn định, ràng buộc unique phía provider, hoặc tuần tự hóa theo `(tenant, service)`. Khi retry sau timeout, **không được đổi operation key** của cùng một tác động đã gửi.

### Ba mức độ cần đo riêng

| Tầng | Điều có thể bảo đảm | Điều không được suy ra |
| --- | --- | --- |
| Broker | Cách giao message theo hợp đồng broker; có thể giao lại | Side effect ở Git/cloud chỉ xảy ra đúng một lần |
| Database + inbox | Một bản ghi event được áp vào DB state tối đa một lần theo unique key và transaction | Lệnh API bên ngoài database chỉ chạy một lần |
| API đích/idempotent activity | Cùng operation key nhận lại tài nguyên hoặc kết quả phù hợp | Mọi callback đến đúng thứ tự hay policy vẫn hợp lệ |

**“Exactly once” phải luôn gắn với phạm vi.** Một transaction ở broker không biến ba hệ thống bên ngoài thành một giao dịch phân tán duy nhất.

## 6. Sự kiện sai thứ tự: thứ tự của cái gì và trong phạm vi nào?

Một broker có thể giữ thứ tự message **trong một partition, từ một producer hoặc một nhóm key**, tùy hệ thống; điều đó không đồng nghĩa mọi sự kiện của toàn IDP có thứ tự tổng thể. Ngay cả khi publish đúng thứ tự, nhiều consumer/worker, retry, webhook, network delay và pipeline độc lập vẫn có thể khiến một consumer quan sát thứ tự khác.

Ví dụ một pipeline có chuỗi:

~~~text
1. BuildQueued   (sequence=10)
2. BuildStarted  (sequence=11)
3. BuildPassed   (sequence=12)
~~~

Consumer nhận:

~~~text
Đến 09:00:02: BuildPassed  (sequence=12)
Đến 09:00:03: BuildQueued  (sequence=10)
Đến 09:00:06: BuildStarted (sequence=11)
~~~

Nếu handler luôn thực thi `status = event.status`, trạng thái cuối sẽ thành `RUNNING` dù build đã thành công. Cần xác định **nguồn cấp version và tính đơn điệu của trạng thái**, không dùng thứ tự nhận làm thứ tự nghiệp vụ.

### Chọn phạm vi aggregate

Nhiều thao tác IDP có thể tách thứ tự theo khóa:

- `operationId`: thứ tự trạng thái của một yêu cầu self-service.
- `(operationId, stepKey)`: phiên bản/attempt của một bước.
- `(tenant, service, environment)`: thứ tự deploy của một dịch vụ trên một môi trường.
- `resourceUid`: thế hệ desired state của CRD/tài nguyên được controller quản lý.

Có thể phân vùng queue theo `aggregateId` để giữ thứ tự xử lý cho cùng thực thể **nếu broker và consumer bảo đảm điều đó trong cấu hình sử dụng**. Dù vậy vẫn cần version check, bởi replay, failover, nhiều producer và callback bên ngoài có thể phá kỳ vọng thứ tự.

## 7. Ba chiến lược xử lý sự kiện đến sai thứ tự

Không có một chiến lược phù hợp mọi loại event. Chọn theo việc event đại diện **snapshot**, **delta cần đủ thứ tự**, hay **tín hiệu yêu cầu đọc trạng thái mới nhất**.

| Kiểu sự kiện | Ví dụ | Chiến lược phù hợp |
| --- | --- | --- |
| **Snapshot/desired state có version** | `DeploymentDesiredChanged(generation=8)` | Chỉ áp version mới hơn; sự kiện cũ không ghi đè |
| **Delta phụ thuộc chặt vào lịch sử** | `QuotaReserved(+2)`, `QuotaReleased(-2)` | Phải xử lý đúng phiên bản/tính toàn vẹn, giữ buffer gap hoặc lấy lại snapshot |
| **Tín hiệu “có thay đổi”** | `ServiceCatalogChanged(serviceId)` | Đọc trạng thái mới nhất từ nguồn chân lý rồi reconcile; event không nhất thiết mang dữ liệu đủ để áp trực tiếp |
| **Kết quả step/attempt** | `BuildSucceeded(attemptId)` | Kiểm tra attempt hiện hành, terminal state và side effect |
| **Sự kiện kiểm soát quyền** | `AccessRevoked` | Xác minh trạng thái quyền hiện tại; không bỏ qua chỉ vì version từ một stream khác thấp hơn |

### Chiến lược A: chặn phiên bản cũ bằng compare-and-set

Với snapshot trạng thái từ một **nguồn phát có sequence đáng tin cậy**, có thể áp nếu `incoming.version > stored.version`:

~~~sql
UPDATE resource_projection
SET desired_config = :config,
    source_version = :incoming_version,
    updated_at = now()
WHERE resource_id = :resource_id
  AND source_version < :incoming_version;
~~~

Cần có hàng ban đầu hoặc cơ chế upsert/khóa phù hợp. Lệnh trên cho phép **bỏ qua các bản snapshot cũ**. Nó không phù hợp nếu mỗi sự kiện là một delta phải áp đầy đủ hoặc mỗi version do producer khác nhau cấp độc lập.

### Chiến lược B: xử lý sequence liên tiếp và phát hiện gap

Với delta phải áp đúng thứ tự, consumer chỉ xử lý `seq = lastAppliedSeq + 1`.

~~~mermaid
flowchart TD
    I["Nhận event có seq = n"] --> C{"n so với lastAppliedSeq?"}
    C -->|n <= last| D["Đã cũ hoặc lặp: tra event ID và audit"]
    C -->|n = last + 1| A["Áp chuyển trạng thái trong transaction"]
    C -->|n > last + 1| G["Phát hiện gap: giữ có giới hạn và truy vấn lại"]
    A --> N["last = n; xử lý tiếp buffer liên tiếp"]
    G --> T{"Có đủ sự kiện bị thiếu trước deadline?"}
    T -->|Có| A
    T -->|Không| R["Lấy snapshot/đồng bộ lại hoặc báo cần can thiệp"]
~~~

Ví dụ:

~~~python
def classify_sequence(last_applied, incoming):
    if incoming.sequence <= last_applied:
        return "OLD_OR_DUPLICATE"
    if incoming.sequence == last_applied + 1:
        return "NEXT"
    return "GAP"
~~~

`lastAppliedSeq` cần thuộc đúng `(producer, aggregate)` hoặc một stream có thứ tự được xác định. Chỉ cần trùng sequence từ hai producer khác nhau là đủ làm hỏng giả định; hệ thống phải thiết kế nguồn cấp phiên bản trước khi dùng thuật toán này.

**Quản lý gap có giới hạn:** buffer phải có TTL, dung lượng tối đa và deadline. Một event bị mất vĩnh viễn không được làm toàn bộ service chờ vô hạn. Có thể gọi API nguồn lấy sự kiện thiếu, lấy snapshot có version rồi replay những event còn cần thiết, hoặc chuyển sang trạng thái điều tra thủ công. Không “tự nhảy” sequence khi semantics yêu cầu áp đầy đủ delta.

### Chiến lược C: event chỉ đánh thức reconciler

Với nhiều tài nguyên IDP, sự kiện có thể chỉ mang `resourceId`. Controller/reconciler đọc **desired state** và **observed state** hiện tại rồi tự tính thao tác cần làm.

~~~python
async def on_resource_changed(event):
    key = parse_resource_key(event)
    await reconcile_queue.enqueue_unique(key)

async def reconcile(key):
    desired = await catalog_or_api.get_desired_state(key)
    observed = await infrastructure.observe(key)
    await ensure_convergence(desired, observed)
~~~

Cách này thường giảm phụ thuộc vào thứ tự giao message vì **điều cần đúng là trạng thái cuối cùng của tài nguyên**. Tuy nhiên, vẫn cần version/ownership và idempotency để tránh worker cũ ghi đè sau khi desired state mới được lưu. Đối với sự kiện thay đổi quyền hoặc tài chính, không được tự động biến mọi sự kiện thành “chỉ lấy snapshot mới nhất” nếu yêu cầu audit/delta phải giữ đầy đủ.

## 8. State machine ngăn callback cũ ghi lùi tiến trình

Một operation có thể có các trạng thái `QUEUED → RUNNING → SUCCEEDED/FAILED`; một bước có thể `RETRY_WAIT` và được claim nhiều lần. Nếu callback `RUNNING` đến sau callback `SUCCEEDED`, state machine không được lùi lại `RUNNING`.

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Claim đúng attempt
    RUNNING --> WAITING_EXTERNAL: Đã gửi yêu cầu và chờ callback
    WAITING_EXTERNAL --> SUCCEEDED: Callback đúng attempt, xác minh kết quả
    WAITING_EXTERNAL --> RETRY_WAIT: Lỗi tạm thời có thể retry
    RETRY_WAIT --> RUNNING: Attempt mới được claim
    RUNNING --> FAILED: Lỗi cuối
    WAITING_EXTERNAL --> FAILED: Callback lỗi xác định
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Sau khi `SUCCEEDED`, callback `Started` hoặc `Running` của cùng attempt được ghi nhận là **stale** và không áp. Sau khi `FAILED`, một callback `Succeeded` xuất hiện muộn cần điều tra ngữ nghĩa: đây có thể là side effect đã xảy ra dù job báo thất bại, không nên chỉ ghi thành công tùy ý hay bỏ qua hoàn toàn.

### Dùng transition có điều kiện

Ví dụ callback báo `StepSucceeded` cho `attempt_2`:

~~~sql
UPDATE operation_steps
SET status = 'SUCCEEDED',
    result_ref = :verified_result_ref,
    version = version + 1,
    updated_at = now()
WHERE operation_id = :operation_id
  AND step_key = :step_key
  AND current_attempt = :attempt_id
  AND status = 'WAITING_EXTERNAL'
  AND version = :expected_version;
~~~

Chỉ cập nhật khi **đúng operation, bước, attempt, trạng thái và version**. Nếu không có hàng nào thay đổi, phải phân biệt: event lặp, attempt đã cũ, bước đã terminal, version cạnh tranh, hoặc dữ liệu không hợp lệ. Ghi audit/metric tương ứng rồi quyết định ACK, retry hay điều tra.

**Không dùng thứ tự độ ưu tiên kiểu `FAILED > SUCCEEDED > RUNNING` cho mọi trường hợp.** Một bước có thể thất bại rồi retry thành công ở **attempt mới**; một callback thất bại đến sau thành công ở cùng attempt không được ghi đè; một job bị cancel có thể vẫn để lại tài nguyên. Điều kiện chuyển trạng thái phải xét attempt và business semantics.

## 9. Kết quả của attempt cũ đến sau attempt mới: fencing và đối soát

Đây là tình huống khó vì callback cũ có thể là bằng chứng về side effect có thật.

Giả sử:

1. Worker `W1` claim bước tạo namespace với `attempt=1`, `fence=11`.
2. `W1` gọi provider tạo namespace và mất kết nối trước khi commit kết quả.
3. Lease hết hạn; scheduler cho `W2` claim lại `attempt=2`, `fence=12`.
4. Provider gửi callback `ProvisionSucceeded(attempt=1)`.
5. `W2` cũng có thể đang xử lý cùng ý định.

~~~mermaid
sequenceDiagram
    participant W1 as Worker W1
    participant Store as Step/job store
    participant Prov as Cloud/Kubernetes API
    participant W2 as Worker W2
    participant CB as Callback consumer

    W1->>Store: Claim attempt1, fence11
    W1->>Prov: Ensure namespace (operationKey ổn định)
    Prov--xW1: Response mất
    Note over Store: Lease attempt1 hết hạn
    W2->>Store: Claim attempt2, fence12
    Prov->>CB: Success callback attempt1
    CB->>Store: Kiểm attempt hiện hành = attempt2
    Store-->>CB: attempt1 đã cũ, không ghi đè
    CB->>Prov: Tra cứu namespace theo resource key/owner
    Prov-->>CB: Namespace đã tồn tại đúng intent
    CB->>Store: Ghi evidence/reconcile event
    W2->>Prov: Xác minh trạng thái thay vì tạo mù
    W2->>Store: Commit result nếu còn sở hữu fence12
~~~

**Fencing token trong job store chỉ ngăn worker cũ cập nhật database.** Nó không tự ngăn API đích tiếp tục thực hiện lệnh cũ. Cần một hoặc nhiều bảo vệ ở cấp side effect: operation key ổn định, tài nguyên có unique identity, optimistic concurrency/resourceVersion, owner marker và lộ trình đối soát.

### Xử lý callback attempt cũ có nghĩa gì?

- Không dùng callback cũ để trực tiếp đặt `currentAttempt=SUCCEEDED`.
- Lưu event/evidence có correlation và lý do “stale attempt”, trong phạm vi retention/audit.
- Đối chiếu tài nguyên đích để xem tác động đã xảy ra hay chưa; cập nhật **resource inventory** hoặc báo reconciliation theo owner hợp lệ.
- Nếu tài nguyên đúng intent và attempt hiện hành có thể xác minh, worker hiện hành hoàn tất qua state transition của **chính attempt hiện hành**.
- Nếu tài nguyên trái intent hoặc tạo trùng, chuyển xử lý cleanup/compensation được kiểm soát. Tránh xóa dữ liệu khi chưa rõ ownership.

Nếu callback đến cho **workflow version cũ** hoặc **generation cũ** của cùng service, luôn kiểm tra desired state hiện tại trước khi hành động. Một rollout thành công của image `A` không có quyền đưa `A` trở lại sau khi desired image đã là `B`.

## 10. Callback và webhook: chống replay, giả mạo và liên kết nhầm tenant

Thông điệp từ queue nội bộ khác callback từ provider bên ngoài: webhook/callback là **đầu vào qua ranh giới tin cậy**. Ngoài chống duplicate và sai thứ tự, phải xác minh nguồn gửi và đối tượng được cập nhật.

Yêu cầu tối thiểu:

| Kiểm soát | Mục đích |
| --- | --- |
| **Xác thực nguồn** | Chữ ký HMAC theo cấu hình provider, mTLS, token chuyên dụng hoặc cơ chế được hỗ trợ |
| **Chống replay** | Kiểm tra timestamp/nonce theo contract; ghi event ID và thời gian đã xử lý |
| **Kiểm tra correlation** | Callback phải khớp `providerRequestId` hoặc operation key đã đăng ký |
| **Tenant/resource authorization** | Không cho callback tùy ý chỉ vào operation của tenant khác |
| **Schema validation** | Chặn trường thừa nguy hiểm, enum không biết và phiên bản không tương thích |
| **Lịch sử và audit** | Ghi source, event ID, status quyết định, thời điểm và correlation |
| **Dữ liệu an toàn** | Không log secret, raw credential, kubeconfig hoặc payload nhạy cảm |
| **Rate limiting** | Chống flood, webhook retry storm và callback từ nguồn lỗi |

**Không tin `operationId` tự khai trong body nếu chưa xác thực và đối chiếu với provider request đã đăng ký**. Một webhook chỉ nêu “operation op_123 succeeded” không đủ bằng chứng cập nhật job nếu chưa có quan hệ đáng tin với provider, tenant và attempt tương ứng.

### Phân biệt “đã nhận callback” và “đã áp dụng kết quả”

Có thể trả HTTP 2xx khi callback đã được **ghi bền vững** (inbox hoặc hàng đợi ingress có nguồn chân lý) để tránh provider gửi lại không cần thiết. Nhưng nếu validation/chữ ký thất bại, không được đánh dấu như callback hợp lệ. Nếu database tạm thời không thể lưu, cần phản hồi lỗi tạm thời theo contract provider để provider thử lại.

Một hệ thống có thể nhận callback, commit ingress event, rồi xử lý bất đồng bộ. Khi đó inbox có **trạng thái xử lý riêng** và cơ chế retry nếu xử lý thất bại; không được hiểu `202/200` đối với provider là “công việc nghiệp vụ đã thành công”.

## 11. Mẫu xử lý callback có dedup và transition bền vững

Giả sử provider gửi một event `BuildSucceeded`. Consumer nên thực hiện các bước logic:

1. Xác thực webhook, giải mã schema và lấy `source/eventId/providerRequestId`.
2. Tìm đúng provider request đã được IDP đăng ký, suy ra `tenant/operation/step/attempt`.
3. Trong transaction, ghi inbox với unique key, khóa bản ghi step hoặc áp compare-and-set.
4. Nếu duplicate, ACK thành công mà không áp lại transition.
5. Nếu đúng attempt và transition hợp lệ, xác minh kết quả cần thiết, cập nhật step/result/audit và ghi outbox cho successor.
6. Nếu callback cũ, không áp vào step hiện hành; ghi nhận evidence, đưa vào đối soát nếu side effect có thể còn tồn tại.
7. Commit rồi ACK. Nếu commit thất bại, cho provider/broker gửi lại theo hợp đồng.

~~~python
async def receive_build_callback(raw_payload, headers):
    event = verify_signature_and_parse(raw_payload, headers)
    bound = await provider_requests.lookup(
        provider=event.source,
        provider_request_id=event.provider_request_id,
    )
    if bound is None:
        raise UnknownCorrelationError()

    # Dữ liệu tenant/operation/step đến từ binding đã lưu,
    # không tin định danh operation tùy ý trong event body.
    async with db.transaction() as tx:
        is_new = await tx.try_insert_inbox(
            consumer="build-callbacks",
            source=event.source,
            event_id=event.event_id,
        )
        if not is_new:
            return "DUPLICATE_ACK"

        step = await tx.lock_step(
            bound.tenant_id, bound.operation_id, bound.step_key
        )

        if step.current_attempt != bound.attempt_id:
            await tx.record_stale_result(step, event, bound)
            await tx.enqueue_reconciliation_if_needed(step, bound)
            return "STALE_RECORDED"

        if step.status == "SUCCEEDED":
            await tx.record_redundant_result(step, event)
            return "ALREADY_SUCCEEDED"

        if step.status != "WAITING_EXTERNAL":
            await tx.record_invalid_transition(step, event)
            return "NOT_APPLIED"

        result = validate_result_reference(event, bound)
        changed = await tx.succeed_step_if_current(
            step, expected_version=step.version, result=result
        )
        if not changed:
            raise RetryTransactionConflict()

        await tx.unlock_successors_if_ready(step.operation_id)
        await tx.write_outbox_for_newly_ready_steps(step.operation_id)

    return "APPLIED_ACK"
~~~

**Mã giả có chủ đích giản lược.** Đối với callback báo side effect phức tạp, việc đọc provider để xác minh có thể phải làm **trước/sau transaction** theo trạng thái trung gian và không nên giữ khóa database trong khi chờ HTTP chậm. Khi ghi một callback trước rồi thực hiện xác minh ở bước async, cần có workflow inbox `RECEIVED → VERIFYING → APPLIED/IGNORED` phục hồi được sau crash.

Nếu transaction ở trên trả về sớm bên trong `async with`, giả định context manager commit đúng; implementation thật phải kiểm tra behavior thư viện. Với thay đổi state cùng nhiều table, cần concurrency control phù hợp để không “đánh dấu đã xử lý” khi transition đã rollback. Một callback bất hợp lệ về bảo mật nên được xử lý theo chính sách ingress, **không phải cố đưa vào inbox thành sự kiện đã xác nhận**.

## 12. Chuyển trạng thái và phát sự kiện bằng transactional outbox

Tránh thiết kế “commit job thành công rồi publish event tiếp theo” như hai thao tác độc lập không có đường phục hồi. Nếu process chết giữa hai thao tác, successor có thể chờ mãi. **Transactional outbox** ghi sự kiện phát tiếp trong cùng transaction với state transition.

~~~sql
BEGIN;

UPDATE operation_steps
SET status = 'SUCCEEDED',
    result_ref = :result_ref,
    version = version + 1
WHERE operation_id = :operation_id
  AND step_key = :step_key
  AND current_attempt = :attempt_id
  AND status = 'WAITING_EXTERNAL';

-- Chỉ khi UPDATE chuyển đúng trạng thái, mở khóa các bước
-- có tất cả dependency thành công; ghi StepReady vào outbox.
INSERT INTO outbox_events
    (id, aggregate_id, event_type, payload)
VALUES
    (:new_event_id, :operation_id, 'StepReady', :payload);

COMMIT;
~~~

Đây là SQL **phác thảo ý tưởng**, không phải một transaction hoàn chỉnh có thể copy thẳng vào production: phải kiểm tra số hàng UPDATE, tính successor đủ điều kiện, chống ghi outbox lặp, và đặt toàn bộ bước trong transaction với locking/isolation phù hợp. Outbox relay có thể publish nhiều lần, nên downstream consumer phải có inbox/idempotency.

~~~mermaid
flowchart LR
    P["Producer/API hoặc worker"] --> T["Một DB transaction"]
    T --> S[("Job / step state")]
    T --> O[("Outbox events")]
    O --> R["Outbox relay"]
    R --> Q[("Queue")]
    Q --> C["Consumer"]
    C --> I[("Inbox + conditional state")]
    I --> N["Outbox sự kiện kế tiếp"]
    N --> Q
~~~

Lưu ý vòng xử lý được phép xuất hiện trong workflow dài. Ranh giới cần bảo vệ là **thực thi đúng một lần về mặt ngữ nghĩa** cho transition/side effect, dù event được phát lặp hoặc consumer khởi động lại.

## 13. Phân biệt event sự thật, lệnh và trạng thái mong muốn

Một nguồn gây lỗi thiết kế khác là dùng từ `event` cho mọi thông điệp. Trong IDP cần phân biệt:

| Loại | Ví dụ | Ngữ nghĩa | Cách xử lý duplicate/out-of-order |
| --- | --- | --- | --- |
| **Command/intent** | `DeployImageRequested` | Yêu cầu thực hiện hành động nếu được phép | Idempotency key, policy check, version/concurrency |
| **Fact/event** | `DeploymentReadyObserved` | Thông báo một điều đã quan sát | Không lặp side effect; kiểm version/nguồn trước khi cập nhật projection |
| **Desired state** | `AppService.spec.image = digestB` | Trạng thái cần hệ thống duy trì | Reconciler đọc latest desired generation |
| **Result/callback** | `ProvisionSucceeded(requestId)` | Kết quả của hoạt động bên ngoài | Correlate attempt/resource, xác minh side effect |
| **Notification** | `EmailNotificationRequested` | Tác vụ gửi tới người dùng | Delivery key/semantic dedup, ngăn gửi trùng theo chính sách |

Nếu một event báo “database đã được tạo”, consumer không được coi nó như một command “hãy tạo database”. Nếu event `ServiceChanged` chỉ là tín hiệu, consumer nên tải catalog state mới nhất chứ không ghi đè bằng snapshot lỗi thời trong message.

**Sự kiện audit** cần ghi nhận từng sự thật quan trọng theo hợp đồng, kể cả khi projection chỉ cần phiên bản mới nhất. Không được xóa các chứng cứ quan trọng chỉ vì chúng đến muộn.

## 14. Thứ tự đa nguồn và tính nhân quả

Thứ tự theo một aggregate là hữu ích nhưng không giải quyết toàn bộ workflow. Ví dụ deploy chỉ được bắt đầu sau khi:

- Repository đã có và đúng owner.
- Build artifact đã hoàn thành, digest được phê duyệt.
- Namespace và quota đã `Ready`.
- Chính sách production hiện tại cho phép deploy.

Các sự kiện đến từ Git provider, CI, Kubernetes và policy engine **không có một sequence chung**. Thay vì cố tạo total order toàn cục, IDP cần ghi trạng thái bền vững cho từng dependency rồi xác định điều kiện mở khóa bước theo DAG.

~~~mermaid
flowchart TD
    R["RepoReady từ Git provider"] --> J{"Đủ tất cả điều kiện?"}
    B["BuildApproved từ CI/policy"] --> J
    N["NamespaceReady từ controller"] --> J
    P["Approval còn hiệu lực"] --> J
    J -->|Chưa| W["Giữ Deploy BLOCKED / WAITING"]
    J -->|Đủ| D["Claim Deploy và kiểm tra lại policy"]
    D --> X["Áp image mong muốn bằng version/ownership"]
~~~

Một sự kiện `RepoReady` đến trước `NamespaceReady` không phải lỗi: chúng đại diện hai dependency độc lập. Điều quan trọng là **Deploy không chạy trước khi toàn bộ điều kiện được commit thành công**. Chuyển bước `BLOCKED → READY` phải được làm bằng transaction/conditional update để hai callback song song không mở khóa hai lần.

Nếu một sự kiện có phụ thuộc về mặt nhân quả vào sự kiện khác (ví dụ `BuildStarted` cần repo ID), cần giữ correlation và kiểm tra precondition. Đừng suy đoán nhân quả từ timestamp tường, vì thời gian máy có thể lệch và network có thể trì hoãn message.

## 15. Concurrency và việc ghi đè phiên bản deploy mới bằng kết quả cũ

Hai developer có thể yêu cầu deploy image `A` và `B` gần nhau trên cùng `orders-api/dev`. Job cũ `A` đôi khi hoàn tất sau job mới `B`:

~~~text
09:00  operation op-A muốn image A; bắt đầu rollout
09:01  operation op-B muốn image B; policy cho phép cập nhật desired state
09:02  op-B xác nhận image B đã Ready
09:03  callback op-A báo image A đã rollout xong
~~~

Nếu callback op-A được dùng để ghi “current image=A”, portal và service catalog sẽ bị lùi trạng thái. Nếu worker op-A tiếp tục patch Deployment sau khi B đã trở thành desired state, thậm chí hạ tầng cũng có thể bị ghi đè.

Cần **kiểm soát thay đổi cùng tài nguyên**:

1. Ghi `desiredGeneration`/resource version mỗi khi yêu cầu mới thay đổi desired state.
2. Khi worker gửi side effect, phải gắn với generation hoặc kiểm tra compare-and-set/field ownership phù hợp.
3. Callback ghi nhận **thế hệ mà nó đã quan sát**; không tự tuyên bố thế hệ hiện hành đã Ready.
4. Controller/reconciler so sánh desired và observed; nếu A đã hoàn thành muộn nhưng desired là B, nó phải hội tụ lại B theo chính sách.
5. Nếu platform chọn **serialize deploy theo environment**, cần queue/key lock, stale lease handling và quy tắc hủy/đè job rõ ràng.

Ví dụ condition:

~~~yaml
spec:
  image: "registry.example.internal/orders@sha256:<digest-B>"
status:
  observedGeneration: 12
  observedImage: "registry.example.internal/orders@sha256:<digest-B>"
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 12
~~~

Đây là dữ liệu minh họa kiểu Kubernetes CRD. `Ready=True` của generation 11 không đủ để báo generation 12 đã thành công. Với Kubernetes Deployment gốc, cần hiểu chính xác `observedGeneration` và các condition của resource đang dùng; không giả định tất cả CRD triển khai status giống nhau.

## 16. Kết quả trùng nhưng chứa dữ liệu khác: dấu hiệu bất thường

Hai callback có **cùng `eventId`** nhưng payload khác nhau là tín hiệu vi phạm contract hoặc khả năng giả mạo/cấu hình sai. Một inbox chỉ dựa vào unique ID có thể bỏ qua callback thứ hai, nhưng nên theo dõi **payload digest/nguồn** để phát hiện bất thường.

Tương tự, hai callback cho cùng `providerRequestId/attemptId` nhưng một báo `SUCCEEDED`, một báo `FAILED` không thể giải quyết bằng “ai đến sau thắng”.

| Trường hợp | Hành động an toàn |
| --- | --- |
| Cùng event ID, cùng payload | ACK duplicate, không áp lại |
| Cùng event ID, payload khác | Ghi metric/audit và báo contract violation; không áp mù |
| Hai event khác ID báo cùng trạng thái cho cùng attempt | Semantic dedup và state transition có điều kiện |
| `FAILED` đến sau `SUCCEEDED` trong cùng attempt | Không hạ terminal state; kiểm tra provider và lý do mâu thuẫn |
| `SUCCEEDED` đến sau terminal failure do timeout | Ghi evidence, đối soát side effect; xác định quy trình sửa trạng thái/cleanup |
| Callback của generation cũ khi resource đã có generation mới | Không sửa desired hiện hành; reconcile observed/desired |
| Callback không ánh xạ được provider request | Từ chối/quarantine và cảnh báo nếu cần; không tự đoán operation |
| Event lặp xuất hiện ngoài cửa sổ retention | Dựa vào version/business idempotency, hoặc quy trình replay được kiểm soát |

Với hệ thống quản trị tài nguyên, “callback đến muộn” đôi khi là tín hiệu chính xác rằng tài nguyên đã được cấp phát và cần được đưa vào inventory/tính phí/cleanup, dù operation cũ đã đóng. Bỏ qua hoàn toàn có thể tạo **tài nguyên mồ côi** và chi phí không được phát hiện.

## 17. Quy trình phản ứng khi gặp gap hoặc kết quả mâu thuẫn

Nền tảng cần đường xử lý có giới hạn khi consumer không thể tự xác định trạng thái.

~~~mermaid
flowchart TD
    E["Event bị gap hoặc mâu thuẫn"] --> V["Xác thực nguồn, tenant, correlation"]
    V --> I{"Có thể đọc nguồn chân lý?"}
    I -->|Có| R["Lấy snapshot/observed state + version"]
    R --> C{"Có thể khẳng định chuyển trạng thái?"}
    C -->|Có| A["Áp bằng conditional update + audit"]
    C -->|Không| H["Lưu trạng thái cần đối soát"]
    I -->|Không| H
    H --> B{"Đã hết deadline/giới hạn?"}
    B -->|Chưa| W["Backoff, chờ event hoặc truy vấn lại"]
    B -->|Rồi| O["NEEDS_PLATFORM_ACTION / quarantine"]
    W --> V
~~~

Các lưu ý:

- **Gap** nên có `firstSeenAt`, `lastExpectedSequence`, `highestObservedSequence`, số event đang giữ và deadline.
- **Quarantine/DLQ** không phải nơi bỏ mặc; cần owner, runbook, retention và quy trình re-drive.
- Không replay event nguy hiểm (cấp DB, xóa resource) như lệnh mới khi chưa xác minh idempotency.
- Sau khi sửa code/schema/permission, re-drive phải xét **policy hiện tại**, version, tenant và kết quả side effect đã xảy ra.
- Nếu provider bị lỗi kéo dài, hạn chế polling và đặt backoff/jitter để không gây retry storm.

## 18. Trải nghiệm developer: trạng thái không được nhảy lùi khó hiểu

Người dùng không nên phải hiểu internals của broker. Portal/CLI có thể đưa ra hợp đồng operation thống nhất:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-api-20261201
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_billing_41
Content-Type: application/json

{"operationId":"op_billing_41","status":"RUNNING"}
~~~

Một lần gửi lại cùng idempotency key và **cùng nội dung** trong phạm vi đã định nên trả về cùng operation; cùng key nhưng payload khác cần báo conflict thay vì âm thầm đổi intent. Khi đọc operation, API phải kiểm tra quyền theo tenant/team và từng tài nguyên, không coi ID khó đoán là đủ bảo vệ.

Ví dụ trạng thái sau khi nhận callback cũ:

~~~json
{
  "operationId": "op_billing_41",
  "status": "RUNNING",
  "phase": "Waiting for approved deployment",
  "currentStep": "deploy",
  "currentAttempt": "attempt_2",
  "lastProcessedResult": {
    "code": "STALE_RESULT_RECONCILED",
    "message": "Kết quả của một lần thực thi trước đã được kiểm tra; tiến trình hiện tại tiếp tục.",
    "actionRequired": false
  },
  "links": {
    "self": "/v1/operations/op_billing_41"
  }
}
~~~

Đây là schema minh họa; không nhất thiết hiển thị thông tin kỹ thuật về attempt cho mọi người dùng. Điều quan trọng là trạng thái đã `SUCCEEDED` không bị tụt lại thành `RUNNING` vì message cũ, và kết quả hạ tầng được đối soát đúng phiên bản. Lịch sử chi tiết có thể hiện trong mục **Activity/Audit** với quyền xem phù hợp.

### Ngữ nghĩa trạng thái công khai

| Trạng thái | Ý nghĩa đối với developer |
| --- | --- |
| `QUEUED` | Yêu cầu đã được ghi bền vững, đang đợi worker |
| `RUNNING` | Đang thực thi bước hợp lệ |
| `VERIFYING` | Đang xác minh tác động bên ngoài hoặc kết quả không chắc chắn |
| `WAITING_EXTERNAL` | Chờ provider/approval/ready condition; worker không cần chiếm slot |
| `RETRY_WAIT` | Có lỗi tạm thời; nền tảng đã lên lịch thử lại |
| `NEEDS_PLATFORM_ACTION` | Có mâu thuẫn/gap kéo dài hoặc cần vận hành điều tra |
| `SUCCEEDED` | Kết quả đã được xác minh cho version/intent của operation |
| `FAILED` | Operation kết thúc với lý do có thể giải thích |

Đừng đồng nhất `message processed` với `resource ready`. Một callback `ProvisionSucceeded` có thể chỉ nghĩa provider đã chấp nhận yêu cầu; cần xác định điều kiện `Ready` nếu portal hứa tài nguyên có thể sử dụng.

## 19. Logging, metrics và cảnh báo

Để đánh giá khả năng xử lý duplicate/out-of-order, cần đo không chỉ tỷ lệ job thành công mà cả chất lượng luồng sự kiện.

| Metric | Ý nghĩa | Khi tăng cần xem gì? |
| --- | --- | --- |
| `events_consumed_total{source,type}` | Lượng event theo nguồn | Thay đổi lưu lượng |
| `event_duplicates_ignored_total{consumer,source}` | Sự kiện trùng đã được chặn | Ack thất lạc, relay publish lại, webhook retry |
| `event_sequence_gaps_total{source,type}` | Khoảng trống thứ tự được phát hiện | Mất event, partitioning, producer cấp seq sai |
| `event_gap_age_seconds` | Thời gian chờ event thiếu | Consumer kẹt vì gap vĩnh viễn |
| `stale_results_total{operation_type}` | Callback của attempt/version cũ | Retry timeout, race, provider chậm |
| `conflicting_results_total{source}` | Kết quả mâu thuẫn cho cùng request | Provider contract, corruption hoặc bug |
| `inbox_transaction_failures_total` | Ghi sự kiện và state thất bại | DB availability, locking, schema |
| `outbox_publish_lag_seconds` | Độ trễ publish từ outbox | Relay/broker nghẽn |
| `reconciliation_required_jobs` | Job cần đối soát side effect | Chi phí rủi ro tài nguyên mồ côi |
| `time_to_service_ready_seconds` | Thời gian developer nhận dịch vụ dùng được | Tác động cuối tới trải nghiệm |

Nhãn metric nên có cardinality thấp (`source`, `operation_type`, `error_code`). Không gắn `eventId`, `jobId` hoặc user ID thành labels metric. Các ID đó phù hợp trong log/trace có quyền đọc được kiểm soát.

Log/trace hữu ích nên bao gồm `correlationId`, `source`, `eventId`, `operationId`, `stepKey`, `attemptId`, `aggregateVersion`, `consumerDecision` (`APPLIED`, `DUPLICATE`, `STALE`, `GAP`, `QUARANTINED`), `resourceRef` và thời điểm commit. Tuyệt đối không ghi token, raw secret hoặc payload có dữ liệu nhạy cảm.

**Một chỉ số sản phẩm quan trọng:** số operation mà developer phải chạy lại thủ công chỉ vì portal báo trạng thái sai hoặc job bị kẹt bởi duplicate/gap. Giảm chỉ số này có thể quan trọng hơn tối ưu vài mili giây latency của broker.

## 20. Kiểm thử theo điểm lỗi và thứ tự giao event

Một test “gửi một event và kiểm tra handler trả success” không thể chứng minh kiến trúc đã chịu được giao lặp hoặc race. Cần kiểm thử trên trạng thái bền vững và tác động bên ngoài.

| Kịch bản | Điều phải đúng |
| --- | --- |
| Broker giao `StepReady` cùng event ID hai lần | Một transition hợp lệ; inbox/claim chặn duplicate |
| Worker commit state rồi chết trước ACK | Giao lại không làm lặp side effect hoặc hạ trạng thái |
| Relay publish outbox event hai lần | Consumer dedup và downstream đúng |
| Hai event khác ID cùng báo `StepSucceeded` cho một attempt | Chỉ một completion có hiệu lực; ghi nhận callback dư |
| `BuildSucceeded(seq=12)` tới trước `BuildStarted(seq=11)` | Không hạ state từ success về running |
| Sequence `12` tới trước `11` với delta bắt buộc | Buffer có hạn, lấy lại event thiếu; không tự skip |
| Hai nguồn có cùng sequence `7` | Không coi là một stream nếu không có global sequencer |
| Callback attempt 1 đến sau attempt 2 | Không thay state attempt 2; đối soát side effect |
| Worker cũ hết lease gửi kết quả | Fencing ngăn ghi DB stale |
| Callback cùng event ID nhưng payload khác | Báo conflict, audit và không áp mù |
| Callback giả mạo hoặc không khớp provider request | Không cập nhật job; chặn theo policy ingress |
| Callback đã ghi inbox nhưng process chết trước bước xử lý tiếp | State machine inbox/transaction cho phép phục hồi |
| Hai event hoàn thành dependency cùng lúc | Successor được mở khóa tối đa một lần |
| Deploy B Ready trước callback deploy A | Desired image B không bị lùi về A |
| Timeout tạo database nhưng provider đã tạo | Không tạo database thứ hai; lookup owner/resource |
| Event đến lại sau khi inbox retention hết | Version/business idempotency hoặc replay policy vẫn bảo vệ |
| Re-drive DLQ sau khi quyền bị thu hồi | Recheck policy, không tự ý thực thi |
| Event có `schemaVersion` không hỗ trợ | Quarantine hoặc xử lý tương thích, không âm thầm giải mã sai |
| Tenant A gửi callback nhắm operation B | Không vượt được correlation/tenant authorization |
| Broker mất message nhưng resource desired đã lưu | Reconciliation/resync khôi phục tiến trình |

### Bài tập tình huống

**Bài tập 1: Giao lại sau ACK thất lạc.** Worker nhận `CreateRepository` và tạo được `billing-api`, sau đó ghi `SUCCEEDED` vào DB nhưng chưa kịp ACK. Broker gửi lại message. Cần kiểm soát gì?  
**Gợi ý:** Inbox/claim phát hiện event/step đã xử lý; business key và `ensure_repository` ngăn tạo repo mới. ACK lại sau khi xác nhận trạng thái bền vững.

**Bài tập 2: Event đến sai thứ tự.** Consumer xử lý `BuildSucceeded(seq=12)` trước `BuildStarted(seq=11)`. Hãy nêu hai mô hình có thể chấp nhận.  
**Gợi ý:** Nếu snapshot có version đáng tin, chỉ áp mới hơn và bỏ qua seq11. Nếu event là delta phải xử lý đủ, giữ seq12, truy xuất seq11 rồi xử lý đúng thứ tự; cả hai đều cần giới hạn gap.

**Bài tập 3: Callback muộn sau retry.** Callback báo database từ attempt1 thành công trong khi attempt2 đã claim. Có được đánh dấu attempt2 thành công?  
**Gợi ý:** Không chỉ dựa vào callback attempt1. Đối soát tài nguyên và owner; attempt2 chỉ hoàn tất qua điều kiện thành công và fencing của chính attempt2, bảo đảm không tạo trùng.

**Bài tập 4: Hai deploy khác thế hệ.** Operation A chọn image A, B chọn image B. B hoàn tất trước; sau đó kết quả của A tới. Làm thế nào tránh rollback ngoài ý định?  
**Gợi ý:** Ghi desired generation/version, callback thuộc version nào phải được kiểm tra; controller/reconciler duy trì B, callback A chỉ là historical result/audit.

**Bài tập 5: Inbox bị xóa để “làm sạch” rồi replay.** Một provider gửi lại callback cũ sau thời gian retention. Điều gì có thể xảy ra?  
**Gợi ý:** Event có thể được coi là mới. Cần retention phù hợp, phiên bản trạng thái, business idempotency và cách replay có kiểm soát, đặc biệt với tác động ghi.

## 21. Checklist áp dụng trong IDP

1. **Phân loại thông điệp:** command, fact, snapshot, delta, desired state hay callback; mỗi loại có semantics riêng.
2. **Định nghĩa các khóa:** event ID, operation ID, step, attempt, business key, aggregate/version và correlation; không dùng một ID cho mọi mục đích.
3. **Chấp nhận giao lặp:** thiết kế inbox và claim có điều kiện; ACK sau khi state được commit.
4. **Bảo vệ side effect:** stable operation key, ràng buộc unique, idempotent activity hoặc đối soát provider.
5. **Giới hạn thứ tự cần thiết:** xác định aggregate và nguồn cấp sequence; không giả định timestamp tạo total order.
6. **Xử lý gap có deadline:** buffer có hạn, lấy event thiếu/snapshot và có đường escalation khi không khôi phục được.
7. **Chống callback cũ:** correlation theo provider request/attempt, fencing và kiểm soát state transition.
8. **Chống kết quả mâu thuẫn:** giữ audit/evidence, không “last event wins” với dữ liệu không có version đáng tin.
9. **Bảo mật ingress:** xác thực webhook/signature, tenant authorization, schema validation, replay window, hạn chế dữ liệu nhạy cảm.
10. **Outbox cho event tiếp theo:** state transition và ý định phát message có cùng ranh giới commit.
11. **Reconciliation theo desired state:** bảo vệ tài nguyên sống lâu khi event mất, đến sai thứ tự hoặc provider hồi đáp muộn.
12. **Khôi phục và re-drive:** xác định retention của inbox/outbox, DLQ owner và policy check khi phát lại.
13. **UX rõ ràng:** portal thể hiện operation/version thực tế, không nhảy lùi vì message cũ, cung cấp trạng thái `VERIFYING` khi cần.
14. **Quan sát và kiểm thử:** đo duplicate, gap, stale results, conflicting results, thời gian hội tụ; thử restart/race/callback muộn.

## Ghi nhớ

**Queue và webhook vận chuyển tín hiệu; job store, workflow state và desired state quyết định ý nghĩa của tín hiệu đó.** IDP đáng tin cậy không dựa vào giả định mọi event đến một lần, đúng thứ tự, đúng lúc. Nó dùng inbox để chặn giao lặp, idempotency và định danh tài nguyên để bảo vệ side effect, version/sequence để kiểm soát thứ tự, attempt/fencing để không nhận kết quả lỗi thời, và reconciliation để xử lý những tác động đã xảy ra bên ngoài. Nhờ đó, các lộ trình self-service vẫn giữ được **trạng thái chính xác, giới hạn quyền, khả năng phục hồi và trải nghiệm dự đoán được** cho developer dù hạ tầng có retry, delay hoặc replay message.
