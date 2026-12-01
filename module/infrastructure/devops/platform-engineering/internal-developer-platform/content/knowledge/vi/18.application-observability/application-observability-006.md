# Truy cập log và dữ liệu chẩn đoán theo quyền và phạm vi tài nguyên

Log, trace, profile và các dữ liệu chẩn đoán giúp developer hiểu ứng dụng đang hoạt động như thế nào, tìm nguyên nhân lỗi và xác minh tác động của một thay đổi. Tuy nhiên, những dữ liệu này thường chứa nhiều thông tin hơn dự kiến: định danh người dùng, nội dung request, địa chỉ nội bộ, tên bảng, truy vấn, token vô tình bị ghi log, dữ liệu nghiệp vụ hoặc dấu vết của hệ thống khác. Nếu mọi developer đều có thể tìm kiếm toàn bộ log của tổ chức, observability platform có thể trở thành một đường truy cập dữ liệu nhạy cảm vượt quá quyền của ứng dụng.

Internal Developer Platform (IDP) cần cung cấp khả năng truy cập log và dữ liệu chẩn đoán như một năng lực self-service có kiểm soát. Developer phải tìm được dữ liệu cần thiết cho service, project và môi trường mà họ chịu trách nhiệm; người vận hành có thể mở rộng phạm vi khi xử lý incident theo quyền được cấp; mọi truy vấn, export và truy cập khẩn cấp cần có dấu vết phù hợp. Quyền truy cập phải được đánh giá ở phía dịch vụ dựa trên danh tính, hành động, phạm vi tài nguyên và phân loại dữ liệu. Ẩn một nút trên portal hoặc lọc giao diện theo team không đủ để bảo vệ dữ liệu nếu API hoặc query backend vẫn trả về kết quả ngoài phạm vi.

Bài viết trình bày cách mô hình hóa quyền truy cập theo resource, kết hợp RBAC và ABAC, giới hạn phạm vi truy vấn, bảo vệ dữ liệu nhạy cảm, quản lý quyền tạm thời, audit hoạt động đọc và export, thiết kế API, cùng ví dụ điều tra incident trong một service production.

## Vì sao quyền truy cập observability cần được thiết kế riêng?

Observability data khác với metadata catalog thông thường. Log và trace có thể chứa nội dung request/response, customer identifier, email, session ID, SQL statement, header, URL, stack trace, thông tin hạ tầng hoặc giá trị cấu hình. Profile và core dump có thể chứa dữ liệu trong bộ nhớ. Ngay cả metric label tưởng như vô hại cũng có thể tiết lộ tên tenant, endpoint nội bộ hoặc thông tin cá nhân nếu cardinality và nội dung không được kiểm soát.

Một nền tảng observability thường tập hợp dữ liệu từ nhiều service, team và environment. Điều đó tạo lợi ích khi điều tra sự cố liên thành phần, nhưng cũng tạo nguy cơ truy cập chéo tenant. Nếu developer của `payments` có thể chạy truy vấn rộng trên toàn bộ log backend, họ có thể vô tình hoặc cố ý xem dữ liệu của `identity`, `hr` hay một hệ thống có mức phân loại cao hơn.

Các rủi ro phổ biến gồm:

- **Cross-project disclosure:** người dùng xem log hoặc trace của project khác do filter ở giao diện có thể bị bỏ qua.
- **Environment privilege confusion:** quyền đọc log development bị hiểu nhầm là quyền đọc production.
- **Sensitive field exposure:** log chứa token, thông tin định danh hoặc payload nghiệp vụ không được redaction.
- **Search side-channel:** autocomplete, facet count hoặc thông báo lỗi tiết lộ sự tồn tại của service hay tenant mà người dùng không được xem.
- **Unbounded export:** người dùng có thể tải lượng lớn dữ liệu chẩn đoán ra ngoài hệ thống lưu trữ có kiểm soát.
- **Stale access:** quyền vẫn tồn tại sau khi developer chuyển team, kết thúc incident hoặc hết nhiệm vụ.
- **Audit gap:** hệ thống chỉ ghi nhận đăng nhập mà không ghi nhận truy vấn, export, thay đổi quyền hoặc truy cập break-glass.
- **Over-privileged support:** một role hỗ trợ có quyền đọc toàn bộ dữ liệu trong mọi môi trường dù chỉ cần xử lý một service cụ thể.

Do đó, quyền đọc observability data cần được xem như quyền truy cập dữ liệu ứng dụng. Cùng một người có thể được quyền deploy vào development nhưng không được đọc log production; một incident responder có thể được cấp quyền đọc trace của một service trong một khoảng thời gian giới hạn mà không cần trở thành administrator của toàn bộ observability platform.

