# Principal — Chủ thể trong mô hình phân quyền

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **principal** là gì và phân biệt principal với tài khoản, danh tính, vai trò (role), nhóm (group) và tài nguyên.
2. Xác định principal trong một yêu cầu truy cập của người dùng, dịch vụ hoặc tác vụ tự động; nhận ra ranh giới giữa **xác thực** (authentication) và **cấp quyền** (authorization).
3. Biểu diễn principal bằng định danh ổn định, loại chủ thể, phạm vi tenant và các thuộc tính cần thiết cho chính sách RBAC/ABAC.
4. Truy xuất principal từ bằng chứng danh tính đáng tin cậy, kiểm tra quyền tại server và giữ nguyên ngữ cảnh khi ủy quyền hoặc giả lập danh tính.
5. Thiết kế các tình huống kiểm thử nhằm phát hiện truy cập sai tenant, sai đối tượng và leo thang đặc quyền.

## 1. Principal là gì?

Trong hệ thống phân quyền, **principal** là **chủ thể mà hệ thống đang đánh giá quyền truy cập**. Principal có thể là một người dùng đã đăng nhập, một tài khoản dịch vụ, một tiến trình tự động hoặc một chủ thể chưa được xác thực (anonymous), tùy chính sách của hệ thống.

Một yêu cầu cấp quyền thường được mô tả bằng bốn yếu tố:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Principal** (chủ thể) | Ai/cái gì đang yêu cầu? | Người dùng `user-42` |
| **Action** (hành động) | Muốn thực hiện thao tác nào? | `invoice.read` |
| **Resource** (tài nguyên) | Muốn tác động lên đối tượng nào? | Hóa đơn `inv-900` |
| **Context** (ngữ cảnh) | Điều kiện nào áp dụng cho yêu cầu? | Tenant hiện hành, thời gian, mức xác thực |

Có thể hình dung việc cấp quyền qua hàm:

```text
authorize(principal, action, resource, context)
    -> ALLOW | DENY
```

Ví dụ: An đăng nhập thành công rồi mở hóa đơn `inv-900`. Hệ thống đã biết **An là ai**, nhưng vẫn phải xác định An có quyền **đọc chính hóa đơn này** hay không. Nếu hóa đơn thuộc tenant khác, việc đăng nhập thành công không đủ để cho phép truy cập.

> **Nguyên tắc cốt lõi:** Xác thực tạo hoặc xác minh bằng chứng về danh tính của chủ thể; phân quyền quyết định chủ thể ấy có được thực hiện hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện tại hay không.

## 2. Principal khác những khái niệm gần nó như thế nào?

| Khái niệm | Ý nghĩa | Quan hệ với principal |
| --- | --- | --- |
| **Identity** (danh tính) | Thông tin định danh do hệ thống hoặc nhà cung cấp danh tính quản lý | Cung cấp bằng chứng để nhận diện principal |
| **Account** (tài khoản) | Bản ghi quản lý người dùng hoặc dịch vụ, trạng thái và thiết lập | Thường được ánh xạ đến một principal nội bộ |
| **Credential** (thông tin xác thực) | Mật khẩu, khóa, chứng chỉ, token hoặc yếu tố xác thực | Dùng để chứng minh/kiểm tra danh tính, không tự quyết định mọi quyền |
| **Principal** (chủ thể) | Thực thể đang được xét quyền trong yêu cầu | Đầu vào của quyết định authorization |
| **Role** (vai trò) | Tập trách nhiệm/quyền được gán theo một phạm vi | Thuộc tính hoặc quan hệ gán quyền của principal, không đồng nghĩa với principal |
| **Group** (nhóm) | Tập hợp thành viên dùng để quản lý quyền | Có thể cấp quyền gián tiếp cho các principal là thành viên |
| **Resource** (tài nguyên) | Đối tượng chịu tác động của hành động | Đối tượng được principal yêu cầu truy cập |
| **Session** (phiên) | Ngữ cảnh của một lần đăng nhập/phiên làm việc | Gắn với principal và có thể mang thông tin xác thực, hết hạn, tenant hiện hành |

