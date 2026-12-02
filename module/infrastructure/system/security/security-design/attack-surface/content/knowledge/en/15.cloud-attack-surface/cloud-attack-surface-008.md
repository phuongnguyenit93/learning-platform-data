# Function endpoint: kiểm kê và bảo vệ điểm gọi hàm trên cloud

**Function endpoint** là điểm mà client, dịch vụ khác hoặc nền tảng cloud dùng để gọi một hàm chạy trên môi trường quản lý như serverless function, cloud function hoặc function-as-a-service (FaaS). Điểm gọi có thể là HTTP/HTTPS URL, API Gateway route, webhook, event subscription, queue trigger, object-storage notification, scheduler hoặc một giao diện invoke riêng của nhà cung cấp cloud.

Trong quản lý bề mặt tấn công cloud, function endpoint bao gồm cả đường vào trực tiếp và đường kích hoạt gián tiếp. Một hàm không có public URL vẫn có thể nhận sự kiện từ queue, bucket, event bus hoặc dịch vụ khác; nếu nguồn sự kiện có thể bị điều khiển, hàm vẫn có thể bị kích hoạt bằng dữ liệu không đáng tin cậy. Ngược lại, một function URL có thể được bảo vệ bằng IAM hoặc identity provider nhưng vẫn cần kiểm tra quyền ở cấp nghiệp vụ.

Kiểm kê cần xác định ai có thể invoke hàm, qua endpoint hoặc trigger nào, dữ liệu đầu vào đến từ đâu, hàm chạy với execution identity nào, có thể truy cập tài nguyên nào và kết quả được chuyển đến đâu. Cần phân biệt **quyền gọi hàm** với **quyền mà hàm có khi chạy**: caller được phép invoke không có nghĩa caller được kế thừa toàn bộ quyền của execution role, nhưng một hàm có execution role quá rộng có thể trở thành cầu nối để caller tác động đến nhiều tài nguyên hơn dự kiến.

## 1. Function endpoint trong bề mặt tấn công cloud

FaaS cho phép triển khai một đơn vị xử lý mà không cần tự quản lý máy chủ nền. Nền tảng nhận request hoặc event, cấp môi trường thực thi, chạy handler và quản lý việc mở rộng theo tải. Mô hình này giúp giảm công việc vận hành hạ tầng nhưng tạo thêm các endpoint, trigger, role, policy và tích hợp cần được kiểm soát.

Một function endpoint có thể thực hiện các hành động quan trọng:

- Trả dữ liệu khách hàng hoặc dữ liệu nội bộ qua HTTP API.
- Xử lý webhook từ đối tác hoặc nền tảng SaaS.
- Tạo, sửa hoặc xóa bản ghi trong database.
- Đọc/ghi object storage, xử lý ảnh và tài liệu.
- Tạo tài khoản, cấp quyền hoặc điều phối workflow.
- Nhận message từ queue/event bus và kích hoạt tác vụ downstream.
- Thực hiện scheduled job, đối soát, gửi thông báo hoặc xử lý thanh toán.
- Gọi API nội bộ, dịch vụ cloud hoặc hệ thống bên thứ ba.

Nếu endpoint bị cấu hình công khai ngoài ý muốn, xác thực yếu, không giới hạn tải hoặc function có quyền quá rộng, một request nhỏ có thể dẫn đến tác động trên nhiều tài nguyên. Rủi ro không chỉ đến từ mã nguồn handler; cấu hình invocation, trigger, IAM, network, secret, deployment và logging đều nằm trong phạm vi.

### 1.1. Phân biệt endpoint, trigger và function runtime

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Endpoint | Địa chỉ hoặc API để gửi request/invoke | Ai có thể gọi và từ đâu? |
| Trigger/event source | Sự kiện làm hàm chạy | Ai có thể tạo hoặc sửa sự kiện? |
| Function handler | Logic xử lý dữ liệu | Input được xác thực và kiểm tra quyền ra sao? |
| Execution identity | Danh tính hàm dùng khi truy cập dịch vụ khác | Hàm có quyền gì trong cloud? |
| Runtime/environment | Môi trường thực thi, biến môi trường và dependency | Secret, filesystem, network và tài nguyên được giới hạn thế nào? |
| Downstream integration | Database, storage, queue, API hoặc SaaS được gọi | Kết quả và quyền truy cập được kiểm soát ra sao? |

Một function có thể có nhiều trigger và nhiều phiên bản endpoint. Inventory nên ghi nhận từng đường gọi, không gộp mọi thứ thành một tên function.

## 2. Các kiểu function endpoint và trigger

### 2.1. HTTP endpoint và function URL

HTTP-triggered function nhận request qua URL do nền tảng hoặc gateway cung cấp. Endpoint có thể công khai trên Internet, chỉ truy cập qua private network hoặc được bảo vệ bằng IAM, API key, JWT/OIDC, mTLS hay cơ chế riêng của nhà cung cấp.

Các điểm cần kiểm tra:

- Endpoint có public, private hay internal-only?
- Caller được xác thực bằng cơ chế nào và danh tính được ánh xạ ra sao?
- Có route nào bỏ qua API Gateway và gọi trực tiếp function URL không?
- Method, header, path, query, body và content type được giới hạn thế nào?
- Có rate limit, quota, timeout, payload size và concurrency limit không?
- CORS được cấu hình cho origin nào và có bị nhầm với authentication không?

### 2.2. API Gateway và HTTP integration

API Gateway, ingress hoặc edge service có thể đứng trước function để xử lý routing, TLS, authentication, authorization, quota, WAF, request validation và logging. Tuy nhiên, gateway chỉ tạo ranh giới tin cậy nếu function không có đường invoke trực tiếp ngoài ý muốn và backend xác minh đúng thông tin danh tính được chuyển tiếp.

Nếu gateway thêm header như user ID, tenant ID hoặc role, cần bảo đảm client bên ngoài không thể tự gửi header cùng tên để giả mạo. Gateway phải loại bỏ hoặc ghi đè header do client cung cấp, còn function chỉ tin nguồn gọi đã được xác thực. Khi có thể, dùng context/token đã ký hoặc cơ chế identity propagation do nền tảng hỗ trợ.

### 2.3. Webhook và event-driven trigger

Webhook thường nhận request từ đối tác hoặc dịch vụ bên ngoài. Cần xác minh chữ ký, timestamp, event ID, nguồn gửi và chống replay. Không chỉ dựa vào địa chỉ IP vì nguồn có thể thay đổi hoặc request có thể đi qua proxy/CDN.

Các trigger khác gồm:

| Trigger | Ví dụ | Rủi ro cần kiểm kê |
|---|---|---|
| Queue/message | Queue, topic hoặc message broker | Message giả mạo, poison message, replay và retry loop |
| Event bus | Sự kiện thay đổi tài nguyên hoặc nghiệp vụ | Quyền publish/subscribe, event spoofing và schema không hợp lệ |
| Object storage | Upload object hoặc thay đổi metadata | Tệp độc hại, key/path không tin cậy, event lặp |
| Scheduler | Cron hoặc lịch định kỳ | Lịch bị sửa, hàm chạy sai quyền hoặc chạy trùng |
| Database change stream | Insert/update/delete event | Dữ liệu thay đổi liên tục, quyền đọc và xử lý thứ tự |
| Stream | Event stream hoặc log stream | Tốc độ cao, partition, checkpoint và dữ liệu poison |
| Cloud service integration | Auth event, audit event, notification | Quyền tạo event và trust giữa các dịch vụ |

Không có public HTTP URL không đồng nghĩa function không có attack surface. Một event source có thể nhận dữ liệu từ người dùng qua nhiều bước trung gian.

## 3. Mô hình trust boundary và đường dữ liệu

Một luồng function điển hình bắt đầu từ client hoặc event source, qua gateway/trigger, đến handler, sau đó gọi database, storage hoặc API khác. Mỗi bước có thể thay đổi danh tính, định dạng và mức độ tin cậy của dữ liệu.

```mermaid
flowchart LR
    A[Client / partner / cloud event] --> B[API Gateway hoặc event source]
    B --> C[Invocation authorization]
    C --> D[Function endpoint / handler]
    D --> E[Input validation và business authorization]
    E --> F[Execution identity / IAM role]
    F --> G[Database / storage / queue / API]
    G --> H[Response hoặc downstream event]
    D --> I[Logs, metrics và traces]
    J[Secrets manager / config] --> D
```

Cần phân biệt ít nhất ba quyết định:

1. **Invocation authorization:** ai được phép gọi function hoặc tạo trigger?
2. **Business authorization:** caller đã được xác thực có được phép thực hiện hành động trên đối tượng/tenant cụ thể không?
3. **Execution authorization:** function được phép truy cập tài nguyên cloud nào khi chạy?

Một request có thể vượt qua invocation policy nhưng vẫn không có quyền đọc tài khoản hoặc sửa bản ghi cụ thể. Tương tự, function có thể được gọi hợp lệ nhưng execution role lại có quyền đọc toàn bộ bucket hoặc ghi vào nhiều database không cần thiết. Ba lớp cần được đánh giá riêng.

### 3.1. Direct invoke và indirect invoke

Direct invoke xảy ra khi client gọi function URL hoặc API trực tiếp. Indirect invoke xảy ra khi một dịch vụ khác tạo event, message hoặc job để nền tảng kích hoạt function. Với mỗi trigger, ghi nhận principal có quyền publish, quyền cấu hình subscription và khả năng gửi payload.

Nếu một function nhận sự kiện từ nhiều nguồn, cần xác định nguồn nào được phép tạo event và schema nào được chấp nhận. Không mặc định mọi event có cùng độ tin cậy chỉ vì chúng đến từ cùng một event bus hoặc tài khoản cloud.

## 4. Kiểm kê function và endpoint

Inventory nên có một bản ghi cho từng function cùng một bản ghi riêng cho mỗi endpoint/trigger nếu chúng có policy hoặc nguồn dữ liệu khác nhau.

