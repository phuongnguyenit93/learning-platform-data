# Audit data: dữ liệu kiểm toán trong chính sách phân loại và tối thiểu hóa

## 1. Audit data là gì và vì sao cần phân loại riêng?

Trong chương **Nhóm dữ liệu**, **audit data** (dữ liệu kiểm toán) là tập bản ghi và siêu dữ liệu phục vụ việc **truy vết, đối chiếu và giải trình các hành động đã diễn ra** đối với hệ thống, tài khoản, tài sản dữ liệu hoặc một quy trình nghiệp vụ. Một bản ghi kiểm toán thường trả lời các câu hỏi: **Ai hoặc thành phần nào đã làm gì, với đối tượng nào, khi nào, kết quả ra sao và dựa trên ngữ cảnh được phép nào?**

Ví dụ, khi nhân viên hỗ trợ xem địa chỉ của một đơn hàng, hệ thống có thể tạo sự kiện kiểm toán gồm mã tham chiếu nhân viên, hành động xem chi tiết, mã đơn, thời điểm, kết quả kiểm tra quyền và mã tương quan yêu cầu. **Bản ghi kiểm toán thường không cần sao chép địa chỉ đầy đủ** để chứng minh đã có lượt truy cập.

Audit data rất hữu ích cho điều tra sự cố, kiểm tra việc thực thi phân quyền, phát hiện truy cập bất thường, xác minh thay đổi quan trọng và chứng minh các tác vụ retention/xóa đã chạy. Tuy nhiên, tập sự kiện được thu thập trong thời gian dài cũng có thể tiết lộ **thói quen hoạt động, lịch sử truy cập, quan hệ giữa người và dữ liệu, hoặc thông tin nhạy cảm từ nhiều tài sản khác nhau**. Vì vậy, audit data **vừa là công cụ bảo vệ, vừa là một tài sản cần được bảo vệ**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nhóm dữ liệu này liên hệ trực tiếp với kiểm kê, gắn nhãn nhạy cảm, xác định mục đích, phạm vi chia sẻ, masking, tối thiểu hóa dữ liệu, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

> **Nguyên tắc trọng tâm:** Ghi đủ để trả lời câu hỏi kiểm toán, nhưng **không biến hệ thống audit thành một bản sao đầy đủ của dữ liệu nghiệp vụ**. Chất lượng bằng chứng không tỷ lệ thuận với lượng dữ liệu cá nhân được ghi lại.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt audit data với application log, debug log, telemetry, dữ liệu giao dịch và báo cáo nghiệp vụ.
2. Chọn những sự kiện cần kiểm toán theo rủi ro và yêu cầu trách nhiệm giải trình.
3. Thiết kế schema sự kiện kiểm toán đủ thông tin nhưng không sao chép trường nhạy cảm ngoài nhu cầu.
4. Áp dụng phân loại và kiểm soát tính bí mật, toàn vẹn, sẵn sàng cho kho audit.
5. Xây vòng đời audit data: thu thập, truyền, lưu, tra cứu, lưu giữ, xử lý hết hạn, backup và kiểm thử.
6. Kiểm chứng việc triển khai bằng kịch bản phân quyền, thay đổi dữ liệu, export và retention.

## 2. Audit data khác những loại log và dữ liệu nào?

Không phải mọi dòng log đều là bản ghi kiểm toán. Một sự kiện có thể đồng thời phục vụ nhiều mục đích, nhưng phải phân biệt **mục tiêu**, **người được đọc**, **nội dung cần giữ** và **thời hạn lưu**.

| Nhóm dữ liệu | Mục tiêu chính | Ví dụ | Rủi ro nếu nhầm lẫn |
| --- | --- | --- | --- |
| **Audit data** | Truy vết hành động, quyết định, thay đổi hoặc truy cập cần giải trình. | Nhân viên X đã xem hồ sơ Y; kết quả ALLOWED; thời điểm T. | Lấy log debug làm chứng cứ khi log không đầy đủ, dễ sửa hoặc không có ngữ cảnh quyền. |
| **Application/diagnostic log** | Chẩn đoán lỗi và hoạt động ứng dụng. | Service timeout, retry lần thứ hai, exception code. | Ghi request body để sửa lỗi rồi vô tình lưu dữ liệu cá nhân/secret. |
| **Security event** | Phát hiện hành vi hoặc trạng thái liên quan an ninh. | Nhiều lần đăng nhập thất bại, thay đổi quyền bất thường. | Không phân biệt sự kiện cảnh báo với bằng chứng quyết định chính sách. |
| **Telemetry/metrics/tracing** | Quan sát hiệu năng, lỗi, lưu lượng và chuỗi gọi. | Độ trễ API, trace ID, số lỗi theo dịch vụ. | Trace có thể giữ header, query string hoặc payload ngoài mục đích giám sát. |
| **Business transaction data** | Ghi nhận trạng thái nghiệp vụ đang có hiệu lực. | Đơn hàng, khoản thanh toán, yêu cầu hỗ trợ. | Coi bảng đơn hàng hiện tại là lịch sử ai đã sửa đơn mà không có bằng chứng thay đổi. |
| **Analytics data** | Phân tích, đo lường xu hướng. | Số lượt hỗ trợ theo nhóm, tỷ lệ giao đúng hạn. | Dùng lịch sử audit để phân tích nhân sự hoặc mục đích mới khi chưa thẩm định. |

**Ví dụ phân biệt:** bảng đơn hàng cho biết địa chỉ giao hàng hiện tại. Audit record cho biết **ai đã sửa địa chỉ, lúc nào, trên đơn nào, kết quả thành công hay bị từ chối**. Debug log có thể cho biết request lỗi vì thiếu trường; không nên mặc định ghi toàn bộ địa chỉ cũ và mới vào debug hay audit.

Một tổ chức có thể dùng cùng nền tảng lưu trữ cho security event và audit event, nhưng vẫn cần **schema, mục đích, phân quyền và retention riêng** theo chính sách. Tên hệ thống hoặc tên file không tự xác định một bản ghi có chất lượng kiểm toán.

## 3. Những use case thường cần audit data

Mỗi use case nên gắn với **câu hỏi kiểm toán cụ thể** và lý do cần giữ bằng chứng. Chỉ liệt kê “ghi lại mọi thao tác” thường dẫn đến thu thập thừa, bùng nổ dung lượng và khó phát hiện sự kiện thực sự quan trọng.

