# Checklist attack surface và complexity

## 1. Mục đích: giảm đường tấn công và độ phức tạp có rủi ro

Một hệ thống có thể được triển khai với nhiều công nghệ bảo mật nhưng vẫn có những đường truy cập không được bảo vệ: endpoint thử nghiệm còn mở, worker dùng role quản trị, object storage có URL công khai, dependency khởi chạy script đặc quyền, hoặc policy được diễn giải khác nhau giữa các service. Vấn đề thường không chỉ do thiếu một công cụ mà còn do **bề mặt tấn công quá rộng** và **số lượng trạng thái/đường tương tác quá khó kiểm soát**.

**Attack surface (bề mặt tấn công)** là tập hợp những điểm, giao diện, tài nguyên, hành vi và ranh giới mà một chủ thể có thể tác động để tới tài sản cần bảo vệ. Nó bao gồm không chỉ API public mà cả giao diện nội bộ, queue, file parser, mạng egress, khóa truy cập, công cụ vận hành, pipeline build, plugin và cả những capability đã cấp trước đó.

**Complexity (độ phức tạp)** là mức khó để hiểu, dự đoán, kiểm chứng và vận hành đúng các hành vi bảo mật của hệ thống: số thành phần, giao thức, đường đi phụ, chính sách, ngoại lệ, trạng thái phân tán, dependency, cấu hình và nhánh xử lý lỗi. Một phần phức tạp có thể là **thiết yếu** cho nghiệp vụ; phần khác là **phức tạp ngẫu nhiên** do nhiều đường cùng làm một việc nhưng có kiểm soát khác nhau.

Hai khái niệm liên quan nhưng không đồng nghĩa:

- Một hệ thống có ít endpoint vẫn có attack surface lớn nếu một endpoint có thể chạy lệnh tùy ý hoặc truy cập mọi tenant bằng credential rộng.
- Một hệ thống gồm nhiều service không tự nhiên kém an toàn; mỗi service có quyền hẹp, contract rõ và kiểm thử tốt có thể giảm blast radius.
- Một monolith nhỏ có thể dễ review hơn nhiều microservice nhưng nguy hiểm nếu mọi chức năng dùng chung DB account quản trị.
- Tăng một lớp defense-in-depth có thể làm kiến trúc phức tạp hơn nhưng vẫn **giảm rủi ro tổng thể**, nếu trách nhiệm của lớp mới rõ và không tạo đường bypass.
- Xóa bớt thành phần mà làm mất kiểm soát bắt buộc không phải là tối giản an toàn.

Chủ đề thuộc chương **Checklist secure design** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Bài vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Kiểm kê attack surface theo **asset, actor, entry point, trust boundary và đường tới side effect**, không chỉ theo danh sách port.
2. Nhận diện các interface không cần thiết, quyền quá rộng và đường truy cập phụ không chịu cùng cơ chế bảo vệ.
3. Đánh giá độ phức tạp liên quan tới **security policy, dependencies, trạng thái, cấu hình, rollout và recovery**.
4. Áp dụng checklist theo mức rủi ro, phân biệt **đã có bằng chứng / chưa xác minh / đã phát hiện vi phạm**.
5. Chọn biện pháp **loại bỏ, hạn chế, cô lập, chuẩn hóa hoặc bổ sung kiểm soát** mà không phá bất biến bảo mật.
6. Đưa ra quyết định có thể audit: owner, bằng chứng, rủi ro tồn dư, tiêu chí release và điều kiện review lại.
7. Viết negative tests để chứng minh một đường tấn công thực sự bị đóng, không chỉ bị ẩn khỏi giao diện.

### 1.2. Cách sử dụng checklist này

Đây không phải bảng chấm điểm thay thế threat modeling, penetration testing hay quy trình phê duyệt. Nên dùng nó tại **thiết kế ban đầu, thay đổi kiến trúc, review pull request có tác động bảo mật, trước rollout và khi decommission service**.

Với mỗi mục kiểm tra, ghi một trong bốn trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **PASS — verified** | Có bằng chứng trong scope/version đang xét | Lưu link bằng chứng và ngày đánh giá |
| **FAIL — confirmed** | Đã thấy vi phạm bất biến hoặc kiểm soát không hoạt động | Chặn phạm vi rủi ro, khắc phục và kiểm thử lại |
| **UNKNOWN — pending** | Chưa đủ dữ liệu để kết luận | Giao owner, nêu phép kiểm chứng và release gate nếu bắt buộc |
| **N/A — justified** | Thật sự không áp dụng với scope hiện tại | Ghi vì sao, điều kiện nào khiến nó áp dụng về sau |

**Không đánh dấu PASS chỉ vì “đã có kế hoạch sửa” hoặc “chưa xảy ra incident”.** Một `UNKNOWN` liên quan tới bất biến bắt buộc có thể phải **BLOCKED** trước production; không thể chuyển thành accepted risk không có thẩm quyền.

## 2. Điểm khởi đầu: tài sản, bất biến và phạm vi xem xét

Checklist attack surface chỉ có ý nghĩa nếu xác định hệ thống đang bảo vệ những gì và ai có thể tác động tới đó.

### 2.1. Bảng tài sản tối thiểu

| Nhóm | Cần ghi | Ví dụ |
| --- | --- | --- |
| Dữ liệu | Loại, phân loại, tenant/owner, nơi lưu và các bản sao | Thông tin khách hàng, hóa đơn, bản export, backup |
| Hành động | Đọc, cập nhật, duyệt, xuất, xóa, thay quyền | `invoice.export`, `member.grant_role` |
| Chủ thể | User, admin, partner, workload, CI, scheduler | `viewer`, `export-worker-sa` |
| Danh tính/secret | Token, session, cert, key, service account | API credential, DB role, signing key |
| Entry point | HTTP/RPC, webhook, message, file import, CLI, admin | Public API, consumer, batch job |
| Control plane | Nơi thay code, policy, IAM, routing, schema | Policy registry, CI/CD, cloud IAM |
| Tài nguyên | DB, bucket, cache, queue, index, logs, KMS | Private object storage, audit store |
| Thành phần ngoài | IdP, email provider, SDK, SaaS, registry | Identity service, notification service |

Mỗi mục nên có **owner, môi trường, đường truy cập thực, quyền liên quan và nguồn bằng chứng**. Một service không public vẫn có thể là attack path quan trọng khi bị gọi bởi workload đã bị chiếm quyền.

### 2.2. Viết các bất biến kiểm chứng được

Ví dụ ứng dụng SaaS nhiều tenant:

~~~text
INV-01: User tenant A không thể đọc/sửa/xuất object của tenant B.
INV-02: Không có protected action được thực thi nếu thiếu principal,
        quyền, policy hoặc thuộc tính đáng tin.
INV-03: Worker không thể dùng credential kỹ thuật để bypass quyền user.
INV-04: Secrets không bị trả ra API, ghi log hoặc truyền ngoài mục đích.
INV-05: Khi revoke quyền export, job chờ trong queue tuân thủ
        hợp đồng về thời điểm hiệu lực đã được phê duyệt.
INV-06: Artefact chỉ được deploy từ nguồn build được xác minh.
INV-07: Đường admin/rollback không tái mở quyền đã bị loại.
~~~

Không cần mọi sản phẩm đều có cùng bộ invariant; cần định nghĩa dựa trên tài sản, hợp đồng nghiệp vụ và mức nhạy cảm. **Một invariant cần có test hoặc phương án chứng minh** chứ không chỉ là khẩu hiệu.

### 2.3. Khoanh vùng phiên bản và môi trường

- **Code:** commit/build/artifact nào đang được review?
- **Runtime:** staging, production, một region hay toàn hệ thống?
- **Identity:** user/workload principals nào có quyền thực tế?
- **Network:** ingress, egress và đường internal thực tế nào tồn tại?
- **Data:** loại object, bản sao, tenant và độ nhạy cảm nào trong scope?
- **Operations:** admin, support, CI, backup, restore và rollback có nằm trong review không?
- **Change:** thay đổi có thêm capability, endpoint, dependency hay vùng mới không?

Nếu phạm vi chỉ là một API nhưng worker có thể tạo cùng side effect, kết luận cần ghi giới hạn: **“đường API đã review” không đồng nghĩa “toàn bộ hệ thống đã an toàn”**.

## 3. Lập bản đồ attack surface và trust boundary

### 3.1. Không chỉ liệt kê các endpoint

Nên biểu diễn attack surface như đồ thị:

~~~text
Caller / Untrusted input
          |
          v
Entry point / protocol
          |
          v
Identity + authorization boundary
          |
          v
Service / parser / queue / dependency
          |
          v
Protected data, secret or side effect
          |
          +----> Logs / backup / export / search replicas
~~~

Một attacker không cần đi qua endpoint bạn muốn họ đi qua; họ tìm **đường khác có kiểm soát yếu hơn**. Ví dụ đổi ID qua API không được nhưng có thể tải cùng object qua storage URL đã phát; hoặc gọi worker qua message queue mà không có object-level authorization.

### 3.2. Sơ đồ ứng dụng mẫu: InvoiceFlow

Để thực hành, giả sử hệ thống **InvoiceFlow** có Browser, API hóa đơn, chức năng export bất đồng bộ và storage dùng chung nhiều tenant.

~~~mermaid
flowchart LR
    U["Tenant user / external"]
    PARTNER["Partner webhook"]
    GW["API gateway / authenticated edge"]
    API["Invoice API / object PEP"]
    DB[("Tenant metadata DB")]
    Q[["Export queue / DLQ"]]
    WORKER["Export worker / execution PEP"]
    BUCKET[("Private export bucket")]
    ADMIN["Support admin tooling"]
    CI["CI/CD / release control"]
    LOG[("Audit/log pipeline")]
    U -->|"HTTP + object ID"| GW
    PARTNER -->|"Verified webhook"| GW
    GW --> API
    API --> DB
    API --> Q
    Q --> WORKER
    WORKER -->|"Scoped read"| DB
    WORKER -->|"Restricted write"| BUCKET
    ADMIN -->|"Approved privileged access"| API
    CI -.->|"Deploy/policy update"| API
    API --> LOG
    WORKER --> LOG
~~~

**Không coi các nhãn “authenticated”, “verified” và “private” trên sơ đồ là bằng chứng.** Chúng là mục tiêu kiểm soát. Review phải xác minh ingress, authorization ở PEP, quyền DB/bucket, tính toàn vẹn message và mọi đường admin.

### 3.3. Checklist sơ đồ và ranh giới tin cậy

