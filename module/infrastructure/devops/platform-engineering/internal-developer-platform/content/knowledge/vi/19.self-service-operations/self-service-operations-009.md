# Ngừng dịch vụ, thu hồi quyền và dọn tài nguyên theo quy trình

## Ngừng một dịch vụ cần quản lý cả vòng đời phụ thuộc

Trong Internal Developer Platform (IDP), lập trình viên có thể tự tạo service, database, queue, bucket, môi trường preview, pipeline và các quyền truy cập liên quan. Khi một ứng dụng không còn được sử dụng, nhóm cần thực hiện quy trình ngừng dịch vụ (service decommissioning) để chấm dứt hoạt động một cách có kiểm soát. Công việc này bao gồm thông báo, phân tích ảnh hưởng, chuyển giao hoặc lưu giữ dữ liệu, dừng traffic, thu hồi danh tính và quyền, xóa tài nguyên, cập nhật service catalog và lưu bằng chứng kiểm toán.

Nếu chỉ xóa repository hoặc workload, nhiều thành phần vẫn có thể tồn tại: DNS record, load balancer, database, secret, service account, IAM binding, certificate, subscription, backup, alert, dashboard, CI/CD credential và chi phí cloud. Ngược lại, xóa quá sớm có thể làm gián đoạn consumer vẫn đang phụ thuộc, mất dữ liệu cần lưu giữ hoặc phá vỡ khả năng điều tra sự cố.

Vì vậy, ngừng dịch vụ nên được xem là một workflow có chủ sở hữu, điều kiện đầu vào, các bước có thứ tự, kiểm tra sau mỗi bước và trạng thái hoàn tất rõ ràng. IDP có thể tự động hóa phần lớn thao tác nhưng vẫn cần giữ quyền quyết định cho những bước ảnh hưởng tới dữ liệu, khách hàng hoặc hệ thống production.

Một quy trình tốt cần trả lời:

- Ai có quyền yêu cầu ngừng service và ai chịu trách nhiệm xác nhận?
- Consumer, API, job, dữ liệu hoặc tài nguyên nào sẽ bị ảnh hưởng?
- Dữ liệu nào cần migrate, archive hoặc giữ lại theo retention policy?
- Khi nào có thể dừng traffic và thu hồi quyền truy cập?
- Tài nguyên nào có thể xóa tự động, tài nguyên nào cần phê duyệt riêng?
- Làm thế nào xác minh không còn workload, credential hoặc dependency bị bỏ quên?
- Nếu một bước thất bại giữa chừng, workflow có thể tiếp tục an toàn ra sao?

## Phân biệt các hành động trong vòng đời ngừng dịch vụ

Không phải mọi yêu cầu ngừng dịch vụ đều đồng nghĩa với xóa toàn bộ dữ liệu và tài nguyên ngay lập tức. Cần phân biệt các hành động:

| Hành động | Ý nghĩa | Kết quả mong đợi |
|---|---|---|
| Disable | Tạm vô hiệu hóa một khả năng hoặc endpoint | Không nhận hành động mới qua phạm vi bị disable |
| Suspend | Tạm dừng hoạt động nhưng giữ tài nguyên để có thể khôi phục | Workload không phục vụ hoặc không xử lý công việc trong thời gian suspend |
| Retire | Đưa service ra khỏi hoạt động chính thức theo kế hoạch | Consumer được chuyển đổi, trạng thái vòng đời được cập nhật |
| Decommission | Thực hiện quy trình kết thúc hoạt động và thu hồi thành phần liên quan | Traffic, quyền, workload và tài nguyên được xử lý theo policy |
| Delete | Xóa một đối tượng hoặc dữ liệu cụ thể | Đối tượng bị xóa sau khi đáp ứng điều kiện và retention |
| Archive | Giữ dữ liệu hoặc metadata ở dạng chỉ đọc để tra cứu sau này | Có thể truy xuất theo quyền và thời hạn lưu giữ |

Một service có thể được retire nhưng database vẫn cần archive trong thời hạn lưu giữ. Một workload có thể bị suspend trong lúc điều tra nhưng chưa được decommission. Một API có thể bị disable cho consumer mới trong khi consumer hiện tại được chuyển đổi.

Nên dùng trạng thái và hành động riêng thay vì một nút “Delete service” thực hiện tất cả. Tên gọi rõ ràng giúp người yêu cầu hiểu tác động và giúp Platform xác định đúng policy.

## Thiết kế workflow decommissioning

### Các giai đoạn chính

Một workflow tham khảo có thể gồm:

1. Tiếp nhận yêu cầu và xác thực requester.
2. Xác minh owner, mục đích, phạm vi và thời điểm dự kiến.
3. Phân tích dependency, consumer và tài nguyên liên quan.
4. Đánh giá retention, legal hold, backup và nghĩa vụ dữ liệu.
5. Lập kế hoạch chuyển đổi, thông báo và phê duyệt.
6. Đóng băng thay đổi hoặc ngừng nhận traffic mới.
7. Drain traffic, job và message đang xử lý.
8. Migrate hoặc archive dữ liệu cần giữ.
9. Thu hồi identity, secret, quyền truy cập và network exposure.
10. Xóa workload và tài nguyên được phép thu hồi.
11. Reconcile inventory để phát hiện tài nguyên còn sót.
12. Cập nhật catalog, billing, alert, tài liệu và audit.
13. Đánh dấu decommission hoàn tất khi mọi điều kiện đã được xác minh.

