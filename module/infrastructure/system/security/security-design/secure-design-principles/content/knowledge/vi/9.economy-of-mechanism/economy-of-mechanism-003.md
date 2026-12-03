# Giảm số rule và ngoại lệ

Một hệ thống nhiều tenant ban đầu có quy tắc phân quyền đơn giản: nhân viên chỉ xem dữ liệu của tổ chức mình; người quản trị được thao tác trong phạm vi đã cấp; mặc định từ chối nếu không có quyền. Sau vài năm, hệ thống có thêm hàng chục rule như “cho phép nhóm X xem báo cáo Y”, “ngoại lệ cho endpoint cũ”, “cho phép tenant A vào ngày đối soát”, “bỏ qua kiểm tra trong job nền”. Một số rule trùng lặp, có rule chồng lấn hoặc mâu thuẫn, và không ai chắc rule nào đang được áp dụng trước.

**Rủi ro không chỉ nằm ở một rule sai.** Rủi ro còn nằm ở việc con người khó hiểu toàn bộ tập rule, khó kiểm tra một thay đổi có mở quyền ở nơi khác hay không, và dễ thêm ngoại lệ mới để sửa lỗi tạm thời. Kẻ tấn công có thể tận dụng một đường xử lý ít người biết dù phần lớn cơ chế bảo vệ vẫn hoạt động đúng.

Trong chương **Economy of mechanism**, nguyên tắc *cơ chế đơn giản, đủ nhỏ để hiểu và kiểm chứng* được áp dụng để **giảm số rule và ngoại lệ**. Mục tiêu là biểu diễn các quyết định bảo mật bằng ít cơ chế độc lập nhất có thể, với ngữ nghĩa rõ, phạm vi cụ thể và các bất biến không thay đổi khi hệ thống mở rộng.

Điều này góp phần thực hiện mục tiêu của *Secure Design Principles*: **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện **ranh giới tin cậy**, giảm **bề mặt tấn công** và xem xét rủi ro của quyết định kiến trúc trước khi triển khai.

## 1. Economy of mechanism là gì?

**Economy of mechanism** là một nguyên tắc thiết kế bảo mật nhấn mạnh việc giữ thiết kế và cơ chế bảo vệ **đơn giản, nhỏ gọn và dễ đánh giá**. Đối với tập chính sách, điều đó nghĩa là:

- Có một mô hình phân quyền hoặc kiểm soát dễ diễn đạt bằng ngôn ngữ nghiệp vụ.
- Mỗi rule có mục đích, phạm vi, chủ sở hữu và thứ tự ưu tiên rõ ràng.
- Điều kiện phổ biến được biểu diễn trong chính sách chung thay vì sao chép vào nhiều endpoint.
- Ngoại lệ hiếm được quản lý có thời hạn và giới hạn quyền, tránh dần trở thành mặc định không ai hiểu.
- Có thể kiểm thử quyết định của policy cho cả thao tác hợp lệ, thao tác bị từ chối và lỗi thành phần phụ thuộc.

**Ít rule hơn không tự động an toàn hơn.** Một rule `allow * on *` có thể thay thế hàng trăm rule nhưng làm mất toàn bộ phân quyền. Ngược lại, nhiều rule độc lập có thể cần thiết để giới hạn những tài sản, tenant và hành động khác nhau.

Tiêu chí đúng là **độ phức tạp cần quản lý để bảo vệ các bất biến bảo mật**. Nếu gộp rule làm giảm số dòng nhưng tăng quyền, tăng số nhánh xử lý hoặc che giấu ngoại lệ, đó không phải cách áp dụng economy of mechanism thành công.

### Rule và ngoại lệ được hiểu như thế nào?

- **Rule:** điều kiện và kết quả do chính sách định nghĩa. Ví dụ: “người có vai trò `report_viewer` chỉ đọc báo cáo thuộc tenant đã được ủy quyền”.
- **Ngoại lệ (exception):** một sự cho phép hoặc cách xử lý khác với quy tắc thông thường, thường vì nhu cầu hiếm hoặc tạm thời. Ví dụ: một nhân sự được quyền truy cập báo cáo của tenant khác để xử lý ticket được phê duyệt, trong hai giờ.
- **Bất biến bảo mật (security invariant):** điều kiện phải luôn đúng, bất kể rule hoặc ngoại lệ được cấu hình ra sao. Ví dụ: “tài khoản không được thực hiện hành động quản trị nếu danh tính chưa được xác minh”.
- **Thứ tự ưu tiên (precedence):** quy tắc xác định quyết định cuối khi nhiều rule cùng khớp. Ví dụ: chặn tuyệt đối theo chính sách tổ chức được xét trước những quyền cho phép có phạm vi thông thường.

Điều quan trọng là phân biệt **ngoại lệ có chủ đích, được kiểm soát** với **đường bypass ngẫu nhiên**. Nếu một API bỏ qua authorization khi thành phần policy timeout, đó là lỗi fail-open, không phải ngoại lệ hợp lệ.

## 2. Tại sao rule và ngoại lệ lại tăng dần?

Quá trình tăng số rule thường bắt đầu bằng những quyết định có vẻ hợp lý:

1. Một khách hàng cần quyền khác nhóm khách hàng còn lại; đội phát triển thêm `if (tenant === "A")`.
2. Một endpoint cũ chưa hỗ trợ policy mới; nhóm thêm cờ `skipAuthorization`.
3. Một job nội bộ cần dữ liệu của nhiều tenant; nhóm cấp quyền toàn cục cho service.
4. Người dùng báo lỗi bị từ chối; nhóm thêm một `allow` phía sau mà chưa biết rule chặn ban đầu.
5. Một phiên bản mới thêm kiểm tra ở gateway nhưng service vẫn giữ điều kiện khác, tạo hai nguồn chính sách.

