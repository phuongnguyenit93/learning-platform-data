# Policy as code: quản lý chính sách phân quyền như mã nguồn

Trong một hệ thống nhiều tenant, quy tắc cấp quyền có thể bắt đầu rất đơn giản: “`admin` được đọc tài liệu, `editor` được sửa tài liệu của mình”. Nhưng khi thêm trạng thái tài liệu, chia sẻ theo nhóm, quyền cấp từng đối tượng và điều kiện bảo mật, các câu `if (role === "admin")` thường phân tán khắp controller, service, job và repository. Sửa một nhánh dễ bỏ sót nhánh khác; thiếu kiểm thử cho tình huống cross-tenant có thể dẫn đến IDOR/BOLA.

**Policy as code (PaC)** là cách biểu diễn, quản lý phiên bản, kiểm tra và phát hành **chính sách** dưới dạng tệp mã có cấu trúc, thay vì dựa vào quy tắc rải rác hoặc thao tác thủ công không thể truy vết. Với phân quyền, PaC giúp trả lời nhất quán câu hỏi: **chủ thể (subject) có được thực hiện hành động (action) trên tài nguyên (resource) trong ngữ cảnh (context) này hay không?**

Đây là bài thuộc chương **Policy management** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung tập trung vào RBAC, ABAC, quyền theo đối tượng và tenant, việc thực thi ở server, vòng đời chính sách, kiểm toán và kiểm thử các trường hợp vượt quyền.

## 1. Policy as code là gì, giải quyết vấn đề nào?

Một chính sách phân quyền không chỉ là bảng tên vai trò. Nó gồm các quy tắc từ dữ liệu đầu vào đến một **quyết định truy cập**. Thay vì viết ở nhiều nơi:

~~~typescript
// Controller A: kiểm tra thiếu tenant.
if (user.role === "admin") return document;

// Controller B: kiểm tra tenant nhưng không xét owner.
if (document.tenantId === tenantId && user.role === "editor") {
  return updateDocument();
}

// Background job C: tin userId, role gửi từ payload.
if (job.role === "admin") return exportAll();
~~~

Ta tách **policy** thành một thành phần có tên, có phiên bản, có bộ kiểm thử, được gọi từ các điểm thực thi quyền. Một policy có thể được viết bằng Rego (OPA), Cedar, một DSL nội bộ hoặc code thuần đã được đóng gói với quy trình kiểm soát rõ ràng. **PaC là phương pháp quản lý, không đồng nghĩa bắt buộc sử dụng một engine cụ thể.**

| Khi quy tắc bị phân tán | Khi quản lý theo policy as code |
|---|---|
| Không biết phiên bản quy tắc nào đang áp dụng | Có policy ID, version/hash và lịch sử thay đổi |
| Sửa ở API nhưng quên export/job | Mọi PEP dùng chung hợp đồng policy và được kiểm thử |
| Quyền được mô tả bằng lời, khó tái hiện | Policy, input schema và test case nằm trong Git |
| Không rõ ai phê duyệt sửa rule | Pull request, code review, approval và audit |
| Triển khai rule mới làm tăng lỗi 403 hàng loạt | Có test, policy diff, canary, telemetry, rollback |
| Thao tác trực tiếp lên production không được truy vết | Có pipeline phát hành và cơ chế thay đổi khẩn cấp được kiểm soát |

**PaC không tự động bảo đảm an toàn.** Một rule viết sai, thuộc tính đầu vào bị giả mạo, PEP không gọi policy hoặc query SQL thiếu tenant scope vẫn tạo lỗ hổng. Chất lượng phụ thuộc vào **nội dung policy, nguồn dữ liệu đáng tin, điểm cưỡng chế và vòng đời phát hành**.

## 2. Kiến trúc: ai viết policy, ai ra quyết định, ai thực thi?

Các thành phần thường gặp:

| Thành phần | Tên gọi | Trách nhiệm |
|---|---|---|
| **PAP** | Policy Administration Point | Soạn, phê duyệt, quản lý và phát hành policy |
| **PDP** | Policy Decision Point | Đánh giá input theo policy, trả quyết định ALLOW/DENY và metadata |
| **PEP** | Policy Enforcement Point | Chặn hoặc cho phép **thực sự** tại API, service, repository, job |
| **PIP** | Policy Information Point | Cung cấp thuộc tính cần đánh giá: membership, owner, tenant, trạng thái |
| **Audit/observability** | Log, trace, báo cáo | Ghi kết quả quyết định, phiên bản policy và thay đổi quyền |

~~~mermaid
flowchart TD
    A[Developer / Security: sửa policy] --> B[Git + code review]
    B --> C[CI: syntax + tests + invariants]
    C --> D[Release policy bundle đã kiểm soát]
    D --> E[PDP: policy theo version]
    R[API / service / background job] --> P[PEP: xác thực và định danh action]
    P --> I[PIP: membership, tenant, resource, context]
    I --> E
    E -->|ALLOW + policyVersion| P
    E -->|DENY / evaluation error| P
    P -->|ALLOW| DB[Database / operation có điều kiện quyền]
    P -->|DENY| X[403 hoặc 404 theo chính sách]
    P --> L[Audit decision và requestId]
