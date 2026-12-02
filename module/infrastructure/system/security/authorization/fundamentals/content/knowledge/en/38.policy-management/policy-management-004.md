# Policy review — Rà soát chính sách phân quyền

> **Chương:** Policy management  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể, hành động, tài nguyên, ngữ cảnh**; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử truy cập.

Một chính sách phân quyền có thể đúng khi được tạo nhưng trở nên không còn phù hợp khi sản phẩm bổ sung chức năng, tổ chức đổi cấu trúc, tài nguyên thay chủ sở hữu hoặc quyền mới được cấp. **Policy review** là quá trình rà soát có bằng chứng để xác định: chính sách hiện tại và thay đổi dự kiến có thực thi đúng yêu cầu bảo mật, giới hạn quyền tối thiểu và không mở đường truy cập trái phép hay không.

Ví dụ: trong một hệ thống SaaS nhiều tenant, nhóm phát triển đề xuất cho phép vai trò `analyst` xuất báo cáo CSV. Nếu người duyệt chỉ kiểm tra rằng vai trò này có quyền `reports:read`, thay đổi có thể mở rộng việc đọc từng trang thành xuất toàn bộ báo cáo, bao gồm các dòng thuộc tenant khác hoặc các cột nhạy cảm. Một buổi review hiệu quả sẽ phát hiện sự khác biệt giữa `read` và `export`, đặt câu hỏi về phạm vi dữ liệu, kiểm tra thực thi trên server và yêu cầu kiểm thử phủ định trước khi duyệt.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục đích, phạm vi và đầu ra của policy review trong vòng đời quản lý phân quyền.
2. Rà soát chính sách theo mô hình **subject–action–resource–context**, kết hợp RBAC, ABAC, quyền đối tượng và ranh giới tenant.
3. Đánh giá tính đúng đắn của `allow`/`deny`, mặc định từ chối, quy tắc ưu tiên, xung đột và quyền tối thiểu.
4. Kiểm tra chính sách bằng ma trận quyền, dữ liệu kiểm thử, các trường hợp âm tính và mô phỏng tác động trước khi phát hành.
5. Tổ chức quy trình đề xuất, review độc lập, phê duyệt, versioning, triển khai, rollback, kiểm toán và rà soát định kỳ.
6. Phân biệt vấn đề trong **định nghĩa chính sách** với lỗi **áp dụng chính sách** tại API, database, worker hoặc cache.

## 2. Policy review là gì?

**Policy** là tập quy tắc quyết định ai được thực hiện hành động nào trên tài nguyên nào trong những điều kiện cụ thể. Policy có thể được thể hiện bằng cấu hình, cơ sở dữ liệu, tài liệu quy định hoặc mã (policy as code), rồi được thực thi qua hệ thống ứng dụng.

**Policy review** là hoạt động đánh giá có cấu trúc trước hoặc sau khi thay đổi chính sách nhằm xác nhận:

- **Đúng mục đích nghiệp vụ:** quyền được cấp phục vụ nhiệm vụ đã được chấp thuận.
- **Quyền tối thiểu:** không cấp các hành động hoặc phạm vi dữ liệu rộng hơn cần thiết.
- **Cô lập tài nguyên:** đảm bảo ranh giới tenant, người sở hữu, dự án, nhóm, bản ghi và cột dữ liệu.
- **Điều kiện ngữ cảnh:** các ràng buộc như phân loại dữ liệu, MFA, trạng thái tài khoản, thời hạn và mục đích truy cập được xét đúng.
- **Quy tắc từ chối:** hành vi khi thiếu thông tin hoặc xảy ra xung đột phải nhất quán, theo chính sách từ chối an toàn.
- **Khả năng thực thi và chứng minh:** điểm kiểm tra quyền trên server, test và audit xác nhận chính sách thực sự có tác dụng.
- **Quản trị thay đổi:** có owner, người duyệt, phiên bản, thời điểm hiệu lực và cách quay về phiên bản trước.

Policy review là một phần của **policy management**, không đơn giản là kiểm tra một file cấu hình. Một rule viết chính xác nhưng API bỏ qua điểm kiểm tra quyền vẫn không bảo vệ được dữ liệu.

### 2.1. Phân biệt với các hoạt động liên quan

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Policy design** | Nên áp dụng những quy tắc phân quyền nào? | Thiết kế `reports:export` riêng với `reports:read` |
| **Policy review** | Những quy tắc hiện tại/đề xuất có đúng, đủ chặt và thực thi được? | Rà soát hiệu ứng khi cho `analyst` xuất CSV |
| **Access review / recertification** | Những user/service nào hiện đang được gán quyền, có còn cần không? | Xem ai đang giữ vai trò `tenant_admin` |
| **Implementation review** | PEP có áp đúng policy ở server, database và worker? | Xác minh `GET /reports/{id}` kiểm tra tenant |
| **Audit** | Trên thực tế ai yêu cầu gì và hệ thống đã quyết định ra sao? | Truy vết quyết định xuất report và policy version |

Các hoạt động bổ trợ nhau: access review có thể phát hiện vai trò được cấp quá rộng và tạo yêu cầu sửa policy; policy review có thể yêu cầu thêm test hoặc kiểm tra việc thực thi trong ứng dụng.

