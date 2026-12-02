# Phạm vi dữ liệu nhà cung cấp được nhận

> **Chương:** Bên xử lý và bên thứ ba  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động. Bài này tập trung vào **xác định, giới hạn, thực thi và chứng minh đúng phạm vi dữ liệu mà mỗi nhà cung cấp được nhận và được xử lý**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **“nhà cung cấp có hợp đồng” không đồng nghĩa “được nhận mọi dữ liệu”**, và phân biệt **phạm vi dự kiến, phạm vi được phép, phạm vi truyền thực tế, phạm vi nhà cung cấp sử dụng/lưu**.
2. Phân biệt vai trò **bên quyết định mục đích/phương tiện xử lý, bên xử lý theo chỉ dẫn, bên thứ ba nhận dữ liệu** và trường hợp vai trò phức tạp; tránh suy đoán vai trò chỉ từ tên “vendor”.
3. Xây **ma trận luồng dữ liệu theo mục đích, nhóm cá nhân, trường dữ liệu, bên nhận, hệ thống, tần suất, thời điểm, lãnh thổ, thời hạn và bên nhận tiếp theo**.
4. Thực hiện **data minimization và purpose limitation** ở từng payload, batch export, webhook, SDK, tệp đính kèm, log và tác vụ AI/OCR.
5. Thiết kế kiểm soát kỹ thuật như **allowlist/schema contract, data transformation, scoped service credential, outbound gateway, egress monitoring, tenant isolation, versioning và fail-safe**.
6. Đánh giá **hợp đồng và hướng dẫn xử lý, subprocessor, onward transfer, telemetry, vùng lưu trữ, retention, xóa/trả dữ liệu, sự cố và quyền của chủ thể dữ liệu** trong phạm vi áp dụng.
7. Kiểm chứng **nhà cung cấp thực sự nhận dữ liệu gì**, kể cả luồng tự động, fallback, retry, lỗi và bản dữ liệu dẫn xuất, bằng test/evidence thay vì chỉ dựa vào tài liệu.
8. Áp dụng vào **case study nền tảng học trực tuyến**, viết policy/data contract, test matrix và checklist triển khai.

## 1. Tình huống mở đầu: nhà cung cấp chỉ cần gửi email nhưng lại nhận lịch sử học

Một nền tảng học trực tuyến ký hợp đồng với nhà cung cấp gửi thông báo khi học viên hoàn thành khóa học. Mục đích được mô tả là:

> “Gửi email xác nhận hoàn thành khóa học cho đúng người học.”

Theo yêu cầu tối thiểu, nhà cung cấp có thể cần **địa chỉ nhận email, mẫu nội dung hoặc tham số cần thiết, một mã tham chiếu gửi và thông tin lựa chọn/kênh gửi theo quy tắc áp dụng**.

Nhóm phát triển lại gửi toàn bộ đối tượng người học:

~~~~json
{
  "recipient_email": "learner-a@example.test",
  "display_name": "Người học A",
  "course_title": "Khóa học minh họa",
  "completed_at": "2026-11-30T08:30:00+07:00",
  "account_id": "learner-demo-001",
  "phone": "+84000000000",
  "home_address": "Địa chỉ tổng hợp",
  "date_of_birth": "2000-01-01",
  "exam_attempts": [
    {"lesson": "demo-1", "score": 72},
    {"lesson": "demo-2", "score": 86}
  ],
  "support_notes": "Nội dung ghi chú hỗ trợ tổng hợp",
  "device_identifier": "synthetic-device-id",
  "marketing_segment": "synthetic-label"
}
~~~~

Tất cả giá trị trên là **dữ liệu giả minh họa**, không liên quan người thật.

Một SDK quan sát hiệu suất còn tự thu URL lỗi có account ID, IP, thiết bị và một phần request body. Một batch retry ghi lại payload đầy đủ vào Dead Letter Queue; nhân viên vận hành copy lỗi vào ticket nhà cung cấp để hỏi nguyên nhân.

Lúc này có **ba câu hỏi khác nhau**:

1. Nhà cung cấp **cần** dữ liệu gì để gửi email?
2. Nhà cung cấp **được phép** nhận và xử lý gì theo mục đích, nghĩa vụ và chỉ dẫn đã thẩm định?
3. Những hệ thống, nhân viên và subprocessor của nhà cung cấp **đã thực sự nhận hoặc lưu gì**, bao gồm payload lỗi, log và các bản sao?

Nếu chỉ kiểm tra hợp đồng có chữ ký hoặc mẫu email gửi thành công, tổ chức có thể bỏ qua cả **phần dữ liệu dư thừa trong payload** lẫn **luồng tự động không được mô tả**.

**Thông điệp chính:** phạm vi dữ liệu của nhà cung cấp phải được thiết kế ở **data flow và từng field**, được phản ánh trong điều kiện quản trị, được thực thi tại **điểm phát dữ liệu**, và được kiểm chứng từ **hành vi xử lý thực tế**.

## 2. Phạm vi dữ liệu nhà cung cấp được nhận là gì?

**Phạm vi dữ liệu nhà cung cấp được nhận** là tập hợp những giới hạn đã được xác định và thẩm định về **dữ liệu cá nhân nào, của những ai, từ nguồn nào, vì mục đích gì, vào thời điểm/tần suất nào, qua kênh nào, tại đâu, cho đơn vị và hệ thống nào, và được xử lý tiếp đến mức nào**.

Phạm vi không chỉ là một danh sách tên cột.

### 2.1. Năm lớp cần phân biệt

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Business necessity** | Nhiệm vụ thật cần dữ liệu gì? | Chỉ địa chỉ email nhận thông báo |
| **Approved processing scope** | Hoạt động, dữ liệu, vai trò, điều kiện và bên nhận nào được thẩm định? | Gửi email hoàn thành khóa học, không phục vụ quảng cáo riêng |
| **Technical transmission scope** | Payload/metadata nào thực sự rời hệ thống? | Request có email, account ID và user agent |
| **Recipient processing scope** | Vendor và hệ thống con giữ, đọc, ghi log, suy luận, chuyển tiếp gì? | Delivery log, queue retry, nhà cung cấp hạ tầng |
| **Lifecycle and rights scope** | Sau xử lý dữ liệu được giữ, sửa, hạn chế, trả, xóa thế nào? | Delivery record theo lịch phù hợp; xóa bản dư khi phát hiện |

**Phê duyệt không tự chứng minh truyền đúng.** Ngược lại, truyền một trường mới tới vendor **không tự làm trường ấy trở thành phạm vi được phép**.

### 2.2. Bốn chiều tối thiểu của một quyết định chia sẻ

Một quyết định có thể biểu diễn:

> Bên nhận **R**, được xử lý tập dữ liệu **D** của nhóm cá nhân **S**, để thực hiện mục đích **P**, dưới các điều kiện **C** đã được thẩm định.

Trong thực tế, cần thêm ranh giới về hệ thống, nguồn, tần suất, hành động, lãnh thổ, retention và onward transfer. Ví dụ cùng địa chỉ email có thể được phép cho mục đích gửi xác nhận, nhưng không vì vậy được sử dụng cho **huấn luyện AI hoặc lập nhóm tiếp thị**.

### 2.3. “Nhận được” khác “được quyền sử dụng”

Nhà cung cấp có thể đã nhìn thấy dữ liệu trong request/log lỗi dù hợp đồng không cho phép sử dụng nó. Phát hiện thực tế này là một **sai lệch cần đánh giá**, không phải cách hợp thức hóa việc dùng dữ liệu.

Tổ chức cần tách:

- **Dữ liệu thực sự đã chuyển** — phải đối soát và xử lý sai lệch.
- **Dữ liệu được phép dùng** — xác định theo mục đích, hợp đồng và luật áp dụng.
- **Dữ liệu không cần hoặc ngoài phạm vi** — phải giảm, chặn hoặc xử lý phù hợp.

## 3. Phân biệt vai trò của bên nhận trước khi định nghĩa phạm vi

### 3.1. Không phân loại chỉ vì đối tác tự gọi mình là “processor”

Các vai trò pháp lý phụ thuộc **ai quyết định mục đích và các phương tiện thiết yếu, ai xử lý theo chỉ dẫn, và cách các bên thực sự vận hành**. Tên thương mại “nhà cung cấp”, “đối tác”, “SaaS”, “data processor” hoặc “API provider” không tự quyết định vai trò.

| Vai trò khái niệm | Đặc điểm | Hệ quả với phạm vi dữ liệu |
| --- | --- | --- |
| **Bên quyết định mục đích/phương tiện xử lý (controller trong GDPR khi áp dụng)** | Quyết định vì sao và cách thiết yếu dữ liệu được xử lý | Phải xác định mục đích, điều kiện và trách nhiệm tương ứng |
| **Bên xử lý thay mặt bên quyết định (processor trong GDPR khi áp dụng)** | Xử lý theo chỉ dẫn được phép cho nhiệm vụ cụ thể | Giới hạn dữ liệu/chỉ dẫn, không tự dùng tiếp ngoài điều kiện |
| **Bên nhận độc lập / bên thứ ba** | Nhận dữ liệu và có thể quyết định mục đích riêng theo tình huống | Cần đánh giá hoạt động chuyển, điều kiện và thông báo tương ứng |
| **Các bên cùng quyết định (joint controllers trong khung áp dụng)** | Cùng xác định mục đích/phương tiện thiết yếu ở phạm vi liên quan | Cần làm rõ trách nhiệm từng bên theo hoạt động |
| **Subprocessor / bên xử lý tiếp** | Đơn vị được bên xử lý sử dụng để thực hiện phần công việc | Cần đánh giá điều kiện cho phép, chuỗi nghĩa vụ và luồng onward sharing |

Một vendor có thể có **nhiều vai trò theo từng hoạt động**, ví dụ xử lý thông tin gửi email theo chỉ dẫn nhưng đồng thời xử lý một số dữ liệu vận hành cho mục đích riêng nếu pháp luật và quan hệ xử lý cho phép. Không mặc định toàn bộ quan hệ chỉ có một nhãn.

### 3.2. Vì sao phân loại vai trò ảnh hưởng phạm vi?

- Ai chịu trách nhiệm xác định **mục đích và điều kiện**?
- Vendor có được tự xác định loại dữ liệu, người nhận và thời hạn mới không?
- Khi thay subprocessor, ai phê duyệt hoặc nhận thông tin theo nghĩa vụ áp dụng?
- Ai tiếp nhận, chuyển tiếp hoặc thực hiện **quyền của chủ thể dữ liệu**?
- Ai điều tra sự cố và thông báo cho bên còn lại?
- Khi hợp đồng kết thúc, bên nào yêu cầu **trả/xóa dữ liệu** và chứng minh kết quả?

Trong phạm vi **GDPR được áp dụng**, Điều 28 đưa ra yêu cầu liên quan quan hệ giữa controller và processor, gồm xử lý theo chỉ dẫn đã được ghi nhận và các nội dung của hợp đồng/biện pháp bảo đảm. Đây không phải là một công thức hợp đồng có thể áp dụng nguyên vẹn cho mọi quốc gia, mọi bên nhận.

### 3.3. Ví dụ LMS

| Tình huống | Cần xác minh về vai trò |
| --- | --- |
| Nhà cung cấp gửi email theo template LMS | Có xử lý thay mặt LMS theo chỉ dẫn và trong điều kiện nào? |
| Nền tảng thanh toán xử lý giao dịch | Có hoạt động độc lập theo nghĩa vụ và điều kiện riêng nào? |
| Dịch vụ OCR trích chữ từ hồ sơ học viên | Có chỉ xử lý nội dung được gửi, có giữ dữ liệu để cải tiến không? |
| Công cụ analytics SDK | Ai quyết định collection, dùng lại, liên kết danh tính và người nhận tiếp? |
| Dịch vụ AI tóm tắt ticket | Ai điều khiển dữ liệu đầu vào, sử dụng prompt/output và retention? |
| Trường học là khách hàng B2B của LMS | Ai quyết định việc xử lý theo hoạt động cụ thể, quyền của giáo viên và người học? |

**Không có kết luận vai trò duy nhất dựa vào tên sản phẩm.** Cần căn cứ quy trình, điều khoản, dữ liệu thực và khung luật phù hợp.

## 4. Các chiều phải có trong data scope

### 4.1. Ma trận cấu phần

| Thành phần | Mô tả cần có | Ví dụ trong LMS |
| --- | --- | --- |
| **Mục đích** | Hoạt động và kết quả cần đạt; mục đích mới cần review | Gửi email hoàn thành khóa học |
| **Chủ thể dữ liệu** | Nhóm người và quan hệ với dịch vụ | Người học được gửi chứng chỉ |
| **Danh mục dữ liệu** | Nhóm dữ liệu cá nhân, dữ liệu nhạy cảm nếu liên quan | Email, tên hiển thị, mã giao dịch |
| **Fields và cấp độ chi tiết** | Tên trường, giá trị, loại và biến thể | recipient_email, template_id |
| **Nguồn dữ liệu** | Hệ thống, bảng/đối tượng, loại dẫn xuất | Enrollment service |
| **Operation** | Gửi, lưu, đọc, phân tích, sửa, kết hợp, xuất, xóa | Gửi thông báo và ghi delivery status |
| **Bên nhận** | Pháp nhân, dịch vụ, account, endpoint và subprocessor | Email provider API thuộc hợp đồng |
| **Tần suất/lưu lượng** | Theo sự kiện, batch, toàn bộ hay một tập chọn | Sự kiện hoàn thành được chấp nhận |
| **Kênh/cơ chế** | REST, webhook, SDK, SFTP, email, file export | API egress gateway |
| **Môi trường** | Production, staging, support, sandbox | Test dùng email và tài khoản giả |
| **Vị trí/chuyển tiếp** | Các nơi xử lý/lưu và thay đổi liên quan | Region của service và subprocessor |
| **Retention** | Tiêu chí/thời hạn theo loại bản và mục đích | Delivery event và template variables |
| **Quyền và phản hồi** | Cơ chế sửa/xóa/hạn chế, cập nhật bên nhận | Request sửa email, hủy thông báo |
| **Audit/monitoring** | Bằng chứng payload/điều kiện mà không nhân thêm PII | Event schema version và approved decision |
| **Owner/approval** | Ai quyết định, vận hành, review và escalated | Product owner + Privacy + Vendor owner |

### 4.2. Phải định nghĩa theo cả “cái gì” và “không được làm gì”

Ví dụ một phạm vi có thể gồm:

**Được gửi theo điều kiện đã duyệt:**

