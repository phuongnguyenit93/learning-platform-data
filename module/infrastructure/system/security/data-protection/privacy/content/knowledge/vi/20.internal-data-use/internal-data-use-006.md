# Truy cập tạm thời và quyền khẩn cấp

Một nền tảng học tập gặp lỗi khiến nhiều người học không thể mở bài kiểm tra. Nhân viên trực vận hành cần kiểm tra một số bản ghi tiến độ và log lỗi trong cơ sở dữ liệu production. Tài khoản thông thường chỉ có quyền xem chỉ số tổng hợp; người trực đề nghị cấp quyền quản trị toàn bộ database trong một tuần “để xử lý cho nhanh”. Một đồng nghiệp đề xuất dùng tài khoản quản trị chung được cất từ trước. Tình huống càng khó nếu hệ thống quản lý danh tính tập trung đang gặp sự cố, còn dữ liệu liên quan có thể bao gồm bài làm, thông tin nhân viên hoặc dữ liệu của trẻ em.

Tổ chức cần khôi phục dịch vụ nhanh nhưng không được biến nhu cầu sửa lỗi thành **quyền truy cập vô hạn vào dữ liệu cá nhân**. Giải pháp không chỉ là “cho quyền” hoặc “từ chối quyền”, mà là thiết kế cơ chế **truy cập tạm thời** (*time-bound / just-in-time access*) và **quyền khẩn cấp** (*emergency access / break-glass*) có phạm vi, căn cứ, người chịu trách nhiệm, thời hạn, giám sát và kết thúc rõ ràng.

Bài học thuộc chương **Sử dụng dữ liệu nội bộ** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung kết nối việc kiểm soát ai được dùng dữ liệu với toàn bộ vòng đời quyền riêng tư: giới hạn mục đích, tối thiểu hóa dữ liệu, minh bạch, căn cứ xử lý, quyền của chủ thể, *Privacy by Design*, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động.

> **Giới hạn pháp lý:** Quyền truy cập kỹ thuật, sự cho phép của quản lý và tình trạng khẩn cấp **không tự tạo ra căn cứ pháp lý** để xử lý mọi dữ liệu cá nhân. Quy định về vai trò các bên, mục đích sử dụng, dữ liệu nhạy cảm, trẻ em, người lao động, nghĩa vụ bảo mật, lưu log, thông báo và sự cố khác nhau theo pháp luật và hợp đồng áp dụng. Các mốc, quy tắc phê duyệt và cấu hình trong ví dụ là **mẫu quản trị kỹ thuật**, không phải ngưỡng hoặc miễn trừ pháp lý chung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền truy cập thường trực, tạm thời, theo nhiệm vụ và cơ chế **break-glass** thực sự dùng cho tình huống khẩn cấp.
2. Giải thích tại sao **được cấp quyền hệ thống** không đồng nghĩa **được phép sử dụng dữ liệu cho mọi mục đích**.
3. Xác định phạm vi quyền tối thiểu theo dữ liệu, môi trường, hành động, mục đích, thời gian và người thực hiện.
4. Thiết kế quy trình yêu cầu–thẩm định–phê duyệt–kích hoạt–giám sát–thu hồi–hậu kiểm với bằng chứng phù hợp.
5. Xử lý trường hợp hệ thống IAM/PAM hoặc người phê duyệt thông thường không sẵn sàng mà vẫn giữ kiểm soát trách nhiệm giải trình.
6. Thiết kế cơ chế thu hồi và kiểm tra tại thời điểm thực thi để tránh session, token, job và credential tồn tại quá hạn.
7. Quản lý rủi ro từ xuất dữ liệu, chia sẻ nội bộ, bên cung cấp hỗ trợ, log, bản sao, dữ liệu suy luận và quyền chủ thể.
8. Đặt chỉ số, cảnh báo và bộ kiểm thử cho cơ chế truy cập tạm và khẩn cấp.
9. Áp dụng phương pháp trong tình huống khôi phục nền tảng học tập khi có dữ liệu cá nhân.

## 2. Định nghĩa và các khái niệm cần phân biệt

### 2.1. Quyền thường trực (*standing access*)

Là quyền được duy trì trong thời gian dài vì nhiệm vụ thường xuyên. Ví dụ, nhân viên hỗ trợ có thể xem thông tin trạng thái tài khoản **đúng phạm vi cần cho xử lý hỗ trợ**.

Quyền thường trực **không có nghĩa quyền không giới hạn**. Nó vẫn cần phạm vi, mục đích, kiểm tra định kỳ, cơ chế thu hồi khi đổi vai trò và ngăn sử dụng ngoài chức năng.

### 2.2. Truy cập tạm thời (*temporary access*)

Là quyền cấp **có thời hạn** cho một công việc cụ thể: điều tra ticket, migration, xác minh sai lệch, kiểm thử khôi phục hoặc hỗ trợ nhà cung cấp. Khi hết hạn hoặc hoàn thành công việc, quyền phải được thu hồi và phiên truy cập liên quan được xử lý theo thiết kế.

Ví dụ: kỹ sư được xem các trường log tối thiểu của một dịch vụ trong một cửa sổ công việc, thay vì được truy cập toàn bộ cơ sở dữ liệu nhiều ngày.

### 2.3. Just-in-time (JIT) access

**JIT** là mô hình quyền chỉ được kích hoạt **khi phát sinh nhu cầu đã được đánh giá** và tự kết thúc theo điều kiện. Có thể phối hợp với *privileged access management* (PAM) hoặc *privileged identity management* (PIM).

JIT không nhất thiết chỉ dùng cho tình huống khẩn cấp. Nó cũng hữu ích với thao tác bảo trì thường kỳ đã được phê duyệt trước nhưng không cần giữ quyền quản trị liên tục.

### 2.4. Quyền khẩn cấp (*break-glass*)

**Break-glass** là đường truy cập dự phòng cho tình huống nghiêm trọng, ví dụ hệ thống xác thực thông thường hoặc một đường quản trị quan trọng không hoạt động và tổ chức cần khôi phục hoạt động, hạn chế tổn hại hoặc xử lý sự cố.

Nó phải **được thiết kế và kiểm thử từ trước**, có điều kiện kích hoạt, cách xác minh người thực hiện, giới hạn quyền trong khả năng thực tế, nhật ký và hậu kiểm. “Dự án sắp tới hạn” không tự trở thành tình huống break-glass.

### 2.5. Phân biệt theo mục đích và cơ chế

| Loại truy cập | Khi nào phù hợp? | Phê duyệt / kích hoạt | Vòng đời |
| --- | --- | --- | --- |
| Quyền thường trực | Nhiệm vụ lặp lại thực sự cần một tập dữ liệu giới hạn. | Theo vai trò và kiểm tra định kỳ. | Thu hồi khi đổi vai trò, kết thúc công việc hoặc thay chính sách. |
| Quyền tạm thời | Công việc dự kiến hoặc có thể lên kế hoạch, cần quyền ngoài thường lệ. | Yêu cầu cụ thể, xét scope, owner và thời hạn. | Cấp–theo dõi–thu hồi–kiểm chứng. |
| JIT đặc quyền | Cần thao tác có quyền cao nhưng không cần duy trì thường trực. | Kích hoạt theo cơ chế đã thiết kế; có thể yêu cầu phê duyệt. | Chỉ mở khi làm việc, tự đóng và hậu kiểm phù hợp. |
| Break-glass | Tình huống khẩn nghiêm trọng, kênh thông thường không đáp ứng kịp hoặc không sẵn sàng. | Theo thủ tục khẩn cấp được chuẩn bị; kiểm soát thay thế phù hợp. | Kích hoạt ngắn, giám sát cao, thu hồi và hậu kiểm. |
| Truy cập của nhà cung cấp | Bên nhận hỗ trợ một nhiệm vụ đã xác định. | Kiểm tra vai trò/hợp đồng, chủ hệ thống và giới hạn. | Có điểm bắt đầu, hạn, kiểm soát phiên và kết thúc. |
| Tài khoản dịch vụ | Hệ thống hoặc job xử lý dữ liệu theo chức năng tự động. | Danh tính máy, chính sách chức năng và secret. | Không dùng break-glass của con người để thay cơ chế máy. |

Một quyền có thể vừa là **tạm thời** vừa là **đặc quyền**, nhưng không phải mọi quyền tạm đều là quyền khẩn cấp.

## 3. Rủi ro quyền riêng tư của quyền truy cập nội bộ

Bảo mật thường hỏi: **“Người này có được xác thực và có quyền đọc hệ thống không?”** Quyền riêng tư còn hỏi: **“Họ cần dữ liệu nào để thực hiện mục đích gì, và việc dùng dữ liệu đó có phù hợp không?”**

### 3.1. Truy cập hợp lệ về kỹ thuật vẫn có thể sai mục đích

Một nhân viên có quyền chạy truy vấn trên kho phân tích có thể đọc lịch sử học tập để xử lý lỗi. Nhưng cùng quyền đó không tự cho phép nhân viên xây bảng xếp hạng đồng nghiệp hoặc chia sẻ danh sách điểm thấp cho quản lý không liên quan.

**RBAC hoặc tài khoản admin không phải một cơ sở xử lý dữ liệu cá nhân.**

### 3.2. Năm dạng mất kiểm soát điển hình

- **Scope quá rộng:** cấp quyền toàn bộ database thay vì vài trường hoặc bản ghi.
- **Thời gian quá dài:** quyền “tạm” kéo dài nhiều tháng hoặc bị gia hạn tự động.
- **Mục đích trôi dạt:** dùng dữ liệu có được khi debug cho phân tích hoặc tuyển dụng.
- **Bản sao không kiểm soát:** xuất CSV, chụp màn hình, ghi request body vào chat/ticket.
- **Không truy vết được:** dùng tài khoản chung hoặc bỏ qua ghi nhận người thực hiện.

### 3.3. Hậu quả với chủ thể dữ liệu

| Tình huống | Hậu quả có thể xảy ra |
| --- | --- |
| Kỹ sư xem bài tập cá nhân không liên quan lỗi. | Mất tính riêng tư, cảm giác bị giám sát, thông tin nhạy cảm có thể bị tiếp xúc ngoài nhu cầu. |
| Admin xuất toàn bộ dữ liệu học viên để “phòng khi cần”. | Tăng bản sao, nguy cơ dùng tiếp ngoài mục đích và khó thực hiện quyền xóa. |
| Tài khoản break-glass không có cá nhân chịu trách nhiệm. | Khó xác định người đã truy cập, khắc phục sai phạm hoặc cung cấp thông tin chính xác khi cần. |
| Quyền tiếp tục hoạt động sau hết hạn. | Bề mặt truy cập lớn hơn dự định, nguy cơ sử dụng dữ liệu quá lâu. |
| Log chứa nguyên dữ liệu bài học để ghi hoạt động người xử lý. | Tạo thêm bản sao dữ liệu cá nhân với thời hạn và bên nhận mới. |
| Nhà cung cấp được cấp quyền support toàn bộ môi trường. | Bên ngoài có thể tiếp xúc nhiều dữ liệu hơn phạm vi hợp đồng và mục đích hỗ trợ. |

