# Đánh giá khi nào nên giao việc quản lý liên tục cho controller chuyên trách

Terraform mô tả trạng thái mong muốn của hạ tầng và tạo plan để đưa tài nguyên về cấu hình đã khai báo. Kubernetes controllers đảm nhiệm một kiểu công việc khác: chúng liên tục quan sát trạng thái cluster, so sánh với trạng thái mong muốn và thực hiện hành động để duy trì hoặc khôi phục trạng thái đó. Khi quản lý Kubernetes bằng Terraform, cần quyết định phần nào nên thuộc Terraform và phần nào nên giao cho controller chuyên trách.

Terraform phù hợp với việc tạo nền tảng, cấu hình ban đầu và các tài nguyên có vòng đời tương đối rõ ràng như cluster, node pool, namespace, RBAC nền tảng, storage class hoặc cài đặt controller. Những workload cần tự mở rộng, tự phục hồi, điều phối rollout, quản lý replica hoặc xử lý nghiệp vụ liên tục thường phù hợp hơn với controller Kubernetes như Deployment controller, StatefulSet controller, HPA, Cluster Autoscaler, operator hoặc GitOps controller.

Việc giao quyền phải có ranh giới rõ. Nếu Terraform và controller cùng cố quản lý một trường hoặc cùng ghi một resource, chúng có thể liên tục ghi đè lẫn nhau, tạo plan nhiễu hoặc làm hệ thống không ổn định. Thiết kế tốt xác định một owner cho mỗi resource và từng nhóm field, quy định cách bàn giao, kiểm tra trạng thái sau bàn giao và bảo vệ vòng đời của CRD, custom resource cùng dữ liệu liên quan.

Sau bài học này, người học có thể:

- Giải thích vòng lặp reconciliation của Kubernetes controller.
- Phân biệt lần apply của Terraform với việc điều chỉnh trạng thái liên tục của controller.
- Đánh giá resource nào nên do Terraform quản lý và resource nào nên giao cho controller.
- Nhận diện vai trò của Deployment, StatefulSet, DaemonSet, Job, HPA, Cluster Autoscaler, operator và GitOps controller.
- Thiết kế ranh giới ownership giữa Terraform, Kubernetes controller và GitOps.
- Tránh xung đột field ownership, server-side apply và `ignore_changes`.
- Cài đặt controller, CRD và custom resource theo đúng thứ tự phụ thuộc.
- Bàn giao resource đang được Terraform quản lý cho controller mà không vô tình xóa workload.
- Kiểm thử reconciliation, health, drift, deletion và rollback.

## 1. Hai cách duy trì trạng thái mong muốn

Terraform và Kubernetes controller đều sử dụng mô hình khai báo, nhưng chu kỳ hoạt động khác nhau.

Terraform thường chạy khi có yêu cầu từ CLI, CI/CD, VCS hoặc API. Trong một run, Terraform đọc configuration, state và thông tin provider, tạo plan rồi thực hiện apply nếu được chấp thuận. Khi run kết thúc, Terraform không tự chạy liên tục để sửa mọi thay đổi bên ngoài; cần có một run tiếp theo để phát hiện và xử lý drift.

Kubernetes controller chạy như một thành phần dài hạn trong cluster. Controller theo dõi các object liên quan qua API server, nhận event hoặc thực hiện quan sát định kỳ, so sánh trạng thái hiện tại với spec và cập nhật resource để đạt trạng thái mong muốn. Khi Pod bị lỗi hoặc replica count thay đổi, controller có thể hành động mà không cần một pipeline Terraform mới.

| Đặc điểm | Terraform | Kubernetes controller |
| --- | --- | --- |
| Chu kỳ | Theo run: plan/apply. | Liên tục qua reconciliation loop. |
| Nguồn mong muốn | HCL, variables, modules và state. | Kubernetes API objects, CRs hoặc nguồn khai báo mà controller theo dõi. |
| Phản ứng với lỗi runtime | Thường cần run tiếp theo hoặc hệ thống ngoài kích hoạt. | Có thể tự điều chỉnh khi phát hiện trạng thái lệch. |
| Phạm vi phổ biến | Hạ tầng, nền tảng, bootstrap và cấu hình có vòng đời được điều phối. | Replica, rollout, scheduling, autoscaling và nghiệp vụ vận hành liên tục. |
| Bằng chứng | Plan, apply result, state và run history. | Object status, events, controller logs và metrics. |
| Rủi ro chính | Plan stale, drift, state ownership và replacement ngoài ý muốn. | Reconcile loop lỗi, quyền quá rộng, cấu hình xung đột và controller outage. |

Không có quy tắc rằng Terraform chỉ quản lý cloud infrastructure hoặc controller chỉ quản lý application. Terraform có thể tạo Kubernetes objects; controller có thể quản lý cả hạ tầng thông qua operator. Cần chọn owner theo vòng đời và hành vi cần duy trì.

## 2. Vòng lặp reconciliation của Kubernetes

Một controller thường thực hiện các bước sau:

1. Theo dõi object hoặc event liên quan.
2. Đọc desired state từ spec hoặc custom resource.
3. Đọc actual state từ Kubernetes API hoặc hệ thống bên ngoài.
4. So sánh hai trạng thái.
5. Tạo hành động cần thiết để giảm khác biệt.
6. Cập nhật status, event hoặc condition.
7. Tiếp tục quan sát để xử lý thay đổi tiếp theo.

```mermaid
flowchart TD
    A[Desired state in Kubernetes API] --> C[Controller observes object]
    B[Actual cluster state] --> C
    C --> D{States match?}
    D -- Yes --> E[Report healthy status]
    D -- No --> F[Reconcile resources]
    F --> G[Update actual state]
    G --> H[Update status / emit events]
    H --> C
    E --> C
```

