# Đối chiếu yêu cầu bảo mật, quyền riêng tư và nghĩa vụ áp dụng

Một dịch vụ có thể chạy ổn định về kỹ thuật nhưng vẫn chưa sẵn sàng production nếu nhóm chưa biết những yêu cầu bảo mật, quyền riêng tư, hợp đồng và quy định nào áp dụng cho dịch vụ. Các yêu cầu này có thể đến từ pháp luật tại nơi tổ chức hoạt động, lĩnh vực kinh doanh, loại dữ liệu được xử lý, cam kết với khách hàng, điều khoản nhà cung cấp, tiêu chuẩn chứng nhận hoặc chính sách nội bộ. Chúng thường quy định cách thu thập và sử dụng dữ liệu, nơi được lưu trữ, ai được truy cập, thời hạn lưu giữ, cách bảo vệ, cách xử lý sự cố và bằng chứng cần cung cấp khi kiểm tra.

Đối chiếu yêu cầu (requirements assessment) là quá trình xác định nguồn nghĩa vụ, đánh giá phạm vi áp dụng, chuyển từng yêu cầu thành kiểm soát cụ thể, gán người chịu trách nhiệm và thu thập bằng chứng cho thấy kiểm soát đang hoạt động. Mục tiêu không phải là tạo một danh sách tiêu chuẩn dài, mà là trả lời được: yêu cầu nào thực sự áp dụng cho dịch vụ này, vì sao áp dụng, ai chịu trách nhiệm, kiểm soát nào đáp ứng và bằng chứng nào chứng minh.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc này là một phần của đánh giá dịch vụ trước khi đưa vào production. SERVICE_NAME mô tả phạm vi đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO, năng lực, cảnh báo, runbook đến ứng phó sự cố; SERVICE_NAME_DESCRIBE nhấn mạnh quyết định Operational Readiness Review dựa trên bằng chứng. Vì vậy, nhóm phát triển, Security, Privacy, Legal/Compliance, Operations và chủ sở hữu nghiệp vụ cần phối hợp để biến nghĩa vụ thành yêu cầu có thể kiểm chứng trong thiết kế, triển khai và vận hành.

## Phân biệt nguồn yêu cầu và loại nghĩa vụ

Không phải mọi tài liệu có chữ “standard”, “policy” hoặc “compliance” đều có cùng tính chất. Một nghĩa vụ pháp lý, điều khoản hợp đồng, tiêu chuẩn tự nguyện và chính sách nội bộ có thể yêu cầu các biện pháp tương tự nhưng có căn cứ, phạm vi và hậu quả khác nhau. Cần ghi rõ nguồn để tránh tuyên bố sai rằng một chứng nhận tự động đáp ứng mọi luật hoặc mọi hợp đồng.

| Nguồn | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| Pháp luật và quy định | Luật, nghị định, thông tư, quy định chuyên ngành tại nơi tổ chức hoặc người dùng thuộc phạm vi | Tổ chức, hoạt động, dữ liệu, chủ thể và lãnh thổ nào nằm trong phạm vi? Phiên bản nào đang có hiệu lực? |
| Hợp đồng khách hàng | Data Processing Agreement, điều khoản bảo mật, SLA, điều khoản audit hoặc thông báo sự cố | Dịch vụ nào, khách hàng nào, loại dữ liệu nào và thời hạn cam kết nào được nêu? |
| Hợp đồng nhà cung cấp | Cloud, SaaS, processor/subprocessor, dịch vụ hỗ trợ hoặc lưu trữ | Nhà cung cấp được xử lý dữ liệu gì, ở đâu, trong bao lâu và phải hỗ trợ nghĩa vụ nào? |
| Tiêu chuẩn hoặc framework | ISO/IEC 27001, ISO/IEC 27701, SOC 2, NIST, PCI DSS hoặc framework ngành | Tổ chức có cam kết, chứng nhận, phạm vi audit hoặc yêu cầu khách hàng nào khiến framework này áp dụng? |
| Chính sách nội bộ | Security policy, privacy policy, retention policy, access control standard | Chính sách nào áp dụng cho service, environment, dữ liệu và nhóm vận hành? |
| Quyết định rủi ro | Risk acceptance, exception, control waiver được phê duyệt | Ai có thẩm quyền chấp nhận, giới hạn nào, thời hạn và biện pháp bù trừ ra sao? |

Ví dụ về framework trong bảng chỉ giúp nhận diện nguồn có thể cần xem xét. Không mặc định mọi dịch vụ đều thuộc phạm vi PCI DSS, SOC 2, ISO certification hoặc một luật cụ thể. Tính áp dụng phụ thuộc vai trò của tổ chức, hoạt động thực tế, dữ liệu, khách hàng, địa lý, hợp đồng và quyết định phạm vi của người có thẩm quyền.

### Pháp luật, hợp đồng và tiêu chuẩn không thể thay thế lẫn nhau

Một tổ chức có thể được chứng nhận theo một tiêu chuẩn nhưng vẫn phải đáp ứng nghĩa vụ pháp lý hoặc điều khoản hợp đồng riêng. Ngược lại, một hợp đồng có thể yêu cầu báo cáo kiểm toán hoặc thời hạn thông báo ngắn hơn chính sách nội bộ. Cần giữ nguồn và căn cứ riêng trong requirements register.

Khi có xung đột hoặc yêu cầu khác nhau, không tự chọn điều khoản dễ thực hiện nhất. Ghi nhận xung đột, xác định chủ thể có thẩm quyền diễn giải và quyết định thứ tự áp dụng. Legal/Compliance hoặc Privacy owner cần xác nhận kết luận liên quan đến pháp luật và hợp đồng; kỹ sư chịu trách nhiệm cung cấp dữ kiện kỹ thuật và chứng minh khả năng thực thi.

## Xác định phạm vi áp dụng

Trước khi đọc sâu từng điều khoản, hãy xác định ranh giới của dịch vụ. Nếu phạm vi không rõ, nhóm có thể bỏ sót một hệ thống xử lý dữ liệu hoặc áp nhầm yêu cầu của một sản phẩm khác.

### Xác định thực thể và vai trò của tổ chức

Ghi rõ pháp nhân vận hành, đơn vị kinh doanh, đơn vị ký hợp đồng, bên quyết định mục đích xử lý và bên thực hiện xử lý theo mô hình nghiệp vụ. Một tổ chức có thể là bên kiểm soát dữ liệu trong một hoạt động và là bên xử lý theo chỉ dẫn của khách hàng trong hoạt động khác. Vai trò cần được xác định theo hoạt động cụ thể, không chỉ theo tên công ty hoặc tên dịch vụ.

Với mỗi dịch vụ, xác định:

- Pháp nhân hoặc đơn vị sở hữu dịch vụ và ký hợp đồng.
- Thị trường, quốc gia/khu vực cung cấp dịch vụ và nhóm người dùng mục tiêu.
- Loại khách hàng: cá nhân, doanh nghiệp, cơ quan nhà nước hoặc ngành được quản lý.
- Vai trò của tổ chức trong từng hoạt động dữ liệu.
- Các pháp nhân liên quan, công ty mẹ/con hoặc đơn vị hỗ trợ nếu có ảnh hưởng đến dữ liệu và quyền truy cập.
- Các nhà cung cấp, subprocessor và bên nhận dữ liệu.

Không suy ra phạm vi pháp lý chỉ từ nơi đặt cloud region. Nơi lưu trữ là một yếu tố, nhưng nơi tổ chức thành lập, nơi hoạt động, nơi người dùng cư trú, loại dịch vụ và vai trò xử lý cũng có thể quan trọng.

### Xác định dữ liệu và mục đích xử lý

Lập danh mục dữ liệu theo mục đích, không chỉ theo bảng database. Một hệ thống có thể xử lý thông tin tài khoản, định danh, liên hệ, giao dịch, thanh toán, vị trí, telemetry, nội dung người dùng, log hỗ trợ và dữ liệu do đối tác cung cấp. Mỗi nhóm có mức nhạy cảm và yêu cầu khác nhau.

Với mỗi nhóm dữ liệu, ghi:

- Chủ thể dữ liệu và nguồn thu thập.
- Mục đích nghiệp vụ và cơ sở xử lý được xác định bởi vai trò có thẩm quyền.
- Trường dữ liệu, mức nhạy cảm và khả năng nhận diện trực tiếp/gián tiếp.
- Hệ thống nguồn, nơi lưu, replica, cache, log, backup và dữ liệu dẫn xuất.
- Người hoặc workload có thể truy cập.
- Bên nhận, processor/subprocessor và luồng truyền dữ liệu.
- Thời hạn lưu giữ, cách xóa, archive và xử lý khi có hold.
- Quy trình đáp ứng yêu cầu của chủ thể dữ liệu nếu áp dụng.

Phân loại dữ liệu nên đủ chi tiết để quyết định kiểm soát. Ví dụ, log vận hành có thể không chứa nội dung người dùng nhưng vẫn chứa IP, user ID, email hoặc token. Dữ liệu giả danh (pseudonymized) vẫn có thể liên kết lại bằng thông tin phụ; không mặc định nó đã trở thành dữ liệu ẩn danh.

### Xác định kiến trúc và ranh giới hệ thống

Vẽ data flow và service boundary từ điểm thu thập đến điểm xóa. Bao gồm frontend/mobile client, API gateway, service, database, object storage, queue, analytics, observability, backup, support tool, identity provider và nhà cung cấp ngoài. Ghi cả luồng quản trị và luồng truy cập hỗ trợ, vì nhân viên hoặc vendor có thể xem dữ liệu production qua một công cụ phụ.

Ranh giới áp dụng cần bao gồm:

- Production và các môi trường có dữ liệu production hoặc bản sao dữ liệu.
- Cloud account/project/subscription, region, cluster, namespace và network zone.
- Database, object store, cache, message broker, search index và data warehouse.
- CI/CD, secrets manager, logging/monitoring và backup platform.
- Support, ticketing, CRM, analytics và công cụ quản trị.
- Processor/subprocessor và tích hợp đối tác.
- Nhân sự, on-call, nhà thầu và workload identity có quyền truy cập.

Một sơ đồ kiến trúc không cần mô tả mọi chi tiết triển khai, nhưng phải chỉ ra nơi dữ liệu đi qua, nơi kiểm soát được thực thi và chủ sở hữu của từng boundary. Nếu một luồng chưa rõ, ghi là gap cần xác minh thay vì bỏ khỏi phạm vi.

## Quy trình xác định yêu cầu áp dụng

Có thể tổ chức đánh giá theo chuỗi bước sau. Legal/Compliance và Privacy owner quyết định diễn giải nghĩa vụ; service owner và kỹ sư xác định cách thực thi trong hệ thống.

```mermaid
flowchart TD
    A[Chốt dịch vụ, pháp nhân và ranh giới] --> B[Kiểm kê dữ liệu, mục đích và luồng]
    B --> C[Thu thập luật, hợp đồng, tiêu chuẩn và policy]
    C --> D[Đánh giá điều kiện áp dụng từng yêu cầu]
    D --> E{Có áp dụng?}
    E -- Có --> F[Chuyển thành control objective và owner]
    E -- Không --> G[Ghi căn cứ không áp dụng và người xác nhận]
    E -- Chưa rõ --> H[Escalate Legal/Privacy/Compliance]
    H --> D
    F --> I[Ánh xạ control, evidence và test]
    G --> J[Requirements register được review]
    I --> J
    J --> K[ORR kiểm tra gap, exception và readiness]
```

### Bước 1: Thu thập nguồn có thẩm quyền

Thu thập tài liệu hiện hành từ nguồn được tổ chức công nhận: văn bản pháp luật chính thức, hợp đồng đã ký, phụ lục xử lý dữ liệu, policy nội bộ đã phê duyệt, phạm vi chứng nhận và yêu cầu audit. Ghi phiên bản, ngày hiệu lực, chủ sở hữu tài liệu, nơi lưu và người xác nhận.

Không dựa vào một bài blog, checklist cũ hoặc kết quả tìm kiếm không có ngữ cảnh để kết luận nghĩa vụ pháp lý. Tài liệu tham khảo có thể giúp phát hiện câu hỏi, nhưng quyết định áp dụng cần dựa trên nguồn có thẩm quyền và người chịu trách nhiệm diễn giải.

### Bước 2: Tách yêu cầu thành đơn vị có thể đánh giá

Một điều khoản dài có thể chứa nhiều yêu cầu. Hãy tách thành các obligation nhỏ, mỗi obligation có chủ thể, hành động, đối tượng, điều kiện, thời hạn và bằng chứng. Ví dụ, yêu cầu “bảo vệ dữ liệu và thông báo sự cố theo hợp đồng” có thể tách thành kiểm soát truy cập, mã hóa, logging, phát hiện, escalation, đánh giá ảnh hưởng và quy trình thông báo.

Không chuyển nguyên văn cả chương của một tiêu chuẩn thành một checkbox. Hãy xác định kết quả cần đạt và cách kiểm chứng trong bối cảnh dịch vụ.

### Bước 3: Đánh giá điều kiện áp dụng

Với từng obligation, ghi:

