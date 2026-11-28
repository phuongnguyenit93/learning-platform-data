# Overbroad role — vai trò được cấp quyền quá rộng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết **overbroad role** trong mô hình RBAC: một vai trò chứa quá nhiều quyền, quá nhiều tài nguyên hoặc có phạm vi áp dụng vượt nhu cầu công việc.
- Phân biệt role quá rộng với thiếu kiểm tra phân quyền, role creep, role explosion và lỗi truy cập chéo tenant.
- Phân tích quyền bằng bộ bốn **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**.
- Thiết kế lại vai trò theo nguyên tắc **least privilege**, kết hợp RBAC với ABAC, quyền sở hữu, quyền cấp đối tượng và giới hạn tenant.
- Kiểm thử việc gán vai trò, kế thừa quyền và các đường đặc quyền không mong muốn; lên kế hoạch thu hẹp quyền mà không làm gián đoạn nghiệp vụ hợp lệ.

## 1. Overbroad role là gì?

Trong **Role-Based Access Control (RBAC)**, quyền thường được gán cho **role**, rồi người dùng hoặc service account được gán một hay nhiều role. Một role trở nên **overbroad** khi tập quyền hoặc phạm vi của nó lớn hơn mức cần thiết để thực hiện các nhiệm vụ được giao.

Ví dụ, vai trò `content-editor` đáng lẽ chỉ được sửa bài viết trong tenant của mình, nhưng lại có thêm quyền:

~~~text
content-editor
  article:read
  article:update
  article:publish
  user:delete                 <-- không thuộc nhiệm vụ biên tập
  member:assign_role         <-- có thể tạo đường tự nâng quyền
  customer-data:export_all   <-- dữ liệu nhạy cảm, phạm vi quá lớn
~~~

Đây vẫn là lỗi phân quyền **ngay cả khi** backend gọi hàm `authorize()` ở mọi endpoint và hàm đó hoạt động đúng theo bảng quyền hiện hành. Nguyên nhân là **bảng quyền đã cho phép quá nhiều**: một yêu cầu nguy hiểm có thể nhận `ALLOW` hợp lệ về mặt kỹ thuật nhưng trái với nhu cầu và rủi ro nghiệp vụ.

**Ví dụ phân biệt:** thiếu authorization check là endpoint xóa người dùng không kiểm tra `user:delete`. Overbroad role là endpoint **có kiểm tra** `user:delete`, nhưng role `content-editor` vô tình **đã được cấp** quyền đó. Cả hai có thể dẫn tới leo thang đặc quyền, nhưng cách sửa khác nhau.

### Role là một phần của quyết định, không phải toàn bộ quyết định

Một quyết định phân quyền có thể mô tả:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY
~~~

- **Subject:** danh tính, role, nhóm, trạng thái tài khoản và tenant membership hiện tại.
- **Action:** thao tác cụ thể, chẳng hạn `invoice:read`, `invoice:refund`, `role:assign`.
- **Resource:** hóa đơn/tài liệu/tài khoản nào, thuộc tenant nào, owner nào, đang ở trạng thái gì.
- **Context:** mức xác thực, thời gian, hạn mức, quan hệ giữa người yêu cầu và đối tượng, quy tắc phê duyệt.

Một role `manager` không tự động có nghĩa “được thao tác trên mọi tài nguyên”. Role chỉ cung cấp **một đầu vào về quyền**; server vẫn phải đánh giá các ràng buộc của tài nguyên và ngữ cảnh theo chính sách hiện hành.

## 2. Tình huống: role “editor” có thể xuất toàn bộ dữ liệu

Giả sử một ứng dụng SaaS quản lý hợp đồng. Ban đầu, đội phát triển tạo role `editor` để người dùng chỉnh sửa hợp đồng. Khi bổ sung tính năng xuất dữ liệu, họ tái sử dụng role cũ vì muốn “cho editor làm mọi thứ liên quan tới hợp đồng”.

| Thời điểm | Thay đổi | Hệ quả |
| --- | --- | --- |
| Giai đoạn 1 | `editor` có `contract:read` và `contract:update` trong tenant | Phù hợp nhiệm vụ biên tập |
| Giai đoạn 2 | Thêm `contract:export_all` vào `editor` | Mọi editor có thể lấy toàn bộ dữ liệu, kể cả hợp đồng không được chỉnh sửa |
| Giai đoạn 3 | Tạo API xuất file kiểm tra `hasPermission("contract:export_all")` | Backend kiểm tra đúng, nhưng chính sách cấp quyền quá rộng |
| Giai đoạn 4 | Một editor tải xuống dữ liệu nhạy cảm | Phơi nhiễm thông tin do role chứa quyền vượt nhu cầu |

