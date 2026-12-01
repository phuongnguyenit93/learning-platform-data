# Thay đổi trực tiếp bị công cụ quản lý cấu hình hoặc GitOps ghi đè

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Các capability này thường dựa trên Infrastructure as Code (IaC), công cụ quản lý cấu hình, Kubernetes controller và GitOps để giữ môi trường ở trạng thái đã khai báo. Một sự cố phổ biến xảy ra khi kỹ sư thay đổi trực tiếp resource qua cloud console, kubectl hoặc giao diện quản trị, sau đó thay đổi bị một công cụ tự động ghi đè.

Ví dụ, developer tăng replica của deployment để xử lý tải đột biến. Vài phút sau, GitOps controller phát hiện live state khác với manifest trong Git và đưa replica về giá trị đã khai báo. Một kỹ sư sửa security group để khôi phục kết nối, nhưng lần chạy configuration management tiếp theo xóa rule đó. Một operator chỉnh biến môi trường trực tiếp trong cluster để khắc phục lỗi, trong khi pipeline tiếp theo tái triển khai cấu hình cũ. Nhìn từ góc độ người thực hiện, thao tác đã thành công; nhìn từ góc độ hệ thống quản lý, đó là drift cần được đưa về desired state.

Đây không nhất thiết là lỗi của công cụ. Công cụ đang thực hiện đúng mô hình declarative reconciliation: trạng thái được khai báo trong nguồn có thẩm quyền là trạng thái mong muốn, và controller cố gắng đưa hệ thống thực tế về trạng thái đó. Sự cố thường bắt nguồn từ việc thay đổi được thực hiện ngoài quy trình sở hữu cấu hình, không cập nhật nguồn sự thật, hoặc không hiểu field nào đang được controller quản lý.

IDP cần giúp developer thay đổi tài nguyên qua đúng workflow, thể hiện rõ nguồn cấu hình có thẩm quyền và hỗ trợ break-glass khi có sự cố. Khi thay đổi khẩn cấp buộc phải thực hiện trực tiếp, hệ thống cần ghi nhận, đánh giá và đưa thay đổi trở lại source of truth trước khi reconciler đảo ngược nó.

## 1. Hiểu desired state, observed state và reconciliation

Trong hệ thống declarative, người vận hành mô tả trạng thái mong muốn (desired state). Công cụ quản lý cấu hình hoặc controller thu thập trạng thái hiện tại (observed/live state), so sánh hai trạng thái và thực hiện hành động để giảm khác biệt.

Các khái niệm:

- **Desired state:** cấu hình được khai báo trong Git, IaC, manifest, policy hoặc configuration repository.
- **Observed state:** cấu hình và hành vi đang tồn tại trong provider, cluster hoặc host.
- **Drift:** khác biệt giữa desired state và observed state theo các field thuộc phạm vi quản lý.
- **Reconciliation:** quá trình so sánh và đưa observed state về desired state.
- **Source of truth:** nguồn được tổ chức công nhận là có thẩm quyền để định nghĩa một cấu hình.
- **Reconciler/controller:** thành phần theo dõi và thực hiện thay đổi để duy trì trạng thái mong muốn.

Một chu trình tổng quát:

~~~mermaid
flowchart TD
    G[Desired state in Git or IaC] --> R[Reconciler]
    L[Live observed state] --> R
    R --> C{States match?}
    C -->|Yes| S[Keep monitoring]
    C -->|No| A[Apply corrective change]
    A --> L
    S --> G
~~~

Reconciliation có thể diễn ra liên tục, theo chu kỳ hoặc khi có trigger. Mục tiêu không phải giữ mọi field bất biến; mục tiêu là bảo đảm field thuộc quyền quản lý được duy trì theo contract đã khai báo.

## 2. Vì sao thay đổi trực tiếp bị ghi đè?

Khi một người dùng thay đổi live resource mà không cập nhật desired state, hệ thống có hai nguồn thông tin mâu thuẫn:

- Người vận hành muốn trạng thái mới.
- Repository hoặc configuration definition vẫn mô tả trạng thái cũ.

Reconciler thường coi desired state là có thẩm quyền. Khi phát hiện drift, nó có thể khôi phục cấu hình cũ.

Các thao tác trực tiếp thường gây ra tình huống này:

- Sửa replica, image hoặc environment variable bằng kubectl.
- Chỉnh firewall rule hoặc security group trên cloud console.
- Thay đổi VM package/configuration bằng SSH.
- Sửa DNS record trực tiếp qua provider UI.
- Tạo hoặc xóa resource ngoài IaC.
- Chỉnh RBAC, network policy hoặc admission policy trong cluster.
- Thay đổi cấu hình database mà không cập nhật migration/config repository.
- Sửa secret trực tiếp trong secret manager trong khi secret được đồng bộ từ một nguồn khác.

Thay đổi có thể tồn tại trong vài giây, vài phút hoặc lâu hơn tùy tần suất reconciliation. Khi bị ghi đè, người thực hiện có thể lặp lại thao tác, tạo ra cuộc “đấu kéo” giữa manual change và controller.

## 3. Phân biệt cách các công cụ quản lý cấu hình hoạt động

Không phải mọi công cụ đều reconcile theo cùng một cách. Khi điều tra sự cố, cần xác định công cụ nào sở hữu resource và trigger nào khiến cấu hình bị áp lại.

| Cơ chế | Mô hình thường gặp | Khi nào thay đổi trực tiếp có thể bị ghi đè |
|---|---|---|
| GitOps controller | Theo dõi Git và liên tục so sánh live state | Khi controller sync hoặc self-heal |
| Configuration management agent | Áp cấu hình mong muốn theo lịch hoặc khi agent chạy | Khi agent chạy lại hoặc được kích hoạt |
| Terraform/IaC pipeline | So sánh state/config và apply khi pipeline chạy | Khi plan/apply tiếp theo áp lại cấu hình trong code |
| Kubernetes operator | Theo dõi custom resource và quản lý resource con | Khi controller reconcile resource do operator sở hữu |
| Helm release management | Release values/rendered manifests là đầu vào quản lý | Khi upgrade/rollback/reconciliation áp manifest |
| Image/build pipeline | Tạo artifact từ source và cấu hình đã pin | Khi deployment mới thay image hoặc config runtime |
| Secret/config sync controller | Đồng bộ dữ liệu từ nguồn bên ngoài | Khi lần sync tiếp theo ghi đè giá trị đích |

Terraform thường không tự liên tục sửa resource chỉ vì có drift; hành vi phổ biến là drift được phát hiện khi plan/refresh hoặc bị thay đổi trong lần apply tiếp theo. Nếu tổ chức chạy scheduled plan/apply hoặc automation khác, thay đổi trực tiếp có thể bị sửa lại. Cần xác minh chính xác lịch và trigger thay vì mặc định mọi công cụ IaC đều là continuous controller.

## 4. Phân biệt drift với thay đổi hợp lệ ngoài quyền quản lý

Không phải mọi khác biệt giữa desired và observed state đều là vi phạm. Một số field được provider tự sinh, controller khác quản lý hoặc runtime điều chỉnh.

Ví dụ:

- Trường status của Kubernetes object được controller cập nhật.
- Replica được Horizontal Pod Autoscaler điều chỉnh.
- Provider thêm metadata hoặc identifier.
- Một controller cập nhật field do nó sở hữu.
- Resource được cấp phát động từ autoscaler.
- Một field được đánh dấu ignore hoặc externally managed theo thiết kế.

Cần biết field nào được quản lý bởi ai. Nếu GitOps và autoscaler cùng cố quản lý replica, chúng có thể liên tục ghi đè nhau. Nếu Terraform quản lý resource nhưng một controller khác quản lý một thuộc tính, cần xác định ownership boundary và cấu hình ignore/change detection phù hợp.

Drift chỉ nên được đánh giá trên các field thuộc contract quản lý của nguồn có thẩm quyền. Bỏ qua khác biệt một cách tùy tiện có thể che giấu thay đổi nguy hiểm; quản lý mọi field cùng lúc có thể tạo xung đột controller.

## 5. Các dấu hiệu nhận biết sự cố

Một incident do reconciliation ghi đè thường có những dấu hiệu:

- Thay đổi trực tiếp thành công rồi tự quay lại giá trị cũ.
- Resource liên tục chuyển giữa hai cấu hình.
- Event hoặc audit log cho thấy controller/service account thực hiện update.
- GitOps dashboard báo OutOfSync hoặc self-heal.
- Configuration management log ghi nhận agent áp lại resource.
- Terraform plan cho thấy thay đổi sẽ bị revert ở lần apply.
- Pod restart hoặc rollout xảy ra sau một lần sync.
- Network rule hoặc IAM policy biến mất sau maintenance run.
- Một thao tác sửa lỗi tạm thời bị đảo ngược theo chu kỳ.