Một hệ thống có thể không bị tấn công mạng nhưng vẫn gây **rủi ro privacy** vì quyền nội bộ không được giới hạn và giám sát đúng.

## 4. Nguyên tắc thiết kế quyền truy cập tạm

### 4.1. Cấp ít quyền nhất (*least privilege*)

Chỉ cấp các quyền thực sự cần: xem metadata, truy vấn giới hạn, chạy một tác vụ, sửa một bản ghi trong phạm vi, hay khởi động lại dịch vụ. Đừng cấp `database_owner` nếu nhu cầu chỉ là đọc một kết quả tổng hợp.

### 4.2. Cấp đúng lúc và hết hạn thực sự

Hạn quyền cần xuất phát từ công việc, không phải “cứ cấp một tháng cho tiện”. Có thể chọn một cửa sổ đủ thực thi và dự phòng hợp lý, nhưng **mốc cụ thể trong ví dụ là chính sách nội bộ**, không phải yêu cầu pháp luật chung.

### 4.3. Gắn với người chịu trách nhiệm

Một phiên đặc quyền phải có **định danh người thực hiện hoặc cơ chế quy thuộc có thể kiểm chứng**. Một tài khoản kỹ thuật chung có thể tồn tại trong kiến trúc dự phòng, nhưng phải có cách quản lý người sử dụng, giữ an toàn thông tin truy cập, ghi nhật ký và truy vết sau sự kiện.

### 4.4. Gắn với mục đích đã xác định

Ghi mã ticket, sự cố, maintenance, quyền của chủ thể hoặc nghiệp vụ tương ứng. Một ticket **không tự cho phép xem mọi dữ liệu**; cần kiểm tra mục đích và dữ liệu thực sự liên quan.

### 4.5. Giảm dữ liệu trước khi nâng quyền

Có thể giải quyết bằng:

- Dashboard tổng hợp thay vì bảng chi tiết.
- Log đã che trường nhạy cảm thay vì bản ghi đầy đủ.
- Tài khoản test và dữ liệu giả thay vì production.
- Truy vấn theo đối tượng cụ thể thay vì xuất toàn bộ dataset.
- Công cụ hỗ trợ hiển thị một số trạng thái đã lọc.
- Một thao tác khôi phục tự động thay vì shell quản trị.

**Biện pháp tốt nhất đôi khi là không cần truy cập dữ liệu cá nhân.**

### 4.6. Đo được và thu hồi được

Mọi quyền tạm cần có trạng thái, thời hạn, người sở hữu, sự kiện cấp/thu hồi và kết quả hậu kiểm. Không nên phụ thuộc vào trí nhớ của một nhân viên để gỡ quyền khi dự án kết thúc.

## 5. Thiết kế yêu cầu truy cập: ai, làm gì, vì sao, khi nào?

### 5.1. Hồ sơ yêu cầu tối thiểu

| Trường | Mục tiêu |
| --- | --- |
| `access_request_id` | Mã yêu cầu ổn định, liên kết lịch sử. |
| `requester_id` | Người thực hiện được xác thực hoặc định danh bên cung cấp hỗ trợ. |
| `business_justification` | Mô tả việc cần làm, không chỉ “để debug”. |
| `purpose_id` và `ticket_ref` | Mục đích, ticket/sự cố có thể truy vết. |
| `resource_scope` | Hệ thống, môi trường, bộ dữ liệu, đối tượng. |
| `allowed_actions` | Chỉ đọc, chạy thao tác quản trị được xác định, sửa/xóa có kiểm soát. |
| `data_categories` | Những loại dữ liệu cá nhân có thể tiếp xúc. |
| `start_at` / `expires_at` | Cửa sổ truy cập đề xuất, có múi giờ. |
| `approver_ref` | Người có quyền phê duyệt theo phân cấp. |
| `risk_flags` | Dữ liệu nhạy cảm, trẻ em, môi trường production, nhà cung cấp, quyền ghi/xóa. |
| `compensating_controls` | Những biện pháp hạn chế và giám sát bổ sung. |
| `closure_requirements` | Bằng chứng thu hồi, kiểm tra việc xuất dữ liệu và phần còn tồn. |

Không lưu nguyên nội dung hồ sơ người học hoặc bản sao tài liệu nhạy cảm vào ticket phê duyệt khi có thể dùng **tham chiếu an toàn**.

### 5.2. Yêu cầu chưa đủ cụ thể

> “Xin quyền admin vào hệ thống học để sửa lỗi trong khoảng thời gian cần thiết.”

Không rõ:

- Lỗi nào, dữ liệu nào, môi trường nào?
- Cần đọc hay chỉnh sửa?
- Có phương án ít quyền hơn không?
- Ai chấp thuận, thời gian nào?
- Có dữ liệu người khác hoặc dữ liệu đặc biệt nhạy cảm không?

**Yêu cầu mơ hồ cần được thu hẹp**, không mặc định cấp quyền cao nhất.

### 5.3. Yêu cầu rõ hơn

> “Trong đợt khắc phục lỗi hiển thị tiến độ của ticket INC-DEMO-014, cần xem mã lỗi và trạng thái đồng bộ của các tài khoản thử nghiệm hoặc nhóm bản ghi đã được xác định. Chỉ đọc, không xuất danh sách, trong cửa sổ đã phê duyệt; nếu cần dữ liệu thật ngoài phạm vi thì tạo yêu cầu bổ sung.”

Phương án này vẫn cần **xác minh điều kiện xử lý dữ liệu và quyền thực tế**, nhưng tạo cơ sở rõ ràng để giảm scope.

## 6. Sàng lọc mục đích và điều kiện pháp lý

Một người được giao xử lý sự cố không đồng nghĩa được phép xử lý mọi thông tin trong database. Quyền kỹ thuật phải nằm trong **phạm vi xử lý hợp lệ của tổ chức**.

### 6.1. Những câu hỏi cần hỏi trước khi cấp quyền

1. Mục đích được xác định có liên quan đến hoạt động xử lý hiện có không?
2. Dữ liệu nào thực sự cần cho thao tác và dữ liệu nào chỉ tình cờ nằm cùng bảng?
3. Căn cứ và nghĩa vụ xử lý theo luật áp dụng đã được đánh giá chưa?
4. Có dữ liệu của trẻ em, nhân viên, dữ liệu nhạy cảm hoặc người thứ ba không?
5. Nếu có bên ngoài hỗ trợ, họ thuộc vai trò nào và giới hạn hợp đồng ra sao?
6. Thông báo và khả năng thực hiện quyền của chủ thể có bị ảnh hưởng không?
7. Có cách dùng ít dữ liệu hơn hoặc thao tác gián tiếp không?
8. Có cần PIA/DPIA hoặc đánh giá thay đổi khi mức tác động tăng không?
9. Dữ liệu được đọc có phải đang trong trạng thái hạn chế, giữ chứng cứ hoặc đã có quyết định xóa không?
10. Có cần chuyển đánh giá pháp lý/compliance trước khi triển khai không?

### 6.2. Khẩn cấp không phải một căn cứ xử lý chung

Một số khung pháp luật có điều kiện xử lý riêng trong hoàn cảnh khẩn cấp được xác định cụ thể. Nhưng **“chúng tôi cần sửa hệ thống ngay” không tự chứng minh đáp ứng các điều kiện đó**.

Đối với khôi phục nền tảng học tập, thường cần đánh giá mục đích vận hành/an ninh và phạm vi dữ liệu theo quy tắc áp dụng. Không được tự tuyên bố tất cả dữ liệu nhạy cảm, quyền riêng tư hoặc nghĩa vụ hợp đồng được miễn.

### 6.3. Không sử dụng quyền kỹ thuật để vượt quyền của chủ thể

Nếu người dùng đã thực hiện lựa chọn hoặc quyền hợp lệ khiến một luồng xử lý phải dừng, tài khoản đặc quyền **không được coi là đường vòng** để khởi động lại luồng đó cho mục đích cũ.

Một bản ghi được giữ hạn chế vì lý do pháp lý không mặc nhiên được dùng trong phân tích hay marketing. Việc kiểm tra/xử lý nó phải nằm trong **đúng mục đích được phép**.

## 7. Quyền tối thiểu ở nhiều lớp

### 7.1. Tài nguyên, hành động và ngữ cảnh

Có thể định nghĩa scope theo nhiều chiều:

| Chiều | Ví dụ giới hạn |
| --- | --- |
| **Môi trường** | Production chỉ với một dịch vụ, không tự mở mọi hệ thống. |
| **Tài nguyên** | Bảng tiến độ của dịch vụ học, không phải toàn database. |
| **Dữ liệu** | Trường trạng thái và timestamp; che email và nội dung bài làm. |
| **Đối tượng** | Tập bản ghi liên quan ticket hoặc ID đã được xác định. |
| **Hành động** | Chỉ đọc, không export, không sửa, không xem secret. |
| **Mục đích** | Chẩn đoán sự cố đã xác định, không dùng cho báo cáo HR. |
| **Thời gian** | Cửa sổ đã duyệt, tự hết hạn và giới hạn phiên. |
| **Danh tính** | Một người xác thực, thiết bị/kênh quản trị được phép. |
| **Bên nhận** | Không tự chia sẻ lại với nhóm khác, vendor hoặc công cụ AI. |

**Least privilege** không chỉ là chọn role nhỏ hơn. Nếu role có thể đọc toàn bộ bài làm trong khi nhiệm vụ cần một mã lỗi, vẫn có thể quá rộng.

### 7.2. RBAC, ABAC và purpose-bound access

- **RBAC:** cấp theo vai trò như support, SRE, incident commander. Hữu ích nhưng không đủ mô tả mọi phạm vi.
- **ABAC:** quyết định theo thuộc tính người dùng, tài nguyên, thời gian, tình huống, mức nhạy cảm hoặc môi trường.
- **Purpose-bound access:** ràng buộc hoạt động với mục đích xử lý được xác định và điều kiện tương ứng.
- **PAM/PIM:** kiểm soát việc kích hoạt danh tính đặc quyền, phiên, credential hoặc quyền quản trị.

Có thể kết hợp nhiều cơ chế. **Ghi `purpose_id` trên request không có tác dụng nếu backend bỏ qua hoặc người dùng tự điền mục đích giả**.

### 7.3. Dữ liệu nhạy cảm và cột thông tin

Không nên chỉ tạo một role `read_all` cho mọi chuyên viên hỗ trợ. Có thể cần các cách giảm tiếp xúc:

- **Column masking:** che trường không cần.
- **Row filtering:** chỉ các đối tượng liên quan.
- **Proxy hoặc truy vấn mẫu:** cung cấp thao tác được kiểm soát thay vì SQL tùy ý.
- **Approval riêng cho export:** việc tải hàng loạt cần điều kiện khác việc xem một bản ghi.
- **Read-only replica có giới hạn:** chỉ nếu nội dung và vòng đời replica được quản trị.
- **Audit truy vấn nhạy cảm:** ghi metadata phù hợp mà không lưu toàn bộ kết quả.

### 7.4. Quyền đọc, sửa và xóa không nên gộp

