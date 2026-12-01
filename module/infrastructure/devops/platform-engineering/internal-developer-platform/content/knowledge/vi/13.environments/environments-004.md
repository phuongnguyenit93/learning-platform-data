# Quản lý thời hạn sử dụng và tự động dọn môi trường tạm

Internal Developer Platform (IDP) thường tạo ra nhiều môi trường có vòng đời ngắn: môi trường preview cho pull request, sandbox để thử nghiệm, namespace tích hợp, môi trường kiểm thử theo nhánh và stack demo. Những môi trường này giúp lập trình viên kiểm tra thay đổi gần với điều kiện chạy thật mà không phải chờ một môi trường dùng chung. Tuy nhiên, nếu chúng không có thời hạn và quy trình thu hồi rõ ràng, tài nguyên sẽ tồn tại lâu hơn nhu cầu, tạo chi phí, giữ lại dữ liệu hoặc credential không cần thiết và làm inventory ngày càng khó quản lý.

Quản lý vòng đời môi trường tạm cần kết hợp metadata, chính sách thời hạn, cơ chế gia hạn, discovery và cleanup orchestration. Mỗi môi trường phải có owner, mục đích, thời điểm hết hạn và liên kết đến yêu cầu hoặc workload đã tạo ra nó. Khi hết hạn, platform cần xác minh trạng thái, thông báo, xử lý các dependency theo thứ tự và kiểm tra kết quả sau khi dọn. Việc thu hồi phải an toàn khi workflow bị retry, worker khởi động lại hoặc resource đã được thay đổi ngoài luồng.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, môi trường tạm là một sản phẩm self-service có vòng đời được quản lý. Người dùng có thể tạo và gia hạn theo policy; platform theo dõi chi phí và trạng thái; cleanup controller thu hồi tài nguyên khi mục đích sử dụng kết thúc.

## 1. Vì sao môi trường tạm cần thời hạn?

Môi trường tạm phục vụ một nhu cầu có giới hạn. Ví dụ, một pull request cần preview để reviewer kiểm tra giao diện; một nhóm cần sandbox để thử cấu hình database; một pipeline cần môi trường tích hợp trong lúc chạy test. Khi pull request đóng hoặc test kết thúc, môi trường thường không còn giá trị.

Nếu không quản lý thời hạn, các môi trường có thể tích lũy:

- Namespace và workload không còn người sử dụng.
- Database thử nghiệm giữ dữ liệu và backup.
- Load balancer, IP, disk, snapshot và volume tiếp tục tính phí.
- DNS record và certificate không còn cần thiết.
- Secret và credential còn hiệu lực sau khi ứng dụng đã bị xóa.
- Log, metric và trace tiếp tục phát sinh chi phí lưu trữ.
- Tài nguyên không có owner rõ ràng làm sai lệch inventory và cost allocation.

Môi trường cũ còn có thể tạo rủi ro bảo mật. Một preview không được cập nhật có thể chạy image chứa lỗ hổng; một endpoint thử nghiệm có thể còn public; một secret cũ có thể bị sử dụng lại. Cleanup vì vậy vừa là kiểm soát chi phí vừa là kiểm soát vòng đời và bề mặt tấn công.

### 1.1. Phân biệt môi trường tạm và môi trường dùng chung

| Loại môi trường | Mục đích | Cách quản lý thời hạn |
|---|---|---|
| Pull request preview | Xem trước thay đổi của một nhánh hoặc PR | Gắn với PR; dọn khi PR đóng hoặc hết TTL |
| Branch environment | Tích hợp và kiểm thử theo nhánh | Gắn với branch và hoạt động gần nhất; có max age |
| Ephemeral test environment | Chạy một lần test suite hoặc pipeline | Dọn sau khi run kết thúc và lưu kết quả cần thiết |
| Developer sandbox | Thử nghiệm cá nhân hoặc theo nhóm | TTL có thể gia hạn; áp quota và max age |
| Demo environment | Trình diễn trong một khoảng thời gian | Có ngày kết thúc hoặc lịch sử dụng |
| Shared integration | Nhiều nhóm cùng sử dụng | Quản lý theo owner và lịch bảo trì; không dọn theo TTL của một người |
| Staging/production | Xác minh release hoặc phục vụ người dùng | Theo quy trình vận hành riêng; không áp dụng cleanup tạm tự động |

Không nên gọi mọi môi trường non-production là môi trường tạm. Staging có thể có owner, dữ liệu kiểm thử dài hạn và lịch sử release cần giữ. Chính sách cleanup cần dựa trên mục đích và mức độ quan trọng của môi trường.

## 2. TTL, expiry, inactivity và maximum lifetime

TTL (time to live) là khoảng thời gian một môi trường được phép tồn tại theo chính sách. Khi TTL hết, môi trường đủ điều kiện đi vào quy trình hết hạn. Cần phân biệt TTL với các mốc thời gian khác.

- **created_at:** thời điểm yêu cầu tạo môi trường được chấp nhận.
- **ready_at:** thời điểm môi trường sẵn sàng cho người dùng.
- **expires_at:** thời điểm hết hạn hiện tại.
- **last_activity_at:** thời điểm có hoạt động hợp lệ gần nhất.
- **idle_since:** thời điểm bắt đầu giai đoạn không hoạt động.
- **max_expires_at:** giới hạn cuối cùng mà môi trường không thể gia hạn vượt qua.
- **cleanup_started_at:** thời điểm bắt đầu thu hồi.
- **cleaned_at:** thời điểm xác minh cleanup hoàn tất.

TTL thường được tính từ created_at hoặc ready_at. Hai lựa chọn có ý nghĩa khác nhau: nếu tính từ lúc yêu cầu được nhận, thời gian provisioning chậm cũng tiêu thụ TTL; nếu tính từ lúc ready, người dùng có đủ thời gian sử dụng sau khi môi trường sẵn sàng. Policy cần nói rõ mốc nào được dùng.

### 2.1. Expiry cố định và inactivity timeout

Có hai kiểu thời hạn phổ biến:

**Expiry cố định:** môi trường hết hạn tại một thời điểm được xác định khi tạo. Cách này dễ dự đoán và phù hợp preview hoặc môi trường chạy test.

**Inactivity timeout:** môi trường được dọn sau một khoảng thời gian không có hoạt động hợp lệ. Cách này phù hợp sandbox có thể được sử dụng không liên tục.

