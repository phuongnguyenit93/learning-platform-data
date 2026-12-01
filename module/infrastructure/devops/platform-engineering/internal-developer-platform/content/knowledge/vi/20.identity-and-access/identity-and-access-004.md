# Kiểm tra quyền tại API và worker thay vì chỉ ẩn nút trên giao diện

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) cho phép lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Portal có thể ẩn nút hoặc menu mà người dùng không được phép sử dụng, nhưng giao diện chỉ là nơi trình bày lựa chọn. Người dùng có thể gọi API trực tiếp, sửa request, dùng CLI, gửi lại một request cũ hoặc tạo message theo cách mà giao diện không cung cấp. Vì vậy, mọi hành động có tác động phải được kiểm tra quyền tại phía máy chủ.

API cần xác minh danh tính và quyền trên đúng đối tượng, hành động, phạm vi và ngữ cảnh. Nếu công việc được đưa vào queue để worker xử lý bất đồng bộ, worker cũng phải kiểm tra rằng hành động vẫn được phép tại thời điểm thực thi. Một quyết định được đưa ra lúc người dùng gửi request có thể không còn hợp lệ sau khi người đó rời nhóm, quyền bị thu hồi, resource đổi owner hoặc policy được cập nhật.

Ẩn nút giúp trải nghiệm dễ hiểu và giảm thao tác không hợp lệ, nhưng không phải ranh giới bảo mật. Ranh giới bảo mật nằm ở API, worker và các điểm thực thi tài nguyên. IDP cần thiết kế authorization xuyên suốt từ portal, API, queue tới provider, đồng thời ghi lại quyết định để có thể giải thích ai đã thực hiện hành động nào và trên tài nguyên nào.

## 1. Phân biệt xác thực và phân quyền

Xác thực (authentication) trả lời câu hỏi “ai hoặc thành phần nào đang gửi yêu cầu?”. Phân quyền (authorization) trả lời “danh tính đó có được phép thực hiện hành động này trên đối tượng cụ thể trong ngữ cảnh hiện tại không?”.

Ví dụ, một lập trình viên đăng nhập thành công vào portal. Identity provider xác thực người đó và cấp token. Việc token hợp lệ chỉ chứng minh danh tính hoặc phiên đăng nhập được xác nhận; nó không tự động cho phép người đó xóa môi trường production hoặc cấp quyền cho một thành viên khác.

Một quyết định phân quyền cần xét ít nhất:

- **Subject:** người dùng, workload hoặc service identity thực hiện hành động.
- **Action:** hành động được yêu cầu, ví dụ create, read, deploy, approve, delete hoặc grant access.
- **Resource:** đối tượng bị tác động, ví dụ service, environment, repository, namespace hoặc secret.
- **Scope:** phạm vi áp dụng như team, project, tenant, environment, region hoặc organization.
- **Context:** trạng thái resource, thời gian, mức độ rủi ro, network zone, ticket hoặc policy bổ sung.

Có thể mô hình hóa quyết định như:

`authorize(subject, action, resource, scope, context) -> allow | deny`

Kết quả phải được tính ở server-side dựa trên danh tính và dữ liệu đáng tin cậy. Không được coi một giá trị do client gửi như `isAdmin: true`, `owner: current-user` hoặc `environment: development` là bằng chứng quyền.

## 2. Vì sao ẩn nút trên giao diện không bảo vệ API?

Giao diện thường tải danh sách hành động phù hợp với vai trò của người dùng. Điều này hữu ích cho trải nghiệm, nhưng người dùng có thể bỏ qua giao diện và gọi endpoint trực tiếp bằng curl, Postman, script hoặc một client tự viết.

Ví dụ, portal chỉ hiển thị nút “Deploy” cho thành viên nhóm được phép. Một người khác vẫn có thể gửi request:

~~~http
POST /platform/v1/environments/prod/deployments
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "serviceId": "orders-api",
  "version": "2.8.1"
}
~~~

Nếu API chỉ xác thực token mà không kiểm tra quyền deploy vào environment `prod`, người dùng có thể thực hiện hành động dù nút đã bị ẩn. Đây là lỗi kiểm soát truy cập ở phía server.

Các tình huống thường gặp:

- Gọi trực tiếp endpoint mà UI không hiển thị.
- Thay ID của resource trong URL hoặc request body.
- Đổi environment từ development sang production.
- Gửi request với owner hoặc tenant ID của người khác.
- Gọi API bằng token hợp lệ nhưng có scope quá rộng.
- Gửi lại request đã từng được phép sau khi quyền bị thu hồi.
- Đưa message vào queue và khiến worker thực hiện mà không kiểm tra quyền.
- Gọi endpoint phụ hoặc phiên bản API cũ có kiểm soát yếu hơn.

Ẩn nút chỉ nên được xem là lớp hướng dẫn giao diện. API phải từ chối request không hợp lệ dù client có thể tạo request đó bằng cách nào.

## 3. Kiểm tra quyền trên từng request và từng resource

