# Preview environment: thiết kế và bảo vệ môi trường xem trước

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích preview environment và phân biệt nó với development, test, staging và production.
- Xác định mục đích, phạm vi và vòng đời của từng môi trường xem trước.
- Nhận diện bề mặt tấn công hình thành từ URL public, dữ liệu, danh tính, secret, network path và tích hợp bên ngoài.
- Thiết kế cách cô lập preview theo pull request, branch, tenant hoặc nhóm người dùng.
- Áp dụng kiểm soát xác thực, authorization, dữ liệu thử nghiệm và quyền truy cập.
- Giới hạn network ingress, egress, DNS, storage và kết nối tới dịch vụ dùng chung.
- Tích hợp tạo, cập nhật, hết hạn và hủy preview vào CI/CD.
- Kiểm thử cấu hình, theo dõi drift và xác minh việc teardown.
- Xử lý rủi ro khi preview bị lộ, bị chiếm hoặc chứa dữ liệu không phù hợp.

## 2. Preview environment là gì?

### 2.1. Khái niệm

Preview environment là môi trường được tạo để xem và kiểm tra một thay đổi phần mềm trước khi thay đổi đó được hợp nhất hoặc phát hành rộng. Nó thường được tạo tự động từ pull request, merge request, branch hoặc một bản build cụ thể.

Ví dụ, khi developer mở pull request thay đổi trang thanh toán, CI/CD tạo một URL riêng để reviewer kiểm tra giao diện, luồng nghiệp vụ và tích hợp trong phạm vi được cho phép. Khi pull request đóng hoặc hết thời hạn, môi trường phải được hủy và tài nguyên liên quan được thu hồi.

Preview có thể gồm:

- Một ứng dụng frontend tạm thời.
- API hoặc service được triển khai từ branch.
- Database hoặc schema riêng.
- Object storage và queue dùng cho thử nghiệm.
- URL public hoặc private.
- Identity và quyền truy cập dành cho reviewer.
- Kết nối tới dịch vụ dùng chung hoặc sandbox của vendor.
- Log, trace và metric phục vụ kiểm tra.

### 2.2. Phân biệt các môi trường

| Môi trường | Mục đích | Vòng đời | Dữ liệu và quyền |
|---|---|---|---|
| Development | Phát triển thường xuyên | Tương đối dài | Dữ liệu giả lập; quyền developer |
| Test / QA | Kiểm tra chức năng và chất lượng | Theo chu kỳ kiểm thử | Dataset kiểm thử có kiểm soát |
| Preview | Xem một thay đổi cụ thể | Tạm thời, thường theo PR | Dữ liệu tổng hợp; truy cập giới hạn |
| Staging | Kiểm tra release gần production | Theo release hoặc đợt triển khai | Dữ liệu được kiểm soát; cấu hình gần production |
| Production | Phục vụ người dùng thật | Liên tục | Dữ liệu thật; kiểm soát chặt |

Preview không tự động an toàn chỉ vì tồn tại trong thời gian ngắn. Một URL public có thể bị phát hiện, một token có thể tồn tại lâu hơn môi trường, hoặc dữ liệu có thể bị sao chép sang hệ thống log. Cần thiết kế bảo mật ngay từ lúc tạo môi trường.

### 2.3. Các mô hình preview thường gặp

- **Per pull request:** mỗi PR có một môi trường độc lập.
- **Per branch:** môi trường tồn tại theo vòng đời branch.
- **Per commit:** mỗi commit tạo một deployment có thể thay thế bản trước.
- **Shared preview:** nhiều nhóm dùng chung một môi trường và namespace.
- **Tenant preview:** một bản triển khai dùng chung nhưng dữ liệu và quyền được tách theo tenant.
- **Local preview:** chạy trên máy developer hoặc môi trường nội bộ.
- **External review preview:** reviewer bên ngoài tổ chức được cấp quyền truy cập có thời hạn.

Mô hình càng chia sẻ nhiều tài nguyên thì càng cần kiểm soát tenant boundary, namespace, identity và dữ liệu.

## 3. Bối cảnh ví dụ

### 3.1. Hệ thống giả định

Công ty BlueCart vận hành nền tảng thương mại điện tử. Nhóm phát triển tạo preview tự động cho mỗi pull request. Kiến trúc gồm:

- Git repository và CI/CD pipeline.
- Preview controller nhận sự kiện PR.
- Kubernetes cluster chứa namespace preview.
- Ingress controller và DNS wildcard cho URL preview.
- API gateway và các service của ứng dụng.
- Database và object storage.
- Identity provider.
- Payment sandbox và email sandbox.
- Secret manager.
- Monitoring và log platform.

