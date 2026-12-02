# Tách state hoặc giai đoạn thực thi theo ranh giới vòng đời hợp lý

Khi quản lý Kubernetes bằng Terraform, một root module có thể chứa nhiều loại tài nguyên: network và IAM nền tảng, cluster, node pool, namespace, policy, Helm release, CRD và workload. Đặt tất cả vào một state giúp tham chiếu trực tiếp và triển khai trong một dependency graph, nhưng cũng khiến thay đổi ở một phần có thể khóa, lập plan hoặc ảnh hưởng tới toàn bộ state. Chia nhỏ quá mức lại làm tăng số hợp đồng phụ thuộc, pipeline và thao tác vận hành cần điều phối.

Thiết kế tốt bắt đầu từ ranh giới vòng đời: tài nguyên nào được tạo, thay đổi, bàn giao và hủy cùng nhau; nhóm nào chịu trách nhiệm; thành phần nào cần quyền truy cập hoặc nhịp triển khai riêng. Từ đó quyết định nên giữ chung một state, tách thành nhiều state độc lập hay chỉ chia pipeline thành các giai đoạn kiểm tra và phê duyệt.

State là đơn vị lưu mapping giữa cấu hình và resource thực tế, đồng thời là phạm vi locking và thao tác plan/apply. Giai đoạn thực thi là bước trong quy trình triển khai. Hai khái niệm có liên quan nhưng không đồng nghĩa: chia stage trong CI không tự tạo ra state boundary; chia state thì tạo ra các đơn vị quản lý độc lập cần có hợp đồng và thứ tự triển khai rõ ràng.

## 1. Phân biệt state boundary và execution stage

| Khái niệm | Ý nghĩa | Tác động chính |
|---|---|---|
| Một Terraform state | Một tập resource được quản lý cùng root module/backend state | Cùng phạm vi plan, state lock, quyền truy cập và lifecycle operation |
| Nhiều Terraform state | Các tập resource được quản lý độc lập, thường bởi các root module/backend key riêng | Có thể triển khai, phân quyền, khóa và phục hồi độc lập |
| Execution stage | Một bước trong pipeline như validate, plan, policy, approve, apply hoặc smoke test | Điều khiển thứ tự và điều kiện cho phép pipeline đi tiếp |
| Lifecycle phase | Giai đoạn vận hành của hệ thống như foundation, cluster, platform services và workloads | Xác định thành phần nào cần tồn tại trước/sau thành phần khác |

Ví dụ, pipeline có thể có stage validate, plan, approve và apply nhưng vẫn dùng một state duy nhất. Ngược lại, một hệ thống có thể có ba state riêng cho network, cluster và workload, mỗi state có pipeline plan/apply riêng.

Không nên gọi một job apply-platform là một state riêng nếu job đó vẫn thao tác cùng backend key và cùng root module. Cũng không nên coi nhiều Terraform workspace trong cùng backend mặc nhiên là ranh giới bảo mật hoặc quyền sở hữu độc lập.

## 2. Chọn ranh giới theo vòng đời

Một ranh giới tốt gom những resource có xu hướng cùng thay đổi và cùng tồn tại. Các câu hỏi cần đặt ra:

- Những resource nào được tạo và hủy trong cùng một lần thay đổi?
- Thành phần nào có vòng đời dài hơn workload sử dụng nó?
- Team nào sở hữu cấu hình, quyền cloud và xử lý sự cố?
- Thành phần nào cần quyền truy cập khác nhau?
- Resource nào cần được triển khai trước để provider hoặc API phụ thuộc sẵn sàng?
- Thành phần nào có thể thay đổi thường xuyên mà không cần sửa phần nền?
- Nếu apply thất bại, phạm vi nào cần phục hồi hoặc điều tra?

Ví dụ trong một nền tảng Kubernetes, VPC/VNet và IAM có thể tồn tại qua nhiều cluster; cluster có thể tồn tại qua nhiều phiên bản workload; namespace và Helm release thay đổi theo ứng dụng. Những nhóm này có vòng đời, owner và nhịp thay đổi khác nhau, vì vậy thường phù hợp với các ranh giới quản lý riêng.

