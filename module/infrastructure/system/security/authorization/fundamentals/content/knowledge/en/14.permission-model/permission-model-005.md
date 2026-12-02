# Permission theo màn hình: thiết kế quyền giao diện mà không bỏ quên quyền dữ liệu

Một ứng dụng quản lý hóa đơn có các màn hình **Danh sách hóa đơn**, **Chi tiết hóa đơn**, **Duyệt hóa đơn**, **Báo cáo xuất dữ liệu** và **Quản lý thành viên**. Nhân viên kế toán có thể mở danh sách nhưng không được duyệt. Người phê duyệt được thấy nút **Duyệt** cho hóa đơn phù hợp nhưng không được tự duyệt hóa đơn do chính mình tạo. Quản trị viên tenant có thể mở màn hình phân quyền của tenant mình nhưng không được thay quyền tenant khác.

Nếu ứng dụng chỉ ẩn menu hoặc nút bấm để “phân quyền theo màn hình”, người dùng vẫn có thể tự nhập URL, dùng công cụ HTTP hoặc gọi API trực tiếp. Vì vậy, **permission theo màn hình** là một cách biểu diễn quyền và điều khiển trải nghiệm người dùng, **không phải ranh giới bảo mật duy nhất**.

Bài học thuộc chương **Permission model**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối việc điều khiển UI với mô hình authorization **subject – action – resource – context**, RBAC, ABAC, quyền trên từng đối tượng, tenant, thực thi ở server, quản lý policy, audit và kiểm thử truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích permission theo màn hình và phân biệt nó với quyền truy cập API, quyền thực hiện hành động và quyền đọc/sửa tài nguyên.
2. Phân biệt **navigation visibility**, **route access**, **component/action visibility** và **data authorization**.
3. Xây dựng ánh xạ từ màn hình → hành động nghiệp vụ → API/worker → permission → phạm vi dữ liệu.
4. Thiết kế quyền hiển thị theo role (RBAC) nhưng không bỏ qua thuộc tính tài nguyên (ABAC), owner, quan hệ chia sẻ và tenant.
5. Thực hiện kiểm tra phía frontend để điều hướng và hiển thị đúng trạng thái, đồng thời bảo vệ backend bằng quyết định quyền bắt buộc.
6. Xử lý deep link, refresh, SSR, nhiều tab, cache quyền, quyền bị thu hồi và PDP/role store unavailable.
7. Kiểm tra các đường REST/GraphQL/export/bulk/job để tránh lỗ hổng truy cập dù UI đã ẩn chức năng.
8. Xây dựng ma trận kiểm thử permission từ menu và route đến phản hồi HTTP, dữ liệu thực tế và audit.

## 2. Permission theo màn hình là gì?

**Permission theo màn hình (screen-level permission)** là quy tắc xác định một chủ thể có được **nhìn thấy, truy cập hoặc sử dụng một trang/vùng chức năng giao diện** hay không. Một màn hình có thể là trang, tab, route, dashboard, module hoặc một phần ứng dụng.

Các câu hỏi thường gặp:

- User có thấy mục **Hóa đơn** trong menu không?
- User truy cập URL **/app/invoices/approval** có được mở trang không?
- User có được nhìn nút **Export**, **Approve**, **Delete**?
- Bảng trên trang hiển thị những hàng và cột nào?
- Nút **Approve** có hoạt động với hóa đơn này hay không?
- Nếu đang mở trang rồi bị thu hồi role, ứng dụng phản ứng thế nào?

Các câu hỏi **không cùng một mức** và có thể đòi hỏi các policy khác nhau. Ví dụ, có quyền mở trang **Danh sách hóa đơn** không đồng nghĩa đọc được mọi hóa đơn của tenant; có quyền xem chi tiết không đồng nghĩa được xuất toàn bộ dữ liệu.

### 2.1. Từ “màn hình” đến “tài nguyên” trong authorization

Trong UI, ta thường đặt tên màn hình theo khả năng điều hướng: **invoices.list**, **invoices.detail**, **invoices.approval**, **reports.export**, **settings.members**. Nhưng tài nguyên cần bảo vệ ở server có thể là:

| Bề mặt UI | Resource thật được xử lý | Action quan trọng |
|---|---|---|
| Danh sách hóa đơn | InvoiceCollection | invoice:list |
| Chi tiết hóa đơn | Invoice I-500 | invoice:read |
| Nút Duyệt | Invoice I-500 | invoice:approve |
| Nút Xuất CSV | InvoiceCollection / ExportJob | invoice:export |
| Màn hình thành viên | TenantMembershipCollection | member:list |
| Nút gán role | RoleAssignment trong tenant | role:assign:tenant |

**Màn hình thường là một “điểm vào” chứa nhiều hành động**, không phải chính tài nguyên nghiệp vụ. Mỗi hành động có thể cần một quyền riêng và có thể trả dữ liệu thuộc phạm vi khác nhau.

### 2.2. Vì sao không nên biến mọi màn hình thành một quyền duy nhất?

Một permission **screen:invoices:open** chỉ trả lời được câu hỏi vào màn hình. Nếu trên trang đó có nút **Duyệt**, **Xóa**, **Xuất**, cấp quyền mở màn hình không tự cấp những action này.

Ngược lại, người dùng có permission **invoice:read** có thể được API phục vụ dữ liệu cho ứng dụng di động hoặc workflow khác, dù sản phẩm web không hiển thị một route cụ thể. Thiết kế phải phân biệt **quyền nghiệp vụ** và **khả năng điều hướng của từng client**.

## 3. Bốn lớp quyền trên một màn hình

Một thiết kế hữu ích phân tách thành bốn lớp:

| Lớp | Câu hỏi | Ví dụ | Ranh giới bảo mật |
|---|---|---|---|
| **1. Menu/navigation** | Có hiện lối vào không? | Ẩn menu Báo cáo | Chủ yếu là trải nghiệm |
| **2. Route/screen access** | Có cho xem trang và tải module UI không? | Chặn route /app/settings/members | Hỗ trợ điều hướng; cần server bảo vệ dữ liệu |
| **3. Action/component access** | Có hiện/cho bấm chức năng không? | Ẩn hoặc disable nút Approve | Hỗ trợ UX; server phải kiểm tra action |
| **4. Data/resource access** | Có đọc/sửa dữ liệu cụ thể không? | Chỉ thấy Invoice cùng tenant và trong quyền | **Bắt buộc thực thi tại server/nguồn dữ liệu tin cậy** |

~~~mermaid
flowchart TD
    A["Principal đã xác thực"] --> B["Menu: màn hình có hiển thị?"]
    B --> C["Route: có thể truy cập trang?"]
    C --> D["Action: nút/tab có hiển thị?"]
    D --> E["PEP tại API/Service"]
    E --> F{"Policy trên action + resource + context"}
    F -- "Permit" --> G["Trả dữ liệu/thực thi thao tác trong scope"]
    F -- "Deny/Indeterminate" --> H["Không tiết lộ hoặc thay đổi dữ liệu"]
