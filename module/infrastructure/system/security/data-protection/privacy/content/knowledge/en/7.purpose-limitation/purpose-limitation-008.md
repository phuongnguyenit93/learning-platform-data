# Liên kết mục đích với quyền truy cập

> **Chương:** Giới hạn mục đích  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân bằng việc xác định mục đích, giảm thu thập, minh bạch, thực hiện quyền của chủ thể dữ liệu, kiểm soát chia sẻ/lưu giữ/xóa và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **được phép truy cập hệ thống** chưa đồng nghĩa với **được phép sử dụng dữ liệu cá nhân cho mọi mục đích**.
2. Xây dựng quan hệ giữa **mục đích xử lý, cơ sở xử lý, loại dữ liệu, chủ thể dữ liệu, hành động, vai trò, phạm vi, bên nhận và thời hạn**.
3. Chuyển các yêu cầu giới hạn mục đích thành **quy tắc truy cập có thể thực thi và kiểm tra**, kết hợp RBAC, ABAC và điều kiện gắn với mục đích khi cần.
4. Thiết kế kiểm soát cho API, giao diện, truy vấn phân tích, tác vụ nền, message queue, cache, export và bên thứ ba.
5. Phát hiện hành vi tái sử dụng dữ liệu ngoài mục đích, kể cả khi người thực hiện có quyền kỹ thuật hợp lệ.
6. Kiểm thử tình huống thay đổi lựa chọn, sửa/xóa dữ liệu, kết thúc mục đích và các ngoại lệ truy cập có căn cứ.

## 1. Một tài khoản có quyền xem dữ liệu, nhưng xem để làm gì?

Giả sử nền tảng học trực tuyến lưu **email, tiến độ bài học, lịch sử đăng nhập và kết quả kiểm tra** của người học. Có ba nhu cầu:

- Bộ phận **hỗ trợ** cần xác minh email để xử lý yêu cầu không nhận được thông báo.
- Bộ phận **nội dung** cần biết bài học nào có tỷ lệ hoàn thành thấp.
- Bộ phận **tiếp thị** muốn gửi thông tin về sản phẩm khác.

Nếu cả ba bộ phận có quyền đọc chung một bảng người học, rủi ro không chỉ là ai đó xâm nhập tài khoản. Người có quyền hợp lệ có thể sử dụng dữ liệu **khác với mục đích mà dữ liệu được thu thập và quản trị**.

Ví dụ, nhân viên hỗ trợ được xem email để giải quyết một yêu cầu đang mở không mặc nhiên có quyền tải toàn bộ địa chỉ email để tạo danh sách tiếp thị. Tương tự, nhân viên phân tích cần tỷ lệ hoàn thành theo bài không nhất thiết cần nhìn thấy từng email hoặc lịch sử đăng nhập chi tiết.

**Bài toán thiết kế:** làm sao để hệ thống không chỉ hỏi “ai đang truy cập?” mà còn thực thi “truy cập **dữ liệu nào, để thực hiện hoạt động nào, với mục đích đã được xác định và được phép nào, trong hoàn cảnh nào, đến khi nào**?”.

## 2. Hiểu đúng về giới hạn mục đích

**Giới hạn mục đích (purpose limitation)** là nguyên tắc xác định và quản trị việc sử dụng dữ liệu cá nhân theo những mục đích cụ thể, rõ ràng và hợp lệ; việc xử lý tiếp cho mục đích khác phải được đánh giá theo quy định và bối cảnh áp dụng.

Một mục đích là **lý do thực chất** để xử lý thông tin, gắn với chức năng hoặc hoạt động xác định. Ví dụ:

| Cách mô tả | Đánh giá | Cách diễn đạt rõ hơn |
| --- | --- | --- |
| “Nâng cao trải nghiệm” | Quá rộng để kiểm tra một hoạt động xử lý cụ thể | “Lưu tiến độ để người học tiếp tục từ bài trước” |
| “Phục vụ kinh doanh” | Có thể bao gồm vô số hoạt động không liên quan | “Gửi thông báo lịch học của khóa đã đăng ký” |
| “Phân tích dữ liệu” | Chưa nói phân tích gì và để làm gì | “Tính tỷ lệ hoàn thành theo bài để điều chỉnh nội dung khóa học” |
| “Đảm bảo an toàn” | Cần làm rõ hoạt động và loại thông tin | “Phân tích dấu hiệu đăng nhập bất thường để bảo vệ tài khoản” |

Mục đích cần đủ cụ thể để người dùng có thể hiểu và nhóm kỹ thuật có thể xác định **dữ liệu nào thật sự cần**.

### 2.1. Giới hạn mục đích khác với các khái niệm gần kề

| Khái niệm | Câu hỏi chủ đạo |
| --- | --- |
| **Giới hạn mục đích** | Tại sao đang xử lý dữ liệu, có được dùng cho mục đích này không? |
| **Giảm thu thập và xử lý dữ liệu (data minimization)** | Để đáp ứng mục đích đó, cần những trường và độ chi tiết nào? |
| **Cơ sở xử lý hợp lệ** | Điều kiện pháp lý nào cho phép hoạt động xử lý trong hoàn cảnh áp dụng? |
| **Kiểm soát truy cập** | Ai hoặc hệ thống nào được thực hiện hành động cụ thể trên dữ liệu nào, dưới điều kiện nào? |
| **Giới hạn thời gian lưu** | Dữ liệu còn cần thiết hoặc có căn cứ được giữ đến lúc nào? |
| **Minh bạch và quyền cá nhân** | Người có dữ liệu được thông báo gì và có thể thực hiện quyền nào? |

Các yêu cầu bổ sung cho nhau. Kiểm soát truy cập là **một phương tiện kỹ thuật** để thực thi giới hạn mục đích, nhưng không thể tự thay thế việc xác định mục đích và cơ sở xử lý.

### 2.2. Mục đích không đồng nghĩa với vai trò

**Vai trò** trả lời một người hoặc dịch vụ giữ chức năng gì, ví dụ nhân viên hỗ trợ, giảng viên, hệ thống gửi thông báo.

**Mục đích** trả lời dữ liệu được dùng để làm gì, ví dụ sửa lỗi thông báo, hỗ trợ học viên, bảo vệ tài khoản, đo hiệu quả nội dung.

Một vai trò có thể thực hiện nhiều mục đích, và một mục đích có thể cần nhiều vai trò phối hợp. Do đó, quy tắc “role = support có thể đọc tất cả hồ sơ” thường quá rộng.

Một chính sách tốt có thể yêu cầu đồng thời:

- Người truy cập có vai trò hoặc quyền chuyên môn phù hợp.
- Hoạt động nằm trong **luồng nghiệp vụ đã được phê duyệt cho mục đích cụ thể**.
- Chỉ truy cập đúng người học, nhóm hoặc yêu cầu liên quan.
- Chỉ đọc hoặc sửa các trường dữ liệu cần cho hành động.
- Điều kiện bổ sung được đáp ứng, như ticket hỗ trợ còn hiệu lực, giới hạn thời gian, lựa chọn người dùng hoặc quyền đồng ý khi chúng là điều kiện áp dụng.

## 3. Mô hình liên kết mục đích với quyền truy cập

Có thể hình dung một yêu cầu xử lý dữ liệu qua bộ câu hỏi:

**Ai → Dữ liệu của ai → Hành động gì → Để làm gì → Trong phạm vi nào → Dựa vào điều kiện nào → Lưu/chia sẻ tới đâu?**

