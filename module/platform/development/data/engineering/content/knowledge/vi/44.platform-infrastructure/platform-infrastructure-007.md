# Tự động hóa cấp phát môi trường và kiểm soát cấu hình lệch

## 1. Môi trường dữ liệu phải tái tạo được, không chỉ “đang chạy”

Trong nền tảng Data Engineering, cùng một pipeline có thể chạy đúng ở môi trường phát triển nhưng lỗi khi chuyển sang production. Nguyên nhân không nhất thiết nằm ở SQL hay mã Spark: có thể môi trường production dùng phiên bản image khác, service account thiếu quyền đọc vùng Silver, giới hạn tài nguyên thấp hơn, cấu hình timezone thay đổi thủ công hoặc một quy tắc lưu giữ dữ liệu bị sửa trực tiếp trên cloud console.

**Tự động hóa cấp phát môi trường (environment provisioning)** là mô tả và tạo hạ tầng/cấu hình theo quy tắc có thể kiểm tra, lặp lại và truy vết. **Cấu hình lệch (configuration drift)** xuất hiện khi trạng thái thực tế khác với trạng thái mong muốn đã được phê duyệt. Quản lý hai việc này giúp các hệ thống batch, streaming, dbt, Spark, lakehouse, orchestration và DataOps ổn định hơn khi mở rộng, triển khai, backfill hoặc phục hồi sự cố.

Điểm quan trọng: **mục tiêu không phải ép mọi môi trường giống hệt nhau**. Dev, staging và production thường có quy mô, quyền, nguồn dữ liệu và ngân sách khác nhau; điều cần bảo đảm là **những khác biệt có chủ đích được khai báo, review và kiểm thử**, thay vì phát sinh ngầm theo lịch sử thao tác thủ công.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trạng thái **mong muốn**, **thực tế**, **trạng thái đã ghi nhận** và những khác biệt động được phép của nền tảng.
2. Thiết kế quy trình Infrastructure as Code (IaC) và GitOps để cấp phát môi trường dev/staging/prod nhất quán, có phân quyền và review.
3. Nhận diện cấu hình lệch từ cloud, Kubernetes, scheduler, Spark/dbt và chính sách lưu trữ; phân loại drift hợp lệ và drift có rủi ro.
4. Sử dụng kế hoạch thay đổi, đối chiếu, kiểm tra policy và quy trình xử lý drift an toàn thay vì tự động ghi đè mọi khác biệt.
5. Thiết lập bằng chứng DataOps: phiên bản code/config, artifact, lần triển khai, lần chạy, cảnh báo drift và kết quả xác minh.

## 2. Phân biệt provisioning, configuration management và drift

| Khái niệm | Câu hỏi giải quyết | Ví dụ trong Data Engineering |
|---|---|---|
| **Provisioning** | Cần tạo những tài nguyên nào? | Namespace, node pool, vùng object storage, service account, kho metadata, network, quyền truy cập |
| **Configuration management** | Tài nguyên phải có thiết lập nào? | Requests/limits, số executor tối đa, mã vùng, đường dẫn checkpoint, retention, policy log |
| **IaC** | Làm sao biểu diễn tài nguyên bằng mã khai báo/được kiểm soát phiên bản? | Terraform/OpenTofu, manifest Kubernetes, các công cụ cấu hình chuyên dụng |
| **GitOps** | Làm sao dùng Git làm nguồn trạng thái mong muốn và tự/định kỳ đối chiếu khi chạy? | Controller đồng bộ cấu hình Kubernetes từ repository đã được duyệt |
| **Drift detection** | Trạng thái thực tế đang khác trạng thái mong muốn ở đâu? | Quota CPU của namespace thay đổi trực tiếp bằng lệnh quản trị |
| **Drift remediation** | Sửa lệch bằng cách nào mà không gây hỏng dữ liệu/dịch vụ? | Tạo change request, đánh giá tác động, cập nhật mã hoặc khôi phục cấu hình rồi xác minh |

Một lần chạy pipeline thành công **không chứng minh** môi trường không bị drift. Ví dụ CPU quota có thể đã bị tăng trái quy trình nhưng job vẫn thành công. Ngược lại, một khác biệt về số replica thực tế do autoscaler tăng/giảm đúng chính sách **không nhất thiết là drift cần sửa**.

### 2.1. Bốn loại trạng thái cần theo dõi

- **Desired state:** cấu hình đã được phê duyệt, thường mô tả trong Git và một phần trong công cụ quản trị chính thức.
- **Observed/live state:** tài nguyên hoặc giá trị đang thực sự tồn tại trong cloud/Kubernetes/warehouse.
- **Recorded state:** ảnh chụp/metadata do công cụ IaC hoặc hệ thống quản lý trạng thái lưu, ví dụ Terraform state. Đây không phải lúc nào cũng là trạng thái mới nhất.
- **Runtime-derived state:** giá trị do controller, scheduler hay ứng dụng sinh ra hợp lệ, ví dụ Pod IP, trạng thái Pod, số replica theo HPA, thời gian retry.

**Drift thực sự** cần đánh giá dựa trên trường nào được quản lý và **ai sở hữu trường đó**, không chỉ chạy phép so sánh mọi trường JSON rồi báo khác biệt.

## 3. Các lớp môi trường của nền tảng dữ liệu

Một môi trường phục vụ Data Engineering thường có nhiều lớp cấu hình liên quan:

| Lớp | Tài nguyên/cấu hình thường gặp | Nếu lệch có thể gây ra |
|---|---|---|
| **Cloud/network** | VPC, subnet, DNS, endpoint, firewall, IAM, service identity | Spark/connector không truy cập được object storage hoặc nguồn |
| **Compute/cluster** | Kubernetes node pool, namespace, quota, scheduling policy, autoscaler | Pod Pending, OOM, CPU throttling, streaming backlog |
| **Storage/lakehouse** | Bucket, encryption, lifecycle/retention, table format, catalog, access policy | Không đọc được snapshot, lưu quá lâu hoặc xóa sớm dữ liệu |
| **Runtime và pipeline** | Image digest, Spark config, dbt version, threads, executor sizing | Kết quả khác nhau, chi phí/độ trễ bất thường |
| **Orchestration** | Schedule, retry, concurrency, pool, SLA/SLO, tham số backfill | Chạy trùng, bỏ kỳ, job đến muộn |
| **Observability/DataOps** | Collector, nhãn metric, alert, quality rule, runbook, lineage emitter | Báo cáo xanh giả, không phát hiện lỗi nguồn/đích |
| **Secrets và danh tính** | Secret reference, policy, rotation, service account binding | Mất quyền hoặc vô tình cấp quyền quá rộng |