Sau thời gian dài, quyết định hiệu lực phụ thuộc vào **thứ tự chạy, đặc điểm từng endpoint, cấu hình của nhiều hệ thống và dữ liệu được truyền giữa các ranh giới tin cậy**. Việc sửa một trường hợp có thể vô tình làm hỏng hoặc mở rộng trường hợp khác.

Có thể nhìn quá trình tăng độ phức tạp qua sơ đồ:

```mermaid
flowchart TD
    A[Quy tắc ban đầu rõ ràng] --> B[Nhu cầu nghiệp vụ mới]
    B --> C[Thêm điều kiện hoặc ngoại lệ riêng]
    C --> D[Rule chồng lấn và khó biết ưu tiên]
    D --> E[Test thiếu các tổ hợp hiếm]
    E --> F[Khó giải thích tại sao Allow/Deny]
    F --> G[Thêm rule để vá hành vi bất ngờ]
    G --> D
```

Vòng lặp này tạo **nợ chính sách (policy debt)** tương tự nợ kỹ thuật: một thay đổi nhỏ cần nhiều bước phân tích và rủi ro hồi quy cao. Economy of mechanism tìm cách giảm nguyên nhân cấu trúc của vòng lặp, thay vì liên tục thêm điều kiện để chữa triệu chứng.

## 3. Phân loại các loại rule trước khi đơn giản hóa

Không nên gộp tất cả chính sách bảo mật thành một nhóm. Mỗi loại rule có phạm vi và yêu cầu ra quyết định khác nhau.

| Nhóm rule | Ví dụ | Ranh giới cần rõ |
| --- | --- | --- |
| Xác thực | Token phải có chữ ký hợp lệ, `issuer` và `audience` phù hợp | Không tin claim chưa được kiểm chứng |
| Phân quyền nghiệp vụ | Chỉ người được ủy quyền mới đọc hoặc sửa hóa đơn | Quyền trên **đúng tài nguyên và hành động** |
| Cô lập tenant | Tenant A không đọc dữ liệu riêng của tenant B | Tenant từ nguồn đáng tin và policy nhất quán |
| Mạng và dịch vụ | Chỉ service X được gọi cổng Y của database | Danh tính kết nối, nguồn, đích, giao thức |
| Dữ liệu | Không xuất cột thông tin thanh toán vượt phạm vi | Query, response, export, cache và bản sao |
| Quy trình | Người tạo yêu cầu không tự phê duyệt | Danh tính thực, trạng thái và phiên bản giao dịch |
| Cấu hình | Chế độ debug tắt trên production | Môi trường, nguồn cấu hình và fail securely |
| Vận hành | Break-glass chỉ theo phiên, có audit | Người phê duyệt, thời hạn, phạm vi và thu hồi |

Một chính sách có thể thống nhất cách viết và kiểm thử, nhưng **quyết định cần hiểu ngữ cảnh vẫn phải nằm ở nơi có đủ thông tin**. Gateway có thể kiểm tra token và giới hạn lưu lượng; service thường phải kiểm tra quyền trên từng tài nguyên; database giới hạn quyền đọc/ghi và có thể có chính sách hàng. Không “đơn giản hóa” bằng cách xóa kiểm tra tại các ranh giới độc lập cần thiết.

## 4. Các dấu hiệu tập rule đang quá phức tạp

Một cuộc rà soát rule có thể bắt đầu bằng những dấu hiệu sau:

- **Trùng lặp:** nhiều rule cùng chủ thể, tài nguyên, hành động và điều kiện, nhưng được duy trì ở các nơi khác nhau.
- **Chồng lấn:** rule `allow` và `deny` cùng khớp một request; kết quả tùy thứ tự khai báo hoặc cấu hình triển khai.
- **Rule không thể đạt tới:** một rule nằm sau rule bao trùm, nên không bao giờ tác động đến kết quả.
- **Đường tắt đặc biệt:** điều kiện `if admin`, `isInternal` hoặc `legacyMode` bỏ qua mọi kiểm soát bên dưới.
- **Wildcard quá rộng:** `*` được dùng để khắc phục một trường hợp thiếu quyền nhưng vô tình cấp nhiều quyền không liên quan.
- **Ngoại lệ không hết hạn:** quyền tạm trở thành quyền thường trực, không còn người sở hữu hoặc lý do.
- **Điều kiện mơ hồ:** “nếu là nội bộ thì cho phép”, nhưng không xác định “nội bộ” bằng danh tính và nguồn tin cậy.
- **Không có giải thích quyết định:** không biết rule nào tạo ra `ALLOW`/`DENY` hoặc có rule nào bị bỏ qua.
- **Sai khác giữa môi trường:** staging dùng policy khác production vì cấu hình tích lũy và ít được kiểm thử.
- **Thay đổi không thể dự đoán:** sửa một rule cần test thủ công hàng chục trường hợp không được mô tả trong đặc tả.

Đây là dấu hiệu cần **kiểm kê và mô hình hóa**, không phải bằng chứng có thể xóa rule ngay. Một rule ít khớp vẫn có thể bảo vệ tình huống khẩn cấp hoặc tài nguyên rất nhạy cảm.

## 5. Ví dụ xuyên suốt: quyền đọc báo cáo của hệ thống nhiều tenant

Giả sử một nền tảng SaaS có các vai trò `viewer`, `analyst` và `tenant_admin`. Chỉ một số báo cáo được phép chia sẻ với người dùng ngoài tenant qua cơ chế đã được phê duyệt.

### 5.1. Cách xây rule chồng lấn và khó bảo trì

Mã sau là **ví dụ không an toàn**, chỉ dùng để minh họa vấn đề:

```ts
// KHÔNG dùng trong production.
function canReadReport(user, report, request) {
  if (user.role === "tenant_admin") return true;
  if (user.role === "viewer" && user.tenantId === report.tenantId) return true;
  if (user.role === "analyst" && user.tenantId === report.tenantId) return true;
  if (request.headers["x-internal"] === "true") return true;
  if (user.email.endsWith("@example.com")) return true;
  if (report.id === "legacy-42") return true;
  if (request.query.temporary === "1") return true;
  return false;
}
```

