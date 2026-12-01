# Cấp danh tính, kết nối và quyền sử dụng tài nguyên cho ứng dụng

Ứng dụng trong một tổ chức hiếm khi hoạt động độc lập. Một API có thể cần gọi dịch vụ thanh toán, đọc database, ghi message vào queue, lấy secret, tải artifact hoặc gửi telemetry tới nền tảng quan sát. Để những tương tác này hoạt động an toàn, mỗi ứng dụng cần danh tính có thể xác minh, đường kết nối phù hợp và quyền truy cập được giới hạn theo mục đích.

Internal Developer Platform (IDP) có thể cung cấp các năng lực này dưới dạng dịch vụ phụ trợ dùng chung. Thay vì để mỗi nhóm tự tạo tài khoản kỹ thuật, quản lý key, mở firewall và cấu hình quyền theo cách riêng, đội nền tảng cung cấp các API, workflow và thành phần đã được chuẩn hóa. Nhóm phát triển khai báo ứng dụng cần kết nối tới đâu và thực hiện hành động gì; IDP xác minh owner, môi trường, policy và cấp các liên kết hoặc quyền cần thiết.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, cấp danh tính, kết nối và quyền sử dụng tài nguyên là ba trách nhiệm liên quan nhưng khác nhau. Danh tính trả lời ứng dụng là ai; kết nối xác định ứng dụng có thể giao tiếp với thành phần nào; authorization xác định ứng dụng được phép làm gì trên thành phần đó. Kết hợp ba lớp giúp nền tảng hỗ trợ service-to-service communication mà không phát tán bí mật dùng chung hoặc mở quyền quá rộng.

## 1. Ba năng lực nền tảng cần cung cấp

### 1.1. Danh tính workload

Danh tính workload (workload identity) là danh tính được gán cho một ứng dụng, job hoặc tiến trình tự động. Danh tính này giúp hệ thống khác xác minh caller mà không phải dựa vào tên máy, địa chỉ IP hoặc một mật khẩu được chia sẻ.

Một workload identity nên gắn với các thuộc tính ổn định như service ID, môi trường, namespace, workload hoặc pipeline. Ví dụ, `invoice-api` trong production và `invoice-api` trong staging cần có danh tính phân biệt để quyền staging không tự động áp dụng cho production.

### 1.2. Kết nối giữa các dịch vụ

Kết nối (connectivity) xác định đường giao tiếp giữa consumer và provider. Nó bao gồm discovery, DNS hoặc endpoint, routing, network policy, TLS, service mesh hoặc API gateway tùy kiến trúc.

Có đường mạng tới một endpoint không có nghĩa ứng dụng được phép sử dụng API hoặc dữ liệu phía sau. Network connectivity là một lớp kiểm soát; xác thực và authorization ở lớp ứng dụng vẫn cần được thực hiện.

### 1.3. Quyền sử dụng tài nguyên

Quyền tài nguyên (resource authorization) xác định workload được phép thực hiện hành động nào trên database, object storage, queue, cloud API hoặc dịch vụ khác. Quyền nên được cấp theo resource, action, environment và thời hạn cần thiết.

Ví dụ, `invoice-api` có thể được phép đọc và ghi schema hóa đơn trong database production, nhưng không được quản trị toàn bộ database instance hoặc đọc schema của dịch vụ khác. Một worker có thể được phép consume từ queue cụ thể nhưng không có quyền tạo hoặc xóa mọi queue trong broker.

Ba năng lực thường được điều phối cùng nhau trong một workflow nhưng cần có nguồn dữ liệu, policy và audit riêng. Tách chúng giúp điều tra lỗi và giới hạn quyền chính xác hơn.

## 2. Vì sao nên cung cấp dưới dạng dịch vụ phụ trợ dùng chung?

Nếu mỗi nhóm tự xây dựng identity, kết nối và cấp quyền, tổ chức thường gặp nhiều biến thể khó quản lý: service account dùng chung, token dài hạn, firewall rule không có owner, quyền database rộng, certificate hết hạn và không có quy trình thu hồi thống nhất.

Dịch vụ phụ trợ dùng chung (shared platform services) tạo ra một cách tiếp cận nhất quán:

- Một quy trình đăng ký service và workload identity có định danh ổn định.
- Một nơi quản lý trust, certificate, token và secret theo policy.
- Một cách khai báo quan hệ consumer-provider và yêu cầu kết nối.
- Một cơ chế cấp quyền tài nguyên dựa trên role hoặc policy được kiểm soát.
- Một workflow cấp, gia hạn, thu hồi và kiểm tra trạng thái.
- Một mô hình audit liên kết yêu cầu với danh tính và hành động thực tế.
- Một catalog giúp người dùng khám phá dịch vụ, endpoint, owner và điều kiện sử dụng.