Nên có **mã định danh tài nguyên** và **người sở hữu** cho mỗi lớp. Một bảng Gold bị chậm có thể do quota Kubernetes, config Spark, pool của orchestrator hoặc warehouse chứ không phải do lỗi câu SQL. Metadata phiên bản cùng lineage giúp nối ảnh hưởng hạ tầng với dữ liệu downstream.

~~~mermaid
flowchart LR
    A["Git: IaC + cấu hình + policy"] --> B["CI: format / validate / plan / scan"]
    B --> C["Review + phê duyệt"]
    C --> D["IaC apply / GitOps reconcile"]
    D --> E["Cloud + Kubernetes + Data platform"]
    E --> F["Đọc trạng thái thực tế"]
    F --> G{"Lệch so với trạng thái được duyệt?"}
    G -- "Không" --> H["Ghi bằng chứng / tiếp tục theo dõi"]
    G -- "Có" --> I["Phân loại, đánh giá tác động"]
    I --> J["Khôi phục desired hoặc hợp thức hóa thay đổi"]
    J --> B
    K["Spark / dbt / Orchestrator runs"] --> E
    E --> L["Quality gate + SLO + DataOps"]
~~~

## 4. Kiến trúc môi trường: phần giống nhau và phần phải khác

Một mô hình vận hành thường có **dev**, **staging** và **production**, nhưng tên/số môi trường tùy tổ chức.

| Thuộc tính | Dev | Staging | Production |
|---|---|---|---|
| **Mục tiêu** | Phát triển và thử nhanh | Kiểm thử tích hợp, kiểm chứng deploy | Phục vụ dữ liệu có SLO và người dùng thật |
| **Dữ liệu** | Giả lập/được giảm thiểu, không tự sao chép production | Bộ kiểm thử có kiểm soát hoặc dữ liệu đã giảm thiểu | Dữ liệu thực, đúng quyền và retention |
| **Tài nguyên** | Nhỏ, có thể tự dọn | Gần production ở những yếu tố cần kiểm chứng | Có headroom, HA và ngân sách cho tải đỉnh |
| **Quyền thay đổi** | Team theo phân quyền | Có reviewer và workflow | Review, phê duyệt, audit và rollback rõ ràng |
| **Chất lượng** | Test đơn vị và contract | Test tích hợp, DQ và thử sự cố | Quality gate, SLO, monitoring và incident response |

Không nên dùng **một tập state IaC chung** rồi thay biến môi trường tùy ý để quản lý mọi nơi. Cần tách ranh giới thay đổi, quyền và state phù hợp để thao tác ở dev không thể vô tình xóa tài nguyên production.

### 4.1. Thiết kế theo module và môi trường

Một bố cục repository mang tính minh họa:

~~~text
data-platform-infra/
├── modules/
│   ├── data-namespace/
│   ├── object-storage/
│   └── workload-identity/
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   └── environment.tfvars
│   ├── staging/
│   │   ├── main.tf
│   │   └── environment.tfvars
│   └── prod/
│       ├── main.tf
│       └── environment.tfvars
├── clusters/
│   └── applications/
│       ├── dev/
│       ├── staging/
│       └── prod/
├── policies/
│   └── ...
└── docs/
    ├── architecture.md
    ├── runbooks/
    └── decisions/
~~~

Ở ví dụ này, IaC quản lý **hạ tầng nền và quyền**, GitOps quản lý **cấu hình workload trên cluster**. Cần tránh để Terraform và GitOps đồng thời ghi lên **cùng trường của cùng resource**, vì hai controller có thể liên tục kéo giá trị theo hai hướng.

### 4.2. Ranh giới sở hữu phải được ghi rõ

| Đối tượng | Nguồn sự thật gợi ý | Người/đơn vị sở hữu |
|---|---|---|
| Node pool, bucket, network, namespace, ResourceQuota | IaC được version hóa | Platform Infrastructure |
| Manifest Deployment/Job/ConfigMap cho ứng dụng | GitOps repository chuyên trách | Data Platform và đội pipeline |
| Lịch và cấu hình orchestration | Configuration as Code trong repository tương ứng | Data Engineering |
| Data contract, dbt models, quality test | Mã pipeline + catalog/contract được duyệt | Data Engineering, Data Owner/Steward |
| Secret values | Secret manager, **không** lưu trong Git | Nhóm quản trị bí mật được phân quyền |
| Replicas thực tế, Pod IP, trạng thái Job | Controller/runtime quan sát thực tế | Kubernetes/runtime, không ép Git chứa giá trị động |

Đây không phải phân công duy nhất cho mọi tổ chức, nhưng cần **một nơi quyết định cuối cùng cho mỗi loại thay đổi**.

## 5. IaC: viết, xem trước và áp dụng thay đổi có kiểm soát

**Infrastructure as Code** đưa cấu hình tài nguyên vào file có phiên bản và review. Công cụ có thể so **desired** với **recorded/live state** rồi lập kế hoạch tạo, sửa hoặc xóa đối tượng.

Một quy trình an toàn:

1. Tạo yêu cầu kèm mục đích, vùng ảnh hưởng, SLO và nguồn dữ liệu liên quan.
2. Sửa module/biến của **đúng môi trường**, không sửa trực tiếp trên console như đường chính.
3. Chạy format/validate, policy check, security scan và **plan**.
4. Review bản plan: tài nguyên thêm, cập nhật, thay thế hoặc xóa; kiểm tra backup, quyền, retention và giá.
5. Phê duyệt theo mức rủi ro; đặc biệt với production và thao tác phá hủy.
6. Áp dụng qua tài khoản/workload identity của pipeline có quyền tối thiểu.
7. Kiểm tra live state, quyền truy cập, pipeline và dữ liệu downstream; lưu dấu triển khai và kết quả.