Giả sử Lan thuộc nhóm `finance`, có vai trò `viewer` ở tenant A và `admin` ở tenant B. **Principal vẫn là Lan**; vai trò và phạm vi mà hệ thống sử dụng để xét quyền thay đổi theo tenant. Không được suy rằng vì Lan là `admin` ở B nên Lan có quyền quản trị ở A.

Trong một số tài liệu, từ *subject* được dùng gần nghĩa với *principal*. Khi nói về ủy quyền hoặc thay mặt, nên diễn đạt rõ: **actor** là thực thể thực sự khởi tạo thao tác, còn **effective principal** là chủ thể có quyền đang được sử dụng để ra quyết định. Hai thực thể này có thể khác nhau.

## 3. Các loại principal thường gặp

| Loại | Ví dụ | Điều cần chú ý khi phân quyền |
| --- | --- | --- |
| **Human principal** | Nhân viên đọc báo cáo | Vai trò, nhóm, tenant, quyền sở hữu đối tượng, trạng thái tài khoản |
| **Service principal** | Dịch vụ thanh toán gọi dịch vụ hóa đơn | Danh tính dịch vụ riêng, quyền tối thiểu, phạm vi API được cho phép |
| **Workload principal** | Job nền, container hoặc hàm serverless | Danh tính gắn với workload và vòng đời của nó, tránh dùng chung khóa quản trị |
| **Anonymous principal** | Khách chưa đăng nhập xem trang công khai | Chỉ được phép thao tác rõ ràng được đánh dấu công khai |
| **Delegated principal** | Ứng dụng gọi API thay mặt người dùng | Phân biệt người dùng, ứng dụng đang hành động và phạm vi được ủy quyền |

Điểm dễ nhầm: tên hiển thị `scheduler`, địa chỉ email của bot hoặc nhãn `SYSTEM` không mặc nhiên chứng minh danh tính của một tác vụ. Đối với dịch vụ, hệ thống vẫn phải xác thực bằng cơ chế phù hợp như workload identity, token đã kiểm chứng hoặc mTLS.

**Không nên dùng một principal “siêu quyền” chung** cho mọi job. Nếu nhiều dịch vụ cùng sử dụng một tài khoản quản trị, việc thu hồi quyền, truy vết hành động và giới hạn thiệt hại khi lộ credential đều khó hơn.

## 4. Biểu diễn principal trong ứng dụng

Một mô hình principal tối thiểu cần phân biệt rõ **định danh** với **thuộc tính dùng để xét quyền**:

```json
{
  "principalId": "usr_42",
  "principalType": "human",
  "identityProvider": "https://id.example.test",
  "externalSubject": "00u8example",
  "activeTenantId": "tenant-a",
  "rolesInActiveTenant": ["invoice_viewer"],
  "authentication": {
    "method": "oidc",
    "assuranceLevel": "mfa",
    "authenticatedAt": "2026-11-28T08:00:00Z"
  }
}
```

Đây là **đối tượng nội bộ minh họa** đã được xây dựng từ quá trình xác thực và dữ liệu do server kiểm tra, không phải JSON để client tự gửi rồi server tin ngay.

### 4.1. Định danh ổn định

- Dùng định danh nội bộ bất biến như `usr_42` hoặc cặp định danh được chuẩn hóa từ nhà cung cấp danh tính; không lấy tên hiển thị hoặc email có thể thay đổi làm khóa cấp quyền lâu dài.
- Với nhiều nhà cung cấp danh tính, `sub` chỉ có ý nghĩa trong không gian tên của **issuer** tương ứng. Cặp `(issuer, subject)` thường cần được ánh xạ sang principal nội bộ đã kiểm soát.
- Phân biệt ID người dùng và ID tenant. Một người dùng có thể là thành viên của nhiều tenant; không được mặc định tenant của tài nguyên là tenant duy nhất gắn với người dùng.

### 4.2. Thuộc tính của principal

