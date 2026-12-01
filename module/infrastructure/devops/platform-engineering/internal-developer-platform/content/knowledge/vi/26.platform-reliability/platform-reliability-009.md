# Chuẩn bị quy trình vận hành khi portal không truy cập được

## Portal gián đoạn không nhất thiết đồng nghĩa toàn bộ nền tảng ngừng hoạt động

Developer Portal thường là điểm vào quen thuộc để lập trình viên tạo service, yêu cầu tài nguyên, xem trạng thái triển khai, tra cứu tài liệu và quản lý quyền. Khi Portal không truy cập được, người dùng có thể không thực hiện được các thao tác tự phục vụ dù ứng dụng production vẫn đang phục vụ khách hàng bình thường. Ngược lại, một sự cố ở control plane, identity provider hoặc runtime có thể khiến cả Portal lẫn những khả năng vận hành phía sau bị ảnh hưởng.

Vì vậy, quy trình vận hành khi Portal không truy cập được cần xác định chính xác thành phần nào đang lỗi, những khả năng nào còn hoạt động và hành động thay thế nào được phép sử dụng. Mục tiêu là duy trì các dịch vụ đang chạy, hỗ trợ xử lý sự cố quan trọng, bảo vệ quyền truy cập và khôi phục self-service có kiểm soát.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Developer Portal là giao diện của một hệ thống lớn hơn gồm API, service catalog, identity, policy engine, workflow engine, provisioner, runtime, observability và audit. Portal có thể ngừng phục vụ trong khi các thành phần khác vẫn hoạt động; cũng có thể Portal hiển thị được nhưng không thể hoàn tất request vì API hoặc dependency phía sau đang lỗi.

Một quy trình tốt phải giúp đội Platform và các nhóm phát triển trả lời:

- Portal không truy cập được do frontend, API, xác thực hay control plane?
- Workload production hiện tại có tiếp tục chạy và phục vụ traffic không?
- Người dùng có thể xem thông tin ở chế độ read-only hoặc dùng kênh thay thế nào?
- Thao tác production khẩn cấp được thực hiện qua đường nào và ai có quyền?
- Request đang chờ được lưu ở đâu, có nguy cơ chạy lặp hay mất trạng thái không?
- Khi Portal hoạt động lại, làm thế nào đối soát request, resource và audit?
- Mục tiêu RTO/RPO nào áp dụng cho Portal, catalog, workflow state và các thành phần nền tảng?

Không nên mặc định mọi thao tác đều có thể chuyển sang CLI hoặc gọi API trực tiếp. Kênh thay thế phải có xác thực, phân quyền, policy, audit và giới hạn phạm vi tương đương với quy trình bình thường.

## Phân biệt Portal, control plane và runtime

### Các lớp thành phần

Một IDP điển hình có thể được nhìn theo các lớp:

| Lớp | Thành phần | Vai trò |
|---|---|---|
| Experience | Developer Portal, CLI, tài liệu | Giao diện người dùng và điểm vào self-service |
| API/control plane | API gateway, service API, policy engine | Nhận request, xác thực, phân quyền và điều phối |
| Metadata | Service catalog, tenant registry, template registry | Lưu ownership, dependency, cấu hình và định nghĩa |
| Workflow | Queue, workflow engine, operation store, worker | Điều phối tác vụ bất đồng bộ và theo dõi tiến độ |
| Provisioning | Controllers, provisioners, cloud/Kubernetes adapters | Tạo và cập nhật tài nguyên |
| Runtime/data plane | Cluster, database, network, application workload | Chạy dịch vụ và xử lý traffic |
| Shared dependencies | Identity provider, DNS, secrets, artifact registry, observability | Cung cấp năng lực dùng chung |

Portal thường không nằm trên đường xử lý request của ứng dụng production. Nếu Portal lỗi nhưng runtime và dependency của ứng dụng vẫn khỏe, traffic người dùng có thể tiếp tục bình thường. Tuy nhiên, đội phát triển có thể mất khả năng xem dashboard, triển khai release hoặc yêu cầu thay đổi hạ tầng.

### Phân biệt các kiểu sự cố

| Kiểu sự cố | Triệu chứng | Khả năng còn hoạt động |
|---|---|---|
| Portal frontend | Trang trắng, lỗi tải tài nguyên, lỗi JavaScript hoặc CDN | API, CLI và workload có thể vẫn hoạt động |
| Portal/API gateway | Không truy cập được endpoint self-service | Runtime hiện tại thường vẫn chạy; API trực tiếp có thể cũng bị ảnh hưởng |
| Identity provider | Không đăng nhập hoặc refresh token được | Workload hiện tại có thể chạy; thao tác cần xác thực mới có thể bị chặn |
| Catalog/metadata store | Không tra cứu owner, service hoặc dependency | Runtime có thể chạy; provisioning và authorization phụ thuộc metadata có thể bị lỗi |
| Policy engine | Không đánh giá được quyền hoặc policy | Thao tác nhạy cảm cần dừng theo fail-closed |
| Workflow/queue/store | Request không được điều phối hoặc trạng thái bị chậm | Workload hiện tại có thể chạy; tác vụ mới có thể pending |
| Provisioner/runtime API | Không tạo hoặc cập nhật được resource | Workload hiện tại có thể tiếp tục, nhưng rollout hoặc scale có thể bị ảnh hưởng |
| Shared runtime/network | Cluster, DNS, network hoặc cloud region gặp sự cố | Có thể ảnh hưởng trực tiếp tới ứng dụng production |

