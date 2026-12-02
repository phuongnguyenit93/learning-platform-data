# Device posture — Đánh giá trạng thái bảo mật thiết bị trong phân quyền theo ngữ cảnh

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định quyền truy cập dựa trên **principal, action, resource và context**, không chỉ dựa vào việc người dùng đã đăng nhập. Bài **Device posture**, thuộc chương **Context-aware access**, đi sâu vào một nhóm dữ liệu ngữ cảnh: mức độ đáp ứng yêu cầu bảo mật của thiết bị tại thời điểm truy cập.

Sau bài học, bạn có thể:

1. Giải thích **device posture** là gì, nó liên quan ra sao đến **authentication**, **authorization**, RBAC và ABAC.
2. Phân biệt **danh tính người dùng**, **danh tính thiết bị**, **quản lý thiết bị**, **tính tuân thủ thiết bị** và **bằng chứng thiết bị còn mới**.
3. Thiết kế chính sách cho phép có điều kiện theo **principal, action, resource, tenant, thiết bị và rủi ro**, không dùng device posture thay thế grant/role hoặc quyền cấp đối tượng.
4. Nhận biết nguồn tín hiệu đáng tin cậy (MDM/UEM, EDR, chứng chỉ thiết bị, attestation) và giới hạn của tín hiệu tự khai qua User-Agent, header hoặc JavaScript phía client.
5. Xử lý thiết bị chưa đăng ký, posture không xác định, dữ liệu quá hạn, mất liên kết phiên–thiết bị, trạng thái thay đổi sau đăng nhập, tình huống BYOD và các thao tác nhạy cảm.
6. Áp dụng kiểm tra ở PEP/PDP/PIP, quan sát bằng audit và xây dựng ma trận kiểm thử tránh truy cập chéo tenant hoặc bỏ qua bước kiểm tra thiết bị.

## 1. Device posture là gì?

**Device posture** là tập thuộc tính mô tả **trạng thái bảo mật có thể kiểm chứng của thiết bị** đang tham gia một yêu cầu truy cập. Trong thực tế, posture có thể bao gồm tình trạng quản lý, cấu hình mã hóa ổ đĩa, cập nhật hệ điều hành, bảo vệ endpoint, khóa màn hình, phát hiện sửa đổi hệ thống và thời điểm dữ liệu vừa được xác nhận.

Ví dụ, một nhân viên dùng laptop được công ty quản lý để xuất báo cáo nhân sự. Người này có role **HR analyst**, nhưng chính sách còn yêu cầu thiết bị đang được quản lý, đáp ứng tiêu chuẩn bảo mật và có bằng chứng trạng thái đủ mới.

~~~text
principal = usr-42
action = employee_report.export
resource = report-17 thuộc tenant north
context = {
  device: managed, compliant, evidenceFresh,
  session: mfaSatisfied,
  request: trusted time
}

PERMIT chỉ khi:
  quyền xuất báo cáo đúng tenant/resource còn hiệu lực
  AND các điều kiện MFA/thiết bị được xác minh thỏa
  AND không có chính sách từ chối bắt buộc khác
~~~

**Một thiết bị đạt posture tốt không tự tạo permission.** Nếu người dùng không có grant xuất báo cáo, kết quả vẫn là **DENY**. Ngược lại, khi grant tồn tại nhưng posture không đạt, chính sách cho thao tác nhạy cảm có thể chặn hoặc yêu cầu truy cập từ thiết bị đáp ứng điều kiện.

### 1.1. Posture khác những khái niệm nào?

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **User authentication** | Người đang yêu cầu được xác thực là ai? | Session được ánh xạ thành usr-42 |
| **Device identity** | Thiết bị hoặc khóa đại diện là đối tượng nào? | Device ID được cơ chế đăng ký tin cậy xác nhận |
| **Device management** | Thiết bị có thuộc phạm vi quản lý của tổ chức không? | Được đăng ký trong MDM/UEM |
| **Device compliance** | Cấu hình/trạng thái có thỏa bộ tiêu chí đã đặt không? | Mã hóa bật, bản vá đáp ứng chính sách |
| **Device attestation** | Có bằng chứng do cơ chế tin cậy tạo về một số đặc tính thiết bị/khóa không? | Bằng chứng gắn với phần cứng hoặc môi trường được hỗ trợ |
| **Device posture** | Các tín hiệu trạng thái dùng để xét rủi ro và quyền hiện là gì? | Managed, compliant, healthy, evidence fresh |
| **Authorization** | Principal có được thực hiện action trên resource này không? | PERMIT/DENY theo RBAC + ABAC + context |

**MDM/UEM** (Mobile/Unified Endpoint Management) giúp quản lý thiết bị và báo cáo trạng thái theo chính sách. **EDR** (Endpoint Detection and Response) giúp theo dõi tín hiệu an ninh endpoint. Chúng không bảo đảm một thiết bị không thể bị xâm nhập; kết quả **compliant** chỉ khẳng định thiết bị thỏa **những tiêu chí mà hệ thống đo được**, vào thời điểm có bằng chứng.

**Attestation** cũng không phải phép thử cho mọi mã độc. Nó thường xác nhận một số thuộc tính/khóa/trạng thái khởi động hoặc môi trường theo khả năng nền tảng. Phải đọc đúng phạm vi bảo đảm của từng nguồn thay vì biến **attested=true** thành “thiết bị tuyệt đối an toàn”.

## 2. Vì sao device posture là điều kiện phân quyền hữu ích?

Một tài khoản hợp lệ vẫn có thể được dùng trên thiết bị có rủi ro cao: máy không cập nhật, bị tắt bảo vệ, không mã hóa, bị root/jailbreak hoặc không còn thuộc kiểm soát tổ chức.

Ví dụ một người có quyền **invoice.export** trên tenant north đăng nhập vào máy tính dùng chung không được quản lý. Role của họ không thay đổi, nhưng rủi ro dữ liệu bị sao chép hoặc lưu tại endpoint cao hơn. Chính sách có thể:

- Cho phép đọc **thông tin công khai** mà không đòi posture doanh nghiệp.
- Cho phép một số thao tác thông thường từ thiết bị có bằng chứng phù hợp.
- Yêu cầu thiết bị quản lý và có posture đạt chuẩn trước khi đọc dữ liệu nội bộ nhạy cảm, tải file hoặc xuất báo cáo.
- Chặn thao tác cấp quyền quản trị hoặc thay chính sách nếu thiết bị không đáp ứng ngưỡng cao hơn.
- Cho phép truy cập hạn chế qua môi trường trung gian được kiểm soát nếu tổ chức có giải pháp đó, nhưng không tự coi đây là an toàn khi chưa có mô hình bảo vệ dữ liệu cụ thể.