~~~

Mỗi request thường cần:

1. **Authentication** để xác minh danh tính. Thiếu credential hợp lệ thường trả 401, chưa phải kết quả phân quyền.
2. **Xác định action** theo nghiệp vụ, ví dụ `document.read`, không chỉ dựa vào `GET`.
3. **Thu thập thuộc tính đáng tin**: subject ID từ token/phiên hợp lệ, membership theo tenant từ database, resource owner/visibility/status từ kho dữ liệu.
4. **Gọi PDP** với input đã chuẩn hóa, nhận ALLOW hoặc DENY (hoặc lỗi đánh giá).
5. **PEP cưỡng chế** kết quả: nếu không ALLOW, không được đọc/trả/sửa dữ liệu. Với object nhạy cảm có thể trả 404 để không lộ sự tồn tại.
6. **Truy cập dữ liệu có scope** và kiểm tra lại điều kiện cập nhật ở database khi có race hoặc hành động rủi ro cao.

Một hệ thống có thể chạy PDP như thư viện ngay trong process hoặc qua dịch vụ trung tâm. Cách nào cũng cần kiểm soát version, độ trễ, sẵn sàng và cách xử lý khi PDP không thể đánh giá.

### Quyết định không bằng việc thực thi

PDP trả `ALLOW` **không tự cập nhật được database**. PEP phải dùng quyết định đó đúng với **chủ thể, action, resource, tenant và thời điểm** đã xét. Không dùng quyết định `ALLOW document.read` cho `document.delete`, hoặc lấy kết quả cho tài liệu A để áp dụng lên tài liệu B.

Một service có nhiều điểm truy cập (REST, GraphQL, worker, CLI quản trị) phải kiểm soát các đường đó. Nếu repository có thể được gọi trực tiếp mà không qua PEP tương ứng, policy đẹp đến đâu cũng bị bỏ qua.

## 3. Hợp đồng input: dữ liệu phải được xác minh

Một policy cần một **authorization request** rõ ràng. Ví dụ đọc tài liệu trong tenant A:

~~~json
{
  "subject": {
    "id": "user-Binh",
    "authenticated": true
  },
  "action": "document.read",
  "tenant": {
    "id": "tenant-A",
    "status": "active"
  },
  "membership": {
    "user_id": "user-Binh",
    "tenant_id": "tenant-A",
    "status": "active",
    "role": "reader"
  },
  "resource": {
    "id": "doc-21",
    "tenant_id": "tenant-A",
    "owner_id": "user-An",
    "visibility": "tenant",
    "status": "draft"
  }
}
~~~

Không được để client tự gửi toàn bộ JSON này rồi tin vào `authenticated`, `membership.role` hoặc `resource.owner_id`. Đây là **input do server/PIP tạo sau khi xác thực và tra cứu trạng thái**. Client có thể đề xuất `tenantId`, `documentId`, action muốn làm; server mới xác định quan hệ thực tế và thuộc tính dùng ra quyết định.

| Thuộc tính | Nguồn tin cậy | Lỗi phổ biến |
|---|---|---|
| `subject.id` | Session/token đã xác minh chữ ký, issuer, audience, hạn dùng | Lấy từ body `userId` hoặc header giả mạo |
| `tenant.id` | Tenant được yêu cầu **và** được server xác minh | Coi `X-Tenant-Id` là bằng chứng có quyền |
| `membership.role/status` | Database/dịch vụ membership có thẩm quyền | Dùng claim role đã cũ sau khi quyền bị thu hồi |
| `resource.tenant_id/owner_id` | Repository có scope/thuộc tính đã kiểm chứng | Lấy owner do client khai |
| `resource.status/visibility` | Trạng thái tại thời điểm đánh giá | Dùng dữ liệu cũ từ cache không invalidation |
| `context` | Thời gian server, mức xác thực, dữ liệu ngữ cảnh đáng tin | Cho client tự quyết định `stepUpPassed=true` |

**Dữ liệu thiếu phải dẫn đến deny an toàn.** Nếu membership service không hoạt động, không được cấp quyền chỉ vì role/tenant trong request có vẻ hợp lý. Nếu policy kiểm tra thời gian, timezone và clock phải được định nghĩa nhất quán.

Đối với dữ liệu dùng nhiều tenant, cần chuẩn hóa định danh và ràng buộc tenant ở **query thực tế**; không thể chỉ so sánh chuỗi trong rule rồi đọc tài nguyên bằng `findById` không scope.

## 4. Viết một policy Rego minh họa RBAC, ABAC và tenant

Ví dụ sử dụng ngôn ngữ **Rego của Open Policy Agent (OPA)** để diễn đạt policy đọc/sửa tài liệu. Ví dụ minh họa cú pháp Rego v1 và yêu cầu môi trường OPA hỗ trợ cú pháp này.