## 3. Lợi ích của việc tách state đúng chỗ

Tách state có thể mang lại:

- **Blast radius nhỏ hơn:** một plan/apply chỉ tác động tới nhóm resource thuộc state đó.
- **Lock contention thấp hơn:** pipeline của network không phải chờ state lock của workload nếu hai state độc lập.
- **Quyền truy cập rõ hơn:** team platform có thể quản lý cluster; team ứng dụng chỉ được quản lý workload state.
- **Lifecycle độc lập:** có thể nâng cấp hoặc thay workload mà không lập plan cho toàn bộ foundation.
- **Khôi phục tập trung:** lỗi trong state workload ít ảnh hưởng tới thao tác quản lý network.
- **Nhịp triển khai phù hợp:** thành phần nền tảng ổn định không phải chạy lại cùng nhịp với ứng dụng.
- **Ownership rõ ràng:** mỗi state có owner, backend key, quy trình phê duyệt và runbook riêng.

Tuy vậy, mỗi state mới cũng tạo thêm backend configuration, quyền truy cập, pipeline, output contract, monitoring và quy trình migration. Chỉ tách khi lợi ích về lifecycle, ownership, bảo mật hoặc vận hành lớn hơn chi phí điều phối.

## 4. Khi nào nên giữ chung một state?

Giữ resource trong cùng state thường hợp lý khi:

- Chúng luôn được triển khai và hủy cùng nhau.
- Một nhóm sở hữu toàn bộ resource và cùng một bộ quyền.
- Dependency giữa chúng dày đặc và cần tham chiếu trực tiếp.
- Thay đổi thường xuyên diễn ra cùng một đợt.
- Tổng quy mô và thời gian plan/apply vẫn nằm trong giới hạn vận hành.
- Không cần tách blast radius hoặc lịch bảo trì.

Ví dụ, một module nhỏ tạo một namespace, service account, role binding và vài policy chỉ phục vụ một ứng dụng có thể được quản lý cùng state. Việc tách từng resource thành state riêng sẽ khiến pipeline phải điều phối nhiều hợp đồng mà không đem lại lợi ích tương xứng.

Một state chung cũng phù hợp khi các resource cần được đánh giá như một thay đổi thống nhất. Terraform có thể lập dependency graph giữa chúng và tính toán plan trong cùng một operation.

## 5. Dấu hiệu nên cân nhắc tách state

| Dấu hiệu | Vì sao nên xem xét tách |
|---|---|
| Resource có vòng đời khác nhau | Tránh xóa cluster khi chỉ cần thay workload |
| Nhiều team sở hữu khác nhau | Phân quyền và trách nhiệm độc lập |
| Quyền cloud khác nhau | Giảm phạm vi credential của pipeline |
| Apply thường xuyên bị lock contention | Tách các nhóm không cần ghi cùng state |
| Plan quá lớn hoặc chậm | Giảm phạm vi tính toán và review |
| Thành phần nền tảng hiếm đổi, workload đổi liên tục | Tránh chạy lại phần ổn định theo mỗi release |
| Cần nâng cấp/destroy theo thứ tự riêng | Thể hiện lifecycle dependency rõ hơn |
| Khôi phục cần blast radius nhỏ | Giới hạn state cần điều tra và phục hồi |

Không dùng số lượng resource làm tiêu chí duy nhất. Một state có nhiều resource nhưng ít thay đổi và cùng owner có thể vận hành tốt; một state nhỏ nhưng chứa resource có quyền hoặc vòng đời khác nhau vẫn có thể cần tách.

## 6. Mô hình state phổ biến cho Kubernetes

Một cách chia theo vòng đời có thể là:

~~~text
00-foundation state
  VPC/VNet, subnet, routing, IAM, KMS, shared DNS
          |
          v