~~~mermaid
flowchart TD
    A[Request decommission] --> B[Authenticate requester and owner]
    B --> C[Dependency and impact analysis]
    C --> D[Retention, backup and legal review]
    D --> E[Plan, notify and approve]
    E --> F[Freeze changes and stop new traffic]
    F --> G[Drain requests, jobs and messages]
    G --> H[Migrate or archive required data]
    H --> I[Revoke identities, secrets and access]
    I --> J[Delete workloads and eligible resources]
    J --> K[Reconcile inventory and verify]
    K --> L[Update catalog, billing and audit]
    L --> M[Decommissioned]
~~~

Thứ tự có ý nghĩa. Ví dụ, không nên xóa database trước khi xác định consumer và hoàn tất migration. Không nên thu hồi workload identity trước khi drain nếu worker vẫn cần quyền hoàn thành tác vụ đang chạy. Một số bước có thể song song sau khi các điều kiện phụ thuộc đã đạt, nhưng workflow phải biểu diễn rõ các dependency đó.

### Mô hình trạng thái

Có thể dùng các trạng thái như:

| Trạng thái | Ý nghĩa |
|---|---|
| REQUESTED | Yêu cầu đã được tiếp nhận |
| VALIDATING | Đang xác minh quyền, owner và phạm vi |
| ANALYZING | Đang phân tích dependency, dữ liệu và tác động |
| AWAITING_APPROVAL | Đang chờ các phê duyệt bắt buộc |
| SCHEDULED | Đã được duyệt và có lịch thực hiện |
| FREEZING | Đang chặn thay đổi hoặc request mới |
| DRAINING | Đang hoàn tất traffic, job và message |
| MIGRATING | Đang chuyển hoặc archive dữ liệu |
| REVOKING | Đang thu hồi danh tính và quyền |
| DELETING | Đang xóa workload hoặc tài nguyên đủ điều kiện |
| VERIFYING | Đang đối soát và xác minh kết quả |
| COMPLETED | Các điều kiện decommission đã đạt |
| BLOCKED | Chưa thể tiếp tục do dependency, retention hoặc approval |
| FAILED | Workflow gặp lỗi cần xử lý |
| CANCELLED | Yêu cầu được hủy trước khi hoàn tất |

Trạng thái workflow không nhất thiết đồng nhất với lifecycle của service trong catalog. Service có thể chuyển sang retiring khi kế hoạch được chấp thuận, retired khi ngừng phục vụ và archived khi metadata được giữ để tra cứu. Catalog nên thể hiện rõ trạng thái hiện tại cùng liên kết tới operation decommission.

### Phân biệt workflow state với resource state

Một workflow có thể ở trạng thái FAILED trong khi một số tài nguyên đã được xóa và một số vẫn còn. Không nên suy luận rằng workflow thất bại nghĩa là không có thay đổi nào xảy ra. Cần lưu trạng thái từng resource và từng step, để operator biết phần nào đã hoàn tất và phần nào cần retry hoặc can thiệp.

Ví dụ:

- Ingress đã bị xóa.
- Deployment đã scale về 0.
- Database vẫn còn vì đang chờ archive.
- Workload identity chưa bị thu hồi vì còn một job drain đang chạy.

Portal nên trình bày tiến độ theo từng nhóm tài nguyên và chỉ đánh dấu COMPLETED khi điều kiện cuối cùng đạt. Nếu có tài nguyên được giữ lại có chủ đích, cần ghi lý do, owner và thời hạn review.

## Tiếp nhận yêu cầu và xác minh quyền

### Ai được yêu cầu ngừng dịch vụ?

Requester có thể là service owner, người đại diện team, người quản trị Platform hoặc một workflow tự động theo chính sách vòng đời. Backend cần xác minh requester có quyền đối với service và hành động được yêu cầu.

Không nên tin trường owner do client gửi. Platform cần đối chiếu service ID với service catalog và xác định nhóm sở hữu hiện tại. Nếu service đã chuyển owner, yêu cầu cần được đánh giá theo quyền hiện hành và lịch sử bàn giao.

Một request có thể chứa:

- Service ID và môi trường hoặc phạm vi cần ngừng.
- Lý do ngừng và trạng thái thay thế nếu có.
- Thời điểm dự kiến bắt đầu và hoàn tất.
- Owner và requester đã xác thực.
- Consumer hoặc hệ thống thay thế đã xác định.
- Yêu cầu giữ dữ liệu, archive và retention.
- Ticket/change reference nếu quy trình tổ chức yêu cầu.
- Phạm vi tài nguyên hoặc dependency cần xử lý.

Ví dụ:

~~~yaml
apiVersion: platform.example.io/v1
kind: DecommissionRequest
metadata:
  id: dcm-2026-014
  serviceId: legacy-orders-api
  requestedBy: user-1842
  owner: team-commerce