## Mô hình hóa phạm vi tài nguyên

Trước khi định nghĩa role, cần xác định người dùng được phép đọc dữ liệu thuộc tài nguyên nào. Phạm vi nên dựa trên cấu trúc sở hữu của IDP, không chỉ dựa vào tên index hoặc chuỗi do client truyền.

### Các chiều scope thường gặp

| Chiều | Ví dụ | Vai trò trong authorization |
| --- | --- | --- |
| Organization | `engineering` | Ranh giới tổ chức hoặc tenant cấp cao |
| Project / domain | `payments`, `identity` | Nhóm tài sản và owner chung |
| Service | `ledger-api`, `payment-worker` | Phạm vi trách nhiệm vận hành cụ thể |
| Environment | `development`, `staging`, `production` | Phân biệt mức độ nhạy cảm và quyền vận hành |
| Resource | Pod, deployment, database, queue, bucket | Tài nguyên hoặc nguồn phát sinh dữ liệu |
| Dataset / signal | Log, trace, profile, audit event | Loại dữ liệu được phép truy cập |
| Time range | 15 phút, 24 giờ, 7 ngày | Giới hạn phạm vi dữ liệu và chi phí truy vấn |
| Data classification | Internal, confidential, restricted | Điều kiện bổ sung cho quyền đọc và export |

Một quyền có thể được mô tả như “đọc log của service `ledger-api` trong project `payments`, environment `staging`, với dữ liệu tối đa ở mức `internal`”. Khi cần đọc production, người dùng phải có role hoặc grant phù hợp hơn. Mô hình này dễ kiểm tra và giải thích hơn một role chung như `observability-reader` không có resource scope.

### Liên kết observability data với resource catalog

Mỗi nguồn dữ liệu nên mang metadata có thể xác minh:

- `organization_id` hoặc tenant;
- `project_id` và `service_id`;
- `environment`;
- `resource_id` hoặc workload identity;
- `signal_type` như log, trace, profile hoặc audit;
- `data_classification`;
- `owner_team`;
- `retention_tier`;
- `source_timestamp` và ingestion timestamp.

Metadata nên được gắn tại ingestion hoặc collector từ nguồn đáng tin cậy. Không nên tin hoàn toàn vào label do ứng dụng gửi nếu ứng dụng có thể tự khai báo `project=payments` để ghi dữ liệu vào phạm vi của team khác. Collector, agent hoặc gateway cần xác thực workload identity và ánh xạ principal sang project/service đã đăng ký trong catalog.

Ví dụ một record log đã được chuẩn hóa:

```json
{
  "timestamp": "2026-12-01T09:42:17.381Z",
  "severity": "ERROR",
  "message": "Payment authorization timed out",
  "resource": {
    "organization": "engineering",
    "project": "payments",
    "service": "ledger-api",
    "environment": "production",
    "workload": "ledger-api-7c9f"
  },
  "data_classification": "confidential",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "attributes": {
    "error_code": "PAYMENT_PROVIDER_TIMEOUT",
    "customer_reference": "[REDACTED]"
  }
}
```

Record này chỉ minh họa schema. `project`, `service`, `environment` và classification cần được xác thực ở ingestion boundary. `customer_reference` đã được redaction trước khi dữ liệu tới nơi lưu trữ hoặc query surface có quyền rộng.

### Không dùng tên index làm security boundary

Tách index theo project có thể giúp vận hành và tối ưu retention, nhưng không tự thay thế authorization. Nếu user có quyền truy vấn backend trực tiếp, họ có thể thử truy cập index khác. Ngược lại, dùng chung index vẫn có thể an toàn nếu query service áp dụng filter bắt buộc dựa trên principal và resource scope.

Các boundary có thể kết hợp:

- tenant hoặc account riêng cho dữ liệu nhạy cảm;
- index, bucket hoặc namespace riêng theo classification;
- row/document-level filter theo project/service/environment;
- field-level masking theo role;
- query gateway duy nhất để thực thi policy;
- credential backend không được cấp trực tiếp cho developer nếu có thể bỏ qua gateway.

Với dữ liệu restricted hoặc yêu cầu compliance cao, có thể cần storage và encryption key riêng thay vì chỉ dựa vào filter logic. Quyết định cần dựa trên threat model, chi phí và yêu cầu quản trị.

## Xác thực danh tính và kết hợp RBAC với ABAC

RBAC giúp quản lý quyền theo vai trò; ABAC bổ sung điều kiện theo thuộc tính của người dùng, tài nguyên và ngữ cảnh. Trong observability platform, chỉ dùng RBAC thường quá thô: hai developer cùng role có thể sở hữu service khác nhau, hoặc cùng một developer có quyền đọc staging nhưng không được đọc production.

