# Kiểm tra hồ sơ hoạt động xử lý

## 1. Mục tiêu bài học và bối cảnh

**Hồ sơ hoạt động xử lý dữ liệu cá nhân** thường được gọi là **Record of Processing Activities (ROPA)** hoặc sổ đăng ký hoạt động xử lý. Hồ sơ này giúp tổ chức biết **dữ liệu của ai đang được xử lý, để làm gì, từ đâu đến, ai sử dụng, chia sẻ cho ai, lưu ở đâu, lưu bao lâu và được bảo vệ bằng những biện pháp gì**.

Một hồ sơ được điền đầy đủ trên biểu mẫu **không tự động phản ánh đúng thực tế**. Ví dụ, nhóm sản phẩm ghi “chỉ dùng email để gửi xác nhận”, nhưng ứng dụng lại gửi địa chỉ email trong sự kiện analytics, log lỗi và hệ thống hỗ trợ khách hàng. Hoặc hồ sơ ghi xóa sau một thời hạn đã phê duyệt, trong khi search index và bản xuất sang nhà cung cấp vẫn tồn tại lâu hơn. **Kiểm tra hồ sơ hoạt động xử lý** là đối chiếu có bằng chứng giữa những gì tổ chức khai báo, những gì chính sách yêu cầu và những gì hệ thống thực sự làm.

Bài học thuộc chương **Đánh giá và audit** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trong phạm vi bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu, ROPA là công cụ hỗ trợ **Privacy by Design**, xác định mục đích, tối thiểu hóa dữ liệu, minh bạch với chủ thể dữ liệu, thực thi quyền, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

1. Phân biệt ROPA với data inventory, data flow diagram, thông báo quyền riêng tư, bản đánh giá tác động và log kiểm toán.
2. Xây dựng phạm vi, tiêu chí và mẫu kiểm tra một hồ sơ hoạt động xử lý.
3. Kiểm tra tính **đầy đủ, đúng thực tế, nhất quán, có chủ sở hữu và cập nhật** của từng mục ROPA.
4. Đối chiếu nguồn dữ liệu, API, kho lưu trữ, SDK, log, nhà cung cấp và thực tế xóa dữ liệu với nội dung đã khai báo.
5. Ghi nhận phát hiện và bằng chứng theo nguyên tắc giảm thiểu dữ liệu, phân loại mức độ rủi ro và theo dõi khắc phục.
6. Thiết kế quy trình duy trì ROPA như **tài liệu sống** gắn với thay đổi sản phẩm, hệ thống và mục đích xử lý.

## 2. ROPA là gì và không phải là gì?

**Hoạt động xử lý** là một hoặc nhóm thao tác trên dữ liệu cá nhân phục vụ một mục đích cụ thể. Ví dụ: tạo tài khoản, xác thực người dùng, gửi thông báo, xử lý yêu cầu hỗ trợ, thống kê sản phẩm, lưu hồ sơ học tập hoặc điều tra gian lận. Tùy phạm vi áp dụng, hoạt động có thể được mô tả ở mức quy trình nghiệp vụ thay vì mỗi API hay mỗi câu SQL.

**Một mục ROPA** thường liên kết: đơn vị chịu trách nhiệm, mục đích, nhóm chủ thể dữ liệu, loại dữ liệu, nguồn, người nhận, căn cứ/điều kiện xử lý khi áp dụng, nơi lưu, thời hạn lưu và xóa, biện pháp bảo vệ, đường xử lý quyền dữ liệu và các liên kết đánh giá rủi ro.

### 2.1. Phân biệt các tài liệu liên quan

| Tài liệu | Câu hỏi chính | Giới hạn |
| --- | --- | --- |
| **ROPA** | Có những hoạt động xử lý nào, vì sao và được quản trị ra sao? | Không ghi đủ mọi request hoặc tự chứng minh cấu hình production. |
| **Data inventory / catalog** | Tập dữ liệu và các trường đang nằm ở kho nào? | Có thể không cho thấy mục đích, quyền chủ thể dữ liệu hoặc căn cứ xử lý. |
| **Data flow diagram** | Dữ liệu đi từ nguồn nào, qua biến đổi gì, tới nơi nhận nào? | Một luồng có thể phục vụ nhiều mục đích cần quản trị riêng. |
| **Thông báo quyền riêng tư** | Chủ thể dữ liệu được cung cấp thông tin gì về hoạt động xử lý? | Không thay thế hồ sơ nội bộ và chứng cứ kỹ thuật. |
| **DPIA/PIA** | Nguy cơ cho quyền và tự do cá nhân là gì; biện pháp giảm thiểu ra sao? | Không thay thế việc kiểm kê tất cả hoạt động có liên quan. |
| **Log và audit trail** | Sự kiện hoặc thao tác cụ thể xảy ra lúc nào, bởi ai? | Log có thể thiếu bối cảnh mục đích và có thể chứa dữ liệu cá nhân. |
| **Danh sách nhà cung cấp/hợp đồng** | Bên thứ ba nào được phép tham gia và với điều kiện nào? | Có hợp đồng không chứng minh hệ thống chỉ gửi đúng tập dữ liệu được phép. |

ROPA có thể là hệ thống quản trị, bảng dữ liệu, bộ biểu mẫu liên kết hoặc phần của một nền tảng GRC. **Hình thức không quan trọng bằng khả năng truy vết và kiểm chứng**. Một tổ chức nhỏ có thể dùng bảng có owner và lịch sử phiên bản; tổ chức lớn thường cần workflow phê duyệt, data lineage và liên kết tự động với inventory.

### 2.2. Phạm vi và nghĩa vụ phụ thuộc bối cảnh

Nội dung bắt buộc, đối tượng phải lập hồ sơ, thời hạn cập nhật và nghĩa vụ cung cấp ROPA **phụ thuộc luật, vai trò và phạm vi áp dụng**. Ví dụ, một tổ chức có thể đóng vai trò bên quyết định mục đích/phương tiện xử lý ở hoạt động này và bên xử lý theo chỉ dẫn ở hoạt động khác. Cần đối chiếu quy định, hợp đồng và chính sách được bộ phận có thẩm quyền xác định.

Các trường và mẫu trong bài là **khung thực hành để kiểm tra**, không phải một mẫu pháp lý hoàn chỉnh cho mọi quốc gia hoặc bằng chứng tự động đáp ứng bất kỳ điều khoản luật cụ thể nào.

## 3. Xác định đơn vị kiểm toán: kiểm một hoạt động chứ không chỉ một bảng

Trước khi kiểm, cần xác định **ranh giới nghiệp vụ** của hoạt động. Ví dụ “xử lý yêu cầu hỗ trợ khách hàng” có thể bao gồm:

- Người dùng gửi yêu cầu trên ứng dụng, email hoặc chatbot.
- API nhận thông tin, kiểm tra quyền và tạo ticket.
- Hệ thống hỗ trợ, công cụ tìm kiếm, log và báo cáo lưu bản sao hoặc metadata.
- Nhân viên và nhà cung cấp hỗ trợ được phép đọc theo vai trò.
- Hệ thống gửi thông báo trạng thái và ghi lại lịch sử xử lý.
- Dữ liệu ticket, tệp đính kèm, bản sao và log được giữ/xóa theo quy tắc tương ứng.

Nếu chỉ kiểm bảng **tickets** trong database, nhóm audit có thể bỏ qua nội dung gửi email, file upload, bản ghi trong CRM, kho object storage hoặc dữ liệu từ SDK.

### 3.1. Tách hoạt động theo mục đích

Một luồng thu thập có thể phục vụ nhiều mục đích:

| Dữ liệu đầu vào | Mục đích | Câu hỏi kiểm tra riêng |
| --- | --- | --- |
| Email liên hệ | Gửi xác nhận đặt lịch | Có đúng là cần email; giữ trong bao lâu? |
| Email liên hệ | Gửi tiếp thị | Có căn cứ và lựa chọn phù hợp, mục đích được minh bạch không? |
| Sự kiện thao tác | Chẩn đoán lỗi | Có thể dùng mã lỗi và request ID thay vì danh tính không? |
| Sự kiện thao tác | Phân tích hành vi lâu dài | Ai được quyền xử lý, loại ID nào được nối và có cần consent không? |

Không nên gộp thành một dòng “chúng tôi sử dụng dữ liệu để cải thiện dịch vụ” nếu các hoạt động có mục đích, người nhận, căn cứ xử lý, lựa chọn hoặc thời hạn lưu khác nhau đáng kể. Đồng thời, cũng không bắt buộc tạo một bản ROPA riêng cho mọi sự kiện kỹ thuật nhỏ nếu mức chi tiết đó không giúp quản trị.

## 4. Những trường nên có để hồ sơ kiểm chứng được

Thiết kế trường phụ thuộc vai trò và yêu cầu áp dụng, nhưng một mục hồ sơ có thể cần những nhóm thông tin sau:

| Nhóm thông tin | Ví dụ nội dung | Kiểm tra gì? |
| --- | --- | --- |
| **Định danh hoạt động** | processing_activity_id, tên, mô tả, phiên bản | Có trùng lặp, bỏ sót, mô tả quá chung hoặc không thể truy vết? |
| **Chủ sở hữu và vai trò** | Business owner, system owner, bộ phận quyết định mục đích, bên xử lý | Ai chịu trách nhiệm cập nhật và giải đáp phát hiện? |
| **Mục đích cụ thể** | Xác nhận lịch, xử lý khiếu nại, chống gian lận | Mục đích có phù hợp với dữ liệu và hành vi thật? |
| **Căn cứ/điều kiện xử lý** | Policy/legal basis ref, consent requirement, điều kiện dữ liệu nhạy cảm nếu có | Được thẩm quyền xác định cho đúng hoạt động và thị trường? |
| **Nhóm chủ thể dữ liệu** | Người dùng, khách hàng, nhân viên, trẻ em, người đại diện | Có nhóm nào bị bỏ sót? |
| **Loại và trường dữ liệu** | Email, ID tài khoản, vị trí, nội dung yêu cầu, log metadata | Có thu các trường không cần thiết hoặc dữ liệu suy ra chưa khai báo? |
| **Nguồn dữ liệu** | Form, API, SDK, đối tác, dữ liệu mua/nhận, kết quả suy luận | Có dữ liệu từ nguồn mới hoặc không đúng thông báo? |
| **Thao tác xử lý** | Thu, lưu, đọc, kết hợp, phân tích, xuất, xóa | Có profiling, tìm kiếm, gợi ý, AI hoặc xử lý tự động chưa ghi nhận? |
| **Bên nhận và nơi đến** | Đội nội bộ, vendor, processor, đối tác, dịch vụ cloud | Có endpoint/exporter hoặc luồng chuyển tiếp chưa được công bố? |
| **Vị trí/vùng xử lý** | Kho lưu và vùng triển khai liên quan | Có dữ liệu xử lý xuyên biên giới hoặc bản sao ngoài phạm vi đã đánh giá? |
| **Thời hạn lưu và xóa** | Policy ID, sự kiện bắt đầu tính, thời hạn, ngoại lệ | Đã kiểm cả index, log, cache, export, backup và nhà cung cấp? |
| **Biện pháp bảo vệ** | RBAC, mã hóa, tokenization, kiểm toán truy cập, logging rules | Có bằng chứng triển khai/hiệu lực, không chỉ cam kết? |
| **Quyền chủ thể dữ liệu** | Đầu mối, khả năng tìm dữ liệu, trả lời yêu cầu, ngoại lệ được phép | Có xử lý được trên tất cả nguồn và bên nhận? |
| **Đánh giá rủi ro và tham chiếu** | DPIA/PIA ref, security review, data contract, vendor assessment | Điều kiện phải đánh giá đã được kích hoạt và xử lý? |
| **Quản trị hồ sơ** | Last reviewed, approver, nguồn chứng cứ, trạng thái, next review | Hồ sơ còn được sở hữu và cập nhật sau thay đổi hệ thống? |

**Đừng dùng trạng thái “đã điền” thay cho “đã kiểm chứng”.** Ví dụ trường **retention = 90 ngày** chỉ là một lời khai nếu chưa xác định được cơ chế xóa, nơi lưu và bằng chứng chạy thực tế. Trường **recipient = nội bộ** có thể sai nếu crash SDK đã gửi dữ liệu tới nhà cung cấp ngoài.

## 5. Một mẫu ROPA tự chứa với dữ liệu giả lập

Giả sử có ứng dụng hư cấu **LearnBridge** cho phép học viên đăng ký khóa học và làm bài tập. Một hoạt động xử lý là **gửi xác nhận đăng ký khóa học**.

~~~yaml
processing_activity_id: PA-COURSE-001
activity_name: Gửi xác nhận đăng ký khóa học
purpose_id: course_registration_confirmation
business_owner: product-enrollment
system_owner: enrollment-platform
controller_processor_role: needs_legal_confirmation
data_subject_categories:
  - learner
data_categories:
  - learner_account_ref
  - contact_email
  - course_ref
sources:
  - enrollment_form
  - enrollment_api
operations:
  - collect
  - store
  - generate_message
  - transmit
recipients:
  - transactional_email_provider
destinations:
  - enrollment_database
  - email_delivery_service
legal_policy_reference: PRIV-POLICY-EXAMPLE-04
retention_policy_reference: RET-ENROLLMENT-EXAMPLE-02
security_controls:
  - access_role_scoping
  - encrypted_transport
  - restricted_export
rights_process_reference: DSR-EXAMPLE-01
assessment_reference: REVIEW-EXAMPLE-27
last_reviewed: "2026-11-30"
status: under_review
~~~

Đây là **mẫu giả lập để minh họa cách tổ chức dữ liệu**, không phải hồ sơ một tổ chức thật. Một số giá trị cố ý đặt **needs_legal_confirmation** và **under_review** để nhắc rằng còn quyết định chuyên môn cần kiểm chứng. Không tự thay bằng **approved** chỉ để biểu mẫu có đủ trường.

### 5.1. Kiểm tra hồ sơ giả lập bằng câu hỏi đúng

Ví dụ hồ sơ ghi **contact_email**, nhưng sự kiện analytics khi đăng ký còn chứa **địa chỉ IP, installation ID và course_ref**. Người kiểm tra cần xác định dữ liệu đó có phục vụ **một hoạt động xử lý khác**, có được kê khai và có căn cứ xử lý phù hợp hay không. Không nên tùy tiện bổ sung mọi trường vào dòng “gửi xác nhận” để hợp thức hóa một mục đích analytics chưa được đánh giá.

Nếu nhà cung cấp email gửi thông điệp qua một hệ thống phụ trợ khác hoặc có bản sao log của nội dung thư, cần xác định trách nhiệm kiểm kê bên nhận, bảo vệ và lưu giữ dữ liệu theo chính sách. Điều này có thể dẫn đến **bổ sung một nơi nhận**, **chỉnh data flow**, hoặc **tạo một hoạt động riêng**, tùy bản chất xử lý.

## 6. Quy trình kiểm tra ROPA từ đầu đến cuối