| Nhóm | Trường nên ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Function ID, tên, account/project/subscription, region | Hàm nằm ở đâu và thuộc môi trường nào? |
| Endpoint | URL, route, method, protocol, visibility | Có thể gọi qua đường nào? |
| Trigger | HTTP, queue, event bus, storage, schedule, stream | Sự kiện nào kích hoạt hàm? |
| Caller | User, service principal, workload identity, partner | Ai có quyền invoke/publish? |
| Invocation policy | IAM/resource policy, gateway authorizer, function key | Quyền gọi được áp dụng ở đâu? |
| Runtime | Language, runtime version, architecture, timeout, memory | Hàm chạy trong môi trường nào? |
| Code/dependency | Artifact, source repo, package, build identity | Mã và thư viện đến từ đâu? |
| Execution identity | Role/service account/managed identity | Hàm có quyền gì khi chạy? |
| Network | VPC/VNet, subnet, egress, private endpoint | Hàm có thể kết nối đến đâu? |
| Data | Request schema, event schema, PII, classification | Dữ liệu đầu vào và đầu ra là gì? |
| Secrets/config | Secret references, env vars, config source | Thông tin nhạy cảm được lấy và bảo vệ thế nào? |
| Downstream | Database, bucket, queue, API, SaaS | Hàm có thể tác động đến hệ thống nào? |
| Abuse controls | Rate limit, quota, concurrency, payload size | Có thể bị lạm dụng để tạo tải hoặc chi phí không? |
| Observability | Logs, metrics, traces, audit, alert | Có thể phát hiện và điều tra không? |
| Ownership/lifecycle | Owner, state, version, alias, review date | Ai chịu trách nhiệm và hàm còn cần thiết không? |

Nếu trường chưa xác minh, ghi `unknown` hoặc `pending-validation` và giao owner kiểm tra. Không suy luận endpoint là private chỉ vì URL khó đoán hoặc không được hiển thị trên giao diện.

## 5. Invocation permission và execution role

Đây là hai quyền khác nhau và thường bị nhầm lẫn.

**Invocation permission** xác định principal nào được gọi function. Quyền có thể đến từ identity policy của caller, resource-based policy của function, API Gateway authorizer, private endpoint policy hoặc cơ chế tương đương của nhà cung cấp.

**Execution role** là danh tính mà function sử dụng khi truy cập database, object storage, queue, secret manager, logging hoặc dịch vụ cloud khác. Execution role không nên có quyền rộng hơn nhu cầu thực tế của handler.

### 5.1. Những lỗi cấu hình thường gặp

- Cho phép anonymous/public invoke dù chức năng chỉ dành cho người dùng đăng nhập.
- Resource policy cho phép principal hoặc account quá rộng.
- API Gateway có auth nhưng function URL vẫn cho phép gọi trực tiếp.
- Caller có thể invoke function quản trị chỉ bằng API key dùng chung.
- Execution role có quyền `*` hoặc quyền quản trị toàn account/project.
- Nhiều function không liên quan dùng chung một role lớn.
- Function có thể đọc secret hoặc bucket không cần thiết.
- Quyền publish event cho phép nguồn không tin cậy kích hoạt function nhạy cảm.

### 5.2. Nguyên tắc cấp quyền

- Cấp quyền invoke cho principal, route và function cụ thể.
- Tách quyền giữa dev, staging và production.
- Dùng execution role riêng theo function hoặc nhóm chức năng có cùng nhu cầu.
- Chỉ cấp action và resource cần thiết; giới hạn resource ARN/ID, project, bucket, queue hoặc secret cụ thể.
- Dùng condition theo source, VPC endpoint, organization, tenant hoặc context khi nền tảng hỗ trợ và điều kiện có thể xác minh.
- Rà soát cả identity-based policy và resource-based policy vì quyết định truy cập có thể phụ thuộc cả hai.
- Thu hồi trigger, role và permission khi function ngừng sử dụng.

Không dùng tên URL bí mật hoặc function key dài hạn như biện pháp duy nhất để bảo vệ API nhạy cảm. API key có thể hữu ích cho nhận diện client và quota, nhưng không thay thế xác thực người dùng và authorization theo đối tượng.

## 6. Xác thực và phân quyền cho HTTP function

### 6.1. Authentication tại gateway hoặc handler

Có thể xác thực bằng OIDC/OAuth 2.0, JWT, mTLS, cloud IAM hoặc cơ chế identity provider được phê duyệt. Cần xác minh chữ ký hoặc introspection theo thiết kế, issuer, audience, expiry, token type và scope. Không chỉ giải mã JWT rồi tin các claim.

Nếu gateway đã xác thực, function chỉ nên tin identity context khi đường gọi trực tiếp đã bị giới hạn và dữ liệu context không thể bị client giả mạo. Nếu function URL vẫn công khai, request có thể bỏ qua gateway và gửi header giả. Hãy kiểm tra invocation permission và network path thực tế.

### 6.2. Authorization theo đối tượng và tenant

Sau khi xác thực caller, handler vẫn phải kiểm tra caller có quyền trên từng đối tượng. Ví dụ, người dùng có scope `documents.read` chưa chắc được phép đọc mọi tài liệu. Server phải kiểm tra owner, tenant, ACL, classification và trạng thái tài nguyên.

