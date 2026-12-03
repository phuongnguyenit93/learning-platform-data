# Đo coverage của security control: Chứng minh kiểm soát bảo mật được áp dụng đúng phạm vi

## 1. Vấn đề: “đã có kiểm soát” không có nghĩa mọi đường tấn công đều được bảo vệ

Một nền tảng SaaS triển khai xác thực tại API gateway, phân quyền ở backend và mã hóa dữ liệu trong database. Báo cáo thiết kế đánh dấu ba ô “Authentication: Yes”, “Authorization: Yes”, “Encryption: Yes”. Tuy nhiên, một worker xuất CSV không đi qua gateway, một endpoint gRPC gọi repository trực tiếp, và bản sao lưu dữ liệu chưa được kiểm soát bằng khóa hoặc quyền tương ứng. Đội phát triển biết **có** các cơ chế bảo mật, nhưng không biết **chúng bao phủ những gì và những gì còn bỏ sót**.

**Coverage của security control** là mức độ một biện pháp kiểm soát được thiết kế, triển khai, áp dụng và xác minh đối với **toàn bộ phạm vi yêu cầu bảo vệ**. Coverage hữu ích để trả lời:

1. Tập tài sản, đường gọi, tài nguyên, phiên bản và môi trường nào **phải** được kiểm soát?
2. Trong tập đó, vị trí nào đã có kiểm soát phù hợp?
3. Kiểm soát có **thực sự cưỡng chế hoặc phát hiện** như hợp đồng thiết kế hay chỉ tồn tại trong cấu hình?
4. Bằng chứng kiểm tra còn hiệu lực không và còn thiếu trường hợp nào?
5. Rủi ro còn lại nằm ở đâu; khi nào phải chặn phát hành hoặc ưu tiên khắc phục?

Trong module **Secure Design Principles**, bài này thuộc chương **Verification**. Mục tiêu là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và giảm bề mặt tấn công** bằng những phép đo có thể kiểm chứng trước và sau triển khai.

### Kết quả học tập

Sau bài, người học có thể:

- Định nghĩa phạm vi và mẫu số của một phép đo coverage mà không bỏ sót những đường khó quan sát.
- Phân biệt **control existence, applicability, deployment, enforcement, effectiveness** và **evidence freshness**.
- Tính các metric coverage theo số lượng, rủi ro, điều kiện bắt buộc và theo nhóm.
- Thiết kế control matrix, measurement pipeline, negative tests và báo cáo chênh lệch.
- Kiểm tra bypass ở API, background jobs, mạng, database, identity, secrets và logging.
- Đặt quality gates để coverage tăng có ý nghĩa, không biến thành chỉ số “xanh giả”.

## 2. Thế nào là một security control?

Security control là cơ chế kỹ thuật, quy trình hoặc quyết định tổ chức giúp ngăn ngừa, phát hiện, giới hạn hoặc xử lý hậu quả của một rủi ro. Control phải gắn với **mục tiêu bảo vệ** và **điều kiện hoạt động**.

Ví dụ:

| Control | Mục tiêu | Phạm vi dự kiến | Bằng chứng cần có |
| --- | --- | --- | --- |
| Object-level authorization | Chặn actor truy cập tài nguyên không thuộc quyền | Mọi đường đọc/ghi resource nhạy cảm | Negative test actor A → resource B và audit quyết định |
| Workload identity | Không cho service giả mạo service khác | Giao tiếp service-to-service có bảo vệ | Chứng chỉ/identity policy + test peer không hợp lệ |
| DB least privilege | Hạn chế ảnh hưởng khi ứng dụng bị chiếm | Role và table/view trong production | Grants thực tế + thử truy vấn vượt quyền |
| Encryption at rest | Giảm rủi ro lộ dữ liệu từ storage không được phép | Primary, replica, object và backup liên quan | Storage policy, key binding và kiểm tra thực tế |
| Security audit | Truy vết thao tác nhạy cảm | Các hành động do chính sách yêu cầu ghi nhận | Event theo outcome, delivery và integrity test |
| Dependency fail-secure | Không mở quyền khi dependency không đáng tin | Các hành động cần authz, IdP, KMS hoặc policy | Fault injection timeout/invalid response |
| Restore gating | Không hồi sinh quyền/dữ liệu sai sau khôi phục | Mọi đường restore có thể phục vụ production | Diễn tập restore + authz/privacy reconciliation |

Một control có thể mang vai trò:

- **Preventive:** ngăn hành động trước khi tác hại xảy ra.
- **Detective:** ghi nhận/phát hiện hành động hoặc dấu hiệu bất thường.
- **Corrective/recovery:** giới hạn và khôi phục trạng thái sau sự cố.
- **Compensating:** kiểm soát thay thế được đánh giá và chấp thuận khi yêu cầu ban đầu chưa thể đáp ứng.

Không thể dùng một control thuộc nhóm khác thay thế tùy tiện. Ví dụ WAF, log và hệ thống cảnh báo không tự thay thế object-level authorization tại điểm đọc dữ liệu.

## 3. Năm cấp độ cần tách khi nói về coverage

Một con số duy nhất có thể che lấp sự khác biệt giữa “đã cài”, “đang bật”, “đang cưỡng chế” và “chứng minh được hoạt động”.

| Cấp độ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **1. Inventory coverage** | Đã biết đầy đủ đối tượng cần kiểm soát chưa? | Bao nhiêu endpoint/worker/data store có trong inventory? |
| **2. Design coverage** | Có policy/hợp đồng bảo vệ đối tượng đó không? | Export endpoint có quy tắc quyền theo tenant không? |
| **3. Deployment coverage** | Control đã được triển khai đúng môi trường chưa? | Service đã dùng middleware hoặc DB role phù hợp chưa? |
| **4. Enforcement coverage** | Đường thực thi thực sự không thể bypass control? | Caller trái quyền bị chặn qua HTTP, queue, CLI, gRPC? |
| **5. Verified effectiveness** | Test/bằng chứng còn hiệu lực chứng minh hành vi đúng? | Cross-tenant test chạy bằng principal thật, chưa hết hạn? |

**Coverage cao ở cấp 2 không đồng nghĩa cao ở cấp 5.** Một quy tắc IAM viết trong repository có thể chưa được deploy. Middleware có thể được cài ở gateway nhưng một endpoint khác được mở trực tiếp. Test có thể dùng quyền admin nên không thể chứng minh role ứng dụng bị giới hạn.

### Mức tin cậy của khẳng định

Đề xuất ghi một trong các trạng thái:

~~~text
NOT_INVENTORIED
IN_SCOPE_UNDESIGNED
DESIGNED_NOT_DEPLOYED
DEPLOYED_NOT_VERIFIED
VERIFIED_PASS
VERIFIED_FAIL
EVIDENCE_STALE
APPROVED_EXCEPTION
NOT_APPLICABLE_WITH_RATIONALE
~~~

Trạng thái này là mô hình đo lường, không phải chuẩn bắt buộc của mọi công cụ. Một **approved exception** vẫn là điểm có rủi ro còn lại, không tự biến thành VERIFIED_PASS.

## 4. Định nghĩa mẫu số trước khi tính phần trăm

Sai lầm lớn nhất thường xảy ra **trước khi tính toán**: không biết mẫu số gồm những gì.

Ví dụ báo cáo “96% API đã có authorization” nhưng tập đo chỉ gồm REST endpoint được khai báo trong một gateway. Hệ thống còn GraphQL, gRPC, WebSocket, scheduled jobs, mobile legacy API, export worker và đường truy cập trực tiếp database. Con số 96% đúng trên tập REST đã liệt kê nhưng sai nếu dùng để tuyên bố **toàn bộ hệ thống đã được bao phủ**.

### Quy trình xác định mẫu số

1. Chọn **mục tiêu rủi ro**: chống đọc chéo tenant, chống lộ secret, chống mất audit hay bảo vệ backup.
2. Xác định **đối tượng đủ điều kiện** cần áp dụng kiểm soát: endpoint, resource-action pair, workload, data set, storage, trust boundary hay recovery route.
3. Nêu **hệ thống, môi trường, phiên bản, tenant class và thời gian** của phép đo.
4. Thu inventory từ nhiều nguồn: route registry, service catalog, IaC, runtime discovery, DB metadata, logs, data lineage và owners.
5. Chứng minh điều kiện **in scope/out of scope**; mọi loại trừ phải có lý do, owner và thời hạn.
6. Khóa snapshot inventory/version để đo một kỳ; đồng thời giám sát drift khi tài sản mới xuất hiện.

**Mẫu số không được bằng số lượng control đã cài.** Nếu chỉ đếm những nơi đã có agent, asset chưa cài agent hoàn toàn biến mất khỏi báo cáo.

### Ví dụ mẫu số khác nhau

| Control | Đơn vị thích hợp | Không nên dùng đơn vị nào? |
| --- | --- | --- |
| Authorization | Actor/action/resource/entry-point cần quyết định quyền | Số controller có annotation |
| Data encryption | Data store/replica/backup chứa dữ liệu phân loại tương ứng | Số DB connection dùng TLS |
| Audit coverage | Loại sự kiện và điểm commit thuộc chính sách | Tổng số dòng log |
| Secret rotation | Credential/key thuộc inventory, có rotation contract | Số secret manager instance |
| Network restrictions | Các luồng mạng cần bảo vệ hoặc workload endpoint | Số firewall rule |
| Restore security | Recovery path × data set × scenario cần kiểm chứng | Số file backup tạo ra |