10-cluster state
  Managed Kubernetes cluster, node pools, cluster identity
          |
          v
20-platform state
  Namespaces nền tảng, CRDs, ingress, storage classes,
  policy controllers, metrics/logging agents
          |
          v
30-workloads state
  Application namespaces, Helm releases, Deployments,
  Services, ConfigMaps và workload policies
~~~

Đây là ví dụ phân chia, không phải cấu trúc bắt buộc cho mọi tổ chức. Một số nền tảng có thể quản lý node pool cùng cluster; nơi khác tách node pool theo autoscaling hoặc ownership. Một số CRD cần được cài trước custom resource; có thể cần hai giai đoạn platform riêng để provider nhận biết schema mới.

Điểm cần giữ là cluster phải tồn tại và endpoint/credentials phải sẵn sàng trước khi provider Kubernetes hoặc Helm quản lý resource bên trong cluster. Khi hủy, workload và thành phần phụ thuộc trong cluster phải được dọn trước khi xóa cluster.

## 7. Cấu trúc thư mục theo root module và state

Có thể tổ chức repository theo các root module độc lập:

~~~text
terraform/
  environments/
    production/
      foundation/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
      cluster/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
      platform/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
      workloads/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
  modules/
    network/
    kubernetes-cluster/
    platform-addons/
    application/
~~~

Thư mục modules chứa module tái sử dụng; các thư mục trong environments là root module được khởi tạo và quản lý state riêng. Mỗi root module có backend key hoặc state identity riêng, input contract và pipeline riêng.

Không đặt cùng một resource address trong hai root module với ý định cả hai cùng quản lý nó. Một resource nên có một owner Terraform rõ ràng tại một thời điểm.

## 8. Dùng backend key riêng cho từng state

Với backend hỗ trợ key/path riêng, mỗi root module cần trỏ tới state identity riêng. Ví dụ cấu hình backend có thể dùng partial configuration:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Pipeline khởi tạo backend với file cấu hình riêng:

~~~bash
terraform init -backend-config=backend-production.hcl
~~~

File backend config có thể chứa bucket, key, region, role hoặc các tham số backend khác tùy provider. Ví dụ key nên thể hiện environment và root module:

~~~text
production/foundation/terraform.tfstate
production/cluster/terraform.tfstate
production/platform/terraform.tfstate
production/workloads/terraform.tfstate
~~~

Các giá trị trên chỉ là tên key minh họa. Backend thực tế cần bật locking/versioning theo khả năng dịch vụ, mã hóa, quyền truy cập tối thiểu và backup phù hợp. Không lưu credential backend dài hạn trong repository.

Workspace có thể hữu ích để phân biệt instance của cùng một cấu hình, nhưng không tự động tạo ranh giới IAM, retention hoặc lifecycle. Khi cần ownership và bảo mật độc lập, backend key hoặc backend riêng thường thể hiện ý định rõ hơn.

## 9. Thiết kế hợp đồng giữa các state

Khi tách state, tham chiếu trực tiếp giữa resource không còn khả dụng như trong cùng root module. State phía trước cần xuất ra một giao diện ổn định, ví dụ:

- VPC ID hoặc subnet IDs.
- Cluster name, endpoint và CA data.
- OIDC provider identity hoặc role ARN.
- DNS zone ID hoặc service endpoint.
- Tên secret/configuration object chứa thông tin kết nối.

Hợp đồng nên có tên output ổn định, kiểu dữ liệu rõ, mô tả, versioning và owner. Chỉ xuất dữ liệu cần thiết cho consumer; không xuất secret nếu có thể tham chiếu secret qua secret manager.

Ví dụ output của state cluster:

~~~hcl
output "cluster_name" {
  value       = aws_eks_cluster.main.name
  description = "Tên cluster Kubernetes của environment"
}

output "cluster_endpoint" {
  value       = aws_eks_cluster.main.endpoint
  description = "API endpoint của cluster"
}
~~~

