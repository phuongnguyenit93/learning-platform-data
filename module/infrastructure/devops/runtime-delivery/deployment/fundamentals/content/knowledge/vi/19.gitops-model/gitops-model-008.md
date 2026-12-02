# Ranh giới giữa GitOps, CI/CD và công cụ cấp phát hạ tầng

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một nền tảng triển khai thường kết hợp ba nhóm cơ chế: pipeline CI/CD, bộ điều khiển GitOps và công cụ cấp phát hạ tầng. Chúng có liên quan nhưng giải quyết các vấn đề khác nhau. CI/CD kiểm tra thay đổi và tạo, xác minh, chuyển artifact qua các giai đoạn phát hành. GitOps dùng trạng thái mong muốn được lưu trong Git để đồng bộ workload với môi trường đang chạy. Công cụ Infrastructure as Code (IaC) tạo và quản lý tài nguyên nền tảng như network, cluster, node pool, database và IAM.

Khi ranh giới không rõ, nhiều công cụ có thể cùng thay đổi một tài nguyên. Pipeline có thể cập nhật Deployment trực tiếp trong khi GitOps controller cũng quản lý Deployment đó; Terraform có thể tạo một resource mà GitOps controller lại áp dụng lần nữa; thao tác thủ công có thể bị controller ghi đè. Kết quả là trạng thái khó dự đoán, drift liên tục và khó xác định nơi cần sửa khi có sự cố.

Bài học này làm rõ trách nhiệm và quyền sở hữu của từng thành phần, cách bàn giao từ pipeline sang GitOps controller, cách tách source of truth cho tài nguyên hạ tầng và workload, cũng như cách phối hợp bootstrap, bảo mật, drift detection và phục hồi.

Sau bài học này, người học có thể:

- Phân biệt CI/CD, GitOps và IaC theo mục tiêu và cơ chế thực thi.
- Xác định source of truth và owner cho từng nhóm tài nguyên.
- Thiết kế luồng từ source code đến artifact, cấu hình Git và môi trường runtime.
- Giải thích vai trò của GitOps controller trong pull, reconcile và health assessment.
- Phân định tài nguyên do IaC quản lý với tài nguyên do GitOps quản lý.
- Tránh xung đột khi nhiều controller hoặc pipeline cùng thay đổi một resource.
- Xử lý drift, secret, policy, rollback và lỗi tại đúng lớp chịu trách nhiệm.

## 1. Ba mô hình giải quyết ba vấn đề khác nhau

**CI/CD** là cách tự động hóa việc tích hợp, kiểm thử, đóng gói và chuyển thay đổi qua các giai đoạn phát hành. Continuous Integration tập trung vào việc xác minh thay đổi mã; Continuous Delivery hoặc Continuous Deployment tự động hóa quá trình đưa thay đổi đến môi trường đích theo các policy đã định.

**GitOps** là mô hình vận hành trong đó trạng thái mong muốn của hệ thống được khai báo trong repository có version control. Một controller trong môi trường đích theo dõi nguồn khai báo, so sánh trạng thái mong muốn với trạng thái thực tế và liên tục reconcile các khác biệt.

**Infrastructure as Code (IaC)** mô tả tài nguyên hạ tầng bằng cấu hình có thể version control và áp dụng lặp lại. Công cụ IaC thường quản lý vòng đời tài nguyên cloud hoặc nền tảng thông qua provider API và state riêng.

| Mô hình | Câu hỏi chính | Đầu vào điển hình | Kết quả |
|---|---|---|---|
| CI | Thay đổi mã có đúng và có thể đóng gói không? | Source code, dependency, test | Artifact đã kiểm tra |
| CD pipeline | Artifact nào được promote đến môi trường nào? | Artifact, release policy, approval | Release request hoặc thay đổi cấu hình triển khai |
| GitOps | Runtime cần ở trạng thái nào và làm sao duy trì trạng thái đó? | Manifest, Helm values, Kustomize overlay trong Git | Workload được reconcile trong cluster |
| IaC | Hạ tầng nào cần tồn tại để workload có thể chạy? | Hạ tầng khai báo, variables, provider | Network, cluster, database, IAM và resource nền tảng |

