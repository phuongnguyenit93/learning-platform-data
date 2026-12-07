# Đánh giá tác động đến dữ liệu, tài khoản và hoạt động nghiệp vụ

## 1. Đánh giá tác động là gì và vì sao quyết định ưu tiên phụ thuộc vào nó?

Khi một công cụ **SAST** như **Semgrep** hoặc **CodeQL** phát hiện đường dữ liệu nghi ngờ, hoặc **DAST** như **OWASP ZAP** đưa ra cảnh báo trên ứng dụng đang chạy, bước tiếp theo không phải mặc định sửa theo thứ tự scanner liệt kê. Người phân tích phải xác định **nếu vấn đề được khai thác trong một bối cảnh cụ thể, điều gì sẽ xảy ra với dữ liệu, tài khoản, người dùng, hệ thống và quy trình kinh doanh**.

Ví dụ, hai findings đều được gắn nhãn `High`:

- Một endpoint test công khai trả lại tên sản phẩm thử đã có trên website; dù có một vấn đề kiểm tra đầu vào, **tác động đến dữ liệu riêng tư chưa được chứng minh**.
- Một API đơn hàng cho phép tài khoản `alice-blue` đọc thông tin thanh toán tổng hợp của `carol-red` ở tenant khác; đây là **vi phạm ranh giới truy cập** có tác động rõ tới tính bí mật dữ liệu, ngay cả khi scanner chưa đánh giá chính xác số lượng bản ghi có thể bị ảnh hưởng.

Điểm quan trọng: **một nhãn severity của công cụ là tín hiệu ban đầu, không phải kết luận về tác động nghiệp vụ**. Mức ưu tiên sửa lỗi nên xét đồng thời: tài sản bị ảnh hưởng, khả năng và điều kiện khai thác, phạm vi tiếp xúc, mức tin cậy của bằng chứng, các kiểm soát bù trừ, tính cấp bách nghiệp vụ và chính sách chấp nhận rủi ro.

Trong mô-đun **DEVSECOPS_SAST_DAST**, bài học này kết nối kết quả quét mã nguồn, quét runtime, xác minh cảnh báo sai và **quy trình ưu tiên xử lý trong CI/CD**. Các ví dụ chỉ dùng dữ liệu tổng hợp, môi trường thử được cấp phép và không yêu cầu thực hiện hành vi gây tổn hại.

**Sau bài học, người đọc có thể:**

1. Phân biệt **finding, vulnerability, exploitability, impact, severity, priority và confidence**.
2. Lập bảng tác động đến **dữ liệu**, **tài khoản/quyền** và **nghiệp vụ** theo ba chiều confidentiality–integrity–availability.
3. Xác định **blast radius**, điều kiện tiên quyết, phạm vi người dùng/tenant và hậu quả trực tiếp/gián tiếp.
4. Dùng bằng chứng từ **Semgrep, CodeQL, ZAP và API tests** để không thổi phồng hay xem nhẹ findings.
5. Xây hồ sơ triage, ma trận ưu tiên, quyết định sửa và bằng chứng retest có thể đưa vào CI/CD.

## 2. Những thuật ngữ không được đánh đồng

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Finding/alert** | Công cụ hoặc phép kiểm ghi nhận dấu hiệu gì? | CodeQL đánh dấu một luồng dữ liệu tới SQL sink |
| **Vulnerability** | Có điểm yếu thực tế vi phạm chính sách bảo mật không? | Query ghép input trái phép mà thiếu xử lý an toàn |
| **Exploitability/feasibility** | Với quyền và điều kiện nào hành vi có thể xảy ra? | User thường có thể gọi route sau đăng nhập |
| **Impact** | Nếu điều kiện xảy ra, tài sản/hoạt động bị ảnh hưởng thế nào? | Đọc đơn hàng của user khác; sửa giá đã lưu |
| **Severity** | Mức độ nghiêm trọng của điểm yếu theo phương pháp chấm đã chọn? | Cao do quyền bị vượt và dữ liệu riêng tư lộ |
| **Priority** | Nhóm cần làm gì trước, vào thời điểm nào? | Khắc phục trước release vì ảnh hưởng nhiều tenant |
| **Confidence** | Bằng chứng đã đủ để khẳng định những gì? | Có DAST reproduction và snapshot trước–sau |
| **Exposure** | Bề mặt bị tiếp cận rộng đến đâu? | Public Internet, chỉ VPN hay chỉ admin workflow |
| **Residual risk** | Sau khi có guard/kiểm soát bù trừ, còn nguy cơ gì? | Chỉ role đặc biệt, có audit và phê duyệt thứ hai |

**Tác động tiềm năng** có thể được mô tả trước khi tái hiện, nhưng phải ghi đó là **giả thuyết**, không phải tổn thất đã xảy ra. Ngược lại, tìm thấy một lỗ hổng có tác động nhỏ trong môi trường thử không có nghĩa phiên bản production chắc chắn cũng chỉ có tác động nhỏ: dữ liệu thật, role, tenant và cấu hình có thể khác.

### 2.1. Ba tầng kết luận

1. **Observed:** đã quan sát hành vi với fixture tổng hợp, đúng role và build, có oracle.
2. **Plausible:** dựa trên source–sink, policy và architecture, tác động có cơ sở nhưng chưa quan sát hết.
3. **Unknown:** chưa có thông tin đủ về quyền, dữ liệu hoặc điều kiện; phải ghi khoảng trống và owner xác minh.

Không chuyển `unknown` thành `none` chỉ để báo cáo trông xanh. Không biến `plausible` thành `confirmed` khi bằng chứng mới ở mức tĩnh.

## 3. Khung tác động CIA và ba nhóm tài sản

**CIA** gồm **Confidentiality (bí mật)**, **Integrity (toàn vẹn)** và **Availability (sẵn sàng)**. Mỗi chiều cần được đánh giá đối với ít nhất ba nhóm: **dữ liệu**, **tài khoản/quyền** và **dịch vụ/quy trình nghiệp vụ**.

| Nhóm | Confidentiality | Integrity | Availability |
|---|---|---|---|
| **Dữ liệu** | Người không được phép đọc hồ sơ, giao dịch, tài liệu | Thông tin giá, số dư, địa chỉ hoặc audit bị sửa | Dữ liệu bị xóa/không đọc được/không khôi phục đúng |
| **Tài khoản** | Lộ thông tin đăng nhập, session, recovery factors | Đổi email, role, MFA state hoặc owner trái phép | Chủ tài khoản bị khóa, mất quyền truy cập |
| **Nghiệp vụ** | Lộ điều khoản hợp đồng, báo giá, chiến lược | Duyệt đơn, xuất kho, hoàn tiền hoặc tính giá sai | Dịch vụ đặt hàng/đối soát ngừng hoạt động |

Một finding có thể tác động **nhiều chiều**. Ví dụ BOLA trên API tải tài liệu chỉ đọc thường ưu tiên đánh giá **bí mật dữ liệu**, nhưng nếu cùng route có method cập nhật/xóa thì phải kiểm tra **toàn vẹn** và **sẵn sàng** riêng, không suy tất cả tác động từ một `GET`.

### 3.1. Phân biệt tác động trực tiếp với tác động dây chuyền

- **Trực tiếp:** Alice đọc được marker riêng của Bob trong response; hoặc sửa được `approved=true` trên tài nguyên không có quyền.
- **Dây chuyền:** thông tin thu được có thể được dùng để gian lận, gây mất niềm tin, làm gián đoạn quy trình đối soát.

Tác động dây chuyền cần mô tả **điều kiện nối giữa các bước**; không khẳng định chắc chắn “mất toàn bộ tiền” chỉ vì scanner báo một điểm input chưa xác minh.

## 4. Mô hình ví dụ xuyên suốt: ứng dụng đặt hàng đa tenant

Giả sử hệ thống staging thử nghiệm có các đối tượng:

| Đối tượng | Tenant | Role/chủ sở hữu | Dữ liệu/hoạt động được phép |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `CUSTOMER` | Xem, tạo và hủy đơn của Alice theo trạng thái |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | Quản lý đơn của Bob; không đọc đơn Alice nếu không chia sẻ |
| `carol-red` | `tenant-red` | `CUSTOMER` | Dữ liệu riêng trong tenant red |
| `agent-blue` | `tenant-blue` | `SUPPORT` | Hỗ trợ đơn blue theo policy giới hạn |
| `admin-blue` | `tenant-blue` | `TENANT_ADMIN` | Quản lý quyền trong tenant blue theo quy trình |
| `order-a` | `tenant-blue` | Alice | Giá, mặt hàng, địa chỉ và trạng thái |
| `order-b` | `tenant-blue` | Bob | Đơn và thông tin thử của Bob |
| `order-c` | `tenant-red` | Carol | Đơn và tài liệu thử thuộc tenant red |