Truy cập để **xem** dữ liệu khác quyền **điều chỉnh** tiến độ hoặc **xóa** hồ sơ học tập. Một lỗi có thể được chẩn đoán chỉ bằng dữ liệu tổng hợp, trong khi sửa trạng thái thật cần kiểm tra thay đổi, rollback và thông báo phù hợp.

**Không tăng lên quyền ghi/xóa chỉ vì quyền đọc đang được cấp tạm.**

## 8. Quy trình cấp quyền tạm thời theo nhiệm vụ

Một quy trình quản trị có thể dùng các bước:

~~~mermaid
flowchart TD
    A["Phát sinh nhiệm vụ cụ thể"] --> B["Thử phương án không cần dữ liệu hoặc ít quyền"]
    B --> C{"Cần thêm quyền?"}
    C -- "Không" --> D["Thực hiện theo quyền thông thường"]
    C -- "Có" --> E["Nộp ticket: mục đích, scope, hành động, thời hạn"]
    E --> F["Owner và Privacy/Security đánh giá khi cần"]
    F --> G{"Phù hợp điều kiện và phạm vi?"}
    G -- "Chưa" --> H["Thu hẹp, bổ sung, hoặc từ chối"]
    H --> E
    G -- "Có" --> I["Người có thẩm quyền phê duyệt"]
    I --> J["Kích hoạt JIT với hạn và policy"]
    J --> K["Thực hiện qua kênh kiểm soát, ghi nhận"]
    K --> L["Kết thúc sớm hoặc hết hạn"]
    L --> M["Thu hồi role, token, session, job khi cần"]
    M --> N["Kiểm chứng và review kết quả, dữ liệu đã xuất"]
    N --> O["Đóng ticket, lưu bằng chứng tối thiểu"]
~~~

Quy trình không phải công thức pháp lý. Các điểm chuyển chuyên trách và người phê duyệt cần phù hợp mức rủi ro, vai trò và cấu trúc tổ chức.

### 8.1. Các trạng thái công việc nên có

| Trạng thái | Nghĩa |
| --- | --- |
| `draft` | Chưa đủ thông tin. |
| `submitted` | Đã nộp, chờ đánh giá. |
| `scope_review` | Đang thu hẹp dữ liệu, quyền và mục đích. |
| `approval_pending` | Chờ người có thẩm quyền. |
| `approved_not_active` | Đủ điều kiện phê duyệt nhưng chưa tới cửa sổ hoặc chưa kích hoạt. |
| `active` | Quyền tạm đang có hiệu lực theo policy. |
| `suspended` | Tạm dừng vì thay điều kiện hoặc rủi ro. |
| `expired` | Đã qua mốc hiệu lực; phải kiểm chứng quyền đã mất tác dụng. |
| `revoked` | Bị thu hồi trước hạn. |
| `closure_review` | Đang kiểm tra phiên, bản xuất, công việc còn lại. |
| `closed` | Có kết quả và bằng chứng hoàn tất. |

**“Đã hết hạn trên ticket” không đồng nghĩa role, session và credential thực tế đã bị vô hiệu hóa.**

### 8.2. Phê duyệt có điều kiện

Một yêu cầu có thể được chấp thuận **chỉ nếu** công cụ ghi audit hoạt động, kho dữ liệu đã lọc trường và người thực hiện hoàn thành xác thực phù hợp.

Không cấp quyền trước rồi bổ sung kiểm soát sau khi sự kiện kết thúc. Nếu không thể đáp ứng điều kiện, cần đánh giá phương án khác hoặc từ chối theo quy trình.

## 9. Phê duyệt: phân tách trách nhiệm và tránh “tự cấp quyền”

### 9.1. Những vai trò thường tham gia

- **Requester:** mô tả công việc và phạm vi.
- **Business or incident owner:** xác nhận nhu cầu và mức độ khẩn cấp.
- **Data/system owner:** xác nhận tài sản và mức truy cập phù hợp.
- **Security/IAM/PAM:** thiết kế cơ chế kích hoạt, bảo vệ credential và thu hồi.
- **Privacy/Legal/Compliance:** đánh giá vấn đề pháp lý, phạm vi dữ liệu, ngoại lệ và bằng chứng khi cần.
- **Authorized approver:** ra quyết định trong phân cấp.
- **Independent reviewer:** kiểm tra sau, nhất là trường hợp đặc quyền cao hoặc khẩn cấp.

Không bắt mọi yêu cầu đơn giản đi qua cùng số cấp duyệt, nhưng **người xin không nên tự mặc định quyền phê duyệt cho chính rủi ro của mình**.

### 9.2. Hai người kiểm tra trong tình huống nhạy cảm

Với thao tác có thể xuất số lượng lớn dữ liệu, đổi quyền quản trị hoặc tác động đến tính toàn vẹn, có thể áp dụng **dual control/four-eyes** khi phù hợp.

Đây là biện pháp nội bộ, không phải quy tắc pháp lý chung. Khi cần ứng phó khẩn cấp mà người thứ hai không liên lạc được, tổ chức phải có **phương án thay thế đã thiết kế và hậu kiểm**, thay vì phát sinh cách vượt kiểm soát tùy ý.

### 9.3. Hạn chế xung đột lợi ích

Người đang bị điều tra về một truy vấn bất thường không nên tự phê duyệt việc xóa audit log liên quan. Một nhân viên sản phẩm không nên dùng quyền cấp dữ liệu để truy cập hồ sơ của đồng nghiệp vì tò mò.

Quy trình cần cơ chế **phân tách vai trò, giám sát và chuyển cấp** cho trường hợp xung đột.

## 10. Thiết kế break-glass trước khi xảy ra sự cố

**Break-glass** cần là một phần của khả năng phục hồi, không phải “bí quyết truyền tay” của một nhóm quản trị.

### 10.1. Những trường hợp có thể kích hoạt

Tùy tổ chức, ví dụ:

- Hệ thống danh tính thông thường không thể cấp quyền để khôi phục dịch vụ thiết yếu.
- Đường quản trị chính gặp lỗi khi cần cô lập tác nhân gây hại hoặc khôi phục thành phần quan trọng.
- Người có quyền khôi phục chính không thể truy cập trong tình huống nghiêm trọng đã được xác định.
- Cần thao tác cấp cứu hệ thống nhằm ngăn tổn hại đang xảy ra, với điều kiện được phép và phạm vi kỹ thuật phù hợp.

**Không nên** dùng break-glass chỉ vì người quản lý đang bận, yêu cầu thiếu ticket hoặc dự án muốn tránh quy trình bình thường.

### 10.2. Cơ chế dự phòng phải thật sự độc lập

Nếu tài khoản break-glass chỉ có thể đăng nhập thông qua **chính hệ thống IAM/SSO đang lỗi**, nó có thể không giúp khôi phục.

Cần đánh giá rủi ro phụ thuộc:

- Dùng kênh xác thực dự phòng có được bảo vệ, kiểm thử và quản trị không?
- Có kiểm soát credential, khóa/thiết bị xác thực và quyền truy cập vật lý phù hợp không?
- Nếu người phê duyệt chính không liên lạc được, ai được ủy quyền thay thế?
- Thông báo và log có tiếp tục được gửi theo cơ chế phù hợp khi hạ tầng chính lỗi không?
- Làm sao đối chiếu sự kiện sau khi hệ thống trung tâm phục hồi?
- Khả năng khôi phục có tạo ra một tài khoản quyền cao **thường trực, không giám sát** không?

Không có một kiến trúc dự phòng đúng cho mọi hệ thống. Cần cân bằng **khả năng sử dụng trong khẩn cấp với rủi ro quyền thường trực**, bảo vệ credential và hậu kiểm.

### 10.3. Xác thực và quản lý thông tin truy cập

Các lựa chọn kỹ thuật có thể bao gồm kho credential có kiểm soát, tài khoản chuyên dùng được bảo vệ, cơ chế người được ủy quyền nhận quyền hoặc token có thời hạn. Những lựa chọn này cần thiết kế phù hợp hạ tầng, kiểm soát vật lý/kỹ thuật và khả năng hoạt động khi mất kết nối.

Nguyên tắc:

1. Danh tính hoặc người sử dụng phải quy thuộc được.
2. Credential được bảo vệ, không lưu plaintext trong tài liệu/chat.
3. Không dùng tài khoản khẩn cấp cho công việc hằng ngày.
4. Phát hiện khi tài khoản khẩn được sử dụng.
5. Chỉ cho phép thao tác tối thiểu cần khôi phục.
6. Sau sự kiện, thu hồi/đổi credential hoặc khôi phục trạng thái bảo vệ theo quy trình.
7. Kiểm tra định kỳ khả năng sử dụng và kiểm soát truy cập.

### 10.4. Thủ tục khi kênh phê duyệt không sẵn sàng

Tổ chức nên quy định trước:

- Ngưỡng tình huống thực sự nghiêm trọng.
- Ai có quyền tuyên bố kích hoạt.
- Bằng chứng cần ghi tối thiểu ngay lúc khẩn cấp.
- Những kiểm soát không thể bỏ qua.
- Những biện pháp thay thế khi không thể có phê duyệt đồng thời.
- Ai được thông báo sớm nhất có thể.
- Thời điểm hậu kiểm, cách xử lý truy cập bất thường.
- Hành động thu hồi và bảo toàn dữ liệu cần thiết.

**Hậu kiểm không phải phê duyệt hồi tố để xóa bỏ xử lý dữ liệu trái quy định đã xảy ra.**

## 11. Vòng đời một phiên break-glass

~~~mermaid
flowchart TD
    A["Sự cố nghiêm trọng được xác định"] --> B["Kiểm tra giải pháp thông thường còn dùng được không"]
    B --> C{"Đủ tiêu chí khẩn cấp?"}
    C -- "Không" --> D["Trở về JIT/approval thông thường"]
    C -- "Có" --> E["Kích hoạt theo runbook khẩn đã thiết kế"]
    E --> F["Ghi incident, danh tính, lý do, scope"]
    F --> G["Cấp quyền tối thiểu khả dụng, cảnh báo giám sát"]
    G --> H["Thao tác qua kênh được kiểm soát"]
    H --> I["Khôi phục/dừng thiệt hại và kết thúc phiên"]
    I --> J["Thu hồi quyền, khóa/token/session; kiểm chứng"]
    J --> K["Hậu kiểm: ai làm gì, truy cập dữ liệu nào"]
    K --> L{"Có sai lệch / sự cố dữ liệu?"}
    L -- "Có" --> M["Chuyển xử lý sự cố/nghĩa vụ pháp lý"]
    L -- "Không" --> N["Đóng báo cáo và cải tiến runbook"]
    M --> N
~~~

**Hạn truy cập khẩn nên ngắn và tương xứng theo thiết kế tổ chức**, nhưng không dùng một số giờ cố định như căn cứ pháp lý chung. Trong trường hợp đặc biệt, gia hạn hoặc tái kích hoạt vẫn phải có kiểm soát, lý do và bằng chứng.

### 11.1. Kích hoạt không đồng nghĩa đọc dữ liệu