- Có áp dụng trực tiếp cho pháp nhân hoặc dịch vụ không?
- Có điều kiện nào kích hoạt, ví dụ loại dữ liệu, vai trò xử lý, khách hàng, ngành hoặc lãnh thổ?
- Có ngoại lệ hoặc ngưỡng áp dụng được nêu trong nguồn không?
- Dịch vụ có nằm trong phạm vi chứng nhận/audit hay hợp đồng không?
- Có bên thứ ba hoặc hệ thống phụ thuộc làm phát sinh nghĩa vụ bổ sung không?
- Ai có thẩm quyền xác nhận kết luận?

Kết quả nên là `APPLICABLE`, `NOT_APPLICABLE` hoặc `NEEDS_REVIEW`. Không dùng `NOT_APPLICABLE` chỉ vì chưa có dữ liệu hoặc chưa biết cách triển khai. Mọi kết luận không áp dụng cần có căn cứ và người xác nhận.

### Bước 4: Chuyển yêu cầu thành mục tiêu kiểm soát

Một yêu cầu pháp lý hoặc hợp đồng thường mô tả kết quả cần bảo đảm, không chỉ định chính xác công nghệ. Ví dụ, yêu cầu giới hạn truy cập có thể được đáp ứng bằng SSO, RBAC, JIT, approval và audit; lựa chọn kiểm soát phụ thuộc kiến trúc và rủi ro.

Viết control objective theo cách đo được: “Chỉ danh tính được phê duyệt mới có thể truy cập dữ liệu production nhạy cảm; quyền có thời hạn; thao tác được ghi nhận và review.” Sau đó ánh xạ sang policy, cấu hình, quy trình, test và evidence.

### Bước 5: Xác định owner và evidence

Mỗi requirement cần có owner chịu trách nhiệm, implementer, reviewer và evidence source. Bằng chứng phải chứng minh kiểm soát hoạt động trong môi trường và phạm vi liên quan, không chỉ chứng minh tài liệu đã được viết.

### Bước 6: Đánh giá gap, exception và rủi ro

Nếu control chưa tồn tại hoặc bằng chứng chưa đủ, ghi gap, tác động, mức ưu tiên, biện pháp tạm thời, owner và deadline. Nếu cần exception, xác định thẩm quyền phê duyệt, phạm vi, thời hạn, điều kiện xem xét lại và rủi ro còn lại. Không để exception vô thời hạn hoặc dùng một approval chung cho nhiều yêu cầu không liên quan.

## Requirements register: sổ đăng ký yêu cầu

Requirements register là nguồn quản lý tập trung các nghĩa vụ áp dụng cho dịch vụ. Nó giúp theo dõi nguồn, phạm vi, diễn giải, control mapping, owner, evidence, trạng thái và thay đổi. Register nên có version history và liên kết đến tài liệu nguồn có quyền truy cập phù hợp.

### Trường thông tin nên có

| Trường | Nội dung |
|---|---|
| Requirement ID | Mã định danh ổn định cho obligation |
| Source type | Law/regulation, contract, standard, internal policy hoặc risk decision |
| Source reference | Tên tài liệu, điều khoản/section, version và vị trí nguồn |
| Effective/review date | Ngày hiệu lực, ngày rà soát và ngày cần đánh giá lại |
| Applicability | Applicable, not applicable hoặc needs review |
| Applicability rationale | Điều kiện, dữ kiện và căn cứ cho kết luận |
| Scope | Pháp nhân, service, data, region, environment và bên liên quan |
| Obligation | Nội dung yêu cầu đã được tách thành đơn vị kiểm chứng |
| Control objective | Kết quả kiểm soát cần đạt |
| Control implementation | Policy, technical control, process hoặc contract mechanism |
| Owner/approver | Người chịu trách nhiệm và người xác nhận diễn giải |
| Evidence | Log, report, config, test, contract, approval hoặc record |
| Test method | Cách xác minh kiểm soát hoạt động |
| Status | Planned, implemented, tested, gap, exception hoặc retired |
| Risk/exception | Rủi ro còn lại, biện pháp bù trừ, approver và expiry |

Không đưa toàn bộ văn bản có bản quyền hoặc nội dung hợp đồng nhạy cảm vào một register có quyền truy cập rộng. Lưu tham chiếu đến nguồn có kiểm soát, trích đoạn cần thiết theo policy và giữ phân quyền phù hợp.

### Ví dụ một dòng requirement

```yaml
requirement:
  id: PRIV-ACCESS-004
  source:
    type: contract
    reference: "customer-dpa / security-schedule / section-reference"
    version: "signed-version"
    owner: "legal-compliance"
  applicability:
    status: applicable
    scope:
      service: "orders-api"
      environment: production
      data_categories:
        - customer-account-data
        - transaction-data
    rationale: "Service processes the in-scope customer data under the agreed role"
    approved_by: "privacy-owner"
  obligation: "Restrict production access to authorized personnel and retain reviewable access records"
  control:
    objective: "Least-privilege access with traceable approval and privileged activity"
    implementation:
      - "SSO and MFA"
      - "JIT access with expiry"
      - "Privileged audit events"
  owner: "service-owner"
  evidence:
    - "access-review-record"
    - "jit-grant-and-revoke-sample"
    - "privileged-audit-sample"
  test: "Verify access grant, scope, expiry and audit correlation"
  status: tested
  next_review: "YYYY-MM-DD"
```

Đây là cấu trúc minh họa, không phải kết luận rằng một điều khoản hợp đồng cụ thể tồn tại hoặc áp dụng cho mọi dịch vụ. Thay placeholder bằng nguồn đã ký, điều khoản được xác nhận và evidence thực tế. Không dùng giá trị `applicable` nếu chưa có người có thẩm quyền xác nhận phạm vi.

## Ánh xạ yêu cầu thành kiểm soát kỹ thuật và vận hành

Một yêu cầu thường cần nhiều control phối hợp. Ngược lại, một control có thể đáp ứng nhiều obligation. Cần duy trì liên kết hai chiều để biết thay đổi một control ảnh hưởng đến yêu cầu nào và một yêu cầu đang được đáp ứng bằng những cơ chế nào.