Nhóm phát hiện một số vấn đề:

1. Preview URL có thể truy cập từ Internet mà không yêu cầu đăng nhập.
2. Nhiều preview dùng chung một database schema.
3. Một job CI có thể đọc secret production.
4. Preview không tự hủy khi PR đóng.
5. Một số endpoint preview gọi dịch vụ bên ngoài bằng credential thật.

### 3.2. Sơ đồ luồng tổng quan

~~~mermaid
flowchart TD
    DEV[Developer opens PR] --> GIT[Git repository]
    GIT --> CI[CI/CD pipeline]
    CI --> PC[Preview controller]
    PC --> NS[Isolated preview namespace]
    NS --> APP[Preview application]
    APP --> DB[(Preview database)]
    APP --> OBJ[Preview object storage]
    APP --> IDP[Identity provider]
    APP --> PAY[Payment sandbox]
    APP --> MAIL[Email sandbox]
    NS --> LOG[Monitoring and logs]
    REVIEWER[Authorized reviewer] --> EDGE[Preview access gateway]
    EDGE --> APP
    PRC[PR closed or TTL reached] --> CLEAN[Teardown controller]
    CLEAN --> NS
    CLEAN --> DB
    CLEAN --> OBJ
~~~

Sơ đồ cần được bổ sung bằng ranh giới mạng, quyền của service account, nguồn secret, DNS, certificate và các kết nối dùng chung.

### 3.3. Mục tiêu bảo mật

Preview phải hỗ trợ reviewer kiểm tra thay đổi nhưng cần bảo đảm:

- Người không có quyền không truy cập được ứng dụng.
- Preview này không đọc hoặc sửa dữ liệu của preview khác.
- Preview không có quyền truy cập production ngoài nhu cầu được phê duyệt.
- Secret chỉ được cấp cho workload và thời gian cần thiết.
- Dữ liệu thử nghiệm không làm lộ thông tin cá nhân hoặc bí mật kinh doanh.
- URL, certificate, database, volume và credential được thu hồi khi hết vòng đời.
- Log đủ để điều tra nhưng không ghi lại secret hoặc dữ liệu nhạy cảm.

## 4. Bước 1 — Kiểm kê bề mặt tấn công của preview

### 4.1. Tài sản và điểm vào

Kiểm kê các thành phần sau:

| Nhóm | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| URL và DNS | pr-184.preview.example.test | Ai có thể phân giải và truy cập? |
| Ingress | Host rule, load balancer | Có route nào bị publish ngoài ý muốn? |
| Application | Frontend, API, worker | Có debug route hoặc test endpoint? |
| Identity | Reviewer, bot, service account | Ai có quyền deploy, xem và quản trị? |
| Data | Database, bucket, queue | Preview có cô lập dữ liệu không? |
| Secret | API token, signing key | Secret nào được cấp và có thời hạn? |
| Network | Ingress, egress, service mesh | Workload kết nối được tới đâu? |
| CI/CD | Workflow, runner, deploy job | PR không tin cậy có quyền gì? |
| Vendor | Payment, email, analytics | Có đang dùng sandbox hay credential thật? |
| Lifecycle | TTL, cleanup job | Tài nguyên và DNS có được thu hồi? |

### 4.2. Ghi inventory theo từng preview

Mỗi preview nên có metadata tối thiểu:

- Preview ID duy nhất.
- Repository và PR hoặc branch nguồn.
- Commit SHA được triển khai.
- Owner và nhóm chịu trách nhiệm.
- Environment và namespace.
- URL và DNS record.
- Tài nguyên được tạo.
- Identity và secret reference.
- Data classification.
- Access policy.
- Ngày tạo, ngày hết hạn và trạng thái.
- Trạng thái teardown và bằng chứng hoàn tất.

Không ghi giá trị secret vào inventory. Chỉ lưu định danh tham chiếu hoặc tên secret, quyền truy cập và thời hạn.

### 4.3. Xác định điểm vào public và private

Điểm vào có thể gồm:

- Preview URL.
- API endpoint và GraphQL playground.
- Swagger hoặc OpenAPI documentation.
- Debug console và health endpoint.
- Object storage URL.
- Database proxy hoặc admin console.
- Webhook callback.
- CI preview dashboard.
- Log viewer và monitoring dashboard.

Đối chiếu DNS, ingress, load balancer, gateway route và cloud resource. Chỉ kiểm tra hostname là chưa đủ vì endpoint có thể truy cập trực tiếp bằng IP hoặc hostname thay thế.

## 5. Bước 2 — Phân tích rủi ro và attack path

### 5.1. Preview URL bị truy cập trái phép

