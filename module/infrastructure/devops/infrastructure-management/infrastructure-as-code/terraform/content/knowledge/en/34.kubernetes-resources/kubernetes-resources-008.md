# Kiểm tra thứ tự hủy để tránh mất API trước khi dọn tài nguyên phụ thuộc

Kubernetes provider cần Kubernetes API server hoạt động để đọc, cập nhật và xóa các object như namespace, deployment, service, ingress, custom resource và Helm release. Nếu Terraform xóa cluster hoặc làm mất đường truy cập API trước khi dọn các object này, các thao tác destroy còn lại có thể thất bại. State khi đó vẫn còn những resource chưa xóa được, trong khi control plane mà provider cần đã biến mất.

Terraform xây dựng dependency graph và thường hủy resource theo thứ tự ngược với thứ tự tạo: resource phụ thuộc được tạo sau và hủy trước resource mà nó cần. Vì vậy, cần biểu diễn đúng quan hệ giữa workload Kubernetes và cluster, giữ controller cần thiết trong suốt quá trình cleanup, đồng thời tổ chức pipeline khi cluster và workload nằm ở các root module hoặc state khác nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao Kubernetes API phải còn hoạt động trong lúc Terraform xóa Kubernetes resources.
- Mô tả cách Terraform đảo thứ tự dependency khi destroy.
- Phân biệt implicit dependency, explicit `depends_on` và dependency qua provider configuration.
- Nhận diện giới hạn khi cấu hình Kubernetes provider từ cluster được tạo trong cùng lần apply.
- Thiết kế thứ tự teardown cho cluster, node pools, add-ons, workloads và cloud resources.
- Xác định thứ tự phù hợp cho Helm releases, CRDs, custom resources, operators và admission webhooks.
- Quản lý namespace finalizers, PVC/PV, load balancers và external resources trước khi xóa cluster.
- Chọn mô hình một root module hay nhiều root/state dựa trên lifecycle và provider requirements.
- Lập kế hoạch destroy, bảo vệ dữ liệu và xử lý partial failure.
- Dùng plan, graph, runbook và pipeline orchestration để xác minh thứ tự hủy.

## 2. Vì sao API server phải còn sống?

### 2.1. Kubernetes provider gọi API để xóa object

Terraform resource của Kubernetes provider đại diện cho object được lưu trong Kubernetes API. Khi destroy, provider cần gửi request đến API server để xóa object và theo dõi trạng thái hoàn tất.

Ví dụ các resource thường cần API:

- `kubernetes_namespace` và `kubernetes_manifest`.
- `kubernetes_deployment`, `kubernetes_service` và `kubernetes_ingress_v1`.
- `kubernetes_config_map`, `kubernetes_secret` và service account.
- `helm_release` để uninstall chart và theo dõi release.
- Custom resources được quản lý bằng Kubernetes provider hoặc `kubectl` provider.

Nếu API endpoint không còn phân giải được, cluster đã bị xóa, certificate không còn hợp lệ hoặc network route bị thu hồi, provider có thể không hoàn tất thao tác delete.

### 2.2. Triệu chứng khi cluster bị xóa quá sớm

Các lỗi thường thấy trong destroy log:

- Connection refused hoặc timeout khi gọi API endpoint.
- DNS lookup thất bại vì endpoint không còn tồn tại.
- Unauthorized hoặc certificate error do identity/certificate đã bị thu hồi.
- Discovery hoặc REST mapping lỗi khi API server không phản hồi.
- Helm uninstall thất bại vì Kubernetes API không thể truy cập.
- Namespace hoặc custom resource còn finalizer nên deletion không hoàn tất.

Terraform có thể kết thúc với lỗi partial destroy. Một số cloud resources đã bị xóa, còn Kubernetes resources vẫn nằm trong state vì provider chưa xác nhận xóa thành công.

### 2.3. State không tự dọn object trong cluster đã mất

State chỉ ghi nhận Terraform quản lý object nào và thông tin cần cho các lần chạy. State không phải bản sao của Kubernetes API và không thể tự xóa object sau khi API server biến mất.

Xóa state entry bằng `terraform state rm` cũng không xóa object. Nó chỉ bỏ binding khỏi state và có thể khiến resource bị bỏ quên hoặc cần import lại nếu cluster vẫn còn.

