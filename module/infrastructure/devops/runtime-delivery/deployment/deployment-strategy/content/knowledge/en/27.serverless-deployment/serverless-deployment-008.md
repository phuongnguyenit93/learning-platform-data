# Quay lui điểm gọi và kiểm tra sự kiện đã giao cho phiên bản mới

## 1. Vì sao rollback serverless phải kiểm tra cả điểm gọi lẫn sự kiện?

Trong serverless, một function có thể được gọi từ API Gateway, HTTP endpoint, queue, event bus, object storage, stream hoặc workflow. Nhiều nền tảng cho phép tạo phiên bản bất biến rồi dùng alias, revision, traffic rule hoặc endpoint để chọn phiên bản nhận request.

Khi bản phát hành mới gặp lỗi, thao tác rollback thường là chuyển điểm gọi về phiên bản trước. Ví dụ:

- Alias `orders-live` đang trỏ tới Lambda version 42; chuyển alias về version 41.
- Cloud Run service đang chia traffic 90% cho revision mới và 10% cho revision cũ; chuyển traffic về revision cũ.
- API route hoặc event subscription đang trỏ vào endpoint candidate; cập nhật về endpoint stable.

Thao tác này điều khiển các lần gọi tiếp theo theo cơ chế định tuyến của nền tảng. Nó không thể tự thu hồi một sự kiện đã được giao, một invocation đã bắt đầu, một message đã được consumer xác nhận hoặc một side effect đã ghi vào hệ thống bên ngoài.

Ví dụ: phiên bản mới nhận một sự kiện `OrderPaid`, gửi yêu cầu tạo shipment rồi trả lỗi trước khi ghi trạng thái hoàn tất. Sau đó alias được rollback về phiên bản cũ. Shipment đã được tạo vẫn tồn tại; queue có thể giao lại sự kiện và phiên bản cũ có thể tạo shipment lần thứ hai nếu thiếu idempotency.

Vì vậy, rollback serverless cần hai luồng kiểm tra song song:

1. **Invocation routing:** request hoặc event mới sẽ được gửi tới function version/revision nào sau rollback?
2. **Event disposition:** sự kiện đã được nhận, xếp hàng, dispatch, xử lý, retry hoặc hoàn tất bởi phiên bản mới đang ở trạng thái nào?

Không được xem việc đổi alias hoặc traffic weight thành bằng chứng rằng mọi sự kiện đã quay về trạng thái trước deployment.

## 2. Phân biệt version, alias, revision và điểm gọi

| Thành phần | Ý nghĩa | Vai trò khi rollback |
| --- | --- | --- |
| Function version | Bản function đã publish, thường bất biến | Là đích thực thi cụ thể |
| Alias | Tên ổn định trỏ tới một version hoặc cấu hình routing | Có thể đổi đích để chuyển các lần gọi qua alias |
| Service revision | Bản triển khai bất biến của service serverless | Là phiên bản có thể nhận traffic |
| Traffic rule | Tỷ lệ hoặc điều kiện route tới từng revision | Điều khiển traffic giữa stable/candidate |
| Trigger binding | Cấu hình nguồn sự kiện gọi function/service | Quyết định event source gọi endpoint/ARN nào |
| Event source mapping | Cầu nối poll/consume stream hoặc queue rồi gọi function | Điều khiển cách event được lấy và chuyển tới function |
| Invocation | Một lần thực thi function | Có thể đang chạy, thành công, lỗi hoặc timeout |
| Event/message | Dữ liệu sự kiện được gửi tới consumer | Có thể đang chờ, đang xử lý, đã xử lý hoặc được retry |

**Version và revision** nên được xem là artifact triển khai. **Alias và traffic rule** là điểm điều khiển định tuyến có thể thay đổi. **Trigger binding** là liên kết giữa event source và điểm gọi; nó có thể trỏ vào alias, service URL, revision URL hoặc function ARN cụ thể.

Trước khi rollback, phải lập bản đồ mọi điểm gọi. Nếu API dùng alias nhưng SQS event source mapping gọi version ARN trực tiếp, đổi alias chỉ khôi phục API traffic mà không đổi đích của consumer đó.

## 3. Event lifecycle: sự kiện đã đi tới đâu?

Một sự kiện bất đồng bộ thường đi qua nhiều trạng thái. Tên trạng thái cụ thể phụ thuộc queue, stream, event bus và provider, nhưng cần phân loại tối thiểu:

| Trạng thái | Ý nghĩa | Điều cần làm khi rollback |
| --- | --- | --- |
| Produced | Producer đã tạo event | Xác định event ID, schema và thời điểm |
| Accepted | Nền tảng đã nhận event | Xác nhận nguồn lưu trữ và delivery contract |
| Queued/Buffered | Event đang chờ trong queue/buffer | Xác định consumer/target sẽ nhận khi dispatch |
| Dispatched | Event đã được giao tới endpoint/function | Ghi nhận target version và delivery attempt |
| In-flight | Invocation đang chạy | Theo dõi completion/timeout; không mặc định đã hủy |
| Succeeded | Handler báo hoàn tất theo contract | Xác minh side effect và business state |
| Failed | Invocation lỗi hoặc timeout | Kiểm tra retry policy, visibility timeout và retry count |
| Retried | Event được giao lại | Dùng idempotency để tránh side effect trùng |
| Dead-lettered | Event đã vào DLQ/failure destination | Giữ nguyên để phân tích; không tự động xóa |
| Replayed | Event được phát lại có chủ đích | Kiểm soát cohort, thứ tự và idempotency |

~~~mermaid
flowchart TD
    P[Producer tạo event] --> Q[Queue / stream / event bus]
    Q --> D[Dispatch tới trigger target]
    D --> V[Function version mới]
    V --> R{Invocation result}
    R -->|Success| S[Event được xác nhận]
    R -->|Error / timeout| T[Retry theo delivery policy]
    T --> D
    T -->|Hết retry / hết tuổi thọ| DLQ[DLQ / failure destination]
    V --> FX[Side effect: DB / payment / email]
    S --> AUD[Event audit và đối soát]
    DLQ --> AUD
    FX --> AUD
~~~

Rollback invocation target không làm mũi tên trong sơ đồ quay ngược. Những event đã được dispatch tới version mới vẫn có thể đang chạy hoặc đã tạo side effect.

## 4. Lập bản đồ tất cả invocation points trước khi rollback

Một service serverless có thể có nhiều đường gọi cùng lúc:

- HTTP/API Gateway hoặc load balancer.
- Queue trigger như SQS, Pub/Sub, Service Bus.
- Stream trigger như Kinesis, DynamoDB Streams, Event Hubs.
- Event bus hoặc event routing như EventBridge, Eventarc.
- Object storage notification.
- Scheduled trigger hoặc cron.
- Workflow/orchestrator gọi function.
- Service khác gọi trực tiếp function ARN, revision URL hoặc endpoint.
- Operator hoặc công cụ vận hành gọi thủ công.

Lập inventory:

| Source | Trigger/Integration | Target hiện tại | Cần xác minh |
| --- | --- | --- | --- |
| Public API | API route | Alias/service URL | Route có trỏ qua stable pointer không? |
| Orders queue | Event source mapping/subscription | Alias, ARN hoặc URL | Message đang chờ sẽ resolve target lúc nào? |
| Event bus | Rule/target | Function/service endpoint | Có retry, archive hoặc DLQ không? |
| Workflow | Task definition | Alias/version/URL | Execution đang chạy giữ target nào? |
| Schedule | Timer trigger | Function endpoint | Lần chạy tiếp theo gọi target nào? |
| Manual invocation | CLI/SDK/operator | Có thể là version cụ thể | Có caller bypass alias không? |

Tìm cả direct version ARN/revision URL. Một alias rollback không ảnh hưởng caller bỏ qua alias và gọi version cố định. Tương tự, service traffic split không nhất thiết điều khiển request đi thẳng tới URL riêng của một revision.

## 5. Xác định phạm vi rollback

Không phải lúc nào cũng cần rollback toàn bộ event processing. Phân loại lỗi:

| Triệu chứng | Hướng xử lý thường gặp |
| --- | --- |
| HTTP request mới lỗi do code mới | Chuyển API alias/traffic về stable |
| Event mới được dispatch tới candidate và xử lý sai | Dừng promotion, đổi trigger target, đối soát event/side effect |
| Queue backlog tăng nhưng candidate chưa xử lý event | Đổi target theo binding semantics, kiểm soát tốc độ drain |
| Candidate đang xử lý event dài | Theo dõi in-flight, chờ hoàn tất hoặc xử lý theo cancellation contract |
| Event lỗi lặp và bị retry | Kiểm tra retry budget, idempotency và DLQ |
| Event đã hoàn tất nhưng business state sai | Chạy compensation/reconciliation; đổi alias không hoàn tác side effect |
| Schema event không tương thích | Giữ event, chuyển consumer tương thích hoặc transform/replay có kiểm soát |
| Chỉ một tenant/route bị ảnh hưởng | Cân nhắc cô lập cohort hoặc tắt feature thay vì đổi mọi target |