Đường tấn công giả định:

1. Preview được tạo với URL có thể đoán hoặc phát hiện qua DNS.
2. Ingress public không yêu cầu authentication.
3. Reviewer gửi link cho người khác hoặc URL bị ghi vào ticket công khai.
4. Người ngoài truy cập chức năng chưa hoàn thiện.
5. Endpoint thử nghiệm trả về dữ liệu hoặc cho phép thao tác không dự kiến.

Rủi ro gồm lộ dữ liệu, khai thác chức năng chưa hoàn thiện và dùng preview làm bàn đạp tới dịch vụ dùng chung.

Control phù hợp gồm access gateway, authentication, authorization, URL expiry và kiểm soát exposure. URL khó đoán chỉ là biện pháp giảm khả năng phát hiện; nó không thay thế xác thực.

### 5.2. Preview dùng chung database

Đường tấn công giả định:

1. Một preview có lỗi authorization hoặc cấu hình.
2. Request từ preview A truy cập record thuộc preview B.
3. Database chỉ dựa vào tên bảng hoặc ID mà không kiểm tra tenant.
4. Dữ liệu hoặc trạng thái của preview khác bị đọc hoặc sửa.

Control cần có database/schema riêng hoặc tenant isolation được thực thi ở tầng dữ liệu, identity riêng và test cross-preview access.

### 5.3. CI job không tin cậy truy cập secret

Đường tấn công giả định:

1. Pull request từ fork hoặc contributor bên ngoài kích hoạt workflow.
2. Job chạy trên runner có quyền đọc secret.
3. Mã trong PR được thực thi trong build step.
4. Secret bị lộ qua output, network hoặc artifact.
5. Credential được dùng để truy cập registry hoặc môi trường khác.

Cần tách workflow cho PR không tin cậy, không cấp secret nhạy cảm, giới hạn token permission và cô lập runner.

### 5.4. Preview gọi production service

Đường tấn công giả định:

1. Preview dùng biến môi trường hoặc secret được sao chép từ production.
2. Service gọi payment, email hoặc API production.
3. Test tạo giao dịch, gửi email thật hoặc truy cập dữ liệu thật.
4. Tài khoản hoặc dữ liệu thật bị ảnh hưởng.
5. Log và audit có thể không phân biệt preview với production.

Cần dùng sandbox, endpoint allowlist, credential riêng và chặn đường mạng tới production theo mặc định.

### 5.5. Preview tồn tại sau khi PR đóng

Đường tấn công giả định:

1. PR bị đóng nhưng cleanup event không chạy.
2. Namespace, ingress và database vẫn tồn tại.
3. URL cũ tiếp tục truy cập được.
4. Dependency không còn được cập nhật hoặc theo dõi.
5. Attacker khai thác thành phần cũ hoặc secret chưa thu hồi.

Cần TTL độc lập với sự kiện PR, reconciliation định kỳ và xác minh tài nguyên sau teardown.

## 6. Bước 3 — Thiết kế ranh giới cô lập

### 6.1. Cô lập theo mức rủi ro

Có thể lựa chọn một trong các mức:

| Mức | Thiết kế | Trường hợp phù hợp |
|---|---|---|
| 1 | Namespace riêng, policy riêng | Preview có cùng trust level và dùng cluster chung |
| 2 | Namespace và identity riêng, data store riêng | Preview xử lý dữ liệu hoặc chức năng nhạy cảm hơn |
| 3 | Cluster hoặc account riêng | Code không tin cậy, workload có quyền cao hoặc yêu cầu cách ly mạnh |
| 4 | Private preview hoặc local-only | Thay đổi không cần reviewer Internet hoặc tích hợp ngoài |

Không phải mọi PR đều cần cluster riêng. Mức cô lập phải phản ánh nguồn code, dữ liệu, quyền và tác động nếu preview bị chiếm.

### 6.2. Namespace không tự tạo ra ranh giới hoàn chỉnh

Khi dùng cluster chung, cần kiểm tra:

- RBAC và service account.
- NetworkPolicy ingress và egress.
- Pod security và runtime restriction.
- Secret scope và volume mount.
- Resource quota và limit.
- Admission policy.
- Ingress host routing.
- Node sharing và workload isolation.
- Cluster-level controller và quyền quản trị.

Một namespace riêng nhưng service account có quyền cluster-admin vẫn có blast radius rất lớn.

### 6.3. Quy tắc đặt tên và gắn nhãn

Gắn label để policy có thể nhận diện preview:

~~~yaml
metadata:
  labels:
    environment: preview
    repository: bluecart-web
    preview-id: pr-184
    owner-team: storefront
    source-commit: 7c91a2f
  annotations:
    expires-at: "2026-11-29T00:00:00Z"
    created-by: preview-controller