Chính sách phải cân bằng **bảo mật, trải nghiệm và khả năng tiếp cận công việc**. Với BYOD (Bring Your Own Device — thiết bị cá nhân), không nên mặc định tổ chức được phép thu thập toàn bộ dữ liệu cá nhân của thiết bị; cần giới hạn thuộc tính cần thiết và truyền đạt rõ điều kiện truy cập.

## 3. Những tín hiệu device posture thường được đánh giá

| Thuộc tính | Ý nghĩa | Những giới hạn cần hiểu |
| --- | --- | --- |
| **managed** | Thiết bị được đăng ký/quản lý trong nền tảng cho phép | Enrolled không đồng nghĩa còn đáp ứng tiêu chí |
| **compliant** | Thỏa bộ policy compliance hiện hành | Phụ thuộc độ mới và phiên bản tiêu chí |
| **diskEncryptionEnabled** | Có bằng chứng mã hóa lưu trữ theo yêu cầu | Không thay thế bảo vệ dữ liệu khi ứng dụng đang mở |
| **screenLockConfigured** | Có cơ chế khóa màn hình phù hợp | Không chứng minh chủ máy là người đang cầm thiết bị |
| **osVersion/patchLevel** | Hệ điều hành và bản vá đáp ứng chuẩn | Tiêu chí khác nhau theo nền tảng, ngày và mức rủi ro |
| **endpointProtectionHealthy** | Phần mềm bảo vệ/EDR báo trạng thái phù hợp | Agent mất kết nối hoặc bị vô hiệu có thể khiến dữ liệu cũ |
| **compromiseSignal** | Có dấu hiệu root/jailbreak/tamper/rủi ro cao | Phát hiện không đầy đủ và có false positive/negative |
| **deviceCertificateValid** | Có credential thiết bị được cấp và chưa bị thu hồi theo cơ chế dùng | Chứng chỉ hợp lệ không tự chứng minh compliance hiện tại |
| **hardwareAttestation** | Có bằng chứng nền tảng hỗ trợ về khóa/trạng thái | Không có trên mọi nền tảng và chỉ bảo đảm những điều nó thực sự chứng thực |
| **lastEvaluatedAt** | Thời điểm kiểm tra posture gần nhất | Giá trị cũ không chắc phản ánh trạng thái hiện tại |
| **policyVersion** | Bộ tiêu chí compliance dùng khi đánh giá | Bản cũ có thể chưa áp dụng yêu cầu mới |
| **trustLevel/riskTier** | Kết quả tổng hợp từ các tín hiệu | Cần biết cách tính, nguồn và tình trạng thiếu dữ liệu |

Không cần mọi thiết bị có tất cả tín hiệu. Chính sách nên định nghĩa **tín hiệu nào là bắt buộc cho từng action, môi trường và nhóm thiết bị**, kể cả cách xử lý nếu nền tảng không hỗ trợ.

### 3.1. Trạng thái managed và compliant khác nhau

Một laptop được đăng ký MDM có thể là **managed=true** nhưng **compliant=false** vì mã hóa bị tắt hoặc bản vá không đạt.

Ngược lại, một thiết bị cá nhân có thể có mã hóa và hệ điều hành mới nhưng **không được quản lý/không có bằng chứng đủ tin** để tổ chức xác nhận compliance. Không nên coi “thiết bị có vẻ mới” là “compliant được chứng thực”.

~~~text
managed == true       không suy ra compliant == true
compliant == true     cần biết nguồn xác minh, policyVersion, độ mới
deviceId có mặt       không suy ra thiết bị đã được đăng ký
mfaVerified == true   không suy ra deviceHealthy == true
~~~

### 3.2. Posture và quyền cấp dữ liệu là hai tầng riêng

Một tài liệu **doc-81** ở project A thuộc tenant north. User có role **viewer** tại project B, thiết bị compliant. Người này vẫn **không được đọc doc-81** nếu không có grant hoặc cơ chế chia sẻ hợp lệ.

Tương tự, một user có role **tenant_admin** ở north không có quyền admin tại south chỉ vì đăng nhập bằng laptop chuẩn bảo mật.

Device posture là **điều kiện bổ sung** trên quyết định vốn đã cần đối chiếu principal, action, resource và tenant.

## 4. Trust boundary: không tin các tín hiệu do client tự khai

Một lỗi nghiêm trọng là coi header hoặc payload do trình duyệt gửi như kết quả kiểm tra thiết bị.

~~~http
POST /api/reports/report-17/export HTTP/1.1
Authorization: Bearer <access-token>
X-Device-Compliant: true
X-Device-Managed: true
X-Device-Id: corporate-laptop-123
~~~

**Các header trên có thể bị sửa tùy ý.** User-Agent, tên hệ điều hành do JavaScript tự gửi, phiên bản browser tự báo hoặc địa chỉ IP cũng không tự chứng minh thiết bị được quản lý và compliant.

Một mô hình đáng tin cậy cần:

1. **Thiết bị được nhận dạng theo cơ chế đăng ký/phát hành tin cậy**, chẳng hạn credential thiết bị, enrollment hoặc nền tảng posture được tích hợp.
2. **Nguồn đánh giá posture được xác thực**, có quyền phát hành tín hiệu cho thiết bị và tenant tương ứng.
3. **Tín hiệu có integrity, audience, thời hạn và scope rõ**, nếu được vận chuyển bằng signed assertion/token.
4. **Tín hiệu được ràng buộc với thiết bị/credential và phiên đang truy cập** theo khả năng kiến trúc. Tránh sao chép một assertion của thiết bị tốt sang request từ thiết bị khác.
5. **Thông tin còn đủ mới** và chưa bị thu hồi theo yêu cầu của action.
6. **PEP/PDP sử dụng kết quả có thẩm quyền**, không tin cờ boolean từ request công khai.

### 4.1. Mô hình luồng đánh giá

~~~mermaid
sequenceDiagram
    participant U as User + Device
    participant I as Identity / Session service
    participant E as PEP: API
    participant D as PDP
    participant P as PIP: Device posture
    participant R as Resource store

    U->>I: Xác thực user, chứng minh thiết bị nếu được yêu cầu
    I-->>U: Phiên được ràng buộc theo thiết kế
    U->>E: Yêu cầu action trên resource
    E->>E: Xác thực user/phiên, xác định action
    E->>R: Tra resource + tenant thật
    R-->>E: Metadata có thẩm quyền
    E->>D: principal, action, resource, context
    D->>P: Tra posture đã xác minh theo device/session binding
    P-->>D: Compliance, độ mới, policy version, rủi ro
    D-->>E: PERMIT/DENY/INDETERMINATE + obligations
    E->>E: Chặn hoặc thực thi nghĩa vụ và thao tác
    E-->>U: Kết quả API theo hợp đồng
~~~