Inactivity không nên được xác định bằng một tín hiệu tùy ý. Chỉ những hoạt động chứng minh có nhu cầu sử dụng mới nên gia hạn idle timer, chẳng hạn phiên làm việc được xác thực, thao tác deploy hoặc test run. Một health check, scrape metric hay bot polling không nên tự động giữ môi trường sống mãi.

Một chính sách thực tế thường kết hợp cả hai: inactivity timeout để thu hồi môi trường bỏ quên và maximum lifetime để ngăn môi trường tồn tại vô hạn.

Ví dụ: sandbox hết hạn sau 7 ngày không có hoạt động hợp lệ, người dùng có thể gia hạn nhưng tổng tuổi môi trường không vượt 30 ngày. Preview của PR hết hạn 72 giờ sau khi sẵn sàng hoặc sớm hơn khi PR đóng.

### 2.2. Tính thời gian nhất quán

Lưu thời gian dưới dạng timestamp có timezone rõ ràng, thường dùng UTC trong execution store. Portal hiển thị theo timezone của người dùng nhưng không tự diễn giải một chuỗi thời gian không có timezone.

Mọi phép so sánh expiry nên dựa trên thời gian server và policy version. Không tin đồng hồ từ client để quyết định môi trường còn hạn hay không. Khi thay đổi TTL policy, cần xác định policy mới chỉ áp dụng cho môi trường được tạo sau đó hay cả môi trường đang tồn tại.

## 3. Mô hình metadata cho một môi trường

Cleanup đáng tin cậy bắt đầu từ metadata đầy đủ. Khi tạo môi trường, platform cần lưu thông tin trong environment registry hoặc execution store. Tag trên cloud resource rất hữu ích cho discovery, nhưng không nên là nguồn duy nhất vì tag có thể bị sửa hoặc thiếu.

Một environment record nên có:

- Environment ID ổn định.
- Tên hiển thị và loại môi trường.
- Owner cá nhân và team.
- Service, repository, branch, pull request hoặc pipeline run liên quan.
- Environment class/profile và policy version.
- Created, ready, expires, max expiry và last activity timestamps.
- Trạng thái lifecycle.
- Resource IDs và dependency relationships.
- Data classification và chính sách lưu dữ liệu.
- Cost center, quota và budget allocation.
- Cleanup strategy và trạng thái từng bước.
- Exception hoặc approval còn hiệu lực.
- Correlation ID, audit history và provenance.

### 3.1. Ví dụ metadata

~~~yaml
apiVersion: platform.example.internal/v1
kind: TemporaryEnvironment
metadata:
  id: env-pr-4821
  name: checkout-preview-4821
  owner:
    team: commerce
    user: developer@example.internal
  service: checkout-api
  source:
    repository: commerce/checkout-api
    pullRequest: 4821
    revision: 7c91a2f
  labels:
    environment-class: pull-request-preview
    managed-by: idp
spec:
  profile: preview-standard
  ttl:
    startFrom: ready_at
    duration: 72h
    maxLifetime: 7d
  cleanup:
    trigger:
      - pull-request-closed
      - ttl-expired
    gracePeriod: 2h
  data:
    classification: synthetic
    retainArtifacts: true
status:
  phase: Ready
  createdAt: "2026-12-01T02:00:00Z"
  readyAt: "2026-12-01T02:08:00Z"
  expiresAt: "2026-12-04T02:08:00Z"
  maxExpiresAt: "2026-12-08T02:00:00Z"
~~~

Đây là schema minh họa. Tên field và cấu trúc thực tế cần được xác định thống nhất giữa API, registry, controller và portal. Không đưa secret hoặc credential vào metadata; chỉ lưu tham chiếu đến secret manager nếu cần.

### 3.2. Resource tags và labels

Platform nên gắn metadata tối thiểu vào mọi resource được tạo:

| Key | Mục đích |
|---|---|
| platform.environment_id | Liên kết resource với environment record |
| platform.managed_by | Xác định hệ thống quản lý |
| platform.owner_team | Phục vụ ownership và cost allocation |
| platform.service | Liên kết với service catalog |
| platform.environment_class | Phân biệt preview, sandbox, test hoặc demo |
| platform.expires_at | Hỗ trợ discovery và cleanup candidate |
| platform.request_id | Truy vết yêu cầu tạo |
| platform.policy_version | Xác định policy đã áp dụng |

Không phải provider nào cũng hỗ trợ cùng bộ tag hoặc cùng độ dài giá trị. Adapter cần ánh xạ sang labels/annotations tương ứng. Registry vẫn là nguồn có thẩm quyền cho lifecycle; tag là một tín hiệu để tìm và đối chiếu resource.

## 4. Chính sách thời hạn theo loại môi trường

Một TTL mặc định duy nhất cho mọi môi trường thường không phù hợp. Preview có vòng đời gắn với PR, sandbox cần gia hạn linh hoạt, còn môi trường test pipeline có thể dọn ngay sau khi job kết thúc.

Một policy profile nên quy định:

- Loại môi trường được phép tạo.
- TTL mặc định và maximum lifetime.
- Mốc bắt đầu tính TTL.
- Inactivity timeout nếu áp dụng.
- Sự kiện kết thúc sớm.
- Grace period trước cleanup.
- Số lần và điều kiện gia hạn.
- Quota theo user, team và service.
- Loại resource được phép tạo.
- Quy tắc dữ liệu và retention.
- Cleanup action và approval requirement.
- Exception và audit requirement.

### 4.1. Ma trận policy minh họa

| Profile | TTL mặc định | Maximum lifetime | Gia hạn | Điều kiện dọn sớm |
|---|---:|---:|---|---|
| PR preview | 72 giờ | 7 ngày | Theo PR còn mở và policy | PR đóng hoặc bị xóa |
| CI test | 4 giờ | 12 giờ | Thường không cần | Pipeline kết thúc |
| Developer sandbox | 7 ngày | 30 ngày | Owner yêu cầu | Inactivity timeout |
| Demo | 3 ngày | 14 ngày | Owner/approver | Hết lịch demo |
| Temporary integration | 24 giờ | 7 ngày | Theo ticket hoặc test window | Integration run kết thúc |

Các giá trị chỉ là ví dụ để thiết kế policy. Tổ chức cần điều chỉnh theo thời gian test, cost profile, độ nhạy dữ liệu và yêu cầu vận hành.

