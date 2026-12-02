# Action cần kiểm soát

Một người dùng đã đăng nhập vào hệ thống quản lý dự án có thể được phép **xem** dự án nhưng không được **sửa**, **lưu trữ**, **xuất dữ liệu** hoặc **mời thành viên**. Để thực thi khác biệt đó, hệ thống phải nhận diện chính xác *action* (hành động) mà người dùng đang yêu cầu và quyết định có cấp quyền cho hành động ấy hay không.

Đây là nền tảng của **authorization (phân quyền)**: sau khi biết ai đang gửi yêu cầu, hệ thống kiểm tra người đó **được phép làm gì, trên tài nguyên nào, trong điều kiện nào**. Authentication (xác thực) chỉ trả lời “người này là ai?”; tài khoản đăng nhập hợp lệ không tự động có quyền thực hiện mọi action.

## 1. Action nằm ở đâu trong quyết định cấp quyền?

Một quyết định phân quyền thường gồm bốn thành phần:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** (chủ thể) | Ai thực hiện? | Người dùng Lan, thành viên của tenant A với vai trò editor |
| **Action** (hành động) | Muốn làm gì? | `project.update` |
| **Resource** (tài nguyên) | Làm trên đối tượng nào? | Dự án P-17 thuộc tenant A |
| **Context** (ngữ cảnh) | Điều kiện nào đang áp dụng? | Dự án còn hoạt động; thành viên chưa bị thu hồi quyền |

Có thể biểu diễn một yêu cầu cấp quyền bằng:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

**Action không phải một nút trên giao diện hay một phương thức HTTP.** Action là hoạt động có ý nghĩa đối với nghiệp vụ và cần được kiểm soát. Một action có thể được gọi từ nhiều nơi: trang web, ứng dụng di động, API, tác vụ nền hoặc tích hợp bên thứ ba.

Ví dụ, “tải danh sách khách hàng thành CSV” có thể được triển khai bằng `GET /customers/export` hoặc `POST /exports`, nhưng vẫn nên được nhận diện là `customer.export`, khác với `customer.read`. Quyền xem từng bản ghi không nhất thiết đồng nghĩa với quyền tải hàng nghìn bản ghi.

## 2. Nhận diện những action cần kiểm soát

Khi liệt kê chức năng của một hệ thống, đừng chỉ ghi “có quyền truy cập module Dự án”. Hãy hỏi: **người dùng có thể gây ra tác động cụ thể nào?**

| Nhóm | Action ví dụ | Vì sao cần kiểm soát riêng? |
| --- | --- | --- |
| Truy cập | `project.read`, `project.list` | Tránh xem hoặc liệt kê tài nguyên không thuộc phạm vi được phép |
| Chỉnh sửa | `project.create`, `project.update` | Thay đổi dữ liệu, có thể ảnh hưởng nhiều người |
| Hủy hoặc lưu trữ | `project.delete`, `project.archive` | Hậu quả lớn, khó khôi phục hoặc tác động đến quy trình |
| Chuyển trạng thái | `invoice.approve`, `order.refund` | Cần quyền nghiệp vụ đặc thù, không thể suy ra từ quyền sửa chung |
| Trích xuất | `report.export`, `customer.download` | Có thể đưa dữ liệu nhạy cảm ra ngoài hệ thống |
| Quản trị thành viên | `member.invite`, `member.remove`, `member.role.change` | Thay đổi những ai có thể truy cập dữ liệu trong tương lai |
| Điều hành hệ thống | `policy.update`, `audit_log.read` | Ảnh hưởng chính sách quyền và thông tin kiểm toán |
| Hành động gián tiếp | `report.schedule`, `webhook.configure` | Có thể tạo một tác vụ sẽ đọc hoặc gửi dữ liệu về sau |

Ba câu hỏi giúp xác định độ chi tiết cần thiết của action:

1. **Tác động**: chỉ đọc dữ liệu, thay đổi dữ liệu, chuyển trạng thái hay thực hiện nghiệp vụ đặc biệt?
2. **Độ nhạy cảm**: rủi ro và hậu quả có khác đáng kể so với những thao tác còn lại không?
3. **Đối tượng và phạm vi**: action áp dụng trên một bản ghi, tập kết quả, toàn bộ tenant hay cấu hình hệ thống?

Đừng mặc định rằng CRUD (`create`, `read`, `update`, `delete`) là đủ. Trong nghiệp vụ thanh toán, `invoice.approve` có thể cần quyền riêng dù về kỹ thuật thao tác này chỉ cập nhật một cột `status`. Tương tự, thay `member.role` thành `owner` phải được kiểm soát riêng với thay tên hiển thị của thành viên.

### Đặt tên action theo nghiệp vụ

Một cách tổ chức dễ mở rộng là `<resource>.<verb>`:

```text
project.read
project.update
project.archive
project.export
member.invite
member.role.change
invoice.approve
audit_log.read
```

Tên action cần **ổn định, rõ nghĩa và độc lập với URL**. `project.archive` vẫn có cùng ý nghĩa nếu API đổi từ `POST /projects/:id/archive` sang GraphQL mutation `archiveProject`.

Cần cân bằng độ chi tiết:

- Quá rộng: `project.manage` cấp chung cả sửa, xóa và xuất dữ liệu cho một người chỉ cần quyền đổi tên dự án.
- Quá vụn: tạo quyền riêng cho từng trường hiển thị không nhạy cảm khiến chính sách khó hiểu và khó kiểm thử.
- Hợp lý: tách khi **hậu quả, người được phép, hoặc điều kiện cấp quyền** khác nhau, chẳng hạn `project.update` và `project.archive`.

Một action có thể có **scope** (phạm vi) đi kèm. Chẳng hạn `project.read` trên P-17 không đương nhiên cho phép đọc P-18. Đừng đặt tên `project.read.all` rồi bỏ qua phạm vi đối tượng; nếu có quyền xem toàn tenant, chính sách vẫn cần xác định tenant và điều kiện cụ thể.

## 3. Chuyển yêu cầu kỹ thuật thành action nghiệp vụ

Một endpoint có thể chứa nhiều hành vi khác nhau, và cùng một action có thể xuất hiện ở nhiều endpoint.

| Giao diện/API | Action cần kiểm tra | Điểm dễ nhầm |
| --- | --- | --- |
| `GET /projects/P-17` | `project.read` trên P-17 | Đăng nhập rồi vẫn phải kiểm tra quyền trên **P-17** |
| `GET /projects` | `project.list` và giới hạn kết quả theo quyền | Không trả hết danh sách rồi mới ẩn ở trình duyệt |
| `PATCH /projects/P-17` để đổi tiêu đề | `project.update` trên P-17 | Kiểm tra quyền đối tượng và trạng thái |
| `POST /projects/P-17/archive` | `project.archive` trên P-17 | Quyền sửa thông thường chưa đủ |
| `GET /projects/P-17/export` | `project.export` trên P-17 | HTTP GET không đồng nghĩa hành vi “chỉ xem” |
| `PATCH /members/M-4` để đổi vai trò | `member.role.change` trên thành viên M-4 trong tenant tương ứng | Không được dùng chung quyền “sửa hồ sơ” |
| `POST /projects/bulk-archive` | `project.archive` cho **từng** dự án được gửi lên | Quyền trên một phần tử không cấp quyền cho cả lô |
| `POST /reports/schedules` | `report.schedule` và quyền dữ liệu mà lịch sẽ sử dụng | Tác vụ chạy muộn vẫn có thể làm lộ dữ liệu |

Đặc biệt chú ý các API cho phép cập nhật nhiều trường. Nếu `PATCH /members/M-4` nhận cả `displayName` lẫn `role`, server phải phân biệt thay tên với thay vai trò. Không được cho phép gán `role: "owner"` chỉ vì người dùng có quyền `member.update`, hoặc vì giao diện không hiển thị ô sửa role. Đây là một biến thể của lỗi **mass assignment** và cấp quyền quá rộng.

