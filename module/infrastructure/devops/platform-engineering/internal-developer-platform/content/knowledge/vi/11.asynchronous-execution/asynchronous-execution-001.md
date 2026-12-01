# Tách tiếp nhận yêu cầu khỏi worker thực thi có quyền hạn chế

Trong Internal Developer Platform (IDP), một yêu cầu tự phục vụ thường kích hoạt nhiều thao tác có thời gian xử lý không ổn định: tạo repository, cấp namespace, dựng cơ sở dữ liệu, cấu hình pipeline, triển khai dịch vụ hoặc thu hồi tài nguyên. Nếu API tiếp nhận phải chờ toàn bộ chuỗi thao tác hoàn tất, thời gian phản hồi của API sẽ phụ thuộc vào hệ thống bên dưới. Một lần triển khai kéo dài, một API đám mây bị giới hạn tốc độ hoặc một worker gặp sự cố có thể làm nghẽn cả luồng tiếp nhận yêu cầu.

Thiết kế phù hợp là tách **tiếp nhận yêu cầu** khỏi **thực thi công việc**. Thành phần tiếp nhận xác thực người gọi, kiểm tra yêu cầu, ghi nhận công việc và đưa công việc vào hàng đợi. Một worker độc lập nhận công việc rồi thực hiện các bước đã được cho phép. Worker chỉ có quyền trên đúng hành động và phạm vi tài nguyên cần thiết. Người dùng nhận mã công việc ngay sau khi yêu cầu được chấp nhận, sau đó theo dõi trạng thái hoặc yêu cầu hủy.

Mô hình này giúp IDP cung cấp trải nghiệm self-service nhất quán trong khi vẫn kiểm soát quyền truy cập, khả năng phục hồi và tải của nền tảng. Nó đặc biệt hữu ích khi các thao tác provisioning và deployment mất từ vài giây đến vài phút, cần thử lại khi dịch vụ phụ thuộc tạm thời lỗi, hoặc phải chạy trong môi trường cô lập.

## Mục tiêu thiết kế

Một luồng thực thi bất đồng bộ trong IDP cần đáp ứng đồng thời các mục tiêu sau:

- **Phản hồi nhanh:** API trả về sau khi đã ghi nhận yêu cầu hợp lệ, không giữ kết nối HTTP trong suốt thời gian provisioning.
- **Tách biệt lỗi:** worker hoặc hệ thống đích gặp sự cố không làm API tiếp nhận ngừng phục vụ các yêu cầu mới.
- **Quyền tối thiểu:** worker chỉ được gọi các API, thao tác và tài nguyên nằm trong phạm vi công việc được giao.
- **Theo dõi được:** mỗi yêu cầu có định danh, trạng thái, dấu vết thực thi và kết quả có thể tra cứu.
- **Chịu lỗi:** công việc có thể được giao lại, thử lại có giới hạn và chuyển sang vùng xử lý lỗi khi không thể hoàn tất.
- **Kiểm soát tải:** nền tảng có thể giới hạn số worker, số công việc đồng thời và tốc độ gọi hệ thống phụ thuộc.

Không nên xem hàng đợi là nơi thực hiện chính sách bảo mật. Hàng đợi chỉ vận chuyển thông điệp. Quyền được thực hiện một hành động phải được quyết định bởi lớp tiếp nhận và được worker kiểm tra lại theo chính sách áp dụng tại thời điểm chạy.

## Các thành phần và ranh giới trách nhiệm

Một kiến trúc cơ bản gồm bốn thành phần: API tiếp nhận, kho trạng thái công việc, message broker và nhóm worker. Kho trạng thái là nguồn dữ liệu chuẩn để đọc trạng thái; broker chỉ đảm nhiệm việc đánh thức và phân phối worker.

