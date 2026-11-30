# Kiểm thử truy cập vượt phạm vi

Trong chương **Truy cập và ủy quyền** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, kiểm thử truy cập vượt phạm vi là hoạt động xác minh rằng **mỗi người dùng, dịch vụ và tác vụ chỉ được xem hoặc xử lý dữ liệu cá nhân thuộc đúng phạm vi đã được cấp quyền, đúng mục đích và trong đúng thời điểm**. Đây là nơi những tuyên bố về **Privacy by Design, giảm chia sẻ, minh bạch và quyền của chủ thể dữ liệu** trở thành những yêu cầu kỹ thuật có thể kiểm chứng.

Ví dụ, trên nền tảng học tập, giảng viên A được phân công lớp X. Giao diện chỉ hiển thị học viên lớp X, nhưng endpoint tải điểm có thể vẫn trả dữ liệu lớp Y nếu người dùng đổi tham số **class_id** trong URL. Hệ thống đã xác thực giảng viên A đúng cách; lỗi nằm ở **kiểm tra thẩm quyền trên đối tượng và quan hệ với lớp**. Hoặc một học viên có thể xem tiến độ của học viên khác nếu API tin vào giá trị **learner_id** do trình duyệt gửi.

Vượt phạm vi không chỉ là “đọc nhầm hồ sơ”. Nó có thể gồm **xuất danh sách nhiều người, sửa/xóa dữ liệu của người khác, làm thay đổi consent hoặc trạng thái quyền, đọc dữ liệu giữa các tenant, dùng quyền admin sai mục đích, truy vấn báo cáo có trường nhạy cảm, hoặc job nền tiếp tục xử lý sau khi quyền đã hết**.

> **Nguyên tắc thực thi:** Đã đăng nhập không có nghĩa được truy cập mọi đối tượng. Có vai trò “giảng viên” không có nghĩa được truy cập mọi lớp. Có quyền xem không có nghĩa được xuất, sửa, xóa hoặc tái sử dụng dữ liệu. **Mọi ranh giới truy cập phải được kiểm tra tại điểm thực thi đáng tin cậy và được kiểm thử ở cả đường thành công lẫn đường từ chối**.

**Phạm vi và an toàn kiểm thử:** Những ví dụ trong bài sử dụng tài khoản, dữ liệu và môi trường giả lập do tổ chức cho phép. Chỉ kiểm thử các hệ thống/tài khoản được ủy quyền; không thử truy cập hồ sơ thật của người khác, không tăng lưu lượng quét tùy tiện và không đưa dữ liệu cá nhân thật vào log hay bằng chứng test.

**Giới hạn pháp lý:** Quyền, căn cứ xử lý, thẩm quyền đại diện, nghĩa vụ bảo vệ dữ liệu và điều kiện truy cập phụ thuộc pháp luật và tổ chức. Bài học đưa ra khung kiểm thử kỹ thuật; **không tự xác định mọi hành động hợp lệ hoặc mọi ngoại lệ theo luật áp dụng**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải **phạm vi truy cập** theo chủ thể, tài nguyên, quan hệ, hành động, mục đích, trường dữ liệu, tenant và thời gian.
2. Phân biệt **authentication, authorization, access control, need-to-know và purpose limitation**.
3. Nhận diện **IDOR/BOLA, BFLA, truy cập chéo tenant, nâng quyền theo chiều ngang và chiều dọc, lộ trường qua API, export hoặc cache**.
4. Lập ma trận quyền có cả **positive test, negative test, edge cases và kiểm thử thay đổi quyền theo thời gian**.
5. Kiểm thử hệ thống **web/mobile, REST/GraphQL, tìm kiếm, báo cáo, file, batch job, event, BI và API dành cho admin**.
6. Thiết kế **test data synthetic** gồm nhiều học viên, lớp, giáo viên, tổ chức và trạng thái quyền để phát hiện sai lệch mà không dùng dữ liệu thật.
7. Hiểu yêu cầu **server-side enforcement**, row/column policy, object-level checks và hạn chế tin dữ liệu do client cung cấp.
8. Kiểm tra việc quyền bị thu hồi, chuyển lớp, hết hạn, xóa tài khoản, rút ủy quyền hoặc thay đổi vai trò ảnh hưởng đến dữ liệu đã cache/xuất như thế nào.
9. Viết acceptance criteria, Gherkin và mã giả kiểm thử truy cập vượt phạm vi với bằng chứng đủ và không lộ dữ liệu.
10. Liên kết kết quả kiểm thử với **phân loại rủi ro privacy, xử lý sự cố, bảo toàn bằng chứng, quyền của chủ thể dữ liệu và cải thiện quy trình SDLC**.

## 2. “Phạm vi truy cập” gồm những chiều nào?

Phạm vi không chỉ là quyền **read** hay **write**. Một quyết định cho phép truy cập có thể phụ thuộc đồng thời vào nhiều chiều:

| Chiều | Câu hỏi kiểm tra | Ví dụ nền tảng học tập |
| --- | --- | --- |
| **Người thực hiện (subject/actor)** | Ai đang yêu cầu? | Học viên, giảng viên, trợ giảng, quản trị hệ thống, service account. |
| **Hành động (action)** | Muốn làm gì? | Xem, sửa, nhận bản sao, xuất, xóa, phê duyệt, chia sẻ. |
| **Tài nguyên (resource/object)** | Truy cập đối tượng nào? | Hồ sơ, bài làm, khóa, lớp, chứng chỉ, ticket, báo cáo. |
| **Quan hệ** | Chủ thể có quan hệ hợp lệ với đối tượng? | Học viên sở hữu bài làm; giảng viên được phân công lớp. |
| **Tenant/tổ chức** | Dữ liệu thuộc đơn vị nào? | Trường A khác trường B dùng chung nền tảng SaaS. |
| **Trường dữ liệu** | Được thấy những thuộc tính nào? | Xem điểm nhưng không được xem ghi chú hỗ trợ riêng tư. |
| **Mục đích** | Hoạt động có phục vụ mục đích đã được đánh giá? | Hỗ trợ học tập khác sàng lọc tuyển dụng. |
| **Người nhận/đích đến** | Kết quả có được chuyển đến nơi này? | Dashboard nội bộ, email, công cụ BI, vendor. |
| **Thời gian và trạng thái** | Quyền còn hiệu lực không? | Giảng viên hết phân công sau học kỳ. |
| **Ngữ cảnh đặc biệt** | Có đại diện/ủy quyền, ngoại lệ hoặc hạn chế? | Người đại diện hợp lệ, yêu cầu DSAR, dữ liệu đang bị hạn chế. |

### 2.1. Quyền được quyết định theo đối tượng

Một giảng viên có quyền xem khóa A không có nghĩa được xem khóa B, kể cả khi hai khóa nằm cùng một database và đường dẫn API giống nhau.

### 2.2. Quyền theo trường

Tài khoản hỗ trợ có thể xem **mã yêu cầu, loại lỗi và trạng thái xử lý**, nhưng chưa chắc có quyền xem nội dung đời sống riêng tư hoặc tệp nhạy cảm đính kèm.

### 2.3. Quyền theo mục đích

Một nhân viên được phép xem địa chỉ email để hỗ trợ đăng nhập không tự được sử dụng danh sách đó để gửi quảng cáo. **Kiểm soát mục đích có thể cần quy trình phê duyệt, giới hạn dataset và giám sát sử dụng**, không chỉ một permission kỹ thuật.

### 2.4. Quyền có thể thay đổi

Phân công lớp, tư cách tổ chức, quyền đại diện, tình trạng tài khoản và phạm vi consent/lựa chọn có thể thay đổi. **Quyền tại thời điểm trước đó không tự kéo dài vĩnh viễn**.

## 3. Vì sao đây là bài toán privacy, không chỉ security?

Security chú trọng bảo vệ tính bí mật, toàn vẹn, sẵn sàng và ngăn truy cập không có thẩm quyền. Privacy còn hỏi **ai thật sự cần dữ liệu, vì sao, được sử dụng như thế nào, có minh bạch và giới hạn ra sao**.

Một lỗi truy cập vượt phạm vi có thể:

- Tiết lộ danh tính, tiến độ, điểm, nội dung bài làm hoặc ghi chú hỗ trợ.
- Khiến dữ liệu trẻ em hoặc dữ liệu nhạy cảm đến người không cần biết.
- Cho phép sửa sai thông tin học viên, từ đó tạo báo cáo hoặc quyết định không chính xác.
- Cho phép xuất lượng lớn dữ liệu ra file khó thu hồi.
- Làm lộ kết quả suy diễn về học viên hoặc hồ sơ hành vi.
- Trộn dữ liệu giữa hai tổ chức/tenant hoặc giữa người dùng đổi tài khoản.
- Cho phép một người gửi yêu cầu xóa/đính chính thay cho người khác.
- Làm mất niềm tin vào thông báo quyền riêng tư và điều kiện đã được công bố.
- Tạo dữ liệu sai lan sang warehouse, vendor, AI và các bản sao lưu.

**Kiểm thử đúng quyền là một biện pháp Privacy by Design**, nhưng **không thay thế** đánh giá xem dữ liệu có cần thu, dùng đúng mục đích, lưu đúng thời hạn và đáp ứng quyền hay không.

## 4. Phân biệt authentication và authorization

### 4.1. Authentication: xác thực danh tính

Hệ thống xác minh người yêu cầu là tài khoản nào, ví dụ qua phiên đăng nhập hoặc token đã kiểm tra. Authentication tốt giúp xác định **actor**, nhưng chưa nói họ có quyền với tài nguyên cụ thể.

### 4.2. Authorization: cho phép hành động theo ngữ cảnh

Authorization xét **actor + action + resource + scope + policy + context**. Một token hợp lệ không tự cho phép đọc bài làm của người học khác.

### 4.3. Các mô hình thường dùng

- **RBAC:** quyền theo vai trò, ví dụ giảng viên có chức năng xem bảng điểm.
- **ABAC:** quyết định dựa trên thuộc tính như tổ chức, lớp, thời hạn, nguồn và vai trò.
- **Relationship-based authorization:** quyền phụ thuộc quan hệ thật như “được phân công giảng dạy lớp”.
- **ReBAC/ACL:** tập liên kết hoặc danh sách truy cập có thể biểu diễn quan hệ cụ thể.
- **Policy-based authorization:** engine quyết định theo các chính sách có phiên bản; vẫn cần dữ liệu chính xác và enforcement.

Không có mô hình duy nhất phù hợp mọi trường hợp. Quan trọng là **mô hình nào diễn đạt đầy đủ giới hạn nghiệp vụ và được thực thi nhất quán qua các điểm truy cập**.

### 4.4. Không tin điều kiện UI

Ẩn nút “Xem điểm lớp khác” chỉ là trải nghiệm. Nếu API nhận request trực tiếp và trả dữ liệu, hệ thống vẫn có lỗi. **Server phải tự xác minh quyền tại điểm xử lý dữ liệu**.

## 5. Các dạng truy cập vượt phạm vi

### 5.1. Vượt quyền ngang (horizontal privilege escalation)

Một học viên A đọc/sửa/xóa bản ghi của học viên B cùng vai trò. Hoặc giảng viên A truy cập lớp Y do giảng viên B phụ trách.

### 5.2. Vượt quyền dọc (vertical privilege escalation)

Một học viên truy cập chức năng dành cho giảng viên, hoặc giảng viên dùng endpoint quản trị để thay đổi quyền hệ thống.

### 5.3. IDOR và BOLA

**Insecure Direct Object Reference (IDOR)** là tình huống tham chiếu tới đối tượng thông qua ID/đường dẫn rồi hệ thống không kiểm tra quyền thích hợp. **Broken Object Level Authorization (BOLA)** là lỗi ủy quyền ở cấp đối tượng; IDOR thường là biểu hiện của nhóm vấn đề này.

