# Phục hồi công việc sau sự cố mà không tạo trùng hoặc mất dấu tài nguyên

## 1. Vì sao phục hồi workflow của nền tảng khó hơn chạy lại một job?

Internal Developer Platform (IDP) tiếp nhận yêu cầu tự phục vụ rồi điều phối nhiều bước qua các hệ thống khác nhau: tạo repository, cấp namespace, tạo database, gán identity, cấu hình network, đăng ký service catalog và triển khai workload. Mỗi bước có thể gọi API bên ngoài và tạo ra tác dụng phụ thực tế.

Một sự cố có thể xảy ra ở bất kỳ thời điểm nào: worker bị restart, queue mất kết nối, API provider timeout, database IDP chuyển primary, controller bị nâng/hạ phiên bản hoặc một tiến trình bị dừng sau khi resource đã được tạo nhưng trước khi ghi nhận kết quả. Khi worker khởi động lại, hệ thống phải biết bước nào đã hoàn tất, bước nào chưa chạy và bước nào có kết quả chưa xác định.

Nếu chỉ đưa job vào queue lần nữa, nền tảng có thể tạo database thứ hai, cấp thêm IP, gửi webhook lặp, tạo nhiều secret hoặc ghi đè resource đã được người dùng thay đổi. Ngược lại, nếu hệ thống đánh dấu operation thất bại và bỏ qua, tài nguyên đã được tạo có thể không còn owner hoặc không được quản lý trong catalog. Đây là hai dạng lỗi: **tạo trùng** và **mất dấu tài nguyên**.

Phục hồi an toàn cần kết hợp trạng thái workflow bền vững, định danh operation ổn định, idempotency, resource identity, kiểm tra kết quả ở hệ thống đích và reconciliation. Mục tiêu không phải bảo đảm mọi bước luôn chạy đúng một lần ở tầng mạng, mà là bảo đảm việc retry và phục hồi không tạo ra kết quả nghiệp vụ sai.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP phải xem mỗi request provisioning/deployment như một operation có vòng đời. Operation cần được truy vết từ yêu cầu ban đầu tới resource ID thực tế, kể cả khi tiến trình xử lý bị gián đoạn giữa chừng.

## 2. Phân biệt request, operation, task và resource

Các khái niệm này cần có định danh riêng để việc phục hồi không phụ thuộc vào trạng thái trong bộ nhớ của worker.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Request | Ý định do người dùng hoặc hệ thống gửi tới IDP | Tạo database cho `order-status-api` |
| Operation | Vòng đời xử lý request, gồm trạng thái, kết quả và audit | `op-8f21` |
| Task/step | Một hành động cụ thể trong operation | Tạo subnet, tạo database, đăng ký catalog |
| Attempt | Một lần thực thi task; có thể retry | Attempt 2 của bước tạo database |
| Resource | Tài nguyên thực tế được quản lý | Database provider ID `db-3917` |
| Resource identity | Định danh ổn định nối catalog, operation và provider | `resource:commerce/orders-prod` |
| External correlation | ID do hệ thống đích cấp hoặc dùng để tra cứu | Provider request ID hoặc operation tag |

Một request có thể sinh một operation; operation có nhiều task; mỗi task có nhiều attempt; task có thể tạo hoặc cập nhật một hay nhiều resource. Không nên dùng task ID thay cho resource ID vì task có thể retry còn resource cần giữ định danh qua nhiều lần reconcile.

### 2.1. Một request có thể được gửi nhiều lần

Người dùng có thể nhấn nút hai lần, trình duyệt retry sau timeout hoặc client không nhận được response dù server đã lưu request. API cần nhận diện các request tương đương bằng idempotency key hoặc request token để không tạo hai operation độc lập ngoài ý muốn.

### 2.2. Một operation có thể tạo nhiều resource

Ví dụ tạo môi trường phát triển có thể tạo namespace, service account, secret reference, database và DNS record. Operation cần lưu quan hệ giữa từng resource và bước tạo ra nó. Nếu một bước thất bại, các bước trước có thể đã thành công và cần được tiếp tục, giữ lại hoặc bù trừ theo policy.

## 3. Những kiểu lỗi cần hỗ trợ phục hồi

Workflow engine cần phân biệt loại lỗi thay vì coi mọi lỗi là `failed`.

| Tình huống | Điều hệ thống biết | Rủi ro khi retry ngay |
|---|---|---|
| Worker chết trước khi gọi provider | Bước chưa tạo side effect nếu checkpoint đáng tin | Có thể chạy lại an toàn nếu chưa có request gửi đi |
| Provider từ chối request rõ ràng | Không tạo resource theo hợp đồng API | Retry cùng request không giúp ích nếu lỗi validation/authorization chưa đổi |
| Provider timeout sau khi gửi request | Không biết provider đã tạo resource hay chưa | Có thể tạo resource thứ hai |
| Provider tạo resource, worker chết trước khi lưu ID | Resource tồn tại nhưng operation chưa biết ID | Resource mồ côi hoặc tạo trùng khi retry |
| IDP lưu resource ID nhưng response tới client bị mất | Operation có thể đã hoàn tất | Client gửi request mới và tạo operation trùng |
| Queue phát lại message | Task có thể đã được xử lý | Side effect bị thực hiện lặp |
| Worker cũ vẫn chạy sau khi lease hết hạn | Hai worker có thể cùng xử lý một task | Ghi đè trạng thái hoặc tạo hai resource |
| Catalog update thất bại sau provisioning | Resource tồn tại nhưng catalog thiếu record | Người dùng không tìm thấy hoặc không quản lý được resource |
| Controller mất kết nối với provider | Actual state không quan sát được tạm thời | Nhầm resource không tồn tại và tạo lại |
| Restore database sau disaster | Queue/state/resource có thể ở các thời điểm khác nhau | Replay sai bước hoặc bỏ sót side effect |