| Thành phần | Ví dụ trong nền tảng học | Tác dụng quản trị |
| --- | --- | --- |
| **Chủ thể thực hiện (subject/actor)** | Nhân viên hỗ trợ, dịch vụ gợi ý bài học | Xác định danh tính, vai trò, tài khoản dịch vụ và trách nhiệm |
| **Chủ thể dữ liệu** | Người học có ticket hỗ trợ | Xác định ai có thể chịu ảnh hưởng |
| **Tài nguyên (resource)** | Hồ sơ tài khoản, tiến độ, nhật ký đăng nhập | Giới hạn tập dữ liệu có thể truy cập |
| **Hành động (action)** | Đọc email, sửa địa chỉ liên hệ, xuất thống kê | Phân biệt đọc, cập nhật, xuất, chuyển giao và xóa |
| **Mục đích (purpose)** | Xử lý yêu cầu không nhận email | Xác định lý do nghiệp vụ được phép |
| **Cơ sở/điều kiện xử lý** | Theo căn cứ được tổ chức xác định cho hoạt động | Không cho mặc định dùng dữ liệu khi điều kiện không còn |
| **Ngữ cảnh (context)** | Ticket đang mở, nhóm hỗ trợ được phân công | Thu hẹp quyền theo tác vụ, quan hệ và thời điểm |
| **Đích nhận dữ liệu** | Giao diện hỗ trợ hoặc dịch vụ gửi email | Xác định nơi dữ liệu được chia sẻ tiếp |
| **Vòng đời** | Chỉ giữ dữ liệu, log và chứng cứ cần trong thời hạn xác định | Hạn chế sử dụng ngoài mục đích theo thời gian |

### 3.1. Mô hình quyền truy cập nhiều chiều

Một công thức suy nghĩ hữu ích:

> **Cho phép** khi danh tính và quyền hợp lệ **và** hành động phù hợp với mục đích đã xác định **và** tài nguyên, phạm vi, trường dữ liệu, ngữ cảnh cùng các điều kiện liên quan đều được đáp ứng.

Nếu thiếu điều kiện, hệ thống cần **từ chối hoặc chuyển sang quy trình xem xét phù hợp** thay vì mặc định cấp toàn bộ dữ liệu.

Đây không phải công thức thay thế đánh giá pháp lý. Nó mô tả cách biến một chính sách đã được xác định thành quyết định kỹ thuật có thể thực thi.

### 3.2. Bảng ánh xạ mục đích × quyền truy cập

| Mục đích (ID minh họa) | Tài nguyên/trường cần dùng | Hành động | Chủ thể thực hiện | Điều kiện hoặc giới hạn |
| --- | --- | --- | --- | --- |
| **ACCOUNT_SERVICE** — vận hành tài khoản | ID tài khoản, email và thông tin xác thực cần thiết | Tạo, đọc, cập nhật trong phạm vi tài khoản | Người học, dịch vụ tài khoản | Đúng tài khoản; xác thực/ủy quyền; theo quy trình bảo vệ tài khoản |
| **COURSE_PROGRESS** — ghi tiến độ | ID bài học, trạng thái hoàn thành gắn tài khoản | Đọc/ghi tiến độ | Người học, dịch vụ tiến độ | Chỉ dữ liệu của tài khoản hoặc phạm vi nhiệm vụ được giao |
| **SUPPORT_REQUEST** — hỗ trợ yêu cầu cụ thể | Email, trạng thái gửi thông báo, thông tin liên quan ticket | Đọc/điều chỉnh được giới hạn | Nhân viên được phân công | Ticket có thật, còn liên quan; trường tối thiểu; nhật ký kiểm toán |
| **CONTENT_METRICS** — cải thiện bài học | Số lượt xem/hoàn thành tổng hợp theo bài | Đọc báo cáo | Đội nội dung | Không cần danh tính cá nhân; đánh giá rủi ro nhận diện lại ở nhóm nhỏ |
| **SECURITY_MONITORING** — phát hiện bất thường | Sự kiện đăng nhập cần thiết, tín hiệu vận hành | Phân tích trong phạm vi | Dịch vụ/nhân sự an ninh được phép | Mục đích an ninh rõ; giới hạn dữ liệu, quyền xem và thời hạn riêng |
| **OPTIONAL_MARKETING** — thông tin tiếp thị tùy chọn | Kênh liên hệ và trạng thái lựa chọn phù hợp | Gửi thông tin | Dịch vụ tiếp thị đã được phép | Cơ sở xử lý và lựa chọn hợp lệ còn hiệu lực; giới hạn bên nhận |

**Lưu ý quan trọng:** bảng là bài tập thiết kế, **không tự cấp cơ sở pháp lý** cho các mục đích. Tổ chức phải xác định điều kiện xử lý, minh bạch, quyền và ngoại lệ của từng hoạt động theo quy định áp dụng. Một hàng “OPTIONAL_MARKETING” trong bảng không có nghĩa có thể gửi tin cho tất cả người học.

## 4. Từ yêu cầu nghiệp vụ đến chính sách thực thi

Một cách tiếp cận khả thi là liên kết **mục đích đã được quản trị** với **luồng nghiệp vụ có thể xác minh**, rồi buộc mọi truy cập dữ liệu đi qua các điểm thực thi.

### 4.1. Định nghĩa danh mục mục đích có chủ sở hữu

Mỗi mục đích nên được mô tả bằng:

1. Tên và **mã mục đích ổn định** phục vụ quản trị.
2. Mô tả hoạt động thực tế và giá trị cho người dùng/tổ chức.
3. Nhóm dữ liệu cần thiết; phần nào bắt buộc hoặc tùy chọn.
4. Cơ sở xử lý và các điều kiện phụ thuộc theo quy định áp dụng.
5. Chủ thể dữ liệu và nhóm người nhận.
6. Những vai trò, dịch vụ, hành động được sử dụng.
7. Cơ chế minh bạch, lựa chọn và thực hiện quyền.
8. Thời hạn/tiêu chí lưu và cách kết thúc xử lý.
9. Chủ sở hữu nghiệp vụ, kỹ thuật và đầu mối rà soát.

Không nên tạo hàng trăm mục đích chỉ để khớp từng endpoint nhỏ. Một mục đích phải tương ứng với **nhu cầu xử lý có ý nghĩa**, trong khi quy tắc truy cập có thể chia nhỏ theo endpoint, trường dữ liệu và thao tác.

### 4.2. Áp dụng nguyên tắc quyền tối thiểu theo mục đích

Ví dụ, màn hình xử lý ticket không nhận email có thể chỉ hiển thị:

- Email tài khoản, tình trạng đã xác minh khi cần.
- Kết quả gửi thông báo gần đây gắn với vấn đề.
- Một số thông tin nghiệp vụ cần giải quyết lỗi.

Màn hình này không cần tự động hiển thị toàn bộ kết quả thi, lịch sử tìm kiếm, vị trí truy cập hoặc điểm dự đoán bỏ học.

Giới hạn phải thực hiện cả ở **API và tầng truy vấn**, vì chỉ ẩn cột trên giao diện không bảo vệ dữ liệu nếu API vẫn trả toàn bộ bản ghi.

### 4.3. Kiểm soát hành động cũng quan trọng như kiểm soát đọc

Không phải quyền nào cũng có cùng mức tác động:

| Hành động | Ví dụ | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| **Đọc một bản ghi** | Xem email để trả lời ticket | Đúng ticket, đúng phạm vi, ẩn trường không cần |
| **Tìm kiếm hàng loạt** | Tìm nhiều học viên bằng điều kiện lọc | Hạn chế phạm vi và mục đích; tránh truy vấn quét tùy ý |
| **Xuất dữ liệu** | Tải CSV toàn bộ học viên | Quyền riêng cho xuất, ghi nhận mục đích, lọc cột, kiểm soát đích |
| **Sửa** | Cập nhật email theo yêu cầu | Xác minh, quyền sửa đúng trường, đồng bộ hệ thống |
| **Chia sẻ** | Gửi email cho đối tác thông báo | Giới hạn trường, mục đích, trách nhiệm bên nhận |
| **Suy luận** | Tính điểm khả năng nghỉ học | Đánh giá mục đích, chất lượng dữ liệu, hệ quả đối với cá nhân |
| **Xóa/hạn chế** | Xử lý yêu cầu xóa | Xác minh quyền, điều kiện, ngoại lệ và cập nhật hệ thống liên quan |

Một người có quyền **đọc** không mặc nhiên có quyền **xuất, sao chép, kết hợp với nguồn khác hoặc chia sẻ**.

## 5. Kết hợp RBAC, ABAC và kiểm soát theo mục đích

### 5.1. Role-Based Access Control (RBAC)

RBAC quyết định quyền dựa trên vai trò: SUPPORT_AGENT, CONTENT_ANALYST, ACCOUNT_SERVICE. Đây là nền tảng tốt để phân chia công việc.

**Giới hạn:** nếu vai trò SUPPORT_AGENT có quyền đọc toàn bộ bảng người dùng, vai trò đó không thể phân biệt việc xem một hồ sơ để giải quyết ticket với việc đọc hàng loạt hồ sơ không liên quan.

### 5.2. Attribute-Based Access Control (ABAC)

ABAC sử dụng thuộc tính của người truy cập, tài nguyên, hành động và ngữ cảnh. Ví dụ:

- Người truy cập thuộc nhóm hỗ trợ được phân công.
- Ticket đang mở và liên quan đến đúng tài khoản.
- Tài nguyên chứa các trường cần cho loại sự cố.
- Hành động là xem trạng thái gửi thông báo, không phải xuất toàn bộ lịch sử.
- Thời hạn cấp quyền tạm thời chưa hết.

ABAC giúp ràng buộc phạm vi và tình huống, nhưng các thuộc tính phải đến từ **nguồn đáng tin cậy**.

### 5.3. Purpose-Based Access Control (PBAC) và ràng buộc mục đích

Trong cách tiếp cận kiểm soát theo mục đích, chính sách xét thêm **mục đích đã được chấp nhận** cho hoạt động xử lý.

Một triển khai có thể dùng:

- Danh mục mục đích và ma trận mục đích–dữ liệu–hành động.
- Liên kết tuyến API/workflow với mục đích trong cấu hình do máy chủ quản lý.
- Chính sách từ chối hành động không thuộc mục đích.
- Trạng thái lựa chọn, rút lại sự đồng ý hoặc các điều kiện xử lý cần thiết khi phù hợp.
- Giới hạn số trường trả về và bên nhận dữ liệu.
- Nhật ký kiểm toán có thông tin về kết quả ra quyết định nhưng tránh sao chép dữ liệu cá nhân không cần.

PBAC không có một cách triển khai duy nhất áp dụng cho mọi hệ thống. Phương pháp thực tế thường **kết hợp RBAC + điều kiện theo ngữ cảnh + mục đích**, thay vì chỉ thay RBAC bằng một nhãn mới.

### 5.4. Không tin mục đích do client tự khai

Một thiết kế dễ bị lạm dụng là cho người dùng hoặc client gửi tùy ý:

~~~~http
GET /api/learners/export
X-Purpose: support
~~~~

Nếu máy chủ chỉ kiểm tra giá trị “support” trong header do client điều khiển, người có quyền đăng nhập có thể tự gắn nhãn mục đích để vượt giới hạn. **Mục đích phải gắn với workflow và chính sách đáng tin cậy**, ví dụ route được cấu hình, quyền trên ticket cụ thể, dịch vụ gọi được nhận diện, điều kiện phê duyệt và phạm vi dữ liệu.

Một request nói “tôi cần dữ liệu để hỗ trợ” không phải bằng chứng rằng có yêu cầu hỗ trợ phù hợp.

## 6. Kiến trúc thực thi chính sách

Có thể tách thành ba trách nhiệm:

- **Policy Administration:** nơi quản trị định nghĩa mục đích, dữ liệu, vai trò, điều kiện và phiên bản chính sách.
- **Policy Decision Point (PDP):** nơi đánh giá một yêu cầu có đáp ứng chính sách đang hiệu lực hay không.
- **Policy Enforcement Point (PEP):** nơi chặn hoặc cho phép hành động, đồng thời áp dụng giới hạn bản ghi/trường trước khi trả dữ liệu hoặc gửi đi.

~~~~mermaid
flowchart TD
    A[Nhân viên hỗ trợ] --> B[Ứng dụng / API: PEP]
    B --> C[Kiểm tra danh tính và phiên]
    C --> D[PDP: vai trò + mục đích + ngữ cảnh]
    P[Danh mục mục đích và chính sách] --> D
    T[Ticket / phạm vi phụ trách] --> D
    L[Trạng thái lựa chọn hoặc điều kiện áp dụng] --> D
    D -->|Từ chối| X[Không trả dữ liệu]
    D -->|Cho phép có giới hạn| E[Truy vấn theo bản ghi và trường]
    E --> F[(Nguồn dữ liệu)]
    F --> G[Phản hồi tối thiểu]
    G --> A
    D -. Ghi nhận quyết định tối thiểu .-> H[(Audit log)]
~~~~

Trong thực tế, chính sách có thể được thực thi tại API, service, database, data warehouse và gateway. Điểm quan trọng là **không có đường truy cập thứ hai** cho phép bỏ qua các kiểm soát, chẳng hạn qua database admin, truy vấn BI, công cụ export hoặc job nền.

### 6.1. Ví dụ cấu hình chính sách minh họa

~~~~json
{
  "policy_id": "support-notification-lookup-v1",
  "purpose_id": "SUPPORT_REQUEST",
  "allowed_roles": ["SUPPORT_AGENT"],
  "resource": "learner.notification_delivery",
  "actions": ["read"],
  "allowed_fields": [
    "learner_ref",
    "contact_email",
    "delivery_status",
    "last_attempt_at"
  ],
  "conditions": {
    "requires_assigned_active_ticket": true,
    "ticket_account_must_match_resource": true,
    "bulk_export": false
  },
  "default": "deny"
}
~~~~

Đây là **mô hình minh họa**, không phải cấu hình chạy trực tiếp trong một sản phẩm cụ thể và không phải chứng nhận rằng mục đích đã có cơ sở pháp lý. Việc kiểm tra người dùng/ticket/tài nguyên phải thực hiện bằng dữ liệu máy chủ tin cậy. Không chấp nhận client tự đặt giá trị như **assigned_active_ticket = true** để được cấp quyền.

### 6.2. Pseudocode kiểm tra quyền theo mục đích

