# Authorization so với entitlement

## 1. Vì sao cần phân biệt hai khái niệm?

Trong một hệ thống, câu hỏi **"người dùng đã được cấp quyền gì?"** khác với câu hỏi **"yêu cầu cụ thể này có được phép thực hiện ngay bây giờ không?"**.

- **Entitlement** mô tả quyền lợi, năng lực hoặc đặc quyền đã được **cấp cho một chủ thể hay một phạm vi**: người dùng thuộc nhóm quản trị, nhân viên có quyền xem báo cáo, tenant đã mua tính năng xuất dữ liệu, hoặc một tài khoản có quyền truy cập một đối tượng cụ thể.
- **Authorization (phân quyền/ra quyết định cấp quyền)** là quá trình **đánh giá một yêu cầu truy cập** theo chính sách và dữ kiện hiện tại để quyết định cho phép hay từ chối, sau đó thực thi quyết định đó.

Ví dụ, công ty đã mua gói có tính năng xuất báo cáo (tenant có entitlement `reports.export`). Nhân viên An có vai trò `analyst`. Tuy nhiên, An vẫn không được xuất một báo cáo thuộc công ty khác, một báo cáo chưa được phê duyệt hoặc một báo cáo đòi hỏi xác thực đa yếu tố khi phiên đăng nhập của An chưa đáp ứng điều kiện. **Có entitlement không có nghĩa mọi yêu cầu sử dụng entitlement đều được cho phép.**

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân biệt này là cơ sở để thiết kế quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, kết hợp RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant, đồng thời thực thi và kiểm toán quyết định ở server.

## 2. Định nghĩa và vị trí trong hệ thống

| Khía cạnh | Entitlement | Authorization |
| --- | --- | --- |
| Câu hỏi chính | Chủ thể hoặc tenant **đã được cấp những quyền/năng lực nào**? | Chủ thể **có được thực hiện hành động này** trên tài nguyên này, trong ngữ cảnh này không? |
| Bản chất | Trạng thái được cấp, gán hoặc thu hồi; thường được lưu và quản trị | Quyết định áp dụng chính sách cho **một yêu cầu cụ thể** |
| Đầu vào thường gặp | Quy trình cấp quyền, nhóm, vai trò, ACL, gói dịch vụ, phê duyệt | Danh tính đã xác thực, entitlement, chính sách, thuộc tính tài nguyên, tenant, thời điểm, mức bảo đảm phiên |
| Đầu ra | Tập quyền, vai trò, quyền lợi tính năng hoặc quan hệ truy cập đang có hiệu lực | `ALLOW` hoặc `DENY` (có thể kèm lý do, nghĩa vụ, điều kiện) |
| Thay đổi khi nào? | Khi cấp mới, nâng cấp gói, luân chuyển, hết hạn hoặc thu hồi quyền | Khi **mỗi yêu cầu** được đánh giá; kết quả có thể đổi ngay cả khi entitlement không đổi |
| Vị trí điển hình | Quản lý danh tính và quyền truy cập (IAM/IGA), hệ thống thuê bao, cơ sở dữ liệu quyền | Middleware/API/service, policy decision point (PDP), policy enforcement point (PEP) |

**Authentication (xác thực)** là bước khác: xác minh chủ thể là ai hoặc phiên có hợp lệ hay không. Xác thực thành công chỉ cung cấp danh tính đáng tin cậy làm đầu vào; không tự động cấp quyền truy cập.

Một số thuật ngữ liên quan:

- **Permission** là quyền thực hiện một hành động trên loại hoặc phạm vi tài nguyên, chẳng hạn `report:read` hay `report:export`.
- **Role** là tập trách nhiệm/quyền thường dùng trong RBAC, như `viewer`, `analyst`, `admin`; việc **gán vai trò** là một dạng entitlement.
- **Entitlement** có thể là một permission, vai trò, quyền trên đối tượng, quan hệ thành viên hoặc quyền sử dụng tính năng của sản phẩm. Trong quản trị truy cập, thuật ngữ này thường chỉ **quyền đã được cấp**; trong SaaS, nó còn chỉ **năng lực mà gói thuê bao cho phép**. Phải xác định rõ nghĩa trong mô hình dữ liệu và API của từng hệ thống.
- **Policy** là quy tắc đánh giá, ví dụ: "Analyst chỉ xuất báo cáo đã chốt trong tenant của mình khi có MFA". Entitlement là một trong những dữ kiện mà policy có thể sử dụng.

> Mẹo ghi nhớ: entitlement trả lời **"được cấp gì?"**; authorization trả lời **"yêu cầu này có được phép không?"**. Một policy rất đơn giản có thể chỉ kiểm tra entitlement, nhưng quyết định vẫn phải được kiểm tra và thực thi tại điểm truy cập.

## 3. Luồng từ quyền được cấp đến quyết định ở runtime

```mermaid
flowchart TD
    A["Yêu cầu: chủ thể + hành động + tài nguyên"] --> B["Xác thực phiên và xác định tenant đáng tin cậy"]
    B --> C["Tải role / entitlement / quan hệ đã cấp"]
    C --> D["Tải thuộc tính tài nguyên và ngữ cảnh"]
    D --> E{"Đánh giá policy"}
    E --> H["Ghi nhận quyết định kiểm toán"]
    H -->|ALLOW| F["Server thực thi hành động"]
    H -->|DENY| G["Server từ chối truy cập"]
```

Để tránh nhầm lẫn, hãy tách hai nhóm hoạt động:

1. **Cấp và quản lý entitlement (provisioning/governance):** quản trị viên gán vai trò, hệ thống đồng bộ nhóm từ nhà cung cấp danh tính, người quản lý phê duyệt quyền truy cập hoặc hệ thống thuê bao cập nhật tính năng. Trạng thái này cần chủ sở hữu, phạm vi, ngày hết hạn và cơ chế thu hồi.
2. **Đánh giá và thực thi authorization (runtime):** khi một API được gọi, server xác định chủ thể, hành động, đối tượng đích và ngữ cảnh; tra cứu những entitlement liên quan; áp dụng chính sách; rồi thực sự chặn hoặc cho phép thao tác. Việc chỉ ẩn nút trên giao diện không thay thế bước này.

Trong kiến trúc có PDP/PEP, **PDP** tính quyết định theo chính sách; **PEP** bảo đảm hành động không được thực hiện nếu chưa nhận quyết định cho phép. Hai chức năng có thể nằm trong cùng service ở hệ thống nhỏ, hoặc tách thành thành phần riêng ở hệ thống lớn.

## 4. Ví dụ thực tế: xuất báo cáo trong SaaS đa tenant

Giả sử ứng dụng quản lý báo cáo có dữ liệu sau:

| Thành phần | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Chủ thể | An, thành viên tenant `T_A` | Danh tính đã được xác thực |
| Entitlement của tenant | `reports.export` | Gói dịch vụ cho phép **tenant** dùng tính năng xuất báo cáo |
| Entitlement của người dùng | Vai trò `analyst` tại `T_A` | Vai trò cho phép thực hiện hành động `report:export` theo bảng phân quyền |
| Tài nguyên | Báo cáo `R17`, thuộc `T_A`, trạng thái `finalized` | Tài nguyên cần được kiểm tra ở mức đối tượng |
| Ngữ cảnh | Phiên đã MFA | Điều kiện bảo mật cho thao tác nhạy cảm |

Chính sách minh họa là:

```text
ALLOW export(report) KHI VÀ CHỈ KHI:
  người dùng là thành viên còn hiệu lực của tenant đang làm việc
  AND tenant có entitlement "reports.export"
  AND vai trò người dùng tại tenant cho phép "report:export"
  AND report.tenantId == tenant.id
  AND report.status == "finalized"
  AND phiên đã đáp ứng MFA
NGƯỢC LẠI: DENY
```

