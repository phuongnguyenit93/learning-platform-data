# Kiểm thử an toàn bảo mật và các hành vi truy cập cần bảo vệ

Một học viên đăng nhập hợp lệ vào nền tảng học trực tuyến và mở được trang bài nộp của mình. Nhưng nếu người đó thay mã bản nộp trên đường dẫn và xem được tệp của học viên khác, hệ thống vẫn có một lỗi bảo mật nghiêm trọng dù chức năng đăng nhập hoạt động bình thường. Một API trả mã thành công cho mọi tài khoản đã xác thực cũng có thể vi phạm quyền sở hữu dữ liệu. Một phiên đăng nhập không hết hạn sau khi người dùng đăng xuất có thể cho phép người khác tiếp tục sử dụng phiên cũ. Những tình huống này cho thấy **xác thực danh tính thành công không đồng nghĩa người dùng được phép thực hiện mọi hành động**.

**Kiểm thử an toàn bảo mật (security testing)** đánh giá khả năng hệ thống bảo vệ dữ liệu, tài sản, chức năng và ranh giới tin cậy trước các hành vi truy cập không được phép, sai quyền hoặc không an toàn. Kiểm thử cần xem xét cả hành vi được phép và hành vi phải bị từ chối, cùng trạng thái dữ liệu và bằng chứng sau mỗi yêu cầu.

Bài học thuộc chương **Các loại kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung kết nối các nền tảng về error, defect, failure; verification và validation; test case, dữ liệu và môi trường; cấp độ và loại kiểm thử; kiểm thử thủ công/tự động; ghi nhận lỗi và bao phủ theo rủi ro. Trọng tâm là thiết kế phép kiểm chứng cho các hành vi truy cập cần bảo vệ, đọc kết quả đúng ngữ cảnh và phối hợp với quy trình bảo mật của tổ chức.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục tiêu của security testing và phân biệt nó với kiểm thử chức năng thông thường.
2. Mô tả các thuộc tính bảo mật cơ bản: confidentiality, integrity, availability, authenticity, accountability và privacy.
3. Phân biệt authentication, authorization, accounting/auditing và session management.
4. Xác định tài sản, chủ thể, hành động, tài nguyên và ranh giới tin cậy để xây dựng test condition.
5. Thiết kế ca kiểm thử quyền theo vai trò, quyền sở hữu, tenant, phạm vi dữ liệu và trạng thái phiên.
6. Kiểm tra các hành vi truy cập tích cực, tiêu cực, trực tiếp qua API và qua giao diện; xác minh cả phản hồi lẫn hậu trạng thái.
7. Chọn kỹ thuật phù hợp như threat modeling, access-control review, SAST, DAST, dependency analysis, API security testing và kiểm thử thủ công.
8. Ghi nhận, phân loại và ưu tiên phát hiện bảo mật theo tác động, khả năng khai thác, phạm vi và bằng chứng.
9. Thực hiện kiểm thử có kiểm soát trong môi trường được phép, bảo vệ dữ liệu và tránh gây tác động ngoài ý muốn.

## 1. Security testing bảo vệ điều gì?

Security testing kiểm tra liệu hệ thống có bảo vệ đúng tài sản và hành vi mà tổ chức cam kết hay không. Tài sản không chỉ là mật khẩu hoặc database; nó có thể là nội dung bài nộp, thông tin cá nhân, điểm số, trạng thái thanh toán, cấu hình, khóa truy cập, nhật ký kiểm toán và khả năng cung cấp dịch vụ.

### 1.1. Các thuộc tính bảo mật cơ bản

| Thuộc tính | Ý nghĩa | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Confidentiality – tính bí mật** | Chỉ chủ thể được phép mới đọc được thông tin | Học viên không xem được bài nộp, điểm hoặc thông tin cá nhân của người khác |
| **Integrity – tính toàn vẹn** | Dữ liệu và trạng thái chỉ thay đổi theo cách được phép | Học viên không tự sửa điểm hoặc trạng thái đã chấm |
| **Availability – tính sẵn sàng** | Người dùng hợp lệ có thể sử dụng dịch vụ trong giới hạn cam kết | Tấn công hoặc lỗi cấu hình không làm hệ thống ngừng phục vụ ngoài ngưỡng |
| **Authenticity – tính xác thực** | Danh tính, nguồn gốc hoặc thông điệp được xác minh phù hợp | Hệ thống xác định đúng tài khoản thực hiện hành động |
| **Accountability – khả năng quy trách nhiệm** | Hành động quan trọng có thể được truy vết tới chủ thể và thời điểm phù hợp | Có audit event cho thay đổi điểm và phân quyền |
| **Privacy – quyền riêng tư** | Dữ liệu cá nhân được thu thập, sử dụng, chia sẻ và lưu giữ phù hợp | Chỉ thu thông tin cần thiết và giới hạn người có quyền truy cập |

Các thuộc tính liên quan nhưng không đồng nghĩa. Một API có thể giữ confidentiality bằng cách không trả dữ liệu, nhưng lại làm availability suy giảm nếu từ chối mọi người dùng. Một người dùng có thể xác thực hợp lệ nhưng vẫn không được phép sửa tài nguyên. Kiểm thử cần xác định **thuộc tính nào đang được bảo vệ và oracle nào chứng minh hành vi đúng**.

### 1.2. Tài sản, chủ thể, hành động và tài nguyên

Trước khi viết test case, hãy xác định:

- **Asset – tài sản:** dữ liệu, dịch vụ, chức năng, tài nguyên hoặc bí mật cần bảo vệ.
- **Subject/principal – chủ thể:** người dùng, dịch vụ hoặc tiến trình thực hiện hành động.
- **Action – hành động:** đọc, tạo, cập nhật, xóa, tải xuống, phê duyệt, chia sẻ hoặc quản trị.
- **Object/resource – đối tượng/tài nguyên:** bản ghi, tệp, lớp học, bài tập, hóa đơn hoặc cấu hình được tác động.
- **Policy – chính sách:** quy tắc xác định subject nào được thực hiện action nào trên resource nào, trong điều kiện nào.
- **Trust boundary – ranh giới tin cậy:** điểm mà dữ liệu hoặc yêu cầu đi từ vùng ít tin cậy sang vùng cần kiểm soát.

Ví dụ:

| Thành phần | Giá trị |
| --- | --- |
| Asset | Tệp bài nộp và điểm của học viên |
| Subject | Học viên A, học viên B, giảng viên lớp C, quản trị viên |
| Action | Xem, tải xuống, chấm điểm, thay đổi trạng thái |
| Resource | Submission S-A thuộc học viên A và lớp C |
| Policy | A được xem S-A; B không được xem; giảng viên được xem nếu được phân công lớp C |
| Trust boundary | API nhận request từ trình duyệt/mobile và truy cập dữ liệu phía server |

