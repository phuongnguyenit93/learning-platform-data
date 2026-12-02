# Deny trong mô hình phân quyền

Một nhân viên đã đăng nhập và có vai trò `editor` cố chỉnh sửa tài liệu thuộc một tenant khác. Vai trò của người này có quyền `document.update`, nhưng yêu cầu vẫn phải bị **DENY** vì tài liệu nằm ngoài phạm vi được cấp quyền.

**Deny** là kết quả **từ chối cấp quyền thực hiện một action trên một resource trong một context cụ thể**. Đây là một khái niệm trọng tâm của authorization (phân quyền). Authentication (xác thực) chỉ xác định người gọi là ai; người đã xác thực vẫn có thể bị Deny đối với nhiều hành động hoặc tài nguyên.

Trong mô hình nền tảng:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Ví dụ: `authorize(Lan, "document.update", D-42, tenant=A)` có thể trả `DENY` dù Lan đã đăng nhập và có quyền cập nhật các tài liệu khác.

## 1. Khi nào phải Deny?

Một quyết định phân quyền phải xem đủ các chiều:

| Thành phần | Ý nghĩa | Ví dụ dẫn đến Deny |
| --- | --- | --- |
| **Subject** (chủ thể) | Ai yêu cầu? | Membership của Lan đã bị vô hiệu hóa |
| **Action** (hành động) | Người gọi muốn làm gì? | Vai trò `viewer` yêu cầu `document.publish` |
| **Resource** (tài nguyên) | Hành động nhắm vào đối tượng nào? | D-42 thuộc tenant B, còn Lan chỉ thuộc tenant A |
| **Context** (ngữ cảnh) | Các điều kiện động nào chi phối quyền? | Tài liệu được đánh dấu `locked` và chính sách cấm cập nhật |

Deny không đồng nghĩa với việc tài khoản bị khóa hoàn toàn. Một người có thể được `ALLOW` đối với `document.read`, đồng thời nhận `DENY` đối với `document.update` hoặc `document.export` trên chính tài liệu đó.

Quyết định Deny phải dựa trên **quyền và ngữ cảnh thực tế**, không phụ thuộc vào việc giao diện có hiển thị nút thao tác. Ẩn nút chỉ giúp trải nghiệm người dùng; server vẫn phải từ chối nếu có lời gọi API trực tiếp.

## 2. Phân biệt explicit Deny, implicit Deny và lỗi đánh giá

Trong thực tế cần hiểu sự khác nhau giữa **quy tắc cấm rõ ràng**, **không được cấp quyền**, và **không thể đánh giá chính sách**.

| Tình huống | Mô tả | Ví dụ | Kết quả tại điểm thực thi |
| --- | --- | --- | --- |
| **Explicit Deny** (từ chối tường minh) | Có chính sách khớp với yêu cầu và chủ động cấm action | Tenant cấm `document.export` đối với tài liệu `restricted` | DENY |
| **Implicit Deny** (từ chối ngầm định) | Không có quy tắc nào cấp phép phù hợp | Role `viewer` chỉ được đọc, không được xuất bản | DENY |
| **Thiếu dữ kiện / Indeterminate** | Không lấy được vai trò, tenant, trạng thái hoặc dịch vụ chính sách gặp lỗi | Không tải được membership từ nguồn tin cậy | Không thực hiện hành động; phản hồi lỗi phù hợp và ghi nhận sự cố |

Hai nguyên tắc quan trọng:

- **Deny by default (mặc định từ chối):** một action chỉ được thực hiện khi có căn cứ cấp phép hợp lệ. Không khớp điều kiện `ALLOW` không được coi là cho phép.
- **Fail closed (đóng an toàn khi lỗi):** nếu không đánh giá được quyền, không “tạm cho phép” để duy trì trải nghiệm. Việc không thực hiện action khi gặp lỗi không buộc hệ thống phải báo rằng người dùng thực sự thiếu quyền; server có thể trả mã lỗi tạm thời để phản ánh hệ thống không khả dụng.