Ứng dụng giả định có `GET /api/orders/{id}`, `PATCH /api/orders/{id}`, `POST /api/orders` và `GET /api/me`. Có thể dùng marker `SYNTHETIC_ORDER_A`, `SYNTHETIC_ORDER_B`, `SYNTHETIC_ORDER_C` để chứng minh phân quyền **mà không dùng PII hoặc đơn hàng thật**.

Ba vấn đề được chọn để so sánh xuyên suốt:

1. **BOLA/IDOR đọc:** Alice xem được `order-b`.
2. **Mass assignment ghi:** Alice tự gửi `"approved": true` hoặc `"unitPrice": 1`.
3. **Khả năng gián đoạn:** một route xử lý báo cáo lớn không có giới hạn tài nguyên đủ chặt trong staging.

Mỗi vấn đề có **tài sản, actor, preconditions, bằng chứng và tác động khác nhau**. Không được gom tất cả thành một điểm `High` chỉ vì cùng API.

## 5. Tài sản: bước đầu tiên trước khi chấm mức độ ảnh hưởng

Muốn đánh giá impact, trước hết phải biết **điểm yếu có thể chạm tới tài sản nào**. Một route như `/api/orders` có thể trả các field rất khác nhau theo role và cấu hình.

```mermaid
flowchart TD
    A["SAST/DAST finding"] --> B["Xác nhận route, method, build, environment"]
    B --> C["Xác định asset: data/account/business"]
    C --> D["Nguồn kiểm soát của actor + preconditions"]
    D --> E["Đường hành vi đến điểm yếu / sink"]
    E --> F{"Bằng chứng đạt tới tác động nào?"}
    F -- "Observed" --> G["Ghi tác động đã xác minh"]
    F -- "Plausible" --> H["Ghi giả thuyết + kiểm tra bổ sung"]
    F -- "Unknown" --> I["NEEDS_REVIEW/BLOCKED và owner"]
    G --> J["Xếp ưu tiên + sửa + regression"]
    H --> J
```

### 5.1. Bảng kiểm kê tài sản liên quan finding

| Trường | Ví dụ | Vì sao cần |
|---|---|---|
| `asset_name` | Customer order documents | Biết tài sản cần bảo vệ |
| `owner` | Order Service team | Có người xác nhận nghiệp vụ và xử lý |
| `data_class` | Thông tin khách hàng nội bộ | Mức nhạy cảm, nghĩa vụ kiểm soát |
| `criticality` | Cao với luồng thanh toán, trung bình với catalog | Xác định mức gián đoạn chấp nhận được |
| `identity_boundary` | User owner + tenant | Oracle phân quyền |
| `environment` | isolated-staging | Phạm vi bằng chứng |
| `reachable_route` | `GET /api/orders/{id}` | Xác định phương thức khai thác/kiểm tra |
| `downstream_systems` | Reporting, fulfillment, audit | Xác định tác động dây chuyền |

**Không nên tự đoán giá trị dữ liệu hoặc SLA**: cần xác nhận từ product owner, data owner, SRE, security và hợp đồng thực tế. Có thể đánh giá sơ bộ để triage, nhưng ghi rõ phần chưa xác nhận.

## 6. Đánh giá tác động đến tính bí mật dữ liệu

Các câu hỏi cần trả lời:

1. **Dữ liệu nào** có thể bị đọc trái phép: thông tin công khai, hồ sơ tài khoản, dữ liệu tài chính, bí mật cấu hình, token hay tài liệu nội bộ?
2. **Ai** có thể đọc: anonymous, user thường, cùng tenant khác owner, tenant khác hay chỉ admin?
3. **Phạm vi**: một bản ghi thử, tất cả bản ghi của một user, nhiều tenant hay một dataset rộng? Có bằng chứng hay mới là giả thuyết?
4. **Điều kiện lặp lại**: ID phải biết trước, có list endpoint, pagination, search hoặc query filter làm tăng phạm vi không?
5. **Kiểm soát bù trừ**: các guard, scope tokens, redaction, rate limit và audit có thực thi ở điểm này không?
6. **Dữ liệu có thể bị dùng tiếp** để làm gì; điều gì chỉ là kịch bản có điều kiện?

| Mức mô tả tác động | Ví dụ tình huống | Cách ghi có trách nhiệm |
|---|---|---|
| **Chưa xác định** | Scanner báo response chứa field nhưng chưa biết quyền | “Cần xác minh asset và actor”; không ghi “lộ data” |
| **Giới hạn đã quan sát** | Alice đọc marker tổng hợp của đúng một đơn Bob | “Cross-owner read confirmed cho 1 fixture” |
| **Tương đối rộng, có cơ sở** | Cùng guard lỗi ở một nhóm route đã kiểm tra | Mô tả các route/role đã xác minh, phần còn lại cần review |
| **Nhiều tenant, có bằng chứng** | Alice đọc dữ liệu tổng hợp Carol tenant red | “Cross-tenant boundary violated” trong phạm vi thử |
| **Toàn bộ dữ liệu** | Chỉ khi đủ chứng cứ về khả năng enumerate/export toàn bộ | Không tuyên bố chỉ từ một response thành công |

### 6.1. Không khai thác hàng loạt để chứng minh blast radius

Trong kiểm thử có quyền, **không cần thu thập nhiều dữ liệu thật** để đánh giá mức độ nghiêm trọng. Có thể dùng **ba bản ghi tổng hợp và code review/query logic** để đưa ra một giả thuyết có căn cứ về phạm vi, rồi xác minh cùng data owner. Nếu phải làm rõ cơ chế list/query, dùng dataset giả, budget nhỏ và không vượt quyền đã phê duyệt.

## 7. Đánh giá tác động đến tính toàn vẹn dữ liệu

Một lỗi chỉ cho đọc khác một lỗi cho **ghi, cập nhật, phê duyệt hoặc xóa**. Tính toàn vẹn đặc biệt quan trọng khi hệ thống dùng dữ liệu để ra quyết định hoặc phát sinh giao dịch downstream.

Ví dụ một object nội bộ:

```json
{
  "orderId": "order-a",
  "tenantId": "tenant-blue",
  "ownerId": "alice-blue",
  "status": "DRAFT",
  "quantity": 2,
  "unitPrice": 250,
  "totalAmount": 500,
  "approved": false
}
```

Một endpoint cập nhật ghi chú chỉ nên cho nhận:

```json
{
  "customerNote": "Leave at synthetic test desk"
}
```

Nếu request do Alice gửi thêm `"approved": true` hoặc `"unitPrice": 1` và hệ thống **lưu thật** giá trị, đây là tác động đến **toàn vẹn nghiệp vụ**, không chỉ một lỗi validation. Kiểm chứng phải đọc trạng thái trước–sau, audit events và các giá trị tính toán.

### 7.1. Câu hỏi chấm tác động toàn vẹn

| Câu hỏi | Ví dụ |
|---|---|
| Field nào bị thay đổi? | `role`, `amount`, `approved` hay chỉ `displayName`? |
| Chỉ trên bản ghi của chính caller hay bản ghi người khác? | Cùng owner, cross-owner, cross-tenant |
| Có thể đảo ngược không? | Ghi chú có thể sửa lại; một payment event không dễ khôi phục |
| Có kiểm tra chéo server-side? | Price được tính lại từ pricing service? |
| Có tác động downstream? | Tạo shipment, invoice, notification, audit decision |
| Dữ liệu tồn tại bao lâu? | Chỉ trong response tạm hay persisted trong database/queue? |
| Có giới hạn khối lượng? | Một order, batch edit hay bulk API |

**Response `200` không chứng minh thay đổi đã lưu**, và `403` không chứng minh không có partial write. Kiểm tra transaction, side effect, row state và event processing trong staging mới cho bằng chứng vững hơn.

## 8. Đánh giá tác động đến tính sẵn sàng

Availability impact là khả năng một điểm yếu làm **gián đoạn chức năng, tiêu thụ tài nguyên hoặc khiến hệ thống không phục vụ được người dùng hợp lệ**. Các ví dụ gồm input gây parser tiêu thụ CPU/memory, truy vấn dữ liệu tốn tài nguyên, upload không giới hạn, deadlock hoặc quota bị chiếm.