### Các principal cần phân biệt

| Principal | Ví dụ | Nguồn xác thực |
| --- | --- | --- |
| Human user | Developer, service owner, incident responder | SSO/OIDC, MFA theo policy |
| Workload | Application, collector, CI job | Workload identity, service account hoặc mTLS identity |
| Platform service | Query gateway, log router, policy engine | Service-to-service identity |
| External support | Nhà cung cấp hoặc đối tác được cấp quyền hỗ trợ | Federated identity và grant có thời hạn |

Không nên dùng credential backend dùng chung cho tất cả người dùng. Query gateway cần biết principal thực hiện truy vấn để áp dụng scope và ghi audit. Nếu gateway dùng một service account có quyền đọc toàn bộ dữ liệu nhưng không truyền context người dùng đáng tin cậy, mọi request có thể trở thành quyền đọc rộng của gateway.

### Role mẫu

| Role | Quyền thường gặp | Phạm vi mặc định |
| --- | --- | --- |
| `service-developer` | Đọc log/trace và dashboard phục vụ debug; xem metric | Service được gán trong development/test |
| `service-owner` | Đọc dữ liệu chẩn đoán và quản lý alert/runbook | Service thuộc team trong các environment được policy cho phép |
| `production-observer` | Đọc log/trace production đã qua kiểm soát | Service/environment được cấp rõ ràng; không mặc định có export |
| `incident-responder` | Truy cập dữ liệu phục vụ incident và chia sẻ điều tra | Incident scope, resource và thời hạn cụ thể |
| `security-investigator` | Truy cập audit/security signal theo nhiệm vụ | Project hoặc dataset được phân công; có audit tăng cường |
| `platform-observability-admin` | Quản trị pipeline, retention, tenant và hệ thống lưu trữ | Quyền quản trị; quyền đọc payload nhạy cảm cần tách riêng nếu có thể |

Tên role chỉ là ví dụ. Quyền thực tế cần được tách theo action như `logs:read`, `traces:read`, `profiles:read`, `query:execute`, `data:export`, `access:grant` và `policy:admin`. Không nên gộp mọi action vào một role nếu chúng có mức rủi ro khác nhau.

### Ví dụ quyết định ABAC

Một policy có thể kiểm tra:

1. Principal đã xác thực và còn active không?
2. Principal thuộc team hoặc project nào?
3. Resource được yêu cầu thuộc project/service nào?
4. Environment là development, staging hay production?
5. Signal type và data classification là gì?
6. Action là query, read detail, export hay share link?
7. Có incident grant hoặc approval đang hiệu lực không?
8. Time range và số lượng dữ liệu có nằm trong giới hạn không?

Ví dụ logic giả mã:

```text
allow if principal.authenticated
  and principal.active
  and principal.team in resource.allowed_teams
  and action in principal.allowed_actions
  and resource.project in principal.project_scope
  and environment in principal.environment_scope
  and data_classification <= principal.max_classification
  and request.time_range <= policy.max_query_window

require_approval if environment == "production"
  and action == "data:export"

deny if resource.classification == "restricted"
  and not principal.has_explicit_restricted_data_grant
```

Đây là logic minh họa, không phải cú pháp của một policy engine cụ thể. So sánh classification phải dùng thứ tự và semantics được định nghĩa chính thức. Nếu không xác định được owner, project hoặc classification, hệ thống nên fail closed đối với dữ liệu nhạy cảm và đưa record vào quy trình sửa metadata.

### Kiểm tra quyền ở server-side

Authorization phải được áp dụng ở query gateway hoặc data service trước khi dữ liệu được trả về. Client không được tự gửi một `project_id` rồi được tin rằng mình thuộc project đó. Server cần lấy scope từ identity/authorization service và kết hợp với filter người dùng yêu cầu.

Các điểm cần bảo vệ gồm:

- truy vấn tìm kiếm và query language;
- log detail và trace detail;
- autocomplete, saved query và dashboard variable;
- facet count và kết quả tổng hợp;
- export, download và share link;
- API, CLI, notebook và integration;
- alert payload, notification và incident attachment.

Nếu portal chỉ lọc danh sách service nhưng API cho phép query theo index tùy ý, người dùng có thể bỏ qua giao diện. Mọi đường truy cập phải dùng cùng policy enforcement point hoặc policy decision logic tương đương.

## Giới hạn phạm vi truy vấn

Một quyền đọc log không nên đồng nghĩa với quyền truy vấn toàn bộ dữ liệu vô thời hạn. Query scope cần giới hạn tài nguyên, tín hiệu, thời gian, số lượng kết quả và mức độ chi tiết.

### Resource scope và time range