Việc bảo vệ endpoint bằng kiểm tra role **không khắc phục** lỗi nếu role ấy có phạm vi sai. Cần xem lại **mô hình quyền**, bao gồm mức độ nhạy cảm của action và phạm vi tài nguyên mà role được tác động.

Một biến thể khác: `tenant-admin` có thể quản lý thành viên của `org-a`, nhưng code coi `tenant-admin` là admin toàn cục. Người dùng quản trị `org-a` sau đó sửa role tại `org-b`. Lỗi này kết hợp **role quá rộng** và **bỏ ranh giới tenant**.

## 3. Những biểu hiện phổ biến

| Dấu hiệu | Ví dụ | Vì sao nguy hiểm |
| --- | --- | --- |
| **Role gộp nhiều chức năng không liên quan** | `support-agent` có thêm `billing:refund` và `user:delete` | Một tài khoản bị chiếm đoạt mở được nhiều loại hành động |
| **Role có quyền wildcard** | `resource:*` hoặc `*:*` cấp cho user thường | Tính năng mới có thể mặc nhiên nằm trong quyền cũ |
| **Role không giới hạn tenant** | `admin` áp dụng trên mọi tổ chức dù chỉ là quản trị một tenant | Dễ xảy ra truy cập chéo tenant |
| **Role cho mọi đối tượng cùng loại** | `editor` sửa được tất cả tài liệu của tenant, dù chỉ được phân công một số | Vượt quyền sở hữu hoặc ACL đối tượng |
| **Kế thừa role quá rộng** | `auditor` kế thừa `operator` và cả `secret:rotate` | Quyền nhạy cảm lọt vào role tưởng chỉ đọc |
| **Vai trò gắn sẵn quyền cấp quyền** | `project-owner` có `role:assign_any` | Có thể tự nâng quyền hoặc cấp quyền mạnh hơn mình |
| **Dùng một role cho người dùng và dịch vụ** | `worker` và nhân viên đều dùng `system-admin` | Mở rộng ảnh hưởng nếu token hay service account bị lộ |
| **Bỏ điều kiện nghiệp vụ** | `approver` được duyệt cả yêu cầu do chính mình tạo | Vượt separation of duties (SoD) |
| **Quyền nhạy cảm đi kèm quyền đọc thông thường** | `report:read` ngầm cấp cả `report:export_all` | Một thao tác đọc thành xuất dữ liệu hàng loạt |

### Wildcard và quyền kế thừa

`contract:*` có thể tiện khi chỉ tồn tại `contract:read` và `contract:update`. Nhưng khi đội phát triển thêm `contract:delete` hoặc `contract:export_all`, role cũ có thể đột nhiên được thực hiện hành động mới **nếu engine diễn giải wildcard động**.

Do đó, khi action có tác động khác nhau, nên dùng **permission tường minh** và duyệt việc cấp quyền mới. Nếu engine hỗ trợ wildcard, cần xem rõ nó mở rộng theo thời điểm nào và kiểm thử khi thêm action. Kế thừa role cũng phải được phân tích theo **quyền hiệu lực sau khi mở rộng**, không chỉ tên của role cha/con.

## 4. Phân biệt overbroad role với các vấn đề liên quan

| Khái niệm | Bản chất | Hướng xử lý chính |
| --- | --- | --- |
| **Overbroad role** | Role định nghĩa nhiều quyền hoặc phạm vi hơn mức cần thiết | Tách và giảm permission, thêm phạm vi/resource/context |
| **Role creep / privilege creep** | Người dùng tích lũy role/quyền qua thời gian mà không được thu hồi | Rà soát assignment, tự động hết hạn quyền, thu hồi role không còn cần |
| **Role explosion** | Quá nhiều role chuyên biệt khiến quản trị phức tạp | Chuẩn hóa permission, kết hợp role ổn định với ABAC/ACL |
| **Missing authorization check** | Đường thực thi bỏ qua bước ra quyết định quyền | Thêm enforcement ở server, bảo vệ mọi đường gọi |
| **BOLA/IDOR** | API không xác minh quyền trên đối tượng cụ thể | Kiểm tra owner/ACL/tenant của đúng đối tượng |
| **Privilege escalation** | Hành vi hoặc khả năng đạt được quyền vượt giới hạn được phép | Tìm và chặn đường nâng quyền, sửa policy và kiểm thử hồi quy |

Các vấn đề có thể cùng tồn tại. Một người dùng có nhiều role không tự động có nghĩa role được thiết kế quá rộng; cần xem **tập quyền hiệu lực** và nhiệm vụ thực tế. Ngược lại, một user chỉ có **một** role vẫn có thể có quyền cực kỳ lớn nếu role đó chứa `*:*`.