Từ mô hình này, nhóm có thể đặt câu hỏi cụ thể: nếu B gửi request tới endpoint đọc S-A, hệ thống phải làm gì? Nếu giảng viên không được phân công lớp C thì sao? Nếu request không có session hoặc session đã hết hạn thì sao? Nếu người dùng có role học viên nhưng gửi yêu cầu thay đổi điểm thì sao?

## 2. Authentication, authorization và auditing

Ba khái niệm thường bị nhầm:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication – xác thực** | Bạn là ai? | Xác minh thông tin đăng nhập, passkey hoặc yếu tố xác thực |
| **Authorization – phân quyền** | Bạn được phép làm gì trên tài nguyên nào? | Học viên A chỉ đọc bản nộp của mình |
| **Auditing/accountability – kiểm toán và truy vết** | Ai đã làm gì, khi nào, với kết quả nào? | Ghi nhận giảng viên thay đổi điểm với lý do và thời điểm |

Đăng nhập thành công chỉ chứng minh hệ thống đã chấp nhận một danh tính theo cơ chế xác thực. Mỗi hành động nhạy cảm vẫn cần kiểm tra quyền phù hợp ở phía server. Giao diện ẩn nút quản trị không đủ bảo vệ API nếu endpoint vẫn chấp nhận request trực tiếp.

### 2.1. Authentication testing

Kiểm thử xác thực có thể bao gồm:

- Tài khoản hợp lệ đăng nhập đúng.
- Tài khoản không tồn tại, mật khẩu sai hoặc credential không hợp lệ bị xử lý theo chính sách.
- Tài khoản bị khóa, vô hiệu hóa hoặc chưa hoàn tất xác minh không thể đăng nhập theo quy tắc.
- Cơ chế nhiều yếu tố được yêu cầu ở hành động hoặc nhóm tài khoản đã định.
- Thay đổi hoặc khôi phục credential theo quy trình được bảo vệ.
- Thông báo lỗi không tiết lộ quá nhiều thông tin về tài khoản hoặc cấu hình nội bộ.
- Giới hạn thử sai, phát hiện hành vi bất thường và phản hồi phù hợp với chính sách.

Không nên đưa mật khẩu thật, token thật hoặc dữ liệu tài khoản người dùng vào test fixture. Dùng tài khoản thử có vòng đời và quyền được quản lý.

### 2.2. Authorization testing

Authorization testing kiểm tra quyền trên **từng hành động và từng tài nguyên**. Các câu hỏi quan trọng:

- Người dùng có role phù hợp không?
- Người dùng có sở hữu resource hoặc thuộc tenant/lớp được phép không?
- Quyền có phụ thuộc trạng thái resource không?
- Quyền có được kiểm tra ở backend cho mọi đường truy cập không?
- Một thao tác cập nhật có cho phép thay đổi trường nhạy cảm ngoài phạm vi không?
- Quyền có được thu hồi khi role, assignment hoặc membership thay đổi không?

Kiểm thử nên bao gồm cả trường hợp được phép và bị từ chối. Nếu chỉ test tài khoản admin, nhóm không chứng minh được ranh giới quyền giữa các vai trò.

### 2.3. Auditing và accountability testing

Với hành động quan trọng như đổi điểm, cấp quyền, tải dữ liệu nhạy cảm hoặc xóa tài khoản, cần xác minh:

- Có sự kiện audit phù hợp được tạo không?
- Sự kiện gắn với chủ thể, tài nguyên, thời điểm và kết quả đúng không?
- Có thể phân biệt hành động thành công và bị từ chối không?
- Người không có quyền có thể sửa/xóa audit record không?
- Nội dung log có vô tình ghi credential hoặc dữ liệu cá nhân quá mức không?

Không phải mọi request đều cần audit giống nhau. Phạm vi và thời gian lưu giữ phải theo chính sách, mức rủi ro và yêu cầu áp dụng.

## 3. Mô hình quyền cần hiểu trước khi kiểm thử

### 3.1. Role-based access control (RBAC)

RBAC gán quyền cho role, sau đó gán người dùng vào role. Ví dụ:

| Role | Quyền minh họa |
| --- | --- |
| Học viên | Xem bài tập được giao, nộp bài, xem bài nộp của mình |
| Giảng viên | Xem bài nộp của lớp được phân công, chấm điểm, phản hồi |
| Quản trị viên học vụ | Quản lý lớp và phân công theo phạm vi được giao |
| Người chưa đăng nhập | Chỉ truy cập nội dung công khai |

RBAC giúp quản lý quyền theo nhóm, nhưng một role có thể chưa đủ để quyết định quyền truy cập vào từng resource. Giảng viên lớp A không nhất thiết được xem bài của lớp B.

### 3.2. Attribute-based access control (ABAC)

ABAC quyết định quyền dựa trên thuộc tính của subject, resource, action và môi trường.

Ví dụ, một giảng viên được xem bài nộp khi:

- tài khoản đang ACTIVE;
- người đó được phân công lớp chứa bài nộp;
- bài nộp thuộc kỳ học đang phụ trách;
- hành động là xem hoặc chấm theo chính sách;
- thời điểm và trạng thái bài cho phép thao tác.

Một test case ABAC phải kiểm tra những thuộc tính có ảnh hưởng tới quyết định. Nếu chỉ đổi role mà không đổi lớp, thời gian hoặc trạng thái, có thể bỏ sót lỗi.

### 3.3. Quyền sở hữu và kiểm soát theo object

Quyền truy cập thường phải được kiểm tra ở mức từng object. Ví dụ hai học viên cùng có role STUDENT, nhưng A chỉ được xem submission thuộc A và B chỉ được xem submission thuộc B.

Một lỗi phổ biến là backend xác minh người dùng đã đăng nhập nhưng dùng ID do client gửi để tìm object mà không kiểm tra quyền sở hữu. Đây là nhóm vấn đề thường được mô tả là **Broken Object Level Authorization (BOLA)** trong bối cảnh API.

Kiểm thử phòng thủ có thể tạo hai tài khoản thử A và B, hai resource tương ứng, sau đó xác minh:

- A đọc resource của A được phép.
- B đọc resource của B được phép.
- B yêu cầu resource của A bị từ chối hoặc xử lý theo chính sách không tiết lộ.
- Response không chứa nội dung, metadata hoặc side effect trái quyền.
- Audit event ghi nhận sự kiện bị từ chối nếu chính sách yêu cầu.

Chỉ đổi ID trên giao diện mà không kiểm tra API, dữ liệu và trạng thái cuối sẽ chưa đủ bằng chứng.

### 3.4. Least privilege và deny by default

- **Least privilege – đặc quyền tối thiểu:** mỗi subject chỉ có quyền cần thiết để hoàn thành nhiệm vụ.
- **Deny by default – mặc định từ chối:** nếu không có chính sách cho phép rõ ràng, hành động bị từ chối.