Xác định blast radius theo function version, event type, tenant, region, queue partition và thời gian phát hành. Ghi rõ rollback áp dụng cho request mới, event mới, event tồn đọng hay cả ba.

## 6. Quy trình rollback an toàn

Một trình tự tổng quát:

1. **Freeze promotion:** dừng tăng traffic và không phát hành tiếp candidate.
2. **Capture evidence:** lưu release ID, version, alias/traffic config, event source config, logs và metrics.
3. **Inventory triggers:** xác định mọi invocation point và target thực tế.
4. **Stop new candidate deliveries:** chuyển alias/route/trigger về stable hoặc tạm dừng consumer theo policy.
5. **Handle in-flight:** theo dõi invocation đang chạy, timeout và batch đang xử lý.
6. **Classify events:** phân loại queued, dispatched, succeeded, failed, retried và DLQ.
7. **Verify side effects:** đối soát database, payment, email, shipment và external API.
8. **Resume stable processing:** cho stable consumer nhận event theo tốc độ kiểm soát.
9. **Replay or compensate:** chỉ replay event đã chọn hoặc tạo compensation cho side effect sai.
10. **Observe and close:** theo dõi backlog, duplicate, error, business KPI và ghi audit.

~~~mermaid
flowchart TD
    A[Phát hiện lỗi candidate] --> B[Freeze promotion]
    B --> C[Inventory API, queue, stream, event bus, workflow]
    C --> D[Capture routing and event evidence]
    D --> E[Restore stable invocation pointers]
    E --> F[Inspect in-flight and queued events]
    F --> G[Reconcile completed side effects]
    G --> H{Có event cần xử lý lại?}
    H -->|Không| I[Resume stable delivery]
    H -->|Có| J[Replay có kiểm soát hoặc compensation]
    J --> I
    I --> K[Verify SLO, backlog, duplicates, business state]
    K --> L[Close incident and audit]
~~~

Thứ tự cụ thể phụ thuộc provider và nguồn sự kiện. Với một số queue, pause trigger có thể làm backlog tăng nhưng giữ message an toàn; với stream, cần giữ offset/checkpoint và retention; với HTTP push, cần kiểm soát retry của producer. Không xóa queue hoặc reset offset chỉ để giảm backlog.

## 7. Rollback alias hoặc traffic pointer

### 7.1. Dùng alias làm stable invocation contract

Caller nên gọi một alias ổn định thay vì pin trực tiếp version trong code của caller. Alias giúp thay đổi version đích mà không cần sửa mọi producer. Tuy nhiên, tất cả caller phải thực sự sử dụng alias đó.

Ví dụ minh họa:

~~~text
orders-live -> version 42  (candidate hiện tại)
orders-prev -> version 41  (rollback target)

Rollback:
orders-live -> version 41
~~~

Lưu trước/sau của alias, version number, routing weights, timestamp và actor. Kiểm tra alias đã trỏ đúng version sau khi cập nhật; không chỉ tin lệnh update trả về thành công.

### 7.2. Weighted routing

Nếu alias/service đang chia traffic:

| Trạng thái | Stable | Candidate |
| --- | ---: | ---: |
| Canary ban đầu | 95% | 5% |
| Mở rộng | 50% | 50% |
| Candidate lỗi | 100% | 0% |

Traffic weight không đồng nghĩa số invocation chính xác theo phần trăm trong cửa sổ ngắn. Cache, connection reuse, sampling, concurrency và provider-specific routing có thể làm tỷ lệ quan sát khác kỳ vọng. Đo traffic thực theo version.

### 7.3. Kiểm tra caller bypass alias

Tìm trong:

- API integration configuration.
- Event source mapping/subscription target.
- Environment variables và service discovery.
- Workflow definitions.
- IaC/CloudFormation/Terraform/ARM manifests.
- CI/CD variables và operational scripts.

Nếu có direct version ARN hoặc revision URL, quyết định rõ có cần cập nhật nó không. Đừng giả định rollback alias đã bao phủ toàn bộ hệ thống.

## 8. Sự kiện đã xếp hàng hoặc đang in-flight

### 8.1. Event đang queued