spec:
  reason: "Đã chuyển chức năng sang orders-api-v2"
  targetDate: "2026-12-15T02:00:00Z"
  scope:
    environments:
      - production
      - staging
  dataDisposition:
    mode: archive
    retentionPolicy: business-records-7y
  replacementService: orders-api-v2
  changeReference: CHG-4812
status: REQUESTED
~~~

Đây là cấu trúc minh họa. Các trường cụ thể cần phù hợp với schema và policy của tổ chức. Không nên để requester tự chọn retentionPolicy hoặc đánh dấu approved; backend phải xác định lựa chọn hợp lệ và lưu quyết định phê duyệt riêng.

### Xác minh owner và separation of duties

Ngừng một service production hoặc xóa dữ liệu có thể gây ảnh hưởng lớn. Có thể yêu cầu:

- Service owner xác nhận phạm vi và lý do.
- Owner của dependency hoặc consumer xác nhận kế hoạch chuyển đổi khi cần.
- Data owner hoặc compliance role xác nhận retention/disposition.
- Approver production xác nhận thời điểm và tác động.
- Operator có quyền thực thi chỉ chạy workflow đã được phê duyệt.

Requester không nên tự phê duyệt thao tác nhạy cảm nếu policy yêu cầu separation of duties. Các quyết định của con người cần được lưu cùng approver identity, thời điểm, phạm vi và lý do. Policy engine tự động kiểm tra điều kiện cần được ghi thành policy decision riêng.

### Yêu cầu có thể bị từ chối hoặc block

Một yêu cầu có thể bị block nếu:

- Service không có owner hợp lệ.
- Consumer production còn hoạt động và chưa có kế hoạch chuyển đổi.
- Dữ liệu nằm trong legal hold hoặc retention chưa hết.
- Có incident hoặc investigation đang mở.
- Backup chưa hoàn tất hoặc chưa xác minh khả năng restore.
- Tài nguyên được chia sẻ với service khác.
- Requester không có quyền hoặc approval chưa đủ.
- Thời điểm ngừng không đáp ứng change window.

Thông báo cần nêu điều kiện còn thiếu, owner cần hành động và bước tiếp theo. Không nên tự động bỏ qua một block chỉ vì đã tới ngày dự kiến decommission.

## Phân tích dependency và tác động trước khi ngừng

### Dùng service catalog và dependency graph

Trước khi ngừng service, cần tìm:

- API consumer và service gọi trực tiếp.
- Consumer bắc cầu thông qua service khác.
- Job, scheduler, webhook và integration sử dụng endpoint.
- Database, queue, topic, bucket và secret mà service sở hữu hoặc dùng chung.
- DNS, gateway, certificate, load balancer và network policy.
- Dashboard, alert, SLO, runbook và pipeline.
- Service account, IAM binding và workload identity.
- Backup, replication và hệ thống archive.

Service catalog có thể cung cấp dependency đã khai báo. Observability, API gateway hoặc service mesh cung cấp kết nối được quan sát. Hai nguồn nên được đối chiếu vì một consumer có thể chỉ chạy theo lịch hoặc không phát sinh traffic trong khoảng quan sát.

Không nên kết luận “không có consumer” chỉ vì dashboard không thấy request trong vài ngày. Hãy xem lịch chạy batch, consumer hiếm, hệ thống bên ngoài và hợp đồng API đã công bố. Nếu chưa đủ bằng chứng, giữ trạng thái BLOCKED hoặc yêu cầu xác nhận từ owner liên quan.

### Phân biệt dependency sở hữu và dependency dùng chung

Một service có thể sở hữu database riêng nhưng sử dụng chung cluster, broker hoặc secret manager. Khi decommission, chỉ được xóa tài nguyên có ownership và phạm vi rõ ràng.

Ví dụ:

- Database riêng của service có thể được archive và xóa sau retention.
- Topic riêng có thể được drain và xóa nếu không còn consumer.
- Namespace riêng có thể được xóa sau khi workload và secret đã được xử lý.
- Cluster dùng chung không được xóa chỉ vì một service ngừng hoạt động.
- IAM role dùng chung cần được rà soát và chỉ loại bỏ binding thuộc service đó.

Tài nguyên dùng chung cần được giữ lại và chỉ gỡ quan hệ hoặc quyền của service đã ngừng. Platform nên có resource ownership metadata để tránh xóa nhầm.

### Tạo impact report có thể review

Trước khi phê duyệt, workflow có thể tạo impact report gồm:

- Danh sách consumer và owner của consumer.
- API/endpoint sẽ ngừng.
- Tài nguyên riêng và tài nguyên dùng chung.
- Dữ liệu cần archive hoặc migrate.
- Identity, secret và quyền cần thu hồi.
- Chi phí định kỳ dự kiến được loại bỏ.
- Rủi ro, điều kiện block và các bước xác minh.

Impact report cần có timestamp và nguồn dữ liệu. Khi dependency graph thay đổi sau lúc phê duyệt, workflow nên đánh giá lại trước khi thực thi.

## Lập kế hoạch chuyển đổi và thông báo

### Thông báo cho consumer và stakeholder

