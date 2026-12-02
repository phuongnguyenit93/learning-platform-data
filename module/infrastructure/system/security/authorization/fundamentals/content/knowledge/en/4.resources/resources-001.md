# Resource là gì trong Authorization?

## 1. Resource là đối tượng nào đang được bảo vệ?

Trong **authorization (phân quyền)**, **resource (tài nguyên)** là đối tượng hoặc phạm vi mà hệ thống phải kiểm soát khi một **subject (chủ thể)** yêu cầu thực hiện một **action (hành động)** trong một **context (ngữ cảnh)** nhất định.

Ví dụ, khi người dùng An gửi yêu cầu `GET /reports/R42`, hệ thống cần trả lời: **An có được đọc báo cáo `R42` tại thời điểm này không?** Ở đây, An là subject; `report:read` là action; báo cáo `R42` là resource; tenant đang làm việc, vai trò, trạng thái báo cáo và mức bảo đảm phiên đăng nhập có thể là dữ kiện trong context hoặc thuộc tính phục vụ quyết định.

Mô hình cơ bản:

```text
Authorization request = (subject, action, resource, context)

ALLOW / DENY = evaluate(policy, subject, action, resource, context)
```

Resource **không nhất thiết là một tệp hoặc bản ghi cơ sở dữ liệu**. Đó có thể là đơn hàng, dự án, thư mục, báo cáo, cấu hình hệ thống, không gian làm việc (workspace), một tính năng quản trị hoặc một phạm vi dữ liệu. Điều cốt lõi là xác định được **đối tượng nào cần bảo vệ và quyền đang tác động lên đối tượng ấy**.

Trong chương **Resource (bổ sung 2)** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, việc hiểu resource giúp người học thiết kế phân quyền theo chủ thể – hành động – tài nguyên – ngữ cảnh; kết hợp RBAC, ABAC, quyền trên đối tượng và tenant; thực thi kiểm tra ở server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **resource thực sự** trong một yêu cầu API, phân biệt resource với đường dẫn API, action và subject.
2. Phân biệt **loại tài nguyên**, **đối tượng cụ thể**, **tập tài nguyên** và **phần dữ liệu bên trong tài nguyên**.
3. Giải thích cách thuộc tính và quan hệ của resource như `tenantId`, `ownerId`, trạng thái, mức độ nhạy cảm ảnh hưởng đến quyết định cấp quyền.
4. Thiết kế kiểm tra quyền trên từng đối tượng ở server và tránh lỗi **BOLA/IDOR** hoặc truy cập chéo tenant.
5. Đề xuất các ca kiểm thử để xác nhận resource được bảo vệ nhất quán ở API, truy vấn danh sách, tải tệp và thao tác hàng loạt.

## 2. Phân biệt resource với các thành phần liên quan

Xét yêu cầu: `PATCH /api/tenants/T1/projects/P9/tasks/K5` với người dùng `u17`.

| Khái niệm | Ý nghĩa trong yêu cầu | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai muốn thực hiện thao tác? | `user:u17`, thành viên tenant `T1` |
| **Action** | Thao tác cụ thể là gì? | `task:update` |
| **Resource type** | Loại đối tượng cần bảo vệ | `task` |
| **Resource instance** | Đối tượng cụ thể là mục tiêu | `task:K5` thuộc `project:P9` |
| **Resource scope** | Phạm vi mà đối tượng tồn tại và quyền có hiệu lực | Tenant `T1`, dự án `P9` |
| **Resource attributes** | Dữ liệu mô tả đối tượng để đánh giá quyền | `status=open`, `assigneeId=u17`, `classification=internal` |
| **Context** | Điều kiện của lần truy cập | Phiên đăng nhập hợp lệ, tenant hiện hành, MFA, thời điểm |
| **Policy** | Quy tắc quyết định | Chỉ người được phân công mới được sửa task đang mở trong đúng tenant |

**Endpoint không đồng nghĩa với resource.** Đường dẫn `/tasks/K5` là cách client định vị đối tượng trong API; hệ thống phải tra cứu task thật và xác định tenant, project, owner, trạng thái từ nguồn tin cậy. Cùng một task có thể đi qua nhiều endpoint (`GET`, `PATCH`, export, download), nhưng yêu cầu quyền cần nhất quán. Ngược lại, một endpoint `/tasks/search` có thể trả về **nhiều resource** và cần lọc từng đối tượng theo chính sách.