## 5. Đơn vị đo: coverage phải bám vào bất biến bảo mật

Không phải mọi control nên đo bằng endpoint. Với một use case nhạy cảm, **resource-action-entrypoint** thường chính xác hơn.

Ví dụ tính năng xuất hóa đơn:

~~~text
Resource: Invoice
Actions: read, update, export, delete
Entrypoints: REST, GraphQL, export worker, admin CLI
Tenancy: tenant-local, support cross-tenant with approval
Environments: staging, production, DR
~~~

Nếu chỉ đo “có annotation authenticated” ở bốn entrypoint, coverage kiểm soát **đăng nhập** có thể cao, nhưng chưa đo được **quyền trên hóa đơn**. Phải thiết kế kiểm tra actor/action/resource/tenant.

### Control requirement record

~~~yaml
requirement_id: SEC-AUTHZ-004
objective: "No cross-tenant invoice access"
control_type: preventive
applicability:
  resource_type: invoice
  actions: [read, update, export, delete]
  entrypoints: [rest, graphql, worker, admin-cli]
  environments: [production, dr]
evidence_required:
  - authenticated_principal
  - authorization_enforced_at_use_case
  - scoped_data_access
  - negative_cross_tenant_test
owner: "Billing Platform"
~~~

Đây là mẫu minh họa, không phải format chuẩn công cụ. Các thuật ngữ như environment và owner cần được chuẩn hóa theo tổ chức để tránh hai đội đếm khác nhau.

## 6. Công thức coverage cơ bản và giới hạn diễn giải

Với tập yêu cầu R đã xác định và đánh giá, gọi:

- **N**: tổng số đơn vị *in-scope* phải có security control.
- **P**: số đơn vị có bằng chứng còn hiệu lực rằng control đáp ứng tiêu chí.
- **F**: số đơn vị fail hoặc chưa kiểm chứng.

Khi mỗi đơn vị có trọng số như nhau:

\[
\operatorname{VerifiedCoverage} = \frac{P}{N}\times 100\%,\quad N>0
\]

Ví dụ: có 120 resource-action-entrypoint combinations cần object authorization; 96 tổ hợp có negative test và evidence đạt.

\[
\frac{96}{120}\times100\%=80\%
\]

**Kết luận đúng:** 80% các tổ hợp được inventory trong phạm vi đã chọn có bằng chứng qua tiêu chí quy định.

**Kết luận sai:** “Hệ thống ngăn được 80% các cuộc tấn công” hoặc “80% dữ liệu đã an toàn”. Coverage không tự bằng xác suất ngăn tấn công, không đo mức độ nghiêm trọng của 24 tổ hợp còn thiếu.

### Phân loại mẫu số trống

Nếu N = 0 vì không có đối tượng áp dụng, kết quả nên là **N/A có lý do**. Không tự gán 100%, bởi không có gì đã được kiểm chứng. Nếu N = 0 vì inventory lỗi hoặc chưa thu được dữ liệu, phải đánh dấu **UNKNOWN**, không được dùng N/A.

## 7. Ví dụ nhiều lớp coverage: một số đẹp có thể che rủi ro nghiêm trọng

Giả sử 120 tổ hợp hành động–tài nguyên đã được inventory:

| Nhóm | Tổng yêu cầu | Verified pass | Coverage |
| --- | ---: | ---: | ---: |
| Public read không chứa dữ liệu riêng | 80 | 78 | 97,5% |
| Business read/write | 25 | 17 | 68% |
| Privileged export và admin actions | 15 | 1 | 6,7% |
| **Tổng** | **120** | **96** | **80%** |

Tổng 80% nhưng nhóm tác vụ đặc quyền chỉ đạt 1/15. Nếu KPI chỉ nhìn tổng, đội có thể ưu tiên bổ sung test cho hai endpoint public dễ sửa để nâng tỷ lệ thay vì chặn đường xuất dữ liệu trái quyền.

### Metric bổ sung bắt buộc

- Coverage theo **criticality** (critical/high/medium/low).
- Tỷ lệ **mandatory control** đạt ở các luồng nhạy cảm.
- Số lỗ hổng chưa có bằng chứng hoặc đã fail ở **điểm nguy hiểm cao**.
- Coverage theo **tenant**, môi trường, entrypoint và dữ liệu.
- Danh sách ngoại lệ quá hạn, bằng chứng hết hiệu lực và asset chưa được inventory.

**Không cho phép một điểm thiếu critical được che bằng hàng nghìn điểm public pass.**

## 8. Coverage theo rủi ro: weighted coverage không được thay hard gate

Khi các đối tượng có mức rủi ro khác nhau, có thể gán trọng số được phê duyệt trước. Ví dụ critical = 5, high = 3, medium = 2, low = 1. Các con số này **chỉ minh họa phương pháp**, không phải thang đo tiêu chuẩn.

Với trọng số w của từng yêu cầu i:

\[
\operatorname{WeightedCoverage} =
\frac{\sum_{i=1}^{N} w_i \cdot p_i}{\sum_{i=1}^{N} w_i}\times100\%
\]

Trong đó p_i bằng 1 khi có bằng chứng đạt, bằng 0 nếu fail, chưa có bằng chứng hoặc bằng chứng đã hết hạn (nếu chính sách metric chọn cách tính bảo thủ). Trường hợp approved exception phải được ghi **riêng**, không mặc định đặt p_i = 1.

### Ví dụ định lượng

| Nhóm rủi ro | Tổng | Đạt | Trọng số | Điểm đạt / tổng điểm |
| --- | ---: | ---: | ---: | ---: |
| Critical | 10 | 8 | 5 | 40 / 50 |
| High | 20 | 18 | 3 | 54 / 60 |
| Medium | 30 | 27 | 2 | 54 / 60 |
| Low | 40 | 39 | 1 | 39 / 40 |
| **Tổng** | **100** | **92** | — | **187 / 210** |

Coverage đều trọng số là 92%. Coverage có trọng số là 187/210 ≈ **89,05%**.

Tuy nhiên vẫn có **2 thiếu sót critical**. Nếu chính sách quy định **không có control critical chưa được xác minh**, việc đạt 89,05% không có nghĩa được phép release.

### Hạn chế của weighted coverage

Trọng số mang tính quy ước, có thể bị thao túng. Một số rủi ro phi tuyến tính: một endpoint cấp admin không có authz có thể quyết định toàn bộ mức rủi ro, không thể cộng bù bằng các trường hợp khác. Vì vậy:

1. Ghi rõ cơ sở phân loại và người phê duyệt.
2. Công khai danh sách critical fails bên cạnh phần trăm.
3. Dùng **hard gates** cho điều kiện không thể thương lượng.
4. Không đổi trọng số hồi tố chỉ để đạt KPI.
5. Không coi risk weighting như phép tính xác suất bị tấn công.

## 9. Coverage của preventive, detective và recovery controls

Các nhóm control cần đơn vị và phép kiểm tra khác nhau:

| Nhóm | Câu hỏi coverage | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Preventive** | Hành động trái quyền có bị chặn trên mọi đường không? | Negative test và quyền/runtime config thật |
| **Detective** | Sự kiện rủi ro có tạo được tín hiệu chính xác và tới người xử lý không? | Test end-to-end event → ingestion → rule → alert |
| **Corrective** | Có khả năng cô lập, thu hồi hoặc sửa trạng thái sau phát hiện không? | Diễn tập action với quyền hạn và audit |
| **Recovery** | Có thể khôi phục dữ liệu và bất biến bảo mật trong phạm vi mục tiêu không? | Restore drill, RTO/RPO, authorization/privacy gates |

Đừng coi việc **gửi log** là tương đương với **phát hiện được tấn công**. Nếu event bị mất, sai trường hoặc detection rule không bao phủ một tình huống nguy hiểm, control detective chưa được chứng minh.

Đừng coi **backup job thành công** là coverage recovery; cần restore thử và kiểm tra dữ liệu sau khôi phục.

## 10. Scope và trust boundaries: những chỗ dễ bị bỏ sót

Một phép đo coverage phải tìm những đường đi làm kiểm soát không được gọi tới.

~~~mermaid
flowchart TD
    Client["Browser / Mobile / Partner"] --> Gateway["API gateway"]
    Gateway --> Usecase["Application use case + authz"]
    Usecase --> DB[("Primary DB")]
    Worker["Message consumer"] --> DB
    CLI["Support/admin CLI"] --> DB
    Report["Scheduled export"] --> Warehouse[("Warehouse")]
    DB --> CDC["CDC/Event bus"] --> Warehouse
    DB --> Backup["Backup / DR"]
    Policy["Policy service"] --> Usecase
    Gateway -. "Một phần đường đi" .-> Usecase
~~~

Sơ đồ cho thấy gateway không phải điểm vào duy nhất. Reviewer phải hỏi:

- Mọi worker, CLI, cron, gRPC, GraphQL, WebSocket và internal API có nằm trong mẫu số không?
- Query trực tiếp vào database, search, object storage và warehouse có được kiểm soát theo nhu cầu không?
- Có dữ liệu trong cache, CDN, export, replica và backup với quyền truy cập khác production không?
- Có service account dùng chung và bypass policy theo đường đặc quyền?
- Có phiên bản cũ, DR, blue-green, staging hoặc tenant class chưa được kiểm tra?
- Có endpoint không được thấy vì không có lưu lượng runtime gần đây?
- Có data flow mở rộng khi triển khai tính năng mới hoặc tích hợp vendor?