Sự cố Portal và sự cố runtime có mức độ ảnh hưởng khác nhau. Quy trình cần tránh tạo ra một incident lớn hơn bằng cách thực hiện thao tác thủ công không đúng phạm vi trong lúc nguyên nhân chưa được xác định.

### Portal health không đại diện cho toàn bộ platform health

Một HTTP 200 từ trang chủ chỉ chứng minh một phần experience layer phản hồi. Nó không chứng minh API có thể tạo resource, policy engine có thể đánh giá quyền hoặc workflow có thể hoàn tất.

Nên theo dõi health riêng cho:

- Portal availability và page load.
- API availability, latency và error rate.
- Identity authentication/token issuance.
- Catalog read/write và metadata freshness.
- Policy decision availability.
- Workflow queue lag và worker health.
- Provisioning success và reconciliation backlog.
- Runtime health và application SLO.

Health dashboard và alert cho các thành phần quan trọng cần có đường truy cập độc lập với Portal chính. Nếu trang Portal là nơi duy nhất hiển thị trạng thái của chính nó, người vận hành sẽ mất thông tin đúng lúc cần nhất.

## Xác định mức độ ảnh hưởng và ưu tiên xử lý

### Đánh giá theo khả năng bị ảnh hưởng

Khi nhận báo cáo Portal không truy cập được, cần xác minh:

1. Một người dùng, một team, một region hay toàn bộ người dùng bị ảnh hưởng?
2. Lỗi chỉ xảy ra trên browser hay cả CLI/API?
3. Đăng nhập có hoạt động không?
4. Read operation và write operation có cùng bị lỗi không?
5. Các workflow đang chạy có tiếp tục tiến triển không?
6. Workload production và SLO của ứng dụng có bị ảnh hưởng không?
7. Có dấu hiệu mất dữ liệu, sai quyền hoặc thao tác lặp không?

Phạm vi và tác động nghiệp vụ quan trọng hơn số lượng lỗi HTTP đơn thuần. Portal có thể lỗi với tất cả developer nhưng không ảnh hưởng runtime; một API provisioning có thể chỉ lỗi với một tenant nhưng khiến một service quan trọng không thể phục hồi sau incident.

### Mức độ sự cố tham khảo

| Mức | Tiêu chí tham khảo | Hướng xử lý |
|---|---|---|
| SEV-1 | Sự cố platform gây ảnh hưởng trực tiếp tới nhiều dịch vụ production hoặc có nguy cơ mất dữ liệu/quyền kiểm soát nghiêm trọng | Kích hoạt incident command, ưu tiên khôi phục dịch vụ và bảo vệ dữ liệu |
| SEV-2 | Self-service diện rộng ngừng hoạt động, nhiều team không thể triển khai hoặc vận hành; có workaround giới hạn | Điều phối Platform và các owner liên quan, cập nhật thông tin thường xuyên |
| SEV-3 | Một tính năng hoặc nhóm người dùng bị ảnh hưởng, có đường thay thế an toàn | Xử lý theo owner, theo dõi backlog và thông báo phạm vi |
| SEV-4 | Lỗi nhỏ, suy giảm không đáng kể hoặc chỉ ảnh hưởng môi trường development | Theo dõi và xử lý theo quy trình thông thường |

Đây là khung minh họa. Tổ chức cần định nghĩa tiêu chí severity, người có quyền phân loại, thời gian phản hồi và cơ chế escalation theo incident policy.

### Ưu tiên theo tác động tới người dùng cuối

Khi Portal gián đoạn, nên ưu tiên:

- Duy trì và khôi phục workload production đang phục vụ người dùng.
- Hỗ trợ incident response và thao tác phục hồi đã được phê duyệt.
- Bảo vệ identity, secret, policy và audit.
- Khôi phục khả năng triển khai các bản sửa lỗi production cần thiết.
- Xử lý request self-service đang chờ.
- Khôi phục các tác vụ không khẩn cấp như tạo workspace mới hoặc cập nhật metadata thông thường.

Không nên để số lượng request provisioning mới quyết định mức ưu tiên cao hơn các dịch vụ đang ảnh hưởng khách hàng.

## Thiết kế chế độ suy giảm an toàn

### Phân loại khả năng theo chế độ hoạt động

Platform có thể định nghĩa các chế độ:

| Chế độ | Khả năng |
|---|---|
| Normal | Portal và các API self-service hoạt động bình thường |
| Degraded read-only | Cho phép xem dữ liệu đã có, chặn hoặc trì hoãn thay đổi |
| Limited operations | Chỉ cho phép một số thao tác đã định nghĩa qua kênh thay thế |
| Emergency operations | Cho phép hành động khẩn cấp có phê duyệt, scope hẹp và audit tăng cường |
| Recovery | Khôi phục dependency, đối soát trạng thái và xử lý backlog |

Chế độ hoạt động cần được quyết định theo thành phần bị lỗi. Nếu chỉ frontend lỗi, CLI hoặc API có thể tiếp tục hoạt động. Nếu policy engine hoặc identity provider lỗi, thao tác đặc quyền phải bị chặn trừ khi quy trình khẩn cấp được thiết kế riêng.