Authorization cần được áp dụng tại mỗi endpoint có dữ liệu hoặc hành động được bảo vệ. Kiểm tra “người dùng đã đăng nhập” là chưa đủ. API cần kiểm tra người dùng có quyền trên đúng resource được yêu cầu hay không.

Ví dụ, quyền đọc service `orders-api` không đồng nghĩa quyền đọc mọi service. Quyền deploy vào staging không đồng nghĩa quyền deploy production. Quyền quản lý một repository không đồng nghĩa quyền thay đổi owner của service trong catalog.

Một kiểm tra server-side nên thực hiện:

1. Xác minh access token hoặc credential.
2. Xác định subject từ token đã được xác minh.
3. Đọc resource từ nguồn có thẩm quyền.
4. Xác định action và scope từ route cùng dữ liệu server-side.
5. Tải role, membership, relationship và policy liên quan.
6. Đánh giá điều kiện ngữ cảnh.
7. Cho phép hoặc từ chối trước khi thực hiện side effect.
8. Ghi audit phù hợp với mức độ nhạy cảm.

Không nên chỉ kiểm tra quyền ở API gateway rồi giả định mọi service phía sau đều an toàn. Gateway có thể là một lớp bảo vệ hữu ích, nhưng service vẫn cần kiểm tra quyền đối với resource mà nó sở hữu, đặc biệt khi có nhiều đường gọi nội bộ.

### Kiểm tra object-level authorization

Một lỗi phổ biến là kiểm tra người dùng có quyền gọi loại endpoint nhưng không kiểm tra họ có quyền trên object cụ thể. Ví dụ, API cho phép mọi thành viên đăng nhập gọi `GET /services/{serviceId}`, rồi truy vấn theo service ID mà không xác minh membership hoặc visibility. Người dùng có thể thay ID để đọc metadata của service khác.

Cần kiểm tra quyền cho từng object được truy cập, kể cả object được tham chiếu lồng nhau. Nếu request có environment ID, service ID và resource ID, server phải xác minh các quan hệ đó nhất quán: environment thuộc service nào, service thuộc tenant/team nào và resource thực sự nằm trong scope được phép.

## 4. RBAC, ABAC và relationship-based access control

Có nhiều mô hình biểu diễn quyền. IDP có thể kết hợp chúng thay vì cố gắng dùng một mô hình cho mọi trường hợp.

### Role-Based Access Control (RBAC)

RBAC gán quyền thông qua vai trò. Ví dụ:

- `developer`: đọc service, tạo branch environment, xem log theo quyền.
- `service-owner`: quản lý metadata và môi trường của service thuộc phạm vi sở hữu.
- `platform-operator`: vận hành tài nguyên nền tảng trong scope được giao.
- `security-reviewer`: xem xét yêu cầu ngoại lệ và policy.
- `approver`: phê duyệt loại request được chỉ định.

RBAC dễ hiểu và thuận tiện khi tổ chức có vai trò ổn định. Tuy nhiên, một role chung như `developer` thường không đủ để xác định quyền trên từng service hoặc environment.

### Attribute-Based Access Control (ABAC)

ABAC đánh giá thuộc tính của subject, resource, action và context. Ví dụ, một người có thể deploy nếu thuộc team owner, target environment là staging, artifact đã qua scan và đang nằm trong release window.

Điều kiện có thể gồm:

- Subject thuộc team sở hữu service.
- Resource có lifecycle active.
- Environment không phải production.
- Artifact có chữ ký hợp lệ.
- Request nằm trong maintenance window.
- Ticket change đã được phê duyệt.

ABAC linh hoạt nhưng policy có thể phức tạp. Cần quản lý phiên bản, kiểm thử và giải thích quyết định.

### Relationship-Based Access Control (ReBAC)

ReBAC dựa trên quan hệ giữa subject và resource. Ví dụ, người dùng là member của team `team-commerce`; team sở hữu `orders-api`; service có environment `staging`. Quyền deploy được suy ra từ quan hệ và loại hành động.

Mô hình này phù hợp với catalog có nhiều quan hệ team-service-system-environment. Cần bảo đảm quan hệ owner và membership được cập nhật chính xác, có thời điểm hiệu lực và nguồn dữ liệu có thẩm quyền.

### Kết hợp mô hình

Một policy có thể dùng RBAC để xác định vai trò nền tảng, ReBAC để xác định quan hệ với service, và ABAC để áp điều kiện môi trường hoặc trạng thái. Ví dụ, chỉ người có role `developer`, thuộc team sở hữu service, mới được deploy staging khi artifact đã qua kiểm tra.

## 5. Tách Policy Enforcement Point và Policy Decision Point

Một kiến trúc authorization thường phân biệt nơi thực thi kiểm tra và nơi đưa ra quyết định:

- **Policy Enforcement Point (PEP):** điểm nhận request và bắt buộc áp dụng quyết định. Ví dụ API middleware, service handler hoặc worker trước khi gọi provider.
- **Policy Decision Point (PDP):** thành phần đánh giá policy và trả về allow/deny cùng lý do hoặc nghĩa vụ.
- **Policy Administration Point (PAP):** nơi quản lý và phát hành policy.
- **Policy Information Point (PIP):** nơi cung cấp thuộc tính như team membership, resource owner, environment và risk context.

~~~mermaid
flowchart LR
    CLIENT[Portal, CLI or API client] --> PEP[API Policy Enforcement]
    PEP --> PDP[Policy Decision Point]
    PDP --> PIP[Identity, Catalog and Resource Attributes]
    PAP[Policy Administration] --> PDP
    PDP --> PEP
    PEP --> API[Service handler]
    API --> QUEUE[Job queue]
    QUEUE --> WPEP[Worker Policy Enforcement]
    WPEP --> PDP
    WPEP --> PROVIDER[Cloud or Runtime Provider]
~~~

Mô hình này giúp chuẩn hóa policy và tái sử dụng quyết định. Tuy nhiên, PEP phải thực sự chặn side effect nếu PDP từ chối hoặc không thể đưa ra quyết định theo fail-closed policy. Không được gọi PDP để ghi log rồi vẫn tiếp tục hành động bất kể kết quả.

Với thao tác nhạy cảm, nếu policy service không sẵn sàng, hành động nên bị từ chối hoặc chuyển sang trạng thái chờ theo chính sách. Fail-open chỉ phù hợp với những trường hợp đã được đánh giá rủi ro và có giới hạn rõ ràng, không phải mặc định cho thao tác cấp quyền, xóa dữ liệu hoặc triển khai production.

## 6. Xác định quyền theo action và scope

Quyền nên được mô hình hóa theo hành động cụ thể thay vì chỉ dùng một cờ `admin` rộng. Một service có thể cần quyền đọc metadata, sửa owner, tạo environment, deploy, xem secret reference hoặc xóa tài nguyên. Những hành động này có mức rủi ro khác nhau.

Ví dụ action:

| Nhóm | Action | Mức tác động |
|---|---|---|
| Catalog | service.read, service.update-metadata | Đọc/sửa metadata |
| Repository | repository.read, repository.create | Truy cập mã nguồn |
| Environment | environment.create, environment.delete | Cấp phát/thu hồi |
| Deployment | deployment.plan, deployment.execute, deployment.rollback | Thay đổi runtime |
| Access | access.request, access.approve, access.revoke | Thay đổi quyền |
| Secrets | secret.reference.read, secret.rotate | Truy cập hoặc thay đổi credential |
| Operations | operation.cancel, operation.retry | Điều khiển workflow |

Scope xác định nơi quyền có hiệu lực:

- Organization.
- Tenant hoặc business unit.
- Team.
- System hoặc service.
- Environment.
- Resource cụ thể.
- Region hoặc cluster.

Không nên cấp quyền ở scope rộng hơn nhu cầu. Người dùng có quyền deploy `orders-api` staging không nên mặc nhiên có quyền deploy mọi service của team hoặc production. Khi cấp quyền, phải kiểm tra cả action lẫn scope.

## 7. Kiểm tra quyền ở API trước side effect

API cần thực hiện authorization trước khi tạo resource, ghi dữ liệu, gửi message hoặc gọi hệ thống ngoài. Việc kiểm tra sau side effect không thể ngăn hành động trái phép.

Ví dụ pseudocode:

~~~typescript
async function deployService(request, authContext) {
  const service = await catalog.getService(request.serviceId);
  const environment = await environments.get(request.environmentId);

  if (environment.serviceId !== service.id) {
    throw new NotFoundError();
  }

  const decision = await policy.authorize({
    subject: authContext.subject,
    action: "deployment.execute",
    resource: {
      type: "environment",
      id: environment.id,
      owner: service.owner
    },
    context: {
      environment: environment.name,
      artifactDigest: request.artifactDigest
    }
  });

  if (!decision.allow) {
    throw new ForbiddenError();
  }

  return workflow.enqueue({
    serviceId: service.id,
    environmentId: environment.id,
    artifactDigest: request.artifactDigest,
    actor: authContext.subject
  });
}
~~~

Đây là pseudocode minh họa. Trong triển khai thực tế, cần kiểm tra schema, resource ownership, policy obligations và tính nhất quán giữa request với dữ liệu server-side. Không nên nhận owner hoặc role từ request body làm cơ sở cho quyết định.

### Kiểm tra quyền cho từng operation

Một API batch có thể thao tác nhiều resource. Không được kiểm tra quyền trên resource đầu tiên rồi áp dụng cho toàn bộ danh sách. Phải kiểm tra từng đối tượng hoặc xác minh toàn bộ danh sách thuộc cùng một scope được phép.

Với endpoint trả về nhiều resource, cần lọc kết quả theo quyền truy cập của subject. Không nên truy vấn toàn bộ dữ liệu rồi để client tự ẩn phần không được phép xem.

## 8. Worker bất đồng bộ cũng phải kiểm tra quyền