State consumer cần biết hợp đồng đó thuộc environment và cluster nào. Không lấy output từ workspace hoặc backend key mặc định nếu pipeline có thể đang trỏ nhầm môi trường.

## 10. Tham chiếu terraform_remote_state và giới hạn bảo mật

Có thể dùng data source terraform_remote_state để đọc output của state khác:

~~~hcl
data "terraform_remote_state" "cluster" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "production/cluster/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
~~~

Consumer có thể tham chiếu output:

~~~hcl
locals {
  cluster_name = data.terraform_remote_state.cluster.outputs.cluster_name
}
~~~

Lưu ý bảo mật: để đọc outputs, consumer thường cần quyền đọc toàn bộ state snapshot trong backend, không chỉ riêng các output được tham chiếu. Nếu state chứa dữ liệu nhạy cảm hoặc team consumer không được phép đọc toàn bộ state, hãy công bố contract qua Parameter Store, secret/configuration manager, service catalog hoặc API có quyền truy cập hẹp hơn.

Remote state cũng tạo dependency vận hành: state producer phải được tạo trước và output phải tương thích. Khi producer đổi tên hoặc xóa output, consumer có thể không plan được. Quản lý output như API contract và thay đổi theo quy trình tương thích.

## 11. Tránh phụ thuộc vòng và coupling ngầm

Một state không nên cần output của state khác trong khi state kia lại cần output ngược lại. Ví dụ, cluster state cần subnet ID từ foundation, nhưng foundation state lại tham chiếu endpoint do cluster tạo để cấu hình network policy. Đây là dependency cycle ở cấp pipeline dù Terraform không nhìn thấy một graph duy nhất.

Giải pháp:

- Đưa giá trị nền tảng vào state producer có vòng đời dài hơn.
- Tách cấu hình consumer thành giai đoạn chạy sau producer.
- Dùng contract một chiều khi có thể.
- Đưa shared value vào configuration registry hoặc input được quản lý riêng.
- Tránh đọc ngược output của workload để quyết định cấu hình foundation.

Nếu có phụ thuộc hai chiều thực sự, xem xét gộp resource liên quan vào cùng state hoặc thiết kế lại interface. Không tạo pipeline retry vòng quanh dependency cycle.

## 12. Phân biệt chia state với chia giai đoạn pipeline

Có ba cách tổ chức thường gặp:

| Cách làm | Khi phù hợp | Giới hạn |
|---|---|---|
| Một state, nhiều gate trong pipeline | Cần validation, policy, review và approval riêng | Terraform vẫn plan/apply cả root module |
| Một state, nhiều lần apply theo thay đổi cấu hình đã kiểm soát | Cần rollout theo bước nhưng resource vẫn thuộc cùng owner/lifecycle | Mỗi lần tạo plan mới; phải review và approval lại |
| Nhiều root module/state theo lifecycle | Cần ownership, quyền, lock và lifecycle độc lập | Phải điều phối dependency và contract giữa state |

Một pipeline có thể có stage foundation, cluster, platform và workloads, nhưng nếu mỗi stage thao tác root module/state riêng thì đó vừa là execution sequencing vừa là state boundary. Nếu tất cả stage thao tác cùng root module/state, cần xác định rõ vì sao không thể dùng một plan/apply duy nhất.

## 13. Terraform dependency graph không phải pipeline orchestrator

Trong cùng một root module, Terraform tự xây dựng dependency graph và thực thi các thao tác theo thứ tự cần thiết, có thể song song các resource độc lập. Tham chiếu thuộc tính tạo dependency ngầm; depends_on dùng khi có dependency thực sự mà tham chiếu không biểu đạt được.

Không cần chia pipeline thành một job cho từng resource chỉ để kiểm soát thứ tự. Điều đó thường làm mất lợi ích của graph và khiến người vận hành tự duy trì thứ tự bằng tay.

Khi tách root module/state, Terraform không nhìn thấy graph xuyên qua các state. Pipeline phải điều phối producer trước consumer và lưu metadata về version/output đã dùng.