Các mô hình bổ sung cho nhau. GitOps không thay thế CI; GitOps controller thường không build ứng dụng. IaC không thay thế GitOps; IaC có thể tạo cluster nhưng không nhất thiết là nơi quản lý mọi Deployment trong cluster. CI/CD cũng không bắt buộc phải dùng GitOps; có hệ thống dùng pipeline push trực tiếp vào môi trường. GitOps là một cách tổ chức CD dựa trên desired state và reconciliation.

## 2. Vì sao cần ranh giới trách nhiệm rõ ràng?

Mỗi hệ thống điều khiển cần có một nguồn sự thật và phạm vi tài nguyên mà nó sở hữu. Nếu hai hệ thống cùng quản lý một resource, chúng có thể liên tục ghi đè thay đổi của nhau.

Ví dụ, Terraform tạo Kubernetes Deployment với 3 replica. Sau đó GitOps controller áp dụng manifest đặt replica là 5. Nếu Terraform tiếp tục reconcile hoặc chạy apply từ state cũ, nó có thể đưa replica về 3. Ngược lại, GitOps controller có thể đưa replica trở lại 5 trong lần đồng bộ tiếp theo. Hai công cụ đều hoạt động đúng theo cấu hình của mình nhưng toàn hệ thống không có trạng thái ổn định.

Ranh giới rõ ràng giúp:

- Biết nơi thực hiện thay đổi mong muốn.
- Xác định công cụ chịu trách nhiệm reconcile.
- Tránh hai controller cùng sở hữu một resource.
- Giảm quyền cần cấp cho CI runner và pipeline.
- Xác định nơi xem audit, plan, diff và lịch sử thay đổi.
- Chọn đúng cách phục hồi khi triển khai thất bại.

Nguyên tắc hữu ích là **mỗi tài nguyên có một owner điều khiển trạng thái mong muốn**. Nhiều hệ thống vẫn có thể đọc, quan sát hoặc kiểm tra cùng resource; điều cần tránh là nhiều hệ thống cùng áp dụng thay đổi lên cùng một phần cấu hình mà không có cơ chế ownership được thiết kế rõ.

## 3. Ma trận trách nhiệm giữa CI/CD, GitOps và IaC

Một phân chia phổ biến trong nền tảng Kubernetes:

| Công việc hoặc tài nguyên | Owner chính | Vai trò của hệ thống còn lại |
|---|---|---|
| Source code và test | Git repository và CI | GitOps không build source |
| Container image hoặc package | Artifact registry | CI tạo; GitOps tham chiếu digest |
| Security scan và provenance | CI/security pipeline | GitOps chỉ triển khai artifact đã được chấp thuận |
| VPC, subnet, firewall, IAM | IaC | GitOps dùng endpoint và identity đã được cấp |
| Kubernetes cluster và node pool | IaC hoặc cloud platform team | GitOps được bootstrap sau khi cluster sẵn sàng |
| Namespace, Deployment, Service, HPA | GitOps | CI cập nhật desired state qua Git |
| Helm release hoặc Kustomize overlay | GitOps, nếu được chọn làm owner | CI kiểm tra và tạo PR thay đổi version |
| Database schema migration | Migration pipeline hoặc workflow được chỉ định | IaC cấp database; GitOps triển khai ứng dụng tương thích |
| Secret value | Secret manager | GitOps có thể quản lý ExternalSecret hoặc reference |
| Policy admission | Platform/security policy owner | CI kiểm tra sớm; cluster enforce tại admission |

Bảng này là một mô hình tham khảo. Tổ chức có thể chọn cách khác, nhưng phải ghi rõ ownership cho từng resource. Ví dụ, một đội có thể quản lý Helm release bằng Terraform; khi đó GitOps controller không được đồng thời quản lý cùng Helm release đó.

## 4. Luồng tổng thể từ mã nguồn đến runtime

Một kiến trúc kết hợp thường có hai luồng phối hợp. Luồng hạ tầng tạo nền tảng; luồng ứng dụng tạo artifact và yêu cầu GitOps triển khai artifact đó.

