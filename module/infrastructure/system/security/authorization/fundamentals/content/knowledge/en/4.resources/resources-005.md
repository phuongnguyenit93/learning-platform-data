# Resource sensitivity: độ nhạy cảm của tài nguyên trong phân quyền

Một hệ thống quản trị nhân sự cho phép quản lý xem hồ sơ nhân viên trong phòng ban. Hồ sơ có tên, email công việc, mức lương và thông tin kỷ luật. Nếu chỉ kiểm tra quyền `employee.read` trên cả hồ sơ, hệ thống có thể vô tình trả về **mức lương** và **thông tin kỷ luật** cho người chỉ cần xem tên và email để phân công công việc.

Đây là vấn đề về **resource sensitivity** — mức độ nhạy cảm của tài nguyên hoặc thông tin chứa trong tài nguyên. Tính nhạy cảm cho biết hậu quả có thể xảy ra khi dữ liệu bị đọc, thay đổi, sao chép, công bố hoặc xóa trái phép. Nó là một **thuộc tính đầu vào cho quyết định authorization**, không tự động thay thế quyền của người dùng.

Trong mô hình phân quyền:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Hệ thống cần kiểm tra **ai** thực hiện action, **được phép thao tác nào**, **trên đúng resource nào**, và **các điều kiện hiện tại** (tenant, vai trò, độ nhạy cảm, mục đích sử dụng, trạng thái, quyền trên đối tượng...). Authentication chỉ xác minh danh tính; một người đăng nhập thành công vẫn có thể bị DENY đối với tài nguyên nhạy cảm.

## 1. Độ nhạy cảm là gì và khác quyền truy cập ra sao?

Độ nhạy cảm thường được thể hiện bằng **nhãn phân loại** (*classification label*) hoặc tập thuộc tính mô tả rủi ro. Tổ chức tự định nghĩa thang phân loại, chẳng hạn:

| Nhãn minh họa | Loại dữ liệu điển hình | Tác động nếu lộ hoặc bị sửa trái phép | Biện pháp phân quyền gợi ý |
| --- | --- | --- | --- |
| `public` | Tài liệu đã được phép công bố | Thường thấp hơn những nhóm còn lại | Vẫn kiểm soát action sửa, xóa và công bố |
| `internal` | Hướng dẫn vận hành nội bộ | Có thể ảnh hưởng hoạt động hoặc uy tín | Giới hạn người dùng có quan hệ hợp lệ với tổ chức |
| `confidential` | Giá bán nội bộ, hợp đồng chưa công bố | Thiệt hại kinh doanh, rò rỉ thông tin | Vai trò và phạm vi cụ thể; kiểm soát export/share chặt hơn |
| `restricted` | Thông tin nhân sự rất nhạy cảm, khóa bí mật hoặc dữ liệu đặc biệt hạn chế | Rủi ro pháp lý, bảo mật hoặc tổn hại lớn | Quyền rõ ràng, mục đích hợp lệ, kiểm soát truy xuất và kiểm toán nghiêm ngặt |

Đây **không phải bộ nhãn phổ quát**: doanh nghiệp có thể dùng tên, số cấp và tiêu chí khác. Hãy dựa vào chính sách phân loại do tổ chức ban hành, thay vì tự đặt mức rủi ro bằng suy đoán của lập trình viên.

Phân biệt ba khái niệm:

- **Sensitivity / classification:** tài nguyên cần được bảo vệ ở mức nào, dựa trên nội dung và tác động.
- **Permission / grant:** chủ thể đã được cấp quyền action nào, trên phạm vi nào.
- **Authorization decision:** trong yêu cầu cụ thể, tất cả điều kiện từ permission, classification, resource và context có đủ để ALLOW hay không.

Ví dụ, một hợp đồng có nhãn `confidential`. Nhãn này **không tự nói ai được phép đọc**. Chính sách có thể yêu cầu người đó là thành viên tenant chứa hợp đồng, có `contract.read`, thuộc nhóm dự án và có quyền với mức phân loại đó. Ngược lại, hợp đồng được gắn `public` cũng không tự cho mọi tài khoản trên Internet quyền cập nhật hay xóa nó.

