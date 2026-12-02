# Thu hồi quyền khi thay đổi vai trò

> **Chương:** Truy cập và ủy quyền  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa thu thập, minh bạch, thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động. Bài học tập trung vào **cách thu hồi hoặc điều chỉnh quyền truy cập dữ liệu cá nhân khi người dùng, nhân viên, đối tác hoặc dịch vụ thay đổi vai trò, nhiệm vụ, phạm vi và quan hệ với tổ chức**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **thay đổi vai trò phải kích hoạt đánh giá lại quyền**, không chỉ cập nhật tên chức danh trong hệ thống nhân sự.
2. Phân biệt **xác thực, ủy quyền, quyền được gán, quyền có hiệu lực, phiên truy cập, quyền truy cập dữ liệu đã xuất** và trách nhiệm xử lý dữ liệu khi quyền chấm dứt.
3. Thiết kế quy trình **Joiner–Mover–Leaver (JML)** cho các trường hợp tuyển mới, chuyển nhóm, đổi chức danh, bàn giao, nghỉ việc, kết thúc hợp đồng, tạm quyền và chuyển tenant.
4. Theo dõi quyền từ **nhóm, vai trò, quyền trực tiếp, phân quyền theo thuộc tính, quyền thừa kế, quyền được ủy nhiệm, API token, service account, liên kết chia sẻ và bên nhận ngoài tổ chức**.
5. Lựa chọn cơ chế **thu hồi theo sự kiện, giới hạn phiên, kiểm tra quyền tại tài nguyên, đồng bộ IdP/SCIM, cache invalidation và đối soát** phù hợp với kiến trúc thực tế.
6. Thiết kế **kiểm thử tích cực, tiêu cực, đồng thời, bất đồng bộ và phục hồi**, đặc biệt cho API, data warehouse, object storage và dữ liệu cá nhân nhiều tenant.
7. Ghi nhận **bằng chứng, owner, KRI/KCI, rủi ro còn lại và ngoại lệ có giới hạn**, bảo vệ chính audit log khỏi trở thành kho dữ liệu nhạy cảm mới.
8. Áp dụng trong **case study nền tảng học trực tuyến** và xây checklist thu hồi quyền có thể nghiệm thu.

## 1. Tình huống mở đầu: đã chuyển bộ phận nhưng vẫn đọc được toàn bộ hồ sơ

Một nền tảng học trực tuyến có nhân viên Minh từng làm **hỗ trợ học viên**. Vì phải xử lý yêu cầu sửa điểm, tài khoản của Minh được gán:

- Vai trò trong công cụ support, có thể mở ticket và xem trạng thái tài khoản.
- Thành viên nhóm IAM được cấp quyền đọc một số bảng dữ liệu học tập.
- Quyền truy cập dashboard BI có dữ liệu theo người học.
- Một liên kết tệp xuất CSV từ đợt xử lý trước.
- Quyền trong công cụ đối tác xử lý yêu cầu.
- Phiên SSO trên máy làm việc và token API của một script nội bộ.

Hôm nay Minh được chuyển sang **đội nội dung**, công việc mới chỉ cần số liệu tổng hợp theo khóa. Hệ thống nhân sự đổi nhãn vai trò từ Support sang Content Editor. Trang console chính cũng ẩn menu hỗ trợ.

Tuy nhiên, nhóm IAM cũ vẫn còn; token cũ còn sử dụng được; link CSV chưa hết hiệu lực; BI dùng một hệ thống phân quyền riêng. Minh có thể đọc hồ sơ chi tiết dù mục đích công việc đó đã chấm dứt.

**Vấn đề quyền riêng tư:** một người có thể được xác thực hoàn toàn hợp lệ nhưng **không còn lý do nghiệp vụ thích hợp để truy cập dữ liệu cá nhân**. Thu hồi quyền phải xét **quyền có hiệu lực trên mọi đường truy cập**, không chỉ thay nhãn chức danh hoặc ẩn một nút giao diện.

Trả lời câu hỏi: “Thay đổi vai trò hoàn tất khi nào?” không nên dựa vào trạng thái ticket nhân sự **CLOSED**, mà cần bằng chứng quyền cũ đã bị loại hoặc giới hạn trong những hệ thống thuộc phạm vi, kể cả session, bản dẫn xuất và các bên nhận cần phối hợp.

## 2. Thu hồi quyền trong privacy khác gì vô hiệu hóa tài khoản?

**Thu hồi quyền khi thay đổi vai trò** là hoạt động loại bỏ, giới hạn, thay thế hoặc đặt lại những quyền **không còn cần hoặc không còn được phép** dựa trên trạng thái nhiệm vụ, mối quan hệ, mục đích xử lý, nhóm người có dữ liệu và phạm vi tổ chức.

Thay đổi vai trò không nhất thiết đồng nghĩa khóa tài khoản:

- Nhân viên từ support sang nội dung có thể vẫn dùng SSO, email và công cụ làm việc chung nhưng **không còn quyền xem hồ sơ học viên chi tiết**.
- Giảng viên thôi phụ trách lớp A nhưng tiếp tục dạy lớp B cần **mất quyền ở lớp A**, giữ đúng quyền ở lớp B.
- Nhà thầu kết thúc hợp đồng có thể phải chấm dứt quyền truy cập, token và tích hợp được cấp theo quan hệ đó.
- Người học trở thành trợ giảng có thể có **hai tập quyền được thẩm định riêng**, không mặc nhiên được xem dữ liệu mọi bạn học.
- Nhân viên nghỉ phép dài hoặc đổi trạng thái làm việc có thể cần tạm giới hạn những quyền nhạy cảm theo quy định nội bộ phù hợp.

### 2.1. Các khái niệm không được đánh đồng

| Khái niệm | Nghĩa | Hệ quả khi đổi vai trò |
| --- | --- | --- |
| **Identity** | Danh tính hoặc principal được hệ thống nhận biết | Có thể giữ nguyên dù vai trò thay đổi |
| **Authentication** | Bằng chứng đang đăng nhập/xác thực | Đăng nhập thành công không tự chứng minh quyền công việc |
| **Authorization** | Quyết định có được thao tác trên tài nguyên trong ngữ cảnh hiện tại | Phải phản ánh vai trò, mục đích, đối tượng và trạng thái mới |
| **Role** | Nhóm nhiệm vụ hoặc tập quyền trong mô hình tổ chức | Cần đối chiếu vai trò thực và quyền cấp ra |
| **Entitlement/grant** | Quyền được gán trực tiếp hoặc gián tiếp | Phải kiểm tra quyền cũ còn hiệu lực không |
| **Session/token** | Vật chứng cho phiên hoặc khả năng gọi API | Có thể còn hiệu lực khi nhóm đã bị bỏ nếu hệ thống không kiểm tra lại |
| **Effective access** | Những gì principal thực sự đọc/sửa/xuất được | Kết quả cuối phải kiểm chứng qua tài nguyên |
| **Data copy/export** | Dữ liệu đã sao chép, tải về hoặc chia sẻ | Thu hồi quyền nguồn không tự thu hồi mọi bản sao |
| **Access review** | Rà soát quyền có căn cứ theo nhiệm vụ | Cần dựa vào quyền có hiệu lực, không chỉ danh sách vai trò danh nghĩa |

### 2.2. Nguyên tắc dữ liệu cá nhân: đúng người chưa đủ

Một quyết định truy cập cần xem:

1. **Actor:** ai đang yêu cầu?
2. **Action:** muốn đọc, sửa, tải, chia sẻ hay phê duyệt gì?
3. **Resource:** hồ sơ, file, bản ghi, report hoặc hệ thống nào?
4. **Context:** tenant, lớp, case, thời gian, thiết bị và tình trạng hợp lệ?
5. **Purpose:** mục đích nghiệp vụ đã được thẩm định có phù hợp không?
6. **Relationship:** actor còn thuộc nhóm, được giao case/lớp hoặc hợp đồng còn hiệu lực không?

Khi một trong những điều kiện thay đổi, **quyền có thể cần được tính lại ngay**, kể cả khi danh tính và mật khẩu không đổi.

## 3. Vì sao quyền tồn tại sau khi vai trò đã đổi?

Quyền có thể nằm trong nhiều lớp mà một thay đổi HR hoặc một nút “remove role” không bao phủ hết.

### 3.1. Các nguồn quyền

| Nguồn | Ví dụ quyền còn sót | Cần kiểm tra |
| --- | --- | --- |
| **Directory/IdP groups** | Nhóm Support-PII còn tồn tại | Membership thực và đồng bộ xuống ứng dụng |
| **App-local roles** | Tài khoản trong CRM/support console còn role riêng | Quyền tại từng ứng dụng/SaaS |
| **Direct grants** | Database GRANT cấp cá nhân | Không phụ thuộc nhóm IAM đã xóa |
| **Role inheritance** | Vai trò Content-Lead vô tình thừa kế Support-Admin | Chuỗi kế thừa và xung đột quyền |
| **ABAC/ReBAC relationships** | Quan hệ teacher_of_class_A hoặc assigned_to_case | Quan hệ có được cập nhật khi đổi nhiệm vụ? |
| **Service account/API key** | Script riêng dùng khóa do nhân viên giữ | Chủ sở hữu, bí mật, phạm vi và phương án luân chuyển |
| **Session/access token** | JWT mang claim cũ hoặc phiên SaaS chưa hết hạn | Cách tài nguyên nhận biết phiên đã đổi quyền |
| **Delegation/shared mailbox** | Quyền đại diện, lịch, thư nhóm, hộp thư hỗ trợ | Có còn quyền xem nội dung người dùng? |
| **Object/file links** | Signed URL, folder share, CSV export | Quyền ở storage và bản sao đã phát tán |
| **Analytics/BI** | Row-level policy cũ hoặc quyền xem dataset | Quyền đọc dữ liệu dẫn xuất, dashboard và download |
| **Vendor/third-party** | Tài khoản đối tác, SFTP, ticketing, processor console | Phối hợp hủy quyền và bằng chứng phản hồi |
| **Backup/offline artifacts** | Local sync, bản backup, mobile cache | Phạm vi có thể thu hồi và cơ chế xử lý bản còn tồn |

### 3.2. Privilege accumulation — tích lũy quyền

Đôi khi mỗi lần chuyển bộ phận chỉ **cộng quyền mới**, không bỏ quyền cũ. Sau nhiều năm, người dùng có hợp các quyền từ Support, Sales, Content, Operations dù thực tế chỉ làm một công việc.

Tình trạng này thường đến từ:

- Không phân biệt quyền theo **vai trò hiện tại** và quyền từng được cấp.
- Nhân sự cập nhật một hệ thống, ứng dụng khác không nhận sự kiện.
- Quản trị viên gán quyền trực tiếp để xử lý nhanh một tình huống rồi quên thu hồi.
- Quyền tạm thời không có mốc kết thúc.
- Quan hệ case/lớp/tenant được lưu trong cache hoặc file cấu hình tách rời.
- Kết thúc hợp đồng không được báo đến nhóm vận hành công cụ vendor.

**Truy cập hiện hữu phải được giải thích bằng nhiệm vụ hiện hữu**, không phải lịch sử từng làm công việc đó.

## 4. Mô hình Joiner–Mover–Leaver (JML) và các biến thể

### 4.1. Ba nhóm sự kiện

| Sự kiện | Ý nghĩa | Trọng tâm privacy |
| --- | --- | --- |
| **Joiner** | Có quan hệ/nhiệm vụ mới | Chỉ cấp quyền cần cho nhiệm vụ, không dùng template quá rộng |
| **Mover** | Chuyển nhóm, chức danh, phạm vi hoặc nhiệm vụ | **Thu hồi quyền cũ**, đánh giá quyền mới, tránh cộng dồn |
| **Leaver** | Kết thúc quan hệ hoặc quyền thực hiện nhiệm vụ | Chấm dứt các đường truy cập, xác định bàn giao và dữ liệu còn lưu |

Không chỉ nhân viên chính thức mới thuộc JML. Đối tượng cần quản trị có thể gồm thực tập sinh, cộng tác viên, tư vấn, vendor agents, giảng viên, trợ giảng, tài khoản trường học, thành viên nhóm hỗ trợ và chủ sở hữu dịch vụ.

### 4.2. Những thay đổi không nhất thiết được HR ghi nhận

- Giảng viên đổi lớp phụ trách giữa học kỳ.
- Người quản trị dự án rời khỏi workstream nhưng vẫn là nhân viên.
- Support agent kết thúc một case có dữ liệu nhạy cảm.
- Thực tập sinh được gia hạn hợp đồng nhưng **đổi phạm vi được phép**.
- User chuyển từ tenant trường A sang trường B.
- Nhân viên tạm thời được phân công xử lý sự cố rồi hết ca.
- Người đại diện của cá nhân mất quyền đại diện hoặc phạm vi ủy quyền thay đổi.
- API service thay mục đích hoặc owner nhưng vẫn dùng credential cũ.

Vì vậy cần **nguồn sự kiện được ủy quyền theo từng loại quan hệ**, không chỉ phụ thuộc file xuất danh sách nhân viên.

### 4.3. Thay đổi vai trò và nghỉ việc là hai tình huống khác nhau

**Mover:** loại bỏ quyền cũ **không còn phù hợp**, chỉ cấp quyền mới khi đủ điều kiện; có thể giữ danh tính, email công việc và những quyền nền tảng.

**Leaver:** kết thúc khả năng sử dụng tài khoản/công cụ theo phạm vi quan hệ đã chấm dứt; xử lý tài khoản, phiên, secrets, ownership của tài nguyên và nhiệm vụ bàn giao phù hợp.