Đối với action gián tiếp như tạo báo cáo theo lịch, nên định nghĩa rõ **ai là chủ thể thực thi khi tác vụ chạy**, quyền được chốt lúc tạo hay được đánh giá lại lúc chạy, và phạm vi dữ liệu nào được phép truy xuất. Một tác vụ nền không nên mặc nhiên được dùng đặc quyền hệ thống để vượt qua các giới hạn đã áp dụng cho yêu cầu ban đầu.

## 4. Kết hợp action với vai trò, thuộc tính và phạm vi đối tượng

Xét dịch vụ quản lý dự án nhiều tenant. Tenant A có ba loại thành viên:

- **viewer**: xem dự án;
- **editor**: xem và cập nhật dự án đang hoạt động;
- **owner**: các quyền trên, cộng quyền xuất và lưu trữ dự án mình sở hữu.

Ma trận quyền cơ sở theo vai trò (**RBAC**) có thể là:

| Action | viewer | editor | owner |
| --- | :---: | :---: | :---: |
| `project.read` | ✓ | ✓ | ✓ |
| `project.update` | — | ✓ | ✓ |
| `project.archive` | — | — | ✓ |
| `project.export` | — | — | ✓ |

Ma trận này **chưa phải quyết định cuối cùng**. Các quy tắc bổ sung (**ABAC** và quyền cấp đối tượng) áp dụng:

1. Chủ thể phải là thành viên hợp lệ của tenant chứa dự án; vai trò phải được lấy từ tư cách thành viên **trong tenant đó**.
2. `project.update` và `project.archive` chỉ áp dụng khi dự án ở trạng thái `active`.
3. `project.archive` yêu cầu `project.ownerId === subject.id`.
4. Mặc định **DENY** nếu không khớp action được định nghĩa hoặc không đáp ứng bất kỳ điều kiện nào.

Ví dụ với P-17 đang `active`, thuộc tenant A và do Minh sở hữu:

| Chủ thể | Action trên P-17 | Kết quả | Lý do |
| --- | --- | --- | --- |
| Lan, editor của A | `project.read` | ALLOW | Có quyền theo vai trò và đúng tenant |
| Lan, editor của A | `project.update` | ALLOW | Có quyền cập nhật; dự án còn active |
| Lan, editor của A | `project.archive` | DENY | Editor không có quyền lưu trữ |
| Minh, owner của A | `project.archive` | ALLOW | Có quyền, sở hữu P-17, dự án active |
| Minh, owner của A | `project.archive` khi P-17 đã archived | DENY | Trạng thái không còn hợp lệ |
| Người có role owner ở tenant B | `project.read` | DENY | Không có quyền trên tài nguyên tenant A |

Đây là lý do **action không đủ để quyết định quyền**. `project.archive` được cho phép về mặt RBAC vẫn có thể bị từ chối vì tenant, chủ sở hữu hoặc trạng thái của đối tượng. Ngược lại, biết rằng hai người có cùng tên vai trò “owner” chưa đủ để kết luận họ có quyền như nhau trên mọi tenant.

### Ví dụ hàm quyết định quyền

Đoạn TypeScript sau minh họa quy tắc; `subject.role` phải được backend nạp từ quan hệ thành viên đã xác minh trong tenant, không lấy trực tiếp từ JSON hay tham số do client gửi:

```ts
type Role = "viewer" | "editor" | "owner";
type Action =
  | "project.read"
  | "project.update"
  | "project.archive"
  | "project.export";

type Subject = { id: string; tenantId: string; role: Role };
type Project = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
};

const grants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["project.read"]),
  editor: new Set(["project.read", "project.update"]),
  owner: new Set([
    "project.read",
    "project.update",
    "project.archive",
    "project.export",
  ]),
};

function can(subject: Subject, action: Action, project: Project): boolean {
  if (subject.tenantId !== project.tenantId) return false;
  if (!grants[subject.role].has(action)) return false;

  if (
    (action === "project.update" || action === "project.archive") &&
    project.state !== "active"
  ) {
    return false;
  }

  if (action === "project.archive" && project.ownerId !== subject.id) {
    return false;
  }

  return true;
}
```

