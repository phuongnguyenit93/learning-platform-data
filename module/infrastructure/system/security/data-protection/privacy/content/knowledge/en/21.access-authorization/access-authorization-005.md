# Tách quyền xem, sửa, xuất và xóa

Một nhân viên hỗ trợ được phép **xem** tên và email của học viên để trả lời yêu cầu đăng nhập. Nếu hệ thống dùng duy nhất vai trò `student_admin` cho mọi thao tác, nhân viên này có thể vô tình được phép **sửa** điểm, **xuất** toàn bộ danh sách học viên của trường hoặc **xóa** hồ sơ chứng chỉ. Ngược lại, một học viên có quyền yêu cầu xóa dữ liệu của mình không có nghĩa người đó có thể gọi thẳng lệnh xóa mọi bản ghi, bao gồm dữ liệu của người khác hoặc các dữ liệu cần giữ theo điều kiện pháp luật.

Bài thuộc chương **Truy cập và ủy quyền** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Chủ đề **tách quyền xem, sửa, xuất và xóa** (*action-level authorization / separation of privileges*) xem việc tiếp cận dữ liệu cá nhân là chuỗi quyết định theo **người thực hiện, hành động, tài nguyên, bản ghi, trường dữ liệu, mục đích, tenant, ngữ cảnh và vòng đời**. Đây là thành phần quan trọng của Privacy by Design, giới hạn mục đích, tối thiểu hóa, minh bạch, quản lý chia sẻ, lưu giữ/xóa dữ liệu, thực hiện quyền chủ thể và đánh giá tác động quyền riêng tư.

> **Nguyên tắc:** Quyền **xem** không kéo theo quyền **sửa**; quyền **sửa** không kéo theo quyền **xuất hàng loạt**; quyền **xuất** không kéo theo quyền **xóa**. Một người có thể được phép xem **một vài trường của một bản ghi trong một nhiệm vụ** nhưng bị từ chối bốn hành động tương tự trên bản ghi, tenant hoặc mục đích khác. **Mỗi hành động cần được cấp, thực thi và kiểm chứng độc lập.**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt rõ **xem, sửa, xuất, xóa** theo khả năng tác động đến tính bí mật, toàn vẹn, tính sẵn có, quyền của chủ thể và luồng dữ liệu.
2. Thiết kế ma trận quyền tối thiểu cho học viên, giảng viên, hỗ trợ, học vụ, phân tích, bảo mật, nhân sự phụ trách quyền riêng tư và tài khoản dịch vụ.
3. Kết hợp **RBAC**, **ABAC**, **ReBAC**, **scope theo tenant**, kiểm tra sở hữu đối tượng và **purpose binding** để tránh cấp quyền quá rộng.
4. Phân biệt **xác thực** (*authentication*), **ủy quyền** (*authorization*), **điều kiện pháp lý để xử lý** và **đồng ý** khi áp dụng.
5. Đặt điểm kiểm soát quyền tại API, service, query, job nền, data warehouse, object storage và nhà cung cấp; không dựa vào việc ẩn nút trên UI.
6. Thiết kế màn hình **xem tối thiểu**, luồng **sửa có đối chiếu**, **xuất có phạm vi/kiểm soát đầu ra**, **xóa qua workflow với trạng thái và ngoại lệ**.
7. Áp dụng **separation of duties**, phê duyệt hai người, quyền tạm thời và break-glass theo mức rủi ro.
8. Xây log kiểm toán đủ giải trình nhưng không sao chép nội dung cá nhân vào audit.
9. Kiểm thử lỗi BOLA/IDOR, BFLA, phân quyền theo trường, mass assignment, bulk export, cross-tenant, stale token, replay và restore.
10. Giải thích vì sao **một chủ thể có quyền yêu cầu xóa** khác với **quyền hệ thống thực thi thao tác DELETE**, và vì sao một lệnh xóa thành công chưa chứng minh đã xóa đúng phạm vi ở mọi đích.

## 2. Tại sao phải tách từng hành động?

Một khóa quyền chung như `can_manage_students=true` che giấu nhiều nguy cơ:

| Tác vụ người dùng cần | Quyền đúng mức | Nguy cơ khi cấp “quản lý tất cả” |
| --- | --- | --- |
| Hỗ trợ xác minh tài khoản | Xem một số trường, theo ticket và tenant | Sửa điểm hoặc xuất dữ liệu không cần |
| Giảng viên chấm bài | Xem bài lớp mình và sửa điểm trong thời hạn | Xem học viên trường khác hoặc xóa chứng chỉ |
| Học vụ cấp lại chứng chỉ | Xem hồ sơ và tạo yêu cầu sửa có kiểm soát | Sửa/xóa trực tiếp lịch sử đã cấp |
| Nhà phân tích xem xu hướng | Xem metric tổng hợp theo scope | Drill-down sang email, bài nộp hoặc xuất toàn kho |
| Chủ thể yêu cầu bản sao dữ liệu | Khởi tạo yêu cầu và nhận kết quả đã duyệt | Tự tải hồ sơ của người khác |
| Nhân sự privacy xử lý yêu cầu xóa | Phân loại/duyệt phạm vi yêu cầu | Có quyền DBA xóa mọi bảng |
| SRE khôi phục sự cố | Quyền hạ tầng tạm thời | Vô tình thay đổi nội dung hồ sơ nghiệp vụ |

Không tách quyền làm tăng **blast radius**: một tài khoản bị chiếm, một lỗi API hoặc một thao tác nhầm sẽ ảnh hưởng nhiều người hơn.

### 2.1. Bốn kiểu tác động

- **Xem** (*view/read*): làm lộ thông tin; một lượt xem cũng có thể xâm phạm quyền riêng tư dù không thay đổi dữ liệu.
- **Sửa** (*edit/update*): làm thay đổi tính đúng đắn của thông tin, điểm, quyền, trạng thái đồng ý hoặc kết quả học vụ.
- **Xuất** (*export/download/share*): đưa dữ liệu ra một ranh giới kiểm soát khác, có thể nhân bản hàng loạt và kéo theo nghĩa vụ bên nhận.
- **Xóa** (*delete/erase/destroy*): gây mất dữ liệu hoặc ngừng khả năng phục hồi; nếu thiếu kiểm soát có thể ảnh hưởng quyền chứng minh, lưu giữ và tính sẵn có.

Rủi ro không luôn tăng tuyến tính từ xem đến xóa: **xuất 100.000 hồ sơ** có thể gây hậu quả lớn hơn sửa một trường; xóa một bản ghi chưa chắc nghiêm trọng hơn **xem dữ liệu sức khỏe nhạy cảm**. Phân quyền phải xem **hành động × độ nhạy × phạm vi × hậu quả**.

## 3. Mô hình ủy quyền: ai làm gì trên dữ liệu nào vì sao?

Một quyết định cấp quyền cần tối thiểu:

```text
ALLOW only if:
  authenticated principal is trusted
  AND action is individually authorized
  AND object belongs to permitted tenant/scope
  AND requested fields/rows are permitted
  AND processing purpose is approved and applicable
  AND subject rights/restrictions and data lifecycle allow this use
  AND contextual checks or required approvals succeed
  OTHERWISE DENY
```

Đây là mô hình thiết kế, không phải một công thức thay thế luật. **Được cấp quyền kỹ thuật không tự có nghĩa hoạt động xử lý dữ liệu cá nhân là hợp pháp**. Một người có role `marketing_analyst` có thể bị chặn khi dùng bảng điểm cho quảng cáo dù nhóm IAM của người đó được gán một quyền đọc warehouse rộng.

### 3.1. Phân biệt các câu hỏi

| Thuật ngữ | Câu hỏi | Không nên nhầm với |
| --- | --- | --- |
| Authentication | “Bạn là ai?” | “Bạn có quyền sửa điểm không?” |
| Authorization | “Bạn được làm hành động này trên đối tượng này không?” | “Mục đích xử lý đã hợp lệ chưa?” |
| Purpose/lawful review | “Hoạt động dữ liệu theo mục đích này đủ điều kiện không?” | “Người gọi có quyền export không?” |
| Consent khi áp dụng | “Chủ thể đồng ý với phạm vi mục đích nào, còn hiệu lực không?” | “Người quản trị có quyền truy cập?” |
| Ownership/relationship | “Bạn có quan hệ nào với đối tượng?” | “Biết ID của đối tượng” |
| Workflow approval | “Thao tác rủi ro cao đã qua bước phê duyệt chưa?” | “JWT chứa chữ admin” |

Một hệ thống cần trả lời **tất cả câu hỏi liên quan**, thay vì dùng một checkbox hoặc một JWT role để quyết định mọi thứ.

## 4. Nguyên tắc pháp lý và thực hành tham chiếu

### 4.1. Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **01/01/2026**, là cơ sở để đánh giá hoạt động sử dụng dữ liệu cá nhân theo trường hợp:

- **Điều 4** quy định các quyền của chủ thể dữ liệu cá nhân, trong đó có những quyền liên quan biết, đồng ý, truy cập, chỉnh sửa, yêu cầu xóa theo điều kiện pháp luật.
- **Điều 9** quy định sự đồng ý khi là điều kiện áp dụng: chủ thể cần biết rõ phạm vi, mục đích, các bên và quyền liên quan; đồng ý phải rõ, cụ thể và theo từng mục đích; im lặng không là đồng ý.
- **Điều 18** đề cập hoạt động lưu trữ, truy cập, truy xuất và các hoạt động khác tác động tới dữ liệu cá nhân theo pháp luật, thỏa thuận và các quy định liên quan.
- **Điều 19** quy định những trường hợp xử lý không cần sự đồng ý theo điều kiện cụ thể. Không tự gán một mục đích vào ngoại lệ.
- **Điều 37** đặt trách nhiệm của các bên về biện pháp quản lý/kỹ thuật, quyết định mục đích, bảo đảm quyền chủ thể và ngăn chặn thu thập trái phép.

**Nghị định 356/2025/NĐ-CP** hướng dẫn thi hành Luật, có thể liên quan đến thực hiện quyền, tổ chức biện pháp bảo vệ và đánh giá tác động tùy hoạt động. **Luật không quy định trực tiếp một bảng RBAC 4 cột áp dụng cho mọi ứng dụng**; tách quyền là biện pháp kỹ thuật/quản trị giúp thực thi trách nhiệm theo mức rủi ro.

### 4.2. GDPR và chuẩn kỹ thuật

Theo **GDPR**, nếu có phạm vi áp dụng:

- **Điều 5(1)(b), (c), (e), (f)** liên quan giới hạn mục đích, tối thiểu hóa, lưu giữ và bảo mật.
- **Điều 5(2)** về trách nhiệm giải trình.
- **Điều 6/9** về căn cứ/điều kiện xử lý và dữ liệu đặc biệt.
- **Điều 25** về bảo vệ dữ liệu theo thiết kế và mặc định, trong đó khả năng truy cập phải được giới hạn theo từng mục đích.
- **Điều 32** về các biện pháp kỹ thuật/tổ chức phù hợp mức rủi ro, bảo đảm tính bí mật, toàn vẹn và khả dụng.
- **Điều 12–23** về thông tin và quyền chủ thể, với các điều kiện/ngoại lệ tương ứng.

**OWASP Authorization Cheat Sheet** khuyến nghị cấp quyền tối thiểu, **deny by default**, kiểm tra ủy quyền trên mọi request và thực thi ở backend. **OWASP API Security Top 10 — API1:2023 BOLA** cảnh báo nguy cơ dùng ID của đối tượng khác để đọc, sửa hoặc xóa tài nguyên. **NIST SP 800-53 Rev. 5** có các kiểm soát **AC-3** (access enforcement), **AC-5** (separation of duties), **AC-6** (least privilege).

**Phân biệt:** Luật Việt Nam và GDPR là khung pháp lý khác nhau; OWASP/NIST là hướng dẫn kiểm soát, không phải “giấy chứng nhận tuân thủ”. Mục tiêu của bài là chuyển yêu cầu bảo vệ quyền riêng tư thành các quyết định ủy quyền có thể kiểm thử.

## 5. Phân loại tài nguyên và độ nhạy trước khi cấp quyền

Tách hành động chỉ hiệu quả khi biết **cái gì được bảo vệ**.

| Nhóm dữ liệu/tài nguyên | Ví dụ | Cân nhắc khi cấp quyền |
| --- | --- | --- |
| Tài khoản cơ bản | Email, ID đăng nhập, trạng thái xác thực | Người dùng tự xem một phần; Support xem hạn chế |
| Hồ sơ liên hệ | Số điện thoại, địa chỉ, liên hệ khẩn cấp | Không mở cho mọi giảng viên |
| Ghi danh | Lớp, môn, khóa | Scope lớp/tenant và vai trò nghiệp vụ |
| Bài nộp cá nhân | File, nội dung tự do, metadata | Có thể chứa dữ liệu của nhiều người |
| Điểm/chứng chỉ | Điểm, lịch sử sửa, chứng nhận | Tính toàn vẹn và phê duyệt sửa cao |
| Consent/preferences | Lựa chọn theo mục đích, version, evidence | Không cho nhân viên tự bật thay chủ thể |
| Yêu cầu quyền | DSAR, trạng thái, xác minh và kết quả | Có thể chứa hồ sơ nhạy cảm, truy cập hẹp |
| Log/sự kiện | IP, ID, lỗi, event | Có thể vẫn là dữ liệu cá nhân |
| Báo cáo/warehouse | Raw, pseudonym, aggregate | Cấp theo độ định danh, mục đích và khả năng suy luận |
| Hồ sơ trẻ em/nhạy cảm | Dữ liệu học viên nhỏ tuổi hoặc sức khỏe | Phân quyền/bảo vệ bổ sung theo điều kiện áp dụng |
| Backup, key, crosswalk | Snapshot, khóa ánh xạ ID | Quyền hạ tầng không đồng nhất quyền nghiệp vụ |