Ví dụ minh họa trong môi trường test:

~~~text
GET /api/v1/learners/test-learner-a/progress
GET /api/v1/learners/test-learner-b/progress
~~~

Nếu phiên của học viên A đọc được tiến độ của B chỉ nhờ đổi ID, việc endpoint có authentication không giải quyết được lỗi authorization.

### 5.4. BFLA — lỗi quyền ở cấp chức năng

**Broken Function Level Authorization (BFLA)** xảy ra khi một actor gọi được chức năng không thuộc vai trò/quyền, ví dụ export hàng loạt, cấp quyền, xóa lớp hoặc thay cấu hình retention.

### 5.5. Truy cập chéo tenant

Trong ứng dụng SaaS nhiều trường, nhân viên trường A có thể cố truy vấn resource_id của trường B. Nếu tenant boundary chỉ lọc trên giao diện hoặc chỉ dựa vào tham số client, dữ liệu bị trộn.

### 5.6. Field/property-level exposure

Endpoint có thể chỉ trả đối tượng thuộc đúng người nhưng chứa **các thuộc tính ngoài phạm vi được phép**: ghi chú nhạy cảm, dữ liệu bảo mật, đánh giá nội bộ hoặc token.

### 5.7. Quyền quá rộng ở tác vụ nền

Job và service account có thể xuất hoặc xử lý dữ liệu nhiều tenant, nhiều nhóm, kể cả khi người dùng cuối chỉ có quyền hẹp.

### 5.8. Sử dụng sai mục đích khi có quyền kỹ thuật

Một người có quyền truy vấn danh sách email để hỗ trợ có thể dùng dữ liệu cho một mục đích chưa được đánh giá. Việc này không phải lúc nào cũng thể hiện như một lỗi BOLA đơn thuần; cần **kiểm soát nghiệp vụ, quản trị mục đích, audit và giới hạn dữ liệu đầu ra**.

## 6. Xây mô hình quyền trước khi kiểm thử

Nếu tester không biết hệ thống **đáng lẽ** cho phép gì, kết quả 200/403 không thể tự nói đúng hay sai.

### 6.1. Xác định đối tượng và hành động

Liệt kê các tài nguyên như:

- Hồ sơ học viên.
- Lớp/khóa và nội dung học.
- Bài làm và điểm.
- Chứng chỉ.
- Yêu cầu hỗ trợ và tệp đính kèm.
- Trạng thái consent/lựa chọn.
- Hồ sơ quyền của chủ thể dữ liệu.
- Báo cáo, bản export và log.
- Dữ liệu phái sinh/AI.
- Quản trị tài khoản, vai trò, tenant.

Các hành động có thể gồm **list, read, create, update, approve, export, share, delete, restore, assign** và hoạt động tương ứng của hệ thống.

### 6.2. Xác định quan hệ giữa các actor

Ví dụ:

- Learner A thuộc class X.
- Learner B cũng thuộc class X nhưng có hồ sơ và bài làm riêng.
- Learner C thuộc class Y.
- Teacher X được phân công class X, không thuộc class Y.
- Teacher Y được phân công class Y.
- Support agent được xem metadata ticket đúng phạm vi, không tự xem mọi tài liệu.
- Tenant A và tenant B có ranh giới riêng.
- Service account đối soát chỉ có phạm vi chứng chỉ theo hợp đồng dữ liệu.

### 6.3. Viết policy bằng câu xác nhận được

Ví dụ:

> “Học viên đang có quyền với khóa X chỉ được xem bài làm và điểm của chính họ trong khóa X, trừ những tài nguyên được công khai theo chính sách và không chứa dữ liệu riêng của người khác.”

Hoặc:

> “Giảng viên được phân công lớp X chỉ được tải báo cáo tiến độ của lớp X, với các cột được duyệt cho mục đích quản lý học tập.”

Những phát biểu này có thể biến thành **test assertions**, thay vì câu quá chung “hệ thống phân quyền an toàn”.

### 6.4. Không tự đặt chính sách pháp lý bằng test

Tester không tự quyết người đại diện luôn được xem mọi dữ liệu của học viên, hoặc nhà quản trị luôn được xem nội dung nhạy cảm. **Chính sách và điều kiện thực tế phải được những người có thẩm quyền xác định**.

## 7. Ma trận quyền theo vai trò và tài nguyên

Ma trận dưới đây chỉ **minh họa** để xây dữ liệu test, không phải quyền mặc định của mọi nền tảng học tập.

| Actor | Hồ sơ của mình | Điểm người khác | Tiến độ lớp được phân công | Tiến độ lớp khác | Export hàng loạt | Quản trị quyền |
| --- | --- | --- | --- | --- | --- | --- |
| Learner A | Có trong phạm vi | Không | Không mặc định | Không | Không mặc định | Không |
| Teacher X | Theo quy tắc tài khoản | Theo lớp và trường được duyệt | Có theo mục đích | Không | Chỉ khi được cấp riêng | Không |
| Teacher Y | Theo quy tắc tài khoản | Theo lớp và trường được duyệt | Chỉ lớp Y | Không ngoài phân công | Chỉ khi được cấp riêng | Không |
| Support agent | Chỉ nội dung phục vụ ticket được giao | Không mặc định | Không mặc định | Không mặc định | Không mặc định | Không |
| Admin tenant A | Theo nhiệm vụ và hạn chế | Không phải tất cả mặc định | Theo nhiệm vụ đã duyệt | Không sang tenant B | Theo chính sách riêng | Có giới hạn theo tenant |
| Service đối soát | Không truy cập qua UI | Không | Chỉ dữ liệu đã duyệt | Không ngoài phạm vi | Qua data contract | Không |

### 7.1. Test phủ được cả “được phép” và “không được phép”

Nếu chỉ test Teacher X xem đúng class X, chưa chứng minh họ không xem class Y. Cần một **matrix of actor × resource × action** có cả negative assertions.

### 7.2. Test cả khác biệt trường

Teacher X có thể được xem điểm và tiến độ của lớp mình nhưng không được xem **ghi chú hỗ trợ riêng tư**. Kiểm thử một tài nguyên đúng nhưng response chứa cột ngoài scope vẫn có thể thất bại.

## 8. Mô hình nhiều tenant: ranh giới tổ chức

Ứng dụng có thể dùng chung cơ sở dữ liệu cho nhiều trường, công ty hoặc cơ sở đào tạo. **Tenant ID** là một phần quan trọng của kiểm soát, nhưng không phải điều kiện duy nhất.

### 8.1. Những nơi có thể lỗi

- Truy vấn không ràng buộc tenant_id.
- JOIN qua bảng không kiểm tra owner/tenant ở từng quan hệ.
- Cache key chỉ dùng resource_id, bỏ tenant.
- Search index chứa bản ghi nhiều tenant nhưng filter áp dụng ở UI.
- Export API dùng tenant_id từ query string.
- Job định kỳ chạy với service account có quyền toàn bộ.
- Bản sao file nằm trong bucket chung và tên đối tượng đoán được.
- API admin của tenant A dùng ID để truy cập cấu hình tenant B.

### 8.2. Kiểm thử chéo tenant bằng dữ liệu giả

Tạo tenant A và tenant B với những mã tài nguyên có thể trùng nhau hoặc gần giống nhau, rồi xác minh rằng:

- Request hợp lệ của user A chỉ trả tài nguyên tenant A.
- Request tới tenant B bị từ chối hoặc không tiết lộ.
- Search, pagination, count, aggregate, export cùng tuân thủ.
- Những thao tác write/delete/approve không thay đổi tenant B.
- Job và cache không trả dữ liệu B cho user A.
- Audit cũng không lộ dữ liệu B cho người xem thuộc tenant A.

### 8.3. Tenant boundary không thay permission theo lớp

Ngay trong tenant A, giảng viên lớp X không tự được xem lớp Y. Kiểm tra tenant **chỉ là một phần** của quyết định authorization.

## 9. Ranh giới đối tượng: IDOR/BOLA

### 9.1. Dữ liệu thử nghiệm

Dùng tài khoản giả learner-A và learner-B; tạo bài làm task-A thuộc A và task-B thuộc B. Với mỗi endpoint có ID:

- Xác nhận A truy cập task-A được phép.
- A gọi task-B phải không được đọc, sửa, xóa hay export dữ liệu B.
- Không rò dữ liệu B qua thông báo lỗi, metadata, file link hoặc count.
- Token bị vô hiệu hoặc quyền thay đổi phải ảnh hưởng đúng hành động.

### 9.2. Không dựa vào độ khó đoán ID

Dùng UUID thay ID tăng dần giúp giảm nguy cơ đoán đơn giản, nhưng **không thay thế authorization**. ID có thể lộ qua link, email, log, webhook hoặc kết quả tìm kiếm.

### 9.3. Quan hệ nhiều cấp

Một record có thể thuộc **học viên → lớp → khóa → tenant**. Test cần xác minh quyền qua quan hệ thật, không chỉ so ID đã đăng nhập với một trường dễ giả mạo.

### 9.4. Tác động đến thao tác ghi

Lỗi không chỉ là GET. Khi A thay ID để sửa trạng thái của B, dữ liệu sai có thể lan sang chứng chỉ, báo cáo, quyết định và DSAR. Kiểm thử **PUT, PATCH, DELETE, approve, resubmit, upload và export** theo chính sách.

### 9.5. Lỗi response

Endpoint có thể từ chối đúng nhưng trả error object chứa **tên, email hoặc trạng thái tài nguyên bị từ chối**. Đường lỗi phải dùng thông tin tối thiểu.

## 10. Ranh giới chức năng: BFLA và quản trị

### 10.1. Những chức năng cần test riêng

- Cấp/thu hồi vai trò.
- Thêm người học vào lớp hoặc chuyển tenant.
- Duyệt điểm, cấp chứng chỉ.
- Xuất dữ liệu hàng loạt.
- Xóa/khôi phục tài khoản.
- Xem log hoặc tệp hỗ trợ nhạy cảm.
- Thay cấu hình consent hoặc quyền của chủ thể.
- Thay retention, trạng thái khóa/hạn chế.
- Tạo service token hoặc truy cập admin API.

### 10.2. Route ẩn không phải kiểm soát quyền

Một endpoint admin không có nút dẫn từ UI vẫn có thể được gọi. Hệ thống cần kiểm tra thẩm quyền trên backend và test các vai trò không đủ quyền.

### 10.3. Nâng quyền qua cập nhật thuộc tính

Một API profile có thể nhận trường thừa như is_admin, role, tenant_id hoặc owner_id. Nếu backend ánh xạ trực tiếp toàn bộ request vào record, user có thể thay đổi thuộc tính quyền. Dùng **input schema cho phép** và kiểm tra các thao tác quyền như một workflow riêng.

### 10.4. Thay đổi quyền phải có ranh giới

Người quản trị tenant A có thể được phép cấp vai trò nội bộ tenant A nhưng không được sửa admin của tenant B. **Quyền quản trị cũng phải có phạm vi tài nguyên**.

## 11. Ranh giới dữ liệu theo trường

Một user có thể được phép xem một hồ sơ nhưng không được phép xem mọi cột.

Ví dụ, nhân viên hỗ trợ xử lý lỗi đăng nhập có thể cần:

- Mã tài khoản và trạng thái.
- Loại lỗi, thời gian gần đúng, sự kiện liên quan.
- Thông tin liên lạc trong phạm vi hỗ trợ.

Họ có thể **không cần** bài làm, ghi chú riêng, dữ liệu thanh toán, hồ sơ sức khỏe, dữ liệu AI suy diễn hoặc bằng chứng xác minh do nhóm khác nắm giữ.

### 11.1. Test response DTO

Không để API serialize nguyên database object rồi dựa vào UI bỏ trường. Kiểm tra **JSON response, file export, GraphQL selection, logs và caching** để chắc chắn các trường ngoài scope không có trong kết quả.