Với **cùng một người dùng và cùng entitlement**, kết quả thay đổi theo yêu cầu:

| Tình huống | Kết quả | Vì sao? |
| --- | --- | --- |
| An xuất `R17` trong `T_A`, báo cáo đã chốt, MFA hợp lệ | `ALLOW` | Tất cả điều kiện đều đạt |
| An thử xuất báo cáo `R90` thuộc `T_B` | `DENY` | Vi phạm ranh giới tenant, dù tên vai trò giống nhau |
| An xuất `R18` ở trạng thái `draft` | `DENY` | Chính sách trạng thái tài nguyên chưa cho phép |
| An xuất `R17` sau khi phiên không còn đáp ứng MFA | `DENY` | Ngữ cảnh bảo mật không đáp ứng |
| Tenant `T_A` ngừng gói có `reports.export` | `DENY` | Entitlement tính năng đã bị thu hồi |

Ở đây tồn tại **hai lớp entitlement khác nhau**: quyền sử dụng tính năng của **tenant** và quyền hành động của **người dùng trong tenant**. Cả hai vẫn chưa đủ nếu tài nguyên hoặc ngữ cảnh không đáp ứng. Không được lấy entitlement của tenant làm bằng chứng rằng mọi thành viên của tenant đều có quyền xuất mọi báo cáo.

### Mẫu thực thi ở server

Đoạn TypeScript sau minh họa **hàm quyết định thuần** và nơi kiểm tra trong API. Các hàm truy cập dữ liệu/phiên là giao diện giả định để tập trung vào logic bảo mật:

```ts
type Role = "viewer" | "analyst" | "admin";

type ExportContext = {
  tenant: { id: string; entitlements: ReadonlySet<string> };
  membership: { tenantId: string; role: Role; active: boolean } | null;
  report: { id: string; tenantId: string; status: "draft" | "finalized" } | null;
  mfaVerified: boolean;
};

// Mọi điều kiện phải đạt; thiếu dữ liệu sẽ mặc định từ chối.
function canExportReport(ctx: ExportContext): boolean {
  const { tenant, membership, report, mfaVerified } = ctx;
  if (!membership || !report) return false;

  const roleMayExport = membership.role === "analyst" || membership.role === "admin";
  return (
    membership.active &&
    membership.tenantId === tenant.id &&
    tenant.entitlements.has("reports.export") &&
    roleMayExport &&
    report.tenantId === tenant.id &&
    report.status === "finalized" &&
    mfaVerified
  );
}

async function handleExportReport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  // Xác minh tenant đang chọn dựa trên phiên và membership tại server.
  const tenant = await getVerifiedActiveTenant(session);
  const membership = await getMembership(session.userId, tenant.id);
  // Truy vấn có điều kiện tenant để tránh lộ/đọc nhầm đối tượng của tenant khác.
  const report = await findReport({ id: reportId, tenantId: tenant.id });

  const allowed = canExportReport({
    tenant,
    membership,
    report,
    mfaVerified: session.mfaVerified,
  });
  await auditAccessDecision({
    subjectId: session.userId,
    tenantId: tenant.id,
    action: "report:export",
    resourceId: reportId,
    decision: allowed ? "ALLOW" : "DENY",
  });

  if (!allowed || !report) throw new ForbiddenError();
  return exportReportFromServer(report.id);
}
```

Các thuộc tính tin cậy (`session.userId`, tenant hợp lệ, membership, entitlement, trạng thái báo cáo) phải được xác thực hoặc truy vấn từ nguồn phía server. ID báo cáo do client gửi **chỉ là yêu cầu chọn đối tượng**, không phải bằng chứng về quyền. Trong triển khai thực tế, cần kiểm soát thay đổi quyền và trạng thái giữa lúc kiểm tra và thực thi đối với thao tác nhạy cảm; có thể sử dụng giao dịch hoặc kiểm tra lại ở sát thời điểm ghi/thực thi.

