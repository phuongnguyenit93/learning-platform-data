# Phân biệt mặc định an toàn với quy tắc bắt buộc không được ghi đè

Một Internal Developer Platform (IDP) phục vụ nhiều team cần cho developer đủ quyền tự phục vụ để tạo service, chọn runtime, cấp database, cấu hình network và triển khai workload. Nếu mọi lựa chọn đều phải qua platform team, tốc độ delivery giảm và platform trở thành hàng đợi phê duyệt. Tuy nhiên, nếu mỗi team có thể tự thay đổi mọi thiết lập, nền tảng sẽ khó giữ được ranh giới bảo mật, yêu cầu tuân thủ, tính ổn định và khả năng vận hành thống nhất.

Cách cân bằng là phân biệt rõ **mặc định an toàn (safe default)** với **quy tắc bắt buộc không được ghi đè (non-overridable rule hoặc hard guardrail)**. Safe default là lựa chọn được áp dụng khi người dùng không khai báo giá trị khác. Nó giúp phần lớn workload bắt đầu từ cấu hình tốt và giảm số quyết định phải đưa ra. Một override hợp lệ có thể thay đổi default trong phạm vi policy cho phép. Hard guardrail là điều kiện bắt buộc; cấu hình ở cấp team, service, environment, template hoặc request không thể làm điều kiện đó mất hiệu lực.

Ví dụ, IDP có thể mặc định tạo service với hai replica, ingress private và resource request theo profile tiêu chuẩn. Team có thể tăng replica hoặc chọn profile lớn hơn nếu quota và capacity cho phép. Nhưng quy tắc cấm database production truy cập công khai, bắt buộc mã hóa dữ liệu nhạy cảm hoặc cấm workload vượt tenant boundary phải được thực thi ở mọi cấp. Một form có nút “override” không thể biến các điều kiện này thành tùy chọn.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, cách phân loại này cần được thể hiện xuyên suốt từ policy catalog, template, self-service API, portal, CLI, CI/CD tới provider adapter. Developer cần biết giá trị nào chỉ là đề xuất ban đầu, giá trị nào có thể điều chỉnh, giới hạn nào đang áp dụng và lý do một request bị từ chối. Platform owner cần có khả năng chứng minh hard guardrail được thực thi nhất quán, kể cả khi request đến từ automation hoặc đường triển khai ngoài portal.

## 1. Hai khái niệm và mục đích khác nhau

### 1.1. Safe default

Safe default là giá trị mặc định được chọn để tạo ra kết quả an toàn, dễ vận hành và phù hợp với phần lớn use case khi người dùng không chỉ định rõ. Default giúp giảm cấu hình tùy biến, tránh các giá trị nguy hiểm thường gặp và tạo trải nghiệm nhất quán.

Ví dụ:
- Tạo service với network exposure ở chế độ private.
- Bật encryption at rest cho storage profile.
- Dùng workload identity thay cho static credential.
- Chọn runtime profile đã được harden.
- Bật health check, structured logging và baseline telemetry.
- Đặt replica mặc định theo service tier.
- Gán resource tag/label cho service, owner, environment và cost center.
- Chọn retention mặc định cho log hoặc artifact.
- Đặt resource request/limit theo workload profile.
- Tạo environment có TTL mặc định cho preview và sandbox.

Một default tốt có bốn thuộc tính:
1. An toàn trong tình huống phổ biến.
2. Có thể được giải thích và truy nguyên nguồn.
3. Có thể thay đổi bằng một cơ chế được cho phép.
4. Không che giấu các giới hạn cứng của hệ thống.

Default có thể là giá trị đơn giản như replica bằng 2, nhưng cũng có thể là một profile hoặc một hành vi, chẳng hạn chọn vùng gần workload owner theo danh sách region đã được phép.

### 1.2. Non-overridable rule

Non-overridable rule là điều kiện phải đúng bất kể team, service hoặc environment chọn cấu hình nào. Quy tắc được thực thi tại lớp có thẩm quyền và không bị vô hiệu hóa bởi tham số request, file cấu hình, template fork, annotation hoặc role thông thường của developer.

Ví dụ:
- Database production không được có public endpoint.
- Dữ liệu thuộc classification yêu cầu mã hóa phải dùng encryption key được phê duyệt.
- Workload của tenant này không được truy cập secret hoặc network của tenant khác.
- Không được chạy workload production bằng privileged container ngoài phạm vi được policy cho phép.
- Chỉ workload identity đã xác thực mới được truy cập provider credential.
- Audit event bắt buộc phải được lưu theo retention policy.
- Production resource chỉ được tạo trong region được tổ chức cho phép.
- Service production phải có owner hợp lệ và liên kết với service catalog.
- Resource không được vượt qua ranh giới account/project do tổ chức quy định.
- Pipeline production phải dùng artifact có provenance và chữ ký hợp lệ nếu policy yêu cầu.

Một hard guardrail phải có owner, phạm vi áp dụng, lý do, cách kiểm chứng và điểm enforcement. Nó không phải một dòng hướng dẫn trong tài liệu mà developer có thể bỏ qua.

### 1.3. So sánh nhanh

| Tiêu chí | Safe default | Non-overridable rule |
|---|---|---|
| Mục đích | Đưa cấu hình ban đầu về lựa chọn an toàn | Giữ một invariant bắt buộc |
| Khi không khai báo | Tự động áp dụng | Luôn được đánh giá |
| Có thể override? | Có, nếu policy cho phép | Không qua cơ chế override thông thường |
| Phạm vi thay đổi | Có thể thay theo profile/team/service | Chỉ có thể thay đổi bởi chủ sở hữu policy qua quy trình quản trị rule |
| Khi vi phạm | Có thể warning, yêu cầu xác nhận hoặc từ chối tùy policy | Phải deny hoặc chặn action vi phạm |
| Ví dụ | Replica mặc định là 2 | Không cho production database public |
| Owner | Platform product/team hoặc domain owner | Security, compliance, platform governance hoặc owner được ủy quyền |
| Audit | Ghi nhận khi default được thay đổi nếu cần | Ghi nhận mọi lần đánh giá, từ chối và thay đổi rule |

Không nên phân loại một policy dựa trên tên biến như default, required hoặc locked. Cần xác định semantics của nó trong policy model và enforcement engine.

## 2. Vì sao IDP cần phân biệt hai loại policy

Nếu default và hard guardrail bị trộn lẫn, hai vấn đề thường xuất hiện.

### 2.1. Biến mọi default thành quy tắc cứng

Khi mọi giá trị đều bị khóa, platform team phải xử lý cả các yêu cầu hợp lệ như tăng replica, chọn storage class phù hợp hoặc thay đổi log retention theo nhu cầu dịch vụ. Developer phải xin exception cho các thay đổi bình thường. Kết quả là:
- Nhiều ticket và approval không tạo thêm giá trị.
- Team tìm cách né platform hoặc tạo resource bên ngoài.
- Default không còn được cải tiến vì thay đổi đòi hỏi quy trình nặng.
- Platform mất khả năng đáp ứng use case đặc thù.