## 14. Không dùng -target như cơ chế stage thông thường

terraform apply -target=... có thể hữu ích trong một số tình huống phục hồi hoặc xử lý đặc biệt, nhưng không phải công cụ mặc định để chia một root module thành nhiều giai đoạn triển khai.

Targeted plan có thể bỏ qua thay đổi khác trong cùng state, làm người review không thấy toàn bộ kết quả cấu hình và khiến trạng thái cuối cùng khó giải thích. Nếu thường xuyên cần target một nhóm resource, hãy xem xét:

- Resource có vòng đời và ownership độc lập để tách thành root module/state không?
- Có thể dùng module boundary và pipeline gate nhưng vẫn apply toàn root module không?
- Có thể biểu diễn rollout bằng biến cấu hình hoặc release step rõ ràng không?
- Có đang dùng target để che một dependency hoặc thiết kế state chưa phù hợp không?

Nếu bắt buộc dùng target cho recovery, ghi rõ lý do, resource address, phạm vi bị bỏ qua, plan output và bước chạy plan đầy đủ sau đó.

## 15. Thứ tự triển khai giữa các state

Khi các state có dependency, cần có thứ tự orchestration rõ ràng:

1. Foundation: network, IAM, encryption key và shared services.
2. Cluster: control plane, node pool, identity và endpoint.
3. Platform: CRD, controller, ingress, storage class và observability agent.
4. Workloads: namespace ứng dụng, Helm release và application resources.

Pipeline consumer chỉ bắt đầu khi producer apply thành công và readiness check đạt. Việc resource tồn tại trong state producer không đảm bảo API hoặc dịch vụ đã sẵn sàng; cần kiểm tra trạng thái control plane và endpoint trước khi chạy provider consumer.

Lưu commit SHA, state version hoặc run ID của producer mà consumer đã sử dụng. Điều này giúp điều tra khi output thay đổi hoặc pipeline consumer chạy lại sau một lần nâng cấp cluster.

## 16. Thứ tự hủy phải ngược với dependency

Khi teardown, hủy consumer trước producer:

1. Workloads và Helm releases.
2. Custom resources phụ thuộc CRD.
3. Platform controllers, ingress, storage add-ons và policy agents.
4. Namespace hoặc thành phần cluster-level còn lại.
5. Cluster và node pools.
6. Network, IAM và shared foundation chỉ khi không còn consumer khác.

Thứ tự thực tế cần dựa trên resource graph và yêu cầu của từng add-on. Không xóa cluster trước khi state workload đã dọn xong; nếu cluster API không còn, Kubernetes/Helm provider có thể không kết nối được để destroy resource bên trong.

Shared foundation có thể phục vụ nhiều cluster. Chỉ hủy khi đã kiểm kê consumer ở mọi environment và owner xác nhận không còn sử dụng.

## 17. CRD và custom resource có thể cần hai giai đoạn

Trong Kubernetes, CRD đăng ký một API schema mới. Một số provider hoặc tool cần API discovery/schema sẵn sàng trước khi tạo custom resource theo loại mới. Nếu cài CRD và custom resource trong cùng một lần apply, thứ tự dependency có thể chưa đủ để provider refresh schema đúng lúc.

Một quy trình thường dùng:

1. Cài CRD hoặc Helm chart cung cấp CRD.
2. Chờ API server nhận diện resource type mới.
3. Kiểm tra discovery endpoint hoặc readiness condition.
4. Tạo custom resource trong giai đoạn tiếp theo.

Có thể đặt hai giai đoạn trong cùng state nếu pipeline tạo hai plan/apply có kiểm soát và cấu hình từng bước rõ ràng; nếu lifecycle và ownership độc lập, tách root module/state. Không giả định depends_on luôn giải quyết được vấn đề schema discovery ở provider.

## 18. Chọn ranh giới theo ownership và quyền truy cập

