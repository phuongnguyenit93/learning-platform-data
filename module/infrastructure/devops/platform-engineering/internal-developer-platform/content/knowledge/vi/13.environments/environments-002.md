# Cấp môi trường theo yêu cầu với mức cô lập và quota phù hợp

Internal Developer Platform (IDP) giúp lập trình viên có môi trường phù hợp để phát triển, kiểm thử, xem trước thay đổi và vận hành dịch vụ. Một môi trường có thể bao gồm namespace, compute, network, database, storage, secret, DNS, quyền truy cập, cấu hình quan sát và những tài nguyên phụ trợ khác. Nếu mỗi lần tạo môi trường đều cần ticket và thao tác thủ công từ nhiều đội, thời gian chờ tăng lên, cấu hình giữa các môi trường dễ lệch nhau và tài nguyên thử nghiệm có thể bị bỏ quên.

Cấp môi trường theo yêu cầu (on-demand environment provisioning) cho phép developer yêu cầu một môi trường từ portal, CLI hoặc API theo profile đã được chuẩn hóa. IDP xác thực người yêu cầu, kiểm tra mục đích, mức cô lập, quota và capacity; sau đó điều phối việc tạo tài nguyên, áp dụng policy, kết nối service catalog và quản lý vòng đời. Người dùng nhận được môi trường sẵn sàng cùng thông tin truy cập và thời hạn sử dụng.

Thiết kế tốt cần cân bằng ba yếu tố. Môi trường phải đủ cô lập để giới hạn ảnh hưởng giữa các nhóm và giữa dữ liệu; quota phải đủ rõ để kiểm soát chi phí và capacity; quy trình cấp phát và thu hồi phải tự động, có thể quan sát và khôi phục khi gặp lỗi. Cùng một nền tảng có thể cung cấp môi trường dùng chung cho phát triển, môi trường preview ngắn hạn, staging có dữ liệu kiểm thử và môi trường production được kiểm soát chặt hơn.

## 1. Môi trường là gì trong IDP?

Môi trường là một phạm vi triển khai có cấu hình, tài nguyên, quyền và chính sách riêng để một dịch vụ hoặc một nhóm dịch vụ chạy cho một mục đích nhất định. Môi trường có thể là một namespace Kubernetes, một project cloud, một account riêng, một cluster, một tập tài nguyên dùng chung hoặc tổ hợp các thành phần đó.

Các loại môi trường thường gặp:

| Loại môi trường | Mục đích | Đặc điểm điển hình |
|---|---|---|
| Local | Phát triển trên máy cá nhân | Nhanh, chi phí thấp, thường dùng mock hoặc dịch vụ local |
| Shared development | Tích hợp và phát triển chung | Nhiều developer cùng dùng, cần quota và quy tắc tránh xung đột |
| Personal development | Không gian riêng cho developer hoặc nhóm nhỏ | Cô lập tốt hơn shared dev, vòng đời có thể kéo dài |
| Preview environment | Kiểm thử thay đổi theo pull request hoặc branch | Tạo tự động, thời hạn ngắn, tự thu hồi khi hoàn tất |
| Test/QA | Kiểm thử chức năng và tích hợp | Dữ liệu kiểm thử có kiểm soát, cấu hình tương đối ổn định |
| Staging | Diễn tập gần với production | Cần parity về kiến trúc, policy và quy trình triển khai |
| Production | Phục vụ người dùng thật | Quyền hạn, phê duyệt, độ tin cậy và kiểm soát thay đổi cao |

Không phải mọi loại môi trường đều cần cùng mức cô lập. Một preview environment có thể chia sẻ cluster nhưng cần namespace, network policy và identity riêng. Production có thể cần cloud account hoặc project riêng, subnet riêng và quyền apply được phê duyệt.

### 1.1. Môi trường khác với deployment

Deployment là một lần phát hành hoặc chạy phiên bản phần mềm vào một đích triển khai. Environment là phạm vi tồn tại lâu hơn, chứa cấu hình và tài nguyên mà nhiều deployment có thể sử dụng.

Ví dụ, một staging environment có thể nhận nhiều deployment của order-service trong ngày. Mỗi deployment thay đổi phiên bản ứng dụng, còn database staging, network policy, DNS và quyền của môi trường vẫn giữ nguyên. Một preview environment có thể được tạo cho pull request cụ thể, nhận một hoặc vài deployment rồi bị thu hồi.

Phân biệt hai khái niệm giúp IDP tránh tạo lại toàn bộ hạ tầng mỗi lần phát hành và giúp quản lý vòng đời môi trường độc lập với vòng đời phiên bản ứng dụng.

## 2. Mô hình yêu cầu cấp môi trường

Một yêu cầu tốt mô tả ý định và ràng buộc của developer, không buộc họ tự chọn từng tài nguyên hạ tầng. IDP dùng thông tin đó để ánh xạ sang profile, quota, policy và workflow phù hợp.

Các trường yêu cầu thường gồm:

- Service hoặc system cần môi trường.
- Người hoặc nhóm yêu cầu và owner chịu trách nhiệm.
- Mục đích: development, preview, test, QA, staging hoặc production.
- Branch, pull request hoặc phiên bản ứng dụng liên quan nếu có.
- Profile môi trường và mức cô lập mong muốn.
- Region, network zone hoặc yêu cầu vị trí dữ liệu.
- Dung lượng compute, storage, database và các capability cần thiết.
- Phân loại dữ liệu và nguồn dữ liệu khởi tạo.
- Thời hạn sử dụng hoặc ngày hết hạn dự kiến.
- Người dùng, workload hoặc nhóm cần quyền truy cập.

Không nên để người dùng tự do nhập mọi thông số provider. Portal có thể hiển thị profile dễ hiểu như preview-small, team-dev-standard hoặc staging-isolated; IDP quản lý cấu hình chi tiết, giới hạn và phiên bản của từng profile.

### 2.1. Ví dụ request

