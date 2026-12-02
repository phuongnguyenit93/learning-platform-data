# Access revoke: Thu hồi quyền truy cập dữ liệu theo mục đích, nhãn và vòng đời

> **Chương:** Access control  
> **Chủ đề:** Access revoke  
> **Phạm vi học tập:** Trong mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION, thu hồi quyền truy cập phải đi cùng kiểm kê dữ liệu, phân loại nhạy cảm, giới hạn thu thập và chia sẻ, masking, retention, xóa và bảo vệ các bản sao trong log, backup, file export và môi trường kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **access revoke** và phân biệt **thu hồi grant, role, quan hệ nghiệp vụ, session, token, API key, quyền tải file**, với **xóa dữ liệu, ngừng xử lý cho một mục đích hoặc hết retention**.
2. Xác định **ai bị thu hồi quyền gì, đối với tài sản nào, từ thời điểm nào, qua những đường truy cập nào**; tránh dùng một cờ disabled chung cho mọi tình huống.
3. Kết hợp **RBAC, ABAC, ReBAC**, phân loại dữ liệu và purpose/recipient để quyết định quyền hiệu lực, bao gồm quyền theo nhiệm vụ, tenant và thời gian.
4. Thiết kế **PDP/PEP**, nguồn sự thật cho grant, versioning, cache invalidation và cơ chế reauthorization nhằm ngăn quyền cũ được dùng lại.
5. Phân tích giới hạn của **JWT tự chứa, refresh token, cookie session, API key, signed URL, OAuth token**, cũng như khả năng thu hồi đối với file/đường tải đã phát hành.
6. Thực hiện revoke nhất quán trên **API, database, hàng đợi, job bất đồng bộ, event, stream, search, object storage, BI, provider bên ngoài và thiết bị offline**.
7. Thiết kế **truy vết/audit tối thiểu, xử lý sự cố, quyền khẩn cấp có kiểm soát, SLA hiệu lực thu hồi và xác minh theo từng đường truy cập**.
8. Áp dụng pseudo policy-as-code, SQL, Java/Spring Security minh họa, bộ kiểm thử và tình huống thực hành trong hệ thống xử lý dữ liệu nhạy cảm.

## 1. Access revoke là gì?

**Access revoke** là hành động **chấm dứt hoặc thu hẹp khả năng một chủ thể thực hiện một thao tác trên tài nguyên** khi quyền, điều kiện hoặc mục đích không còn hợp lệ. Chủ thể có thể là **người dùng, nhóm, service account, ứng dụng, nhà cung cấp hoặc bên nhận dữ liệu**. Tài nguyên có thể là **bản ghi, field, API, file, thư mục, bucket object, báo cáo, dataset, tài liệu, khóa truy cập hoặc một workflow**.

Ví dụ:

- Nhân viên chăm sóc khách hàng không còn được phân công case: thu hồi quyền đọc hồ sơ case và các trường liên quan.
- Đối tác giao hàng đã hoàn tất chuyến: ngừng quyền tra cứu raw địa chỉ và số liên hệ của chuyến đó.
- Nhân viên nghỉ việc: vô hiệu hóa các phiên tương ứng và quyền nghiệp vụ còn hiệu lực theo quy trình.
- Một API key bị lộ: vô hiệu hóa key và ngăn cấp các phiên hoặc yêu cầu mới dựa vào key cũ.
- Một file xuất chỉ dành cho nhóm đã duyệt: thu hồi quyền tải qua ứng dụng hoặc đường phân phối được kiểm soát.
- Một quyền **break-glass** hết hiệu lực: quay về scope thông thường và review các truy cập đã thực hiện.

**Revoke phải được hiểu tại điểm thực thi**, không chỉ là sửa một dòng trong bảng user_role. Nếu quyền cũ vẫn được cache, token còn được chấp nhận, worker đang chạy hoặc object đã công khai, kết quả thực tế có thể chưa đáp ứng mong đợi.

### 1.1. Từ quyền cấu hình đến quyền hiệu lực

Một actor có thể được quyền nhờ nhiều nguồn:

~~~text
Direct grant
  + Role membership
  + Group/team membership
  + Active case assignment
  + Tenant relationship
  + Delegated permission
  + Temporary elevated access
  + Service-to-service credential
  + Document/file sharing grant
  + Conditions: purpose, label, time, device, workflow state
       -> Effective permissions at enforcement points
~~~

**Thu hồi một nguồn cấp quyền** không luôn đồng nghĩa hết quyền hiệu lực. Nếu user mất quyền trực tiếp nhưng vẫn thuộc nhóm có quyền tương đương, một đường truy cập có thể tiếp tục hợp lệ. Vì vậy cần đánh giá **toàn bộ các đường dẫn quyền (entitlement paths)** chứ không chỉ một bảng.

## 2. Revoke khác xóa, sửa, giữ và thu hồi mục đích như thế nào?

| Hoạt động | Tác động chính | Điều chưa tự giải quyết |
| --- | --- | --- |
| **Revoke permission** | Chặn thao tác mới của một actor/scope | Dữ liệu nguồn và bản sao vẫn có thể tồn tại |
| **Disable account** | Ngăn danh tính đăng nhập hoặc thực hiện thao tác tùy hệ thống | Token, key, phiên, ứng dụng khác có thể còn |
| **Terminate session** | Kết thúc một hoặc nhiều phiên | File đã tải, credential khác chưa bị ảnh hưởng |
| **Revoke token** | Không còn chấp nhận token theo cơ chế triển khai | Token tại resource server offline có thể chưa bị kiểm tra |
| **Revoke file share** | Chặn truy cập mới qua kênh chia sẻ được quản lý | Bản file đã tải/copy không tự biến mất |
| **Restrict processing** | Giới hạn dùng dữ liệu cho mục đích hoặc thao tác cụ thể | Có thể vẫn cần giữ theo retention |
| **Rectify inaccurate data** | Sửa thông tin sai, giữ tính chính xác | Quyền truy cập của actor không tự đổi |
| **Delete data** | Xử lý loại dữ liệu khỏi phạm vi/kho được xác định | Không tự vô hiệu hóa mọi credential/quyền |
| **Retention expiry** | Đến mốc disposition theo lịch | Phải xét exceptions và bản sao |
| **Preservation hold** | Giữ đúng dữ liệu có nghĩa vụ bảo toàn | Không tự trao quyền dùng/chia sẻ dữ liệu |

**Một tài liệu phải được lưu vì nghĩa vụ đã xác minh vẫn có thể bị thu hồi quyền xem của nhân viên vận hành.** Ngược lại, dữ liệu bị xóa khỏi một kho không tự ngăn actor dùng credential còn hiệu lực để lấy dữ liệu khác.

### 2.1. Quyền không thể thu hồi các dữ liệu đã biết

Revoke **không thể làm người đã nhìn thấy thông tin quên nội dung**, không tự thu hồi ảnh chụp màn hình, dữ liệu đã sao chép vào clipboard hoặc CSV đã tải. Cần tách hai loại kết quả:

- **Control of future access:** ngăn truy cập hoặc phát hành mới qua những điểm hệ thống kiểm soát.
- **Control of existing copies:** xử lý theo retention, hợp đồng, quản trị thiết bị, thông báo cho recipient và khả năng xóa/thay đổi bản sao thực tế.

Không tuyên bố “revoke thành công nghĩa là mọi bản sao đã xóa”.

## 3. Xác định chính xác đối tượng và scope của revoke

Một lệnh **revoke(userId)** thường quá mơ hồ. Nên mô tả:

| Chiều | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Actor | Ai bị ảnh hưởng? | userRef, serviceRef, partnerRef |
| Action | Thu hồi thao tác nào? | read_raw, export, download, share_external |
| Resource | Tài sản/bản ghi nào? | Case A, file version 3, tenant X |
| Field/precision | Mọi field hay chỉ raw data? | Chặn phone raw, vẫn được xem status |
| Purpose | Mục đích nào hết hiệu lực? | active_delivery |
| Relationship | Assignment/delegation nào kết thúc? | courier–shipment |
| Validity | Bắt đầu hiệu lực từ lúc nào? | thời điểm case được đóng |
| Grant path | Quyền có qua role, group hay grant khác không? | group Support, direct document share |
| Credentials | Phiên/token/key nào có thể còn sử dụng? | access token, download URL |
| Propagation | Những PEP/consumer nào cần áp quyết định? | API, worker, object store |
| Risk | Dữ liệu và tác hại ở mức nào? | nhãn Restricted, file nhận dạng |
| Evidence | Xác minh gì và giới hạn ra sao? | decisionRef, status per target |

### 3.1. Thu hồi một action không nhất thiết thu hồi toàn bộ profile

Một nhân viên có thể không còn **read_raw_phone**, nhưng vẫn được **read_order_status** cho case khác. Xóa cả tài khoản khi chỉ cần thu hồi một assignment có thể làm gián đoạn công việc hợp lệ; ngược lại, thu hồi đúng một field nhưng bỏ quên quyền **export_all** có thể không giải quyết rủi ro.

### 3.2. Scope phải lấy từ nguồn tin cậy

Không tin input kiểu **tenantId, role=ADMIN, revokeApproved=true, owner=true** do client tự khai. Server phải xác minh:

- actor khởi tạo lệnh có thẩm quyền;
- target thực sự thuộc tenant/resource được phép quản lý;
- quyền hiện tại tồn tại từ nguồn nào;
- lệnh có xóa nhầm grant của người hoặc trường hợp khác không;
- có yêu cầu bảo toàn hoặc tình huống khẩn cấp cần xử lý riêng không.

## 4. Tại sao thu hồi quyền thuộc data minimization?

**Data minimization** không chỉ hạn chế số trường được thu mà còn giới hạn **số người, thời điểm và mục đích được tiếp cận dữ liệu**. Một field nhạy cảm vẫn tồn tại hợp lệ trong kho nguồn nhưng không phải mọi vai trò đều cần đọc suốt vòng đời.

Ví dụ:

1. Khi giao hàng, shipper được giao cần vị trí giao phù hợp.
2. Khi giao xong, quyền xem raw địa chỉ của shipper hết hiệu lực.
3. Hồ sơ chứng từ có thể được giữ riêng nếu có căn cứ retention.
4. Analytics chỉ cần số liệu vùng, không được giữ quyền truy cập raw contact.
5. Nếu mở lại vụ việc, phải phát sinh **quyền mới theo đúng case**, không tự phục hồi mọi quyền cũ.

**Thu hồi kịp thời** giúp giảm tổng số cơ hội dữ liệu bị sử dụng ngoài nhu cầu, dù storage vẫn lưu bản cần thiết.

### 4.1. Phân loại dữ liệu thay đổi mức kiểm soát

| Nhóm dữ liệu/luồng | Ví dụ kiểm soát revoke |
| --- | --- |
| Public đúng nghĩa đã đánh giá | Chủ yếu điều khiển tài sản/chức năng còn chịu giới hạn khác |
| Internal | Revoke role/group khi đổi nhiệm vụ |
| Confidential contact | Revoke theo assignment, purpose, recipient và thời gian |
| Restricted identity/health document | Thu hồi quyền raw, phiên, đường tải và viewer; kiểm chứng sâu |
| Credentials/secrets | Vô hiệu hóa/rotate và ngăn sử dụng trên mọi đường liên quan |
| File phi cấu trúc | Thu hồi object/share/download; bảo vệ bản raw và metadata |
| Dữ liệu chưa phân loại | Không mặc định Public hoặc cho truy cập rộng |

Taxonomy và chính sách cụ thể do tổ chức xác định; **classification không thay thế need-to-know, purpose và relationship**.

## 5. Mô hình quyền: RBAC, ABAC và ReBAC

### 5.1. RBAC — Role-based access control

RBAC gắn permission với role. Khi nhân viên rời nhóm, có thể thu hồi role tương ứng. Nhưng actor có thể có cùng permission từ role khác, group cha hoặc một grant trực tiếp.

**Lỗi thường gặp:** xóa membership ở UI nhưng ứng dụng vẫn dùng cache role không hết hạn hoặc resource server không kiểm tra lại effective permission.

### 5.2. ABAC — Attribute-based access control

ABAC xét thuộc tính actor, resource, môi trường và hoạt động: **tenant, nhãn, purpose, workflow_state, time, trusted_device**.

Ví dụ rule tham khảo:

~~~text
ALLOW read_sensitive_contact
IF actor.authenticated
AND actor.active
AND actor.tenant == resource.tenant
AND actor.purpose == active_delivery
AND resource.shipment_state == IN_PROGRESS
AND actor.assigned_shipment == resource.shipment_ref
AND label/field policy permits raw access
~~~

Khi shipment chuyển **COMPLETED**, điều kiện mất hiệu lực nên quyền truy cập mới bị từ chối, kể cả khi role Courier chưa đổi.

### 5.3. ReBAC — Relationship-based access control

ReBAC thể hiện quan hệ **user assigned_to case**, **partner handles shipment**, **delegate can_read document**. Thu hồi một cạnh quan hệ có thể thu hẹp đúng scope hơn thu hồi cả role.

### 5.4. Kết hợp ba cách

| Nguồn điều kiện | Trả lời | Điều có thể phải revoke |
| --- | --- | --- |
| RBAC | Vai trò được phép thực hiện loại action nào? | role/group membership |
| ABAC | Ngữ cảnh và điều kiện hiện còn đúng không? | validity, purpose, state, policy attribute |
| ReBAC | Actor có quan hệ với record/case hiện tại không? | assignment, delegation, share edge |
| Field policy | Có quyền đọc loại field/độ chính xác nào? | raw_sensitive_access |
| Consent/processing policy | Mục đích sử dụng này còn được phép theo điều kiện áp dụng không? | purpose-specific entitlement |
| Session/token policy | Danh tính đã xác thực có còn hiệu lực không? | session, refresh token, API key |

Một thiết kế đáng tin tính **effective access** sau khi tất cả điều kiện còn hiệu lực được xem xét, không coi một vai trò rộng là quyền vĩnh viễn.

## 6. Sự kiện nào thường phải kích hoạt revoke?

- Nhân viên nghỉ việc, bị tạm ngừng hoặc chuyển bộ phận.
- Người dùng bị xóa khỏi nhóm có quyền.
- Case, chuyến giao, ticket hoặc dự án kết thúc.
- Tài liệu bị chia sẻ nhầm cho recipient.
- Một grant theo thời gian hết hạn.
- Credential bị lộ hoặc có dấu hiệu bị sử dụng bất thường.
- Tenant/subject relationship bị sửa do dữ liệu gắn nhầm.
- Nhãn dữ liệu được nâng mức hoặc policy đổi.
- Chuyển nhà cung cấp hoặc chấm dứt quan hệ đối tác.
- Người liên quan thay đổi lựa chọn xử lý dữ liệu trong phạm vi có hiệu lực.
- Phát hiện ứng dụng không còn cần raw field vì đã có projection/aggregate.
- Đóng quyền break-glass sau tình huống khẩn cấp.
- Thu hồi quyền download/export sau khi người nhận đã lấy bản cần thiết.
- Hệ thống xác định một phiên hoặc thiết bị không còn đáng tin.

### 6.1. Trigger không luôn là kết luận cuối cùng

Ví dụ “case status = CLOSED” có thể có quy trình review lại theo thẩm quyền, nhưng không nên mặc định mở lại raw access từ phiên cũ. Cần **workflow và grant mới có phạm vi** khi mục đích tiếp tục.

Với thay đổi lựa chọn cá nhân, hành động kỹ thuật phụ thuộc loại mục đích và cơ sở xử lý đã được xác minh; **không tự suy mọi quyền đều phụ thuộc cùng một cơ chế đồng ý**.

## 7. Vòng đời một quyền truy cập

Một grant có thể có các trạng thái:

~~~text
REQUESTED -> UNDER_REVIEW -> APPROVED -> ACTIVE
                                         |
                                         +-> EXPIRED
                                         +-> REVOKE_REQUESTED
                                               -> REVOKING
                                               -> REVOKED
                                               -> VERIFIED
REQUESTED -> DENIED
ACTIVE -> SUSPENDED -> REVIEW / REVOKED / ACTIVE_BY_NEW_APPROVAL
~~~

**REVOKED trong source-of-truth** khác **VERIFIED ở mọi điểm thực thi**. Một số PEP chưa nhận thông báo, session có thể còn tồn tại, token tự chứa có thể còn trong thời hạn hoặc job đã tạo file.

### 7.1. Bốn thời điểm cần ghi riêng

| Thời điểm | Ý nghĩa |
| --- | --- |
| requested_at | Có yêu cầu thu hồi |
| decided_at | Người/quy trình có thẩm quyền xác nhận |
| effective_at | Quyền phải được coi là không còn hợp lệ tại policy source |
| verified_at per target | Bằng chứng PEP/consumer đã ngăn truy cập ở scope cụ thể |

Đừng dùng **requested_at** làm bằng chứng mọi hệ thống đã ngừng phục vụ. Tương tự, **verified_at** của API không chứng minh đối tác đã xử lý file đã tải.

### 7.2. Phân biệt soft revoke, hard revoke và giảm scope

- **Suspend:** ngừng quyền tạm thời, chờ review, không tự mở lại.
- **Revoke grant:** loại quyền một cách có chủ đích.
- **Expire grant:** kết thúc theo điều kiện thời gian/workflow đã duyệt.
- **Reduce scope:** vẫn có một số action hoặc record được phép.
- **Disable credential:** vô hiệu hóa vật mang quyền, không nhất thiết xóa các grant nền.
- **Purge data:** là hành động xóa dữ liệu riêng, không thay thế revoke.

## 8. PDP/PEP: Chốt quyết định ở nơi truy cập thực sự xảy ra

Một kiến trúc thường phân tách:

- **PAP:** nơi quản trị chính sách, version và phê duyệt.
- **PDP:** quyết định ALLOW/DENY/REVIEW và nghĩa vụ áp dụng.
- **PIP:** nguồn thuộc tính về actor, role, relationship, nhãn, trạng thái, purpose, revocation version.
- **PEP:** điểm thực thi ở API, worker, DB adapter, download service, BI/query gateway.
- **Audit/reconciliation:** kiểm tra quyết định được thực thi và phản ánh đúng.