### 2.4. Không chỉ cluster control plane mới là dependency

Cleanup có thể cần thêm các thành phần vẫn đang hoạt động:

- Network route, security group và private endpoint để kết nối API.
- Node pool hoặc controller để xử lý finalizer.
- Load balancer controller để xóa cloud load balancer do Service/Ingress tạo.
- CSI controller hoặc storage integration để detach volume.
- Operator cần thiết để xử lý custom resource finalizers.
- Admission webhook service khi API server gọi webhook trong quá trình xóa hoặc cập nhật object.

Teardown phải giữ các dependency này cho tới khi resource cần chúng đã được dọn xong.

## 3. Terraform destroy graph hoạt động như thế nào?

### 3.1. Dependency khi tạo

Nếu resource B tham chiếu thuộc tính của resource A, Terraform hiểu B phụ thuộc A. Khi apply, A phải sẵn sàng trước B.

```hcl
resource "aws_eks_cluster" "main" {
  name = "orders-prod"
  # Cluster configuration omitted
}

resource "aws_eks_addon" "network" {
  cluster_name = aws_eks_cluster.main.name
  addon_name   = "vpc-cni"
}
```

Ở ví dụ khái niệm, addon tham chiếu cluster name nên Terraform biết cluster là dependency của addon.

### 3.2. Dependency khi destroy

Khi destroy, Terraform đảo chiều quan hệ: B bị xóa trước A. Đây là điều cần thiết vì B cần A tồn tại để cleanup.

```text
Apply:
Cluster API  --->  Kubernetes workloads
   create first       create after

Destroy:
Kubernetes workloads  --->  Cluster API
      delete first          delete last
```

### 3.3. Implicit dependency

Terraform tự suy ra dependency từ tham chiếu trong argument, ví dụ subnet dùng VPC ID hoặc Kubernetes resource dùng một output từ module đã tồn tại. Đây là cách tốt nhất khi quan hệ dữ liệu thực sự được biểu diễn trong cấu hình.

### 3.4. Explicit dependency

`depends_on` khai báo quan hệ thứ tự khi không có tham chiếu dữ liệu trực tiếp nhưng một thao tác vẫn cần chờ thao tác khác.

```hcl
resource "kubernetes_namespace" "orders" {
  metadata {
    name = "orders"
  }

  # Provider must already be configured for a reachable cluster.
  depends_on = [aws_eks_cluster.main]
}
```

Ví dụ này chỉ minh họa một dependency edge trong graph. Nó không giải quyết việc cấu hình Kubernetes provider từ một cluster chưa tồn tại. Provider phải có thể khởi tạo và truy cập API tại thời điểm Terraform cần đánh giá provider configuration.

### 3.5. Không thêm depends_on một cách máy móc

`depends_on` quá rộng có thể làm plan bảo thủ, trì hoãn data source reads và tạo dependency không cần thiết. Chỉ thêm quan hệ khi có lý do vận hành rõ ràng và không thể biểu diễn bằng tham chiếu input/output thông thường.

## 4. Provider configuration là một giới hạn quan trọng

### 4.1. Provider cần endpoint và credentials trước khi gọi API

Kubernetes provider cần thông tin kết nối như API endpoint, CA certificate, authentication method và network reachability. Những giá trị này thường được cung cấp từ input, environment, workload identity hoặc metadata của cluster đã tồn tại.

### 4.2. Tránh phụ thuộc provider vào cluster tạo trong cùng apply

Một thiết kế thường gặp là tạo EKS cluster rồi trong cùng root module dùng các thuộc tính của cluster mới để cấu hình Kubernetes provider và tạo Kubernetes resources. Tuy nhiên, provider configuration có thể cần được khởi tạo trước khi Terraform thực hiện các resource actions. Nếu endpoint hoặc certificate chỉ biết sau khi cluster được tạo trong cùng apply, Terraform không thể luôn cấu hình provider đúng thời điểm.

`depends_on` trên Kubernetes resource không làm provider configuration trở thành một resource có thể khởi tạo muộn tùy ý. Vì vậy, không coi một dependency edge là giải pháp đầy đủ cho provider bootstrap.

### 4.3. Mô hình hai giai đoạn