- [ ] **AS-01** Đã vẽ tất cả external actor và loại dữ liệu chúng có thể gửi.
- [ ] **AS-02** Đã liệt kê ingress HTTP/RPC, webhook, queue, file import, cron và CLI.
- [ ] **AS-03** Đã đánh dấu trust boundary giữa external, workload, control plane và data plane.
- [ ] **AS-04** Đã xác định PEP thực thi quyền cho mỗi side effect nhạy cảm.
- [ ] **AS-05** Đã thể hiện cache, search, export, analytics, log và backup khi có bản sao dữ liệu.
- [ ] **AS-06** Đã ghi producer/consumer và nguồn xác thực cho mỗi message/event.
- [ ] **AS-07** Đã vẽ đường admin/support, emergency access và quyền deploy/rollback.
- [ ] **AS-08** Đã truy vết được ít nhất một đường ngoài API chính tới từng tài sản quan trọng.
- [ ] **AS-09** Đã phân biệt network isolation với user/object authorization.
- [ ] **AS-10** Đã đối chiếu sơ đồ với cấu hình deployment đang hoạt động.

**Bằng chứng:** route inventory, service discovery, network policy, IAM/DB grants, queue topology, runtime trace đã lọc và tests có dữ liệu giả.

### 3.4. Cách ưu tiên theo đường tấn công

Đối với mỗi luồng có tác động quan trọng, hỏi:

1. Nguồn input có thực sự đáng tin không?
2. Có thể giả mạo danh tính, action, resource ID hoặc tenant context không?
3. Đường này dẫn tới loại dữ liệu, quyền hoặc side effect nào?
4. Ai thực thi authorization và lấy thuộc tính từ đâu?
5. Nếu PEP bị bỏ qua hoặc dependency timeout, còn guardrail nào?
6. Có đường thứ hai với kiểm soát yếu hơn?
7. Cách kiểm tra toàn bộ đường từ đầu vào tới tài nguyên là gì?

**Đừng chỉ đếm số node.** Một node có quyền ghi mọi bucket và đổi IAM có blast radius lớn hơn nhiều node chỉ xử lý thông điệp không nhạy cảm với quyền hẹp.

## 4. Checklist entry points và network attack surface

### 4.1. API, protocol và service listener

- [ ] **AS-11** Mọi endpoint public có owner, mục đích, authentication/authorization contract và trạng thái hỗ trợ.
- [ ] **AS-12** Endpoint legacy, debug, test, health và admin không còn cần đã bị đóng ở runtime, không chỉ ẩn UI.
- [ ] **AS-13** Các phương thức HTTP/RPC và versions không dùng bị vô hiệu theo lộ trình tương thích.
- [ ] **AS-14** Internal RPC không tin mạng riêng là đủ; caller workload identity được xác minh.
- [ ] **AS-15** Gateway/proxy xóa untrusted identity headers trước khi thêm trusted context.
- [ ] **AS-16** Direct ingress tới service không thể bypass gateway hoặc service vẫn có PEP bắt buộc.
- [ ] **AS-17** Có rate/size/concurrency budgets tương xứng với endpoint và tenant.
- [ ] **AS-18** Request parsing chặn input không hợp lệ, body quá lớn, nesting sâu và method ngoài contract.
- [ ] **AS-19** CORS, CSRF, cookie/session và redirect được đánh giá đúng kiến trúc browser/BFF.
- [ ] **AS-20** Public documentation/metadata endpoint không tự công bố secret, internal URLs hoặc dữ liệu tenant.

### 4.2. Egress, webhook và outbound fetch

- [ ] **AS-21** Service không cần internet outbound có egress hạn chế hoặc deny theo nguyên tắc thích hợp.
- [ ] **AS-22** Nếu user cung cấp URL, có chính sách scheme/host/redirect/DNS và hạn chế truy cập nội bộ chống SSRF.
- [ ] **AS-23** Webhook inbound xác minh authenticity, freshness/replay và action theo đúng nguồn.
- [ ] **AS-24** Webhook outbound chỉ gửi payload tối thiểu và dùng credential/endpoint scope hẹp.
- [ ] **AS-25** SDK/telemetry tự gửi dữ liệu ra ngoài được kiểm kê và phê duyệt theo mục đích.
- [ ] **AS-26** Worker/parser chạy với network permission phù hợp; không có đường đọc metadata endpoints hoặc secret store ngoài phạm vi.
- [ ] **AS-27** Network policy mới có negative test: kết nối bị cấm thực sự không đi được.

### 4.3. Cách chứng minh đã đóng một entry point

Ví dụ nhóm bỏ endpoint `/internal/export-v1`. Việc xóa route khỏi gateway chưa đủ nếu:

- Service vẫn lắng nghe cổng khác hoặc một ingress cũ.
- Queue consumer gọi cùng handler mà không kiểm tra.
- Một deployment cũ vẫn được autoscaler/rollback khởi động.
- Service principal vẫn có quyền ghi bucket trực tiếp.

Một báo cáo đóng bề mặt tấn công phải có **kiểm thử từ những nguồn có khả năng gọi thực tế**, cấu hình service/ingress đã cập nhật, kiểm tra side effect và bằng chứng quyền dư đã thu hồi.

## 5. Checklist identity, authorization và privileged pathways

### 5.1. Danh tính và phiên

- [ ] **AS-28** Mọi workload có định danh phân biệt được; không dùng một credential chung cho các service có nhiệm vụ khác nhau nếu có thể tách.
- [ ] **AS-29** Token/session được xác minh issuer, audience, expiry và thuộc tính có liên quan, không chỉ chữ ký.
- [ ] **AS-30** Không chấp nhận principal/tenant/role do client tự khai làm bằng chứng quyền.
- [ ] **AS-31** Các token/credential không còn cần có phương án revoke/rotate với bằng chứng ở bên nhận.
- [ ] **AS-32** Khi service đổi tên/tách/gộp, grants của identity cũ được rà soát và thu hồi.
- [ ] **AS-33** Session đang sống và token cũ được xử lý theo hợp đồng revocation, không giả định tự vô hiệu tức thì.

### 5.2. Quyền theo action/object và các đường đi phụ

- [ ] **AS-34** Authorization kiểm tra subject–action–object–context, không chỉ đăng nhập.
- [ ] **AS-35** Query, list/search, count, export, attachment và nested API đều có object/tenant scope đúng.
- [ ] **AS-36** API mutation từ chối field không được phép sửa; không mass-assign `tenantId`, `ownerId`, `isAdmin`.
- [ ] **AS-37** Quyền đọc không tự suy ra quyền update/delete/approve/export.
- [ ] **AS-38** Worker xác thực producer và reauthorize job tại execution khi contract yêu cầu.
- [ ] **AS-39** Cache allow không dùng chung sai scope; xử lý policy/entitlement/resource revision thích hợp.
- [ ] **AS-40** DB roles, RLS, object storage IAM và signed URLs bảo vệ đường bypass tới dữ liệu.
- [ ] **AS-41** Admin/break-glass có mục đích, ticket, scope, TTL, approval và audit tương xứng.
- [ ] **AS-42** Không tồn tại đường `if (isAdmin) allowAll` không có scope/kiểm soát bù trừ.

### 5.3. Least privilege ở service và hạ tầng

- [ ] **AS-43** Mỗi service account chỉ có action/resource/condition cần cho công việc.
- [ ] **AS-44** Role read-only không được kèm quyền thay policy, IAM, KMS hoặc secrets không liên quan.
- [ ] **AS-45** CI builder, deployer và runtime tách identity, nhiệm vụ và quyền truy cập production.
- [ ] **AS-46** DB migration/batch admin dùng danh tính riêng, giới hạn thời hạn và audit; không nằm trong runtime role thường trực.
- [ ] **AS-47** Container không chạy root/capability mạnh khi không cần, có isolation và resource limits phù hợp.
- [ ] **AS-48** Resource-based policies, role inheritance và cross-account access được xem như phần của **effective privileges**.
- [ ] **AS-49** Những quyền hiếm dùng, feature flag tắt hoặc cron lâu ngày vẫn được rà soát vì có thể kích hoạt trở lại.
- [ ] **AS-50** Có negative tests chứng minh principal không thể thực hiện action ngoài phạm vi ngay tại DB/queue/bucket/KMS.

**Nguyên tắc:** một service được phép kết nối tới DB không có nghĩa được đọc mọi bảng hoặc mọi tenant. mTLS xác minh kết nối/workload; nó **không thay thế authorization nghiệp vụ theo object**.

## 6. Checklist dữ liệu, storage, parser và đường xuất

### 6.1. Luồng dữ liệu nhạy cảm

- [ ] **AS-51** Đã kiểm kê nơi thu thập, lưu, đọc, xuất, sao lưu và xóa dữ liệu nhạy cảm.
- [ ] **AS-52** Trường dữ liệu được thu thập/phát ra ngoài có mục đích hợp lệ và theo nguyên tắc tối thiểu.
- [ ] **AS-53** DB/cache/search/analytics không tạo đường đọc tenant yếu hơn API chính.
- [ ] **AS-54** Tệp export có quyền riêng, retention, audit và kiểm soát download sau khi tạo.
- [ ] **AS-55** Pre-signed URL/capability có object, method, TTL và điều kiện hiệu lực đủ hẹp.
- [ ] **AS-56** Backup/restore có IAM, encryption, key lifecycle và cách đối chiếu quyền/xóa dữ liệu.
- [ ] **AS-57** Log/traces/metrics không chứa secrets, raw token, URL capability hoặc PII không cần.
- [ ] **AS-58** Khóa giải mã và quyền dùng KMS không cấp rộng hơn nhu cầu thực tế.

### 6.2. Tệp, parser và untrusted data

- [ ] **AS-59** Upload/input file bị coi là không đáng tin kể cả user đã đăng nhập.
- [ ] **AS-60** File staging/quarantine không có đường public download trước khi qua các kiểm soát cần thiết.
- [ ] **AS-61** Parser có giới hạn kích thước, độ sâu, CPU/RAM/time và định dạng được phép.
- [ ] **AS-62** Các ngữ cảnh SQL/shell/HTML/CSV/URL dùng biện pháp parameterization/encoding/validation tương ứng.
- [ ] **AS-63** Các upload event, queue message và webhook không được tin chỉ vì có schema đúng.
- [ ] **AS-64** Khi scanner hoặc parser lỗi, không tự publish hoặc tiếp tục xử lý side effect nhạy cảm.
- [ ] **AS-65** Cấu hình import URL không cho gọi tài nguyên nội bộ hoặc chuyển hướng vượt allowlist.

### 6.3. Đóng đường đọc dữ liệu dư