Ví dụ, một Deployment khai báo `replicas: 3`. Deployment controller theo dõi ReplicaSet và Pods. Nếu một Pod bị xóa hoặc node gặp sự cố, controller tạo Pod thay thế để duy trì số replica mong muốn. Terraform không cần chạy lại chỉ để tạo Pod thay thế vì việc đó thuộc trách nhiệm của controller.

### Desired state và status

Kubernetes object thường tách:

- `spec`: trạng thái hoặc cấu hình mong muốn do user/controller đặt.
- `status`: trạng thái quan sát được, thường được controller cập nhật.

Terraform nên tránh cố ghi status do controller quản lý. Việc đưa status hoặc field do controller sinh ra vào nguồn khai báo có thể tạo diff liên tục hoặc xung đột ownership.

### Reconciliation không phải lúc nào cũng thành công

Controller có thể không đạt desired state nếu thiếu quota, image không tải được, node không đủ tài nguyên, webhook lỗi, API bên ngoài không sẵn sàng hoặc RBAC thiếu quyền. Reconciliation loop tiếp tục thử theo backoff hoặc logic riêng; nó không đảm bảo hệ thống luôn hội tụ nếu điều kiện bên ngoài không cho phép.

Vì vậy, cần quan sát controller health, conditions, events, logs và metrics. Chỉ thấy object tồn tại không chứng minh controller đang hoạt động bình thường.

## 3. Khi nào nên giao cho controller chuyên trách?

Nên cân nhắc giao việc quản lý liên tục cho controller khi workload cần phản ứng với thay đổi runtime, duy trì invariant hoặc thực hiện quy trình vận hành lặp lại.

Các dấu hiệu phù hợp:

- Replica cần được duy trì khi Pod hoặc node bị lỗi.
- Workload cần rollout theo batch, health check và rollback.
- Số replica cần thay đổi theo CPU, memory hoặc custom metrics.
- Node capacity cần tự điều chỉnh theo Pod scheduling demand.
- Resource có quan hệ nghiệp vụ phức tạp và cần tạo nhiều object phụ thuộc.
- Cấu hình cần được đồng bộ liên tục từ Git hoặc một nguồn mong muốn khác.
- Hệ thống cần tự phục hồi sau thay đổi ngoài dự kiến.
- Một API chuyên biệt cung cấp lifecycle controller tốt hơn việc tự quản lý nhiều object cấp thấp.

Terraform thường phù hợp hơn khi:

- Resource thay đổi ít và có lifecycle rõ ràng.
- Thay đổi cần review, approval và audit theo release.
- Resource là nền tảng hoặc bootstrap dependency cho controller.
- Việc tự động điều chỉnh liên tục không phải yêu cầu của workload.
- Team muốn kiểm soát thay đổi theo plan/apply thay vì cho phép controller tự thay đổi ngay khi quan sát được sự lệch.

### Ma trận quyết định

| Câu hỏi | Nghiêng về Terraform | Nghiêng về controller |
| --- | --- | --- |
| Trạng thái có cần được sửa liên tục khi runtime thay đổi? | Không. | Có. |
| Thay đổi có được gom thành release và approval? | Có. | Có thể, nhưng controller xử lý trạng thái sau release. |
| Cần tự phục hồi Pod/replica? | Không nên tự viết vòng lặp bằng Terraform. | Có. |
| Có nghiệp vụ domain-specific cần điều phối nhiều resource? | Chỉ bootstrap hoặc cấu hình đầu vào. | Operator chuyên trách phù hợp. |
| Có nguồn Git cần đồng bộ liên tục? | Terraform có thể tạo bootstrap. | GitOps controller quản lý workload sau đó. |
| Resource là cluster, node pool hoặc quyền nền tảng? | Thường phù hợp. | Một số operator có thể quản lý nếu được thiết kế rõ. |

Đây là hướng dẫn quyết định, không phải phân loại cứng. Có thể dùng cả hai nếu ranh giới ownership không chồng lấn.

## 4. Các controller Kubernetes phổ biến

| Controller | Trách nhiệm chính | Vì sao phù hợp quản lý liên tục |
| --- | --- | --- |
| Deployment controller | Duy trì ReplicaSet và số Pod cho ứng dụng stateless; hỗ trợ rollout. | Tự thay Pod lỗi và điều phối rollout theo strategy. |
| StatefulSet controller | Duy trì Pod có identity ổn định và thứ tự triển khai/xóa. | Quản lý identity, ordinal và volume claim template. |
| DaemonSet controller | Đảm bảo Pod chạy trên các node phù hợp. | Tự cập nhật Pod khi node được thêm hoặc loại bỏ. |
| Job controller | Đảm bảo số lần thực thi task hoàn tất theo cấu hình. | Theo dõi completion, retry và Pod của job. |
| CronJob controller | Tạo Job theo lịch. | Quản lý lịch chạy và chính sách lịch sử. |
| HPA controller | Điều chỉnh replica theo metrics. | Phản ứng với tải thay đổi trong runtime. |
| Cluster Autoscaler | Điều chỉnh node capacity theo Pod không scheduling được và mức sử dụng. | Phản ứng với nhu cầu capacity của cluster. |
| Operator | Quản lý ứng dụng/dịch vụ theo domain-specific API. | Thực hiện lifecycle phức tạp như database, backup hoặc upgrade. |
| GitOps controller | Đồng bộ resource từ Git hoặc source khai báo. | Liên tục phát hiện và reconcile khác biệt với nguồn mong muốn. |

Controller có thể được tích hợp sẵn trong Kubernetes hoặc được cài như extension. Operator và GitOps controller thường thêm CRD/API riêng, RBAC và logic vận hành riêng.