Một trạng thái `unknown` là cần thiết. Nếu không biết provider đã thực hiện thao tác hay chưa, hệ thống phải tra cứu hoặc đối soát trước khi quyết định retry.

## 4. Durable operation ledger: nguồn sự thật cho tiến trình

Operation ledger là bản ghi bền vững của request, task, attempt, trạng thái và resource relationship. Nó cho phép worker mới tiếp tục công việc sau restart và cho phép operator điều tra sự cố.

Một operation record nên lưu:

- Operation ID và idempotency key của request.
- Requester, owner, project, service và environment.
- Loại operation, input đã chuẩn hóa và version của workflow definition.
- Trạng thái tổng thể và trạng thái từng step.
- Attempt number, thời điểm bắt đầu/kết thúc và lỗi gần nhất.
- Checkpoint, external request ID và idempotency key gửi provider.
- Resource ID, provider ID và quan hệ với step.
- Approval, policy decision và các điều kiện đã áp dụng.
- Retry policy, deadline và cancellation state.
- Audit event và correlation ID.

Ledger phải được lưu trong storage có durability, transaction và backup phù hợp. Trạng thái không nên chỉ nằm trong memory, queue message hoặc log text. Queue giúp phân phối công việc; ledger cho biết công việc đang ở đâu và kết quả đã được xác nhận tới mức nào.

### 4.1. Mô hình dữ liệu khái niệm

```yaml
operation:
  id: op-8f21
  idempotencyKey: create-db:commerce:orders-prod:request-482
  type: provision-database
  owner: team-commerce
  service: order-status-api
  environment: production
  workflowVersion: 4
  status: running
  steps:
    - id: create-database
      status: succeeded
      attempts: 1
      providerRequestId: req-771
      resourceRef: resource:commerce/orders-prod
    - id: register-catalog
      status: pending
      attempts: 0
  resources:
    - ref: resource:commerce/orders-prod
      providerId: db-3917
      lifecycle: active
```

Đây là ví dụ minh họa. Trong hệ thống thực tế, cần lưu thời điểm, schema version, trạng thái approval, checksum input và audit references. Không lưu secret value trực tiếp trong operation record; chỉ lưu secret reference và version.

### 4.2. Cập nhật trạng thái bằng transaction

Khi có thể, việc cập nhật task state và ghi event nên nằm trong cùng transaction database. Nếu cần gửi message tới queue, transactional outbox giúp tránh trường hợp ledger đã cập nhật nhưng message không được gửi hoặc message được gửi nhưng ledger chưa ghi nhận.

Không phải provider API có thể tham gia transaction với database IDP. Vì vậy, transaction nội bộ chỉ giải quyết tính nhất quán giữa các bản ghi của IDP; side effect bên ngoài vẫn cần idempotency và reconciliation.

## 5. Idempotency: retry mà không tạo thêm kết quả

Một thao tác idempotent có cùng kết quả quan sát được khi được thực hiện một lần hoặc nhiều lần với cùng input và cùng định danh operation. Idempotency là nền tảng để xử lý at-least-once delivery an toàn.

Ví dụ, `ensure database resource X exists with configuration Y` có thể idempotent nếu hệ thống kiểm tra resource identity và cập nhật trạng thái mong muốn. Ngược lại, `create a new database` không có định danh ổn định có thể tạo thêm database mỗi lần gọi.

### 5.1. Idempotency key

Idempotency key nhận diện một ý định nghiệp vụ duy nhất. Key cần được tạo ở ranh giới request và giữ nguyên qua các lần retry.

Key có thể dựa trên:

- Request ID do client tạo và được server xác thực.
- Operation ID do IDP tạo sau khi nhận request.
- Composite key từ resource identity, action và generation/version.
- Provider idempotency token nếu API hỗ trợ.

Key cần có phạm vi namespace để hai team hoặc tenant không vô tình dùng trùng. Ví dụ `tenant/team/resource/action/request` giúp tránh va chạm. Không dùng timestamp ngẫu nhiên mỗi lần retry vì như vậy mỗi attempt sẽ trông như một request mới.

### 5.2. Lưu kết quả gắn với key

API có thể lưu idempotency key cùng hash của request và operation ID. Khi nhận key đã tồn tại:

- Nếu request hash giống nhau, trả lại operation hiện có hoặc trạng thái hiện tại.
- Nếu key giống nhưng request payload khác, từ chối vì client đang tái sử dụng key sai mục đích.
- Nếu operation đang chạy, trả operation reference thay vì tạo operation khác.
- Nếu operation hoàn tất, trả kết quả đã lưu.

Retention của key phải dài hơn cửa sổ retry thực tế và được thiết kế cùng retention của operation. Xóa key quá sớm có thể khiến một retry đến muộn tạo tài nguyên mới.

### 5.3. Idempotency ở provider và ở IDP

Nếu provider hỗ trợ idempotency token, IDP nên truyền một key ổn định cho mọi attempt của cùng side effect. Nếu provider không hỗ trợ, IDP cần tạo deterministic resource name/tag hoặc tìm kiếm resource theo operation metadata trước khi gửi create lần nữa.