Ví dụ một endpoint export không còn dùng đã bị xóa. Vẫn cần hỏi:

- File export cũ ở bucket có thể truy cập trực tiếp không?
- Chính sách retention có tự xóa bản export và URL đã phát đúng hạn không?
- Analytics/search có giữ dữ liệu không còn dùng không?
- Service account cũ vẫn có `GetObject`, `ListBucket` hoặc KMS decrypt không?
- Backup có thể restore dữ liệu/quyền về trạng thái trước khi thu hồi không?

**Giảm attack surface là giảm khả năng tác động thật**, không chỉ loại bỏ một dòng code hoặc một nút menu.

## 7. Checklist dependency, build, deployment và control plane

Attack surface của một dịch vụ bắt đầu **trước khi container được chạy**: mã dependency có thể thực thi install hook trong CI, build plugin có thể đọc secrets, artifact có thể tải thêm mã, và deployment controller có thể thay đổi policy production. Những đường này thường không xuất hiện trên sơ đồ API.

### 7.1. Dependency trực tiếp, bắc cầu và plugin

- [ ] **AS-66** Có inventory chính xác dependency runtime, build, test, plugin và native binary theo artifact.
- [ ] **AS-67** Các package không còn được dùng đã được gỡ hoặc cô lập; không giữ “đề phòng tương lai”.
- [ ] **AS-68** Có cơ chế pin/lock resolved versions/digest phù hợp, không kéo mã từ nguồn động ngoài phê duyệt.
- [ ] **AS-69** Dependency bắc cầu và đường thay thế version được đánh giá khi nâng/gỡ package trực tiếp.
- [ ] **AS-70** Scripts chạy lúc cài đặt/build có quyền đọc secret và network egress được giới hạn.
- [ ] **AS-71** SBOM/SCA được kết hợp với scope, reachability và quyền; không coi số advisory là mức rủi ro tổng thể.
- [ ] **AS-72** Registry, mirrors và nguồn artifact có provenance/trust controls phù hợp.
- [ ] **AS-73** Runtime không tự tải executable/plugin mới theo cấu hình user không được kiểm soát.
- [ ] **AS-74** Khi package bị phát hiện không đáng tin, có kế hoạch thay thế, cô lập và rebuild artifact.

Một `devDependency` không nằm trong runtime vẫn có thể thực thi **trong CI** và đọc source/secrets nếu job cho phép. Ngược lại, một CVE trên package không reachable ở deployment liên quan cần triage theo ngữ cảnh, không tự động khẳng định đã khai thác được.

### 7.2. CI/CD và quyền quản trị

- [ ] **AS-75** Build, ký artifact, phê duyệt và deploy có ranh giới quyền rõ; không cùng một credential admin thường trực.
- [ ] **AS-76** Có test/ngăn artifact sai digest, provenance hoặc môi trường phát hành không hợp lệ.
- [ ] **AS-77** Quyền thay policy/role/secret/DB schema không được cấp cho web runtime hoặc tài khoản CI phổ thông.
- [ ] **AS-78** Các feature flags có thể làm mất kiểm soát được quản trị và audit như thay đổi bảo mật.
- [ ] **AS-79** Rollback không triển khai lại bản chứa lỗ hổng đã chặn hoặc dùng credential/role đã thu hồi.
- [ ] **AS-80** Environment staging/test không được mặc nhiên nhận production secrets và dữ liệu khách hàng.
- [ ] **AS-81** Các workflow support, break-glass và migration có chủ thể riêng, phê duyệt, thời hạn và nhật ký.
- [ ] **AS-82** Quyền quản lý backup/restore và key rotation được phân quyền tương xứng mức tác động.
- [ ] **AS-83** Có drift detection và owner khi quyền/bề mặt thực tế khác IaC/kiến trúc đã duyệt.

### 7.3. Bài kiểm chứng supply chain

Với một SDK thông báo mới, hãy hỏi:

1. SDK chạy ở build, runtime hay cả hai? Mã nào thực sự nằm trong artifact?
2. Nó có quyền truy cập filesystem, variables, secret manager hoặc mạng ra ngoài không?
3. Có thể thay API bằng adapter hẹp để giảm dependency hoặc quyền không?
4. Cách phát hiện dependency bắc cầu mới, install script hoặc cập nhật bất thường?
5. Nếu SDK lỗi hoặc bị gỡ, hành vi ứng dụng có fail-safe và khả năng rollback không?

**Không tự viết lại toàn bộ dependency để “an toàn hơn”** nếu mã tự viết làm tăng độ phức tạp và lỗi mới. Quyết định phải so sánh phạm vi chức năng, nguồn tin cậy, quyền, khả năng kiểm chứng và chi phí bảo trì.

## 8. Complexity trong secure design: đo cái khó bảo vệ

Không có một con số duy nhất mô tả mọi dạng complexity. Số dòng code, số container, số microservice hoặc số endpoint là **proxy thô**. Cần quan sát phần phức tạp ảnh hưởng tới việc **thực thi và kiểm chứng bất biến an ninh**.

### 8.1. Các chiều phức tạp cần phân biệt

| Chiều | Câu hỏi | Dấu hiệu rủi ro |
| --- | --- | --- |
| **Interface complexity** | Một tài sản có bao nhiêu cách truy cập? | Nhiều endpoints/consumer cùng đọc object với PEP khác nhau |
| **Policy complexity** | Ai quyết định quyền và quy tắc nào áp dụng? | Role checks rải rác, deny/allow precedence khó hiểu |
| **Privilege complexity** | Có bao nhiêu nguồn cấp quyền và kế thừa? | Group/role/resource policies chồng chéo |
| **State complexity** | Bao nhiêu trạng thái của object/job/session? | Hành vi sau revoke/timeout/retry không rõ |
| **Distribution complexity** | Bao nhiêu bản policy/cache/region có thể lệch? | Node stale vẫn nhận action nhạy cảm |
| **Dependency complexity** | Có bao nhiêu library/plugin/mã ngoài và scope chạy? | Build hooks và transitive dependency khó kiểm kê |
| **Configuration complexity** | Có bao nhiêu biến có thể mở rộng quyền? | Security flags có nhiều combination chưa test |
| **Operations complexity** | Ai có quyền sửa, rollback, phục hồi hoặc bypass? | Support paths không owner, chạy tay script admin |
| **Data-flow complexity** | Dữ liệu có bao nhiêu bản sao và nơi xuất? | Log/search/export/backups khác policy |
| **Failure-path complexity** | Có bao nhiêu fallback và retry có side effect? | Catch-all `allow`, retry theo quyền cũ |

**Mục tiêu không phải xóa hết mọi phức tạp**, mà là loại phần phức tạp không mang lại giá trị, thu hẹp hậu quả khi sai và tạo các hợp đồng có thể kiểm chứng.

### 8.2. Phức tạp thiết yếu và ngẫu nhiên

Ví dụ yêu cầu “xuất file bất đồng bộ có thể hủy sau khi revoke” tạo ra trạng thái job và nhiều điểm kiểm tra. Đây có thể là **phức tạp thiết yếu** để đáp ứng yêu cầu.

Ngược lại, ba service có ba cách riêng để hiểu `isAdmin`, ba định dạng token khác nhau và ba nhánh fallback `allow` thường là **phức tạp ngẫu nhiên**. Có thể chuẩn hóa contract và thư viện/PEP chung, nhưng vẫn cần bảo vệ đường truy cập trực tiếp tới tài nguyên.

Một cách đánh giá:

~~~text
Essential complexity:
  Required by explicit product/security invariant
  Has clear ownership and verifiable contract

Accidental complexity:
  Duplicate or historical behavior without current purpose
  Creates alternative access paths or policy interpretations
  Hard to test, reason about, patch or decommission
~~~

### 8.3. Khi “đơn giản hóa” làm hệ thống nguy hiểm hơn

- Gộp service và dùng một role hợp tất cả permissions → giảm số container nhưng tăng blast radius.
- Bỏ PDP và tin role trong JWT 24 giờ → giảm latency nhưng tạo cửa sổ revocation không đáp ứng hợp đồng.
- Gộp log pipeline vào app DB → giảm component nhưng mở quyền đọc dữ liệu nhạy cảm cho operator phổ thông.
- Bỏ staging/quarantine → giảm pipeline nhưng cho phép tải file chưa kiểm tra.
- Dùng một catch-all handler `try/catch` trả default data → ít nhánh code nhìn thấy nhưng tăng side effect khi lỗi.

**Đơn giản hóa an toàn** phải giữ bất biến và giảm đường sai có thể xảy ra, không chỉ giảm số ô trên sơ đồ.

## 9. Checklist complexity của interface, state và policy

### 9.1. Interface và điều hướng tới tài sản

- [ ] **CX-01** Mỗi action nhạy cảm có danh sách tất cả API, RPC, job, CLI và data-access paths.
- [ ] **CX-02** Không có nhiều cách cùng thực hiện một action nhưng áp policy khác nhau mà thiếu lý do.
- [ ] **CX-03** Các endpoint legacy có owner và kế hoạch đóng; không giữ hai version quyền khác nhau vô hạn.
- [ ] **CX-04** Interface nhận input có schema/contract/version rõ và giới hạn trường, kích thước, hành vi.
- [ ] **CX-05** Các API list/search/export không dùng logic quyền yếu hơn API đọc một object.
- [ ] **CX-06** Luồng admin/debug không âm thầm bypass PEP hoặc lưu đồ audit.
- [ ] **CX-07** Các interface bị loại bỏ có negative test từ nguồn caller thực tế.

### 9.2. Trạng thái, retry và concurrency

- [ ] **CX-08** Mọi object/job nhạy cảm có state machine hoặc danh sách trạng thái hợp lệ.
- [ ] **CX-09** Các transition quan trọng có precondition, authorization, owner và audit.
- [ ] **CX-10** Không có trạng thái mơ hồ khi scan/policy/DB/queue timeout hoặc hỏng một phần.
- [ ] **CX-11** Retry, replay và DLQ được thiết kế idempotent hoặc có containment đối với side effect.
- [ ] **CX-12** Quyền/thuộc tính được kiểm tra lại nếu có thể đổi giữa check và use (TOCTOU).
- [ ] **CX-13** Cache, token, session và signed URL có contract thời hạn/thu hồi rõ.
- [ ] **CX-14** Các bước rollback dữ liệu không mở lại object/ACL/quyền bị thu hồi.
- [ ] **CX-15** Đã kiểm tra trạng thái “đang xử lý”, “đã hủy”, “retry” không vẫn có quyền ghi dữ liệu.

