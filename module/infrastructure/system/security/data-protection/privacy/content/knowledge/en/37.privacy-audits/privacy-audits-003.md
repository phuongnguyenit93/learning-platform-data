# Đối chiếu data inventory với mã nguồn

Một bản **data inventory** (danh mục dữ liệu) có thể ghi rằng ứng dụng chỉ thu thập email để xác nhận đặt lịch và lưu trong 30 ngày. Nhưng mã nguồn có thể đang tự gửi số điện thoại, địa chỉ IP và nội dung ghi chú vào hệ thống analytics, lưu nguyên request body trong log, hoặc sao chép thông tin vào bảng dự phòng không có thời hạn xóa. Ngược lại, danh mục có thể liệt kê một trường đã bị loại bỏ khỏi sản phẩm từ lâu nhưng chưa được cập nhật. Cả hai trường hợp đều khiến tổ chức đánh giá sai phạm vi dữ liệu cá nhân mình đang xử lý.

**Đối chiếu data inventory với mã nguồn** là hoạt động kiểm toán có hệ thống nhằm kiểm tra xem thông tin đã khai báo về **dữ liệu, mục đích, nơi xử lý, bên nhận, quyền truy cập và thời hạn lưu** có khớp với thiết kế và hành vi triển khai hay không. Đây là một phần của chương **Đánh giá và audit**, thuộc module **SECURITY_DATA_PROTECTION_PRIVACY**. Hoạt động này giúp thực hiện **Privacy by Design**, giảm thu thập, minh bạch, quản lý chia sẻ, lưu giữ/xóa, hỗ trợ quyền của chủ thể dữ liệu và phát hiện khi nào cần đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

- Hiểu sự khác nhau giữa **data inventory**, sơ đồ luồng dữ liệu, cấu trúc lưu trữ, khai báo trong mã và bằng chứng vận hành.
- Lập bản đồ từ **mục đích xử lý → loại dữ liệu → trường kỹ thuật → nguồn → nơi lưu → consumer → thời hạn → chủ sở hữu**.
- Thực hiện đối chiếu **hai chiều**: bắt đầu từ inventory để tìm bằng chứng trong hệ thống và bắt đầu từ mã để phát hiện những xử lý chưa được khai báo.
- Phân loại chênh lệch như **dữ liệu không có trong inventory**, **field vượt mục đích**, **đường chia sẻ bị bỏ sót** hoặc **retention chỉ có trên giấy**.
- Xây dựng phép thử với dữ liệu giả, quy tắc kiểm tra hợp đồng và cổng rà soát thay đổi trong CI/CD.
- Viết kết quả audit có chứng cứ, giới hạn của kết luận và kế hoạch khắc phục có thể kiểm chứng.

## 1. Data inventory là gì, và nó không phải là gì?

**Data inventory** là một danh mục có cấu trúc mô tả các tập dữ liệu hoặc hoạt động xử lý mà tổ chức quản lý. Nó thường trả lời các câu hỏi: tổ chức xử lý **dữ liệu gì**, **của ai**, **vì sao**, **từ đâu**, **ở đâu**, **cho ai**, **bao lâu** và **ai chịu trách nhiệm**.

Trong thực hành, inventory có thể có cấp độ **hoạt động xử lý** (ví dụ: “xác nhận lịch hẹn”), **dataset** (“appointments”), **field** (“contact_email”) và **dòng dữ liệu** (“đến nhà cung cấp gửi email”). Một inventory quá tổng quát như “thông tin khách hàng được lưu trong hệ thống” khó dùng để xác minh bằng mã nguồn.

| Tài liệu/nguồn | Câu hỏi trả lời tốt | Giới hạn |
| --- | --- | --- |
| **Data inventory / record of processing** | Loại dữ liệu, mục đích, chủ thể, bên nhận, lưu giữ, owner | Có thể lỗi thời hoặc mô tả quá rộng |
| **Sơ đồ luồng dữ liệu** | Thông tin di chuyển từ đâu đến đâu, qua ranh giới nào | Thường không thể hiện mọi field hoặc hành vi lúc lỗi |
| **Schema cơ sở dữ liệu/ORM** | Hệ thống có khả năng lưu những cột nào | Có cột không được dùng; có dữ liệu ở cache, log, file không có schema |
| **API/event contract** | Dữ liệu theo thiết kế được gửi/nhận qua giao diện nào | Consumer có thể xử lý thêm; payload thực có thể khác contract |
| **Mã nguồn và cấu hình** | Thành phần nào tạo/đọc/chuyển dữ liệu; các flag và tuyến xử lý | Nhánh động hoặc thư viện ngoài có thể không lộ rõ qua tìm kiếm tĩnh |
| **Quan sát runtime/audit log** | Dữ liệu nào đã đi qua đường thử ở cấu hình xác định | Không chứng minh mọi nhánh, mọi phiên bản hoặc mọi người dùng đều giống nhau |
| **Hợp đồng, chính sách và DPIA** | Trách nhiệm, điều kiện chia sẻ và rủi ro đã đánh giá | Không tự chứng minh việc thực thi trong mã |

Một kết luận audit có chất lượng cần nối **khai báo với bằng chứng kỹ thuật và hoạt động thực tế**. “Không tìm thấy trong mã” chưa có nghĩa một loại dữ liệu không được xử lý; dữ liệu có thể nằm trong dịch vụ SaaS, pipeline riêng hoặc cấu hình triển khai. Tương tự, “có cột trong schema” chưa đủ chứng minh có bản ghi cá nhân đang được lưu ở đó.

### Bốn trạng thái cần phân biệt

1. **Khai báo và thực tế phù hợp:** inventory nói email dùng để gửi xác nhận; hợp đồng, log đã kiểm soát và bài test phù hợp với mô tả.
2. **Thực tế có, inventory thiếu:** SDK gửi device ID hoặc log ghi raw body nhưng danh mục không có mục đích và bên nhận tương ứng.
3. **Inventory có, thực tế chưa tìm thấy:** một luồng xử lý đã ngừng, không còn triển khai hoặc chưa được bao phủ bởi phép kiểm tra.
4. **Có khai báo nhưng khác chi tiết:** danh mục ghi vùng địa lý cấp tỉnh trong khi mã gửi tọa độ GPS, hoặc ghi thời hạn 30 ngày nhưng job xóa không chạy.

Không được tự xếp trạng thái (3) là “không tồn tại” khi chưa kiểm tra đủ phiên bản, môi trường và các đường xử lý.

## 2. Một bản ghi inventory đủ tốt cho việc đối chiếu

Để so khớp với mã, inventory cần các khóa và mô tả có thể truy vết. Tùy tổ chức, một bản ghi có thể là một field thuộc một mục đích hoặc một nhóm trường có cùng cách xử lý.