**Resource không phải action:** `report` là loại tài nguyên; `report:read` và `report:export` là hai hành động. Một người được đọc báo cáo không mặc nhiên được xuất báo cáo. Tương tự, `ownerId` là thuộc tính/quan hệ có thể dùng trong policy, **không phải bằng chứng rằng người sở hữu tự động được phép mọi thao tác**.

**Resource không phải entitlement:** việc gán vai trò `editor`, quyền `document:write` hoặc quan hệ cộng tác cho người dùng là dữ kiện quyền đã cấp. Authorization còn phải kiểm tra entitlement đó có áp dụng cho **resource cụ thể** và ngữ cảnh hiện tại hay không.

## 3. Những mức độ và hình thức của resource

Việc xác định đúng độ hạt (*granularity*) của resource quyết định khả năng thiết kế chính sách an toàn.

| Mức độ | Resource minh họa | Câu hỏi cần giải quyết |
| --- | --- | --- |
| **Loại tài nguyên (type)** | `invoice`, `project`, `document` | Hành động nào được định nghĩa cho loại này? |
| **Đối tượng (instance)** | Hóa đơn `INV-481`, tài liệu `DOC-22` | Subject có quyền với **chính ID này** không? |
| **Tập hợp (collection)** | Danh sách hóa đơn của tenant `T1` | Người dùng được liệt kê **những đối tượng nào**? |
| **Tài nguyên cha/con** | Workspace → project → task | Quyền ở cha có được kế thừa xuống con không, theo quy tắc nào? |
| **Trường/thuộc tính** | `employee.salary`, `customer.taxId` | Có cần ẩn/sửa riêng một trường nhạy cảm không? |
| **Tệp hoặc bản xuất dữ liệu** | PDF hóa đơn, CSV xuất báo cáo | Quyền tải tệp có được kiểm tra tại lúc phát hành liên kết không? |
| **Resource ảo/logical** | Cấu hình SSO của tenant, ngân sách dự án | Đối tượng nghiệp vụ được bảo vệ dù không tương ứng một hàng DB duy nhất |

Ví dụ, chính sách `document:read` ở mức **loại** chỉ có ý nghĩa như điều kiện chung. Để trả về tài liệu `DOC-22`, server có thể cần kiểm tra thêm mức **đối tượng**: tài liệu thuộc tenant nào, người dùng có liên quan đến tài liệu này không và có điều kiện đặc biệt không.

Tương tự, trả về một **collection** không có nghĩa mọi bản ghi bên trong đều được đọc. Khi truy vấn danh sách, hệ thống phải áp dụng giới hạn truy cập ngay trong truy vấn hoặc lớp lọc dữ liệu đáng tin cậy, tránh trả về các đối tượng mà người dùng không được thấy.

### Tài nguyên cha/con và quy tắc kế thừa

```mermaid
flowchart TD
    T["Tenant T1"] --> W["Workspace W3"]
    W --> P["Project P9"]
    P --> K["Task K5"]
    P --> D["Document D8"]
    D --> F["Attachment F2"]
```

Một mô hình thường gặp là `tenant → workspace → project → document → attachment`. Nhưng **quan hệ cha/con không tự tạo ra quyền kế thừa**. Hệ thống phải ghi rõ, ví dụ:

- Thành viên workspace được **xem** dự án trong workspace, nhưng không đương nhiên được **xóa** dự án.
- Chủ sở hữu project có thể quản lý task thuộc project, nhưng không nhất thiết được đọc các tài liệu phân loại `restricted`.
- Tệp đính kèm có thể kế thừa quyền đọc từ tài liệu cha; nếu dùng quy tắc này, server phải kiểm tra được liên kết tệp–tài liệu thật từ cơ sở dữ liệu.
- Di chuyển một document sang project khác có thể làm thay đổi quyền; cần tính lại quyền theo cha mới, không giữ nhầm cache hoặc liên kết tải dữ liệu từ phạm vi cũ.

Nếu một endpoint nhận `projectId` và `taskId`, đừng chỉ so sánh `projectId` trong URL với vai trò của người dùng; hãy xác minh **task thực sự thuộc project đó** và toàn bộ chuỗi cha được dùng trong policy là có thật.