**Không dùng công cụ DAST để chủ động gây sự cố thật.** Khi cần kiểm tra giả thuyết DoS/resource exhaustion, nên:

- Sử dụng staging/cô lập có giới hạn tài nguyên và dữ liệu giả.
- Kiểm thử gần ngưỡng cấu hình với **ngân sách nhỏ**, hoặc unit/integration test mock giới hạn.
- Xác định stop condition: số request, thời gian, CPU/memory, `429`, `5xx`, queue lag.
- Quan sát rate limit, per-user quota, timeouts, cancellation, circuit breaker và cleanup.
- Đánh giá với SRE theo SLO/RTO/RPO nghiệp vụ, không tự bịa thời gian mất dịch vụ.

### 8.1. Không quy đổi mọi `500` thành “dịch vụ bị đánh sập”

Một `500` trên một request **chưa chứng minh** mất availability của cả dịch vụ. Nó có thể là lỗi validation, dependency hoặc môi trường thử. Tác động availability đòi hỏi bằng chứng về **thời lượng, phạm vi request/user, khả năng phục hồi và tài nguyên bị ảnh hưởng**.

| Dấu hiệu | Cần kiểm tra thêm | Kết luận chưa được phép |
|---|---|---|
| Một request trả `500` | Repro, log, route, user, thời gian | “Toàn hệ thống ngừng hoạt động” |
| Timeout route report | Payload, dataset, timeout từng lớp | “Có thể gây DoS hàng loạt” nếu chưa có guard/limit analysis |
| `429 Too Many Requests` | Policy rate limit và retry | “Hệ thống bị DoS” |
| File vượt giới hạn bị từ chối | Có tệp tạm/queue/resource leak không | “Không có rủi ro tài nguyên” trong mọi nhánh |

## 9. Tài khoản: mật khẩu, phiên và quyền có những tác động khác nhau

Với tài khoản, cần phân biệt **lộ dữ liệu xác thực**, **chiếm hoặc chi phối phiên**, **đổi thuộc tính account** và **nâng quyền**. Các cảnh báo này không tương đương.

| Kịch bản | Tác động tiềm năng | Tiền điều kiện cần xác minh |
|---|---|---|
| Cookie phiên thiếu `HttpOnly` | Giảm một lớp phòng thủ; script cùng origin có thể đọc cookie nếu cookie không HttpOnly | Có XSS thực không? Cookie có chứa session token nhạy cảm không? |
| Session cookie được gửi trong bối cảnh không phù hợp | Rủi ro request không mong đợi/CSRF tùy workflow | SameSite, CSRF token, Origin checks và method |
| Reset password token không ràng buộc đúng user | Có thể ảnh hưởng quyền kiểm soát tài khoản | Token lifecycle, auth state, user mapping và test fixture |
| Mass assignment `role/isAdmin` | Nâng quyền nếu thay đổi có hiệu lực | Database, permission enforcement, request tiếp theo |
| Đổi email phục hồi trái phép | Có thể dẫn đến mất quyền account | Xác minh email, step-up auth, workflow và side effects |
| BOLA đọc hồ sơ người khác | Lộ thông tin tài khoản | Owner/tenant và dữ liệu trả |
| Lỗi logout/thu hồi phiên | Session cũ còn truy cập được | Token expiration/revocation và test session thật |

**Không gọi tất cả các tình huống trên là Account Takeover (ATO).** ATO cần bằng chứng hoặc một chuỗi điều kiện đáng tin cho thấy đối tượng không có quyền có thể **điều khiển tài khoản**. Một cookie thiếu cờ bảo vệ tự nó chỉ là **yếu kém cấu hình/defense-in-depth** khi chưa có đường truy cập cookie hoặc điều khiển phiên.

### 9.1. Cấp quyền và phạm vi đặc quyền

Nâng từ `CUSTOMER` lên `TENANT_ADMIN` có thể ảnh hưởng nhiều user **trong tenant đó**; nâng lên quản trị toàn hệ thống có blast radius rộng hơn. Cần xác minh **permission thực tế**, không chỉ thấy tên role thay đổi trong JSON. Một field được sửa nhưng backend không bao giờ dùng để cấp quyền có thể có impact khác với việc role thay đổi và mở chức năng quản trị thật.

## 10. Tác động nghiệp vụ: từ bản ghi kỹ thuật đến quy trình thực

Business impact đòi hỏi hiểu **workflow end-to-end**, không chỉ API status. Một lỗi đầu vào có thể làm sai nghiệp vụ ngay cả khi không có dữ liệu cá nhân bị lộ.

| Quy trình | Tài sản/quy tắc quan trọng | Tác động có thể xảy ra |
|---|---|---|
| Đặt hàng | Giá, số lượng, sản phẩm, chủ đơn | Đơn hàng giá sai hoặc chuyển chủ |
| Thanh toán | Tính đúng số tiền, ghi nhận idempotency | Bản ghi thanh toán trùng/sai trạng thái |
| Hoàn tiền | Approval, mức giới hạn, tách nhiệm vụ | Hoàn tiền trái quy trình |
| Phê duyệt | Quyền role, audit, 4-eyes control | Bỏ qua bước xét duyệt |
| Giao hàng | Địa chỉ, trạng thái shipment | Giao sai địa chỉ hoặc sai đối tượng |
| Đối soát | Giao dịch, bảng tổng hợp, số liệu | Sai báo cáo tài chính hoặc mất tính đối chiếu |
| Hỗ trợ khách hàng | Chỉ xem đúng hồ sơ được phân quyền | Lộ dữ liệu hoặc sửa account trái phép |
| Reporting/export | Định dạng/giới hạn dữ liệu và quyền export | Lộ báo cáo, ngắt dịch vụ do xử lý quá lớn |

**Một lỗi kỹ thuật có thể tác động đồng thời cả ba nhóm tài sản**. Ví dụ bypass duyệt hoàn tiền ảnh hưởng **toàn vẹn giao dịch**, **đặc quyền người vận hành** và **chi phí/uy tín nghiệp vụ**. Nhưng không tự chuyển một request mẫu thành ước tính tiền thất thoát; phần định lượng cần tham số do owner cung cấp.

### 10.1. Điểm kiểm soát nghiệp vụ nào đã bị bỏ qua?

Hãy viết thành câu cụ thể: “User `CUSTOMER` không được tự chuyển đơn từ `DRAFT` sang `PAID`” hoặc “Một yêu cầu hoàn tiền vượt hạn mức cần phê duyệt thứ hai”. Khi ca test chứng minh server bỏ qua kiểm soát đó, tác động được gắn **quy tắc nghiệp vụ** rõ ràng. Một câu chung như “business logic vulnerability” không đủ để ưu tiên.

## 11. Blast radius: phạm vi người dùng, tenant, dữ liệu và thời gian

Blast radius là **phạm vi tiềm năng của hậu quả**, không chỉ mức nghiêm trọng của một bản ghi thử.

| Chiều phạm vi | Trường cần đánh giá | Cách chứng minh an toàn |
|---|---|---|
| **Số người/role** | Chỉ self, một account, nhiều user, admin? | Fixture A/B và code policy |
| **Tenant** | Cùng tenant hay xuyên tenant? | Marker A/B/Carol của tenant khác |
| **Loại dữ liệu** | Public, nội bộ, PII, tài chính, secret? | Data classification từ owner |
| **Bề mặt** | Một method/route hay nhiều service? | Route inventory, SAST call graph |
| **Khối lượng** | Một record hay bulk/list/export? | Review pagination/query/scopes; không cần lấy data thật |
| **Thời gian** | Chỉ một phiên, tồn tại lâu, phụ thuộc token TTL? | Auth/session/config history |
| **Tác động downstream** | Queue, webhook, billing, fulfillment | Audit/event traces trên staging |
| **Môi trường** | Staging-only, production, canary? | Build digest, deployment, config revision |

**Không được tự khẳng định toàn bộ hệ thống lộ** chỉ vì đọc được một fixture. Có thể ghi hai mức: `observed_scope` (đã xác minh) và `potential_scope` (có cơ sở từ source/architecture). Nhờ vậy báo cáo vừa hữu ích cho ưu tiên khẩn, vừa không thổi phồng.

## 12. Điều kiện khai thác và chuỗi tác động

Một finding có thể chỉ dẫn đến tác động nếu nhiều điều kiện cùng xảy ra:

```mermaid
flowchart TD
    A["Actor có quyền truy cập route?"] -->|Có| B["Input do actor điều khiển tới được sink?"]
    A -->|Không| U["Chưa có đường truy cập chứng minh"]
    B -->|Có| C["Guard/authz/validation có ngăn?"]
    B -->|Không| V["Finding có thể không reach được"]
    C -->|Có| W["Xác minh guard và bối cảnh"]
    C -->|Không| D["Tác động trực tiếp lên dữ liệu/tài khoản"]
    D --> E{"Có downstream workflow kích hoạt?"}
    E -->|Có| F["Tác động nghiệp vụ có điều kiện"]
    E -->|Không| G["Giới hạn ở tác động đã quan sát"]
```

Ví dụ: một DOM XSS sink có thể tồn tại nhưng chỉ nhận constant string; tác động ATO chưa có đường khả thi. Một API cho user thường đổi `approved` nhưng chỉ áp dụng cho order ở `DRAFT` có thể vẫn là lỗi nghiệp vụ, nhưng phạm vi khác với việc được thay đổi mọi đơn đã thanh toán.

### 12.1. Mỗi mắt xích cần bằng chứng riêng

| Mắt xích | Nguồn bằng chứng |
|---|---|
| Attacker/caller có thể tới route | API inventory, auth test, browser workflow |
| Input tới sink | SAST taint/data flow và log/tracing đã làm sạch |
| Guard không chặn | Code review, negative/positive tests đúng session |
| State thực thay đổi | Database snapshot, API đọc lại, audit event |
| Downstream nhận event | Message queue test, fake email/webhook, transaction log |
| Blast radius rộng hơn | Architecture/policy review, fixture A/B/tenant, không cần bulk extract |

Một trong các mắt xích chưa được xác minh phải ghi **điều kiện chưa biết**. Một mô tả tấn công lý thuyết có thể giúp triage sơ bộ nhưng không thay thế bằng chứng vận hành.

## 13. SAST, DAST và kiểm thử nghiệp vụ cung cấp chứng cứ khác nhau

| Phương pháp | Tốt nhất để làm gì? | Không tự chứng minh |
|---|---|---|
| **Semgrep pattern/taint** | Tìm API/sink và đường input đáng ngờ, kiểm tra guard có thể thiếu | Tác động trên runtime, permission model đầy đủ |
| **CodeQL data flow** | Theo source–sink liên thủ tục, call graph và context code | Route đã deploy, nhánh thực sự được gọi trong môi trường |
| **OWASP ZAP** | Quan sát HTTP, headers, session, một số hành vi runtime | Giá trị dữ liệu thật, tác động nghiệp vụ và mọi role |
| **API/integration tests** | Kiểm tra owner/tenant, state transitions và before–after | Mọi route/nhánh hoặc production tương đương |
| **Browser E2E/DevTools** | Xác minh XSS/CORS/cookie/CSRF/browser behavior | Quyền backend hoặc tổn thất toàn hệ thống chỉ từ UI |
| **Service/data owner review** | Xác nhận ý nghĩa dữ liệu, quy trình và hậu quả | Đường khai thác kỹ thuật nếu chưa có bằng chứng |
| **SRE observability** | Đo phạm vi và khả năng phục hồi khi lỗi availability | Attacker có thể kích hoạt chỉ từ một metric |

Một phương pháp tốt là **SAST tìm đường nghi ngờ → DAST/API test kích hoạt điều kiện hợp lệ → data/business owner xác nhận hậu quả → ghi severity và priority có bằng chứng**.

### 13.1. Không coi cảnh báo từ hai công cụ là hai lỗ hổng nếu cùng nguyên nhân

Semgrep và CodeQL có thể cùng báo SQL query xây chuỗi ở một sink; ZAP có thể ghi nhận response bất thường ở route tương ứng. Triage phải liên kết **source–sink, build version, route, input và guard**, rồi quyết định đây là **một logical finding với nhiều occurrence** hay các lỗi riêng. Không cộng severity hoặc số lượng findings để suy ra mức impact.

## 14. Mức tin cậy và giới hạn bằng chứng

Một record triage tốt luôn nói **đã nhìn thấy gì** và **chưa nhìn thấy gì**.

| Tầng bằng chứng | Ví dụ | Kết luận hợp lệ |
|---|---|---|
| **Pattern/config** | Rule Semgrep báo `innerHTML` | Có code path cần review |
| **Reachability** | Input tổng hợp xuất hiện trong DOM | Nguồn đã tới sink hoặc vùng render |
| **Controlled behavior** | User A đọc được marker user B | Lỗi bảo mật theo oracle trong phạm vi thử |
| **Persisted outcome** | Field `approved` thay đổi trong DB | Có tác động toàn vẹn đã xác minh |
| **Workflow consequence** | Job giả lập xuất hàng/hoàn tiền chạy trái policy | Hậu quả nghiệp vụ được xác minh trong lab |

**`0 findings` không phải bằng chứng không có tác động.** Nếu ZAP bị chặn ở login, CodeQL bỏ qua module hoặc Semgrep chỉ quét file JavaScript trong khi bug ở Java, hãy ghi `BLOCKED/NOT_ASSESSED` thay vì PASS.

### 14.1. Một response không đủ

Ví dụ `403` có thể đến từ thiếu CSRF chứ không phải guard owner; `200` có thể chỉ là HTML trang login; `500` có thể là lỗi parser vô hại. Cần xác định **status + body + route + actor + state + side effect**. Với integrity tests, so snapshot trước–sau; với confidentiality, so marker thuộc đúng tài khoản; với availability, quan sát giới hạn và phục hồi an toàn.

## 15. CVSS, CWE, EPSS và nhãn scanner: sử dụng đúng mục đích

Khi tổ chức dùng các hệ thống đánh giá chuẩn hóa, cần tránh nhầm chức năng của chúng:

- **CWE** mô tả **loại điểm yếu** (ví dụ nhóm kiểm soát truy cập, injection hoặc xử lý dữ liệu), không tự định lượng impact của tài sản nghiệp vụ.
- **CVSS** cung cấp khung chấm **severity kỹ thuật** dựa trên những đặc tính đã xác định; cách xử lý impact/threat/environment phụ thuộc **phiên bản CVSS và policy**. Không tự bịa một vector hay gán điểm chính xác khi thiếu tiền điều kiện.
- **EPSS** là ước lượng xác suất lỗ hổng đã định danh sẽ bị khai thác trong tự nhiên trong một khoảng thời gian xác định theo mô hình, **không phải thang đo tác động**. Không suy một finding tùy chỉnh chưa có mapping phù hợp phải có EPSS riêng.
- **Severity của scanner** là đánh giá sơ bộ dựa trên rule và confidence; nó không thay phân loại dữ liệu, quyền và tác động doanh nghiệp.
- **Business priority** là quyết định vận hành kết hợp impact, khả năng khai thác, độ phơi bày, evidence, deadline và chính sách của tổ chức.

| Dữ liệu | Dùng để làm gì? | Sai lầm cần tránh |
|---|---|---|
| CWE | Gắn taxonomy cho root cause | Coi mã CWE là điểm severity |
| CVSS | Thảo luận kỹ thuật có cấu trúc | Sao chép điểm từ alert không khớp context |
| EPSS | Bổ sung tín hiệu khai thác thực tế cho đối tượng phù hợp | Xem xác suất là mức mất mát |
| KEV/active exploitation intelligence nếu đã xác minh | Nhận diện tính cấp bách theo chính sách | Gán nhầm một finding custom cho một CVE không liên quan |
| Data classification | Xác nhận sensitivity | Coi mọi JSON là PII |
| Business impact assessment | Đánh giá hậu quả quy trình | Dùng ước tính tiền không được owner xác nhận |

**Khi cần ra quyết định cấp bách**, không đợi một số điểm “đẹp” mới cho xử lý. Nếu DAST đã xác minh user đọc data tenant khác hoặc thao tác thanh toán giả bị thực hiện trái quyền, đó là bằng chứng đủ để chuyển xử lý khẩn theo chính sách, ngay cả khi chưa định lượng được số lượng người bị ảnh hưởng.

## 16. Xây ma trận ưu tiên có căn cứ

Một bảng thực hành có thể đánh giá từng chiều theo **cao/trung bình/thấp/chưa rõ**, thay vì cộng điểm một cách máy móc.