Lợi ích không chỉ là giảm thao tác. Nền tảng có thể áp dụng tiêu chuẩn bảo mật nhất quán, phát hiện quyền dư thừa, giảm thời gian onboarding và hỗ trợ thay đổi credential hoặc endpoint mà không yêu cầu từng nhóm tự thiết kế lại.

Shared service cũng tạo ra trách nhiệm vận hành tập trung. Đội nền tảng phải duy trì độ sẵn sàng, khả năng mở rộng, backward compatibility, quy trình hỗ trợ và cách xử lý khi thành phần phụ trợ gặp sự cố.

## 3. Mô hình danh tính cho ứng dụng

### 3.1. Phân biệt service identity và user identity

User identity đại diện cho một con người. Service identity hoặc workload identity đại diện cho một ứng dụng hay tiến trình tự động. Không nên dùng danh tính cá nhân của người tạo dịch vụ làm danh tính runtime cho ứng dụng.

Nếu `invoice-api` sử dụng token của một nhân viên để gọi database, quyền của ứng dụng sẽ phụ thuộc vào vòng đời tài khoản cá nhân đó. Khi nhân viên chuyển nhóm hoặc rời tổ chức, ứng dụng có thể mất quyền hoặc tiếp tục sử dụng một credential không phù hợp. Workload identity tách vòng đời của ứng dụng khỏi vòng đời nhân sự.

### 3.2. Định danh ổn định

Một workload identity nên được liên kết với các định danh được quản lý:

- `service_id`: dịch vụ trong service catalog.
- `environment_id`: môi trường mà workload đang chạy.
- `workload_id`: deployment, job hoặc component cụ thể nếu cần phân biệt.
- `namespace` hoặc project: phạm vi chạy trong nền tảng.
- `owner_team`: nhóm chịu trách nhiệm.
- `issuer` và `subject`: thông tin danh tính do hệ thống tin cậy phát hành.

Không nên dùng IP address hoặc hostname làm định danh chính vì chúng có thể thay đổi khi scale, reschedule hoặc chuyển vùng. Các thuộc tính runtime có thể được dùng làm điều kiện xác minh, nhưng cần liên kết với service và environment ID ổn định.

### 3.3. Một dịch vụ có thể có nhiều identity

Một ứng dụng có thể gồm API server, worker, migration job và scheduled task. Nếu các thành phần có nhu cầu truy cập khác nhau, nên cấp identity riêng cho từng workload class. API server có thể cần đọc/ghi database; migration job có thể cần quyền thay đổi schema trong một cửa sổ triển khai; worker chỉ cần consume một queue.

Tách identity giúp giảm blast radius khi một thành phần bị xâm nhập và cho phép thu hồi quyền của một workload mà không ảnh hưởng toàn bộ dịch vụ.

## 4. Cấp workload identity

IDP có thể cung cấp một workflow để đăng ký và cấp identity cho ứng dụng. Quy trình nên bắt đầu từ service catalog và môi trường, sau đó tạo liên kết với hệ thống identity provider hoặc runtime platform.

Một luồng điển hình:

1. Nhóm chọn service và environment đã đăng ký trong catalog.
2. Người yêu cầu xác thực và chứng minh quyền quản lý dịch vụ.
3. IDP xác minh owner, namespace, workload type và policy.
4. Hệ thống tạo hoặc liên kết workload identity với service ID và environment ID.
5. Runtime platform nhận cấu hình để workload chứng minh danh tính.
6. Resource policy được gắn với identity hoặc role tương ứng.
7. Catalog ghi nhận identity, owner, phạm vi và trạng thái.
8. Audit lưu yêu cầu, quyết định và kết quả cấp phát.

### 4.1. Danh tính cho workload trên Kubernetes

Trên Kubernetes, service account có thể đại diện cho workload trong namespace. Token được cấp có thể được sử dụng để xác minh workload hoặc trao đổi lấy credential ở hệ thống bên ngoài. Cần giới hạn audience, thời hạn và quyền truy cập API server; không nên cấp token có quyền cluster-admin cho mọi pod.

Service account nên được tạo theo ứng dụng hoặc thành phần có cùng nhu cầu quyền. Tránh sử dụng default service account cho tất cả workload nếu policy yêu cầu phân tách. Role và RoleBinding cần giới hạn trong namespace hoặc tài nguyên cần thiết.

### 4.2. Workload identity ngoài Kubernetes

VM, serverless function, CI runner hoặc job trên nền tảng khác cũng cần danh tính máy. Có thể dùng cloud instance identity, certificate, OIDC federation hoặc credential broker. Cơ chế cụ thể phụ thuộc nền tảng, nhưng nguyên tắc vẫn là danh tính có thể xác minh, scope hẹp và thời hạn phù hợp.

### 4.3. Không tạo identity bằng tay ngoài catalog

Nếu identity được tạo trực tiếp trong cloud console hoặc database mà catalog không biết, quan hệ owner và resource dễ bị mất. Những identity ngoại lệ cần được import hoặc đăng ký vào inventory, có owner và lý do. Với identity do IDP quản lý, ưu tiên tạo và thay đổi qua API/workflow để duy trì audit và policy.

