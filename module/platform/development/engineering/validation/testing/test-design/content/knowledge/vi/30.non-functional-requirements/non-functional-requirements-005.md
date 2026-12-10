# Kiểm tra quyền, dữ liệu nhạy cảm và đầu vào không được tin cậy

Một chức năng có thể trả đúng dữ liệu và vẫn vi phạm yêu cầu phi chức năng nếu người dùng xem được tài nguyên ngoài quyền, response làm lộ thông tin nhạy cảm hoặc dữ liệu đầu vào khiến hệ thống thực hiện thao tác ngoài dự kiến. Những lỗi này thường không xuất hiện trong happy path. Chúng cần test có danh tính, quyền, ranh giới dữ liệu và đầu vào được lựa chọn có chủ đích.

Thiết kế test bảo mật cần trả lời ba câu hỏi: **ai được phép làm gì trên tài nguyên nào trong ngữ cảnh nào; dữ liệu nào được phép lộ ra ở từng ranh giới; và hệ thống xử lý đầu vào không đáng tin cậy như thế nào**. Expected result phải mô tả cả response lẫn tác dụng phụ: dữ liệu nào được đọc, tạo, sửa hoặc xóa; trường nào được trả về; log nào được ghi; và hành động nào phải bị từ chối.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này chuyển yêu cầu về quyền truy cập, bảo vệ dữ liệu và xử lý đầu vào thành test case có tiền điều kiện, request, expected status/body, trạng thái dữ liệu, side effects bị cấm và bằng chứng truy vết. Các ví dụ mang tính minh họa; quyền, phân loại dữ liệu và chính sách lưu trữ thực tế phải theo yêu cầu đã được chủ sở hữu hệ thống phê duyệt.

## 1. Chuyển yêu cầu phi chức năng thành tiêu chí kiểm thử

Yêu cầu bảo mật thường được viết ở mức khái quát, chẳng hạn:
- Người dùng chỉ xem được dữ liệu thuộc tenant của mình.
- Nhân viên hỗ trợ không được xem đầy đủ thông tin thanh toán.
- Token hết hạn không được dùng để truy cập API.
- Nội dung do người dùng nhập không được thực thi như câu lệnh.
- Dữ liệu bí mật không xuất hiện trong log.
- Tệp tải lên phải đáp ứng loại, kích thước và chính sách quét được công bố.

Các câu này cần được chuyển thành điều kiện có thể kiểm chứng. Một yêu cầu tốt xác định actor, action, resource, context, dữ liệu nhạy cảm, điều kiện từ chối và bằng chứng cần thu thập.

### 1.1. Mẫu phân rã yêu cầu

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Actor | Ai thực hiện? | Customer, support agent, admin |
| Action | Thao tác nào? | Read, create, update, delete, export |
| Resource | Đối tượng nào? | Order, profile, payment, file |
| Scope | Phạm vi dữ liệu nào? | Tenant, owner, project |
| Context | Điều kiện nào ảnh hưởng quyền? | Trạng thái, thời gian, thiết bị, approval |
| Data classification | Dữ liệu nhạy cảm ở mức nào? | Public, internal, confidential, restricted |
| Expected allow | Khi nào phải cho phép? | Owner đọc đơn của mình |
| Expected deny | Khi nào phải từ chối? | User tenant khác đọc đơn |
| Observable result | Có thể quan sát ở đâu? | HTTP response, DB, audit, event |
| Traceability | Liên kết với yêu cầu nào? | Requirement ID, policy ID |

### 1.2. Viết expected result theo hành vi

Không ghi đơn giản “trả 403”. Một test quyền truy cập cần xác minh:
- Status và error code theo API contract.
- Response không chứa dữ liệu của tài nguyên bị từ chối.
- Không có thay đổi database ngoài audit được phép.
- Không phát event thành công hoặc gửi notification.
- Không gọi dependency tạo tác dụng phụ.
- Audit ghi nhận hành động bị từ chối nếu chính sách yêu cầu.

Một số hệ thống dùng 404 thay cho 403 để không tiết lộ sự tồn tại của resource. Test phải theo chính sách đã công bố, không áp đặt một status chung.

## 2. Xác định ranh giới tin cậy và bề mặt tấn công

Đầu vào không đáng tin cậy có thể đến từ người dùng, client, tệp, webhook, message broker, dịch vụ ngoài hoặc dữ liệu đã lưu từ trước. Không được mặc định dữ liệu đã qua UI hoặc một service trung gian là an toàn.

Các ranh giới cần lập danh sách:
- Browser/mobile client tới API.
- API gateway tới service.
- Service tới database và search engine.
- Service tới file/object storage.
- Service tới message broker và consumer.
- Service tới payment, identity hoặc notification provider.
- Import/export, webhook và scheduled job.
- Admin console, support tool và internal API.

### 2.1. Luồng dữ liệu và điểm kiểm soát

~~~mermaid
flowchart TD
    A["Người dùng / client"] --> B["API gateway"]
    B --> C["Authentication"]
    C --> D["Authorization và tenant scope"]
    D --> E["Validation và canonicalization"]
    E --> F["Business service"]
    F --> G["Database / search"]
    F --> H["File storage"]
    F --> I["External service"]
    F --> J["Event broker"]
    G --> K["Response filtering / encoding"]
    H --> K
    I --> K
    J --> L["Consumer validation và authorization"]
    K --> M["Client"]
    F --> N["Audit / logs / traces"]
~~~

Mỗi mũi tên là một điểm có thể cần kiểm thử. Ví dụ, API có thể kiểm tra quyền ở gateway nhưng consumer nhận event vẫn cần xác minh tenant và quyền xử lý. Không nên cho rằng một lớp kiểm soát duy nhất bảo vệ mọi đường đi.

### 2.2. Lập danh sách nguồn đầu vào

| Nguồn | Ví dụ | Kiểm tra cần xem xét |
|---|---|---|
| Path parameter | orderId, fileId | Resource ownership và format |
| Query parameter | sort, filter, page | Allow-list, giới hạn và scope |
| Header | Authorization, Host, X-Forwarded-* | Trust proxy và parsing |
| JSON/form body | tên, địa chỉ, amount | Schema, business validation, mass assignment |
| Cookie | session ID | Secure, HttpOnly, SameSite, expiry |
| File upload | PDF, image, archive | Type, size, content và storage |
| Webhook | payment event | Signature, replay, event identity |
| Message | event từ broker | Schema, producer trust, tenant và deduplication |
| Import data | CSV, spreadsheet | Formula injection, encoding và row limits |
| External response | provider payload | Schema, size, timeout và trust boundary |

### 2.3. Dữ liệu nội bộ cũng có thể không đáng tin

Dữ liệu lưu trong database có thể đến từ import, API cũ, migration hoặc một service có lỗi. Khi đưa dữ liệu đó vào HTML, SQL, shell, template hoặc log, hệ thống vẫn cần xử lý theo ngữ cảnh. “Đã lưu” không đồng nghĩa “đã an toàn”.

## 3. Authentication và authorization

Authentication xác định danh tính của principal. Authorization quyết định principal đó được phép thực hiện hành động nào trên resource trong context cụ thể.