**Quyền bị thu hồi không đồng nghĩa dữ liệu phải xóa hết.** Ticket, hồ sơ học viên và audit log có vòng đời riêng. Khi nhân viên rời vị trí, có thể cần chuyển **chủ sở hữu nghiệp vụ và quyền truy cập hợp lệ** cho người thay thế, không xóa chứng cứ cần giữ hoặc tự sao chép dữ liệu sang hộp thư cá nhân.

### 4.4. Tình huống đặc biệt: tạm nghỉ, quay lại và bổ nhiệm ngắn hạn

Nếu tổ chức quyết định tạm đình chỉ quyền nhạy cảm khi nghỉ dài, chuyển ca hoặc thay đổi quan hệ, điều kiện phải được xác định trong chính sách có thẩm quyền. Việc **khôi phục quyền** cũng cần kiểm tra trạng thái và nhiệm vụ hiện hành, không đơn giản bật lại toàn bộ nhóm cũ.

Quyền tạm nên có **scope, người phê duyệt, điều kiện hết hiệu lực và cơ chế thu hồi tự động khi phù hợp**.

## 5. Bản đồ quyền có hiệu lực — từ Identity tới dữ liệu

### 5.1. Luồng nhiều hệ thống

~~~~mermaid
flowchart TD
    H[HR / nguồn quyết định quan hệ] --> E[Role-change event / case]
    E --> W[Identity governance / workflow]
    W --> IDP[Identity Provider / Directory]
    W --> AP[App-local grants / SaaS]
    W --> DB[(Database / BI / warehouse)]
    W --> ST[(Object storage / shared files)]
    W --> V[Vendor / delegated access]
    IDP --> SSO[SSO sessions / claims]
    SSO --> API[Resource APIs / authz policy]
    AP --> API
    DB --> R[Reconciliation / effective-access tests]
    ST --> R
    V --> R
    API --> R
    R --> A[Evidence, risk status, incident escalation]
    A --> W
~~~~

Mũi tên biểu thị **luồng kiểm soát tham khảo**. Không phải mọi tổ chức đều có đủ hệ thống trên, và một quyết định HR chưa đủ bảo đảm các ứng dụng/vendor nhận thay đổi thành công.

### 5.2. Entitlement inventory

Để thu hồi đáng tin cậy, cần có một danh mục quyền có ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| **Principal/identity ref** | Danh tính người hoặc tài khoản kỹ thuật, có mapping tin cậy |
| **Identity type** | Nhân viên, vendor, service account, người học, giảng viên, tài khoản ủy quyền |
| **System/resource** | App, API, bucket, database, report, vendor console |
| **Grant source** | Nhóm, role, quyền trực tiếp, kế thừa, quan hệ, token, delegation |
| **Entitlement/action** | Read, write, export, approve, impersonate, administer |
| **Scope** | Tenant, lớp, case, project, tập dữ liệu, mục đích |
| **Business justification** | Nhiệm vụ hiện hành nào cần quyền |
| **Owner/approver** | Ai có quyền cấp, duy trì hoặc thu hồi |
| **Effective period** | Điều kiện bắt đầu và kết thúc quyền khi áp dụng |
| **Provisioning mechanism** | IdP, SCIM, API, thao tác thủ công hoặc hệ thống khác |
| **Evidence/method** | Đối chiếu quyền có hiệu lực và kết quả kiểm thử |
| **Privacy classification** | Loại dữ liệu cá nhân và hậu quả nếu quyền dư tồn tại |

Một bảng chỉ liệt kê “Minh thuộc group Content” chưa trả lời quyền đọc từ **grant trực tiếp trong SQL** hoặc file share cá nhân.

### 5.3. Quyền được gán và quyền có hiệu lực

Một principal có thể:

- Không còn group A tại IdP.
- Nhưng còn role local trong hệ thống B.
- Vẫn dùng session có quyền cũ.
- Có link tải tệp đã được tạo.
- Có quyền đọc table qua service credential.

**Trạng thái mong muốn (desired access)** phải được so với **trạng thái thực tế (effective access)**. Đối soát không dừng tại việc API cập nhật nhóm trả thành công.

### 5.4. Dữ liệu đã sao chép ngoài hệ thống nguồn

Thu hồi quyền truy cập không thể bảo đảm **thu hồi tri thức đã được người xem biết** hoặc tất cả bản CSV họ từng tải. Những trường hợp này cần:

1. Hạn chế quyền tải và xuất từ trước.
2. Quản trị tệp theo mục đích, ACL, retention và thiết bị/kênh đã phê duyệt.
3. Kiểm tra bản sao được kiểm soát khi chuyển nhiệm vụ.
4. Xác định quy trình hoàn trả, xóa, lưu có căn cứ hoặc hạn chế sử dụng khi kết thúc vai trò.
5. Không tuyên bố **“mọi dữ liệu đã biến mất”** chỉ vì đã vô hiệu hóa token.

## 6. RBAC, ABAC, ReBAC và policy theo mục đích

### 6.1. RBAC: quyền theo vai trò

**Role-Based Access Control** gán các quyền cho nhóm vai trò, chẳng hạn:

- Support-L1 được xem trạng thái đồng bộ bài.
- Support-L2 có quyền mở chẩn đoán theo case.
- Content Editor được xem số liệu tổng hợp.
- Teacher được xem lớp thuộc phạm vi được giao.

RBAC hiệu quả khi vai trò được định nghĩa và không bị lạm dụng. Tuy nhiên, role **Support-L2** quá rộng nếu cho mọi agent đọc dữ liệu của **mọi learner**.

### 6.2. ABAC và ReBAC: thêm ngữ cảnh

**Attribute-Based Access Control** có thể xét tenant, bộ phận, trạng thái case, nhóm dữ liệu, thời gian hoặc mục đích.

**Relationship-Based Access Control** xét quan hệ: giáo viên đang phụ trách lớp, agent được giao ticket, người đại diện còn quyền trong trường hợp tương ứng.

Ví dụ quyết định:

> Chỉ cho phép agent đọc trạng thái đồng bộ khi **vai trò hỗ trợ phù hợp**, **ticket đang được giao**, **learner thuộc tenant được phục vụ**, **tác vụ thuộc mục đích đã duyệt** và **quyền chưa bị thu hồi**.

Khi agent chuyển sang đội nội dung, điều kiện role và assignment thay đổi; tài nguyên phải **thực hiện lại kiểm tra** ở điểm truy cập.

### 6.3. Purpose-scoped authorization

Một người có quyền đọc thống kê khóa học không có nghĩa được dùng cùng dữ liệu để phân nhóm tiếp thị. Đánh giá quyền privacy phải xét **mục đích nghiệp vụ**, loại dữ liệu và bên nhận.

| Vai trò mới | Mục đích có thể phù hợp | Quyền không nên giữ từ vai trò cũ |
| --- | --- | --- |
| Support → Content Editor | Xem số liệu tổng hợp để cập nhật nội dung | Ticket cá nhân, log thô, file hỗ trợ, export định danh |
| Teacher lớp A → Teacher lớp B | Quản lý học tập lớp B | Hồ sơ và điểm lớp A ngoài phạm vi được phép |
| Analyst → Marketing | Phân tích chiến dịch đã được thẩm định | Truy cập training dataset hoặc score cá nhân cho mục đích cũ |
| Vendor agent → Hết hợp đồng | Không còn nhiệm vụ hỗ trợ | SaaS console, shared folder, API token, VPN, link hỗ trợ |
| Admin tạm → Vai trò thường | Thao tác thường xuyên được phân công | Quyền vượt cấp, impersonation, break-glass grant |

### 6.4. Segregation of Duties (SoD)

Đôi khi hai quyền nếu tồn tại cùng lúc tạo xung đột:

- Vừa phê duyệt quyền của chính mình vừa cấp quyền.
- Vừa xuất dữ liệu nhạy cảm vừa tự phê duyệt chia sẻ bên ngoài.
- Vừa thay điểm vừa phê duyệt kết quả cuối của cùng quy trình.

Khi mover xảy ra, phải kiểm tra **hợp các quyền cũ và mới** có tạo xung đột SoD hay không. Không chỉ lấy danh sách entitlement của role mới rồi cộng vào tài khoản.

## 7. Quy trình thu hồi quyền theo sự kiện vai trò

### 7.1. Những thông tin đầu vào tối thiểu

Một role-change event hợp lệ cần thể hiện:

- Identity/principal chính xác, không chỉ tên hiển thị.
- Vai trò hoặc quan hệ cũ, vai trò mới, nguồn có thẩm quyền.
- Phạm vi tổ chức, tenant, lớp, case hoặc project bị tác động.
- Thời điểm hiệu lực theo quy định nội bộ; trường hợp cần chặn ngay.
- Nhiệm vụ bàn giao, quyền tạm và ngoại lệ cần đánh giá.
- Người phê duyệt/owner và mã thay đổi dùng để đối soát.

Không nên nhận một email tự do “hãy bỏ quyền của Minh” rồi chỉnh mọi tài khoản khớp tên. Thao tác nhận diện sai có thể làm **thu hồi nhầm** hoặc giữ quyền của danh tính cần xử lý.

### 7.2. Trình tự logic

~~~~mermaid
flowchart TD
    A[Nguồn có thẩm quyền phát sinh thay đổi] --> B[Xác minh principal, scope, effective time]
    B --> C[Liệt kê grants và effective access]
    C --> D[Đối chiếu nhiệm vụ mới và SoD]
    D --> E[Đánh dấu / vô hiệu quyền cũ theo policy]
    E --> F[Đồng bộ IdP, SaaS, DB, BI, object, vendor]
    F --> G[Invalidate hoặc giới hạn sessions/tokens/cache]
    G --> H[Test quyền cũ bị từ chối và quyền mới đúng]
    H --> I{Có hệ thống chưa xác nhận?}
    I -->|Có| J[Escalate, giới hạn xử lý, retry/đối soát]
    J --> F
    I -->|Không| K[Phê duyệt kết quả và ghi evidence]
    K --> L[Giám sát drift, quyền tạm và lịch review]
~~~~

### 7.3. Không phải lúc nào cấp mới trước, thu cũ sau

Đối với một số hoạt động, tổ chức cần duy trì dịch vụ trong khoảng bàn giao; với quyền nhạy cảm, **duy trì đồng thời vai trò cũ và mới có thể tạo rủi ro lớn**. Thứ tự phải dựa trên:

1. Mức tác động nếu quyền cũ còn tồn tại.
2. Mức tác động nếu quyền mới chưa sẵn sàng.
3. Có thể bàn giao dữ liệu và nhiệm vụ qua người/nhóm hợp lệ khác không?
4. Điều kiện pháp lý, an ninh và hoạt động kinh doanh được thẩm định.
5. Phạm vi quyền tạm thời có thể giới hạn và theo dõi.

Một yêu cầu “zero downtime” không cho phép mặc định giữ quyền truy cập nhạy cảm vô thời hạn.

### 7.4. Quản lý thay đổi đồng thời

Một người có thể chuyển từ nhóm A sang B, rồi từ B sang C khi job thu hồi sự kiện đầu chưa chạy xong. Cần thiết kế:

- **Nguồn trạng thái mong muốn hiện tại** có thẩm quyền.
- Event có ID/version, xử lý idempotent và thứ tự theo principal khi cần.
- Không cho event cũ **cấp lại quyền đã bị thu hồi**.
- Cơ chế kiểm tra lại trước khi áp dụng grant.
- Đối soát quyền định kỳ hoặc theo tín hiệu lỗi.
- Log đủ xác định action nào được thực hiện và action nào đang pending.

### 7.5. Cần có tiêu chí dừng khi đồng bộ lỗi

Nếu quyền cũ tại vendor không được thu hồi vì API lỗi, không nên ghi “JML completed”. Tình trạng nên là:

- **REVOKE_REQUESTED:** đã gửi yêu cầu.
- **ACKNOWLEDGED:** hệ thống nhận yêu cầu.
- **EFFECTIVE_REVOKED:** đã có bằng chứng quyền không còn hiệu lực theo phương pháp kiểm chứng.
- **PENDING/FAILED:** chưa xác nhận, cần owner và biện pháp giới hạn rủi ro.

Trong trường hợp khẩn cấp hoặc rủi ro cao, có thể cần biện pháp tạm như chặn đường truy cập tại gateway, thu hồi credential hoặc giới hạn tài nguyên theo thẩm quyền, thay vì chờ vendor xử lý mà vẫn cho phép truy cập.

## 8. Identity Provider, SSO và đồng bộ SaaS

### 8.1. IdP chỉ là một phần của bức tranh

Một nền tảng có thể dùng **Identity Provider (IdP)** để quản lý tài khoản, nhóm và single sign-on. Nhưng SaaS B có thể:

- Giữ role riêng.
- Cho phép gán quyền trực tiếp trong ứng dụng.
- Duy trì session riêng sau SSO.
- Có dữ liệu export hoặc API token độc lập.
- Không hỗ trợ thu hồi tức thời qua cơ chế tự động đang dùng.

Vì vậy, xóa user khỏi nhóm tại IdP **không tự chứng minh** user bị từ chối ở mọi SaaS hoặc dữ liệu downstream.

### 8.2. SCIM và provisioning

**SCIM** là giao thức thường dùng để quản lý vòng đời identity giữa các hệ thống, nhưng cấu hình và khả năng của ứng dụng có thể khác nhau.

Cần xác minh:

- Tài khoản và các nhóm/role nào thực sự được đồng bộ?
- Bỏ membership có làm mất **mọi quyền phát sinh** trong ứng dụng không?
- Có quyền app-local hoặc direct grant nằm ngoài SCIM?
- Khi deprovision user, session/app token có bị thu hồi không?
- Job thất bại có được phát hiện, retry và escalated?
- Hệ thống có hỗ trợ trạng thái disabled, role update hoặc chỉ đồng bộ hồ sơ?
- Cơ chế xác minh cuối: truy cập thử hoặc effective permission query.

Không hứa “SCIM đảm bảo thu hồi ngay tức thời” nếu chưa xác minh connector, app, luồng lỗi và cách session được xử lý.

### 8.3. SSO và việc đăng xuất

Đăng xuất khỏi IdP hoặc chặn đăng nhập mới có thể **không kết thúc mọi phiên đã tồn tại** ở các ứng dụng. Một số hệ thống có back-channel logout hoặc quản lý phiên tập trung; hệ thống khác chỉ kiểm tra sau khi phiên hết hạn hoặc được thu hồi tại resource.

Điều cần quan sát là **khả năng thực hiện hành động sau thời điểm vai trò đổi**, không chỉ “đăng nhập lại được hay không”.

### 8.4. Thời hạn thu hồi

Không có một thời hạn kỹ thuật hoặc pháp lý toàn cầu phù hợp cho mọi trường hợp. Chính sách cần xác định **ngưỡng thời gian theo mức rủi ro và nghĩa vụ áp dụng**, cơ chế thu hồi tức thời cho sự kiện cần chặn khẩn cấp và giới hạn/biện pháp bù cho hệ thống không hỗ trợ.

Đừng tự đặt một con số cố định và tuyên bố hợp lệ cho mọi role, tenant, vendor hoặc loại dữ liệu.

## 9. Token, phiên truy cập và cache quyền cũ

### 9.1. Sự khác biệt quan trọng

| Cơ chế | Rủi ro khi đổi role | Hướng kiểm soát |
| --- | --- | --- |
| **Session cookie server-side** | Session lưu quyền cũ trong server state | Thu hồi session/đánh giá lại khi role version đổi |
| **JWT access token tự chứa claim** | Token còn hiệu lực chứa role cũ đến khi hết hạn nếu chỉ kiểm chữ ký | Hạn sử dụng phù hợp, version/revocation check tại resource khi cần |
| **Refresh token** | Có thể tiếp tục cấp access token sau khi quyền thay đổi | Thu hồi/kiểm tra quyền mới khi refresh |
| **API key/PAT** | Không gắn chặt HR role, có thể tồn tại lâu | Inventory, scope, rotate/revoke, owner và kiểm tra sử dụng |
| **Mobile/offline cache** | UI hiển thị dữ liệu đã lưu dù quyền nguồn đổi | Giới hạn đồng bộ/lưu, purge theo thiết kế, cảnh báo giới hạn thu hồi |
| **Authorization cache** | PDP/PEP dùng quyết định allow cũ | Cache invalidation, versioning hoặc kiểm tra theo thời hạn rủi ro |
| **Signed download URL** | Người giữ link có thể tải trong thời gian hiệu lực | Ràng buộc scope, thời hạn, cơ chế thu hồi hoặc gateway check |

### 9.2. JWT không tự có khả năng thu hồi tức thời

Nếu tài nguyên chỉ kiểm chữ ký, audience và expiry của JWT, claim cũ có thể tiếp tục cho phép thao tác đến khi token hết hạn. Muốn thu hồi theo sự kiện nhanh hơn có thể cần:

- Access token ngắn hơn theo rủi ro.
- Session/version check từ nguồn trạng thái quyền.
- Danh sách thu hồi hoặc token introspection nếu thiết kế hỗ trợ.
- Permission check tại API trước thao tác nhạy cảm.
- Cơ chế thay đổi policy/role version và vô hiệu cache.

**Không có biện pháp nào miễn phí:** kiểm tra online cần độ sẵn sàng và thiết kế fail-safe; token rất ngắn có chi phí vận hành và trải nghiệm; revocation list cần lifecycle. Chọn tổ hợp phù hợp và test hành vi thực tế.

### 9.3. Quyền tính ở API, không chỉ trên màn hình

Nếu menu support bị ẩn sau role change nhưng API GET /students/{id}/grades vẫn trả dữ liệu cho session cũ, **quyền chưa được thu hồi**.

Cần kiểm tra:

1. Authorization tại resource/API.
2. Quyền ở database/BI khi actor truy cập qua đường khác.
3. Object/download endpoint và cache/CDN.
4. Tác vụ export, background job hoặc file đã phát.
5. Các consumer nhận claim hoặc role từ JWT cũ.

### 9.4. Mobile và làm việc ngoại tuyến

Một ứng dụng có thể giữ dữ liệu để dùng offline; sau thu hồi tài khoản hoặc chuyển vai trò, máy không có mạng có thể vẫn xem bản đã lưu.

Kế hoạch cần phân biệt:

- **Chặn truy cập mới** tới server.
- **Đồng bộ/xóa cache** khi thiết bị kết nối lại.
- **Giới hạn từ trước** những dữ liệu có thể lưu offline.
- **Giới hạn không thể bảo đảm** với dữ liệu người dùng/nhân viên đã chụp ảnh hoặc sao chép ra ngoài quản lý.

Không khẳng định rằng thu hồi một server token khiến mọi dữ liệu đã được tải xuống biến mất ngay lập tức.

## 10. Thu hồi quyền ở lớp dữ liệu và tài nguyên

### 10.1. Tầng ứng dụng không bao phủ mọi đường

Một nhân viên mất quyền trong support console vẫn có thể truy cập:

- Query tool vào database hoặc data warehouse.
- Dashboard BI có row-level security được cấu hình tách biệt.
- Object storage, document management, shared folder.
- Công cụ log/APM hoặc SFTP.
- Ticketing/SaaS và vendor console.
- Bản export CSV/XLSX hoặc tài liệu trong email/chats.
- Automation hoặc integration đã được cấp credential từ trước.

Phải rà soát theo **luồng truy cập dữ liệu có hiệu lực**, không chỉ theo danh sách màn hình của ứng dụng chính.

### 10.2. Database, warehouse và BI

Các quyền cần kiểm tra:

| Điểm | Ví dụ quyền còn sót | Kiểm chứng |
| --- | --- | --- |
| Database | Direct GRANT SELECT lên bảng hồ sơ | Truy vấn quyền có hiệu lực, thử đọc trong scope kiểm soát |
| Warehouse | Role dataset-reader cũ | Đối chiếu identity mapping và dataset grants |
| BI | Dashboard xem hàng cá nhân, dù console đã ẩn | Thử row-level/object-level security |
| Notebook/workspace | Shared notebook chứa cache dữ liệu | Quyền workspace, dataset và tệp xuất |
| Scheduled report | Email định kỳ gửi dữ liệu theo vai trò cũ | Recipient lists và lịch chạy |
| Data export | Link tải file đã tạo trước đó | Hiệu lực link/ACL và vòng đời bản sao |

Đặc biệt cần kiểm tra **row/column level access**: chuyển vai trò không chỉ bỏ quyền mở dashboard mà có thể cần chuyển từ **dữ liệu định danh** sang **số liệu tổng hợp**.

### 10.3. Object storage và liên kết chia sẻ

Thu hồi membership trong nhóm chính không tự thu hồi:

- ACL trực tiếp gắn người dùng.
- Shared folder/drive có nhóm khác kế thừa.
- Link chỉ cần URL để mở trong thời gian hiệu lực.
- Bản preview hoặc thumbnail trên CDN.
- Bản đã tải về laptop hoặc gửi email.

Cần thiết kế **quyền theo người nhận và tài nguyên**, giới hạn phát tán từ đầu, thu hồi ACL và kiểm tra link khi thay đổi quan hệ.

### 10.4. Quyền trên file người dùng đã upload

File chứng chỉ, bảng điểm, giấy tờ hoặc ảnh có thể chứa dữ liệu nhạy cảm. Người phụ trách hồ sơ thay đổi không có nghĩa file mất owner hoặc quyền được chuyển tự động sang mọi nhân viên nhóm mới.

Một quy trình bàn giao hợp lệ nên:

- Xác định người nhận nhiệm vụ mới có căn cứ.
- Cấp quyền đúng tập file/case được chuyển giao.
- Thu hồi quyền của người không còn nhiệm vụ.
- Không sao chép file sang thư mục cá nhân chỉ để “bàn giao nhanh”.
- Giữ audit/retention/DSAR của dữ liệu theo mục đích, không theo đời tài khoản nhân viên.

## 11. Quyền tạm, ủy quyền, support và break-glass

### 11.1. Quyền tạm phải tự kết thúc hoặc được xác minh kết thúc

Một hỗ trợ khẩn cấp có thể được cấp quyền xem dữ liệu theo một case trong thời gian cần thiết. Nên xác định:

- Ai đề xuất và ai phê duyệt.
- Mục đích, subject, tenant, data category và action.
- Khoảng hiệu lực hoặc điều kiện đóng.
- Quy tắc thu hồi khi kết thúc ticket, ca trực hoặc nhiệm vụ.
- Biện pháp audit và review hậu kiểm.

Không mặc định **ticket đang đóng = quyền đã hết** nếu API và hệ thống phân quyền không liên kết trạng thái đó.

### 11.2. Quyền ủy nhiệm

Một giảng viên có thể nhờ trợ giảng xem bài trong một lớp, hoặc quản trị viên giao quyền thay mặt xử lý hồ sơ. Quyền ủy nhiệm cần:

1. Người cấp có thẩm quyền và phạm vi cấp phù hợp.
2. Người nhận, mục đích, lớp/case/tài nguyên được xác định.
3. Không cho quyền được ủy nhiệm vượt quyền cấp gốc khi không có căn cứ khác.
4. Có khả năng thu hồi khi người cấp mất vai trò hoặc quan hệ kết thúc.
5. Có audit phân biệt **actor thực** với người được đại diện.

Không coi delegation là một vai trò vĩnh viễn.

### 11.3. Break-glass

Quyền khẩn cấp có thể cần cho khắc phục sự cố nhưng phải **không trở thành đường tắt thường xuyên**. Một chính sách có thể yêu cầu:

- Điều kiện sự cố và mục đích đủ cụ thể.
- Đầu mối cấp quyền, hoặc cơ chế khẩn cấp phù hợp.
- Quyền giới hạn và thời gian/điều kiện hết hạn.
- Audit actor, phạm vi, hành động, thời điểm.
- Review độc lập sau sử dụng trong phạm vi thích hợp.
- Thu hồi và kiểm thử quyền sau khi kết thúc.

**Break-glass không phải một lý do để chấp nhận bỏ quyền riêng tư hoặc yêu cầu pháp luật bắt buộc.**

### 11.4. Chuyển từ Support sang Analytics

Một support agent đang có quyền impersonate người học và đọc ticket chi tiết chuyển sang nhóm phân tích. Không nên cho phép họ giữ impersonation **chỉ vì đôi lúc cần kiểm tra dữ liệu**.

Có thể thiết kế quyền mới dựa trên **dataset tổng hợp hoặc giả danh phù hợp**, kết hợp kiểm soát tái định danh và mục đích; không mang theo quyền support cá nhân không còn hợp lệ.

## 12. Service accounts, API tokens và tài khoản phi con người

### 12.1. Vì sao JML truyền thống chưa đủ?

Một nhân viên có thể tự tạo API key cho automation; khi họ chuyển bộ phận, script vẫn chạy dưới:

- Tài khoản cá nhân.
- Service account do họ là owner duy nhất.
- Token được lưu trong CI/CD hoặc notebook.
- Secret trong công cụ vendor hoặc scheduler.

Nếu chỉ bỏ quyền nhân viên trong console, **tác vụ kỹ thuật vẫn có thể truy cập dữ liệu**.

### 12.2. Quy tắc quản trị phi con người

- Mỗi service account có **owner tổ chức và purpose**; tránh chỉ gắn với một người không còn nhiệm vụ.
- Quyền theo tác vụ, tenant/dataset và môi trường; không dùng một key toàn hệ thống nếu không cần.
- Credential được lưu bằng công cụ quản lý bí mật phù hợp, không trong ticket hoặc spreadsheet.
- Có vòng đời, cơ chế rotate/revoke và quản lý phụ thuộc khi đổi owner.
- Thay đổi role/owner kích hoạt **review automation liên quan**.
- Test rằng việc thu hồi credential không vô tình làm hỏng dịch vụ thiết yếu; chuẩn bị bàn giao hoặc cấp mới theo quyền hợp lệ.
- Không giữ một key cũ có quyền rộng “để dự phòng”.

### 12.3. Không đánh đồng nhân viên nghỉ với quyền sở hữu dữ liệu

Một công việc nền tảng có thể cần tiếp tục xử lý tiến độ học để phục vụ người học, dù người viết script đã rời đội. Cần chuyển **ownership của job và dữ liệu** tới người/nhóm có trách nhiệm, thay credential và thu hẹp quyền — không tự xóa dữ liệu người dùng hoặc tắt mọi job mà không đánh giá tác động.

## 13. Vai trò của vendor, khách hàng B2B và quan hệ nhiều tenant

### 13.1. Bên nhận ngoài tổ chức

Nhà thầu hỗ trợ hoặc nhà cung cấp xử lý dữ liệu có thể dùng:

- Tài khoản SaaS trong tổ chức.
- Console riêng của vendor.
- Kênh API/SFTP/VPN.
- Shared folder hoặc inbox nhóm.
- Quyền truy cập do khách hàng doanh nghiệp cấp.

Khi hợp đồng hoặc người phụ trách thay đổi, phải xác định **ai chịu trách nhiệm thu hồi ở từng bên**, phương pháp xác minh và trường hợp không thể thao tác trực tiếp.

### 13.2. Phân biệt revoke request và thực thi thực tế

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Requested** | Đã yêu cầu thu hồi tại vendor |
| **Acknowledged** | Bên nhận xác nhận đã tiếp nhận |
| **Completed claimed** | Bên nhận báo đã thực hiện |
| **Verified in agreed scope** | Có bằng chứng/phương pháp được thỏa thuận cho quyền không còn hiệu lực |
| **Exception / failed** | Chưa hoàn tất, chưa đủ bằng chứng hoặc có sai lệch phải xử lý |

Không nói “đã thu hồi mọi quyền” khi mới có email gửi yêu cầu cho nhà cung cấp. Có thể cần biện pháp bù tạm ở **điểm cấp nguồn truy cập** nếu bên nhận chưa đồng bộ.

### 13.3. Tenant boundary

Trong nền tảng có nhiều trường học, người dùng có thể đổi tổ chức hoặc được phân công sang tenant mới. Cần:

- Gỡ quan hệ/truy cập tenant cũ khi không còn nhiệm vụ.
- Chỉ thêm tenant mới theo ủy quyền của tổ chức tương ứng.
- Kiểm tra quyền ở API, search, BI, export, object storage và cache.
- Không cho thông tin học sinh/giảng viên tenant A xuất hiện ở tenant B vì chung email hoặc một ID dễ đoán.
- Xác định trường hợp người dùng **có quan hệ hợp lệ với nhiều tenant** thay vì luôn buộc chỉ một tenant.

### 13.4. Người quản trị phía khách hàng

Một school admin có thể có thẩm quyền quản lý lớp hoặc người dùng thuộc trường mình, nhưng không tự có quyền **xem yêu cầu hỗ trợ riêng tư, ticket với dữ liệu nhạy cảm, hoặc tài khoản ở trường khác**. Cần đánh giá từng khả năng qua quan hệ và mục đích, không dựa vào nhãn “admin”.

## 14. Bàn giao công việc mà không nhân bản dữ liệu

### 14.1. Những gì nên bàn giao

Khi nhân viên hỗ trợ chuyển vị trí, nhiệm vụ vẫn cần được tiếp tục:

- Danh sách ticket/case đang mở và owner mới.
- Trạng thái xử lý, tác vụ pending và mốc nghiệp vụ.
- Hướng dẫn hoặc tài liệu kỹ thuật cần thiết.
- Các quyền phải cấp cho **người nhận mới** trong phạm vi được phê duyệt.
- Các grants, session, link và quyền ủy nhiệm phải thu hồi đối với người cũ.

**Không cần** tự gửi hàng loạt CSV hồ sơ học viên sang hộp thư cá nhân của người nhận để “sao lưu bàn giao”.

### 14.2. Quyền tài nguyên và quyền con người tách biệt

Một ticket cần tiếp tục tồn tại theo mục đích và retention phù hợp; quyền đọc ticket của nhân viên cũ có thể kết thúc ngay. Mỗi thao tác nên là hành động riêng:

1. Đổi người/nhóm được phân công.
2. Kiểm tra người mới có quyền cần thiết.
3. Thu hồi quyền người cũ và phiên/tệp chia sẻ liên quan.
4. Xác minh không có khoảng trống nguy hiểm hoặc quyền dư cùng tồn tại không được phép.
5. Ghi bằng chứng và đối soát trạng thái trong hệ thống.

### 14.3. Tình huống cần giữ bản ghi audit

Thu hồi quyền của nhân viên không có nghĩa xóa mọi dấu vết ai đã truy cập hồ sơ trước đó. Audit có thể được giữ theo mục đích, điều kiện và lịch lưu đã thẩm định; nó vẫn chứa dữ liệu cá nhân về nhân viên/người dùng và phải được **giới hạn quyền, mục đích, thời hạn**.

## 15. Rủi ro khi thu hồi nhầm hoặc không thu hồi

| Sự kiện | Tác động privacy | Tác động khác | Biện pháp xem xét |
| --- | --- | --- | --- |
| Không gỡ quyền support cũ | Nhân viên tiếp tục xem hồ sơ cá nhân không cần thiết | Lạm dụng dữ liệu, khiếu nại, rủi ro tổ chức | Revoke theo source of truth, effective access test |
| Gỡ nhầm quyền người vẫn phụ trách | Đứt việc hỗ trợ yêu cầu quyền/khắc phục dữ liệu | Gián đoạn dịch vụ | Bàn giao có owner, tránh xử lý theo tên hiển thị |
| Chuyển role rồi vẫn giữ token cũ | API đọc dữ liệu với quyền cũ | Khó kiểm soát phiên, bypass | Token/session revocation hoặc policy check |
| Gỡ role app nhưng không gỡ quyền BI | Tài khoản vẫn đọc dataset | Báo cáo thiếu trung thực | Inventory đa hệ thống, reconciliation |
| Thu hồi quyền nhưng file export còn chia sẻ | Bản sao tiếp tục lộ | Lan truyền dữ liệu | Giới hạn export từ trước, thu hồi link/ACL, retention |
| Vendor không xác nhận thu hồi | Quyền tồn tại ngoài tầm nhìn | Phụ thuộc vendor | Escalation, bù chặn đầu vào và xác minh |
| Cấp role mới trước, giữ role cũ lâu | Tích lũy quyền và xung đột SoD | Tăng đặc quyền ngoài nhiệm vụ | Hạn bàn giao, phê duyệt cụ thể |
| Event cũ chạy lại | Quyền bị gỡ được cấp lại | Khó kiểm toán | Version/state check, idempotency và đối soát |
| Mất quyền của người xử lý DSAR | Yêu cầu quyền không được giải quyết | Trễ nghĩa vụ áp dụng | Reassign workflow và monitor tác vụ pending |

### 15.1. Đánh giá rủi ro từ góc nhìn người có dữ liệu

Một risk statement nên nêu:

> “Do quyền đọc dataset học tập không được thu hồi ở warehouse sau khi nhân viên đổi nhiệm vụ, người đó vẫn có thể truy vấn dữ liệu định danh của người học không liên quan đến công việc mới, dẫn tới sử dụng hoặc tiết lộ ngoài kỳ vọng và làm giảm khả năng kiểm soát thông tin của các cá nhân.”

Không dừng ở:

> “Vi phạm quy trình IT — severity cao.”

Tác động pháp lý, tài chính và uy tín có thể phân tích thêm, nhưng **hậu quả tới cá nhân** là trọng tâm của privacy risk.

### 15.2. Không coi rủi ro còn lại bằng không

Ngay cả sau khi đã revoke các đường truy cập kiểm soát được, vẫn có giới hạn:

- Bản dữ liệu đã tải trước đó có thể không thu hồi hoàn toàn.
- Một hệ thống offline chưa nhận thay đổi.
- Vendor báo đã thu hồi nhưng chưa có phương pháp xác minh đầy đủ.
- Có những bản sao chưa nằm trong inventory.

Hồ sơ quyết định cần ghi **phạm vi đã kiểm chứng, tồn đọng, owner và biện pháp theo dõi**, không tuyên bố đã loại bỏ mọi rủi ro.

## 16. Thiết kế cơ chế thu hồi có thể chứng minh

### 16.1. Desired state và observed state

Một hệ thống quản trị quyền nên phân biệt:

- **Desired access:** quyền được phép dựa trên quan hệ, nhiệm vụ, mục đích và phê duyệt hiện hành.
- **Provisioned grants:** các bản ghi cấp quyền mà những hệ thống đã áp dụng.
- **Effective access:** hành động mà một actor **thực sự** có thể thực hiện ở tài nguyên.
- **Observed evidence:** kết quả kiểm tra, truy vấn quyền, negative test hoặc xác nhận từ hệ thống/vendor.

Ví dụ:

| Lớp | Trạng thái sau chuyển vai trò | Nhận định |
| --- | --- | --- |
| HR / nhiệm vụ | Content Editor | Quan hệ công việc mới đã có hiệu lực |
| IdP | Không còn nhóm Support | Một phần thu hồi đã thực hiện |
| Support SaaS | Role local vẫn là Agent-L2 | Chưa hoàn tất |
| JWT API | Token cũ còn claim Support | Cần kiểm tra hành vi tại resource |
| BI | Người dùng vẫn đọc báo cáo cá nhân | Rủi ro privacy đang tồn tại |
| Warehouse | Direct grant đã bị gỡ | Kiểm tra quyền có hiệu lực |
| Shared folder | Link tệp cũ vẫn mở | Cần xem người nhận, quyền và vòng đời |

**Không nên ghi trạng thái tổng “DONE” khi còn một nguồn quyền quan trọng chưa xác nhận.**

### 16.2. Các điều kiện thu hồi được xem là đạt

Một lần thu hồi có thể cần bằng chứng:

1. **Nguồn sự kiện hợp lệ** và principal chính xác.
2. **Tập quyền phải thu hồi** đã được tính theo scope của quan hệ cũ.
3. Thao tác revoke được gửi tới từng hệ thống cần thiết.
4. Các hệ thống báo kết quả, gồm cả lỗi và những quyền ngoài cơ chế đồng bộ tự động.
5. Session, token, cache và quyền trên tài nguyên được xử lý theo **phương pháp đã duyệt**.
6. Negative tests xác nhận thao tác cũ không còn được phép trong **phạm vi quan trọng**.
7. Những quyền phải tiếp tục ở vai trò mới vẫn hoạt động đúng mà không vượt phạm vi.
8. Các bản export, delegated access, vendor và service credential liên quan được kiểm kê hoặc có kế hoạch xử lý có căn cứ.
9. Những phần chưa thể xác minh được gắn **owner, mức rủi ro, điều kiện hạn chế và thời điểm đánh giá lại**.

Một số kiểm tra có thể là **tự động**, số khác cần người quản trị dữ liệu, owner SaaS hoặc đối tác xác nhận. Không thay toàn bộ bằng một lệnh xóa user rồi cho rằng mọi kênh đã bị chặn.

### 16.3. Idempotency và chống sự kiện đến muộn

Giả sử role change được gửi qua queue:

1. Event E-20 chuyển user từ Support sang Content.
2. Event E-21 chuyển người đó từ Content sang Instructor trong một hoạt động khác.
3. Worker nhận E-21 trước, sau đó mới nhận E-20 vì retry.

Nếu worker **áp vai trò từ event cũ không kiểm tra**, user có thể mất quyền hợp lệ hoặc được cấp lại quyền không còn được phép.

Một thiết kế tốt:

- Mỗi event có **ID ổn định và version/sequence**.
- Processor xử lý trùng theo cách idempotent.
- Đối chiếu **trạng thái mong muốn mới nhất** tại nguồn có thẩm quyền.
- Không dùng event cũ như lệnh cấp quyền tuyệt đối khi state đã thay đổi.
- Kiểm tra lại grants có hiệu lực và phát cảnh báo nếu có drift.
- Ghi trạng thái từng connector thay vì chỉ trạng thái tổng.

### 16.4. Cơ chế dự phòng khi một connector thất bại

Nếu connector tới SaaS không phản hồi:

| Tình huống | Cách xử lý cần xét |
| --- | --- |
| **SaaS trả timeout, không biết đã áp dụng revoke hay chưa** | Giữ trạng thái UNKNOWN/PENDING, truy vấn lại quyền hoặc thử theo phương pháp xác minh |
| **SaaS xác nhận không hỗ trợ remote session revocation** | Xem biện pháp giới hạn tạm ở IdP/gateway và thời hạn phiên đã thẩm định |
| **SaaS giữ direct local role ngoài SCIM** | Chủ hệ thống phải thu hồi role riêng và đối soát |
| **Tác vụ revoke thất bại nhiều lần** | Escalate, tăng giám sát, cân nhắc chặn luồng có rủi ro |
| **Vendor đã báo hoàn tất nhưng quyền vẫn dùng được** | Mở finding/incident review theo tác động, không đóng chỉ dựa trên lời báo |

Đối với quyền có rủi ro cao, không chỉ tạo ticket hẹn sửa ở một ngày sau và để quyền tiếp tục hoạt động khi có biện pháp phù hợp để ngăn rủi ro ngay.

## 17. Kỹ thuật authorization tại resource: deny-by-default và phiên bản quyền

### 17.1. Xác minh liên tục tại điểm truy cập

Một cách quản trị hiệu quả là để API/resource quyết định quyền dựa trên **trạng thái hiện tại**, không chỉ danh sách quyền đã gắn vào token tại thời điểm login.

Các cấu phần thường dùng:

- **PEP — Policy Enforcement Point:** chặn hoặc cho phép thao tác tại API, gateway hoặc storage access layer.
- **PDP — Policy Decision Point:** tính quyết định authorization từ policy và ngữ cảnh.
- **PIP — Policy Information Point:** cung cấp trạng thái quan hệ, tenant, role, purpose và phiên bản.
- **PAP — Policy Administration Point:** nơi quản lý/chấp thuận policy.

Kiến trúc thực có thể gộp hoặc tách các cấu phần; tên viết tắt không tự bảo đảm control hoạt động.

### 17.2. Pseudocode kiểm tra quyền