Một tài khoản khẩn có thể có nhiệm vụ **khôi phục IAM, sửa cấu hình mạng hoặc khởi động dịch vụ** mà không cần đọc thông tin cá nhân. Nếu có thể chia quyền khẩn cấp **hạ tầng** và quyền đọc **nội dung dữ liệu**, hãy cân nhắc tách biệt.

### 11.2. Giới hạn sau khi đã khôi phục

Khi đường quản trị thông thường hoạt động lại, các phiên khẩn cần dừng, quyền tạm được gỡ và những thao tác tiếp theo trở lại quy trình thường lệ. Không để phiên break-glass trở thành “lối đi tắt” được dùng nhiều tuần sau sự cố.

## 12. Cấp quyền bằng công cụ kỹ thuật

### 12.1. JIT role activation

Hệ thống có thể định nghĩa một vai trò **đủ khả năng thực hiện công việc nhưng mặc định không hoạt động**, rồi kích hoạt theo request cụ thể có hạn.

Cần kiểm tra:

- User đã xác thực và thuộc nhóm đủ điều kiện chưa?
- Request/ticket còn hợp lệ không?
- Mục đích đã được đánh giá chưa?
- Quyền được kích hoạt trên **đúng tài nguyên** không?
- Có MFA hoặc xác thực tăng cường phù hợp không?
- Token/session nào có khả năng tồn tại sau hạn?
- Có thể thu hồi sớm và kiểm chứng không?

### 12.2. Session broker và thao tác trung gian

Một **bastion hoặc proxy đặc quyền** có thể giúp người xử lý thực hiện thao tác qua kênh kiểm soát thay vì lấy credential gốc. Nó có thể giới hạn command, kết nối, phiên và ghi lại metadata phù hợp.

Tuy nhiên, **ghi toàn bộ màn hình hoặc câu lệnh SQL kèm giá trị người dùng** có thể làm tăng dữ liệu nhạy cảm trong hệ thống audit. Cần xác định cách lưu bản ghi phiên theo mục đích, khả năng che dữ liệu, quyền xem và thời hạn.

### 12.3. Secret rotation và token TTL

Khi hết hạn, việc xóa role trong IAM có thể chưa vô hiệu ngay token đã được cấp, kết nối database đang mở hoặc job đang chạy. Hệ thống cần xác định:

- Token/JWT đã cấp còn hiệu lực bao lâu?
- Có khả năng **revocation/introspection** khi cần không?
- Session còn sống có bị kiểm tra lại quyền không?
- Kết nối cơ sở dữ liệu có quyền trong cả vòng đời session không?
- Credential tạm có được hủy hoặc quay vòng không?
- Job bắt đầu trước hạn có thể tiếp tục sau khi quyền bị thu hồi không?

**Một trường `expires_at` không tự làm vô hiệu mọi phương thức sử dụng quyền.**

## 13. Kiểm tra quyền tại thời điểm thực thi

### 13.1. Vì sao check lúc phát token chưa đủ?

Một kỹ sư kích hoạt quyền lúc 09:00, hết hạn lúc 10:00. Token cache vẫn sống đến 16:00; job xử lý khối dữ liệu được enqueue lúc 09:30 nhưng chạy lúc 11:00.

Nếu hệ thống chỉ xét quyền lúc đăng nhập hoặc lúc enqueue, quyền “tạm” **trên thực tế có thể kéo dài hơn dự kiến**.

### 13.2. Pseudocode kiểm tra quyền

~~~typescript
type AccessDecision =
  | { action: "allow"; grantId: string }
  | { action: "deny"; reason: string }
  | { action: "review"; reason: string };

type TemporaryGrant = {
  grantId: string;
  principalId: string;
  resourceId: string;
  purposeId: string;
  actions: string[];
  validFromMs: number;
  validUntilMs: number;
  status: "approved" | "active" | "suspended" | "revoked";
};

function evaluateTemporaryAccess(input: {
  grant: TemporaryGrant | null;
  authenticatedPrincipalId: string;
  requestedResourceId: string;
  requestedAction: string;
  activePurposeId: string;
  nowMs: number;
  subjectRestrictionApplies: boolean;
  mandatoryRequirementsMet: boolean;
}): AccessDecision {
  // Minh họa logic ranh giới truy cập; dữ liệu policy và trạng thái
  // phải lấy từ hệ thống đáng tin cậy, không tin các boolean client.
  if (!input.mandatoryRequirementsMet) {
    return { action: "deny", reason: "Mandatory requirements not met" };
  }
  if (input.subjectRestrictionApplies) {
    return { action: "deny", reason: "Processing restriction applies" };
  }

  const g = input.grant;
  if (g === null) {
    return { action: "review", reason: "No applicable temporary grant" };
  }
  if (g.status !== "active") {
    return { action: "deny", reason: "Grant not active" };
  }
  if (input.nowMs < g.validFromMs || input.nowMs >= g.validUntilMs) {
    return { action: "deny", reason: "Grant outside valid window" };
  }
  if (g.principalId !== input.authenticatedPrincipalId) {
    return { action: "deny", reason: "Grant belongs to another principal" };
  }
  if (g.resourceId !== input.requestedResourceId) {
    return { action: "deny", reason: "Resource out of scope" };
  }
  if (g.purposeId !== input.activePurposeId) {
    return { action: "deny", reason: "Purpose out of scope" };
  }
  if (!g.actions.includes(input.requestedAction)) {
    return { action: "deny", reason: "Action out of scope" };
  }

  return { action: "allow", grantId: g.grantId };
}
~~~

Hàm này **không tự xác định luật, quyền của chủ thể hay tính hợp lệ của một trường hợp khẩn cấp**. Hệ thống thật phải kiểm tra role, đối tượng dữ liệu, thuộc tính nhạy cảm, tình huống, thẩm quyền người yêu cầu, phiên bản grant, race condition, token/session và mức bảo đảm của nguồn chính sách.

### 13.3. Kiểm soát “fail closed” và đường khẩn cấp

Đối với truy cập dữ liệu nhạy cảm, khi không xác minh được quyền, không nên mặc định **cho phép mọi truy cập**. Nhưng một tổ chức cũng phải thiết kế **kênh khẩn cấp riêng có kiểm soát** để không tự làm mất khả năng khôi phục trong sự cố IAM.

Điểm quan trọng là **đường break-glass có điều kiện rõ**, không phải thay bất kỳ lỗi kiểm tra quyền nào bằng `allow_all=true`.

### 13.4. Không tin ticket ID do client tự nhập

Có ticket không đủ để cấp quyền. Backend cần kiểm tra ticket còn hiệu lực, người đề nghị được xác thực, scope đã duyệt, phiên bản grant và các điều kiện còn đáp ứng.

## 14. Ví dụ mô hình grant và nhật ký

### 14.1. Mẫu YAML grant tạm thời

~~~yaml
grant_id: TEMP-ACCESS-DEMO-006
type: just_in_time
principal_ref: employee-test-014
environment: production
resource_scope:
  service: learning-progress-api
  dataset: restricted-diagnostic-view
  allowed_record_refs:
    - secure-incident-scope-reference
allowed_actions:
  - read_error_code
  - read_sync_status
prohibited_actions:
  - export_personal_records
  - modify_learning_results
  - use_for_hr_or_marketing
purpose_id: resolve-learning-sync-incident
incident_ref: INC-DEMO-014
legal_and_privacy_review:
  applicable_conditions_ref: pending_real_world_review
  personal_data_minimization_ref: pending_real_world_review
approval:
  decision: not_approved
  approver_ref: null
  verified_at: null
window:
  starts_at: null
  expires_at: null
monitoring:
  event_stream_ref: controlled-access-audit
  incident_owner: learning-sre
closure:
  revoke_evidence_ref: null
  exported_data_review_ref: null
status: illustrative_not_effective
~~~

Đây là **mẫu chưa phê duyệt**, không phải một quyền đã tồn tại. Dữ liệu thật và ticket phải được xác định đúng phạm vi trước khi kích hoạt.

### 14.2. Mẫu sự kiện audit tối thiểu

~~~json
{
  "event_id": "ACCESS-EVENT-DEMO-0006",
  "grant_id": "TEMP-ACCESS-DEMO-006",
  "principal_ref": "employee-test-014",
  "event_type": "data_view_access",
  "resource_ref": "learning-progress-restricted-view",
  "action": "read_sync_status",
  "purpose_ref": "INC-DEMO-014",
  "occurred_at": "2026-11-30T09:20:00+07:00",
  "decision": "allowed",
  "source_policy_version": "training-example-v1",
  "sensitive_payload_recorded": false,
  "example_only": true
}
~~~

Sự kiện cần đủ để điều tra, đối chiếu quyền và thời gian nhưng **không nên tự chép email, bài làm, mật khẩu hoặc nội dung nhạy cảm vào audit log** chỉ để chứng minh ai đã truy cập.

### 14.3. Trạng thái grant và trạng thái phiên

Nên tách:

- **Grant state:** quyền được duyệt, đang hiệu lực, bị đình chỉ, thu hồi, hết hạn.
- **Session state:** phiên đã mở, bị đóng, còn kết nối hoặc token tồn.
- **Task state:** tác vụ async đã bắt đầu/chạy xong/lỗi.
- **Data outcome:** dữ liệu có bị xuất/sửa/xóa hoặc phát sinh bản sao không.
- **Review state:** đã hậu kiểm, có phát hiện và khắc phục chưa.

Một hồ sơ `grant.status=revoked` chưa chứng minh mọi session, job và bản xuất đã được xử lý.

## 15. Ghi nhận và giám sát truy cập: đủ để giải trình, không thu thừa

### 15.1. Những dữ liệu audit nên cân nhắc

| Trường thông tin | Mục đích |
| --- | --- |
| Người/nguồn truy cập đã xác thực | Quy thuộc trách nhiệm. |
| Grant, role, phiên bản quyền | Biết điều kiện đã cấp khi sự kiện xảy ra. |
| Ticket, sự cố hoặc purpose | Đối chiếu mục đích hợp lệ. |
| Tài nguyên và loại thao tác | Xác định phạm vi truy cập thực tế. |
| Thời điểm và kết quả | Kiểm tra nằm trong cửa sổ không. |
| Dấu hiệu export, khối lượng, truy vấn bất thường | Phát hiện rủi ro vượt scope. |
| Phiên/công cụ/điểm truy cập | Hỗ trợ điều tra khi có sai lệch. |
| Liên kết bằng chứng an toàn | Truy xuất chi tiết khi thật sự cần. |

Không có một mẫu audit bắt buộc giống nhau cho mọi hệ thống; độ chi tiết phải phù hợp rủi ro, nghĩa vụ và tính cần thiết.

### 15.2. Phân biệt log truy cập với nội dung truy cập

Audit cần ghi rằng một người đã xem một đối tượng theo scope nào. **Điều đó không luôn đòi lưu bản sao nội dung dữ liệu đã xem.**

Ví dụ, ghi “đã truy vấn 12 dòng trạng thái đồng bộ” có thể hữu ích hơn lưu 12 email, điểm kiểm tra và nội dung bài tập trong hệ thống giám sát.

### 15.3. Session recording có thể tạo dữ liệu nhạy cảm mới

