# Policy Administration Point (PAP): quản trị chính sách phân quyền

Khi một doanh nghiệp yêu cầu: “Từ tuần tới, nhân viên chỉ được duyệt hóa đơn thuộc tenant của mình, không được tự duyệt hóa đơn do chính mình tạo, và hóa đơn đã thanh toán phải bị khóa”, ai sẽ định nghĩa, kiểm tra, phê duyệt và đưa những quy tắc đó vào hệ thống?

Đó là bài toán của **Policy Administration Point (PAP)**: thành phần hoặc quy trình chịu trách nhiệm **quản trị vòng đời chính sách authorization**. PAP giúp chuyển yêu cầu nghiệp vụ và bảo mật thành các chính sách có thể kiểm soát, công bố, theo dõi phiên bản và thay đổi an toàn. PAP thường quản lý **policy**; **Policy Decision Point (PDP)** đánh giá policy đối với yêu cầu cụ thể; **Policy Enforcement Point (PEP)** thực thi kết quả; **Policy Information Point (PIP)** cung cấp thuộc tính để đánh giá.

Bài học thuộc chương **PEP PDP PAP PIP** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Trọng tâm là thiết kế PAP cho phân quyền theo **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant, cũng như cách duy trì chất lượng chính sách qua quản lý phiên bản, kiểm toán và kiểm thử.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích vai trò của PAP và phân biệt rõ với PDP, PEP và PIP.
2. Mô tả vòng đời policy: đề xuất, soạn thảo, kiểm tra, phê duyệt, phát hành, kích hoạt, giám sát, thu hồi và khôi phục.
3. Thiết kế metadata và nguyên tắc quản lý policy: chủ sở hữu, phạm vi, version, action/resource, điều kiện, mức ưu tiên, hiệu lực.
4. Xác định những thay đổi RBAC, ABAC, tenant hoặc quyền cấp đối tượng nào thuộc trách nhiệm quản trị policy.
5. Thiết kế kiểm soát truy cập **cho chính PAP**, tránh cấp quyền sửa policy production quá rộng.
6. Phân tích cách PDP nhận phiên bản mới, ảnh hưởng của cache và hành vi khi kho chính sách gặp sự cố.
7. Xây dựng ca kiểm thử policy trước và sau phát hành, gồm truy cập chéo tenant, xung đột Permit/Deny và quyền bị thu hồi.

## 2. PAP là gì?

**Policy Administration Point** là nơi các chính sách kiểm soát truy cập được **tạo, duy trì và quản lý**. Tùy hệ thống, PAP có thể là:

- Giao diện quản trị quyền và quy tắc;
- Dự án chứa file policy được kiểm soát bằng Git;
- Dịch vụ quản lý, kiểm duyệt và xuất bản policy;
- Quy trình kết hợp người phụ trách, công cụ kiểm thử và kho lưu các phiên bản.

PAP là một **vai trò kiến trúc**, không bắt buộc là một microservice độc lập. Ở hệ thống nhỏ, PAP có thể là cấu hình policy trong repository đi qua code review và CI. Ở hệ thống lớn, PAP có thể là dịch vụ riêng với quản lý thay đổi, phê duyệt, phân quyền người quản trị và phát hành theo tenant.

PAP thường xử lý những câu hỏi:

- Ai được viết hoặc thay đổi policy nào?
- Một rule áp dụng cho loại subject, action, resource và tenant nào?
- Điều kiện nào đưa ra Permit hoặc Deny?
- Thay đổi có mâu thuẫn với policy nền tảng hay mở rộng quyền ngoài dự kiến không?
- Ai đã phê duyệt phiên bản, khi nào có hiệu lực và cách trở lại phiên bản trước?
- Những PDP/PEP nào đã nhận phiên bản mới, và quyết định có thống nhất không?

### PAP chịu trách nhiệm điều gì, không chịu trách nhiệm điều gì?

| Thành phần | Trách nhiệm chính | Ví dụ với hóa đơn |
|---|---|---|
| **PAP** | Tạo, rà soát, phê duyệt, phiên bản hóa và phân phối policy | Công bố rule “không được tự duyệt hóa đơn mình tạo” |
| **PDP** | Đánh giá request dựa trên policy và thuộc tính được cung cấp | Trả Deny vì principal là người tạo hóa đơn |
| **PEP** | Chặn hoặc thực hiện hành động theo quyết định cuối cùng | API không chạy UPDATE khi PDP trả Deny |
| **PIP** | Cung cấp thuộc tính cần thiết và đáng tin cậy | Lấy creatorId, tenantId, status và membership |
| **Policy repository/store** | Lưu bản policy hoặc phiên bản đã phát hành | Giữ policy v12 và v13; pointer phiên bản active |

**PAP không trực tiếp thay PDP đánh giá từng request.** Nó tạo và phân phối các quy tắc mà PDP dùng để quyết định. **PAP cũng không thay PEP**, vì rule có hoàn chỉnh đến đâu vẫn vô ích nếu API không thực thi Deny.

Không phải mọi hệ thống dùng đúng các tên gọi này; chức năng có thể gộp trong cùng một ứng dụng. Điều cần giữ là **phân định trách nhiệm** để thay policy có kiểm soát và quyết định được thực thi thống nhất.

## 3. PAP nằm ở đâu trong luồng authorization?

Có hai luồng khác nhau: **luồng quản trị policy** và **luồng xử lý request đang chạy**.

### 3.1. Luồng quản trị (control plane)

~~~mermaid
flowchart LR
    A["Người có quyền quản trị"] --> B["PAP: soạn / cập nhật policy"]
    B --> C["Kiểm tra cú pháp, logic và test"]
    C --> D{"Review và phê duyệt?"}
    D -- "Không" --> E["Trả về bản nháp"]
    E --> B
    D -- "Có" --> F["Policy store: phiên bản bất biến"]
    F --> G["Phát hành và kích hoạt phiên bản"]
    G --> H["PDP nhận policy đã phát hành"]
~~~

Đây là luồng **thay đổi quy tắc**. Nó có thể diễn ra hàng giờ hoặc hàng ngày, cần audit theo người sửa, chênh lệch phiên bản, người duyệt và thời điểm kích hoạt.

### 3.2. Luồng quyết định truy cập (data plane)