## 5. Trust, token và certificate

Danh tính chỉ có ý nghĩa khi bên nhận có thể xác minh nguồn phát hành và phạm vi của bằng chứng.

### 5.1. Identity provider và issuer

Identity provider phát hành token hoặc certificate cho user và workload sau khi xác thực. Hệ thống nhận cần tin cậy đúng issuer, kiểm tra chữ ký hoặc chain, audience, subject và thời hạn.

Không nên chấp nhận token chỉ vì nó có định dạng JWT. Cần xác minh chữ ký bằng key đáng tin cậy, issuer được cấu hình, audience dành cho service nhận và thời gian hiệu lực. Claim về repository, branch, namespace hoặc environment chỉ được dùng nếu issuer bảo đảm caller không thể tự giả mạo chúng.

### 5.2. OIDC và token exchange

OpenID Connect (OIDC) có thể cung cấp token mang danh tính workload. Một hệ thống đích có thể xác minh token và trao đổi nó lấy session credential ngắn hạn.

Ví dụ, CI job có token OIDC chứng minh repository và workflow. Cloud provider xác minh claim rồi cấp role deploy staging có thời hạn. Pipeline không cần lưu cloud access key dài hạn.

Các claim thường cần kiểm tra:

- `iss`: issuer đã được tin cậy.
- `sub`: subject đại diện đúng workload.
- `aud`: token dành cho hệ thống nhận.
- `exp` và `nbf`: thời điểm hết hạn và bắt đầu có hiệu lực.
- Claim về repository, branch, environment hoặc workflow nếu policy sử dụng.

### 5.3. Mutual TLS

Mutual TLS (mTLS) cho phép cả client và server xác thực certificate của nhau trong quá trình thiết lập kết nối TLS. Nó giúp xác minh danh tính ở lớp kết nối và mã hóa dữ liệu truyền.

mTLS không tự quyết định ứng dụng được phép gọi API nào. Sau khi xác thực certificate, server hoặc service mesh vẫn cần authorization policy dựa trên service identity, method, path hoặc resource. Certificate cần có vòng đời cấp, rotate, renew và revoke rõ ràng.

### 5.4. Certificate lifecycle

Certificate cần được cấp từ CA được tin cậy, gắn với subject/SAN phù hợp, có thời hạn, được rotate trước khi hết hạn và có cách thu hồi khi bị lộ. Tự động hóa renewal giảm lỗi do certificate hết hạn nhưng cần giám sát thất bại và thời gian còn lại.

Không nên đưa private key vào repository hoặc image. Private key nên được tạo và giữ trong runtime hoặc hệ thống quản lý key phù hợp; workload chỉ nhận phần cần thiết để chứng minh danh tính.

## 6. Kết nối service-to-service

Kết nối giữa các dịch vụ gồm nhiều lớp. Một ứng dụng cần tìm được provider, có đường mạng tới endpoint, thiết lập kênh an toàn và được provider cho phép thực hiện hành động.

### 6.1. Service discovery

Service discovery giúp consumer tìm endpoint của provider mà không phải hard-code địa chỉ IP. Có thể dùng DNS, service registry, Kubernetes Service, cloud service discovery hoặc API catalog.

Catalog nên lưu service ID, owner, environment, endpoint hoặc cách discovery và trạng thái hỗ trợ. Endpoint cần được phân biệt theo môi trường để consumer staging không vô tình gọi provider production.

### 6.2. DNS và endpoint

DNS tạo tên ổn định cho dịch vụ và cho phép endpoint thay đổi mà consumer không phải cập nhật địa chỉ IP thủ công. Cần xác định zone nội bộ, TTL, split-horizon nếu có và cách xử lý khi endpoint được chuyển.

Không nên xem DNS là kiểm soát truy cập. Biết hoặc resolve được tên dịch vụ không có nghĩa caller được phép kết nối hay sử dụng dữ liệu.

### 6.3. Network policy và segmentation

Network policy, firewall, security group, subnet và private endpoint xác định luồng mạng được phép. Có thể áp dụng nguyên tắc mặc định từ chối, sau đó mở các luồng cụ thể theo quan hệ consumer-provider.

Yêu cầu kết nối nên nêu source identity hoặc workload, destination service/resource, port/protocol, môi trường, mục đích và thời hạn nếu là luồng tạm. Rule cần owner và được rà soát khi quan hệ dependency thay đổi.

### 6.4. API gateway

API gateway có thể cung cấp điểm vào thống nhất cho API, xử lý TLS termination, authentication, rate limit, routing và logging. Gateway giúp chuẩn hóa truy cập bên ngoài hoặc giữa các miền, nhưng không thay thế authorization ở service provider nếu API cần kiểm tra quyền chi tiết.

### 6.5. Service mesh