### 2.2. Biến hard guardrail thành default có thể bỏ qua

Nếu quy tắc bảo mật chỉ được điền sẵn trong template, một team có thể fork template, bỏ annotation hoặc gọi API khác để loại bỏ nó. Khi đó:
- Cùng một service có thể được tạo theo nhiều mức bảo vệ.
- Quy tắc bị bypass qua CI/CD hoặc provider API.
- Audit không thể chứng minh mọi workload tuân thủ.
- Shared platform chịu rủi ro từ cấu hình yếu nhất.

### 2.3. Thiết kế theo mức độ bắt buộc

Mỗi policy cần trả lời:
- Giá trị hoặc điều kiện này có được áp dụng khi không có lựa chọn không?
- Ai được thay đổi nó và trong phạm vi nào?
- Override có cần lý do, ticket hoặc approval không?
- Khi giá trị xung đột với hard guardrail, hệ thống xử lý thế nào?
- Enforcement nằm ở đâu?
- Evidence nào chứng minh policy đã được áp dụng?

Một default có thể rất quan trọng, nhưng vẫn là default. Một hard guardrail có thể có giá trị cấu hình cụ thể, nhưng semantics của nó là invariant.

## 3. Phân loại policy theo semantics

Không phải mọi chính sách chỉ có hai trạng thái. Một catalog policy có thể dùng các loại sau:

| Loại | Semantics | Hành vi |
|---|---|---|
| Recommendation | Khuyến nghị để cải thiện chất lượng | Hiển thị hướng dẫn; không chặn request |
| Safe default | Giá trị áp dụng khi thiếu input | Có thể thay đổi nếu được phép |
| Constrained default | Default có miền giá trị cho phép | Override được nhưng phải nằm trong range hoặc allowlist |
| Mandatory requirement | Điều kiện bắt buộc trong phạm vi đã xác định | Chặn khi không đáp ứng |
| Non-overridable guardrail | Invariant không thể bị hạ cấp bởi consumer config | Deny mọi request vi phạm |
| Conditional requirement | Điều kiện bắt buộc khi context thỏa predicate | Đánh giá theo classification, environment, region hoặc data type |
| Prohibited action | Hành vi luôn bị cấm trong phạm vi policy | Deny và ghi audit |
| Controlled exception | Quy trình ngoại lệ được policy định nghĩa rõ | Chỉ chấp nhận khi đủ điều kiện, approval và thời hạn |

### 3.1. Recommendation không phải default

Recommendation cung cấp lời khuyên nhưng không tự động được gán vào request. Ví dụ, team nên bật tracing cho service có nhiều dependency. Nếu tracing là lựa chọn đề xuất, developer có thể quyết định theo nhu cầu. Nếu tổ chức bắt buộc telemetry cho production service, điều kiện đó phải được phân loại thành mandatory requirement và được kiểm tra.

### 3.2. Constrained default

Một constrained default cho phép lựa chọn trong một miền an toàn. Ví dụ:
- Default replica là 2.
- Team được chọn từ 2 đến 8.
- Quota và capacity vẫn được đánh giá riêng.
- Request 1 replica bị từ chối bởi minimum availability requirement nếu service thuộc production tier.

Ở đây, 2 là default; range [2,8] là constraint. Nếu range không thể thay đổi ở cấp team, constraint đó có thể là hard guardrail. Nếu range có thể được domain owner thay đổi theo governance, nó là constraint có thẩm quyền cao hơn team config nhưng không nhất thiết là bất biến toàn tổ chức.

### 3.3. Conditional hard guardrail

Một rule có thể chỉ áp dụng khi điều kiện đúng. Ví dụ: dữ liệu classification confidential phải dùng storage encryption key thuộc approved key set. Workload sandbox không xử lý dữ liệu này có thể không cần cùng policy. Khi predicate được thỏa mãn, rule vẫn không thể bị override bởi consumer.

### 3.4. Controlled exception không đồng nghĩa với override

Một số mandatory requirement có thể được governance cho phép waiver có điều kiện. Điều này phải được mô hình hóa rõ như một loại quyết định riêng, có authority, scope, expiry và compensating control. Nếu rule được định nghĩa là tuyệt đối không có exception, hệ thống phải từ chối mọi waiver. Không được thêm cờ skipPolicy hoặc role admin để lách semantics.

## 4. Mô hình policy và các trường cần khai báo

Một policy record cần mô tả cả nội dung lẫn cách policy được thực thi.

Các trường nên có:

| Trường | Ý nghĩa |
|---|---|
| Policy ID | ID ổn định, duy nhất |
| Name/description | Tên và giải thích dễ hiểu |
| Policy type | Recommendation, default, requirement, guardrail... |
| Scope | Organization, platform, domain, team, service, environment |
| Predicate | Điều kiện xác định policy có áp dụng hay không |
| Default value | Giá trị được dùng khi thiếu input |
| Allowed values/range | Tập giá trị hoặc miền được phép |
| Enforcement mode | Inform, warn, require-approval, deny |
| Override capability | Có cho phép override default hay không |
| Override scope | Những principal hoặc cấp cấu hình được phép thay đổi |
| Authority/owner | Người hoặc team chịu trách nhiệm |
| Priority/precedence | Cách giải quyết xung đột |
| Version | Phiên bản policy |
| Effective date | Thời điểm policy có hiệu lực |
| Expiry/review date | Ngày review hoặc hết hiệu lực nếu có |
| Evidence | Log, decision ID, approval và evaluation result |
| Documentation | Hướng dẫn và ví dụ |
| Test cases | Positive, negative và conflict tests |

Không dùng một boolean locked duy nhất để thay thế toàn bộ semantics. Ví dụ, một default có thể không cho service owner thay đổi nhưng platform domain owner vẫn có thể cập nhật. Một hard guardrail có thể không cho bất kỳ runtime principal nào override, nhưng security governance vẫn có thể sửa chính sách bằng một release có kiểm soát.

### 4.1. Phân tách policy metadata và request value

Request của developer nên chứa giá trị mong muốn và context. Policy metadata phải nằm ở nguồn có thẩm quyền. Không để consumer gửi cả rule và kết quả đánh giá của rule như thể chúng đáng tin.

Ví dụ:
- Request: network exposure là public.
- Context: environment production, data classification internal.
- Policy engine: đánh giá rule prod-no-public-database.
- Decision: deny, kèm policy ID và lý do.

Nếu request có trường overrideGuardrail=true, policy engine phải bỏ qua trường đó hoặc từ chối request theo schema. Quyền quyết định không thể được cấp bởi chính payload đang được kiểm tra.

## 5. Thứ bậc policy trong môi trường đa nhóm

IDP thường có nhiều tầng cấu hình và policy:
- Organization-wide.
- Platform-wide.
- Domain hoặc business unit.
- Team.
- Service.
- Environment.
- Request hoặc deployment operation.