Không tin `tenant_id`, `user_id`, `role`, `owner` hoặc `is_admin` do request body/header tự khai báo. Lấy danh tính từ token/context đã xác minh, sau đó đối chiếu quyền với dữ liệu server-side. Kiểm tra cả đường đọc, ghi, xóa, export và thao tác bulk.

### 6.3. CORS không phải authentication

CORS quy định trình duyệt có được cho phép JavaScript từ origin khác đọc response hay không. CORS không chặn mọi client ngoài trình duyệt, không xác thực caller và không thay thế authorization. Không đặt `Access-Control-Allow-Origin: *` kèm credential cho API chứa dữ liệu nhạy cảm. Chỉ allowlist origin thực sự cần thiết và xác minh cookie/credential policy phù hợp.

### 6.4. Request validation

Định nghĩa schema cho method, path, query, header và body. Giới hạn kích thước, kiểu dữ liệu, độ dài, số phần tử, enum và nested depth. Từ chối content type không hỗ trợ và xử lý lỗi theo cách không tiết lộ stack trace hoặc thông tin nội bộ.

Validation cú pháp không thay thế business validation. Một ID có định dạng hợp lệ vẫn có thể thuộc tenant khác; một số tiền hợp lệ về kiểu vẫn có thể vượt hạn mức hoặc không phù hợp với trạng thái giao dịch.

## 7. Webhook và bảo vệ event trigger

Webhook và event trigger thường nhận dữ liệu từ nguồn bên ngoài hoặc dịch vụ khác. Xác minh nguồn và tính toàn vẹn trước khi thực hiện hành động.

Các kiểm soát cần xem xét:

- Xác minh chữ ký HMAC hoặc chữ ký bất đối xứng theo giao thức của nhà cung cấp.
- So sánh timestamp với cửa sổ thời gian chấp nhận để giảm replay.
- Dùng event ID/idempotency key để phát hiện sự kiện lặp.
- Kiểm tra issuer, tenant, event type và schema version.
- Xác minh nguồn publish bằng IAM/resource policy hoặc workload identity.
- Không tin tên bucket, object key, queue message attribute hoặc header nếu chưa xác thực nguồn.
- Giới hạn kích thước payload, số event và tốc độ gửi.
- Xử lý thứ tự sự kiện, retry và duplicate theo trạng thái nghiệp vụ.
- Dùng dead-letter queue hoặc failure destination để cách ly message lỗi.

Không chỉ dựa vào allowlist IP cho webhook nếu nhà cung cấp có IP thay đổi. Nếu dùng IP allowlist, kết hợp xác minh chữ ký và kiểm tra request ở tầng ứng dụng.

### 7.1. Poison message và retry loop

Một message lỗi có thể được gửi lại nhiều lần và kích hoạt function liên tục. Cần có retry limit, backoff, visibility timeout/acknowledgement phù hợp, dead-letter queue và quy trình replay có kiểm soát. Không tự động replay toàn bộ dead-letter queue vào production khi chưa phân loại nguyên nhân và kiểm tra idempotency.

### 7.2. Object storage trigger

Nếu function xử lý object mới tải lên, xác minh bucket/container, prefix, event source và quyền tạo object. Kiểm tra object version, size, content type, metadata và key path. Tránh vòng lặp khi function ghi output vào cùng prefix đang kích hoạt chính nó; tách input/output bucket hoặc prefix và áp dụng filter rõ ràng.

## 8. Bảo vệ dữ liệu đầu vào và mã handler

Function endpoint cần coi mọi request/event là dữ liệu không đáng tin cậy trừ khi nguồn và integrity đã được xác minh. Handler nên thực hiện validation, authorization và giới hạn tài nguyên trước khi gọi downstream.

Các nhóm rủi ro thường gặp:

- **Injection:** SQL/NoSQL, command, template, search query hoặc expression injection.
- **SSRF:** URL hoặc hostname do người dùng cung cấp khiến function gọi metadata service, private API hoặc endpoint nội bộ.
- **Path/object confusion:** object key, file path hoặc tên tài nguyên có thể thoát khỏi phạm vi được phép.
- **Deserialization:** dữ liệu serialized hoặc event object không được tin cậy có thể kích hoạt logic nguy hiểm.
- **Mass assignment:** request map trực tiếp vào object/model làm thay đổi field nhạy cảm.
- **Business logic abuse:** gọi lặp, thay đổi thứ tự, vượt hạn mức hoặc bỏ qua bước phê duyệt.
- **Sensitive data exposure:** response, exception, trace hoặc log trả dữ liệu nội bộ.

Biện pháp:

- Dùng parameterized query và API có cấu trúc; không ghép input vào command hoặc query language.
- Với URL do người dùng gửi, dùng allowlist hostname/scheme, chặn địa chỉ loopback, link-local và private range theo yêu cầu nghiệp vụ; kiểm tra DNS resolution và redirect để giảm DNS rebinding/SSRF.
- Không cho phép function truy cập metadata endpoint hoặc private service không cần thiết; dùng network egress policy và cơ chế bảo vệ metadata của nền tảng.
- Map request vào DTO/schema cho phép; không bind trực tiếp toàn bộ body vào entity nhạy cảm.
- Kiểm tra quyền ở server cho từng đối tượng và từng hành động.
- Chuẩn hóa lỗi và không trả stack trace, secret, internal URL hoặc raw exception.
- Dùng idempotency cho hành động có tác động và ghi audit theo request/event ID.