~~~mermaid
sequenceDiagram
    participant C as Client/Workload
    participant E as PEP: API/Service
    participant D as PDP
    participant I as PIP: nguồn thuộc tính
    participant R as Kho tài nguyên

    C->>E: Yêu cầu action trên resource
    E->>E: AuthN, tạo principal tin cậy
    E->>D: Check(subject, action, resource, context)
    D->>I: Lấy thuộc tính nếu cần
    I-->>D: Tenant, owner, role, trạng thái
    D->>D: Đánh giá policy đã phát hành
    D-->>E: Permit / Deny / trạng thái lỗi
    alt Permit hợp lệ
        E->>R: Thực thi action trong phạm vi được phép
        R-->>E: Kết quả
        E-->>C: Response phù hợp
    else Không có Permit hợp lệ
        E-->>C: Từ chối hoặc lỗi có kiểm soát
    end
~~~

PDP có thể tải policy đã phát hành từ policy store, từ bản sao cục bộ hoặc qua gói cấu hình do PAP phân phối. **PAP không nhất thiết nằm trên đường xử lý nóng của mỗi request**. Nhờ đó, hệ thống có thể tách hiệu năng xử lý API khỏi giao diện quản trị, nhưng phải giải quyết bài toán phiên bản và dữ liệu cũ.

### Ví dụ xuyên suốt

Trong hệ thống hóa đơn multi-tenant:

- **Subject:** User U-17, thành viên T-ALPHA, có permission invoice:approve:tenant.
- **Action:** invoice:approve.
- **Resource:** Invoice I-500, tenant T-ALPHA, createdBy=U-17, status=pending.
- **Context:** Tenant đã xác minh, môi trường production, chính sách đang áp dụng.

PAP công bố policy yêu cầu cùng tenant, có quyền duyệt, trạng thái pending và **không phải người tạo**. PDP đánh giá U-17 đang tự duyệt hóa đơn của mình nên trả **Deny**. PEP chặn việc cập nhật và ghi audit. PIP có thể là nguồn cung cấp createdBy/status/membership, tùy cách triển khai.

## 4. Một policy được PAP quản lý gồm những gì?

Một policy muốn quản trị tốt cần có **ngữ nghĩa quyền** và **metadata vận hành**. Tên trường phụ thuộc framework; ví dụ dưới đây là mẫu khái niệm, không phải cú pháp chuẩn dùng trực tiếp cho mọi policy engine.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **policyId** | Định danh logic ổn định của chính sách | invoice-approval |
| **version** | Phiên bản bất biến hoặc hash nội dung | v13 |
| **owner** | Nhóm/người có trách nhiệm nghiệp vụ | Billing Security |
| **target** | Subject/action/resource/tenant mà policy áp dụng | invoice:approve trên Invoice |
| **effect** | Permit hoặc Deny của rule phù hợp | Deny nếu người tạo tự duyệt |
| **conditions** | Điều kiện theo role, owner, status, quan hệ, context | status=pending, sameTenant |
| **combining algorithm** | Quy tắc kết hợp khi nhiều rule cùng áp dụng | Deny-overrides |
| **effective scope** | Môi trường, tenant, thời điểm và phạm vi áp dụng | Production, các tenant hỗ trợ |
| **metadata kiểm soát** | Reviewers, test kết quả, trạng thái và thời gian phát hành | approved / 2026-11-28 |

**Policy** khác với **dữ liệu thuộc tính**. Ví dụ quy tắc “manager được đọc báo cáo trong tenant mình” thuộc policy; danh sách user hiện là manager và báo cáo R-200 nằm ở tenant nào thường đến từ IAM/DB/PIP. PAP có thể có giao diện để quản trị gán role, nhưng cần phân biệt nơi lưu policy với nguồn sự thật của membership và thuộc tính.

### 4.1. Rule, policy set và quyết định cuối

Một policy có thể chứa nhiều rule; nhiều policy có thể hợp thành một **policy set**. Ví dụ:

- Rule A: Cấm truy cập chéo tenant.
- Rule B: Cấm duyệt hóa đơn do chính mình tạo.
- Rule C: Cấm duyệt hóa đơn không còn pending.
- Rule D: Cho phép người có invoice:approve:tenant duyệt hóa đơn phù hợp.

Cần chỉ rõ cách xử lý khi cùng một yêu cầu khớp nhiều rule, đặc biệt khi một rule trả Permit và một rule trả Deny. Lựa chọn **deny-overrides** có thể giúp các ranh giới cấm chi phối Permit; nhưng thuật toán thực tế còn cần định nghĩa cho **NotApplicable** và **Indeterminate**.

**Không khẳng định “đã có một rule cho phép thì có quyền”** nếu chính sách còn ràng buộc tenant, trạng thái và điều kiện cấm. PAP phải xuất bản cả rule và **quy tắc kết hợp** phù hợp.

### 4.2. Policy nên có phạm vi rõ

Ví dụ “Admin được sửa mọi tài liệu” quá mơ hồ:

- Admin của tenant nào?
- Được sửa mọi tài liệu hay chỉ tài liệu không khóa?
- Bao gồm tài liệu của tenant khác không?
- Có được sửa trường nhạy cảm hoặc phê duyệt không?
- Có ngoại lệ như tài khoản bị đình chỉ hoặc chế độ read-only không?

PAP cần buộc người soạn diễn đạt được **actor, action, resource, tenant và điều kiện**. Với RBAC, role là một thành phần để xác định grant; với ABAC, các thuộc tính resource và context cũng phải tham gia. Quyền cấp đối tượng cần dựa vào owner hoặc quan hệ đáng tin cậy.

## 5. Thiết kế policy mẫu: không cho tự duyệt hóa đơn

Ta dùng một định dạng YAML **minh họa** để chỉ ra nội dung PAP quản lý. Đây là cấu trúc tự đặt để học kiến trúc; muốn dùng thật phải được kiểm tra, biên dịch hoặc ánh xạ sang policy engine cụ thể.

~~~yaml
policyId: invoice-approval
version: v13
owner: billing-security
scope:
  environment: production
  resourceType: Invoice
  actions:
    - invoice:approve
combiningAlgorithm: deny-overrides
defaultDecision: Deny
rules:
  - id: deny-cross-tenant
    effect: Deny
    when:
      - subject.tenantId != resource.tenantId

  - id: deny-self-approval
    effect: Deny
    when:
      - subject.userId == resource.createdBy

  - id: deny-not-pending
    effect: Deny
    when:
      - resource.status != pending

  - id: grant-tenant-approver
    effect: Permit
    when:
      - subject.permissions contains invoice:approve:tenant
      - subject.tenantId == resource.tenantId
      - resource.status == pending
~~~

Các biểu thức dưới **when** chỉ diễn đạt ngữ nghĩa; không có thư viện thực thi nào được giả định. Trong hệ thống thật, phải chọn ngôn ngữ chính sách hoặc DSL có kiểu dữ liệu rõ, cú pháp hợp lệ và cách xử lý thuộc tính thiếu đã định nghĩa. **Không dùng eval hay tự chạy đoạn mã do người quản trị nhập vào** để đánh giá điều kiện truy cập.