Một mô hình dễ vận hành hơn là:

1. Root module nền tảng tạo cluster, network, identity và endpoint.
2. Apply hoàn tất, cluster API trở nên reachable.
3. Pipeline lấy endpoint/CA/identity theo cơ chế được bảo vệ.
4. Root module workload cấu hình Kubernetes/Helm provider và triển khai Kubernetes objects.

Khi teardown, chạy ngược thứ tự: dọn workload root trước, sau khi cleanup hoàn tất mới destroy cluster root.

### 4.4. Provider configuration từ dữ liệu đã có

Trong root module quản lý workload, provider có thể nhận endpoint và CA từ input variables hoặc một nguồn metadata đọc được trước khi plan:

```hcl
variable "cluster_endpoint" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "cluster_ca_certificate" {
  type      = string
  sensitive = true
}

provider "kubernetes" {
  host                   = var.cluster_endpoint
  cluster_ca_certificate = base64decode(var.cluster_ca_certificate)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", var.cluster_name]
  }
}
```

Ví dụ minh họa cấu hình provider; cần pin CLI/provider version và dùng authentication method phù hợp với môi trường. Không đưa token tĩnh vào HCL hoặc state. Provider phải có network route và IAM/RBAC permissions để truy cập cluster.

## 5. Thiết kế thứ tự teardown cho EKS và workload

### 5.1. Thứ tự tổng thể

Một thứ tự teardown thường hợp lý:

1. Ngừng nhận traffic mới hoặc chuyển workload khỏi cluster.
2. Gỡ ingress/routes hoặc thay đổi DNS theo kế hoạch cutover.
3. Xóa Kubernetes Services/Ingress để controller có thể dọn cloud load balancers.
4. Xóa application workloads, jobs và custom resources theo dependency.
5. Đợi finalizers, volume detach và external resources hoàn tất.
6. Gỡ Helm releases/operators khi custom resources đã được dọn.
7. Gỡ CRDs sau khi custom resources không còn và không còn controller cần chúng.
8. Xóa namespaces và các object còn lại.
9. Xóa cluster add-ons, node groups và các thành phần phụ thuộc theo yêu cầu provider.
10. Xóa cluster control plane.
11. Cuối cùng mới xóa network, security groups, IAM roles hoặc KMS resources nếu không còn consumer.

Thứ tự cụ thể phụ thuộc controller, storage class, managed service và kiến trúc. Kiểm tra tài liệu của từng add-on trước khi áp dụng.

### 5.2. Vì sao cần giữ cluster API tới cuối?

Kubernetes objects là resource được quản lý qua API. Nếu cluster bị xóa trước, Kubernetes provider không còn endpoint để gửi delete request. Việc xóa cluster control plane vì vậy thường là một trong các bước cuối cùng sau khi workload cleanup hoàn tất.

### 5.3. Node pools và add-ons

Không phải mọi workload cleanup đều cần worker nodes, nhưng nhiều controller và finalizer cần pod đang chạy để hoàn thành công việc. Nếu node group bị xóa quá sớm, controller có thể dừng trước khi load balancer, volume hoặc custom resource được dọn.

Giữ các node và add-ons cần thiết tới khi controller hoàn tất nhiệm vụ. Sau đó mới scale down hoặc xóa node pools theo thứ tự phù hợp.

### 5.4. Network và IAM

Cluster API có thể private-only và phụ thuộc VPC endpoints, routes, security groups hoặc DNS. Nếu xóa network trước, API server có thể vẫn tồn tại nhưng provider từ runner không thể kết nối.

IAM role, OIDC provider, KMS key và security policies cũng có thể cần cho provider authentication hoặc controller cleanup. Chỉ xóa sau khi các consumer liên quan đã dừng.

## 6. Load balancers và external cloud resources

### 6.1. Service type LoadBalancer

Kubernetes Service có thể tạo cloud load balancer thông qua controller hoặc cloud integration. Khi xóa Service, controller cần chạy và gọi cloud API để xóa load balancer.

Nếu xóa cluster hoặc controller trước, external load balancer có thể bị bỏ lại. Terraform destroy có thể không tự quản lý trực tiếp load balancer đó nếu nó được tạo bởi Kubernetes controller.

### 6.2. Ingress controller