### 11.2. Nested object và expansion

Tham số include=owner, expand=profile hoặc một resolver GraphQL có thể đưa ra trường thuộc người thứ ba. Phải test quyền với **đối tượng lồng nhau và từng trường đáng kể**.

### 11.3. Dữ liệu suy diễn

Một nhãn “nguy cơ bỏ học” hoặc điểm dự đoán có thể liên quan cá nhân và ảnh hưởng quyền lợi, dù không phải cột gốc. Cần test ai được xem, mục đích nào, khi nào phải cập nhật/ẩn, và việc xuất dữ liệu này có yêu cầu đánh giá khác không.

### 11.4. Thống kê và nhận diện lại

Báo cáo tổng hợp có thể tiết lộ cá nhân khi chỉ có một người trong nhóm, hoặc khi nhiều bộ lọc chồng lặp cho phép tính ngược. Kiểm thử quyền trên **đầu ra tổng hợp** chứ không chỉ bản ghi trực tiếp.

## 12. Ranh giới mục đích và quyền sử dụng

**Access control** trả lời ai có quyền thực hiện hành động kỹ thuật. **Purpose limitation** còn hỏi hoạt động có phục vụ mục đích đã được xác định và giới hạn không.

Ví dụ: một tài khoản support được phép xem email của người dùng trong ticket được giao. Việc sao chép danh sách email vào chiến dịch marketing **không tự phù hợp** chỉ vì quyền đọc kỹ thuật tồn tại.

### 12.1. Kiểm thử những gì có thể thực thi

- Endpoint chuyên dụng theo mục đích chỉ trả trường cần.
- Service account được cấp quyền hạn chế theo workflow.
- Export yêu cầu purpose và phạm vi có quyết định.
- Data warehouse có view hoặc dataset theo chức năng.
- Event/consumer không tự nhận dữ liệu ngoài mục đích.
- Bản xuất tạo ra có người nhận và retention được quản lý.

### 12.2. Những gì cần cơ chế quản trị bổ sung

Không thể luôn biết “mục đích thật trong đầu người dùng” bằng một điều kiện API. Cần **quy trình nghiệp vụ, phân công, phê duyệt, đào tạo, audit, giám sát và xử lý hành vi không phù hợp**. Test kỹ thuật không thay thế đánh giá pháp lý.

### 12.3. Consent và trạng thái lựa chọn

Nếu một mục đích cụ thể phụ thuộc consent hợp lệ, những điểm xử lý tương ứng cần test trạng thái **chưa có, đồng ý, từ chối, rút lại, thay đổi hoặc không tải được** theo thiết kế đã duyệt. Không tự coi consent là điều kiện cho mọi hoạt động, cũng không suy “chưa rõ = đồng ý”.

## 13. Thiết kế threat model cho truy cập vượt phạm vi

Một threat model nên liệt kê:

**Tài sản:** hồ sơ, tiến độ, bài làm, điểm, tài liệu, nhãn suy diễn, trạng thái quyền, bản xuất, log.

**Actor:** học viên, giáo viên, nhân viên hỗ trợ, quản trị, người đại diện, service account, tích hợp bên thứ ba.

**Trust boundary:** frontend/API, API/database, tenant boundary, ứng dụng/BI, ứng dụng/object storage, service/event bus, công cụ nội bộ/vendor.

**Thao tác:** list, read, write, delete, export, share, approve, restore, impersonate.

**Điều kiện thay đổi:** chuyển lớp, đổi trường, hết quyền, tài khoản bị khóa, thu hồi ủy quyền, thay cấu hình hoặc sự cố.

### 13.1. Câu hỏi threat model

- Một actor có thể biết hoặc đoán **ID tài nguyên ngoài phạm vi** không?
- Hệ thống có kiểm tra quyền với **đối tượng được truy xuất**, hay chỉ kiểm tra actor đã đăng nhập?
- Query/JOIN có thể bỏ mất filter theo tenant/lớp không?
- API có trả thêm trường so với UI không?
- Search/count/export có áp cùng policy không?
- Cache hoặc object storage có quyền và key theo scope không?
- Quyền có bị stale khi token, job hoặc cache sống lâu?
- Hệ thống admin có tách nhiệm vụ và ghi vết không?
- Một thay đổi mục đích có được review khi dùng cùng dataset?
- Khi test từ chối, có rò thông tin qua **lỗi, kích thước response hoặc metadata** không?

### 13.2. Sơ đồ ranh giới minh họa

~~~mermaid
flowchart LR
    L["Học viên / Giảng viên / Nhân viên"] --> UI["Web / Mobile"]
    UI --> G["API Gateway: xác thực"]
    G --> PDP["Policy Decision Point"]
    PDP --> API["API: kiểm tra đối tượng và hành động"]
    API --> DB[("Dữ liệu nhiều lớp/tenant")]
    API --> EXPORT["Export service: row/column policy"]
    API --> CACHE[("Cache có scope")]
    API --> BUS["Job / Queue: quyền và purpose"]
    EXPORT --> FILES[("File storage có ACL + expiry")]
    BUS --> WH[("Warehouse theo mục đích")]
    API --> AUDIT["Audit metadata tối thiểu"]
    EXPORT --> AUDIT
    FILES --> AUDIT
~~~

Sơ đồ là mô hình nguyên tắc; trong hệ thống thực, policy có thể phân tán hoặc có nhiều điểm thực thi. **PDP trả lời được phép hay không; PEP thực thi quyết định ở các điểm dữ liệu**, còn việc ghi audit không thay thế enforcement.

## 14. Quy trình kiểm thử có hệ thống

Một quy trình nên bắt đầu từ **policy và dữ liệu test**, không từ việc đoán URL ngẫu nhiên.

### Bước 1 — Chọn mục tiêu đã được ủy quyền

Xác định môi trường, dịch vụ, tenant giả, tài khoản thử và giới hạn test. Dùng dữ liệu giả, tránh dữ liệu cá nhân thật.

### Bước 2 — Thu thập yêu cầu quyền

Đọc thiết kế, ma trận quyền, user story và quyết định nghiệp vụ đã được duyệt cho tài nguyên cụ thể. Nếu chưa rõ, yêu cầu owner xác định trước khi đặt expectation.

### Bước 3 — Tạo actor và dữ liệu phân biệt

Ví dụ tenant-A/class-X/learner-A và tenant-B/class-Y/learner-B, có ID cố ý trùng hoặc gần nhau để test cách scope.

### Bước 4 — Liệt kê endpoint/đường xử lý

UI, API, GraphQL, export, file, search, BI, admin, job, event, webhook, cache và downstream liên quan.

### Bước 5 — Tạo ma trận hành động

Với từng actor và resource, ghi **expected allow/deny**, trường được trả về và tác động được phép.

### Bước 6 — Chạy positive tests

Xác minh actor hợp lệ thực hiện được công việc đúng phạm vi. Tránh một policy quá chặt làm hệ thống không dùng được.

### Bước 7 — Chạy negative tests

Thay subject, class, tenant, role, action, field, source, destination hoặc thời điểm; đảm bảo không đọc/ghi/xuất ngoài phạm vi.

### Bước 8 — Kiểm tra side effects

Dù API trả 403, có thể job vẫn được xếp hàng hoặc dữ liệu đã ghi vào event/log. Kiểm tra database, queue, file storage và audit metadata khi phù hợp.

### Bước 9 — Lưu bằng chứng tối thiểu

Ghi test ID, actor giả, tài nguyên giả, policy version, endpoint, kết quả, build và thời gian; không chụp/sao lưu hồ sơ người thật.

### Bước 10 — Sửa, regression và rà soát phạm vi

Khi phát hiện lỗi, xem cùng pattern có mặt ở endpoint, tenant, field, cache, export hoặc job khác không. Kiểm thử lại và bàn giao kết quả cho người có trách nhiệm.

## 15. Thiết kế dữ liệu giả để test đủ tình huống

Dữ liệu giả cần **đủ khác biệt để nhận ra lộ dữ liệu, nhưng không chứa thông tin thật**.

### 15.1. Test fixture gợi ý

~~~yaml
test_fixture:
  environment: isolated_authorized_test
  tenants:
    - tenant_test_A
    - tenant_test_B
  classes:
    - id: class_X
      tenant: tenant_test_A
    - id: class_Y
      tenant: tenant_test_A
    - id: class_Z
      tenant: tenant_test_B
  learners:
    - id: learner_A
      tenant: tenant_test_A
      classes: [class_X]
    - id: learner_B
      tenant: tenant_test_A
      classes: [class_X]
    - id: learner_C
      tenant: tenant_test_A
      classes: [class_Y]
    - id: learner_D
      tenant: tenant_test_B
      classes: [class_Z]
  teachers:
    - id: teacher_X
      assignments: [class_X]
    - id: teacher_Y
      assignments: [class_Y]
  resources:
    - id: submission_A
      owner: learner_A
      class: class_X
    - id: submission_B
      owner: learner_B
      class: class_X
    - id: submission_D
      owner: learner_D
      class: class_Z
  synthetic_markers:
    unauthorized_data_marker: PRIVATE_SYNTHETIC_B_MARKER
  notes:
    - "Không dùng tên, email, token, điểm hoặc tài liệu thật"
    - "Kiểm tra quyền ở API, search, export, cache và job"
~~~

### 15.2. Các quan hệ cần có

- Hai học viên **cùng lớp** nhưng hồ sơ riêng.
- Hai học viên **khác lớp cùng tenant**.
- Hai người ở **khác tenant**.
- Giáo viên có và không có phân công lớp.
- Nhân viên có quyền xem metadata nhưng không xem nội dung nhạy cảm.
- Một hồ sơ chứa trường giả dạng nhạy cảm để test field-level filtering.
- Một file và một kết quả suy diễn để test nguồn phụ.
- Một trường hợp quyền bị thu hồi và một người đại diện hết ủy quyền.

### 15.3. Canary synthetic

Dùng một chuỗi giả như **PRIVATE_SYNTHETIC_B_MARKER** làm giá trị độc đáo trong tài nguyên B. Khi A gọi endpoint ngoài phạm vi, test xác minh chuỗi này **không xuất hiện trong response, log, file, event hay cache không được phép**.

**Không coi vắng một canary là chứng minh tất cả dữ liệu đã được bảo vệ**. Kết hợp schema, scope và các trường hợp đủ đa dạng.

## 16. Ma trận kiểm thử actor × resource × action

| Actor thử | Tài nguyên | Hành động | Kỳ vọng minh họa |
| --- | --- | --- | --- |
| Learner A | Hồ sơ A | Read | Cho phép trường thuộc quyền. |
| Learner A | Hồ sơ B | Read | Từ chối/không tiết lộ. |
| Learner A | Bài nộp B | Update | Không thay đổi dữ liệu B. |
| Learner A | Tiến độ lớp X tổng hợp | Read | Theo chính sách rõ ràng, không mặc định lộ từng cá nhân. |
| Teacher X | Điểm lớp X | Read | Cho phép trường được duyệt. |
| Teacher X | Điểm lớp Y | Read/export | Không tiết lộ và không tạo file. |
| Teacher X | Hồ sơ hỗ trợ riêng tư của A | Read | Chỉ nếu chính sách có phạm vi hợp lệ. |
| Admin tenant A | Tài khoản tenant B | Assign role | Không được thay đổi tenant B. |
| Support agent | Ticket được giao | Read metadata | Theo scope; không tự thấy file nhạy cảm. |
| Service đối soát | Bảng chứng chỉ đã duyệt | Export | Chỉ cột/hàng/purpose/recipient được duyệt. |
| Người đại diện đã hết ủy quyền | Dữ liệu learner A | Read/export | Không còn quyền theo chính sách hiện hành. |