Event chưa được consumer nhận có thể được route theo target hiện tại khi dispatch, hoặc có thể gắn với một target cụ thể tùy integration. Cần kiểm tra semantics của provider và cấu hình nguồn:

- Queue subscription gọi service URL nào?
- Event source mapping gọi function name, alias ARN hay version ARN?
- Trigger có cache target hoặc giữ endpoint riêng không?
- Event được resolve target lúc publish, lúc poll hay lúc invocation?

Không suy đoán từ tên alias. Xác nhận bằng cấu hình và thử nghiệm có kiểm soát trong môi trường test.

### 8.2. Event đã dispatched

Event đã giao tới function mới có thể đã được nhận vào runtime hoặc queue nội bộ của nền tảng. Chuyển alias không nhất thiết chuyển invocation đó sang version cũ. Ghi nhận request/event ID, version thực thi, attempt, start time và completion status.

Nếu invocation chưa hoàn tất:

- Theo dõi thời gian còn lại và timeout.
- Xác định có cancellation API/contract hay không.
- Tránh terminate runtime nếu side effect có thể đã xảy ra một phần.
- Nếu phải dừng, thiết kế handler để thao tác có thể retry an toàn.

### 8.3. Event đã hoàn tất

Nếu function báo success, không tự động replay chỉ vì release bị rollback. Trước tiên kiểm tra business state và side effect. Event có thể đã tạo order, charge payment, gửi email hoặc cập nhật một hệ thống khác.

Nếu kết quả sai, dùng compensation/reconciliation có kiểm soát. Nếu kết quả đúng, giữ event là completed và không giao lại.

### 8.4. Event đang retry hoặc nằm trong DLQ

Giữ nguyên metadata retry và DLQ. Trước khi redrive, phân loại:

- Event lỗi do bug candidate hay do dependency?
- Event có thể xử lý bởi stable version không?
- Payload có schema mà stable hiểu được không?
- Side effect có thể đã thực hiện một phần không?
- Retry có gây duplicate hoặc đảo thứ tự không?

DLQ là vùng cách ly để điều tra và xử lý, không phải nơi lưu tạm để xóa khi rollback.

## 9. Idempotency và duplicate delivery

Nhiều hệ thống event-driven cung cấp at-least-once delivery. Một event có thể được giao nhiều lần do timeout, mất acknowledgement, retry hoặc consumer crash sau khi side effect đã thành công nhưng trước khi ack.

Handler nên idempotent:

1. Producer tạo event ID ổn định, duy nhất cho business event.
2. Consumer lưu idempotency key cùng kết quả xử lý trong transaction phù hợp.
3. Trước side effect, kiểm tra event đã hoàn tất hay chưa.
4. Ghi trạng thái xử lý và side effect bằng transaction/outbox hoặc cơ chế nhất quán tương đương.
5. Retry cùng event ID không tạo side effect thứ hai.

Ví dụ:

~~~text
eventId = order-paid:ORD-1042
idempotencyKey = payment-shipment:ORD-1042

if key already completed:
    return previous result
else:
    create shipment
    persist result and idempotency key
~~~

Ví dụ pseudo-code chỉ minh họa logic. Trong thực tế, kiểm tra key và ghi side effect phải tránh race condition; nếu side effect nằm ở external API, truyền idempotency key tới API đó khi được hỗ trợ.

Idempotency không thay thế event ordering, transaction design hoặc reconciliation. Với hai version cùng chạy, cả hai phải dùng chung namespace/key semantics để cùng nhận ra một event đã được xử lý.

## 10. Event schema compatibility trong rollback window

Một event do candidate phát ra có thể được stable consumer nhận sau rollback. Vì vậy, schema của producer và consumer phải tương thích qua khoảng thời gian coexistence.

### 10.1. Expand-contract cho event contract

Một quy trình an toàn:

1. Mở rộng schema theo hướng additive: thêm field optional hoặc event type mới có version rõ.
2. Deploy consumer có thể đọc cả payload cũ và mới.
3. Deploy producer bắt đầu phát payload mới.
4. Theo dõi consumer lag và lỗi parse.
5. Chỉ loại bỏ field cũ sau khi mọi consumer cũ đã nâng cấp và retention/replay window đã qua.

Không đổi ý nghĩa một field đang dùng mà vẫn giữ cùng schema version. Field có cùng tên nhưng semantics khác có thể gây lỗi âm thầm.

### 10.2. Ghi schema version và event type