### 5.1. Chính sách cho quyết định nào?

| Chủ thể | Hóa đơn | Điều kiện | Kết quả |
|---|---|---|---|
| Manager T-ALPHA có quyền approve | I-501 thuộc T-ALPHA do đồng nghiệp tạo, pending | Có grant, không gặp Deny | Permit |
| Manager T-ALPHA có quyền approve | I-500 do chính Manager tạo, pending | Gặp deny-self-approval | Deny |
| Manager T-ALPHA có quyền approve | I-502 thuộc T-BETA, pending | Gặp deny-cross-tenant | Deny |
| Manager T-ALPHA có quyền approve | I-503 cùng tenant, paid | Gặp deny-not-pending | Deny |
| Nhân viên không có quyền approve | I-501 cùng tenant, pending | Không có grant | Deny mặc định |

Đây là ma trận dùng trong review policy. PAP nên lưu test tương ứng cùng phiên bản để kiểm tra khi thay đổi rule.

### 5.2. Ranh giới tenant là điều kiện cứng

Trong môi trường nhiều khách hàng, một chính sách do tenant quản trị có thể bổ sung rule cho nội bộ tenant. Tuy nhiên, nếu hệ thống có rule nền tảng “không truy cập cross-tenant”, PAP phải quy định **tenant admin không được vô hiệu hóa hoặc ghi đè ranh giới toàn cục**.

Ví dụ, T-ALPHA được tự quản lý “ai được duyệt hóa đơn trong T-ALPHA”, nhưng không thể sửa policy cấp toàn nền tảng để đọc Invoice của T-BETA. **Quyền sửa chính sách cũng phải có scope.**

## 6. Vòng đời một thay đổi policy tại PAP

Một quy trình triển khai policy an toàn có thể gồm tám giai đoạn.

| Giai đoạn | Hoạt động của PAP hoặc quy trình đi kèm | Đầu ra |
|---|---|---|
| **1. Đề xuất** | Ghi nhu cầu nghiệp vụ, phạm vi tài nguyên, rủi ro và người chịu trách nhiệm | Change request có mục tiêu rõ |
| **2. Soạn thảo** | Viết rule, target, effect, combining algorithm, metadata | Bản nháp policy |
| **3. Kiểm tra tĩnh** | Kiểm tra cú pháp/schema, field, kiểu dữ liệu, tham chiếu role/action, quyền của tác giả | Bản nháp hợp lệ về cấu trúc |
| **4. Kiểm thử** | Chạy ma trận Permit/Deny, tenant, ownership, lỗi thiếu thuộc tính và xung đột | Kết quả test/simulation |
| **5. Review & phê duyệt** | Người có thẩm quyền xem diff và tác động nâng/hạ quyền | Phiên bản được chấp thuận |
| **6. Đóng gói & phát hành** | Tạo artifact bất biến, định danh/hash, đưa vào policy store | Bản phát hành policy vN |
| **7. Kích hoạt & phân phối** | Gắn version active, đưa tới PDP/cụm đích, theo dõi tình trạng nhận | Policy mới có hiệu lực theo kế hoạch |
| **8. Giám sát & khôi phục** | Đo tỷ lệ Deny/lỗi, kiểm tra drift, quay lại version an toàn nếu cần | Audit, đánh giá tác động và thông tin rollback |

Không nhất thiết hệ thống nhỏ phải có một dịch vụ riêng cho từng bước. Dùng Git + CI + approver + kho artifact bất biến cũng có thể thực hiện tốt vai trò PAP nếu **mọi thay đổi production** đi qua quy trình kiểm soát.

### 6.1. Policy as Code

**Policy as Code** lưu policy dưới dạng có thể review, version, test và phát hành bằng pipeline. Một thay đổi điển hình:

1. Tác giả mở pull request sửa rule.
2. CI kiểm tra cú pháp và schema.
3. Chạy unit test cho các subject/action/resource/context quan trọng.
4. Tính diff tác động: request mẫu nào từ Deny chuyển thành Permit hoặc ngược lại.
5. Reviewer có quyền phê duyệt kiểm tra và đồng ý.
6. Pipeline tạo gói policy bất biến, có version/hash.
7. PAP/publisher kích hoạt gói cho môi trường được phép, theo dõi PDP nhận gói.

**PR được merge không tự chứng minh policy đã kích hoạt ở tất cả PDP.** Hệ thống cần quan sát trạng thái phân phối và phiên bản active.

### 6.2. Review chú trọng mở rộng quyền

Thay đổi **Deny → Permit** có thể tạo truy cập mới, đặc biệt với dữ liệu tenant khác hoặc dữ liệu nhạy cảm. Review nên chỉ rõ trường hợp nào mới được phép và lý do nghiệp vụ, kèm chứng cứ phê duyệt. Thay đổi **Permit → Deny** cũng cần đánh giá ảnh hưởng nghiệp vụ: các job đang chạy, tác vụ tự động và các tính năng phụ thuộc có thể bị chặn.

**Không nên loại bỏ ranh giới bắt buộc chỉ để giảm lỗi 403**. Hãy xác định chính xác policy gây từ chối và sửa ở mức điều kiện phù hợp, có kiểm thử hồi quy.

## 7. PAP phải tự được phân quyền

Một điểm dễ bỏ sót: **PAP là công cụ điều khiển quyền truy cập của hệ thống**. Nếu bất kỳ người đã đăng nhập nào cũng có thể thay policy production, họ có thể tự cấp quyền đọc dữ liệu hoặc vô hiệu hóa rule cấm.

Các thao tác quản trị PAP cũng là các action phải được kiểm soát, chẳng hạn:

| Action trên PAP | Ai có thể được cấp quyền | Kiểm tra cần thiết |
|---|---|---|
| policy:read | Người vận hành, người review theo phạm vi | Chỉ đọc policy thuộc tổ chức/môi trường được phép |
| policy:draft | Người viết policy trong nhóm sở hữu | Chỉ tạo/sửa bản nháp, không tự kích hoạt |
| policy:test | Tác giả/CI được ủy quyền | Không dùng dữ liệu production nhạy cảm trái phép |
| policy:approve | Người có quyền kiểm duyệt | Có thể yêu cầu khác người viết (separation of duties) |
| policy:publish | Pipeline hoặc publisher có định danh riêng | Chỉ phát hành artifact đã được duyệt |
| policy:rollback | Người vận hành có trách nhiệm | Chỉ rollback về version hợp lệ, có audit |
| policy:manage-global | Nhóm an ninh nền tảng | Có giới hạn cao nhất, xác thực/phê duyệt bổ sung |