**Không thấy lưu lượng không chứng minh endpoint an toàn hoặc không tồn tại.** Cần đối soát discovery ở build/deploy và runtime; môi trường ít dùng vẫn có thể là đường xâm nhập.

## 11. Tạo control-to-surface matrix có thể hành động

Một bảng chuẩn giúp liên kết **control objective → đối tượng cần bảo vệ → trạng thái triển khai → test → owner → remediation**.

| Control ID | Surface | Required? | Runtime state | Evidence | Kết luận |
| --- | --- | --- | --- | --- | --- |
| AUTHZ-01 | REST /invoice/{id} | Có | Enforced | Cross-tenant E2E pass, build v42 | VERIFIED_PASS |
| AUTHZ-01 | GraphQL invoice query | Có | Enforced | Chỉ có unit test mock | DEPLOYED_NOT_VERIFIED |
| AUTHZ-01 | Invoice export worker | Có | Không có policy | Fault test cross-tenant fail | VERIFIED_FAIL |
| AUTHZ-01 | Admin CLI | Có | Chưa kiểm tra | Không có evidence | UNKNOWN / thiếu test |
| AUTHZ-01 | Public docs endpoint | Không | Không áp dụng object policy | Documented public scope | N/A có lý do |

Trong công cụ thực tế, có thể thêm:

- Threat ID / business impact, risk rating, data classification.
- Service, environment, tenant class, region, route/operation identifier.
- Responsible owner, control owner, evidence owner và due date.
- Policy version, image digest, deployment ID hoặc schema version.
- Timestamps: last tested, last deployed, last changed.
- Exceptions: approval, scope, expiration, compensating controls.

Không đặt status VERIFIED_PASS dựa trên một file Excel được điền thủ công mà không có liên kết tới bằng chứng, thời điểm và môi trường.

## 12. Xây dựng inventory đáng tin: kết hợp khai báo và quan sát

Một danh sách tài sản đầy đủ hiếm khi nằm trong một công cụ. Service catalog không biết mọi scheduled job; API gateway không biết những kết nối từ CLI; bảng backup inventory có thể không biết object version hoặc khóa giải mã cần dùng.

### Các nguồn có thể đối chiếu

| Nguồn | Có thể cho biết | Điểm mù cần xử lý |
| --- | --- | --- |
| OpenAPI/GraphQL/gRPC schema | API operations và contract công khai | Route động, hidden endpoints, job không qua API |
| Source-code route discovery | Handler, annotations, framework routes | Runtime routing/feature flags khác nhau |
| Infrastructure as Code | IAM, network, storage, policy khai báo | Drift, thay đổi thủ công, trạng thái triển khai thực tế |
| Runtime service discovery | Service instances, endpoints, workload identity | Endpoint không được gọi hoặc không được quan sát |
| Network flow logs | Luồng service-to-service thực tế | Không chứng minh mọi luồng tiềm năng hoặc nội dung hợp đồng |
| Database grants/metadata | Role, bảng, view và policy thực tế | Dữ liệu xuất sang cache/warehouse/backup |
| Data catalog/lineage | Dữ liệu, chủ sở hữu, nơi sao chép | File xuất thủ công hoặc nguồn chưa onboarding |
| CI/CD deployment registry | Build, image, environment và phiên bản | Các thay đổi ngoài pipeline |
| Threat model/ADR | Bất biến và control requirements | Tài liệu có thể lỗi thời |
| Backup catalog/DR test | Điểm khôi phục và nguồn dự phòng | Khả năng thực sự restore/đối soát chưa chứng minh |

**Đối soát hai chiều** là quan trọng: khai báo có mà runtime không có có thể là deployment chưa thành công; runtime có mà inventory không có có thể là shadow endpoint hoặc tài sản chưa được đưa vào quản trị.

### Quy tắc khi có mâu thuẫn

Nếu inventory không nhất quán, không tự xóa đối tượng khỏi mẫu số để tỷ lệ tăng. Ghi **discovered_unowned**, **orphan**, **runtime_only** hoặc **policy_unknown** và giao người chịu trách nhiệm xác minh.

Một đường ít traffic nhưng có quyền cao vẫn cần được đo, kể cả chưa có request mẫu trong 30 ngày.

## 13. Coverage ở cấp thiết kế: policy nào bảo vệ tài sản nào?

Coverage thiết kế bắt đầu từ threat model:

1. Xác định tài sản cần bảo vệ và các trust boundaries.
2. Liệt kê các hành động nguy hiểm và thuộc tính cần duy trì (bí mật, toàn vẹn, sẵn sàng).
3. Liên kết threat scenarios với control objectives.
4. Ánh xạ control objective sang điểm thực thi.
5. Kiểm tra có đường đi nào không qua điểm thực thi được đề xuất.
6. Xác định trường hợp ngoại lệ và cách đo tính phù hợp của control thay thế.

### Ví dụ authorization

**Threat:** người dùng của tenant A sửa invoiceId để tải hóa đơn của tenant B.

**Control objective:** không actor nào lấy nội dung invoice trái quyền, ở bất kỳ entrypoint nào.

**Enforcement point:** use case hoặc một lớp policy không thể bị bypass; repository và database tiếp tục giới hạn quyền theo tenant.

**Test objective:** mọi đường đọc/export/download trả denied/không lộ nội dung khi actor/resource thuộc tenant khác; trả dữ liệu đúng khi có quyền.

**Rủi ro còn lại:** một support CLI chạy quyền đặc biệt chưa được đưa vào coverage hoặc search trả snippet trước khi policy đánh giá.

Một architecture review đạt chuẩn có thể ghi:

~~~text
Threat: T-017 Cross-tenant invoice disclosure
Control: AUTHZ-OBJ-001
Surfaces:
  - API REST GET invoice
  - GraphQL invoice lookup
  - Export worker
  - Search snippet
  - Attachment download
  - Support tool
Decision source:
  authenticated actor + resource ownership + policy version
Expected negative:
  actor tenant A -> invoice tenant B = DENIED
  no private data in body, headers, cache, logs, files
~~~

Đây là một thiết kế kiểm tra. Coverage chưa thể là VERIFIED_PASS cho tới khi những hành vi ấy được kiểm chứng trên các phiên bản/đường thực thi liên quan.

## 14. Coverage triển khai: đối chiếu desired state với runtime state

**Configuration coverage** có thể đo bằng các công cụ quét IaC, IAM policy, runtime config và các asset inventories. Nhưng sự hiện diện của một cấu hình chưa chứng minh kiểm soát hoạt động.

Ví dụ:

- TLS được khai báo bắt buộc, nhưng một endpoint test còn nghe HTTP.
- RLS được bật ở PostgreSQL, nhưng application role có thuộc tính BYPASSRLS hoặc dùng tài khoản owner.
- KMS được cấu hình cho primary DB, nhưng export/backup/analytics có bản plaintext.
- Một policy network deny được viết, nhưng một đường egress khác vẫn cho phép kết nối.
- Alert rule tồn tại trong repository, nhưng pipeline chưa deploy hoặc route alert gửi tới nhóm không còn trực.
- Secret rotation được cấu hình, nhưng workload vẫn dùng credential cũ và không reload.

### Các câu hỏi kiểm tra runtime

1. Tài sản thực tế chạy **build, phiên bản, policy và role** nào?
2. Control có đang bật cho **đúng tenant/region/route** không?
3. Có exemption, feature flag, legacy path hoặc admin override được cho phép nào?
4. Có đường bypass qua proxy, service mesh, direct access, batch/worker hay database?
5. Các quyền thật của principal có khác cấu hình dự kiến không?
6. Có khối dữ liệu nào chưa di chuyển sang mô hình mới nhưng đã được báo compliant?

Nên phân biệt:

~~~text
Desired: tất cả ứng dụng sử dụng DB role billing_read_scope.
Observed: 12/13 workloads dùng role tương ứng.
Exception: export-worker-legacy đang dùng role billing_admin.
Evidence: runtime IAM query + thử truy vấn cross-tenant.
Decision: deployment coverage chưa hoàn tất; critical gap cần sửa.
~~~

**Runtime evidence** làm rõ trạng thái ở môi trường đang phục vụ; một bản scan IaC ở nhánh development không có cùng giá trị chứng cứ.

## 15. Verification bằng positive và negative tests

Chỉ có test cho đường thành công thường không đủ đo security control. Kiểm soát an ninh phải chứng minh điều **không được phép** thực sự bị chặn.

### Ba lớp phép thử

| Loại | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Positive | Hành động hợp lệ vẫn hoạt động | Tenant A xem hóa đơn A đúng quyền |
| Negative | Hành động không hợp lệ bị từ chối | Tenant A không thể xem hóa đơn B |
| Fault/abuse | Kiểm soát vẫn đúng khi có sự cố hoặc input bất thường | Policy service timeout không dẫn đến allow |

Một security coverage assertion tốt nên có cả:

- **Giả định trước test:** principal, quyền, tài nguyên và policy version được thiết lập đúng.
- **Kênh thực thi:** HTTP, queue, gRPC, CLI, export hoặc DB role được dùng thật.
- **Hành động:** request và trạng thái dữ liệu cụ thể.
- **Kết quả được phép:** expected permit/deny/unavailable; dữ liệu/side effect tương ứng.
- **Bằng chứng:** test run ID, build version, environment, thời điểm và outcome.
- **Điều kiện thất bại:** log, response, side effect hoặc trạng thái ngoài dự kiến.

### Ví dụ các negative cases quan trọng