**Plan là dự đoán thay đổi tại thời điểm lập**, không phải cam kết kết quả sẽ đúng vĩnh viễn. Nếu tài nguyên thay đổi giữa plan và apply, thao tác có thể thất bại hoặc tạo kết quả không mong muốn; cần kiểm soát thời gian, locking, review và xác minh sau triển khai.

### 5.1. Terraform minh họa: namespace và quota

Ví dụ HCL sau mô tả Kubernetes namespace và ResourceQuota cho job dữ liệu. Cấu hình **provider authentication, backend state và policy tổ chức chưa được trình bày**, nên không phải gói triển khai production hoàn chỉnh.

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}

variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "batch_cpu_quota" {
  type = string
}

variable "batch_memory_quota" {
  type = string
}

resource "kubernetes_namespace_v1" "data" {
  metadata {
    name = "data-batch"
    labels = {
      environment = var.environment
      managed_by  = "iac"
    }
  }
}

resource "kubernetes_resource_quota_v1" "batch" {
  metadata {
    name      = "batch-compute-budget"
    namespace = kubernetes_namespace_v1.data.metadata[0].name
  }

  spec {
    hard = {
      "requests.cpu"    = var.batch_cpu_quota
      "requests.memory" = var.batch_memory_quota
      "pods"            = "40"
    }
  }
}
~~~

Ví dụ nội dung biến **riêng cho production**, không chứa thông tin bí mật:

~~~hcl
environment        = "prod"
batch_cpu_quota    = "24"
batch_memory_quota = "96Gi"
~~~

Các giá trị chỉ để minh họa, **không phải cấu hình khuyến nghị**. Trên cluster nhiều môi trường, namespace **data-batch** trong ví dụ chỉ nên dùng ở cluster/context riêng của môi trường đó; nếu nhiều môi trường cùng một cluster, cần tên namespace và identity riêng để tránh xung đột. Quota giới hạn mức request nhưng không bảo đảm cluster có đủ node để chạy workload.

### 5.2. Các thao tác kiểm tra minh họa

~~~bash
# Thực hiện ở root module đúng môi trường và backend đã cấu hình.
terraform fmt -check
terraform validate

# Làm mới thông tin live state theo cơ chế mặc định của plan
# rồi so desired với current; không tạo/sửa tài nguyên.
terraform plan -detailed-exitcode
~~~

Với lệnh **terraform plan -detailed-exitcode**, giá trị thoát thường là:

| Exit code | Ý nghĩa |
|---|---|
| **0** | Không phát hiện thay đổi theo phạm vi plan được xét |
| **2** | Có kế hoạch thay đổi |
| **1** | Có lỗi khi lập plan |

CI cần **phân biệt code 2 với lỗi**: code 2 là tín hiệu có khác biệt cần review, không tự động là drift trái phép. Plan có thể phản ánh cả **thay đổi desired mới trong Git** lẫn **thay đổi live state ngoài quy trình**. Để kết luận drift, cần so với phiên bản code/config đã được triển khai và hiểu nguyên nhân khác biệt.

**Không tự động chạy apply chỉ vì exit code là 2.** Plan có thể yêu cầu **replace/delete** bucket, quyền, checkpoint storage hoặc vùng dữ liệu quan trọng.

### 5.3. Quản lý state của IaC

Với công cụ quản lý state như Terraform/OpenTofu, state lưu mối quan hệ giữa định nghĩa IaC và tài nguyên đang quản lý. Cần:

- Backend có **mã hóa, phân quyền tối thiểu, audit, version/backup và locking** khi công cụ/hệ thống hỗ trợ.
- **Ranh giới state** theo environment và phạm vi tác động phù hợp, tránh một lỗi thay đổi toàn platform.
- Không sửa/xóa state thủ công như bước xử lý thông thường; có runbook và bản sao trước thao tác rủi ro.
- Không lưu secret dạng rõ trong Git. Cần nhớ cả **state và plan file cũng có thể chứa giá trị nhạy cảm**, kể cả khi CLI ẩn chúng.
- Dùng phiên bản công cụ/provider được kiểm soát, và lưu metadata commit, plan, apply, người phê duyệt và kết quả.

Đánh dấu một biến **sensitive** chủ yếu ảnh hưởng cách hiển thị, không bảo đảm nó biến mất khỏi state. Phải bảo vệ state như một tài sản có độ nhạy cao.

## 6. GitOps: đồng bộ cấu hình workload trên cluster

Với workload được quản lý qua GitOps, một controller kiểm tra **trạng thái khai báo trong Git** và **trạng thái resource trên cluster**. Khi khác biệt, controller có thể báo OutOfSync và, tùy chính sách, hỗ trợ đồng bộ trở lại.

### 6.1. Ví dụ manifest cấu hình pipeline

Tệp ConfigMap giả định do GitOps quản lý cho một pipeline batch:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: finance-pipeline-config
  namespace: data-prod
  labels:
    app: finance-pipeline
    managed-by: gitops
data:
  BUSINESS_TIMEZONE: "Asia/Ho_Chi_Minh"
  SPARK_EXECUTOR_INSTANCES: "6"
  MAX_PARALLEL_BACKFILLS: "1"
  PUBLISH_QUALITY_GATE: "required"
~~~

Manifest chỉ nêu **cấu hình không bí mật**, không đặt password/token hoặc dữ liệu người dùng vào ConfigMap. Các giá trị **không tự có hiệu lực** nếu workload không đọc đúng ConfigMap và không có cơ chế reload/restart phù hợp. Một thay đổi cấu hình pipeline cần gắn với quy trình kiểm thử, cách áp dụng ở runtime và run metadata.

### 6.2. Cẩn trọng với đồng bộ tự động

GitOps có thể tự sửa lại thay đổi ngoài Git (**self-heal**) hoặc xóa resource đã bị bỏ khỏi Git (**prune**) nếu cấu hình cho phép. Đây là năng lực mạnh nhưng phải có **guardrail**:

| Tình huống | Nếu tự động sửa/xóa ngay | Hướng kiểm soát |
|---|---|---|
| Có người tăng quota CPU tạm thời khi sự cố | Controller hạ quota ngay, workload mới không xếp lịch được | Quy trình break-glass, giới hạn thời gian và cập nhật nguồn sự thật có phê duyệt |
| Storage policy khác Git | Có thể thay đổi thời hạn giữ dữ liệu hoặc quyền truy cập | Chặn auto-apply nếu thay đổi có rủi ro xóa dữ liệu/bảo mật |
| Resource bị xóa khỏi repo nhầm | Prune có thể xóa tài nguyên còn được sử dụng | Review theo owner, policy bảo vệ và backup |
| Autoscaler tự đổi replica | Controller khác ghi replica theo tải | Không tranh quyền với autoscaler ở trường động |
| Operator thêm default hoặc trường runtime | Báo drift giả hoặc ghi đè đối tượng do operator quản lý | Xác định field ownership và cơ chế so sánh phù hợp |

**Tự động hóa đúng** là tự động hóa trong phạm vi có thể chấp nhận về rủi ro. Với tài nguyên có dữ liệu bền vững, quyền truy cập nhạy cảm hoặc SLO trọng yếu, quy trình phê duyệt thủ công có thể cần thiết trước khi reconcile.

## 7. Phân loại cấu hình lệch để tránh báo động giả

Không phải mọi khác biệt đều có cùng nguyên nhân và mức độ nguy hiểm.

| Loại khác biệt | Ví dụ | Nên xử lý thế nào |
|---|---|---|
| **Drift ngoài quy trình** | Sửa ResourceQuota trực tiếp trên cluster, khác Git/IaC | Điều tra người sửa và tác động; chọn khôi phục hoặc hợp thức hóa |
| **Drift do sự kiện khẩn cấp** | Mở tạm quyền đọc một bucket để xử lý sự cố | Break-glass có ticket, Owner, thời hạn và rà soát hậu sự cố |
| **Runtime thay đổi hợp lệ** | HPA đưa số replica từ 3 lên 6 trong giới hạn | Theo dõi khả năng hoạt động, không cưỡng ép về 3 nếu HPA sở hữu trường |
| **Provider/controller defaulting** | API bổ sung field mặc định, Pod có thông tin runtime | Chuẩn hóa hoặc loại trường không quản lý khỏi phép so sánh |
| **Drift của state/observation** | State cũ hoặc API tạm thời trả dữ liệu chưa kịp đồng bộ | Refresh/đối chiếu và kiểm tra lại, không vội sửa live resource |
| **Drift liên quan version** | Spark image/DBT runner khác bản đã phê duyệt | Kiểm tra release, artifact digest, thời gian triển khai |
| **Thay đổi desired đang chờ triển khai** | Git đã merge quota mới, cluster chưa apply | Đây có thể là **deployment pending**, cần phân biệt với sửa ngoài quy trình |
| **Data drift / schema drift** | Phân phối dữ liệu hoặc cột nguồn thay đổi | Đó là vấn đề dữ liệu, không đồng nghĩa cấu hình hạ tầng lệch |

**Data drift** và **configuration drift** có thể tương tác: nguồn thêm cột làm job cần nhiều RAM hơn, dẫn tới engineer tăng memory limit thủ công. Nhưng chỉ số dữ liệu đổi và cấu hình Pod bị sửa là **hai hiện tượng khác nhau**, cần điều tra và quản lý riêng.

### 7.1. Ba câu hỏi trước khi sửa

1. **Desired có đúng và đã được phê duyệt chưa?** Có thể Git chưa phản ánh thay đổi khẩn cấp hợp lệ.
2. **Ai sở hữu trường này?** IaC, GitOps, autoscaler, operator, hay nền tảng cloud quản lý tự động?
3. **Sửa ngay có gây gián đoạn hoặc xóa dữ liệu không?** Cần xem blast radius, SLO, backup, checkpoint, dòng dữ liệu downstream.

Không nên thiết kế drift detector cứ thấy khác là gửi lệnh **apply**. Điều đó biến thay đổi nhỏ thành một tác động lớn không có người chịu trách nhiệm.

## 8. Phát hiện drift theo nhiều mức

### 8.1. Với tài nguyên IaC

Một công cụ như Terraform có thể so code và trạng thái hạ tầng bằng plan. Để phân biệt nguyên nhân:

- Đảm bảo checkout đúng **commit và root module** tương ứng với bản đang được triển khai.
- Dùng **backend/state đúng environment** và quyền chỉ đọc đủ để kiểm tra.
- Làm mới thông tin tài nguyên từ provider trong quá trình lập kế hoạch, theo chế độ và giới hạn được hỗ trợ.
- Ghi các thay đổi dự kiến: **create, update, replace, delete** và thuộc tính quan trọng bị đổi.
- Đối chiếu với **lịch sử deploy, audit log và ticket** để xác định thay đổi đã được phê duyệt hay không.
- Với các dịch vụ cung cấp **drift detection** riêng, xác minh phạm vi và tần suất phản ánh thực tế.

Lệnh **terraform plan -refresh-only** được dùng để xem/đề xuất đồng bộ **recorded state** với thông tin live state mà không lập kế hoạch đưa live resource về desired configuration. Nó **không phải nút sửa drift trong hạ tầng**. Tương tự, thao tác refresh state có thể thay đổi thông tin tham chiếu cần review, không nên sử dụng để che sự khác biệt với mã.

### 8.2. Với Kubernetes/GitOps

Có thể dùng công cụ kiểm tra khác biệt theo nguồn cấu hình:

~~~bash
# Minh họa kiểm tra khác biệt giữa manifests và trạng thái cluster.
# Chỉ sử dụng đúng kube-context và namespace được phép.
kubectl diff -k environments/prod/finance

# Đọc tài nguyên để điều tra, không thay đổi đối tượng.
kubectl get resourcequota -n data-prod
kubectl describe resourcequota -n data-prod
~~~