Một số bộ máy chính sách dùng nhiều kết quả nội bộ hơn `ALLOW | DENY`, chẳng hạn `Permit`, `Deny`, `NotApplicable` (không chính sách nào áp dụng) và `Indeterminate` (không thể tính kết quả). API nghiệp vụ có thể quy về thực thi **chỉ khi quyết định cuối cùng là ALLOW**; tuy nhiên log và cơ chế giám sát nên phân biệt các nguyên nhân này để xử lý đúng.

### Ví dụ: vắng quyền khác với quy tắc cấm

Giả sử policy cấp `document.update` cho `editor`, còn `viewer` chỉ có `document.read`.

- An, `viewer`, gọi `document.update`: **implicit Deny** vì thiếu quyền cập nhật.
- Bình, `editor`, cập nhật tài liệu đang khóa: **explicit Deny** nếu chính sách quy định `locked = true` chặn cập nhật.
- Cường, `editor`, cập nhật D-42 thuộc tenant khác: **Deny** do quy tắc giới hạn tenant.
- Dịch vụ membership lỗi, không biết Cường có thuộc tenant hay không: **không ALLOW**, ghi nhận lỗi đánh giá và xử lý theo cách fail closed.

Ba trường hợp đầu có thể cùng nhận thông báo “không thể thực hiện thao tác”, nhưng nguyên nhân kỹ thuật và cách khắc phục khác nhau.

## 3. Mặc định từ chối trước, cấp phép có điều kiện sau

Một sai lầm phổ biến là xây dựng mã theo kiểu: “nếu không tìm thấy lý do cấm, cứ cho qua”. Cách này đặc biệt nguy hiểm khi thêm action hoặc endpoint mới vì một nhánh xử lý chưa được cấu hình chính sách có thể vô tình mở quyền.

Mô hình an toàn hơn:

```text
decision = DENY

if dữ liệu đánh giá đầy đủ
   AND chủ thể có quyền đối với action
   AND tài nguyên thuộc phạm vi chủ thể được phép
   AND mọi điều kiện chính sách bắt buộc đều hợp lệ
   AND không tồn tại quy tắc cấm ưu tiên:
       decision = ALLOW

chỉ thực thi action khi decision == ALLOW
```

Ví dụ phân quyền tài liệu theo role:

| Action | viewer | editor | admin |
| --- | :---: | :---: | :---: |
| `document.read` | ALLOW | ALLOW | ALLOW |
| `document.update` | DENY | ALLOW | ALLOW |
| `document.publish` | DENY | DENY | ALLOW |
| `document.export` | DENY | DENY | ALLOW |

Đây chỉ là **quyền cơ sở của RBAC**. Để ra quyết định cuối cùng, còn cần điều kiện theo thuộc tính (**ABAC**), quyền cấp đối tượng và ranh giới tenant:

1. Thành viên phải đang `active` và có membership hợp lệ tại tenant chứa tài liệu.
2. `document.update` bị cấm nếu `document.locked = true`.
3. `document.export` bị cấm nếu `document.classification = restricted`, kể cả với admin, trừ khi có chính sách ngoại lệ được thiết kế riêng.
4. `document.publish` chỉ được cho phép trong trạng thái bản thảo nếu đó là điều kiện của policy.

Như vậy `admin` không có nghĩa là vượt qua tất cả điều kiện. Một admin của tenant A không tự động có quyền trên tài liệu tenant B. Nếu sản phẩm có đặc quyền hỗ trợ vượt tenant, đó phải là action hoặc chính sách đặc biệt, giới hạn phạm vi, được kiểm toán và cấp một cách rõ ràng.

## 4. Deny khi kết hợp nhiều chính sách