| Control | Negative test | Điều cần quan sát |
| --- | --- | --- |
| Authentication | Token sai signature/issuer/audience/expiry | Không tạo phiên hoặc chạy use case |
| Authorization | Actor A → resource B | Không có dữ liệu/side effect trái quyền |
| DB least privilege | App role cố ALTER/DROP | Bị từ chối ở DB |
| Secrets | Workload không thuộc scope xin decrypt | KMS từ chối, không xuất plaintext |
| Audit | Audit sink lỗi giữa commit và publish | Event bắt buộc không bị mất âm thầm |
| Backup isolation | Credential ứng dụng cố xóa backup | Bị từ chối hoặc giới hạn rõ |
| Data deletion | Restore snapshot trước deletion | Dữ liệu bị xóa không quay lại dịch vụ |
| Dependency failure | Policy engine trả dữ liệu invalid | Không coi như permit |

**Một test viết ra nhưng không chạy, chạy sai môi trường hoặc bị skip không được tính như bằng chứng đạt.**

## 16. Phép thử xuyên lớp và chống đường bypass

Một middleware kiểm tra đúng qua REST nhưng consumer có quyền trực tiếp ghi DB vẫn có thể tạo lỗ hổng.

~~~mermaid
flowchart TD
    U["Principal A tenant A"] --> E1["REST"]
    U --> E2["GraphQL"]
    U --> E3["Export request"]
    E1 --> P["Policy enforcement"]
    E2 --> P
    E3 --> W["Async export worker"]
    W --> DB["Database"]
    P --> DB
    DB --> Out["Response / Export"]
    Check{"Tất cả đường đều kiểm quyền?"} --> E1
    Check --> E2
    Check --> E3
~~~

Test E1 đạt không chứng minh E3 đạt. Cần bao phủ **đường vào thật** và **đường tới tài nguyên**.

### Mô hình kiểm thử theo đường đi

- Kiểm tra đường từ client đến API gateway.
- Kiểm tra đi thẳng tới service nếu topology có thể cho phép.
- Kiểm tra internal calls với workload identity khác.
- Kiểm tra worker nhận event giả hoặc đến từ tenant khác.
- Kiểm tra admin/scheduled job có vượt quyền ngoài nhu cầu không.
- Kiểm tra data exports, presigned URLs, caches và search indexes.
- Kiểm tra recovery/backup paths, nơi actor quyền cao có thể đọc hàng loạt dữ liệu.

**Lưu ý vận hành:** chỉ chạy những phép thử trong môi trường hoặc phạm vi được phê duyệt, với tài khoản và dữ liệu thử nghiệm do hệ thống kiểm soát. Fault injection vào production cần canary, điều kiện dừng và kế hoạch rollback.

## 17. Measurement pipeline: từ phát hiện tài sản đến bằng chứng

Coverage đo thủ công theo quý dễ lỗi thời khi hệ thống deploy hàng ngày. Một pipeline đo liên tục nên:

~~~mermaid
flowchart TD
    A["Discovery: routes, services, IAM, data lineage"] --> B["Normalize inventory + ownership"]
    B --> C["Apply scope/criticality and control requirements"]
    C --> D["Collect desired/runtime config"]
    D --> E["Run security verification tests"]
    E --> F["Evaluate result + freshness + provenance"]
    F --> G["Control coverage ledger"]
    G --> H["Dashboards and risk exceptions"]
    G --> I{"Release quality gate"}
    I -->|"Pass"| J["Promote deployment"]
    I -->|"Fail/unknown critical"| K["Block or approved containment"]
    K --> L["Remediation + retest"]
    L --> E
~~~

**Đặc điểm cần thiết:**

1. Discovery không chỉ dựa vào một tập liệt kê đã cài agent.
2. Mỗi asset có owner, classification và lifecycle state.
3. Control requirement được version hóa và gắn threat/business impact.
4. Evidence gắn với phiên bản triển khai và environment thực.
5. Kết quả kiểm chứng phân biệt pass, fail, skipped, stale, not applicable và exception.
6. Bước tính metric có kiểm tra completeness của inventory.
7. Dashboard luôn có **danh sách gap cụ thể**, không chỉ biểu đồ phần trăm.
8. Deployment gate không nhận “không có test” như “test đã đạt”.

### Evidence có thể máy đọc

~~~json
{
  "requirement_id": "AUTHZ-OBJ-001",
  "surface_id": "billing.export-worker",
  "environment": "production-canary",
  "deployment_revision": "rev-2026-12-03-42",
  "control_version": "policy-17",
  "evidence_type": "cross_tenant_negative_test",
  "test_run_id": "run-8462",
  "tested_at": "2026-12-03T07:00:00Z",
  "result": "fail",
  "finding_ref": "SEC-104",
  "owner": "Billing Platform"
}
~~~

Ví dụ chỉ mô tả hình dạng dữ liệu. Các ID và ngày là giả định; việc khai báo result = pass trong JSON chưa đủ chứng minh nếu không có test output đáng tin hoặc chứng cứ chống thay đổi.

## 18. Đo confidence: độ mới và nguồn bằng chứng

Một test qua từ sáu tháng trước có thể không chứng minh bản deploy hiện tại. Một scan chạy bằng mock có thể không chứng minh quyền trên DB thật. Do đó cần thêm **evidence confidence** vào coverage.

### Các chiều chất lượng

| Chiều | Câu hỏi |
| --- | --- |
| Provenance | Ai/công cụ nào tạo bằng chứng? Có thể kiểm chứng không? |
| Environment fidelity | Có giống môi trường đích về IAM, routing, policy, DB role và dependencies không? |
| Build correspondence | Bằng chứng thuộc artifact/commit/policy version đang chạy không? |
| Recency | Đã có thay đổi nào làm kết quả cũ không còn đáng tin? |
| Test depth | Chỉ kiểm tra config, hay thử hành vi trái quyền và fault path? |
| Coverage breadth | Có đủ endpoint, data class, action và tenant profile không? |
| Independence | Bằng chứng có từ điểm đo độc lập hay chỉ từ chính thành phần được kiểm tra? |

### Evidence expiry

Không nên đặt một TTL chung cho mọi control. Một số bằng chứng hết giá trị khi:

- Code hoặc route ảnh hưởng control được thay đổi.
- IAM/RLS/network policy/feature flag có bản mới.
- Thêm data set nhạy cảm, tenant class, provider hoặc secret scope.
- Schema được migrate và thay semantics.
- Runtime drift khác desired state.
- Thời hạn rà soát định kỳ theo risk classification đã đến.

Một kết quả stale phải chuyển từ VERIFIED_PASS sang **EVIDENCE_STALE** hoặc require retest. Không nên giữ màu xanh vĩnh viễn vì test từng pass trong quá khứ.

## 19. Vì sao code coverage không phải security-control coverage?

**Line/branch coverage** cho biết tỷ lệ mã được thực thi bởi bài test. Nó hữu ích để tìm chỗ chưa được chạy, nhưng không đo trực tiếp:

- Tập những điều kiện an ninh phải kiểm tra.
- Test có khẳng định DENY với người không có quyền hay không.
- Các endpoints không đi qua phần code được kiểm tra.
- IAM/network/DB policy ở môi trường triển khai.
- Mức tin cậy của nguồn dữ liệu và tác động của lỗi dependency.

Một dự án đạt 95% line coverage vẫn có thể không có test cross-tenant, hoặc một hàm authorization được gọi trong test nhưng luôn trả true.

### Dùng code coverage đúng vai trò

- Dùng để phát hiện các nhánh lỗi, retry, timeout và fallback không được chạy.
- Kết hợp **mutation tests** (đổi điều kiện allow/deny để xem test có phát hiện) và negative tests.
- Đánh giá branch coverage của các đường security-critical, không chỉ tổng repo.
- Yêu cầu test có assertion về **dữ liệu trả về, side effects và audit outcome**.
- Không coi việc “hàm được gọi” là bằng chứng rằng chính sách đúng.

Control coverage là một phần của **verification of security properties**, không thể thay bằng tỷ lệ dòng mã đã được thực thi.

## 20. Mutation, fault injection và kiểm thử tính nhạy của phép đo

Đôi khi dashboard ghi 100% control coverage vì bộ test quá yếu: test luôn pass dù implementation trả allow cho mọi request. Reviewer cần kiểm tra **chất lượng của phép đo**.

### Mutation testing có kiểm soát

Trong môi trường test, cố tình thay:

- Một điều kiện deny thành allow.
- Một kiểm tra tenant thành bỏ qua.
- Một giới hạn TTL thành không giới hạn.
- Một điều kiện chữ ký hợp lệ thành không kiểm tra.
- Một exception handler thành trả success.

Nếu negative tests **không fail** khi các điều kiện ấy bị loại bỏ, bằng chứng coverage đang yếu.

### Fault injection

Tạo lỗi có chủ đích tại:

- Policy service, IdP, KMS hoặc trust anchor.
- Audit collector và event queue.
- DB connection/replica lag.
- Cache stale hoặc nhầm tenant.
- Backup restore, deletion journal, replay.
- Secret rotation hoặc credential expiry.

Kiểm tra rằng **hành vi fail secure**, không chỉ hệ thống trả phản hồi nhanh. Đừng gây lỗi lên production mà không có phạm vi cho phép và stop conditions.

### Đo sensitivity của control test

Một chỉ số bổ sung có thể là:

~~~text
Injected security regressions: 20
Regressions correctly detected by tests: 18
Mutation detection ratio: 18/20 = 90%
~~~