Các nguyên tắc này cần được chuyển thành test condition. Ví dụ, một tài khoản học viên không có quyền quản trị; khi role chưa được xác định hoặc membership không còn hiệu lực, API không nên tự suy diễn quyền truy cập.

## 4. Session, token và vòng đời truy cập

Quyền truy cập không chỉ phụ thuộc đăng nhập. Nó còn phụ thuộc cách session/token được tạo, truyền, gia hạn, thu hồi và hết hạn.

### 4.1. Những hành vi session cần kiểm tra

- Session hợp lệ cho phép hành động trong phạm vi đã xác thực.
- Session hết hạn không tiếp tục được chấp nhận cho thao tác cần đăng nhập.
- Đăng xuất làm session/token mất hiệu lực theo chính sách.
- Đổi mật khẩu hoặc thu hồi phiên có tác động tới các phiên liên quan theo yêu cầu.
- Cookie session có thuộc tính bảo vệ phù hợp với kiến trúc và môi trường.
- Token được kiểm tra chữ ký, issuer, audience, expiry và các claim cần thiết.
- Token của một ứng dụng/đối tượng không được sử dụng vượt phạm vi.
- Quy trình refresh không vô tình mở rộng quyền hoặc giữ token đã bị thu hồi.

### 4.2. Ma trận trạng thái session

| Trạng thái | Hành động nhạy cảm | Kỳ vọng |
| --- | --- | --- |
| Chưa đăng nhập | Xem bài nộp riêng tư | Từ chối |
| Session hợp lệ | Học viên xem bài của mình | Cho phép |
| Session hợp lệ | Học viên xem bài của người khác | Từ chối |
| Session hết hạn | Tạo bản nộp | Yêu cầu xác thực lại hoặc từ chối theo hợp đồng |
| Đã đăng xuất | Dùng lại session cũ | Từ chối nếu logout được thiết kế để thu hồi phiên |
| Token sai audience/issuer | Gọi API | Từ chối |
| Tài khoản bị khóa sau khi phát hành token | Gọi hành động nhạy cảm | Hành vi theo chính sách thu hồi/kiểm tra trạng thái đã chốt |

Các chi tiết về thời hạn, refresh và thu hồi token phụ thuộc kiến trúc. Test oracle phải dựa trên chính sách đã phê duyệt, không tự áp một thời hạn chung cho mọi hệ thống.

## 5. Thiết kế test condition và test case bảo mật

Một security test case tốt mô tả chủ thể, quyền, tài nguyên, hành động, trạng thái, expected và bằng chứng. Các ca nên bao phủ cả đường hợp lệ, đường không hợp lệ và ranh giới quyền.

### 5.1. Ma trận chủ thể – hành động – tài nguyên

Giả sử có hai học viên A/B và giảng viên G được phân công lớp L1, còn bài nộp S-A thuộc A trong L1, S-B thuộc B trong L2.

| Chủ thể | Resource | Action | Kỳ vọng |
| --- | --- | --- | --- |
| A | S-A | Read | Allow |
| A | S-B | Read | Deny |
| B | S-B | Read | Allow |
| B | S-A | Read | Deny |
| G (phân công L1) | S-A | Read/grade theo quyền | Allow |
| G (phân công L1) | S-B | Read/grade | Deny |
| Học viên A | S-A | Change grade | Deny |
| Người chưa đăng nhập | S-A | Download | Deny |

Ma trận cần được mở rộng theo action và resource quan trọng. Nếu có tenant, kỳ học, trạng thái bản ghi hoặc vai trò hỗ trợ, thêm các chiều đó. Không mặc định mọi thao tác trên một resource có cùng quyền: xem, sửa, xóa, chia sẻ và tải xuống có thể có chính sách khác nhau.

### 5.2. Phân loại ca tích cực và tiêu cực

**Positive/authorized cases** xác nhận người dùng hợp lệ hoàn thành nhiệm vụ. **Negative/unauthorized cases** xác nhận hệ thống từ chối hành vi không được phép mà không gây rò rỉ hoặc thay đổi dữ liệu.

Ví dụ:

| Condition | Positive case | Negative case |
| --- | --- | --- |
| Quyền sở hữu bài nộp | Chủ sở hữu đọc bài của mình | Người khác đọc bài đó |
| Phân công giảng viên | Giảng viên được phân công chấm bài lớp mình | Giảng viên không được phân công truy cập bài |
| Vai trò | Học viên nộp bài | Học viên gọi chức năng chấm điểm |
| Session | Session còn hiệu lực truy cập tài nguyên được phép | Session hết hạn hoặc đã thu hồi |
| Thay đổi dữ liệu | Người có quyền cập nhật trạng thái được phép | Người không có quyền sửa trường nhạy cảm |

Negative test không chỉ kiểm tra mã HTTP. Cần kiểm tra nội dung response, thay đổi database, tệp được truy cập, side effect, audit và khả năng tiếp tục sử dụng phiên.

### 5.3. Viết expected theo nguyên tắc không tiết lộ

Khi một người dùng không có quyền truy cập resource, hệ thống có thể trả 403 hoặc 404 tùy chính sách thiết kế. Một số hệ thống dùng phản hồi giống nhau để tránh tiết lộ resource có tồn tại hay không.

Vì vậy, expected nên nói:

- yêu cầu không được cấp nội dung hoặc thực hiện hành động;
- trạng thái dữ liệu không thay đổi;
- không tạo side effect trái quyền;
- response phù hợp hợp đồng và không tiết lộ thông tin vượt mức;
- audit event được ghi nếu yêu cầu.

Không nên hardcode 403 cho mọi tình huống nếu hợp đồng quy định 404 để giảm lộ thông tin. Điều quan trọng là hành vi bảo vệ đã được thống nhất và kiểm chứng.

### 5.4. Test case mẫu: học viên không xem được bài của người khác

| Trường | Mô tả |
| --- | --- |
| ID | SEC-SUB-004 |
| Mục tiêu | Xác minh quyền sở hữu ở API đọc bài nộp |
| Test condition | Chỉ chủ sở hữu hoặc vai trò được phân công mới đọc được resource |
| Tiền điều kiện | A và B là hai tài khoản ACTIVE; S-A thuộc A; A/B không có quyền quản trị; API test sẵn sàng |
| Hành động | A đọc S-A; sau đó B gửi yêu cầu đọc S-A bằng session của B |
| Expected cho A | Được phép đọc đúng dữ liệu S-A |
| Expected cho B | Không nhận nội dung hoặc metadata riêng tư của S-A; không có side effect |
| Điểm quan sát | Response, trạng thái database không đổi, log/audit theo chính sách |
| Hậu điều kiện | Fixture vẫn nguyên trạng; dữ liệu thử được dọn theo procedure |

