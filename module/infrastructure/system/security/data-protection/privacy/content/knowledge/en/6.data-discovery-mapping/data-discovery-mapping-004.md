# Lập bản đồ dữ liệu qua service boundary

> **Chương:** Khám phá và lập bản đồ dữ liệu  
> **Phạm vi:** Nhận diện, mô tả và kiểm soát dữ liệu cá nhân khi di chuyển qua ranh giới giữa các dịch vụ phần mềm, kho lưu trữ, hàng đợi sự kiện, nhóm vận hành và nhà cung cấp bên ngoài. Bài học thuộc nội dung bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **service boundary** là gì và vì sao quyền riêng tư phải được theo dõi trên từng luồng dữ liệu vượt qua ranh giới đó.
2. Phân biệt **service map**, **data flow diagram (DFD)**, **data inventory**, **data lineage** và hồ sơ hoạt động xử lý; biết cách kết hợp chúng thành bản đồ có thể sử dụng.
3. Lập danh sách đầy đủ các **điểm vào, điểm ra, bản sao và nơi nhận** dữ liệu cá nhân qua API, event bus, database, log, cache, kho phân tích, backup và dịch vụ thuê ngoài.
4. Ghi rõ **mục đích xử lý, trường dữ liệu, chủ thể dữ liệu, bên gửi, bên nhận, vị trí xử lý, căn cứ và điều kiện áp dụng, thời hạn giữ, chủ sở hữu và kiểm soát** cho mỗi luồng.
5. Dùng bản đồ dữ liệu để thiết kế **Privacy by Design**, tối thiểu hóa dữ liệu, minh bạch, xử lý quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.
6. Tổ chức hoạt động duy trì bản đồ để phản ánh thay đổi kiến trúc và phát hiện luồng dữ liệu ngoài dự kiến.

## 1. Service boundary là gì và vì sao dữ liệu vượt ranh giới tạo rủi ro?

**Service boundary** là ranh giới về trách nhiệm hoặc quyền kiểm soát của một thành phần phần mềm. Nó có thể nằm giữa hai microservice, giữa frontend và backend, giữa hệ thống giao dịch và hệ thống phân tích, hoặc giữa doanh nghiệp và nhà cung cấp bên ngoài.

Ví dụ trong một nền tảng học trực tuyến:

- `Account Service` lưu hồ sơ tài khoản và email.
- `Learning Service` lưu tiến độ học.
- `Recommendation Service` gợi ý khóa học dựa trên dữ liệu được phép sử dụng.
- `Analytics Service` nhận sự kiện để tạo thống kê vận hành.
- `Notification Service` gửi yêu cầu đến nhà cung cấp email.

Khi `Learning Service` gửi `learner_id`, `course_id` và `completion_time` tới `Analytics Service`, dữ liệu đã **vượt qua một service boundary**. Bên nhận có thể có chủ sở hữu nghiệp vụ, mục đích, cơ chế truy cập và thời gian lưu giữ khác bên gửi.

Ranh giới không nhất thiết trùng với một máy chủ, Kubernetes namespace hay VPC. Hai service chạy cùng cluster vẫn có thể thuộc hai mục đích xử lý khác nhau. Ngược lại, một service phân tán qua nhiều cluster có thể là một thành phần logic nhưng có nhiều nơi lưu dữ liệu và nhiều vùng pháp lý cần xem xét.

**Điểm quan trọng:** việc truyền dữ liệu qua ranh giới không tự động là sai. Vấn đề là tổ chức có **biết chính xác luồng truyền, chứng minh nhu cầu, giới hạn phạm vi và kiểm soát toàn bộ vòng đời** hay không.

### Bảo vệ security và privacy ở mỗi ranh giới

| Câu hỏi | Security thường xem xét | Privacy còn cần xem xét |
| --- | --- | --- |
| Ai gọi dịch vụ? | Xác thực, mTLS, OAuth, service identity | Bên gọi có được xử lý dữ liệu này cho mục đích đang thực hiện không? |
| Dữ liệu có an toàn trên đường truyền? | TLS, chữ ký, chống nghe lén, kiểm tra toàn vẹn | Có chuyển quá nhiều trường hoặc gửi cho bên nhận không cần thiết không? |
| Bên nhận được truy cập gì? | ACL, RBAC/ABAC, scope và network policy | Có giới hạn mục đích, thời hạn giữ và yêu cầu quyền dữ liệu tương ứng không? |
| Có ghi log được không? | Audit trail, lỗi và truy vết | Trace/log có vô tình sao chép email, token hoặc dữ liệu nhạy cảm không? |
| Có thể gửi lại khi lỗi không? | Retry, idempotency, queue, DLQ | Bản sao ở hàng đợi, DLQ, bộ nhớ đệm và lịch sử retry được giữ đến bao giờ? |
| Có chuyển đến nhà cung cấp khác không? | Quản lý khóa, hợp đồng bảo mật, kiểm tra kết nối | Người dùng có được thông báo phù hợp, căn cứ xử lý/bên nhận và nghĩa vụ dữ liệu đã được xác định không? |

Một hệ thống có thể dùng mTLS, xác thực chặt và mã hóa toàn bộ luồng, nhưng vẫn gặp vấn đề privacy nếu sao chép hồ sơ người học cho nhiều dịch vụ khi mỗi dịch vụ chỉ cần một vài trường.

## 2. Bản đồ dữ liệu khác gì sơ đồ kiến trúc?

Các loại tài liệu thường được dùng song song:

| Công cụ | Trả lời chủ yếu | Điểm còn thiếu nếu dùng riêng |
| --- | --- | --- |
| **Service map** | Những service nào phụ thuộc và giao tiếp với nhau? | Không nhất thiết ghi các trường dữ liệu, mục đích hoặc thời gian giữ. |
| **Data Flow Diagram (DFD)** | Dữ liệu đi qua tiến trình, kho lưu, tác nhân và ranh giới tin cậy nào? | Có thể vẫn quá tổng quát nếu chỉ ghi “user data”. |
| **Data inventory / data catalog** | Có những tập dữ liệu nào, nằm ở đâu, ai sở hữu, độ nhạy cảm ra sao? | Không thể hiện đầy đủ hướng truyền và bản sao phát sinh. |
| **Data lineage** | Dữ liệu nào được biến đổi từ nguồn nào và đi đến sản phẩm dữ liệu nào? | Có thể không ghi mục đích, căn cứ xử lý và quyền của chủ thể. |
| **Hồ sơ hoạt động xử lý** | Mục đích, loại dữ liệu/chủ thể, bên nhận, lưu giữ và biện pháp liên quan? | Có thể thiếu chi tiết vận hành như topic, endpoint, queue, log và hệ thống thực tế. |