Không phải tầng thấp hơn luôn có quyền override tầng cao hơn. Cần xác định rõ quyền nào được kế thừa, quyền nào được siết chặt hơn và quyền nào không thể nới lỏng.

### 5.1. Hai hướng kế thừa

**Default inheritance:** giá trị mặc định có thể được kế thừa từ tầng cao xuống tầng thấp. Tầng thấp hơn có thể cung cấp giá trị cụ thể nếu policy cho phép.

**Constraint inheritance:** giới hạn bắt buộc được truyền xuống các tầng con. Tầng con có thể bổ sung constraint chặt hơn nhưng không được nới lỏng constraint cha.

Ví dụ:
- Organization default: replicas bằng 2.
- Team override: replicas bằng 3.
- Service override: replicas bằng 4, nếu quota cho phép.
- Organization hard guardrail: production replica count tối thiểu là 2.
- Service config đặt replica bằng 1: bị deny.

### 5.2. Không dùng một precedence chung cho mọi policy

Nearest-wins có thể phù hợp với default value, nhưng không an toàn nếu áp dụng cho hard guardrail. Nếu service config nằm gần request hơn organization policy và luôn thắng, team có thể vô hiệu hóa ràng buộc cấp tổ chức.

Nên dùng semantics khác nhau:
- Default: lấy giá trị explicit hợp lệ theo precedence đã công bố; nếu không có thì dùng default gần nhất.
- Allowlist: giá trị cuối cùng phải thuộc tập cho phép được kế thừa.
- Minimum/maximum constraint: tổng hợp theo quy tắc siết chặt phù hợp.
- Deny rule: một hard deny áp dụng thì request bị từ chối.
- Required controls: tất cả control bắt buộc phải hiện diện.
- Exception: chỉ có hiệu lực khi decision được cấp bởi authority được chỉ định.

### 5.3. Ví dụ bảng quyền theo tầng

| Tầng | Có thể đặt default | Có thể siết constraint | Có thể nới hard guardrail |
|---|---:|---:|---:|
| Organization | Có | Có | Chỉ qua policy governance nếu rule cho phép thay đổi |
| Platform | Có trong phạm vi được giao | Có | Không qua cấu hình vận hành thông thường |
| Domain | Có | Có | Không |
| Team | Có nếu policy cho phép | Có | Không |
| Service | Có nếu policy cho phép | Có trong phạm vi được giao | Không |
| Environment | Có nếu policy cho phép | Có | Không |
| Request | Chỉ gửi giá trị đầu vào | Không sửa policy | Không |

Bảng này là mô hình tham khảo. Tổ chức cần công bố authority cụ thể cho từng policy domain, tránh cấp quyền dựa trên tên role chung như admin.

## 6. Cách giải quyết xung đột policy

Xung đột xảy ra khi nhiều tầng đưa ra giá trị hoặc điều kiện khác nhau. Policy engine phải giải quyết theo semantics, không dựa trên thứ tự file được đọc hoặc thứ tự request gửi lên.

### 6.1. Thứ tự đánh giá đề xuất

1. Xác thực principal và nguồn context.
2. Xác định policy scope và predicate áp dụng.
3. Nạp policy version có hiệu lực.
4. Giải quyết default value theo precedence.
5. Hợp nhất cấu hình request với giá trị default.
6. Kiểm tra type, schema và allowed values.
7. Đánh giá mandatory requirements và hard guardrails.
8. Kiểm tra quota, capacity, authorization và approval.
9. Tạo policy decision cùng reason code.
10. Chỉ thực thi operation nếu mọi gate bắt buộc đều PASS.

Việc resolve default trước khi đánh giá guardrail giúp request có giá trị đầy đủ. Tuy nhiên, việc chọn default không làm giảm độ ưu tiên của hard guardrail.

### 6.2. Deny-overrides cho hard guardrail

Nếu có một hard guardrail áp dụng và request vi phạm, kết quả phải là deny, kể cả khi một policy cấp thấp hơn cho phép. Không dùng last-write-wins hoặc most-specific-wins để xóa một deny ở cấp cao.

### 6.3. Hợp nhất các constraint

Một số constraint có thể được hợp nhất theo toán tử:
- Allowlist: giao của các tập được phép.
- Minimum: lấy giá trị minimum cao nhất nếu các policy đều đặt lower bound.
- Maximum: lấy maximum thấp nhất nếu các policy đều đặt upper bound.
- Required controls: hợp của các control bắt buộc.
- Prohibited values: hợp của các giá trị bị cấm.
- Default: precedence theo tầng và explicitness đã định nghĩa.

Nếu hai constraint không thể cùng thỏa mãn, kết quả nên là policy-conflict hoặc unsatisfiable-policy, không tự chọn một bên rồi tiếp tục provision.

### 6.4. Không nhầm policy deny với quota/capacity failure

Request có thể bị từ chối vì:
- Không được phép theo policy.
- Principal không có quyền.
- Quota đã hết.
- Capacity không còn.
- Dependency chưa sẵn sàng.
- Input không hợp lệ.

Mỗi nguyên nhân cần reason code riêng để developer biết hành động tiếp theo. Tăng quota không giải quyết được hard guardrail; xin exception bảo mật không giải quyết được thiếu capacity.

## 7. Cách thiết kế safe default có thể override

Một default cần có ranh giới rõ ràng để developer biết khi nào có thể thay đổi.

### 7.1. Khai báo source và precedence

Ví dụ, giá trị replica có thể được lấy theo thứ tự:
1. Explicit service configuration nếu service owner có quyền.
2. Team profile nếu service chưa khai báo.
3. Platform default nếu team chưa khai báo.
4. Schema fallback nếu chưa có giá trị nào khác.

Thứ tự này phải được công bố và trả về trong effective configuration. Đừng để developer phải đoán giá trị được lấy từ đâu.

### 7.2. Yêu cầu lý do theo risk

Không phải mọi override đều cần approval:
- Thay đổi replica trong range: có thể tự phục vụ.
- Chọn storage class khác trong allowlist: có thể tự phục vụ.
- Tăng resource size vượt team quota: cần quota workflow.
- Thay đổi log retention theo yêu cầu data domain: cần domain owner.
- Chọn public ingress cho service được phép public: có thể yêu cầu security review.
- Thay đổi hard guardrail: không được cung cấp thao tác override thông thường.

### 7.3. Ghi nhận effective value

Portal và API nên hiển thị:
- Giá trị người dùng yêu cầu.
- Giá trị default ban đầu.
- Giá trị hiệu lực sau khi merge.
- Nguồn cung cấp giá trị.
- Override principal và thời điểm.
- Constraint đã áp dụng.
- Policy version.
- Lý do bị clamp, warning hoặc deny.

Ví dụ: user yêu cầu replicas bằng 10, team quota cho phép tối đa 6, platform default là 2. Nếu policy cho phép clamp, effective value có thể là 6 và UI phải giải thích. Nếu policy yêu cầu explicit rejection, API trả quota-exceeded thay vì âm thầm thay đổi giá trị.