## 2. Xác định tài nguyên nào cần gắn độ nhạy cảm

Resource không nhất thiết là một hàng dữ liệu trong database. Nó có thể là:

| Cấp tài nguyên | Ví dụ | Điều dễ bỏ sót |
| --- | --- | --- |
| **Toàn đối tượng** | Hồ sơ nhân viên `employee:E-17` | Quyền trên E-17 không suy ra quyền trên E-18 |
| **Trường / thuộc tính** | `salary`, `disciplinaryNote` trong E-17 | Người được xem hồ sơ chưa chắc được xem mọi trường |
| **Tài liệu đính kèm** | PDF hợp đồng, ảnh giấy tờ | File có thể nhạy cảm hơn bản ghi cha |
| **Tập hợp / danh sách** | Danh sách toàn bộ nhân viên một tenant | Tổng hợp nhiều bản ghi có thể tạo rủi ro mới |
| **Kết quả tìm kiếm / thống kê** | Số nhân viên theo mức lương, nhóm bệnh án | Kết quả có thể tiết lộ thông tin dù không chứa bản ghi gốc |
| **Bản sao / dữ liệu dẫn xuất** | CSV export, cache, bản PDF, snapshot | Bản sao cũng phải có chính sách bảo vệ phù hợp |
| **Metadata / quan hệ** | Tên file, người sở hữu, nhãn dự án, đường dẫn lưu trữ | Chỉ riêng tên hoặc quan hệ cũng có thể làm lộ dữ liệu |

Vì vậy, `employee.read` trên một hồ sơ chỉ là **điểm bắt đầu**. Với hồ sơ có nhiều mức nhạy cảm, hệ thống còn cần chính sách cấp trường, ẩn/mask dữ liệu hoặc một action riêng để đọc tập thuộc tính nhạy cảm.

Ví dụ:

```json
{
  "id": "E-17",
  "tenantId": "tenant-A",
  "name": "Nguyen Van A",
  "workEmail": "a@example.test",
  "salary": 42000000,
  "disciplinaryNote": "..."
}
```

Giả định tổ chức phân loại `name` và `workEmail` là `internal`, `salary` là `confidential`, còn `disciplinaryNote` là `restricted`. Người có quyền xem thông tin công việc không nên nhận toàn bộ JSON trên. Metadata độ nhạy cảm cần được lưu và quản lý ở **phía đáng tin cậy**; không thể tin nhãn do client gửi rồi tự chọn phần dữ liệu có thể đọc.

### Độ nhạy cảm không chỉ là bí mật

Đừng đánh giá sensitivity chỉ từ khả năng **đọc lộ**. Hãy xem xét cả:

1. **Confidentiality:** rủi ro khi người không có quyền đọc hoặc xuất thông tin.
2. **Integrity:** hậu quả khi dữ liệu bị sửa, phê duyệt hoặc gắn nhãn sai.
3. **Availability:** tác động khi tài nguyên bị xóa, khóa hoặc làm gián đoạn truy cập.

Một cấu hình phân quyền hệ thống có thể không chứa dữ liệu cá nhân nhưng cực kỳ nhạy cảm với action `policy.update`, vì thay đổi sai có thể mở quyền cho hàng nghìn tài khoản. Bởi vậy **độ nhạy cảm của tài nguyên cần được kết hợp với loại action**, không coi đó là một phép so sánh nhãn duy nhất cho mọi thao tác.

## 3. Kết hợp RBAC, ABAC và quyền cấp đối tượng với sensitivity

Xét ứng dụng quản lý báo cáo của nhiều tenant. Mỗi báo cáo có `tenantId`, `ownerId`, `classification` và `state`. Người dùng có vai trò và mức dữ liệu được phép xử lý trong **tenant đang xét**.

Một ma trận RBAC cơ sở có thể là:

| Action | viewer | analyst | compliance |
| --- | :---: | :---: | :---: |
| `report.read` | ✓ | ✓ | ✓ |
| `report.update` | — | ✓ | — |
| `report.export` | — | ✓ | ✓ |
| `report.classify` | — | — | ✓ |

Ma trận này **chưa đủ** để cấp quyền. Các điều kiện ABAC, cấp đối tượng và tenant có thể yêu cầu:

- Membership phải còn hiệu lực và thuộc đúng `report.tenantId`.
- Chủ thể phải được truy cập **đúng báo cáo** theo ownership, dự án được chia sẻ hoặc phạm vi tổ chức.
- Mức nhạy cảm của báo cáo không vượt quá cấp được phép xử lý của chủ thể **cho action đó**.
- Action `report.export` phải được cho phép riêng, đúng mục đích sử dụng và không bị chính sách chống rò rỉ chặn.
- Action `report.classify` chỉ dành cho chủ thể được phép quản lý phân loại; đặc biệt, **hạ độ nhạy cảm** có thể cần phê duyệt bổ sung.
- Tài nguyên đang ở trạng thái phù hợp. Ví dụ, `report.update` chỉ cho phép khi `state = draft`.

Sự kết hợp có thể hình dung:

```mermaid
flowchart TD
    A["Yêu cầu: subject + action + resource + context"] --> B{"Danh tính và membership hợp lệ?"}
    B -- "Không" --> X["DENY / không thực thi"]
    B -- "Có" --> C{"Đúng tenant và được phép trên đối tượng?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Có quyền với action?"}
    D -- "Không" --> X
    D -- "Có" --> E{"Chính sách sensitivity cho phép?"}
    E -- "Không / không xác định" --> X
    E -- "Có" --> F{"Các điều kiện ngữ cảnh khác hợp lệ?"}
    F -- "Không" --> X
    F -- "Có" --> G["ALLOW"]
```

**Không dùng vai trò `admin` như đường tắt mặc định vượt mọi sensitivity.** Một admin tenant A không mặc nhiên có quyền với tài nguyên tenant B; thậm chí admin A có thể không đủ quyền đọc dữ liệu nhân sự `restricted`. Nếu sản phẩm cần quyền đặc biệt, phải mô tả rõ phạm vi, điều kiện, quy trình và nhật ký kiểm toán.

### Tenant isolation và sensitivity là hai lớp kiểm soát khác nhau

Giả sử báo cáo R-9 thuộc tenant B, có nhãn `internal`. Lan thuộc tenant A và có quyền xem dữ liệu `restricted` trong **tenant A**. Lan vẫn phải bị **DENY** khi đọc R-9: cấp nhạy cảm cao không cho phép vượt qua ranh giới tenant.

Tương tự, một nhân viên tenant A biết ID của hồ sơ nhân sự E-17 trong cùng tenant cũng chưa chắc được đọc `salary`: quyền theo tenant và quyền đọc trường nhạy cảm là các điều kiện **độc lập**.

## 4. Sensitivity thay đổi quyết định theo action như thế nào?

Một tài nguyên được xem là “đọc được” không có nghĩa nó “xuất được”, “chia sẻ được” hoặc “sửa được”.

| Action | Kiểm soát độ nhạy cảm thường cần xem xét | Ví dụ |
| --- | --- | --- |
| `resource.read` | Quyền xem đối tượng và cấp dữ liệu; field masking | Đọc hồ sơ nhưng ẩn trường lương |
| `resource.list` / `search` | Giới hạn kết quả, trường trả về, filter và số lượng lộ ra | Không thấy tên báo cáo `restricted` ngoài quyền |
| `resource.export` | Phạm vi toàn tập dữ liệu, mức nhạy cảm từng bản ghi, mục đích, kênh đưa dữ liệu ra ngoài | Được xem trên màn hình nhưng không được tải CSV |
| `resource.share` | Đối tượng nhận quyền, tenant đích, thời hạn và độ nhạy cảm | Không chia sẻ báo cáo `restricted` qua liên kết công khai |
| `resource.update` | Các trường được đổi và hậu quả đối với tính toàn vẹn | Được sửa tiêu đề nhưng không sửa mức phân loại |
| `resource.delete` | Độ quan trọng của dữ liệu, chính sách giữ lại và phê duyệt | Không tự xóa hồ sơ kiểm toán |
| `resource.classify` | Quyền gán / nâng / hạ nhãn, người phê duyệt, dấu vết | Không hạ từ `restricted` xuống `public` để lách policy |
| `resource.aggregate` | Khả năng suy ra dữ liệu nhạy cảm từ kết quả | Thống kê một nhóm quá nhỏ có thể làm lộ thông tin cá nhân |

