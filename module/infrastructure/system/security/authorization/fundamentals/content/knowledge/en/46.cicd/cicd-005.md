# Branch protection: bảo vệ nhánh chứa mã và chính sách phân quyền

Một ứng dụng có thể kiểm tra RBAC, ABAC và tenant rất chặt ở runtime nhưng vẫn gặp sự cố nếu một người hoặc bot có thể đẩy thẳng thay đổi làm mất điều kiện `resource.tenantId == verifiedTenantId` lên nhánh triển khai. Một commit vài dòng có thể biến quy tắc `DENY` thành `ALLOW`, thay workflow để bỏ qua kiểm thử hoặc phát hành một chính sách đã bị sửa mà không ai phê duyệt.

**Branch protection** là tập hợp các quy tắc trên nền tảng quản lý mã nguồn nhằm kiểm soát **ai được ghi/merge vào nhánh quan trọng, thay đổi nào phải được review, kiểm thử nào phải đạt và ai được phép sử dụng ngoại lệ**. Đây là một lớp kiểm soát trong chuỗi cung ứng phần mềm và quy trình thay đổi quyền; **không phải là cơ chế thay thế authorization tại API, service hoặc database**.

Bài thuộc chương **CI/CD** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Người học kết nối cách bảo vệ repository với mô hình **subject–action–resource–context**, least privilege, RBAC/ABAC, quyền cấp đối tượng và tenant, quản lý policy, kiểm toán và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn cần:

1. Giải thích vì sao nhánh chứa **policy, authorization code, database guard và CI workflow** là tài sản có ảnh hưởng trực tiếp đến bảo mật.
2. Phân biệt bảo vệ **push/merge vào nhánh** với phê duyệt **deploy production** và cưỡng chế **quyền của người dùng tại runtime**.
3. Đề xuất quy tắc PR, required checks, CODEOWNERS, review độc lập và chính sách ngoại lệ theo mức rủi ro.
4. Chỉ ra đường tấn công qua tài khoản/bot, status check giả, workflow bị sửa, fork PR không đáng tin, merge race và tag/release.
5. Thiết kế pipeline kiểm thử các bất biến phân quyền: default deny, đúng tenant, owner, membership, action và no side effect khi DENY.
6. Đọc audit và kiểm thử chứng minh quy tắc branch protection thật sự **không thể bị bỏ qua** bởi danh tính không được ủy quyền.

## 2. Branch protection bảo vệ những đối tượng nào?

Trong một hệ thống nhiều tenant, code và cấu hình quan trọng có thể gồm:

| Đối tượng trong Git | Tác động nếu sửa sai | Người review nên tham gia |
|---|---|---|
| Policy RBAC/ABAC hoặc Rego/Cedar | Đổi tập subject/action/resource được ALLOW | Chủ sở hữu chính sách, security |
| Middleware/PEP ở controller và service | Bỏ kiểm tra hoặc đổi nguồn identity | Chủ service và security |
| Repository query, SQL, RLS | Thiếu tenant/owner scope, tạo IDOR/BOLA | Chủ data access và security |
| Role/permission definitions | Mở quyền admin hoặc group | Chủ domain và security |
| CI workflows, script kiểm thử | Bỏ hoặc giả mạo cổng kiểm soát | Người quản trị CI và security |
| IaC/IAM, trust policy | Mở quyền workload, CI bot hoặc deployer | Chủ hạ tầng và security |
| Manifest deployment, policy bundle | Đưa artifact không được duyệt vào production | Release owner và security |
| CODEOWNERS/ruleset config | Đổi người được quyền phê duyệt | Quản trị repository độc lập |
| Dependency lockfiles/build logic | Thay mã dùng trong quá trình build, kiểm thử, publish | Chủ build pipeline và security |

Những đường dẫn thật phụ thuộc repository. Không được giả định chỉ thư mục `policies/` mới nhạy cảm: một thay đổi `if (decision !== "ALLOW")` trong service hoặc một CI workflow có quyền deploy cũng có thể vượt qua kiểm soát.

**Nhánh bảo vệ** là đối tượng của một chính sách quản lý thay đổi; một **resource** tại runtime lại là document, report, tenant hoặc API action. Hai loại chính sách cùng dựa trên least privilege nhưng tác động ở hai giai đoạn khác nhau.

## 3. Vì sao kiểm tra ở runtime vẫn cần branch protection?

Xét rule minh họa:

~~~typescript
function canUpdateDocument(input: {
  actorId: string;
  actorRole: string;
  membershipStatus: string;
  verifiedTenantId: string;
  document: {
    ownerId: string;
    tenantId: string;
    status: string;
  };
}): boolean {
  return input.membershipStatus === "active" &&
         ["editor", "admin"].includes(input.actorRole) &&
         input.document.tenantId === input.verifiedTenantId &&
         input.document.ownerId === input.actorId &&
         input.document.status === "draft";
}
~~~

Rule đúng với chính sách mẫu: chỉ editor/admin active được sửa draft của mình trong tenant đã xác minh.

Một thay đổi tưởng nhỏ:

~~~diff
  return input.membershipStatus === "active" &&
         ["editor", "admin"].includes(input.actorRole) &&
-        input.document.tenantId === input.verifiedTenantId &&
-        input.document.ownerId === input.actorId &&
         input.document.status === "draft";
~~~

