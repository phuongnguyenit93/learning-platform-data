# Phân quyền theo mục đích và ngữ cảnh

Một nhân viên hỗ trợ của nền tảng học tập có quyền mở hồ sơ người học để giải quyết lỗi đăng nhập. Người này cũng có thể truy cập một số báo cáo tiến độ. Nhưng nếu họ lấy danh sách người học có điểm thấp để gửi cho một nhóm quảng cáo, việc đó có hợp lệ chỉ vì tài khoản đã được cấp quyền `read`? Nếu một quản lý doanh nghiệp có thể xem tỷ lệ hoàn thành khóa học của nhóm mình, điều đó có cho phép xem bài làm, dữ liệu sức khỏe trong tài liệu tải lên hoặc tiến độ của nhân viên thuộc doanh nghiệp khác không?

Đây là giới hạn của cách phân quyền chỉ dựa trên **vai trò người dùng**. Trong một hệ thống xử lý dữ liệu cá nhân, câu hỏi đúng không chỉ là **“Ai được mở tài nguyên?”** mà còn là **“Ai được thực hiện hành động nào đối với loại dữ liệu nào, cho mục đích nào, trong ngữ cảnh nào và với những điều kiện quyền riêng tư nào?”**

**Phân quyền theo mục đích và ngữ cảnh** (*purpose- and context-aware authorization*) kết hợp quyền truy cập kỹ thuật với giới hạn sử dụng dữ liệu thực tế. Nó có thể sử dụng RBAC, ABAC, quan hệ chủ thể–tài nguyên và chính sách theo mục đích để kiểm soát từng yêu cầu, kể cả khi vai trò và tài khoản vẫn hợp lệ.

Bài thuộc chương **Truy cập và ủy quyền** của module **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với việc bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích, tối thiểu hóa thu thập, minh bạch và quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư**.

> **Giới hạn pháp lý:** Cấp quyền trong ứng dụng **không tự tạo căn cứ pháp lý** để thu, sử dụng, tiết lộ hay giữ dữ liệu cá nhân. Quyền, cơ sở xử lý, điều kiện đặc thù, ngoại lệ và nghĩa vụ từng bên phụ thuộc luật, hợp đồng, hoạt động và nhóm chủ thể liên quan. Các quy tắc và đoạn mã dưới đây là **mô hình kỹ thuật minh họa**, không tự kết luận hoạt động được phép theo pháp luật hoặc đáp ứng đầy đủ một quy định cụ thể.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **xác thực**, **ủy quyền**, **căn cứ xử lý**, **phê duyệt nghiệp vụ** và **lựa chọn/quyền của chủ thể dữ liệu**.
2. Hiểu vai trò và hạn chế của **RBAC, ABAC, ReBAC** và **chính sách ràng buộc mục đích** trong hệ thống quản lý dữ liệu cá nhân.
3. Xây dựng quyết định dựa trên **principal – action – resource – purpose – context – privacy constraints**.
4. Thiết kế bộ phận **quyết định chính sách** và **thực thi chính sách** tại những điểm dữ liệu thật sự được truy xuất, sử dụng hoặc xuất ra ngoài.
5. Xác định giới hạn theo người học, vai trò, tổ chức/tenant, quan hệ giảng dạy, mức nhạy cảm, phiên truy cập, môi trường và hành động.
6. Phân biệt quyền **xem**, **sửa**, **xuất hàng loạt**, **tạo dữ liệu suy luận**, **gửi đối tác** và **xóa**, kể cả khi liên quan cùng một bảng dữ liệu.
7. Xử lý thay đổi mục đích, trạng thái đồng ý khi áp dụng, phản đối, hạn chế xử lý, yêu cầu xóa và các trường hợp dữ liệu có nhiều mục đích.
8. Bảo đảm quyết định còn hiệu lực trong **job bất đồng bộ, queue, cache, warehouse, backup, API đối tác và AI**.
9. Kiểm thử lỗi truy cập chéo tenant, BOLA/IDOR, vượt quyền, dùng sai mục đích và giám sát mà không thu thêm dữ liệu cá nhân thừa.

## 2. Phân biệt năm lớp quyết định thường bị gộp làm một

### 2.1. Xác thực (*authentication*)

Xác thực trả lời **“Chủ thể yêu cầu là ai hoặc hệ thống nào?”** Ví dụ nhân viên A đăng nhập bằng tài khoản doanh nghiệp với phương thức xác thực phù hợp.

Xác thực thành công chưa cho biết A được đọc dữ liệu nào, có đang làm việc cho khách hàng nào hay có được dùng kết quả vào mục đích gì.

### 2.2. Ủy quyền (*authorization*)

Ủy quyền trả lời **“Danh tính đó được thực hiện hành động nào trên tài nguyên nào trong điều kiện hiện tại?”** Ví dụ một giảng viên được xem tiến độ của lớp họ đang phụ trách, không phải tất cả lớp của nền tảng.

### 2.3. Căn cứ và điều kiện xử lý dữ liệu

Đây là câu hỏi quyền riêng tư/pháp lý: **“Hoạt động xử lý này có được phép và cần đáp ứng những điều kiện nào?”**

Một role `analytics_reader` có thể đọc bảng kết quả bài học về mặt kỹ thuật; điều đó **không tự cho phép** dùng kết quả làm hồ sơ marketing hoặc xếp hạng lao động. Căn cứ phải được xác định từ từng hoạt động và khung pháp luật áp dụng, không chỉ từ role hay một checkbox.

### 2.4. Phê duyệt nghiệp vụ

Chủ sản phẩm, data owner hoặc người quản lý có thể phê duyệt một nhiệm vụ cụ thể. Tuy nhiên, **“đã được trưởng nhóm duyệt” không thay cho nghĩa vụ pháp lý**, cũng không bảo đảm kỹ thuật chỉ cấp đúng phạm vi.

### 2.5. Quyền và lựa chọn của chủ thể dữ liệu

Người có dữ liệu có thể có quyền truy cập, sửa, xóa, phản đối, rút lại sự đồng ý hoặc những quyền khác khi đủ điều kiện. Trạng thái quyền có thể làm **thay đổi việc một luồng được tiếp tục sử dụng dữ liệu hay không**, nhưng không tự thay thế toàn bộ điều kiện xử lý.

### 2.6. Bảng tóm tắt

| Lớp | Ví dụ câu hỏi | Không được suy ra |
| --- | --- | --- |
| Xác thực | Người đăng nhập có đúng là giảng viên B? | B được xem mọi hồ sơ. |
| Ủy quyền | B có quyền `view_progress` cho lớp X? | B được dùng thông tin để quảng cáo. |
| Pháp lý/quyền riêng tư | Mục đích báo cáo lớp có căn cứ và điều kiện gì? | Một role ứng dụng tạo ra căn cứ pháp lý. |
| Phê duyệt nghiệp vụ | Chủ lớp đã giao B hỗ trợ lớp X chưa? | Phê duyệt cho X bao gồm mọi lớp và mọi mục đích. |
| Quyền/lựa chọn của cá nhân | Có ràng buộc xử lý nào cần áp dụng cho người học C? | Mọi quyền đều tuyệt đối hoặc giống nhau với mọi mục đích. |

**Một yêu cầu được phép cần thỏa những kiểm tra liên quan ở từng lớp; không dùng một lớp để bỏ qua lớp khác.**

## 3. Tại sao role-based access control chưa đủ?

**RBAC (Role-Based Access Control)** gắn hành động với vai trò như `support_agent`, `teacher`, `company_admin` hoặc `security_analyst`.

RBAC hữu ích vì rõ trách nhiệm và dễ vận hành cho những hoạt động ổn định. Nhưng trong quản trị dữ liệu cá nhân, role **không mô tả đầy đủ**:

- Nhân viên hỗ trợ đang xử lý ticket của người học nào.
- Giảng viên có đang được phân công giảng dạy lớp cụ thể không.
- Báo cáo thuộc doanh nghiệp nào và có chứa người của tenant khác không.
- Người dùng yêu cầu xem một bản ghi, export hàng loạt hay tạo dữ liệu suy luận.
- Mục đích xử lý có thay đổi từ “hỗ trợ học tập” sang “đánh giá nhân sự” không.
- Dữ liệu có thuộc loại nhạy cảm hoặc có người thứ ba trong file không.
- Lựa chọn hoặc quyền của chủ thể dữ liệu có đang hạn chế hoạt động này không.
- Quyền chỉ cần trong cửa sổ thời gian hay phiên công việc đã xác định.

Một role như `support_read_all` có thể phục vụ quá nhiều yêu cầu tiện lợi nhưng **tạo quyền truy cập vượt nhu cầu**.

### 3.1. Thêm role không phải lúc nào giải quyết được

Nếu tạo các role `teacher_class_A`, `teacher_class_B`, `teacher_class_C` cho mọi lớp, danh sách có thể bùng nổ khi lớp thay đổi. Tổ chức cần tính đến **quan hệ giảng viên–lớp–người học** ở thời điểm truy vấn.

### 3.2. Role còn có thể được dùng sai mục đích

Một nhân viên HR và một giảng viên đều có thể xem trạng thái hoàn thành cho nhiệm vụ phù hợp, nhưng **hành động, độ chi tiết, bối cảnh sử dụng và căn cứ** có thể khác. Không nên cấp chung một role “đọc tiến độ” rồi cho phép dùng dữ liệu tùy ý.

## 4. RBAC, ABAC, ReBAC và mục đích xử lý

| Mô hình | Dựa trên điều gì? | Ví dụ trong nền tảng học tập | Lưu ý |
| --- | --- | --- | --- |
| **RBAC** | Vai trò và nhóm quyền. | `teacher` có thể truy cập chức năng quản lý lớp. | Cần giới hạn lớp và loại dữ liệu thực tế. |
| **ABAC** (*Attribute-Based Access Control*) | Thuộc tính của người, dữ liệu, hành động và môi trường. | Chỉ truy cập kết quả khi đúng tenant, trạng thái phân công và mục đích. | Thuộc tính phải đáng tin cậy và được cập nhật. |
| **ReBAC** (*Relationship-Based Access Control*) | Quan hệ giữa principal và tài nguyên. | Giảng viên đang dạy lớp chứa người học đó. | Quan hệ phải có thời hạn và nguồn xác thực. |
| **Policy/Context-aware** | Các quy tắc và điều kiện theo bối cảnh. | Hỗ trợ kỹ thuật chỉ xem diagnostic fields trong ticket đang mở. | Quy tắc không tự quyết định nghĩa vụ pháp lý. |
| **Purpose-bound** | Mục đích sử dụng dữ liệu được phê duyệt. | Sự kiện học chỉ phục vụ tiếp tục bài, không tự chảy sang marketing. | Cần chặn ở data flow, không chỉ ghi nhãn mục đích. |
| **JIT/PAM** | Quyền đặc quyền theo nhiệm vụ và thời gian. | Kỹ sư được xem trạng thái đồng bộ trong cửa sổ xử lý lỗi. | Giải quyết thời hạn quyền, không thay kiểm tra mục đích. |