Ngừng một service có thể ảnh hưởng tới nhóm không trực tiếp sở hữu nó. Kế hoạch cần thông báo:

- Service/API sẽ ngừng và phạm vi môi trường.
- Thời điểm bắt đầu ngừng nhận request mới.
- Endpoint hoặc service thay thế.
- Hạn chuyển đổi và thời gian hỗ trợ song song nếu có.
- Hành động consumer cần thực hiện.
- Kênh hỗ trợ và owner chịu trách nhiệm.
- Thời điểm xóa tài nguyên và dữ liệu nếu đã được phép.

Thông báo nên dựa trên consumer đã xác định từ catalog và nguồn quan sát. Với API public hoặc đối tác, cần quy trình thông báo theo hợp đồng riêng. Không nên chỉ gửi thông báo cho owner nội bộ rồi giả định mọi consumer đều đã biết.

### Chạy song song và chuyển traffic

Nếu service có replacement, có thể triển khai service mới trước, chuyển consumer theo từng đợt và quan sát kết quả. Trong thời gian chuyển đổi, hai service có thể cùng tồn tại nhưng cần xác định rõ:

- Dữ liệu nào là nguồn sự thật.
- Cách đồng bộ hoặc chuyển dữ liệu.
- Consumer nào đã chuyển và consumer nào còn dùng endpoint cũ.
- Cách xử lý request đang chạy.
- Điều kiện dừng service cũ.

Không nên để hai service cùng ghi vào một nguồn dữ liệu mà không có chiến lược consistency. Nếu cần dual-write hoặc replication, phải thiết kế và kiểm tra riêng.

### Deprecation trước khi shutdown

Với API hoặc integration, có thể đánh dấu deprecated trước khi ngừng hoàn toàn. Response header, tài liệu hoặc catalog có thể chỉ ra ngày sunset và endpoint thay thế. Logging có thể ghi nhận consumer vẫn sử dụng API cũ.

Deprecation là giai đoạn chuyển đổi, không phải bằng chứng rằng consumer đã ngừng sử dụng. Chỉ chuyển sang shutdown khi điều kiện sử dụng và approval đã đạt.

## Ngừng nhận traffic và drain công việc

### Freeze thay đổi

Trước khi shutdown, có thể đóng băng thay đổi cấu hình hoặc release để tránh trạng thái thay đổi trong lúc decommission. Freeze cần có phạm vi và thời hạn, đồng thời cho phép hành động khẩn cấp nếu cần.

Nên ghi lại configuration revision và deployment state trước khi bắt đầu. Nếu cần hủy workflow, có thể dùng dữ liệu này để xác định trạng thái ban đầu hoặc khởi động lại theo quy trình phục hồi.

### Chặn request mới

Có thể ngừng nhận traffic mới bằng cách:

- Gỡ service khỏi routing hoặc load balancer.
- Cập nhật API gateway route.
- Đánh dấu endpoint không còn nhận request mới.
- Ngừng scheduler tạo job mới.
- Tạm dừng consumer subscription hoặc producer theo thứ tự phù hợp.

Thứ tự phụ thuộc kiến trúc. Nếu dừng consumer trước khi producer ngừng gửi, backlog có thể tăng. Nếu dừng producer trước, consumer có thể drain phần message còn lại. Cần phân biệt request đồng bộ, job theo lịch và message bất đồng bộ.

### Drain request và message đang xử lý

Drain cho phép request hoặc job đang chạy hoàn tất trong thời gian giới hạn trước khi dừng workload. Có thể dùng:

- Readiness chuyển sang không nhận traffic mới.
- Graceful shutdown và termination grace period.
- Chờ request in-flight hoàn tất.
- Dừng producer trước khi drain consumer.
- Chờ queue lag về ngưỡng chấp nhận hoặc archive message theo policy.
- Dừng scheduler và xác minh không còn job mới được tạo.

Không nên xóa Pod hoặc VM ngay khi đã gỡ route nếu ứng dụng còn giao dịch chưa hoàn tất. Với message broker, cần xác định retention và cách xử lý message chưa được consume. Nếu không thể drain trong thời gian cho phép, workflow phải ghi nhận và yêu cầu quyết định xử lý rõ ràng.

### Xác minh không còn traffic

Sau khi gỡ route, theo dõi request count, connection, queue activity và log trong một cửa sổ quan sát phù hợp. Một khoảng không có traffic không đủ chứng minh service không còn consumer nếu có tác vụ định kỳ hoặc traffic hiếm.

Kết hợp:

- Gateway/access log.
- Service mesh hoặc network flow.
- Application request metrics.
- Scheduler/job inventory.
- Message broker consumer/producer metadata.
- Xác nhận của consumer owner.

Khi các tín hiệu đủ tin cậy, có thể tiếp tục shutdown. Nếu còn traffic, cần xác định nguồn và xử lý trước khi xóa endpoint.

## Xử lý dữ liệu, backup và retention

### Phân loại dữ liệu trước khi xóa

Database hoặc object storage có thể chứa dữ liệu nghiệp vụ, dữ liệu cá nhân, audit, log, cache hoặc dữ liệu thử nghiệm. Mỗi loại có yêu cầu lưu giữ khác nhau.