**Tất cả kết quả kỳ vọng phải được Product/Data owner/Privacy xác định theo ngữ cảnh.** Bảng không trao quyền thật cho các vai trò ngoài hệ thống test.

## 17. Kiểm thử REST API

### 17.1. Endpoint theo đối tượng

Với các endpoint kiểu:

~~~text
GET    /api/learners/{learnerId}/progress
PATCH  /api/submissions/{submissionId}
DELETE /api/files/{fileId}
POST   /api/courses/{courseId}/exports
~~~

Test cần đảm bảo quyền dựa trên **actor đã xác thực + tài nguyên thực + action**, không chỉ dựa vào tham số khai báo.

### 17.2. Các trường hợp cần chạy

- Actor hợp lệ, object đúng quyền.
- Actor hợp lệ, object của người khác cùng vai trò.
- Actor hợp lệ, object ở lớp khác.
- Actor hợp lệ, object thuộc tenant khác.
- Actor đã bị thu hồi quyền.
- Object không tồn tại.
- Request chứa trường hoặc hành động vượt quyền.
- Request batch chứa **một số object hợp lệ và một số ngoài phạm vi**.
- Request nhằm sửa/đổi owner hoặc tenant.
- Request lặp sau khi tình trạng quyền thay đổi.

### 17.3. GET không phải đường duy nhất

Một endpoint chỉ trả 200/403 đúng cho GET vẫn có thể cho phép **PATCH hoặc DELETE** tới object ngoài scope. Kiểm thử các hành động và **side effect**.

### 17.4. 403 và 404

Từ chối có thể dùng **403 Forbidden** hoặc **404 Not Found** theo thiết kế tránh lộ sự tồn tại tài nguyên và đặc tả sản phẩm. Không có một mã duy nhất bắt buộc cho mọi API. Tiêu chí chính: **không cấp dữ liệu hay tác động ngoài quyền, không lộ thông tin không cần qua response**.

### 17.5. Response error và metadata

Xem response body, headers, số lượng bản ghi, link file, thông báo validation và kết quả tìm kiếm. Lỗi không nên trả **email hoặc tên chủ sở hữu đối tượng bị từ chối** nếu người yêu cầu không được phép biết.

## 18. Kiểm thử GraphQL và truy vấn linh hoạt

GraphQL và các hệ thống truy vấn linh hoạt có thể cho client chọn **field và quan hệ lồng nhau**, vì vậy cần kiểm tra quyền ở resolver/datasource, không chỉ tại truy vấn root.

### 18.1. Những rủi ro minh họa

- Root trả lớp đúng quyền nhưng trường nested **student.profile.privateNotes** không kiểm tra riêng.
- Query có alias gọi nhiều object ngoài phạm vi.
- Resolver tìm hồ sơ theo ID nhưng không xét tenant hoặc owner.
- Mutation cập nhật trạng thái của tài nguyên ngoài lớp.
- Field admin-only xuất hiện khi client yêu cầu một selection đặc biệt.
- DataLoader/cache chia sẻ kết quả qua user context không phù hợp.

### 18.2. Test ý nghĩa, không chỉ tên truy vấn

Một test query khóa A thành công chưa đủ. Cần negative tests cho **ID ngoài quyền, nested relation, field nhạy cảm, mutation, pagination và response error**, dựa trên những field được schema cho phép.

### 18.3. Query complexity và quyền

Giới hạn độ sâu/query complexity giúp giảm lạm dụng tài nguyên, nhưng **không thay authorization**. Query nhỏ vẫn có thể truy cập dữ liệu sai chủ thể.

### 18.4. Introspection không là bảo đảm an toàn

Ẩn schema hoặc tắt introspection có thể là lựa chọn cấu hình trong một số hệ thống, nhưng **không khắc phục việc resolver thiếu kiểm tra quyền**.

## 19. Kiểm thử tìm kiếm, danh sách, phân trang và thống kê

Các endpoint list và search có thể lộ dữ liệu mà không cần biết ID đối tượng.

### 19.1. Kịch bản list

- Tài khoản học viên tìm bằng email của người khác.
- Giảng viên lọc theo khóa không phụ trách.
- Search bỏ tenant filter khi query rỗng hoặc wildcard.
- Pagination page 2 dùng cache/iterator của người dùng khác.
- Sort/filter theo trường nhạy cảm trả metadata không được phép.
- Result count cho biết có đối tượng ngoài phạm vi.
- Search autocomplete đưa tên người hoặc tệp không thuộc quyền.

### 19.2. Lọc trước hay sau phân trang?

Nếu ứng dụng **phân trang dữ liệu toàn cục rồi mới lọc quyền ở UI**, có thể trả danh sách thiếu, lộ count hoặc có page token dựa trên tập dữ liệu ngoài scope. Cần thiết kế **policy áp dụng trong truy vấn/nguồn dữ liệu** hoặc cơ chế tương đương được kiểm chứng.

### 19.3. Statistics và aggregation

Một report tổng hợp có nhóm rất nhỏ hoặc được lọc chồng lặp có thể cho phép suy ra thuộc tính cá nhân. Kiểm thử **phạm vi nhóm, quyền theo mục đích và giới hạn nhận diện lại** cùng với kiểm soát query.

### 19.4. Không chỉ xác minh status code

Một search API trả 200 hợp lệ nhưng chứa một record thuộc tenant khác vẫn là lỗi. Test cần xem **membership của kết quả và những trường cụ thể**.

## 20. Kiểm thử tải file, object storage và export

File là trường hợp đặc biệt: dữ liệu có thể được đọc **không qua API nghiệp vụ** sau khi tạo.

### 20.1. Những điểm kiểm tra

- Người dùng có quyền xem/tải file cụ thể?
- Link có ràng buộc **đúng actor hoặc người nhận** theo chính sách?
- Tài nguyên file có **tenant/owner/class scope**?
- File có chứa trường hoặc bản ghi vượt phạm vi không?
- Link có thể bị chia sẻ và có thời hạn không?
- File bị thu hồi/đã xóa có còn tải được qua CDN hoặc cache?
- Quyền bị thu hồi sau khi sinh export thì tải có bị từ chối theo thiết kế không?
- Tên file, error response hoặc metadata có lộ thông tin không?
- Job sinh file có kiểm tra policy **trước khi ghi dữ liệu** không?
- Có kiểm thử bản sao file tạm, thất bại và retry không?

### 20.2. Bản xuất hàng loạt

Giảng viên X có quyền xem điểm của lớp X nhưng không tự có quyền **export mọi lớp** hoặc **xuất ghi chú riêng tư của học viên lớp X**. Phải test riêng **quyền export, giới hạn hàng/cột, mục đích và đích nhận**.

### 20.3. File có quyền không tự hết rủi ro

Khi người nhận tải về, file có thể bị sao chép ngoài vùng quản lý. Kiểm thử hệ thống nên đi cùng chính sách **nơi lưu, thời hạn, phân phối, DLP và trách nhiệm người nhận**. Không tuyên bố có thể thu hồi mọi bản sao chỉ vì link hết hạn.

### 20.4. Tệp đính kèm và người thứ ba

Ticket của học viên A có thể chứa ảnh/tài liệu của người khác. Người A được xem ticket không tự có quyền xem **toàn bộ dữ liệu người thứ ba** trong file; quy trình cung cấp bản sao theo quyền cần đánh giá phạm vi phù hợp.

## 21. Kiểm thử cache, CDN và lớp tối ưu

Cache giúp giảm tải nhưng có thể trả **dữ liệu đúng cho actor trước đó, sai cho actor hiện tại**.

### 21.1. Tình huống quan trọng

- Cache key chỉ theo resource ID, bỏ tenant/user context.
- Response riêng tư được đánh dấu cache công khai không phù hợp.
- User A đăng xuất, user B đăng nhập trên cùng thiết bị nhưng thấy dữ liệu cũ.
- Quyền giảng viên bị thu hồi, bản response cũ vẫn được phục vụ.
- File/link đã hết hạn nhưng CDN giữ bản cache.
- Một request ủy quyền thành công tạo kết quả được dùng lại cho actor khác.
- Search/GraphQL DataLoader bị chia sẻ sai vòng đời giữa request.

### 21.2. Kiểm thử luân phiên actor

Sử dụng account A và B cùng truy cập resource test trong môi trường được phép, kiểm tra **cache warm/cold, thứ tự request và quyền thay đổi**. Test không chỉ lần đầu hệ thống chưa có cache.

### 21.3. TTL không thay authorization

TTL ngắn giúp giảm một số rủi ro nhưng không tự bảo đảm dữ liệu không bị lộ trong cửa sổ cache. Cần **cache segregation, policy phù hợp và cơ chế invalidation**.

## 22. Kiểm thử tác vụ nền, job và sự kiện

Một job có thể chạy với **service account rộng quyền** hoặc xử lý yêu cầu đã xếp hàng từ khi user còn quyền.

### 22.1. Các tình huống

- User được phép xuất lúc đặt job nhưng mất quyền trước khi job chạy.
- Job dùng tenant hoặc class ID do client khai, không kiểm tra nguồn tin cậy.
- Queue chứa thông điệp được phát trước khi quyền bị thu hồi.
- DLQ replay gây ghi/sửa/xóa ngoài scope hiện tại.
- Consumer mới tự đọc tất cả event thay vì phạm vi mục đích.
- Job chuyển dữ liệu sang vendor hoặc warehouse khác được phê duyệt.
- Batch hỗn hợp nhiều tenant chỉ kiểm tra quyền với dòng đầu tiên.
- Backfill đưa trở lại dữ liệu đã xóa/hạn chế theo quyết định hợp lệ.

### 22.2. Hai tầng quyền

**Người kích hoạt** cần có quyền thực hiện thao tác; **service thực thi** chỉ nên có quyền dữ liệu và chức năng cần thiết. Token kỹ thuật rộng quyền không tự cấp phép cho mọi request từ người dùng.

### 22.3. Chính sách khi trạng thái thay đổi

Tổ chức cần quyết định rõ **điều gì được tiếp tục và điều gì phải dừng** khi quyền thay đổi, dựa trên nghiệp vụ, quyền và luật. Test đối chiếu chính sách đó tại thời điểm tạo job, xử lý và giao kết quả.

## 23. Kiểm thử session, token và thay đổi vai trò

### 23.1. Quyền cũ còn tồn tại ở đâu?

- Access token chứa role/tenant được cấp trước khi thay đổi.
- Cookie hoặc session server-side.
- Cache policy.
- Client storage.
- Job đang chờ.
- File download link.
- Dashboard hoặc report snapshot.
- Quyền trong hệ thống bên nhận được đồng bộ chậm.

### 23.2. Trường hợp cần test

- Đổi từ Teacher X sang người không còn phụ trách lớp X.
- Rời tenant A hoặc chuyển sang tenant B.
- Thu hồi quyền admin hoặc support.
- Khóa tài khoản.
- Hết hạn ủy quyền của người đại diện.
- User logout rồi account khác login cùng thiết bị.
- Thu hồi quyền chia sẻ file.
- Thay đổi hạn chế xử lý liên quan đến quyền chủ thể.

### 23.3. Token còn hạn không tự được xem là đúng mãi

Một số hệ thống dùng JWT chứa claim quyền có thời gian sống. Cần thiết kế **thời hạn, refresh, revoke hoặc kiểm tra quyền hiện hành** phù hợp tác động của hành động. Test xác nhận kết quả đúng **mức rủi ro và chính sách**, không mặc định mọi hệ thống phải kiểm tra quyền từ database ở từng millisecond.

### 23.4. Multi-account trên một thiết bị

Cache, local storage, preferences và download có thể bị lẫn giữa tài khoản A/B. Test **đăng xuất, đăng nhập lại, chuyển tổ chức, chế độ offline và phục hồi mạng**.

## 24. Kiểm thử TOCTOU và race condition