### 7.4. Default thay đổi theo thời gian

Default mới không nên tự động ghi đè mọi workload hiện hữu. Cần xác định:
- Áp dụng cho request mới hay cả resource hiện tại?
- Có migration campaign không?
- Có compatibility window không?
- Team có được pin profile/version không?
- Khi profile cũ hết hỗ trợ, lifecycle policy xử lý thế nào?

Default là đầu vào khi tạo hoặc tính effective config. Nó không phải cơ chế migration ngầm cho production.

## 8. Thiết kế non-overridable rule đúng nghĩa

Một hard guardrail cần được thiết kế như một invariant có thể kiểm chứng. Tên gọi “mandatory” hoặc “locked” không đủ nếu hệ thống vẫn cho phép request, template hay role cấp thấp hơn ghi đè kết quả.

### 8.1. Viết rule dưới dạng điều kiện có thể kiểm tra

Một rule nên mô tả:
- **Subject:** workload, service, principal hoặc resource nào bị kiểm tra.
- **Scope:** organization, account, environment, tenant, region hoặc data domain.
- **Predicate:** khi nào rule áp dụng.
- **Invariant:** điều kiện phải luôn đúng.
- **Enforcement point:** nơi request bị chặn nếu vi phạm.
- **Reason code:** mã lỗi ổn định để consumer xử lý.
- **Evidence:** policy version, input context và decision.
- **Owner:** team chịu trách nhiệm giải thích và thay đổi rule.

Ví dụ, “production database không public” cần làm rõ database nào được xem là production, public endpoint được nhận diện qua field nào, account/region nào thuộc scope và adapter nào phải kiểm tra.

### 8.2. Tách invariant khỏi cách triển khai

Một invariant có thể được triển khai qua nhiều cơ chế. Ví dụ, điều kiện “secret không được truy cập cross-tenant” có thể cần:
- Tenant identity trong request context.
- Secret namespace hoặc provider boundary.
- Authorization check ở API.
- IAM policy tại secret manager.
- Network isolation nếu có traffic path.
- Audit event khi access bị từ chối.

Không nên coi một annotation trong YAML là enforcement. Annotation có thể giúp truyền metadata, nhưng provider permission hoặc admission control phải bảo vệ resource thật.

### 8.3. Chọn fail-closed hay degraded mode theo loại action

Với hard security guardrail, nếu policy engine không thể đánh giá hoặc policy bundle không xác thực được, action nhạy cảm nên bị chặn. Ví dụ, không tạo public endpoint hoặc cấp secret khi không thể kiểm tra tenant boundary.

Với một số thao tác ít rủi ro, platform có thể cho phép read-only hoặc degraded mode để duy trì khả năng quan sát. Cần phân loại rõ action:
- Read-only lookup có thể tiếp tục nếu dữ liệu đủ tin cậy.
- Tạo resource mới cần policy decision hợp lệ.
- Thay đổi IAM, network exposure hoặc secret cần kiểm tra bắt buộc.
- Delete/cleanup cần xác minh ownership và precondition.
- Break-glass action chỉ được đi theo workflow đã định nghĩa.

Không áp dụng fail-open chung cho toàn bộ platform chỉ để giữ availability. Cũng không biến mọi lỗi policy engine thành một lỗi chung không giải thích được.

### 8.4. Hard guardrail phải được kiểm tra ở nơi có thẩm quyền

Nếu portal chặn nhưng API không chặn, CLI hoặc automation có thể bypass. Nếu API chặn nhưng controller hoặc provider adapter chấp nhận resource đã bị thay đổi bên ngoài, invariant vẫn bị phá vỡ.

Enforcement nên phân lớp:
1. Portal/CLI: giải thích trước khi submit.
2. Self-service API: validate và trả policy decision.
3. Workflow/orchestrator: kiểm tra lại trước operation có side effect.
4. Provider adapter: kiểm tra precondition và mapping trước khi gọi provider.
5. Admission/runtime control: bảo vệ resource khi có thay đổi ngoài IDP.
6. Audit/continuous evaluation: phát hiện drift sau khi resource đã tồn tại.

Mỗi lớp cần có trách nhiệm rõ. Không phải rule nào cũng cần lặp nguyên vẹn ở mọi lớp, nhưng đường đi tới resource phải có một enforcement point có thẩm quyền và có thể kiểm chứng.

## 9. Controlled exception và break-glass

Từ “non-overridable” cần được dùng chính xác. Nếu một điều kiện có thể được waiver theo quy trình, đó là mandatory rule có controlled exception, không phải invariant tuyệt đối. Nếu một điều kiện thật sự không có ngoại lệ, hệ thống phải từ chối cả request thông thường lẫn yêu cầu break-glass vi phạm điều kiện đó.

### 9.1. Khi nào có thể định nghĩa controlled exception

Một số yêu cầu có thể cho phép ngoại lệ vì bối cảnh:
- Legacy service cần một khoảng chuyển tiếp để thay dependency.
- Region dự phòng chưa hỗ trợ đầy đủ capability tương đương.
- Một incident cần tạm thời tăng quota hoặc thay đổi routing.
- Một workload cần profile đặc biệt đã được risk owner đánh giá.

Ngoại lệ phải được policy định nghĩa trước. Không tạo exception chỉ vì người dùng có role cao hoặc gửi một cờ tùy ý trong request.

### 9.2. Trường thông tin của exception

| Trường | Yêu cầu |
|---|---|
| Exception ID | Định danh duy nhất |
| Policy ID/version | Rule mà exception tham chiếu |
| Subject/scope | Service, resource, tenant và environment cụ thể |
| Justification | Lý do và tác động nếu không cấp |
| Risk assessment | Threat, impact và residual risk |
| Compensating controls | Biện pháp giảm rủi ro |
| Approver | Authority được policy chỉ định |
| Start/end time | Thời gian có hiệu lực và tự hết hạn |
| Owner | Người chịu trách nhiệm thực hiện migration hoặc khắc phục |
| Review condition | Điều kiện thu hồi sớm |
| Evidence | Ticket, approval, test và audit reference |

Exception cần được cấp theo resource và thời hạn tối thiểu cần thiết. Không dùng một waiver toàn team nếu chỉ một service bị ảnh hưởng.

### 9.3. Break-glass là đường vận hành khẩn cấp có kiểm soát

Break-glass có thể cho phép một principal thực hiện action khẩn cấp khi workflow bình thường không khả dụng. Cơ chế này cần:
- Identity mạnh và xác thực bổ sung.
- Scope hẹp và thời hạn ngắn.
- Justification và incident ID.
- Dual control hoặc approval nếu tình huống cho phép.
- Audit độc lập và cảnh báo.
- Credential tự hết hạn hoặc được revoke sau action.
- Post-incident review.
- Xác nhận action không vi phạm invariant tuyệt đối.