~~~yaml
apiVersion: platform.example/v1
kind: EnvironmentRequest
metadata:
  requestId: req-01J9ENV204
spec:
  serviceId: svc-order
  ownerTeamId: team-commerce
  purpose: preview
  source:
    repository: commerce/order-service
    pullRequest: 482
    revision: 8f31a7c
  profile: preview-standard
  isolation:
    level: namespace
    networkZone: preview
  data:
    classification: synthetic
    seedProfile: order-test-data-v3
  capacity:
    cpu: "2"
    memory: 4Gi
    storage: 20Gi
  lifecycle:
    ttl: 24h
    renewAllowed: false
~~~

Đây là ví dụ minh họa hợp đồng yêu cầu. Schema thực tế cần quy định đơn vị, giá trị hợp lệ, quyền được chọn profile, cách kiểm tra repository và cách xác định owner. Người dùng không được tự nâng isolation level hoặc quota vượt quyền chỉ bằng cách sửa payload.

## 3. Profile môi trường và mức cô lập

Environment profile là mẫu cấu hình được nền tảng quản lý. Profile đóng gói lựa chọn về tài nguyên, policy, network, identity, dữ liệu, quan sát và vòng đời. Developer chọn theo mục đích, còn IDP chịu trách nhiệm giữ profile đúng chuẩn và có version.

Ví dụ profile:

| Profile | Đối tượng | Cô lập | Quota tham khảo | Vòng đời |
|---|---|---|---|---|
| preview-small | Pull request nhỏ | Namespace, network policy riêng | CPU 2, RAM 4 GiB, storage 20 GiB | 24 giờ |
| preview-large | Pull request cần integration test | Namespace và resource quota riêng | CPU 8, RAM 16 GiB, storage 100 GiB | 48 giờ |
| team-dev | Nhóm phát triển | Namespace theo team, service account riêng | Theo quota team | Có thể gia hạn |
| test-isolated | Kiểm thử dữ liệu nhạy cảm giả lập | Project hoặc cluster boundary riêng | Theo test plan | Theo lịch kiểm thử |
| staging-isolated | Diễn tập trước production | Network zone và identity riêng | Theo service tier | Dài hạn, có owner |
| production | Dịch vụ thật | Account/project và network boundary theo policy | Theo capacity plan | Quản lý thay đổi chặt |

Các con số trên chỉ là ví dụ để minh họa cách profile biểu diễn giới hạn. IDP cần đặt quota theo khả năng provider, chi phí, nhu cầu workload và chính sách tổ chức.

### 3.1. Phiên bản profile

Profile có thể thay đổi theo thời gian khi nền tảng cập nhật base image, network policy, quota mặc định hoặc cách cấp secret. Mỗi environment nên ghi lại profile ID và profile version đã dùng để tạo nó.

Khi profile mới được phát hành, không nên tự động thay đổi mọi môi trường đang chạy nếu thay đổi có thể ảnh hưởng workload. Có thể:

- Dùng profile version cố định cho môi trường hiện hữu.
- Cho phép owner yêu cầu nâng cấp profile.
- Tự động cập nhật các thay đổi tương thích và đã được công bố.
- Lập migration riêng cho thay đổi cần downtime hoặc thay đổi quyền.

Profile version giúp tái tạo môi trường, điều tra drift và biết vì sao hai môi trường được tạo ở hai thời điểm có cấu hình khác nhau.

## 4. Thiết kế mức cô lập

Cô lập (isolation) là tập hợp cơ chế giới hạn khả năng một môi trường ảnh hưởng tới môi trường khác. Không có một lớp cô lập duy nhất giải quyết mọi rủi ro. IDP cần xem xét compute, network, identity, data, storage, control plane và quan sát.

### 4.1. Các mức cô lập tham khảo

| Mức | Cách triển khai | Phù hợp với | Giới hạn cần hiểu |
|---|---|---|---|
| Shared | Nhiều workload dùng chung tài nguyên và policy nền | Công cụ dev không nhạy cảm | Blast radius và tranh chấp tài nguyên cao |
| Namespace | Namespace/project logic riêng, quota và policy riêng | Preview, team development | Vẫn chia sẻ kernel, cluster control plane và node |
| Dedicated node pool | Workload chạy trên nhóm node riêng | Workload cần giới hạn noisy neighbor | Control plane hoặc network có thể vẫn dùng chung |
| Dedicated cluster | Cluster riêng cho nhóm hoặc workload | Test/staging có yêu cầu isolation cao | Tốn chi phí vận hành và capacity |
| Dedicated account/project | Boundary cloud account/project riêng, IAM và network riêng | Production hoặc tenant có yêu cầu cao | Cần quản lý landing zone, quota và kết nối xuyên account |

Mức cao hơn thường tăng chi phí và độ phức tạp. IDP nên cung cấp một số lựa chọn được hỗ trợ, nêu rõ thuộc tính bảo vệ của từng mức và không quảng bá namespace isolation như một ranh giới bảo mật tương đương account isolation.

### 4.2. Cô lập compute và storage

Các cơ chế có thể gồm:

- Namespace hoặc project riêng cho từng environment.
- Resource requests/limits và quota để một workload không chiếm toàn bộ node.
- Node selector, taint/toleration hoặc node pool riêng cho workload đặc thù.
- Storage class, volume encryption và access policy riêng.
- Network policy để giới hạn luồng giữa workload.
- Admission policy chặn privileged container hoặc cấu hình không phù hợp.

Namespace là ranh giới tổ chức và policy trong Kubernetes, nhưng workload vẫn chia sẻ kernel và control plane. Với workload không tin cậy hoặc yêu cầu cách ly mạnh, cần cân nhắc sandbox runtime, dedicated nodes hoặc cluster/account riêng.

### 4.3. Cô lập network

Mỗi environment nên có network zone phù hợp với mục đích:

- Preview chỉ truy cập các dependency được cho phép và endpoint preview cần thiết.
- Development truy cập dịch vụ dev dùng chung nhưng không truy cập trực tiếp production data.
- Staging có đường đi được kiểm soát tới các dịch vụ giả lập hoặc hệ thống test.
- Production chỉ mở ingress/egress theo hợp đồng và policy đã phê duyệt.

Network control có thể gồm subnet, security group, firewall, Kubernetes NetworkPolicy, service mesh authorization và egress gateway. Cần xác định default-deny hay allow-list theo môi trường, cách DNS phân giải và cách quản lý kết nối tới dịch vụ dùng chung.

### 4.4. Cô lập identity và quyền truy cập

Mỗi environment nên có service account hoặc workload identity riêng. Quyền của workload chỉ giới hạn trong tài nguyên mà môi trường cần sử dụng. Không dùng một credential quản trị chung cho mọi preview environment.

Các nguyên tắc:

- Developer access được cấp theo team và thời hạn.
- Workload identity có subject/audience ràng buộc với service và environment.
- Secret được cấp qua secret manager, không nhúng vào image hoặc manifest công khai.
- Quyền cross-environment cần được phê duyệt và audit.
- Credential của preview bị thu hồi khi môi trường hết hạn.

### 4.5. Cô lập dữ liệu

Môi trường non-production không nên tự động sao chép dữ liệu production. Dữ liệu có thể chứa thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu được bảo vệ theo hợp đồng.

Các lựa chọn:

- Synthetic data được sinh theo schema và quy tắc nghiệp vụ.
- Masked hoặc tokenized dataset sau khi đánh giá rủi ro.
- Dataset nhỏ đã được phê duyệt và có thời hạn.
- Snapshot có kiểm soát, mã hóa và giới hạn người truy cập.
- Mock service hoặc fixture thay cho dependency chứa dữ liệu nhạy cảm.

Profile cần khai báo loại dữ liệu được phép và cách tạo dữ liệu. Nếu environment yêu cầu dữ liệu production-like, workflow phải kiểm tra quyền, mục đích, masking, retention và nơi lưu trữ trước khi cấp phát.

## 5. Quota, limit, budget và capacity

Quota và capacity liên quan nhưng không giống nhau:

- **Quota:** giới hạn mức sử dụng mà một tenant, team, service hoặc environment được phép tiêu thụ.
- **Limit:** giới hạn kỹ thuật trên một đối tượng hoặc workload, chẳng hạn CPU limit của container.
- **Budget:** ngân sách chi phí trong một khoảng thời gian.
- **Capacity:** tài nguyên thực tế còn có thể cấp phát ở cluster, region, account hoặc provider.
- **Reservation:** phần quota hoặc capacity được giữ chỗ cho một yêu cầu đã được chấp nhận.

Một team có thể còn quota CPU nhưng cluster đã hết node capacity. Ngược lại, cluster còn capacity nhưng team đã dùng hết quota được cấp. Admission control cần kiểm tra cả hai phía trước khi chấp nhận yêu cầu.

### 5.1. Quota đa chiều

Không nên chỉ giới hạn số lượng environment. Một môi trường nhỏ và một môi trường có database lớn có mức tiêu thụ rất khác nhau.

| Chiều | Đơn vị ví dụ | Lý do kiểm soát |
|---|---|---|
| Compute | vCPU, millicore, RAM | Giới hạn tranh chấp và chi phí |
| Storage | GiB, số volume, IOPS | Tránh cạn dung lượng hoặc hiệu năng |
| Database | Instance, vCPU, storage, connection | Chi phí và giới hạn provider |
| Network | Load balancer, IP, egress | Tài nguyên hữu hạn và chi phí truyền dữ liệu |
| Object storage | GiB, request rate | Kiểm soát dung lượng và request |
| Environment count | Số môi trường hoạt động | Tránh tạo quá nhiều môi trường bỏ quên |
| Duration | Giờ hoặc ngày hoạt động | Kiểm soát vòng đời và chi phí tích lũy |
| Cost | Tiền theo tháng hoặc kỳ | Giữ tiêu thụ trong ngân sách |

Quota cần có đơn vị chuẩn. Ví dụ CPU phải phân biệt core với millicore; storage cần ghi rõ GiB hay GB; cost cần xác định currency, thời điểm quy đổi và cách tính tài nguyên chưa được provider báo giá.

### 5.2. Quota phân cấp

IDP có thể áp dụng quota ở nhiều cấp:

**Tổ chức → domain → team → service → environment**

Quota ở cấp con không được vượt giới hạn của cấp cha. Ví dụ, domain Commerce có 500 vCPU; team Commerce API được cấp 120 vCPU; các service trong team chia sẻ phần quota đó. Một service không thể tự tăng quota chỉ bằng cách sửa manifest.

Quy tắc phân bổ cần làm rõ:

- Quota là hard limit hay soft limit.
- Phần quota nào được chia sẻ giữa các service.
- Ai được phép xin tăng quota.
- Quota có được đặt trước cho production hoặc release window không.
- Cách xử lý khi owner team đổi hoặc service ngừng hoạt động.
- Cách giải phóng quota khi resource được thu hồi.

### 5.3. Hard quota và soft quota

- **Hard quota:** yêu cầu vượt giới hạn bị từ chối hoặc đưa vào hàng chờ cho đến khi có capacity/quota.
- **Soft quota:** yêu cầu có thể vượt ngưỡng trong phạm vi cho phép nhưng cần cảnh báo, phê duyệt hoặc tính phí bổ sung.

Hard quota phù hợp với giới hạn provider, tài nguyên khan hiếm hoặc ranh giới bảo mật. Soft quota hữu ích cho burst workload và nhu cầu ngắn hạn. Không nên để soft quota trở thành quyền vượt giới hạn không có kiểm soát.

### 5.4. Quota và budget