| Nhóm yêu cầu | Mục tiêu kiểm soát | Ví dụ triển khai | Bằng chứng có thể dùng |
|---|---|---|---|
| Governance/ownership | Có người chịu trách nhiệm và quyết định rõ | Service owner, data owner, security owner, RACI | Service catalog, RACI, approval record |
| Data inventory/purpose | Biết dữ liệu nào được xử lý và vì sao | Data inventory, data flow, purpose register | Data map, schema catalog, review record |
| Access control | Chỉ người/workload được phép mới truy cập | SSO, MFA, RBAC/ABAC, JIT, workload identity | IAM policy, access review, grant/revoke log |
| Data protection | Bảo vệ dữ liệu khi truyền, lưu và sử dụng | Encryption, key management, masking, secret management | Config, key policy, test, audit record |
| Secure development | Giảm lỗi bảo mật trước release | Threat modeling, code review, SAST/DAST, dependency scan | Pipeline result, review, remediation record |
| Vulnerability management | Phát hiện, ưu tiên và khắc phục lỗ hổng | Scanning, patch process, exception expiry | Scan report, ticket, patch evidence |
| Logging/monitoring | Phát hiện hành vi và sự cố liên quan | Security event, audit log, alert, correlation | Alert test, sample event, dashboard |
| Incident response | Phản ứng, bảo toàn bằng chứng và thông báo đúng quy trình | Incident plan, escalation, breach assessment workflow | Exercise record, timeline, post-incident action |
| Data retention/deletion | Giữ và xóa dữ liệu theo chính sách | Retention job, deletion workflow, backup lifecycle | Policy, deletion report, restore test |
| Resilience/continuity | Duy trì hoặc khôi phục dịch vụ | Backup, DR, capacity, failover, runbook | Restore exercise, RTO/RPO report |
| Supplier management | Kiểm soát rủi ro bên xử lý dữ liệu | Due diligence, contract clauses, subprocessor inventory | Vendor assessment, DPA, review record |
| Privacy rights/process | Xử lý yêu cầu của chủ thể dữ liệu khi áp dụng | Intake, identity verification, search/export/delete workflow | Request register, completion evidence |
| Cross-border/data location | Biết và kiểm soát nơi dữ liệu được chuyển/lưu | Region constraints, transfer assessment, vendor configuration | Data flow, region config, approval |
| Change/release | Không phá vỡ control khi triển khai | Change review, compatibility, rollback, approval | Release record, test, change ticket |

Đây là nhóm control tham khảo. Không áp dụng mọi dòng một cách máy móc; hãy chọn theo obligation đã xác định. Một dịch vụ không xử lý dữ liệu cá nhân có thể không cần một số privacy workflow, nhưng vẫn cần xác nhận điều đó bằng inventory và quyết định phạm vi. Một dịch vụ có dữ liệu thanh toán có thể cần đánh giá thêm yêu cầu ngành hoặc tiêu chuẩn thanh toán nếu tổ chức thực sự thuộc phạm vi.

### Control mapping hai chiều

Ví dụ, access control có thể hỗ trợ yêu cầu hợp đồng về giới hạn truy cập, policy nội bộ về least privilege và một control objective trong framework. Nhưng evidence phải chỉ ra control đáp ứng từng điều kiện cụ thể. Một ảnh chụp IAM role không chứng minh access review được thực hiện, JIT tự hết hạn hoặc mọi đường truy cập đều được bảo vệ.

Tạo mapping:

`Source requirement → obligation → control objective → implementation → test → evidence → owner`

Và chiều ngược:

`Control → requirements supported → scope/limitations → evidence freshness`

Khi một control bị thay đổi hoặc tắt, register cho biết obligation nào cần đánh giá lại. Khi nguồn yêu cầu thay đổi, mapping cho biết những control, test và runbook cần cập nhật.

## Các lĩnh vực bảo mật và quyền riêng tư cần xem xét

Không phải mọi lĩnh vực đều áp dụng cho mọi dịch vụ. Dùng danh sách dưới đây như một bộ câu hỏi để xác định phạm vi và gap.

### Governance và trách nhiệm

Xác định owner của dịch vụ, dữ liệu, bảo mật, quyền riêng tư, vendor và incident. RACI cần nói ai quyết định, ai thực hiện, ai được tham vấn và ai được thông báo. Quyền phê duyệt exception, thay đổi retention, truy cập dữ liệu, thông báo sự cố và chấp nhận rủi ro phải rõ.

### Data minimization và purpose limitation

Thu thập và sử dụng dữ liệu theo mục đích đã xác định; tránh thu thập trường không cần thiết hoặc tái sử dụng dữ liệu cho mục đích mới mà chưa đánh giá. Kiểm tra telemetry, debug log, analytics và dữ liệu test vì chúng có thể vô tình mở rộng phạm vi xử lý.

### Data subject rights và yêu cầu dữ liệu

Nếu dịch vụ xử lý dữ liệu cá nhân trong phạm vi có nghĩa vụ tương ứng, cần xác định quy trình nhận, xác minh, định tuyến và xử lý yêu cầu như truy cập, sửa, xóa, hạn chế hoặc các quyền khác theo nguồn áp dụng. Không tự giả định mọi loại yêu cầu hoặc thời hạn giống nhau ở mọi jurisdiction. Quy trình kỹ thuật cần tìm được dữ liệu trong hệ thống chính, bản sao và bên xử lý; cần biết khi nào phải giữ lại theo nghĩa vụ khác và ai quyết định xung đột.

### Retention, archive và deletion

Chính sách cần xác định thời điểm bắt đầu, thời hạn, mục đích, ngoại lệ, legal hold và cách xóa. Bao gồm database, replica, cache, log, export, analytics, backup và nhà cung cấp. Bằng chứng xóa cần đủ để kiểm tra nhưng không tái lưu payload đã bị xóa.

### Encryption và key management

Xác định dữ liệu nào cần mã hóa khi truyền/lưu, ai có quyền dùng khóa, cách rotate/revoke, cách backup key và xử lý khi key bị lộ. Encryption không thay thế access control hoặc data minimization. Cần xác minh key management trong cả tình huống vận hành bình thường và recovery.

### Secure development và vulnerability management

Xác định yêu cầu về review code, threat modeling, dependency, container/image scanning, patching, penetration testing và xử lý vulnerability theo mức độ. Ghi rõ phạm vi, tần suất, ngưỡng khắc phục và cách chấp nhận ngoại lệ. Không coi một kết quả scan sạch là bằng chứng toàn diện về bảo mật.

### Logging, monitoring và audit

Xác định event nào cần ghi, retention, quyền truy cập, tính toàn vẹn, alert và khả năng truy xuất. Cần bảo vệ audit log khỏi bị sửa/xóa bởi chính actor được giám sát, đồng thời hạn chế dữ liệu cá nhân và secret trong log.

### Incident response và breach notification

Quy trình cần xác định cách phát hiện, phân loại, điều tra, bảo toàn bằng chứng, containment, khôi phục, đánh giá ảnh hưởng và thông báo cho các bên liên quan khi nghĩa vụ áp dụng yêu cầu. Thời hạn thông báo có thể khác theo luật, hợp đồng, loại sự cố và vai trò của tổ chức. Không hard-code một mốc giờ chung vào runbook nếu chưa được Legal/Privacy owner xác nhận. Runbook nên chỉ rõ ai đánh giá clock bắt đầu, ai phê duyệt nội dung và kênh thông báo nào được phép dùng.