| Use case | Câu hỏi cần trả lời | Sự kiện minh họa |
| --- | --- | --- |
| **Truy cập dữ liệu nhạy cảm** | Ai đã xem hoặc cố xem tài sản nào, trong phạm vi quyền nào? | Hồ sơ bị đọc thành công hoặc bị từ chối. |
| **Thay đổi thông tin quan trọng** | Ai thực hiện cập nhật, đối tượng nào bị ảnh hưởng, hành động thành công không? | Cập nhật địa chỉ giao nhận hoặc thay đổi điều kiện đơn hàng. |
| **Quản lý quyền** | Ai cấp/thu hồi quyền, ai là đối tượng nhận và phê duyệt theo quy trình nào? | Cấp quyền xuất dữ liệu cho một vai trò. |
| **Xuất/chia sẻ dữ liệu** | Ai yêu cầu export, mục đích, phạm vi, bên nhận và kết quả? | Tạo file CSV cho đối tác đã được phê duyệt. |
| **Quyết định dựa trên lựa chọn người dùng** | Phiên bản lựa chọn nào được áp dụng cho một hoạt động cần kiểm tra? | Quyết định gửi hoặc không gửi thông điệp quảng bá theo điều kiện áp dụng. |
| **Retention và xóa** | Tác vụ xử lý bao nhiêu bản ghi, thất bại ở đâu và ngoại lệ nào được duyệt? | Job xóa dữ liệu hết hạn hoàn tất một đợt. |
| **Quản trị hệ thống** | Ai thay cấu hình nhạy cảm hoặc điều chỉnh retention? | Thay policy, bật export, cập nhật quyền dịch vụ. |
| **Khôi phục và xử lý sự cố** | Ai yêu cầu, cho phép và thực hiện restore? | Khôi phục backup trong môi trường đã được cho phép. |

Không nhất thiết mọi lần hiển thị màn hình hoặc mọi truy vấn nền đều cần một bản ghi audit riêng. Tần suất ghi, mức chi tiết và cách gom sự kiện phụ thuộc **mức nhạy cảm của tài sản, quy trình nghiệp vụ, chính sách, nghĩa vụ và mục tiêu điều tra**. Một hành động có tác động lớn có thể cần bằng chứng rất rõ, trong khi sự kiện kỹ thuật lặp lại liên tục chỉ cần dữ liệu giám sát khác.

### Hai câu hỏi bắt buộc trước khi ghi

1. **Sự kiện giúp trả lời yêu cầu giải trình nào?** Nếu không có mục đích cụ thể, cần xem lại việc thu thập.
2. **Có cần chính giá trị dữ liệu nghiệp vụ không?** Nhiều trường hợp chỉ cần **mã tham chiếu, loại hành động, phạm vi thay đổi, kết quả và thời gian**, không cần nội dung gốc.

## 4. Chọn sự kiện kiểm toán: điều gì cần ghi?

Một **audit event** tốt có nội dung ổn định, cấu trúc rõ, đủ ngữ cảnh để đối chiếu và không phụ thuộc vào câu thông báo tự do của lập trình viên.

### 4.1. Metadata cơ bản của một sự kiện

| Trường | Vai trò | Lưu ý tối thiểu hóa |
| --- | --- | --- |
| **event_id** | Định danh duy nhất của sự kiện. | Dùng ID độc lập; không nhúng email hoặc số điện thoại vào ID. |
| **event_type** | Hành động/nhóm hành động. | Dùng tập tên có kiểm soát, ví dụ DATA_READ, EXPORT_REQUESTED. |
| **occurred_at** | Thời gian sự kiện xảy ra theo nguồn ghi nhận. | Thống nhất chuẩn thời gian và đánh giá độ tin cậy của đồng hồ. |
| **recorded_at** | Thời gian hệ thống audit tiếp nhận/ghi bền vững. | Giúp nhận diện độ trễ và thứ tự không đồng bộ. |
| **actor_ref / actor_type** | Ai hoặc dịch vụ nào thực hiện? | Tham chiếu được kiểm soát; không mặc định ghi tên đầy đủ/email. |
| **target_ref / target_type** | Đối tượng bị truy cập hoặc thay đổi. | Tham chiếu nghiệp vụ hoặc định danh nội bộ, có quyền tra cứu riêng. |
| **action / outcome** | Thao tác và kết quả: thành công, từ chối, lỗi. | Không dùng lỗi dạng text chứa payload gốc. |
| **reason_code** | Nguyên nhân được chuẩn hóa khi cần. | Dùng mã quyết định thay vì ghi điều kiện nhạy cảm nguyên văn. |
| **purpose_ref / policy_ref** | Mục đích và phiên bản chính sách có liên quan. | Chỉ ghi khi có ý nghĩa với use case; tránh suy đoán căn cứ hợp lệ. |
| **correlation_id / request_id** | Liên kết sự kiện giữa các dịch vụ. | Không sử dụng giá trị là secret hoặc định danh cá nhân thô. |
| **source_service / environment** | Điểm phát sinh sự kiện. | Hỗ trợ tìm đúng hệ thống nhưng vẫn cần hạn chế quyền tra cứu. |
| **schema_version** | Phiên bản cấu trúc để đọc lịch sử nhất quán. | Tránh đổi ý nghĩa một trường mà không quản lý phiên bản. |

Một sự kiện có thể cần thêm **tenant_ref, phạm vi bản ghi, loại dữ liệu, mã yêu cầu phê duyệt, loại thông tin được export hoặc số bản ghi dự kiến/đã xử lý**. Chỉ thêm nếu phục vụ câu hỏi kiểm toán hợp lệ, không làm tăng rủi ro không cần thiết.

### 4.2. Những gì thường không nên ghi nguyên dạng

- Mật khẩu, access token, session cookie, API key, private key hoặc thông tin xác thực.
- Request/response body đầy đủ; địa chỉ, email, điện thoại hoặc ghi chú tự do nếu mã tham chiếu đã đủ.
- Toàn bộ nội dung tài liệu, hồ sơ, thông tin thanh toán hoặc trường nhạy cảm chỉ để thể hiện “đã đọc”.
- Giá trị cũ và mới của mọi trường thay đổi khi không có yêu cầu cụ thể về đối soát nội dung.
- Stack trace hoặc thông báo lỗi có khả năng chứa dữ liệu người dùng, đường dẫn nhạy cảm hay secret.

Với thay đổi cần biết **trường nào đã bị sửa**, có thể ghi **tên trường, loại hành động, phiên bản hoặc mã kết quả**, rồi lưu dữ liệu nghiệp vụ thực tế trong kho được quản lý theo quyền và thời hạn riêng. Nếu bắt buộc lưu giá trị trước/sau cho một mục đích đã duyệt, cần xác định loại dữ liệu, quyền đặc biệt và lịch giữ tương ứng; **không mặc định tất cả audit event đều được miễn giới hạn dữ liệu**.

## 5. Mẫu sự kiện audit tối thiểu cho truy cập và export

Ví dụ dưới đây giả định hệ thống hỗ trợ khách hàng cần kiểm toán truy cập dữ liệu giao nhận. Các mã chỉ là dữ liệu minh họa.

~~~json
{
  "event_id": "evt-20261130-000123",
  "schema_version": 1,
  "event_type": "SENSITIVE_DATA_READ",
  "occurred_at": "2026-11-30T03:12:06Z",
  "recorded_at": "2026-11-30T03:12:07Z",
  "source_service": "support-api",
  "environment": "production",
  "actor": {
    "type": "employee",
    "ref": "staff-ref-204"
  },
  "target": {
    "type": "delivery_order",
    "ref": "order-ref-587"
  },
  "purpose_ref": "resolve_assigned_support_case",
  "action": "READ_CONTACT_DETAILS",
  "outcome": "ALLOWED",
  "policy_ref": "support-access-policy-v4",
  "correlation_id": "req-89271"
}
~~~

**Điểm đáng chú ý:** sự kiện ghi được *ai, làm gì, với đối tượng nào, tại thời điểm nào và theo quyết định quyền nào* mà không chứa tên người nhận, số điện thoại hay địa chỉ. Mã tham chiếu vẫn có thể là **dữ liệu có thể liên kết với cá nhân** khi hệ thống khác tra được đối tượng; không được tự coi chúng là ẩn danh.