~~~mermaid
flowchart TD
    A["Source code và IaC repositories"] --> B["CI: test, scan, build"]
    B --> C["Artifact registry: image digest và provenance"]
    C --> D["PR cập nhật environment config repository"]
    D --> E["Review, policy và approval"]
    E --> F["Merge desired state vào Git"]
    F --> G["GitOps controller pull repository"]
    G --> H["Reconcile Kubernetes API"]
    H --> I["Workload rollout và health checks"]
    J["IaC plan và approval"] --> K["IaC apply"]
    K --> L["Network, IAM, cluster, node pool, database"]
    L --> M["Bootstrap GitOps controller"]
    M --> G
~~~

Luồng hạ tầng có thể chạy trước khi ứng dụng được triển khai hoặc thay đổi độc lập theo nhu cầu. Luồng ứng dụng không cần giữ quyền quản trị cloud nếu GitOps controller đã có quyền đồng bộ workload trong cluster.

Một commit vào config repository chỉ thể hiện desired state đã thay đổi. Nó chưa chứng minh workload đã chạy thành công. Cần theo dõi trạng thái reconciliation, rollout, readiness và các kiểm tra nghiệp vụ sau đó.

## 5. Trách nhiệm của CI: xác minh và tạo artifact

CI thường bắt đầu khi source code thay đổi. Nó chạy test, lint, kiểm tra dependency, quét lỗ hổng, build và đóng gói artifact.

Các trách nhiệm phổ biến:

- Kiểm tra source và dependency.
- Chạy unit, integration và contract test.
- Build image hoặc package.
- Gắn version và tạo digest bất biến.
- Quét artifact và tạo SBOM hoặc provenance khi cần.
- Ký artifact hoặc tạo attestation theo policy.
- Đẩy artifact vào registry.
- Lưu kết quả build và test gắn với commit.

CI nên tạo artifact một lần rồi promote cùng artifact qua staging và production. GitOps manifest nên tham chiếu digest cụ thể hoặc một định danh bất biến đã được policy chấp thuận. Nếu manifest chỉ dùng tag có thể bị ghi đè, runtime có thể tải nội dung khác với artifact đã được kiểm tra.

Trong mô hình GitOps, CI thường không cần quyền cập nhật trực tiếp Kubernetes production. Nó có thể tạo pull request thay đổi version trong config repository. GitOps controller đọc thay đổi đã merge và thực hiện reconcile.

## 6. Trách nhiệm của CD pipeline và điểm bàn giao

CD pipeline điều phối quá trình đưa artifact đã kiểm tra đến môi trường. Khi dùng GitOps, điểm bàn giao thường là một thay đổi có kiểm soát trong repository chứa desired state.

Một pipeline có thể:

1. Nhận artifact digest từ CI.
2. Kiểm tra kết quả test, scan và provenance.
3. Chọn environment đích theo release policy.
4. Cập nhật manifest, Helm values hoặc Kustomize overlay bằng digest mới.
5. Tạo pull request với release metadata và change summary.
6. Chờ review hoặc approval nếu policy yêu cầu.
7. Merge thay đổi vào branch được bảo vệ.
8. Theo dõi GitOps controller reconcile và xác minh rollout.

Điểm khác biệt quan trọng là pipeline không nhất thiết phải gọi lệnh apply vào cluster. Nó thay đổi desired state trong Git; controller ở môi trường đích thực hiện đồng bộ.

Với môi trường không dùng GitOps, CD pipeline có thể push trực tiếp qua deployment API hoặc công cụ release. Khi chuyển sang GitOps, cần loại bỏ hoặc giới hạn các đường ghi trực tiếp để tránh hai cơ chế cùng điều khiển một resource.

## 7. Trách nhiệm của GitOps controller

GitOps controller chạy trong hoặc gần môi trường đích. Nó có quyền đọc repository được cấu hình và quyền áp dụng các resource thuộc phạm vi quản lý.

Một vòng reconcile điển hình:

1. Theo dõi commit hoặc kiểm tra repository theo chu kỳ.
2. Lấy manifest và render template/overlay.
3. So sánh desired state với live state.
4. Xác định resource cần tạo, cập nhật hoặc xóa theo policy.
5. Gửi thay đổi đến Kubernetes API.
6. Quan sát trạng thái resource và health assessment.
7. Báo trạng thái Synced/OutOfSync, Healthy/Degraded hoặc trạng thái tương đương.
8. Lặp lại để xử lý drift hoặc thay đổi mới.