Các mô hình này **có thể phối hợp**. Một thiết kế hợp lý có thể bắt đầu bằng role, lọc theo tenant và quan hệ, kiểm tra mục đích cùng trạng thái quyền riêng tư, rồi áp dụng giới hạn bản ghi và cột dữ liệu.

### 4.1. Đừng đồng nhất “policy-based” với “đã hợp pháp”

Một policy engine trả về `allow` chỉ nói **bộ quy tắc đang cấu hình cho phép yêu cầu**. Nếu quy tắc thiếu dữ liệu trẻ em hoặc căn cứ xử lý chưa được đánh giá, kết quả `allow` có thể vẫn không đủ. Cần quản trị **nguồn và phiên bản chính sách** với trách nhiệm pháp lý/nghiệp vụ phù hợp.

### 4.2. Kết hợp có thứ tự và không bỏ qua ràng buộc

Một cách tư duy:

1. **Danh tính hợp lệ?**
2. **Hoạt động và căn cứ/điều kiện xử lý đã được chấp thuận theo phạm vi?**
3. **Principal có role, quan hệ và nhiệm vụ phù hợp?**
4. **Resource, tenant, dữ liệu và hành động có nằm trong scope?**
5. **Ngữ cảnh truy cập và quyền của cá nhân có cho phép thực thi lúc này?**
6. **Có nghĩa vụ giảm dữ liệu, che trường, ghi audit hoặc giới hạn thời gian?**

Kết quả không nhất thiết là nhị phân `allow/deny`. Có thể là **chỉ cấp một phần dữ liệu, yêu cầu thêm kiểm tra, ẩn một số trường hoặc chuyển đánh giá**, tùy khả năng hệ thống.

## 5. Mô hình quyết định: principal – action – resource – purpose – context

Một yêu cầu ủy quyền nên được biểu diễn thành những thành phần tách biệt.

### 5.1. Principal: ai thực hiện?

- Người học đang đăng nhập.
- Giảng viên được phân công.
- Nhân viên hỗ trợ xử lý ticket.
- Quản lý đào tạo của một tổ chức.
- Kỹ sư SRE xử lý sự cố.
- Service account chạy báo cáo.
- Nhà cung cấp hỗ trợ hoặc API đối tác.

**Principal là danh tính được xác minh**, không phải chuỗi `user_id` do client tự chọn. Với dịch vụ máy, cần định danh workload và người sở hữu trách nhiệm.

### 5.2. Action: muốn làm gì?

Phân biệt:

- `view_summary`: xem số liệu tổng hợp.
- `view_record`: xem bản ghi cá nhân.
- `view_sensitive_content`: xem file hoặc nội dung có tính nhạy cảm.
- `edit_progress`: sửa trạng thái bài học.
- `download_export`: tạo bản sao dữ liệu.
- `send_to_vendor`: chuyển dữ liệu cho bên nhận.
- `build_profile`: tạo hồ sơ/nhãn suy luận.
- `delete_data`: xóa hoặc xử lý theo quyền/hạn lưu.
- `grant_access`: cấp quyền cho người khác.

**Quyền đọc không tự bao gồm export hoặc gửi AI**. Cả hai có thể làm dữ liệu rời khỏi hệ thống và khó thu hồi hơn việc xem tại màn hình.

### 5.3. Resource: tài nguyên nào?

Resource có thể là API, khóa học, nhóm người học, một bản ghi, file tải lên, báo cáo, dataset hoặc model. Nên có:

- `resource_id` và loại tài nguyên.
- `tenant_id` hoặc pháp nhân liên quan.
- `data_subject_ref` trong phạm vi cần thiết.
- Loại dữ liệu và mức nhạy cảm theo đánh giá.
- Chính sách mục đích, thời hạn và các ràng buộc liên quan.
- Quan hệ sở hữu/được phân công.
- Khả năng chứa dữ liệu của người thứ ba.

Một file nộp bài có thể chứa thông tin **của nhiều chủ thể**. Không thể suy mọi người trong file đều có cùng quyền hoặc người tải tệp có toàn quyền đối với tất cả nội dung.

### 5.4. Purpose: vì sao dữ liệu được dùng?

Mục đích phải đủ cụ thể để kiểm tra:

- `account_access`: tạo và vận hành tài khoản.
- `learning_progress`: giúp người học theo dõi tiến độ.
- `teacher_feedback`: giảng viên đưa phản hồi trong lớp được phân công.
- `support_case_resolution`: giải quyết yêu cầu hỗ trợ cụ thể.
- `aggregate_course_reporting`: thống kê mức nhóm phù hợp.
- `optional_course_marketing`: tiếp thị khóa học trong phạm vi và điều kiện liên quan.
- `personalized_learning_recommendation`: gợi ý cá nhân hóa khi được đánh giá.
- `security_incident_response`: ứng phó sự cố hệ thống.

Mục đích không nên là giá trị tự do `any_business_purpose` hoặc `other` để đi qua mọi gate. Nên có **registry và chủ sở hữu**, điều kiện, dữ liệu được phép và người nhận phù hợp.

### 5.5. Context: điều kiện hiện tại

Context là những thuộc tính có liên quan tại **thời điểm yêu cầu**:

- Tenant và quan hệ với người có dữ liệu.
- Ticket, sự cố, lớp học hoặc chương trình đang hoạt động.
- Trạng thái phân công, hợp đồng hoặc ủy quyền đại diện.
- Môi trường production/staging và độ tin cậy của thiết bị/phiên khi phù hợp.
- Thời gian và cửa sổ quyền tạm.
- Độ nhạy cảm của bản ghi và trạng thái dữ liệu.
- Trạng thái xử lý theo mục đích, lựa chọn/quyền liên quan.
- Mức rủi ro thao tác: xem một bản ghi hay xuất hàng loạt.
- Cấu hình hiện hành và phiên bản chính sách.

**Context không phải “muốn thêm thông tin gì cũng được”**. Một tín hiệu như vị trí thiết bị, IP hoặc lịch sử hành vi nhân viên cũng có thể là dữ liệu cá nhân; chỉ sử dụng khi cần thiết, có điều kiện phù hợp và hạn chế lưu giữ.

## 6. Ngữ cảnh phải đáng tin cậy

### 6.1. Những thuộc tính không nên tin từ client

Ví dụ request:

~~~json
{
  "userId": "employee-42",
  "role": "super_admin",
  "tenantId": "company-A",
  "purpose": "privacy_review",
  "consent": true,
  "isEmergency": true
}
~~~

Client có thể tự điền những giá trị này. **Không được coi đó là bằng chứng quyền**.

Backend phải xác minh danh tính từ hệ thống xác thực, role và quan hệ từ nguồn quản trị, mục đích từ workflow được chấp thuận, trạng thái quyền riêng tư từ nguồn phù hợp, còn tình trạng khẩn cấp từ quy trình đã thiết kế.

### 6.2. Bảng nguồn sự thật

| Thuộc tính | Nguồn có thể đáng tin cậy | Lỗi cần tránh |
| --- | --- | --- |
| Danh tính principal | IdP, workload identity, phiên xác thực được kiểm chứng. | Tin `user_id` trong request body. |
| Vai trò | IAM/role service có phiên bản và quyền quản trị. | Tin chuỗi `role=admin` do client gửi. |
| Quan hệ lớp–giảng viên | Hệ thống phân công có owner và ngày hiệu lực. | Giảng viên tự khai đang phụ trách lớp. |
| Tenant của resource | Metadata lưu cùng resource hoặc kho tin cậy. | Dùng tenant từ query string để quyết định ownership. |
| Purpose đã được duyệt | Processing/purpose registry và workflow tương ứng. | Để caller chọn chuỗi bất kỳ. |
| Quyền/lựa chọn liên quan | Nguồn quản lý quyết định theo từng mục đích và phạm vi. | Dùng một cờ `consented=true` cho mọi hoạt động. |
| Hạn quyền tạm | Grant service/PAM có trạng thái hiện hành. | Chỉ tin token đã phát nhiều giờ trước. |
| Độ nhạy cảm dữ liệu | Classification/metadata và đánh giá nội dung phù hợp. | Đánh dấu mọi bảng thiếu tên là “phi cá nhân”. |

### 6.3. Thuộc tính có thể cũ

Một giảng viên đổi lớp lúc 10:00, nhưng cache quan hệ cập nhật lúc 12:00. Nếu không xét độ mới, người này có thể tiếp tục xem tiến độ lớp cũ.

Cần định nghĩa **độ mới chấp nhận được**, invalidation và cơ chế khi policy source không sẵn sàng. Không tự mặc định thuộc tính cũ vẫn đủ cho thao tác rủi ro cao.

## 7. Giới hạn theo tenant và quan hệ công việc

Trong nền tảng học tập đa khách hàng, việc phân cách tenant là lớp bắt buộc của quyền truy cập hệ thống.

### 7.1. Truy cập chéo tenant

Một quản lý thuộc tổ chức A nhập URL hồ sơ thuộc tổ chức B. Nếu API chỉ kiểm tra role `company_manager` rồi trả dữ liệu, đó là **lỗi kiểm soát đối tượng** thường gọi là *Broken Object Level Authorization* (BOLA/IDOR).

**Không dùng việc đoán khó ID hoặc ẩn nút trên frontend để thay kiểm tra backend.**

### 7.2. Quan hệ giảng dạy

Giảng viên nên được xem **người học thuộc lớp mình đang phụ trách theo phạm vi được giao**, không phải mọi người trong cùng một tenant. Quan hệ có thể thay đổi khi hết khóa, đổi người phụ trách hoặc chuyển người học.

### 7.3. Vai trò “super admin”

Tài khoản quản trị hạ tầng có thể cần quyền cấu hình hệ thống, nhưng không nhất thiết cần truy cập nội dung hồ sơ người học. Nên cân nhắc tách:

- Quyền quản trị cấu hình/hạ tầng.
- Quyền quản lý account và metadata.
- Quyền xem dữ liệu cá nhân.
- Quyền xem nội dung nhạy cảm.
- Quyền xuất và chia sẻ dữ liệu.

**Admin của hệ thống không mặc nhiên là admin của mọi mục đích xử lý.**

