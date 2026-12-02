# Kết hợp Terraform với Helm hoặc GitOps mà không tranh chấp quyền sở hữu

Terraform, Helm và GitOps đều có thể tham gia triển khai Kubernetes, nhưng mỗi công cụ quản lý trạng thái theo một cách khác nhau. Terraform lưu trạng thái tài nguyên trong state; Helm theo dõi release và revision của chart; GitOps controller liên tục đối chiếu trạng thái cluster với cấu hình trong Git. Nếu nhiều công cụ cùng quản lý một Kubernetes object hoặc cùng một ứng dụng, chúng có thể ghi đè cấu hình, tạo drift liên tục hoặc xóa tài nguyên mà công cụ khác vẫn nghĩ là đang tồn tại.

Muốn phối hợp an toàn, nhóm cần xác định rõ ranh giới sở hữu. Terraform thường quản lý hạ tầng nền như cluster, network, node pool, IAM và các thành phần bootstrap. Helm có thể quản lý một release khi Terraform là chủ sở hữu lifecycle của release đó. Hoặc GitOps controller có thể quản lý chart và manifest của ứng dụng sau khi được bootstrap. Với mỗi object và mỗi release, chỉ nên có một cơ chế chịu trách nhiệm khai báo và cập nhật trạng thái mong muốn.

Bài này trình bày cách chọn mô hình Terraform kết hợp Helm hoặc GitOps, phân chia quyền sở hữu theo lớp, bootstrap controller, bàn giao cho GitOps, quản lý namespace và CRD, kiểm soát drift, xử lý nâng cấp và teardown. Ví dụ dùng Terraform Helm provider và Argo CD để minh họa; cùng nguyên tắc áp dụng cho Flux và các GitOps controller khác.

## 1. Hiểu ba cơ chế quản lý khác nhau

Terraform là công cụ quản lý hạ tầng theo trạng thái. Provider đọc cấu hình, so sánh với state và API của nền tảng để tạo plan. Terraform không tự liên tục reconcile cluster sau khi apply; một lần thay đổi ngoài Terraform có thể chỉ được phát hiện ở lần refresh/plan tiếp theo.

Helm là package manager cho Kubernetes. Một Helm release có tên, namespace, chart, values và revision. Helm lưu metadata release trong cluster và dùng metadata đó để nâng cấp hoặc rollback release. Khi Terraform dùng Helm provider, Terraform quản lý vòng đời release thông qua provider và lưu thông tin release trong Terraform state.

GitOps controller như Argo CD hoặc Flux liên tục đọc cấu hình từ Git/OCI source, so sánh với tài nguyên trong cluster và reconcile theo chính sách. Controller có thể tự sửa drift, tự đồng bộ thay đổi mới và prune tài nguyên không còn trong source nếu bật cấu hình tương ứng.

| Cơ chế | Nguồn trạng thái mong muốn | Cách theo dõi trạng thái |
| --- | --- | --- |
| Terraform | HCL và input variables | Terraform state, refresh và plan/apply |
| Helm | Chart, values và release revision | Helm release metadata trong cluster |
| GitOps | Git/OCI repository và controller policy | Sync/health status và reconciliation history |

Các cơ chế có thể cùng tồn tại trong một cluster, nhưng phải phân công phạm vi. Một cluster có thể do Terraform tạo, một số platform release do Terraform + Helm quản lý, còn ứng dụng nghiệp vụ do Argo CD quản lý.

## 2. Quy tắc cốt lõi: một object, một chủ sở hữu

Tranh chấp xảy ra khi hai công cụ cùng coi một Kubernetes object là tài nguyên do mình quản lý. Ví dụ:

- Terraform tạo Deployment trong namespace payments.
- Argo CD cũng khai báo Deployment cùng tên và namespace từ Git.
- Helm release do Terraform cài một chart, trong khi một Argo CD Application cũng cài chart đó.
- Terraform quản lý ConfigMap mà chart hoặc GitOps controller cũng cập nhật.
- Hai Terraform state độc lập cùng khai báo một resource address từ xa.