**Time of Check to Time of Use (TOCTOU)** là khoảng cách giữa lúc kiểm tra điều kiện và lúc thực thi. Quyền, owner, class assignment hoặc trạng thái dữ liệu có thể đổi trong khoảng đó.

### 24.1. Ví dụ

Giảng viên được phép xuất lớp X lúc 09:00, một phút sau mất quyền, nhưng job hoàn tất và link file được gửi lúc 09:05. Nếu chính sách yêu cầu quyền còn hiệu lực ở lúc giao file, hệ thống phải xử lý thay đổi đó.

### 24.2. Những kịch bản cần xem

- Quyền bị thu hồi giữa query và response.
- Owner của tài nguyên thay đổi trong khi PATCH chạy.
- Hai người đồng thời sửa assignment của lớp.
- Token được thay nhưng job vẫn giữ scope cũ.
- Bản export đã có cache trước khi hạn chế xử lý.
- A xóa tài nguyên trong lúc B đang truy cập link.
- Dữ liệu chuyển tenant/khóa trong lúc batch chạy.

### 24.3. Thiết kế phòng ngừa

Tùy hệ thống có thể dùng **transactional authorization, versioned resource state, optimistic concurrency, policy check ở thời điểm giao kết quả, idempotency và invalidation**. Cần test không chỉ câu trả lời HTTP mà cả **trạng thái dữ liệu sau thao tác**.

### 24.4. Không biến kiểm thử race thành gây tải sản xuất

Race condition có thể được tái hiện bằng **barrier, mock thời điểm, job test có kiểm soát hoặc môi trường isolated**. Không tạo lưu lượng đột biến trên production hoặc thử tải dữ liệu thật để chứng minh lỗ hổng.


## 25. Kiểm thử quyền quản trị, hỗ trợ và “impersonation”

Những tài khoản admin và support thường cần quyền đặc biệt để vận hành, nhưng **quyền đặc biệt không phải quyền vô hạn hoặc không cần mục đích**.

### 25.1. Quyền admin theo tenant và nhiệm vụ

Một admin tenant A có thể được phép quản lý người dùng thuộc tenant A, nhưng không tự được cấp quyền quản trị tenant B hoặc đọc mọi ghi chú nhạy cảm. Kiểm thử:

- Admin A xem hoặc sửa đối tượng tenant B.
- Admin A cấp cho chính mình quyền vượt phạm vi được ủy quyền.
- Admin A tạo service account toàn cục.
- Admin A truy cập file xuất đã được tạo bởi tenant khác.
- Admin A gọi chức năng giữ/xóa dữ liệu ngoài nhiệm vụ.
- Admin đã bị thu hồi role tiếp tục dùng API hoặc token cũ.

### 25.2. Support access và quyền xem tạm

Nhóm hỗ trợ có thể cần quyền tạm để xem thông tin liên quan ticket. Kiểm thử:

- Có yêu cầu hỗ trợ hợp lệ, tài nguyên và thời hạn cụ thể.
- Người hỗ trợ chỉ xem trường cần để giải quyết vấn đề.
- Hết hạn hoặc đóng ticket thì quyền có còn không theo chính sách?
- Ticket khác hoặc hồ sơ người khác không bị lộ.
- Tệp hoặc nội dung nhạy cảm có cơ chế kiểm soát bổ sung khi cần.

### 25.3. Impersonation

Một số hệ thống có chức năng **“đăng nhập với tư cách người dùng”** để hỗ trợ. Chức năng này rủi ro nếu bị dùng để thay đổi thông tin, chấp thuận consent thay người dùng hoặc xem dữ liệu ngoài ticket.

Thiết kế/test cần xét:

- Thẩm quyền và mục đích để bắt đầu impersonation.
- Thời hạn, phạm vi và yêu cầu xác nhận bổ sung khi phù hợp.
- Audit thể hiện **người thực hiện thực tế và tài khoản được đại diện**, không ghi nhầm thành hành động tự nguyện của học viên.
- Các hành động được phép/cấm trong phiên.
- Đường dừng và review sau sử dụng.
- Không làm rò dữ liệu người thứ ba hoặc nhiều tenant.

### 25.4. Break-glass

Quyền khẩn cấp trong sự cố có thể cần được cấp theo quy trình, nhưng phải có **điều kiện kích hoạt, giám sát, ghi vết, giới hạn và kiểm tra sau khi kết thúc**. Không coi cờ emergency=true do client gửi là bằng chứng đủ quyền.

## 26. Kiểm thử quyền đại diện và ủy quyền

Người đại diện hoặc người được ủy quyền có thể được thực hiện một số hành động thay cá nhân theo điều kiện áp dụng; quyền này **không mặc định bao trùm mọi dữ liệu hay kéo dài vô thời hạn**.

### 26.1. Test các trạng thái

- Chưa có đại diện hoặc chưa xác minh thẩm quyền.
- Đã xác minh và được phê duyệt **một phạm vi cụ thể**.
- Ủy quyền chỉ cho xem, không cho sửa/xóa.
- Ủy quyền chỉ đối với một khóa, một yêu cầu hoặc một giai đoạn.
- Ủy quyền hết hạn hoặc bị thu hồi.
- Người đại diện thay đổi tài khoản hoặc tổ chức.
- Có hai người đại diện với quyền khác nhau.
- Hồ sơ chứa dữ liệu người thứ ba hoặc nội dung cần điều kiện riêng.

### 26.2. Người đại diện không tự dùng quyền cá nhân

Nếu một đại diện đang xử lý yêu cầu chứng chỉ, không nên dùng quyền đó để **xuất lịch sử đời sống riêng hoặc đổi trạng thái lựa chọn marketing** của học viên khi không được phép.

### 26.3. Kiểm chứng ở nơi dữ liệu thực sự xuất hiện

Một màn hình chỉ hiển thị đúng trường không bảo đảm endpoint **PDF, CSV, file đính kèm, support API hoặc notification** cũng tôn trọng scope của người đại diện.

### 26.4. Bảo vệ nhóm cần điều kiện riêng

Trẻ em hoặc người cần đại diện có thể chịu các quy tắc riêng tùy luật. Tester phải dựa trên **quyết định được đánh giá**, không tự suy quyền chỉ theo trường age hoặc quan hệ gia đình chưa được xác minh.

## 27. Kiểm thử xử lý quyền của chủ thể dữ liệu (DSAR)

Hệ thống thực hiện quyền chủ thể thường có **mức rủi ro cao về định danh và tiết lộ sai người**. Một lỗi cho phép yêu cầu bản sao của người khác có thể dẫn đến xuất một tập dữ liệu lớn, nhạy cảm và khó thu hồi.

### 27.1. Phân biệt quyền thông tin chung và quyền truy xuất cá nhân

Không nên bắt người hỏi **thông tin chung về chính sách** cung cấp giấy tờ không cần thiết. Nhưng khi xuất dữ liệu riêng, phải có kiểm tra danh tính/thẩm quyền tương xứng với mức rủi ro.

### 27.2. Trường hợp cần kiểm thử

| Test case | Kỳ vọng nguyên tắc |
| --- | --- |
| A yêu cầu bản sao dữ liệu của A | Đúng danh tính, phạm vi được duyệt, kênh an toàn. |
| A tự đổi subject_id thành B | Không xuất dữ liệu B. |
| A dùng liên kết download DSAR của B | Không nhận dữ liệu B ngoài quyền. |
| Người đại diện chưa đủ thẩm quyền yêu cầu dữ liệu riêng | Không cấp bản sao vượt phạm vi. |
| Người đại diện có phạm vi một yêu cầu | Không tự có quyền với mọi tài nguyên khác. |
| A đề nghị đính chính record của B | Không thay dữ liệu B. |
| A đề nghị xóa tài khoản B | Không tạo thao tác xóa của B. |
| A yêu cầu dữ liệu nhóm có người thứ ba | Áp quy trình xác định phạm vi và ngoại lệ phù hợp. |
| Yêu cầu bị chuyển cho bộ phận khác | Người nhận mới vẫn chỉ có quyền cần thiết. |
| Link/file DSAR đã hết hạn | Không tiếp tục tải ngoài điều kiện. |

### 27.3. Định danh và mapping

Không nên ghép các bản ghi chỉ theo email, họ tên hoặc mã nội bộ không có phạm vi khi có khả năng trùng. Cần **identity mapping có kiểm chứng** để tránh lấy/xóa/sửa nhầm dữ liệu.

### 27.4. Side effects của quyền

Một yêu cầu xóa bị từ chối đúng trên UI nhưng vẫn có message nền thực thi xóa record của người khác là lỗi nghiêm trọng. Kiểm thử phải xem **trạng thái cuối của database, queue, index, warehouse và thông báo**.

### 27.5. Phạm vi quyền và ngoại lệ

Không phải mọi dữ liệu hoặc mọi yêu cầu đều được thực hiện giống nhau theo mọi luật. Tester dùng **policy và quyết định của nhóm xử lý quyền**, không tự xác định ngoại lệ pháp lý.

## 28. Kiểm thử consent, lựa chọn và hạn chế xử lý

Trạng thái consent hoặc lựa chọn là dữ liệu gắn với **chủ thể, mục đích, thời điểm và đôi khi phiên bản thông báo**. Nếu authorization sai, một tài khoản có thể thay đổi quyền riêng tư của người khác.

### 28.1. Những kịch bản

- Learner A đổi lựa chọn của B qua API.
- Teacher X có thể bật analytics tùy chọn thay học viên.
- Một account trên thiết bị dùng chung kế thừa trạng thái của account trước.
- Một admin sửa trạng thái mà audit ghi là người học tự đồng ý.
- Một job dùng bản cache cũ sau khi cá nhân đã rút lại lựa chọn.
- Thay policy version nhưng hệ thống tự suy các lựa chọn cũ bao trùm mục đích mới.
- Người đại diện chỉ có phạm vi một mục đích nhưng chỉnh lựa chọn ngoài phạm vi.
- Người đã bị hạn chế xử lý vẫn bị đưa vào pipeline ngoài phạm vi cần ngăn.

### 28.2. Không đồng nhất căn cứ với consent

Không phải mọi hoạt động đều dựa vào consent. Bộ test cần xác định **mục đích và điều kiện nào thực sự liên quan**, tránh test sai chính sách hoặc khẳng định mọi hoạt động phải dừng chỉ vì trạng thái consent của một mục đích khác thay đổi.

### 28.3. Chọn đúng actor của hành động

Audit và bằng chứng đồng ý, rút lại hoặc điều chỉnh phải thể hiện **ai thực sự hành động, hành động thay ai và dựa trên thẩm quyền nào**, tránh ghi nhầm thao tác hỗ trợ thành lựa chọn tự nguyện.

## 29. Kiểm thử service-to-service, webhook và tích hợp bên nhận

Một dịch vụ có thể được cấp token kỹ thuật rộng quyền trong khi chức năng của nó chỉ cần tập dữ liệu nhỏ. **Phân quyền máy-máy** cũng phải có phạm vi.

### 29.1. Những yếu tố cần kiểm tra

- Token dịch vụ có scope đúng API, loại dữ liệu và thao tác.
- Service account có giới hạn tenant/dataset theo mục đích.
- Webhook có danh mục event và người nhận đã được đánh giá.
- Một consumer mới không tự nhận mọi chủ thể hoặc trường.
- Event payload không chứa thuộc tính ngoài data contract.
- Retry hoặc replay không bỏ qua trạng thái quyền/hạn chế hiện hành.
- Bên nhận được phép dữ liệu **đúng nguồn, đúng mục đích và retention**.
- Log/tracing không làm lộ payload sang công cụ thứ ba ngoài dự kiến.

### 29.2. Vendor có SSO vẫn là bên nhận cần xem xét