| Thuộc tính inventory | Ví dụ giả lập | Cần đối chiếu với |
| --- | --- | --- |
| Mã mục đích xử lý | BOOKING_CONFIRMATION | Tài liệu yêu cầu, endpoint, job và consumer |
| Tên dữ liệu nghiệp vụ | Email nhận xác nhận | Tên trường contact_email, alias, mapping |
| Chủ thể dữ liệu | Người đặt lịch | Quyền truy cập và mô hình tài khoản |
| Nguồn thu | Biểu mẫu đặt lịch | Form, API request, SDK, import |
| Mức phân loại | Dữ liệu cá nhân | Metadata và quy tắc kiểm soát field |
| Độ chính xác/tần suất | Một email cho một lịch được xác nhận | Payload, lịch gửi, telemetry |
| Nơi xử lý/lưu | Booking DB, notification queue | ORM, migrations, broker, storage, config |
| Bên nhận và vai trò | Dịch vụ gửi email được phê duyệt | API client, webhook, hợp đồng/địa chỉ đích |
| Mục đích phụ/analytics | Không chuyển email sang analytics | Tracking plan, event serializer, runtime |
| Thời hạn/điều kiện xóa | 30 ngày trong ví dụ học tập | TTL, scheduled job, backup policy, kết quả test |
| Căn cứ và thông tin minh bạch | Theo hồ sơ đánh giá hiện hành | Quy trình privacy và nội dung hiển thị cho người dùng |
| Owner và phiên bản | Booking team, bản kiểm kê v3 | CODEOWNERS, người duyệt thay đổi, lịch sử cập nhật |

**Ví dụ YAML của một bản ghi inventory giả lập:**

~~~yaml
inventory_id: INV-BOOKING-EMAIL-001
purpose_id: BOOKING_CONFIRMATION
data_subject: booking_user
business_field: confirmation_email
technical_fields:
  - booking.contact_email
  - notification.recipient_email
source: booking_form
processing:
  - booking_api
  - email_notification_worker
storage:
  - booking_database
  - notification_queue
recipients:
  - approved_email_provider
prohibited_for:
  - product_analytics
retention:
  example_policy: 30_days
  actual_policy_must_be_verified: true
owner: booking_team
classification: personal_data
~~~

Đây là **mẫu minh họa**, không phải cấu hình vận hành thật và **30 ngày không phải thời hạn chung được pháp luật quy định**. Những giá trị như “approved_email_provider” phải được thay bằng định danh nhà cung cấp và điều kiện thực tế trong hồ sơ nội bộ. Nếu cùng một email được dùng cho hỗ trợ khách hàng hoặc chống gian lận theo mục đích khác, không nên gộp vào cùng một mục đích mà không phân tách rõ phạm vi.

## 3. Đừng chỉ đối chiếu tên cột: hãy rà soát toàn bộ bề mặt mã

Một field có thể mang nhiều tên qua các lớp. Trường “số điện thoại” có thể là phone trong UI, contactNumber trong API, customer_msisdn trong database và receiver trong sự kiện gửi SMS. Ngược lại, một trường tên metadata hoặc properties có thể chứa gần như bất kỳ thông tin nào.

| Bề mặt cần xem xét | Ví dụ dấu vết trong dự án | Nguy cơ nếu bị bỏ qua |
| --- | --- | --- |
| **UI/form/mobile** | Input, auto-fill, permission camera/location, local storage | Thu thập ngay cả khi chưa gửi form hoặc thu từ thiết bị ngoài chức năng |
| **Request/response API** | Route handler, DTO, serializer, validation, GraphQL resolver | Over-posting, trả nhiều trường hơn quyền cho phép |
| **Domain model/ORM** | Field, relation, mapper, computed property | Ẩn dữ liệu trong trường chung hoặc sao chép qua mapping |
| **Database/migrations** | CREATE/ALTER TABLE, triggers, stored procedure | Bản sao cũ hoặc cột chưa có trong danh mục |
| **Event và message** | Producer, schema registry, topic, queue, DLQ, webhook | Fan-out PII đến consumer không có mục đích |
| **Batch/data pipeline** | ETL, ELT, data warehouse, notebook, scheduled job | Đưa raw dataset vào kho phân tích hoặc nhân bản không giới hạn |
| **Logging/observability** | Logger, tracing attributes, crash report, metric labels | Ghi payload, token, IP hoặc ghi chú riêng tư |
| **SDK/third-party** | Analytics, ads, chat, email, push, AI service | Tự thu thập thêm trường hoặc gửi tới bên nhận chưa đăng ký |
| **Cache/tệp/export** | Redis, blob storage, CSV, PDF, download | Tồn tại bản sao ngoài database hoặc vượt phạm vi quyền |
| **Infrastructure/config** | IaC, secret/config, broker ACL, object storage, TTL | Quyền chia sẻ hoặc retention thực tế khác thiết kế |
| **Backup/khôi phục** | Snapshot, retention config, restore playbook | Dữ liệu đã xóa có thể xuất hiện lại sau restore |
| **Test fixtures và debug data** | Data seed, sample payload, test log | Dữ liệu thật vô tình được sao chép sang môi trường ít bảo vệ |

**Phạm vi kiểm tra không kết thúc ở repository hiện tại.** Dịch vụ được thuê ngoài, cấu hình trên console, hệ thống legacy, notebook cá nhân và những tuyến server-side không nằm trong mã ứng dụng đều có thể xử lý dữ liệu. Kết quả phải ghi rõ đâu là nguồn đã xem, đâu là **dependency chưa xác minh**.

## 4. Lập sơ đồ dữ liệu để truy vết từ trường tới người nhận

Trước khi chạy tìm kiếm tên field, hãy xác định luồng xử lý chính và các nhánh có thể tạo bản sao:

~~~mermaid
flowchart LR
    A[Biểu mẫu đặt lịch] --> B[Booking API]
    B --> C[(Booking DB)]
    B --> D[Notification event]
    D --> E[Email worker]
    E --> F[Nhà cung cấp email]
    B --> G[Log / tracing]
    B --> H[Analytics event]
    C --> I[Backup / export]
    H --> J[Kho phân tích]
~~~

Đặt cùng một câu hỏi ở từng mũi tên: **dữ liệu nào đi qua, vì mục đích gì, ai được phép nhận và được giữ bao lâu?**

Một bảng truy vết có thể có dạng:

| Mã luồng | Nguồn → đích | Field/kết quả được phép | Bằng chứng dự kiến |
| --- | --- | --- | --- |
| FLOW-01 | Form → Booking API | contact_email khi chọn email | Frontend mapping, API schema, network test |
| FLOW-02 | Booking API → Booking DB | Thông tin lịch cần để xử lý | ORM, migrations, bản ghi test |
| FLOW-03 | Booking API → Email worker | Email và mã thông báo tối thiểu | Producer, message schema, DLQ |
| FLOW-04 | Email worker → Provider | Email nhận và nội dung cần thiết | Client config, hợp đồng, request giả |
| FLOW-05 | Booking API → Analytics | Chỉ số theo mục đích đã duyệt, không có email | Tracking plan, event schema, runtime |
| FLOW-06 | Booking DB → Backup | Dữ liệu theo chính sách lưu giữ được phê duyệt | Backup config, restore test, lịch hết hạn |