~~~~python
def read_notification_status(actor, ticket_id, learner_ref):
    # Các hàm chỉ mang ý nghĩa minh họa.
    assert_authenticated(actor)

    ticket = ticket_repository.get(ticket_id)
    if ticket is None:
        raise AccessDenied()

    # Lấy ngữ cảnh từ hệ thống đáng tin cậy,
    # không nhận "purpose" hay "assigned" tùy ý từ client.
    context = {
        "actor_role": actor.role,
        "actor_id": actor.id,
        "purpose": "SUPPORT_REQUEST",
        "ticket_is_active": ticket.is_active,
        "ticket_assignee": ticket.assignee_id,
        "ticket_learner": ticket.learner_ref,
        "resource_learner": learner_ref,
        "action": "read",
        "resource": "learner.notification_delivery",
    }

    decision = policy_engine.evaluate(context)
    if not decision.allowed:
        audit_access(actor, "SUPPORT_REQUEST", "denied", ticket_id)
        raise AccessDenied()

    # Query chỉ lấy các trường đã được chính sách cho phép.
    result = notification_store.get_fields(
        learner_ref,
        fields=decision.allowed_fields,
    )
    audit_access(actor, "SUPPORT_REQUEST", "allowed", ticket_id)
    return result
~~~~

**Không dùng pseudocode này như mã sản xuất:** thiếu phần xử lý bảo mật, ngoại lệ, trạng thái quyền và chiến lược kiểm toán theo hệ thống thực. Ý nghĩa của ví dụ là liên kết kiểm soát tại **điểm truy cập dữ liệu**, dựa vào ticket và chính sách do máy chủ xác minh.

## 7. Xử lý lại dữ liệu cho mục đích mới

Một mục đích mới có thể xuất hiện hợp lý trong quá trình phát triển sản phẩm. Ví dụ dữ liệu tiến độ ban đầu dùng để **ghi nhớ bài đang học**, sau đó doanh nghiệp muốn dùng để **dự đoán nguy cơ bỏ học** và **gửi quảng cáo sản phẩm bổ sung**.

Đây là các hoạt động khác nhau về dữ liệu đầu vào, người nhận, hệ quả và kỳ vọng. Không nên coi “dữ liệu đã có trong hệ thống” là lý do đủ để tiếp tục xử lý.

### 7.1. Đánh giá trước khi mở rộng

Các câu hỏi cần trả lời:

1. Mục đích mới là gì, có đủ cụ thể và hợp lệ không?
2. Việc xử lý tiếp có được phép theo quy định và cơ sở xử lý áp dụng không? Có cần thông báo mới hoặc lựa chọn phù hợp không?
3. Mục đích mới liên quan thế nào đến mục đích ban đầu và kỳ vọng hợp lý của người có dữ liệu?
4. Sử dụng loại dữ liệu nào, độ nhạy cảm ra sao, có thể giảm chi tiết hoặc tổng hợp không?
5. Có thay đổi người nhận, nhà cung cấp, quốc gia/vùng xử lý hoặc mô hình suy luận không?
6. Kết quả mới có ảnh hưởng đến quyền, cơ hội, an toàn hay khả năng tự chủ của cá nhân không?
7. Cần điều chỉnh chính sách truy cập, thời hạn lưu, quyền thực hiện và hồ sơ đánh giá tác động ở đâu?

Không thể kết luận rằng mọi mục đích mới đều bắt buộc xin sự đồng ý, hoặc rằng chỉ cần cập nhật điều khoản là đủ. **Cơ sở, điều kiện xử lý tiếp và nghĩa vụ cụ thể phụ thuộc pháp luật và hoàn cảnh áp dụng.**

### 7.2. Quy trình thay đổi mục đích

~~~~mermaid
flowchart TD
    A[Đề xuất mục đích mới] --> B[Mô tả dữ liệu, tác động, người nhận]
    B --> C[Đánh giá cơ sở và điều kiện xử lý]
    C --> D{Phù hợp và được phép?}
    D -->|Không| X[Không cấp luồng truy cập mới]
    D -->|Có, kèm điều kiện| E[Thông báo / lựa chọn / PIA nếu cần]
    E --> F[Cập nhật danh mục mục đích và chính sách]
    F --> G[Giảm dữ liệu và cấu hình quyền]
    G --> H[Kiểm thử trước phát hành]
    H --> I[Giám sát sử dụng và rà soát]
~~~~

Một quyết định phê duyệt cần gắn với bằng chứng cụ thể và người chịu trách nhiệm, không chỉ thêm một giá trị **purpose_id** vào mã nguồn.

## 8. Quyền truy cập theo mục đích trên từng lớp hệ thống

Quyền riêng tư không dừng ở màn hình web hoặc endpoint chính. Dữ liệu thường được sao chép sang nhiều thành phần, mỗi thành phần có rủi ro về **mục đích sử dụng tiếp**.

### 8.1. Giao diện và API

- Thiết kế màn hình theo nhiệm vụ: nhân viên hỗ trợ chỉ thấy dữ liệu liên quan yêu cầu.
- API phải kiểm soát **bản ghi, trường, hành động và phạm vi**, kể cả khi client gửi tham số tìm kiếm tùy ý.
- Kiểm tra quyền theo từng request với dữ liệu ngữ cảnh đáng tin cậy, không dựa vào việc menu hoặc nút đã bị ẩn.
- Tách endpoint, quyền và phê duyệt đối với xuất dữ liệu hàng loạt.
- Không để lỗi API, URL hoặc thông báo debug tiết lộ những trường dữ liệu bị từ chối.

### 8.2. Database và kho phân tích

- Chỉ cấp tài khoản dịch vụ những quyền cần thiết, tránh một tài khoản truy vấn được mọi bảng trong mọi tình huống.
- Dùng view, phân quyền cột, lọc hàng hoặc tầng truy vấn có kiểm soát khi phù hợp với công nghệ.
- Phân tách tập dữ liệu hoạt động theo mục đích; đội nội dung có thể nhận số liệu tổng hợp thay vì email từng người.
- Kiểm tra các báo cáo và tính năng drill-down có thể làm tái nhận diện cá nhân khi nhóm dữ liệu rất nhỏ.
- Quản lý notebook, BI, query console, bản export và lịch sử truy vấn như các đường truy cập thực tế.

**Ví dụ SQL minh họa về giảm dữ liệu cho nhóm nội dung:**

~~~~sql
SELECT
    lesson_id,
    COUNT(*) AS completed_events
FROM lesson_completion_events
WHERE event_day >= DATE '2026-11-01'
GROUP BY lesson_id;
~~~~

Truy vấn không chọn email hoặc ID cá nhân ở đầu ra, nhưng điều đó **không tự làm tập dữ liệu nguồn ẩn danh**. Cần kiểm soát quyền xem bảng gốc, các bộ lọc, mức tổng hợp và nguy cơ nhận diện lại; dữ liệu đầu vào vẫn cần được quản trị theo mục đích và cơ sở xử lý.

### 8.3. Message queue, event stream và tác vụ nền

Khi producer phát toàn bộ hồ sơ người dùng vào một sự kiện, mọi consumer có quyền đọc đều có thể nhận các trường không cần cho mục đích của mình.

Thiết kế tốt nên:

- Định nghĩa schema thông điệp theo nhu cầu của consumer và mục đích xử lý.
- Giảm dữ liệu trước khi phát; không đợi consumer tự bỏ những trường không liên quan.
- Giới hạn quyền subscribe, replay, export và xem payload ở broker.
- Gắn chính sách quyền của tài khoản dịch vụ với **hoạt động cụ thể**, kể cả scheduler/batch job không có người tương tác trực tiếp.
- Kiểm tra retry, dead-letter queue, log và công cụ quan sát để tránh bản sao dữ liệu bị sử dụng ngoài mục đích.
- Đánh giá lại khi thêm subscriber, thay đổi event schema hoặc cho phép sử dụng sự kiện trong mô hình mới.

