# Kiểm soát truy cập và dữ liệu nhạy cảm trong môi trường thử nghiệm

Một nhóm phát triển đang kiểm thử tính năng checkout. Developer cần dữ liệu có hình dạng giống thực tế, CI cần tự chạy integration tests, QA cần đăng nhập vào preview, còn đội hỗ trợ muốn xem logs khi một test thất bại. Nếu mọi người cùng dùng một tài khoản quản trị, một database được sao chép từ production và một đường truy cập VPN rộng, nhóm có thể hoàn tất kiểm thử nhanh nhưng đã tạo ra nhiều đường truy cập dữ liệu nhạy cảm ngoài mục đích ban đầu.

Môi trường thử nghiệm thường bị đánh giá thấp về rủi ro vì nó không trực tiếp phục vụ khách hàng. Tuy nhiên, nó có thể chứa dữ liệu thật được sao chép, secrets có quyền cao, bản build chưa được review, log request, bản dump database và các integration có thể gây side effects. Một tài khoản test bị lộ đôi khi trở thành đường đi tới production nếu credentials hoặc network được chia sẻ.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các **golden paths**. Service catalog, software templates, self-service API, guardrails, CI/CD, vận hành nền tảng và đo trải nghiệm developer cần phối hợp để môi trường thử nghiệm vừa dễ sử dụng vừa bảo vệ đúng dữ liệu và quyền.

Nguyên tắc bao trùm:

> **Môi trường thử nghiệm chỉ được truy cập dữ liệu và tài nguyên cần cho mục đích kiểm thử, bởi đúng danh tính, trong đúng thời hạn và qua những đường được kiểm soát. Dữ liệu càng nhạy cảm thì phạm vi, quyền, thời hạn và bằng chứng kiểm soát càng phải chặt.**

Bài học đi qua threat model, phân loại dữ liệu, identity, authorization, cách ly tenant, dữ liệu synthetic và production-derived, secrets, network, logs, quyền của CI, vòng đời truy cập, audit, incident response, policy-as-code và cách đo hiệu quả.

## 1. Vì sao môi trường thử nghiệm cần kiểm soát như một hệ thống thật?

Một test environment có thể chứa nhiều thành phần nhạy cảm:

- **Dữ liệu nghiệp vụ:** thông tin khách hàng, đơn hàng, địa chỉ, giao dịch, hợp đồng hoặc lịch sử hỗ trợ.
- **Thông tin xác thực:** mật khẩu, access token, API key, private key, certificate và session cookies.
- **Dữ liệu vận hành:** logs, traces, crash dumps, test reports, request/response samples và bản sao backup.
- **Thông tin kiến trúc:** hostname nội bộ, account IDs, network topology, IAM roles và dependency graph.
- **Mã chưa tin cậy:** pull request từ fork, dependencies mới hoặc script do contributor cung cấp.
- **Quyền của automation:** build runners, test agents, deployment controllers và workload identities.

Rủi ro không chỉ là một người đọc được một bản ghi. Một môi trường thử nghiệm có thể:

1. Cho phép sửa hoặc xóa dữ liệu production qua credential dùng chung.
2. Gửi email, SMS, payment hoặc event thật khi test chạy.
3. Là nơi lưu dữ liệu nhạy cảm trong logs và artifacts với quyền đọc rộng.
4. Cho phép mã PR chưa review đọc token CI hoặc truy cập metadata service.
5. Giữ tài khoản, bucket, database snapshot và quyền truy cập sau khi preview hết hạn.
6. Trở thành điểm pivot từ một team/tenant sang tài nguyên của team khác.

**Không được suy luận rằng non-production đồng nghĩa non-sensitive.** Mức bảo vệ phải dựa trên dữ liệu, quyền, luồng kết nối, người dùng và mục đích thực tế.

## 2. Threat model: bảo vệ điều gì, khỏi ai và qua đường nào?

Trước khi chọn RBAC, network policy hoặc masking tool, cần mô tả threat model. Một mô hình thực dụng trả lời:

| Câu hỏi | Ví dụ cho môi trường checkout |
| --- | --- |
| **Tài sản cần bảo vệ?** | Dữ liệu khách hàng, payment test tokens, test DB, logs, CI credentials. |
| **Ai truy cập?** | Developer, QA, contractor, CI runner, workload, platform operator. |
| **Nguồn đe dọa?** | Sai cấu hình, tài khoản bị chiếm, contributor độc hại, dependency bị xâm nhập, thao tác nhầm. |
| **Đường truy cập?** | Portal, API, VPN, preview URL, database endpoint, secret manager, CI logs. |
| **Hành động rủi ro?** | Read, export, update, delete, impersonate, create credentials, call external API. |
| **Tác động?** | Lộ dữ liệu, gian lận, side effects, vi phạm retention, downtime, chi phí. |
| **Bằng chứng cần có?** | Identity, decision, resource, action, time, source IP/workload và kết quả. |

### Những kịch bản cần kiểm tra

| Kịch bản | Vì sao có thể xảy ra | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| Developer xem dữ liệu team khác | Shared cluster, bucket hoặc role quá rộng. | Tenant-aware authorization, resource scoping, negative tests. |
| CI job từ fork đọc token | Workflow cấp secrets trước khi chạy code PR. | Untrusted build isolation, không inject privileged credentials. |
| QA chia sẻ tài khoản admin | Dùng chung password để giảm thao tác cấp quyền. | SSO, named identities, role assignment và audit cá nhân. |
| Test gọi API production | Config sai nhưng network/credential vẫn cho phép. | Sandbox integrations, egress controls, scoped credentials. |
| Dữ liệu bị lộ trong logs | Application log nguyên request hoặc headers. | Data minimization, redaction, access control, retention. |
| Môi trường hết hạn nhưng quyền còn | Cleanup chỉ xóa namespace. | Identity/resource inventory, revoke và reconciliation. |

Threat model cần bao gồm **người dùng hợp lệ nhưng thao tác sai**, không chỉ attacker bên ngoài. Một thao tác debug hoặc export dữ liệu có thể gây sự cố dù người thực hiện không có ý đồ xấu.

## 3. Phân loại dữ liệu trước khi cấp quyền

Không thể quyết định mức truy cập nếu không biết dữ liệu thuộc nhóm nào và được dùng vào mục đích gì. Tổ chức nên có hệ thống phân loại phù hợp với chính sách của mình.

| Nhóm dữ liệu | Ví dụ | Cách dùng trong testing |
| --- | --- | --- |
| **Public** | Tài liệu công khai, dữ liệu được phép công bố. | Có thể dùng nếu tuân thủ license và nguồn. |
| **Internal** | Metadata vận hành, thông tin nội bộ không công khai. | Chỉ cấp cho nhóm có nhu cầu công việc. |
| **Confidential** | Thông tin khách hàng, hợp đồng, tài chính hoặc nghiệp vụ chưa công bố. | Không sao chép mặc định; cần biện pháp và quyền được duyệt. |
| **Restricted / highly sensitive** | Credentials, dữ liệu định danh nhạy cảm, payment data hoặc khóa mã hóa. | Tránh đưa vào test environment thông thường; chỉ xử lý trong phạm vi được phê duyệt đặc biệt. |
| **Synthetic** | Dữ liệu giả lập không đại diện trực tiếp cho cá nhân thật. | Phù hợp cho đa số fixtures nếu được tạo an toàn. |
| **Derived / aggregated** | Thống kê, dữ liệu tổng hợp từ production. | Đánh giá khả năng suy luận hoặc tái nhận dạng trước khi chia sẻ. |

Tên gọi **masked**, **anonymized**, **test copy** hoặc **sanitized** không tự chứng minh dữ liệu đã an toàn. Một tập dữ liệu đã xóa tên vẫn có thể nhận diện cá nhân qua địa chỉ, thời điểm, giá trị hiếm hoặc kết hợp với nguồn khác.

### Gắn metadata phân loại vào dữ liệu

Dataset nên có tối thiểu:

- Owner/data steward.
- Classification và permitted purpose.
- Source/lineage: synthetic, public hay derived from production.
- Processing method và version.
- Approved environments/tenants.
- Retention/expiry và cleanup method.
- Access groups/roles và audit requirements.

Platform có thể cung cấp metadata schema và enforcement points; **data owner** chịu trách nhiệm xác nhận mục đích và quyền sử dụng dữ liệu domain.

## 4. Data minimization: chỉ đưa vào những gì test cần

Biện pháp hiệu quả nhất thường là **không đưa dữ liệu không cần thiết vào môi trường thử nghiệm**.

Một quy trình giảm thiểu dữ liệu có thể gồm:

1. Xác định câu hỏi kiểm thử và fields cần để tái hiện hành vi.
2. Loại bỏ bảng, cột, bản ghi và lịch sử không liên quan.
3. Dùng synthetic fixtures nếu có thể.
4. Nếu cần dữ liệu bắt nguồn từ production, giới hạn sample theo mục đích và thời gian.
5. Xử lý các trường định danh, dữ liệu nhạy cảm và liên kết chéo.
6. Kiểm tra dữ liệu đầu ra bằng rule và review thích hợp.
7. Cấp quyền có thời hạn và ghi lineage.
8. Xóa dataset, bản tạm, export và bản backup theo policy.

Ví dụ: để kiểm thử quy trình tính phí giao hàng, team có thể cần vùng giao, trọng lượng, loại sản phẩm và trạng thái đơn hàng. Họ có thể **không cần tên, số điện thoại, địa chỉ đầy đủ hoặc thông tin thanh toán của khách hàng thật**.

Data minimization giúp giảm cả rủi ro truy cập lẫn khối lượng cần bảo vệ, sao lưu và xóa.

## 5. Synthetic data, masking, tokenization và anonymization

Các kỹ thuật này có mục tiêu khác nhau; không nên xem chúng là từ đồng nghĩa.

| Kỹ thuật | Cách hoạt động | Giới hạn cần hiểu |
| --- | --- | --- |
| **Synthetic generation** | Tạo dữ liệu giả theo schema, quan hệ và phân bố mong muốn. | Có thể không phản ánh mọi đặc điểm production; generator cũng cần kiểm tra. |
| **Masking** | Thay hoặc che một số giá trị, ví dụ email/phone. | Các trường còn lại có thể vẫn nhận diện hoặc liên kết được. |
| **Tokenization** | Thay giá trị bằng token; bảng ánh xạ được bảo vệ riêng. | Token vẫn có thể liên kết tới bản gốc; hệ thống mapping là tài sản nhạy cảm. |
| **Pseudonymization** | Thay định danh trực tiếp bằng định danh giả nhưng vẫn có thể liên kết. | Không đồng nghĩa dữ liệu đã vô danh. |
| **Anonymization / de-identification** | Áp dụng biện pháp nhằm giảm hoặc loại bỏ khả năng nhận diện theo tiêu chí xác định. | Hiệu quả phụ thuộc bối cảnh, dữ liệu phụ trợ và phương pháp; cần đánh giá tái nhận dạng. |
| **Aggregation** | Tổng hợp dữ liệu thành thống kê/nhóm. | Nhóm quá nhỏ hoặc kết hợp nhiều chiều vẫn có thể tiết lộ cá nhân. |

### Một ví dụ dễ gây hiểu nhầm

Xóa cột **customer_name** nhưng giữ nguyên postcode, exact_timestamp, purchase_amount và rare_product có thể vẫn làm một người được nhận diện khi kết hợp với dữ liệu khác. Masking một email nhưng giữ nguyên user ID production cũng không loại bỏ khả năng liên kết.

**Không dùng thuật ngữ anonymized như một kết luận kỹ thuật hoặc pháp lý nếu chưa có đánh giá phù hợp.** Phương pháp xử lý và mức rủi ro phải được data/privacy owner xác nhận theo quy định áp dụng.

## 6. Synthetic dataset cần tái lập và có kiểm soát

Một bộ test data tốt không chỉ có giá trị giả; nó cần đúng quan hệ và bao phủ các kịch bản cần kiểm tra.

Một dataset cho orders-api có thể bao gồm:

- Đơn hàng thanh toán thành công.
- Giao dịch bị từ chối bởi payment sandbox.
- Hết hàng hoặc inventory timeout.
- Đơn hàng bị hủy và hoàn tiền giả lập.
- Hai event trùng lặp hoặc đến sai thứ tự.
- Tài khoản có quyền và không có quyền truy cập.
- Dữ liệu rỗng, lớn, sai định dạng và giá trị biên.

### Ví dụ recipe cho dữ liệu synthetic

~~~yaml
# Schema minh họa cho IDP, không phải CRD chuẩn có sẵn.
apiVersion: platform.example.org/v1alpha1
kind: TestDatasetRecipe
metadata:
  name: checkout-synthetic-v4
spec:
  ownerTeamId: team-checkout
  classification: synthetic
  generator:
    image: registry.example.org/testdata/checkout-generator
    digest: sha256:replace-with-real-digest
    seed: 21704
  schemaVersion: orders-schema-v18
  scenarios:
    - successful-payment
    - declined-payment
    - inventory-timeout
    - duplicate-event
    - unauthorized-access
  integrations:
    payment: sandbox-only
    email: sink-only
  lifecycle:
    deleteWithEnvironment: true
    ttlHours: 24
~~~

Ví dụ dùng digest placeholder, không phải hash image thực để chạy. Trong thực tế cần pin generator artifact, schema, seed và cấu hình sinh dữ liệu để có thể tái tạo kết quả. Dataset synthetic vẫn phải được kiểm tra để không vô tình nhúng dữ liệu thật hoặc thông tin bí mật.

## 7. Khi nào được dùng dữ liệu bắt nguồn từ production?

Có những lỗi chỉ xuất hiện với quy mô, phân bố hoặc quan hệ dữ liệu thực tế. Khi synthetic data không đáp ứng, việc dùng production-derived data cần một quy trình riêng.

### Cổng phê duyệt tối thiểu

1. **Nhu cầu:** ghi rõ test case nào không thể đáp ứng bằng synthetic/aggregate data.
2. **Data owner:** xác định người có thẩm quyền chấp thuận mục đích sử dụng.
3. **Classification:** xác định loại dữ liệu, vùng lưu trữ, quyền riêng tư và nghĩa vụ liên quan.
4. **Minimization:** chỉ lấy các trường và bản ghi cần thiết.
5. **Transformation:** áp dụng phương pháp xử lý đã được đánh giá, không chỉ đổi tên.
6. **Re-identification assessment:** kiểm tra khả năng liên kết với nguồn khác.
7. **Access boundary:** giới hạn người, workload, network, export và thời hạn.
8. **Audit and retention:** lưu lineage, approval, processing version và ngày hết hạn.
9. **Verification:** kiểm tra dataset sau xử lý trước khi cho phép sử dụng.
10. **Cleanup:** xóa bản sao, staging files, exports và backups theo policy.

### Không đưa dữ liệu thật vào chỉ vì staging “giống production”

Parity cần thiết có thể đạt bằng schema, engine version, API contracts, identity model, network controls và data shape đại diện. **Không cần sao chép toàn bộ thông tin khách hàng hoặc credentials thật** để kiểm tra phần lớn luồng phát hành.

Nếu không thể xử lý dữ liệu an toàn, thay đổi cách kiểm thử: dùng dữ liệu tổng hợp, test trong vùng production được bảo vệ, hoặc mô phỏng tình huống theo evidence đã được xử lý phù hợp.

## 8. Identity: phân biệt người dùng, automation và workload

Một IDP phải nhận biết **ai đang yêu cầu**, **ai đang cấp tài nguyên** và **ứng dụng nào đang sử dụng tài nguyên**. Gộp các vai trò này vào một tài khoản admin làm mất khả năng giới hạn và truy vết.