### Business continuity và disaster recovery

Đối chiếu nghĩa vụ về availability, resilience, backup, restore, RTO/RPO, kiểm thử và thông báo gián đoạn nếu có. Bằng chứng cần phản ánh kết quả restore thực tế và khả năng phục hồi dữ liệu, không chỉ trạng thái backup job.

### Supplier và subprocessor

Kiểm kê nhà cung cấp có thể truy cập hoặc xử lý dữ liệu, nơi xử lý, mục đích, quyền hỗ trợ, subprocessor và điều kiện chấm dứt. Xác định hợp đồng yêu cầu đánh giá bảo mật, DPA, audit, thông báo sự cố, hỗ trợ yêu cầu dữ liệu hoặc xóa dữ liệu như thế nào. Một chứng nhận của vendor không tự động chứng minh cấu hình sử dụng của dịch vụ đã an toàn.

### Cross-border transfer và data residency

Nếu dữ liệu đi qua biên giới hoặc được truy cập từ một quốc gia khác, xác định nguồn yêu cầu, loại dữ liệu, bên nhận, mục đích, cơ chế chuyển và điều kiện áp dụng. Phân biệt nơi lưu trữ với nơi có thể truy cập hoặc hỗ trợ từ xa. Cần ghi bằng chứng về region, replication, support access và vendor processing location. Không kết luận rằng chọn một cloud region duy nhất đã giải quyết mọi nghĩa vụ chuyển dữ liệu.

## Đánh giá quyền riêng tư trong vòng đời dịch vụ

Privacy cần được xem xét từ thiết kế đến vận hành, không chỉ ở màn hình consent. Với mỗi mục đích xử lý, nhóm cần xác định dữ liệu tối thiểu, thông báo phù hợp, quyền truy cập, thời hạn, luồng chia sẻ và cách đáp ứng yêu cầu liên quan.

### Privacy by design và by default

Thiết kế mặc định nên giảm lượng dữ liệu thu thập, giới hạn quyền truy cập và hạn chế chia sẻ. Các lựa chọn có thể gồm:

- Dùng định danh nội bộ thay cho thông tin trực tiếp khi không cần.
- Mask hoặc redact dữ liệu trong log, trace và support view.
- Chỉ bật telemetry cần thiết; đặt sampling và retention phù hợp.
- Tách dữ liệu định danh khỏi dữ liệu phân tích khi khả thi.
- Giới hạn export, download và chia sẻ dữ liệu.
- Dùng dữ liệu tổng hợp hoặc dữ liệu tổng hợp giả lập cho test khi phù hợp.
- Thiết kế chức năng xóa/sửa dữ liệu và propagation đến hệ thống downstream.
- Giữ quyền truy cập theo purpose và role, không mặc định mọi kỹ sư có thể xem payload.

### Privacy impact assessment

Privacy Impact Assessment (PIA) hoặc Data Protection Impact Assessment (DPIA) có thể cần thiết khi hoạt động xử lý có khả năng tạo rủi ro cao hoặc khi nguồn yêu cầu áp dụng quy định cụ thể. Tên gọi, điều kiện bắt buộc và nội dung đánh giá phụ thuộc jurisdiction và policy. Privacy/Legal owner quyết định có cần thực hiện; kỹ thuật cung cấp data flow, kiến trúc, threat/risk, volume, retention, access path và biện pháp giảm thiểu.

Đánh giá có thể xem xét:

- Mục đích và tính cần thiết của xử lý.
- Loại dữ liệu và nhóm chủ thể bị ảnh hưởng.
- Quy mô, tần suất, mức độ nhạy cảm và khả năng liên kết dữ liệu.
- Bên nhận, processor/subprocessor và chuyển dữ liệu.
- Nguy cơ truy cập trái phép, lộ lọt, phân biệt đối xử hoặc tác động quyền của cá nhân.
- Kiểm soát giảm thiểu, residual risk và owner.
- Cách xử lý yêu cầu của chủ thể và sự cố dữ liệu.

Không coi một mẫu DPIA đã điền là đủ nếu chưa có review, phê duyệt và action cho rủi ro còn lại.

### Consent, notice và purpose changes

Nếu hoạt động dựa vào consent hoặc yêu cầu thông báo, cần xác định cách ghi nhận trạng thái, phiên bản nội dung, thời điểm, phạm vi và cách rút lại/điều chỉnh theo nghĩa vụ áp dụng. Không giả định consent là cơ sở duy nhất hoặc phù hợp cho mọi xử lý. Việc thay đổi mục đích cần được đánh giá lại bởi Privacy/Legal owner trước khi triển khai.

## Kiểm soát bên thứ ba và hợp đồng xử lý dữ liệu

Nhà cung cấp có thể mở rộng ranh giới xử lý và truy cập của dịch vụ. Cần lập inventory vendor theo mức độ ảnh hưởng, không chỉ theo danh sách mua sắm.

Với mỗi vendor, ghi:

- Dịch vụ được cung cấp và component sử dụng.
- Loại dữ liệu có thể được truy cập/xử lý.
- Vai trò và mục đích xử lý.
- Region, nơi lưu trữ và nơi hỗ trợ từ xa.
- Subprocessor và luồng chuyển dữ liệu.
- Cơ chế xác thực, phân quyền và logging.
- Điều khoản bảo mật, privacy, retention, deletion và incident notification.
- Quyền audit, báo cáo chứng nhận và giới hạn của báo cáo.
- Exit plan, export, return/deletion và thời hạn xử lý khi chấm dứt.
- Owner nội bộ và ngày đánh giá lại.

### Đánh giá bằng chứng vendor

Evidence của vendor có thể gồm security questionnaire, audit report, chứng nhận, penetration test summary, vulnerability process, incident process, data location statement và DPA. Kiểm tra phạm vi, thời kỳ, service covered, subservice organization, exception và qualification. Một báo cáo chỉ bao phủ một region hoặc product không tự động bao phủ cấu hình đang dùng.

Nếu vendor không đáp ứng yêu cầu, ghi gap và quyết định: thay đổi cấu hình, bổ sung điều khoản, áp dụng biện pháp bù trừ, giới hạn dữ liệu hoặc chọn nhà cung cấp khác. Không chuyển rủi ro sang vendor mà không có owner và đánh giá.

## Đánh giá yêu cầu về incident và thông báo

Một dịch vụ cần biết sự cố nào có thể kích hoạt nghĩa vụ thông báo. Không phải mọi outage đều là data breach; cũng không phải mọi sự cố bảo mật đều có cùng đối tượng nhận thông báo hoặc cùng thời hạn. Phân loại phải dựa trên dữ kiện và nguồn nghĩa vụ.

### Xác định trigger và clock