Service mesh cung cấp các năng lực như mTLS, service discovery, traffic routing, retry, timeout, telemetry và policy giữa workload. Nó có thể giảm việc mỗi ứng dụng tự triển khai các chức năng mạng lặp lại.

Mesh không tự động làm cho mọi giao tiếp an toàn. Cần cấu hình identity, authorization policy, trust domain, certificate lifecycle và cách xử lý khi control plane hoặc sidecar gặp lỗi. Không nên bật retry vô hạn vì có thể khuếch đại tải khi provider suy giảm.

## 7. Kết nối không đồng nghĩa với quyền truy cập

Một mô hình an toàn cần nhiều lớp kiểm soát:

1. **Discovery:** consumer tìm được provider và endpoint.
2. **Network reachability:** route và policy cho phép thiết lập kết nối.
3. **Transport security:** TLS hoặc mTLS bảo vệ kênh và có thể xác thực peer.
4. **Authentication:** provider xác minh danh tính caller.
5. **Authorization:** provider quyết định caller được thực hiện action nào trên resource nào.
6. **Application validation:** provider kiểm tra dữ liệu và quy tắc nghiệp vụ.

Nếu một lớp cho phép nhưng lớp khác từ chối, request vẫn không được thực hiện. Ví dụ, firewall cho phép kết nối từ namespace `finance`, nhưng database chỉ cấp quyền cho identity `invoice-api-staging` đọc schema staging. Một pod khác trong cùng namespace không được thừa hưởng quyền đó.

Không nên chỉ dựa vào IP allowlist để xác định ứng dụng. IP có thể được chia sẻ hoặc thay đổi; workload identity và authorization ở lớp ứng dụng giúp gắn quyết định với chủ thể cụ thể hơn.

## 8. Cấp quyền sử dụng tài nguyên

IDP có thể cung cấp một resource access workflow để nhóm khai báo ứng dụng cần sử dụng tài nguyên nào và hành động gì.

Ví dụ:

| Tài nguyên | Quyền có thể cấp | Nguyên tắc giới hạn |
|---|---|---|
| Database | Connect, select, insert, update, execute | Giới hạn database/schema/table và role |
| Object storage | List, read, write, delete object | Giới hạn bucket/prefix và action |
| Message queue | Publish, consume, acknowledge | Giới hạn queue/topic và consumer group |
| Cloud resource | Describe, create, update, delete | Giới hạn account, project, region và resource type |
| API provider | Gọi method hoặc scope cụ thể | Giới hạn audience, scope, route và rate |
| Secrets manager | Read secret path, renew hoặc revoke lease | Chỉ cấp path và thao tác cần thiết |

### 8.1. Role-based access control

RBAC gom quyền thành role có ý nghĩa, ví dụ `invoice-db-reader`, `invoice-db-writer` hoặc `queue-consumer`. Workload identity được gán role phù hợp theo môi trường.

Role nên có owner, mô tả, phạm vi và quy trình review. Tránh tạo role chung như `admin` rồi gán cho nhiều workload chỉ vì tiện. Nếu role chứa nhiều quyền không cần thiết, hãy tách role nhỏ hơn theo nhiệm vụ.

### 8.2. Attribute-based access control

ABAC quyết định quyền dựa trên thuộc tính của subject, resource và context. Ví dụ, chỉ workload có `service_id=svc-invoice-api`, `environment=staging` và owner hợp lệ mới được đọc secret path của database staging.

ABAC hữu ích khi cần policy nhất quán trên nhiều resource, nhưng thuộc tính đầu vào phải đáng tin cậy. Không lấy owner hoặc environment từ chuỗi do caller tự gửi nếu chưa xác minh với catalog hoặc identity provider.

### 8.3. Policy theo môi trường

Quyền cần được phân tách giữa development, staging và production. Workload staging không được dùng identity production; role production không được tự động gán cho branch thử nghiệm. Quyền production có thể cần phê duyệt, workload provenance và điều kiện triển khai bổ sung.

### 8.4. Quyền theo thời hạn

Một số quyền chỉ cần trong lúc migration, debug hoặc vận hành sự cố. Có thể cấp grant có TTL, lease hoặc JIT approval. Với quyền runtime thường xuyên, role có thể tồn tại lâu hơn nhưng cần giới hạn scope và rà soát định kỳ.

## 9. Workflow yêu cầu danh tính, kết nối và quyền

Một yêu cầu có thể được thực hiện qua portal, CLI hoặc API. Workflow nên xác định quan hệ consumer-provider và kiểm tra các lớp liên quan trước khi tạo grant.

```mermaid
flowchart TD
    A[Chọn service và environment] --> B[Chọn provider hoặc resource]
    B --> C[Khai báo action, scope và mục đích]
    C --> D[Xác thực người yêu cầu và owner]
    D --> E[Kiểm tra policy và dependency]
    E -->|Không hợp lệ| F[Từ chối và giải thích]
    E -->|Cần phê duyệt| G[Owner/security review]
    G -->|Từ chối| F
    G -->|Chấp thuận| H[Cấp identity, network và resource grant]
    E -->|Được phép tự động| H
    H --> I[Cập nhật catalog và runtime config]
    I --> J[Kiểm tra kết nối và authorization]
    J --> K[Ghi audit và trạng thái]
```