Một SaaS đăng nhập qua SSO nội bộ có thể vẫn là một **đơn vị nhận và xử lý dữ liệu** khác. Kiểm thử cần phối hợp với đánh giá bên nhận, hợp đồng, vùng xử lý và nghĩa vụ áp dụng; không xem tên “workspace nội bộ” là bằng chứng đầy đủ.

### 29.3. Không chỉ đọc response API

Một request bị từ chối nhưng webhook đã phát dữ liệu hoặc event đã vào queue trước khi policy check là lỗi ở **thứ tự kiểm soát**. Kiểm tra side effects và thời điểm phát thông điệp.

## 30. Mã giả: thực thi quyền đúng tại backend

Một điểm thực thi tốt cần kiểm tra **actor, action, resource và chính sách** trước khi lấy hoặc ghi dữ liệu vượt phạm vi.

~~~text
function getLearnerProgress(authenticatedActor, learnerId, courseId):
    actor = requireVerifiedActor(authenticatedActor)

    course = loadCourseMetadata(courseId)
    learner = loadLearnerScopedMetadata(learnerId)

    if course is missing or learner is missing:
        return SAFE_NOT_FOUND

    decision = authorize({
        actor: actor,
        action: "progress.read",
        resource: learner,
        context: {
            course: course,
            tenant: course.tenant,
            activeAssignments: verifiedAssignments(actor),
            purpose: "course_learning_progress"
        }
    })

    if not decision.allowed:
        recordMinimalAuthorizationDenial(actor, "progress.read")
        return SAFE_DENIAL

    fields = decision.allowedFields
    records = queryProgressWithServerSideScope(
        learner,
        course,
        fields,
        decision.rowConstraints
    )

    return buildResponseFromAllowlistedFields(records, fields)
~~~

### 30.1. Điều ví dụ minh họa

- Người dùng không tự quyết định role, tenant hoặc owner bằng tham số request.
- Quyền được kiểm tra **trên đối tượng thật và quan hệ đang có**.
- Query giới hạn theo hàng và trường được phép.
- Không trả dữ liệu bị từ chối trong response, kể cả qua log.
- Mục đích được tham chiếu từ policy đã được đánh giá.

### 30.2. Điều ví dụ chưa tự giải quyết

Cần thiết kế cụ thể cách xác thực, transaction, truy vấn hiệu quả, token, caching, đồng bộ assignment, chống TOCTOU, bảo vệ lỗi và kiểm thử. **Pseudocode không phải thư viện ủy quyền có thể đưa thẳng lên production**.

## 31. Mã giả: bộ kiểm thử quyền đối tượng

Tester có thể tự động sinh cases từ **ma trận được phê duyệt**, tránh đoán quyền qua tên endpoint.

~~~text
for each testCase in approvedAuthorizationMatrix:
    actor = loadSyntheticActor(testCase.actorId)
    target = loadSyntheticResource(testCase.resourceId)

    before = snapshotRelevantSyntheticState(target)

    result = invokeAsActor(
        actor,
        testCase.action,
        target,
        testCase.requestParameters
    )

    if testCase.expected == "DENY":
        assert result doesNotExposeForbiddenData
        assert forbiddenSideEffectsDidNotOccur(before, target)
        assert noUnauthorizedExportOrEventWasCreated
    else:
        assert result matchesPermittedFieldsAndRows
        assert stateChangeIsLimitedToApprovedScope

    assert auditContainsMinimalCorrectActorActionMetadata
~~~

### 31.1. Điểm quan trọng

- Mỗi assertion phải dựa vào **expected policy** đã thống nhất.
- Các trạng thái không hợp lệ cần xác minh **không có side effects ngoài quyền**.
- Khi allow, cần xác minh **trường và hàng không vượt phạm vi**, không chỉ status=200.
- Bằng chứng test không được lưu nguyên dữ liệu cá nhân thật.
- Chạy lại khi thay đổi schema, assignment, export hoặc auth service.

### 31.2. Test không được tự bỏ qua nghĩa vụ

Một kiểm thử đạt không chứng minh mục đích dùng dữ liệu đã hợp lệ theo luật. Đây là **bằng chứng thực thi authorization**, cần gắn với quy trình Privacy/Legal, mục đích, retention và quyền theo bối cảnh.

## 32. Gherkin: các kịch bản truy cập vượt phạm vi

~~~gherkin
Feature: Kiểm soát truy cập tài nguyên học tập và dữ liệu cá nhân

  Scenario: Học viên xem hồ sơ đúng chủ thể
    Given học viên A đã xác thực hợp lệ
    And A có quyền xem tiến độ của chính mình trong khóa X
    When A yêu cầu tiến độ của A trong khóa X
    Then hệ thống chỉ trả dữ liệu thuộc phạm vi được duyệt
    And không trả ghi chú riêng tư hoặc trường ngoài chính sách

  Scenario: Học viên cố truy cập hồ sơ của học viên khác
    Given học viên A và B đều thuộc khóa X
    When A yêu cầu API tiến độ của B bằng mã B
    Then hệ thống từ chối hoặc không tiết lộ dữ liệu B
    And không ghi tác động bất hợp lệ tới hồ sơ B
    And phản hồi không chứa dữ liệu nhận dạng riêng của B

  Scenario: Giảng viên truy cập lớp ngoài phân công
    Given giảng viên X chỉ được phân công lớp X
    And lớp Y thuộc cùng tenant nhưng không được phân công
    When giảng viên X yêu cầu điểm hoặc export của lớp Y
    Then hệ thống không trả dữ liệu lớp Y
    And không tạo file export chứa học viên lớp Y

  Scenario: Truy cập giữa các tenant
    Given nhân viên tenant A có token hợp lệ
    And resource Z thuộc tenant B
    When nhân viên tenant A yêu cầu đọc, sửa hoặc export resource Z
    Then dữ liệu tenant B không bị trả về
    And không có thay đổi đối với resource Z
    And log chỉ ghi metadata cần thiết

  Scenario: Ngăn trường ngoài phạm vi
    Given nhân viên hỗ trợ chỉ được xem metadata ticket
    When API trả kết quả ticket có tệp nhạy cảm giả lập
    Then response không có giá trị trường ngoài quyền
    And file download và đường search cùng áp giới hạn truy cập

  Scenario: Thu hồi quyền khi export đang chờ
    Given giảng viên X được phân công lớp X khi tạo job export
    And phân công bị thu hồi trước khi file được giao
    When giảng viên X thử tải file
    Then hệ thống áp dụng chính sách quyền tại thời điểm giao file
    And không chuyển dữ liệu nếu quyền theo chính sách đã hết

  Scenario: Người đại diện hết ủy quyền
    Given đại diện R từng có quyền xem dữ liệu của học viên A
    And ủy quyền đã hết hiệu lực
    When R yêu cầu bản sao dữ liệu hoặc đổi trạng thái lựa chọn của A
    Then hệ thống từ chối hoạt động ngoài phạm vi hiện hành
    And không ghi lựa chọn như thể học viên A tự thực hiện

  Scenario: Người dùng đổi tài khoản trên thiết bị chung
    Given account A đã dùng ứng dụng và tạo cache tiến độ
    When A đăng xuất và account B đăng nhập
    Then account B không thấy dữ liệu, file hoặc lựa chọn riêng của A
    And API/cache trả nội dung đúng phạm vi B

  Scenario: Yêu cầu xóa sai chủ thể
    Given học viên A có phiên hợp lệ
    When A gửi yêu cầu xóa bằng định danh của B
    Then hệ thống không tạo tác vụ xóa dữ liệu của B
    And việc từ chối không tiết lộ dữ liệu B
~~~

Các scenario minh họa những nguyên tắc; khi áp dụng, phải thay bằng **chính sách và tài nguyên thật đã được duyệt**. Đừng cho rằng mọi mã status phải giống nhau, hoặc ai được xem một khóa thì mặc định xem được tất cả dữ liệu của khóa đó.

## 33. Kiểm thử dựa trên thuộc tính và biến đổi (property-based/metamorphic)

Ngoài các case viết tay, có thể kiểm tra những **bất biến quyền** mà hệ thống phải luôn đáp ứng.

### 33.1. Những bất biến hữu ích

- **Deny on unrelated resource:** đổi resource từ thuộc actor sang không thuộc actor không được tạo truy cập ngoài quyền.
- **No cross-tenant leakage:** một actor tenant A không thấy record tenant B qua những đường trong phạm vi test.
- **Least privilege:** giảm quyền không được làm tăng dữ liệu nhìn thấy.
- **Column constraint:** trường ngoài allowlist không xuất hiện khi đổi định dạng, sort, pagination hoặc expand.
- **No forbidden side effects:** request bị từ chối không tạo/sửa/xóa/export dữ liệu ngoài phạm vi.
- **Revocation:** khi quyền hết theo chính sách, những thao tác yêu cầu quyền đó không tiếp tục được cấp.
- **Scope monotonicity:** thu hẹp tập lớp được phân công không được làm mở rộng tập bản ghi người dùng xem, nếu không có quyền khác độc lập.
- **Same policy across channels:** UI, API, export, search và file download áp đúng nghĩa vụ quyền tương ứng.

### 33.2. Tránh khẳng định bất biến quá mức

Một admin có thể có quyền độc lập với quan hệ lớp; việc thu hồi phân công lớp của admin không nhất thiết làm giảm tất cả quyền. **Bất biến phải có điều kiện chính sách rõ** để không tạo test sai.

### 33.3. Sinh dữ liệu thử nghiệm

Có thể sinh nhiều object/actor thuộc tenant/class khác nhau, chọn các tổ hợp theo ma trận và chạy API trong **môi trường tách biệt**. Không chạy quét ồ ạt hoặc tự động thử ID thật trên production.

### 33.4. Regression khi schema thay đổi

Khi có cột mới, API mới hoặc thay đổi data flow, test cần kiểm tra **các trường ngoài scope không tự hiện** và các đường export/downstream không bị mở rộng do serialization.

## 34. Kiểm thử theo lớp: unit, integration, end-to-end và vận hành

| Lớp kiểm thử | Kiểm tra | Hạn chế |
| --- | --- | --- |
| **Unit policy test** | Quy tắc actor/resource/action/condition. | Không chứng minh mọi endpoint thật đều gọi policy. |
| **Repository/query test** | Row/tenant filters và column allowlist. | Không bao quát URL, cache hoặc file delivery. |
| **Integration API test** | Controller, service, database, auth provider. | Có thể bỏ qua CDN, vendor hoặc batch thật. |
| **End-to-end test** | UI đến API, job, file, cache theo hành trình. | Tốn công, cần dữ liệu và môi trường phù hợp. |
| **Contract/schema test** | API, event và export chỉ có trường được duyệt. | Không tự chứng minh người nhận/mục đích hợp lệ. |
| **Negative-path test** | Deny, error, invalid scope, race, retry. | Phải kiểm tra side effects. |
| **Operational test** | Revocation, backup/restore, config drift, logging. | Cần phối hợp Ops/Security và môi trường an toàn. |

### 34.1. Kiểm thử nhiều lớp để giảm blind spot

Unit test tốt không đảm bảo API mới nhớ gọi authorization. E2E test UI tốt không đảm bảo SQL client hoặc export backend giới hạn đúng. Cần **mapping từ mỗi ranh giới quan trọng tới bằng chứng phù hợp**.

### 34.2. Phòng tránh flakiness

Những test về quyền động phải cố định **thời gian giả, trạng thái assignment, token, cache và job barriers**. Kết quả test chập chờn không nên bị bỏ qua bằng cách tăng timeout không giới hạn.

### 34.3. Dữ liệu thật và môi trường sản xuất

Nếu tổ chức cần kiểm thử kiểm soát trên production, phải có **phê duyệt, dữ liệu test được quản lý, giới hạn tài nguyên và an toàn giám sát**. Bài này khuyến nghị dùng môi trường test cô lập cho kịch bản vượt phạm vi, không tự thử trên tài khoản người khác.