Tỷ lệ này chỉ áp cho **tập mutation đã chọn**, không phải xác suất phát hiện mọi lỗ hổng. Các mutation chưa đại diện toàn bộ thế giới tấn công; cần review về mức độ liên quan của kịch bản.

## 21. Đo detective-control coverage từ nguồn đến hành động

Một security event có nhiều chặng: phát sinh, thu thập, lưu, chuẩn hóa, correlation, detection, alert và phản ứng.

~~~mermaid
flowchart LR
    A["Risk event xảy ra"] --> B["Instrumented event"]
    B --> C["Collector/queue"]
    C --> D["Search/SIEM"]
    D --> E["Detection rule"]
    E --> F["Alert routing"]
    F --> G["Responder/runbook"]
    G --> H["Mitigation + verification"]
~~~

Nếu chỉ có 98% sự kiện đi vào SIEM, chưa thể nói 98% detection coverage. Có thể tất cả sự kiện quan trọng nhất nằm trong 2% bị drop; hoặc rule không phát hiện hành vi.

### Tách các tầng metric

| Metric | Đơn vị | Điều không chứng minh |
| --- | --- | --- |
| Instrumentation coverage | Số action/event types có phát event đúng | Event đã tới SIEM |
| Ingestion coverage | Số event đã tới hệ thu thập theo hợp đồng | Có detection rule |
| Detection-scenario coverage | Số threat scenarios có rule và test end-to-end | Không có false negative ngoài tập scenario |
| Alert-routing coverage | Scenario alert đến đúng người/kênh | Người đó đã xử lý thành công |
| Response-exercise coverage | Scenario có runbook được diễn tập | Luôn phát hiện nhanh trong thực tế |

Ví dụ: có 30 threat scenarios cần phát hiện; 24 có phép thử end-to-end đạt. **Detection-scenario coverage = 80%**, nếu tập 30 đã được xác nhận. Phải nêu rõ kịch bản nào chưa có rule hoặc chưa thử, đặc biệt các hành động liên quan đặc quyền.

### False positive và false negative

Coverage không tự đánh giá chất lượng detection. Trong bộ dữ liệu kiểm thử có nhãn, có thể đo precision và recall, nhưng kết quả chỉ đúng cho **dataset/test scenario**. Cần kiểm tra drift, tỷ lệ alert giả, thời gian phát hiện và độ trễ xử lý.

Không được suy từ việc “không có cảnh báo” rằng “không có vi phạm”. Pipeline có thể mất event, rule có thể tắt hoặc log chưa bao phủ hành vi.

## 22. Đo coverage của recovery controls

Với khôi phục hệ thống, đơn vị đo không phải “số backup job thành công” mà là **kịch bản phục hồi cần hỗ trợ và được chứng minh**.

### Ma trận mẫu

| Data set × sự cố | Recovery path | Evidence | Kết luận |
| --- | --- | --- | --- |
| Billing DB × mất instance | Replica failover | Drill đạt, RTO/RPO trong mục tiêu | VERIFIED_PASS |
| Billing DB × region outage | PITR/DR region | Chỉ có tài liệu, chưa restore | DEPLOYED_NOT_VERIFIED |
| Billing DB × ransomware | Isolated clean restore | Chưa kiểm tra điểm sạch | VERIFIED_FAIL/UNKNOWN |
| Customer PII × snapshot cũ | Restore + reapply deletion journal | Test chống resurrection đạt | VERIFIED_PASS |
| AuthZ state × backup cũ | Reapply revocations | Test chưa có | UNVERIFIED |

### Recovery-control coverage cần chứng minh

- Backup có thể đọc được, integrity và key material có đường khôi phục.
- Dữ liệu và transaction nhất quán sau restore.
- RTO và RPO thực tế đạt mục tiêu của chức năng đã định nghĩa.
- Không tái cấp quyền đã thu hồi, không bypass tenant, không hồi sinh PII đã xóa.
- Các trạng thái thanh toán/queue unknown được đối soát, không nhân đôi.
- Audit/monitoring trên DR hoạt động trước khi phục vụ dữ liệu nhạy cảm.

Tách **recovery readiness**, **restore exercise coverage** và **recovery security gate coverage** để tránh trộn lẫn khả năng chạy lại với khả năng chạy lại **an toàn**.

## 23. Coverage của privacy, retention và data lineage

Khi dữ liệu được sao sang cache, search, analytics và backup, phép đo privacy coverage phải bao gồm cả bản sao.

Ví dụ một yêu cầu xóa khách hàng:

~~~text
Primary DB: delete handler verified
Search: deletion replay verified
Cache: invalidation verified
Warehouse: no tested deletion path
Backup restore: no resurrection test
Third-party processor: acknowledgement only
~~~

Không thể kết luận “đã có data deletion coverage 100%” chỉ vì primary database xóa thành công.

### Đơn vị thích hợp

- Data category × storage/processor × purpose × deletion/retention obligation.
- Control point: xóa, ẩn danh có đánh giá, crypto-erasure có điều kiện, retention expiry, restore gating.
- Evidence: lệnh xóa thành công **và** đối soát không còn truy vấn/khôi phục trái phép theo phạm vi yêu cầu.
- Vendor evidence: phân biệt ACK nhận request với chứng cứ thực thi.

Các ngoại lệ hợp lệ như nghĩa vụ lưu chứng từ cần được theo dõi riêng, có căn cứ và lịch rà soát. Không được tự chuyển phần giữ theo ngoại lệ thành pass cho yêu cầu xóa hoặc giữ vĩnh viễn để tránh làm giảm chỉ số.

## 24. Coverage của secrets, identity và least privilege

Một tổ chức có thể có secret manager nhưng vẫn lưu credentials trong code, pipeline logs hoặc environment variables không được quản lý. Việc “có secret manager” không phải bằng chứng rằng tất cả secret nằm đúng miền bảo vệ.

### Nhóm đo gợi ý

| Control objective | Đơn vị in-scope | Phép thử/bằng chứng |
| --- | --- | --- |
| Secret inventory | Credential/key còn hiệu lực và workload dùng chúng | Reconcile secret sources, owners và runtime bindings |
| Least-privilege access | Principal × resource/action cần quyền | Runtime IAM/DB grant và negative access test |
| Rotation/revocation | Credential/key có yêu cầu đổi hoặc thu hồi | Test rotation, deny credential cũ, trạng thái workload |
| Service authentication | Các kết nối giữa principal cần tin cậy | Peer identity, audience, mTLS/TLS configuration và tests |
| Key usage isolation | Key × tenant/data class/use case | KMS policy, encryption context, unauthorized decrypt test |
| Emergency access | Break-glass route và vai trò đặc quyền | JIT approval, TTL, audit, post-use review |

**Đừng lấy số role có ít quyền làm mẫu số** khi cần đo những credential đang thực sự được sử dụng. Một role không nằm trong inventory, hoặc một máy chủ cũ có static key, có thể tạo lỗ hổng dù toàn bộ role đã quản lý đều đạt.

Khi đo quyền, kiểm tra cả **effective permissions**: role inheritance, resource policy, trust relationship, wildcard, service account impersonation và đường cấp quyền từ CI/CD. Chỉ đọc một file IAM policy khai báo không chứng minh quyền hiệu lực.

## 25. Coverage theo luồng tấn công và đường bảo vệ

Kiểm soát riêng lẻ có thể đạt nhưng **đường tấn công tổng thể** vẫn không bị chặn. Ví dụ:

~~~text
Attack path:
  Stolen worker credential
    -> internal export endpoint
    -> direct warehouse query
    -> customer PII download

Controls:
  - HTTPS gateway auth: PASS (không nằm trên đường đi này)
  - User object authz: PASS (chỉ trên REST UI)
  - Workload IAM scope: FAIL
  - Export approval/audit: UNKNOWN
  - Warehouse row policy: FAIL
~~~

Một metric theo **attack-path coverage** hữu ích để đánh giá các kịch bản nguy hiểm:

\[
\operatorname{PathCoverage} =
\frac{\text{Đường tấn công trong tập kiểm thử có biện pháp chặn được chứng minh}}
{\text{Tổng đường tấn công trong tập đã mô hình hóa}}\times100\%
\]

Tuy nhiên, **không thể liệt kê mọi đường tấn công thực tế**. Metric này chỉ đo tập đường được mô hình hóa và thử nghiệm, không nên trình bày thành khả năng chống mọi exploit.

### Cần chứng minh điều gì?

1. Một attacker có năng lực được giả định hợp lý có thể đi qua những boundary nào?
2. Control nào nằm **trên chính đường đi** và thực sự dừng hoặc phát hiện đúng thời gian?
3. Nếu một lớp bị bypass hoặc lỗi, lớp còn lại có giới hạn blast radius không?
4. Có cách thay đổi route, role hoặc data source để né tất cả kiểm soát không?
5. Người dùng và service identities có các quyền gián tiếp nào?

Một đường tấn công có **một control quan trọng đã được chứng minh chặn hiệu quả** có thể được đánh dấu blocked cho kịch bản đã mô hình hóa; nhưng cần ghi rõ giả định, phiên bản, cơ chế bypass còn lại và tính độc lập của các lớp.

## 26. Exception và compensating control không làm biến mất lỗ hổng

Đôi khi một hệ thống cũ chưa thể tích hợp policy engine hoặc mã hóa tại tầng lưu trữ. Tổ chức có thể đưa ra **compensating control** được chấp thuận, ví dụ cô lập workload, tắt export hoặc hạn chế principal có thể truy cập.