Chính sách nghiệp vụ:

- Chỉ chủ thể đã xác thực và có membership **active** trong đúng tenant active mới được xét.
- Tài liệu phải thuộc chính tenant đó và chưa bị xóa.
- `admin` đọc được tài liệu trong tenant.
- Chủ sở hữu tài liệu đọc được tài liệu của mình.
- Mọi thành viên active đọc được tài liệu có `visibility = "tenant"`.
- `editor` hoặc `admin` chỉ **sửa bản nháp do chính mình sở hữu**.
- Mọi action hoặc trường hợp không khớp được **DENY mặc định**.

Tệp minh họa `policies/document.rego`:

~~~rego
package authz.document

import rego.v1

default allow := false

valid_context if {
    input.subject.authenticated == true
    input.subject.id == input.membership.user_id
    input.membership.status == "active"

    input.tenant.status == "active"
    input.membership.tenant_id == input.tenant.id
    input.resource.tenant_id == input.tenant.id
    input.resource.status != "deleted"
}

# Admin active trong tenant được đọc tài liệu thuộc tenant.
allow if {
    valid_context
    input.action == "document.read"
    input.membership.role == "admin"
}

# Chủ sở hữu hợp lệ được đọc tài liệu của mình.
allow if {
    valid_context
    input.action == "document.read"
    input.resource.owner_id == input.subject.id
}

# Tài liệu chia sẻ toàn tenant: thành viên active được đọc.
allow if {
    valid_context
    input.action == "document.read"
    input.resource.visibility == "tenant"
}

# Sửa bản nháp của chính mình, có role đủ mạnh.
allow if {
    valid_context
    input.action == "document.update"
    input.membership.role in {"editor", "admin"}
    input.resource.owner_id == input.subject.id
    input.resource.status == "draft"
}
~~~

**Cách đọc:** mỗi rule `allow if { ... }` là một cách đủ điều kiện để được cho phép. Nếu không rule nào thỏa, `default allow := false` bảo đảm deny. Mọi nhánh ALLOW đều bắt đầu với `valid_context`, nên không có nhánh quên kiểm tra tenant hoặc membership.

Một số bài học rút ra từ ví dụ:

- **RBAC:** `membership.role` xác định năng lực cơ bản của người dùng.
- **ABAC:** `owner_id`, `visibility`, `status` và tenant của tài liệu giới hạn ngữ cảnh cấp quyền.
- **Object-level authorization:** policy xét *document cụ thể*, không chỉ tên endpoint.
- **Tenant isolation:** quan hệ tenant của membership và resource đều phải nhất quán.
- **Default deny:** action `document.delete` không được cấp vì chưa có rule.
- **Policy as code:** rule có thể review, chạy test và gắn version cùng một release.

Đây là chính sách **minh họa**, không phải mô hình phân quyền thích hợp cho mọi sản phẩm. Đặc biệt, việc cho mọi thành viên xem `visibility=tenant` là một quyết định nghiệp vụ cụ thể; nếu dữ liệu có classification, nhóm hoặc nhãn bảo mật thì phải đưa các điều kiện đó vào rule.

### Tránh policy cho phép mơ hồ

Không đặt điều kiện `tenant.status="active"` vào một nhánh ALLOW nhưng bỏ qua ở nhánh khác. Khi có nhiều policy độc lập (RBAC, data classification, legal hold), cần định nghĩa **quy tắc kết hợp**: ví dụ `DENY` bắt buộc có ưu tiên hơn các `ALLOW`, hoặc tất cả điều kiện bảo vệ phải đúng. Đừng giả định tên engine tự cung cấp semantics mong muốn; hãy biểu diễn và kiểm thử chúng một cách tường minh.

Nếu policy có `deny_reasons` để phục vụ audit, không nên dựa vào thứ tự các rule để chọn “lý do duy nhất” khi nhiều điều kiện sai. Có thể trả danh sách mã lý do đã chuẩn hóa hoặc một reason ổn định theo ưu tiên được định nghĩa; không để error body tiết lộ chi tiết tenant/resource cho người không có quyền.

## 5. Kiểm thử policy là phần của mã nguồn

Một policy được review nhưng không có **bộ test DENY** vẫn dễ bị lỗi khi có nhiều điều kiện OR. Kiểm thử phải bao phủ cả trường hợp thông thường và trạng thái không có quyền.

Ví dụ tệp `tests/document_test.rego` đặt cạnh policy (cú pháp Rego v1):

~~~rego
package authz.document_test

import rego.v1
import data.authz.document

base := {
    "subject": {"id": "user-Binh", "authenticated": true},
    "action": "document.read",
    "tenant": {"id": "tenant-A", "status": "active"},
    "membership": {
        "user_id": "user-Binh",
        "tenant_id": "tenant-A",
        "status": "active",
        "role": "reader"
    },
    "resource": {
        "id": "doc-21",
        "tenant_id": "tenant-A",
        "owner_id": "user-An",
        "visibility": "tenant",
        "status": "draft"
    }
}