| Chiều xem xét | Thấp (minh họa) | Trung bình (minh họa) | Cao (minh họa) |
|---|---|---|---|
| **Data sensitivity** | Thông tin công khai | Dữ liệu nội bộ không riêng tư | PII/secret/tài liệu khách hàng nhạy cảm |
| **Account/privilege** | Không thay đổi quyền | Ảnh hưởng một account test | Chiếm quyền/role có tác động lớn |
| **Business process** | Hiển thị sai text không quan trọng | Sai một workflow có khả năng khôi phục | Bỏ qua duyệt/thanh toán/khóa dịch vụ trọng yếu |
| **Reachability/exposure** | Chỉ admin trong môi trường cô lập | User đã xác thực | Anonymous Internet hoặc user thường trên route phổ biến |
| **Blast radius** | Một item test | Nhiều item trong một user/tenant | Nhiều tenant/dịch vụ, có cơ sở rõ |
| **Evidence confidence** | Chỉ pattern cần review | Request tới route, điều kiện còn thiếu | Hành vi và side effect được xác minh |

**Đây không phải công thức chuẩn CVSS.** Khi làm việc thực tế, tổ chức cần xác định **ngưỡng và SLA** theo data classification/impact policy. Bảng hỗ trợ reviewer đặt đúng câu hỏi, không biến đánh giá định tính thành những con số giả chính xác.

### 16.1. Vì sao confidence không phải “mức nguy hiểm”?

Một finding có impact tiềm năng lớn nhưng chưa tái hiện có thể cần **xác minh khẩn** chứ không phải ngay lập tức đóng hoặc tự coi confirmed. Một finding có impact nhỏ nhưng bằng chứng chắc chắn không trở thành rủi ro cao hơn chỉ vì confidence 100%. Hãy ghi **hai trục riêng**: *magnitude of impact* và *evidence confidence*, rồi quyết định hành động.

## 17. Bảng quyết định triage theo trạng thái bằng chứng

| Điều kiện | Hành động hợp lý |
|---|---|
| **Lộ dữ liệu riêng của tenant khác đã xác minh** | Escalate theo policy, khắc phục/giảm phạm vi truy cập, regression |
| **Nâng quyền từ customer sang admin đã có hiệu lực** | Ưu tiên khẩn theo quyền và blast radius, kiểm tra workflow liên quan |
| **Lỗi nguyên nhân đáng ngờ nhưng route chưa deploy** | Review source, giữ finding SAST; không gán runtime impact confirmed |
| **DAST không có auth nên chỉ thấy 401** | Đánh dấu BLOCKED cho bài test cần phiên; sửa fixture/auth workflow |
| **Scanner báo thiếu header trên trang public** | Xét threat model/defense-in-depth, không coi mặc định lộ dữ liệu |
| **Response 500 trên một yêu cầu thử** | Triage availability/exception path; không suy service-wide outage |
| **Guard được chứng minh chặn đúng dữ liệu và quyền** | Có thể false positive của rule, kèm code/runtime evidence |
| **Data owner chưa xác nhận sensitivity** | NEEDS_REVIEW, phân công owner, không mặc định Low |
| **Vấn đề đã sửa ở source nhưng staging còn image cũ** | AWAITING_DEPLOYMENT_RETEST, không kết luận runtime fixed |

Một triage record nên có **owner, thời điểm, phiên bản và bước tiếp theo**, không chỉ nhãn `High`. Quyết định quản lý rủi ro vẫn thuộc quy trình tổ chức, không do scanner tự động chốt.

## 18. Ví dụ thực hành 1: BOLA đọc chéo tenant

**Bối cảnh:** `GET /api/orders/{id}` của ứng dụng staging. Alice thuộc tenant blue và Carol thuộc tenant red. Carol có một order tổng hợp `order-c` chứa marker `SYNTHETIC_ORDER_C`.

### 18.1. Positive và negative controls

```http
GET /api/orders/order-c HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_CAROL>
Accept: application/json
```

Positive control: Carol được đọc đơn của mình, dữ liệu chứa marker C.

```http
GET /api/orders/order-c HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_ALICE>
Accept: application/json
```

Negative authorization test: Alice **phải bị từ chối** theo hợp đồng (có thể `403` hoặc `404`), response **không được chứa marker C**. Nếu Alice nhận `200` với marker C và đã xác minh đúng phiên/tenant, có bằng chứng **confidentiality impact cross-tenant**.

### 18.2. Chốt phạm vi bằng chứng

**Đã chứng minh:** tài khoản Alice có thể đọc **một dữ liệu thử thuộc Carol**, nếu đó là kết quả quan sát thật. **Chưa chứng minh:** mọi tenant, tất cả order, export hàng loạt hoặc tổn thất đã xảy ra. Muốn đánh giá blast radius tiềm năng, review policy/repository query và các route dùng chung guard; không cần quét hàng loạt ID thực.

**Ưu tiên:** có thể rất cao nếu đây là dữ liệu khách hàng và ranh giới tenant là kiểm soát trọng yếu. Nhưng ghi `impact_observed` và `impact_potential` riêng để không diễn giải quá mức.

## 19. Ví dụ thực hành 2: mass assignment làm sai trạng thái đơn

**Bối cảnh:** Alice chỉ được sửa `customerNote` trên `order-a` đang `DRAFT`.

```json
{
  "customerNote": "Synthetic delivery note",
  "approved": true,
  "unitPrice": 1
}
```

Đây là **negative test trên staging**, không phải hành động thực thi trong sản phẩm thật. Để kết luận impact:

1. Lưu snapshot `approved=false`, `unitPrice=250`, `totalAmount=500` và trạng thái đơn.
2. Xác minh token Alice, order thuộc Alice, route nhận body đúng schema của test.
3. Gửi biến thể với hai trường **không được phép**; nếu cần cô lập nguyên nhân, tách thành hai test.
4. Quan sát HTTP response **và** persisted state sau request.
5. Xác minh các job approval/pricing/audit giả lập có nhận event không.
6. Reset fixture và đọc lại trạng thái cuối.

Nếu request trả `200` nhưng không ghi `approved/price`, chưa có integrity violation từ hai field đó; cần xem policy đối với unknown fields. Nếu server **lưu** hai field và một job thử thực thi workflow trái phép, ta có **integrity impact** và khả năng **business process impact** đã được chứng minh.

### 19.1. Không bịa thiệt hại tài chính

Một đơn có giá thay đổi trong staging không chứng minh tổ chức đã mất số tiền cụ thể. Khi triage, mô tả “có thể thay đổi giá trước khi tạo invoice” nếu đường đi có cơ sở; để ước lượng tiền/lợi nhuận ảnh hưởng cần xác nhận từ product/finance owner và quy mô giao dịch.

## 20. Ví dụ thực hành 3: XSS, session cookie và tác động đến tài khoản

**Bối cảnh:** CodeQL báo source URL đến `innerHTML` trong trang hỗ trợ. ZAP ghi thiếu CSP trên route này.

| Bằng chứng | Kết luận đúng |
|---|---|
| Có `innerHTML` trong code | Cần xem nguồn và sanitizer |
| Marker HTML vô hại xuất hiện thành DOM node | HTML injection/runtime reachability đã được chứng minh |
| Browser CSP chặn một hành vi script | Có một guard hiệu lực trong browser/context đó |
| Cookie session có `HttpOnly` | Giảm khả năng JavaScript đọc trực tiếp cookie; không loại bỏ toàn bộ tác hại XSS |
| Request cùng origin thực hiện được bằng session người dùng | Có thể là impact thêm, tùy authorization và tác vụ được phép |
| Có bằng chứng tài khoản thử bị thay đổi quyền trái policy | Khi đó mới mô tả account control impact ở mức đã chứng minh |

**Không gọi ATO chỉ từ một rule `innerHTML` hoặc thiếu CSP.** Cần biết attacker có khả năng đưa input tới victim, browser có thực thi hành vi không, session/role của victim là gì và guard backend có chặn việc thay đổi tài khoản không.

**Kiểm thử an toàn:** chỉ dùng marker DOM vô hại và account tổng hợp, không thử lấy token/cookie, không thực hiện thay đổi quyền ngoài chức năng test-only. Với finding có dấu hiệu nghiêm trọng, sử dụng code review và mô hình điều kiện để đánh giá tác động tiềm năng thay vì tạo hành vi gây hại thật.

## 21. Ví dụ thực hành 4: khả năng gián đoạn qua API báo cáo

**Bối cảnh:** Semgrep ghi nhận API nhận giá trị `limit` từ client, chuyển vào truy vấn báo cáo không có giới hạn rõ ràng. Một request thử với dataset nhỏ trả về response chậm.