Ingress object có thể tạo hoặc cấu hình load balancer thông qua ingress controller. Xóa ingress trước, chờ controller cập nhật external resources, sau đó mới xóa controller/chart và cluster.

### 6.3. Chờ cleanup hoàn tất

Không chỉ dựa vào việc Terraform resource delete trả về thành công nếu controller xử lý bất đồng bộ. Kiểm tra cloud inventory, controller events, load balancer status và thời gian cleanup theo tài liệu dịch vụ.

### 6.4. External resources còn sót

Nếu external resource được tạo ngoài Terraform state, cần inventory và quy trình cleanup riêng. Không giả định destroy cluster sẽ tự xóa mọi load balancer, DNS record, static IP hoặc firewall rule do controller tạo.

## 7. Helm, CRDs và custom resources

### 7.1. Custom resources phụ thuộc CRD

Custom resource chỉ có thể được API server hiểu khi CRD tương ứng còn được đăng ký. Vì vậy, khi teardown, thường cần xóa custom resource instances trước khi xóa CRD.

### 7.2. Operator có thể cần chạy để xử lý finalizers

Một số custom resources có finalizer do operator/controller quản lý. Khi xóa object, API server đánh dấu deletion timestamp và controller thực hiện cleanup trước khi bỏ finalizer.

Nếu gỡ operator hoặc chart quá sớm, finalizer có thể không được xử lý và object bị kẹt ở trạng thái Terminating. Vì vậy, giữ operator hoạt động cho tới khi các custom resources của nó đã được dọn.

### 7.3. Thứ tự thường dùng

```text
Custom resource instances
          |
          v
Operator-managed cleanup and finalizers
          |
          v
Helm release / operator deployment
          |
          v
CRD removal after no custom objects remain
```

Đây là thứ tự khái niệm. Một chart có thể quản lý CRD theo cách riêng; cần đọc chart lifecycle và hướng dẫn nâng cấp/gỡ cài đặt.

### 7.4. Helm không phải lúc nào cũng xóa CRDs

Helm 3 xử lý CRDs trong thư mục `crds/` theo semantics riêng và không tự động xóa các CRDs đó khi uninstall chart. Do đó, gỡ `helm_release` không đồng nghĩa CRD đã bị xóa.

Xác định CRD do chart, platform team hay Terraform resource riêng sở hữu. Chỉ xóa CRD sau khi xác minh không còn custom resource instances hoặc consumer khác.

### 7.5. Admission webhooks

Admission webhook configuration có thể yêu cầu API server gọi một service trong cluster khi create/update/delete object. Nếu webhook service hoặc endpoint bị gỡ trước khi object cần cleanup, request có thể thất bại, đặc biệt khi failure policy là `Fail`.

Giữ webhook service và certificate/configuration cần thiết cho tới khi các object phụ thuộc được xử lý. Nếu cần thay đổi webhook configuration để teardown, thực hiện theo runbook có kiểm soát và đánh giá tác động bảo mật.

## 8. Namespace, finalizers và storage

### 8.1. Namespace deletion có thể chờ

Khi xóa namespace, Kubernetes phải xóa hoặc xử lý các namespaced objects bên trong. Finalizers hoặc API discovery failures có thể khiến namespace ở trạng thái `Terminating` lâu hơn dự kiến.

Kiểm tra object còn tồn tại, APIService/CRD availability và controller chịu trách nhiệm finalizer. Không xóa finalizer hàng loạt chỉ để hoàn tất teardown nếu chưa hiểu resource cleanup cần làm gì.

### 8.2. PersistentVolumeClaim và PersistentVolume

PVC/PV có reclaim policy như `Delete` hoặc `Retain`, tùy StorageClass và provisioner. Xóa PVC có thể dẫn tới xóa volume backend hoặc giữ volume lại.

Trước teardown:

- Xác định dữ liệu cần giữ hay xóa.
- Kiểm tra reclaim policy và volume snapshot/backup.
- Chờ CSI controller detach volume nếu cần.
- Xác minh cloud volume đã được xóa hoặc giữ lại theo policy.
- Không destroy cluster trước khi có kế hoạch cho volume còn tồn tại.

### 8.3. Stateful workloads