Rủi ro xuất hiện ở nhiều nơi:

1. `tenant_admin` được cho phép **không kiểm tra tenant của báo cáo**.
2. Header `x-internal` và query `temporary` do caller điều khiển có thể bị giả mạo.
3. Email theo domain không đủ chứng minh quyền xem một tài nguyên.
4. ID đặc biệt được hardcode và thiếu người sở hữu/thời hạn.
5. Hai rule của `viewer` và `analyst` lặp lại cùng điều kiện.
6. Nếu endpoint khác có cách kiểm tra riêng, hành vi trở nên không nhất quán.

Thêm nhiều điều kiện `if` để xử lý từng khách hàng làm tăng cơ hội bỏ sót một đường truy cập. Cần đưa quyết định về **mô hình policy có cấu trúc**.

### 5.2. Chuyển sang những bất biến ít hơn và rõ hơn

Có thể mô tả quy tắc nghiệp vụ bằng các nguyên tắc chính:

1. **Danh tính đáng tin:** chỉ principal đã xác thực hợp lệ mới có thể đọc báo cáo riêng tư.
2. **Phạm vi mặc định:** người dùng chỉ đọc báo cáo thuộc tenant mà họ được ủy quyền và có action `report.read`.
3. **Chia sẻ có kiểm soát:** truy cập ngoài tenant chỉ được phép qua một grant riêng được phê duyệt, gắn tài nguyên cụ thể, người nhận/nhóm, quyền đọc, thời hạn và trạng thái thu hồi.
4. **Rào cản bất biến:** một grant không thể bỏ qua chính sách cấm chia sẻ loại dữ liệu đã được phân loại nhạy cảm; không được bỏ qua xác thực hoặc lộ field vượt phạm vi.

Lúc này, `viewer` và `analyst` có thể cùng mang capability `report.read`, thay vì có hai rule copy/paste. Sự khác nhau về chức năng khác được đặt ở capability khác, không ảnh hưởng rule đọc báo cáo.

### Sơ đồ quyết định

```mermaid
flowchart TD
    R[Yêu cầu đọc báo cáo] --> A{Danh tính đã xác minh?}
    A -->|Không| D[Từ chối]
    A -->|Có| P{Chính sách bắt buộc cho phép?}
    P -->|Không hoặc không xác định| D
    P -->|Có| T{Quyền theo tenant và action hợp lệ?}
    T -->|Có| L[Trả field được phép]
    T -->|Không| G{Grant chia sẻ hợp lệ, đúng resource và scope?}
    G -->|Có| L
    G -->|Không hoặc lỗi| D
```

Sơ đồ là **khung thiết kế**; bộ kiểm tra policy và đường truy vấn cần xử lý dữ liệu theo đúng thứ tự, không đọc hoặc tiết lộ báo cáo của tenant khác trước khi quyết định quyền. Trên thực tế có thể cần lookup metadata tối thiểu bằng danh tính service giới hạn để đánh giá quyền mà không trả nội dung nhạy cảm.

### 5.3. Pseudocode có một luồng quyết định rõ

```ts
// Pseudocode: các hàm xác thực, policy và repository cần triển khai thật.
async function canReadReport(actor, reportMetadata, context) {
  if (!actor?.verified) return "DENY";
  if (context?.action !== "report.read") return "DENY";

  // Các bất biến không được một ngoại lệ thông thường vượt qua.
  const mandatory = await mandatoryPolicy.evaluate({
    actor,
    resource: reportMetadata,
    action: "report.read"
  });
  if (mandatory !== "ALLOW") return "DENY";

  const tenantAccess = await tenantAccessPolicy.evaluate({
    actor,
    resource: reportMetadata,
    action: "report.read"
  });
  if (tenantAccess === "ALLOW") return "ALLOW";

  // Chỉ dùng grant rõ ràng từ kho dữ liệu phía server.
  // Không coi lỗi hoặc trạng thái không xác định là được phép.
  const grantAccess = await shareGrants.evaluate({
    actor,
    resource: reportMetadata,
    action: "report.read",
    at: context.now
  });
  return grantAccess === "ALLOW" ? "ALLOW" : "DENY";
}
```

Đoạn minh họa giả định `mandatoryPolicy` bao gồm những ràng buộc bắt buộc, `tenantAccessPolicy` quyết định quyền chuẩn và `shareGrants` chỉ xử lý grant được lưu ở server với scope/hạn dùng. Trong hệ thống thật, phải phân biệt **thất bại kỹ thuật** với **từ chối chính sách** để trả lỗi và giám sát thích hợp, nhưng cả hai đều không tạo ra quyền truy cập.

Điểm mấu chốt là **một hợp đồng quyết định có thể giải thích và thử nghiệm**, thay vì danh sách nhánh đặc biệt phát triển không kiểm soát.

## 6. Cách giảm rule mà vẫn giữ nguyên quyền được phép

Không thể gộp rule an toàn bằng cách chỉ so sánh chuỗi ký tự. Cần so sánh **ngữ nghĩa**: những bộ `(principal, action, resource, context)` nào được `ALLOW` hoặc `DENY` trước và sau thay đổi?

### Ví dụ phép hợp nhất hợp lệ

Hai rule:

```text
allow viewer  report.read if same_verified_tenant
allow analyst report.read if same_verified_tenant
```

Có thể biểu diễn thành:

```text
grant capability report.read to viewer, analyst
allow actor with report.read on report if same_verified_tenant
```

Hành vi đọc báo cáo vẫn cần so khớp tenant và quyền. Nếu role `analyst` sau này có quyền chạy phân tích riêng, chỉ thêm capability liên quan, không phải sửa bản sao điều kiện tenant.