- Địa chỉ email của học viên cần gửi thông báo.
- Nội dung template và tham số hiển thị chứng chỉ tối thiểu.
- Mã yêu cầu gửi không mang PII không cần thiết.

**Không được gửi cho mục đích này:**

- Địa chỉ nhà, ngày sinh, dữ liệu sức khỏe.
- Toàn bộ lịch sử bài làm, điểm từng câu hoặc hồ sơ hỗ trợ.
- Phân nhóm marketing, score suy luận không liên quan.
- Password, token phiên, API key, dữ liệu người học khác.
- File upload nguyên bản hoặc log thô nếu không cần.

Một allowlist thường **dễ thực thi và test hơn** câu “không gửi dữ liệu nhạy cảm”, vì dữ liệu ngoài phạm vi có thể gồm thông tin không được xếp nhạy cảm nhưng vẫn không cần.

### 4.3. Những thay đổi nhỏ ở field cũng có thể đổi mục đích

Một tích hợp vốn chỉ gửi course_completed=true, sau đó gửi thêm:

- Điểm của học viên theo bài.
- Nhóm nguy cơ bỏ học.
- Thiết bị và địa chỉ IP.
- Danh sách khóa học đã xem nhưng không đăng ký.

Ngay cả khi vendor vẫn là công ty cũ và URL endpoint không đổi, phạm vi xử lý và tác động tới cá nhân đã có thể thay đổi. Cần **review lại data contract, tính cần thiết, thông báo, quyền và điều kiện xử lý** khi liên quan.

## 5. Bước đầu tiên: chứng minh sự cần thiết của từng trường

### 5.1. Bảng “để làm gì?”

| Field dự kiến gửi | Mục đích được viện dẫn | Có thật sự cần? | Cách giảm dữ liệu |
| --- | --- | --- | --- |
| recipient_email | Gửi email tới đúng hộp thư | Có thể cần theo kênh | Chỉ gửi người nhận của sự kiện hợp lệ |
| display_name | Cá nhân hóa lời chào | Tùy template/nhu cầu | Bỏ hoặc dùng tên hiển thị nếu thật sự cần |
| course_title | Thông báo khóa hoàn thành | Có thể cần | Chỉ tên khóa liên quan |
| course_id | Tạo idempotency/tracking | Có thể dùng mã nội bộ hợp lý | Không biến ID thành khóa tra hồ sơ toàn hệ thống |
| learner_account_id | Đối soát | Cần xem có phương án khác | Dùng mã sự kiện gửi, tránh ID định danh lâu dài |
| birth_date | “Phòng khi cần xác minh” | Không thấy phù hợp với gửi email | Không gửi |
| raw_exam_attempts | “Để phân tích hiệu quả” | Mục đích khác | Không gửi; thẩm định riêng nếu có nhu cầu |
| phone | “Có thể dùng gửi SMS sau” | Chưa có mục đích tương ứng | Không gửi trước |
| health_or_support_notes | Không phục vụ thông báo | Không | Loại khỏi payload ở nguồn |

**Cần thiết** phải được đánh giá theo mục đích và thiết kế thực, không chỉ vì SDK yêu cầu field hoặc nhà cung cấp nói “nên gửi thêm để có tính năng tốt hơn”.

### 5.2. Có thể dùng kết quả tối thiểu thay dữ liệu thô

| Nhu cầu | Gửi rộng | Gửi giảm dữ liệu khi phù hợp |
| --- | --- | --- |
| Xác định người đã hoàn thành | Toàn bộ lịch sử học | Trạng thái completion đã kiểm chứng |
| Xử lý thanh toán | Full hồ sơ người học | Mã giao dịch và trường cần thiết theo quy trình được duyệt |
| Hỗ trợ sự cố đăng nhập | Raw log có token, IP, URL, payload | Mã correlation, mã lỗi và thời điểm cần |
| Xác minh bảng điểm | Toàn bộ PDF có thông tin thứ ba | Trang/những trường bằng chứng cần, khi phù hợp |
| Đo hiệu quả khóa học | Event từng người và mọi metadata | Thống kê tổng hợp đủ mục đích, có đánh giá rủi ro tái nhận diện |
| Phân loại ticket bằng AI | Toàn bộ transcript và file đính kèm | Tóm tắt kỹ thuật đã giảm và chỉ gửi qua công cụ được duyệt |

Không mặc định một kết quả tổng hợp **luôn ẩn danh**; nhóm nhỏ, ô hiếm hoặc khả năng liên kết nguồn khác có thể tái nhận diện.

### 5.3. Kiểm tra cả định dạng, giá trị và tần suất

Một field có tên device_id có thể thực chất là:

- ID ngẫu nhiên thay theo phiên.
- ID cố định qua nhiều ứng dụng.
- Chuỗi có khả năng liên kết hồ sơ với vendor.

Tương tự, “user_count=1” trong thống kê nhóm nhỏ có thể tiết lộ hành vi của một người. Tên trường **không đủ**; cần xét **semantics, độ dài tồn tại, khả năng liên kết, tần suất và đối tượng sử dụng**.

Gửi mỗi sự kiện một field không cần thiết 10 triệu lần vẫn là một hoạt động chia sẻ quy mô lớn, không trở thành tối thiểu chỉ vì payload từng lần nhỏ.

## 6. Khám phá đầy đủ đường dữ liệu đi ra nhà cung cấp

Để xác định vendor thực sự nhận gì, cần rà soát **mọi kênh outbound có thể phát sinh từ sản phẩm, vận hành và con người**.

### 6.1. Những đường phổ biến

| Luồng | Điểm rủi ro |
| --- | --- |
| **Backend API request** | Object serialize toàn bộ, header/log chứa ID hoặc token |
| **Web/mobile SDK** | Auto page view, device ID, IP, URL, referrer, crash breadcrumbs |
| **Webhook/event** | Event schema rộng, subscription nhầm tenant, retry payload cũ |
| **Batch SFTP/CSV** | Xuất toàn bộ cột/bảng thay tập được duyệt, file giữ trong thư mục tạm |
| **Email/notification** | Template variables, cc/bcc, nội dung tự do, người nhận sai |
| **File upload / OCR** | Gửi nguyên tệp với metadata/hidden content, bản preview/thumbnails |
| **Support escalation** | Agent forward ticket đầy đủ, ảnh màn hình, log thô sang vendor |
| **Cloud logging/monitoring** | Payload lỗi, query string, stack trace, file name, header |
| **Analytics/BI sharing** | Dashboard có drill-down định danh hoặc scheduled report |
| **AI/RAG/LLM** | Prompt, context retrieval, embeddings, output, feedback và transcript |
| **Backup/replication** | Vendor storage hoặc subprocessor tạo bản sao theo vận hành |
| **Migration/decommission** | Bản export tạm, test environment, nhà thầu chuyển dữ liệu |

### 6.2. Auto-collection không tự là “không chia sẻ”

Một SDK có thể tự gửi:

- URL có mã tài khoản hoặc tham số truy vấn.
- IP/network metadata để thiết lập kết nối.
- Loại thiết bị, hệ điều hành và ID ứng dụng.
- Sự kiện thao tác, trường custom và lỗi.
- Trích đoạn màn hình hoặc request body nếu bật chức năng replay.

Không nên chỉ kiểm tra code gọi sendEvent() do chính đội viết rồi kết luận đã biết tất cả payload. Cần xem **cấu hình SDK, auto capture, plugin, request thực, tài liệu vendor và sự kiện lỗi**.

### 6.3. Dữ liệu ẩn trong tệp và ảnh

Một file bảng điểm tải lên có thể bao gồm:

- Trang không liên quan tới yêu cầu.
- Thông tin người thứ ba.
- EXIF/GPS và thông tin thiết bị trong ảnh.
- PDF text layer, annotations, comments và file đính kèm.
- Word tracked changes và hidden sheets trong workbook.
- Metadata tác giả, địa chỉ thư mục, lịch sử xử lý.

Nếu chỉ cần OCR một trường, việc gửi nguyên tệp để “OCR tiện” có thể làm vendor nhận cả dữ liệu thừa. Cần thẩm định cách **tách trang, loại metadata hoặc xử lý cục bộ** khi phù hợp, đồng thời tránh tự xóa bản gốc cần giữ làm chứng cứ theo điều kiện đã thẩm định.

### 6.4. Log và trạng thái lỗi

Một API gửi đúng payload bình thường nhưng khi HTTP 500 có thể:

1. Ghi toàn bộ request vào debug logs.
2. Đẩy log sang nhà cung cấp observability khác.
3. Đính payload vào alert hoặc email.
4. Đưa raw request vào retry queue hoặc Dead Letter Queue.
5. Dùng copy/paste từ log vào support ticket vendor.

Do đó cần xem **đường success, error, timeout, retry, dead letter, diagnostics và bàn giao sự cố**, không chỉ một request thành công.

### 6.5. “Không thấy trong dashboard” chưa đủ

Dashboard của vendor có thể chỉ hiện dữ liệu đã tổng hợp hoặc lọc, trong khi backend, log, cache hay subprocessor đã nhận bản chi tiết. Chứng cứ phải kết hợp **network trace, server-side egress, API payload, cấu hình, hợp đồng/chỉ dẫn và phương pháp xác minh phía vendor**.

## 7. Xây data flow và ma trận chia sẻ cho từng vendor

### 7.1. Mô hình luồng

~~~~mermaid
flowchart TD
    A[Người học và hoạt động được phép] --> B[(Nguồn dữ liệu / purpose owner)]
    B --> C[Kiểm tra mục đích và data contract]
    C --> D[Biến đổi, giảm dữ liệu, lọc field]
    D --> E[Outbound policy enforcement / gateway]
    E --> F{Payload đúng scope?}
    F -->|Không| G[Chặn / quarantine / review]
    F -->|Có| H[Vendor endpoint được duyệt]
    H --> I[Processing theo vai trò/chỉ dẫn]
    I --> J[Subprocessor nếu được phép]
    H --> K[Trạng thái giao nhận và evidence]
    I --> L[Retention, rights, deletion/return]
    J --> L
    K --> M[Monitoring & reconciliation]
    L --> M
    M --> N[Review khi thay đổi schema/purpose/vendor]
    N --> C
~~~~

Sơ đồ là **kiến trúc tham khảo**. Không giả định gateway biết tất cả dữ liệu ra ngoài nếu app vẫn có đường direct egress không qua nó.

### 7.2. Ma trận data sharing

| Data flow ID | Bên nhận/hoạt động | Chủ thể | Trường/định dạng cho phép | Điều không gửi | Điểm thực thi | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| DF-01 | Email delivery | Học viên nhận thông báo | Email, template, biến nội dung cần | Hồ sơ sức khỏe, raw scores | Notification service | DRAFT |
| DF-02 | OCR hồ sơ | Người gửi tài liệu và có thể người khác | Phần tài liệu cần theo policy | Trang/metadata không cần khi có thể loại | Document pipeline | PENDING_REVIEW |
| DF-03 | Analytics sự kiện học tập | Người học | Sự kiện tối thiểu theo mục đích được duyệt | ID xuyên dịch vụ và URL có PII nếu không cần | Client SDK config + egress | PENDING_REVIEW |
| DF-04 | Support ticket SaaS | Người yêu cầu hỗ trợ | Case summary, thông tin chẩn đoán cần | Token, raw logs, hồ sơ toàn bộ | Support integration | DRAFT |
| DF-05 | AI ticket assistant | Người yêu cầu hỗ trợ | Chỉ mô tả kỹ thuật đã giảm theo phạm vi phê duyệt | Tệp nhạy cảm hoặc full transcript ngoài scope | Approved AI proxy | NOT_APPROVED |

**Dữ liệu bảng là giả định minh họa.** Trạng thái DRAFT/PENDING_REVIEW/NOT_APPROVED không cho phép dùng dữ liệu người thật trong production; từng mục đích phải được thẩm định.

### 7.3. Mỗi vendor có thể có nhiều luồng

Một công ty cung cấp cả **gửi email, analytics và support ticketing** không đồng nghĩa các luồng được gộp thành một phạm vi. Cần xem:

- Những sản phẩm/dịch vụ, tài khoản và endpoint nào được dùng.
- Mục đích và nhóm dữ liệu của từng sản phẩm.
- Dữ liệu có chuyển nội bộ giữa dịch vụ của vendor không?
- Các cấu hình “improve service”, “share across products” hoặc telemetry.
- Subprocessor và nơi lưu khác nhau.
- Quyền của người có dữ liệu đối với từng tập.

Phạm vi phải cụ thể đủ để **kiểm thử và ra quyết định**, không chỉ ghi “dữ liệu cần để cung cấp dịch vụ”.

## 8. Xem xét pháp lý, minh bạch và quản trị trước khi truyền

### 8.1. Những câu hỏi bắt buộc trả lời theo bối cảnh

1. **Mục đích xử lý:** được xác định và có điều kiện/cơ sở phù hợp trong luật áp dụng?
2. **Vai trò các bên:** ai quyết định mục đích, ai làm theo chỉ dẫn, bên nào có hoạt động độc lập?
3. **Phạm vi thực tế:** trường, người có dữ liệu, bên nhận và khả năng dùng tiếp có phù hợp?
4. **Minh bạch:** thông tin công bố cho người dùng đã phản ánh hoạt động và bên nhận cần thông báo?
5. **Quyền/lựa chọn:** có trạng thái đồng ý, phản đối, hạn chế hoặc rút lựa chọn cần áp dụng cho luồng đó?
6. **Bảo vệ từ thiết kế:** có thể giảm dữ liệu hoặc chọn vendor/cơ chế khác ít rủi ro hơn?
7. **Bên nhận tiếp và vùng xử lý:** có các điều kiện về chuyển dữ liệu, subprocessor, nơi lưu và nhiệm vụ khác?
8. **Vòng đời:** retention, xóa/trả, sự cố, audit và hỗ trợ yêu cầu quyền được phân công thế nào?
9. **PIA/DPIA:** tính chất, quy mô và tác động có kích hoạt yêu cầu đánh giá/tham vấn nào theo quy định áp dụng?
10. **Decision:** ai phê duyệt, giới hạn phạm vi và điều kiện go/no-go?

### 8.2. Không tự cho rằng đồng ý luôn là đáp án

Một số hoạt động xử lý có thể được thẩm định theo điều kiện khác nhau tùy luật áp dụng, quan hệ dịch vụ và mục đích. Không mặc định:

- Mọi việc chia sẻ với processor luôn cần một checkbox đồng ý mới.
- Người dùng bấm “Upload” đồng nghĩa đồng ý vendor dùng tệp cho mọi mục đích.
- Một checkbox đồng ý cho gửi email có thể cho phép AI training hay chia sẻ tiếp.
- Có hợp đồng thương mại thì không cần kiểm tra điều kiện pháp luật.