Một **bản đồ dữ liệu qua service boundary** hữu ích cần kết nối các góc nhìn trên. Có thể biểu diễn bằng **đồ thị có hướng**:

- **Node (nút)** là nơi xử lý hoặc lưu dữ liệu: service, ứng dụng, database, data warehouse, topic, đối tác, backup.
- **Edge (cạnh)** là một luồng cụ thể giữa hai nút: HTTP request, gRPC, sự kiện, đồng bộ ETL, export CSV, webhook, truy cập trực tiếp kho dữ liệu.
- **Nhãn của edge** mô tả trường dữ liệu và loại dữ liệu, mục đích, điều kiện truyền, tần suất, kiểm soát, chủ sở hữu và lưu giữ.
- **Thuộc tính của node** mô tả vùng triển khai, người vận hành, tập dữ liệu được lưu, thời hạn giữ, vai trò và biện pháp bảo vệ.

**Chỉ vẽ mũi tên “Service A → Service B” chưa đủ** nếu người xem không biết dữ liệu cá nhân nào đang qua mũi tên đó.

## 3. Xác định những gì được xem là dữ liệu cá nhân khi qua service

Bản đồ cần bao quát cả dữ liệu nhận diện trực tiếp và gián tiếp. Trong hệ thống học tập, những trường dưới đây đều cần đánh giá theo ngữ cảnh:

| Loại | Ví dụ trường | Lưu ý khi lập bản đồ |
| --- | --- | --- |
| Định danh trực tiếp | `full_name`, `email`, `phone` | Dễ xác định cá nhân; hạn chế lan truyền cho service không cần. |
| Định danh nội bộ | `user_id`, `learner_id`, `account_ref` | Có thể liên kết đến hồ sơ hoặc nhiều sự kiện của cùng cá nhân. |
| Định danh thiết bị/phiên | `device_id`, cookie ID, địa chỉ IP, session ID | Không mặc nhiên vô danh; cần xem khả năng liên kết. |
| Dữ liệu sử dụng | `course_id` cùng `learner_id`, thời điểm xem, tiến độ, điểm kiểm tra | Có thể phản ánh hành vi, năng lực, thói quen và lịch học của cá nhân. |
| Dữ liệu suy luận | Điểm gợi ý, nguy cơ bỏ học, phân nhóm hành vi | Là kết quả dẫn xuất nhưng có thể tiếp tục là dữ liệu cá nhân. |
| Dữ liệu nhạy cảm theo ngữ cảnh | Sức khỏe, sinh trắc học, tài chính hoặc loại dữ liệu nhạy cảm theo luật áp dụng | Có thể làm tăng mức ảnh hưởng và nghĩa vụ xử lý. |
| Metadata | Trace ID gắn với ID tài khoản, URL chứa email, header, error message | Thường đi vào log hoặc công cụ giám sát ngoài đường nghiệp vụ. |

**Giả danh hóa không đồng nghĩa ẩn danh hóa.** Nếu `learner_id` có thể nối với bảng hồ sơ, dữ liệu sự kiện mang ID đó vẫn có khả năng gắn với người học. Băm một địa chỉ email không tự loại bỏ khả năng nhận diện do có thể đối chiếu với danh sách email dự đoán được.

**Dữ liệu tổng hợp** giảm mức chi tiết trong nhiều trường hợp, nhưng bảng thống kê nhóm rất nhỏ hoặc nhiều truy vấn có thể khiến cá nhân bị suy ra. Khi ghi “aggregated” trên bản đồ, cần ghi thêm điều kiện kiểm soát ngưỡng nhóm, truy vấn và công bố nếu có.

## 4. Ví dụ kiến trúc: một người học đi qua nhiều service

Giả sử người học đăng nhập, hoàn thành bài học và nhận email nhắc lịch. Một sơ đồ dịch vụ ở mức tổng quan có thể như sau:

~~~mermaid
flowchart LR
    U["Người học<br/>Web/Mobile"] --> GW["API Gateway"]
    subgraph CORE["Dịch vụ lõi"]
      ACC["Account Service"] --- ACCDB[("Account DB")]
      LEARN["Learning Service"] --- LEARNDB[("Learning DB")]
      EVT["Event Broker"] --- DLQ[("Dead-letter Queue")]
      NOTI["Notification Service"]
    end
    subgraph ANALYSIS["Phân tích nội bộ"]
      ANA["Analytics Consumer"] --> WH[("Analytics Warehouse")]
      REC["Recommendation Service"]
    end
    subgraph OUTSIDE["Bên xử lý ngoài"]
      MAIL["Email Provider"]
    end
    GW -->|"Xác thực / hồ sơ giới hạn"| ACC
    GW -->|"Xem và hoàn thành bài"| LEARN
    LEARN -->|"learning.completed"| EVT
    EVT -->|"Sự kiện cho báo cáo"| ANA
    EVT -->|"Sự kiện thông báo"| NOTI
    NOTI -->|"Email + mẫu thông báo"| MAIL
    REC -->|"Dữ liệu theo mục đích đã duyệt"| LEARN
    ACC -->|"Thông tin liên hệ tối thiểu"| NOTI
~~~

Sơ đồ này làm rõ quan hệ chức năng nhưng **chưa phải bản đồ privacy hoàn chỉnh**. Cần mở rộng: những trường nào đi qua cạnh, vì sao, căn cứ nào áp dụng, bản sao tồn tại ở đâu và chính sách giữ/xóa tương ứng.

Chẳng hạn, khi `Learning Service` phát sự kiện `learning.completed`, các consumer có thể nhận cùng một payload. Nếu payload chứa toàn bộ hồ sơ người học, mỗi consumer trở thành một nơi nhận dữ liệu dư thừa. Việc cho thêm consumer vào broker có thể mở rộng phạm vi xử lý dù không thay đổi API đăng ký hoặc database nguồn.

### 4.1. Bản đồ luồng ở mức trường dữ liệu