### Những khả năng có thể tiếp tục

Trong một số sự cố, Platform vẫn có thể:

- Phục vụ traffic cho workload hiện tại.
- Chạy health check và monitoring độc lập.
- Tiếp tục các workflow đã có worker và dependency khỏe.
- Cho phép xem thông tin từ read replica hoặc snapshot có timestamp.
- Nhận request vào hàng đợi bền vững nếu policy cho phép.
- Dùng CLI/API thay thế đã được xác thực và kiểm toán.
- Chạy tác vụ khôi phục theo runbook được phê duyệt.

Không phải mọi khả năng đều luôn sẵn sàng. Runbook cần ghi rõ điều kiện kích hoạt, dependency cần thiết và giới hạn cho từng đường thay thế.

### Những thao tác nên tạm dừng khi thiếu dependency

Nếu không thể xác minh quyền, tenant scope, owner hoặc trạng thái tài nguyên, nên dừng:

- Cấp quyền production mới.
- Đọc hoặc xoay secret nhạy cảm.
- Xóa resource hoặc dữ liệu.
- Thay đổi IAM/RBAC hoặc network policy.
- Tạo tài nguyên có chi phí lớn hoặc ảnh hưởng tenant khác.
- Chạy workflow có side effect không thể xác minh.

Nguyên tắc là fail-closed cho hành động nhạy cảm. Nếu không thể xác định thao tác trước đó đã thành công hay chưa, cần query và reconcile trước khi retry.

### Read-only mode cần thể hiện độ mới của dữ liệu

Một snapshot catalog hoặc dashboard cache có thể giúp developer tra cứu khi Portal/API chính không hoạt động. Tuy nhiên, dữ liệu này có thể đã cũ. Giao diện hoặc tài liệu thay thế cần hiển thị:

- Thời điểm snapshot được tạo.
- Nguồn dữ liệu.
- Phạm vi tenant/service.
- Trạng thái đồng bộ cuối.
- Những thao tác không được thực hiện dựa trên snapshot.

Không dùng snapshot cũ làm căn cứ duy nhất để cấp quyền, xóa resource hoặc thay đổi owner.

## Chuẩn bị kênh truy cập thay thế

### CLI hoặc API dự phòng

CLI/API có thể cung cấp một đường truy cập khác khi Portal frontend lỗi. Đường thay thế chỉ hữu ích nếu nó không phụ thuộc hoàn toàn vào cùng thành phần đang gặp sự cố.

Trước khi coi CLI là fallback, cần xác minh:

- CLI có gọi cùng API gateway đang lỗi không?
- API có phụ thuộc identity provider hoặc policy engine đang lỗi không?
- Credential được cấp theo scope và thời hạn nào?
- Request có được ghi operation ID và audit event không?
- Có thể tra cứu trạng thái operation mà không cần Portal không?
- CLI version và API contract có tương thích không?
- Có cách thu hồi credential và session sau sự cố không?

Nếu CLI chỉ gọi cùng API đang hỏng, nó không giải quyết được sự cố control plane. Nếu CLI gọi trực tiếp cloud hoặc Kubernetes, cần kiểm soát quyền và quy trình chặt chẽ tương đương.

### Runbook cho thao tác trực tiếp

Trong một số tình huống, operator cần truy cập hệ thống đích trực tiếp để khôi phục dịch vụ. Runbook cần xác định:

- Điều kiện được phép dùng đường trực tiếp.
- Người có thẩm quyền kích hoạt.
- Danh tính hoặc role sử dụng.
- Resource và environment trong phạm vi.
- Lệnh/API hoặc thao tác được hỗ trợ.
- Cách kiểm tra trạng thái trước và sau.
- Audit log cần thu thập.
- Cách cập nhật operation record và catalog sau khi hoàn tất.
- Cách thu hồi quyền tạm thời.

Runbook không nên chứa password, token hoặc private key tĩnh. Hãy tham chiếu secret manager hoặc cơ chế cấp credential có thời hạn.

### Break-glass access

Break-glass dành cho tình huống khẩn cấp khi quy trình truy cập thông thường không đáp ứng được và có nguy cơ ảnh hưởng lớn. Đây không phải đường thay thế mặc định cho mọi thao tác self-service.

Guardrail có thể gồm:

- Danh tính khẩn cấp riêng, được bảo vệ và xác thực mạnh.
- Phạm vi quyền tối thiểu cần cho incident.
- TTL ngắn và cơ chế tự động thu hồi.
- Lý do, incident ID và resource scope bắt buộc.
- Alert ngay khi quyền được kích hoạt.
- Audit từ identity provider và hệ thống đích.
- Review độc lập sau khi sự cố kết thúc.
- Xoay vòng credential nếu có dấu hiệu bị lộ hoặc sử dụng bất thường.

Nếu identity provider chính không khả dụng, cơ chế khẩn cấp phải được thiết kế và kiểm thử trước. Không nên dựa vào tài khoản admin dùng chung hoặc credential lưu trong tài liệu.

### Không bỏ qua policy chỉ vì Portal đang lỗi

Portal là một giao diện; policy và enforcement phải nằm ở backend hoặc hệ thống đích. Nếu Portal không truy cập được, không có nghĩa developer được phép gọi cloud API bằng quyền rộng hơn.