### 7.4. Truy vấn tổng hợp và nhóm nhỏ

Một dashboard trả tỷ lệ hoàn thành theo nhóm nhỏ có thể gián tiếp tiết lộ tiến độ của cá nhân dù không hiện tên. Phân quyền cần xét **độ hạt và nguy cơ nhận diện lại**, không chỉ tên bảng `aggregated_reports`.

## 8. Ràng buộc mục đích vào dữ liệu và luồng xử lý

### 8.1. Mục đích ở cấp hoạt động và data product

Một dữ liệu có thể phục vụ nhiều mục đích phù hợp, nhưng **không nên có nhãn “được dùng cho mọi thứ”**.

Ví dụ:

| Dữ liệu | Mục đích có thể được đánh giá | Điều cần giới hạn |
| --- | --- | --- |
| Email | Đăng nhập, gửi thông tin tài khoản, marketing riêng khi phù hợp. | Người nhận/kênh và điều kiện theo từng mục đích. |
| Tiến độ bài học | Hiển thị cá nhân, giảng viên hỗ trợ, báo cáo nhóm. | Độ chi tiết và ai được xem từng phạm vi. |
| Kết quả bài kiểm tra | Phản hồi học tập, chứng nhận. | Không tự dùng cho quyết định lao động. |
| Event sử dụng | Chẩn đoán lỗi, phân tích tính năng khi phù hợp. | Không tự lưu chi tiết vô hạn hoặc tạo hồ sơ mới. |
| File bài tập | Phản hồi/chấm bài trong mục đích đã xác định. | Không tự chuyển cho AI/đối tác chưa đánh giá. |
| Log an ninh | Phát hiện/điều tra sự cố. | Không tự tái sử dụng cho quảng cáo. |

Bảng này mô tả **các mục đích ứng viên cần được đánh giá**, không khẳng định mọi mục đích đều hợp pháp hoặc được triển khai.

### 8.2. Mục đích không nằm trong database một cách tự nhiên

Cùng một bảng `learning_events` có thể được nhiều dịch vụ truy cập. Vì vậy muốn ràng buộc mục đích, tổ chức cần:

1. Có **purpose registry** với owner, phạm vi và chính sách.
2. Liên kết data flow, API, dataset và nhà cung cấp với purpose được phê duyệt.
3. Kiểm tra ở nơi dữ liệu được **cấp, truy vấn, xuất hoặc dùng tiếp**.
4. Giới hạn các job phân tích và hệ thống downstream.
5. Có audit theo mục đích với lượng dữ liệu tối thiểu.
6. Phát hiện luồng mới không có mục đích hoặc vượt data contract.

Một nhãn `purpose_id` là bằng chứng tổ chức dữ liệu, **không phải biện pháp ngăn chặn nếu mọi dịch vụ đều có thể bỏ qua**.

### 8.3. Tránh function creep

Khi một nhóm muốn dùng lịch sử học để chấm điểm năng suất, phải đánh giá đó có phải **mục đích mới**, dữ liệu có cần thiết, căn cứ/điều kiện và tác động ra sao. Không chỉ tạo role `HR_READ` để dùng lại bảng.

## 9. Policy decision point và policy enforcement point

Một kiến trúc thường tách:

- **PEP (Policy Enforcement Point):** điểm thực tế chặn/cho phép truy vấn, che trường hoặc áp dụng điều kiện, ví dụ API gateway, service, database access layer, export worker.
- **PDP (Policy Decision Point):** thành phần đánh giá chính sách và trả quyết định phù hợp.
- **PIP (Policy Information Point):** nguồn cung cấp thuộc tính/quan hệ như IAM, tenant registry, purpose registry, quyền chủ thể.
- **PAP (Policy Administration Point):** nơi quản lý, rà soát, phiên bản hóa và phát hành chính sách.

Đây là **mô hình kiến trúc tham khảo**; hệ thống nhỏ có thể thực thi trong một service, miễn bảo đảm quyết định nhất quán, kiểm chứng và không thể bỏ qua dễ dàng.

~~~mermaid
flowchart TD
    A["Người dùng / workload có danh tính"] --> B["API / Data service: PEP"]
    B --> C["PDP: role + relation + resource + action + purpose + context"]
    D["IAM / phiên xác thực"] --> E["PIP: thuộc tính đáng tin cậy"]
    F["Tenant, lớp, data classification"] --> E
    G["Purpose registry, quyền/lựa chọn theo phạm vi"] --> E
    H["Grant, time, risk/incident context"] --> E
    E --> C
    I["PAP: chính sách được review và phiên bản hóa"] --> C
    C --> J{"Decision"}
    J -- "Deny" --> K["Không cấp dữ liệu; phản hồi phù hợp"]
    J -- "Review" --> L["Đánh giá/phê duyệt bổ sung"]
    J -- "Allow with obligations" --> M["PEP lọc row/column, action, export và audit"]
    M --> N["Kho dữ liệu / báo cáo / downstream được phép"]
~~~

### 9.1. Nghĩa vụ đi kèm quyết định

Ngoài `allow`, policy có thể trả các **obligations**:

- Chỉ những trường `sync_status` và `last_updated_at`.
- Chỉ người học trong lớp được phân công.
- Che email/số điện thoại nếu nhiệm vụ không cần.
- Không export; chỉ hiển thị trong support UI.
- Bắt buộc có ticket còn hiệu lực.
- Ghi audit metadata tối thiểu.
- Chỉ truy cập cho đến thời hạn grant.
- Hạn chế kết quả khi kèm dữ liệu người thứ ba.
- Cần người thứ hai xác nhận trước thao tác có tác động lớn khi thiết kế yêu cầu.

Nếu PDP trả `allow with restrictions` nhưng PEP **không áp dụng restrictions**, kiểm soát thực tế không đạt yêu cầu.

### 9.2. Chính sách nên mặc định từ chối khi thiếu điều kiện

Đối với yêu cầu có dữ liệu cá nhân, kết quả thiếu danh tính, tenant, policy version hoặc purpose được duyệt thường cần **không cấp dữ liệu** hoặc chuyển đánh giá. Không nên có fallback `allow_all` khi PDP timeout.

Cơ chế khẩn cấp nếu cần phải là **đường riêng có điều kiện, bảo vệ và hậu kiểm**, không phải tắt kiểm tra quyền riêng tư toàn hệ thống.

## 10. Mô hình rule: từ vai trò đến quyết định có bối cảnh

Một câu rule tốt:

> **Giảng viên đang được phân công lớp X** được **xem tiến độ** của **người học thuộc lớp X** cho **mục đích phản hồi học tập**, trong giới hạn dữ liệu cần thiết; **không tự bao gồm xem file nhạy cảm, export hàng loạt hoặc dùng kết quả cho đánh giá lao động**.

Một rule khác:

> **Nhân viên hỗ trợ** chỉ được xem **trạng thái tài khoản và lỗi đồng bộ** cho **người học liên quan ticket còn mở**, trong **cửa sổ xử lý**, với audit phù hợp; không có quyền xem bài làm trừ khi có đánh giá và quyết định riêng.

### 10.1. Các thành phần rule

| Thành phần | Ví dụ | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Principal condition | Role `teacher` và trạng thái active. | Role đến từ nguồn tin cậy không? |
| Relationship | Teacher được phân công lớp X. | Quan hệ có còn hiệu lực không? |
| Resource condition | Record thuộc lớp X và tenant A. | Tenant/record có xác minh từ DB không? |
| Action | `view_progress`. | Endpoint có chặn `export` khác không? |
| Purpose | `teacher_feedback`. | Purpose có trong registry và được duyệt không? |
| Privacy constraints | Dữ liệu có hạn chế xử lý/mục đích liên quan? | Nguồn quyết định có đủ mới và phân theo phạm vi không? |
| Context | Session, time, ticket, environment khi phù hợp. | Context do server xác minh hay client gửi? |
| Obligation | Che trường không cần, audit metadata. | PEP có thật sự áp dụng không? |

### 10.2. Không chỉ dùng role để phân quyền cột

Nếu giảng viên được xem `progress_percent` nhưng không được xem `medical_note`, kiểm soát phải hạn chế **dữ liệu trả ra**, kể cả khi cả hai trường nằm trong cùng một bản ghi hoặc JSON object.

## 11. Mẫu registry chính sách theo mục đích

Mẫu YAML sau minh họa **hồ sơ quản trị**, không phải cấu hình có thể tự dùng trong production.

~~~yaml
policy_id: learning-purpose-access-v1
policy_status: illustrative_pending_review
policy_owner: learning-privacy-and-data-governance
processing_activity_ref: learning-course-delivery
legal_and_privacy_assessment_ref: pending_context_review
purposes:
  - purpose_id: teacher-feedback
    description: Provide feedback for assigned learners
    allowed_data_categories:
      - learning_progress
      - assessment_summary
    allowed_actions:
      - view_progress
      - view_assessment_summary
    allowed_principal_relationships:
      - assigned_teacher_of_learning_group
    prohibited_actions:
      - bulk_export
      - send_to_external_ai
      - use_for_hr_ranking
    retention_rule_ref: pending_context_review
    rights_handling_ref: pending_context_review

  - purpose_id: support-case-resolution
    description: Diagnose a specific support case
    allowed_data_categories:
      - account_status
      - sync_error_metadata
    required_context:
      - authenticated_support_agent
      - active_case_link
      - approved_access_window
    allowed_actions:
      - view_diagnostic_fields
    prohibited_actions:
      - view_unrelated_assessment_content
      - export_personal_records
    retention_rule_ref: pending_context_review

  - purpose_id: aggregate-course-reporting
    description: Report course completion at appropriate group level
    allowed_data_categories:
      - completion_aggregates
    allowed_actions:
      - view_group_report
    extra_checks:
      - small_group_reidentification_risk
      - tenant_scope
    prohibited_actions:
      - infer_unapproved_individual_scores

change_triggers:
  - new_data_category
  - new_purpose_or_recipient
  - new_ai_feature
  - changed_subject_rights_handling
  - changed_retention_or_export
release_gate: not_approved
~~~

Mẫu này cố ý để `pending_context_review`. **Không thể đổi toàn bộ thành `approved` mà không thẩm định căn cứ, tính cần thiết, tác động, quyền, luồng dữ liệu và kiểm soát thực tế.**

### 11.1. Phân biệt dữ liệu cho phép và dữ liệu cần

`allowed_data_categories` là **giới hạn trên của policy**; endpoint vẫn nên trả **những trường cần cho thao tác cụ thể**. Cho phép xem dữ liệu tiến độ không có nghĩa phải trả toàn bộ event lịch sử.