| ID luồng | Từ → Đến | Kênh / điều kiện kích hoạt | Trường dữ liệu đi qua | Mục đích chính | Bản sao hoặc nơi lưu mới |
| --- | --- | --- | --- | --- | --- |
| F01 | Client → Gateway → Account | HTTPS khi đăng nhập | Định danh tài khoản và bằng chứng xác thực cần thiết | Xác thực phiên | Phiên xác thực; log tối thiểu |
| F02 | Client → Gateway → Learning | HTTPS khi hoàn thành bài | `learner_id`, `lesson_id`, `completed_at` | Ghi nhận tiến độ | Learning DB |
| F03 | Learning → Event Broker | Sự kiện `learning.completed` | Mã người học, mã bài, thời điểm hoàn thành | Phát trạng thái cho consumer được duyệt | Topic; có thể có retry/DLQ |
| F04 | Broker → Analytics | Consumer theo topic | Tập trường sự kiện tối thiểu | Báo cáo hoàn tất khóa học | Kho trung gian và warehouse |
| F05 | Broker → Notification | Consumer theo topic | Mã người học, loại sự kiện, mã khóa | Tạo thông báo dịch vụ | Queue/outbox gửi |
| F06 | Account → Notification | API nội bộ theo nhu cầu gửi | Email và trạng thái nhận thông báo cần thiết | Xác định địa chỉ và điều kiện gửi | Cache ngắn hạn nếu thật sự cần |
| F07 | Notification → Email Provider | HTTPS API gửi thông báo | Địa chỉ email, mẫu và biến tối thiểu | Gửi email phục vụ khóa học | Hệ thống nhà cung cấp; có thể có event/log |
| F08 | Các service → Observability | Log/metric/trace | ID theo dõi, trạng thái lỗi và metadata tối thiểu | Giám sát và ứng phó sự cố | Kho log/trace |
| F09 | Database → Backup | Sao lưu theo lịch | Bản sao dữ liệu trong phạm vi đã phê duyệt | Phục hồi sự cố | Backup/snapshot ở vùng đã xác định |

Các luồng F08 và F09 thường không hiện lên trong service map nghiệp vụ, nhưng có thể chứa dữ liệu cá nhân. Bản đồ đầy đủ phải ghi chúng cùng luồng phân tích, sự kiện và tích hợp.

### 4.2. Ranh giới xử lý khác ranh giới tin cậy

**Ranh giới service** cho biết ai phụ trách dữ liệu và điều kiện sử dụng. **Ranh giới tin cậy** cho biết dữ liệu chuyển giữa những vùng có mức tin cậy, danh tính hoặc quyền quản trị khác nhau. **Ranh giới pháp lý/địa lý** có thể xuất hiện khi dữ liệu chuyển sang quốc gia, vùng xử lý hoặc nhà cung cấp khác.

Một cạnh có thể cắt qua nhiều loại ranh giới cùng lúc. Ví dụ, `Notification Service → Email Provider` thường là luồng ra tổ chức, có quyền truy cập của bên thứ ba, điều kiện xử lý riêng và có thể phát sinh nghĩa vụ chuyển dữ liệu qua biên giới. Việc dùng TLS mới giải quyết một phần an toàn truyền dữ liệu.

## 5. Mỗi luồng trên bản đồ phải có metadata nào?

Bản đồ chỉ hữu ích cho kiểm tra privacy khi có metadata đủ để truy vết từng đường đi.

| Trường metadata | Ý nghĩa và câu hỏi kiểm chứng |
| --- | --- |
| `flow_id` | Định danh ổn định để liên kết sơ đồ, bảng dữ liệu, ticket và review. |
| `source` / `destination` | Điểm gửi/điểm nhận và chủ sở hữu hai bên; có vượt ranh giới tổ chức không? |
| `interface` | API endpoint, queue/topic, webhook, batch, CDC, export hoặc cơ chế khác. |
| `trigger` / `frequency` | Khi nào dữ liệu truyền? Theo yêu cầu, thời gian thực hay theo lịch? |
| `subject_type` | Dữ liệu của ai: người học, giảng viên, khách truy cập, nhân viên...? |
| `fields` / `classification` | Các trường cụ thể, độ nhạy cảm, định danh trực tiếp/gián tiếp và dữ liệu suy luận. |
| `purpose` / `processing_basis` | Vì sao bên nhận cần dữ liệu và căn cứ xử lý nào áp dụng theo đánh giá đã duyệt? |
| `recipient_role` | Bên nhận xử lý theo hướng dẫn, độc lập quyết định mục đích hay vai trò khác theo quy định áp dụng? |
| `storage_and_copies` | Nơi lưu của bên nhận, cache, retry, log, DLQ, bản sao và kho phân tích liên quan. |
| `retention` / `deletion` | Quy tắc giữ, sự kiện hết hạn, xử lý xóa/ẩn danh và ngoại lệ hợp lệ. |
| `jurisdiction` / `location` | Khu vực xử lý, sao lưu và khả năng chuyển dữ liệu giữa các quốc gia/vùng. |
| `technical_controls` | Kiểm soát quyền, mã hóa, lọc payload, giám sát, mã hóa khóa, kiểm soát truy vấn. |
| `transparency_and_rights` | Nội dung thông báo/liên hệ và cơ chế thực hiện quyền có liên quan đến luồng. |
| `owner` / `evidence` / `last_reviewed` | Người chịu trách nhiệm, bằng chứng kiểm tra và ngày/điều kiện đánh giá lại. |

Không phải mọi tổ chức đều cần đúng một biểu mẫu, nhưng **thiếu nguồn, đích, loại dữ liệu, mục đích hoặc nơi lưu** thường khiến bản đồ không đủ để trả lời các yêu cầu thực tế.

**Lưu ý:** `processing_basis` phải phản ánh đánh giá phù hợp theo luật áp dụng, không tự mặc định “consent” cho tất cả luồng. Một mục đích vận hành bắt buộc và một mục đích quảng cáo tùy chọn có thể có căn cứ và cơ chế kiểm soát khác nhau.

### Ví dụ tài liệu mô tả một cạnh

~~~yaml
flow_id: F03
source:
  service: learning-service
  owner: learning-engineering
destination:
  service: learning-event-broker
  topic: learning.completed.v1
interface: asynchronous_event
trigger: lesson_completion
subject_type: learner
data_fields:
  - name: learner_ref
    classification: pseudonymous_identifier
    required: true
  - name: lesson_ref
    classification: learning_activity
    required: true
  - name: completed_at
    classification: activity_timestamp
    required: true
purpose: synchronize_learning_completion
processing_basis: refer_to_approved_processing_record
consumers:
  - analytics-consumer
  - notification-consumer
copies:
  - broker_topic
  - broker_retry_queue
  - broker_dead_letter_queue