## 5. Ví dụ: giao replica count cho HPA

Giả sử một API workload cần tối thiểu 2 Pod và có thể tăng lên 10 Pod khi CPU utilization cao. Terraform có thể tạo Deployment và HPA, nhưng sau khi HPA được kích hoạt, HPA controller phải là owner của replica count.

Deployment có thể được tạo bằng Terraform:

```hcl
resource "kubernetes_deployment_v1" "api" {
  metadata {
    name      = "orders-api"
    namespace = "orders"
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "orders-api"
      }
    }

    template {
      metadata {
        labels = {
          app = "orders-api"
        }
      }

      spec {
        container {
          name  = "api"
          image = var.api_image

          resources {
            requests = {
              cpu    = "250m"
              memory = "256Mi"
            }
          }
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [spec[0].replicas]
  }
}
```

HPA được khai báo riêng:

```hcl
resource "kubernetes_horizontal_pod_autoscaler_v2" "api" {
  metadata {
    name      = "orders-api"
    namespace = "orders"
  }

  spec {
    min_replicas = 2
    max_replicas = 10

    scale_target_ref {
      api_version = "apps/v1"
      kind        = "Deployment"
      name        = kubernetes_deployment_v1.api.metadata[0].name
    }

    metric {
      type = "Resource"

      resource {
        name = "cpu"

        target {
          type                = "Utilization"
          average_utilization = 70
        }
      }
    }
  }
}
```

Trong ví dụ, Terraform tạo Deployment và HPA object. HPA controller đọc metrics rồi cập nhật scale của Deployment trong khoảng 2–10 replica. `ignore_changes` minh họa việc Terraform không liên tục đặt lại replica count về giá trị ban đầu sau khi HPA điều chỉnh.

Đường dẫn nested attribute trong `ignore_changes` phụ thuộc schema của Kubernetes provider và phiên bản đang dùng. Cần kiểm tra provider version đã ghim. Nếu provider hỗ trợ cách biểu diễn không quản lý replica field ngay từ đầu, có thể ưu tiên cách đó. Không dùng `ignore_changes = all` để che toàn bộ drift.

### HPA cần các điều kiện vận hành

- Metrics API hoặc metrics adapter phải hoạt động.
- Container cần khai báo CPU/memory requests phù hợp nếu dùng utilization target.
- Cluster phải có đủ node capacity hoặc autoscaler phù hợp.
- Min/max replica phải phù hợp với budget và service capacity.
- Readiness/liveness probes và rollout strategy cần được cấu hình.
- Hệ thống phải quan sát được scaling events và saturation.

Nếu HPA không có metrics hoặc workload không có resource requests phù hợp, autoscaling có thể không hoạt động như mong muốn dù Terraform apply thành công.

## 6. Ví dụ: Terraform cài operator, operator quản lý custom resource

Một operator thường cung cấp CRD để mô tả đối tượng nghiệp vụ, rồi chạy controller để tạo và duy trì các Kubernetes objects hoặc external resources liên quan.

Ví dụ database operator:

```text
Terraform
  ├── tạo namespace database-system
  ├── cài database operator và CRD
  └── tạo custom resource Database (hoặc bàn giao CR cho GitOps)

Database operator
  ├── quan sát Database custom resource
  ├── tạo StatefulSet/Service/Secret theo contract
  ├── điều phối backup và failover
  └── cập nhật status/conditions
```

Terraform có thể cài operator bằng Helm:

```hcl
resource "kubernetes_namespace_v1" "database_system" {
  metadata {
    name = "database-system"
  }
}

resource "helm_release" "database_operator" {
  name       = "database-operator"
  repository = var.operator_chart_repository
  chart      = "database-operator"
  version    = var.operator_chart_version
  namespace  = kubernetes_namespace_v1.database_system.metadata[0].name

  wait    = true
  timeout = 600
}
```

Sau khi CRD đã được cài và API server nhận schema, custom resource có thể được tạo theo manifest phù hợp:

```hcl
resource "kubernetes_manifest" "orders_database" {
  manifest = {
    apiVersion = "database.example.io/v1"
    kind       = "Database"

    metadata = {
      name      = "orders"
      namespace = "orders"
    }

    spec = {
      replicas = 3
      storage = {
        size = "100Gi"
      }
      backup = {
        enabled = true
      }
    }
  }
}
```

Đây là ví dụ minh họa CRD giả định; tên API, kind và schema phải lấy từ tài liệu operator đang dùng.

### Lưu ý thứ tự CRD và custom resource

`depends_on` có thể mô tả thứ tự giữa Helm release và custom resource, nhưng một số provider cần đọc schema CRD ngay ở thời điểm plan. Nếu CRD chưa tồn tại trong API server, Terraform có thể không lập được plan cho `kubernetes_manifest` dù dependency được khai báo.

Một cách triển khai an toàn là chia bootstrap thành hai giai đoạn:

1. Cài CRD và operator, chờ API server nhận CRD và controller sẵn sàng.
2. Tạo custom resource sau khi schema đã có thể được discovery.

Có thể dùng workspace/module riêng hoặc pipeline stage riêng cho hai giai đoạn. Không giả định `depends_on` luôn giải quyết được discovery-time dependency.

### Operator sở hữu resource con

Sau khi custom resource được tạo, operator có thể sinh StatefulSet, Service, PVC, Secret hoặc các object khác. Nếu operator là owner của các resource con, không khai báo lại cùng các object đó trong Terraform. Terraform nên quản lý custom resource ở cấp API mà operator công bố, còn operator chịu trách nhiệm cho implementation details.

## 7. Ví dụ: GitOps controller quản lý workload

GitOps controller như Argo CD hoặc Flux liên tục so sánh trạng thái trong Git với trạng thái cluster. Khi có thay đổi được chấp nhận trong repository, controller đồng bộ manifest/Helm/Kustomize theo policy.