~~~

**Quan trọng:** Nút không hiển thị không chứng minh API an toàn. Ngược lại, một API có authorization tốt vẫn phải hoạt động an toàn ngay khi client là ứng dụng không có menu, như CLI, mobile app hoặc background worker.

### 3.1. “Ẩn”, “vô hiệu hóa” và “từ chối” khác nhau

- **Ẩn (hide):** Không render một phần UI. Phù hợp khi người dùng không có bất kỳ tác vụ nào liên quan; không phải biện pháp bảo mật.
- **Vô hiệu hóa (disable):** Hiển thị chức năng nhưng không thể bấm; có thể kèm lý do như “chỉ hóa đơn pending mới được duyệt”. Không nên công khai lý do tiết lộ thông tin nhạy cảm.
- **Chặn route (route guard):** Hiển thị trang 403 hoặc điều hướng tới nơi phù hợp. Không thay thế policy ở API.
- **Từ chối tại server:** Trả 403/404 hoặc lỗi tương ứng trước khi thực thi, không tiết lộ dữ liệu hay tạo side effect.

Tùy sản phẩm, không có một chuẩn duy nhất buộc mọi quyền thiếu phải ẩn hay disable. Quyết định UX phải nhất quán, dễ tiếp cận và tránh đưa thông tin không được phép vào DOM, source HTML hoặc payload.

## 4. Ví dụ một ứng dụng SaaS nhiều tenant

Giả sử SaaS có hai tenant **T-ALPHA** và **T-BETA**. Các role được gán theo tenant:

| Principal | Role | Tenant | Tác vụ |
|---|---|---|---|
| An / U-17 | InvoiceViewer | T-ALPHA | Xem hóa đơn theo phạm vi được cấp |
| Bình / U-29 | InvoiceApprover | T-ALPHA | Xem và duyệt hóa đơn hợp lệ |
| Chi / U-34 | InvoiceExporter | T-ALPHA | Xuất tập hóa đơn được phép |
| Dũng / U-70 | TenantRoleAdmin | T-BETA | Quản lý role thành viên T-BETA |

Định nghĩa quyền đơn giản:

- **InvoiceViewer:** invoice:list, invoice:read.
- **InvoiceApprover:** invoice:list, invoice:read, invoice:approve.
- **InvoiceExporter:** invoice:list, invoice:read, invoice:export.
- **TenantRoleAdmin:** member:list, role:assign:tenant, role:revoke:tenant.

Ứng dụng có các màn hình **Hóa đơn**, **Duyệt**, **Xuất báo cáo** và **Quản lý thành viên**.

| Màn hình | An Viewer | Bình Approver | Chi Exporter | Dũng Admin T-BETA |
|---|---|---|---|---|
| Hóa đơn ở T-ALPHA | Có | Có | Có | Không theo assignment hiện có |
| Duyệt ở T-ALPHA | Không | Có | Không | Không |
| Xuất báo cáo ở T-ALPHA | Không | Không | Có | Không |
| Quản lý thành viên T-BETA | Không | Không | Không | Có |

Đây mới là **ma trận chức năng theo assignment**. Mỗi hóa đơn vẫn phải trải qua kiểm tra tenant, owner, trạng thái, quyền chia sẻ và điều kiện ABAC liên quan. Ví dụ Bình có quyền mở màn hình **Duyệt**, nhưng **không được tự duyệt** hóa đơn do Bình tạo.

### 4.1. Cùng một user có nhiều tenant

Nếu Bình cũng được gán Viewer ở T-BETA thì khi chuyển active tenant:

- Ở **T-ALPHA**, Bình có quyền duyệt theo policy.
- Ở **T-BETA**, Bình chỉ có thể xem hóa đơn theo quyền Viewer.
- Không được gộp **invoice:approve** của T-ALPHA vào T-BETA chỉ vì token chứa cả hai assignment.

Mọi navigation capability trả về frontend phải được tính theo **tenant đã được xác minh**, không phải một tenantId bất kỳ do client gửi.

## 5. Thiết kế permission cho màn hình: hai mô hình

Có hai cách thiết kế hay gặp. Cần chọn có chủ đích thay vì trộn không kiểm soát.

### 5.1. Mô hình A: Màn hình suy ra từ permission nghiệp vụ

Ví dụ:

| Screen ID | Điều kiện cho hiện route/menu |
|---|---|
| invoices.list | Có invoice:list |
| invoices.detail | Có invoice:read, nhưng vẫn phải kiểm tra từng invoice |
| invoices.approval | Có invoice:approve trong tenant hiện hành |
| reports.export | Có invoice:export |
| settings.members | Có member:list |

Ưu điểm: giảm trùng lặp giữa cấu hình UI và quyền nghiệp vụ; đổi permission dễ phản ánh trên màn hình. Nhược điểm: một số màn hình có nhiều tính năng và không có một permission nào đại diện đầy đủ.

Đối với các trang tổng hợp, có thể định nghĩa điều kiện **any-of** hoặc **all-of** rõ ràng:

- Trang có tab Xem và Duyệt: có thể mở nếu có **invoice:read hoặc invoice:approve**.
- Trang cấu hình hành động nguy hiểm: chỉ mở khi có **policy:read và policy:manage:tenant** nếu nghiệp vụ yêu cầu đủ cả hai.

Không dùng một phép OR thiếu kiểm soát để mở rộng quyền ở các API phía sau.

### 5.2. Mô hình B: Permission giao diện riêng

Ví dụ:

- ui:invoices:open — Cho vào trang hóa đơn.
- ui:billing-dashboard:open — Cho vào dashboard.
- ui:tenant-settings:open — Cho vào trang cấu hình tenant.

Ưu điểm: tách mục đích điều hướng khỏi quyền thao tác dữ liệu, hữu ích cho sản phẩm có nhiều client hoặc workflow riêng. Nhược điểm: dễ tạo hai nguồn sự thật lệch nhau nếu người dùng có quyền mở trang nhưng không có quyền đọc nội dung, hoặc ngược lại.

**Quy tắc không được phá:** **ui:invoices:open không tự cấp invoice:read**; cũng không cho phép invoice:approve, export hoặc quyền truy cập cross-tenant.

Nếu chọn mô hình B, cần tài liệu hóa quan hệ giữa quyền mở trang và action/data. Khi cấp quyền UI, hãy kiểm tra sản phẩm sẽ hiển thị trạng thái nào nếu user không có permission nghiệp vụ tương ứng.

## 6. Ma trận ánh xạ Screen → Action → API → Resource

Để không bỏ sót lỗ hổng, mỗi màn hình nên có một **permission map**.