~~~~python
def may_read_learner_grade(actor, case_ref, learner_ref, lesson_ref, token):
    # Pseudocode đào tạo, không phải mã production.
    if not trusted_authenticator.valid(token):
        return False

    actor_state = identity_directory.current_state(actor.reference)
    if actor_state.disabled or actor_state.suspended_for_sensitive_access:
        return False

    case = trusted_case_store.load(case_ref)
    learner = trusted_learner_store.load(learner_ref)

    if not case.active or not case.assigned_to(actor.reference):
        return False

    if case.subject_ref != learner.reference:
        return False

    if case.tenant_ref != learner.tenant_ref:
        return False

    if not actor_state.has_current_permission("support.grade.read"):
        return False

    if not case.purpose_allowed("diagnose_grade_sync"):
        return False

    if not authorization_state.is_current(token, actor_state.version):
        return False

    return lesson_ref in case.authorized_lesson_scope
~~~~

Các API cần xử lý thêm timeout, khả năng sẵn sàng của nguồn policy, đồng thời, kiểm tra tính xác thực giữa dịch vụ và logic **fail-safe**. Không để một nguồn quyền lỗi dẫn đến mặc định allow trên dữ liệu nhạy cảm.

### 17.3. Policy version không phải giải pháp thần kỳ

Việc so token role_version với phiên bản hiện tại là một **cơ chế có thể dùng** để phát hiện phiên cũ. Nhưng nó chỉ hiệu quả nếu:

- Mọi đường truy cập liên quan kiểm tra phiên bản.
- Cache phiên bản được cập nhật/giới hạn phù hợp.
- Quyền database/BI/storage ngoài API cũng được quản trị.
- Hệ thống vẫn xử lý được thất bại kiểm tra policy theo rủi ro.
- Mỗi thay đổi cần thiết thật sự làm thay đổi version hoặc state.

Nếu một dịch vụ bỏ qua version, người dùng có thể vẫn truy cập dữ liệu thông qua dịch vụ đó.

### 17.4. Fail closed có chủ đích

Khi không xác định được quyền của người yêu cầu, một thao tác đọc/xuất dữ liệu nhạy cảm **không nên mặc định được phép**. Tuy nhiên, phải thiết kế rõ hậu quả vận hành, khả năng phục hồi và đường xử lý có thẩm quyền khi policy service lỗi.

Không hứa rằng **mọi API đều có thể từ chối vô điều kiện** mà không xem xét dịch vụ thiết yếu; cách xử lý sự cố phải được kiến trúc và nghiệp vụ thẩm định riêng, đặc biệt với hoạt động liên quan quyền lợi của người dùng.

## 18. Mẫu cấu hình chính sách và sự kiện chuyển vai trò

### 18.1. YAML: một policy quyền minh họa

~~~~yaml
role_transition_policy:
  id: PRIV-ACCESS-DEMO-009
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  scope:
    principal_types:
      - employee
      - contractor
      - delegated_support_user
    systems:
      - identity_provider
      - support_console
      - grade_api
      - analytics_warehouse
      - business_intelligence
      - document_storage
      - vendor_support_portal
  authoritative_sources:
    employment_relationship: approved_hr_source
    support_case_assignment: trusted_ticket_source
    classroom_assignment: approved_class_registry
  transition:
    trigger:
      - role_changed
      - team_changed
      - case_assignment_closed
      - contract_ended
      - temporary_grant_expired
    direct_grant_review: required
    inherited_role_review: required
    session_and_token_review: required
    delegated_access_review: required
    vendor_access_review: required_when_applicable
  privacy_controls:
    deny_access_without_current_purpose: true
    tenant_scope_check: required
    subject_or_case_scope_check: when_applicable
    export_and_download_review: required
    stored_copies_review: risk_based
  evidence:
    effective_access_check: required_for_high_risk_scope
    negative_tests: pending
    connector_reconciliation: pending
  exceptions:
    require_approved_scope_and_expiry: true
    cannot_waive_mandatory_legal_requirements: true
  approval:
    access_owner: pending
    privacy_owner: pending
    system_owners: pending
  release_decision: REVIEW_REQUIRED
~~~~

Đây chỉ là **mẫu không có hiệu lực**. Những tên nguồn, hệ thống và trạng thái pending phải được thay bằng thông tin đã được thẩm định; không được dùng mẫu như bằng chứng hiện thực đang thu hồi đầy đủ.

### 18.2. YAML: một sự kiện thay đổi vai trò

~~~~yaml
role_change_event:
  event_id: change-demo-2026-009
  source: authorized_people_operations
  principal_ref: staff-demo-042
  principal_type: employee
  previous:
    team: learner_support
    role: support_l2
    scopes:
      - tenant_demo_a
      - assigned_support_cases
  current:
    team: learning_content
    role: content_editor
    scopes:
      - aggregate_course_reports
  transition_version: 18
  effective_at: approved_effective_time_required
  approvals:
    business_owner: pending
    sensitive_access_owner: pending
  expected_revocations:
    - support_case_read
    - support_impersonation
    - direct_warehouse_reader
    - support_vendor_portal
    - signed_export_access
  expected_new_entitlements:
    - content_edit_for_assigned_courses
    - aggregated_analytics_view
  verification:
    idp_group: pending
    app_local_role: pending
    active_sessions: pending
    warehouse_direct_grant: pending
    bi_row_level_access: pending
    object_links: pending
    vendor_access: pending
  workflow_state: NOT_YET_VERIFIED
~~~~

Giá trị transition_version dùng để mô tả **một thứ tự thay đổi**; không phải số phiên bản luật hoặc dấu hiệu được phê duyệt. Phải chứng minh người gửi event là nguồn có thẩm quyền, thay vì để client bất kỳ tự phát sự kiện cấp/thu hồi quyền.

### 18.3. JSON audit tối thiểu

~~~~json
{
  "event": "access_revocation_verified",
  "principal_ref": "staff-demo-042",
  "transition_ref": "change-demo-2026-009",
  "system_ref": "support-console-demo",
  "entitlement_ref": "support.case.read",
  "scope_ref": "tenant-demo-a",
  "verification_method": "negative_api_access_test",
  "verification_result": "denied_as_expected",
  "verified_at": "2026-11-30T09:00:00+07:00"
}
~~~~

Đây là bản ghi tổng hợp. **Principal ref, transition ref và scope ref có thể liên kết đến nhân viên/cá nhân**, nên hồ sơ audit vẫn cần quyền, mục đích và retention riêng.

## 19. Mã giả bộ điều phối thu hồi

### 19.1. Từ desired state tới action

~~~~python
def reconcile_role_transition(change_event):
    # Mã giả minh họa, KHÔNG dùng nguyên văn cho production.
    assert_authorized_change_source(change_event)

    principal = trusted_directory.resolve(change_event.principal_ref)
    desired = role_governance.compute_current_desired_access(
        principal_ref=principal.reference,
        authoritative_version=change_event.transition_version
    )

    # Event cũ không được tạo lại grant vượt current state.
    if change_event.transition_version < desired.latest_version:
        return {"state": "STALE_EVENT_RECONCILE_ONLY"}

    observed = access_inventory.get_all_known_grants(principal.reference)
    changes = access_policy.diff(desired, observed)

    result = {"revocations": [], "provisions": [], "exceptions": []}

    for unwanted_grant in changes.unwanted_grants:
        state = entitlement_connector.revoke_idempotently(
            principal=principal,
            grant=unwanted_grant,
            change_ref=change_event.event_id
        )
        result["revocations"].append(state)

    # New access chỉ sau khi kiểm tra thẩm quyền và xung đột.
    for needed_grant in changes.required_grants:
        if not policy_approvals.authorized(needed_grant, change_event):
            result["exceptions"].append(
                {"grant": needed_grant.ref, "state": "PENDING_APPROVAL"}
            )
            continue
        if separation_of_duties.conflicts(needed_grant, principal):
            result["exceptions"].append(
                {"grant": needed_grant.ref, "state": "SOD_REVIEW_REQUIRED"}
            )
            continue
        result["provisions"].append(
            entitlement_connector.provision_idempotently(
                principal=principal, grant=needed_grant
            )
        )

    session_manager.apply_revocation_policy(principal, changes)
    observed_after = access_inventory.refresh_and_verify(principal.reference)

    if not access_policy.expected_scope_verified(desired, observed_after):
        risk_workflow.open_pending_verification(change_event, observed_after)
        return {"state": "PENDING_EFFECTIVE_ACCESS_VERIFICATION"}

    return {
        "state": "VERIFIED_IN_APPROVED_SCOPE",
        "evidence_ref": audit_minimized_record(change_event, observed_after)
    }
~~~~

### 19.2. Điều mã giả cố ý không giải quyết hết

Trong kiến trúc thật phải thiết kế thêm:

- Thông điệp trùng, out-of-order, concurrency và giao dịch nhiều hệ thống.
- Không thể thu hồi một số loại token/phiên ngay.
- Chính sách truy cập khi một connector mất kết nối.
- Bàn giao owner của job/ticket trước khi revoke.
- Phân tán nhiều vùng, tenant và dịch vụ kế thừa.
- Hệ thống ngoài inventory, local grants và SaaS không có API phù hợp.
- Lưu dấu và phục hồi an toàn khi thao tác cấp/thu hồi bị lỗi một phần.
- Giới hạn quyền công cụ điều phối để **không trở thành nguồn cấp quyền cao nhất thiếu kiểm soát**.

Kết quả “VERIFIED” trong mã giả chỉ nói **phạm vi đã xác minh**, không tự là chứng nhận tuân thủ pháp luật hoặc không còn dữ liệu sao chép.

## 20. Test matrix: role change, session, API, dữ liệu và vendor

Kiểm thử phải đặt mục tiêu: **quyền cũ bị từ chối đúng chỗ, quyền mới được phép đúng phạm vi và không phát sinh bypass**.

### 20.1. Tập dữ liệu và danh tính thử

- **Staff A:** Support-L2 trước thay đổi, Content Editor sau thay đổi.
- **Staff B:** Support-L2 tiếp tục nhiệm vụ, không bị thay đổi nhầm.
- **Teacher T:** trước phụ trách lớp X, sau chuyển sang lớp Y.
- **Learner L1:** tenant Trường 1, có ticket và bảng điểm giả.
- **Learner L2:** cùng tenant, không nằm trong ticket của A.
- **Learner L3:** tenant Trường 2, dùng để thử truy cập chéo.
- **Vendor Agent V:** có quyền tạm trong support SaaS.
- **Service Account S:** script analytics có owner cũ là A.
- **JWT old/new:** token minh họa mang claim trước/sau role change.
- **Queue Worker:** có thể giao event cũ, trùng hoặc đảo thứ tự.
- **Object F1:** file hồ sơ giả có link chia sẻ và bản preview.
- **BI report R:** báo cáo định danh theo learner, có ACL/row-level policy riêng.

Fixture cần có dữ liệu rõ ràng **trước test**, không sử dụng hồ sơ người học hoặc credential thật nếu không có cơ sở và phạm vi được phê duyệt.

### 20.2. Các kịch bản