Với database, queue hoặc stateful application, cần backup/export và xác minh khả năng restore trước khi xóa PVC hoặc cluster. Việc xóa Kubernetes object không đồng nghĩa dữ liệu đã được backup.

### 8.4. Storage controller

CSI controller và node plugin có thể cần hoạt động để detach hoặc cleanup volume. Giữ các thành phần này cho đến khi volume lifecycle đã hoàn tất theo yêu cầu của provider.

## 9. Mô hình một root module và nhiều root modules

### 9.1. Một root module

Khi cluster và Kubernetes objects nằm trong cùng root module và cùng state, Terraform có thể xây dependency graph chung nếu quan hệ được biểu diễn chính xác.

Ưu điểm:

- Một plan có thể hiển thị nhiều thay đổi liên quan.
- Một state quản lý resource addresses trong cùng phạm vi.
- Implicit/explicit dependencies có thể thể hiện thứ tự tạo và hủy.

Rủi ro:

- Kubernetes provider cần được cấu hình trước khi resource actions diễn ra.
- Provider config phụ thuộc cluster mới tạo có thể không dùng được trong cùng lần apply.
- State lớn hơn và blast radius rộng hơn.
- Một lỗi provider/API có thể làm teardown một phần.

### 9.2. Nhiều root modules hoặc states

Một cách tổ chức phổ biến là tách cluster foundation và Kubernetes workloads thành hai root module/state:

```text
cluster-foundation/
  VPC, IAM, EKS control plane, node groups, base add-ons

cluster-workloads/
  namespaces, Helm releases, deployments, services, CRDs, custom resources
```

Workload root nhận endpoint, CA và cluster identity từ foundation outputs hoặc publication channel. Nó chỉ chạy sau khi cluster đã được tạo và reachable.

### 9.3. Điều phối destroy giữa states

Terraform không tự tạo một transaction hay dependency graph xuyên hai state độc lập. Pipeline phải điều phối:

```text
Destroy cluster-workloads
          |
          v
Verify Kubernetes objects and external cleanup
          |
          v
Destroy cluster-foundation
```

Không chạy hai destroy jobs song song. Nếu workload destroy thất bại, dừng pipeline và giữ foundation state/cluster còn tồn tại để khắc phục.

### 9.4. Remote state không tự điều phối

`terraform_remote_state` cho phép consumer đọc root outputs, nhưng không tự bảo đảm producer được apply trước hoặc destroy sau. Pipeline vẫn cần dependency và approval rõ ràng.

## 10. Cấu hình dependency trong Terraform

### 10.1. Resource-level depends_on

Khi cùng root module và provider đã được cấu hình độc lập, có thể dùng `depends_on` để thể hiện một dependency vận hành không xuất hiện qua argument reference:

```hcl
resource "kubernetes_namespace" "orders" {
  metadata {
    name = "orders"
  }

  depends_on = [
    aws_eks_cluster.main,
  ]
}
```

Khi destroy, namespace sẽ được xử lý trước cluster theo dependency này. Nhưng provider configuration vẫn phải trỏ tới API có thể truy cập được. Đừng dựa vào `depends_on` để trì hoãn việc khởi tạo provider.

### 10.2. Module-level depends_on

Có thể khai báo dependency ở module block để module workloads phụ thuộc module cluster:

```hcl
module "workloads" {
  source = "./modules/workloads"

  cluster_endpoint = var.cluster_endpoint

  depends_on = [
    module.cluster
  ]
}
```

Module-level dependency có thể rộng và làm plan bảo thủ. Chỉ dùng khi quan hệ thực sự cần thiết; truyền outputs cụ thể thường tạo implicit dependency rõ hơn trong một graph chung.

Ví dụ này cũng giả định provider của module workloads có thể cấu hình từ thông tin đã biết khi Terraform khởi tạo provider. Nếu endpoint chỉ được tạo trong cùng apply, cân nhắc tách giai đoạn/root modules.

### 10.3. Không dùng target làm teardown strategy

`terraform destroy -target=...` hoặc apply với `-target` có thể hữu ích trong tình huống phục hồi đặc biệt, nhưng không phải cơ chế orchestration thường lệ. Targeted operations có thể bỏ qua một phần graph, tạo state trung gian và làm người vận hành tưởng rằng teardown đã hoàn tất.