~~~mermaid
flowchart TD
    A[Actor hoặc service request] --> B[PEP xác thực và xác định action]
    B --> C[PDP tính effective permissions]
    D[Identity, role/group, relationship] --> C
    E[Label, purpose, resource state, policy version] --> C
    F[Revoke ledger/version] --> C
    C --> G{Decision}
    G -->|DENY| H[Không phát dữ liệu, audit metadata]
    G -->|REVIEW| I[Quy trình phê duyệt]
    G -->|ALLOW + obligations| J[PEP lọc row/field, masking, quota]
    J --> K[Đường truy cập API/DB/file/job]
    L[Revoke event] --> F
    L --> M[Invalidate caches, sessions, jobs]
    M --> B
~~~

### 8.1. PEP ở frontend là chưa đủ

Ẩn nút **Download**, che trường trên UI hoặc điều hướng ra màn hình login **không chặn client gọi trực tiếp API**. Enforcement phải ở server, database/query, worker hoặc điểm giao file tương ứng.

### 8.2. Policy evaluation có trạng thái không chắc chắn

Nếu PDP/PIP không thể xác minh assignment hoặc version mới nhất, không nên tự mở đường raw access. Tùy độ thiết yếu, hệ thống cần cơ chế **deny/review/fallback đã được duyệt**, có quan sát và xử lý sự cố. Không dùng một câu “fail-open cho hiệu năng” như mặc định với dữ liệu nhạy cảm.

## 9. Thu hồi vai trò, nhóm và quan hệ nghiệp vụ

### 9.1. Group membership và role thừa kế

Các nhóm có thể nested hoặc đồng bộ từ hệ thống identity. Sau khi người dùng bị xóa khỏi nhóm A, họ vẫn có thể thuộc nhóm B có cùng quyền. Vì vậy nên:

1. Gỡ đúng grant/edge theo quyết định.
2. Tính lại **effective permissions** qua mọi nguồn.
3. Vô hiệu hóa những cache phụ thuộc.
4. Kiểm tra trực tiếp các action mục tiêu thay vì chỉ đếm membership.
5. Review ứng dụng không có kết nối tự động với identity source.

### 9.2. Revoke theo assignment

Một edge **actor→case** nên gắn **tenant, action, thời điểm hiệu lực và purpose**. Khi case được chuyển cho người khác, worker phải kiểm tra actor còn quan hệ hợp lệ.

### 9.3. Delegation

Quyền do người khác ủy quyền có thể tồn tại sau khi quyền gốc bị thu hồi nếu hệ thống không ghi quan hệ phụ thuộc. Hãy định nghĩa:

- quyền ủy quyền có tự hết khi người cấp mất quyền không;
- thẩm quyền của người cấp;
- thời hạn và mức tối đa của quyền được ủy;
- cơ chế revoke cascade theo policy;
- ảnh hưởng tới các recipient đã nhận dữ liệu.

Không tự cho phép delegation vô hạn chỉ nhờ một actor có quyền đọc.

## 10. Thu hồi session và cookie

Một phiên đăng nhập có thể lưu ở **server-side session store** hoặc dưới dạng **signed/encrypted cookie**. Revoke cần phụ thuộc cách hệ thống xác thực request.

### 10.1. Server-side session

Có thể invalidate session tại session store. Nhưng cần kiểm tra:

- các phiên trên nhiều thiết bị;
- hệ thống phân tán có session replicas/cache;
- kết nối WebSocket hoặc long-lived subscriptions;
- ứng dụng phụ dùng SSO nhưng có session riêng;
- worker dùng token nhân danh người dùng.

Một lệnh **logout** trên một thiết bị không tự chứng minh các phiên khác đã kết thúc nếu workflow không yêu cầu.

### 10.2. Browser/session UX

Khi phiên hết hiệu lực, server nên chặn request và trả lỗi an toàn, không gửi raw data thêm. Frontend có thể xóa state nhạy cảm đang giữ để giảm hiển thị, nhưng **không xem thao tác clear local UI là bằng chứng bảo đảm không còn mọi bản sao**.

### 10.3. Kết nối dài

Với WebSocket, SSE hoặc streaming request, cần định nghĩa **reauthorization** tại thời điểm phù hợp hoặc khi nhận sự kiện revoke; không chỉ kiểm tra một lần khi handshake rồi để feed dữ liệu nhạy cảm vô hạn.

## 11. Token tự chứa, refresh token và OAuth

Một **JWT tự chứa** có thể được resource server chấp nhận sau khi chữ ký, issuer, audience và hạn dùng hợp lệ, **mà không tra trạng thái grant hiện tại**. Vì vậy thu hồi quyền tại database chưa chắc chặn token đã phát.

### 11.1. Các chiến lược và trade-off

| Cơ chế | Hỗ trợ revoke thế nào | Giới hạn |
| --- | --- | --- |
| **Access token có hạn ngắn** | Cửa sổ token cũ tồn tại ngắn hơn | Không revoke ngay token đã phát nếu resource server chỉ xác thực offline |
| **Token introspection** | Resource server hỏi trạng thái token tại authority | Độ trễ, availability, cache introspection |
| **Revocation/deny list theo token ID** | Từ chối token cụ thể còn hiệu lực | Cần store/propagation, TTL và bộ nhớ |
| **User/session permission version** | Chặn token/claim phiên bản cũ | Phải kiểm tra version ở PEP và đồng bộ |
| **Refresh token revocation** | Ngừng cấp access token mới qua refresh grant cũ | Access token hiện hành có thể còn hiệu lực |
| **Key rotation** | Giới hạn credential dựa khóa cũ trong scope tương ứng | Blast radius và khả năng phá các phiên hợp lệ |
| **Token exchange scope hẹp** | Cấp token đúng mục đích/resource | Không thay cơ chế revoke và policy runtime |

Không có một lựa chọn luôn tốt nhất. Một API nội bộ cần xử lý nhạy cảm ngay có thể yêu cầu kiểm tra trạng thái online; một tác vụ ít rủi ro có thể cân bằng độ trễ và TTL, nhưng phải ghi rõ **thời gian hiệu lực thu hồi kỳ vọng**.

### 11.2. JWT signature hợp lệ không chứng minh quyền hiện còn

Một token có claim **role=Support** chỉ là thông tin tại thời điểm cấp. Nếu user vừa mất assignment, **resource server phải kiểm tra permission/relationship còn hiệu lực** hoặc có cơ chế nhận version revoke đủ tin cậy. Không thay policy bằng mỗi việc token chưa hết hạn.

### 11.3. Tránh lộ token trong log

Không ghi **Authorization header, refresh token, signed URL có chữ ký, cookie/session ID** vào audit, trace, ticket hoặc metrics. Ghi tham chiếu/policy decision metadata tối thiểu đủ cho chẩn đoán.

## 12. API key, service account và machine identities

Service-to-service thường không có phiên người dùng trực tiếp. Khi revoke một đối tác, cần kiểm tra:

- API keys đang active và alias/phiên bản cũ;
- client credentials/grants và scope resource;
- service account role ở database, storage, queue, BI;
- secrets trong CI/CD và triển khai cũ;
- mTLS certificate hoặc identity khác nếu kiến trúc dùng;
- signed requests và credentials cho webhook;
- backup/rotation của keys;
- job đang chạy, queue pending, scheduled exports;
- khả năng đối tác sử dụng **credential khác** để đạt cùng quyền.

### 12.1. Revoke và rotate khác nhau

**Revoke** làm credential cũ không được chấp nhận; **rotate** cấp credential mới theo quy trình. Khi nghi lộ, thường phải đánh giá **cả việc chặn credential cũ và thay thế an toàn cho tác vụ hợp lệ**, không chỉ phát một khóa mới trong khi khóa cũ vẫn hoạt động.

### 12.2. Tránh tài khoản dùng chung

Một service key dùng cho nhiều partner sẽ khiến revoke một đối tác phải vô hiệu hóa tất cả. **Mỗi workload/partner có danh tính và scope riêng** giúp thu hồi chính xác hơn và giảm blast radius.

## 13. Object storage, signed URL và quyền tải file

Các file export, ảnh, PDF, ZIP và chứng từ có thể được phân phối qua **object storage** hoặc **signed URL**.

### 13.1. Quyền ở nơi phát hành và ở nơi tải

Một download flow phù hợp:

~~~mermaid
flowchart TD
    A[Người nhận yêu cầu tải file] --> B[Authenticate recipient]
    B --> C[Check actor + job + tenant + purpose]
    C --> D[Check revoke/version + expiry + field/label]
    D --> E{Access allowed?}
    E -->|Không| F[DENY, audit metadata]
    E -->|Có| G[Private object / controlled download]
    G --> H[Log decision + download status]
    I[Revoke file grant] --> J[Invalidate download grants]
    J --> D
~~~

**Object key khó đoán không thay authorization.** Nếu client có quyền tải object trực tiếp mà backend không kiểm soát ACL hoặc chữ ký, việc sửa bảng grants ở ứng dụng có thể không đủ.

### 13.2. Signed URL đã phát

Một signed URL dạng bearer có thể được chuyển tiếp và thường dùng được đến khi điều kiện xác thực chữ ký, hạn và policy của backend/storage còn thỏa. Để thu hồi sớm cần **cơ chế được storage hỗ trợ** như thay đổi điều kiện truy cập, xóa/di chuyển object, vô hiệu hóa khả năng phát hành, đổi key có cân nhắc phạm vi, hoặc chuyển sang **download proxy kiểm tra tại mỗi lần tải**.