~~~

Ví dụ trên minh họa metadata, không phải schema bắt buộc của Kubernetes. Giá trị expiry và source commit phải được tạo từ hệ thống quản lý thực tế.

### 6.4. Kiểm soát ingress và egress

Ingress:

- Chỉ publish host cần thiết.
- Dùng TLS và certificate được quản lý.
- Đặt access gateway hoặc identity-aware proxy trước preview.
- Không publish database, admin console và debug endpoint.
- Giới hạn request size, rate và timeout phù hợp.
- Tách host preview khỏi domain production khi cần.

Egress:

- Default deny cho kết nối không cần.
- Chỉ cho phép dịch vụ nội bộ và vendor sandbox được phê duyệt.
- Chặn cloud metadata endpoint nếu workload không cần.
- Không cho preview kết nối production database hoặc control plane.
- Ghi flow log và cảnh báo khi policy bị thay đổi.
- Kiểm thử DNS, proxy và endpoint failover.

## 7. Bước 4 — Kiểm soát danh tính và truy cập

### 7.1. Xác thực reviewer

Các lựa chọn:

- SSO qua identity provider của tổ chức.
- MFA cho reviewer có quyền nhạy cảm.
- Access gateway xác minh danh tính trước khi proxy request.
- Allowlist nhóm reviewer được phê duyệt.
- Link có thời hạn chỉ để thuận tiện chia sẻ sau khi đã xác thực.
- Quy trình cấp quyền cho reviewer bên ngoài với owner và expiry.

Không dựa vào URL secret hoặc basic password dùng chung làm cơ chế duy nhất.

### 7.2. Phân quyền theo vai trò

| Vai trò | Quyền điển hình |
|---|---|
| PR author | Xem trạng thái preview và log được phép |
| Reviewer | Truy cập ứng dụng và test chức năng |
| Maintainer | Quản lý lifecycle và policy preview |
| CI bot | Tạo, cập nhật và teardown preview theo workflow |
| Platform operator | Vận hành hạ tầng theo quyền quản trị |
| External reviewer | Chỉ xem preview được chỉ định và trong thời hạn |

Tách quyền xem ứng dụng khỏi quyền xem log, secret, database và quản trị cluster. Reviewer không cần quyền truy cập hạ tầng chỉ để duyệt giao diện.

### 7.3. Identity của workload

Mỗi preview hoặc nhóm preview cần identity riêng theo khả năng của nền tảng:

- Không dùng service account production.
- Không dùng credential dùng chung giữa preview không cùng trust level.
- Scope chỉ tới resource cần thiết.
- Dùng token ngắn hạn hoặc workload identity.
- Thu hồi identity khi preview bị hủy.
- Ghi audit cho thao tác tạo và cấp quyền.

## 8. Bước 5 — Bảo vệ dữ liệu và secret

### 8.1. Dữ liệu preview

Ưu tiên:

1. Dữ liệu tổng hợp hoặc synthetic data.
2. Dataset đã được khử định danh và phê duyệt.
3. Bản sao dữ liệu được biến đổi theo policy.
4. Dữ liệu thật chỉ trong trường hợp đặc biệt có phê duyệt và kiểm soát bổ sung.

Không sao chép nguyên database production vào preview chỉ để tăng tính thực tế. Việc masking cần xử lý cả bản sao, log, export, cache, backup và object storage.

### 8.2. Phân vùng dữ liệu

- Database hoặc schema riêng cho preview.
- Database role riêng và quyền tối thiểu.
- Prefix hoặc bucket riêng trong object storage.
- Queue và topic có namespace riêng.
- Không cho preview đọc snapshot hoặc backup production.
- Xóa dữ liệu theo TTL và kiểm tra bản sao phát sinh.
- Dùng synthetic account, email và payment method.

Nếu dùng chung database cluster, phải xác minh isolation bằng policy ở database layer. Chỉ đặt tên bảng theo PR không đủ bảo đảm.

### 8.3. Secret management

- Không đưa secret vào source code hoặc PR artifact.
- Không expose secret trong build log, debug output hoặc frontend bundle.
- Không cấp production secret cho preview.
- Dùng secret riêng theo môi trường và theo preview khi cần.
- Hạn chế scope và thời hạn credential.
- Mask secret trong CI output.
- Thu hồi secret và token khi teardown.
- Theo dõi secret access và cảnh báo bất thường.

Frontend chạy trên trình duyệt không được nhận server secret. Biến cấu hình public phải được phân loại riêng và không chứa credential.