**Sensitivity không phải chỉ là một “mức clearance”.** Một chuyên viên có thể được đọc `restricted` để điều tra, nhưng không được sửa, xuất, chia sẻ hoặc hạ nhãn dữ liệu đó. Chính sách phải liên kết mức nhạy cảm với **action, resource và context**.

## 5. Độ nhạy cảm cấp trường, kế thừa và dữ liệu dẫn xuất

### Quyền trên trường và nguyên tắc data minimization

Khi hồ sơ gồm nhiều mức nhạy cảm, API có thể:

- Trả về **chỉ những trường** người gọi được đọc.
- Trả về giá trị đã mask nếu nghiệp vụ chấp nhận, ví dụ `salaryRange` thay cho `salary` chính xác.
- Tách endpoint và action nhạy cảm: `employee.read` để xem hồ sơ cơ bản, `employee.salary.read` để xem lương.

Những cơ chế đó cần nhất quán trong REST, GraphQL, tìm kiếm, báo cáo, export và các tác vụ nền. Việc frontend ẩn một trường sau khi backend đã gửi toàn bộ JSON **không bảo vệ dữ liệu**.

Ví dụ kết quả được phép trả về cho người chỉ có quyền xem trường `internal`:

```json
{
  "id": "E-17",
  "name": "Nguyen Van A",
  "workEmail": "a@example.test"
}
```

Cần thiết kế hợp đồng API rõ ràng: trường bị bỏ, được mask hay trả lỗi, để client phân biệt “không có giá trị” với “không được phép biết giá trị”. Tránh tiết lộ trường nhạy cảm qua validation error, diff, log, webhook hoặc lịch sử sửa đổi.

### Tài nguyên con và bản sao

Với tài liệu cha `confidential`, đính kèm con không nên tự được hạ xuống `public` chỉ vì thiếu nhãn. Một chính sách phổ biến là **kế thừa mức bảo vệ tối thiểu từ tài nguyên cha**, rồi nâng nếu nội dung con nhạy cảm hơn. Tuy nhiên cần định nghĩa rõ quy tắc kế thừa cho mỗi loại tài nguyên.

Ví dụ:

```text
Project P-8                    classification: internal
  ├─ Report R-2                classification: confidential
  └─ Attachment A-5           classification: restricted
```

Nếu export cả Project P-8 kèm các file con, không thể xét riêng nhãn `internal` của dự án rồi cho tải toàn bộ. Phải kiểm tra quyền và độ nhạy cảm của **mọi thành phần thực sự xuất ra**. Nếu một phần tử không được phép, chính sách phải xác định từ chối toàn bộ export hay bỏ phần tử ấy một cách rõ ràng, tránh tạo bản xuất thiếu dữ liệu nhưng khiến người dùng tin là đầy đủ.

### Tập hợp dữ liệu và suy luận nhạy cảm

Gộp nhiều bản ghi `internal` không bảo đảm kết quả vẫn chỉ ở mức `internal`. Một tập hợp lớn các mẩu thông tin tưởng chừng ít nhạy cảm có thể tiết lộ quan hệ kinh doanh, hành vi hoặc danh tính. Ngược lại, dữ liệu đã tổng hợp đủ an toàn có thể được công bố theo chính sách riêng nếu được đánh giá rủi ro.

