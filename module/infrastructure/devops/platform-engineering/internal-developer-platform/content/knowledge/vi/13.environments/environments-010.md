# Thu hồi môi trường mà không xóa nhầm tài nguyên hoặc dữ liệu dùng chung

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một phần quan trọng của vòng đời môi trường là thu hồi (decommission hoặc teardown) khi môi trường không còn cần thiết. Việc thu hồi có thể giải phóng namespace, compute, storage, network, secret, database hoặc tài nguyên cloud, đồng thời cập nhật service catalog và quyền truy cập.

Thu hồi môi trường cần được thực hiện có kiểm soát vì một môi trường thường chứa nhiều loại tài nguyên với phạm vi sở hữu khác nhau. Có tài nguyên chỉ phục vụ một môi trường; có tài nguyên được chia sẻ giữa nhiều môi trường hoặc nhiều dịch vụ; có dữ liệu cần lưu giữ theo yêu cầu nghiệp vụ và tuân thủ. Nếu workflow chỉ xóa theo tên môi trường hoặc theo một danh sách tài nguyên đơn giản, nó có thể xóa nhầm database dùng chung, bucket chứa dữ liệu quan trọng, network policy của nhóm khác hoặc secret đang được workload khác sử dụng.

IDP cần xác định chính xác phạm vi thu hồi, kiểm tra quan hệ phụ thuộc và quyền sở hữu, bảo vệ dữ liệu, yêu cầu phê duyệt khi cần, rồi thực hiện cleanup theo thứ tự an toàn. Quy trình phải có khả năng xem trước, ghi audit, xử lý lỗi một phần và xác minh tài nguyên sau khi thu hồi.

## 1. Vì sao thu hồi môi trường có rủi ro?

Môi trường phát triển thường được tạo tự động từ template và có thể gồm nhiều thành phần: namespace, deployment, service, ingress, database, queue, bucket, volume, secret, service account, DNS record, firewall rule và cấu hình CI/CD. Những thành phần này không nhất thiết có cùng vòng đời.

Ví dụ, môi trường staging của `orders-api` có thể có namespace riêng, deployment riêng và database schema riêng, nhưng dùng chung cluster, network, registry, database server, secret store hoặc DNS zone. Xóa toàn bộ những gì có tên chứa `orders` có thể ảnh hưởng tới production hoặc một dịch vụ khác.

Các rủi ro thường gặp:

- Xóa tài nguyên dùng chung vì tên hoặc tag không thể hiện rõ owner.
- Xóa nhầm dữ liệu cần giữ lại để kiểm thử, đối soát hoặc kiểm toán.
- Xóa volume hoặc database trước khi xác nhận backup và retention.
- Thu hồi secret hoặc service account còn được workload khác sử dụng.
- Xóa network, DNS hoặc IAM rule đang phục vụ nhiều môi trường.
- Chạy cleanup khi workflow tạo môi trường vẫn đang hoạt động.
- Thực hiện một phần rồi thất bại, để lại tài nguyên mồ côi hoặc trạng thái catalog sai.
- Một thao tác retry xóa nhầm tài nguyên mới được tạo lại với cùng tên.
- Một người dùng có quyền xóa môi trường nhưng không có thẩm quyền xóa tài nguyên dùng chung.

Vì vậy, thao tác thu hồi không nên được xem là lệnh xóa đơn giản. Nó là một workflow có kiểm tra trước, xác định phạm vi, xử lý dependency, xác nhận điều kiện an toàn và đối chiếu kết quả.

## 2. Xác định ranh giới môi trường và quyền sở hữu tài nguyên

Trước khi xóa bất cứ thứ gì, IDP cần biết môi trường được cấu thành từ những tài nguyên nào và tài nguyên nào thuộc quyền sở hữu của môi trường đó.

Mỗi môi trường nên có định danh ổn định, owner và metadata quản lý vòng đời. Không nên xác định phạm vi chỉ bằng tên hiển thị như `staging` hoặc `dev`, vì nhiều dịch vụ có thể dùng tên giống nhau.

Một định danh môi trường có thể gồm:

- Environment ID ổn định.
- Service ID hoặc system ID liên quan.
- Owner team và người chịu trách nhiệm.
- Loại môi trường: development, test, staging, production hoặc ephemeral.
- Account, project, region, cluster và namespace.
- Thời điểm tạo, thời hạn dự kiến và trạng thái vòng đời.
- Request ID hoặc operation ID đã tạo môi trường.
- Danh sách resource reference và quan hệ phụ thuộc.
- Chính sách lưu giữ dữ liệu và quy tắc thu hồi.

Ví dụ metadata minh họa:

~~~yaml
environment:
  id: env-orders-staging-42
  serviceId: orders-api
  owner: team-commerce
  type: staging
  lifecycle: active
  createdByRequest: req-4821
  scope:
    cloudAccount: engineering-nonprod
    region: region-a
    cluster: cluster-a
    namespace: commerce-staging
  teardown:
    eligible: true
    retentionClass: non-production