## 4. Mô hình hóa danh tính, phạm vi và thuộc tính resource

Một resource cần có đủ thông tin để policy đánh giá. Tùy nghiệp vụ, mô hình thường bao gồm:

| Thuộc tính/quan hệ | Ví dụ | Vai trò trong authorization |
| --- | --- | --- |
| `id` | `R42` | Nhận diện đối tượng cụ thể; không mặc nhiên là bí mật hoặc quyền truy cập |
| `type` | `report` | Chọn tập action và chính sách phù hợp |
| `tenantId` / `organizationId` | `T1` | Bảo vệ ranh giới tổ chức, tránh truy cập chéo tenant |
| `parentId` / `projectId` | `P9` | Kiểm tra quan hệ cha/con và quy tắc kế thừa nếu được định nghĩa |
| `ownerId` / `assigneeId` | `u17` | Phục vụ chính sách theo chủ sở hữu, người phụ trách hoặc quan hệ |
| `status` | `draft`, `locked`, `deleted` | Cho phép/chặn thao tác theo vòng đời đối tượng |
| `classification` | `public`, `internal`, `restricted` | Xác định điều kiện truy cập dữ liệu nhạy cảm |
| `createdBy`, `createdAt` | `u17`, thời điểm tạo | Hỗ trợ nghiệp vụ, audit hoặc ràng buộc thời gian nếu policy cần |
| `sharing` / ACL | Danh sách chủ thể có `read`, `write` | Dữ liệu cấp quyền theo đối tượng |

Đây chỉ là các thuộc tính **ứng viên**. Không phải resource nào cũng có `ownerId` hoặc `tenantId`; với tài nguyên dùng chung toàn hệ thống, phạm vi có thể là `global`, nhưng cần chính sách rõ ai được truy cập. Nếu một resource có nhiều nhóm cùng sở hữu, mô hình quan hệ hoặc ACL có thể phù hợp hơn một cột `ownerId` duy nhất.

### Định danh tài nguyên phải rõ nghĩa

Một định danh có thể duy nhất toàn hệ thống (ví dụ UUID) hoặc chỉ duy nhất trong một tenant (`invoiceNo=2026-001` trong `T1`). Thiết kế cần biết khóa xác định đối tượng là `id` hay tổ hợp `(tenantId, id)` và sử dụng nhất quán khi truy vấn, cập nhật, cache, ghi log và đánh giá policy.

`UUID`, ID khó đoán hoặc URL chứa mã ngẫu nhiên **không thay thế kiểm tra authorization**. Người dùng có thể biết ID qua URL chia sẻ, thông báo, lịch sử trình duyệt hoặc rò rỉ dữ liệu. Hệ thống phải từ chối truy cập sai quyền kể cả khi ID hoàn toàn hợp lệ.

Các thuộc tính dùng để quyết định phải lấy từ **nguồn tin cậy phía server**. Ví dụ, khi client gửi `tenantId=T1`, `ownerId=u17`, `status=draft`, đó chỉ là dữ liệu đầu vào cần kiểm tra, không được dùng trực tiếp như thuộc tính resource đã xác thực. Với thao tác ghi, server kiểm tra cả **quyền sửa trường thuộc tính**; không cho client tự đổi `tenantId`, `ownerId` hoặc `classification` nếu chính sách không cho phép.

## 5. Ví dụ: cùng subject, khác resource sẽ có quyết định khác nhau

Giả sử hệ thống quản lý báo cáo SaaS có hai tenant: `T1` và `T2`. An là `analyst` còn hiệu lực tại `T1`, còn Bình là `lead` tại `T1`. Chính sách đọc báo cáo minh họa:

1. Resource phải thuộc tenant hiện hành đã xác minh, subject có membership đang hoạt động tại tenant đó, resource chưa bị xóa.
2. Subject được đọc báo cáo thông thường (`normal`) nếu chính mình là `owner` hoặc có vai trò `lead`.
3. Báo cáo `restricted` chỉ được `lead` đọc khi phiên đáp ứng MFA.
4. Thiếu điều kiện `ALLOW` thì mặc định `DENY`.