Budget là tín hiệu chi phí, không thay thế quota kỹ thuật. Chi phí có thể đến trễ, giá provider thay đổi và một số tài nguyên tính phí theo mức sử dụng thực tế. IDP có thể ước tính chi phí trước khi cấp phát, theo dõi actual cost sau khi chạy và cảnh báo khi gần ngưỡng.

Một yêu cầu vượt budget có thể cần approval hoặc chọn profile nhỏ hơn. Một yêu cầu nằm trong budget vẫn có thể bị từ chối nếu thiếu capacity hoặc vi phạm policy.

## 6. Admission control trước khi cấp phát

Admission control quyết định một request có được chấp nhận để provisioning hay không. Đây là điểm kết hợp xác thực, authorization, policy, quota và capacity.

Một luồng kiểm tra tham khảo:

1. Xác thực requester và workload context.
2. Kiểm tra requester có quyền tạo environment cho service và team đã chọn.
3. Xác minh service owner, repository và purpose.
4. Kiểm tra profile, profile version và mức cô lập được phép.
5. Đánh giá data classification và nguồn dữ liệu.
6. Tính tổng quota hiện dùng, reservation đang chờ và nhu cầu mới.
7. Kiểm tra capacity ở cluster, region, account và provider.
8. Đánh giá budget, policy và yêu cầu approval.
9. Reserve quota/capacity một cách atomic.
10. Tạo operation và đưa vào workflow provisioning.

Nếu một bước không đạt, response cần nêu lý do cụ thể và hướng xử lý: chọn profile khác, giảm kích thước, giải phóng môi trường cũ, xin quota hoặc chờ capacity.

### 6.1. Reservation và race condition

Hai request có thể cùng nhìn thấy quota còn 10 vCPU rồi cùng yêu cầu 8 vCPU. Nếu cả hai chỉ đọc quota trước khi ghi reservation, tổng yêu cầu có thể thành 16 vCPU.

Vì vậy, việc kiểm tra và giữ quota phải có tính nguyên tử hoặc được điều phối bằng một bộ quản lý quota có concurrency control. Có thể dùng transaction, conditional update, atomic counter hoặc reservation service.

Ví dụ logic:

~~~sql
UPDATE team_quota
SET reserved_cpu = reserved_cpu + :requested_cpu
WHERE team_id = :team_id
  AND used_cpu + reserved_cpu + :requested_cpu <= cpu_limit;
~~~

Nếu số hàng được cập nhật là 1, reservation được giữ thành công. Nếu không có hàng nào được cập nhật, quota đã hết hoặc request vượt giới hạn. Triển khai thực tế cần xử lý transaction, nhiều loại quota, retry idempotent và thời hạn reservation.

Reservation phải gắn với operation ID và có TTL. Khi provisioning thành công, hệ thống chuyển reservation thành usage thực tế. Khi request bị hủy hoặc provisioning thất bại và đã xác nhận không còn tài nguyên, reservation được giải phóng. Không giải phóng quota chỉ vì worker timeout nếu provider có thể đã tạo resource.

### 6.2. Kiểm tra capacity

Capacity cần được kiểm tra theo nơi tài nguyên sẽ được tạo:

- Cluster còn đủ CPU, memory và storage allocatable.
- Node pool phù hợp có đủ capacity và đúng kiến trúc.
- Region hoặc account còn quota provider.
- IP, load balancer, database instance class hoặc service endpoint còn khả dụng.
- Network và dependency dùng chung không bị quá tải.
- Maintenance window hoặc giới hạn provider không cản trở provisioning.

Capacity có thể thay đổi giữa lúc admission và lúc provider thực hiện. Reservation giúp giảm rủi ro nhưng không bảo đảm provider luôn cấp được tài nguyên. Workflow vẫn cần xử lý lỗi capacity và hoàn lại reservation đúng cách.

## 7. Cấp môi trường theo yêu cầu

Một luồng provisioning chuẩn thường có các bước:

1. Developer chọn service, profile, mục đích và thời hạn.
2. Portal gửi request tới API với requester identity và idempotency key.
3. IDP xác thực, phân quyền và validate schema.
4. Policy engine đánh giá isolation, data, region, quota và approval.
5. Quota/capacity manager reserve tài nguyên.
6. Scheduler chọn cluster, account, region hoặc provider phù hợp.
7. IaC/controller tạo network, compute, storage, identity và dependency.
8. IDP cấu hình DNS, secret, access, observability và catalog metadata.
9. Health check xác nhận môi trường sẵn sàng.
10. Portal trả endpoint, hướng dẫn, owner và expiration time.

~~~mermaid
flowchart TD
    A["Developer chọn profile và gửi request"] --> B["Authenticate và authorize"]
    B --> C["Validate request và policy"]
    C --> D{"Quota và capacity đạt?"}
    D -- "Không" --> E["Từ chối, chờ hoặc yêu cầu điều chỉnh"]
    D -- "Có" --> F["Reserve quota và tạo operation"]
    F --> G["Chọn placement: cluster, region, account"]
    G --> H["Provision network, compute và storage"]
    H --> I["Cấp identity, secret và DNS"]
    I --> J["Đăng ký catalog và observability"]
    J --> K["Health check và xác minh policy"]
    K --> L["Environment Ready"]
    L --> M["Thông báo endpoint và thời hạn"]
~~~

Một workflow cần có operation state bền vững để tiếp tục sau khi worker restart. Mỗi bước phải có kết quả và cơ chế retry phù hợp; nếu một phần tài nguyên đã được tạo nhưng bước sau thất bại, controller cần reconcile hoặc cleanup theo chính sách.

## 8. Quản lý vòng đời môi trường

Môi trường có vòng đời riêng. Nếu chỉ tập trung vào tạo mới mà không tự động hết hạn và thu hồi, IDP sẽ tích lũy tài nguyên không còn người dùng.