### 4.2. Policy phải có version

Khi policy thay đổi, environment record cần biết version nào được áp dụng lúc tạo và version nào có hiệu lực khi đánh giá cleanup. Nếu một policy mới rút TTL từ 7 ngày xuống 3 ngày, hệ thống cần quy định có áp dụng ngay cho môi trường hiện hữu hay thông báo trước.

Việc thay policy không nên âm thầm làm một môi trường sắp hết hạn mà owner không biết. Có thể áp dụng migration window hoặc gửi thông báo để owner điều chỉnh trước khi enforcement.

## 5. Lifecycle của môi trường tạm

Một môi trường cần state machine để API, portal, scheduler và worker cùng hiểu trạng thái. Trạng thái lifecycle cũng giúp cleanup có thể tiếp tục sau khi worker restart.

Một mô hình tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| Requested | Yêu cầu đã được tiếp nhận |
| Provisioning | Platform đang tạo resource |
| Ready | Môi trường đã sẵn sàng |
| RenewalPending | Yêu cầu gia hạn đang được kiểm tra |
| Expiring | Đã đến hạn và đang trong grace period |
| CleanupPending | Đã đủ điều kiện cleanup, chờ worker |
| Cleaning | Worker đang thu hồi resource |
| CleanupFailed | Một hoặc nhiều bước cleanup thất bại |
| Cleaned | Đã xác minh tài nguyên được quản lý đã thu hồi |
| Suspended | Tạm dừng do policy hoặc điều tra |
| Exception | Có miễn trừ được phê duyệt |
| OwnershipReview | Chưa xác định được owner hoặc resource mapping |

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Ready
    Provisioning --> CleanupFailed
    Ready --> RenewalPending
    RenewalPending --> Ready
    Ready --> Expiring
    Ready --> CleanupPending
    Expiring --> Ready: valid renewal
    Expiring --> CleanupPending: grace expired
    CleanupPending --> Cleaning
    Cleaning --> Cleaned
    Cleaning --> CleanupFailed
    CleanupFailed --> CleanupPending: retry/reconcile
    Ready --> Suspended
    Expiring --> OwnershipReview
    OwnershipReview --> CleanupPending: ownership resolved
    OwnershipReview --> Exception
    Exception --> Ready
    Cleaned --> [*]
~~~

State machine cần định nghĩa rõ transition nào do người dùng yêu cầu, transition nào do scheduler tạo và transition nào chỉ worker được phép ghi. Ví dụ, người dùng không được tự đặt trạng thái Cleaned; trạng thái này chỉ xuất hiện sau khi post-check xác nhận cleanup.

### 5.1. Phân biệt hết hạn và đã dọn xong

Một môi trường hết TTL chưa có nghĩa tài nguyên đã bị thu hồi. Expiring hoặc CleanupPending thể hiện ý định xử lý; Cleaning thể hiện công việc đang chạy; Cleaned chỉ được ghi khi các resource thuộc phạm vi cleanup đã được kiểm tra.

Nếu một resource không thể xóa vì đang được dùng hoặc có legal hold, môi trường không nên bị đánh dấu Cleaned chỉ vì worker đã kết thúc. Hãy giữ trạng thái phù hợp, ghi rõ resource còn tồn tại và chuyển sang xử lý ngoại lệ.

## 6. Tạo môi trường và khởi tạo thời hạn

Khi người dùng yêu cầu môi trường tạm, self-service API cần xác thực identity, kiểm tra quyền, profile và quota trước khi tạo execution.

Luồng tạo cơ bản:

1. Nhận request cùng owner, service, mục đích và profile.
2. Xác thực requester có quyền tạo môi trường cho service đó.
3. Kiểm tra quota, budget, policy và resource constraints.
4. Tạo environment ID và request ID ổn định.
5. Tính expires_at và max_expires_at theo policy version.
6. Ghi environment record và provisioning execution.
7. Dispatch provisioning workflow.
8. Tạo resource và gắn environment labels.
9. Ghi resource mapping và dependency graph.
10. Khi post-check đạt, chuyển Ready và thiết lập mốc TTL nếu policy tính từ ready_at.

Nếu provisioning thất bại giữa chừng, những resource đã tạo cần được cleanup hoặc ghi nhận để tiếp tục xử lý. Không để một yêu cầu lỗi tạo ra tài nguyên mồ côi mà không có environment record.

### 6.1. Không khởi động TTL trước khi môi trường sẵn sàng nếu policy không yêu cầu

Nếu môi trường mất nhiều thời gian provisioning, tính TTL từ lúc request accepted có thể khiến phần lớn thời gian sử dụng bị tiêu hao trước khi developer có thể truy cập. Với preview hoặc sandbox, startFrom=ready_at thường dễ hiểu hơn. Với tài nguyên có chi phí ngay khi tạo, có thể cần tính cả provisioning time trong quota/cost dù TTL sử dụng bắt đầu sau ready.

### 6.2. Sự kiện kết thúc sớm

Một số sự kiện có thể kết thúc môi trường trước expiry:

- Pull request merged hoặc closed.
- Branch bị xóa.
- Pipeline run hoàn tất.
- Test suite kết thúc.
- Demo reservation hết lịch.
- Owner chủ động xóa.
- Service hoặc request gốc bị hủy.
- Policy hoặc security incident yêu cầu đình chỉ.

Sự kiện cần được xác thực và liên kết với environment ID. Một webhook trùng hoặc sai thứ tự không được làm cleanup chạy hai lần hoặc xóa nhầm môi trường mới.

## 7. Gia hạn có kiểm soát

Gia hạn giúp developer tiếp tục dùng môi trường khi công việc kéo dài. Nhưng nếu mọi request đều được chấp nhận vô điều kiện, TTL sẽ mất ý nghĩa.

Một yêu cầu renewal nên kiểm tra:

- Requester có phải owner hoặc được ủy quyền?
- Môi trường còn tồn tại và chưa bắt đầu cleanup không?
- Có hoạt động hợp lệ gần đây không?
- Lý do gia hạn có rõ ràng không?
- Team còn quota và budget không?
- Môi trường có policy violation hoặc security finding không?
- Thời hạn mới có vượt max_expires_at không?
- Có cần approval theo profile hoặc environment class không?