Register nên ghi rõ sự kiện nào có thể kích hoạt quy trình: mất tính bí mật, toàn vẹn hoặc khả dụng của dữ liệu; truy cập trái phép; mất thiết bị; sự cố processor; gián đoạn dịch vụ theo SLA; hoặc sự kiện chuyên ngành khác. Với mỗi trigger, xác định:

- Nguồn luật/hợp đồng/policy và điều khoản tham chiếu.
- Định nghĩa sự kiện và điều kiện áp dụng.
- Mốc bắt đầu tính thời hạn theo cách diễn giải đã được phê duyệt.
- Người chịu trách nhiệm đánh giá, xác nhận và phê duyệt.
- Bên cần thông báo: cơ quan, khách hàng, đối tác, chủ thể dữ liệu hoặc nội bộ.
- Kênh và mẫu thông báo được phép sử dụng.
- Nội dung ban đầu, cập nhật tiếp theo và hồ sơ lưu lại.
- Cách xử lý khi thông tin chưa đầy đủ hoặc có nhiều jurisdiction/contract cùng áp dụng.

Không để kỹ sư on-call tự diễn giải thời hạn pháp lý trong lúc incident. Runbook cần yêu cầu escalation sớm đến Legal/Privacy/Compliance để xác định clock và nghĩa vụ, trong khi kỹ thuật bảo toàn evidence, xác định scope và cung cấp timeline.

### Diễn tập và bằng chứng

Tabletop nên mô phỏng một sự cố có khả năng liên quan đến dữ liệu hoặc nghĩa vụ hợp đồng. Đo thời gian phát hiện, escalation, xác định scope, tìm vendor liên quan và chuẩn bị thông tin cho người có thẩm quyền. Không gửi thông báo thật trong diễn tập nếu không có phê duyệt; dùng mẫu và kênh thử nghiệm được kiểm soát.

## Bằng chứng: chứng minh kiểm soát hoạt động

Evidence cần trả lời được yêu cầu nào đang được đáp ứng, ở đâu, khi nào, bởi ai và bằng cách nào. Một policy PDF chứng minh tổ chức đã định nghĩa quy tắc; nó không tự chứng minh cấu hình production thực thi quy tắc.

| Loại bằng chứng | Ví dụ | Điều cần xác minh |
|---|---|---|
| Governance | RACI, service owner, policy approval, risk acceptance | Còn hiệu lực, đúng dịch vụ và đúng người có thẩm quyền |
| Scope/data | Data inventory, data flow, system boundary, vendor list | Bao phủ các bản sao, luồng hỗ trợ và môi trường liên quan |
| Configuration | IAM, encryption, retention, network, logging config | Lấy từ môi trường thực, có version/time và không lộ secret |
| Operational record | Access review, change ticket, incident record, deletion log | Có actor, thời điểm, phạm vi, kết quả và approval |
| Test result | Restore exercise, access test, vulnerability test, alert test | Có scope, phương pháp, kết quả, finding và người review |
| Supplier | DPA, security report, subprocessor list, audit evidence | Đúng vendor/product/region và thời kỳ |
| Monitoring | Dashboard, alert delivery, audit ingest, SLO report | Dữ liệu đủ mới, rule hoạt động và có owner |
| Exception | Waiver, compensating control, expiry, residual risk | Phê duyệt đúng thẩm quyền và có ngày review |

### Evidence quality

Evidence tốt cần:

- **Relevant:** liên quan trực tiếp đến requirement và scope.
- **Current:** phản ánh trạng thái trong khoảng thời gian cần chứng minh.
- **Authentic:** có nguồn, timestamp, owner và khả năng xác minh.
- **Complete enough:** bao phủ các component, region, role và data flow cần thiết.
- **Traceable:** liên kết được với requirement ID, control ID, change hoặc test.
- **Protected:** quyền truy cập phù hợp, không lộ secret hoặc dữ liệu nhạy cảm ngoài nhu cầu.
- **Repeatable:** có thể tái kiểm tra bằng quy trình hoặc truy vấn được ghi lại.

Ảnh chụp màn hình rời rạc thường yếu hơn export có metadata hoặc log từ hệ thống nguồn. Nếu dùng screenshot, ghi nguồn, thời điểm, người chụp, bộ lọc và phạm vi. Không chỉnh sửa nội dung theo cách làm sai lệch ý nghĩa; nếu cần che dữ liệu nhạy cảm, giữ bản gốc trong kho bảo vệ theo policy và ghi nhận phương pháp redaction.

### Evidence freshness và retention

Một bằng chứng từng đúng có thể đã lỗi thời sau khi policy, code, role, region hoặc vendor thay đổi. Mỗi evidence cần có thời điểm, version và trigger review. Thời hạn lưu evidence phải theo policy và nghĩa vụ áp dụng; không mặc định giữ vô thời hạn vì audit.

## Quản lý gap, exception và risk acceptance

Không phải mọi yêu cầu đều có thể hoàn tất trước cùng một thời điểm. Tuy nhiên, khoảng trống phải được nhìn thấy và xử lý theo thẩm quyền.

### Phân loại gap

Có thể phân loại:

- **Not implemented:** chưa có control cần thiết.
- **Partially implemented:** control chỉ bao phủ một phần scope.
- **Implemented, not tested:** có cấu hình hoặc quy trình nhưng chưa có bằng chứng vận hành.
- **Evidence gap:** control có thể hoạt động nhưng thiếu evidence đáng tin cậy.
- **Ownership gap:** chưa có người chịu trách nhiệm hoặc approver.
- **Third-party gap:** vendor/processor chưa đáp ứng hoặc chưa cung cấp đủ thông tin.
- **Interpretation gap:** chưa rõ yêu cầu có áp dụng hoặc cách diễn giải còn tranh chấp.
- **Exception:** có quyết định tạm chấp nhận sai lệch với phạm vi và thời hạn cụ thể.

### Nội dung risk/exception record

Một record nên có requirement/control liên quan, mô tả gap, scope bị ảnh hưởng, tác động, khả năng xảy ra, biện pháp bù trừ, residual risk, approver, owner, expiry, review date và điều kiện đóng. Không dùng một risk acceptance để miễn trừ mọi control trong một domain.

Risk acceptance cần được phê duyệt bởi người có thẩm quyền theo policy và không thể thay thế nghĩa vụ pháp lý bắt buộc nếu nguồn áp dụng không cho phép miễn trừ. Khi có nghi vấn, Legal/Compliance phải xác nhận trước khi chấp nhận. Kỹ sư không tự quyết định bỏ qua nghĩa vụ vì khó triển khai.

### Điều kiện đóng gap

Gap chỉ được đóng khi control đã được triển khai, test phù hợp đã đạt, evidence được lưu, owner xác nhận và register được cập nhật. Một ticket đã chuyển sang Done hoặc một tài liệu đã sửa không đủ nếu control thực tế chưa hoạt động.