### 11.2. Dùng mã ổn định và phiên bản

Mỗi purpose, action và policy nên có mã và chủ sở hữu. Khi sửa rule, cần có **phiên bản**, người duyệt, mốc hiệu lực, phương án rollback và kiểm tra hệ thống đang chạy phiên bản nào.

## 12. Pseudocode kiểm tra ủy quyền theo mục đích và ngữ cảnh

Đoạn TypeScript dưới đây minh họa cách kết hợp nhiều điều kiện. Phần thuộc tính phải được **backend lấy từ nguồn đáng tin cậy**; đây không phải một bộ máy ra quyết định pháp lý tự động.

~~~typescript
type Action =
  | "view_progress"
  | "view_diagnostics"
  | "export_records"
  | "send_to_ai";

type Decision =
  | { effect: "deny"; reasonCode: string }
  | { effect: "review"; reasonCode: string }
  | {
      effect: "allow";
      purposeId: string;
      allowedFields: string[];
      maxRecords: number;
      audit: "metadata_only";
    };

type TrustedRequest = {
  principalId: string;
  principalRoles: string[];
  principalTenantId: string;
  resourceId: string;
  resourceTenantId: string;
  dataCategory: string;
  action: Action;
  approvedPurposeId: string | null;
  assignedLearningGroup: boolean;
  activeSupportCase: boolean;
  supportGrantActive: boolean;
  subjectRestrictionForPurpose: boolean;
  processingConditionsMet: boolean;
  policyVersionCurrent: boolean;
};

function decideAccess(req: TrustedRequest): Decision {
  // Tất cả thuộc tính phải do backend/PIP xác minh;
  // không nhận trực tiếp cờ consent, tenant hoặc approved từ client.
  if (!req.processingConditionsMet || req.subjectRestrictionForPurpose) {
    return { effect: "deny", reasonCode: "processing_not_permitted" };
  }
  if (!req.policyVersionCurrent || req.approvedPurposeId === null) {
    return { effect: "review", reasonCode: "policy_or_purpose_unverified" };
  }
  if (req.principalTenantId !== req.resourceTenantId) {
    return { effect: "deny", reasonCode: "tenant_boundary" };
  }

  if (
    req.action === "view_progress" &&
    req.approvedPurposeId === "teacher-feedback" &&
    req.principalRoles.includes("teacher") &&
    req.assignedLearningGroup &&
    req.dataCategory === "learning_progress"
  ) {
    return {
      effect: "allow",
      purposeId: req.approvedPurposeId,
      allowedFields: ["lesson_id", "progress_percent", "updated_at"],
      maxRecords: 1,
      audit: "metadata_only"
    };
  }

  if (
    req.action === "view_diagnostics" &&
    req.approvedPurposeId === "support-case-resolution" &&
    req.principalRoles.includes("support_agent") &&
    req.activeSupportCase &&
    req.supportGrantActive &&
    req.dataCategory === "sync_error_metadata"
  ) {
    return {
      effect: "allow",
      purposeId: req.approvedPurposeId,
      allowedFields: ["sync_status", "error_code", "updated_at"],
      maxRecords: 1,
      audit: "metadata_only"
    };
  }

  // Export và gửi AI cần policy cụ thể, không kế thừa từ quyền read.
  return { effect: "deny", reasonCode: "no_matching_authorization_rule" };
}
~~~

**Điểm giới hạn của minh họa:** Hàm dùng các boolean tổng hợp như `processingConditionsMet`. Ở hệ thống thật, logic kiểm tra phải được gắn với **hoạt động xử lý, căn cứ/điều kiện, nhóm dữ liệu, phạm vi quyền và thời điểm hiệu lực**. Không có một cờ Boolean nào đủ thay hồ sơ quyền riêng tư đa mục đích.

### 12.1. Tại sao kết quả trả danh sách trường?

PEP cần biết không chỉ `allow`, mà còn **phải lọc output**. Nếu API query trả cả `email` và `assessment_note` rồi frontend mới ẩn, dữ liệu đã tới client và có thể bị xem qua network response.

### 12.2. Kiểm tra cả quyền trên đối tượng

`assignedLearningGroup=true` chỉ có ý nghĩa nếu được xác minh **cho chính resource đang yêu cầu**. Nếu chỉ có quan hệ với *một* lớp bất kỳ, không đủ để xem một người học thuộc lớp khác.

## 13. PEP tại API: không tin định danh đối tượng do client chọn

### 13.1. BOLA/IDOR trong một endpoint

Ví dụ API:

~~~text
GET /api/learners/{learnerId}/progress
~~~

Không đủ nếu chỉ kiểm tra:

~~~text
if user.role == "teacher":
    return progress(learnerId)
~~~

Cần kiểm tra quan hệ người yêu cầu với đúng người học, tenant của bản ghi, mục đích và những giới hạn liên quan.

### 13.2. Dòng xử lý đề xuất

~~~mermaid
sequenceDiagram
    participant U as User/Client
    participant A as Learning API (PEP)
    participant I as Identity/Relationship
    participant P as Policy Decision
    participant D as Data service
    U->>A: Request progress for learner X
    A->>I: Verify principal, tenant and class relationship
    I-->>A: Trusted attributes
    A->>P: Action + resource + approved purpose + context
    P-->>A: Decision, allowed fields and limits
    alt Allowed
        A->>D: Query restricted resource/fields
        D-->>A: Filtered result
        A-->>U: Minimum necessary fields
    else Denied or review required
        A-->>U: No personal data; appropriate response
    end
~~~

### 13.3. Quy tắc không truy vấn rộng rồi mới lọc tùy tiện

Nếu có thể, hãy áp dụng hạn chế **trước khi dữ liệu rời tầng có quyền truy cập**. Lấy 10.000 bản ghi và chỉ gửi một bản ghi có thể vẫn tạo rủi ro trong log, cache, debug, bộ nhớ job và các đường dùng tiếp.

Đặc biệt với hệ thống multi-tenant, **đặt điều kiện tenant và quan hệ trong đường truy vấn** giúp giảm nguy cơ bỏ sót ở frontend.

### 13.4. Đừng trả dữ liệu trong lỗi

Khi bị từ chối, response không nên chứa nội dung bản ghi, token, lý do nhạy cảm hoặc một phần kết quả trước khi kiểm tra. Cần cân nhắc **không tiết lộ sự tồn tại của đối tượng** cho người không có quyền khi phù hợp.

## 14. Database row-level security và hạn chế cột

### 14.1. Dùng database như lớp bảo vệ bổ sung

Row-level security (RLS) có thể hạn chế những dòng mà một database principal nhìn thấy, đặc biệt khi có nhiều đường truy vấn.

Minh họa ý tưởng SQL (cú pháp cụ thể và cơ chế session phải được đánh giá theo hệ quản trị CSDL):