Có thể gia hạn tự động cho preview khi PR vẫn mở và có commit hoặc review activity. Sandbox có thể yêu cầu owner nhập lý do. Environment chứa dữ liệu nhạy cảm hoặc tài nguyên tốn kém có thể cần approver.

### 7.1. Không gia hạn khi cleanup đã bắt đầu

Nếu môi trường đã chuyển Cleaning, request renewal cần bị từ chối hoặc chuyển sang quy trình phục hồi riêng. Việc chỉ cập nhật expires_at trong database không thể đảo ngược các resource đã bị xóa.

Một thiết kế an toàn đặt điểm khóa renewal tại transition CleanupPending hoặc Cleaning. Nếu owner gửi renewal trong grace period, scheduler và renewal handler phải cạnh tranh qua một conditional state transition để chỉ một bên thắng.

### 7.2. Gia hạn không vượt maximum lifetime

Maximum lifetime ngăn một môi trường tạm trở thành môi trường tồn tại vô hạn. Khi đạt giới hạn, owner cần tạo môi trường mới theo profile phù hợp hoặc yêu cầu exception có phê duyệt. Exception cần thời hạn, risk owner và kế hoạch chuyển đổi.

## 8. Phát hiện môi trường hết hạn

Không nên chỉ dựa vào một timer trong process. Scheduler cần đọc environment registry để tìm môi trường đến hạn, còn event stream giúp phản ứng nhanh với PR closed hoặc pipeline completed.

Các nguồn kích hoạt:

- **Time-based scheduler:** tìm expires_at hoặc idle deadline đã đến.
- **Source event:** PR closed, branch deleted, pipeline completed.
- **User action:** owner yêu cầu xóa.
- **Policy event:** environment không còn đáp ứng security hoặc compliance requirement.
- **Resource discovery:** phát hiện resource có environment ID nhưng registry không còn bản ghi phù hợp.

### 8.1. Scheduler có thể chạy nhiều instance

Nếu có nhiều scheduler, cần claim candidate có điều kiện để không tạo nhiều cleanup execution cho cùng environment. Có thể dùng row lock, compare-and-swap, unique constraint hoặc lease.

Mỗi cleanup operation cần idempotency key gắn với environment ID và lifecycle generation. Nếu một môi trường được tạo lại với cùng tên nhưng là generation mới, cleanup của generation cũ không được tác động lên resource mới.

### 8.2. Xử lý thời gian và độ trễ

Scheduler có thể chạy trễ do downtime hoặc queue backlog. Khi khởi động lại, nó cần tìm tất cả môi trường quá hạn và xử lý theo batch có giới hạn. Không nên tạo hàng nghìn cleanup operation cùng lúc nếu provider có rate limit hoặc shared control plane đang tải cao.

Có thể ưu tiên:
- Môi trường hết hạn lâu nhất.
- Preview đã đóng.
- Resource có chi phí cao.
- Môi trường có security exposure.
- Môi trường có owner và mapping rõ.

Ưu tiên không được bỏ qua policy hoặc approval cần thiết.

## 9. Grace period và thông báo trước khi dọn

Grace period là khoảng thời gian từ lúc môi trường được đánh dấu Expiring đến khi cleanup thực sự bắt đầu. Nó giúp owner có cơ hội gia hạn, tải artifact cần giữ hoặc xác nhận dữ liệu không còn cần thiết.

Thông báo nên nêu:
- Tên và ID môi trường.
- Owner và service.
- Lý do hết hạn.
- Thời điểm cleanup dự kiến kèm timezone.
- Resource hoặc data sẽ bị xóa.
- Những artifact sẽ được giữ lại.
- Cách gia hạn hoặc yêu cầu exception.
- Link đến trang quản lý environment.

Ví dụ, portal có thể thông báo trước 24 giờ và nhắc lại trước 2 giờ. Với CI test environment, grace period có thể ngắn hoặc bằng không vì pipeline tự quản lý vòng đời. Với sandbox, grace period dài hơn để người dùng lưu kết quả.

### 9.1. Thông báo không phải cơ chế kiểm soát duy nhất

Email hoặc notification có thể bị bỏ lỡ. Cleanup controller vẫn phải kiểm tra expiry, renewal, exception và policy ngay trước khi thực hiện. Không được coi việc đã gửi thông báo là bằng chứng owner đã nhận hoặc đã đồng ý.

### 9.2. Tránh spam notification

Gửi thông báo theo transition và mốc nhắc được cấu hình. Ghi notification event để không gửi lặp sau scheduler restart. Người dùng cần thấy trạng thái trong portal ngay cả khi notification provider không khả dụng.

## 10. Dependency graph và thứ tự cleanup

Một môi trường thường gồm nhiều resource phụ thuộc lẫn nhau: DNS trỏ đến load balancer, load balancer gửi đến service, service dùng database, secret chứa thông tin kết nối, volume giữ dữ liệu và identity cho phép workload truy cập cloud.

Xóa theo thứ tự tùy tiện có thể làm cleanup thất bại hoặc để lại tài nguyên mồ côi. Platform cần lưu dependency graph hoặc có adapter biết quan hệ resource.

Ví dụ:

~~~mermaid
flowchart TD
    DNS[DNS record] --> LB[Load balancer]
    LB --> APP[Application workload]
    APP --> DB[Temporary database]
    APP --> SECRET[Connection secret]
    APP --> ID[Workload identity]
    DB --> SNAP[Backup or snapshot]
    APP --> VOL[Persistent volume]
~~~

Khi dọn, thường cần ngừng ingress và workload trước, sau đó thu hồi secret/identity, xử lý volume/database theo retention policy và cuối cùng xóa DNS hoặc network attachment. Thứ tự cụ thể phụ thuộc vào semantics của từng provider và mục tiêu giữ dữ liệu.

### 10.1. Cleanup theo thứ tự ngược dependency

Nếu A phụ thuộc B, thường cần dừng A trước khi xóa B. Có thể dùng topological sort trên dependency graph để tạo thứ tự cleanup ngược với thứ tự provisioning.

Không phải mọi dependency đều cần xóa. Shared network, shared cluster, managed identity pool hoặc shared database có thể được dùng bởi nhiều environment. Chỉ xóa resource mà environment sở hữu hoặc có quyền thu hồi.

### 10.2. Resource ownership và shared resource

Mỗi resource mapping cần có ownership mode:

- **Exclusive:** chỉ một environment sở hữu; có thể thu hồi khi environment kết thúc.
- **Shared:** nhiều environment hoặc service cùng sử dụng; cần reference count hoặc owner policy.
- **External:** được hệ thống khác quản lý; cleanup chỉ gỡ liên kết do environment tạo.
- **Retained:** phải giữ theo retention policy hoặc yêu cầu audit.
- **Unknown:** chưa đủ bằng chứng để xóa.

Reference count chỉ là một tín hiệu. Trước khi xóa shared resource, cần kiểm tra consumer còn hoạt động và nguồn có thẩm quyền. Không xóa tài nguyên chỉ vì environment cuối cùng trong một bảng mapping đã biến mất nếu mapping đó có thể chưa đồng bộ.

## 11. Quy trình cleanup an toàn

Cleanup là một workflow có side effect, có thể kéo dài và có thể thất bại từng phần. Nên triển khai như một execution bền vững với checkpoint cho từng nhóm resource.

Một quy trình tham khảo:

1. Claim environment bằng lease và lifecycle generation.
2. Kiểm tra state hiện tại, expiry, renewal, exception và owner.
3. Đóng băng provisioning/deployment mới cho environment.
4. Kiểm tra pipeline, session hoặc operation còn đang chạy.
5. Gửi notification cuối cùng nếu policy yêu cầu.
6. Chụp hoặc lưu artifact, log, test report và dữ liệu cần giữ.
7. Thu hồi endpoint công khai hoặc ingress nếu an toàn.
8. Dừng workload và background job.
9. Thu hồi credential, token và secret reference.
10. Xóa resource exclusive theo dependency order.
11. Gỡ mapping, DNS, catalog relationship và temporary access.
12. Chạy discovery/post-check để tìm resource còn sót.
13. Ghi cleanup result, cost end time và audit history.
14. Chỉ chuyển Cleaned khi toàn bộ phạm vi bắt buộc đã được xác minh.

~~~mermaid
sequenceDiagram
    participant S as Expiry scheduler
    participant R as Environment registry
    participant Q as Cleanup queue
    participant W as Cleanup worker
    participant P as Cloud/Kubernetes providers
    participant O as Owner/portal

    S->>R: Find expired Ready environments
    R->>R: Conditional transition to Expiring
    S->>O: Notify owner and grace deadline
    S->>R: Recheck expiry, renewal and exception
    R->>R: Transition to CleanupPending
    R->>Q: Publish cleanup execution
    Q->>W: Deliver environment ID and generation
    W->>R: Claim lease and checkpoint
    W->>P: Stop workloads and delete owned resources
    P-->>W: Operation results
    W->>R: Persist each cleanup step
    W->>P: Discover remaining resources
    P-->>W: Post-cleanup inventory
    W->>R: Mark Cleaned or CleanupFailed
    R-->>O: Publish final cleanup status
~~~

### 11.1. Recheck ngay trước khi xóa

Giữa lúc scheduler đánh dấu Expiring và worker bắt đầu, owner có thể gia hạn, policy có thể thay đổi hoặc một pipeline mới có thể bắt đầu. Worker cần đọc lại trạng thái hiện hành và kiểm tra lifecycle generation trước side effect đầu tiên.

Nếu state không còn cho phép cleanup, worker dừng và ghi nhận lý do. Không dựa vào message queue cũ như nguồn có thẩm quyền.

### 11.2. Idempotency và partial cleanup

Worker có thể chết sau khi xóa database nhưng trước khi ghi checkpoint. Khi retry, nó cần xác định database đã không còn hoặc operation đã hoàn tất và tiếp tục bước kế tiếp. Mỗi step nên có trạng thái Pending, Running, Succeeded, Skipped hoặc Failed cùng provider operation ID.

Delete thường cần idempotent: nếu resource đã không tồn tại, kết quả có thể được coi là thành công sau khi xác minh đúng resource identity. Nhưng lỗi permission hoặc timeout không được diễn giải thành “đã xóa”.

Nếu cleanup thất bại một phần, ghi danh sách resource còn lại, lỗi và bước tiếp theo. Không đánh dấu toàn bộ environment Cleaned khi vẫn còn resource exclusive cần thu hồi.

## 12. Bảo vệ dữ liệu và artifact trước khi cleanup

Không phải mọi thứ trong môi trường tạm đều có thể xóa ngay. Một số artifact cần giữ để review, audit, debug hoặc tái hiện lỗi.

Có thể phân loại:

| Dữ liệu | Chính sách thường phù hợp |
|---|---|
| Source code và commit | Đã nằm trong Git; lưu liên kết và revision |
| Build artifact | Giữ theo retention của artifact registry |
| Test report | Giữ trong khoảng thời gian phục vụ debugging hoặc audit |
| Application logs | Lưu theo log retention; mask dữ liệu nhạy cảm |
| Metrics/traces | Retention ngắn hoặc tổng hợp trước khi xóa |
| Synthetic test data | Xóa cùng môi trường nếu không còn cần |
| Personal/customer data | Tránh dùng trong môi trường tạm; nếu có, áp dụng data policy và approval riêng |
| Database snapshot | Chỉ giữ khi có nhu cầu, encryption, owner và expiry rõ |
| Secret/credential | Thu hồi hoặc revoke; không đưa vào artifact archive |

### 12.1. Snapshot không phải mặc định an toàn

Snapshot có thể chứa dữ liệu nhạy cảm, credential hoặc bản sao dữ liệu khách hàng. Nếu policy cho phép giữ snapshot, cần mã hóa, phân quyền, retention và owner. Snapshot cũng tạo chi phí và có thể làm dữ liệu tồn tại lâu hơn môi trường ban đầu.

Không tạo snapshot tự động cho mọi database trước cleanup nếu chưa xác định data classification và retention. Với dữ liệu thử nghiệm có thể tái tạo, xóa thường phù hợp hơn. Với dữ liệu cần giữ cho điều tra, dùng quy trình evidence preservation có phê duyệt.

### 12.2. Xóa secret và danh tính

Sau khi workload dừng, cần thu hồi credential tạm và quyền truy cập mà environment đã tạo. Xóa secret object không nhất thiết revoke token đã phát hành; cần gọi đúng API revoke hoặc chờ TTL credential nếu semantics cho phép.

