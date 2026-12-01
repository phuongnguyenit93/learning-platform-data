# Thực thi quyền tại API và tránh chỉ ẩn nút trên giao diện

## 1. Quyền truy cập phải được quyết định tại ranh giới dữ liệu

Một ứng dụng có thể ẩn nút “Phê duyệt” khi người dùng không có quyền. Cách làm này giúp giao diện dễ sử dụng, nhưng không ngăn người dùng gửi HTTP request bằng công cụ khác, sửa mã JavaScript hoặc gọi lại một request đã lưu.

Nếu API vẫn thực hiện thao tác khi nhận request đó, hệ thống chưa thực thi phân quyền.

Trong một hệ thống dùng Keycloak Authorization Services, có hai trách nhiệm cần nối với nhau:

- Keycloak đánh giá policy và permission theo cấu hình, đồng thời có thể cấp token mang quyền hoặc trả quyết định phân quyền.
- API, gateway hoặc thành phần bảo vệ tài nguyên phải thực thi kết quả trên request cụ thể trước khi đọc dữ liệu hoặc thay đổi trạng thái.

Bài học sử dụng ví dụ API hóa đơn. Người dùng có thể được đọc một hóa đơn nhưng không được phê duyệt; quyền với hóa đơn của tenant A không tự mở quyền với hóa đơn của tenant B.

Mọi ví dụ đều độc lập với ngôn ngữ lập trình và framework. Cấu hình Keycloak chỉ phát huy tác dụng khi đường xử lý API thật sự yêu cầu và kiểm tra quyền phù hợp.

## 2. Vì sao ẩn nút không tạo thành ranh giới bảo mật?

Giả sử giao diện dùng đoạn điều kiện sau:

```text
Nếu capabilities.approve là true:
    hiển thị nút Phê duyệt
```

Người dùng vẫn có thể gửi:

```http
POST /invoices/INV-1042/approval HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{}
```

Không có gì trong HTTP request chứng minh nó đến từ một nút được hiển thị hợp lệ. API cũng không được tin các trường như:

```json
{
  "canApprove": true,
  "role": "administrator",
  "tenantId": "tenant-a"
}
```

Đó là dữ liệu caller có thể tự thay đổi, không phải quyết định phân quyền.

Các biện pháp sau cũng không thay thế kiểm tra quyền tại API:

| Biện pháp | Giá trị thực tế | Điều chưa được bảo đảm |
| --- | --- | --- |
| Ẩn nút hoặc khóa menu | Cải thiện trải nghiệm | Request trực tiếp vẫn có thể được gửi |
| Kiểm tra route ở frontend | Giảm điều hướng không phù hợp | Không bảo vệ endpoint phía server |
| CORS | Kiểm soát một số tương tác từ trình duyệt | Không ngăn công cụ HTTP hoặc mọi caller khác |
| ID khó đoán | Giảm khả năng đoán tài nguyên | Người biết ID vẫn cần bị kiểm tra quyền |
| HTTPS | Bảo vệ kênh truyền | Không xác định caller được làm gì |
| Đăng nhập thành công | Xác định danh tính | Không cấp mọi quyền trên mọi đối tượng |

Giao diện và API có thể cùng dùng thông tin quyền, nhưng API là nơi đưa ra quyết định cuối cùng đối với dữ liệu mà nó quản lý.

## 3. Tách xác thực, phân quyền và điều kiện nghiệp vụ

Một request cần vượt qua ba nhóm kiểm tra khác nhau:

| Nhóm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Xác thực | Caller là ai và bằng chứng có hợp lệ không? | Access token đúng issuer, chữ ký và thời hạn |
| Phân quyền | Caller có được thực hiện hành động này trên tài nguyên này không? | Có scope `approve` trên resource của `INV-1042` |
| Nghiệp vụ | Tài nguyên hiện tại có cho phép thay đổi này không? | Hóa đơn chưa đóng và người tạo không tự phê duyệt |

Có token hợp lệ chưa đủ để duyệt hóa đơn. Có permission `approve` cũng chưa chắc được duyệt một hóa đơn đã hủy.

Luồng tổng quát:

```mermaid
flowchart TD
    REQ[HTTP request] --> AUTHN[Xác thực token và caller]
    AUTHN --> MAP[Xác định tenant, resource và hành động]
    MAP --> AUTHZ[Kiểm tra permission hoặc quyết định phân quyền]
    AUTHZ --> DOMAIN[Kiểm tra trạng thái và quy tắc nghiệp vụ]
    DOMAIN --> EXEC[Đọc dữ liệu hoặc cập nhật]
    EXEC --> AUDIT[Phản hồi và ghi dấu vết phù hợp]
```

Nhánh không đạt phải dừng xử lý trước khi tạo tác dụng phụ. Không gửi email, phát sự kiện, tạo job hoặc ghi dữ liệu rồi mới kiểm tra quyền.

## 4. Xây dựng hợp đồng quyền cho từng endpoint

Không nên bắt đầu bằng một điều kiện chung như “có role nhân viên thì cho gọi toàn bộ API”. Trước tiên lập bản đồ endpoint, hành động và tài nguyên.

| Endpoint | Resource cần kiểm tra | Scope hoặc quyền cần có | Kiểm tra bổ sung |
| --- | --- | --- | --- |
| `GET /invoices/{id}` | Hóa đơn được yêu cầu | `read` | Tenant, trường dữ liệu được phép xem |
| `POST /invoices` | Miền tạo hóa đơn phù hợp | `create` | Tenant đích và dữ liệu đầu vào |
| `PATCH /invoices/{id}` | Hóa đơn được sửa | `edit` | Trạng thái và danh sách trường được sửa |
| `POST /invoices/{id}/approval` | Hóa đơn được duyệt | `approve` | Tách biệt nhiệm vụ, trạng thái, hạn mức |
| `GET /invoices/{id}/export` | Hóa đơn được xuất | `export` | Dữ liệu nhạy cảm và định dạng xuất |
| `DELETE /invoices/{id}` | Hóa đơn bị xóa | `delete` | Quy tắc lưu giữ và trạng thái |

Scope trong bảng là thiết kế minh họa; chúng cần được tạo và liên kết với permission phù hợp. Không giả định Keycloak tự ánh xạ tên HTTP method thành những scope này.

Cũng không tự suy rằng `edit` bao gồm `read`, hoặc `approve` bao gồm `export`. Nếu muốn có quan hệ như vậy, phải biểu diễn và kiểm thử rõ trong mô hình quyền.

Đối với thao tác tạo mới, đối tượng chưa tồn tại nên cần xác định resource hoặc miền quyền phù hợp cho hành động tạo. Không bỏ qua phân quyền chỉ vì chưa có resource ID của đối tượng mới.

Mỗi endpoint phải có hợp đồng rõ ràng. Route mới không được mặc định mở chỉ vì chưa có mục trong danh sách permission.

## 5. Xác thực token đúng trước khi đọc quyền

API cần chấp nhận loại token dành cho truy cập API. ID token phục vụ mục đích đăng nhập và không nên được dùng thay access token chỉ vì có các claim quen thuộc.

Với JWT access token, các kiểm tra thường bao gồm:

- Chữ ký hợp lệ bằng khóa của issuer đã được cấu hình tin cậy.
- Issuer đúng với realm hoặc tập issuer được chấp nhận.
- Audience phù hợp với API theo hợp đồng triển khai.
- Thời hạn và các điều kiện thời gian được kiểm tra với độ lệch đồng hồ hợp lý.
- Thuật toán và loại token thuộc cấu hình cho phép.
- Các claim định danh cần thiết hiện diện và có ý nghĩa đúng.

Không chỉ tách ba phần JWT rồi đọc JSON. Giải mã payload không chứng minh người gửi không sửa nội dung.

Khi lấy khóa qua JWKS, dựa vào issuer đã tin cậy và endpoint tương ứng. Không tin một URL khóa tùy ý xuất hiện trong token hoặc request. Quản lý cache khóa và xử lý xoay khóa có kiểm soát; khóa không xác định không phải lý do để bỏ kiểm tra chữ ký.

Nếu dùng introspection, cần xác thực lời gọi theo cấu hình và kiểm tra cả trạng thái token lẫn thông tin cần cho phân quyền. `active=true` không tự chứng minh quyền trên một hóa đơn cụ thể.

Trong hệ thống chấp nhận nhiều issuer, `sub` cần được hiểu trong ngữ cảnh issuer. Hai token từ hai realm có giá trị `sub` giống nhau không nhất thiết biểu diễn cùng một danh tính.

Đối với token máy với máy, cần xác định rõ danh tính workload và quyền của nó. Không gán một người dùng giả định hoặc tự chuyển service account thành tài khoản quản trị để tái sử dụng logic cũ.