Ví dụ: consumer gửi nhắc lịch có thể chỉ cần **mã tài khoản, kênh nhận và thông tin lịch cần thiết**, không cần điểm thi hay lịch sử tìm kiếm.

### 8.4. Cache và lớp trung gian

Cache có thể trả kết quả cũ khi người dùng đổi quyền chia sẻ, rút lại lựa chọn hoặc khi người quản trị hết quyền truy cập.

Cần đặt câu hỏi:

1. Cache key có tách người dùng, tenant, phạm vi quyền và ngữ cảnh khi dữ liệu không được dùng chung không?
2. Cache value có chứa trường cá nhân vượt mục đích của người đọc không?
3. Khi mục đích hoặc quyền thay đổi, cache có được invalidation phù hợp không?
4. TTL có tương xứng với độ nhạy cảm và nhu cầu làm mới dữ liệu không?
5. Có replica, snapshot, cache trình duyệt/CDN hoặc công cụ debug giữ bản sao không?

**TTL không thay thế kiểm soát mục đích và quyền.** Đợi cache hết hạn không luôn đáp ứng yêu cầu ngừng sử dụng hoặc xóa khi có điều kiện áp dụng.

### 8.5. Bên thứ ba và dữ liệu xuất

Khi chia sẻ với đơn vị gửi email, công cụ analytics hoặc đối tác xử lý:

- Ghi rõ họ nhận trường nào và để thực hiện mục đích nào.
- Hạn chế sử dụng tiếp, chia sẻ tiếp hoặc kết hợp với nguồn dữ liệu khác trong phạm vi phải quản trị.
- Đánh giá nhà thầu phụ, nơi xử lý, kiểm soát bảo mật và thời gian lưu theo yêu cầu áp dụng.
- Xác định trách nhiệm thực hiện yêu cầu quyền và xử lý sự cố.
- Thiết kế việc dừng cung cấp dữ liệu, hoàn trả/xóa theo phạm vi và nghĩa vụ tương ứng khi kết thúc hợp tác.

Một nhân viên xuất CSV sang công cụ ngoài có thể tạo **đường xử lý mới** mà ma trận quyền nội bộ chưa tính đến. Vì vậy quyền xuất và đích nhận dữ liệu cần được giám sát tương xứng.

## 9. Khi quyền và điều kiện thay đổi trong vòng đời dữ liệu

Quyền truy cập không bất biến. Người dùng thay đổi lựa chọn, nhân viên đổi nhiệm vụ, dịch vụ ngừng hoạt động, mục đích kết thúc, hợp đồng với nhà cung cấp thay đổi hoặc dữ liệu cần được xóa/hạn chế.

### 9.1. Rút lại sự đồng ý khi xử lý dựa vào sự đồng ý

Giả sử hoạt động gửi tiếp thị tùy chọn dựa vào sự đồng ý hợp lệ. Khi người dùng rút lại:

1. Ghi nhận trạng thái lựa chọn mới và thời điểm hiệu lực theo quy trình.
2. Chặn các tác vụ gửi tiếp thị tiếp theo thuộc phạm vi rút lại.
3. Đồng bộ điều kiện đến dịch vụ gửi thông báo và các nhà cung cấp liên quan.
4. Kiểm tra message đang chờ, retry, scheduler và cache để không sử dụng điều kiện cũ.
5. Xử lý các bản sao dữ liệu và hồ sơ cần lưu theo điều kiện/ngoại lệ áp dụng.
6. Cung cấp phản hồi phù hợp cho người dùng.

**Không được suy ra** rằng rút lại sự đồng ý cho tiếp thị làm mất mọi cơ sở để xử lý email phục vụ tài khoản. Cần quản trị từng mục đích và cơ sở xử lý riêng biệt.

### 9.2. Thay đổi nhiệm vụ hoặc chấm dứt quan hệ công việc

Khi một nhân viên chuyển khỏi bộ phận hỗ trợ, quyền xem ticket cần được cập nhật kịp thời. Nếu quyền truy cập được cache hoặc gắn vào session dài hạn, hệ thống phải có cách thu hồi hiệu quả.

Quyền đã cấp trước đó không phải lý do để tiếp tục truy cập sau khi nhiệm vụ không còn. Tài khoản dịch vụ và quyền tích hợp cũng cần được rà soát khi một tính năng hoặc mục đích bị ngừng.

### 9.3. Quyền của chủ thể dữ liệu

Tùy quy định áp dụng, người có dữ liệu có thể yêu cầu được biết, truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối hoạt động xử lý, rút lại sự đồng ý và thực hiện các quyền khác.

Khi thiết kế, cần liên kết yêu cầu với:

- **Mục đích liên quan:** người dùng muốn ngừng hoạt động nào?
- **Dữ liệu liên quan:** gồm bản chính, bản sao, event, cache và dữ liệu suy luận.
- **Điều kiện và ngoại lệ:** có dữ liệu phải tiếp tục giữ theo nghĩa vụ có căn cứ không?
- **Điểm thực thi:** chính sách quyền, luồng thu thập, job nền và bên thứ ba cần thay đổi gì?
- **Bằng chứng:** có thể chứng minh yêu cầu được đánh giá và thực hiện theo phạm vi phù hợp không?

Không nên hứa mọi yêu cầu xóa đều được thực hiện tuyệt đối ngay lập tức, hoặc coi giữ một bản ghi vì nghĩa vụ có căn cứ là quyền tự do sử dụng nó cho các mục đích khác.

## 10. Kiểm toán mục đích: ghi bằng chứng vừa đủ

Một hệ thống có thể cần biết **ai truy cập tài nguyên, bằng hành động nào, qua workflow nào và quyết định cho phép/từ chối ra sao** để phát hiện lạm dụng hoặc trả lời khiếu nại. Tuy nhiên, audit log cũng có thể là dữ liệu cá nhân.

Ví dụ cấu trúc sự kiện kiểm toán tối thiểu:

~~~~json
{
  "event_type": "access_decision",
  "actor_ref": "staff-27",
  "resource_type": "notification_delivery",
  "resource_ref": "learner-ref-42",
  "action": "read",
  "purpose_id": "SUPPORT_REQUEST",
  "workflow_ref": "ticket-314",
  "policy_version": "v3",
  "decision": "allow",
  "occurred_at": "2026-11-30T09:00:00+07:00"
}
~~~~

Đây là mẫu thiết kế, không phải tuyên bố rằng dữ liệu kiểm toán đã ẩn danh: các mã tham chiếu có thể liên kết đến cá nhân. Hạn chế ghi email, nội dung ticket hoặc nguyên bản hồ sơ vào log nếu không cần; xác định ai có thể đọc, vì sao cần giữ, thời gian lưu và cách phát hiện truy cập bất thường.

Các kiểm tra hữu ích:

- Một vai trò truy cập hồ sơ ngoài ticket được phân công.
- Khối lượng đọc tăng đột biến hoặc có lượt xuất dữ liệu không phù hợp.
- Một tài khoản dịch vụ dùng API vượt mục đích đã đăng ký.
- Một nhóm phân tích đọc bảng định danh thay vì tập tổng hợp được cấp.
- Quyết định sử dụng dữ liệu tiếp tục sau khi người dùng đã thay đổi lựa chọn.

Không nên lấy lý do “cần audit” để mặc định ghi mọi payload nhạy cảm vô thời hạn.

## 11. Ngoại lệ cần kiểm soát: hỗ trợ khẩn cấp và truy cập đặc biệt