Khi đó, công cụ này có thể thay đổi object mà công cụ kia vẫn cho là trạng thái mong muốn. Terraform có thể báo diff hoặc ghi đè ở lần apply; GitOps có thể liên tục reconcile ngược lại; Helm upgrade có thể thay manifest do GitOps đang quản lý.

Hãy lập ownership inventory trước khi triển khai:

| Phạm vi | Owner đề xuất | Công cụ còn lại |
| --- | --- | --- |
| VPC, subnet, firewall, IAM, cluster và node pool | Terraform cloud provider | Không quản lý cùng resource |
| Namespace platform hoặc ứng dụng | Chọn Terraform hoặc GitOps cho từng namespace | Chỉ tham chiếu, không khai báo lại |
| GitOps controller và thành phần bootstrap | Terraform + Helm trong giai đoạn bootstrap | GitOps quản lý ứng dụng sau khi bàn giao |
| Một platform chart độc lập | Terraform + Helm hoặc GitOps | Không dùng cả hai cho cùng release |
| Ứng dụng nghiệp vụ | GitOps | Terraform chỉ quản lý hạ tầng phụ trợ ngoài object ứng dụng |
| CRD và custom resources | Chỉ định owner theo từng nhóm API | Tránh hai nguồn cùng cập nhật cùng object |

Ownership được xác định theo object cụ thể, không chỉ theo namespace hoặc tên ứng dụng. Nếu nhiều team dùng chung namespace, cần quy ước rõ ai quản lý từng Deployment, Service, Secret và ConfigMap.

## 3. Chọn mô hình phối hợp phù hợp

Có ba mô hình thường gặp:

| Mô hình | Terraform quản lý | Helm/GitOps quản lý | Phù hợp khi |
| --- | --- | --- | --- |
| Terraform + Helm | Cluster và các Helm release được khai báo trong HCL | Helm release được Terraform gọi | Số release ít, quy trình thay đổi tập trung ở Terraform |
| Terraform bootstrap + GitOps | Cluster, node pool, IAM, GitOps controller và cấu hình bootstrap | GitOps quản lý platform app và workload | Muốn reconciliation liên tục và review ứng dụng qua Git |
| Mô hình kết hợp có phân vùng | Hạ tầng nền và một số release platform riêng | GitOps quản lý workload được phân công | Nền tảng có nhiều nhóm và ranh giới ownership rõ |

Không chọn mô hình chỉ dựa trên công cụ quen thuộc. Hãy xem ai chịu trách nhiệm cập nhật chart, ai review manifest, ai xử lý drift, ai có quyền truy cập cluster và cách rollback được thực hiện.

## 4. Mô hình Terraform quản lý Helm release

Trong mô hình này, Terraform sử dụng Helm provider để cài và nâng cấp từng release. Terraform state ghi nhận release; thay đổi chart version hoặc values đi qua pull request Terraform.

Ví dụ:

```hcl
terraform {
  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.17"
    }
  }
}

provider "helm" {
  kubernetes {
    config_path = var.kubeconfig_path
  }
}

resource "helm_release" "metrics_agent" {
  name       = "metrics-agent"
  repository = "https://charts.example.invalid/platform"
  chart      = "metrics-agent"
  version    = "1.8.2"
  namespace  = "observability"

  create_namespace = true
  atomic            = true
  wait              = true
  timeout           = 600

  values = [
    yamlencode({
      replicas = 2
    })
  ]
}
```

Đây là ví dụ minh họa cấu trúc. Trong dự án thật, thay repository mẫu bằng registry đã được phê duyệt, pin chart version, pin Helm provider qua lock file và bảo vệ kubeconfig/credential. Values cần nằm trong repository và được review cùng thay đổi.

Thuộc tính `create_namespace = true` giúp Helm tạo namespace khi cài release, nhưng không tạo một resource namespace riêng trong Terraform state. Nếu cần Terraform quản lý rõ vòng đời namespace, hãy khai báo resource `kubernetes_namespace_v1` riêng, tham chiếu tên namespace từ release và đặt `create_namespace = false`. Nếu namespace do GitOps sở hữu, để GitOps tạo và quản lý nó.