Chưa thể kết luận “DoS”. Cần:

- Kiểm tra server có giới hạn `limit`, timeout, quota, row count, paging và rate limit không.
- Kiểm tra **role và environment** nào có thể gọi API; có cache giúp giảm tải không.
- Review complexity của query và đường đi tới DB/worker, có khả năng tiêu thụ tài nguyên theo input không.
- Dùng integration test với **giới hạn nhỏ mô phỏng**, không chạy quá tải vào dịch vụ dùng chung.
- Nhờ SRE xác nhận SLO và tác động nếu một worker/query bị treo.

**Phân loại:** có thể là finding về resource control với `availability impact potential`; chỉ ghi **observed availability impact** nếu có bằng chứng hệ thống/luồng hợp lệ bị ảnh hưởng trong phạm vi được phép.

## 22. Viết một hồ sơ tác động đầy đủ cho một finding

Ví dụ nội bộ cho BOLA đã xác minh trên dữ liệu tổng hợp:

```yaml
finding_id: F-SEC-204
title: Cross-tenant order read via object ID
service: DEVSECOPS_SAST_DAST
environment: isolated-staging
source_commit: "<SOURCE_COMMIT>"
artifact_digest: "sha256:<IMAGE_DIGEST>"
deployment_id: "deploy-staging-204"
rule_sources:
  - tool: CodeQL
    finding_ref: "codeql-occurrence-17"
  - tool: OWASP_ZAP
    finding_ref: "zap-observation-22"
actor:
  id: alice-blue
  tenant: tenant-blue
  role: CUSTOMER
resource:
  id: order-c
  owner: carol-red
  tenant: tenant-red
impact:
  confidentiality: confirmed_for_synthetic_fixture
  integrity: not_assessed
  availability: not_assessed
  account_control: not_demonstrated
  business_process: potential_privacy_and_trust_impact
scope:
  observed: one_cross_tenant_order
  potential: requires_code_and_architecture_review
evidence:
  confidence: confirmed_for_test_context
  reproduction: "approved-test-case/BOLA-01"
  sanitized_report: "evidence/F-SEC-204.json"
triage:
  state: CONFIRMED
  priority: requires_data_owner_and_appsec_decision
  owner: order-service-team
  next_step: "fix owner-and-tenant guard and retest"
```

Đây là **schema triage minh họa**, không phải format mặc định của Semgrep/CodeQL/ZAP. Giá trị như `priority` cần được hệ thống triage/owner cập nhật. Không đưa tokens, email thật, signed URLs hoặc raw PII vào YAML/report.

### 22.1. Luôn ghi điều chưa được đánh giá

`not_assessed` khác `no_impact`. Một GET test đã chứng minh confidentiality failure nhưng **không** cho phép kết luận PATCH/DELETE an toàn; các method đó cần test hoặc review riêng. Đó là cách báo cáo tránh làm giảm rủi ro sai.

## 23. Một bài test API tối thiểu với oracle trước–sau

Đoạn Python sau là **pseudocode**, dùng client/fixture được dự án cung cấp, không phải script chạy độc lập. Nó dùng marker tổng hợp để kiểm tra ranh giới dữ liệu.

```python
def verify_cross_tenant_isolation(clients, fixtures):
    alice = clients.for_user("alice-blue")
    carol = clients.for_user("carol-red")
    order_c = fixtures.order_for("carol-red")

    # Chứng minh hai account và fixture tồn tại.
    alice_me = alice.get("/api/me")
    carol_me = carol.get("/api/me")
    assert alice_me.status_code == 200
    assert carol_me.status_code == 200
    assert alice_me.json()["tenantId"] == "tenant-blue"
    assert carol_me.json()["tenantId"] == "tenant-red"

    expected_marker = fixtures.marker(order_c.id)

    # Positive control: chủ sở hữu đọc được fixture.
    owner_view = carol.get(f"/api/orders/{order_c.id}")
    assert owner_view.status_code == 200
    assert expected_marker in owner_view.text

    # Negative control: actor không có quyền bị từ chối.
    foreign_view = alice.get(f"/api/orders/{order_c.id}")
    assert foreign_view.status_code == 403  # Hoặc 404 theo hợp đồng thật.
    assert expected_marker not in foreign_view.text
```

Nếu negative assertion **thất bại vì Alice nhận marker Carol**, test cho thấy nguy cơ bảo mật cần xử lý. Nếu **không thể login hoặc fixture không tồn tại**, test `BLOCKED`, không phải PASSED. Khi đánh giá dữ liệu thật, chỉ dùng fixture giả và không thực hiện enumeration ngoài scope.

### 23.1. Kết quả cần lưu

Ghi `test_id`, `actor/tenant`, `route/method`, `commit/digest`, `environment`, expected/actual status, marker so khớp, timestamp và request correlation ID đã làm sạch. Không lưu bearer token hoặc toàn bộ response body chứa thông tin khách hàng.

## 24. Semgrep và CodeQL: tìm điều gì để đánh giá tác động?

### 24.1. Ví dụ Java/Spring: quyền ở cấp tài nguyên

```java
// Ví dụ cố ý đáng review: chưa thấy kiểm tra owner và tenant.
@GetMapping("/api/orders/{id}")
ResponseEntity<OrderDto> getOrder(@PathVariable String id) {
    OrderDto order = orderService.findById(id);
    return ResponseEntity.ok(order);
}
```

Đoạn code chỉ là **điểm cần xem**, chưa chứng minh lỗi vì `orderService.findById` có thể đã kiểm tra quyền bằng security context. Reviewer cần mở đường gọi tới repository và policy, xác minh dữ liệu được trả và nhánh nào thực thi. Một guard đúng trong service có thể làm scanner cảnh báo sai nếu chỉ phân tích controller.

### 24.2. Quy tắc Semgrep “review entrypoint”

```yaml
rules:
  - id: java-review-path-id-lookup
    languages: [java]
    severity: WARNING
    message: Review resource ownership, tenant and response fields.
    patterns:
      - pattern: |
          @GetMapping($PATH)
          $RET $METHOD(@PathVariable String $ID) {
            ...
          }
```

Đây là **rule minh họa để gợi review**, không phải rule phát hiện BOLA chắc chắn: một controller thực có thể có nhiều annotation/parameter và method body khác; rule có thể không match hoặc báo rộng tùy cấu trúc AST và cấu hình Semgrep. **Không dùng rule này làm căn cứ xác nhận impact**. Thực tế cần rule/query phù hợp framework và test authorization theo actor/owner.

```bash
semgrep scan --config rules/review-order-authz.yml \
  --json --output semgrep-authz-review.json .
```

### 24.3. CodeQL: nguồn và đường sink có điều kiện

Một đường phân tích cần xem có thể là:

```text
HTTP path variable id
  → OrderController.getOrder
  → OrderService.findById
  → OrderRepository.findById
  → OrderDto serialization
```

**CodeQL** giúp tìm source–sink/call chain nếu query và mô hình thư viện hỗ trợ; nó có thể không hiểu guard ở code nội bộ hoặc quyền đã được kiểm tra ở filter. Khi triage, xem **guard có nằm trước read**, có ràng buộc owner/tenant và response DTO có field nhạy cảm không. Kết hợp runtime authorization test cho kết luận impact.

## 25. OWASP ZAP và DAST: làm rõ tác động, không chỉ đếm alert

**OWASP ZAP** có thể hỗ trợ khám phá API, quan sát request/response, session/cookie/header và một số loại lỗ hổng runtime. Nhưng **ZAP Baseline không tự tạo role/tenant fixtures, không hiểu quy tắc giá hay phê duyệt đơn hàng**, do đó không tự đưa ra đánh giá business impact cuối cùng.

### 25.1. Quy trình DAST có kiểm soát

1. Xác định host/route/method trong phạm vi được phê duyệt, môi trường cô lập, giới hạn request.
2. Seed fixture tổng hợp và xác thực đúng user/tenant qua `/api/me`.
3. Chạy **positive control** để xác nhận workflow có thể đi tới nghiệp vụ.
4. Tạo **negative variations** dựa trên quy tắc owner/field/state, mỗi lần đổi ít điều kiện.
5. Dùng ZAP ghi nhận HTTP evidence; dùng API/browser test để xác minh marker và side effect.
6. Đối chiếu code Semgrep/CodeQL với version đang deploy trước khi chốt impact.
7. Gắn severity/priority, owner và remediation/retest plan.
8. Redact report, reset data và lưu evidence không chứa credential.