Khi RBAC, ABAC, quyền chia sẻ và chính sách tenant cùng tham gia, hệ thống cần quy tắc **kết hợp quyết định** (*policy combining algorithm*). Nếu không xác định trước, những policy cùng áp dụng có thể trả kết quả trái ngược nhau.

Một lựa chọn bảo thủ là **Deny overrides**: nếu có quy tắc Deny bắt buộc, Deny được ưu tiên hơn Permit từ các quy tắc còn lại.

| Quyền RBAC | Ranh giới tenant | Chính sách chặn bổ sung | Quyết định cuối |
| --- | --- | --- | --- |
| ALLOW | Pass | Không có | **ALLOW** |
| ALLOW | Fail | Không có | **DENY** |
| ALLOW | Pass | DENY vì `locked` | **DENY** |
| Không khớp quyền | Pass | Không có | **DENY** |
| ALLOW | Không xác định được | Không có | **Không thực thi** |

Quy tắc kết hợp tùy hệ thống và bộ máy chính sách. Không phải tất cả nền tảng đều tự động ưu tiên Deny, vì vậy cần **định nghĩa và kiểm thử rõ thứ tự ưu tiên**. Với các ranh giới bắt buộc như tenant isolation, nên coi việc khớp tenant là điều kiện tiên quyết của bất kỳ ALLOW nào, thay vì chờ một quyền khác phủ quyết.

```mermaid
flowchart TD
    A["Request: subject, action, resource, context"] --> B{"Xác thực và dữ liệu policy đầy đủ?"}
    B -- "Không" --> X["Không thực thi"]
    B -- "Có" --> C{"Membership hợp lệ, đúng tenant?"}
    C -- "Không" --> D["DENY"]
    C -- "Có" --> E{"Có quyền phù hợp với action?"}
    E -- "Không" --> D
    E -- "Có" --> F{"Có chính sách cấm bắt buộc?"}
    F -- "Có" --> D
    F -- "Không" --> G["ALLOW"]
```

Sơ đồ diễn tả một *chiến lược* thiết kế phổ biến. Trong môi trường sản xuất, có thể cần kiểm tra thêm quyền chia sẻ theo đối tượng, thời điểm, vị trí, trạng thái phê duyệt, phân loại dữ liệu hoặc hạn mức xuất dữ liệu.

## 5. Ví dụ triển khai bằng TypeScript

Xét dịch vụ tài liệu nhiều tenant. Server đã xác thực token và truy xuất membership từ dữ liệu đáng tin cậy. Để dễ theo dõi, hàm chính sách dưới đây chỉ nhận dữ liệu đã được tải; client **không** được tự chỉ định `role`, `tenantId`, `locked` hay `classification` làm căn cứ cấp quyền.

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.publish"
  | "document.export";

type Role = "viewer" | "editor" | "admin";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  state: "active" | "suspended";
};

type DocumentResource = {
  id: string;
  tenantId: string;
  state: "draft" | "published" | "archived";
  locked: boolean;
  classification: "internal" | "restricted";
};

type Decision = {
  effect: "ALLOW" | "DENY";
  reason: string;
};