Workload identity, role binding, service account và temporary access grant cần được gỡ theo ownership. Không xóa identity dùng chung của team hoặc service khác.

## 13. Cleanup Kubernetes namespace và persistent resource

Kubernetes namespace thường là đơn vị thuận tiện để cô lập preview environment, nhưng xóa namespace không đồng nghĩa mọi dữ liệu liên quan đều đã được xử lý.

Cần xem xét:
- Deployment, Job, CronJob và Pod còn chạy.
- Service, Ingress, Gateway và DNS record.
- Secret, ConfigMap và service account.
- RoleBinding, NetworkPolicy và resource quota.
- PersistentVolumeClaim và PersistentVolume reclaim policy.
- Custom Resource và controller finalizer.
- Load balancer hoặc cloud resource do controller tạo.
- External database, bucket hoặc queue được provision ngoài cluster.

### 13.1. Finalizer và resource chưa xóa

Kubernetes finalizer có thể giữ object ở trạng thái Terminating trong khi controller hoàn tất cleanup. Nếu controller lỗi hoặc mất quyền, namespace có thể bị kẹt. Không nên xóa finalizer hàng loạt để ép xóa; cần xác định controller và side effect còn dang dở.

### 13.2. Persistent volume

PVC có thể gắn với PV có reclaim policy Retain hoặc Delete. Hành vi phụ thuộc StorageClass và provider. Trước khi xóa namespace, cleanup workflow cần xác định volume nào thuộc môi trường, dữ liệu có cần giữ không và policy reclaim đang áp dụng. Không giả định namespace deletion luôn xóa disk hoặc snapshot.

## 14. Ngăn race condition giữa cleanup và hoạt động mới

Một môi trường có thể nhận request deploy đúng lúc scheduler phát hiện hết hạn. Nếu hai workflow chạy đồng thời, cleanup có thể xóa resource trong khi deploy đang cập nhật.

Cần đồng bộ qua lifecycle state và operation lock:

- Chặn request mới khi state là Expiring, CleanupPending hoặc Cleaning.
- Dùng generation/version để phát hiện message cũ.
- Kiểm tra active deployment, test run và session trước khi cleanup.
- Dùng lease hoặc optimistic concurrency cho transition.
- Không để worker cũ tiếp tục xóa sau khi lease hết hạn.
- Có fencing token cho các update trạng thái quan trọng.
- Nếu có operation đang chạy, chuyển Waiting hoặc CleanupDeferred theo policy.
- Sau khi operation kết thúc, đánh giá expiry lại.

### 14.1. Cleanup event cũ không được tác động generation mới

Giả sử preview env có ID env-123 được dọn, sau đó người dùng tạo lại preview cùng tên. Nếu hệ thống tái sử dụng ID hoặc chỉ tìm resource bằng tên, một message cleanup cũ có thể xóa môi trường mới.

Dùng ID ổn định cho mỗi environment instance và lifecycle generation tăng dần khi có lần tạo mới. Cleanup message phải mang cả environment ID và generation; worker chỉ thực hiện khi chúng khớp với record hiện hành.

## 15. Ngoại lệ và môi trường cần giữ lâu hơn

Một số môi trường tạm có thể cần tồn tại lâu hơn vì đang điều tra incident, chờ review, phục vụ demo hoặc kiểm thử kéo dài. Exception cần có cấu trúc và thời hạn.

Thông tin exception:
- Environment ID và resource scope.
- Lý do gia hạn hoặc giữ lại.
- Owner và approver.
- Ngày hết hạn exception.
- Data classification và security impact.
- Chi phí dự kiến.
- Compensating controls.
- Ngày review tiếp theo.
- Kế hoạch kết thúc hoặc chuyển sang environment class khác.

Không dùng exception để biến sandbox thành staging vĩnh viễn. Nếu nhu cầu đã trở thành dài hạn, owner cần tạo môi trường theo profile được hỗ trợ và chuyển workload/dữ liệu qua quy trình rõ ràng.

### 15.1. Legal hold và incident preservation

Nếu môi trường liên quan điều tra bảo mật, tranh chấp hoặc yêu cầu lưu giữ bằng chứng, cleanup phải dừng trong phạm vi được chỉ định. Legal hold cần owner, scope, lý do và quyền phê duyệt; không chỉ là một tag có thể bị xóa.

Khi hold kết thúc, hệ thống đưa environment trở lại quy trình expiry và xác minh dữ liệu cần giữ theo retention đã duyệt.

## 16. Tích hợp cleanup với service catalog và cost management

Service catalog giúp người dùng nhìn thấy môi trường tạm gắn với service nào, ai sở hữu và khi nào hết hạn. Mỗi environment entry nên hiển thị:

- Environment class và profile.
- Owner/team và service.
- Repository/PR/branch hoặc pipeline run.
- Created_at, ready_at và expires_at.
- TTL còn lại và trạng thái cleanup.
- Resource list và dependency.
- Cost estimate hoặc current cost.
- Exception/renewal status.
- Link đến logs, artifacts, runbook và cleanup history.

Cost management có thể phân bổ chi phí theo environment ID, owner team và service. Nếu provider không hỗ trợ tag cost trên mọi resource, platform có thể ước tính theo resource mapping hoặc billing export, đồng thời đánh dấu độ chính xác của số liệu.

### 16.1. Cost guardrail

Quota có thể giới hạn số môi trường tạm, tổng CPU/memory, database size, load balancer hoặc estimated spend theo user/team. Khi vượt ngưỡng, platform có thể từ chối tạo mới, yêu cầu dọn môi trường cũ hoặc cần approval.

Không nên chỉ giới hạn số lượng environment. Một database nhỏ và một cluster lớn có chi phí rất khác nhau. Dùng quota theo resource class hoặc cost budget khi dữ liệu cho phép.

## 17. Bảo mật của environment lifecycle

Môi trường tạm có thể được tạo nhanh và tồn tại trong thời gian ngắn, nhưng vẫn cần kiểm soát bảo mật.

Các nguyên tắc:
- Chỉ cho phép profile và resource type đã được phê duyệt.
- Dùng workload identity và credential ngắn hạn.
- Không dùng production secret trong preview hoặc sandbox.
- Dùng synthetic hoặc masked data.
- Áp network isolation và hạn chế public ingress.
- Gắn owner và environment ID vào resource.
- Scan image và dependency theo pipeline chuẩn.
- Thu hồi credential khi cleanup.
- Tách quyền create, renew, approve exception và delete.
- Ghi audit cho lifecycle transition và cleanup action.
- Không để cleanup worker có quyền xóa mọi resource trong account.
- Giới hạn worker theo environment scope và ownership tags đã xác minh.