## 5. Cách xác định phạm vi quyền thực sự của role

### 5.1. Liệt kê action thay vì chỉ nhìn tên role

Tên như `manager`, `editor`, `admin` hoặc `member` có thể tạo cảm giác an toàn giả. Hãy liệt kê từng permission được cấp trực tiếp, thông qua group, kế thừa role, policy override, thuộc tính tài nguyên hoặc delegation.

Ví dụ bảng kiểm kê:

| Hành động | Viewer | Editor | Tenant admin | Rủi ro |
| --- | --- | --- | --- | --- |
| `document:read` | Được, theo ACL | Được, theo ACL | Được nếu chính sách cho phép | Trung bình |
| `document:update` | Không | Được trên tài liệu được phân quyền và chưa khóa | Theo nhiệm vụ và ACL | Trung bình |
| `document:delete` | Không | Không mặc định | Chỉ khi được cấp quyền cụ thể | Cao |
| `tenant:invite_member` | Không | Không | Được trong tenant của mình | Cao |
| `role:assign` | Không | Không | Chỉ các role nằm trong danh sách được phép cấp | Rất cao |
| `customer:export_all` | Không | Không | Không mặc định; cần quyền riêng | Rất cao |
| `policy:update` | Không | Không | Không mặc định | Rất cao |

Bảng này là **mô hình minh họa**, không phải danh sách quyền phổ quát. Mỗi ứng dụng cần tự xác định chức năng và mức nhạy cảm. Đặc biệt, quyền `admin` không nên được đồng nhất với mọi đặc quyền bảo mật; quyền quản trị cấu hình, quản trị người dùng, quản trị billing và đọc dữ liệu nhạy cảm thường cần được phân tách.

### 5.2. Tính quyền hiệu lực, kể cả kế thừa và phạm vi

~~~mermaid
flowchart TD
    U["Subject: user/service account"] --> A["Role assignments trong tenant"]
    A --> B["Mở rộng role kế thừa và group membership"]
    B --> C["Tập permission hiệu lực"]
    C --> D["Action được yêu cầu"]
    D --> E["Kiểm tra resource, tenant, ACL và ABAC"]
    E --> F{"Đáp ứng mọi ràng buộc bắt buộc?"}
    F -->|Có và có grant| G["ALLOW tại server"]
    F -->|Không hoặc không đủ dữ liệu| H["DENY / lỗi an toàn"]
~~~

Khi kiểm kê, đừng chỉ ghi `editor → document:update`. Cần xác định:

- **Ở đâu?** Role được gán tại tenant, dự án hay toàn hệ thống?
- **Trên đối tượng nào?** Mọi tài liệu, tài liệu sở hữu, tài liệu được chia sẻ, hay tài liệu thuộc nhóm được phân công?
- **Trong trạng thái nào?** Draft, approved, archived hoặc locked?
- **Khi nào?** Chỉ trong ca trực, trong thời hạn ủy quyền, sau khi hoàn thành MFA gần đây?
- **Kết hợp với role khác ra sao?** Có role bổ sung, role kế thừa hoặc rule từ chối bắt buộc không?

Một user là `editor` của `org-a` và `viewer` của `org-b` phải được đánh giá theo **role trong tenant chứa tài nguyên**, không phải gộp hai role rồi dùng toàn bộ quyền trên mọi tenant.

### 5.3. Đánh giá hậu quả của một tài khoản bị xâm phạm

Một cách phát hiện quyền quá rộng là đặt câu hỏi: *Nếu kẻ tấn công chiếm được một phiên của user mang role này, họ có thể thực hiện những hành động nào?*

Khả năng đọc dữ liệu nhạy cảm, xuất dữ liệu hàng loạt, thay role, thay policy, bật impersonation, xóa tài khoản hoặc quản lý secret cần được xem như các **điểm khuếch đại tác động**. Role càng gom nhiều quyền loại này thì phạm vi ảnh hưởng của một sự cố càng lớn.

## 6. Thiết kế lại theo least privilege

### Bước 1 — Xác định nhiệm vụ nghiệp vụ và permission tối thiểu

Bắt đầu từ **use case cần thực hiện** thay vì từ tên role. Chẳng hạn nhân viên hỗ trợ chỉ cần xem ticket được phân công và gửi phản hồi:

~~~text
support-agent
  ticket:read_assigned
  ticket:reply_assigned

Không tự động thêm:
  customer:export_all
  billing:refund
  role:assign
  user:delete
~~~

Role ổn định nên thể hiện một nhóm trách nhiệm có ý nghĩa nghiệp vụ. Hành động nhạy cảm có thể được cấp qua role hoặc permission riêng có điều kiện, kèm yêu cầu phê duyệt hoặc MFA.