Mặc định nên giới hạn truy vấn vào service, project và environment mà principal được phép xem. Time range mặc định ngắn giúp giảm chi phí và hạn chế lượng dữ liệu bị lộ. Người dùng có thể mở rộng time range theo policy, ví dụ tối đa 24 giờ cho role thông thường và dài hơn cho incident responder.

Giới hạn cần áp dụng cả ở query planner và storage backend nếu có thể. Chỉ giới hạn số dòng trả về sau khi đã quét toàn bộ dữ liệu có thể vẫn gây chi phí cao và side-channel. Query service nên kiểm tra query cost, time range, cardinality và fan-out trước khi gửi xuống backend.

### Query language và allowlist

Không nên cho phép mọi người dùng chạy truy vấn tùy ý lên storage backend. Query gateway có thể:

- parse query thành AST hoặc representation có cấu trúc;
- chỉ cho phép trường và operator đã được phê duyệt;
- tự thêm filter resource scope không thể bị client ghi đè;
- giới hạn regex, wildcard, join hoặc subquery tốn kém;
- áp dụng timeout và maximum result size;
- giới hạn concurrency và rate theo principal/project;
- chặn truy vấn truy cập field nhạy cảm nếu role không được phép;
- trả lỗi có thể hành động mà không tiết lộ schema hoặc resource ngoài quyền.

Nếu backend hỗ trợ row-level security hoặc tenant filter, nên tận dụng như một lớp phòng vệ bổ sung. Gateway và backend cần nhất quán về semantics của filter; tránh tình trạng gateway kiểm tra một cú pháp nhưng backend diễn giải khác.

### Facet, autocomplete và side-channel

Ngay cả khi dữ liệu chi tiết bị chặn, facet count có thể tiết lộ rằng một project có bao nhiêu log về một loại lỗi. Autocomplete có thể gợi ý tên service, host hoặc customer identifier. Saved query được chia sẻ sai phạm vi có thể làm lộ filter hoặc giá trị nhạy cảm.

Vì vậy:

- chỉ tính facet trên tập dữ liệu mà principal được quyền đọc;
- không gợi ý resource ngoài scope;
- không hiển thị tổng số toàn cục nếu người dùng không có quyền toàn cục;
- kiểm tra quyền khi mở saved query, không chỉ khi tạo;
- giới hạn tên query và metadata có thể chứa thông tin nhạy cảm;
- tránh thông báo lỗi phân biệt quá rõ sự tồn tại của resource bị cấm.

## Phân loại và giảm thiểu dữ liệu nhạy cảm

Authorization quyết định ai có thể xem dữ liệu; data protection quyết định dữ liệu nào nên được thu thập, lưu và hiển thị. Không nên dựa hoàn toàn vào quyền truy cập để bù cho việc thu thập quá nhiều dữ liệu.

### Phân loại observability data

Một mô hình minh họa:

| Mức | Ví dụ | Cách xử lý gợi ý |
| --- | --- | --- |
| Public/Internal | Build status, service health, deployment event không có payload nhạy cảm | Có thể chia sẻ trong phạm vi tổ chức theo role |
| Confidential | Internal URL, resource ID, stack trace, customer reference đã pseudonymize | Scope theo project/service; redaction và retention giới hạn |
| Restricted | Access token, password, payment data, dữ liệu định danh nhạy cảm, nội dung request nhạy cảm | Không thu thập nếu không cần; redaction tại source/collector; truy cập đặc biệt nếu được phép lưu |

Phân loại thực tế phải tuân theo policy dữ liệu của tổ chức. Một trace có thể chứa nhiều span với mức nhạy cảm khác nhau; hệ thống cần áp dụng classification phù hợp cho từng record hoặc dataset, không mặc định toàn bộ trace là internal chỉ vì service thuộc nội bộ.

### Data minimization tại nguồn

Giảm dữ liệu ngay khi instrument ứng dụng thường hiệu quả hơn việc cố che giấu sau khi đã lưu. Developer nên:

- log mã lỗi và correlation ID thay vì toàn bộ payload;
- không ghi `Authorization`, cookie, password, API key hoặc private key;
- không log body chứa dữ liệu cá nhân nếu không có nhu cầu được phê duyệt;
- tránh đưa email, số điện thoại hoặc customer ID vào metric label;
- dùng pseudonymous reference khi cần liên kết sự kiện;
- đặt sampling cho trace và giới hạn capture profile;
- tách audit event khỏi debug log để áp dụng retention và quyền riêng;
- kiểm tra thư viện logging và middleware có tự động ghi header/body hay không.

### Redaction và masking

Redaction loại bỏ hoặc thay thế trường nhạy cảm trước khi dữ liệu tới nơi lưu trữ hoặc query surface rộng. Ví dụ:

```json
{
  "message": "Login failed",
  "user_email": "[REDACTED]",
  "authorization": "[REDACTED]",
  "client_ip": "[MASKED]",
  "request_id": "req-7f31",
  "error_code": "INVALID_CREDENTIALS"
}
```

Masking có thể giữ một phần định dạng để hỗ trợ debug, nhưng cần đánh giá khả năng tái nhận diện. Hash một giá trị định danh không tự động làm nó vô danh, đặc biệt nếu không gian giá trị nhỏ hoặc có thể dò ngược. Mapping/token vault vẫn cần quyền riêng và audit.

Redaction có thể được thực hiện tại nhiều lớp:

- application logger hoặc instrumentation library;
- OpenTelemetry Collector processor;
- gateway/ingestion pipeline;
- storage ingest transform;
- query-time field masking.

Nên ưu tiên redaction trước khi lưu dữ liệu. Query-time masking là lớp bổ sung vì raw value vẫn có thể tồn tại trong storage hoặc bị lộ qua API khác. Nếu dữ liệu nhạy cảm đã được lưu nhầm, cần quy trình xử lý incident dữ liệu, bao gồm xác định phạm vi, xóa/expire bản sao, kiểm tra backup và ghi nhận hành động.

### Retention theo loại dữ liệu

Không phải mọi tín hiệu cần lưu cùng thời gian. Log debug có thể có retention ngắn; audit/security event có thể cần retention dài hơn theo policy; trace và profile có thể được sampling và lưu theo tier. Retention phải được công bố cùng data classification và mục đích.

Khi xóa dữ liệu, cần tính cả replica, index, object archive, export, snapshot và backup theo khả năng của hệ thống. Một record hết hạn trong query index chưa chắc đã bị xóa khỏi mọi bản sao.

## Quản lý quyền đọc production và dữ liệu nhạy cảm

Production observability thường chứa thông tin nhạy cảm hơn development. Quyền đọc cần được cấp theo vai trò, service ownership và nhiệm vụ, không tự động đi theo quyền deploy.

### Tách quyền deploy và quyền đọc

Một developer có thể deploy production theo release process nhưng không cần quyền đọc toàn bộ log production. Ngược lại, incident responder có thể cần đọc log production trong một incident nhưng không có quyền thay đổi deployment.

Nên tách các action:

- `logs:read` và `traces:read`;
- `profiles:read` và `diagnostics:read`;
- `query:execute`;
- `data:export`;
- `saved-query:share`;
- `access:request` và `access:grant`;
- `policy:admin` và `retention:admin`.

Đối với log production, có thể mặc định chỉ hiển thị trường đã redacted và yêu cầu grant riêng để xem dữ liệu có classification cao hơn. Không nên cho role `production-observer` quyền sửa policy hoặc thay đổi retention.

### Just-in-time access

Just-in-time (JIT) access cấp quyền tạm thời khi có nhu cầu cụ thể. Một request nên gồm:

- incident hoặc ticket reference;
- service, environment và signal type cần đọc;
- action cần thực hiện, ví dụ query hoặc export;
- lý do và khoảng thời gian cần quyền;
- người phê duyệt theo policy;
- thời hạn tự hết hiệu lực;
- điều kiện bổ sung như MFA hoặc session recording nếu cần.

JIT grant nên có scope nhỏ nhất. Ví dụ, cấp quyền đọc log và trace của `ledger-api` trong production trong 60 phút, time range tối đa 2 giờ và không có quyền export. Nếu cần export cho forensic investigation, đó là action riêng với approval và audit phù hợp.

### Break-glass access

Trong sự cố nghiêm trọng, quy trình approval thông thường có thể quá chậm. Break-glass cho phép truy cập khẩn cấp theo policy đã định trước, nhưng không nên trở thành quyền thường trực.

Một quy trình có thể gồm:

1. Người dùng xác thực bổ sung và khai báo incident ID.
2. Hệ thống kiểm tra vai trò, điều kiện khẩn cấp và phạm vi được phép.
3. Grant có thời hạn ngắn, resource scope rõ và action giới hạn.
4. Mọi query, view nhạy cảm và export được audit tăng cường.
5. Quyền tự thu hồi khi hết hạn hoặc incident đóng.
6. Owner/security review lại hoạt động sau sự kiện.

Nếu một grant khẩn cấp được dùng lặp lại cho cùng một loại công việc, platform team nên xem xét bổ sung role hoặc workflow JIT chuẩn thay vì duy trì ngoại lệ.

## Audit truy vấn, xem dữ liệu và export

Audit cần ghi lại việc ai đã truy cập loại dữ liệu nào, trong phạm vi nào và vì mục đích gì. Chỉ ghi đăng nhập hoặc session start không đủ để điều tra truy cập dữ liệu.