| Loại danh tính | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Human identity** | Developer, QA, reviewer, operator. | Đăng nhập SSO, yêu cầu và sử dụng môi trường theo quyền cá nhân. |
| **Build identity** | CI job/build runner. | Đọc source, build/test và publish artifact theo scope. |
| **Provisioning identity** | Environment controller/IaC runner. | Cấp hoặc thu hồi resource theo policy. |
| **Deployment identity** | CD/GitOps controller. | Apply artifact/config vào target được ủy quyền. |
| **Workload identity** | orders-api trong testing. | Gọi đúng database/API/queue được phép. |
| **Integration identity** | Connector tới sandbox provider. | Truy cập dịch vụ ngoài với quyền và thời hạn giới hạn. |

Các identity này có thể được hiện thực bằng OIDC, service accounts, managed identities, workload federation hoặc cơ chế tương đương. Công nghệ cụ thể tùy nền tảng; điều quan trọng là **không chia sẻ credential có quyền rộng qua các vai trò**.

### Human identity và service account không thể thay thế nhau

Một developer có thể được quyền **yêu cầu** tạo test environment nhưng không cần quyền trực tiếp tạo cloud account hoặc đọc mọi secrets. Controller thực hiện bằng machine identity giới hạn. Khi audit, cần giữ cả actor yêu cầu và execution identity.

## 9. Authentication và authorization là hai bước khác nhau

- **Authentication (AuthN):** xác định danh tính là ai hoặc workload nào.
- **Authorization (AuthZ):** quyết định danh tính đó được thực hiện hành động gì trên resource nào, trong điều kiện nào.

Đăng nhập SSO thành công không có nghĩa developer được đọc database hoặc xem logs của tất cả teams. Tương tự, một workload có token hợp lệ vẫn có thể không có quyền truy cập một resource cụ thể.

### Ma trận quyền ví dụ

| Actor | Xem catalog | Tạo preview | Đọc test DB | Xem logs team khác | Đọc prod secret |
| --- | --- | --- | --- | --- | --- |
| Developer thuộc team | Theo quyền tổ chức | Qua self-service policy | Qua workload/DB role phù hợp | Không mặc định | Không mặc định |
| QA được mời vào dự án | Theo project scope | Nếu được cấp quyền | Theo test role cần thiết | Không mặc định | Không mặc định |
| Untrusted PR build | Metadata công khai cho job | Không trực tiếp provision đặc quyền | Không mặc định | Không | Không |
| Test workload identity | Chỉ metadata cần thiết | Không | Chỉ DB được bind | Không | Không |
| Environment controller | Metadata phục vụ nhiệm vụ | Có trong scope | Không cần đọc data plaintext nếu không có lý do | Theo nhiệm vụ | Không mặc định |
| Production workload | Theo runtime scope | Không | Chỉ resource production được cấp | Không | Chỉ secrets được cấp cho workload |

Ma trận chỉ minh họa. Tổ chức cần định nghĩa role thực, scope, ngoại lệ và quyền theo resource; không biến các hàng này thành cấu hình quyền mặc định mà chưa đánh giá.

## 10. RBAC: vai trò theo nhiệm vụ

**Role-Based Access Control (RBAC)** gán tập quyền vào vai trò, rồi gán người dùng hoặc nhóm vào vai trò đó.

Ví dụ vai trò trong IDP:

- **Environment Viewer:** xem status, metadata và links của môi trường thuộc scope.
- **Environment Developer:** tạo, cập nhật hoặc xóa preview theo quota.
- **Environment Maintainer:** quản lý profile và xử lý môi trường của team.
- **Data Test User:** truy cập dataset/DB test được phép, với quyền read/write cần thiết.
- **Security Reviewer:** xem policy assessments và audit evidence trong phạm vi.
- **Platform Operator:** vận hành control plane và xử lý incident theo quy trình.

### RBAC cần scope

Role EnvironmentDeveloper không nên mặc định áp dụng toàn tổ chức. Có thể gán theo:

- Team hoặc project.
- Service.
- Environment class/instance.
- Namespace/account/region.
- Resource hoặc dataset.
- Thời hạn membership.

Một role có tên đúng nhưng scope quá rộng vẫn tạo rủi ro. **RBAC giải quyết “vai trò nào có quyền gì”; nó cần kết hợp resource scoping và điều kiện để trả lời “ở đâu, khi nào và trên đối tượng nào”.**

## 11. ABAC: quyết định theo thuộc tính và ngữ cảnh

**Attribute-Based Access Control (ABAC)** đánh giá các thuộc tính của actor, resource, action và environment context.

Một quyết định có thể xem xét:

- Actor thuộc team nào, có đang làm việc cho project này không?
- Environment có classification nào, còn lease hay đã hết hạn?
- Resource thuộc account/region/tenant nào?
- Hành động là read, export, write, delete hay administer?
- Request đến từ thiết bị/session/workload có đáp ứng điều kiện không?
- Có approval hoặc ticket hợp lệ cho dữ liệu nhạy cảm không?

### Policy ví dụ (minh họa)

~~~text
allow read dataset when:
  actor.team == dataset.ownerTeam
  AND actor.role in {"developer", "qa"}
  AND dataset.classification in {"synthetic", "approved-test"}
  AND environment.classification == "testing"
  AND environment.status == "ready"
  AND environment.expiresAt > now()
  AND request.purpose in dataset.allowedPurposes
deny when:
  environment.classification == "testing"
  AND resource.environmentClass == "production"
~~~

Đây là pseudo-policy để giải thích, không phải cú pháp của một policy engine cụ thể. Trong thực tế, phải xử lý **deny precedence, missing attributes, policy version, time source, evaluation errors và audit**. Khi thiếu thuộc tính quan trọng, mặc định an toàn thường là deny hoặc yêu cầu bổ sung evidence, thay vì tự coi là allow.

### RBAC và ABAC bổ trợ nhau

RBAC giúp tạo vai trò dễ hiểu và quản trị; ABAC giúp giới hạn theo team, resource, classification, purpose và expiry. Không cần chọn một trong hai cho toàn hệ thống.

## 12. Least privilege và quyền theo thời gian

**Least privilege** nghĩa là chỉ cấp đúng quyền cần thiết cho đúng mục đích, scope và khoảng thời gian cần thiết.

Một developer debug lỗi có thể cần đọc logs của preview trong một giờ, không cần quyền admin cloud cả ngày. Một test workload cần đọc/ghi schema test của chính nó, không cần quyền quản lý toàn bộ database server.

### Các thực hành hữu ích

1. Tách read, write, export, delete và administer thành các hành động riêng.
2. Cấp quyền theo resource/tenant/environment cụ thể.
3. Dùng quyền ngắn hạn khi có thể; tránh access keys dài hạn.
4. Yêu cầu phê duyệt riêng cho dữ liệu nhạy cảm hoặc thao tác phá hủy.
5. Tự động thu hồi quyền khi hết thời hạn, người dùng rời team hoặc environment bị xóa.
6. Định kỳ rà soát quyền thực tế, không chỉ danh sách role mong muốn.
7. Ghi nhận ngoại lệ với owner, lý do, phạm vi và ngày hết hạn.

### Just-in-Time access

Một workflow JIT (Just-in-Time) có thể cho phép:

- Developer chọn environment và lý do truy cập.
- Policy xác định role read-only hoặc elevated cần thiết.
- Owner/security approver chấp thuận nếu classification yêu cầu.
- Hệ thống cấp quyền có TTL và ghi audit.
- Hết TTL, quyền tự thu hồi; gia hạn phải qua đánh giá lại.

JIT không phải lúc nào cũng cần approval thủ công. Với synthetic test data có rủi ro thấp, policy có thể tự cấp quyền read/write theo team và environment. Với production-derived restricted data, yêu cầu kiểm soát cao hơn.

## 13. Tenant isolation: không để một team nhìn thấy team khác

Một cluster dùng chung có thể tiết kiệm chi phí nhưng làm tăng yêu cầu cách ly. Tenant có thể là team, project, customer, business unit hoặc một môi trường riêng.