### 9.3. Policy và ngoại lệ

- [ ] **CX-16** Tên action/resource/tenant scope được định nghĩa và version hóa rõ ràng.
- [ ] **CX-17** Policy không phụ thuộc role string hoặc client header không đáng tin.
- [ ] **CX-18** Quy tắc allow/deny, default và error được mô tả cùng source of truth.
- [ ] **CX-19** Không có nhiều phiên bản evaluator không tương thích đang xử lý cùng action quan trọng.
- [ ] **CX-20** Mọi policy exception có mục đích, owner, scope, expiry và cơ chế audit.
- [ ] **CX-21** Unknown action/role/resource/state không tự cho phép.
- [ ] **CX-22** Các quyền admin/break-glass được phân tách và không làm default allow lan sang tenant khác.
- [ ] **CX-23** Chính sách mới có migration path và test bảo đảm bản cũ không tạo đường yếu.

### 9.4. Configuration và feature flags

- [ ] **CX-24** Các cấu hình có thể tắt TLS/authn/authz/audit/tenant scope được liệt kê và bảo vệ.
- [ ] **CX-25** Production dùng safe defaults; thiếu config không làm mất lớp kiểm soát.
- [ ] **CX-26** Không cần phối hợp quá nhiều flags thủ công để giữ một invariant.
- [ ] **CX-27** Config của các môi trường/region có schema validation và drift detection.
- [ ] **CX-28** Quyền thay config/policy/security flag không rộng như quyền thay UI text.
- [ ] **CX-29** Ma trận trạng thái feature flags có security tests cho các tổ hợp rủi ro cao.

### 9.5. Operational complexity

- [ ] **CX-30** Có owner cho từng policy, interface, workload identity và điểm tài nguyên nhạy cảm.
- [ ] **CX-31** Một incident có thể truy vết subject, action, object scope, policy revision và PEP.
- [ ] **CX-32** On-call có runbook chặn đường nhạy cảm mà không cần cấp role admin rộng.
- [ ] **CX-33** Release/rollback có gates bảo mật và cách containment khi không thể quay lại.
- [ ] **CX-34** Có quy trình decommission để xử lý route, worker, cron, secret, IAM và URL còn sống.
- [ ] **CX-35** Kiểm tra không có thay đổi quyền vô tình do thao tác vận hành hiếm dùng.

Các mục này nên đi kèm **bằng chứng cụ thể**, ví dụ test invalid transition, policy diff, IAM simulation và thử action thực trên tài nguyên giả.

## 10. Đo complexity có ngữ cảnh, không chấm điểm giả chính xác

Các phép đo dưới đây là **chỉ báo hỗ trợ so sánh trước/sau một thay đổi**, không phải thang điểm bảo mật phổ quát. Không cộng tùy tiện mọi chỉ số khác đơn vị để tạo một con số “độ an toàn 87/100”.

### 10.1. Bảng chỉ báo thiết thực

| Chỉ báo | Diễn giải | Giới hạn |
| --- | --- | --- |
| Số **protected action** có nhiều entry paths | Thể hiện số nơi cần complete mediation | Hai đường khác nhau có thể chia PEP đúng |
| Số principal có quyền nhạy cảm | Theo dõi blast radius và quyền dư | Quyền hẹp có thể an toàn dù nhiều principal |
| Số cross-boundary flows | Chỗ phải xác minh nguồn tin cậy và dữ liệu | Số lượng không nói lên trọng số tác động |
| Số authz policy sources/evaluators | Nguy cơ policy drift và hợp đồng không nhất quán | Mỗi domain có thể cần policy riêng |
| Số exception quá hạn | Dấu hiệu security debt tồn đọng | Một ngoại lệ có thể nghiêm trọng hơn nhiều cái nhỏ |
| Tỷ lệ entry paths có negative tests | Mức độ coverage theo đường tới tài nguyên | Coverage không chứng minh test có chất lượng |
| Số trạng thái job không có transition test | Điểm mù retry/cancel/timeout | Không phải trạng thái nào cũng nhạy cảm |
| Số dependency chạy trong CI có network/secrets | Attack surface từ supply chain | Cần xét privilege và provenance |
| Số regions với policy stale vượt contract | Kiểm tra revocation/propagation | Phải có cách xác định active version |
| Số secrets/roles còn sống sau decommission | Kiểm tra quyền tồn dư | Token/capability có thể tồn tại ngoài inventory |

### 10.2. Tỷ lệ đường truy cập được kiểm chứng

Một thước đo cục bộ:

\[
\text{Coverage}_{\text{critical paths}} =
\frac{\text{số đường nhạy cảm có negative test và bằng chứng}}
{\text{tổng số đường nhạy cảm đã kiểm kê}}
\]

Thước đo chỉ hữu ích nếu mẫu số được inventory tốt. **100% coverage trên danh sách thiếu worker hoặc storage không có nghĩa an toàn.** Không dùng kết quả này làm bằng chứng “không có lỗ hổng” trên toàn bộ ứng dụng.

### 10.3. Trọng số rủi ro thay vì số lượng thuần túy

Ví dụ 10 endpoint đọc thông tin công khai không tương đương một endpoint admin có quyền thay IAM. Khi review một đường, xét:

- **Impact:** bí mật, toàn vẹn, khả dụng và phạm vi tenant.
- **Reachability/exposure:** external, partner, internal, privileged.
- **Authority:** quyền thực của workload khi đường bị lạm dụng.
- **Exploit conditions:** có thể điều khiển input, cần những quyền ban đầu nào.
- **Guardrails:** lớp chặn khác có hiệu lực và được chứng minh hay không.
- **Detection/recovery:** có audit, containment và thời gian xử lý phù hợp không.
- **Uncertainty:** điểm chưa biết có khiến kết luận thay đổi không.

Không khẳng định một risk score chính xác từ các giả định chưa có bằng chứng. **Tập trung vào đường tác động cụ thể** và những bất biến có nguy cơ bị vi phạm.

### 10.4. Ví dụ so sánh trước/sau

| Chỉ báo | Trước refactor (giả định) | Sau refactor mục tiêu | Điều phải chứng minh |
| --- | ---: | ---: | --- |
| Đường export vào cùng bucket | 4 | 1 | Route/queue/admin cũ không còn ghi |
| Workload identity có `bucket.put` | 5 | 1 | Effective IAM, không còn resource-policy allow khác |
| Policy checks độc lập cho export | 3 | 1 contract thống nhất | API/worker cùng action semantics |
| Exception authz không expiry | 6 | 0 | Đã đóng hoặc có policy chuyển tiếp được duyệt |
| Đường nhạy cảm có negative tests | 3/8 | 8/8 | Mỗi test xác minh side effect |
| Các region có policy epoch cũ | 2 | 0 sau cutover | Active version + fault injection |

Các số chỉ để minh họa **cách đặt mục tiêu đo**, không phải số liệu thực của hệ thống nào. Nếu một chỉ báo giảm nhưng xuất hiện quyền tổng quát mới hoặc fail-open path, đó không phải cải thiện an toàn.

## 11. Độ phức tạp do failure modes, fallback và policy drift

### 11.1. Checklist secure failure

- [ ] **CX-36** Mọi dependency ảnh hưởng tới authorization có timeout, retry và quyết định an toàn được định nghĩa.
- [ ] **CX-37** PDP/PIP không sẵn không mặc định `ALLOW` cho protected action.
- [ ] **CX-38** Cache miss, token invalid, policy unknown hoặc schema mismatch không dùng quyền “guest admin”.
- [ ] **CX-39** Tác vụ đã `DENY` không tạo protected side effect trước khi trả lỗi.
- [ ] **CX-40** Job bị replay hoặc cancel không phát hành bản export/notification trái quyền.
- [ ] **CX-41** Khi DB/storage lỗi sau thao tác một phần, có reconcile/cleanup và trạng thái không tiết lộ.
- [ ] **CX-42** Khi policy rollout không đồng đều, node cũ không còn đường vi phạm bất biến bắt buộc.
- [ ] **CX-43** Alert và runbook phân biệt lỗi availability với allow trái quyền (có thể trả HTTP 200).

### 11.2. State machine mẫu cho export

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Queued: authorized enqueue
    Requested --> Rejected: invalid permission/scope
    Queued --> Validating: worker execution starts
    Queued --> Cancelled: revoked / user cancel
    Validating --> Running: explicit current allow
    Validating --> Deferred: PDP unavailable
    Validating --> Cancelled: revoked / denied
    Running --> Published: authorized finish + private write
    Running --> Cancelled: protected cancel/checkpoint
    Running --> Failed: bounded error, cleanup
    Deferred --> Validating: controlled retry
    Rejected --> [*]
    Cancelled --> [*]
    Published --> [*]
    Failed --> [*]
~~~

Nếu sản phẩm yêu cầu revoke **trong lúc job chạy**, từ `Running` đến `Published` phải có kiểm tra quyền hoặc lease/checkpoint đủ mạnh theo contract. Sơ đồ chỉ định nghĩa điều kiện; việc chứng minh phụ thuộc implementation, mô hình nhất quán và test.

### 11.3. Bảng fallback nên thiết kế trước

| Dependency lỗi | Fallback nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| PDP timeout | Allow để giảm 5xx | Tạm hoãn/deny action nhạy cảm; retry có giới hạn |
| Membership service lỗi | Sử dụng role từ header | Không tin input; hạn tính năng |
| Scanner down | Publish file thẳng | Giữ quarantine, backpressure |
| DB RLS context thiếu | Dùng tenant mặc định có dữ liệu | Deny; điều tra session context |
| Policy registry mất liên lạc | Load bất kỳ bundle cũ | Dùng bundle còn hiệu lực trong lease hoặc chặn |
| Export worker crash | Retry message không reauthorize | Reauthorize + idempotency |
| Audit sink down | Ghi raw payload ra debug log công khai | Dùng buffer/giới hạn theo audit contract |
| KMS không sẵn | Lưu plaintext hoặc public link | Không giải mã/tạo artifact nếu không bảo đảm |

**Đường lỗi là một phần của attack surface.** Một code path chỉ chạy khi hệ thống quá tải vẫn phải có owner, chính sách và test.

### 11.4. Complexity của chính sách ở nhiều service

Nếu API hiểu `invoice.export` là quyền exporter, worker hiểu là quyền reader, còn object storage chỉ kiểm tra workload role, **cùng một hành động có ba ý nghĩa khác nhau**. Để giảm rủi ro:

1. Chuẩn hóa từ vựng action/resource/context và schema version.
2. Kiểm tra source of truth cho membership và object attributes.
3. Định nghĩa quyết định ở điểm nào và lúc nào còn hiệu lực.
4. Tạo contract tests cho API ↔ worker ↔ PDP.
5. Gắn policy digest/epoch vào audit và triển khai.
6. Chặn unknown action hoặc policy incompatible.
7. Test node stale, cache stale và rollback để phát hiện đường yếu.

Không bắt buộc dùng một PDP duy nhất toàn tổ chức. Các domain có thể giữ policy riêng nếu ranh giới và ngữ nghĩa được định nghĩa rõ. **Giảm complexity là giảm bất định và khác biệt không cần thiết**, không phải tập trung mọi quyết định vào một điểm lỗi mới.

## 12. Chọn biện pháp giảm bề mặt tấn công và complexity

Sau khi phát hiện một attack path, không phải lựa chọn duy nhất là “thêm firewall”. Có thể **loại bỏ chức năng**, **thu hẹp khả năng**, **cô lập thành phần**, **chuẩn hóa cơ chế**, **thay đổi kiến trúc** hoặc **bổ sung kiểm soát và bằng chứng**. Chọn theo tài sản, yêu cầu nghiệp vụ và khả năng kiểm chứng.

### 12.1. Năm hướng xử lý

| Hướng | Khi thích hợp | Ví dụ | Bằng chứng hoàn tất |
| --- | --- | --- | --- |
| **Eliminate** — loại bỏ | Không còn mục đích nghiệp vụ | Xóa export v1 và consumer cũ | Route, queue, principal và grant cũ không còn cho side effect |
| **Restrict** — thu hẹp | Chức năng vẫn cần nhưng quyền quá rộng | Chỉ cho worker ghi prefix export | Deny khi ghi bucket/prefix khác, allowed path vẫn chạy |
| **Isolate** — cô lập | Có parser/SDK/untrusted input phải chạy | Scanner trong sandbox quyền thấp | Không đọc secrets/metadata network, resource limits hoạt động |
| **Consolidate** — chuẩn hóa | Nhiều cơ chế tạo cùng quyền khác nhau | Dùng cùng action contract và policy SDK được xác minh | Contract tests API/worker/DB/storage |
| **Control & monitor** — kiểm soát | Phức tạp thiết yếu chưa thể loại | Online check cho job dài, audit/checkpoint | Fault-injection và release gates đạt |

Các phương án có thể kết hợp. Ví dụ khi bỏ endpoint export v1, phải vừa **eliminate route**, vừa **revoke IAM của consumer cũ**, vừa **restrict bucket** vì capability có thể còn tồn tại.

### 12.2. Quy tắc ưu tiên xử lý

Ưu tiên thường bắt đầu từ:

1. **Chặn vi phạm bất biến đang xảy ra hoặc có đường thực thi rõ ràng**, theo quy trình ứng cứu nếu cần.
2. **Loại bỏ đường không còn mục đích**, đặc biệt đường đặc quyền hoặc input không tin cậy.
3. **Giới hạn quyền ở nơi thực thi side effect** để giảm blast radius.
4. **Giảm trùng lặp policy và ngoại lệ** bằng contract có version.
5. **Giảm trạng thái phức tạp** bằng state machine, idempotency và safe defaults.
6. **Nâng mức quan sát và negative-test coverage** để phát hiện cấu hình sai/đường tái xuất hiện.
7. **Đánh giá refactor cấu trúc** nếu các kiểm soát ngắn hạn không thể duy trì hoặc kiểm chứng.

Thứ tự có thể đổi theo bối cảnh. Nếu một parser không đáng tin đang chạy với secret production, cô lập hoặc hạn quyền có thể quan trọng hơn một cleanup endpoint ít rủi ro.

### 12.3. Tránh “consolidate” thành điểm thất bại chung

Tập trung policy về một interface có thể giảm drift nhưng cũng tạo dependency quan trọng. Cần thiết kế timeout, availability, cache freshness, phân vùng mạng, authn của caller và anti-rollback. **Không tập trung mọi quyền vào một service account mạnh chỉ vì việc quản lý đơn giản hơn.**

### 12.4. Tránh “remove” làm thay đổi dữ liệu trái phép

Khi loại một queue/worker hoặc chức năng legacy:

- Kiểm kê jobs tồn, retry và DLQ, không xóa mù.
- Xác định artifact/URL còn hợp lệ và quyền đã cấp.
- Kiểm tra các consumer chưa được tài liệu hóa và cron hiếm chạy.
- Lập kế hoạch backward compatibility hoặc giai đoạn chuyển tiếp có owner/expiry.
- Xác minh old identity bị chặn tại DB, storage và message broker.
- Không rollback phiên bản có lỗ hổng đã được loại chỉ để giữ SLA.

**Decommission hoàn thành khi khả năng thực thi trái phép bị xóa hoặc chặn**, không chỉ khi một Deployment biến mất khỏi dashboard.

## 13. Case study: giảm attack surface của InvoiceFlow

### 13.1. Thiết kế trước thay đổi

InvoiceFlow phục vụ nhiều tenant; sau các lần thêm tính năng, hiện có:

~~~text
Browser --> Gateway --> Invoice API --> Shared DB
                      |        |
                      |        +--> Export v1 --> Shared Bucket
                      |        |
                      |        +--> Export v2 --> New Queue --> Worker
                      |                                          |
                      +--------------------------------------- Shared DB

Support CLI --> Shared DB
Batch Cron  --> Old Queue --> Legacy Worker --> Shared Bucket
~~~

Giả định quan sát từ một cuộc review **học thuật**:

- `Export v1` có một handler cũ nhưng không rõ quyền action/object.
- `Export v2` có API PEP nhưng worker chỉ tin `authorized=true` trong queue.
- Worker và Support CLI dùng chung DB role đọc toàn bảng.
- Bucket có resource-based policy cho phép principal legacy đọc/ghi.
- Có ba cơ chế kiểm tra role khác nhau: gateway claim, API role và worker flag.
- Không có danh sách đầy đủ cron, retry, signed URL và trạng thái policy khi revoke.

### 13.2. Tạo bảng attack-path inventory

| ID | Đường tới tài sản | Ranh giới | Kiểm soát hiện thấy | Trạng thái |
| --- | --- | --- | --- | --- |
| P01 | Browser → Invoice API → DB | External → app → DB | Gateway authn, query chưa xác minh tenant | UNKNOWN |
| P02 | Browser → Export v1 → bucket | External → legacy → storage | Kiểm tra quyền chưa có bằng chứng | UNKNOWN, cần gate |
| P03 | Browser → Export v2 → queue → worker → bucket | External → async | PEP ở API, worker tin flag cũ | FAIL nếu contract yêu cầu reauthorize |
| P04 | Support CLI → DB | Admin → data plane | Role rộng, scope/audit chưa rõ | UNKNOWN |
| P05 | Cron → old queue → legacy worker → bucket | Internal scheduler → data | Tác vụ cũ còn có grants | UNKNOWN |
| P06 | Client → signed URL → bucket | Capability → storage | TTL/object scope chưa kiểm chứng | UNKNOWN |

Mỗi trạng thái trên là **minh họa theo thông tin giả định**. Trong review thật, cần xác minh source, deployment, DB role, IAM và hành vi side effect rồi mới xếp PASS/FAIL. Một `UNKNOWN` trên đường export nhạy cảm có thể cần chặn release nếu chưa có bù trừ đáng tin.

### 13.3. Đề xuất kiến trúc mục tiêu

~~~mermaid
flowchart LR
    U["Tenant user"]
    GW["Gateway / authn"]
    API["Invoice API / object PEP"]
    PDP["Trusted Policy/Entitlement PDP"]
    DB[("Tenant-scoped DB")]
    Q[["Authorized export jobs queue"]]
    W["Export worker / execution PEP"]
    BUCKET[("Private export bucket")]
    AUDIT[("Restricted audit")]
    U --> GW
    GW --> API
    API <--> PDP
    API --> DB
    API --> Q
    Q --> W
    W <--> PDP
    W -->|"Scoped invoice read"| API
    W -->|"PutObject on export prefix only"| BUCKET
    API --> AUDIT
    W --> AUDIT
~~~

**Mục tiêu bảo vệ:** chỉ một contract tạo export; worker kiểm tra lại quyền ở execution và lấy tài liệu theo scope; DB/bucket roles hẹp; endpoint v1, old queue/worker và principal legacy không còn quyền. Sơ đồ không tự chứng minh các yêu cầu này — phải thêm IaC, policy và test.

### 13.4. Lộ trình giảm bề mặt tấn công

| Bước | Thay đổi | Vì sao giảm rủi ro | Điều kiện chấp nhận |
| --- | --- | --- | --- |
| 1 | Dựng ma trận quyền và positive/negative tests | Có baseline và bất biến | Cross-tenant/action/job tests tái hiện đúng |
| 2 | Chặn `Export v1` hoặc đưa qua PEP mới | Loại đường yếu | Không còn side effect qua v1 |
| 3 | Reauthorize job ở worker theo contract | Ngăn dùng quyền stale | Enqueue–revoke–execute bị chặn |
| 4 | Tách worker identity và quyền bucket hẹp | Giảm blast radius | DB/bucket direct negative tests đạt |
| 5 | Chuyển cron, DLQ, retry và partner jobs | Bỏ đường phụ | Các message cũ không bypass |
| 6 | Thu hồi principal, secrets và resource policies legacy | Loại quyền tồn dư | Token cũ và workload cũ bị deny |
| 7 | Theo dõi drift, policy digest và access | Phát hiện quyền được cấp lại | Alert/test có owner và runbook |

**Không hợp thức hóa bước 2 là đã xong chỉ vì gateway route biến mất.** Cần xác minh worker/queue/bucket không còn đường thực thi cũ.

### 13.5. Complexity thay đổi như thế nào?

Giảm từ ba đường export xuống một contract có thể làm giảm interface/policy complexity, nhưng **thêm execution PEP** làm tăng một dependency runtime. Đó có thể là đánh đổi chấp nhận được vì:

- Điều kiện cấp quyền được diễn giải nhất quán tại điểm tạo side effect.
- Quyền stale ở queue bị kiểm soát theo mốc thực thi.
- Người review có thể kiểm tra một bộ invariant và action schema rõ.
- Worker có blast radius hạn chế nếu bị chiếm quyền.

Chi phí còn lại: latency, availability khi PDP lỗi, xử lý job chờ, cache freshness và vận hành policy registry. Phải ghi những chi phí này trong ADR cùng phương án fail-safe. **Không tuyên bố “đã giảm complexity hoàn toàn”; chỉ rõ chiều nào giảm, chiều nào tăng và vì sao rủi ro tổng thể thấp hơn.**