**Ví dụ:** Tenant admin T-ALPHA có thể sửa quy tắc “Project Manager T-ALPHA được xem báo cáo dự án T-ALPHA”, nhưng không được sửa policy toàn hệ thống, không được thêm target T-BETA và không được kích hoạt policy trong production nếu thiếu thẩm quyền.

### 7.1. Phân tách nhiệm vụ (Separation of Duties)

Với quyền quản trị quan trọng, cân nhắc tách:

- Người đề xuất và viết chính sách;
- Người review và phê duyệt;
- Tác nhân kỹ thuật phát hành (pipeline/workload identity);
- Người giám sát/audit thay đổi.

Việc tách nhiệm vụ giúp giảm nguy cơ một tài khoản tự sửa rồi tự cấp quyền cao. Quy trình ngoại lệ khẩn cấp (break-glass) nếu có phải có phạm vi, thời hạn, ghi log và kiểm tra sau sự cố.

### 7.2. Không tin trực tiếp dữ liệu gửi lên PAP

Ngay cả người có role quản trị cũng phải bị giới hạn bởi schema và policy của PAP. Backend không nên tin các trường **tenantId, environment, owner, approvedBy, version** do client tự gắn mà bỏ qua xác minh.

Ví dụ, endpoint **POST /admin/policies/publish** phải kiểm tra:

- Principal được xác thực và có quyền publish đúng scope;
- Artifact đã được kiểm tra và phê duyệt;
- Phiên bản nội dung/metadata không bị sửa sau phê duyệt;
- Environment/tenant nằm trong phạm vi actor được phép quản trị;
- Thao tác được ghi audit và không tạo trạng thái active mâu thuẫn.

### 7.3. Bảo vệ credential và đường phát hành

CI runner, service account hoặc deployment worker có quyền publish là những **workload identity nhạy cảm**. Nên cấp credential ngắn hạn, hạn chế quyền, bảo vệ khóa hoặc token, không dùng chung credential giữa môi trường staging và production, và xác minh chữ ký/hash artifact theo khả năng nền tảng.

## 8. Thực thi PAP: lưu policy bất biến và kích hoạt bằng version

Một thiết kế đơn giản có thể dùng hai nhóm dữ liệu:

1. **Policy artifact bất biến:** Mỗi bản phát hành chứa nội dung policy, schema version, hash, thông tin nguồn và phê duyệt.
2. **Con trỏ active:** Cho biết phiên bản nào đang áp dụng cho một môi trường/tenant/policy set.

Ví dụ về bản ghi:

~~~json
{
  "policyId": "invoice-approval",
  "version": "v13",
  "scope": "production/T-ALPHA",
  "contentHash": "sha256:<digest-of-reviewed-policy>",
  "state": "approved",
  "approvedBy": "reviewer-22",
  "active": true
}
~~~

Trường **contentHash** ở đây dùng giá trị minh họa, không phải hash đã tính. Trong triển khai thật, cần hash từ nội dung chuẩn hóa hoặc artifact đóng gói đã được xác minh, và giữ rõ liên kết từ approval đến **đúng byte nội dung** được phát hành.

Tránh sửa nội dung của bản v13 sau khi nó đã được review. Nếu cần thay rule, tạo v14. Khi rollback, **chuyển con trỏ active sang một artifact đã được kiểm tra**; không ghi đè mất lịch sử.

### 8.1. API hành chính kiểm soát publish

Đoạn TypeScript sau là **mã giả có kiểu** nhằm minh họa trình tự kiểm tra. Các hàm repository và kiểm tra quyền là giao diện cần được cài đặt an toàn trong hệ thống thực tế.

~~~ts
type PolicyAdmin = {
  userId: string;
  permissions: ReadonlySet<string>;
  allowedScopes: ReadonlySet<string>;
};

type PolicyRelease = {
  policyId: string;
  version: string;
  scope: string;
  state: "draft" | "tested" | "approved" | "released";
  contentHash: string;
  approvedContentHash?: string;
};

function canPublish(admin: PolicyAdmin, scope: string): boolean {
  return (
    admin.permissions.has("policy:publish") &&
    admin.allowedScopes.has(scope)
  );
}

app.post(
  "/admin/policies/:policyId/versions/:version/activate",
  requireAuthentication,
  async (req, res) => {
    const admin = req.principal as PolicyAdmin;

    // Cấm client tự khẳng định là người đã phê duyệt.
    const release = await policyRepository.findRelease(
      req.params.policyId,
      req.params.version
    );
    if (!release) return res.sendStatus(404);

    if (!canPublish(admin, release.scope)) {
      return res.sendStatus(403);
    }

    // Approval phải gắn với đúng nội dung được phát hành.
    if (
      release.state !== "approved" ||
      release.contentHash !== release.approvedContentHash
    ) {
      return res.status(409).json({ code: "NOT_APPROVED" });
    }

    // Kiểm tra artifact thực và các guardrails bằng bộ kiểm tra tin cậy.
    const valid = await policyVerifier.verifyRelease(release);
    if (!valid) {
      return res.status(409).json({ code: "INVALID_RELEASE" });
    }

    // Con trỏ active và sự kiện outbox phải commit cùng một giao dịch.
    const activated = await policyRepository.transaction(async (tx) => {
      const swapped = await tx.activateIfCurrentMatches({
        policyId: release.policyId,
        scope: release.scope,
        nextVersion: release.version,
        expectedCurrentVersion: req.body.expectedCurrentVersion,
        actorId: admin.userId,
      });
      if (!swapped) return false;

      await tx.recordActivationOutbox({
        policyId: release.policyId,
        scope: release.scope,
        version: release.version,
        actorId: admin.userId,
      });
      return true;
    });
    if (!activated) return res.sendStatus(409);

    return res.status(202).json({
      policyId: release.policyId,
      version: release.version,
      state: "activation-requested",
    });
  }
);
~~~

**Quan trọng về tính nguyên tử:** Ví dụ dùng một transaction để đổi con trỏ active theo compare-and-set và ghi sự kiện outbox. Repository/transaction là giao diện minh họa; triển khai thực phải bảo đảm **cùng một commit** và có worker tin cậy chuyển sự kiện outbox đến các PDP. Việc phát hành đến PDP có thể bất đồng bộ nên HTTP **202** chỉ thông báo tiếp nhận yêu cầu kích hoạt, không chứng minh mọi PDP đã dùng phiên bản mới.

Ngoài các kiểm tra được minh họa, cần xác thực/giới hạn kiểu và giá trị **expectedCurrentVersion**, chống replay theo yêu cầu, bảo vệ tính toàn vẹn artifact và kiểm tra giới hạn phạm vi policy ở phía server.

