# Lựa chọn hàng đợi, workflow engine hoặc bộ điều khiển đối soát theo bài toán

Trong Internal Developer Platform (IDP), nhiều yêu cầu của lập trình viên không thể hoàn tất ngay trong một lần gọi API. Tạo repository, cấp môi trường, thiết lập quyền, tạo database, chạy kiểm tra và triển khai có thể phụ thuộc vào nhiều hệ thống, mất thời gian hoặc cần phê duyệt. Nền tảng cần xử lý những công việc đó một cách bất đồng bộ, lưu được tiến độ và phục hồi khi có lỗi.

Ba mô hình thường được dùng là **hàng đợi công việc (queue)**, **workflow engine** và **bộ điều khiển đối soát (reconciliation controller)**. Chúng giải quyết các vấn đề liên quan nhưng có ngữ nghĩa khác nhau. Queue phân phối công việc cho worker; workflow engine điều phối một quy trình nhiều bước có trạng thái; controller liên tục đưa trạng thái thực tế về gần trạng thái mong muốn. Chọn đúng mô hình phụ thuộc vào bản chất công việc, thời gian tồn tại, mức độ phối hợp và cách hệ thống cần phục hồi.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, các mô hình này thường xuất hiện cùng nhau. API self-service tiếp nhận yêu cầu; workflow có thể điều phối việc onboarding dịch vụ; queue phân phối các tác vụ độc lập; controller duy trì môi trường và tài nguyên theo khai báo. Hiểu ranh giới của từng mô hình giúp thiết kế IDP có khả năng mở rộng, dễ vận hành và cung cấp trải nghiệm nhất quán cho developer.

## Vì sao cần thực thi bất đồng bộ?

Một API đồng bộ thường phù hợp với thao tác ngắn, có kết quả nhanh và ít phụ thuộc. Nhưng một yêu cầu như tạo dịch vụ mới có thể gồm nhiều bước:

1. Kiểm tra danh tính, quyền và quota của người yêu cầu.
2. Tạo repository từ template.
3. Cấu hình branch protection và pipeline.
4. Cấp namespace, database hoặc tài nguyên cloud.
5. Đăng ký dịch vụ vào catalog.
6. Thiết lập secrets reference, log, metrics và cảnh báo.
7. Chạy kiểm tra sau cấp phát rồi thông báo kết quả.

Những bước này có thời gian thực hiện khác nhau. Một nhà cung cấp cloud có thể phản hồi chậm; hệ thống quản lý mã nguồn có thể tạm thời không truy cập được; một bước có thể chờ phê duyệt. Giữ kết nối HTTP mở trong suốt quy trình làm tăng nguy cơ timeout và khiến client khó biết yêu cầu đã được tiếp nhận hay chưa.

Một API bất đồng bộ thường tiếp nhận yêu cầu, lưu lại định danh và trả về ngay:

~~~http
POST /v1/services
Content-Type: application/json
~~~

