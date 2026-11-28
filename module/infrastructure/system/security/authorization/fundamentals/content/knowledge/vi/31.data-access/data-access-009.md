# Report authorization: Phân quyền truy cập và khai thác báo cáo

## 1. Bối cảnh và mục tiêu học tập

Trong chương **Data access** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, *report authorization* là quá trình quyết định một chủ thể được **nhìn thấy, chạy, tải xuống, chia sẻ hoặc quản trị báo cáo nào**, đồng thời quyết định **dữ liệu nào bên trong báo cáo được phép xuất hiện**. Đây là một phần của phân quyền ở tầng server và tầng truy cập dữ liệu, áp dụng các khái niệm chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context).

Ví dụ: hệ thống SaaS quản lý bán hàng phục vụ nhiều tenant. Báo cáo **Doanh thu theo phòng ban** có thể được chia sẻ cho cả đội kinh doanh, nhưng một trưởng nhóm chỉ được xem doanh thu của phòng ban mình; nhân viên có thể xem số liệu tổng hợp nhưng không được xuất dữ liệu khách hàng; quản trị viên nội dung báo cáo có thể sửa biểu đồ nhưng chưa chắc có quyền đọc các trường nhạy cảm.

Sau bài học, người học có thể:

1. Phân biệt quyền trên **định nghĩa báo cáo**, **dữ liệu nguồn**, **kết quả đã tạo** và **tệp xuất**.
2. Xây dựng chính sách theo RBAC, ABAC, quyền theo đối tượng và ranh giới tenant.
3. Thực thi kiểm tra quyền trước khi truy vấn, trong truy vấn và tại các điểm truy cập kết quả.
4. Thiết kế luồng an toàn cho xuất tệp, lịch chạy tự động, chia sẻ và bộ nhớ đệm.
5. Kiểm thử các tình huống lộ dữ liệu qua report ID, bộ lọc, drill-down, export, job nền và liên kết tải tệp.

## 2. Report là một tập hợp tài nguyên, không chỉ là trang biểu đồ

Một tính năng báo cáo thường chứa nhiều tài nguyên có vòng đời và độ nhạy khác nhau:

| Tài nguyên | Ví dụ | Câu hỏi phân quyền |
| --- | --- | --- |
| **Report definition** | Tên, mô tả, biểu đồ, cấu hình lọc, nguồn dữ liệu | Ai được xem metadata, sửa định nghĩa, xóa, chia sẻ? |
| **Dataset / query source** | Bảng đơn hàng, bảng nhân sự, data warehouse | Chủ thể được truy vấn nguồn nào, dòng nào, cột nào? |
| **Report run** | Lần chạy báo cáo số 829 với bộ lọc tháng 11 | Ai được tạo job, xem trạng thái, xem kết quả của lần chạy? |
| **Result / snapshot** | JSON biểu đồ, bảng số liệu đã tổng hợp | Kết quả thuộc tenant và phạm vi dữ liệu của ai? Còn hợp lệ khi quyền thay đổi không? |
| **Export artifact** | CSV, XLSX, PDF, tệp lưu trong object storage | Ai được yêu cầu xuất, nhận liên kết và tải tệp? |
| **Schedule / subscription** | Chạy vào 8 giờ mỗi thứ Hai, gửi tới người nhận | Ai được tạo lịch, lịch chạy với danh tính nào, ai được nhận? |

Việc có quyền mở trang **Báo cáo** không mặc nhiên cho phép xem mọi báo cáo; quyền xem định nghĩa cũng không tự động cấp quyền đọc toàn bộ dữ liệu nguồn. Một báo cáo có thể hiển thị số liệu đã tổng hợp nhưng không cho phép xem danh sách từng khách hàng cấu thành số liệu đó.

### Bốn thành phần của quyết định cấp quyền

Giả sử Alice gửi yêu cầu tải báo cáo:

| Thành phần | Giá trị minh họa |
| --- | --- |
| **Subject** | Alice, tenant A, vai trò Sales Manager, phòng ban D1 |
| **Action** | report:export |
| **Resource** | Report R17, thuộc tenant A, dataset sales, classification internal |
| **Context** | Yêu cầu export CSV, kỳ báo cáo tháng 11, các cột và bộ lọc đã chọn |

Quyết định có thể diễn đạt:

**Permit** khi và chỉ khi Alice được phép truy cập R17, được chạy báo cáo, có quyền export, có quyền trên dataset sales, và dữ liệu xuất nằm trong phạm vi dòng/cột Alice được phép đọc. Nếu một điều kiện bắt buộc không thỏa, hệ thống **deny**.

Trong hệ thống nhiều tenant, kiểm tra tenant là điều kiện độc lập, bắt buộc; quyền rộng trong tenant A không cấp quyền truy cập tenant B.

## 3. Thiết kế tập hành động và phạm vi tài nguyên

Không nên gộp mọi thao tác vào một quyền chung như **report:access**. Một tập quyền cụ thể giúp dễ kiểm tra và kiểm toán hơn:

| Action | Tác dụng | Kiểm tra bổ sung thường cần |
| --- | --- | --- |
| **report:list** | Liệt kê báo cáo mà người dùng có thể biết đến | Lọc danh sách ngay tại truy vấn theo tenant và quyền đối tượng |
| **report:view** | Xem định nghĩa, cấu hình, metadata được phép lộ | Quyền theo từng report, ẩn metadata nhạy cảm |
| **report:run** | Chạy truy vấn, xem dữ liệu đã lọc | Quyền đọc dataset, row scope, column scope, bộ lọc |
| **report:drilldown** | Đi từ tổng hợp tới dòng dữ liệu chi tiết | Kiểm tra quyền đối tượng và quyền dòng/cột cho dữ liệu chi tiết |
| **report:export** | Tạo hoặc tải kết quả ở dạng tệp | Phải có quyền chạy và quyền export; có thể bị hạn chế định dạng |
| **report:create / edit / delete** | Tạo và quản lý định nghĩa báo cáo | Quyền chức năng, quyền sở hữu/ACL; không tự tăng quyền dữ liệu |
| **report:share** | Cấp quyền truy cập cho người khác | Người cấp có quyền chia sẻ; người nhận thuộc phạm vi hợp lệ |
| **report:schedule** | Tạo lịch chạy hoặc gửi định kỳ | Quyền tạo lịch, giới hạn người nhận, tái kiểm tra khi chạy |
| **report:manage-access** | Thay đổi ACL hoặc cấu hình chính sách | Phân quyền riêng cho thao tác quản trị nhạy cảm |

Tên quyền ở bảng chỉ là một gợi ý thiết kế. Hệ thống thực tế có thể dùng tên khác, nhưng mỗi hành động phải được kiểm tra ở backend tương ứng với endpoint, job hoặc phương thức truy cập dữ liệu.

### RBAC, ABAC và phân quyền theo đối tượng

- **RBAC** trả lời ai thường có nhóm thao tác nào: Viewer được xem; Analyst được chạy; Exporter được xuất; Report Admin được quản lý định nghĩa.
- **Quyền theo đối tượng (object-level / ACL)** trả lời ai được thao tác trên *report R17 cụ thể*: chủ sở hữu, người được chia sẻ trực tiếp, nhóm được chia sẻ.
- **ABAC** bổ sung thuộc tính của chủ thể, báo cáo và bối cảnh: tenant, phòng ban, mức phân loại, mục đích sử dụng, thời điểm, loại hành động, phạm vi được giao.
- **Data-level authorization** quyết định các bản ghi và cột dữ liệu mà chủ thể được xem; có thể áp dụng lọc dòng tại truy vấn và chính sách cột/field.

Ví dụ, một người có vai trò Analyst và được chia sẻ R17 vẫn bị từ chối nếu R17 chứa dữ liệu thuộc tenant khác hoặc có cột lương mà người này không được phép đọc. Hệ thống không nên mặc định rằng Report Admin cũng là Data Admin.

## 4. Luồng xử lý yêu cầu báo cáo an toàn