Không hứa rằng **xóa hàng share_grant ở ứng dụng sẽ ngay lập tức làm mọi signed URL đã phát vô hiệu**, nếu đường object không hỏi lại ứng dụng.

### 13.3. Xóa object không phải luôn phù hợp

Nếu file gốc cần giữ theo retention/hold, không được xóa nó chỉ để revoke người tải. Có thể đổi **ACL, object access layer hoặc quyền phát bản**, giữ tài sản đúng nơi bảo vệ. Tách **revoke file access** khỏi **delete file**.

### 13.4. Bản tải đã rời hệ thống

Sau download, người nhận có thể giữ file, in, chụp ảnh hoặc tải lại vào hệ thống khác. Cần phân biệt **đã ngăn lượt tải mới** với **đã quản trị bản sao tại recipient**, và có quy trình thông báo/xóa theo điều kiện xử lý bên nhận nếu phù hợp.

## 14. Cache permissions, CDN và eventual consistency

Một ứng dụng có thể có nhiều cache:

| Lớp | Nội dung cache | Rủi ro sau revoke |
| --- | --- | --- |
| Identity cache | Role/group memberships | Còn role cũ |
| PDP decision cache | ALLOW cho actor/action/resource | Tiếp tục cấp quyền từ kết quả cũ |
| Relationship cache | Actor assigned_to case | Không nhận thay đổi assignment |
| Resource read cache | Giá trị record/field nhạy cảm | Dù bị deny mới, client có thể đọc từ cache |
| CDN/object cache | File hoặc response đã phân phối | Có thể tiếp tục phục vụ |
| Session cache | Authentication state, device | Phiên đã revoke vẫn có hiệu lực |
| Consumer/offline cache | Bản dữ liệu ở ứng dụng khác | Nguồn không thể vô hiệu hóa mọi bản sao ngay |
| Search/BI cache | Dataset hoặc kết quả query | Kết quả cũ có thể vẫn được xem |

### 14.1. Chiến lược kết hợp

- **Versioned permissions**: mỗi thay đổi có version tăng theo actor/tenant/grant.
- **Event invalidation**: truyền thay đổi tới các PEP và cache.
- **TTL giới hạn**: hạn chế cửa sổ stale nếu event bị mất.
- **Revalidation ở điểm nhạy cảm**: hành động read_raw, export, download, share_external cần tính mới cao hơn.
- **Graceful degradation có chính sách**: khi không xác minh được quyền, không mở raw access.
- **Target-level verification**: test cả endpoint qua load balancer, vùng/cluster và phiên còn tồn tại.

### 14.2. TTL không phải thời điểm revoke được bảo đảm

Nếu quyền vừa bị thu hồi nhưng PDP cache có TTL 5 phút, **có thể còn cửa sổ truy cập tới khi cache hết hoặc bị invalidate**, tùy cách triển khai. Công bố một **SLA thu hồi** phải dựa trên kiểm thử thực tế về propagation, cache và token, không lấy TTL nhỏ nhất làm cam kết.

### 14.3. Version phải có nguồn tin cậy và nhất quán

Nếu một cache nhận phiên bản mới nhưng một bản ghi grant cũ có version cao hơn do lỗi hoặc nguồn khác, version comparison đơn thuần chưa đủ. Định nghĩa **authoritative ordering** và cách xử lý conflict, duplicate, missing event.

## 15. Thu hồi quyền khi job bất đồng bộ đang chạy

Một export job hoặc batch processing có thể được chấp thuận ở thời điểm tạo, nhưng actor mất quyền trước khi job hoàn tất.

~~~text
T1: User được duyệt export case A
T2: Job được QUEUED
T3: User bị thu hồi assignment case A
T4: Worker bắt đầu tạo CSV
T5: File READY
T6: User tải file
~~~

Nếu worker chỉ tin ALLOW ở T1, file có thể được tạo và phát hành sau T3 dù nhu cầu đã mất.

### 15.1. Revalidation đa điểm

- **Khi nhận yêu cầu:** quyền actor, purpose, recipient, volume, nhãn.
- **Trước khi worker đọc dữ liệu:** kiểm tra assignment/grant version và contract.
- **Trong job dài:** xử lý cancellation/revoke event, kiểm soát actual data volume.
- **Trước publish READY:** quyền/phạm vi còn hợp lệ và đầu ra đúng schema.
- **Khi download:** quyền tải hiện hành theo job, actor và recipient.
- **Khi retry:** không dùng decision stale từ request đầu tiên như quyền bất biến.

### 15.2. Cửa sổ race và TOCTOU

**Time-of-check/time-of-use** xảy ra khi quyền thay đổi giữa kiểm tra và thao tác. Những hành động khó đảo ngược như **phát file, gửi webhook, stream dữ liệu** cần ranh giới kiểm tra phù hợp, version/precondition và cancellation. Không thể bảo đảm dừng mọi byte đã phát trước thời điểm revoke; phải ghi rõ phạm vi và giới hạn được kiểm chứng.

### 15.3. Dọn artifact sau revoke

Nếu job đã tạo file tạm, worker cần cleanup hoặc quarantine theo policy, không để orphan object có quyền truy cập cũ. Với một số artifact đang thuộc nghĩa vụ giữ, xử lý quyền riêng; không xóa mù quáng.

## 16. Revoke theo thời gian, JIT và quyền khẩn cấp

**Just-in-time access (JIT)** cấp quyền hẹp tại đúng thời điểm và có điều kiện hết hiệu lực. Nó giúp giảm nhu cầu thu hồi thủ công và hạn chế quyền tồn tại lâu ngoài nhiệm vụ.

Một grant JIT có thể gắn:

~~~yaml
grant_ref: GRANT-DEMO-041
actor_ref: USER-DEMO-018
action: read_sensitive_case_evidence
resource_scope_ref: CASE-DEMO-023
purpose_ref: approved_case_review
valid_from_ref: approved_case_start
expires_at_ref: approved_review_window_end
approved_by_ref: REVIEWER-DEMO
revoke_on:
  - case_closed
  - actor_unassigned
  - classification_upgrade_requires_new_review
  - identity_disabled
~~~

Đây là biểu diễn minh họa, không phải một policy engine sẵn dùng. **Thời gian và trigger thật** phải được xác nhận qua workflow và chính sách tổ chức.

### 16.1. Break-glass

Quyền khẩn cấp có thể cần trong các hoạt động thiết yếu. Nhưng nó nên có:

- danh tính thực và xác thực mạnh phù hợp;
- mục đích và lý do sự kiện;
- scope tối thiểu, thời hạn ngắn theo quy trình;
- audit metadata đủ;
- thông báo/review sau sử dụng;
- revoke tự động theo điều kiện khi có thể;
- kiểm tra không còn phiên/token/grant tạm sau khi kết thúc.

**Break-glass không nên là một nút client tự bật để bỏ qua mọi policy**; nó là một quy trình riêng được duyệt.

## 17. Revoke khi thay đổi purpose, nhãn và trạng thái dữ liệu

Quyền có thể mất hiệu lực dù actor và role không đổi:

- Purpose ban đầu kết thúc.
- Consent hoặc điều kiện xử lý liên quan thay đổi theo chính sách áp dụng.
- Asset được gắn nhãn nhạy cảm hơn sau review.
- Dữ liệu sai bị tạm hạn chế sử dụng.
- Một case chuyển owner hoặc tenant.
- Recipient không còn nhiệm vụ được giao.
- Một khoản dữ liệu chỉ cần ở một trạng thái workflow đã qua.

### 17.1. Nhãn không trực tiếp biểu thị quyền

**Confidential** là mức bảo vệ, không đồng nghĩa “mọi ai có clearance Confidential đều được đọc”. Quyền vẫn phải xét **purpose, action, need-to-know, row/field scope và phiên hiện tại**.

### 17.2. Missing/conflicting labels

Nếu một field chưa phân loại hoặc catalog/scanner mâu thuẫn, không mặc định Public hay tiếp tục grant cũ một cách mù quáng. Có thể **tạm hạn chế raw access hoặc chuyển review** theo rủi ro, vẫn bảo đảm các nhiệm vụ thiết yếu được xử lý bằng cơ chế đã duyệt.

### 17.3. Consent/choice không phải quyền truy cập toàn hệ thống

Nếu một luồng xử lý phụ thuộc lựa chọn có hiệu lực của người dùng, thay đổi lựa chọn có thể buộc dừng hoạt động tương ứng. Nhưng **không phải mọi hoạt động đều dựa cùng cơ chế đồng ý**; phải đánh giá căn cứ xử lý, loại dữ liệu và nghĩa vụ áp dụng. Không tự xóa mọi hồ sơ hay ngừng mọi hoạt động thiết yếu chỉ bằng một cờ.

## 18. Retention, legal hold và deletion sau revoke

**Revoke** thường phải được thực thi ngay khi permission không còn, trong khi retention quyết định dữ liệu **có còn cần được giữ hay không**.