Không nên chỉ dựa vào thời điểm gần nhau để kết luận. Cần đối chiếu audit log, controller log, Git commit, pipeline execution, resource version và timestamp của live update.

## 6. Tình huống điển hình trong IDP

Một developer triển khai service mới qua golden path. Deployment được khai báo trong Git với hai replica. Sau một đợt tải cao, on-call engineer chạy:

~~~bash
kubectl scale deployment/orders-api --replicas=6 -n production
~~~

Lệnh trả về thành công và số pod tăng lên. Nhưng GitOps controller vẫn theo dõi manifest trong repository với replicas bằng 2. Khi sync tiếp theo chạy, controller đưa deployment về hai replica.

Hệ quả có thể gồm:

- Capacity tăng thêm chỉ tồn tại tạm thời.
- Tải tiếp tục cao và service lại thiếu replica.
- On-call engineer lặp lại lệnh scale.
- Controller tiếp tục ghi đè.
- Audit thể hiện nhiều thay đổi qua lại.
- Team mất thời gian xử lý triệu chứng thay vì sửa desired state hoặc policy autoscaling.

Nguyên nhân không nằm ở cú pháp kubectl. Replica thuộc cấu hình do GitOps quản lý; thay đổi trực tiếp không được phản ánh trong nguồn có thẩm quyền.

Cách xử lý phù hợp là xác định mục tiêu capacity, cập nhật manifest hoặc autoscaling policy trong repository được quản lý, review theo emergency change path nếu cần và để controller reconcile từ nguồn mới.

## 7. Tác động tới reliability và an toàn vận hành

Manual change bị ghi đè có thể gây ra nhiều loại tác động:

- **Availability:** cấu hình khắc phục outage bị đảo ngược, dịch vụ tiếp tục lỗi.
- **Security:** rule tạm thời được thêm để bảo vệ hệ thống bị xóa, hoặc quyền đã thu hồi bị phục hồi từ cấu hình cũ.
- **Data integrity:** thay đổi storage, backup hoặc database setting không được giữ lại.
- **Capacity:** replica, quota hoặc autoscaling threshold quay về giá trị không đủ.
- **Network:** route hoặc firewall rule bị thay lại, làm gián đoạn kết nối.
- **Cost:** resource được tạo thủ công không nằm trong inventory và không được cleanup.
- **Auditability:** không rõ thay đổi nào được phê duyệt, ai thực hiện và cấu hình nào là nguồn có thẩm quyền.
- **Developer experience:** người dùng thấy thao tác thành công nhưng trạng thái không bền vững.

Tác động nghiêm trọng nhất thường xuất hiện khi thao tác trực tiếp được dùng như biện pháp khắc phục trong incident mà không có bước đưa cấu hình mới vào source of truth.

## 8. Tìm đúng nguồn có thẩm quyền trước khi sửa

Khi thay đổi bị ghi đè, bước đầu tiên là xác định resource và field được quản lý bởi nguồn nào.

Cần kiểm tra:

1. Service catalog để tìm owner và platform capability liên quan.
2. Repository IaC/GitOps hoặc configuration management tương ứng.
3. Resource annotation/label thể hiện controller hoặc release owner.
4. Pipeline và commit gần nhất đã apply cấu hình.
5. Controller/operator đang theo dõi resource.
6. Field ownership nếu hệ thống hỗ trợ.
7. Audit log của provider/cluster.
8. Quy trình change và exception hiện hành.

Một resource có thể được quản lý bởi nhiều lớp. Ví dụ, Terraform tạo cluster, GitOps quản lý namespace và workload, operator quản lý database custom resource, còn autoscaler quản lý replica. Cần xác định đúng owner của field đang bị ghi đè, không chỉ tìm một repository gần tên service.

Nếu không xác định được source of truth, không nên tiếp tục sửa trực tiếp lặp đi lặp lại. Hãy giữ evidence, xác định owner và tạm dừng thay đổi không khẩn cấp cho tới khi có quyết định.

## 9. Đọc audit trail và xác định actor đã ghi đè

Để xác định điều gì đã ghi đè thay đổi, cần thu thập:

- Resource ID và namespace/account/project.
- Field đã thay đổi.
- Giá trị trước và sau.
- Timestamp của manual update.
- Actor hoặc service account thực hiện update.
- Controller/pipeline execution ID.
- Git commit hoặc configuration version được áp dụng.
- Resource version/ETag nếu có.
- Correlation ID hoặc operation ID.