Ngoài ID và loại principal, hệ thống có thể cần thông tin về tenant hiện hành, thành viên nhóm, vai trò, phạm vi ủy quyền, trạng thái tài khoản và mức độ xác thực. Trong ABAC (*Attribute-Based Access Control*), các thuộc tính như `department` hoặc `employmentStatus` có thể tham gia vào điều kiện cấp quyền.

Phải xác định **nguồn có thẩm quyền** và **độ mới** cho từng thuộc tính. Chẳng hạn, role được nhúng trong access token có thể tiếp tục tồn tại cho đến khi token hết hạn dù người dùng đã bị thu hồi quyền. Các hành động nhạy cảm có thể cần tra lại quyền từ nguồn hiện hành hoặc áp dụng cơ chế thu hồi phù hợp.

### 4.3. Phạm vi tenant

`activeTenantId` là ngữ cảnh đang được sử dụng cho yêu cầu, không tự chứng minh principal thuộc tenant đó. Server cần xác minh quan hệ thành viên trước khi dùng vai trò hoặc thuộc tính trong tenant này. Header `X-Tenant-Id`, đường dẫn `/tenants/{id}` hay một trường trong body có thể là **lựa chọn tenant do client đề xuất**, nhưng không phải bằng chứng được cấp quyền.

## 5. Từ xác thực đến quyết định cấp quyền

Luồng xử lý an toàn tại server có thể mô tả như sau:

```mermaid
flowchart TD
    A[Nhận yêu cầu HTTP] --> B[Xác minh credential hoặc token]
    B -->|Không hợp lệ hoặc thiếu| X[401 Unauthorized]
    B -->|Hợp lệ| C[Ánh xạ identity thành principal nội bộ]
    C --> D[Kiểm tra trạng thái và phạm vi tenant]
    D -->|Không hợp lệ| Y[403 Forbidden]
    D -->|Hợp lệ| E[Tải tài nguyên từ nguồn tin cậy]
    E --> F[Đánh giá principal, action, resource, context]
    F -->|DENY| G[Chặn truy cập và ghi audit phù hợp]
    F -->|ALLOW| H[Thực thi hành động và ghi audit phù hợp]
```

Với access token JWT, bước xác minh thường bao gồm chữ ký bằng khóa tin cậy, thuật toán được cho phép, issuer (`iss`), audience (`aud`), thời điểm hết hạn (`exp`) và các điều kiện bảo mật áp dụng. Sau đó hệ thống mới ánh xạ `sub` sang principal phù hợp. Không chỉ *decode* phần payload rồi xem nó là dữ liệu đã tin cậy.

Các thông tin như `userId`, `role`, `isAdmin` được client gửi trong request body không đủ để xây dựng principal. Client có thể sửa chúng. Principal và các quyền tin cậy phải được dẫn xuất hoặc tra cứu tại ranh giới xác thực của server.

Ví dụ dữ liệu đến từ phía client:

```http
GET /api/tenants/tenant-a/invoices/inv-900 HTTP/1.1
Authorization: Bearer <access-token>
X-Tenant-Id: tenant-a
```

Server cần xác định chủ thể từ token đã được kiểm chứng, kiểm tra việc sử dụng `tenant-a`, rồi tải `inv-900` để đối chiếu **tenant thực tế của hóa đơn**. Việc client đặt đúng đường dẫn hoặc header chưa chứng minh hóa đơn thuộc tenant được phép.

## 6. Principal trong RBAC, ABAC và quyền ở cấp đối tượng

Ba cách tiếp cận có thể phối hợp:

- **RBAC:** Gán role cho principal theo một phạm vi; role ánh xạ đến những action được phép. Ví dụ role `invoice_viewer` tại tenant A cho phép đọc các hóa đơn thuộc phạm vi được định nghĩa.
- **ABAC:** Ra quyết định từ thuộc tính của principal, resource và context. Ví dụ chỉ nhân viên đang hoạt động thuộc phòng `finance` mới được xuất báo cáo nhạy cảm.
- **Quyền cấp đối tượng:** Kiểm tra mối quan hệ với tài nguyên cụ thể như chủ sở hữu, người được chia sẻ hoặc thành viên dự án; không suy quyền trên mọi hóa đơn chỉ từ việc đăng nhập.