Trong kiến trúc khác, PEP hoặc identity provider có thể tra posture trước rồi chuyển một **assertion đã được kiểm chứng** tới PDP. Cần quy định rõ **bên nào có quyền phát hành assertion** và PDP kiểm tra caller nào. Xác thực kết nối dịch vụ **không tự chứng minh** mọi thuộc tính mà dịch vụ khai trong payload đều đúng.

### 4.2. Assertion posture phải liên kết đúng đối tượng

Ví dụ định dạng dữ liệu **nội bộ minh họa**, không phải chuẩn chung của MDM hay JWT:

~~~json
{
  "issuer": "trusted-device-posture-service",
  "audience": "authorization-service",
  "deviceId": "dev-812",
  "tenantId": "north",
  "sessionBindingId": "sess-bind-27",
  "posture": {
    "managed": true,
    "compliant": true,
    "diskEncryptionEnabled": true,
    "endpointProtectionHealthy": true,
    "compromised": false
  },
  "evaluatedAt": "2026-11-28T09:58:00Z",
  "expiresAt": "2026-11-28T10:03:00Z",
  "compliancePolicyVersion": "device-policy-v7"
}
~~~

Dữ liệu này **chỉ đáng tin nếu được lấy từ kênh có thẩm quyền hoặc assertion có xác thực tính toàn vẹn và nguồn phát hành**. JSON tự thân không có chữ ký hoặc ràng buộc mật mã.

Kiểm tra cần gồm issuer, audience, chữ ký nếu dùng signed assertion, ID thiết bị, tenant, thời hạn, version và sự gắn kết với credential/phiên đang dùng. Nếu thiết kế chống phát lại yêu cầu nonce/challenge hoặc proof-of-possession, phải xác minh chúng ở tầng giao thức; chỉ so khớp **sessionBindingId** dạng chuỗi không thay thế được chứng minh mật mã.

## 5. Device posture trong ABAC và RBAC

Với RBAC, role binding xác định ứng viên permission:

~~~text
Principal: usr-42
Role: finance_exporter
Binding scope: tenant:north
Permission: invoice.export
~~~

ABAC thêm condition:

~~~text
PERMIT invoice.export IF
  principal.active == true
  AND principal có grant invoice.export đúng scope
  AND resource.tenantId == "north" từ nguồn đáng tin
  AND resource.exportFrozen == false
  AND context.mfaSatisfied == true
  AND device.isBoundToCurrentSession == true
  AND device.managed == true
  AND device.compliant == true
  AND device.evidenceFresh == true
~~~

**MFA và device posture phục vụ hai câu hỏi khác nhau.** MFA tăng mức bảo đảm xác thực user, nhưng không chứng minh máy đang dùng không bị xâm nhập. Một thiết bị compliant cũng không chứng minh ai đang dùng session hoặc tạo grant xuất dữ liệu.

Các điều kiện cùng được yêu cầu theo **AND**. Viết nhầm **role_exporter AND MFA OR compliant** có thể cho phép người không có grant chỉ vì compliant là true.

### 5.1. Chính sách theo độ nhạy của action

| Action/resource | Ví dụ chính sách | Kết quả khi posture không đạt |
| --- | --- | --- |
| **article.read** trên nội dung đã xác minh public | Rule công khai riêng, có thể không yêu cầu enrolled device | Có thể tiếp tục nếu rule public đủ điều kiện |
| **document.read** nội bộ | Membership + object permission + posture phù hợp | DENY hoặc điều hướng thiết bị đáp ứng yêu cầu |
| **document.download** nhạy cảm | Quyền download riêng + thiết bị managed/compliant/fresh | DENY |
| **invoice.export** | Grant đúng tenant + MFA + posture mức cao + no export hold | DENY |
| **document.delete** | Quyền xóa + trạng thái legalHold + posture theo policy | DENY nếu thiếu điều kiện cần |
| **policy.publish** | Quyền quản lý policy + MFA mạnh + thiết bị đáp ứng yêu cầu chặt | DENY, có thể cần quy trình phê duyệt |
| **health-check công khai** | Quy tắc hệ thống/public riêng | Không phụ thuộc posture user nếu không có dữ liệu bảo vệ |

Bảng là **mẫu thiết kế**, không phải chuẩn bắt buộc. Với API lưu dữ liệu bí mật, một thao tác “read” vẫn có thể cần posture nghiêm ngặt hơn một thao tác “write” không nhạy cảm.

Không chuyển từ **DENY do thiếu quyền object** sang **PERMIT chỉ vì thiết bị tốt**.

## 6. Device posture bị thiếu, cũ hoặc không hợp lệ

Trong đánh giá an toàn, phải phân biệt **không đạt** với **không thể xác định**:

| Trạng thái | Diễn giải | Hướng xử lý thao tác bảo vệ |
| --- | --- | --- |
| Posture đạt, bằng chứng được xác minh và đủ mới | Điều kiện thiết bị được thỏa | Vẫn cần RBAC/ABAC/resource permission |
| Device compliant=false từ nguồn tin cậy | Không đạt điều kiện | DENY theo policy |
| Thiết bị chưa enroll với action yêu cầu managed | Không đủ điều kiện managed | DENY hoặc hướng dẫn đăng ký thiết bị |
| Không truy vấn được posture vì PIP timeout | Không biết trạng thái | INDETERMINATE; PEP fail closed |
| Assertion hết hạn hoặc sai audience | Không có bằng chứng hợp lệ | Từ chối; không coi là compliant |
| Assertion thuộc device A nhưng request từ device B | Sai binding, nguy cơ phát lại | Từ chối và ghi cảnh báo |
| Báo cáo compliant từ chính request body | Không phải nguồn tin cậy | Bỏ qua; không dùng để cấp quyền |
| Bằng chứng có policy version không còn được chấp nhận | Đánh giá theo tiêu chí cũ | Từ chối hoặc đánh giá lại |
| EDR disconnected nhưng trường compliant còn true trong cache | Có nguy cơ trạng thái cũ | Theo quy định freshness/risk; không tự kéo dài vô hạn |
| Device bị báo compromised từ nguồn tin cậy | Tín hiệu nguy cơ cao | DENY cho action được bảo vệ, áp dụng quy trình phản ứng |

**Unknown không phải true.** Một lỗi thường gặp là điều kiện **device.isCompromised !== true** rồi mặc nhiên cho phép khi trường này undefined. Với action nhạy cảm, an toàn hơn là yêu cầu một trạng thái **known good** có nguồn và thời hạn cụ thể.

### 6.1. Thế nào là đủ mới?

Posture được đánh giá ở thời điểm **t0**, request đến vào **t1**. Khoảng **t1 - t0** phải nằm trong giới hạn mà chính sách chấp nhận. Giới hạn có thể khác nhau theo action:

- Một số tác vụ rủi ro thấp có thể chấp nhận dữ liệu trễ hơn.
- Xuất dữ liệu nhạy cảm hoặc thay policy có thể đòi tín hiệu mới hơn.
- Khi có sự kiện **device lost, unenrolled, compromised, credential revoked**, hệ thống cần cơ chế invalidation/kiểm tra lại tương ứng.

**Ví dụ TTL vài phút chỉ mang tính minh họa**, không phải quy định chung. TTL ngắn vẫn không bảo đảm thu hồi tức thì nếu cache không nhận được trạng thái thay đổi. Với yêu cầu rất nghiêm ngặt, cần cơ chế kiểm chứng online hoặc version/epoch và cam kết nhất quán rõ.

## 7. Người dùng và thiết bị không thể dùng thay nhau

Một tổ chức thường gặp hai loại identity:

- **User principal:** người yêu cầu, được xác thực theo chính sách đăng nhập.
- **Device/workload identity:** thiết bị hoặc dịch vụ đang cung cấp đường truy cập và bằng chứng liên quan.

Những câu sau **khác nhau**:

~~~text
User usr-42 đăng nhập thành công.
Device dev-812 được đăng ký với tenant north.
Phiên của usr-42 được chứng minh đang dùng dev-812.
Device dev-812 đáp ứng compliance policy v7 tại thời điểm t0.
Usr-42 có permission export report-17 tại thời điểm t1.
~~~

Một hệ thống an toàn không được tự suy ra câu cuối từ bốn câu đầu, cũng không suy từ user authentication thành posture thành công.

### 7.1. BYOD, unmanaged và privacy

Với thiết bị cá nhân, tổ chức có thể không được phép hoặc không có khả năng thu thập nhiều tín hiệu EDR/MDM. Quy trình nên minh bạch:

1. Action nào yêu cầu thiết bị được quản lý.
2. Có phương án truy cập thay thế nào được phê duyệt, ví dụ môi trường làm việc được quản lý hoặc chỉ đọc dữ liệu ít nhạy cảm.
3. Những thông tin thiết bị nào được thu thập và lưu bao lâu.
4. Phải làm gì khi device không đáp ứng hoặc người dùng từ chối enrolment.

Không được hạ chính sách từ **require managed device** thành **allow** chỉ vì một browser không hỗ trợ phép kiểm tra; đó là thay đổi quyền cần được phê duyệt rõ.

### 7.2. Device posture không áp dụng nguyên xi cho mọi principal

Một worker backend sử dụng **service principal** thường không có laptop người dùng. Với workload như vậy, có thể sử dụng **workload identity, image integrity, runtime attestation hoặc policy cho môi trường triển khai** thay cho posture của thiết bị người dùng. Đây là lớp điều kiện được thiết kế riêng, **không được mặc định gán deviceCompliant=true cho service**.

Nếu worker làm thay người dùng, vẫn phải xác minh cả **actor service, effective principal và delegated scope**; quyền kỹ thuật rộng của worker không tự cho phép làm việc trái grant của user.

## 8. Ràng buộc posture với đúng tenant và object

Giả sử user có role **editor** tại project-7 của tenant north, nhưng request nhắm document ở tenant south. Thiết bị corporate laptop hoàn toàn compliant.

~~~text
user role: editor @ north/project-7
device posture: managed=true, compliant=true
resource: south/document-99

Decision: DENY
Reason: không có quyền/scope hợp lệ trên resource của south
~~~

**Device posture không giải quyết BOLA/IDOR** nếu PEP/PDP vẫn lấy tenantId từ URL mà không xác minh resource thật. Kiểm tra posture phải được **kết hợp**, không thay thế kiểm tra object-level.

Một assertion posture gắn tenant north có thể là bằng chứng phù hợp cho một tổ chức; không tự được dùng tại tenant south nếu quy tắc trust/federation khác nhau.

### 8.1. Context được dùng xuyên request

Với API list, bulk export hoặc tải tập tài liệu, mỗi tài nguyên phải được lọc theo quyền và tenant đúng. Một lần chứng minh posture tốt có thể là điều kiện chung của request, nhưng **không biến nó thành quyền đọc mọi item**.

Nếu batch chứa doc-A thuộc north và doc-B thuộc south, cần policy quyết định **từ chối toàn bộ** hoặc **xử lý phần hợp lệ**, không silently xuất doc-B chỉ vì device được quản lý.

## 9. Đổi posture giữa lúc request hoặc session đang tồn tại

Một thiết bị có thể đang compliant khi user đăng nhập nhưng về sau:

- EDR bị tắt hoặc phát hiện nguy cơ.
- Thiết bị bị unenroll khỏi MDM.
- Chính sách compliance thay đổi.
- Credential thiết bị bị thu hồi.
- Phiên/thiết bị bị đánh dấu lost hoặc stolen.
- Tài nguyên chuyển tenant, đổi classification hoặc quyền user bị revoke.

Vì vậy **xác minh posture tại login** không tự đủ cho mọi hành động trong phiên dài. Cần chọn điểm tái đánh giá theo rủi ro: mỗi request nhạy cảm, mỗi bước xuất dữ liệu, khi refresh session, khi có security event hoặc trong cửa sổ freshness được phê duyệt.

### 9.1. TOCTOU và công việc bất đồng bộ

Ví dụ job export được tạo khi device compliant. Trước khi worker chạy, quyền user bị thu hồi hoặc device bị báo compromised. Nếu policy yêu cầu trạng thái tại **thời điểm thực thi**, worker phải đánh giá lại quyền và những điều kiện posture thực sự còn áp dụng.

Không phải mọi job server-side đều nên kiểm tra “device của worker” giống browser user. Cần định nghĩa rõ job dựa vào **delegation đã chốt có hạn**, **posture của phiên yêu cầu ban đầu** hay **quyền hiện hành tại lúc chạy**. Nếu dữ liệu hết hạn hoặc không thể xác minh và thao tác vẫn được bảo vệ, phải fail closed.

Với mutation trực tiếp, một PERMIT tại t0 chưa đủ nếu trạng thái resource/quyền có thể thay đổi trước commit. Dùng transaction, conditional update, versioning hoặc cơ chế đồng bộ khác theo bảo đảm đã đặt; **gọi PDP nhiều lần mà không xử lý race chưa giải quyết TOCTOU**.

## 10. Ví dụ TypeScript: kiểm tra device posture như một điều kiện bổ sung

Ví dụ sau mô tả một **policy evaluator minh họa** cho tài liệu thuộc tenant và project. Nó tách **quyền theo đối tượng** khỏi **điều kiện thiết bị**:

- Phải có principal active, membership đúng tenant và grant bao phủ action/resource.
- Một grant DENY tường minh thắng ALLOW theo mô hình **deny-overrides** được chọn.
- Đọc tài liệu **public** có grant hợp lệ có thể không cần posture thiết bị doanh nghiệp. Tài liệu public ở đây **không mặc nhiên cho anonymous**; muốn có public access thực sự phải tạo policy riêng.
- Đọc tài liệu internal/restricted và các action download/delete yêu cầu thiết bị managed, compliant, encrypted, không bị đánh dấu compromised và posture còn hiệu lực.
- Download/delete còn yêu cầu EDR đạt chuẩn và MFA được kiểm chứng.
- Delete bị chặn khi legal hold đang có hiệu lực.
- Khi **không có grant**, kết quả không được PERMIT; khi **nguồn dữ liệu bắt buộc không khả dụng**, kết quả là INDETERMINATE và PEP sẽ chặn.

### 10.1. Mô hình thuộc tính và quyết định

~~~typescript
type Action = "document.read" | "document.download" | "document.delete";
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Evidence<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: "public" | "internal" | "restricted";
  legalHold: boolean;
  deleted: boolean;
  version: number;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type Grant = {
  principalId: string;
  tenantId: string;
  action: Action;
  scopeType: "project" | "document";
  scopeId: string;
  effect: "ALLOW" | "DENY";
  active: boolean;
  expiresAtMs: number | null;
};

type VerifiedPosture = {
  // Do adapter PIP đã xác thực/validate tạo ra, KHÔNG từ client JSON thô.
  deviceId: string;
  tenantId: string;
  boundToCurrentSession: boolean;
  managed: boolean;
  compliant: boolean;
  diskEncrypted: boolean;
  edrHealthy: boolean;
  compromised: boolean;
  evaluatedAtMs: number;
  validUntilMs: number;
  compliancePolicyVersion: string;
};

type Context = {
  nowMs: number;
  mfa: Evidence<boolean>;
  device: Evidence<VerifiedPosture | null>;
  requiredDevicePolicyVersion: string;
  maxDeviceEvidenceAgeMs: number;
};

type Input = {
  principal: Principal;
  action: Action;
  resource: Evidence<Resource | null>;
  membership: Evidence<Membership | null>;
  grants: Evidence<readonly Grant[]>;
  context: Context;
};

function grantCovers(
  grant: Grant,
  action: Action,
  resource: Resource,
  principal: Principal,
  nowMs: number
): boolean {
  if (!grant.active) return false;
  if (grant.principalId !== principal.id) return false;
  if (grant.action !== action || grant.tenantId !== resource.tenantId) {
    return false;
  }
  if (grant.expiresAtMs !== null && grant.expiresAtMs <= nowMs) {
    return false;
  }
  return (
    (grant.scopeType === "project" && grant.scopeId === resource.projectId)
    || (grant.scopeType === "document" && grant.scopeId === resource.id)
  );
}

function evaluateAccess(input: Input): Decision {
  const { principal, action, context } = input;
  if (!principal.active) return "DENY";
  if (!Number.isFinite(context.nowMs)) return "INDETERMINATE";

  if (
    input.resource.kind === "unavailable" ||
    input.membership.kind === "unavailable" ||
    input.grants.kind === "unavailable"
  ) {
    return "INDETERMINATE";
  }

  const resource = input.resource.value;
  if (resource === null || resource.deleted) return "DENY";
  if (resource.tenantId !== principal.activeTenantId) return "DENY";

  const membership = input.membership.value;
  if (
    membership === null ||
    !membership.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== resource.tenantId
  ) {
    return "DENY";
  }

  const applicable = input.grants.value.filter(grant =>
    grantCovers(grant, action, resource, principal, context.nowMs)
  );

  if (applicable.some(grant => grant.effect === "DENY")) return "DENY";
  if (!applicable.some(grant => grant.effect === "ALLOW")) {
    return "NOT_APPLICABLE";
  }

  if (action === "document.delete" && resource.legalHold) return "DENY";

  const needsTrustedDevice =
    action !== "document.read" || resource.classification !== "public";

  if (needsTrustedDevice) {
    if (context.device.kind === "unavailable") return "INDETERMINATE";
    const device = context.device.value;

    if (device === null) return "DENY";
    if (
      !device.boundToCurrentSession ||
      !device.managed ||
      !device.compliant ||
      !device.diskEncrypted ||
      device.compromised ||
      device.tenantId !== resource.tenantId ||
      device.compliancePolicyVersion !== context.requiredDevicePolicyVersion
    ) {
      return "DENY";
    }

    const age = context.nowMs - device.evaluatedAtMs;
    if (
      !Number.isFinite(device.evaluatedAtMs) ||
      !Number.isFinite(device.validUntilMs) ||
      !Number.isFinite(context.maxDeviceEvidenceAgeMs) ||
      context.maxDeviceEvidenceAgeMs < 0 ||
      age < 0 ||
      age > context.maxDeviceEvidenceAgeMs ||
      context.nowMs >= device.validUntilMs
    ) {
      return "DENY"; // Không còn bằng chứng posture hợp lệ.
    }

    if (action !== "document.read" && !device.edrHealthy) {
      return "DENY";
    }
  }

  const needsMfa =
    action !== "document.read" || resource.classification === "restricted";

  if (needsMfa) {
    if (context.mfa.kind === "unavailable") return "INDETERMINATE";
    if (!context.mfa.value) return "DENY";
  }

  return "PERMIT";
}
~~~

Hàm trên là ví dụ học thuật: **Evidence.known** và **VerifiedPosture** chỉ đáng tin khi **adapter đã xác thực nguồn PIP/assertion, kiểm tra binding và validate schema runtime**. TypeScript không có khả năng tự kiểm tra chữ ký, attestation, MDM enrollment hoặc chứng chỉ thiết bị. Những bước đó bắt buộc ở đường tích hợp thật.

**Policy version** trong code chỉ kiểm tra bằng phép so sánh chuỗi với cấu hình yêu cầu. Trong production, hệ thống phải có quy trình đáng tin để phát hành **requiredDevicePolicyVersion** và xử lý policy update, rollback, grace period hoặc trạng thái chuyển tiếp theo quy tắc đã duyệt.

**Rule device.tenantId = resource.tenantId** là lựa chọn của mô hình minh họa. Trong hệ thống nhiều tenant có federation, một thiết bị có thể được xác nhận bởi tenant quản lý khác; nếu muốn chấp nhận phải có **trust mapping minh bạch và được phê duyệt**, không bỏ kiểm tra tenant một cách tùy ý.

### 10.2. Kết quả từ những tình huống cụ thể