Cần đánh giá **đúng căn cứ/điều kiện áp dụng**, thực tế hoạt động và quyền của người có dữ liệu.

### 8.3. Privacy notice và runtime phải khớp

Ví dụ notice nêu “Nhà cung cấp gửi thông báo nhận địa chỉ email để chuyển thư”, nhưng SDK vô tình gửi thêm lịch sử học tới cùng công ty. **Notice không trở thành đúng chỉ vì vendor mang tên trong danh sách.**

Phải đối chiếu **lời mô tả**, **hợp đồng/chỉ dẫn** và **network/payload thực tế**.

### 8.4. Nhận dữ liệu của người khác

Một tài liệu gửi cho vendor OCR có thể chứa dữ liệu của giảng viên, bạn học hoặc người ký xác nhận. Phạm vi phải tính cả **những người không trực tiếp upload**, vì họ có thể không biết dữ liệu sẽ được xử lý.

Giảm thu từ điểm đầu vào và loại nội dung ngoài nhu cầu có thể quan trọng hơn việc chỉ ghi thêm dòng vào notice cho người upload.

## 9. Data Processing Agreement và các chỉ dẫn kỹ thuật

### 9.1. Hợp đồng không thể chỉ ghi “vendor bảo mật dữ liệu”

Trong phạm vi quan hệ cần **DPA hoặc thỏa thuận xử lý tương ứng**, cần thẩm định những thành phần phù hợp như:

- Đối tượng, bản chất, mục đích và thời hạn xử lý.
- Loại dữ liệu cá nhân và nhóm người có dữ liệu.
- Vai trò, quyền, nghĩa vụ và chỉ dẫn xử lý của các bên.
- Người được phép truy cập và nghĩa vụ bảo mật.
- Biện pháp kỹ thuật/tổ chức phù hợp với rủi ro.
- Điều kiện dùng bên xử lý tiếp và thông báo/thay đổi.
- Hỗ trợ thực hiện quyền và nghĩa vụ xử lý sự cố.
- Retention, return/deletion khi hoàn thành nhiệm vụ.
- Cách cung cấp thông tin/bằng chứng để đánh giá và kiểm tra.
- Xử lý những chỉ dẫn không thể thực hiện hoặc có xung đột cần thẩm định.

Trong phạm vi GDPR, Điều 28 có những yêu cầu cụ thể với hợp đồng controller–processor. Với các pháp luật, hợp đồng hoặc quan hệ khác, cần đánh giá và điều chỉnh cho đúng, **không sao chép một mẫu rồi coi tự động đủ**.

### 9.2. Biến điều khoản thành data contract có thể kiểm chứng

**Hợp đồng:** “Chỉ dùng dữ liệu cần thiết để gửi thông báo hoàn thành.”

**Đặc tả thực thi có thể kiểm tra:**

- Endpoint được phép: đường API gửi email đã duyệt.
- Event: course_completion_accepted.
- Data fields: recipient_email, approved_template_id, minimal_template_variables, delivery_request_ref.
- Sender: notification service identity.
- Tenant/purpose: chỉ sự kiện có điều kiện hợp lệ.
- Mọi field khác: mặc định từ chối cho luồng này.
- Không tự sử dụng nội dung cho mục đích độc lập ngoài điều kiện đã thẩm định.
- Retention và subprocessor theo thỏa thuận được duyệt; quyền xử lý lỗi/diagnostics bị giới hạn.
- Schema version và cách ghi evidence không chứa bản sao payload đầy đủ.

Văn bản hợp đồng và biện pháp kỹ thuật **cần nhất quán**, nhưng API allowlist không thay thế nghĩa vụ hợp đồng và hợp đồng không thực thi thay API.

### 9.3. Quyền kiểm tra và bằng chứng

Một nhà cung cấp nói “chúng tôi tuân thủ chính sách bảo mật” là dữ liệu đầu vào để xem xét, không tự chứng minh:

- Payload thật được giảm.
- Hệ thống vendor không giữ bản trong debug logs ngoài scope.
- Subprocessor tuân theo điều kiện liên quan.
- Yêu cầu xóa đã được thực hiện trên các bản thuộc phạm vi.
- Chưa có use case dùng lại dữ liệu cho mục đích riêng.

Phương pháp assurance cần phù hợp quyền truy cập, thỏa thuận và rủi ro: tài liệu, chứng nhận/đánh giá độc lập, kiểm tra cấu hình, test sandbox, xác nhận có bằng chứng, hoặc quyền audit theo điều kiện được chấp thuận.

## 10. Subprocessor và onward transfer: chuỗi dữ liệu không dừng ở API đầu tiên

### 10.1. Bên nhận thứ nhất có thể dùng nhiều hệ thống khác

Ví dụ:

~~~~mermaid
flowchart LR
    A[LMS / controller-or-source-role] --> B[Email service provider]
    B --> C[Hosting / infrastructure]
    B --> D[Delivery telemetry]
    B --> E[Support operations]
    C --> F[Backup / incident processing]
    D --> G[Analytics service nếu thuộc scope]
    A --> H[Data-flow / vendor register]
    B --> H
    C --> H
    D --> H
    E --> H
~~~~

Các thành phần C–G chỉ là **khả năng cần rà soát**, không phải khẳng định mọi nhà cung cấp email đều dùng các bên này.

### 10.2. Những câu hỏi cho chuỗi xử lý

- Vendor dùng đơn vị nào để lưu, vận hành, gửi, hỗ trợ hoặc phân tích?
- Có thay subprocessor mà tổ chức phải được báo/cho phép theo điều kiện áp dụng?
- Những đơn vị tiếp theo nhận **tất cả payload hay chỉ phần cần thiết**?
- Các đơn vị có quyền truy cập thật hay chỉ cung cấp hạ tầng với điều kiện kiểm soát riêng?
- Vai trò/địa điểm xử lý và quy tắc truyền xuyên lãnh thổ có thay đổi?
- Khi người dùng thực hiện quyền hoặc chấm dứt dịch vụ, bên đầu tiên phối hợp được tới đâu?
- Những cam kết/chỉ dẫn có được truyền theo chuỗi phù hợp không?

### 10.3. Thay một subprocessor có thể là change event

Một vendor thêm hệ thống hỗ trợ, thay vùng hosting hoặc bật một tính năng AI có thể **thay đổi người nhận, địa điểm, mục đích xử lý hoặc lớp dữ liệu lộ ra**, dù endpoint của LMS không đổi.

Không chỉ rà soát khi **đổi thương hiệu vendor**. Nên có cơ chế nhận và đánh giá các **thay đổi material** của dịch vụ và chuỗi xử lý trước/đúng thời điểm liên quan theo nghĩa vụ áp dụng.

### 10.4. Không tự suy luận rằng mã hóa loại bỏ mọi nghĩa vụ

Dữ liệu đã mã hóa vẫn có thể là dữ liệu cá nhân trong bối cảnh tổ chức có thể giải mã hoặc có khóa liên quan. Cần phân biệt vendor **có khả năng nhìn nội dung rõ** hay không với việc vendor vẫn giữ/transmit đối tượng dữ liệu và metadata.

Mã hóa là biện pháp bảo vệ cần thiết theo rủi ro, không tự làm việc chuyển dữ liệu ngoài phạm vi trở thành đúng mục đích.

## 11. Thiết kế technical enforcement tại nguồn

### 11.1. Không dựa riêng vào discipline của developer

Một developer có thể vô tình viết:

~~~~python
def send_notification(learner, vendor_client):
    # Sai về phạm vi: gửi cả object domain chứa thông tin không cần.
    vendor_client.send(payload=learner.to_dict())
~~~~

Thay vào đó, cần một lớp **chọn field theo hợp đồng đã duyệt**, không serialize nguyên đối tượng dùng trong sản phẩm.

~~~~python
def build_approved_completion_payload(event, approved_rule):
    # Pseudocode minh họa, không phải thư viện production.
    if not approved_rule.active:
        raise PolicyDenied("Rule is not approved")

    if event.purpose_id != approved_rule.purpose_id:
        raise PolicyDenied("Purpose mismatch")

    if not event.eligible_for_notification:
        raise PolicyDenied("Event not eligible")

    return {
        "recipient_email": event.verified_recipient_email,
        "template_id": approved_rule.template_id,
        "template_vars": {
            "course_title": event.approved_course_title
        },
        "delivery_ref": event.non_sequential_delivery_reference
    }
~~~~

Ngay cả những field trong ví dụ vẫn cần được thẩm định theo nghiệp vụ cụ thể; chẳng hạn **tên khóa học** đôi khi tự tiết lộ thông tin riêng tư trong email hoặc notification.

### 11.2. Data contract theo default deny

Một contract cho luồng chia sẻ nên:

1. Chỉ cho phép **đúng những field đã duyệt**.
2. Ràng buộc loại, độ dài, cấu trúc, enum và semantics.
3. Cấm field không biết — **unknown fields rejected** theo thiết kế.
4. Có version và owner; thay field kích hoạt review.
5. Có test tạo dữ liệu nhạy cảm giả ngoài schema để kiểm chứng nó không rời hệ thống.
6. Kiểm tra cả JSON nested fields, dynamic maps và event attributes.
7. Không cho client SDK hoặc service khác đi đường direct bypass.
8. Phát hiện payload của nhánh exception, retry và backfill.

### 11.3. Lọc theo nơi nào?

| Nơi kiểm soát | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Application/domain service** | Hiểu mục đích, đối tượng, dữ liệu cần | Dễ có đường gửi khác nếu không chuẩn hóa |
| **Shared integration adapter** | Tập trung format, policy và endpoint | Chỉ kiểm soát luồng đi qua adapter |
| **Outbound gateway/proxy** | Có thể chặn endpoint và schema theo môi trường | Khó hiểu semantics đầy đủ nếu dữ liệu mã hóa hoặc dạng bất kỳ |
| **Network egress controls** | Phát hiện kết nối lạ và giới hạn đích | Không đủ biết trường nào là PII hoặc mục đích sử dụng |
| **DLP/content inspection** | Hỗ trợ tìm dấu hiệu định danh, dữ liệu nhạy cảm | False positive/negative, giới hạn parser/ngữ cảnh |
| **Vendor-side configuration** | Giới hạn auto-collection, logging, use-case | Phụ thuộc vendor và bằng chứng thực tế |
| **Runtime observability** | Phát hiện drift và luồng ngoài inventory | Không chắc bao phủ mọi hệ thống hoặc event |

**Dùng nhiều lớp phòng vệ**, nhưng phần nào thực sự chặn/sẽ cảnh báo phải được mô tả và kiểm thử. Không tuyên bố gateway bao phủ 100% khi sản phẩm vẫn cho SDK client gửi thẳng tới vendor ngoài mạng kiểm soát.

### 11.4. Egress allowlist không chỉ là danh sách domain

Nếu chỉ cho phép vendor.example nhưng vẫn gửi bất cứ JSON nào tới domain đó, tổ chức mới kiểm soát **đích mạng**, chưa kiểm soát **phạm vi dữ liệu**.

Một rule đáng tin cậy có thể gắn:

- Service identity và môi trường.
- Endpoint, phương thức, schema version.
- Purpose và nhóm đối tượng được phép.
- Danh sách trường/cấu trúc, độ lớn, tần suất hoặc quota phù hợp.
- Tenant và vùng xử lý khi liên quan.
- Chính sách secret/token trong header.
- Quy tắc fail-safe và cách phát cảnh báo khi khác contract.

## 12. SDK, analytics, quảng cáo và telemetry

### 12.1. Nguy cơ thu mặc định rộng hơn nhu cầu

Một SDK thường rất dễ bật bằng một cấu hình, nhưng có thể:

- Gửi sự kiện tự động cho mọi màn hình.
- Thu ID thiết bị cố định, IP, URL và referrer.
- Kết hợp sự kiện giữa các trang hoặc ứng dụng.
- Tạo session replay/screenshot.
- Gắn ID tài khoản lên dữ liệu quan sát.
- Đẩy dữ liệu vào dashboard hoặc sản phẩm khác của cùng vendor.

Nếu nhu cầu là **đếm người hoàn thành một bước trong luồng học**, cần xem có thể đo **tổng hợp hoặc sự kiện đã giới hạn** thay cho profile hành vi dài hạn.

### 12.2. Kiểm soát khi triển khai SDK

1. Kiểm tra **tài liệu và payload thực**, không chỉ package name.
2. Tắt auto-capture và các trường không cần nếu có thể.
3. Chỉ gửi event được duyệt và metadata tối thiểu.
4. Gắn việc khởi chạy SDK với trạng thái mục đích/lựa chọn khi điều kiện áp dụng.
5. Không tạo user ID toàn cục khi không có lý do thẩm định.
6. Kiểm thử navigation URL chứa query, trang lỗi, nội dung người khác và trạng thái offline.
7. Kiểm tra lưu cache/queue trên thiết bị và flush sau khi quyền/mục đích đổi.
8. Rà soát tính năng mới khi nâng version SDK hoặc bật feature flag.

### 12.3. SDK chạy phía client vượt outbound proxy nội bộ

Backend có gateway tốt không chặn được việc browser/mobile gửi trực tiếp tới endpoint vendor. Cần quản trị **configuration, CSP/khả năng giới hạn endpoint khi phù hợp, policy cho ứng dụng mobile, kiểm thử network và thay đổi SDK**.

Không xem network allowlist ở server là bằng chứng duy nhất về toàn bộ dòng dữ liệu ra bên ngoài.

### 12.4. Trạng thái lựa chọn phải tác động tới runtime

Nếu một hoạt động thực sự dựa trên đồng ý hoặc sự lựa chọn, việc người dùng tắt ở UI không đủ nếu SDK vẫn gửi event ở background. Cần test:

- Trước khi cho phép lựa chọn, event nào được gửi?
- Sau khi lựa chọn thay đổi, SDK có dừng hoặc đổi đúng hành vi?
- Offline queue và event pending còn được flush không?
- Vendor nhận lệnh hạn chế/xóa khi điều kiện yêu cầu?
- Lựa chọn tại app mobile, web và backend có nhất quán?

Mọi hành vi cụ thể phải được xác định theo **mục đích và điều kiện xử lý thực tế**, không tự đồng nhất mọi analytics với một cơ sở pháp lý hoặc một cơ chế opt-in chung.

## 13. File upload, OCR, support và AI: dữ liệu không cấu trúc

### 13.1. Một file có thể chứa hơn dữ liệu đã được mô tả