### Ví dụ phép hợp nhất nguy hiểm

Hai rule:

```text
allow support ticket.read if assigned_to_ticket
allow finance invoice.read if same_tenant_and_finance_role
```

Không thể gộp thành:

```text
allow support,finance read any_resource if same_tenant
```

Vì rule mới đã cho nhân viên hỗ trợ đọc mọi hóa đơn trong tenant, và nhân viên tài chính đọc mọi ticket, kể cả khi đó không phải nhu cầu được cấp.

**Phép gộp đúng phải bảo toàn tập quyết định được phép**, trừ khi chủ sở hữu chính sách phê duyệt thay đổi quyền có chủ đích. Khi gộp làm mở rộng tập `ALLOW`, đó là thay đổi bảo mật cần được đánh giá riêng.

### Một phương pháp thực hành

1. **Chuẩn hóa biểu diễn:** đưa mỗi rule về dạng chủ thể/nhóm quyền, hành động, tài nguyên, điều kiện, hiệu lực và kết quả.
2. **Tìm phần giống nhau thật sự:** logic nào hoàn toàn trùng về ý nghĩa, phạm vi và nguồn dữ liệu đáng tin?
3. **Định nghĩa rule chung:** trích điều kiện sử dụng chung vào policy hoặc capability rõ ràng.
4. **Xử lý ngoại lệ riêng:** không ép ngoại lệ khác ngữ nghĩa vào rule chung bằng một wildcard.
5. **Đối chiếu quyết định:** chạy cùng các trường hợp đầu vào trên policy cũ và mới, ghi khác biệt `ALLOW → DENY` và `DENY → ALLOW`.
6. **Phê duyệt khác biệt:** chỉ nhận khác biệt có mục đích nghiệp vụ, chủ sở hữu và test tương ứng.

## 7. Xác định thứ tự ưu tiên không mơ hồ

Khi nhiều rule cùng áp dụng, cần định nghĩa **cách ra quyết định tổng hợp**. Một số hệ thống dùng *deny overrides*, *first match*, *explicit allow*, hoặc cơ chế kết hợp riêng. Không có một cấu hình mặc định phù hợp cho mọi nền tảng; đội thiết kế phải hiểu chính xác engine đang dùng.

Ví dụ một policy dùng mô hình:

```text
Không có principal hợp lệ              => DENY
Vi phạm ràng buộc bắt buộc              => DENY
Không có bằng chứng quyền rõ ràng        => DENY
Có quyền trong phạm vi và không bị cấm   => ALLOW
Policy lỗi hoặc thiếu ngữ cảnh bắt buộc  => DENY / báo lỗi an toàn
```

Mô hình trên giảm sự phụ thuộc vào thứ tự câu lệnh: các ràng buộc bắt buộc không bị một rule `allow` có phạm vi rộng ghi đè.

**Cần phân biệt rule từ chối bắt buộc với rule từ chối mặc định.** Nếu engine có “deny overrides” trên **mọi** rule và một rule mặc định `deny all` được viết như deny tường minh, nó có thể khiến không request nào được phép. Cách tốt hơn là định nghĩa cơ chế tổng hợp và trạng thái mặc định rõ từ đầu, rồi viết test cho xung đột.

### Ví dụ với firewall và network policy

Giả sử các rule mạng ban đầu là:

```text
allow frontend -> api:443
allow worker   -> api:443
allow api      -> db:5432
allow debug-host -> db:5432   # ngoại lệ từ đợt điều tra cũ
deny all other traffic        # mặc định
```

Có thể thay hai rule đầu bằng nhóm định danh đáng tin `api_clients` khi frontend và worker thực sự có cùng mục đích/quyền gọi API; **nhưng không nên gộp thành “cho phép mọi workload trong subnet gọi database”**.

Ngoại lệ `debug-host -> db` phải có chủ sở hữu, bằng chứng nhu cầu và thời hạn; nếu đã hết nhu cầu, xóa rule cùng đường truy cập tương ứng. Các engine firewall khác nhau có thứ tự rule, trạng thái kết nối và mặc định không giống nhau: phải xác minh **quyết định có hiệu lực** trong hạ tầng thật, không chỉ nhìn nội dung policy dạng văn bản.

## 8. Ngoại lệ được phép tồn tại như thế nào?

Một ngoại lệ có thể là nhu cầu nghiệp vụ hợp pháp: hỗ trợ khách hàng có ủy quyền, khôi phục dữ liệu khi sự cố hoặc truy cập vận hành tạm thời. Nhưng mỗi ngoại lệ phải được coi là **quyền tăng thêm có vòng đời**.

### Hợp đồng tối thiểu cho một ngoại lệ

| Trường | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Chủ thể | Ai hoặc workload nào được dùng ngoại lệ? | `support_user_12` |
| Mục đích | Nhiệm vụ/ticket nào cần quyền? | Ticket `INC-1042` |
| Hành động | Quyền nào được cấp thêm? | `report.read` |
| Tài nguyên | Đúng tài nguyên/tenant nào? | Báo cáo `R-8` của tenant B |
| Điều kiện | Phê duyệt, phân loại dữ liệu, MFA hay môi trường nào? | Đã có phê duyệt của owner tenant B |
| Thời hạn | Bắt đầu/kết thúc lúc nào? | Hai giờ trong ca hỗ trợ |
| Chủ sở hữu | Ai phê duyệt và chịu trách nhiệm thu hồi? | Quản trị tenant được ủy quyền |
| Bằng chứng | Ai dùng, khi nào, quyết định Allow/Deny nào? | Audit event với resource ID |
| Ràng buộc cứng | Điều gì ngoại lệ không thể vượt qua? | Không truy cập dữ liệu bị cấm chia sẻ |

**Những ngoại lệ không nên được phép:** bypass xác thực, tự cho qua khi policy timeout, tắt audit bắt buộc, cấp quyền toàn hệ thống chỉ vì một ticket hoặc dùng một tài khoản admin chung không truy vết.