### Những event nên ghi nhận

| Event | Trường thông tin gợi ý |
| --- | --- |
| `observability.query.executed` | Principal, query ID, resource scope, signal type, time range, result count, policy decision, timestamp |
| `observability.record.viewed` | Principal, resource, record reference hoặc trace ID đã pseudonymize, classification, timestamp |
| `observability.data.exported` | Principal, scope, format, row/byte count, destination type, approval ID, timestamp |
| `observability.saved_query.shared` | Owner, recipient scope, query metadata, classification và expiry |
| `observability.access.granted` | Requester, approver, grant scope, actions, reason và expiry |
| `observability.access.revoked` | Grant ID, actor, reason và thời điểm |
| `observability.policy.denied` | Principal, action, resource scope ở mức được phép ghi, policy ID và reason code |

Không ghi raw query có thể chứa secret hoặc dữ liệu cá nhân vào audit nếu không cần. Có thể lưu query hash, normalized query, resource scope và metadata đủ để điều tra. Nếu cần lưu nội dung query, áp dụng redaction, access control và retention riêng.

### Export là hành động có rủi ro cao hơn đọc tại chỗ

Export đưa dữ liệu ra khỏi query platform và có thể tạo bản sao khó kiểm soát. Vì vậy, export nên có giới hạn riêng:

- giới hạn số record, dung lượng và time range;
- chỉ cho phép định dạng và destination được phê duyệt;
- áp dụng masking/redaction trước export;
- yêu cầu approval cho production hoặc classification cao;
- đặt thời hạn cho download link;
- audit người tạo, người tải và phạm vi dữ liệu;
- mã hóa file và hạn chế chia sẻ ngoài project;
- có quy trình xóa bản export khi hết mục đích.

Một người có quyền đọc log không mặc nhiên có quyền export hàng triệu record. API phải kiểm tra `data:export` riêng, không suy ra từ `logs:read`.

### Saved query và dashboard chia sẻ

Saved query có thể chứa tên field, filter, tenant ID hoặc truy vấn rộng. Khi chia sẻ, hệ thống cần kiểm tra quyền của người nhận và áp dụng authorization tại thời điểm chạy query. Không nên lưu kết quả nhạy cảm vào dashboard snapshot có quyền rộng.

Dashboard dùng chung nên ưu tiên metric tổng hợp hoặc dữ liệu đã loại bỏ định danh. Nếu dashboard có log panel, panel đó vẫn phải thực thi scope của người xem, không kế thừa quyền của người tạo dashboard.

## Thiết kế API truy cập observability data

API cần hỗ trợ authorization thống nhất cho portal, CLI, automation và integration. Một API query không nên cho phép client chọn tùy ý tenant hoặc backend index.

### Query request

Ví dụ request:

```http
POST /v1/observability/query
Content-Type: application/json
```

```json
{
  "resourceScope": {
    "project": "payments",
    "service": "ledger-api",
    "environment": "production"
  },
  "signal": "logs",
  "timeRange": {
    "from": "2026-12-01T09:00:00Z",
    "to": "2026-12-01T09:15:00Z"
  },
  "filter": {
    "severity": ["ERROR", "WARN"],
    "error_code": "PAYMENT_PROVIDER_TIMEOUT"
  },
  "limit": 200
}
```

Server phải xác minh principal có quyền với project/service/environment và signal. `resourceScope` từ client chỉ là yêu cầu; server cần đối chiếu với catalog và authorization service. Query engine tự thêm filter bảo mật và giới hạn thời gian/kết quả.

Response có thể trả:

```json
{
  "queryId": "q-01JXYZ",
  "status": "COMPLETED",
  "scopeApplied": {
    "project": "payments",
    "service": "ledger-api",
    "environment": "production"
  },
  "redactionProfile": "production-default",
  "resultCount": 18,
  "items": [],
  "nextPageToken": null
}
```

Response nên cho biết scope và redaction profile đã áp dụng để người dùng hiểu giới hạn dữ liệu. Không tiết lộ scope mà principal không được phép biết. Pagination token cần được ký hoặc ràng buộc với principal, query và scope; không cho phép dùng token của người khác để lấy trang tiếp theo.

### Các endpoint liên quan

| Endpoint minh họa | Mục đích |
| --- | --- |
| `POST /v1/observability/query` | Chạy truy vấn theo resource scope |
| `GET /v1/observability/queries/{id}` | Xem trạng thái và kết quả query được phép |
| `GET /v1/observability/resources` | Liệt kê resource trong phạm vi principal |
| `POST /v1/observability/exports` | Tạo export sau khi kiểm tra quyền riêng |
| `POST /v1/observability/access-requests` | Yêu cầu quyền JIT |
| `GET /v1/observability/access-grants` | Xem grant mà principal có thể quản lý |
| `POST /v1/observability/access-grants/{id}/revoke` | Thu hồi grant theo quyền |