### 8.4. Tích hợp bên ngoài

Dùng sandbox cho:

- Payment processor.
- Email và SMS.
- Shipping provider.
- Analytics và telemetry.
- Webhook receiver.
- OAuth client và identity federation.

Nếu sandbox không có, tạo mock hoặc stub có kiểm soát. Không chuyển credential thật vào preview chỉ để mô phỏng hành vi vendor.

## 9. Bước 6 — Tích hợp preview vào CI/CD

### 9.1. Luồng tạo preview

~~~mermaid
flowchart TD
    A[Pull request opened] --> B[Validate source and trust level]
    B --> C{Eligible for preview?}
    C -->|No| D[Build without external preview]
    C -->|Yes| E[Create isolated namespace and identity]
    E --> F[Provision data and sandbox integrations]
    F --> G[Build and deploy immutable artifact]
    G --> H[Apply access and network policy]
    H --> I[Run security and health checks]
    I --> J[Publish authenticated preview URL]
    J --> K[Monitor until expiry or PR close]
    K --> L[Revoke access and teardown]
~~~

### 9.2. Phân loại nguồn PR

Không phải mọi PR đều có cùng mức tin cậy:

- PR từ branch nội bộ đã được xác thực.
- PR từ fork của contributor bên ngoài.
- PR được tạo bởi bot.
- PR sửa workflow, build script hoặc dependency.
- PR sửa hạ tầng hoặc policy.

Workflow phải xét nguồn PR và loại thay đổi trước khi cấp quyền. PR từ fork không nên tự động nhận secret có thể truy cập registry hoặc cloud production.

### 9.3. Quyền của từng job

Tách các job:

- Validate source: không cần secret.
- Unit test: dữ liệu giả lập và quyền tối thiểu.
- Build: chỉ quyền đọc dependency cần thiết.
- Publish preview artifact: quyền ghi registry giới hạn.
- Deploy preview: identity chỉ có quyền trong namespace preview.
- Teardown: quyền xóa tài nguyên preview có scope và audit.

Không dùng một token có quyền toàn hệ thống cho toàn bộ pipeline.

### 9.4. Ví dụ cấu hình policy preview

~~~yaml
preview_policy:
  enabled: true
  source:
    allowed_events:
      - pull_request
    require_trusted_workflow: true
    deny_secrets_for_forks: true
  lifecycle:
    ttl_hours: 48
    cleanup_on_pull_request_close: true
    periodic_reconciliation: true
  access:
    authentication_required: true
    allowed_groups:
      - engineering-reviewers
    external_reviewer_expiry_hours: 8
  isolation:
    namespace_per_preview: true
    dedicated_service_identity: true
    deny_production_network_paths: true
  data:
    use_synthetic_data: true
    production_data_copy: false
  integrations:
    payment: sandbox
    email: sandbox
  artifact:
    deploy_by_digest: true
    verify_provenance: true
~~~

Đây là ví dụ policy khái niệm. Hệ thống thực tế phải ánh xạ từng thuộc tính vào cơ chế CI/CD, cloud, gateway và cluster đang dùng.

### 9.5. Không tin dữ liệu từ PR để cấp quyền

Tên branch, nội dung PR, label do contributor tự đặt hoặc biến môi trường không được xác minh không thể là căn cứ duy nhất để cấp secret hay quyền. Quyết định cấp quyền phải dựa trên metadata được hệ thống CI/CD xác thực và policy do maintainer kiểm soát.

## 10. Bước 7 — Quản lý URL, DNS và certificate

### 10.1. Preview hostname

Một số mô hình:

- **Subdomain theo PR:** pr-184.preview.example.test.
- **Subdomain ngẫu nhiên:** giảm khả năng đoán nhưng vẫn cần authentication.
- **Private hostname:** chỉ phân giải trong mạng nội bộ hoặc qua access gateway.
- **Shared hostname với path routing:** cần kiểm tra path normalization và tenant boundary.

Hostname không được chứa thông tin nhạy cảm như tên khách hàng, ticket riêng hoặc dữ liệu cá nhân.

### 10.2. DNS lifecycle

Khi tạo preview:

- Ghi DNS record và owner.
- Đặt TTL phù hợp với khả năng thay đổi.
- Kiểm tra không ghi đè record của môi trường khác.
- Xác minh record trỏ tới ingress đúng.

Khi hủy preview:

- Xóa record hoặc route tương ứng.
- Kiểm tra wildcard và cache.
- Xác minh không còn dangling DNS trỏ tới resource có thể được bên khác đăng ký.
- Theo dõi truy cập tới hostname đã retire trong thời gian chuyển tiếp.

### 10.3. Certificate