| Thành phần | Trách nhiệm | Quyền nên có |
| --- | --- | --- |
| API tiếp nhận (intake API) | Xác thực danh tính, kiểm tra schema, kiểm tra quyền và policy, tạo job, trả mã job | Đọc thông tin danh tính và catalog; tạo bản ghi job; ghi outbox hoặc publish theo cơ chế tin cậy. Không cần quyền triển khai tài nguyên |
| Job store | Lưu trạng thái, chủ thể yêu cầu, phạm vi, thời hạn, kết quả và lịch sử chuyển trạng thái | Chỉ các service được cấp quyền mới được đọc hoặc cập nhật những trường tương ứng |
| Message broker | Phân phối thông báo job sẵn sàng tới worker | API được gửi thông điệp; worker chỉ được đọc đúng queue hoặc subscription của mình |
| Worker | Nhận job, kiểm tra điều kiện thực thi, lấy thông tin xác thực ngắn hạn và gọi handler được cho phép | Chỉ có capability cần cho loại job và phạm vi tài nguyên tương ứng |

Có thể tách worker theo loại công việc hoặc miền quyền hạn. Ví dụ, worker tạo namespace Kubernetes không nhất thiết phải có quyền quản lý billing hoặc đọc secret của mọi ứng dụng. Nếu nhiều loại job dùng chung một worker, handler vẫn cần ánh xạ từng loại job tới tập quyền riêng; không cấp một service account rộng chỉ để thuận tiện vận hành.

### Luồng xử lý tổng quát

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant API as Intake API
    participant DB as Job Store
    participant Q as Message Broker
    participant W as Restricted Worker
    participant Target as Platform APIs

    Dev->>API: Gửi yêu cầu self-service
    API->>API: Xác thực, kiểm tra schema và policy
    API->>DB: Ghi job + outbox trong một transaction
    API-->>Dev: 202 Accepted + job_id
    DB-->>Q: Publisher phát thông điệp từ outbox
    Q-->>W: Phân phối job_id
    W->>DB: Claim job và đọc dữ liệu chuẩn
    W->>W: Kiểm tra quyền, scope, hạn dùng và trạng thái
    W->>Target: Thực thi handler với credential giới hạn
    Target-->>W: Kết quả thao tác
    W->>DB: Ghi trạng thái và kết quả
    Dev->>API: Tra cứu job_id
    API->>DB: Đọc trạng thái
    API-->>Dev: Trạng thái hiện tại và kết quả được phép xem