### 8.2. Vì sao cần compare-and-set?

Giả sử người quản trị A mở màn hình khi active là v12; người B kích hoạt v13; A sau đó cố kích hoạt v14 dựa trên trạng thái cũ. Nếu không kiểm tra **expectedCurrentVersion**, A có thể ghi đè thay đổi mới mà không nhận ra.

Compare-and-set khiến thao tác của A trả lỗi xung đột; A phải xem lại phiên bản đang active và tác động của thay đổi trước khi phát hành tiếp. Điều này đặc biệt quan trọng khi nhiều nhóm được phép quản trị cùng một policy set.

## 9. Phân phối policy từ PAP đến PDP và quản lý cache

Sau khi PAP phát hành, PDP phải biết phiên bản nào đang có hiệu lực. Các kiến trúc thường gặp:

| Cách phân phối | Ưu điểm | Rủi ro cần xử lý |
|---|---|---|
| PDP đọc trực tiếp policy store | Thay đổi có thể phản ánh nhanh | Phụ thuộc khả năng sẵn sàng và độ trễ của store |
| PDP định kỳ tải snapshot/bundle | Xử lý request nhanh, giảm phụ thuộc mạng | Các instance có thể nhận phiên bản mới ở thời điểm khác nhau |
| Push sự kiện thay đổi rồi PDP tải artifact | Kích hoạt cập nhật gần thời gian thực | Có thể mất sự kiện, cần retry và kiểm tra version |
| Policy được đóng gói cùng ứng dụng | Đơn giản, dễ gắn với release phần mềm | Thay policy cần redeploy, rollout có thể lệch version |

Không có phương án tối ưu cho mọi hệ thống. Với quyền nhạy cảm, nên xác định **SLO hiệu lực thay đổi**, ví dụ thời gian tối đa để các PDP cập nhật một rule cấm mới. Con số cụ thể phụ thuộc yêu cầu rủi ro; không mặc định thay policy là có hiệu lực tức thời trên toàn hệ thống.

### 9.1. Phiên bản active và policy đã nạp khác nhau

Cần phân biệt:

- **Desired/active version tại PAP:** phiên bản được quản trị chỉ định áp dụng;
- **Loaded version tại từng PDP:** bản đã tải, xác minh và có thể đánh giá;
- **Version thực sự dùng cho một quyết định:** nên xuất hiện trong audit/tracing.

Ví dụ active=v13, nhưng PDP-2 vẫn loaded=v12. Nếu v13 là rule Deny ngăn truy cập nhạy cảm, PDP-2 có thể còn cho phép những request mà v13 đã cấm. Vì vậy việc phát hành cần theo dõi **độ lệch phiên bản (drift)** và có chiến lược xử lý.

### 9.2. Chuyển phiên bản an toàn

Một cách triển khai là:

1. Tạo artifact v13 bất biến đã được phê duyệt.
2. Các PDP tải và **xác minh toàn bộ** artifact (checksum/chữ ký, cú pháp, schema).
3. PDP chỉ thay phiên bản đang dùng khi artifact mới hợp lệ; không nạp policy nửa chừng.
4. Kiểm tra tỷ lệ PDP đã nhận đúng version và độ trễ.
5. Khi vượt ngưỡng quy định, thực hiện cảnh báo, tạm ngừng rollout hoặc cơ chế giảm rủi ro đã thiết kế.

Với thay đổi khẩn cấp thu hồi quyền, có thể cần đường phân phối ưu tiên và biện pháp chặn bổ sung ở PEP/gateway. Không dựa vào cache cũ vô thời hạn nếu yêu cầu bảo mật cần chặn ngay.

### 9.3. Fail closed không có nghĩa ngừng mọi dịch vụ

Khi policy store mất kết nối, một PDP có thể dùng **bản policy đã xác minh còn trong thời hạn cho phép** nếu kiến trúc và mức rủi ro đã định nghĩa. Khi không có bản hợp lệ hoặc không thể bảo đảm hiệu lực, phải **không cấp Permit mới một cách vô căn cứ**.

Quy tắc xử lý lỗi cần được nêu rõ: có dùng last-known-good hay không, TTL và cách phát hiện policy bị thu hồi, khác biệt giữa request đọc và request đặc quyền, cũng như phản hồi vận hành khi dịch vụ phân quyền tạm thời không hoạt động. **Không chuyển lỗi tải policy thành “allow all”.**

## 10. PAP trong mô hình RBAC, ABAC và quyền cấp đối tượng

### 10.1. RBAC: quản trị vai trò và phép

PAP có thể quản lý các rule gắn role với permission, chẳng hạn:

~~~text
Role InvoiceApprover (scope: tenant):
  can: invoice:read
  can: invoice:approve
  cannot: invoice:delete
~~~

Một hệ thống có thể tách **định nghĩa role/permission** (PAP quản lý) với **việc user nào đang có role** (IAM/PIP quản lý). Nếu PAP đồng thời cho phép gán role, thao tác gán vai trò cũng phải có authorization, approval và audit phù hợp. **Vai trò "tenant-admin" của T-ALPHA không tự thành "global-admin".**

### 10.2. ABAC: quản trị điều kiện theo thuộc tính

PAP quản lý biểu thức chính sách, ví dụ:

> Cho phép chỉnh sửa tài liệu nếu subject thuộc phòng ban được phép, cùng tenant, resource.status=draft và classification không vượt mức được cấp.

Tuy nhiên, PAP không nhất thiết là nguồn lưu **resource.status**, **subject.department** hay **classification** hiện thời. PIP hoặc nguồn dữ liệu ứng dụng cung cấp thuộc tính; PDP kiểm tra giá trị theo thời điểm yêu cầu. Những thuộc tính được dùng để quyết định quyền cần có định nghĩa, độ tin cậy, cách xử lý khi thiếu và chính sách cập nhật phù hợp.

### 10.3. Quyền trên từng đối tượng và quan hệ

Ví dụ: chỉ chủ sở hữu tài liệu hoặc thành viên được chia sẻ mới được đọc. PAP quản lý **quy tắc owner/share**, còn bảng tài liệu/chia sẻ lưu **ownerId** hoặc danh sách người được chia sẻ. Khi một tài liệu được chia sẻ, việc thay đổi quan hệ có thể làm thay đổi quyền **mà không cần xuất bản phiên bản policy mới**.

Không nên tạo một rule policy riêng trong PAP cho mọi tài liệu nếu mô hình có thể áp dụng một rule tổng quát theo thuộc tính/quan hệ. Điều này giảm số lượng rule và giúp quản lý tập trung, song PDP/PIP phải lấy đúng quan hệ mới nhất theo chính sách hiệu lực.