Ví dụ sau dùng **TypeScript minh họa phần kiểm tra authorization ở server**. Các trường trong principal đã được lấy từ nguồn có thẩm quyền; `invoice` đã được tải từ cơ sở dữ liệu. Chính sách giả định: người có role `invoice_viewer` được đọc hóa đơn trong cùng tenant; chủ sở hữu cũng được đọc hóa đơn của mình trong tenant; các trường hợp còn lại bị từ chối.

```ts
type Principal = {
  id: string;
  type: "human" | "service" | "anonymous";
  activeTenantId: string | null;
  rolesInActiveTenant: string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
};

function canReadInvoice(principal: Principal, invoice: Invoice): boolean {
  // Chính sách mặc định: từ chối nếu không có điều kiện cho phép rõ ràng.
  if (principal.type === "anonymous") return false;
  if (principal.activeTenantId === null) return false;
  if (principal.activeTenantId !== invoice.tenantId) return false;

  const hasViewerRole = principal.rolesInActiveTenant.includes("invoice_viewer");
  const ownsInvoice = invoice.ownerPrincipalId === principal.id;

  return hasViewerRole || ownsInvoice;
}
```

Vì **điều kiện tenant được kiểm tra trước**, chủ sở hữu hoặc người có role ở tenant A không thể dùng nhánh `ownsInvoice` hay `invoice_viewer` để đọc hóa đơn thuộc tenant B. Tuy nhiên, đoạn mã chỉ là một hàm chính sách; hệ thống thực tế còn phải xác nhận `rolesInActiveTenant` được lấy từ đúng membership và xử lý an toàn khi tải dữ liệu, ghi audit và thực thi hành động.

Ví dụ chính sách diễn đạt dưới dạng bảng:

| Principal | Tenant hiện hành | Tài nguyên | Kết quả | Lý do |
| --- | --- | --- | --- | --- |
| `usr_42` có `invoice_viewer` ở A | A | Hóa đơn thuộc A | `ALLOW` | Có role trong tenant tương ứng |
| `usr_42` có `invoice_viewer` ở A | A | Hóa đơn thuộc B | `DENY` | Sai tenant |
| `usr_77` không có role, là chủ sở hữu | A | Hóa đơn của `usr_77` thuộc A | `ALLOW` | Chính sách cho phép chủ sở hữu |
| `usr_77` là chủ sở hữu | B | Hóa đơn của `usr_77` thuộc A | `DENY` | Tenant hiện hành không khớp |
| `anonymous` | Không có | Hóa đơn nội bộ | `DENY` | Không có quyền công khai |

**Lưu ý về thứ tự thực thi:** Authorization phải được áp dụng khi server xử lý từng thao tác và từng tài nguyên; việc ẩn nút trên giao diện chỉ giúp trải nghiệm người dùng. Với truy vấn danh sách, cần giới hạn tập bản ghi ngay từ tầng dữ liệu bằng phạm vi tenant/quyền phù hợp, không chỉ lọc sau khi đã đưa dữ liệu trái phép về client.

## 7. Principal khi gọi thay mặt người khác

Trong hệ thống nhiều dịch vụ, cần lưu cả **ai thực sự gọi** và **quyền của ai được dùng**.

Ví dụ: người dùng `usr_42` cho phép ứng dụng `analytics-app` đọc báo cáo. Khi ứng dụng gọi API thay mặt người dùng, một bản ghi ngữ cảnh có thể gồm:

```json
{
  "actorPrincipalId": "service:analytics-app",
  "effectivePrincipalId": "usr_42",
  "delegatedScopes": ["report.read"],
  "activeTenantId": "tenant-a"
}
```

Quyết định quyền **không được tự động kế thừa toàn bộ quyền của `usr_42`**. Chính sách phải kiểm tra quyền của người dùng, quyền mà ứng dụng được phép sử dụng và phạm vi được ủy quyền; quyền hiệu lực thường bị giới hạn bởi sự giao nhau giữa các điều kiện đó. Cơ chế token exchange, on-behalf-of hoặc delegation cụ thể phụ thuộc hệ thống danh tính sử dụng.