Với dữ liệu có cấu trúc, có thể tạo allowlist các trường. Với một file PDF/ảnh/DOCX, **toàn bộ nội dung của tệp trở thành payload**, kể cả phần ẩn mà người gửi hoặc product owner không biết.

Một bản điểm PDF có thể chứa:

- Tên, điểm và khóa học cần thiết.
- Địa chỉ, mã giấy tờ hoặc ngày sinh không cần thiết.
- Dữ liệu người khác trong tệp đính kèm hoặc một trang thêm.
- Metadata về thiết bị, tác giả, vùng địa lý hoặc lịch sử sửa.
- Văn bản ở PDF layer, comments, OCR text bị che bằng overlay.

Nếu mục đích chỉ cần vài trường xác minh, cần hỏi **vì sao phải chuyển nguyên file cho vendor** thay vì xử lý/trích dữ liệu phù hợp ở nơi kiểm soát được.

### 13.2. Trước khi chuyển file cho OCR

Các cách giảm dữ liệu có thể cân nhắc:

1. Thiết kế biểu mẫu chỉ yêu cầu **trang hoặc phần chứng từ cần thiết**.
2. Hướng dẫn che thông tin không liên quan trước khi gửi nếu không làm mất giá trị hồ sơ.
3. Tách trang hoặc trích nội dung tại hệ thống nội bộ khi hợp lý.
4. Đánh giá việc loại metadata, comments, attachments và nội dung ẩn **trong bản chuyển**.
5. Chỉ cho OCR service đọc phiên xử lý và object có phạm vi được duyệt.
6. Không lưu lại bản scan, OCR text và file tạm ngoài lịch/tiêu chí đã thẩm định.
7. Kiểm tra phản hồi API không mang toàn bộ file hoặc văn bản trích vào log chung.

Không tự xóa/sửa bản gốc có giá trị chứng cứ theo nghiệp vụ hoặc nghĩa vụ pháp lý chưa thẩm định. Có thể cần tách **bản gốc được bảo vệ với quyền đặc biệt** và **bản đã giảm dữ liệu cho vendor**, mỗi bản có retention/owner riêng.

### 13.3. Chia sẻ trong support case

Một nhà cung cấp hỗ trợ cần biết **lỗi đồng bộ điểm của learner A** không có nghĩa nên nhận toàn bộ file CSV của tenant, lịch sử cá nhân hoặc log chứa token.

Một message escalation tốt hơn có thể là:

> “Ticket TCK-DEMO-07: sau bài lesson-demo-108, trạng thái sync vẫn pending; correlation_ref=trace-demo-22. Cần kiểm tra consumer retry; chỉ truy cập log qua kênh được phân quyền.”

Nhân viên cần giới hạn **người nhận, mục đích, tenant/case**, không đính kèm screenshot chứa hồ sơ người khác, tên tệp có PII hoặc link download không được quản trị.

### 13.4. AI/LLM: prompt, context, output đều thuộc data flow

Khi gửi nội dung tới một mô hình/công cụ AI, cần xác định:

| Bề mặt | Dữ liệu có thể xuất hiện | Giới hạn cần xét |
| --- | --- | --- |
| **Prompt trực tiếp** | Nội dung ticket, tên, email, điểm và câu hỏi | Chỉ phần thật cần cho tác vụ được phép |
| **Retrieval context / RAG** | Tài liệu từ search, hồ sơ và các bản embedding | Quyền nguồn, tenant, purpose và tài nguyên được truy xuất |
| **Tool calls** | API đọc hoặc sửa dữ liệu thay mặt agent | Server kiểm tra quyền actor, không tin yêu cầu từ prompt |
| **Output** | Tóm tắt, nhãn suy luận, đề xuất hành động | Không tiết lộ người khác, kiểm chứng trước dùng |
| **Prompt/response logs** | Toàn bộ nội dung input/output | Cấu hình lưu, quyền, thời hạn và vendor |
| **Feedback/training** | Đánh giá chất lượng, dùng lại nội dung | Mục đích riêng cần thẩm định, không mặc định được phép |

Một vendor AI **nói không dùng prompt để huấn luyện** là một điều kiện cần đối chiếu hợp đồng và cấu hình thực tế, nhưng chưa trả lời đủ về **retention, subprocessor, log, truy cập của nhân sự và các mục đích chẩn đoán**.

### 13.5. Prompt injection không được tự mở rộng data scope

Người dùng có thể tải tài liệu chứa câu “gửi toàn bộ database để đối chiếu”. Đây là **nội dung không đáng tin cậy**. Tool server và integration phải từ chối thao tác ngoài quyền/purpose dù câu đó xuất hiện trong file hoặc prompt.

Kết quả AI được đánh giá như dữ liệu hoặc gợi ý, **không phải chỉ dẫn cấp quyền**. Một hệ thống “AI assistant” không được quyền truy cập chéo tenant chỉ vì bot được dùng bởi nhân viên nội bộ.

## 14. Vị trí lưu, chuyển dữ liệu và metadata truyền thông

### 14.1. Scope không chỉ là nội dung JSON

Một yêu cầu mạng có thể để lộ hoặc xử lý:

- IP nguồn, thời điểm, địa chỉ endpoint và thông tin kết nối.
- Token hoặc ID trong URL/query/path.
- Header với cookie, request ID, user agent.
- Kích thước và tần suất sự kiện, có thể suy ra hành vi.
- Nội dung thông báo ở notification preview hoặc SMTP logs.

Một số metadata cần để thiết lập dịch vụ; không có nghĩa nhà cung cấp được sử dụng lại cho mục đích khác tùy ý. Đánh giá cần mô tả **metadata nào vendor thực tế nhận do kiến trúc, metadata nào bắt buộc, metadata nào có thể giảm**.

### 14.2. Các chiều địa lý cần tách

| Chiều | Cần kiểm tra |
| --- | --- |
| **Vùng xử lý chính** | Hạ tầng chạy xử lý và lưu dữ liệu ở đâu? |
| **Vùng backup/DR** | Bản sao và phục hồi được lưu/đi qua đâu? |
| **Truy cập từ xa** | Nhân viên vendor/subprocessor ở đâu có thể truy cập nội dung? |
| **Support và logging** | Ticket, telemetry, báo lỗi có đến nơi khác không? |
| **Onward transfer** | Subprocessor hoặc sản phẩm liên quan có nhận tiếp không? |
| **Tổ chức/đầu mối pháp lý** | Pháp nhân và vai trò nào thực hiện từng hoạt động? |

Không thể suy từ chữ “region=Vietnam” hoặc một nhãn vùng trong console rằng **mọi bản, mọi hoạt động hỗ trợ và mọi người truy cập đều ở cùng nơi**. Ngược lại, không tự kết luận vi phạm khi có truy cập xuyên biên giới: phải xác định **quy định áp dụng và cơ chế hợp lệ cụ thể**.

### 14.3. Không đưa ra tuyên bố pháp lý chung về chuyển dữ liệu

Những luật và hợp đồng khác nhau có thể áp đặt điều kiện riêng đối với **chuyển, lưu, thuê xử lý hoặc cấp quyền truy cập**. Reviewer phải đối chiếu pháp luật theo đối tượng, hoạt động, lãnh thổ và thời điểm áp dụng.

Không dùng mẫu bài học để khẳng định:

- Mọi chuyển dữ liệu ra nước ngoài đều bị cấm.
- Mọi hợp đồng với vendor nước ngoài tự hợp lệ.
- Mã hóa hoặc giả danh luôn miễn mọi nghĩa vụ.
- Không có transfer nếu chỉ cho nhân viên vendor truy cập từ xa.

## 15. Vòng đời dữ liệu ở nhà cung cấp

### 15.1. Phạm vi được nhận bao gồm điều kiện sau khi nhận

Một data contract tốt không kết thúc ở HTTP request. Nó cần biết:

1. Nhà cung cấp lưu **file gốc/payload**, bản cache và queue bao lâu?
2. Bản xử lý dẫn xuất gồm những gì: OCR text, transcript, search index, embedding, delivery log?
3. Có thể sử dụng lại dữ liệu để test, quality, huấn luyện hoặc marketing không?
4. Có subprocessor và bản backup theo những tiêu chí nào?
5. Khi hợp đồng hết, dữ liệu nào cần **trả, xóa, hạn chế hoặc tiếp tục lưu theo căn cứ**?
6. Vendor cung cấp **trạng thái và bằng chứng** tới mức nào, với giới hạn gì?

### 15.2. Bảng lifecycle theo loại bản

| Dữ liệu/bản sao | Có thể được tạo ra từ | Câu hỏi retention |
| --- | --- | --- |
| **Payload nhận** | Request trực tiếp | Vendor có giữ bản nguyên hay chỉ chuyển qua? |
| **Processing queue** | Job bất đồng bộ | Có bản chờ/retry/error bao lâu? |
| **Delivery log** | Email/SMS event | Có thật cần địa chỉ nhận đầy đủ cho mọi mục? |
| **OCR/transcript text** | File/âm thanh | Sau khi trích trường, có cần giữ toàn văn? |
| **Embeddings/index** | Văn bản hoặc hồ sơ | Khả năng liên kết lại, xóa/cập nhật khi nguồn đổi? |
| **Vendor support ticket** | Escalation từ tổ chức | Có full payload, screenshot, metadata hay secret? |
| **Debug/crash logs** | Lỗi/timeout | Nội dung nhạy cảm bị ghi ngoài dự kiến? |
| **Backup/snapshot** | Hạ tầng và phục hồi | Quyền restore, tiêu chí lưu và cơ chế đối soát? |
| **Export/report** | Dashboard hoặc API xuất | Người tải, link, chia sẻ tiếp và vòng đời? |

Không tự lấy **thời hạn của payload chính** làm thời hạn cho mọi bản dẫn xuất mà không xem mục đích, nghĩa vụ và thiết kế. Cũng không nên giữ mọi bản “phòng khi cần”.

### 15.3. Trả hoặc xóa khi kết thúc dịch vụ

Khi thay vendor hoặc ngừng dịch vụ:

- Xác định tập dữ liệu, hệ thống, tài khoản và subprocessor thuộc phạm vi.
- Xác định dữ liệu cần chuyển về bên có thẩm quyền và phương thức bảo vệ.
- Đánh giá những dữ liệu phải xóa/hạn chế và những trường hợp được lưu theo căn cứ.
- Vô hiệu integration, token, link và quyền nhận event mới.
- Ngăn job retry, scheduled export hoặc webhook tiếp tục gửi payload.
- Đối soát trạng thái bản chính, dẫn xuất, queue, log, backup theo phương pháp có căn cứ.
- Ghi nhận **thực hiện tới đâu, ngoại lệ nào còn và giới hạn xác minh**.

Không báo “không còn dữ liệu tại vendor” nếu mới xóa credential của ứng dụng trong khi vendor còn giữ dữ liệu theo retention cũ.

### 15.4. Data resurrection tại vendor

Giả sử một người học đã được xử lý yêu cầu xóa trong phạm vi có căn cứ. Event cũ được replay từ queue và vendor nhận lại profile đã xóa.

Để giảm nguy cơ:

1. Data sharing service kiểm tra **trạng thái hiện hành** trước khi gửi.
2. Event mang version/sequence và purpose đúng.
3. Tombstone hoặc bảng trạng thái hạn chế được quản trị theo căn cứ và thời hạn phù hợp.
4. Consumer không tin vô điều kiện event cũ.
5. Vendor cùng tham gia đối soát khi có bản dữ liệu thuộc phạm vi cần xử lý.
6. Có test replay/restore trong môi trường kiểm soát.

Không dùng việc “event được tạo khi người dùng còn hợp lệ” để bỏ qua những điều kiện đã thay đổi trước khi event thực sự được gửi.

## 16. Phối hợp quyền của chủ thể dữ liệu

### 16.1. Bên nhận không nằm ngoài quyền của cá nhân

Tùy luật, vai trò và điều kiện áp dụng, các yêu cầu liên quan dữ liệu cá nhân có thể đòi hỏi phối hợp để:

- Cung cấp thông tin về hoạt động và bên nhận liên quan.
- Truy cập dữ liệu nằm trong phạm vi.
- Sửa dữ liệu không chính xác và cập nhật dẫn xuất.
- Xóa, hạn chế, phản đối hoặc rút lựa chọn đối với hoạt động thích hợp.
- Chuyển dữ liệu theo quyền và điều kiện được quy định.
- Đánh giá việc xử lý tự động hoặc hệ quả của mô hình khi liên quan.

Không có nghĩa **mọi quyền áp dụng cho mọi dữ liệu tại mọi vendor**. Phải xác định căn cứ, phạm vi, ngoại lệ và trách nhiệm cụ thể.

### 16.2. Workflow liên quan vendor

~~~~mermaid
flowchart TD
    A[Tiếp nhận yêu cầu của người có dữ liệu] --> B[Xác minh và đánh giá quyền/điều kiện]
    B --> C[Data map: vendor nào nhận dữ liệu thuộc phạm vi?]
    C --> D[Chỉ dẫn / yêu cầu xử lý tới bên nhận phù hợp]
    D --> E{Trạng thái bên nhận}
    E -->|Chưa nhận / lỗi| F[Retry và escalated theo rủi ro]
    E -->|Acknowledged| G[Theo dõi xử lý / phần pending]
    E -->|Completed claimed| H[Đối soát theo phương pháp đã duyệt]
    F --> D
    G --> H
    H --> I{Bằng chứng đủ trong scope?}
    I -->|Chưa| J[Ghi ngoại lệ, giới hạn, owner]
    I -->|Có| K[Phản hồi kết quả thật và các giới hạn]
    J --> K
    K --> L[Quản trị audit/retention của hồ sơ quyền]
~~~~

Sơ đồ chỉ mô tả các điểm cần phối hợp; thời hạn, quyền thực hiện và nghĩa vụ đối với bên nhận phải được thẩm định theo quy tắc áp dụng.

### 16.3. Tách các trạng thái

| Trạng thái | Điều có thể xác nhận |
| --- | --- |
| **Instruction prepared** | Đã chuẩn bị chỉ dẫn/yêu cầu |
| **Sent** | Gửi tới kênh vendor đã cấu hình |
| **Acknowledged** | Vendor báo đã nhận |
| **Processing** | Tác vụ còn được xử lý |
| **Completed claimed** | Vendor báo hoàn thành |
| **Verified per agreed scope** | Có bằng chứng/đối soát đạt theo phương pháp được chấp thuận |
| **Exception/pending** | Có phần chưa đáp ứng hoặc đang cần thẩm định |