Các lớp cần đánh giá:

| Lớp | Kiểm soát ví dụ | Điều cần kiểm chứng |
| --- | --- | --- |
| **Identity** | Service accounts/roles riêng theo tenant. | Workload A không impersonate identity B. |
| **API/control plane** | Tenant scope trong authorization và query filters. | Không thể truy vấn resource ID của tenant khác để vượt quyền. |
| **Network** | Network policies, security groups, private endpoints. | Traffic east-west/egress bị giới hạn thực tế. |
| **Compute** | Namespace, node pools hoặc cluster separation theo risk. | Không có privilege/container escape path ngoài threat model. |
| **Storage** | Bucket, database/schema, encryption keys và ACL theo tenant. | Không đọc chéo qua object ID, prefix hoặc query. |
| **Cache/queue** | Tenant-aware keys, topics, consumer identities. | Không lẫn messages, sessions hoặc cache records. |
| **Observability** | RBAC/filtering ở logs, traces và dashboards. | User không đọc payload hoặc log team khác. |

**Namespace không phải ranh giới bảo mật hoàn chỉnh.** Nó cần IAM, network, storage, runtime admission và quyền control plane phù hợp. Với dữ liệu hoặc threat model nghiêm ngặt, có thể cần account/cluster riêng thay vì chia sẻ một cluster.

## 14. Network boundaries và egress control

Ngay cả khi ứng dụng không được cấp credential production, một đường mạng mở có thể tạo điều kiện cho lỗi cấu hình hoặc khai thác khác.

### Những hướng traffic cần xem

- **Ingress:** ai có thể mở preview URL, truy cập admin endpoint hoặc gọi database?
- **Egress:** workload có thể kết nối endpoint nào, internet nào, metadata service nào?
- **East-west:** service của team A có thể gọi DB/API của team B không?
- **Control plane:** workload có thể gọi Kubernetes API hoặc cloud management endpoints với quyền nào?
- **DNS:** tên production có resolve được từ testing không?
- **Shared gateway:** traffic được phân biệt theo tenant/environment và identity ra sao?

### Default deny và allowlist

Một profile test có thể mặc định chặn egress tới production account, production DB, live payment, metadata endpoints nhạy cảm và network quản trị. Sau đó chỉ mở những dependency sandbox đã được duyệt.

Network policy cần được **kiểm tra bằng traffic thực**. Việc tạo một Kubernetes NetworkPolicy hoặc security group rule không tự chứng minh dataplane đang enforce đúng, nhất là khi CNI, cloud routing hoặc private endpoints có semantics riêng.

### Khi cần truy cập dịch vụ dùng chung

Chỉ mở endpoint, port, protocol và identity cần thiết. Ghi owner của dependency, purpose, thời hạn và cách revoke. Không mở toàn bộ subnet chỉ vì một test runner cần gọi một API.

## 15. Secrets và credentials trong test environments

Một secret trong test có thể ít quyền hơn production, nhưng vẫn có thể gây thiệt hại nếu dùng chung hoặc để lộ.

### Những loại bí mật thường gặp

- Database passwords và connection credentials.
- OAuth client secrets, access/refresh tokens.
- API keys của payment/email/SMS sandbox.
- Private keys, signing keys, certificates.
- CI tokens, registry credentials, cloud credentials.
- Encryption keys và tokenization mappings.

### Nguyên tắc quản lý

1. Lưu secret trong secret manager hoặc hệ thống chuyên trách.
2. Dùng secret reference trong manifest; không ghi plaintext vào Git, image, CI output hoặc catalog.
3. Tách secret theo environment, service và workload identity.
4. Cấp quyền đọc theo least privilege và purpose.
5. Ưu tiên short-lived/dynamic credentials khi hệ thống hỗ trợ.
6. Rotate/revoke khi hết hạn, nghi bị lộ hoặc workload kết thúc.
7. Không log token, headers, environment dumps hoặc secret values.
8. Kiểm tra bản cũ thực sự bị revoke sau rotation.

**Secret manager không tự làm mọi thứ an toàn.** Nếu test workload có quyền đọc production secret, việc lưu secret trong vault không sửa được lỗi authorization. Identity scope và access policy vẫn là điểm cưỡng chế.

## 16. CI/CD và mã chưa tin cậy

Pull request từ fork hoặc contributor mới có thể thay đổi Dockerfile, package lifecycle scripts, tests, build steps và dependencies. Các lệnh ấy có thể thực thi code tùy ý.

**Không đưa production secrets hoặc privileged provisioning credentials vào job chạy code PR chưa tin cậy.**

### Tách các ngữ cảnh

| Ngữ cảnh | Quyền phù hợp |
| --- | --- |
| Untrusted PR build | Đọc source cần thiết, build/test trong sandbox; không có prod secrets, không có cloud admin. |
| Trusted main-branch build | Quyền publish artifact có giới hạn, provenance rõ. |
| Provisioning controller | Tạo resources theo approved profile, không chạy mã PR trong credential context. |
| Deployment controller | Deploy artifact digest đã được chấp nhận tới target được phép. |
| Test workload | Truy cập dependencies sandbox đã bind. |

### Luồng tham khảo

~~~mermaid
flowchart LR
    PR["Fork / untrusted PR"]
    BUILD["Isolated build and tests"]
    ART["Artifact + provenance"]
    REQ["Authenticated deploy request"]
    CTRL["Trusted IDP controller"]
    POLICY["AuthZ / policy / quota"]
    PREVIEW["Restricted test environment"]
    PR --> BUILD --> ART
    ART --> REQ --> CTRL --> POLICY --> PREVIEW
    PR -. "No privileged token" .-> CTRL
~~~

Một workflow CI có thể chia nhiều job và nhiều identity. Điểm quan trọng là **untrusted code không được chạy trong cùng quyền với control plane**. Với fork PR, cần xác minh actor/maintainer approval theo chính sách trước khi cấp preview có truy cập nội bộ.

## 17. Dữ liệu nhạy cảm có thể rò qua logs, traces và artifacts

Một môi trường có DB riêng nhưng log pipeline dùng chung và cho nhiều người đọc vẫn có thể làm lộ dữ liệu.

### Những vị trí dễ bị bỏ sót

- Request/response bodies.
- Authorization headers, cookies, query parameters.
- SQL statements có literal values.
- Crash dumps, heap dumps, core files.
- CI console output và test reports.
- Screenshots/video của browser tests.
- Object storage và artifact bundles.
- APM traces, baggage fields và exception messages.
- Backup, snapshots và temporary exports.

### Quy tắc telemetry

1. Không log credentials, access tokens, private keys hoặc session cookies.
2. Không log toàn bộ payload mặc định; chỉ ghi fields cần chẩn đoán.
3. Redact/mask dữ liệu nhạy cảm ở nguồn hoặc trước khi gửi đến hệ thống tập trung.
4. Phân quyền đọc logs/traces theo service, environment, team và classification.
5. Đặt retention, lifecycle và cleanup cho logs/artifacts như dữ liệu thực.
6. Tránh đưa customer IDs, email hoặc thông tin nhạy cảm vào metric labels.
7. Kiểm thử redaction bằng dữ liệu canary giả lập.
8. Khi cần giữ evidence incident, dùng quy trình retention/approval riêng.

Redaction ở UI không đủ nếu raw log vẫn lưu nguyên giá trị và có thể tải xuống qua API. Cần kiểm tra **nguồn lưu, quyền truy cập, export path và bản sao**.

## 18. Access vào database và công cụ quản trị

Database thường là nơi tập trung nhiều dữ liệu và quyền mạnh. Không nên để developer chia sẻ một tài khoản admin cho tất cả test environments.

### Thiết kế quyền theo mục đích