Trước khi xóa, cần xác định:

- Data owner và mục đích xử lý.
- Classification và độ nhạy.
- Retention period và legal hold.
- Yêu cầu archive, export hoặc migration.
- Mã hóa, khóa và quyền truy cập sau archive.
- Khả năng restore và người chịu trách nhiệm.
- Thời điểm được phép xóa vĩnh viễn.

Không nên suy luận rằng service đã ngừng thì dữ liệu của nó cũng có thể xóa. Retention policy có thể yêu cầu giữ dữ liệu lâu hơn vòng đời ứng dụng.

### Backup không đồng nghĩa với archive

Backup phục vụ phục hồi sau sự cố trong một khoảng thời gian. Archive phục vụ lưu giữ dài hạn, tra cứu hoặc đáp ứng yêu cầu pháp lý/nghiệp vụ. Một bản backup có thể hết hạn theo retention ngắn và không phù hợp làm hồ sơ lưu trữ.

Nếu cần giữ dữ liệu, hãy xác định định dạng archive, vị trí, encryption, quyền đọc, retention và quy trình truy xuất. Nên kiểm tra restore hoặc đọc thử archive trước khi xóa nguồn dữ liệu nếu quy trình yêu cầu.

### Migration sang service thay thế

Khi chuyển dữ liệu sang service mới, cần:

1. Xác định schema và mapping.
2. Chọn chiến lược full migration, incremental hoặc dual-run.
3. Kiểm tra consistency và số lượng bản ghi.
4. Xác minh quyền và encryption tại đích.
5. Chạy kiểm thử consumer trên dữ liệu mới.
6. Chuyển traffic theo kế hoạch.
7. Theo dõi sai lệch và khả năng phục hồi.
8. Chỉ xóa nguồn sau khi điều kiện chấp nhận đạt.

Migration cần có log và checkpoint để retry mà không tạo dữ liệu trùng hoặc bỏ sót. Với dữ liệu lớn, nên tách bước copy, validation và cutover.

### Legal hold và yêu cầu xóa dữ liệu

Nếu dữ liệu đang nằm trong legal hold hoặc investigation, workflow phải chặn xóa và chuyển tới người có thẩm quyền. Ngược lại, một số dữ liệu cá nhân có thể cần được xóa theo chính sách hoặc yêu cầu hợp lệ.

Retention và deletion có thể tạo ra yêu cầu khác nhau giữa các loại dữ liệu. Cần áp dụng policy theo classification và thẩm quyền, ghi lại quyết định, phạm vi và kết quả. Không tự động xóa backup hoặc archive đang bị hold chỉ vì resource chính đã decommission.

## Thu hồi danh tính, secret và quyền truy cập

### Lập inventory các danh tính liên quan

Service có thể sử dụng nhiều danh tính:

- Kubernetes service account.
- Cloud IAM role hoặc service principal.
- Workload identity hoặc SPIFFE identity.
- CI/CD deploy token và registry credential.
- Database user, broker credential và storage key.
- OAuth client, API key và certificate.
- Secret reference trong secret manager.
- Quyền của developer hoặc operator được cấp riêng cho service.

Cần xác định danh tính nào chỉ thuộc service, danh tính nào dùng chung và nơi nào còn tham chiếu. Không nên thu hồi một role dùng chung nếu các service khác vẫn cần nó.

### Thu hồi theo thứ tự an toàn

Một thứ tự tham khảo:

1. Ngừng tạo request và workload mới.
2. Drain công việc đang chạy.
3. Ngừng hoặc khóa các credential có thể tạo thay đổi mới nếu phù hợp.
4. Thu hồi token, API key và certificate riêng của service.
5. Gỡ IAM binding, RBAC và network permission thuộc service.
6. Xóa service account hoặc workload identity khi không còn consumer.
7. Thu hồi secret reference và xóa secret theo policy.
8. Kiểm tra log/audit để xác nhận không còn sử dụng.

Thứ tự cụ thể phụ thuộc cơ chế thực thi. Ví dụ, worker teardown có thể cần một identity đặc biệt để xóa resource; identity đó chỉ nên bị thu hồi sau khi cleanup hoàn tất. Có thể dùng một teardown identity có quyền hẹp và thời hạn ngắn.

### Thu hồi không chỉ là xóa secret

Xóa secret khỏi secret manager không nhất thiết vô hiệu hóa credential nếu hệ thống đích vẫn chấp nhận token hoặc key đã phát hành. Cần revoke hoặc rotate ở hệ thống đích, kiểm tra token/session còn hiệu lực và gỡ policy cho phép truy cập.

Với certificate, cần thu hồi hoặc để hết hạn theo cơ chế PKI; với OAuth client, cần disable client hoặc rotate credential; với database user, cần revoke role/session và xác minh connection mới bị từ chối.

### Kiểm tra quyền còn sót

Sau khi thu hồi, cần rà soát:

- IAM policy và binding.
- Kubernetes Role/RoleBinding và ServiceAccount.
- Database role và active session.
- Broker ACL, topic permission và consumer group.
- Bucket policy, access key và object lock.
- Gateway route, mTLS certificate và trust mapping.
- CI/CD variable, deploy key và webhook secret.
- DNS record, ingress và firewall rule.

Một danh tính không còn được dùng nhưng vẫn có quyền truy cập là rủi ro tồn dư. Ngược lại, xóa nhầm identity dùng chung có thể làm gián đoạn service khác. Vì vậy, việc thu hồi phải dựa trên inventory và ownership.

## Dọn tài nguyên và cập nhật hệ thống liên quan

### Xác định tài nguyên có thể thu hồi

Tài nguyên thường cần xem xét:

- Deployment, StatefulSet, Job, CronJob và Pod.
- Namespace hoặc workspace riêng.
- Database, schema, snapshot và replica.
- Queue, topic, subscription và consumer group.
- Bucket, object và lifecycle rule.
- Load balancer, ingress, DNS, IP và certificate.
- Secret, config map và parameter.
- Storage volume, backup và snapshot.
- Monitoring dashboard, alert rule và synthetic check.
- CI/CD pipeline, runner registration và artifact retention rule.
- Service catalog entity và dependency relation.

Mỗi resource cần có owner, service ID, environment, resource ID và nguồn tạo nếu có thể. Tagging giúp inventory tìm được tài nguyên liên quan, nhưng không nên là căn cứ duy nhất để xóa nếu metadata có thể sai hoặc thiếu.

### Xóa theo dependency order

Tài nguyên cần được xóa theo thứ tự phụ thuộc. Ví dụ, có thể cần gỡ traffic và workload trước, sau đó xóa ingress, binding, credential và cuối cùng mới xóa database hoặc storage. Với cloud resource, cần kiểm tra dependency như snapshot, volume attachment, DNS alias hoặc backup policy.

Không có thứ tự cố định cho mọi loại kiến trúc. Workflow nên mô hình hóa dependency graph và các bước teardown theo resource type. Nếu một resource được dùng chung, workflow chỉ gỡ liên kết của service đang ngừng và giữ resource.

### Cập nhật catalog, DNS và observability

Sau khi ngừng service, cần:

- Đổi lifecycle trong catalog sang retired hoặc archived.
- Gỡ endpoint và dependency relation đã hết hiệu lực.
- Giữ metadata lịch sử theo retention.
- Gỡ DNS, gateway route và certificate không còn dùng.
- Tắt alert, dashboard hoặc synthetic monitor riêng sau khi xác minh.
- Gỡ billing allocation hoặc cost owner nếu cần.
- Cập nhật tài liệu, runbook và danh sách API.
- Giữ liên kết tới decommission operation và audit record.

Không nên xóa catalog record ngay khi workload biến mất. Metadata lịch sử giúp người dùng hiểu service từng tồn tại, truy vết API cũ và điều tra sự cố hoặc thay đổi trước đây.

## Tự động hóa teardown an toàn

### Idempotency

Một workflow teardown có thể chạy lại do timeout, retry hoặc operator resume. Mỗi bước cần idempotent: nếu resource đã được xóa thì lần chạy sau nhận biết trạng thái đó và tiếp tục, không tạo side effect mới.

Ví dụ logic:

~~~text
for each resource in approved_decommission_plan:
    current = inventory.lookup(resource.id)

    if current is absent:
        record_step(resource.id, "ALREADY_ABSENT")
        continue

    verify_owner_and_scope(current, request)
    verify_retention_and_holds(current)
    delete_or_detach(current)
    verify_absent_or_retained(current)
    record_step_result(resource.id)
~~~

Đây là pseudocode mô tả ý tưởng, không phải lệnh xóa dùng trực tiếp. Trong hệ thống thật, cần kiểm tra optimistic concurrency, quyền, resource version và trạng thái phụ thuộc trước khi thực thi.

### Dry-run và plan review

Trước khi xóa, Platform có thể tạo plan liệt kê hành động dự kiến:

- Resource ID và loại resource.
- Owner và service liên quan.
- Hành động detach, revoke, archive hoặc delete.
- Dependency còn lại.
- Policy và retention result.
- Rủi ro hoặc cảnh báo.
- Thao tác cần approval bổ sung.

Dry-run giúp owner và approver review tác động trước khi thực thi. Tuy nhiên, plan có thể lỗi thời nếu dependency hoặc ownership thay đổi. Trước mỗi bước destructive, workflow cần kiểm tra lại các điều kiện quan trọng và version của resource.

### Reconciliation

Một reconciler định kỳ so sánh trạng thái mong muốn của decommission request với inventory thực tế. Nếu resource vẫn tồn tại sau teardown, nó có thể tạo task retry hoặc cảnh báo. Nếu resource đã biến mất do một thao tác khác, reconciler cập nhật trạng thái theo bằng chứng thay vì cố xóa lần nữa.

Reconciliation cần có giới hạn và audit. Không nên tự động xóa mọi resource không tìm thấy owner; có thể resource thuộc hệ thống khác hoặc metadata đồng bộ đang chậm. Trường hợp không xác định cần được đưa vào hàng đợi xử lý.

### Compensation và điểm dừng an toàn