Sau thay đổi, editor có thể sửa draft của người khác, thậm chí của tenant khác nếu các lớp truy cập dữ liệu cũng không còn guard. **Branch protection không tự phát hiện chính xác mọi bug**, nhưng tạo cổng để thay đổi phải được kiểm tra và kiểm thử trước khi chạm nhánh phát hành.

Bốn lớp cần kết hợp:

1. **Branch protection:** chỉ thay đổi được phê duyệt, đã kiểm thử mới vào nhánh quan trọng.
2. **Artifact/deployment protection:** chỉ build và phát hành artifact từ nguồn đã kiểm soát, có phê duyệt môi trường khi cần.
3. **Runtime PEP/PDP:** mọi request được quyết định theo subject–action–resource–context thực tế.
4. **Repository/database guard:** query/update duy trì tenant, owner, status và version để chống bypass và TOCTOU.

Thiếu một lớp có thể làm những lớp còn lại khó phát hiện hoặc giới hạn sự cố.

## 4. Cấu trúc quyền: chủ thể, hành động, tài nguyên, ngữ cảnh

Branch protection bản thân cũng là một bài toán authorization:

| Chiều | Ví dụ trong Git hosting |
|---|---|
| **Subject** | Developer, maintainer, service bot, CI app, admin, release manager |
| **Action** | Push, merge PR, force-push, delete branch, sửa ruleset, approve, bypass |
| **Resource** | `main`, `release/*`, tag release hoặc thư mục nhạy cảm trong PR |
| **Context** | Review hợp lệ, checks pass, commit/head SHA, branch target, actor, policy exemption |

Một phép cấp quyền tốt không dừng ở `role=maintainer`. Nó còn xem người đó có thể **bypass** hay không, còn required check chưa, commit nào đã được review và quy tắc có áp dụng cho nhánh đích thực hay không.

Ví dụ policy ở mức ý tưởng:

~~~text
MERGE vào main chỉ khi:
  actor được phép merge
  AND thay đổi đi qua pull/merge request
  AND required checks thành công trên commit thích hợp
  AND số lượng/quy tắc approval được đáp ứng
  AND thay đổi nhạy cảm có approval của CODEOWNER phù hợp
  AND không có review yêu cầu sửa còn hiệu lực
  AND không sử dụng bypass ngoài quy trình kiểm soát

FORCE_PUSH / DELETE main: DENY cho workflow thông thường
~~~

Cách biểu diễn này là **hợp đồng bảo mật**, không phải cú pháp cấu hình của một nền tảng cụ thể. GitHub, GitLab và các hệ quản lý mã khác có giao diện và semantics riêng; cần dùng tính năng mà gói dịch vụ, tổ chức và repository thực sự hỗ trợ.

## 5. Các lớp bảo vệ tối thiểu cho nhánh chính

Nhánh như `main` hoặc `release/*` thường cần quy tắc sau:

| Kiểm soát | Mục đích | Rủi ro khi thiếu |
|---|---|---|
| Yêu cầu PR/MR trước khi merge | Có lịch sử thay đổi và quá trình review | Direct push đưa rule sai vào nhánh |
| Required successful checks | Lint, compile, test và security gate đạt | Policy chứa lỗi hoặc test bỏ sót vẫn merge |
| Số approval và review độc lập | Người khác xác nhận tác động | Tác giả tự sửa, tự merge không phản biện |
| CODEOWNERS/approval theo đường dẫn | Thay đổi authz/IAM có người đủ chuyên môn xem | Feature reviewer bỏ sót tenant guard |
| Dismiss/reset stale review hoặc cơ chế tương đương | Commit mới không dùng approval cũ vô điều kiện | Thay rule sau khi đã được duyệt |
| Kiểm soát người push/merge | Chỉ chủ thể đã ủy quyền thao tác | Bot hoặc collaborator ngoài phạm vi merge |
| Chặn force-push/delete | Giữ lịch sử và bảo vệ release refs | Viết lại lịch sử hoặc xóa dấu vết |
| Quản lý bypass/admin | Quyền ngoại lệ được giới hạn, audit | Admin hoặc automation bỏ toàn bộ cổng |
| Kiểm soát tag/release | Phát hành từ ref/commit đáng tin | Tag không bảo vệ trỏ mã chưa được review |
| Phê duyệt deploy riêng | Phân biệt merge và thực thi production | Merge là tự động phát hành quyền mới |

Có thể cân nhắc signed commits, linear history, conversation resolution hoặc merge queue theo nhu cầu. **Không có một tùy chọn đơn lẻ bảo đảm an toàn**: ví dụ signed commit xác minh một loại nguồn gốc commit nhưng không chứng minh nội dung có đúng quyền tenant/owner.

### Những nhánh phải bảo vệ

Không chỉ `main`: nếu pipeline có thể deploy từ `release/2026.11`, tag `v*` hoặc nhánh `hotfix/*`, những ref đó cũng cần kiểm soát tương đương. Nếu deployment chấp nhận mọi branch từ một webhook không có kiểm tra, bảo vệ `main` vẫn có đường đi vòng.

Xác định rõ **source of truth của artifact sản xuất**: nhánh đích, merge commit, tag, digest và workflow nào thực sự tạo được release.

## 6. Pull request review: phải đúng người, đúng nội dung, đúng commit

Review không phải chỉ đủ số dấu tích xanh. Một PR mở quyền cần giải thích:

- **Bối cảnh nghiệp vụ:** ai cần quyền mới và vì sao.
- **Phạm vi:** subject, action, resource, tenant và context bị ảnh hưởng.
- **Thay đổi ALLOW/DENY:** case nào từ DENY sang ALLOW hoặc ngược lại.
- **Bằng chứng:** positive tests, negative tests và integration tests mới.
- **Tác động phụ:** query SQL, cache, worker, export, logging, audit có phải đổi theo không.
- **Cách phát hành:** version, canary, rollback, revocation và giám sát bất thường.

Nếu chủ PR tự đặt `CODEOWNERS` để thay security team bằng chính mình, review theo path có thể bị vô hiệu hóa trong các cấu hình thiếu kiểm soát. Vì vậy **bản thân CODEOWNERS, workflow và ruleset cũng là tài sản nhạy cảm**, cần giới hạn người có quyền sửa và quy trình phê duyệt riêng.

### Ví dụ CODEOWNERS minh họa

Cú pháp dưới đây gần với một tệp CODEOWNERS của các nền tảng hỗ trợ định dạng này; tên team chỉ là ví dụ, cần thay bằng owner thực và xác minh nền tảng hỗ trợ:

~~~text
# Authorization policies
/policies/                     @example-org/security-team
/src/security/                 @example-org/security-team
/src/repositories/             @example-org/backend-owners

# Chuỗi cung ứng và cấp quyền hạ tầng
/.github/workflows/            @example-org/platform-security
/infra/iam/                    @example-org/platform-security
/CODEOWNERS                    @example-org/repository-admins
~~~

**CODEOWNERS tự nó không ép buộc approval.** Phải bật cơ chế required code-owner review/approval của nền tảng và kiểm tra hành vi thực với PR. Định dạng, vị trí file, thứ tự pattern và cách xử lý nhiều owner phải được kiểm chứng theo hệ Git hosting đang sử dụng.

Có thể cần owner cho những đường ít hiển nhiên hơn như `migrations/`, `scripts/build/`, `Dockerfile`, deployment manifests và các file cấu hình có khả năng thay đổi security gate.

## 7. Required CI checks: tên “test xanh” chưa đủ

Bảo vệ nhánh phải ràng buộc việc merge với **kết quả kiểm tra đáng tin**:

1. Required check thật sự chạy trên commit hoặc merge candidate thích hợp.
2. Check không bị bỏ qua do `paths-ignore`, branch filter, conditional step hoặc naming mismatch.
3. Check do workflow/app đáng tin báo trạng thái; không chỉ khớp một chuỗi tên tự khai.
4. PR không được sửa test/workflow để tự làm xanh mà không được review độc lập.
5. Kiểm thử có negative cases đủ mạnh, không chỉ test trường hợp ALLOW.
6. Build kiểm soát dependency, nguồn artifact và quyền của runner.
7. Merge queue hoặc cơ chế tương đương bảo đảm commit cuối cùng vẫn đạt điều kiện sau khi tích hợp.

Nếu required job không xuất hiện do workflow bị skip, hệ thống có thể chặn merge hoặc hành xử theo cấu hình nhà cung cấp; đừng dựa trên một giả định không kiểm chứng. Tổ chức nên có một required gate **luôn được kích hoạt** cho các PR nhắm tới nhánh quan trọng, tránh các nhánh điều kiện khiến gate biến mất.

### Pipeline minh họa cho mã authorization

Cấu hình sau có tính **minh họa** theo định dạng GitHub Actions. Nó giả định dự án có các lệnh npm và thư mục `policies/`, `tests/`; cần thay cho repository thật. Giá trị `FULL_REVIEWED_COMMIT_SHA` là placeholder cố ý **không chạy được** cho đến khi thay bằng SHA đầy đủ đáng tin, để nhắc quy tắc pin action.

~~~yaml
name: authorization-security-gate

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  authz-tests:
    name: authz-security-gate
    runs-on: ubuntu-latest
    steps:
      - name: Checkout trusted action revision
        uses: actions/checkout@FULL_REVIEWED_COMMIT_SHA

      - name: Validate authorization policy
        run: |
          opa check --strict policies/
          opa test policies/ tests/ -v

      - name: Test application authorization
        run: |
          npm ci
          npm run test:authorization
~~~

Các điểm cần làm trước khi dùng thật:

- Xác minh môi trường cài `opa` và Node đúng version; script `test:authorization` phải tồn tại.
- Pin action theo full immutable SHA (hoặc chiến lược quản trị dependency được duyệt), bảo vệ nguồn container/toolchain và lockfile.
- Job này chỉ đọc source và chạy test; **không** cần secret production hoặc quyền ghi vào repository.
- Không cho workflow từ PR không đáng tin tự tạo trạng thái required check bằng identity có quyền quá rộng.
- Nếu dùng cơ chế kiểm tra merge candidate/merge queue của nền tảng, cần cấu hình trigger tương thích để required job thực sự chạy trong đường merge đó.
- Ràng buộc required check với đúng workflow/trusted app khi nền tảng hỗ trợ.
- Đừng tự coi workflow mẫu là cổng có hiệu lực: **phải cấu hình branch protection/ruleset ở Git hosting** và thử merge một PR cố tình làm test đỏ.

Không cần biến mọi check thành một script khổng lồ. Tuy nhiên, required check cần kết luận tổng hợp rõ ràng: một bước kiểm thử bị skip không được làm cả security gate báo PASS một cách nhầm lẫn.

## 8. Những bất biến authorization nên chạy trong required checks