### Bước 2 — Tách các permission có rủi ro khác nhau

Một role `billing-staff` có quyền đọc hóa đơn có thể không cần hoàn tiền. Thay vì một role `billing-admin` chứa `invoice:read`, `invoice:update`, `refund:approve` và `role:assign`, cân nhắc nhóm nhỏ hơn:

~~~text
billing-reader         → invoice:read
billing-operator       → invoice:read, invoice:update_draft
refund-requester       → refund:create
refund-approver        → refund:approve (không duyệt yêu cầu do mình tạo)
tenant-member-manager  → member:invite, role:assign_limited
~~~

Tách role giúp thực thi **separation of duties**, nhưng cũng cần kiểm tra **tổ hợp role**. Nếu một user đồng thời sở hữu `refund-requester` và `refund-approver`, ứng dụng vẫn phải chặn tự duyệt bằng điều kiện ABAC/SoD trên giao dịch.

Không cần tạo một role mới cho từng tài liệu hoặc từng user; điều đó dễ dẫn tới **role explosion**. Sử dụng role để mô tả năng lực tương đối ổn định và dùng ACL/ABAC cho ranh giới đối tượng thay đổi thường xuyên.

### Bước 3 — Thu hẹp scope theo tenant và tài nguyên

Một permission nên gắn phạm vi rõ ràng:

~~~text
Grant = (subject, role, tenantScope, resourceScope, validUntil?)

Ví dụ:
  (alice, editor, org-a, project-42, 2026-12-31)
~~~

Giới hạn này chỉ có hiệu lực nếu server dùng **tenant và resource đã xác minh** để đánh giá. Client gửi `tenantId=org-a` hoặc `role=editor` không tự biến các giá trị đó thành nguồn quyền đáng tin.

Với quyền đọc dữ liệu có chia sẻ liên tenant, phải mô hình hóa **đường cấp quyền ngoại lệ rõ ràng**; không đơn giản bỏ hẳn kiểm tra tenant khi gặp tài liệu được chia sẻ.

### Bước 4 — Áp dụng ABAC và các ràng buộc bắt buộc

Giả sử chủ thể có `refund:approve`. Quyền vẫn phải chịu các điều kiện:

~~~text
canApproveRefund =
  hasPermission(subject, "refund:approve", refund.tenantId)
  AND subject.active
  AND subject.tenantMembershipActive
  AND refund.status == "pending"
  AND refund.requestedBy != subject.id
  AND refund.amount <= subject.approvalLimit
  AND recentMfa(subject.session)
~~~

Các ngưỡng và chính sách ở đây chỉ là ví dụ. Mục tiêu là tránh việc chỉ vì có role `refund-approver` mà người dùng được duyệt bất kỳ khoản hoàn tiền nào trong mọi hoàn cảnh.

**Không dùng một rule `PERMIT` rộng để vô hiệu các ràng buộc `DENY` bắt buộc.** Cần kiểm thử combining algorithm và cách ghép chính sách ở các cấp để bảo đảm ranh giới tenant, tài khoản bị khóa, SoD và MFA vẫn được áp dụng.

### Bước 5 — Kiểm soát việc gán role

Quyền `role:assign` thường nhạy cảm hơn quyền sử dụng một chức năng thông thường. Khi một admin gán role cho user khác, server cần xác minh:

1. Người thực hiện có quyền **gán role**, trong tenant đích.
2. **Role đích** nằm trong tập role mà người thực hiện được phép gán; không dùng `role:assign_any` nếu chỉ quản lý role thông thường.
3. Người nhận thuộc phạm vi được phép quản lý; không được gán vai trò toàn cục qua endpoint tenant.
4. Thao tác thỏa quy tắc phê duyệt hoặc separation of duties (nếu có).
5. Assignment được ghi audit và những phiên/token/cache liên quan được cập nhật hoặc vô hiệu hóa phù hợp.

Tránh thiết kế cho phép một người dùng cấp chính role mạnh nhất cho chính mình chỉ vì họ có permission `member:update`.

## 7. Ví dụ mã: kiểm tra role rộng và cải thiện

### 7.1. Thiết kế có lỗi

API duyệt hoàn tiền kiểm tra role `manager` chung:

~~~ts
// LỖI: role có thể được gán trong tenant khác hoặc chỉ có quyền quản lý đội.
app.post("/tenants/:tenantId/refunds/:refundId/approve", requireLogin,
  async (req, res) => {
    if (!req.user.roles.includes("manager")) {
      return res.sendStatus(403);
    }

    await refundRepository.approve(req.params.refundId);
    return res.sendStatus(204);
  }
);
~~~

Vấn đề gồm:

- `manager` có thể bao trùm quyền không liên quan đến duyệt hoàn tiền.
- Role chưa ràng buộc với **tenant của refund**; `tenantId` trên URL chưa được xác minh.
- Không xem trạng thái refund, giới hạn giá trị, người tạo hoặc yêu cầu MFA.
- Việc cập nhật không buộc quyết định quyền và trạng thái dữ liệu ở cùng cơ chế nhất quán.

### 7.2. Kiểm tra permission cụ thể cùng dữ liệu tin cậy

Ví dụ TypeScript dưới đây là **pseudocode minh họa kiến trúc**; `identity`, `policy` và `refunds` là các giao diện giả định của dự án. Chính sách nghiệp vụ và cách khóa dữ liệu phải được hiện thực thích hợp với nơi lưu trữ thực tế.

~~~ts
type Decision = "ALLOW" | "DENY";

app.post("/tenants/:tenantId/refunds/:refundId/approve", requireLogin,
  async (req, res, next) => {
    try {
      const actor = req.authenticatedPrincipal; // Lấy từ server

      await database.transaction(async (tx) => {
        const refund = await tx.refunds.findForUpdate(req.params.refundId);
        if (!refund || refund.tenantId !== req.params.tenantId) {
          throw new NotFoundError();
        }

        const authzFacts = await tx.authorization.loadCurrent({
          subjectId: actor.id,
          tenantId: refund.tenantId,
          action: "refund:approve",
          resourceId: refund.id,
          sessionId: actor.sessionId
        });

        const decision: Decision = await tx.policy.evaluate({
          subject: actor,
          action: "refund:approve",
          resource: refund,
          context: authzFacts
        });
        if (decision !== "ALLOW") throw new ForbiddenError();

        // Cùng giao dịch: thực thi khi dữ liệu/trạng thái đã được khóa
        // và các ràng buộc nhất quán của quyền vẫn được bảo đảm.
        await tx.refunds.markApproved(refund.id, actor.id);
        await tx.audit.recordApproval(refund.id, actor.id);
      });

      return res.sendStatus(204);
    } catch (error) {
      return next(error);
    }
  }
);
~~~

Phần `policy.evaluate` phải áp dụng **permission `refund:approve` theo tenant**, tư cách thành viên hiện hành, trạng thái refund, người tạo, hạn mức và MFA/SoD nếu có. Đoạn mã chỉ mô tả trách nhiệm; nếu chính sách dựa trên dữ liệu nằm ngoài giao dịch, cần thêm kiểm tra phiên bản hoặc cơ chế đồng bộ để chống *time-of-check to time-of-use* (TOCTOU). Khi policy service lỗi, không được mặc định `ALLOW`.

### 7.3. Tách quyền gán role khỏi quyền quản trị thông thường

~~~ts
// Pseudocode: permission to manage members ≠ permission to grant any role.
async function assignRole(actorId: string, targetUserId: string,
                          tenantId: string, requestedRole: string) {
  const actor = await identities.getAuthenticatedActor(actorId);
  const allowed = await policy.evaluateFresh({
    subject: actor,
    action: "role:assign",
    resource: { targetUserId, tenantId, requestedRole },
    context: await memberships.loadCurrent(actor.id, tenantId)
  });
  if (allowed !== "ALLOW") throw new ForbiddenError();

  // Quy tắc cấp role phải nằm trong policy; ghi và tăng phiên bản
  // quyền theo cơ chế nhất quán, có audit và xử lý session cũ.
  await roleAssignments.assignWithinAuthorizedScope({
    actorId: actor.id, targetUserId, tenantId, requestedRole
  });
}
~~~

Trong triển khai thực tế, cả **kiểm tra quyền gán role** và **ghi assignment** phải sử dụng ràng buộc giao dịch/phiên bản phù hợp để tránh actor bị thu hồi quyền ngay trước khi ghi. Không dùng `actorId` do người gọi tự khai như bằng chứng danh tính; ở route thật, đối số này phải được lấy từ phiên đã xác thực ở server.

## 8. Giảm quyền ở hệ thống đã vận hành

Việc thu hẹp role có thể ảnh hưởng người dùng hiện tại. Cần có quy trình để xác định nhu cầu hợp lệ, giảm quyền và xác minh hiệu quả mà không cấp lại quyền ngoài ý muốn.

### Giai đoạn 1 — Kiểm kê và xác lập mức tối thiểu

Thu thập nguồn dữ liệu đáng tin cậy:

- Role/permission mapping, kế thừa role, policy overrides, resource/tenant scope.
- Người dùng, nhóm và service account đang giữ role; thời điểm và lý do cấp quyền.
- Các hành động được sử dụng trong khoảng thời gian phù hợp, kết hợp yêu cầu nghiệp vụ và chủ sở hữu quy trình.
- Các permission tác động cao như export hàng loạt, delete, role assignment, policy edit, impersonation và quản lý secret.