Cleanup worker là một thành phần có quyền ghi lớn. Nó nên nhận execution cụ thể, kiểm tra resource mapping và dùng credential có phạm vi tối thiểu. Tránh lệnh xóa theo wildcard tên hoặc tag không đủ tin cậy.

## 18. Quan sát và đo lường

Cần đo cả hiệu quả thu hồi lẫn tác động đến developer. Cleanup quá chậm tạo chi phí; cleanup quá sớm làm gián đoạn công việc.

| Chỉ số | Ý nghĩa |
|---|---|
| Active temporary environments | Số môi trường tạm đang tồn tại |
| Expired environment count | Số môi trường đã quá hạn nhưng chưa dọn |
| Cleanup lag | Thời gian từ expiry đến lúc cleanup bắt đầu/hoàn tất |
| Cleanup success rate | Tỷ lệ workflow cleanup hoàn tất thành công |
| Partial cleanup count | Số môi trường còn resource sau cleanup |
| Orphan resource count | Resource còn tồn tại nhưng mất environment mapping |
| Renewal rate | Tỷ lệ môi trường được gia hạn |
| Renewal denial rate | Tỷ lệ yêu cầu gia hạn bị từ chối theo policy |
| Average environment age | Tuổi trung bình theo environment class |
| Cost per environment | Chi phí trung bình của một môi trường |
| Idle resource cost | Chi phí của resource không có hoạt động hợp lệ |
| Cleanup retry rate | Tỷ lệ step phải retry |
| False cleanup rate | Số trường hợp cleanup nhầm hoặc phải phục hồi |
| Developer interruption rate | Số lần cleanup ảnh hưởng môi trường còn nhu cầu |

Dashboard nên phân nhóm theo environment class, team, service, provider và cleanup reason. Alert cần phát hiện queue backlog, cleanup worker lỗi, môi trường quá hạn lâu, resource còn sót và nguồn inventory mất kết nối.

### 18.1. Log và audit

Mỗi cleanup execution nên ghi:
- Environment ID và generation.
- Request/operation/correlation ID.
- Policy version và expiry reason.
- Owner, requester và approver nếu có.
- Resource ID và ownership mode.
- Cleanup step, attempt và provider operation ID.
- Kết quả, lỗi và timestamp.
- Artifact/data retention decision.
- Post-check result.

Không ghi secret hoặc payload nhạy cảm. Audit history cần đủ để trả lời ai yêu cầu dọn, policy nào áp dụng, resource nào đã xóa và resource nào còn tồn tại.

## 19. Ví dụ end-to-end: dọn preview environment khi pull request đóng

Một developer mở pull request 4821 cho checkout-api. IDP tạo preview environment, triển khai ứng dụng và gắn environment ID vào namespace, database tạm, DNS và secret reference. Environment có TTL 72 giờ tính từ lúc Ready và maximum lifetime 7 ngày.

Khi pull request được merge:
1. Webhook gửi sự kiện PR closed kèm repository và PR number.
2. Event consumer xác thực nguồn và tìm environment mapping.
3. Registry chuyển environment sang Expiring, ghi reason là pull-request-closed.
4. Portal thông báo thời điểm cleanup và artifact sẽ được giữ.
5. Sau grace period, scheduler kiểm tra không có renewal hoặc exception.
6. Cleanup workflow claim environment generation.
7. Worker chặn deploy mới và kiểm tra pipeline/test run.
8. Worker lưu test report và build artifact theo retention.
9. Worker dừng workload, gỡ ingress và revoke temporary credential.
10. Worker xóa database/namespace theo ownership và dependency policy.
11. Worker gỡ DNS, secret reference và catalog relationship.
12. Discovery xác minh không còn resource exclusive thuộc environment.
13. Registry chuyển Cleaned và portal hiển thị lịch sử cleanup.

Nếu webhook PR closed bị gửi hai lần, idempotency key và lifecycle state ngăn tạo hai cleanup workflow độc lập. Nếu worker chết sau khi xóa namespace, worker mới đọc checkpoint và tiếp tục các bước còn lại. Nếu database được đánh dấu Retained theo policy, workflow phải tách nó khỏi dependency của environment, gắn owner và expiry riêng rồi ghi nhận là retained resource. Environment chỉ được đánh dấu Cleaned khi resource retained đã được chuyển sang lifecycle độc lập và mọi resource còn thuộc phạm vi cleanup bắt buộc đã được xác minh là thu hồi; nếu vẫn còn resource bắt buộc phải xóa, giữ trạng thái CleanupFailed hoặc partial cleanup.

~~~mermaid
flowchart TD
    PR[Pull request closed] --> EVENT[Validate source event]
    EVENT --> ENV[Find environment mapping]
    ENV --> EXP[Mark Expiring]
    EXP --> GRACE[Notify owner and wait grace period]
    GRACE --> CHECK{Renewal or exception?}
    CHECK -->|Yes| READY[Return to Ready or Exception]
    CHECK -->|No| CLEAN[Run cleanup workflow]
    CLEAN --> POST[Discover and verify resources]
    POST -->|All required resources gone| DONE[Mark Cleaned]
    POST -->|Resources remain| FAILED[CleanupFailed / ownership review]
    FAILED --> CLEAN
~~~

## 20. Những sai lầm thường gặp

### 20.1. Dùng TTL nhưng không có owner

Một timestamp expiry không giúp xử lý ngoại lệ hoặc trả lời ai cần được thông báo. Mọi environment phải có owner/team và service hoặc request gốc.

### 20.2. Dùng inactivity dựa trên health check

Health check và metric scrape có thể chạy liên tục dù không có người sử dụng. Chỉ dùng hoạt động được xác thực và có ý nghĩa nghiệp vụ để reset idle timer.

### 20.3. Xóa resource theo tên hoặc tag đơn lẻ

Tên có thể trùng, tag có thể bị sửa và resource có thể được chia sẻ. Dùng provider ID, environment ID, generation và ownership mapping để xác định chính xác phạm vi.