Một workflow bất đồng bộ thường có hai thời điểm: lúc API tiếp nhận request và lúc worker thực thi. Hai thời điểm có thể cách nhau vài giây hoặc nhiều giờ. Quyền và trạng thái resource có thể thay đổi trong khoảng đó.

Nếu API kiểm tra quyền rồi gửi message, nhưng worker tin mọi message trong queue là hợp lệ, một message giả mạo, bị replay hoặc được xử lý sau khi quyền thu hồi có thể tạo side effect trái phép.

Worker cần kiểm tra tối thiểu:

- Message đến từ queue hoặc producer đáng tin cậy.
- Operation ID và request ID hợp lệ.
- Actor ban đầu được xác thực và có thông tin nguồn gốc đáng tin cậy.
- Resource vẫn tồn tại và thuộc đúng scope.
- Hành động vẫn được phép theo policy hiện hành hoặc quy tắc chuyển tiếp đã định nghĩa.
- Approval gắn với đúng request revision và target.
- Credential/workload identity của worker có quyền thực hiện đúng bước provider.
- Message chưa bị xử lý trước đó hoặc có idempotency control.

### Actor và worker identity là hai danh tính khác nhau

Actor là người hoặc hệ thống khởi tạo yêu cầu. Worker identity là workload identity dùng để thực thi công việc. Không nên nhầm worker có quyền gọi cloud provider với việc actor có quyền yêu cầu bất kỳ hành động nào.

Ví dụ, worker có quyền tạo namespace trong cluster. Điều đó chỉ cho phép worker thực hiện các thao tác được policy giao. Worker vẫn phải xác minh request có actor hợp lệ, actor được phép tạo môi trường trong service và scope tương ứng, đồng thời policy không bị thay đổi theo cách làm request mất hiệu lực.

Một mô hình message có thể chứa:

~~~json
{
  "operationId": "op-7392",
  "requestId": "req-4821",
  "actor": {
    "subject": "user:alice",
    "issuer": "https://identity.example.internal"
  },
  "action": "environment.create",
  "resource": {
    "serviceId": "orders-api",
    "environmentId": "env-orders-dev"
  },
  "requestRevision": 3,
  "submittedAt": "2026-12-01T09:30:00Z"
}
~~~

Đây chỉ là ví dụ cấu trúc. Message cần được bảo vệ bằng cơ chế xác thực và integrity phù hợp với queue. Worker không được tin các trường actor, role hoặc scope chỉ vì chúng có trong JSON. Nguồn gốc cần được ràng buộc với API/producer tin cậy, chữ ký hoặc token có thể xác minh.

## 9. Quyết định lúc submit và reauthorization lúc execute

Có thể có hai lớp kiểm tra:

- **Admission authorization:** quyết định người gửi có được phép tạo request tại thời điểm tiếp nhận không.
- **Execution authorization:** xác minh hành động vẫn được phép ngay trước side effect.

Lúc submit, API có thể xác minh actor là member của team sở hữu service và có quyền yêu cầu tạo môi trường. Lúc worker chạy, hệ thống kiểm tra lại membership, resource state, policy và approval. Điều này xử lý trường hợp người dùng rời team hoặc quyền bị thu hồi trong lúc request chờ.

Không phải mọi request đều cần đánh giá lại mọi thuộc tính. Nên phân loại:

- Dữ liệu cần giữ snapshot để giải thích quyết định ban đầu.
- Quyền và policy phải còn hiệu lực tại thời điểm thực thi.
- Điều kiện cần kiểm tra ngay trước thao tác có tác động.
- Quyết định đã được phê duyệt có thời hạn và phạm vi cụ thể.

Với hành động có rủi ro cao như cấp quyền production, xóa resource hoặc rotate key, reauthorization và revalidation nên được thực hiện ngay trước thao tác. Nếu policy thay đổi, hệ thống cần áp dụng quy tắc chuyển tiếp đã công bố và có thể yêu cầu phê duyệt lại.

## 10. Delegation và cách chuyển quyền an toàn cho worker

Một worker có thể cần thực hiện hành động thay mặt người dùng. Đây là delegation. Cần xác định rõ worker đang hành động bằng quyền nào và quyền đó bắt nguồn từ đâu.

Một số cách triển khai:

- **Service identity với policy giới hạn:** worker dùng danh tính riêng và chỉ có quyền thực hiện loại thao tác nhất định. Authorization đối với actor và resource được kiểm tra riêng trước khi dùng quyền worker.
- **Delegated token:** API phát hành token có audience, scope và thời hạn giới hạn cho worker hoặc downstream service.
- **Capability/job grant:** hệ thống cấp một quyền thực thi gắn với operation, resource, action và expiry cụ thể.
- **Policy decision record:** lưu quyết định ban đầu, sau đó worker kiểm tra tính còn hiệu lực và các điều kiện bắt buộc khác.

Không nên truyền access token người dùng dài hạn vào queue hoặc lưu trong job record. Nếu cần token delegation, token phải có audience đúng, scope tối thiểu, thời hạn ngắn, không thể dùng ở API không liên quan và có thể thu hồi theo cơ chế của hệ thống.