test_member_reads_tenant_visible if {
    document.allow with input as base
}

test_cross_tenant_denied if {
    foreign_doc := object.union(
        base,
        {"resource": object.union(base.resource, {"tenant_id": "tenant-B"})}
    )
    not document.allow with input as foreign_doc
}

test_reader_cannot_update if {
    update_request := object.union(base, {"action": "document.update"})
    not document.allow with input as update_request
}

test_editor_updates_own_draft if {
    editor_request := object.union(base, {
        "action": "document.update",
        "membership": object.union(base.membership, {"role": "editor"}),
        "resource": object.union(base.resource, {"owner_id": "user-Binh"})
    })
    document.allow with input as editor_request
}

test_inactive_membership_denied if {
    inactive := object.union(base, {
        "membership": object.union(base.membership, {"status": "suspended"})
    })
    not document.allow with input as inactive
}
~~~

Các lệnh minh họa có thể tích hợp vào CI khi công cụ OPA tương thích đã được cài đặt:

~~~bash
opa check --strict policies/ tests/
opa test policies/ tests/ -v
~~~

Bài không chạy các lệnh này trong workspace; mục đích là minh họa cách cấu hình test tự động khi sử dụng OPA.

**Lưu ý đặc biệt:** test policy với JSON giả lập **không chứng minh ứng dụng tạo input an toàn**. Cần test tích hợp với dữ liệu thật để bảo đảm role, membership, tenant và owner đến từ server, PEP thật có gọi đúng entrypoint, và repository không bỏ sót điều kiện tenant.

### Ma trận test tối thiểu

| Tình huống | Kết quả mong đợi |
|---|---|
| Thành viên active tenant A đọc tài liệu tenant-visible ở A | ALLOW |
| Reader active sửa tài liệu của mình | DENY nếu policy chỉ cho editor/admin sửa |
| Editor sửa bản nháp của mình trong A | ALLOW |
| Editor sửa bản nháp của người khác | DENY |
| Admin A đọc tài liệu tenant B | DENY |
| Thành viên bị suspended nhưng role vẫn là admin | DENY |
| Tài liệu đã xóa hoặc tenant bị suspended | DENY |
| User có role hợp lệ nhưng membership thuộc tenant khác | DENY |
| Thiếu `membership`, `tenant`, `resource` hoặc thuộc tính bắt buộc | DENY |
| Action `document.delete` không có rule | DENY |
| Client tự thêm `role=admin` vào request | Server không sử dụng role chưa được xác minh |
| Quyền/ACL bị thu hồi sau khi cache ALLOW | Quyết định mới không còn ALLOW |
| Policy store/PDP lỗi hoặc timeout | PEP fail closed; không thực thi action |

Nên bổ sung **property-based tests** cho invariant như “không bao giờ ALLOW nếu resource tenant khác membership tenant” hoặc “mất membership không được làm tăng quyền”. Với policy quan trọng, có thể kiểm thử chênh lệch bằng cách so sánh kết quả giữa version cũ và version mới trên một tập input tổng hợp **không chứa dữ liệu người dùng nhạy cảm**.

## 6. Tổ chức repository policy as code

Một cấu trúc tham khảo:

~~~text
authorization/
  policies/
    document.rego
    membership.rego
    tenant_admin.rego
  tests/
    document_test.rego
    membership_test.rego
    tenant_admin_test.rego
  schemas/
    authorization-input.schema.json
    decision-output.schema.json
  fixtures/
    tenant-boundary-cases.json
  docs/
    policy-owners.md
    threat-model.md
  releases/
    policy-manifest.example.json
~~~

Không bắt buộc dự án nào cũng phải dùng layout này. Quan trọng là mỗi policy có **owner, phiên bản, input contract, phạm vi áp dụng, cách kết hợp, bộ test và quy trình phê duyệt**.

### Review policy như code có tác động bảo mật

Một pull request thay đổi policy nên chỉ rõ:

- **Lý do nghiệp vụ:** quy tắc nào cần thay và ai chịu trách nhiệm.
- **Ảnh hưởng ALLOW/DENY:** action, role, resource, tenant và nhóm tình huống nào thay đổi.
- **Mức tăng/giảm quyền:** mở rộng quyền cho ai và có nguy cơ leo thang không.
- **Test mới:** một test ALLOW hợp lệ và các test DENY bảo vệ ranh giới.
- **Tương thích input:** có thêm thuộc tính mới không; những service cũ thiếu trường đó sẽ ra sao.
- **Chiến lược phát hành:** rollout, theo dõi, rollback và điều kiện dừng.

Đối với thay đổi có rủi ro cao (mở rộng quyền admin, cho phép cross-project, thay quy tắc owner), nên yêu cầu **review độc lập** bởi người sở hữu chính sách/bảo mật. Không cho người viết tự phê duyệt toàn bộ thay đổi nhạy cảm theo cách bỏ qua kiểm soát.