Có tình huống vận hành đòi hỏi quyền vượt phạm vi thông thường, ví dụ khôi phục hệ thống, điều tra sự cố hoặc xử lý một yêu cầu quan trọng. Nhưng **nút “truy cập khẩn cấp” không được trở thành con đường mặc định để bỏ qua giới hạn mục đích**.

Một quy trình truy cập đặc biệt nên cân nhắc:

1. Xác định lý do và phạm vi tình huống được phép.
2. Xác minh danh tính, trách nhiệm và người phê duyệt phù hợp.
3. Cấp quyền có thời hạn, tối thiểu theo nhiệm vụ.
4. Ghi nhận quyết định và truy cập ở mức cần thiết.
5. Kiểm tra sau sử dụng và thu hồi quyền ngay khi hết tình huống.
6. Đánh giá tác động và nghĩa vụ pháp lý nếu hoạt động liên quan dữ liệu nhạy cảm hoặc người dễ bị tổn thương.

Không thể coi mọi trường hợp khẩn cấp là cơ sở xử lý giống nhau; căn cứ pháp lý và ngoại lệ phải được xác định theo hoàn cảnh cụ thể.

## 12. Case study xuyên suốt: thiết kế quyền cho nền tảng học trực tuyến

### 12.1. Bối cảnh

Một tổ chức vận hành hệ thống có các bảng:

| Bảng/tập dữ liệu | Nội dung chính |
| --- | --- |
| **learner_accounts** | ID, email, tên hiển thị, lựa chọn liên hệ |
| **learning_progress** | ID học viên, bài đã xem, bài hoàn thành, thời gian hoạt động |
| **delivery_events** | Trạng thái gửi email, mã lỗi, thời điểm |
| **assessment_results** | Kết quả kiểm tra và phản hồi |
| **event_stream** | Các sự kiện hoạt động dùng để đồng bộ dịch vụ |

Có bốn nhóm: hỗ trợ khách hàng, giảng viên, đội nội dung và đội tiếp thị. Ban đầu, tài khoản backend dùng chung được cấp quyền **SELECT trên mọi bảng** để phát triển nhanh.

**Rủi ro:** mọi nhóm có khả năng đọc nhiều dữ liệu vượt mục đích. Đội nội dung có thể nhìn email, hỗ trợ có thể xem toàn bộ điểm kiểm tra, và tiếp thị có thể kết hợp lịch học chi tiết với dữ liệu liên hệ.

### 12.2. Thiết kế lại theo mục đích

**Bước 1 — Xác định nhu cầu riêng:**

- Hỗ trợ: giải quyết các yêu cầu cụ thể của người học.
- Giảng viên: hướng dẫn trong lớp được giao, theo chính sách học vụ áp dụng.
- Đội nội dung: phân tích hiệu quả bài học bằng số liệu ở mức cần thiết.
- Đội tiếp thị: chỉ xử lý thông tin cho hoạt động tiếp thị có cơ sở và điều kiện phù hợp.

**Bước 2 — Lập ma trận quyền:**

| Actor / workflow | Tài nguyên được dùng | Được làm gì? | Điều kiện giới hạn |
| --- | --- | --- | --- |
| Support / ticket email | Trạng thái gửi, email liên quan | Xem và hỗ trợ xử lý lỗi | Ticket hợp lệ, phân công, phạm vi người học |
| Teacher / class guidance | Tiến độ của lớp phụ trách | Xem thông tin cần cho giảng dạy | Chỉ lớp được giao; hạn chế tải danh sách không cần |
| Content analyst / lesson metrics | Báo cáo theo bài | Xem tỷ lệ hoàn thành tổng hợp | Không mở mặc định dữ liệu định danh; kiểm soát lọc nhóm nhỏ |
| Marketing / optional outreach | Kênh liên hệ đủ điều kiện | Gửi thông tin trong mục đích cho phép | Cơ sở xử lý, lựa chọn hiện hành và danh sách loại trừ |
| Security / incident review | Log phục vụ sự cố | Phân tích trong phạm vi an ninh | Quyền giới hạn, lý do truy cập và thời hạn kiểm toán |

**Bước 3 — Thực thi trong hệ thống:**

- Dịch vụ hỗ trợ bắt buộc có ticket và người được phân công mới được xem đúng bản ghi.
- Dịch vụ báo cáo tạo bảng/view đã giảm trường và hạn chế truy cập nguồn định danh.
- Dịch vụ tiếp thị nhận tập người đủ điều kiện theo mục đích, cập nhật trạng thái trước khi gửi, tránh tiếp tục gửi sau thay đổi lựa chọn.
- Dịch vụ giảng viên truy vấn theo lớp được giao; cần xác thực phân công tại máy chủ.
- Các job, consumer và export dùng tài khoản dịch vụ, chính sách và luồng phê duyệt tương ứng.

### 12.3. Tình huống cần kiểm tra

**Tình huống A — Hỗ trợ xem ngoài ticket:** nhân viên hỗ trợ truy cập email một học viên không có ticket được phân công. Kết quả mong đợi: **từ chối**, dù tài khoản có vai trò hỗ trợ.

**Tình huống B — Đội nội dung muốn CSV có email:** quyền xem báo cáo theo bài không cho phép xuất danh sách học viên. Kết quả: **từ chối hoặc yêu cầu quy trình đánh giá mục đích và quyền mới**.

**Tình huống C — Người dùng đổi lựa chọn tiếp thị:** message đã nằm trong queue nhưng chưa gửi. Kết quả: consumer kiểm tra trạng thái còn hiệu lực hoặc cơ chế đáng tin cậy tương đương trước khi gửi; không dựa mù quáng vào dữ liệu lựa chọn cũ.

**Tình huống D — Giảng viên chuyển lớp:** quyền truy cập dữ liệu lớp cũ bị thu hồi; cache kết quả hoặc session phải phản ánh thay đổi.

**Tình huống E — Người dùng yêu cầu xóa hợp lệ:** hệ thống xác định phạm vi, ngoại lệ, dữ liệu trong database, queue, cache, báo cáo và bên nhận; chính sách quyền ngăn sử dụng tiếp ngoài các trường hợp được phép.

### 12.4. Tiêu chí nghiệm thu

1. Mọi endpoint, job và luồng export liên quan dữ liệu cá nhân có mục đích và chủ sở hữu được ghi nhận.
2. Ma trận mục đích–dữ liệu–hành động được phản ánh trong chính sách chạy thật, không chỉ trong tài liệu.
3. Nhóm hỗ trợ không thể xem hồ sơ không thuộc ticket hợp lệ; giảng viên không thể xem lớp không phụ trách.
4. Báo cáo nội dung không trả trường định danh nếu không có nhu cầu được phép.
5. Không thể vượt quyền bằng cách tự sửa header **X-Purpose** hoặc gửi ID người học khác.
6. Thay đổi lựa chọn, thu hồi quyền và kết thúc mục đích được áp dụng cho job, cache và bên nhận liên quan.
7. Log kiểm toán cung cấp bằng chứng cần thiết mà không sao chép tùy tiện nội dung dữ liệu.
8. Các trường hợp bị từ chối và truy cập đặc biệt có quy trình kiểm tra phù hợp.

## 13. Kiểm thử chính sách: từ yêu cầu đến bằng chứng

Các bài kiểm tra chỉ xác nhận “vai trò SUPPORT có thể gọi API” là chưa đủ. Phải thử **cùng người dùng nhưng khác mục đích, khác tài nguyên, khác trạng thái và khác hành động**.