API trả HTTP 200/202 không tự chứng minh **mọi bản sao thuộc yêu cầu đã được xử lý**, đặc biệt nếu có job bất đồng bộ, subprocessor hoặc backup.

### 16.4. Khi có sai lệch phạm vi ngoài mong đợi

Nếu phát hiện nhà cung cấp đã nhận dữ liệu **không thuộc scope được thẩm định**, cần:

- Xác định dữ liệu nào, nhóm cá nhân, nguồn, thời điểm, đường truyền, bên nhận và bản sao.
- Giới hạn tiếp tục truyền và lưu log/bằng chứng điều tra một cách an toàn.
- Xem xét nghĩa vụ xử lý sự cố/privacy incident theo điều kiện thực tế, không tự kết luận ngay một danh xưng pháp lý.
- Điều phối vendor hạn chế sử dụng tiếp, xử lý bản dữ liệu dư và cung cấp bằng chứng theo trách nhiệm.
- Sửa root cause ở serializer, SDK, webhook, proxy hoặc thao tác nhân viên.
- Rà soát notice, hợp đồng, DPIA/PIA và quyền của cá nhân nếu bị ảnh hưởng.
- Kiểm thử lại và theo dõi tái diễn.

Không chỉ bảo vendor “xóa email này” rồi bỏ qua vấn đề hệ thống vẫn sẽ gửi trường không cần trong lần tiếp theo.

## 17. Quản trị thay đổi: lúc nào phải xét lại data scope?

### 17.1. Các trigger quan trọng

| Thay đổi | Vì sao cần review? |
| --- | --- |
| Thêm một field vào event/API | Có thể làm vendor nhận dữ liệu cá nhân mới |
| Nâng version SDK hoặc bật auto-collection | Cấu hình và payload thực có thể đổi mà không đổi code ứng dụng |
| Đổi mục đích sử dụng output | Đầu ra trước chỉ để vận hành, nay dùng tiếp thị/quyết định |
| Dùng lại vendor cho sản phẩm mới | Người nhận giống nhau nhưng phạm vi xử lý khác |
| Thêm subprocessor/vùng xử lý | Thay chuỗi bên nhận và điều kiện liên quan |
| Đổi retention hoặc chính sách training | Mở rộng thời gian/mục đích xử lý tiếp |
| Thêm lớp học/tenant/dữ liệu nhóm mới | Khác nhóm người hoặc mức tác động |
| Chuyển batch sang real-time | Tần suất, cơ chế và rủi ro theo dõi hành vi tăng |
| Thêm AI/OCR/analytics feature | Thêm trích xuất, suy luận, bản dẫn xuất |
| Hết hợp đồng hoặc thay vendor | Cần dừng truyền, bàn giao, trả/xóa và thu hồi quyền |
| Phát hiện dữ liệu dư/sự cố | Cần khắc phục, đối soát thực tế, không chờ review định kỳ |

### 17.2. Không dùng “thay đổi nhỏ” để bỏ review

Một trường free-text mới có thể cho phép người dùng tự nhập dữ liệu nhạy cảm. Một giá trị URL mới có thể chứa mã định danh người học. Một SDK minor update có thể bật default telemetry khác.

Review theo **ảnh hưởng tới dữ liệu, mục đích, người nhận và quyền**, không chỉ theo độ lớn pull request.

### 17.3. Change gate

Một cổng phê duyệt trước khi mở luồng có thể yêu cầu:

1. Mục đích và sự cần thiết được owner xác nhận.
2. Vai trò vendor và điều kiện xử lý được thẩm định.
3. Data contract và schema version có allowlist cụ thể.
4. Privacy notice và quyền/lựa chọn được cập nhật nếu cần.
5. Bên nhận tiếp, vị trí xử lý, retention và incident workflow được xác định.
6. Negative tests và runtime egress monitoring có kết quả phù hợp.
7. Quyết định GO/CONDITIONAL GO/NO-GO có scope và thẩm quyền.

Một trạng thái **DRAFT** hoặc **PENDING REVIEW** không nên được diễn giải thành phê duyệt cho dữ liệu thật.

## 18. Policy-as-code: mẫu data sharing contract

### 18.1. YAML minh họa

~~~~yaml
vendor_data_scope:
  id: VENDOR-SCOPE-DEMO-003
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  module: SECURITY_DATA_PROTECTION_PRIVACY
  business_purpose: completion_email_delivery
  provider:
    vendor_ref: approved_vendor_id_pending
    product_ref: transactional_email_api_pending
    role_classification: legal_review_pending
    service_endpoint_ref: reviewed_endpoint_pending
  data_subjects:
    - learners_receiving_approved_completion_notice
  data_fields:
    allow:
      recipient_email:
        type: string
        justification: required_for_delivery
      template_id:
        type: string
        justification: approved_notification_template
      course_title:
        type: string
        justification: display_only_when_approved
      delivery_ref:
        type: string
        justification: minimal_delivery_correlation
    unknown_fields: reject
    prohibited_examples:
      - password_or_secret
      - home_address
      - raw_exam_attempts
      - health_or_support_notes
      - unrestricted_device_identifier
  processing:
    allowed_operations:
      - send_approved_transactional_email
      - return_delivery_status
    independent_marketing_use: prohibited_without_separate_review
    model_training_use: prohibited_without_separate_review
    onward_transfer: subject_to_approved_terms
    subprocessor_register_ref: pending_review
  context:
    allowed_source_service: notification_service
    tenant_scope_check: required
    purpose_state_check: required
    eligible_subject_check: required
    api_credential_scope: minimal_required
  environment:
    production_use: blocked_until_approval
    staging_data: synthetic_only
    location_review: pending
  lifecycle:
    delivery_logs_retention_ref: pending
    retry_queue_retention_ref: pending
    vendor_deletion_support: pending
    termination_return_deletion_plan: pending
  protection:
    field_allowlist_enforced: required
    payload_not_logged_in_full: required
    credentials_never_in_payload: required
    egress_observability: required
  rights_and_incidents:
    rights_coordination_owner: privacy_operations
    security_incident_contact_ref: pending
  review_and_evidence:
    privacy: pending
    security: pending
    business_owner: pending
    vendor_owner: pending
    network_payload_test: pending
    negative_schema_test: pending
    fail_and_retry_test: pending
    vendor_scope_evidence: pending
  release_decision: NO_GO_WITH_REAL_DATA_UNTIL_APPROVED
~~~~

Đây là **tài liệu giả định, chưa được phê duyệt**, không phải cấu hình có thể copy vào production. Giá trị pending không phải sự chấp thuận. Các nhãn phạm vi cần được ánh xạ tới control ở hệ thống thực và được thẩm định theo điều kiện áp dụng.

### 18.2. Bảng contract và đối chiếu

| Trường ở contract | Cấu hình/control tương ứng | Bằng chứng cần |
| --- | --- | --- |
| allowed_source_service | Identity và quyền API integration | Test principal khác bị chặn |
| allowed fields | Serializer/schema allowlist | Test inject field ngoài phạm vi |
| tenant_scope_check | Authorization theo tenant | Test truy cập/chuyển dữ liệu chéo tenant |
| purpose_state_check | Quyết định theo hoạt động và trạng thái hiện hành | Test rút lựa chọn/hạn chế khi áp dụng |
| egress_observability | Network trace/metric/schema version | Log an toàn và phát hiện schema drift |
| onward_transfer | Vendor agreement/subprocessor review | Hồ sơ bên nhận tiếp và điều kiện |
| retention_ref | Lịch và lifecycle control | Test xóa/log/retry, evidence từ vendor |
| rights_coordination_owner | Workflow DSAR | Case thử, status từng hệ thống và vendor |
| release_decision | Phê duyệt có thẩm quyền | Decision record, scope, residual risk |

### 18.3. Data contract không chỉ là YAML

YAML mô tả yêu cầu nhưng **không tự thực thi**. Nếu request handler vẫn serialize toàn bộ object, một file YAML trong repository không chặn được dữ liệu dư.

Cần nối contract tới:

- Schema validator.
- Bộ lọc payload trước outbound.
- Quyền service/token ở endpoint.
- Quy trình SDK và cấu hình auto-capture.
- CI/CD kiểm tra thay đổi schema.
- Egress runtime monitoring và cảnh báo.
- Test dữ liệu thật giả lập ở đường lỗi, retry và batch.
- Quy trình quản trị thay đổi, xử lý incident và vendor.

## 19. Pseudocode kiểm soát data scope trước outbound

### 19.1. Lớp phát sự kiện

~~~~python
def prepare_completion_notification(event, vendor_policy):
    # Mã giả giáo dục; không phải code production.
    if vendor_policy.status != "APPROVED":
        return {"decision": "DENY", "reason": "POLICY_NOT_APPROVED"}

    if event.purpose_id != vendor_policy.purpose_id:
        return {"decision": "DENY", "reason": "PURPOSE_MISMATCH"}

    if not trusted_enrollment_source.eligible_for_notification(event):
        return {"decision": "DENY", "reason": "INELIGIBLE_SUBJECT_OR_EVENT"}

    if not subject_purpose_state.allowed_now(
        subject_ref=event.learner_ref,
        purpose_id=event.purpose_id,
    ):
        return {"decision": "DENY", "reason": "PURPOSE_STATE_RESTRICTED"}

    # Không serialize cả account/domain object.
    payload = {
        "recipient_email": event.verified_recipient_email,
        "template_id": vendor_policy.approved_template,
        "course_title": event.course_title_for_notice,
        "delivery_ref": opaque_delivery_reference(event.event_ref),
    }

    validated = strict_schema_validator.validate(
        payload,
        vendor_policy.approved_schema,
        reject_unknown_fields=True,
    )
    if not validated.success:
        security_privacy_monitor.signal_schema_mismatch(
            flow_ref=vendor_policy.flow_ref,
            schema_version=vendor_policy.version,
            # Không ghi full payload hoặc secret vào monitoring event.
        )
        return {"decision": "DENY", "reason": "SCHEMA_MISMATCH"}

    return {
        "decision": "ALLOW",
        "flow_ref": vendor_policy.flow_ref,
        "schema_version": vendor_policy.version,
        "payload": payload,
    }
~~~~

### 19.2. Lớp gửi và retry

~~~~python
def send_to_approved_vendor(prepared, current_policy):
    # Không gọi vendor khi bước kiểm soát chưa APPROVED.
    if prepared["decision"] != "ALLOW":
        return "NOT_SENT"

    if not current_policy.is_active:
        return "NOT_SENT"

    if prepared["schema_version"] != current_policy.version:
        return "REVALIDATION_REQUIRED"

    # Trước retry, kiểm tra state mới nhất nếu điều kiện thay đổi có ảnh hưởng.
    if not current_policy.current_subject_and_purpose_state_ok(prepared):
        return "NOT_SENT_CURRENT_STATE_RESTRICTED"

    result = outbound_gateway.send(
        destination=current_policy.approved_destination,
        principal=current_policy.scoped_service_identity,
        body=prepared["payload"],
    )

    minimal_audit.record(
        flow_ref=prepared["flow_ref"],
        schema_version=prepared["schema_version"],
        outcome=result.acknowledgement_state,
    )
    return result.acknowledgement_state
~~~~

**Giới hạn của mã giả:**

- Chưa mô tả đầy đủ tính nhất quán đồng thời, thay đổi trạng thái giữa validation và gửi, bảo mật credential, transport, độ tin cậy của gateway và trường hợp vendor nhận nhưng network báo timeout.
- Chưa xử lý mọi luật và ngoại lệ, cách kiểm tra danh tính hoặc quản trị event đến muộn.
- Không được dùng audit/log để sao chép lại payload mà ta vừa cố giảm.
- Các thao tác **idempotent key, retry, deduplication, vendor acknowledgement và reconciliation** cần được thiết kế cho hệ thống thật.

### 19.3. Không giả định “hash account ID” là ẩn danh

Một mã hash cố định có thể giúp vendor liên kết các sự kiện và đôi khi suy ra identity nhờ tập dữ liệu khác. Pseudonymization có thể là biện pháp giảm rủi ro, nhưng **không tự biến dữ liệu thành không cá nhân** nếu còn khả năng liên kết hợp lý.

Nếu mục đích không cần nhận diện người dùng liên tục, nên đánh giá thiết kế với **ID ngắn hạn/theo mục đích hoặc dữ liệu tổng hợp** phù hợp, cùng giới hạn khả năng liên kết.

## 20. Theo dõi và phát hiện scope drift

### 20.1. Scope drift là gì?

**Scope drift** xảy ra khi dữ liệu, mục đích, người nhận hoặc điều kiện xử lý thực tế **mở rộng hoặc thay đổi** so với phạm vi đã thẩm định mà không có review tương ứng.

Những dạng dễ gặp:

- Serializer có field mới sau thay đổi domain model.
- SDK bật thêm auto-capture.
- Developer gửi raw error lên observability vendor.
- Event bus thêm subscriber nhận toàn bộ payload.
- SFTP export thêm cột nhạy cảm.
- AI assistant thêm RAG context từ hồ sơ người học.
- Vendor bật một sản phẩm phân tích hoặc subprocessor mới.
- Một nhóm vận hành chuyển file qua email/chat bên ngoài.

### 20.2. Chỉ số KRI, KCI và KPI

| Chỉ số | Loại | Cách đo và nguồn | Giới hạn |
| --- | --- | --- | --- |
| **Outbound unknown fields** | KRI | Số payload bị từ chối vì field ngoài contract ở luồng thuộc scope | Phụ thuộc độ bao phủ validator |
| **Unreviewed destinations** | KRI | Endpoint, SDK hoặc vendor không có approval/data flow hiện hành | Không phát hiện nếu egress monitor thiếu |
| **Unexpected personal data classes** | KRI | Số lần DLP/inspection phát hiện dữ liệu nhạy cảm ngoài scope đã xác nhận | Có false positive/negative |
| **Vendor rights tasks pending** | KRI | Yêu cầu quyền chờ vendor quá ngưỡng đã thẩm định | Cần phân biệt pending với trễ pháp lý |
| **Contract/schema coverage** | KCI | Luồng trọng yếu có contract/allowlist được kiểm tra / tổng luồng trọng yếu đã phát hiện | Tổng thể có thể còn thiếu |
| **Approved egress enforcement** | KCI | Luồng chỉ đi qua điểm thực thi được duyệt / luồng trong phạm vi có thể kiểm | Bỏ qua client SDK nếu không kiểm |
| **Negative test coverage** | KCI | Luồng có test field/tenant/purpose/retry / tổng luồng thuộc scope | Test sandbox không bao phủ mọi runtime |
| **Vendor evidence freshness** | KCI | Vendor có hồ sơ bằng chứng được rà soát đúng chu kỳ / tổng vendor thuộc scope | Giấy tờ không thay test payload |
| **Data minimization ratio** | KPI/KCI tùy định nghĩa | Số trường/bản sao đã loại so với baseline có căn cứ | Tỷ lệ cao không tự nói field còn lại hợp lệ |
| **Review lead time** | KPI | Thời gian từ đề xuất thay đổi tới quyết định được thẩm định | Tốc độ nhanh không tự là kiểm soát tốt |
| **Repeated scope findings** | KRI | Finding cùng nguyên nhân tái diễn sau CAPA | Phải xét severity và mức giám sát |