**Quyền sửa repository policy cũng là quyền bảo mật.** Bảo vệ branch, kiểm soát CI secrets, review người có quyền cấu hình pipeline và log/audit mọi lần publish. Nếu kẻ tấn công sửa được policy hoặc bundle trước khi tới PDP, một PEP thực thi đúng vẫn có thể cho phép sai.

## 7. Quy trình CI/CD và phát hành phiên bản

Một policy release nên đi qua các cổng kiểm soát, không dựa vào việc sửa trực tiếp trong môi trường production.

~~~mermaid
flowchart LR
    A[Pull request policy] --> B[Format/schema/lint]
    B --> C[Policy unit tests]
    C --> D[Invariant + integration tests]
    D --> E[Review bảo mật]
    E --> F[Build signed/versioned artifact]
    F --> G[Staging + shadow evaluation]
    G --> H[Canary]
    H --> I[Promote / rollback]
~~~

Quy trình thực tế có thể gồm:

1. **Validate:** parse/cú pháp, schema input/output, kiểm tra tên policy/entrypoint.
2. **Test:** tình huống hợp lệ, âm tính, cross-tenant, giới hạn quyền cấp đối tượng, thiếu dữ liệu.
3. **Diff:** so sánh các quyết định cũ–mới trên fixture; đánh dấu các thay đổi DENY → ALLOW để review kỹ hơn.
4. **Build:** tạo artifact/bundle bất biến, gắn Git commit SHA, policy ID và version/hash.
5. **Sign/publish:** bảo vệ đường phân phối artifact (chữ ký/chứng thực nguồn nếu dùng), khóa quyền publish, kiểm tra integrity khi nhận.
6. **Stage:** thử trên dữ liệu giả hoặc dữ liệu đã được xử lý phù hợp quyền riêng tư.
7. **Canary:** triển khai cho một phạm vi nhỏ đã được kiểm soát; theo dõi tỷ lệ DENY/ALLOW và lỗi PDP.
8. **Promote:** tăng phạm vi sau khi đáp ứng tiêu chí; có khả năng rollback về version đã biết an toàn.

**Không cho phép tất cả PR chỉ vì test xanh.** Test không thể bao phủ vô hạn trạng thái và có thể viết sai. Review dựa trên mô hình đe dọa và tác động thực tế vẫn cần thiết.

### Manifest release minh họa

~~~json
{
  "policySet": "tenant-documents",
  "version": "2026.11.28-rc2",
  "gitCommit": "f3e7a21",
  "bundleDigest": "sha256:<digest-of-built-artifact>",
  "entrypoints": ["data.authz.document.allow"],
  "inputSchemaVersion": "2",
  "decisionSchemaVersion": "1",
  "reviewedBy": ["security-reviewer", "service-owner"],
  "status": "candidate"
}
~~~

Digest ở đây là placeholder, không phải checksum thật. Version giúp kiểm toán và đối chiếu; **không dùng chuỗi version tự khai làm bằng chứng artifact an toàn**. Với bundle được ký, cần xác thực chữ ký và nguồn phân phối bằng các khóa đáng tin cậy.

Khi nhiều PDP instance chạy cùng lúc, deployment thường có giai đoạn **mixed versions**. Nên ghi version trong mỗi decision và đo tỉ lệ instance đã nhận bundle mới; không giả định mọi request đều dùng cùng policy ngay lập tức.

## 8. Thay đổi chính sách không được vô hiệu hóa kiểm soát tại database

PaC định nghĩa **quy tắc cấp quyền**, còn dữ liệu trong database phải được thao tác đúng phạm vi. Ví dụ, policy cho phép `editor` sửa bản nháp do mình sở hữu trong tenant A. Nếu service chỉ gọi PDP rồi thực hiện:

~~~sql
-- NGUY HIỂM: điều kiện cập nhật không có tenant, owner, status.
UPDATE documents
SET title = $1
WHERE id = $2;
~~~

thì khi resource thay đổi sau lúc đánh giá policy, hoặc nếu ID bị trùng/chọn nhầm, thao tác có thể vượt scope. Cần ràng buộc các điều kiện tại thời điểm ghi:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Tham số `$3` là tenant đã xác minh, `$4` là actor đã xác thực, `$5` là version mục tiêu lúc policy được đánh giá. Điều kiện SQL này chỉ thể hiện chính sách ví dụ ở mục 4; hệ thống thực phải bảo đảm **logic của PEP/PDP và repository tương thích**, đồng thời cập nhật khi policy thay đổi. Một query hard-code theo policy cũ có thể vô hiệu hóa quyền mới hoặc mở quyền ngoài dự kiến.

Nếu UPDATE không trả hàng, server phải coi là không thực thi thành công và xử lý conflict/deny theo chính sách; **không báo thành công dựa trên ALLOW đã đánh giá trước đó**. Với quy trình nhiều bước, dùng transaction, khóa hàng hoặc optimistic concurrency để hạn chế TOCTOU.