Kết quả **kubectl diff** cần được đọc theo cách công cụ xử lý field defaults, trường do controller sở hữu và việc có thể hiển thị dữ liệu nhạy cảm. Kustomize directory ở ví dụ là giả định. Không tự động gửi toàn bộ output diff chứa bí mật vào kênh chat/ticket công khai.

Trạng thái **OutOfSync** từ GitOps hữu ích nhưng chưa đủ để kết luận lỗi nghiêm trọng; phải xem cả **health**, quá trình sync, sự kiện admission, quyền truy cập và resource đang thực sự phục vụ pipeline.

### 8.3. Với cấu hình pipeline và dữ liệu

Ở cấp DataOps, nên ghi cùng một chuỗi dấu vết:

~~~text
Git commit / IaC version
      -> plan + approval + apply/deploy ID
      -> artifact digest + effective config digest
      -> orchestrator run ID / Spark application ID / dbt invocation ID
      -> input snapshot/offset -> quality result -> output snapshot
~~~

Khi **ConfigMap** đổi từ **MAX_PARALLEL_BACKFILLS=1** sang **4**, cần biết job nào đã bắt đầu sau thay đổi và dùng cấu hình nào. Với process chạy lâu, việc đổi ConfigMap **không bảo đảm tiến trình nhận ngay giá trị mới**; phải kiểm chứng cách workload đọc/reload config và ghi cấu hình hiệu lực vào run metadata.

## 9. Đánh giá và xử lý drift theo mức rủi ro

Một bảng phân loại giúp tránh cả hai cực đoan: tự sửa mọi thứ hoặc bỏ qua mọi cảnh báo.

| Mức độ | Tình huống | Phản ứng phù hợp |
|---|---|---|
| **Thông tin** | Trường runtime động thay đổi hợp lệ, không ảnh hưởng desired | Ghi nhận, điều chỉnh detector nếu cần |
| **Thấp** | Nhãn không ảnh hưởng quyền hoặc logic, không có rủi ro dữ liệu | Tạo ticket, sửa qua PR ở kỳ bảo trì |
| **Trung bình** | Config giới hạn job song song thay đổi, tăng chi phí hoặc ảnh hưởng SLO | Xác minh Owner, chuẩn bị plan và lịch triển khai |
| **Cao** | Quyền truy cập mở rộng, encryption bị tắt, retention bị rút ngắn | Điều tra và cô lập rủi ro theo quy trình; cần phê duyệt trước sửa có tác động |
| **Khẩn cấp** | Drift đe dọa mất dữ liệu hoặc pipeline trọng yếu ngừng hoạt động | Kích hoạt incident, bảo vệ dữ liệu/dịch vụ trước, ghi lại ngoại lệ và review sau |

### 9.1. Quy trình khắc phục sáu bước

1. **Phát hiện và ghi nhận:** asset ID, environment, field thay đổi, desired/actual, lúc phát hiện, rule version và tham chiếu log/audit.
2. **Phân loại nguyên nhân:** manual hotfix, triển khai dở dang, controller, auto-scaling, lỗi state, thay đổi bên ngoài hoặc cấu hình nhầm.
3. **Đánh giá blast radius:** namespace, node pool, pipeline Spark/dbt, checkpoint, storage, data catalog, người tiêu dùng downstream.
4. **Quyết định hướng sửa:**
   - **Restore desired:** nếu Git/IaC vẫn đúng, lập plan và khôi phục live resource qua đường phê duyệt.
   - **Adopt authorized change:** nếu thay đổi khẩn cấp là đúng và cần giữ, sửa nguồn desired rồi review/deploy lại.
   - **Import/reconcile ownership:** nếu resource mới được tạo hợp lệ ngoài IaC, cân nhắc đưa nó vào quản lý bằng cơ chế chính thức; không import tùy tiện vào state đang dùng.
5. **Triển khai và xác minh:** xem plan lại, phê duyệt, apply/reconcile theo phạm vi nhỏ nhất, xác minh live, pipeline, chất lượng và độ mới ở consumer.
6. **Đóng vòng lặp:** lưu bằng chứng, nguyên nhân gốc, kiểm soát ngăn tái diễn và cập nhật runbook/policy.

### 9.2. Vì sao không dùng “revert ngay” với mọi drift?

Giả sử chính sách **retention của dữ liệu checkpoint** đã bị rút từ 30 ngày xuống 7 ngày. Việc đưa config về 30 ngày **không tự phục hồi** các snapshot/checkpoint đã bị xóa. Phải đánh giá các bản sao còn tồn tại, khả năng replay, ảnh hưởng đến streaming và nghĩa vụ lưu giữ. Tương tự, giảm CPU quota về desired khi một job quan trọng đang khôi phục sự cố có thể làm các Pod mới không thể khởi động.

Với quyền truy cập bị mở rộng, cần cân nhắc ưu tiên biện pháp cô lập để giảm rủi ro, nhưng vẫn phải ghi thay đổi và kiểm tra các workload phụ thuộc. Một hướng khắc phục đúng cần cân bằng **bảo mật, tính liên tục và khả năng phục hồi dữ liệu**.

## 10. Quy trình break-glass khi phải sửa khẩn cấp

Đôi lúc hệ thống đang lỗi và người có thẩm quyền cần can thiệp trực tiếp. IaC/GitOps không nên cản trở mọi xử lý khẩn cấp, nhưng phải kiểm soát được ngoại lệ:

1. **Ai được phép:** nhóm trực/Platform được ủy quyền; mọi thao tác dùng identity có audit.
2. **Lý do và thời hạn:** ticket incident, tài sản, phạm vi, giá trị cũ/mới, người phê duyệt và thời điểm hết hiệu lực.
3. **Đánh giá trước thao tác:** dữ liệu đang ghi, Pod/Job đang chạy, rollback khả thi, nguy cơ GitOps tự đưa cấu hình về cũ.
4. **Ghi lại hành động:** live change, lệnh hoặc API, thời điểm, người thực hiện và bằng chứng.
5. **Đối chiếu sau khôi phục:** quyết định **giữ thay đổi qua PR** hay **đưa môi trường về desired** theo kế hoạch an toàn.
6. **Tự động kết thúc ngoại lệ:** nhắc kiểm tra theo hạn, không giữ tài khoản đặc quyền hoặc chế độ suppress drift vô thời hạn.