| Yêu cầu | Resource đích | Kết quả | Lý do |
| --- | --- | --- | --- |
| An đọc `R1` | `T1`, `owner=An`, `normal`, chưa xóa | `ALLOW` | Cùng tenant và là owner |
| An đọc `R2` | `T1`, `owner=Bình`, `normal`, chưa xóa | `DENY` | Cùng tenant nhưng không sở hữu và không có vai trò `lead` |
| An đọc `R3` | `T2`, `owner=An`, `normal`, chưa xóa | `DENY` | Khác tenant, dù `ownerId` trùng |
| Bình đọc `R2` | `T1`, `normal`, chưa xóa | `ALLOW` | Vai trò `lead` hợp lệ trong tenant |
| Bình đọc `R4` | `T1`, `restricted`, chưa xóa, chưa MFA | `DENY` | Thiếu điều kiện ngữ cảnh |
| Bình đọc `R4` | `T1`, `restricted`, chưa xóa, MFA hợp lệ | `ALLOW` | Thỏa điều kiện nhạy cảm |
| Bình đọc `R5` | `T1`, `deleted` | `DENY` | Trạng thái tài nguyên bị chặn |

Chỉ nhìn vai trò `analyst` hoặc `lead` không đủ để ra quyết định. Phải biết **báo cáo nào**, thuộc tenant nào, có quan hệ gì với subject và đang ở trạng thái gì. Đây là điểm phân biệt **phân quyền tại đối tượng** với việc chỉ kiểm tra permission trên một loại resource.

## 6. Luồng phân giải resource và đánh giá quyền ở server

Quy trình nên tách rõ việc **xác định đối tượng đáng tin cậy** và **đánh giá quyền trên đối tượng ấy**:

```mermaid
flowchart TD
    A["Client gọi API với resourceId"] --> B["Xác thực session, xác định subject"]
    B --> C["Xác minh tenant hiện hành và membership"]
    C --> D["Truy vấn resource trong phạm vi tenant"]
    D --> E{"Tìm được resource hợp lệ?"}
    E -->|Không| F["Không trả dữ liệu; 404 hoặc phản hồi được quy định"]
    E -->|Có| G["Đọc thuộc tính và quan hệ cần thiết"]
    G --> H["Đánh giá policy: subject + action + resource + context"]
    H --> I{"Quyết định cuối = ALLOW?"}
    I -->|Không| J["Từ chối 403 hoặc 404 theo hợp đồng API"]
    I -->|Có| K["Thực hiện thao tác đúng phạm vi"]
    F --> L["Ghi sự kiện kiểm toán phù hợp"]
    J --> L
    K --> L
```

Ở đây, **Policy Decision Point (PDP)** tính quyết định, còn **Policy Enforcement Point (PEP)** tại API/service chịu trách nhiệm không thực thi thao tác khi không có `ALLOW`. Hai vai trò có thể được cài trong cùng service. Nếu truy vấn không tìm thấy resource vì nó không tồn tại **hoặc** nằm ngoài tenant cho phép, API có thể trả `404` để tránh lộ sự tồn tại; khi từ chối truy cập tới đối tượng có thể biết được, API có thể dùng `403`. Chọn cách trả mã phản hồi nhất quán và không làm lộ thông tin qua nội dung lỗi, thời gian phản hồi hoặc các API phụ liên quan.

### Mẫu TypeScript kiểm tra quyền ở mức đối tượng

Đoạn mã sau dùng chính sách đọc báo cáo ở phần 5. Các hàm truy xuất dữ liệu/phiên là **hợp đồng minh họa** do ứng dụng triển khai thực tế:

```ts
type Role = "analyst" | "lead";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "published" | "deleted";
};

type ReadReportInput = {
  userId: string;
  activeTenantId: string;
  membership: Membership | null;
  report: Report | null;
  mfaVerified: boolean;
};

// Hàm policy thuần: thiếu dữ liệu, khác tenant hoặc không khớp rule đều DENY.
function canReadReport(input: ReadReportInput): boolean {
  const { userId, activeTenantId, membership, report, mfaVerified } = input;

  if (!membership?.active || !report) return false;
  if (membership.tenantId !== activeTenantId) return false;
  if (report.tenantId !== activeTenantId) return false;
  if (report.status === "deleted") return false;

  if (report.classification === "restricted") {
    return membership.role === "lead" && mfaVerified;
  }
  return report.ownerId === userId || membership.role === "lead";
}

async function readReport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedActiveTenant(session);
  const membership = await getCurrentMembership(session.userId, tenantId);

  // Đưa ranh giới tenant vào truy vấn. ID do client gửi không cấp quyền.
  const report = await findReportByIdAndTenant(reportId, tenantId);
  const allowed = canReadReport({
    userId: session.userId,
    activeTenantId: tenantId,
    membership,
    report,
    mfaVerified: session.mfaVerified,
  });

  await auditAuthorization({
    subjectId: session.userId,
    action: "report:read",
    resourceId: reportId,
    tenantId,
    decision: allowed ? "ALLOW" : "DENY",
  });

  // Cùng một đáp ứng đối với resource không tồn tại và resource không được xem.
  if (!allowed || !report) throw new NotFoundError();

  return toAuthorizedReportView(report);
}
```

Hàm `toAuthorizedReportView` phải chỉ trả những trường được phép công khai cho subject. Nếu báo cáo có trường dữ liệu cần quyền riêng, cần thêm kiểm tra quyền cấp trường hoặc chiếu dữ liệu (*projection*) theo chính sách. Trong ví dụ, `resolveVerifiedActiveTenant` phải xác minh tenant mà user được phép sử dụng, chứ không đơn giản chấp nhận giá trị do client gửi.

Một lượt đọc thành công chỉ chứng minh quyền **tại thời điểm kiểm tra**. Với thao tác sửa, xóa, chuyển chủ sở hữu hoặc tải nội dung nhạy cảm, phải cân nhắc việc resource đổi trạng thái/quyền giữa kiểm tra và thực thi (*time-of-check to time-of-use*). Có thể dùng điều kiện cập nhật theo tenant, trạng thái, phiên bản bản ghi, transaction hoặc kiểm tra lại ngay sát thao tác tùy đặc điểm hệ thống.

## 7. Resource ở API danh sách, tìm kiếm và thao tác hàng loạt

Các lỗi phân quyền thường xuất hiện khi một API trả về **nhiều resource**. Ví dụ, `GET /reports` nhận bộ lọc `tenantId`, `ownerId`, `status` từ client; nếu server áp dụng trực tiếp các giá trị này mà không ràng buộc quyền, người dùng có thể tìm kiếm hoặc đếm tài liệu của tenant khác.

Đối với chính sách ví dụ (chỉ owner hoặc lead được đọc báo cáo thường, report restricted đòi lead + MFA), điều kiện truy vấn có thể được diễn giải thành:

```sql
-- SQL minh họa: các tham số phải do server xác minh và bind an toàn.
SELECT id, tenant_id, owner_id, classification, status
FROM reports
WHERE tenant_id = :verified_tenant_id
  AND status <> 'deleted'
  AND (
    (classification = 'normal'
      AND (owner_id = :authenticated_user_id OR :is_tenant_lead = TRUE))
    OR
    (classification = 'restricted'
      AND :is_tenant_lead = TRUE AND :mfa_verified = TRUE)
  )
ORDER BY id
LIMIT :page_size;
```

`is_tenant_lead` được tính từ membership hiện hành còn hiệu lực ở đúng tenant; không lấy từ request. Trước khi chạy truy vấn, server phải xác thực phiên và membership, cũng như giới hạn `page_size` để tránh lạm dụng tài nguyên. SQL này chỉ minh họa **phần lọc tài nguyên**, không thay thế các kiểm tra toàn cục của endpoint (chẳng hạn quyền sử dụng tính năng hoặc policy khác).

Với danh sách, bộ lọc phân quyền nên được áp dụng **trước khi phân trang và tính tổng số kết quả**. Nếu phân trang trước rồi mới loại bỏ đối tượng bị cấm, số lượng/trang có thể thiếu hoặc lộ thông tin; `totalCount`, thống kê, gợi ý tìm kiếm và tên file cũng có thể làm lộ metadata. Khi policy phụ thuộc vào quan hệ phức tạp, cần triển khai phép lọc có thể chứng minh tương đương với quyết định ở mức đối tượng, rồi kiểm thử tính tương đương đó.

