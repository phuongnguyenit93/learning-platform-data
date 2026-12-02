# Policy condition — Điều kiện chính sách trong ABAC

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền được quyết định bằng **chủ thể (principal), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Bài **Policy condition**, thuộc chương **ABAC nền tảng**, trình bày cách diễn đạt các điều kiện phải được thỏa mãn trước khi một chính sách cho phép hoặc từ chối hành động.

Học xong bài, bạn có thể:

1. Giải thích vai trò của **policy condition** trong Attribute-Based Access Control (ABAC), phân biệt nó với mục tiêu áp dụng chính sách (target), hiệu lực của rule (effect) và việc thực thi tại server.
2. Xác định các thuộc tính chủ thể, hành động, tài nguyên, môi trường/phiên và nguồn tin cậy cung cấp chúng.
3. Viết biểu thức điều kiện bằng toán tử so sánh, logic, tập hợp và thời gian; xử lý dữ liệu thiếu, không hợp lệ hoặc chưa được xác minh theo nguyên tắc **fail closed**.
4. Kết hợp điều kiện ABAC với RBAC, scope theo tenant/project, ACL cấp đối tượng và các quy tắc **DENY** bắt buộc.
5. Triển khai, kiểm thử và kiểm toán chính sách có điều kiện ở PEP/PDP, phòng tránh BOLA/IDOR, phụ thuộc vào input do client tự khai và lỗi xảy ra giữa kiểm tra quyền với thao tác thực tế.

## 1. Policy condition là gì?

**Policy condition** là biểu thức logic dựa trên một hoặc nhiều thuộc tính để xác định một rule phân quyền có được áp dụng hay được thỏa trong bối cảnh yêu cầu hiện tại hay không.

Ví dụ: Một người dùng có role **report_exporter** tại tenant **north** chỉ được xuất báo cáo nhạy cảm khi tài khoản đang hoạt động, resource thuộc tenant này và phiên đã xác thực đa yếu tố (MFA).

~~~text
PERMIT report.export WHEN
    principal.active == true
    AND principal.tenantMembership contains resource.tenantId
    AND grant.scope covers resource
    AND context.mfaVerified == true
    AND resource.exportBlocked == false
~~~

Vế **PERMIT report.export** mô tả hiệu lực cho phép có điều kiện. Phần sau **WHEN** là tập điều kiện. Nếu các điều kiện không được thỏa, rule này **không tạo bằng chứng cho phép hợp lệ**; quyết định cuối cùng còn phụ thuộc vào các rule khác và thuật toán kết hợp.

**Quan trọng:** Một điều kiện đúng chưa đủ cho một hành động được phép. Nó chỉ có ý nghĩa khi gắn với **đúng principal, action, resource, policy scope** và không bị một quy tắc hạn chế có hiệu lực chặn lại.

Ví dụ người dùng thỏa MFA không có nghĩa được xuất tất cả báo cáo; MFA chỉ là **một điều kiện bổ sung**, không phải một permission.

### 1.1. Ví dụ từ một hệ thống tài liệu

Giả sử tổ chức có hai tenant **north** và **south**. Người dùng An là **editor** ở north, nhưng chỉ là **viewer** ở south. Tài liệu **doc-81** thuộc north, có phân loại **internal**; **doc-99** thuộc south, phân loại **restricted**.

| Request | Grant và scope | Điều kiện bổ sung | Kết luận minh họa |
| --- | --- | --- | --- |
| An sửa doc-81 | Editor tại north, cho phép update | Tài liệu không khóa | Có thể **PERMIT** |
| An sửa doc-99 | Chỉ viewer tại south | Có MFA nhưng không có quyền update | **DENY** |
| An đọc doc-99 | Viewer tại south | Restricted yêu cầu MFA; chưa MFA | **DENY** |
| An đọc doc-99 sau MFA | Viewer tại south | Điều kiện về classification và MFA thỏa | Có thể **PERMIT** |
| An xóa doc-81 | Editor không được cấp delete | Tài liệu không khóa | **DENY** |

Đây là **policy minh họa**. Sản phẩm khác có thể định nghĩa editor, viewer và classification khác; cần ghi rõ quy tắc chứ không suy quyền chỉ từ tên role.

## 2. Target, condition, effect và decision

Một policy engine có thể có khái niệm **target** và **condition** riêng. Cấu trúc dưới đây là mô hình tư duy, không khẳng định mọi ngôn ngữ policy đều sử dụng đúng các tên trường này.

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Target** | Rule này xét loại yêu cầu nào? | Action là document.read, resourceType là document |
| **Condition** | Các thuộc tính hiện tại có thỏa điều kiện của rule không? | Cùng tenant, có ACL, MFA phù hợp |
| **Effect** | Khi rule hợp lệ và điều kiện thỏa thì trả kết quả gì? | PERMIT hoặc DENY |
| **Policy combining** | Nếu nhiều rule có kết quả khác nhau thì xử lý thế nào? | Deny-overrides, first-applicable hoặc phương án khác |
| **Decision cuối** | PEP có cho thực hiện action không? | Chỉ PERMIT hợp lệ mới được thực thi |

Ví dụ:

~~~yaml
# Cú pháp minh họa để giải thích khái niệm, không phải DSL của một engine cụ thể.
id: allow-confidential-document-read
target:
  resourceType: document
  action: document.read
effect: PERMIT
condition:
  all:
    - eq: [principal.status, active]
    - eq: [principal.activeTenantId, resource.tenantId]
    - hasPermission:
        principal: principal.id
        action: document.read
        resource: resource.id
    - any:
        - ne: [resource.classification, restricted]
        - eq: [context.mfaVerified, true]
~~~

Rule này không nói rằng mọi tài liệu đều được đọc khi MFA đúng. Vẫn cần **hasPermission** trên đối tượng thật, kiểm tra tenant và trạng thái account.

Nếu request là **document.delete** thì target không khớp, rule đọc này không áp dụng; nó **không cấp quyền delete**.

### 2.1. Các kết quả cần phân biệt

Một hệ thống policy có thể phân biệt:

- **PERMIT:** có rule phù hợp, điều kiện đã được đánh giá đáng tin và bộ kết hợp ra kết quả cho phép.
- **DENY:** có rule từ chối hoặc quyết định cuối buộc chặn.
- **NOT_APPLICABLE:** rule/policy không áp dụng hoặc không có bằng chứng cho phép trong phạm vi đang xét.
- **INDETERMINATE:** không thể đánh giá chắc chắn vì thiếu dữ liệu, lỗi kiểu, timeout PIP/PDP hay lỗi engine.