| Screen/Component | Action nghiệp vụ | API/đường thực thi | Resource / scope | PEP bắt buộc |
|---|---|---|---|---|
| Hóa đơn / Bảng danh sách | invoice:list | GET /api/invoices | Tập hóa đơn được phép | Query service phải lọc tenant/item |
| Hóa đơn / Xem chi tiết | invoice:read | GET /api/invoices/:id | Invoice cụ thể | Server kiểm tra object |
| Duyệt / Nút Approve | invoice:approve | POST /api/invoices/:id/approve | Invoice pending | Handler + cập nhật có điều kiện |
| Báo cáo / Nút Export | invoice:export | POST /api/invoices/export | InvoiceCollection + ExportJob | Service và worker |
| Thành viên / Danh sách | member:list | GET /api/tenants/:id/members | TenantMembershipCollection | Chặn cross-tenant |
| Thành viên / Gán role | role:assign:tenant | POST /api/tenants/:id/roles | RoleAssignment | Kiểm tra actor, target role và tenant |

Bảng này cần được cập nhật khi thêm route, mutation GraphQL hoặc worker mới. **Không chỉ có kiểm tra permission trên route web**; mỗi API thực hiện một action phải có chính sách tương ứng.

### 6.1. Mỗi màn hình có thể chứa nhiều “vùng dữ liệu”

Ví dụ trang Chi tiết hóa đơn gồm:

- Header: mã hóa đơn, trạng thái, tên khách hàng.
- Tab Chi tiết dòng hàng.
- Tab Ghi chú nội bộ.
- Nút Tải chứng từ.
- Nút Duyệt và Xóa.

Không thể suy rằng user có **invoice:read** thì được xem ghi chú nội bộ, file đính kèm nhạy cảm hoặc thực hiện approve/delete. Có thể cần các permission **invoice:read:internal_notes**, **invoice:attachment:download**, **invoice:approve**, **invoice:delete** hoặc policy theo trường.

**Frontend chỉ nên nhận những trường đã được server cho phép.** Không gửi toàn bộ JSON rồi ẩn vài field bằng CSS, vì dữ liệu đã nằm trong response/DOM.

## 7. Luồng kiểm tra quyền cho một màn hình

Mô hình hợp lý khi người dùng mở màn hình:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Frontend
    participant API as Backend/PEP
    participant P as PDP/Policy
    participant DB as Database

    U->>UI: Mở /app/invoices
    UI->>API: GET /api/me/capabilities (đã xác thực)
    API->>P: Tính capability trong active tenant
    P-->>API: Permission ứng viên có scope
    API-->>UI: Những màn hình/action được hiển thị
    UI->>UI: Render menu và route phù hợp
    UI->>API: GET /api/invoices
    API->>DB: Truy vấn với tenant và item policy
    DB-->>API: Dữ liệu được phép
    API-->>UI: Danh sách + metadata đã lọc
    U->>UI: Nhấn Approve trên I-500
    UI->>API: POST /api/invoices/I-500/approve
    API->>P: Check subject, approve, I-500, context
    P-->>API: Permit hoặc Deny
    API-->>UI: Kết quả sau thực thi có kiểm soát
~~~

**Capability dùng cho UI là một gợi ý đã được server tính toán**, không phải một **ủy quyền vĩnh viễn**. Một yêu cầu API sau đó vẫn phải kiểm tra quyền hiện hành của chủ thể, tài nguyên và ngữ cảnh.

Không suy rằng **/api/me/capabilities** chứa sẵn tất cả quyết định theo từng object. Với số lượng hóa đơn lớn, quyền từng hóa đơn thường được đánh giá trong truy vấn hoặc khi thao tác cụ thể.

### 7.1. PEP, PDP, PAP và PIP

- **PEP:** API handler, service hoặc database boundary chặn thao tác khi chưa được phép.
- **PDP:** Đánh giá quyền theo subject, action, resource, context.
- **PAP:** Nơi quản lý và phát hành policy/role definitions, có review/version.
- **PIP:** Nguồn thuộc tính như membership, owner, status, tenant, classification.

Các thành phần có thể cùng nằm trong một ứng dụng. Trách nhiệm phải rõ: **UI không được thay PEP**, và PDP trả Permit cho action nào thì PEP chỉ thực thi action đó trong phạm vi đã quyết định.

## 8. Ví dụ cấu hình menu và capability

Một bản cấu hình menu minh họa:

~~~yaml
screens:
  - id: invoices.list
    route: /app/invoices
    label: Hóa đơn
    visibleIfAny:
      - invoice:list

  - id: invoices.approval
    route: /app/invoices/approval
    label: Duyệt hóa đơn
    visibleIfAll:
      - invoice:approve

  - id: reports.export
    route: /app/reports/export
    label: Xuất báo cáo
    visibleIfAll:
      - invoice:export

  - id: settings.members
    route: /app/settings/members
    label: Quản lý thành viên
    visibleIfAll:
      - member:list
~~~

Đây là **định dạng minh họa cho UI**, không phải DSL mặc định của một thư viện. Danh sách **visibleIfAny/visibleIfAll** thể hiện điều kiện điều hướng. Điều kiện item-level như “không được tự duyệt” phải được kiểm tra **khi có invoice thực tế**, không gói gọn trong cấu hình menu.

### 8.1. Capability response từ backend

Ví dụ server trả về khả năng UI của U-29 trong T-ALPHA:

~~~json
{
  "activeTenantId": "T-ALPHA",
  "capabilityVersion": "policy-v13",
  "screens": [
    "invoices.list",
    "invoices.approval"
  ],
  "actions": [
    "invoice:list",
    "invoice:read",
    "invoice:approve"
  ]
}
~~~

Response chỉ nhằm giúp frontend chọn màn hình và action để hiển thị. Nó không chứa danh sách ID các hóa đơn mà user được phép duyệt, vì quyết định còn tùy resource.createdBy, trạng thái và điều kiện tenant.

**Đừng tin một capability object từ client trong API nghiệp vụ.** Nếu client gửi **actions: ["invoice:approve"]** trong body, đó không phải bằng chứng quyền.

## 9. Ví dụ frontend TypeScript/React: ẩn menu và bảo vệ route

Giả định UI nhận capability response từ API đã xác thực. Mọi action được server kiểm tra lại.

~~~tsx
type ScreenId =
  | "invoices.list"
  | "invoices.approval"
  | "reports.export"
  | "settings.members";

type ScreenCapabilities = {
  activeTenantId: string;
  capabilityVersion: string;
  screens: readonly ScreenId[];
  actions: readonly string[];
};

type MenuItem = {
  id: ScreenId;
  label: string;
  path: string;
};

const menu: readonly MenuItem[] = [
  { id: "invoices.list", label: "Hóa đơn", path: "/app/invoices" },
  {
    id: "invoices.approval",
    label: "Duyệt hóa đơn",
    path: "/app/invoices/approval"
  },
  {
    id: "reports.export",
    label: "Xuất báo cáo",
    path: "/app/reports/export"
  },
  {
    id: "settings.members",
    label: "Thành viên",
    path: "/app/settings/members"
  }
];