## 9. Network boundary, egress và private connectivity

Function chạy trong cloud không mặc nhiên được cô lập khỏi mạng nội bộ. Tùy cấu hình, function có thể truy cập Internet, VPC/VNet, private endpoint, database, metadata service hoặc dịch vụ nội bộ. Cần kiểm kê cả ingress lẫn egress.

Các câu hỏi cần trả lời:

- Function có gắn VPC/VNet hoặc subnet nào?
- Ingress có thể đến từ Internet, gateway, private endpoint hay service identity nào?
- Egress có đi Internet trực tiếp, qua NAT, firewall, proxy hay service endpoint không?
- Function có thể truy cập database, cache, admin port, metadata endpoint hoặc control plane nào?
- DNS resolver và route table có cho phép truy cập tài nguyên ngoài phạm vi không?
- Có network policy/security group kiểm soát theo function hoặc nhóm function không?
- Private endpoint có policy giới hạn principal và resource không?

Chỉ gắn function vào VPC không tự động làm endpoint private. Ingress và egress là hai hướng khác nhau; một function có thể nhận request công khai nhưng chỉ kết nối downstream qua mạng riêng. Cần kiểm tra cấu hình endpoint/gateway riêng với subnet/network attachment.

### 9.1. Egress control

Function bị khai thác có thể dùng quyền mạng của nó để truy cập hệ thống khác hoặc gửi dữ liệu ra ngoài. Giới hạn egress theo destination và port cần thiết, dùng proxy/firewall hoặc service endpoint khi phù hợp, theo dõi DNS/HTTP outbound và không cho phép truy cập mọi mạng nội bộ nếu không cần.

### 9.2. Metadata service và credential runtime

Một số nền tảng cung cấp credential tạm thời hoặc metadata cho runtime. Không để endpoint có thể truy cập metadata bị phơi ra thông qua SSRF hoặc proxy tùy ý. Dùng cơ chế bảo vệ metadata của nền tảng, giới hạn network path và không chuyển credential runtime vào log hoặc response. Ưu tiên workload identity/managed identity thay cho credential tĩnh trong biến môi trường.

## 10. Secrets, environment và dữ liệu nhạy cảm

Function thường cần secret để gọi database, API hoặc dịch vụ bên thứ ba. Secret có thể được cấu hình qua environment variable, secret manager, mounted file hoặc runtime identity. Cần ghi nhận nguồn secret, quyền đọc, rotation và phạm vi sử dụng.

Nguyên tắc:

- Ưu tiên secret manager và workload identity; tránh hard-code secret trong source, package hoặc container image.
- Tách secret theo function, môi trường và downstream service.
- Chỉ cấp quyền đọc secret cụ thể; không cho execution role đọc toàn bộ vault.
- Xoay vòng credential, thu hồi secret cũ và kiểm tra phiên bản đang được sử dụng.
- Không log environment dump, request authorization header, token hoặc secret value.
- Hạn chế dữ liệu nhạy cảm được đưa vào event payload và function context.
- Xác định retention và quyền truy cập đối với temporary storage, `/tmp`, cache và execution logs.

Environment variable không phải kho bí mật tự động. Nếu runtime hoặc log có thể hiển thị cấu hình, cần giới hạn ai được xem function configuration và deployment artifact. Không đưa secret vào URL query string vì URL có thể xuất hiện trong log, browser history hoặc telemetry.

## 11. Resource exhaustion, concurrency và chi phí cloud

Serverless có thể tự mở rộng khi tải tăng. Đây là lợi thế về khả năng đáp ứng nhưng cũng tạo rủi ro về chi phí, downstream overload và cạn kiệt quota. Một endpoint công khai không giới hạn có thể bị gọi lặp để làm tăng invocation, compute, log, egress hoặc chi phí dịch vụ phụ thuộc.

Các giới hạn nên có:

- Request body/payload size và số phần tử trong event.
- Timeout và thời gian xử lý tối đa.
- Memory, CPU, ephemeral storage và file descriptor theo runtime.
- Reserved/provisioned concurrency hoặc giới hạn invocation tương ứng.
- Rate limit, quota và burst control ở gateway hoặc trigger.
- Số message xử lý đồng thời và batch size.
- Retry count, backoff và dead-letter threshold.
- Database connection pool, downstream concurrency và circuit breaker.
- Chi phí theo tenant/client và cảnh báo bất thường.

Giới hạn function concurrency không thay thế rate limit theo caller. Nếu một function gọi database, concurrency lớn có thể làm cạn connection pool hoặc ảnh hưởng workload khác. Cần phối hợp quota ở gateway, function và downstream.

## 12. Runtime, dependency và chuỗi cung ứng triển khai

Function thường được triển khai từ package, artifact hoặc container image. Dependency bị xâm phạm hoặc pipeline build không đáng tin cậy có thể đưa mã độc vào endpoint hợp lệ.