Một ví dụ khác là sự kiện export:

~~~yaml
# Minh họa bản ghi cho hoạt động xuất dữ liệu; không phải schema bắt buộc.
event_id: evt-export-001
schema_version: 1
event_type: DATA_EXPORT_COMPLETED
occurred_at: "2026-11-30T03:20:00Z"
recorded_at: "2026-11-30T03:20:01Z"
actor_ref: analyst-ref-017
source_service: reporting-service
target_asset_ref: analytics.delivery_summary
purpose_ref: delivery_performance_review
approved_request_ref: approval-ref-331
recipient_ref: internal-reporting-group
export_scope:
  field_set_ref: province_month_delivery_metrics
  row_count: 36
  output_asset_ref: export-ref-108
outcome: SUCCESS
~~~

Nên ghi **tham chiếu tệp xuất, loại tập trường, phạm vi và kết quả** thay cho việc đính kèm nguyên file vào audit event. Nếu cần đối chiếu nội dung xuất, hệ thống có thể quản lý checksum hoặc bằng chứng phù hợp theo thiết kế, nhưng **checksum không thay thế quyền kiểm soát hoặc bảo đảm rằng dữ liệu nguồn không bị lộ**. Cần xem xét nguy cơ suy đoán với các trường có không gian giá trị nhỏ trước khi ghi hash của dữ liệu nhạy cảm.

### Truy vết chuỗi hành động

Nếu một hành động đi qua nhiều dịch vụ, correlation ID cho phép nối các sự kiện từ API, bộ kiểm tra quyền, dịch vụ nghiệp vụ và bộ xuất dữ liệu. Nhưng **correlation ID không phải quyền truy cập**: người có mã tương quan không vì thế được đọc thêm hồ sơ. Kiểm tra quyền vẫn phải thực hiện theo danh tính, vai trò, đối tượng và mục đích.

## 6. Data map cho luồng audit

Audit data thường hình thành ở nhiều điểm xử lý. Một bản đồ phải thể hiện cả nguồn phát, bộ thu, kho lưu, nơi tra cứu, các bản sao và tác vụ xử lý hết hạn.

~~~mermaid
flowchart LR
    U["Nhân viên / dịch vụ"] --> A["API nghiệp vụ"]
    A --> P["Kiểm tra quyền và mục đích"]
    P --> D[("Dữ liệu nghiệp vụ")]
    P -. "Sự kiện quyền / truy cập" .-> E["Audit event producer"]
    A -. "Sự kiện quan trọng" .-> E
    E --> Q[("Queue / transport có kiểm soát")]
    Q --> V["Kiểm tra schema và lọc trường"]
    V --> S[("Kho audit hạn chế quyền")]
    S --> R["Công cụ tra cứu / điều tra"]
    S -. "Theo lịch" .-> B[("Backup được bảo vệ")]
    S --> T["Job retention / xử lý hết hạn"]
    R --> L[("Audit truy cập kho audit")]
~~~

Sơ đồ là mô hình ví dụ: không phải hệ thống nào cũng dùng queue riêng. Cần xác minh kiến trúc thực tế và những điểm tạo bản sao như **dead-letter queue, replay buffer, notebook phân tích, file export, log pipeline, backup và staging**.

### Những ranh giới tin cậy quan trọng

1. **Ứng dụng nghiệp vụ → audit pipeline:** nguồn phát có thể gửi dữ liệu nhạy cảm ngoài ý muốn; phải giới hạn schema và kiểm tra nội dung.
2. **Audit pipeline → kho lưu:** giới hạn danh tính được ghi, cơ chế xác thực, bảo vệ khi truyền và khi lưu theo chính sách.
3. **Kho audit → công cụ điều tra:** chỉ vai trò được chỉ định xem phạm vi cần thiết, ghi dấu hoạt động tra cứu.
4. **Kho audit → bản xuất/đối tác:** mỗi yêu cầu chia sẻ là một use case phải đánh giá riêng.
5. **Kho audit → backup/test:** bản sao giữ cùng rủi ro hoặc cao hơn nếu yếu kiểm soát.
6. **Kho audit → tác vụ xóa:** phải có lịch, ngoại lệ hợp lệ và bằng chứng đã xử lý.

Một người dùng có quyền xem dữ liệu nghiệp vụ **không đương nhiên** có quyền xem toàn bộ audit của người khác. Ngược lại, một người quản trị audit không mặc nhiên được xem nội dung đầy đủ của dữ liệu nguồn chỉ qua các mã tham chiếu.

## 7. Phân loại audit data theo nội dung và tác động

Audit data cần được đưa vào **data inventory** như một tài sản độc lập, có owner, steward/custodian, nơi lưu, nhãn, mục đích, người nhận và lịch xử lý. Không nên chỉ gắn nhãn “log” rồi xem như dữ liệu không nhạy cảm.

### 7.1. Các yếu tố làm tăng độ nhạy cảm

| Yếu tố | Tác động có thể phát sinh | Cách đánh giá |
| --- | --- | --- |
| **Định danh người thực hiện** | Tái dựng hoạt động của cá nhân, lịch làm việc hoặc hành vi truy cập. | Có liên kết tới hồ sơ nhân sự/tài khoản không, ai có quyền nối? |
| **Tham chiếu đối tượng dữ liệu** | Bộc lộ ai đã truy cập hồ sơ nào. | Đối tượng có thể liên quan dữ liệu cá nhân hay nghiệp vụ nhạy cảm? |
| **Nội dung lỗi/tự do** | Có thể chứa token, địa chỉ, thông tin khách hàng. | Pipeline có lọc các trường và message không kiểm soát không? |
| **Thời gian và vị trí truy cập** | Có thể suy ra thói quen, quan hệ hoặc vị trí. | Độ chi tiết thời gian/nguồn có thực sự cần cho điều tra không? |
| **Thời lượng và quy mô lưu** | Lịch sử dài có thể tạo hồ sơ hành vi chi tiết. | Có thể giới hạn retention, quyền tìm kiếm và phạm vi truy vấn không? |
| **Liên kết đa nguồn** | Tổng hợp audit từ nhiều miền làm tăng khả năng suy luận. | Có tạo tập dẫn xuất nhạy cảm hơn dữ liệu đầu vào không? |
| **Thông tin về quyền/quy trình bảo mật** | Lộ cấu trúc vai trò, policy hoặc thao tác quản trị. | Người ngoài có thể tận dụng thông tin để hiểu bề mặt bảo vệ không? |

Chẳng hạn, một sự kiện “EXPORT_DENIED” có vẻ ít nhạy cảm. Nhưng toàn bộ lịch sử gồm **ai yêu cầu xuất, vào giờ nào, những hồ sơ nào bị tra cứu và những vai trò nào bị từ chối** có thể tiết lộ nhiều thông tin về tổ chức. Do vậy, **aggregate impact** của kho audit cần được đánh giá, không chỉ chấm mức từng dòng.

### 7.2. Nhãn phân loại minh họa

Tùy chính sách, một tài sản audit có thể được phân loại Internal, Confidential hoặc mức khác. Ví dụ minh họa:

| Dữ liệu | Nhận định ban đầu | Ghi chú |
| --- | --- | --- |
| Số lượng sự kiện đăng nhập thành công theo ngày đã tổng hợp và phê duyệt sử dụng. | Có thể ít nhạy cảm hơn audit chi tiết. | Vẫn đánh giá khả năng suy luận qua nhóm nhỏ. |
| Audit truy cập tài liệu nội bộ có actor_ref, target_ref và thời điểm. | Có thể thuộc nhóm cần hạn chế quyền xem, tùy rủi ro. | Cần xét khả năng liên kết với nhân sự/tài liệu. |
| Audit truy cập hồ sơ khách hàng chi tiết và thay đổi quyền quản trị. | Thường cần bảo vệ chặt hơn. | Có thể bộc lộ hồ sơ nhạy cảm và cấu trúc quyền. |
| Event vô tình chứa access token hoặc mật khẩu. | Là lỗi dữ liệu nghiêm trọng, không chỉ vấn đề nhãn. | Phải xử lý secret theo quy trình, giảm tác động và sửa pipeline. |

**Không áp nhãn cố định chỉ theo chữ “audit”**. Nếu một kho chứa nhiều nhóm audit, chính sách có thể yêu cầu nhãn chung tương xứng với tập nhạy cảm nhất hoặc phân đoạn lưu/tra cứu theo từng nhóm; cách ánh xạ phải theo quy định tổ chức. Đồng thời, audit bị sửa trái phép còn gây tác động lớn tới **tính toàn vẹn**, dù từng trường riêng lẻ không nhạy cảm cao về bí mật.

## 8. Tối thiểu hóa dữ liệu kiểm toán: ghi đủ nhưng không ghi thừa

**Data minimization** với audit gồm cả giới hạn **loại sự kiện**, **trường**, **đối tượng**, **người xem**, **bản sao** và **thời gian giữ**.

### 8.1. Chọn đúng sự kiện

Sự kiện cần thiết khi nó trả lời một câu hỏi kiểm soát quan trọng: truy cập dữ liệu nhạy cảm, thay đổi quyền, xuất dữ liệu, thay đổi chính sách hoặc tác vụ xóa. Nếu một API được gọi hàng nghìn lần mỗi giây, cần đánh giá độ chi tiết phù hợp thay vì mặc định ghi toàn bộ payload cho mỗi lần gọi.

Trong các use case yêu cầu truy vết **từng hành động**, không được thay bằng lấy mẫu tùy tiện làm mất bằng chứng. Ngược lại, một tín hiệu telemetry không cần giữ ở cấp từng người nếu thống kê tổng hợp đã đủ. **Mức bao phủ phải theo yêu cầu đã phê duyệt**, không theo sự tiện lợi của hệ thống logging.

### 8.2. Dùng mã tham chiếu thay cho nội dung gốc

Thay vì ghi tên, địa chỉ và nội dung hồ sơ, có thể ghi **target_ref** và **action**. Việc tra cứu tham chiếu nên yêu cầu quyền riêng, có lý do công việc và có thể được audit lại.

Không mặc định **hash hoặc pseudonym = anonymous**. Mã băm của email, số điện thoại hoặc giá trị ít biến thể có thể bị dò hoặc liên kết; lựa chọn kỹ thuật cần đánh giá nguy cơ tái nhận diện, quản lý khóa/bảng ánh xạ và quyền truy cập.

### 8.3. Kiểm soát trường tự do

Các trường như error_message, comment, user_agent, URL, query, request body hoặc reason_text dễ chứa dữ liệu ngoài dự kiến. Nên dùng **reason_code có danh mục kiểm soát** và chỉ lưu chuỗi tự do khi có mục đích, cơ chế lọc và giới hạn độ dài/phạm vi thích hợp.

Ví dụ:

| Ghi không phù hợp | Ghi tối thiểu hơn |
| --- | --- |
| “Nhân viên A đã xem tên, điện thoại, địa chỉ, ghi chú đầy đủ của khách B”. | actor_ref + target_ref + READ_CONTACT_DETAILS + ALLOWED. |
| Log toàn bộ file CSV đã xuất. | export_ref + field_set_ref + row_count + recipient_ref + outcome. |
| Error message chứa request body và token. | error_code + operation + correlation_id; tách dữ liệu cần debug vào kênh được quản lý nếu được phê duyệt. |
| Ghi toàn bộ bản ghi trước/sau mỗi lần cập nhật. | target_ref + changed_field_names + version_ref + outcome nếu đủ cho kiểm toán. |

**Tối thiểu hóa không có nghĩa xóa mọi chi tiết.** Nếu có yêu cầu chứng minh nội dung thay đổi chính xác và không thể đối chiếu từ nguồn khác, cần thiết kế kho bằng chứng đặc thù với phân loại, bảo vệ và retention tương xứng.

## 9. Tính toàn vẹn, dấu vết sửa đổi và tính sẵn sàng của audit

Audit data sẽ mất giá trị nếu người bị kiểm tra có thể tự sửa hoặc xóa dấu vết mà không để lại bằng chứng. Vì thế, không chỉ **confidentiality** mà cả **integrity** và **availability** đều quan trọng.

### 9.1. Bảo vệ tính toàn vẹn

- **Append-oriented hoặc cơ chế lưu không cho chỉnh sửa tùy tiện:** giới hạn quyền tạo bản ghi và quyền sửa/xóa, có quy trình quản trị ngoại lệ.
- **Tách nhiệm vụ:** người vận hành ứng dụng không mặc nhiên có quyền chỉnh lịch sử audit của chính hệ thống mình.
- **Kiểm tra cấu trúc:** schema version, event ID, timestamp, trường bắt buộc và giá trị enum.
- **Bảo vệ quá trình truyền:** xác thực nguồn phát, hạn chế gửi event giả, cơ chế bảo vệ thông điệp khi cần.
- **Phát hiện thay đổi:** cơ chế checksum/chữ ký/chuỗi hash hay lưu trữ chống sửa có thể được cân nhắc theo rủi ro, quản lý khóa và hệ thống tin cậy.
- **Theo dõi thao tác quản trị:** thay retention, cấp quyền tra cứu, vô hiệu pipeline hoặc thực hiện deletion cần có dấu vết phù hợp.

Một **chuỗi hash đơn giản** có thể giúp phát hiện sửa dữ liệu trong một phạm vi nhất định, nhưng **không tự chứng minh mọi sự kiện đã được thu thập, không bị bỏ sót hoặc thời điểm là chính xác**. Nếu người có quyền sửa cả dữ liệu và giá trị hash, cơ chế đó cũng không đủ. Cần kết hợp phân tách quyền, quản lý khóa, đồng hồ tin cậy và quy trình đối chiếu theo yêu cầu.

### 9.2. Thời gian và thứ tự sự kiện

Trong hệ thống phân tán, thời điểm sự kiện xảy ra có thể khác thời điểm audit collector ghi nhận. Nên phân biệt **occurred_at** và **recorded_at**, chuẩn hóa múi giờ (thường dùng UTC) và giám sát độ lệch đồng hồ. Khi event đến trễ hoặc không theo thứ tự, không được kết luận thứ tự nghiệp vụ chỉ từ thời điểm collector.