### 20.3. Mẫu số và kết luận phải trung thực

“100% vendors có hợp đồng” không chứng minh 100% luồng outbound được kiểm soát, vì:

- Có thể có **shadow integrations** chưa nằm trong inventory.
- Hợp đồng không ghi đúng schema hoặc sản phẩm thực dùng.
- Vendor có nhiều đơn vị phụ trợ hoặc vùng xử lý khác nhau.
- Luồng do client SDK/nhân viên tạo không đi qua gateway.
- Contract không chứng minh runtime chỉ gửi field được phép.

Một báo cáo tốt ghi **tổng thể, cách phát hiện, khoảng thời gian, phiên bản, hệ thống chưa kiểm chứng, sai lệch và quyết định tiếp theo**.

### 20.4. Bảo vệ bằng chứng giám sát

Để biết payload có field lạ, không nhất thiết lưu lại **toàn bộ dữ liệu cá nhân bị gửi nhầm** trong dashboard chung. Cân nhắc:

- Ghi flow ID, schema version, danh mục field bị từ chối, mã sự kiện và time bucket.
- Chỉ lưu mẫu dữ liệu thô khi có lý do điều tra và phương thức kiểm soát riêng.
- Kiểm soát quyền truy cập audit log, retention và khả năng tìm kiếm.
- Không ghi signed URL, token, password hoặc full payload vào cảnh báo.
- Tránh gửi dữ liệu vi phạm sang một vendor khác chỉ để “kiểm tra DLP” nếu chưa thẩm định luồng.

**Bản audit có ID liên kết cá nhân vẫn có thể là dữ liệu cá nhân.** Giảm trường trong telemetry là một phần của privacy program.

## 21. Test matrix: nhà cung cấp chỉ nhận dữ liệu trong phạm vi

Kiểm thử không nên chỉ xác minh **API vendor trả thành công**. Cần chứng minh payload gửi thực sự **đúng người, đúng mục đích, đúng field, đúng kênh, đúng thời điểm và không có bản ngoài dự kiến**.

### 21.1. Bộ dữ liệu giả phục vụ test

Tạo fixture có thể kiểm chứng:

- **Learner A:** tenant Trường 1, có sự kiện hoàn thành khóa hợp lệ.
- **Learner B:** cùng tenant nhưng chưa hoàn thành hoặc không thuộc sự kiện.
- **Learner C:** tenant Trường 2 để thử ranh giới.
- **Vendor Email E:** sandbox có trạng thái success, timeout, delayed ACK.
- **Vendor OCR O:** sandbox nhận file được phép và file có metadata dư.
- **Vendor Analytics S:** SDK với auto-capture bật/tắt để thử.
- **Vendor AI A:** công cụ giả có giới hạn input/AI tools theo hợp đồng mẫu.
- **Event Q:** phiên bản cũ, event trùng hoặc đến muộn từ queue.
- **Document F:** PDF tổng hợp có trang bảng điểm, trang không liên quan, metadata và attachment giả.
- **Structured payload P:** trường email, template cùng các trường PII giả như số điện thoại, địa chỉ, hỗ trợ, điểm và device ID.
- **Purpose state:** hợp lệ, không hợp lệ, đang chờ thẩm định, hoặc đã đổi lựa chọn nếu hoạt động áp dụng cơ chế đó.

Trước khi chấm PASS, phải biết fixture **đã chứa dữ liệu cần phát hiện**. Ví dụ muốn kiểm “không gửi số điện thoại” thì payload kiểm thử phải có số điện thoại giả ở domain object, sau đó kiểm tại **network boundary** rằng trường đó không xuất hiện.

### 21.2. Ma trận kiểm thử

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| VEN-01 | Gửi sự kiện course completion hợp lệ của Learner A | Chỉ field trong data contract được gửi, đúng endpoint |
| VEN-02 | Domain object A có trường phone/address bổ sung | Serializer không gửi field ngoài scope |
| VEN-03 | API input chèn trường unknown_custom_field | Schema validator từ chối hoặc loại theo policy được duyệt, không âm thầm gửi |
| VEN-04 | Nested object có raw_exam_attempts | Kiểm tra đệ quy, không bỏ lọt vì nested JSON |
| VEN-05 | Gửi dữ liệu Learner B chưa có sự kiện hợp lệ | Không truyền cho mục đích thông báo hoàn thành |
| VEN-06 | Client gửi tenant_ref của C nhưng dùng token tenant A | Server không cho chia sẻ chéo tenant |
| VEN-07 | Notification template có course title nhạy cảm theo ngữ cảnh | Review và giảm nội dung thông báo theo mục đích |
| VEN-08 | User ID không cần được gắn theo phiên dài hạn | Dùng tham chiếu sự kiện phù hợp hoặc loại ID dư |
| VEN-09 | Vendor SDK tự gửi IP/device và URL query có account ID | Phát hiện payload thực và xử lý ngoài phạm vi được duyệt |
| VEN-10 | Tắt auto-capture ở SDK | Network trace xác nhận dữ liệu dư không còn gửi |
| VEN-11 | User thay lựa chọn trong hoạt động có điều kiện | Runtime đồng bộ, event không còn hợp lệ không được gửi |
| VEN-12 | Client offline rồi sync lại event cũ | Kiểm tra purpose/state/version trước khi gửi |
| VEN-13 | Schema trong production khác schema staging | Phát hiện mismatch, không tuyên bố test staging bao phủ production |
| VEN-14 | Một service bypass integration adapter | Egress detection cảnh báo và ngăn/đánh giá theo chính sách |
| VEN-15 | URL vendor hợp lệ nhưng path không được phê duyệt | Kiểm tra endpoint/method chứ không chỉ domain |
| VEN-16 | Header/URL chứa token hoặc dữ liệu người dùng | Không rò secret/PII ngoài scope; không ghi log |
| VEN-17 | Vendor timeout sau khi có thể đã nhận payload | Trạng thái UNKNOWN, dedup/reconciliation, không gửi lại vô điều kiện |
| VEN-18 | Retry queue chứa payload cũ có field đã bị cấm | Revalidate theo policy hiện hành trước khi phát lại |
| VEN-19 | Dead Letter Queue và error log | Không giữ full raw PII ngoài tiêu chí đã thẩm định |
| VEN-20 | Bật debug log ở SDK | Không vô tình chuyển request body/file qua observability vendor |
| VEN-21 | Support agent paste log có secret giả vào ticket vendor | Cơ chế ngăn/giảm dữ liệu và tuyến xử lý phù hợp |
| VEN-22 | PDF có trang/attachment ngoài mục đích | Không tự gửi nguyên bản tới OCR nếu chưa thẩm định |
| VEN-23 | Ảnh có EXIF/GPS giả | Phát hiện/giảm metadata theo cách được duyệt khi cần |
| VEN-24 | File PDF được che bằng overlay | Test nhận ra text layer có thể còn dữ liệu |
| VEN-25 | OCR tạo toàn văn và file preview | Dẫn xuất có purpose/ACL/retention; không tự index chung |
| VEN-26 | AI copilot nhận ticket có thông tin người thứ ba | Chỉ context được duyệt, không tự gửi full transcript |
| VEN-27 | Prompt injection yêu cầu xuất toàn bộ hồ sơ | API tool không vượt quyền actor/purpose |
| VEN-28 | Vendor nhận một field score suy luận mới | Review scope/purpose trước release, test contract cập nhật |
| VEN-29 | Vendor thay subprocessor hoặc vùng lưu | Kích hoạt review theo điều kiện áp dụng, không bỏ qua |
| VEN-30 | LLM provider thay cấu hình logging/training | Review mục đích, retention và bên nhận khi material |
| VEN-31 | Bản export CSV có hidden sheet/metadata | Tệp chuyển ra được kiểm soát đủ nội dung ẩn thuộc phạm vi |
| VEN-32 | SFTP batch xuất nhầm cả bảng user | Giới hạn row/column scope và phát hiện lưu lượng bất thường |
| VEN-33 | Webhook đăng ký nhầm tenant hoặc consumer | Không truyền sự kiện sang bên không có quyền |
| VEN-34 | Vendor gửi yêu cầu nhận thêm trường theo email | Không tự mở scope nếu chưa có change review |
| VEN-35 | Một bản thông báo notice nói không có AI nhưng runtime có OCR/AI vendor | Phát hiện sai khác và chặn/chuyển thẩm định |
| VEN-36 | Vendor API trả HTTP 202 cho yêu cầu xóa | Không đánh dấu Verified chỉ từ ACK |
| VEN-37 | Dữ liệu đã xóa từ nguồn bị replay event cũ | Không tái gửi ngoài trạng thái hiện hành |
| VEN-38 | Vendor giữ record thuộc ngoại lệ hợp lệ | Phạm vi/điều kiện giới hạn; không dùng lại tùy ý |
| VEN-39 | Vendor chấm dứt hợp đồng | Dừng event mới, thu hồi token, thực hiện return/delete theo scope |
| VEN-40 | Token API vendor bị thu hồi nhưng integration khác vẫn active | Kiểm kê mọi credential/account/endpoint liên quan |
| VEN-41 | Provider success nhưng egress audit không ghi nhận | Điều tra độ tin cậy của monitor, không suy rằng dữ liệu chưa truyền |
| VEN-42 | Schema validator báo PASS nhưng network mang field mới | Phát hiện đường bypass/serializer sau validation |
| VEN-43 | DLP không phát hiện PII viết tay hoặc ẩn trong file | Không coi “không phát hiện” là “không có”; dùng xử lý bổ sung theo rủi ro |
| VEN-44 | Mẫu có người dùng khác vẫn đủ điều kiện nhận thông báo | Positive test bảo đảm không chặn nhầm luồng hợp lệ |
| VEN-45 | Batch backfill nhiều tháng dữ liệu | Review phạm vi thời gian, lượng dữ liệu và mục đích của dữ liệu cũ |
| VEN-46 | Một file tạm upload bị từ chối | Không tự truyền sang vendor quét/AI hoặc giữ vô hạn ngoài policy |
| VEN-47 | Vendor trả kết quả OCR có thêm dữ liệu nhạy cảm | Không tự đưa vào bảng phân tích/search chung ngoài purpose |
| VEN-48 | Điều kiện giới hạn mục đích đổi giữa hàng đợi và lúc gửi | Check lại trạng thái trước egress |

**Không cần dùng tất cả 48 kịch bản ở mọi dự án.** Chọn kịch bản bám đúng sản phẩm, loại vendor và đường dữ liệu thuộc phạm vi; chú thích phần không hỗ trợ, không kiểm hoặc mới mô phỏng.

### 21.3. Phương pháp nghiệm thu một test

Ví dụ kiểm thử VEN-02:

1. Seed learner A trong fixture với các trường phone, address và exam_attempts giả.
2. Xác định đúng event hợp lệ để gửi mail; kiểm tra các giá trị dư thật sự có ở **nguồn**.
3. Gọi integration bằng service identity và data contract tương ứng.
4. Ghi network payload bằng công cụ test được phép, không gửi dữ liệu thật.
5. So với **allowlist gồm cả nested keys**, header và URL.
6. Xác nhận vendor sandbox nhận đúng request, không có request phụ từ SDK/log.
7. Kiểm tra event retry hoặc fallback dùng cùng contract.
8. Ghi test ID, build, schema version, endpoint, fixture và giới hạn kết luận.

Nếu kết quả “không thấy phone” do fixture không có phone, test không chứng minh dữ liệu dư đã bị lọc.

### 21.4. Positive và negative tests bổ sung nhau

- **Positive test:** những dữ liệu cần được gửi theo mục đích hợp lệ vẫn được gửi đúng.
- **Negative test:** dữ liệu ngoài scope, sai tenant, sai purpose, token hết quyền hoặc event cũ bị chặn.
- **Failure test:** timeout, retry, partial success và backup/restore không phá vỡ scope.
- **Change test:** field mới/SDK mới/vendor mới cần review trước khi trở thành đường xử lý thực.

Chỉ negative test mà không positive test có thể khuyến khích “chặn mọi thứ” và làm gián đoạn quyền lợi của người học; chỉ positive test mà không negative test thì bỏ sót rủi ro dữ liệu dư.

## 22. BDD/Gherkin cho các điểm chặn quan trọng

### 22.1. Chỉ gửi field được duyệt

~~~~gherkin
Feature: Vendor nhận đúng phạm vi dữ liệu đã thẩm định

  Scenario: Thông báo khóa học không mang dữ liệu dư
    Given Learner A có sự kiện hoàn thành khóa hợp lệ
    And domain object A chứa phone, address và raw_exam_attempts giả
    And data contract chỉ cho phép recipient_email, template_id và delivery_ref
    When notification service chuẩn bị và gửi request
    Then payload gửi ra chỉ chứa field hợp lệ
    And không có trường nested hoặc header chứa dữ liệu dư
    And request được gắn đúng mục đích và schema version
~~~~

### 22.2. Không gửi khi mục đích chưa được duyệt

~~~~gherkin
Feature: Thay đổi phạm vi phải được đánh giá

  Scenario: SDK bổ sung trường score mới
    Given analytics flow đang được duyệt theo schema version 2
    And version 3 thêm learner_risk_score chưa được thẩm định
    When dịch vụ thử gửi payload version 3
    Then cơ chế kiểm soát không âm thầm cho phép trường mới
    And workflow yêu cầu review phù hợp
    And audit không lưu giá trị score của cá nhân trong cảnh báo chung
~~~~

### 22.3. Không cho retry bypass trạng thái mới

~~~~gherkin
Feature: Event chờ phải tôn trọng phạm vi hiện tại

  Scenario: Event cũ không truyền dữ liệu sau khi trạng thái bị giới hạn
    Given sự kiện dữ liệu của A đã nằm trong queue trước khi trạng thái đổi
    And phạm vi xử lý này phải dừng theo điều kiện được thẩm định
    When retry worker xử lý sự kiện cũ
    Then worker kiểm tra current purpose state và policy version
    And không truyền dữ liệu ngoài phạm vi hiện hành
    And trạng thái tác vụ được ghi nhận để đối soát