### 13.1. Bảng tình huống kiểm thử

| Đầu vào / hành động | Kết quả mong đợi | Mục đích kiểm chứng |
| --- | --- | --- |
| Support đọc trạng thái gửi cho ticket được phân công | Cho phép đúng các trường cần | Luồng hỗ trợ hợp lệ |
| Support đọc học viên khác bằng cách đổi ID | Từ chối | Kiểm soát bản ghi, tránh IDOR |
| Support gửi header purpose = CONTENT_METRICS để xuất dữ liệu | Từ chối | Không tin mục đích client tự khai |
| Content analyst dùng API nguồn để tải email | Từ chối | Giảm dữ liệu và tách đường truy cập |
| Teacher truy cập lớp sau khi hết phân công | Từ chối | Thu hồi quyền và ngữ cảnh |
| Marketing gửi sau khi lựa chọn bị rút lại, khi điều kiện đó áp dụng | Không gửi trong phạm vi rút lại | Trạng thái mục đích theo thời gian |
| Consumer replay sự kiện cũ sau yêu cầu xóa đã xử lý | Không tái tạo xử lý ngoài phạm vi còn được phép | Vòng đời và quyền |
| Cache trả dữ liệu người dùng A cho B | Không được xảy ra | Cách ly dữ liệu theo ngữ cảnh |
| Xuất bảng tổng hợp và áp bộ lọc nhóm một người | Được hạn chế/đánh giá theo chính sách | Rủi ro tái nhận diện |
| Quyền khẩn cấp vừa hết hạn vẫn gọi được API | Từ chối | Giới hạn thời gian và thu hồi |

### 13.2. Những câu hỏi cần kiểm tra ngoài kết quả HTTP

- Truy vấn database có thực sự lọc hàng và cột hay chỉ loại bớt dữ liệu ở giao diện?
- Một service account hoặc token nội bộ có bỏ qua PDP/PEP không?
- Event trong queue có được gửi cho consumer không có mục đích tương ứng không?
- Cache hoặc kết quả precomputed có dùng lại quyền của người truy cập trước không?
- Job đang chờ, dữ liệu export, backup hoặc DLQ có khiến việc sử dụng tiếp tục sau khi mục đích kết thúc không?
- Log có ghi kết quả quyết định và chính sách được áp dụng, đồng thời tránh lưu tràn lan PII không?
- Đơn vị xử lý ngoài có nhận tín hiệu ngừng sử dụng/xóa dữ liệu phù hợp không?

Kiểm tra bằng dữ liệu thử hoặc dữ liệu được phép trong môi trường phù hợp, tránh vô tình tạo thêm bản sao thông tin cá nhân thật trong ticket, log hay báo cáo test.

## 14. Đánh giá tác động quyền riêng tư khi cấp mục đích hoặc quyền mới

Khi thêm luồng truy cập, đặc biệt đối với dữ liệu nhạy cảm, dữ liệu quy mô lớn, suy luận về cá nhân hoặc nhiều bên nhận, nên đánh giá tác động quyền riêng tư (PIA/DPIA khi thích hợp).

| Khía cạnh | Câu hỏi |
| --- | --- |
| **Mục đích** | Lý do cụ thể, có được phép không? Có phải tái sử dụng dữ liệu cũ? |
| **Dữ liệu** | Nhóm trường nào, độ nhạy cảm và khả năng liên kết danh tính ra sao? |
| **Chủ thể dữ liệu** | Ai chịu ảnh hưởng? Có nhóm khó từ chối hoặc dễ chịu tác động không? |
| **Người truy cập/bên nhận** | Ai có quyền đọc, sửa, suy luận, xuất, chia sẻ? Có nhà thầu phụ không? |
| **Ngữ cảnh** | Người dùng có hiểu, kỳ vọng hay có lựa chọn/quyền phù hợp không? |
| **Hậu quả** | Tác động nếu dữ liệu sai, mục đích bị lạm dụng hoặc kết quả suy luận bất lợi? |
| **Bảo vệ** | Giảm dữ liệu, lọc trường/hàng, phê duyệt, kiểm toán, lưu giữ/xóa, hỗ trợ quyền |
| **Rủi ro còn lại** | Sau biện pháp nào vẫn có thể xảy ra, ai giám sát và khi nào rà soát lại? |

Một bộ quyền mới được cấp trong hệ thống IAM không tự chứng minh hoạt động xử lý đã phù hợp. Đánh giá phải xem **tác động đối với con người và mục đích thực tế**.

## 15. Những hiểu lầm thường gặp

**“Nhân viên đã đăng nhập và có role thì có thể truy cập dữ liệu cho bất kỳ công việc nào.”**  
Vai trò chỉ là một điều kiện. Hoạt động còn phải thuộc mục đích được phép và phạm vi công việc, tài nguyên và hành động cần thiết.

**“Nếu đã mã hóa dữ liệu, ai có quyền giải mã đều được phép sử dụng.”**  
Mã hóa bảo vệ tính bí mật; nó không xác định mục đích nào hợp lệ hay người được quyền dùng dữ liệu để làm gì.

**“Cứ thêm header purpose là đã có kiểm soát theo mục đích.”**  
Nếu client tự chọn mục đích và máy chủ không kiểm tra workflow, quyền và ngữ cảnh đáng tin cậy, nhãn đó có thể bị giả mạo hoặc lạm dụng.

**“Ẩn cột trên giao diện là đã giới hạn truy cập.”**  
API, database, export hoặc job nền vẫn có thể trả dữ liệu ẩn. Quyền phải được thực thi tại điểm dữ liệu được đọc và sử dụng.

**“Đã có đồng ý thì dùng dữ liệu cho mọi mục đích khác cũng được.”**  
Khi xử lý dựa vào sự đồng ý, nó phải phù hợp điều kiện và mục đích liên quan. Các hoạt động xử lý khác có thể cần đánh giá riêng.

**“Nhóm nội dung chỉ xem dashboard nên không có rủi ro.”**  
Lọc quá chi tiết có thể làm nhận diện một người; cũng cần xem tập dữ liệu thô và ai có thể truy cập.

**“Khi thu hồi quyền, token hiện tại và dữ liệu cache tự an toàn.”**  
Quyền có thể còn được sử dụng qua session, cache và job. Cần cơ chế cập nhật và kiểm chứng theo kiến trúc.

**“Chính sách quyền chỉ cần áp dụng cho người dùng cuối.”**  
Service account, consumer, job định kỳ, công cụ BI và nhà cung cấp đều có thể xử lý dữ liệu cá nhân và cần được quản trị theo mục đích.

## 16. Bài tập thực hành

Một ứng dụng quản lý sức khỏe cá nhân có các dịch vụ:

1. **Hồ sơ:** người dùng nhập tên, email và một số thông tin sức khỏe.
2. **Đặt lịch:** nhân viên lễ tân kiểm tra lịch hẹn và thông tin liên hệ.
3. **Báo cáo:** nhóm phân tích đánh giá số lượng cuộc hẹn theo tháng.
4. **Tiếp thị:** một dịch vụ muốn gửi ưu đãi dựa trên lịch sử đặt lịch và thông tin sức khỏe.
5. **An ninh:** hệ thống ghi nhận sự kiện đăng nhập bất thường.
6. **Đối tác:** nhà cung cấp gửi thông báo nhận email và thời điểm nhắc lịch.