### 9.3. Bảo vệ tính sẵn sàng

Audit phục vụ điều tra phải có khả năng truy xuất trong thời hạn quy định, nhưng truy cập cần được giới hạn và ghi lại. Nên xem xét kế hoạch sao lưu, khôi phục, dung lượng, sự cố mất pipeline và kiểm tra dữ liệu đầu ra.

Khi audit sink mất kết nối, lựa chọn **dừng thao tác (fail closed), chấp nhận tạm rồi ghi bù (buffer/retry) hoặc giới hạn chức năng** phụ thuộc mức quan trọng của hoạt động và yêu cầu hệ thống. Không có một hành vi đúng cho mọi tình huống. Với tác vụ đặc biệt nhạy cảm, tổ chức có thể yêu cầu bằng chứng được ghi an toàn trước khi xác nhận; với tác vụ khác có thể dùng outbox/buffer bền vững. Quyết định phải được thiết kế, kiểm thử và tài liệu hóa.

## 10. Tính nhất quán giữa hành động nghiệp vụ và audit record

Để điều tra chính xác, phải biết một sự kiện thể hiện **điều đã xảy ra**, **yêu cầu đã được nộp**, hay **điều kiện đã được cho phép**.

Ví dụ, ba event sau **không đồng nghĩa nhau**:

1. EXPORT_REQUESTED — người dùng đề nghị xuất.
2. EXPORT_AUTHORIZED — hệ thống quyết định yêu cầu đủ điều kiện.
3. EXPORT_COMPLETED — bản xuất đã được tạo hoặc bàn giao theo định nghĩa nghiệp vụ.

Nếu service ghi “EXPORT_COMPLETED” trước khi job thực hiện và job sau đó thất bại, audit sẽ tạo bằng chứng sai. Cần quy định sự kiện ở **đúng điểm chuyển trạng thái**, có mã kết quả và cách xử lý trường hợp thất bại hoặc retry.

### Mô hình phát sinh event minh họa

~~~mermaid
sequenceDiagram
    participant U as Actor
    participant A as Application
    participant P as Authorization
    participant B as Business DB
    participant O as Durable audit/outbox
    participant C as Audit collector
    U->>A: Request change
    A->>P: Check permission and purpose
    P-->>A: Decision
    alt Denied
        A->>O: Record denied attempt per policy
        A-->>U: Denied
    else Allowed
        A->>B: Apply business change
        B-->>A: Commit result
        A->>O: Persist accurate event (design-specific)
        O-->>C: Deliver with retry and deduplication
        A-->>U: Result
    end
~~~

Sơ đồ mô tả các thành phần khái niệm, **không bảo đảm atomicity** nếu business DB và audit/outbox được ghi trong hai giao dịch độc lập. Một triển khai cần chọn cơ chế phù hợp để tránh tình trạng **nghiệp vụ đã commit nhưng audit bị mất** hoặc **audit báo thành công khi nghiệp vụ rollback**. Nếu dùng transactional outbox, nội dung cần ghi trong cùng transaction phù hợp và xác định chính xác sự kiện đại diện cho điều gì. Với collector có thể giao lại nhiều lần, event_id và quy tắc idempotency giúp hạn chế ghi trùng.

Đồng thời, một số hoạt động **bị từ chối** vẫn cần audit theo chính sách dù không có transaction nghiệp vụ, ví dụ hành vi đọc tài sản nhạy cảm trái quyền. Cần xác định chỗ ghi dấu trước/sau khi trả lỗi sao cho không tiết lộ thêm dữ liệu qua log.

## 11. Quyền truy cập và phạm vi dùng audit data

Audit data dễ bị sử dụng ngoài mục đích ban đầu, đặc biệt khi chứa lịch sử hoạt động của nhân viên hoặc khách hàng. Một bộ phận được quyền điều tra sự cố **không mặc nhiên có quyền dùng toàn bộ lịch sử đó để đánh giá hiệu suất cá nhân, tiếp thị hoặc nghiên cứu tùy ý**.

### Phân tách nhóm quyền minh họa

| Vai trò | Nhu cầu điển hình | Quyền khuyến nghị xem xét |
| --- | --- | --- |
| **Audit event producer** | Gửi event hợp lệ. | Chỉ ghi qua giao diện được kiểm soát; không đọc toàn bộ kho. |
| **Audit collector/custodian** | Xác minh cấu trúc, lưu trữ, xử lý pipeline. | Quyền vận hành tối thiểu; không mặc định được truy vấn dữ liệu cá nhân. |
| **Security investigator** | Điều tra sự kiện trong một phạm vi vụ việc. | Tra cứu có điều kiện, giới hạn thời gian/đối tượng, có dấu vết. |
| **Data owner** | Kiểm chứng truy cập hoặc thực thi chính sách của tài sản mình. | Báo cáo/đoạn audit cần thiết, hạn chế xem hoạt động của miền khác. |
| **Compliance/internal audit** | Kiểm tra tính tuân thủ của quy trình. | Bằng chứng hoặc báo cáo đúng phạm vi và thẩm quyền. |
| **Người dùng nghiệp vụ thông thường** | Sử dụng ứng dụng. | Không đọc kho audit tập trung trừ trường hợp được cấp quyền cụ thể. |

Với ứng dụng nhiều tenant, luôn kiểm tra **ranh giới tenant** khi truy vấn audit. Quyền xem báo cáo tổng hợp không được biến thành quyền tải toàn bộ sự kiện chi tiết. Export audit phục vụ điều tra cần có người nhận, lý do, phạm vi và retention được phê duyệt; chính hoạt động export cũng có thể phải được audit.

### Ví dụ truy vấn giới hạn phạm vi

~~~sql
-- Minh họa truy vấn tra cứu audit cho một vụ việc đã được phê duyệt.
-- :authorized_target_ref và khoảng thời gian phải được kiểm tra quyền
-- ở tầng tin cậy. SQL này tự nó KHÔNG triển khai authorization.
SELECT
    event_id,
    occurred_at,
    event_type,
    actor_ref,
    target_ref,
    outcome,
    correlation_id
FROM audit_events
WHERE target_ref = :authorized_target_ref
  AND occurred_at >= :from_utc
  AND occurred_at < :to_utc
ORDER BY occurred_at, event_id;
~~~

Phân quyền ở mức ứng dụng/database, giới hạn tenant, quyền export và dữ liệu hiển thị phải được áp dụng tại tầng phù hợp; không dùng mỗi điều kiện WHERE do client tự truyền làm bằng chứng đủ về quyền truy cập.

## 12. Retention, xóa và những giới hạn đặc thù của audit

Audit data cần giữ đủ để phục vụ điều tra, kiểm chứng quy trình và các nghĩa vụ áp dụng, nhưng không phải giữ vô hạn. **Không có một số ngày retention mặc định hợp lệ cho mọi audit event.** Thời gian phụ thuộc mục đích, loại sự kiện, nghĩa vụ hợp đồng/pháp luật và chính sách được phê duyệt.

### 12.1. Phân nhóm lịch giữ