| Điều kiện | Kết quả minh họa |
| --- | --- |
| Grant document.read trên tài liệu public, user active đúng tenant | Có thể PERMIT, không cần MDM theo policy ví dụ |
| Cùng user đọc internal với device managed/compliant/fresh | Có thể PERMIT nếu còn đủ mọi điều kiện |
| Đọc internal nhưng device không được quản lý | DENY |
| Đọc restricted có device tốt nhưng chưa MFA | DENY |
| Download với device compliant nhưng EDR unhealthy | DENY |
| Xóa tài liệu có legalHold | DENY dù device tốt |
| Device assertion bị gắn cho phiên khác | DENY |
| Posture hết hạn | DENY |
| PIP timeout khi cần posture | INDETERMINATE, PEP chặn |
| Thiếu grant cho resource | NOT_APPLICABLE, PEP chặn |
| Resource thuộc tenant south, grant ở north | DENY |
| Có grant DENY tường minh trùng action/resource | DENY |
| Client tự gửi header X-Device-Compliant=true | Không thay đổi dữ liệu posture đáng tin |

### 10.3. Thực thi quyết định tại PEP

~~~typescript
type EnforcementOutcome = {
  allowed: boolean;
  reason: "authorized" | "not_authorized";
};

function enforce(decision: Decision): EnforcementOutcome {
  if (decision === "PERMIT") {
    return { allowed: true, reason: "authorized" };
  }
  return { allowed: false, reason: "not_authorized" };
}
~~~

Chỉ khi có **PERMIT hợp lệ gắn với đúng request** PEP mới được thực thi action. PEP còn phải kiểm tra các **obligation** bắt buộc, ví dụ redaction/watermark hoặc hạn chế tải, nếu policy có trả về.

**Đừng viết logic “decision khác DENY thì cho phép”.** Cách đó biến NOT_APPLICABLE và INDETERMINATE thành quyền truy cập.

## 11. Thiết kế chính sách posture theo rủi ro và độ nhạy

Một quy trình thiết kế tốt không bắt đầu bằng một checkbox **require compliant device** cho mọi tài nguyên, mà bắt đầu từ **threat model, tài sản và hành động**.

### Bước 1 — Phân loại hành động và dữ liệu

Xác định các action: public read, internal read, download, export, write, delete, policy change và grant management. Cùng một tài nguyên có thể cần các điều kiện khác nhau giữa **read** và **export**.

### Bước 2 — Chỉ định nguồn posture có thẩm quyền

Mỗi thuộc tính cần có hệ thống sở hữu và mức đảm bảo:

| Thuộc tính | Nguồn có thể dùng | Điều cần xác minh |
| --- | --- | --- |
| Device enrollment | MDM/UEM hoặc danh sách identity device | Đã đăng ký, chưa revoke, đúng tenant/scope |
| Compliance result | Engine compliance của MDM/UEM | Bộ policy, phiên bản và thời gian đánh giá |
| EDR health | Endpoint protection/EDR service | Agent, timestamp, trạng thái và định nghĩa healthy |
| Device credential | PKI/workload/device identity | Chain, audience, revocation và binding |
| Hardware evidence | Attestation verifier có thẩm quyền | Nonce/challenge, platform support, phạm vi attestation |
| Session MFA | Identity/session service | Thời hạn và mức bảo đảm, không lấy từ header |
| Resource sensitivity | Database/PIP | Classification, tenant, owner, legal hold |

Không có nguồn hợp lệ cho một điều kiện bắt buộc thì chính sách **không thể tạo PERMIT đáng tin**; cần xây nguồn tin cậy, thiết kế truy cập khác hoặc từ chối action đó.

### Bước 3 — Định nghĩa rõ policy outcome

Ví dụ quy tắc:

~~~yaml
# Cấu hình minh họa, không phải cú pháp chính thức của một engine.
id: allow-internal-document-download-v2
target:
  action: document.download
  resourceType: document
effect: PERMIT
condition:
  all:
    - hasGrantInResourceScope: true
    - sameVerifiedTenant: true
    - principalActive: true
    - sessionMfaSatisfied: true
    - deviceBoundToSession: true
    - deviceManaged: true
    - deviceCompliant: true
    - deviceDiskEncrypted: true
    - deviceEdrHealthy: true
    - deviceNotFlaggedCompromised: true
    - deviceEvidenceFresh: true
    - acceptedDevicePolicyVersion: true
obligations:
  - securityAudit: required
~~~

Bản policy chỉ được PERMIT khi **mọi condition bắt buộc** đều có bằng chứng đáng tin. Những điều kiện ngoài posture như **đúng object, đúng tenant, grant hợp lệ và principal active** không được bỏ qua vì đã kiểm tra thiết bị.

### Bước 4 — Định nghĩa hành vi khi không đạt

Hệ thống có thể:

- Từ chối action nhạy cảm (403/404 phù hợp).
- Báo thiết bị chưa đáp ứng, đưa ra hướng dẫn khắc phục **không tiết lộ metadata của tài nguyên người dùng không có quyền xem**.
- Cho phép một workflow truy cập hạn chế đã được thiết kế độc lập, chẳng hạn chỉ xem projection công khai hoặc qua môi trường được quản lý.
- Trả lỗi tạm thời phù hợp khi nguồn posture không sẵn sàng, nhưng vẫn **không thực thi action**.

**Step-up MFA chỉ giải quyết yếu tố xác thực, không tự sửa EDR hoặc mã hóa ổ đĩa.** Không chuyển condition thiếu device compliance sang MFA như một “đường tắt” trừ khi đây là chính sách thay thế rõ ràng đã qua đánh giá rủi ro.

### Bước 5 — Rà soát và phát hành policy

PAP phải quản lý quyền cập nhật chính sách, version, người phê duyệt, kiểm thử và rollback. Cần theo dõi tác động tới user BYOD, service principal, hệ điều hành được hỗ trợ, sự cố false positive và khối lượng ticket hỗ trợ, nhưng không vì tiện vận hành mà âm thầm bỏ điều kiện bảo vệ dữ liệu nhạy cảm.

## 12. Token, cache và revocation của device posture

Một identity provider có thể phát token mang claim như **deviceCompliant=true**. Claim được ký hợp lệ chưa chứng minh thiết bị **vẫn** compliant sau nhiều giờ, hoặc token đó đang được sử dụng từ đúng thiết bị nếu thiếu cơ chế binding.

| Cơ chế | Giá trị | Giới hạn |
| --- | --- | --- |
| Claim posture trong token | Giảm lần gọi posture service | Có thể cũ tới lúc token hết hạn; phải kiểm tra issuer/audience/time |
| Tra posture online | Có tín hiệu gần hiện tại hơn | Phụ thuộc network, latency và PIP availability |
| Cache kết quả PDP | Giảm tải và độ trễ | PERMIT cũ có thể còn sau device revoked |
| Device/session version epoch | Hỗ trợ phát hiện trạng thái thay đổi | Cần phân phối version đến mọi PEP/PDP đúng SLA |
| Event invalidation | Phản ứng với lost/unenrolled/compromised | Cần retry/reconciliation khi event trễ hoặc mất |
| Credential revoke | Chặn chứng minh danh tính thiết bị bị thu hồi | Không tự thu hồi grant user ở mọi nơi |