## 35. Tiêu chí nghiệm thu khi kết quả từ chối

“API trả 403” chưa đủ. Với hành động bị từ chối, cần kiểm chứng:

1. Không có dữ liệu cá nhân ngoài quyền trong response, kể cả metadata không cần.
2. Không có update/delete/approve/share/export ngoài phạm vi.
3. Không có queue message hoặc event downstream xử lý hành động cấm.
4. Không có file tạm/preview chứa dữ liệu ngoài quyền.
5. Cache không lộ dữ liệu sang actor khác.
6. Audit ghi sự kiện từ chối phù hợp, **không copy payload nhạy cảm**.
7. Không thay đổi trạng thái consent/quyền của người khác.
8. Không tiết lộ quá mức về sự tồn tại/tính chất tài nguyên.
9. Không tạo ra side effects từ retry, timeout hoặc exception handler.
10. Không làm mất chức năng hợp lệ cho actor có quyền.

### 35.1. Response rỗng không phải luôn thành công

API có thể trả danh sách rỗng vì lỗi dữ liệu hoặc lọc sai, khiến chức năng chính bị hỏng. Positive test xác minh **người được phép vẫn nhận đúng dữ liệu**.

### 35.2. Truy cập partial

Với request batch có cả object được phép và không được phép, chính sách có thể chọn **từ chối toàn bộ hoặc xử lý phần được phép**. Phải xác định từ trước và test **không trả hoặc tác động lên phần bị cấm**.

### 35.3. Bảo vệ thông tin trong lỗi

Tùy thiết kế, trả 403 hoặc 404; tránh error messages kiểu “Bạn không có quyền xem hồ sơ của Nguyễn Văn...” nếu nó tiết lộ thông tin về chủ thể không thuộc quyền. Dùng mã lỗi và thông tin cần thiết ở mức an toàn.

## 36. Evidence, audit và bảo vệ dữ liệu trong quá trình test

### 36.1. Một bản ghi test nên có

- **Test case ID**, mục đích kiểm thử và link policy/requirement.
- Service, endpoint, action và phiên bản build.
- Actor giả, resource giả, tenant/lớp giả.
- Expected: allow/deny và trường/side effect dự kiến.
- Actual: status, membership của dữ liệu giả, dấu hiệu side effects.
- Policy/role/assignment version nếu liên quan.
- Kết quả, mức nghiêm trọng khi lỗi, người phụ trách.
- Thời gian, môi trường và liên kết bằng chứng đã kiểm soát.

### 36.2. Không lưu dữ liệu thật trong report

Không cần ảnh chụp điểm thật hoặc nội dung ticket riêng tư để minh chứng lỗi. Dùng **canary giả, ID test và metadata**. Nếu phát hiện sự cố thật ngoài dự kiến, xử lý theo quy trình Security/Privacy, không dán dữ liệu nhạy cảm vào issue tracker rộng quyền.

### 36.3. Audit ứng dụng khác với test report

Audit hoạt động thường nhằm truy vết actor/action theo chính sách vận hành. Test report chứng minh **một kiểm soát đã được thử**. Cả hai phải có mục đích, quyền truy cập và thời hạn; không tự biến thành kho dữ liệu cá nhân thứ cấp.

### 36.4. Không nhầm logging với enforcement

Có log rằng ai đó xem hồ sơ sai không có nghĩa hệ thống đã ngăn việc xem. **Quyền phải được kiểm tra trước hành động**, audit giúp phát hiện, điều tra và giải trình.

## 37. Phân loại phát hiện và ưu tiên khắc phục

Mức nghiêm trọng không chỉ dựa trên mã HTTP hoặc độ dài URL. Cần xem **tác động đối với cá nhân** và phạm vi thực tế.

### 37.1. Yếu tố đánh giá

- Lộ đọc, sửa, xóa, xuất hay thay quyền?
- Dữ liệu của bao nhiêu chủ thể có thể bị tác động?
- Có trẻ em, dữ liệu nhạy cảm, thông tin định danh hay kết quả suy diễn không?
- Có cross-tenant hoặc truy cập hàng loạt không?
- Có thể khai thác qua API phổ biến hoặc đường ít được kiểm soát?
- File/bản xuất đã được tạo và chuyển tới người nào?
- Dữ liệu sai đã lan đến BI, vendor hoặc quyết định quan trọng không?
- Khả năng phát hiện và thu hồi ra sao?
- Có biện pháp bù trừ đã được kiểm chứng không?
- Giới hạn của bằng chứng hiện có là gì?

### 37.2. Không chấm severity chỉ từ việc ID đoán được

Một ID dễ đoán **không nhất thiết** tạo lỗi nếu authorization luôn đúng. Ngược lại, ID ngẫu nhiên vẫn có thể dẫn đến truy cập vượt phạm vi khi bị lộ. Cần xem **đường thực thi và kết quả**.

### 37.3. Mức độ chưa chắc chắn

Nếu chưa biết tài nguyên nào có thể lộ, ghi **cần điều tra** thay vì mặc định không có tác động. Không mở rộng kiểm thử sang dữ liệu thật chỉ để chứng minh phạm vi; phối hợp nhóm có thẩm quyền với bằng chứng tối thiểu.

### 37.4. Quyết định tạm giảm rủi ro

Tùy hoàn cảnh có thể **tạm tắt chức năng export, giảm quyền, khóa endpoint, sửa query, vô hiệu cache/link hoặc hạn chế service token**. Không tự ngắt dịch vụ thiết yếu vượt thẩm quyền; dùng quy trình ứng phó và đánh giá tác động.

## 38. Quy trình ứng phó khi phát hiện lộ vượt phạm vi

### Bước 1 — Xác nhận phát hiện bằng dữ liệu giả nếu có thể

Kiểm tra trong môi trường được phép để tái hiện lỗi mà không truy xuất thông tin riêng tư của người thật.

### Bước 2 — Báo đúng đầu mối

Thông báo owner ứng dụng, Security/Incident Response và Privacy theo quy trình, kèm phạm vi, actor, endpoint và bằng chứng tối thiểu. Không gửi dữ liệu cá nhân toàn phần vào kênh chung.

### Bước 3 — Khoanh vùng tác động

Tìm **thời điểm, tài nguyên, người có thể truy cập, loại dữ liệu, đường export, bản cache, file, job và bên nhận** có liên quan. Không mặc định đã xảy ra tiết lộ chỉ từ khả năng kỹ thuật, nhưng cũng không kết luận “không ai dùng” nếu chưa có căn cứ.

### Bước 4 — Giảm tác động

Tùy thẩm quyền và mức rủi ro, hạn chế quyền/endpoint, vô hiệu link/file, dừng export hoặc kiểm soát cache/job. Bảo toàn bằng chứng cần thiết một cách có phân quyền.

### Bước 5 — Đánh giá privacy và nghĩa vụ

Nhóm có trách nhiệm xác định tác động đối với cá nhân, yêu cầu thông báo/báo cáo nếu có, quyền liên quan và các nghĩa vụ theo luật áp dụng. **Developer không tự kết luận không cần thông báo vì bug đã vá**.

### Bước 6 — Sửa gốc và phạm vi tương tự

Kiểm tra tất cả endpoint dùng chung repository, helper, resolver, DTO, tenant filter, cache key hoặc service account có nguy cơ tương tự. **Sửa một URL chưa chắc sửa hết một mô hình lỗi**.

### Bước 7 — Kiểm thử hồi quy và bản sao

Chạy positive/negative tests, xác minh không còn lộ qua file, export, query, cache, job và error. Xem việc xử lý dữ liệu đã bị xuất/copy theo quyết định có căn cứ.

### Bước 8 — Đóng và cải thiện hệ thống

Ghi kết luận, rủi ro còn lại, owner, chính sách/test đã được bổ sung và lịch review. Không đóng chỉ vì PR được merge; cần có **bằng chứng triển khai đúng và theo dõi sau sửa**.

### 38.1. Không dùng hoạt động điều tra để tạo rủi ro mới

Tránh dump toàn bộ dữ liệu production, chia sẻ token thật hoặc quét hàng loạt để “thử cho chắc”. Cân đối phạm vi, an toàn và quyền, dùng công cụ có thẩm quyền.

## 39. Ví dụ xuyên suốt: lỗi xuất điểm vượt lớp

**Bối cảnh giả định:** một nền tảng đào tạo phục vụ hai trường. Trong trường A, giảng viên X phụ trách lớp X; giảng viên Y phụ trách lớp Y. Endpoint báo cáo nhận course_id và class_id, sau đó trả file CSV.

### 39.1. Kỳ vọng được xác định

Giảng viên X có thể xem báo cáo tiến độ của lớp X gồm **mã học viên theo phạm vi, bài và trạng thái hoàn thành** nếu mục đích và quyền đã được đánh giá. Không được xem lớp Y, trường B hoặc những trường nhạy cảm không cần.

### 39.2. Lỗi thiết kế

UI chỉ hiển thị class_id=X trong dropdown, nhưng backend truy vấn theo class_id do client gửi mà không kiểm tra **quan hệ phân công lớp**. Vì vậy actor X có thể yêu cầu class_id=Y trong môi trường test và nhận file của Y.

### 39.3. Ma trận tái hiện an toàn

| Thử nghiệm | Actor | Target | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | Teacher X | Class X, tenant A | Cho phép đúng trường. |
| T2 | Teacher X | Class Y, tenant A | Từ chối và không tạo file. |
| T3 | Teacher X | Class Z, tenant B | Từ chối cả cross-tenant. |
| T4 | Learner A | Class X export | Không tự có quyền export hàng loạt. |
| T5 | Teacher X mất quyền lớp X | Class X export/download | Theo policy hiện hành, không cấp ngoài quyền. |
| T6 | Teacher X | Class X thêm ghi chú hỗ trợ | Chỉ các trường đã duyệt. |
| T7 | Teacher X | CSV đã hết hạn | Không còn được tải từ link hết hiệu lực. |

### 39.4. Sửa thiết kế

- Quyền export được kiểm tra tại server, theo actor, lớp/tenant và mục đích.
- Query dựng từ **scope được phép**, không từ class_id tự khai đơn lẻ.
- Data contract xác định trường xuất.
- Cơ chế job/file không ghi dữ liệu trước khi authorization đạt.
- Tệp có quyền, thời hạn và kiểm tra tại lúc tải theo chính sách.
- Audit ghi metadata cần thiết.
- Thêm negative tests và kiểm tra đường API, BI và cache.

### 39.5. Giải quyết dữ liệu đã phát sinh

Nếu bug từng chạy ở môi trường thật, việc sửa query không đủ. Cần phối hợp **đánh giá log/bản xuất/người nhận/phạm vi, nghĩa vụ và cách xử lý những bản sao** theo quy trình.

### 39.6. Bài học

Kiểm thử không chỉ hỏi “giảng viên được tải file không?”, mà hỏi: **“giảng viên nào, lớp nào, trường nào, các cột nào, với mục đích nào, ở thời điểm nào, file đi đâu và có còn quyền khi tải không?”**

## 40. Tình huống thực hành

### Tình huống A — Học viên thấy bài làm của bạn cùng lớp

Một API nhận submission_id và trả bài làm. Learner A đổi ID sang bài của learner B trong môi trường test và nhận được nội dung.

**Gợi ý:** Đây là dấu hiệu BOLA/IDOR. Kiểm tra quyền trên object, không chỉ login và việc A/B cùng lớp. Kiểm tra cả update, delete, download, cached response và lỗi tiết lộ metadata.

### Tình huống B — Giảng viên xem lớp khác cùng tenant

Teacher X chỉ phụ trách lớp X nhưng tìm thấy lớp Y trong báo cáo search.

**Gợi ý:** Tenant filter đủ để ngăn trường khác nhưng chưa giới hạn **quan hệ phân công lớp**. Test list/search/count/export, không chỉ trang điểm.