Idempotency key của IDP không tự bảo vệ provider nếu request được gửi trực tiếp tới provider mà không có token hoặc cơ chế nhận diện tương đương. Cần thiết kế cả hai lớp.

## 6. At-least-once, at-most-once và giới hạn của exactly-once

Queue thường cung cấp at-least-once delivery: message có thể được giao lại nếu consumer không xác nhận đúng lúc. Điều này giúp tránh mất việc nhưng đòi hỏi consumer idempotent.

At-most-once delivery tránh giao lặp bằng cách không retry trong một số trường hợp, nhưng có thể mất message nếu consumer chết sau khi nhận. Với provisioning, mất một yêu cầu có thể để người dùng chờ hoặc resource không được catalog ghi nhận.

Exactly-once end-to-end rất khó đạt khi workflow đi qua nhiều hệ thống độc lập. Một queue có thể bảo đảm semantics trong phạm vi riêng, nhưng không thể tự tạo transaction nguyên tử giữa IDP database, cloud provider, DNS và ticketing system.

Thiết kế thực tế thường dùng at-least-once delivery cộng với idempotent handler, durable ledger, deduplication, provider request ID và reconciliation. Mục tiêu là đạt hiệu quả nghiệp vụ một lần dù message hoặc task có thể được xử lý nhiều lần.

## 7. State machine cho task và operation

Trạng thái phải phản ánh điều hệ thống đã xác minh, không chỉ phản ánh worker đã chạy tới dòng code nào.

Một task có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `pending` | Chưa được thực thi |
| `claimed` | Worker đã nhận task và có lease |
| `running` | Đang thực hiện bước |
| `outcome_unknown` | Request có thể đã tới provider nhưng chưa xác nhận kết quả |
| `succeeded` | Side effect đã được xác minh và kết quả được lưu |
| `retry_wait` | Lỗi tạm thời, chờ retry theo policy |
| `failed` | Không thể tiếp tục tự động hoặc lỗi không retry được |
| `compensating` | Đang thực hiện hành động bù trừ |
| `compensated` | Hành động bù trừ đã được xác minh |
| `cancelled` | Được hủy trước khi side effect bắt đầu hoặc theo semantics được định nghĩa |

Operation tổng thể có thể là `accepted`, `running`, `waiting_approval`, `partially_succeeded`, `recovering`, `succeeded`, `failed`, `cancelled` hoặc `needs_attention`.

### 7.1. Chỉ chuyển trạng thái theo bằng chứng

Worker chỉ đánh dấu `succeeded` sau khi nhận được resource ID hoặc truy vấn provider xác minh resource tồn tại và đúng cấu hình. Nếu request timeout sau khi gửi, chuyển sang `outcome_unknown`, không đánh dấu `failed` ngay và không gửi create mới với key khác.

Các chuyển trạng thái cần có điều kiện hợp lệ. Ví dụ, task `succeeded` không tự quay về `pending` chỉ vì worker restart. Nếu cần sửa resource, tạo task update mới hoặc một reconciliation action có audit.

### 7.2. Không tái sử dụng trạng thái để biểu diễn nhiều ý nghĩa

`failed` có thể nghĩa request bị từ chối, worker hết retry, provider không rõ kết quả hoặc compensation thất bại. Các tình huống này cần reason code riêng và state riêng để recovery engine biết phải làm gì tiếp.

## 8. Worker lease, heartbeat và fencing token

Một worker có thể bị pause lâu hơn lease do GC, network partition hoặc node mất kết nối. Khi lease hết hạn, worker khác có thể claim task. Nếu worker cũ sống lại và tiếp tục ghi, hai worker có thể cùng thao tác một task.

Lease giúp giới hạn thời gian worker được xem là owner của task. Heartbeat gia hạn lease khi worker còn hoạt động. Tuy nhiên, lease không tự ngăn worker cũ gọi provider sau khi mất quyền.

Fencing token là số thế hệ tăng đơn điệu mỗi lần task được claim. Mọi thao tác ghi vào ledger hoặc resource service cần mang fencing token; hệ thống nhận phải từ chối token cũ hơn token đã chấp nhận. Nếu provider bên ngoài không hỗ trợ fencing, cần dùng idempotency key, deterministic resource identity và kiểm tra trạng thái trước/sau thao tác.

Ví dụ:

1. Worker A claim task với fencing token 17.
2. Worker A bị pause, lease hết hạn.
3. Worker B claim task với token 18 và tiếp tục recovery.
4. Worker A sống lại và cố ghi kết quả với token 17.
5. Ledger từ chối write cũ vì token 18 đã có hiệu lực.

Không nên chỉ dựa vào distributed lock trong memory hoặc Redis key mà không có cơ chế fencing ở nơi ghi cuối cùng. Lock có thể hết hạn trong lúc worker vẫn tiếp tục chạy.

## 9. Checkpoint và resume từ bước đã hoàn tất

Checkpoint lưu tiến độ bền vững sau các bước có thể xác minh. Khi worker restart, workflow engine đọc checkpoint và tiếp tục từ bước chưa hoàn tất.

Checkpoint nên chứa:

- Workflow version và step ID.
- Input/output đã chuẩn hóa, không bao gồm secret value.
- Resource ID/provider ID đã tạo.
- Provider request ID và idempotency key.
- Trạng thái side effect và thời điểm xác minh.
- Hash/version của configuration đã áp dụng.
- Fencing token hoặc worker generation nếu cần.