State model tham khảo:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Requested | Đã nhận yêu cầu | Xác thực và kiểm tra |
| Admitted | Đã qua policy, có reservation | Xếp lịch provisioning |
| Provisioning | Đang tạo tài nguyên | Theo dõi các bước và retry |
| Ready | Có thể sử dụng | Hiển thị endpoint và thời hạn |
| Degraded | Một phần capability không khỏe | Cảnh báo, khắc phục |
| Expiring | Sắp hết hạn | Nhắc owner, kiểm tra gia hạn |
| Suspended | Tạm dừng sử dụng | Thu hồi hoặc khóa quyền truy cập |
| Deleting | Đang thu hồi tài nguyên | Cleanup và đối soát |
| Deleted | Đã xác nhận thu hồi | Giữ metadata theo retention |
| Failed | Không thể hoàn tất provisioning | Cleanup hoặc yêu cầu can thiệp |

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Admitted: Policy và quota đạt
    Requested --> Failed: Bị từ chối hoặc lỗi validation
    Admitted --> Provisioning
    Provisioning --> Ready: Health check đạt
    Provisioning --> Failed: Lỗi cuối cùng
    Ready --> Degraded: Health check lỗi
    Degraded --> Ready: Khôi phục
    Ready --> Expiring: Gần hết TTL
    Expiring --> Ready: Gia hạn được duyệt
    Expiring --> Deleting: Hết hạn
    Ready --> Suspended: Vi phạm policy hoặc yêu cầu tạm dừng
    Suspended --> Ready: Khôi phục được duyệt
    Suspended --> Deleting: Thu hồi
    Failed --> Deleting: Cleanup
    Deleting --> Deleted: Xác minh thu hồi
    Deleted --> [*]
~~~

State machine cần quy định ai được chuyển trạng thái, điều kiện và event phát ra. Không nên coi Deleted là thành công ngay sau khi gửi lệnh delete tới provider; phải xác minh resource đã được thu hồi hoặc đã được chuyển giao theo kế hoạch.

## 9. TTL và môi trường tạm thời

Time to live (TTL) xác định thời gian một environment được phép tồn tại trước khi cần gia hạn hoặc thu hồi. TTL đặc biệt quan trọng với preview environment, test branch và sandbox.

Một chính sách TTL có thể phân biệt:

- Preview environment: 24–72 giờ hoặc đến khi pull request được đóng/merge.
- Personal development: theo tuần hoặc tháng, có nhắc nhở và gia hạn.
- Test environment: theo test window hoặc kế hoạch kiểm thử.
- Staging: dài hạn, gia hạn theo owner và lịch release.
- Production: không dùng TTL tự động ngắn hạn; quản lý qua change/lifecycle policy.

Thời hạn thực tế cần dựa trên mục đích và yêu cầu của workload. TTL không nên được đặt chỉ theo một giá trị chung cho mọi môi trường.

### 9.1. Gia hạn có kiểm soát

Trước khi hết hạn, IDP có thể gửi thông báo tới owner và requester. Yêu cầu gia hạn nên xác định:

- Môi trường còn được sử dụng cho mục đích gì.
- Owner có còn chịu trách nhiệm không.
- Quota và budget có còn phù hợp không.
- Policy hoặc profile có thay đổi không.
- Có thể giảm kích thước hoặc chuyển sang profile rẻ hơn không.
- Thời hạn mới và số lần gia hạn tối đa nếu có.

Gia hạn không nên tự động vô hạn. Với preview environment, việc đóng pull request có thể là trigger cleanup ngay cả khi TTL chưa hết. Với môi trường có dữ liệu cần giữ, workflow phải yêu cầu backup hoặc xác nhận trước khi thu hồi.

### 9.2. Cleanup tự động

Cleanup nên thực hiện theo thứ tự có thể kiểm soát:

1. Thông báo owner và consumer liên quan.
2. Chặn yêu cầu mới hoặc traffic mới nếu cần.
3. Thu thập metadata, log hoặc artifact cần lưu theo retention.
4. Backup dữ liệu nếu profile yêu cầu.
5. Thu hồi secret, credential và identity.
6. Xóa workload, network rule và tài nguyên theo dependency order.
7. Xác minh provider không còn resource thuộc environment.
8. Giải phóng quota/capacity reservation.
9. Cập nhật service catalog và trạng thái environment.
10. Lưu audit event và kết quả cleanup.

Nếu cleanup thất bại một phần, environment cần ở Deleting hoặc NeedsAttention với danh sách resource còn tồn tại. Không giải phóng toàn bộ quota nếu tài nguyên tính phí vẫn còn.

## 10. Quy tắc cô lập theo loại môi trường

Mức cô lập nên gắn với mục đích, dữ liệu và criticality:

| Yêu cầu | Preview | Shared dev | Staging | Production |
|---|---|---|---|---|
| Compute | Namespace hoặc sandbox | Namespace/team quota | Node pool hoặc cluster phù hợp | Boundary theo criticality |
| Network | Egress allow-list, ingress giới hạn | Chia sẻ có policy | Zone riêng và kết nối kiểm soát | Network segmentation chặt |
| Identity | Service account theo PR | Theo service/team | Theo service và môi trường | Workload identity, least privilege |
| Data | Synthetic/masked | Synthetic | Masked hoặc dataset được duyệt | Dữ liệu thật theo policy |
| Secret | Ngắn hạn, tự thu hồi | Secret scope theo service | Secret manager riêng | Rotation, audit và approval |
| Quota | Hard quota thấp | Quota theo team | Reservation theo test plan | Capacity plan và change control |
| Lifecycle | TTL ngắn, cleanup tự động | Gia hạn | Theo lịch | Quản lý vận hành lâu dài |

Bảng này là mẫu định hướng. Mức cô lập production và staging phải được quyết định theo risk assessment, regulatory requirement và kiến trúc của tổ chức.

### 10.1. Không cho preview truy cập production mặc định

Preview environment thường được tạo tự động từ pull request và có thể chạy code chưa được review đầy đủ. Vì vậy, không nên cấp quyền đọc production database, production secret hoặc network nội bộ rộng cho preview.