Luồng FLOW-05 được đưa vào **để phát hiện sai lệch** dù inventory có thể ghi “không chuyển email cho analytics”. Audit không chỉ tìm nơi đã khai báo có dữ liệu, mà còn xác minh **nơi tuyệt đối không được có trường đó**.

## 5. Chuẩn bị audit: phạm vi, phiên bản và bằng chứng

Một kết luận như “inventory đã khớp mã nguồn” sẽ khó có ý nghĩa nếu không rõ đối chiếu với **bản code nào, triển khai ở đâu và vào thời điểm nào**.

Ghi phạm vi trước khi thực hiện:

1. **Dịch vụ và chức năng:** ví dụ đặt lịch, thông báo, báo cáo; không ngầm coi toàn bộ tổ chức đã được bao phủ.
2. **Phiên bản:** commit/release, nhánh, schema version, cấu hình bật/tắt feature flag.
3. **Môi trường:** staging, môi trường kiểm thử hoặc production được phép quan sát; khác biệt config giữa môi trường phải ghi nhận.
4. **Thời điểm ảnh chụp:** ngày lấy inventory, ngày xem code, tình trạng các migration/deployment.
5. **Đối tác và hạ tầng:** thành phần thuộc quyền kiểm soát, điểm cần tài liệu/xác nhận từ bên thứ ba.
6. **Ranh giới quyền truy cập:** ai được đọc code, sơ đồ, log hoặc metadata; đâu là kho bằng chứng hạn chế quyền.
7. **Dữ liệu thử:** chỉ dùng fixture giả lập/canary nếu có thể; không chép hồ sơ thật vào ticket hoặc notebook.
8. **Tiêu chí chấp nhận:** thế nào là đối chiếu đủ, thế nào được đánh dấu cần xác minh tiếp.

**Quy tắc an toàn:** audit danh mục dữ liệu thông thường là hoạt động **đọc và kiểm chứng có kiểm soát**. Không dùng thao tác truy vấn hàng loạt, xuất dữ liệu thật hoặc thay quyền production chỉ để xác nhận một field có tồn tại. Nếu cần kiểm chứng hành vi thật, dùng quyền và kịch bản thử đã được phê duyệt, giới hạn dữ liệu và lưu chứng cứ tối thiểu.

## 6. Quy trình đối chiếu hai chiều

Chỉ bắt đầu từ inventory có nguy cơ **bỏ sót luồng xử lý chưa khai báo**. Chỉ bắt đầu từ code lại dễ tạo danh sách field vô ngữ cảnh. Vì thế, nên kiểm tra **hai chiều và hợp nhất kết quả**.

### Chiều A: từ inventory đến mã nguồn

1. Chọn một mục đích hoặc dataset từ inventory.
2. Xác định tên trường nghiệp vụ, alias, biến thể tên và thành phần dự kiến xử lý.
3. Tìm điểm tạo dữ liệu: form, thiết bị, API, import, job hoặc bên thứ ba.
4. Theo các phép biến đổi, serializer, mapping và ranh giới qua network/queue/storage.
5. Kiểm tra nơi lưu, bên nhận và chính sách xóa theo inventory.
6. Tìm bằng chứng test hoặc runtime chứng minh hành vi ở môi trường tương ứng.
7. Ghi **Matched / Mismatch / Not observed / Not verified**, không suy đoán khi thiếu quyền hoặc phạm vi.

### Chiều B: từ mã nguồn đến inventory

1. Liệt kê các điểm **thu thập và phát sinh dữ liệu**: endpoint, form, permission, log, event, SDK, export, ETL.
2. Lập danh sách trường, giá trị có thể định danh và ID ổn định, kể cả nội dung trong metadata hoặc free text.
3. Nhận diện nơi dữ liệu được chuyển, lưu, sao chép, suy luận và bên được cấp quyền.
4. Với mỗi hành vi xử lý, tìm bản ghi inventory mô tả **mục đích, nguồn, người nhận, thời hạn**.
5. Nếu thiếu bản ghi hoặc mô tả chưa đủ, tạo phát hiện và giao owner xác minh.
6. Nếu code cũ không còn chạy, yêu cầu bằng chứng về feature flag, đường gọi, artifact triển khai hoặc lịch sử migration thay vì tự xóa inventory.

~~~mermaid
flowchart TD
    A[Chụp phiên bản inventory và hệ thống] --> B[Truy ngược: inventory đến mã]
    A --> C[Truy xuôi: mã đến inventory]
    B --> D[Ma trận luồng và bằng chứng]
    C --> D
    D --> E{Mục đích, field, receiver, retention có khớp?}
    E -- Có bằng chứng --> F[Matched trong phạm vi kiểm tra]
    E -- Có chênh lệch --> G[Ghi finding, đánh giá rủi ro]
    E -- Thiếu bằng chứng --> H[Not verified / yêu cầu xác minh]
    G --> I[Sửa mã hoặc cập nhật inventory theo thực tế được phép]
    H --> J[Bổ sung nguồn chứng cứ]
    I --> K[Kiểm thử lại và ghi dấu vết phê duyệt]
    J --> D
~~~

**Không tự “làm đẹp” inventory bằng cách thêm mọi trường phát hiện từ code**. Một trường đang được thu thập ngoài mục đích có thể là lỗi cần **xóa khỏi luồng xử lý**, không phải hoạt động được hợp pháp hóa chỉ nhờ cập nhật danh mục.

## 7. Ghép field qua nhiều lớp mà không nhầm lẫn

Đối chiếu theo **tên giống nhau** là bước đầu, không phải kết luận. Ví dụ:

~~~text
UI:               notificationEmail
API request:      contact.email
Domain model:     bookingContact
Database:         appointments.contact_email
Event:            recipient
Provider payload: to_address
~~~

Năm tên có thể chỉ về cùng một thông tin cá nhân. Ngược lại, một tên email trong dịch vụ nội bộ có thể là email nhân viên, không phải email khách hàng; cần kiểm tra **nguồn và chủ thể dữ liệu**.

Để ghép đúng, bổ sung:

- **Đường biến đổi:** hàm mapping, DTO/serializer, SQL SELECT/INSERT, job ETL hoặc event consumer.
- **Ngữ nghĩa:** trường phục vụ giao tiếp, xác thực, chống gian lận hay marketing?
- **Nguồn:** từ người dùng, dữ liệu nhập bởi người giám hộ, thiết bị, bộ xử lý khác hay suy luận.
- **Định danh có thể liên kết:** user_id, session_id, phone hash, IP hoặc device_id có thể là dữ liệu cá nhân tùy bối cảnh.
- **Độ chi tiết:** date_of_birth khác age_band; GPS chính xác khác khu vực được chọn.
- **Khả năng lưu và truy cập:** cùng trường có thể nằm ở queue tạm, bảng lâu dài hoặc bản xuất công khai.

Các trường **raw_payload**, **json_blob**, **extra**, **attributes**, **context**, **metadata** và **notes** cần kiểm tra cẩn thận vì tên trường không chỉ ra loại dữ liệu bên trong. Có thể phải xem schema của phần lồng nhau, nơi tạo JSON hoặc mẫu canary có kiểm soát.