Vì vậy, **nhãn đầu ra phải được đánh giá theo nội dung thực tế và nguy cơ suy diễn**, không chỉ lấy nhãn nhỏ nhất hoặc lớn nhất một cách máy móc. Các cơ chế phù hợp có thể gồm ngưỡng kích thước nhóm, giới hạn truy vấn, khử định danh có kiểm chứng, ẩn số lượng hoặc yêu cầu phê duyệt.

## 6. Ví dụ triển khai chính sách trong TypeScript

Giả sử hệ thống có bốn nhãn như bảng ở trên. Quy tắc ví dụ:

1. Chủ thể phải có membership đang hoạt động trong tenant của tài nguyên.
2. Có quyền theo vai trò **và** quyền đối tượng.
3. Mức dữ liệu tối đa được đọc hoặc xử lý phải đáp ứng nhãn tài nguyên.
4. `report.export` đối với `restricted` luôn bị chặn theo chính sách ví dụ.
5. `report.classify` là action đặc biệt; để **hạ nhãn** còn cần quy trình phê duyệt riêng.

```ts
type Sensitivity = "public" | "internal" | "confidential" | "restricted";
type Action = "report.read" | "report.update" | "report.export";
type Role = "viewer" | "analyst" | "compliance";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  maxReadableSensitivity: Sensitivity;
};

type Report = {
  id: string;
  tenantId: string;
  classification: Sensitivity;
  state: "draft" | "published" | "archived";
};

type RequestContext = {
  // Lấy từ nguồn xác minh phía server, không tin dữ liệu tự khai.
  objectAccessVerified: boolean;
  exportPurposeApproved: boolean;
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const level: Record<Sensitivity, number> = {
  public: 0,
  internal: 1,
  confidential: 2,
  restricted: 3,
};

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.update", "report.export"]),
  compliance: new Set(["report.read", "report.export"]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeReport(
  member: Membership | null,
  action: Action,
  report: Report | null,
  context: RequestContext,
): Decision {
  if (!member || !member.active) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (!report) return deny("RESOURCE_NOT_AVAILABLE");

  if (member.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!context.objectAccessVerified) {
    return deny("OBJECT_ACCESS_DENIED");
  }
  if (!roleGrants[member.role].has(action)) {
    return deny("ACTION_NOT_GRANTED");
  }
  if (level[member.maxReadableSensitivity] < level[report.classification]) {
    return deny("SENSITIVITY_EXCEEDS_GRANT");
  }

  if (action === "report.update" && report.state !== "draft") {
    return deny("REPORT_NOT_EDITABLE");
  }
  if (action === "report.export") {
    if (report.classification === "restricted") {
      return deny("EXPORT_RESTRICTED");
    }
    if (!context.exportPurposeApproved) {
      return deny("EXPORT_PURPOSE_NOT_APPROVED");
    }
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Đây là **policy minh họa**: `maxReadableSensitivity` chỉ nên được cấp theo vai trò và quy trình tin cậy, và không phải điều kiện chung duy nhất cho mọi action trong mọi sản phẩm. API thực tế còn phải xác thực session/token, nạp membership, nhãn resource và bằng chứng quyền đối tượng từ server; kiểm tra dữ liệu đầu vào, xác định các action hợp lệ và xử lý lỗi khi policy không thể đánh giá.

Trong ví dụ, **không có action `report.classify`** trong tập được cấp quyền cho handler này. Việc đổi nhãn cần endpoint và chính sách riêng; không được cho phép thay `classification` qua `report.update` với mass assignment.

### Đọc trường nhạy cảm

Nếu bản ghi chứa trường `salary` nhạy cảm hơn nhãn chính của bản ghi, kiểm tra `authorizeReport(..., "report.read", ...)` chưa đủ. Khi trả các trường, cần áp dụng nhãn của **từng trường** từ metadata tin cậy:

```ts
type FieldPolicy = { key: string; classification: Sensitivity };