Đối với read/list/search/count/export, cũng phải đưa bộ lọc tenant/đối tượng vào query được bảo vệ. Lấy toàn bộ dữ liệu rồi lọc trong controller không tốt: dữ liệu có thể bị log, cache, phân trang hoặc xuất nhầm trước khi lọc. PostgreSQL Row-Level Security có thể đóng vai trò phòng vệ bổ sung, nhưng policy RLS và ngữ cảnh tenant của kết nối cũng phải được quản lý, kiểm thử; RLS không tự thay thế xác thực và kiểm tra action ở service.

## 9. Policy data, cache và thu hồi quyền

Bên cạnh file policy, PDP cần dữ liệu động: role, membership, ACL, owner, trạng thái resource hoặc approval. **Version của policy code không đồng nghĩa version của quyền hiện tại**.

Ví dụ:

~~~text
T0: policy v7 cho editor đọc tài liệu được chia sẻ.
T1: user Bình có membership active → ALLOW.
T2: admin thu hồi membership của Bình.
T3: policy code vẫn là v7.
T4: nếu PDP lấy role/membership từ cache cũ → ALLOW sai.
~~~

Cần xác định nguồn sự thật và chiến lược làm mới:

| Dữ liệu | Khả năng thay đổi | Lưu ý |
|---|---|---|
| Policy code / bundle | Theo release | Hash/version rõ ràng, staged rollout |
| Role definition | Khi người quản trị sửa policy | Có revision và quy trình audit/change review |
| Membership/role assignment | Có thể bị thu hồi bất cứ lúc nào | Cache/invalidation có bảo đảm phù hợp mục tiêu revoke |
| ACL/ownership | Theo thay đổi đối tượng | Kiểm tra object hiện hành hoặc version đáng tin |
| Context thời gian / step-up | Có thể thay đổi trong từng request | Không dùng lâu dài một decision được tính ở ngữ cảnh cũ |
| Decision cache | Phụ thuộc tất cả thuộc tính trên | Key có subject–action–resource–context và phiên bản cần thiết |

Với hành động rủi ro cao như cấp admin, xóa tenant, chuyển tiền, **không được dựa vào ALLOW cache đã cũ**. Nên đánh giá quyền tại thời điểm thực thi và bảo vệ điều kiện UPDATE trong transaction.

Nếu một dịch vụ thuộc tính bị lỗi, không chuyển sang đọc role từ body hoặc cache không có giới hạn chỉ để giữ tính sẵn sàng. **Fail closed**: ngăn thao tác không được xác minh, ghi evaluation error và thông báo lỗi phù hợp mà không lộ dữ liệu.

## 10. Shadow evaluation, canary và rollback

Thay đổi policy không chỉ làm một số người bị từ chối; nó cũng có thể **cho phép những thao tác trước đây bị từ chối**. Đây là dạng thay đổi phải đặc biệt chú ý.

**Shadow evaluation** là chạy policy mới trên input đại diện để so sánh kết quả mà **không dùng quyết định shadow để cấp quyền**. Ví dụ production dùng v7; đồng thời v8 được đánh giá ở kênh shadow:

| Case | v7 | v8 | Đánh giá |
|---|---|---|---|
| Reader đọc tài liệu tenant-visible | ALLOW | ALLOW | Không đổi |
| Editor sửa tài liệu của người khác | DENY | DENY | Không đổi |
| Admin đọc tài liệu ngoài tenant | DENY | DENY | Bảo toàn ranh giới |
| Editor đọc tài liệu confidential mới | DENY | ALLOW | Cần review mở quyền |
| Member suspended đọc tài liệu tenant-visible | DENY | ALLOW | **Dấu hiệu lỗi nghiêm trọng** |

Shadow cần quyền truy cập dữ liệu phù hợp và bảo vệ các input chứa PII; không log nguyên token hoặc toàn bộ tài liệu. Nếu policy mới thêm nhu cầu PIP, cách đánh giá shadow phải phản ánh dữ liệu thật nhưng không làm mất an toàn hoặc tạo tác động phụ.

**Canary** cho phép chuyển một tỉ lệ traffic hoặc tenant được chọn sang version mới, kèm tiêu chí dừng rõ. Các tín hiệu cần theo dõi gồm: tỷ lệ quyết định ALLOW/DENY theo action, số error khi đánh giá, độ trễ, kết quả integration test và sự kiện vượt tenant bị chặn. Một thay đổi policy quan trọng phải được audit với người phê duyệt, version, thời điểm và kết quả rollout.

**Rollback** là chuyển về artifact/version đã biết; không nhất thiết đảo ngược các thao tác nghiệp vụ **đã được cho phép bởi policy mới** trong thời gian rollout. Vì vậy cần hạn chế phạm vi canary và có phương án điều tra/sửa hậu quả khi chính sách mới mở quyền ngoài dự kiến.

## 11. Policy lifecycle: ai có quyền đổi quy tắc?

Vòng đời policy bao gồm nhiều loại quyền:

- **Viết bản nháp:** tác giả sửa rule và test ở nhánh riêng.
- **Review/approve:** người đủ thẩm quyền kiểm tra tác động và phê duyệt.
- **Publish:** CI/CD có credential giới hạn tạo release.
- **Activate/rollout:** người hoặc automation được phép thay version PDP đang dùng.
- **Rollback:** quy trình phục hồi có kiểm soát và audit.
- **Emergency change:** cách sửa khẩn cấp có phân quyền, thời hạn, ghi dấu, review hồi tố.

Không nên cho một người vừa tự sửa policy, tự bỏ qua test, vừa triển khai production mà không có kiểm soát trong các hệ thống có dữ liệu nhạy cảm. Đây là điểm áp dụng **separation of duties** và **least privilege** vào chính hệ thống phân quyền.

Các metadata cần ghi audit cho thay đổi policy:

~~~json
{
  "eventType": "policy.activated",
  "policySet": "tenant-documents",
  "previousVersion": "2026.11.14",
  "newVersion": "2026.11.28-rc2",
  "changeRequestId": "CR-882",
  "initiatedBy": "deploy-service",
  "approvedBy": ["service-owner", "security-reviewer"],
  "activatedAt": "2026-11-28T13:00:00Z",
  "deploymentId": "deploy-7a2",
  "outcome": "succeeded"
}
~~~

Dữ liệu chỉ minh họa. `initiatedBy`, `approvedBy` phải đến từ hệ thống kiểm soát phê duyệt xác thực, không từ trường client tự khai. Ngoài audit thay đổi policy, từng quyết định authorization nhạy cảm nên có `policyId`, `policyVersion`, `decisionId`, subject/action/resource/tenant đã xác minh, `effect`, `reasonCode` phù hợp và request correlation.

**Không ghi raw access token, cookie, secret, OTP, body chứa PII** vào policy logs. Nếu policy trả 404 để giấu tài nguyên, HTTP response không được tiết lộ reason nội bộ; kho audit có quyền hạn chế có thể ghi lý do chính xác nếu đã xác minh được.

## 12. Những lỗi thường gặp khi triển khai PaC

| Sai sót | Hậu quả | Biện pháp |
|---|---|---|
| Policy có rule ALLOW nhưng thiếu kiểm tra tenant ở một nhánh | Cross-tenant read/write | Hàm invariant chung bắt buộc trong mọi nhánh, test âm tính |
| Input role/owner lấy từ body | Client giả role/owner | PIP và authentication server-side |
| PDP trả ALLOW, PEP không kiểm tra | Có thể gọi API trực tiếp để vượt quyền | Enforcement tại mọi entrypoint/điểm đọc ghi |
| Thêm rule mới mà không thử DENY → ALLOW diff | Mở quyền ngoài dự kiến | Negative tests, diff, review bảo mật |
| Version policy mới không tương thích schema input cũ | Kết quả deny hàng loạt hoặc lỗi runtime | Versioned schema, compatibility test, staged rollout |
| Timeout PDP dẫn đến mặc định ALLOW | Thất bại thành cấp quyền | Fail closed và theo dõi evaluation error |
| Cache quyết định ALLOW không gắn role/membership revision | Quyền bị thu hồi vẫn dùng được | Invalidate/recheck theo nguồn thẩm quyền |
| Đổi policy trực tiếp trong production không có Git | Không truy vết hay rollback | Artifact immutable, audit, controlled deployment |
| Mọi endpoint có bản sao policy riêng | Drift giữa API, job, GraphQL, SQL | Hợp đồng policy chung và integration test cho từng PEP |
| Policy admin có thể sửa quyền của chính mình | Leo thang đặc quyền | Phân tách quyền soạn/review/publish và approval riêng |
| Dùng tên role để quyết định mọi quyền | Bỏ sót owner, ACL, tenant và ABAC | Subject–action–resource–context, deny by default |
| Dùng signed bundle nhưng không bảo vệ nơi lấy khóa | Có thể thay bundle/khóa tin cậy | Bảo vệ chuỗi cung ứng và quyền truy cập CI/CD |

## 13. Ma trận kiểm thử toàn hệ thống

Để kiểm tra một hệ thống policy as code hoạt động chứ không chỉ policy file có test xanh, hãy tạo tenant A/B; các chủ thể `reader/editor/admin`, trạng thái active/suspended; tài liệu private/tenant-visible, draft/deleted; API, worker và repository thực.