~~~

Schema thực tế cần quy định trường bắt buộc, nguồn có thẩm quyền và cách xác minh. Metadata không nên chứa credential, token hoặc secret.

### Ownership phải gắn với resource ID

Tên tài nguyên có thể được tái sử dụng. Ví dụ, namespace `commerce-staging` bị xóa rồi được tạo lại. Một workflow cũ nếu chỉ dựa trên tên có thể vô tình xóa namespace mới. Nên lưu resource UID, provider ID, ARN hoặc định danh bất biến tương ứng với hệ thống đích.

Mỗi resource reference cần thể hiện:

| Trường | Ý nghĩa |
|---|---|
| Resource ID | Định danh ổn định tại provider |
| Resource kind | Namespace, database, volume, DNS record, IAM role... |
| Scope | Account, project, region, cluster hoặc namespace |
| Owner | Service, environment hoặc nhóm sở hữu |
| Lifecycle | Active, shared, protected, pending deletion, deleted |
| Created by | Request/operation đã tạo resource |
| Deletion policy | Có thể xóa tự động, cần phê duyệt hay không được xóa |
| Last observed | Thời điểm gần nhất xác minh trạng thái |

Ownership nên được xác minh bằng metadata và nguồn dữ liệu của provider. Tag hoặc label là tín hiệu hữu ích nhưng không nên là bằng chứng duy nhất nếu chúng có thể bị chỉnh sửa hoặc thiếu đồng bộ.

## 3. Phân loại tài nguyên riêng, dùng chung và được bảo vệ

Mỗi tài nguyên trong môi trường cần được phân loại trước khi thu hồi. Một mô hình đơn giản có thể chia thành bốn nhóm:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Environment-owned | Deployment, namespace riêng, ephemeral cache | Có thể xóa sau khi kiểm tra owner và dependency |
| Shared | Cluster, VPC, registry, DNS zone, secret store | Giữ lại; chỉ xóa liên kết hoặc cấu hình riêng của môi trường |
| Data-bearing | Database, object storage, persistent volume, backup | Áp dụng retention, backup và phê duyệt riêng |
| Protected/critical | Production resource, audit store, key management, tài nguyên tuân thủ | Chặn teardown tự động hoặc yêu cầu quy trình đặc biệt |

Một tài nguyên dùng chung có thể có cấu hình hoặc đối tượng con riêng cho từng môi trường. Ví dụ, VPC được chia sẻ nhưng subnet có thể thuộc riêng một môi trường; database server được chia sẻ nhưng schema hoặc database riêng có thể được thu hồi. Cần phân loại ở đúng cấp tài nguyên.

Không nên suy luận rằng tài nguyên là riêng chỉ vì tên có chứa environment ID. Một bucket có thể được tạo từ template nhưng sau đó được nhiều service dùng chung. Ngược lại, một resource có tên chung có thể thực sự được dành riêng cho một môi trường. Phải dựa trên quan hệ, owner và cấu hình thực tế.

### Quy tắc mặc định an toàn

Khi ownership không rõ, dependency chưa xác minh hoặc metadata mâu thuẫn, workflow nên dừng ở bước đánh giá và yêu cầu owner xử lý. Không nên tự coi tài nguyên là disposable chỉ vì nó nằm trong môi trường non-production.

Đối với resource được đánh dấu protected, việc bỏ protection cần có quy trình riêng, người phê duyệt và audit. Cờ bảo vệ không nên bị bỏ qua chỉ vì người gửi có quyền xóa environment record.

## 4. Lập đồ thị phụ thuộc trước khi xóa

Tài nguyên có quan hệ phụ thuộc theo nhiều hướng. Một deployment có thể phụ thuộc service account, secret, config map, network policy và persistent volume. Database schema có thể được dùng bởi nhiều service. DNS record có thể trỏ tới load balancer chung.

Trước khi thu hồi, IDP nên tạo dependency graph thể hiện:

- Tài nguyên nào thuộc môi trường.
- Tài nguyên nào được môi trường sử dụng nhưng do hệ thống khác sở hữu.
- Tài nguyên nào đang được consumer khác tham chiếu.
- Tài nguyên nào phải được giữ lại.
- Tài nguyên nào cần xóa trước hoặc sau tài nguyên khác.
- Tài nguyên nào có dữ liệu cần backup hoặc retention.

Ví dụ:

~~~mermaid
flowchart TD
    ENV[Environment: orders-staging] --> NS[Namespace]
    NS --> DEP[Deployment]
    DEP --> SA[Service Account]
    DEP --> SEC[Secret Reference]
    DEP --> PVC[Persistent Volume Claim]
    PVC --> PV[Persistent Volume]
    DEP --> SVC[Service and Ingress]
    SVC --> DNS[DNS Record]
    DNS --> ZONE[Shared DNS Zone]
    DEP --> DB[Shared Database Server]
    DB --> SCHEMA[Environment-owned Schema]