## 3. Đơn vị đánh giá: subject, action, resource, context

Hãy mô hình hóa mỗi request ở điểm kiểm tra quyền (PEP) thành:

```text
request = {
  subject: user / service identity và thuộc tính tin cậy,
  action: hành động được yêu cầu,
  resource: loại, ID và metadata tài nguyên,
  context: tenant hoạt động, thời gian, MFA, mục đích, phân loại...
}
decision = policy.evaluate(request)
```

Kết quả có thể gồm `allow`/`deny`, lý do, phiên bản chính sách và phạm vi hiệu lực (dòng/cột) hoặc các nghĩa vụ bắt buộc. Khi review, không nên chỉ hỏi “role này có quyền không?”, vì quyết định có thể phụ thuộc dữ liệu và hoàn cảnh của từng yêu cầu.

| Thành phần | Ví dụ cần xem trong review | Lỗi dễ xảy ra |
|---|---|---|
| **Subject** | User thuộc tenant A, role `analyst`, tài khoản hoạt động | Tin role/tenant gửi từ client, tài khoản bị khóa vẫn có quyền |
| **Action** | `reports:read`, `reports:export`, `roles:assign` | Quyền `read` bị dùng để cho `export` |
| **Resource** | Report 42 thuộc tenant A, owner X, nhãn `restricted` | Chỉ so ID, không kiểm tra owner hoặc ACL |
| **Context** | MFA còn hiệu lực, mục đích xuất, thời gian, phê duyệt | Kiểm tra điều kiện một lần nhưng không đánh giá lại khi cần |
| **Effective scope** | Chỉ dòng khu vực Nam, cột `id`, `amount` | Cho tải toàn bộ bảng hoặc trả thêm trường nhạy cảm |
| **Obligation** | Audit sự kiện, hạn mức xuất, thời hạn tệp | Decision `allow` nhưng nghĩa vụ đi kèm không được thực thi |

### RBAC, ABAC và object/tenant trong review

- **RBAC:** xem vai trò nào có quyền nào; role có đang bị phình to theo thời gian hay không; thay đổi có làm người dùng thừa hưởng quyền ngoài dự kiến không.
- **ABAC:** xác minh các thuộc tính của subject, resource và context được lấy từ nguồn tin cậy; điều kiện có bị dùng phép OR quá rộng hoặc có ngầm định sai với giá trị thiếu không.
- **Object-level authorization:** xem người dùng có quyền trên **từng** tài nguyên qua owner/ACL hoặc quan hệ nghiệp vụ; chống truy cập ngang hàng trái phép (BOLA/IDOR).
- **Tenant isolation:** kiểm tra quan hệ tenant của subject, resource và truy vấn; ngay cả admin của tenant A cũng không được tự động đọc tenant B.
- **Row/column scope:** nếu chính sách trả về phạm vi được phép, tầng dữ liệu và tạo response phải áp giới hạn đó, không chỉ ẩn nút/cột ở giao diện.

Một chính sách được duyệt không thể dựa vào giả định rằng API client sẽ tự gửi đúng tenant, hoặc rằng danh sách ID khó đoán đủ ngăn truy cập trái phép.

## 4. Tiêu chí review một chính sách chất lượng

| Tiêu chí | Câu hỏi của người duyệt | Bằng chứng nên có |
|---|---|---|
| **Mục đích và phạm vi** | Quyền phục vụ công việc nào? Tài nguyên/hành động nào trong phạm vi? | Ticket, mô tả nghiệp vụ, owner |
| **Least privilege** | Có scope hoặc role rộng hơn yêu cầu? | Ma trận trước–sau, danh sách user/client bị ảnh hưởng |
| **Deny by default** | Nếu thiếu rule hoặc dữ liệu thuộc tính thì hệ thống làm gì? | Test unknown action/resource/subject |
| **Tách biệt nhiệm vụ** | Người yêu cầu quyền có được tự phê duyệt hoặc tự nâng quyền? | Rule SoD, quy trình approve |
| **Tenant/object boundaries** | Có đường nào bỏ qua tenant, owner, ACL? | Test liên tenant, BOLA, truy vấn database |
| **Phân loại dữ liệu** | Cột/dòng `restricted` có kiểm tra bổ sung? | Phạm vi trường, test dữ liệu nhạy cảm |
| **Nhất quán giữa entry point** | REST, GraphQL, job, export, webhook có dùng cùng policy? | Danh sách PEP, integration test |
| **Khả năng thu hồi** | Quyền mới thu hồi có hiệu lực lúc nào, cache xử lý ra sao? | TTL/version/invalidation, test revocation |
| **Khả năng kiểm toán** | Quyết định có lý do và version để truy vết? | Sự kiện audit mẫu, correlation ID |
| **Khả năng khôi phục** | Thay đổi lỗi có rollback an toàn? | Version đã ký duyệt, runbook rollback |

Không có một checklist duy nhất cho mọi hệ thống. Quyền `view-public-catalog` có thể dùng thủ tục nhẹ hơn quyền `roles:assign`, `delete-tenant` hoặc `export-sensitive-data`. Điều quan trọng là **độ nghiêm ngặt của review tương xứng rủi ro**.