Một ranh giới thường dùng:

| Thành phần | Owner đề xuất |
| --- | --- |
| Cluster, node pool, network và identity nền tảng | Terraform hoặc cloud platform automation. |
| Namespace nền tảng, RBAC bootstrap và cài GitOps controller | Terraform/platform bootstrap. |
| Application Deployment, Service, ConfigMap và workload policy | GitOps controller. |
| Replica count do HPA điều chỉnh | HPA controller. |
| Custom resource do operator định nghĩa | GitOps hoặc Terraform tạo CR; operator quản lý resource con. |

Nếu Terraform và Argo CD cùng quản lý một Deployment, hai hệ thống có thể liên tục sửa manifest theo hai nguồn mong muốn. Khi đó một bên có thể hoàn tác thay đổi của bên kia hoặc Terraform plan liên tục báo diff.

### Bootstrap GitOps

Terraform có thể cài GitOps controller và tạo một root application/bootstrap object trỏ tới repository platform. Từ thời điểm đó, GitOps controller quản lý các workload nằm trong phạm vi repo/path được chỉ định.

Phải xác định rõ bootstrap object nào vẫn thuộc Terraform. Không để Terraform tiếp tục quản lý mọi child application mà GitOps sinh ra nếu chúng đã được giao ownership.

### Prune và deletion policy

GitOps controller có thể được cấu hình tự xóa resource khi manifest bị loại khỏi source. Trước khi bật prune, cần xác định resource nào có dữ liệu bền vững, resource nào có finalizer và ai có quyền xóa. Một thao tác xóa file Git có thể trở thành hành động xóa workload thật.

## 8. Ranh giới ownership giữa Terraform và controller

Một quy tắc quan trọng là mỗi resource hoặc field quan trọng phải có owner rõ ràng. Ownership có thể được phân chia ở mức resource hoặc field, nhưng càng nhiều writer trên cùng một field thì càng khó dự đoán kết quả.

Ví dụ phân công:

| Resource/field | Owner | Terraform làm gì? |
| --- | --- | --- |
| Managed Kubernetes cluster | Terraform/cloud platform | Tạo, cấu hình và nâng cấp theo release. |
| Node pool | Terraform hoặc cluster autoscaler integration theo thiết kế | Quản lý cấu hình pool; tránh xung đột với autoscaler. |
| Namespace nền tảng | Terraform | Tạo và quản lý labels/annotations nền tảng. |
| Deployment image/version | GitOps hoặc Terraform, chọn một | Không cùng lúc quản lý cùng manifest. |
| Deployment replica count | HPA | Không liên tục ghi đè giá trị HPA điều chỉnh. |
| Pod instances | Deployment/StatefulSet/DaemonSet controller | Không quản lý từng Pod bằng Terraform. |
| Database custom resource | Terraform hoặc GitOps | Tạo CR và quản lý input spec nếu đây là owner đã chọn. |
| StatefulSet/Service/PVC do operator sinh | Operator | Không khai báo lại resource con. |
| CRD và operator release | Terraform/platform bootstrap | Cài, nâng cấp và quản lý phiên bản theo lifecycle. |

### Ownership ở mức field

Một resource có thể có nhiều actor quản lý các field khác nhau. Ví dụ Terraform quản lý image, ports và labels của Deployment; HPA quản lý replicas; Kubernetes controllers cập nhật status. Cách này cần provider hỗ trợ field-level ownership phù hợp và cần test sau mỗi lần nâng cấp provider/controller.

Nếu không thể chia field an toàn, hãy chuyển ownership của toàn resource cho một hệ thống. Tránh để hai nguồn cùng ghi toàn bộ object spec.

## 9. Tránh xung đột giữa Terraform và controller

Các triệu chứng xung đột thường gặp:

- Terraform plan liên tục muốn đổi một field mà controller vừa cập nhật.
- Controller liên tục revert một field do Terraform apply.
- GitOps báo OutOfSync dù Terraform run thành công.
- HPA scale lên nhưng lần apply Terraform tiếp theo đưa replica về số cũ.
- Operator ghi đè Service/StatefulSet do custom resource quy định.
- Terraform destroy resource con mà operator vẫn cần.

### Cách xử lý

1. Xác định actor nào thực sự cần kiểm soát field/resource.
2. Chọn một owner có thẩm quyền cuối cùng.
3. Thu hẹp Terraform configuration vào phần thuộc trách nhiệm của Terraform.
4. Cấu hình controller/GitOps theo cùng ownership contract.
5. Dùng server-side apply field ownership nếu phù hợp với API/provider.
6. Chỉ dùng `ignore_changes` cho field đã bàn giao rõ ràng.
7. Kiểm tra plan, managed fields, controller events và GitOps diff sau thay đổi.

### `ignore_changes` không phải cách sửa mọi xung đột

`ignore_changes` yêu cầu Terraform bỏ qua một số thay đổi khi lập plan. Nó không tắt controller, không chuyển ownership trên Kubernetes API và không bảo đảm controller có quyền hợp lệ để quản lý field đó.

Nếu dùng `ignore_changes`, ghi rõ:

- Field nào bị bỏ qua.
- Controller nào là owner.
- Ai chịu trách nhiệm kiểm tra giá trị runtime.
- Cách phát hiện controller ngừng hoạt động.
- Cách bàn giao lại ownership nếu controller bị gỡ.

Không dùng `ignore_changes = all` để làm plan xanh trong khi ownership chưa rõ.

## 10. Server-side apply và field ownership