~~~

Trong ví dụ, namespace, deployment, service account, secret reference, PVC và schema có thể thuộc môi trường tùy thiết kế. DNS zone và database server là tài nguyên dùng chung. Thu hồi môi trường có thể xóa DNS record riêng và schema sau khi kiểm tra, nhưng không xóa DNS zone hoặc database server.

### Kiểm tra cả consumer ngoài môi trường

Dependency graph phải bao gồm consumer bên ngoài phạm vi môi trường. Một resource có thể không được tham chiếu trong manifest của môi trường nhưng vẫn được dịch vụ khác dùng. Ví dụ, bucket được dùng chung qua một URL cấu hình hoặc database schema được truy cập bởi một batch job không nằm trong cùng namespace.

Có thể kết hợp nhiều nguồn:

- Metadata catalog và khai báo IaC.
- Resource tags/labels và provider relationship APIs.
- Kubernetes owner references và workload configuration.
- IAM policy, secret access logs và network flow.
- Service discovery, DNS và hệ thống observability.
- Danh sách consumer được khai báo bởi owner.

Không có một nguồn duy nhất bảo đảm phát hiện mọi dependency. Với dữ liệu quan trọng, nên yêu cầu owner xác nhận các consumer đã biết trước khi xóa.

## 5. Xác định điều kiện đủ để bắt đầu teardown

Một request thu hồi cần được kiểm tra trước khi chuyển sang trạng thái thực thi. Những điều kiện thường cần xác minh:

1. Người gửi có quyền yêu cầu thu hồi environment này không?
2. Owner hiện tại đã xác nhận hoặc quy trình phê duyệt đã hoàn tất chưa?
3. Environment ID và resource scope có khớp với catalog và provider không?
4. Có operation tạo, cập nhật hoặc triển khai nào đang chạy không?
5. Các resource có owner và deletion policy rõ ràng không?
6. Có consumer ngoài môi trường đang sử dụng resource không?
7. Dữ liệu cần backup, export hoặc giữ lại đã được xử lý chưa?
8. Có retention period, legal hold hoặc yêu cầu kiểm toán không?
9. Có resource được bảo vệ hoặc thuộc production không?
10. Có thể thực hiện cleanup theo thứ tự và xác minh kết quả không?

Nếu một điều kiện bắt buộc chưa đạt, workflow nên chuyển sang `Blocked` hoặc `Needs approval`, kèm lý do và người cần hành động. Không nên bắt đầu xóa một phần rồi mới phát hiện database đang được chia sẻ.

### Kiểm tra trạng thái môi trường

Một môi trường có thể đang được sử dụng hoặc có thay đổi chưa hoàn tất. Trước teardown cần kiểm tra:

- Deployment và job còn hoạt động.
- Traffic hoặc request đang đi tới endpoint.
- Scheduled task hoặc event subscription còn tồn tại.
- Pipeline hoặc release đang chạy.
- Backup hoặc data export đang thực hiện.
- Resource đang được cập nhật bởi controller hoặc IaC.
- Reservation hoặc lease còn hiệu lực.

Có thể yêu cầu owner xác nhận môi trường đã ngừng sử dụng và thông báo tới các consumer liên quan. Với môi trường ephemeral có TTL, việc thu hồi có thể tự động hơn nhưng vẫn cần kiểm tra protection và data policy.

## 6. Dùng quy trình hai pha: plan và execute

Một thiết kế hữu ích là tách teardown thành hai pha.

**Pha 1: Plan (lập kế hoạch).** Hệ thống thu thập inventory, kiểm tra ownership và dependency, xác định tài nguyên sẽ xóa/giữ lại, đánh giá dữ liệu và tạo một kế hoạch có thể review. Chưa thực hiện hành động phá hủy.

**Pha 2: Execute (thực thi).** Sau khi điều kiện và phê duyệt đạt, workflow khóa phạm vi phù hợp, xác minh lại trạng thái, rồi thực hiện cleanup theo thứ tự. Sau mỗi bước, hệ thống ghi kết quả và xác minh tài nguyên.

Một teardown plan có thể trình bày:

| Resource | Owner | Dependency/consumer | Hành động dự kiến | Điều kiện |
|---|---|---|---|---|
| Deployment orders-api | env-orders-staging-42 | Không có consumer khác | Delete | Xác nhận đã drain |
| Namespace commerce-staging | env-orders-staging-42 | Chứa resource riêng | Delete sau cleanup | Inventory hoàn tất |
| PVC orders-data | env-orders-staging-42 | Gắn với PV | Snapshot rồi delete theo retention | Backup verified |
| Database server | data-platform | Nhiều service | Keep | Shared resource |
| Schema orders_staging | env-orders-staging-42 | Chỉ môi trường staging | Export rồi drop | Owner approval |
| DNS zone | network-platform | Nhiều service | Keep | Shared resource |
| Record staging.orders | env-orders-staging-42 | Trỏ tới ingress riêng | Delete | Consumer check passed |