## 8. Tình huống thực hành: inventory nói ít hơn code đang xử lý

Giả sử một ứng dụng đặt lịch có bản ghi inventory:

| Mục đích | Dữ liệu đã khai báo | Bên nhận | Thời hạn |
| --- | --- | --- | --- |
| Xác nhận lịch qua email | email, mã lịch | Email worker và provider được duyệt | Theo chính sách ví dụ: 30 ngày |
| Báo cáo vận hành | Số lượt đặt lịch theo dịch vụ/ngày | Hệ thống báo cáo nội bộ | Theo chính sách thống kê |

Khi audit, nhóm tìm thấy hàm tạo bản ghi giả định:

~~~python
def booking_created_event(booking: dict) -> dict:
    # Ví dụ minh họa dữ liệu bị đưa thừa vào sự kiện.
    return {
        "event_type": "BookingCreated",
        "booking_id": booking["id"],
        "email": booking["contact_email"],
        "phone": booking.get("contact_phone"),
        "birth_date": booking.get("date_of_birth"),
        "precise_location": booking.get("device_location"),
        "user_note": booking.get("private_note"),
    }
~~~

Nếu sự kiện đi vào một topic mà analytics và email worker đều subscribe, **đường analytics có thể nhận thêm dữ liệu không cần cho việc đếm lịch**, và inventory bỏ sót nhiều field, bên nhận, mục đích và rủi ro. Việc dữ liệu bị mã hóa khi truyền không giải quyết câu hỏi **vì sao analytics được nhận và dùng trường đó**.

### Phân tích từng chênh lệch

| Phát hiện | Bằng chứng kỹ thuật cần lấy | Hướng xử lý |
| --- | --- | --- |
| Event có phone, birth_date và precise_location | Producer mapping, schema, event thử | Hỏi mục đích và bỏ field nếu không cần; không mặc định thêm vào inventory |
| Analytics subscribe topic chung | Cấu hình quyền consumer, code handler, event/test | Tách topic, giới hạn quyền và gửi chỉ số tối thiểu |
| Thông tin ghi chú tự do được sao chép | Nguồn private_note và mapping xuống queue/log | Chặn tại producer hoặc áp dụng hợp đồng theo mục đích |
| Thời hạn 30 ngày chỉ là khai báo | TTL/job xóa, backup, kết quả test theo chính sách | Bổ sung thực thi retention, đối soát bản sao và ghi ngoại lệ hợp lệ |
| Provider email có thể ghi request | Client config, điều khoản xử lý, xác nhận provider | Kiểm soát dữ liệu gửi, quyền và lưu giữ ở bên nhận |

**Điều không được làm:** công bố kết luận “đã rò rỉ dữ liệu người dùng” chỉ từ việc thấy mã nguồn có các field. Cần xác minh đường gọi có được triển khai/kích hoạt không, consumer nhận gì và có dữ liệu cá nhân thật đi qua không. Nhưng dấu hiệu trong code vẫn là một **phát hiện cần điều tra**.

## 9. Tìm kiếm tĩnh: hữu ích để tạo danh sách nghi vấn, không đủ để xác nhận

Một auditor có thể tìm kiếm từ khóa trong repository đã được cấp quyền, ví dụ tên field nhạy cảm, hàm publish, API client, SDK, log và retention job.

### 9.1. Lệnh tìm kiếm tham khảo

~~~bash
# Chạy trong repository được phép kiểm tra; chỉ tìm vị trí code.
# Tên field là ví dụ; không dùng để suy ra toàn bộ luồng dữ liệu.
rg -n "email|phone|date_of_birth|device_id|gps|location" src
rg -n "publish|send_event|track|analytics|webhook|logger" src
rg -n "delete|expire|ttl|retention|purge|cleanup" src
rg -n "export|csv|backup|snapshot|upload" src
~~~

Không cần đọc hoặc in dữ liệu thật để tìm những **điểm xử lý trong mã**. Những chuỗi khớp có thể đến từ comment, tài liệu, test, từ ngữ không liên quan hoặc đoạn code không được triển khai.

### 9.2. Những điều grep thường bỏ sót

- Trường được đổi tên qua mapping, alias và code generation.
- Dữ liệu được truyền dưới dạng object nguyên khối, JSON động hoặc binary.
- ORM tự động serialize các thuộc tính hoặc service nhận field do thư viện tạo ra.
- Cấu hình SDK trong console hoặc qua remote configuration.
- SQL động, stored procedure, trigger và script chạy ngoài repository.
- Event đi qua hàng đợi và consumer thuộc một repository khác.
- Dữ liệu do model tạo ra, chẳng hạn nhãn hành vi hoặc embedding có thể liên kết.
- Luồng được bật bằng feature flag, theo quốc gia/vai trò hoặc trong nhánh lỗi.

Vì thế, kết quả tìm kiếm tĩnh nên là **đầu vào cho truy vết**, kết hợp kiểm tra schema, cấu hình triển khai, quyền và một số thử nghiệm có kiểm soát.

## 10. Kiểm tra hợp đồng bằng mã: field cho phép và field cấm

Đối với những luồng đã có hợp đồng rõ, có thể biến inventory thành **test assertion**. Ví dụ, sự kiện cho hệ thống báo cáo chỉ được phép chứa loại dịch vụ, mã trạng thái và ngày được tổng hợp ở mức phù hợp, không chứa email hoặc vị trí cá nhân.

~~~python
ALLOWED_REPORT_FIELDS = {
    "service_code",
    "booking_day",
    "completed_count",
}


def build_daily_booking_report(service_code: str, day: str, count: int) -> dict:
    if count < 0:
        raise ValueError("count must not be negative")
    return {
        "service_code": service_code,
        "booking_day": day,
        "completed_count": count,
    }


def test_report_contract_excludes_contact_and_location():
    result = build_daily_booking_report("CONSULT-DEMO", "2026-11-30", 18)
    assert set(result) == ALLOWED_REPORT_FIELDS
    assert not any(
        field in result
        for field in ("email", "phone", "birth_date", "precise_location")
    )


def test_report_contract_rejects_invalid_aggregate():
    try:
        build_daily_booking_report("CONSULT-DEMO", "2026-11-30", -1)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid count must be rejected")
~~~

Ví dụ là **mã Python minh họa** cho hợp đồng trường, không phải bằng chứng production. Kiểm thử thêm phải xác nhận:

1. Đường dữ liệu thực sự gọi hàm tạo report, không gửi raw booking trước khi tới hàm.
2. Dataset tổng hợp đủ nhóm để tránh suy luận về một người trong nhóm nhỏ.
3. Service, log, cache, queue và provider không nhận bản dữ liệu gốc ngoài mục đích.
4. Giá trị trong một field hợp lệ không bị lạm dụng để nhét thông tin cá nhân, chẳng hạn service_code chứa email.

### 10.1. Kiểm tra khác biệt giữa inventory và schema phát hành

Nếu một nhóm có registry machine-readable cho **các trường được phép publish** thì CI có thể kiểm tra:

~~~python
def find_contract_differences(
    declared_fields: set[str],
    published_fields: set[str],
) -> dict[str, set[str]]:
    return {
        "unlisted_in_inventory": published_fields - declared_fields,
        "declared_not_published": declared_fields - published_fields,
    }


def test_no_unlisted_fields_in_public_event():
    declared = {"event_id", "service_code", "booking_day"}
    published = {"event_id", "service_code", "booking_day", "phone"}
    differences = find_contract_differences(declared, published)
    assert differences["unlisted_in_inventory"] == set()
~~~

Test cuối **cố ý thất bại** vì published có phone chưa được khai báo. Đây là cách biểu diễn một cổng kiểm tra có thể tái hiện, không phải lỗi trong bài học. Trong dự án thật, test phải so sánh với **schema được build/publish từ pipeline thực tế** chứ không chỉ hai tập dữ liệu được nhập tay; đồng thời cần review ngữ nghĩa trước khi cho phép field mới.

### 10.2. Tránh nhầm kiểm tra schema với tuân thủ

Hai danh sách field giống nhau chỉ chứng minh **tên trường** khớp ở một ranh giới. Nó không chứng minh mọi hoạt động xử lý có căn cứ pháp lý, mọi mục đích được thông báo, dữ liệu đã được xóa đúng lịch hoặc consumer dùng dữ liệu đúng phạm vi. Những điều đó đòi hỏi **bằng chứng bổ sung**.

## 11. Kiểm chứng runtime bằng dữ liệu giả và canary

Mã nguồn cho biết những đường xử lý **có thể chạy**; kiểm chứng runtime cho thấy điều gì **thực sự xảy ra trong một tình huống được kiểm soát**.

Ví dụ, dùng tài khoản thử với các chuỗi giả:

~~~json
{
  "booking_id": "BOOK-DEMO-042",
  "contact_email": "privacy-audit-042@example.invalid",
  "contact_phone": "PHONE_CANARY_NOT_NEEDED",
  "private_note": "PRIVATE_NOTE_CANARY_042",
  "device_location": "GPS_CANARY_NOT_NEEDED"
}
~~~

Sau đó thực hiện một luồng đặt lịch **chỉ yêu cầu xác nhận bằng email** và kiểm tra:

| Điểm quan sát | Điều cần thấy | Điều cần không xuất hiện |
| --- | --- | --- |
| Request của client | Các field theo hợp đồng đặt lịch | Vị trí chính xác hoặc field không được yêu cầu |
| Database nghiệp vụ | Bản ghi cần cho xử lý lịch | Trường thừa không phục vụ mục đích đã khai báo |
| Email worker/provider | Email nhận xác nhận và nội dung tối thiểu | private_note, phone, GPS không phục vụ thông báo |
| Analytics event | Chỉ số được phê duyệt, ở độ hạt phù hợp | Email, phone, private_note, định danh cá nhân không cần |
| Log/tracing | Mã request, loại sự kiện, trạng thái phù hợp | Raw request body, token, canary nhạy cảm |
| Queue/DLQ | Message đúng schema, quyền và thời hạn | Trường vượt hợp đồng hoặc bản sao sống vô hạn |
| Export/báo cáo | Các cột và nhóm dữ liệu theo quyền của người nhận | Cột ẩn, sheet phụ hoặc metadata làm lộ PII |

**Không thấy canary trong một log chưa chứng minh dữ liệu không tồn tại ở nơi khác.** Có thể canary bị biến đổi, encoding, tokenization, gửi muộn theo batch hoặc chỉ xuất hiện trong nhánh lỗi khác. Ghi rõ phạm vi, phiên bản, tài khoản và endpoint đã được quan sát.

### Thử cả trạng thái ít gặp

- Người dùng bỏ dở biểu mẫu hoặc từ chối cung cấp trường tùy chọn.
- Người dùng đổi từ SMS sang email; trường phone còn được gửi không?
- API trả lỗi validation/authentication; raw input có bị ghi vào exception?
- Mạng lỗi khiến message vào retry queue hoặc DLQ.
- Consumer mới subscribe topic đã có; dữ liệu có được phát rộng hơn không?
- Người dùng rút đồng ý/đổi quyền; dữ liệu đang lưu và luồng bên thứ ba có cập nhật không?
- Sau xóa hoặc restore backup, dữ liệu ngoài thời hạn có quay trở lại không?

Kiểm tra những trạng thái này đặc biệt quan trọng vì nhiều đường dữ liệu thừa tồn tại ở **nhánh lỗi và hệ thống nền**, không nằm trong đường thành công mà tester thường chạy.

## 12. Đối chiếu retention, backup và quyền của chủ thể dữ liệu

Inventory có thể khai báo thời hạn lưu nhưng mã nguồn hoặc cấu hình vận hành lại thiếu cơ chế thực thi. Audit phải đối chiếu **quy tắc**, **tác vụ**, **điều kiện ngoại lệ**, **bằng chứng hoàn tất** và **bản sao downstream**.

### 12.1. Kiểm tra đường xóa

| Nơi dữ liệu có thể tồn tại | Bằng chứng cần kiểm tra | Câu hỏi quan trọng |
| --- | --- | --- |
| Bảng chính | Job xóa/ẩn danh, query, trạng thái bản ghi | Điều kiện đủ hạn có thực thi không? |
| Bảng tạm/outbox | TTL, cleanup job, số lượng tồn | Có giữ nguyên request sau khi xử lý xong? |
| Cache | TTL, invalidation, quyền truy cập | Dữ liệu có còn được dùng sau khi quyền bị thu hồi? |
| Event log và DLQ | Retention, compaction, replay policy | Dữ liệu đã xóa có thể tái hiện khi replay không? |
| Log/telemetry | Chính sách redaction và rotation | Có lưu PII quá mức cho mục đích quan sát không? |
| Tệp export và data lake | Lifecycle, người nhận, danh sách bản sao | Ai được xóa/hạn chế dùng bản xuất? |
| Backup/snapshot | Thời hạn hết hạn và restore procedure | Khi khôi phục có tái áp dụng việc xóa không? |
| Bên thứ ba | Điều khoản xử lý, chứng cứ hợp tác | Dữ liệu được giữ bao lâu và ai xác minh yêu cầu? |

**Ví dụ SQL kiểm tra bản ghi ứng viên đã quá hạn (môi trường hư cấu):**

~~~sql
-- Chỉ truy vấn trong môi trường được cấp quyền.
-- 30 ngày là thời hạn ví dụ, không phải quy định chung.
SELECT appointment_id, closed_at
FROM demo_appointments
WHERE state = 'closed'
  AND retention_hold = FALSE
  AND closed_at < CURRENT_TIMESTAMP - INTERVAL '30 days';
~~~

Đây là cách tìm **ứng viên cần điều tra**, không phải lệnh xóa và không đủ để kết luận mọi bản sao đã biến mất. Nếu policy lưu lâu hơn vì nghĩa vụ hợp lệ hoặc đang có legal hold thì điều kiện và thẩm quyền phải được quản trị. Đừng tự thay đổi chính sách để khớp câu lệnh minh họa.