Khi dùng mô hình này, không tạo Argo CD Application hoặc Flux HelmRelease để quản lý cùng chart release. Nếu GitOps cần quản lý ứng dụng, hãy chuyển owner theo một quy trình bàn giao có chủ đích.

## 5. Khi nào nên để GitOps quản lý Helm chart?

GitOps phù hợp khi nhóm muốn thay đổi ứng dụng qua repository, có reconciliation liên tục và cần lịch sử đồng bộ độc lập với lần chạy Terraform.

Trong mô hình Argo CD:

- Terraform tạo cluster và các quyền cần thiết.
- Terraform có thể cài Argo CD controller bằng một Helm release bootstrap.
- Argo CD đọc repository cấu hình platform/application.
- Argo CD tạo và quản lý chart hoặc manifest thuộc phạm vi được giao.
- Team ứng dụng review pull request GitOps thay vì sửa trực tiếp cluster.

Với Flux, mô hình tương tự có thể dùng GitRepository, Kustomization và HelmRelease. Dù controller khác nhau, nguyên tắc ownership vẫn giống nhau: Terraform không tiếp tục khai báo những object mà controller đang reconcile.

## 6. Tách Terraform root module theo vòng đời

Một cách tổ chức hữu ích là tách hạ tầng nền và cấu hình trong cluster thành các root module hoặc pipeline riêng:

```text
platform/
  infrastructure/
    cluster/
      main.tf
      outputs.tf
      state/
  bootstrap/
    gitops-controller/
      main.tf
      values/
  gitops/
    clusters/
      production/
        applications/
        platform/
```

Ví dụ:

- infrastructure/cluster quản lý network, cluster, node group và IAM.
- bootstrap/gitops-controller cài controller ban đầu và cấp thông tin kết nối.
- gitops/clusters/production là repository hoặc thư mục mà controller theo dõi.

Các root module có state riêng giúp phân định lifecycle và quyền. Không chia nhỏ chỉ để tạo thêm state; mỗi ranh giới cần có owner, dependency, backend, quyền truy cập và quy trình destroy rõ ràng.

## 7. Bootstrap GitOps controller bằng Terraform

Khi cluster chưa có controller, Terraform có thể tạo cluster trước rồi cài Argo CD hoặc Flux bằng Helm provider. Đây là bước bootstrap: Terraform tạo thành phần giúp GitOps bắt đầu hoạt động.

Ví dụ cài Argo CD:

```hcl
resource "helm_release" "argocd" {
  name       = "argocd"
  repository = "https://argoproj.github.io/argo-helm"
  chart      = "argo-cd"
  version    = var.argocd_chart_version
  namespace  = "argocd"

  create_namespace = true
  atomic            = true
  wait              = true
  timeout           = 900
}
```

Terraform sở hữu Helm release argocd trong ví dụ này. Sau khi controller hoạt động, Argo CD có thể quản lý các Application và workload khác. Không tạo một Argo CD Application để cài lại chính release argocd nếu release bootstrap vẫn do Terraform sở hữu.

Với cluster mới, bảo đảm API server sẵn sàng và provider có thể xác thực trước khi Helm release chạy. depends_on có thể biểu đạt phụ thuộc tài nguyên Terraform, nhưng không thay thế readiness check của Kubernetes API hoặc kiểm tra controller đã healthy.

## 8. Bàn giao quyền sở hữu từ Terraform sang GitOps

Một số tổ chức muốn ban đầu cài chart bằng Terraform, sau đó để GitOps quản lý. Handover phải có kế hoạch vì cả hai công cụ có thể cùng ghi tài nguyên trong giai đoạn chuyển tiếp.

Quy trình bàn giao an toàn:

1. Xác định release và toàn bộ Kubernetes object do release tạo.
2. Chuẩn bị manifest/Helm source trong GitOps repository với cấu hình tương đương.
3. Tắt auto-sync hoặc prune tạm thời trong giai đoạn kiểm tra nếu cần.
4. So sánh rendered manifest và object đang chạy.
5. Chọn thời điểm chuyển owner và quy trình import/adopt phù hợp với controller.
6. Ngừng Terraform quản lý release theo cách không uninstall tài nguyên ngoài ý muốn.
7. Xác nhận GitOps nhận diện resource, sync/health ổn định và không tạo thay đổi không mong muốn.
8. Cập nhật ownership inventory và tài liệu vận hành.

Không đơn giản xóa helm_release khỏi HCL rồi apply nếu thao tác đó khiến provider uninstall release. Cũng không để Terraform và GitOps cùng reconcile trong thời gian dài. Với Helm provider, cần xem xét lifecycle, state và cơ chế uninstall/retain của version provider đang dùng trước khi chọn cách chuyển giao.

Nếu không có quy trình adopt được kiểm chứng cho loại resource hoặc controller, hãy lập kế hoạch migration riêng trong môi trường thử nghiệm trước khi chuyển production.

## 9. Không để Terraform và GitOps cùng quản lý một Helm release

Hai mô hình sau cần được xem là hai lựa chọn owner:

**Terraform owner**

```hcl
resource "helm_release" "payments" {
  name       = "payments"
  chart      = "payments"
  repository = var.chart_repository
  version    = var.chart_version
  namespace  = "payments"
}
```

**GitOps owner**

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments
  namespace: argocd
spec:
  source:
    repoURL: https://git.example.invalid/platform/apps.git
    path: charts/payments
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: payments
```

Đây là hai ví dụ lựa chọn. Nếu Argo CD Application quản lý chart payments, Terraform không nên đồng thời khai báo helm_release.payments. Nếu Terraform quản lý release, GitOps không nên quản lý cùng chart hoặc các object con của release đó.

Trong ví dụ, `targetRevision: main` theo dõi đầu branch và có thể thay đổi khi có commit mới. Đây là lựa chọn hợp lý cho continuous delivery nếu branch được bảo vệ và mọi commit đi qua review. Khi cần tái hiện một lần phát hành chính xác, có thể dùng tag phát hành bất biến hoặc commit SHA đã được phê duyệt; ghi revision thực tế vào evidence của lần sync.

## 10. Phân quyền namespace rõ ràng

Namespace là một Kubernetes object và cũng là ranh giới tổ chức thường dùng cho RBAC, quota và network policy. Hãy chọn owner:

- Terraform tạo namespace nền như argocd hoặc observability.
- Hoặc GitOps tạo namespace của ứng dụng và quản lý toàn bộ policy đi kèm.
- Nếu namespace do Terraform tạo, GitOps chỉ triển khai workload bên trong; không khai báo lại namespace cùng tên trong repository.
- Nếu GitOps sở hữu namespace, Terraform chỉ tham chiếu tên/ID khi cần cấu hình hạ tầng liên quan.

Không nên dùng create_namespace = true trong nhiều Helm release cùng trỏ vào một namespace nếu không rõ ai chịu trách nhiệm vòng đời namespace. Việc uninstall một release không nên làm mất namespace hoặc dữ liệu dùng chung.

## 11. Quản lý CRD và custom resources

CRD định nghĩa một loại API mới; custom resource (CR) là object sử dụng API đó. Nhiều operator chart cài CRD và controller, sau đó các nhóm khác tạo CR để cấu hình operator.

Ví dụ:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: externalsecrets.external-secrets.io
spec:
  group: external-secrets.io
  scope: Namespaced
  names:
    plural: externalsecrets
    singular: externalsecret
    kind: ExternalSecret
```

Nếu Terraform/Helm cài operator và GitOps tạo CR, hãy xác định thứ tự:

1. CRD được cài và API server đăng ký API.
2. Controller/operator được khởi chạy và healthy.
3. GitOps mới sync custom resources.

Không để Terraform và GitOps cùng quản lý một CRD. Việc nâng cấp hoặc xóa CRD có thể ảnh hưởng tất cả custom resources thuộc loại đó. Trước khi xóa CRD, phải kiểm kê CR, backup dữ liệu cần thiết và hiểu hành vi cascade của Kubernetes.