### Tránh confused deputy

Confused deputy xảy ra khi một thành phần có quyền rộng bị lợi dụng để thực hiện hành động thay cho người không có quyền. Ví dụ, worker có quyền tạo tài nguyên trong mọi project nhưng không kiểm tra actor có quyền trên project được gửi trong message. Người dùng có thể yêu cầu worker dùng quyền của worker để tác động project của team khác.

Để ngăn chặn:

- Ràng buộc actor, action, resource và scope trong job grant.
- Không lấy project/tenant tùy ý từ message mà không kiểm tra quan hệ.
- Worker chỉ có quyền provider tối thiểu cần thiết.
- Kiểm tra quyền ở cả lớp business authorization và provider IAM.
- Ghi lại actor gốc cùng workload identity thực thi.
- Không cho phép worker tự nâng quyền hoặc mở rộng scope của job.

## 11. Kiểm soát truy cập đối với queue và message

Queue là ranh giới bảo mật. Nếu người dùng hoặc workload không đáng tin cậy có thể gửi message trực tiếp vào queue, họ có thể bỏ qua API authorization.

Cần bảo vệ:

- Chỉ producer được phép mới có quyền publish.
- Chỉ worker tương ứng được consume queue.
- Dùng TLS và xác thực workload giữa producer, broker và consumer.
- Hạn chế quyền đọc, ghi, purge và quản trị queue.
- Xác thực nguồn message và integrity khi cần.
- Giới hạn schema và loại message được chấp nhận.
- Chống replay và xử lý duplicate.
- Không chứa secret hoặc token dài hạn trong payload.
- Ghi audit cho thao tác quản trị và thay đổi ACL.

Worker vẫn cần xác minh message theo schema và operation record. Queue ACL ngăn producer trái phép, nhưng không thay thế business authorization. Một message do producer hợp lệ phát ra vẫn có thể không còn được phép thực thi sau khi policy hoặc membership thay đổi.

## 12. Tenant isolation và kiểm tra scope

IDP có thể phục vụ nhiều team, business unit hoặc tenant. Một lỗi scope có thể khiến người dùng đọc hoặc thay đổi resource thuộc tenant khác.

Mọi truy vấn và thao tác phải gắn với tenant/scope từ nguồn đáng tin cậy. Không nên nhận tenant ID từ client rồi dùng trực tiếp mà không xác minh subject là thành viên hoặc được ủy quyền trong tenant đó.

Các nguyên tắc:

- Tenant context được xác định và xác minh ở server.
- Resource query luôn ràng buộc tenant hoặc owner scope.
- Quan hệ service-team-environment được xác minh từ catalog.
- Worker không được mở rộng scope chỉ dựa trên message field.
- Cache key phải bao gồm tenant/scope khi dữ liệu phụ thuộc quyền.
- Batch operation phải kiểm tra mọi resource thuộc phạm vi được phép.
- Log và error response không làm lộ dữ liệu của tenant khác.

Với API dùng resource ID khó đoán, vẫn phải kiểm tra quyền object-level. UUID không phải cơ chế authorization. Người dùng có thể nhận được ID qua log, URL, tài liệu hoặc một nguồn khác.

## 13. Quyền tối thiểu cho workload và worker

Worker thường cần quyền provider để tạo hoặc thay đổi tài nguyên. Nếu một worker có quyền quản trị toàn bộ cloud account, lỗi code hoặc message độc hại có thể gây thiệt hại lớn.

Nên chia quyền theo:

- Loại operation: create environment, deploy, rotate secret, cleanup.
- Scope: project, cluster, namespace, account hoặc resource group.
- Môi trường: development, staging, production.
- Hành động: read, create, update, delete, approve.
- Thời gian: quyền tạm thời hoặc token ngắn hạn.
- Ranh giới workload: service account riêng cho từng worker hoặc nhóm chức năng.

Không nên dùng chung một credential có quyền cao cho mọi workflow. Nếu worker tạo môi trường và worker xóa dữ liệu dùng cùng một danh tính rộng, lỗi trong một thành phần có thể ảnh hưởng toàn bộ nền tảng.

Khi có thể, dùng workload identity federation hoặc cơ chế cấp credential ngắn hạn thay cho secret tĩnh. Credential cần được cấp theo operation và thu hồi khi không còn cần thiết.

## 14. Caching quyết định authorization và thu hồi quyền

Để giảm độ trễ, API hoặc PDP có thể cache role, membership hoặc quyết định. Tuy nhiên, cache tạo ra khoảng thời gian quyền đã bị thu hồi nhưng hệ thống vẫn cho phép.

Cần xác định:

- TTL của membership và policy cache.
- Cách invalidation khi role hoặc owner thay đổi.
- Có cần truy vấn trực tiếp cho hành động nhạy cảm không.
- Quy tắc xử lý khi identity provider hoặc PDP không sẵn sàng.
- Cách cache decision theo subject, action, resource, scope và context.
- Tránh dùng chung cache entry giữa tenant hoặc user khác nhau.