### Vòng đời ngoại lệ

```mermaid
stateDiagram-v2
    [*] --> Requested: Có nhu cầu đặc biệt
    Requested --> Rejected: Không đủ quyền / trái chính sách
    Requested --> Approved: Phê duyệt đúng phạm vi
    Approved --> Active: Bắt đầu hiệu lực
    Active --> Expired: Quá thời hạn
    Active --> Revoked: Thu hồi / kết thúc nhiệm vụ
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
```

Việc “đặt lịch xóa” ngoại lệ không đủ để bảo đảm hết hiệu lực: **đường kiểm tra quyền phải xác minh hạn dùng tại thời điểm sử dụng**. Đồng thời, cache quyết định và token đã phát hành cần có TTL hoặc cơ chế thu hồi phù hợp. Một trạng thái `Approved` cũng không có nghĩa bắt đầu có quyền nếu chưa đạt điều kiện kích hoạt.

### Khi nào nên thay ngoại lệ bằng chức năng chuẩn?

Nếu một ngoại lệ lặp đi lặp lại ở nhiều tenant và thực sự phản ánh nhu cầu phổ biến, có thể thiết kế **capability chuẩn với điều kiện rõ** thay cho hàng loạt phê duyệt thủ công. Nhưng trước khi thay, cần xác định có nên cấp tính năng cho mọi tenant không, quyền đến đâu và các nhóm dữ liệu bị cấm.

Ví dụ: thay 40 rule “cho phép hỗ trợ xem toàn bộ dữ liệu tenant X” bằng chức năng **support access có yêu cầu, phê duyệt, scope và thời hạn**. Điều này đơn giản hóa cơ chế mà không biến nhân viên hỗ trợ thành người dùng có quyền đọc dữ liệu toàn cục.

## 9. Giảm logic lặp mà không tạo điểm hỏng duy nhất

Tập trung một chính sách vào một component dùng chung thường giúp giảm trùng lặp, nhưng phải phân biệt:

- **Nguồn quyết định chung:** cùng một logic và quy tắc được duy trì ở một nơi có kiểm soát.
- **Điểm thực thi:** mỗi đường truy cập liên quan đều phải thực thi quyết định, kể cả API, worker, service-to-service và export.
- **Lớp bảo vệ bổ sung:** database, IAM, mạng và giới hạn dữ liệu vẫn có thể giảm tác động nếu application policy bị lỗi hoặc bị vượt qua.

Một hệ thống phân quyền tập trung nhưng service vẫn có đường truy vấn DB trực tiếp bằng credential admin **không bảo đảm đã loại bỏ các ngoại lệ nguy hiểm**.

Nếu policy service trở thành phụ thuộc quan trọng, cần thiết kế độ sẵn sàng, versioning, cache có hạn dùng, audit và xử lý sự cố. Không nên dùng `catch { return true; }` chỉ để hệ thống “chạy tiếp” khi bộ đánh giá chính sách gặp lỗi.

### Ranh giới tin cậy của thông tin policy

Điều kiện như `tenantId`, `isAdmin`, `approvedBy`, `internalService` chỉ đáng tin khi được lấy/xác minh từ nguồn thích hợp.

- Header hoặc query string từ client là dữ liệu đầu vào, không tự chứng minh quyền.
- Claim trong token chỉ có ý nghĩa khi token được xác minh và phù hợp audience/scope.
- Worker cần xác minh nguồn công việc và trạng thái phê duyệt từ hệ thống đáng tin, không chỉ tin queue payload.
- Nhóm `internal` không nên tự động được phép làm mọi việc; danh tính của workload cần quyền theo nhiệm vụ.
- Policy có thể dùng metadata của tài nguyên để ra quyết định nhưng phải tránh đọc/lộ nội dung nhạy cảm trước khi quyền được xác nhận.

Đơn giản hóa số rule trong khi giữ các nguồn dữ liệu sai về độ tin cậy sẽ làm giảm độ an toàn, dù biểu đồ policy đẹp hơn.

## 10. Đo lường độ phức tạp của policy

Không có một con số “tối ưu” về rule count. Nên kết hợp các chỉ số liên quan đến hiểu biết và rủi ro.

| Chỉ số | Điều cần quan sát | Hạn chế |
| --- | --- | --- |
| Số rule đang hiệu lực theo tài sản/tenant | Phạm vi cần duy trì và review | Ít rule có thể vẫn cấp quyền quá rộng |
| Số ngoại lệ còn hiệu lực và quá hạn | Phụ thuộc vào cách xử lý đặc biệt | Một ngoại lệ nhỏ có thể ít rủi ro hơn một rule chung |
| Tỷ lệ rule trùng/chồng lấn | Nơi có thể giảm nhánh logic | Rule tương tự về text có thể khác ý nghĩa |
| Rule không có owner/giải thích | Khả năng quản trị và thu hồi | Cần xác minh tính thiết yếu trước khi xóa |
| Số điểm thực thi policy ngoài luồng chuẩn | Khả năng bypass và sai lệch | Điểm thực thi độc lập hợp lệ không phải duplication xấu |
| Độ bao phủ test Allow/Deny và lỗi | Mức kiểm chứng hành vi | Test có thể thiếu tổ hợp dữ liệu mới |
| Khả năng giải thích quyết định | Có thể truy ngược rule, version, actor/context? | Log không được lộ bí mật |
| Số lần thay đổi policy gây hồi quy | Chất lượng mô hình và quá trình review | Cần phân biệt lỗi nghiệp vụ với lỗi bảo mật |
| Thời gian từ yêu cầu ngoại lệ đến thu hồi | Vòng đời quyền đặc biệt | Đừng tối ưu thời gian bằng cách bỏ phê duyệt |