GitOps controller thường có thể hoạt động theo pull model: cluster chủ động lấy cấu hình từ Git. Cách này giảm nhu cầu mở quyền truy cập cluster từ CI runner bên ngoài, nhưng controller vẫn cần được bảo vệ vì nó có quyền thay đổi resource trong phạm vi đã cấp.

Cần giới hạn controller theo repository, path, namespace và resource kind. Một controller quản lý một ứng dụng không nên mặc định có quyền quản trị toàn cluster nếu không cần.

## 8. Trách nhiệm của công cụ cấp phát hạ tầng

Công cụ IaC quản lý vòng đời các tài nguyên nền tảng thông qua cấu hình khai báo. Ví dụ:

- VPC, subnet, route table và firewall.
- IAM role, policy và workload identity binding.
- Kubernetes cluster, node group và autoscaling configuration.
- Managed database, storage, backup và encryption key.
- DNS zone, load balancer và certificate.
- Registry, network endpoint và các dịch vụ nền tảng.

Với Terraform hoặc OpenTofu, state giúp liên kết resource trong cấu hình với resource thực tế. Backend, state locking và quy trình plan/apply cần được quản lý cẩn thận. Pulumi hoặc các công cụ khác có cơ chế state và lifecycle riêng.

Pipeline IaC thường có các bước validate, plan, review, approval và apply. Thay đổi có thể ảnh hưởng rộng như xóa subnet, database hoặc IAM policy nên cần gate riêng và kế hoạch phục hồi.

IaC không nhất thiết sở hữu mọi resource trong cluster. Nếu IaC tạo cluster và node pool, GitOps có thể sở hữu Deployment, Service và các ứng dụng chạy bên trong. Cần phân định cả resource cloud và resource Kubernetes để không có hai state manager cùng quản lý một đối tượng.

## 9. Xác định source of truth cho từng resource

Source of truth là nơi lưu trạng thái mong muốn có thẩm quyền. Live state là trạng thái thực tế của resource tại thời điểm quan sát. Reconciliation đưa live state về gần desired state theo policy.

Một bản đồ ownership nên ghi:

| Resource | Source of truth | Reconciler/apply mechanism | Người phê duyệt |
|---|---|---|---|
| VPC và subnet | IaC repository | IaC provider | Cloud/platform owner |
| Cluster và node pool | IaC repository | IaC provider | Platform owner |
| Namespace và policy trong cluster | GitOps config repository | GitOps controller | Platform/security owner |
| Deployment và Service của ứng dụng | Environment config repository | GitOps controller | Service owner |
| Image digest | Artifact registry + release metadata | CI tạo, GitOps tham chiếu | Release policy |
| Secret value | Secret manager | Secret controller hoặc runtime integration | Secret owner |
| Database schema | Migration history/repository | Migration runner | Data owner |
| Cloud resource do Crossplane quản lý | Kubernetes custom resource trong Git | GitOps controller và Crossplane | Platform owner |

Nếu một resource được quản lý bằng Crossplane, GitOps có thể quản lý custom resource khai báo desired state; Crossplane controller chịu trách nhiệm tạo resource cloud bên ngoài. Trong mô hình này cần ghi rõ tầng nào sở hữu custom resource và tầng nào quản lý external resource để tránh thêm một IaC tool khác quản lý cùng tài nguyên.

Không chỉ ghi owner theo tên team. Cần xác định repository, path, controller, policy và quy trình thay đổi cụ thể.

## 10. Ranh giới giữa tài nguyên cloud và tài nguyên trong cluster

Một cách phân chia thường dùng là IaC cấp phát nền tảng bên ngoài cluster; GitOps quản lý workload và cấu hình chạy bên trong cluster.

| Tài nguyên | Thường do IaC quản lý | Thường do GitOps quản lý |
|---|---:|---:|
| Cloud account/project, VPC, subnet | Có | Không |
| Managed Kubernetes control plane | Có | Không |
| Node pool và VM scale group | Có | Không |
| IAM role cho cluster hoặc workload | Có | Chỉ quản lý binding nếu đã phân định |
| Namespace và ResourceQuota | Có thể | Có thể |
| Deployment, StatefulSet, DaemonSet | Không | Có |
| Service, Ingress, NetworkPolicy | Không | Có |
| HPA, PDB, ConfigMap | Không | Có |
| CRD và operator | Có thể bootstrap | Có thể quản lý sau bootstrap |
| Managed database | Có | Ứng dụng chỉ tham chiếu |
| Schema migration | Không | Migration workflow riêng |