**Một object có thể gồm nhiều mức dữ liệu.** Xem bản ghi học viên không có nghĩa xem được trường ghi chú sức khỏe hay ticket hỗ trợ; sửa tên hiển thị không có nghĩa sửa điểm; xuất bảng tổng hợp không có nghĩa xuất raw rows.

## 6. Ma trận hành động: xem, sửa, xuất, xóa

| Hành động | Đơn vị kiểm soát | Rủi ro chính | Yêu cầu kiểm tra tối thiểu |
| --- | --- | --- | --- |
| **VIEW** | Resource, record, field, row, tenant | Tiết lộ nội dung không phù hợp | Quan hệ với đối tượng, purpose, field projection |
| **EDIT** | Record, danh sách trường, phiên bản | Sai lệch dữ liệu, vượt thẩm quyền | Quyền update riêng, allowlist field, version/source-of-truth |
| **EXPORT** | Dataset, phạm vi rows/fields, format, recipient | Sao chép hàng loạt và mất kiểm soát downstream | Export privilege riêng, purpose, volume, approval khi cần, expiry |
| **DELETE** | Đối tượng, loại xóa, retention, destinations | Mất dữ liệu, xóa sai người, không đủ đích | Quyền riêng, scope, workflow, ngoại lệ, đối soát |

### 6.1. Một số quyền phụ không được gộp

- `VIEW_LIST` khác `VIEW_DETAIL` hoặc `VIEW_SENSITIVE_FIELD`.
- `EDIT_PROFILE` khác `EDIT_GRADE`, `EDIT_CONSENT` hay `EDIT_ROLE`.
- `EXPORT_AGGREGATE` khác `EXPORT_PERSONAL_ROWS` và `EXPORT_BULK`.
- `REQUEST_DELETE` khác `APPROVE_ERASURE`, `EXECUTE_ERASURE` và `PURGE_BACKUP`.
- `READ_AUDIT` khác `CHANGE_POLICY`; người sửa policy không nên mặc định sửa audit evidence.
- `DOWNLOAD_OWN_DATA` theo quy trình quyền chủ thể khác với export nội bộ danh sách toàn lớp.

Một hệ thống phức tạp có thể cần vài chục action IDs nhưng **không nên tạo quyền quá nhỏ vô nghĩa**. Hãy dựa trên rủi ro và nhiệm vụ thực, giữ tên quyền nhất quán, có owner và test.

## 7. Ma trận quyền theo vai trò của nền tảng học

Bảng dưới là **ví dụ thiết kế cần được đánh giá**, không phải phán quyết pháp lý. Dấu “✓” luôn đi kèm **tenant, lớp, loại dữ liệu và mục đích**.

| Vai trò | Xem | Sửa | Xuất | Xóa |
| --- | --- | --- | --- | --- |
| Học viên | Hồ sơ/bài/điểm của mình được phép xem | Một số trường cá nhân tự quản lý | Yêu cầu/tải bản sao của mình theo quy trình | Gửi yêu cầu, không thực thi xóa trực tiếp |
| Giảng viên | Bài nộp/tiến độ của lớp được phân công | Điểm trong quy trình/thời hạn | Báo cáo lớp được phép, không mặc định raw export | Không xóa hồ sơ chứng chỉ |
| Nhân viên hỗ trợ | Trường hạn chế theo ticket | Sửa một số trường với xác minh | Không mặc định; có quy trình riêng nếu cần | Tiếp nhận yêu cầu, không tự xóa |
| Học vụ | Hồ sơ khóa/chứng chỉ thuộc scope | Chỉnh sửa học vụ có audit/phê duyệt | Báo cáo được duyệt theo lớp/kỳ | Yêu cầu lưu giữ/xóa qua workflow |
| Nhà phân tích | Aggregate/pseudonym theo datamart được duyệt | Không sửa source of truth | Aggregate theo output policy | Không xóa hồ sơ vận hành |
| Marketing | Danh sách theo mục đích đã duyệt | Preference workflow có thẩm quyền giới hạn | Export được duyệt theo mục đích/căn cứ | Không xóa hồ sơ học tập |
| Privacy/DSAR handler | Hồ sơ cần thiết cho case đã xác minh | Điều phối yêu cầu sửa theo owner | Trả dữ liệu cho đúng chủ thể theo scope được xét | Phân loại/điều phối xóa, không DBA đặc quyền |
| Security/SRE | Log/metadata phục vụ nhiệm vụ | Hạ tầng/config được phép | Log tối thiểu khi ứng cứu có kiểm soát | Recovery/purge theo runbook, không sửa điểm |
| Data owner | Xem chỉ số và dữ liệu trong nhiệm vụ | Phê duyệt thay đổi theo quyền | Phê duyệt export theo chính sách | Duyệt retention/erasure theo quy trình |
| Tài khoản dịch vụ | Dataset tối thiểu cho chức năng | Chỉ bảng/trường cần thiết | Chỉ đích được duyệt | Chỉ thao tác lifecycle được giao |

### 7.1. Không gắn toàn bộ quyền vào một role “admin”

**Platform admin** quản lý hệ thống không tự đương nhiên cần đọc bài nộp, xem ghi chú sức khỏe, sửa điểm hoặc tải danh sách học viên. **Tenant admin** của trường A không được có quyền trên trường B. **Database admin** có khả năng kỹ thuật rộng cần lớp phòng vệ, giám sát và quy trình riêng; không nên xem đó là quyền nghiệp vụ thông thường.

## 8. RBAC, ABAC, ReBAC và nguyên tắc cấp quyền tối thiểu

### 8.1. RBAC — theo vai trò

RBAC dùng role để gán hành động cơ bản như `teacher:grade:edit` hoặc `support:profile:view_limited`. Ưu điểm là dễ quản trị nhóm chức năng; nhược điểm là role thường không chứa đủ **lớp nào, tenant nào, hồ sơ nào và mục đích nào**.

### 8.2. ABAC — theo thuộc tính

ABAC xem thuộc tính của người gọi, tài nguyên, môi trường và hành động:

```text
principal.role = "teacher"
principal.assignedClasses contains record.classId
principal.tenantId = record.tenantId
action = "grade.edit"
record.gradeStatus = "draft"
now is inside approved grading window
purposeId = "course_assessment"
=> grant edit of specific fields, not export/delete
```

Không gắn mọi thuộc tính vào một JWT lưu hàng tháng. Một số thuộc tính động như phân công giảng dạy, khóa tài khoản, quyền sau khi rút hoặc trạng thái hồ sơ phải được kiểm tra ở nguồn có hiệu lực.

### 8.3. ReBAC — theo quan hệ

ReBAC mô tả quan hệ: giảng viên **được phân công** lớp X; học viên **là chủ thể** hồ sơ Y; người đại diện **đã được xác minh thẩm quyền** theo trường hợp; nhân viên Support **được giao ticket** T. Có quan hệ chưa đủ nếu hành động vẫn vượt mục đích: giảng viên xem điểm trong lớp không tự được xuất số điện thoại toàn trường.

### 8.4. Kết hợp hợp lý

Một thiết kế thường kết hợp:

**RBAC xác định chức năng → ReBAC xác định quan hệ với đối tượng → ABAC xác định tenant, field, thời điểm, purpose và chính sách → workflow đánh giá tác vụ rủi ro cao.**

Cần **deny by default** nếu không tìm thấy policy rõ; không dùng “không có rule deny” để tự cho phép.

## 9. Tách *permission* khỏi *legal entitlement* và sự đồng ý

Trong hệ thống, có thể có:

- Nhân viên có quyền thao tác `export_personal_data` trên một số hồ sơ;
- Tổ chức **không đủ điều kiện xử lý** dữ liệu cho mục đích gửi cho đối tác mới;
- Chủ thể chỉ đồng ý nhận email của nền tảng, không đồng ý chia sẻ hồ sơ với công ty tuyển dụng;
- Dữ liệu có lệnh hạn chế xử lý liên quan;
- Bên xử lý chỉ được làm theo chỉ dẫn bên kiểm soát.

**Permission kỹ thuật không vượt những giới hạn đó.** Decision nên có hai lớp:

1. **Processing eligibility gate**: mục đích, điều kiện luật, data class, consent/rights khi áp dụng, retention, bên nhận.
2. **Actor authorization gate**: người/service đang thực hiện hành động trên bản ghi/trường nào với quyền gì và approval nào.

Lớp 1 PASS vẫn không cấp cho mọi nhân viên quyền xem hồ sơ. Lớp 2 PASS vẫn không hợp thức hóa một hoạt động xử lý trái mục đích. Nên có bằng chứng riêng cho cả hai.

## 10. Thiết kế luồng kiểm tra quyền tại backend

Một kiến trúc áp dụng *policy decision* và *policy enforcement*:

```mermaid
flowchart LR
    U["Người dùng / Dịch vụ"] --> API["API Gateway: xác thực"]
    API --> PEP["Policy Enforcement Point của service"]
    PEP --> PDP{"Policy Decision Point"}
    PDP --> PIP["Policy Information: role, tenant, relation, purpose, restriction"]
    PDP --> PAP["Approved Policy Registry"]
    PDP -->|"Deny"| ERR["403/404 theo quy tắc chống lộ thông tin"]
    PDP -->|"Allow với scope"| RES["Resource Query/Command"]
    RES --> DB[("DB / Object Store / Queue")]
    DB --> OUT["Projection / Export Job / Workflow có kiểm soát"]
    PEP --> AUD["Minimal Audit Evidence"]
    RES --> AUD
```

**PEP** phải thực thi kết luận; không chỉ gọi PDP để lấy kết quả rồi bỏ qua. **PDP** trả kết luận theo action, resource, tenant, purpose, yêu cầu/approval và thời điểm. **PIP** cung cấp thuộc tính từ nguồn tin cậy. **PAP** quản trị policy và version có người chịu trách nhiệm.

### 10.1. Kiểm tra tại từng lớp quan trọng

- **Gateway:** xác thực và giới hạn truy cập ban đầu; không đủ cho object-level authorization.
- **Application service:** kiểm tra action và record, field, tenant, purpose.
- **Database/object store:** least privilege, RLS/column privileges và giới hạn storage path.
- **Background workers:** kiểm tra lại scope trước thao tác thật, không tin blindly queue message.
- **Export/download endpoint:** kiểm tra job owner, kết quả đã duyệt, expiry, người nhận.
- **DSAR/lifecycle:** kiểm tra người yêu cầu, người phê duyệt, loại thao tác và mọi đích.

Một API chỉ dựa vào nút UI bị ẩn sẽ bị vượt qua bằng request trực tiếp. **Backend là nơi quyết định.**

## 11. Quyền xem: thu hẹp phạm vi và trường trả về

Quyền xem thường bị đánh giá thấp vì “không thay đổi dữ liệu”. Tuy nhiên xem thông tin nhạy cảm của đúng một người cũng có thể gây hậu quả.

**Các mức xem cần cân nhắc:**

- Xem **danh sách** kết quả tìm kiếm (chỉ ID/tên hiển thị và trường tối thiểu).
- Xem **chi tiết** hồ sơ thuộc scope.
- Xem **trường nhạy cảm** chỉ khi nhiệm vụ được duyệt.
- Xem dữ liệu qua **ảnh chụp, log, trace, dashboard, file** cũng cần kiểm soát.
- Xem bản ghi của mình theo tài khoản đã xác minh khác với xem bản ghi của người khác.

### 11.1. Tránh “mask ở frontend”

**Phản mẫu:** API trả `name, email, phone, homeAddress, healthNote` rồi frontend chỉ hiện `name, email`. Nội dung còn lại vẫn nằm trong JSON/network và có thể được đọc bởi người có DevTools.

**Cách phù hợp hơn:** API dựa trên policy để **project đúng trường** hoặc tách endpoint/DTO theo chức năng. Dữ liệu nhạy cảm không nên rời backend nếu người gọi không có quyền xem.

### 11.2. Search và listing cũng là đọc dữ liệu

Một endpoint `GET /students?email=...` có thể làm lộ việc một cá nhân tồn tại, thuộc lớp nào hoặc có tình trạng nào đó. Phải giới hạn bộ lọc, các trường kết quả, số lượng, phân trang, tenant và pattern probing. Không tự xem việc chỉ trả số lượng bản ghi là an toàn nếu truy vấn có thể suy ra cá nhân qua các lọc chồng lấp.

## 12. Quyền sửa: bảo vệ tính đúng đắn và trường có thẩm quyền

Quyền sửa cần rõ **trường nào được sửa, bởi ai, trong điều kiện nào, theo phiên bản nào**.

Ví dụ:

| Trường | Người có thể đề nghị sửa | Người/điểm phê duyệt | Quy tắc |
| --- | --- | --- | --- |
| Tên hiển thị | Chủ thể hoặc hỗ trợ theo quy trình | Backend xác minh/owner khi cần | Giới hạn trường, lưu trạng thái phù hợp |
| Email liên lạc | Chủ thể sau xác minh thích hợp | Quy trình tài khoản | Không lấy email mới làm bằng chứng quyền người khác |
| Điểm bài làm | Giảng viên của lớp hoặc học vụ | Theo quy tắc chấm, có thể cần reviewer | Không sửa sau khi khóa nếu chưa qua workflow |
| Tên trên chứng chỉ đã phát hành | Chủ thể yêu cầu đính chính | Bộ phận có thẩm quyền | Cấp lại/đính chính có chứng cứ |
| Consent tùy chọn | Chủ thể qua kênh hợp lệ | Consent service ghi bằng chứng | Nhân viên không tùy ý bật thay chủ thể |
| Role/tenant/ownership | Admin theo quy trình IAM | Phê duyệt bảo mật/quản trị | Không cho mass assignment tự tạo quyền |
| Retention/legal hold | Người quản trị có thẩm quyền | Governance/legal workflow | Không để user profile edit chạm vào |