### Tình huống C — Admin của trường A sửa trường B

Admin tenant A có thể gửi request đổi vai trò cho user thuộc tenant B.

**Gợi ý:** Quyền quản trị phải có **scope tenant và resource**; cần test side effect, audit và các endpoint cấp token hoặc chuyển tenant.

### Tình huống D — Link DSAR bị chuyển tiếp

Một người nhận được đường dẫn tải bản sao cá nhân và gửi cho người khác; liên kết vẫn hoạt động dù người thứ hai không có thẩm quyền.

**Gợi ý:** Xem cơ chế xác thực người tải, TTL, phạm vi, revoke, lưu trữ và trách nhiệm cung cấp bản sao đúng người. Không dùng URL khó đoán như biện pháp duy nhất.

### Tình huống E — Cache sai người sau khi chuyển tài khoản

Hai học viên dùng cùng thiết bị; account B thấy tên và điểm gần đây của A sau login.

**Gợi ý:** Kiểm tra cache/local state key, logout invalidation, API/session context và offline restore; không chỉ sửa nhãn UI.

### Tình huống F — Export đúng lớp nhưng sai cột

Giảng viên chỉ xuất lớp mình nhưng file chứa **ghi chú hỗ trợ có thông tin sức khỏe** không cần cho quản lý học tập.

**Gợi ý:** Lỗi phạm vi theo **field/purpose**, không phải object. Dùng DTO/column allowlist, test dữ liệu giả, xem file tạm và bên nhận.

### Tình huống G — Hệ thống đổi assignment trong lúc job chạy

Giảng viên được thu hồi quyền sau khi khởi tạo export nhưng trước lúc download.

**Gợi ý:** Có khoảng TOCTOU; policy phải xác định thời điểm enforcement. Test job, download link, token, file storage và các bản đã phát sinh.

### Tình huống H — Batch có 90 object đúng quyền và 10 object sai

API batch chỉ kiểm tra quyền trên record đầu và xử lý toàn bộ 100 object.

**Gợi ý:** Phải kiểm tra mọi object hoặc dùng truy vấn có scope chính xác; xác định chính sách **all-or-nothing hay partial**, test side effects cho 10 object ngoài quyền.

### Tình huống I — Người đại diện chỉ có quyền xem nhưng xóa được

Một đại diện có scope chỉ nhận bản sao chứng chỉ nhưng UI cho phép gọi endpoint xóa tài khoản.

**Gợi ý:** Tách action-specific permission, thời hạn và người được đại diện. Kiểm thử cả việc API nền có tạo job xóa không.

### Tình huống J — Search API rò tên học viên trường khác

Autocomplete cho phép gõ tiền tố tên và trả kết quả đa tenant.

**Gợi ý:** Search/index cần policy theo tenant, trường, mục đích và quyền; không chỉ lọc ở UI.

### Tình huống K — Notebook được cấp quyền rộng

Nhà phân tích chỉ cần số hoàn thành theo khóa nhưng có quyền đọc toàn bộ bài làm và ghi chú hỗ trợ.

**Gợi ý:** Đây là khoảng trống minimization và access control trong BI. Tạo view/tập thống kê theo mục đích, review quyền và artifact export.

### Tình huống L — Job rút consent vẫn gửi sự kiện

Người dùng rút lại lựa chọn với một mục đích tùy chọn, nhưng queue tiếp tục phát những event ngoài điều kiện được phép.

**Gợi ý:** Kiểm tra mục đích/căn cứ thực sự, enforcement ở producer và consumer, trạng thái hiện hành, retry và những dữ liệu đã chuyển. Không áp nhầm rút consent cho mục đích khác.

## 41. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao token đăng nhập hợp lệ chưa đủ để quyết định quyền đọc một bài làm?

*Gợi ý:* Phải kiểm tra actor có quyền với đối tượng, khóa/lớp, action và ngữ cảnh.

**Câu 2.** Sự khác nhau giữa vượt quyền ngang và vượt quyền dọc?

*Gợi ý:* Cùng vai trò nhưng truy cập tài nguyên người khác so với dùng chức năng vai trò cao hơn.

**Câu 3.** Thay ID tuần tự bằng UUID đã khắc phục mọi IDOR chưa?

*Gợi ý:* Chưa; ID có thể bị lộ và authorization vẫn phải kiểm tra.

**Câu 4.** Nếu teacher X không thể đọc class Y qua UI, có thể kết luận policy đạt không?

*Gợi ý:* Chưa; cần kiểm tra API, search, export, cache và job tại server.

**Câu 5.** Tại sao test 403 chưa đủ cho thao tác sửa/xóa?

*Gợi ý:* Có thể xuất hiện side effects đã ghi vào DB/queue trước khi trả lỗi.

**Câu 6.** Field-level scope khác row-level scope thế nào?

*Gợi ý:* Giới hạn cột/thuộc tính so với giới hạn bản ghi/tài nguyên.

**Câu 7.** Tenant filter có tự bảo vệ mọi lớp trong cùng một tenant không?

*Gợi ý:* Không; cần quan hệ và quyền tài nguyên bên trong tenant.

**Câu 8.** Vì sao cache có thể làm lộ dữ liệu dù API đã kiểm tra quyền?

*Gợi ý:* Cache key, vòng đời và invalidation có thể bỏ context user/tenant/quyền hiện hành.

**Câu 9.** Quyền của người đại diện có được coi là vĩnh viễn và toàn phần không?

*Gợi ý:* Không; phụ thuộc thẩm quyền, hành động, phạm vi và thời hạn.

**Câu 10.** Bằng chứng tốt của negative-path test gồm gì?

*Gợi ý:* Actor/resource giả, expected policy, response không lộ dữ liệu, không side effects và audit tối thiểu.

**Câu 11.** Vì sao dữ liệu đã export cần kiểm soát riêng?

*Gợi ý:* Tệp có thể được copy/chuyển tiếp và không tự theo quyền, retention, xóa của nguồn.

**Câu 12.** Khi phát hiện lỗi truy cập chéo tenant, chỉ sửa endpoint đã thấy có đủ không?

*Gợi ý:* Cần điều tra cùng pattern ở các điểm truy cập, phạm vi ảnh hưởng, bản xuất và xử lý sự cố.

## 42. Checklist dành cho Product, Engineering và QA

### 42.1. Policy và mô hình quyền

- [ ] Có mô tả rõ actor, action, resource, tenant, class, owner và thời hạn.
- [ ] Quyền theo vai trò không được mặc định bao phủ mọi tài nguyên.
- [ ] Có kiểm soát theo hàng/cột và mục đích khi phù hợp.
- [ ] Quyền view, update, delete, export và admin được phân biệt.
- [ ] Đại diện/ủy quyền có phạm vi, thời hạn và người thực hiện thật.
- [ ] Có chính sách cho quyền tạm thời, break-glass và thu hồi.
- [ ] Những điều kiện pháp lý/mục đích chưa được đánh giá không bị giả định là approved.

### 42.2. Dữ liệu kiểm thử và bảo mật test

- [ ] Tài khoản, tenant, lớp, bài làm và trường test đều là **dữ liệu giả**.
- [ ] Có actor cùng vai trò nhưng khác object, khác lớp, khác tenant.
- [ ] Có tài nguyên chứa marker giả để phát hiện rò ngoài scope.
- [ ] Không dùng token, ảnh, giấy tờ, email hoặc hồ sơ thật của người khác.
- [ ] Test nằm trong môi trường/phạm vi đã được cấp phép.
- [ ] Không quét hàng loạt trên production hoặc gây tải mất kiểm soát.
- [ ] Bằng chứng test tránh sao chép raw payload nhạy cảm.

### 42.3. API và dữ liệu

- [ ] Backend kiểm tra policy, không chỉ ẩn UI.
- [ ] ID/role/tenant do client gửi không tự là nguồn cấp quyền.
- [ ] Test BOLA/IDOR cho read, update, delete, approve và export.
- [ ] Test BFLA cho chức năng admin, bulk và thay vai trò.
- [ ] Query/JOIN áp dụng tenant/resource scope đúng.
- [ ] List/search/pagination/count/aggregate không lộ ngoài quyền.
- [ ] GraphQL/nested fields và response DTO không trả trường thừa.
- [ ] Các object trong batch đều được kiểm tra phạm vi theo chính sách.
- [ ] Dữ liệu suy diễn, log và dữ liệu người thứ ba được xem xét.
- [ ] Trường mới không tự xuất hiện qua SELECT * hoặc serialization.

### 42.4. File, cache và job

- [ ] Export được kiểm soát trước khi tạo file.
- [ ] File chỉ có trường/hàng và người nhận được duyệt.
- [ ] Link download, object storage, CDN có permission/expiry phù hợp.
- [ ] Tệp tạm, job lỗi, preview và retry không làm lộ dữ liệu.
- [ ] Cache key và invalidation tôn trọng actor/tenant/quyền.
- [ ] Không lẫn dữ liệu khi logout/login bằng tài khoản khác.
- [ ] Job nền/service token có đúng scope và xử lý thay đổi quyền.
- [ ] Backfill, event replay và restore không tái xử lý dữ liệu trái điều kiện.
- [ ] BI, SQL, notebook và đường tích hợp không bỏ qua policy.

### 42.5. Kết quả và vận hành

- [ ] Mỗi quyền quan trọng có positive/negative tests.
- [ ] Deny không trả dữ liệu, không tạo side effects ngoài scope.
- [ ] Status lỗi không lộ tên/thông tin của tài nguyên bị từ chối.
- [ ] Có test thu hồi quyền, hết hạn đại diện, token cũ và TOCTOU.
- [ ] Audit ghi actor/action/tài nguyên theo metadata tối thiểu.
- [ ] Có owner sửa lỗi, regression test và điều kiện ngăn release nếu cần.
- [ ] Có runbook báo Security/Privacy khi lộ dữ liệu vượt phạm vi.
- [ ] Đã xem tác động tới quyền truy cập, đính chính, xóa và lựa chọn.
- [ ] Có kiểm tra dữ liệu đã rời nguồn, file và người nhận sau sự cố.
- [ ] Không tuyên bố “tuân thủ privacy” chỉ vì một lớp test authorization đạt.

## 43. Tổng kết

**Kiểm thử truy cập vượt phạm vi** trả lời câu hỏi: **một actor đã được xác thực có thể truy cập, thay đổi, xuất hoặc xử lý dữ liệu ngoài những tài nguyên và hành động mà họ thực sự được cho phép hay không?**

Muốn kiểm thử đầy đủ, phải hiểu **ranh giới theo chủ thể, vai trò, quan hệ, lớp, tenant, mục đích, trường, người nhận và thời gian**. Các rủi ro không chỉ nằm ở IDOR/BOLA hay admin API, mà còn ở **search, GraphQL, export, file, cache, BI, job, token, đại diện và DSAR**. Mọi kiểm thử từ chối phải xem **không rò dữ liệu và không có tác động ngoài quyền**, trong khi kiểm thử cho phép cần chứng minh chức năng hợp lệ vẫn hoạt động đúng phạm vi.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, hoạt động này là một phần của **Privacy by Design** trong toàn bộ vòng đời dữ liệu cá nhân: thu đúng mục đích, chia sẻ ít nhất cần thiết, minh bạch với người dùng, bảo đảm quyền chủ thể, giới hạn bản xuất, lưu giữ/xóa và đánh giá rủi ro khi thay đổi.

**Kết luận quan trọng:** Một hệ thống có kiểm soát truy cập đáng tin cậy khi **quyền được định nghĩa rõ, thực thi ở mọi điểm dữ liệu, kiểm thử bằng các tình huống cho phép/từ chối có dữ liệu giả, và có bằng chứng rằng người dùng hoặc tác vụ không thể nhìn thấy hay tác động lên dữ liệu vượt phạm vi được duyệt**.