### 12.2. Đối chiếu quyền dữ liệu

Với yêu cầu truy cập, chỉnh sửa hoặc xóa hợp lệ của chủ thể dữ liệu, inventory cần hỗ trợ xác định **nguồn gốc, các consumer và bản sao**. Mã nguồn phải có hoặc kết nối tới quy trình tương ứng:

1. Xác minh quyền yêu cầu và phạm vi xử lý theo quy định áp dụng.
2. Xác định ID liên kết qua database, event, cache và nhà cung cấp.
3. Gửi yêu cầu xử lý đến các dịch vụ có trách nhiệm, không chỉ database nguồn.
4. Theo dõi xác nhận, xử lý lỗi và lịch trình của các bản sao/backup.
5. Giữ dấu vết hoàn tất tối thiểu, tránh lưu lại chính dữ liệu cần xóa vào ticket.

Một hàm có tên deleteUser không đủ chứng minh đã thực hiện được quyền xóa; phải kiểm tra **những gì hàm xóa**, những gì còn lưu, những ngoại lệ hợp pháp và người/bên nhận liên quan.

## 13. Phân loại phát hiện thay vì gắn mọi lỗi là vi phạm

Nên ghi hai chiều **mức độ chắc chắn của bằng chứng** và **mức rủi ro đối với dữ liệu cá nhân**. Một chuỗi trong comment có độ tin cậy thấp; một canary đi tới endpoint quảng cáo không thuộc mục đích có bằng chứng mạnh hơn.

| Loại chênh lệch | Ví dụ | Hành động ưu tiên |
| --- | --- | --- |
| **Uninventoried collection** | Form/SDK gửi định danh thiết bị chưa có trong inventory | Xác minh đường runtime; đánh giá mục đích và khả năng loại bỏ |
| **Purpose mismatch** | Email phục vụ đặt lịch bị đưa vào profiling | Dừng/giới hạn xử lý ngoài mục đích, điều tra người nhận |
| **Excessive granularity** | GPS chính xác khi chỉ cần khu vực | Giảm độ chi tiết tại nguồn |
| **Unauthorized/undocumented recipient** | Consumer phân tích đọc event có PII | Xem ACL, hợp đồng, split topic hoặc giảm field |
| **Retention mismatch** | Inventory ghi 30 ngày nhưng job xóa không có hoặc lỗi | Đánh giá dữ liệu tồn, sửa lịch và kiểm thử lại |
| **Access/rights gap** | Chỉ xóa bản nguồn, không xử lý bản sao downstream | Hoàn thiện luồng và xác minh kết quả |
| **Stale inventory** | Danh mục có field từ tính năng đã ngừng và có chứng cứ rõ | Cập nhật inventory, duy trì lịch sử thay đổi |
| **Insufficient evidence** | Không xem được cấu hình SaaS hoặc code sinh động | Gắn trạng thái chưa xác minh, yêu cầu tài liệu hoặc quyền kiểm tra |

### Đề xuất ma trận đánh giá

Không nhất thiết dùng một thang điểm số cứng cho mọi tổ chức. Với từng finding, nêu các yếu tố:

- **Độ nhạy:** dữ liệu sức khỏe, tài chính, trẻ em, vị trí chính xác, bí mật xác thực hoặc dữ liệu có thể gây hại.
- **Quy mô:** số chủ thể/bản ghi, số hệ thống nhận, thời gian đã tồn tại và khả năng phát tán.
- **Khả năng truy cập và tái nhận dạng:** có bên ngoài không, có ID liên kết, có thể ghép với nguồn khác không?
- **Tính tiếp diễn:** dữ liệu vẫn bị thu thập/chia sẻ hay chỉ tồn tại lịch sử?
- **Bảo vệ hiện có:** phân quyền, mã hóa, retention, cách tắt luồng và khả năng xác minh.
- **Chất lượng chứng cứ:** code path được gọi, schema đã triển khai, runtime test, log có quyền, hay mới là nghi vấn.

Đừng chỉ dựa vào số field “không khớp” để kết luận nghiêm trọng: một trường vị trí chính xác gửi ra bên thứ ba có thể rủi ro cao hơn nhiều trường nội bộ không định danh.

## 14. Hồ sơ bằng chứng audit: đủ truy vết nhưng không tạo rò rỉ mới

Đối chiếu data inventory có thể yêu cầu đọc thông tin rất nhạy cảm về hệ thống. Kết quả audit nên giúp chủ sở hữu sửa vấn đề mà **không sao chép dữ liệu cá nhân sang một kho mới có quyền rộng**.

### Mẫu finding

~~~yaml
finding_id: AUD-PRIV-017
title: Analytics event co field phone ngoai inventory
scope:
  application: booking_demo
  release: demo-release-1
  environment: isolated_test
inventory_reference: INV-BOOKING-EMAIL-001
evidence:
  code_path: booking/event_producer.py
  runtime_event_id: event-demo-042
  data: synthetic_canary_only
observation:
  expected: analytics khong nhan contact_phone
  actual: event co truong phone trong mo phong
status: confirmed_in_test_scope
privacy_risk: needs_owner_assessment
owner: booking_team
next_actions:
  - xem lai producer mapping
  - cap nhat contract test
  - danh gia cac ban sao da phat sinh theo quy trinh
~~~

Trong báo cáo thật, nên chỉ trỏ đến **đường dẫn bằng chứng có quyền truy cập**, mã commit, endpoint và kết quả thử đã được che, không chép email, tài liệu cá nhân hoặc private_note thật vào ticket.

### Nhãn kết luận đề xuất

- **Matched:** thông tin inventory phù hợp bằng chứng trong phạm vi đã xác định.
- **Mismatch confirmed:** có bằng chứng rõ về chênh lệch; cần đánh giá tác động và sửa.
- **Suspected discrepancy:** có dấu hiệu nhưng chưa đủ bằng chứng xác nhận đường runtime.
- **Not verified:** chưa thể xem hệ thống, môi trường, nhánh hoặc nhà cung cấp liên quan.
- **Out of scope:** phần hệ thống không thuộc phạm vi lần audit này, phải ghi rõ giới hạn.

**Matched không đồng nghĩa đạt mọi nghĩa vụ pháp lý**; nó chỉ chứng minh mức khớp giữa khai báo và các điểm xử lý đã kiểm tra. Việc xác định tính hợp pháp của mục đích, trách nhiệm thông báo, quyền của chủ thể hoặc nhu cầu DPIA cần đánh giá riêng với các bên có thẩm quyền.

## 15. Đưa đối chiếu inventory vào quy trình thay đổi và CI/CD

Audit định kỳ dễ lỗi thời nếu mỗi release có thể thêm field, consumer, SDK hoặc đối tác mà không cập nhật danh mục. Nên đặt một **cổng thay đổi dữ liệu** trong review và build.

### Khi một thay đổi cần rà soát privacy