Mọi đường thay thế phải:

- Xác thực actor.
- Xác minh tenant và resource scope.
- Kiểm tra action được phép.
- Giới hạn thời hạn và quyền.
- Ghi request/operation ID.
- Lưu audit event và execution result.

Nếu không thể đáp ứng các điều kiện này, thao tác cần được trì hoãn trừ khi có quy trình break-glass phù hợp.

## Runbook độc lập với Portal

### Nội dung runbook cần có

Một runbook hữu ích nên có:

- Tên dịch vụ/thành phần và owner.
- Phạm vi ảnh hưởng và dependency.
- Triệu chứng, dashboard và alert liên quan.
- Cách xác định lỗi nằm ở frontend, API, identity, policy, workflow hay runtime.
- Điều kiện kích hoạt incident và escalation.
- Các thao tác an toàn trong từng failure mode.
- Kênh thay thế và quyền cần thiết.
- Cách xử lý request đang chạy hoặc pending.
- Cách khôi phục và xác minh.
- Rollback hoặc bước phục hồi nếu thao tác thất bại.
- Liên kết tới audit, status communication và incident record.

Runbook cần có version, owner, ngày review gần nhất và dependency reference. Một runbook không được review trong thời gian dài có thể chứa endpoint, command hoặc quyền đã thay đổi.

### Lưu bản sao có thể truy cập khi Portal lỗi

Runbook và thông tin incident không nên chỉ nằm trong Portal. Có thể duy trì:

- Tài liệu tĩnh trong hệ thống documentation độc lập.
- Bản sao read-only có kiểm soát trên kho nội bộ khác.
- Tài liệu offline hoặc bản export cho đội trực.
- Số điện thoại/kênh liên lạc escalation được quản lý riêng.
- Status page hoặc incident communication channel độc lập.

Bản sao cần được cập nhật đồng bộ và có timestamp. Không lưu secret hoặc dữ liệu nhạy cảm trong bản offline chỉ để tiện truy cập.

### Danh mục dependency và contact

Đội Platform cần biết ai sở hữu:

- Portal frontend và CDN.
- API gateway và service API.
- Identity provider và federation.
- Catalog database và search index.
- Policy engine và entitlement store.
- Workflow engine, queue và operation database.
- Cloud account, Kubernetes cluster và network.
- DNS, certificate và secret manager.
- Artifact registry và source control integration.
- Observability backend và audit storage.

Contact phải có primary owner và backup owner. Nếu owner chính cũng bị ảnh hưởng bởi sự cố, cần có escalation path khác.

## Quy trình phản ứng khi Portal không truy cập được

### Phát hiện và mở incident

Incident có thể được phát hiện từ synthetic check, alert availability, báo cáo developer hoặc lỗi tăng đột biến. Người tiếp nhận cần ghi nhận:

- Thời điểm bắt đầu và nguồn phát hiện.
- URL/API hoặc tính năng bị lỗi.
- Người dùng, tenant, region và environment bị ảnh hưởng.
- Request ID hoặc correlation ID nếu có.
- Triệu chứng và thông báo lỗi.
- Thay đổi gần đây như deploy, config, certificate hoặc identity policy.
- Ảnh hưởng tới workload production và các workflow đang chạy.

Không yêu cầu người dùng gửi token, password hoặc payload chứa dữ liệu nhạy cảm trong ticket incident.

### Triage theo thứ tự

Một trình tự triage tham khảo:

1. Kiểm tra synthetic availability từ mạng và vị trí độc lập.
2. Xác định frontend, DNS, CDN và certificate có hoạt động không.
3. Kiểm tra API health, gateway error và dependency latency.
4. Xác minh identity provider và token issuance.
5. Kiểm tra catalog, policy engine và operation store.
6. Kiểm tra queue lag, worker heartbeat và workflow state.
7. Xác minh runtime và application SLO.
8. Đánh giá khả năng dùng read-only hoặc fallback path.

Triage nên dùng dashboard và telemetry độc lập. Tránh restart đồng loạt mọi thành phần trước khi xác định failure domain; hành động đó có thể làm tăng downtime hoặc mất bằng chứng.

### Phân vai trong incident

Với sự cố diện rộng, nên chỉ định:

- Incident Commander: điều phối ưu tiên, quyết định và escalation.
- Technical Lead: dẫn dắt chẩn đoán và khôi phục kỹ thuật.
- Communications Lead: cập nhật trạng thái cho developer và stakeholder.
- Service/Dependency Owners: xử lý thành phần thuộc phạm vi của mình.
- Scribe: ghi timeline, quyết định và bằng chứng.

Ở sự cố nhỏ, một người có thể đảm nhiệm nhiều vai trò. Nhưng trách nhiệm điều phối, kỹ thuật và truyền thông cần được xác định rõ để tránh nhiều người cùng thay đổi hệ thống mà không có người kiểm soát.

### Thông báo cho developer

Thông báo nên nói rõ:

- Portal đang gặp sự cố hay một số chức năng bị suy giảm.
- Workload production có bị ảnh hưởng hay không, nếu đã xác minh.
- Các thao tác nào đang tạm dừng.
- Kênh thay thế được phê duyệt.
- Những hành động người dùng không nên retry.
- Thời điểm cập nhật tiếp theo.
- Kênh báo cáo trường hợp khẩn cấp.