Ghi hình phiên hoặc transcript lệnh có thể lộ dữ liệu hiển thị trên màn hình, mật khẩu, token và nội dung hồ sơ. Cần đánh giá:

- Có cần ghi toàn bộ không hay metadata đủ?
- Có cách che/redact nội dung và secret không?
- Ai được xem bản ghi, trong trường hợp nào?
- Bản ghi lưu bao lâu, ở đâu và được bảo vệ thế nào?
- Có yêu cầu thông báo/điều kiện riêng đối với nhân viên, nhà cung cấp hoặc người liên quan không?

**Giám sát đặc quyền cũng là hoạt động xử lý dữ liệu cần quản trị quyền riêng tư.**

### 15.4. Không được tự xóa hoặc sửa nhật ký để tránh hậu kiểm

Những quyền được dùng trong tình huống khẩn cấp không nên cho phép người thực hiện tự sửa mất toàn bộ bằng chứng truy cập nếu có thể thiết kế tách biệt. Nhật ký cần bảo vệ tính toàn vẹn, khả năng truy xuất theo thẩm quyền, thời hạn và quyền liên quan.

## 16. Xuất dữ liệu: quyền xem khác quyền sao chép

Một phiên truy cập có thời hạn có thể gây rủi ro dài hạn nếu trong vài phút người dùng tải xuống toàn bộ hồ sơ.

### 16.1. Phân loại mức hành động

| Hành động | Rủi ro thường cần xem |
| --- | --- |
| Xem chỉ số tổng hợp | Khả năng nhận diện lại nhóm nhỏ và mục đích dùng số liệu. |
| Xem một bản ghi đã che | Nội dung còn có thể nhận diện, quyền truy cập theo đối tượng. |
| Truy vấn tùy ý trong production | Vượt phạm vi, liên kết dữ liệu, ảnh hưởng tải hệ thống. |
| Xuất CSV/bảng tính | Bản sao mới khó thu hồi, lưu trên thiết bị và chia sẻ lại. |
| Chụp màn hình hoặc dán vào ticket | Bản sao nằm ngoài kho dữ liệu có quản trị chính. |
| Gửi dữ liệu cho vendor hoặc công cụ AI | Bên nhận, mục đích mới, hợp đồng, lưu giữ và dữ liệu dẫn xuất. |
| Chỉnh sửa/xóa dữ liệu | Tính toàn vẹn, quyền của chủ thể, khả năng rollback và bằng chứng. |

### 16.2. Đặt quyền export thành quyền riêng

Trong tình huống cần kiểm tra một bản ghi, không tự cấp `export_all`. Có thể dùng:

- Kết quả có giới hạn số dòng/field.
- Công cụ xem qua proxy, giới hạn tải xuống.
- Phê duyệt thêm cho export hàng loạt.
- Dùng dữ liệu giả hoặc bản đã giảm nhận diện phù hợp để chia sẻ lỗi.
- DLP hoặc kiểm soát đường chia sẻ trong phạm vi thực tế.
- Lịch và cơ chế xử lý tệp tạm, cache, log sau kết thúc.

Không hứa “không ai có thể chụp màn hình” nếu không kiểm chứng được điều đó; quản trị cả **quy trình con người và kỹ thuật**.

### 16.3. Việc kết thúc quyền không tự xóa bản đã xuất

Nếu người dùng đã tải CSV xuống, hết hạn IAM không làm file biến mất. Trước khi đóng hồ sơ, cần xác định **có xuất dữ liệu không, vị trí tệp, người nhận, mục đích, thời hạn và phương án xử lý**.

## 17. Truy cập tạm với nhân viên hỗ trợ và nhà cung cấp

### 17.1. Nhân viên hỗ trợ

Bộ phận hỗ trợ thường cần xem thông tin tài khoản, tiến độ hoặc yêu cầu của người học. Nên thiết kế **công cụ hỗ trợ theo tác vụ**:

- Chỉ xem những thông tin cần giải quyết yêu cầu.
- Có mã ticket và ràng buộc đối tượng.
- Không hiển thị trường nhạy cảm nếu không cần.
- Không có quyền xem hàng loạt thông tin người dùng.
- Theo dõi những lần xem bất thường hoặc không liên quan ticket.
- Hạn chế bản sao trong email/chat hỗ trợ.

Đừng buộc mọi nhân viên hỗ trợ vào production database chỉ vì chưa có màn hình admin phù hợp.

### 17.2. Nhà cung cấp kỹ thuật

Khi bên ngoài cần sửa lỗi, có thêm những câu hỏi:

1. Bên nào quyết định mục đích và bên nào xử lý theo chỉ dẫn?
2. Hợp đồng, phạm vi dịch vụ và điều kiện bảo mật/dữ liệu đã được đánh giá chưa?
3. Nhà cung cấp được cấp quyền gì và ai chịu trách nhiệm phê duyệt?
4. Có cần thấy dữ liệu người dùng thật không, hay chỉ log đã che?
5. Có thể dùng session broker hoặc thao tác qua người nội bộ không?
6. Có bên phụ, công cụ từ xa, bản ghi phiên hoặc dữ liệu chuyển đi nơi khác không?
7. Quyền và bản sao dữ liệu được thu hồi/xử lý khi công việc kết thúc thế nào?

**Hợp đồng đã ký không tự cho phép tài khoản vendor xem mọi dữ liệu**, và một ticket support không thay căn cứ/điều kiện chia sẻ theo luật áp dụng.

### 17.3. Tài khoản nhà thầu khi kết thúc hợp đồng

Quyền tạm có thể hết hạn đúng trên hệ thống A nhưng vẫn còn tài khoản VPN, kho log hoặc token của công cụ B. Cần một **inventory danh tính–tài nguyên–credential** và cơ chế offboarding đủ bao phủ.

## 18. Tài khoản dịch vụ và automation không được “mượn” đường khẩn

### 18.1. Danh tính máy khác danh tính con người

Một job chạy định kỳ có thể cần đọc dữ liệu cá nhân để thực hiện mục đích đã xác định. Nó nên dùng **service identity** với quyền riêng, thay vì tái sử dụng tài khoản khẩn hoặc tài khoản quản trị của nhân viên.

### 18.2. Phân biệt ba nguy cơ

| Nguy cơ | Biện pháp |
| --- | --- |
| Secret của job không có hạn, chia sẻ rộng. | Quản lý credential/rotation, cấp quyền theo dịch vụ. |
| Job thực thi bằng quyền cũ sau khi mục đích kết thúc. | Kiểm tra policy và trạng thái hiện hành tại thời điểm chạy. |
| Job ghi dữ liệu cá nhân vào log/queue ngoài mục đích. | Tối thiểu hóa payload, retention cho log và queue, giám sát. |

### 18.3. Không đặt tất cả phụ thuộc vào một tài khoản siêu quyền

Một service account dùng được để sửa mọi database vừa làm tăng bề mặt rủi ro vừa gây khó quy thuộc. Nên tách nhiệm vụ, scope và người quản lý theo hệ thống.

## 19. Mối liên hệ với yêu cầu quyền của chủ thể dữ liệu

### 19.1. Truy cập theo yêu cầu quyền không đồng nghĩa quyền tùy ý xem

Một người gửi yêu cầu truy cập hoặc sửa dữ liệu. Nhân viên xử lý có thể cần xem hồ sơ liên quan để tìm nguồn và đáp ứng quyền. Nhưng họ cần **mục đích, phạm vi, xác minh tương xứng và kênh xử lý phù hợp**, không dùng yêu cầu đó để mở toàn bộ lịch sử hoặc dữ liệu người khác ngoài phạm vi.

### 19.2. Không tạo “ngoại lệ DSAR” bằng cách xin quyền admin

Nếu một hệ thống chưa có API để thực hiện yêu cầu xóa, có thể cần thao tác kỹ thuật được kiểm soát. Nhưng **grant admin không tự cho phép bỏ qua các điều kiện hoặc thời hạn pháp lý** của quyền.

Pháp chế/privacy xác định quyền và ngoại lệ; kỹ thuật thực thi trong scope; compliance/DSAR theo dõi bằng chứng và phản hồi. Không hứa đã xóa toàn bộ khi mới chạy tác vụ một nguồn.

### 19.3. Quyền riêng của dữ liệu người thứ ba

Một yêu cầu truy cập bài tập có thể chứa thông tin của giảng viên, bạn học hoặc người xuất hiện trong file. Khi cấp quyền tạm để xử lý, cần đánh giá **bảo vệ người thứ ba**, redaction và giới hạn bản sao, không để mọi người có ticket đều đọc nội dung không liên quan.

### 19.4. Hạn chế xử lý hoặc legal hold

Có thể có dữ liệu được giữ vì một mục đích hạn chế đã được xác định. Việc cấp quyền tạm không có nghĩa được dùng dữ liệu đó cho phân tích hành vi hoặc quảng cáo.

**Thẩm quyền truy cập một nguồn dữ liệu khác với quyền xử lý dữ liệu cho một mục đích mới.**

## 20. Retention và xóa dữ liệu phát sinh từ truy cập tạm

Một phiên truy cập chỉ kéo dài vài phút có thể sinh dữ liệu phụ sống nhiều năm.

### 20.1. Những bản sao thường bị quên

- CSV và file tải về.
- File ảnh hoặc video ghi lỗi.
- Kết quả SQL được lưu trong tool.
- Clipboard, chat, ticket và email hỗ trợ.
- Log, trace và session recording.
- Workspace tạm, máy ảo và container debug.
- Cache, queue, data warehouse và snapshot.
- Tệp nhà cung cấp thu thập khi hỗ trợ.
- Prompt/đầu ra từ công cụ AI nếu có sử dụng.

Cần một **kế hoạch xử lý dữ liệu phát sinh** theo mục đích, không chỉ một lệnh vô hiệu role.

### 20.2. Bản ghi quản trị cũng có dữ liệu cá nhân

Danh tính nhân viên, địa chỉ IP, thiết bị, thời điểm truy cập và lý do công việc có thể là dữ liệu cá nhân. Audit và hồ sơ phê duyệt cần **mục đích, quyền truy cập, thời hạn và biện pháp bảo vệ** riêng.

### 20.3. Tránh xóa nhầm chứng cứ bắt buộc

Không mặc định xóa mọi audit ngay khi session kết thúc. Có thể phải giữ một số bằng chứng theo nghĩa vụ hoặc mục đích hợp lệ đã xác định. Cần phân biệt **bằng chứng tối thiểu** với **dữ liệu gốc không cần lưu tiếp**, và giới hạn dùng bản ghi giữ lại.

### 20.4. Backup và restore

Nếu grant đã thu hồi nhưng backup IAM cũ được khôi phục, có thể phát sinh quyền cũ. Cần diễn tập quy trình restore với kiểm tra **quyết định thu hồi/quyền đã hết hạn**, không chỉ kiểm tra hệ thống đăng nhập hoạt động.

## 21. Giám sát, cảnh báo và điều tra việc dùng quyền

### 21.1. Những dấu hiệu cần xem