API cần hỗ trợ idempotency cho request tạo export/grant, rate limit, timeout, audit và error code có thể hành động. Không nên trả lỗi chứa tên index hoặc thông tin về tenant ngoài scope.

## Tích hợp với OpenTelemetry và pipeline thu thập

OpenTelemetry cung cấp cách chuẩn hóa telemetry từ ứng dụng và hạ tầng. Tuy nhiên, chuẩn hóa schema không tự giải quyết authorization. Cần gắn identity và resource attributes đáng tin cậy ở collector hoặc gateway.

### Resource attributes

Các thuộc tính có thể gồm:

- `service.name`;
- `service.namespace` hoặc domain;
- `deployment.environment.name`;
- `service.instance.id`;
- `k8s.namespace.name`;
- `cloud.account.id` hoặc project reference;
- owner/project identifiers được platform inject.

Không phải mọi attribute đều đáng tin nếu ứng dụng tự khai báo. Platform collector nên xác minh workload identity và bổ sung hoặc ghi đè metadata quản trị. Nếu resource identity không xác định, dữ liệu nên vào quarantine hoặc scope hạn chế thay vì được gán vào project tùy ý.

### Collector và gateway

Một kiến trúc có thể gồm:

```mermaid
flowchart LR
    APP[Application logs / traces] --> COL[OpenTelemetry Collector]
    COL --> ID[Workload identity validation]
    ID --> META[Resource metadata enrichment]
    META --> REDACT[Classification and redaction]
    REDACT --> ROUTE[Routing by tenant / retention tier]
    ROUTE --> STORE[(Observability storage)]
    USER[Developer / responder] --> UI[Portal / CLI]
    UI --> AUTH[Query gateway and policy]
    AUTH --> STORE
    AUTH --> AUDIT[Access audit stream]
```

Collector xử lý identity và metadata nguồn; query gateway xử lý human authorization và scope truy vấn. Hai lớp này bổ sung cho nhau. Không nên dùng collector authentication làm bằng chứng rằng người xem log cũng được quyền đọc dữ liệu.

## Quản lý quyền theo vòng đời team và service

Quyền observability thay đổi khi developer chuyển team, service đổi owner, environment được nâng cấp hoặc project kết thúc. Nếu quyền chỉ được cấp một lần rồi không được rà soát, access scope sẽ dần rộng hơn thực tế.

Các sự kiện cần kích hoạt review:

- developer gia nhập, chuyển team hoặc rời tổ chức;
- service chuyển owner hoặc project;
- environment được tạo, nâng cấp hoặc decommission;
- incident đóng hoặc JIT grant hết hạn;
- data classification hoặc retention thay đổi;
- external support kết thúc hợp đồng;
- role hoặc policy version được cập nhật.

Role gắn với group có thể tự cập nhật khi membership đổi, nhưng explicit grant và break-glass session cần có TTL riêng. Khi service chuyển owner, cần cập nhật catalog, query scope và dashboard permissions đồng bộ; tránh khoảng thời gian cả team cũ và team mới đều có quyền rộng mà không có lý do.

### Review quyền định kỳ

Review có thể kiểm tra:

- grant nào không được sử dụng trong thời gian dài;
- quyền production nào không gắn với service owner hoặc incident role;
- quyền export nào vượt nhu cầu thông thường;
- user hoặc service account đã inactive;
- grant không có expiry hoặc owner;
- role có phạm vi lớn hơn project/service được quản lý;
- saved query/dashboard được chia sẻ tới nhóm không còn phù hợp.

Không nên tự động thu hồi quyền chỉ dựa trên việc không có query trong một khoảng thời gian nếu nó thuộc vai trò on-call dự phòng. Có thể dùng review của owner và policy-specific expiry để cân bằng khả năng sẵn sàng với least privilege.

## Ví dụ end-to-end: điều tra lỗi thanh toán trong production

Một đợt timeout xảy ra ở `ledger-api`. Developer thuộc `payments-platform` cần xem log và trace để xác định lỗi nằm ở service, database hay payment provider.