### 9.1. Đầu vào của yêu cầu

Yêu cầu nên có:

- Consumer service ID và environment ID.
- Provider service ID hoặc resource ID.
- Workload/component cụ thể nếu service có nhiều identity.
- Action hoặc role cần thiết.
- Mục đích nghiệp vụ và thời hạn.
- Protocol, port hoặc endpoint nếu cần mở kết nối.
- Phân loại dữ liệu hoặc mức độ quan trọng khi liên quan.
- Owner và approver theo policy.

Không nên yêu cầu người dùng nhập thủ công secret hoặc credential. Họ khai báo nhu cầu; hệ thống tạo identity, grant hoặc secret reference qua cơ chế được quản lý.

### 9.2. Tự động hóa và phê duyệt

Quyền đọc một API staging trong cùng domain có thể được tự động cấp sau khi kiểm tra owner và policy. Quyền quản trị database production, kết nối mạng liên vùng hoặc quyền truy cập dữ liệu nhạy cảm có thể cần approval.

Approval không thay thế policy. Sau khi được duyệt, workflow cần kiểm tra lại quyền, trạng thái resource và phạm vi yêu cầu trước khi thực thi. Nếu nội dung thay đổi, cần đánh giá lại.

### 9.3. Idempotency và xử lý một phần

Workflow có thể tạo identity thành công nhưng network rule thất bại, hoặc cấp grant xong nhưng catalog chưa cập nhật. Cần lưu trạng thái từng bước, request ID và resource ID; retry phải idempotent. Nếu không thể tiếp tục, workflow cần thu hồi phần đã cấp hoặc đánh dấu trạng thái một phần để xử lý.

## 10. Vòng đời của grant và credential

Quyền truy cập không nên tồn tại lâu hơn nhu cầu. Vòng đời thường gồm request, validate, approve, provision, use, renew, revoke và audit.

### 10.1. Cấp quyền

Khi grant được tạo, ghi lại subject, resource, action, scope, owner, nguồn policy, thời hạn và request ID. Không chỉ ghi một cờ `enabled`; cần biết quyền cụ thể nào đã được cấp và ở hệ thống nào.

### 10.2. Gia hạn

Credential hoặc grant có thể được gia hạn khi workload còn hoạt động. Việc renew cần xác minh identity và policy hiện tại. Không nên tự động gia hạn vô hạn nếu owner, environment hoặc nhu cầu đã thay đổi.

### 10.3. Thu hồi

Khi service bị retired, workload bị xóa hoặc quan hệ dependency không còn hợp lệ, workflow cần thu hồi grant, token, certificate, network rule và secret lease liên quan. Xóa bản ghi catalog không đủ nếu quyền vẫn tồn tại ở provider.

### 10.4. Rotation

Certificate và credential cần được rotate theo TTL hoặc policy. Nên có giai đoạn overlap có kiểm soát nếu hệ thống cần thời gian chuyển consumer. Sau khi xác minh credential mới hoạt động, thu hồi credential cũ.

### 10.5. Phát hiện grant mồ côi

Grant mồ côi là quyền không còn owner hoặc consumer hợp lệ. Có thể phát hiện khi service bị retired, identity không còn được phát hành, resource đã xóa hoặc quan hệ dependency bị gỡ. Quy trình dọn dẹp cần kiểm tra trạng thái thực tế và ghi audit.

## 11. Service catalog và dependency registry

Service catalog nên lưu quan hệ giữa consumer, provider, environment, identity và resource. Ví dụ:

```yaml
consumer:
  service_id: svc-invoice-api
  environment_id: env-invoice-prod
  workload_identity: wi-invoice-api-prod
provider:
  service_id: svc-customer-api
  environment_id: env-customer-prod
connection:
  protocol: https
  discovery: customer-api.internal
  authentication: mtls
authorization:
  role: customer-profile-reader
  actions:
    - profile.read
  scope: tenant-bound
owner_team: team-finance
status: active
```

Đây là metadata minh họa, không phải schema bắt buộc. Catalog nên lưu định danh, quan hệ, owner, môi trường, trạng thái và tham chiếu tới policy hoặc hệ thống cấp quyền. Không lưu private key, token hoặc mật khẩu trong catalog.

### 11.1. Quan hệ consumer-provider

Quan hệ cần có chiều và loại rõ ràng: `calls`, `publishes-to`, `consumes-from`, `reads-from` hoặc `writes-to`. Một provider có thể có nhiều consumer; một consumer có thể dùng nhiều provider. Quan hệ này giúp phân tích ảnh hưởng khi thay endpoint, thu hồi quyền hoặc ngừng dịch vụ.

### 11.2. Nguồn có thẩm quyền