retention: refer_to_approved_event_retention_policy
deletion: linked_to_learner_deletion_workflow
transmission_control: authenticated_and_encrypted
privacy_controls:
  - no_email_or_full_profile_in_event
  - limit_consumer_permissions
  - review_new_consumer_before_subscription
owner: learning-product-owner
review_trigger:
  - new_event_field
  - new_consumer
  - new_processing_purpose
~~~

Đây là **mẫu hồ sơ quản trị**. Các giá trị như `refer_to_approved_event_retention_policy` là vị trí cần điền chính sách thực tế; YAML không tự tạo ra giới hạn xử lý, quyền hoặc thời hạn lưu. Tên topic, trường và consumer chỉ là giả định minh họa.

## 6. Quy trình lập bản đồ từ khám phá đến xác minh

### Bước 1 — Chốt phạm vi, chủ thể và mục đích khảo sát

Xác định phạm vi khảo sát gồm những hành trình nào: đăng ký, xác thực, học bài, thanh toán (nếu có), báo cáo, thông báo, hỗ trợ, xuất/xóa dữ liệu và phục hồi. Ghi rõ **chủ thể dữ liệu** tương ứng và hệ thống nào là điểm bắt đầu.

Không nên bắt đầu chỉ từ danh sách bảng trong database, vì dữ liệu có thể xuất hiện ở SDK phía client, log ứng dụng, dịch vụ hỗ trợ, kho phân tích hoặc nhà cung cấp không trực tiếp truy cập database.

### Bước 2 — Liệt kê node và người chịu trách nhiệm

Tập hợp service, frontend, gateway, identity provider, database, object storage, cache, queue, topic, consumer, batch job, warehouse, BI dashboard, công cụ giám sát, backup và bên thứ ba. Với mỗi node, ghi:

- Chức năng và chủ sở hữu kỹ thuật/nghiệp vụ.
- Vùng triển khai, quyền vận hành, khu vực xử lý.
- Tập dữ liệu cá nhân hoặc bản sao có thể được lưu.
- Đối tượng có thể truy cập và điều kiện truy cập.
- Chính sách lưu giữ và quy trình xử lý dữ liệu khi hết nhu cầu.

Không giả định rằng “service trung gian chỉ chuyển tiếp” thì không lưu dữ liệu; nó có thể ghi log, retry hoặc cache.

### Bước 3 — Tìm mọi cạnh truyền dữ liệu

Dùng các nguồn bằng chứng phù hợp trong phạm vi được cấp quyền:

- Hợp đồng OpenAPI/gRPC và schema request/response.
- Publisher/consumer của event, topic, queue, webhook và CDC.
- SDK trên frontend/mobile, sự kiện telemetry và công cụ phân tích.
- Scheduled job, ETL/ELT, export CSV, workflow hỗ trợ, webhook đối tác.
- Cấu hình API gateway, service mesh, quyền dịch vụ, outbound proxy.
- Data catalog, hợp đồng nhà cung cấp, cấu hình môi trường, nhật ký lưu lượng tối thiểu.
- Quy trình backup/restore, môi trường test, bản sao chẩn đoán và kho log.

**Kiểm tra cả chiều trả về.** API phản hồi có thể chứa dữ liệu cá nhân nhiều hơn request. Một câu lệnh query chỉ đọc cũng có thể tạo bản sao trong cache hoặc kết quả xuất tải.

### Bước 4 — Ghi từng trường và mục đích theo cạnh

Không mô tả payload bằng cụm từ chung chung như “profile data”. Liệt kê trường chính, phân loại, khả năng liên kết đến cá nhân, mục đích và tiêu chí cần thiết. Nếu bên nhận chỉ cần biết bài học hoàn thành, không truyền toàn bộ profile.

Một trường có thể phục vụ nhiều mục đích nhưng mỗi mục đích cần được xác định và đánh giá. Ví dụ, `completed_at` phục vụ cập nhật tiến độ không đồng nghĩa tự động được phép dùng để xây hồ sơ hành vi quảng cáo.

### Bước 5 — Truy theo các nhánh và bản sao thứ cấp

Khi một service nhận dữ liệu, tiếp tục hỏi:

1. Nó lưu vào DB, cache, file, log, trace, metric hoặc message history nào?
2. Nó gửi dữ liệu cho API khác, phát event mới hoặc ghi vào warehouse không?
3. Có retry, dead-letter queue, outbox, replay, snapshot hoặc backup không?
4. Có môi trường thử nghiệm, export thủ công hay công cụ hỗ trợ truy cập không?
5. Khi xóa/sửa dữ liệu ở nguồn, những bản sao này có nhận được thay đổi tương ứng không?

Một yêu cầu có thể **fan-out** đến nhiều service. Bản đồ cần mô tả từng nhánh đến điểm kết thúc, kể cả nơi nằm ngoài tổ chức.

### Bước 6 — Xác thực với chủ sở hữu và luồng thực tế

Đối chiếu thiết kế với hành vi hệ thống trong phạm vi quan sát hợp lệ. Ví dụ, schema API nói có ba trường, nhưng middleware log thêm request URL chứa email; hoặc event broker cho phép một consumer mới đọc topic mà tài liệu chưa cập nhật.

Hãy dùng **schema, cấu hình và bằng chứng lưu lượng đã được kiểm soát** thay vì tùy tiện sao chép payload chứa dữ liệu thật sang tài liệu khảo sát. Khi cần ví dụ, nên dùng dữ liệu tổng hợp hoặc dữ liệu giả.

### Bước 7 — Đánh giá tính phù hợp và rủi ro ở từng ranh giới

Với mỗi edge, kiểm tra tính cần thiết, mục đích/căn cứ, minh bạch, quyền, bên nhận, vị trí và thời hạn giữ. Kết hợp threat modeling về security với đánh giá tác động lên cá nhân. Luồng chưa rõ mục đích hoặc chưa thể kiểm soát bản sao cần được ghi thành vấn đề để xử lý.

### Bước 8 — Phê duyệt và đưa bản đồ vào vận hành

Gắn `flow_id` với tài liệu thiết kế, chủ sở hữu và thay đổi mã nguồn/cấu hình. Thiết lập điều kiện bắt buộc đánh giá lại khi thêm trường nhạy cảm, consumer, topic, vendor, vùng lưu hoặc mục đích xử lý.

### Bước 9 — Duy trì bản đồ theo thời gian