```

API tiếp nhận không chuyển một chuỗi lệnh tùy ý cho worker. Nó tạo một yêu cầu có cấu trúc, ví dụ `provision-service`, kèm tham số đã được kiểm tra. Worker chọn handler từ danh sách cho phép dựa trên loại công việc. Cách này giữ ranh giới tin cậy rõ ràng và tránh biến queue thành một kênh thực thi lệnh từ xa.

## Thiết kế API tiếp nhận

API nên biểu diễn thao tác dài hạn như một tài nguyên job. Một hợp đồng phổ biến có thể gồm:

```http
POST /v1/platform/jobs
Idempotency-Key: 8e4d2c7a-...
Content-Type: application/json
```

```json
{
  "operation": "provision-service",
  "project": "payments",
  "service_name": "ledger-api",
  "template": {
    "id": "http-service",
    "version": "3.2.1"
  },
  "parameters": {
    "runtime": "java",
    "environment": "development"
  }
}
```

Nếu yêu cầu hợp lệ và đã được ghi nhận bền vững, API trả về `202 Accepted` cùng mã định danh:

```http
HTTP/1.1 202 Accepted
Location: /v1/platform/jobs/job_01J...
```

```json
{
  "job_id": "job_01JABCDEF",
  "status": "QUEUED",
  "status_url": "/v1/platform/jobs/job_01JABCDEF"
}
```

`202 Accepted` có nghĩa là nền tảng đã nhận trách nhiệm xử lý yêu cầu; nó không có nghĩa tài nguyên đã được tạo thành công. API chỉ nên trả `202` sau khi bản ghi job và ý định phát thông điệp đã được lưu bền vững. Nếu lưu thất bại, trả lỗi phù hợp để client có thể thử lại bằng cùng `Idempotency-Key`.

Các endpoint thường gặp:

| Endpoint | Mục đích |
| --- | --- |
| `POST /v1/platform/jobs` | Tạo yêu cầu bất đồng bộ |
| `GET /v1/platform/jobs/{job_id}` | Đọc trạng thái và kết quả mà người gọi được phép xem |
| `POST /v1/platform/jobs/{job_id}/cancel` | Gửi yêu cầu hủy nếu job còn ở trạng thái có thể hủy |
| `GET /v1/platform/jobs/{job_id}/events` | Đọc lịch sử sự kiện nếu sản phẩm cần hiển thị tiến trình chi tiết |

Client cần xử lý các kết quả khác nhau: `400` cho dữ liệu sai định dạng, `401` khi chưa xác thực, `403` khi không có quyền, `409` khi khóa idempotency được dùng lại với nội dung khác, `429` khi bị giới hạn tốc độ và `5xx` khi dịch vụ tiếp nhận gặp lỗi tạm thời. Không trả thông tin nội bộ như token, câu lệnh đã chạy hoặc stack trace trong phản hồi công khai.

## Ghi nhận job và thiết kế thông điệp

Một job nên lưu tối thiểu các trường sau:

| Trường | Ý nghĩa |
| --- | --- |
| `job_id` | Định danh duy nhất, không mang ý nghĩa quyền hạn |
| `operation` | Tên hành động thuộc allowlist, chẳng hạn `provision-service` |
| `requested_by` | Danh tính người hoặc workload khởi tạo |
| `tenant_id`, `project_id` | Phạm vi sở hữu và phân vùng dữ liệu |
| `resource_scope` | Tài nguyên hoặc phạm vi mà job được phép tác động |
| `template_id`, `template_version` | Phiên bản template đã được chọn tại lúc tiếp nhận |
| `parameters_ref` | Tham chiếu tới dữ liệu đầu vào đã lưu an toàn; không phải nơi chứa secret dạng rõ |
| `policy_version` | Phiên bản policy dùng để giải thích quyết định lúc tiếp nhận |
| `status`, `attempt` | Trạng thái hiện tại và số lần thực thi |
| `created_at`, `started_at`, `updated_at`, `expires_at` | Mốc thời gian và hạn xử lý |
| `trace_id`, `correlation_id` | Liên kết log, trace và sự kiện giữa các thành phần |
| `result_ref`, `error_code` | Tham chiếu kết quả hoặc mã lỗi đã chuẩn hóa |

Thông điệp trên broker nên nhỏ và ổn định, thường chỉ cần `job_id`, loại sự kiện, phiên bản schema và mã tương quan. Worker dùng `job_id` để đọc dữ liệu chuẩn từ job store. Không nên coi nội dung message là nguồn sự thật hoặc tin các trường quyền hạn chỉ vì message đến từ queue.

Không đưa mật khẩu, access token, private key hoặc secret dài hạn vào message, log hay metadata job. Nếu worker cần secret để thực hiện công việc, lưu secret trong secret manager và cấp quyền đọc có giới hạn theo workload, job hoặc tài nguyên. Ưu tiên credential ngắn hạn được cấp ngay trước khi thực thi và hết hạn sau khi hoàn thành.

### Tránh mất job giữa database và broker

Một lỗi phổ biến xảy ra khi API ghi job vào database rồi publish message bằng hai thao tác độc lập. Nếu database commit thành công nhưng publish thất bại, job tồn tại nhưng không worker nào nhận được. Nếu publish thành công rồi transaction database rollback, worker nhận một message không có job hợp lệ.

Transactional outbox giải quyết khoảng hở này: trong cùng một transaction, API ghi bản ghi job và một bản ghi outbox. Một publisher riêng đọc các bản ghi outbox chưa gửi, publish thông điệp và đánh dấu đã gửi. Publisher có thể gửi lặp khi gặp lỗi giữa publish và cập nhật outbox, vì vậy worker vẫn phải xử lý message theo cách idempotent.

## Vòng đời và trạng thái của job

Nên định nghĩa state machine tường minh để API, worker và giao diện developer portal hiểu cùng một trạng thái.

| Trạng thái | Ý nghĩa | Chuyển tiếp thường gặp |
| --- | --- | --- |
| `ACCEPTED` | Đã ghi nhận yêu cầu, chưa sẵn sàng cho worker | `QUEUED`, `REJECTED`, `EXPIRED` |
| `QUEUED` | Đang chờ worker nhận | `RUNNING`, `CANCELLED`, `EXPIRED` |
| `RUNNING` | Worker đang thực thi | `SUCCEEDED`, `RETRY_WAIT`, `FAILED`, `CANCEL_REQUESTED` |
| `RETRY_WAIT` | Đợi đến thời điểm thử lại | `QUEUED`, `FAILED`, `CANCELLED`, `EXPIRED` |
| `CANCEL_REQUESTED` | Đã ghi nhận yêu cầu hủy, worker cần dừng an toàn | `CANCELLED`, `SUCCEEDED`, `FAILED` |
| `SUCCEEDED` | Các bước bắt buộc đã hoàn tất | Trạng thái kết thúc |
| `FAILED` | Không thể hoàn tất sau khi áp dụng chính sách thử lại | Trạng thái kết thúc |
| `CANCELLED` | Công việc đã dừng và được ghi nhận là đã hủy | Trạng thái kết thúc |
| `EXPIRED` | Job quá hạn trước khi bắt đầu hoặc hoàn tất theo chính sách | Trạng thái kết thúc hoặc cần xử lý thủ công |
| `REJECTED` | Bị từ chối trước khi đưa vào thực thi | Trạng thái kết thúc |

Không phải hệ thống nào cũng cần mọi trạng thái trên. Điều quan trọng là định nghĩa rõ trạng thái nào là kết thúc, thành phần nào được phép chuyển trạng thái và điều kiện của từng chuyển tiếp. Cập nhật trạng thái nên dùng optimistic concurrency, version hoặc compare-and-set để hai worker không cùng ghi đè kết quả của nhau.

Trạng thái `CANCEL_REQUESTED` thể hiện yêu cầu hủy đã được nhận, chưa khẳng định công việc đã dừng. Một thao tác gọi API bên ngoài có thể đã hoàn tất trước khi worker nhận tín hiệu hủy. Giao diện cần phản ánh đúng khác biệt này để người dùng không tưởng rằng tài nguyên chắc chắn chưa được tạo.

## Giới hạn quyền của worker

Nguyên tắc least privilege cần được áp dụng ở nhiều lớp. Chỉ giới hạn quyền trong code là chưa đủ nếu process vẫn chạy bằng một service account có quyền quản trị toàn bộ cluster hoặc tài khoản cloud của cả tổ chức.

**Giới hạn hành động.** Worker chỉ nhận các operation đã đăng ký, ví dụ `create-repository`, `provision-database` hoặc `deploy-service`. Mỗi operation ánh xạ tới một handler có schema đầu vào, tập API được phép gọi và điều kiện policy cụ thể. Không hỗ trợ trường `command` chứa shell tùy ý từ client. Nếu cần chạy build hoặc script do người dùng cung cấp, hãy chạy trong môi trường build sandbox riêng với giới hạn CPU, bộ nhớ, thời gian, filesystem và network.

**Giới hạn danh tính.** Mỗi nhóm worker nên dùng workload identity hoặc service account riêng. Credential nên ngắn hạn, được cấp cho một job hoặc một phạm vi tài nguyên, có audience và thời hạn rõ ràng. Tránh chia sẻ access key dài hạn giữa nhiều worker. Nếu một worker bị xâm nhập, phạm vi thiệt hại cần bị giới hạn bởi quyền của chính workload đó.

**Giới hạn tài nguyên.** Ràng buộc quyền theo tenant, project, namespace, repository hoặc resource ID. Ví dụ, worker của project `payments` không được phép dùng `project_id` do message tự khai báo để chuyển sang project `identity`. Worker phải đọc job chuẩn, xác minh chủ thể, scope và quyền truy cập, rồi mới lấy credential phù hợp.

**Cô lập thực thi.** Với công việc có thể chạy mã hoặc xử lý dữ liệu không tin cậy, dùng container hoặc sandbox riêng, filesystem chỉ ghi ở vùng cần thiết, chạy non-root, giới hạn capability của kernel, áp dụng seccomp/AppArmor hoặc cơ chế tương đương, giới hạn egress và đặt quota. Worker xử lý provisioning theo handler cố định có thể dùng mức cô lập khác với worker chạy mã do người dùng cung cấp.

**Giới hạn kết nối.** Network policy nên chỉ cho phép worker truy cập broker, job store, secret manager và các API đích cần thiết. Không mặc định cho phép kết nối tới mọi địa chỉ nội bộ. Kiểm soát egress giúp giảm nguy cơ rò rỉ dữ liệu và truy cập dịch vụ metadata ngoài ý muốn.

## Kiểm tra quyền ở thời điểm thực thi

Quyền của người yêu cầu có thể thay đổi trong lúc job chờ queue. Một thành viên có thể bị xóa khỏi project, một service có thể bị khóa hoặc policy có thể được cập nhật. Vì vậy, kết quả kiểm tra tại thời điểm tiếp nhận không phải lúc nào cũng đủ để cấp quyền thực thi sau đó.

Worker nên thực hiện các bước sau trước khi tác động tới hệ thống đích:

1. Đọc job từ job store và xác minh trạng thái, hạn dùng, số lần thử cùng phiên bản schema.
2. Xác minh operation nằm trong allowlist và handler tương ứng đang được bật.
3. Xác minh `requested_by`, tenant, project và resource scope; không lấy danh tính hay scope từ dữ liệu không đáng tin trong message.
4. Đánh giá lại các policy bắt buộc tại thời điểm thực thi, đặc biệt với hành động nhạy cảm hoặc job đã chờ lâu.
5. Cấp credential ngắn hạn chỉ cho các API và tài nguyên cần thiết.
6. Thực thi handler, ghi audit event và thu hồi hoặc để credential tự hết hạn.

Để tránh thay đổi hành vi ngoài dự kiến khi template hoặc policy được cập nhật, job nên ghim phiên bản template và lưu dấu vết phiên bản policy. Chính sách có thể quy định job phải chạy theo phiên bản đã duyệt lúc tiếp nhận hoặc phải bị từ chối nếu policy mới không còn cho phép. Quyết định này cần rõ ràng theo loại operation; worker không nên tự động lấy phiên bản template mới nhất rồi áp dụng cho một yêu cầu cũ.

## Độ tin cậy: giao nhận, thử lại và tính idempotent

Hầu hết message broker phổ biến cung cấp ngữ nghĩa giao nhận ít nhất một lần (at-least-once) hoặc có thể phát lại message khi worker mất kết nối. Vì vậy một job có thể được giao nhiều lần. Không nên dựa vào giả định “mỗi job chỉ chạy đúng một lần”. Hãy thiết kế handler idempotent: cùng một `job_id` hoặc operation key được xử lý lặp không tạo thêm tài nguyên ngoài ý muốn.

Một số kỹ thuật hữu ích:

- Đặt unique constraint cho khóa idempotency của yêu cầu trong phạm vi người gọi hoặc project.
- Khi nhận message, worker claim job bằng transaction, lease hoặc cơ chế compare-and-set; chỉ worker giữ lease hợp lệ mới được cập nhật trạng thái thực thi.
- Gửi idempotency key xuống API đích nếu API đó hỗ trợ. Nếu không, kiểm tra trạng thái tài nguyên trước khi tạo và thiết kế thao tác có thể hội tụ về trạng thái mong muốn.
- Dùng retry có giới hạn với exponential backoff và jitter cho lỗi tạm thời như timeout, `429` hoặc `5xx`.
- Không tự động retry lỗi đầu vào, lỗi quyền hoặc policy violation; các lỗi này thường cần người yêu cầu sửa dữ liệu hoặc quản trị viên xử lý.
- Sau số lần thử tối đa, chuyển job sang `FAILED` hoặc dead-letter queue (DLQ), lưu mã lỗi có thể phân loại và cung cấp quy trình điều tra.

Lease hoặc visibility timeout phải dài hơn khoảng xử lý dự kiến hoặc được gia hạn bằng heartbeat. Nếu worker chết, lease hết hạn để worker khác có thể tiếp quản. Worker cũ nếu sống lại phải kiểm tra lease/version trước khi ghi kết quả để tránh hai tiến trình cùng điều khiển một job.

Không có cơ chế retry nào tự động làm cho một chuỗi thao tác nhiều bước trở thành transaction nguyên tử. Ví dụ, tạo repository thành công nhưng cấu hình pipeline thất bại. Handler cần xác định bước nào có thể chạy lại, bước nào cần bù trừ (compensation), và khi nào phải dừng để con người can thiệp. Ghi lại tiến trình theo từng bước giúp việc tiếp tục hoặc khôi phục an toàn hơn.

## Hủy, timeout và kết quả từng phần

Hủy job là một yêu cầu điều khiển, không phải thao tác xóa message khỏi queue. Khi nhận lệnh hủy, API kiểm tra người gọi có quyền quản lý job, cập nhật trạng thái sang `CANCEL_REQUESTED` và phát tín hiệu cho worker. Worker kiểm tra tín hiệu tại các ranh giới an toàn giữa các bước. Nếu hệ thống đích hỗ trợ hủy thao tác đang chạy, worker có thể gọi API tương ứng.

Mỗi operation cần định nghĩa rõ:

- timeout tổng thể và timeout cho từng lời gọi phụ thuộc;
- các điểm có thể kiểm tra yêu cầu hủy;
- thao tác bù trừ nếu đã tạo một phần tài nguyên;
- trạng thái và kết quả khi không thể hủy vì thao tác đã hoàn tất;
- cách xử lý khi worker mất liên lạc với job store trong lúc thực thi.

Không nên giữ job ở `RUNNING` vô thời hạn. Heartbeat, lease, deadline và bộ quét job quá hạn giúp phát hiện worker chết hoặc công việc bị treo. Khi timeout, hệ thống cần phân biệt lỗi có thể thử lại, lỗi không thể thử lại và trạng thái không xác định của hệ thống đích. Với trạng thái không xác định, hãy đối soát tài nguyên trước khi chạy lại để tránh tạo trùng.

## Ví dụ: yêu cầu tạo dịch vụ mới

Một developer chọn template `http-service` trong service catalog và yêu cầu tạo `ledger-api` cho project `payments`.

1. Developer portal gửi yêu cầu tới intake API cùng access token và `Idempotency-Key`.
2. API xác thực người dùng, kiểm tra người dùng có quyền tạo service trong project `payments`, kiểm tra tên service và tham số theo schema của template phiên bản `3.2.1`.
3. API ghi job ở trạng thái `QUEUED` cùng bản ghi outbox trong một transaction, rồi trả `202 Accepted` và `job_id`.
4. Publisher phát message chứa `job_id` tới queue dành cho provisioning worker.
5. Worker claim job, đọc tham số đã lưu, kiểm tra lại quyền trên project và policy hiện hành.
6. Identity service cấp credential ngắn hạn chỉ cho phép tạo repository và tài nguyên cần thiết trong project `payments`.
7. Handler tạo repository, cấu hình pipeline và đăng ký service trong catalog. Mỗi bước ghi tiến trình để có thể tiếp tục an toàn khi retry.
8. Worker ghi `SUCCEEDED` cùng các URL kết quả đã được lọc, sau đó xác nhận message với broker.
9. Developer portal truy vấn job và hiển thị liên kết repository cùng trạng thái hoàn tất.

Nếu bước cấu hình pipeline trả về `503`, worker ghi nhận lỗi tạm thời, giải phóng lease theo chính sách và lên lịch thử lại. Lần chạy sau kiểm tra repository đã tồn tại và tiếp tục từ bước chưa hoàn tất. Nếu người dùng mất quyền project trước khi worker bắt đầu, worker từ chối thực thi và ghi mã lỗi quyền; job không được phép tiếp tục chỉ vì API đã chấp nhận yêu cầu trước đó.

## Pseudocode cho intake và worker

Đoạn mã sau mô tả ranh giới trách nhiệm, không gắn với một framework hay broker cụ thể.

```python
def submit_job(request, principal, idempotency_key):
    operation = allowlisted_operation(request.operation)
    validate_schema(operation.input_schema, request.parameters)
    authorize(principal, operation, request.project, request.resource_scope)

    with database.transaction():
        existing = jobs.find_by_idempotency_key(principal.id, idempotency_key)
        if existing:
            ensure_same_request(existing, request)
            return accepted_response(existing)

        job = jobs.insert(
            operation=operation.name,
            requested_by=principal.id,
            project=request.project,
            resource_scope=request.resource_scope,
            template_version=request.template.version,
            parameters_ref=secure_store(request.parameters),
            status="QUEUED",
            idempotency_key=idempotency_key,
        )
        outbox.insert(event_type="JOB_READY", job_id=job.id)

    return accepted_response(job)