Không nên cache kết quả `allow` chỉ theo endpoint hoặc action. Quyết định cần phụ thuộc resource cụ thể và các thuộc tính có liên quan. Với quyền production, secret, xóa dữ liệu hoặc thay đổi access control, có thể yêu cầu decision mới tại thời điểm thực thi.

Nếu dùng token chứa role hoặc group claim, cần cân nhắc token lifetime và cơ chế thu hồi. Token vẫn hợp lệ về chữ ký nhưng claim có thể đã cũ so với membership hiện tại. Một số thao tác cần kiểm tra trạng thái hiện tại từ identity/policy service.

## 15. Xử lý 401, 403 và không tiết lộ thông tin resource

API cần trả lỗi phù hợp để client hiểu vấn đề mà không tiết lộ thông tin vượt quyền.

- **401 Unauthorized:** thiếu credential hoặc credential không hợp lệ/hết hạn; client cần xác thực lại.
- **403 Forbidden:** danh tính đã được xác thực nhưng không có quyền thực hiện hành động.
- **404 Not Found:** có thể dùng khi không muốn tiết lộ sự tồn tại của resource mà caller không được phép nhìn thấy, theo chính sách nhất quán.
- **409 Conflict:** trạng thái resource hoặc operation không cho phép hành động tại thời điểm hiện tại.
- **429 Too Many Requests:** giới hạn tần suất hoặc quota request.
- **202 Accepted:** request được tiếp nhận để xử lý bất đồng bộ; không có nghĩa hành động đã hoàn tất.

Không nên trả thông tin chi tiết như “resource tồn tại nhưng thuộc tenant khác” nếu điều đó làm lộ dữ liệu. Có thể dùng response thống nhất cho resource không tồn tại hoặc không được phép truy cập, tùy yêu cầu API và khả năng hỗ trợ người dùng.

Error response nên có correlation ID hoặc request ID để đội hỗ trợ tìm audit mà không đưa policy nội bộ hoặc dữ liệu nhạy cảm vào response.

## 16. Tách quyền request, approve và execute

Trong quy trình tự phục vụ, người gửi request không nhất thiết là người phê duyệt hoặc người thực thi. Các quyền này nên được tách rõ để tránh self-approval hoặc việc một vai trò có thể tự cấp quyền cho chính mình.

Ví dụ:

- Requester có quyền yêu cầu deploy.
- Approver có quyền phê duyệt deploy production.
- Worker có quyền thực hiện rollout theo plan đã duyệt.
- Service owner có quyền xác nhận phạm vi service.
- Security reviewer có quyền đánh giá policy exception.

Với thao tác nhạy cảm, có thể áp dụng separation of duties: requester không được tự approve request của mình; approver không thể thay đổi target sau khi phê duyệt; worker chỉ execute đúng revision đã duyệt.

Approval cần gắn với:

- Request ID và revision.
- Action và target resource.
- Environment/scope.
- Artifact version hoặc digest.
- Thời hạn và maintenance window.
- Policy version hoặc điều kiện liên quan.

Nếu target, artifact hoặc phạm vi thay đổi, approval cũ có thể mất hiệu lực và cần đánh giá lại.

## 17. Kiểm soát quyền trong chuỗi API và service-to-service

Một request có thể đi qua API gateway, platform API, workflow engine, worker và provider adapter. Mỗi thành phần cần biết danh tính của caller và trách nhiệm authorization của mình.

Không nên chuyển một header `X-User-Id` do client tùy ý gửi rồi tin đó là actor. Nếu cần truyền identity context, gateway hoặc API phải xác thực nguồn, chuẩn hóa context và bảo vệ tính toàn vẹn. Downstream service cần xác minh token hoặc trusted assertion theo hợp đồng rõ ràng.

Các nguyên tắc:

- Xác thực service-to-service bằng workload identity hoặc mTLS.
- Phân biệt actor gốc với service caller trực tiếp.
- Truyền context tối thiểu, có audience và thời hạn.
- Không tin header identity từ public client.
- Kiểm tra authorization tại service sở hữu resource.
- Không dùng credential của gateway để bỏ qua quyền ở downstream.
- Ghi lại chain of delegation và operation ID.
- Giới hạn quyền service account theo API/action cần thiết.

Nếu gateway đã xác thực user, downstream vẫn cần nhận bằng chứng đáng tin cậy về subject và scope. Có thể dùng token exchange hoặc signed assertion thay vì tự do truyền header.

## 18. Audit quyết định và hành động

Authorization cần có khả năng giải thích. Khi một request bị từ chối hoặc một worker thực hiện thao tác, tổ chức cần biết ai là actor, worker nào thực thi, policy nào được áp dụng và resource nào bị tác động.

Audit record có thể gồm:

- Subject/actor và issuer.
- Workload identity hoặc service principal thực thi.
- Action, resource ID và scope.
- Request ID, operation ID và revision.
- Quyết định allow/deny và reason code.
- Policy ID/version và decision timestamp.
- Các thuộc tính context cần thiết theo nguyên tắc tối thiểu.
- Approval ID, approver và thời điểm.
- Provider operation/result và resource state.
- Delegation chain hoặc job grant reference.
- Correlation ID phục vụ điều tra.

Không nên ghi access token, secret, private key hoặc dữ liệu cá nhân không cần thiết vào audit. Có thể lưu subject identifier, token ID hoặc grant ID thay vì token thô.

Audit log cần được bảo vệ khỏi sửa đổi trái phép, có quyền truy cập theo vai trò và retention theo chính sách. Các quyết định nhạy cảm nên có dấu vết đủ để điều tra nhưng không trở thành nguồn rò rỉ thông tin.

## 19. Kiểm thử authorization theo hướng tấn công

Kiểm thử quyền không chỉ xác nhận người hợp lệ được phép làm việc. Cần kiểm tra người không hợp lệ không thể vượt qua kiểm soát bằng cách sửa request hoặc gọi endpoint trực tiếp.

Các nhóm kiểm thử:

- **Unauthenticated:** không có token hoặc token không hợp lệ.
- **Wrong role:** có danh tính nhưng thiếu role cần thiết.
- **Wrong scope:** có role đúng nhưng ở team, tenant hoặc environment khác.
- **Object substitution:** thay service ID, environment ID hoặc resource ID.
- **Privilege escalation:** thử sửa owner, role, tenant hoặc approval field.
- **Replay:** gửi lại request hoặc message cũ.
- **Revocation:** thu hồi membership sau submit nhưng trước execute.
- **Worker bypass:** gửi message trực tiếp hoặc sửa payload queue.
- **Confused deputy:** yêu cầu worker dùng quyền của nó trên resource ngoài scope.
- **Race/TOCTOU:** thay đổi owner, policy hoặc resource state giữa check và action.
- **Batch access:** trộn resource được phép và không được phép trong một request.
- **Cache leakage:** kiểm tra quyết định hoặc dữ liệu cache không bị chia sẻ giữa subject/tenant.

### Kiểm thử cả API và worker

Một test API pass không chứng minh worker an toàn. Cần test rằng worker từ chối job thiếu actor context, resource sai scope, approval hết hiệu lực hoặc policy hiện tại không còn cho phép. Cũng cần kiểm tra retry không làm lặp side effect và message trùng không vượt qua idempotency control.

Pipeline có thể chạy authorization tests cho các endpoint quan trọng, policy unit tests và integration tests với queue/worker. Những thao tác production hoặc quyền cao cần có test negative rõ ràng.

## 20. Ví dụ: deploy production qua IDP

Một lập trình viên thuộc `team-commerce` yêu cầu deploy `orders-api` version `2.8.1` lên production.

**Bước 1: UI.** Portal chỉ hiển thị hành động deploy nếu người dùng có khả năng thực hiện request. Đây là hỗ trợ trải nghiệm, chưa phải quyết định cuối.

**Bước 2: API authentication.** API xác minh access token, issuer, audience, expiry và subject.

**Bước 3: API authorization.** Server tải service và environment từ catalog, xác minh người dùng thuộc team owner, có quyền request deployment và target là production hợp lệ. Policy kiểm tra artifact digest, scan result và change window.

**Bước 4: Approval.** Vì target là production, workflow yêu cầu approver có thẩm quyền. Approval gắn với request revision, artifact digest và environment ID.

**Bước 5: Queue.** API tạo operation record và gửi job có actor reference, operation ID, resource scope và approval reference. Message được phát từ producer tin cậy.

**Bước 6: Worker reauthorization.** Trước khi gọi provider, worker xác minh job, actor, target, approval và policy còn hiệu lực. Worker identity có quyền rollout trong đúng cluster/namespace, không có quyền quản trị toàn bộ cloud account.

**Bước 7: Execute and verify.** Worker thực hiện deployment, theo dõi postcondition và ghi kết quả. Nếu actor đã rời team hoặc approval hết hạn trước khi execute, worker dừng và chuyển request sang trạng thái cần đánh giá lại.

**Bước 8: Audit.** Hệ thống ghi actor, worker identity, policy decision, approver, artifact, target và kết quả.

Luồng này bảo đảm quyền được kiểm tra tại nhiều ranh giới phù hợp. UI giúp người dùng thấy hành động có thể yêu cầu; API quyết định request có được tiếp nhận; worker xác minh điều kiện trước side effect; provider IAM giới hạn quyền kỹ thuật thực tế.

## 21. Đo lường chất lượng authorization