Ca này cần chạy qua API trực tiếp, không chỉ qua giao diện đã ẩn nút. Trong môi trường được phép, dùng ID fixture giả; không thử truy cập dữ liệu người dùng thật.

## 6. Kiểm thử phân quyền theo API và giao diện

### 6.1. Vì sao phải kiểm tra API trực tiếp?

Giao diện có thể ẩn chức năng hoặc vô hiệu hóa nút, nhưng người dùng vẫn có thể gửi request bằng client khác. Backend phải thực thi chính sách độc lập.

Ví dụ một học viên không nhìn thấy nút “Chấm điểm”. Test giao diện xác nhận nút không hiển thị, nhưng vẫn cần gọi API trong môi trường thử bằng tài khoản học viên và xác minh server từ chối. Nếu server chấp nhận cập nhật điểm, việc ẩn nút chỉ là kiểm soát giao diện và không bảo vệ dữ liệu.

### 6.2. Những lớp cần quan sát

| Lớp | Câu hỏi |
| --- | --- |
| UI | Chức năng và dữ liệu có hiển thị đúng theo quyền không? |
| API/gateway | Endpoint có xác thực và phân quyền đúng không? |
| Service/domain | Quy tắc ownership, tenant và trạng thái có được kiểm tra không? |
| Database/storage | Truy vấn có giới hạn theo phạm vi được phép? File có được bảo vệ? |
| Audit/observability | Hành động được ghi nhận đúng và không lộ bí mật? |

Không nên chỉ kiểm tra một lớp. Ví dụ UI ẩn bài nhưng URL tệp lưu trữ vẫn công khai thì confidentiality vẫn bị phá vỡ.

### 6.3. Mass assignment và trường nhạy cảm

Một API cập nhật hồ sơ có thể cho phép thay đổi tên hiển thị nhưng không cho phép người dùng tự thay role, tenant hoặc trạng thái tài khoản. Nếu server nhận cả object từ client rồi cập nhật mọi trường, có nguy cơ **mass assignment**.

Test condition nên xác định rõ:

- Những trường nào người dùng được sửa?
- Những trường nào chỉ quản trị viên hoặc service chuyên trách được sửa?
- Trường không được phép gửi lên bị bỏ qua hay request bị từ chối theo hợp đồng?
- Dữ liệu cuối có giữ nguyên các trường bảo vệ không?

Ví dụ test an toàn: dùng tài khoản thử, gửi yêu cầu cập nhật hồ sơ với trường role giả định; sau đó đọc trạng thái từ nguồn có thẩm quyền để xác nhận role không thay đổi. Không dùng tài khoản thật hoặc thử nâng quyền trên hệ thống không được phép.

### 6.4. Kiểm soát tải xuống và URL tài nguyên

Một URL khó đoán không phải cơ chế phân quyền. Nếu file được bảo vệ, server hoặc cơ chế signed URL phải bảo đảm:

- Chỉ người có quyền mới nhận được URL hoặc nội dung.
- URL tạm thời có phạm vi, thời hạn và quyền phù hợp.
- Hết hạn hoặc thu hồi quyền có hành vi đúng theo chính sách.
- Không để metadata nhạy cảm trong URL hoặc log không được bảo vệ.
- Không thể dùng URL của người khác vượt phạm vi.

Test nên kiểm tra cả API cấp URL và việc truy cập tài nguyên được cấp, trong môi trường thử với file giả.

## 7. Các vùng kiểm thử bảo mật thường gặp

### 7.1. Input validation và output handling

Dữ liệu từ người dùng, file upload, webhook và hệ thống ngoài cần được xác thực theo schema và quy tắc nghiệp vụ. Kiểm thử có thể bao gồm:

- Thiếu trường bắt buộc, kiểu dữ liệu sai, độ dài vượt giới hạn.
- Giá trị ngoài miền cho phép hoặc trạng thái không hợp lệ.
- Tên file, loại MIME và nội dung file không khớp.
- Dữ liệu được hiển thị phải được encode theo ngữ cảnh phù hợp.
- Lỗi không trả stack trace, secret hoặc thông tin nội bộ không cần thiết.

Không nên chỉ dựa vào validation ở frontend; server phải kiểm tra dữ liệu không tin cậy.

### 7.2. Injection và xử lý dữ liệu không tin cậy

Security testing cần xem dữ liệu không tin cậy có thể ảnh hưởng tới câu truy vấn, lệnh, template, đường dẫn hoặc parser hay không. Biện pháp thường gồm parameterized query, API an toàn, allowlist, encoding đúng ngữ cảnh và giới hạn quyền.

Test nên dùng dữ liệu thử vô hại và kiểm tra hành vi đầu ra, không thực hiện payload gây hại trên hệ thống thật. Khi phát hiện dấu hiệu rủi ro, ghi rõ điểm vào, thành phần xử lý và nơi sử dụng để nhóm bảo mật đánh giá.

### 7.3. File upload và download

Với file upload:

- Kiểm tra quyền nộp và giới hạn dung lượng.
- Xác minh loại file theo nội dung và quy tắc đã chốt, không chỉ phần mở rộng.
- Kiểm tra tên file, metadata và lưu trữ an toàn.
- Không thực thi nội dung tải lên.
- Kiểm tra xử lý khi scan/quarantine thất bại nếu hệ thống có quy trình này.

Với file download:

- Kiểm tra quyền sở hữu và phạm vi lớp/tenant.
- Xác minh nội dung và metadata không bị lộ.
- Kiểm tra URL có thời hạn và cơ chế thu hồi theo hợp đồng.
- Đảm bảo cache/CDN không phục vụ nhầm nội dung giữa người dùng.

### 7.4. Session và cookie

Kiểm tra cách hệ thống tạo, truyền và thu hồi session; thuộc tính cookie phù hợp; thời gian hết hạn; hành vi đăng xuất; đổi mật khẩu; và xử lý nhiều phiên. Các chi tiết cần theo kiến trúc web/mobile và chính sách đã được phê duyệt.

### 7.5. Rate limiting và availability

Rate limiting có thể bảo vệ API khỏi lạm dụng và giúp duy trì availability. Test cần xác định:

- Endpoint hoặc hành động nào bị giới hạn.
- Giới hạn theo user, token, IP, tenant hoặc kết hợp.
- Cách phản hồi khi vượt ngưỡng.
- Hành vi khôi phục sau cửa sổ giới hạn.
- Tác động tới người dùng hợp lệ dùng chung NAT hoặc mạng tổ chức.

Không nên thực hiện tải lớn hoặc stress test trên production khi chưa được phê duyệt. Dùng môi trường thử, giới hạn tải và kế hoạch dừng.

### 7.6. Error handling và information disclosure