Bản đồ là **tài liệu sống**. Kiểm tra định kỳ sự chênh lệch giữa mô tả và thực tế, đặc biệt ở dịch vụ phân tích, hạ tầng observability, tích hợp đối tác và quy trình restore. Một bản đồ được lập một lần rồi bỏ quên sẽ nhanh chóng mất giá trị.

## 7. Những đường truyền dễ bị bỏ sót

### 7.1. Event bus và nhiều consumer

Một sự kiện `learner.completed` chỉ có ba trường có thể được năm consumer đăng ký. Khi đó số **bên nhận** tăng từ một lên năm mà publisher có thể không biết. Mọi consumer phải được ghi trong bản đồ, cùng mục đích, quyền subscribe, nơi lưu, retention và xử lý quyền.

**Payload tối thiểu** giúp hạn chế sự lan truyền: nếu consumer chỉ cần mã tham chiếu và trạng thái, không đưa email hoặc họ tên vào event. Bên cần thông tin liên hệ có thể gọi service chuyên trách theo quyền và mục đích được đánh giá.

### 7.2. Retry, dead-letter queue và replay

Khi consumer lỗi, message có thể được gửi lại hoặc nằm lâu trong DLQ. Đây vẫn là **bản sao dữ liệu cá nhân** và có thể được đọc bởi người vận hành. Cần thiết lập TTL, quyền truy cập, quy trình xử lý lỗi, xóa khi hết điều kiện giữ và kiểm tra tác dụng của việc replay sự kiện cũ.

Nếu người học đã được xử lý yêu cầu xóa, một event cũ được replay không được vô tình tái tạo hồ sơ. Consumer cần quy tắc kiểm tra trạng thái hiện hành hoặc áp dụng sự kiện xóa/hạn chế theo thiết kế đã duyệt.

### 7.3. Log, tracing, APM và công cụ giám sát

Công cụ quan sát thường nhận `trace_id`, route, header, URL và lỗi. Một trace có thể nối request từ client qua nhiều service; nếu trace liên kết được với tài khoản, nó có thể mang dữ liệu cá nhân dù không có tên người học.

Tránh log token, session ID, nội dung request body, kết quả học tập chi tiết và thông tin nhạy cảm. Cần quản lý cấu hình lọc, quyền truy cập, hạn lưu và cả công cụ observability do bên thứ ba vận hành.

### 7.4. Database chung và truy cập trực tiếp

Hai microservice cùng đọc một database làm mờ ranh giới sở hữu. Nếu `Analytics Service` có thể tự query bảng hồ sơ của `Account Service`, cần ghi **cạnh truy cập trực tiếp**, mục đích và tập trường được đọc; không được bỏ qua chỉ vì không có network API giữa chúng.

Khi có thể, tách quyền tối thiểu qua interface rõ ràng hoặc tập dữ liệu dẫn xuất đã giới hạn trường. Việc thay đổi kiến trúc phải cân nhắc cả tính nhất quán và khả năng kiểm chứng.

### 7.5. Data warehouse và công cụ BI

ELT/CDC có thể nhân bản dữ liệu từ nhiều nguồn rồi kết hợp thành hồ sơ đầy đủ hơn. Warehouse không phải “đích kết thúc” nếu còn cung cấp dataset, dashboard, CSV, notebook hoặc mô hình máy học. Bản đồ cần ghi **nguồn, phép biến đổi, người dùng cuối và khả năng tái nhận diện**.

### 7.6. Nhà cung cấp ngoài và chuyển vùng

Một công cụ gửi email có thể lưu payload, lịch sử gửi, bounce, click tracking và log lỗi. Một nhà cung cấp hỗ trợ có thể sao chép nội dung ticket. Cần xác định nơi nhận thực tế, nhà thầu phụ nếu có, vị trí lưu, điều kiện hợp đồng và khả năng phối hợp xử lý yêu cầu dữ liệu.

Chuyển dữ liệu giữa quốc gia/khu vực có thể phát sinh nghĩa vụ pháp lý riêng; đừng suy từ tên vùng database chính rằng mọi bản sao, log hoặc backup đều ở cùng vùng.

### 7.7. Backup, snapshot và bản copy tạm

Bản sao lưu, bản xuất phục vụ debug và môi trường kiểm thử có thể tồn tại sau khi database hoạt động đã xóa dữ liệu. Cần đưa chúng vào node của bản đồ, ghi cơ chế hết hạn và hạn chế truy cập. Khi khôi phục bản sao cũ, quy trình phải đối soát để **không làm sống lại** dữ liệu đã được xóa hoặc hạn chế xử lý hợp lệ.

## 8. Cách giảm dữ liệu khi đi qua service boundary

### 8.1. Anti-pattern: truyền toàn bộ object

Giả sử `Notification Service` chỉ cần địa chỉ email và mã mẫu thông báo, nhưng `Account Service` trả toàn bộ đối tượng:

~~~json
{
  "learnerId": "demo-100",
  "displayName": "Học viên minh họa",
  "email": "learner@example.invalid",
  "phone": "0000000000",
  "dateOfBirth": "2001-01-01",
  "lastLoginIp": "192.0.2.10",
  "learningPreferences": ["security", "privacy"]
}
~~~

Dữ liệu trên hoàn toàn giả định; việc sử dụng tên trường nhạy cảm chỉ nhằm minh họa **phạm vi payload dư thừa**. Với nghiệp vụ gửi thông báo, service không cần các trường như `phone`, `dateOfBirth`, `lastLoginIp` hoặc toàn bộ sở thích học tập.

### 8.2. Pattern tốt hơn: hợp đồng theo mục đích

~~~json
{
  "recipient": "learner@example.invalid",
  "templateId": "course-reminder",
  "templateData": {
    "courseTitle": "Khóa học minh họa"
  }
}
~~~

Từ góc độ privacy, chỉ truyền các trường cần thiết, xác định người nhận và cơ chế dừng gửi khi áp dụng. Từ góc độ security, giới hạn caller được phép thực hiện thao tác, mã hóa đường truyền và không ghi payload email vào log không cần thiết.

### 8.3. Sử dụng tham chiếu một cách có kiểm soát

Một event có thể chứa `learner_ref` thay vì email. Bên cần email có thể gọi đúng service sở hữu thông tin, qua kiểm tra quyền và mục đích. Điều này làm giảm phạm vi phát tán nhưng **không tự loại bỏ tính chất dữ liệu cá nhân**: `learner_ref` vẫn có khả năng liên kết đến người học.

Đổi lại, cần tính thêm độ trễ, khả năng truy cập dữ liệu khi service nguồn gặp sự cố và nguy cơ một consumer gọi tra cứu hàng loạt. Thiết kế tốt phải xử lý đồng thời hiệu năng, an toàn và quyền riêng tư.