Checkpoint không nên chỉ là vị trí dòng code hoặc số thứ tự step. Nếu workflow definition thay đổi, engine cần migration hoặc compatibility mapping để biết checkpoint cũ tương ứng với step nào trong version mới.

Khi resume, cần xác minh các điều kiện bên ngoài có còn đúng: quyền chưa bị thu hồi, approval còn hiệu lực, quota còn đủ, resource chưa bị người dùng xóa và policy hiện tại vẫn cho phép tiếp tục.

## 10. Xử lý kết quả không xác định sau timeout

Đây là tình huống quan trọng nhất khi tạo resource. IDP gửi request tới provider; provider tạo resource thành công nhưng response bị mất. Worker chỉ thấy timeout.

Quy trình xử lý:

1. Đánh dấu task `outcome_unknown` và giữ nguyên idempotency key.
2. Lưu provider request ID, resource name, tags hoặc correlation metadata nếu đã có.
3. Query provider bằng request ID hoặc tìm resource theo deterministic name/tag.
4. Nếu tìm thấy đúng resource, xác minh owner, configuration và trạng thái; ghi provider ID vào ledger.
5. Nếu tìm thấy resource nhưng cấu hình khác, chuyển sang review/reconcile thay vì tạo thêm.
6. Nếu provider xác nhận request chưa được thực hiện, retry với cùng idempotency key.
7. Nếu provider không thể xác định, chuyển `needs_attention` và yêu cầu operator xử lý theo runbook.

Không nên suy luận rằng “không có response” đồng nghĩa “không có side effect”. Cũng không nên coi “resource không xuất hiện trong lần query đầu” là bằng chứng chắc chắn chưa được tạo nếu provider có eventual consistency.

### 10.1. Eventual consistency và cửa sổ tra cứu

Một số API provider ghi nhận request trước rồi resource mới xuất hiện trong list/search sau vài giây hoặc vài phút. Recovery cần có polling window, backoff và query theo nhiều khóa nếu provider hỗ trợ. Hết cửa sổ mà vẫn không xác định được thì chuyển manual review thay vì tạo resource mới một cách mù quáng.

## 11. Resource identity và deterministic naming

Để tránh tạo trùng, resource cần có định danh nghiệp vụ ổn định trước khi gọi provider. Tên resource không nhất thiết phải là provider ID, nhưng cần một mapping duy nhất.

Resource identity có thể dựa trên:

- Organization/tenant.
- Team/project/service.
- Environment và region.
- Loại resource và logical name.
- Generation nếu người dùng chủ động yêu cầu thay thế resource.

Ví dụ `resource:commerce/production/order-status-api/database/main` có thể là logical identity; provider trả về ID `db-3917`. Mọi retry của cùng operation phải tra cứu cùng logical identity và không tự tạo một identity mới.

### 11.1. Tách logical identity khỏi provider ID

Provider ID có thể thay đổi khi resource được import, migrate hoặc thay thế. Logical identity là mối nối ổn định trong catalog và operation ledger. Khi resource được thay thế có chủ đích, cần tạo generation mới hoặc ghi quan hệ `replaces` để lịch sử không bị ghi đè.

### 11.2. Tagging và ownership metadata

Khi provider hỗ trợ tags/labels, gắn operation ID, logical resource ID, owner, project, environment và creation source. Tag giúp tìm resource sau timeout hoặc khi catalog bị mất record. Không đưa secret hoặc dữ liệu cá nhân vào tag vì metadata có thể được nhiều hệ thống đọc.

Tag không phải cơ chế authorization duy nhất. Một người có quyền sửa tag có thể giả mạo owner; cần bảo vệ quyền tag và xác minh bằng provider identity/audit.

## 12. Reconciliation: đối chiếu desired state với actual state

Reconciliation là quá trình liên tục hoặc theo lịch so sánh trạng thái mong muốn trong ledger/catalog với tài nguyên thực tế ở provider. Nó giúp phát hiện resource đã tạo nhưng chưa được ghi nhận, resource bị xóa ngoài ý muốn hoặc trạng thái lệch sau sự cố.

Một reconciliation loop có thể:

1. Đọc logical resource và desired state từ nguồn có thẩm quyền.
2. Query provider theo provider ID, deterministic name hoặc tags.
3. So sánh tồn tại, owner, region, configuration và lifecycle.
4. Phân loại drift: thiếu record, resource orphan, config drift, resource missing hoặc duplicate.
5. Chọn hành động: adopt, update, retry, mark missing, request approval hoặc manual review.
6. Ghi kết quả, evidence và timestamp vào ledger/catalog.

Reconciliation không nên tự động xóa mọi resource không có catalog record. Resource có thể được tạo bởi workflow đang chạy, được import từ hệ thống khác hoặc đang chờ xử lý một incident. Trước hành động phá hủy, cần kiểm tra owner, operation, tag, age, dependency và approval.

### 12.1. Adopt resource đã tồn tại

Nếu provider resource tồn tại nhưng IDP chưa có mapping, có thể adopt resource bằng cách xác minh logical identity, provider ID, owner, configuration và policy. Adopt cần ghi nguồn phát hiện, người/identity xác nhận và operation liên quan. Không adopt tự động chỉ dựa trên tên gần giống.

### 12.2. Xử lý duplicate đã tồn tại

Nếu có nhiều provider resource trùng logical identity, reconciliation cần xác định resource canonical theo operation/provider evidence. Các resource còn lại được đánh dấu duplicate candidate. Chỉ xóa sau khi kiểm tra dependency, dữ liệu, traffic và approval; có thể cần migrate hoặc snapshot trước.