~~~mermaid
flowchart TD
    A[Nhận yêu cầu xem hoặc chạy báo cáo] --> B[Xác thực chủ thể]
    B --> C[Tải báo cáo trong phạm vi tenant]
    C --> D{Được phép thao tác trên report?}
    D -- Không --> X[Từ chối và ghi audit]
    D -- Có --> E{Được phép đọc dataset và cột?}
    E -- Không --> X
    E -- Có --> F[Tính row scope và kiểm tra bộ lọc]
    F --> G{Phạm vi hợp lệ?}
    G -- Không --> X
    G -- Có --> H[Truy vấn có ràng buộc tenant và scope]
    H --> I[Tạo kết quả thuộc đúng chủ thể và scope]
    I --> J{Xem trực tiếp hay export?}
    J -- Xem --> K[Trả về phần kết quả được phép]
    J -- Export --> L[Kiểm tra quyền export và cấp tệp an toàn]
~~~

Các bước phía trên thuộc **server**. Giao diện có thể ẩn nút Export để thuận tiện cho người dùng, nhưng việc ẩn nút không thay thế kiểm tra quyền tại API.

Một thiết kế phổ biến tách:

1. **Policy decision**: quyết định Permit/Deny và trả về phạm vi dữ liệu hợp lệ.
2. **Policy enforcement**: backend, query builder và tầng lưu trữ bắt buộc áp dụng phạm vi đó.
3. **Audit**: ghi nhận quyết định và hành động quan trọng để có thể truy vết.

Mặc định **deny** nếu thiếu định danh, không thể tải chính sách, không xác định được tenant hoặc không thể tính được data scope. Không suy luận rằng lỗi kiểm tra quyền có thể được bỏ qua để hệ thống tiếp tục hoạt động.

## 5. Tính phạm vi dữ liệu trước khi truy vấn

Giả sử báo cáo R17 được cấu hình cho hai phòng ban **D1, D2**, trong khi Alice chỉ có quyền xem **D1**. Phạm vi hiệu lực phải là **giao** của các phạm vi:

~~~text
Phạm vi dữ liệu có hiệu lực
  = Phạm vi subject được phép đọc
  ∩ Phạm vi report cho phép
  ∩ Ràng buộc từ tenant và chính sách dataset
~~~

Bộ lọc do người dùng gửi (ví dụ chọn phòng ban D2, đổi ngày, sắp xếp) chỉ được thu hẹp phạm vi đã được cấp; không được mở rộng ra ngoài phạm vi đó. Nếu giao rỗng, trả về từ chối hoặc kết quả rỗng theo hợp đồng API, nhưng tuyệt đối không bỏ điều kiện lọc.

Ví dụ logic TypeScript rút gọn ở tầng ứng dụng:

~~~typescript
type Principal = {
  id: string;
  tenantId: string;
  permissions: Set<string>;
  departmentIds: string[];
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWithUserIds: string[];
  allowedDepartmentIds: string[];
  allowedColumns: string[];
  datasetKey: "sales";
};

type AuthorizedScope = {
  tenantId: string;
  departmentIds: string[];
  columns: string[];
};

function deny(): never {
  throw new Error("FORBIDDEN");
}

function authorizeReportData(
  actor: Principal,
  report: Report,
  requestedColumns: string[],
  operation: "run" | "export"
): AuthorizedScope {
  // Kiểm tra tenant và quyền đối tượng trước khi truy vấn dữ liệu.
  if (actor.tenantId !== report.tenantId) deny();
  const isGranted =
    actor.id === report.ownerId ||
    report.sharedWithUserIds.includes(actor.id);
  if (!isGranted) deny();

  // Quyền export là quyền bổ sung, không thay thế quyền chạy.
  if (!actor.permissions.has("report:run")) deny();
  if (
    operation === "export" &&
    !actor.permissions.has("report:export")
  ) deny();
  if (!actor.permissions.has("dataset:sales:read")) deny();

  const effectiveDepartments = actor.departmentIds.filter(
    (id) => report.allowedDepartmentIds.includes(id)
  );
  if (effectiveDepartments.length === 0) deny();

  // Chỉ cho phép các cột nằm trong whitelist của báo cáo.
  const sensitiveColumns = new Set(["customer_email", "phone"]);
  if (requestedColumns.length === 0) deny();
  for (const column of requestedColumns) {
    if (!report.allowedColumns.includes(column)) deny();
    if (
      sensitiveColumns.has(column) &&
      !actor.permissions.has("dataset:sales:sensitive:read")
    ) deny();
  }

  return {
    tenantId: actor.tenantId,
    departmentIds: effectiveDepartments,
    columns: requestedColumns
  };
}
~~~