| Tình huống | Revoke | Disposition dữ liệu |
| --- | --- | --- |
| Nhân viên rời case | Thu hồi quyền case | Hồ sơ vẫn theo policy nguồn |
| Chuyến giao kết thúc | Thu hồi raw contact access của shipper | Cache/file theo lifecycle, chứng từ theo rule riêng |
| Tài liệu có preservation hold | Không mở quyền thường ngày | Giữ đúng chứng cứ trong scope có kiểm soát |
| Xuất file đã hết hạn | Chặn lượt tải mới | Object có lifecycle, bản tải ngoài hệ thống xử lý riêng |
| Người dùng yêu cầu xóa dữ liệu thuộc quyền phù hợp | Hạn chế xử lý nếu cần trong lúc review | Xem phạm vi xóa và ngoại lệ/nguồn nghĩa vụ |
| API key bị lộ | Chặn credential và giảm khả năng truy cập | Không tự xóa toàn bộ dữ liệu nghiệp vụ |
| Phát hiện dữ liệu sai | Hạn chế actor/consumer dùng giá trị sai | Sửa/unlink/delete theo quy trình chất lượng |

### 18.1. Access revoke không phải retention exception

Một exception giữ chứng cứ có thể yêu cầu lưu bản gốc, nhưng không cho phép actor tiếp tục truy cập. Ngược lại, quyền bị revoke không làm các quy tắc giữ chứng từ hết hiệu lực. **Dữ liệu có thể phải giữ nhưng không được tiếp tục được sử dụng cho purpose cũ.**

### 18.2. Backup restore

Backup có thể phục hồi ACL hoặc grant/version cũ. Quy trình restore cần **đồng bộ identity, revocation ledger, policy version và quyết định mới nhất** trước khi mở các đường truy cập nhạy cảm. Không tự phục hồi quyền bị thu hồi chỉ vì phiên bản dữ liệu backup còn grant cũ.

## 19. Revoke tại database và data warehouse

Nếu ứng dụng chặn actor nhưng tài khoản BI, notebook, SQL console hoặc object store vẫn cho query toàn bảng, việc thu hồi ở API chưa đầy đủ.

| Điểm truy cập | Kiểm soát cần đánh giá |
| --- | --- |
| Application API | AuthN, PDP/PEP, row/field authorization |
| Database account/role | Privilege, views, row-level security khi phù hợp |
| Data warehouse/BI | Dataset grants, export permissions, service identities |
| Search service | Quyền query index và lọc theo tenant/field |
| Object storage | ACL, bucket policy, temporary credentials |
| Notebook/ETL | Quyền dataset, job, secret, egress |
| Admin console | Quyền đặc quyền, audit và JIT |
| Backup console | Quyền truy cập/restore tách khỏi ứng dụng |
| Monitoring logs | Role xem logs, raw captures và file artifact |

**Revoke ở identity provider không tự thu hồi quyền local database nếu application/warehouse không tích hợp đồng bộ**. Cần inventory và kiểm tra từng điểm thực thi.

### 19.1. Quyền DB độc lập với dữ liệu đang lưu

REVOKE một database privilege có thể cần cho tài khoản ứng dụng, nhưng không thay **row/field/business authorization** cho người dùng đi qua cùng một service account. Thực thi ở cả **đường ứng dụng** và **đường truy cập trực tiếp** tùy kiến trúc.

## 20. SQL minh họa: Thu hồi grant theo version

Một bảng tham khảo:

~~~text
access_grants(
  grant_ref, tenant_ref, actor_ref,
  action, resource_scope_ref, purpose_ref,
  state, version, valid_until, created_at,
  revoked_at, revoke_reason_code
)
~~~

Thao tác thay trạng thái:

~~~sql
-- Minh họa cú pháp SQL phổ biến.
-- Actor thực thi phải được xác minh từ session/server.
UPDATE access_grants
SET state = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revoke_reason_code = :approved_reason_code,
    version = version + 1
WHERE grant_ref = :trusted_grant_ref
  AND tenant_ref = :trusted_tenant_ref
  AND version = :expected_version
  AND state = 'ACTIVE';
~~~

### 20.1. 0 rows updated không thể coi là thành công

Nếu câu lệnh không cập nhật dòng nào, có thể:

- grant đã được revoke trước đó (**idempotent replay**);
- version thay đổi;
- grant không thuộc tenant;
- trạng thái không còn ACTIVE;
- grantRef không tồn tại.

Phải phân biệt từ nguồn tin cậy mà không tiết lộ sự tồn tại của grant thuộc người khác. Không phát sự kiện **REVOKED thành công** dựa vào một update thất bại chưa xác minh.

### 20.2. Transaction và outbox

Trong cùng transaction, có thể:

1. Kiểm tra actor có thẩm quyền revoke và precondition.
2. Cập nhật grant/assignment/version.
3. Ghi quyết định metadata tối thiểu.
4. Ghi **outbox event** cho các PEP/worker.
5. Commit; dispatcher phát và retry event.

Outbox giảm khả năng **DB đã revoke nhưng event bị mất**, nhưng không chứng minh mọi điểm nhận đã áp. Cần consumer idempotent, retry và verification.

## 21. Spring Boot: Thiết kế kiểm tra quyền hiện hành

Ví dụ Java dưới đây minh họa **kiểm tra grant và quan hệ tại thời điểm yêu cầu**, không phải ứng dụng hoàn chỉnh có thể chạy ngay.

~~~java
public record AccessRequest(
    String actorRef,
    String tenantRef,
    String action,
    String resourceRef,
    String purposeRef
) {}

public record AccessDecision(
    boolean allowed,
    String policyVersion,
    String reasonCode
) {}

public interface AccessPolicyEvaluator {
    AccessDecision evaluateCurrent(AccessRequest request);
}

public final class RestrictedDocumentService {
    private final AccessPolicyEvaluator policy;
    private final DocumentRepository documents;

    public RestrictedDocumentService(
            AccessPolicyEvaluator policy,
            DocumentRepository documents) {
        this.policy = policy;
        this.documents = documents;
    }

    public DocumentSummary readCaseDocument(
            AuthenticatedActor actor,
            String caseRef,
            String documentRef) {

        // Actor identity và tenant đến từ authentication,
        // không tin actorRef/tenantRef do client tự gửi.
        var request = new AccessRequest(
            actor.ref(),
            actor.tenantRef(),
            "read_case_document",
            documentRef,
            "assigned_case_review"
        );

        var decision = policy.evaluateCurrent(request);
        if (!decision.allowed()) {
            throw new AccessDeniedException("Access denied");
        }

        // Truy vấn phải kiểm tra caseRef/documentRef và tenant,
        // đồng thời chỉ trả field theo contract đã duyệt.
        return documents.readAuthorizedSummary(
            actor.tenantRef(), caseRef, documentRef
        );
    }
}
~~~

**DocumentRepository, AuthenticatedActor, DocumentSummary** là kiểu minh họa. Bản thực tế phải xử lý join case–document, row-level authorization, version, cache, quyền sau đổi assignment, lỗi PDP và response không lộ dữ liệu.

### 21.1. Spring Security không tự thu hồi JWT đã phát

Việc khai báo route cần authentication hoặc method authorization không tự làm một JWT cũ hết hạn khi role bị thu hồi, nếu hệ thống chỉ tin claim trên token. Phải thiết kế **nguồn permission hiện hành, introspection/version/revocation check** phù hợp.

### 21.2. Điểm thực thi cần gần dữ liệu

Method check ở controller là một lớp. Cần bảo vệ các đường khác: **background worker, export API, DB/query, download proxy và job scheduling**. Không xây một helper dùng ở UI rồi coi mọi truy cập đều đi qua nó.

## 22. Giả mã luồng revoke toàn diện

~~~text
function requestAccessRevoke(operatorToken, targetRef, scope, reason):
    operator = authenticateOperator(operatorToken)
    target = resolveTrustedActorOrService(targetRef)

    if not authorizeRevocation(operator, target, scope):
        return SAFE_DENY

    current = loadEffectiveGrantPaths(target, scope)
    impact = evaluateCriticalWorkflowsAndDataLabels(current, scope)

    plan = buildScopedRevocationPlan(
        target, scope, reason, impact,
        affectedSessionsAndTokens(target),
        affectedJobsAndFiles(target, scope)
    )

    verifyAuthorityAndEmergencyRouteIfNeeded(plan)

    transaction:
        assertGrantVersionAndTenant(plan)
        revokeSelectedGrantPaths(plan)
        recordNewAccessVersionAndDecisionMetadata(plan)
        appendRevocationOutboxEvent(plan)
    commit

    invalidateTrackedSessionsAndCredentials(plan)
    cancelOrRevalidatePendingJobs(plan)
    dispatchRevokeToPEPsAndConsumers(plan)

    for enforcementTarget in plan.targets:
        verifyDenyForActorActionResource(enforcementTarget, plan)
        recordTargetState(enforcementTarget)

    if anyTargetStillAllowsAccess(plan):
        markPartialAndEscalate(plan)
    else:
        markVerifiedWithinDefinedScope(plan)

    return statusWithoutSecretsOrRawCustomerData(plan)

# Thiết kế thực tế cần xử lý duplicate, race,
# stale tokens, offline copies, long-lived streams,
# availability và các bước bù trừ khi lỗi.
~~~

### 22.1. Revoke cần có scope bất biến

Không dùng một request **revoke all** chỉ dựa vào danh sách actor/tenant gửi từ client. Sau phê duyệt, kế hoạch cần gắn **grantRefs, resource scope, reason, effective time và decision version**. Nếu scope bị mở rộng, phải review thay vì tự áp approval cũ.

### 22.2. Không coi verify ở một PEP là hoàn tất toàn hệ thống