### 12.1. Cache key phải chứa context ảnh hưởng tới quyền

~~~text
KHÔNG AN TOÀN:
  cache[documentId] = PERMIT

CẦN RÀNG BUỘC:
  cache[principalId, action, resourceId, tenantId,
        resourceVersion, policyVersion, deviceId,
        devicePostureVersion, authnLevel, sessionBinding,
        authorizationEpoch] = decision
~~~

Đây là **các nhóm trường cần suy xét**, không phải một cấu trúc cache key duy nhất cho mọi hệ thống. Nếu posture hoặc MFA không ảnh hưởng đến một action, có thể không cần chúng trong key; ngược lại, thiếu một điều kiện ảnh hưởng tới policy sẽ tạo tái sử dụng quyết định sai.

**Cache key đúng chưa đủ**: khi thiết bị bị đánh dấu compromised, cần invalidation/TTL hoặc online check tương ứng với rủi ro. Đối với export/delete/grant management, có thể chọn kiểm tra mới trước khi thực thi.

### 12.2. Phản ứng khi thiết bị mất hoặc không còn đáp ứng

Một kịch bản thường gặp:

1. Device dev-812 được chứng nhận compliant lúc 09:58.
2. Lúc 10:00 thiết bị bị báo **lost** hoặc credential bị revoke.
3. Một PEP vẫn có kết quả PERMIT được cache.
4. Lúc 10:01 có request download nhạy cảm.

Nếu yêu cầu bảo mật buộc chặn ngay sau sự kiện revoke, hệ thống phải có cơ chế **không dùng PERMIT cache cũ**. Nếu chỉ có TTL và propagation delay, phải xác định và công bố **cửa sổ rủi ro còn lại**, không khẳng định đã thu hồi tức thời.

## 13. Audit, phát hiện và quyền riêng tư

Một security audit cho quyết định posture nên giúp trả lời:

- Ai là principal; có actor service và effective user riêng không?
- Action nào, resource/tenant thật nào đã được yêu cầu?
- Posture được xác minh từ **nguồn nào** theo policy version nào?
- Điều kiện nào không đạt: untrusted_device, stale_posture, missing_mfa, device_unhealthy, grant_missing hay cross_tenant?
- PDP đưa ra quyết định gì và PEP đã thực thi ra sao?
- Quyết định có được áp dụng đúng phiên/resource và action không?

Ví dụ:

~~~json
{
  "requestId": "req-628",
  "actorPrincipalId": "usr-42",
  "action": "document.download",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "deviceReference": "pseudonymous-dev-812",
  "devicePostureSource": "trusted-device-posture-service",
  "devicePolicyVersion": "device-policy-v7",
  "deviceEvidenceAgeSeconds": 75,
  "policyVersion": "authz-policy-v19",
  "authorizationDecision": "DENY",
  "reason": "device_edr_unhealthy",
  "enforcementOutcome": "blocked"
}
~~~

**Dùng reference/pseudonymous ID phù hợp**, không ghi serial number, định danh phần cứng không cần thiết, địa điểm chi tiết, telemetry EDR thô, lịch sử duyệt web hoặc nội dung tài liệu để chỉ chứng minh một condition. Log phải có quyền đọc/retention theo nhu cầu pháp lý và nghiệp vụ, tách theo tenant khi phù hợp.

### 13.1. Những tín hiệu đáng cảnh báo

| Tín hiệu | Điều cần điều tra |
| --- | --- |
| Nhiều request download bị chặn vì device mất compliance | Sự cố rollout, thiết bị mất an toàn hoặc false positive |
| Một session đổi liên tục giữa nhiều deviceId | Token/cookie bị chia sẻ, lỗi binding hoặc môi trường proxy |
| Assertion posture sai audience/issuer | Cấu hình tích hợp sai hoặc giả mạo |
| Tỷ lệ posture PIP timeout tăng | Sự cố dependency hoặc nguy cơ bị gây quá tải |
| Access nhạy cảm vẫn committed sau posture DENY | Bypass PEP hoặc audit sai, cần ưu tiên cao |
| Có quyền admin/role mới rồi export lớn từ unmanaged device | Sai cấu hình policy hoặc hoạt động bất thường |
| Thiết bị revoked vẫn tiếp tục tạo PERMIT | Cache/token/sự kiện revoke không có hiệu lực đúng yêu cầu |

Cảnh báo **không tự chứng minh hành vi tấn công**; cần ghép theo principal, action, resource, tenant, traceId, policy version và kết quả thực thi. Tránh biến số lượng lỗi posture thành phán đoán về người dùng.

## 14. Ma trận kiểm thử device posture

Chuẩn bị tenant **north/south**, user **usr-42** có quyền đọc tài liệu internal ở north và không có quyền ở south; một device managed/compliant, một device unmanaged, một device bị revoke và một posture service giả lập lỗi.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| User đúng quyền, internal document, posture hợp lệ và mới | Có thể PERMIT nếu điều kiện khác thỏa |
| User không có grant nhưng device compliant | Không PERMIT |
| User có grant ở north, resource thuộc south | DENY |
| Client sửa X-Device-Compliant thành true | Không tăng quyền |
| Device managed nhưng compliant=false | DENY với action đòi compliant |
| Device compliant nhưng diskEncryptionEnabled=false | DENY nếu mã hóa bắt buộc |
| Device compliant nhưng EDR unhealthy cho download | DENY |
| Posture bị gắn device A, request từ device B | DENY, có audit binding mismatch |
| Posture assertion sai issuer/audience hoặc không xác thực chữ ký | Không sử dụng làm bằng chứng ALLOW |
| Assertion hết hạn | DENY/fail closed |
| Posture đánh giá trong tương lai bất thường | Không chấp nhận bằng chứng không nhất quán |
| PIP trả device bị compromised | DENY |
| PIP timeout | INDETERMINATE và PEP chặn |
| Thiết bị thiếu tính năng hardware attestation | Theo policy rủi ro/nền tảng; không tự tạo attested=true |
| User có MFA nhưng device không đạt compliance | Không tự cho phép bởi MFA |
| User dùng device tốt nhưng thiếu MFA cho restricted document | DENY |
| Device BYOD chưa enrolled cố download nhạy cảm | DENY theo policy managed device |
| Policy public read được định nghĩa riêng | Chỉ cho phép trong phạm vi public đã xác minh |
| Device được unenroll khi session còn hạn | Đánh giá lại/invalidate theo yêu cầu revoke, không tin permit cũ ngoài SLA |
| Role/grant bị revoke khi posture vẫn tốt | Không PERMIT chỉ nhờ thiết bị |
| Resource chuyển tenant sau khi PDP kiểm tra | Không thực thi theo tenant/resource version cũ |
| Batch chứa document của hai tenant | Chặn phần không có quyền theo chính sách atomic/partial đã công bố |
| Worker có service principal quyền rộng thay user | Không vượt delegated scope; workload policy riêng |
| Audit query từ tenant north đọc log của south | Server DENY nếu không được ủy quyền |
| PDP trả PERMIT nhưng obligation không thể thực hiện | PEP không cho phép ngoài điều kiện bắt buộc |