Kế hoạch cần có thời điểm tạo, người tạo, revision, nguồn inventory và thời hạn hiệu lực. Nếu trạng thái resource hoặc dependency thay đổi trước khi execute, plan cần được đánh giá lại.

### Approval phải gắn với plan cụ thể

Người phê duyệt nên thấy chính xác tài nguyên nào sẽ bị xóa, tài nguyên nào được giữ và dữ liệu nào sẽ bị tác động. Approval chung kiểu “xóa môi trường staging” không đủ nếu phạm vi có thể thay đổi sau đó.

Có thể tạo plan hash hoặc revision ID. Khi danh sách resource, hành động hoặc retention thay đổi, approval trước đó cần được xem xét lại. Điều này ngăn workflow thực hiện một kế hoạch khác với kế hoạch đã được duyệt.

## 7. Bảo vệ dữ liệu trước khi thu hồi

Dữ liệu là phần có rủi ro cao nhất trong teardown. Một môi trường non-production vẫn có thể chứa dữ liệu thử nghiệm có giá trị, dữ liệu được ẩn danh nhưng cần giữ, hoặc dữ liệu được dùng để tái hiện lỗi.

Trước khi xóa database, volume hoặc bucket cần xác định:

- Dữ liệu có phải giữ theo chính sách nghiệp vụ hoặc pháp lý không?
- Có legal hold hoặc yêu cầu điều tra sự cố không?
- Backup hiện tại có tồn tại và còn khả năng phục hồi không?
- Có cần export dữ liệu trước khi xóa không?
- Retention period bắt đầu từ thời điểm nào?
- Ai được phép truy cập bản backup và dữ liệu đã export?
- Dữ liệu cần được xóa vĩnh viễn hay chỉ chuyển sang trạng thái archived?

Backup thành công cần được xác minh. Việc chỉ tạo snapshot hoặc nhận response từ API chưa chứng minh dữ liệu có thể phục hồi. Với dữ liệu quan trọng, có thể cần kiểm tra snapshot status, encryption, retention lock và thử restore theo quy trình.

### Phân biệt xóa tài nguyên và xóa dữ liệu

Xóa một workload không nhất thiết cần xóa dữ liệu mà nó sử dụng. Có thể thu hồi compute và network trước, trong khi giữ database hoặc bucket ở trạng thái archived theo retention. Ngược lại, một tài nguyên lưu trữ có thể cần xóa dữ liệu trước khi xóa hạ tầng chứa nó.

Quy trình cần phân biệt các hành động:

- **Detach:** tách tài nguyên khỏi workload hoặc môi trường.
- **Archive:** chuyển sang trạng thái lưu trữ, hạn chế truy cập.
- **Snapshot/export:** tạo bản sao phục vụ phục hồi hoặc lưu giữ.
- **Delete resource:** xóa đối tượng hạ tầng.
- **Purge data:** xóa dữ liệu theo quy trình và quyền riêng.
- **Retain:** giữ lại tài nguyên hoặc dữ liệu trong thời hạn đã xác định.

Không nên dùng từ “delete environment” như thể nó tự động có nghĩa xóa vĩnh viễn mọi dữ liệu. Giao diện cần nêu rõ phạm vi tác động và lựa chọn retention phù hợp.

## 8. Xác minh backup và retention

Backup trước teardown nên có metadata để liên kết với environment và resource gốc:

- Resource ID và loại dữ liệu.
- Snapshot/export ID.
- Thời điểm tạo và trạng thái hoàn tất.
- Encryption key hoặc chính sách mã hóa được áp dụng.
- Retention class và ngày hết hạn.
- Vị trí lưu trữ và quyền truy cập.
- Kết quả kiểm tra tính toàn vẹn hoặc restore test.

Nếu backup thất bại hoặc chưa xác minh, workflow cần dừng ở bước bảo vệ dữ liệu. Có thể cho phép ngoại lệ khi chính sách quy định, nhưng ngoại lệ phải có người phê duyệt và lý do được ghi audit.

Khi retention hết hạn, việc purge dữ liệu có thể là workflow riêng, với quyền và kiểm tra khác với việc thu hồi môi trường. Tách hai hành động giúp tránh xóa dữ liệu quá sớm chỉ vì môi trường không còn chạy.

## 9. Thực hiện cleanup theo thứ tự dependency

Sau khi plan được duyệt, workflow cần xóa theo thứ tự phù hợp. Thường phải dừng traffic và workload trước, sau đó xử lý tài nguyên phụ thuộc, rồi mới xóa các thành phần gốc.

Một trình tự tham khảo:

1. Đánh dấu môi trường là `Decommissioning` để ngăn request mới và thay đổi ngoài kế hoạch.
2. Dừng lịch chạy, pipeline hoặc job tự động tạo lại tài nguyên.
3. Drain traffic hoặc gỡ endpoint khỏi service discovery.
4. Dừng workload, consumer và background job.
5. Thu hồi hoặc vô hiệu hóa credential riêng của môi trường sau khi xác minh không còn consumer.
6. Snapshot/export dữ liệu và xác nhận retention.
7. Xóa resource riêng theo dependency order.
8. Gỡ DNS record, ingress, route hoặc network binding riêng.
9. Giải phóng quota, reservation và địa chỉ được cấp riêng.
10. Đối chiếu provider để xác nhận resource đã được xóa hoặc giữ lại đúng kế hoạch.
11. Cập nhật catalog, audit và trạng thái môi trường thành `Retired` hoặc `Deleted`.

Trình tự chính xác phụ thuộc loại tài nguyên. Ví dụ, cần xóa workload trước PVC nếu storage protection yêu cầu; nhưng với database schema, có thể cần dừng consumer và xác nhận backup trước khi drop schema. Không nên áp một thứ tự cứng cho mọi provider.

### Tôn trọng controller và IaC

Nếu resource được quản lý bởi Terraform, Kubernetes operator hoặc GitOps controller, xóa trực tiếp qua console có thể khiến controller tạo lại hoặc làm trạng thái drift. Teardown nên được thực hiện qua nguồn có thẩm quyền: cập nhật khai báo, chạy destroy plan được review hoặc yêu cầu controller chuyển trạng thái.

Với Kubernetes, namespace deletion có thể kéo theo nhiều object trong namespace. Trước khi xóa namespace, cần inventory PVC, secret, workload, custom resource và finalizer. Không nên xóa finalizer một cách cưỡng bức chỉ để hoàn tất nhanh; finalizer có thể đang bảo vệ cleanup của tài nguyên ngoài cluster.

## 10. Bảo vệ tài nguyên dùng chung

Tài nguyên dùng chung cần có owner độc lập với environment. Ví dụ, cluster thuộc đội platform, VPC thuộc đội network, database server thuộc đội data platform và registry thuộc đội developer platform. Một môi trường chỉ có quyền sử dụng các tài nguyên đó.

Khi thu hồi môi trường, thao tác nên xóa binding hoặc consumer relationship của môi trường, không xóa resource dùng chung. Ví dụ:

- Gỡ namespace khỏi cluster nhưng giữ cluster.
- Xóa database schema riêng nhưng giữ database server.
- Xóa DNS record của môi trường nhưng giữ DNS zone.
- Thu hồi quyền truy cập riêng nhưng giữ secret store.
- Gỡ subscription của môi trường nhưng giữ message broker.
- Xóa ingress riêng nhưng giữ load balancer hoặc gateway dùng chung.
- Giải phóng quota được cấp cho môi trường nhưng giữ quota pool của nhóm.

Nếu một tài nguyên dùng chung không còn consumer, việc xóa nó vẫn cần quy trình quản lý riêng của owner. Không nên để teardown của một môi trường tự động quyết định vòng đời của tài nguyên dùng chung chỉ dựa trên kết quả truy vấn tức thời.

### Reference counting và consumer inventory

Có thể dùng reference count hoặc danh sách consumer để biết tài nguyên đang được sử dụng ở đâu. Tuy nhiên, reference count chỉ đáng tin khi mọi consumer đều được đăng ký và cập nhật đúng. Một consumer ngoài hệ thống có thể không xuất hiện trong catalog.

Do đó, với tài nguyên có tác động lớn, cần kết hợp inventory tự động với xác nhận của owner và kiểm tra provider. Nếu không thể chứng minh resource chỉ thuộc môi trường đang xóa, mặc định giữ lại và chuyển sang review.

## 11. Ngăn xung đột với workflow đang chạy

Teardown có thể chạy đồng thời với một operation khác đang cấp phát hoặc cập nhật môi trường. Nếu không có cơ chế khóa hoặc kiểm tra revision, một workflow có thể xóa tài nguyên vừa được workflow khác tạo.

Một số cơ chế cần có:

- **Lifecycle state:** chuyển environment sang `Decommissioning` để chặn request mới.
- **Optimistic concurrency:** kiểm tra environment revision trước mỗi hành động quan trọng.
- **Lease/lock:** chỉ một workflow được thực hiện thay đổi phá hủy trên cùng scope tại một thời điểm.
- **Operation cancellation:** hủy hoặc chờ các operation đang chạy trước khi cleanup.
- **Resource ownership check:** xác minh resource UID và owner ngay trước khi xóa.
- **Idempotency:** chạy lại bước cleanup không làm ảnh hưởng resource khác.
- **Tombstone:** ghi nhận resource đã bị thu hồi để tránh nhầm với resource mới cùng tên.