| Vai trò | Quyền ví dụ |
| --- | --- |
| Application workload | Quyền trên schema/table cần cho service, không phải server administrator. |
| Developer | Truy vấn dữ liệu test trong scope; write nếu cần và được policy cho phép. |
| QA | Thực hiện test scenarios; không mặc định quyền quản trị schema. |
| Migration job | Quyền thay đổi schema trong workflow đã được duyệt. |
| Backup/restore controller | Quyền backup/restore theo quy trình và account riêng. |
| Platform operator | Quản lý provisioning/network; không mặc định đọc nội dung dữ liệu. |

### Một số biện pháp

- Tách database/schema/tenant theo rủi ro và nhu cầu.
- Dùng database roles riêng cho app, migration và read-only debugging.
- Cấp connection credentials qua workload identity/secret manager.
- Hạn chế export/dump và kiểm soát nơi lưu.
- Bật audit phù hợp cho truy cập nhạy cảm.
- Dùng TLS và encryption at rest theo policy.
- Thu hồi quyền và connection sessions khi environment hết hạn.

**Encryption không thay thế authorization.** Một người có quyền giải mã và quyền đọc database vẫn có thể truy cập dữ liệu; cần kiểm soát cả key access và data access.

## 19. Self-service API cần kiểm tra access policy ở backend

Portal chỉ là một client. CLI, CI, webhook và automation khác có thể gọi cùng API. Vì vậy **mọi quyết định quyền phải được thực hiện ở backend có thẩm quyền**, không chỉ ẩn nút trong giao diện.

### Các bước admission

1. Xác thực actor/machine identity.
2. Xác định service, environment, tenant, owner và classification.
3. Kiểm tra action và resource scope.
4. Kiểm tra purpose, approval và expiry nếu policy yêu cầu.
5. Kiểm tra data profile, secret refs, network targets và integrations.
6. Kiểm tra quota, lifecycle và resource ownership.
7. Tạo request ID, policy decision ID và audit record.
8. Thực hiện workflow bằng machine identity có scope.
9. Xác minh observed result và công bố status.

### Ví dụ request (minh họa)

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: TestEnvironmentAccessRequest
metadata:
  name: checkout-qa-session
spec:
  actor:
    subjectRef: sso://users/qa-42
    teamId: team-checkout
  target:
    environmentId: orders-pr-217
    environmentClass: testing
  action: read-test-data
  purpose: verify-checkout-regression
  data:
    datasetRef: dataset://checkout-synthetic-v4
    classification: synthetic
  access:
    role: qa-read-write
    ttlMinutes: 60
  approval:
    requiredByPolicy: false
~~~

Đây là schema ví dụ, không phải API có sẵn. Backend phải lấy actor và team membership từ nguồn tin cậy, không tin subjectRef hay teamId do client tự khai; approval.requiredByPolicy cũng là kết quả của policy engine, không phải quyền user tự bật/tắt.

### Response phải giải thích được quyết định

Một request bị từ chối nên trả **reason code**, policy reference và hướng xử lý an toàn, ví dụ:

> ACCESS_DENIED_DATA_CLASSIFICATION: dataset thuộc nhóm confidential, trong khi profile testing hiện tại chỉ cho phép synthetic data. Hãy chọn dataset synthetic hoặc gửi yêu cầu đánh giá theo quy trình data owner.

Không trả chi tiết bí mật về policy nội bộ hoặc dữ liệu của team khác khi giải thích.

## 20. Just-in-Time access và approval cho dữ liệu rủi ro cao

Không phải mọi test data cần phê duyệt thủ công. Nhưng với dữ liệu nhạy cảm, cần một đường truy cập có giới hạn:

~~~mermaid
sequenceDiagram
    actor User as Developer / QA
    participant API as IDP Access API
    participant POL as Policy engine
    participant OWNER as Data owner / approver
    participant IAM as IAM / Secret manager
    participant DATA as Test data resource
    User->>API: Request access + purpose + duration
    API->>POL: Evaluate actor, environment, classification
    alt Synthetic data and allowed role
      POL-->>API: Auto-allow within scope
    else Sensitive data requires approval
      POL->>OWNER: Approval request + evidence
      OWNER-->>POL: Approve / deny / request changes
    end
    POL-->>API: Decision + expiry + scope
    API->>IAM: Grant short-lived scoped access
    IAM-->>API: Grant reference
    API-->>User: Access active + expiry
    Note over API,IAM: Expiry/revoke and audit
    IAM->>DATA: Enforce scoped access
~~~

### Approval phải có nội dung

Một phê duyệt tốt nêu:

- Dataset/resource và classification.
- Người yêu cầu, team và purpose.
- Những hành động được phép (read, write, export).
- Môi trường và tenant scope.
- Thời hạn và điều kiện thu hồi.
- Data owner/approver và policy version.

Một nút Approve không có scope hoặc expiry dễ biến thành quyền lâu dài. Ngoại lệ phải có **owner, lý do, phạm vi và thời điểm kết thúc**.

## 21. Vòng đời access: cấp, rà soát, thu hồi

Quyền truy cập không chỉ cần đúng lúc cấp. Cần được cập nhật khi team membership, environment status, data classification hoặc mục đích thay đổi.

### Những sự kiện thu hồi

- Người dùng rời team/project hoặc tài khoản bị vô hiệu hóa.
- Access request hết TTL.
- Environment bị xóa, chuyển owner hoặc chuyển classification.
- Dataset hết hạn/được thu hồi khỏi testing.
- Credential bị rotate, revoke hoặc nghi bị lộ.
- Incident yêu cầu ngắt quyền khẩn cấp.
- Role/policy thay đổi làm quyền cũ không còn hợp lệ.

### Reconciliation

Một access reconciler có thể so sánh:

- Grants đang tồn tại tại IAM/database/secret manager.
- Membership và approval hiện tại.
- Environment/dataset lifecycle và expiry.
- Policy version và ngoại lệ đã cấp.

Nếu một grant còn tồn tại sau expiry, cần revoke hoặc chuyển sang trạng thái cần xử lý; không chỉ cập nhật portal thành expired. Nếu provider API tạm lỗi, hiển thị **revocation pending** và cảnh báo owner/security theo mức rủi ro.

## 22. Audit trail: ai đã truy cập gì và vì sao?

Audit cần đủ thông tin để điều tra nhưng không biến log thành nơi lưu dữ liệu nhạy cảm.

Một record có thể gồm:

| Field | Ý nghĩa |
| --- | --- |
| eventId / correlationId | Liên kết request và các bước thực thi. |
| actorId / actorType | Người hoặc machine identity thực hiện. |
| action | read, write, export, grant, revoke, delete... |
| resourceRef | Resource ID và scope. |
| environmentId / tenantId | Ngữ cảnh truy cập. |
| dataClassification / purpose | Phân loại và mục đích đã được chấp thuận. |
| decision / reasonCode | Allow, deny, approval required hoặc error. |
| policyRef / policyVersion | Quy tắc được áp dụng. |
| timestamp / source | Thời điểm và nguồn phát sinh. |
| result / bytes / outcome | Kết quả đủ để điều tra nếu phù hợp. |

Không ghi password, token, raw sensitive payload hoặc toàn bộ SQL result vào audit. Với thao tác export, có thể ghi **ai export, dataset nào, scope, thời điểm, destination policy và số lượng records** theo mức được phép.

### Audit phải được bảo vệ

- Hạn chế quyền sửa/xóa log.
- Đồng bộ thời gian và bảo vệ tính toàn vẹn.
- Có retention theo classification và incident requirements.
- Giới hạn truy cập security audit cho đúng người.
- Có cảnh báo cho hành động bất thường như bulk export, privilege escalation hoặc truy cập ngoài giờ theo risk model.

## 23. Incident response khi dữ liệu hoặc credentials bị lộ

Khi phát hiện secret trong CI log hoặc dữ liệu nhạy cảm bị export khỏi test environment, cần có quy trình rõ ràng.

### Các bước xử lý