**NOT_APPLICABLE không đồng nghĩa PERMIT; INDETERMINATE càng không được tự đổi thành PERMIT.** PEP phải áp dụng chính sách mặc định từ chối khi không có quyết định cho phép đáng tin.

Một số engine chỉ trả boolean, một số có các trạng thái trung gian phong phú hơn. Khi thiết kế phải **xác định semantics thực tế** của engine, bao gồm cách phân biệt condition false, attribute missing, target mismatch và lỗi đánh giá.

## 3. Bốn nguồn thuộc tính của ABAC

ABAC không chỉ lấy thuộc tính từ user. Một policy condition thường tham chiếu bốn nhóm dữ liệu.

| Nhóm | Thuộc tính ví dụ | Nguồn dữ liệu nên tin |
| --- | --- | --- |
| **Principal/subject** | userId, accountStatus, department, employmentType, nhóm/role, tenant membership | Identity/session đã xác thực; hệ thống nhân sự hoặc membership/PIP có thẩm quyền |
| **Action** | document.read, document.export, invoice.approve | Action chuẩn hóa tại API/service, không tin body do client khai |
| **Resource/object** | resourceId, tenantId, ownerId, projectId, classification, state, legalHold | Database/PIP/resource service quản lý tài nguyên thật |
| **Environment/context** | mfaVerified, authnAge, thời điểm, networkZone, purpose, riskScore | Nguồn xác thực/thiết bị/network tin cậy và context server đã xác minh |

### 3.1. Attribute khác claim tự khai

Client có thể gửi:

~~~http
GET /api/tenants/north/documents/doc-99
X-Role: admin
X-Tenant-Id: north
X-Mfa-Verified: true
~~~

Ba header trên **không đủ** để xác minh role, tenant thật của document hay trạng thái MFA. Nếu server chuyển thẳng vào condition thì attacker có thể tự tạo các thuộc tính làm rule cho phép.

Quy trình đúng:

1. PEP xác thực caller và xác định principal từ token/session đã xác minh.
2. Server xác định action từ endpoint/ngữ nghĩa nghiệp vụ.
3. Server hoặc PDP/PIP tải metadata **đúng resource ID** từ nguồn có thẩm quyền.
4. Membership, ACL, owner, classification và trạng thái được xác minh với dữ liệu hiện hành theo hợp đồng.
5. Context MFA phải dựa vào kết quả xác thực đáng tin, đúng phiên và thời hạn.
6. PDP đánh giá condition; PEP chỉ thực thi sau một **PERMIT hợp lệ**.

Không phải mọi thuộc tính đều phải được truy vấn lại mỗi request, nhưng phải có **mô hình tin cậy, độ mới, scope và quy tắc thu hồi** rõ ràng.

### 3.2. Thuộc tính định danh và phân quyền có vòng đời khác nhau

Một JWT có thể chứng minh user đã đăng nhập nhưng role hoặc membership trong claim có thể cũ sau khi quyền bị thu hồi. Một thuộc tính trong token đã ký **không tự chứng minh nó vẫn là trạng thái quyền hiện hành**.

Với hành động nhạy cảm như export tài chính, delete hoặc policy.update, có thể cần kiểm tra grant tại PDP/PIP hoặc xác nhận phiên bản quyền hiện hành.

## 4. Toán tử và kiểu dữ liệu trong policy condition

Một điều kiện tốt phải nêu rõ **kiểu dữ liệu, ý nghĩa và đơn vị so sánh**. Không nên biến mọi thứ thành chuỗi rồi so sánh tùy ý.

| Nhóm toán tử | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- |
| **Bằng/khác** | department == finance | Kiểu dữ liệu và chuẩn hóa giá trị |
| **Số** | amount <= approvalLimit | Cùng đơn vị tiền tệ, cùng cách xử lý số thập phân |
| **Thời gian** | now < grantExpiresAt | UTC, thời gian máy chủ và biên hết hạn |
| **Tập hợp** | allowedRegions contains region | Phân biệt chứa phần tử với khớp tiền tố chuỗi |
| **Quan hệ** | resource.ownerId == principal.id | Owner lấy từ nguồn có thẩm quyền |
| **Scope** | resource in descendants(project-7) | Chỉ đi theo quan hệ kế thừa được định nghĩa |
| **Logic** | A AND B; A OR B; NOT A | Đảm bảo đầy đủ điều kiện bắt buộc và precedence |
| **Kiểm tra tồn tại** | attribute known/defined | Phân biệt thiếu dữ liệu và giá trị xác định là false |

### 4.1. AND — tất cả điều kiện bắt buộc

Một policy cho phép sửa tài liệu:

~~~text
ALLOW document.update IF
  principal.active
  AND principal.memberOf(resource.tenantId)
  AND principal.hasGrant(document.update, resource)
  AND resource.locked == false
~~~

Nếu bất kỳ điều kiện bắt buộc nào **được đánh giá chắc chắn là không thỏa**, rule không tạo PERMIT; nếu dữ liệu cần thiết **không thể xác minh**, việc cho phép cũng không an toàn.

### 4.2. OR — lựa chọn thay thế được phê duyệt

Ví dụ một policy cho phép đọc tài liệu khi user có **direct ACL read** hoặc **project role viewer**:

~~~text
hasDirectAcl(principal, document.read, resource)
OR hasProjectRole(principal, "viewer", resource.projectId)
~~~

Cần đặt các rào chắn chung **bên ngoài OR** nếu chúng phải áp dụng cho cả hai đường:

~~~text
principal.active
AND validTenantMembership(principal, resource.tenantId)
AND (
  hasDirectAcl(principal, document.read, resource)
  OR hasProjectRole(principal, "viewer", resource.projectId)
)
~~~

Mẫu sai:

~~~text
principal.active AND validTenantMembership AND hasDirectAcl
OR hasProjectRole
~~~

Nếu ngôn ngữ ưu tiên **AND** trước **OR**, đường **hasProjectRole** có thể vô tình bỏ qua các kiểm tra chung. Luôn dùng ngoặc rõ ràng, ngay cả khi engine hỗ trợ precedence mặc định.

### 4.3. NOT — tránh dùng để suy quyền từ thông tin thiếu

Mẫu nguy hiểm:

~~~text
ALLOW IF NOT resource.isPrivate
~~~

Nếu isPrivate bị thiếu hoặc được gán giá trị mặc định false khi parse, policy có thể cấp quyền nhầm.

An toàn hơn là dùng điều kiện **khẳng định tường minh** từ nguồn tin cậy:

~~~text
ALLOW article.read IF
  resource.visibility == "public"
  AND resource.publicationStatus == "published"
  AND resource.visibilityIsVerified == true
~~~

Đối với quyền công khai, rule này chỉ áp dụng cho action đọc và projection công khai, **không cấp quyền update/delete**.

### 4.4. Thời gian, vùng và đơn vị

Điều kiện nhạy cảm thời gian:

~~~text
now >= grant.validFrom
AND now < grant.expiresAt
~~~

Phải dùng đồng hồ server đáng tin, xử lý UTC và xác định ranh giới thời điểm kết thúc. Nếu hệ thống so sánh số tiền, cần cùng loại tiền, đơn vị và cách làm tròn; không dùng so sánh chuỗi kiểu **"100" < "20"**. Với vùng địa lý/network, không coi IP header do client tự khai là kết quả xác minh mạng nếu chưa có lớp proxy tin cậy.

## 5. Boolean thực tế: true, false và unknown

Trong code ứng dụng, nhiều biểu thức condition là boolean. Nhưng để quyết định quyền an toàn, cần phân biệt ít nhất:

| Tình huống | Ý nghĩa | Tác động tới PERMIT |
| --- | --- | --- |
| Điều kiện **true** | Dữ liệu hợp lệ, điều kiện được xác nhận thỏa | Có thể góp phần tạo PERMIT |
| Điều kiện **false** | Dữ liệu hợp lệ, điều kiện xác định không thỏa | Không cho rule này tạo PERMIT |
| Thuộc tính **không tồn tại** nhưng được mô hình hóa là trạng thái hợp lệ | Chẳng hạn user đã xác minh là không có membership | Thường không có ALLOW/hoặc DENY tùy policy |
| Thuộc tính **unavailable/unknown** | Không tải được hoặc không thể tin nguồn thuộc tính | Không được giả định true; fail closed |
| **Evaluation error** | Lỗi parse, lỗi kiểu, timeout PIP hoặc engine | Không tạo PERMIT; audit lỗi |

Hai trường hợp quan trọng:

- **Không có membership** là một sự thật đã được xác nhận: user không được grant tương ứng.
- **Không tải được membership do PIP lỗi** là tình trạng không biết, khác với việc đã xác nhận user không có quyền.

Nếu biến cả hai thành một giá trị boolean và nhất là để default true, hệ thống có thể mở quyền trái phép khi hạ tầng gặp lỗi.

### 5.1. Rule có condition false trả gì?

Điều này **phụ thuộc ngữ nghĩa của policy engine**. Trong một thiết kế, rule PERMIT có condition false trả **NOT_APPLICABLE**; trong thiết kế khác, logic application có thể trả **DENY** theo nhánh else.

Điểm bất biến ở PEP: **không có PERMIT hợp lệ thì không thực thi action được bảo vệ**. Không tự suy rằng “không thấy DENY nên cho phép”.

### 5.2. Ba trạng thái và short-circuit

Khi AND/OR có thuộc tính chưa biết, cần định nghĩa semantics của engine. Ví dụ:

~~~text
true AND unknown       -> không thể kết luận true
false AND unknown      -> không thể tạo PERMIT vì đã có điều kiện false
true OR unknown        -> có nhánh true, nhưng có thể còn rule DENY bắt buộc
false OR unknown       -> không thể kết luận true
~~~

Đây là **cách lý giải logic**, không phải bảng chân trị chuẩn áp dụng nguyên xi cho mọi engine. Một số engine có nhiều trạng thái indeterminate và cách kết hợp policy riêng. Dù đánh giá ngắn mạch, không được bỏ qua kiểm tra **DENY áp dụng độc lập**, điều kiện tenant bắt buộc hoặc obligation mà policy yêu cầu.

## 6. Kết hợp policy condition với RBAC

**RBAC** trả lời user có role/permission nào; **ABAC** bổ sung điều kiện để quyền đó được phép trong hoàn cảnh cụ thể.

Ví dụ:

~~~text
role: finance_analyst
  -> permission: invoice.read
  -> permission: invoice.export

Binding:
  principal = usr-42
  role = finance_analyst
  scope = tenant:north

ABAC condition for invoice.export:
  principal.active == true
  AND resource.tenantId == north
  AND grant scope covers resource
  AND context.mfaVerified == true
  AND resource.exportFrozen == false
~~~

Quyền export không tự mở rộng sang tenant south. MFA không tạo thêm một grant export; nó chỉ làm điều kiện của **grant đã có** có thể thỏa.

### 6.1. Quyền theo đối tượng và ownership

Một tài liệu có thể cho phép owner cập nhật nhưng không cho user khác, hoặc cấp ACL trực tiếp:

~~~text
PERMIT document.update IF
  principal.active
  AND resource.tenantId in principal.activeTenantMemberships
  AND (
    resource.ownerId == principal.id
    OR hasDirectAcl(principal, document.update, resource)
  )
  AND resource.locked == false
~~~

Owner, ACL và tenant của document phải lấy từ nguồn tin cậy; không tin **ownerId** từ JSON request. Nếu document được chia sẻ cho một user chỉ để đọc, không suy ra được xóa hoặc chỉnh sửa.

### 6.2. Từ chối bắt buộc và thuật toán kết hợp

Giả sử rule ALLOW từ role exporter cùng tồn tại với rule DENY khi hóa đơn bị **legalHold**:

~~~text
R1: PERMIT export IF role/scope/ABAC satisfied
R2: DENY export IF resource.legalHold == true
~~~

Nếu chính sách chọn **deny-overrides**, R2 thắng R1 khi cả hai áp dụng. Nếu engine chọn **permit-overrides** hoặc **first-applicable**, cần bảo đảm rule bắt buộc không bị che khuất.

**Không có một thuật toán kết hợp mặc định cho mọi nền tảng.** Thuật toán, thứ tự rule, điều kiện deny và ngữ nghĩa lỗi phải được công bố, cố định bằng version và kiểm thử.

## 7. Policy condition cho multi-tenant

Trong hệ thống có nhiều tenant, không nên viết điều kiện quá rộng như:

~~~text
principal.role == "admin"
~~~

Một role có thể có phạm vi **tenant, workspace, project hoặc object**. Điều kiện an toàn hơn phải xét:

~~~text
principal.active
AND principal.hasActiveMembership(resource.tenantId)
AND grant.action == requestedAction
AND grant.scope covers resource
AND resource.tenantId is verified
~~~