Nếu cần kiểm thử tích hợp với hệ thống production-like, nên dùng sandbox service, synthetic data và identity riêng. Mọi ngoại lệ cross-environment cần có owner, phạm vi, thời hạn và audit.

## 11. Quản lý dữ liệu khởi tạo

Một môi trường mới thường cần dữ liệu để chạy test. Cách cung cấp dữ liệu ảnh hưởng trực tiếp tới bảo mật và tính tái lập.

Các phương pháp:

- Seed data sinh từ fixture và factory.
- Snapshot đã masking theo schema.
- Dataset mẫu được version và kiểm soát.
- Mock API hoặc service virtualization.
- Import dữ liệu test từ nguồn đã được phê duyệt.

IDP nên quản lý data profile độc lập với environment profile để có thể tái sử dụng và kiểm soát. Data profile cần mô tả classification, nguồn, quy trình masking, thời hạn lưu và quyền truy cập.

Nếu seed data thay đổi theo phiên bản schema, environment cần ghi lại seed profile version để tái tạo lỗi. Khi thu hồi environment, dữ liệu tạm thời cần được xóa theo retention, bao gồm snapshot, volume, object storage và cache.

## 12. Placement và lựa chọn nơi chạy

Khi có nhiều cluster, account hoặc region, IDP cần quyết định đặt môi trường ở đâu. Placement có thể xét:

- Region và yêu cầu residency của dữ liệu.
- Capacity còn lại và quota provider.
- Mức cô lập của profile.
- Độ gần của dependency và độ trễ mạng.
- Chi phí compute, storage và egress.
- Loại kiến trúc CPU/GPU hoặc accelerator.
- Maintenance window và tình trạng cluster.
- Chính sách affinity/anti-affinity của workload.

Placement không chỉ là chọn nơi còn tài nguyên. Một environment có dữ liệu chỉ được lưu trong một region nhất định không thể được đặt vào region khác chỉ vì còn capacity.

### 12.1. Ưu tiên và hàng đợi

Nếu capacity không đủ, IDP có thể xếp request vào hàng đợi. Chính sách cần phân biệt:

- Preview có deadline ngắn.
- Test window đã được đặt lịch.
- Staging phục vụ release.
- Production recovery hoặc capacity mở rộng khẩn cấp.
- Request thông thường.

Không nên để ưu tiên cao trở thành cách vượt policy hoặc quota. Priority chỉ ảnh hưởng thứ tự cấp phát trong phạm vi đã được phép. Cần có fair share để một team không chiếm toàn bộ capacity bằng nhiều request nhỏ.

## 13. Bảo vệ môi trường dùng chung

Shared development giảm chi phí nhưng tạo nguy cơ noisy neighbor, xung đột cấu hình và truy cập chéo. IDP cần quy định rõ tài nguyên nào được chia sẻ và ranh giới nào vẫn phải riêng.

Biện pháp thường dùng:

- Namespace và quota theo team hoặc service.
- Resource requests/limits và priority class.
- Network policy và service identity.
- Naming convention và label chuẩn.
- Giới hạn số lượng load balancer, PVC và database.
- Quy trình đặt trước tài nguyên dùng chung.
- Cơ chế dọn resource tạm thời.
- Observability phân tách theo tenant, namespace và service.

Shared database hoặc queue cần phân vùng bằng schema, database, topic, credential hoặc tenant key tùy mức cô lập. Không nên chỉ dựa vào tên bảng hoặc prefix để bảo vệ dữ liệu.

## 14. Policy as Code cho environment provisioning

Policy as Code giúp áp dụng cùng một bộ quy tắc cho request từ portal, CLI, API và pipeline. Policy có thể kiểm tra:

- Profile được phép cho team và service.
- Isolation level tối thiểu theo data classification.
- Region và network zone hợp lệ.
- Quota, budget và capacity.
- Image registry, base image và workload security.
- Secret source và identity permissions.
- TTL tối đa và điều kiện gia hạn.
- Approval cho production hoặc dữ liệu nhạy cảm.
- Tag/label bắt buộc để billing và inventory.

Policy cần có phiên bản và kết quả giải thích được. Khi từ chối request, IDP nên nêu rule không đạt và cách khắc phục. Với policy thay đổi, môi trường hiện hữu cần được đánh giá theo quy trình migration hoặc exception, không tự động bị xóa nếu chưa có kế hoạch.

### 14.1. Ngoại lệ có thời hạn

Một số trường hợp cần ngoại lệ, chẳng hạn test cần quota cao hơn trong hai ngày. Exception cần:

- Người yêu cầu và owner chịu trách nhiệm.
- Lý do và phạm vi cụ thể.
- Policy được miễn hoặc điều chỉnh.
- Thời điểm bắt đầu và hết hạn.
- Người phê duyệt theo mức rủi ro.
- Audit và hành động khi hết hạn.

Không nên tạo exception vô thời hạn hoặc áp dụng cho toàn team khi nhu cầu chỉ thuộc một environment.

## 15. Drift và thay đổi cấu hình môi trường

Sau khi cấp phát, environment có thể bị thay đổi qua console, kubectl, pipeline hoặc automation khác. Drift là khác biệt giữa cấu hình mong muốn, trạng thái được IDP quản lý và tài nguyên thực tế.

IDP nên:

1. Phát hiện thay đổi ngoài quy trình.
2. Xác định nguồn và người thực hiện nếu có audit.
3. Đánh giá mức ảnh hưởng tới policy và quota.
4. Thông báo owner.
5. Đề xuất cập nhật cấu hình chuẩn hoặc khôi phục trạng thái.
6. Chỉ tự động sửa khi policy cho phép và hành động an toàn.

Không nên tự động revert mọi thay đổi. Một hotfix có thể đang được dùng để khắc phục incident. Drift cần được đưa vào workflow quản lý thay đổi, với mức tự động hóa phù hợp.