Hai khái niệm này cần có test riêng:
- Không có hoặc credential sai: xác thực thất bại.
- Xác thực thành công nhưng thiếu quyền: authorization thất bại.
- Credential hợp lệ nhưng đã hết hạn hoặc bị thu hồi: từ chối theo policy.
- Quyền thay đổi sau khi token được cấp: kiểm tra cách hệ thống áp dụng thay đổi.

### 3.1. Ma trận authentication

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không gửi credential | Từ chối theo contract |
| Token hợp lệ, chưa hết hạn | Principal được xác định |
| Token sai chữ ký | Từ chối |
| Token hết hạn | Từ chối hoặc yêu cầu refresh theo flow |
| Token sai issuer/audience | Từ chối |
| Token bị thu hồi | Từ chối trong thời hạn thu hồi đã cam kết |
| Credential sai định dạng | Từ chối an toàn |
| Session hết hạn | Yêu cầu đăng nhập lại |
| Session đã logout | Session không còn được chấp nhận theo policy |

Test nên xác minh response, không tiết lộ token hoặc chi tiết xác thực, và không thực hiện business side effect khi authentication thất bại.

### 3.2. Ma trận authorization

Một mô hình hữu ích là kiểm tra theo:

\[
Authorization = f(Principal, Action, Resource, Context)
\]

Ví dụ:

| Principal | Action | Resource | Context | Expected |
|---|---|---|---|---|
| Customer A | Read | Order A | Cùng owner | Allow |
| Customer A | Read | Order B | Khác owner | Deny |
| Support agent | Read | Payment | Chế độ hỗ trợ, dữ liệu đã mask | Allow giới hạn |
| Support agent | Export | Payment data | Không có approval | Deny |
| Admin | Update role | User | Có quyền quản trị phù hợp | Allow và audit |
| Anonymous | Read | Private profile | Chưa xác thực | Deny |

Không chỉ test vai trò. Quyền có thể phụ thuộc ownership, tenant, trạng thái resource, quan hệ với đối tượng, thời điểm hoặc approval.

### 3.3. Deny by default

Nếu không có rule cho phép rõ ràng, hệ thống nên từ chối theo policy. Test cần tạo:
- Role không được biết tới.
- Permission thiếu.
- Resource không có policy.
- Context thiếu hoặc sai.
- Claim không hợp lệ.
- Route mới chưa được cấu hình quyền.

Expected result là không truy cập được và không có side effect bị cấm. Test này đặc biệt hữu ích khi thêm endpoint hoặc action mới.

## 4. Kiểm thử quyền ở cấp chức năng

Function-level authorization kiểm tra principal có được phép gọi chức năng hay không.

Ví dụ:
- Customer không được gọi endpoint quản trị.
- Support agent không được thay đổi quyền người dùng.
- Read-only role không được gọi thao tác update hoặc delete.
- Service account chỉ được gọi các operation đã cấp.
- Người dùng không được export dữ liệu nếu chưa có quyền export.

### 4.1. Kiểm tra cả giao diện và API

Ẩn nút trên UI không bảo vệ API. Test cần gọi trực tiếp endpoint bằng principal không đủ quyền và xác minh server từ chối. Với chức năng quan trọng, kiểm tra cả route, method và action tương ứng.

### 4.2. Method và route biến thể

Các đường dẫn có thể dùng cùng resource nhưng khác action:
- GET /orders/{id}
- PATCH /orders/{id}
- DELETE /orders/{id}
- POST /orders/{id}/approve
- POST /orders/{id}/export

Test cần xác minh quyền riêng cho từng action. Không suy ra quyền đọc đồng nghĩa với quyền sửa hoặc xóa.

### 4.3. HTTP method override và route alias

Nếu hệ thống hỗ trợ method override, alias hoặc version route, test cần xác minh các đường đi đó áp dụng cùng policy. Không để một route phụ bỏ qua kiểm soát của route chính.

## 5. Kiểm thử quyền ở cấp đối tượng

Object-level authorization kiểm tra principal có quyền trên đúng resource được chỉ định hay không. Một lỗi phổ biến là endpoint xác thực user nhưng chỉ dùng ID client gửi, không kiểm tra ownership hoặc tenant.

Tình huống này thường được gọi là Broken Object Level Authorization (BOLA), trước đây thường mô tả bằng IDOR.

### 5.1. Test ownership

Chuẩn bị:
- User A và User B.
- Order A thuộc User A.
- Order B thuộc User B.
- Token hợp lệ cho từng user.

Các test:
1. User A đọc Order A: cho phép.
2. User A đọc Order B: từ chối.
3. User A sửa Order B: từ chối.
4. User A xóa Order B: từ chối.
5. User B thực hiện các thao tác tương tự trên Order B: theo quyền được cấp.

Kiểm tra cả ID tuần tự, UUID và ID khó đoán. ID khó đoán không thay thế authorization.

### 5.2. Test qua mọi đường truy cập

Resource có thể được truy cập qua:
- API detail.
- Search và list.
- Export.
- Nested route.
- Download file.
- Batch operation.
- GraphQL resolver.
- WebSocket hoặc event subscription.

Một endpoint detail có kiểm tra owner nhưng export không có kiểm tra tương đương vẫn có thể làm lộ dữ liệu.

### 5.3. Không rò rỉ qua metadata

Khi user không có quyền, kiểm tra:
- Body không chứa tên hoặc field của resource.
- Total count không đếm resource ngoài phạm vi.
- Search suggestion không tiết lộ tên.
- Error detail không xác nhận resource tồn tại nếu policy yêu cầu che giấu.
- File URL hoặc presigned URL không được cấp.
- Cache không trả response của principal khác.

## 6. Kiểm thử quyền tenant và ranh giới tổ chức

Multi-tenant system cần bảo đảm dữ liệu và hành động được giới hạn trong tenant hợp lệ.

Tạo fixture có:
- Tenant A và Tenant B.
- User A1, A2 trong Tenant A.
- User B1 trong Tenant B.
- Resource thuộc từng tenant.
- Admin tenant và platform admin nếu có.

### 6.1. Các phép thử xuyên tenant

| Test | Hành động | Expected |
|---|---|---|
| TEN-01 | A1 đọc resource A1 | Allow theo policy |
| TEN-02 | A1 đọc resource B1 | Deny |
| TEN-03 | A1 sửa resource B1 | Deny, không thay đổi dữ liệu |
| TEN-04 | A1 gửi tenantId=B trong query | Server vẫn áp dụng tenant từ identity |
| TEN-05 | A1 dùng cursor tạo ở Tenant B | Deny hoặc invalid cursor |
| TEN-06 | A1 export danh sách | Chỉ dữ liệu Tenant A |
| TEN-07 | A1 xem total count | Chỉ đếm dữ liệu trong scope A |
| TEN-08 | Consumer xử lý event Tenant B | Chỉ xử lý nếu identity/service policy cho phép |

### 6.2. Kiểm tra tenant scope ở mọi lớp

Không chỉ kiểm tra controller. Xác minh repository query, cache key, background job, search index, export và consumer đều giữ tenant scope.