## Thay đổi nghĩa vụ và quản lý vòng đời

Requirements assessment không phải hoạt động làm một lần rồi cất đi. Nghĩa vụ có thể thay đổi khi tổ chức vào thị trường mới, ký hợp đồng mới, xử lý loại dữ liệu mới, đổi nhà cung cấp hoặc thay đổi kiến trúc.

Các trigger cần review lại:

- Dịch vụ mở rộng quốc gia/khu vực hoặc nhóm khách hàng.
- Thay đổi pháp nhân, vai trò xử lý hoặc mục đích sử dụng dữ liệu.
- Thu thập trường dữ liệu mới, tăng quy mô hoặc xử lý dữ liệu nhạy cảm hơn.
- Thêm analytics, AI/ML, telemetry hoặc tính năng profiling mới.
- Chuyển region, cloud provider, subprocessor hoặc support location.
- Thay đổi retention, backup, deletion, encryption hoặc access model.
- Ký mới/gia hạn hợp đồng, SLA, DPA hoặc security schedule.
- Thay đổi luật, quy định, tiêu chuẩn, chứng nhận hoặc policy nội bộ.
- Incident, audit finding hoặc complaint cho thấy đánh giá trước đó chưa đầy đủ.
- Thay đổi release/architecture ảnh hưởng đến control hoặc evidence.

Thiết lập owner theo dõi nguồn thay đổi và lịch review. Khi có thay đổi, xác định requirement bị ảnh hưởng, cập nhật applicability, control mapping, test, runbook và evidence. Giữ lịch sử để biết quyết định nào có hiệu lực ở từng thời điểm.

## Ví dụ: đánh giá một dịch vụ xử lý đơn hàng

Giả sử một dịch vụ xử lý đơn hàng cho khách hàng doanh nghiệp. Nó lưu thông tin tài khoản và liên hệ, ghi giao dịch, phát event cho hệ thống fulfillment, lưu hóa đơn trong object storage, gửi log đến nền tảng quan sát và dùng một nhà cung cấp hỗ trợ. Ví dụ này minh họa phương pháp; nó không khẳng định luật, tiêu chuẩn hay điều khoản cụ thể nào tự động áp dụng.

### Xác định phạm vi

Nhóm xác định pháp nhân cung cấp dịch vụ, khách hàng ký hợp đồng, vai trò xử lý dữ liệu theo từng luồng, thị trường phục vụ và region. Data owner lập inventory cho account data, transaction data, invoice object, event, log và support record. Kiến trúc sư vẽ luồng từ API đến database, queue, fulfillment, storage, analytics và vendor support.

### Thu thập và đánh giá nguồn

Legal/Compliance thu thập hợp đồng khách hàng, DPA/security schedule, policy nội bộ và các nguồn pháp luật có thể áp dụng dựa trên thị trường, loại dữ liệu và vai trò của tổ chức. Security owner xác định framework hoặc chứng nhận trong phạm vi công ty/khách hàng. Mỗi điều khoản được tách thành obligation và đánh dấu applicable, not applicable hoặc needs review với căn cứ.

### Ánh xạ control

Một yêu cầu giới hạn truy cập được ánh xạ đến SSO/MFA, role production, JIT, audit log và access review. Yêu cầu bảo vệ dữ liệu được ánh xạ đến encryption, key management, masking và secret controls. Yêu cầu retention/deletion được ánh xạ đến policy theo dataset, job xóa, backup lifecycle và deletion verification. Yêu cầu incident được ánh xạ đến alert, escalation, evidence preservation và notification assessment workflow.

### Xác minh và ORR

Nhóm thu thập IAM policy, access review, encryption config, key policy, data flow, vendor assessment, retention test, restore report, incident tabletop và dashboard. ORR phát hiện rằng log support có thể chứa email và một số field request chưa được redact. Đây là gap có owner, deadline và test xác nhận. Nhóm cũng phát hiện hợp đồng của một khách hàng có điều khoản thông báo riêng; Legal xác nhận cách tính thời hạn và bổ sung vào incident runbook.

Kết quả ORR không chỉ là một nhãn “compliant”. Nó là danh sách requirement áp dụng, control đã kiểm chứng, gap còn mở, exception được phê duyệt và quyết định triển khai theo thẩm quyền.

## Mẫu requirements register và control mapping

YAML dưới đây minh họa cấu trúc quản lý nhiều nguồn. Đây không phải schema chuẩn của một công cụ cụ thể; tổ chức có thể ánh xạ vào GRC, ticketing hoặc repository compliance.

```yaml
service: orders-api
assessment:
  id: REQ-ASSESS-001
  owner: service-owner
  reviewed_at: "YYYY-MM-DD"
  scope:
    legal_entity: "approved-entity-reference"
    markets:
      - "confirmed-market"
    environments:
      - production
    data_categories:
      - customer-account-data
      - transaction-data
      - operational-logs
requirements:
  - id: REQ-001
    source_type: contract
    source_reference: "signed-contract/section-reference"
    source_version: "approved-version"
    applicability: applicable
    rationale: "Confirmed by authorized legal/privacy owner"
    obligation: "Restrict access to in-scope production data"
    control_objective: "Only authorized identities can access the defined data scope"
    controls:
      - IAM-PROD-01
      - AUDIT-PRIV-02
    owner: security-owner
    evidence:
      - "access-review-record"
      - "privileged-audit-sample"
    test: "Verify role scope, JIT expiry and audit correlation"
    status: tested
    next_review: "YYYY-MM-DD"
  - id: REQ-002
    source_type: internal-policy
    source_reference: "data-retention-policy/section-reference"
    applicability: needs-review
    rationale: "Dataset retention trigger requires owner confirmation"
    obligation: "Retain and delete data according to the approved schedule"
    control_objective: "Lifecycle jobs apply the approved retention rule to all in-scope copies"
    controls:
      - DATA-LIFECYCLE-03
    owner: data-owner
    status: gap
    next_review: "YYYY-MM-DD"
exceptions: []
```

Các ID, tên nguồn và trạng thái trong ví dụ là placeholder. Chỉ đánh dấu `applicable` khi có căn cứ và người xác nhận. Nếu requirement chưa rõ, dùng `needs-review`; không tự biến thành `not-applicable` để làm sạch báo cáo.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh rằng yêu cầu bảo mật, quyền riêng tư và nghĩa vụ áp dụng đã được nhận diện và chuyển thành kiểm soát vận hành. Người đánh giá nên kiểm tra:

1. Pháp nhân, vai trò xử lý, thị trường, khách hàng và phạm vi dịch vụ đã được xác định chưa?
2. Data inventory và data flow có bao phủ database, log, backup, support tool, analytics và vendor không?
3. Nguồn pháp luật, hợp đồng, tiêu chuẩn và policy có version/owner và căn cứ áp dụng không?
4. Mỗi requirement có trạng thái applicability và người có thẩm quyền xác nhận không?
5. Obligation đã được chuyển thành control objective, implementation, owner và test chưa?
6. Có mapping hai chiều từ requirement đến control và từ control về requirement không?
7. Quyền riêng tư, retention, deletion, cross-border và supplier processing đã được đánh giá khi áp dụng chưa?
8. Incident/breach workflow xác định trigger, clock, approver và escalation theo từng nguồn nghĩa vụ chưa?
9. Evidence có liên quan, mới, xác thực, đầy đủ, truy vết được và được bảo vệ không?
10. Gap/exception có risk, compensating control, approver, owner, expiry và exit criteria không?
11. Có trigger review khi đổi thị trường, dữ liệu, vendor, hợp đồng, kiến trúc hoặc quy định không?
12. Các finding có ảnh hưởng đến Go/No-Go đã được xử lý hoặc chấp nhận theo thẩm quyền chưa?

Bằng chứng có thể gồm requirements register, data inventory, data flow, applicability decision, control mapping, policy, DPA/contract reference, vendor assessment, privacy impact assessment khi cần, access review, retention/deletion test, incident exercise, audit sample và exception register. Bằng chứng phải gắn với đúng service, pháp nhân, môi trường, phiên bản và thời điểm.

Không kết luận dịch vụ “đã tuân thủ mọi quy định” chỉ vì có một chứng nhận hoặc một checklist đã điền. ORR nên đưa ra kết luận có phạm vi: yêu cầu nào đã xác định, control nào đã kiểm chứng, gap nào còn lại và ai có thẩm quyền quyết định chấp nhận rủi ro.

## Checklist đối chiếu yêu cầu

- [ ] Pháp nhân, vai trò của tổ chức, thị trường và nhóm khách hàng được xác định.
- [ ] Service boundary bao gồm production, môi trường có dữ liệu thật, support tool và vendor.
- [ ] Data inventory phân loại dữ liệu, mục đích, nguồn, nơi lưu, bản sao và bên nhận.
- [ ] Data flow thể hiện luồng dữ liệu và đường truy cập quản trị.
- [ ] Nguồn luật, hợp đồng, tiêu chuẩn và policy được thu thập từ nguồn có thẩm quyền.
- [ ] Mỗi obligation được tách rõ và có source reference/version.
- [ ] Applicability là applicable/not-applicable/needs-review với căn cứ và approver.
- [ ] Yêu cầu được ánh xạ thành control objective, implementation, owner và test.
- [ ] Mapping hai chiều giúp xác định ảnh hưởng khi requirement/control thay đổi.
- [ ] Privacy by design, purpose, minimization, retention và data subject workflow được xem xét khi áp dụng.
- [ ] Vendor, subprocessor, data location và cross-border access được đánh giá.
- [ ] Incident/breach notification workflow có trigger, clock owner, approver và kênh phù hợp.
- [ ] Evidence liên quan, mới, xác thực, đầy đủ, truy vết được và được bảo vệ.
- [ ] Gap/exception có risk, compensating control, approver, owner, expiry và exit criteria.
- [ ] Có trigger và lịch review khi thay đổi dữ liệu, thị trường, hợp đồng, vendor, kiến trúc hoặc nguồn nghĩa vụ.
- [ ] ORR ghi rõ phạm vi kết luận, giới hạn, finding và người quyết định Go/No-Go.

Mục không áp dụng cần ghi lý do và người xác nhận. Mục đạt phải có bằng chứng từ hệ thống hoặc hồ sơ có thẩm quyền. Mục `needs-review` hoặc gap không được coi là pass chỉ vì chưa có incident hay chưa bị audit hỏi đến.

## Những sai lầm thường gặp

- **Chọn một checklist tiêu chuẩn rồi áp cho mọi dịch vụ:** có thể bỏ sót nghĩa vụ theo hợp đồng hoặc áp nhầm scope. Xác định pháp nhân, dữ liệu, vai trò và thị trường trước.
- **Coi chứng nhận là bằng chứng tuân thủ toàn diện:** phạm vi chứng nhận có thể không bao gồm service, region hoặc vendor đang dùng. Kiểm tra statement of applicability, scope và thời kỳ.
- **Đồng nhất luật, hợp đồng và policy:** nguồn có thẩm quyền, phạm vi và hậu quả khác nhau. Ghi từng nguồn riêng và xử lý xung đột qua owner phù hợp.
- **Đánh dấu not applicable vì chưa biết:** biến thiếu thông tin thành kết luận sai. Dùng `needs-review` và escalation.
- **Chỉ kiểm kê database chính:** bỏ sót log, backup, export, support tool, cache và vendor. Dùng data flow end-to-end.
- **Coi pseudonymization là anonymization:** vẫn có thể liên kết lại bằng thông tin phụ. Đánh giá khả năng tái nhận diện.
- **Hard-code thời hạn thông báo sự cố chung:** nghĩa vụ khác theo luật, hợp đồng, vai trò và loại sự cố. Legal/Privacy owner phải xác nhận trigger và clock.
- **Coi cloud region giải quyết mọi yêu cầu dữ liệu:** bỏ qua replication, support access, subprocessor và nơi xử lý. Kiểm tra data flow thực tế.
- **Coi policy là control đã hoạt động:** tài liệu không chứng minh cấu hình và quy trình production. Thu thập evidence và test.
- **Chỉ lưu screenshot không có nguồn:** khó xác minh thời điểm và phạm vi. Ghi metadata, source và cách lấy evidence.
- **Exception không có expiry:** rủi ro tạm thời trở thành vĩnh viễn. Đặt approver, owner, ngày hết hạn và exit criteria.
- **Không cập nhật register sau thay đổi:** yêu cầu và control dần lệch khỏi kiến trúc. Dùng trigger review và version history.
- **Tuyên bố “compliant” không có phạm vi:** gây hiểu nhầm cho quản lý và khách hàng. Báo cáo chính xác requirement đã đánh giá, giới hạn và gap.

Đối chiếu yêu cầu bảo mật, quyền riêng tư và nghĩa vụ áp dụng giúp nhóm hiểu rõ trách nhiệm của dịch vụ trước khi vận hành production. Khi mỗi nghĩa vụ có nguồn, phạm vi, người xác nhận, control, test và evidence; các gap được quản lý theo thẩm quyền; và thay đổi được rà soát lại, ORR có thể đưa ra quyết định triển khai dựa trên trạng thái thực tế thay vì một tuyên bố tuân thủ chung chung.