### 10.4. Nhiều tenant và chính sách phân cấp

Một mô hình có thể chia thành:

- **Global guardrails:** Không truy cập cross-tenant nếu chưa có cơ chế ủy quyền đặc biệt; không bỏ qua tài khoản bị đình chỉ; kiểm soát các hành động nhạy cảm.
- **Tenant policies:** Tổ chức tự cấu hình vai trò, người phê duyệt, điều kiện bổ sung **trong tenant của mình**.
- **Resource policies:** Quy tắc và quan hệ cụ thể như tài liệu bị khóa, owner, quyền chia sẻ.

PAP phải quy định chính sách tầng dưới **được bổ sung** điều kiện ra sao và có được **mở rộng** quyền vượt tầng trên hay không. Đối với ranh giới toàn cục quan trọng, thiết kế phổ biến là không cho policy tenant vô hiệu hóa global Deny.

## 11. Kiểm thử và xác minh trước khi publish

Một policy hợp lệ cú pháp có thể vẫn **sai ý nghĩa bảo mật**. Vì vậy, kiểm thử tại PAP nên gồm nhiều tầng:

| Tầng kiểm tra | Nội dung | Ví dụ lỗi được phát hiện |
|---|---|---|
| **Schema / syntax** | Policy có đúng cấu trúc, kiểu dữ liệu và cú pháp? | Sai tên action, field không tồn tại |
| **Static checks / lint** | Có quy tắc không thể tới, target quá rộng, điều kiện thiếu? | Rule Permit toàn tenant không giới hạn resource |
| **Unit policy tests** | Với subject/action/resource/context mẫu, kết quả có đúng? | Owner bị Deny nhầm, self-approval lại Permit |
| **Conflict / combination tests** | Permit và Deny cùng áp dụng thì quyết định cuối là gì? | Rule global bị override bởi policy tenant |
| **Differential tests** | So v12 và v13 trên cùng tập request | Request cross-tenant chuyển Deny → Permit ngoài dự kiến |
| **Integration tests** | PDP/PIP đánh giá với thuộc tính thực tế; PEP thực thi đúng | API trả 403 nhưng vẫn ghi dữ liệu |
| **End-to-end tests** | REST, GraphQL, list, export, job nền, nhiều tenant | Một endpoint bỏ qua policy mới |
| **Operational tests** | Rollout, cache, rollback, PDP lỗi, thiếu thuộc tính | PDP dùng version cũ, fail open |

Đối với policy phức tạp, có thể bổ sung **phân tích tĩnh, kiểm chứng logic hoặc property-based testing** nếu công cụ hỗ trợ, nhưng vẫn cần ca tích hợp để xác minh các thuộc tính lấy từ hệ thống thật và việc thực thi tại server.

### 11.1. Tập input dùng thử policy

Một test case lý tưởng chứa:

~~~json
{
  "name": "manager-cannot-approve-own-invoice",
  "subject": {
    "userId": "U-17",
    "tenantId": "T-ALPHA",
    "permissions": ["invoice:approve:tenant"]
  },
  "action": "invoice:approve",
  "resource": {
    "type": "Invoice",
    "id": "I-500",
    "tenantId": "T-ALPHA",
    "createdBy": "U-17",
    "status": "pending"
  },
  "context": { "environment": "production" },
  "expectedDecision": "Deny"
}
~~~

Bài test này chỉ chứng minh **một nhánh của policy**. Cần có test cho tài liệu khác tenant, người duyệt khác người tạo, resource đã thanh toán, principal thiếu quyền, account bị khóa và thuộc tính bị lỗi.

### 11.2. Shadow evaluation và so sánh phiên bản

Trước khi kích hoạt v13, có thể chạy v13 ở chế độ **shadow** trên các request được phép thu thập/giả lập, so sánh quyết định với v12 và báo cáo những thay đổi. Kết quả shadow chỉ dùng để quan sát, **không được cấp quyền thay cho policy đang active**.

Khi dùng request thực tế, phải bảo vệ dữ liệu nhạy cảm; có thể sử dụng dữ liệu tổng hợp hoặc đã xử lý phù hợp để tránh gửi principal/resource bí mật tới môi trường thử nghiệm.

## 12. Ma trận kiểm thử cho PAP

Giả sử có:

- Global policy chống truy cập chéo tenant;
- Policy hóa đơn v12 và bản dự thảo v13 có rule **deny-self-approval**;
- Tenant T-ALPHA và T-BETA;
- Policy Author, Policy Reviewer, Publisher và Tenant Admin;
- Hai PDP instance có cache policy.

| # | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| 1 | Người không xác thực mở API quản trị PAP | Không được sửa/xem chính sách riêng tư |
| 2 | User không có policy:draft cố tạo bản nháp | Deny, không tạo artifact |
| 3 | Author T-ALPHA tạo policy đúng phạm vi T-ALPHA | Cho phép tạo draft theo phân quyền |
| 4 | Author T-ALPHA cố sửa policy T-BETA | Deny; không lộ nội dung ngoài phạm vi |
| 5 | Tenant Admin cố chỉnh global guardrail | Deny |
| 6 | Tác giả cố tự approve khi quy trình yêu cầu separation of duties | Deny |
| 7 | Publisher gửi tên version chưa được duyệt | Không được kích hoạt |
| 8 | Artifact thay nội dung sau khi được phê duyệt | Hash/approval mismatch; chặn phát hành |
| 9 | Policy YAML/cú pháp sai | Kiểm tra tĩnh thất bại, không publish |
| 10 | Rule tham chiếu action/resource không tồn tại | Lint/schema thất bại |
| 11 | Policy không có Permit hợp lệ | Không mở quyền theo mặc định |
| 12 | Rule Permit và global Deny cùng áp dụng | Global Deny vẫn có hiệu lực theo combining rule |
| 13 | Grant tenant cố vượt ranh giới tenant | Chặn hoặc bị từ chối khi kiểm tra policy |
| 14 | v13 mới thêm deny-self-approval | Test người tạo hóa đơn chuyển Permit → Deny theo mục tiêu |
| 15 | v13 vô tình cấp cross-tenant read | Differential/security test phát hiện |
| 16 | Thiếu ownerId/resource.status cần để đánh giá | Không tự Permit; lỗi được xử lý theo policy |
| 17 | Người quản trị kích hoạt cùng version hai lần | Không tạo trạng thái hỏng; xử lý idempotency rõ |
| 18 | Hai publisher kích hoạt hai version cạnh tranh | Compare-and-set hoặc transaction ngăn ghi đè âm thầm |
| 19 | PDP nhận artifact không đúng hash/chữ ký | Không nạp bản lỗi |
| 20 | PDP-1 ở v13, PDP-2 ở v12 | Monitoring phát hiện drift và áp dụng chiến lược xử lý |
| 21 | Policy store không sẵn sàng | Không fail open; xử lý last-known-good theo hợp đồng |
| 22 | Rollback v13 về v12 | Kích hoạt artifact hợp lệ, ghi audit và cập nhật PDP |
| 23 | Người không có quyền rollback cố rollback | Deny |
| 24 | Thay policy nhưng cache quyết định vẫn giữ Permit cũ | Cache/invalidation không vượt quá chính sách hiệu lực quyền |
| 25 | API detail dùng v13 nhưng export dùng v12 | Test tích hợp phát hiện không nhất quán |
| 26 | Policy Deny nhưng API đã chạy UPDATE trước khi hỏi PDP | Test fail vì có tác dụng phụ trái phép |
| 27 | Audit khi publish | Lưu actor, version, scope, approval, diff/hash, thời điểm |
| 28 | Audit khi từ chối request | Có policyVersion thực dùng để giải thích quyết định |
| 29 | Workload CI chỉ được publish staging gọi production | Deny theo môi trường |
| 30 | Thu hồi quyền policy:publish của user | Yêu cầu sau không được tiếp tục publish ngoài cơ chế hiệu lực cho phép |