| Loại thay đổi | Việc cần kiểm tra |
| --- | --- |
| Thêm field vào form, API, DB hoặc event | Mục đích, mức cần thiết, chủ thể, nơi lưu, consumer, thông báo |
| Thêm SDK/nhà cung cấp | Dữ liệu tự thu, các bên nhận, điều kiện xử lý và chuyển dữ liệu |
| Thêm consumer/queue/data mart | Quyền subscribe, dữ liệu được sao chép, thời hạn và kiểm soát mục đích |
| Thay đổi telemetry/logging | Payload nào đi vào log, trace, metric, crash report |
| Mở chức năng export | Người dùng/role nào được tải, độ hạt và bản sao ở ngoài ứng dụng |
| Thay đổi retention hoặc backup | Lý do, cấu hình, dữ liệu tồn và cách xác minh xóa |
| Đưa tính năng AI/ML | Dữ liệu huấn luyện/suy luận, vai trò provider, nguy cơ liên kết hoặc ghi nhớ |
| Thay quyền người dùng | Dữ liệu ai được xem, cache và bản xuất có được cập nhật không? |

### Các cổng kiểm soát có thể tự động

1. **Schema diff:** so sánh danh sách trường public API/event với contract đã phê duyệt; trường mới cần review.
2. **Test allowlist:** kiểm tra payload không chứa trường nhạy cảm ngoài mục đích; dùng canary giả.
3. **Dependency/SaaS review:** khi thêm SDK hoặc thay cấu hình track, yêu cầu chủ sở hữu xác nhận bên nhận.
4. **Retention test:** kiểm tra job, TTL, lịch chạy và điều kiện ngoại lệ với dữ liệu thử có đồng hồ kiểm soát khi phù hợp.
5. **Code review template:** mỗi PR thay đổi data boundary phải chỉ ra mục đích, inventory ID và ảnh hưởng tới người nhận.
6. **Reconciliation report:** định kỳ đối chiếu các field hiện có với bản inventory được quản lý và đưa sai lệch vào backlog.

Không nên dùng scanner tự động để kết luận “có vi phạm” hoặc tự cập nhật danh mục mà không qua review. Quét tĩnh có thể tạo false positive và false negative; dữ liệu nhạy cảm có thể nằm trong field tổng quát hoặc cấu hình bên ngoài. Cổng CI cần có **ngoại lệ có lý do, người phê duyệt và thời hạn xem lại**.

## 16. Trách nhiệm phối hợp và thứ tự khắc phục

Kết quả đối chiếu cần phản ánh cả **ngữ cảnh nghiệp vụ** lẫn **bằng chứng kỹ thuật**:

| Vai trò | Trách nhiệm trong đợt audit |
| --- | --- |
| **Data owner / Product owner** | Giải thích mục đích, chức năng và mức cần thiết của từng loại dữ liệu |
| **Engineering owner** | Truy vết mã, schema, runtime, cấu hình và thực thi sửa đổi |
| **Data/analytics owner** | Kiểm tra pipeline, độ hạt, báo cáo, dữ liệu dẫn xuất và consumer |
| **Security** | Xác minh phân quyền, kiểm soát truy cập, logs, cấu hình và rủi ro chia sẻ |
| **Privacy/DPO hoặc bộ phận tương đương** | Đánh giá phạm vi mục đích, quyền chủ thể, rủi ro, DPIA và yêu cầu kiểm soát |
| **Legal/compliance** | Đánh giá nghĩa vụ pháp lý/hợp đồng theo khu vực và vai trò xử lý |
| **Vendor/operations owner** | Xác nhận cấu hình và xử lý dữ liệu ở bên thứ ba, TTL, backup, hỗ trợ khắc phục |
| **Internal audit/QA** | Đảm bảo bằng chứng, phạm vi, tính độc lập phù hợp và đóng finding sau kiểm chứng |

Khi có mismatch, nên phân biệt ba đường xử lý:

1. **Sửa hành vi xử lý:** bỏ trường, giảm tần suất, tách event, thu hẹp quyền, sửa log hoặc retention khi hoạt động hiện tại không cần/không được phép.
2. **Sửa inventory:** cập nhật mô tả khi code đã đúng mục đích và thay đổi được phê duyệt nhưng tài liệu lỗi thời.
3. **Xử lý cả hai:** thay đổi kiến trúc và cập nhật tài liệu, thông báo, hợp đồng, quy trình quyền dữ liệu hoặc DPIA tương ứng.

Ưu tiên **chặn hoặc giới hạn đường dữ liệu gây rủi ro đáng kể đang tiếp diễn**, sau đó hoàn thiện điều tra các bản sao đã nhận và kiểm thử lại. Một finding chỉ được đóng khi có **bằng chứng khắc phục**, không chỉ vì đã chỉnh một hàng trong bảng inventory.

## 17. Một ví dụ audit từ đầu đến cuối

**Tình huống giả lập:** ứng dụng chăm sóc khách hàng có tính năng yêu cầu gọi lại. Inventory mô tả: “số điện thoại được thu để gọi lại, nhân viên hỗ trợ chỉ xem yêu cầu được phân công, xóa dữ liệu theo thời hạn sau khi hoàn tất”. Đội kỹ thuật vừa thêm tính năng đo hành vi trên ứng dụng di động.

### Bước A — Xác định phạm vi

Audit phiên bản ứng dụng v2 và backend tương ứng, luồng “yêu cầu gọi lại”, analytics và kho báo cáo. Dữ liệu thử hư cấu gồm phone canary, request ID, ghi chú yêu cầu giả và định danh thiết bị giả.

### Bước B — Truy inventory → code

Tìm form số điện thoại, API tạo yêu cầu, database, job phân công, API nhân viên và cơ chế xóa. Kiểm tra quyền truy cập theo role và thời hạn. Kết quả: nghiệp vụ gọi lại phù hợp ở luồng chính; job xóa chỉ xử lý bảng chính nhưng chưa rõ cache.

### Bước C — Truy code → inventory

Tìm SDK mới và event callback_requested. Producer gửi cả phone, device_id và phần text ghi chú vào analytics. Inventory không có mục đích/bên nhận analytics đối với dữ liệu này.

### Bước D — Kiểm chứng runtime

Trong môi trường test được phê duyệt, tạo yêu cầu gọi lại với phone canary. Quan sát event gửi analytics: canary xuất hiện trong payload. Kiểm tra cả retry queue và log của SDK trong phạm vi có quyền. Đây là **mismatch có bằng chứng trong môi trường test**, chưa đủ để suy ra toàn bộ dữ liệu production đã được chia sẻ theo cùng cách.

### Bước E — Đánh giá rủi ro và quyết định

Phone và ghi chú của người dùng là dữ liệu cá nhân có khả năng tiết lộ nội dung hỗ trợ riêng tư. Nhóm privacy và chủ sở hữu đánh giá mục đích, bên nhận, nguy cơ tái nhận dạng, khoảng thời gian và bản sao đã phát sinh. Engineering ưu tiên sửa event chỉ gửi chỉ số cần cho đo lường, tách dữ liệu hỗ trợ khỏi analytics và xác minh quyền trên cache.

### Bước F — Sửa và kiểm thử lại