### 8.4. Dữ liệu tổng hợp cho báo cáo

Nếu nhu cầu chỉ là “tỷ lệ hoàn thành theo tháng”, không nhất thiết chuyển từng event nhận diện cá nhân sang mọi dashboard. Có thể tính toán trong vùng kiểm soát rồi xuất chỉ số tổng hợp phù hợp. Tuy nhiên, báo cáo nhóm nhỏ và truy vấn kết hợp vẫn có thể suy ra thông tin cá nhân; cần kiểm soát độ chi tiết và khả năng nhận diện lại.

## 9. Dùng bản đồ để thực hiện quyền của chủ thể dữ liệu

Một yêu cầu truy cập, sửa, xóa hoặc hạn chế xử lý không chỉ tác động `Account DB`. Bản đồ giúp biết cần tìm nơi nào, liên hệ service nào, bên nhận nào và loại bản sao nào.

### 9.1. Ví dụ luồng xử lý xóa dữ liệu đã đủ điều kiện

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant R as Privacy Request Service
    participant A as Account Service
    participant L as Learning Service
    participant E as Event / Consumer
    participant W as Analytics Warehouse
    participant P as Nhà cung cấp liên quan
    U->>R: Gửi yêu cầu và xác minh
    Note over R: Kiểm tra phạm vi, căn cứ và ngoại lệ giữ
    R->>A: Xử lý dữ liệu tài khoản đủ điều kiện
    R->>L: Xử lý tiến độ học đủ điều kiện
    R->>E: Đồng bộ xóa/hạn chế xử lý
    E->>W: Xóa/ẩn danh phần được xác định
    R->>P: Yêu cầu phối hợp theo nghĩa vụ áp dụng
    A-->>R: Trạng thái + kết quả
    L-->>R: Trạng thái + kết quả
    W-->>R: Kết quả qua cơ chế theo dõi
    P-->>R: Xác nhận hoặc ngoại lệ
    R-->>U: Phản hồi kết quả theo quy trình
~~~

Sơ đồ là mô hình phối hợp, không áp đặt rằng mọi loại dữ liệu luôn được xóa ngay. Một số dữ liệu có thể phải tiếp tục giữ vì nghĩa vụ hợp lệ; cần tách, hạn chế mục đích và ghi nhận ngoại lệ phù hợp.

### 9.2. Các thuộc tính cần có trong thiết kế

- **Danh mục đích xử lý:** xác định DB, cache, topic, DLQ, analytics, search index, export và bên thứ ba có dữ liệu liên quan.
- **Khả năng đối chiếu định danh:** hiểu các biến thể `account_id`, `learner_ref` và token để tìm đúng bản ghi, tránh xóa nhầm.
- **Tác vụ có thể kiểm chứng:** từng service trả trạng thái, thời gian, lý do lỗi/ngoại lệ, không chỉ một HTTP 200 từ gateway.
- **Idempotency và thử lại:** xử lý tác vụ xóa lặp lại an toàn; lỗi tạm thời phải được theo dõi đến khi có kết quả.
- **Phân biệt dữ liệu hoạt động và backup:** xây chính sách giữ backup và cách áp lại yêu cầu xóa/sửa sau restore.
- **Dấu vết tối thiểu:** giữ bằng chứng cần thiết để chứng minh đã xử lý mà không sao chép lại toàn bộ hồ sơ cá nhân.
- **Phản hồi trong thời hạn áp dụng:** đội pháp lý/quyền riêng tư xác định điều kiện và nghĩa vụ theo luật liên quan.

Một bản đồ chỉ ghi “người học → ứng dụng → database” không thể giúp làm được các công việc trên.

## 10. Lưu giữ dữ liệu theo từng bản sao, không chỉ bản gốc

Mỗi service có thể có chính sách lưu giữ khác nhau do mục đích xử lý khác nhau. Tuy nhiên, chính sách đó phải cụ thể và được phê duyệt; không được giữ vô thời hạn chỉ vì storage rẻ.

| Nơi tồn tại dữ liệu | Mục đích | Câu hỏi lưu giữ/xóa |
| --- | --- | --- |
| Account DB | Vận hành tài khoản | Khi đóng tài khoản, trường nào xóa, trường nào giữ vì nghĩa vụ hợp lệ? |
| Learning DB | Theo dõi tiến độ | Tiến độ có cần giữ sau khi chấm dứt dịch vụ không? |
| Event topic | Phân phối sự kiện | TTL topic, replay và các consumer được giới hạn ra sao? |
| Retry/DLQ | Phục hồi lỗi xử lý | Message lỗi bị giữ bao lâu? Có tự xóa và hạn quyền vận hành không? |
| Warehouse | Phân tích | Tập nào còn liên kết cá nhân? Hạn giữ và khả năng xóa/ẩn danh? |
| Search index/cache | Phục vụ truy vấn | Sau sửa/xóa nguồn, bản sao được vô hiệu hóa khi nào? |
| Log/trace | Vận hành và bảo mật | Trường nhạy cảm có được che? Hạn lưu và mục đích điều tra? |
| Backup/snapshot | Khôi phục | Chu kỳ hết hạn, vùng lưu và áp lại yêu cầu dữ liệu sau restore? |
| Nhà cung cấp ngoài | Dịch vụ thuê ngoài | Điều kiện giữ, nhà thầu phụ, xóa khi kết thúc hợp đồng/yêu cầu áp dụng? |

**Quy tắc quan trọng:** theo dõi *mục đích và vòng đời của từng nơi nhận*. Không mặc định thời hạn của database chính sẽ tự lan tới queue, log, warehouse hoặc bên thứ ba. Một job xóa đạt trạng thái thành công phải có bằng chứng tương ứng với phạm vi đã cam kết.

## 11. Đánh giá tác động quyền riêng tư tại các điểm giao cắt

Bản đồ service boundary là đầu vào để làm **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** khi phù hợp. Nó làm lộ những thay đổi có thể khó thấy trong một pull request cục bộ: thêm một consumer, đưa dữ liệu sang đối tác mới, kết hợp hai tập dữ liệu hoặc lưu payload lâu hơn.

### Ví dụ bảng rủi ro theo cạnh