def execute_job(job_id, worker_identity):
    job = jobs.claim_with_lease(job_id, worker_identity)
    if job is None:
        return  # Job đã được claim, đã kết thúc hoặc không còn hợp lệ.

    handler = operation_registry.get(job.operation)
    validate_job_schema(job, handler.schema)
    authorize_at_execution(job.requested_by, job.project, job.resource_scope, handler)

    credential = identity.issue_short_lived_credential(
        subject=worker_identity,
        operation=job.operation,
        resource_scope=job.resource_scope,
    )
    try:
        result = handler.execute(job, credential, idempotency_key=job.id)
        jobs.mark_succeeded_if_lease_valid(job.id, result.safe_reference)
    except RetryableError as error:
        jobs.schedule_retry_if_lease_valid(job.id, classify(error))
    except Exception as error:
        jobs.mark_failed_if_lease_valid(job.id, safe_error_code(error))
    finally:
        credential.revoke_or_expire()
```

Trong triển khai thực tế, cần xử lý thêm việc gia hạn lease, heartbeat, cancellation, lỗi khi cập nhật job store và xác nhận message với broker. Ví dụ trên cũng giả định `secure_store` trả về tham chiếu an toàn; nó không nên ghi secret vào bản ghi job hoặc message.

## Quan sát và vận hành

Vì yêu cầu đã tách khỏi HTTP request ban đầu, log của API riêng lẻ không đủ để giải thích toàn bộ hành trình. Dùng `job_id` làm correlation key xuyên suốt intake API, outbox publisher, broker, worker và API đích. Trace nên thể hiện thời gian chờ queue tách biệt với thời gian thực thi để xác định nút thắt.

Các chỉ số nên theo dõi gồm:

- số job được tiếp nhận, hoàn tất, thất bại, hủy và hết hạn theo operation;
- queue depth, tuổi của message cũ nhất và thời gian chờ từ `QUEUED` tới `RUNNING`;
- thời gian thực thi p50/p95/p99 theo operation;
- tỷ lệ retry, số lần thử trung bình, kích thước DLQ và job không có heartbeat;
- số worker đang hoạt động, mức sử dụng CPU/bộ nhớ và tỷ lệ lỗi khi gọi hệ thống phụ thuộc;
- số yêu cầu bị từ chối bởi policy hoặc giới hạn quota.

Đặt cảnh báo theo tác động tới developer: queue age vượt ngưỡng, tỷ lệ job thất bại tăng, DLQ tăng liên tục hoặc thời gian provisioning vượt SLO. Khi mở rộng worker, cần cân nhắc giới hạn tốc độ của API đích; tăng số consumer vô hạn có thể làm hệ thống phụ thuộc quá tải. Có thể áp dụng concurrency limit riêng cho từng operation, project hoặc tenant.

Log nên có `job_id`, `operation`, `attempt`, `project_id`, `worker_id` và `trace_id`, nhưng phải loại bỏ token, secret, dữ liệu nhạy cảm và nội dung đầu vào không cần thiết. Audit log cần ghi ai yêu cầu, ai hoặc workload nào thực thi, policy nào được áp dụng, tài nguyên nào bị tác động và kết quả cuối cùng. Phân quyền đọc kết quả job cũng cần được kiểm tra; biết `job_id` không đồng nghĩa có quyền xem job.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| API chờ worker hoàn tất rồi mới trả lời | Kết nối timeout, API bị ghim theo thời gian chạy của hệ thống đích | Trả `202` sau khi ghi nhận bền vững; cung cấp endpoint tra cứu |
| Worker dùng service account quản trị rộng | Một job hoặc worker bị xâm nhập có thể ảnh hưởng nhiều project | Tách danh tính theo workload/operation, giới hạn scope và credential |
| Tin toàn bộ trường trong message | Kẻ tấn công có thể giả mạo project, operation hoặc resource scope | Đọc job chuẩn từ store và xác minh lại trước khi thực thi |
| Publish message tách rời transaction ghi job | Job có thể bị mất khỏi queue hoặc message không có job tương ứng | Dùng transactional outbox và worker idempotent |
| Retry không có idempotency | Tạo repository, database hoặc deployment trùng lặp | Dùng idempotency key, kiểm tra trạng thái đích và lease |
| Đưa secret vào message hoặc log | Credential có thể bị lộ qua broker, log hoặc công cụ hỗ trợ | Dùng secret manager và credential ngắn hạn |
| Cho phép truyền shell command tùy ý | Queue trở thành kênh thực thi mã với quyền của worker | Dùng operation allowlist; chạy mã không tin cậy trong sandbox riêng |
| Xem `CANCEL_REQUESTED` là đã hủy | Giao diện báo sai trạng thái và người dùng có thể thao tác dựa trên giả định sai | Chỉ chuyển `CANCELLED` sau khi worker xác nhận dừng hoặc bù trừ xong |
| Không có deadline, lease hoặc DLQ | Job treo lâu, retry vô hạn và lỗi khó điều tra | Đặt timeout, retry budget, heartbeat và quy trình xử lý DLQ |

## Tiêu chí hoàn thiện một luồng bất đồng bộ

Trước khi đưa một operation vào service catalog, nhóm nền tảng nên xác nhận rằng:

- yêu cầu có schema phiên bản hóa, operation allowlist và quy tắc idempotency;
- API kiểm tra danh tính, quyền, quota và policy trước khi ghi job;
- job được lưu bền vững và có cơ chế phát message không làm mất sự kiện;
- worker kiểm tra lại trạng thái, scope và policy cần thiết trước khi thực thi;
- danh tính worker, credential, network và môi trường chạy đều bị giới hạn;
- retry, timeout, lease, cancellation, kết quả từng phần và DLQ có hành vi được định nghĩa;
- người yêu cầu có thể tra cứu trạng thái và chỉ xem kết quả thuộc phạm vi được phép;
- log, trace, audit, metric và cảnh báo đủ để vận hành theo SLO.

Khi các điều kiện này được đáp ứng, IDP có thể xử lý provisioning và deployment như những công việc nền có vòng đời rõ ràng. Developer nhận phản hồi nhanh và theo dõi được tiến trình; nhóm nền tảng kiểm soát được quyền thực thi, tải hệ thống và cách phục hồi khi một bước thất bại.