### 12.1. Mass assignment và field tampering

Endpoint cập nhật hồ sơ có thể nhận:

```json
{
  "displayName": "Hoc vien mau",
  "email": "sample@example.test",
  "grade": 100,
  "role": "platform_admin",
  "tenantId": "another-school",
  "marketingConsent": true
}
```

Nếu server tự lưu mọi key, quyền `profile.edit` bị biến thành quyền sửa điểm, tenant, role và consent. **Allowlist trường ở backend** và chính sách theo action là bắt buộc; unknown fields nên được từ chối hoặc xử lý an toàn theo contract. Không lấy schema validation kiểu dữ liệu làm thay thế authorization.

### 12.2. Cập nhật cạnh tranh và sửa sai

- Dùng optimistic concurrency hoặc version để tránh “last write wins” ghi đè dữ liệu đúng.
- Ràng buộc source of truth: người sửa phải thao tác ở dịch vụ sở hữu thông tin.
- Ghi trước/sau ở mức tối thiểu có kiểm soát; tránh lưu tràn dữ liệu nhạy cảm vào audit.
- Có quy trình rollback/đính chính, không tự xóa bằng chứng cần bảo toàn.
- Khi sửa dữ liệu nguồn, xem các bản sao/feature/BI/processor cần đồng bộ và đối soát.

## 13. Quyền xuất: một hành động khác với xem

**Xuất dữ liệu** tạo một bản sao có thể rời khỏi phạm vi truy vấn của hệ thống. Tải CSV, XLSX, PDF, JSON, ZIP, gửi email đính kèm, cấp API bulk, webhook, sync CRM hoặc chia sẻ link tải đều có thể là **export/transfer** dù UI ghi “Xem báo cáo”.

Các câu hỏi trước khi xuất:

1. Người dùng có quyền **export riêng** không, ngoài quyền xem?
2. Loại dữ liệu nào, đối tượng/tenant nào, phạm vi thời gian nào?
3. Mục đích và điều kiện xử lý có cho phép tạo bản sao này?
4. Người nhận là cá nhân, bộ phận nội bộ, processor hay controller khác?
5. Có thể xuất **báo cáo tổng hợp hoặc trường tối thiểu** thay vì mọi bản ghi?
6. File lưu ở đâu, ai tải được, trong bao lâu, có thể thu hồi link không?
7. Có cần phê duyệt, step-up authentication hoặc đối soát đặc biệt do quy mô/độ nhạy?
8. Làm gì khi dữ liệu đổi hoặc chủ thể thực hiện quyền sau lúc export?

### 13.1. Các mức export

| Mức | Ví dụ | Kiểm soát phù hợp |
| --- | --- | --- |
| Xuất metric tổng hợp | Tỷ lệ hoàn thành theo khóa | Kiểm tra nhóm nhỏ, tenant, người nhận |
| Xuất một hồ sơ của bản thân | Chủ thể nhận dữ liệu của mình | Xác minh danh tính, scope, dữ liệu người thứ ba |
| Xuất một lớp được giao | Giảng viên cần danh sách trong nhiệm vụ | Cột và số người tối thiểu, quy trình phân quyền |
| Xuất số lượng lớn dữ liệu cá nhân | Học vụ export toàn trường | Export privilege riêng, quota/approval tùy rủi ro |
| Xuất tới bên thứ ba | CRM, vendor, trường đối tác | Vai trò, mục đích, điều kiện pháp lý và hợp đồng |
| Xuất dữ liệu nhạy cảm/trẻ em | Tệp có hồ sơ nhạy cảm | Phê duyệt/bảo vệ bổ sung theo trường hợp |
| Export admin/backup toàn hệ thống | Khôi phục hoặc migration | Quyền hạ tầng đặc biệt, không là thao tác báo cáo |

**Không phải mọi lần export đều bắt buộc duyệt hai người**; mức duyệt phụ thuộc rủi ro, chính sách và luật. Nhưng export không được thừa hưởng quyền VIEW chỉ vì cùng dùng `GET /reports`.

### 13.2. Dữ liệu đã tải xuống khó “thu hồi”

Hủy signed URL chỉ ngăn lần tải tiếp theo; file đã được người nhận tải có thể còn tồn tại. Vì vậy ưu tiên **giảm nội dung, thời hạn, người nhận và mục đích trước khi tạo file**. DLP, watermark, hạn link và log là lớp hỗ trợ, không thay thế quyền xuất và nghĩa vụ bên nhận.

## 14. Quyền xóa: không đồng nhất yêu cầu xóa với lệnh DELETE

Một học viên yêu cầu xóa hồ sơ không có nghĩa hệ thống nên chạy ngay `DELETE FROM students WHERE id = ?`. Trước khi xử lý cần đánh giá:

- Chủ thể/đại diện đã được xác minh phù hợp?
- Yêu cầu áp dụng cho **dữ liệu nào, mục đích nào, hệ thống nào**?
- Có nghĩa vụ lưu giữ riêng, tranh chấp, hạn chế hoặc ngoại lệ pháp luật không?
- Dữ liệu của người khác có nằm trong bài nhóm/ticket không?
- Các đích liên quan gồm source, cache, search, warehouse, processor, logs, backup nào?
- Có phải ngừng sử dụng một mục đích thay vì xóa toàn bộ?
- Ai được **phân loại**, ai được **phê duyệt**, ai **thực thi**, ai **đối soát**?

### 14.1. Bốn quyền khác nhau trong luồng xóa

1. `DELETE_REQUEST_CREATE` — chủ thể hoặc agent được phép gửi yêu cầu.
2. `DELETE_SCOPE_REVIEW` — người có trách nhiệm xác định quyền, ngoại lệ và phạm vi.
3. `DELETE_EXECUTE_SCOPED` — dịch vụ có quyền thực thi kết quả đã duyệt trên các đích thuộc scope.
4. `DELETE_VERIFY_COMPLETE` — người hoặc hệ thống đối soát kết quả thật trước phản hồi.

**Không cấp `DELETE_EXECUTE_SCOPED` cho mọi nhân viên Support chỉ vì họ tiếp nhận DSAR.** Cũng không để service xóa tự duyệt ngoại lệ pháp lý.

### 14.2. Xóa mềm, xóa thật, ẩn và hạn chế

| Hoạt động | Ý nghĩa kỹ thuật | Cẩn trọng |
| --- | --- | --- |
| Hide/deactivate | Không hiển thị hoặc không đăng nhập | Bản ghi vẫn tồn tại; không tự gọi là đã xóa |
| Soft delete | Gắn trạng thái deleted, dữ liệu còn | Có thể vẫn bị truy cập/ETL sử dụng nếu thiếu chặn |
| Hard delete | Xóa bản ghi tại một store | Chưa giải quyết cache, backup, vendor |
| Purge/anonymize | Xử lý mạnh ở phạm vi tương ứng | Phải xem tính không thể phục hồi và dữ liệu dẫn xuất |
| Restrict processing | Giữ nhưng hạn chế dùng theo điều kiện | Không đồng nghĩa xóa; áp dụng policy tại điểm sử dụng |
| Retention exception | Giữ phần cần cho nghĩa vụ hợp lệ | Tách mục đích và quyền truy cập, có hạn/đối soát |

**Phải dùng ngôn ngữ trạng thái trung thực**: “đã tiếp nhận”, “đang thực hiện”, “hoàn tất trong phạm vi” thay vì “đã xóa tất cả” khi chưa có bằng chứng.

## 15. DSAR: quyền của chủ thể và quyền của nhân viên là hai tầng

**Data Subject Access Request (DSAR)** là workflow để tổ chức xem xét và thực hiện quyền tương ứng của chủ thể theo luật. Quyền chủ thể **không tương đương** quyền thao tác trực tiếp trên API quản trị.

Ví dụ:

| Mục đích người dùng | Hành động UI | Quyền nội bộ thực hiện |
| --- | --- | --- |
| “Cho tôi xem dữ liệu của tôi” | Yêu cầu quyền truy cập | Xác minh và xuất đúng phạm vi, loại trừ dữ liệu người khác |
| “Tên trên chứng chỉ sai” | Gửi yêu cầu sửa | Học vụ xác minh nguồn, đính chính, đồng bộ |
| “Gửi tôi bản sao” | Bắt đầu quy trình cung cấp | Scoped DSAR export, bảo vệ download và đầu mối |
| “Đừng gửi quảng cáo nữa” | Thay đổi lựa chọn/phản đối theo trường hợp | Policy ngừng mục đích đúng scope ở các worker |
| “Xóa tài khoản” | Gửi yêu cầu đóng/xóa | Phân loại hồ sơ, xử lý ngoại lệ và các đích liên quan |

Không được lấy yêu cầu truy cập dữ liệu của A làm lý do cấp cho A toàn bộ bảng CSV của lớp. Khi một người đại diện yêu cầu dữ liệu của trẻ em hoặc người khác, cần xác minh **thẩm quyền và phạm vi** theo luật áp dụng; không chỉ dựa vào việc người đó biết email hoặc tên.

### 15.1. Consent và xóa

Rút consent đối với mục đích tiếp thị có thể yêu cầu dừng hoạt động phụ thuộc consent đó; **không tự động xóa chứng từ học tập** đang được xử lý theo điều kiện hợp lệ khác. Ngược lại, quyền xóa được phê duyệt cũng không thể coi đã hoàn tất khi warehouse hay bên nhận tiếp tục dùng dữ liệu đúng scope phải ngừng.

## 16. Separation of duties: người yêu cầu, phê duyệt và thực thi

Các thao tác có khả năng ảnh hưởng rộng có thể cần **phân tách nhiệm vụ** (*separation of duties*), ví dụ:

- Người đề nghị export không tự duyệt export số lượng lớn.
- Người sửa điểm sau khóa chấm không tự phê duyệt thay đổi lịch sử.
- Người phân loại yêu cầu xóa có thẩm quyền riêng với service thực thi.
- Người sửa quyền IAM không tự duyệt và xóa audit log của hành động đó.
- Người có quyền DB backup không mặc định duyệt sử dụng dữ liệu cho AI.

### 16.1. Luồng phê duyệt tác vụ nhạy cảm

```mermaid
sequenceDiagram
    participant U as Requester
    participant W as Workflow
    participant P as Policy / Privacy Reviewer
    participant E as Executor
    participant A as Audit / Reconciliation
    U->>W: Đề nghị export/xóa/sửa nhạy cảm + lý do
    W->>W: Xác thực role, scope, purpose, dữ liệu
    W->>P: Xin phê duyệt theo policy rủi ro
    alt Từ chối hoặc thiếu điều kiện
        P-->>W: Deny + reason theo thẩm quyền
        W-->>U: Không thực hiện
    else Phê duyệt hợp lệ, còn hiệu lực
        P-->>W: Approval ID, scope và expiry
        W->>E: Lệnh đã đóng scope / job token
        E->>E: Kiểm tra lại quyền và trạng thái ở điểm dùng
        E->>A: Kết quả từng đích và bằng chứng
        A-->>U: Trạng thái trung thực
    end
```

Không dùng “một người bấm hai lần ở hai tài khoản” để giả lập maker-checker. Approval cần danh tính khác có trách nhiệm, số lượng/phạm vi đã khóa, thời hạn và chống thay đổi request sau phê duyệt.

## 17. Truy cập tạm thời và *break-glass*

Có lúc cần quyền khẩn cấp để phục hồi hệ thống hoặc bảo vệ dữ liệu. **Break-glass** là cơ chế ngoại lệ có kiểm soát, không phải “dùng root vì nhanh”.

Một thiết kế hợp lý gồm:

- Xác định sự kiện và loại nhiệm vụ được phép;
- Xác thực mạnh và ghi lý do/ticket;
- Chỉ cấp quyền cần thiết, thời hạn ngắn;
- Giám sát hành động và cảnh báo thích hợp;
- Không tự cho phép export ngoài purpose hoặc xóa hồ sơ trái luật;
- Thu hồi tự động và review sau sự kiện;
- Phân biệt người vận hành hạ tầng với người quyết định phạm vi xử lý dữ liệu.

**Không mọi sự cố đều cần hoặc cho phép mở quyền đọc toàn bộ dữ liệu cá nhân**. Khi khôi phục có thể dùng snapshot đã mã hóa/ẩn nội dung và kiểm tra tính sẵn có mà không cần nhân sự xem bản ghi học viên.

## 18. Đường tấn công: BOLA, BFLA, IDOR và thao tác hàng loạt

**BOLA — Broken Object Level Authorization:** người dùng có quyền gọi endpoint nhưng đổi ID để thao tác đối tượng không thuộc quyền.

```text
GET /api/tenants/A/students/123      -> 200 (đúng đối tượng)
GET /api/tenants/A/students/124      -> ? (phải kiểm tra quyền bản ghi)
PATCH /api/grades/999                 -> ? (không chỉ kiểm tra role teacher)
DELETE /api/submissions/other-id      -> ? (không tin ID trên URL)
```