Một endpoint có thể trả 403 nhưng download URL đã phát còn dùng được. Trạng thái **VERIFIED** phải ghi **target nào, action nào, resource nào, thời điểm nào**; những giới hạn chưa kiểm tra phải được ghi rõ.

## 23. Revoke event, tombstone và thứ tự thay đổi

Một event revoke có thể dùng metadata:

~~~json
{
  "eventType": "AccessGrantRevoked",
  "eventRef": "EVENT-DEMO-230",
  "grantRef": "GRANT-DEMO-041",
  "actorRef": "USER-DEMO-018",
  "resourceScopeRef": "CASE-DEMO-023",
  "decisionVersion": 12,
  "action": "INVALIDATE_GRANT",
  "policyRef": "access-revoke-v3"
}
~~~

Không gửi raw phone, địa chỉ, tài liệu, token hoặc toàn bộ role graph trong event chỉ để báo revoke.

### 23.1. Consumer phải chống replay stale

~~~text
GrantApproved(v10)
GrantRevoked(v12)
GrantChanged(v11)  # tới trễ

Consumer đã thấy v12 không được áp v11 và mở lại quyền.
~~~

Một phép kiểm tra **event version** có thể giúp ngăn stale updates, nhưng phải đi cùng xác thực nguồn event, xử lý gaps và khả năng reconcile từ authority. Không chấp nhận event “GRANT” giả chỉ vì version cao.

### 23.2. Khi có sự kiện mở lại quyền

Nếu một assignment được duyệt lại sau revoke, nên tạo **quyết định mới có scope/version**, không xóa audit về quyết định cũ hoặc tái sử dụng token đã bị revoke. Review phải cho thấy purpose mới có thật và không vô tình cấp quyền raw rộng hơn trước.

### 23.3. Lost event

Nếu event revoke bị mất, TTL/periodic reconciliation hoặc xác thực policy online ở điểm nhạy cảm cần giới hạn thời gian stale. Với luồng có yêu cầu hiệu lực nhanh, phải thiết kế mức đồng bộ phù hợp thay vì chỉ dựa message broker eventual delivery.

## 24. Bulk export, scheduled jobs và truy cập có khối lượng lớn

Quyền **read_one** khác với quyền **bulk_read, export_detail, export_raw_sensitive, share_external**. Revoke có thể cần chặn cả việc gom dữ liệu qua phân trang, GraphQL, BI hoặc job định kỳ.

| Hoạt động | Điều cần thu hồi/kiểm soát |
| --- | --- |
| API list có pagination | Effective row/field/purpose access ở từng request |
| Bulk export đang QUEUED | Ngăn job chạy sau khi grant hết |
| Worker đang GENERATING | Revalidate và cancel/cleanup khi phù hợp |
| Export READY | Ngăn download ngoài quyền; xem object lifecycle |
| Report scheduled | Tắt/revise lịch nếu owner/recipient không còn hợp lệ |
| BI download underlying data | Dataset role và export scope |
| GraphQL nested data | Field/row authorization và query budget |
| Database dump | Tài khoản đặc quyền và mục đích đặc thù |
| Service token dùng cho export | Ngăn token/key cũ và giới hạn đường truy cập khác |

### 24.1. Phân trang không thay quyền

Một actor bị revoke khỏi case không được tiếp tục gom từng trang thông qua cursor được tạo trước đó. Cursor cần gắn với **actor, scope, version và thời điểm**, hoặc backend phải kiểm tra quyền hiện hành trên mỗi lần dùng.

### 24.2. Quyền download có thể hết trước retention file

File có thể cần được giữ để giải trình, nhưng người vừa chuyển đội không còn được tải. **TTL của file và hiệu lực grant** là hai chính sách độc lập.

## 25. Đối tác ngoài và onward sharing

Một bên nhận có thể đang dùng dữ liệu trong hệ thống riêng. Thu hồi quyền ở hệ thống nguồn có nhiều tầng:

1. Dừng cấp data/API response mới.
2. Vô hiệu hóa key, delegated grant hoặc đường chia sẻ được quản lý.
3. Ngăn các job định kỳ gửi file tiếp.
4. Xác định bản sao **đã được bên nhận lưu** và điều kiện xử lý.
5. Thông báo dừng dùng/xóa/hạn chế khi quy trình/hợp đồng áp dụng.
6. Xác định subrecipient/subprocessor đã tiếp tục nhận dữ liệu.
7. Theo dõi trạng thái ACK/APPLIED/VERIFIED theo bằng chứng.

### 25.1. ACK không đồng nghĩa dữ liệu đã bị xóa

| Trạng thái | Nghĩa |
| --- | --- |
| NOTIFIED | Đã thông báo yêu cầu |
| ACKNOWLEDGED | Bên nhận ghi nhận |
| APPLIED | Bên nhận cho biết đã thực hiện |
| VERIFIED | Có chứng cứ tương ứng trong phạm vi kiểm tra |
| PENDING / UNREACHABLE | Chưa xác minh, cần theo dõi |
| CONFLICT_REVIEW | Bên nhận có nghĩa vụ hoặc điều kiện xử lý khác cần review |

Một webhook HTTP 200 không chứng minh file đã bị xóa khỏi laptop, backup hoặc tất cả bên nhận phụ.

### 25.2. Không tự mở rộng revoke thành xóa mọi hồ sơ đối tác

Bên nhận có thể có nghĩa vụ giữ riêng đã xác minh. Cần phân biệt **ngừng nhận thêm, ngừng dùng cho purpose cũ, hạn chế truy cập và xóa theo lifecycle**, không tự áp một lệnh xóa chung khi điều kiện mâu thuẫn chưa được review.

## 26. Thiết bị offline, ứng dụng di động và bản sao client

Khi người giao hàng lưu dữ liệu cho nhiệm vụ offline, server có thể revoke assignment nhưng thiết bị chưa nhận được thay đổi.

Các biện pháp có thể cân nhắc:

- dữ liệu offline chỉ gồm **các chuyến đã được giao** và field thực sự cần;
- hạn dùng theo nhiệm vụ, local encryption/OS protection khi phù hợp;
- policy ngăn xuất/copy không cần thiết;
- thiết bị đồng bộ quyền mới khi kết nối trở lại;
- xóa local cache theo lifecycle và khi đổi ca/logout;
- giới hạn phiên offline và khả năng tiếp tục đọc dữ liệu nhạy cảm;
- xử lý mất thiết bị, mất kết nối dài và khẩn cấp theo threat model;
- không ghi raw dữ liệu vào mobile crash logs/analytics SDK.

### 26.1. Không hứa remote wipe tức thời cho thiết bị mất mạng

Nếu thiết bị không kết nối, nguồn có thể **không xóa hoặc vô hiệu hóa ngay bản sao offline**. SLA revoke phải nêu giới hạn này và các kiểm soát giảm rủi ro. Có thể cần giới hạn những field được lưu offline ban đầu thay vì dựa hoàn toàn vào remote revoke.

### 26.2. Hoạt động thiết yếu cần đường dự phòng

Một người làm nhiệm vụ an toàn có thể cần dữ liệu trong tình huống mất mạng. Không nên áp mô hình “xóa ngay mọi cache” gây hại nếu nhiệm vụ còn hợp lệ. Thiết kế **scope, thời hạn, mức chi tiết và cơ chế khẩn cấp được phê duyệt** thay vì mở quyền vĩnh viễn.

## 27. Audit revoke mà không tạo thêm bản sao nhạy cảm

Audit hữu ích cần trả lời:

- Ai yêu cầu, ai phê duyệt, actor target là ai?
- Grant, action, asset/case và purpose nào bị thay đổi?
- Quyền có hiệu lực từ lúc nào và version nào?
- Những điểm PEP/consumer nào đã được thông báo và kiểm thử?
- Có token/session/download/job nào vẫn còn khả năng truy cập?
- Có sai lệch, ngoại lệ, SLA và hướng xử lý nào?
- Ai xác nhận kết quả và trong phạm vi nào?

Ví dụ:

~~~json
{
  "event": "access.revoke.verified",
  "revokeRef": "REV-DEMO-021",
  "targetActorRef": "USER-DEMO-018",
  "scopeRef": "CASE-DEMO-023",
  "action": "read_case_document",
  "reasonCode": "ASSIGNMENT_ENDED",
  "policyRef": "access-revoke-v3",
  "decisionVersion": 12,
  "verificationTarget": "document-api",
  "result": "DENY_VERIFIED"
}
~~~

Không ghi token, password, raw phone, địa chỉ hoặc file vào audit. **ID case và actor cũng có thể liên kết tới người**, nên audit có quyền, retention và purpose riêng.

### 27.1. Lỗi revoke không nên để lộ bí mật

Khi một grant không tồn tại hoặc thuộc tenant khác, error response phải được thiết kế tránh **IDOR và account/resource enumeration**. Không phản chiếu access token hay danh sách quyền của người khác trong log debugging.

## 28. Giám sát và xử lý revoke thất bại

Tín hiệu phát hiện:

| Tín hiệu | Ý nghĩa có thể | Phản ứng |
| --- | --- | --- |
| API còn trả 200 sau effective revoke | PEP/cache/token chưa áp | Tạm hạn chế, kiểm tra policy path |
| Download URL vẫn hoạt động | Object/storage path không reauthorize | Thu hồi kênh phát hoặc object access phù hợp |
| Worker tiếp tục tạo file sau revoke | Job chỉ kiểm tra ở request | Cancel/revalidate và dọn artifact |
| Quyền nhóm vẫn còn | Có grant path khác | Tính effective permissions |
| Token vẫn hợp lệ | Stateless validation hoặc introspection cache | Đánh giá chiến lược revoke token |
| Event revoked bị DLQ | Propagation lỗi | Retry/reconcile, giới hạn quyền nhạy cảm |
| Account disabled nhưng DB console vẫn truy cập | Local credential/role chưa xử lý | Thu hồi tại đúng hệ thống |
| Offline app còn dữ liệu | Thiết bị chưa đồng bộ | Áp vòng đời, ghi giới hạn và kiểm soát bù |
| Provider chỉ ACK | Chưa xác minh xử lý | Tiếp tục theo dõi qua owner phù hợp |
| Restore backup làm sống lại grant | Registry/version cũ | Reconcile trước khi mở traffic |

### 28.1. Khi revoke liên quan credential bị lộ

Có thể phải kích hoạt ứng phó sự cố: khóa credential cũ, kiểm tra access logs phù hợp, rotation thay thế, hạn quyền tải và kiểm tra phạm vi dữ liệu đã truy xuất. Không tự xóa log chứng cứ hoặc database nghiệp vụ trong quá trình khóa quyền.

## 29. Chỉ số chất lượng của access revoke

| Metric | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Time to effective deny | Sau quyết định, bao lâu đường truy cập mục tiêu trả DENY? | Phải nêu target và method đo |
| Percentage of revoke targets verified | Bao nhiêu PEP đã được kiểm chứng? | Không bao quát file ngoài hệ thống |
| Stale ALLOW decisions after revoke | Cache nào còn quyền cũ? | Cần test/monitor trên đường thực |
| Token lifetime exposure window | Credential cũ còn được chấp nhận bao lâu? | Tùy từng loại token/resource server |
| Orphan grants | Actor không còn task nhưng còn grant? | Phải biết workflow hiện tại |
| Privileged sessions not terminated | Break-glass/JIT còn tồn tại? | Không suy từ dashboard login |
| Jobs started after revoke | Async pipeline có vi phạm? | Cần gắn theo decision version |
| Downloads after revoke | Có phát thêm bản sao không? | Không đo bản sao đã tải trước |
| Revoke events in DLQ | Propagation có bị kẹt? | Event ít không tự chứng minh đủ |
| External recipients pending | Bên nhận nào chưa xác nhận? | ACK và VERIFIED khác nhau |
| Restores with stale grants | Backup có làm sống lại permission không? | Cần diễn tập restore |
| Excessive access retained after assignment end | Least privilege có được thực thi? | Đúng scope để tránh false positive |

**Đếm số revoke càng nhiều không phải thành tích tự thân**. Mục tiêu là **quyền không còn cần được chấm dứt đúng thời điểm, đúng phạm vi và có thể kiểm chứng**, trong khi nhiệm vụ chính đáng vẫn hoạt động.

### 29.1. Định nghĩa SLA theo đường truy cập

Một SLA hợp lý phải phân biệt: cập nhật tại authority, token còn sống, cache PEP, background jobs, file URLs, offline app và đối tác. Không gộp vào một con số “revoke tức thì” nếu kiến trúc không thể thực hiện hoặc đo được.

## 30. Bộ kiểm thử end-to-end

| Test case | Kết quả kỳ vọng |
| --- | --- |
| User rời case | API read_raw bị từ chối theo assignment |
| User còn role Support nhưng case đã đóng | Không thể đọc hồ sơ case qua role chung |
| Direct grant bị thu hồi nhưng group grant vẫn có | Effective permissions được đánh giá đúng, không báo thu hồi toàn bộ khi chưa đúng |
| User được bỏ khỏi group nested | Không còn action phát sinh từ group |
| Revoke role nhưng JWT cũ chưa hết hạn | Điểm nhạy cảm vẫn chặn theo version/introspection/đường đã thiết kế |
| Refresh token revoked | Không được phát access token mới qua grant cũ |
| Access token cũ tại resource server khác | Kết quả đúng phạm vi chiến lược revoke và SLA |
| Session store invalidate | Các phiên trong scope không tiếp tục được phục vụ |
| WebSocket còn kết nối | Không stream dữ liệu nhạy cảm sau điều kiện revoke |
| API key partner bị thu hồi | Credential cũ không dùng được, không có key khác vượt scope |
| Job queued trước revoke | Không bắt đầu xuất dữ liệu trái quyền |
| Job đang chạy | Revalidate/cancel, không publish file sai |
| File READY trước revoke | Không download mới qua điểm có kiểm soát |
| Signed URL còn hạn | Kiểm thử cơ chế storage/proxy thực tế, không giả định app revoke đủ |
| Object phải giữ theo hold | Ngừng download không xóa chứng từ cần giữ |
| Cursor page cũ | Không tiếp tục gom dữ liệu sau revoke |
| Search/BI console | Không có đường truy cập vòng tương đương |
| Chuyển tenant hoặc case owner | Không đọc chéo scope |
| Revoke event gửi trùng | Consumer idempotent |
| Event cũ đến sau revoke mới | Không khôi phục grant stale |
| Cache invalidation bị mất | TTL/reconciliation hạn chế stale theo policy |
| PDP không phản hồi | Không mở rộng raw access mặc định |
| Temporary break-glass hết hạn | Quyền và session tạm không còn hợp lệ |
| Partner chỉ ACK | Không tự đánh dấu mọi bản sao VERIFIED |
| Thiết bị offline chưa nhận revoke | Có giới hạn đã công bố và kiểm soát bù |
| Backup restore | Không phục hồi quyền cũ trước khi kiểm tra policy |
| Truy cập file log chứa PII | Role log reader cũng bị kiểm soát |
| Audit revoke | Không chứa token hoặc dữ liệu khách hàng thô |
| User không có quyền revoke gửi lệnh | Bị từ chối, không gây side effect |
| Revoke actor khác tenant | Không làm lộ tồn tại hoặc thay đổi grant |
| Grant đã revoked bị gửi lệnh lần hai | Idempotent, không tái tạo quyền |

### 30.1. Given–When–Then

~~~text
Given:
  - nhân viên A được phân công CASE-DEMO-023
  - chính sách cho read_case_document trong case đang mở
When:
  - assignment của A bị thu hồi và permission version tăng
Then:
  - API document từ chối truy cập mới của A
  - cursor và cached authorization của A không mở lại quyền
  - job/file download liên quan được revalidate
  - audit ghi scope, decisionVersion và target verification

Given:
  - access token JWT được phát trước khi revoke
  - quyền raw document của actor đã mất
When:
  - actor dùng lại JWT trên endpoint nhạy cảm
Then:
  - hệ thống thực thi chiến lược kiểm tra quyền hiện hành
  - không chỉ dựa vào claim role được nhúng từ trước
  - không trả raw document qua body hoặc error

Given:
  - đối tác đã tải một PDF trước khi grant bị thu hồi
When:
  - owner thu hồi share và download URL
Then:
  - ngăn lượt tải mới trên kênh có kiểm soát
  - không tuyên bố file đã tải tự biến mất
  - xử lý bản đã nhận theo retention/recipient obligations

Given:
  - backup chứa permission phiên bản cũ
When:
  - hệ thống được restore
Then:
  - nạp decisions/revocations hiện hành trước khi mở quyền
  - không tái hoạt hóa grant đã revoke
  - lưu bằng chứng các điểm enforcement được kiểm tra
~~~

Test cần bao phủ **identity provider → grant source → PDP/PEP → API/database → async workers → object/download → provider/offline → backup restore**; chỉ test một API trả 403 chưa đủ.

## 31. Tình huống thực hành: Thu hồi quyền đối tác giao hàng

Nền tảng có:

~~~text
users(user_ref, tenant_ref, state, version)
shipments(shipment_ref, tenant_ref, order_ref, state)
assignments(assignment_ref, user_ref, shipment_ref, active)
access_grants(grant_ref, actor_ref, action, scope_ref, state, version)
export_jobs(job_ref, actor_ref, scope_ref, state, object_ref)
document_objects(document_ref, order_ref, storage_ref, classification)
~~~

Quy trình ban đầu:

1. Nhân viên giao hàng A được giao chuyến **SHIP-DEMO-021**.
2. Ứng dụng cho A xem địa chỉ, số liên hệ và chứng từ liên quan đến chuyến.
3. Mỗi ngày báo cáo CSV có thể xuất từ portal theo role Courier.
4. Một signed URL được phát để xem PDF xác nhận giao.
5. Mobile app cache các chuyến đang xử lý để làm việc offline.
6. Một API token JWT có thời hạn độc lập với assignment.
7. Job export đang QUEUED khi chuyến giao hoàn tất.
8. Đối tác dùng một service key chung cho nhiều nhân viên.
9. Warehouse và log có bản dữ liệu không phục vụ giao hàng.
10. Backup lưu phiên bản assignments trước khi chuyến đóng.

### 31.1. Sự kiện revoke

Tại thời điểm hệ thống xác minh **chuyến giao hoàn tất**, actor A **không còn nhu cầu xem raw contact và tài liệu cho nhiệm vụ này**. Tuy nhiên, một chứng từ giao nhận có thể cần giữ đúng theo retention/hold được xác minh, còn bộ phận thống kê chỉ cần aggregate.