Các thao tác hàng loạt như `POST /reports/bulk-export` cần đánh giá **từng resource** trong tập được yêu cầu. Chính sách nghiệp vụ phải quyết định xử lý khi chỉ một phần đối tượng được phép: từ chối toàn bộ hoặc chỉ xử lý tập được phép và phản hồi rõ; không được lấy quyền trên resource đầu tiên làm quyền cho cả danh sách.

## 8. Resource và ranh giới tenant

Trong SaaS đa tenant, cùng một loại tài nguyên (`report`, `document`, `invoice`) được các tổ chức khác nhau sử dụng. Vì vậy, một resource thường có **phạm vi sở hữu và quản lý** tường minh:

```text
Tenant T1                    Tenant T2
  Project P1                   Project P2
    Report R1                    Report R2

Membership(user, T1) không suy ra Membership(user, T2).
```

Một người có thể có nhiều membership, ví dụ là `admin` của `T1` và `viewer` của `T2`. Quyết định phải dựa vào **membership tại tenant được xác minh cho yêu cầu**, không dùng vai trò lớn nhất của người đó ở mọi tenant.

Ba bất biến thường hữu ích:

1. Mọi resource cấp tenant phải có tenant đúng với phạm vi truy cập đã xác minh (trừ ngoại lệ rõ ràng có chính sách và kiểm soát riêng).
2. Việc một resource có `ownerId` bằng user hiện tại không được bỏ qua điều kiện tenant.
3. Quan hệ cha/con không được nối giữa hai tenant nếu mô hình dữ liệu không cho phép; nếu có trường hợp chia sẻ liên tenant, phải có cơ chế cấp phép và kiểm toán riêng thay vì tự bỏ qua kiểm tra.

Một lớp bảo vệ bổ sung là dùng **row-level security (RLS)** hoặc truy vấn được giới hạn tenant tại database. Tuy nhiên, RLS không tự thay thế mọi quy tắc nghiệp vụ như `owner`, trạng thái, classification và quyền theo action. Cần đặc biệt kiểm tra các worker nền, service account, tác vụ chuyển dữ liệu và các đường truy cập database có quyền cao hơn người dùng cuối.

## 9. Những lỗ hổng điển hình khi nhận diện resource sai

| Sai lầm | Ví dụ tấn công | Cách phòng tránh |
| --- | --- | --- |
| **BOLA/IDOR** (thiếu phân quyền mức đối tượng) | Đổi `GET /reports/R1` thành `/reports/R2` để đọc báo cáo người khác | Kiểm tra quyền trên resource thật sau khi tra cứu, không chỉ kiểm tra role chung |
| **Truy cập chéo tenant** | Người ở `T1` gửi ID báo cáo của `T2` | Ràng buộc tenant đã xác minh ở truy vấn và policy |
| **Tin quan hệ trong URL** | URL ghi `projects/P1/tasks/K5`, nhưng `K5` thực sự thuộc `P2` | Xác minh quan hệ cha/con tại server |
| **Chỉ kiểm tra resource cha** | Được xem dự án nên được tải file mật của tài liệu con | Định nghĩa quyền kế thừa và ngoại lệ tại từng cấp |
| **Field-level authorization bị bỏ qua** | Có quyền xem hồ sơ nên API trả cả số định danh hoặc lương | Chiếu/trả dữ liệu theo quyền cấp trường và mức nhạy cảm |
| **Mass assignment** | Gửi `PATCH` đổi `tenantId`, `ownerId`, `classification` | Danh sách trường được phép sửa, validate và kiểm tra action tương ứng |
| **Tải tệp bỏ qua policy** | Có URL trực tiếp tới object storage dù quyền tài liệu đã bị thu hồi | Chỉ phát hành liên kết tải sau khi kiểm tra quyền; giới hạn hạn dùng/phạm vi và phương án thu hồi |
| **Danh sách/thống kê lộ dữ liệu** | `search`, `count`, `export` trả thông tin của resource bị cấm | Ràng buộc tập dữ liệu có quyền trước lọc nghiệp vụ, phân trang, tổng hợp |
| **Quyền cũ trong cache** | Tài liệu được chuyển tenant/chủ sở hữu nhưng vẫn dùng quyền cache cũ | Cache có phạm vi tenant, version và chiến lược vô hiệu hóa khi thay đổi |
| **Kiểm tra–thực thi không nhất quán** | Task bị khóa sau khi policy cho sửa nhưng trước lúc ghi | Kiểm tra điều kiện cập nhật hoặc dùng transaction phù hợp |