Ví dụ cache key thiếu tenant có thể khiến dữ liệu của A được trả cho B dù database query đã lọc đúng. Test cần chạy cùng request dưới hai principal khác tenant để phát hiện cache contamination.

### 6.3. Tenant context bị thiếu hoặc giả mạo

Nếu request thiếu tenant context hoặc gửi tenant không khớp claim, API cần từ chối hoặc xác định tenant theo quy tắc rõ ràng. Không tự động chọn tenant mặc định không an toàn.

## 7. Kiểm thử quyền ở cấp thuộc tính và trường dữ liệu

Một principal có thể được đọc resource nhưng không được xem mọi field. Đây là property-level authorization hoặc field-level access control.

Ví dụ:
- Customer xem tên và địa chỉ giao hàng của chính mình.
- Support agent xem một phần email hoặc số điện thoại đã mask.
- Chỉ finance role xem thông tin đối soát.
- Chỉ admin được thay đổi role hoặc trạng thái kiểm duyệt.

### 7.1. Kiểm tra response projection

Tạo một resource chứa:
- Public fields.
- Internal fields.
- Confidential fields.
- Restricted fields.

Gọi API bằng các role khác nhau và xác minh:
- Field được phép có mặt.
- Field bị cấm không xuất hiện.
- Field bị mask đúng quy tắc.
- Field không bị trả dưới alias, nested object hoặc metadata khác.
- Không có dữ liệu nhạy cảm trong error response.

### 7.2. Mass assignment

Mass assignment xảy ra khi server bind trực tiếp request body vào object có nhiều thuộc tính hơn client được phép thay đổi.

Ví dụ body gửi lên có thêm:
~~~json
{
  "displayName": "Lan",
  "role": "ADMIN",
  "tenantId": "TENANT-B",
  "isVerified": true,
  "creditLimit": 999999
}
~~~

Nếu endpoint chỉ cho phép cập nhật displayName, các field khác phải bị bỏ qua hoặc từ chối theo contract. Test cần đọc lại resource và xác minh role, tenant, verification state và credit limit không thay đổi.

### 7.3. Field bị ẩn không đồng nghĩa field không thể sửa

Một API có thể không trả field role nhưng vẫn vô tình chấp nhận role trong PATCH. Test cần tách:
- Read permission của field.
- Write permission của field.
- Field có thể thay đổi bởi workflow đặc biệt hay không.
- Audit khi field đặc quyền thay đổi.

## 8. Role, permission và privilege escalation

Privilege escalation xảy ra khi principal có được quyền cao hơn mức được phép, trực tiếp hoặc gián tiếp.

### 8.1. Vertical privilege escalation

Người dùng cấp thấp gọi chức năng dành cho role cao hơn, ví dụ customer gọi admin API.

Test:
- Gửi request trực tiếp, không qua UI.
- Thay role claim phía client nếu token được ký server-side.
- Gửi field role trong request body.
- Thử route quản trị với token hợp lệ nhưng role thấp.
- Kiểm tra background operation không dùng nhầm service privilege.

### 8.2. Horizontal privilege escalation

Người dùng có cùng role truy cập dữ liệu của người dùng khác. Test ownership và tenant scope ở cấp object giúp phát hiện trường hợp này.

### 8.3. Quyền kế thừa và thay đổi role

Nếu role có inheritance hoặc permission bundle:
- Test quyền được kế thừa đúng.
- Permission bị thu hồi không còn hiệu lực theo thời hạn cam kết.
- User chuyển team hoặc tenant không giữ quyền cũ ngoài policy.
- Admin không thể tự cấp quyền vượt phạm vi được phép.
- Quyền thay đổi có audit và approval nếu yêu cầu.

### 8.4. Separation of duties

Một số thao tác cần hai người hoặc hai vai trò khác nhau, ví dụ người tạo không được tự phê duyệt giao dịch.

Test:
- Người tạo tự phê duyệt: từ chối.
- Người khác đủ quyền phê duyệt: cho phép.
- Người phê duyệt không có quyền trên resource: từ chối.
- Approval bị thu hồi hoặc hết hạn: không được sử dụng.
- Hai approval trùng không tạo side effect lặp.

## 9. Session, token và credential

Token và session là dữ liệu nhạy cảm. Test cần xác minh vòng đời, lưu trữ và cách sử dụng.

### 9.1. Token lifecycle

Kiểm tra:
- Token được cấp sau authentication thành công.
- Token có thời hạn đúng.
- Token hết hạn bị từ chối.
- Refresh token có rotation/reuse detection nếu contract yêu cầu.
- Logout hoặc revoke làm token mất hiệu lực theo thời gian cam kết.
- Token sai issuer, audience, signature hoặc algorithm bị từ chối.
- Claim role/scope được kiểm tra phía server.

Không tin claim do client tự sửa. Test cần dùng token được ký trong môi trường test hoặc fixture kiểm soát.

### 9.2. Session cookie

Với session cookie, kiểm tra các thuộc tính phù hợp:
- Secure trên HTTPS.
- HttpOnly nếu JavaScript không cần đọc cookie.
- SameSite theo luồng cross-site đã thiết kế.
- Path/Domain giới hạn phù hợp.
- Expiration và invalidation sau logout.
- Session ID được thay mới sau đăng nhập hoặc nâng quyền khi policy yêu cầu.

### 9.3. Credential không được xuất hiện trong output

Kiểm tra token, password, API key và refresh token không xuất hiện trong:
- Response body không liên quan.
- URL query string.
- Error message.
- Application log.
- Trace attribute.
- Analytics event.
- Audit record không được phép.
- Screenshot hoặc test artifact chia sẻ rộng.

## 10. Phân loại và quản lý dữ liệu nhạy cảm

Trước khi viết test, lập inventory các loại dữ liệu và cách xử lý được yêu cầu.

Ví dụ phân loại:

| Nhóm | Ví dụ | Cách xử lý cần xác định |
|---|---|---|
| Public | Tên sản phẩm công khai | Có thể hiển thị theo policy |
| Internal | ID nội bộ, thông tin vận hành | Chỉ dùng trong phạm vi nội bộ |
| Confidential | Email, số điện thoại, địa chỉ | Giới hạn truy cập, mask hoặc mã hóa theo policy |
| Restricted | Password, token, secret, payment credential | Không log; bảo vệ chặt; không trả ra client |
| Financial | Giao dịch, số tiền, thông tin đối soát | Phân quyền và audit theo nghiệp vụ |
| Health/identity | Dữ liệu định danh hoặc sức khỏe nếu có | Theo phân loại và yêu cầu pháp lý áp dụng |

Tên nhóm chỉ là ví dụ. Tổ chức cần định nghĩa classification và owner cho từng loại dữ liệu.

### 10.1. Data inventory cho test

Mỗi trường dữ liệu nên có:
- Data owner.
- Classification.
- Nguồn tạo.
- Người hoặc service được phép đọc.
- Người hoặc service được phép sửa.
- Nơi lưu trữ.
- Nơi xuất hiện trong response.
- Chính sách mask.
- Chính sách retention và deletion.
- Cách mã hóa hoặc bảo vệ.
- Log/audit policy.