**Giới hạn của ví dụ:** đây là hàm minh họa một phần chính sách, chưa phải hệ thống phân quyền hoàn chỉnh. Trong sản phẩm thực tế, quyền dữ liệu có thể đến từ nhóm, phòng ban phân cấp, delegated access hoặc policy engine; phải kiểm tra chính sách theo đúng nguồn tin cậy. Không lấy trực tiếp danh sách quyền hay tenant từ JSON do client tự khai. Mã trên cũng không được dùng để tạo SQL bằng cách nối tên cột theo dữ liệu từ client: cột truy vấn phải được ánh xạ qua danh sách biểu thức SQL an toàn định nghĩa ở server.

### Áp dụng scope trong SQL

Giả sử truy vấn doanh thu ngày trên bảng đơn hàng:

~~~sql
SELECT
    date_trunc('day', created_at) AS day,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE tenant_id = $1
  AND department_id = ANY($2::uuid[])
  AND created_at >= $3
  AND created_at < $4
GROUP BY 1
ORDER BY 1;
~~~

Backend gán **$1** từ tenant đã xác thực, **$2** từ danh sách phòng ban đã được policy engine tính và **$3–$4** từ bộ lọc thời gian sau khi kiểm tra hợp lệ. Dùng tham số bind thay cho nội suy chuỗi người dùng vào câu SQL. Nếu danh sách phòng ban trống, dừng trước khi truy vấn. Không dùng biến thể logic kiểu “danh sách rỗng thì bỏ điều kiện phòng ban”.

Phải áp dụng điều kiện tenant, dòng và cột **trước bước tổng hợp**. Nếu cộng doanh thu toàn tenant rồi mới lọc kết quả theo phòng ban, số liệu của phòng ban bị cấm có thể đã bị trộn vào tổng.

Khi phù hợp, dùng **Row-Level Security (RLS)** của database làm lớp bảo vệ bổ sung. RLS phải nhận được tenant và scope tin cậy từ backend theo đúng ngữ cảnh giao dịch; cần kiểm tra cách truyền context qua connection pool, quyền của DB role và trường hợp job chạy nền. RLS không thay thế kiểm tra quyền trên report, export và chia sẻ.

## 6. Xử lý metadata, lọc, grouping và drill-down

Một số đường rò rỉ xảy ra ngay cả khi câu SQL đã lọc dòng:

| Đường truy cập | Tình huống | Biện pháp |
| --- | --- | --- |
| **List/Search** | API trả tên của report thuộc tenant khác | Lọc theo tenant và ACL ngay ở query liệt kê |
| **Metadata** | Mô tả hoặc cấu hình lộ tên bảng/cột nhạy cảm | Kiểm tra quyền view trước khi trả metadata; giới hạn trường trả về |
| **Filter values** | Dropdown gợi ý tên khách hàng ngoài scope | Áp dụng cùng row scope cho API gợi ý và số đếm |
| **Grouping** | Người dùng nhóm theo trường bị cấm để suy ra thuộc tính | Whitelist cột dùng cho group, sort, filter theo chính sách |
| **Drill-down** | Click số liệu tổng hợp mở danh sách đơn hàng chi tiết | Kiểm tra lại quyền chi tiết; không coi quyền xem tổng hợp là quyền xem dòng |
| **Cross-report link** | Từ R17 nhảy sang R18 bằng URL có reportId | Cấp quyền riêng cho R18 và dataset liên quan |
| **Aggregate inference** | Nhóm chỉ có một bản ghi làm lộ thông tin cá nhân qua tổng | Cân nhắc ngưỡng nhóm, che/suppress ô nhỏ và chính sách riêng cho dữ liệu nhạy cảm |