### Resource trong URL chia sẻ và tệp tải xuống

Một liên kết chia sẻ có token mang tính năng lực (*capability URL*) đôi khi **chính là cơ chế cấp quyền theo thiết kế**. Nếu hệ thống dùng cách này, cần coi token là bí mật có thể cấp phạm vi truy cập cụ thể, thiết kế hạn dùng, phạm vi tài nguyên, action, thu hồi và chống rò rỉ. Điều đó khác với việc dùng một ID khó đoán rồi mặc nhiên bỏ qua authorization.

Với object storage, đường dẫn tệp hoặc signed URL không thể tự chứng minh quyền của người dùng hiện tại. Chính sách có thể cho phép tải khi kiểm tra quyền ở thời điểm phát hành URL, nhưng phải xác định hậu quả của việc URL còn hiệu lực sau khi quyền gốc bị thu hồi. Tài liệu nhạy cảm có thể yêu cầu URL ngắn hạn, proxy tải qua service hoặc cơ chế thu hồi chặt hơn.

## 10. Resource trong quản lý chính sách và kiểm toán

Để thiết kế policy dễ bảo trì, hãy xây một **bảng phân loại resource** cho hệ thống:

| Resource type | ID/scope | Các action chính | Dữ liệu cần cho quyết định |
| --- | --- | --- | --- |
| `project` | `(tenantId, projectId)` | `read`, `create`, `update`, `delete` | Membership, owner, status |
| `task` | `(tenantId, taskId)` + `projectId` | `read`, `assign`, `update` | Parent project, assignee, status |
| `report` | `(tenantId, reportId)` | `read`, `export`, `publish` | Owner, classification, status, MFA |
| `attachment` | `(tenantId, fileId)` + `documentId` | `read`, `download`, `delete` | Quyền của document cha, classification, sharing |
| `tenant-settings` | `tenantId` | `read`, `manage` | Vai trò quản trị và yêu cầu xác thực mạnh |

Mỗi loại resource nên có **nguồn dữ liệu xác thực**, cấu trúc ID, các quan hệ, vòng đời, người quản lý chính sách và nơi thực thi quyền. Tên action phải nhất quán giữa API, backend job, policy engine, log và bộ kiểm thử.

Log authorization cần đủ để giải thích **yêu cầu đã tác động vào resource nào**, ví dụ:

```json
{
  "subjectId": "u17",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R42",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "resource-not-visible",
  "policyVersion": "report-read-v3"
}
```

Đây là ví dụ một sự kiện kiểm toán, không phải thông báo lỗi công khai cho client: mã lý do chi tiết như `tenant-mismatch` có thể chỉ nên xuất hiện trong log nội bộ để tránh tiết lộ sự tồn tại của resource. Không ghi token, nội dung tệp, dữ liệu cá nhân nhạy cảm hoặc metadata quá mức vào log. Với thao tác cấp/thu hồi quyền chia sẻ cho resource, cần kiểm toán cả **thay đổi entitlement/ACL** lẫn **quyết định runtime**.

## 11. Bảng kiểm thử quyền theo resource

Để phát hiện sai sót, hãy kiểm thử những trường hợp chỉ khác **một thuộc tính hoặc quan hệ của resource**:

| Ca kiểm thử | Biến thể resource / context | Kỳ vọng theo chính sách ví dụ |
| --- | --- | --- |
| Đọc báo cáo chính chủ | `normal`, cùng tenant, `ownerId=userId`, membership active | `ALLOW` |
| Đọc báo cáo người khác | `normal`, cùng tenant, không phải owner, role `analyst` | `DENY` |
| Lead đọc báo cáo cùng tenant | `normal`, `lead`, membership active | `ALLOW` |
| ID báo cáo tenant khác | `resource.tenantId=T2`, active tenant `T1` | `DENY` |
| Sai membership tenant | Membership `T2`, active tenant `T1` | `DENY` |
| Membership bị thu hồi | `membership.active=false` | `DENY` |
| Resource bị xóa | `status=deleted` | `DENY` |
| Báo cáo mật thiếu MFA | `restricted`, `lead`, `mfaVerified=false` | `DENY` |
| Báo cáo mật có MFA | `restricted`, `lead`, `mfaVerified=true` | `ALLOW` |
| Không tìm thấy resource | `report=null` | `DENY`, phản hồi không lộ dữ liệu |
| Giả mạo owner/tenant | Client tự gửi `ownerId`, `tenantId` khác dữ liệu server | Quyết định chỉ dùng dữ liệu đáng tin cậy |
| Thao tác hàng loạt hỗn hợp | Một phần ID có quyền, một phần ID không có quyền | Không xử lý ID bị cấm; tuân thủ quy tắc atomic/partial đã định nghĩa |