const grants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  admin: new Set([
    "document.read",
    "document.update",
    "document.publish",
    "document.export",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorize(
  membership: Membership | null,
  action: Action,
  document: DocumentResource | null,
): Decision {
  if (!membership || membership.state !== "active") {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (!document) return deny("RESOURCE_UNAVAILABLE");

  // Ranh giới tenant bắt buộc, kể cả đối với admin.
  if (membership.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  // Không có quyền ALLOW tương ứng => implicit Deny.
  if (!grants[membership.role].has(action)) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Những quy tắc chặn bổ sung áp dụng cả với role admin.
  if (action === "document.update" && document.locked) {
    return deny("DOCUMENT_LOCKED");
  }
  if (action === "document.export" &&
      document.classification === "restricted") {
    return deny("EXPORT_RESTRICTED");
  }
  if (action === "document.publish" && document.state !== "draft") {
    return deny("PUBLISH_NOT_PERMITTED_IN_STATE");
  }
  if (action !== "document.read" && document.state === "archived") {
    return deny("DOCUMENT_ARCHIVED");
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Một số kết quả mẫu:

```text
editor A + document.update D-10 (tenant A, unlocked) -> ALLOW
viewer A + document.update D-10                 -> DENY (ACTION_NOT_GRANTED)
admin  A + document.export D-11 (restricted)     -> DENY (EXPORT_RESTRICTED)
admin  A + document.read D-12 (tenant B)         -> DENY (TENANT_MISMATCH)
editor A + document.update D-13 (locked)         -> DENY (DOCUMENT_LOCKED)
admin  A + document.publish D-14 (published)     -> DENY (PUBLISH_NOT_PERMITTED_IN_STATE)
```

Trong ví dụ, dữ liệu `membership` và `document` đã được cung cấp cho hàm; lỗi mạng khi tải chúng cần được xử lý **bên ngoài** hàm và không được chuyển thành dữ liệu mặc định với quyền rộng hơn. Tập action là kiểu đóng trong ví dụ, nhưng API thật còn cần xử lý action lạ hoặc dữ liệu không hợp lệ theo hướng **không cấp phép**.

Trong một hệ thống phức tạp, policy có thể trả `INDETERMINATE` ở tầng quyết định thay vì luôn ép thành `DENY`. Điều kiện cốt lõi không đổi: **chỉ ALLOW hợp lệ mới đi qua điểm thực thi**.

## 6. Thực thi Deny ở server và phản hồi API

Hàm `authorize` chỉ đưa ra **quyết định**. Cơ chế bảo vệ chỉ hoàn chỉnh khi endpoint, handler, job hoặc service gọi nó **trước hành động cần kiểm soát**.

Ví dụ luồng cập nhật tài liệu:

```text
1. Xác thực người gọi từ phiên/token hợp lệ.
2. Lấy membership của người gọi trong tenant được yêu cầu.
3. Tải tài liệu từ kho dữ liệu tin cậy, giới hạn theo tenant.
4. Đánh giá authorize(membership, "document.update", document).
5. Nếu khác ALLOW: dừng, không ghi dữ liệu.
6. Nếu ALLOW: kiểm tra dữ liệu đầu vào và thực hiện cập nhật an toàn.
7. Ghi dấu vết kiểm toán phù hợp.
```

Không nên chạy `UPDATE` trước rồi mới kiểm tra quyền, hoặc tin rằng frontend đã kiểm tra đủ. Đối với API thao tác hàng loạt, quyết định quyền phải bao phủ **từng tài nguyên**; không được suy ra rằng được sửa một phần tử thì được sửa cả lô.

Khi truy vấn danh sách, server phải giới hạn dữ liệu ngay từ tầng truy vấn để tránh rò rỉ bản ghi, số lượng hoặc metadata của tenant khác. Với dữ liệu có thể đổi giữa lúc kiểm tra và lúc ghi, dùng giao dịch hoặc câu lệnh có điều kiện để tránh lỗi *time-of-check/time-of-use*. Ví dụ, sau khi kiểm tra `locked = false`, thao tác cập nhật phải có cơ chế ngăn ghi nếu tài liệu vừa bị khóa.

### Deny khác gì mã HTTP 401, 403 và 404?

**Deny là quyết định authorization; mã HTTP là cách API phản hồi.** Không nên dùng chúng như các từ đồng nghĩa.

| Tình huống | Phản hồi thường gặp | Lưu ý |
| --- | --- | --- |
| Chưa xác thực hoặc token không hợp lệ | `401 Unauthorized` | Chưa đủ danh tính tin cậy để xét quyền theo người dùng |
| Đã xác thực nhưng không có quyền action | `403 Forbidden` | Không thực hiện hành động |
| Tài nguyên không tồn tại hoặc không được phép tiết lộ sự tồn tại | `404 Not Found` | Có thể được chọn để tránh lộ ID/tài nguyên |
| Không truy xuất được dịch vụ chính sách | Thường là lỗi dịch vụ, chẳng hạn `503 Service Unavailable` | Không thực hiện action; ghi nhận sự cố vận hành |
| Có quyền nhưng dữ liệu/điều kiện nghiệp vụ không hợp lệ | `400`, `409` hoặc lỗi phù hợp với hợp đồng API | Phân biệt authorization với validation và quy tắc chuyển trạng thái |

Ví dụ khi người dùng không được xem D-42, ứng dụng có thể chọn `404` thay cho `403` để tránh xác nhận D-42 tồn tại. Cần nhất quán chính sách phản hồi, không để nội dung lỗi hay thời gian phản hồi vô tình tiết lộ thông tin nhạy cảm.

## 7. Các lỗ hổng liên quan đến Deny

| Sai sót | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm tra `isAuthenticated` | Người đã đăng nhập thực hiện action ngoài quyền | Kiểm tra action, resource và context |
| Tự coi không có policy là ALLOW | Endpoint/action mới bị mở quyền mặc định | **Deny by default** |
| Policy server lỗi thì cho qua | Quyền được mở rộng đúng lúc hệ thống bất ổn | **Fail closed** và báo lỗi dịch vụ |
| Chỉ dựa vào role toàn cục | Admin tenant A truy cập tài nguyên tenant B | Membership theo tenant và kiểm tra đối tượng |
| Tin `tenantId` và role từ request | Client mạo danh phạm vi hoặc vai trò | Nạp quyền từ server, đối chiếu với resource |
| Kiểm tra quyền chỉ ở màn hình | Gọi REST/GraphQL trực tiếp vượt qua nút bị ẩn | Chặn tại mọi điểm vào server |
| Có kiểm tra một API nhưng quên API bulk/export/job | Rò rỉ hoặc thay đổi dữ liệu qua đường phụ | Dùng chính sách chung và kiểm thử nhiều lối vào |
| Đọc dữ liệu trước, Deny sau khi trả response | Rò rỉ thông tin qua payload, streaming hoặc log | Quyết định quyền trước khi phát dữ liệu |
| Chỉ kiểm tra tại thời điểm bắt đầu | Quyền bị thu hồi trong khi tác vụ dài vẫn chạy vượt phạm vi | Xác định thời hạn ủy quyền, đánh giá lại khi cần |

Việc deny đúng ở API nhưng để kho dữ liệu bên dưới sử dụng một tài khoản quá rộng cũng cần được xem xét: áp dụng giới hạn quyền ở các tầng thích hợp (ví dụ truy vấn luôn có `tenantId`, Row-Level Security nếu phù hợp) giúp giảm hậu quả khi một lối vào bỏ sót kiểm tra.

## 8. Kiểm toán và kiểm thử các quyết định Deny

Một hệ thống có cơ chế Deny tốt cần **quan sát được** mà không để lộ dữ liệu nhạy cảm cho người gọi.

Nên ghi trong audit log các trường phù hợp: `actorId`, `tenantId`, `action`, loại và ID tài nguyên, kết quả `ALLOW/DENY`, mã lý do, phiên bản policy, thời điểm và `correlationId`. Không ghi token truy cập, mật khẩu hoặc dữ liệu riêng tư không cần thiết. Phản hồi cho client có thể là thông báo chung, còn audit log có mã lý do chi tiết phục vụ điều tra.

Phân biệt các sự kiện:

- **Từ chối hợp lệ**: role thiếu quyền, sai tenant, tài liệu bị khóa.
- **Bất thường có thể cần điều tra**: liên tục thử ID của tenant khác, quét action không được cấp, nhiều lần xuất dữ liệu bị Deny.
- **Sự cố hệ thống**: không thể tải policy, membership hoặc thuộc tính cần cho quyết định; cần cảnh báo vận hành thay vì gộp chung với hành vi cố tình vượt quyền.

Một ma trận kiểm thử tối thiểu cho `document.update`:

| Ca | Chủ thể / tài nguyên | Kỳ vọng |
| --- | --- | --- |
| A | Editor còn hoạt động, đúng tenant, tài liệu mở khóa | ALLOW |
| B | Viewer còn hoạt động, đúng tenant | DENY vì thiếu quyền |
| C | Editor đúng tenant nhưng bị suspended | DENY |
| D | Editor tenant A, tài liệu tenant B | DENY |
| E | Editor đúng tenant, tài liệu locked | DENY |
| F | Editor đúng tenant, tài liệu archived | DENY theo policy ví dụ |
| G | Không xác định được membership do lỗi dữ liệu | Không thực thi; phản hồi lỗi phù hợp |
| H | Editor gửi request update kèm ID tài liệu khác | Kiểm tra lại quyền trên chính ID được yêu cầu |
| I | Editor cập nhật qua API bulk, một bản ghi sai tenant | Bản ghi trái quyền không được cập nhật |

Test hàm chính sách là cần thiết nhưng chưa đủ. Hãy kiểm thử cả endpoint thực, truy vấn danh sách, bulk operation, worker nền, và các tình huống quyền hoặc trạng thái thay đổi đồng thời. Đặc biệt xác minh rằng **khi Deny, dữ liệu không bị đọc lộ ra, ghi thay đổi, phát sự kiện hoặc tạo tác vụ phụ**.

## 9. Tình huống thực hành

Ứng dụng quản lý báo cáo của doanh nghiệp áp dụng các quy tắc:

1. `analyst` có quyền `report.read` và `report.export` trong tenant của mình.
2. `manager` có các quyền đó và `report.approve`.
3. Chính sách an toàn dữ liệu cấm **mọi** thao tác export với báo cáo có `classification = restricted`.
4. Báo cáo tenant B không được truy cập bởi membership chỉ thuộc tenant A.
5. Khi không xác định được classification, hệ thống không được thực hiện export.

Hãy dự đoán:

| Tình huống | Quyết định |
| --- | --- |
| Analyst A export báo cáo `internal` thuộc A | **ALLOW**, nếu không có điều kiện cấm khác |
| Manager A export báo cáo `restricted` thuộc A | **DENY** bởi policy cấm tường minh, dù role có quyền export |
| Manager A approve báo cáo thuộc B | **DENY** do ranh giới tenant |
| Analyst A approve báo cáo thuộc A | **DENY** vì action chưa được cấp |
| Manager A export báo cáo thuộc A nhưng thiếu classification do lỗi dữ liệu | **Không thực thi**, báo lỗi đánh giá theo fail closed |

**Câu hỏi mở:** Nếu doanh nghiệp muốn cho phép một vai trò đặc biệt xuất báo cáo restricted theo một quy trình phê duyệt, cần thay đổi gì? Gợi ý: thiết kế **quy tắc ngoại lệ rõ ràng**, có phạm vi, điều kiện phê duyệt và audit; không xóa bỏ điều kiện Deny chung hoặc tự động cho phép vì role có tên `super_admin`.

## Ghi nhớ

**Deny là kết quả bảo vệ có chủ đích** khi yêu cầu không đủ điều kiện được phép. Có thể Deny vì thiếu quyền (implicit), gặp quy tắc cấm tường minh (explicit) hoặc không có đủ dữ liệu để cấp phép an toàn (fail closed). Thiết kế theo hướng **mặc định từ chối**, chỉ **ALLOW khi mọi điều kiện bắt buộc đã được chứng minh**, và thực thi quyết định ở server trên đúng action, resource, tenant cùng context. Đó là nền tảng để ngăn truy cập vượt quyền theo đối tượng, vượt tenant và các đường đi bị bỏ sót.