**Kết quả cần kiểm tra** không chỉ là PASS/FAIL trong bộ policy test. Với kiểm thử tích hợp, phải quan sát **HTTP status, tài nguyên đã đọc, thay đổi DB, job nền, file xuất và audit**. Với kiểm thử PAP, phải quan sát thêm **phiên bản active, artifact bất biến, lịch sử phê duyệt và PDP đã nạp phiên bản nào**.

## 13. Kiểm toán và quan sát PAP

PAP là khu vực có khả năng **thay đổi quyền của nhiều người dùng**, vì vậy hoạt động quản trị phải truy vết được. Audit của PAP nên tách khỏi audit quyết định runtime của PDP/PEP nhưng có liên hệ qua policyId/version.

| Hoạt động | Dữ liệu nên ghi | Điều cần tránh |
|---|---|---|
| Tạo/sửa draft | Actor, policyId, version, scope, thời điểm, diff/hash | Không log credential, thông tin mật không cần thiết |
| Kiểm thử policy | Test suite, pass/fail, artifact hash | Không đưa dữ liệu khách hàng nhạy cảm vào log test |
| Review và approve | Ai duyệt, nội dung/hash, thời điểm, điều kiện | Không chỉ lưu cờ approved do client tự cung cấp |
| Publish/activate | Publisher, môi trường, tenant, oldVersion, newVersion | Không mất lịch sử khi rollback |
| Load tại PDP | PDP identity, loadedVersion, kết quả xác minh, thời điểm | Không báo đồng bộ nếu chỉ một PDP nhận được |
| Quyết định tại PEP/PDP | Principal, action, resource, tenant, decision, policyVersion | Không tiết lộ nội dung resource ngoài phạm vi |

Một audit record ví dụ cho publish:

~~~json
{
  "eventType": "policy.activation",
  "actorId": "publisher-svc",
  "policyId": "invoice-approval",
  "scope": "production/T-ALPHA",
  "previousVersion": "v12",
  "newVersion": "v13",
  "approvalId": "approval-883",
  "contentHashVerified": true,
  "decision": "ACCEPTED",
  "requestId": "req-ae61"
}
~~~

**ACCEPTED** ở đây có thể chỉ biểu thị thao tác thay active pointer được chấp nhận. Event triển khai cần theo dõi thêm trạng thái **LOADED** của từng PDP. Không khẳng định “policy đã có hiệu lực ở mọi nơi” chỉ vì PAP trả thành công.

### 13.1. Những metric nên quan sát

- Tỷ lệ PDP đã tải đúng active version;
- Độ trễ từ publish đến khi PDP nhận version;
- Số PDP đang dùng artifact cũ, lỗi hoặc không xác minh được;
- Số request bị Deny/Indeterminate sau thay đổi chính sách;
- Chênh lệch quyết định giữa version đang active và version shadow;
- Tỷ lệ lỗi tải policy, lỗi PIP và lỗi kiểm tra quyền;
- Số lần rollback, publish thất bại và thay đổi khẩn cấp.

Sự tăng đột biến Deny sau publish có thể do policy mới đúng mục tiêu hoặc do chặn nhầm người dùng hợp lệ. Cần đối chiếu với ma trận kỳ vọng và dữ liệu vận hành.

## 14. Các lỗi phổ biến khi thiết kế PAP

### Lỗi 1: Cho phép sửa chính sách production trực tiếp, không version

Người vận hành sửa rule trên giao diện, các PDP nhận nội dung khác nhau mà không có bản bất biến. Khi có lỗi, không xác định được chính xác policy nào gây quyết định. **Giải pháp:** Version, kiểm tra nội dung, approval, audit và cơ chế rollback rõ ràng.

### Lỗi 2: PAP có quyền admin toàn cục cho mọi tenant admin

Tenant admin có thể tạo policy cấp quyền xem dữ liệu tenant khác. **Giải pháp:** Giới hạn policy:write/approve/publish theo tenant, environment và nhóm policy; giữ guardrail toàn cục do nhóm có thẩm quyền kiểm soát.

### Lỗi 3: Coi policy hợp lệ cú pháp là đúng

Rule **Allow role=Manager** có thể hợp lệ nhưng quên điều kiện sameTenant hoặc resource.status. **Giải pháp:** Test semantic, test Deny/Permit, review diff tác động và kiểm thử tích hợp.

### Lỗi 4: Chỉ quản lý rule Permit mà bỏ quên Deny và kết hợp

Một rule Permit của role cao có thể vô tình vượt điều kiện cấm. **Giải pháp:** Đặc tả target, effect, default deny, combining algorithm, thứ tự/ưu tiên và cách xử lý lỗi.

### Lỗi 5: Cập nhật version active nhưng không kiểm tra PDP đã nhận

PAP báo “đã phát hành”, nhưng một số PDP còn dùng version cũ và tiếp tục cho phép action vừa bị cấm. **Giải pháp:** Phân biệt active/loaded/evaluated version; giám sát drift và chiến lược phản ứng.

### Lỗi 6: Thay policy nhưng giữ cached Permit quá lâu

User bị thu hồi quyền hoặc rule Deny mới được phát hành mà cache vẫn trả Allow. **Giải pháp:** Chính sách TTL và invalidation theo version/resource/tenant, bảo đảm giới hạn hiệu lực phù hợp mức rủi ro.