- Tự động cấp và gia hạn certificate theo policy.
- Không chia sẻ private key giữa preview không cùng trust level.
- Thu hồi hoặc để hết hạn theo vòng đời phù hợp.
- Kiểm tra SAN và hostname được cấp.
- Không bỏ qua xác minh TLS vì đây là môi trường tạm thời.

## 11. Bước 8 — Kiểm thử bảo mật preview

### 11.1. Authentication và authorization

- Người chưa đăng nhập không truy cập preview.
- Reviewer không được chỉ định không truy cập được preview riêng tư.
- Reviewer không thể xem preview của PR khác nếu policy yêu cầu tách.
- PR author không thể tự nâng quyền qua metadata không tin cậy.
- Endpoint quản trị yêu cầu role riêng.
- Session và link truy cập hết hạn theo policy.

### 11.2. Cô lập dữ liệu

- Preview A không đọc hoặc sửa dữ liệu Preview B.
- Preview không truy cập production database.
- Object storage và queue không bị dùng chung ngoài thiết kế.
- Dữ liệu tổng hợp không chứa thông tin thật.
- Log không lưu token, password hoặc payload nhạy cảm.
- Teardown xóa dữ liệu và bản sao theo policy.

### 11.3. Network và cloud

- Egress không được phép bị chặn.
- Metadata endpoint và control plane được bảo vệ.
- Preview không truy cập service quản trị production.
- Ingress chỉ mở host và port cần thiết.
- Network policy được áp dụng đúng namespace.
- Resource quota ngăn preview tiêu thụ tài nguyên vượt mức.

### 11.4. CI/CD và artifact

- PR không tin cậy không nhận secret nhạy cảm.
- Build job không có quyền deploy production.
- Artifact được triển khai theo digest.
- Workflow và action được pin theo policy.
- Preview không thể ghi đè artifact release.
- Log và provenance cho phép truy xuất commit và builder.

### 11.5. Kiểm tra abuse và tính sẵn sàng

- Rate limit bảo vệ URL public.
- Giới hạn số preview đồng thời theo repository hoặc team.
- Quota CPU, memory, storage và load balancer.
- Có giới hạn thời gian build và deployment.
- Có cơ chế hủy preview bị treo hoặc tiêu thụ tài nguyên bất thường.
- Theo dõi chi phí theo owner và PR.

## 12. Bước 9 — Vòng đời, TTL và teardown

### 12.1. Các sự kiện vòng đời

Preview có thể được:

- Tạo khi PR đủ điều kiện.
- Cập nhật khi có commit mới.
- Tạm dừng khi pipeline thất bại.
- Hết hạn theo TTL.
- Hủy khi PR đóng hoặc merge.
- Thu hồi khẩn cấp khi có sự cố.
- Tạo lại từ commit và artifact đã xác minh.

Mỗi sự kiện cần idempotent để chạy lại không tạo tài nguyên trùng hoặc bỏ sót.

### 12.2. Thứ tự teardown

Một quy trình teardown có thể gồm:

1. Đánh dấu preview là terminating.
2. Chặn truy cập mới qua gateway và ingress.
3. Thu hồi session, token và workload identity.
4. Dừng workload và worker.
5. Xóa namespace, database/schema, volume, bucket và queue.
6. Xóa DNS record và route.
7. Thu hồi certificate hoặc credential riêng nếu cần.
8. Xác minh tài nguyên đã được xóa.
9. Ghi audit record và trạng thái hoàn tất.

Không xóa log cần cho điều tra hoặc audit retention. Teardown cần tuân theo chính sách lưu giữ của tổ chức.

### 12.3. Reconciliation định kỳ

Cleanup theo webhook PR có thể thất bại khi event bị mất hoặc controller lỗi. Cần một job định kỳ:

- So sánh preview inventory với PR/branch hiện hành.
- Tìm preview quá TTL.
- Phát hiện namespace không có owner hoặc metadata.
- Tìm DNS, ingress, volume và secret mồ côi.
- Tạo finding hoặc tự động teardown theo policy.
- Ghi bằng chứng và thông báo owner.

### 12.4. Ví dụ kiểm tra trạng thái preview

~~~yaml
preview_instance:
  id: pr-184
  repository: bluecart-web
  commit: 7c91a2f
  namespace: preview-pr-184
  url: pr-184.preview.example.test
  owner: storefront-team
  created_at: "2026-11-28T09:00:00Z"
  expires_at: "2026-11-30T09:00:00Z"
  status: active
  access:
    authenticated: true
    group: engineering-reviewers
  resources:
    database: preview-pr-184-db
    bucket: preview-pr-184-assets
    identity: preview-pr-184-workload