1. **Mở incident:** incident management tạo `INC-4821`, liên kết service `ledger-api` và environment production.
2. **Truy cập mặc định:** service owner có quyền đọc log/trace production đã redacted trong phạm vi service được quản lý.
3. **Truy vấn:** portal gửi query theo `project=payments`, `service=ledger-api`, time range 15 phút và severity ERROR.
4. **Authorization:** query gateway xác minh SSO principal, team membership, role, resource scope và signal type; server thêm filter bắt buộc.
5. **Redaction:** payload hiển thị đã che customer reference, token và header nhạy cảm; trace ID vẫn cho phép liên kết các span.
6. **Mở rộng điều tra:** trace cho thấy request tới payment provider bị timeout. Developer cần xem log của `payment-adapter`, một service thuộc team khác.
7. **JIT request:** developer yêu cầu quyền đọc trace của `payment-adapter` trong 60 phút, gắn incident ID và lý do.
8. **Approval:** service owner hoặc incident commander phê duyệt scope cụ thể; quyền không bao gồm export.
9. **Audit:** hệ thống ghi principal, grant, resource scope, time range, query ID và các lần xem dữ liệu nhạy cảm.
10. **Kết thúc:** incident đóng, grant bị thu hồi hoặc tự hết hạn; quyền mặc định của developer vẫn chỉ theo project/service đã được phân công.
11. **Review:** security/platform review hoạt động nếu có truy cập dữ liệu phân loại cao hoặc export bất thường.

Trong ví dụ này, incident responder có thể mở rộng phạm vi điều tra mà không cần quyền đọc toàn bộ log của tổ chức. Việc cấp quyền gắn với incident, service, action và thời hạn giúp truy vết và thu hồi sau khi nhiệm vụ kết thúc.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ lọc service ở giao diện | API hoặc query trực tiếp có thể đọc dữ liệu ngoài scope | Enforce authorization tại query gateway/backend |
| Coi quyền deploy là quyền đọc log production | Developer có thể thấy dữ liệu nhạy cảm không cần thiết | Tách action và environment scope |
| Tin label project do ứng dụng tự gửi | Workload có thể gắn dữ liệu vào tenant khác | Enrich metadata từ workload identity đáng tin cậy |
| Dùng chung backend credential | Mất khả năng xác định principal và áp dụng scope | Truyền user context được xác minh tới policy layer |
| Chỉ kiểm soát log, bỏ qua trace/profile/export | Dữ liệu nhạy cảm vẫn lộ qua tín hiệu khác | Áp dụng policy trên mọi signal và data path |
| Chỉ redaction ở giao diện | Raw value vẫn nằm trong storage hoặc API khác | Redact tại source/collector trước khi lưu |
| Cho phép query time range không giới hạn | Chi phí cao và lượng dữ liệu bị lộ lớn | Time range, result, timeout và query-cost limits |
| Không audit query và export | Không điều tra được ai đã xem hoặc tải dữ liệu | Audit theo principal, scope, action và result metadata |
| Saved query kế thừa quyền người tạo | Người nhận có thể xem dữ liệu ngoài scope | Re-authorize theo người xem tại thời điểm chạy |
| JIT grant không hết hạn | Quyền incident trở thành quyền lâu dài | TTL, auto-revoke và post-incident review |
| Facet/autocomplete không kiểm tra quyền | Rò rỉ tên service hoặc sự tồn tại của dữ liệu | Scope cả metadata và aggregate response |
| Retention không đồng bộ với export/backup | Dữ liệu vẫn tồn tại ngoài query store | Quản lý lifecycle và retention cho mọi bản sao |

## Checklist trước khi mở truy cập observability

Trước khi cung cấp khả năng truy cập log và dữ liệu chẩn đoán qua IDP, nhóm platform nên xác nhận:

- resource scope theo organization/project/service/environment/resource được định nghĩa;
- metadata nguồn được xác minh từ workload identity hoặc catalog;
- role tách theo action và signal type;
- RBAC/ABAC kiểm tra principal, resource, environment, classification và context;
- authorization được thực thi ở server-side trên query, detail, autocomplete, facet, dashboard và API;
- query có giới hạn time range, result size, cost, concurrency và operator;
- dữ liệu nhạy cảm được giảm thiểu và redaction trước khi lưu;
- retention theo classification và mục đích, bao gồm export/archive/backup;
- production access và export có approval phù hợp;
- JIT/break-glass có reason, scope, expiry, auto-revoke và review;
- query, view, export, share và grant được audit;
- saved query/dashboard re-authorize theo người xem;
- collector enrichment và query gateway có ranh giới trách nhiệm rõ;
- dashboard theo dõi access denial, export, stale grant và policy violation.

Truy cập log và dữ liệu chẩn đoán an toàn giúp developer điều tra nhanh trong phạm vi trách nhiệm của mình, đồng thời bảo vệ dữ liệu của những service và team khác. Khi IDP kết hợp identity đáng tin cậy, resource scope, policy server-side, redaction, quyền tạm thời và audit đầy đủ, observability trở thành năng lực self-service có thể mở rộng mà không biến kho telemetry tập trung thành một cửa truy cập dữ liệu không giới hạn.