function canOpenScreen(
  capabilities: ScreenCapabilities,
  screen: ScreenId
): boolean {
  return capabilities.screens.includes(screen);
}

function Navigation({
  capabilities
}: {
  capabilities: ScreenCapabilities;
}) {
  return (
    <nav aria-label="Điều hướng chính">
      {menu
        .filter((item) => canOpenScreen(capabilities, item.id))
        .map((item) => (
          <a key={item.id} href={item.path}>
            {item.label}
          </a>
        ))}
    </nav>
  );
}

function ProtectedScreen({
  capabilities,
  screen,
  children
}: {
  capabilities: ScreenCapabilities | null;
  screen: ScreenId;
  children: React.ReactNode;
}) {
  // null: quyền chưa tải. Không hiển thị dữ liệu bảo vệ.
  if (!capabilities) return <p>Đang kiểm tra quyền...</p>;
  if (!canOpenScreen(capabilities, screen)) {
    return <p>Không có quyền mở màn hình này.</p>;
  }
  return <>{children}</>;
}
~~~

**Ý nghĩa ví dụ:** Frontend dùng danh sách screen từ backend để quyết định menu/route. Tuy nhiên, người dùng vẫn có thể sửa JavaScript, tự điều hướng hoặc gọi API. **Kiểm tra frontend chỉ phục vụ UX; không phải một bước quyết định quyền bắt buộc của tài nguyên**.

### 9.1. Ẩn nút Approve theo capability và trạng thái

~~~tsx
type InvoicePreview = {
  id: string;
  status: "pending" | "approved" | "paid";
  canApprove: boolean; // Hint do backend tính cho object hiện hành
};

function InvoiceActions({
  invoice,
  onApprove
}: {
  invoice: InvoicePreview;
  onApprove: (id: string) => void;
}) {
  return (
    <section aria-label="Thao tác hóa đơn">
      {invoice.canApprove ? (
        <button onClick={() => onApprove(invoice.id)}>
          Duyệt
        </button>
      ) : (
        <span>Không có thao tác duyệt khả dụng</span>
      )}
    </section>
  );
}
~~~

Trong ví dụ này, **canApprove** do backend tính trên invoice tại thời điểm trả dữ liệu, nhưng chỉ là **hint có thể lỗi thời**. Khi người dùng nhấn nút, API **POST approve** phải đánh giá lại permission, tenant, creator/status và các rule mới nhất; không được tin field canApprove gửi từ client.

Nếu UI hiện nút sau khi permission bị thu hồi, backend phải vẫn Deny. Frontend có thể làm mới dữ liệu/quyền và hiển thị thông điệp phù hợp.

### 9.2. Phân biệt Loading, Forbidden và Error

Không nên mặc định **capabilities = []** khi chưa tải xong rồi hiện một trang 403 giả. Có ít nhất bốn trạng thái:

1. **Loading:** Đang xác minh phiên/tenant và tải khả năng.
2. **Allowed:** Có capability UI hợp lệ cho active tenant.
3. **Forbidden:** Đã đánh giá thành công và không có quyền mở màn hình.
4. **Unavailable/Error:** Không lấy được capability vì mạng hoặc policy service lỗi.

Khi Loading/Error, không render nội dung nhạy cảm. Với Error, cho phép thử lại hoặc hiển thị trang tạm thời; **không đoán quyền**. Chức năng công khai có policy riêng có thể tiếp tục hoạt động độc lập.

## 10. Backend vẫn phải quyết định trên từng API

Giả định U-29 là Approver ở T-ALPHA. Một người có thể bypass route guard bằng lệnh HTTP gọi trực tiếp:

~~~http
POST /api/invoices/I-500/approve HTTP/1.1
Host: example.test
Content-Type: application/json

{"tenantId":"T-BETA","approvedBy":"U-29"}
~~~

Nếu backend tin **tenantId/approvedBy** trong body và chỉ kiểm tra UI capability, có thể xảy ra truy cập trái phép. Server cần lấy principal đã xác thực, tenant đang hoạt động được xác minh và invoice từ nguồn dữ liệu tin cậy.

### 10.1. Ví dụ API TypeScript/Express (minh họa)

~~~ts
type Principal = {
  userId: string;
  activeTenantId: string; // Membership đã xác minh từ server
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "paid";
  version: number;
};

type Decision = {
  effect: "Permit" | "Deny" | "Indeterminate";
  reasonCode?: string;
};

app.post(
  "/api/invoices/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;

    // Resource lookup được giới hạn bằng tenant đã xác minh.
    const invoice: Invoice | null = await invoices.findMetadata({
      id: req.params.id,
      tenantId: subject.activeTenantId
    });
    if (!invoice) return res.sendStatus(404);

    let decision: Decision;
    try {
      decision = await authorization.decide({
        subject,
        action: "invoice:approve",
        resource: invoice,
        context: { activeTenantId: subject.activeTenantId }
      });
    } catch {
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    if (decision.effect === "Indeterminate") {
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }
    if (decision.effect !== "Permit") {
      return res.status(403).json({ code: "ACCESS_DENIED" });
    }

    // UPDATE điều kiện ngăn hành động trên trạng thái tài nguyên cũ.
    const updated = await invoices.approvePending({
      id: invoice.id,
      tenantId: subject.activeTenantId,
      expectedVersion: invoice.version,
      requireDifferentCreatorFrom: subject.userId
    });

    if (!updated) {
      return res.status(409).json({ code: "INVOICE_CHANGED" });
    }
    return res.status(200).json({ id: invoice.id, status: "approved" });
  }
);
~~~

**Giới hạn:** Đây là cấu trúc giảng giải, không phải ứng dụng chạy ngay. **authorization.decide** phải đánh giá quyền ở đúng tenant, trạng thái và rule không tự duyệt; **invoices.approvePending** cần hiện thực bằng truy vấn có điều kiện hoặc transaction. Cần bổ sung audit, xác thực đầu vào, chống replay/idempotency và ràng buộc những thuộc tính có thể thay đổi giữa lúc kiểm tra và cập nhật.

Đoạn code vẫn phải an toàn khi client **không hề gọi trang UI**. Quyết định Permit từ API không được phụ thuộc vào việc nút Approve có đang hiện trên màn hình hay không.

### 10.2. API danh sách: lọc trước khi phân trang

Có permission **invoice:list** không mặc định cho phép xem toàn bộ invoice trong tenant. Nếu user chỉ được xem hóa đơn do họ phụ trách, server phải tạo một **visibility scope** từ principal và policy, rồi query trong phạm vi đó.

Ví dụ SQL minh họa cho user chỉ đọc invoice của mình trong tenant:

~~~sql
SELECT i.id, i.status, i.created_at, i.amount
FROM invoices AS i
WHERE i.tenant_id = :verified_tenant_id
  AND i.owner_id = :verified_user_id
  AND i.deleted_at IS NULL