~~~

Đây là record minh họa. Không lưu secret value trong record; chỉ lưu resource ID hoặc secret reference.

## 13. Bước 10 — Giám sát và xử lý sự cố

### 13.1. Sự kiện cần theo dõi

- Preview được tạo, cập nhật, hết hạn hoặc hủy.
- Thay đổi ingress, DNS, network policy và access policy.
- Thay đổi service account và role binding.
- Secret được đọc hoặc cấp lại.
- Egress tới đích ngoài allowlist.
- Truy cập trái phép hoặc enumeration URL.
- Tăng đột biến request, CPU, memory hoặc storage.
- Preview chạy quá TTL.
- Cleanup thất bại hoặc tài nguyên mồ côi.
- Deployment digest thay đổi ngoài pipeline dự kiến.

### 13.2. Trường log hữu ích

Ghi preview ID, repository, PR, commit SHA, actor, identity, action, resource, timestamp, result và correlation ID. Không ghi secret, access token, password, session cookie hoặc payload nhạy cảm.

### 13.3. Khi preview bị compromise

1. Xác định preview, owner, commit và tài nguyên liên quan.
2. Chặn truy cập qua gateway và ingress.
3. Thu hồi token, session và workload identity.
4. Cô lập workload và egress theo quy trình incident response.
5. Giữ log, event và artifact cần thiết làm bằng chứng.
6. Xác định dữ liệu, service và preview khác có thể bị ảnh hưởng.
7. Kiểm tra pipeline và source nếu có dấu hiệu compromise từ PR.
8. Hủy hoặc rebuild môi trường từ source đã xác minh.
9. Thông báo owner và các bên liên quan theo quy trình.
10. Cập nhật policy và kiểm tra các preview tương tự.

### 13.4. Không để cleanup phá hủy bằng chứng

Khi có incident, teardown tự động có thể xóa trạng thái cần điều tra. Cần cơ chế hold hoặc quarantine có kiểm soát để đóng truy cập, cô lập workload và giữ bằng chứng theo quy trình. Sau khi incident owner cho phép, mới hoàn tất cleanup.

## 14. Bước 11 — Chỉ số đánh giá

| Chỉ số | Cách hiểu |
|---|---|
| Preview inventory coverage | Tỷ lệ preview có owner, PR và commit |
| Authenticated preview coverage | Tỷ lệ URL yêu cầu xác thực |
| Isolation coverage | Tỷ lệ preview có data, identity và network boundary theo policy |
| Secret exposure findings | Số finding về secret cấp sai hoặc bị lộ |
| TTL compliance | Tỷ lệ preview hết hạn đúng thời điểm |
| Teardown success rate | Tỷ lệ teardown được xác minh |
| Orphan resource count | Tài nguyên preview không còn owner |
| Production path violations | Kết nối preview tới production bị policy cấm |
| Untrusted PR secret exposure | Số job không tin cậy nhận secret nhạy cảm |
| Mean cleanup time | Thời gian từ khi PR đóng tới khi tài nguyên được thu hồi |

Chỉ số cần có phạm vi và mẫu số rõ. Ví dụ, teardown success rate phải tính trên các preview đã đến hạn và xác minh cả namespace, DNS, secret, database và storage theo thiết kế.

## 15. Case study: khắc phục preview của BlueCart

### 15.1. Hiện trạng

BlueCart tạo một preview URL cho mỗi PR. Các preview chạy chung cluster, dùng chung database schema và có thể truy cập từ Internet. Một số workflow nhận secret production để gọi dịch vụ thanh toán.

### 15.2. Phân tích

- Public URL chưa có authentication tạo entry point cho người ngoài.
- Database dùng chung tạo nguy cơ cross-preview data access.
- Secret production trong workflow làm tăng blast radius của PR không tin cậy.
- Payment production có thể nhận giao dịch thử nghiệm.
- Cleanup phụ thuộc duy nhất vào PR close event nên có thể bỏ sót tài nguyên.

### 15.3. Thiết kế mới

- Mỗi preview có namespace, service identity và database/schema riêng.
- URL đi qua access gateway và yêu cầu SSO.
- Dữ liệu dùng synthetic dataset.
- Payment và email chuyển sang sandbox.
- PR từ fork không nhận secret.
- Build và deploy preview dùng token ngắn hạn, scope giới hạn.
- Egress default deny và chỉ mở endpoint cần thiết.
- TTL 48 giờ, teardown khi PR đóng và reconciliation định kỳ.
- Inventory lưu owner, commit, resource ID và expiry.