## 5. Liên hệ với RBAC, ABAC, ACL và tenant

| Cách tiếp cận | Entitlement được biểu diễn thế nào? | Authorization cần xét thêm gì? |
| --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Gán role `editor` cho người dùng, role có permission `document:update` | Người dùng đang ở đúng tenant/phạm vi áp dụng role? Tài liệu có cho sửa ở trạng thái hiện tại? |
| **ABAC** (Attribute-Based Access Control) | Entitlement như nhóm hoặc cấp truy cập có thể là một thuộc tính đầu vào; các thuộc tính như phòng ban không mặc nhiên là entitlement | Đối chiếu thuộc tính chủ thể, hành động, tài nguyên và ngữ cảnh, như `department`, `classification`, giờ truy cập |
| **ACL / quyền cấp đối tượng** | Danh sách quyền `read`/`write` được gán trực tiếp cho một chủ thể hoặc nhóm trên `document-123` | Xác minh đúng đối tượng, hành động, hiệu lực quyền và các ràng buộc bổ sung |
| **Multi-tenancy** | Membership, vai trò trong tenant và entitlement tính năng theo tenant | Bảo đảm mọi truy vấn/tác vụ chỉ tác động dữ liệu thuộc tenant được xác minh; không tin `tenantId` do client tự khai |

Không có một cách lưu entitlement duy nhất. Có hệ thống lưu cặp `(subject, permission)`, có hệ thống lưu role rồi suy ra permission, có hệ thống lưu quan hệ `(subject, relation, resource)` hoặc quyền sản phẩm `(tenant, feature)`. Cần **chuẩn hóa ý nghĩa, phạm vi và nguồn sự thật** trước khi xây policy; chẳng hạn `admin` ở tenant A không đồng nghĩa `admin` toàn hệ thống.

## 6. Cấp quyền, thu hồi, cache và kiểm toán

Sự tách biệt giữa entitlement và authorization tác động trực tiếp đến vòng đời bảo mật:

1. **Cấp quyền tối thiểu:** entitlement chỉ nên được cấp cho đúng vai trò, tenant, tài nguyên hoặc thời hạn cần thiết. Quy trình cấp quyền nên có người sở hữu và phê duyệt khi cần.
2. **Thu hồi có hiệu lực:** khi nhân viên rời nhóm, tài khoản mất quyền hoặc gói dịch vụ hết hạn, authorization phải sớm phản ánh thay đổi. Nếu dùng JWT mang role/permission hoặc cache entitlement, cần tính tới độ trễ thu hồi, thời gian sống, phiên bản quyền và cơ chế làm mất hiệu lực cache.
3. **Mặc định từ chối:** thiếu membership, không tải được policy cần thiết, không tìm thấy tài nguyên hoặc thiếu thông tin bắt buộc thì trả `DENY` theo chính sách an toàn; lỗi hạ tầng cần được ghi nhận và xử lý thích hợp, không biến thành mặc định cho phép.
4. **Kiểm toán hai sự kiện khác nhau:** log **thay đổi entitlement** (ai cấp/thu hồi quyền, cho ai, phạm vi nào, khi nào, lý do/phê duyệt) và log **quyết định authorization** (chủ thể, hành động, tài nguyên, tenant, thời điểm, quyết định, policy/version và mã lý do phù hợp). Không đưa token, bí mật hoặc dữ liệu nhạy cảm không cần thiết vào log.
5. **Kiểm tra ở mọi đường truy cập:** API REST/GraphQL, job nền, tải file, truy vấn danh sách, export hàng loạt và thao tác trên từng bản ghi đều cần chính sách tương ứng; bộ lọc ở UI chỉ cải thiện trải nghiệm.