Nếu chưa biết nguyên nhân, hãy nói rõ đang điều tra. Không suy đoán rằng dữ liệu an toàn hoặc request đã thất bại khi chưa có bằng chứng.

### Chỉ định một kênh trạng thái độc lập

Status page hoặc kênh incident communication cần hoạt động độc lập với Portal và các dependency chính nếu có thể. Kênh này giúp developer biết sự cố có được xác nhận, mức độ ảnh hưởng và khi nào có hướng dẫn mới.

Không nên yêu cầu developer liên tục thử lại cùng một request để kiểm tra Portal. Hãy hướng dẫn họ kiểm tra operation ID hoặc chờ xác nhận từ đội Platform.

## Xử lý request đang chạy và request mới

### Phân loại request theo trạng thái

Khi Portal hoặc API bị gián đoạn, request có thể ở nhiều trạng thái:

- Chưa gửi tới backend.
- Đã gửi nhưng chưa có acknowledgement.
- Đã lưu bền vững nhưng chưa được worker xử lý.
- Đang xử lý.
- Side effect đã xảy ra nhưng chưa cập nhật operation store.
- Đã hoàn tất nhưng Portal chưa nhận được kết quả.
- Thất bại và có bằng chứng.

Không nên coi mọi request không có phản hồi là thất bại. Timeout ở client có thể xảy ra sau khi backend đã nhận và thực hiện tác động.

### Không retry mù thao tác có side effect

Trước khi gửi lại request tạo resource, cấp quyền, deploy hoặc xóa dữ liệu, cần tra operation ID hoặc idempotency key. Nếu không có operation ID, hãy đối chiếu business key và trạng thái resource ở hệ thống đích.

Các thao tác cần idempotency gồm:

- Tạo workspace hoặc namespace.
- Tạo database, bucket hoặc queue.
- Cấp entitlement hoặc role binding.
- Tạo deployment hoặc rollback.
- Tạo certificate hoặc secret reference.
- Xóa resource hoặc thu hồi quyền.

Retry phải giữ cùng operation identity nếu đó là cùng một yêu cầu logic. Nếu người dùng thực sự muốn một thao tác mới, cần tạo request mới có lý do và scope riêng.

### Queue request mới hay từ chối?

Có thể queue request khi:

- Request đã được xác thực và lưu bền vững.
- Policy có thể đánh giá an toàn tại thời điểm tiếp nhận hoặc sẽ được đánh giá lại trước thực thi.
- Người dùng nhận được operation ID.
- Queue có giới hạn, TTL và cơ chế backpressure.
- Người dùng hiểu request đang pending, chưa phải đã thực hiện.

Nên từ chối hoặc tạm dừng request khi:

- Không thể xác thực actor.
- Không xác định được tenant/resource scope.
- Policy engine không khả dụng và thao tác nhạy cảm cần đánh giá.
- Không thể lưu request bền vững.
- Queue vượt giới hạn hoặc có nguy cơ chạy stale operation.

Nếu request được xếp hàng trong lúc Portal lỗi, cần revalidate policy, ownership, quota và resource state ngay trước khi thực thi. Quyền hoặc điều kiện lúc request được tạo có thể đã thay đổi.

### Tạm dừng workflow và xử lý lease

Worker có thể mất kết nối với operation store trong lúc đang xử lý. Cần có lease hoặc heartbeat để xác định worker nào đang sở hữu operation. Lease hết hạn không chứng minh side effect chưa xảy ra; worker mới cần query hệ thống đích trước khi tiếp tục.

Nếu workflow cần pause:

- Lưu checkpoint đã commit.
- Ghi step đang thực hiện và trạng thái dependency.
- Không xóa lease trước khi xử lý trạng thái không chắc chắn.
- Cho phép resume bằng operation ID.
- Ghi lại retry attempt và actor.

Không nên tự động hủy mọi workflow chỉ vì Portal frontend không truy cập được. Worker và backend có thể vẫn hoạt động bình thường.

## Khôi phục Portal và đối soát trạng thái

### Khôi phục theo failure domain

Khi nguyên nhân được xác định, khôi phục từng thành phần theo dependency order. Ví dụ:

- Sửa DNS, certificate hoặc CDN nếu lỗi nằm ở edge.
- Khôi phục identity integration nếu đăng nhập bị lỗi.
- Khôi phục API gateway và health check trước khi mở write traffic.
- Kiểm tra catalog và policy engine trước khi bật provisioning.
- Khôi phục workflow workers theo từng nhóm và quan sát queue lag.
- Mở lại Portal sau khi API và dependency đạt điều kiện.

Không nên mở toàn bộ chức năng write ngay khi trang chủ tải được. Cần xác minh từng capability và giới hạn traffic nếu hệ thống còn đang phục hồi.

### Đối soát operation và resource

Sau sự cố, cần so sánh:

- Request đã được nhận trong API/inbox.
- Operation record và trạng thái workflow.
- Event trong queue và dead-letter queue.
- Resource thực tế ở cloud/Kubernetes.
- Entitlement, role binding và secret reference.
- Catalog metadata và ownership.
- Deployment state và artifact reference.
- Audit event từ hệ thống đích.