Trong Kubernetes, managedFields có thể giúp xác định field manager đang quản lý một số field. Audit log có thể cho biết user hoặc service account gửi request. Trong cloud provider, activity log thường ghi principal và API operation. Với configuration management, cần đối chiếu agent run, job ID và revision của configuration.

Không nên suy luận actor chỉ từ tên user hiển thị trong portal. Một platform workflow có thể thực hiện API call bằng workload identity; audit cần liên kết request gốc với service account và operation ID.

## 10. Xác định vì sao manual change được thực hiện

Điều tra không chỉ hỏi ai thay đổi mà còn hỏi vì sao họ phải làm trực tiếp.

Các nguyên nhân phổ biến:

- IDP chưa có workflow cho nhu cầu đó.
- Golden path thiếu tùy chọn cấu hình cần thiết.
- Developer không biết repository hoặc owner của manifest.
- Approval process quá chậm trong incident.
- Runbook hướng dẫn thao tác trực tiếp nhưng không nhắc source of truth.
- Người vận hành không biết resource được GitOps quản lý.
- Quyền truy cập vào Git hoặc pipeline bị thiếu.
- Reconciler không công bố trạng thái hoặc lý do revert.
- Nhiều nguồn cùng quản lý một field.
- Configuration drift kéo dài mà không có alert.

Nếu chỉ cấm kubectl hoặc console mà không cung cấp đường thay đổi phù hợp, người dùng có thể tìm cách khác hoặc bỏ qua kiểm soát. Cần cải thiện self-service path và quy trình emergency change.

## 11. Quy trình xử lý incident khi thay đổi bị ghi đè

Khi sự cố xảy ra, ưu tiên khôi phục dịch vụ và tránh tạo thêm thay đổi xung đột.

Một quy trình:

1. Xác định service, resource, environment và tác động người dùng.
2. Thu thập audit log, controller event và cấu hình hiện tại.
3. Xác định nguồn có thẩm quyền và field owner.
4. Tạm dừng thao tác lặp lại đang bị ghi đè.
5. Đánh giá thay đổi mong muốn và rủi ro của nó.
6. Chọn emergency change path phù hợp.
7. Cập nhật source of truth hoặc dùng cơ chế override có kiểm soát.
8. Review/approve theo policy incident.
9. Cho reconciler áp trạng thái mới.
10. Xác minh live state và health sau reconcile.
11. Theo dõi để bảo đảm không bị revert lần nữa.
12. Ghi lại timeline, quyết định và action item.

Nếu dịch vụ đang outage, incident commander quyết định mitigation và điều phối owner. Không nên tắt toàn bộ reconciler theo phản xạ; việc đó có thể làm mất các sửa chữa bảo mật hoặc thay đổi hợp lệ khác.

## 12. Cập nhật source of truth theo đường thay đổi chuẩn

Đường thay đổi thông thường nên bắt đầu từ nguồn có thẩm quyền:

1. Xác định repository hoặc configuration definition sở hữu resource.
2. Tạo change theo quy trình review.
3. Thay đổi field cần thiết.
4. Chạy validation, policy check và plan/diff.
5. Review tác động và dependency.
6. Merge hoặc approve theo quyền.
7. Pipeline/controller áp cấu hình.
8. Kiểm tra observed state.
9. Cập nhật catalog/operation status nếu cần.
10. Ghi lại kết quả và liên kết change với resource.

Với GitOps, commit vào branch được quản lý và để controller sync. Với Terraform, thay đổi HCL/module/variable và thực hiện plan/apply qua pipeline. Với configuration management, cập nhật role/playbook/state repository và chạy job theo quy trình. Với Kubernetes operator, thay đổi custom resource hoặc cấu hình do operator sở hữu thay vì sửa child resource trực tiếp.

Đường chuẩn cần đủ nhanh cho các thay đổi thường gặp. Nếu thay đổi nhỏ phải qua nhiều bước thủ công, platform team nên cung cấp parameter hoặc workflow được kiểm soát.

## 13. Break-glass: thay đổi khẩn cấp có kiểm soát

Có những incident cần thay đổi trực tiếp vì đường chuẩn chưa sẵn sàng hoặc không thể truy cập. Break-glass là cơ chế khẩn cấp được phê duyệt để xử lý tình huống đó.

Một quy trình break-glass nên xác định:

- Ai được phép kích hoạt.
- Điều kiện sử dụng và severity.
- Phạm vi quyền tối thiểu và thời hạn.
- Cách ghi nhận lý do, actor và resource.
- Cách thông báo cho incident commander và owner.
- Cách ngăn reconciler đảo ngược trong thời gian cần thiết.
- Cách đưa thay đổi vào source of truth.
- Cách thu hồi quyền khẩn cấp.
- Cách kiểm tra sau incident.

Break-glass không nên là tài khoản admin dùng chung hoặc một ngoại lệ không có thời hạn. Quyền khẩn cấp cần cấp theo người/identity, scope và thời gian cụ thể, có audit đầy đủ.

## 14. Không tắt reconciler nếu chưa hiểu blast radius

Tắt GitOps controller, configuration agent hoặc policy controller có thể ngăn việc ghi đè tạm thời, nhưng cũng làm mất khả năng đưa các thay đổi hợp lệ về trạng thái mong muốn.

Trước khi pause hoặc suspend controller, cần biết:

- Controller quản lý resource nào?
- Có bao nhiêu service/team phụ thuộc?
- Có policy/security update nào đang chờ apply?
- Có controller khác quản lý cùng resource không?
- Việc dừng có làm mất health monitoring hoặc cleanup không?
- Có TTL và owner cho trạng thái pause không?
- Cách resume và xác minh drift sau đó là gì?

Nếu cần pause, chỉ pause đúng application/resource scope được phép, có incident owner và thời gian hết hạn. Không tắt controller ở cấp cluster hoặc organization nếu chỉ một deployment đang cần emergency change.

## 15. Dùng emergency overlay hoặc override có thời hạn

Một số hệ thống hỗ trợ overlay, patch hoặc override có thời hạn để xử lý thay đổi khẩn cấp mà không sửa ngay base configuration. Cách này cần được quản lý rõ.

Một override record nên có:

- Resource và field bị override.
- Giá trị mong muốn.
- Lý do và incident/change reference.
- Owner và approver.
- CreatedAt và expiresAt.
- Reconciliation behavior.
- Source-of-truth update task.
- Điều kiện xóa override.

Ví dụ cấu hình khái niệm:

~~~yaml
emergencyOverride:
  resource: deployment/orders-api
  field: spec.replicas
  value: 6
  reason: incident-capacity-mitigation
  owner: team-commerce-oncall
  approval: change-incident-482
  expiresAt: "2026-12-01T14:00:00Z"
  sourceUpdateRequired: true
~~~

Đây là ví dụ minh họa, không phải schema chuẩn của một công cụ cụ thể. Override cần được hỗ trợ bởi controller hoặc workflow; không nên tự tạo annotation tùy ý nếu reconciler không hiểu semantics đó.

## 16. Đưa thay đổi khẩn cấp trở lại Git hoặc IaC

Sau khi mitigation trực tiếp ổn định dịch vụ, cần đồng bộ thay đổi vào source of truth.

Các bước:

1. Export hoặc ghi lại live configuration sau mitigation.
2. So sánh với desired state hiện tại.
3. Chỉ chọn những field cần giữ lại.
4. Chuyển thay đổi thành commit hoặc IaC change.
5. Kiểm tra diff để tránh ghi nhận dữ liệu runtime không cần thiết.
6. Chạy policy, security và compatibility checks.
7. Review theo emergency change process.
8. Merge/apply.
9. Để reconciler áp lại từ nguồn đã cập nhật.
10. Xác minh observed state khớp desired state.
11. Đóng override hoặc pause.
12. Ghi link giữa incident, commit, operation và resource.

Không nên copy toàn bộ live YAML hoặc provider export vào repository mà không xem xét. Output có thể chứa field động, credential reference, status hoặc giá trị do controller quản lý. Chỉ đưa vào source of truth những field thuộc ownership của manifest.

## 17. Quản lý field ownership giữa nhiều controller

Một resource có thể được nhiều controller hoặc automation quản lý. Cần tránh tình trạng hai hệ thống cùng ghi một field với desired value khác nhau.

Ví dụ:

- GitOps quản lý replica count.
- HPA cũng muốn điều chỉnh replica.
- Một deployment tool khác patch image.
- Operator quản lý một số field trong resource con.
- Platform workflow cập nhật annotation hoặc label.

Cần phân định field ownership:

| Field/nhóm field | Owner có thể phù hợp |
|---|---|
| Application image/version | Release pipeline hoặc GitOps |
| Static resource requests/limits | Workload manifest owner |
| Dynamic replica count | HPA/autoscaler khi được cấu hình |
| Application labels/annotations | Platform convention hoặc service owner theo schema |
| Runtime status | Kubernetes/controller |
| Cloud resource identity | Provider/controller |
| Secret value | Secret manager; workload chỉ tham chiếu |
| Service metadata | Service catalog owner theo field-level contract |

Kubernetes server-side apply có cơ chế field manager để theo dõi ownership của field. Khi nhiều manager cùng áp dụng một field, có thể phát sinh conflict hoặc force ownership transfer. Không nên dùng force apply như cách xử lý mặc định; cần xác định manager đúng và lý do chuyển quyền.

## 18. Phân biệt source of truth theo từng loại tài nguyên

Không phải mọi dữ liệu đều nên được lưu trong cùng một repository.

Ví dụ:

- IaC repository có thể là nguồn cho cloud network và managed database.
- GitOps repository có thể là nguồn cho Kubernetes workload.
- Secret manager là nguồn có thẩm quyền cho secret value.
- Service catalog là nguồn cho owner và business metadata.
- Identity provider là nguồn cho group membership.
- Database migration repository là nguồn cho schema evolution.
- Provider inventory là nguồn cho observed resource identifiers.

Một resource có thể có nhiều nguồn cho các field khác nhau. Cần xác định ownership ở mức field hoặc domain, không chỉ gắn một source of truth cho toàn bộ object.

Nếu IDP hiển thị owner từ catalog nhưng người dùng sửa tag trên cloud console, hai nguồn có thể khác nhau. Cần xác định field nào authoritative và liệu tag có phải mirror của catalog hay ngược lại.

## 19. Cảnh báo drift trước khi reconciler sửa

Drift detection có thể tạo cơ hội phát hiện thay đổi ngoài quy trình trước khi bị revert.

Một quy trình hữu ích:

- Thu thập desired và observed state.
- Chuẩn hóa field được quản lý.
- Xác định actor hoặc nguồn thay đổi nếu có.
- Phân loại drift là expected, approved, emergency hay unauthorized.
- Tạo alert/finding theo severity.
- Gửi tới owner của resource và controller.
- Cho phép owner cập nhật source of truth hoặc xác nhận thay đổi cần revert.
- Theo dõi đến khi drift được giải quyết.

Với GitOps, có thể dùng trạng thái OutOfSync và diff. Với Terraform, scheduled plan có thể phát hiện drift; plan cần được review trước khi apply. Với configuration management, agent report có thể cho biết cấu hình bị thay đổi hoặc không hội tụ.

Không phải mọi drift đều cần page on-call. Thay đổi metadata không quan trọng có thể là informational; thay đổi IAM, network exposure hoặc encryption cần mức ưu tiên cao hơn.

## 20. Thiết kế IDP để developer thay đổi đúng đường

IDP cần cung cấp một đường thay đổi thuận tiện để người dùng không phải mở console hoặc chỉnh trực tiếp cluster.

Các capability có thể gồm:

- Form/API thay đổi resource profile có validation.
- Workflow tăng/giảm capacity có quota check.
- Request thay đổi network policy có approval.
- Secret rotation workflow tích hợp secret manager.
- Template và module IaC có version.
- Pull request được tạo tự động với diff và policy result.
- Preview plan trước khi apply.
- Operation status và audit link.
- Rollback hoặc forward-fix procedure.

Ví dụ, thay vì cho developer chạy kubectl scale, portal có thể cung cấp action “Tăng capacity tạm thời” với thời hạn, lý do và owner. Workflow cập nhật desired state hoặc tạo autoscaling override được quản lý. Khi hết hạn, override được thu hồi và trạng thái được xác minh.

Self-service không có nghĩa mọi người được sửa mọi field. Nó cung cấp những thay đổi được phê duyệt, có contract và giới hạn theo role.

## 21. Phân biệt thay đổi cấu hình với thao tác vận hành tức thời

Một số hành động không nên được biểu diễn như cấu hình dài hạn:

- Restart pod để xử lý process lỗi.
- Drain node trước maintenance.
- Cordon node khi điều tra.
- Scale tạm thời trong incident.
- Failover database theo runbook.
- Revoke credential khẩn cấp.
- Disable traffic tới một endpoint.