Phân biệt thêm hai tình huống:

- **Delegation (ủy quyền):** Một chủ thể được cấp phạm vi cụ thể để thực hiện hành động thay mặt chủ thể khác, có cơ chế kiểm chứng và thu hồi.
- **Impersonation (đóng vai):** Nhân viên hỗ trợ tạm xem hệ thống như người dùng khác theo quy trình được kiểm soát. Cần bảo đảm chỉ người có quyền đặc biệt được thực hiện, phạm vi và thời hạn bị giới hạn, đồng thời audit ghi cả người thao tác thật và người được đóng vai.

Nếu chỉ ghi `effectivePrincipalId` rồi bỏ mất `actorPrincipalId`, nhật ký sẽ khó trả lời ai đã thực sự thực hiện thao tác. Ngược lại, nếu chỉ kiểm tra role của dịch vụ trung gian, hệ thống có thể tạo ra lỗi **confused deputy**: một dịch vụ có quyền rộng vô tình thực thi hành động mà người dùng gọi nó không có quyền.

## 8. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Tin `userId` hoặc `role` từ JSON client gửi | Kẻ tấn công tự khai thành principal đặc quyền | Lấy principal từ phiên/token đã xác thực và dữ liệu server |
| Xem “đã đăng nhập” là “được truy cập” | Thiếu kiểm tra action và resource cụ thể | Kiểm tra quyền trên từng thao tác và đối tượng |
| Role toàn cục được dùng cho mọi tenant | Leo thang quyền sang tenant khác | Gắn role với membership và phạm vi tenant rõ ràng |
| Dùng email hoặc tên hiển thị làm khóa quyền | Thông tin có thể thay đổi, trùng hoặc được tái sử dụng | Dùng ID ổn định, có namespace khi cần |
| Dùng token chưa xác minh hoặc không kiểm tra audience | Chấp nhận lời khai không đáng tin hoặc token cấp cho hệ thống khác | Xác thực token và kiểm tra issuer/audience/thời hạn |
| Tra tài nguyên theo ID nhưng không kiểm tra sở hữu/phạm vi | Dễ phát sinh BOLA/IDOR: đổi ID để đọc đối tượng người khác | Đối chiếu principal, tenant, quan hệ với từng tài nguyên |
| Không xét thay đổi membership và quyền đã thu hồi | Quyền cũ tiếp tục hiệu lực ngoài mong muốn | Thiết kế TTL, invalidation hoặc kiểm tra quyền hiện hành cho thao tác nhạy cảm |
| Ghi đè principal khi đóng vai người dùng | Mất khả năng truy vết người thực hiện | Giữ `actor`, `effective principal` và bằng chứng ủy quyền |

Khi không tìm thấy điều kiện `ALLOW` rõ ràng, áp dụng **deny by default**. Nếu các thuộc tính cần thiết không khả dụng hoặc không xác minh được, xử lý theo hướng **fail closed** thay vì tự cho phép truy cập.

## 9. Audit và kiểm thử dựa trên principal

Một bản ghi audit cho quyết định quyền thường cần các trường: `requestId`, `timestamp`, `actorPrincipalId`, `effectivePrincipalId` (nếu khác), `tenantId`, `action`, `resourceType`, `resourceId`, `decision`, `policyVersion` và lý do quyết định ở mức thích hợp. Dữ liệu log phải được kiểm soát truy cập và hạn chế ghi token, credential hoặc thông tin nhạy cảm không cần thiết.

Để kiểm thử, không chỉ dùng tài khoản `admin`. Hãy tạo ít nhất hai tenant, hai người dùng có quyền khác nhau và hai tài nguyên có ID khác nhau. Những trường hợp sau phải được xác minh ở **API server**:

| Trường hợp kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Token thiếu, hết hạn hoặc không hợp lệ | Không hình thành principal đã xác thực; trả lỗi xác thực phù hợp (thường `401`) |
| Principal có role đúng, đọc tài nguyên thuộc đúng tenant | `ALLOW`, nếu các điều kiện khác đều thỏa |
| Cùng principal đổi ID tài nguyên sang đối tượng của người khác mà không được chia sẻ | `DENY` |
| Principal là `admin` ở tenant B nhưng gọi API tài nguyên thuộc tenant A | `DENY` nếu không có quyền tương ứng tại A |
| Client tự đổi `role` thành `admin`, sửa header `X-Tenant-Id` hoặc body `userId` | Không làm tăng quyền vì server không tin các giá trị tự khai |
| Role hoặc membership bị thu hồi | Không tiếp tục cho phép sau thời điểm hiệu lực mà chính sách thu hồi quy định |
| Dịch vụ gọi thay mặt người dùng với scope `report.read`, thử thao tác `report.delete` | `DENY` |
| Hỗ trợ khách hàng đóng vai người dùng | Chỉ được phép khi đủ quyền, đúng phạm vi; audit vẫn nhận diện người hỗ trợ |

Tùy chính sách chống dò tìm tài nguyên, API có thể dùng `403 Forbidden` hoặc che giấu sự tồn tại của một đối tượng bằng `404 Not Found`. Điều quan trọng là **không rò rỉ dữ liệu** và hành vi phản hồi nhất quán. Những quy tắc này phải được kiểm thử cùng truy vấn danh sách, tải tệp, thao tác cập nhật/xóa và các tác vụ bất đồng bộ.

## 10. Tình huống thực hành

**Bối cảnh:** Hệ thống quản lý hóa đơn có tenant `north` và `south`. Mai (`usr_15`) là `invoice_viewer` tại `north` và `tenant_admin` tại `south`. Dịch vụ `export-worker` xuất báo cáo theo yêu cầu người dùng.

Hãy tự trả lời trước khi xem gợi ý:

1. Mai đăng nhập thành công, chọn tenant `north`, rồi mở hóa đơn của `south`. Điều gì quyết định kết quả?
2. Mai đổi header `X-Tenant-Id` thành `south` nhưng vẫn yêu cầu xuất hóa đơn của `north`. Server nên làm gì?
3. `export-worker` nhận `userId=usr_15` trong body. Giá trị này đã đủ để dịch vụ xuất mọi hóa đơn của Mai chưa?
4. Nếu `export-worker` hành động thay mặt Mai, audit nên ghi lại những principal nào?

**Gợi ý đáp án:**

1. Phải đối chiếu tenant của tài nguyên, tenant hợp lệ cho yêu cầu và quyền của Mai tại tenant được xét; đăng nhập thành công không đủ để `ALLOW`.
2. Kiểm tra Mai có được sử dụng tenant `south` hay không, nhưng vẫn từ chối truy cập hóa đơn thuộc `north` nếu yêu cầu không thỏa điều kiện phạm vi; không tin header như bằng chứng quyền.
3. Chưa đủ. Dịch vụ phải xác thực caller, xác minh ngữ cảnh ủy quyền, kiểm tra quyền/scope và phạm vi tenant, rồi chỉ xuất những dữ liệu thực sự được phép.
4. Ghi được cả `actorPrincipalId` của `export-worker` và `effectivePrincipalId` của Mai, cùng hành động, tenant, tài nguyên, kết quả và dấu vết yêu cầu.

## Ghi nhớ

**Principal trả lời câu hỏi “ai/cái gì đang được xét quyền”.** Vai trò, nhóm, tenant, quan hệ sở hữu và mức xác thực là dữ liệu hỗ trợ **ra quyết định trên hành động và tài nguyên cụ thể**. Principal phải bắt nguồn từ ranh giới tin cậy của server; quyền phải được kiểm tra trên từng request, kể cả khi chủ thể đã đăng nhập. Trong môi trường nhiều tenant và nhiều dịch vụ, cần đặc biệt giữ đúng phạm vi quyền và phân biệt chủ thể thực sự thao tác với chủ thể được đại diện.