**BFLA — Broken Function Level Authorization:** người dùng không có quyền gọi chức năng, ví dụ tự gọi `POST /admin/exports` dù UI đã ẩn.

**IDOR** là một dạng tham chiếu trực tiếp dễ bị truy cập sai phạm vi khi authorization thiếu; dùng UUID khó đoán **không thay cho kiểm tra quyền trên object**.

### 18.1. Những đường bypass thường bị bỏ quên

- UI ẩn nút Export nhưng endpoint còn mở.
- Endpoint `POST /reports/run` có tùy chọn `format=csv` dùng quyền VIEW thay vì EXPORT.
- API hỗ trợ `PATCH` chấp nhận trường `role` hoặc `tenantId` ngoài allowlist.
- GraphQL resolver chỉ check role ở root, field nested trả dữ liệu nhạy cảm.
- Bulk endpoint duyệt một ID đầu nhưng xử lý cả mảng 1.000 ID.
- Signed URL được phát không ràng buộc đúng người/ticket và TTL.
- Worker chạy token của service có quyền toàn tenant; không xác minh job scope.
- Cache key không chứa tenant, user scope và purpose.
- Export từ dashboard khác với export qua query API/BI/warehouse.
- SQL join qua crosswalk biến pseudonymous data thành định danh khi không có quyền.

**Một bản UI đúng không chứng minh API an toàn.** Negative tests phải thử các endpoint trực tiếp và những đường dữ liệu ngoài UI.

## 19. Policy theo hành động và tài nguyên: hợp đồng kiểm tra

Một bản policy nên có:

| Thành phần | Ví dụ | Ai cung cấp |
| --- | --- | --- |
| `principalId`, `role`, `tenantMembership` | Giáo viên được phân công lớp A | IAM/HR/assignment service có thẩm quyền |
| `action` | `grade.view` / `grade.edit` / `grade.export` / `grade.delete` | Endpoint operation chuẩn hóa |
| `resourceType`, `resourceId` | `GradeRecord:GR-123` | Backend resolve theo DB |
| `resourceTenant`, `ownerId` | Trường và lớp gắn bản ghi | Nguồn dữ liệu tin cậy |
| `fieldScope` | `score`, `feedback`, không gồm `healthNote` | Policy/schema registry |
| `purposeId` | `course_assessment` | Workflow nghiệp vụ được đánh giá |
| `processingConditionRef` | Review/căn cứ theo hoạt động | Privacy/legal governance |
| `subjectRestriction` | Hạn chế/erasure state theo scope | Rights service |
| `approvalRef`, `expiresAt` | Job export đã duyệt trong thời hạn | Approval service |
| `dataVersion` | Phiên bản điểm đang được sửa | Source of truth |
| `decision`, `policyVersion` | Allow/Deny và version | PDP |

Các giá trị từ client chỉ là **yêu cầu**, không tự trở thành thuộc tính được tin cậy. Backend phải xác minh đối tượng, tenant và scope trước khi quyết định.

### 19.1. Dạng policy hành động cụ thể

```yaml
resourceType: student_grade
owner: academic_data_team
tenantBoundary: strict
actions:
  grade.view:
    roles: [assigned_teacher, scoped_academic_officer]
    allowedFields: [course_id, assessment_id, score, feedback]
    relationshipRequired: assigned_class_or_approved_case
  grade.edit:
    roles: [assigned_teacher]
    allowedFields: [score, feedback]
    conditions:
      - inside_grading_window
      - expected_version_required
  grade.export:
    roles: [scoped_academic_officer]
    conditions:
      - specific_export_approval_when_risk_requires
      - purpose_and_recipient_validated
      - output_field_allowlist
  grade.delete:
    roles: []
    viaWorkflow: approved_lifecycle_process_only
defaultDecision: deny
policyOwner: academic_and_privacy_governance
reviewStatus: educational_example_pending_review
```

Đây là mẫu học thuật, **không tự cấp quyền pháp lý**. Việc khai báo `roles: []` cho `grade.delete` minh họa không có thao tác xóa trực tiếp qua API nghiệp vụ; nếu thực tế cần luồng xóa, phải thiết kế lệnh có scope và approval riêng.

## 20. SQL: kiểm soát xem và sửa ở tầng dữ liệu

Ở PostgreSQL, có thể phối hợp quyền truy vấn, Row-Level Security (RLS), giới hạn cột và truy vấn đã tham số hóa. Nhưng **không nên tin rằng bật RLS một lần sẽ tự bảo vệ mọi API, file export và service account**.

### 20.1. Xem đúng bản ghi và tenant

```sql
-- Ví dụ minh họa: backend đã xác thực teacher_id và tenant_id.
SELECT
    g.grade_id,
    g.course_id,
    g.assessment_id,
    g.score,
    g.feedback,
    g.version
FROM academic.grades AS g
JOIN academic.teacher_class_assignments AS a
  ON a.class_id = g.class_id
 AND a.tenant_id = g.tenant_id
WHERE g.grade_id = :requested_grade_id
  AND g.tenant_id = :authenticated_tenant_id
  AND a.teacher_id = :authenticated_teacher_id
  AND a.is_active = TRUE;
```

Các biến `authenticated_*` phải đến từ bối cảnh backend được xác minh và **quyết định phân công hiện hành**. Không lấy trực tiếp `tenant_id` hoặc `teacher_id` do client gửi. Câu SQL minh họa chỉ xét quan hệ giảng viên–lớp; production còn phải xét trạng thái học vụ, purpose, policy, hạn chế xử lý và field sensitivity.

### 20.2. Sửa có điều kiện và chống ghi đè phiên bản

```sql
-- Ví dụ: thao tác sửa điểm trong hạn và đúng phân công.
UPDATE academic.grades AS g
SET score = :approved_score,
    feedback = :approved_feedback,
    version = g.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE g.grade_id = :requested_grade_id
  AND g.tenant_id = :authenticated_tenant_id
  AND g.version = :expected_version
  AND g.workflow_status = 'draft'
  AND EXISTS (
    SELECT 1
    FROM academic.teacher_class_assignments AS a
    WHERE a.tenant_id = g.tenant_id
      AND a.class_id = g.class_id
      AND a.teacher_id = :authenticated_teacher_id
      AND a.is_active = TRUE
  )
RETURNING grade_id, version;
```

**Chỉ cho phép update các cột được duyệt**: không đưa `tenant_id`, `student_id`, `role` hoặc trạng thái consent vào `SET` của endpoint sửa điểm. Kết quả zero rows có thể là thiếu quyền, không đúng version hoặc trạng thái đã khóa; phản hồi ra client không nên tiết lộ thông tin ngoài quyền.

### 20.3. Dùng RLS như lớp phòng vệ, không là kết luận quyền

```sql
-- Cấu hình ví dụ ở PostgreSQL, phải kiểm tra role thật.
ALTER TABLE academic.grades ENABLE ROW LEVEL SECURITY;
ALTER TABLE academic.grades FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_grade_scope
ON academic.grades
USING (
  tenant_id = current_setting('app.authorized_tenant', true)
)
WITH CHECK (
  tenant_id = current_setting('app.authorized_tenant', true)
);
```

**Cảnh báo triển khai:** custom session setting có thể bị thay nếu quyền/cách dùng kết nối không được thiết kế cẩn thận; connection pool có thể tái sử dụng session; superuser và role `BYPASSRLS` không bị bảo vệ như role thường. Việc tạo policy phải đi kèm DB role/GRANT phù hợp, không cho application tùy ý set tenant, kiểm thử negative và quản lý quyền trên mọi đường truy vấn. Đây chỉ là ví dụ học tập, không phải script an toàn đầy đủ cho production.

## 21. TypeScript: bộ quyết định quyền theo hành động

Đoạn mã mô phỏng policy backend cho một **hồ sơ học viên**. Nó cho thấy **quyền xem, sửa, xuất và xóa** có điều kiện khác nhau; không tự quyết định lawful basis hoặc tất cả ngoại lệ pháp lý.

```ts
type Action =
  | "profile.view"
  | "profile.edit"
  | "profile.export"
  | "profile.delete";

type Role =
  | "learner"
  | "support_agent"
  | "academic_officer"
  | "lifecycle_executor";

type Principal = {
  id: string;
  roles: readonly Role[];
  tenantIds: readonly string[];
  learnerId?: string;
  assignedCaseLearnerIds: readonly string[];
  isActive: boolean;
};

type StudentProfile = {
  id: string;
  learnerId: string;
  tenantId: string;
  restrictedForOrdinaryUse: boolean;
};

type ScopeApproval = {
  action: Action;
  resourceId: string;
  purposeId: string;
  recipientRef?: string;
  fieldScopeKey: string;
  requesterId: string;
  reviewerId: string;
  expiresAtMs: number;
  status: "approved" | "pending" | "revoked";
};

type RequestScope = {
  action: Action;
  purposeId: string;
  requestedFields: readonly string[];
  recipientRef?: string;
  approval?: ScopeApproval;
};

type Decision =
  | { allow: true; reason: "scoped_grant" }
  | { allow: false; reason: string };

function hasRole(p: Principal, role: Role): boolean {
  return p.roles.includes(role);
}

function fieldKey(fields: readonly string[]): string {
  return [...new Set(fields)].sort().join("|");
}

function fieldsAllowed(
  requested: readonly string[],
  allowlist: readonly string[],
): boolean {
  return requested.length > 0 &&
    requested.every((f) => allowlist.includes(f)) &&
    new Set(requested).size === requested.length;
}

function approvalMatches(
  p: Principal,
  profile: StudentProfile,
  req: RequestScope,
  nowMs: number,
): boolean {
  const approval = req.approval;
  return !!approval &&
    approval.status === "approved" &&
    approval.action === req.action &&
    approval.resourceId === profile.id &&
    approval.purposeId === req.purposeId &&
    approval.recipientRef === req.recipientRef &&
    approval.fieldScopeKey === fieldKey(req.requestedFields) &&
    approval.requesterId === p.id &&
    approval.reviewerId !== p.id &&
    nowMs < approval.expiresAtMs;
}

function authorizeProfile(
  p: Principal,
  profile: StudentProfile,
  req: RequestScope,
  nowMs: number,
): Decision {
  if (!p.isActive) return { allow: false, reason: "inactive_actor" };
  if (!p.tenantIds.includes(profile.tenantId)) {
    return { allow: false, reason: "cross_tenant" };
  }

  // Ví dụ đơn giản: một bản ghi bị hạn chế chỉ được chuyển
  // đến workflow chuyên biệt, không cho truy cập thường.
  if (profile.restrictedForOrdinaryUse) {
    return { allow: false, reason: "restricted_record" };
  }

  const ownsProfile =
    hasRole(p, "learner") && p.learnerId === profile.learnerId;
  const assignedSupport =
    hasRole(p, "support_agent") &&
    p.assignedCaseLearnerIds.includes(profile.learnerId);

  switch (req.action) {
    case "profile.view": {
      const allowed = ownsProfile && req.purposeId === "account_self_service"
        ? ["displayName", "contactEmail", "contactPhone"]
        : assignedSupport && req.purposeId === "support_case"
        ? ["displayName", "contactEmail"]
        : hasRole(p, "academic_officer") &&
          req.purposeId === "course_administration"
        ? ["displayName", "enrollmentStatus"]
        : [];
      return fieldsAllowed(req.requestedFields, allowed)
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "view_scope_denied" };
    }

    case "profile.edit": {
      const allowed = ownsProfile
        ? ["displayName"]
        : assignedSupport
        ? ["displayName"]
        : [];
      return fieldsAllowed(req.requestedFields, allowed) &&
          (ownsProfile && req.purposeId === "account_self_service" ||
           assignedSupport && req.purposeId === "support_case")
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "edit_scope_denied" };
    }

    case "profile.export":
      return hasRole(p, "academic_officer") &&
        req.purposeId === "approved_academic_export" &&
        !!req.recipientRef &&
        fieldsAllowed(
          req.requestedFields,
          ["displayName", "enrollmentStatus"],
        ) &&
        approvalMatches(p, profile, req, nowMs)
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "export_scope_denied" };

    case "profile.delete":
      return hasRole(p, "lifecycle_executor") &&
        req.purposeId === "approved_erasure_execution" &&
        req.requestedFields.length === 0 &&
        approvalMatches(p, profile, req, nowMs)
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "delete_scope_denied" };
  }
}
```

### 21.1. Giới hạn và việc còn phải làm

- `Principal`, `StudentProfile` và `ScopeApproval` phải **do backend/service tin cậy cung cấp**. Trong mô hình thực cần chống giả mạo approval, ký hoặc lưu registry, chống dùng lại và gắn job/batch.
- Hàm chỉ minh họa một phần quyền bản ghi. Nó **không kiểm tra sự hợp pháp của mục đích, quan hệ bên nhận, trạng thái consent, điều kiện tuổi hoặc yêu cầu pháp lý**; cần processing-eligibility gate riêng.
- Một nhân viên có nhiều role không được phép trộn quyền kiểu “role A cho xem dữ liệu X, role B cho xuất” để suy ra xuất X. Bộ kiểm tra xử lý theo **action nguyên tử và scope**.
- Đối với `profile.view`, ví dụ đã gắn từng vai trò và quan hệ với một mục đích cụ thể, nhưng production còn phải **chứng minh purpose thực sự đến từ workflow nghiệp vụ được duyệt**; không cho client tự chọn một purpose hợp lệ để bypass. Tổ chức cần củng cố ràng buộc đó trong PDP.
- `restrictedForOrdinaryUse` minh họa deny truy cập thường. Quy trình DSAR hoặc nhiệm vụ pháp lý có ngoại lệ hợp lệ phải dùng workflow chuyên biệt được đánh giá, không tự hủy giới hạn.
- Với export hàng loạt phải duyệt **toàn bộ tập bản ghi và hash/scope**; một approval cho một profile không là quyền export cả tenant.
- Việc chấm “policy allow” **không phải** giấy phép tạo file hoặc xóa dữ liệu nếu job đang chạy đã thay đổi, approval bị thu hồi hay dữ liệu có trạng thái mới. Worker cần re-check.