~~~mermaid
flowchart TD
    A[Xác định mục tiêu, vai trò và phạm vi audit] --> B[Chọn hoạt động xử lý và hồ sơ hiện tại]
    B --> C[Thu thập bằng chứng cấu hình, luồng dữ liệu, hợp đồng]
    C --> D[Đối chiếu ROPA với vận hành thực tế]
    D --> E[Kiểm mục đích, dữ liệu, quyền, bên nhận, lưu giữ]
    E --> F{Phát hiện sai lệch hoặc thiếu bằng chứng?}
    F -- Có --> G[Ghi finding, tác động, owner và remediation]
    F -- Không --> H[Ghi verified scope và giới hạn kiểm tra]
    G --> I[Khắc phục kiểm soát và cập nhật hồ sơ đúng thực tế]
    I --> J[Kiểm tra lại và lưu chứng cứ]
    H --> K[Review và phê duyệt trong phạm vi có thẩm quyền]
    J --> K
    K --> L[Theo dõi thay đổi và tái kiểm định kỳ]
~~~

### Bước 1 — Xác định phạm vi và tiêu chí

Việc kiểm toán nên có **phạm vi được phê duyệt**: loại hoạt động, sản phẩm, tổ chức phụ trách, dữ liệu và thị trường liên quan; giai đoạn kiểm; mục đích kiểm; quyền truy cập vào bằng chứng; thời hạn hoàn tất và các tiêu chuẩn chính sách áp dụng.

Xác định **bên kiểm toán** có đủ độc lập hay không so với nhóm lập hồ sơ để giảm rủi ro tự xác nhận. Với hoạt động rủi ro cao, nên có chuyên gia quyền riêng tư hoặc bên được phân công phù hợp tham gia. Không giả định mỗi cuộc kiểm tra nội bộ đều là một cuộc kiểm toán độc lập đáp ứng toàn bộ nghĩa vụ pháp luật.

### Bước 2 — Chọn mẫu hoạt động theo rủi ro

Nếu không thể kiểm mọi hoạt động trong một đợt, ưu tiên:

1. Hoạt động xử lý **dữ liệu nhạy cảm** hoặc liên quan đến trẻ em.
2. Hoạt động thu thập nhiều loại dữ liệu, liên kết lâu dài hoặc profiling.
3. Luồng chia sẻ cho vendor, chuyển dữ liệu sang khu vực khác, export hoặc public API.
4. Hệ thống vừa thay SDK, kiến trúc, nhà cung cấp, mục đích hoặc quy tắc retention.
5. Nơi từng có phát hiện audit, yêu cầu dữ liệu thất bại hoặc sự cố.
6. Hoạt động không có owner rõ ràng, chưa review lâu hoặc chưa có bằng chứng.

Việc lấy mẫu cần **ghi rõ phương pháp và giới hạn**. Kiểm một mẫu không chứng minh rằng tất cả hoạt động trong tổ chức đều đã được kê khai đúng.

### Bước 3 — Thu thập nguồn thông tin độc lập

Đối chiếu nội dung ROPA với tài liệu và dữ liệu vận hành có thể kiểm tra:

| Nguồn | Điều cần đối chiếu |
| --- | --- |
| Phỏng vấn business owner, product owner | Mục đích thật, đối tượng sử dụng, tính năng tùy chọn hoặc bắt buộc, thay đổi mới |
| API/data contract, schema và source mapping | Loại dữ liệu thực thu, trường tự do, dữ liệu suy ra, cơ chế forwarding |
| Cơ sở dữ liệu, data catalog, search index | Bảng/collection, các bản sao, vị trí lưu và người có quyền |
| Mobile/web SDK và event catalog | Auto-collection, telemetry, địa chỉ đích, ID ổn định, dữ liệu quảng cáo |
| Cloud infrastructure và data pipeline | Bucket, queue, job ETL, vùng xử lý, data export, backup |
| Danh mục vendor, hợp đồng và cấu hình integration | Bên nhận, vai trò, mục đích chia sẻ, điều kiện hợp đồng |
| Thông báo quyền riêng tư và consent config | Mục đích được công bố, cách lựa chọn được thực thi |
| DSR workflow và retention jobs | Khả năng truy xuất/chỉnh sửa/xóa và chứng cứ thực hiện |
| Quyền RBAC, audit và lịch sử thay đổi | Ai xem hoặc xuất dữ liệu; quyền đã được kiểm chứng ra sao |
| DPIA/PIA, threat model và incident record | Rủi ro và biện pháp đã xác định; điều kiện cần đánh giá lại |

**Không chỉ tin vào một tài liệu do cùng một nhóm tự điền.** Cần có đối chiếu giữa lời khai nghiệp vụ và ít nhất một nguồn độc lập phù hợp với câu hỏi đang kiểm. Một cuộc kiểm tra cấu hình tốt vẫn có thể cần thử runtime; thử một mẫu runtime tốt vẫn có thể bỏ sót luồng ít xảy ra.

### Bước 4 — Truy theo từng giai đoạn của dữ liệu

Với từng mục đích, lần theo:

**Nguồn thu thập → API/SDK → lớp xử lý → kho chính → hệ thống phân tích/tìm kiếm → nhà cung cấp → bản sao và export → hết hạn/xóa.**

Ở mỗi bước xác nhận: loại trường, bản ghi có thể nhận diện, quyền xử lý, người nhận, cơ chế bảo vệ và chính sách lưu giữ. Đừng bỏ qua:

- Debug log và APM span có thể giữ request body hoặc ID.
- Email, thông báo push và support ticket có thể sao chép dữ liệu gốc.
- Cache, search index, data warehouse và bảng tổng hợp có thể tồn tại lâu hơn nguồn.
- Backup, archive và export sang đối tác có cách xóa khác cơ sở dữ liệu chính.
- Luồng tự động giữa các microservices có thể thực hiện xử lý ngoài mục đích được ghi.

### Bước 5 — Đánh giá từng nội dung và ghi bằng chứng

Mỗi nội dung kiểm tra nên có kết quả **MATCH / GAP / NOT_VERIFIED / NOT_APPLICABLE**, hoặc bộ trạng thái tương đương được thống nhất; kèm **evidence reference**, người kiểm, ngày kiểm và phần chưa thể kết luận. Không dùng “đã hỏi owner” làm bằng chứng duy nhất để xác nhận mọi phần đã đạt.

### Bước 6 — Xử lý sai lệch theo bản chất rủi ro

Phát hiện ROPA chưa đầy đủ có thể yêu cầu **cập nhật tài liệu**, nhưng nếu hệ thống đang thu hoặc chia sẻ dữ liệu ngoài mục đích, chỉ sửa ROPA là **không đủ**. Có thể cần:

- Ngừng thu thập không cần thiết và sửa event schema.
- Điều chỉnh quyền, consent, thông báo hoặc ranh giới xử lý theo quyết định có thẩm quyền.
- Khắc phục cấu hình SDK, log, exporter hoặc vendor.
- Xác minh và xử lý dữ liệu đã thu trong quá khứ theo chính sách.
- Đánh giá lại tác động quyền riêng tư hoặc kích hoạt quy trình sự cố khi điều kiện phù hợp.

### Bước 7 — Kiểm chứng khắc phục và quản trị phiên bản

Sau khi sửa, kiểm tra lại **hành vi thật và hồ sơ**. Lưu số phiên bản hệ thống, ROPA, ngày xác minh, kết quả và bằng chứng. Cập nhật owner, lịch review và tiêu chí tái kiểm khi có thay đổi. Không xóa mất dấu vết các sai lệch trước đó chỉ để trạng thái hồ sơ trông “đạt”.

## 7. Kiểm tra tính đầy đủ: có bỏ sót hoạt động xử lý không?

Sai lệch lớn nhất của ROPA đôi khi **không nằm trong một trường đã có**, mà là **một hoạt động hoàn toàn chưa được ghi nhận**.

### 7.1. Tìm hoạt động còn thiếu

Đối chiếu danh sách ROPA với:

- Danh mục sản phẩm, tính năng đang chạy và các biểu mẫu thu thập.
- Dòng sự kiện từ hệ thống analytics, marketing attribution và A/B testing.
- API tạo dữ liệu, batch job, scheduled report và luồng đồng bộ qua đối tác.
- Dữ liệu nhập từ vendor, kết quả enrichment, scoring và profiling.
- Cơ chế camera, location, microphone, push, file upload, OCR hoặc AI.
- Hoạt động sử dụng dữ liệu cho huấn luyện, đánh giá hoặc kiểm tra mô hình nếu có.
- Ticket hỗ trợ, nhập/xuất CSV và thao tác thủ công của nhân viên.
- Hệ thống đã dừng chức năng nhưng vẫn giữ dữ liệu trong archive hoặc backup.

**Ví dụ:** Một SDK đo quảng cáo có endpoint riêng, nhưng ROPA chỉ ghi “phân tích sử dụng ứng dụng”. Cần xác định SDK còn xử lý ID thiết bị, IP và sự kiện phục vụ mục đích quảng cáo/attribution hay không; nếu có, hoạt động hoặc mục đích có thể đang thiếu và cần được kiểm tra riêng.

### 7.2. Kiểm cả các hoạt động đã ngừng

Một tính năng đã tắt không đồng nghĩa dữ liệu đã biến mất. Nếu dữ liệu cũ vẫn được lưu, truy vấn, xuất hoặc có khả năng khôi phục, cần tiếp tục quản trị **mục đích còn lại, quyền truy cập, lưu giữ và xóa**. Khi chuyển một mục ROPA sang trạng thái retired, phải xác định cách quản trị dữ liệu tồn dư và trách nhiệm của owner.

## 8. Kiểm tra mục đích, căn cứ và tính minh bạch

### 8.1. Mục đích có đủ cụ thể không?

Các cụm như “phục vụ kinh doanh”, “cải thiện dịch vụ” hoặc “an toàn” có thể quá rộng nếu chúng che giấu những hoạt động khác nhau về dữ liệu và quyền. Hãy hỏi:

1. Kết quả nghiệp vụ nào cần đạt?
2. Những trường nào thực sự cần; có thể thay bằng số liệu tổng hợp không?
3. Dữ liệu có được sử dụng lại cho mục đích mới không?
4. Việc xử lý có liên quan profiling, gợi ý cá nhân hóa, đánh giá tự động hay tiếp thị không?
5. Mục đích nào là thiết yếu, mục đích nào tùy chọn và cơ chế lựa chọn tương ứng là gì?

**Không dùng consent như một nhãn mặc định cho mọi hoạt động.** Căn cứ hoặc điều kiện xử lý phải phù hợp với quy định áp dụng và được bộ phận có thẩm quyền xác định. Nếu một hoạt động dựa vào sự đồng ý, cần xác minh giao diện, bằng chứng chấp thuận theo mục đích, khả năng từ chối/rút lại và hiệu lực ở API, SDK, queue và vendor. Nếu dùng căn cứ khác, kiểm đúng các điều kiện của căn cứ đó thay vì đánh dấu “không có consent” là lỗi một cách máy móc.

### 8.2. ROPA có nhất quán với thông báo quyền riêng tư?

Lập bảng đối chiếu:

| Điều cần đối chiếu | Câu hỏi |
| --- | --- |
| Nhóm dữ liệu | Thông báo cho người dùng có bao quát loại dữ liệu được thu thực tế không? |
| Mục đích | Có hoạt động trong ROPA chưa được minh bạch phù hợp không? |
| Bên nhận | SDK, cloud và vendor thật có khớp với mô tả chia sẻ không? |
| Quyền và lựa chọn | Người dùng có thực hiện được lựa chọn được giới thiệu không? |
| Thời hạn | Mô tả giữ/xóa có phù hợp cơ chế thật không? |
| Quyền chủ thể dữ liệu | Đường yêu cầu xem/sửa/xóa có hoạt động trên các kho liên quan không? |

Một bản thông báo nói “không chia sẻ cho bên quảng cáo” nhưng công cụ attribution vẫn gửi định danh thiết bị tới nhà cung cấp là **khoảng trống cần điều tra**. Đừng chỉ cập nhật văn bản thông báo để hợp thức hóa hoạt động không phù hợp; cần đánh giá lại **mục đích, căn cứ, quyền và thiết kế kỹ thuật**.

## 9. Đối chiếu data minimization với thực tế kỹ thuật

Giả sử mục đích chỉ là gửi email xác nhận đăng ký. ROPA có thể ghi:

~~~text
Mục đích: Gửi xác nhận
Trường dự kiến: account_ref, contact_email, course_ref
Đích dự kiến: dịch vụ email giao dịch
~~~

Nhưng kiểm cấu hình giả lập cho thấy:

~~~json
{
  "event": "enrollment_completed",
  "account_ref": "synthetic-account-42",
  "contact_email": "learner@example.test",
  "course_ref": "course-07",
  "raw_form": "...",
  "installation_id": "synthetic-install-id"
}
~~~

Ở đây **raw_form** và **installation_id** có thể vượt phạm vi cần cho mục đích gửi xác nhận. Người kiểm tra phải xác minh event này được gửi đi đâu, liệu tồn tại mục đích khác hợp lệ hay không, và cơ chế thu thập nào cần sửa. Không kết luận vi phạm chỉ từ tên trường nếu chưa biết ngữ cảnh; đồng thời không tự mặc định mọi dữ liệu SDK thu tự động là cần thiết.

### 9.1. Đối chiếu theo từng nơi lưu, không chỉ payload đầu tiên

| Điểm kiểm | Nội dung so với ROPA |
| --- | --- |
| Form/UI | Trường bắt buộc, tùy chọn, mặc định và nội dung tự do |
| API | Payload client gửi, validation, trường backend bổ sung |
| Database | Schema, trường phát sinh, dữ liệu suy ra, index |
| Queue/event bus | Thông điệp có thêm ID, nội dung, header hoặc metadata? |
| Search/analytics | Từ điển gợi ý, phân nhóm, profiling và dữ liệu nối qua nhiều hoạt động |
| Log/APM | Request, exception, trace và dữ liệu liên quan có bị nhân bản? |
| Vendor/export | Trường thực gửi, endpoint, mục đích và điều kiện xử lý |

Khi kiểm tra runtime, chỉ dùng **tài khoản/dữ liệu thử được cấp phép**, ưu tiên schema, cấu hình và thống kê tổng hợp. Không xuất hàng loạt hồ sơ người thật để chứng minh một trường tồn tại.

## 10. Kiểm tra bên nhận, vai trò và luồng chia sẻ

**Recipient** không chỉ là một tên nhà cung cấp trong hợp đồng. Phải biết dữ liệu thực tế đi tới sản phẩm/dịch vụ nào, ai có quyền truy cập, chuyển tiếp, lưu giữ và dùng cho mục đích gì.

### 10.1. Các đường chia sẻ thường bị bỏ qua

- Tích hợp CRM, công cụ hỗ trợ khách hàng, email/push, analytics và crash reporting.
- Chuyển log, trace hoặc alert sang hệ thống SIEM/APM ngoài tổ chức.
- Data warehouse, dashboard BI, export CSV và báo cáo cho đối tác.
- Xử lý bởi nhà thầu, nhóm vận hành hoặc dịch vụ cloud theo các vai trò khác nhau.
- Các công cụ tạo nội dung, dịch vụ AI hoặc pipeline đánh giá mô hình nếu chúng nhận dữ liệu cá nhân.
- Công cụ sandbox/test có bản sao dữ liệu production.

Một tổ chức có thể là **bên quyết định mục đích/phương tiện** đối với dữ liệu khách hàng nhưng lại **xử lý theo chỉ dẫn** đối với dữ liệu của khách hàng doanh nghiệp ở một sản phẩm khác. Đừng suy vai trò chỉ từ tên công ty hoặc từ hợp đồng cloud; cần xác định theo hoạt động cụ thể.

### 10.2. Câu hỏi về dịch vụ bên thứ ba