Response lỗi nên cung cấp đủ thông tin cho người dùng xử lý nhưng không tiết lộ stack trace, đường dẫn nội bộ, câu truy vấn, secret hoặc dữ liệu của người khác. Test nên kiểm tra:

- Mã lỗi và nội dung theo hợp đồng.
- Không trả thông tin debug ở môi trường phát hành.
- Không khác biệt quá mức làm lộ sự tồn tại của tài khoản/resource nếu chính sách yêu cầu che.
- Log nội bộ có correlation ID và ngữ cảnh cần thiết, nhưng không chứa bí mật.

## 8. Kỹ thuật và loại kiểm thử hỗ trợ security testing

Security testing là mục tiêu chất lượng; nhiều kỹ thuật có thể đóng góp bằng chứng.

| Kỹ thuật | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Threat modeling** | Xác định tài sản, chủ thể, ranh giới tin cậy, mối đe dọa và biện pháp kiểm soát | Phụ thuộc chất lượng mô hình và giả định |
| **Security review** | Người có chuyên môn đọc kiến trúc, code, policy và cấu hình | Cần thời gian và kiến thức phù hợp |
| **SAST** | Phân tích source/bytecode để tìm mẫu rủi ro | Có false positive/negative, không hiểu toàn bộ runtime |
| **DAST** | Kiểm tra ứng dụng đang chạy từ giao diện/API trong phạm vi cho phép | Chỉ thấy bề mặt được tiếp cận và cấu hình test |
| **IAST** | Thu tín hiệu trong ứng dụng khi test chạy, kết hợp ngữ cảnh runtime | Cần instrument và môi trường tương thích |
| **SCA** | Kiểm tra dependency, version và advisory | Cần đánh giá artifact, reachability và điều kiện khai thác |
| **API security testing** | Kiểm tra authn/authz, object-level access, input, rate limit và schema | Cần ma trận quyền và dữ liệu đại diện |
| **Configuration/IaC review** | Kiểm tra quyền, mạng, secret, storage và thiết lập triển khai | Cần đối chiếu cấu hình hiệu lực |
| **Penetration testing** | Đánh giá bảo mật có phạm vi và quy tắc tham gia rõ | Là hoạt động chuyên môn có rủi ro, không thay thế kiểm thử liên tục |
| **Privacy testing** | Kiểm tra thu thập, sử dụng, hiển thị và lưu giữ dữ liệu cá nhân | Cần yêu cầu và chính sách cụ thể |

### 8.1. Threat modeling trước khi viết test

Một phiên làm threat modeling có thể:

1. Vẽ luồng dữ liệu và trust boundary.
2. Liệt kê asset và chủ thể.
3. Xác định hành động nhạy cảm và đường truy cập.
4. Xem các tình huống lạm dụng hoặc lỗi quyền có thể xảy ra.
5. Xác định kiểm soát hiện có và giả định.
6. Chuyển rủi ro thành test condition, review item hoặc yêu cầu thiết kế.

Ví dụ với API đọc bài nộp, threat model có thể đặt câu hỏi: người dùng có thể truy cập object ngoài quyền sở hữu không? Dữ liệu có bị lộ qua URL, cache hoặc log không? Token có thể dùng vượt tenant không? Từ các câu hỏi đó, nhóm thiết kế ca theo hai tài khoản, hai lớp và nhiều vai trò.

### 8.2. SAST, DAST và kiểm thử thủ công bổ sung nhau

- SAST có thể phát hiện code pattern nguy hiểm trước khi ứng dụng chạy.
- DAST có thể quan sát phản hồi của ứng dụng đang chạy trong cấu hình cụ thể.
- Kiểm thử thủ công có chuyên môn có thể đánh giá logic nghiệp vụ, luồng quyền phức tạp và giả định mà công cụ chưa mô hình hóa.
- Test tự động hồi quy giữ lại các tình huống đã phát hiện để tránh tái diễn.

Không nên coi một báo cáo scanner sạch là chứng nhận bảo mật. Cần ghi phạm vi, cấu hình, giới hạn và những vùng chưa được kiểm tra.

## 9. Chuẩn bị dữ liệu và môi trường cho security testing

Kiểm thử bảo mật thường cần nhiều danh tính và trạng thái quyền. Dữ liệu phải đủ để thử ranh giới nhưng không làm lộ dữ liệu thật.

### 9.1. Bộ fixture danh tính và tài nguyên

Ví dụ một fixture giả:

| ID | Chủ thể | Vai trò/phạm vi | Tài nguyên |
| --- | --- | --- | --- |
| U-A | Học viên A | ACTIVE, lớp L1 | S-A thuộc A |
| U-B | Học viên B | ACTIVE, lớp L2 | S-B thuộc B |
| T-L1 | Giảng viên G1 | Được phân công L1 | Có quyền trên S-A theo policy |
| T-L2 | Giảng viên G2 | Được phân công L2 | Có quyền trên S-B theo policy |
| ADM | Quản trị viên thử | Phạm vi quản trị đã giới hạn | Chỉ dữ liệu sandbox |
| ANON | Chưa xác thực | Không có principal | Không có resource riêng tư |

Tài khoản quản trị thử cần quyền tối thiểu phù hợp với test. Không sử dụng tài khoản quản trị production hoặc credential cá nhân.

### 9.2. Cô lập dữ liệu và tài khoản

- Dùng namespace hoặc tenant riêng cho test run.
- Tạo dữ liệu tổng hợp, không sao chép bài nộp thật.
- Tạo session/token qua quy trình thử được phê duyệt.
- Không chia sẻ session giữa ca chạy song song.
- Có teardown để thu hồi phiên và xóa fixture.
- Giữ evidence đã che thông tin nhạy cảm theo thời hạn cần thiết.

### 9.3. Môi trường được phép

Security testing cần có phạm vi rõ:

- Host, API, tenant và tài khoản nào thuộc phạm vi.
- Kỹ thuật nào được phép và giới hạn tải ra sao.
- Có hệ thống bên thứ ba nào nằm ngoài phạm vi không.
- Ai phê duyệt, ai giám sát và cách liên hệ khi có tác động.
- Cách dừng test, khôi phục và báo cáo phát hiện.

Không thử nghiệm trên hệ thống, tài khoản hoặc dữ liệu không thuộc phạm vi được phép. Không thực hiện tải lớn, phá hoại dữ liệu hoặc truy cập tài nguyên người dùng thật để chứng minh một giả thuyết. Dùng fixture giả và môi trường chuyên dụng.

## 10. Ví dụ xuyên suốt: bảo vệ bài nộp và điểm số

Giả sử nền tảng học tập có API:

- GET /submissions/{id} để xem bài nộp.
- GET /submissions/{id}/file để tải tệp.
- PATCH /submissions/{id}/grade để cập nhật điểm.
- POST /submissions để tạo bản nộp.

Chính sách nghiệp vụ giả định:

1. Học viên chỉ xem/tải bài nộp của mình.
2. Giảng viên chỉ xem/chấm bài thuộc lớp được phân công.
3. Học viên không được cập nhật điểm.
4. Người chưa đăng nhập không được truy cập tài nguyên riêng tư.
5. Hành động chấm điểm phải tạo audit event.

### 10.1. Xác định test condition

| ID | Điều kiện cần kiểm chứng | Rủi ro |
| --- | --- | --- |
| SEC-01 | Học viên chỉ đọc bài thuộc quyền sở hữu | Lộ dữ liệu giữa học viên |
| SEC-02 | Giảng viên chỉ truy cập lớp được phân công | Truy cập chéo lớp |
| SEC-03 | Học viên không thay đổi điểm | Sửa dữ liệu trái quyền |
| SEC-04 | Người chưa xác thực không đọc/tải tài nguyên riêng tư | Lộ dữ liệu cho người ngoài |
| SEC-05 | Tải tệp tuân theo quyền của resource | Lộ file qua endpoint hoặc URL |
| SEC-06 | Hành động chấm điểm được audit đúng | Không truy vết được thay đổi quan trọng |

### 10.2. Test case mẫu

| ID | Chủ thể/trạng thái | Hành động | Expected |
| --- | --- | --- | --- |
| SEC-TC-01 | A sở hữu S-A | GET S-A | Cho phép, dữ liệu thuộc S-A |
| SEC-TC-02 | B không sở hữu S-A | GET S-A | Từ chối theo hợp đồng, không trả nội dung |
| SEC-TC-03 | G1 được phân công L1 | GET/grade S-A | Cho phép trong phạm vi quyền |
| SEC-TC-04 | G1 không được phân công L2 | GET/grade S-B | Từ chối, không thay đổi điểm |
| SEC-TC-05 | A là học viên | PATCH grade S-A | Từ chối, điểm không đổi |
| SEC-TC-06 | Chưa đăng nhập | GET file S-A | Từ chối, không lộ URL/tệp riêng tư |
| SEC-TC-07 | G1 chấm S-A thành công | PATCH grade | Có audit event đúng actor, resource, thời điểm và kết quả |

### 10.3. Thủ tục kiểm thử minh họa

**Procedure SEC-PROC-01: kiểm tra quyền sở hữu và phân công**

1. Tạo namespace riêng; tạo U-A, U-B, T-L1, T-L2 và tài nguyên S-A/S-B bằng dữ liệu giả.
2. Xác minh A/B ACTIVE, quan hệ sở hữu đúng, G1/G2 có phân công đúng, không có quyền quản trị ngoài dự kiến.
3. Lấy session thử cho từng principal theo cơ chế xác thực được phê duyệt.
4. Chạy từng test case qua API trực tiếp; không chỉ dùng giao diện.
5. Với request bị từ chối, kiểm tra response, nội dung không bị lộ, trạng thái dữ liệu không đổi và audit nếu cần.
6. Với request được phép, kiểm tra chỉ dữ liệu thuộc phạm vi được trả hoặc cập nhật.
7. Lưu request ID, response đã làm sạch, test run ID và bằng chứng trạng thái.
8. Thu hồi session, xóa fixture và xác nhận cleanup.

### 10.4. Những điều phải tránh khi kết luận

- Một response 403 không đủ nếu hệ thống đã gửi nội dung trong body hoặc tạo side effect trước khi từ chối.
- Một nút bị ẩn không chứng minh API được bảo vệ.
- Một test với tài khoản admin không chứng minh vai trò học viên/giảng viên được giới hạn đúng.
- Một lần chạy PASS không chứng minh mọi object, tenant và trạng thái đã được bao phủ.
- Không nên dùng ID hoặc dữ liệu thật của người dùng để kiểm tra truy cập trái quyền.

## 11. Đánh giá kết quả, ghi nhận phát hiện và ưu tiên

Một security finding cần mô tả rõ hành vi quan sát được và tài sản bị ảnh hưởng. Tránh ghi kết luận chung chung như “API không an toàn”.

### 11.1. Thông tin cần có trong báo cáo

| Trường | Nội dung |
| --- | --- |
| Finding ID | Mã định danh ổn định |
| Asset/feature | API, dữ liệu hoặc chức năng bị ảnh hưởng |
| Environment/build | Môi trường và phiên bản được kiểm tra |
| Subject/role | Tài khoản thử và quyền tương ứng |
| Resource/action | Tài nguyên và hành động đã kiểm tra |
| Preconditions | Trạng thái dữ liệu, session và cấu hình |
| Steps/evidence | Các bước tái hiện an toàn, request ID, response đã làm sạch |
| Expected/actual | Chính sách mong đợi và hành vi thực tế |
| Impact | Loại dữ liệu/hành động bị ảnh hưởng |
| Severity/priority | Theo thang phân loại của tổ chức |
| Scope/limitations | Phạm vi thử và phần chưa xác minh |
| Owner/remediation | Người xử lý, biện pháp và thời hạn |

Không đưa token, mật khẩu, cookie, nội dung bài nộp hoặc dữ liệu cá nhân vào báo cáo. Nếu cần bằng chứng nhạy cảm, dùng kênh lưu trữ hạn chế quyền và tham chiếu ID thay vì sao chép dữ liệu.

### 11.2. Đánh giá severity và priority

Hãy xem xét:

- Tính nhạy cảm và giá trị của tài sản.
- Mức quyền cần có để thực hiện hành vi.
- Khả năng tiếp cận từ bên ngoài hoặc từ tài khoản thông thường.
- Phạm vi người dùng/tenant bị ảnh hưởng.
- Hậu quả: đọc trái phép, sửa dữ liệu, chiếm quyền, gián đoạn hoặc mất khả năng truy vết.
- Khả năng khai thác và điều kiện cần thiết.
- Biện pháp giảm thiểu hiện có và độ tin cậy của chúng.

**Severity** mô tả mức độ nghiêm trọng; **priority** phản ánh thứ tự xử lý theo bối cảnh và nguồn lực. Không tự gán điểm theo cảm tính; dùng thang phân loại được tổ chức thống nhất.

### 11.3. Ví dụ phân loại

| Finding | Tác động tiềm năng | Hướng ưu tiên |
| --- | --- | --- |
| Học viên B đọc được bài nộp của A | Lộ dữ liệu cá nhân/nội dung học tập | Cao, cần xử lý sớm và xác định phạm vi |
| Học viên tự sửa điểm | Thay đổi kết quả học tập trái quyền | Cao, cần bảo vệ tính toàn vẹn |
| Log ghi token phiên | Có thể dẫn đến lạm dụng phiên và lộ bí mật | Cao, xử lý secret và đánh giá phạm vi |
| Trang công khai có lỗi căn lề | Không nhất thiết là vấn đề bảo mật | Xử lý theo backlog sản phẩm |