## 22. Kiểm thử TypeScript: tách hành động thật sự

Các test dưới đây minh họa kiểm tra logic; không thay kiểm thử giao tiếp API, database và job nền.

```ts
import { describe, expect, it } from "vitest";

const learner: Principal = {
  id: "actor-learner",
  roles: ["learner"],
  tenantIds: ["tenant-A"],
  learnerId: "learner-101",
  assignedCaseLearnerIds: [],
  isActive: true,
};

const support: Principal = {
  id: "actor-support",
  roles: ["support_agent"],
  tenantIds: ["tenant-A"],
  assignedCaseLearnerIds: ["learner-101"],
  isActive: true,
};

const officer: Principal = {
  id: "actor-officer",
  roles: ["academic_officer"],
  tenantIds: ["tenant-A"],
  assignedCaseLearnerIds: [],
  isActive: true,
};

const profile: StudentProfile = {
  id: "profile-101",
  learnerId: "learner-101",
  tenantId: "tenant-A",
  restrictedForOrdinaryUse: false,
};

const nowMs = 1900000000000;

describe("action-level profile authorization", () => {
  it("lets a learner view selected fields of their own profile", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.view",
      purposeId: "account_self_service",
      requestedFields: ["displayName", "contactEmail"],
    }, nowMs)).toMatchObject({ allow: true });
  });

  it("does not let a learner borrow another role's purpose", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.view",
      purposeId: "support_case",
      requestedFields: ["displayName"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("does not let view privilege turn into export privilege", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName"],
      recipientRef: "academic-team",
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("denies editing sensitive or unrelated fields", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.edit",
      purposeId: "account_self_service",
      requestedFields: ["displayName", "grade"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("requires a ticket relationship for support viewing", () => {
    const unassigned: Principal = {
      ...support,
      assignedCaseLearnerIds: [],
    };
    expect(authorizeProfile(unassigned, profile, {
      action: "profile.view",
      purposeId: "support_case",
      requestedFields: ["contactEmail"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("denies cross-tenant view despite a valid role", () => {
    expect(authorizeProfile(officer, {
      ...profile,
      tenantId: "tenant-B",
    }, {
      action: "profile.view",
      purposeId: "course_administration",
      requestedFields: ["displayName"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("does not export without an approved bound scope", () => {
    expect(authorizeProfile(officer, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName"],
      recipientRef: "academic-team",
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("allows only an approved export with exact fields", () => {
    const approval: ScopeApproval = {
      action: "profile.export",
      resourceId: profile.id,
      purposeId: "approved_academic_export",
      recipientRef: "academic-team",
      fieldScopeKey: "displayName",
      requesterId: officer.id,
      reviewerId: "different-authorized-reviewer",
      expiresAtMs: nowMs + 60000,
      status: "approved",
    };
    expect(authorizeProfile(officer, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName"],
      recipientRef: "academic-team",
      approval,
    }, nowMs)).toMatchObject({ allow: true });

    expect(authorizeProfile(officer, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName", "contactPhone"],
      recipientRef: "academic-team",
      approval,
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("does not grant direct deletion to support staff", () => {
    expect(authorizeProfile(support, profile, {
      action: "profile.delete",
      purposeId: "approved_erasure_execution",
      requestedFields: [],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("denies ordinary use of a restricted record", () => {
    expect(authorizeProfile(learner, {
      ...profile,
      restrictedForOrdinaryUse: true,
    }, {
      action: "profile.view",
      purposeId: "account_self_service",
      requestedFields: ["displayName"],
    }, nowMs)).toMatchObject({ allow: false });
  });
});
```

**Các test không được coi là đã chạy**, vì đây là tài liệu hướng dẫn. Khi đưa vào dự án thật, phải dùng kiểu dữ liệu, policy và fixture thực tế; test thêm *authorization context spoofing*, quyền hết hạn, reviewer trùng requester, update đồng thời, dữ liệu trả về và đường export khác ngoài API chính.

## 23. Export workflow: một job không tự kế thừa quyền khi xếp hàng

Xuất dữ liệu thường là công việc không đồng bộ. Nếu một yêu cầu được duyệt lúc 09:00, đến 09:10 người đó mất quyền hoặc mục đích bị đình chỉ, worker chạy lúc 09:20 **không được dùng token/approval cũ như giấy phép vĩnh viễn**.

### 23.1. Các bước đề xuất

1. **Create request:** người có quyền đề xuất phạm vi dữ liệu, lý do, mục đích, người nhận, thời hạn.
2. **Scope validation:** backend resolve tenant, record set, dữ liệu/field, kích thước và điều kiện processing.
3. **Risk-based approval:** phê duyệt nếu chính sách yêu cầu; khóa scope, người nhận, checksum/hash mô tả và mốc hết hạn.
4. **Queue metadata only:** không nhét danh sách hồ sơ cá nhân vào payload queue.
5. **Pre-execution re-check:** worker xác minh yêu cầu còn hiệu lực, quyền, purpose, restriction, recipient và scope.
6. **Extraction with projection:** chỉ trường, bản ghi và thời kỳ đã duyệt; chống vượt giới hạn qua phân trang.
7. **File protection:** mã hóa khi lưu/chuyển, hạn tồn tại, quyền object cụ thể và format hợp lệ.
8. **Download authorization:** endpoint trả link chỉ sau khi xác minh người tải, job owner và expiry.
9. **Evidence:** ghi số bản ghi, schema/field list, scope, người nhận, chính sách, trạng thái, không log toàn bộ dữ liệu.
10. **Cleanup/retention:** xóa bản tạm và link theo thời hạn; phối hợp với người nhận về bản đã tải theo trách nhiệm.

```mermaid
flowchart TD
    A["Export Request"] --> B{"Action + Object + Purpose Gate"}
    B -->|"Deny"| X["Từ chối, không sinh file"]
    B -->|"Allow có điều kiện"| C["Khóa phạm vi và duyệt theo rủi ro"]
    C --> D["Queue job ID, scope reference, policy version"]
    D --> E{"Worker recheck + recipient + rights state"}
    E -->|"Không còn hợp lệ"| F["Hủy job và ghi status tối thiểu"]
    E -->|"Hợp lệ"| G["Query allowlisted fields/rows"]
    G --> H["Encrypted temporary object, expiry"]
    H --> I{"User có quyền tải, link còn hạn?"}
    I -->|"Không"| F
    I -->|"Có"| J["Cấp download có giới hạn"]
    J --> K["Audit + cleanup + đối soát người nhận"]
```

### 23.2. Các bẫy khi xuất file

- **CSV formula injection:** dữ liệu cá nhân chứa chuỗi bắt đầu bằng `=`, `+`, `-`, `@` có thể được bảng tính diễn giải như công thức. Cần encode/escape phù hợp với định dạng đích và đánh giá phần mềm mở file, không chỉ dùng HTML escaping.
- **Lộ file qua URL:** link truy cập công khai, TTL quá dài hoặc ID đoán được.
- **Nội dung email:** đính kèm plaintext thay vì kênh tải được xác thực có kiểm soát.
- **Không kiểm tra lại quyền:** người dùng nghỉ việc vẫn lấy được file do job đã chạy.
- **Export vượt mức:** một tham số `limit=all` hoặc vòng lặp pagination vượt max.
- **Mất phạm vi field:** truy vấn allowlist nhưng serializer lại chứa toàn object gốc.
- **Nested data:** export file bài nhóm có nội dung của người khác.
- **Audit quá mức:** log cả CSV để “chứng minh đã gửi”.
- **Tưởng revoke link thu hồi file:** file đã tải có thể tồn tại ngoài hệ thống.

**Xuất bản sao quyền chủ thể** và **xuất danh sách cho một bộ phận** cần policy khác: người nhận, mục đích, loại dữ liệu và mức xác minh không giống nhau.

## 24. Xóa theo *saga* và đồ thị dữ liệu, không trực tiếp từ UI

Khi một yêu cầu xóa hoặc kết thúc mục đích được phê duyệt, thao tác có thể liên quan nhiều hệ thống. Đội vận hành nên thiết kế **lifecycle orchestrator** và một **deletion graph** thay vì cấp quyền `DELETE *` cho một tài khoản.

```mermaid
flowchart TD
    U["Chủ thể hoặc nguồn hợp lệ gửi yêu cầu"] --> V["Xác minh danh tính/thẩm quyền"]
    V --> S["Review phạm vi, mục đích, nghĩa vụ lưu giữ"]
    S --> A{"Có quyết định xử lý hợp lệ?"}
    A -->|"Chưa"| P["Pending / cần làm rõ / ngoại lệ có giải thích"]
    A -->|"Có"| CMD["Ký lệnh giới hạn scope + version"]
    CMD --> DB["Source DB"]
    CMD --> CACHE["Cache / Search Index"]
    CMD --> EV["Events / DLQ / Replay Control"]
    CMD --> WH["Warehouse / Feature Store"]
    CMD --> VEN["Processors / Vendors"]
    CMD --> BK["Backup / Restore Reapply"]
    DB --> REC["Reconciliation"]
    CACHE --> REC
    EV --> REC
    WH --> REC
    VEN --> REC
    BK --> REC
    REC --> DONE{"Đã xử lý tất cả đích thuộc phạm vi?"}
    DONE -->|"Chưa"| RETRY["Partial / retry / owner xử lý lỗi"]
    DONE -->|"Có"| OUT["Thông báo kết quả đúng scope"]
```

### 24.1. Phân tách ba quyền có thể gây xung đột

| Quyền | Vai trò | Bằng chứng |
| --- | --- | --- |
| Review phạm vi và ngoại lệ | Người có thẩm quyền privacy/legal/data owner | Điều kiện, data map, review reference |
| Chạy lệnh xử lý | Lifecycle service có quyền theo store | Scope token, idempotency, trạng thái từng đích |
| Xác minh hoàn tất | Reconciliation/quality reviewer | Ack/verification, exception list, thời điểm |

Không nhất thiết mọi case phải cần hai chữ ký người thật; mức kiểm soát phụ thuộc rủi ro và luật. Tuy nhiên **một nút “Xóa mọi thứ” không có scope và điều kiện** là phản mẫu.

### 24.2. Các lỗi đặc biệt

- Xóa chỉ ở bảng nguồn, còn cache/search.
- Chưa tìm bản ghi theo pseudonym trong warehouse.
- Nhà cung cấp chỉ xác nhận **đã tiếp nhận** yêu cầu, chưa xác minh đã thực hiện.
- Event cũ/replay tái tạo bản ghi đã xóa hoặc hạn chế.
- Restore snapshot làm hồi sinh dữ liệu.
- Tác vụ xóa hàng loạt dùng cùng token như export.
- Lệnh delete có wildcard tenant hoặc thiếu điều kiện `WHERE`.
- Worker xóa dữ liệu đang có nghĩa vụ giữ một phần vì không phân loại scope.
- Data subject nhận “đã xóa xong” khi mới queued.

**Tombstone, soft delete, backup lifecycle và cryptographic erasure** có thể là những cơ chế phù hợp trong từng kiến trúc, nhưng mỗi cơ chế cần đánh giá tính hiệu quả, luật áp dụng, giới hạn và bằng chứng. Không tự tuyên bố đã xóa mọi nơi chỉ vì một kỹ thuật được sử dụng.

## 25. Bulk edit và bulk delete: phạm vi phải được khóa trước khi chạy

Phân quyền theo một đối tượng không tự mở rộng thành quyền trên **danh sách đối tượng**. Một workflow import/export/update có thể xử lý từ hàng chục đến hàng triệu bản ghi.

### 25.1. Quy tắc cho bulk operation

- **Không chỉ check bản ghi đầu tiên.** Mỗi ID phải thuộc tập được phép.
- Query lựa chọn đối tượng phải bị giới hạn bởi tenant, purpose, field và điều kiện nghiệp vụ.
- Khóa batch scope hoặc tham chiếu phiên bản nguồn để tránh danh sách thay sau phê duyệt.
- Giới hạn kích thước, tốc độ, số lượng, thời gian thực thi theo mức rủi ro.
- Có kế hoạch dừng, kiểm tra lại quyền theo batch/chunk hoặc từng bản ghi.
- Phân biệt thao tác **atomic** với **partial** và giải thích kết quả rõ ràng.
- Dùng idempotency key và version để tránh chạy lặp gây sai trạng thái.
- Ghi số bản ghi thành công/thất bại, không đưa nội dung nhạy cảm vào log.
- Export hoặc xóa qua task nền phải chặn **cross-tenant mixing** dù dữ liệu gửi lên có ID từ nhiều trường.

### 25.2. Thử trường hợp khó

Có 100 ID: 99 hồ sơ thuộc trường A, một hồ sơ thuộc trường B. User có quyền export trường A. Nếu worker bỏ bản ghi B rồi tiếp tục, phải đánh giá có thể gây **rò rỉ thông tin về sự tồn tại của B** qua số bản ghi không; nếu lỗi toàn bộ, phải nêu thông báo an toàn. Không cho phép chỉ kiểm tra `tenantId` ở vỏ request nhưng dùng danh sách IDs không có filter ở query.