Ngưỡng kích thước nhóm có thể giảm một số rủi ro suy luận nhưng không phải bảo đảm ẩn danh; người dùng đôi khi có thể so sánh nhiều bộ lọc hoặc các lần chạy để suy ra dữ liệu còn lại. Với dữ liệu nhạy cảm cần đánh giá riêng khả năng suy luận qua nhiều truy vấn, giới hạn khả năng truy vấn hoặc áp dụng kỹ thuật bảo vệ phù hợp.

## 7. Xuất báo cáo và bảo vệ tệp kết quả

Export thường có rủi ro cao hơn xem trực tiếp vì tệp có thể lưu lại, chia sẻ ngoài hệ thống hoặc chứa nhiều bản ghi hơn trang UI.

Luồng đề xuất:

1. Nhận yêu cầu export kèm report ID, định dạng, bộ lọc và danh sách trường.
2. Xác thực chủ thể; kiểm tra **report:run**, **report:export**, ACL của report và quyền dữ liệu.
3. Tạo job với **tenantId**, **requesterId**, reportId, data scope đã quyết định, policy version và thời hạn.
4. Worker nền tái xác minh quyền trước khi đọc dữ liệu và tạo file; áp dụng đúng scope tại truy vấn.
5. Lưu artifact vào vùng riêng có kiểm soát, gắn owner/tenant/scope và hạn sử dụng.
6. Khi người dùng yêu cầu tải, API kiểm tra lại quyền download và trạng thái job, sau đó cung cấp tệp qua cơ chế an toàn (ví dụ liên kết ký có TTL ngắn).
7. Ghi audit cho lúc yêu cầu, tạo xong, tải xuống và các lần bị từ chối.

**Không coi URL tệp là bằng chứng đủ để được phép tải.** Nếu object storage hỗ trợ signed URL, URL phải tồn tại ngắn và không được ghi lộ trong log. Đường dẫn có thể dự đoán như /exports/829.csv không được truy cập công khai. Tệp nên được xóa theo chính sách lưu giữ phù hợp; thu hồi quyền ở ứng dụng không thể lấy lại bản sao tệp mà người dùng đã tải về.

Một lỗi điển hình là endpoint tải chỉ kiểm tra job tồn tại:

~~~http
GET /api/reports/r17/exports/e829/download
~~~

Server phải gắn **e829** với đúng report, tenant và người có quyền tải; không chỉ tin rằng đã kiểm tra quyền ở lúc tạo job. Nếu có hỗ trợ người được chia sẻ tệp, phạm vi chia sẻ phải được cấp rõ ràng và không được rộng hơn phạm vi dữ liệu của người nhận.

## 8. Job nền, lịch chạy và người nhận báo cáo

Khi report chạy tự động, yêu cầu HTTP gốc có thể đã kết thúc, access token hết hạn và quyền người dùng có thể thay đổi. Job worker thường sử dụng service account có quyền database rộng, tạo nguy cơ bỏ qua ranh giới của người yêu cầu.

Phải xác định rõ **run-as identity**: job chạy theo quyền của người đặt lịch, theo một danh tính dịch vụ được ủy quyền với phạm vi chặt chẽ, hay theo chính sách định sẵn của sản phẩm. Cách nào cũng cần khả năng giải thích được **ai chịu trách nhiệm**, **scope nào được áp dụng** và **vì sao job được phép chạy**.