Hiện tại mọi dịch vụ dùng chung một tài khoản database có quyền đọc toàn bộ bảng người dùng, và một API cho phép truyền header **X-Purpose** với giá trị tùy ý.

### Nhiệm vụ

1. Xác định ít nhất bốn mục đích cụ thể; chỉ ra các nhóm dữ liệu thực sự cần cho từng mục đích.
2. Đề xuất ma trận **vai trò/dịch vụ × mục đích × dữ liệu × hành động × điều kiện**, đặc biệt đối với lễ tân, phân tích và tiếp thị.
3. Giải thích vì sao tài khoản database dùng chung và header mục đích tự khai không bảo đảm giới hạn mục đích.
4. Đề xuất cách tách quyền đối với báo cáo tổng hợp, đọc hồ sơ và xuất dữ liệu.
5. Người dùng thay đổi lựa chọn cho hoạt động tiếp thị. Hệ thống cần cập nhật những luồng xử lý nào?
6. Đề xuất năm trường hợp kiểm thử để chứng minh quyền truy cập không vượt mục đích.
7. Nêu các rủi ro bổ sung vì dữ liệu sức khỏe có thể nhạy cảm và vì hệ thống chia sẻ thông tin với bên thứ ba.

<details>
<summary>Gợi ý đối chiếu</summary>

- Mục đích có thể gồm vận hành tài khoản, quản lý lịch hẹn, thống kê cuộc hẹn, thông báo lịch, an ninh tài khoản và tiếp thị tùy chọn. Mỗi mục đích cần đánh giá cơ sở, điều kiện và phạm vi xử lý riêng.
- Lễ tân có thể cần tên/kênh liên hệ và lịch hẹn thuộc phạm vi nhiệm vụ, không cần toàn bộ lịch sử sức khỏe. Nhóm phân tích thường có thể dùng báo cáo tổng hợp. Tiếp thị dựa vào dữ liệu sức khỏe cần được đánh giá nghiêm ngặt về tính cần thiết, cơ sở xử lý, minh bạch, lựa chọn và rủi ro.
- Tài khoản database chung và header tự khai không chứng minh workflow được phép. Cần tách tài khoản dịch vụ, kiểm tra vai trò và ngữ cảnh bằng dữ liệu máy chủ, lọc hàng/cột và giới hạn đích nhận.
- Khi lựa chọn thay đổi, cần xét cả hệ thống gửi, hàng đợi đang chờ, cache, bên nhận và dữ liệu đã xuất theo điều kiện áp dụng.
- Kiểm thử có thể gồm lễ tân đọc hồ sơ ngoài lịch được giao, nhà phân tích export thông tin định danh, service account bỏ qua API, gửi tiếp thị sau rút lại lựa chọn, và đối tác nhận thừa trường dữ liệu sức khỏe.

</details>

## 17. Checklist dùng khi thiết kế và review

Trước khi cấp quyền đọc, sửa, xuất hoặc chia sẻ dữ liệu cá nhân:

- [ ] **Mục đích được xác định cụ thể**, có người chịu trách nhiệm và cơ sở/điều kiện xử lý được đánh giá.
- [ ] Mục đích được liên kết với **loại dữ liệu, trường cần thiết, hành động và bên nhận**.
- [ ] Đã phân biệt **vai trò** với **mục đích** và kiểm tra ngữ cảnh đáng tin cậy.
- [ ] Quyền được thực thi **ở API/service/kho dữ liệu**, không chỉ trên giao diện.
- [ ] Có lọc **bản ghi, trường và phạm vi** cho từng workflow.
- [ ] Quyền **export, chia sẻ và suy luận** được xem xét riêng với quyền đọc.
- [ ] Tài khoản dịch vụ, job, consumer, cache và công cụ phân tích nằm trong phạm vi chính sách.
- [ ] Mục đích mới hoặc sử dụng tiếp dữ liệu đã được **đánh giá lại** trước khi mở quyền.
- [ ] Có kiểm soát trạng thái **lựa chọn, rút lại, sửa/xóa và hết nhiệm vụ** khi thích hợp.
- [ ] Có chính sách quyền truy cập/retention riêng cho **log, backup, dữ liệu phát sinh và bản sao tại bên nhận**.
- [ ] Truy cập đặc biệt có lý do, phạm vi, thời hạn và kiểm tra sau sử dụng.
- [ ] Đã kiểm thử quyền với **mục đích, người dùng, tài nguyên và hành động khác nhau**.
- [ ] Có log kiểm toán tối thiểu, khả năng phát hiện lạm dụng và quy trình xử lý.
- [ ] Đã xem xét rủi ro đối với cá nhân và nhu cầu PIA/DPIA theo bối cảnh.

## 18. Thuật ngữ và điều cần nhớ

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Purpose limitation** | Xác định và giới hạn hoạt động xử lý theo những mục đích cụ thể, rõ ràng và được phép |
| **Purpose binding** | Gắn mục đích được quản trị với dữ liệu, hành động và điều kiện truy cập |
| **RBAC** | Phân quyền dựa trên vai trò |
| **ABAC** | Ra quyết định dựa trên thuộc tính người truy cập, dữ liệu, hành động và ngữ cảnh |
| **PBAC** | Cách tiếp cận kiểm soát truy cập có xét mục đích xử lý |
| **PEP / PDP** | Điểm thực thi / điểm quyết định chính sách truy cập |
| **Least privilege** | Chỉ cấp quyền tối thiểu cần cho một nhiệm vụ phù hợp |
| **Data minimization** | Chỉ xử lý loại và lượng dữ liệu cần thiết, tương xứng với mục đích |
| **Purpose change / secondary use** | Đề xuất thay đổi hoặc dùng tiếp dữ liệu vào mục đích khác, cần đánh giá riêng |
| **Audit trail** | Bằng chứng về thao tác hoặc quyết định quyền, được quản trị như dữ liệu có thể liên quan cá nhân |
| **Privacy by Design** | Đưa giới hạn mục đích, quyền, chia sẻ, lưu giữ và thực hiện quyền vào thiết kế từ đầu |

**Ghi nhớ:** câu hỏi “**ai có quyền đọc bảng này?**” chỉ là bước đầu. Để bảo vệ quyền riêng tư, phải trả lời tiếp “**người hoặc dịch vụ đó đang thực hiện mục đích gì, có được phép dùng những dữ liệu nào, đến mức nào và trong điều kiện nào?**”. Khi mục đích thay đổi hoặc kết thúc, chính sách, luồng dữ liệu, quyền và các bản sao liên quan cũng cần được xem xét tương ứng.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — phương pháp quản trị rủi ro quyền riêng tư xuyên hệ thống.
- [NIST SP 800-162: Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/upd2/final) — tham khảo mô hình kiểm soát dựa trên thuộc tính; kiểm tra phiên bản tài liệu phù hợp khi áp dụng.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — các thực hành kiểm tra quyền ở ứng dụng và API.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ về khung pháp lý xác định mục đích và giới hạn xử lý; hiệu lực phụ thuộc phạm vi áp dụng.

> **Lưu ý áp dụng:** bài viết cung cấp phương pháp thiết kế hệ thống và nhận diện rủi ro, không mặc nhiên kết luận một cơ sở xử lý hoặc ngoại lệ pháp lý đã đáp ứng. Khi triển khai thực tế, cần đối chiếu luật, hợp đồng, chính sách nội bộ và các nghĩa vụ về thông báo, quyền của chủ thể dữ liệu, chia sẻ, thời hạn lưu giữ, xóa và đánh giá tác động phù hợp với hoạt động cụ thể.