Lock cần có TTL và cơ chế phục hồi nếu worker bị lỗi. Không nên giữ lock vô thời hạn. Khi lock hết hạn, workflow tiếp theo phải đọc lại trạng thái và inventory trước khi tiếp tục.

### Xác minh ngay trước lệnh xóa

Plan có thể được tạo vài giờ trước khi execute. Trong thời gian đó, một resource có thể được gắn thêm consumer hoặc chuyển owner. Vì vậy, trước mỗi thao tác xóa cần kiểm tra lại:

- Resource ID có còn khớp plan không?
- Owner và lifecycle có còn đúng không?
- Resource có đang được sử dụng hoặc được bảo vệ không?
- Dependency/consumer graph có thay đổi không?
- Approval còn hiệu lực cho plan revision hiện tại không?
- Backup và retention condition còn đạt không?

Nếu bất kỳ điều kiện quan trọng nào thay đổi, workflow nên dừng hoặc tạo revision plan mới.

## 12. Thiết kế teardown an toàn và có thể chạy lại

Workflow cleanup thường có thể thất bại giữa chừng do API timeout, provider throttling hoặc dependency chưa được giải phóng. Cần thiết kế để có thể tiếp tục mà không lặp lại hành động phá hủy ngoài ý muốn.

Các nguyên tắc:

- Mỗi bước có operation ID và trạng thái riêng.
- Ghi nhận resource ID trước khi xóa.
- Trước khi xóa, xác minh ownership và scope.
- Dùng idempotency key hoặc kiểm tra trạng thái hiện tại.
- Nếu resource đã biến mất, phân biệt đã xóa thành công với không tìm thấy do sai scope.
- Retry có giới hạn và backoff cho lỗi tạm thời.
- Lỗi policy hoặc ownership không được retry vô hạn.
- Lưu kết quả cleanup từng resource.
- Hỗ trợ pause, resume và manual intervention.
- Không đánh dấu toàn bộ environment deleted khi còn resource bắt buộc chưa được xử lý.

Ví dụ, một lệnh delete trả về timeout. Workflow không biết provider đã nhận lệnh hay chưa. Khi retry, cần truy vấn resource theo ID ổn định. Nếu resource đã ở trạng thái deleting hoặc deleted, workflow cập nhật tiến trình; nếu vẫn active, mới cân nhắc gửi lại lệnh. Không được tạo lại tài nguyên chỉ để kiểm tra xem lệnh xóa trước đã thành công hay chưa.

### Kết quả một phần

Nếu workload đã xóa nhưng database schema chưa thể drop vì còn consumer, environment nên ở trạng thái `Decommissioning` hoặc `Partially retired`. Portal cần hiển thị resource nào đã xóa, resource nào được giữ và lý do.

Không nên chuyển environment thành `Deleted` chỉ vì bước cuối cùng của workflow đã kết thúc. Trạng thái cuối phải phản ánh postcondition: các resource thuộc phạm vi đã được xóa hoặc xử lý theo retention, tài nguyên dùng chung vẫn còn và catalog đã được cập nhật.

## 13. Quản lý TTL và thu hồi môi trường tạm thời

IDP có thể tạo môi trường preview, branch environment hoặc ephemeral test environment với thời hạn sống (TTL). TTL giúp giải phóng tài nguyên không còn được sử dụng, nhưng không thay thế quy trình kiểm tra ownership và dữ liệu.

Một môi trường có TTL nên có:

- Created at và expires at.
- Owner và nhóm liên hệ.
- Lý do hoặc request tạo môi trường.
- Quy tắc gia hạn và số lần gia hạn tối đa nếu có.
- Loại dữ liệu được phép lưu.
- Chính sách backup/retention.
- Danh sách tài nguyên và dependency.
- Trạng thái nhắc nhở và decommission.

Trước khi hết hạn, hệ thống có thể gửi thông báo cho owner và cho phép gia hạn theo policy. Nếu không có phản hồi, workflow tạo teardown plan và thực hiện sau khi kiểm tra các điều kiện bắt buộc. Với môi trường chứa dữ liệu hoặc resource protected, không nên tự động xóa chỉ vì TTL đã tới hạn.

Có thể phân biệt TTL của environment với TTL của từng resource. Một cache có thể hết hạn nhanh hơn environment; một backup có thể cần tồn tại lâu hơn environment. Mỗi đối tượng nên có chính sách vòng đời riêng.

## 14. Ví dụ: thu hồi môi trường staging của orders-api

Giả sử `orders-api` có môi trường staging gồm namespace Kubernetes, deployment, ingress, PVC và database schema riêng. Cluster, database server, DNS zone và registry được chia sẻ với nhiều dịch vụ.

Owner yêu cầu thu hồi môi trường. IDP thực hiện:

1. Xác minh requester thuộc nhóm có quyền và owner hiện tại là `team-commerce`.
2. Chuyển environment sang `Decommissioning`, chặn request mới và kiểm tra các operation đang chạy.
3. Thu thập inventory bằng environment ID, resource UID và provider scope.
4. Phát hiện cluster, database server, DNS zone và registry là tài nguyên dùng chung.
5. Kiểm tra database schema chỉ có consumer từ staging, yêu cầu owner xác nhận và tạo export theo retention policy.
6. Tạo teardown plan: dừng deployment, gỡ ingress và DNS record riêng, snapshot PVC, drop schema sau khi backup được xác minh, rồi xóa namespace.
7. Hiển thị plan để owner review; approval gắn với revision và danh sách resource.
8. Trước execute, workflow kiểm tra lại consumer, resource UID, policy và backup status.
9. Thực hiện cleanup theo dependency order và ghi kết quả từng bước.
10. Truy vấn provider để xác minh namespace, deployment, ingress và resource riêng đã được xử lý; cluster, database server, DNS zone và registry vẫn tồn tại.
11. Cập nhật catalog thành `Retired`, giữ audit và metadata backup theo retention.

Nếu phát hiện batch job khác vẫn dùng database schema, workflow dừng bước drop schema và chuyển sang manual review. Những resource riêng đã xóa được ghi nhận; tài nguyên dùng chung không bị tác động. Sau khi owner xử lý consumer còn lại, workflow có thể tiếp tục từ bước chưa hoàn tất.

## 15. Kiến trúc workflow thu hồi môi trường

Một kiến trúc có thể tách các thành phần:

- **Environment API:** nhận request thu hồi và kiểm tra quyền.
- **Inventory service:** thu thập resource reference, owner và dependency.
- **Policy engine:** đánh giá deletion policy, protection, retention và approval.
- **Plan generator:** tạo danh sách hành động, thứ tự và tác động.
- **Approval service:** ghi nhận phê duyệt theo plan revision.
- **Workflow engine:** điều phối pause/resume, timeout, retry và compensation.
- **Provider adapters:** thực hiện detach, archive, snapshot, delete và query.
- **Audit store:** lưu quyết định, thao tác và kết quả.
- **Catalog integration:** cập nhật lifecycle và resource references.
- **Notification service:** thông báo owner, requester và nhóm phụ thuộc.

~~~mermaid
flowchart TD
    A[Teardown request] --> B[Authorize and freeze environment]
    B --> C[Inventory resources and dependencies]
    C --> D[Classify ownership and data]
    D --> E[Generate teardown plan]
    E --> F{Policy and approval passed?}
    F -->|No| G[Blocked or needs review]
    F -->|Yes| H[Revalidate plan and resources]
    H --> I[Backup, detach and cleanup]
    I --> J[Verify each resource]
    J --> K{All postconditions met?}
    K -->|No| L[Pause, retry or manual intervention]
    L --> H
    K -->|Yes| M[Update catalog and audit]
    M --> N[Mark environment retired]
~~~

Inventory, policy và plan nên được lưu bền vững để workflow có thể tiếp tục sau khi worker khởi động lại. Provider adapters cần chuẩn hóa lỗi và trạng thái nhưng giữ lại resource ID cùng reason gốc để điều tra.

## 16. Audit và bằng chứng sau thu hồi

Một teardown cần để lại bằng chứng đủ để trả lời: ai yêu cầu, ai phê duyệt, tài nguyên nào bị tác động, vì sao tài nguyên đó được xem là có thể xóa và kết quả thực tế ra sao.

Audit record nên có:

- Environment ID, request ID, operation ID và plan revision.
- Người gửi, owner và approver.
- Inventory snapshot và thời điểm thu thập.
- Resource ID, kind, scope và ownership classification.
- Dependency/consumer đã kiểm tra.
- Policy version và quyết định.
- Backup/export ID và retention metadata.
- Hành động detach/archive/delete đã thực hiện.
- Thời điểm, provider response và observed state sau thao tác.
- Lỗi, retry, manual intervention và compensation.
- Resource được giữ lại cùng lý do.

Audit log cần được bảo vệ khỏi sửa đổi trái phép và có thời hạn lưu giữ phù hợp. Không ghi secret, nội dung dữ liệu nhạy cảm hoặc credential vào audit. Có thể lưu định danh và tham chiếu tới hệ thống backup hoặc ticket có kiểm soát quyền.

Sau teardown, nên có báo cáo kết quả cho owner: resource đã xóa, resource được giữ, backup đã tạo, hành động còn dang dở và thời điểm xác minh cuối. Báo cáo này giúp nhóm biết môi trường đã được thu hồi ở phạm vi nào.

## 17. Đo chất lượng quy trình thu hồi