Tài nguyên **doc-99** có tenant thật **south**, nhưng client cố gọi URL **/tenants/north/documents/doc-99**. Nếu PDP lấy tenant từ path và chỉ so sánh với role admin ở north, sẽ có nguy cơ **Broken Object Level Authorization (BOLA/IDOR)**.

Quy trình đúng: server/PIP tải **tenant thật của doc-99** rồi đánh giá membership, grant và scope tương ứng. Nếu dữ liệu tenant thực thiếu hoặc mâu thuẫn, **không được PERMIT**.

### 7.1. Không trộn principal và context của tenant khác

Với user có hai membership, việc chuyển tenant đang chọn phải được xác thực; một quyết định PERMIT trong tenant north không tự áp dụng tại south. Cache decision phải bao gồm tenant/resource và những thuộc tính context có ảnh hưởng. Hãy kiểm tra rõ:

- Grant thuộc tenant nào?
- Resource thực thuộc tenant nào?
- Principal còn membership active trong tenant đó không?
- Có policy chia sẻ xuyên tenant riêng được phê duyệt không?
- Có rule DENY hoặc ABAC hạn chế ngay cả khi scope khớp không?

## 8. Từ policy condition tới PEP/PDP/PIP

~~~mermaid
flowchart TD
    A["Client gửi request"] --> B["PEP xác thực principal"]
    B --> C["PEP xác định action và resource cần bảo vệ"]
    C --> D["PDP xét target và policy condition"]
    D --> E["PIP cung cấp role, membership, ACL, metadata tin cậy"]
    E --> D
    D --> F{"Quyết định cuối là PERMIT hợp lệ?"}
    F -->|"Có"| G["PEP thực thi obligation và action"]
    F -->|"Không / lỗi"| H["PEP từ chối, ghi audit"]
    G --> I["Audit decision và execution outcome"]
~~~

**PEP** phải giữ quyền thực thi kết quả ở server. Một PDP trả DENY không bảo vệ được dữ liệu nếu route handler vẫn truy vấn và gửi nội dung. **PDP** chịu trách nhiệm đánh giá condition đúng ngữ nghĩa. **PIP** cung cấp dữ liệu có thẩm quyền, còn **PAP** quản lý, kiểm soát phiên bản và phát hành policy.

PEP không được nhận một boolean **isAllowed=true** do client gửi rồi coi đó là kết quả của PDP. Tương tự, PDP không được tự tin mọi assertion của PEP nếu hợp đồng không quy định rõ thuộc tính nào đã được xác minh, bằng nguồn nào và caller service có đủ thẩm quyền khai báo chúng hay không.

### 8.1. Khi PIP thiếu dữ liệu

- Không truy vấn được owner, tenant, membership hoặc classification cần thiết -> **INDETERMINATE/fail closed**.
- Kiểm chứng được membership không tồn tại -> điều kiện membership **false**, kết quả cuối không có PERMIT.
- Resource ID không tồn tại -> xử lý tài nguyên không tồn tại, không gán resource giả có classification public.
- Grant đã hết hạn -> không tạo ALLOW; đừng dùng cache với phiên bản grant cũ vượt thời hạn cho phép.
- PDP không phản hồi -> chặn hoặc thực hiện fallback đã được phê duyệt và đủ tin cậy; **không tự cho phép**.

## 9. Policy condition phải diễn đạt được và kiểm tra được

Một condition có chất lượng thường có các đặc điểm:

1. **Dễ hiểu:** điều kiện biểu thị một quy tắc nghiệp vụ có thể giải thích bằng ngôn ngữ tự nhiên.
2. **Có kiểu rõ ràng:** thuộc tính boolean, enum, tập hợp, thời gian, số hoặc quan hệ được định nghĩa.
3. **Nguồn tin cậy:** biết cơ quan nào sở hữu dữ liệu và điều gì xảy ra khi dữ liệu không sẵn sàng.
4. **Có scope:** quyền và điều kiện luôn gắn với tenant/object mà request thực sự tác động.
5. **Có thứ tự ưu tiên:** khi ALLOW và DENY cùng áp dụng, thuật toán kết hợp được xác định.
6. **Có version:** có thể giải thích kết quả theo chính sách và dữ liệu tại thời điểm đánh giá.
7. **Kiểm thử được:** viết được test case cho các giá trị biên, thiếu dữ liệu, xung đột rule và thay đổi đồng thời.
8. **Giới hạn chi phí:** tránh điều kiện quá đắt hoặc truy vấn graph sâu không giới hạn khiến PDP timeout hay bị lợi dụng gây DoS.

Một policy “ngắn gọn” nhưng không thể kiểm chứng nguồn dữ liệu hoặc không định nghĩa xử lý lỗi chưa chắc là policy tốt.
## 10. Ví dụ TypeScript: đánh giá condition an toàn

Ví dụ này xây một bộ đánh giá **minh họa** cho ba action: **document.read**, **document.export** và **document.delete**. Các quyền ứng viên đã được chuyển thành grant theo action và scope từ RBAC/ACL. Chính sách được chọn như sau:

- Principal phải active, có membership đúng tenant và resource không bị deleted.
- Grant phải đúng principal, action, tenant, scope và chưa hết hạn.
- Một rule **DENY tường minh** có hiệu lực thắng grant **ALLOW**.
- Document phân loại **restricted** hoặc action **document.export** cần MFA.
- **Document.delete** bị chặn nếu có **legalHold**.
- **Document.export** bị chặn nếu tài liệu có **exportFrozen**.
- Khi không có grant áp dụng thì **NOT_APPLICABLE** ở tầng policy ví dụ; PEP sẽ từ chối theo deny by default.
- Thuộc tính bắt buộc không thể tải từ nguồn tin cậy thì **INDETERMINATE**, không phải giá trị mặc định thuận lợi.

### 10.1. Mô hình dữ liệu và kết quả đánh giá

~~~typescript
type Action = "document.read" | "document.export" | "document.delete";
type Effect = "ALLOW" | "DENY";
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Evidence<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: "public" | "internal" | "restricted";
  legalHold: boolean;
  exportFrozen: boolean;
  deleted: boolean;
  version: number;
};

type Grant = {
  id: string;
  principalId: string;
  tenantId: string;
  action: Action;
  scopeType: "tenant" | "project" | "document";
  scopeId: string;
  effect: Effect;
  active: boolean;
  expiresAtMs: number | null;
};

type PolicyRequest = {
  principal: VerifiedPrincipal;
  action: Action;
  document: Evidence<Document | null>;
  membership: Evidence<Membership | null>;
  grants: Evidence<readonly Grant[]>;
  mfaVerified: Evidence<boolean>;
  nowMs: number; // Thời gian server tin cậy.
};