| Rủi ro | Luồng liên quan | Tác động có thể xảy ra | Biện pháp xem xét |
| --- | --- | --- | --- |
| Email bị phát cho mọi subscriber | Learning → Broker → Consumers | Mở rộng số người và hệ thống có thể nhận diện người học | Loại email khỏi event; dùng tham chiếu và tra cứu có kiểm soát. |
| Kho phân tích gộp điểm học và lịch truy cập | Learning/Account → Warehouse | Xây hồ sơ hành vi vượt mục đích hoặc dẫn đến suy luận bất lợi | Đánh giá mục đích, căn cứ và mức dữ liệu cần; giới hạn người xem và thời hạn. |
| DLQ chứa message nhiều năm | Service → Queue → DLQ | Dữ liệu cá nhân vẫn tồn tại ngoài dự kiến | TTL, quyền tối thiểu, giám sát tồn đọng, xóa khi hết thời hạn. |
| Đối tác tiếp tục giữ payload | Notification → Vendor | Mất quyền kiểm soát hoặc không hoàn tất yêu cầu xóa | Thỏa thuận xử lý, rà soát điều kiện giữ và cơ chế phối hợp yêu cầu. |
| Restore tái tạo dữ liệu đã xóa | DB → Backup → Restore | Đảo ngược kết quả thực hiện quyền của cá nhân | Ghi và tái áp dụng sự kiện xóa/hạn chế theo quy trình kiểm chứng. |
| Trace ghi định danh và URL chi tiết | Gateway/Service → APM | Bộc lộ hành vi và định danh ở hệ thống observability | Che dữ liệu, giảm trường và hạn lưu, hạn truy cập. |

Khi đánh giá cần xem **khả năng xảy ra và mức độ tác động đối với cá nhân**; các biện pháp kỹ thuật như TLS, mã hóa, phân quyền chỉ giải quyết một phần. Tình huống truy cập được cấp đúng quyền nhưng xử lý sai mục đích vẫn là rủi ro privacy.

**Khi nào cần đánh giá lại?** Khi có loại dữ liệu mới, mục đích mới, kết hợp tập dữ liệu, phân tích ở mức cá nhân sâu hơn, thay đổi vùng lưu, nhà cung cấp mới, consumer mới hoặc cơ chế lưu giữ/xóa thay đổi. Việc DPIA có bắt buộc theo luật hay không phải được xác định theo từng bối cảnh.

## 12. Quản trị chất lượng và cập nhật bản đồ theo thay đổi code

Để bản đồ không “chết” sau lần khảo sát đầu tiên, mỗi thay đổi cần có đường cập nhật hồ sơ:

~~~mermaid
flowchart TD
    C["Thay đổi tính năng, API,<br/>schema, consumer hoặc vendor"] --> Q{"Có thay đổi dữ liệu cá nhân,<br/>mục đích hay điểm nhận?"}
    Q -->|"Không"| S["Ghi xác nhận phạm vi đánh giá"]
    Q -->|"Có"| M["Cập nhật node, edge,<br/>fields và metadata"]
    M --> P["Review privacy:<br/>mục đích, dữ liệu tối thiểu,<br/>quyền, retention, bên nhận"]
    M --> T["Review security:<br/>identity, access, transmission,<br/>logging, threat model"]
    P --> D{"Rủi ro đã được xử lý<br/>và điều kiện đáp ứng?"}
    T --> D
    D -->|"Chưa"| F["Sửa thiết kế hoặc<br/>giảm phạm vi xử lý"]
    F --> M
    D -->|"Có"| R["Phê duyệt triển khai<br/>và lưu dấu vết đánh giá"]
    R --> O["Đối chiếu vận hành<br/>và rà soát định kỳ"]
    S --> O
~~~

### 12.1. Tín hiệu kỹ thuật có thể tự động phát hiện

Không phải mọi câu hỏi privacy đều tự động hóa được, nhưng có thể phát hiện nhiều **thay đổi cấu trúc**:

- Schema API/event thêm trường như `email`, `phone`, `birth_date`, `address` hoặc dữ liệu hành vi mới.
- Consumer mới đăng ký topic chứa dữ liệu gắn với người học.
- Có webhook, SDK, outbound domain hoặc dịch vụ cloud mới.
- Job ETL tạo bảng dẫn xuất mới; view hoặc dashboard tăng quyền tải bản ghi.
- Cấu hình log/trace thay đổi khiến request/response body được ghi.
- Backup thêm vùng lưu, thay đổi thời hạn hoặc xuất hiện bản sao mới.
- Luồng xóa thiếu consumer, task lỗi kéo dài hoặc restore làm lộ trạng thái cũ.

Những tín hiệu này nên tạo yêu cầu review hoặc cập nhật data map. Chúng **không tự kết luận** hoạt động xử lý hợp lệ hay bất hợp lệ; con người vẫn phải đánh giá mục đích và tác động.

### 12.2. Một số chỉ số hữu ích

| Chỉ số | Cách diễn giải |
| --- | --- |
| Tỷ lệ service có chủ sở hữu và phân loại dữ liệu | Độ bao phủ quản trị dữ liệu ở cấp thành phần. |
| Tỷ lệ cạnh có trường, mục đích, đích và nơi lưu rõ | Chất lượng thực dụng của data map. |
| Số luồng ra bên thứ ba chưa được review | Điểm cần ưu tiên xác minh trách nhiệm và nghĩa vụ. |
| Tỷ lệ topic/queue có TTL và chủ sở hữu | Khả năng kiểm soát bản sao sự kiện. |
| Số dataset và bản sao chưa có retention policy | Rủi ro lưu giữ không giới hạn. |
| Tỷ lệ yêu cầu xóa hoàn tất ở các đích liên quan | Khả năng thực thi quyền xuyên service. |
| Số thay đổi schema/consumer chưa được phản ánh vào bản đồ | Mức độ sai lệch giữa tài liệu và vận hành. |

Đo theo tỷ lệ, trạng thái và định danh kỹ thuật phù hợp; không tạo một hệ thống telemetry mới thu thập toàn bộ dữ liệu cá nhân chỉ để thống kê việc tuân thủ.

## 13. Bài tập tình huống: thêm service “Gợi ý khóa học”

Nhóm sản phẩm muốn xây `Recommendation Service` bằng cách kết hợp tiến độ học và hành vi truy cập. Thiết kế ban đầu dự kiến:

1. `Learning Service` gửi đầy đủ `user_profile` cùng mỗi sự kiện hoàn thành.
2. `API Gateway` ghi toàn bộ request body để hỗ trợ debug.
3. `Analytics Service` ghi sự kiện mức cá nhân vào warehouse.
4. `Recommendation Service` đọc warehouse và xuất điểm gợi ý.
5. Một dịch vụ ngoài nhận dữ liệu chi tiết để thử mô hình.
6. Khi người dùng xóa tài khoản, chỉ `Account DB` được xóa.