Mục tiêu là tìm:

- Request đã hoàn tất nhưng Portal chưa cập nhật.
- Request đã được nhận nhưng chưa chạy.
- Side effect đã xảy ra nhưng operation còn RUNNING/UNKNOWN.
- Operation bị chạy lặp hoặc resource trùng.
- Quyền đã được cấp nhưng workflow không ghi nhận.
- Resource đã bị xóa nhưng catalog còn hiển thị.

Reconciliation cần ưu tiên thao tác nhạy cảm và resource production. Không nên tự động xóa resource trùng hoặc sửa owner nếu chưa xác minh nguồn gốc và tác động.

### Xử lý backlog an toàn

Khi mở lại queue:

1. Phân loại event/request theo age, tenant, action và trạng thái.
2. Loại hoặc quarantine request đã hết hạn theo policy.
3. Revalidate authorization và approval.
4. Kiểm tra idempotency key và resource hiện tại.
5. Giới hạn tốc độ xử lý để tránh quá tải dependency.
6. Theo dõi retry, dead-letter và reconciliation mismatch.
7. Thông báo operation nào đã hoàn tất, thất bại hoặc cần người dùng gửi lại.

Không replay toàn bộ queue cùng lúc nếu có thể gây burst tới cloud API, database hoặc runtime. Dùng rate limit và ưu tiên theo mức ảnh hưởng.

### Xác minh khôi phục

Trước khi tuyên bố Portal đã phục hồi, cần kiểm tra:

- Synthetic login và page load.
- Read/write API cho từng capability quan trọng.
- Policy allow/deny theo test identity và resource scope.
- Tạo operation test trong môi trường an toàn.
- Worker nhận và hoàn tất operation.
- Catalog cập nhật đúng.
- Audit event được ghi và truy vấn được.
- Queue lag, error rate và latency trở lại ngưỡng.
- Không còn reconciliation mismatch nghiêm trọng.

Sau khi mở lại, tiếp tục theo dõi một cửa sổ ổn định. Một lần kiểm tra thành công không bảo đảm mọi tenant hoặc region đã phục hồi.

## Thiết kế độ sẵn sàng và khôi phục thảm họa

### Xác định RTO và RPO theo thành phần

RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục khả năng sử dụng. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận được tính theo thời gian. Không nên đặt một con số chung cho mọi thành phần vì mức quan trọng và khả năng phục hồi khác nhau.

Ví dụ khung phân loại:

| Thành phần | RTO cần xem xét | RPO cần xem xét |
|---|---|---|
| Portal frontend | Khôi phục nhanh để developer tiếp tục self-service | Thường có thể deploy lại từ artifact/config đã quản lý |
| Service catalog | Cần phục hồi ownership, dependency và metadata | Thấp vì mất thay đổi metadata có thể ảnh hưởng quyền và vận hành |
| Identity/entitlement | Phải khôi phục xác thực và quyền chính xác | Rất thấp; không được làm sống lại quyền đã thu hồi |
| Policy bundle | Cần khôi phục policy version đã phê duyệt | Phải bảo toàn version và lịch sử thay đổi |
| Workflow/operation store | Cần khôi phục tiến độ để tránh mất hoặc lặp tác động | Thấp; cần bảo toàn operation ID và checkpoint |
| Audit store | Phải giữ bằng chứng theo retention | Rất thấp; mất audit có thể ảnh hưởng điều tra |
| Template/artifact registry | Khôi phục khả năng tạo và triển khai theo phiên bản đã duyệt | Phải bảo toàn artifact digest và template version |

Các giá trị mục tiêu thực tế cần được tổ chức xác định dựa trên SLO, mức criticality, chi phí và nghĩa vụ dữ liệu. Bảng trên chỉ chỉ ra mức ưu tiên tương đối.

### Backup và restore

Backup cần bao phủ dữ liệu và cấu hình quan trọng:

- Catalog database và tenant registry.
- Workflow/operation database và checkpoint.
- Policy bundle và version.
- Template registry, configuration và metadata.
- Audit event và retention metadata.
- Encryption key metadata và secret manager recovery procedure.
- Portal/API configuration và deployment artifact.

Không phải secret nào cũng nên export thành file backup thông thường. Cần dùng cơ chế backup của secret manager, bảo vệ encryption key và kiểm soát quyền restore.

Backup chỉ đáng tin khi đã kiểm thử restore. Cần kiểm tra consistency giữa catalog, operation store và audit, đồng thời xác minh quyền, owner và policy sau restore.

### High availability và failure isolation

Có thể giảm rủi ro bằng:

- Chạy nhiều instance Portal/API qua nhiều failure domain.
- Tách frontend khỏi workflow worker và runtime.
- Dùng queue bền vững và database có backup/replication.
- Tránh để Portal là dependency runtime của ứng dụng production.
- Cung cấp health check và monitoring độc lập.
- Dùng circuit breaker, timeout và backpressure cho dependency chậm.
- Giới hạn blast radius theo tenant hoặc capability.
- Có status communication channel độc lập.

High availability không thay thế disaster recovery. Nhiều replica vẫn có thể cùng lỗi nếu dùng chung identity provider, database, region hoặc cấu hình sai. Cần kiểm tra failure domain thực tế và kịch bản mất toàn bộ region.