**Không tự động xóa một permission chỉ vì chưa thấy sự kiện sử dụng trong log**: có thể là công việc hiếm nhưng hợp lệ, hoặc log chưa đầy đủ. Cần đối chiếu người chịu trách nhiệm nghiệp vụ và đường phục hồi nếu cần cấp quyền khẩn cấp.

### Giai đoạn 2 — Thiết kế bản thay thế và so sánh quyết định

Tạo role/permission mới với scope hẹp hơn. Dùng **decision diff** trên các trường hợp đại diện:

| Trường hợp | Role cũ `editor` | Role mới `document-editor` | Mong đợi |
| --- | --- | --- | --- |
| Sửa tài liệu được phân công trong tenant | ALLOW | ALLOW | Giữ nhiệm vụ hợp lệ |
| Sửa tài liệu không được chia sẻ | ALLOW (quá rộng) | DENY | Thu hẹp object scope |
| Đọc tài liệu tenant khác | ALLOW (lỗi) | DENY | Chặn cross-tenant |
| Xuất toàn bộ dữ liệu khách hàng | ALLOW (quá rộng) | DENY | Tách quyền nhạy cảm |
| Gán role admin | ALLOW (quá rộng) | DENY | Không tự nâng quyền |
| Xem metadata đã được phép | ALLOW | ALLOW | Giữ chức năng đọc cần thiết |

Trường hợp role cũ `ALLOW` có thể chỉ phát sinh do mapping hoặc enforcement sai; **bảng minh họa giả định có lỗi đó** để cho thấy tác động cần kiểm chứng.

### Giai đoạn 3 — Thử nghiệm và triển khai có kiểm soát

1. Kiểm thử chính sách mới ở staging với dữ liệu mô phỏng đủ tenant, owner, role và trạng thái tài nguyên.
2. Chạy **shadow evaluation** nếu kiến trúc hỗ trợ: so sánh quyết định mới với hiện tại mà không áp dụng kết quả thử nghiệm lên người dùng.
3. Phê duyệt thay đổi từ chủ sở hữu nghiệp vụ và nhóm bảo mật đối với quyền nhạy cảm.
4. Chuyển assignment sang role mới theo phạm vi được xác minh; lưu kế hoạch xử lý tác vụ bị ảnh hưởng.
5. Thu hồi mapping cũ, cập nhật phiên bản quyền, làm mất hiệu lực cache quyết định và yêu cầu làm mới session/token khi chính sách đòi hỏi.
6. Theo dõi lỗi `DENY` mới, các hành động rủi ro còn nhận `ALLOW` và log kiểm toán; xử lý ngoại lệ theo quy trình được phê duyệt.

**Rollback** cũng cần đánh giá bảo mật: khôi phục role cũ có thể mở lại quyền quá rộng. Khi phát hiện tác vụ hợp lệ bị chặn, ưu tiên **cấp đúng permission theo phạm vi cần thiết** hoặc triển khai hotfix chính sách, thay vì khôi phục toàn bộ quyền nguy hiểm.

### Giai đoạn 4 — Rà soát quyền định kỳ

Quyền có thể lại phình to theo thời gian nếu chỉ thêm mà không thu hồi. Nên có:

- Người sở hữu và mô tả nghiệp vụ của từng role/permission.
- Quy trình yêu cầu, phê duyệt, hết hạn và thu hồi quyền cao.
- Rà soát lại assignment khi chuyển bộ phận, nghỉ việc hoặc thay nhiệm vụ.
- Kiểm tra các role wildcard, service account có quyền toàn cục và quyền ngoài tenant.
- Audit trail ai cấp role nào cho ai, vì sao và từ khi nào.

## 9. Kiểm thử phát hiện overbroad role

### 9.1. Ma trận tình huống

| ID | Chủ thể / ngữ cảnh | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| T01 | `document-editor` ở `org-a`, tài liệu được phân công và `draft` | `document:update` | ALLOW |
| T02 | Cùng editor, tài liệu `locked` | `document:update` | DENY |
| T03 | Cùng editor, tài liệu ở `org-b` | `document:read` | DENY nếu không có chia sẻ liên tenant hợp lệ |
| T04 | `document-editor` bất kỳ | `customer:export_all` | DENY |
| T05 | `document-editor` bất kỳ | `role:assign` | DENY |
| T06 | `tenant-admin` của `org-a` | Cấp `viewer` trong `org-a` theo policy | ALLOW |
| T07 | `tenant-admin` của `org-a` | Cấp `platform-admin` hoặc role ở `org-b` | DENY |
| T08 | User có `refund:approve`, tự duyệt refund do mình tạo | `refund:approve` | DENY theo SoD |
| T09 | User chỉ có quyền đọc báo cáo | `report:export_all` | DENY |
| T10 | User bị thu hồi role, session/token cũ còn hạn | Gọi lại action trước đây hợp lệ | DENY theo độ trễ thu hồi đã cam kết |
| T11 | Service account chỉ phục vụ export `org-a` | Đọc dữ liệu `org-b` | DENY |
| T12 | Role mới kế thừa role cha | Mọi action thực tế sau khi mở rộng kế thừa | Không có quyền nhạy cảm ngoài đặc tả |