### 13.1. Yêu cầu thực hiện

Hãy tìm tất cả các cạnh chính cần đưa vào bản đồ, loại bản sao bị bỏ sót và câu hỏi privacy chưa được trả lời.

### 13.2. Gợi ý giải quyết

| Cạnh/đích | Lỗ hổng trong bản đồ ban đầu | Hướng xử lý |
| --- | --- | --- |
| Learning → Event Broker | Payload chứa toàn bộ profile không cần cho cập nhật tiến độ | Chỉ phát trường cần thiết; xác định mục đích và consumer được duyệt. |
| Gateway → Log/APM | Request body có thể chứa định danh và dữ liệu học tập | Giảm và che dữ liệu trong log; đặt hạn lưu và quyền xem. |
| Broker → Analytics → Warehouse | Các bản sao và biến đổi chưa có bản đồ đến đích cuối | Ghi topic, consumer, dataset, quyền, retention và dữ liệu dẫn xuất. |
| Warehouse → Recommendation | Sử dụng lại dữ liệu cho mục đích dự đoán chưa được xác định | Kiểm tra tính cần thiết, căn cứ xử lý, minh bạch và tác động suy luận. |
| Recommendation → External Model Provider | Chưa rõ nơi nhận, trường chuyển, vùng xử lý và điều kiện xóa | Đánh giá nhà cung cấp, giới hạn payload, nghĩa vụ và bảo vệ phù hợp. |
| Xóa tài khoản → Các kho/bên nhận | Xóa nguồn chính nhưng còn dữ liệu ở broker, warehouse, cache, log, nhà cung cấp và backup | Thiết kế workflow xóa xuyên service, xử lý ngoại lệ, theo dõi và phục hồi. |

### 13.3. Thiết kế điều chỉnh

- **Giới hạn mục đích:** xác định gợi ý dựa trên dữ liệu nào; xem xét phương án ít dữ liệu hơn, như tiến độ học và sở thích do người dùng chọn.
- **Giảm lan truyền:** không phát nguyên profile vào broker; không sao chép email sang các service phân tích không cần gửi email.
- **Minh bạch và quyền:** mô tả mục đích gợi ý, vai trò các bên nhận và cơ chế thực hiện quyền áp dụng.
- **Kiểm soát truy cập:** hạn scope của consumer, đối tác, warehouse, API và truy cập dữ liệu theo mục đích.
- **Lưu giữ:** có quy tắc cho event, DLQ, dataset và kết quả gợi ý, kèm điều kiện kết thúc.
- **Đánh giá tác động:** xem xét nguy cơ suy luận sai, theo dõi hành vi và ảnh hưởng đến người học trước khi tăng mức độ cá nhân hóa.
- **Duy trì bản đồ:** bổ sung `flow_id`, owner, metadata, bằng chứng review và điều kiện đánh giá lại khi có nguồn dữ liệu/đối tác mới.

Một sơ đồ “đã đúng” chỉ mô tả kiến trúc mong muốn. Cần **xác minh theo triển khai thực tế** để biết tất cả bản sao và đường truyền đã được nhận diện.

## 14. Checklist review một service boundary

Khi thiết kế, kiểm tra code hoặc mở kết nối mới, dùng các câu hỏi sau:

### Xác định luồng

- [ ] Đã xác định rõ service gửi, service nhận, API/topic/job và thời điểm truyền.
- [ ] Đã phân loại từng trường có thể nhận diện cá nhân, kể cả ID giả danh, metadata và kết quả suy luận.
- [ ] Đã ghi luồng response, webhook callback, retry, DLQ, log, trace, cache và các bản sao dẫn xuất.
- [ ] Đã biết node/edge nào ra ngoài tổ chức hoặc chuyển qua vùng xử lý khác.

### Mục đích và thiết kế privacy

- [ ] Mỗi luồng có mục đích cụ thể, được duyệt, có người chịu trách nhiệm.
- [ ] Đã đánh giá căn cứ xử lý và yêu cầu thông báo/lựa chọn theo pháp luật áp dụng.
- [ ] Các trường gửi là tối thiểu cho mục đích; không chia sẻ toàn bộ object vì thuận tiện kỹ thuật.
- [ ] Bên nhận không tự mở rộng mục đích hoặc sao chép dữ liệu khi chưa được đánh giá.
- [ ] Đã cân nhắc giảm độ chi tiết, xử lý cục bộ, thống kê tổng hợp hoặc giả danh hóa phù hợp.

### Kiểm soát và vòng đời

- [ ] Đã có xác thực, phân quyền tối thiểu, bảo vệ truyền/lưu và logging phù hợp.
- [ ] Đã biết dữ liệu được giữ ở đâu, bao lâu và do ai vận hành.
- [ ] Có quy trình xóa/ẩn danh hoặc hạn chế dữ liệu tại các đích đủ điều kiện, kể cả bên xử lý.
- [ ] Có cách xử lý bản sao từ backup và dữ liệu replay sau khi yêu cầu quyền có hiệu lực.
- [ ] Luồng mới/được thay đổi đã được xem xét rủi ro và đánh giá tác động phù hợp.

### Duy trì và chứng minh

- [ ] Bản đồ có ID ổn định, chủ sở hữu, ngày review và liên kết với hợp đồng API/schema.
- [ ] Có cách phát hiện consumer, trường, vendor hoặc nơi lưu mới ngoài dự kiến.
- [ ] Có bằng chứng kiểm tra thực tế và quy trình cập nhật khi thay đổi kiến trúc.

## Ghi nhớ

**Lập bản đồ dữ liệu qua service boundary là theo dõi hành trình và mục đích của dữ liệu cá nhân, không chỉ vẽ kết nối giữa các microservice.** Một luồng phải được mô tả từ nguồn đến mọi nơi nhận, kể cả event, cache, log, kho phân tích, backup và nhà cung cấp ngoài, với các thông tin về trường dữ liệu, mục đích, quyền, lưu giữ, xóa và người chịu trách nhiệm. Bản đồ chính xác là nền tảng để thực hiện **Privacy by Design**, hạn chế thu thập/chia sẻ, cung cấp thông báo minh bạch, đáp ứng quyền chủ thể dữ liệu và đánh giá tác động quyền riêng tư trong hệ thống phân tán.