Ở ví dụ này, `can` là phần **quyết định** (policy decision). Ứng dụng còn cần một **điểm thực thi** (policy enforcement) gọi hàm đó trước hành động được bảo vệ. Trong hệ thống lớn, chính sách có thể nằm trong một dịch vụ riêng, nhưng ý nghĩa của action và kết quả ALLOW/DENY phải thống nhất giữa các lối vào.

Đây là mô hình minh họa, chưa bao gồm trạng thái tài khoản, phiên hết hạn, vai trò tùy chỉnh, chính sách chia sẻ hay thu hồi quyền trong khi yêu cầu đang chạy.

## 5. Bắt buộc thực thi action ở server

Ẩn nút “Lưu trữ” khỏi tài khoản editor là hữu ích cho trải nghiệm, nhưng editor vẫn có thể gọi API trực tiếp. Vì vậy **server phải kiểm tra authorization trên mọi đường thực hiện action**, kể cả khi client đã kiểm tra trước.

Luồng tiêu biểu:

```mermaid
flowchart TD
    A["Yêu cầu cập nhật dự án P-17"] --> B["Xác thực người gọi"]
    B --> C["Nạp membership từ server"]
    C --> D["Nạp P-17 trong tenant hợp lệ"]
    D --> E{"Có quyền project.update trên P-17?"}
    E -- "Không" --> F["Từ chối"]
    E -- "Có" --> G["Kiểm tra dữ liệu và bất biến nghiệp vụ"]
    G --> H["Cập nhật với ràng buộc tenant và trạng thái"]
    H --> I["Trả kết quả / ghi sự kiện kiểm toán"]
```

Pseudocode dưới đây nhấn mạnh việc kiểm tra action sau khi đã nạp tài nguyên thực tế:

```ts
async function updateProject(request) {
  const user = await authenticate(request); // Không hợp lệ: 401

  // tenantId trong URL chỉ là lựa chọn; membership phải xác minh ở server.
  const membership = await loadVerifiedMembership(user.id, request.params.tenantId);
  if (!membership) return forbidden();

  const project = await db.projects.findOne({
    id: request.params.projectId,
    tenantId: membership.tenantId,
  });
  if (!project) return notFound();

  const subject = {
    id: user.id,
    tenantId: membership.tenantId,
    role: membership.role,
  };
  if (!can(subject, "project.update", project)) return forbidden();

  const title = validateProjectTitle(request.body.title);
  // Điều kiện ở lệnh ghi giúp tránh cập nhật nếu trạng thái thay đổi
  // sau lúc kiểm tra quyền.
  const result = await db.projects.updateOne(
    { id: project.id, tenantId: membership.tenantId, state: "active" },
    { $set: { title } }
  );
  if (result.matchedCount !== 1) return conflict();
  return ok();
}
```

Đối với các quyền phụ thuộc vào thuộc tính dễ thay đổi như chủ sở hữu, vai trò thành viên hoặc trạng thái phê duyệt, cần bảo đảm thuộc tính lúc ghi vẫn phù hợp với quyết định cấp quyền (ví dụ dùng giao dịch, khóa hoặc câu lệnh cập nhật có điều kiện). Chỉ kiểm tra một lần rồi ghi dựa trên dữ liệu đã cũ có thể tạo lỗi *time-of-check/time-of-use*.

**Các nơi phải thống nhất cùng ý nghĩa action:**

| Lối vào | Kiểm soát cần có |
| --- | --- |
| REST / GraphQL / RPC | Mọi operation nhạy cảm ánh xạ tới action; mỗi đối tượng được truy xuất đều phải kiểm tra |
| Truy vấn danh sách, tìm kiếm | Chỉ lấy các bản ghi trong phạm vi được quyền; phân trang và số lượng kết quả cũng không làm lộ tenant khác |
| Thao tác hàng loạt | Kiểm tra từng đối tượng, quy định rõ xử lý toàn bộ hay thành công từng phần |
| WebSocket, upload, download, export | Không bỏ qua action do đường truyền khác HTTP CRUD thông thường |
| Queue, cron, worker, webhook | Kiểm tra danh tính/ủy quyền của tác vụ và giới hạn quyền ở thời điểm phù hợp |
| Trang quản trị và công cụ nội bộ | Quyền quản trị cũng là quyền được cấp có giới hạn và có dấu vết |