## 26. Service-to-service, queue và quyền máy

Tài khoản dịch vụ có thể nguy hiểm hơn tài khoản người dùng vì thường có quyền đọc nhiều dữ liệu và không bị giới hạn bởi UI.

| Thành phần | Cấp quyền đúng hướng | Phản mẫu |
| --- | --- | --- |
| Notification Worker | Chỉ đọc contact và template cần cho thông báo đã duyệt | Đọc cả điểm, ticket và lịch sử sức khỏe |
| Grade Service | Đọc/sửa điểm của lớp theo nghiệp vụ | Cho phép mọi service update grade |
| Analytics Extractor | Đọc allowlist cột, tenant, purpose | CDC mọi cột tới warehouse |
| Export Worker | Thực thi job đã duyệt với scope/expiry | Có token export toàn DB vĩnh viễn |
| Lifecycle Worker | Xử lý erasure command có scope | Quyền DROP/DELETE toàn bộ schema thường trực |
| Search Indexer | Chỉ trường được phép hiển thị | Index mọi trường private để tìm kiếm thuận tiện |
| Audit Service | Append-only audit tối thiểu | Cho service nghiệp vụ xóa/sửa audit |
| Backup/Restore Worker | Quản trị snapshot theo runbook | Dùng backup account để xem dữ liệu tùy ý |

### 26.1. Không tin thông điệp hàng đợi một cách mù quáng

Một message `ExportApproved` có thể bị tạo giả, phát lại hoặc hết hiệu lực. Worker cần xác minh **nguồn tin cậy, job ID, chữ ký/registry trạng thái, policy version, scope và tính mới**; nếu token bị thu hồi, không tiếp tục dựa vào JWT từ quá khứ.

**Không nhúng payload dữ liệu cá nhân nguyên bảng vào queue** chỉ để chạy export; ưu tiên metadata/job reference và truy vấn nguồn được kiểm soát ở thời điểm xử lý.

## 27. Data warehouse, notebook, BI và API phân tích

Một role “read-only” trên data warehouse vẫn có thể **xuất toàn bộ dữ liệu bằng truy vấn SELECT**, notebook, BI extract hoặc cloud connector. Vì vậy quyền view dashboard **không đủ** để xác định quyền export.

Các lớp cần kiểm tra:

- Chỉ cho truy cập datamart đúng purpose, không cấp `SELECT` toàn raw warehouse.
- RLS và column mask áp dụng cho query API, extract, materialized view.
- Cấm drill-down từ số liệu aggregate tới dữ liệu cá nhân nếu không đủ quyền.
- Kiểm soát small-group disclosure và repeated/differential queries.
- Tách account xây mô hình với account xem dashboard.
- Notebook có môi trường, thư mục, token và egress policy phù hợp.
- File export/clipboard/API share phải được quản lý riêng.
- Dữ liệu có pseudonym vẫn cần quyền và retention; crosswalk ID có quyền đặc biệt.
- Feature store và model output có thể gắn người; không tự coi là dữ liệu vô danh.

### 27.1. Một câu hỏi thực hành

“Nhà phân tích được xem dashboard điểm trung bình, liệu họ có được download raw scores?”

**Không suy ra từ quyền dashboard.** Phải xác định nhiệm vụ, người nhận, purpose, row-level entitlement và mức dữ liệu. Nếu mục tiêu chỉ là biết xu hướng, cho phép **metric aggregate** có bảo vệ thay vì bản ghi cá nhân.

## 28. Vendor, nhà cung cấp và ranh giới bên nhận

Một người được phép xem dữ liệu trong hệ thống nội bộ **không mặc nhiên có quyền gửi nó sang vendor** qua API, email hoặc công cụ AI.

Các tình huống cần review độc lập:

- Gửi danh sách lớp cho đơn vị tổ chức thi.
- Xuất dữ liệu chứng chỉ để xác thực với đối tác.
- Gửi ticket hỗ trợ có thông tin học viên tới SaaS bên ngoài.
- Chuyển log/trace chứa PII sang cloud monitoring.
- Gửi feature học viên hoặc prompt cá nhân sang AI vendor.
- Đồng bộ CRM phục vụ tiếp thị.
- Xuất dữ liệu qua vùng/cloud khác và địa điểm xử lý mới.

**Vai trò các bên** (bên kiểm soát/bên xử lý, controller/processor) và điều kiện chia sẻ/chuyển theo luật áp dụng cần được xác định. Token export nội bộ không tự chứa permission `share_to_external_recipient`. Hợp đồng DPA và TLS không thay thế mục đích hợp lệ, dữ liệu tối thiểu, thông báo hoặc cơ chế quyền.

### 28.1. Hợp đồng export có recipient

Một export cần có: `purposeId`, `recipientRef`, `dataClassAllowlist`, `tenantScope`, `legalAssessmentRef`, `approvalRef` khi cần, `retentionRef`, `downloadExpiry` và `rightsCooperationRef`. Không cho phép người dùng đổi email người nhận **sau** khi file đã được duyệt mà không revalidate.

## 29. Audit và giám sát không được biến thành kho PII mới

Đối với các hành động xem, sửa, xuất và xóa, audit phục vụ điều tra và trách nhiệm giải trình. Nhưng audit có thể tạo thêm rủi ro nếu ghi toàn bộ payload nhạy cảm.

### 29.1. Những trường bằng chứng nên cân nhắc

| Trường audit | Ví dụ | Lưu ý |
| --- | --- | --- |
| Actor/service reference | ID nhân sự hoặc service đã xác minh | Có thể vẫn là dữ liệu cá nhân |
| Action | `profile.view`, `grade.edit`, `export.execute` | ID ổn định |
| Resource reference | ID có scope, data class | Không log số định danh thật nếu không cần |
| Tenant/purpose | Tên scope chính sách | Không lấy từ client tùy ý |
| Policy version | Bản PDP/contract có hiệu lực | Giải thích vì sao allow/deny |
| Decision and reason class | Allow/Deny + mã lý do | Tránh tiết lộ dữ liệu người khác |
| Approval/job reference | Mã workflow, người review | Quản lý theo quyền |
| Time and source | Thời điểm, service, correlation ID | Không log token/bí mật |
| Result | Số dòng, status partial/completed | Không log toàn bộ CSV/bài nộp |
| Retention rule | Chu kỳ của audit | Không “giữ vĩnh viễn” mặc định |

### 29.2. Bảo vệ audit

- Quyền đọc audit hẹp; người bị kiểm tra không tự xóa/sửa bằng chứng.
- Ghi sự kiện denial có giới hạn để phát hiện probing mà không phát tán object data.
- Log có tính toàn vẹn, thời gian đồng bộ và bảo vệ chống sửa trái phép.
- Phân biệt lỗi hệ thống với hoạt động trái phép; không công bố dữ liệu cá nhân trong exception trace.
- Có retention theo nghĩa vụ/mục đích và quy trình xử lý quyền đối với audit nếu áp dụng.
- Không dùng giám sát nhân viên thiếu minh bạch hoặc ngoài mục đích chỉ để tăng chỉ số an ninh.

**Audit = bằng chứng quyết định và kết quả**, không phải bản sao bí mật của toàn bộ dữ liệu đã xem/xuất.

## 30. Đánh giá rủi ro: quyền nào cần kiểm soát mạnh hơn?

Một ma trận định tính nên xét: loại dữ liệu, số người, mức liên kết, mục đích, người nhận, khả năng hoàn tác, nhóm dễ bị tổn thương và kiểm soát sẵn có.

| Kịch bản | Tác động tới chủ thể | Gợi ý kiểm soát |
| --- | --- | --- |
| Support xem email trong ticket được giao | Tiết lộ liên hệ nếu sai scope | Ticket relationship, projection, audit tối thiểu |
| Giáo viên sửa điểm đã phát hành | Mất tính chính xác, quyền lợi học tập | Workflow đính chính, version, reviewer |
| Export 20.000 số điện thoại | Tiết lộ và tái sử dụng diện rộng | Quyền export riêng, scope, approval/monitoring |
| Analyst join dữ liệu hai tenant | Liên kết hoạt động ngoài kỳ vọng | Row policy, purpose, query/egress checks |
| Xóa nhầm điểm hoặc chứng chỉ | Ảnh hưởng học vụ/khả năng chứng minh | Không delete trực tiếp; retention workflow |
| Export hồ sơ trẻ em cho vendor | Rủi ro nhạy cảm, mở rộng bên nhận | Review bảo vệ bổ sung và pháp lý |
| Break-glass có thể đọc toàn DB | Lạm dụng đặc quyền hoặc truy cập quá mức | Just-in-time, reason, alert, post-review |
| Worker xóa không kiểm tra trạng thái | Xóa thiếu/nhầm/hồi sinh sau restore | Scope binding, reconciliation và backup controls |

**Điểm rủi ro không thay thế nghĩa vụ pháp lý.** Không được cấp quyền trái mục đích chỉ vì “xác suất rò rỉ thấp”; phải xử lý các điều kiện bắt buộc trước.

## 31. Quản lý vòng đời quyền: cấp, đổi, rà soát và thu hồi

Một vai trò phù hợp hôm nay có thể không còn phù hợp khi nhân viên đổi nhóm, giảng viên ngừng dạy lớp, vendor hết hợp đồng hoặc học viên chuyển trường.

```mermaid
flowchart TD
    A["Joiner / Role Change / Task Assigned"] --> B["Manager nêu nhiệm vụ + data scope"]
    B --> C["Approval/Policy + training phù hợp"]
    C --> D["Cấp quyền tối thiểu, hết hạn khi cần"]
    D --> E["Sử dụng: mỗi action được kiểm tra"]
    E --> F["Access review / anomaly / purpose change"]
    F --> G{"Còn nhiệm vụ, scope và điều kiện?"}
    G -->|"Có"| E
    G -->|"Không"| H["Revoke token, group, session, pending jobs"]
    H --> I["Kiểm tra exports, service accounts và quyền kế thừa"]
```

### 31.1. Tránh *privilege creep*

- Quyền cũ không tự đi theo khi chuyển bộ phận.
- Quyền duyệt export theo một dự án không biến thành quyền vĩnh viễn.
- API key của vendor có hạn và scope; offboarding phải thu hồi.
- Các tài khoản máy không bị quên ngoài quy trình HR.
- Quyền tạm cho incident kết thúc đúng lúc.
- Định kỳ review cả **quyền trực tiếp, role lồng nhau, group, DB grants, object bucket và quyền trong BI**.

Việc hoàn thành khóa đào tạo không tự cấp quyền dữ liệu nếu thiếu nhiệm vụ và phê duyệt. Ngược lại, cần cung cấp đào tạo phù hợp cho tác vụ nhạy cảm khi chính sách nội bộ hoặc quy định yêu cầu.