1. **Contain:** chặn truy cập/egress, vô hiệu hóa session hoặc workload có nguy cơ.
2. **Revoke/rotate:** thu hồi credential và grants bị ảnh hưởng theo mức độ ưu tiên.
3. **Scope:** xác định resource, dataset, người dùng, environment, logs và bản sao liên quan.
4. **Preserve evidence:** giữ audit/log cần thiết theo incident policy, giới hạn người xem.
5. **Assess impact:** dữ liệu nào bị truy cập, thay đổi, export hoặc gửi tới bên ngoài?
6. **Notify/escalate:** theo quy trình tổ chức và nghĩa vụ áp dụng.
7. **Remediate:** xóa bản sao trái phép, sửa IAM/network/config, tăng test coverage.
8. **Recover:** dựng lại môi trường/credentials an toàn và xác minh.
9. **Learn:** cập nhật golden path, policy, runbook và training.

Không xóa logs theo TTL thông thường khi chúng đang là evidence của incident cần giữ. Ngược lại, việc giữ evidence phải có **quyền, scope, owner và retention** rõ, tránh giữ vô hạn toàn bộ dữ liệu.

### Không chỉ rotate một token

Nếu token xuất hiện trong CI log, cần tìm nơi token được copy: artifacts, build caches, screenshots, test reports, chat notifications và developer workstations. Rotate credential mà không xử lý bản sao và quyền đọc log có thể không giải quyết hết rủi ro.

## 24. Cleanup môi trường phải thu hồi cả dữ liệu và quyền

Môi trường thử nghiệm có TTL thường tạo nhiều tài nguyên ngoài namespace:

~~~mermaid
flowchart TB
    ENV["orders-pr-217 environment"]
    APP["Workloads / namespace"]
    DB["Dedicated test database"]
    BUCKET["Test object storage"]
    IAM["Workload identity / grants"]
    SEC["Test secret bindings"]
    DNS["Preview URL / ingress"]
    LOG["Logs / test reports"]
    SHARED["Shared sandbox broker"]
    ENV -->|"delete by ownership"| APP
    ENV -->|"delete by retention policy"| DB
    ENV -->|"delete test objects"| BUCKET
    ENV -->|"revoke"| IAM
    ENV -->|"revoke access/binding"| SEC
    ENV -->|"remove"| DNS
    ENV -->|"retain or expire separately"| LOG
    ENV -. "remove consumer binding only" .-> SHARED
~~~

### Cleanup có kiểm chứng

1. Xác minh environment ID, owner, TTL, deletion reason và generation.
2. Ngăn truy cập mới và dừng workload theo policy.
3. Thu hồi workload identities, database roles, sessions và secret grants.
4. Xóa database, buckets, volumes, queues và resources dedicated theo retention.
5. Gỡ DNS/ingress/load balancer và các mappings.
6. Gỡ binding/consumer riêng, không xóa shared resource còn người dùng.
7. Xử lý logs, reports, backups theo retention/evidence requirements.
8. Đối soát IAM/provider inventory; ghi CleanupFailed nếu còn resource chưa xác minh.
9. Release quota theo kết quả thực và cập nhật catalog/audit.

**Xóa namespace không đồng nghĩa xóa quyền và dữ liệu.** Một environment chỉ được báo Deleted khi những tài nguyên cần thu hồi đã được xác minh hoặc được chuyển sang retained state hợp lệ với owner/thời hạn riêng.

## 25. Policy-as-code và guardrails trong golden path

Policy-as-code giúp áp dụng cùng quy tắc ở portal, CLI, CI/CD và controller.

Một bộ policy có thể kiểm tra:

- Environment class và data classification có tương thích không?
- Dataset source/lineage có được phép ở testing không?
- Actor và workload identity có đúng owner/scope không?
- Secret reference có thuộc environment/service không?
- Egress có mở tới production/live endpoints không?
- Preview có TTL, owner và quota hợp lệ không?
- Export, bulk query, debug access có cần approval không?
- Resource có shared/retained lifecycle hay được phép delete không?

### Policy phải chạy ở điểm cưỡng chế

Portal có thể hiển thị cảnh báo, nhưng API/IAM/network/storage/database/runtime phải thực thi quyết định. Nếu chỉ ẩn nút Export trên UI, user có thể gọi API trực tiếp hoặc dùng credential khác.

### Fail closed hay fail open?

Khi policy engine hoặc identity provider không sẵn sàng, cần định nghĩa hành vi theo rủi ro:

- Với quyền đọc synthetic data trong sandbox, có thể cho phép một số thao tác ít rủi ro nếu đã có cache/decision hợp lệ và policy quy định.
- Với restricted data, production-derived data hoặc grant quyền mới, **không nên tự động allow khi không đánh giá được policy**.
- Khi không thể xác minh cleanup/revocation, phải hiển thị pending/unknown và cảnh báo phù hợp.

Không có một lựa chọn fail-open/fail-closed duy nhất cho mọi action. Quyết định phải được lập thành policy và thử trong điều kiện lỗi.

## 26. Kiểm thử bảo mật: positive và negative tests

Một test environment an toàn phải chứng minh cả **đường được phép hoạt động** lẫn **đường bị cấm thực sự bị chặn**.

| Test case | Kết quả mong đợi |
| --- | --- |
| Developer team A xem metadata service thuộc team A. | Allow theo quyền. |
| Developer team A đọc dataset synthetic của team A. | Allow trong scope. |
| Developer team A truy cập dataset confidential của team B. | Deny và audit. |
| Test workload đọc DB test được bind. | Allow theo DB role. |
| Test workload thử đọc production DB. | Deny ở IAM và/hoặc network theo thiết kế. |
| Test workload thử đọc production secret. | Deny. |
| PR fork build yêu cầu privileged cloud token. | Không được cấp. |
| QA access request hết TTL. | Grant bị thu hồi, access mới bị từ chối. |
| Preview bị xóa. | DB, bucket, DNS, identity và bindings được đối soát. |
| App log chứa canary secret giả. | Redaction/alert hoạt động; secret không xuất hiện ở sink không được phép. |
| Policy engine unavailable khi yêu cầu restricted data. | Không tự động cấp quyền. |
| User thử bulk export vượt scope. | Deny hoặc approval theo policy, có audit. |

### Kiểm thử trong môi trường an toàn

Không cần thử dùng production credentials thật để chứng minh deny. Có thể dùng **canary resources**, test-only secrets và sandbox targets do platform/security thiết kế. Test cần kiểm tra đúng provider enforcement, không chỉ mock policy engine.

## 27. Cách tổ chức self-service mà không làm developer phải chờ ticket

Mục tiêu là cung cấp một hành trình rõ ràng:

1. Developer chọn service/template và environment profile.
2. IDP tự chọn dataset synthetic phù hợp, sandbox dependencies và workload identity.
3. Policy engine kiểm tra actor, classification, purpose, quota và TTL.
4. API cấp resources/permissions theo scope, trả request ID và trạng thái.
5. Developer mở preview hoặc chạy test, xem logs được phân quyền.
6. Nếu cần dữ liệu nhạy cảm hơn, UI chỉ ra owner/approval workflow.
7. Khi hết hạn, quyền và resource được thu hồi có kiểm chứng.

### Giao diện nên cho biết

- Environment owner và những người/nhóm có quyền.
- Dataset classification, source và permitted purpose.
- Access role và thời điểm hết hạn.
- Dependencies được kết nối (sandbox/live) và quyền tương ứng.
- Những action bị cấm và lý do ở mức an toàn.
- Link tới audit, logs, support và cách request access.

Không hiển thị raw secrets hoặc chi tiết dữ liệu nhạy cảm chỉ để “minh bạch”. **Minh bạch về quyền và trạng thái** khác với công khai giá trị bí mật.

## 28. Service catalog và nguồn dữ liệu có thẩm quyền

Catalog giúp developer tìm owner, môi trường và resource links. Nhưng catalog không nên trở thành nơi lưu dữ liệu nhạy cảm hoặc tự quyết định quyền.