## 16. Xử lý lỗi trong provisioning và cleanup

Provisioning nhiều bước có thể thất bại sau khi đã tạo một phần tài nguyên. Ví dụ network và namespace đã tồn tại nhưng database provisioning timeout. Workflow cần có trạng thái bền vững, retry idempotent và reconciliation với provider.

Các tình huống thường gặp:

| Tình huống | Xử lý gợi ý |
|---|---|
| Policy từ chối trước provisioning | Kết thúc request, giải phóng reservation |
| Quota hết | Trả hướng dẫn giảm profile, xin quota hoặc chờ |
| Capacity hết | Xếp hàng hoặc thử placement hợp lệ khác |
| Provider timeout, kết quả chưa rõ | Reconcile trước khi retry lệnh tạo |
| Một phần resource đã tạo | Tiếp tục từ checkpoint hoặc cleanup có kiểm soát |
| Health check không đạt | Giữ môi trường ở trạng thái degraded/provisioning và điều tra |
| Cleanup một phần thất bại | Giữ trạng thái Deleting, theo dõi resource còn tồn tại |
| Worker restart | Khôi phục operation từ durable state và tiếp tục an toàn |

Không được giải phóng quota ngay khi workflow báo lỗi nếu provider có thể đã tạo resource. Trước hết phải xác định tài nguyên thực tế và chi phí còn phát sinh.

### 16.1. Compensation và cleanup

Với workflow nhiều bước, có thể dùng Saga để thực hiện hành động bù. Nếu bước sau thất bại, IDP có thể xóa resource tạm đã tạo ở bước trước hoặc giữ lại để owner khắc phục.

Compensation không phải lúc nào cũng là xóa ngay. Nếu database đã chứa dữ liệu test cần điều tra, có thể cần snapshot trước khi cleanup. Nếu resource thuộc shared infrastructure, không được xóa chỉ vì một environment consumer bị lỗi.

## 17. Observability cho môi trường

Mỗi environment cần có định danh và metadata để lọc metric, log, trace và event. Các label có thể gồm:

- environment ID.
- service ID và system ID.
- owner team.
- profile và profile version.
- purpose và lifecycle state.
- tenant, region và isolation level.
- request ID và operation ID.

Tránh đưa thông tin nhạy cảm hoặc dữ liệu cá nhân vào label. Label có cardinality cao cần được kiểm soát để không làm tăng chi phí hệ thống observability.

### 17.1. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Provisioning lead time | Thời gian từ request đến Ready |
| Admission rejection rate | Tỷ lệ request bị từ chối theo policy/quota/capacity |
| Queue wait time | Thời gian chờ placement và capacity |
| Environment utilization | Tỷ lệ CPU, RAM, storage được dùng |
| Quota utilization | Mức sử dụng quota theo tenant/team/service |
| Active environment count | Số môi trường đang hoạt động |
| Expired environment count | Môi trường đã hết hạn nhưng chưa cleanup |
| Cleanup success rate | Tỷ lệ thu hồi hoàn tất |
| Orphan resource count | Resource không còn liên kết environment hợp lệ |
| Cost per environment-hour | Chi phí theo thời gian sử dụng |
| Policy violation count | Số lần phát hiện vi phạm policy |
| Isolation incident count | Sự cố truy cập hoặc ảnh hưởng chéo |

Các chỉ số nên được phân tích theo profile, môi trường và owner. Provisioning nhanh nhưng cleanup chậm có thể làm tổng chi phí tăng; quota utilization thấp kéo dài có thể cho thấy profile cấp quá rộng.

## 18. Ví dụ end-to-end: tạo preview environment cho pull request

Giả sử developer mở pull request 482 cho order-service. IDP được tích hợp với hệ thống quản lý mã nguồn và có thể tạo preview environment tự động.

**Bước 1: Nhận sự kiện.** Hệ thống nguồn phát sự kiện pull request opened, chứa repository ID, PR number, commit SHA và actor.

**Bước 2: Xác minh.** IDP kiểm tra repository thuộc tổ chức, actor có quyền, service đã đăng ký trong catalog và profile preview được phép.

**Bước 3: Tính business identity.** Preview environment được định danh theo repository, pull request và service. Event gửi lại không tạo preview thứ hai cho cùng PR.

**Bước 4: Admission.** Policy xác định namespace isolation, synthetic data, egress allow-list, TTL 24 giờ và quota preview-standard.

**Bước 5: Reserve.** Quota manager giữ CPU, memory, storage và số lượng environment. Nếu quota hoặc capacity không đủ, request được xếp hàng hoặc thông báo lý do.

**Bước 6: Provision.** Controller tạo namespace, service account, network policy, workload, test database và DNS riêng. Secret được lấy từ secret manager với scope preview.

**Bước 7: Verify.** Health check và policy check xác nhận endpoint hoạt động, không truy cập được production data và resource labels đầy đủ.

**Bước 8: Công bố.** Portal trả URL preview, owner, PR link, thời điểm hết hạn và hướng dẫn xem log.

**Bước 9: Cleanup.** Khi PR được merge/close hoặc TTL hết hạn, IDP thông báo, thu hồi credential, xóa workload và resource, xác minh cleanup rồi giải phóng quota.

~~~mermaid
sequenceDiagram
    participant SCM as Source Control
    participant IDP as IDP
    participant Quota as Quota Manager
    participant Scheduler as Scheduler
    participant Cluster as Cluster/Provider
    participant Dev as Developer
    SCM->>IDP: Pull request opened
    IDP->>IDP: Validate repository, actor and service
    IDP->>IDP: Resolve profile and isolation policy
    IDP->>Quota: Reserve CPU, memory and storage
    Quota-->>IDP: Reservation granted
    IDP->>Scheduler: Schedule preview environment
    Scheduler->>Cluster: Create namespace and resources
    Cluster-->>IDP: Resource IDs and endpoints
    IDP->>IDP: Health and policy checks
    IDP-->>Dev: Preview URL and expiration
    SCM->>IDP: Pull request merged/closed
    IDP->>Cluster: Cleanup preview resources
    Cluster-->>IDP: Cleanup verified
    IDP->>Quota: Release reservation