- **Tạo lịch**: người đặt lịch có quyền schedule, quyền run và quyền sử dụng dataset; kiểm tra tần suất, phạm vi và người nhận.
- **Đến giờ thực thi**: tái kiểm tra quyền và policy hiện hành, đặc biệt sau khi nhân viên chuyển bộ phận hoặc bị thu hồi quyền; không dựa duy nhất vào quyết định từ nhiều tháng trước.
- **Gửi kết quả**: từng người nhận phải được cấp quyền phù hợp. Một người có quyền xem report không đồng nghĩa mọi người trong danh sách email đều có quyền xem dữ liệu chứa trong tệp.
- **Thay đổi danh sách nhận**: cần kiểm tra quyền share/subscription và ghi audit. Nếu kênh gửi không bảo đảm kiểm soát truy cập, ưu tiên gửi thông báo kèm liên kết yêu cầu đăng nhập thay vì đính kèm dữ liệu nhạy cảm.
- **Retry / dead-letter queue**: lần thử lại phải dùng cùng ranh giới an toàn hoặc đánh giá lại; không bỏ các bước xác thực chỉ vì job được coi là “nội bộ”.

Job nền được phép dùng tài khoản dịch vụ để **thực hiện** truy vấn, nhưng tài khoản dịch vụ không được dùng làm lý do bỏ qua chính sách áp dụng cho người yêu cầu và người nhận.

## 9. Cache và snapshot phải mang ngữ cảnh phân quyền

Khóa cache chỉ gồm **reportId + filter** có thể gây lộ dữ liệu. Alice có quyền xem D1 chạy R17 trước; Bob có quyền D2 chạy cùng báo cáo và cùng bộ lọc thời gian. Nếu hai yêu cầu dùng chung một cache entry, Bob có thể nhận kết quả thuộc D1.

Khi cache kết quả có phạm vi người dùng, khóa hoặc cơ chế phân vùng cần phân biệt tối thiểu:

~~~text
tenantId
reportId + reportVersion
normalizedFilters + selectedColumns
effectiveDataScopeFingerprint
policyVersion / relevant authorization context
~~~

Không cần đưa dữ liệu nhạy cảm thô vào key; có thể dùng fingerprint ổn định được tạo từ scope có hiệu lực. Một cache chia sẻ chỉ an toàn khi chứng minh được các chủ thể nhận **cùng một kết quả được phép xem**. Với kết quả nhạy cảm, có thể tách cache theo người dùng để giảm khả năng nhầm scope.

Khi policy, quyền chia sẻ hoặc cấu trúc báo cáo thay đổi, cần có cơ chế vô hiệu hóa cache, tái xác minh quyền hoặc rút ngắn thời gian tồn tại. Snapshot cũ vẫn là tài nguyên chứa dữ liệu: quyền xem snapshot không được mặc nhiên tồn tại mãi chỉ vì người dùng từng có quyền vào lúc snapshot được tạo.

## 10. Thiết kế API và vị trí thực thi

Một API mẫu cho chức năng báo cáo:

| Endpoint | Điểm kiểm tra bắt buộc |
| --- | --- |
| **GET /api/reports** | report:list, tenant, object visibility |
| **GET /api/reports/:id** | report:view, tenant, ACL |
| **POST /api/reports/:id/runs** | report:run, dataset, data scope, filter và column policy |
| **GET /api/report-runs/:runId** | Tenant, quyền xem run, người tạo hoặc ACL, trạng thái kết quả |
| **POST /api/reports/:id/exports** | report:run + report:export, dataset, scope |
| **GET /api/exports/:exportId/download** | Tenant, report/artifact ACL, quyền download hiện tại |
| **POST /api/reports/:id/shares** | report:share, ranh giới tenant, phạm vi người nhận |
| **POST /api/reports/:id/schedules** | report:schedule, run-as policy, giới hạn người nhận |

Khuyến nghị tổ chức phần kiểm tra:

- **Middleware** xác thực token, tạo principal đáng tin cậy, lấy tenant của request từ nguồn đã xác thực.
- **Report service** tải report theo tenant, kiểm tra quyền theo từng đối tượng và action.
- **Query/data access layer** áp dụng row scope, column scope và ràng buộc truy vấn được server kiểm soát.
- **Job/Export/Download service** tái xác minh quyền trên từng tài nguyên kết quả.
- **Audit service** lưu actor, tenant, action, resource ID, quyết định, lý do dạng mã, correlation ID, policy version và thời gian; tránh lưu giá trị dữ liệu nhạy cảm hoặc token.