| ID | Tình huống | Kỳ vọng có thể kiểm tra |
| --- | --- | --- |
| REV-01 | A chuyển Support → Content | Grant support không còn, grant content đúng scope |
| REV-02 | A còn login SSO sau khi đổi role | Không đọc hồ sơ support bằng session/token cũ |
| REV-03 | A gọi API trực tiếp dù menu bị ẩn | API từ chối quyền cũ ở server |
| REV-04 | A có JWT cũ chứa role Support | Resource policy không cho thao tác không còn hợp lệ |
| REV-05 | A dùng refresh token cũ | Không nhận token mới với quyền Support đã mất |
| REV-06 | A có direct database GRANT | Grant cũ được thu hồi và thử SELECT bị từ chối |
| REV-07 | A còn role local trong ticket SaaS | Local role bị gỡ, quyền có hiệu lực được xác minh |
| REV-08 | A mở dashboard BI định danh | Truy cập đúng phần không còn nhiệm vụ bị chặn |
| REV-09 | A mở báo cáo tổng hợp vai trò mới | Chỉ dữ liệu và chức năng đã duyệt còn khả dụng |
| REV-10 | A dùng signed URL tải CSV cũ | Link/ACL được xử lý theo khả năng và chính sách đã duyệt |
| REV-11 | A truy cập preview của file đã bàn giao | File và dẫn xuất không cho xem ngoài quyền |
| REV-12 | A đã tải file về máy được quản lý | Kế hoạch giới hạn/xử lý bản sao theo phạm vi được xác định |
| REV-13 | T chuyển lớp X → Y | Không còn đọc bài/điểm lớp X ngoài quyền mới |
| REV-14 | T đọc dữ liệu lớp Y sau cấp quyền | Truy cập hợp lệ, không bị chặn vì revoke quá rộng |
| REV-15 | A cố đổi subject_ref sang L2 | Từ chối tài nguyên ngoài case |
| REV-16 | A cố đọc dữ liệu L3 thuộc tenant khác | Tách biệt tenant tại API/BI/search/file |
| REV-17 | B vẫn là Support-L2 | Không bị thu hồi nhầm quyền đang hợp lệ |
| REV-18 | Cấp quyền mới trước khi gỡ quyền cũ | SoD kiểm tra và hạn chế đồng thời theo chính sách |
| REV-19 | A có quyền tạm thuộc case đã đóng | Grant tạm được thu hồi khi quan hệ kết thúc |
| REV-20 | A vẫn giữ quyền impersonation | Bị từ chối nếu không còn thẩm quyền riêng |
| REV-21 | Break-glass cấp theo sự cố đã kết thúc | Hết quyền, có audit và review phù hợp |
| REV-22 | Group IdP đã gỡ nhưng app-local role còn | Phát hiện drift và không đánh dấu hoàn tất |
| REV-23 | SCIM connector timeout | Trạng thái pending/unknown, retry/escalate, có biện pháp kiểm soát rủi ro |
| REV-24 | Vendor báo completed nhưng quyền vẫn dùng được | Finding được mở, không đóng giả |
| REV-25 | Nhân viên mới nhận ticket của A | Có quyền đúng case, A không còn quyền |
| REV-26 | A đăng nhập từ mobile offline | Phân biệt chặn server access và cache/offline còn tồn tại |
| REV-27 | Service account script do A sở hữu | Chuyển owner, thu hồi/rotate key theo thay đổi |
| REV-28 | A tạo PAT độc lập với SSO | PAT inventory, scope và revoke được xử lý |
| REV-29 | Event revoke E-20 giao hai lần | Idempotent, không gây trạng thái sai |
| REV-30 | Event E-20 đến sau E-21 | Không hồi sinh quyền cũ hoặc ghi đè state mới |
| REV-31 | Reconciliation thấy grant không có owner | Mở finding và chuyển thẩm định |
| REV-32 | A đổi vai trò rồi đổi lại một thời gian sau | Không tự cấp lại tất cả quyền từng có; phê duyệt theo nhiệm vụ mới |
| REV-33 | Account bị vô hiệu nhưng job vẫn chạy bằng credential khác | Phát hiện đường service/credential còn hiệu lực |
| REV-34 | Role membership đổi nhưng cache PDP chưa invalid | Access bị giới hạn theo cơ chế/chu kỳ đã thẩm định |
| REV-35 | Thu hồi đúng nhưng audit ghi toàn bộ hồ sơ người dùng | Kiểm thử phát hiện bằng chứng tạo PII dư |
| REV-36 | A còn nhận scheduled report qua email | Recipient list và job được cập nhật |
| REV-37 | Quyền API bị thu hồi nhưng export endpoint còn cho tải | Kiểm thử phát hiện bypass ở đường xuất |
| REV-38 | Vendor user kết thúc hợp đồng | SaaS console, shared link, token và delegated access được kiểm tra |
| REV-39 | Thay đổi role khi đang chạy bulk export | Bảo vệ trước lệnh mới, đánh giá/giới hạn tác vụ đang chạy |
| REV-40 | Thu hồi quyền agent đang xử lý DSAR | Reassign case, giữ nghĩa vụ workflow và kiểm soát ai xem |
| REV-41 | Trường A dùng admin đồng thời tại tenant B hợp lệ | Chỉ gỡ quan hệ hết hiệu lực; giữ quan hệ B được duyệt |
| REV-42 | Nhân viên biết một mã file nhưng không còn quyền | Không trả file, metadata nhạy cảm hoặc tồn tại của tài nguyên trái quyền |

**Ma trận là ví dụ**, không phải yêu cầu bắt buộc với mọi tổ chức. Chọn trường hợp thuộc kiến trúc hiện có, ưu tiên dữ liệu nhạy cảm, quyền rộng và hệ thống có nhiều tenant/bên nhận.

### 20.3. Bằng chứng không thể chỉ là HTTP 200

Đối với revoke API:

1. Trước thao tác, fixture phải có **grant thực** và test chứng minh khả năng truy cập khi còn quyền.
2. Thực hiện role change hợp lệ.
3. Xác minh cập nhật tại nguồn quyền và các connector liên quan.
4. Thử **đường API/BI/storage cũ** bằng session, token và công cụ phù hợp.
5. Thử quyền mới được phép và một người dùng khác không bị ảnh hưởng nhầm.
6. Ghi version, hệ thống, môi trường, dữ liệu giả, method và giới hạn.

Một lệnh revoke trả thành công không tự chứng minh **effective access** đã kết thúc. Ngược lại, test thất bại vì môi trường thiếu dữ liệu mẫu cũng không chứng minh đã thu hồi đúng.

## 21. BDD/Gherkin: các tình huống quyền cũ và quyền mới

### 21.1. Chuyển Support sang Content

~~~~gherkin
Feature: Thu hồi quyền khi nhân viên chuyển nhiệm vụ

  Scenario: Quyền đọc hồ sơ hỗ trợ không còn sau role change
    Given nhân viên A là Support-L2 của tenant T1
    And A đang được phép đọc trạng thái một ticket thử
    And A có phiên truy cập đã tạo trước thay đổi
    When nguồn có thẩm quyền ghi A chuyển sang Content Editor
    And quy trình áp dụng và xác minh các bước thu hồi thuộc scope
    Then A không thể đọc ticket chi tiết bằng phiên cũ
    And A không thể đọc ticket bằng API trực tiếp
    And A chỉ xem được báo cáo nội dung đã cho phép ở vai trò mới
    And hồ sơ thay đổi ghi rõ kết quả và những phần chưa kiểm chứng
~~~~

### 21.2. Chuyển lớp giảng viên

~~~~gherkin
Feature: Quyền theo quan hệ lớp học

  Scenario: Giảng viên được chuyển lớp
    Given giảng viên T dạy lớp X và có quyền xem điểm lớp X
    And hệ thống có lớp Y cùng tenant
    When nguồn phân công lớp có thẩm quyền chuyển T sang lớp Y
    Then T không đọc được điểm lớp X ngoài các quyền còn có căn cứ
    And T đọc được dữ liệu cần thiết của lớp Y sau phê duyệt
    And các API, report và file thuộc lớp được kiểm thử theo cùng scope
~~~~

### 21.3. Connector không xác nhận

~~~~gherkin
Feature: Đối soát quyền trên các hệ thống

  Scenario: Thu hồi quyền bên nhận bị timeout
    Given tài khoản vendor V có quyền đọc hồ sơ hỗ trợ giả
    And quan hệ hợp đồng đã kết thúc theo nguồn được duyệt
    When workflow gửi yêu cầu thu hồi nhưng vendor trả timeout
    Then workflow không ghi VERIFIED
    And tồn tại trạng thái pending hoặc failed với owner
    And biện pháp giới hạn quyền có rủi ro được xem xét theo thẩm quyền
    And trạng thái chỉ đổi khi có kết quả đối soát được chấp thuận
~~~~

### 21.4. Sự kiện cũ không tái cấp quyền

~~~~gherkin
Feature: Chống role event đến muộn

  Scenario: Event cũ không tạo lại quyền đã bỏ
    Given principal A đã hoàn tất thay đổi tới role mới với version 21
    And role cũ có quyền đọc dataset learner cá nhân
    When worker nhận lại event version 20 do retry
    Then bộ điều phối không tái cấp quyền dữ liệu từ version cũ
    And nguồn trạng thái mong muốn hiện tại được tôn trọng
    And reconciliation phát hiện mọi chênh lệch có hiệu lực
~~~~

BDD chỉ mô tả **hành vi mong đợi**. Cần xây test infrastructure, fixtures, quyền, connector và tiêu chí triển khai để chạy thật; không coi đoạn Gherkin tự nó là bằng chứng đã bảo vệ dữ liệu.

## 22. Case study: chuyển nhân viên trong nền tảng học trực tuyến

### 22.1. Bối cảnh

Một LMS có các thành phần:

1. IdP/SSO quản lý nhân viên.
2. Support console tích hợp ticket từ người học.
3. API quản lý lớp, điểm và chứng chỉ.
4. Event broker, cache và warehouse.
5. Dashboard BI dùng cho hỗ trợ, nội dung và marketing.
6. Object storage lưu file upload của người học.
7. Vendor hỗ trợ gửi email và vận hành một phần dịch vụ chăm sóc khách hàng.

Nhân viên A, Support-L2 tại tenant Trường 1, được chuyển sang nhóm nội dung. A trước đó có:

- Group Support-L2 tại IdP.
- Role Support-Agent trong SaaS.
- Direct SELECT grant lên bảng chẩn đoán.
- Quyền impersonation để hỗ trợ một số trường hợp.
- Dataset BI chi tiết theo người học.
- Link tới file export cũ và shared folder.
- API key của script lấy trạng thái ticket định kỳ.

Nhiệm vụ mới của A chỉ cần **số liệu tổng hợp** về mức độ hoàn thành bài và quyền chỉnh sửa nội dung thuộc khóa được phân công.

### 22.2. Kết quả review ban đầu

| Nơi kiểm tra | Trạng thái sau cập nhật HR | Vấn đề |
| --- | --- | --- |
| IdP group | Support-L2 đã bị gỡ | Tốt ở một lớp, chưa đủ |
| Support SaaS | Role agent local vẫn còn | Thu hồi thiếu |
| API | JWT cũ đọc được điểm người học | Thiếu kiểm tra trạng thái quyền |
| Warehouse | Direct grant vẫn tồn tại | Truy cập nguồn ngoài nhiệm vụ |
| BI | Dashboard ẩn nhưng export endpoint vẫn cho tải | UI chưa phản ánh quyền ở tài nguyên |
| Shared folder | Link CSV cũ mở được | Bản sao và đường chia sẻ còn |
| Script API key | Vẫn chạy theo lịch | Quyền phi con người không được quản trị |

Đánh giá không thể kết luận “thu hồi hoàn tất” dù hệ thống HR và IdP hiển thị thành công.

### 22.3. Các rủi ro chính

**R-01 — Tiếp tục đọc hồ sơ cá nhân:** do role local và token còn hiệu lực, A có thể xem thông tin học viên không liên quan công việc mới.

**R-02 — Truy cập dữ liệu dẫn xuất:** BI/export tiếp tục cung cấp dữ liệu định danh dù chỉ cần báo cáo tổng hợp.

**R-03 — Bản sao ngoài kiểm soát:** link CSV và shared folder còn mở, tăng khả năng chia sẻ lại hoặc giữ quá phạm vi.

**R-04 — Service credential không có owner:** script tiếp tục truy vấn dữ liệu hỗ trợ mà không có nhiệm vụ được xác định.

**R-05 — Thông tin trạng thái sai:** HR ghi completed trong khi quyền có hiệu lực ở các hệ thống khác chưa được xác minh.

### 22.4. Kế hoạch xử lý theo owner

| Action | Owner gợi ý | Biện pháp | Tiêu chí nghiệm thu |
| --- | --- | --- | --- |
| **A-01** | IAM + Support SaaS owner | Gỡ group, role local và rà soát direct grant | Effective access tests trên console/API |
| **A-02** | API + Security | Kiểm tra role/assignment hiện tại, session/token revocation | Old-token và direct API negative tests |
| **A-03** | Data/BI owner | Thu hồi dataset reader cũ, cấp báo cáo tổng hợp phù hợp | Row/column scope tests và export tests |
| **A-04** | Storage owner | Rà soát link, folder, object ACL và bản export | File download và preview tests từ actor đã đổi role |
| **A-05** | Platform owner | Giao lại script, rotate/revoke key, giảm permission | Script có owner mới và key cũ không truy cập |
| **A-06** | Support operations | Bàn giao ticket còn mở cho người đủ quyền | Không gián đoạn case quyền của người học |
| **A-07** | Governance/Privacy | Ghi residual risk, bằng chứng, kiểm tra chéo tenant và liên kết notice/rights khi liên quan | Decision record có scope và phần còn tồn |

### 22.5. Một tình huống khác: giảng viên chuyển trường

Giảng viên T từng dạy tenant Trường 1, nay được phân công Trường 2. Nếu hệ thống định danh người dùng bằng email và trao quyền theo nhóm “Teacher” toàn cục, T có thể vẫn thấy bài/điểm ở Trường 1.

Thiết kế cần **quan hệ tenant/class hiện hành** từ nguồn có thẩm quyền và các kiểm tra tại API, search, BI, object storage. Việc T có thể có quyền hợp lệ ở **hai trường trong một giai đoạn** phải được đánh giá có chứng cứ; không tự gỡ một quan hệ vẫn hợp lệ hoặc giữ mọi quan hệ cũ vô hạn.

### 22.6. Phương án phát hành

Trong tình huống giả định, khi hệ thống vẫn cho old JWT đọc điểm và BI/export mở được hồ sơ:

- **Không tuyên bố quy trình mover hoàn tất**.
- **Giới hạn đường truy cập có rủi ro** theo thẩm quyền, khắc phục quyền còn sót và kiểm tra dữ liệu từng được xuất khi có căn cứ.
- Không mở rộng công cụ support/BI tới tenant mới bằng cơ chế thu hồi chưa được kiểm chứng.
- Sau khi tests đạt và phần rủi ro còn lại được thẩm định, có thể phê duyệt phạm vi vận hành phù hợp.

Việc giới hạn hoạt động phải cân nhắc tác động dịch vụ và nghĩa vụ đối với người học. Không mặc định dừng **toàn bộ LMS** khi một lỗi nằm ở công cụ support, nhưng cũng không để luồng có rủi ro tiếp tục chỉ vì tiến độ dự án.

### 22.7. Kết quả cần duy trì

Sau khi hoàn tất remediation, chương trình cần:

- Đối soát quyền có hiệu lực sau mỗi mover/leaver trọng yếu.
- Cảnh báo nhóm không còn owner hoặc direct grants không liên kết nhiệm vụ.
- Test định kỳ session/token, row-level access và vendor rights.
- Theo dõi quyền tạm và delegated access.
- Đánh giá lại khi hệ thống HR, IdP, connector, policy engine hoặc cấu trúc tenant thay đổi.
- Bảo đảm ticket đang mở và yêu cầu quyền không bị bỏ lỡ khi agent đổi nhiệm vụ.