Break-glass không đồng nghĩa với superuser được phép làm mọi việc. Nó có thể thay đổi quy trình approval hoặc cấp quyền tạm thời trong phạm vi được policy cho phép, nhưng không tự động vô hiệu hóa hard guardrail.

### 9.4. Nếu tổ chức cần thay đổi chính hard guardrail

Đây là thay đổi policy, không phải override runtime. Cần quy trình governance riêng:
1. Policy owner nêu lý do và phạm vi.
2. Security/compliance hoặc authority liên quan đánh giá.
3. Xác định impact và consumer bị ảnh hưởng.
4. Viết policy version mới và test.
5. Review/approve theo separation of duties.
6. Rollout có kế hoạch.
7. Giữ lịch sử version và effective date.
8. Đánh giá lại resource hiện hữu.

Nếu rule bắt nguồn từ luật, hợp đồng hoặc yêu cầu an toàn không thể miễn trừ, quy trình governance cũng không được phép tạo phiên bản vi phạm.

## 10. Ví dụ policy-as-code cho IDP

Policy-as-code giúp rule có thể review, test, version và triển khai nhất quán. Ví dụ dưới đây minh họa cách biểu diễn default riêng với guardrail.

### 10.1. Khai báo policy record

~~~yaml
apiVersion: platform.example.internal/v1
kind: PlatformPolicy
metadata:
  id: production-database-network
  version: 3
  owner: platform-security
spec:
  scope:
    environments:
      - production
    resourceTypes:
      - database
  defaults:
    networkExposure:
      value: private
      overridable: true
      overrideRoles:
        - service-owner
      allowedValues:
        - private
        - internal
  guardrails:
    - id: no-public-production-database
      type: non-overridable
      field: networkExposure
      forbiddenValues:
        - public
      effect: deny
      reasonCode: POLICY_PUBLIC_DATABASE_DENIED
  audit:
    recordDecision: true
    includePolicyVersion: true
~~~

Trong ví dụ, private là default và có thể được đổi sang internal bởi service owner. Guardrail cấm public ở production database luôn được đánh giá. Nếu tổ chức không muốn cho phép internal, allowlist của default có thể chỉ gồm private; hard deny vẫn cần tồn tại nếu policy phải cấm public bất kể đường cấu hình.

### 10.2. Pseudocode cho evaluation

~~~text
function evaluateProvisioning(request, principal, context):
    identity = authenticate(principal)
    if identity is invalid:
        return deny("AUTHENTICATION_REQUIRED")

    policySet = loadVerifiedPolicy(context.scope)
    if policySet is unavailable:
        return deny("POLICY_EVALUATION_UNAVAILABLE")

    effectiveConfig = resolveDefaults(
        request.config,
        policySet.defaults,
        principal,
        context
    )

    validateSchema(effectiveConfig)
    validateAllowedValues(effectiveConfig, policySet.constraints)

    for rule in policySet.nonOverridableRules:
        if rule.appliesTo(context, effectiveConfig):
            if rule.isViolated(effectiveConfig):
                return deny(rule.reasonCode, rule.id, policySet.version)

    authorize(principal, request.action, context)
    evaluateQuotaAndCapacity(effectiveConfig, context)

    return allow(effectiveConfig, policySet.version)
~~~

Pseudocode này chỉ minh họa thứ tự xử lý. Implementation thực tế cần xác minh signature của policy bundle, bảo vệ context khỏi giả mạo và thực hiện authorization/quota theo contract riêng.

### 10.3. Ví dụ rule dạng Rego

~~~rego
package idp.production.database

default allow := false

allow if {
    input.resource.type == "database"
    input.environment != "production"
}

allow if {
    input.resource.type == "database"
    input.environment == "production"
    input.config.network_exposure != "public"
    input.config.encryption.enabled == true
    input.config.encryption.key_id in data.approved_key_ids
}

deny_reason := "POLICY_PUBLIC_DATABASE_DENIED" if {
    input.resource.type == "database"
    input.environment == "production"
    input.config.network_exposure == "public"
}
~~~

Đây là ví dụ rút gọn để minh họa ý tưởng. Trong policy package thực tế, cần xử lý input thiếu, kiểu dữ liệu, unknown value, policy version và rule composition đầy đủ. Một rule cho phép phải luôn được đánh giá cùng các hard deny áp dụng; không để nhánh allow tổng quát ghi đè deny.

### 10.4. Policy decision response

API nên trả decision có cấu trúc:

~~~json
{
  "decision": "DENY",
  "reasonCode": "POLICY_PUBLIC_DATABASE_DENIED",
  "policy": {
    "id": "production-database-network",
    "version": 3
  },
  "field": "networkExposure",
  "requestedValue": "public",
  "effectiveValue": "public",
  "message": "Production database cannot use public network exposure.",
  "remediation": "Choose private or an approved internal endpoint."
}
~~~

Response nên có reason code ổn định cho automation và message dễ hiểu cho developer. Không trả chi tiết nội bộ nhạy cảm như policy source, secret, key material hoặc thông tin tenant khác.

## 11. Trải nghiệm developer: giải thích rõ điều chỉnh được và điều bắt buộc

Policy chỉ có tác dụng khi developer hiểu cách dùng. Portal và CLI cần cho thấy sự khác nhau ngay lúc cấu hình.

### 11.1. Hiển thị trạng thái của từng field

Một field có thể mang một trong các nhãn:
- **Default:** giá trị được điền sẵn; có thể thay đổi theo policy.
- **Constrained:** có thể thay đổi trong range hoặc allowlist.
- **Required:** bắt buộc phải cung cấp hoặc bật.
- **Locked:** giá trị không được consumer thay đổi; cần giải thích lý do và owner.
- **Denied:** giá trị request bị policy từ chối.
- **Exception approved:** có exception được cấp cho scope và thời hạn cụ thể.

Nhãn phải phản ánh semantics từ policy engine, không được hardcode riêng trong UI.

### 11.2. Hiển thị nguồn giá trị

Ví dụ:
- Replicas: 2 — default từ platform profile.
- Storage class: encrypted-standard — default từ team profile.
- Region: ap-southeast-1 — được chọn từ approved region list.
- Encryption: enabled — bắt buộc theo data classification.
- Network exposure: private — default; internal được phép; public bị cấm ở production database.

Developer cần biết một field bị khóa vì policy nào và ai là owner để hỏi khi có vướng mắc.

### 11.3. Giải thích cách sửa request

Khi request bị deny, thông báo nên gồm:
- Giá trị đang bị từ chối.
- Policy ID/version và reason code.
- Phạm vi áp dụng.
- Giá trị hoặc hành động hợp lệ.
- Hướng dẫn migration hoặc tài liệu.
- Support owner hoặc workflow cần dùng.

Không chỉ trả “Forbidden” hoặc “Policy violation”. Một lỗi chung khiến developer không phân biệt được lỗi cấu hình, thiếu quyền, quota hay hard guardrail.

### 11.4. Không để UI giả định policy