Catalog có thể là nguồn có thẩm quyền cho service ID, owner và metadata khai báo. Identity provider là nguồn cho danh tính và group claims; certificate authority hoặc workload identity platform cấp chứng thư; network controller phản ánh rule thực tế; resource provider hoặc IAM backend phản ánh grant đã được áp dụng.

Catalog có thể tạo read model tổng hợp nhưng cần phân biệt desired access với observed grant. Một yêu cầu đã được duyệt không chứng minh grant đã được tạo thành công. Trạng thái cần được đồng bộ từ hệ thống đích.

## 12. Bảo mật và ranh giới tin cậy

### 12.1. Least privilege

Chỉ cấp đúng action và resource cần thiết. Nếu ứng dụng chỉ đọc một bucket prefix, không cấp quyền quản trị toàn bộ storage account. Nếu worker chỉ consume queue, không cấp quyền publish hoặc xóa topic.

### 12.2. Default deny

Mặc định từ chối kết nối hoặc quyền chưa được khai báo, sau đó mở theo quan hệ đã được xác thực. Điều này giảm nguy cơ mọi workload trong cùng network hoặc namespace có thể truy cập lẫn nhau.

### 12.3. Tách trust domain

Development, staging và production nên có trust boundary phù hợp. Certificate, issuer, role và secret của môi trường này không nên được chấp nhận tự động ở môi trường khác. Với hệ thống nhiều tổ chức hoặc tenant, cần phân tách trust domain và kiểm tra subject mapping.

### 12.4. Bảo vệ control plane

API cấp identity, network rule và resource grant có quyền lớn. Chúng cần authentication mạnh, authorization theo vai trò, validation, rate limit, audit và service account riêng. Không để ứng dụng thông thường gọi API quản trị nền tảng bằng một token có quyền rộng.

### 12.5. Secret hygiene

Không commit secret, nhúng credential vào image hoặc ghi token vào log. Dùng workload identity và secrets manager để lấy credential lúc runtime. Nếu secret bị lộ, revoke/rotate và điều tra các bản sao có thể tồn tại trong history, cache hoặc artifact.

### 12.6. Bảo vệ metadata và policy input

Các thuộc tính như owner, environment, service ID và data classification có thể ảnh hưởng trực tiếp tới quyết định cấp quyền. Chỉ lấy chúng từ nguồn có thẩm quyền hoặc xác minh chữ ký/claim. Không tin giá trị do caller tự gửi chỉ vì request đã xác thực.

## 13. Vận hành shared services

Khi nhiều ứng dụng phụ thuộc vào identity provider, certificate authority, service mesh hoặc access broker, những thành phần này trở thành critical dependencies của nền tảng.

Đội nền tảng cần xác định:

- SLO về độ sẵn sàng và latency của API cấp quyền hoặc token.
- Capacity và rate limit cho identity, certificate và authorization requests.
- Cách hoạt động khi control plane tạm thời không khả dụng.
- Cách cache policy hoặc token mà không kéo dài quyền quá mức.
- Kế hoạch rotate signing key, CA certificate và trust bundle.
- Backup, recovery và quy trình khôi phục control plane.
- Kênh thông báo và hỗ trợ khi thay đổi hoặc gián đoạn.
- Tương thích API, schema và client library.

### 13.1. Control plane và data plane

Control plane quản lý policy, identity registration, certificate issuance, network configuration và grant. Data plane là đường request thực tế giữa các workload hoặc tới resource.

Nếu control plane tạm thời ngừng hoạt động, một số kết nối đang chạy có thể tiếp tục với credential còn hiệu lực, nhưng việc cấp mới hoặc thu hồi có thể bị ảnh hưởng tùy kiến trúc. Cần xác định hành vi rõ ràng cho token expiry, certificate rotation, policy update và emergency revoke.

Không nên cache quyền vô thời hạn chỉ để giữ availability. Thời gian cache phải cân bằng độ sẵn sàng với tốc độ thu hồi quyền khi có sự cố.

### 13.2. Quan sát

Theo dõi:

- Tỷ lệ cấp token/certificate thành công và latency.
- Lỗi xác thực và authorization theo provider.
- Certificate sắp hết hạn hoặc rotation thất bại.
- Số grant đang hoạt động, hết hạn và revoke lỗi.
- Network connection failure, TLS handshake error và policy deny.
- API rate limit, queue depth và workflow provisioning latency.
- Grant mồ côi và dependency không còn owner.

Không ghi token hoặc private key vào log. Correlation ID, subject ID, service ID, environment ID và grant ID thường đủ để truy vết mà không tiết lộ bí mật.

## 14. Xử lý lỗi và tình huống đặc biệt

### 14.1. Workload không lấy được identity

Kiểm tra service account, token projection, audience, issuer, trust policy và thời gian hệ thống. Giao diện nên hiển thị lỗi có thể hành động thay vì chỉ báo “unauthorized”. Không khắc phục bằng cách gắn một admin key chung vào pod.