Đối với tài nguyên không tồn tại hoặc người gọi không được biết rằng nó tồn tại, ứng dụng có thể trả `404` để tránh tiết lộ sự tồn tại; với người đã xác thực nhưng thiếu quyền, `403` thường phù hợp. Hãy sử dụng quy ước nhất quán và tránh trả thông tin nhạy cảm trong thông báo lỗi. Việc chọn `403` hay `404` không thay thế kiểm tra quyền thực tế.

## 6. Những lỗi phân quyền thường xuất phát từ việc nhận diện sai action

| Sai sót | Tình huống có thể bị khai thác | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra “đã đăng nhập” | Người dùng thường gọi API `/projects/P-17/archive` | Kiểm tra rõ `project.archive` trên P-17 |
| Chỉ kiểm tra role, bỏ đối tượng | Editor tenant A đổi ID sang dự án tenant B (IDOR/BOLA) | Kiểm tra tenant và tài nguyên sau khi nạp từ server |
| Gộp action quá rộng | Có quyền `member.update` rồi tự nâng thành owner | Tách `member.role.change`, giới hạn field được sửa |
| Suy action từ HTTP method | Coi `GET /reports/export` chỉ là `read` | Ánh xạ theo hậu quả nghiệp vụ |
| Chỉ bảo vệ thao tác đơn lẻ | Bulk API cập nhật được cả bản ghi không có quyền | Kiểm tra từng đối tượng hoặc lọc bằng truy vấn an toàn |
| Chỉ kiểm tra ở UI | Gửi yêu cầu qua curl hoặc SDK vẫn thành công | Server là nơi thực thi bắt buộc |
| Tin vai trò từ client | Client tự gửi `role: "admin"` | Nạp vai trò, membership và chính sách từ nguồn tin cậy |
| Bỏ qua đường chạy gián tiếp | Tạo tác vụ export rồi worker dùng quyền hệ thống để tải toàn bộ dữ liệu | Xác định và kiểm tra action, chủ thể, tenant, phạm vi của job |

Hai nguyên tắc nên được áp dụng xuyên suốt:

- **Least privilege (quyền tối thiểu):** chỉ cấp action thực sự cần cho nhiệm vụ. Một người được đọc báo cáo không mặc nhiên được xuất hàng loạt, phê duyệt hoặc chia sẻ báo cáo.
- **Deny by default (mặc định từ chối):** nếu action chưa có chính sách, thiếu thông tin tenant, không tìm thấy membership hoặc không thể đánh giá điều kiện, không tự suy ra quyền ALLOW.

Chính sách xác định *có quyền làm hay không*; kiểm tra dữ liệu đầu vào và quy tắc nghiệp vụ xác định *yêu cầu có hợp lệ không*. Cả hai đều cần thiết. Ví dụ người có quyền `invoice.approve` vẫn không thể phê duyệt hóa đơn đã bị hủy nếu quy tắc nghiệp vụ cấm thao tác ấy.

## 7. Kiểm thử và kiểm toán theo action

Với mỗi action nhạy cảm, nên kiểm thử ít nhất các chiều:

1. **Vai trò:** ai được phép, ai không; thay `viewer` bằng `editor` có đổi kết quả đúng không?
2. **Đối tượng:** cùng action nhưng đổi từ dự án P-17 sang P-18 không thuộc quyền có bị từ chối không?
3. **Tenant:** tài khoản ở A có thể đoán ID của tài nguyên B rồi đọc, sửa, xuất hoặc xóa được không?
4. **Trạng thái:** `project.update` còn hoạt động sau khi dự án đã archived không?
5. **Đường thực thi:** REST, GraphQL, export và bulk có cùng kết quả cấp quyền không?
6. **Thay đổi quyền và thời điểm:** membership bị thu hồi hoặc đối tượng đổi chủ ngay trước lúc ghi có còn thực hiện được không?