**Không chỉnh trực tiếp production rồi quên Git.** Đó chính là cách tạo ra sự lệch kéo dài khiến lần apply tiếp theo của pipeline hạ tầng vô tình gỡ thay đổi và làm hệ thống lỗi trở lại.

## 11. Pipeline CI/CD cho thay đổi hạ tầng và phát hiện lệch

Một quy trình có thể tổ chức:

~~~mermaid
flowchart TD
    A["PR thay IaC / policy / cấu hình"] --> B["Format, validate, unit/schema checks"]
    B --> C["Security + policy-as-code"]
    C --> D["Plan trên state đúng môi trường"]
    D --> E{"Thay đổi phá hủy / ảnh hưởng SLO?"}
    E -- "Có" --> F["Review chuyên trách + kế hoạch phục hồi"]
    E -- "Không" --> G["Review owner bình thường"]
    F --> H["Approve"]
    G --> H
    H --> I["Apply bằng identity riêng"]
    I --> J["Đọc live state + smoke test"]
    J --> K["Spark / dbt / DQ / consumer checks"]
    K --> L["Lưu deploy ID, plan, version, kết quả"]
    M["Job drift detection định kỳ"] --> N["Chạy plan/read-only comparison"]
    N --> O["Phân loại drift + ticket/incident"]
    O --> A
~~~

### 11.1. Những cổng kiểm tra nên có

| Cổng | Điều cần kiểm tra | Điều không nên giả định |
|---|---|---|
| **Format/validate** | Cú pháp HCL/YAML, schema, provider constraint, cấu trúc manifest | File hợp lệ nghĩa là quyền và chính sách đúng |
| **Policy as Code** | Không dùng image chưa duyệt; storage phải mã hóa; quota không vượt ngân sách; không mở rộng quyền trái chính sách | Một policy engine có thể hiểu mọi tình huống nghiệp vụ |
| **Plan review** | Create/update/replace/delete và rủi ro thay đổi | Plan khớp mã nghĩa là chạy xong đúng dữ liệu |
| **Security/secret scan** | Không commit secret, không mở policy truy cập quá mức | Scan phát hiện được mọi giá trị nhạy cảm |
| **Environment smoke test** | Truy cập endpoint, scheduler có thể xếp Pod, kết nối storage đúng | Pod Running đồng nghĩa pipeline hoạt động đúng |
| **Data quality/SLO test** | Ingestion, dbt/Spark, bảng đích, test và freshness | Job success nghĩa là dữ liệu đã được BI/API nhìn thấy |
| **Post-deploy drift check** | Trạng thái live hợp với desired trong phạm vi quản lý | Mọi field khác là sự cố |

Tách **đánh giá plan trước apply** khỏi **kiểm tra drift định kỳ**. Trong PR, khác biệt có thể do chính thay đổi mới được đề xuất. Ở môi trường đã ổn định, thay đổi live ngoài đường phát hành là một nguồn drift cần điều tra.

### 11.2. Không đồng nhất môi trường qua cách “copy production”

Copy thủ công bucket, cluster hoặc namespace từ production sang dev có thể mang theo:

- Quyền truy cập, endpoint và network route không phù hợp.
- Secret, dữ liệu nhạy cảm hoặc checkpoint thật.
- Retention/backup đắt hoặc không đúng nhu cầu dev.
- Lịch orchestration gửi dữ liệu sang production nhầm.

Thay vào đó, **cùng một module và contract** nên có tham số rõ về môi trường, quyền, tên tài nguyên, quota, dữ liệu thử nghiệm và lịch. Các khác biệt đều có thể được review như code.

## 12. Observability và chỉ số về cấu hình lệch

Một hệ thống drift detection có ích cần dẫn tới **hành động**, không chỉ tạo một bảng diff khổng lồ.

| Chỉ số | Ý nghĩa | Cách tránh diễn giải sai |
|---|---|---|
| **Số drift chưa giải quyết theo mức độ** | Khối lượng vấn đề đang mở | Tách runtime dynamic field và thay đổi hợp lệ |
| **Thời gian từ phát sinh tới phát hiện** | Detector có phát hiện sớm không | Cần lịch audit/deploy và mốc thời gian đáng tin |
| **Thời gian khắc phục drift** | Năng lực phản ứng | Rủi ro cao ưu tiên hơn “đóng nhanh” các cảnh báo nhỏ |
| **Tỷ lệ tài nguyên được quản lý bằng IaC/GitOps** | Độ phủ declarative management | Có IaC không đồng nghĩa trạng thái đang đúng |
| **Tỷ lệ change ngoài quy trình** | Nơi cần cải thiện quyền/thói quen vận hành | Break-glass hợp lệ không nên bị giấu |
| **Drift ảnh hưởng SLO/chất lượng** | Hệ quả nghiệp vụ thực tế | Cần liên kết incident, pipeline và dữ liệu downstream |
| **Tỷ lệ diff giả** | Độ tin cậy của detector | Chuẩn hóa default/dynamic fields và ownership |

### 12.1. Một bản ghi drift minh họa

~~~json
{
  "drift_id": "drift-20261216-042",
  "environment": "production",
  "asset_id": "k8s/data-batch/resourcequota/batch-compute-budget",
  "managed_by": "terraform",
  "detected_at": "2026-12-16T09:00:00+07:00",
  "desired_commit": "example-commit-sha",
  "field": "spec.hard.requests.cpu",
  "desired": "24",
  "actual": "32",
  "change_source": "manual-change-under-investigation",
  "severity": "medium",
  "affected_pipelines": ["revenue_daily", "orders_backfill"],
  "state": "TRIAGE",
  "incident_ref": null
}
~~~

Các ID, giá trị và thời điểm chỉ là **dữ liệu minh họa**. Trường **change_source** nên được điền từ audit và bằng chứng thực tế; khi chưa xác định, ghi **unknown** thay vì tự suy rằng mọi khác biệt đều do con người sửa. Với object phức tạp, tránh lưu toàn bộ cấu hình chứa secret trong bản ghi drift.