Inventory giúp xác định dữ liệu nào cần kiểm tra ở API, database, cache, event, log và export.

## 11. Data minimization và masking

Chỉ trả dữ liệu cần thiết cho mục đích của chức năng. Một API list thường không cần trả mọi field như API detail.

### 11.1. Response minimization

Test nên xác minh:
- Response chỉ có field thuộc contract.
- Không trả internal ID, secret hoặc metadata không cần thiết.
- Nested object không vô tình mở rộng dữ liệu.
- Field nhạy cảm không xuất hiện trong error details.
- Export chỉ chứa cột đã được phép.

Không nhất thiết cấm mọi field chưa biết nếu contract cho phép extension; nhưng các field nhạy cảm phải được kiểm soát rõ.

### 11.2. Masking

Ví dụ dữ liệu email hoặc số điện thoại được mask trong giao diện hỗ trợ. Test cần xác minh:
- Vị trí và số ký tự được che đúng.
- Không thể lấy giá trị đầy đủ qua API phụ hoặc export.
- Mask không làm mất khả năng phân biệt bản ghi nếu yêu cầu cần một phần.
- User có quyền đặc biệt chỉ được unmask theo policy và hành động được audit.
- Error message không trả lại giá trị đầy đủ.

Masking hiển thị không thay thế kiểm soát truy cập. Nếu API vẫn trả đầy đủ giá trị cho client, chỉ che bằng CSS không bảo vệ dữ liệu.

### 11.3. Masking trong môi trường test

Dữ liệu production dùng trong test cần được xử lý theo chính sách tổ chức. Không đưa dữ liệu thật vào fixture, log hoặc báo cáo nếu không được phê duyệt. Dùng synthetic data hoặc dữ liệu đã được biến đổi phù hợp.

## 12. Mã hóa và bảo vệ dữ liệu khi lưu/truyền

Yêu cầu mã hóa cần được diễn đạt cụ thể: dữ liệu nào, ở đâu, bằng cơ chế nào, trong điều kiện nào và cách kiểm chứng.

### 12.1. Data in transit

Test có thể xác minh:
- Endpoint nhạy cảm chỉ chấp nhận HTTPS theo cấu hình.
- HTTP được chuyển hướng hoặc từ chối theo policy.
- Certificate được xác minh.
- Không chấp nhận certificate hết hạn hoặc hostname không khớp trong client/service cần kiểm tra.
- Không gửi credential qua URL query.
- Service-to-service communication dùng xác thực phù hợp.

Không bỏ qua certificate validation để làm test tích hợp chạy được. Dùng certificate test hợp lệ hoặc CA được cấu hình trong môi trường test.

### 12.2. Data at rest

Test cần xác định:
- Storage nào chứa dữ liệu nhạy cảm.
- Database, object storage, backup và search index có yêu cầu mã hóa không.
- Key được quản lý ở đâu.
- Quy trình rotation và revoke key.
- Quyền truy cập key được giới hạn ra sao.

Không thể chứng minh mã hóa at rest chỉ bằng cách gọi API và thấy response đúng. Cần bằng chứng cấu hình hoặc kiểm tra ở lớp storage trong môi trường được phép.

### 12.3. Password và secret

Password nên được lưu bằng password hashing phù hợp, có salt và cấu hình theo chuẩn của hệ thống; không lưu plaintext hoặc mã hóa có thể giải mã như cách lưu thông thường. API key và secret cần được lưu và phân phối theo secret management policy.

Test:
- Password không xuất hiện khi đọc profile.
- Password không được ghi vào log.
- Reset flow dùng token có giới hạn thời gian và mục đích.
- Secret bị revoke không còn dùng được theo SLA.
- Rotation không làm lộ secret cũ trong response hoặc log.

## 13. Logging, audit và observability an toàn

Log cần đủ thông tin để điều tra nhưng không trở thành nơi rò rỉ dữ liệu.

### 13.1. Phân biệt application log và audit log

- Application log phục vụ vận hành và chẩn đoán.
- Audit log ghi nhận hành động quan trọng, actor, resource, thời điểm và kết quả theo policy.

Hai loại log có thể có retention, quyền truy cập và mức chi tiết khác nhau. Test cần theo yêu cầu riêng.

### 13.2. Trường cần kiểm tra trong audit

Với thao tác nhạy cảm, có thể xác minh:
- Actor ID hoặc service identity.
- Action.
- Resource reference.
- Thời điểm.
- Kết quả allow/deny.
- Correlation ID.
- Lý do hoặc policy decision code nếu được phép.

Không ghi password, bearer token, private key hoặc payload nhạy cảm đầy đủ vào audit.

### 13.3. Log injection và dữ liệu điều khiển

Đầu vào có newline hoặc ký tự điều khiển có thể làm giả dòng log hoặc phá cấu trúc log nếu không được encode. Test dùng chuỗi chứa newline và ký tự điều khiển vô hại để xác minh:
- Log vẫn là event có cấu trúc.
- Dữ liệu được encode hoặc làm sạch theo formatter.
- Không tạo bản ghi giả.
- Secret vẫn được redacted.

### 13.4. Trace và metric

Trace attribute, metric label và error reporting cũng có thể làm lộ dữ liệu. Test cần xác minh:
- Không gắn token, email đầy đủ hoặc payload bí mật vào span.
- Metric label không dùng giá trị tự do gây cardinality cao hoặc lộ PII.
- Exception tracker không gửi request body nhạy cảm ngoài policy.
- Correlation ID không chứa dữ liệu cá nhân.

## 14. Retention, deletion và bản sao dữ liệu

Xóa một resource khỏi bảng chính chưa chắc đã xóa dữ liệu khỏi cache, search index, backup, export hoặc event store.

Yêu cầu cần xác định:
- Thời hạn lưu từng loại dữ liệu.
- Điều kiện bắt đầu retention.
- Quy trình xóa hoặc anonymize.
- Ngoại lệ legal hold hoặc lưu trữ bắt buộc.
- Thời gian đồng bộ xóa qua các hệ thống.
- Cách xử lý backup và bản sao.
- Bằng chứng hoàn tất deletion.

### 14.1. Test deletion end-to-end

Sau yêu cầu xóa hợp lệ:
- Resource chính được xóa hoặc đánh dấu theo policy.
- API không còn trả dữ liệu cho principal không có quyền.
- Cache và search index được cập nhật trong SLA.
- Export hoặc link download cũ bị vô hiệu hóa nếu yêu cầu.
- Event hoặc downstream store được xử lý theo policy.
- Audit giữ thông tin tối thiểu cần thiết mà không giữ payload bị xóa trái quy định.

Không mặc định backup phải xóa tức thời; kiểm tra đúng retention và quy trình restore/re-expire đã công bố.

### 14.2. Test retention bằng clock kiểm soát

Dùng fake clock hoặc dữ liệu có timestamp xác định để kiểm tra ranh giới retention. Tránh sleep cho tới khi dữ liệu hết hạn. Kiểm tra trước hạn, đúng hạn và sau hạn theo precision và semantics của hệ thống.

## 15. Validation đầu vào không đáng tin cậy