| Câu hỏi kiểm tra | Bằng chứng nên đối chiếu |
| --- | --- |
| Bên nhận được khai báo đúng chưa? | ROPA, danh mục vendor, network egress và cấu hình exporter |
| Mục đích/chỉ dẫn được xác định chưa? | Data processing terms, service description, dữ liệu gửi thật |
| Nơi xử lý và chuyển tiếp có được xác định không? | Vùng lưu, cấu hình nhà cung cấp, thông tin về các bên xử lý tiếp theo theo thỏa thuận |
| Người có quyền truy cập là ai? | RBAC, vendor console, API key, tài khoản dịch vụ |
| Có thể đáp ứng yêu cầu xóa hoặc hạn chế sử dụng? | Quy trình DSR, retention, vendor deletion capability, kết quả kiểm tra |
| Điều gì xảy ra khi chấm dứt hợp đồng? | Kế hoạch trả/xóa dữ liệu, trách nhiệm về bản sao và bằng chứng |

Nếu dữ liệu chuyển tới một khu vực pháp lý khác, cần xem **điều kiện chuyển dữ liệu và các biện pháp phù hợp theo luật áp dụng**, thay vì dùng một checklist chung thay cho tư vấn chuyên môn.

## 11. Đối chiếu retention, deletion và quyền chủ thể dữ liệu

Một ROPA ghi “lưu dữ liệu 90 ngày” cần làm rõ:

- **Thời điểm bắt đầu tính:** từ lúc thu thập, kết thúc dịch vụ, đóng ticket, hết hợp đồng hay mốc khác?
- **Loại dữ liệu:** dữ liệu nghiệp vụ, log an ninh, bằng chứng đồng ý hoặc hồ sơ kiểm toán có chung thời hạn không?
- **Nơi lưu:** DB, search index, object storage, cache, analytics, vendor, backup và bản xuất.
- **Sự kiện xóa:** job chạy định kỳ, API xóa theo yêu cầu, lifecycle rule hoặc thao tác có kiểm soát.
- **Ngoại lệ:** nghĩa vụ pháp lý, điều tra hoặc tranh chấp có thể yêu cầu giữ một số dữ liệu trong phạm vi và thời hạn phù hợp.
- **Khả năng kiểm chứng:** có bằng chứng đối soát dữ liệu hết hạn/xóa đúng nơi không?

### 11.1. Ví dụ: chính sách và vận hành không khớp

Giả sử hồ sơ ghi **ticket hỗ trợ được xóa sau khi hết thời hạn được phê duyệt**, nhưng bộ phận audit phát hiện bản sao trên search index không có cơ chế hết hạn tương ứng. Đây không chỉ là một lỗi điền biểu mẫu: hệ thống đã không thực hiện đầy đủ nguyên tắc quản trị vòng đời dữ liệu. Cần có owner sửa chính sách index, kiểm tra dữ liệu đã tồn tại và xác minh lại sau khắc phục.

**Không tự ý xóa dữ liệu production** trong quá trình audit; việc xóa dữ liệu thực tế phải theo quyền hạn, nghĩa vụ lưu giữ chứng cứ và quy trình thay đổi phù hợp.

### 11.2. Khả năng thực thi quyền dữ liệu

ROPA có thể liên kết tới quy trình thực hiện yêu cầu truy cập, sửa, xóa, hạn chế xử lý, rút lại đồng ý và các quyền khác theo quy định áp dụng. Người kiểm tra cần xác minh:

1. Có **nguồn định danh và cách tìm dữ liệu** của người yêu cầu hợp lệ trong các hệ thống liên quan?
2. Có kiểm tra người yêu cầu và **thẩm quyền đại diện** khi cần, đặc biệt với dữ liệu trẻ em?
3. Có cơ chế thực thi yêu cầu trên dữ liệu đã chia sẻ cho nhà cung cấp hoặc xuất ra ngoài?
4. Có cách quản lý ngoại lệ giữ lại hợp lệ, giảm quyền sử dụng dữ liệu còn giữ và giải thích cho người yêu cầu?
5. Có bằng chứng về kết quả và thời hạn xử lý theo **quy tắc áp dụng** thay vì một lời xác nhận từ giao diện?

Không mặc định mọi loại log đều được xóa trực tiếp theo một yêu cầu, hoặc mọi bản ghi đều có thể giữ vô hạn; cần đánh giá mục đích và nghĩa vụ cụ thể.

## 12. Kiểm tra biện pháp bảo vệ và đánh giá tác động

ROPA thường có dòng “mã hóa, RBAC, bảo mật tiêu chuẩn”. Những từ đó không chứng minh mức kiểm soát đã được thực thi.

### 12.1. Từ mô tả sang bằng chứng

| Kiểm soát khai báo | Câu hỏi kiểm chứng | Bằng chứng phù hợp |
| --- | --- | --- |
| Mã hóa khi truyền | Dữ liệu giữa client, API và vendor có kết nối bảo vệ thích hợp không? | Cấu hình TLS, endpoint và kết quả kiểm thử được cấp phép |
| Mã hóa lưu trữ | Kho dữ liệu liên quan có cơ chế bảo vệ và quản lý khóa phù hợp không? | Cấu hình storage, quyền quản trị khóa, báo cáo kiểm tra |
| Ít quyền nhất | Có người/nhóm xem hoặc export ngoài nhu cầu không? | Ma trận role, thử tài khoản có quyền giả lập, audit access |
| Log an toàn | Token, email, request body hoặc dữ liệu nhạy cảm có xuất hiện trong log không? | Cấu hình logger/collector, event test đã giảm dữ liệu |
| Giả danh hóa | Mã hóa hoặc token có thể được nối về danh tính và ai giữ ánh xạ? | Thiết kế mapping, quyền truy cập và chính sách lưu |
| Phân tách dữ liệu | Dữ liệu của tenant này có bị đọc từ tenant khác qua API/search/cache không? | Test phân quyền đa tenant và kiểm đường export |
| Giám sát và ứng phó | Có phát hiện truy cập bất thường và quy trình sự cố không? | Playbook, test tabletop, alert rule và lịch sử đánh giá |

### 12.2. Liên kết với DPIA/PIA

ROPA trả lời **đang xử lý gì và ở đâu**; DPIA/PIA giúp đánh giá **những rủi ro quyền riêng tư và biện pháp giảm thiểu**. Khi kiểm ROPA, cần nhận diện dấu hiệu có thể yêu cầu đánh giá hoặc đánh giá lại theo chính sách/quy định áp dụng, chẳng hạn:

- Thu thập dữ liệu rất nhạy cảm, dữ liệu trẻ em hoặc vị trí chính xác.
- Giám sát, theo dõi hành vi hay liên kết dữ liệu quy mô lớn.
- Profiling hoặc quyết định tự động có tác động đáng kể.
- Chia sẻ mới cho đối tác, mục đích mới hoặc kỹ thuật mới.
- Thay đổi quan trọng ở vòng đời lưu giữ, cơ chế bảo vệ hoặc quyền truy cập.

Không kết luận mọi tình huống nêu trên **đương nhiên** bắt buộc làm DPIA ở mọi nơi; cần áp dụng tiêu chí và thẩm quyền theo thị trường và hoạt động liên quan. Một liên kết DPIA hiện có cũng không đủ nếu bản đánh giá đã lỗi thời so với kiến trúc mới.

## 13. Bằng chứng audit: thu đủ nhưng không tạo thêm rủi ro

Kiểm tra hồ sơ hoạt động xử lý có thể đòi hỏi xem nhiều hệ thống chứa PII. Người kiểm toán cần bảo vệ chứng cứ như chính dữ liệu đang kiểm.

### 13.1. Gói bằng chứng tối thiểu

Một kết quả kiểm tra có thể ghi:

~~~json
{
  "audit_id": "AUD-EXAMPLE-2026-07",
  "processing_activity_id": "PA-COURSE-001",
  "control_id": "CTRL-ROPA-RECIPIENTS",
  "test_id": "TEST-RECIPIENT-04",
  "result": "GAP",
  "tested_at": "2026-11-30T03:00:00Z",
  "environment": "approved-test",
  "activity_record_version": "ropa-v4",
  "system_build_version": "enrollment-example-build",
  "evidence_refs": [
    "EV-DATAFLOW-07",
    "EV-SDK-CONFIG-02"
  ],
  "finding_summary": "Phát hiện nơi nhận analytics giả lập chưa có trong phạm vi khai báo",
  "owner_role": "product-data-owner",
  "review_state": "OPEN",
  "limitations": "Chưa xác minh các lần gửi batch khi ứng dụng offline"
}
~~~

Các giá trị ở đây **đều giả lập**. Gói này có mã liên kết thay vì bản chụp hồ sơ người học. Những dữ liệu nhạy cảm bắt buộc phải lưu làm chứng cứ cần có kho riêng với phân quyền, lịch sử truy cập, thời hạn và nguyên tắc chia sẻ phù hợp.

### 13.2. Nguyên tắc thu chứng cứ

- Ưu tiên **cấu hình, schema, hợp đồng dữ liệu, kết quả kiểm bằng tài khoản thử và thống kê tổng hợp**.
- Không tải hàng loạt dữ liệu khách hàng thật về thiết bị cá nhân hoặc dán token, email, nội dung hồ sơ vào ticket.
- Ghi **nguồn, người kiểm, phạm vi, phiên bản, thời điểm, phương pháp và giới hạn**.
- Khi có bằng chứng bị che để chia sẻ, lưu bản nguyên gốc theo quy trình được phép nếu thật sự cần, tách quyền truy cập bản gốc và bản đã biên tập.
- Phân biệt **không tìm thấy trong mẫu** với **đã chứng minh không tồn tại**.
- Nếu thấy dấu hiệu sự cố dữ liệu cá nhân hoặc bí mật bị lộ, áp dụng **quy trình ứng phó** thay vì tiếp tục sao chép hoặc điều tra ngoài quyền.

### 13.3. Kết quả audit có nhiều mức

| Trạng thái | Cách hiểu |
| --- | --- |
| **MATCH** | Thông tin ROPA khớp bằng chứng trong phạm vi đã kiểm. |
| **GAP** | Có khác biệt đáng kể hoặc thiếu kiểm soát đã được xác nhận. |
| **NOT_VERIFIED** | Chưa đủ quyền, dữ liệu, chứng cứ hoặc phương pháp để kết luận. |
| **NOT_APPLICABLE** | Không áp dụng theo phạm vi đã xác minh, có lý do rõ ràng. |
| **REMEDIATED_PENDING_RETEST** | Đã báo sửa nhưng chưa xác nhận lại hiệu lực. |
| **CLOSED_VERIFIED** | Khắc phục được kiểm chứng, hồ sơ và hệ thống nhất quán theo phạm vi. |

Không gán **MATCH** chỉ vì owner đã xác nhận qua email; cũng không gán **NOT_APPLICABLE** chỉ vì chưa tìm thấy thông tin.

## 14. Ghi finding, ưu tiên và kế hoạch khắc phục

Mỗi phát hiện nên có **finding ID, activity ID, lĩnh vực, mô tả sai lệch, expected vs actual, bằng chứng, tác động, mức ưu tiên, owner, hành động, thời hạn, phương pháp kiểm lại và trạng thái**.

### 14.1. Phân biệt lỗi tài liệu và lỗi vận hành

| Tình huống | Bản chất chính | Hướng xử lý |
| --- | --- | --- |
| ROPA thiếu tên kho dữ liệu mới nhưng luồng xử lý vẫn đúng chính sách | Thiếu cập nhật hồ sơ | Cập nhật inventory/ROPA, owner và quy trình change management. |
| ROPA ghi chỉ có email nhưng SDK gửi thêm định danh cho analytics không được duyệt | Hoạt động xử lý có thể vượt mục đích | Đánh giá tính phù hợp, chặn/giảm luồng, kiểm dữ liệu đã gửi và cập nhật hồ sơ sau khi có quyết định. |
| ROPA ghi xóa sau thời hạn nhưng index chưa có lifecycle | Kiểm soát retention chưa được thực thi | Sửa hệ thống, xử lý bản cũ và kiểm lại trước khi đóng finding. |
| ROPA khai người có quyền đọc là nhóm hỗ trợ, nhưng role viewer rộng xem được dữ liệu thô | Kiểm soát quyền truy cập chưa hiệu quả | Sửa RBAC, kiểm hoạt động truy cập đã xảy ra và đánh giá sự cố nếu cần. |
| Bằng chứng retention không thể truy xuất do quyền audit chưa được cấu hình | Chưa xác minh | Thiết lập đường cung cấp chứng cứ an toàn; không tự kết luận sai hay đúng. |

### 14.2. Mức ưu tiên theo rủi ro

Một phân loại nội bộ có thể cân nhắc:

- **Khẩn cấp:** Bằng chứng dữ liệu nhạy cảm đang chia sẻ trái quyền, truy cập không được phép hoặc sự cố cần phản ứng ngay.
- **Cao:** Hoạt động xử lý quan trọng chưa có căn cứ/điều kiện cần thiết, thiếu kiểm soát trên luồng lớn, sai phạm vi vendor hoặc retention đáng kể.
- **Trung bình:** Hồ sơ lỗi thời gây thiếu minh bạch hoặc thiếu khả năng thực thi quyền, nhưng chưa thấy phơi lộ trực tiếp; cần khắc phục có thời hạn.
- **Cải tiến:** Định danh mục đích chưa nhất quán, thiếu liên kết evidence hoặc review schedule trong hệ thống đã có kiểm soát tương ứng.

Đây là **ví dụ phương pháp ưu tiên**, không phải thang luật định. Mức thực tế phải xét mức nhạy cảm, số chủ thể, mức độ phơi lộ, khả năng khai thác, nghĩa vụ và biện pháp đã có. Một vấn đề “chỉ là tài liệu” cũng có thể nghiêm trọng nếu làm che khuất xử lý ngoài mục đích.

### 14.3. Tại sao cập nhật ROPA chưa đủ để đóng finding?

Nếu dữ liệu đã được thu thập hoặc gửi ngoài mục đích, thêm một dòng mô tả vào hồ sơ **không tự làm hoạt động đó hợp lệ**. Cần đánh giá:

1. Hoạt động có cơ sở xử lý và điều kiện thích hợp không?
2. Người dùng có được thông báo/lựa chọn phù hợp không?
3. Việc thu và chia sẻ có thật sự cần cho mục đích không?
4. Có cần sửa code, SDK, quyền hoặc đường xóa không?
5. Dữ liệu đã gửi trước đó có phải được xử lý, xóa, hạn chế dùng hoặc thông báo theo quy định không?

Chỉ **đóng verified** khi việc sửa đã được kiểm đúng phạm vi, bằng chứng được lưu và hồ sơ phản ánh đúng kết quả.

## 15. Kiểm tra ROPA bằng ví dụ đối soát định lượng

Đối với danh mục lớn, nhóm audit có thể hỗ trợ bằng cách so sánh danh sách **processing_activity_id** đã khai báo với những hoạt động được xác định từ hệ thống, dự án và vendor.

Ví dụ mã Python **chỉ sử dụng dữ liệu giả lập**, không kết nối tới production:

~~~python
declared = {
    "course_enrollment",
    "account_authentication",
    "support_tickets",
}

observed_from_approved_inventory = {
    "course_enrollment",
    "account_authentication",
    "support_tickets",
    "product_analytics",
}