Kiểm soát cần xem xét:

- Runtime/language version còn được hỗ trợ và có quy trình cập nhật.
- Dependency được pin/version lock, rà soát lỗ hổng và nguồn package.
- Build artifact có checksum/provenance và được lưu trong registry đáng tin cậy.
- CI/CD identity có quyền tối thiểu, không dùng credential cá nhân hoặc admin rộng.
- Quyền deploy và quyền invoke được tách biệt.
- Production deployment cần approval phù hợp, audit và rollback.
- Container image/base image được scan, ký hoặc xác minh theo chính sách.
- Function version/alias/revision được quản lý; không deploy code mới mà không biết endpoint nào đang trỏ đến version đó.
- Secret không được đóng gói trong artifact, source map hoặc build log.

### 12.1. Version và alias

Một function có thể có nhiều version hoặc alias, ví dụ stable, canary và production. Endpoint hoặc trigger có thể trỏ đến alias khác nhau. Inventory cần ghi nhận version thực sự được gọi, cách chuyển traffic và khả năng rollback. Một version cũ vẫn có thể tồn tại và được invoke nếu permission hoặc route chưa bị thu hồi.

## 13. Logging, audit và giám sát

Log cần giúp truy vết request/event từ nguồn đến function và downstream mà không làm lộ credential hoặc payload nhạy cảm.

Các trường nên ghi nhận:

- Function ID, version/alias, region và environment.
- Request ID, trace ID, event ID hoặc idempotency key.
- Caller principal, source type và authentication result đã được chuẩn hóa.
- Route/method hoặc event type, tenant đã xác minh và policy decision.
- Thời gian xử lý, memory/CPU nếu có, cold start, timeout và retry count.
- Downstream dependency, latency, error category và kết quả nghiệp vụ.
- Execution role hoặc service identity theo dạng định danh, không phải credential.
- Thay đổi cấu hình endpoint, trigger, IAM, network, secret reference và deployment.

Không ghi access token, function key, webhook secret, mật khẩu, toàn bộ request body hoặc dữ liệu cá nhân nếu không cần. Với log cần giữ payload để điều tra, dùng redaction, encryption, access control, retention và quy trình phê duyệt riêng.

Các cảnh báo hữu ích:

- Endpoint hoặc function chuyển từ private/authenticated sang public/anonymous.
- Invocation tăng đột biến hoặc đến từ caller/region không dự kiến.
- Tỷ lệ authentication failure, authorization denial hoặc schema rejection tăng.
- Function timeout, concurrency, retry hoặc cost vượt ngưỡng.
- Execution role hoặc resource policy được mở rộng.
- Function bắt đầu truy cập secret, bucket, database hoặc network destination mới.
- Dead-letter queue tăng hoặc cùng event ID được xử lý lặp.
- Deployment mới thay đổi runtime, dependency, handler hoặc version routing.
- Function bị gọi từ đường trực tiếp ngoài API Gateway dự kiến.

## 14. Kiểm thử function endpoint có phạm vi

Kiểm thử cần xác định account/project/subscription, region, function, endpoint, trigger, tenant, môi trường và hành động được phép. Dùng function/test endpoint, principal và dữ liệu giả lập; tránh gửi tải lớn hoặc event có thể gây giao dịch thật.

Các bước xác minh phù hợp:

1. Đối chiếu endpoint/trigger với inventory và xác nhận public/private visibility.
2. Kiểm tra invocation permission bằng principal được phép và principal không được phép.
3. Xác minh function URL không thể bypass gateway nếu policy yêu cầu mọi request phải qua gateway.
4. Kiểm tra JWT/OIDC/mTLS/IAM validation, issuer, audience, expiry và scope theo thiết kế.
5. Dùng hai tenant thử nghiệm để xác minh object-level và tenant authorization.
6. Kiểm tra schema, content type, payload size, method và field không được phép.
7. Kiểm tra webhook signature, timestamp, replay và duplicate event bằng fixture vô hại.
8. Xác minh execution role chỉ truy cập tài nguyên cần thiết; thử quyền bị từ chối trong môi trường thử nghiệm.
9. Kiểm tra egress, SSRF protections và khả năng truy cập metadata/private endpoint trong phạm vi được phê duyệt.
10. Mô phỏng timeout, downstream failure, retry và dead-letter handling.
11. Xác minh rate limit, concurrency và quota không gây overload downstream.
12. Kiểm tra log/trace không chứa token, secret hoặc payload nhạy cảm.
13. Xác minh version/alias, rollback và thu hồi permission của endpoint cũ.

Không thử gọi function của account hoặc tenant ngoài phạm vi. Không dùng webhook thật để kích hoạt thanh toán, gửi thông báo hàng loạt hoặc thay đổi production data. Với kiểm tra resource limit, dùng ngưỡng thấp trong staging và xác nhận downstream đã được bảo vệ.