- Cập nhật serializer/event contract chỉ cho phép dữ liệu phân tích được phê duyệt.
- Thêm unit/contract test và canary end-to-end chặn phone/notes/device ID ngoài mục đích.
- Rà soát dữ liệu đã gửi cho bên nhận theo quy trình, không giả định việc sửa code mới tự xóa bản cũ.
- Sửa và kiểm chứng retention ở cache hoặc ghi ngoại lệ có căn cứ nếu cần.
- Cập nhật inventory đúng thực tế **được phê duyệt sau khi khắc phục**, ghi owner và ngày xác minh.

### Kết luận audit

Đợt audit phát hiện **một đường phát tán dữ liệu không được mô tả trong inventory** và **một điểm chưa có bằng chứng retention tại cache**. Sau khi sửa, người đánh giá chỉ ghi “đã đối chiếu và xác minh trên các luồng, phiên bản, môi trường đã kiểm tra”; không tuyên bố an toàn tuyệt đối hoặc tuân thủ mọi nghĩa vụ nếu chưa có đánh giá riêng.

## 18. Bài tập thực hành

**Bài tập 1 — Lập ma trận inventory.** Một sản phẩm đăng ký sự kiện thu email để xác nhận, nhóm tuổi để chọn nội dung, mã vé và tùy chọn marketing. Hãy lập bảng ít nhất sáu cột: mục đích, field, nguồn, nơi lưu, bên nhận, retention. Sau đó xác định những field nào phải được xem xét riêng nếu phục vụ marketing.

*Gợi ý:* không gộp email xác nhận và mục đích quảng cáo thành một quyền sử dụng chung. Cùng trường email có thể có những hạn chế và thời hạn khác nhau theo mục đích; phải kiểm tra điều kiện áp dụng.

**Bài tập 2 — Giải thích một mismatch.** Inventory ghi analytics chỉ thu số lượt click theo ngày; code có lệnh track("button_clicked", {"user_id": account_id, "email": email}). Hãy ghi finding với mức chắc chắn, bằng chứng cần thu, câu hỏi về mục đích/đối tác và hướng khắc phục.

*Gợi ý:* code gợi ý rủi ro, chưa chứng minh luồng được triển khai và được gọi trong mọi trường hợp. Kiểm tra feature flag, event thực tế, nhà cung cấp, bản sao và điều kiện xử lý; cân nhắc bỏ email và giảm khả năng liên kết.

**Bài tập 3 — Inventory đầy đủ nhưng retention chưa chứng minh.** Danh mục ghi xóa bản ghi sau 30 ngày, ứng dụng có job cleanup, nhưng queue lỗi và backup lưu theo chính sách khác. Có thể đánh dấu “Matched” chưa?

*Gợi ý:* chưa đủ. Cần kiểm tra job chạy, điều kiện thời hạn, DLQ, bản sao, khôi phục và ngoại lệ được phép. Sự tồn tại của tên hàm cleanup không chứng minh dữ liệu đã xóa.

**Bài tập 4 — Chênh lệch code cũ.** Tìm thấy một endpoint export chứa số giấy tờ nhưng không rõ còn được gọi hay đã bị tắt. Hãy xác định cách phân loại finding và bằng chứng cần bổ sung, tránh xóa inventory hoặc khẳng định rò rỉ ngay lập tức.

*Gợi ý:* đánh dấu suspected/not verified tùy chứng cứ, truy đường gọi, cấu hình deploy, quyền, log phù hợp và lịch sử phiên bản. Chỉ kết luận không còn xử lý khi có bằng chứng phù hợp cho phạm vi.

## 19. Checklist audit data inventory với mã nguồn

### Phạm vi và chuẩn bị

- [ ] Có phiên bản inventory, code, schema, môi trường, thời điểm và owner được ghi rõ.
- [ ] Biết các kho và đối tác ngoài repository phải phối hợp xác minh; không ngầm coi ngoài phạm vi là “không tồn tại”.
- [ ] Có cách xử lý bằng chứng và dữ liệu giả lập an toàn, không sao chép hồ sơ thật để kiểm tra.

### Tìm và truy vết dữ liệu

- [ ] Kiểm tra hai chiều: inventory → code và code → inventory.
- [ ] Mỗi mục đích có field, nguồn, chủ thể, độ hạt, consumer và thời hạn cụ thể.
- [ ] Đã rà soát UI/mobile, API, ORM, DB migrations, job, event, queue, DLQ, log, analytics, SDK, export, cache và backup.
- [ ] Field alias, dữ liệu lồng nhau, JSON tự do, ID liên kết và dữ liệu suy luận được xem xét.
- [ ] Các luồng tới bên thứ ba và quyền của người nhận được đối chiếu bằng tài liệu và bằng chứng kỹ thuật.
- [ ] Những nơi **không được có dữ liệu cá nhân** cũng có test hoặc bằng chứng kiểm soát.

### Hành vi, retention và quyền dữ liệu

- [ ] Contract/API/event được kiểm thử với allowlist và fixture canary; có cả nhánh lỗi, retry và quyền khác nhau.
- [ ] Việc giữ và xóa dữ liệu được kiểm tra theo mục đích, policy, job, cache, DLQ, bản xuất và quy trình backup/restore.
- [ ] Quy trình tiếp nhận và thực thi yêu cầu hợp lệ của chủ thể dữ liệu được truy vết qua các bản sao và consumer.
- [ ] Có đánh giá nguy cơ tái nhận dạng/nhóm nhỏ khi dùng dữ liệu giả danh hoặc số liệu tổng hợp.

### Kết luận và cải tiến

- [ ] Mỗi finding có mức chứng cứ, mức rủi ro, owner, hành động và thời điểm kiểm thử lại.
- [ ] Không cập nhật inventory để hợp thức hóa một xử lý vượt mục đích; đánh giá cần sửa mã hoặc dừng luồng trước.
- [ ] Các thay đổi schema, SDK, đối tác, log hoặc retention kích hoạt rà soát và kiểm thử hồi quy.
- [ ] Báo cáo ghi rõ những phần chưa xác minh, nguồn bằng chứng hạn chế quyền và điều kiện đóng finding.
- [ ] Khi phát hiện thay đổi có rủi ro cao, đã chuyển đúng quy trình đánh giá tác động và xem lại nghĩa vụ minh bạch, chia sẻ và quyền của chủ thể.

**Ghi nhớ:** một **data inventory đáng tin cậy** phải phản ánh **dữ liệu hệ thống đang thật sự thu thập, tạo, truyền, lưu, chia sẻ và xóa**, không chỉ những cột được khai báo ban đầu. Đối chiếu hai chiều với mã nguồn, cấu hình và bằng chứng kiểm thử giúp phát hiện **dữ liệu bị bỏ sót, xử lý vượt mục đích và vòng đời không đúng cam kết**. Giá trị của audit nằm ở việc chuyển từng chênh lệch có căn cứ thành thay đổi kỹ thuật và quản trị có thể xác minh, qua đó củng cố Privacy by Design và bảo vệ quyền riêng tư trong thực tế.