Đối với ứng dụng có nhiều microservice, dịch vụ gọi nội bộ phải truyền ngữ cảnh ủy quyền có thể xác minh. Không để một request từ frontend tự gắn header role/tenant rồi được các service phía sau mặc nhiên tin cậy. Cần xác định điểm thực thi thống nhất để tránh API này kiểm tra còn API khác bỏ sót.

Khi từ chối truy cập, **403 Forbidden** có thể phù hợp nếu người dùng được biết tài nguyên tồn tại; **404 Not Found** thường được dùng để tránh tiết lộ sự tồn tại của report ngoài tenant hoặc ngoài ACL. Dù chọn cách nào, backend vẫn phải từ chối truy cập và ghi log/audit phù hợp; không dựa vào mã HTTP để tạo bảo mật.

## 11. Lỗi thường gặp và cách khắc phục

**Lỗi 1 — Chỉ kiểm tra vai trò, bỏ qua report ID.** Nhân viên có quyền report:run thay ID trên URL và xem báo cáo phòng khác. Đây là lỗi phân quyền theo đối tượng, thường được gọi là BOLA/IDOR. Cách khắc phục: kiểm tra tenant và ACL trên report ID sau khi tải đối tượng, đồng thời kiểm tra quyền dataset.

**Lỗi 2 — Bảo vệ màn hình nhưng quên API export.** Người dùng không thấy nút Export nhưng vẫn gọi API trực tiếp. Cách khắc phục: mỗi route và worker phải có bước kiểm tra quyền của chính nó.

**Lỗi 3 — Chạy SQL với toàn quyền của service account.** Backend xác nhận người dùng có quyền chạy báo cáo, sau đó thực thi câu SQL không có điều kiện tenant/scope. Cách khắc phục: xây dựng truy vấn từ scope đã được ủy quyền, áp dụng ràng buộc ở data access, cân nhắc RLS làm lớp bảo vệ bổ sung.

**Lỗi 4 — Dùng bộ lọc do client gửi làm quyền.** Client khai departmentIds là toàn bộ tenant. Cách khắc phục: tính departmentIds được phép ở server; bộ lọc người dùng chỉ được thu hẹp phạm vi.

**Lỗi 5 — Report tổng hợp an toàn nhưng drill-down không an toàn.** Người dùng xem được tổng theo tháng rồi mở chi tiết từng đơn hàng nhạy cảm. Cách khắc phục: quyền drill-down và column/row policy phải được kiểm tra riêng.

**Lỗi 6 — Cache và export tái sử dụng kết quả sai scope.** Dữ liệu Alice đã chạy được trả cho Bob. Cách khắc phục: gắn kết quả với tenant, effective scope, quyền xem artifact và version chính sách; kiểm tra trước khi trả dữ liệu.

**Lỗi 7 — Lịch chạy không cập nhật khi thu hồi quyền.** Người nghỉ việc vẫn tiếp tục nhận báo cáo định kỳ. Cách khắc phục: tái đánh giá quyền lúc chạy và lúc phân phối, hủy hoặc ngừng lịch không còn hợp lệ.

**Lỗi 8 — Chia sẻ báo cáo bị hiểu thành chuyển toàn bộ quyền dữ liệu.** Người được chia sẻ có thể thấy dữ liệu ngoài scope riêng. Cách khắc phục: phân quyền trên định nghĩa báo cáo và quyền dữ liệu phải được **kết hợp**, không lấy quyền rộng hơn của người chia sẻ.

## 12. Bài thực hành: kiểm soát báo cáo doanh thu nhiều tenant

**Đề bài.** Hệ thống có tenant **T-A** và **T-B**. Báo cáo **R-SALES** thuộc T-A, cấu hình đọc phòng ban D1 và D2. Alice thuộc T-A, có quyền report:run và dataset:sales:read ở D1. Bob thuộc T-A, chỉ có D2. Carol thuộc T-B có vai trò Report Admin. Alice được phép xem R-SALES; Bob chưa được chia sẻ report; Carol không có quyền trên T-A.