## 13. Transactional outbox, inbox và deduplication

Một workflow thường cần cập nhật database rồi gửi message cho worker hoặc event consumer. Nếu hai hành động không nguyên tử, hệ thống có thể mất message hoặc phát message lặp.

Transactional outbox giải quyết một phần vấn đề: trong cùng transaction database, ghi operation state và một outbox event. Một dispatcher đọc outbox và gửi message tới queue; nếu gửi lại, consumer deduplicate theo event ID hoặc operation/step ID.

Inbox pattern lưu các event đã nhận và xử lý trong transaction cùng state change. Khi queue giao lại event, consumer thấy event ID đã xử lý và không lặp side effect.

Các nguyên tắc:

- Event có ID ổn định và version schema.
- Consumer có inbox/deduplication record với retention đủ dài.
- Xử lý event và cập nhật trạng thái nội bộ trong cùng transaction khi có thể.
- External side effect vẫn dùng provider idempotency hoặc reconciliation.
- Outbox/inbox cần được backup và giám sát backlog.
- Không xóa deduplication record trước khi hết cửa sổ replay có thể xảy ra.

Outbox/inbox không tạo exactly-once cho toàn bộ hệ thống. Chúng giúp quản lý delivery và xử lý lặp ở ranh giới message/database; provider API vẫn cần cơ chế riêng.

## 14. Saga và compensation cho workflow nhiều bước

Một operation provisioning có thể gồm nhiều side effect độc lập. Không có transaction phân tán bao trùm mọi provider, vì vậy workflow có thể dùng Saga: mỗi bước thành công được ghi nhận; nếu bước sau thất bại, hệ thống tiếp tục, retry hoặc chạy hành động bù trừ đã định nghĩa.

Ví dụ tạo environment:

1. Tạo namespace.
2. Tạo service account và policy.
3. Tạo database.
4. Tạo DNS record.
5. Đăng ký catalog.

Nếu bước 4 thất bại, có thể retry DNS; giữ namespace và database; hoặc compensation xóa tài nguyên mới tạo nếu yêu cầu nghiệp vụ muốn hủy toàn bộ. Quyết định phụ thuộc dữ liệu đã ghi, dependency và policy retention.

Compensation không phải rollback thời gian. Nếu đã gửi email, tạo invoice hoặc ghi dữ liệu, hành động bù trừ có thể là gửi thông báo sửa, void invoice hoặc tạo record điều chỉnh; không thể giả định xóa side effect sẽ đưa hệ thống về trạng thái cũ.

Mỗi compensation cần có idempotency key riêng, precondition và audit. Nếu compensation thất bại, operation chuyển `needs_attention`; không lặp vô hạn hoặc đánh dấu thành công.

## 15. Retry policy, backoff và phân loại lỗi

Retry chỉ phù hợp với lỗi có khả năng tạm thời. Lỗi validation, authorization hoặc policy deny cần được sửa nguyên nhân trước khi thử lại.

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Transient | 429, 503, network reset, temporary DNS failure | Retry với exponential backoff, jitter và giới hạn attempt |
| Throttling | Provider rate limit | Tôn trọng `Retry-After`, giới hạn concurrency theo tenant |
| Authentication | Token hết hạn hoặc credential không hợp lệ | Refresh/re-auth theo policy; không retry vô hạn cùng credential |
| Authorization/policy | Scope thiếu, approval không hợp lệ | Dừng và yêu cầu thay đổi quyền/approval đúng quy trình |
| Validation | Tên resource sai, cấu hình không hợp lệ | Trả lỗi cho requester; không retry tự động |
| Conflict | Resource identity đã tồn tại hoặc version conflict | Query actual state, reconcile hoặc yêu cầu chọn hành động |
| Unknown outcome | Timeout sau request có side effect | Tra cứu provider trước khi retry |
| Permanent | API/feature không còn hỗ trợ | Chuyển failed/needs_attention và hướng dẫn migration |

Retry policy cần có maximum attempts, overall deadline, jitter, concurrency limit và circuit breaker. Retry storm có thể làm provider đang suy giảm trở nên quá tải hơn.

### 15.1. Retry budget và deadline

Không để task retry vô thời hạn. Mỗi operation cần deadline hoặc retry budget; khi vượt giới hạn, chuyển trạng thái cần người xử lý. Với tác vụ dài như tạo database, timeout của client không nên tự động hủy operation nếu provider vẫn đang xử lý. API có thể trả operation URL để người dùng theo dõi.

## 16. Queue recovery, dead-letter và poison message

Queue là lớp vận chuyển, không phải nguồn sự thật duy nhất. Sau khi queue broker restart hoặc consumer deploy lỗi, message có thể được giao lại, nằm trong backlog hoặc chuyển vào dead-letter queue (DLQ).

Recovery cần:

- Xác định message nào đã được ack, chưa ack hoặc đang inflight.
- Đối chiếu message với operation ledger trước khi xử lý.
- Giữ event ID và operation/step ID ổn định khi replay.
- Không replay hàng loạt trước khi kiểm tra consumer idempotency.
- Phân loại poison message do schema không hỗ trợ hoặc payload sai.
- DLQ message cần owner, reason code, retry count và cách replay có kiểm soát.
- Kiểm tra thứ tự event nếu operation có phụ thuộc giữa các bước.
- Theo dõi queue lag và tuổi message lâu nhất.

Không replay DLQ chỉ bằng thao tác “redrive all”. Một số message có thể thuộc operation đã hoàn tất hoặc đã bị hủy; cần query ledger và provider state trước khi gửi lại.