function scopeCovers(grant: Grant, resource: Document): boolean {
  if (grant.tenantId !== resource.tenantId) return false;
  switch (grant.scopeType) {
    case "tenant": return grant.scopeId === resource.tenantId;
    case "project": return grant.scopeId === resource.projectId;
    case "document": return grant.scopeId === resource.id;
  }
}

function matchesGrant(
  grant: Grant,
  principal: VerifiedPrincipal,
  action: Action,
  resource: Document,
  nowMs: number
): boolean {
  return grant.active
    && grant.principalId === principal.id
    && grant.action === action
    && (grant.expiresAtMs === null || grant.expiresAtMs > nowMs)
    && scopeCovers(grant, resource);
}

function evaluatePolicy(input: PolicyRequest): Decision {
  const { principal, action } = input;
  if (!principal.active) return "DENY";
  if (!Number.isFinite(input.nowMs)) return "INDETERMINATE";

  // Thiếu bằng chứng vì nguồn dữ liệu lỗi khác với biết chắc không có quyền.
  if (input.document.kind === "unavailable"
      || input.membership.kind === "unavailable"
      || input.grants.kind === "unavailable") {
    return "INDETERMINATE";
  }

  const doc = input.document.value;
  if (doc === null) return "DENY"; // Không tìm thấy object thật.
  if (doc.deleted) return "DENY";

  if (principal.activeTenantId !== doc.tenantId) return "DENY";

  const membership = input.membership.value;
  if (membership === null
      || !membership.active
      || membership.principalId !== principal.id
      || membership.tenantId !== doc.tenantId) {
    return "DENY";
  }

  const applicable = input.grants.value.filter(grant =>
    matchesGrant(grant, principal, action, doc, input.nowMs)
  );

  if (applicable.some(grant => grant.effect === "DENY")) {
    return "DENY"; // Deny-overrides theo mô hình ví dụ.
  }

  if (!applicable.some(grant => grant.effect === "ALLOW")) {
    return "NOT_APPLICABLE";
  }

  // Các rào chắn ABAC chung ở mức tài nguyên/action.
  if (action === "document.delete" && doc.legalHold) return "DENY";
  if (action === "document.export" && doc.exportFrozen) return "DENY";

  const requiresMfa =
    doc.classification === "restricted"
    || action === "document.export";

  if (requiresMfa) {
    if (input.mfaVerified.kind === "unavailable") {
      return "INDETERMINATE";
    }
    if (!input.mfaVerified.value) return "DENY";
  }

  return "PERMIT";
}
~~~

Đây **không phải policy engine đầy đủ** và không nên copy thẳng vào hệ thống sản xuất mà không bổ sung kiểm soát. Mục đích là làm rõ hai đặc điểm: **condition chỉ tạo PERMIT từ dữ liệu đã biết** và **scope/grant hợp lệ vẫn phải vượt qua điều kiện ABAC**.

Ví dụ hành vi:

~~~text
User active + membership north + ALLOW document.read cho doc-81
    + internal + chưa MFA                     -> PERMIT

Cùng user, cùng doc-81, action document.export
    + ALLOW export hợp lệ + chưa MFA           -> DENY

Document restricted + ALLOW read + MFA unavailable
                                                  -> INDETERMINATE

Không có grant khớp document.delete             -> NOT_APPLICABLE
    => PEP chặn theo deny by default

Có ALLOW delete + legalHold == true             -> DENY

Có ALLOW và DENY cùng khớp                      -> DENY

Không tải được membership do PIP timeout        -> INDETERMINATE
    => PEP chặn do fail closed
~~~

### 10.2. Những giới hạn cần bổ sung trước production

**Nguồn dữ liệu:** **VerifiedPrincipal** phải đến từ tầng xác thực; **Document**, **Membership** và **Grant** phải được server/PIP tải từ nguồn có thẩm quyền. **Evidence.known** không phải chứng minh mật mã; code gọi có thể tạo đối tượng sai nếu không validate nguồn và runtime schema. Không cho client tự điền **known** vào request PDP công khai.

**Policy combining:** Mã chỉ kết hợp một tập grant cho action và resource cụ thể, chưa xử lý toàn bộ role hierarchy, chính sách độc lập, ABAC nhiều tầng, delegation và obligation. Chính sách phủ định độc lập như **account banned** hoặc **tenant suspended** có thể phải được kiểm tra trước khi áp dụng grant.

**Độ mới:** Membership, grant, MFA và metadata tài liệu có thể bị thu hồi hoặc thay đổi trong thời gian xử lý. Cần chiến lược TTL, authorization epoch, invalidation hoặc kiểm tra transaction tương ứng.

**Thao tác thực tế:** PERMIT tại thời điểm gọi hàm **không tự thực thi** việc khóa dữ liệu hay phiên bản tài nguyên. Ví dụ action delete phải bảo đảm legal hold không thay đổi giữa kiểm tra và mutation theo yêu cầu nghiệp vụ.

**Kiểu dữ liệu:** TypeScript chỉ có kiểm tra tĩnh; dữ liệu từ JSON, DB adapter hoặc PIP phải được xác thực schema, kiểu enum, số thời gian và ID. Giá trị không hợp lệ không được tự coerce thành thuộc tính thuận lợi.

**Thời gian:** Input nowMs được giả định là timestamp đáng tin từ server. Nếu dùng thời gian client hoặc không kiểm soát đồng hồ, grant có thể được sử dụng trước/sau thời hạn ngoài dự kiến.

**Tài nguyên công khai:** Ví dụ yêu cầu principal có membership. Nếu sản phẩm có tài nguyên công khai dành cho anonymous, cần **rule PERMIT riêng theo action read và trạng thái public đã xác minh**, không tự bỏ qua mọi điều kiện vì document.classification là public.

### 10.3. PEP phải xử lý kết quả ra sao?

~~~typescript
function canEnforce(decision: Decision): boolean {
  return decision === "PERMIT";
}

// Pseudocode dùng tại server:
const decision = evaluatePolicy(serverVerifiedPolicyRequest);

if (!canEnforce(decision)) {
  recordAuthorizationAudit(decision);
  // Chặn request; chọn HTTP 403/404/503 theo hợp đồng.
} else {
  // Cần kiểm tra obligation và ràng buộc dữ liệu khi thực thi.
  performAuthorizedAction();
}
~~~