Thay vì chỉ báo cáo “giảm từ 120 còn 40 rule”, nên nói rõ: **tập quyền đã được giữ theo đúng phạm vi đã phê duyệt, các ngoại lệ không còn nhu cầu đã bị thu hồi, không còn đường bypass đã biết và có test chứng minh quyết định quan trọng**.

## 11. Quy trình refactor rule an toàn

### Bước 1 — Xác định phạm vi và yêu cầu bảo mật

Liệt kê tài sản, actor, hành động và những bất biến phải giữ nguyên. Ví dụ: “Không người dùng thuộc tenant A nào được sửa dữ liệu tenant B nếu không có ủy quyền hợp lệ theo chính sách”.

Chọn phạm vi cụ thể: policy báo cáo, policy firewall giữa service hoặc quyền truy cập một bucket. Tránh thay đồng thời tất cả loại rule khi chưa đủ bằng chứng.

### Bước 2 — Thu thập rule và ngoại lệ **đang có hiệu lực**

Kiểm kê từ source code, policy engine, API gateway, database, IAM, firewall và cấu hình triển khai. Với mỗi rule, ghi **owner, nguồn, version, phạm vi, thời hạn, mục đích và bằng chứng sử dụng**.

Đừng chỉ tìm chuỗi trong repository: có thể tồn tại rule do console vận hành tạo, feature flag, script migration hoặc quyền runtime không xuất hiện trong mã.

### Bước 3 — Chuẩn hóa mô hình quyết định

Biểu diễn rule theo cùng khung:

```text
principal / role / capability
+ action
+ resource / tenant
+ conditions / context
+ effect: ALLOW or DENY
+ precedence / mandatory constraints
+ owner / reason / version / expiry
```

Nhờ vậy có thể phát hiện rule trùng lặp, rule không thể đạt tới, xung đột và ngoại lệ vô thời hạn. Cần xem xét **ngữ nghĩa thực tế của policy engine**, vì thứ tự và cách gộp quyết định khác nhau có thể làm thay đổi quyền.

### Bước 4 — Đề xuất rule chuẩn và vòng đời ngoại lệ

Trích những điều kiện thật sự chung; loại bỏ rule không còn nhu cầu có bằng chứng; thay ngoại lệ lặp bằng capability có scope khi hợp lý. Giữ rào cản bắt buộc và các lớp bảo vệ độc lập.

Viết lý do cho từng thay đổi: rule nào được thay, vì sao tương đương, quyền nào được chủ động điều chỉnh và rủi ro còn lại.

### Bước 5 — Kiểm tra khác biệt trước/sau bằng dữ liệu đại diện

Tạo tập tình huống đủ đa dạng: tenant, vai trò, tài nguyên, trạng thái, thời hạn, quyền bị thu hồi, request không xác thực, lỗi phụ thuộc và đường nội bộ. Chạy cả policy cũ lẫn mới để so sánh quyết định.

| Quyết định cũ → mới | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `ALLOW → ALLOW` | Giữ quyền | Xác minh vẫn đúng ngữ cảnh và dữ liệu |
| `DENY → DENY` | Giữ từ chối | Xác minh thiếu quyền vẫn bị chặn |
| `ALLOW → DENY` | Thu hẹp quyền hoặc hồi quy chức năng | Cần chủ sở hữu kiểm tra mục đích, kế hoạch chuyển đổi |
| `DENY → ALLOW` | Mở quyền mới | Cần xem xét bảo mật/ủy quyền rõ ràng, đặc biệt với dữ liệu nhạy cảm |
| `ERROR → ALLOW` | Có nguy cơ fail-open | Không được chấp nhận nếu không có chính sách bảo vệ riêng phù hợp |

Có thể chạy đánh giá song song ở **chế độ shadow** với yêu cầu thật đã xử lý dữ liệu phù hợp, nhưng policy mới trong shadow **không được thực thi side effect** và không được làm lộ dữ liệu. Cần quản lý log kết quả, loại bỏ thông tin nhạy cảm và hiểu độ trễ/hiệu năng. Chế độ shadow là bằng chứng bổ sung, không thay test cho tình huống hiếm hoặc chưa xảy ra.

### Bước 6 — Kiểm thử tự động và triển khai theo từng phần

Ví dụ ma trận test cho quyền đọc báo cáo:

| Trường hợp | Quyết định mong đợi |
| --- | --- |
| Người dùng có `report.read` và thuộc tenant của tài nguyên | `ALLOW` nếu không vướng ràng buộc khác |
| Người dùng cùng tenant nhưng không có `report.read` | `DENY` |
| Người dùng có quyền đọc nhưng tài nguyên thuộc tenant khác | `DENY` nếu không có grant hợp lệ |
| Grant hợp lệ đúng report, actor và hạn dùng | `ALLOW` trong phạm vi grant và policy bắt buộc |
| Grant thuộc report khác, action khác hoặc đã hết hạn | `DENY` |
| Chủ thể không xác thực hoặc token sai audience | `DENY` |
| Policy bắt buộc cấm chia sẻ loại dữ liệu này | `DENY` dù có grant |
| Không thể tải policy hoặc thiếu thuộc tính cần thiết | Không cấp quyền, trả lỗi theo thiết kế |
| Job nền gọi đường xuất báo cáo | Phải kiểm tra identity/scope như hợp đồng riêng |
| Cache có quyết định cũ sau khi thu hồi grant | Không kéo dài quyền quá thời hạn/chính sách cho phép |

Triển khai theo phạm vi nhỏ và theo dõi các từ chối bất thường, lỗi policy, độ trễ và quyền mới được mở. Có phương án khôi phục **policy đúng phiên bản**, nhưng không tự động bật chế độ “allow all” để xử lý sự cố.

### Bước 7 — Xóa đường cũ và chốt bằng chứng

Khi các caller đã chuyển sang cơ chế mới, gỡ các nhánh `if`, feature flag và rule cũ không còn dùng; thu hồi grant/credential/exception hết hạn; cập nhật ADR, tài liệu và chủ sở hữu.