Portal có thể cache schema hoặc default để hiển thị nhanh, nhưng quyết định cuối phải dựa trên policy version có thẩm quyền. Khi policy thay đổi giữa lúc mở form và submit:
- API trả policy version hiện hành.
- Request được đánh giá lại.
- Nếu default đổi, trả effective value mới hoặc yêu cầu xác nhận theo mức ảnh hưởng.
- Nếu hard guardrail mới áp dụng, deny request vi phạm.
- UI hiển thị thay đổi và hướng dẫn tiếp theo.

## 12. Enforce nhất quán qua các đường tạo resource

Một IDP thường có nhiều entry point: portal, CLI, API, GitOps, CI/CD, controller và automation. Hard guardrail phải có hiệu lực bất kể entry point.

### 12.1. Portal và CLI

Dùng schema và policy metadata để validate sớm. Đây là lớp giúp giảm lỗi và cải thiện feedback, nhưng không thay thế enforcement ở backend.

### 12.2. Self-service API

API phải:
- Xác thực principal và tenant context.
- Không tin scope/owner do client tự khai nếu có nguồn authoritative.
- Resolve default.
- Evaluate guardrail.
- Authorize action.
- Check quota/capacity.
- Ghi decision và policy version.
- Chỉ tạo operation khi tất cả gate bắt buộc đạt.

### 12.3. GitOps và CI/CD

Pipeline cần kiểm tra manifest bằng policy bundle tương ứng. Kết quả phải gắn với commit, artifact digest, environment và policy version. Nếu deployment được áp dụng sau một khoảng chờ, policy cần được đánh giá lại tại thời điểm admission để tránh dùng decision đã cũ.

### 12.4. Controller và provider adapter

Controller phải kiểm tra lại desired state trước mutation. Provider adapter cần validate resource identity, scope, idempotency và precondition. Nếu resource được tạo trực tiếp ngoài IDP, admission policy hoặc periodic scan cần phát hiện vi phạm.

### 12.5. Runtime enforcement

Một số invariant chỉ có thể bảo vệ sau khi resource tồn tại:
- Network policy và segmentation.
- Admission control cho privileged workload.
- IAM boundary và secret access.
- Encryption configuration.
- Audit và telemetry continuity.

Provisioning-time validation không thay thế runtime enforcement khi resource có thể thay đổi ngoài workflow.

### 12.6. Continuous compliance

Periodic evaluation so sánh observed state với hard guardrail. Khi phát hiện drift:
1. Tạo finding có resource ID và evidence.
2. Xác định owner.
3. Phân loại severity.
4. Chặn action tiếp theo nếu cần.
5. Tạo remediation task hoặc quarantine theo policy.
6. Xác minh trạng thái sau xử lý.
7. Đóng finding khi evidence đạt.

Không tự động xóa resource production chỉ vì một scan thấy sai khác. Chọn remediation theo risk, data impact và recovery path.

### 12.7. Sơ đồ luồng policy decision

~~~mermaid
flowchart TD
    REQ[Portal / CLI / API / GitOps] --> AUTH[Authenticate principal and context]
    AUTH --> LOAD[Load verified policy version]
    LOAD --> DEFAULT[Resolve safe defaults]
    DEFAULT --> SCHEMA[Validate schema and allowed values]
    SCHEMA --> GUARD{Any applicable hard guardrail violated?}
    GUARD -->|Yes| DENY[Deny with reason code and audit]
    GUARD -->|No| AUTHZ[Authorize action]
    AUTHZ --> LIMITS[Check quota and capacity]
    LIMITS -->|Fail| BLOCK[Return quota or capacity result]
    LIMITS -->|Pass| EXEC[Create controlled operation]
    EXEC --> PROVIDER[Provider adapter / admission]
    PROVIDER --> OBS[Observe and continuously evaluate]
    OBS --> DRIFT{Guardrail drift?}
    DRIFT -->|Yes| FINDING[Create finding and remediation workflow]
    OBS -->|No| DONE[Record compliant state]
~~~

## 13. Versioning và thay đổi policy

Policy là một phần của platform contract. Thay đổi policy có thể ảnh hưởng hàng trăm service, nên cần versioning, compatibility và rollout.

### 13.1. Version policy

Mỗi decision nên ghi:
- Policy ID.
- Policy version hoặc immutable bundle digest.
- Evaluation timestamp.
- Principal và scope.
- Request/resource identity.
- Decision và reason code.
- Effective config hash.
- Exception ID nếu có.
- Evaluator version.

Không chỉ ghi tên policy. Nếu nội dung policy thay đổi nhưng ID giữ nguyên, cần version hoặc digest để tái dựng quyết định lịch sử.

### 13.2. Thay đổi default

Đổi default thường ảnh hưởng request mới. Cần xác định:
- Giá trị cũ và mới.
- Lý do.
- Nhóm consumer.
- Ngày hiệu lực.
- Cách pin version.
- Migration nếu muốn áp dụng cho workload hiện hữu.
- Cách rollback nếu default mới gây vấn đề.

Không sửa resource hiện hữu chỉ vì template default đã thay đổi, trừ khi có migration plan và approval riêng.

### 13.3. Thay đổi hard guardrail

Hard guardrail mới có thể làm request đang hợp lệ trở thành không hợp lệ. Trước enforcement:
- Chạy impact analysis trên inventory.
- Xác định resource hiện hữu bị ảnh hưởng.
- Có warning hoặc audit-only phase nếu risk cho phép.
- Chuẩn bị migration và exception workflow nếu rule có controlled exception.
- Chọn enforcement date.
- Thông báo owner và support.
- Theo dõi violation sau rollout.

Nếu có rủi ro bảo mật nghiêm trọng, policy có thể cần enforcement ngay. Khi đó phải xác định containment và remediation path tương ứng.

### 13.4. Policy bundle và cache

Policy bundle cần được ký hoặc xác thực integrity, phân phối có version và hỗ trợ rollback. Cache cần có TTL, invalidation và hành vi khi không tải được policy mới. Không cho service tiếp tục dùng một bundle không xác thực chỉ vì cache đã hết hạn.

## 14. Kiểm thử policy và kiểm soát regression

Policy test phải chứng minh cả đường cho phép và đường từ chối. Một test chỉ kiểm tra request hợp lệ không chứng minh hard guardrail không thể bị bypass.

### 14.1. Test matrix

| Test case | Input | Kết quả mong đợi |
|---|---|---|
| Không khai báo field có default | Replica không được gửi | Áp dụng platform/team default |
| Override default hợp lệ | Replica trong allowed range | Cho phép và ghi source |
| Override vượt range | Replica ngoài allowed range | Reject hoặc xử lý theo constrained policy |
| Hard guardrail violation | Production DB yêu cầu public | Deny |
| Lower scope cho phép, upper guardrail cấm | Team config cho public | Deny |
| Template fork bỏ default | Không có field | Default được resolve từ policy |
| Template fork bỏ guardrail metadata | Public DB | Backend vẫn deny |
| Gọi API trực tiếp | Bỏ qua portal | Cùng policy decision |
| GitOps apply | Manifest vi phạm | Admission/pipeline deny |
| Policy engine unavailable | Request tạo resource nhạy cảm | Fail closed theo action class |
| Exception hết hạn | Request dùng waiver cũ | Deny hoặc yêu cầu exception mới |
| Policy version đổi giữa submit và execution | Decision cũ | Re-evaluate theo policy hiện hành |
| Context thiếu hoặc không đáng tin | Không xác định environment | Không suy diễn sang scope ít nghiêm ngặt hơn |
| Resource drift sau provision | Public endpoint xuất hiện | Finding và remediation workflow |