## 15. Ưu tiên phát hiện và biện pháp xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| HTTP function public/anonymous ngoài nhu cầu | Người ngoài có thể invoke và tạo tải hoặc gọi nghiệp vụ | Giới hạn invocation, thêm auth và gateway phù hợp |
| Gateway có auth nhưng function URL gọi trực tiếp được | Bypass lớp xác thực, rate limit hoặc WAF | Khóa direct invoke hoặc áp dụng cùng policy ở function |
| Chỉ kiểm tra API key/function key | Key bị lộ có thể cho phép gọi mà không có user authorization | Dùng identity auth và quyền theo đối tượng; key chỉ là lớp client/quota nếu phù hợp |
| Execution role quá rộng | Khai thác handler có thể tác động nhiều tài nguyên cloud | Tách role và thu hẹp action/resource |
| Caller-controlled tenant/user ID | Truy cập dữ liệu chéo tenant hoặc đối tượng | Lấy identity từ context xác minh và kiểm tra ACL server-side |
| Webhook không xác minh chữ ký/replay | Event giả hoặc lặp có thể kích hoạt hành động | Signature, timestamp, event ID và idempotency |
| CORS được coi là authentication | Client ngoài browser vẫn gọi được endpoint | Xác thực và authorization độc lập với CORS |
| Function có egress rộng và nhận URL tùy ý | SSRF hoặc truy cập dịch vụ nội bộ | Destination allowlist, network egress control và URL validation |
| Không giới hạn concurrency/timeout/payload | Resource exhaustion, chi phí tăng và downstream overload | Quota, rate limit, concurrency, timeout và payload cap |
| Secret hard-code hoặc env đọc quá rộng | Lộ credential qua artifact, config hoặc log | Secret manager, workload identity và quyền đọc cụ thể |
| Retry không giới hạn hoặc không idempotent | Giao dịch lặp, queue backlog và chi phí tăng | Retry policy, idempotency và dead-letter queue |
| Runtime/dependency hết hỗ trợ | Tăng nguy cơ khai thác lỗ hổng đã biết | Nâng cấp runtime, pin dependency và kiểm tra artifact |
| Function version cũ vẫn invoke được | Code lỗi thời hoặc quyền cũ tiếp tục hoạt động | Rà soát route/alias và thu hồi endpoint/permission không dùng |

Ưu tiên cao khi endpoint công khai có thể thay đổi dữ liệu nhạy cảm, execution role có quyền rộng, gateway có thể bị bypass hoặc trigger có thể được tạo bởi principal không đáng tin. Một endpoint public không tự động là lỗ hổng nếu authentication, authorization, rate limit và business controls được thiết kế phù hợp; cần đánh giá theo tác động thực tế.

## 16. Ví dụ bản ghi function endpoint

Ví dụ dưới đây mô tả một HTTP function xử lý yêu cầu đọc hồ sơ khách hàng qua API Gateway. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
function_endpoint:
  id: FUNC-CUSTOMER-READ-001
  service: customer-profile-api
  cloud:
    provider: cloud-provider
    account_or_project: production-account
    region: primary-region
  function:
    name: get-customer-profile
    runtime: supported-runtime-version
    handler: application.handler
    version: production-alias
    timeout: policy-defined
    memory: policy-defined
  endpoint:
    type: http-api-integration
    route: GET /v1/customers/{customer_id}
    visibility: public-through-gateway
    direct_function_invoke: disabled
  invocation:
    caller: authenticated-api-client
    authentication: oidc-jwt
    issuer: configured-trusted-issuer
    audience: customer-profile-api
    required_scope: customers.read
  authorization:
    tenant_source: verified-identity-context
    object_level_acl: enforced
    sensitive_fields: allowlisted
  execution_identity:
    role: customer-profile-reader
    permissions:
      - read-customer-profile-records
      - write-application-logs
    broad_admin_access: prohibited
  network:
    ingress: api-gateway-only
    egress: required-private-services-only
    metadata_access: restricted
  secrets:
    source: managed-secret-store
    secret_scope: function-specific
    values_in_logs: prohibited
  abuse_controls:
    rate_limit: per-client-and-tenant
    max_payload: policy-defined
    concurrency: policy-defined
    timeout_and_retry: bounded
  observability:
    request_id: enabled
    audit: enabled
    sensitive_payload_logging: disabled
  ownership:
    owner_team: customer-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: gateway-route-function-policy-and-runtime-config
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra direct function invoke thực sự bị khóa, gateway là đường gọi duy nhất, token được xác minh đúng issuer/audience/scope, `customer_id` được kiểm tra theo tenant/ACL và execution role chỉ có quyền đọc đúng tài nguyên. Các trường `policy-defined` cần được đối chiếu với cấu hình thực tế.

## 17. Ví dụ handler HTTP với kiểm tra đầu vào và quyền

Ví dụ Python dưới đây minh họa cấu trúc xử lý; hàm xác minh token và truy vấn dữ liệu được giả định là thành phần đã triển khai bằng thư viện/SDK được duy trì. Không tự giải mã JWT rồi tin claim.