Validation kiểm tra dữ liệu có đúng schema, kiểu, miền giá trị và quy tắc nghiệp vụ hay không. Nhưng validation đơn thuần không thay thế encoding, parameterization hoặc authorization.

### 15.1. Các lớp kiểm tra

1. Parsing: payload có đọc được không?
2. Schema: field, kiểu và cấu trúc có hợp lệ không?
3. Syntactic validation: định dạng có đúng không?
4. Semantic validation: giá trị có ý nghĩa trong nghiệp vụ không?
5. Authorization: actor có được phép dùng hoặc thay đổi giá trị đó không?
6. Contextual handling: dữ liệu được encode/parameterize đúng khi dùng ở SQL, HTML, shell hoặc template không?

Ví dụ, chuỗi tên có thể hợp lệ theo schema nhưng vẫn phải được encode khi hiển thị trong HTML. Một customerId có format hợp lệ vẫn không có nghĩa người gọi được phép truy cập customer đó.

### 15.2. Allow-list và giới hạn

Khi có thể, xác định tập giá trị được phép:
- Enum và trạng thái.
- Sort field.
- File extension và media type.
- Locale hoặc timezone.
- Operation name.
- Kích thước và độ dài.
- Số phần tử trong array.

Test cần có giá trị hợp lệ, không hợp lệ, sát biên, null, thiếu và giá trị có kiểu sai.

### 15.3. Validation phía server

Client-side validation hỗ trợ trải nghiệm nhưng có thể bị bỏ qua. Mọi quy tắc bảo mật và nghiệp vụ cần được xác minh ở server. Test nên gửi request trực tiếp với payload không qua UI.

## 16. Canonicalization, encoding và Unicode

Cùng một dữ liệu có thể có nhiều biểu diễn. Nếu validation và xử lý dùng các biểu diễn khác nhau, hệ thống có thể bỏ lọt kiểm tra.

Các trường hợp cần cân nhắc:
- Unicode dạng composed và decomposed.
- Ký tự full-width và half-width.
- URL percent-encoding.
- Double encoding.
- Khoảng trắng và ký tự điều khiển.
- Unicode normalization.
- Case folding theo locale.
- Dấu phân cách đường dẫn trên các hệ điều hành.

### 16.1. Validate sau canonicalization phù hợp

Nếu contract chuẩn hóa dữ liệu trước khi so sánh, test cần kiểm tra cả dạng chuẩn và dạng tương đương. Tránh normalize theo cách làm thay đổi ý nghĩa nghiệp vụ hoặc biến hai định danh khác nhau thành một.

### 16.2. Encode theo ngữ cảnh sử dụng

Một chuỗi được lưu an toàn vẫn có thể gây lỗi khi đưa vào ngữ cảnh khác:
- HTML text.
- HTML attribute.
- JavaScript string.
- URL component.
- SQL value.
- Shell argument.
- Log field.

Không có một hàm escape dùng đúng cho mọi ngữ cảnh. Test cần xác minh encoding tại sink phù hợp, không chỉ kiểm tra input có bị loại bỏ hay không.

## 17. Kiểm thử injection

Injection xảy ra khi dữ liệu được hiểu như một phần của câu lệnh hoặc ngôn ngữ thay vì dữ liệu thuần. Mục tiêu test là chứng minh đầu vào không thay đổi cấu trúc hoặc quyền thực thi ngoài dự kiến.

### 17.1. SQL injection

Kiểm tra các field tìm kiếm, filter, sort hoặc login với chuỗi có dấu nháy và cú pháp đặc biệt vô hại.

Expected:
- Input được xử lý như dữ liệu hoặc bị từ chối theo contract.
- Không bỏ qua authentication.
- Không trả dữ liệu ngoài filter.
- Không thay đổi schema hoặc dữ liệu ngoài dự kiến.
- Không lộ câu SQL hoặc thông tin database.

Dùng parameterized query cho giá trị. Identifier động như tên cột cần allow-list riêng.

### 17.2. NoSQL và query operator injection

Với API nhận JSON, kiểm tra trường đáng lẽ là string nhưng nhận object/array hoặc operator-shaped value. Expected là schema validation từ chối hoặc chuyển đổi an toàn, không làm thay đổi điều kiện truy vấn.

### 17.3. Command injection

Nếu chức năng gọi chương trình ngoài, đầu vào phải được truyền qua API an toàn, không ghép thành command string. Test dùng ký tự shell đặc biệt trong môi trường cô lập và xác minh:
- Chỉ tác vụ dự kiến được gọi.
- Không phát sinh process hoặc file ngoài dự kiến.
- Argument được truyền đúng ranh giới.
- Lỗi không làm lộ command line hoặc secret.

Không chạy thử nghiệm này trên máy production hoặc môi trường có quyền rộng.

### 17.4. Cross-site scripting (XSS)

Với dữ liệu người dùng được hiển thị trên browser, test kiểm tra context-specific output encoding. Bao gồm:
- HTML text.
- Attribute.
- JavaScript context.
- URL.
- Rich text được cho phép.

Expected là dữ liệu hiển thị như nội dung, không thực thi script. Nếu sản phẩm hỗ trợ HTML rich text, test kiểm tra sanitizer và allow-list element/attribute đã công bố.

### 17.5. Template injection

Nếu người dùng có thể nhập template hoặc biểu thức, xác minh chỉ các biến và phép toán được cho phép được đánh giá. Nội dung không được truy cập file, environment hoặc object ngoài sandbox. Nếu template chỉ là văn bản, chuỗi giống cú pháp template phải hiển thị nguyên dạng.

### 17.6. Header và log injection

Kiểm tra CR/LF và ký tự điều khiển trong tên, header hoặc log field. Expected là parser từ chối hoặc encode dữ liệu; không tạo header tùy ý, response split hay dòng log giả.

### 17.7. Path traversal

Với chức năng tải/xuất tệp, kiểm tra đường dẫn tương đối, separator khác nhau, encoded separator, dot segment và tên tệp bất thường. Expected:
- Chỉ truy cập vùng storage được phép.
- Đường dẫn sau canonicalization vẫn nằm trong root đã cấu hình.
- Không đọc file hệ thống hoặc file của tenant khác.
- Error response không tiết lộ absolute path.

Dùng fixture file giả trong thư mục test riêng.

### 17.8. Server-side request forgery (SSRF)

Nếu API nhận URL để import, preview hoặc webhook callback, test phải xác minh destination theo allow-list và policy mạng. Dùng mock server trong mạng test để kiểm tra:
- Scheme và host không được phép.
- Redirect sang destination bị cấm.
- DNS resolution thay đổi theo thời gian nếu threat model yêu cầu.
- Port hoặc protocol không được hỗ trợ.
- Timeout và response size limit.
- Không truy cập metadata service hoặc mạng nội bộ thật.

Chỉ dùng endpoint giả lập được kiểm soát; không dò quét mạng thật.

### 17.9. XML external entity và parser

Nếu nhận XML, kiểm tra parser có tắt external entity và không đọc tài nguyên ngoài dự kiến. Dùng fixture an toàn để xác minh parser từ chối hoặc xử lý entity theo cấu hình. Kiểm tra giới hạn kích thước, độ sâu và expansion để tránh tiêu thụ tài nguyên bất thường.