ORDER BY i.created_at DESC, i.id DESC
LIMIT :page_size;
~~~

Hai biến **:verified_tenant_id** và **:verified_user_id** phải đến từ principal hoặc ngữ cảnh server đã xác minh, không từ query string có thể giả mạo. Nếu role cho phép đọc invoice được chia sẻ, query thực tế phải bổ sung quan hệ chia sẻ đúng scope.

**COUNT, facet, search, autocomplete, export và pagination** cũng phải dùng tập đã được cấp quyền; đừng tính **total** trên toàn tenant rồi chỉ lọc items vì metadata có thể làm lộ sự tồn tại của tài nguyên bị ẩn.

## 11. Deep link, refresh và server-side rendering

Một người dùng không nhất thiết đi qua menu. Họ có thể:

- Nhập thẳng URL **/app/invoices/approval**.
- Mở bookmark cũ.
- Nhận một link chia sẻ từ đồng nghiệp.
- Refresh trang đang xem.
- Dùng nhiều tab với active tenant khác nhau.
- Truy cập một route SSR trước khi JavaScript trên client chạy.

**Route guard cần hoạt động với mọi cách điều hướng**, nhưng vẫn chỉ là lớp trình bày. Các API/data loader phía server phải thực hiện authorization độc lập.

### 11.1. Direct navigation

Nếu user thiếu quyền mở màn hình, frontend router có thể hiện trang **Không có quyền** hoặc chuyển về khu vực họ được sử dụng. Không được để route trực tiếp tải dữ liệu nhạy cảm rồi mới ẩn sau khi nhận capability.

### 11.2. SSR và hydration

Với server-side rendering, tránh nhúng toàn bộ dữ liệu riêng tư vào HTML ban đầu khi chưa xác định quyền. Dù component React có ẩn một phần DOM sau hydration, dữ liệu đã nằm trong source HTML hoặc JSON serialized vẫn có thể bị đọc.

Data loader hoặc server component phải kiểm tra session/tenant/action/resource **trước khi đưa dữ liệu vào HTML**. Nếu dùng caching HTML, cấu hình phân vùng theo danh tính/tenant hoặc không cache response riêng tư công khai.

### 11.3. Tab và đổi active tenant

Nếu người dùng chuyển từ T-ALPHA sang T-BETA trong một tab, quyền của màn hình phải được làm mới. Cache UI gắn với T-ALPHA không được dùng để mở nút Approve tại T-BETA. Backend tiếp tục xác thực scope trên mỗi request, bất kể UI đang hiển thị tenant nào.

### 11.4. Code splitting và microfrontend

Tách code theo route giúp giảm payload nhưng **không phải cơ chế bảo mật**. Người dùng có thể tải bundle của một màn hình đã bị ẩn, và các đoạn JavaScript không nên chứa secret hay dữ liệu riêng tư. Microfrontend cũng cần chung hợp đồng action/scope và kiểm tra backend; không thể giả định một module khác đã cấp quyền đúng.

## 12. Thiết kế quyền theo RBAC, ABAC và đối tượng

Một **role** là gói permission tương đối ổn định; những điều kiện động nên được xử lý riêng.

| Yêu cầu | Cách biểu diễn phù hợp | Ví dụ |
|---|---|---|
| Chức năng được sử dụng | RBAC permission | invoice:approve |
| Phạm vi tổ chức | Scoped role/tenant policy | Approver tại T-ALPHA |
| Trạng thái dữ liệu | ABAC | status = pending |
| Người tạo không tự duyệt | ABAC/SoD | subject.id != createdBy |
| Quyền trên một tài liệu | Object-level/ACL/ReBAC | owner, collaborator |
| Dữ liệu mật | ABAC/field policy | clearance >= classification |
| Worker xuất báo cáo | Workload identity + job scope | invoice:export trên job được giao |

**Tránh role explosion:** Không tạo role ApproverInvoice500 hoặc EditorProject10User29 cho từng bản ghi. Role trả lời chức năng; resource attributes và relationship trả lời **đối tượng cụ thể**.

### 12.1. Một màn hình có thể được mở nhưng dữ liệu không có hàng nào

Nếu user có permission invoice:list nhưng không có hóa đơn nào được cấp quyền đọc, trang có thể hiển thị danh sách rỗng. **Danh sách rỗng** không tự chứng minh có lỗi authorization; nó có thể là kết quả đúng của visibility scope.

Ngược lại, nếu user không có permission invoice:list, endpoint list có thể trả 403 thay vì trả [] để không nhầm lẫn về quyền chức năng. Hợp đồng này cần nhất quán giữa backend và UI.

### 12.2. Trường dữ liệu nhạy cảm

Một màn hình Invoice Detail có thể có phần công khai trong tenant và phần ghi chú nội bộ chỉ cho nhóm bảo mật. UI cần biết khi nào hiển thị tab, nhưng **server phải loại bỏ trường nhạy cảm khỏi response** nếu user không có quyền. Không trả full invoice rồi dùng CSS hidden trên frontend.

## 13. Thao tác hàng loạt, export và background jobs

Một màn hình có nhiều nút nhưng hậu quả của các action khác nhau đáng kể.

### 13.1. Export là quyền riêng

**invoice:read** không tương đương **invoice:export**. Một file có thể chứa hàng nghìn invoice, nhiều cột hoặc dữ liệu đã xử lý. Export API phải kiểm tra permission export, visibility của tập dữ liệu và field-level policy; worker tạo file phải xác minh job scope.

Nếu quyền thay đổi trong lúc job chờ, hệ thống cần đặc tả thời điểm re-authorization, giới hạn dữ liệu xuất, thời hạn link download và ai được tải file. Worker token hợp lệ không có nghĩa được xuất mọi invoice.

### 13.2. Bulk action kiểm tra từng item

Nếu client gửi ID các invoice để duyệt hàng loạt, server cần kiểm tra:

- Caller có quyền bulk approve không?
- Mỗi invoice có thuộc tenant và tập được phép không?
- Mỗi invoice có pending và không do caller tạo không?
- Thao tác **atomic all-or-nothing** hay **partial success** được định nghĩa thế nào?
- Kết quả có vô tình tiết lộ ID tồn tại ở tenant khác không?

Không dùng mỗi capability **invoices.approval** để chấp nhận mọi ID từ client.

### 13.3. Job nền là một PEP khác

API tạo job và worker chạy job có thể ở hai thời điểm khác nhau. Cần bảo vệ cả hai, theo nguyên tắc workload identity tối thiểu, quyền của người khởi tạo, phạm vi tenant, các resource ID được phép và chính sách thu hồi.

Một UI có nút Export bị ẩn cũng không ngăn được một job được đưa trực tiếp vào queue nếu worker không tự kiểm tra nguồn tin cậy.