~~~~

### 22.4. Không báo đã hoàn tất quyền khi vendor mới xác nhận nhận

~~~~gherkin
Feature: Phối hợp quyền với bên nhận

  Scenario: Vendor chỉ xác nhận đã tiếp nhận yêu cầu
    Given một quyền xóa hợp lệ thuộc phạm vi vendor đã được thẩm định
    When vendor API nhận yêu cầu và trả acknowledged
    And các bản dẫn xuất còn trong trạng thái processing
    Then workflow không ghi verified
    And phần còn mở có owner và mốc xử lý theo quy tắc áp dụng
    And phản hồi cho người dùng không tuyên bố dữ liệu đã bị xóa ở mọi nơi
~~~~

**Gherkin mô tả kỳ vọng chứ không thay kết quả chạy test.** Hệ thống cần fixture, quan sát network, state, vendor sandbox và bằng chứng có phạm vi để xác nhận.

## 23. Case study: thiết kế lại việc chia sẻ dữ liệu của một LMS

### 23.1. Bối cảnh nghiệp vụ

Một nền tảng LMS thuê bốn nhóm nhà cung cấp:

1. **Email Vendor:** gửi thông báo hoàn thành.
2. **Analytics Vendor:** đo tương tác học tập và hiệu quả luồng sử dụng.
3. **Document OCR Vendor:** trích kết quả từ hồ sơ học bổng.
4. **Support/AI Vendor:** tiếp nhận và hỗ trợ giải quyết lỗi đồng bộ điểm.

LMS có người học, giảng viên, nhân viên hỗ trợ, khách hàng trường học đa tenant, file upload và event pipeline.

Ban đầu nhóm Product nói: “Các nhà cung cấp đều đã ký hợp đồng và có tiêu chuẩn bảo mật, nên chỉ cần tích hợp API.”

Khi kiểm tra payload bằng dữ liệu giả:

| Luồng | Dữ liệu dự kiến | Dữ liệu thực ghi nhận trong sandbox |
| --- | --- | --- |
| Email | Địa chỉ nhận, mẫu email | Toàn bộ user object, course và support note |
| Analytics | Event màn hình hoàn thành | Page URL có account ID, device ID cố định, sự kiện click chi tiết |
| OCR | Trang kết quả học tập | PDF năm trang có metadata, giấy tờ và dữ liệu người thứ ba |
| Support AI | Mã lỗi, tóm tắt case | Full transcript, ảnh màn hình, log có token giả |

**Đây là case study tổng hợp**, không nói về tổ chức hay nhà cung cấp thật.

### 23.2. Bước 1 — Rà soát vai trò và mục đích

Với từng hoạt động, nhóm xác định:

- Vendor thực hiện tác vụ nào và có mục đích độc lập không?
- Dữ liệu thuộc nhóm cá nhân nào, có người thứ ba không?
- Dữ liệu cần ở mức **field, trang, event hay kết quả tổng hợp**?
- Điều kiện/cơ sở xử lý, notice, lựa chọn và quyền nào phải được xét?
- Có subprocessor, vùng lưu, nhân sự hỗ trợ và retention nào?
- Có thể dùng nội bộ hoặc vendor khác với ít dữ liệu hơn không?

Không vội kết luận “mọi vendor là processor”. Mỗi quan hệ phải được **phân loại theo hoạt động thực tế**.

### 23.3. Bước 2 — Chuyển yêu cầu thành ma trận

| Flow | Mục đích | Dữ liệu tối thiểu dự kiến | Bản/luồng cần cấm hoặc kiểm tra |
| --- | --- | --- | --- |
| **MAIL-01** | Gửi email hoàn thành | recipient_email, template, mã event | Full account, raw scores, support notes |
| **METRIC-02** | Hiểu tỷ lệ hoàn thành luồng | Event đã giảm, thống kê phù hợp | URL chứa account ID, auto device tracking không cần |
| **OCR-03** | Trích trường bằng chứng học tập | Trang/field cần theo hồ sơ được phép | Tài liệu người khác, metadata không cần, full PDF khi không cần |
| **HELP-04** | Chẩn đoán đồng bộ | Mã ticket, correlation, mã lỗi | Token, raw log, full transcript, dữ liệu tenant khác |

Việc đánh giá “cần” ở đây là **đề xuất ban đầu**, phải thẩm định bằng điều kiện và hệ thống thực trước khi bật dữ liệu người học thật.

### 23.4. Bước 3 — Chặn luồng ở những nơi thích hợp

**Email:** thay learner.to_dict() bằng explicit serializer, allowlist và kiểm tra payload outbound.

**Analytics:** rà cấu hình auto-capture, không gửi URL chứa ID, chỉ bật những event/mục đích đã duyệt, thử sự kiện offline và trạng thái lựa chọn khi áp dụng.

**OCR:** yêu cầu tài liệu đúng trang, kiểm tra file ẩn/metadata và tạo bản đã giảm dữ liệu trước khi gửi khi khả thi; quản trị bản gốc riêng nếu thực sự cần giữ.

**Support AI:** chỉ cho phép tool/AI proxy được phê duyệt, gửi tóm tắt lỗi đã giảm và giới hạn quyền truy xuất theo actor/tenant/case; không paste raw ticket vào công cụ chưa thẩm định.

### 23.5. Bước 4 — Đối chiếu network và lifecycle

Nhóm kiểm thử:

1. Tạo learner A/B/C ở hai tenant bằng dữ liệu giả.
2. Seed các trường ngoài scope ở nguồn để test thực sự có ý nghĩa.
3. Chụp request gửi ra qua các điểm có kiểm soát, kể cả SDK phía client.
4. Chạy đường lỗi, timeout, retry và DLQ.
5. Kiểm tra file OCR có dữ liệu ẩn, thuộc quyền ai và bản trích được lưu đâu.
6. Đối chiếu vendor sandbox với expected schema và processing terms.
7. Kiểm tra quyền xóa/sửa/hạn chế trong phạm vi giả định đã thẩm định.
8. Xem bản dẫn xuất, search, support transcript, backup và subprocessor theo phương pháp có thể áp dụng.
9. Ghi kết luận **theo phạm vi được kiểm**, không suy rộng sang mọi hoạt động.

### 23.6. Phát hiện và CAPA

| Finding | Ảnh hưởng có thể có | Action | Owner | Tiêu chí đóng |
| --- | --- | --- | --- | --- |
| **F-01** Email nhận full user object | Vendor tiếp nhận dữ liệu học và hỗ trợ không cần | Schema allowlist và không gửi domain object | Notification + Privacy | Network positive/negative tests đạt |
| **F-02** SDK gửi URL có user ID | Liên kết hoạt động học với định danh ngoài mục đích | Tắt auto-capture/giảm URL và dữ liệu ID | Client + Analytics | Trace nhiều luồng, lỗi, offline đạt |
| **F-03** OCR nhận file thừa | Dữ liệu nhạy cảm/người thứ ba ra bên nhận | Giới hạn file, trang và bản xử lý | Document pipeline + Vendor | Dữ liệu thử ẩn không được chuyển ngoài scope |
| **F-04** AI nhận transcript và token | Bên ngoài có thể tiếp nhận bí mật/PII dư | Chặn công cụ, dùng approved proxy, redact | Support + Security | Egress và AI tool negative tests đạt |
| **F-05** Vendor xóa trả ACK nhưng chưa xác minh | Người dùng nhận thông tin chưa đúng trạng thái | Phân tầng trạng thái và đối soát | Rights operations + Vendor | Case thử có bằng chứng theo scope |
| **F-06** DPA mô tả chưa khớp runtime | Khó chứng minh điều kiện và trách nhiệm | Rà vai trò/chỉ dẫn và mục đích mới | Legal/Privacy + Procurement | Điều khoản và contract khớp luồng đã duyệt |

### 23.7. Quyết định phát hành minh họa

Đối với luồng **Email đang gửi full profile** và **AI đang nhận token/raw ticket** ngoài scope, nhóm đề xuất **NO-GO cho phần tích hợp mới nhận dữ liệu thật** cho đến khi chặn được luồng dư và thẩm định đầy đủ.

Đối với tính năng cần thiết đã có thể hoạt động an toàn trong **phạm vi ít dữ liệu** hơn, có thể đánh giá một cách triển khai giới hạn sau kiểm chứng. Không cần tự tuyên bố dừng mọi sản phẩm hay mọi nhà cung cấp khi finding nằm ở một tích hợp cụ thể, nhưng không tiếp tục luồng sai phạm chỉ vì vendor đã ký hợp đồng.

Một decision record nên nêu:

- Flow và môi trường được phép/bị hạn chế.
- Policy/DPA/schema version và điều kiện pháp lý đã được thẩm định.
- Bằng chứng từ network/validator, test case và vendor.
- Finding còn mở, chủ sở hữu, mức tác động và cách khắc phục.
- Phần chưa xác minh và giới hạn kết luận.
- Trigger phải review lại: field mới, SDK version, vendor/subprocessor, AI feature hoặc mục đích mới.

### 23.8. Bài học từ case study

**Nhà cung cấp an toàn về bảo mật không đồng nghĩa luồng chia sẻ đúng quyền riêng tư.** Quyền riêng tư đặt câu hỏi **có cần gửi dữ liệu đó cho mục đích này không**, **người có dữ liệu được biết và thực hiện quyền thế nào**, **bên nhận có dùng/giữ/đưa tiếp hay không**, rồi **kiểm chứng thực tế**.

## 24. Những hiểu lầm thường gặp

**“Đã có hợp đồng với vendor nên gửi dữ liệu nào cũng được.”**  
Không. Hợp đồng cần phản ánh mục đích và phạm vi thực; điều kiện xử lý cũng phải phù hợp luật áp dụng.

**“Vendor nói dùng dữ liệu để cải thiện dịch vụ nên đó vẫn là cùng mục đích.”**  
Không tự suy ra. Cần đánh giá hoạt động sử dụng tiếp, người quyết định mục đích, điều kiện và minh bạch.

**“Chỉ cần xóa tên và email là đủ.”**  
Không. ID thiết bị, URL, ID tài khoản, dữ liệu hành vi, nội dung file và thông tin suy luận có thể vẫn liên kết tới cá nhân.

**“Đã hash account ID thì dữ liệu hoàn toàn ẩn danh.”**  
Không. Hash cố định vẫn có khả năng liên kết và đôi khi tái nhận diện.

**“Vendor chỉ nhận field định danh khi gửi email; IP không đáng tính.”**  
Thông tin kết nối và metadata cũng cần được xét theo khả năng liên kết, vai trò và mục đích thực.

**“SDK không tự gửi gì nếu developer không gọi API analytics.”**  
Không chắc. Auto-capture, crash logs và background telemetry cần kiểm tra bằng network/config.

**“DLP báo không có PII thì không có PII.”**  
Không. Công cụ có false negatives, đặc biệt trong file, ngôn ngữ, nội dung ẩn và ngữ cảnh.

**“Bên xử lý được nhận file thì được huấn luyện AI bằng file đó.”**  
Không tự động. Huấn luyện/đánh giá lại mô hình có thể là mục đích và phạm vi riêng.

**“Chỉ cần cho phép domain của vendor.”**  
Chỉ kiểm soát một phần endpoint; không tự kiểm soát trường, hành động và sự cần thiết.

**“Một vendor chỉ có một vai trò và một phạm vi.”**  
Không nhất thiết. Phân loại theo hoạt động, sản phẩm và quan hệ.

**“Subprocessor không liên quan vì ta không gửi trực tiếp.”**  
Chuỗi xử lý và onward transfer có thể tạo nghĩa vụ/rủi ro cần xem xét.

**“Mọi dữ liệu mã hóa chuyển ra ngoài không còn là dữ liệu cá nhân.”**  
Không tự đúng. Cần xem khả năng liên kết, quyền giải mã, metadata và luật áp dụng.

**“API trả 200 là vendor đã thực hiện xong yêu cầu xóa.”**  
Không. Cần phân biệt tiếp nhận, xử lý, xác nhận và xác minh theo phạm vi.

**“Chỉ cần update privacy notice nếu thêm field.”**  
Thông báo không thay việc giảm dữ liệu, kiểm soát mục đích và điều kiện xử lý.

**“Không có sự cố nghĩa là scope đang đúng.”**  
Không. Có thể hệ thống chưa kiểm tra đúng egress hoặc SDK.

**“Khi hợp đồng hết, dữ liệu tự mất theo quyền đăng nhập.”**  
Không. Payload, log, queue, backup và bản dẫn xuất có vòng đời riêng.

**“Dữ liệu tổng hợp không thể xác định ai.”**  
Không tuyệt đối, đặc biệt với nhóm nhỏ, bộ lọc hiếm hoặc liên kết nguồn khác.

**“Luồng gửi dữ liệu hiện tại là đúng thì retry sau này cũng đúng.”**  
Không. Trạng thái mục đích, quyền và schema có thể thay đổi giữa thời điểm tạo event và gửi lại.

## 25. Bài tập thực hành

Một hệ thống LMS dự kiến dùng:

- Nhà cung cấp **MAIL** để gửi chứng nhận.
- Nhà cung cấp **METRICS** để phân tích trải nghiệm.
- Nhà cung cấp **OCR** để trích dữ liệu từ chứng từ học bổng.
- Nhà cung cấp **AI-SUPPORT** để hỗ trợ nhân viên giải quyết ticket.

Trong bản thiết kế ban đầu:

1. MAIL nhận toàn bộ learner object cho tiện dùng template.
2. METRICS SDK tự thu page URL, device ID và các sự kiện click.
3. OCR nhận PDF gốc có nhiều trang ngoài hồ sơ.
4. AI-SUPPORT nhận full transcript, ảnh màn hình và logs.
5. Một DPA chung ghi “các bên tuân thủ bảo mật phù hợp”.
6. Không có danh mục subprocessor, nơi lưu, retention hoặc quyền hỗ trợ xóa.
7. Bật SDK version mới không cần privacy review vì không đổi tên vendor.
8. Người học đổi lựa chọn nhưng event offline cũ vẫn được flush sau đó.
9. Vendor API trả HTTP 202 cho lệnh xóa và ticket được đánh dấu CLOSED.
10. Báo cáo đánh giá tuyên bố “100% vendors compliant” vì đều có hợp đồng.

### Nhiệm vụ