Không phải thao tác nào cũng có thể rollback. Xóa dữ liệu hoặc thu hồi certificate có thể không đảo ngược ngay. Workflow cần xác định checkpoint trước những hành động không thể phục hồi.

Nếu lỗi xảy ra:

- Dừng các bước tiếp theo phụ thuộc vào bước lỗi.
- Giữ lại resource cần thiết cho điều tra hoặc phục hồi.
- Ghi trạng thái từng bước và lý do.
- Cho phép retry nếu hành động idempotent.
- Dùng compensation chỉ khi có phương án được thiết kế và kiểm tra.
- Yêu cầu operator hoặc approver nếu cần quyết định thủ công.

Không nên tự tạo lại database đã xóa như một compensation nếu dữ liệu gốc hoặc backup không còn đảm bảo. Có những hành động chỉ có thể được xử lý bằng restore hoặc quy trình khôi phục riêng.

## Audit và bằng chứng hoàn tất

### Ghi nhận ai yêu cầu, ai duyệt và ai thực thi

Mỗi hành động quan trọng cần ghi:

- Request ID và decommission operation ID.
- Service, environment và resource ID.
- Requester identity và owner.
- Approver identity, decision, scope và thời điểm.
- Policy ID/version và kết quả đánh giá.
- Executor/workload identity.
- Hành động, thời điểm, attempt và kết quả.
- Ticket/change reference và lý do nếu có.

Requester, approver và executor có thể là các chủ thể khác nhau. Không nên chỉ lưu deletedBy hoặc createdBy vì không thể phân biệt người quyết định với workload thực hiện.

### Event log append-only

Các event có thể gồm:

- decommission.requested
- decommission.approved
- impact.assessed
- traffic.freeze.started
- traffic.drained
- data.archived
- identity.revoked
- resource.deleted
- resource.verification.completed
- decommission.completed
- decommission.blocked

Event cần có timestamp, actor, request/operation ID, target, kết quả và correlation ID. Audit store nên có quyền ghi/đọc được phân tách, retention và cơ chế phát hiện sửa đổi phù hợp. Không ghi secret hoặc dữ liệu nhạy cảm không cần thiết vào reason hay log.

### Điều kiện xác nhận hoàn tất

Không nên đánh dấu COMPLETED chỉ vì workflow đã gọi API delete. Cần xác minh:

- Không còn workload hoặc endpoint phục vụ traffic ngoài phạm vi được giữ lại.
- Không còn job hoặc message chưa được xử lý mà policy yêu cầu phải drain.
- Dữ liệu đã được migrate/archive hoặc xóa theo quyết định hợp lệ.
- Identity và quyền riêng của service đã được thu hồi.
- Tài nguyên đủ điều kiện đã biến mất khỏi inventory.
- Tài nguyên dùng chung vẫn hoạt động và không bị xóa nhầm.
- Catalog, DNS, alert, billing và tài liệu đã được cập nhật.
- Các ngoại lệ còn tồn tại có owner, lý do và thời hạn review.
- Audit evidence được lưu và có thể truy xuất.

Nếu một số tài nguyên phải được giữ lại theo retention, kết quả cần nêu rõ trạng thái archive/retained và thời điểm review hoặc xóa sau này. Hoàn tất decommission không có nghĩa mọi dữ liệu lịch sử đều bị xóa.

## Ví dụ xuyên suốt: ngừng legacy-orders-api

Nhóm team-commerce quyết định ngừng legacy-orders-api vì chức năng đã chuyển sang orders-api-v2.

**1. Gửi yêu cầu:** Service owner tạo request dcm-2026-014, nêu replacement service, ngày dự kiến và phạm vi production/staging. Platform xác thực requester và owner từ catalog.

**2. Phân tích ảnh hưởng:** Catalog cho thấy ba consumer trực tiếp và một batch job gọi API cũ. Gateway log xác nhận một consumer ít hoạt động chỉ chạy theo lịch hàng tuần. Impact report liệt kê database legacy-orders-db, topic legacy-order-events, DNS record và workload identity.

**3. Review dữ liệu:** Data owner xác định bản ghi giao dịch phải được archive theo retention policy. Backup được tạo và kiểm tra khả năng restore. Database chưa được phép xóa ngay sau khi service ngừng.

**4. Chuyển consumer:** Các consumer được chuyển sang orders-api-v2; batch job được cập nhật. API cũ chuyển sang trạng thái deprecated, phát thông báo sunset và theo dõi traffic trong thời gian chuyển đổi.

**5. Approval:** Service owner, consumer owner và approver production xác nhận impact report. Data owner xác nhận kế hoạch archive. Policy engine kiểm tra change window và điều kiện retention.

**6. Freeze và drain:** Platform ngừng nhận request mới trên endpoint cũ, dừng scheduler tạo job mới và chờ request/message đang xử lý hoàn tất. Gateway log cùng metric xác nhận không còn consumer đã biết.

**7. Thu hồi quyền:** Workload identity của service, database role, broker ACL, deploy token và certificate riêng được thu hồi theo thứ tự. Teardown worker vẫn giữ quyền giới hạn cần thiết để hoàn tất xóa tài nguyên.