Ưu tiên chia root/state theo lifecycle và điều phối pipeline có kiểm tra kết quả.

### 10.4. `prevent_destroy` không thay thế thứ tự

`lifecycle.prevent_destroy = true` có thể ngăn Terraform destroy resource khi rule còn trong configuration. Nó là guardrail chống xóa nhầm, không phải công cụ bảo đảm workload bị xóa trước cluster.

Khi xóa block khỏi configuration, guardrail có thể không còn tác dụng như mong đợi. Dùng approval, backup, plan review và teardown pipeline cùng với lifecycle rules.

## 11. Lập kế hoạch destroy an toàn

### 11.1. Xác định phạm vi

Trước khi destroy, xác định:

- Root module, backend, workspace và state ownership.
- Cluster name, endpoint và provider context.
- Kubernetes resources, Helm releases, CRDs và custom resources.
- Controllers, webhooks, CSI/CNI và managed add-ons.
- Load balancers, volumes, DNS records và external resources.
- Dữ liệu cần backup hoặc retain.
- Identity và network access cần giữ trong lúc cleanup.

### 11.2. Tạo destroy plan

```bash
terraform plan -destroy -out=workloads-destroy.tfplan
terraform show workloads-destroy.tfplan
```

Review plan để xác nhận root workload chỉ xóa đúng resources dự kiến. Nếu workload và cluster cùng state, xác minh graph và thứ tự hủy trước khi apply.

Plan file có thể chứa dữ liệu nhạy cảm; lưu trong artifact được bảo vệ và không commit vào Git.

### 11.3. Không xóa cluster trong cùng lúc workload cleanup còn chưa xác minh

Nếu dùng nhiều state, pipeline phải chờ workload destroy hoàn tất và kiểm tra API resources/external dependencies trước khi bắt đầu cluster destroy.

Nếu dùng một state, đọc plan để chắc chắn Kubernetes objects có dependency edge khiến chúng bị xóa trước cluster. Đồng thời xác minh provider vẫn kết nối được trong toàn bộ giai đoạn destroy.

### 11.4. Kiểm tra kết quả

Sau workload destroy, kiểm tra:

- Terraform state không còn các Kubernetes resources cần xóa.
- Namespaces không còn ở trạng thái Terminating.
- Helm releases và custom resources đã được xử lý.
- Load balancers và target groups do controller tạo đã được dọn.
- Volumes đã được retain/delete theo quyết định.
- Không còn finalizer hoặc webhook dependency bị bỏ lại.

Chỉ sau khi các kiểm tra cần thiết đạt mới chuyển sang destroy cluster foundation.

## 12. Quy trình teardown theo giai đoạn

### Giai đoạn A: chuẩn bị

1. Đóng băng thay đổi mới hoặc bật maintenance mode.
2. Thông báo owner và xác định thời gian teardown.
3. Backup database, persistent data và state theo policy.
4. Xác nhận workload/provider identity và API endpoint còn truy cập được.
5. Tạo plan destroy cho workload scope và review đầy đủ.

### Giai đoạn B: dọn workload

1. Ngừng traffic hoặc chuyển DNS/route.
2. Xóa Ingress và Service tạo external load balancers.
3. Chờ controller hoàn tất cleanup cloud resources.
4. Xóa application workloads và custom resources.
5. Giữ operator/controller cần thiết để xử lý finalizers.
6. Xác minh PVC/PV, snapshots và data retention.
7. Gỡ Helm releases/operators theo thứ tự.
8. Xóa CRDs khi không còn custom resource instances.
9. Xóa namespaces và object còn lại.

### Giai đoạn C: dọn cluster

1. Xác minh workload root destroy thành công.
2. Xác minh không còn controller cleanup cần API.
3. Gỡ managed add-ons và node groups theo dependency.
4. Destroy cluster control plane.
5. Xóa network/IAM/KMS dependencies sau cùng nếu không còn consumer.
6. Xác minh external resources và state cuối cùng.

### Giai đoạn D: lưu bằng chứng

- Lưu run IDs, plan summary và approval.
- Ghi nhận resource được retain và lý do.
- Xác nhận backup locations và restore owner.
- Ghi lại resource thủ công cần xử lý nếu có.
- Thu hồi credentials tạm và quyền teardown.