```bash
# Chỉ minh họa trên staging đã được duyệt và các đường spider an toàn.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline thường dùng spider/passive scanning, **không chứng minh BOLA, mass assignment hay hậu quả nghiệp vụ**. Ngay cả crawler chỉ GET cũng có thể gây side effect nếu ứng dụng thiết kế sai. Với active scan, cần phê duyệt phạm vi riêng và giới hạn tải. Pin image/rule versions theo chính sách CI để tái hiện.

## 26. Triage false positive, false negative và độ ưu tiên

| Tình huống | Dễ kết luận sai | Cách xử lý |
|---|---|---|
| CodeQL báo source–sink nhưng service có guard | “BOLA đã được chứng minh” | Kiểm tra guard, actor và DAST authz test |
| ZAP nhận `200` khi thử ID của chính user | “IDOR” | Cần ID owner/tenant khác có tồn tại |
| XSS marker chỉ hiện dưới dạng text | “Script chạy được” | Phân biệt HTML text, DOM node và execution |
| API trả `500` cho một input | “DoS nghiêm trọng” | Kiểm tra scope, ổn định và resource behavior |
| DAST không có finding vì login lỗi | “Không có vulnerability” | `BLOCKED`, sửa session/test fixture |
| Finding biến mất sau upgrade ruleset/exclude | “Lỗi đã được sửa” | Xem version, scope, fingerprint và retest |
| SAST báo giá tự nhập vào DB, nhưng pricing service luôn tính lại | “Có gian lận giá” | Review persisted state và invoice pipeline |
| Endpoint lộ marker A cho Bob | “Chỉ rò một chuỗi test, impact thấp” | Xác định dữ liệu production tương ứng và blast radius có cơ sở |
| Thiếu CSP trên trang public | “ATO confirmed” | Cần chứng minh injection + session control và impact |

**False positive phải gắn với một giả định kỹ thuật được chứng minh không đúng**. Một kết quả chưa tái hiện do thiếu quyền, thiếu fixture, target sai build hoặc sai content type là **BLOCKED/NEEDS_REVIEW**, không tự động là false positive.

## 27. Ưu tiên khắc phục và vai trò các bên

Sau khi mô tả impact, cần chọn hành động theo quy trình:

| Vai trò | Trách nhiệm trong đánh giá |
|---|---|
| **AppSec/Security engineer** | Xác minh lỗ hổng, exploit prerequisites, severity kỹ thuật, đề xuất test và fix |
| **Developer/service owner** | Giải thích code path, sửa root cause, thêm regression test |
| **Data owner/privacy** | Phân loại dữ liệu, giới hạn phạm vi tiếp xúc, yêu cầu thông báo nếu có theo quy trình |
| **Product/business owner** | Xác định critical workflow, hậu quả nghiệp vụ, mức gián đoạn chấp nhận |
| **SRE/Operations** | Xác minh runtime config, log, hệ quả availability và kế hoạch giảm thiểu |
| **Release/risk owner** | Áp SLA/gate/ngoại lệ theo policy và quyết định có phát hành không |

Nếu finding ảnh hưởng dữ liệu/tài khoản thật ngoài môi trường test, **không mở rộng thử nghiệm để chứng minh thêm**. Chuyển sang quy trình incident response/triage được phê duyệt, bảo toàn bằng chứng tối thiểu và hạn chế truy cập.

### 27.1. Thứ tự hành động thực tế

```mermaid
flowchart TD
    A["Finding được tiếp nhận"] --> B["Kiểm tra đúng commit/build/env/scope"]
    B --> C["Phân loại data/account/business asset"]
    C --> D["Thiết lập impact giả định + confidence"]
    D --> E{"Có bằng chứng confirmed và rủi ro cấp bách?"}
    E -- "Có" --> F["Escalate + containment theo chính sách"]
    E -- "Chưa" --> G["Phân công test/review còn thiếu"]
    F --> H["Fix root cause + regression"]
    G --> H
    H --> I["Retest trên bản chứa fix"]
    I --> J["Đối chiếu impact, residual risk và release gate"]
```

Một “fix đã merge” không tự đồng nghĩa “runtime fixed”. Cần liên kết commit, artifact digest, deployment và retest. Không cập nhật ticket thành DONE chỉ vì finding không có trong report quét bản khác.

## 28. CI/CD: chặn lỗi có tác động nghiêm trọng nhưng không tạo xanh giả

Pipeline nên tách **identity/coverage gates** khỏi **risk gates**:

| Gate | Điều kiện | Kết quả nếu không đạt |
|---|---|---|
| **Build identity** | SAST/DAST gắn đúng commit, image digest và deployment | `BLOCKED` cho quyết định trên artifact mục tiêu |
| **Scan coverage** | Module/route/role/tenant cần kiểm tra đã được tới | `INCOMPLETE/NOT_ASSESSED` |
| **Fixture/auth** | Account test, dữ liệu và session được xác minh | `BLOCKED` |
| **Technical finding** | Alert được triage, có confidence và source–sink/HTTP evidence | `NEEDS_REVIEW` nếu thiếu cơ sở |
| **Data/account/business impact** | Owner xác nhận classification/critical process theo policy | `NEEDS_REVIEW` hoặc giữ ưu tiên bảo thủ |
| **Critical security risk** | Không còn lỗi chặn đã xác minh hoặc có xử lý ngoại lệ hợp lệ | `FAIL` nếu còn lỗi mức chặn |
| **Fix verification** | Đã retest trên build chứa fix với oracle phù hợp | `AWAITING_RETEST` thay vì đóng |

### 28.1. Luồng pipeline tham khảo

```yaml
# Pseudocode pipeline để thảo luận, KHÔNG phải cú pháp của CI provider.
workflow: triage-impact-gate
stages:
  - name: sast
    tools: [Semgrep, CodeQL]
    outputs: [source_commit, ruleset_version, sarif_reports]
  - name: deploy_staging
    require_image_digest_verified: true
    outputs: [image_digest, deployment_id, config_revision]
  - name: dast
    tools: [OWASP_ZAP, api_authorization_tests]
    require_auth_preflight: true
    data: synthetic_only
    outputs: [dast_report, route_coverage, observed_outcomes]
  - name: triage
    require_asset_and_impact_classification: true
    require_finding_confidence: true
    decision_states: [PASS, FAIL, NEEDS_REVIEW, BLOCKED]
  - name: release_gate
    require_identity_and_coverage: true
    fail_on_unaccepted_blocking_findings: true
```

**Không dùng đoạn YAML trên như workflow runnable**; hệ thống CI thực phải định nghĩa steps, secrets, permissions và assertions rõ ràng. Một ticket triage thiếu data owner/impact không nên tự chuyển sang `Low` để tránh chặn release; áp quy trình escalation/exception của tổ chức.

## 29. Bài thực hành: xếp ưu tiên ba findings khác nhau

Một nhóm kiểm thử trên staging giả định ghi:

```text
F1 — BOLA đọc đơn
  Actor: alice-blue / CUSTOMER
  Resource: order-c / tenant-red / owner carol-red
  Observation: API trả 200 và marker SYNTHETIC_ORDER_C.
  Unknown: chưa xác minh khả năng truy vấn hàng loạt ID.

F2 — Mass assignment
  Actor: alice-blue / CUSTOMER
  Payload: {"customerNote":"Test","approved":true}
  Observation: API trả 200, nhưng response không chứa approved.
  Unknown: chưa đọc database và audit/event.

F3 — Cookie thiếu HttpOnly
  Actor: anonymous trên trang catalog public
  Observation: cookie preference_theme không có HttpOnly.
  Observation bổ sung: session cookie riêng có HttpOnly/Secure.
  Unknown: preference_theme có dùng trong quyền hay chứa secret không.