```python
def handler(event, context):
    request_id = context.request_id

    # Verify token signature, issuer, audience, expiry and scopes
    # with the configured identity provider or trusted gateway context.
    principal = verify_authenticated_principal(event)
    if principal is None:
        return response(401, {"error": "unauthorized"})

    if "customers.read" not in principal.scopes:
        return response(403, {"error": "forbidden"})

    customer_id = validate_customer_id(
        event.get("pathParameters", {}).get("customer_id")
    )
    if customer_id is None:
        return response(400, {"error": "invalid_request"})

    # Authorization is checked against server-side ownership/ACL data.
    if not can_read_customer(principal, customer_id):
        return response(404, {"error": "not_found"})

    profile = load_minimal_customer_profile(customer_id)
    log_access(request_id, principal.subject, customer_id)

    return response(200, serialize_allowed_profile_fields(profile))
```

Trong triển khai thực tế, `verify_authenticated_principal`, `can_read_customer`, truy vấn và logging phải dùng cơ chế đã được tổ chức phê duyệt. Không đưa token hoặc toàn bộ event vào log. Trả `404` hay `403` cho đối tượng không được phép cần nhất quán với chính sách chống enumeration của ứng dụng.

## 18. Vòng đời và quản lý ngoại lệ

Function endpoint thường được tạo nhanh qua infrastructure-as-code hoặc console, sau đó ít được rà soát khi chức năng thay đổi. Cần đưa inventory vào quy trình tạo, phát hành, thay đổi và ngừng function.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định mục đích, owner, endpoint, trigger, account/project và dữ liệu.
2. **Phân loại:** đánh giá visibility, loại caller, dữ liệu và hành động nghiệp vụ.
3. **Thiết kế:** chọn auth, authorization, execution role, network, secret và abuse controls.
4. **Rà soát:** kiểm tra code, dependency, policy, trigger, route và downstream.
5. **Phê duyệt:** xác nhận public access, quyền rộng, ngoại lệ và tích hợp bên ngoài.
6. **Triển khai:** version hóa code/config, audit và kiểm tra endpoint thực tế.
7. **Vận hành:** theo dõi invocation, error, latency, cost, role và event source.
8. **Rà soát định kỳ:** kiểm tra caller, permission, secret, runtime và trigger còn cần thiết.
9. **Ngừng sử dụng:** xóa route/trigger, thu hồi invoke permission, role và secret, sau đó xác minh không còn đường gọi.

Ngoại lệ cần có owner, lý do, endpoint/function cụ thể, principal, thời hạn, kiểm soát thay thế và audit. Không để cờ public/anonymous hoặc quyền admin tồn tại vô thời hạn chỉ vì một lần kiểm thử hay migration.

Các thay đổi cần kích hoạt rà soát gồm public URL mới, trigger mới, API Gateway route mới, execution role mở rộng, secret mới, runtime/dependency thay đổi, egress mở rộng, version/alias chuyển hướng và thêm downstream integration.

## 19. Checklist kiểm kê function endpoint

- [ ] Đã liệt kê HTTP URL, API Gateway route, webhook và mọi event trigger.
- [ ] Đã phân biệt direct invoke với indirect invoke.
- [ ] Mỗi endpoint/trigger có caller, owner, environment, region và visibility.
- [ ] Invocation permission được giới hạn theo principal và function cụ thể.
- [ ] Không có đường direct invoke bypass gateway ngoài thiết kế.
- [ ] Authentication xác minh issuer, audience, expiry, token type và scope phù hợp.
- [ ] Authorization được kiểm tra theo tenant, đối tượng và hành động ở server.
- [ ] CORS không bị dùng thay authentication hoặc authorization.
- [ ] Webhook/event có signature, timestamp, replay protection và idempotency.
- [ ] Event schema, payload size, retry và dead-letter policy được xác định.
- [ ] Execution role/service account riêng và có quyền tối thiểu.
- [ ] Network ingress/egress, VPC/VNet, private endpoint và metadata access được rà soát.
- [ ] Secret lấy từ secret manager/workload identity và không nằm trong artifact/log.
- [ ] Input được validate; injection, SSRF, deserialization và mass assignment được xem xét.
- [ ] Timeout, memory, payload, concurrency, rate limit và quota được giới hạn.
- [ ] Runtime, dependency, artifact, build identity và deployment approval được quản lý.
- [ ] Version/alias cũ và permission không còn dùng được thu hồi.
- [ ] Log, audit, trace và alert không làm lộ dữ liệu nhạy cảm.
- [ ] Kiểm thử dùng principal, account, region và dữ liệu trong phạm vi được phê duyệt.
- [ ] Ngoại lệ public access, role rộng hoặc trigger bên ngoài có owner và thời hạn.

## Kết luận

Function endpoint là bề mặt gọi vào cloud function, bao gồm HTTP URL, API Gateway, webhook và trigger dựa trên event. Kiểm kê cần tách quyền invoke khỏi execution role, theo dõi direct và indirect invocation, xác minh danh tính caller, quyền theo tenant/đối tượng và dữ liệu đầu vào. Kết hợp gateway policy, IAM tối thiểu, network egress control, secret manager, giới hạn concurrency, xử lý event idempotent và logging an toàn giúp giảm nguy cơ function trở thành cầu nối từ endpoint công khai đến tài nguyên cloud nội bộ. Quản lý version, trigger, permission và ngoại lệ theo vòng đời bảo đảm mọi đường gọi đều có owner, phạm vi và bằng chứng kiểm soát.