| Nhóm audit minh họa | Cơ sở xem xét retention | Điều kiện khác biệt |
| --- | --- | --- |
| Truy cập dữ liệu nhạy cảm. | Nhu cầu truy vết, điều tra và nghĩa vụ liên quan. | Mức nhạy cảm và thời gian cần đối chiếu. |
| Cấp/thu hồi quyền đặc biệt. | Trách nhiệm giải trình về thay đổi quyền. | Có thể liên quan vòng đời tài khoản hoặc tài sản. |
| Event tác vụ retention/xóa. | Chứng minh quy trình đã thực thi. | Nên giữ bằng chứng tối thiểu thay vì giữ chính nội dung dữ liệu đã xóa. |
| Debug/telemetry không cần điều tra dài hạn. | Nhu cầu sửa lỗi/vận hành. | Có thể có lịch khác audit chính thức. |
| Bằng chứng sự cố/điều tra có ngoại lệ. | Quy trình giữ hợp lệ đã được duyệt. | Giới hạn người duyệt, phạm vi và thời điểm rà soát ngoại lệ. |

**Không suy ra retention từ nhãn Confidential/Restricted** và cũng không tự áp dụng thời hạn của dữ liệu nghiệp vụ cho mọi audit. Một bản ghi thể hiện việc xóa hồ sơ có thể cần tồn tại để chứng minh thao tác, nhưng thường **không nên chứa bản sao hồ sơ đã xóa**.

### 12.2. Khi người dùng yêu cầu xóa dữ liệu

Không nên giải quyết bằng hai cực đoan:

- **Xóa sạch mọi dấu vết audit ngay lập tức:** có thể làm mất bằng chứng cần thiết theo nghĩa vụ hoặc quy trình được phê duyệt.
- **Giữ toàn bộ audit vô thời hạn vì “phục vụ bảo mật”:** đi ngược mục đích và nguyên tắc tối thiểu hóa.

Cần xác định vai trò pháp lý và căn cứ giữ tương ứng; kho audit có thể cần **bằng chứng tối thiểu về việc đã xử lý yêu cầu** mà không chứa dữ liệu nguồn, với lịch xóa và quyền riêng. Những mục chứa dữ liệu cá nhân vẫn phải được đánh giá và xử lý theo quy định áp dụng.

### 12.3. Log, bản sao lưu và phục hồi

Retention phải bao quát:

- Bản ghi chính trong kho audit và các chỉ mục truy vấn.
- Queue, dead-letter queue, replay buffer và bảng tạm trong pipeline.
- File xuất phục vụ điều tra và dữ liệu đưa sang công cụ phân tích.
- Log/tracing của chính audit pipeline.
- Backup và bản snapshot, bao gồm chính sách bảo vệ và khôi phục.

Với backup không hỗ trợ xóa từng bản ghi ngay, cần xác định **chu kỳ giữ, quyền truy cập và thủ tục xử lý dữ liệu đã hết hạn khi khôi phục**. Không được khẳng định dữ liệu đã biến mất hoàn toàn khỏi mọi bản sao nếu quy trình chưa chứng minh điều đó.

### 12.4. Xóa có kiểm soát và bằng chứng

Job retention có thể ghi **mã job, loại dữ liệu, khoảng thời gian xử lý, số bản ghi, kết quả, mã lỗi và mã phê duyệt ngoại lệ**, nhưng tránh sao chép nội dung nhạy cảm đã xóa vào event. Cần bảo đảm bằng chứng xóa mới cũng có lịch giữ và vòng đời riêng để không tạo chuỗi lưu vết vô hạn.

## 13. Bảo vệ audit data khi thử nghiệm và phát triển

Sao chép kho audit sản xuất sang dev/staging để “có dữ liệu kiểm thử thật” có thể làm lộ **hành vi người dùng, cấu trúc quyền, đường dẫn nội bộ, loại tài sản và mã tham chiếu** dù các trường nghiệp vụ đã được che.

Các phương án an toàn hơn:

1. **Sinh sự kiện nhân tạo** với actor_ref, target_ref, loại sự kiện và thời gian giả.
2. **Thiết kế bộ fixture** cho các tình huống: ALLOWED, DENIED, ERROR, RETRY, DUPLICATE, LATE_EVENT và WITHDRAWN/DELETED khi phù hợp nghiệp vụ.
3. **Thử kiểm soát schema** với trường tự do chứa chuỗi đánh dấu giả để xác nhận pipeline loại bỏ nội dung không được phép.
4. **Kiểm thử quyền truy cập** bằng nhiều vai trò và tenant giả, bao gồm từ chối quyền export toàn bộ.
5. **Kiểm thử lưu giữ** với mốc thời gian nhân tạo và kỳ vọng xử lý đúng, không cần dùng dữ liệu thật đã hết hạn.
6. **Kiểm thử độ bền bằng chứng** khi queue nhận lại event, collector chậm, đồng hồ lệch, kho audit lỗi hoặc restore.

Nếu một trường hợp đặc biệt yêu cầu dữ liệu gần thực tế, phải đánh giá khả năng khử định danh, nguồn dữ liệu, quyền truy cập, thời gian lưu và chủ thể phê duyệt. **Đổi tên nhân viên thành mã không đủ để coi toàn bộ chuỗi hoạt động đã ẩn danh**, vì thời gian, đối tượng và mẫu truy cập có thể vẫn cho phép liên kết.

## 14. Ví dụ xuyên suốt: audit truy cập dữ liệu giao nhận

### 14.1. Bối cảnh

Ứng dụng bán hàng có bảng giao nhận chứa tên, số điện thoại, địa chỉ và trạng thái đơn. Nhân viên hỗ trợ chỉ được xem thông tin của đơn thuộc yêu cầu hỗ trợ hợp lệ; nhóm phân tích chỉ cần số liệu tổng hợp theo tỉnh. Chủ sở hữu dữ liệu muốn biết **ai đã đọc địa chỉ đầy đủ, ai bị từ chối, ai thực hiện export và liệu tác vụ xóa có chạy đúng hay không**.

### 14.2. Quyết định cần ghi lại

| Hoạt động | Event minh họa | Thông tin cần | Không nên ghi mặc định |
| --- | --- | --- | --- |
| Nhân viên đọc địa chỉ cho đơn hỗ trợ được phân công. | SENSITIVE_DATA_READ | actor_ref, order_ref, purpose_ref, ALLOWED, thời điểm. | Địa chỉ, số điện thoại, nội dung ghi chú đầy đủ. |
| Nhân viên không có quyền cố xem một đơn. | ACCESS_DENIED | actor_ref, target_ref, reason_code, thời điểm. | Toàn bộ nội dung đối tượng bị từ chối. |
| Nhóm có quyền xuất báo cáo đã tổng hợp. | DATA_EXPORT_COMPLETED | export_ref, tập trường, số dòng, người nhận, phê duyệt. | File CSV hoặc bản gốc dữ liệu khách hàng. |
| Chính sách phân quyền thay đổi. | ACCESS_POLICY_CHANGED | actor_ref, policy_ref/version, outcome, approval_ref. | Secret của cấu hình hoặc khóa ký thật. |
| Job xóa dữ liệu giao nhận hết hạn. | RETENTION_JOB_COMPLETED | job_ref, scope, số bản ghi, outcome, exceptions_ref. | Nội dung hồ sơ vừa bị xóa. |

### 14.3. Lập bản ghi inventory cho audit data