Các trường hợp có thể giao thoa như namespace, CRD, Helm release và IAM binding cần được thống nhất rõ. Nếu IaC tạo một CRD hoặc operator để bootstrap, sau khi chuyển ownership sang GitOps phải có bước handoff có kiểm soát. Không nên để hai controller cùng apply một manifest trong các chu kỳ khác nhau.

## 11. Bootstrap nền tảng và thứ tự phụ thuộc

GitOps controller cần một môi trường đủ sẵn sàng để chạy. Do đó, cluster và một số tài nguyên nền tảng phải được cấp phát trước khi GitOps có thể quản lý toàn bộ workload.

Một thứ tự bootstrap có thể là:

1. IaC tạo network, IAM, cluster, node pool và storage cơ bản.
2. Tạo quyền truy cập repository và identity cho GitOps controller.
3. Cài đặt GitOps controller bằng cơ chế bootstrap được chỉ định.
4. Đăng ký repository, project, namespace và phạm vi reconcile.
5. GitOps quản lý các thành phần nền tảng trong cluster như ingress controller, metrics, policy agent và external secret controller.
6. GitOps quản lý workload ứng dụng.
7. IaC tiếp tục quản lý tài nguyên cloud thuộc phạm vi của nó.

Bootstrap cần có kế hoạch khi controller bị xóa hoặc cluster được tạo lại. Thông tin cần thiết để khôi phục controller phải nằm trong quy trình có thể truy xuất, không phụ thuộc vào một máy cá nhân hoặc thao tác thủ công không được ghi nhận.

Thay đổi cluster version, CNI, CSI, admission controller hoặc node pool có thể ảnh hưởng chính GitOps controller. Cần xác định thứ tự nâng cấp và cách duy trì control plane reconcile trong lúc nền tảng thay đổi.

## 12. Tổ chức repository và promote giữa các môi trường

Có nhiều cách tổ chức repository:

- **Application repository:** source code, Dockerfile, test và build configuration.
- **Infrastructure repository:** module và cấu hình IaC cho network, cluster, database, IAM.
- **Environment/config repository:** manifest hoặc overlay mô tả desired state của ứng dụng theo môi trường.
- **Platform repository:** cấu hình controller, operator, policy và thành phần dùng chung.

Có thể dùng monorepo hoặc nhiều repository. Điều quan trọng là quyền truy cập và ownership rõ, thay đổi production có review, và controller chỉ đọc đúng path được chỉ định.

Một cấu trúc minh họa:

~~~text
application/
  src/
  tests/
  build/

infrastructure/
  modules/
  environments/
    staging/
    production/

environment-config/
  apps/
    checkout-api/
      base/
      overlays/
        staging/
        production/
~~~

Promotion nên chuyển cùng artifact digest qua các môi trường. CI có thể tạo PR cập nhật digest ở staging; sau khi staging đạt kiểm tra, một PR khác cập nhật digest đó ở production. Không build lại image khác chỉ vì môi trường đích khác nhau.

Kustomize overlays hoặc Helm values giúp tách cấu hình theo môi trường. Cần tránh sao chép toàn bộ manifest thành nhiều bản độc lập vì chúng dễ lệch nhau. Giá trị nhạy cảm nên được tham chiếu từ secret manager, không lưu dạng plaintext trong repository.

## 13. Quản lý secret và danh tính giữa các thành phần

Mỗi thành phần cần identity riêng:

- CI runner cần quyền đọc source, ghi artifact và tạo PR cấu hình.
- IaC pipeline cần quyền cấp phát tài nguyên cloud trong scope cụ thể.
- GitOps controller cần quyền đọc repository và apply resource trong cluster.
- Secret controller cần quyền đọc đúng secret path từ secret manager.
- Workload ứng dụng cần workload identity cho các API mà nó sử dụng.

Không nên cấp một credential quản trị chung cho CI, IaC và GitOps. Tách identity giúp xác định hành động đến từ thành phần nào và giới hạn phạm vi ảnh hưởng khi một thành phần bị xâm phạm.