Kubernetes server-side apply theo dõi field ownership trong `metadata.managedFields`. Một field manager gửi apply request cho các field mà nó sở hữu. Nếu manager khác cố ghi một field đã có owner, API server có thể báo conflict trừ khi caller thực hiện force ownership theo quyền và chủ đích phù hợp.

Điều này giúp phát hiện xung đột thay vì để hai hệ thống âm thầm ghi đè. Tuy nhiên, không phải mọi Terraform provider/resource đều sử dụng server-side apply theo cùng cách. Cần đọc tài liệu provider, kiểm tra `field_manager` nếu resource hỗ trợ và xác minh hành vi trong cluster test.

### Ví dụ xung đột field

- Terraform apply đặt `spec.replicas = 3`.
- HPA controller điều chỉnh `spec.replicas = 6` theo metrics.
- Terraform run sau cố đặt lại 3.
- HPA lại tăng lên 6.

Kết quả có thể là plan nhiễu hoặc scaling dao động. Giải pháp là xác định HPA làm owner của replicas và cấu hình Terraform không ghi field đó sau khi handoff.

### Managed fields không thay thế ownership design

`managedFields` là bằng chứng hữu ích về field manager, nhưng một object vẫn có thể bị quản lý không nhất quán nếu nhiều manager được cấp quyền ghi cùng field hoặc cấu hình force conflicts. Hãy review cả source of truth, RBAC và hành vi controller.

## 11. CRD và custom resource cần lifecycle riêng

CRD mở rộng Kubernetes API bằng một loại object mới. Operator thường cài CRD và controller tương ứng. Custom resource (CR) là instance của loại API đó.

Một chuỗi phụ thuộc điển hình:

1. Namespace/operator prerequisites.
2. CRD được đăng ký trong API server.
3. Controller deployment sẵn sàng và có RBAC.
4. Custom resource được tạo.
5. Operator reconcile và tạo resource con.
6. Status/conditions báo kết quả.

Khi xóa, thứ tự thường cần được xem xét ngược lại: xử lý custom resources và dữ liệu trước, sau đó mới gỡ controller/CRD. Nếu xóa CRD khi còn custom resource, dữ liệu API có thể bị mất hoặc controller không còn khả năng xử lý finalizer.

### Finalizer và deletion

Operator có thể thêm finalizer để hoàn tất cleanup trước khi Kubernetes xóa custom resource. Nếu controller bị gỡ trước khi xử lý finalizer, object có thể kẹt ở trạng thái Terminating.

Trước khi destroy operator:

- Kiểm tra custom resources còn tồn tại.
- Xác định dữ liệu ngoài cluster có cần giữ không.
- Xác nhận backup và export cần thiết.
- Chờ finalizer hoàn tất theo quy trình operator.
- Chỉ gỡ CRD khi đã xử lý toàn bộ CR và retention requirements.

Không xóa finalizer thủ công chỉ để Terraform destroy hoàn tất nếu chưa hiểu cleanup mà finalizer đang bảo vệ.

## 12. Chọn controller theo loại công việc

| Nhu cầu | Cơ chế phù hợp | Terraform thường quản lý |
| --- | --- | --- |
| Giữ số Pod stateless và rollout | Deployment controller | Deployment spec hoặc cài workload theo ownership đã chọn. |
| Giữ identity và volume cho stateful workload | StatefulSet controller | StatefulSet/CR input và storage class nền tảng. |
| Chạy Pod trên mỗi node | DaemonSet controller | DaemonSet spec hoặc Helm/GitOps package. |
| Điều chỉnh replica theo metrics | HPA | HPA object, metrics infrastructure và workload baseline. |
| Thêm/bớt node theo scheduling demand | Cluster Autoscaler hoặc node autoscaling service | Cluster/node pool và IAM/network prerequisites. |
| Backup/restore database theo domain | Database operator | Operator, CRD, policy và custom resource input. |
| Đồng bộ workload từ Git | Argo CD/Flux | Bootstrap controller và quyền truy cập repository. |
| Cấp certificate tự động | cert-manager | Cài controller, issuer prerequisites và RBAC. |
| Cấp secret từ external vault | External Secrets Operator hoặc CSI driver | Cài controller, identity và secret store access. |

Controller chuyên trách cần được đánh giá theo độ trưởng thành, support lifecycle, khả năng upgrade, backup/restore, RBAC và observability. Không cài operator chỉ vì có CRD; phải có owner vận hành và runbook.

## 13. Terraform quản lý nền tảng, controller quản lý workload

Một kiến trúc thường gặp là Terraform tạo nền tảng và cài các controller, còn controller chịu trách nhiệm cho workload runtime.

```mermaid
flowchart TD
    T[Terraform root module] --> C[Managed Kubernetes cluster]
    T --> N[Namespaces / RBAC / storage classes]
    T --> G[Install GitOps controller]
    T --> O[Install operators and CRDs]
    G --> W[Application manifests from Git]
    O --> R[Custom resources]
    W --> D[Deployment / Service / Config]
    D --> H[Deployment and HPA controllers]
    R --> S[Operator-managed StatefulSet / PVC / Service]
```

Trong mô hình này:

- Terraform quản lý cloud cluster, network, node pools và bootstrap dependencies.
- Terraform có thể tạo namespace, RBAC và storage classes nền tảng.
- Terraform cài GitOps controller hoặc operator theo phiên bản được ghim.
- GitOps controller quản lý workload manifests trong repository.
- HPA điều chỉnh replica theo metrics.
- Operator quản lý resource con theo custom resource contract.

Điều quan trọng là không để Terraform tiếp tục quản lý cùng workload manifest sau khi GitOps đã nhận ownership.

## 14. Handoff resource từ Terraform sang controller