### 12.2. Giảm cảnh báo nhiễu mà không che rủi ro

- Chỉ so những trường **thuộc quyền quản lý** của IaC/GitOps; bỏ qua trường runtime hợp lệ theo quy tắc rõ.
- Gộp cảnh báo cùng một nguyên nhân: một lỗi cập nhật controller có thể làm hàng chục tài nguyên OutOfSync.
- Ưu tiên drift về **bảo mật, xóa dữ liệu, quyền và SLO** hơn thay đổi nhãn không quan trọng.
- Chỉ suppress có **thời hạn và người phê duyệt** khi có maintenance/break-glass; ghi lịch sử.
- Giữ hàng rào độc lập: nếu policy retention không còn an toàn hoặc quyền bị mở rộng, không tắt cảnh báo chỉ vì “đang có bảo trì”.

## 13. Runbook: phát hiện quota production bị tăng ngoài Git

**Bối cảnh:** Terraform khai báo namespace **data-batch** của production có ResourceQuota **requests.cpu=24**; quan sát trên cluster cho thấy **32**. Pipeline doanh thu ngày phải hoàn tất trước 08:30 và một đợt backfill đang chạy.

1. **Xác thực cảnh báo:** dùng đúng cluster/context, namespace, plan và source revision production đã deploy; loại trừ nhầm môi trường.
2. **Đọc trạng thái:** quota actual, requests của Pod hiện tại, sự kiện lập lịch, sức chứa node, trạng thái streaming/batch và lịch job liên quan.
3. **Tra nguồn thay đổi:** audit log, lịch deploy, ticket incident, thay đổi GitOps/IaC và quyền thực hiện; kiểm tra có ngoại lệ còn hiệu lực không.
4. **Đánh giá tác động khi trả về 24:** quota giảm không đồng nghĩa Pod đang chạy bị dừng ngay, nhưng có thể khiến Pod mới không được tạo. Phải kiểm tra kế hoạch retry, backfill và deadline của workload.
5. **Chọn hướng:** nếu tăng quota không được phép, lên kế hoạch khôi phục desired; nếu được phê duyệt giữ lại, sửa IaC và policy trong PR. Không dùng thay đổi trực tiếp làm nguồn sự thật lâu dài.
6. **Xem plan và phê duyệt:** chỉ tác động tài nguyên cần sửa; kiểm tra quota, Pod, quyền, dependency và khả năng quay lại.
7. **Thực thi, xác minh:** live state, số Pod Pending, quality gate, dữ liệu đầu ra và consumer freshness; ghi deploy/change ID.
8. **Đóng sự cố:** cập nhật runbook, quyền thao tác hoặc cảnh báo để tránh lặp lại.

Nếu phát hiện tăng quota nhằm khắc phục incident đang diễn ra, không tự động hạ về 24 giữa khi xử lý; cần thỏa thuận với người chỉ huy sự cố, quyết định thời hạn ngoại lệ và đường trở về trạng thái đã duyệt.

## 14. Bài thực hành: đánh giá drift ở production

### Dữ kiện tình huống

Một đội Data Engineering vận hành lakehouse với Spark xử lý đơn hàng và dbt công bố **gold.revenue_daily**. Môi trường production có các cấu hình được duyệt:

| Tài sản/cấu hình | Desired trong Git/IaC | Quan sát live | Ghi chú |
|---|---|---|---|
| **ResourceQuota data-batch, requests.cpu** | **24 vCPU** | **32 vCPU** | Có thay đổi ngoài đợt deploy gần nhất; đang điều tra audit |
| **ConfigMap MAX_PARALLEL_BACKFILLS** | **1** | **4** | Một kỹ sư đã sửa trực tiếp sau sự cố trước đó, chưa có PR |
| **HPA streaming replicas** | **min=2, max=8** | **6 replicas** | Tải tăng; HPA đang hoạt động theo chính sách |
| **Retention của vùng checkpoint** | **30 ngày** | **7 ngày** | Chưa rõ có checkpoint cũ đã bị xóa không |
| **Namespace dev, memory quota** | **32Gi** | **32Gi** | Khớp cấu hình dev đã duyệt |

Giả định mọi dữ kiện ở bảng đã được đo trong đúng tài khoản/cluster, cùng thời điểm, và quyền đọc đủ tin cậy. Job doanh thu phải có dữ liệu cho người dùng trước **08:30 Asia/Ho_Chi_Minh**. Nguồn dữ liệu có thể đến muộn; streaming dùng checkpoint để hỗ trợ phục hồi theo thiết kế.

### Yêu cầu

1. Xác định mục nào là **drift cần điều tra**, mục nào là **runtime hợp lệ** và mục nào đang khớp. Giải thích dựa trên quyền sở hữu trường.
2. Sắp xếp mức ưu tiên xử lý bốn khác biệt đầu tiên. Mục nào có nguy cơ mất dữ liệu hoặc ảnh hưởng nghiêm trọng tới pipeline?
3. Nếu đưa ResourceQuota về 24 CPU ngay, cần kiểm tra những gì để tránh ảnh hưởng batch job đang chạy hoặc retry sắp tạo Pod?
4. Đề xuất quy trình xử lý ConfigMap đã đổi thủ công: khi nào khôi phục desired, khi nào cập nhật Git?
5. Nêu **ít nhất năm metadata** cần ghi để truy nguyên thay đổi và chứng minh môi trường đã trở về trạng thái được duyệt.
6. Thiết kế ba kiểm tra CI/CD hoặc DataOps để phát hiện drift tương tự trước khi nó ảnh hưởng tới sản phẩm dữ liệu.

### Gợi ý tự đối chiếu

**1.** ResourceQuota 24→32, ConfigMap 1→4 và checkpoint retention 30→7 là **drift/khác biệt cần điều tra**. HPA 6 replicas nằm trong chính sách 2–8 và do autoscaler quản lý, **không tự coi là drift**; namespace dev có memory quota 32Gi khớp.