## 14. Quyền thay đổi theo thời gian và cache frontend

Capability của user là dữ liệu **có thể thay đổi**. Nguyên nhân gồm:

- User được gán hoặc bị thu hồi role.
- Role definition được thêm/bớt permission.
- User rời tenant, project hoặc nhóm chia sẻ.
- Resource chuyển từ draft sang approved.
- Admin cập nhật policy Deny hoặc giới hạn mới.
- Token hết hạn, session bị vô hiệu hóa hoặc PDP unavailable.

### 14.1. Đừng coi capability UI là vĩnh viễn

Nếu UI cache capability theo user nhưng quên tenant, người dùng có thể nhìn thấy chức năng của tenant trước đó. Cache cần scope theo **principal, active tenant, policy/permission version** và thời hạn phù hợp.

Một số chiến lược:

- Làm mới capability khi đăng nhập và đổi tenant.
- Re-fetch khi chuyển route nhạy cảm hoặc sau khi gặp 403.
- Invalidate khi nhận sự kiện thay đổi role/policy.
- Dùng TTL ngắn theo mức rủi ro; không coi một TTL chung an toàn cho mọi action.
- Với action nhạy cảm, backend luôn quyết định lại trước thao tác.

Ngay cả capability được ký hoặc cấp từ server vẫn có thể lỗi thời. Nó hỗ trợ UI, không thay thế việc kiểm tra quyền tại thời điểm thao tác.

### 14.2. Mẫu phản ứng khi bị thu hồi quyền

Giả sử Bình đang mở màn hình Approve khi quản trị viên thu hồi role. Frontend có thể còn nút Duyệt đến lần refresh tới. Khi Bình nhấn:

1. API đánh giá role/permission hiện hành và trả **403**.
2. Không có invoice nào bị đổi trạng thái.
3. UI hiển thị thông báo thích hợp, làm mới capability và ẩn/disable nút.
4. Audit ghi nhận quyết định từ chối và phiên bản policy liên quan.

Đây là hành vi an toàn dù UI chưa cập nhật tức thời.

### 14.3. PDP unavailable

Nếu server không tính được capability do PIP/PDP lỗi, frontend nên hiển thị trạng thái tạm thời, không tự bật tất cả màn hình. API nghiệp vụ phải **fail closed**: chỉ thực thi khi có Permit hợp lệ. Có thể trả 503 cho lỗi không thể quyết định và 403 cho Deny thật; đừng nhầm mọi lỗi thành thiếu role.

## 15. 401, 403, 404 và các trạng thái UI

| Tình huống | Hành vi gợi ý | Điều cần đảm bảo |
|---|---|---|
| Chưa đăng nhập, route cần session | Điều hướng đăng nhập; API thường 401 | Không tải dữ liệu riêng tư trước AuthN |
| Đã đăng nhập, thiếu screen capability | Trang Forbidden hoặc điều hướng phù hợp | API vẫn kiểm tra action độc lập |
| Có màn hình, thiếu quyền trên invoice cụ thể | API 403 hoặc 404 theo policy | Không lộ owner/tenant/resource nhạy cảm |
| Không tìm thấy resource | 404 | Phản hồi không làm lộ ID ngoài scope |
| PDP/permission store lỗi | UI error/retry; API có thể 503 | Không cấp Permit từ lỗi |
| Quyền vừa bị thu hồi | Cập nhật capability, vô hiệu hóa action | Không có side effect sau Deny |
| Chưa tải quyền | Loading/skeleton | Không flash dữ liệu nhạy cảm |

Chọn 404 thay 403 để che sự tồn tại resource phải áp dụng nhất quán, kể cả thông báo, metadata và thời gian trả lời khi phù hợp. **Screen-level gating không được tiết lộ vì sao một ID ngoài tenant đang bị ẩn**.

### 15.1. Trải nghiệm dễ hiểu nhưng không rò rỉ

Một màn hình có thể hiển thị “Bạn không có quyền sử dụng chức năng này” thay vì “Tài liệu bí mật X thuộc tenant Y”. Đối với các trường hợp thiếu quyền tác vụ, UI có thể giới thiệu quy trình xin quyền, nhưng yêu cầu cấp quyền phải được xử lý qua policy/approval riêng, không do client tự sửa role.

## 16. Quản trị permission và policy cho màn hình

Permission screen và business action cần có **nguồn sự thật được quản trị**. Nếu mỗi frontend tự hardcode một tập role và mỗi API tự kiểm tra bằng chuỗi khác nhau, việc đổi role dễ gây lệch chính sách.

Một vòng đời quản trị phù hợp:

1. Product xác định use case và màn hình/chức năng mới.
2. Security/owner định nghĩa action, resource type và tenant scope.
3. PAP hoặc hệ thống quản lý policy phát hành định nghĩa permission/role.
4. Frontend cập nhật screen map và test khả năng điều hướng.
5. Backend cập nhật PEP trên các endpoint, worker, export và data queries.
6. CI chạy unit/integration/e2e cho Permit/Deny và dữ liệu.
7. Review tác động Deny → Permit và Permit → Deny.
8. Phát hành có version, quan sát policy drift và audit.
9. Thu hồi quyền cũ và kiểm tra cache hoặc session còn dùng permission lỗi thời.

### 16.1. Permission theo màn hình có thể tạo “hai nguồn sự thật”

Ví dụ frontend hardcode **InvoiceApprover → hiện nút Duyệt**, nhưng backend đổi role name thành **BillingReviewer** hoặc tách permission. Người dùng hợp lệ không thấy nút dù API có thể Permit.

Thiết kế tốt hơn là backend trả **capability theo action/scope**, hoặc frontend dùng danh mục permission có version được kiểm soát. Tuy vậy, việc render theo capability vẫn không phải authorization cuối cùng.

### 16.2. Audit hai loại hoạt động

- **Thay đổi policy/role:** Ai thêm quyền mở màn hình hoặc quyền approve? Version, scope, người duyệt là gì?
- **Quyết định runtime:** Ai gọi action nào trên resource nào trong tenant nào; kết quả Permit/Deny/Indeterminate, policyVersion và requestId?

Không cần log mọi lần menu được render nếu không phục vụ mục tiêu vận hành; đặc biệt không log token, cookie, secret hoặc nội dung nhạy cảm. Những hành động đọc/xuất/duyệt quan trọng cần dấu vết phù hợp chính sách kiểm toán.

## 17. Những lỗi phổ biến khi phân quyền theo màn hình

### Lỗi 1: Ẩn menu là đủ bảo mật

Người dùng không thấy menu “Quản lý thành viên” nhưng gọi thẳng API role assignment và được cập nhật. **Giải pháp:** Backend phải kiểm tra permission và tenant/target role.

### Lỗi 2: Chỉ chặn route

Router trả trang Forbidden nhưng endpoint **GET /api/invoices** vẫn trả dữ liệu. **Giải pháp:** PEP độc lập tại API và data/query layer.