| Dấu hiệu | Câu hỏi điều tra |
| --- | --- |
| Kích hoạt quyền khẩn nhiều lần ngoài sự cố nghiêm trọng. | Break-glass có bị dùng thay quy trình thông thường không? |
| Quyền tạm được gia hạn nhiều lần. | Có nhu cầu thường trực cần thiết kế quyền hẹp hơn không? |
| Truy cập dataset không liên quan ticket. | Scope hoặc cách kiểm soát mục đích có lỗi không? |
| Xuất dữ liệu hàng loạt trong phiên read-only dự kiến. | Công cụ có cấp quyền thừa hoặc bị vượt kiểm soát không? |
| Phiên hoạt động sau `expires_at`. | Token, connection, job hoặc revocation có vấn đề không? |
| Tài khoản vendor truy cập ngoài cửa sổ hỗ trợ. | Offboarding hoặc kiểm soát điều kiện chưa hiệu quả? |
| Login khẩn nhưng không có incident. | Có truy cập bất thường hoặc hồ sơ sự cố bị bỏ quên? |
| Cùng một emergency credential được dùng bởi nhiều người. | Có thể quy thuộc và điều tra từng hành động không? |
| Audit log ngừng hoạt động đúng lúc kích hoạt quyền cao. | Có cần kế hoạch ghi nhận thay thế/báo động không? |
| Dữ liệu xuất hiện lại sau restore. | Quyền thu hồi và xử lý dữ liệu đã được áp dụng lại chưa? |

### 21.2. Cảnh báo không được làm lộ dữ liệu

Một cảnh báo có thể nêu grant ID, loại tài nguyên, người có trách nhiệm, thời gian và hành động cần xem. Không nên đính kèm toàn bộ nội dung bài tập, hồ sơ học viên, secret hoặc kết quả truy vấn nhạy cảm vào kênh chat rộng.

### 21.3. Khi phát hiện sử dụng ngoài phạm vi

1. Giữ bằng chứng tối thiểu và xác định hoạt động đang tiếp diễn.
2. Thu hồi/hạn chế quyền theo quy trình khi cần.
3. Xác định dữ liệu nào được xem, sửa, xuất hoặc gửi tiếp.
4. Phân tích nguyên nhân: policy, scope, người dùng, công cụ, job, vendor.
5. Đánh giá nghĩa vụ về sự cố dữ liệu cá nhân theo luật/hợp đồng áp dụng.
6. Thực hiện biện pháp khắc phục, xử lý bản sao và kênh phản hồi phù hợp.
7. Ghi timeline trung thực và kiểm tra không tái diễn.

**Không tạo một yêu cầu quyền truy cập có ngày bắt đầu lùi về trước** để hợp thức hóa một hành vi đã vượt scope.

## 22. Kịch bản thực hành: sự cố đồng bộ tiến độ học

### 22.1. Bối cảnh

Nền tảng học tập lưu:

- Tài khoản và thông tin liên lạc.
- Tiến độ từng bài học và kết quả bài kiểm tra.
- File bài tập có thể có dữ liệu người thứ ba.
- Log an ninh và vận hành.
- Báo cáo cho khách hàng doanh nghiệp ở những chương trình phù hợp.
- Kho phân tích và một số bản sao backup.

Vào một buổi sáng, người học báo rằng **tiến độ bị đặt về 0%** sau khi hoàn thành bài. Tỷ lệ lỗi tăng, nhóm SRE cần khôi phục dịch vụ.

### 22.2. Đề xuất có rủi ro

> “Cấp quyền `db_admin` và `export_all` cho cả nhóm vận hành trong bảy ngày; sau khi sửa thì chúng tôi tự gỡ.”

Các vấn đề:

- Quyền quá rộng so với chẩn đoán trạng thái đồng bộ.
- Không biết mỗi thành viên cần làm gì.
- Export hàng loạt tạo bản sao dữ liệu cá nhân.
- Không có mốc hoặc cơ chế thu hồi được kiểm chứng.
- Không phân biệt xem dữ liệu và chỉnh sửa kết quả học.
- Dữ liệu người thứ ba trong file có thể bị tiếp xúc ngoài mục đích.
- Hạn “bảy ngày” không xuất phát từ kế hoạch xử lý cụ thể.

### 22.3. Phương án 1 — Giảm quyền trước

Nhóm có thể:

1. Kiểm tra alert và metric tổng hợp.
2. Dùng tài khoản thử nghiệm hoặc log đã che để tái hiện lỗi.
3. Thu hẹp tập bản ghi lỗi bằng mã tham chiếu được kiểm soát.
4. Cấp một **restricted diagnostic view** chỉ gồm mã trạng thái, thời điểm và lỗi đồng bộ, không có email và nội dung bài làm.
5. Chỉ cho một hoặc vài người có nhiệm vụ đọc theo cửa sổ xác định.
6. Nếu cần sửa bản ghi, tạo **thao tác có điều kiện** và phê duyệt riêng, không biến quyền đọc thành quyền ghi.

### 22.4. Trình tự minh họa

| Mốc trong kịch bản | Sự kiện | Kiểm soát |
| --- | --- | --- |
| 09:00 | SRE phát hiện tỷ lệ lỗi tăng. | Mở incident, xác định tác động ban đầu. |
| 09:10 | Nhóm kiểm tra metric và test account. | Chưa cần quyền dữ liệu thật. |
| 09:25 | Cần đối chiếu vài trạng thái cụ thể. | Tạo request với scope hẹp và mục đích. |
| 09:35 | Người có thẩm quyền duyệt JIT sau khi kiểm tra điều kiện. | Cấp read-only vào view giới hạn. |
| 09:40–10:10 | Kỹ sư kiểm tra bản ghi trong phạm vi. | Audit metadata, chặn export không cần. |
| 10:15 | Phát hiện worker retry ghi lại trạng thái cũ. | Chuyển sang thay code/queue và review thao tác. |
| 10:40 | Kết thúc chẩn đoán. | Thu hồi quyền sớm, kiểm chứng session/token. |
| Sau sự cố | Hậu kiểm và QA dữ liệu đã sửa. | Đánh giá tác động người học và quyền khi cần. |

Thời gian là **minh họa vận hành**, không phải SLA hoặc điều kiện pháp lý bắt buộc.

### 22.5. Nếu IAM trung tâm cũng ngừng hoạt động?

Khi không thể kích hoạt JIT mà hệ thống cần khôi phục theo tiêu chí khẩn cấp, tổ chức có thể cân nhắc đường **break-glass đã được thiết kế, kiểm thử và bảo vệ**.

Runbook cần phân biệt **quyền khôi phục IAM/hạ tầng** với **quyền đọc hồ sơ người học**. Nếu sửa một cấu hình mạng có thể giải quyết sự cố, không mặc định dùng tài khoản khẩn đọc nội dung bài làm.

### 22.6. Nếu người trực phải xem hồ sơ thật?

Chỉ khi có lý do, căn cứ và điều kiện phù hợp, có thể dùng kênh đọc có kiểm soát với bộ dữ liệu tối thiểu. Phải ghi phạm vi, lý do, ai xem, kết quả và bất kỳ bản sao nào đã tạo.

**Không đưa nội dung cá nhân vào AI/chat ngoài chỉ vì đây là tình huống khẩn cấp.**

### 22.7. Nếu có sai lệch trong quá trình xử lý?

Một kỹ sư vô tình xuất dữ liệu của nhiều người hơn cần thiết. Đây không phải việc chỉ “xóa file là xong”. Cần xác định dữ liệu, nơi file đến, người nhận, nghĩa vụ và nguy cơ; thu hồi/xử lý theo quy trình và ghi trung thực.

### 22.8. Kết luận tình huống

Một cơ chế quyền tốt giúp nhóm **khôi phục nhanh mà không mở mọi cánh cửa**: truy cập theo ticket, giới hạn field và hành động, thời hạn ngắn, quyền khẩn được chuẩn bị sẵn khi thực sự cần, bằng chứng hậu kiểm và cơ chế xử lý dữ liệu phát sinh.

## 23. Những tình huống bổ sung

### 23.1. Nhà cung cấp gửi yêu cầu truy cập lúc nửa đêm

Nhà cung cấp hạ tầng muốn đăng nhập production để kiểm tra một lỗi khó tái hiện. Cần xác định vai trò/hợp đồng, điều kiện xử lý, người phê duyệt, phương án giám sát và scope. Nếu kênh thường trực chưa được cấp, không tự cho phép dùng credential cá nhân của nhân viên nội bộ.

### 23.2. Nhân viên hỗ trợ muốn xem hồ sơ người thân

Dù có role support, việc xem hồ sơ của người thân không liên quan nhiệm vụ là dấu hiệu sử dụng sai mục đích. Cần kiểm tra lý do truy cập, owner, phân quyền và cảnh báo bất thường; không dùng câu “tài khoản có quyền” để kết luận hợp lệ.

### 23.3. Kỹ sư cần sửa tiến độ sau khi quyền đọc được cấp

Một JIT grant read-only không tự cho phép sửa `progress_percent`. Việc ghi thay đổi có thể ảnh hưởng chứng nhận hoặc báo cáo; cần thao tác có kiểm soát, người quyết định và kiểm thử tính toàn vẹn.

### 23.4. Quyền admin được cấp trong lúc kiểm tra bảo mật

Hoạt động kiểm tra an ninh có thể cần quyền đặc biệt, nhưng vẫn phải có **mục đích, môi trường, dữ liệu được phép xem, cách ghi bằng chứng và xử lý kết quả**. Không dùng quyền này để trích xuất dữ liệu cá nhân ngoài phạm vi.

### 23.5. Hệ thống quản lý quyền bị lỗi khi cần khôi phục

Không có tài khoản dự phòng được kiểm thử thì vận hành có thể bế tắc. Ngược lại, một tài khoản dự phòng lưu trong file chia sẻ không bảo vệ tạo rủi ro khác. Cần **diễn tập có kiểm soát** và cơ chế bảo vệ/giám sát kênh khẩn.

### 23.6. Người dùng đã yêu cầu xóa nhưng log còn tồn

Kỹ sư xin JIT vào log để tìm nguyên nhân. Có thể cần xử lý dữ liệu theo mục đích bảo vệ hệ thống hoặc điều tra trong điều kiện phù hợp, nhưng không dùng grant như căn cứ để tiếp tục xử lý ngoài phạm vi hoặc giữ log vô hạn.

### 23.7. Báo cáo có dữ liệu trẻ em

Một quyền truy cập vào dashboard “chỉ dành cho học vụ” có thể bao gồm dữ liệu trẻ. Cần xem đối tượng, người có quyền thực sự, mức chi tiết và điều kiện tăng cường theo luật; không mặc định admin học vụ được xem mọi dữ liệu trẻ em.

### 23.8. Tài khoản khẩn thường xuyên được dùng cho deploy

Nếu nhóm dùng break-glass mỗi tuần để deploy, cần xem lại **thiết kế quy trình release và quyền JIT thông thường**. Đường khẩn lặp lại không còn đúng mục đích và có thể che nhu cầu cải tiến kiểm soát chuẩn.

## 24. Trách nhiệm và RACI