Yêu cầu triển khai endpoint chạy báo cáo và xuất CSV, với quy tắc:

1. Alice chạy R-SALES thì chỉ nhận được dữ liệu D1, ngay cả khi request gửi departmentIds = [D1, D2].
2. Alice không có report:export thì yêu cầu CSV bị từ chối; quyền chạy không tự cấp quyền export.
3. Bob không thể đọc R-SALES nếu chưa có quyền object-level, dù Bob có quyền dataset ở D2.
4. Carol không thể đọc R-SALES của T-A chỉ vì có vai trò Report Admin trong T-B.
5. Sau khi Bob được chia sẻ R-SALES, Bob chỉ xem được D2; báo cáo không cho Bob quyền xem D1.
6. Nếu Alice mất quyền D1 sau khi tạo job export, worker phải tái kiểm tra trước khi chạy; endpoint tải cũng phải xác minh quyền hiện hành.

### Ma trận kiểm thử tối thiểu

| Trường hợp | Kỳ vọng |
| --- | --- |
| Report ID của tenant khác | Deny, không lộ nội dung hoặc metadata |
| User có report:run nhưng không thuộc ACL report | Deny |
| User có ACL report nhưng thiếu quyền đọc dataset | Deny |
| User lọc thêm department ngoài scope | Không truy vấn ngoài scope; từ chối hoặc chỉ áp dụng giao hợp lệ |
| User yêu cầu cột nhạy cảm thiếu quyền | Deny cột/yêu cầu theo hợp đồng API |
| User có run nhưng thiếu export | Deny export |
| User gọi download bằng exportId người khác | Deny |
| Quyền bị thu hồi giữa lúc tạo job và thực thi | Không tạo kết quả mới ngoài quyền hiện hành |
| Hai user cùng filter nhưng khác data scope | Không nhận cache/snapshot của nhau |
| Người dùng mở drill-down của dòng không thuộc quyền | Deny |
| Lịch chạy gửi báo cáo tới người không đủ quyền | Không gửi dữ liệu cho người nhận đó |

Khi viết kiểm thử tự động, nên thực hiện ở **API và data access integration level** với hai tenant, nhiều chủ thể và dữ liệu phân biệt rõ từng phòng ban. Chỉ kiểm tra nút có ẩn trên UI sẽ không phát hiện các đường truy cập trực tiếp vào API.

## 13. Checklist áp dụng trong sản phẩm

Trước khi đưa chức năng báo cáo vào vận hành, tự kiểm tra:

- [ ] Định nghĩa rõ action cho xem, chạy, drill-down, xuất, chia sẻ, lập lịch và quản trị.
- [ ] Mọi endpoint và job kiểm tra tenant, quyền chức năng, ACL và quyền dataset.
- [ ] Truy vấn chỉ đọc các dòng và cột nằm trong phạm vi được tính ở server; các bộ lọc không mở rộng scope.
- [ ] Export, download, snapshot, scheduler và cache dùng cùng mô hình phân quyền có thể kiểm chứng.
- [ ] Chính sách đối với dữ liệu nhạy cảm, nhóm nhỏ và suy luận từ truy vấn tổng hợp được xem xét.
- [ ] Thu hồi quyền có hiệu lực đối với job chưa chạy, lần tải mới và cache còn tồn tại.
- [ ] Audit đủ để truy vết ai truy cập tài nguyên nào, hành động gì, được quyết định bởi chính sách nào.
- [ ] Có bài kiểm thử BOLA/IDOR, broken function-level authorization và truy cập chéo tenant.

**Điểm cốt lõi:** report authorization là phép kiểm tra **nhiều lớp trên từng hành động và từng dữ liệu**. Chỉ cấp quyền mở định nghĩa báo cáo chưa đủ; mỗi lần chạy, xuất, tải, chia sẻ hoặc thực thi tự động phải giữ ranh giới tenant, quyền đối tượng, quyền dữ liệu và ngữ cảnh đã được xác nhận ở phía server.