## 32. Ma trận kiểm thử quyền xem, sửa, xuất và xóa

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| AUTH-01 | Support xem hồ sơ đúng ticket, đúng tenant, chỉ email | Cho phép trường cần, audit đúng scope |
| AUTH-02 | Support xem trường sức khỏe không thuộc ticket | Không trả trường nhạy cảm |
| AUTH-03 | Support không được giao ticket nhưng biết student ID | Từ chối object-level |
| AUTH-04 | Học viên A đổi ID trên URL sang học viên B | Chặn BOLA/IDOR |
| AUTH-05 | User có role teacher nhưng không thuộc lớp | Không xem/sửa điểm của lớp ấy |
| AUTH-06 | Giảng viên lớp A gọi API tenant B | Chặn cross-tenant ở backend và query |
| AUTH-07 | UI ẩn nút Export nhưng endpoint có thể gọi trực tiếp | Backend từ chối BFLA |
| AUTH-08 | Viewer dùng `format=csv` để lấy toàn bộ báo cáo | Không tự đổi quyền VIEW thành EXPORT |
| AUTH-09 | Viewer dùng GraphQL nested field để xem nội dung nhạy cảm | Resolver/field guard chặn |
| AUTH-10 | API trả đủ payload nhưng UI che số điện thoại | Test phát hiện lộ ở network |
| AUTH-11 | Truy vấn Search theo email tiết lộ người ở tenant khác | Không cho enumeration/side channel |
| AUTH-12 | Support có quyền xem nhưng gọi `PATCH /grades` | Từ chối EDIT hành động khác |
| AUTH-13 | Học viên tự sửa tên hiển thị được phép | Chỉ trường đã duyệt, đúng subject |
| AUTH-14 | Payload profile update chứa `role=admin` | Mass assignment bị chặn |
| AUTH-15 | Payload chứa `tenantId=another` | Không cho tự đổi ownership |
| AUTH-16 | Giảng viên sửa điểm sau khi khóa | Chặn hoặc qua workflow đính chính |
| AUTH-17 | Giảng viên sửa điểm với expected version cũ | Chống lost update, không ghi đè |
| AUTH-18 | User có quyền sửa hồ sơ nhưng muốn tự bật consent | Chỉ Consent Service/quy trình hợp lệ |
| AUTH-19 | Cấp phát role có self-approval | Chặn khi chính sách yêu cầu tách phê duyệt |
| AUTH-20 | Analyst xem metric tổng hợp nhưng muốn raw export | Từ chối hoặc qua scope riêng |
| AUTH-21 | Export CSV có thêm trường nhạy cảm do schema mới | Whitelist field chặn |
| AUTH-22 | Export một tenant nhưng request chứa ID tenant khác | Kiểm tra toàn tập, không chỉ ID đầu |
| AUTH-23 | Export 10.000 bản ghi khi quyền chỉ cho giới hạn thấp | Quota/risk gate áp dụng |
| AUTH-24 | Approval export đã hết hạn | Worker và download từ chối |
| AUTH-25 | Người yêu cầu export đã nghỉ việc khi job mới chạy | Thu hồi quyền; job không chạy |
| AUTH-26 | Người nhận file khác người đã được duyệt | Chặn đổi recipient sau approval |
| AUTH-27 | Download link còn sống sau hết hạn hoặc bị thu hồi | Không cấp tải mới |
| AUTH-28 | File đã tải xong, hệ thống thu hồi link | Không tuyên bố đã thu hồi bản sao đã tải |
| AUTH-29 | CSV chứa chuỗi công thức từ hồ sơ tự do | Escape/encode đúng format, kiểm thử an toàn |
| AUTH-30 | File export được ghi plaintext vào log/ticket | Không lưu bản sao ngoài phạm vi |
| AUTH-31 | Học viên yêu cầu tải dữ liệu của mình | DSAR export đúng danh tính/phạm vi |
| AUTH-32 | Yêu cầu truy cập có bài nhóm của người khác | Không tự xuất dữ liệu mọi người |
| AUTH-33 | Phụ huynh xin dữ liệu trẻ chưa xác minh thẩm quyền | Chưa tiết lộ, chuyển xác minh phù hợp |
| AUTH-34 | Support bấm nút “Xóa tài khoản” | Tạo/điều phối request, không tự thực thi tất cả |
| AUTH-35 | Xóa ở DB nguồn nhưng Search/BI còn bản sao | Workflow chưa được coi hoàn tất |
| AUTH-36 | Vendor mới nhận được yêu cầu xóa, chưa thực hiện | Không xác nhận đã xóa xong |
| AUTH-37 | Xóa một phần dữ liệu có nghĩa vụ lưu riêng | Xét điều kiện và retention exception |
| AUTH-38 | Soft-delete nhưng ETL vẫn đọc bản ghi | Policy ngừng dùng theo scope |
| AUTH-39 | Replay event cũ làm tái tạo bản ghi đã xóa | Ngăn bằng rights/version checks |
| AUTH-40 | Restore snapshot trước quyết định quyền | Reapply quyền trước khi phục vụ |
| AUTH-41 | User được cấp quyền export qua role lồng nhau không còn hợp lệ | Access recertification phát hiện |
| AUTH-42 | Quyền break-glass không hết hạn | Cảnh báo/revoke, review theo runbook |
| AUTH-43 | Service account dùng privilege toàn DB để gửi email | Least privilege/service identity review |
| AUTH-44 | Queue message giả khai `approval=true` | Worker xác minh approval từ nguồn tin cậy |
| AUTH-45 | Người sửa policy có thể xóa audit log | Separation of duties chặn |
| AUTH-46 | User không còn consent cho một purpose liên quan | Processing gate không tự dùng permission cũ |
| AUTH-47 | Bản ghi bị hạn chế xử lý nhưng role vẫn có quyền đọc thường | Restriction gate chặn đường dùng tương ứng |
| AUTH-48 | Analyst join dữ liệu giả danh với crosswalk | Không có quyền ghép mặc định |
| AUTH-49 | Báo cáo aggregate nhóm một người | Disclosure guard ngăn suy ra cá nhân |
| AUTH-50 | Một worker bulk delete đã duyệt bị sửa danh sách ID sau approval | Scope binding/version và recheck chặn |
| AUTH-51 | API dùng UUID khó đoán nhưng không check object-level | Test BOLA vẫn thất bại |
| AUTH-52 | Người dùng tự gửi purpose ID được duyệt của bộ phận khác | Backend không tin context client |
| AUTH-53 | Một account có role VIEW và DELETE trên hai hệ thống khác | Không tự kết hợp thành EXPORT trên hệ thứ ba |
| AUTH-54 | Schema phân quyền mới không cập nhật worker cũ | Contract/test phát hiện privilege drift |
| AUTH-55 | Người quản trị DB có thể đọc dữ liệu nhạy cảm ngoài nhiệm vụ | Break-glass/privileged access review, audit phù hợp |
| AUTH-56 | Sau thay đổi IAM, web và mobile nhận quyền khác nhau | Policy nhất quán, không cache quyền cũ |
| AUTH-57 | Cùng một action được gọi qua REST và GraphQL | Mọi entrypoint đều check object/action/fields |
| AUTH-58 | Audit ghi nguyên email, số điện thoại và CSV | Audit minimization test fail |
| AUTH-59 | API trả 403 kèm thông tin người ngoài tenant | Error handling không lộ dữ liệu |
| AUTH-60 | Bộ test unit pass nhưng file export ở object storage là public | Integration/runtime test chặn phát hành |

**Điều kiện kiểm thử:** dùng dữ liệu tổng hợp/giả lập, tenant A/B, chủ thể nhiều lớp, quyền có/không có, thời hạn, trạng thái consent/rights và job export. Mỗi case cần expected *action-resource-field-tenant-purpose*, trạng thái nguồn quyền và **bằng chứng tại điểm thực thi**. Không chỉ kiểm tra UI hoặc response HTTP 200/403.

## 33. Case study xuyên suốt: nền tảng đào tạo cho ba trường

### 33.1. Bối cảnh

Nền tảng A phục vụ Trường X, Y và Z. Các thành phần:

- `identity_service`: email, phương thức đăng nhập, trạng thái;
- `learning_service`: ghi danh, bài học, bài nộp;
- `grade_service`: điểm, lịch sử sửa;
- `certificate_service`: chứng chỉ đã cấp;
- `support_crm`: ticket và dữ liệu liên hệ;
- `analytics_warehouse`: báo cáo theo trường;
- `export_worker` và object storage: file tải;
- `rights_orchestrator`: yêu cầu dữ liệu và xóa;
- `backup_archive`: bản sao để phục hồi.

Ban đầu đội sản phẩm cấp một role `school_manager` cho giáo viên chủ nhiệm và Support. Role này gọi được `GET /students`, `PATCH /students`, `GET /students/export` và `DELETE /students`. Các API chỉ kiểm tra role, không xét trường, lớp, tenant hay mục đích.

### 33.2. Các sự cố giả định

1. Nhân viên Support Trường X xuất nhầm danh sách chứa email và điểm của cả Trường Y.
2. Giảng viên Trường Y sửa điểm khóa đã chốt mà không có review.
3. Nhà phân tích tải raw CSV rồi chuyển sang CRM tiếp thị.
4. Học viên yêu cầu xóa, Support xóa tài khoản nhưng warehouse giữ dữ liệu.
5. Sau khi restore backup, một hồ sơ đã xử lý yêu cầu xóa xuất hiện lại.
6. Đội SRE cấp admin token cho một công cụ debug chưa có TTL.

Các lỗi khác nhau, nhưng có gốc chung: **một quyền “quản lý” được coi là giấy phép cho mọi hành động trên mọi đối tượng**.

### 33.3. Thiết kế lại

| Hành động | Policy mới | Kiểm chứng |
| --- | --- | --- |
| Xem hồ sơ | Theo quan hệ lớp/ticket, tenant, field projection | Không lộ dữ liệu ngoài scope trong JSON |
| Sửa hồ sơ | Field allowlist, source of truth, version | Không sửa role/consent/grade qua endpoint profile |
| Sửa điểm | Teacher assignment, workflow đang mở, reviewer khi cần | Không tự sửa điểm đã phát hành |
| Xuất danh sách | Action riêng; người nhận, purpose, số bản ghi, expiry | Job recheck và file protected |
| Chủ thể lấy bản sao | DSAR workflow tách biệt | Chỉ dữ liệu thuộc quyền, có xử lý người thứ ba |
| Xóa tài khoản | Request/review/execute/verify tách quyền | Data map + reconciliation |
| Warehouse | Aggregate datamart theo mục đích, hạn export | Không đọc raw data khi không được phép |
| Hạ tầng | JIT/break-glass cho nhiệm vụ đặc biệt | Role/TTL/audit, hậu kiểm |

### 33.4. Kết quả chấp nhận trước phát hành

Nhóm thử nghiệm phải chứng minh:

- Giảng viên X không thể thao tác bài của Y, kể cả đổi ID qua URL.
- Support chỉ nhận đúng các trường theo ticket và không thấy dữ liệu sức khỏe.
- Các endpoint REST/GraphQL/BI đều dùng kiểm soát cùng ý nghĩa.
- Export raw dataset không dùng quyền VIEW; approval ràng buộc đúng scope/recipient.
- File download chỉ do đúng người được phép lấy, trong thời hạn, và bị xóa theo policy.
- Không có `SELECT *` trên warehouse dùng bởi dashboard chỉ cần số liệu tổng hợp.
- Sửa điểm chỉ với version và vai trò có thẩm quyền; có luồng đính chính.
- Khi nhận yêu cầu xóa, trạng thái vẫn “đang xử lý” nếu bên nhận/backup còn bước.
- Replay/restore không phục hồi sai dữ liệu/quyền cũ.
- Nhân sự đổi vai trò mất quyền cũ; tài khoản service bị giới hạn.
- Có log sự kiện quyền tối thiểu, không có payload nhạy cảm.
- Hồ sơ risk/legal/notice/phê duyệt được kiểm tra theo hoạt động thật.

**Chấp nhận nghiệp vụ không đồng nghĩa đã chứng minh mọi nghĩa vụ pháp lý**. Cần các owner đánh giá phần liên quan và ghi rõ rủi ro còn lại/điểm chưa xử lý.

## 34. Governance: người chịu trách nhiệm và quản lý thay đổi policy

| Vai trò | Việc cần quyết định/thực hiện |
| --- | --- |
| Product Owner | Nhiệm vụ nào cần xem/sửa/xuất/xóa, vì sao cần |
| Data Owner | Loại dữ liệu, nguồn, trường, mức nhạy cảm và giới hạn |
| Privacy/Legal | Purpose, điều kiện xử lý, quyền và ngoại lệ theo luật |
| IAM/Security | Role/ABAC, least privilege, SoD, privileged access |
| Engineering | PEP/PDP, object checks, field projection, workflow |
| Data/BI | Warehouse, crosswalk, datamart, aggregate/export scope |
| SRE/Operations | Service identity, queue, backup, break-glass, restore |
| Support/DSAR | Xác minh, phân loại, giao tiếp trạng thái và escalation |
| QA | Test matrix, negative tests, regression, runtime |
| Procurement/Vendor | Bên nhận, hợp đồng, quyền và offboarding |
| Leadership | Nguồn lực và quyết định rủi ro trong thẩm quyền phù hợp |

### 34.1. Quy trình sửa policy

Một yêu cầu “mở quyền export cho giảng viên” cần **change request** nêu mục đích, dữ liệu, số người, tenant, người nhận, thời hạn, đánh giá rủi ro và chủ thể bị ảnh hưởng. Review không chỉ xem role mới mà cần xem **mọi endpoint**, warehouse, SDK, batch và file output. Khi đổi action catalog, contract, hoặc role mapping, phải cập nhật test và evidence.

### 34.2. Không mở rộng vì “cần nhanh”

Khi mục đích chỉ là xem số liệu hoàn thành, có thể giảm nhu cầu quyền bằng một report tổng hợp và không cấp raw export. **Giảm nhu cầu quyền thường hiệu quả hơn tạo thêm quy trình phê duyệt phức tạp cho một thao tác không cần thiết.**

## 35. Quy trình triển khai và đánh giá tại SDLC

```mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ"] --> B["Phân loại data + action + tenant + purpose"]
    B --> C["Legal/Privacy Review theo trường hợp"]
    C --> D["RACI / Role+ABAC+ReBAC / SoD Design"]
    D --> E["PEP/PDP + Database + Job/Storage Controls"]
    E --> F["Unit + API + Object + Field + Workflow Tests"]
    F --> G{"Có bypass, thiếu evidence hay tác động chưa xử lý?"}
    G -->|"Có"| H["Sửa policy/code/scope; đánh giá lại"]
    H --> D
    G -->|"Không"| I["Release gate + phê duyệt"]
    I --> J["Canary an toàn + runtime verification"]
    J --> K["Access reviews + incident/rights feedback"]
    K --> B
```

### 35.1. Gate trước khi merge

- Action mới phải khai báo resource, role, tenant và policy tương ứng.
- DTO mới có trường nhạy cảm phải có projection và test.
- Endpoint hỗ trợ export/file phải có authorization riêng và lifecycle của bản sao.
- Sửa/xóa phải có owner, version/approval và ảnh hưởng downstream.
- SQL/IAM/RLS/worker token phải có negative tests đúng actor.
- Policy change phải có version, người phê duyệt và phương án thu hồi.
- Không sử dụng dữ liệu thật cho kiểm thử khi chưa đáp ứng điều kiện; ưu tiên dữ liệu tổng hợp.

### 35.2. Runtime verification

Kiểm tra actual API payload, DB grants, object storage ACL, job worker behavior, file expiry và audit. **Không coi “unit test xanh” là bằng chứng đầy đủ** nếu một endpoint khác vẫn trả payload nhạy cảm hoặc object storage cho phép tải công khai.

## 36. Những phản mẫu phổ biến