| Thuộc tính | Nguồn có thẩm quyền thường gặp | Catalog nên làm gì |
| --- | --- | --- |
| Service/owner/team | Service registry/team directory | Hiển thị owner và contact. |
| Environment status/TTL | Environment controller | Hiển thị lifecycle, expiry, status link. |
| Data classification/lineage | Data catalog/data owner | Hiển thị metadata theo quyền. |
| User/group membership | SSO/identity provider | Link tới nguồn, không tự tạo membership. |
| Effective permissions | IAM/database/policy provider | Tóm tắt role/scope/expiry, ghi observedAt. |
| Secret reference metadata | Secret manager | Hiển thị reference khi được phép, không giá trị secret. |
| Network boundaries | Cloud/network controller | Link policy/evidence, không chỉ nhãn isolated. |
| Audit events | Audit/log platform | Link theo quyền, giới hạn nội dung nhạy cảm. |

Catalog có thể cache metadata nhưng cần **source, timestamp, freshness và access control**. Nếu nguồn không truy cập được, hiển thị Stale/Unknown thay vì khẳng định quyền vẫn còn hợp lệ.

## 29. Chỉ số đo hiệu quả bảo vệ và trải nghiệm developer

Không nên đo thành công bằng số policy được tạo hoặc số lần access bị từ chối. Mục tiêu là **đúng người truy cập đúng dữ liệu cần thiết, các đường trái phép bị chặn, developer hoàn tất công việc thuận lợi**.

| Nhóm | Metric gợi ý | Cách diễn giải |
| --- | --- | --- |
| **Access governance** | Tỷ lệ grants có owner, purpose, scope và expiry. | Đánh giá khả năng quản lý quyền. |
| **Least privilege** | Tỷ lệ workloads/roles đạt policy scope và không có wildcard ngoài chuẩn. | Kết hợp review quyền thực tế. |
| **Sensitive data coverage** | Tỷ lệ datasets có classification, lineage, owner và retention. | Không chỉ đếm dataset được gắn nhãn. |
| **Synthetic adoption** | Tỷ lệ test workflows dùng synthetic fixtures khi phù hợp. | Phân nhóm theo use case. |
| **Isolation violations** | Sự kiện cross-team/cross-environment được xác minh. | Điều tra nguyên nhân và tác động. |
| **Secret exposure** | Sự cố credential xuất hiện ở logs/artifacts/repositories. | Theo dõi prevention và response time. |
| **Access review latency** | Thời gian cấp quyền JIT hợp lệ tới khi usable. | Tránh approval flow tạo bottleneck. |
| **Revocation timeliness** | Tỷ lệ grants hết hạn được thu hồi trong mục tiêu. | Kiểm tra provider state, không chỉ portal. |
| **Cleanup completeness** | Tỷ lệ environment cleanup thu hồi cả data, secrets, IAM và resources. | Đối soát provider inventory. |
| **Policy friction** | Tỷ lệ deny do config sai/false positive so với deny hợp lệ. | Cải thiện golden path, không hạ chuẩn an toàn. |
| **DX task success** | Developer hoàn tất preview/test/debug mà không cần hỗ trợ thủ công. | Kết hợp telemetry và phỏng vấn. |
| **Incident response time** | Thời gian containment, revoke và xác định scope. | Theo dõi theo mức độ nghiêm trọng. |

### Ví dụ tính coverage

Giả sử có **120 datasets** được dùng trong testing; **108 datasets** có owner, classification, source/lineage và expiry đầy đủ.

\[
\text{Sensitive data governance coverage}
=\frac{108}{120}\times100\%=90\%
\]

Đây là số liệu minh họa. 12 dataset còn lại cần được tìm hiểu: có thể là fixtures mới, bản sao chưa đăng ký hoặc data không còn owner. Không được coi coverage cao là bằng chứng dữ liệu đã được anonymize hoặc quyền đã được enforce.

### Đừng tối ưu bằng cách làm policy yếu đi

Nếu số lần access deny tăng, có thể policy mới đang chặn đúng những đường trước đây mở quá rộng; cũng có thể rule quá khó hiểu hoặc false positive. Cần phân loại **valid deny, invalid request, false positive và backend failure** trước khi điều chỉnh.

## 30. Tình huống thực tế: môi trường checkout có dữ liệu và quyền dùng chung

Một công ty có tám nhóm backend. Team checkout tạo preview cho orders-api và muốn QA truy cập để kiểm thử:

- Database preview được seed từ bản sao production hàng tuần; script chỉ xóa tên và email.
- Mọi developer dùng chung một tài khoản DB có quyền đọc/ghi toàn database server.
- CI runner cấp từ token có quyền ghi repository và truy cập secrets production.
- Preview gọi chung queue với production để “giống thật”.
- Payment config ghi sandbox, nhưng workload vẫn có live API key cũ.
- Logs chứa request headers và payload để debug.
- QA được gửi một URL preview và mật khẩu dùng chung qua chat.
- Khi PR đóng, namespace bị xóa nhưng DB snapshot, identity và secret grants còn.

### Nhiệm vụ phân tích

1. Phân loại các dữ liệu và secrets trong database, queue, logs, CI và chat.
2. Xác định threat paths có thể làm lộ dữ liệu hoặc gây side effects.
3. Thay bản sao production bằng synthetic data hoặc quy trình production-derived data được đánh giá và phê duyệt.
4. Thiết kế human identities riêng cho developer và QA; loại bỏ tài khoản dùng chung.
5. Tách build, provisioning, deployment và workload identities; ngăn fork PR nhận privileged credentials.
6. Tách queue/topic và payment sandbox credentials; enforce egress/identity để chặn live.
7. Thiết kế RBAC/ABAC cho dataset, DB, logs và preview URL theo team, purpose và TTL.
8. Xây JIT workflow nếu một test case thực sự cần dữ liệu nhạy cảm hơn.
9. Định nghĩa audit record và redaction cho logs/traces/artifacts.
10. Thiết kế cleanup bao gồm DB, snapshots, IAM, secret bindings, DNS và retained evidence.
11. Viết negative tests cho truy cập cross-team, prod DB, prod secret, live payment và export.
12. Chọn metrics về governance coverage, isolation violations, revocation, DX và incident response.

### Một phương án tham khảo

Đổi dataset mặc định thành **synthetic checkout fixtures** có version/seed; nếu một lỗi đặc thù yêu cầu dữ liệu production-derived, thực hiện workflow có data owner, minimization, transformation, re-identification assessment, TTL và audit. Developer/QA dùng SSO identities riêng, được cấp quyền theo team và environment. Workload test có identity riêng chỉ đọc/ghi DB test và queue sandbox; payment integration chỉ có sandbox credentials, còn network policy chặn live endpoints. CI build từ fork chạy trong sandbox không có secrets đặc quyền. Logs redact headers/payload, có RBAC và retention. Khi preview hết hạn, controller revoke access/identity, xóa resource dedicated và đối soát snapshots/secret grants; shared resources chỉ gỡ binding.

**Điểm quyết định:** quyền và data scope được enforce ở backend/provider. Một nhãn testing, URL khó đoán hoặc mật khẩu gửi riêng không chứng minh môi trường an toàn.

## 31. Lộ trình triển khai capability trong IDP

### Giai đoạn 1 — Khảo sát dữ liệu và access paths

- Liệt kê environments, datasets, secrets, external integrations và người dùng.
- Xác định nguồn data lineage, owner, classification và retention.
- Kiểm tra human/build/provisioner/workload identities.
- Lập bản đồ network, logs, exports, backups và cleanup.

### Giai đoạn 2 — Chọn golden path có rủi ro thấp

- Bắt đầu bằng profile preview dùng synthetic data.
- Tích hợp SSO, team ownership, workload identity và secret references.
- Cung cấp sandbox endpoints, egress policy và TTL.
- Công bố access roles, API contract và reason codes.

### Giai đoạn 3 — Enforcement và kiểm thử