missing_in_ropa = sorted(
    observed_from_approved_inventory - declared
)
no_longer_observed = sorted(
    declared - observed_from_approved_inventory
)

print("Needs investigation:", missing_in_ropa)
print("Not observed in selected inventory:", no_longer_observed)

# Needs investigation: ['product_analytics']
# Not observed in selected inventory: []
~~~

**Giải thích:**

- **missing_in_ropa** chỉ là danh sách **nghi vấn hoạt động chưa kê khai**. Phải xác minh tên, mục đích và phạm vi trước khi ghi finding.
- **no_longer_observed** không có nghĩa hoạt động đã ngừng hoặc dữ liệu đã xóa; có thể do hạn chế của inventory, luồng hiếm xảy ra, archive hoặc sai mapping.
- Hai tập có thể dùng tên khác nhau cho cùng một hoạt động, vì vậy cần **taxonomy và mã định danh thống nhất**.
- Không dùng các con số tự động làm kết luận tuân thủ. Chất lượng và độ bao phủ của inventory quyết định giá trị của phép so sánh.

### 15.1. Chỉ số có ích cho chương trình audit

| Chỉ số | Cách hiểu | Cạm bẫy |
| --- | --- | --- |
| **ROPA coverage** | Tỷ lệ hoạt động đã được xác minh có mục ROPA liên kết | Không thể đo chính xác nếu danh mục hoạt động nguồn chưa đầy đủ. |
| **Owner coverage** | Tỷ lệ mục có người chịu trách nhiệm đang hoạt động | Có tên owner không có nghĩa owner đã xác nhận hồ sơ. |
| **Evidence coverage** | Tỷ lệ mục trọng yếu có evidence mới và kiểm chứng được | Nhiều tài liệu không đồng nghĩa chất lượng bằng chứng tốt. |
| **Review freshness** | Tỷ lệ hồ sơ được xem xét lại theo lịch và sau thay đổi | Review chỉ nhấn nút xác nhận không thay kiểm tra thực tế. |
| **Open findings by risk** | Số sai lệch chưa xử lý theo mức ưu tiên | Cần phân biệt finding đã sửa nhưng chưa được retest. |
| **Retention verified** | Tỷ lệ luồng có bằng chứng thực thi lưu/xóa | Chỉ kiểm DB chính có thể bỏ sót bản sao và vendor. |

Không đặt KPI theo hướng khuyến khích **đóng nhanh mọi finding** mà không xử lý kỹ thuật. Chỉ số phải giúp phát hiện lỗ hổng và cải tiến chương trình quản trị dữ liệu.

## 16. Duy trì ROPA như tài liệu sống

ROPA chỉ hữu ích khi được cập nhật sau thay đổi. Cần đưa việc kiểm kê và kiểm tra quyền riêng tư vào các điểm quyết định của vòng đời phát triển:

~~~mermaid
flowchart LR
    A[Đề xuất tính năng hoặc tích hợp] --> B[Review mục đích và data flow]
    B --> C[Đánh giá căn cứ, quyền và rủi ro]
    C --> D[Cập nhật ROPA và data contract]
    D --> E[Kiểm thử triển khai]
    E --> F[Phê duyệt phát hành theo thẩm quyền]
    F --> G[Giám sát và kiểm định thực tế]
    G --> H{Có thay đổi hoặc finding mới?}
    H -- Có --> B
    H -- Không --> G
~~~

### 16.1. Sự kiện nên kích hoạt review

- Thêm hoặc bỏ **trường dữ liệu cá nhân**, dữ liệu suy ra, nguồn hoặc nhóm chủ thể dữ liệu.
- Thay **mục đích**, phạm vi sử dụng, cơ sở xử lý hoặc quy tắc consent.
- Thêm SDK, APM, analytics, vendor, sub-processor hoặc data exporter.
- Đổi nơi lưu, khu vực hạ tầng, data warehouse, search index hoặc cơ chế backup.
- Thay retention, xóa, quyền truy cập, cách xử lý yêu cầu của chủ thể dữ liệu.
- Sử dụng công nghệ mới như profiling, quyết định tự động, AI hoặc tìm kiếm liên kết.
- Mở tính năng cho trẻ em, nhóm nhạy cảm hoặc một thị trường khác.
- Phát hiện sự cố dữ liệu, sai lệch audit hoặc rủi ro DPIA/PIA mới.
- Dừng tính năng nhưng vẫn còn dữ liệu trong hệ thống hoặc bản sao.

### 16.2. Owner và quyền phê duyệt

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Business/process owner** | Mục đích, lợi ích nghiệp vụ, phạm vi và thay đổi thực tế |
| **Engineering/system owner** | Luồng kỹ thuật, data contract, hệ thống lưu trữ, tích hợp và kiểm soát |
| **Data steward** | Phân loại trường, data catalog, chất lượng mapping và vòng đời dữ liệu |
| **Privacy/legal owner** | Yêu cầu xử lý, thông báo, quyền dữ liệu, vai trò pháp lý, điều kiện cần đánh giá |
| **Security/SRE** | Quyền, mã hóa, log, backup, quản lý secret và phản ứng sự cố |
| **Internal audit / assurance** | Lập phạm vi, đối chiếu độc lập, finding và retest |
| **Vendor/third-party owner** | Bên nhận, hợp đồng, cấu hình chia sẻ, retention và yêu cầu tới đối tác |

Người phê duyệt ROPA có thể khác người phê duyệt chấp nhận rủi ro hoặc quyết định pháp lý. Tránh để một cá nhân tự khai báo, tự kiểm và tự đóng các sai lệch nghiêm trọng mà không có cơ chế giám sát phù hợp.

## 17. Ma trận kiểm tra thực hành

Người học có thể dùng bảng dưới như một mẫu audit ban đầu, rồi bổ sung cột **hoạt động, policy ID, test method, evidence, owner, kết quả, ngày kiểm và giới hạn**:

| Nhóm | Câu hỏi kiểm thử | Kết quả đạt cần chứng minh |
| --- | --- | --- |
| **Phạm vi** | Mọi hoạt động xử lý có rủi ro liên quan đã được nhận diện? | Đối soát với catalog sản phẩm, SDK, hệ thống, vendor và luồng dữ liệu. |
| **Mục đích** | Mục đích có đủ cụ thể, khớp với hành vi thực tế? | Được xác định, không có sử dụng lại ngoài phạm vi chưa được xử lý. |
| **Dữ liệu** | Nhóm chủ thể và danh mục trường có đúng, đủ? | Mapping tới nguồn thực, có chứng cứ giảm thiểu dữ liệu. |
| **Nguồn** | Form, API, SDK, đối tác và dữ liệu suy ra có được ghi nhận? | Không bỏ sót nguồn hoặc cơ chế tự thu. |
| **Căn cứ/điều kiện** | Đã được xác định theo luật/chính sách áp dụng? | Có tham chiếu và quyết định của vai trò có thẩm quyền. |
| **Minh bạch/lựa chọn** | Thông báo và lựa chọn khớp hành vi không? | UI, backend, SDK và policy được đối chiếu theo mục đích. |
| **Người nhận** | Vendor, nội bộ, transfer, sub-processor đã được kiểm? | Network/data export khớp danh mục được duyệt. |
| **Bảo vệ** | RBAC, mã hóa, logging và phân tách có hiệu lực? | Kiểm cấu hình và test được cấp phép trên phạm vi mẫu. |
| **Retention** | Thời hạn, sự kiện tính và bản sao được kiểm soát? | Có chính sách và bằng chứng lifecycle trên nơi lưu liên quan. |
| **Xóa/quyền dữ liệu** | Có xử lý được yêu cầu hợp lệ trên các nguồn? | Có workflow, đối soát và bằng chứng hoàn tất/ngoại lệ. |
| **DPIA/PIA** | Đã đánh giá điều kiện kích hoạt và cập nhật? | Tham chiếu đánh giá/miễn áp dụng có lý do theo chính sách. |
| **Owner và review** | Hồ sơ có owner đang hoạt động, lịch review và lịch sử thay đổi? | Có phiên bản, phê duyệt và trigger khi đổi hệ thống. |