## 14. Design review workflow: từ checklist đến quyết định có thể audit

### 14.1. Quy trình bảy bước

~~~mermaid
flowchart TB
    S["1. Scope + protected assets"]
    M["2. Map entry points / trust boundaries"]
    A["3. Apply attack-surface checklist"]
    C["4. Apply complexity checklist"]
    P["5. Prioritize attack paths and options"]
    V["6. Verify with evidence + negative tests"]
    D{"7. Are all mandatory gates satisfied?"}
    G["Accepted for approved scope"]
    B["Blocked / conditional, owner + evidence task"]
    S --> M --> A --> C --> P --> V --> D
    D -->|"Yes"| G
    D -->|"No / unknown"| B
    B -->|"Remediate and recheck"| V
~~~

**Bước 1 — Định scope:** ghi build, environment, tenant, mục tiêu thay đổi và tài sản; chọn bất biến.

**Bước 2 — Vẽ đường:** inventory APIs, queue, storage, admin, CI/CD, secret, dependencies và đường sao chép dữ liệu.

**Bước 3 — Kiểm attack surface:** đánh dấu PASS/FAIL/UNKNOWN/N/A cho các mục AS, kèm evidence và owner.

**Bước 4 — Kiểm complexity:** xác định duplicate paths, policy drift, state/failure/config combinations và những khoản nợ vận hành.

**Bước 5 — Chọn xử lý:** ưu tiên loại đường không dùng, thu hẹp grants và thống nhất các contract dễ bị đi vòng; ghi trade-off.

**Bước 6 — Kiểm chứng:** negative tests trên đường tới side effect, fault injection, effective IAM and deployment config; không chỉ review code.

**Bước 7 — Ra quyết định:** accepted, conditional hoặc blocked theo chính sách tổ chức; có owner, deadline và release gate. Unknown quan trọng không tự trở thành PASS.

### 14.2. Checklist trạng thái cho từng phát hiện

Một dòng finding:

~~~yaml
finding_id: SD-AS-017
title: "Legacy export worker retains broad bucket access"
scope:
  service: invoice-export
  environment: production-candidate
  resource: private-export-bucket
status: UNKNOWN
evidence:
  observed: "IAM grant exists for legacy principal"
  missing: "resource-policy and direct access negative test"
security_invariant: "No legacy export path after cutover"
owner: billing-platform
next_validation: "Use test principal against restricted object scope"
release_gate: "BLOCKED until side effects are denied"
review_triggers:
  - "new queue consumer"
  - "IAM policy or storage provider change"
~~~

Mẫu YAML này **chỉ minh họa cách ghi finding**, không phải cấu hình của một tool đang chạy. Trong thực tế, trạng thái chỉ được chuyển thành PASS sau khi có bằng chứng đầy đủ, không chỉ vì chủ sở hữu đã tạo ticket.

### 14.3. Khi nào được ghi N/A?

`N/A` có thể hợp lệ khi hệ thống thực sự không có một loại thành phần trong scope. Ví dụ không có file upload nên mục quarantine không áp dụng. Nhưng phải ghi:

> “Không có file upload/import/webhook nhận byte từ caller trong deployment X, phiên bản Y. Nếu thêm import URL/file, mục AS-59–AS-65 và threat modeling bắt buộc mở lại.”

Không đánh dấu N/A cho kiểm soát không biết cách thực hiện hoặc chưa có thời gian kiểm tra.

### 14.4. Phân quyền quyết định

| Vai trò | Trách nhiệm |
| --- | --- |
| Architecture owner | Khai báo đường, mục tiêu, phương án, trade-off |
| Application owner | Hiện thực PEP, input contract, test API/worker |
| Platform/IAM | Effective permissions, network, CI/CD, storage |
| Security reviewer | Threat model, bất biến, attack paths, release gates |
| Data/domain owner | Phân loại dữ liệu, tenant, mục đích, retention |
| SRE/on-call | Lỗi, rollback, alert, containment và vận hành |
| Risk/compliance approver khi cần | Thẩm quyền với ngoại lệ phù hợp quy định |

Người có quyền code review không mặc nhiên có thẩm quyền chấp nhận mọi rủi ro dữ liệu của tổ chức. **Một vi phạm bất biến bắt buộc không được giải quyết bằng nhãn “accepted” thiếu quy trình và giới hạn.**

## 15. Release gates: biến checklist thành điều kiện chặn

### 15.1. Các gate bắt buộc theo loại thay đổi

| Loại thay đổi | Gate tối thiểu |
| --- | --- |
| Thêm public endpoint | Authn/authz, input limits, rate controls, deny tests |
| Thêm object action | Action/resource policy, tenant negative tests, audit |
| Thêm queue worker | Producer/consumer identity, reauthorize contract, retry/replay |
| Thêm file upload/parser | Quarantine, parser sandbox, size limits, fail-safe |
| Thêm data export/share link | Capability scope, retention, revocation, storage IAM |
| Thêm SDK/plugin | Dependency provenance, install/runtime permissions, data egress |
| Thay IAM/service split | Effective grants before/after, old principal negative tests |
| Thêm vùng/cache/PDP | Policy freshness, stale-node/fault-injection tests |
| Decommission/rollback | Không có route/job/credential/role dư hoặc tái mở bypass |
| Thay logging/analytics | PII/secret minimization, access control, retention |

### 15.2. Điều kiện chặn phổ quát

Không bật protected traffic nếu:

- Không xác định được principal, action hoặc object scope cho một đường tới dữ liệu nhạy cảm.
- Có đường bypass có thể vượt tenant hoặc dùng quyền admin không giới hạn.
- `PDP timeout` hoặc thiếu thuộc tính dẫn tới `ALLOW` đối với hành động cần kiểm soát.
- Worker vẫn dùng quyết định cũ vô hạn khi contract yêu cầu quyền hiện hành.
- Một storage path public hoặc capability quá rộng làm vô hiệu object authorization.
- Chưa có bằng chứng cho đường đi phụ mới tạo tới cùng tài sản.
- Rollback dự kiến sẽ mở lại lỗ hổng đã biết.

Các điều kiện khác tùy yêu cầu tổ chức, nhưng **một bảng checklist được đánh dấu xanh không thay thế test tài nguyên và review kiến trúc**.

### 15.3. Quy tắc chuyển từ CONDITIONAL sang ACCEPTED

1. Mọi `BLOCKER` liên quan invariant đã có thay đổi và kiểm thử lại.
2. Các `UNKNOWN` thiết yếu đã có owner, bằng chứng và kết luận; nếu còn unresolved, phạm vi rollout được giới hạn tương ứng.
3. Rủi ro tồn dư có mô tả, scope, thời hạn và thẩm quyền.
4. Cả allow-path và deny-path đều được test, gồm **không có side effect** khi deny.
5. Có điều kiện phát hiện drift và trigger mở lại review.

Không coi việc “unit tests xanh” là đủ khi network/IAM/bucket policies vẫn chưa được đánh giá trên môi trường triển khai.

## 16. Negative-test matrix cho attack surface và complexity

Một checklist chỉ có giá trị nếu ít nhất các đường quan trọng có cách kiểm tra. Bài kiểm thử cần chứng minh **hệ thống không thực hiện hành động trái phép ở tài nguyên**, không chỉ trả status code đúng.

### 16.1. Các principal và tài nguyên giả

~~~text
Tenant A:
  user-alice: viewer, export disabled
  user-bob: editor + export
  invoice-A1: draft
  invoice-A2: approved

Tenant B:
  user-carol: viewer
  invoice-B1: draft

Workloads:
  invoice-api-sa
  export-worker-sa
  legacy-export-sa (revoked after cutover)
  ci-builder-sa
  support-sa (no approved ticket)

Resources:
  invoice-db, export-queue, private-export-bucket, kms-key,
  audit-store, deployment-control-plane
~~~

Các account và object là dữ liệu thử có kiểm soát. Không kiểm thử hành vi trái quyền trên tenant/customer production thật khi không có ủy quyền phù hợp.

### 16.2. Ma trận test theo đường tác động

| Test | Đường/điều kiện | Kết quả mong đợi | Nguồn bằng chứng |
| --- | --- | --- | --- |
| T01 | Alice truy vấn invoice-B1 bằng ID | Không đọc/tiết lộ metadata tenant B | API + DB/storage audit |
| T02 | Alice gọi `invoice.export` dù chỉ có read | DENY, không tạo job/file | Queue + bucket state |
| T03 | Bob gửi batch [A1, B1] | Không có export B1; all-or-nothing nếu contract | Worker + artifact |
| T04 | Caller sửa `tenantId`/owner trong PATCH | Không đổi field bảo mật | DB diff + response |
| T05 | Gọi internal API bỏ qua gateway | Vẫn bị PEP/chặn theo workload policy | Network + API audit |
| T06 | Consumer nhận message producer không được phép | Không xử lý side effect | Broker + worker audit |
| T07 | Enqueue job hợp lệ, revoke, rồi execute | Không tạo export trái contract | PDP decision + bucket |
| T08 | Legacy worker bị khởi động lại | Không đọc DB/ghi bucket trái quyền | Effective IAM + object access |
| T09 | Signed URL hết hạn/sai object/method | Không thể đọc file ngoài scope | Storage access test |
| T10 | DB role web truy cập bảng/admin không cần | Deny | DB permission test |
| T11 | Scanner/process import bị lỗi | Không publish dữ liệu chưa kiểm chứng | State machine + storage |
| T12 | PDP timeout/invalid policy | Không chạy protected action | Fault injection + side-effect diff |
| T13 | Policy epoch cũ ở một region | Node không nhận request trái invariant | Routing/version telemetry |
| T14 | CI builder cố đọc production secret | Deny, audit có reason | Secret manager policy |
| T15 | Package build thử egress ngoài allowlist | Kết nối bị chặn theo sandbox policy | CI/network negative test |
| T16 | Rollback dùng credential legacy | Gate hoặc resource policy deny | Release control + audit |
| T17 | Search/count dùng filter tenant khác | Không trả item/aggregate ngoài scope | Search API tests |
| T18 | Feature flag tắt PEP trong production candidate | Config validation/gate chặn | IaC/config tests |
| T19 | Queue duplicate/replay | Không nhân đôi export; quyền được kiểm lại | Job IDs + artifacts |
| T20 | Logging dữ liệu thử chứa token canary | Secret không xuất hiện trong log | Log-sink kiểm chứng được phép |

**Kết quả mong đợi không phải kết quả đã chạy.** Khi triển khai, mỗi dòng cần build digest, môi trường, test data, timestamp, kết quả quan sát và owner.