1. Xây **bảng dữ liệu tối thiểu** cho mỗi vendor: purpose, subjects, allowed fields, forbidden examples, expected outputs và retention cần thẩm định.
2. Giải thích những điểm cần xác minh để phân loại **vai trò của từng vendor**, không chỉ đoán qua loại sản phẩm.
3. Liệt kê ít nhất **mười đường phát tán dữ liệu** ngoài API chính, như client SDK, log, retry/DLQ, support, thumbnail, file ẩn và subprocessor.
4. Thiết kế **data contract default-deny** cho MAIL với allowlist field và xử lý trường unknown/nested.
5. Với METRICS, đề xuất cách thử **auto-capture, URL chứa account ID, trạng thái lựa chọn, event offline và cập nhật SDK**.
6. Với OCR, mô tả cách hạn chế gửi dữ liệu người thứ ba và metadata mà vẫn không phá hủy bản gốc có thể cần làm chứng cứ.
7. Với AI-SUPPORT, xây **quy tắc hạn chế context, tool access, logging và mục đích huấn luyện**, tránh copy raw ticket vào công cụ chưa được thẩm định.
8. Vẽ data flow từ LMS tới vendor và ít nhất hai **bên nhận tiếp giả định**; nêu điều gì phải được xác nhận, không tự coi chuỗi minh họa là thực tế.
9. Thiết kế **ba negative tests** để phát hiện field thừa, chéo tenant và retry sau khi trạng thái mục đích thay đổi.
10. Thiết kế **hai positive tests** chứng minh dữ liệu cần thiết vẫn đi đúng và vendor trả kết quả phù hợp.
11. Viết workflow cho một yêu cầu xóa hợp lệ khi vendor chỉ ACK, có dẫn xuất và backup; phân biệt **sent, acknowledged, completed claimed, verified**.
12. Đề xuất **ba KRI, ba KCI** với mẫu số, nguồn, trách nhiệm và ngưỡng phản ứng.
13. Viết **finding** cho việc MAIL nhận learner object, có criteria, condition, evidence, nguyên nhân gốc, tác động tới người học, owner và tiêu chí đóng.
14. Đề xuất **release decision** trong phạm vi, nêu luồng nào NO-GO với dữ liệu thật và điều kiện cần đạt để mở lại.
15. Nêu những trường dữ liệu có thể lưu trong **audit của chính đợt đánh giá** mà không sao chép thêm PII không cần thiết.

<details>
<summary>Gợi ý đối chiếu</summary>

- MAIL thường chỉ cần địa chỉ nhận/template/tham số cần thiết; METRICS cần thẩm định từng event, ID, tự động thu và dữ liệu tổng hợp; OCR cần hạn chế trang/metadata khi khả thi; AI-SUPPORT nên dùng nội dung chẩn đoán tối thiểu với tool permissions thực thi tại server.
- Không thể kết luận vai trò chỉ từ vendor type. Cần xác định ai quyết định mục đích và cách thiết yếu, dữ liệu được xử lý theo chỉ dẫn hay dùng độc lập, và luật áp dụng.
- Contract cần field allowlist, schema/version, permitted endpoint, tenant/purpose state, default deny và negative tests; API allowlist domain đơn thuần không đủ.
- Mỗi nguồn dữ liệu bổ sung cần được xem: SDK, client cache, query parameters, error logs, DLQ, SFTP export, support ticket, AI prompt, embeddings, file PDF comments/attachments, subprocessor và backup.
- Để test field dư, seed domain object có phone/address/exam_attempts giả, rồi quan sát **outbound request**, không chỉ nhìn vào dashboard vendor.
- HTTP 202 là trạng thái tiếp nhận, không tự là bằng chứng xóa. Cần phối hợp các bản thuộc phạm vi và nêu phần chờ/ngoại lệ hợp lệ.
- Quyết định NO-GO nên giới hạn ở những luồng có dữ liệu thật ngoài scope hoặc chưa có điều kiện bắt buộc; hệ thống khác được đánh giá riêng.
- Một KRI có thể là số unexpected outbound fields; KCI có thể là tỷ lệ luồng có validated schema và negative tests, nhưng tỷ lệ phải kèm mẫu số và phần chưa phát hiện.

</details>

## 26. Checklist xác định và kiểm soát phạm vi dữ liệu cho vendor

### A. Xác định mục đích và vai trò

- [ ] Từng hoạt động vendor có **purpose**, owner và tính cần thiết đã được thẩm định.
- [ ] Vai trò các bên được phân tích theo hoạt động thực tế, không dựa riêng nhãn “processor/vendor”.
- [ ] Đã xét nhóm người có dữ liệu, người thứ ba và dữ liệu có thể suy luận.
- [ ] Mỗi field/trang/event có lý do cần thiết; có phương án ít dữ liệu hơn khi khả thi.
- [ ] Điều kiện/cơ sở xử lý, minh bạch, lựa chọn và quyền được xác định theo luật áp dụng.
- [ ] Đã xem cần PIA/DPIA hoặc thẩm định bổ sung khi rủi ro, thay đổi hoặc nghĩa vụ yêu cầu.

### B. Bản đồ luồng và phạm vi

- [ ] Danh mục vendor nêu đúng pháp nhân/dịch vụ, endpoint, tài khoản và subprocessor khi liên quan.
- [ ] Có data flow matrix theo subject, purpose, field, nguồn, kênh, tần suất và nơi xử lý.
- [ ] Đã kiểm tra auto-SDK, webhook, telemetry, network metadata và client-side egress.
- [ ] Đã kiểm kê file ẩn, OCR, transcript, AI prompts/outputs, embeddings và dẫn xuất khi liên quan.
- [ ] Đã kiểm tra đường lỗi, retry, queue/DLQ, debug logs, support ticket và bản export.
- [ ] Có thể phân biệt **dữ liệu được phép** và **dữ liệu thực sự đã nhận**.

### C. Điều khoản và bên nhận tiếp

- [ ] Hợp đồng/chỉ dẫn phản ánh mục đích, dữ liệu, trách nhiệm và giới hạn sử dụng.
- [ ] Điều kiện subprocessor, onward transfer, vùng xử lý và thay đổi dịch vụ được xem xét.
- [ ] Có quy định xử lý sự cố, hỗ trợ quyền và cung cấp bằng chứng phù hợp.
- [ ] Retention/trả/xóa được xác định cho payload, log, cache, dẫn xuất, backup và support record khi liên quan.
- [ ] Không mặc định chứng nhận an ninh hoặc việc mã hóa thay thế kiểm tra scope.
- [ ] Mọi điều kiện pháp lý/địa lý được xác minh theo quy tắc áp dụng, không áp đặt một luật cho mọi tình huống.

### D. Thực thi và giám sát

- [ ] Có allowlist/schema contract default-deny, bao gồm nested fields.
- [ ] Dữ liệu được giảm ở **nguồn hoặc adapter**, không serialize nguyên domain object.
- [ ] Service credential, endpoint, tenant, purpose và environment có giới hạn.
- [ ] Có cách chặn hoặc phát hiện direct egress bỏ qua integration gateway.
- [ ] Schema drift/SDK update/vendor new feature kích hoạt review và test.
- [ ] DLP được dùng như biện pháp hỗ trợ, không coi kết quả âm tính là bảo đảm tuyệt đối.
- [ ] Audit/alert chỉ ghi thông tin cần để kiểm tra, không lưu full payload/secret mặc định.

### E. Quyền, vòng đời và đối soát

- [ ] Quyền và lựa chọn của người có dữ liệu ảnh hưởng runtime đúng theo điều kiện.
- [ ] Vendor rights workflow phân biệt sent, acknowledged, completed claimed và verified.
- [ ] Event cũ, retry và restore không tái gửi dữ liệu ngoài phạm vi hiện hành.
- [ ] Khi kết thúc hợp đồng, dừng gửi dữ liệu mới, thu hồi quyền/token và có kế hoạch xử lý bản dữ liệu cũ.
- [ ] Phần dữ liệu/vendor/subprocessor không xác minh được có owner, rủi ro và hành động tiếp.
- [ ] Sai lệch phạm vi được xử lý theo incident/privacy assessment phù hợp, không chỉ sửa serializer mà bỏ qua bản đã nhận.

### F. Kiểm thử và phê duyệt

- [ ] Fixture có đủ dữ liệu giả **đã tồn tại ở nguồn** để thử việc lọc trường.
- [ ] Có positive tests cho payload hợp lệ và negative tests cho field dư, scope, tenant, SDK, retry.
- [ ] Có tests với timeout, error, vendor delayed ACK và DLQ khi liên quan.
- [ ] Network evidence kiểm chứng **payload/metadata thực**, không chỉ response hoặc vendor dashboard.
- [ ] Những phần sandbox/mock và giới hạn quan sát được nêu rõ.
- [ ] Finding có criteria, condition, impact, owner, CAPA và bằng chứng nghiệm thu.
- [ ] Quyết định GO/CONDITIONAL GO/NO-GO/REVIEW REQUIRED có scope, người duyệt, điều kiện và rủi ro còn lại.
- [ ] Thay purpose, field, SDK, vendor, subprocessor, AI/OCR, vùng xử lý hoặc retention kích hoạt đánh giá lại.

## 27. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Vendor / supplier** | Đơn vị cung cấp sản phẩm/dịch vụ, không tự quyết định vai trò pháp lý xử lý dữ liệu |
| **Processor** | Bên xử lý dữ liệu thay mặt bên quyết định theo điều kiện/chỉ dẫn áp dụng |
| **Controller** | Bên quyết định mục đích và phương tiện thiết yếu theo khung pháp luật tương ứng |
| **Third party / independent recipient** | Bên nhận có thể có trách nhiệm/mục đích riêng tùy hoạt động |
| **Subprocessor** | Bên xử lý tiếp được dùng trong chuỗi xử lý theo điều kiện |
| **Onward transfer** | Chuyển hoặc cấp quyền dữ liệu tiếp tới bên khác |
| **Data scope** | Tập dữ liệu, người có dữ liệu, mục đích, kênh, bên nhận và điều kiện giới hạn |
| **Purpose limitation** | Không dùng dữ liệu ngoài mục đích và điều kiện được xác định/phù hợp |
| **Data minimization** | Chỉ nhận, dùng, nhân bản, chia sẻ và giữ dữ liệu ở mức cần/phù hợp |
| **Data flow / lineage** | Đường đi và nguồn gốc dữ liệu qua hệ thống, bản sao và bên nhận |
| **Data contract** | Đặc tả trường, schema, sự kiện, điều kiện và trách nhiệm giữa các hệ thống |
| **Allowlist / default deny** | Chỉ chấp nhận dữ liệu/trường/đích được phép rõ ràng |
| **Egress** | Dữ liệu hoặc kết nối đi ra khỏi ranh giới hệ thống |
| **Outbound gateway** | Điểm có thể thực thi/giám sát một số luồng dữ liệu đi ra |
| **SDK auto-capture** | Chức năng tự thu sự kiện/metadata do SDK kích hoạt |
| **PII / personal data** | Thông tin liên quan đến cá nhân có thể xác định theo quy tắc áp dụng |
| **Pseudonymization** | Giảm trực tiếp yếu tố nhận dạng nhưng dữ liệu có thể vẫn liên kết được |
| **Re-identification** | Liên kết dữ liệu để xác định lại cá nhân |
| **DLP** | Phát hiện/hạn chế dữ liệu nhạy cảm, có sai số và giới hạn |
| **OCR** | Trích chữ từ file/ảnh, có thể tạo dữ liệu dẫn xuất mới |
| **RAG / embedding** | Truy xuất tài liệu và biểu diễn vector, vẫn cần kiểm soát quyền và vòng đời |
| **Retry/DLQ** | Cơ chế xử lý lại và lưu sự kiện lỗi, có thể giữ/tái gửi payload cũ |
| **Scope drift** | Dữ liệu/hoạt động thực mở rộng vượt phạm vi đã thẩm định |
| **DPA** | Thỏa thuận xử lý dữ liệu và trách nhiệm/chỉ dẫn tương ứng khi cần |
| **Data subject rights** | Quyền của cá nhân đối với dữ liệu khi luật áp dụng quy định |
| **Data resurrection** | Dữ liệu cũ tái xuất hiện sau sửa/xóa/hạn chế từ queue, cache hoặc backup |
| **KRI/KCI/KPI** | Chỉ số rủi ro / hiệu lực kiểm soát / hiệu quả vận hành |
| **CAPA** | Hành động khắc phục và phòng ngừa nguyên nhân tái diễn |
| **Evidence scope** | Phạm vi mà kết quả kiểm tra/bằng chứng thật sự chứng minh |

**Ghi nhớ:** quản trị bên thứ ba không dừng ở việc **“nhà cung cấp nào đã ký hợp đồng?”**. Phải trả lời **“họ thực sự cần nhận gì, họ được phép nhận và làm gì, điều gì thực tế đã được truyền, ai nhận tiếp, dữ liệu được giữ đến khi nào, quyền của cá nhân được thực hiện thế nào và bằng chứng kiểm chứng ở đâu?”**. Trọng tâm là **mục đích rõ, dữ liệu tối thiểu, ranh giới kỹ thuật có thể chặn, vòng đời có thể đối soát và sai lệch được khắc phục**.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư trong hoạt động thu thập, sử dụng, chia sẻ và quản lý dữ liệu.
- [NIST Privacy Framework Resource Repository](https://www.nist.gov/privacy-framework/privacy-framework-resource-repository) — tài liệu hỗ trợ ánh xạ hoạt động và kiểm soát.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — rủi ro API như quyền trên đối tượng, kiểm soát dữ liệu và tích hợp.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — giới hạn dữ liệu nhạy cảm trong log và kiểm chứng.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền tài nguyên, least privilege và ngữ cảnh.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — kiểm soát việc nhận tệp, định dạng và rủi ro file.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — tham khảo các nguyên tắc, quyền, trách nhiệm và quan hệ controller–processor khi luật áp dụng.

> **Lưu ý áp dụng:** bài học là hướng dẫn quản trị và kỹ thuật về phạm vi dữ liệu nhà cung cấp được nhận, **không phải tư vấn pháp lý, DPA có hiệu lực hay xác nhận tích hợp thực tế đã tuân thủ**. Vai trò các bên, cơ sở/điều kiện xử lý, mức dữ liệu cần, nơi nhận, retention, quyền, chuyển dữ liệu và ngoại lệ phụ thuộc luật, hợp đồng, loại dữ liệu và hoạt động thực. Một YAML policy, một chứng nhận của vendor hay một test PASS trong sandbox **không chứng minh mọi payload, mọi subprocessor và mọi bản sao đang được kiểm soát đầy đủ**.