~~~yaml
# Hồ sơ quản trị audit data minh họa; không tự cấu hình bảo mật.
asset_id: security.audit.delivery_access
asset_name: delivery_access_audit_events
category: audit_data
business_owner: order_operations
technical_custodian: security_logging_platform
purpose:
  - investigate_sensitive_data_access
  - verify_authorization_enforcement
  - demonstrate_approved_retention_actions
classification:
  proposed_label: confidential
  rationale: linkable_activity_history_and_sensitive_asset_references
  status: pending_approval_under_internal_policy
events:
  - SENSITIVE_DATA_READ
  - ACCESS_DENIED
  - DATA_EXPORT_COMPLETED
  - RETENTION_JOB_COMPLETED
allowed_fields:
  - event_id
  - event_type
  - occurred_at
  - recorded_at
  - actor_ref
  - target_ref
  - purpose_ref
  - outcome
  - correlation_id
excluded_content:
  - raw_passwords_and_tokens
  - customer_contact_details
  - full_request_or_response_body
storage:
  primary: controlled_audit_store
  copies:
    - approved_backup
access_policy_ref: approved_audit_investigation_access
retention_policy_ref: approved_audit_evidence_schedule
review_triggers:
  - new_audit_event_type
  - new_sensitive_data_field
  - new_external_recipient
  - access_policy_change
  - retention_change
verification:
  - audit_event_schema_test
  - unauthorized_audit_query_test
  - missing_or_duplicate_event_test
  - retention_and_restore_test
~~~

Nhãn Confidential trong ví dụ chỉ là **đề xuất cần thẩm định theo chính sách thật**. Một kho chứa thông tin nhạy cảm cao hơn hoặc có phạm vi tập trung đặc biệt rộng có thể cần bảo vệ mạnh hơn. Metadata là yêu cầu quản trị, không tự làm cho collector trở nên chống sửa hoặc chặn người không đúng quyền.

### 14.4. Kiểm tra định nghĩa thành công

Với event SENSITIVE_DATA_READ, phải thống nhất nó có nghĩa gì: **quyền được cho phép**, **dữ liệu đã được trả về** hay **người dùng đã xem trên giao diện**? Ba khái niệm không đồng nhất. API thành công trả dữ liệu không chứng minh người dùng đã đọc nội dung bằng mắt; audit không được tuyên bố nhiều hơn bằng chứng kỹ thuật có thể hỗ trợ.

Tương tự, DATA_EXPORT_COMPLETED phải có điều kiện rõ: file đã tạo, đã bàn giao hay đã được tải về? Định nghĩa trạng thái phải nhất quán giữa producer, collector, công cụ điều tra và người đọc báo cáo.

## 15. Kiểm chứng chất lượng audit data

| Mục tiêu | Phép kiểm thử | Kết quả cần đối chiếu |
| --- | --- | --- |
| **Đủ sự kiện quan trọng** | Gây ra hành động được phép, bị từ chối, lỗi và thay đổi quyền bằng dữ liệu giả. | Event type, actor, target, thời điểm, outcome đúng định nghĩa. |
| **Không mất event sau commit** | Giả lập collector không sẵn sàng khi nghiệp vụ hoàn tất. | Cơ chế outbox/buffer/retry và bằng chứng ghi nhận phù hợp. |
| **Không tạo bằng chứng sai** | Cố tình làm transaction nghiệp vụ rollback. | Không có event “đã hoàn tất” không tương ứng; có sự kiện thất bại nếu yêu cầu. |
| **Xử lý trùng và trễ** | Gửi lại cùng event ID, tạo event đến sai thứ tự. | Quy tắc dedup/idempotency và timestamp nhất quán với thiết kế. |
| **Tối thiểu hóa dữ liệu** | Dùng trường thử chứa chuỗi đánh dấu giả trong request. | Audit không chứa chuỗi bị cấm hoặc payload gốc. |
| **Hạn chế quyền xem** | Dùng tài khoản không có vai trò điều tra truy vấn kho audit. | Truy cập bị từ chối; không lộ dữ liệu qua export, API, search. |
| **Phân tách tenant** | Tài khoản thuộc tenant A truy vấn target tenant B. | Không xem được sự kiện khác tenant; không lộ metadata vượt quyền. |
| **Bảo vệ tính toàn vẹn** | Kiểm tra quyền sửa/xóa audit, quy trình thay đổi cấu hình. | Không sửa trái phép; hành động quản trị có dấu vết/bằng chứng. |
| **Retention và xóa** | Dùng sự kiện giả quá hạn, có và không có ngoại lệ đã duyệt. | Xử lý theo lịch, ngoại lệ được ghi, không giữ bản sao không rõ lý do. |
| **Backup và restore** | Phục hồi môi trường kiểm thử có dữ liệu giả theo kịch bản. | Quyền và lịch xử lý sau restore vẫn đúng chính sách. |

Đánh giá chất lượng audit nên gồm **độ bao phủ các sự kiện trọng yếu, tỷ lệ lỗi pipeline, độ trễ thu thập, số event không hợp lệ, tỷ lệ sự kiện thiếu metadata, số truy vấn/exports trái quyền và tỷ lệ xử lý retention thành công**. Không nên chỉ đo tổng số dòng log, vì nhiều log hơn có thể đồng nghĩa với việc thu thập dữ liệu thừa.

### Những điểm cần kiểm tra ngoài luồng chính

- Thay đổi cấu hình logging có được quản lý và ghi dấu không?
- Job xử lý hàng loạt có tạo audit với phạm vi hợp lý mà không gây trùng vô hạn không?
- Audit của hoạt động quản trị kho audit có được bảo vệ và kiểm soát vòng đời riêng không?
- Có nguy cơ dữ liệu nhạy cảm đi vào thông báo lỗi của collector hoặc dead-letter queue không?
- Sự kiện xuất dữ liệu có mô tả người nhận thực và phạm vi đầu ra không?
- Khi một trường mới được thêm vào audit schema, có rà soát impact và minimization không?