| Phản mẫu | Vì sao rủi ro | Hướng cải thiện |
| --- | --- | --- |
| `isAdmin=true` cho mọi hành động | Tăng blast radius | Action-specific permissions |
| VIEW ⇒ EXPORT | Xuất tạo bản sao ngoài tầm kiểm soát | Export gate/recipient/expiry riêng |
| EDIT ⇒ DELETE | Sửa và phá hủy khác hệ quả | Lifecycle workflow và SoD |
| Ẩn nút thay vì kiểm tra API | Có thể gọi endpoint trực tiếp | Backend enforcement |
| UUID khó đoán là đủ | Không giải quyết BOLA | Object-level authorization |
| Check tenant ở UI | Client có thể sửa request | Resolve tenant ở backend/DB |
| `PATCH` mọi field | Mass assignment và sai tính toàn vẹn | Field allowlist |
| “Read-only warehouse” = không xuất | SELECT có thể tạo bản sao | Export/output control |
| Query dưới quyền admin chung | Vượt least privilege | Service identity theo nhiệm vụ |
| Approval không gắn scope | Có thể thay ID/recipient sau duyệt | Bound approval + recheck |
| File URL tồn tại nhiều tháng | Download không kiểm soát | Short expiry, owner check, cleanup |
| Xóa một DB là xong | Còn cache/warehouse/vendor | Deletion graph/reconciliation |
| Bỏ qua backup/replay | Dữ liệu có thể hồi sinh | Rights reapply controls |
| Người tự duyệt export của mình | Mất separation of duties | Reviewer độc lập khi policy yêu cầu |
| Consent=true cho mọi thao tác | Consent không cấp quyền nhân viên | Purpose + actor gates tách |
| Audit chứa payload nguyên hồ sơ | Tạo kho PII mới | Minimal metadata và retention |
| Privileged access vĩnh viễn | Rủi ro lạm dụng/chiếm quyền | JIT/expiration/access review |
| 403 trả toàn bộ object lỗi | Tiết lộ dữ liệu khi deny | Safe error handling |
| “Không có user report nên an toàn” | Lỗ hổng có thể không bị phát hiện | Negative tests và giám sát |
| Dùng phê duyệt pháp lý cho mọi click | Quy trình chậm, khó vận hành | Phân tầng theo rủi ro, policy tự động nơi phù hợp |

## 37. Checklist triển khai tách quyền xem, sửa, xuất và xóa

- [ ] Có catalog **action riêng** cho VIEW, EDIT, EXPORT, DELETE và thao tác nhạy cảm khác.
- [ ] Có data classification, tenant, object owner, field sensitivity và purpose registry.
- [ ] Phân biệt quyền kỹ thuật với điều kiện xử lý/căn cứ pháp lý và consent khi áp dụng.
- [ ] Chính sách **deny by default**, least privilege và chỉ cấp theo nhiệm vụ.
- [ ] Có RBAC cho vai trò, ABAC cho ngữ cảnh, ReBAC cho quan hệ bản ghi khi cần.
- [ ] Mọi endpoint REST/GraphQL/BI/backend đều kiểm tra đúng object/action/field.
- [ ] Không dựa vào nút ẩn, UUID hoặc client-supplied tenant/purpose để cấp quyền.
- [ ] API VIEW chỉ trả trường được phép, không mask-only ở frontend.
- [ ] Search/list/detail kiểm tra chống enumeration, cross-tenant và dữ liệu nhạy cảm.
- [ ] EDIT có field allowlist, source of truth, version và quy trình đính chính.
- [ ] Không cho user đổi role, tenant, owner hoặc consent qua endpoint profile thông thường.
- [ ] EXPORT có permission riêng, source/purpose/recipient/field/row/volume/expiry rõ.
- [ ] Export worker kiểm tra quyền lại lúc chạy, không tin approval queue đã cũ.
- [ ] File tải có quyền object cụ thể, hạn lưu, bảo vệ và quy trình cleanup.
- [ ] Có kiểm soát output CSV/Excel/JSON/PDF, file sharing và chống formula injection phù hợp.
- [ ] Bulk action xét **mọi** bản ghi, không duyệt một ID rồi cho qua danh sách.
- [ ] DSAR request, review, execute và verify là những quyền/lớp việc riêng.
- [ ] DELETE/ERASURE xử lý điều kiện pháp lý, retention, scope và ngoại lệ.
- [ ] Có deletion graph gồm source, cache, index, warehouse, vendor, backup và replay.
- [ ] Không tuyên bố đã xóa xong trước khi có kết quả đối soát đúng phạm vi.
- [ ] Có SoD/approval độc lập khi tác vụ đủ rủi ro, tránh tự phê duyệt.
- [ ] Có JIT/break-glass theo runbook, TTL, reason và review sau sử dụng.
- [ ] Account dịch vụ, cron, ETL, queue và DB roles theo nguyên tắc tối thiểu.
- [ ] Analytics/AI/BI có quyền theo purpose, field và người nhận, không read-all theo mặc định.
- [ ] Có kiểm soát vendor, chuyển dữ liệu và mục đích tiếp nhận khi liên quan.
- [ ] Audit đủ hành động, scope, người, policy version, kết quả mà không chép payload PII.
- [ ] Lịch access review/thu hồi khi đổi vai trò, offboarding và hết hợp đồng.
- [ ] Tình huống BOLA, BFLA, IDOR, mass assignment, stale token, cross-tenant đều được test.
- [ ] Kiểm tra runtime file export, signed URL, RLS, DB grants và storage ACL.
- [ ] Có owner cho policy, phát hành và khắc phục rủi ro chưa đạt.
- [ ] Pháp lý/Privacy review thực hiện theo khung áp dụng; không coi kỹ thuật là kết luận tuân thủ.

## 38. Câu hỏi tự kiểm tra

1. Vì sao nhân viên xem hồ sơ hợp lệ chưa chắc được tải CSV toàn bộ hồ sơ?
2. Phân biệt tác động privacy của VIEW, EDIT, EXPORT và DELETE.
3. Điều gì khác nhau giữa `profile.edit` và `grade.edit`?
4. Tại sao một chủ thể yêu cầu xóa không có nghĩa được phép gọi ngay DELETE ở database?
5. BOLA khác BFLA ở điểm nào? Nêu mỗi loại một ví dụ.
6. Vì sao UUID khó đoán không thay thế object-level authorization?
7. Một API chỉ ẩn trường sức khỏe ở frontend có an toàn không?
8. Khi một giảng viên đổi lớp, chính sách ABAC/ReBAC nên thay đổi thế nào?
9. Một JWT có role teacher có chứng minh giáo viên được sửa mọi bài không?
10. Vì sao phải kiểm tra hành động riêng, tenant và purpose cùng lúc?
11. Một export job được duyệt trước khi người gửi nghỉ việc; worker cần kiểm tra gì lúc chạy?
12. Khi đã thu hồi download link, có thể bảo đảm bản sao người khác đã tải biến mất không?
13. Bản ghi consent có thể được sửa qua endpoint chỉnh sửa hồ sơ chung không?
14. Những trường nào nên có trong audit mà không tạo bản sao PII mới?
15. Vì sao RLS ở một bảng không bảo vệ file export và dữ liệu object storage?
16. Một bảng có ID giả danh có thể cần quyền riêng cho crosswalk ra sao?
17. Vì sao một tác vụ xóa cần phân biệt review phạm vi, execute và verify?
18. Maker-checker có tác dụng gì, và khi nào cần áp dụng theo rủi ro?
19. Step-up MFA có làm một mục đích xuất dữ liệu trở nên hợp lệ không?
20. Khi quy định lưu giữ yêu cầu giữ một phần chứng từ, có thể phản hồi yêu cầu xóa thế nào cho trung thực?
21. Nếu data warehouse vẫn có dữ liệu sau xóa nguồn, ai phải đối soát?
22. Phần nào của policy phải được lấy từ backend và không tin client?
23. Làm sao kiểm tra không có bypass quyền qua GraphQL và worker?
24. Lý do gì khiến một action được allow ở staging nhưng deny ở production?
25. Hai thao tác đều được gọi là “Download” nhưng khác người nhận/mục đích sẽ cần quyền như thế nào?

## 39. Bài tập thực hành tổng hợp

Một nền tảng học tập có:

- `students_api` với `GET/PATCH/DELETE /students/:id`;
- `grades_api` với lịch sử điểm và chứng chỉ;
- `teacher_assignment_service` quản lý lớp được phân công;
- `support_crm` quản lý ticket;
- `analytics_warehouse` chứa tiến độ/điểm tổng hợp và raw rows;
- `export_worker` tạo CSV/PDF trong object storage;
- `rights_orchestrator` tiếp nhận yêu cầu truy cập/xóa;
- `backup_archive` chứa snapshot.

Các nhân sự gồm: học viên, giáo viên, Support, học vụ, nhà phân tích, SRE, Privacy reviewer và Data Owner. Có ba tenant: Trường X, Y, Z. Một nhân viên Support X được cấp `admin=true` và có thể export danh sách Y. Một giáo viên được sửa điểm đã khóa. Người dùng xóa tài khoản nhưng điểm còn ở warehouse và CRM. Worker export sử dụng approval cũ sau khi nhân viên đổi vai trò.

**Hãy thực hiện:**

1. Lập **ma trận actor × action × resource × field × tenant × purpose** cho ít nhất tám vai trò.
2. Tách `profile.view`, `profile.edit`, `grade.edit`, `export.aggregate`, `export.personal_rows`, `delete.request`, `delete.review`, `delete.execute`.
3. Vẽ data-flow và chỉ ra các điểm PEP, PDP, PIP và PAP, cùng nguồn dữ liệu tin cậy của thuộc tính.
4. Thiết kế API trả hồ sơ Support chỉ gồm **trường tối thiểu** khi có ticket đã xác minh.
5. Viết một câu SQL xem điểm theo assignment và tenant, cùng câu update có expected version.
6. Thiết kế workflow export có approval ràng buộc scope, kiểm tra lại trước chạy và download có TTL.
7. Thiết kế deletion graph cho source, cache, warehouse, feature, CRM và backup; nêu trạng thái partial.
8. Xây test BOLA/BFLA, field tampering, mass assignment, cross-tenant, bulk export và stale job.
9. Viết ít nhất **15 ca kiểm thử âm tính** có expected deny và evidence tại backend.
10. Phân tích một tình huống consent cho tiếp thị bị rút nhưng chứng chỉ còn phải lưu theo điều kiện hợp lệ.
11. Đề xuất quyền JIT/break-glass cho SRE khi restore mà không mặc định mở nội dung hồ sơ.
12. Lập audit schema không lưu payload, có policy version và scope.
13. Nêu cách thực hiện access review và thu hồi khi nhân viên đổi role, vendor hết hợp đồng.
14. Xác định tác vụ nào cần SoD/approval độc lập và giải thích bằng tác động tới chủ thể.
15. Chọn những kiểm thử đưa vào CI/CD và những kiểm thử phải làm ở môi trường tích hợp hoặc diễn tập restore.

**Tiêu chí đánh giá:** Lời giải tốt phải chứng minh quyền theo **hành động nguyên tử, đối tượng, tenant, field, purpose và điều kiện**, có từ chối mặc định, không có đường bypass qua job/DB/storage, và hoạt động export/xóa được kiểm soát theo vòng đời cùng bằng chứng đủ giải trình.

## 40. Ghi nhớ và tài liệu tham khảo

- **Xem, sửa, xuất, xóa là bốn quyền khác nhau.** Không suy quyền cao hơn từ quyền thấp hơn.
- **Quyền phải gắn với dữ liệu và ngữ cảnh:** record, field, tenant, class, purpose, recipient và trạng thái hiện hành.
- **Authentication không phải authorization**; biết ID hay có JWT không tự cấp quyền truy cập object.
- **Deny by default và kiểm tra ở backend** cho mọi đường: REST, GraphQL, SQL, BI, queue, export và storage.
- **Quyền export riêng** vì file có thể rời hệ thống, được sao chép và rất khó thu hồi.
- **Quyền DELETE riêng** vì cần xem điều kiện, nghĩa vụ lưu, chủ thể, đích và bằng chứng; DSAR request không tự là DELETE privilege.
- **Maker-checker, JIT và break-glass** là những công cụ theo rủi ro; không thay căn cứ xử lý hoặc trách nhiệm các bên.
- **Consent và quyền kỹ thuật khác nhau**; cả processing eligibility và actor authorization đều cần hợp lệ.
- **Audit phải đủ giải trình nhưng không tạo kho PII mới.**
- **Kiểm chứng phải gồm test đường sai và runtime**, đặc biệt cross-tenant, BOLA/BFLA, job cũ, bulk actions, file tải và khôi phục.

**Nguồn chính thức và tài liệu kỹ thuật để đối chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2025-qh15-45578-57730?format=pdf) — đặc biệt Điều 4, 9, 18, 19 và 37.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân, đối chiếu các quy định liên quan.
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Điều 5, 6, 9, 12–23, 25 và 32.
4. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny by default, permission checks on every request.
5. [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) — kiểm tra quyền hành động theo từng object.
6. [OWASP Authorization Patterns Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html) — PEP, PDP, PIP, PAP và service-level enforcement.
7. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — kiểm soát AC-3, AC-5, AC-6 về access enforcement, separation of duties và least privilege.

Đây là bài học và hướng dẫn thiết kế, **không phải kết luận pháp lý cho hệ thống cụ thể**. Khi triển khai phải đối chiếu luật áp dụng, hoạt động thực tế, vai trò các bên, dữ liệu, quyền chủ thể và các quy trình được phê duyệt.

Câu hỏi cuối cùng cho mỗi endpoint và tác vụ xử lý dữ liệu: **“Người hoặc dịch vụ này có cần và được phép thực hiện chính xác hành động này trên đúng trường, đúng bản ghi, đúng tenant, đúng mục đích — tại thời điểm này — và chúng ta có bằng chứng rằng mọi đường khác đều bị chặn không?”**