State boundary là một cơ hội để phân quyền:

| State | Owner điển hình | Quyền thường cần |
|---|---|---|
| Foundation | Cloud/platform team | Network, IAM, KMS và shared services |
| Cluster | Kubernetes/platform team | Managed cluster, node pool và cluster identity |
| Platform add-ons | Platform operations | Kubernetes API, Helm và namespace nền tảng |
| Workloads | Application team | Namespace và tài nguyên ứng dụng được cấp phạm vi |

Không phải team nào cũng cần quyền đọc/ghi toàn bộ state. Dùng backend IAM, role theo environment, workload identity và quyền Kubernetes RBAC tương ứng. Plan runner và apply runner có thể có quyền khác nhau.

Nếu dùng remote state, nhớ rằng quyền đọc output có thể kéo theo quyền đọc state snapshot. Với ranh giới bảo mật nghiêm ngặt, công bố endpoint hoặc identifier qua một hệ thống contract có quyền hẹp.

## 19. Tách state không loại bỏ trách nhiệm quản lý dependency

Khi gộp chung state, Terraform có thể tạo dependency từ tham chiếu trực tiếp. Khi tách, pipeline và contract phải chịu trách nhiệm:

- Producer phải chạy trước consumer.
- Output phải được version và giữ tương thích.
- Consumer phải xác minh environment và resource identity.
- Khi producer thay đổi output, cần đánh giá ảnh hưởng consumer.
- Khi producer bị rollback hoặc destroy, cần dừng consumer.
- Pipeline cần xử lý trường hợp producer apply thành công nhưng consumer thất bại.

Không để consumer đọc một output không được version hoặc không biết nó đến từ run nào. Có thể lưu state version, pipeline run ID và commit SHA trong deployment metadata.

## 20. Xử lý lỗi khi triển khai nhiều state

Một chuỗi nhiều state không có transaction toàn cục. Foundation có thể apply thành công, cluster apply thành công, nhưng platform add-ons thất bại. Khi đó không tự động destroy foundation và cluster để rollback toàn bộ.

Runbook nên:

1. Dừng các consumer stage phụ thuộc vào thành phần đang lỗi.
2. Xác định state nào đã apply thành công và state version hiện tại.
3. Giữ nguyên các producer ổn định nếu chúng vẫn cần cho hệ thống.
4. Điều tra state và resource của stage thất bại.
5. Tạo plan mới trong đúng root module sau khi khôi phục.
6. Kiểm tra contract/output từ producer.
7. Chạy lại policy, review và approval cho plan mới.
8. Tiếp tục từ stage lỗi khi dependency đã sẵn sàng.

Nếu cần rollback, thực hiện rollback có chủ đích theo từng state và dependency. Destroy một state producer có thể khiến consumer không còn hoạt động hoặc không thể cleanup.

## 21. Di chuyển resource từ một state sang state khác

Tách state hiện hữu cần được xem như một lần migration, không phải chỉ di chuyển file HCL. Quy trình cần kiểm soát:

1. Xác định resource address, resource ID và state source/destination.
2. Dừng pipeline và thao tác thủ công có thể ghi vào cả hai state.
3. Sao lưu/version snapshot cả hai state.
4. Chuẩn bị destination configuration và import mapping.
5. Import resource vào destination state bằng quy trình được hỗ trợ, ví dụ import block.
6. Xác minh destination state quản lý đúng resource ID và plan không đề xuất tạo/xóa ngoài ý muốn.
7. Gỡ mapping resource khỏi source state bằng thao tác state được hỗ trợ sau khi destination đã được xác minh.
8. Chạy plan riêng cho cả source và destination; xác nhận không có cloud deletion ngoài dự kiến.
9. Ghi lại thời điểm chuyển owner và mở lại pipeline theo thứ tự.

Ví dụ import block trong destination:

~~~hcl
import {
  to = aws_security_group.application
  id = "sg-0123456789abcdef0"
}
~~~