## 6. Hai cách tích hợp quyết định từ Authorization Services

### Kiểm tra quyền trong token

Một RPT hoặc token quyền phù hợp có thể chứa permission theo resource và scope:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "<resource-id-for-INV-1042>",
        "scopes": ["read"]
      }
    ]
  }
}
```

Sau khi xác thực token, API phải tìm đúng resource ID và kiểm tra hành động cần thiết. Trích đoạn trên không cấp quyền `approve`, cũng không cấp quyền `read` trên hóa đơn khác.

Không chỉ kiểm tra “danh sách permissions không rỗng”. Không dùng tên hiển thị thay cho định danh ổn định nếu việc đó có thể gây nhầm lẫn tài nguyên.

### Lấy quyết định phân quyền trong quá trình xử lý

API hoặc thành phần thực thi có thể yêu cầu Keycloak đánh giá quyền theo luồng được hỗ trợ. Khi đó phải cung cấp đúng chủ thể, resource server, resource và scope cần kiểm tra.

Không thay token người dùng bằng token service account đặc quyền rồi coi kết quả là quyền của người dùng. Token dịch vụ có thể cần cho một số lời gọi kỹ thuật nhưng không tự bảo toàn danh tính requesting party.

Hai cách tích hợp có đánh đổi về độ trễ, tải và thời gian cập nhật quyền. Có thể dùng cache hoặc phối hợp các cách theo thiết kế, nhưng phải xác định chính xác khi nào một quyết định được xem là còn hợp lệ.

Nếu hợp đồng yêu cầu permission theo resource mà token không có permission phù hợp, kết quả phải là từ chối hoặc tiếp tục luồng xin quyền có kiểm soát. Không tự rơi về điều kiện role rộng để request thành công.

## 7. Ánh xạ đúng đối tượng và giữ ranh giới tenant

Một lỗi phổ biến là kiểm tra quyền cho đối tượng A nhưng sau đó đọc hoặc sửa đối tượng B.

Ví dụ nguy hiểm:

```text
URL yêu cầu: /invoices/INV-1042
Body do caller gửi: resourceId = resource-cua-INV-2000
API kiểm tra resourceId trong body
API cập nhật INV-1042
```

Nếu caller có quyền với `INV-2000`, API có thể đã kiểm tra một quyền không liên quan tới đối tượng được sửa.

Cách xử lý:

1. Nhận ID nghiệp vụ từ route theo hợp đồng.
2. Xác định tenant hoặc miền dữ liệu từ ngữ cảnh đã được xác thực và quan hệ được tin cậy.
3. Tra đối tượng trong phạm vi đó.
4. Lấy ánh xạ resource ID từ dữ liệu phía server.
5. Kiểm tra quyền cho chính đối tượng vừa xác định.
6. Đọc hoặc cập nhật cùng đối tượng đó.

Không tin `tenantId`, `ownerId` hoặc `resourceId` trong body chỉ vì caller đã đăng nhập. Nếu API cho phép chọn tenant, phải đối chiếu tenant được chọn với quyền thật của caller.

Truy vấn dữ liệu có thể được giới hạn từ đầu, ví dụ về mặt ý tưởng:

```sql
SELECT id, tenant_id, authorization_resource_id, status, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` phải được xác định qua logic đáng tin cậy, không chỉ sao chép tham số URL. Truy vấn giới hạn tenant giúp giảm nhầm lẫn nhưng chưa thay thế toàn bộ kiểm tra resource, scope hoặc quyền trên trường dữ liệu.

Không cho phép cập nhật hàng loạt các trường nhạy cảm từ body. Một endpoint `edit` thông thường có thể chỉ cho sửa mô tả, trong khi `tenant_id`, `owner_id`, trạng thái phê duyệt hoặc tổng tiền cần quyền và kiểm tra riêng.

## 8. Mẫu xử lý một thao tác phê duyệt

Mã giả dưới đây mô tả trách nhiệm; tên hàm không đại diện cho một SDK cụ thể:

```text
function approveInvoice(request):
    identity = authenticateAccessToken(request.authorization)
    tenant = resolveAuthorizedTenant(identity, request.tenantSelector)

    invoice = findInvoiceWithinTenant(request.invoiceId, tenant.id)
    if invoice does not exist:
        return resourceNotAvailableResponse()

    decision = authorize(
        subject = identity,
        resourceServer = "invoice-api",
        resourceId = invoice.authorizationResourceId,
        scope = "approve"
    )

    if decision is not an explicit valid permit:
        return forbiddenResponse()

    begin transaction
        current = loadInvoiceForConsistentUpdate(invoice.id, tenant.id)

        require current is still approvable
        require current.creatorId is not identity.userId
        require current amount is within the applicable approval limit
        require expected version and other mandatory conditions match

        mark current as approved by identity
        write audit record and required transactional event data
    commit

    return success