Một số chart không tự nâng cấp CRD khi Helm upgrade. Đọc tài liệu chart và quy trình nâng cấp CRD; không giả định đổi chart version là CRD đã được cập nhật.

## 12. Xử lý thứ tự phụ thuộc giữa Terraform và GitOps

Terraform có thể bảo đảm thứ tự giữa các resource trong cùng graph bằng reference hoặc depends_on. Tuy nhiên, GitOps reconciliation là hoạt động bất đồng bộ sau khi apply kết thúc.

Ví dụ chuỗi:

```mermaid
flowchart TD
  A[Terraform tạo network và cluster] --> B[Kiểm tra Kubernetes API ready]
  B --> C[Terraform cài GitOps controller]
  C --> D[Kiểm tra controller healthy]
  D --> E[Controller đọc Git repository]
  E --> F[Sync CRD và platform operator]
  F --> G[Sync ứng dụng phụ thuộc CRD]
  G --> H[Health và sync verification]
```

Không chỉ dựa vào thứ tự resource Terraform để kết luận ứng dụng đã sẵn sàng. Pipeline cần đợi trạng thái controller và workload theo health criteria rõ ràng.

Nếu một lần apply tạo cluster và controller ngay lập tức, provider có thể gặp lỗi khi API chưa sẵn sàng. Với môi trường lớn, tách thành các giai đoạn hoặc pipeline để có điểm kiểm tra rõ ràng.

## 13. Tránh tranh chấp values và manifest

Chart values có thể đặt replica count, image, resource requests, service type, ingress, annotation và nhiều thuộc tính khác. Nếu Terraform truyền values cho Helm release trong khi GitOps quản lý cùng chart, mỗi lần sync có thể thay giá trị theo nguồn khác.

Với Helm owner là Terraform:

- Đặt values trong file version control.
- Pin chart version.
- Review diff values cùng HCL.
- Không sửa trực tiếp release bằng lệnh Helm ngoài pipeline.
- Ghi rõ các giá trị do môi trường cung cấp và cách bảo vệ secret.

Với GitOps owner:

- Lưu values trong repository GitOps.
- Dùng commit hoặc tag có review.
- Tránh thay trực tiếp bằng kubectl edit hoặc helm upgrade.
- Dùng sealed/encrypted secret hoặc secret manager integration theo chuẩn tổ chức.

Không dùng hai file values ở hai hệ thống khác nhau để điều khiển cùng một release.

## 14. Quản lý secret trong Helm và GitOps

Helm values, Kubernetes Secret và Terraform state đều có thể chứa dữ liệu nhạy cảm. Thuộc tính sensitive trong Terraform chủ yếu che giá trị trong một số đầu ra; nó không tự xóa giá trị khỏi state.

Nguyên tắc:

- Không commit plaintext secret vào HCL, values YAML hoặc GitOps repository.
- Dùng secret manager và workload identity khi có thể.
- Nếu cần mã hóa secret trong Git, dùng cơ chế được tổ chức phê duyệt và quản lý key riêng.
- Hạn chế quyền đọc Terraform state và Helm release metadata.
- Không in secret trong CI logs hoặc rendered manifest artifact.
- Xác định rõ controller nào được phép đọc secret và namespace nào được phép dùng.

Nếu Terraform tạo một Secret để GitOps đọc, Terraform là owner của Secret đó. Nếu External Secrets Operator tạo Secret từ secret manager, GitOps nên quản lý ExternalSecret/SecretStore và operator tạo Secret theo thiết kế. Không để Terraform đồng thời khai báo cùng Secret.

## 15. Quản lý RBAC và quyền controller

GitOps controller thường cần quyền đọc Git, đọc Kubernetes API và tạo/cập nhật object trong một hoặc nhiều namespace. Quyền cluster-admin toàn cluster làm tăng tác động nếu repository hoặc controller bị xâm phạm.

Nên:

- Tách controller theo trust boundary nếu cần.
- Giới hạn destination namespace và cluster.
- Dùng RBAC tối thiểu theo resource/API group.
- Tách quyền sync production khỏi quyền phát triển.
- Bảo vệ repository credentials và webhook secrets.
- Ghi audit log cho thay đổi Application, source và sync operation.
- Review quyền của Helm chart cài controller.

Terraform quản lý IAM hoặc cloud identity dùng để kết nối cluster; GitOps controller sử dụng service account/RBAC trong cluster. Đây là hai lớp quyền khác nhau, cần được ghi nhận riêng.

## 16. Kiểm soát drift theo owner

Drift cần được xử lý theo hệ thống đang sở hữu object:

| Object owner | Nơi phát hiện drift | Cách xử lý |
| --- | --- | --- |
| Terraform | Terraform refresh/plan | Review diff và apply HCL đã duyệt |
| Terraform + Helm provider | Terraform plan và Helm release state | Cập nhật chart/values qua HCL |
| Argo CD | Application sync status và diff | Sửa Git source hoặc xử lý thay đổi ngoài ý muốn |
| Flux | Kustomization/HelmRelease status | Sửa Git source và để controller reconcile |

Nếu GitOps tự sửa object do người vận hành thay trực tiếp, đó là hành vi reconciliation theo thiết kế. Nếu Terraform cũng theo dõi cùng object, hai hệ thống có thể tạo vòng lặp. Cách xử lý là sửa ownership boundary, không chỉ thêm ignore_changes để che diff.

## 17. Không dùng ignore_changes để che xung đột ownership

Terraform lifecycle.ignore_changes có thể hữu ích khi một thuộc tính được một hệ thống bên ngoài quản lý có chủ đích và ranh giới đó được tài liệu hóa. Tuy nhiên, dùng nó để bỏ qua hàng loạt thuộc tính mà GitOps đang thay đổi có thể che drift và làm reviewer mất khả năng biết Terraform còn quản lý gì.

Trước khi thêm ignore rule, trả lời:

- Thuộc tính nào Terraform thực sự sở hữu?
- Hệ thống nào được phép thay đổi thuộc tính bị bỏ qua?
- Ai review thay đổi đó?
- Làm sao phát hiện giá trị vượt policy?
- Có thể chuyển hẳn object sang một owner duy nhất không?

Nếu hai công cụ cùng quản lý cùng object, hãy giải quyết ownership trước. Ignore rule không chuyển ownership trong state hoặc controller.

## 18. Nâng cấp chart và controller có kiểm soát

Nâng cấp Helm chart có thể thay đổi Deployment, Service, RBAC, CRD, webhook hoặc default values. Quy trình nên gồm:

1. Đọc release notes và migration guide.
2. Kiểm tra thay đổi chart version và dependency chart.
3. So sánh values mặc định và values override.
4. Xác định CRD có thay đổi hay không.
5. Kiểm tra compatibility với Kubernetes version.
6. Chạy test trong cluster thử nghiệm.
7. Review rendered manifest và policy result.
8. Rollout theo môi trường hoặc nhóm nhỏ.
9. Kiểm tra health, sync status và logs.
10. Ghi lại chart version, commit và kết quả.

Nếu Terraform sở hữu release, nâng cấp qua HCL/plan/apply. Nếu GitOps sở hữu, cập nhật chart version trong repository GitOps. Không cập nhật cùng chart ở cả hai nơi.

## 19. Xử lý rollback

Rollback phụ thuộc owner:

- Terraform + Helm: có thể rollback qua Terraform bằng cách đưa chart version/values về bản đã được duyệt, hoặc dùng Helm rollback chỉ khi quy trình state và Terraform được đồng bộ sau đó.
- Argo CD/Flux: revert commit Git hoặc pin về revision/chart version trước đó để controller reconcile.
- Cluster infrastructure: rollback theo provider resource và state, đánh giá tác động tới node, network và workload.

Không dùng helm rollback thủ công cho release do Terraform quản lý mà không có quy trình đồng bộ state. Không sửa trực tiếp resource do GitOps quản lý rồi kỳ vọng thay đổi tồn tại sau lần reconcile tiếp theo.