### 14.2. TLS handshake thất bại

Kiểm tra certificate chain, SAN, expiry, trust bundle, thời gian hệ thống và cấu hình mTLS hai phía. Không tắt xác minh certificate như giải pháp lâu dài. Nếu cần workaround khẩn cấp, phải có phạm vi, thời hạn và người chịu trách nhiệm.

### 14.3. Kết nối thành công nhưng bị từ chối quyền

Network path và authentication có thể đã thành công nhưng authorization policy không cho phép action. Kiểm tra role, resource scope, environment và policy version. Không mở rộng quyền toàn cục chỉ để xử lý một request lỗi.

### 14.4. Quyền đã thu hồi nhưng session vẫn hoạt động

Hệ thống đích có thể cache authorization hoặc giữ connection đã xác thực. Cần kiểm tra session, connection pool, token expiry và cơ chế revoke của backend. Với quyền nhạy cảm, có thể phải đóng session hoặc rotate credential.

### 14.5. Provider không khả dụng

Không nên tự động chuyển sang credential dùng chung hoặc bỏ qua authorization. Có thể retry có giới hạn, circuit breaker, queue request hoặc thông báo tạm thời không cấp được quyền. Quy trình break-glass nếu tồn tại phải được kiểm soát riêng.

## 15. Ví dụ xuyên suốt: `invoice-api` gọi database và `customer-api`

Giả sử `invoice-api` chạy trong production, cần ghi hóa đơn vào database và đọc hồ sơ khách hàng từ `customer-api`.

**Đăng ký workload.** Catalog có `svc-invoice-api`, owner `team-finance` và environment `env-invoice-prod`. Runtime cấp workload identity `wi-invoice-api-prod` cho deployment production. Staging có identity riêng.

**Cấp quyền database.** IDP tạo role chỉ cho phép kết nối và đọc/ghi schema hóa đơn. Credential được cấp qua workload identity hoặc secrets manager theo cơ chế database hỗ trợ. Ứng dụng không nhận mật khẩu quản trị instance.

**Thiết lập kết nối.** Catalog khai báo `invoice-api` sử dụng endpoint database production và gọi `customer-api` qua endpoint nội bộ. Network policy chỉ cho phép các luồng cần thiết. TLS hoặc mTLS bảo vệ kết nối theo tiêu chuẩn của tổ chức.

**Cấp quyền API.** `customer-api` xác minh workload identity của `invoice-api` và cấp scope `profile.read`. Nó không cấp quyền sửa hồ sơ hoặc truy cập các API quản trị.

**Quan sát và thu hồi.** Catalog lưu quan hệ consumer-provider, owner và trạng thái grant. Audit ghi subject, resource, action và kết quả. Khi `invoice-api` bị retire, workflow thu hồi role database, scope API, certificate và network rule sau khi xác minh không còn consumer.

Trong mô hình này, có đường mạng tới database không tự cấp quyền đọc/ghi; có workload identity không tự động cấp quyền tới mọi resource; và có grant database không cho phép gọi API của `customer-api`. Mỗi lớp có trách nhiệm riêng và được liên kết bằng định danh ổn định.

## 16. Đo lường chất lượng shared services

Các chỉ số cần phản ánh cả trải nghiệm onboarding lẫn độ tin cậy và mức độ an toàn.

| Chỉ số | Ý nghĩa |
|---|---|
| Workload identity provisioning time | Thời gian từ yêu cầu hợp lệ tới khi identity sẵn sàng |
| Identity coverage | Tỷ lệ workload có identity riêng được quản lý |
| Long-lived credential count | Số credential dài hạn còn hoạt động |
| Authorization decision latency | Thời gian đánh giá quyền ở provider hoặc policy service |
| Grant provisioning success rate | Tỷ lệ yêu cầu quyền được áp dụng thành công ở hệ thống đích |
| Orphaned grant count | Số quyền không còn consumer hoặc owner hợp lệ |
| Certificate expiry incidents | Sự cố do certificate hết hạn hoặc rotation lỗi |
| Service connection success rate | Tỷ lệ kết nối service-to-service thành công |
| Unauthorized access attempts | Số lần truy cập bị từ chối theo loại policy và resource |
| Revocation latency | Thời gian từ yêu cầu revoke tới khi quyền mất hiệu lực thực tế |
| Dependency onboarding lead time | Thời gian từ yêu cầu kết nối tới khi consumer được xác minh hoạt động |
| Shared service availability | Độ sẵn sàng của identity, certificate, broker hoặc control plane |

Phân tích theo môi trường, team, loại workload và provider. Ví dụ, identity provisioning time thấp nhưng orphaned grant tăng có thể cho thấy cấp quyền dễ nhưng thu hồi không tốt. Connection success cao nhưng unauthorized attempt tăng có thể phản ánh policy chưa rõ hoặc caller cấu hình sai.