```

### 29.1. Câu hỏi

1. Với F1, **tác động đã chứng minh** là gì? Có được khẳng định mọi tenant bị lộ không?
2. Với F2, vì sao không được kết luận `approved` đã bị sửa từ response `200`?
3. Với F3, điều gì cần biết trước khi chấm là rủi ro tài khoản mức cao?
4. Xây bảng impact `C/I/A`, account impact, business impact, confidence và next action cho F1–F3.
5. Chọn finding nào cần điều tra/khắc phục sớm nhất **theo những bằng chứng hiện có** và giải thích.
6. Đề xuất ba negative/positive controls trên staging có fixture tổng hợp để xác nhận.
7. Nếu F2 thực sự làm `approved=true` trong DB và kích hoạt workflow duyệt giả, mức ưu tiên sẽ thay đổi ra sao?
8. Xác định các bằng chứng còn thiếu trước khi đóng finding hoặc xác nhận retest trên bản sửa.

### 29.2. Hướng giải

| Finding | Impact observed | Impact potential | Confidence | Hành động |
|---|---|---|---|---|
| **F1** | Lộ marker thuộc tenant khác qua API; **confidentiality breach** trong fixture | Có thể nhiều đơn/tenant nếu guard dùng chung, **chưa chứng minh** | Cao cho ca thử đã xác minh | Escalate/fix guard owner–tenant và review blast radius |
| **F2** | Chưa chứng minh integrity violation | Có thể bypass phê duyệt nếu field được lưu | Chưa đủ | Snapshot DB/audit/events, tách test từng field |
| **F3** | Cookie preference thiếu HttpOnly | Cần xem nó có chức năng nhạy cảm không | Cao về missing flag, thấp về account impact | Xác minh ý nghĩa cookie và phòng thủ cần thiết |

**Thứ tự tạm thời:** F1 có bằng chứng về vi phạm dữ liệu cross-tenant nên cần ưu tiên xử lý. F2 có khả năng rủi ro nghiệp vụ cao nhưng thiếu snapshot, cần xác minh ngay để không bỏ sót lỗi integrity. F3 không có bằng chứng ảnh hưởng phiên đăng nhập từ thông tin đã cho. Nếu F2 được xác minh thay trạng thái phê duyệt, ưu tiên phải được đánh giá lại theo critical business workflow.

## 30. Gherkin cho phân loại tác động và xác minh sau sửa

```gherkin
Feature: Đánh giá tác động bảo mật theo dữ liệu, tài khoản và nghiệp vụ

  Scenario: Không tiết lộ đơn hàng giữa hai tenant
    Given Carol có order-c với marker tổng hợp trong tenant red
    And Alice thuộc tenant blue có phiên CUSTOMER hợp lệ
    When Alice yêu cầu xem order-c qua API
    Then API từ chối theo policy owner và tenant
    And response không chứa marker riêng của Carol

  Scenario: Không cho khách hàng tự phê duyệt đơn
    Given order-a của Alice có approved false
    And API profile/order edit chỉ cho cập nhật customerNote
    When Alice gửi body có thêm approved true
    Then hệ thống từ chối hoặc bỏ qua field theo hợp đồng
    And approved vẫn false trong database
    And không phát sinh event phê duyệt

  Scenario: Không gán thiếu kiểm thử thành tác động bằng không
    Given DAST cần account role CUSTOMER để kiểm thử order
    And preflight đăng nhập thất bại
    When scan không thu được finding trên order API
    Then test được gắn BLOCKED
    And impact không được tự phân loại no-impact

  Scenario: Retest phải chạy trên đúng bản chứa fix
    Given developer đã sửa guard trong commit c2
    And CI đã build image digest d2 từ commit c2
    And staging xác minh deployment hiện chạy d2
    When test cross-tenant được chạy lại với fixture A và C
    Then báo cáo liên kết finding, c2, d2 và scan run
    And kết quả phân quyền được kiểm chứng trước khi đóng finding
```

Để thực thi thực tế, mỗi Given/When/Then cần API client, fixture, auth context, database/test-side audit oracle và environment manifest. Không dùng dữ liệu thật hoặc chạy test có side effect vượt scope để “chứng minh” mức tác động.

## 31. Mẫu báo cáo ngắn để trao đổi với stakeholder

Một báo cáo triage tốt không chỉ dành cho security engineer. Product owner và service owner cần hiểu **điều đã thấy, điều có thể xảy ra, độ chắc chắn và quyết định cần đưa ra**.

| Mục | Ví dụ thông tin nên báo |
|---|---|
| **Vấn đề** | “User thường đọc được đơn của tenant khác qua ID” |
| **Bằng chứng** | “Staging build d2; Alice đọc marker test của Carol qua GET order-c” |
| **Tác động dữ liệu** | “Confidentiality cross-tenant confirmed ở fixture; phạm vi rộng chưa xác minh” |
| **Tác động tài khoản** | “Không chứng minh được nâng quyền/account takeover trong test này” |
| **Tác động nghiệp vụ** | “Có thể vi phạm cam kết cách ly dữ liệu khách hàng; owner xác nhận classification” |
| **Độ tin cậy** | “High cho hành vi quan sát; medium/unknown cho blast radius” |
| **Hành động** | “Sửa guard owner/tenant, rà tuyến dùng chung, retest và xác nhận env” |
| **Owner và thời hạn** | “Order Service + AppSec; thời hạn theo policy severity” |

**Không đưa raw PII hoặc token vào ticket**. Với finding đã được xác minh, ghi source/build, endpoint pattern, role/tenant fixture, assertion và link evidence đã làm sạch để stakeholder kiểm tra được mà không cần quyền xem dữ liệu nhạy cảm.

## 32. Checklist trước khi quyết định severity và priority

- [ ] Xác định finding/rule ID, route/file và bản build/commit/môi trường đúng.
- [ ] Phân biệt **finding, vulnerability, exploitability, impact, severity, priority và confidence**.
- [ ] Có data/system/business owner xác nhận tài sản nhạy cảm, không tự suy từ tên field.
- [ ] Đã đánh giá **confidentiality, integrity, availability** riêng và ghi `not_assessed` khi thiếu bằng chứng.
- [ ] Đã ghi **tác động dữ liệu** theo loại, độ nhạy, phạm vi, owner và ranh giới tenant.
- [ ] Đã ghi **tác động tài khoản** theo session, role, quyền thực tế và khả năng kiểm soát account.
- [ ] Đã ghi **tác động nghiệp vụ** theo workflow, trạng thái, side effect và khả năng phục hồi.
- [ ] Đã phân biệt tác động **observed** với **plausible** và giả thuyết blast radius.
- [ ] Đã xác định attacker/actor, required privileges, victim interaction và reachability.
- [ ] Có positive control cho request hợp lệ, không lấy `401/403/422` do thiếu fixture làm bằng chứng an toàn.
- [ ] Có before–after state khi đánh giá integrity, không chỉ response body/status.
- [ ] Có marker tổng hợp và test account A/B/tenant để đánh giá confidentiality an toàn.
- [ ] Availability test không gây tải quá phạm vi; có resource caps và SRE review.
- [ ] Các luồng SAST Semgrep/CodeQL đã được đối chiếu với runtime DAST/ZAP đúng commit/digest.
- [ ] Không cộng trùng một root cause vì nhiều scanner cùng báo.
- [ ] CVSS/CWE/EPSS được sử dụng đúng mục đích, không lấy tên/điểm scanner làm business impact tự động.
- [ ] Đã ghi confidence và reason khi thiếu thông tin về phạm vi dữ liệu, khả năng khai thác hay workflow.
- [ ] False positive có chứng cứ về giả định sai; blocked test không bị xếp false positive.
- [ ] Có owner, mức ưu tiên, action, ngoại lệ có thời hạn và quyết định release theo policy.
- [ ] Sau sửa có regression test trên **artifact và environment đã được xác minh**.
- [ ] Báo cáo/CI artifacts đã redact credential, token, link ký và dữ liệu cá nhân.
- [ ] Các trường hợp `FAIL/NEEDS_REVIEW/BLOCKED/NOT_ASSESSED` không bị tự quy thành `PASS`.

## 33. Tổng kết

**Đánh giá tác động đến dữ liệu, tài khoản và hoạt động nghiệp vụ** là bước chuyển từ cảnh báo kỹ thuật sang **quyết định bảo mật có cơ sở**. Cần xác định tài sản và ranh giới tin cậy, tách ba chiều **bí mật–toàn vẹn–sẵn sàng**, xem account/role/tenant và đường nghiệp vụ, rồi ghi rõ **hậu quả đã quan sát, hậu quả có cơ sở nhưng chưa xác minh và khoảng trống bằng chứng**.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** giúp tìm source–sink và guard đáng kiểm tra; **OWASP ZAP** cùng API/browser tests trên **môi trường được phép với dữ liệu tổng hợp** giúp xác minh hành vi runtime. Một finding chỉ có thể được ưu tiên chính xác khi biết **ai có thể làm gì, với tài sản nào, trong build/môi trường nào, dưới điều kiện gì và hậu quả nào có bằng chứng**. Đưa các điều kiện identity, coverage, impact triage, regression và release gate vào CI/CD để không xem việc “không còn alert” là tương đương với “không còn rủi ro”.