**2.** Retention giảm từ 30 xuống 7 ngày cần ưu tiên cao vì có thể đã làm mất dữ liệu khôi phục/replay. ConfigMap backfill tăng từ 1 lên 4 có thể tăng tải và gây trễ luồng ngày; quota CPU tăng có thể nâng nhu cầu/chi phí và cho phép nhiều job cạnh tranh. Thứ tự chi tiết phụ thuộc thực trạng pipeline, quyền truy cập và hậu quả được xác nhận.

**3.** Kiểm tra total namespace requests, Pod đang hoạt động, Pod sắp khởi tạo, quota admission, deadline 08:30, trạng thái incident và khả năng giảm đồng thời. Quota là giới hạn tổng requests, không trực tiếp là giới hạn CPU limit của từng container.

**4.** Đối chiếu ticket/bằng chứng thay đổi. Nếu giá trị 4 chỉ là ngoại lệ tạm và không còn cần, tạo plan khôi phục 1 có phê duyệt; nếu 4 là quyết định mới được chấp thuận, cập nhật Git/config contract, policy và test hiệu năng trước khi apply chính thức. Không để hai nguồn cấu hình đấu nhau.

**5.** Ví dụ: asset ID, environment, field desired/actual, Git SHA/IaC revision, lần deploy và plan, người sửa/audit event, timestamp, ticket/approval, run ID Spark/dbt bị ảnh hưởng, quality/freshness result và bằng chứng live sau sửa.

**6.** Chạy drift scan định kỳ trên bản desired đang deploy; policy check với thay đổi retention/quota; GitOps OutOfSync có phân biệt dynamic fields; security/audit alert cho thay đổi ngoài pipeline; smoke test sau deploy và monitoring của pipeline/SLO.

## 15. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Hướng khắc phục |
|---|---|---|
| Chỉnh trực tiếp production mà không cập nhật Git | Lệch kéo dài; deploy sau có thể ghi đè hotfix | Break-glass có hạn, audit và PR hợp thức hóa hoặc revert |
| Một state IaC dùng chung cho mọi môi trường | Thay dev có thể gây ảnh hưởng production | Tách state, identity và ranh giới thay đổi |
| Đưa secret vào repo/state/plan không kiểm soát | Rò bí mật qua CI artifact hoặc log | Secret manager, quyền tối thiểu và bảo vệ state |
| Auto-apply mọi drift | Có thể xóa dữ liệu, thu hẹp quyền cần thiết khi khắc phục sự cố | Phân loại rủi ro và approval gate |
| So mọi trường Kubernetes bằng nhau tuyệt đối | Báo nhiễu vì HPA/defaulting/Pod metadata | Field ownership và chính sách ignore có giải thích |
| Dùng **ignore_changes** tràn lan | Che cả thay đổi nguy hiểm | Chỉ loại đúng trường động và kiểm tra định kỳ |
| Chỉ chạy IaC validate | Cú pháp đúng nhưng live state sai | Plan, drift detection, audit và post-deploy verification |
| Chỉ kiểm tra Pod Running | Dữ liệu vẫn trễ hoặc DQ fail | Kiểm tra SLO, chất lượng và đầu ra người dùng |
| Giả định rollback code là rollback dữ liệu | Snapshot/bảng đã ghi sai vẫn còn | Kế hoạch khôi phục dữ liệu và đối soát riêng |
| Không giữ lịch sử version/config/run | Không xác định thay đổi nào gây sự cố | Lưu Git SHA, artifact, config digest, deploy/run metadata |
| Tự đồng bộ controller khi chưa xác định ownership | Terraform và GitOps liên tục ghi đè nhau | Một nguồn sự thật cho mỗi field/resource |
| Xử lý diff không có người nhận | Drift kéo dài hoặc báo động vô ích | Owner, mức độ, SLA xử lý, runbook và audit |

## 16. Checklist áp dụng cho nền tảng Data Engineering

- [ ] Hạ tầng và cấu hình có **desired state được version hóa**, Owner và quy trình phê duyệt.
- [ ] Dev, staging, production có **state, identity, secrets và phạm vi quyền** phù hợp, không bị lẫn.
- [ ] Các khác biệt về ngân sách, dữ liệu, lịch, SLO và quyền giữa môi trường đều được khai báo.
- [ ] CI/CD kiểm tra format, validate, policy, security và **plan có đánh giá thao tác replace/delete**.
- [ ] Công cụ IaC/Config as Code và GitOps **không tranh ownership** trên cùng trường.
- [ ] Artifact/config/deployment/run có version/digest và liên kết được với input/output data.
- [ ] Drift detector đọc đúng **desired đang deploy**, không nhầm code PR chưa triển khai với drift live.
- [ ] Quy tắc so sánh bỏ qua field runtime hợp lệ nhưng **không che retention, quyền, encryption hoặc SLO**.
- [ ] Break-glass có **ticket, người phê duyệt, audit, thời hạn và công việc hậu sự cố**.
- [ ] Không tự khôi phục drift rủi ro cao khi chưa xem tác động tới dữ liệu, checkpoint, backup và job.
- [ ] Có runbook, cảnh báo theo mức độ, người tiếp nhận và cơ chế xử lý drift kéo dài.
- [ ] Sau sửa, kiểm tra **trạng thái live lẫn dữ liệu, quality gate và consumer freshness**.
- [ ] State, plan, log và metadata được bảo vệ, không vô tình công bố secret hoặc dữ liệu cá nhân.

**Kết luận:** tự động cấp phát môi trường giúp hạ tầng Data Engineering **tái tạo được**; phát hiện drift giúp thấy khi hệ thống thực tế **không còn giống cấu hình đã duyệt**. Giá trị của hai năng lực này chỉ trọn vẹn khi đi cùng phân quyền, version, kiểm tra trước và sau triển khai, xử lý ngoại lệ an toàn và bằng chứng DataOps nối hạ tầng với kết quả dữ liệu. Mục tiêu cuối cùng không phải “mọi file đều giống nhau”, mà là **môi trường có khác biệt chủ đích, có thể giải thích, kiểm chứng và khôi phục**.