Chuyển ownership cần có kế hoạch vì Terraform state đang giữ mapping giữa resource address và remote object. Nếu xóa resource block khỏi HCL trong khi state vẫn quản lý, plan có thể đề xuất destroy object. Nếu controller bắt đầu quản lý trước khi Terraform ngừng ghi, hai bên có thể xung đột.

Một quy trình handoff an toàn:

1. **Lập inventory:** xác định resource address, Kubernetes object identity, fields và dependencies.
2. **Chọn owner mới:** controller/GitOps nào sẽ quản lý object hoặc field?
3. **So khớp desired state:** đưa manifest/spec vào nguồn của controller sao cho tương đương trạng thái hiện tại.
4. **Kiểm tra RBAC và field ownership:** xác nhận controller có quyền và không ghi đè field ngoài scope.
5. **Chuẩn bị change window:** có backup/export và rollback plan.
6. **Thực hiện handoff:** theo cơ chế adoption/import hoặc ngừng Terraform quản lý mapping mà không xóa remote object.
7. **Bật reconciliation:** controller bắt đầu quản lý object.
8. **Xác minh:** object không bị recreate ngoài ý muốn, controller healthy và status đạt yêu cầu.
9. **Kiểm tra Terraform plan:** Terraform không còn đề xuất thay đổi object đã bàn giao.
10. **Ghi ownership record:** resource/field, owner, thời điểm và người chịu trách nhiệm.

### Ngừng Terraform quản lý không đồng nghĩa xóa object

Nếu cần loại một resource khỏi Terraform state nhưng giữ Kubernetes object để controller tiếp nhận, phải dùng quy trình state handoff phù hợp. `terraform state rm` loại mapping khỏi state mà không gọi API xóa object; tuy nhiên, đây là thao tác nhạy cảm, cần xác nhận address và remote object trước khi thực hiện. Nếu chỉ xóa block khỏi HCL mà không xử lý state, Terraform thường sẽ đề xuất destroy.

Không chạy `terraform state rm` như bước mặc định cho mọi controller. Một số provider/controller có quy trình adoption riêng; ưu tiên cách được hỗ trợ và ghi rõ owner sau handoff.

### Bàn giao một field thay vì toàn object

Nếu chỉ chuyển replica count cho HPA, có thể giữ Terraform ownership của các field còn lại và bỏ quản lý field replicas theo cách provider hỗ trợ. Cần kiểm tra managed fields và plan sau handoff để chắc chắn Terraform không còn ghi đè giá trị của HPA.

## 15. Quản lý drift khi có controller

Khi controller hoạt động, trạng thái runtime có thể thay đổi thường xuyên. Không phải mọi khác biệt giữa HCL và live object đều là drift cần Terraform sửa.

Phân loại:

- **Expected controller change:** HPA thay replica count, Deployment controller thay Pod/ReplicaSet, operator cập nhật status.
- **Unexpected manual change:** người dùng sửa field ngoài quy trình hoặc controller khác ghi đè ngoài ownership.
- **Terraform-owned drift:** field thuộc Terraform bị thay đổi ngoài Terraform.
- **Controller health issue:** controller không reconcile nên actual state lệch desired state.
- **Schema/provider normalization:** provider và API server chuẩn hóa giá trị khác nhau.

Trước khi apply plan sửa khác biệt, xác định field owner. Nếu HPA là owner của replicas, không nên apply để đưa replicas về giá trị ban đầu. Nếu Terraform là owner của namespace label và label bị sửa thủ công, Terraform có thể cần reconcile sau khi xác minh change policy.

### Không dùng một plan duy nhất để đánh giá mọi drift

Terraform plan cho biết cách provider nhìn thấy khác biệt ở resource mà Terraform quản lý. Controller status/events cho biết quá trình reconciliation. GitOps diff cho biết khác biệt giữa Git và cluster. Mỗi công cụ quan sát một lớp khác nhau; cần kết hợp để tìm nguyên nhân.

## 16. Quan sát controller và xác nhận hội tụ

Sau khi giao ownership, cần xác minh controller thực sự hoạt động.

Các nguồn bằng chứng:

- `status.conditions` của custom resource hoặc workload.
- Kubernetes events liên quan đến reconcile, scheduling, rollout và failure.
- Controller logs và metrics.
- Deployment/StatefulSet available/ready replicas.
- HPA current/desired metrics và scaling conditions.
- GitOps sync/health status.
- Operator-specific status, observed generation và reconciliation errors.
- Resource con do controller tạo và owner references.

### `observedGeneration`

Một số controller ghi `status.observedGeneration` để cho biết generation nào của spec đã được xử lý. Nếu `metadata.generation` lớn hơn `status.observedGeneration` trong thời gian dài, controller có thể chưa xử lý cấu hình mới hoặc đang gặp lỗi. Cách diễn giải cụ thể phụ thuộc controller; không phải mọi controller đều triển khai field này giống nhau.

### Health không chỉ là Pod Running

Controller Pod có thể Running nhưng không reconcile do RBAC thiếu, webhook lỗi, API dependency không truy cập được hoặc queue bị nghẽn. Cần kiểm tra readiness, logs, events, metrics và status của resource mà controller quản lý.

## 17. RBAC và security boundary của controller

Controller thường cần quyền đọc/ghi Kubernetes resources. Một operator có thể có quyền trên toàn cluster, nhưng không nên cấp cluster-admin mặc định nếu chỉ quản lý một namespace hoặc một nhóm API.

Review quyền:

- Controller cần watch/list/get những resource nào?
- Controller cần create/update/patch/delete resource nào?
- Có cần cluster-scoped permissions hay chỉ namespaced Role?
- Có cần quyền đọc Secret? Nếu có, namespace và loại secret nào?
- Service account có thể impersonate hoặc truy cập external identity nào?
- Admission webhook có thể chặn request của workload khác không?
- Controller có thể xóa resource hoặc dữ liệu ngoài phạm vi không?