Ví dụ bộ kiểm thử hành vi cho `project.archive`:

```text
ALLOW  owner A + P-17 thuộc A + ownerId khớp + active
DENY   editor A + P-17 thuộc A + active
DENY   owner A + P-18 thuộc A nhưng người khác sở hữu
DENY   owner A + P-17 thuộc A nhưng archived
DENY   owner B + P-17 thuộc A
DENY   không có phiên đăng nhập hợp lệ
```

Trong hệ thống thật, cần bổ sung trường hợp action qua API hàng loạt, giá trị `tenantId` bị sửa, quyền vừa bị thu hồi, và yêu cầu đồng thời. Kiểm thử nên gọi **điểm vào thật của server**, ngoài kiểm thử riêng hàm `can`, để phát hiện tuyến xử lý quên gọi kiểm tra quyền.

Khi ghi **audit log**, có thể lưu các trường: `actorId`, tenant, `action`, loại và ID tài nguyên, kết quả ALLOW/DENY, thời điểm, request/correlation ID và lý do dạng mã (chẳng hạn `ROLE_DENIED`, `TENANT_MISMATCH`). Tránh ghi token, mật khẩu, hoặc dữ liệu riêng tư không cần thiết. Ghi log là phương tiện điều tra và phát hiện bất thường; nó **không** ngăn một hành động trái phép nếu thiếu cơ chế thực thi trước đó.

## 8. Bài tập tình huống

Một ứng dụng làm việc nhóm có các yêu cầu:

- Thành viên thường được xem tài liệu trong workspace của mình.
- Người biên tập được sửa nội dung tài liệu còn ở trạng thái `draft`.
- Chỉ người quản lý mới được `publish` tài liệu.
- Người quản lý được xuất dữ liệu workspace nếu chính sách tenant cho phép.
- Chỉ quản trị viên tenant mới được đổi vai trò thành viên.

**Yêu cầu:** Xác định action cần kiểm soát, tài nguyên tương ứng và ít nhất một điều kiện ngoài role.

| Chức năng | Action gợi ý | Resource | Điều kiện cần xét |
| --- | --- | --- | --- |
| Xem tài liệu | `document.read` | Tài liệu | Cùng workspace/tenant và có quyền trên đối tượng |
| Sửa bản nháp | `document.update` | Tài liệu | Có quyền editor, `status = draft` |
| Xuất bản | `document.publish` | Tài liệu | Có quyền quản lý, thỏa chuyển trạng thái hợp lệ |
| Xuất dữ liệu | `workspace.export` | Workspace hoặc tập dữ liệu trong đó | Được cấp quyền xuất, đúng tenant, đúng phạm vi dữ liệu |
| Đổi vai trò | `member.role.change` | Membership của thành viên | Có quyền quản trị tenant; không tự vượt giới hạn phân quyền |

Giả sử quản lý ở tenant A gửi `POST /documents/D-9/publish` trong khi D-9 thuộc tenant B. Kết quả phải là **DENY**, dù vai trò “quản lý” bình thường được phép publish. Sau đó, nếu D-9 thuộc A nhưng đã ở trạng thái `archived`, yêu cầu cũng phải bị từ chối nếu quy trình không cho phép xuất bản từ trạng thái đó.

## Ghi nhớ

Khi thiết kế một chức năng mới, hãy mô tả action theo **tác động nghiệp vụ**, chỉ rõ **resource** và **phạm vi đối tượng**, xác định ai được làm (**RBAC**) cùng các điều kiện bổ sung (**ABAC**, tenant, trạng thái, quyền sở hữu), rồi bảo đảm **server thực thi quyết định ở mọi đường gọi**. Cách làm này giúp ngăn nhầm lẫn giữa đăng nhập và được cấp quyền, đồng thời giảm các lỗ hổng truy cập vượt quyền theo đối tượng hoặc tenant.