Đội nền tảng cần đo cả hiệu quả bảo vệ và trải nghiệm người dùng. Quá nhiều deny có thể cho thấy policy sai hoặc quyền không rõ; quá ít deny không tự động chứng minh hệ thống an toàn.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Coverage | Tỷ lệ endpoint/action được bảo vệ bằng server-side policy | Có đường gọi nào chưa kiểm tra quyền không? |
| Worker enforcement | Tỷ lệ worker operation có authorization check trước side effect | Job bất đồng bộ có được bảo vệ không? |
| Denial | Tỷ lệ allow/deny theo action, scope và reason | Policy có hoạt động như mong đợi không? |
| Revocation | Thời gian từ thu hồi quyền tới khi hành động bị chặn | Quyền cũ còn hiệu lực bao lâu? |
| Privilege | Số workload dùng quyền rộng hoặc credential dài hạn | Có thể giảm quyền không? |
| Policy quality | Số policy conflict, exception và lỗi cấu hình | Policy có dễ hiểu và quản lý không? |
| Security testing | Số lỗi authorization phát hiện trong test/production | Kiểm soát có phát hiện đường bypass không? |
| Audit | Tỷ lệ action nhạy cảm có decision và actor record đầy đủ | Có thể giải thích hành động không? |
| Experience | Số yêu cầu hỗ trợ do bị deny không rõ lý do | Người dùng có hiểu cách xin quyền không? |
| Reliability | Độ sẵn sàng và latency của PDP/identity service | Kiểm tra quyền có ảnh hưởng workflow không? |

Nên phân đoạn theo loại hành động, environment và mức độ nhạy cảm. Tỷ lệ deny cao ở production có thể hợp lý hơn ở development. Cần xem xét reason code, số request bị từ chối sai và thời gian xử lý yêu cầu cấp quyền.

Không nên tối ưu chỉ số bằng cách giảm số lần deny. Mục tiêu là quyết định đúng, có thể giải thích, áp dụng nhất quán và không tạo ma sát không cần thiết cho người có quyền hợp lệ.

## 22. Những sai lầm cần tránh

- **Chỉ ẩn nút trên UI:** API vẫn có thể bị gọi trực tiếp.
- **Chỉ xác thực token:** danh tính hợp lệ không đồng nghĩa có quyền trên resource.
- **Kiểm tra role nhưng không kiểm tra object/scope:** người dùng có thể truy cập resource của team khác.
- **Tin owner hoặc tenant do client gửi:** có thể dẫn tới giả mạo scope.
- **API kiểm tra nhưng worker không kiểm tra:** job cũ hoặc message giả mạo có thể tạo side effect.
- **Nhầm worker identity với actor:** quyền provider của worker có thể bị dùng thay quyền người dùng.
- **Truyền token dài hạn vào queue:** tăng nguy cơ lộ credential và replay.
- **Cấp quyền quá rộng cho worker:** một lỗi có thể ảnh hưởng nhiều tenant hoặc environment.
- **Không reauthorize trước execute:** quyền hoặc policy có thể đã thay đổi.
- **Cache allow không xét resource và context:** có thể tái sử dụng quyết định sai.
- **Không kiểm tra approval theo revision:** hành động khác với nội dung đã được duyệt.
- **Tin header identity từ client:** có thể giả mạo người dùng.
- **Không kiểm tra message queue ACL:** người ngoài có thể bỏ qua API.
- **Không ghi audit:** khó giải thích ai đã thực hiện hành động nào.
- **Chỉ test người hợp lệ:** bỏ sót các đường bypass và privilege escalation.

## 23. Tiêu chí của một mô hình authorization đáng tin cậy

Một IDP có kiểm soát truy cập tốt thường đáp ứng các tiêu chí sau:

- UI chỉ hỗ trợ trải nghiệm; API và worker thực thi authorization ở server-side.
- Mỗi quyết định xét subject, action, resource, scope và context.
- Authentication được tách rõ khỏi authorization.
- Object-level và tenant-level access được kiểm tra.
- RBAC/ABAC/ReBAC được dùng phù hợp và có policy quản lý phiên bản.
- PEP chặn side effect khi PDP từ chối hoặc không thể quyết định theo policy.
- Worker phân biệt actor gốc với workload identity.
- Message và job grant có nguồn gốc, integrity, scope và thời hạn.
- Reauthorization diễn ra trước side effect quan trọng.
- Delegation không tạo confused deputy và không mở rộng quyền ngoài scope.
- Workload dùng quyền tối thiểu và credential ngắn hạn.
- Cache, revocation và policy update có quy tắc rõ.
- Approval gắn với request revision, target và action.
- Audit lưu quyết định, actor, worker, policy và kết quả.
- Kiểm thử negative bao gồm object substitution, replay, revocation và TOCTOU.

Khi API và worker đều kiểm tra quyền tại nơi thực thi, IDP không phụ thuộc vào giao diện để bảo vệ tài nguyên. Người dùng chỉ thực hiện được hành động trong đúng scope; worker chỉ dùng quyền kỹ thuật cần thiết cho job đã được xác minh; policy và audit giúp tổ chức giải thích, thu hồi và cải thiện kiểm soát. Nhờ đó, self-service vẫn thuận tiện nhưng các thao tác cấp phát, triển khai, thay đổi quyền và thu hồi tài nguyên được bảo vệ xuyên suốt.