### 4.1. Các nhóm câu hỏi phải trả lời rõ

1. **Ai được thêm quyền?** User hiện tại, nhóm, service account, tất cả thành viên của role hay tenant mới? Chính sách có hiệu lực cho chủ thể chưa tồn tại ở thời điểm review không?
2. **Hành động nào tăng/giảm?** Đọc, sửa, xóa, xuất, chia sẻ hay cấp quyền? Chức năng tương tự tên có rủi ro khác nhau.
3. **Tài nguyên nào bị ảnh hưởng?** Từng object, tập dữ liệu, project, tenant, hệ thống toàn cục hay tài nguyên nhạy cảm?
4. **Giới hạn theo hoàn cảnh nào?** MFA, trạng thái tài khoản, mục đích, thời hạn, IP/network hay phê duyệt?
5. **Ai có thể sửa chính sách hoặc vai trò?** Có ngăn leo thang quyền, tự cấp quyền, vòng lặp phê duyệt và đường “break glass” thiếu kiểm soát?
6. **Nếu phụ thuộc lỗi thì sao?** Khi PDP, ACL store hoặc attribute provider không sẵn sàng, PEP có fail-closed hay dựa vào `allow` cũ?
7. **Thay đổi này có mở rộng quyền vô tình không?** Ví dụ policy mới cộng thêm rule nhưng bỏ điều kiện tenant trong nhánh OR.

## 5. Ma trận quyền và phân tích thay đổi trước–sau

Review nên bắt đầu bằng một ma trận có các **quyết định kỳ vọng**, không chỉ bằng mã nguồn policy. Giả định nền tảng quản lý báo cáo SaaS có hai tenant A và B, role `viewer`, `analyst` và `tenant_admin`.

| Chủ thể | Hành động | Tài nguyên/ngữ cảnh | Quyết định kỳ vọng |
|---|---|---|---|
| Viewer A | `reports:read` | Report công khai nội bộ tenant A, đủ ACL | Cho phép |
| Viewer A | `reports:export` | Report tenant A | Từ chối |
| Analyst A | `reports:export` | Report tenant A, dòng/cột được cấp, mục đích hợp lệ | Cho phép trong scope |
| Analyst A | `reports:export` | Report tenant B | Từ chối |
| Analyst A | `reports:export` | Cột `customer_phone` bị cấm | Từ chối yêu cầu vượt scope |
| Tenant admin A | `users:role:assign` | Gán role trong tenant A, không vượt quyền của mình | Có điều kiện |
| Tenant admin A | `users:role:assign` | Gán `platform_admin` hoặc gán role tenant B | Từ chối |
| Service báo cáo | `reports:generate` | Tenant được giao và có job hợp lệ | Có điều kiện |
| Service báo cáo | `reports:download` | Tệp riêng của user khác không được ủy quyền | Từ chối |

Khi có yêu cầu “cho analyst xuất báo cáo”, người duyệt cần so sánh **tập request được phép trước và sau thay đổi**, đặc biệt các request có dữ liệu nhạy cảm:

```text
newlyAllowed = Allow(after) - Allow(before)
newlyDenied  = Allow(before) - Allow(after)
```

Nếu thay đổi nhằm cấp thêm quyền cho analyst tenant A, mọi `newlyAllowed` ngoài tập `tenant_A ∩ approved_reports ∩ approved_rows ∩ approved_columns` là dấu hiệu phải điều tra.

Với chính sách phức tạp, không thể liệt kê vô hạn request; hãy kết hợp bảng kiểm thử đại diện, property tests, kiểm tra tĩnh, dữ liệu thực tế đã ẩn danh/khử nhạy cảm và mô phỏng ảnh hưởng trên tập quyết định đã ghi nhận.

## 6. Ví dụ: review phát hiện điều kiện OR sai

Giả sử có đề xuất policy:

```ts
// VÍ DỤ SAI: nhánh role analyst bỏ qua điều kiện tenant.
function canReadReport(user: User, report: Report): boolean {
  return user.role === "analyst" ||
    (user.tenantId === report.tenantId && report.ownerId === user.id);
}
```

Khi `user.role === "analyst"` đúng, người dùng được xem **mọi** report, kể cả report thuộc tenant khác. Đây là lỗi logic được phát hiện khi review chủ thể, tài nguyên và ranh giới tenant cùng lúc.

Một phiên bản minh họa dễ đánh giá hơn:

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  roles: Set<"viewer" | "analyst" | "tenant_admin">;
  regionIds: Set<string>;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  regionId: string;
  classification: "internal" | "restricted";
  allowedReaders: Set<string>;
};

type Context = { mfaFresh: boolean };

type Decision =
  | { allow: false; reason: string }
  | { allow: true; allowedColumns: readonly string[] };