Test phải chạy ở **API/PEP và đường dữ liệu thực**. Giao diện ẩn nút download không chứng minh quyền đã được chặn. Cần thử download URL, GraphQL, batch, background job, webhook và file storage nếu sản phẩm có những đường đó.

## 15. Bài tập tình huống: laptop đạt chuẩn nhưng quyền vẫn không hợp lệ

**Bối cảnh:** Một nền tảng SaaS có tenant **atlas** và **nova**.

- Minh có role **finance_exporter** ở atlas, chỉ có **viewer** ở nova.
- Laptop **dev-12** thuộc MDM atlas, compliance policy v7, mã hóa bật và EDR healthy.
- Máy cá nhân **dev-77** chưa được quản lý nhưng user có MFA.
- Báo cáo **report-A** thuộc atlas, internal; **report-B** thuộc nova, restricted.
- Báo cáo export yêu cầu grant đúng tenant/object, MFA, device managed/compliant/fresh và EDR healthy.
- Lúc 10:00, hệ thống posture phát hiện dev-12 bị unenroll. Một API gateway vẫn có PERMIT cache từ 09:58.
- User gửi request export report-B nhưng đặt header tenantId=atlas.
- Một job export report-A đã được queue trước khi posture thay đổi.

**Câu hỏi:**

1. Minh có thể export report-A từ dev-12 trước thời điểm bị unenroll nếu có MFA và grant phù hợp không?
2. Minh có thể export report-B từ dev-12 chỉ vì device compliant không?
3. Nếu gửi X-Tenant-Id: atlas để export report-B, điều gì phải được kiểm chứng?
4. Minh có thể export report-A bằng dev-77 chỉ vì đã MFA không?
5. Với dev-12 đã unenroll, tại sao PERMIT cache từ 09:58 có thể gây rủi ro?
6. Một header X-Device-Compliant: true có thể thay posture service không?
7. Nếu posture service timeout, PEP nên trả PERMIT hay chặn?
8. Job export report-A nên dùng posture của thời điểm enqueue hay thời điểm chạy?
9. Audit cần ghi các trường nào để chứng minh đúng nguyên nhân chặn?
10. Nếu policy mới yêu cầu attestation mà một nền tảng chưa hỗ trợ, tổ chức nên giải quyết ra sao?

**Gợi ý lời giải:**

1. **Có thể PERMIT** nếu quyền object/tenant, MFA, posture và các điều kiện khác đều thỏa vào thời điểm policy yêu cầu.
2. **Không.** Device posture không cấp quyền export trong tenant nova. Role viewer của Minh không thay thành finance_exporter.
3. Phải tải tenant thực của report-B là nova từ nguồn có thẩm quyền, không dùng header tự khai.
4. **Không** theo policy bắt buộc managed/compliant. MFA không thay thế chứng cứ device.
5. Quyết định cũ có thể vượt trạng thái đã revoke; cần invalidation/version, online check hoặc TTL theo cam kết độ trễ. Không khẳng định thu hồi tức thời nếu gateway vẫn chấp nhận.
6. **Không.** Header public do client tự sửa được; bằng chứng phải từ dịch vụ/posture assertion tin cậy, đúng binding và còn hạn.
7. **Fail closed** khi thiếu trạng thái bắt buộc. Có thể trả 503 để thể hiện sự cố nhưng không thực thi export.
8. Phụ thuộc chính sách: nếu yêu cầu trạng thái khi thực thi, worker đánh giá lại; nếu có delegated authorization chốt trước, phải thiết kế rõ scope, expiry và revoke. Không tự tái sử dụng PERMIT vô hạn.
9. Ghi principal/actor, action, resource/tenant thực, device reference, issuer/source, posture version/age, policy version, requestId, reason, decision và enforcement outcome, không log bí mật.
10. Có thể chọn phương án truy cập hạn chế hoặc thiết bị/nền tảng được hỗ trợ theo quy trình rủi ro đã duyệt; không tự gán attested=true để vượt policy.

## 16. Checklist triển khai device posture

- [ ] Xác định rõ action/resource nào thực sự cần điều kiện device posture.
- [ ] Phân biệt user identity, device identity, MDM enrollment, compliance và attestation.
- [ ] Thiết bị compliant **không thay thế** grant RBAC/ABAC/object-level và tenant scope.
- [ ] Thuộc tính posture có nguồn, issuer/audience, binding, version và thời hạn hợp lệ.
- [ ] Không tin header, User-Agent hoặc body từ client để xác nhận managed/compliant.
- [ ] Thuộc tính thiếu/unavailable/expired hoặc sai binding không được biến thành true.
- [ ] Xác minh tenant và metadata thực của tài nguyên từ server/PIP.
- [ ] MFA, EDR, mã hóa và patch level chỉ được yêu cầu/diễn giải trong phạm vi policy hỗ trợ.
- [ ] PEP thực thi quyết định và obligation ở server cho tất cả đường truy cập.
- [ ] Cache/token/session được ràng buộc với context và cơ chế revoke/freshness đã định.
- [ ] BYOD và workload/service principal có mô hình điều kiện phù hợp, không mặc định bypass.
- [ ] Job bất đồng bộ và mutation xử lý rõ quyền tại thời điểm thực thi.
- [ ] Audit tối thiểu, bảo vệ quyền riêng tư và có chỉ số phát hiện stale posture/bypass.
- [ ] Thử negative tests: sai tenant, thiếu grant, posture giả, PIP timeout, revoked device.
- [ ] Có quy trình khắc phục khi posture không đạt và vận hành khi dependency lỗi.

## Ghi nhớ

**Device posture là một thuộc tính ngữ cảnh bổ sung cho quyết định phân quyền, không phải một permission hay bằng chứng thiết bị hoàn toàn an toàn.** Một quyết định hợp lệ phải kiểm chứng **principal, action, resource, tenant, grant/scope và context**; thông tin quản lý, tuân thủ và tình trạng thiết bị cần có **nguồn tin cậy, ràng buộc với phiên/thiết bị, chính sách, độ mới và khả năng thu hồi**. Thiết bị đạt chuẩn không cấp quyền cho resource ngoài phạm vi; thiết bị không đạt hoặc trạng thái không thể xác minh phải bị xử lý theo **deny by default/fail closed** đối với action được bảo vệ. Bảo vệ ở server, kiểm tra lại khi trạng thái thay đổi, kiểm toán và kiểm thử BOLA/IDOR, cache/token và job là những bước không thể thiếu trong **context-aware access**.