Các hành động này có thể là operational action có thời hạn hoặc state transition, không phải desired configuration vĩnh viễn. IDP cần phân biệt action được phép thực hiện trực tiếp với configuration change cần cập nhật source of truth.

Ví dụ, restart pod có thể được controller thực hiện mà không làm thay đổi manifest. Nhưng thay đổi replica count hoặc image tag là thay đổi cấu hình cần đi qua nguồn quản lý. Ranh giới phụ thuộc kiến trúc và ownership của từng field.

## 22. Khôi phục khi thay đổi bị ghi đè nhiều lần

Nếu manual change đã bị revert nhiều lần, cần dừng chu kỳ và khôi phục theo thứ tự:

1. Chỉ định incident owner.
2. Xác định controller đang ghi đè.
3. Xác định desired value và lý do cần thay đổi.
4. Tạm dừng thao tác trực tiếp lặp lại.
5. Cập nhật desired state hoặc dùng override được hỗ trợ.
6. Xác minh policy và approval.
7. Reconcile một lần có kiểm soát.
8. Kiểm tra observed state và service health.
9. Theo dõi ít nhất một chu kỳ reconciliation.
10. Thu hồi override hoặc quyền khẩn cấp.
11. Ghi lại nguyên nhân và bổ sung runbook.

Nếu cấu hình cũ đang gây outage, có thể cần ưu tiên mitigation. Nhưng mitigation phải có người chịu trách nhiệm, thời hạn và bước đồng bộ source of truth. Không để trạng thái khẩn cấp trở thành cấu hình không được quản lý.

## 23. Kiểm thử reconciliation trước khi rollout

Thay đổi IDP hoặc controller cần được kiểm thử để tránh tạo vòng lặp ghi đè.

Các test nên gồm:

- Manual drift trên field được quản lý và xác nhận controller revert đúng.
- Thay đổi qua source of truth và xác nhận controller giữ giá trị mới.
- Thay đổi field do controller khác sở hữu và xác nhận không bị tranh chấp.
- Simulate controller outage rồi resume.
- Test Git revert/rollback.
- Test IaC plan khi live state khác code.
- Test override có TTL và expiration.
- Test conflict giữa field managers.
- Test audit actor và correlation.
- Test notification cho owner khi drift xuất hiện.
- Test policy ngăn thay đổi trái quyền.
- Test recovery sau khi source of truth được cập nhật.

Cần kiểm tra cả behavior khi controller không hoạt động. Một thay đổi có thể được giữ tạm thời khi controller outage rồi bị revert ngay khi controller phục hồi; đây là kịch bản quan trọng trong incident drill.

## 24. Runbook cho thay đổi trực tiếp và GitOps reconciliation

Runbook nên giúp on-call xử lý mà không phải tự khám phá source of truth giữa incident.

Một runbook cần có:

- Cách nhận diện resource được quản lý bởi controller nào.
- Cách tìm repository và owner.
- Cách đọc diff desired/observed.
- Cách xem controller event và audit log.
- Cách xác định field ownership.
- Đường emergency change và điều kiện break-glass.
- Cách cập nhật Git/IaC.
- Cách pause/resume controller nếu được phép.
- Cách xác minh reconcile và health.
- Cách thu hồi quyền khẩn cấp.
- Contact/escalation theo integration.
- Các thao tác không được thực hiện.

Runbook phải được kiểm tra định kỳ. Nếu hướng dẫn vẫn khuyên sửa trực tiếp nhưng không nói cách cập nhật source of truth, nó có thể là nguyên nhân duy trì anti-pattern.

## 25. Vai trò của các nhóm trong xử lý sự cố

Một incident liên quan manual drift có thể cần nhiều owner:

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Xác định tác động ứng dụng và giá trị cấu hình cần thiết |
| GitOps/config owner | Xác định desired state, controller và reconciliation behavior |
| Infrastructure owner | Xác minh provider resource, network, quota và audit |
| Platform capability owner | Cung cấp workflow thay đổi, operation state và thông tin developer |
| Security/control owner | Đánh giá quyền khẩn cấp, policy và exception |
| Incident commander | Điều phối mitigation, truyền thông và quyết định escalation |

Người thực hiện manual change cần cung cấp lý do, thời điểm và resource đã sửa. Owner của controller cần giải thích vì sao thay đổi bị revert. Service owner cần xác nhận trạng thái mong muốn. Một người điều phối phải bảo đảm thay đổi được đưa về source of truth trước khi đóng incident.