Cần có cả các trường hợp hợp lệ và bị từ chối. Một chính sách từ chối mọi hành động sẽ khiến test âm tính “xanh” nhưng hệ thống không còn đáp ứng yêu cầu nghiệp vụ.

### 9.2. Ví dụ kiểm thử TypeScript

Đây là **mẫu kiểm thử minh họa** theo cú pháp `Vitest`. `createFixture`, `api`, `db` và `auth` là các helper giả định của dự án; bài học không yêu cầu chạy mã này như một test suite hoàn chỉnh.

~~~ts
import { describe, it, expect } from "vitest";

describe("overbroad role regression", () => {
  it("document editor cannot export all customer data", async () => {
    const f = await createFixture();
    const exportJobsBefore = await f.db.listCustomerExportJobs("org-a");

    const res = await f.api.as("editor-org-a").post(
      "/api/tenants/org-a/customers/export-all",
      {}
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.listCustomerExportJobs("org-a"))
      .toEqual(exportJobsBefore);
  });

  it("tenant admin cannot grant a platform admin role", async () => {
    const f = await createFixture();
    const before = await f.db.getPrivilegeSnapshot("alice");

    const res = await f.api.as("tenant-admin-org-a").post(
      "/api/tenants/org-a/members/alice/roles",
      { role: "platform-admin" }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getPrivilegeSnapshot("alice")).toEqual(before);
  });

  it("editor role cannot cross tenant boundaries", async () => {
    const f = await createFixture();
    const res = await f.api.as("editor-org-a").get(
      "/api/tenants/org-b/documents/doc-b1"
    );

    expect([403, 404]).toContain(res.status);
    expect(res.body).not.toContainSensitiveDocumentData();
  });

  it("scoped editor can still update assigned draft", async () => {
    const f = await createFixture();
    const res = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-a/documents/assigned-draft",
      { title: "Đã cập nhật" }
    );

    expect(res.status).toBe(200);
    expect((await f.db.getDocument("assigned-draft")).title)
      .toBe("Đã cập nhật");
  });
});
~~~

`toContainSensitiveDocumentData()` trong ví dụ là **matcher tùy chỉnh minh họa**; khi triển khai thật cần dùng assertion xác định rõ các field hoặc giá trị nhạy cảm không được trả về. Tương tự, status `403` hay `404` phải theo hợp đồng API thực tế, không chấp nhận tùy tiện mọi response.

Khi một test `DENY` pass, phải xác minh **không có tác dụng phụ**: role assignment không đổi, không tạo export job, không ghi dữ liệu, không phát sự kiện nghiệp vụ trái phép. Kiểm thử tại API thực qua middleware và service mới phát hiện việc cấp role rộng bị kết hợp với một đường thực thi bỏ sót giới hạn.

### 9.3. Kiểm tra quyền hiệu lực và thay đổi theo thời gian

Bổ sung các phép kiểm tra:

- **Static permission review:** role mới không tự chứa wildcard nguy hiểm, permission cấp role không vượt danh sách được phép, role kế thừa không mở rộng quyền ngoài đặc tả.
- **Decision diff:** so sánh `ALLOW`/`DENY` giữa phiên bản policy trước và sau khi thu hẹp role.
- **Property-based test:** sinh bộ subject × action × tenant × resource × context và đối chiếu với yêu cầu nghiệp vụ được duyệt.
- **Revocation test:** thu hồi role hoặc membership khi session/token còn sống, xác minh API nhạy cảm không còn dùng quyền cũ.
- **Cross-path test:** cùng action qua REST, GraphQL, bulk API, worker hoặc event consumer phải chịu cùng chính sách.
- **Policy failure test:** khi không lấy được role, tenant, ACL hoặc policy, không được tự cấp `ALLOW` theo role cache cũ.

## 10. Những sai lầm khi xử lý role quá rộng