Với API, `401 Unauthorized` thường báo **chưa xác thực hợp lệ**; `403 Forbidden` báo **đã xác thực nhưng bị từ chối quyền**. Một hệ thống có thể dùng `404 Not Found` để hạn chế lộ sự tồn tại của tài nguyên thuộc phạm vi khác, miễn là lựa chọn này nhất quán với thiết kế API.

## 7. Những sai lầm dễ gây lỗ hổng truy cập

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ kiểm tra `isAuthenticated` | Người đã đăng nhập xem/sửa được tài nguyên không thuộc quyền | Kiểm tra chủ thể + hành động + tài nguyên + ngữ cảnh ở server |
| Có `reports.export` ở tenant thì cho mọi nhân viên xuất | Entitlement sản phẩm bị đánh đồng với permission của từng người | Kết hợp entitlement tenant, membership, role và điều kiện đối tượng |
| Tin role, `tenantId` hoặc `isAdmin` trong request do client tự đặt | Vượt quyền hoặc truy cập chéo tenant | Suy ra phạm vi đáng tin cậy từ phiên đã xác thực và dữ liệu phía server |
| Chỉ khóa endpoint `/reports/export`, bỏ qua `/reports/{id}` hoặc đường tải file trực tiếp | Lộ dữ liệu do kiểm tra quyền không đầy đủ | Dùng điểm thực thi chung, kiểm tra quyền theo đối tượng trên mọi đường đi |
| Dùng entitlement/role trong token sống quá lâu mà không có chiến lược thu hồi | Quyền đã thu hồi vẫn sử dụng được | Thiết kế hạn dùng phù hợp, phiên bản quyền, tái tra cứu hoặc vô hiệu hóa |
| Xem `DENY` là lỗi giao diện cần bỏ qua | Phá cơ chế kiểm soát khi xử lý ngoại lệ | Định nghĩa rõ `DENY` và lỗi policy; không thực thi hành động khi chưa `ALLOW` |

Điểm đặc biệt nguy hiểm là **Broken Object Level Authorization (BOLA/IDOR)**: endpoint kiểm tra một người có permission `read` nhưng không kiểm tra **đối tượng cụ thể** mà người đó đang yêu cầu. Ví dụ, thay `reportId=R17` bằng `reportId=R90` trong URL vẫn trả dữ liệu từ tenant khác. Entitlement có thể hoàn toàn đúng, nhưng quyết định authorization đã thiếu ràng buộc đối tượng.

## 8. Tự kiểm tra hiểu biết

Hãy xác định trong ba tình huống sau dữ kiện nào là entitlement và quyết định authorization phải dựa vào điều gì:

1. **Người dùng có role `editor`, nhưng tài liệu bị khóa.** Role `editor` là entitlement; authorization cần xét thêm trạng thái khóa và phải từ chối thao tác sửa nếu policy không cho phép.
2. **Tenant đã mua tính năng SSO, nhưng một tài khoản khách mời muốn sửa cấu hình SSO.** Gói có SSO là entitlement của tenant; authorization quản trị cấu hình còn phải kiểm tra quyền quản trị của tài khoản, tenant và ngữ cảnh cần thiết.
3. **Người dùng từng được cấp quyền tải hóa đơn, sau đó bị rút khỏi tenant.** Quyền hoặc membership đã cấp là dữ liệu entitlement; khi membership không còn hiệu lực, authorization phải từ chối ngay cả khi trình duyệt còn hiển thị nút tải.

Khi thiết kế một chức năng mới, hãy tự trả lời bốn câu: **ai** thực hiện, **hành động gì**, **trên đối tượng nào**, **trong ngữ cảnh nào**. Sau đó xác định entitlement nào là đầu vào, policy nào tạo quyết định và vị trí server nào chắc chắn thực thi quyết định ấy. Đó là ranh giới thực tế giữa **quyền được cấp** và **quyền truy cập được cho phép**.