**RACI** phân biệt người làm (R), người chịu trách nhiệm cho kết quả (A), người tham vấn (C) và người được thông tin (I). Ma trận sau chỉ là ví dụ nội bộ, **không tự thay đổi trách nhiệm pháp lý**.

| Hoạt động | Người đề nghị | Data/System owner | Security/IAM | Privacy/Legal | Incident/Business owner |
| --- | --- | --- | --- | --- | --- |
| Mô tả nhu cầu và phạm vi | **R** | C | C | C khi cần | **A** cho mục tiêu nghiệp vụ |
| Xác định dữ liệu tối thiểu | C | **A/R** | C | C | I |
| Xác định điều kiện pháp lý | C | C | C | **A/R** tư vấn theo thẩm quyền | I |
| Thiết kế quyền JIT/PAM | I | C | **A/R** | C | I |
| Phê duyệt grant | C | C | R quản lý workflow | C | **A** hoặc người được phân cấp |
| Thực thi công việc | **R** | C | R điều kiện kỹ thuật | I | **A** điều phối |
| Giám sát phiên và scope | I | C | **A/R** | C khi cần | I |
| Thu hồi và xác minh | C | C | **A/R** | C nếu có dữ liệu/sự cố | I |
| Hậu kiểm break-glass | C | C | R | C | **A** hoặc reviewer độc lập |
| Điều tra xử lý sai mục đích | C | C | R kỹ thuật | R nghĩa vụ riêng tư | **A** theo quy trình sự cố |

Tổ chức có thể phân cấp khác. Điều quan trọng là **ai thực sự được phê duyệt, ai bảo đảm quyền bị gỡ, ai xác minh dữ liệu có bị xuất hoặc dùng sai và ai báo sự cố khi cần**.

## 25. Đo lường và KPI/KRI

Không nên đánh giá cơ chế quyền chỉ bằng việc “đã có PAM”. Cần đo hiệu quả và hệ quả đối với dữ liệu.

| Chỉ số | Ý nghĩa | Cảnh báo khi dùng sai |
| --- | --- | --- |
| Tỷ lệ quyền đặc quyền đang ở trạng thái thường trực. | Phát hiện phạm vi quyền có thể giảm bằng JIT. | Không tự xóa quyền vận hành cần thiết thiếu kế hoạch. |
| Số grant tạm quá hạn chưa gỡ trên tài nguyên. | Lỗi thu hồi thực tế. | Trạng thái ticket không đủ; phải kiểm tra session/token. |
| Số lần dùng break-glass ngoài tiêu chí định nghĩa. | Đường khẩn có bị dùng thay thủ tục không? | Không chỉ xem số lần mà bỏ qua mức nghiêm trọng. |
| Tỷ lệ grant có ticket/purpose/scope/owner đầy đủ. | Mức độ giải trình. | Trường điền đủ nhưng không đúng thực tế vẫn rủi ro. |
| Thời gian từ kết thúc nhiệm vụ đến thu hồi. | Độ trễ tồn tại của quyền. | Phải xét các loại credential và job. |
| Tỷ lệ phiên đặc quyền được kiểm tra theo rủi ro. | Hiệu lực hậu kiểm. | Thu thập quá nhiều dữ liệu audit cũng gây rủi ro. |
| Số truy cập/exports ngoài scope được phát hiện. | Khả năng phát hiện sai lệch. | Số phát hiện tăng có thể do giám sát tốt hơn. |
| Tỷ lệ nhà cung cấp được offboard đủ hệ thống. | Nguy cơ quyền còn sót. | Phải xem credential, VPN, repo, dữ liệu xuất. |
| Số quyền khẩn không thể dùng trong diễn tập. | Rủi ro không khôi phục được dịch vụ. | Không dùng quyền thật quá rộng chỉ để test. |
| Số lần restore làm sống lại grant đã thu hồi. | Lỗi khôi phục IAM/authorization. | Cần diễn tập và kiểm chứng trước mở dịch vụ. |
| Số bản xuất dữ liệu không có owner/hạn xử lý. | Rủi ro mất kiểm soát dữ liệu cá nhân. | Cần kiểm soát cả bản sao ngoài công cụ chính. |

### 25.1. Không tối ưu theo một chỉ số duy nhất

Mục tiêu “0 phút cấp quyền” có thể khiến nhóm bỏ qua đánh giá. Mục tiêu “không ai có quyền cao” có thể khiến tổ chức không khôi phục được hệ thống. Cần cân bằng **khả năng thực hiện công việc với kiểm soát thực chất và thời gian khắc phục**.

### 25.2. Đo rủi ro còn lại

Nếu tổ chức cho rằng đã giảm rủi ro nhờ quyền JIT, phải kiểm tra:

- Có còn token dài hạn không?
- Có còn session sống sau khi quyền hết hạn không?
- Có đường dữ liệu khác không bị chặn không?
- Có thể xuất dữ liệu hàng loạt trong thời gian ngắn không?
- Audit có đủ chứng cứ và có bảo vệ nội dung nhạy cảm không?

Một thiết kế **ngắn hạn trên giấy** chưa chắc ngắn hạn trong thực tế.

## 26. Kiểm thử hệ thống quyền truy cập tạm và khẩn cấp

### 26.1. Bộ test case

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người không có ticket yêu cầu quyền cao. | Không được cấp theo luồng thường, chuyển đánh giá phù hợp. |
| Người có ticket nhưng sai hệ thống. | Từ chối vì resource out of scope. |
| Có quyền đọc nhưng thử export. | Bị chặn hoặc yêu cầu quyền/phê duyệt riêng. |
| Grant chưa tới giờ bắt đầu. | Không được kích hoạt trước thời hạn. |
| Grant vừa tới mốc hết hiệu lực. | Không thể thực hiện hành động mới theo scope cũ. |
| Session/token còn sống sau revocation. | Bị kiểm soát/đóng theo thiết kế; phát hiện sai lệch. |
| Job được enqueue trước khi grant hết hạn. | Kiểm tra trạng thái khi chạy và quyền mục đích liên quan. |
| Đổi mục đích xử lý trong lúc grant đang hiệu lực. | Không tự được dùng cho purpose mới. |
| Người dùng bị thu hồi quyền xử lý theo quyết định. | Grant không trở thành đường vòng bỏ qua ràng buộc. |
| Truy cập log chứa dữ liệu nhạy cảm. | Có cách lọc, che và hạn chế phù hợp. |
| Nhà cung cấp hoàn thành việc trước hạn. | Quyền được thu hồi sớm và kiểm tra offboarding. |
| Hệ thống IAM trung tâm không hoạt động. | Break-glass đã thiết kế có thể khôi phục chức năng cần thiết. |
| Break-glass không có sự cố phù hợp. | Bị chặn hoặc cảnh báo/đánh giá bất thường theo thiết kế. |
| Không thể liên hệ người phê duyệt thông thường. | Chỉ dùng đường thay thế có thẩm quyền định trước khi đủ điều kiện. |
| Audit tập trung không hoạt động. | Có cơ chế bằng chứng/giám sát thay thế tương xứng khi khẩn. |
| Sau khi khôi phục backup IAM cũ. | Grant đã thu hồi không tự hoạt động trở lại. |
| Nhân viên copy dữ liệu sang ticket/chat. | Đường copy được giới hạn/phát hiện và xử lý bản sao phù hợp. |
| Trẻ em hoặc dữ liệu người thứ ba trong đối tượng. | Quyền và thao tác được đánh giá theo phạm vi và bảo vệ tăng cường khi áp dụng. |
| Kiểm tra bằng dữ liệu thử. | Không cần mở quyền thật trên dữ liệu người dùng chỉ để thử chức năng. |
| Đóng hồ sơ nhưng chưa có bằng chứng thu hồi. | Trạng thái đóng phải bị chặn/đánh dấu phần còn thiếu theo quy trình. |

### 26.2. Diễn tập break-glass định kỳ

Một buổi diễn tập có thể dùng **môi trường giả lập hoặc phạm vi thử được kiểm soát**, không cần xem dữ liệu cá nhân thật. Cần xác minh:

- Kênh dự phòng vẫn hoạt động khi một phụ thuộc bị vô hiệu hóa theo kịch bản.
- Người có quyền biết cách kích hoạt và ghi sự kiện.
- Có thể thu hồi/khôi phục credential, session và audit đúng.
- Người giám sát nhận được cảnh báo.
- Bản ghi quyền sau diễn tập không còn hiệu lực.
- Không để môi trường test tạo đường truy cập thật ngoài dự kiến.

### 26.3. Kiểm thử sau thay đổi kiến trúc

Đổi SSO, IdP, công cụ PAM, cloud account, token lifetime, quy tắc truy cập, provider hoặc cấu trúc database cần **kiểm tra lại đường thường lẫn khẩn**. Không chờ sự cố thật mới phát hiện tài khoản khẩn phụ thuộc hệ thống đã hỏng.

## 27. Các sai lầm và ngộ nhận thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Có quyền admin nghĩa là được xem mọi dữ liệu.” | Dùng ngoài mục đích hợp lệ. | Tách authorization kỹ thuật khỏi căn cứ/mục đích xử lý. |
| “Tạm thời nên cấp toàn bộ trong một tuần cho tiện.” | Quyền rộng và tồn tại lâu hơn việc cần làm. | Thu hẹp field/action/time; JIT. |
| “Break-glass dành cho mọi việc gấp.” | Đường khẩn bị lạm dụng. | Đặt tiêu chí sự cố nghiêm trọng và hậu kiểm. |
| “Tài khoản chung dễ vận hành.” | Khó quy thuộc người thực hiện. | Danh tính cá nhân hoặc cơ chế quy thuộc đáng tin cậy. |
| “Chỉ cần mã ticket.” | Ticket không chứng minh quyền đúng scope. | Kiểm tra purpose, người duyệt, dữ liệu và hành động. |
| “Role read-only không có rủi ro.” | Có thể đọc/export thông tin nhạy cảm. | Xem dữ liệu, object, export và giám sát. |
| “Hết hạn grant trong IAM là đủ.” | Token/session/job vẫn chạy. | Kiểm tra revocation tại thời điểm thực thi. |
| “Người dùng đang xử lý lỗi thì mọi log đều cần.” | Thu thêm dữ liệu và có thể xem thông tin không liên quan. | Chỉ log trường cần, che nội dung. |
| “Session recording càng chi tiết càng tốt.” | Tạo bản sao nội dung, secret và dữ liệu nhân viên. | Đánh giá mục đích, minimization, quyền và retention. |
| “Đã gỡ VPN của vendor thì xong.” | Token, repo, app, file export có thể còn. | Offboarding theo inventory toàn diện. |
| “MFA không hoạt động thì cho phép tất cả.” | Mở lối đi không kiểm soát. | Đường khẩn riêng có thiết kế và điều kiện. |
| “Có quyền khẩn thì không cần thông báo/sự cố.” | Bỏ qua nghĩa vụ áp dụng. | Xem điều kiện luật/hợp đồng, incident response riêng. |
| “Cấp quyền đọc rồi tự sửa dữ liệu.” | Ảnh hưởng tính toàn vẹn và quyền. | Phê duyệt riêng cho ghi/xóa. |
| “Phục hồi IAM thì những quyền cũ có thể dùng lại.” | Quyền đã thu hồi sống lại. | Tái áp dụng quyết định thu hồi sau restore. |
| “Xóa file CSV là không còn bản sao.” | File có thể ở chat, email, backup, log. | Data inventory và disposal workflow. |
| “Pháp chế đã duyệt nên mọi query đều hợp lệ.” | Điều kiện phê duyệt có thể hẹp hơn thao tác. | Kiểm tra luồng thực tế và scope grant. |
| “Tất cả yêu cầu nhạy cảm phải chờ nhiều ngày.” | Cản trở ứng phó cần thiết hoặc tạo cách vượt quy trình. | Phân cấp theo rủi ro; chuẩn bị JIT/break-glass trước. |
| “Truy cập khẩn xong thì không cần review.” | Không biết dữ liệu đã bị xem, xuất hoặc dùng sai. | Thu hồi, hậu kiểm và khắc phục. |

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Quyền thường trực, JIT và break-glass khác nhau ở đâu?