Secret có thể được cung cấp bằng External Secrets Operator, CSI driver, SOPS hoặc cơ chế tương đương. Nếu dùng mã hóa trong Git, cần quản lý key giải mã và quyền truy cập riêng. Không commit secret plaintext hoặc token dài hạn vào manifest.

GitOps controller chỉ nên có quyền cần thiết cho resource được quản lý. Một controller quản lý ứng dụng trong namespace riêng không cần quyền tạo IAM role hoặc sửa network policy toàn cluster nếu các hành động đó thuộc platform team.

## 14. Policy và kiểm tra trước khi thay đổi

Policy có thể được kiểm tra ở nhiều lớp:

- CI kiểm tra schema manifest, YAML, Helm template và Kustomize build.
- CI chạy policy-as-code để phát hiện image tag mutable, privileged container hoặc thiếu resource limit.
- Pull request yêu cầu review từ owner tương ứng.
- IaC plan được kiểm tra để phát hiện resource bị xóa hoặc thay đổi có tác động lớn.
- Admission controller kiểm tra resource khi được gửi vào Kubernetes API.
- Runtime policy kiểm tra drift hoặc cấu hình không tuân thủ.

Các lớp kiểm tra bổ sung cho nhau. CI có thể chặn lỗi sớm, nhưng admission policy vẫn cần bảo vệ cluster vì resource có thể đến từ nguồn khác. GitOps controller không nên là cơ chế duy nhất để xác thực nội dung được phép chạy.

Nên có policy riêng cho IaC và workload. Ví dụ, policy cloud có thể cấm database public endpoint; policy Kubernetes có thể cấm container chạy privileged hoặc yêu cầu image đã ký.

## 15. Drift và reconciliation

Drift là khác biệt giữa desired state trong source of truth và live state. Drift có thể do thao tác thủ công, controller khác, thay đổi từ cloud provider hoặc lỗi trong quá trình apply.

Trong GitOps, controller có thể phát hiện và tự sửa drift nếu self-heal được bật. Điều đó có nghĩa là một thay đổi thủ công trên cluster có thể bị ghi đè ở chu kỳ reconcile tiếp theo. Đây là hành vi mong muốn khi Git là nguồn sự thật, nhưng có thể gây bất ngờ nếu đội vận hành không hiểu ownership.

Với IaC, drift detection thường dựa vào refresh hoặc plan để so sánh state với provider. Không nên chạy apply ngay khi thấy drift nếu chưa hiểu nguyên nhân; có thể resource bị thay đổi ngoài ý muốn hoặc cấu hình nguồn chưa phản ánh một thay đổi được phê duyệt.

Quy trình xử lý drift:

1. Xác định resource và controller sở hữu nó.
2. So sánh desired state, live state và lịch sử thay đổi.
3. Xác định thay đổi là hợp lệ, khẩn cấp hay ngoài policy.
4. Nếu thay đổi hợp lệ, cập nhật source of truth bằng PR hoặc IaC change.
5. Nếu thay đổi không hợp lệ, để đúng controller reconcile về desired state.
6. Ghi audit và xác minh trạng thái sau reconcile.

Với tình huống break-glass, người vận hành có thể cần thay đổi trực tiếp để xử lý sự cố. Sau đó phải ghi lại thay đổi vào source of truth hoặc hoàn tác thao tác tạm. Nếu không, controller có thể đưa hệ thống trở lại trạng thái cũ hoặc đội vận hành không thể tái tạo trạng thái sau incident.

## 16. Phân biệt trạng thái đồng bộ với trạng thái ứng dụng khỏe mạnh

GitOps controller có thể báo manifest đã đồng bộ nhưng ứng dụng vẫn không hoạt động đúng. Ví dụ, Deployment đã được apply nhưng Pod không Ready; Pod Ready nhưng kết nối database lỗi; Service tồn tại nhưng traffic chưa đến đúng backend.

Cần phân biệt:

- **Synced:** live resource khớp desired state theo cơ chế controller.
- **Healthy:** resource đạt điều kiện health được controller hoặc nền tảng đánh giá.
- **Application verified:** smoke test, SLI và nghiệp vụ xác nhận ứng dụng hoạt động đúng.
- **Release accepted:** người hoặc policy chịu trách nhiệm chấp nhận phát hành.