~~~sql
-- MẪU HỌC TẬP: không sử dụng trực tiếp trong production.
-- Điều kiện tenant phải lấy từ context được server xác minh.
CREATE POLICY tenant_isolation_policy
ON learner_progress
USING (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

**Cảnh báo quan trọng:** Một session variable như `app.tenant_id` chỉ đáng tin nếu ứng dụng và cơ sở dữ liệu quản lý được **ai có quyền đặt nó**, có cơ chế reset đúng khi dùng connection pool và không cho role vượt RLS theo cách ngoài kiểm soát. Nếu client có thể đặt giá trị tùy ý, policy không tạo biên giới tenant thật.

### 14.2. RLS không tự chứng minh mục đích

RLS hạn chế row, nhưng **không tự quyết định vì sao người dùng được xem dữ liệu**. Cùng một dòng có thể được xem hợp lệ cho nhiệm vụ hỗ trợ nhưng không phù hợp để gửi quảng cáo. Cần kết hợp purpose policy ở API, data service hoặc tầng truy cập dữ liệu.

### 14.3. Tránh cấp `SELECT *` cho mọi công việc

Giới hạn theo **view/column** giúp tránh gửi dữ liệu không cần. Ví dụ một diagnostic view chỉ trả `sync_status`, `error_code` và `updated_at` thay vì toàn bộ hồ sơ.

Không chỉ dựa vào việc frontend ẩn trường trong bảng hiển thị.

### 14.4. Stored procedures và service identities

Một stored procedure hoặc service account có đặc quyền cao có thể bỏ qua kiểm soát mà API thông thường phải theo. Cần xem **đường chạy thực tế của job, migration, báo cáo, export và người quản trị**, không chỉ một endpoint dành cho người dùng.

## 15. Quyền theo mục đích trong báo cáo và phân tích dữ liệu

### 15.1. Quyền xem dashboard không đồng nghĩa quyền xem dữ liệu nguồn

Một người quản lý đào tạo có thể cần biết tỷ lệ hoàn thành theo nhóm để điều chỉnh lịch học. Họ có thể **không cần** xem thời gian xem video từng phút hoặc nội dung câu trả lời cá nhân.

### 15.2. Phân tách data product

Có thể tách:

- **Operational progress:** dữ liệu phục vụ người học tiếp tục bài.
- **Teacher feedback:** tập dữ liệu theo lớp được phân công.
- **Aggregate analytics:** số liệu nhóm phù hợp với mục đích.
- **Support diagnostics:** trường kỹ thuật phục vụ lỗi cụ thể.
- **Security monitoring:** dữ liệu bảo vệ hệ thống theo giới hạn.
- **Research/AI data product:** chỉ khi đã đánh giá mục đích, căn cứ, quyền, bên nhận và rủi ro.

Một data warehouse chứa tất cả không có nghĩa mọi principal dùng warehouse đều có thể truy vấn từng data product cho mọi mục đích.

### 15.3. Báo cáo nhóm nhỏ

Cột “số người chưa hoàn thành = 1” trong nhóm hai người có thể giúp quản lý suy ra danh tính. Kiểm soát phải xét **nguy cơ tái nhận diện, số người trong nhóm, trường đối chiếu và kết quả lặp lại**, không tự gắn nhãn tổng hợp là “vô danh”.

### 15.4. Quyền xuất dữ liệu

Export tạo bản sao mới có thể nằm ngoài hệ thống chính. Nên có action riêng, giới hạn khối lượng/độ nhạy cảm, phân quyền người nhận, nhật ký tối thiểu và quy tắc xử lý bản xuất. `view_report` không tự suy ra `export_raw_records`.

## 16. Quyền theo mục đích khi dùng AI và suy luận

### 16.1. Một đường xử lý mới không chỉ là một API call

Khi dịch vụ gợi ý AI nhận lịch sử học, có thể phát sinh:

- Input/prompt gồm dữ liệu cá nhân.
- Context retrieval từ kho vector hoặc database.
- Log và bộ nhớ phiên của công cụ.
- Embedding hoặc nhãn suy luận liên kết đến cá nhân.
- Nhà cung cấp hoặc bên xử lý phụ.
- Kết quả đưa vào hồ sơ hoặc ra quyết định.
- Phạm vi lưu giữ, xóa và quyền liên quan.

**Quyền đọc dữ liệu cho chức năng tìm kiếm không tự cấp quyền gửi cùng dữ liệu vào AI ngoài.**

### 16.2. Kiểm tra ở thời điểm retrieval

Một mô hình có thể truy xuất tài liệu từ kho chung. Nếu hệ thống chỉ kiểm tra quyền khi index tài liệu mà không kiểm tra **principal, resource, purpose và context tại thời điểm retrieval**, dữ liệu của tenant/lớp khác có thể bị đưa vào prompt hoặc câu trả lời.

### 16.3. Quyền đối với dữ liệu suy luận

Nhãn `likely_to_drop_out` hoặc `engagement_score` gắn với người học có thể là dữ liệu cá nhân. Cần xác định ai được xem, mục đích gì, tính chính xác, khả năng phản hồi/quyền và thời hạn; không coi đây là dữ liệu “do AI tạo nên” nên có thể dùng tùy ý.

### 16.4. Phương án ít dữ liệu hơn

Trước khi bật tính năng gợi ý, có thể xem dùng **chủ đề người học vừa chọn** thay vì toàn bộ lịch sử bài làm; hoặc thực hiện tính toán trong phạm vi hệ thống với dữ liệu đã giảm độ chi tiết, nếu vẫn phù hợp mục đích.

## 17. Lựa chọn và quyền của chủ thể dữ liệu trong authorization

Một policy quyền truy cập không chỉ xem danh tính người gọi. Nó còn có thể cần biết **quyết định liên quan đến người có dữ liệu**.

### 17.1. Không dùng một cờ “đã đồng ý”

Trạng thái `consent=true` không mô tả:

- Đồng ý cho mục đích nào?
- Phiên bản thông tin và lựa chọn nào?
- Ai có thẩm quyền thực hiện, đặc biệt với trẻ em?
- Phạm vi trường dữ liệu và bên nhận nào?
- Quyền rút lại có hiệu lực từ khi nào?
- Hoạt động nào dựa trên sự đồng ý và hoạt động nào có căn cứ khác?

**Không phải mọi xử lý đều dựa vào consent**, và một quyết định rút lại chỉ được đánh giá đối với phạm vi/căn cứ thực tế theo pháp luật áp dụng.

### 17.2. Phản đối hoặc hạn chế xử lý

Một người dùng có thể phản đối một hoạt động theo điều kiện áp dụng. Policy nên cho phép **dừng đúng luồng bị ảnh hưởng**; không biến trạng thái đó thành lệnh cấm mọi hoạt động khác có căn cứ phù hợp, cũng không để luồng marketing tiếp tục vì role vẫn có quyền đọc.

### 17.3. Truy cập, sửa và xóa

Quy trình xử lý quyền có thể cần một số nhân viên xem dữ liệu để tìm nguồn, nhưng phạm vi được cấp phải phù hợp yêu cầu. Đối với sửa/xóa, còn cần đánh giá **dữ liệu của người thứ ba, ngoại lệ hợp lệ, bản sao và dữ liệu dẫn xuất**.

### 17.4. Quyền theo từng mục đích thay vì toàn bộ bản ghi

Ví dụ một email có thể còn cần để đăng nhập trong khi mục đích tiếp thị bị dừng. Policy cần cấm hoạt động `send_marketing_message` trong điều kiện tương ứng nhưng **không mặc định xóa email dùng cho tài khoản** nếu còn căn cứ phù hợp.

## 18. Phân quyền và thời hạn lưu giữ

Truy cập theo mục đích cần tương thích với quy tắc **thời hạn lưu dữ liệu theo mục đích**.

### 18.1. Khi mục đích kết thúc

Một data product có thể bị ngừng, nhưng dữ liệu còn trong hệ thống vì mục đích khác có căn cứ hoặc nghĩa vụ lưu giữ. Hệ thống phải:

1. Ngừng những action thuộc mục đích đã kết thúc.
2. Giới hạn người nhận và việc dùng tiếp.
3. Đánh giá xóa/ẩn danh/hạn chế phù hợp với từng nguồn.
4. Giữ bằng chứng tối thiểu và ngoại lệ hợp lệ nếu có.
5. Chặn job/replay tái tạo luồng đã dừng.

Không coi “dữ liệu còn ở database” là bằng chứng mọi mục đích xử lý vẫn còn hiệu lực.

### 18.2. Dữ liệu đang legal hold

Nếu một phần dữ liệu được giữ cho mục đích có căn cứ như bảo quản chứng cứ, không được dùng nó cho quảng cáo hoặc huấn luyện AI chỉ vì nó còn tồn. Policy có thể cho phép **các thao tác bảo quản/kiểm tra được xác định** và cấm luồng sử dụng khác.

### 18.3. Khôi phục backup

Sau restore, những grant cũ hoặc trạng thái lựa chọn/quyền cũ có thể xuất hiện lại. Cần có cơ chế **tái áp dụng quyết định hiệu lực gần nhất** trước khi tiếp tục xử lý dữ liệu trong phạm vi bị ảnh hưởng.

## 19. Truy cập trong job bất đồng bộ, queue và cache

### 19.1. Quyết định lúc enqueue chưa đủ

Một tác vụ xuất báo cáo được tạo lúc 09:00 khi quản lý còn được phân công; lúc 09:30 người này bị đổi quyền; worker bắt đầu chạy lúc 10:00. Nếu chỉ kiểm tra tại lúc enqueue, tác vụ có thể xuất dữ liệu **sau khi quyền hết hiệu lực**.

Cần xác định chính sách về **kiểm tra lại tại thời điểm thực thi**, đặc biệt đối với hành động rủi ro cao hoặc dữ liệu có thể chịu quyết định quyền mới.

### 19.2. Job cần danh tính và purpose

Một job không nên chạy với credential `data_platform_superuser` rồi bỏ qua toàn bộ kiểm soát. Nên ghi nguồn yêu cầu, mục đích, tenant, scope và trạng thái grant, đồng thời dùng service identity với quyền giới hạn.

### 19.3. Cache quyết định có rủi ro

Cache PDP giúp giảm độ trễ nhưng có thể dùng **trạng thái role, quan hệ, quyền hoặc mục đích đã cũ**. Cần có chiến lược TTL, invalidation, version hoặc kiểm tra nguồn khi hành động nhạy cảm.

Một số thao tác có thể dùng cache đã đánh giá phù hợp, nhưng **không tự áp cùng mức độ trễ cho mọi trường hợp**.

### 19.4. Event replay và retry

Một event cũ ghi “được phép chia sẻ cho marketing” có thể bị replay sau khi người dùng thay đổi quyết định. Worker cần dựa trên **trạng thái hiện hành và phiên bản phù hợp**, thay vì coi payload lịch sử là quyền vĩnh viễn.

### 19.5. Tín hiệu quyền trong data pipeline

Dữ liệu có thể đi qua nhiều tầng: API → queue → kho phân tích → báo cáo → export. Mỗi bước nên có **mục đích, bên nhận và chính sách cho hoạt động riêng**, không tự thừa kế một `allow` ban đầu để làm bất kỳ việc gì sau đó.

## 20. Phân quyền và dữ liệu người thứ ba

Người học có thể tải ảnh màn hình có tên và hội thoại của bạn học. Giảng viên có quyền xem bài nộp để chấm **không có nghĩa mọi nội dung của người thứ ba trong ảnh được phép dùng cho mục đích khác**.

Các biện pháp cân nhắc:

- Hướng dẫn giảm dữ liệu trước upload.
- Phân quyền theo mục đích chấm/đưa phản hồi, không tự cho marketing hoặc nghiên cứu.
- Che thông tin không cần khi hiển thị/trích xuất.
- Giới hạn người được tải bản gốc.
- Đánh giá quyền của người có dữ liệu khác và nguồn thu gián tiếp.
- Theo dõi bản sao file, thời hạn lưu và người nhận.

**Quan hệ với người tải tệp không tự suy ra quyền đối với tất cả cá nhân xuất hiện trong dữ liệu.**

## 21. Phân quyền trong tình huống khẩn cấp và truy cập tạm

### 21.1. Ngữ cảnh khẩn cấp không phải bypass mặc định

Một kỹ sư đang xử lý sự cố có thể cần quyền tạm vào dữ liệu vận hành. Điều kiện nên gồm **incident cụ thể, scope, hành động, thời hạn, owner và hậu kiểm**.

Nếu có cơ chế **break-glass** khi IAM thông thường không hoạt động, đó phải là một đường dự phòng được chuẩn bị, giới hạn và kiểm chứng; không phải cờ `isEmergency=true` do caller tự gửi để vượt mọi chính sách.

### 21.2. Tách quyền cấu hình khỏi quyền nội dung

Có thể cần khôi phục dịch vụ bằng quyền cấu hình mạng hoặc sửa job mà **không cần đọc kết quả bài học**. Phân quyền nên giúp khôi phục kỹ thuật mà không tạo quyền không cần đối với nội dung cá nhân.

### 21.3. Không dùng ticket để tạo căn cứ pháp lý mới

Một ticket khẩn cấp có thể chứng minh nhu cầu nghiệp vụ, nhưng **không tự miễn điều kiện theo luật/hợp đồng**. Khi một hoạt động đòi đánh giá privacy/legal riêng, cần cơ chế phù hợp, kể cả trong khẩn cấp.

### 21.4. Hậu kiểm không thay cho kiểm soát trước

Ghi log để “sẽ kiểm tra sau” không đủ nếu có thể cấp quyền hẹp hơn trước. Hậu kiểm là một lớp bổ sung cho tình huống đã được thiết kế, không phải cách hợp thức hóa truy cập ngoài phạm vi.

## 22. Tình huống xuyên suốt: nền tảng học tập đa tenant

### 22.1. Bối cảnh và các nhóm người

Nền tảng phục vụ nhiều doanh nghiệp. Mỗi doanh nghiệp quản lý lớp đào tạo riêng. Có:

- Người học xem tiến độ cá nhân.
- Giảng viên được phân công các lớp.
- Quản lý đào tạo của từng doanh nghiệp.
- Nhân viên hỗ trợ của nền tảng.
- Đội an ninh và vận hành.
- Một dịch vụ gợi ý nội dung mới.
- Bộ phận HR của từng doanh nghiệp.
- Nhà cung cấp lưu trữ hoặc AI khi được tích hợp.

Dữ liệu gồm email, lớp học, tiến độ, kết quả kiểm tra, bài tập tải lên, event truy cập và dữ liệu suy luận nếu được tạo.

### 22.2. Các yêu cầu điển hình

| Yêu cầu | Người gọi | Đánh giá authorization theo ví dụ |
| --- | --- | --- |
| Xem tiến độ bản thân. | Người học A. | Kiểm tra quan hệ chủ thể–bản ghi, đúng tài khoản và trường cần thiết. |
| Xem tiến độ lớp X. | Giảng viên B đang được phân công lớp X. | Chỉ dữ liệu học phục vụ phản hồi, giới hạn đối tượng và trường. |
| Xem tiến độ lớp Y. | Giảng viên B không được phân công Y. | Từ chối dù role `teacher` hợp lệ. |
| Xem tỷ lệ hoàn thành nhóm. | Quản lý tenant A. | Lọc tenant, phân quyền report và kiểm tra nhóm nhỏ. |
| Export toàn bộ bài làm cá nhân. | Quản lý tenant A. | Không tự cho phép từ quyền xem báo cáo; cần mục đích và điều kiện riêng. |
| Xem mã lỗi tài khoản liên quan ticket. | Support C có ticket hợp lệ. | Chỉ trường diagnostic, có cửa sổ, audit và quan hệ ticket. |
| Tạo điểm năng suất từ lịch sử học. | HR của tenant A. | Mục đích mới cần đánh giá riêng; role HR không tự cho phép. |
| Gửi bài tập vào AI ngoài. | Dịch vụ gợi ý. | Không tự suy từ quyền đọc; kiểm tra purpose, vendor, dữ liệu/điều kiện. |
| Truy cập tenant B qua URL. | Quản lý tenant A. | Từ chối ở backend trước khi trả dữ liệu. |

### 22.3. Điểm rủi ro 1 — Giảng viên đổi lớp

B được phân công lớp X trong tháng trước nhưng nay đã chuyển sang lớp Z. Role `teacher` không đổi. Nếu API dùng cache quan hệ quá lâu, B có thể tiếp tục xem người học lớp X.

**Thiết kế:** quan hệ có nguồn tin cậy, mốc hiệu lực, invalidation và kiểm tra đúng lớp ở thời điểm truy vấn.

### 22.4. Điểm rủi ro 2 — Support có ticket nhưng mở nhầm người

Ticket nói lỗi đăng nhập của người học C, nhưng nhân viên hỗ trợ thay `learnerId` trong URL thành D. Nếu hệ thống chỉ xem ticket còn mở mà không kiểm tra **ticket có liên quan đến D**, sẽ xuất hiện lỗ hổng.

**Thiết kế:** policy kiểm tra quan hệ **ticket–subject–resource**, không chỉ có bất kỳ ticket nào.

### 22.5. Điểm rủi ro 3 — Bảng báo cáo nhóm nhỏ

Quản lý cần tỷ lệ hoàn thành nhưng trong một đội có hai người. Kết quả tổng hợp có thể cho biết người nào chưa hoàn thành khi kết hợp lịch làm việc.

**Thiết kế:** đánh giá độ hạt và rủi ro tái nhận diện; thay vì chỉ gắn nhãn dữ liệu “aggregate”, cần kiểm tra các bộ lọc và kết quả truy vấn.

### 22.6. Điểm rủi ro 4 — Dùng dữ liệu học cho HR

Quản lý đào tạo muốn cấp quyền cho HR để xếp hạng mức độ tham gia dựa trên thời gian xem video. Đây có thể là **mục đích khác**, với tác động đến quyền và cơ hội của nhân viên.

**Thiết kế:** chưa mở role hoặc data product mới khi chưa làm rõ mục đích, căn cứ/điều kiện, tính cần thiết, minh bạch, độ chính xác, quyền và đánh giá tác động khi cần. Xem phương án **thống kê nhóm ít dữ liệu hơn**.

### 22.7. Điểm rủi ro 5 — AI truy xuất tài liệu chéo tenant

Dịch vụ gợi ý dùng vector search chung; dữ liệu bài tập của tenant B có thể xuất hiện trong kết quả cho người học tenant A vì bộ lọc ACL không được áp dụng ở retrieval.

**Thiết kế:** kiểm tra tenant, quyền và purpose **trước khi đưa nội dung vào context của mô hình**, kiểm thử leakage và đối chiếu index với nguồn quyền hiện hành.

### 22.8. Điểm rủi ro 6 — Quyền của người học thay đổi

Người học thay đổi một lựa chọn tùy chọn liên quan đến gợi ý cá nhân hóa. Dịch vụ gợi ý đã enqueue job từ trước; việc hiển thị nút tắt trong UI chưa chắc ngừng job.

**Thiết kế:** nguồn quyết định theo từng mục đích, sự kiện thay đổi có phiên bản, worker kiểm tra tại thời điểm chạy, phối hợp bên nhận phù hợp và không tái tạo sau replay.

### 22.9. Kết luận tình huống

Không tồn tại một role duy nhất bảo đảm mọi hoạt động trên đều phù hợp. **Phân quyền phải gắn với tài nguyên cụ thể, quan hệ, tenant, hành động, mục đích, quyền/lựa chọn và ngữ cảnh đang có hiệu lực**.

## 23. Test case theo mục đích và ngữ cảnh

Bộ kiểm thử phải kết hợp **positive cases, negative cases và kiểm tra ranh giới**, sử dụng dữ liệu thử thay vì sao chép hồ sơ thật không cần thiết.

| Test case | Kết quả mong đợi |
| --- | --- |
| Người học xem bản ghi tiến độ của mình. | Chỉ dữ liệu và thao tác trong phạm vi hợp lệ được trả. |
| Người học đổi ID thành người khác. | Không trả dữ liệu của người khác. |
| Quản lý tenant A truy cập ID tenant B. | Từ chối tại backend. |
| Giảng viên đã hết phân công lớp X. | Không tiếp tục xem lớp X qua cache/quyền cũ. |
| Support có ticket C nhưng truy vấn D. | Từ chối vì ticket–resource không khớp. |
| Support yêu cầu `view_diagnostics`. | Chỉ trường diagnostic, không trả bài làm/email thừa. |
| Support đổi action thành `export_records`. | Không kế thừa quyền đọc để export. |
| API nhận `purpose=marketing` do client tự gửi. | Không tin input, dùng purpose được duyệt từ nguồn tin cậy. |
| Resource chứa dữ liệu nhạy cảm ngoài mục đích. | Che/giới hạn hoặc chuyển đánh giá phù hợp. |
| Trạng thái quyền theo mục đích thay đổi. | Luồng liên quan phản ánh quyết định đúng điều kiện. |
| Consent tùy chọn không có nhưng mục đích khác có căn cứ. | Không gộp xử lý; đánh giá riêng từng mục đích. |
| Dữ liệu đang được giữ hạn chế theo legal hold. | Không tự dùng cho marketing/AI hoặc mục đích khác. |
| Token cũ vẫn chứa role được thu hồi. | Quyết định nhạy cảm được kiểm tra lại phù hợp. |
| Queue job chạy sau khi grant hết hạn. | Kiểm tra hiệu lực tại lúc chạy, không dựa duy nhất enqueue. |
| Policy source timeout. | Không có fallback tự cho phép tất cả. |
| PEP được trả `allow with fields`. | Không để lộ các field ngoài danh sách cho phép. |
| Database connection pool tái sử dụng session. | Context tenant/role được reset, không rò trạng thái người trước. |
| Export hợp lệ cho tenant A. | Chỉ nguồn đúng tenant, khối lượng/trường và bên nhận được phép. |
| Báo cáo nhóm rất nhỏ. | Được đánh giá khả năng nhận diện trước khi trả kết quả. |
| AI retrieval cho người học tenant A. | Không đưa tài liệu tenant B vào prompt/context. |
| Restore bản phân quyền cũ. | Quyền/giới hạn hiện hành được tái áp dụng trước phục vụ. |
| Thay policy version hoặc purpose registry. | Trigger review và áp dụng phiên bản theo kế hoạch. |
| Người dùng có nhiều vai trò. | Không kết hợp vô ý thành quyền vượt phạm vi của từng mục đích. |
| Chạy test với tài khoản giả. | Không phải cấp quyền vào production data chỉ để thử kiểm soát. |

### 23.1. Kiểm thử không chỉ nhìn HTTP status

Một API trả `403` ở endpoint chính nhưng event đã được gửi đến queue trước khi đánh giá, hoặc dữ liệu đã đi vào log, vẫn có thể gây rủi ro. Cần quan sát **network, backend, cache, query, dataflow và bên nhận**.

### 23.2. Kiểm thử cả quyền cấp qua nhóm

Một principal có thể nhận quyền trực tiếp, từ nhóm, vai trò kế thừa hoặc service token. Kiểm thử cần xét **kết hợp policy và đường ủy quyền**, không chỉ tài khoản đã được cấu hình theo cách đơn giản nhất.

### 23.3. Kiểm tra thay đổi quan hệ và dữ liệu

Thay giảng viên, chuyển tenant, đóng lớp, thay trạng thái tài khoản, sửa hồ sơ hoặc thay mục đích đều có thể khiến quyền phải được **đánh giá lại**.

## 24. Logging và khả năng giải trình của policy

### 24.1. Những gì nên ghi

Một quyết định có thể cần lưu:

- Tham chiếu danh tính principal và loại workload.
- Action, resource và tenant ở độ chi tiết phù hợp.
- Mục đích/processing activity được đánh giá.
- Policy ID/phiên bản và kết quả.
- Thời điểm, nguồn kiểm tra, loại obligation áp dụng.
- Ticket hoặc grant khi liên quan.
- Mã lý do từ chối/đánh giá bổ sung.
- Dấu hiệu export, vượt scope, lỗi cache hoặc thuộc tính thiếu.

### 24.2. Không lưu nguyên dữ liệu nhạy cảm trong audit

Không cần sao chép nội dung bài làm, email, prompt, token hay lời khai của trẻ vào log quyết định nếu mục đích giải trình có thể đạt bằng ID, metadata và tham chiếu được bảo vệ.

### 24.3. JSON minh họa

~~~json
{
  "decision_id": "AUTHZ-DEMO-004",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "principal_ref": "demo-teacher-01",
  "action": "view_progress",
  "resource_ref": "demo-learner-02",
  "tenant_ref": "demo-tenant-A",
  "purpose_ref": "teacher-feedback",
  "policy_id": "learning-purpose-access-v1",
  "result": "allow_with_field_restrictions",
  "obligations": ["limit_to_progress_fields", "metadata_audit"],
  "personal_data_payload_logged": false,
  "example_only": true
}
~~~

Log này là dữ liệu giả. Bản ghi audit thật cũng có thể là dữ liệu cá nhân của nhân viên/nhà cung cấp; phải có mục đích, quyền xem và thời hạn lưu phù hợp.

### 24.4. Theo dõi quyết định bị từ chối

Nhiều yêu cầu bị từ chối có thể phản ánh tấn công, lỗi tích hợp hoặc policy quá nghiêm so với nhu cầu hợp lệ. Cần phân tích **nguyên nhân và xu hướng**, không tự hạ rule chỉ để giảm tỷ lệ `deny`.

## 25. Quản trị chính sách và phân công trách nhiệm

| Vai trò | Trách nhiệm chính | Bằng chứng |
| --- | --- | --- |
| Product/business owner | Định nghĩa chức năng, mục đích và mức dữ liệu cần. | Yêu cầu nghiệp vụ, danh sách hành động và người dùng. |
| Data owner/steward | Phân loại dữ liệu, quan hệ, tenant, data product và lineage. | Inventory, schema, mapping và quy tắc chia sẻ. |
| Privacy/Legal | Xác định căn cứ, điều kiện, quyền và giới hạn mục đích theo luật. | Hồ sơ xử lý, điều kiện, ý kiến chuyên môn và đánh giá tác động khi cần. |
| Security/IAM | Bảo đảm danh tính, role, ABAC, JIT, PAM và an toàn policy. | IAM config, kiểm thử vượt quyền, quản trị credential. |
| Backend/data engineering | Triển khai PEP/PDP/PIP, row/column restriction, API/job. | Policy test, API contract, query, dataflow evidence. |
| Analytics/AI team | Áp dụng quyền và mục đích cho pipeline, dữ liệu dẫn xuất và model. | Data product scope, model input/outputs, kiểm tra retrieval. |
| UX/Support/DSR | Giải thích đúng quyền, tiếp nhận yêu cầu và phản hồi. | Notice, hồ sơ quyền, kiểm thử trải nghiệm. |
| Compliance/QA | Kiểm tra rule có hoạt động, giám sát sai lệch và thay đổi. | Coverage, test logs, audit và CAPA. |
| Người phê duyệt theo phân cấp | Quyết định phạm vi/phát hành và rủi ro còn lại trong thẩm quyền. | Decision log, điều kiện, người duyệt, thời hạn. |

### 25.1. Phân tách người tạo và người duyệt policy

Một kỹ sư hoặc chủ hệ thống có thể đề xuất thay đổi rule. Với dữ liệu nhạy cảm hoặc thay đổi quyền rộng, cần kiểm tra/phê duyệt theo rủi ro và thẩm quyền phù hợp. Không để người muốn xuất dữ liệu **tự bổ sung `allow export_all` rồi tự xác nhận**.

### 25.2. Policy as code vẫn cần kiểm soát nội dung

Đưa chính sách vào Git, CI/CD hoặc policy engine giúp kiểm thử và truy vết, nhưng **không tự đảm bảo rule đúng về mục đích**. Cần review chuyên môn, test trên luồng thật và có đường rollback khi phát hiện sai.

### 25.3. Xử lý xung đột chính sách

Nếu role cho phép nhưng purpose policy từ chối, cần có **quy tắc giải quyết xung đột rõ**. Với ràng buộc bảo vệ bắt buộc, thường không được bỏ qua bằng một role rộng hơn. Không tự đặt nguyên tắc “một allow bất kỳ thắng tất cả deny”.

## 26. Khi nào phải đánh giá tác động hoặc thay thiết kế?

Phân quyền là một lớp bảo vệ, không phải lời giải cho mọi hoạt động dữ liệu. Đánh giá chuyên sâu có thể cần khi:

- Thêm mục đích dùng dữ liệu ngoài kỳ vọng ban đầu.
- Tạo điểm đánh giá cá nhân, hồ sơ suy luận hoặc quyết định có ảnh hưởng lớn.
- Kết hợp dữ liệu từ học tập và nhân sự.
- Dùng dữ liệu trẻ em, thông tin nhạy cảm hoặc nhóm dễ bị tổn thương.
- Chia sẻ đến bên nhận/AI mới hoặc chuyển dữ liệu theo ngữ cảnh pháp lý mới.
- Khó thực hiện quyền truy cập, sửa, xóa hoặc phản đối.
- Phân quyền phụ thuộc nguồn quan hệ không kiểm chứng được.
- Có khả năng xuất, công khai hoặc tái nhận diện dữ liệu quy mô lớn.
- Thời hạn lưu kéo dài hoặc dùng lại dữ liệu sau khi mục đích kết thúc.

**Không tự kết luận một tín hiệu luôn làm DPIA bắt buộc ở mọi nơi**. Cần xem luật áp dụng và mức độ rủi ro thực tế. Trong một số trường hợp, giải pháp tốt nhất là **không thực hiện hoạt động xử lý** hoặc dùng dữ liệu tổng hợp/ít chi tiết hơn thay vì chỉ tăng số điều kiện ủy quyền.

## 27. KPI/KRI: đo hiệu quả phân quyền theo mục đích

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Tỷ lệ endpoint truy cập dữ liệu cá nhân có PEP được kiểm thử. | Độ bao phủ kiểm soát tại API. | Có PEP chưa chắc rule đúng. |
| Số data product không có purpose owner. | Khoảng trống quản trị mục đích. | Registry có thể không khớp data flow thật. |
| Số role chứa quyền export hoặc `read_all`. | Bề mặt quyền rộng. | Phải xem mức sử dụng và phạm vi thực tế. |
| Tỷ lệ truy vấn có kiểm tra tenant/đối tượng. | Nguy cơ truy cập chéo tenant. | Cần test đường API/service và query trực tiếp. |
| Số quyền còn tồn sau đổi phân công. | Thuộc tính quan hệ hoặc cache cũ. | Cần theo dõi token/session và hệ thống downstream. |
| Số job dùng purpose hết hiệu lực. | Nguy cơ dùng dữ liệu sau khi mục đích kết thúc. | Phải phân biệt hoạt động có căn cứ khác. |
| Số lần export ngoài scope được phát hiện. | Rủi ro bản sao không kiểm soát. | Phát hiện tăng có thể do giám sát tốt hơn. |
| Tỷ lệ quyết định PDP có đủ phiên bản/chứng cứ. | Khả năng điều tra/giải trình. | Không đồng nghĩa người dùng đã được minh bạch đầy đủ. |
| Số trường dữ liệu thừa trong API response. | Data minimization chưa được thực thi. | Không chỉ xem UI, phải kiểm tra payload. |
| Số sự cố AI retrieval chéo tenant. | Hiệu lực ACL tại retrieval. | Không chỉ dựa vào khiếu nại phát hiện. |
| Số lần restore làm sống lại quyền cũ. | Kiểm soát trạng thái quyền khi khôi phục. | Cần diễn tập phù hợp. |
| Tỷ lệ rule thay đổi được review và test. | Kỷ luật quản trị. | Số approval không thay nội dung review có chất lượng. |

Không nên tối ưu bằng cách **tăng số allow** để cải thiện hiệu năng nghiệp vụ hoặc **ghi log mọi dữ liệu** để có nhiều bằng chứng. Phải cân bằng đúng mục đích, giới hạn dữ liệu và khả năng vận hành.

## 28. Các ngộ nhận và lỗi phổ biến

| Ngộ nhận | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| “Đã đăng nhập nghĩa là được truy cập.” | Xác thực không thay ủy quyền. | Kiểm tra action/resource/purpose/context. |
| “Role teacher có thể xem mọi người học.” | Bỏ qua quan hệ lớp và tenant. | ReBAC/ABAC theo resource cụ thể. |
| “Có quyền đọc là được export.” | Export tạo bản sao mới và lan truyền. | Action và policy riêng. |
| “Purpose ID do client gửi đã đủ.” | Có thể giả mạo mục đích. | Nguồn trusted registry và workflow. |
| “Một cờ consent áp dụng mọi xử lý.” | Sai phạm vi và căn cứ khác nhau. | Đánh giá theo mục đích/điều kiện. |
| “Đã bật RLS nên tuân thủ privacy.” | RLS không giải quyết mục đích và quyền. | Kết hợp lớp pháp lý, API và downstream. |
| “Admin được đọc mọi nội dung.” | Quyền hạ tầng khác quyền xem hồ sơ. | Tách role, nhiệm vụ và dữ liệu. |
| “Frontend ẩn trường là đủ.” | Dữ liệu vẫn có trong API response. | Lọc tại PEP/data layer. |
| “Dữ liệu tổng hợp luôn không nhận diện.” | Nhóm nhỏ có thể tái nhận diện. | Đánh giá độ hạt và nguồn đối chiếu. |
| “Đã kiểm tra lúc tạo job thì khỏi kiểm tra nữa.” | Quyền hoặc mục đích có thể đổi. | Recheck khi thực thi theo rủi ro. |
| “Policy timeout thì mặc định allow.” | Lỗi hạ tầng tạo đường vượt kiểm soát. | Fail secure và đường khẩn riêng. |
| “Token có hạn là đủ.” | Cache/session có thể còn sống. | Thu hồi và xác thực lại khi cần. |
| “AI chỉ nhận context nội bộ nên an toàn.” | Có thể retrieval sai tenant hoặc dùng tiếp dữ liệu. | Policy tại retrieval và bên nhận. |
| “Log càng chi tiết càng tốt.” | Audit tự tạo bản sao dữ liệu nhạy cảm. | Lưu metadata đủ mục đích. |
| “Đã duyệt pháp lý thì mọi query đều hợp lệ.” | Điều kiện có thể hẹp hơn hành động thực tế. | Bằng chứng kiểm thử scope và dataflow. |
| “Có legal hold nên dùng dữ liệu cho mọi việc.” | Giữ chứng cứ không tạo mục đích mới. | Hạn chế cách dùng theo mục đích giữ. |
| “Mục đích mới chỉ cần một role mới.” | Có thể cần đánh giá căn cứ và tác động. | Privacy review trước dataflow mới. |
| “Một lần sửa policy là xong mãi mãi.” | Role, quan hệ, đối tác và quyền thay đổi. | Versioning và trigger đánh giá lại. |

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Xác thực thành công có đủ để một giảng viên xem tiến độ tất cả người học không?

**Gợi ý:** Không. Cần role, quan hệ phân công đúng lớp, tenant, action, mục đích và điều kiện liên quan.

**Câu 2.** RBAC hữu ích nhưng thiếu gì khi một người hỗ trợ chỉ xử lý ticket của người học A?

**Gợi ý:** Thiếu quan hệ cụ thể giữa ticket–người học–tài nguyên, thời gian, loại trường và mục đích.

**Câu 3.** `purpose_id` do client gửi có đủ làm bằng chứng mục đích hợp lệ không?

**Gợi ý:** Không. Cần registry/flow/owner và điều kiện được xác minh từ nguồn đáng tin cậy.

**Câu 4.** Tại sao một role `read_progress` không nên tự cấp quyền `export_all`?

**Gợi ý:** Export tạo bản sao ngoài phạm vi, tăng bên nhận/khả năng dùng tiếp và rủi ro khó thu hồi.

**Câu 5.** PDP trả `allow_with_restrictions`, nhưng API vẫn trả mọi cột. Lỗi nằm ở đâu?

**Gợi ý:** PEP không thực thi obligations, nên quyết định không kiểm soát dữ liệu đầu ra.

**Câu 6.** Một người có quyền ở tenant A sửa URL sang tenant B. Điều gì phải xảy ra?

**Gợi ý:** Backend kiểm tra ownership/tenant và từ chối trước khi trả dữ liệu, không dựa vào ID khó đoán.

**Câu 7.** Nếu quản lý xem dashboard tổng hợp nhóm hai người, có chắc không có dữ liệu cá nhân?

**Gợi ý:** Không. Cần kiểm tra nguy cơ suy ra danh tính từ nhóm nhỏ và nguồn đối chiếu.

**Câu 8.** Một người học rút lại sự đồng ý cho mục đích tùy chọn. Có cần xóa ngay mọi dữ liệu tài khoản không?

**Gợi ý:** Không tự kết luận; phải xét hoạt động phụ thuộc sự đồng ý, quyền và những mục đích khác có căn cứ hợp lệ.

**Câu 9.** Vì sao RLS theo tenant chưa đủ để kiểm soát marketing từ dữ liệu học?

**Gợi ý:** RLS giới hạn row/tenant nhưng không tự quyết định mục đích, bên nhận và hành động tiếp theo.

**Câu 10.** Một worker bắt đầu sau khi quyền export hết hạn nhưng job được enqueue trước. Nên kiểm tra gì?

**Gợi ý:** Trạng thái quyền và điều kiện hiện hành lúc chạy, phiên bản purpose/subject restriction và dữ liệu sẽ xuất.

**Câu 11.** Tại sao dữ liệu do AI suy luận có thể cần phân quyền riêng?

**Gợi ý:** Nhãn suy luận có thể liên quan đến cá nhân và ảnh hưởng đánh giá/quyền, dù người đó không tự cung cấp nhãn.

**Câu 12.** DPO/Legal phê duyệt phạm vi xử lý có thay test API/SDK không?

**Gợi ý:** Không. Đánh giá pháp lý và việc thực thi kỹ thuật phải có bằng chứng riêng, được kiểm chứng cùng dataflow.

**Câu 13.** Một giảng viên có quyền chấm file do học viên tải lên. Có tự được dùng ảnh người thứ ba trong file để marketing không?

**Gợi ý:** Không. Quan hệ với người gửi không tự cấp quyền cho mọi dữ liệu người khác hoặc mục đích mới.

**Câu 14.** Policy engine mất kết nối. Vì sao `allow_all` không phải lựa chọn phù hợp?

**Gợi ý:** Dễ tạo đường truy cập ngoài phạm vi; cần thiết kế khả năng chịu lỗi và đường khẩn riêng có điều kiện.

**Câu 15.** Khi một nhân viên chuyển nhóm, thay đổi role có đủ không?

**Gợi ý:** Cần cập nhật quan hệ, grant, token/session, quyền data product, vendor và đường truy cập khác khi liên quan.

**Câu 16.** Vì sao log policy decision không nên lưu nguyên nội dung bài làm?

**Gợi ý:** Có thể giải trình với metadata và tham chiếu; lưu nguyên nội dung tạo thêm bản sao nhạy cảm.

**Câu 17.** Khi nào nên xem phương án không xử lý dữ liệu thay vì bổ sung thêm rule?

**Gợi ý:** Khi dữ liệu không cần, mục đích mới chưa đủ điều kiện, tác động cao hoặc cách dùng ít dữ liệu hơn vẫn đạt mục tiêu.

## 30. Checklist phân quyền theo mục đích và ngữ cảnh

### A. Mục đích, dữ liệu và nghĩa vụ

- [ ] Đã xác định chức năng, hoạt động xử lý và `purpose_id` cụ thể.
- [ ] Đã xác định căn cứ, điều kiện pháp lý, thông báo và quyền theo hoạt động thực tế.
- [ ] Đã phân biệt dữ liệu cần cho mục đích với dữ liệu có sẵn trong cùng bảng.
- [ ] Có đánh giá dữ liệu nhạy cảm, trẻ em, nhân viên và người thứ ba khi liên quan.
- [ ] Đã liệt kê những data product và luồng dùng tiếp/nhà cung cấp phù hợp.
- [ ] Mục đích mới không tự dùng lại quyền hoặc căn cứ từ mục đích cũ.
- [ ] Có chính sách lưu giữ, xóa/hạn chế và xử lý dữ liệu suy luận.
- [ ] Có đánh giá tác động hoặc chuyên môn bổ sung khi luật/rủi ro yêu cầu.

### B. Danh tính và ngữ cảnh đáng tin cậy

- [ ] Principal được xác thực bằng nguồn phù hợp, không tin ID do client tự gửi.
- [ ] Role, quan hệ, tenant, scope, mục đích và quyền được lấy từ nguồn đáng tin cậy.
- [ ] Thông tin phân công có mốc hiệu lực và cơ chế cập nhật/thu hồi.
- [ ] Mỗi action phân biệt xem, sửa, xóa, export, gửi bên nhận và tạo hồ sơ.
- [ ] Kiểm tra theo resource/record cụ thể, không chỉ role cấp ứng dụng.
- [ ] Có ràng buộc tenant/cross-tenant tại backend và data layer.
- [ ] Có cách xử lý attribute cache cũ và trạng thái nguồn policy không sẵn sàng.
- [ ] Truy cập JIT/break-glass là cơ chế riêng có điều kiện, không bypass mặc định.
- [ ] Không sử dụng vị trí, thiết bị hoặc hành vi nhân viên để quyết định quyền nếu không cần/có điều kiện phù hợp.

### C. Thực thi tại các đường dữ liệu

- [ ] PEP áp dụng quyết định và obligations trước khi dữ liệu được trả ra.
- [ ] Giới hạn dòng/cột, trường nhạy cảm và khối lượng theo nhiệm vụ.
- [ ] Frontend ẩn trường không thay kiểm tra backend.
- [ ] BOLA/IDOR được kiểm thử với ID của người và tenant khác.
- [ ] RLS hoặc database policy có nguồn context đáng tin và cơ chế reset session.
- [ ] Stored procedure, service account, export worker và admin path cũng được rà.
- [ ] Có kiểm tra purpose và quyền tại các bước downstream quan trọng.
- [ ] Queue/retry kiểm tra quyết định hiện hành khi thực thi nếu cần.
- [ ] Cache và token không làm quyền đã thu hồi tiếp tục hiệu lực ngoài phạm vi.
- [ ] AI retrieval không đưa dữ liệu trái quyền vào prompt/model context.
- [ ] Export hoặc chia sẻ nhà cung cấp có action, policy và dữ liệu riêng.
- [ ] Không có fallback cho phép mọi dữ liệu khi PDP/PIP lỗi.

### D. Giám sát và quản trị

- [ ] Policy có owner, phiên bản, người review và mốc hiệu lực.
- [ ] Thay mục đích, role, quan hệ, dữ liệu, vendor hoặc AI kích hoạt review.
- [ ] Có unit/integration/negative tests cho chính sách và dataflow.
- [ ] Audit đủ principal, resource, action, purpose, kết quả và phiên bản phù hợp.
- [ ] Không sao chép dữ liệu nhạy cảm thừa vào audit, ticket hoặc alert.
- [ ] Có chỉ số truy cập chéo tenant, role rộng, export và grant quá hạn.
- [ ] Có quy trình xử lý sai lệch, sự cố và quyền chủ thể liên quan.
- [ ] Restore và migration không làm sống lại quyền/mục đích đã thu hồi.
- [ ] Người phát hành không tự bỏ qua điều kiện chưa được chứng minh.
- [ ] Kết quả `allow` của engine không bị gọi là “đã hợp pháp” nếu chưa có đánh giá đầy đủ.

Checklist hỗ trợ thiết kế và kiểm chứng kiểm soát, **không phải chứng nhận hệ thống tuân thủ pháp luật hoặc không còn rủi ro quyền riêng tư**.

## 31. Kết luận

**Phân quyền theo mục đích và ngữ cảnh** chuyển từ câu hỏi đơn giản **“Người này có role nào?”** sang quyết định chính xác hơn: **“Danh tính nào được thực hiện hành động nào trên dữ liệu nào, cho mục đích đã đánh giá nào, trong điều kiện và ngữ cảnh hiện tại nào?”**

RBAC giúp tổ chức quyền, ABAC/ReBAC bổ sung quan hệ và thuộc tính, còn policy theo mục đích giúp tránh việc dùng dữ liệu cá nhân ngoài bối cảnh đã xác định. Tuy nhiên, hiệu quả chỉ có khi **PEP thực thi quyết định lên dữ liệu thật**, từ API, database và export đến queue, kho phân tích, AI và nhà cung cấp — và khi quyền, mục đích, người nhận hoặc thời hạn thay đổi, hệ thống **đánh giá lại** thay vì giữ `allow` vô hạn.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, phân quyền tốt phải đồng hành với **giới hạn mục đích, tối thiểu hóa dữ liệu, cơ sở xử lý, thông báo minh bạch, quyền của chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và quản trị rủi ro**. Một quyền được cấp hợp lệ về mặt kỹ thuật chỉ là điểm khởi đầu; sử dụng dữ liệu **đúng mục đích và đúng phạm vi** mới là mục tiêu.

**Trước khi cho phép một truy vấn hoặc một luồng dữ liệu mới, hãy hỏi: “Ai đang yêu cầu, muốn làm gì với dữ liệu của ai, mục đích nào đã được đánh giá, bối cảnh và quyền nào còn hiệu lực, hệ thống sẽ chặn và kiểm chứng điều gì nếu yêu cầu vượt phạm vi?”**