### 14.2. Test theo cấp độ

- Unit test cho từng rule và predicate.
- Policy composition test cho precedence và conflict.
- Contract test giữa API và policy engine.
- Integration test qua portal, CLI, GitOps và provider adapter.
- Negative test cho bypass attempt.
- Regression test trên policy bundle mới.
- Shadow evaluation trên inventory hiện hữu.
- Runtime conformance test sau deployment.

### 14.3. Property và invariant tests

Có thể kiểm tra các thuộc tính tổng quát:
- Thay đổi default không thể làm hard deny biến mất.
- Hạ scope từ organization xuống team không thể nới allowlist bắt buộc.
- Thêm một hard deny áp dụng không thể biến decision deny thành allow.
- Request thiếu context không được mặc định sang môi trường ít hạn chế hơn.
- Expired exception không được tiếp tục có hiệu lực.
- Mọi decision production đều gắn policy version.
- Mọi mutation nhạy cảm đều có authorization và audit.

### 14.4. Kiểm thử bypass

Thử các đường:
- Xóa hoặc đổi annotation.
- Gửi thêm field không có trong schema.
- Gửi override flag.
- Dùng service account khác.
- Fork template.
- Gọi provider API trực tiếp.
- Dùng stale policy bundle.
- Replay request cũ.
- Chạy controller từ region cũ.
- Thay context tenant hoặc environment.

Kết quả phải cho thấy hard guardrail vẫn được thực thi ở lớp có thẩm quyền.

## 15. Governance và trách nhiệm

Mỗi policy cần owner chịu trách nhiệm về semantics, không chỉ người viết rule.

| Vai trò | Trách nhiệm |
|---|---|
| Platform product owner | Xác định trải nghiệm default và nhu cầu self-service |
| Platform engineering | Xây policy engine, integration và effective configuration |
| Security owner | Định nghĩa security guardrail và threat rationale |
| Compliance/data owner | Xác định requirement theo regulation và data classification |
| Domain owner | Thiết lập profile/constraint trong phạm vi domain |
| Team/service owner | Chọn cấu hình hợp lệ và chịu trách nhiệm resource |
| Policy reviewer | Review logic, scope, test và impact |
| Approver | Duyệt policy change hoặc controlled exception |
| Auditor | Kiểm tra evidence, version và separation of duties |

### 15.1. Separation of duties

Người tạo policy change không nên tự phê duyệt thay đổi có impact cao. Người vận hành không được tự cấp exception cho resource mình sở hữu nếu policy yêu cầu independent approval. Quyền sửa policy catalog cần khác quyền submit request tạo resource.

### 15.2. Review định kỳ

Review policy để:
- Xác định default nào không còn phù hợp.
- Tìm hard guardrail không có owner.
- Xác định rule trùng lặp hoặc xung đột.
- Kiểm tra exception quá hạn.
- Đo false positive và false negative.
- Kiểm tra consumer còn dùng policy version cũ.
- Cập nhật tài liệu và test.

### 15.3. Evidence và audit

Audit record cần đủ để trả lời:
- Ai gửi request?
- Context và scope nào được sử dụng?
- Default nào được áp dụng?
- Giá trị nào được override và bởi ai?
- Policy version nào được đánh giá?
- Hard guardrail nào áp dụng?
- Decision là allow, deny hay exception?
- Operation nào được thực thi?
- Resource thực tế có khớp decision không?

Giữ evidence theo retention policy, giới hạn truy cập và tránh lưu secret value.

## 16. Ví dụ end-to-end: tạo service production

Một team tạo service tên orders-api từ golden path. Request có runtime profile, replica count, database và network exposure.

### 16.1. Safe defaults

Nếu team không khai báo:
- Runtime profile dùng bản hardened hiện hành.
- Replica count là 2.
- Database storage dùng encrypted-standard.
- Network exposure là private.
- Workload identity được bật.
- Logging và metrics baseline được cấu hình.
- Owner và cost center được lấy từ service catalog/team profile.

Team có thể đổi replica thành 4, chọn storage profile khác trong allowlist hoặc tăng resource size nếu quota/capacity cho phép.

### 16.2. Hard guardrails

Với production:
- Database không được public.
- Encryption phải bật và dùng key được phê duyệt.
- Workload không được truy cập secret ngoài tenant.
- Service phải có owner và environment hợp lệ.
- Artifact phải có provenance theo policy.
- Network route phải tuân thủ segmentation.
- Audit cho thay đổi quyền phải được ghi.

### 16.3. Request vi phạm

Team submit request với database public. Portal có thể cảnh báo trước, nhưng API vẫn đánh giá policy. Policy engine trả deny với reason code và remediation: chọn private endpoint hoặc internal endpoint đã được phê duyệt.

Nếu team thực sự cần public-facing API, họ có thể tạo ingress qua gateway pattern đã được platform phê duyệt. Điều này là một đường triển khai đáp ứng guardrail, không phải waiver cho database public.

### 16.4. Sau khi provision

Controller và runtime admission tiếp tục bảo vệ network, identity và encryption. Periodic scan phát hiện nếu ai đó thay đổi endpoint ngoài IDP. Finding được gắn service owner, evidence và remediation workflow.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal as IDP portal
    participant API as Self-service API
    participant Policy as Policy engine
    participant Workflow as Provisioning workflow
    participant Provider as Cloud provider

    Dev->>Portal: Select golden path and configure service
    Portal-->>Dev: Show defaults and locked requirements
    Dev->>API: Submit orders-api request
    API->>Policy: Resolve defaults and evaluate guardrails
    Policy-->>API: Effective config and decision
    alt Request complies
        API->>Workflow: Create approved operation
        Workflow->>Provider: Provision resources
        Provider-->>Workflow: Resource IDs and status
        Workflow-->>Dev: Service ready with evidence
    else Hard guardrail violated
        API-->>Dev: Deny with policy ID and remediation
    end
~~~

## 17. Các anti-pattern thường gặp

### 17.1. Dùng template làm enforcement duy nhất

Template có thể bị fork hoặc sửa. Enforcement phải nằm trong backend, admission hoặc provider boundary có thẩm quyền.

### 17.2. Dùng role admin để bypass mọi policy

Admin role thường có phạm vi quá rộng và không tạo audit đủ rõ. Tách quyền vận hành, policy governance và exception approval.