### Record ngoại lệ cần chứa

~~~yaml
exception_id: EXC-SEC-2026-014
control_requirement: AUTHZ-OBJ-001
affected_surfaces:
  - legacy-billing-export
reason: "Legacy worker cannot adopt policy API before migration"
risk_level: critical
compensating_controls:
  - "Disable external export endpoint"
  - "Isolate worker role to one tenant scope"
  - "Audit and monitor every privileged export"
approved_by: "Designated risk owner"
expires_at: "2027-01-15T00:00:00Z"
owner: "Billing Platform"
remediation: "Replace legacy worker with authorized use case"
status: "approved_active"
~~~

Đây là minh họa về cách quản lý, không phải quyết định chấp nhận rủi ro thực tế. Một ngoại lệ có thể bị từ chối nếu risk owner không được quyền chấp thuận mức rủi ro đó.

### Quy tắc báo cáo

- Trong **strict verified coverage**, in-scope requirement chưa đáp ứng vẫn tính là gap, kể cả có exception.
- Báo riêng **approved exception count, residual risk và expired exceptions**.
- Compensating control chỉ được coi đủ cho mục tiêu nếu **được threat model và test xác nhận tương đương trong phạm vi đã duyệt**, không vì tên gọi “compensating”.
- Không có ngoại lệ ngầm hoặc vô thời hạn.
- Có chủ sở hữu, mốc đánh giá lại và kế hoạch loại bỏ đường tạm.

**Approved không đồng nghĩa secure**; đó là quyết định quản lý rủi ro với các giới hạn minh bạch.

## 27. Tạo quality gates có thể cưỡng chế trong CI/CD

Dashboard giúp quan sát; **quality gate** giúp ngăn một thay đổi tạo lỗ hổng chưa được đánh giá.

### Mẫu policy triển khai

~~~text
Gate A — Completeness:
  Inventory diff đã được reconcile.
  Không có new high/critical surface thiếu owner/control mapping.

Gate B — Mandatory behavior:
  Tất cả negative authorization tests cho phạm vi release = PASS.
  Không có fail-open khi policy engine timeout.

Gate C — Effective config:
  Production-like runtime IAM, DB grants và network controls = VERIFIED.

Gate D — Evidence:
  Bằng chứng thuộc revision đang phát hành hoặc được xác nhận còn hiệu lực.
  SKIPPED/UNKNOWN/STALE không tính như VERIFIED_PASS.

Gate E — Residual risk:
  Critical failures = 0.
  High findings có xử lý hoặc quyết định ngoại lệ có thẩm quyền.

Gate F — Recovery:
  Với thay đổi ảnh hưởng restore/backup/policy, các DR gates liên quan đạt.
~~~

Không nên buộc một tính năng công khai không nhạy cảm chạy toàn bộ bộ kiểm thử DR tốn kém ở mỗi commit. Dùng **impact analysis** để chọn phép thử cần chạy, kết hợp kiểm tra định kỳ toàn phần và kiểm tra runtime ở production.

### Một số điều kiện bắt buộc chặn

- Đường đọc/export dữ liệu nhạy cảm mới **chưa có kiểm tra object authorization**.
- Tài khoản ứng dụng mới được cấp quyền admin wildcard không có căn cứ.
- Một test chứng minh quyền tenant A truy cập tài nguyên tenant B.
- Một đường fallback bypass xác thực hoặc cho phép khi policy không khả dụng.
- Pipeline chuyển traffic sang vùng DR chưa kiểm tra revocation/deletion khi có rủi ro liên quan.
- Audit bắt buộc của giao dịch cấp quyền có thể mất mà không có cơ chế xử lý.

**Phần trăm tổng thể không được phép mở gate đã định nghĩa là bắt buộc.**

## 28. Mô hình tính coverage bằng mã giả có kiểm tra dữ liệu đầu vào

Khi triển khai dashboard, phải phân biệt yêu cầu trùng, unknown, stale và ngoại lệ. Một thiết kế tối thiểu có thể như sau:

~~~typescript
type CoverageState =
  | "VERIFIED_PASS"
  | "VERIFIED_FAIL"
  | "DEPLOYED_NOT_VERIFIED"
  | "EVIDENCE_STALE"
  | "APPROVED_EXCEPTION"
  | "UNKNOWN";

type Requirement = {
  id: string;
  inScope: boolean;
  risk: "critical" | "high" | "medium" | "low";
  state: CoverageState;
  evidenceRevision?: string;
  environment: string;
};

type CoverageSummary = {
  total: number;
  verified: number;
  gaps: number;
  percent: number | null;
  criticalGaps: string[];
};

function summarizeCoverage(
  requirements: Requirement[],
  expectedRevision: string
): CoverageSummary {
  // Đầu vào phải đã đi qua inventory reconciliation,
  // scope review và kiểm tra bằng chứng tại nguồn.
  const seen = new Set<string>();
  const included: Requirement[] = [];

  for (const row of requirements) {
    if (!row.inScope) continue;
    // ID phải phân biệt requirement, surface, environment và version
    // theo quy ước inventory; không dùng ID mơ hồ.
    const key = row.id + "/" + row.environment;
    if (seen.has(key)) throw new Error("duplicate-requirement-key");
    seen.add(key);
    included.push(row);
  }

  const verified = included.filter(
    (row) =>
      row.state === "VERIFIED_PASS" &&
      row.evidenceRevision === expectedRevision
  );
  const passed = new Set(verified.map((row) => row.id + "/" + row.environment));
  const gaps = included.filter(
    (row) => !passed.has(row.id + "/" + row.environment)
  );

  return {
    total: included.length,
    verified: verified.length,
    gaps: gaps.length,
    percent:
      included.length === 0
        ? null // N/A/UNKNOWN phải được quyết định ở lớp policy/inventory.
        : (verified.length / included.length) * 100,
    criticalGaps: gaps
      .filter((row) => row.risk === "critical")
      .map((row) => row.id)
  };
}
~~~

Đây là **pseudocode về logic đếm**, không phải hệ thống production. Trong thực tế:

- Evidence không nhất thiết phải trùng chính xác code revision: chính sách expiry có thể cho phép bằng chứng còn hiệu lực sau thay đổi không liên quan. Quyết định này cần một **evidence validity evaluator** rõ.
- Kiểu ID phải duy nhất cho từng **requirement × surface × context**, không được gộp nhiều entrypoint thành một row.
- N/A khác UNKNOWN; không để một user tự đặt inScope = false để loại khỏi mẫu số.
- Dữ liệu đầu vào cần chữ ký/nguồn, RBAC và audit để ngăn sửa KPI.
- Trạng thái exception không được cộng vào verified; có bảng rủi ro riêng.
- Phép tính không chứng minh inventory đầy đủ; phải có discovery reconciliation.

Một tỷ lệ chính xác được tính từ **dữ liệu đầu vào không đầy đủ** vẫn là tỷ lệ gây hiểu nhầm.

## 29. Dashboard nên hiển thị gì?

Một báo cáo hữu ích cho kỹ sư, security và người phê duyệt có thể gồm:

| Thành phần | Ví dụ chỉ số | Cách sử dụng |
| --- | --- | --- |
| Strict verified coverage | 92/100 requirements | Theo dõi tiến triển tổng thể của phạm vi đã xác minh |
| Critical control gaps | 2 | Đánh giá chặn release và ưu tiên sửa |
| High-risk coverage | 18/20 | Theo dõi nhóm có hậu quả lớn |
| Unknown/unowned assets | 7 | Cảnh báo inventory không đầy đủ |
| Evidence stale | 11 | Yêu cầu retest hoặc review thay đổi |
| Runtime/config drift | 3 workloads | Đối chiếu desired với deployed |
| Exceptions expiring | 2 trong kỳ | Gia hạn có kiểm soát hoặc khắc phục |
| Detection scenarios exercised | 24/30 | Xác định loại hành vi chưa có test end-to-end |
| Restore paths validated | 4/7 | Ưu tiên DR drills cho path còn yếu |
| Trend theo kỳ | Tỷ lệ tăng nhưng critical gaps chưa giảm | Tránh mừng sớm vì metric tổng |

Các số trong bảng là ví dụ và không thuộc một hệ thống có thật.

### Cách thể hiện xu hướng

Theo dõi **mẫu số, tử số và cách phân loại scope** song song. Coverage có thể giảm khi hệ thống khám phá thêm surface trước đây bị bỏ sót; đó có thể là **tiến bộ về chất lượng inventory**, không nhất thiết hệ thống bảo mật xấu đi.

Ví dụ:

~~~text
Tháng 1:
  90/100 = 90% verified coverage
  Inventory: REST endpoints

Tháng 2:
  110/140 = 78,6% verified coverage
  Inventory: REST + GraphQL + export workers

Diễn giải:
  Không thể so sánh hai tỷ lệ như một xu hướng giảm thuần túy
  nếu mẫu số/phạm vi đã thay đổi. Phải tách hiệu ứng discovery
  và mức remediation của từng cohort.
~~~

**Số tài sản chưa biết không thể được biểu diễn bằng phần trăm chính xác.** Có thể đo sự nhất quán giữa nhiều nguồn inventory, đánh dấu unknown và công bố giới hạn phát hiện.

## 30. Thực hành với security controls trong hệ thống SaaS đa tenant

### Bối cảnh

Một SaaS quản lý tài liệu có REST API, GraphQL, background export, gRPC service, object storage, search index, audit pipeline và database. Các tài liệu gồm public và confidential; mỗi tài liệu thuộc tenant và có chính sách chia sẻ riêng.