## 17. Cancellation và xử lý request bị hủy

Người dùng có thể hủy operation khi đang chạy. Hủy request không đồng nghĩa mọi side effect đã thực hiện được đảo ngược.

API cần xác định cancellation semantics:

- Nếu operation chưa bắt đầu, có thể chuyển sang `cancelled`.
- Nếu đang chạy bước không có side effect, có thể dừng an toàn.
- Nếu request đã gửi tới provider, cần xác định kết quả trước khi hủy.
- Nếu resource đã tạo, cần giữ lại, adopt hoặc chạy compensation theo policy.
- Nếu resource đang được workload sử dụng, không xóa chỉ vì requester nhấn cancel.
- Nếu compensation cần approval, chuyển `needs_attention` và yêu cầu người có thẩm quyền.

Giao diện cần hiển thị operation đã dừng ở đâu, resource nào vẫn tồn tại và hành động tiếp theo. Tránh thông báo “Cancelled” nếu tài nguyên đã tạo nhưng chưa được thu hồi hoặc chuyển giao.

## 18. Phục hồi sau restart, failover và disaster recovery

Khi IDP worker hoặc workflow engine restart, ledger là nơi khôi phục tiến độ. Khi database hoặc region gặp sự cố, việc phục hồi phức tạp hơn vì queue, state store và provider có thể không đồng bộ.

### 18.1. Worker restart

- Worker mới claim task bằng lease/fencing token mới.
- Đọc workflow version và checkpoint.
- Xác minh task chưa có kết quả thành công trong ledger.
- Với task có side effect chưa rõ, query provider theo operation metadata.
- Resume từ bước an toàn tiếp theo.
- Ghi attempt mới và liên kết attempt trước.

### 18.2. Database failover

Sau failover, kiểm tra transaction đã commit, replication lag và trạng thái outbox/inbox. Message đã được gửi nhưng outbox chưa đánh dấu có thể được gửi lại; consumer phải deduplicate. Nếu commit bị mất do failover ngoài mức durability được bảo đảm, cần đối soát provider resource để phục hồi mapping.

### 18.3. Disaster recovery và restore

RPO/RTO cần được xác định cho operation ledger, resource catalog, workflow event store và state backend. Restore snapshot cũ có thể làm mất operation hoặc resource mapping được tạo sau snapshot, trong khi resource thực tế vẫn tồn tại.

Sau restore:

1. Ghi nhận recovery point và khoảng thời gian có thể mất record.
2. Tạm dừng provisioning mới hoặc giới hạn các thao tác có side effect.
3. Đọc ledger đã khôi phục và lập danh sách operation/resource chưa xác định.
4. Query provider theo resource identity, tags, request ID và audit event.
5. Adopt resource tồn tại nhưng thiếu mapping; không tạo lại ngay.
6. Kiểm tra duplicate và resource bị xóa ngoài ý muốn.
7. Phục hồi queue từ checkpoint; deduplicate event replay.
8. Chạy reconciliation theo từng nhóm resource và theo dõi drift.
9. Mở lại self-service khi mapping và ownership đạt mức tin cậy.

Backup cần được thử restore định kỳ. Có backup nhưng không biết cách liên kết snapshot với provider state và operation history thì chưa đủ để phục hồi an toàn.

## 19. Bảo vệ resource khỏi bị xóa nhầm trong recovery

Recovery logic thường có quyền cao để tạo, sửa hoặc xóa tài nguyên. Một lỗi trong cleanup có thể gây mất dữ liệu lớn.

Các guardrails nên có:

- Không xóa resource chỉ vì catalog record không tồn tại.
- Kiểm tra resource owner, operation ID, dependency và lifecycle trước cleanup.
- Yêu cầu resource generation/version khớp với operation đang xử lý.
- Dùng deletion protection hoặc retention window cho resource quan trọng.
- Tách quyền create/update khỏi quyền delete nếu phù hợp.
- Yêu cầu approval cho database, storage hoặc network resource có dữ liệu.
- Có dry-run/diff trước hành động cleanup hàng loạt.
- Ghi audit và giữ evidence trước/sau cleanup.
- Có quy trình orphan adoption và duplicate review.

Nếu resource đã bị người dùng thay đổi sau khi tạo, recovery worker không được ghi đè cấu hình chỉ vì checkpoint cũ chứa giá trị ban đầu. Cần kiểm tra generation hoặc version và xử lý conflict như một thay đổi mới.

## 20. Observability cho workflow recovery

Nền tảng cần quan sát cả sức khỏe workflow engine và tình trạng resource được điều phối.

Các metric hữu ích:

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| Throughput | Operation started/completed per interval | Năng lực xử lý có đáp ứng nhu cầu không? |
| Latency | Time to complete, time in each step | Bước nào làm chậm provisioning? |
| Retry | Attempts per task, retry rate theo reason | Có lỗi tạm thời hoặc retry storm không? |
| Idempotency | Duplicate request suppressed, provider dedupe hit | Có request lặp được xử lý an toàn không? |
| Unknown outcomes | Số task `outcome_unknown` và thời gian chưa phân giải | Có side effect chưa xác định kéo dài không? |
| Orphan resources | Resource tồn tại ngoài catalog hoặc thiếu owner | Có tài nguyên bị mất dấu không? |
| Duplicate resources | Logical identity có nhiều provider ID | Có tạo trùng không? |
| Queue | Backlog, oldest message age, DLQ count | Công việc có bị kẹt không? |
| Lease | Lease expiry, fencing rejection, concurrent claim | Có worker cũ/worker mới cùng chạy không? |
| Recovery | Recovery time, manual intervention, compensation failure | Khả năng phục hồi có cải thiện không? |