- Thực thi RBAC/ABAC ở API/IAM/database/network/storage.
- Tách untrusted PR build khỏi privileged controller.
- Chạy positive/negative tests cho dữ liệu và quyền.
- Kiểm tra log redaction, access expiry, cleanup và revocation.

### Giai đoạn 4 — Pilot với developer/QA

- Để developer tự tạo preview, mời QA, xem logs và xóa môi trường.
- Đo time-to-access, valid denials, false positives và task completion.
- Thu feedback về quy trình phê duyệt, hướng dẫn và lỗi khó hiểu.

### Giai đoạn 5 — Mở rộng dữ liệu có kiểm soát

- Thêm quy trình production-derived data khi có nhu cầu thực và owner.
- Bổ sung export controls, JIT access, data lineage và audit.
- Tích hợp catalog và security dashboards.
- Rà soát định kỳ role, service accounts, retained data và external access.

~~~mermaid
flowchart LR
    A["Inventory data and identities"]
    B["Classify data + define owners/purpose"]
    C["Design roles, tenant and network boundaries"]
    D["Golden path with synthetic data"]
    E["Enforce policy + negative tests"]
    F["Developer/QA pilot + DX metrics"]
    G["Controlled expansion + audit/review"]
    A --> B --> C --> D --> E --> F --> G
    G -. "feedback and reassessment" .-> B
~~~

## 32. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Hướng điều chỉnh |
| --- | --- | --- |
| **Non-production mặc định là non-sensitive.** | Bỏ qua dữ liệu và credentials thật trong test. | Phân loại theo nội dung và đường truy cập. |
| **Mask tên/email rồi gọi là anonymized.** | Có thể tái nhận dạng qua fields còn lại. | Data minimization và đánh giá re-identification. |
| **Dùng một tài khoản admin DB cho mọi người.** | Không truy vết cá nhân, quyền quá rộng. | SSO, named identities và DB roles theo nhiệm vụ. |
| **RBAC không có resource scope.** | Role một team truy cập toàn bộ environments. | Scope theo team/service/environment/resource. |
| **Chỉ kiểm tra quyền ở portal.** | API/CLI vẫn có thể bị gọi trực tiếp. | Authorization tại backend và provider. |
| **Chỉ có namespace isolation.** | IAM, network, storage, logs và control plane vẫn có thể chia sẻ. | Defense in depth và negative tests. |
| **CI từ fork nhận secrets.** | Mã chưa tin cậy có thể exfiltrate token. | Untrusted build sandbox và identity riêng. |
| **Sandbox flag là đủ chặn live API.** | Credential/network live vẫn dùng được. | Sandbox credentials, IAM và egress enforcement. |
| **Logs ghi toàn bộ headers/payload.** | Tạo kho dữ liệu nhạy cảm thứ hai. | Minimize, redact, access control và retention. |
| **JIT grant không có expiry.** | Quyền debug tồn tại vô thời hạn. | TTL, revoke và reconciliation. |
| **Chỉ xóa namespace khi PR đóng.** | DB, snapshots, identity, secrets còn tồn tại. | Resource inventory và verified cleanup. |
| **Policy engine lỗi thì tự allow mọi request.** | Mất kiểm soát với dữ liệu nhạy cảm. | Risk-based failure mode; deny khi không thể xác minh quyền cao. |
| **Audit log chứa plaintext secrets.** | Log trở thành mục tiêu có giá trị cao. | Metadata-only audit và secret redaction. |
| **Đếm policy denials như thành công.** | Có thể che false positives và UX kém. | Phân loại denial, backend failure và task completion. |
| **Không có data owner.** | Không ai chịu trách nhiệm mục đích và retention. | Owner/steward rõ trong catalog và policy. |

## 33. Checklist trước khi mở môi trường thử nghiệm

### Dữ liệu

- [ ] Dataset có classification, owner, source/lineage, purpose và expiry.
- [ ] Synthetic data được ưu tiên; production-derived data có quy trình phê duyệt riêng.
- [ ] Masking/tokenization được đánh giá về khả năng liên kết và tái nhận dạng.
- [ ] Data minimization và retention/cleanup được xác định.
- [ ] Logs, traces, reports, exports, snapshots và backups được xem là data stores cần bảo vệ.

### Identity và quyền

- [ ] Human, build, provisioning, deployment và workload identities tách biệt.
- [ ] SSO/named identities thay cho tài khoản dùng chung.
- [ ] RBAC có scope; ABAC xét team, resource, classification, purpose và expiry.
- [ ] Quyền đọc, ghi, export, delete và administer được phân biệt.
- [ ] JIT/approval có owner, purpose, scope và TTL khi cần.
- [ ] Grant/secret/DB sessions được revoke và đối soát khi hết hạn.

### Network và automation

- [ ] Testing không có đường mặc định tới production data/API/queues.
- [ ] Egress, DNS, metadata endpoints và east-west traffic được kiểm soát.
- [ ] CI từ untrusted PR không nhận privileged credentials.
- [ ] Secret manager references không bị thay bằng plaintext trong Git/logs/images.
- [ ] Sandbox integrations không gây side effects thật.

### Audit, vận hành và DX

- [ ] Audit ghi actor, action, resource, decision, purpose, policy và thời điểm.
- [ ] Có log redaction, access control và retention.
- [ ] Negative tests chứng minh đường truy cập bị cấm thực sự bị chặn.
- [ ] Cleanup thu hồi data, IAM, secrets, DNS và resources ngoài cluster.
- [ ] Catalog hiển thị owner, classification, expiry và nguồn trạng thái.
- [ ] Có runbook incident, revocation và data exposure.
- [ ] Đo access latency, valid denial, false positive, isolation, cleanup và developer task success.

## 34. Ghi nhớ

- **Môi trường thử nghiệm vẫn có thể chứa dữ liệu nhạy cảm và quyền mạnh.** Không phân loại rủi ro dựa trên tên dev/test/staging.
- **Phân loại và giảm thiểu dữ liệu trước khi cấp quyền.** Synthetic fixtures là lựa chọn mặc định hữu ích; production-derived data cần owner, purpose, transformation, đánh giá tái nhận dạng và retention.
- **Authentication xác định danh tính; authorization quyết định hành động trên resource nào.** Đăng nhập thành công không đồng nghĩa được truy cập mọi dữ liệu.
- **Tách human, build, provisioner, deployment và workload identities.** Không chia sẻ admin credentials hoặc production secrets với test jobs.
- **RBAC và ABAC bổ trợ nhau:** role theo nhiệm vụ cần scope theo team, environment, resource, classification, purpose và thời hạn.
- **Network, IAM, database, storage, queue và observability phải cùng enforce boundary.** Namespace hoặc sandbox flag riêng lẻ không đủ.
- **CI chạy mã PR chưa tin cậy phải bị cô lập**, không nhận privileged tokens hoặc secrets ngoài mục đích.
- **Logs, traces, test reports, screenshots, artifacts và backups đều có thể chứa dữ liệu nhạy cảm**; cần minimization, redaction, access control và retention.
- **JIT access, audit, rotation, revocation và cleanup** làm cho quyền có vòng đời thay vì tồn tại mãi.
- **Policy phải được kiểm thử bằng positive và negative tests**, gồm truy cập cross-team/cross-environment và đường tới production.
- **IDP là sản phẩm nội bộ:** golden path tốt làm cho cách truy cập an toàn trở thành mặc định dễ dùng, có lý do từ chối rõ và đo được DX.

**Câu hỏi tự ôn tập:** Một QA cần kiểm thử checkout trên preview được seed từ dữ liệu bắt nguồn từ production; CI chạy test từ fork; ứng dụng gọi payment sandbox nhưng còn một credential live cũ; logs có request headers; preview sẽ hết TTL sau một ngày. Hãy thiết kế **phân loại và xử lý dữ liệu, identity/role, approval/JIT, network/egress, secret handling, log redaction, audit, negative tests và cleanup**. Làm thế nào để chứng minh QA và workload chỉ truy cập đúng dữ liệu cần thiết, trong đúng thời gian, và không thể chuyển sang production?