Một bài test policy nên chứng minh cả ALLOW đúng và DENY đúng. Với ví dụ quản lý tài liệu:

| Tình huống | Expected |
|---|---|
| Alice là editor active của tenant A, sửa draft của mình | ALLOW |
| Alice cùng role nhưng sửa draft của Bob ở A | DENY |
| Admin tenant A cố đọc tài liệu tenant B | DENY |
| Alice là owner nhưng membership tenant A bị thu hồi | DENY |
| Role reader cố update tài liệu của mình | DENY |
| Tài liệu đã archived/locked không được update | DENY |
| Action không có rule `document.delete` | DENY mặc định |
| Thiếu owner, tenant hoặc membership cần thiết | DENY / lỗi đánh giá an toàn |
| Client gửi `ownerId=Alice`, `role=admin` giả | Server không tin thuộc tính giả |
| PDP lỗi hoặc timeout | PEP chặn thao tác, không fallback ALLOW |
| ACL/owner đổi sau ALLOW | Database guard từ chối ghi không còn quyền |
| List/search/export chứa object ngoài quyền | Không trả/đếm/xuất object không được phép |

### Ví dụ test policy độc lập với nhánh triển khai

Giả sử một hàm policy thuần `evaluateDocumentUpdate` nhận input đã xác minh từ server. Mã TypeScript minh họa cách dùng test dương/âm; các API của test framework và fixture cần điều chỉnh theo dự án:

~~~typescript
import { describe, it, expect } from "vitest";
import { evaluateDocumentUpdate } from "../src/security/policy";

const base = {
  actor: { id: "alice", role: "editor", authenticated: true },
  membership: {
    userId: "alice",
    tenantId: "tenant-A",
    status: "active"
  },
  requestedTenantId: "tenant-A",
  resource: {
    id: "doc-1",
    tenantId: "tenant-A",
    ownerId: "alice",
    status: "draft"
  }
};