Ngoài kiểm thử đơn vị cho hàm policy, hãy có kiểm thử tích hợp cho **đường đi thực tế**: gọi API bằng token thật, xác nhận lọc dữ liệu, cache, quy tắc cho resource cha/con, truy vấn danh sách và phát hành URL tải tệp. Một bất biến quan trọng là:

```text
Với mọi resource của tenant T2,
không có subject chỉ có membership ở T1 nào được ALLOW,
trừ khi tồn tại một quy tắc chia sẻ liên tenant hợp lệ, tường minh.
```

Kiểm thử bất biến này trên nhiều ID, action và vai trò có thể phát hiện lỗi mà một test thành công đơn lẻ không phát hiện được.

## 12. Bài tập vận dụng

Một hệ thống hỗ trợ khách hàng lưu `ticket` có các trường: `id`, `tenantId`, `projectId`, `assigneeId`, `status`, `containsPersonalData`. Có ba vai trò `agent`, `lead`, `auditor`.

Yêu cầu nghiệp vụ:

- `agent` được **xem và cập nhật** ticket đang `open` được phân công cho mình trong cùng tenant.
- `lead` được **xem và phân công lại** ticket trong tenant của mình, nhưng không được truy cập tenant khác.
- `auditor` được **đọc** ticket trong tenant mình; nếu `containsPersonalData=true`, phiên phải thỏa điều kiện MFA.
- Ticket đã `deleted` không được đọc/sửa qua API thông thường; membership hết hiệu lực không có quyền.

Hãy thực hiện lần lượt:

1. Chỉ ra **resource type**, resource instance, khóa định danh, resource cha (nếu có) và các thuộc tính cần cho quyết định.
2. Đề xuất các action tách biệt: `ticket:read`, `ticket:update`, `ticket:assign`.
3. Viết điều kiện `ALLOW` và rào chắn `DENY` cho từng action theo subject, resource và context.
4. Chỉ ra nơi tải `ticket` đáng tin cậy, vị trí kiểm tra quan hệ tenant/project và nơi server thực thi quyết định.
5. Lập ít nhất tám ca kiểm thử, bao gồm: đổi ID ticket để đọc của người khác, truy cập chéo tenant, giả mạo `assigneeId`, thiếu MFA, ticket đã xóa, membership bị thu hồi, truy vấn danh sách và export hàng loạt.

**Gợi ý tự đối chiếu:** Đối với `ticket:update`, việc có role `agent` là chưa đủ; cần `ticket.tenantId` khớp tenant đã xác minh, `ticket.assigneeId` khớp subject, `ticket.status=open` và membership còn hiệu lực. Với `ticket:assign`, chỉ role `lead` được thực hiện trên ticket cùng tenant; việc **thay đổi `assigneeId`** cũng cần kiểm tra người được phân công thuộc phạm vi hợp lệ nếu nghiệp vụ yêu cầu. Với `auditor`, điều kiện MFA có thể chỉ áp dụng cho ticket nhạy cảm. Không dùng thuộc tính do client tự khai làm nguồn quyết định.

## 13. Ghi nhớ

**Resource là mục tiêu cụ thể của hành động cần phân quyền**, có danh tính, phạm vi, thuộc tính và đôi khi có quan hệ cha/con hoặc ACL riêng. Một permission hoặc role chung không đủ để cho phép truy cập mọi instance. Thiết kế an toàn phải xác định được **resource thật ở server**, áp dụng policy theo **subject – action – resource – context**, bảo vệ ranh giới tenant, kiểm tra quyền nhất quán trên từng đối tượng/tập đối tượng và kiểm thử cả những đường truy cập trực tiếp không đi qua giao diện.