| Bài kiểm thử | Mục tiêu |
|---|---|
| Unauthenticated gọi API | 401/challenge phù hợp; chưa dùng claims chưa xác thực |
| Reader A đọc tài liệu chia sẻ trong A | ALLOW và chỉ trả dữ liệu được phép |
| Reader A đọc private document của B | DENY; không rò metadata B |
| Admin A cố đọc document tenant B | DENY bất kể tên role |
| Membership A suspended nhưng role vẫn admin | DENY |
| Editor A sửa bản nháp do mình sở hữu | ALLOW và UPDATE có tenant/owner/version |
| Editor A sửa bản nháp người khác | DENY; không ghi DB |
| Admin A gửi `document.delete` khi policy không có rule | DENY mặc định |
| Thiếu thuộc tính membership/resource từ PIP | DENY an toàn, không crash cấp quyền |
| PDP lỗi/timeout | PEP fail closed, có event evaluation error |
| Worker chạy export không kiểm tra service principal/tenant | Test phải phát hiện đường bypass |
| Version cũ/mới trên hai PDP instance | Có version trong decision, hành vi theo rollout |
| Policy mới bỏ qua `resource.tenant_id` | Negative/invariant test phải fail |
| Thay role/ACL sau ALLOW được cache | Không tiếp tục cấp quyền nhờ snapshot cũ |
| Hai update đồng thời khi resource version đổi | Kiểm soát conflict/TOCTOU tại DB |
| Pull request mở quyền admin không có review bắt buộc | Pipeline không cho publish |
| Artifact bundle bị sửa sau build | Integrity/signature validation ngăn activation |
| Rollback về version an toàn | PEP dùng đúng version, có audit sự kiện rollback |

### Kiểm tra tổng hợp cần duy trì

1. **Policy unit tests:** allow/deny cho từng action, tenant, role, attribute và trường thiếu.
2. **Integration tests:** PEP tạo input đúng, PDP trả decision, repository thực thi đúng scope.
3. **Contract tests:** schema input/output, entrypoint, các trường nullable và version tương thích.
4. **Property/invariant tests:** bất biến tenant, active membership, không mở quyền khi bớt điều kiện đáng tin.
5. **Regression tests:** lưu lại các tình huống bypass đã từng xảy ra và chạy ở mỗi release.
6. **Rollout tests:** mixed policy versions, cache/invalidation, lỗi PDP, phát hành thất bại và rollback.
7. **Audit checks:** truy được quyết định và version nhưng không rò token/PII hoặc tenant không thuộc quyền.

## 14. Checklist để vận hành policy as code

- [ ] Định nghĩa chính xác từng action, subject, resource, context và **hành vi default deny**.
- [ ] Chuẩn hóa input contract; tất cả thuộc tính bảo mật phải đến từ server/PIP đáng tin cậy.
- [ ] Tách policy khỏi mã nghiệp vụ nhưng **không tách khỏi enforcement**: mọi đường truy cập phải có PEP.
- [ ] Mọi rule ALLOW đều xét tenant boundary, role/membership, owner/ACL và điều kiện ABAC cần thiết.
- [ ] Có policy ID, version/hash, owner, input schema và test fixture rõ ràng trong Git.
- [ ] Tự động chạy syntax/schema checks, unit/negative tests và integration tests trước khi phát hành.
- [ ] Review độc lập các thay đổi **mở rộng quyền** và bảo vệ quyền publish/activate.
- [ ] Phân phối artifact có integrity, phát hành theo version, quan sát mixed versions và có rollback.
- [ ] PDP lỗi thì fail closed; cache không được giữ ALLOW sau thu hồi quyền theo yêu cầu hệ thống.
- [ ] Bảo vệ cập nhật database bằng tenant/owner/version precondition để giảm TOCTOU.
- [ ] Ghi audit cho thay đổi policy và quyết định nhạy cảm; bảo vệ log khỏi lộ dữ liệu.
- [ ] Test cross-tenant, object-level access, API/job/repository, rollout và rollback thực tế.

### Tự kiểm tra

1. Vì sao việc chuyển câu `if role == admin` sang file Rego **chưa đủ** để đảm bảo phân quyền an toàn?
2. PAP, PDP, PEP và PIP khác nhau ở trách nhiệm nào?
3. Input `resource.owner_id` từ body có thể làm hỏng policy dù rule Rego viết đúng như thế nào?
4. Tại sao cần cả **test DENY** và kiểm thử diff DENY → ALLOW trước khi phát hành?
5. Khi admin thu hồi membership nhưng policy code vẫn giữ version cũ, thành phần nào phải bảo đảm không dùng quyền đã bị thu hồi?
6. Vì sao `ALLOW` lúc kiểm tra không đồng nghĩa database UPDATE chắc chắn an toàn khi trạng thái tài liệu đổi sau đó?
7. Nếu policy bundle mới áp dụng sai và được rollback, các hành động đã commit trong thời gian rollout có tự được hoàn tác không?
8. Cần lưu những trường nào để giải thích một quyết định phân quyền xảy ra khi nhiều version policy đang chạy đồng thời?

**Ghi nhớ:** Policy as code biến chính sách phân quyền thành một sản phẩm kỹ thuật có **mã nguồn, thử nghiệm, kiểm soát thay đổi, phiên bản, triển khai và audit**. Nhưng an toàn chỉ hoàn chỉnh khi **input được xác minh, PEP thực thi quyết định ở server, query giữ ranh giới tenant/đối tượng, lỗi đánh giá bị từ chối an toàn và mọi thay đổi quyền được kiểm thử trước khi phát hành**.