function visibleFields(
  fieldPolicies: ReadonlyArray<FieldPolicy>,
  member: Membership,
): string[] {
  return fieldPolicies
    .filter((field) =>
      level[field.classification] <= level[member.maxReadableSensitivity]
    )
    .map((field) => field.key);
}
```

Hàm `visibleFields` chỉ là bộ lọc **sau khi kiểm tra quyền đọc đối tượng**; đừng gọi riêng nó để bỏ qua kiểm tra tenant, role và quyền trên resource. Nếu quyền xem một trường còn phụ thuộc action riêng, mục đích hoặc ownership, hãy thêm các điều kiện ấy vào policy của trường.

Ví dụ:

```text
Subject: Lan, analyst tại tenant A, cấp confidential
Resource: R-17 thuộc A, classification confidential
Action: report.read
Object access: hợp lệ
=> ALLOW

Cùng subject, cùng R-17, action: report.export
Export purpose: chưa được phê duyệt
=> DENY

Lan đọc R-19 thuộc tenant B, classification internal
=> DENY vì sai tenant, dù cấp confidential cao hơn internal

Lan đọc R-20 thuộc tenant A, classification restricted
=> DENY vì vượt cấp đã được cấp
```

## 7. Thực thi chính sách sensitivity ở server

**Policy decision point** (PDP) trả quyết định; **policy enforcement point** (PEP) tại server phải thực thi quyết định trước khi đọc, thay đổi hoặc phát dữ liệu.

Một luồng đọc tài nguyên có thể là:

```text
1. Xác thực người dùng/service.
2. Nạp membership có hiệu lực trong tenant được yêu cầu.
3. Truy vấn resource với điều kiện tenant và phạm vi phù hợp.
4. Nạp classification/metadata và quyền trên đối tượng từ nguồn tin cậy.
5. Đánh giá action + resource sensitivity + context.
6. DENY thì dừng; ALLOW thì áp dụng policy ở cấp trường và trả dữ liệu tối thiểu.
7. Ghi log kiểm toán phù hợp, không ghi giá trị dữ liệu nhạy cảm.
```

Một số điểm dễ bỏ sót:

- **List/search:** lọc ngay tại truy vấn hoặc áp dụng cơ chế tương đương an toàn trước khi trả kết quả, phân trang, faceted count và autocomplete. Không tải toàn bộ dữ liệu rồi chỉ ẩn dòng bị cấm ở trình duyệt.
- **Export:** đánh giá action export và **toàn bộ tập dữ liệu** được đưa vào CSV/PDF/ZIP; bảo vệ cả URL tải file, object storage và thời hạn truy cập bản xuất.
- **GraphQL/field resolver:** một truy vấn có thể yêu cầu trường nhạy cảm dù endpoint chung đã được cho phép; kiểm tra tại trường hoặc lớp truy xuất dữ liệu.
- **Bulk operation:** kiểm tra từng resource hoặc truy vấn có ràng buộc quyền bảo đảm; xác định rõ từ chối toàn bộ hay cho phép từng phần.
- **Background job:** lưu subject, tenant, action, phạm vi và căn cứ ủy quyền để worker kiểm tra ở thời điểm thực thi thích hợp. Không mặc định worker có đặc quyền bỏ qua policy.
- **Caching:** khóa cache và quyền đọc cache cần phân biệt tenant, chủ thể, phạm vi và chính sách. Không cho người có quyền thấp nhận payload nhạy cảm đã cache cho người có quyền cao.
- **Signed URL/download:** bảo vệ bước cấp URL lẫn việc URL có thể được chia sẻ, sử dụng lại hoặc tồn tại sau lúc quyền bị thu hồi.

Với nhãn hoặc membership có thể thay đổi trong lúc xử lý, cần kiểm tra tính nhất quán của dữ liệu ở thời điểm thao tác (giao dịch, version/etag, điều kiện ở lệnh ghi, hoặc cơ chế đồng bộ phù hợp). Quyết định ALLOW trên nhãn cũ không nên cho phép hành động trái với chính sách trên nhãn mới.

## 8. Quản lý vòng đời nhãn và thay đổi classification

Độ nhạy cảm là **dữ liệu chính sách được quản trị**, không chỉ là một cột do bất kỳ người dùng nào sửa được.

Quy trình thường bao gồm:

1. **Gán nhãn khi tạo:** lấy từ loại tài nguyên, chính sách tổ chức và đầu vào đã kiểm chứng. Nếu chưa xác định được, áp dụng quy tắc mặc định an toàn thay vì tự coi là `public`.
2. **Kế thừa và nâng nhãn:** xác định trường hợp nhãn cha, trường con hoặc nội dung đính kèm phải được kế thừa hay nâng.
3. **Duyệt thay đổi nhãn:** đặc biệt việc *hạ* từ `restricted` xuống `internal` cần người đủ thẩm quyền và lý do rõ ràng.
4. **Áp dụng trên bản sao:** cập nhật policy cho bản xuất, cache, chỉ mục tìm kiếm, data warehouse và tích hợp khi phù hợp.
5. **Thu hồi hoặc đánh giá lại:** khi người dùng đổi vai trò, tài nguyên đổi tenant/chủ sở hữu hoặc được nâng mức nhạy cảm, các quyền và bản cấp phép cũ có thể cần đánh giá lại.
6. **Ghi phiên bản:** lưu dấu thay đổi classification, người thực hiện, thời điểm, lý do và phê duyệt để truy vết.

Ví dụ rủi ro **hạ nhãn để vượt quyền**:

```text
1. Hợp đồng C-20 mang nhãn restricted.
2. Tài khoản được quyền contract.update nhưng không có contract.export.
3. Tài khoản gửi PATCH đổi classification sang public.
4. Một API export tin nhãn mới và trả hợp đồng.
```

Nếu `contract.update` vô tình cho sửa `classification`, toàn bộ cơ chế kiểm soát sensitivity bị vô hiệu hóa. Cần tách action `contract.classify`, kiểm tra thẩm quyền, phạm vi, luồng phê duyệt và các trường được phép cập nhật bằng allowlist ở server.

## 9. Kiểm thử quyền với nhiều mức nhạy cảm

Một tập kiểm thử tốt phải thay đổi **từng yếu tố** trong `subject, action, resource, context`, không chỉ role.

| Trường hợp | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Đọc hợp lệ | Analyst A, có quyền R-17, cấp confidential, R-17 confidential tại A | **ALLOW** |
| Vượt nhãn | Analyst A cấp confidential đọc R-18 restricted tại A | **DENY** |
| Vượt tenant | Analyst A đọc R-19 internal tại B | **DENY** |
| Thiếu quyền đối tượng | Analyst A đọc R-20 internal tại A nhưng ngoài phạm vi được chia sẻ | **DENY** |
| Action khác | Analyst A được đọc R-17 nhưng không có phê duyệt mục đích export | **DENY export** |
| Trường nhạy cảm | Người đọc được hồ sơ nhân sự internal yêu cầu trường salary confidential | **Không trả salary** nếu thiếu quyền trường |
| Danh sách / search | Tìm kiếm có cả R-17 và tài liệu restricted ngoài quyền | **Không lộ bản ghi hay metadata cấm** |
| Bản xuất hỗn hợp | Export chứa tài nguyên được phép và tài nguyên restricted bị cấm | **Không phát dữ liệu trái quyền**; xử lý lô theo policy |
| Sửa nhãn | Editor cố PATCH `classification=public` | **DENY** nếu thiếu quyền classify |
| Trạng thái thay đổi | R-17 được nâng nhãn trong lúc job đang xử lý | **Đánh giá lại / kiểm soát nhất quán** trước thao tác nhạy cảm |
| Không có nhãn | API không tải được classification | **Không thực thi**; báo lỗi đánh giá phù hợp |
| Cache | Viewer yêu cầu tài nguyên vừa được admin đọc | **Không nhận bản cache dành cho quyền cao hơn** |

Kiểm thử nên đi qua **API thực** cùng các đường truy cập như list/search, export, tải đính kèm và worker, ngoài unit test của hàm policy. Đặc biệt xác minh rằng khi bị từ chối, hệ thống không trả về dữ liệu nhạy cảm qua body, header, tên file, thông báo lỗi, log, thông báo, event hoặc phản hồi về số lượng.

### Audit và giám sát

Một quyết định liên quan sensitivity có thể ghi:

```json
{
  "actorId": "user-42",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-17",
  "classification": "confidential",
  "decision": "DENY",
  "reasonCode": "EXPORT_PURPOSE_NOT_APPROVED",
  "policyVersion": "v3",
  "correlationId": "req-784"
}
```

Chỉ ghi metadata cần thiết theo chính sách bảo mật và quyền truy cập log; **không ghi giá trị trường lương, mật khẩu, token hoặc nội dung tài liệu**. Theo dõi các mẫu bất thường như nhiều lần bị Deny ở mức restricted, cố hạ classification liên tục hoặc xuất nhiều tập dữ liệu lớn.

## 10. Bài tập tình huống

Một ứng dụng quản lý dự án nhiều tenant có các tài nguyên:

| Tài nguyên | Tenant | Classification | Nội dung |
| --- | --- | --- | --- |
| P-10 | A | internal | Thông tin kế hoạch làm việc chung |
| C-20 | A | confidential | Hợp đồng chưa công bố |
| F-30 | A | restricted | Tập tin chứa thông tin nhân sự nhạy cảm |
| P-40 | B | internal | Kế hoạch của tenant B |

Hà là `analyst` của tenant A, có quyền `project.read`, `contract.read` và `file.read` trong phạm vi đã được chia sẻ; cấp tối đa `confidential`. Hà không có quyền `export` hay `classify`. Giả sử Hà có quyền cấp đối tượng trên P-10, C-20, F-30 và không có quyền với P-40.

Hãy quyết định:

| Yêu cầu | Kết quả |
| --- | --- |
| Hà đọc P-10 | **ALLOW**, nếu membership và điều kiện chung hợp lệ |
| Hà đọc C-20 | **ALLOW**, vì vừa có quyền action/đối tượng vừa đủ mức confidential |
| Hà đọc F-30 | **DENY**, vì restricted vượt cấp được phép |
| Hà đọc P-40 | **DENY**, vì P-40 thuộc tenant B |
| Hà export C-20 | **DENY**, vì `contract.export` chưa được cấp |
| Hà PATCH F-30 để hạ classification thành public | **DENY**, vì không có action classify |
| Hà tìm kiếm toàn tenant A và kết quả có tên F-30 | **Không được lộ** F-30 hoặc metadata không được phép |

**Tình huống mở:** C-20 có phụ lục `restricted` và API `contract.export` tạo một ZIP chứa cả hợp đồng lẫn phụ lục. Một quản lý có cấp `confidential` được phép export C-20 hay không?

**Gợi ý:** Kiểm tra tập dữ liệu **thực sự xuất ra**, gồm từng phụ lục. Không thể chỉ dùng nhãn confidential của C-20 để cho xuất ZIP. Có thể từ chối toàn bộ hoặc tạo bản xuất bỏ thành phần bị cấm theo chính sách minh bạch, nhưng tuyệt đối không đưa phụ lục restricted vào file xuất nếu người gọi thiếu quyền.

## Ghi nhớ

**Resource sensitivity** mô tả mức rủi ro và nhu cầu bảo vệ dữ liệu của tài nguyên, kể cả ở cấp trường, metadata, tài liệu con, tập dữ liệu và bản sao. Mức nhạy cảm cần được **kết hợp** với quyền RBAC, ABAC, quyền trên từng đối tượng, tenant, action và context; nó không tự quyết định ALLOW. Chính sách phải kiểm soát ở server, đặc biệt với list/search, export, chia sẻ, dữ liệu dẫn xuất và thay đổi classification. Thiết kế **deny by default**, kiểm tra dữ liệu từ nguồn tin cậy, giới hạn dữ liệu trả về và kiểm toán thay đổi nhãn là nền tảng để tránh lộ thông tin vượt quyền.