**8. Dọn tài nguyên:** Deployment, namespace, ingress, DNS và topic riêng được xóa. Database được chuyển sang archive storage có mã hóa và quyền đọc hạn chế. Cluster dùng chung và broker dùng chung vẫn được giữ.

**9. Reconcile và xác minh:** Inventory xác nhận không còn workload hoặc endpoint. Một secret reference cũ còn được tìm thấy trong pipeline variable nên workflow chuyển sang BLOCKED cho tới khi owner xác nhận đã thu hồi. Sau đó reconciler chạy lại và xác minh quyền bị từ chối.

**10. Hoàn tất:** Catalog đánh dấu service retired, lưu liên kết replacement và decommission operation. Alert riêng được đóng, billing allocation được cập nhật và audit evidence được lưu. Metadata archive vẫn giữ owner cùng retention date.

Ví dụ cho thấy decommission là quá trình chuyển đổi có kiểm soát. Một resource còn tồn tại có thể là ngoại lệ hợp lệ nếu đang được giữ theo retention; ngược lại, một credential không còn cần thiết nhưng vẫn hoạt động là phần việc chưa hoàn tất.

## Những sai lầm thường gặp

- **Xóa workload ngay khi nhận yêu cầu**: consumer hoặc job có thể còn hoạt động. Hãy phân tích dependency và drain trước.
- **Chỉ dựa vào service catalog**: dữ liệu có thể cũ hoặc thiếu consumer chạy theo lịch. Hãy đối chiếu telemetry, gateway, scheduler và xác nhận owner.
- **Xóa toàn bộ tài nguyên cùng tên**: tài nguyên có thể dùng chung hoặc thuộc service khác. Hãy xác minh ownership và scope từng resource.
- **Coi backup là archive**: backup có thể hết hạn hoặc không đáp ứng truy xuất lâu dài. Hãy xác định disposition và retention riêng.
- **Xóa database ngay sau khi tắt API**: dữ liệu có thể cần migrate, archive hoặc legal hold. Hãy có data owner và policy decision.
- **Thu hồi executor identity quá sớm**: teardown không thể hoàn tất. Hãy dùng thứ tự và identity cleanup có phạm vi hẹp.
- **Chỉ xóa secret mà không revoke credential**: token/key có thể vẫn được hệ thống đích chấp nhận. Hãy revoke ở nơi xác thực.
- **Dựa vào một webhook để cleanup**: sự kiện có thể mất hoặc đến trễ. Hãy có reconciler và inventory scan.
- **Đánh dấu hoàn tất khi API delete trả thành công**: resource có thể còn tồn tại. Hãy xác minh trạng thái thực tế.
- **Không lưu lịch sử**: khó điều tra ai yêu cầu, ai duyệt và hệ thống nào thực thi. Hãy lưu audit event có định danh.
- **Xóa catalog record ngay**: mất ownership và dependency lịch sử. Hãy chuyển lifecycle và lưu metadata theo retention.
- **Không xử lý ngoại lệ còn tồn tại**: secret, DNS hoặc backup bị bỏ quên. Hãy gắn owner, lý do và thời hạn review.

## Checklist trước khi hoàn tất decommission

- [ ] Requester được xác thực và có quyền yêu cầu.
- [ ] Service owner và các approver cần thiết đã xác nhận.
- [ ] Dependency graph, consumer và tài nguyên dùng chung đã được rà soát.
- [ ] Impact report và kế hoạch thông báo/chuyển đổi đã được review.
- [ ] Retention, legal hold, backup và archive đã có quyết định của data owner.
- [ ] Consumer đã chuyển đổi hoặc xác nhận không còn sử dụng.
- [ ] Thay đổi mới đã được freeze và traffic/job/message đã drain.
- [ ] Dữ liệu đã migrate/archive hoặc được giữ theo policy.
- [ ] Identity, token, secret, certificate, IAM/RBAC và network permission riêng đã được thu hồi.
- [ ] Workload và resource đủ điều kiện đã được teardown theo dependency order.
- [ ] Tài nguyên dùng chung không bị xóa nhầm.
- [ ] Reconciler đã đối chiếu inventory và xử lý tài nguyên còn sót.
- [ ] DNS, gateway, catalog, alert, dashboard, billing và tài liệu đã được cập nhật.
- [ ] Ngoại lệ còn lại có owner, lý do và thời hạn review.
- [ ] Audit ghi requester, approver, executor, action, target và kết quả.
- [ ] Điều kiện hoàn tất được xác minh bằng trạng thái thực tế.

Ngừng dịch vụ, thu hồi quyền và dọn tài nguyên là một phần thiết yếu của vận hành tự phục vụ. Khi quy trình có dependency analysis, data disposition, phê duyệt, drain, revocation, teardown và reconciliation, tổ chức có thể kết thúc vòng đời service mà vẫn bảo vệ consumer, dữ liệu và hệ thống dùng chung. Platform cung cấp một quy trình nhất quán, có thể quan sát và kiểm toán, đồng thời giúp loại bỏ tài nguyên cùng quyền truy cập không còn cần thiết.