ID trong ví dụ chỉ minh họa. Dùng import identifier chính thức của provider và resource thực tế. Trong giai đoạn migration, không cho hai pipeline apply đồng thời lên hai state. terraform state rm chỉ bỏ mapping khỏi source state, không xóa resource trên cloud; phải hiểu rõ điều này trước khi thao tác.

## 22. Quản lý output contract và thay đổi tương thích

Output giữa state nên được xem như API:

- Dùng tên ổn định, mô tả rõ ý nghĩa.
- Ưu tiên output ID/endpoint cần thiết thay vì toàn bộ object lớn.
- Không đổi tên hoặc xóa output khi consumer chưa được cập nhật.
- Có thể thêm output mới trước, migrate consumer, rồi mới loại output cũ.
- Ghi rõ environment, region và owner của contract.
- Không xuất secret; tham chiếu secret manager khi cần.

Khi đổi loại resource hoặc cluster, có thể output name giữ nguyên nhưng giá trị thay đổi. Consumer cần được kiểm tra lại endpoint, CA, role và identity để tránh kết nối tới sai cluster.

## 23. CI/CD cho từng state

Mỗi root module có thể có pipeline:

~~~text
Detect changed root module
          |
          v
Format / validate / tests
          |
          v
Init exact backend and workspace
          |
          v
Create saved plan
          |
          v
Policy and cost checks
          |
          v
Review / protected approval
          |
          v
Apply approved plan
          |
          v
Readiness and output publication
~~~

Pipeline tổng thể điều phối thứ tự foundation → cluster → platform → workloads. Khi chỉ workload thay đổi, pipeline không cần apply foundation nếu contract và dependency vẫn hợp lệ. Khi foundation output thay đổi, xác định rõ consumer nào cần re-plan hoặc triển khai lại.

Plan artifact phải gắn với commit, state identity, backend key, workspace, Terraform version và checksum. Apply job dùng chính saved plan đã được review; nếu state stale hoặc source thay đổi thì tạo plan mới, chạy lại policy và approval.

## 24. Phân biệt thay đổi source với thay đổi state

Một module source có thể được dùng bởi nhiều root module. Thay đổi module không đồng nghĩa mọi state đều phải apply cùng lúc. Cần xác định:

- Root module nào đang dùng version module đó?
- Thay đổi có ảnh hưởng resource graph hoặc provider schema không?
- Có thay đổi default input hoặc output contract không?
- Plan của mỗi environment có khác nhau không?
- Có cần rollout theo nhóm environment hoặc canary không?

Pin module version hoặc commit reference để mỗi root module triển khai có thể tái lập. Không dùng một nhánh module thay đổi liên tục mà không biết state nào đã nhận version nào.

## 25. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Một state chứa foundation, cluster và mọi workload | Blast radius và lock contention lớn | Tách theo lifecycle/ownership khi có lợi ích rõ |
| Mỗi resource một state | Quá nhiều contract và pipeline | Gom resource có cùng owner/lifecycle |
| Dùng workspace làm ranh giới bảo mật | Quyền backend có thể vẫn quá rộng | Dùng IAM/backend key riêng khi cần isolation |
| Dùng -target làm stage định kỳ | Plan không thể hiện đầy đủ trạng thái mong muốn | Tách root module hoặc dùng full plan |
| Hai state cùng quản lý một resource | Drift và thao tác xung đột | Một resource chỉ có một Terraform owner |
| Remote state vòng hai chiều | Dependency cycle và pipeline khó điều phối | Contract một chiều hoặc gộp boundary |
| Xóa cluster trước workload state | Không thể kết nối provider để cleanup | Destroy consumer trước producer |
| Xóa output không thông báo | Consumer plan/apply lỗi | Version và migrate contract |
| Tự động rollback mọi state khi một stage fail | Có thể phá resource vẫn đang cần | Recovery theo state và dependency |

## 26. Ví dụ quyết định cho một nền tảng Kubernetes