### 31.2. Những vấn đề đang tồn tại

| Điểm | Lỗi hoặc nguy cơ | Cách xử lý |
| --- | --- | --- |
| Assignment | Chỉ sửa UI trạng thái completed | Thu hồi edge trong source-of-truth |
| JWT | Claim role Courier vẫn còn | Kiểm tra relationship/permission version |
| API | Endpoint đọc document không kiểm tra shipment | Bổ sung row/action/purpose PEP |
| Export job | Được duyệt trước revoke | Revalidate trước generate và publish |
| Signed URL | Chưa hết hạn | Đánh giá storage enforcement/proxy hoặc revoke mechanism |
| Mobile offline | Cache còn địa chỉ | Lifecycle theo chuyến, sync/revoke, rủi ro mất kết nối |
| Service key chung | Không biết partner user nào | Per-workload identity, thu hồi scope chính xác |
| Warehouse | Raw contact có thể được BI xem | Role/dataset minimization và revoke |
| Logs | Có raw payload trong trace | Đóng logging path, giảm raw và áp access policy |
| Backup | Grant cũ có thể hồi sinh | Reconcile decisions mới nhất sau restore |
| PDF chứng từ | Có thể có nghĩa vụ giữ | Revoke quyền tải không xóa asset có hold |
| Other cases | Actor A có thể vẫn được giao việc khác | Không tước quyền chính đáng ngoài scope |

### 31.3. Thiết kế grant theo chuyến

~~~yaml
grant_ref: GRANT-DEMO-041
actor_ref: COURIER-DEMO-A
action: read_delivery_contact
resource_scope_ref: SHIP-DEMO-021
tenant_ref: TENANT-DEMO
purpose_ref: active_delivery
relationship_ref: ASSIGNMENT-DEMO-016
classification_scope: confidential_contact
validity:
  condition: shipment_state_is_active
revocation:
  trigger: shipment_verified_completed
  revoke_related_downloads: according_to_policy
  invalidate_cached_decisions: true
  reevaluate_pending_jobs: true
audit:
  policy_ref: delivery-access-policy-v4
  payload: metadata_only
~~~

Tham số là mô tả giả định; hệ thống thật phải ánh xạ workflow, phân quyền và cách thực thi. **Không tin shipment_state từ client** khi quyết định revoke hoặc mở lại quyền.

### 31.4. Phương án triển khai

1. **Inventory** toàn bộ đường đọc: portal, mobile, API, PDF, export, BI, log và partner key.
2. Xác định source-of-truth cho **assignment, shipment state và grant version**.
3. Định nghĩa action **read_status, read_masked_contact, read_raw_contact, download_document, export_detail**.
4. Tạo policy theo **tenant + active assignment + task state + classification + purpose**.
5. Thu hồi đúng assignment của chuyến, không tự xóa mọi role của A.
6. Phát sự kiện revoke versioned và invalidate authorization caches.
7. Kiểm tra phiên/JWT ở endpoint nhạy cảm bằng cơ chế được thiết kế.
8. Cancel/revalidate export job đang chờ, thu hồi download trong phạm vi có quyền.
9. Ngăn file mới phát từ portal hoặc qua service key khác ngoài scope.
10. Điều chỉnh cache offline: xóa khi hoàn tất/sync, có biện pháp cho thiết bị mất mạng.
11. Giữ chứng từ gốc theo retention được xác minh trong kho bảo vệ, hạn chế người xem.
12. Kiểm tra warehouse/BI, search, log, file exports và provider bên nhận.
13. Dùng synthetic fixtures để test, không đính kèm raw customer data vào ticket.
14. Sau restore, đối soát grant/version/assignment trước khi mở read path.
15. Đo các đường DENY đã VERIFIED và công bố target còn PENDING.

### 31.5. Tiêu chí nghiệm thu

- A không thể đọc raw contact/tài liệu chuyến đã hoàn thành từ API, portal hoặc download service sau khi revoke có hiệu lực theo policy.
- Việc hoàn thành SHIP-DEMO-021 không tự cắt quyền A trên các chuyến khác còn được giao.
- Token cũ không mở lại quyền raw do role claim stale.
- Pending export không phát file chứa dữ liệu ngoài quyền sau revoke.
- Shared URL được xử lý bằng cơ chế thực tế được hỗ trợ, không chỉ xóa grant app.
- File đã tải từ trước được ghi nhận là giới hạn của revoke và có chính sách recipient.
- Mobile offline được quản lý theo threat model và trạng thái thực tế.
- Chứng từ cần giữ không bị xóa nhầm; chỉ quyền đọc mới bị hạn chế.
- Không có raw phone/địa chỉ trong audit/trace được tạo bởi quy trình revoke.
- Backup restore không làm sống lại assignment hoặc grant cũ.
- Audit chỉ ghi actor/scope/version/reason/result cần thiết.
- Mọi lời tuyên bố VERIFIED chỉ áp cho đường và tài sản đã được kiểm tra.

### 31.6. Câu hỏi thực hành

1. Vì sao revoke role Courier không phải lúc nào cũng là cách tốt nhất?
2. Nếu JWT vẫn hợp lệ chữ ký thì đã chứng minh A còn quyền chưa?
3. Thu hồi assignment và thu hồi session là hai thao tác khác nhau thế nào?
4. Vì sao một signed URL đã phát có thể còn tải được sau khi xóa share_grant?
5. Làm sao xử lý export job được QUEUED trước khi quyền mất?
6. Khi nào nên giữ PDF nhưng thu hồi quyền đọc của shipper?
7. Vì sao offline cache không thể luôn bị remote wipe ngay?
8. Những đường nào có thể bypass revoke ở API chính?
9. Một event revoke tới trễ có thể gây lỗi gì?
10. Điều kiện nào để gọi một target là VERIFIED?
11. Làm sao kiểm tra A vẫn có quyền trên những case khác hợp lệ?
12. Vì sao không nên log raw token trong audit?

## 32. Checklist trước khi đóng một yêu cầu Access revoke

- **Identity:** Đã xác minh actor và người yêu cầu có thẩm quyền.
- **Purpose:** Biết mục đích hoặc mối quan hệ nào đã kết thúc.
- **Grant paths:** Đã xét direct, role/group, ReBAC, delegation và service identity.
- **Scope:** Có tenant, resource, action, field và thời điểm cụ thể.
- **Labels:** Đã xét mức nhạy cảm và dữ liệu dẫn xuất liên quan.
- **Policy:** PDP và PEP dùng cùng decision/version có thẩm quyền.
- **Sessions:** Đã xử lý phiên trong scope theo kiến trúc thực tế.
- **Tokens:** Đã xác định loại JWT/opaque/refresh/API key và giới hạn revoke.
- **Cache:** Có invalidation/revalidation/TTL và test stale ALLOW.
- **Streaming:** WebSocket/SSE/long-lived jobs được xử lý.
- **Async:** Job queued/running/publish/download có reauthorization.
- **DB/BI:** Không còn đường trực tiếp bypass qua role, service key hoặc warehouse.
- **File:** Signed URL, object ACL và download endpoint được xem riêng.
- **Copies:** Đã phân biệt quyền mới với file/screenshot đã được nhận.
- **Recipients:** Đối tác/subrecipient có trạng thái NOTIFIED/APPLIED/VERIFIED phù hợp.
- **Offline:** Có vòng đời thiết bị, giới hạn thực tế và biện pháp bù trừ.
- **Retention:** Không tự xóa chứng từ phải giữ; không giữ raw thừa vì đã revoke.
- **Logging:** Không ghi token, secrets, raw personal data vào audit.
- **Emergency:** Grant break-glass hết hiệu lực, có review sau dùng.
- **Race:** Có version/precondition và xử lý duplicate/stale events.
- **Restore:** Đồng bộ revocation source trước khi mở hệ thống phục hồi.
- **Tests:** Có negative tests cho API, worker, URL, role paths, cache, backup.
- **Evidence:** Ghi rõ effective_at, target verified_at và giới hạn chưa kiểm chứng.
- **Prevention:** Có cơ chế revoke tự động theo nhiệm vụ/JIT nếu phù hợp.

## 33. Tổng kết

**Access revoke** là cơ chế chấm dứt **quyền truy cập hoặc chia sẻ không còn cần và không còn hợp lệ** theo actor, action, tài sản, mục đích, nhãn, relationship và thời điểm. Nó là một phần quan trọng của **tối thiểu hóa dữ liệu theo vòng đời**, nhưng không đồng nghĩa xóa dữ liệu hoặc xóa mọi bản sao đã phát.

Quy trình đáng tin cậy là **xác định grant paths và scope → xác minh thẩm quyền → cập nhật source-of-truth có version → phát revoke/cập nhật PEP → vô hiệu hóa session/token/keys và cache liên quan → revalidate job/file/stream → đánh giá đường trực tiếp và recipient → đối soát restore, retention và bản sao → kiểm thử DENY theo từng target → ghi bằng chứng và giới hạn**.

Một hệ thống đạt yêu cầu khi **không còn cung cấp dữ liệu cho những quyền đã hết trong phạm vi được kiểm soát**, đồng thời **vẫn duy trì các nhiệm vụ hợp lệ, bảo vệ tài sản phải giữ, giảm bản sao thừa và trình bày trung thực những giới hạn của revoke đối với token, thiết bị offline và file đã tải**.