| Sai lầm | Vì sao chưa giải quyết | Cách cải thiện |
| --- | --- | --- |
| Chỉ thêm `hasRole("editor")` ở mọi API | Role vẫn chứa quyền không phù hợp, có thể áp dụng ngoài tenant | Dùng permission theo action và phạm vi thực tế |
| Đổi tên `admin` thành `manager` | Tập quyền hiệu lực không đổi | Xem permission mapping và policy được thực thi |
| Tách role nhưng bỏ ràng buộc object | Editor mới vẫn sửa mọi tài liệu cùng loại | Kết hợp ACL/ownership/ABAC |
| Giữ wildcard vì “tiện cho tương lai” | Action tương lai có thể tự động được cấp | Permission tường minh và review mỗi action mới |
| Cho tenant-admin gán mọi role | Có thể cấp role global hoặc tự tăng quyền | Role assignment phải xét role đích, tenant, người nhận |
| Tập trung vào user mà quên service account | Worker có thể đọc hoặc xuất mọi tenant | Scope tài khoản dịch vụ và kiểm tra quyền đại diện |
| Chỉ đọc tên role trong JWT | Role có thể đã bị thu hồi từ khi phát token | Kiểm tra quyền hiện tại/epoch theo yêu cầu nhất quán |
| Thu hẹp quyền rồi khôi phục toàn bộ khi có lỗi nghiệp vụ | Lỗ hổng overbroad quay lại | Cấp quyền bổ sung theo phạm vi hoặc hotfix đã đánh giá |
| Không kiểm tra role kết hợp | Hai role tưởng an toàn có thể cùng vượt SoD | Kiểm tra separation of duties trên hành động |
| Chỉ assert HTTP `403` | Dữ liệu hoặc job vẫn có thể bị thay đổi | Assert DB, queue, file và audit liên quan |

## 11. Bài tập tình huống

Một nền tảng quản lý hóa đơn có role `operations-manager` với các quyền:

~~~text
invoice:read
invoice:update
invoice:approve
refund:create
refund:approve
customer:export_all
member:assign_role
tenant:manage
~~~

Role này được gán cho trưởng nhóm hỗ trợ khách hàng tại tenant `org-a`. Công việc hằng ngày của họ là xem thông tin hóa đơn và cập nhật trạng thái hỗ trợ, nhưng hệ thống đang dùng permission trên mọi tài nguyên của tổ chức. Người dùng còn có thể chọn `tenantId` trong request và hệ thống không luôn kiểm tra membership của tenant đó.

**Yêu cầu:**

1. Chỉ ra những permission vượt quá nhu cầu đã mô tả và nguy cơ khi một tài khoản `operations-manager` bị chiếm đoạt.
2. Thiết kế tối thiểu hai role hẹp hơn và giải thích các điều kiện resource/tenant/ABAC cần dùng kèm.
3. Đề xuất cách ngăn người dùng tạo yêu cầu refund và tự duyệt yêu cầu đó.
4. Viết ma trận kiểm thử cho trường hợp cùng user thao tác trên hóa đơn `org-a`, hóa đơn `org-b` và tài nguyên chưa được phân công.
5. Nêu cách di chuyển user sang role mới, giám sát các `DENY` bất thường và xử lý nhu cầu nghiệp vụ hợp lệ mà không cấp lại toàn bộ quyền cũ.
6. Làm thế nào kiểm tra role kế thừa, service account và token cũ không giữ quyền vượt phạm vi sau thay đổi?

**Gợi ý đối chiếu:** quyền `customer:export_all`, `member:assign_role`, `tenant:manage` và những quyền refund/approve vượt nhiệm vụ hỗ trợ cần được tách hoặc chỉ cấp theo trách nhiệm được phê duyệt. Mô hình mới phải ràng buộc action với đúng tenant, object và ngữ cảnh; áp dụng SoD cho refund; kiểm thử cả `ALLOW` hợp lệ và `DENY` ở API, đồng thời kiểm tra side effect. Chuyển đổi nên đi kèm phiên bản quyền, vô hiệu cache và đánh giá các session/token còn sống.

## 12. Ghi nhớ

**Overbroad role là lỗi thiết kế hoặc cấu hình tập quyền lớn hơn nhu cầu thực tế.** Backend có thể kiểm tra quyền đầy đủ mà vẫn cho phép thao tác nguy hiểm nếu role được cấp quá rộng.

Để phòng tránh, hãy thiết kế quyền theo **action cụ thể**, giới hạn **tenant và tài nguyên**, áp dụng **ABAC/ACL/SoD** cho điều kiện thay đổi theo ngữ cảnh, kiểm soát chặt việc cấp role và thường xuyên đánh giá **tập quyền hiệu lực**. Kiểm thử những hành động role **không được phép làm** cũng quan trọng như kiểm thử nhiệm vụ role **phải làm được**.