**Mục tiêu security:** không có truy cập chéo tenant hoặc đọc dữ liệu confidential khi chưa có quyền, kể cả qua các đường phụ thuộc.

### Lập mẫu số

~~~text
Control requirement: DOC-AUTHZ-001
Units: (entrypoint, action, resource classification, tenancy profile)

REST:
  read confidential
  update confidential
  delete confidential
GraphQL:
  read confidential
Export worker:
  export confidential
gRPC:
  read confidential
Object storage:
  download confidential
Search:
  view confidential snippets
Admin CLI:
  privileged read (approved support process)

Total in this simplified example: 9 units
~~~

Đây là **mẫu đơn giản hóa** để minh họa. Hệ thống thực có thể cần nhiều unit hơn theo tenant class, resource state, policy, version, region và môi trường.

### Đánh giá từng đơn vị

| Surface | Unit | Evidence | State |
| --- | --- | --- | --- |
| REST | Read | E2E cross-tenant denied | VERIFIED_PASS |
| REST | Update | E2E cross-tenant denied | VERIFIED_PASS |
| REST | Delete | E2E cross-tenant denied | VERIFIED_PASS |
| GraphQL | Read | Unit mock only | DEPLOYED_NOT_VERIFIED |
| Export worker | Export | Worker trusts tenant from event | VERIFIED_FAIL |
| gRPC | Read | Service principal + negative test pass | VERIFIED_PASS |
| Object storage | Download | Pre-signed URL TTL checked, revocation not tested | DEPLOYED_NOT_VERIFIED |
| Search | Snippet | Cross-tenant snippet test pass | VERIFIED_PASS |
| Admin CLI | Privileged read | JIT/approval/test chưa có | UNKNOWN |

Theo quy tắc **strict verified**, có 5/9 unit pass ≈ **55,56%**. Ba unit chưa kiểm chứng và một unit fail không được cộng vào tử số.

### Ưu tiên remediation

1. **Export worker fail:** ngăn đường xuất không có scope, xác minh producer event, bổ sung authorization theo resource và role worker giới hạn. Chạy negative test cross-tenant bằng consumer thật.
2. **Admin CLI unknown:** tạm giới hạn quyền hoặc chặn đường đặc quyền chưa review, thêm JIT/approval/audit và test.
3. **GraphQL:** chạy test end-to-end theo resolver thực; không dùng unit test mock để thay chứng cứ.
4. **Object storage:** kiểm tra URL leak, TTL, scope và trường hợp tài liệu bị thu hồi/xóa trước khi URL hết hạn.

Sau sửa cần đối soát việc tăng coverage mà không đổi mẫu số một cách tùy tiện. Nếu khám phá thêm endpoint export mới, bổ sung vào inventory dù tỷ lệ tổng có thể giảm.

## 31. Tình huống A — 100% cấu hình mã hóa nhưng backup vẫn lộ

**Bối cảnh:** đội báo 100% database production đã bật encryption at rest. Nhưng một scheduled job tạo file CSV chứa PII trong object storage không được phân loại và không bị kiểm soát truy cập tương xứng.

**Sai lầm đo lường:** mẫu số chỉ gồm primary databases, trong khi control objective tuyên bố bảo vệ toàn bộ bản sao dữ liệu nhạy cảm.

**Cách sửa:**

- Xác định data set và nơi dữ liệu được lưu/copy bằng data lineage.
- Tính coverage theo **data store × data class × environment**, bao gồm replica, cache phù hợp, exports và backup.
- Kiểm tra key binding, quyền đọc/xóa và mã hóa ở runtime, không chỉ trong IaC.
- Chạy negative tests với principal không có quyền.
- Công khai phần dữ liệu chưa nằm trong inventory.

**Bài học:** có thể báo “100% primary DB đã được cấu hình encryption at rest” nếu đúng, nhưng không được đổi nhãn thành “100% dữ liệu cá nhân được bảo vệ”.

## 32. Tình huống B — Audit coverage cao nhưng không phát hiện sự cố

**Bối cảnh:** 99% endpoint ghi access log. Trong một lần tài khoản bị chiếm quyền, hàng nghìn hồ sơ bị export nhưng hệ thống không cảnh báo; log thiếu thông tin data category và actor thực, detection rule chỉ theo dõi login failures.

**Sai lầm đo lường:** đếm endpoint gọi logger như đã có kiểm soát phát hiện.

**Cách sửa:**

1. Chọn threat scenarios: bulk export, cross-tenant probe, privilege grant, token misuse.
2. Định nghĩa event schema bắt buộc và action/outcome tại điểm thực thi.
3. Gắn nguồn event với request/actor/resource/tenant đáng tin, có redaction.
4. Đo chuỗi event → ingestion → detection → routing → response.
5. Chạy synthetic event/fault injection, đo thời gian và false positive.
6. Tách instrumentation coverage khỏi detection-scenario coverage.

**Bài học:** hệ thống log nhiều không đồng nghĩa phát hiện tốt. Coverage của detective control cần bằng chứng phản ứng end-to-end.

## 33. Tình huống C — Restore pass nhưng authorization và privacy fail

**Bối cảnh:** DB restore đúng RTO, API health check xanh. Bản snapshot trước thời điểm thu hồi admin và trước yêu cầu xóa tài khoản. Khi traffic mở lại, admin cũ có quyền và hồ sơ đã xóa xuất hiện trong search.

**Sai lầm đo lường:** chỉ đếm số backup có thể restore và thời gian restart.

**Cách sửa:**

- Tính recovery-control coverage theo scenario × data set × môi trường.
- Yêu cầu checkpoint có thể tin, DR key recovery và consistency checks.
- Áp lại revocation/deletion decisions vào restore cách ly.
- Kiểm thử authz tenant, privacy và data resurrection trước khi mở dịch vụ.
- Reconcile search, warehouse, queues và giao dịch external provider.
- Ghi bằng chứng và thời điểm đạt recovery gate thay vì chỉ thời điểm database ready.

**Bài học:** recovery coverage phải chứng minh **khả năng phục hồi an toàn**, không chỉ availability.

## 34. Những anti-pattern làm sai lệch security coverage

| Anti-pattern | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| Đếm số security tools đã mua | Không biết scope hoặc hiệu quả | Control objective + target inventory |
| Chỉ đếm endpoint đã có middleware | Bỏ qua worker, CLI, database, export | Surface/entrypoint discovery |
| Chỉ dùng line coverage | Không đo authorization hay runtime IAM | Negative/fault tests, behavioral evidence |
| Coi N/A là pass | Giấu tài sản chưa biết | N/A có rationale; unknown tách riêng |
| Coi exception là pass | Che residual risk | Exception ledger và strict coverage |
| Lấy scan IaC làm runtime proof | Bỏ qua drift và bypass | Runtime attestation/config + integration test |
| Evidence cũ vẫn xanh | Không phản ánh deploy mới | Evidence expiry và retest triggers |
| Không phân loại rủi ro | Public endpoints áp đảo số liệu | Critical/high breakdown, hard gates |
| Mẫu số chỉ gồm asset đã cài agent | Asset mất agent biến mất khỏi báo cáo | Inventory từ nhiều nguồn độc lập |
| Thử tính năng hợp lệ mà không thử deny | Control có thể luôn allow | Positive + negative + abuse test |
| Coi log event là detection | Có thể thiếu rule/alert/on-call | End-to-end detection scenario |
| Coi backup job là recovery proof | Không chứng minh restore/authorization | Isolated restore drill + security gate |
| Đếm lỗi timeout thành permit | Fail-open khi dependency chết | Typed decisions, fail-secure test |
| Bổ sung nhiều test dễ để nâng KPI | Risk critical vẫn chưa bảo vệ | Risk-weighted reporting và blocking gates |
| KPI giảm do phát hiện thêm tài sản → xóa asset | Che shadow routes hoặc unowned systems | Cohort tracking và công khai discovery |
| Chỉ báo cáo phần trăm, không có danh sách gap | Không thể xử lý | Finding, owner, deadline, evidence và retest |
| Cho developer tự sửa pass status | Có thể hợp thức hóa lỗi | Provenance, quyền và audit cho evidence ledger |

## 35. Quy trình review coverage trước khi phát hành

### Bước 1 — Chốt mục tiêu và bất biến

Chọn tài sản và rủi ro: ví dụ mọi đường truy xuất hóa đơn confidential phải có authorization theo actor/action/resource/tenant; mọi thay đổi quyền đặc biệt phải có audit bền vững.

### Bước 2 — Xác nhận mẫu số

Lấy danh sách surface từ build/deployment/runtime, data lineage và service owners. Xác nhận loại trừ, unknown và mọi đường privileged.

### Bước 3 — Tạo mapping

Gắn từng requirement với control point, principal, policy, scope, môi trường và test owner. Chỉ rõ có kiểm soát thay thế hay không.

### Bước 4 — Kiểm tra thực thi

Đối chiếu config desired/runtime; chạy negative, positive, fault và bypass tests ở phạm vi phù hợp. Không dùng mock test để kết luận quyền production.

### Bước 5 — Tính metric nhiều chiều

Công bố strict verified, coverage theo rủi ro, critical gaps, stale evidence, unknown/unowned assets, exceptions và recovery/detection scenarios.

### Bước 6 — Ra quyết định

Áp hard gates theo policy. Với gap không chặn release, ghi risk owner, deadline và cách kiểm chứng sửa. Không cho một approved exception hết hạn tự gia hạn.