### 17.3. Một precedence áp dụng cho tất cả

Nearest-wins có thể hợp lý cho default nhưng phá vỡ hard guardrail. Dùng composition theo semantics.

### 17.4. Không hiển thị nguồn của effective value

Developer không biết tại sao giá trị thay đổi và không thể tự sửa request. Trả về source, policy version và reason.

### 17.5. Im lặng clamp mọi giá trị

Nếu user yêu cầu 10 replica nhưng hệ thống tự đổi thành 4, UI phải nói rõ. Với hành động có impact, reject rõ ràng có thể an toàn hơn silent mutation.

### 17.6. Coi mọi mandatory rule là tuyệt đối

Một requirement có controlled exception phải có workflow và semantics rõ. Gọi nó non-overridable trong tài liệu nhưng cho phép waiver không audit sẽ gây hiểu sai.

### 17.7. Dùng exception không có expiry

Waiver không thời hạn trở thành cấu hình lâu dài ngoài policy. Exception cần owner, expiry, review và compensating control.

### 17.8. Chỉ đánh giá policy lúc submit

Policy có thể đổi trước khi execution hoặc resource có thể drift sau provisioning. Re-evaluate trước mutation và continuous evaluation sau đó.

### 17.9. Không phân biệt policy deny và quota

Developer bị hướng dẫn sai nếu thông báo quota hết khi thực tế là hard guardrail. Dùng reason code riêng.

### 17.10. Policy engine lỗi nhưng vẫn cho phép mọi action

Fail-open có thể biến outage của policy service thành bypass. Phân loại action và chọn degraded behavior có chủ đích.

### 17.11. Không kiểm thử đường bypass

Một rule chỉ được test qua portal có thể bị bypass bằng API hoặc GitOps. Test mọi entry point và provider path.

### 17.12. Không có owner cho policy

Khi policy gây blocker, không ai có thẩm quyền giải thích hoặc sửa. Mỗi policy phải có owner và support route.

## 18. Lộ trình triển khai trong IDP

1. **Kiểm kê policy hiện tại:** thu thập default, recommendation, mandatory rule và guardrail.
2. **Phân loại semantics:** xác định policy nào override được, constrained hay non-overridable.
3. **Gán owner và scope:** organization, platform, domain, team, service và environment.
4. **Chuẩn hóa policy schema:** ID, version, predicate, default, constraint, enforcement, evidence.
5. **Định nghĩa precedence:** default inheritance riêng với constraint inheritance.
6. **Xây conflict resolution:** deny-overrides, constraint intersection và unsatisfiable result.
7. **Xây effective configuration:** trả giá trị cuối cùng cùng source và policy version.
8. **Tích hợp policy engine:** API, workflow, provider adapter, admission và CI/CD.
9. **Xây exception workflow:** chỉ cho policy được định nghĩa có controlled exception.
10. **Tạo test matrix:** positive, negative, conflict, bypass và stale-context.
11. **Rollout theo giai đoạn:** shadow, warning, enforcement và monitoring.
12. **Tích hợp portal/CLI:** hiển thị default, constrained, required, locked và remediation.
13. **Thiết lập audit và dashboard:** policy decision, override, exception, violation và drift.
14. **Review định kỳ:** false positive, policy age, exception expiry và default quality.

Nên bắt đầu với một domain có rủi ro rõ như network exposure hoặc encryption. Chuẩn hóa default và hard guardrail, tích hợp vào API và provider adapter, kiểm thử đường bypass, sau đó mở rộng sang identity, runtime, data classification và multi-tenant isolation.

## 19. Checklist thiết kế và vận hành policy

### Trước khi công bố policy

- [ ] Policy có ID, owner, scope và version.
- [ ] Semantics được phân loại rõ: recommendation, default, constrained, mandatory hoặc non-overridable.
- [ ] Predicate và resource scope có thể kiểm tra.
- [ ] Default có source, precedence và override capability.
- [ ] Hard guardrail có invariant và reason code.
- [ ] Controlled exception được phân biệt với hard guardrail tuyệt đối.
- [ ] Conflict resolution được định nghĩa.
- [ ] Effective configuration có thể giải thích.
- [ ] Enforcement point được xác định.
- [ ] Test positive, negative và bypass đã có.
- [ ] Documentation nêu cách sửa request và support owner.

### Khi triển khai

- [ ] Policy bundle có integrity/version verification.
- [ ] Portal, CLI, API, GitOps và provider path nhất quán.
- [ ] Request context và tenant identity đến từ nguồn đáng tin.
- [ ] Hard deny không thể bị lower-scope config ghi đè.
- [ ] Policy engine unavailable có degraded behavior rõ.
- [ ] Policy decision và effective value được audit.
- [ ] Stale decision được re-evaluate trước mutation.

### Khi vận hành

- [ ] Theo dõi deny, warning, override và exception.
- [ ] Review exception trước expiry.
- [ ] Theo dõi resource drift sau provisioning.
- [ ] Có owner xử lý false positive và policy conflict.
- [ ] Policy version cũ được deprecate có kế hoạch.
- [ ] Thay đổi default không tự động sửa workload hiện hữu.
- [ ] Hard guardrail mới có impact analysis và rollout plan.
- [ ] Evidence được giữ theo retention và access policy.

## 20. Nguyên tắc thực hành

- Dùng safe default để tạo cấu hình ban đầu tốt cho phần lớn workload.
- Dùng hard guardrail để giữ invariant về bảo mật, tuân thủ, tenant isolation và vận hành.
- Phân biệt default value với allowed range và mandatory condition.
- Không dùng một precedence duy nhất cho mọi loại policy.
- Cho phép tầng thấp override default chỉ trong phạm vi được công bố.
- Kế thừa constraint theo hướng siết chặt; không cho team/service nới hard guardrail.
- Dùng deny-overrides cho hard deny áp dụng.
- Không tin override flag hoặc policy metadata do request gửi lên.
- Enforce ở backend và provider boundary; UI chỉ giúp feedback sớm.
- Phân biệt hard guardrail tuyệt đối với mandatory rule có controlled exception.
- Break-glass không phải superuser bypass; phải có scope, thời hạn, audit và post-review.
- Trả về effective value, policy version, source và reason code.
- Test cả portal, CLI, API, GitOps, controller và provider path.
- Theo dõi drift và re-evaluate policy trước mutation.
- Gán owner cho policy, exception và remediation.

Phân biệt mặc định an toàn với quy tắc bắt buộc không được ghi đè giúp IDP vừa duy trì khả năng tự phục vụ vừa giữ được các invariant quan trọng. Safe default giảm quyết định lặp lại và có thể được thay đổi trong phạm vi cho phép; hard guardrail được đánh giá độc lập và chặn mọi cấu hình vi phạm. Khi policy có semantics rõ, precedence đúng, enforcement ở nơi có thẩm quyền, exception được quản trị và decision có evidence, các team có thể linh hoạt theo nhu cầu mà vẫn hoạt động trong ranh giới chung của nền tảng.