## 23. Chỉ số KRI, KCI và KPI cho thu hồi quyền

### 23.1. Phân biệt

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Dấu hiệu rủi ro quyền truy cập đang tồn tại hoặc tăng? | Số principal đã đổi role vẫn đọc được tài nguyên cũ |
| **KCI — Key Control Indicator** | Những biện pháp thu hồi/đối soát có hoạt động không? | Tỷ lệ hệ thống trọng yếu có effective-access verification đạt |
| **KPI — Key Performance Indicator** | Workflow xử lý hiệu quả thế nào? | Độ trễ trung vị từ thay đổi có hiệu lực tới kiểm tra hoàn tất |

KPI thấp về thời gian không tự bảo đảm chất lượng. Ví dụ **100% ticket JML đóng trong vài phút** nhưng không có kiểm tra ở BI hoặc vendor có thể là dấu hiệu đóng quá sớm.

### 23.2. Scorecard gợi ý

| Chỉ số | Cách tính/nguồn | Owner | Hạn chế |
| --- | --- | --- | --- |
| **Orphaned entitlements** | Số grants không còn justification/owner hợp lệ trong inventory | IAM + Data owners | Phụ thuộc inventory đủ hệ thống |
| **Effective access after mover** | Số trường hợp vẫn truy cập được tài nguyên cũ trong mẫu kiểm tra | Security/QA | Mẫu thử không bao phủ mọi đường |
| **Unverified revocations** | Số action revoke ở pending/unknown vượt ngưỡng nội bộ | Workflow owner | Timeout chưa chứng minh còn hay đã mất quyền |
| **Stale sessions/tokens** | Số phiên/token cũ còn thực hiện được tác vụ không còn được phép | Identity + API owners | Không tính được mọi bản đã tải xuống |
| **Dormant high-risk grants** | Số quyền nhạy cảm không còn nhu cầu được xác định | System owner | Không dùng hoạt động thấp làm bằng chứng thiếu nhu cầu duy nhất |
| **System reconciliation coverage** | Hệ thống trọng yếu đã đối soát thực tế / hệ thống trọng yếu thuộc scope | IAM/Governance | Cần xác định đúng mẫu số và độ mới |
| **Negative test coverage** | Đường truy cập quan trọng có test old-role denied / tổng đường thuộc scope | QA/Security | Pass ở sandbox chưa chắc production như nhau |
| **Temporary grant expiry checks** | Quyền tạm được xác minh hết hiệu lực / số quyền tạm đến hạn thuộc scope | Access governance | Cần biết grant trực tiếp và ủy quyền ngoài IdP |
| **Vendor confirmation lag** | Tác vụ revoke vendor còn pending theo thỏa thuận được duyệt | Vendor owner | Bản thân “ack” chưa đủ chứng minh effective revoke |
| **Repeated grant drift** | Lần tái xuất hiện quyền cũ sau khi đóng finding | Governance | Có thể do event cũ hoặc provisioning policy lỗi |
| **Role-change workflow lead time** | Khoảng thời gian từ effective event tới kết quả được xác minh | IAM Operations | Đo hiệu quả, không thay kiểm soát truy cập |
| **Overbroad exports** | Tệp xuất còn ACL không phù hợp sau thay đổi | Data/Storage owner | Chỉ bao phủ bản trong vùng tổ chức quản lý |

### 23.3. Mẫu số, cách hiểu và ngưỡng

Một tổ chức có thể báo “99% quyền đã thu hồi”, nhưng tỷ lệ không có ý nghĩa nếu:

- Chỉ đếm 100 quyền ở IdP mà bỏ 40 quyền local/BI/vendor.
- Mẫu gồm toàn quyền ít rủi ro, bỏ quyền đọc hồ sơ nhạy cảm.
- Đếm lệnh revoke thành công thay vì quyền đã mất hiệu lực.
- Không thống kê lỗi pending hoặc connector không thể xác minh.
- Chính sách thay đổi nhưng metric vẫn dùng version cũ.

Mỗi chỉ số cần **định nghĩa, nguồn, cách lấy mẫu, mẫu số, kỳ đo, ngưỡng hành động, người phản ứng và bằng chứng đóng vấn đề**. Ngưỡng kỹ thuật và thời hạn phải được tổ chức thẩm định theo rủi ro và nghĩa vụ áp dụng, không có một con số mặc định chung.

## 24. Audit, bằng chứng và quyền riêng tư của chính quá trình thu hồi

### 24.1. Một bộ hồ sơ thu hồi hữu ích

| Thành phần | Ghi nhận tối thiểu |
| --- | --- |
| **Change source** | Principal, loại thay đổi, nguồn có thẩm quyền, thời điểm |
| **Scope** | Hệ thống, role/grant, tenant, tài nguyên, mục đích |
| **Approval** | Vai trò phê duyệt và điều kiện nghiệp vụ |
| **Execution** | Tác vụ revoke/provision theo hệ thống, trạng thái và lỗi |
| **Verification** | Method, version, thời điểm, kết quả theo scope |
| **Residual risk** | Quyền chưa xác minh, dữ liệu đã xuất, vendor pending |
| **Decision** | GO/NO-GO/REVIEW REQUIRED trong phạm vi khi cần |
| **Follow-up** | Owner, hạn nội bộ, trigger và bằng chứng kiểm tra lại |

### 24.2. Audit cũng chứa dữ liệu cá nhân

Nhật ký có thể cho biết nhân viên nào chuyển bộ phận, truy cập tài khoản người học nào, và thời gian nào. Đây có thể là dữ liệu cá nhân của **nhân viên lẫn người học**.

Nên:

- Dùng mã tham chiếu thay cho bản sao hồ sơ khi đủ.
- Hạn chế truy cập theo nhiệm vụ điều tra/quản trị.
- Giới hạn nội dung log, không ghi token, payload hoặc full profile.
- Có retention/tiêu chí lưu theo mục đích phù hợp.
- Tránh gửi audit thô vào email/chat diện rộng.
- Xem xét minh bạch và điều kiện giám sát nhân viên theo luật áp dụng.

### 24.3. Không nhầm “không thấy audit” với “không có truy cập”

Audit trống có thể do:

- Đường dữ liệu không qua điểm ghi log.
- Log bị lỗi, sampling hoặc retention quá ngắn cho mục đích kiểm tra.
- Người dùng đi đường BI/storage không nằm trong cùng pipeline.
- Service account thay mặt actor làm mờ danh tính người yêu cầu.
- Đồng hồ và correlation ID không được đồng bộ.

Do đó, đánh giá cần **thử quyền thực tế** cùng inventory và log trong phạm vi kiểm soát, không dựa riêng vào “không có sự kiện bất thường”.

## 25. Ngoại lệ, bàn giao và quyết định rủi ro

### 25.1. Có thể cần ngoại lệ giới hạn khi nào?

Một tổ chức có thể cần thời gian bàn giao ngắn giữa hai nhóm. Nếu được phép, quản trị ngoại lệ có thể yêu cầu:

- Mục đích và nhiệm vụ chưa kết thúc.
- Phạm vi dữ liệu, tenant, tài nguyên và thao tác rõ ràng.
- Người phê duyệt có thẩm quyền **đối với loại quyền đó**.
- Thời điểm/điều kiện kết thúc, người thực hiện thu hồi.
- Biện pháp bù, audit và kiểm tra không truy cập ngoài phạm vi.
- Đánh giá rủi ro còn lại tới cá nhân.
- Phương án khác ít quyền hơn đã được xem xét.

Một yêu cầu “để lại quyền cũ cho chắc” **không phải lý do đủ** để ngoại lệ.

### 25.2. Khi nào không được dùng exception để hợp thức hóa?

- Có truy cập dữ liệu trái điều kiện/mục đích bắt buộc.
- Đã phát hiện đường đọc chéo tenant chưa khắc phục.
- Quyền impersonation/export nhạy cảm còn ở tài khoản không có nhiệm vụ hay thẩm quyền.
- Không xác định được chủ sở hữu và phạm vi quyền.
- Nghĩa vụ pháp lý cần đánh giá/tham vấn hoặc biện pháp bắt buộc chưa hoàn tất.

Chấp nhận residual risk là **quyết định quản trị trong giới hạn cho phép**, không phải quyền miễn nghĩa vụ pháp luật.

### 25.3. Bảng quyết định

| Tình trạng | Hướng quyết định |
| --- | --- |
| Quyền cũ đã bị từ chối, quyền mới đúng scope; các điều kiện bắt buộc được xác minh | Có thể kết luận hoàn tất **trong phạm vi được kiểm tra** |
| Hệ thống ít rủi ro chưa đồng bộ nhưng có biện pháp bù được duyệt | Đánh giá conditional state, owner và điểm kiểm chứng lại |
| API dữ liệu cá nhân vẫn chấp nhận token cũ ngoài mục đích | Chặn/giới hạn đường có rủi ro và sửa trước khi tuyên bố hoàn tất |
| Vendor chưa xác nhận hủy quyền | Pending/unknown; đối soát và escalated theo mức rủi ro |
| Không rõ quyền cũ nằm ở những hệ thống nào | REVIEW REQUIRED, cập nhật inventory và phương pháp phát hiện |
| Thấy lạm dụng hoặc lộ dữ liệu đã xảy ra | Chuyển đúng quy trình incident/privacy review, không chỉ làm lại revoke |

Không nhất thiết dừng toàn bộ sản phẩm khi lỗi giới hạn ở một hệ thống, nhưng **không tiếp tục khẳng định rằng quyền đã thu hồi** trong phần đang còn truy cập trái scope.

## 26. Phân công trách nhiệm và mô hình phối hợp

### 26.1. Ai làm gì?

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Nguồn quan hệ có thẩm quyền** | Phát sự kiện đúng người, đúng phạm vi, đúng thời điểm theo quy trình |
| **Line manager/business owner** | Xác định nhiệm vụ mới, bàn giao và quyền còn cần |
| **IAM/Identity governance** | Thiết kế workflow, groups, provisioning, reconciliation |
| **Ứng dụng/SaaS owner** | Quản lý role local, sessions, tokens và kiểm tra quyền thực |
| **Data/BI owner** | Quản lý dataset, row-level/column-level access, export và retention |
| **Security engineering** | Chính sách quyền, negative tests, phát hiện bypass và incident response |
| **Privacy/Legal** | Đánh giá mục đích, quyền, tác động tới cá nhân, nghĩa vụ và ngoại lệ |
| **Vendor/Procurement owner** | Điều phối bên nhận, hợp đồng và xác minh kết thúc quyền |
| **Support/Operations** | Bàn giao case, chạy đúng workflow, theo dõi tác vụ pending |
| **Assurance/Reviewer** | Kiểm tra mẫu bằng chứng, scope, quyền tồn đọng và finding |
| **Người phê duyệt có thẩm quyền** | Quyết định ngoại lệ, giới hạn hoặc tiếp tục xử lý trong phạm vi |

### 26.2. RACI minh họa

| Hoạt động | Business | IAM | System/Data owner | Privacy/Security | Approver |
| --- | --- | --- | --- | --- | --- |
| Xác nhận quan hệ và nhiệm vụ mới | Chủ trì | Nhận event | Phối hợp | Khi cần | Theo thẩm quyền |
| Tính quyền cần và quyền bỏ | Xác nhận mục đích | Chủ trì kỹ thuật | Xác minh entitlement | Rà soát rủi ro | Giám sát |
| Thu hồi group/session | Thông báo hiệu lực | Chủ trì | Phối hợp | Xác minh theo risk | Nhận kết quả |
| Thu hồi DB/BI/local/vendor | Cung cấp scope | Điều phối | Chủ trì hệ thống | Kiểm chứng | Nhận kết quả |
| Test effective access | Xác nhận use case | Cung cấp trạng thái | Cung cấp môi trường/test | Chủ trì QA theo scope | Nhận bằng chứng |
| Xử lý ngoại lệ/rủi ro | Đề xuất nhu cầu | Phân tích khả thi | Xác nhận control | Đánh giá điều kiện | Quyết định |
| Báo cáo kỳ và cải tiến | Nhận tác động | Chủ trì workflow | Cập nhật hệ thống | Review kiểm soát | Phân bổ nguồn lực |

Đây là ví dụ phân công, không phải cơ cấu tổ chức chuẩn. Quan trọng là **không để một quyền còn mở chỉ vì mỗi đội nghĩ đội khác sẽ xử lý**.

## 27. Bài tập thực hành

Một trường đại học sử dụng LMS đa tenant. Nhân viên N từng phụ trách hỗ trợ điểm ở tenant Trường A, sau đó được chuyển sang nhóm phân tích nội dung và được giao báo cáo tổng hợp cho tenant Trường B.

Các dữ kiện:

1. HR đổi team và gửi một event tới IdP.
2. Role Support-L2 bị gỡ ở IdP nhưng app support có local grant.
3. JWT cũ còn dùng được tại API /grades; phần UI support đã ẩn.
4. N có direct SELECT grant tại warehouse và quyền BI cho bảng định danh.
5. Một API key của script cũ lấy tiến độ người học đang chạy trong scheduler.
6. N đã được gửi CSV có danh sách người học và link từ object storage.
7. Nhóm mới cần xem **tổng hợp** theo môn, không cần dữ liệu cá nhân chi tiết.
8. Một vendor nhận revoke request nhưng trả timeout.
9. Ticket chuyển vai trò được đánh dấu CLOSED ngay khi IdP trả thành công.
10. Trợ giảng T cũng chuyển lớp, nhưng vẫn xem được bài làm lớp cũ qua search index.
11. Một message trong queue có thể phát lại quyền nhóm trước khi chuyển vai trò.
12. Một nhân viên khác B vẫn phụ trách hỗ trợ và không được mất quyền hợp lệ.