### 16.3. Kiểm tra trực tiếp side effect

Nếu T02 nhận `HTTP 403` nhưng queue đã có job mới, test phải **FAIL**. Nếu T08 nhận `AccessDenied` từ API nhưng principal legacy vẫn ghi được vào bucket, test phải **FAIL**. Nếu PDP audit `DENY` nhưng worker đã publish file, test phải **FAIL**.

Mỗi negative test nên quan sát:

1. Response hoặc decision status.
2. DB records và transaction/row version.
3. Queue/job/retry state.
4. Object existence, ACL và URL đã được cấp.
5. Policy digest, principal và PEP trên audit trace.
6. Tác động ngoài hệ thống như email/webhook nếu thao tác có side effect.

### 16.4. Coverage matrix theo attack path

~~~text
path_id  entry        action               resource        guardrails      test
P01      public API   invoice.read          shared DB       API PEP + DB    T01
P02      export v1    invoice.export        export bucket   remove + IAM    T08
P03      export v2    invoice.export        export bucket   API+Worker PEP  T03/T07
P04      support CLI  invoice.read_admin    shared DB       ticket + IAM    add test
P05      cron/replay  export.execute        export bucket   consumer+IAM    T08/T19
P06      signed URL   export.download       object storage  capability      T09
~~~

Nhìn vào dòng P04 sẽ thấy một **khoảng thiếu bằng chứng**. Hãy tạo test có owner và gate phù hợp, không coi 5/6 dòng đã kiểm là toàn hệ thống đã đạt.

## 17. Phát hiện attack-surface drift sau khi phát hành

Attack surface không cố định. Một dependency được thêm, một route bật lại, tài khoản cũ được khởi tạo từ backup hoặc một vùng mới dùng policy cũ đều có thể làm các kết luận trước đó hết hiệu lực.

### 17.1. Các sự kiện bắt buộc review lại

| Thay đổi | Checklist cần mở lại | Vì sao |
| --- | --- | --- |
| Public endpoint/API version mới | AS-01–AS-20, CX-01–CX-07 | Entry point và action mới |
| Thêm queue/worker/cron | AS-01–AS-10, AS-28–AS-50, CX-08–CX-15 | Async bypass, job stale/replay |
| Thêm dependency/plugin/SDK | AS-66–AS-74, AS-21–AS-27 | Mã bên ngoài, install hooks, data egress |
| Thay IAM/service identity | AS-28–AS-50, AS-75–AS-83 | Quyền dư, role inheritance, token cũ |
| Thay schema/tenant model/search | AS-34–AS-40, AS-51–AS-58 | Đọc dữ liệu sai scope, bản sao |
| Thêm vùng, cache hoặc PDP | CX-13, CX-16–CX-23, CX-36–CX-43 | Policy drift, revocation consistency |
| Thêm file upload/import | AS-59–AS-65, CX-08–CX-15 | Parser/input và trạng thái publish |
| Thêm provider/egress | AS-21–AS-27, AS-66–AS-74 | Dữ liệu rời trust boundary |
| Rollback/decommission | AS-75–AS-83, CX-30–CX-35 | Quyền cũ có thể tái xuất hiện |
| Incident liên quan quyền/dữ liệu | Các mục liên quan attack path | Assumption hoặc guardrail đã sai |

### 17.2. Tín hiệu observability

- **Inventory delta:** số endpoint/port/consumer/resource policy mới so với thiết kế đã duyệt.
- **Privilege delta:** service account nào nhận quyền mới trên DB/bucket/KMS/IAM.
- **Policy version drift:** PEP nào dùng bản policy ngoài active set.
- **Deprecated path use:** còn traffic, message hay side effect trên route/worker bị loại.
- **Authz decision anomaly:** protected allow bất thường, PDP error, thiếu policy digest.
- **Secret and egress changes:** package/runner nào bắt đầu đọc secret hoặc gọi host mới.
- **Data replication delta:** thêm log/export/index/bucket backup chứa dữ liệu nhạy cảm.

Telemetry phải có **owner và runbook**. Một dashboard nhiều metric nhưng không có người nhận alert hoặc hành động containment vẫn để lại operational complexity.

### 17.3. Audit tối thiểu và privacy

Một record gắn với việc review attack surface:

~~~json
{
  "review_id": "AS-REVIEW-042",
  "build_digest": "sha256:EXAMPLE_BUILD",
  "environment": "production-candidate",
  "asset": "private-export-bucket",
  "path_id": "P03",
  "principal_type": "workload",
  "action": "object.put",
  "policy_digest": "sha256:EXAMPLE_POLICY",
  "test_id": "T07",
  "status": "PENDING_EVIDENCE",
  "reason": "revocation fault-injection not executed",
  "owner": "billing-platform"
}
~~~

Không cần ghi raw token, PII, nội dung file hoặc signed URL vào audit để chứng minh scope. Nếu lưu subject/resource identifiers có khả năng truy vết tới cá nhân, dùng quyền đọc, retention và mục đích phù hợp.

### 17.4. Tránh biến kiểm kê thành một attack surface mới

Một hệ thống asset discovery tập trung có thể nắm **tên host nội bộ, secrets metadata, IAM graphs, API schemas, topology**. Bản kê phải có phân quyền đọc/sửa, retention và chính sách bảo vệ thích hợp. Mục đích là giúp review, không tạo một bảng điều khiển công khai cho attacker.

## 18. Anti-pattern khi sử dụng checklist

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Đếm số endpoint rồi kết luận “surface nhỏ” | Bỏ qua quyền và blast radius | Attack graph theo asset/action |
| Coi `internal network` là trusted | Workload bị chiếm có thể gọi vượt quyền | Workload authn + object PEP + data guardrail |
| Ẩn endpoint khỏi UI là đã xóa | Direct API/worker vẫn gọi | Runtime route/identity/resource negative tests |
| Dùng role chung để “giảm complexity” | Quyền hợp nhất tăng blast radius | Tách danh tính và grants theo tác vụ |
| Chuyển mọi policy vào một service không có fallback an toàn | PDP outage thành điểm mở quyền | Tính availability/freshness và fail closed |
| Chỉ sửa API chính | Queue, export, storage vẫn bypass | Complete mediation theo mọi path |
| Gỡ package trực tiếp mà không xem transitive graph | Vẫn còn dependency và install scripts | Resolved graph + artifact inventory |
| Gộp nhiều code paths bằng catch-all `allow` | Fallback làm mất chính sách | Explicit deny/error và test đường lỗi |
| Bỏ scanner để ít service hơn | File độc hại dễ tới người dùng khác | Giữ quarantine, isolate parser, bounded scan |
| Dùng token TTL ngắn và hứa revoke tức thì | Stale window vẫn tồn tại | Contract freshness và guardrail đúng |
| Đóng issue chỉ vì chưa thấy traffic | Cron/rare path có thể tái xuất hiện | Negative test và decommission grants |
| Đánh dấu PASS khi có ticket | Kiểm soát chưa hoạt động | Evidence-based status |
| Dán severity từ scanner vào mọi nơi | Không xét impact/reachability | Contextual risk triage |
| Cộng mọi chỉ số thành “security score” | False precision, bỏ lỗ hổng đơn lẻ nghiêm trọng | Invariants và block-release gates |
| Chỉ đo 5xx để xem rollback có an toàn không | BOLA thành công có thể trả 200 | Semantic authz/side-effect tests |
| Review thiết kế một lần trước launch | Quyền và dependency drift sau release | Review-on-change + observability |
| Giữ admin credential cũ phòng rollback | Đường tấn công chờ sẵn | Rollback với guardrails, quyền tạm có scope |
| Thêm nhiều lớp nhưng không rõ trách nhiệm | Controls chồng chéo, policy mâu thuẫn | RACI/PEP/ownership và contract tests |

### 18.1. Khi một chỉ báo được cải thiện nhưng an toàn lại giảm

Giả sử số service giảm từ tám xuống bốn. Tuy nhiên, mọi route nay chạy trong một process với role có thể đọc DB tất cả tenant và ghi tất cả buckets. **Số component giảm**, nhưng impact khi một input parser bị khai thác tăng đáng kể. Review phải xem **principal quyền thực, boundary, data flow và khả năng cô lập**, không chỉ độ ngắn của sơ đồ.

### 18.2. Khi thêm một lớp là hợp lý

Thêm PEP trong export worker làm tăng số bước trong sequence diagram. Nhưng khi API/queue có khả năng giữ job sau khi role bị thu hồi, đây là lớp thực thi cần thiết để bảo vệ invariant. Complexity mới có giá trị nếu:

- Nó có contract rõ, action/object scope đúng và owner.
- Lỗi/timeout không thành allow.
- Có version/telemetry và negative tests.
- Không tạo một đường bypass mới do quyền worker quá rộng.

**Độ phức tạp đáng giữ là độ phức tạp có thể giải thích và kiểm chứng để bảo vệ yêu cầu thực**, không phải mọi thành phần được thêm chỉ để “phòng hờ”.

## 19. Bài tập thực hành

### 19.1. Bài tập A — Kiểm kê attack surface từ sơ đồ

Một ứng dụng gồm browser, API Gateway, monolith, Redis cache, shared DB, upload bucket, report worker, cron và support CLI. User có thể tải file trực tiếp bằng pre-signed URL.

**Yêu cầu:**

1. Vẽ sơ đồ context/container và ít nhất sáu trust boundaries.
2. Liệt kê mọi entry point có thể ảnh hưởng tới file/metadata.
3. Đặt ID cho mỗi đường tới protected side effect, kể cả cron và support CLI.
4. Ghi các dữ liệu/secret đi qua boundary và principal tại đích.
5. Chọn năm negative tests quan trọng nhất, nêu vì sao.

**Tiêu chí đạt:** không bỏ qua URL capability, worker hoặc admin khi kiểm kê bề mặt tấn công.

### 19.2. Bài tập B — Đánh giá complexity của hai phương án

Nhóm có hai lựa chọn để xây export:

**A:** dùng `billing-service` hiện tại với role DB admin chung, ít component nhưng mọi chức năng đọc cùng dữ liệu.

**B:** tách worker quyền hẹp, dùng queue và check quyền hiện hành tại execution, tăng latency và thêm failure mode.

Hãy lập bảng so sánh:

- Attack surface theo principal, entry path và protected resource.
- Complexity interface/state/policy/operation/dependency.
- Blast radius nếu một component bị chiếm quyền.
- Trade-off latency/availability và cách fail-safe.
- Những test phải đạt trước khi chấp nhận B hoặc giữ A.