### Bước 7 — Theo dõi sau triển khai

Đo runtime drift, surface mới, policy/identity change và detection canaries. Khi evidence invalid, cập nhật trạng thái và retest. Không đóng finding trước khi thấy bằng chứng hợp lệ trên build cần thiết.

## 36. Bài tập thực hành: Xây chương trình đo coverage cho một nền tảng SaaS

### Đề bài

Một nền tảng quản lý tài chính có:

- 60 REST operations, 10 GraphQL queries và 10 gRPC methods.
- 12 background jobs, trong đó 4 job có quyền export dữ liệu nhạy cảm.
- 5 data stores, 3 backup/recovery routes và 2 payment providers.
- 1 policy engine kiểm quyền, 1 audit pipeline và 2 vùng triển khai.

Nhóm dự án báo cáo “95% security coverage”, vì 76/80 API operations được khai báo sử dụng authentication middleware. Tại một buổi kiểm tra:

- GraphQL có một resolver đọc dữ liệu chưa kiểm tra object ownership.
- Một export job có thể nhận tenant ID từ message không được xác minh.
- Role database ứng dụng có thể đọc bảng của tenant khác.
- Audit thay đổi role có thể mất khi collector offline.
- DR restore chưa thử reapply revoked grants và deletion decisions.
- Các dashboard chỉ chạy ở staging, còn runtime IAM production chưa được xác minh.

### Câu hỏi

1. Tại sao tỷ lệ 76/80 không chứng minh coverage cho toàn bộ hệ thống?
2. Với mục tiêu **ngăn cross-tenant data disclosure**, hãy định nghĩa mẫu số và các chiều cần phân loại.
3. Hãy liệt kê ít nhất tám control requirements/verification assertions ở nhiều lớp.
4. Viết năm negative/fault tests có đủ actor, action, resource, môi trường và kết quả mong đợi.
5. Đề xuất metric dashboard và hard gates để release.
6. Những bằng chứng nào cần lấy từ production và từ DR drill?
7. Phân loại gap nào có thể là critical, high hoặc cần thêm thông tin trước khi chấm.
8. Nếu sau discovery số surface tăng gấp đôi, nên giải thích xu hướng KPI thế nào?

### Gợi ý lời giải

**Câu 1:** 76/80 chỉ đo các API operations được liệt kê và có middleware; chưa chứng minh object authorization, job, DB, DR, audit hoặc effectiveness. Các kết nối gRPC và GraphQL cần kiểm tra riêng. Denominator của một control phải phù hợp objective.

**Câu 2:** tạo các yêu cầu theo actor/action/resource classification/entrypoint/tenant profile/environment. Bao phủ API, background job, export, search, DB, admin tool, object storage; xác định policy nào áp dụng và các đường truy cập độc lập.

**Câu 3:** ví dụ yêu cầu:

- Authn token validation đúng issuer/audience/expiry.
- Object-level authorization trên REST, GraphQL, gRPC.
- Worker xác minh producer event và tenant scope.
- Scoped database query và least-privilege DB role.
- Không trả PII qua search/cache nếu thiếu quyền.
- Audit ghi outcome của privileged grants bền vững.
- Policy outage không fail open.
- DR không đưa lại role đã revoke hoặc dữ liệu đã xóa.
- KMS/secret boundaries không bị bypass khi phụ thuộc lỗi.
- Payment timeout không trở thành xác nhận đã thanh toán.

**Câu 4:** chạy cross-tenant GraphQL read; giả tenant trong export message; truy vấn cross-tenant bằng app DB role; fault collector khi role grant commit; restore snapshot chứa role đã bị thu hồi. Mỗi phép thử cần xác định môi trường, expected deny/retain pending, evidence và yêu cầu không lộ PII.

**Câu 5:** báo strict coverage theo criticality và đường gọi; số critical fails, unknown assets, evidence stale, exceptions, runtime drift, detection-scenario và DR validation. Gate chặn mọi đường xuất PII vượt quyền, mọi policy fail-open và mọi restore path có risk cao không qua authz/privacy gate.

**Câu 6:** production runtime IAM/grants/route registrations, policy version, effective credentials và canary giới hạn. DR cần thực nghiệm isolated restore, key, data reconciliation, revocation/deletion, tenant isolation và audit hoạt động.

**Câu 7:** cross-tenant leak và role bypass thường là finding rất nghiêm trọng; collector loss hoặc DR gap cần đánh giá impact và nghĩa vụ để xếp mức. Không gán mức độ dựa chỉ trên số lượng test fail; phải xem dữ liệu và đường tấn công thực tế.

**Câu 8:** công khai cohort trước/sau discovery; báo số surface mới được tìm thấy, số đã có control và backlog cần khắc phục. Đừng xóa surface mới để giữ KPI xanh.

### Tiêu chí đạt

Bài làm phải định nghĩa mẫu số có thể kiểm toán, phân biệt **control configured** với **control verified**, có bằng chứng cho đường trái quyền và lỗi phụ thuộc, tách critical gaps khỏi KPI tổng, và đưa ra quyết định release an toàn có owner và điều kiện đóng. Phần trăm đẹp nhưng bỏ qua ranh giới tin cậy không đạt yêu cầu.

## 37. Checklist kiểm chứng coverage của security control

### A. Định nghĩa và phạm vi

- [ ] Mục tiêu bảo mật, threat scenario và security invariant được mô tả rõ.
- [ ] Mẫu số được định nghĩa theo đúng đối tượng cần áp dụng control.
- [ ] Đã inventory REST, GraphQL, gRPC, async workers, CLI, admin và direct data routes.
- [ ] Đã xem xét primary, cache, search, analytics, export, backup và DR.
- [ ] Tài sản mới/unowned/runtime-only được đưa vào reconciliation.
- [ ] In-scope, N/A và UNKNOWN không bị trộn lẫn.
- [ ] Có phân loại criticality, tenant scope, environment, data class và control owner.

### B. Thiết kế và thực thi

- [ ] Control objective liên kết đúng enforcement point và boundary cần bảo vệ.
- [ ] Least privilege và secure defaults được kiểm tra ở code, IAM và database.
- [ ] Các đường fallback không biến lỗi authz/IdP/KMS thành permit.
- [ ] Runtime policy/grants/credentials được so với IaC và kiểm thử bằng quyền thật.
- [ ] Positive, negative và fault tests có kết quả theo phiên bản triển khai.
- [ ] Có kiểm tra cross-tenant, object-level/field-level authz và đường bypass.
- [ ] Code coverage được sử dụng như tín hiệu bổ trợ, không thay behavioral evidence.
- [ ] Mutation/fault injection chứng minh test sẽ fail khi control bị vô hiệu.

### C. Bằng chứng và metric

- [ ] Evidence có nguồn, thời điểm, environment, artifact/policy version và outcome.
- [ ] Bằng chứng hết hạn sau thay đổi liên quan và có trigger retest.
- [ ] Skipped, stale, failed và unknown không được tính verified pass.
- [ ] KPI gồm tử số, mẫu số, scope, thời gian và phương pháp đếm.
- [ ] Có breakdown theo critical/high, entrypoint, data class và môi trường.
- [ ] Weighted coverage không thay hard gates hoặc báo cáo critical gaps.
- [ ] Exception có owner, approval, compensating control, thời hạn và residual risk.
- [ ] Dashboard có danh sách gap, không chỉ phần trăm.

### D. Detection, recovery và vòng đời

- [ ] Detection coverage có kiểm tra event → collector → rule → alert → response.
- [ ] Audit bắt buộc được kiểm tra sau commit và khi collector lỗi.
- [ ] Backup/DR coverage dựa trên restore drill và security gates.
- [ ] Restore không làm quyền bị thu hồi hoặc dữ liệu đã xóa xuất hiện lại.
- [ ] Privacy/retention coverage bao gồm downstream copies và processors.
- [ ] CI/CD gate chặn những thay đổi vượt ranh giới tin cậy chưa được xác minh.
- [ ] Runtime drift, discovery changes và pending gaps được theo dõi sau phát hành.
- [ ] Mỗi finding có owner, due date, phương án và tiêu chí retest/closure.

## 38. Kết luận

**Đo coverage của security control** không phải là đếm số công cụ bảo mật, số annotation trên API hay tỷ lệ code coverage. Đó là cách xác định **mức độ những tài sản, hành động và đường dữ liệu cần bảo vệ đã có kiểm soát phù hợp và được chứng minh hoạt động đúng**.

Một phép đo đáng tin bắt đầu bằng **mẫu số có thể kiểm toán**, gắn control với threat và bất biến, phân biệt design/deployment/enforcement/effectiveness, kiểm tra âm tính và đường bypass, đánh giá độ mới của bằng chứng và báo cáo các lỗ hổng theo rủi ro. Các chỉ số tổng hợp phải đi kèm **critical failures, unknown assets, stale evidence và exceptions**, không được dùng trung bình để che những điểm có hậu quả lớn.

Kết quả tốt nhất không phải một dashboard luôn 100%, mà là hệ thống biết **mình đang bảo vệ những gì, những gì chưa được chứng minh, nơi nào có thể bị bypass và hành động nào cần thực hiện trước khi phát hành**. Khi coverage được đo liên tục với least privilege, mặc định an toàn, phòng vệ chiều sâu và fail secure, kiến trúc mới có nền tảng kiểm chứng thực tế thay vì chỉ dựa trên khẳng định thiết kế.