### 15.4. Tiêu chí nghiệm thu

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Truy cập URL chưa đăng nhập | Bị từ chối |
| Reviewer ngoài nhóm được phép | Không truy cập được |
| Preview A đọc dữ liệu Preview B | Bị từ chối |
| Preview gọi payment production | Bị chặn |
| PR từ fork đọc production secret | Không có secret được cấp |
| PR đóng | Gateway, workload và tài nguyên được thu hồi |
| Cleanup webhook bị mất | Reconciliation phát hiện và xử lý |
| Egress tới endpoint ngoài policy | Bị chặn và ghi log |

### 15.5. Rủi ro còn lại

- Access gateway hoặc identity provider có thể trở thành dependency chung.
- Một số vendor sandbox có quota hoặc hành vi khác production.
- Shared cluster vẫn có rủi ro từ cluster-level vulnerability.
- Dữ liệu synthetic có thể không phản ánh mọi edge case.
- Teardown có thể cần giữ một số audit record theo retention policy.

Các rủi ro này cần owner, biện pháp bù đắp và lịch đánh giá lại.

## 16. Checklist thiết kế preview environment

- [ ] Có owner, mục đích và TTL cho từng preview.
- [ ] Đã xác định nguồn PR và mức độ tin cậy.
- [ ] URL yêu cầu authentication theo policy.
- [ ] Reviewer chỉ có quyền với preview được chỉ định.
- [ ] Namespace, identity và dữ liệu được cô lập.
- [ ] Không cấp production secret cho preview.
- [ ] Dùng synthetic hoặc dữ liệu đã được phê duyệt.
- [ ] Payment, email và vendor integration dùng sandbox hoặc mock.
- [ ] Ingress và egress theo nguyên tắc least privilege.
- [ ] Metadata endpoint và production control plane được bảo vệ.
- [ ] CI job có quyền tối thiểu và runner phù hợp trust level.
- [ ] Artifact được deploy theo digest và policy verification.
- [ ] DNS, TLS và certificate có vòng đời rõ.
- [ ] Teardown thu hồi identity, secret và tài nguyên.
- [ ] Reconciliation tìm được preview quá hạn và resource mồ côi.
- [ ] Log không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Có quy trình quarantine để giữ bằng chứng khi incident.
- [ ] Có test cross-preview, cross-tenant và production isolation.
- [ ] Có chỉ số TTL, teardown và orphan resource.

## 17. Bài tập tự kiểm tra

**Bài tập 1 — PR từ fork**

Một PR từ fork bên ngoài cần preview để reviewer kiểm tra UI. Hãy thiết kế workflow và access policy để preview hoạt động mà không cấp secret production.

Gợi ý: xác thực nguồn PR, workflow tin cậy do maintainer kiểm soát, build job không có secret, runner cô lập, dữ liệu synthetic, sandbox integration và access gateway cho reviewer.

**Bài tập 2 — Database dùng chung**

Nhiều preview dùng chung database cluster và schema. Hãy phân tích nguy cơ và đề xuất mức cô lập tối thiểu có thể kiểm chứng.

Gợi ý: database/schema hoặc tenant riêng, database role riêng, kiểm tra row-level hoặc tenant enforcement ở data layer, negative test cross-preview và TTL cleanup.

**Bài tập 3 — Preview không bị hủy**

Một PR đã merge nhưng namespace và DNS vẫn hoạt động. Hãy lập kế hoạch điều tra và teardown.

Gợi ý: xác định owner, commit, resource graph, access log; chặn truy cập; thu hồi credential; xóa ingress, namespace, data và DNS; chạy reconciliation và ghi audit.

**Bài tập 4 — Egress không kiểm soát**

Preview cần gọi payment sandbox, email sandbox và telemetry. Hãy thiết kế allowlist và các test xác minh.

Gợi ý: default deny, chỉ mở FQDN hoặc service endpoint cần thiết, kiểm thử luồng hợp lệ và bị cấm, ghi flow log và xác minh không có đường tới production.

## 18. Kết luận

Preview environment giúp reviewer kiểm tra thay đổi sớm và rút ngắn vòng phản hồi, nhưng mỗi môi trường mới cũng tạo URL, workload, identity, dữ liệu, secret và network path mới. Thiết kế an toàn cần xác định trust level của nguồn PR, cô lập tài nguyên, yêu cầu xác thực, dùng dữ liệu tổng hợp và sandbox, giới hạn quyền CI/CD, theo dõi hoạt động và tự động thu hồi toàn bộ tài nguyên khi hết vòng đời. TTL, teardown và reconciliation phải được kiểm chứng bằng inventory và bằng chứng thực tế để preview không trở thành một môi trường production phụ bị bỏ quên.