## 26. Những sai lầm cần tránh

- **Lặp lại manual change:** controller tiếp tục revert và tạo vòng lặp.
- **Tắt toàn bộ reconciler:** có thể làm mất security update và thay đổi hợp lệ khác.
- **Không xác định source of truth:** sửa sai repository hoặc sai layer.
- **Coi mọi drift là lỗi:** field có thể do autoscaler hoặc controller khác sở hữu.
- **Bỏ qua audit trail:** không biết actor hoặc automation nào ghi đè.
- **Force field ownership tùy tiện:** tạo conflict hoặc giành quyền field của controller khác.
- **Copy toàn bộ live manifest vào Git:** có thể đưa field động hoặc dữ liệu nhạy cảm vào nguồn cấu hình.
- **Dùng admin credential chung cho break-glass:** thiếu attribution và blast-radius control.
- **Không có expiry cho override:** cấu hình khẩn cấp tồn tại vô thời hạn.
- **Chỉ sửa Git mà không kiểm tra live state:** apply có thể thất bại hoặc bị controller khác ghi đè.
- **Không kiểm thử resume:** drift tích tụ trong lúc controller dừng và bùng phát khi chạy lại.
- **Không cập nhật runbook:** on-call tiếp tục đi theo đường thao tác gây sự cố.

## 27. Tiêu chí phòng ngừa incident do reconciliation ghi đè

Một IDP và operating model tốt nên đáp ứng:

- Mỗi resource/field có source of truth và owner rõ.
- Catalog hoặc inventory cho biết controller quản lý resource.
- Desired state và observed state có thể xem và so sánh.
- Drift được phân loại theo field ownership và severity.
- Developer có self-service workflow cho thay đổi phổ biến.
- Emergency change có identity, scope, approval và audit.
- Override có thời hạn và task đồng bộ source of truth.
- GitOps/configuration management có alert và runbook.
- Controller không tranh chấp field với autoscaler/operator khác.
- IaC plan/apply được review và có pipeline rõ.
- Side effect có operation ID, correlation và evidence.
- Rollback/reconcile được kiểm tra trong môi trường an toàn.
- Incident review chuyển bài học thành thay đổi workflow, policy hoặc documentation.

## 28. Checklist xử lý nhanh cho on-call

Khi một thay đổi trực tiếp bị ghi đè, hãy xác nhận:

- Resource nào bị thay đổi?
- Field nào quay về giá trị cũ?
- Ai hoặc controller nào thực hiện lần update sau?
- Source of truth nằm ở repository hoặc hệ thống nào?
- Field đó thuộc ownership của controller nào?
- Thay đổi mới có được phê duyệt không?
- Có thể cập nhật source of truth ngay không?
- Nếu cần break-glass, scope và expiry là gì?
- Reconciler có thể tiếp tục mà không gây tác động ngoài dự kiến không?
- Live state sau reconcile có đáp ứng mục tiêu vận hành không?
- Override và quyền khẩn cấp đã được thu hồi chưa?
- Runbook, audit và incident record đã được cập nhật chưa?

## 29. Tiêu chí của một thay đổi bền vững

Một thay đổi được xem là hoàn tất khi:

- Giá trị mong muốn và lý do thay đổi đã được xác nhận.
- Đúng source of truth đã được cập nhật.
- Policy, review và approval phù hợp đã hoàn tất.
- Reconciler đã áp dụng desired state mới.
- Observed state khớp với cấu hình có thẩm quyền.
- Service health và các dependency đã được xác minh.
- Không còn controller nào ghi đè field do owner khác quản lý.
- Override hoặc break-glass access đã hết hạn/được thu hồi.
- Audit liên kết được người yêu cầu, người phê duyệt, commit và resource.
- Runbook và tài liệu được cập nhật nếu quy trình đã thay đổi.

Khi thay đổi trực tiếp bị công cụ quản lý cấu hình hoặc GitOps ghi đè, vấn đề cốt lõi là sự không thống nhất giữa hành động vận hành và nguồn có thẩm quyền. IDP cần làm rõ resource và field thuộc owner nào, cung cấp workflow để thay đổi desired state, và hỗ trợ break-glass có thời hạn cho incident. Khi mọi thay đổi được đưa về đúng source of truth, reconciler trở thành cơ chế duy trì trạng thái đáng tin cậy thay vì một hệ thống liên tục đảo ngược nỗ lực khắc phục của người vận hành.