### Khôi phục quyền và policy một cách thận trọng

Sau restore, không được mặc định mọi entitlement cũ vẫn hợp lệ. Cần đối chiếu grant/revoke event, expiry và policy version. Nếu audit cho biết một quyền đã bị thu hồi sau thời điểm backup, restore database cũ có thể vô tình làm quyền đó sống lại.

Một số dữ liệu cần replay từ audit/event log hoặc đối chiếu với identity provider và entitlement source of truth. Quy trình DR phải bao gồm kiểm tra quyền đã thu hồi, credential đã rotate và session đã hết hạn.

## Kiểm thử quy trình trước khi sự cố xảy ra

### Tabletop exercise

Tabletop là buổi diễn tập theo tình huống để kiểm tra vai trò, quyết định và kênh liên lạc mà không gây thay đổi thật trên hệ thống.

Các kịch bản nên thử:

- Portal frontend lỗi nhưng API vẫn hoạt động.
- Identity provider mất kết nối.
- API gateway trả 5xx trên toàn bộ region.
- Catalog read được nhưng write không được.
- Workflow queue bị backlog.
- Portal phục hồi nhưng operation state không đồng bộ.
- Break-glass được kích hoạt trong incident production.
- Kênh status page chính cũng bị ảnh hưởng.

Người tham gia cần thực hành mở incident, xác định severity, tìm runbook, thông báo developer, quyết định fallback và xác định điều kiện phục hồi.

### Game day có giới hạn

Game day có thể mô phỏng lỗi trong môi trường staging hoặc một failure domain được kiểm soát. Không nên gây outage production ngoài kế hoạch và phê duyệt.

Ví dụ:

- Tắt một instance Portal để kiểm tra failover.
- Chặn kết nối staging tới catalog để kiểm tra degraded mode.
- Làm chậm queue consumer trong môi trường thử nghiệm.
- Mô phỏng identity token expiry.
- Khôi phục operation store từ backup thử nghiệm.
- Replay event có idempotency key để kiểm tra không tạo resource trùng.

Mỗi thử nghiệm cần có blast radius, người điều phối, điều kiện dừng, tiêu chí thành công và kế hoạch rollback.

### Đo hiệu quả diễn tập

Các chỉ số có thể gồm:

- Time to detect: thời gian phát hiện sự cố.
- Time to classify: thời gian xác định failure domain.
- Time to communicate: thời gian phát thông báo đầu tiên.
- Time to restore: thời gian khôi phục capability.
- Fallback success rate: tỷ lệ thao tác thay thế hoàn tất an toàn.
- Pending operation reconciliation time.
- Number of duplicate or orphaned resources after recovery.
- Break-glass review completion.
- Runbook accuracy và số bước không còn phù hợp.

Diễn tập cần tạo action item có owner và deadline. Một cuộc diễn tập thành công không chỉ là Portal hoạt động lại; nó còn cần chỉ ra các điểm yếu đã được khắc phục.

## Ví dụ xuyên suốt: Portal không truy cập được trong lúc cần hotfix production

Một đợt phát hành mới gây lỗi cho orders-api. Đội on-call cần rollback, nhưng Developer Portal trả lỗi 502 và không tải được trang.

**1. Phát hiện:** Synthetic check xác nhận Portal lỗi trên nhiều mạng. Monitoring cho thấy API gateway vẫn khỏe, identity provider hoạt động và Kubernetes cluster production không có dấu hiệu suy giảm. Incident được phân loại là SEV-2 vì self-service bị gián đoạn nhưng runtime vẫn phục vụ.

**2. Điều phối:** Incident Commander được chỉ định. Communications Lead thông báo Portal đang lỗi, workload production chưa có dấu hiệu bị ảnh hưởng và hướng dẫn developer không gửi lại request chưa xác định trạng thái.

**3. Xác định fallback:** CLI được kiểm tra và xác nhận gọi API operations còn hoạt động. On-call dùng danh tính cá nhân, MFA và request rollback gắn incident ID. Policy engine xác minh membership và scope production; approver độc lập chấp thuận.

**4. Thực thi:** PEP ghi operation ID. Worker triển khai artifact digest đã được phê duyệt. Kubernetes rollout và health check xác nhận phiên bản trước đã phục hồi. Audit log từ Platform và cluster được liên kết bằng request/session reference.

**5. Khôi phục Portal:** Đội Portal xác định lỗi frontend deployment và rollback image Portal. Sau khi synthetic login, read API và write test trong staging đạt, Portal được mở lại có kiểm soát.

**6. Đối soát:** Đội Platform rà soát request đã timeout trong thời gian sự cố, kiểm tra operation store và runtime resource. Các request đã hoàn tất được đánh dấu đúng; request chưa được nhận yêu cầu người dùng gửi lại; request không chắc chắn được reconcile trước khi retry.

**7. Kết thúc:** Incident được đóng sau cửa sổ theo dõi ổn định. Break-glass không được dùng vì CLI và policy engine vẫn hoạt động. Post-incident review ghi nhận nguyên nhân, thời gian khôi phục, tác động và action item.

Sơ đồ phản ứng:

~~~mermaid
flowchart TD
    A[Portal unavailable alert] --> B[Open incident and classify scope]
    B --> C{Runtime production affected?}
    C -->|Yes| D[Prioritize service recovery]
    C -->|No| E[Check API, identity, policy and workflow]
    E --> F{Approved fallback available?}
    F -->|No| G[Pause sensitive operations and communicate]
    F -->|Yes| H[Use scoped CLI/API or runbook]
    H --> I[Record operation and audit evidence]
    I --> J[Verify target state]
    D --> J
    G --> K[Restore failed dependency]
    K --> J
    J --> L[Restore Portal capability]
    L --> M[Reconcile pending requests and resources]
    M --> N[Validate and close incident]
~~~

Ví dụ cho thấy Portal outage không tự động đồng nghĩa với production outage. Kết quả phụ thuộc failure domain, đường thay thế, policy enforcement và khả năng kiểm chứng trạng thái sau thao tác.

## Những sai lầm thường gặp

- **Coi Portal là toàn bộ IDP**: không biết runtime và control plane còn hoạt động hay không. Hãy phân lớp experience, API, workflow và runtime.
- **Chỉ có một dashboard nằm trong Portal**: mất khả năng quan sát khi Portal lỗi. Hãy duy trì monitoring độc lập.
- **Dùng CLI gọi cùng API đang lỗi mà không xác minh dependency**: fallback không thực sự độc lập. Hãy kiểm tra failure domain.
- **Cho phép gọi cloud API bằng admin credential dùng chung**: mất accountability và tăng blast radius. Hãy dùng identity cá nhân hoặc workload identity scope hẹp.
- **Bỏ qua policy khi Portal không truy cập được**: tạo đường bypass cho thao tác nhạy cảm. Hãy giữ enforcement ở backend và hệ thống đích.
- **Retry mọi request timeout**: có thể tạo resource hoặc deployment trùng. Hãy kiểm tra operation ID, idempotency key và actual state.
- **Đánh dấu request hoàn tất khi mới nhận HTTP 202**: thao tác có thể chưa thành công. Hãy xác minh resource và health condition.
- **Queue mọi request bất kể dependency**: request stale có thể chạy sau khi quyền hoặc quota thay đổi. Hãy revalidate trước khi thực thi.
- **Restart toàn bộ control plane ngay khi thấy lỗi Portal**: làm tăng blast radius và mất bằng chứng. Hãy xác định failure domain trước.
- **Khôi phục Portal nhưng không đối soát operation**: trạng thái giao diện có thể khác runtime. Hãy reconcile queue, operation store và resource.
- **Restore entitlement từ backup mà không replay revoke event**: quyền đã thu hồi có thể sống lại. Hãy đối chiếu identity và audit.
- **Chỉ lưu runbook trong Portal**: operator không truy cập được hướng dẫn khi outage. Hãy có bản sao độc lập và được review.
- **Không có status channel độc lập**: developer không biết trạng thái và tiếp tục retry. Hãy chuẩn bị kênh truyền thông ngoài Portal.
- **Diễn tập chỉ kiểm tra page load**: bỏ sót policy, workflow, audit và reconciliation. Hãy kiểm thử cả fallback và recovery.

## Checklist chuẩn bị vận hành khi Portal không truy cập được

- [ ] Sơ đồ thành phần phân biệt Portal, API/control plane, metadata, workflow, provisioning và runtime.
- [ ] Health check và alert độc lập cho từng failure domain.
- [ ] Có severity criteria, incident roles và escalation path.
- [ ] Xác định workload production có tiếp tục chạy khi Portal lỗi hay không.
- [ ] Có status page hoặc kênh thông báo độc lập.
- [ ] Runbook có version, owner, ngày review và bản sao ngoài Portal.
- [ ] Dependency map và contact của owner/backup owner được cập nhật.
- [ ] CLI/API fallback đã được kiểm tra dependency, authentication và authorization.
- [ ] Direct operations có điều kiện, scope, audit và verification rõ.
- [ ] Break-glass có TTL, alert, least privilege và post-incident review.
- [ ] Read-only snapshot hiển thị timestamp và giới hạn sử dụng.
- [ ] Request có operation ID, idempotency key và trạng thái bền vững.
- [ ] Timeout được phân biệt với failure; không retry mù side effect.
- [ ] Queue có backpressure, TTL, retry và dead-letter handling.
- [ ] Workflow có lease/checkpoint và cơ chế resume an toàn.
- [ ] Recovery có bước đối soát operation, resource, entitlement và audit.
- [ ] Backlog được xử lý theo batch, rate limit và revalidation.
- [ ] RTO/RPO được xác định cho Portal, catalog, identity, policy, workflow và audit.
- [ ] Backup/restore được kiểm thử và bảo vệ khỏi việc hồi sinh quyền đã thu hồi.
- [ ] Game day/tabletop có blast radius, tiêu chí thành công và action item.
- [ ] Post-incident review ghi nguyên nhân, tác động, timeline và cải tiến.

Chuẩn bị quy trình vận hành khi Portal không truy cập được giúp IDP duy trì khả năng phục vụ và kiểm soát trong lúc giao diện self-service bị gián đoạn. Khi failure domain được phân biệt, fallback có policy và audit, request có idempotency, runbook độc lập và recovery có reconciliation, đội Platform có thể khôi phục đúng khả năng cần thiết mà vẫn bảo vệ workload, dữ liệu và quyền truy cập.