Rollback không phải lúc nào cũng khôi phục được dữ liệu. Database migration, persistent volume và CRD schema cần kế hoạch backup/restore riêng.

## 20. Teardown theo thứ tự ngược của dependency

Destroy cluster khi GitOps controller vẫn quản lý workload có thể làm pipeline mất khả năng dọn dẹp hoặc tạo trạng thái không rõ ràng. Trước khi xóa:

1. Dừng thay đổi mới và xác định phạm vi teardown.
2. Dọn workload do GitOps quản lý hoặc suspend reconciliation theo quy trình.
3. Xác nhận persistent data và backup đã được xử lý.
4. Gỡ platform operator và custom resources theo thứ tự phụ thuộc.
5. Gỡ GitOps controller nếu không còn workload cần quản lý.
6. Gỡ bootstrap Helm release theo owner.
7. Sau cùng mới destroy cluster, node pool và network nếu được phê duyệt.

Đặc biệt cẩn trọng với CRD: xóa CRD có thể làm mất tất cả custom resource cùng loại. Không giả định uninstall Helm chart luôn giữ hoặc luôn xóa CRD; hành vi phụ thuộc chart và cách đóng gói.

## 21. Tổ chức pipeline triển khai

Một pipeline có thể chia thành các giai đoạn:

| Giai đoạn | Công việc | Bằng chứng cần có |
| --- | --- | --- |
| Infrastructure | Plan/apply network, IAM, cluster, node pool | Terraform plan, approval, state reference |
| Bootstrap | Cài GitOps controller và cấu hình truy cập Git | Helm release version, controller health |
| GitOps sync | Controller đồng bộ platform/app từ repository | Commit SHA, sync/health status |
| Verification | Kiểm tra workload, CRD, service và policy | Test result, event, health check |
| Teardown/rollback | Thực hiện theo ownership và dependency | Change record, backup, operation log |

Pipeline cần đợi readiness giữa các giai đoạn. Một lệnh Terraform apply hoàn tất không có nghĩa GitOps đã sync xong mọi ứng dụng.

## 22. Kiểm tra trước khi đưa ứng dụng vào GitOps

Trước khi tạo Argo CD Application hoặc Flux Kustomization/HelmRelease, kiểm tra:

- Namespace và owner của namespace đã rõ.
- Chart/repository source được tin cậy và version/revision được pin.
- Không có Terraform Helm release quản lý cùng chart.
- Không có Terraform Kubernetes resource trùng với manifest trong Git.
- CRD và controller dependency đã sẵn sàng.
- Service account/RBAC có quyền tối thiểu.
- Secret source đã được xác định.
- Sync, prune và self-heal policy phù hợp với mức rủi ro.
- Health check và rollback path đã được thử.

Đặc biệt, bật prune có thể xóa object không còn trong Git source. Trước khi bật, xác minh repository chứa đầy đủ object mà controller được quyền quản lý và không có object dùng chung ngoài phạm vi.

## 23. Ví dụ ownership inventory

Một inventory ngắn có thể giúp team review trước khi apply:

| Resource hoặc release | Owner | Source of truth | Ghi chú |
| --- | --- | --- | --- |
| Managed Kubernetes cluster | Terraform | HCL và Terraform state | Cloud provider |
| Node group | Terraform | HCL và Terraform state | Capacity và instance type |
| Namespace argocd | Terraform bootstrap | HCL/Helm release | Không khai báo lại trong GitOps |
| Argo CD controller | Terraform + Helm | Helm chart version và values | Bootstrap owner |
| Namespace payments | GitOps | Git repository | Argo CD tạo và quản lý |
| Deployment payments-api | GitOps | Git repository | Không có Terraform resource trùng |
| ExternalSecret payments-db | GitOps | Git repository | Operator tạo Kubernetes Secret |
| Secret payments-db | External Secrets Operator | Secret manager | Không khai báo trong Terraform |