Nếu giữ đường cũ “để dự phòng” vô thời hạn, độ phức tạp ban đầu thường không thực sự giảm. Phương án dự phòng phải có thời hạn và không bỏ qua chính sách bắt buộc.

## 12. Mối quan hệ với các nguyên tắc secure design khác

### Least privilege — đặc quyền tối thiểu

Đơn giản hóa phải **giữ hoặc thu hẹp** quyền theo chủ thể, hành động, tài nguyên, điều kiện và thời hạn. Không gộp nhiều permission thành `admin` hoặc wildcard vì tiện quản lý.

### Secure defaults — mặc định an toàn

Không có rule `ALLOW` hợp lệ thì từ chối. Một ngoại lệ thiếu owner, thiếu phê duyệt, thiếu expiry hoặc thiếu context không nên trở thành quyền vô thời hạn.

### Defense in depth — phòng vệ chiều sâu

Giảm trùng lặp vô ích tại cùng một luồng điều kiện nhưng **giữ những lớp có khả năng giới hạn hậu quả độc lập**. Ví dụ phân quyền đối tượng tại service và quyền DB giới hạn theo workload có hai mục tiêu hỗ trợ nhau.

### Fail securely — lỗi theo hướng bảo vệ hệ thống

Nếu policy engine timeout, rule không tải được hoặc trạng thái grant không xác minh được, hệ thống không tự chuyển sang cho phép. Tùy tài sản và chức năng, cần trả lỗi vận hành phù hợp và giữ nguyên những bất biến bảo mật.

### Minimize attack surface — giảm bề mặt tấn công

Gỡ các đường legacy, điểm vào, ngoại lệ mạng, đặc quyền và component không còn nhu cầu giúp giảm bề mặt tấn công. Một rule hết hạn nhưng cổng debug vẫn mở là ví dụ cần kiểm tra **cả rule và khả năng thực thi**.

### Trust boundaries — ranh giới tin cậy

Quyết định tập trung vẫn phải xác minh nguồn dữ liệu ở từng ranh giới. Nếu policy dựa trên `tenantId` do client tự gửi, việc gộp 20 rule thành một rule không làm quyền truy cập trở nên đáng tin.

## 13. Những trường hợp không nên gộp rule

Có những tình huống số lượng rule cao là **hệ quả hợp lý của yêu cầu độc lập**, chẳng hạn:

- Dữ liệu có phân loại khác nhau và nghĩa vụ truy cập khác nhau.
- Tenant có chính sách cấm chia sẻ riêng, không thể thay bằng một policy mở chung.
- Tác vụ quản trị production cần phê duyệt hoặc giới hạn riêng.
- Network policy giữa các service cần giới hạn nguồn–đích cụ thể thay vì mở subnet rộng.
- Một số hành động yêu cầu xác thực mạnh hơn hoặc hai người phê duyệt độc lập.
- Các bước trong luồng dữ liệu được bảo vệ ở nhiều lớp vì rủi ro khi một lớp bị vượt qua.

Trong các trường hợp này, cách giảm độ phức tạp có thể là **cải thiện cấu trúc, đặt tên, ownership, tái sử dụng điều kiện và công cụ kiểm thử**, thay vì giảm số rule bằng việc mở rộng quyền.

Nguyên tắc thực tế: **đơn giản hóa mô hình và cách duy trì, đồng thời giữ tính phân biệt cần thiết của chính sách bảo mật.**

## 14. Sai lầm cần tránh

**“Mọi rule deny đều làm policy phức tạp, xóa bớt sẽ dễ hiểu hơn.”** Một số rule từ chối là bất biến bắt buộc. Xóa chúng chỉ để giảm số dòng có thể mở dữ liệu hoặc bỏ tách nhiệm vụ.

**“Nhóm nhiều vai trò vào một role lớn là economy of mechanism.”** Role quá rộng làm người dùng có quyền không phục vụ nhiệm vụ. Có thể chuẩn hóa capability mà không gộp toàn bộ quyền thành `admin`.

**“Dùng một policy service thì các service khác không cần kiểm tra quyền.”** Thành phần tập trung là nơi định nghĩa quyết định; từng đường truy cập vẫn cần thực thi và xác minh caller. Data layer còn có giới hạn quyền riêng.

**“Rule ít được gọi chắc chắn có thể xóa.”** Rule có thể bảo vệ backup, tác vụ cuối quý, tình huống khẩn cấp hoặc ngăn một kiểu tấn công hiếm. Cần xác minh nhu cầu và tác dụng của rule.

**“Cho phép ngoại lệ không thời hạn để giảm thủ tục.”** Ngoại lệ tồn dư trở thành quyền ngầm, khó thu hồi. Nên thiết kế quy trình yêu cầu, cấp có thời hạn và quản lý owner.

**“Gộp policy theo text là đủ.”** Hai rule giống từ khóa có thể khác tenant, thời hạn, danh tính, nguồn dữ liệu hoặc thứ tự ưu tiên. Cần so sánh **kết quả quyết định**, không chỉ cú pháp.

**“Nếu policy lỗi, cho phép để hệ thống không gián đoạn.”** Với hành động cần xác minh quyền, đây là đường fail-open. Cần thiết kế khả năng sẵn sàng và lỗi theo nguyên tắc fail securely.

## 15. Tình huống thực hành

### Tình huống A — Quyền theo tenant

Hệ thống có 30 rule dạng “user thuộc tenant X thì đọc báo cáo X”, một rule cho mỗi tenant. Developer đề xuất thay bằng `allow any authenticated user to read any report`.

*Gợi ý:* quy tắc mới mở quyền chéo tenant. Nên dùng một rule tổng quát `actor có report.read và được ủy quyền vào report.tenantId`; kiểm tra tenant bằng danh tính và thuộc tính đáng tin.