### Lỗi 3: Dùng role thay vì permission/action

Code chỉ cho role Admin mở mọi màn hình, dù Admin chỉ ở tenant khác hoặc không cần chức năng đó. **Giải pháp:** Kiểm tra permission có scope; role là dữ liệu đầu vào.

### Lỗi 4: Tin capability do client gửi

API nhận body **canApprove=true** hoặc role=Approver rồi cho UPDATE. **Giải pháp:** Tính quyết định từ principal, policy và resource tin cậy tại server.

### Lỗi 5: Trả toàn bộ dữ liệu rồi ẩn bằng CSS

Các trường nhạy cảm vẫn có trong network response, SSR HTML hoặc state devtools. **Giải pháp:** Server lọc item, cột và field trước khi trả.

### Lỗi 6: Quên deep link và refresh

Menu được ẩn nhưng nhập URL trực tiếp vẫn render dữ liệu trước khi kiểm tra quyền. **Giải pháp:** Route loader có trạng thái loading/forbidden, server kiểm tra quyền trước dữ liệu.

### Lỗi 7: Quyền bị trộn giữa tenant

Một user có Approver ở T-ALPHA và Viewer ở T-BETA, nhưng UI vẫn hiện nút Approve khi chuyển T-BETA. **Giải pháp:** Gắn capability với active tenant đã được xác minh, làm mới khi đổi tenant; API vẫn chặn.

### Lỗi 8: Quyền theo role không xét object và trạng thái

Approver nhìn thấy nút trên hóa đơn chính mình tạo hoặc hóa đơn đã paid. **Giải pháp:** Có hint theo từng item và quyết định server tại thời điểm approve.

### Lỗi 9: API list an toàn nhưng COUNT/export không an toàn

Danh sách lọc dữ liệu nhưng tổng số, facet và file CSV lộ dữ liệu khác tenant. **Giải pháp:** Áp dụng cùng scope hoặc scope chặt hơn cho mọi đường truy cập.

### Lỗi 10: Cached permission gây false Permit

Role bị thu hồi nhưng UI và API tiếp tục dùng quyền cũ quá thời gian cho phép. **Giải pháp:** Cache invalidation/version, re-authorization tại backend và theo dõi hiệu lực thu hồi.

### Lỗi 11: Đồng nhất UI screen với database permission

Được mở màn hình hóa đơn không có nghĩa database role hoặc user được SQL SELECT mọi row. **Giải pháp:** Tách UI capability, business policy và database privileges/RLS.

### Lỗi 12: Bỏ qua authorization trên worker

Người dùng không có nút Export nhưng vẫn kích hoạt được worker bằng job ID tự tạo. **Giải pháp:** Worker xác minh workload, nguồn job, tenant và phạm vi dữ liệu.

## 18. Ma trận kiểm thử permission theo màn hình

Dữ liệu test gồm hai tenant T-ALPHA/T-BETA, An Viewer, Bình Approver, Chi Exporter và Dũng TenantRoleAdmin. Có Invoice I-101 (T-ALPHA, pending, người khác tạo), I-102 (T-ALPHA, pending, do Bình tạo), I-103 (T-ALPHA, paid), I-201 (T-BETA, pending).

| # | Tình huống | Kỳ vọng |
|---|---|---|
| 1 | User chưa đăng nhập truy cập màn hình hóa đơn | UI chuyển AuthN; API không trả dữ liệu |
| 2 | Viewer T-ALPHA mở danh sách hóa đơn | Menu/route có thể hiển thị |
| 3 | Viewer T-ALPHA mở màn hình Duyệt | Không có capability, UI chặn |
| 4 | Viewer gọi trực tiếp POST approve | Backend Deny, không UPDATE |
| 5 | Approver T-ALPHA mở màn hình Duyệt | UI cho vào theo capability |
| 6 | Approver duyệt I-101 đủ điều kiện | Permit khi policy và trạng thái đều thỏa |
| 7 | Bình cố duyệt I-102 do chính mình tạo | Deny dù màn hình Approve mở |
| 8 | Bình cố duyệt I-103 đã paid | Deny do trạng thái |
| 9 | Bình cố duyệt I-201 của T-BETA | Không vượt tenant, không side effect |
| 10 | Chi Exporter thấy chức năng export | Có theo policy role T-ALPHA |
| 11 | An Viewer cố gọi trực tiếp API export | 403, không tạo file |
| 12 | Exporter gửi filter lấy hóa đơn ngoài tenant | Không xuất resource trái phép |
| 13 | Dũng Admin T-BETA mở màn hình thành viên T-BETA | Có thể mở theo permission |
| 14 | Dũng cố gán role tại T-ALPHA | Deny |
| 15 | Dũng cố gán GlobalAdmin | Deny trừ khi có policy đặc biệt đã duyệt |
| 16 | User tự chỉnh actions trong capability JSON | Không ảnh hưởng authorization API |
| 17 | User giả header X-Role: Approver | Backend bỏ qua giả mạo |
| 18 | User nhập deep link vào route bị cấm | UI chặn, API không lộ dữ liệu |
| 19 | Reload/refresh route có dữ liệu riêng tư | Không flash SSR/data trước xác minh quyền |
| 20 | Menu ẩn nhưng client tải JS chunk của màn hình | Chunk không chứa secret/dữ liệu riêng tư |
| 21 | User chuyển T-ALPHA sang T-BETA | Capability được làm mới, không trộn quyền |
| 22 | User mở hai tab khác tenant | API vẫn kiểm tra đúng tenant của mỗi request |
| 23 | Approver bị thu hồi role khi đang mở trang | API Deny, UI cập nhật capability |
| 24 | Role definition thay đổi permission | Menu/action phản ánh version mới khi cập nhật |
| 25 | PDP hoặc role store không hoạt động | Không tự bật màn hình/action nhạy cảm |
| 26 | GET list có tài liệu user không được đọc | Chỉ trả item theo visibility scope |
| 27 | COUNT/facet/search theo bộ lọc | Không tiết lộ số liệu ngoài phạm vi |
| 28 | UI không hiển thị trường confidential | API cũng không trả trường chưa được phép |
| 29 | GraphQL mutation gọi action không qua REST route | Cùng policy được thực thi |
| 30 | Worker xử lý job xuất chưa có Permit hợp lệ | Không tạo file dữ liệu |
| 31 | Bulk approve chứa một ID T-BETA | Không sửa ID trái phép |
| 32 | Nút Approve hiện do hint cũ nhưng invoice đã paid | API vẫn Deny/Conflict đúng hợp đồng |
| 33 | UI hiển thị 403 do chưa tải capability xong | Test phát hiện nhầm loading và forbidden |
| 34 | API trả 403 nhưng DB đã UPDATE | Test thất bại, phải không side effect |
| 35 | Audit lần gán/thu hồi role | Có actor, target, role, scope, thời điểm |
| 36 | Audit lần bị từ chối approve cross-tenant | Có decision/reason nội bộ, không lộ dữ liệu cho caller |