### Lỗi 7: Trộn policy với thuộc tính do client gửi

Policy kiểm tra **resource.tenantId** nhưng API cho client tự khai tenantId và không đối chiếu DB. **Giải pháp:** PIP hoặc server phải cung cấp dữ liệu đáng tin, kiểm tra đồng nhất dữ liệu resource và principal; PAP mô tả nguồn và ngữ nghĩa thuộc tính cần dùng.

### Lỗi 8: Dùng policy thử nghiệm làm quyền thật

Shadow policy v14 vô tình tác động PEP dù chưa phê duyệt. **Giải pháp:** Tách rõ quyết định dùng để quan sát với quyết định active dùng để thực thi.

### Lỗi 9: Worker triển khai policy có quyền vượt scope

CI runner staging dùng cùng service account với production và có thể publish mọi policy. **Giải pháp:** Workload identity riêng, permission tối thiểu, ràng buộc environment, artifact đã phê duyệt và kiểm toán.

### Lỗi 10: Không kiểm soát thông tin nhạy cảm trong audit

Audit ghi token, mật khẩu hoặc nội dung tài liệu nhằm “tiện debug”. **Giải pháp:** Chỉ ghi định danh, hash, version, quyết định và metadata cần thiết; hạn chế quyền đọc audit.

## 15. Bài tập thực hành: thiết kế PAP cho hai tenant

Một SaaS có tenant **T-ALPHA** và **T-BETA**. Mỗi tenant có vai trò **InvoiceApprover**, nhưng quy định khác nhau:

- T-ALPHA cho người có quyền duyệt các invoice pending, miễn không phải người tạo.
- T-BETA yêu cầu thêm thuộc tính **reviewLevel=senior**.
- Cả hai tenant đều bị cấm đọc hoặc duyệt invoice thuộc tenant khác.
- Tài khoản bị đình chỉ không được thực hiện hành động.
- Tenant admin được sửa rule riêng của tenant nhưng không được sửa policy bảo vệ toàn nền tảng.

**Yêu cầu:**

1. Phân loại rule nào là global guardrail, rule nào thuộc tenant policy.
2. Xác định action quản trị PAP cần cho Author, Reviewer, Publisher.
3. Đề xuất metadata tối thiểu của bản phát hành chính sách.
4. Nêu cách kiểm tra một thay đổi từ **reviewLevel=senior** thành **reviewLevel=any** tại T-BETA.
5. Mô tả cách phát hiện PDP đang dùng version cũ.
6. Đề xuất test cho yêu cầu duyệt hóa đơn thuộc tenant khác và trường hợp tự duyệt.

### Gợi ý lời giải

**1. Phạm vi policy.** Global guardrail nên chứa điều kiện **sameTenant**, tài khoản đang hoạt động và những quy tắc không tenant nào được vượt qua. T-ALPHA có rule Permit người có permission duyệt invoice pending, trừ người tạo. T-BETA bổ sung yêu cầu **reviewLevel=senior**. Tất cả policy phải tuân theo cơ chế gộp giữ nguyên global Deny.

**2. Quyền PAP.** Author có **policy:draft** với tenant được gán; Reviewer có **policy:approve** đúng scope; Publisher có **policy:publish** cho đúng môi trường/tenant. Có thể yêu cầu người duyệt khác người soạn.

**3. Metadata.** Ít nhất cần policyId, version, scope/tenant/environment, owner, schema version, contentHash, trạng thái kiểm tra/phê duyệt, người phê duyệt, thời điểm và active pointer.

**4. Đánh giá mở quyền.** Kiểm thử diff trên tập giả lập nhiều reviewLevel; xác định các trường hợp Deny → Permit, ai nhận quyền mới, và có vượt global guardrail không. Thay đổi phải được review và phát hành dưới version mới, không sửa trực tiếp artifact cũ.

**5. Version drift.** PAP lưu desired active version, PDP báo loaded/evaluated version. Giám sát khác biệt và độ trễ; cảnh báo khi vượt ngưỡng.

**6. Test Deny.** Người có role InvoiceApprover T-ALPHA duyệt invoice T-BETA phải bị từ chối. Người tạo invoice pending nhưng đồng thời có role Approver trong cùng tenant cũng bị từ chối. API không được cập nhật invoice hoặc phát job trước khi nhận Permit cuối cùng.

## 16. Checklist khi triển khai Policy Administration Point

- [ ] Xác định PAP quản trị policy gì, ai là owner và mục tiêu bảo vệ.
- [ ] Phân biệt rõ PAP, PDP, PEP, PIP, policy store và nguồn thuộc tính.
- [ ] Policy biểu diễn được subject, action, resource, context và phạm vi tenant.
- [ ] Rule có target/effect/điều kiện; có default deny và thuật toán kết hợp được mô tả rõ.
- [ ] Thay đổi qua draft, validation, test, review, approve và publish.
- [ ] Artifact bất biến, có version/hash; approval gắn đúng nội dung đã được kiểm tra.
- [ ] Quyền policy:read/draft/approve/publish/rollback được cấp tối thiểu và theo scope.
- [ ] Tenant admin không thể mở rộng quyền vượt guardrail toàn cục.
- [ ] Pipeline/worker phát hành có workload identity và quyền phù hợp môi trường.
- [ ] Publish/activate có cơ chế concurrency, transaction/outbox và audit.
- [ ] PDP xác minh artifact trước khi dùng, có thông tin loaded/evaluated policyVersion.
- [ ] Cache, cập nhật chính sách và việc thu hồi quyền có giới hạn hiệu lực đã xác định.
- [ ] Không biến lỗi policy store/PIP/PDP thành Permit ngoài dự kiến.
- [ ] Unit, differential, integration, E2E và rollout test bao gồm quyền cấp đối tượng/tenant.
- [ ] Có giám sát version drift, quyết định bất thường và đường rollback có kiểm soát.
- [ ] Audit đầy đủ, có thể truy vết mà không làm lộ token hoặc dữ liệu nhạy cảm.

## Ghi nhớ

**Policy Administration Point (PAP) là nơi quản trị vòng đời của chính sách authorization:** tạo và sửa rule, kiểm tra, phê duyệt, phiên bản hóa, phát hành và giám sát. PAP cung cấp **quy tắc đáng tin cậy** cho PDP, còn PIP cung cấp **thuộc tính**, PDP đánh giá **subject – action – resource – context** và PEP thực thi quyết định tại server. Chính sách tốt phải được quản lý đúng phạm vi RBAC/ABAC, quyền trên từng đối tượng và tenant; mọi thay đổi cần kiểm thử, audit, có phiên bản và có cách xử lý khi phân phối hoặc đánh giá gặp lỗi.