Một quy trình release cần theo dõi cả trạng thái GitOps và kiểm tra sau triển khai. CI/CD có thể chờ controller báo sync, sau đó chạy smoke test hoặc synthetic transaction. Kết quả cần được liên kết với commit, digest và deployment ID.

## 17. Xử lý lỗi và rollback tại đúng lớp

Khi triển khai thất bại, cần xác định lớp gây lỗi trước khi thay đổi trạng thái.

| Lỗi | Lớp xử lý | Hành động phù hợp |
|---|---|---|
| Unit/integration test thất bại | CI | Dừng build hoặc promotion |
| Artifact scan không đạt | CI/security | Chặn publish hoặc release |
| IaC plan xóa resource ngoài dự kiến | IaC | Dừng approval/apply và rà soát plan |
| IaC apply lỗi một phần | IaC | Kiểm tra state và resource thực tế trước khi tiếp tục |
| GitOps không render manifest | GitOps config | Sửa source manifest/values |
| Controller không thể apply | GitOps/platform | Kiểm tra RBAC, API, dependency và controller health |
| Pod rollout thất bại | Workload release | Revert desired state hoặc chọn artifact ổn định |
| Schema migration không tương thích | Data/release workflow | Dừng rollout, đánh giá roll-forward hoặc phục hồi dữ liệu |
| Cloud network hoặc cluster lỗi | IaC/platform | Phục hồi hạ tầng theo plan và runbook riêng |

Rollback Git thường là revert commit hoặc đưa desired state về digest/config revision trước đó. Controller sau đó reconcile cluster về trạng thái mới được khôi phục trong Git. Tuy nhiên, revert manifest không tự đảo ngược database migration, message đã gửi, payment đã thực hiện hoặc resource cloud đã bị xóa.

Không nên xem Terraform apply ngược như một nút rollback chung. Một số thay đổi hạ tầng có thể thay thế resource, mất dữ liệu hoặc ảnh hưởng dịch vụ. Cần đánh giá state, backup, dependency và kế hoạch phục hồi riêng.

## 18. Ví dụ: triển khai Checkout API trên Kubernetes

Một tổ chức có Checkout API chạy trên Kubernetes. Hạ tầng cloud và cluster được quản lý bằng IaC; workload ứng dụng được quản lý bằng GitOps.

**Cấp phát nền tảng:** IaC tạo VPC, subnet, cluster, node pool, IAM role, database và secret manager integration. IaC pipeline tạo plan, review và apply theo policy.

**Bootstrap:** Platform team cài GitOps controller, cấu hình repository và quyền namespace. Controller được cấp quyền đọc environment-config repository và quản lý namespace checkout.

**Build:** Developer merge code vào application repository. CI chạy test, scan, build image, ký artifact và đẩy image digest vào registry.

**Promotion staging:** CD pipeline tạo PR thay image digest trong overlay staging. Sau review, merge commit. GitOps controller phát hiện commit, render manifest và reconcile Deployment, Service, HPA cùng NetworkPolicy. Smoke test xác minh checkout hoạt động.

**Promotion production:** Pipeline tạo PR cập nhật cùng digest sang overlay production. Approval production được thực hiện theo policy. Sau merge, GitOps controller rollout phiên bản mới và báo trạng thái sync/health.

**Thay đổi hạ tầng:** Nếu Checkout API cần thêm database capacity hoặc subnet, thay đổi được thực hiện trong IaC repository và có plan riêng. Sau khi hạ tầng sẵn sàng, workload có thể dùng endpoint hoặc capacity mới qua cấu hình GitOps.

**Sự cố:** Nếu Pod mới không Ready, nhóm kiểm tra GitOps status và workload events. Nếu image mới có lỗi, nhóm revert config commit về digest ổn định và xác minh controller reconcile. Nếu lỗi nằm ở database migration hoặc network infrastructure, xử lý theo runbook dữ liệu hoặc IaC tương ứng.