```

Việc xin quyết định từ một dịch vụ bên ngoài và cập nhật cơ sở dữ liệu không tự tạo thành một giao dịch nguyên tử xuyên hệ thống. Thiết kế cần xác định độ mới của quyết định có thể chấp nhận và giữ nhất quán các điều kiện nghiệp vụ tại thời điểm ghi.

Nếu hóa đơn thay đổi trạng thái hoặc số tiền giữa lúc kiểm tra và lúc cập nhật, dùng cơ chế nhất quán phù hợp như khóa, kiểm tra phiên bản hoặc cập nhật có điều kiện. Không tin một bản sao đối tượng cũ chỉ vì permission đã được cho phép.

Đối với yêu cầu phải phản ánh việc thu hồi quyền ngay trước khi ghi, cần thiết kế và kiểm chứng cơ chế bổ sung phù hợp. Không mô tả token còn hạn như bằng chứng rằng mọi điều kiện tại nguồn vẫn chưa thay đổi.

Không ghi phản hồi thành công trước khi giao dịch thực sự hoàn tất. Các tác dụng phụ bên ngoài cần cơ chế phù hợp để không xảy ra khi giao dịch bị hủy.

## 9. Danh sách, tìm kiếm và phân trang cũng cần quyền

Kiểm tra endpoint đọc một đối tượng là chưa đủ. Các endpoint danh sách, tìm kiếm, đếm, thống kê hoặc xuất dữ liệu có thể làm lộ thông tin ngoài phạm vi.

Ví dụ, người dùng không được đọc hóa đơn của tenant B nhưng vẫn có thể biết tổng doanh thu tenant B nếu endpoint thống kê không có giới hạn tương ứng.

Với danh sách, cần xác định mô hình quyền:

- Caller có quyền đọc toàn bộ tập dữ liệu đã được giới hạn theo tenant?
- Caller chỉ được xem các đối tượng cụ thể được chia sẻ?
- Một số trường bị ẩn ngay cả khi đối tượng được phép đọc?

Quyền `read` với một hóa đơn không tự cho phép liệt kê mọi hóa đơn. Ngược lại, một quyền truy vấn danh sách không tự cấp mọi thao tác trên từng đối tượng.

Nên áp dụng bộ lọc quyền trong chiến lược truy vấn hoặc truy xuất dữ liệu phù hợp. Việc lấy toàn bộ dữ liệu rồi lọc trong bộ nhớ có thể gây rò rỉ qua log, cache, số đếm, thời gian phản hồi hoặc xử lý phân trang sai.

Nếu kiến trúc cần kiểm tra từng đối tượng, phải xử lý nhất quán cả nội dung, tổng số và con trỏ phân trang. Không trả `total=10000` từ tập không được phép trong khi danh sách đã được lọc còn vài bản ghi, trừ khi việc công bố số đếm đó là chủ ý đã được chấp thuận trong hợp đồng dữ liệu.

## 10. Bulk, export và công việc bất đồng bộ

Các đường xử lý ít được nhìn thấy trên giao diện vẫn là điểm thực thi quyền:

| Đường xử lý | Rủi ro | Yêu cầu |
| --- | --- | --- |
| Bulk update | Một request chứa cả đối tượng được phép và bị cấm | Kiểm tra tập đối tượng và có quy tắc xử lý toàn bộ hoặc từng phần rõ ràng |
| Export | Dữ liệu nhiều đối tượng hoặc nhiều trường nhạy cảm | Kiểm tra phạm vi dữ liệu và quyền xuất tương ứng |
| Background job | Quyền thay đổi giữa lúc tạo và lúc chạy | Xác định chủ thể, phạm vi và thời điểm đánh giá lại |
| Tải kết quả job | Người khác đoán hoặc lấy được job ID | Kiểm tra quyền truy cập job và tệp kết quả |
| Webhook hoặc sự kiện | Dữ liệu gửi tới đích ngoài hệ thống | Kiểm tra chủ thể đăng ký, đích nhận và phạm vi dữ liệu |

Không tạo một job đặc quyền chỉ vì người dùng được phép mở màn hình nhập liệu. Việc tạo job, chạy job và đọc kết quả là những hành động có thể cần kiểm tra riêng.

Với thao tác bulk, không chỉ kiểm tra đối tượng đầu tiên. Nếu chọn xử lý từng phần, phản hồi và audit phải cho biết kết quả phù hợp mà không tiết lộ đối tượng caller không được biết.

Không giữ nguyên một bearer token người dùng trong hàng đợi dài hạn mà chưa có thiết kế về thời hạn, lưu trữ và thu hồi. Workload bất đồng bộ cần mô hình danh tính và ủy quyền rõ, tránh việc token dịch vụ rộng tự biến thành quyền thực hiện mọi yêu cầu do người dùng gửi.

## 11. Gateway và các đường truy cập khác

Gateway có thể xác thực token hoặc chặn request không có scope, nhưng thường không có đủ dữ liệu để kiểm tra owner, tenant, trạng thái và resource ID nội bộ.

Có thể phân chia:

```text
Gateway:
  kiểm tra token và các điều kiện chung