Một nhóm có một VPC dùng chung cho ba cluster. Mỗi cluster có lịch nâng cấp riêng; platform team quản lý cluster và add-ons; các application team triển khai Helm release theo lịch độc lập.

Thiết kế có thể gồm:

- Một foundation state cho VPC, subnet, shared IAM và KMS.
- Một cluster state cho từng cluster để nâng cấp và phục hồi độc lập.
- Một platform state cho add-ons dùng chung trong mỗi cluster.
- Workload state riêng theo ứng dụng hoặc nhóm ứng dụng có cùng owner.

Foundation xuất subnet ID và role identity qua contract. Cluster state đọc contract đó và xuất cluster endpoint/name. Platform state chờ cluster readiness rồi cài CRD/controller. Workload state chỉ chạy sau khi namespace và API cần thiết sẵn sàng.

Nếu một ứng dụng thay đổi image hoặc replica count, chỉ workload state tương ứng cần plan/apply. Nếu cần nâng cấp Kubernetes version, cluster state được review và apply trước; sau đó platform add-ons và workload compatibility được kiểm tra theo kế hoạch nâng cấp.

Khi hủy một cluster, dọn workload và platform state trước, rồi mới destroy cluster state. Foundation chỉ được dọn khi cả ba cluster và các consumer khác đã ngừng sử dụng.

## 27. Checklist chọn state boundary

- [ ] Resource có cùng vòng đời tạo, nâng cấp và hủy không?
- [ ] Có cùng owner và cùng phạm vi quyền không?
- [ ] Có cần blast radius, locking hoặc lịch triển khai độc lập không?
- [ ] Dependency giữa các resource có thể biểu diễn bằng contract ổn định không?
- [ ] Tách state có tạo dependency vòng hoặc coupling khó vận hành không?
- [ ] Shared resource có được một state duy nhất quản lý không?
- [ ] Có xác định thứ tự triển khai và thứ tự teardown không?
- [ ] Backend key, locking, versioning và IAM đã được thiết kế chưa?
- [ ] Output contract có tránh secret và giới hạn quyền đọc không?
- [ ] Có runbook migration, recovery và ownership transfer không?

## 28. Checklist thiết kế execution stages

- [ ] Phân biệt rõ stage CI với state identity.
- [ ] Validate và static checks chạy trước plan.
- [ ] Policy/cost checks đánh giá saved plan sẽ apply.
- [ ] Approval gắn với đúng commit, environment và artifact.
- [ ] Producer stage chạy trước consumer stage.
- [ ] Readiness check xác nhận API/service sẵn sàng trước khi chạy provider tiếp theo.
- [ ] Không dùng -target làm cơ chế stage thường xuyên.
- [ ] Apply failure có runbook tiếp tục từ state đã xác minh.
- [ ] Teardown chạy theo thứ tự ngược dependency.
- [ ] Có bằng chứng version/output của producer mà consumer đã dùng.

## 29. Thực hành tốt

Chọn state boundary theo vòng đời, ownership, quyền truy cập, nhịp thay đổi và blast radius. Giữ chung các resource luôn được quản lý và hủy cùng nhau; tách foundation, cluster, platform add-ons và workloads khi chúng cần lifecycle hoặc quyền độc lập. Mỗi resource chỉ có một state owner.

Dùng execution stage để kiểm soát validate, plan, policy, approval, apply và readiness. Với nhiều state, thiết kế output contract một chiều, điều phối producer trước consumer và teardown theo thứ tự ngược lại. Không dùng workspace hoặc -target như giải pháp thay thế cho một ranh giới ownership được thiết kế rõ.

Khi migration, backup state, freeze writer, import và xác minh destination trước khi gỡ mapping ở source. Khi một stage thất bại, phục hồi theo state đã apply và dependency thực tế thay vì rollback tự động toàn hệ thống. Thiết kế như vậy giúp Terraform quản lý Kubernetes có phạm vi rõ, triển khai độc lập và vận hành dễ phục hồi hơn.