Terraform có thể quản lý Role, RoleBinding, ServiceAccount và các prerequisite. Khi cài chart/operator, kiểm tra RBAC được tạo từ chart và tắt quyền không cần thiết theo cấu hình được hỗ trợ.

### Controller là một thành phần có quyền thay đổi production

Một controller bị cấu hình sai hoặc bị xâm nhập có thể reconcile liên tục và sửa/xóa resource. Cần pin version, review image provenance, giới hạn network egress, bảo vệ webhook, theo dõi upgrade và có quy trình thu hồi quyền.

## 18. Versioning và upgrade controller/CRD

Controller và CRD có schema/lifecycle riêng. Upgrade có thể thay đổi:

- CRD schema và validation.
- Conversion webhook và stored versions.
- RBAC requirements.
- Default values hoặc reconcile behavior.
- API version của custom resources.
- Cách controller migrate status hoặc external data.

Trước khi upgrade:

1. Đọc compatibility matrix và upgrade guide.
2. Kiểm tra CRD version và stored versions.
3. Backup/export custom resources và dữ liệu ngoài cluster.
4. Test upgrade trên staging.
5. Xác nhận conversion webhook và RBAC.
6. Kiểm tra controller health và reconciliation sau upgrade.
7. Chỉ sau đó promote sang production.

Terraform có thể pin Helm chart version và quản lý rollout của controller, nhưng không tự chứng minh custom resources đã được migrate an toàn. Cần test theo quy trình của operator.

## 19. Deletion order và bảo vệ dữ liệu

Khi gỡ controller/operator, thứ tự xóa rất quan trọng. Nếu controller quản lý database hoặc storage, xóa controller/CRD trước có thể khiến custom resources và finalizers không còn được xử lý.

Một thứ tự tham khảo:

1. Dừng tạo custom resource mới.
2. Xác định custom resources còn tồn tại và dữ liệu cần giữ.
3. Backup/export dữ liệu theo quy trình ứng dụng.
4. Thực hiện delete hoặc migration custom resources theo hướng dẫn operator.
5. Chờ finalizer và cleanup hoàn tất.
6. Xác minh external resources đã được giữ/xóa đúng policy.
7. Gỡ controller release.
8. Chỉ gỡ CRD sau khi không còn CR cần quản lý và retention đã được xử lý.

Không giả định `terraform destroy` sẽ biết thứ tự nghiệp vụ đúng cho mọi operator. Terraform graph chỉ biết dependency được biểu diễn trong cấu hình; external finalizer và asynchronous cleanup có thể cần bước xác minh riêng.

## 20. Kiểm thử controller handoff

Nên kiểm thử cả cấu hình, reconciliation và failure behavior.

| Loại kiểm thử | Mục tiêu | Bằng chứng |
| --- | --- | --- |
| Static validation | HCL, Helm values và manifests hợp lệ. | fmt/validate/schema checks. |
| Plan review | Terraform chỉ thay đổi resource thuộc ownership của nó. | Plan không có destroy/replacement ngoài ý muốn. |
| Controller installation | CRD, deployment, RBAC và webhook sẵn sàng. | CRD Established, Pod ready, webhook healthy. |
| Reconciliation test | Controller đạt desired state. | Conditions, observed generation, resource con. |
| Self-healing test | Xóa Pod hoặc thay đổi runtime có kiểm soát. | Controller tạo lại trạng thái mong muốn. |
| Conflict test | Thay đổi field được giao cho controller. | Terraform không ghi đè; controller reconcile đúng. |
| Negative RBAC test | Controller không truy cập ngoài scope. | API request ngoài phạm vi bị từ chối. |
| Upgrade test | CRD/controller nâng cấp an toàn. | Stored versions, conversion và workload health. |
| Deletion test | Finalizer và data retention đúng. | Cleanup record và dữ liệu được giữ theo policy. |

### Test trên staging trước production

Không thử handoff ownership trực tiếp trên production lần đầu. Dùng cluster staging có cùng phiên bản Kubernetes/provider/controller và một workload đại diện. Kiểm tra cả plan trước/sau khi bật controller.

## 21. Tình huống nên giữ Terraform làm owner

Không phải resource nào trong Kubernetes cũng cần controller chuyên trách. Terraform có thể tiếp tục quản lý:

- Namespace và labels/annotations nền tảng thay đổi theo release.
- ResourceQuota và LimitRange do platform team quản lý.
- RBAC bootstrap và service account cho thành phần nền tảng.
- StorageClass hoặc cấu hình cluster-level ít thay đổi.
- Helm release cài controller/operator.
- Custom resource đầu vào nếu lifecycle thay đổi theo release và không có controller khác ghi spec đó.
- Resource cấu hình có ownership rõ và không cần reconcile runtime riêng.

Nếu Terraform quản lý một ConfigMap tĩnh hoặc policy ít thay đổi, thêm controller chỉ làm tăng operational overhead. Chọn controller khi lợi ích của reconciliation lớn hơn chi phí cài đặt, bảo mật, nâng cấp và quan sát.

## 22. Tình huống nên giao controller chuyên trách

Nên giao controller khi cần:

- Duy trì replica và tự phục hồi workload.
- Autoscale theo metrics hoặc scheduling demand.
- Rollout liên tục với health criteria.
- Điều phối database, message broker hoặc service có stateful lifecycle phức tạp.
- Backup/restore và failover theo domain-specific policy.
- Đồng bộ workload từ Git theo mô hình GitOps.
- Cấp certificate, external secret hoặc storage attachment theo event.
- Quản lý tài nguyên có trạng thái thay đổi nhanh và cần phản ứng trong thời gian ngắn.

Điều kiện cần có trước khi giao:

- Controller được duy trì và có tài liệu vận hành.
- RBAC/network permissions có thể giới hạn.
- Có observability và alerting.
- Có quy trình upgrade/rollback.
- Có owner chịu trách nhiệm khi reconcile thất bại.
- Có cách backup/restore và xử lý deletion.
- Ownership với Terraform/GitOps được ghi rõ.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Terraform liên tục reset replicas | Terraform và HPA cùng ghi `spec.replicas`. | Chuyển ownership replicas cho HPA và cấu hình provider không ghi field đó. |
| GitOps liên tục báo OutOfSync | Terraform và GitOps cùng quản lý một object hoặc field. | Chọn một owner; dừng writer còn lại sau handoff có kiểm soát. |
| Operator không tạo resource con | CRD/controller chưa sẵn sàng, RBAC thiếu hoặc CR spec sai. | Kiểm tra CRD, events, controller logs và conditions. |
| Terraform không plan được custom resource | CRD chưa được discovery tại thời điểm plan. | Tách bootstrap CRD/operator và CR thành hai giai đoạn. |
| Custom resource kẹt Terminating | Finalizer không được controller xử lý. | Khôi phục controller/permission và làm theo runbook trước khi can thiệp finalizer. |
| Xóa operator làm mất khả năng quản lý dữ liệu | Controller/CRD bị gỡ trước khi xử lý CR và backup. | Phục hồi thứ tự deletion, backup và retention process. |
| Controller Pod Running nhưng không reconcile | RBAC, webhook, API dependency hoặc queue lỗi. | Kiểm tra logs, metrics, events và controller conditions. |
| Terraform plan có nhiều diff status | Provider cố quản lý field do controller cập nhật. | Tách spec/status ownership và kiểm tra provider schema. |
| `ignore_changes` che giấu thay đổi quan trọng | Bỏ qua field quá rộng hoặc không có owner. | Thu hẹp ignore list, ghi owner và tạo monitor cho field. |
| HPA không scale | Metrics API thiếu, requests không phù hợp hoặc metric query lỗi. | Kiểm tra HPA conditions, metrics và resource requests. |
| Cluster Autoscaler không thêm node | Quota, node group limits, scheduling constraint hoặc cloud permission. | Kiểm tra unschedulable Pods, autoscaler logs và node pool config. |
| Controller upgrade làm CR không tương thích | CRD schema/conversion hoặc stored version thay đổi. | Kiểm tra compatibility, backup và thử upgrade staging. |

## 24. Quy trình quyết định và bàn giao ownership

1. **Mô tả nhu cầu:** resource cần duy trì liên tục, tự phục hồi, autoscale hay đồng bộ?
2. **Đánh giá controller:** maturity, support, security, upgrade, backup và observability.
3. **Xác định ownership:** resource owner và field owner giữa Terraform, controller và GitOps.
4. **Kiểm tra dependency:** cluster, namespace, CRD, webhook, RBAC và network access.
5. **Chuẩn bị manifest:** desired state của controller phải phản ánh trạng thái đã được review.
6. **Lập kế hoạch handoff:** adoption/import, state mapping, rollout và rollback.
7. **Cài controller:** pin version, giới hạn quyền và xác minh readiness.
8. **Bàn giao object/field:** tránh hai writer cùng lúc; giữ resource và dữ liệu cần thiết.
9. **Kiểm tra reconciliation:** conditions, events, logs, metrics và resource con.
10. **Kiểm tra Terraform plan:** không còn diff ngoài phạm vi Terraform.
11. **Kiểm thử failure:** self-healing, controller restart, RBAC deny và deletion.
12. **Ghi ownership record:** owner, field, nguồn mong muốn, runbook và escalation path.
13. **Theo dõi:** alert cho reconcile failures, drift và controller health.

## 25. Checklist review

**Lựa chọn controller**

- Có nhu cầu reconcile liên tục hoặc phản ứng runtime không?
- Controller có được duy trì, hỗ trợ và có compatibility matrix không?
- Lợi ích có lớn hơn chi phí vận hành và security overhead không?

**Ownership**

- Terraform, GitOps và controller có owner rõ cho từng resource/field không?
- Có resource nào bị hai hệ thống cùng quản lý không?
- `ignore_changes` có giới hạn đúng field và có owner thay thế không?
- Spec và status có được phân tách đúng không?

**Bootstrap và lifecycle**

- CRD đã sẵn sàng trước khi tạo custom resource chưa?
- Operator/GitOps version có được pin không?
- RBAC và network permissions có tối thiểu không?
- Finalizer, deletion order và data retention đã được xác định chưa?
- Có backup và rollback plan không?

**Vận hành**

- Controller health, conditions, events, logs và metrics có được quan sát không?
- Có test self-healing và negative RBAC không?
- Terraform plan sau handoff có ổn định không?
- Có quy trình upgrade CRD/controller không?
- Có owner và runbook khi reconciliation thất bại không?

## Kết luận

Terraform phù hợp để quản lý nền tảng và các thay đổi được điều phối theo plan/apply. Kubernetes controller phù hợp với công việc cần quan sát và điều chỉnh trạng thái liên tục như replica, rollout, autoscaling, GitOps và lifecycle nghiệp vụ của operator. Hãy giao controller khi workload thực sự cần reconciliation, controller đủ tin cậy và tổ chức có khả năng vận hành nó. Quan trọng nhất là thiết lập một owner rõ cho mỗi resource và field, cài CRD/controller theo đúng thứ tự, bàn giao mà không xóa nhầm object, rồi xác minh reconciliation và Terraform plan sau handoff. Ranh giới ownership rõ giúp Terraform và Kubernetes controllers bổ sung cho nhau thay vì liên tục ghi đè lẫn nhau.