~~~json
{
  "name": "orders-api",
  "owner": "team-commerce",
  "template": "web-api",
  "environment": "development"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-123
~~~

~~~json
{
  "operationId": "op-123",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-123"
}
~~~

Client dùng operation ID để truy vấn tiến độ hoặc nhận thông báo khi trạng thái thay đổi. API đã tiếp nhận yêu cầu không có nghĩa toàn bộ tài nguyên đã sẵn sàng; trạng thái cuối chỉ được công bố sau khi các điều kiện hoàn thành đã được kiểm tra.

## Ba mô hình có ngữ nghĩa khác nhau

### Queue: phân phối công việc

Queue lưu các message hoặc work item để một hay nhiều worker nhận và xử lý. Producer gửi công việc vào queue; broker quản lý việc phân phối, xác nhận, retry hoặc chuyển message lỗi sang dead-letter queue tùy cấu hình.

Queue phù hợp khi mỗi message mô tả một đơn vị công việc tương đối độc lập, ví dụ:

- Gửi email hoặc thông báo khi một operation hoàn tất.
- Quét repository mới được tạo.
- Đồng bộ metadata dịch vụ sang một hệ thống khác.
- Tạo báo cáo hoặc chạy một tác vụ nền có thể retry độc lập.
- Xử lý từng sự kiện audit hoặc telemetry.

Queue giúp tách producer khỏi consumer. Producer không cần biết worker nào sẽ xử lý message hoặc worker có đang sẵn sàng hay không. Worker có thể tăng hoặc giảm theo lượng công việc.

Một queue thường cung cấp các cơ chế như:

- **Acknowledgement:** worker xác nhận message đã được xử lý.
- **Visibility timeout hoặc lease:** message đang được xử lý tạm thời không được phân phối cho consumer khác.
- **Retry:** message được đưa trở lại để thử lại sau lỗi.
- **Dead-letter queue (DLQ):** message thất bại nhiều lần được chuyển sang nơi cách ly để điều tra.
- **Partition hoặc routing key:** phân phối và, tùy hệ thống, duy trì thứ tự trong một phạm vi.
- **Consumer group:** nhiều worker cùng chia sẻ một luồng message.

Queue chủ yếu giải quyết việc vận chuyển và phân phối công việc. Nếu nghiệp vụ cần biết toàn bộ tiến trình tạo dịch vụ đã đến bước nào, ai đã phê duyệt hoặc phải bù trừ ra sao sau một lỗi, ứng dụng vẫn cần lưu trạng thái nghiệp vụ hoặc dùng workflow engine.

### Workflow engine: điều phối quy trình nhiều bước

Workflow engine quản lý một quy trình gồm các bước có quan hệ phụ thuộc và trạng thái kéo dài. Nó biết bước nào đã hoàn tất, bước nào đang chạy, bước nào cần retry, bước nào đang chờ sự kiện hoặc phê duyệt.

Workflow engine phù hợp với công việc như:

- Onboarding một dịch vụ qua repository, catalog, hạ tầng và quan sát.
- Cấp database cần phê duyệt, provisioning, kiểm tra và gửi thông tin kết nối.
- Phát hành phiên bản qua staging, kiểm thử, approval và production.
- Thu hồi môi trường theo trình tự, có kiểm tra phụ thuộc và bước cleanup.
- Quy trình cần chờ nhiều giờ hoặc nhiều ngày, nhưng phải tiếp tục sau khi worker hay tiến trình điều phối khởi động lại.

Một workflow thường có:

- Định nghĩa các bước và điều kiện chuyển trạng thái.
- Lưu trạng thái thực thi bền vững.
- Retry, timeout và deadline cho từng bước.
- Timer, signal, callback hoặc approval.
- Nhánh song song và điều kiện hội tụ.
- Xử lý lỗi, cancellation và compensation.
- Lịch sử thực thi để truy vết và hỗ trợ vận hành.

Workflow engine giúp biểu diễn quy trình nghiệp vụ tường minh. Đổi lại, đội nền tảng phải quản lý phiên bản định nghĩa workflow, lịch sử thực thi, worker activity, chính sách retry và quá trình nâng cấp. Những tác vụ bên trong workflow vẫn có thể được phân phối qua queue.

### Reconciliation controller: duy trì trạng thái mong muốn

Reconciliation controller theo dõi tài nguyên được khai báo và liên tục so sánh **desired state** với **actual state**. Khi phát hiện khác biệt, controller thực hiện thay đổi để đưa hệ thống về trạng thái mong muốn.

Ví dụ, một manifest khai báo dịch vụ cần có namespace, hai replica, một policy mạng và cấu hình quan sát. Controller đọc trạng thái hiện tại của cluster và các hệ thống liên quan. Nếu namespace chưa tồn tại, nó yêu cầu tạo; nếu replica thiếu, nó điều chỉnh workload; nếu cấu hình bị thay đổi ngoài luồng, nó có thể khôi phục theo policy.

Controller phù hợp với tài nguyên có vòng đời dài và cần được duy trì liên tục:

- Namespace và workload của ứng dụng.
- Environment hoặc preview environment.
- Quyền và binding theo khai báo.
- Cấu hình kết nối tới dịch vụ dùng chung.
- Tài nguyên cloud được quản lý theo manifest.
- Đăng ký và metadata cần đồng bộ với trạng thái thực tế.

Một controller thường chạy theo vòng lặp:

1. Nhận tín hiệu một tài nguyên có thể đã thay đổi.
2. Đọc lại trạng thái mong muốn và trạng thái thực tế.
3. Tính toán chênh lệch.
4. Thực hiện một số thay đổi an toàn.
5. Ghi điều kiện và kết quả quan sát.
6. Đưa tài nguyên vào hàng đợi để kiểm tra lại khi cần.

Controller không nên phụ thuộc hoàn toàn vào từng sự kiện thay đổi. Nó cần có khả năng đọc lại trạng thái hiện tại và đối soát định kỳ, bởi sự kiện có thể bị trễ, trùng hoặc mất. Đây là cách tiếp cận level-triggered: quyết định dựa trên trạng thái hiện tại cần đạt, thay vì chỉ dựa vào sự kiện đã xảy ra.

## So sánh theo đặc tính bài toán

| Tiêu chí | Queue | Workflow engine | Reconciliation controller |
|---|---|---|---|
| Mục tiêu chính | Phân phối đơn vị công việc | Điều phối quy trình nhiều bước | Duy trì trạng thái mong muốn |
| Đơn vị xử lý | Message hoặc task | Workflow execution và activity | Resource hoặc key cần reconcile |
| Trạng thái nghiệp vụ | Thường do ứng dụng lưu riêng | Engine lưu lịch sử và trạng thái workflow | Lưu desired state và observed status của resource |
| Thời gian sống | Thường ngắn hoặc độc lập; có thể kéo dài tùy worker | Có thể kéo dài qua nhiều bước, timer và approval | Liên tục trong vòng đời tài nguyên |
| Retry | Theo message và policy của consumer/broker | Theo bước hoặc activity | Requeue và reconcile lại |
| Thứ tự | Tùy queue, partition và broker | Theo dependency và transition của workflow | Không dựa vào thứ tự sự kiện; đọc trạng thái mới nhất |
| Xử lý nhiều bước | Consumer tự điều phối hoặc chuyển sang mô hình khác | Là năng lực cốt lõi | Hội tụ trạng thái qua nhiều lần reconcile |
| Bù trừ | Consumer tự thực hiện | Có thể mô hình hóa compensation/Saga | Thường điều chỉnh trạng thái hoặc chạy cleanup theo policy |
| Phù hợp nhất | Tác vụ độc lập, fan-out, background processing | Onboarding, release, approval, provisioning nhiều hệ thống | Tài nguyên dài hạn, drift correction và lifecycle |
| Chi phí vận hành | Broker, consumer, DLQ, schema message | Engine, worker, workflow version và execution history | Controller, quyền truy cập hệ thống đích, watch/requeue và resync |

Không nên chọn chỉ dựa vào số lượng message hay quy mô tải. Một queue có thể xử lý lượng công việc lớn nhưng không tự cung cấp mô hình trạng thái nghiệp vụ nhiều bước. Một controller có thể xử lý rất nhiều tài nguyên nhưng cần thiết kế tốt để tránh reconcile liên tục gây tải. Một workflow engine có thể điều phối hàng nghìn operation, nhưng sẽ tạo thêm chi phí nếu chỉ dùng cho tác vụ gửi thông báo đơn giản.

## Cách quyết định mô hình phù hợp

Hãy bắt đầu bằng câu hỏi: hệ thống cần hoàn thành một hành động, điều phối một quy trình hay duy trì một trạng thái?

~~~mermaid
flowchart TD
    A["Xác định bản chất công việc"] --> B{"Có cần duy trì trạng thái mong muốn lâu dài?"}
    B -->|Có| C["Reconciliation controller"]
    B -->|Không| D{"Có nhiều bước phụ thuộc, approval, timer hoặc compensation?"}
    D -->|Có| E["Workflow engine"]
    D -->|Không| F{"Có thể xử lý như task độc lập và retry an toàn?"}
    F -->|Có| G["Queue và worker"]
    F -->|Không| H["Làm rõ state model và ranh giới nghiệp vụ"]
    C --> I["Có thể dùng queue để đánh thức controller"]
    E --> J["Có thể dùng queue cho activity"]
    G --> K["Lưu business state nếu cần theo dõi kết quả"]
~~~

Một số dấu hiệu thực tế:

- Chọn **queue** khi có nhiều công việc độc lập, cần phân phối tải, consumer có thể xử lý từng message và kết quả không phụ thuộc vào một quy trình dài.
- Chọn **workflow engine** khi cần theo dõi trạng thái qua nhiều bước, có chờ đợi, phê duyệt, deadline, nhánh song song hoặc bù trừ.
- Chọn **controller** khi hệ thống cần liên tục đảm bảo một resource hoặc tập cấu hình khớp với khai báo, kể cả khi có drift hoặc sự kiện bị bỏ lỡ.

Nếu yêu cầu có cả ba đặc tính, hãy dùng từng mô hình cho phần việc mà nó giải quyết tốt. Không cần ép toàn bộ quy trình vào một công nghệ duy nhất.

## Ví dụ trong IDP: ba công việc, ba lựa chọn

### Gửi thông báo sau khi tạo service

Sau khi service được tạo thành công, nền tảng cần gửi thông báo cho nhóm sở hữu và ghi một sự kiện analytics. Đây là những tác vụ độc lập, không cần điều phối một quy trình dài.

Queue phù hợp:

1. Service operation hoàn tất và phát sinh event.
2. Event được đưa vào queue thông báo.
3. Consumer gửi thông báo qua kênh đã cấu hình.
4. Consumer xác nhận message khi đã xử lý.
5. Nếu dịch vụ thông báo tạm thời lỗi, message được retry.
6. Nếu lỗi kéo dài hoặc payload không hợp lệ, message được chuyển sang DLQ để điều tra.

Nếu gửi email thành công nhưng acknowledgement bị mất, message có thể được phân phối lại. Consumer cần dùng event ID hoặc idempotency key để hạn chế gửi trùng, hoặc chấp nhận và xử lý khả năng trùng theo yêu cầu nghiệp vụ.

### Onboarding một dịch vụ qua nhiều hệ thống

Một yêu cầu tạo service cần tạo repository, cấu hình quyền, cấp môi trường, đăng ký catalog và kiểm tra endpoint. Một bước có thể cần approval, còn bước sau chỉ được chạy khi bước trước đạt điều kiện.

Workflow engine phù hợp:

1. Nhận request và lưu operation ID.
2. Kiểm tra owner, quyền, quota và template.
3. Tạo repository và branch protection.
4. Chờ controller hoặc cloud API xác nhận môi trường đã sẵn sàng.
5. Đăng ký metadata vào catalog.
6. Chạy smoke test.
7. Hoàn tất operation hoặc thực hiện compensation theo policy nếu thất bại.

Workflow lưu checkpoint để sau khi worker restart, quy trình tiếp tục từ trạng thái đã ghi nhận. Mỗi activity vẫn cần idempotency vì engine có thể chạy lại activity khi timeout hoặc không nhận được kết quả xác nhận.

### Duy trì môi trường theo khai báo

Một nhóm khai báo môi trường development cần có namespace, quota, network policy và hai replica của service. Sau khi tạo xong, người dùng có thể thay đổi tài nguyên thủ công hoặc một thành phần có thể bị xóa ngoài ý muốn.

Reconciliation controller phù hợp:

1. Lưu resource manifest và phiên bản desired state.
2. Controller đọc trạng thái thực tế từ cluster và hệ thống liên quan.
3. Nếu namespace chưa tồn tại, controller yêu cầu tạo.
4. Nếu quota hoặc policy khác với khai báo, controller điều chỉnh theo quyền được cấp.
5. Nếu replica không đủ, controller cập nhật workload.
6. Controller ghi conditions và observed generation để portal hiển thị trạng thái.
7. Khi có thay đổi hoặc đến kỳ resync, controller tiếp tục đối soát.

Controller không chỉ chạy một lần khi nhận yêu cầu. Nó tiếp tục quản lý tài nguyên trong suốt vòng đời, trừ khi resource được xóa hoặc quyền quản lý được chuyển giao.

## Mô hình kết hợp thường phù hợp với IDP

Trong hệ thống thực tế, queue, workflow engine và controller có thể cùng tham gia một hành trình. Mỗi thành phần giữ một trách nhiệm riêng:

- API tiếp nhận yêu cầu và tạo operation record.
- Workflow engine điều phối các bước onboarding và approval.
- Queue phân phối tác vụ độc lập như gửi thông báo, scan repository hoặc đồng bộ metadata.
- Controller duy trì các tài nguyên dài hạn theo desired state.
- Service catalog hiển thị owner, trạng thái và liên kết tới operation.

~~~mermaid
flowchart TD
    Dev["Developer / CI"]
    API["Self-service API"]
    Op["Operation record"]
    WF["Workflow engine"]
    Q["Task queue"]
    Worker["Queue consumers"]
    CR["Resource manifest"]
    Controller["Reconciliation controller"]
    Target["Cloud / Kubernetes / SCM"]
    Catalog["Service catalog và portal"]

    Dev --> API
    API --> Op
    API --> WF
    WF --> Q
    Q --> Worker
    Worker --> Target
    WF --> CR
    CR --> Controller
    Controller --> Target
    Target --> Controller
    Controller --> CR
    Op --> Catalog
    CR --> Catalog
    WF --> Op
~~~

Ví dụ, workflow tạo một resource manifest rồi yêu cầu controller triển khai môi trường. Workflow có thể chờ điều kiện Ready thay vì tự gọi từng API để duy trì tài nguyên. Khi môi trường đã sẵn sàng, workflow tiếp tục smoke test và hoàn tất operation. Queue có thể được dùng để gửi thông báo hoặc chạy scan độc lập.

Cách kết hợp này tránh việc workflow trở thành một vòng lặp vô hạn theo dõi mọi thay đổi tài nguyên, đồng thời tránh việc controller phải quản lý toàn bộ logic nghiệp vụ như approval, gửi email hoặc thứ tự onboarding.

## Thiết kế trạng thái và dữ liệu bền vững

Dù chọn mô hình nào, hệ thống phải xác định trạng thái nào là nguồn sự thật và trạng thái nào chỉ là tín hiệu vận chuyển.

### Với queue

Message nên mang đủ thông tin để worker xác định công việc và lấy dữ liệu cần thiết, chẳng hạn:

~~~json
{
  "eventId": "evt-789",
  "eventType": "repository.scan.requested",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T03:00:00Z",
  "aggregateId": "service-orders-api",
  "correlationId": "op-123",
  "payload": {
    "repository": "team-commerce/orders-api",
    "revision": "a8f42d1"
  }
}
~~~

Message nên có schema version, event ID và correlation ID. Không nên nhét secrets hoặc toàn bộ bản ghi nghiệp vụ vào queue nếu worker có thể truy xuất an toàn từ API hoặc database. Payload lớn cũng làm tăng chi phí lưu trữ và gây khó khi schema thay đổi.

Nếu một message chỉ là thông báo rằng resource đã thay đổi, consumer có thể đọc lại trạng thái hiện tại thay vì tin rằng payload vẫn còn mới. Điều này đặc biệt hữu ích khi message bị trễ hoặc được phân phối nhiều lần.

### Với workflow engine

Workflow cần lưu định danh, input cần thiết, trạng thái, checkpoint, thời gian, lỗi và kết quả. Engine phải có khả năng khôi phục sau khi process hoặc worker restart.

Không nên phụ thuộc vào biến trong bộ nhớ của worker để giữ tiến độ. Nếu workflow chờ approval trong hai ngày, trạng thái chờ cần được lưu bền vững và có thể tiếp tục sau khi hệ thống khởi động lại.

Workflow definition cũng có vòng đời. Khi logic được cập nhật, các execution đang chạy có thể vẫn dùng phiên bản cũ. Cần có chiến lược versioning, migration hoặc tương thích để tránh một execution bắt đầu theo quy tắc cũ rồi tiếp tục bằng logic mới không tương thích.

### Với reconciliation controller

Resource thường có phần desired spec và phần observed status. Một controller có thể ghi nhận generation của spec đã quan sát, conditions và lần reconcile gần nhất.

~~~yaml
apiVersion: platform.example/v1
kind: Environment
metadata:
  name: orders-api-dev
  generation: 4
spec:
  serviceRef: orders-api
  replicas: 2
  resourceProfile: small
status:
  observedGeneration: 4
  phase: Ready
  conditions:
    - type: Provisioned
      status: "True"
    - type: PolicyCompliant
      status: "True"
~~~

Đây là manifest minh họa. Trong một API thực tế, desired spec và observed status cần được tách rõ. Người dùng thường được phép thay đổi spec trong phạm vi quyền; controller ghi status dựa trên điều nó quan sát được.

Nếu observedGeneration nhỏ hơn generation hiện tại, controller chưa xử lý xong phiên bản spec mới. Portal có thể hiển thị trạng thái Progressing thay vì báo Ready dựa trên trạng thái cũ.

## Retry, idempotency và xử lý lỗi

Cả ba mô hình đều cần retry, nhưng phạm vi retry khác nhau.

| Mô hình | Phạm vi retry | Điều cần bảo đảm |
|---|---|---|
| Queue | Gửi lại message hoặc giao lại cho consumer | Consumer idempotent, có giới hạn retry và DLQ |
| Workflow engine | Chạy lại activity hoặc bước thất bại | Activity có idempotency, timeout và retry policy phù hợp |
| Controller | Reconcile lại resource sau lỗi hoặc phát hiện drift | Reconcile lặp lại an toàn, đọc trạng thái mới nhất và không tạo tác dụng phụ trùng |

Một request timeout không chứng minh thao tác phía sau chưa xảy ra. Worker có thể đã tạo repository nhưng mất kết nối trước khi xác nhận. Workflow engine có thể chạy lại activity; controller có thể nhận lại cùng resource key; queue có thể giao lại message sau khi visibility timeout hết hạn.

Vì vậy, cần thiết kế thao tác theo hướng idempotent:

- Dùng định danh ổn định cho tài nguyên và operation.
- Trước khi tạo, kiểm tra tài nguyên đã tồn tại và có đúng owner hay không.
- Dùng idempotency key hoặc request ID cho API tạo tài nguyên.
- Khi cập nhật, dùng version hoặc optimistic concurrency để tránh ghi đè thay đổi mới.
- Ghi kết quả bền vững trước khi xác nhận message đã xử lý.
- Phân biệt lỗi tạm thời với lỗi vĩnh viễn để không retry vô hạn.

### Transactional outbox và inbox

Nếu một thay đổi trong database cần phát message, có thể xảy ra tình huống database commit thành công nhưng publish message thất bại. Transactional outbox giải quyết bằng cách ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng một transaction; một publisher riêng đọc outbox rồi gửi message.

Consumer có thể dùng inbox hoặc bảng deduplication để ghi nhận event ID đã xử lý. Nếu message được gửi lại, consumer nhận diện bản ghi đã tồn tại và tránh lặp tác dụng phụ.

Outbox và inbox không biến toàn hệ thống thành exactly-once. Chúng cung cấp cơ chế đáng tin cậy để xử lý giao nhận ít nhất một lần và làm cho tác dụng nghiệp vụ có thể lặp an toàn.

## Thứ tự, concurrency và tính nhất quán

Một số công việc yêu cầu thứ tự, nhưng không phải mọi queue đều bảo đảm thứ tự toàn cục. Nhiều broker chỉ bảo đảm thứ tự trong một partition hoặc theo routing key. Nếu các thao tác của cùng một service phải được xử lý tuần tự, hãy dùng service ID làm key hoặc áp dụng version check ở phía xử lý.

Với workflow, thứ tự được thể hiện bằng dependency và transition. Tuy vậy, hai workflow cùng thay đổi một tài nguyên vẫn có thể xung đột. Cần khóa theo phạm vi phù hợp, optimistic concurrency hoặc quy tắc ownership rõ ràng.

Với controller, không nên giả định event đến đúng thứ tự. Controller đọc trạng thái mới nhất, so sánh generation và reconcile từ đó. Nếu một event cũ đến sau, nó không được khiến hệ thống quay về trạng thái lỗi thời.

Các mô hình thường tạo ra **eventual consistency**. Portal có thể hiển thị trạng thái Pending trong khi resource đã được cấp nhưng chưa cập nhật catalog. Hợp đồng API cần mô tả trạng thái trung gian và cho biết khi nào kết quả được xem là hoàn tất. Client nên theo dõi operation hoặc resource status thay vì giả định mọi hệ thống cập nhật đồng thời.

## Timeout, cancellation và compensation

Timeout giới hạn thời gian chờ một bước; cancellation thể hiện yêu cầu dừng một công việc; compensation là hành động nghiệp vụ để xử lý tác động đã xảy ra. Ba khái niệm này liên quan nhưng không đồng nghĩa.

- Queue consumer có thể dừng xử lý và đưa message trở lại queue, nhưng side effect đã xảy ra có thể vẫn tồn tại.
- Workflow engine có thể hủy execution hoặc chuyển sang nhánh compensation, nhưng một API bên ngoài có thể không hỗ trợ hoàn tác.
- Controller thường tiếp tục hội tụ về desired state. Muốn xóa tài nguyên, caller cần cập nhật desired state hoặc gửi yêu cầu xóa theo vòng đời; chỉ dừng controller không phải là cleanup.

Ví dụ, onboarding đã tạo repository và namespace nhưng thất bại ở bước đăng ký catalog. Workflow có thể retry bước catalog. Nếu yêu cầu bị hủy, tổ chức cần quyết định có giữ repository và namespace để người dùng tiếp tục sau này hay chạy compensation để thu hồi. Không nên xóa tài nguyên chỉ vì một bước bất kỳ gặp lỗi.

Mỗi tác vụ cần định nghĩa:

- Timeout cho từng bước và cho toàn operation.
- Điều kiện retry và giới hạn số lần thử.
- Trạng thái cuối khi hết thời gian.
- Có hỗ trợ cancellation hay không và cửa sổ hủy.
- Những side effect nào có thể bù trừ.
- Ai sở hữu tài nguyên một phần và ai quyết định cleanup.
- Cách thông báo partial failure cho người dùng.

## Bảo mật và ranh giới quyền

Thực thi bất đồng bộ thường diễn ra sau khi request ban đầu kết thúc. Vì vậy, hệ thống phải giữ được ngữ cảnh caller và kiểm tra quyền tại thời điểm worker hoặc controller thực hiện hành động.

Một số nguyên tắc:

- Xác thực caller khi tiếp nhận request và lưu danh tính, tenant, owner cùng phạm vi tài nguyên.
- Worker không tin payload message như một nguồn phân quyền; phải xác minh quyền hoặc capability từ dữ liệu có thẩm quyền.
- Dùng service identity riêng cho queue consumer, workflow activity và controller.
- Cấp quyền tối thiểu theo loại tác vụ, resource và môi trường.
- Dùng credential ngắn hạn hoặc workload identity thay vì token dài hạn trong message.
- Bảo vệ queue, workflow history và operation record khỏi truy cập chéo tenant.
- Ghi audit về caller, operation, message/event ID, resource đích và kết quả.
- Không đưa secrets hoặc dữ liệu nhạy cảm vào payload, log hay workflow history nếu không cần thiết.

Nếu workflow chờ phê duyệt lâu, cần xác minh người phê duyệt vẫn có quyền tại thời điểm quyết định. Quyền của caller cũng có thể thay đổi giữa lúc gửi yêu cầu và lúc worker thực thi; policy nên xác định rõ quyền được đánh giá tại thời điểm nào và hành động nào cần kiểm tra lại.

## Vận hành và quan sát từng mô hình

Các chỉ số nên phản ánh trạng thái thật của hệ thống và thời gian người dùng chờ.

| Mô hình | Metrics quan trọng | Câu hỏi vận hành |
|---|---|---|
| Queue | Queue depth, age of oldest message, consumer lag, throughput, retry count, DLQ size | Message có bị tồn đọng hoặc bị kẹt không? |
| Workflow engine | Execution count, duration, failed step, retry, timeout, stuck workflow, approval wait time | Quy trình đang dừng ở bước nào và vì sao? |
| Controller | Reconcile duration, error rate, queue length, drift count, time to Ready, condition age | Tài nguyên nào chưa hội tụ và chênh lệch nằm ở đâu? |

Cần có correlation ID hoặc operation ID xuyên suốt API, workflow, queue message, controller và hệ thống đích. Nhờ đó, người vận hành có thể truy vết từ yêu cầu của developer đến tài nguyên được tạo.

Một số cảnh báo hữu ích:

- Queue có message cũ nhất vượt ngưỡng hoặc DLQ tăng bất thường.
- Workflow không có tiến triển trong khoảng thời gian dự kiến.
- Tỷ lệ activity retry tăng đột biến.
- Controller liên tục reconcile cùng một lỗi.
- Resource ở trạng thái Progressing quá lâu.
- Operation đã quá hạn nhưng chưa có trạng thái cuối.
- Một tenant hoặc template tạo lượng công việc vượt quota.

Không nên chỉ giám sát số lượng message hoặc số lần reconcile. Cần đo cả thời gian từ khi developer gửi yêu cầu đến khi kết quả sử dụng được, cùng với tỷ lệ thành công và số lần can thiệp thủ công.

## Những lỗi thiết kế thường gặp

- **Dùng queue như workflow engine:** consumer tự lưu tiến độ nhiều bước bằng các message nối tiếp, nhưng không có state machine, timeout hay khả năng phục hồi rõ ràng.
- **Dùng workflow cho mọi tác vụ:** gửi một thông báo đơn giản cũng tạo workflow execution và lịch sử không cần thiết.
- **Dùng controller cho tác vụ một lần:** controller liên tục chạy để hoàn thành một hành động ngắn, trong khi không có desired state dài hạn cần duy trì.
- **Dựa vào event để xác định trạng thái cuối:** event có thể trễ, trùng hoặc mất; cần đọc lại nguồn trạng thái có thẩm quyền.
- **Giả định exactly-once:** retry và acknowledgement có thể tạo giao nhận trùng; side effect cần idempotency.
- **Retry vô hạn:** message độc hại hoặc lỗi cấu hình có thể tiêu tốn tài nguyên liên tục; cần backoff, giới hạn và DLQ.
- **Không lưu operation ID:** người dùng không thể tra cứu kết quả sau khi HTTP request kết thúc.
- **Không quản lý version schema:** producer thay đổi payload khiến consumer cũ lỗi.
- **Không định nghĩa ownership khi partial failure:** tài nguyên tạo dở bị bỏ lại hoặc bị xóa nhầm.
- **Gộp trạng thái workflow với trạng thái runtime:** workflow thành công không đồng nghĩa ứng dụng luôn khỏe mạnh; hai trạng thái cần được đo riêng.

## Checklist lựa chọn và thiết kế

| Câu hỏi | Queue | Workflow engine | Reconciliation controller |
|---|---|---|---|
| Công việc có độc lập không? | Phù hợp nhất khi độc lập | Có thể dùng activity độc lập trong quy trình | Không phải tiêu chí chính |
| Có nhiều bước phụ thuộc hoặc approval? | Cần tự xây thêm điều phối | Phù hợp trực tiếp | Chỉ phù hợp phần duy trì trạng thái |
| Có trạng thái mong muốn tồn tại lâu dài? | Lưu ở hệ thống khác | Có thể quản lý một quy trình có thời hạn | Phù hợp nhất |
| Có cần sửa drift liên tục? | Không phải chức năng cốt lõi | Có thể điều phối nhưng không tối ưu | Phù hợp trực tiếp |
| Có thể xử lý lặp an toàn? | Consumer cần idempotency | Activity cần idempotency | Reconcile phải idempotent |
| Cần theo dõi tiến độ cho người dùng? | Cần operation store hoặc API riêng | Có execution state/history | Dùng resource status/conditions |
| Cần phục hồi khi message hoặc event bị mất? | Broker retry/DLQ và đối soát ứng dụng | Durable state và activity retry | Resync, watch và reconcile từ actual state |

Trước khi triển khai, hãy xác định rõ:

1. Công việc là một task độc lập, một quy trình nhiều bước hay một trạng thái cần duy trì?
2. Nguồn dữ liệu chuẩn cho desired state, operation state và actual state nằm ở đâu?
3. Tác vụ có thể chạy lặp lại an toàn không?
4. Cần thứ tự ở phạm vi nào: toàn hệ thống, tenant, service hay resource?
5. Lỗi tạm thời, lỗi vĩnh viễn và lỗi một phần được phân loại ra sao?
6. Có timeout, cancellation, compensation và cleanup không?
7. Ai sở hữu operation và tài nguyên được tạo?
8. Người dùng theo dõi tiến độ bằng operation ID hay resource status?
9. Có correlation ID, metrics, audit và cảnh báo phù hợp không?
10. Cách thay đổi schema message, workflow definition và resource spec khi có phiên bản mới?

## Kết luận

Queue, workflow engine và reconciliation controller giải quyết ba nhu cầu khác nhau trong thực thi bất đồng bộ. Queue phân phối công việc độc lập cho worker; workflow engine quản lý quy trình nhiều bước có trạng thái và điều kiện chuyển tiếp; reconciliation controller liên tục so sánh desired state với actual state để duy trì tài nguyên.

Đối với IDP, queue phù hợp cho tác vụ nền như scan, thông báo và đồng bộ; workflow engine phù hợp cho onboarding, approval và provisioning nhiều hệ thống; controller phù hợp cho môi trường, namespace và cấu hình cần được duy trì theo khai báo. Các mô hình có thể kết hợp: workflow điều phối vòng đời yêu cầu, queue phân phối công việc độc lập và controller bảo đảm trạng thái tài nguyên. Chọn theo ngữ nghĩa công việc, lưu trạng thái bền vững, thiết kế idempotency và quan sát xuyên suốt sẽ giúp nền tảng xử lý yêu cầu đáng tin cậy và cho developer biết công việc của họ đang ở đâu.