### Nhiệm vụ

1. Viết ít nhất **năm risk statements** theo cấu trúc nguyên nhân → sự kiện → nhóm cá nhân → hậu quả.
2. Phân biệt **authentication, authorization, role membership, effective access, session token và bản sao đã tải xuống** trong case trên.
3. Lập **entitlement inventory** cho N gồm IdP, app-local, database, BI, API key, link object và vendor; xác định nơi cần thu hồi.
4. Thiết kế desired state cho N theo vai trò mới, ghi rõ quyền **tổng hợp được phép** và quyền chi tiết phải bỏ.
5. Đề xuất workflow thu hồi theo sự kiện, xử lý **SCIM/connector timeout, event đến trễ, quyền gán trực tiếp và session cũ**.
6. Giải thích vì sao không thể chỉ xóa group tại IdP hoặc chỉ ẩn menu hỗ trợ.
7. Thiết kế **sáu negative tests** cho old JWT, direct API, BI/export, search index lớp cũ, cross-tenant và local grants.
8. Thiết kế **hai positive tests** cho quyền mới của N và quyền đang hợp lệ của B.
9. Với API key cũ, quyết định **thu hồi, chuyển owner, rotate** và cách hạn chế gián đoạn nghiệp vụ.
10. Với bản CSV đã tải, nêu **giới hạn thực tế của revocation** và những biện pháp giảm rủi ro từ trước/sau thay đổi.
11. Đề xuất **ba KRI, ba KCI**, nêu mẫu số, nguồn và điều kiện cần escalated.
12. Viết bản quyết định **REVIEW REQUIRED/NO-GO** hoặc phạm vi tiếp tục hoạt động dựa trên bằng chứng, không tuyên bố “đã thu hồi tất cả” khi vendor pending.

<details>
<summary>Gợi ý đối chiếu</summary>

- Rủi ro: quyền SaaS local còn, API JWT cũ, grant DB/BI chi tiết, API key không owner, link CSV cũ, vendor timeout, search lớp cũ và queue tái cấp quyền.
- Authorization phải thực hiện ở API/resource với dữ liệu hiện hành; authentication thành công hoặc nhóm IdP đã gỡ không chứng minh quyền thật đã mất.
- Desired state: không còn support ticket/impersonation/grade detail/PII export; báo cáo tổng hợp chỉ trong phạm vi được thẩm định cho tenant B.
- Negative tests dùng tài khoản và hồ sơ giả có quyền trước thay đổi; sau chuyển role thử mọi đường cũ và xác minh bị từ chối. Positive tests cho role mới và B tránh thu hồi quá mức.
- Token tự chứa claim có thể còn hiệu lực nếu chỉ kiểm chữ ký; cần thiết kế revocation/role version/session phù hợp; SCIM không tự xử lý mọi local grant.
- Vendor timeout phải ở trạng thái chưa xác minh và có owner/biện pháp giới hạn; không đóng ticket tổng.
- Bản CSV đã xuất không thể được “xóa khỏi trí nhớ” người nhận. Từ trước cần hạn chế export, scope và retention; khi chuyển vai trò cần xử lý bản trong hệ thống kiểm soát và quy trình bàn giao/hủy phù hợp.
- Queue event phải idempotent và đối chiếu source of truth để không cấp lại grant cũ.
- KRI có thể là effective access cũ còn hoạt động; orphaned grants; unverified vendor revocations. KCI có thể là coverage đối soát, negative tests và quyền tạm được xác minh hết hiệu lực.
- Bằng chứng chỉ cho phép kết luận trong scope được kiểm; không có phương pháp chung để bảo đảm mọi dữ liệu từng sao chép đã biến mất.

</details>

## 28. Checklist thu hồi quyền khi thay đổi vai trò

### A. Nguồn sự kiện và phạm vi

- [ ] Thay đổi được phát từ **nguồn có thẩm quyền**, xác định đúng principal, role/quan hệ, tenant, case và thời điểm hiệu lực.
- [ ] Đã nhận diện nhân viên, giảng viên, trợ giảng, vendor, service account hoặc đại diện liên quan.
- [ ] Có danh mục quyền **được gán và có hiệu lực**, không chỉ IdP group.
- [ ] Đã xác định **mục đích hiện hành, dữ liệu cần, hệ thống và người nhận**.
- [ ] Quyền giữ lại và quyền phải bỏ được quyết định theo nhiệm vụ, không cộng dồn lịch sử.
- [ ] Có review xung đột SoD khi vai trò mới và cũ cùng tồn tại.

### B. Thu hồi theo lớp

- [ ] Nhóm IdP, app-local role, direct grant và quyền kế thừa được kiểm kê.
- [ ] API/session/JWT/refresh token/API key/PAT được kiểm tra khả năng sử dụng sau đổi role.
- [ ] Quyền database, warehouse, BI, report schedule và export được rà soát.
- [ ] Object storage, shared folder, signed URL, preview và file thuộc scope được rà soát.
- [ ] Quyền ủy nhiệm, support impersonation và break-glass không còn tồn tại ngoài thẩm quyền.
- [ ] Service accounts có owner và purpose; credential cũ được xử lý khi đổi quan hệ.
- [ ] Quyền tại vendor/SaaS và tài khoản đối tác được thu hồi hoặc theo dõi pending.
- [ ] Quyền theo tenant/class/case được kiểm chứng tại cả nguồn và tài nguyên.

### C. Tính nhất quán và lỗi

- [ ] Workflow dùng trạng thái mong muốn hiện hành, không áp event cũ để tái cấp quyền.
- [ ] Có xử lý message trùng, retry, out-of-order và connector timeout.
- [ ] Không coi lệnh revoke thành công hoặc email xác nhận đã nhận là bằng chứng effective revoke.
- [ ] Các hệ thống không thể xác minh được đánh dấu **pending/unknown**, có owner và biện pháp phù hợp.
- [ ] Không ghi tổng CLOSED khi còn đường truy cập dữ liệu trọng yếu chưa giải quyết.
- [ ] Quyền mới được cấp trong phạm vi phê duyệt, không tạo xung đột hoặc giữ quá nhiều quyền cũ.

### D. Kiểm chứng

- [ ] Test chứng minh **quyền cũ hoạt động trước và bị chặn sau thay đổi** với fixture đáng tin cậy.
- [ ] Có negative tests ở API, BI, storage, export và đường trực tiếp khi liên quan.
- [ ] Có test old session/token, cache, stale event, offline và restore phù hợp.
- [ ] Có positive tests cho quyền mới và người dùng khác không bị thu hồi nhầm.
- [ ] Bằng chứng ghi **môi trường, build/policy version, resource, action, scope, thời điểm và giới hạn**.
- [ ] Việc kiểm tra không dùng dữ liệu thật hoặc tạo thêm bản PII ngoài nhu cầu khi chưa có căn cứ.

### E. Quản trị privacy và vòng đời

- [ ] Rủi ro còn lại được nêu từ **tác động tới cá nhân**, không chỉ chi phí tổ chức.
- [ ] Các bản sao, file xuất, link và dữ liệu offline được xử lý theo khả năng kiểm soát và quy định phù hợp.
- [ ] Ticket/hồ sơ/audit nghiệp vụ được **bàn giao theo owner**, không xóa hoặc sao chép bừa.
- [ ] Rights workflow và incident handling không bị bỏ quên khi nhân viên chuyển vai trò.
- [ ] Audit quyền truy cập có mục đích, quyền xem và retention riêng.
- [ ] KRI/KCI có mẫu số, nguồn, ngưỡng hành động và người chịu trách nhiệm.
- [ ] Ngoại lệ chỉ có scope, thẩm quyền, điều kiện hết hiệu lực và không miễn yêu cầu bắt buộc.
- [ ] Thay role model, connector, SDK, vendor, mô hình nhiều tenant hoặc chính sách quyền kích hoạt đánh giá lại.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Nghĩa ngắn |
| --- | --- |
| **Access revocation** | Loại hoặc giới hạn quyền không còn phù hợp ở những hệ thống thuộc phạm vi |
| **Role change / Mover** | Thay nhiệm vụ/quan hệ, cần rà soát quyền cũ và mới |
| **Joiner–Mover–Leaver (JML)** | Khung quản lý vòng đời quyền theo quan hệ của principal |
| **Identity/Principal** | Danh tính người dùng, nhà thầu hoặc tài khoản kỹ thuật được hệ thống nhận diện |
| **Authentication** | Xác minh người/ứng dụng đang truy cập |
| **Authorization** | Quyết định hành động được phép trên tài nguyên theo ngữ cảnh |
| **Entitlement / Grant** | Quyền được gán qua role, nhóm, direct permission hoặc quan hệ |
| **Effective access** | Khả năng truy cập thật sự sau khi tổng hợp các nguồn quyền |
| **Least privilege** | Quyền tối thiểu để hoàn thành nhiệm vụ |
| **Need-to-know** | Chỉ người có nhu cầu công việc phù hợp mới được biết thông tin |
| **Purpose limitation** | Giới hạn việc dùng dữ liệu theo mục đích và điều kiện hợp lệ |
| **RBAC** | Mô hình quyền dựa trên vai trò |
| **ABAC** | Mô hình quyền dựa trên thuộc tính và ngữ cảnh |
| **ReBAC** | Mô hình quyền dựa trên quan hệ giữa actor và resource |
| **SoD** | Segregation of Duties — phân tách nhiệm vụ/xung đột quyền |
| **IdP/SSO** | Nguồn danh tính/đăng nhập tập trung; không bảo đảm mọi quyền local được thu hồi |
| **SCIM** | Giao thức trao đổi quản lý vòng đời user/group giữa các hệ thống |
| **JWT** | Token chứa claims; nếu chỉ kiểm chữ ký có thể tồn tại quyền cũ tới khi hết hạn |
| **PDP/PEP** | Điểm quyết định quyền/điểm thực thi quyết định tại resource |
| **Direct grant** | Quyền được cấp trực tiếp ngoài membership vai trò/nhóm |
| **Delegation** | Quyền được ủy nhiệm có phạm vi và điều kiện |
| **Break-glass** | Quyền khẩn cấp giới hạn và được giám sát |
| **PAT/API key** | Token/credential dùng gọi API, có thể cần vòng đời độc lập tài khoản nhân viên |
| **Reconciliation** | Đối soát desired state, grants đã áp dụng và effective access |
| **Idempotency** | Xử lý tác vụ lặp mà không phát sinh thay đổi ngoài dự kiến |
| **Stale event** | Sự kiện cũ đến muộn có thể ghi đè hoặc tái cấp quyền sai |
| **Data copy/export** | Bản sao dữ liệu có thể tồn tại ngoài hệ thống quyền gốc |
| **KRI/KCI/KPI** | Chỉ số rủi ro / hiệu lực kiểm soát / hiệu quả vận hành |
| **Residual risk** | Phần rủi ro còn lại sau các biện pháp thực sự có hiệu lực |
| **Privacy by Design** | Thiết kế giới hạn quyền, mục đích và vòng đời ngay từ đầu |

**Ghi nhớ:** **thu hồi quyền không phải đổi nhãn vai trò hay ẩn menu**, mà là bảo đảm những đường truy cập tới dữ liệu cá nhân **không còn được phép đã thực sự bị chặn**, trong khi quyền mới đúng mục đích vẫn hoạt động. Điều này đòi hỏi **bản đồ quyền có hiệu lực, nguồn trạng thái đáng tin cậy, xử lý session/token/connector, kiểm thử tại tài nguyên, bằng chứng và theo dõi phần chưa xác minh**.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — nguyên tắc quản trị rủi ro quyền riêng tư và trách nhiệm tổ chức.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) — tham khảo về danh tính số và mức xác thực; cần xác minh phiên bản/phạm vi áp dụng khi triển khai.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — các nhóm kiểm soát liên quan quản trị truy cập, danh tính và quyền riêng tư.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền theo đối tượng, hành động, ngữ cảnh và nguyên tắc hạn chế quyền.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — quản trị phiên, ràng buộc và kết thúc phiên.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — rủi ro API bao gồm truy cập sai quyền trên đối tượng.
- [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644) — tham khảo giao thức quản lý vòng đời tài khoản giữa các hệ thống.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ về nguyên tắc xử lý và biện pháp bảo vệ dữ liệu trong phạm vi luật áp dụng.

> **Lưu ý áp dụng:** đây là tài liệu đào tạo về kiến trúc và quản trị quyền truy cập đối với dữ liệu cá nhân, **không phải chính sách quyền có hiệu lực, kiểm toán một hệ thống thật hay tư vấn pháp lý**. Vai trò, thời điểm phải thu hồi, điều kiện ngoại lệ, xử lý dữ liệu đã sao chép, quyền của cá nhân, retention và nghĩa vụ với bên nhận phải được thẩm định theo luật, hợp đồng, loại dữ liệu, nhiệm vụ và thiết kế thực tế. Không dùng việc gỡ một group, một kết quả SCIM hoặc một test PASS trong sandbox để tuyên bố mọi quyền và mọi bản sao dữ liệu đã được thu hồi hoàn toàn.