function reviewableReadPolicy(
  subject: Subject,
  report: Report,
  context: Context
): Decision {
  // Điều kiện chặn luôn có hiệu lực trước các nhánh cho phép.
  if (!subject.active) {
    return { allow: false, reason: "inactive_subject" };
  }
  if (subject.tenantId !== report.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (report.classification === "restricted" && !context.mfaFresh) {
    return { allow: false, reason: "mfa_required" };
  }

  const ownsReport = report.ownerId === subject.id;
  const hasReaderGrant = report.allowedReaders.has(subject.id);
  const analystInRegion =
    subject.roles.has("analyst") &&
    subject.regionIds.has(report.regionId);

  const permitted = ownsReport || hasReaderGrant || analystInRegion;
  if (!permitted) return { allow: false, reason: "no_object_permission" };

  return {
    allow: true,
    // Quyết định còn cần được áp dụng khi tạo response/truy vấn.
    allowedColumns: ["id", "title", "summary"]
  };
}
```

Đoạn mã trên là **ví dụ chính sách**, chưa phải triển khai hoàn chỉnh: ứng dụng cần tải `subject`, `report`, ACL và context từ nguồn tin cậy; cần xử lý sai lệch thời gian, quyền bị thu hồi và cơ chế phân loại cột thực tế. Đặc biệt, `ownsReport` và `allowedReaders` chỉ được phép dùng nếu chính sách nghiệp vụ xác định chúng là căn cứ hợp lệ. Không phải mọi chủ sở hữu đều có quyền xem tài nguyên `restricted`.

Người duyệt phải xác nhận các bất biến (*invariants*):

- Không một `allow` nào vượt ranh giới tenant.
- User bị khóa luôn bị từ chối.
- Đối tượng nhạy cảm yêu cầu điều kiện ngữ cảnh phù hợp.
- Role `analyst` chỉ được cấp phạm vi khu vực đã phân công.
- Trường bị cấm không được đưa vào response và bản xuất.
- Khi thiếu dữ liệu về vai trò, ACL, tenant hoặc policy, ứng dụng **không tự cho phép**.

**Lưu ý về deny overrides:** Trong một policy engine có nhiều rule, cần định nghĩa rõ quy tắc gộp quyết định (ví dụ deny overrides, permit overrides hoặc first applicable). Không mặc định mọi engine đều dùng cùng chiến lược. Khi có rule `deny` cho dữ liệu nhạy cảm, review phải đảm bảo không có một nhánh `allow` khác vô hiệu hóa nó ngoài ý định.

## 7. Kiểm tra chính sách tại điểm thực thi

Policy có thể được đánh giá ở một thành phần quyết định (Policy Decision Point — PDP), rồi áp dụng ở nhiều thành phần thực thi (Policy Enforcement Point — PEP). Người duyệt phải biết **dữ liệu nào đi qua PEP nào**, nhất là khi hệ thống có nhiều tuyến truy cập.

```mermaid
flowchart TD
    A[Người dùng hoặc service gọi API] --> B[API xác thực danh tính và token]
    B --> C[PEP xây request: subject action resource context]
    C --> D[PDP đánh giá policy phiên bản đang hiệu lực]
    D --> E{Quyết định}
    E -->|Deny/không xác định| F[Từ chối và ghi audit]
    E -->|Allow cùng scope| G[PEP áp tenant, ACL, row/column scope]
    G --> H[Database hoặc object store]
    H --> I[Trả response chỉ trong phạm vi đã cấp]
    D --> J[Log decision/policy version]
```

Bảng điểm cần soát:

| Đường truy cập | Vấn đề người duyệt cần kiểm tra |
|---|---|
| REST/GraphQL API | Có PEP cho từng endpoint, field, mutation và object không? |
| Query database | Mọi truy vấn có điều kiện tenant/ACL/row scope ở tầng dữ liệu không? |
| Search/index | Kết quả và tổng số bản ghi có được giới hạn theo quyền không? |
| Export/report | Quyền `export` có tách `read`, scope cột/dòng, hạn mức và quyền tải không? |
| Background jobs | Quyền của người tạo job có bị dùng quá lâu; worker có kiểm tra lại khi thực thi? |
| Cache | Cache hit có bỏ qua PEP; quyết định `allow` cũ có sống sau khi bị thu hồi quyền? |
| Object storage/CDN | URL tải/tệp có riêng tư, hết hạn, được kiểm soát theo owner/tenant? |
| Service-to-service | Service account có bị dùng để bỏ qua quyền nghiệp vụ; token có audience đúng không? |
| Admin API | Có ngăn tự nâng quyền, cấp role vượt phạm vi, bỏ qua phê duyệt không? |

Review policy không thể hoàn tất chỉ bằng test unit gọi hàm `policy.evaluate` nếu các đường thực thi chính vẫn chưa có điểm kiểm tra quyền tương ứng.

## 8. Quy trình policy review trong nhóm phát triển

Một quy trình thực tế gồm các bước sau:

### Bước 1 — Mở yêu cầu và xác định owner

Ghi nhận: policy ID, phiên bản hiện tại, mục tiêu thay đổi, hệ thống/API chịu ảnh hưởng, chủ sở hữu nghiệp vụ, người đề xuất, mức độ nhạy cảm dữ liệu và lý do cần quyền mới. Xác định phạm vi tenant và vai trò liên quan. Nếu thiếu chủ sở hữu hoặc yêu cầu nghiệp vụ mơ hồ, trả yêu cầu để bổ sung trước khi review.

### Bước 2 — Lập bản đồ tác động

Liệt kê rule được thêm/sửa/xóa, vai trò nào hưởng quyền, resource và endpoint nào bị ảnh hưởng, đường đi tới database/worker/cache, thay đổi trong quyền hành động và scope dữ liệu. Phân loại thay đổi thành:

- **Mở rộng quyền:** cần rà soát đặc biệt vì làm tăng tập request `allow`.
- **Thu hẹp quyền:** kiểm tra tác động hoạt động và tính nhất quán của các bản cache/token cũ.
- **Thay đổi điều kiện/thuộc tính:** kiểm tra hành vi của `null`, thuộc tính thiếu, dữ liệu nguồn sai hoặc đến trễ.
- **Thay đổi cơ chế hợp nhất rule:** kiểm tra các xung đột `allow`/`deny`.

### Bước 3 — Đánh giá logic bảo mật

Dùng ma trận subject–action–resource–context và các bất biến đã đặt ra. Kiểm tra default deny, tính nhất quán tenant, giới hạn ACL, thuộc tính ABAC, separation of duties, hành động quản trị, chống tự nâng quyền và fail-closed.

### Bước 4 — Kiểm thử với dữ liệu đại diện

Chạy test chính sách và test tích hợp ở server. Tạo ít nhất hai tenant, nhiều role, resource cùng ID nhưng khác tenant, trường nhạy cảm và trường hợp ACL thay đổi. So sánh tập quyết định trước/sau để phát hiện quyền mới ngoài phạm vi được chấp nhận.

### Bước 5 — Review độc lập và phê duyệt

Người duyệt phải đủ kiến thức về nghiệp vụ và phân quyền, lý tưởng không là người duy nhất tự viết và tự duyệt thay đổi nhạy cảm. Với thay đổi mức rủi ro cao, có thể cần phê duyệt bổ sung từ owner dữ liệu hoặc nhóm bảo mật theo quy trình tổ chức.

### Bước 6 — Triển khai có kiểm soát

Gắn phiên bản policy rõ ràng, lưu diff, test và phê duyệt. Triển khai thử/staging, đo khác biệt quyết định, cân nhắc canary hoặc shadow evaluation nếu hệ thống cho phép. Không biến policy chưa được duyệt thành quyền thực trong sản phẩm.

### Bước 7 — Theo dõi, khắc phục và review lại

Theo dõi tỷ lệ deny/allow thay đổi, lỗi authorization, sự kiện cross-tenant, ảnh hưởng nghiệp vụ, cache/invalidation và audit. Đặt điều kiện rollback nếu tập quyền mở rộng bất thường. Lên lịch rà soát định kỳ và kích hoạt review sớm khi có thay đổi nghiêm trọng.

**Không coi việc merge cấu hình là dấu hiệu đã hoàn thành review:** cần chứng minh policy mới được áp dụng tại các PEP và cùng phiên bản dự kiến.

## 9. Policy as code: đưa yêu cầu review vào thay đổi có thể kiểm chứng

Lưu chính sách dưới dạng mã hoặc cấu hình có kiểm soát phiên bản giúp xem diff, kiểm thử và ghi lịch sử phê duyệt. Ví dụ manifest minh họa một thay đổi:

```yaml
policyId: reports-export
version: 8
owner: data-platform
changeReason: "Cho analyst xuất dữ liệu đã được phê duyệt"
appliesTo:
  actions: [reports:export]
  resources: [report]
requirements:
  subjectActive: true
  sameTenant: true
  rolesAny: [analyst]
  approvedPurpose: true
  restrictedColumnsAllowed: false
obligations:
  audit: true
  maxRows: 100000
```

Đây là **manifest mô tả nghiệp vụ**, không phải ngữ pháp chuẩn của một policy engine và tự nó không thực thi gì. Đặc biệt, `sameTenant: true` chỉ an toàn nếu engine lấy tenant từ danh tính/tài nguyên đáng tin cậy và áp bộ lọc vào các truy vấn thực tế.

Một pull request thay đổi policy nên có:

1. **Vấn đề:** người dùng nào không thực hiện được tác vụ nào và lý do cần thay đổi.
2. **Diff hành vi:** request nào chuyển từ deny sang allow (và ngược lại), scope được giữ chặt ở đâu.
3. **Tác động:** role, tenant, client, API, resource, dữ liệu nhạy cảm và khả năng thu hồi.
4. **Bằng chứng:** bảng decision, test tự động, kết quả staging/shadow/canary, review code của PEP nếu có thay đổi.
5. **Vận hành:** policy version, người duyệt, cách phát hành, monitor, rollback và thời điểm review lại.

Không đưa token thật, dữ liệu khách hàng nhạy cảm hoặc bí mật vào policy test fixtures và mô tả PR.

### 9.1. Giữ rule rõ ràng, dễ giải thích

Một policy khó hiểu thường chứa nhiều phủ định, điều kiện OR lồng nhau hoặc wildcard rộng. Khi review:

- Ưu tiên rule nhỏ có tên rõ ràng cho từng action và điều kiện.
- Định nghĩa thứ tự ưu tiên nếu rule xung đột; ghi lý do của từng quyết định.
- Tránh role toàn năng vô tình kế thừa mọi chức năng trong tương lai.
- Hạn chế đặc quyền tạm thời bằng ngày hết hạn và cơ chế thu hồi.
- Đảm bảo các thay đổi role/attribute ở identity service được truyền tới PDP đúng yêu cầu.
- Phân biệt quyền quản trị tenant với quyền quản trị nền tảng.

## 10. Test policy: từ happy path đến bất biến bảo mật

### 10.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Kỳ vọng | Lỗi có thể phát hiện |
|---|---|---|
| User có role và ACL hợp lệ, cùng tenant | Allow trong scope đã cấp | Rule từ chối nhầm quyền hợp lệ |
| User có role nhưng khác tenant | Deny | Rò rỉ liên tenant |
| User cùng tenant nhưng không có quyền đối tượng | Deny | BOLA/IDOR |
| User bị vô hiệu hóa | Deny | Tin vào role mà bỏ qua trạng thái tài khoản |
| Đối tượng `restricted`, thiếu MFA mới | Deny | Bỏ điều kiện ABAC |
| Scope token chỉ cho `read`, request `export` | Deny | Suy diễn quyền `read` quá rộng |
| Analyst chỉ được xem vùng Nam, request vùng Bắc | Deny | Bỏ qua row scope |
| Trường bị cấm được thêm vào export | Deny hoặc lọc theo hợp đồng đã quy định | Lộ dữ liệu qua column scope |
| Tenant admin tự cấp `platform_admin` | Deny | Leo thang quyền |
| Service account có quyền máy nhưng thiếu tenant grant | Deny | Bỏ qua authorization nghiệp vụ |
| Resource bị chuyển owner/ACL bị thu hồi | Deny từ thời điểm chính sách yêu cầu | Stale permission/cache |
| Policy hoặc thuộc tính bị thiếu/lỗi | Fail-closed | Mặc định allow sai |
| Truy cập qua job, search, CDN hoặc cache hit | Cùng ranh giới quyền như API trực tiếp | Bypass PEP |
| Hai rule có quyết định trái nhau | Theo thuật toán kết hợp đã chọn | Cho phép do xung đột không được xử lý |

### 10.2. Ví dụ kiểm thử chính sách minh họa

```ts
describe("reports.read policy", () => {
  const tenantA = "tenant_A";
  const analyst = {
    id: "user_42",
    tenantId: tenantA,
    active: true,
    roles: new Set(["analyst"] as const),
    regionIds: new Set(["VN-SOUTH"])
  };

  const report = {
    id: "report_57",
    tenantId: tenantA,
    ownerId: "owner_9",
    regionId: "VN-SOUTH",
    classification: "internal" as const,
    allowedReaders: new Set<string>()
  };

  it("cho phép analyst trong khu vực và tenant của mình", () => {
    expect(reviewableReadPolicy(analyst, report, { mfaFresh: false }).allow)
      .toBe(true);
  });

  it("không cho phép dù cùng role nhưng khác tenant", () => {
    const otherTenant = { ...report, tenantId: "tenant_B" };
    expect(reviewableReadPolicy(analyst, otherTenant, { mfaFresh: true }).allow)
      .toBe(false);
  });

  it("từ chối tài nguyên restricted nếu thiếu MFA mới", () => {
    const restricted = { ...report, classification: "restricted" as const };
    expect(reviewableReadPolicy(analyst, restricted, { mfaFresh: false }).allow)
      .toBe(false);
  });

  it("không cho analyst xem report ngoài vùng phụ trách", () => {
    const north = { ...report, regionId: "VN-NORTH" };
    expect(reviewableReadPolicy(analyst, north, { mfaFresh: true }).allow)
      .toBe(false);
  });

  it("từ chối subject không hoạt động", () => {
    const inactive = { ...analyst, active: false };
    expect(reviewableReadPolicy(inactive, report, { mfaFresh: true }).allow)
      .toBe(false);
  });
});
```

Đoạn này minh họa unit test cho hàm ở mục 6. Dữ liệu `roles` cần được định kiểu tương thích trong dự án thực tế. **Unit test policy không xác minh được API đã gọi PEP**; cần thêm integration test gọi API/worker thật và so sánh response/side effect. Với policy lớn, property-based test có thể sinh nhiều subject/resource và kiểm tra bất biến “không cross-tenant”, “không có quyền khi inactive”, “role không tự vượt ACL” theo mô hình chính sách được duyệt.

### 10.3. Review chính sách khi có policy engine

Nếu dùng engine như OPA, Cedar hoặc một engine nội bộ, cần kiểm tra đúng **ngữ nghĩa thực tế** của ngôn ngữ và thuật toán kết hợp rule. Tên hàm hoặc cấu trúc YAML ở các hệ thống khác nhau có thể chỉ giống bề ngoài nhưng cho quyết định khác nhau.

Bộ kiểm thử nên dùng cách gọi engine thực sự để kiểm tra quyết định, không tự viết lại logic trong test theo cùng thuật toán rồi cho rằng đã chứng minh engine hoạt động đúng. Ngoài kết quả allow/deny, cần kiểm tra việc truyền subject/action/resource/context, dữ liệu thuộc tính, scope và nghĩa vụ đến PEP.

## 11. Phê duyệt, tách biệt nhiệm vụ và thay đổi khẩn cấp

Policy là điểm điều khiển quyền của nhiều người dùng. Một thay đổi rất nhỏ có thể ảnh hưởng hàng nghìn request, vì vậy review cần phân rõ trách nhiệm:

| Vai trò trong quy trình | Trách nhiệm |
|---|---|
| Người đề xuất | Nêu lý do nghiệp vụ, phạm vi và kết quả mong muốn |
| Policy owner | Chịu trách nhiệm ý nghĩa, tính hợp lệ và vòng đời rule |
| Người duyệt độc lập | Rà logic quyền, tác động và bằng chứng kiểm thử |
| Data/resource owner | Xác nhận ràng buộc dữ liệu nhạy cảm và phạm vi đối tượng |
| Nhóm vận hành/phát hành | Áp đúng phiên bản, giám sát và rollback |
| Nhóm kiểm toán/bảo mật khi cần | Xem chứng cứ, thay đổi rủi ro cao và kiểm soát đặc quyền |

**Separation of duties (SoD)**: người yêu cầu cấp quyền cho chính mình không nên tự là người duy nhất phê duyệt. Việc thêm một vai trò có thể cấp quyền rộng cần đánh giá cả khả năng người giữ vai trò đó tiếp tục cấp quyền mới, sửa policy hoặc tắt audit.

Đôi khi hệ thống cần truy cập khẩn cấp (*break glass*). Nếu tổ chức cho phép, đây phải là đường được định nghĩa rõ: có thời hạn, đối tượng và người chịu trách nhiệm, lý do, xác minh bổ sung khi phù hợp, audit đủ chi tiết, cảnh báo và review sau sự kiện. Không đưa một rule `allow all` vĩnh viễn vào policy chính chỉ để xử lý một sự cố nhất thời.

## 12. Versioning, rollout và rollback chính sách

Mỗi quyết định nên có khả năng gắn với một phiên bản policy để tra cứu. Ví dụ:

```json
{
  "decision": "deny",
  "subjectId": "user_42",
  "action": "reports:export",
  "resourceId": "report_57",
  "tenantId": "tenant_A",
  "reasonCode": "column_scope_exceeded",
  "policyId": "reports-export",
  "policyVersion": 8,
  "correlationId": "req_7a1f"
}
```

Trước khi rollout, cần xác nhận:

1. Các điểm thực thi cần thiết đã dùng đúng chính sách hoặc phiên bản tương thích.
2. Cache của quyết định `allow`/thuộc tính/response không duy trì chính sách cũ quá hạn đã cam kết.
3. Các quyết định mới cho phép được dự kiến từ ma trận tác động.
4. Metrics, audit và cảnh báo có thể phát hiện tăng `allow` bất thường hoặc truy cập chéo phạm vi.
5. Có bản policy ổn định để rollback, cùng quy trình đảm bảo rollout/rollback đến mọi service và vùng triển khai.

**Shadow evaluation** là cách chạy thêm phiên bản policy mới để ghi lại quyết định dự kiến trong khi vẫn áp dụng phiên bản hiện hành. Nó hữu ích khi thay đổi phức tạp nhưng cần bảo đảm shadow decision không trở thành quyền thật, không tạo side effect và không ghi dữ liệu nhạy cảm vào log.

**Canary** có thể áp phiên bản mới cho một nhóm nhỏ tenant/client được phép, rồi mở rộng nếu số liệu ổn. Một thay đổi làm giảm quyền đôi khi khiến nhiều request hợp lệ bị từ chối, cần kiểm tra tác động nghiệp vụ trước khi rollout rộng. Ngược lại, chỉ đo tỉ lệ lỗi thấp không chứng minh policy mới an toàn; phải đối chiếu quyền được cấp với mục tiêu đã duyệt.

Khi rollback, đừng mặc định cache đã đổi về trạng thái đúng. Cần invalidation/versioning, tái đồng bộ ở mọi PEP và test hồi quy với cả cache hit.

## 13. Rà soát định kỳ và review theo sự kiện

Không phải policy chỉ được kiểm tra khi có pull request. Một số sự kiện nên kích hoạt review:

- Thêm sản phẩm, endpoint, dữ liệu nhạy cảm hoặc tenant mới.
- Tái cấu trúc vai trò/phòng ban, sáp nhập tenant, thay đổi owner dữ liệu.
- Bổ sung tích hợp bên thứ ba hoặc service account có quyền mới.
- Phát hiện IDOR/BOLA, rò rỉ cross-tenant hoặc bypass authorization.
- Quyền bị thu hồi nhưng token/cache/worker vẫn chấp nhận quyết định cũ.
- Policy có quá nhiều ngoại lệ hoặc quyền khẩn cấp tồn tại quá thời hạn.
- Audit chỉ ra các lệnh `allow` không có lý do nghiệp vụ tương ứng.
- Thay đổi tiêu chuẩn nội bộ/quy định liên quan đến loại dữ liệu đang quản lý.

Tần suất review định kỳ nên do tổ chức chọn dựa trên rủi ro và tốc độ thay đổi. Các hành động nhạy cảm hoặc đặc quyền cao có thể cần rà soát thường xuyên hơn. Tránh giả định một chu kỳ cố định cho mọi chính sách.

### Kết quả review có thể là gì?

| Kết quả | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| **Approved** | Đáp ứng tiêu chí và có bằng chứng đầy đủ | Triển khai theo quy trình |
| **Approved with conditions** | Chấp thuận có điều kiện cụ thể được kiểm soát | Hoàn tất điều kiện trước khi có hiệu lực, nếu cần |
| **Changes requested** | Có lỗi logic hoặc thiếu bằng chứng | Sửa rule, bổ sung test và review lại |
| **Rejected** | Đề xuất vượt quyền hoặc rủi ro không được chấp nhận | Thiết kế lại phương án nghiệp vụ |
| **Retire/deprecate** | Rule cũ không còn cần thiết | Lập kế hoạch loại bỏ, kiểm tra tác động, thu hồi quyền |

Một quyết định có giá trị phải ghi nhận **lý do, người duyệt, phiên bản, thời điểm và bằng chứng**; chỉ đánh dấu “reviewed” mà thiếu nội dung không đủ để truy vết.

## 14. Audit và bằng chứng cho policy review

Hệ thống nên lưu bằng chứng đủ trả lời:

- Policy nào đã thay đổi, từ phiên bản nào sang phiên bản nào, ai đề xuất và ai duyệt?
- Những tài nguyên, tenant, vai trò và API nào chịu tác động?
- Test nào đã chạy, kết quả thế nào; có test vượt quyền liên tenant/đối tượng hay không?
- Khi phát hành, PEP nào đã áp phiên bản mới và có cache cần làm mới?
- Quyết định allow/deny trong vận hành được đưa ra bởi phiên bản nào?
- Có ngoại lệ, phê duyệt tạm thời hoặc incident nào cần review lại?

Tách audit của **quá trình thay đổi policy** khỏi audit của **các request chịu policy**. Khi phân tích sự cố, kết hợp hai dòng sự kiện qua policy version, timestamp và correlation ID. Không ghi nguyên access token, secret, dữ liệu cá nhân nhạy cảm hoặc payload báo cáo vào log; bản thân audit log cũng phải có quyền đọc và thời hạn lưu phù hợp.

## 15. Bài thực hành: review yêu cầu xuất dữ liệu

**Bối cảnh:** nền tảng SaaS có tenant `alpha`, `beta`. Vai trò `analyst` đang được đọc báo cáo theo khu vực. Nhóm sản phẩm đề xuất rule mới:

```yaml
if:
  role: analyst
  action: reports:export
then: allow
```

Rule này chỉ là cấu hình minh họa. Nó không mô tả tenant, ACL, dòng/cột, phân loại dữ liệu hoặc các điều kiện nghiệp vụ.

**Nhiệm vụ của người học:**

1. Viết yêu cầu review: mục tiêu nghiệp vụ, phạm vi tenant, vai trò và loại dữ liệu, owner và người duyệt.
2. Chỉ ra ít nhất năm rủi ro của rule trên, trong đó phải có cross-tenant, BOLA, xuất cột nhạy cảm và việc người dùng đã bị thu hồi quyền.
3. Viết ma trận quyết định cho ít nhất hai tenant, ba vai trò và các trường hợp có/không có phê duyệt.
4. Đề xuất rule sửa lại theo subject–action–resource–context, với scope hiệu lực và nghĩa vụ audit/giới hạn khối lượng.
5. Thiết kế test âm tính khi user đổi report ID, tenant ID, khu vực, cột, gọi API trực tiếp, tải file của người khác hoặc khi ACL bị thu hồi.
6. Xác định PEP ở API yêu cầu export, worker tạo file và endpoint tải; mô tả kiểm tra quyền khi job đang chạy.
7. Chuẩn bị kế hoạch phát hành gồm version, kết quả diff trước–sau, phê duyệt, monitor, rollback và invalidation.

**Tiêu chí hoàn thành:** người học chứng minh được rằng không tồn tại request `allow` ngoài tenant, ACL, khu vực và cột được cấp; người không có quyền `export` không thể dùng quyền `read` để lấy bản xuất; thay đổi được kiểm toán và có khả năng khôi phục.

## 16. Những nguyên tắc cần nhớ

1. **Policy review phải kiểm tra quyết định thực sự đối với subject, action, resource và context**, không chỉ đọc tên role hoặc một dòng `allow`.
2. **RBAC, ABAC, quyền cấp đối tượng và tenant đều cần được xem xét**, đặc biệt khi chính sách mở rộng quyền.
3. **Deny by default, quyền tối thiểu và chống tự nâng quyền** là các tiêu chí nền tảng của review.
4. **Bằng chứng quan trọng hơn cảm giác đúng:** cần ma trận quyền, test âm tính, diff trước–sau, kiểm tra PEP và phạm vi dữ liệu thực tế.
5. **Policy được duyệt phải được thực thi nhất quán** tại API, database, cache, worker, export và các service liên quan.
6. **Phê duyệt, versioning, rollout, rollback và audit** giúp theo dõi trách nhiệm và xử lý sự cố khi chính sách thay đổi.
7. **Rà soát chính sách là hoạt động liên tục**, được kích hoạt bởi cả thay đổi nghiệp vụ, thay đổi hệ thống lẫn tín hiệu an ninh.