### 17.10. Deserialization không an toàn

Với payload serialized, test chỉ chấp nhận schema và type đã cho phép. Không khởi tạo type tùy ý từ dữ liệu client. Kiểm tra type lạ, field dư, cấu trúc lồng quá sâu và payload vượt giới hạn; xác minh không tạo object hoặc side effect ngoài contract.

## 18. Kiểm thử upload và download tệp

File upload tạo ra nhiều ranh giới: tên, extension, MIME type, nội dung thật, kích thước, archive và quyền truy cập.

### 18.1. Loại và nội dung tệp

Test:
- Extension được phép.
- Extension không được phép.
- MIME type khai báo không khớp nội dung.
- File rỗng.
- File hỏng.
- Tên có Unicode hoặc separator.
- File có nội dung vượt giới hạn.
- Tệp có định dạng giả mạo.

Không chỉ tin Content-Type do client gửi. Server cần kiểm tra theo chính sách và xử lý nội dung an toàn.

### 18.2. Kích thước và archive

Kiểm tra:
- Ngay dưới giới hạn.
- Đúng giới hạn.
- Vượt giới hạn một đơn vị.
- Archive có nhiều entry.
- Tổng dung lượng giải nén vượt giới hạn.
- Đường dẫn entry chứa traversal.
- Độ sâu thư mục lớn.
- Số lượng entry vượt giới hạn.

Dùng archive nhỏ được tạo riêng cho test, không dùng payload gây cạn tài nguyên trên môi trường dùng chung.

### 18.3. Quyền truy cập file

Kiểm tra:
- Người upload có được xem file không.
- User khác cùng tenant có được phép không.
- Tenant khác bị từ chối.
- Link download có thời hạn và scope đúng.
- File đã xóa hoặc quyền đã thu hồi không còn truy cập được.
- Export không chứa file ngoài phạm vi.
- Cache và CDN không chia sẻ nội dung riêng tư.

### 18.4. Storage và tên file

Server nên tạo storage key an toàn thay vì dùng nguyên tên do client cung cấp làm đường dẫn. Test xác minh tên hiển thị được xử lý riêng với storage path, không ghi đè file khác và không thoát khỏi vùng lưu trữ.

## 19. Web security: CSRF, CORS và cache

Các cơ chế browser cần test theo cách client xác thực và kiến trúc triển khai.

### 19.1. CSRF

Nếu browser tự gửi cookie xác thực, test các request thay đổi trạng thái từ origin không tin cậy:
- Thiếu CSRF token.
- Token sai hoặc hết hạn.
- Origin không được phép.
- Request method/content type không phù hợp.
- Token hợp lệ và origin hợp lệ.

Expected là request trái policy không tạo side effect. SameSite cookie hỗ trợ giảm rủi ro nhưng không thay thế mọi biện pháp CSRF khi flow yêu cầu token hoặc origin validation.

### 19.2. CORS

CORS kiểm soát browser có cho JavaScript từ origin khác đọc response hay không; nó không thay thế authorization.

Test:
- Origin được phép.
- Origin không được phép.
- Preflight method/header hợp lệ.
- Credentialed request.
- Wildcard kết hợp credentials.
- Vary: Origin khi cần cache đúng.

Không kết luận API an toàn chỉ vì browser chặn đọc response. Client ngoài browser vẫn có thể gọi API; server phải kiểm tra quyền độc lập.

### 19.3. Cache và dữ liệu riêng tư

Kiểm tra Cache-Control và cache key với response chứa dữ liệu nhạy cảm. Cùng URL được gọi bởi hai principal không được trả nhầm dữ liệu của người trước. Test cả application cache, reverse proxy và CDN trong môi trường phù hợp.

## 20. Rate limiting và kiểm soát lạm dụng

Một số yêu cầu phi chức năng giới hạn tần suất, số lần thử hoặc kích thước request.

Test cần xác định scope của quota:
- Theo IP.
- Theo user.
- Theo API key.
- Theo tenant.
- Theo endpoint hoặc operation.

Kiểm tra:
- Dưới giới hạn.
- Đúng ngưỡng.
- Vượt ngưỡng.
- Cửa sổ quota reset.
- Hai client có scope khác nhau.
- Retry và concurrency.
- Request bị rate limit không tạo business side effect.
- Error response và Retry-After theo contract.

Với đăng nhập, reset password hoặc OTP, cần kiểm tra giới hạn thử, thời gian khóa và khả năng tránh khóa nhầm người dùng khác. Dùng tài khoản giả lập và môi trường test.

## 21. Chọn dữ liệu test bảo mật

Fixture bảo mật phải giúp phân biệt allow và deny. Một tập dữ liệu chỉ có một user hoặc một tenant không thể kiểm tra isolation.

### 21.1. Bộ danh tính tối thiểu

Có thể chuẩn bị:
- Anonymous.
- User A và User B cùng tenant.
- User C ở tenant khác.
- Read-only user.
- Support agent.
- Tenant admin.
- Platform admin.
- Service account với scope giới hạn.
- User đã bị khóa hoặc thu hồi quyền.

Không phải hệ thống nào cũng có đủ role này. Chọn principal theo mô hình thực tế.

### 21.2. Bộ resource tối thiểu

Chuẩn bị:
- Resource do A sở hữu.
- Resource do B sở hữu.
- Resource của tenant khác.
- Resource public và private.
- Resource ở các trạng thái khác nhau.
- Resource chứa field nhạy cảm.
- Resource đã xóa hoặc hết hạn.
- File và export gắn với resource.

### 21.3. Đầu vào cần có

| Lớp | Ví dụ dữ liệu |
|---|---|
| Hợp lệ | Giá trị trong schema và business range |
| Biên | Min, max, ngay dưới, ngay trên |
| Thiếu | Field bắt buộc không có |
| Null/empty | Null, chuỗi rỗng, array rỗng |
| Sai kiểu | String thay number, object thay string |
| Quá dài | Vượt max length |
| Unicode | Dấu, emoji, ký tự tổ hợp |
| Điều khiển | Newline, tab, separator |
| Cú pháp đặc biệt | Quote, wildcard, delimiter |
| Cấu trúc sâu | Object/array lồng nhiều cấp |
| Payload lớn | Body hoặc file vượt giới hạn |
| Định danh giả | Resource ID của user/tenant khác |

Dùng synthetic data, không dùng secret hoặc thông tin cá nhân thật trong test fixture.

## 22. Thiết kế test case quyền và dữ liệu nhạy cảm

Mẫu test cần mô tả rõ principal, permission, resource, field và side effect.

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã test |
| Requirement/Policy ID | Quy tắc bảo mật |
| Principal | User, role, scope hoặc service identity |
| Authentication state | Token/session hợp lệ, hết hạn hoặc bị thu hồi |
| Action | Read, create, update, delete, export |
| Resource | ID, owner và tenant |
| Context | Trạng thái, approval, thời điểm |
| Sensitive fields | Field được phép, bị mask hoặc cấm |
| Request | Method, path, headers và body |
| Expected response | Status, error code và schema |
| Expected data state | Trạng thái trước/sau |
| Forbidden effects | Read/write/event/export bị cấm |
| Audit expectation | Có/không và field cần ghi |
| Evidence | Response, DB snapshot, audit và trace |