Ví dụ này giữ source of truth riêng cho cloud infrastructure, artifact và workload configuration. Mỗi lớp có quy trình review, identity và cơ chế phục hồi phù hợp.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| CI vừa build vừa apply production cluster | Runner cần quyền rộng và tạo đường ghi ngoài GitOps | Để CI tạo artifact và PR desired state |
| Terraform và GitOps cùng quản lý một Deployment | Hai controller ghi đè nhau | Chỉ định một owner cho resource |
| GitOps controller có cluster-admin không giới hạn | Một lỗi cấu hình có thể ảnh hưởng toàn cluster | Scope RBAC theo project/namespace/resource |
| Dùng mutable image tag | Runtime có thể chạy artifact khác với artifact đã kiểm tra | Pin digest bất biến |
| Commit secret plaintext vào config repo | Secret bị lộ qua lịch sử Git | Secret manager hoặc mã hóa có quản lý key |
| Coi Git commit thành công là deploy thành công | Workload có thể chưa Ready hoặc nghiệp vụ lỗi | Theo dõi reconcile và verification |
| Chỉnh trực tiếp live state mà không cập nhật Git | Drift bị sửa lại hoặc không tái tạo được | Break-glass có audit và đồng bộ source of truth |
| Dùng IaC để quản lý mọi Kubernetes resource mà không có ranh giới | State phức tạp và xung đột ownership | Tách cluster foundation và workload lifecycle |
| Revert Git để giả định mọi side effect đã được hoàn tác | Database và hệ thống ngoài vẫn giữ thay đổi | Runbook rollback/roll-forward theo từng lớp |
| Không thiết kế bootstrap/recovery controller | Mất controller làm gián đoạn reconcile | Lưu bootstrap procedure và quyền khôi phục |
| Bật prune mà không kiểm soát phạm vi | Resource bị xóa khi manifest biến mất | Review deletion và cấu hình prune policy |
| Không liên kết audit giữa pipeline và controller | Khó truy vết thay đổi từ source đến runtime | Gắn commit, digest, release ID và deployment ID |

## 20. Checklist thiết kế ranh giới ownership

### CI/CD và artifact

- [ ] CI build, test, scan và tạo artifact có digest bất biến.
- [ ] CD promote cùng artifact qua các môi trường.
- [ ] Pipeline GitOps cập nhật desired state qua PR hoặc cơ chế được phê duyệt.
- [ ] CI runner không có quyền cluster-admin nếu không cần.
- [ ] Release metadata liên kết source commit, artifact digest và config revision.

### GitOps

- [ ] Git repository/path là source of truth cho workload được chỉ định.
- [ ] Controller có scope repository, namespace và resource rõ ràng.
- [ ] Sync, self-heal và prune policy được định nghĩa.
- [ ] Có health check và xác minh sau reconcile.
- [ ] Có bootstrap và recovery procedure cho controller.

### IaC

- [ ] IaC sở hữu rõ tài nguyên cloud và nền tảng.
- [ ] State backend, locking, plan và approval được bảo vệ.
- [ ] Không có resource bị IaC và GitOps quản lý trùng.
- [ ] Thay đổi phá hủy có review, backup và recovery plan.
- [ ] Drift được kiểm tra trước khi apply.

### Bảo mật và vận hành

- [ ] Identity CI, IaC, GitOps và workload được tách riêng.
- [ ] Secret không lưu plaintext trong Git.
- [ ] Policy được kiểm tra ở CI và enforce tại runtime khi cần.
- [ ] Break-glass có giới hạn thời gian và audit.
- [ ] Có dashboard cho pipeline, reconcile, workload health và IaC apply.
- [ ] Rollback được phân loại theo artifact, config, data và infrastructure.

## 21. Kết luận

CI/CD, GitOps và IaC phối hợp để đưa thay đổi từ source code đến môi trường chạy. CI/CD xác minh và đóng gói artifact, sau đó chuyển thông tin release đến nguồn desired state. GitOps controller đọc cấu hình đã được phê duyệt và reconcile workload trong môi trường đích. Công cụ IaC cấp phát và quản lý tài nguyên nền tảng cần thiết để workload hoạt động.

Ranh giới đáng tin cậy bắt đầu từ ownership rõ cho từng resource, source of truth duy nhất và identity có phạm vi phù hợp. Khi pipeline không bypass GitOps, IaC không tranh quyền quản lý workload, secret được xử lý riêng và drift được giải quyết tại đúng lớp, tổ chức có thể truy vết và phục hồi thay đổi dễ hơn. Git commit, IaC apply và trạng thái Healthy đều là các bằng chứng khác nhau; cần kết hợp chúng với kiểm tra ứng dụng để xác nhận một release thực sự hoàn tất.