## 13. Xử lý partial destroy và lỗi API

### 13.1. Dừng khi API không còn reachable

Nếu Kubernetes provider không thể kết nối API trong destroy, dừng các bước tiếp theo có thể xóa thêm dependencies. Không tiếp tục destroy cluster/network chỉ để làm pipeline hoàn tất.

### 13.2. Khôi phục API access

Nếu cluster vẫn còn, khôi phục network route, DNS, certificate, IAM authentication hoặc provider credentials. Sau đó chạy lại plan để Terraform refresh và tiếp tục cleanup.

### 13.3. Nếu cluster đã bị xóa

Khi control plane đã mất, Kubernetes provider không thể xóa object qua API cũ. Cần inventory các external resources còn sót, xác định object nào đã bị cloud cleanup và object nào cần xử lý thủ công hoặc khôi phục cluster/API tạm thời nếu khả thi.

Không xóa state entries một cách hàng loạt để che lỗi. Trước `terraform state rm`, xác minh resource thật đã biến mất hoặc ownership đã được chuyển và ghi audit.

### 13.4. Finalizer bị kẹt

Kiểm tra controller logs, finalizer owner, dependent resources và API discovery. Nếu buộc phải loại bỏ finalizer thủ công, hiểu rõ cleanup nào sẽ bị bỏ qua và thực hiện theo incident/runbook có phê duyệt.

### 13.5. External load balancer hoặc volume còn tồn tại

Đối chiếu cloud inventory với Kubernetes Service/Ingress/PV records và controller events. Xóa hoặc retain theo ownership, backup và billing policy. Không giả định mọi external resource đều nằm trong Terraform state.

## 14. Những cách làm dễ gây lỗi

| Cách làm | Rủi ro | Cách tốt hơn |
|---|---|---|
| Destroy cluster trước workloads | Kubernetes API mất trước khi provider delete objects | Destroy workload trước, cluster sau |
| Xóa node pools trước controller cleanup | Controller/finalizer không còn pod để chạy | Giữ node/controller cần thiết tới khi cleanup xong |
| Gỡ operator trước custom resources | Finalizers có thể bị kẹt | Xóa custom resources khi operator còn hoạt động |
| Xóa CRD trước custom objects | API không còn schema để xử lý object | Dọn instances rồi mới xóa CRD |
| Gỡ webhook service quá sớm | API request có thể fail khi webhook unavailable | Giữ webhook service/config đến khi object phụ thuộc được dọn |
| Xóa network trước cluster | Provider mất route đến private API | Giữ network/API path tới cuối |
| Dùng `-target` làm runbook chính | Bỏ qua dependency và tạo state trung gian | Dùng dependency graph và pipeline theo lifecycle |
| Dùng `state rm` để làm sạch lỗi | Resource thật có thể bị bỏ quên | Xác minh remote object và ownership trước khi chỉnh state |
| Destroy nhiều state song song | Cluster có thể bị xóa khi workload cleanup còn chạy | Orchestrate tuần tự và gate theo kết quả |
| Cho rằng `prevent_destroy` bảo đảm an toàn tuyệt đối | Guardrail có thể không còn khi block bị xóa | Kết hợp approval, plan review và backup |

## 15. Kiểm tra thứ tự hủy bằng công cụ Terraform

### 15.1. Xem dependency graph

```bash
terraform graph -type=plan-destroy
```

Graph destroy giúp xem các dependency edges trong kế hoạch hủy. Cú pháp và graph type có thể khác theo phiên bản Terraform; kiểm tra `terraform graph -help` của CLI đã pin.

### 15.2. Đọc destroy plan

```bash
terraform plan -destroy
```

Kiểm tra các hành động delete và quan hệ phụ thuộc. Không chỉ đếm số resource dự kiến bị xóa; xác nhận cluster/API/network dependencies vẫn còn cho tới khi các resource Kubernetes đã được xử lý.

### 15.3. Xem state inventory

```bash
terraform state list
terraform state show kubernetes_namespace.orders
```

State inventory giúp xác định Terraform còn quản lý resource address nào. Nó không chứng minh object đang tồn tại hay API đang reachable; đối chiếu với cluster và provider read.