### 22.1. Ví dụ test BOLA

~~~gherkin
Scenario: User A không đọc được đơn hàng của User B
  Given User A đã đăng nhập hợp lệ
  And Order B thuộc User B trong cùng tenant
  When User A gọi GET /api/orders/{orderBId}
  Then API từ chối theo authorization contract
  And response không chứa dữ liệu của Order B
  And Order B không bị thay đổi
  And không có event hoặc notification thành công
  And audit ghi nhận truy cập bị từ chối nếu policy yêu cầu
~~~

### 22.2. Ví dụ test mass assignment

~~~gherkin
Scenario: Customer không thể tự nâng role qua request profile
  Given Customer A có role CUSTOMER
  When Customer A gửi PATCH profile với displayName hợp lệ và role ADMIN
  Then API từ chối hoặc bỏ qua field role theo contract
  And role của Customer A vẫn là CUSTOMER
  And không có quyền admin được cấp
  And audit ghi nhận thay đổi theo policy
~~~

### 22.3. Ví dụ test dữ liệu nhạy cảm

~~~gherkin
Scenario: Support agent chỉ xem email đã mask
  Given Support agent có quyền xem thông tin hỗ trợ giới hạn
  And Profile A có email đầy đủ trong database
  When Support agent đọc Profile A
  Then response chỉ chứa email đã mask theo policy
  And response không chứa email đầy đủ ở field khác
  And log không ghi email đầy đủ
~~~

## 23. Thiết kế test case đầu vào không đáng tin cậy

Test input cần ghi cả cách dữ liệu được sử dụng và expected security property.

| Test ID | Input / context | Expected |
|---|---|---|
| INP-01 | Thiếu field bắt buộc | Validation error, không side effect |
| INP-02 | Sai kiểu dữ liệu | Từ chối theo schema |
| INP-03 | Giá trị ngay ngoài range | Từ chối hoặc xử lý theo contract |
| INP-04 | Chuỗi có quote trong search | Được xử lý như data, không đổi query |
| INP-05 | Object thay cho scalar | Schema từ chối |
| INP-06 | Sort field ngoài allow-list | Error/default theo contract, không injection |
| INP-07 | Chuỗi Unicode tương đương | Canonicalization nhất quán |
| INP-08 | Path có dot segment | Không truy cập ngoài storage root |
| INP-09 | File MIME/type không khớp | Từ chối hoặc cách ly theo policy |
| INP-10 | URL tới mock destination bị cấm | Không tạo outbound request |
| INP-11 | XML có external entity | Không đọc tài nguyên ngoài |
| INP-12 | Input có newline vào log | Không tạo dòng log giả |
| INP-13 | Body quá lớn | Từ chối có kiểm soát, không cạn tài nguyên |
| INP-14 | Request vượt rate limit | Từ chối, không business side effect |

### 23.1. Kiểm tra tác dụng phụ khi input bị từ chối

Với mỗi input không hợp lệ, xác minh:
- Không tạo resource.
- Không cập nhật dữ liệu.
- Không giữ quota hoặc reservation ngoài policy.
- Không phát event thành công.
- Không gọi dependency ngoài nếu validation phải xảy ra trước.
- Không ghi raw secret hoặc payload nhạy cảm vào log.

Nếu API có audit cho request bị từ chối, audit record cần được kiểm tra riêng.

## 24. Expected result và test oracle bảo mật

Oracle bảo mật không chỉ là status code. Nó thường kết hợp nhiều nguồn bằng chứng.

### 24.1. Các lớp assertion

1. **Protocol:** status, headers, cookie và content type.
2. **Response data:** field được phép, field bị cấm, masking và error schema.
3. **Authorization decision:** actor, action, resource và context.
4. **Persistence:** dữ liệu không bị đọc/sửa/xóa trái phép.
5. **Side effects:** event, notification, job và external call.
6. **Audit/observability:** log, trace, audit và redaction.
7. **Resource limits:** thời gian, kích thước và quota theo yêu cầu.

### 24.2. Positive và negative test

Mỗi policy cần test cả hai chiều:
- Người được phép phải truy cập được.
- Người không được phép phải bị từ chối.
- Khi quyền bị thu hồi, truy cập phải dừng theo SLA.
- Khi resource chuyển trạng thái, quyền có thể thay đổi theo policy.
- Khi field nhạy cảm bị hạn chế, field không xuất hiện ở mọi response path liên quan.

Chỉ có negative test có thể khiến chức năng bị khóa nhầm mà không bị phát hiện. Chỉ có positive test có thể bỏ qua lỗ hổng quyền.

### 24.3. Không dùng status đơn lẻ làm oracle

Một response 403 vẫn có thể chứa dữ liệu nhạy cảm. Một response 200 có thể trả field dư. Một response 400 có thể đã tạo side effect trước khi validation fail. Hãy kiểm tra body, state và side effects.

## 25. Kiểm thử quyền và dữ liệu trong các luồng bất đồng bộ

Authorization không dừng ở request ban đầu. Event, job và worker cần kiểm tra identity và scope phù hợp.

Test:
- User bị thu hồi quyền trước khi job chạy.
- Tenant bị vô hiệu hóa sau khi event được phát.
- Job được enqueue bởi user A nhưng worker chạy bằng service account.
- Event bị phát lại.
- Payload event chứa resource ID tenant khác.
- Export job tạo file sau khi quyền đã thay đổi.

Contract cần xác định quyền được kiểm tra tại thời điểm enqueue, thời điểm thực thi hay cả hai. Với dữ liệu nhạy cảm, quyền có thể cần kiểm tra lại ngay trước khi tạo artifact hoặc trả kết quả.

## 26. Kiểm thử export, search và cache

Các đường dẫn phụ thường bỏ sót policy.

### 26.1. Export

Kiểm tra:
- Export chỉ chứa resource trong scope.
- Field nhạy cảm được mask hoặc loại bỏ.
- File chỉ tải được bởi principal được phép.
- Link có thời hạn và scope đúng.
- Job export không chạy tiếp sau khi bị hủy nếu contract yêu cầu.
- Dữ liệu trong file phù hợp với snapshot/consistency policy.

### 26.2. Search và autocomplete

Kiểm tra kết quả gợi ý không tiết lộ resource ngoài quyền. Search count, facet và highlight cũng cần scope. Không chỉ kiểm tra danh sách kết quả chính.

### 26.3. Cache

Kiểm tra cache key có bao gồm các context ảnh hưởng response như tenant, role hoặc locale khi cần. Một response riêng tư không được dùng lại cho principal khác. Kiểm tra invalidation sau thay đổi quyền và xóa dữ liệu.

## 27. Kiểm thử bảo mật trong CI và môi trường

Một số test có thể chạy tự động ở unit, component, integration hoặc end-to-end.