### 18.1. Kiểm thử hai chiều

Đừng chỉ test **user không thấy nút**. Với mỗi action nhạy cảm, hãy test cả hai mặt:

1. **Frontend:** Menu, route, tab, nút và trạng thái loading/error có đúng không?
2. **Backend:** Gửi HTTP trực tiếp với cùng principal, kể cả khi UI không có nút; API có thực sự Deny và không có side effect không?

Với resource-level permission, chạy thêm bộ test theo owner khác, trạng thái khác, tenant khác, thuộc tính thiếu và policy thay đổi giữa các request.

~~~text
principal      screen              action             target         expected
Viewer T-A     invoices.list       invoice:list       T-ALPHA        Allowed within scope
Viewer T-A     invoices.approval   invoice:approve    I-101          Deny
Approver T-A   invoices.approval   invoice:approve    I-101          Permit if eligible
Approver T-A   invoices.approval   invoice:approve    I-102 self     Deny
Approver T-A   invoices.approval   invoice:approve    I-201 T-BETA   Deny
Exporter T-A   reports.export      invoice:export     T-ALPHA set    Permit within scope
Admin T-B      settings.members    role:assign        T-ALPHA        Deny
~~~

Những kỳ vọng này thuộc chính sách giả định; trong sản phẩm thật phải thay bằng permission và giới hạn dữ liệu đã được phê duyệt.

## 19. Bài tập tình huống

Một SaaS đa tenant định nghĩa role:

- Viewer: invoice:list, invoice:read.
- Approver: Viewer + invoice:approve.
- Exporter: Viewer + invoice:export.
- TenantAdmin: member:list, role:assign:tenant.

Frontend có mã tương tự:

~~~ts
function showApprove(user: { roles: string[] }) {
  return user.roles.includes("Approver");
}

if (showApprove(currentUser)) {
  renderApproveButton();
}
~~~

Backend hiện xử lý **POST /api/invoices/:id/approve** bằng cách kiểm tra token còn hạn, sau đó cập nhật invoice. Nó không kiểm tra permission, tenant, trạng thái hoặc người tạo.

**Yêu cầu:**

1. Chỉ ra ít nhất sáu lỗi hoặc rủi ro của thiết kế.
2. Thiết kế permission map cho menu và API.
3. Mô tả bước kiểm tra đúng khi Approver của T-ALPHA duyệt invoice.
4. Đề xuất cách cập nhật UI nếu role bị thu hồi trong lúc user đang mở trang.
5. Viết tối thiểu năm test, gồm direct HTTP, cross-tenant và self-approval.
6. Giải thích vì sao hide button không thay thế authorization, ngay cả khi role đến từ JWT đã ký.

### Gợi ý lời giải

1. Rủi ro: so role không theo tenant; không kiểm tra action trong backend; không kiểm tra invoice tenant; không kiểm tra status; không cấm tự duyệt; có thể gọi HTTP trực tiếp; thiếu audit; dữ liệu/role có thể lỗi thời.
2. Menu Approve dựa trên capability **invoice:approve** trong active tenant. API approve thực hiện policy **invoice:approve** trên Invoice cụ thể. Các màn hình list/export/role manager có permission riêng.
3. Xác thực principal, xác minh membership tenant, lấy invoice đúng tenant từ DB, đánh giá role permission, kiểm tra trạng thái pending, creator khác subject và mọi rule Deny, sau đó mới UPDATE có điều kiện và ghi audit.
4. Re-fetch capability khi phát hiện policy/role version đổi hoặc nhận 403; ẩn/disable nút. Backend luôn từ chối action sau thu hồi quyền theo hợp đồng hiệu lực.
5. Test Viewer gọi trực tiếp approve phải 403; Approver tự duyệt phải Deny; Approver T-ALPHA duyệt invoice T-BETA phải Deny/404; invoice paid phải bị chặn; khi PDP unavailable không được UPDATE; export không được sinh file ngoài phạm vi.
6. Token hợp lệ giúp xác thực các claim trong phạm vi issuer/expiry, không chứng minh quyền nghiệp vụ hiện hành trên resource. Client có thể bỏ qua giao diện, còn role/capability có thể đã bị thu hồi.

## 20. Checklist triển khai permission theo màn hình

- [ ] Xác định màn hình, tab, nút và action nghiệp vụ tương ứng.
- [ ] Phân biệt rõ quyền navigation/route với business action và data authorization.
- [ ] Có permission map từ screen → API/worker → resource → scope.
- [ ] Role RBAC có scope tenant/project rõ, không tin role do client tự khai báo.
- [ ] Quyền cấp đối tượng/ABAC kiểm tra owner, trạng thái, classification và quan hệ khi cần.
- [ ] Backend thực thi mọi action nhạy cảm dù frontend đã ẩn nút hay chặn route.
- [ ] Dữ liệu được lọc ở server trước khi gửi, kể cả field, list/count/search và export.
- [ ] Direct URL, refresh, SSR và GraphQL không bỏ qua chính sách.
- [ ] Capability API được server tính, chỉ dùng làm UX hint, gắn đúng tenant/version.
- [ ] UI phân biệt Loading, Forbidden, Unavailable và Allowed; không flash dữ liệu nhạy cảm.
- [ ] Nút action theo item chỉ là gợi ý, backend vẫn re-authorize khi thực hiện.
- [ ] Worker, job export và bulk actions có kiểm tra quyền phù hợp.
- [ ] Cache, session và capability được làm mới khi đổi tenant, role hoặc policy.
- [ ] Khi PDP/PIP lỗi hoặc không có Permit, PEP fail closed và không có side effect.
- [ ] 401/403/404/503 được dùng nhất quán, không lộ dữ liệu ngoài phạm vi.
- [ ] Role/policy có review/version/audit; người quản trị cũng bị giới hạn scope.
- [ ] Có test cả UX và direct API, cùng tenant/khác tenant, self-approval và revoke.
- [ ] Mọi ca Deny được xác minh bằng trạng thái dữ liệu và log, không chỉ status code.

## Ghi nhớ

**Permission theo màn hình giúp người dùng thấy đúng chức năng nhưng không tự bảo vệ tài nguyên.** Một thiết kế tốt tách **menu visibility**, **route access**, **action availability** và **authorization trên dữ liệu**, ánh xạ rõ screen–permission–API–resource. Frontend chỉ dùng capability để điều hướng và hiển thị; **server phải quyết định Permit/Deny theo subject, action, resource và context** trên mỗi đường truy cập. Kết hợp RBAC theo tenant với ABAC/quyền từng đối tượng, fail closed khi thiếu quyết định, audit và kiểm thử HTTP trực tiếp để đảm bảo việc ẩn giao diện không che lấp lỗ hổng phân quyền.