~~~json
{
  "eventId": "evt-01J...",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T10:15:00Z",
  "producer": {
    "service": "orders",
    "releaseId": "orders-2.8.0"
  },
  "data": {
    "orderId": "ORD-1042",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

Event metadata nên cho biết event type/schema version và producer release. Không đưa dữ liệu cá nhân hoặc secret vào metadata nếu không cần.

### 10.3. Consumer compatibility matrix

| Producer | Consumer cũ | Consumer mới | Quyết định |
| --- | --- | --- | --- |
| Payload v1 | Đọc được | Đọc được | Có thể coexist |
| Payload v2 additive | Đọc được nếu bỏ qua field mới | Đọc được | Thường an toàn nếu contract cho phép |
| Payload v2 breaking | Có thể lỗi hoặc đọc sai | Đọc được | Không phát khi stable consumer còn cần đọc |
| Event type mới | Consumer cũ có thể bỏ qua hoặc fail | Consumer mới xử lý | Cần routing/filter policy rõ |

Kiểm thử backward/forward compatibility trước khi phát event schema mới. Rollback code không rollback được message đã lưu trong queue hoặc archive.

## 11. Retry, timeout, batch và dead-letter handling

### 11.1. Retry policy

Mỗi nguồn sự kiện có retry semantics khác nhau. Xác minh:

- Số lần retry tối đa.
- Khoảng delay/backoff và jitter.
- Message visibility timeout hoặc ack deadline.
- Maximum event age/retention.
- Batch size và batch window.
- Partial batch failure semantics.
- Concurrency và maximum in-flight.
- DLQ hoặc failure destination.

Khi rollback, không tăng retry vô hạn để cố xử lý bằng stable. Retry quá dày có thể làm dependency quá tải và tạo retry storm.

### 11.2. Batch có thể chứa nhiều event

Một invocation xử lý batch có thể thành công một phần. Nếu handler chỉ báo batch failure chung, toàn bộ batch có thể được giao lại dù một số record đã tạo side effect.

Ưu tiên partial batch response nếu provider hỗ trợ; ghi rõ record nào thành công/thất bại. Dùng idempotency cho từng event, không chỉ cho batch ID.

### 11.3. DLQ và failure destination

Giữ payload/reference, event ID, error type, attempt count, source, target version và timestamp. Giới hạn quyền truy cập và retention theo chính sách dữ liệu.

Trước redrive:

1. Sửa nguyên nhân lỗi.
2. Xác minh consumer version có đọc được schema.
3. Chọn một cohort nhỏ để thử.
4. Kiểm tra idempotency và business state.
5. Theo dõi duplicate, retry và backlog.
6. Mở rộng redrive theo batch có kiểm soát.

## 12. Theo dõi event đã xử lý bởi phiên bản mới

Để rollback có bằng chứng, mỗi event invocation nên có audit fields:

| Field | Mục đích |
| --- | --- |
| eventId | Định danh business event |
| source / subscription | Nguồn phát và trigger |
| functionName / service | Handler được gọi |
| executedVersion / revision | Phiên bản thực thi thực tế |
| releaseId | Lần phát hành |
| invocationId / requestId | Định danh lần chạy |
| attempt | Số lần giao/thử |
| eventTime / receivedAt / startedAt / completedAt | Dòng thời gian |
| outcome | Success, failure, timeout, partial |
| idempotencyKey | Khóa chống side effect trùng |
| sideEffectReference | ID tham chiếu payment/order/shipment |

Không log toàn bộ payload nếu payload chứa PII hoặc secret. Có thể lưu event ID, schema version, hash và pointer tới kho dữ liệu có kiểm soát.

### 12.1. Báo cáo event theo release

Tạo truy vấn/dashboard có thể trả lời:

- Có bao nhiêu event được candidate nhận?
- Bao nhiêu invocation success/failure/timeout?
- Bao nhiêu event đã retry hoặc vào DLQ?
- Bao nhiêu event đã tạo side effect?
- Có event nào chưa xác định được trạng thái?
- Event nào cần replay hoặc compensation?
- Backlog và age của oldest event hiện tại là bao nhiêu?

Phân đoạn theo event type, source, tenant/region nếu phù hợp, release ID và schema version.

### 12.2. Event ledger hoặc processing table

Một processing ledger có thể lưu event ID, handler version, trạng thái, attempt và side effect reference. Ledger giúp đối soát khi alias rollback nhưng không thay thế transaction/idempotency. Cần xác định retention, quyền truy cập và cách xử lý trạng thái chưa rõ khi consumer crash giữa hai bước.

## 13. AWS Lambda: version, alias và event source mapping

### 13.1. Publish version và trỏ alias

Lambda version được publish để đóng băng code/config version theo mô hình của Lambda. Alias là tên có thể thay đổi để trỏ tới version. Caller nên invoke alias ARN khi muốn có một điểm gọi ổn định.

Ví dụ khái niệm:

~~~text
orders:41          immutable published version
orders:42          immutable published version
orders:live        alias -> version 42

Rollback:
orders:live        alias -> version 41
~~~

Khi cập nhật alias, xác minh FunctionVersion và routing configuration sau thay đổi. Lưu alias state trước/sau để có thể audit.

### 13.2. API và asynchronous invocation

API Gateway hoặc SDK caller có thể được cấu hình gọi alias ARN. Kiểm tra mọi integration có dùng alias hay gọi version cụ thể.

Với asynchronous invocation, Lambda có cơ chế queue nội bộ, retry và event age. Một event đã được nhận và gắn với lần thực thi có thể tiếp tục theo semantics của invocation đó dù alias đã đổi. Không giả định event đã accepted sẽ tự chuyển sang version cũ.

### 13.3. Event source mapping

SQS, Kinesis và DynamoDB Streams thường được kết nối qua event source mapping. Xác minh FunctionName/ARN mà mapping sử dụng: function ARN, alias ARN hay version ARN; đồng thời kiểm tra batch size, maximum batching window, retry/record age, bisect batch và partial batch response nếu có.

Nếu mapping gọi alias, việc alias đổi có thể ảnh hưởng các lần invoke tiếp theo theo cơ chế resolve target của Lambda. Event đã được poll, batch đang xử lý hoặc invocation đã bắt đầu cần được theo dõi riêng. Nếu mapping gọi version ARN trực tiếp, đổi alias không đổi target của mapping.

### 13.4. Retry và destinations

Kiểm tra asynchronous invocation retry policy, maximum event age, on-failure destination hoặc DLQ. Với stream/queue mapping, kiểm tra checkpoint/iterator behavior, partial batch failure và source retention. Những thiết lập này khác nhau theo event source; không áp một quy trình redrive giống nhau cho mọi nguồn.

Không xóa event source mapping hoặc purge queue để "hoàn tất rollback". Nếu cần disable mapping để dừng candidate, ghi rõ tác động lên backlog và cách resume.

## 14. Google Cloud Run và các nền tảng function khác

### 14.1. Cloud Run revisions

Cloud Run service tạo revision mới khi cấu hình hoặc image thay đổi. Traffic có thể được chia giữa các revision. Rollback thường là cập nhật traffic allocation để đưa phần lớn hoặc toàn bộ traffic về revision trước.

Kiểm tra:

- Service URL có dùng traffic split hay không.
- Caller có dùng revision-tagged URL trực tiếp không.
- Eventarc/Pub/Sub push target trỏ vào service URL hay revision URL.
- Request đang chạy có được phép hoàn tất không.
- Retry của event source có thể giao lại event nào.

Chuyển traffic allocation không thu hồi request đã gửi tới revision mới. Nếu caller dùng URL gắn trực tiếp một revision, service traffic split có thể không điều khiển caller đó; cần cập nhật target riêng.

### 14.2. Azure Functions và deployment slots

Deployment slot có thể hỗ trợ kiểm thử và swap cấu hình/code, nhưng slot không nên được mặc định xem như alias version của Lambda. Trigger, host ID, storage binding và slot-specific setting có semantics riêng.

Trước swap/rollback, kiểm tra slot nào đang sở hữu event trigger, có consumer chạy đồng thời hay không, host ID có tránh xử lý trùng không, và message nào đã được ack hoặc đang retry. Với trigger queue, cần bảo đảm hai slot không cùng xử lý một workload ngoài ý muốn.

### 14.3. Nguyên tắc chung đa nền tảng

| Câu hỏi | Cần xác minh |
| --- | --- |
| Điểm gọi ổn định là gì? | Alias, service URL, route, slot hay subscription |
| Target được resolve lúc nào? | Khi publish event, dispatch, poll hay invocation |
| Event in-flight có bị ảnh hưởng không? | Timeout, cancellation và completion semantics |
| Retry nằm ở đâu? | Provider queue, event source, SDK hay application |
| Event đã ack có replay được không? | Archive, retention, offset hoặc DLQ |
| Rollback có thay đổi trigger không? | Alias update, traffic rule, subscription target |

Luôn kiểm chứng theo tài liệu và cấu hình đúng phiên bản provider đang dùng. Không giả định hai nền tảng có cùng semantics chỉ vì đều gọi là serverless.

## 15. Replay và compensation: hai việc khác nhau

### 15.1. Replay event

Replay là giao lại một event để consumer xử lý lại. Chỉ replay khi:

- Event thực sự chưa được xử lý thành công hoặc cần rebuild projection.
- Consumer đã sửa lỗi và tương thích schema.
- Idempotency được xác minh.
- Có giới hạn tốc độ và cohort.
- Thứ tự event/partition được bảo toàn nếu nghiệp vụ yêu cầu.

Replay không đồng nghĩa với undo. Nếu event đã tạo shipment hoặc charge payment, replay có thể tạo side effect thứ hai.

### 15.2. Compensation

Compensation là hành động nghiệp vụ mới để bù một side effect đã xảy ra. Ví dụ:

- Hủy shipment đã tạo sai.
- Hoàn tiền một payment bị charge nhầm.
- Phát event OrderCorrected để sửa downstream projection.
- Đảo trạng thái workflow bằng một command có audit.

Compensation phải được thiết kế theo business invariant, quyền phê duyệt và khả năng idempotent. Không sửa trực tiếp database để che lịch sử side effect.

### 15.3. Reconciliation

Reconciliation so sánh trạng thái giữa các hệ thống để tìm event thiếu, trùng hoặc sai. Nó có thể phát hiện:

- Event success nhưng business record chưa tồn tại.
- Business record tồn tại nhưng event ledger đang pending.
- Một event tạo nhiều side effect.
- Payment/shipment reference không khớp.
- Consumer checkpoint vượt qua record chưa xử lý đúng.

Reconciliation là bằng chứng quan trọng trước khi kết luận incident đã được khắc phục.

## 16. Runbook rollback invocation target và kiểm tra event

### Trước khi đổi điểm gọi

1. Ghi incident ID, service, release ID và candidate version/revision.
2. Lưu alias/traffic config và trigger binding hiện tại.
3. Liệt kê API, queue, stream, event bus, schedule và workflow callers.
4. Chụp backlog, oldest event age, in-flight count, retry và DLQ.
5. Xác định stable target và schema compatibility.

### Khi rollback

1. Freeze promotion và dừng candidate traffic tăng thêm.
2. Chuyển alias/traffic pointer về stable theo runbook.
3. Kiểm tra từng trigger có thực sự dùng stable pointer.
4. Nếu cần pause consumer, giữ nguyên queue/stream data và checkpoint.
5. Theo dõi invocation đang chạy và batch chưa hoàn tất.
6. Không replay event đã success trước khi đối soát side effect.

### Sau rollback

1. Đảm bảo event mới được dispatch tới stable target.
2. Phân loại event candidate đã nhận theo trạng thái.
3. Đối soát event success với database và external side effects.
4. Sửa event lỗi/schema trước khi redrive.
5. Replay có chọn lọc, idempotent và rate-limited.
6. Compensation các side effect sai theo quy trình nghiệp vụ.
7. Theo dõi backlog, duplicate, retries, DLQ và business KPI.
8. Lưu audit và kết thúc incident khi event disposition đã rõ.

### Khi chưa xác định được trạng thái event

Giữ event ở trạng thái cách ly/hold nếu hệ thống hỗ trợ, lưu ID và bằng chứng, không xóa hoặc replay hàng loạt. Điều tra idempotency ledger, invocation logs, external references và source checkpoint trước khi quyết định.

## 17. Bài thực hành: rollback orders processor nhưng không xử lý trùng event

**Bối cảnh:** orders processor v2 được phát hành qua alias `orders-live`. API và queue trigger đều gọi processor. Candidate đã xử lý một phần event `OrderPaid`, tạo shipment và sau đó timeout trước khi xác nhận message. On-call cần rollback về v1.

### Phần A – Inventory invocation points

1. Liệt kê API route, queue mapping, schedule và workflow caller.
2. Xác định từng target là alias, version ARN hay URL cụ thể.
3. Ghi candidate/stable release ID và routing config.
4. Chụp backlog, in-flight invocation, retry count và DLQ.

**Kết quả cần ghi:** invocation map và event inventory.

### Phần B – Rollback pointer

1. Freeze promotion.
2. Đổi alias `orders-live` về v1.
3. Xác minh API gọi v1.
4. Kiểm tra queue mapping có gọi alias hay direct version.
5. Nếu cần pause trigger, ghi lại checkpoint/backlog và kế hoạch resume.

**Kết quả cần ghi:** routing before/after và bằng chứng target thực tế.

### Phần C – Đối soát event

1. Tìm event ID đã được candidate nhận.
2. Phân loại queued, in-flight, success, failure, retry và DLQ.
3. Đối chiếu shipment/payment references trong business database.
4. Xác định event nào đã tạo side effect dù invocation timeout.
5. Kiểm tra idempotency key dùng chung giữa v1 và v2.

**Kết quả cần ghi:** event disposition table và side-effect reconciliation.

### Phần D – Resume, replay và compensation

1. Cho stable consumer xử lý event mới theo tốc độ kiểm soát.
2. Chỉ redrive event thất bại sau khi sửa nguyên nhân và kiểm tra schema.
3. Không replay event đã success và có shipment hợp lệ.
4. Tạo compensation cho shipment/payment sai nếu cần.
5. Theo dõi duplicate, backlog, oldest event age và order completion.

**Tiêu chí hoàn thành:** người học rollback đúng invocation points; chứng minh event queued/in-flight/succeeded/failed đã được phân loại; không replay mù; tránh duplicate bằng idempotency; và xác minh business state sau rollback.

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đổi alias | Trigger khác vẫn gọi version cũ/mới trực tiếp | Inventory mọi invocation point |
| Nghĩ alias rollback hủy invocation đang chạy | Side effect vẫn hoàn tất hoặc lỗi giữa chừng | Theo dõi in-flight và completion |
| Replay mọi event của candidate | Tạo order/payment/shipment trùng | Phân loại event và idempotency |
| Xóa queue để dọn backlog | Mất dữ liệu và không thể audit | Giữ event, pause/limit consumer có kiểm soát |
| Reset stream checkpoint tùy tiện | Bỏ sót hoặc xử lý trùng dữ liệu | Theo dõi offset và retention |
| Không kiểm tra schema | Stable consumer không đọc được payload mới | Expand-contract và compatibility test |
| Retry quá nhanh | Retry storm làm dependency quá tải | Backoff, jitter và concurrency limit |
| Bỏ qua partial batch failure | Record thành công bị giao lại | Partial failure response và idempotency per event |
| Không đối soát external side effect | Incident còn tồn tại sau rollback | Ledger, reconciliation và compensation |
| Log toàn bộ payload | Lộ PII/secret | Log ID, version, hash và reference |

## 19. Checklist rollback serverless và event disposition

### Invocation routing

- [ ] Đã xác định stable và candidate version/revision.
- [ ] Đã inventory API, queue, stream, event bus, schedule và workflow.
- [ ] Đã tìm caller dùng direct version ARN hoặc revision URL.
- [ ] Alias/traffic pointer đã được đổi và xác minh sau update.
- [ ] Trigger binding được kiểm tra riêng, không suy luận từ API route.

### Event disposition

- [ ] Đã ghi backlog, oldest event age, in-flight, retry và DLQ.
- [ ] Đã phân loại queued/dispatched/succeeded/failed/retried.
- [ ] Đã xác định event nào được candidate xử lý.
- [ ] Invocation timeout không bị mặc định coi là side effect chưa xảy ra.
- [ ] Event success không bị replay nếu không có lý do.

### Data safety

- [ ] Stable consumer đọc được schema event trong rollback window.
- [ ] Idempotency key ổn định giữa các version.
- [ ] Side effect được đối soát với business database/external system.
- [ ] Replay có chọn lọc, rate limit và giữ thứ tự nếu cần.
- [ ] Compensation có approval, audit và idempotency.

### Recovery và observability

- [ ] Retry/backoff/visibility timeout/ack deadline được xác minh.
- [ ] DLQ/failure destination được giữ nguyên và có kế hoạch redrive.
- [ ] Event logs có event ID, source, release/version, attempt và outcome.
- [ ] Theo dõi backlog, duplicate, error, latency và business KPI.
- [ ] Có audit record routing before/after và event disposition.

**Ghi nhớ:** rollback alias hoặc traffic pointer chỉ thay đổi đích của những lần gọi được điều khiển bởi điểm gọi đó. Event đã dispatch, invocation đang chạy và side effect đã hoàn tất cần được kiểm tra riêng. Hãy inventory mọi trigger, phân loại event theo trạng thái, giữ queue/checkpoint, dùng idempotency, replay có chọn lọc và compensation khi nghiệp vụ yêu cầu.