API nghiệp vụ:
  kiểm tra đối tượng, scope theo resource và trạng thái nghiệp vụ
```

Không tin một header như `X-User-Id` từ Internet chỉ vì gateway cũng dùng header đó. Nếu truyền ngữ cảnh đã xác thực giữa các thành phần, phải có cơ chế chống giả mạo và ngăn caller đi vòng qua điểm kiểm tra.

Các đường sau cần được rà soát:

- Địa chỉ API nội bộ bị gọi trực tiếp, bỏ qua gateway.
- API cũ hoặc phiên bản khác chưa có kiểm tra mới.
- GraphQL, RPC, WebSocket hoặc download endpoint cung cấp cùng dữ liệu.
- Route quản trị, endpoint kiểm thử hoặc đường xuất tệp.
- Dịch vụ phía sau nhận request từ dịch vụ khác và tự tin mọi lời gọi nội bộ.

Một request đến từ mạng nội bộ chưa tự chứng minh được phép truy cập đối tượng. Danh tính workload, ngữ cảnh người dùng khi có và quyền của hành động vẫn cần được xác định theo hợp đồng giữa các dịch vụ.

## 12. Giao diện sử dụng quyền để hỗ trợ người dùng

Giao diện vẫn nên ẩn hoặc vô hiệu hóa hành động không khả dụng để tránh gây nhầm lẫn. Dữ liệu quyền có thể lấy từ một endpoint capability đã được bảo vệ, ví dụ:

```json
{
  "invoiceId": "INV-1042",
  "actions": {
    "read": true,
    "edit": false,
    "approve": false,
    "export": true
  }
}
```

Phản hồi này cần được tính theo người dùng và đối tượng hiện tại. Không lưu một bộ capability dùng chung cho mọi người hoặc suy quyền của một hóa đơn sang toàn bộ danh sách.

Capability là thông tin hỗ trợ giao diện tại một thời điểm. Khi người dùng bấm nút, API vẫn kiểm tra quyền lại theo mô hình thực thi. Nếu trạng thái hoặc quyền đã đổi, giao diện phải xử lý phản hồi từ chối hoặc xung đột một cách rõ ràng.

Không gửi xuống frontend các trường dữ liệu nhạy cảm rồi chỉ dùng CSS để che. Dữ liệu đã xuất hiện trong phản hồi có thể được xem bằng công cụ phát triển hoặc request trực tiếp. Việc giới hạn trường phải được thực hiện trước khi API trả dữ liệu.

## 13. Phản hồi lỗi và hành vi khi dịch vụ phân quyền lỗi

Các nhóm phản hồi thường cần phân biệt:

| Trường hợp | Cách xử lý khái quát |
| --- | --- |
| Thiếu token hoặc token không hợp lệ | Từ chối xác thực, thường là `401` |
| Đã xác thực nhưng thiếu quyền | Từ chối phân quyền, thường là `403` |
| Không muốn tiết lộ tài nguyên có tồn tại | Có thể dùng phản hồi không tìm thấy theo chính sách nhất quán |
| Có quyền nhưng trạng thái nghiệp vụ không cho phép | Phản hồi lỗi nghiệp vụ hoặc xung đột theo hợp đồng API |
| Không lấy được quyết định bắt buộc | Không tự tạo kết quả cho phép; trả lỗi phù hợp |

Không trả toàn bộ cây policy, tên group đặc quyền hoặc thông tin xác thực trong thông báo lỗi cho caller. Chi tiết điều tra nên nằm trong hệ thống quan sát được kiểm soát.

Nếu Keycloak không sẵn sàng và API bắt buộc cần quyết định mới, hệ thống không được mặc định bỏ qua phân quyền. Có thể dùng quyết định đã cache nếu thiết kế cho phép và còn hợp lệ, nhưng phải giới hạn phạm vi, thời hạn và điều kiện sử dụng.

Phân biệt cache token hoặc khóa để xác thực với cache quyết định quyền. Việc có khóa xác minh chữ ký không có nghĩa một quyền đã thu hồi vẫn được phép kéo dài vô hạn.

Khi dùng cookie để xác thực trong trình duyệt, cần xử lý các biện pháp bảo vệ request phù hợp, bao gồm CSRF theo mô hình triển khai. Kiểm tra CSRF và kiểm tra quyền là hai lớp khác nhau; vượt qua lớp này không tự thỏa lớp kia.

## 14. Kiểm thử bằng cách bỏ qua giao diện

Một bộ kiểm thử có ý nghĩa phải gọi HTTP trực tiếp với token của các danh tính khác nhau.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Không có token, gọi endpoint được bảo vệ | Bị từ chối |
| Token bị sửa, hết hạn, sai issuer hoặc sai audience | Bị từ chối |
| Người chỉ có quyền đọc gọi `approve` | Bị từ chối, hóa đơn không thay đổi |
| Token có quyền cho hóa đơn A gọi hóa đơn B | Bị từ chối |
| Người tenant A dùng ID của tenant B | Không đọc hoặc thay đổi được dữ liệu tenant B |
| Caller tự gửi `canApprove=true` hoặc role quản trị | Không làm tăng quyền |
| Caller sửa `tenantId`, `ownerId` hoặc resource ID | Không vượt qua ánh xạ và chính sách phía server |
| Bulk chứa một đối tượng ngoài quyền | Xử lý đúng hợp đồng, không thay đổi trái phép |
| Download hoặc export cùng dữ liệu qua route khác | Cùng ranh giới dữ liệu được giữ |
| Quyền bị thu hồi nhưng giao diện còn nút cũ | API xử lý theo chính sách thời hạn đã xác định |
| Hóa đơn đổi trạng thái trong lúc xử lý | Không phê duyệt trái quy tắc nhất quán |
| Dịch vụ quyết định lỗi | Không tự cho phép |

Ngoài mã HTTP, kiểm tra trạng thái dữ liệu và tác dụng phụ. Một API trả lỗi sau khi đã phát sự kiện phê duyệt vẫn có thể gây hậu quả dù client thấy request thất bại.

Dùng dữ liệu kiểm thử riêng cho các thao tác ghi. Không thử quyền xóa hoặc đặt lại trạng thái trên đối tượng sản xuất chỉ để xác nhận một cấu hình.

## 15. Theo dõi và duy trì điểm thực thi

Mỗi quyết định quan trọng nên có dấu vết đủ để điều tra: chủ thể hoặc workload, tenant, resource, hành động, kết quả và mã liên kết request. Tránh ghi token, secret hoặc toàn bộ dữ liệu cá nhân vào log.

Không giả định log của Keycloak ghi nhận mọi lần API đọc dữ liệu. Nếu API kiểm tra RPT cục bộ, Keycloak có thể không nhận một request tương ứng tại thời điểm sử dụng. API phải có khả năng quan sát phù hợp với hành vi của chính nó.

Khi thêm endpoint hoặc đổi mô hình quyền, cập nhật bản đồ endpoint và các ca từ chối tương ứng. Rà soát lại sau thay đổi policy, resource mapping, token mapper, gateway hoặc cơ chế cache.

Một endpoint có thể được xem là bảo vệ đúng khi quyền được kiểm tra trên request thật, cho đúng chủ thể, đúng đối tượng và đúng hành động trước mọi tác dụng phụ. Giao diện giúp người dùng hiểu điều gì đang khả dụng; API giữ ranh giới đó ngay cả khi caller bỏ qua toàn bộ giao diện.