Đội nền tảng cần đo không chỉ tốc độ xóa mà cả độ chính xác và mức độ an toàn của quy trình.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Efficiency | Thời gian từ request tới plan và hoàn tất | Quy trình có giải phóng tài nguyên kịp thời không? |
| Accuracy | Số lần phát hiện resource owner/dependency sai trước khi xóa | Inventory có đáng tin không? |
| Safety | Số sự cố xóa nhầm hoặc tác động consumer ngoài phạm vi | Quy trình có bảo vệ tài nguyên dùng chung không? |
| Data protection | Tỷ lệ resource data-bearing có backup/retention đạt yêu cầu | Dữ liệu có được bảo vệ trước teardown không? |
| Cleanup completeness | Tỷ lệ resource riêng đã xử lý và xác minh | Có còn tài nguyên mồ côi không? |
| Shared resource protection | Số lần teardown bị chặn do resource shared/protected | Kiểm soát có phát hiện đúng rủi ro không? |
| Reliability | Tỷ lệ cleanup thành công, retry và compensation | Workflow có phục hồi được lỗi một phần không? |
| Cost | Chi phí tài nguyên non-production còn tồn tại sau TTL | Thu hồi có giúp giảm lãng phí không? |
| Experience | Thời gian owner review, số lần cần hỗ trợ | Plan và thông báo có dễ hiểu không? |

Chỉ số “số resource đã xóa” không nên là mục tiêu độc lập. Một quy trình xóa nhiều tài nguyên nhưng xóa nhầm hoặc bỏ sót dữ liệu là thất bại. Nên theo dõi số resource được giữ lại có chủ đích và lý do để đánh giá chất lượng phân loại.

Với chỉ số cleanup completeness, mẫu số cần chỉ gồm resource được xác định thuộc phạm vi teardown. Resource shared hoặc protected không được tính là cleanup thất bại nếu kế hoạch yêu cầu giữ lại.

## 18. Những sai lầm cần tránh

- **Xóa theo tên hoặc prefix:** có thể tác động tài nguyên của môi trường khác.
- **Coi mọi resource trong namespace/account là riêng:** phạm vi hạ tầng có thể được chia sẻ.
- **Chỉ dựa vào tag:** tag có thể thiếu, sai hoặc bị chỉnh sửa.
- **Không kiểm tra consumer ngoài môi trường:** tài nguyên có thể vẫn được service khác sử dụng.
- **Xóa database hoặc volume trước khi xác minh backup:** có nguy cơ mất dữ liệu không phục hồi được.
- **Approval chung không gắn với teardown plan:** danh sách resource có thể thay đổi sau phê duyệt.
- **Không khóa môi trường trước cleanup:** workflow khác có thể tạo hoặc cập nhật resource trong lúc xóa.
- **Xóa trực tiếp tài nguyên do IaC/controller quản lý:** controller có thể tạo lại hoặc trạng thái drift.
- **Bỏ qua finalizer hoặc protection:** có thể để lại tài nguyên phụ thuộc hoặc làm hỏng cleanup.
- **Retry delete mà không kiểm tra resource ID và ownership:** có thể tác động đối tượng mới cùng tên.
- **Đánh dấu deleted khi còn resource chưa xử lý:** catalog không phản ánh trạng thái thực.
- **Dùng TTL thay cho policy:** môi trường hết hạn vẫn có thể chứa dữ liệu hoặc tài nguyên protected.
- **Không lưu audit và báo cáo:** khó điều tra và chứng minh phạm vi thu hồi.

## 19. Tiêu chí của một quy trình thu hồi môi trường an toàn

Một quy trình teardown đáng tin cậy thường đáp ứng các tiêu chí sau:

- Environment có định danh ổn định, owner và inventory tài nguyên.
- Mỗi resource có owner, scope, lifecycle và deletion policy rõ ràng.
- Tài nguyên riêng, dùng chung, chứa dữ liệu và protected được phân loại.
- Dependency graph bao gồm consumer ngoài môi trường.
- Plan được tạo trước, thể hiện rõ tài nguyên xóa/giữ và tác động dữ liệu.
- Approval gắn với plan revision và được revalidate trước execute.
- Backup, retention và legal hold được kiểm tra trước khi xóa dữ liệu.
- Cleanup theo dependency order, tôn trọng IaC và controller.
- Workflow có lock, idempotency, retry, pause/resume và xử lý kết quả một phần.
- Resource được xác minh bằng ID ổn định và provider state sau cleanup.
- Catalog và audit phản ánh chính xác tài nguyên đã xóa hoặc được giữ.
- TTL không bỏ qua ownership, protection và data policy.
- Dashboard đo accuracy, safety, completeness, reliability và chi phí còn tồn tại.

Khi thu hồi môi trường được quản lý theo ownership, dependency và chính sách dữ liệu, IDP có thể giải phóng tài nguyên không còn cần thiết mà vẫn bảo vệ hệ thống dùng chung. Người dùng biết rõ điều gì sẽ bị xóa và điều gì được giữ; đội nền tảng có kế hoạch có thể review, thực thi theo thứ tự và xác minh kết quả; tổ chức có bằng chứng để truy vết và kiểm soát rủi ro trong toàn bộ vòng đời môi trường.