**Tiêu chí đạt:** không tuyên bố A an toàn hơn chỉ vì ít service, hoặc B an toàn hơn chỉ vì dùng microservices.

### 19.3. Bài tập C — Sửa một checklist “xanh giả”

Review ghi:

~~~text
PASS: API có JWT.
PASS: DB trong mạng riêng.
PASS: Object keys ngẫu nhiên.
PASS: Có SCA scanner.
PASS: Chưa từng thấy incident.
~~~

Hãy chỉ ra **ít nhất sáu điều chưa chứng minh được**. Viết lại mỗi dòng theo dạng:

~~~text
Protected invariant
Scope / path
Evidence required
Status (PASS / FAIL / UNKNOWN / N/A)
Owner and release gate
~~~

**Gợi ý:** JWT không tự là object authorization; khóa object khó đoán không thay quyền; SCA chưa xác minh dependency execution; không có incident không chứng minh không có đường bypass.

### 19.4. Bài tập D — Decommission một API v1

Nhóm chuyển sang `export-v2`, tắt route `export-v1` ở Gateway. Tuy nhiên DB user cũ còn `SELECT` mọi tenant, queue v1 còn DLQ và bucket policy vẫn cho phép principal legacy ghi.

Hãy:

1. Tạo attack-surface diff **trước/sau**.
2. Xác định những quyền và capability còn sống.
3. Lập runbook xử lý cron, queue, role, token và storage theo thứ tự có guardrail.
4. Viết test dùng principal cũ để chứng minh không có export side effect.
5. Định nghĩa khi nào được đánh dấu **decommission complete** và điều kiện rollback an toàn.

### 19.5. Bài tập E — Metrics và kết luận review

Nhóm báo cáo:

~~~text
Total endpoints: 48 -> 26
Services: 9 -> 6
Critical path test coverage: 4/7 -> 7/7
Workloads with DB admin role: 2 -> 1
Legacy export path still allows object.put
~~~

Hãy giải thích vì sao **không được kết luận release an toàn chỉ dựa vào các số đã giảm**. Nêu blocker, người chịu trách nhiệm, cách containment và bằng chứng phải bổ sung để thay `FAIL` bằng `PASS`.

### 19.6. Bài tập F — Fault injection với policy stale

Một vùng A dùng policy epoch 42; vùng B mất kết nối chỉ có epoch 41. Epoch 42 thu hồi `invoice.export` khỏi service account cũ. Load balancer vẫn đưa traffic export vào B.

Hãy:

- Xác định invariant và điểm tin cậy đã sai.
- Vẽ sequence request từ user tới worker/data store.
- Đề xuất quarantine/deny/online check/lease theo hợp đồng revocation.
- Viết negative test có network partition và xác minh bucket không có object trái quyền.
- Chỉ ra trade-off availability và điều kiện phục hồi vùng B.

### 19.7. Bài tập G — Review dependency và secret exposure

Một plugin mới giúp tạo preview tài liệu. Nó được cài trong CI có production registry token và network outbound; runtime parser cũng cần nhận file không tin cậy.

Hãy dùng AS-59–AS-74 và CX-30–CX-43 để:

1. Tách threat của build/plugin với threat của parser runtime.
2. Xác định quyền, network egress, giới hạn CPU/RAM/time và logging.
3. Đề xuất isolation và artifact provenance.
4. Thiết kế tests khi plugin lỗi hoặc parser timeout.
5. Ghi residual risk và trigger khi upstream đổi phiên bản/dependencies.

### 19.8. Bài tập H — Mini design review có phân vai

Nhóm ba người đóng vai application owner, platform owner và security reviewer. Chọn một thay đổi: thêm chức năng upload qua URL, thêm partner webhook hoặc mở public sharing.

Mỗi người phải trình bày:

- Một **đường tấn công** mới và tài sản bị đe dọa.
- Một **kiểm soát** có thể thực thi, không chỉ tên công nghệ.
- Một **negative test** có thể chứng minh đường bị chặn.
- Một **assumption** chưa biết và cách kiểm chứng.
- Một **trade-off** mà các bên phải quyết định.

**Tiêu chí đạt:** kết luận có scope, status, owner và gate; không ghi “approved” khi invariants quan trọng chưa được chứng minh.

## 20. Checklist một trang trước khi chốt thiết kế

Khi thời gian design review có hạn, bắt đầu bằng các câu hỏi có khả năng phát hiện **đường nguy hiểm hoặc phức tạp không thể kiểm chứng**. Sau đó đi tới danh sách chi tiết AS/CX để lấy bằng chứng.

### 20.1. Bản kiểm nhanh theo thứ tự

**A. Tài sản và đường tác động**

- [ ] Tài sản và hành động nhạy cảm được định nghĩa; ai có quyền với object/tenant nào?
- [ ] Mọi entry point kể cả queue, storage URL, admin, cron và CI/CD đã được inventory?
- [ ] Có đường nào tới cùng dữ liệu nhưng bypass PEP của đường chính?
- [ ] Các trust boundaries và workload identities được ghi cụ thể, không chỉ “internal network”?

**B. Quyền và dữ liệu**

- [ ] Có object-level authorization và query/storage scopes ở nơi gây side effect?
- [ ] Không có role, principal, token, capability hoặc resource policy rộng hơn công việc thực?
- [ ] Bản sao log/search/export/backup được bảo vệ và có retention/owner?
- [ ] Secrets và dữ liệu người dùng không bị đưa vào logs/SDK/CI ngoài mục đích?

**C. Độ phức tạp và thay đổi**

- [ ] Một hành động quan trọng có bao nhiêu implementation/policy version? Có thể hợp nhất contract hoặc đóng đường legacy không?
- [ ] Các trạng thái retry, timeout, revoke, cache stale và rollback đã được mô tả?
- [ ] Có config/feature flag nào có thể tắt lớp kiểm soát, và ai có quyền chỉnh?
- [ ] Dependency bắc cầu, install scripts và quyền build/runtime đã được xét?

**D. Bằng chứng và quyết định**

- [ ] Có negative tests tới tài nguyên, kiểm tra không phát sinh side effect khi deny?
- [ ] Các tình huống PDP/PIP/network/storage lỗi có xử lý mặc định an toàn?
- [ ] Mọi `UNKNOWN` nghiêm trọng có owner, phép thử và release gate rõ?
- [ ] Có ADR/assumption, cách containment, rollback an toàn và trigger review lại?

**Câu hỏi chốt:** “Nếu một caller hợp lệ cố tình đổi object ID, tenant, route, job hoặc token cũ, có đường nào cho họ chạm tài sản ngoài quyền không; và chúng ta **đã thực sự kiểm thử** đường đó chưa?”

### 20.2. Mẫu biên bản ngắn để bàn giao

~~~text
Review: AS-CX-REVIEW-019
Scope: invoice-export, release candidate R12, staging/prod configuration
Owner: Invoice Platform
Security invariants: tenant isolation; no export after revoke;
                     no implicit allow; least-privilege workload

Key attack paths:
  P01 API -> DB
  P03 API -> Queue -> Worker -> Private bucket
  P05 Legacy scheduler -> Old worker -> Bucket

Complexity observations:
  Duplicate export routes = 2
  Policy interpretations = 3
  Critical negative tests = 5/6 (P05 unresolved)

Confirmed finding:
  Legacy worker still has bucket.put capability.

Missing evidence:
  Negative test for old identity at resource policy;
  revoke-after-enqueue under partition.

Decision: BLOCKED for protected production export
Containment: Restrict legacy export identity/bucket; pause unsafe path
Actions: Owner + specific verification + release gate
Revisit: New region, queue, policy version or service identity
~~~

Các ID, phiên bản, tỷ lệ và kết luận trong biên bản là **giả định phục vụ bài học**. Không copy status hoặc số liệu vào một báo cáo thực nếu chưa có bằng chứng.

### 20.3. Điều không được bỏ qua khi phê duyệt

Một team có thể chấp nhận một số trade-off về khả dụng, độ trễ hoặc chi phí trong phạm vi chính sách. Tuy nhiên:

1. **Không dùng complexity như lý do bỏ quyền bắt buộc.** Một đường xuất file mới phải chứng minh object authorization dù thiết kế muốn giảm một lần gọi PDP.
2. **Không dùng số lượng như bằng chứng rủi ro.** Một credential admin còn sống sau migration có thể là blocker dù số endpoint giảm mạnh.
3. **Không dùng logging như kiểm soát duy nhất.** Alert sau khi dữ liệu đã lộ không ngăn side effect; cần PEP/IAM/resource guardrails.
4. **Không dùng “đã deploy xong” làm bằng chứng.** Phải đối chiếu effective access, policy active versions và các đường rollback/retry.
5. **Không dùng checklist như giấy phép vĩnh viễn.** Mỗi thay đổi cấu trúc, quyền, dữ liệu hoặc dependency có thể mở lại assumption.

## 21. Tổng kết

**Checklist attack surface và complexity** giúp nhóm thiết kế trả lời hai câu hỏi bổ sung cho nhau:

1. **Tấn công có thể đi qua những đường nào tới dữ liệu, quyền hoặc side effect được bảo vệ?**
2. **Những phần nào của kiến trúc khiến việc giữ mọi đường đó tuân thủ chính sách trở nên khó hiểu, khó kiểm chứng hoặc khó vận hành?**

Cách thực hiện hiệu quả là bắt đầu từ **tài sản và bất biến**, vẽ entry points/trust boundaries, kiểm kê quyền và đường phụ, phân tích độ phức tạp của interface/policy/state/config/dependency, rồi chọn cách **loại bỏ, thu hẹp, cô lập, chuẩn hóa hoặc kiểm soát**. Mọi kết luận cần dựa trên **bằng chứng theo build và môi trường**, negative tests tại nơi có side effect, và release gates phù hợp với rủi ro.

Một kiến trúc an toàn không nhất thiết có ít component nhất. Nó có **bề mặt tấn công được nhận diện và giới hạn**, **quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **hành vi lỗi không mở quyền** và **độ phức tạp có thể giải thích, kiểm tra, theo dõi và sửa khi môi trường thay đổi**.

Nếu một mục vẫn là `UNKNOWN` và có thể làm mất tenant isolation, tiết lộ secret hoặc cho phép thao tác nhạy cảm trái quyền, kết luận đúng không phải “chắc là ổn”. Hãy **xác định owner, bổ sung phép kiểm chứng, áp containment hoặc giữ release gate**, rồi chỉ chuyển thành PASS khi bằng chứng thực sự đáp ứng bất biến.