### 20.4. Coi namespace deletion là cleanup hoàn chỉnh

External database, disk, load balancer, DNS và credential có thể tồn tại bên ngoài namespace. Cần inventory và post-check trên tất cả provider liên quan.

### 20.5. Cho phép gia hạn vô hạn

Gia hạn không có maximum lifetime làm mất ý nghĩa của môi trường tạm. Dùng inactivity timeout, max age và exception có approver.

### 20.6. Xóa dữ liệu trước khi lưu artifact cần thiết

Test report, log và snapshot có thể cần cho debugging hoặc audit. Xác định retention trước cleanup và tránh snapshot dữ liệu nhạy cảm không có lý do.

### 20.7. Không kiểm tra operation đang chạy

Cleanup có thể xóa môi trường trong lúc deploy hoặc test. Chặn operation mới, kiểm tra active run và đồng bộ lifecycle transition trước side effect.

### 20.8. Đánh dấu Cleaned sau khi gửi lệnh delete

Provider API có thể trả operation pending hoặc delete thất bại. Chỉ chuyển Cleaned sau khi post-check xác nhận resource đã biến mất hoặc được xử lý theo retention/exception đã duyệt.

### 20.9. Không phục hồi cleanup workflow

Worker có thể chết giữa các bước. Nếu không có checkpoint và idempotency, retry có thể bỏ sót resource hoặc xóa lặp. Lưu trạng thái từng step và reconcile với provider.

## 21. Lộ trình triển khai

Có thể triển khai quản lý thời hạn môi trường theo từng giai đoạn:

1. **Phân loại environment:** xác định preview, CI test, sandbox, demo, shared integration và môi trường dài hạn.
2. **Chuẩn hóa metadata:** tạo environment ID, owner, service, profile, TTL, max age, resource mapping và policy version.
3. **Thiết lập registry:** lưu lifecycle state và timestamps trong nguồn bền vững.
4. **Gắn labels/tags:** liên kết resource provider với environment ID và owner.
5. **Xây expiry scheduler:** tìm môi trường hết hạn và claim có điều kiện.
6. **Tạo portal lifecycle:** hiển thị TTL, renewal, exception, cost và cleanup status.
7. **Triển khai notification/grace period:** cho owner biết trước khi cleanup.
8. **Xây dependency-aware cleanup workflow:** có checkpoint, idempotency, retry và post-check.
9. **Bắt đầu với preview/CI:** chọn resource dễ tái tạo, dữ liệu synthetic và phạm vi ít rủi ro.
10. **Mở rộng sang sandbox:** bổ sung inactivity timeout, renewal và quota.
11. **Bổ sung discovery/reconciliation:** tìm resource còn sót hoặc được tạo ngoài luồng.
12. **Đo lường và tinh chỉnh:** theo dõi cleanup lag, orphan cost, false cleanup và developer interruption.

Nên chạy chế độ report-only trước khi bật delete tự động. Trong giai đoạn này, scheduler chỉ tạo candidate và báo cáo resource sẽ bị dọn; owner có thể xác nhận mapping, dependency và policy. Sau khi false positive ở mức chấp nhận được, bật cleanup cho một nhóm environment nhỏ rồi mở rộng.

## 22. Checklist trước khi bật auto cleanup

- [ ] Mỗi môi trường có ID ổn định, owner, service và environment class.
- [ ] TTL, start time, expiry và maximum lifetime được định nghĩa rõ.
- [ ] Policy version và renewal rule được lưu trong registry.
- [ ] Resource được gắn environment ID và provider identity.
- [ ] Shared/external/retained resource được phân loại.
- [ ] Có dependency graph hoặc cleanup adapter theo loại resource.
- [ ] Có grace period và thông báo phù hợp.
- [ ] Renewal và cleanup transition được đồng bộ bằng conditional update/lease.
- [ ] Cleanup worker kiểm tra generation và state ngay trước side effect.
- [ ] Mỗi bước cleanup có checkpoint, idempotency và retry policy.
- [ ] Artifact, log, snapshot và data retention được xác định trước.
- [ ] Secret, token và workload identity được revoke đúng semantics.
- [ ] Có post-check và trạng thái CleanupFailed cho partial cleanup.
- [ ] Discovery có thể tìm resource còn sót sau cleanup.
- [ ] Có audit trail, dashboard, alert và kill switch.
- [ ] Đã thử nghiệm worker restart, webhook trùng, renewal race và provider timeout.
- [ ] Đã chạy report-only và pilot trước khi mở rộng.

## 23. Nguyên tắc thực hành

- Gắn mỗi môi trường tạm với owner, service, mục đích, environment ID và nguồn yêu cầu.
- Phân biệt TTL, inactivity timeout, grace period và maximum lifetime.
- Chọn policy theo loại môi trường; staging hoặc shared integration không tự động là ephemeral.
- Tính expiry theo mốc rõ ràng và lưu timestamp có timezone.
- Cho phép renewal theo quyền, hoạt động, quota, budget và maximum lifetime.
- Dùng event để phản ứng nhanh và scheduler để phát hiện expiry bị bỏ lỡ.
- Lưu lifecycle state trong registry bền vững; không dựa vào timer trong process.
- Dùng dependency graph và ownership mode để dọn đúng thứ tự, bảo vệ shared resource.
- Lưu artifact cần thiết và áp retention trước khi xóa dữ liệu.
- Thu hồi credential và quyền tạm theo đúng semantics của provider.
- Làm cleanup idempotent, có checkpoint, retry và post-check.
- Đồng bộ cleanup với deploy/test đang chạy bằng lifecycle state, lease và generation.
- Chỉ đánh dấu Cleaned khi đã xác minh phạm vi tài nguyên bắt buộc.
- Đo cleanup lag, orphan cost, partial failure và developer interruption.

Quản lý thời hạn và tự động dọn môi trường tạm giúp IDP giữ được tốc độ self-service mà không để tài nguyên thử nghiệm tích lũy vô hạn. Khi mỗi môi trường có owner, TTL, policy và dependency rõ ràng, platform có thể thông báo đúng lúc, xử lý gia hạn có kiểm soát và thu hồi theo workflow có thể phục hồi. Discovery và post-check xác nhận kết quả cuối cùng, còn metadata và audit giúp tổ chức biết môi trường nào đã tồn tại, ai sử dụng và tài nguyên nào đã được thu hồi.