**Gợi ý:** Quyền thường trực phục vụ nhiệm vụ lặp lại; JIT chỉ kích hoạt khi có nhu cầu và hạn; break-glass là đường dự phòng cho tình huống nghiêm trọng theo thủ tục đã thiết kế.

**Câu 2.** Một kỹ sư có role `db_admin` có tự được dùng dữ liệu người học để phân tích nhân sự không?

**Gợi ý:** Không. Role kỹ thuật không thay mục đích, căn cứ và điều kiện xử lý dữ liệu.

**Câu 3.** Tại sao nên cung cấp diagnostic view thay cho quyền đọc toàn database?

**Gợi ý:** Giảm số trường, bản ghi và thông tin cá nhân người xử lý có thể tiếp xúc; hỗ trợ giải quyết đúng nhiệm vụ.

**Câu 4.** Một token còn hiệu lực sau khi grant hết hạn. Cần xem vấn đề gì?

**Gợi ý:** Cơ chế kiểm tra quyền tại thời điểm thực thi, session revocation, token TTL, job và credential.

**Câu 5.** Break-glass có nên phụ thuộc hoàn toàn vào IdP có thể gặp sự cố không?

**Gợi ý:** Đường dự phòng phải được thiết kế/kiểm thử theo kịch bản phụ thuộc; vẫn phải bảo vệ danh tính, credential và hậu kiểm.

**Câu 6.** Nếu người phê duyệt không liên lạc được trong sự cố nghiêm trọng, nhân viên có thể tự mở `allow_all` không?

**Gợi ý:** Không. Cần kênh khẩn cấp và ủy quyền thay thế đã chuẩn bị; điều kiện, giám sát và hậu kiểm phù hợp.

**Câu 7.** Vì sao một ticket hỗ trợ không tự cho phép xem toàn bộ lịch sử người dùng?

**Gợi ý:** Ticket chỉ là lý do công việc; phạm vi dữ liệu và quyền phải tương xứng với việc cần làm.

**Câu 8.** Quyền xem một bản ghi và quyền export toàn bộ có nên được coi là một không?

**Gợi ý:** Không. Export tạo bản sao lâu dài và có rủi ro khác, cần phạm vi/điều kiện riêng.

**Câu 9.** Ghi hình phiên truy cập có rủi ro privacy không?

**Gợi ý:** Có thể chứa dữ liệu cá nhân, secret hoặc thông tin nhân viên; cần minimization, bảo vệ quyền và thời hạn.

**Câu 10.** Hết hạn IAM role có xóa được CSV mà người dùng tải về không?

**Gợi ý:** Không. Phải quản lý bản sao xuất ra và kế hoạch xử lý theo mục đích.

**Câu 11.** Một job đã được enqueue khi quyền còn hiệu lực nhưng chạy sau khi quyền bị thu hồi. Cần xử lý thế nào?

**Gợi ý:** Kiểm tra policy và quyết định tại thời điểm thực thi, không chỉ khi tạo job.

**Câu 12.** Tại sao không nên dùng tài khoản break-glass cho công việc deploy thường kỳ?

**Gợi ý:** Biến đường khẩn thành quyền thường trực khó giám sát; nên xây JIT/quy trình vận hành phù hợp.

**Câu 13.** Khi vendor đã hoàn tất xử lý, cần làm gì ngoài việc đóng ticket?

**Gợi ý:** Thu hồi credential, session, quyền app/VPN, xác định bản xuất và bằng chứng offboarding.

**Câu 14.** Nếu dữ liệu đang bị hạn chế xử lý do quyền chủ thể hoặc legal hold, grant tạm có tự mở quyền dùng nó cho mục đích mới không?

**Gợi ý:** Không. Quyền truy cập hệ thống không bỏ qua ràng buộc mục đích, căn cứ và ngoại lệ hợp lệ.

**Câu 15.** KPI “100% ticket đóng đúng hạn” có chứng minh quyền tạm đã được thu hồi không?

**Gợi ý:** Không. Phải kiểm tra role, token, session, job và bản sao dữ liệu theo scope.

**Câu 16.** Một lần sử dụng break-glass không có incident ID. Cần kết luận ngay là vi phạm không?

**Gợi ý:** Cần điều tra tình huống, lý do, bằng chứng và quy trình thay thế; không tự coi hợp lệ hoặc sai phạm chỉ từ một trường metadata.

## 29. Checklist truy cập tạm thời và quyền khẩn cấp

### A. Trước khi cấp quyền

- [ ] Đã xác định công việc, mục đích và người chịu trách nhiệm.
- [ ] Đã thử phương án không cần quyền cao hoặc không cần dữ liệu cá nhân thật.
- [ ] Đã xác định dữ liệu, đối tượng, trường, hệ thống và môi trường cần thiết.
- [ ] Đã kiểm tra căn cứ/điều kiện xử lý và nghĩa vụ theo luật/hợp đồng áp dụng.
- [ ] Có đánh giá thêm cho dữ liệu nhạy cảm, trẻ em, người lao động hoặc người thứ ba khi cần.
- [ ] Đã xác định quyền đọc, ghi, xóa, export riêng; không dùng một role cho mọi thao tác.
- [ ] Có mã ticket/incident/purpose, owner và hồ sơ phê duyệt đúng thẩm quyền.
- [ ] Cửa sổ thời gian được xác định, không mặc định vô hạn.
- [ ] Đã xem điều kiện dữ liệu đang bị hạn chế hoặc yêu cầu quyền đang có hiệu lực.
- [ ] Nhà cung cấp/bên ngoài có vai trò và điều kiện truy cập đã được rà soát.
- [ ] Đã xác định cơ chế kiểm chứng và dữ liệu audit tối thiểu.

### B. Kích hoạt và vận hành

- [ ] Người dùng được xác thực và grant thuộc đúng danh tính.
- [ ] Quyền được cấp theo scope và mục đích đã phê duyệt.
- [ ] Điều kiện tăng cường như xác thực/giám sát được thực thi khi phù hợp.
- [ ] Không để client tự khai `is_approved=true` thay quyết định backend.
- [ ] Có kiểm tra quyền hiện hành khi thực hiện thao tác có rủi ro.
- [ ] Hạn chế export, copy dữ liệu, chuyển tới vendor/AI ngoài phạm vi.
- [ ] Log truy cập có đủ metadata nhưng không ghi nội dung nhạy cảm thừa.
- [ ] Có cảnh báo khi dùng quyền ngoài scope, ngoài giờ hoặc vượt hạn.
- [ ] Có cơ chế ngừng sớm nếu mục đích kết thúc, rủi ro tăng hoặc điều kiện không còn.
- [ ] Với break-glass, đã xác định tiêu chí khẩn, người được ủy quyền và kênh dự phòng.
- [ ] Không dùng break-glass thay thủ tục thông thường chỉ vì muốn nhanh.

### C. Kết thúc và hậu kiểm

- [ ] Role, token, session, credential, VPN và job liên quan được thu hồi/kiểm tra.
- [ ] Không chỉ dựa trạng thái ticket để khẳng định đã thu hồi.
- [ ] Đã đối chiếu thao tác với mục đích và scope được phép.
- [ ] Đã xem có xuất/chia sẻ hoặc tạo bản sao dữ liệu không.
- [ ] Đã xử lý bản sao tại file, ticket, log, cache, queue, AI/vendor theo quy tắc.
- [ ] Có chứng cứ kết quả, người review và phần còn tồn có owner rõ ràng.
- [ ] Bất thường hoặc xử lý sai được chuyển đúng quy trình sự cố/pháp lý khi cần.
- [ ] Quyền đã thu hồi không tái xuất hiện sau đồng bộ hoặc restore.
- [ ] Hồ sơ grant và audit có mục đích, quyền và thời hạn lưu phù hợp.
- [ ] Runbook được cập nhật từ bài học và diễn tập.

### D. Quản trị định kỳ

- [ ] Danh mục quyền đặc quyền thường trực được rà soát để giảm khi có thể.
- [ ] Có review đối với grant tạm kéo dài hoặc dùng break-glass lặp lại.
- [ ] Đã thử tình huống mất IdP/PAM/SSO trong môi trường an toàn.
- [ ] Cập nhật theo thay đổi API, cloud account, vendor, token hoặc dữ liệu nhạy cảm.
- [ ] Có theo dõi quyền quá hạn thực tế, session còn sống, xuất dữ liệu và sai lệch.
- [ ] Phân công rõ product, data owner, IAM/security, privacy/legal và người phê duyệt.
- [ ] Không tự coi quyền đã an toàn chỉ vì cấu hình có MFA hoặc hạn truy cập.

Checklist chỉ giúp đánh giá **mức độ hoàn thiện quy trình và kiểm soát**; nó không thay thế phân tích pháp lý, thẩm định riêng tư hay kiểm chứng rằng một hệ thống đang hoạt động đúng thực tế.

## 30. Kết luận

**Truy cập tạm thời và quyền khẩn cấp là hai cơ chế bổ sung nhau:** truy cập tạm giảm quyền thường trực khi cần xử lý một nhiệm vụ có kế hoạch hoặc có thể đánh giá; break-glass bảo đảm khả năng khôi phục trong sự cố nghiêm trọng khi đường thông thường không đủ. Cả hai phải được ràng buộc với **mục đích, dữ liệu, hành động, danh tính, thời gian, thẩm quyền, giám sát và cơ chế thu hồi**.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, quản trị quyền truy cập nội bộ chỉ đáng tin cậy khi đồng thời tôn trọng **giới hạn mục đích, giảm thu thập, căn cứ xử lý, minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý bên nhận, lưu giữ/xóa và đánh giá tác động**. Người có quyền cao có thể cần sửa hệ thống, nhưng điều đó không làm dữ liệu cá nhân trở thành nguồn được tùy ý sử dụng.

**Trước khi cấp một quyền tạm hoặc kích hoạt break-glass, hãy hỏi: “Ai cần thực hiện thao tác nào cho mục đích gì, có thể dùng ít dữ liệu và ít quyền hơn không, quyền sẽ hết hiệu lực thực sự khi nào và ai chứng minh được dữ liệu cùng phiên truy cập đã được kiểm soát sau sự kiện?”**