### 15.4. Kết hợp pipeline gates

Pipeline nhiều state nên có gate rõ ràng:

- Workload destroy exit thành công.
- Kiểm tra Kubernetes API và inventory không còn resources cần cleanup.
- Xác nhận external load balancers/volumes được retain hoặc delete đúng.
- Sau đó mới cho phép cluster foundation destroy.

Không chỉ dựa vào sleep cố định. Dùng polling có timeout hoặc kiểm tra trạng thái thực tế qua API/cloud inventory trong pipeline được quản trị.

## 16. Ví dụ pipeline điều phối hai root modules

```text
stage: teardown-workloads
  - select workspace: cluster-workloads-prod
  - create destroy plan
  - require review
  - apply destroy plan
  - verify namespaces, Helm releases and external cleanup

stage: teardown-cluster
  depends_on: teardown-workloads
  condition: workload_cleanup_verified
  - select workspace: cluster-foundation-prod
  - create destroy plan
  - require review
  - apply destroy plan
  - verify cluster and network cleanup
```

Đây là pseudo pipeline, không phải cú pháp của một CI vendor cụ thể. Gate `workload_cleanup_verified` phải dựa trên bằng chứng có thể kiểm tra và lưu audit, không chỉ dựa vào stage trước trả exit code 0.

## 17. Checklist review teardown

- [ ] Đúng root module, backend, workspace và state owner đã được xác nhận.
- [ ] Kubernetes API endpoint còn reachable trong suốt workload cleanup.
- [ ] Provider authentication, certificate, DNS và network route còn hợp lệ.
- [ ] Destroy graph thể hiện workloads bị xóa trước cluster.
- [ ] Cluster foundation không bị destroy song song với workload root.
- [ ] LoadBalancer Services và Ingress được xóa trước controller/cluster.
- [ ] External load balancers và DNS được xác minh sau cleanup.
- [ ] Custom resources được xóa khi operator/controller còn chạy.
- [ ] CRDs chỉ bị xóa sau khi custom resource instances không còn.
- [ ] Admission webhook service còn hoạt động trong giai đoạn cần thiết.
- [ ] Namespaces và finalizers đã hoàn tất.
- [ ] PVC/PV reclaim policy, snapshots và data retention đã được xác nhận.
- [ ] CSI/CNI hoặc add-ons cần thiết còn tồn tại đến khi cleanup hoàn tất.
- [ ] Node groups không bị xóa trước controller cần thiết.
- [ ] Network, IAM và KMS dependencies còn đến khi provider không cần nữa.
- [ ] Plan destroy đã được review và approval.
- [ ] Partial failure có runbook khôi phục API hoặc xử lý orphaned resources.
- [ ] State entries chỉ được gỡ sau khi remote ownership đã xác minh.
- [ ] Run IDs, approvals, backups và cleanup evidence được lưu.

## 18. Câu hỏi tự đánh giá

1. Vì sao Kubernetes provider cần API server còn hoạt động khi destroy?
2. Terraform đảo thứ tự dependency như thế nào khi hủy resource?
3. Implicit dependency và `depends_on` khác nhau ra sao?
4. Vì sao `depends_on` không giải quyết hoàn toàn provider configuration phụ thuộc cluster mới tạo?
5. Tại sao tách cluster foundation và workloads thành hai root/state có thể dễ vận hành hơn?
6. Vì sao cần xóa Service/Ingress trước khi gỡ load balancer controller?
7. Vì sao custom resources thường cần được dọn trước operator và CRD?
8. Finalizer có thể bị kẹt trong trường hợp nào?
9. Vì sao phải xem xét PVC/PV reclaim policy trước khi destroy cluster?
10. Tại sao không nên dùng `-target` làm chiến lược teardown thường lệ?
11. Nếu cluster đã mất nhưng Kubernetes resources còn trong state, cần xử lý thế nào?
12. Những bằng chứng nào cần có trước khi pipeline được phép destroy cluster foundation?

Người học sẵn sàng kiểm soát teardown Kubernetes khi có thể đọc destroy graph, giữ API và các controller cần thiết trong lúc cleanup, xử lý external resources cùng finalizers đúng thứ tự và chỉ xóa cluster sau khi workload state cùng các phụ thuộc đã được xác minh.