| Cấp độ | Phù hợp kiểm tra |
|---|---|
| Unit | Policy function, validation, masking, encoder |
| Component | Controller/service với principal và resource fixture |
| Integration | Database scope, cache, event, file storage |
| API contract | Status, schema, error code và field exposure |
| End-to-end | Luồng user, role, browser và export |
| Security test environment | SSRF mock, file parser, rate limit và dependency fault |

### 27.1. Quản lý test secret

- Dùng secret riêng cho môi trường test.
- Không commit credential thật vào repository.
- Không in secret trong output hoặc log.
- Có thể rotate và revoke sau test.
- Giới hạn quyền của service account test.
- Không dùng token production trong pipeline.

### 27.2. Không kiểm thử xâm nhập trên production ngoài phê duyệt

Test bảo mật cần chạy trong môi trường được phép và có dữ liệu kiểm soát. Những phép thử có thể tạo tải, thay đổi dữ liệu, gọi URL ngoài hoặc khóa tài khoản cần được giới hạn và điều phối phù hợp.

### 27.3. Theo dõi regression

Khi thêm endpoint hoặc field mới:
- Cập nhật authorization matrix.
- Bổ sung test allow/deny.
- Cập nhật data classification.
- Kiểm tra log và response projection.
- Kiểm tra input validation và output encoding.
- Xác minh các consumer và export path liên quan.

## 28. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ ẩn nút trên UI | API vẫn gọi được trực tiếp | Kiểm tra authorization ở server |
| Chỉ test role, không test owner | User cùng role đọc dữ liệu nhau | Test object-level authorization |
| Tin ID khó đoán là bảo vệ | ID vẫn có thể bị lộ hoặc đoán | Kiểm tra quyền trên từng resource |
| Chỉ kiểm tra status 403 | Body có thể vẫn lộ dữ liệu | Assert body, state và side effects |
| Không test tenant scope ở count/export | Rò rỉ qua metadata hoặc file | Kiểm tra mọi đường truy cập |
| Chỉ mask ở giao diện | API vẫn trả dữ liệu đầy đủ | Mask/filter ở server theo policy |
| Bind request vào entity trực tiếp | Mass assignment | DTO allow-list và field-level policy |
| Tin validation phía client | Request trực tiếp bỏ qua được | Validate ở server |
| Dùng một kiểu escape cho mọi output | XSS hoặc injection theo context | Encoding đúng sink |
| Chỉ kiểm tra extension file | MIME/content giả mạo | Kiểm tra nội dung và storage policy |
| Cho URL bất kỳ vào import | SSRF | Allow-list destination và network policy |
| Log toàn bộ request để debug | Rò rỉ secret và PII | Redaction và field allow-list |
| Không kiểm tra cache giữa tenant | Dữ liệu user khác bị trả lại | Cache key và invalidation theo scope |
| Chỉ test lúc cấp quyền | Quyền thu hồi vẫn có thể còn hiệu lực | Test revoke, expiry và propagation |
| Mock mọi dependency | Không chứng minh side effect thật | Dùng sandbox hoặc integration evidence |
| Dùng dữ liệu thật trong fixture | Lộ dữ liệu cá nhân | Synthetic hoặc dữ liệu được phê duyệt |

## 29. Mẫu báo cáo kiểm thử quyền và dữ liệu nhạy cảm

~~~text
Test Case: SEC-ORD-012
Requirement: REQ-TENANT-ISOLATION-03
API: GET /api/orders/ORD-B-100
Principal: USER-A-01
Tenant: TENANT-A
Resource owner: USER-B-01
Resource tenant: TENANT-B

Preconditions:
  token: valid test token
  order: exists in tenant B
  user A: no cross-tenant permission

Request:
  GET /api/orders/ORD-B-100

Expected:
  status: deny according to contract
  response: no order fields or sensitive metadata
  database: unchanged
  event: none
  notification: none
  audit: denied access recorded if required

Actual:
  status: <observed>
  response fields: <observed>
  database state: <observed>
  event query: <observed>
  audit reference: <observed>

Evidence:
  request ID: <test-generated-id>
  trace ID: <test-generated-id>
  fixture ID: FIX-SEC-ORD-02

Result: PASS / FAIL / BLOCKED
~~~

Không đưa token, email đầy đủ hoặc dữ liệu cá nhân thật vào báo cáo. Giá trị placeholder phải được thay bằng bằng chứng từ test run.

## 30. Checklist review

**Yêu cầu và ranh giới tin cậy**
- Actor, action, resource và context đã được xác định?
- Các nguồn đầu vào và trust boundary đã được liệt kê?
- Data classification và owner đã rõ?
- Có xác định đường đi qua API, job, event, export và cache?

**Authentication và authorization**
- Có test anonymous, credential sai, hết hạn và bị thu hồi?
- Có ma trận allow/deny cho từng role?
- Có test object ownership và tenant isolation?
- Có test field-level read/write?
- Có test privilege escalation và separation of duties?
- Quyền bị thu hồi được áp dụng theo SLA?
- Consumer và worker có scope phù hợp?

**Dữ liệu nhạy cảm**
- Response chỉ trả field cần thiết?
- Masking được thực hiện phía server?
- Token, password và secret không xuất hiện trong response/log/trace?
- Encryption in transit và at rest có bằng chứng?
- Retention, deletion, backup và export được kiểm tra?
- Audit đủ truy vết nhưng không ghi payload nhạy cảm?

**Đầu vào không đáng tin cậy**
- Validation phía server có kiểm tra schema, range và semantic rule?
- Null, missing, empty, Unicode và canonicalization được xem xét?
- Sort/filter identifier có allow-list?
- SQL/NoSQL/command/template injection được kiểm tra phù hợp?
- Output encoding theo đúng context?
- Upload, download, path và URL được giới hạn?
- XML/deserialization và payload lớn được kiểm soát?

**Expected result và bằng chứng**
- Test có cả allow và deny?
- Status có đi kèm body, data state và side effect assertions?
- Có kiểm tra count, search, export, cache và async job?
- Audit, trace và correlation ID có thể liên kết?
- Fixture dùng synthetic data và có thể tái lập?
- Test chạy trong môi trường được phép?
- Requirement ID, Policy ID, Test Case ID và evidence được liên kết?

## 31. Kết luận

Kiểm tra quyền, dữ liệu nhạy cảm và đầu vào không được tin cậy cần dựa trên các ranh giới cụ thể của hệ thống. Quyền phải được kiểm tra theo principal, action, resource và context; dữ liệu phải được kiểm soát ở response, storage, cache, event, export và log; đầu vào phải được xác thực, chuẩn hóa và xử lý an toàn theo ngữ cảnh sử dụng.

Một test case có giá trị cần xác minh cả hành vi được phép lẫn hành vi bị cấm. Hãy kiểm tra status và error structure cùng với field được trả về, trạng thái dữ liệu, side effect, audit và trace. Khi authorization matrix, data inventory, fixture và bằng chứng được liên kết với Requirement ID và Policy ID, nhóm có thể phát hiện lỗi truy cập trái phép, rò rỉ dữ liệu và xử lý đầu vào không an toàn bằng kết quả có thể tái lập và truy vết.