Log và trace cần liên kết request ID, operation ID, task ID, attempt ID, resource identity và provider request ID. Không ghi secret value hoặc payload nhạy cảm vào log. Dashboard cần cho operator xem được toàn bộ timeline mà không phải ghép nhiều hệ thống bằng timestamp thủ công.

### 20.1. Alert có hành động

Alert nên tập trung vào tình trạng cần can thiệp: `outcome_unknown` quá thời hạn, orphan resource critical, duplicate logical identity, DLQ tăng, operation stuck, compensation thất bại hoặc reconciliation liên tục tạo drift. Mỗi alert cần owner và runbook.

## 21. Runbook phục hồi operation sau sự cố

Khi workflow engine gặp sự cố, operator có thể theo trình tự:

1. Xác định thời điểm bắt đầu, phạm vi service/team/environment và loại operation bị ảnh hưởng.
2. Kiểm tra trạng thái queue, worker, database ledger, outbox/inbox và provider API.
3. Tạm dừng nhận operation mới nếu việc tiếp tục có thể tạo thêm side effect.
4. Liệt kê operation `running`, `outcome_unknown`, `retry_wait`, `failed` và task có lease hết hạn.
5. Claim recovery task với fencing token mới; xác định worker cũ đã dừng hoặc không còn quyền ghi.
6. Query provider theo idempotency key, request ID, logical name và resource tags.
7. Ghi nhận resource đã tồn tại, adopt resource thiếu mapping và đánh dấu task đã xác minh.
8. Retry chỉ những bước được chứng minh chưa có side effect hoặc provider hỗ trợ idempotency.
9. Xử lý duplicate/partial state qua approval và compensation nếu cần.
10. Resume queue theo batch nhỏ, quan sát error rate, queue lag và resource drift.
11. Đối chiếu catalog với provider inventory, xác nhận owner và dependency.
12. Đóng incident sau khi operation được phân loại và resource không còn trạng thái không xác định vượt ngưỡng.

Runbook cần phân biệt quyền operator với quyền service owner. Operator có thể khôi phục engine; owner cần xác nhận hành vi nghiệp vụ hoặc quyết định giữ/xóa resource có dữ liệu.

## 22. Ví dụ xuyên suốt: tạo database gặp timeout sau khi provider đã tạo resource

Một developer gửi request tạo database `orders-prod` cho `order-status-api`. IDP tạo operation `op-8f21`, gọi cloud provider. Provider tạo database với ID `db-3917`, nhưng response bị mất do network timeout. Worker chết trước khi ghi provider ID vào ledger.

**Bước 1 — Request:** API đã lưu idempotency key `create-db:commerce:orders-prod:request-482`. Nếu trình duyệt gửi lại request, IDP trả operation `op-8f21` thay vì tạo operation mới.

**Bước 2 — Unknown outcome:** worker restart, thấy task `create-database` ở trạng thái `running` nhưng lease đã hết. Worker mới claim task với fencing token mới và chuyển sang kiểm tra kết quả.

**Bước 3 — Tra cứu:** recovery worker query provider theo request ID hoặc tag `platform.operation=op-8f21` và logical resource identity. Provider trả về database `db-3917`.

**Bước 4 — Xác minh:** worker kiểm tra database thuộc đúng project, region, owner và cấu hình đã yêu cầu. Nếu phù hợp, nó ghi mapping `resource:commerce/production/orders-prod` → `db-3917` vào ledger và catalog.

**Bước 5 — Resume:** task tạo database được đánh dấu `succeeded`; workflow tiếp tục tạo secret reference và đăng ký connection metadata. Không gọi create lần nữa.

**Bước 6 — Hoàn tất:** IDP kiểm tra health, quyền workload identity và catalog link. Operation chuyển `succeeded`; audit lưu timeout, recovery attempt và provider resource ID.

Nếu provider không hỗ trợ query theo request ID hoặc tag, workflow cần deterministic resource name và polling window. Nếu vẫn không thể xác định, operation chuyển `needs_attention` để operator kiểm tra. Tạo database thứ hai trong lúc kết quả còn không rõ là lựa chọn rủi ro.

| Thành phần | Trước sự cố | Sau recovery |
|---|---|---|
| Request | Idempotency key đã lưu | Cùng key trả operation hiện có |
| Operation | `op-8f21` đang chạy | Hoàn tất sau khi xác minh |
| Task create database | Outcome chưa rõ | `succeeded`, attempt recovery được lưu |
| Provider resource | `db-3917` đã tồn tại | Giữ nguyên, không tạo resource mới |
| Resource mapping | Chưa có provider ID trong ledger | Logical ID ánh xạ tới `db-3917` |
| Catalog | Thiếu resource record | Owner, service và environment được đăng ký |
| Audit | Request và timeout | Thêm query, recovery và verification evidence |

Ví dụ cho thấy operation ledger, idempotency và provider lookup phối hợp để tiếp tục công việc mà không tạo database thứ hai hoặc để database hiện có bị mất dấu.

## 23. Mô hình dữ liệu và quy tắc bảo toàn quan hệ

Operation ledger và resource catalog cần liên kết hai chiều. Từ operation có thể tìm resource được tạo; từ resource có thể tìm operation, owner và lịch sử thay đổi.

Một resource record nên giữ:

- Logical resource ID ổn định.
- Provider/resource ID và provider account/region.
- Operation ID tạo hoặc import resource.
- Owner, team, project, service và environment.
- Resource generation và version.
- Desired state reference và actual state observation.
- Dependency/consumer relationships.
- Lifecycle state và deletion protection.
- Last reconciled time và reconciliation result.

Một operation record nên giữ danh sách resource references, không chỉ một resource ID. Nếu resource được thay thế, ghi `replaces`/`replacedBy` và giữ lịch sử generation; không ghi đè provider ID cũ mà mất dấu resource đã bị retire.

Các thay đổi mapping cần transaction hoặc compare-and-swap theo version để tránh worker cũ ghi đè mapping mới. Khi resource được adopt thủ công, ghi actor, lý do và evidence để workflow tiếp theo hiểu resource đã có owner.

## 24. Kiểm thử khả năng phục hồi

Không nên đợi production outage mới biết workflow có idempotent hay không. Có thể kiểm thử fault injection trong môi trường staging hoặc test provider.

Các tình huống cần thử:

- Kill worker trước khi gửi request provider.
- Kill worker ngay sau khi provider tạo resource nhưng trước khi lưu kết quả.
- Drop response sau khi provider commit.
- Deliver cùng queue message nhiều lần.
- Làm lease hết hạn khi worker cũ vẫn đang chạy.
- Restart database hoặc failover giữa transaction/outbox publish.
- Tạo duplicate webhook/event và đảo thứ tự event.
- Làm provider API trả 429/503 hoặc eventual consistency.
- Restore ledger từ backup cũ trong khi provider resource vẫn mới hơn.
- Làm catalog write thất bại sau provisioning.
- Hủy operation giữa các bước và kiểm tra compensation.
- Thay đổi resource ngoài IDP trước khi recovery worker resume.

Tiêu chí đạt:

- Không có resource thứ hai cho cùng logical identity nếu không có generation mới được yêu cầu.
- Không mất mapping giữa resource IDP và provider ID.
- Retry không lặp side effect không an toàn.
- Operation có trạng thái cuối cùng rõ hoặc được chuyển `needs_attention`.
- Audit cho phép tái dựng các attempt và quyết định.
- Reconciliation phát hiện resource orphan/duplicate mà không tự xóa nhầm.
- Resource owner và dependency được giữ nguyên.

## 25. Những sai lầm thường gặp

- **Retry create sau mọi timeout:** provider có thể đã tạo resource. Hãy chuyển `outcome_unknown` và tra cứu trước.
- **Tạo idempotency key mới cho mỗi attempt:** mỗi lần retry trở thành request mới. Hãy giữ key ổn định cho cùng ý định.
- **Chỉ lưu trạng thái trong queue:** message có thể được replay hoặc hết retention. Hãy dùng durable operation ledger.
- **Đánh dấu succeeded trước khi xác minh:** resource có thể chưa tồn tại hoặc sai cấu hình. Hãy lưu provider ID và kiểm tra actual state.
- **Đánh dấu failed khi worker chết:** side effect có thể đã xảy ra. Hãy phân biệt unknown outcome với permanent failure.
- **Không dùng resource identity ổn định:** retry có thể tạo tên/resource khác. Hãy dùng logical ID và deterministic metadata.
- **Tin lease là đủ để ngăn worker cũ:** worker cũ có thể tiếp tục sau khi lease hết hạn. Hãy dùng fencing token ở nơi ghi cuối.
- **Resume từ số thứ tự step mà không kiểm tra state:** step trước có thể chưa hoàn tất hoặc đã có side effect. Hãy dùng checkpoint và provider lookup.
- **Replay toàn bộ DLQ:** operation đã hoàn tất có thể bị thực hiện lại. Hãy deduplicate theo ledger trước khi replay.
- **Xóa resource không có catalog record:** có thể là resource vừa tạo hoặc đang được import. Hãy adopt/reconcile trước cleanup.
- **Restore snapshot cũ mà không đối soát provider:** resource mới có thể mất mapping. Hãy phục hồi ledger rồi reconcile actual inventory.
- **Compensation được xem như undo tuyệt đối:** side effect bên ngoài có thể không đảo ngược. Hãy định nghĩa hành động bù trừ nghiệp vụ.
- **Không kiểm tra quyền khi resume:** approval hoặc role có thể đã bị thu hồi. Hãy đánh giá policy hiện tại trước bước nhạy cảm.

## 26. Kết luận

Phục hồi workflow sau sự cố an toàn cần một operation ledger bền vững, idempotency key ổn định, state machine có trạng thái `outcome_unknown`, checkpoint, worker lease/fencing và resource identity có thể truy vết. Queue có thể giao message nhiều lần; workflow phải xác minh side effect ở hệ thống đích trước khi retry. Provider request ID, deterministic naming, tags và reconciliation giúp tìm resource đã tạo nhưng chưa được ghi nhận.

Với operation nhiều bước, Saga và compensation giúp xử lý trạng thái một phần; outbox/inbox giảm lỗi giữa database và queue; retry policy phân biệt lỗi tạm thời với lỗi vĩnh viễn. Sau worker restart, failover hoặc disaster recovery, IDP cần đối chiếu ledger với provider inventory, adopt resource thiếu mapping và chỉ cleanup khi đã xác minh ownership cùng dependency. Khi mỗi operation được liên kết tới resource identity và bằng chứng thực thi, nền tảng có thể tiếp tục công việc sau sự cố mà không tạo trùng hoặc làm mất dấu tài nguyên.