## 18. Bài tập tình huống

### Tình huống A — Hồ sơ không ghi analytics SDK

Một ứng dụng học tập ghi trong ROPA chỉ có **đăng ký tài khoản** và **lưu tiến độ học**. Khi audit, nhóm phát hiện SDK phân tích gửi event mở màn hình và installation ID đến vendor.

**Câu hỏi:** Đây có phải chỉ là vấn đề tài liệu? Bạn cần làm gì trước khi đóng finding?

**Gợi ý:** Kiểm tra mục đích, dữ liệu thật, bên nhận, căn cứ hoặc điều kiện xử lý, thông báo và lựa chọn, retention và hợp đồng. Có thể cần tách hoạt động phân tích và sửa cấu hình thu thập. Chỉ cập nhật ROPA mà không đánh giá tính phù hợp của luồng xử lý là chưa đủ.

### Tình huống B — Retention trên giấy khác trên hệ thống

Hồ sơ ghi dữ liệu ticket được giữ theo thời hạn đã duyệt. Database có job xóa đúng lịch, nhưng kho tìm kiếm lưu bản sao không có cấu hình xóa.

**Câu hỏi:** Finding nên mô tả thế nào?

**Gợi ý:** Ghi expected = thực thi retention trên các nơi lưu thuộc hoạt động; actual = index chưa có lifecycle tương ứng; evidence gồm cấu hình và kết quả kiểm được cấp quyền. Giao owner sửa, đánh giá dữ liệu lịch sử và retest. Không dùng “DB đã xóa” để chứng minh toàn luồng đạt.

### Tình huống C — Quyền theo vai trò đã đổi

Sau tái cấu trúc, nhân viên hỗ trợ thuộc nhóm mới nhưng quyền dashboard vẫn cho xem hồ sơ mọi nhóm. ROPA ghi “chỉ hỗ trợ theo phân công”.

**Câu hỏi:** Đây là sai lệch phạm vi hay rủi ro truy cập thật?

**Gợi ý:** Có thể là cả hai; cần xác minh RBAC thật, lịch sử truy cập, phạm vi dữ liệu và khả năng đã có truy cập trái quyền. Sửa kiểm soát và đánh giá có kích hoạt ứng phó sự cố hay không, không chỉ cập nhật mô tả.

### Tình huống D — Xử lý dữ liệu trẻ em cho mục đích mới

Ứng dụng mở tính năng gợi ý nội dung dựa trên lịch sử học tập của trẻ. Hồ sơ cũ chỉ ghi mục đích “theo dõi tiến độ”.

**Câu hỏi:** Bổ sung những mục kiểm nào?

**Gợi ý:** Phân loại lại mục đích, dữ liệu suy ra, nhóm chủ thể dữ liệu và người đại diện theo chính sách; xem điều kiện consent hoặc căn cứ xử lý, thông báo phù hợp độ tuổi, quyền truy cập, retention, profiling và điều kiện đánh giá tác động. Không giả định đồng ý cũ bao phủ mục đích mới.

### Tình huống E — Thiếu chứng cứ ở nhà cung cấp

Nhóm sản phẩm khẳng định vendor xóa dữ liệu sau thời hạn đã thỏa thuận, nhưng audit chỉ tìm được slide bán hàng, không có mô tả cấu hình, hợp đồng hay kết quả đối soát.

**Câu hỏi:** Kết quả nên là MATCH hay NOT_VERIFIED?

**Gợi ý:** NOT_VERIFIED hoặc trạng thái chưa đủ bằng chứng theo quy trình; yêu cầu owner cung cấp chứng cứ phù hợp và ghi giới hạn, không khẳng định vendor vi phạm chỉ vì chưa đủ dữ liệu. Nếu thông tin cho thấy rủi ro cao, tăng ưu tiên điều tra.

## 19. Câu hỏi tự kiểm tra

1. Vì sao một ROPA có đủ tất cả ô trên biểu mẫu vẫn có thể không đáng tin cậy?
2. ROPA khác data inventory và DPIA ở mục đích chính như thế nào?
3. Khi một SDK gửi dữ liệu cho vendor chưa được khai báo, chỉ thêm tên vendor vào ROPA có đủ không?
4. ROPA ghi 90 ngày lưu giữ nhưng không nêu mốc bắt đầu tính. Bạn phải hỏi gì thêm?
5. Vì sao cần kiểm tra search index, log, export, backup và dữ liệu ở vendor khi xem retention/deletion?
6. Nếu không quan sát được một luồng trong dữ liệu mẫu, có được tuyên bố luồng đó không tồn tại không?
7. Người dùng xin xóa tài khoản; ROPA nên giúp xác định những nguồn và người nhận nào?
8. Trường hợp không thu được bằng chứng độc lập, nên chọn trạng thái kiểm tra nào?
9. Những thay đổi sản phẩm nào cần kích hoạt review ROPA mà không chờ lịch định kỳ?
10. Tại sao một finding về kiểm soát kỹ thuật không nên được đóng chỉ bằng việc sửa biểu mẫu?

**Gợi ý đáp án:**

1. Vì thông tin có thể lỗi thời, thiếu hoạt động, sai dữ liệu thực thu hoặc không khớp quyền và các bản sao.
2. ROPA ghi hoạt động/mục đích/quản trị; inventory ghi tài sản và trường; DPIA đánh giá rủi ro và cách giảm thiểu.
3. Không. Phải xem mục đích, dữ liệu, quyền, điều kiện xử lý, thông báo, thời hạn, hợp đồng và hành vi kỹ thuật.
4. Mốc thu thập, đóng hoạt động, kết thúc hợp đồng hay sự kiện khác; loại bản ghi và ngoại lệ nào áp dụng?
5. Chúng có thể giữ bản sao lâu hơn hoặc nhận dữ liệu ngoài mục đích, khiến chỉ kiểm kho chính không đầy đủ.
6. Không. Chỉ kết luận trong phạm vi quan sát và ghi mức chưa chắc chắn.
7. Nguồn chính, index/cache, event/log, archive, export và bên xử lý theo phạm vi yêu cầu/quy định.
8. NOT_VERIFIED, kèm giới hạn, bằng chứng còn thiếu và owner tiếp tục kiểm.
9. Mục đích, dữ liệu, SDK/vendor, nơi lưu, quyền, retention, thị trường và kiến trúc thay đổi.
10. Vì hoạt động thực có thể vẫn thu/chia sẻ/giữ dữ liệu không phù hợp dù hồ sơ đã được chỉnh.

## 20. Ghi nhớ

**Kiểm tra hồ sơ hoạt động xử lý không chỉ là kiểm tra biểu mẫu có được điền đủ.** Đó là việc đối chiếu **mục đích – dữ liệu – nguồn – hệ thống – người nhận – quyền – lưu giữ/xóa – rủi ro – bằng chứng** để bảo đảm hồ sơ phản ánh thực tế và hỗ trợ thực hiện trách nhiệm bảo vệ dữ liệu cá nhân.

Theo **Privacy by Design**, cần quản trị ROPA như một tài liệu sống, kết nối với data catalog, data flow, đánh giá tác động, chính sách quyền riêng tư, kiểm thử và các thay đổi kỹ thuật. Khi có sai lệch, hãy xác định **đó là thiếu tài liệu, thiếu kiểm soát hay một hoạt động xử lý không phù hợp**; sửa hệ thống và quản trị dữ liệu khi cần, ghi bằng chứng, kiểm lại và chỉ đóng finding khi kết quả đã được xác minh trong phạm vi phù hợp.