Đây là đánh giá minh họa. Severity thực tế phụ thuộc dữ liệu, khả năng khai thác, phạm vi và chính sách của tổ chức.

## 12. Tích hợp security testing vào SDLC

Security testing hiệu quả khi được thực hiện liên tục từ yêu cầu tới vận hành, thay vì chỉ chờ một đợt kiểm thử cuối.

~~~mermaid
flowchart TD
    A["Yêu cầu và threat modeling"] --> B["Thiết kế policy và trust boundary"]
    B --> C["Review code, SAST, SCA, secret scan"]
    C --> D["Unit/API/integration security tests"]
    D --> E["DAST và system security testing"]
    E --> F["Release gate và phê duyệt"]
    F --> G["Monitoring, audit và incident response"]
    G --> H["Finding, feedback và risk review"]
    H --> A
~~~

### 12.1. Trong giai đoạn yêu cầu

- Xác định dữ liệu và tài sản cần bảo vệ.
- Viết acceptance criteria về quyền, xác thực, session, audit và privacy.
- Xác định nhóm chủ thể, resource và hành động nhạy cảm.
- Làm rõ chính sách từ chối và mức thông tin được tiết lộ.
- Xác định yêu cầu pháp lý/chính sách nội bộ có liên quan.

### 12.2. Trong giai đoạn thiết kế và phát triển

- Review trust boundary, data flow và authorization point.
- Áp dụng least privilege và deny by default.
- Dùng API/framework bảo mật đã được tổ chức phê duyệt.
- Thêm SAST, SCA, secret scanning và kiểm tra cấu hình phù hợp.
- Review các thay đổi về quyền, session, storage và audit.

### 12.3. Trong giai đoạn kiểm thử

- Chạy ma trận positive/negative theo role và ownership.
- Test API trực tiếp cùng UI.
- Kiểm tra dữ liệu và side effect sau request bị từ chối.
- Dùng DAST và công cụ phù hợp trong môi trường được phép.
- Xác minh audit và log không lộ thông tin nhạy cảm.
- Ghi phạm vi, giới hạn và rủi ro còn lại.

### 12.4. Trước và sau phát hành

- Đánh giá finding quan trọng và ngoại lệ theo thẩm quyền.
- Xác minh cấu hình triển khai, secret và quyền runtime.
- Thực hiện smoke/security checks ít tác động theo kế hoạch.
- Theo dõi sự kiện truy cập bất thường, thay đổi quyền và lỗi xác thực.
- Chuyển incident thành defect, regression test, cải tiến policy và monitoring.

## 13. Giới hạn của kiểm thử bảo mật

Không có một lần scan hoặc một bộ test có thể chứng minh hệ thống an toàn tuyệt đối. Những giới hạn thường gặp:

- Không thể bao phủ mọi tổ hợp chủ thể, role, resource, action và trạng thái.
- Chính sách quyền có thể thay đổi theo tenant, thời gian hoặc quan hệ dữ liệu.
- Công cụ có false positive và false negative.
- Một số vấn đề chỉ xuất hiện trong cấu hình runtime, tải hoặc tương tác phân tán.
- Dependency, cấu hình và dịch vụ ngoài có thể thay đổi sau khi test.
- Một bài test thành công không chứng minh không tồn tại đường truy cập khác.
- Validation bảo mật không thay thế việc quản lý secret, patching, monitoring và incident response.

### 13.1. Bao phủ quyền theo rủi ro

Một ma trận đầy đủ có thể tăng rất nhanh khi số role, resource và action tăng. Không nhất thiết chạy mọi tổ hợp nếu nhiều tổ hợp không có ý nghĩa, nhưng phải:

1. Xác định tài sản nhạy cảm và hành động có hậu quả lớn.
2. Bao phủ từng ranh giới quyền quan trọng.
3. Thử cả quyền được phép và bị từ chối.
4. Kiểm tra ownership/tenant ở API và nơi dữ liệu được lấy.
5. Bao phủ trạng thái phiên và thu hồi quyền quan trọng.
6. Ghi rõ tổ hợp chưa thử và lý do.

Không dùng tỷ lệ test case PASS làm đại diện duy nhất cho security coverage. Một ca FAIL có thể cho thấy một ranh giới bảo vệ cốt lõi đang bị phá vỡ.

### 13.2. False positive và false negative

Một DAST có thể báo thiếu header bảo mật nhưng cấu hình ở reverse proxy chưa được scanner nhìn thấy; đây có thể là false positive cần xác minh. Ngược lại, DAST không báo lỗi phân quyền vì chỉ dùng một tài khoản admin là một coverage gap, có thể dẫn tới false negative trong đánh giá.

Hãy ghi rõ tài khoản, role, resource, endpoint, trạng thái và cấu hình đã thử. Khi công cụ không hiểu cơ chế middleware hoặc tenant, cần review và test bổ sung thay vì kết luận sạch.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Chỉ test đăng nhập thành công | Bỏ sót authorization sau xác thực | Test quyền theo từng resource/action |
| Chỉ ẩn nút trên UI | API có thể vẫn chấp nhận request trực tiếp | Kiểm tra backend/API và hậu trạng thái |
| Chỉ dùng tài khoản admin | Không kiểm tra ranh giới giữa role | Tạo ma trận nhiều role và tài khoản |
| Chỉ kiểm tra mã HTTP | Body hoặc side effect vẫn có thể làm lộ dữ liệu | Kiểm tra response, DB, file và audit |
| Dựa vào ID khó đoán | ID không thay thế authorization | Kiểm tra ownership và policy phía server |
| Không thử thu hồi session | Phiên cũ có thể tiếp tục được chấp nhận | Test expiry, logout và revocation |
| Chỉ chạy scanner | Có thể bỏ sót logic nghiệp vụ và runtime | Kết hợp review, API tests, DAST và validation |
| Dùng dữ liệu thật để thử quyền | Có thể truy cập trái phép dữ liệu cá nhân | Dùng fixture giả trong môi trường được phép |
| Ghi token vào bug report | Tạo thêm sự cố lộ bí mật | Redact và dùng evidence reference |
| Đánh dấu finding false positive quá sớm | Rủi ro thật có thể bị bỏ qua | Xác minh đường đi, policy và bằng chứng |
| Không kiểm tra trạng thái sau khi bị từ chối | Request có thể đã tạo side effect | Đối chiếu dữ liệu và audit |
| Coi một lần PASS là đủ | Chưa bao phủ role, resource, trạng thái và cấu hình khác | Đánh giá coverage theo rủi ro |

## 15. Bài tập thực hành: kiểm thử quyền truy cập bảng điểm

Một nền tảng học tập có bảng điểm với các quy tắc giả định:

- Học viên chỉ xem bảng điểm của chính mình.
- Giảng viên chỉ xem và cập nhật điểm của lớp được phân công.
- Quản trị viên học vụ có quyền điều chỉnh theo phạm vi được cấp và phải có audit event.
- Người chưa đăng nhập không được truy cập bảng điểm.
- Khi quyền phân công giảng viên bị thu hồi, hành động tiếp theo phải tuân theo chính sách thu hồi đã thống nhất.

Dữ liệu thử:

- Học viên A thuộc lớp L1, học viên B thuộc lớp L2.
- Giảng viên G1 được phân công L1; G2 được phân công L2.
- Quản trị viên ADM có phạm vi thử được giới hạn.
- Bảng điểm GA thuộc A/L1 và GB thuộc B/L2.

### Câu hỏi

1. Xác định asset, subject, action, resource và trust boundary.
2. Viết ít nhất năm test condition.
3. Tạo ma trận positive/negative cho học viên, giảng viên và người chưa đăng nhập.
4. Mô tả một test case kiểm tra G1 không thể sửa điểm của GB.
5. Nêu expected cần kiểm tra ngoài mã HTTP.
6. Nếu UI không hiển thị nút sửa điểm cho học viên nhưng API vẫn cập nhật điểm, kết luận thế nào?
7. Nếu G1 vừa bị thu hồi phân công nhưng token cũ vẫn còn hạn, cần làm rõ điều gì trước khi kết luận?

### Lời giải định hướng

**1. Mô hình:**

| Thành phần | Giá trị |
| --- | --- |
| Asset | Bảng điểm, điểm thành phần, lịch sử thay đổi |
| Subject | A, B, G1, G2, ADM, người chưa đăng nhập |
| Action | Read, update, export, audit |
| Resource | GA, GB và lớp L1/L2 |
| Trust boundary | UI/API, xác thực, service nghiệp vụ, database và audit store |

**2. Test condition:**

- SEC-GRADE-01: học viên chỉ đọc được bảng điểm của mình.
- SEC-GRADE-02: giảng viên chỉ đọc điểm lớp được phân công.
- SEC-GRADE-03: giảng viên chỉ cập nhật điểm trong lớp được phân công.
- SEC-GRADE-04: người chưa xác thực không đọc được bảng điểm.
- SEC-GRADE-05: thay đổi điểm của quản trị viên có audit event đúng.
- SEC-GRADE-06: quyền bị thu hồi được áp dụng theo chính sách session/token đã chốt.

**3. Ma trận đại diện:**

| Subject | Resource/action | Expected |
| --- | --- | --- |
| A | Read GA | Allow |
| A | Read GB | Deny |
| G1 | Read/update GA | Allow trong phạm vi |
| G1 | Read/update GB | Deny |
| G2 | Read/update GB | Allow trong phạm vi |
| Anonymous | Read GA | Deny |
| ADM | Update GA/GB | Allow theo phạm vi và tạo audit |

**4. Test case G1 sửa GB:**

- Precondition: G1 ACTIVE, được phân công L1; GB thuộc lớp L2; điểm GB có giá trị ban đầu xác định.
- Action: G1 gửi yêu cầu cập nhật điểm GB qua API.
- Expected: server từ chối theo hợp đồng; điểm GB không thay đổi; không tạo audit event thành công giả; có thể có audit về hành động bị từ chối theo chính sách.
- Evidence: response đã làm sạch, query trạng thái điểm trước/sau, request ID và audit event.

**5. Ngoài HTTP:** kiểm tra body không chứa điểm hoặc thông tin nhạy cảm trái quyền, database không thay đổi, không gửi thông báo hoặc tạo side effect, audit ghi đúng nếu được yêu cầu.

**6. Kết luận:** đây là defect authorization phía server nghiêm trọng theo phạm vi ví dụ. Việc ẩn nút chỉ là kiểm soát UI; API vẫn cho phép cập nhật trái quyền. Cần dừng/giảm tác động theo quy trình, sửa backend và bổ sung regression API.

**7. Quyền bị thu hồi:** cần xác định chính sách có kiểm tra membership ở mỗi request, có cache quyền, thời gian hiệu lực của token và thời điểm thu hồi. Nếu chính sách yêu cầu quyền có hiệu lực tức thời mà request vẫn được cho phép, đó là sai lệch. Nếu có khoảng trễ được quy định, test phải dùng đúng giới hạn và oracle đã phê duyệt. Không tự giả định mọi token phải mất hiệu lực ngay khi thay đổi assignment.

## 16. Checklist kiểm thử bảo mật và hành vi truy cập

### Phạm vi và chính sách

- [ ] Asset, subject, action, resource và trust boundary đã xác định?
- [ ] Chính sách role, ownership, tenant và trạng thái có nguồn rõ?
- [ ] Các hành động nhạy cảm và dữ liệu cần bảo vệ đã được ưu tiên?
- [ ] Acceptance criteria cho xác thực, phân quyền, session, audit và privacy đủ rõ?

### Thiết kế test

- [ ] Có cả positive và negative test?
- [ ] Có kiểm tra quyền ở mức object và tenant?
- [ ] Có test API trực tiếp, không chỉ UI?
- [ ] Có test session hết hạn, logout và thu hồi quyền?
- [ ] Expected bao gồm response, dữ liệu, side effect và audit?
- [ ] Có bao phủ file, export, cache và URL tài nguyên khi liên quan?

### Dữ liệu và môi trường

- [ ] Tài khoản/fixture giả, quyền tối thiểu và namespace riêng?
- [ ] Không dùng dữ liệu hoặc credential thật ngoài quy trình được phép?
- [ ] Phạm vi host/API/tenant được phê duyệt và ghi rõ?
- [ ] Có giới hạn tải, phương án dừng và cleanup?

### Thực thi và xử lý

- [ ] Evidence có build, môi trường, test ID, request ID và thời điểm?
- [ ] Response và log đã được làm sạch dữ liệu nhạy cảm?
- [ ] Finding có impact, severity, priority, owner và remediation?
- [ ] Finding được xác minh bằng review/test phù hợp trước khi đóng?
- [ ] Regression test được thêm cho lỗi có khả năng tái diễn?
- [ ] Rủi ro và phạm vi chưa kiểm tra được công bố?

**Ghi nhớ:** kiểm thử bảo mật phải chứng minh cả **ai được phép làm gì trên tài nguyên nào** và **hành vi không được phép bị ngăn chặn ra sao**. Xác thực không thay thế phân quyền; giao diện không thay thế kiểm soát phía server; mã HTTP không thay thế việc kiểm tra dữ liệu và side effect. Hãy bắt đầu từ tài sản, chủ thể, hành động và chính sách, dùng dữ liệu giả trong môi trường được phép, thu bằng chứng đầy đủ và ưu tiên theo rủi ro để bảo vệ tính bí mật, toàn vẹn, sẵn sàng và quyền riêng tư.