Không nên tối ưu số lượng kết nối hoặc grant được tạo. Mục tiêu là các workload hợp lệ có thể kết nối nhanh, với quyền tối thiểu, có thể truy vết và thu hồi khi không còn cần.

## 17. Những sai lầm thường gặp

**Dùng danh tính cá nhân cho workload.** Ứng dụng phụ thuộc vòng đời tài khoản nhân viên và khó quy trách nhiệm runtime. Hãy cấp workload identity riêng.

**Dùng một service account cho nhiều ứng dụng.** Một workload bị xâm nhập có thể kế thừa quyền của các workload khác. Hãy tách identity theo service, environment hoặc component có nhu cầu khác nhau.

**Nhầm network reachability với authorization.** Mở firewall không có nghĩa caller được phép đọc dữ liệu. Hãy xác thực và phân quyền ở lớp dịch vụ/resource.

**Dùng IP làm danh tính duy nhất.** IP thay đổi và có thể được chia sẻ. Hãy dùng identity có thể xác minh, kết hợp network policy.

**Cấp role quá rộng.** Quyền quản trị toàn bộ database hoặc cloud account vượt nhu cầu của ứng dụng. Hãy giới hạn action, resource và scope.

**Dùng credential dài hạn trong image hoặc pipeline.** Credential có thể bị sao chép qua artifact, log hoặc runner. Hãy dùng federation và short-lived credentials khi có thể.

**Không phân tách staging và production.** Credential hoặc role staging có thể truy cập production. Hãy tách identity, trust, secret và policy theo môi trường.

**Chỉ xóa grant trong catalog.** Quyền vẫn có thể còn hiệu lực ở IAM hoặc database. Hãy revoke ở hệ thống đích và xác minh trạng thái thực tế.

**Không quản lý certificate lifecycle.** Certificate hết hạn gây lỗi diện rộng. Hãy tự động renew, giám sát và có quy trình xử lý rotation thất bại.

**Đưa secret vào metadata catalog.** Catalog có thể được nhiều người hoặc hệ thống đọc. Chỉ lưu reference và thông tin quản lý, không lưu giá trị secret.

## 18. Danh sách kiểm tra thiết kế

- [ ] Mỗi workload có identity riêng và liên kết với service/environment ID.
- [ ] Danh tính người dùng và workload được tách biệt.
- [ ] Issuer, subject, audience, signature và thời hạn token được xác minh.
- [ ] Credential ngắn hạn hoặc federation được ưu tiên khi phù hợp.
- [ ] Certificate có quy trình cấp, renew, rotate và revoke.
- [ ] Discovery và endpoint được quản lý theo môi trường.
- [ ] Network policy giới hạn source, destination, port và protocol.
- [ ] TLS/mTLS được cấu hình theo trust model.
- [ ] Authentication và authorization được thực hiện ở lớp phù hợp.
- [ ] Resource grant giới hạn action, resource, scope và environment.
- [ ] Role và policy có owner, mô tả và quy trình review.
- [ ] Grant tạm có TTL/lease và được thu hồi ở hệ thống đích.
- [ ] Workflow xử lý idempotency, retry và trạng thái một phần.
- [ ] Service catalog lưu quan hệ consumer-provider và desired/observed grant.
- [ ] Audit liên kết request, subject, resource và action mà không lưu secret.
- [ ] Có quy trình xử lý lỗi identity, TLS, authorization và provider outage.
- [ ] Có chỉ số provisioning, availability, revocation và grant mồ côi.

## 19. Bài tập áp dụng

Chọn một dịch vụ trong IDP và hai dependency mà dịch vụ cần sử dụng, chẳng hạn database và API nội bộ. Xác định service ID, environment ID, workload identity, issuer, endpoint, network rule, authentication method và resource role. Giải thích vì sao từng quyền là tối thiểu cho tác vụ của ứng dụng.

Sau đó thiết kế workflow để một nhóm yêu cầu kết nối tới dependency mới. Mô tả dữ liệu đầu vào, bước xác thực owner, policy, approval, cấp identity/grant, kiểm tra kết nối và cập nhật catalog. Mô phỏng trường hợp certificate hết hạn, quyền đã revoke nhưng session còn hoạt động và provider tạm thời không khả dụng. Xác định cách khôi phục mà không dùng credential chung hoặc mở rộng quyền không cần thiết.

## Kết luận

IDP cần cung cấp các dịch vụ phụ trợ để ứng dụng có danh tính workload có thể xác minh, kết nối service-to-service an toàn và quyền truy cập tài nguyên đúng phạm vi. Danh tính xác định caller; connectivity tạo đường giao tiếp; authentication và authorization bảo vệ hành động ở hệ thống đích. Khi các năng lực này được cấp qua workflow có owner, policy, credential lifecycle, audit và service catalog, nhóm phát triển có thể tích hợp dependency nhanh hơn mà không phải phát tán bí mật dùng chung hoặc tự quản lý những cơ chế nền tảng rời rạc.