## 16. Anti-pattern: các lỗi thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng khắc phục |
| --- | --- | --- |
| Ghi toàn bộ request/response để “có đủ bằng chứng”. | Nhân bản dữ liệu cá nhân và secret, mở rộng bề mặt lộ lọt. | Dùng event có schema, ID tham chiếu, loại hành động và kết quả. |
| Coi audit là log debug thông thường. | Log có thể bị xoay vòng, tắt, thiếu sự kiện hoặc thiếu quyền bảo vệ. | Xác định use case, độ bao phủ, cơ chế lưu và kiểm chứng riêng. |
| Mọi người quản trị đều được sửa audit. | Người liên quan sự cố có thể xóa/sửa dấu vết. | Tách nhiệm vụ, hạn chế quyền và theo dõi thao tác quản trị. |
| Có hash nên khẳng định audit không thể giả mạo. | Hash không chứng minh sự kiện đầy đủ hoặc nguồn/thời gian đáng tin. | Kết hợp nguồn xác thực, kiểm tra toàn vẹn, đồng hồ và đối chiếu. |
| Ghi sự kiện thành công trước khi transaction hoàn tất. | Audit có thể mô tả sai trạng thái nghiệp vụ. | Thiết kế điểm phát event, commit/outbox và điều kiện kết quả rõ. |
| Xem correlation ID là quyền truy cập. | Người biết ID có thể bị cấp xem thông tin không thuộc phạm vi. | Authorization độc lập theo danh tính, đối tượng và mục đích. |
| Giữ audit mãi mãi. | Tích lũy lịch sử hành vi, tăng phạm vi ảnh hưởng và vi phạm chính sách. | Lịch retention theo mục đích/nghĩa vụ, xử lý hết hạn có bằng chứng. |
| Xóa tất cả audit khi xóa hồ sơ nghiệp vụ. | Có thể làm mất dấu vết cần thiết theo nghĩa vụ đã duyệt. | Đánh giá riêng căn cứ và lịch giữ cho bằng chứng tối thiểu. |
| Dùng audit cho mục đích phân tích mới tùy ý. | Vượt mục đích, làm lộ lịch sử hoạt động của cá nhân. | Thẩm định use case mới và kiểm soát quyền, dữ liệu chia sẻ. |
| Copy audit sản xuất sang staging. | Làm lộ hành vi, tài sản, quyền và thông tin có thể liên kết. | Sinh fixture giả, giới hạn quyền và retention của test. |
| Chỉ phân loại từng dòng event. | Tập lịch sử liên kết có thể tiết lộ nhiều hơn một dòng. | Đánh giá aggregate impact và nhãn ở cấp kho/đầu ra. |
| Chỉ quan tâm kho chính. | Bản sao ở queue, export, backup và log pipeline vẫn tồn tại. | Đưa toàn bộ luồng và bản sao vào data map. |

## 17. Bài tập thực hành: thiết kế audit cho ứng dụng đặt lịch

**Bối cảnh.** Ứng dụng đặt lịch lưu mã lịch, tên, số điện thoại, thời gian, địa điểm, ghi chú tự do và trạng thái. Nhân viên có thể xem lịch thuộc bộ phận được phân công, thay đổi lịch và xuất báo cáo tổng số lịch theo ngày. Nhóm bảo mật muốn điều tra việc xem hồ sơ trái quyền; nhóm vận hành cần sửa lỗi; hệ thống có backup và môi trường staging.

**Đề nghị ban đầu:** ghi mọi request body vào một bảng audit, cấp toàn bộ kỹ sư quyền đọc bảng, sao chép bảng sang staging và không bao giờ xóa log để “đảm bảo truy vết”.

### Yêu cầu

1. Xác định **ít nhất năm loại sự kiện** phục vụ trách nhiệm giải trình, phân biệt chúng với log chẩn đoán.
2. Thiết kế schema một sự kiện **lượt xem dữ liệu nhạy cảm bị từ chối**, không sao chép tên, số điện thoại và ghi chú của người dùng.
3. Chọn metadata cho event **cập nhật lịch thành công**, giải thích cách xác nhận event khớp kết quả transaction.
4. Đánh giá aggregate impact khi kho audit chứa toàn bộ lịch sử truy cập qua nhiều bộ phận.
5. Xây sơ đồ data map cho producer, collector, store, investigator, backup, staging và retention job.
6. Đề xuất quyền của security investigator, kỹ sư phát triển, custodian và chủ dữ liệu.
7. Phân biệt lịch giữ của audit điều tra, debug log và dữ liệu nghiệp vụ; giải thích trường hợp bằng chứng vẫn cần giữ sau khi hồ sơ bị xóa.
8. Viết **năm phép kiểm thử** về đủ sự kiện, không lộ dữ liệu thừa, quyền truy vấn, tính toàn vẹn và retention.

### Gợi ý giải

Các sự kiện có thể gồm **SENSITIVE_DATA_READ, ACCESS_DENIED, APPOINTMENT_UPDATED, DATA_EXPORT_REQUESTED/COMPLETED, ACCESS_POLICY_CHANGED, RETENTION_JOB_COMPLETED**. Event bị từ chối chỉ cần actor_ref, target_ref nếu được phép dùng để điều tra, event_type, reason_code, occurred_at, outcome và correlation_id. Không nên ghi nội dung hồ sơ bị từ chối.

Với việc cập nhật lịch, audit phải phân biệt **đã gửi yêu cầu**, **được cho phép** và **cập nhật đã commit**. Cần cơ chế đảm bảo bản ghi kiểm toán phản ánh đúng kết quả ở giới hạn giao dịch thiết kế. Kho audit lâu năm có thể liên kết nhân sự với hồ sơ, thời gian và hoạt động; phân loại phải xét toàn tập và chỉ cho vai trò điều tra truy cập theo vụ việc.

Để thử nghiệm, dùng dữ liệu giả gồm các mã đối tượng và chuỗi đánh dấu không nhạy cảm. Các phép thử quan trọng gồm từ chối truy cập đúng quyền; không chứa ghi chú trong event; không mất event khi collector ngắt kết nối; không thể sửa lịch sử audit tùy tiện; và xử lý sự kiện hết hạn đúng lịch được phê duyệt.

## 18. Checklist đưa audit data vào chính sách bảo vệ

1. **Có mục đích rõ không?** Mỗi nhóm sự kiện dùng để điều tra, kiểm chứng hoặc đáp ứng yêu cầu nào?
2. **Sự kiện nào thật sự cần ghi?** Có tránh ghi toàn bộ payload hoặc telemetry không phục vụ kiểm toán?
3. **Metadata đủ để đối chiếu không?** Actor, action, target, timestamp, outcome, purpose và correlation có được xác định khi cần?
4. **Event phản ánh trạng thái thật không?** Có phân biệt requested, authorized, completed, failed và rollback?
5. **Có bản sao dữ liệu nhạy cảm không?** Secret, địa chỉ, ghi chú, request body có lọt vào audit hoặc pipeline không?
6. **Nhãn có xét nội dung và tập lịch sử không?** Có đánh giá khả năng liên kết/aggregate impact?
7. **Quyền đọc, sửa, export đã được kiểm soát chưa?** Có tách nhiệm vụ và kiểm toán người truy cập kho audit?
8. **Tính toàn vẹn và thứ tự được xử lý thế nào?** Có cơ chế đối phó event trùng, trễ, thiếu hoặc giả mạo?
9. **Luồng và bản sao đã được kiểm kê chưa?** Có queue, buffer, log, backup, test, file xuất và đối tác?
10. **Retention/xóa có căn cứ và thực thi không?** Có lịch, chủ trách nhiệm, xử lý ngoại lệ và dữ liệu sau restore?
11. **Kiểm thử bằng dữ liệu giả chưa?** Có kiểm tra cả thành công, từ chối, lỗi, rollback, dữ liệu thừa và quyền trái phép?
12. **Ai cập nhật chính sách?** Khi thêm event mới, mở rộng mục đích, đổi bên nhận hoặc tăng quy mô kho, có rà soát lại không?

**Audit data không chỉ là “log để điều tra” mà là một nhóm dữ liệu có mục đích, nhãn và vòng đời riêng.** Thiết kế tốt cần cân bằng hai mục tiêu: **đủ bằng chứng để giải trình hành động quan trọng** và **không tích lũy dữ liệu nghiệp vụ/định danh ngoài nhu cầu**. Khi schema sự kiện, quyền truy cập, tính toàn vẹn, data map, retention và phép kiểm tra được quản lý rõ, audit data góp phần bảo vệ hệ thống mà không tự trở thành một nguồn rò rỉ mới.