Inventory là tài liệu vận hành cần cập nhật khi ownership thay đổi. Nó không thay thế state hoặc controller status, nhưng giúp nhóm biết nơi cần sửa khi có drift.

## 24. Các lỗi thường gặp

**Terraform và Argo CD cùng cài một chart.** Cả hai có thể cập nhật resource do cùng chart tạo. Chọn một owner cho release.

**Terraform xóa Helm release bootstrap khi GitOps đã phụ thuộc vào nó.** Controller có thể ngừng reconcile. Xác định thứ tự teardown và ownership trước khi destroy.

**Tạo namespace ở nhiều nơi.** Terraform, Helm và GitOps có thể cùng tạo hoặc xóa namespace. Chỉ định một owner.

**Tạo CR trước khi CRD sẵn sàng.** API server chưa nhận API mới hoặc operator chưa hoạt động. Tách giai đoạn và kiểm tra readiness.

**Bật prune mà không kiểm tra phạm vi.** GitOps có thể xóa object không còn trong repository. Review source và destination trước khi bật.

**Dùng ignore_changes để che drift.** Vấn đề ownership vẫn tồn tại và diff quan trọng bị ẩn. Sửa ranh giới quản lý.

**Dùng Helm CLI để sửa release do Terraform quản lý.** Terraform state có thể không phản ánh thay đổi. Thực hiện qua owner đã chọn hoặc có quy trình đồng bộ rõ ràng.

**Cho rằng Terraform apply đồng nghĩa ứng dụng đã healthy.** GitOps sync và workload readiness diễn ra bất đồng bộ. Thêm bước verification.

## 25. Checklist trước khi triển khai

- [ ] Có ownership inventory cho cluster, namespace, release và object.
- [ ] Mỗi Kubernetes object chỉ có một owner khai báo.
- [ ] Terraform quản lý hạ tầng nền và bootstrap đúng phạm vi.
- [ ] Mỗi Helm release do Terraform quản lý có chart version và values được pin.
- [ ] GitOps không cài lại Helm release do Terraform sở hữu.
- [ ] GitOps repository không khai báo object do Terraform quản lý.
- [ ] Namespace có owner và lifecycle rõ ràng.
- [ ] CRD được cài trước custom resources và có kế hoạch nâng cấp.
- [ ] Secret có nguồn và quyền truy cập rõ ràng.
- [ ] Controller RBAC theo least privilege.
- [ ] Sync/prune/self-heal policy đã được review.
- [ ] Drift được xử lý tại hệ thống sở hữu object.
- [ ] Rollback và teardown theo thứ tự dependency.
- [ ] Pipeline có readiness check giữa Terraform và GitOps.
- [ ] Có log, commit, version và approval để truy vết thay đổi.

## 26. Tự kiểm tra mức độ hiểu bài

1. Terraform, Helm và GitOps khác nhau ở cách lưu và reconcile trạng thái như thế nào?
2. Vì sao một Kubernetes object không nên có hai owner khai báo?
3. Khi nào Terraform nên quản lý Helm release?
4. Khi nào nên để Argo CD hoặc Flux quản lý chart?
5. Terraform có thể bootstrap GitOps controller theo cách nào?
6. Quy trình bàn giao Helm release sang GitOps cần kiểm tra gì?
7. Vì sao namespace và CRD cần ownership riêng?
8. Thứ tự CRD, operator và custom resource nên được tổ chức ra sao?
9. Vì sao Terraform depends_on không chứng minh GitOps workload đã healthy?
10. Drift nên được sửa ở Terraform hay GitOps?
11. Vì sao ignore_changes không giải quyết được tranh chấp ownership?
12. Teardown cluster cần diễn ra theo thứ tự nào để tránh bỏ lại resource hoặc mất dữ liệu?

Khi trả lời được các câu hỏi này, người học có thể phân chia trách nhiệm giữa Terraform, Helm và GitOps, bootstrap controller có kiểm soát, tránh hai hệ thống cùng reconcile một object và vận hành nâng cấp, rollback, drift cũng như teardown theo đúng owner.