**Không bao giờ viết điều kiện kiểu decision khác DENY thì được phép.** Cách đó biến **NOT_APPLICABLE**, **INDETERMINATE** và lỗi không nhận dạng thành đường cấp quyền.

## 11. Condition trong policy ngôn ngữ khai báo

Tách chính sách khỏi code nghiệp vụ có thể giúp review, phiên bản hóa và kiểm thử. Tuy nhiên policy DSL phải có **semantics rõ ràng** và công cụ quản trị an toàn. Ví dụ:

~~~yaml
# Ví dụ cấu hình mang tính diễn giải, không thuộc cú pháp của engine cụ thể.
policyId: document-export-v3
target:
  resourceType: document
  action: document.export
effect: PERMIT
condition:
  all:
    - principalAccountIsActive: true
    - verifiedTenantMembership:
        principalRef: principal.id
        tenantRef: resource.tenantId
    - grantCovers:
        principalRef: principal.id
        permission: document.export
        resourceRef: resource.id
    - equals: [context.mfaVerified, true]
    - equals: [resource.exportFrozen, false]
    - equals: [resource.legalHold, false]
    - lessThan: [context.now, grant.expiresAt]
obligations:
  - audit: export-sensitive-document
  - watermark: user-and-time
~~~

Lưu ý: **grant.expiresAt** có thể rỗng nếu grant không có hạn; cấu hình phải định nghĩa rõ cách xử lý trường hợp đó. Điều kiện trên mô tả **grant có thời hạn**. **Watermark** và **audit** chỉ là nghĩa vụ minh họa, không mặc định được mọi engine hay PEP hỗ trợ.

**Obligation không phải condition.** Condition quyết định có thể cấp quyền hay không; obligation là việc **bắt buộc PEP thực hiện nếu quyền được cấp**. Nếu PEP không thể thực hiện một nghĩa vụ bắt buộc, cần từ chối hoặc xử lý theo hợp đồng policy, không bỏ qua và trả toàn bộ dữ liệu.

### 11.1. Target quá rộng và rule áp sai action

Một policy chỉ định:

~~~text
target: all documents
effect: PERMIT
condition: principal.department == "finance"
~~~

rất dễ cấp quyền quá rộng nếu engine hiểu nó áp dụng cho **cả delete, export và share**. An toàn hơn là ghi cụ thể tập action hoặc dùng rule riêng cho từng action với điều kiện phù hợp.

Tương tự, điều kiện **principal.role == admin** không đủ nếu admin có scope project A mà request nhắm project B. Target/condition phải gồm **resource scope và tenant thực**.

## 12. Kiểm thử condition theo biên và nguồn thuộc tính

Kiểm thử không nên chỉ đưa một user có quyền và một user không có quyền. Cần bao phủ **kiểu dữ liệu, thời gian, dữ liệu thiếu, các tổ hợp logic và ranh giới tài nguyên**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User có grant đọc đúng document và membership đúng tenant | Có thể PERMIT khi mọi condition còn lại thỏa |
| User không có grant action cần gọi | Không PERMIT; mặc định DENY tại PEP |
| User có role ở tenant north nhưng document thuộc south | DENY |
| Client giả mạo tenantId trong URL/header | Không làm thay đổi tenant thật dùng để quyết định |
| Client gửi mfaVerified=true nhưng phiên chưa MFA | DENY hoặc không PERMIT |
| PIP trả **đã xác minh không có membership** | DENY |
| PIP không thể tải membership | INDETERMINATE/fail closed |
| Có ALLOW read nhưng action là delete | Không có PERMIT delete |
| Có ALLOW export nhưng exportFrozen=true | DENY |
| Document restricted, MFA chưa hoàn tất | DENY |
| Document restricted, không tải được trạng thái MFA | INDETERMINATE |
| Document đang legalHold, có grant delete | DENY |
| Grant vừa đến thời điểm expiresAt | Không PERMIT kể từ ranh giới hết hạn |
| Grant hết hạn nhưng cache vẫn giữ PERMIT | Quyết định không được dùng ngoài chính sách freshness |
| Condition AND bị thiếu một điều kiện bắt buộc | Test phát hiện PERMIT sai |
| Condition OR không được nhóm ngoặc rõ | Test phát hiện đường bỏ qua membership/active |
| Tài nguyên được chuyển project sau khi kiểm tra | Không dùng nhầm quyền scope cũ khi mutation |
| Hai rule trả PERMIT và DENY | Theo thuật toán kết hợp đã chọn, ví dụ deny-overrides trả DENY |
| API list trả nhiều tài liệu | Chỉ trả đối tượng thỏa scope và condition tương ứng |
| Batch export gồm một hóa đơn khác tenant | Không xuất ngoài quyền; chính sách atomic/partial phải rõ |
| PEP nhận kết quả PDP cho request/resource khác | Không thực thi quyết định sai ràng buộc |
| Service principal có quyền read nhưng gọi delete | DENY |
| Worker làm thay user, user đã bị thu hồi delegation | Chặn theo chính sách ủy quyền tại thời điểm thực thi |
| Client chọn classification=public cho resource private | Không thay đổi điều kiện dựa trên metadata từ server |
| Condition sai kiểu/enum hoặc policy engine timeout | INDETERMINATE/fail closed |
| PDP trả PERMIT kèm obligation bắt buộc nhưng PEP không thực hiện được | Không trả dữ liệu ngoài hợp đồng policy |

Test phải chạy tại **API/server**, không chỉ UI hoặc policy evaluator độc lập. Một policy condition viết đúng nhưng PEP chỉ kiểm tra ở endpoint đọc đơn lẻ, bỏ qua download, GraphQL hoặc batch, vẫn có thể tạo BOLA/IDOR.

## 13. Condition và tính nhất quán khi resource thay đổi

Một điều kiện đúng ở thời điểm **t1** có thể sai ở thời điểm **t2**:

1. User có grant delete trên doc-81.
2. PDP đánh giá **legalHold=false**, kết quả PERMIT.
3. Quản trị dữ liệu đặt **legalHold=true**.
4. Handler dùng PERMIT cũ để xóa document.

Đây là lỗi **time-of-check to time-of-use (TOCTOU)**. Tương tự, resource có thể chuyển tenant/project, owner thay đổi hoặc permission bị thu hồi trong lúc request đang chạy.

Biện pháp tùy yêu cầu nhất quán:

- Dùng **transaction** có mức cô lập và thứ tự khóa phù hợp khi có thể phối hợp kiểm tra/mutation.
- Dùng **optimistic concurrency** với phiên bản resource và cập nhật có điều kiện.
- Với quyền phụ thuộc grant ở database khác, dùng **authorization epoch**, kiểm tra lại có bảo đảm hoặc cơ chế đồng bộ đáp ứng SLA thu hồi.
- Với thao tác bất đồng bộ, kiểm tra condition ở lúc worker thực thi, trừ khi có delegation chốt trước đã được phê duyệt, có scope/expiry/revocation rõ ràng.

**Không phải cứ gọi PDP hai lần là giải quyết TOCTOU**: vẫn có race giữa kiểm tra cuối và commit dữ liệu. Phải định nghĩa cụ thể điều gì được đảm bảo ở thời điểm thực thi.

### 13.1. Cache quyết định có điều kiện

Không cache PERMIT chỉ theo resourceId hay action:

~~~text
KHÔNG AN TOÀN:
  cache["document.export"] = PERMIT
  cache["doc-81"] = PERMIT

CẦN RÀNG BUỘC:
  cache[principalId, actor/delegation, action, resourceId, tenantId,
        resourceVersion, policyVersion, authzEpoch, relevantContext]
      = decision
~~~

**RelevantContext** có thể bao gồm MFA level, loại thiết bị hoặc môi trường, tùy policy. Cache key tốt vẫn cần TTL và invalidation khi grant, tenant membership, classification, owner hoặc legalHold thay đổi. Nếu không bảo đảm độ mới cần thiết, phải fail closed; không tái sử dụng PERMIT cũ để vượt rule hiện hành.

## 14. Quản lý và kiểm toán policy condition

Một condition không chỉ là biểu thức chạy ở runtime. Nó có vòng đời **soạn, review, thử nghiệm, phát hành, quan sát và thu hồi**.

**PAP (Policy Administration Point)** phải giới hạn người có quyền sửa rule; một người có quyền đọc tài liệu không mặc nhiên được sửa policy cho phép đọc. Khi thay condition:

1. Xác định rule/target/effect và các tenant, action, resource bị ảnh hưởng.
2. Phân tích trường hợp **nới lỏng** và **siết chặt** quyền; không coi thay dấu so sánh là thay đổi nhỏ về bảo mật.
3. Chạy test matrix, bao gồm cả negative tests và dữ liệu thiếu.
4. Yêu cầu phê duyệt với thay đổi nhạy cảm; dùng version và có kế hoạch rollback.
5. Phân phối policy tới PDP/sidecar/caches, theo dõi consistency và version thực sự đang phục vụ.
6. Audit mọi thay đổi, người phê duyệt, thời điểm và sự kiện sử dụng quyền nhạy cảm sau phát hành.

### 14.1. Audit khi một condition không thỏa

Bản ghi minh họa:

~~~json
{
  "requestId": "req-962",
  "principalId": "usr-42",
  "actorServiceId": "document-api",
  "action": "document.export",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "policyId": "document-export-v3",
  "policyVersion": "v3",
  "authorizationDecision": "DENY",
  "reason": "mfa_required",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Không nên đưa nguyên **mật khẩu, token, vị trí chính xác, dữ liệu sức khỏe hay nội dung tài liệu** vào log chỉ để chứng minh condition. Ghi reason code đã chuẩn hóa và metadata tối thiểu; kiểm soát ai được xem audit theo tenant và vai trò.

Cần phân biệt **policy no match**, **condition false**, **attribute unavailable**, **policy evaluation error** để không nhầm thiếu quyền với sự cố PIP. Không nhất thiết trả mọi chi tiết cho client: để tránh tiết lộ sự tồn tại của tài nguyên, API có thể trả **404** thay cho **403** theo chính sách, nhưng audit nội bộ vẫn cần rõ nguyên nhân.

### 14.2. Metrics và cảnh báo

Các tín hiệu đáng theo dõi:

| Metric | Giá trị quan sát |
| --- | --- |
| Tỷ lệ DENY theo action/policy | Phát hiện condition mới khiến nhiều request bị chặn |
| Tỷ lệ INDETERMINATE | Lỗi nguồn thuộc tính, timeout hoặc không tương thích schema |
| Độ trễ PDP/PIP | Condition quá phức tạp hay truy vấn graph quá sâu |
| Tỷ lệ đổi quyết định sau phát hành policy | Tác động của policy mới tới người dùng |
| Truy cập xuyên tenant bị từ chối | Thử IDOR/BOLA hoặc client sai phạm vi |
| Mismatch giữa decision và execution | Có thể PEP bỏ qua điều kiện hoặc thực thi sai |
| Tần suất dùng quyền export/delete | Đánh giá privilege creep và thay đổi có rủi ro |

Một cảnh báo là dấu hiệu cần điều tra, không tự chứng minh có hành vi tấn công. Khi nhiều request bị từ chối sau thay đổi policy, cần đối chiếu rule version, PIP health, action và dữ liệu thực.

## 15. Những lỗi phổ biến khi viết condition

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra role, bỏ tenant/scope | Admin tenant A truy cập B | Ràng buộc grant với tenant/resource thật |
| Dùng thuộc tính client tự khai | Giả mạo owner, role, MFA hoặc classification | Server/PIP xác minh thuộc tính |
| Không phân biệt missing với false | Lỗi PIP bị coi là điều kiện thỏa | Evidence rõ và fail closed |
| Dùng OR thiếu ngoặc | Bỏ qua các điều kiện chung | Nhóm ràng buộc bắt buộc ngoài OR |
| Dùng NOT trên field nullable | Thiếu field bị mặc định thành public | So sánh giá trị khẳng định, schema rõ |
| Chỉ so sánh chuỗi quyền theo tiền tố | read bị suy thành readAll hoặc admin | Permission enum/ID chính xác |
| So sánh thời gian theo client clock | Vượt hạn grant | Thời gian server, UTC, biên được định nghĩa |
| Thiếu đơn vị/kiểu khi so số | Phê duyệt vượt hạn mức | Kiểu numeric/decimal và currency rõ |
| Chỉ kiểm tra một object của batch | Xuất dữ liệu object khác tenant | Kiểm từng object hoặc kiểm đủ tập |
| Coi PERMIT là toàn bộ nghĩa vụ | Bỏ qua masking/audit bắt buộc | PEP thực thi obligation hoặc chặn |
| Coi condition false là ALLOW vì không có DENY | Implicit allow | Chỉ PERMIT hợp lệ mới thực thi |
| Cache PERMIT thiếu context | MFA/ACL cũ tiếp tục mở quyền | Key, TTL, invalidate và version phù hợp |
| Condition đúng nhưng handler bypass PEP | API vẫn rò rỉ hoặc xóa dữ liệu | Enforce ở server trên mọi đường |
| Policy công khai quá rộng | Anonymous có cả update/delete | Target đúng action và public state |
| Quên condition khi move/revoke | TOCTOU và stale authorization | Điều kiện ghi, transaction/version, đồng bộ |

## 16. Bài tập tình huống: xuất báo cáo nhạy cảm theo điều kiện

**Bối cảnh:** Nền tảng SaaS có tenant **atlas** và **nova**. Một hệ thống báo cáo định nghĩa:

- Role **report_viewer** cho phép **report.read** ở scope đã gán.
- Role **report_exporter** cho phép **report.export** ở scope đã gán.
- Báo cáo có **tenantId**, **classification**, **exportFrozen** và **ownerId**.
- **Report.export** yêu cầu người dùng active, có membership tenant, grant bao phủ báo cáo, MFA và báo cáo không bị khóa export.
- Báo cáo **restricted** còn cần **approvalStatus=approved** từ workflow có thẩm quyền.
- User An là report_exporter ở atlas, chỉ là viewer ở nova.
- Báo cáo R1 thuộc atlas, internal, không khóa; R2 thuộc nova, restricted.
- Một PDP nhận thông tin principal/resource/context từ PEP; PIP tra membership và metadata báo cáo.

**Câu hỏi:**

1. An có quyền export R1 nếu chưa MFA không? Vì sao role exporter vẫn chưa đủ?
2. Nếu An gửi tenantId=atlas trong request nhưng resource là R2 thuộc nova, PDP phải dựa vào tenant nào?
3. Nếu An có MFA nhưng PIP không tải được approvalStatus của báo cáo restricted, có thể giả định đã approved không?
4. Một policy viết điều kiện: user.active AND hasGrant OR mfaVerified. Lỗ hổng có thể xuất hiện theo precedence nào?
5. Điều kiện **NOT report.exportFrozen** có an toàn khi exportFrozen có thể bị thiếu không?
6. Nếu PDP trả PERMIT cho R1 nhưng R1 chuyển sang restricted trước khi worker xuất file, cần làm gì?
7. Nếu một rule DENY exportFrozen và một rule PERMIT role-exporter cùng khớp, kết quả cuối phụ thuộc vào điều gì?
8. Chính sách có nên dùng **principal.role == report_exporter** mà không kiểm tra scope không?
9. Những test nào cần thêm cho API export theo batch và URL tải file sau khi job hoàn tất?
10. Audit nên lưu gì để phân biệt người dùng thiếu quyền với lỗi PIP?

**Gợi ý lời giải:**

1. **DENY**, vì MFA là điều kiện bắt buộc của action export, không phải một permission thay thế role.
2. **Tenant thực của R2 là nova**, truy xuất từ nguồn có thẩm quyền. Role exporter ở atlas không tự áp dụng tại nova.
3. **Không.** Dữ liệu cần thiết không thể xác minh phải dẫn tới INDETERMINATE/fail closed; không mặc định true.
4. Nếu OR có ưu tiên sau AND, chỉ mfaVerified=true có thể mở quyền dù account inactive hoặc thiếu grant. Phải nhóm các điều kiện chung cùng grant theo chủ đích.
5. Không an toàn nếu thiếu field bị đổi thành false. Dùng điều kiện rõ **exportFrozen == false** trên metadata đã xác minh; khi không xác minh được thì chặn.
6. Cần xét trạng thái, classification, grant và điều kiện theo thời điểm thực thi theo chính sách; dùng version hoặc cơ chế đồng bộ để tránh TOCTOU.
7. **Thuật toán kết hợp policy** đã cấu hình. Với deny-overrides, DENY thắng; không được dựa vào thứ tự tùy ý khi chưa định nghĩa.
8. Không. Phải kiểm tra role binding, tenant, scope và resource thực; tên role không tự chứng minh phạm vi.
9. Kiểm tra từng report trong batch, đúng tenant, export permission, MFA/approval, signed URL, delegation, revoke, cache và việc worker kiểm lại quyền.
10. Lưu requestId, principal/actor, tenant thực, action, resource, policyId/version, decision, reason code, enforcement và outcome; phân biệt **no_matching_grant** với **pip_unavailable**.

## 17. Checklist khi thiết kế policy condition

- [ ] Rule có target action/resource type rõ ràng, không mở rộng phạm vi ngầm.
- [ ] Mỗi condition được giải thích bằng quy tắc nghiệp vụ cụ thể.
- [ ] Principal, action, resource và context được lấy từ nguồn có thẩm quyền.
- [ ] Có kiểm tra tenant thực, object-level permission và phạm vi role/grant.
- [ ] Toán tử có kiểu và đơn vị rõ: số, thời gian, tập, enum, quan hệ.
- [ ] Dùng ngoặc khi kết hợp AND/OR; tránh NOT trên thuộc tính nullable.
- [ ] Phân biệt **false/không có grant** với **unavailable/evaluation error**.
- [ ] Không có PERMIT hoặc thiếu dữ liệu quan trọng thì **deny by default / fail closed**.
- [ ] Các rule DENY, policy combining và obligation được định nghĩa rõ.
- [ ] PEP thực thi quyết định ở server, kể cả download, batch và job.
- [ ] Cache và đồng thời xử lý đúng khi permission/resource/context thay đổi.
- [ ] Policy có owner, approval, version, audit, rollback và negative tests.
- [ ] Test BOLA/IDOR, cross-tenant, boundary time, PIP timeout và action mismatch.
- [ ] Audit ghi decision/reason và outcome đủ điều tra nhưng không lộ bí mật.

## Ghi nhớ

**Policy condition trong ABAC quy định điều kiện phải thỏa để một rule có thể cấp hoặc từ chối quyền.** Nó không phải bản thân permission, không thay thế role binding hay scope, và không biến một trạng thái MFA hoặc thuộc tính profile thành đặc quyền tự do. Một quyết định an toàn luôn dựa trên **principal, action, resource, context** và nguồn thuộc tính có thẩm quyền, kết hợp RBAC, ACL cấp đối tượng, tenant và các rule hạn chế theo semantics đã định. **Condition false không phải PERMIT; dữ liệu thiếu hoặc lỗi đánh giá phải fail closed.** Chính sách chỉ thực sự bảo vệ hệ thống khi PEP thực thi ở server, xử lý thời điểm dữ liệu thay đổi và có kiểm thử, kiểm toán đầy đủ cho những đường truy cập thực tế.