### Tình huống B — Ngoại lệ debug trong firewall

Có một rule `allow debug-host -> database:5432` được tạo cách đây sáu tháng, không còn ticket và không có chủ sở hữu.

*Gợi ý:* xác minh không có nhu cầu khôi phục/điều tra còn hiệu lực; nếu không, gỡ rule, thu hồi credential riêng và thử đường kết nối. Nếu vẫn cần truy cập khẩn cấp, dùng cấp quyền giới hạn theo yêu cầu và thời hạn.

### Tình huống C — Rule chồng lấn

Engine có `deny all unauthenticated` và `allow if trusted_internal_header`, trong đó header có thể do client bên ngoài tự gửi.

*Gợi ý:* xác minh nguồn danh tính và ranh giới tin cậy. Xóa hoặc sửa đường tin header; không chỉ đổi thứ tự rule. Service phải kiểm tra danh tính, policy và nguồn gửi theo thiết kế.

### Tình huống D — Hai lớp kiểm tra tenant

Service kiểm tra tenant theo principal, database có RLS đúng với ngữ cảnh kết nối. Nhóm phát triển muốn xóa RLS vì “đã có một rule ở application”.

*Gợi ý:* hai kiểm soát ở hai lớp giúp giảm hậu quả nếu endpoint thiếu điều kiện tenant. Có thể chuẩn hóa ngữ cảnh để giảm lỗi và bảo trì, nhưng không mặc định loại bỏ lớp độc lập.

### Tình huống E — Ngoại lệ lặp lại

Nhân viên hỗ trợ cần truy cập một báo cáo khách hàng trong hai giờ để xử lý ticket; hiện mỗi request đều đòi thêm hardcoded `if`.

*Gợi ý:* thiết kế support grant có principal, tài nguyên, action, tenant, owner, phê duyệt và thời hạn. Không mở quyền đọc toàn bộ dữ liệu khách hàng cho nhóm hỗ trợ.

### Tình huống F — Quyết định thay đổi ngoài ý muốn

Policy mới giúp giảm 80 rule xuống 15 rule. Test shadow báo 20 trường hợp `DENY → ALLOW` nhưng người triển khai cho rằng đó là “tác dụng bình thường của gộp”.

*Gợi ý:* mỗi thay đổi mở quyền phải được phân loại và phê duyệt rõ theo yêu cầu nghiệp vụ. Cần truy lại điều kiện đang bị mất và bổ sung test âm tính trước khi triển khai.

## 16. Checklist review trước khi thay đổi policy

1. Đã xác định tài sản, chủ thể, tài nguyên, hành động và **bất biến bảo mật** cần giữ nguyên chưa?
2. Rule và ngoại lệ **đang có hiệu lực** đã được kiểm kê từ cả code, policy engine, hạ tầng và runtime chưa?
3. Mỗi rule có owner, mục đích, nguồn và phạm vi rõ ràng không?
4. Có rule trùng, chồng lấn, không thể đạt tới hoặc ngoại lệ vô thời hạn nào cần xử lý không?
5. Cơ chế tổng hợp `ALLOW`/`DENY` có ngữ nghĩa, thứ tự ưu tiên và mặc định từ chối rõ ràng không?
6. Điều kiện chung có được tái sử dụng bằng capability/policy có cấu trúc mà **không mở rộng quyền** không?
7. Những ràng buộc bắt buộc như tenant, loại dữ liệu, xác thực và separation of duties có được giữ không?
8. Ngoại lệ còn cần thiết có principal, action, resource, hạn dùng, phê duyệt, audit và cơ chế thu hồi không?
9. Policy có dùng claim/header/tenant từ **nguồn đáng tin** ở từng ranh giới không?
10. API, worker, internal service, data store và các đường bypass có dùng quyết định nhất quán không?
11. Khi policy lỗi, thiếu rule, thiếu context hoặc grant hết hạn, hành động nhạy cảm có bị từ chối không?
12. Đã so sánh quyết định trước/sau cho các trường hợp `ALLOW → DENY` và `DENY → ALLOW`, kèm giải thích chưa?
13. Có test âm tính và test chức năng hợp lệ, bao gồm trường hợp tenant khác, quyền khác, cache và lỗi phụ thuộc chưa?
14. Việc chuyển đổi có version, audit, rollback an toàn và cách xóa đường cũ sau khi thành công chưa?
15. Số rule giảm có thực sự làm **đơn giản việc hiểu và kiểm chứng chính sách**, đồng thời giữ phòng vệ chiều sâu cần thiết không?

## Ghi nhớ

- **Economy of mechanism** ưu tiên cơ chế bảo mật đơn giản, dễ hiểu và dễ kiểm chứng; **giảm rule không đồng nghĩa nới quyền**.
- Gộp những điều kiện **tương đương về ngữ nghĩa**, không gộp các quyền khác tài nguyên, tenant hoặc ngữ cảnh chỉ vì chúng giống cú pháp.
- Định nghĩa **mặc định từ chối, thứ tự ưu tiên rõ ràng và rào cản bất biến** để tránh một rule hoặc ngoại lệ ghi đè kiểm soát bắt buộc.
- Ngoại lệ hợp lệ phải có **chủ thể, mục đích, phạm vi, thời hạn, phê duyệt, audit và thu hồi**; một đường fail-open không phải ngoại lệ.
- Kiểm chứng cải tiến bằng **so sánh quyết định trước/sau, kiểm thử trường hợp từ chối và giám sát**, đồng thời giữ các lớp bảo vệ độc lập có giá trị.

Khi review một policy, hãy hỏi: **“Nếu xóa hoặc gộp rule này, chính xác những ai sẽ có thêm quyền, mất quyền hoặc đi qua ranh giới tin cậy nào khác?”** Nếu chưa trả lời được bằng mô hình và bằng chứng kiểm thử, tập rule chưa đủ rõ để đơn giản hóa một cách an toàn.