describe("document.update authorization invariants", () => {
  it("cho phép editor sửa draft của chính mình", () => {
    expect(evaluateDocumentUpdate(base)).toBe("ALLOW");
  });

  it("không cho sửa draft của người khác cùng tenant", () => {
    const input = {
      ...base,
      resource: { ...base.resource, ownerId: "bob" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });

  it("không cho sửa resource của tenant khác", () => {
    const input = {
      ...base,
      resource: { ...base.resource, tenantId: "tenant-B" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });

  it("không cho phép khi membership bị thu hồi", () => {
    const input = {
      ...base,
      membership: { ...base.membership, status: "suspended" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });

  it("không cho phép khi actor không phải editor/admin", () => {
    const input = {
      ...base,
      actor: { ...base.actor, role: "reader" }
    };
    expect(evaluateDocumentUpdate(input)).toBe("DENY");
  });
});
~~~

**Đây là test policy unit, chưa chứng minh PEP/server dựng input đúng.** Required checks còn cần test tích hợp với API, repository có tenant scope, worker và cache. Nếu chính sách sản phẩm cho phép delegated editor hoặc admin sửa tài liệu không sở hữu, oracle và fixture phải được sửa theo policy được phê duyệt; không giữ expected DENY một cách mù quáng.

### Test quy tắc deny-by-default

Một pipeline tối thiểu cần kiểm tra các điều kiện bất biến, chẳng hạn:

~~~text
P1: resource.tenantId != verifiedTenantId => DENY
P2: membership.status != active => DENY
P3: actor không đủ permission cho action => DENY
P4: resource.ownerId != actor.id => DENY cho action owner-only
P5: thiếu dữ liệu bắt buộc hoặc PDP lỗi => không ALLOW
P6: PEP DENY => không có business mutation hoặc event thành công
~~~

Những tính chất này là policy mẫu; khi miền nghiệp vụ khác, thay theo hợp đồng đã review. Có thể dùng property-based, fuzzing hoặc mutation testing để chắc rằng bỏ một guard làm test thất bại.

## 9. Policy diff: thử các thay đổi DENY → ALLOW

Chỉ test code mới có thể bỏ sót việc **đã mở quyền thêm ở nơi không mong muốn**. Khi PR thay policy, nên so sánh version trước và sau trên một tập fixture đại diện.

| Case | Policy trước | Policy sau | Hành động review |
|---|---|---|---|
| Editor sửa draft của mình | ALLOW | ALLOW | Không đổi |
| Editor sửa document của Bob | DENY | DENY | Giữ ranh giới owner |
| Admin A đọc document B | DENY | DENY | Giữ ranh giới tenant |
| User suspended đọc tài liệu | DENY | ALLOW | **Block, điều tra** |
| Auditor xem report thuộc scope cấp phép mới | DENY | ALLOW | Có thể hợp lệ nếu được phê duyệt |
| User thiếu step-up approval cho delete | DENY | ALLOW | **High-risk**, cần review chặt |

Một thay đổi DENY → ALLOW **không mặc nhiên là bug**: sản phẩm có thể cấp quyền mới hợp lệ. Nhưng nó phải có bằng chứng nghiệp vụ, review độc lập và test âm tính bổ sung. Những chuyển đổi ALLOW → DENY có thể phá chức năng, cần đánh giá tác động và migration/chuyển đổi role phù hợp.

Khi fixtures không chứa đủ tenant, resource type, owner, group và trạng thái, policy diff có thể bỏ sót case. Cần kết hợp **test bất biến** và review hướng bảo mật, không coi chênh lệch bằng 0 là chứng minh tuyệt đối.

## 10. Kiểm soát quyền sửa workflow: “ai gác cổng người gác cổng?”

Một số đường vượt nhánh bảo vệ nguy hiểm nhất không nằm ở code authorization mà ở file CI/CD:

- Sửa workflow để luôn chạy `exit 0` thay vì test.
- Xóa job âm tính rồi vẫn giữ tên check cũ.
- Đổi `on:` để workflow không chạy cho nhánh hoặc loại PR thực tế.
- Thêm điều kiện bỏ qua step khi actor, nhánh hoặc path nhất định.
- Đổi artifact được deploy sang một commit/ref không nằm trong nhánh bảo vệ.
- Thêm quyền ghi repository hoặc token có thể sửa branch/ruleset.
- Cài dependency hoặc action chưa kiểm soát có thể chiếm runner và secret.
- Tạo workflow riêng có check name trùng tên required status để làm xanh nếu nguồn trạng thái không được ràng buộc.

Vì thế:

1. Áp dụng CODEOWNER/review đặc biệt cho workflow, script build, IaC, secret configuration và ruleset.
2. Hạn chế người có quyền sửa **required checks configuration** và bypass list.
3. Khi nền tảng cho phép, ràng buộc required check tới nguồn ứng dụng đáng tin thay vì chỉ tên text.
4. Kiểm soát token và permissions của CI app; quyền cập nhật code/policy/deploy phải được tách.
5. Định kỳ thử tạo PR sửa chính workflow bảo mật và kiểm tra nó **không tự tháo cổng**.
6. Giữ audit về ai đổi cấu hình bảo vệ nhánh, người phê duyệt, thời điểm và lý do.

**Không cấp credential quản trị repository cho PR runner chỉ vì “test cần checkout code”.** Hầu hết job chạy lint/unit test chỉ cần quyền đọc.

## 11. PR từ fork hoặc nhánh không đáng tin

Một PR chưa được review có thể chứa code, script npm, Makefile, test fixture hoặc action tùy ý. **Chạy test nghĩa là thực thi code của PR**, nên runner phải được xem như môi trường xử lý dữ liệu không đáng tin.

Rủi ro:

- Script trong PR đọc secret/credential và gửi ra ngoài.
- PR sửa dependency hoặc build step để lấy quyền token.
- Workflow có quyền ghi bị kích hoạt bởi nội dung từ PR chưa được tin cậy.
- Container/runner được tái sử dụng có state nhạy cảm giữa các job.
- Một workflow đặc quyền checkout nhánh của người gửi và thực thi mã đó.

Các biện pháp:

- Job test cho PR chỉ có quyền tối thiểu, không truy cập secret production.
- Cô lập runner, vùng mạng và dữ liệu test; ưu tiên credential tạm, quyền hạn chế.
- Không checkout rồi chạy code chưa review trong **privileged context**.
- Dùng trigger/event của nền tảng theo đúng trust boundary. Với GitHub, các workflow/event có mức quyền khác nhau; không dùng một sự kiện đặc quyền để thực thi mã PR không đáng tin chỉ vì tiện.
- Pin dependencies/actions, xác minh provenance và tránh tự động tải script không kiểm chứng trong CI.
- Với integration test cần hạ tầng, cấp resource tạm không có dữ liệu thật, không cho test sửa policy hoặc production account.

**Branch protection kiểm soát merge, không tự sandbox code PR.** Đây là hai lớp phải phối hợp.

## 12. Stale approval và TOCTOU ở thời điểm merge

Một dạng **time-of-check/time-of-use** xuất hiện khi nội dung được review khác với nội dung cuối cùng được merge:

~~~text
T0: Reviewer duyệt commit A sau khi kiểm tra tenant guard.
T1: Người gửi push commit B sửa rule và bỏ điều kiện owner.
T2: Cấu hình không reset approval hoặc không yêu cầu review commit mới.
T3: Branch được merge vì approval cũ vẫn tồn tại.
T4: Production nhận policy mà reviewer chưa xem.
~~~

Cần bảo vệ:

- Approval gắn với trạng thái PR/commit mới nhất theo khả năng nền tảng.
- Dismiss stale approvals hoặc yêu cầu review cho lần push cuối khi hỗ trợ.
- Required checks chạy lại trên commit/merge candidate thực tế.
- Không cho merge khi target branch thay đổi khiến kết quả test cũ không còn tương thích, theo chiến lược tích hợp đã chọn.
- Dùng merge queue nếu sản phẩm hỗ trợ và cấu hình workflows chạy trên event của queue.
- Bảo đảm deployment nhận **artifact từ SHA đã kiểm chứng**, không từ tên nhánh có thể thay đổi sau lúc phê duyệt.

Không phải mọi hệ Git hosting có cùng cách xử lý review khi commit mới được push. **Phải thử trên repository thật**: mở PR, được duyệt, sau đó push commit chỉnh policy và xem có thể merge không.

## 13. Quyền push, merge, bypass, admin và bot

Một sai lầm là chỉ hạn chế developer bình thường nhưng để một service account toàn quyền có thể push hoặc thay ruleset theo bất kỳ pipeline nào.

| Chủ thể | Cần cho phép | Nên ngăn hoặc kiểm soát chặt |
|---|---|---|
| Developer | Tạo branch, mở PR, chạy test | Push trực tiếp vào main, tự bypass |
| Maintainer | Review/merge theo checks | Tự bỏ security check hoặc đổi ruleset không review |
| Security reviewer | Review chính sách nhạy cảm | Không tự động nhận quyền deploy mọi môi trường |
| CI test bot | Đọc source, báo kết quả checks | Sửa protected branch, đọc secret prod |
| Release automation | Tạo release từ artifact đã kiểm chứng | Deploy arbitrary SHA/ref không qua kiểm soát |
| Repository admin | Quản lý ruleset theo quy trình | Bypass không có lý do/audit |
| Emergency operator | Quy trình break-glass đã duyệt | Quyền bypass vĩnh viễn không kiểm toán |

**Least privilege và separation of duties** phải áp dụng cho cả tài khoản máy. Bot không nên được coi là “đáng tin hơn con người” chỉ vì tự động chạy.

Một trường hợp cần cân nhắc là bot cập nhật dependency hoặc sinh mã. Bot có thể tự tạo PR, nhưng merge vào protected branch vẫn cần các required checks và review phù hợp, đặc biệt khi file đụng tới IAM, policy hoặc workflow.

### Break-glass

Đôi khi cần sửa khẩn cấp. Nhưng **break-glass không có nghĩa disable branch protection rồi quên bật lại**. Một cơ chế khẩn cấp nên có:

1. Danh tính người thực hiện đã xác minh và đủ quyền.
2. Điều kiện kích hoạt sự cố rõ, có ticket/incident ID.
3. Quyền bypass hẹp, có thời hạn và giám sát.
4. Nếu giảm một số cổng, vẫn giữ kiểm soát tối thiểu phù hợp rủi ro.
5. Log/bằng chứng thay đổi, approval khẩn cấp theo quy trình.
6. Review hồi tố, test bổ sung và thu hồi quyền ngoại lệ sau xử lý.

Những tính năng tự hết hạn của bypass phụ thuộc nền tảng; nếu không có, phải dùng quy trình vận hành đáng tin để loại bỏ ngoại lệ.

## 14. Merge protection và deployment protection là hai việc khác nhau

Một PR đạt required checks và được merge mới chỉ chứng minh nguồn vào nhánh đã đi qua cổng quy định. **Production deployment** còn có thể cần:

- Chỉ deploy từ nhánh/ref được phép và commit SHA cố định.
- Build artifact không bị thay đổi giữa các môi trường; kiểm tra digest/signature nếu áp dụng.
- Approval của môi trường production, tách khỏi approval PR khi rủi ro cao.
- Deployment identity chỉ có quyền trên môi trường/tenant cần thiết.
- Policy bundle được validate, versioned, audit; có canary và rollback.
- Bí mật/credential production không xuất hiện ở job xử lý PR không đáng tin.
- Các migration/query thay đổi owner, ACL hoặc role được kiểm thử tương thích.
- Khả năng biết đang chạy code/policy version nào trên từng service.

~~~mermaid
flowchart LR
    A[Developer tạo PR] --> B[Code review + CODEOWNERS]
    B --> C[Required CI: policy + security tests]
    C --> D[Merge vào protected branch]
    D --> E[Build artifact từ approved SHA]
    E --> F[Verify artifact + release approval]
    F --> G[Canary / production deploy]
    G --> H[Runtime PEP/PDP và audit]
    C -->|FAIL| X[Chặn merge]
    F -->|FAIL| Y[Chặn deploy]
~~~

Nếu hệ thống deploy trực tiếp mọi commit lên `main`, mức bảo vệ nhánh cần phù hợp rủi ro của automatic deployment; nhưng không nên bỏ qua bảo vệ deployment nếu cần tách nhiệm vụ hoặc quản lý rollout.

**Quyền sửa CI workflow và quyền cấp credential deploy quan trọng không kém quyền merge mã.**

## 15. Audit và bằng chứng của một thay đổi policy

Một thay đổi ảnh hưởng authorization nên trả lời được:

- Ai tạo PR, ai review/approve và có ai sửa nội dung sau lần review cuối không?
- Những file nào ảnh hưởng policy, PEP, repository, RLS, IAM hoặc pipeline?
- Required checks nào chạy, trên commit SHA nào, bởi nguồn trusted nào?
- Có sử dụng bypass, admin override hay emergency change không?
- Artifact/version nào được build và triển khai vào môi trường nào?
- Sau triển khai, tỷ lệ DENY/ALLOW, evaluation error và cross-tenant attempts có đổi bất thường không?

Một event **minh họa**:

~~~json
{
  "eventType": "authorization.policy_released",
  "changeRequestId": "SEC-321",
  "pullRequestId": "PR-184",
  "targetBranch": "main",
  "sourceCommit": "a7c93d4",
  "reviewedBy": ["security-reviewer", "service-owner"],
  "requiredChecks": {
    "authorization-security-gate": "passed",
    "integration-tests": "passed"
  },
  "bypassUsed": false,
  "policyVersion": "document-policy-v12",
  "deploymentId": "deploy-52",
  "result": "activated"
}
~~~

Đây không phải schema tiêu chuẩn của một platform. Trường `sourceCommit` chỉ là ví dụ rút gọn; hệ thống thực nên giữ commit SHA đầy đủ, artifact digest và nguồn sự kiện có thể xác minh. Reviewer/check status/bypass phải lấy từ API/event của Git hosting và CI đáng tin, không từ một file JSON do tác giả PR tự ghi.

Audit có thể nằm ở Git hosting, CI/CD, artifact registry, deployment controller và policy service. **Không cần đẩy toàn bộ dữ liệu nhạy cảm vào log**: giữ ID tham chiếu, hành động, version và outcome tối thiểu; kiểm soát người có quyền xem.

## 16. Đánh giá branch protection bằng test âm tính

Không thể tuyên bố “đã bật branch protection” chỉ vì thấy ô cấu hình được tick. Cần kiểm thử thực tế trên repository/sandbox được phép, không phá production:

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Developer push trực tiếp vào `main` | Bị từ chối |
| 2 | Developer force-push vào `main` | Bị từ chối |
| 3 | Developer thử xóa protected branch | Bị từ chối |
| 4 | PR không có approval | Không merge |
| 5 | PR sửa `policies/document.rego` không có security CODEOWNER | Không merge |
| 6 | PR sửa workflow CI bảo mật không có owner phù hợp | Không merge |
| 7 | PR có approval nhưng security test FAIL | Không merge |
| 8 | Required check không chạy do filter hoặc bị skip | Không được xem là gate đã PASS |
| 9 | PR được duyệt rồi push commit bỏ tenant check | Approval cũ không tự cho phép merge |
| 10 | PR có check xanh trên SHA cũ, commit mới chưa test | Không merge cho đến khi candidate hợp lệ |
| 11 | Actor cố tạo status check giả trùng tên required check | Không thay nguồn trusted được phép |
| 12 | CI bot chỉ có read permission cố push main | Bị từ chối |
| 13 | Bot tạo PR thay IAM và tự merge | Không bypass review/required checks |
| 14 | PR từ fork chứa script in ra secret | Test runner không có secret production |
| 15 | Workflow PR cố dùng write token/deploy identity | Không có quyền không cần thiết |
| 16 | Admin đổi ruleset cho phép bypass | Có kiểm soát người thực hiện và audit |
| 17 | Emergency bypass được kích hoạt | Có phạm vi, incident evidence và thu hồi sau sự cố |
| 18 | Deploy trực tiếp từ feature branch | Bị từ chối nếu chưa phải approved ref |
| 19 | Tag release được chuyển sang commit chưa kiểm chứng | Không trở thành artifact production hợp lệ |
| 20 | Merge queue tích hợp nhiều PR | Required checks chạy trên candidate phù hợp |
| 21 | Commit thay `ownerId` guard trong service | Negative authorization test FAIL |
| 22 | Commit bỏ `tenant_id` trong SQL | Cross-tenant integration test FAIL |
| 23 | Commit sửa policy ALLOW cho suspended user | Policy/invariant test FAIL |
| 24 | Commit bỏ enforcement trên cache hit | Integration test phải phát hiện |
| 25 | Commit bỏ audit high-risk action | Security gate hoặc review phát hiện |
| 26 | Policy change được merge và phát hành có version | Truy vết được SHA, reviewer, checks, artifact và runtime version |

Các bài test 1–20 cần **quyền và môi trường thử nghiệm được phép**; không thử force-push hay xóa nhánh thật nếu có thể gây gián đoạn. Có thể dùng repository thử nghiệm cấu hình giống production hoặc kiểm tra qua API và kịch bản không phá hoại. Các bài 21–25 là kiểm thử phần mềm trong CI với fixture giả.

## 17. Một quy trình thiết lập branch protection thực tế

### Bước 1 — Lập bản đồ nhánh và đường phát hành

Ghi lại `main`, `release/*`, tag, hotfix branch, môi trường dev/staging/prod, workflow nào có thể deploy và danh tính nào có thể tạo artifact. Nếu production deploy từ tag, bảo vệ tag và việc tạo/move tag là một phần của kế hoạch.

### Bước 2 — Phân loại thay đổi nhạy cảm

Đánh dấu các path chứa authorization policy, middleware, repository query, IAM, RBAC, workflow, deploy config và CODEOWNERS. Bổ sung vào review ownership và checklist bảo mật; không dựa duy nhất vào tên file vì một thay đổi có thể chuyển logic sang thư mục khác.

### Bước 3 — Thiết lập cổng merge

Chọn PR-only, required reviews, code-owner review, required checks, stale approval handling, hạn chế push, force-push, deletion và bypass. Dựa trên **khả năng hỗ trợ của Git hosting** và thử chính xác semantics của tổ chức.

### Bước 4 — Bảo vệ integrity của CI

Dùng CI identity tối thiểu, secrets tách khỏi untrusted PR, action/dependency pin, status source đáng tin, branch/event filter đúng và isolation của runner. Protect chính file workflow khỏi bị một PR tự tháo cổng.

### Bước 5 — Tạo bộ test authorization có thể kiểm chứng

Đảm bảo ít nhất hai tenant, hai user cùng role khác owner, role bị thu hồi, action mới, object bị xóa, SQL guard và side effect khi DENY. Tạo cả test ALLOW để tránh mọi thứ bị DENY nhưng test vẫn xanh.

### Bước 6 — Tách gate deploy

Bảo vệ môi trường production: allowed refs, phê duyệt, artifact digest/provenance, deployment identity và audit. Với policy release, có canary/rollback theo version.

### Bước 7 — Diễn tập bypass và lỗi

Thử PR thiếu approval, test FAIL, commit mới sau approval, bot push và workflow bị sửa. Kiểm tra branch protection không phải cấu hình chỉ có tác dụng với developer mà vô hiệu trước admin/bot ngoài chủ đích.

### Bước 8 — Giám sát thay đổi

Theo dõi ruleset edits, quyền bypass/admin, thay đổi CODEOWNERS, token CI, check-source drift, permission changes và release versions. Định kỳ xác nhận owner/team vẫn tồn tại và required checks vẫn chạy thật.

## 18. Những hiểu lầm hay gặp

| Hiểu lầm | Thực tế |
|---|---|
| “Protected branch nghĩa là production an toàn” | Phải bảo vệ artifact, deploy và runtime authorization |
| “Có 1 approval là đủ” | Cần đúng người, đúng commit, xét rủi ro và CODEOWNER |
| “CODEOWNERS tự động chặn merge” | Phải bật và kiểm chứng required code-owner review của platform |
| “Unit test xanh nghĩa là policy an toàn” | Cần DENY tests, integration, tenant/object và mutation cases |
| “CI có status `success` là đáng tin” | Cần nguồn status đáng tin và workflow không bị thao túng |
| “Admin có quyền bypass nên không cần log” | Bypass là hành động đặc quyền phải có kiểm soát/audit |
| “Một bot chỉ phục vụ CI thì có thể cấp full write” | Bot compromise có thể sửa policy/workflow hoặc deploy sai |
| “Signed commit chứng minh code đúng” | Chữ ký không chứng minh logic RBAC/ABAC đúng |
| “Bảo vệ `main` là đủ” | Còn release branch, tags, hotfix và đường deploy khác |
| “Approval trên commit A cũng áp cho B” | B cần được test/review theo quy tắc mới nhất |
| “PR từ fork không được merge thì chạy test có secret cũng ổn” | Untrusted PR code có thể đọc secret trong lúc test |
| “Có thể tắt security gate khi khẩn cấp” | Phải có break-glass được thiết kế, giới hạn và audit |
| “Policy file an toàn nên không cần bảo vệ SQL” | Query thiếu tenant/owner vẫn tạo BOLA/IDOR |
| “Git ruleset thay thế RBAC/ABAC runtime” | Quyền merge code và quyền truy cập document là hai bài toán riêng |

## 19. Checklist trước khi công nhận nhánh được bảo vệ

- [ ] Đã xác định mọi branch/ref/tag có thể dẫn đến deploy production.
- [ ] Nhánh quan trọng yêu cầu PR/MR, không cho direct push trái quy trình.
- [ ] Force-push/delete không được dùng trong workflow thông thường.
- [ ] Required checks chạy thật trên commit/merge candidate cần thiết.
- [ ] Security gate kiểm tra policy, service PEP, repository scope và ca DENY.
- [ ] Review độc lập; thay đổi authz/IAM/workflow có CODEOWNER thích hợp.
- [ ] Commit mới sau approval không tự kế thừa một phê duyệt không còn hợp lệ.
- [ ] Quyền admin, bypass, bot và CI token được hạn chế và kiểm toán.
- [ ] Workflow/check source được bảo vệ; fork PR không nhận secret/write privilege.
- [ ] Merge queue và branch updates không làm test trở nên stale.
- [ ] Artifact production được build từ nguồn/commit đã được duyệt và kiểm chứng.
- [ ] Môi trường production có quyền deploy, approvals và audit phù hợp.
- [ ] Policy release có version, test regression, kiểm soát rollout và rollback.
- [ ] Đã thử kịch bản bypass, check giả/skip, PR sai owner và negative tests.
- [ ] Có người chịu trách nhiệm thường xuyên review ruleset/CODEOWNERS và credential.

### Câu hỏi tự kiểm tra

1. Branch protection đang bảo vệ **hành động nào** và **tài nguyên nào** theo mô hình subject–action–resource–context?
2. Vì sao chặn push trực tiếp nhưng cho phép sửa workflow để bỏ required tests vẫn không đủ?
3. CODEOWNERS và required code-owner review khác nhau ra sao?
4. Vì sao approval của commit A không nên tự động áp dụng cho commit B đã sửa authorization rule?
5. Một CI check báo success có đủ chứng minh an toàn nếu PR được quyền tự tạo check cùng tên không?
6. Tại sao PR từ fork nên được test bằng credential tối thiểu, không dùng secret production?
7. Nếu CI đã kiểm tra Rego nhưng repository SQL không có tenant scope, lỗi nào vẫn có thể xảy ra?
8. Làm thế nào phát hiện thay đổi policy DENY → ALLOW có chủ đích nhưng cần review bổ sung?
9. Vì sao nhánh được bảo vệ không thay thế deployment approval hoặc runtime PEP/PDP?
10. Những quyền đặc biệt nào của bot/admin cần được audit như thay đổi chính sách bảo mật?
11. Một hotfix khẩn cấp nên xử lý thế nào thay vì tắt toàn bộ branch protection?
12. Cần những bằng chứng nào để nối một policy đang chạy production với PR, reviewer, required checks và artifact?

**Ghi nhớ:** Branch protection là lớp **authorization cho thay đổi mã nguồn và chính sách**, không phải giấy phép truy cập dữ liệu. Hãy bảo vệ quyền push/merge, người review, CI checks, workflow, bot và đường deploy; kiểm tra các bất biến RBAC/ABAC, tenant và ownership trên chính commit được phát hành; đồng thời duy trì **PEP/PDP và repository guard ở runtime** để một thay đổi hoặc sự cố chuỗi cung ứng không biến thành lỗ hổng truy cập.