~~~

Ví dụ cho thấy preview environment cần business identity để chống tạo trùng, TTL để tự thu hồi, quota reservation để kiểm soát capacity và policy để bảo vệ dữ liệu cũng như hệ thống dùng chung.

## 19. Những sai lầm thường gặp

- **Dùng một profile cho mọi loại môi trường:** staging, preview và production có yêu cầu khác nhau về dữ liệu, quyền và thời hạn.
- **Coi namespace là cách ly tuyệt đối:** workload vẫn có thể chia sẻ kernel, node và control plane.
- **Chỉ kiểm tra quota mà không kiểm tra capacity:** request được nhận nhưng không thể cấp phát.
- **Kiểm tra quota không atomic:** nhiều request đồng thời có thể vượt giới hạn.
- **Không giữ reservation theo operation:** retry hoặc worker restart làm quota bị tính sai.
- **Giải phóng quota khi chưa xác minh cleanup:** tài nguyên còn chạy và tiếp tục phát sinh chi phí.
- **Không đặt TTL cho preview:** môi trường tạm trở thành tài nguyên mồ côi.
- **Tự động gia hạn vô hạn:** tài nguyên ít dùng vẫn chiếm capacity.
- **Cho preview truy cập production:** code chưa được kiểm tra có thể tiếp cận dữ liệu hoặc hệ thống nhạy cảm.
- **Sao chép dữ liệu production không masking:** tạo thêm bản dữ liệu nhạy cảm ở môi trường ít kiểm soát hơn.
- **Không ghi profile version:** khó tái tạo hoặc điều tra sự khác biệt cấu hình.
- **Cleanup cascade qua resource dùng chung:** có thể ảnh hưởng môi trường khác.
- **Tự động revert mọi drift:** có thể ghi đè hotfix đang xử lý incident.
- **Chỉ đo provisioning time:** bỏ qua cleanup, cost, utilization và isolation incidents.

## 20. Checklist thiết kế năng lực cấp môi trường

Trước khi đưa một profile vào sử dụng, đội nền tảng nên xác nhận:

- [ ] Mục đích, đối tượng và owner của profile đã rõ.
- [ ] Mức cô lập được mô tả chính xác theo compute, network, identity và data.
- [ ] Ranh giới namespace/cluster/account phù hợp với threat model.
- [ ] Quota có đơn vị, scope, hard/soft limit và owner quản lý.
- [ ] Admission kiểm tra quota và capacity trước provisioning.
- [ ] Reservation có operation ID, TTL và cơ chế giải phóng an toàn.
- [ ] Profile và policy có version.
- [ ] Data profile quy định nguồn, masking, retention và quyền truy cập.
- [ ] Workload identity và secret được scope theo environment.
- [ ] Có TTL, gia hạn, thông báo và cleanup workflow.
- [ ] Cleanup xác minh tài nguyên thực tế trước khi giải phóng quota.
- [ ] Có reconciliation cho provider timeout và provisioning một phần.
- [ ] Có audit, metrics và dashboard theo environment ID.
- [ ] Có quy trình drift detection và xử lý ngoại lệ.
- [ ] Đã thử nghiệm isolation, quota concurrency và cleanup failure.

## 21. Lộ trình triển khai

IDP có thể triển khai năng lực cấp môi trường theo từng giai đoạn:

1. **Chuẩn hóa environment model:** định nghĩa ID, owner, purpose, profile, lifecycle, tenant và quan hệ với service catalog.
2. **Xây dựng profile ban đầu:** tạo một số profile development, preview và staging với quota, policy và TTL rõ ràng.
3. **Thiết lập isolation:** áp dụng namespace, network policy, identity, secret và data boundaries theo từng profile.
4. **Xây dựng quota manager:** hỗ trợ quota phân cấp, reservation atomic, capacity check và budget signal.
5. **Tự động hóa provisioning:** tích hợp IaC/controller, scheduler, health check và catalog registration.
6. **Tự động hóa lifecycle:** TTL, renewal, suspend, cleanup, reconciliation và quota release.
7. **Tích hợp source control:** tạo preview environment theo pull request và thu hồi khi merge/close.
8. **Thiết lập observability:** đo lead time, utilization, cost, cleanup và policy violation.
9. **Thử nghiệm failure scenarios:** quota race, provider timeout, worker restart, partial cleanup và cross-environment access.
10. **Mở rộng theo nhu cầu:** bổ sung profile và mức cô lập cao hơn khi có bằng chứng về yêu cầu và capacity.

Nên bắt đầu với preview hoặc development vì vòng đời ngắn và phạm vi nhỏ hơn production. Sau khi đã kiểm chứng quota reservation, isolation và cleanup, có thể mở rộng sang staging và các môi trường có yêu cầu cao hơn.

## 22. Kết luận

Cấp môi trường theo yêu cầu giúp lập trình viên có không gian phát triển và kiểm thử nhanh chóng theo các profile chuẩn. Để nền tảng vận hành an toàn, IDP cần mô hình hóa môi trường theo mục đích, owner, profile version và lifecycle; áp dụng cô lập ở compute, network, identity và data; đồng thời kiểm tra quota, budget và capacity trước khi provisioning.

Quota đa chiều và reservation atomic ngăn nhiều request đồng thời vượt giới hạn. TTL, gia hạn có kiểm soát và cleanup đã xác minh giúp thu hồi tài nguyên khi không còn cần thiết. Khi workflow có state bền vững, reconciliation, policy as code và observability, IDP có thể cung cấp môi trường nhanh, đúng mức cô lập và phù hợp năng lực hạ tầng mà vẫn kiểm soát được chi phí và rủi ro.
