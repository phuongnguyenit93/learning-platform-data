# Quản lý drift giữa cấu hình khai báo và tài nguyên thực tế trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh vận hành

Trong module `CLOUD_PROVIDERS_ALIBABA`, hạ tầng được triển khai qua tài khoản **RAM**, mạng **VPC**, máy chủ **ECS**, kho đối tượng **OSS**, cơ sở dữ liệu, container **ACK**, serverless và các dịch vụ tích hợp sự kiện. Khi vận hành, ngoài pipeline triển khai chính thức, quản trị viên còn có thể thay đổi tài nguyên qua Alibaba Cloud Console/API, script, bộ tự động mở rộng, Kubernetes controller hoặc quy trình xử lý sự cố. Kết quả là **cấu hình khai báo** và **trạng thái đang chạy** có thể không còn khớp nhau.

**Configuration drift** là sự sai lệch giữa trạng thái tài nguyên thực tế với cấu hình mong muốn do hệ thống có thẩm quyền quản lý. Việc phát hiện drift chỉ là bước đầu. **Quản lý drift** đòi hỏi xác định ai sở hữu cấu hình, thay đổi có hợp lệ không, mức độ rủi ro, cách khắc phục, người phê duyệt và bằng chứng xác minh.

Bài học thuộc chương **Vận hành và quản lý thay đổi**, nên trọng tâm là **quy trình vận hành liên tục** chứ không chỉ hướng dẫn lệnh import Terraform. Sau bài học, người học có thể:

1. Phân biệt **desired state**, **observed state**, **state cache**, **compliance policy** và **event audit**.
2. Xây **owner map** theo field/resource để tránh Terraform, ROS, GitOps, HPA và script cùng ghi một thuộc tính.
3. Phát hiện drift bằng **Terraform plan**, **ROS drift detection**, **Argo CD** và **Alibaba Cloud Config**, tìm lịch thao tác qua **ActionTrail**.
4. Phân loại drift thành thay đổi nguy hiểm, thay đổi khẩn cấp có phê duyệt, thay đổi hợp lệ của controller và nhiễu do công cụ.
5. Chọn giữa **đưa tài nguyên về Git/IaC**, **cập nhật cấu hình khai báo theo hiện trạng**, hoặc **chuyển giao quyền quản lý**, có kế hoạch kiểm tra và rollback.
6. Thiết lập lịch kiểm tra, cảnh báo, ticket, SLA, bảo mật quyền và theo dõi chi phí cho nhiều account/region.

**Tình huống xuyên suốt:** hệ thống `order-api` chạy trên ECS/ACK trong VPC, dùng OSS và RDS. Cấu hình network và cloud resources do Terraform/ROS quản lý; manifests Kubernetes do Argo CD lấy từ Git. Một sự cố khiến nhóm vận hành tạm sửa rule của Security Group qua console, trong khi HPA liên tục thay số replicas Deployment. Cả hai đều tạo sai khác khi so với file khai báo, nhưng **không nên xử lý bằng cùng một quy tắc tự động**.

> Các account ID, địa chỉ IP, tên stack, resource ID, ngưỡng và lịch trong bài là **ví dụ minh họa**. Không thực thi thao tác thay đổi production nếu chưa có quyền và quy trình phê duyệt. Các lệnh phát hiện được đánh dấu read-only; những thao tác apply/correct/auto-remediation phải chạy riêng sau review.

## 2. Drift là gì? Không phải mọi sai khác đều là drift nguy hiểm

### 2.1. Bốn lớp trạng thái

| Lớp | Chứa thông tin nào? | Ví dụ | Câu hỏi |
| --- | --- | --- | --- |
| **Desired configuration** | Mã được phê duyệt trong Git/ROS template/policy | Security Group chỉ mở cổng 443 từ nguồn được phép | *Đáng lẽ phải như thế nào?* |
| **Observed resource** | Cấu hình thực tế do API cloud/Kubernetes trả | Security Group hiện có thêm rule 22/TCP | *Đang như thế nào?* |
| **IaC state/stack state** | Ánh xạ logical ID và thuộc tính đã ghi nhận | `alicloud_security_group.*` trong Terraform state | *Công cụ quản lý biết điều gì?* |
| **Compliance baseline** | Quy tắc an toàn/quản trị áp lên tài sản | OSS bucket không cho public write, RDS bật backup | *Có tuân thủ chính sách không?* |

**ActionTrail** lại là lớp **audit sự kiện API** trả lời *ai/identity nào gọi thao tác nào, vào lúc nào*; nó không thay API đọc cấu hình đang tồn tại. **Cloud Config** ghi lịch biến đổi tài nguyên và đánh giá compliance; nó không tự biết nội dung HCL hoặc Git của mọi đội nếu chưa cấu hình rule tương ứng.

```mermaid
flowchart LR
    G["Git / Terraform HCL / ROS template / GitOps"] --> C["Desired state"]
    API["Alibaba Cloud API / Kubernetes API"] --> A["Observed state"]
    S["Terraform state / ROS stack / Argo cache"] --> D["Recorded state"]
    P["Cloud Config compliance rules"] --> R["Policy state"]
    C --> COMP["So sánh và phân loại drift"]
    A --> COMP
    D --> COMP
    R --> COMP
    COMP --> T["Ticket + change review + remediation"]
    TRAIL["ActionTrail / Git PR / controller logs"] --> T
```

### 2.2. Phân biệt sai lệch theo nguyên nhân

| Tình huống | Có phải drift không? | Xử lý phù hợp |
| --- | --- | --- |
| Admin mở SSH từ Internet qua console, HCL không khai báo | **Drift cấu hình có rủi ro** | Điều tra, cô lập phơi lộ theo policy, reconcile có phê duyệt |
| CI sửa Git image digest nhưng chưa deploy production manual-sync | **Pending desired change**, không nhất thiết là out-of-band drift | Chờ approval/sync theo release process |
| HPA thay `Deployment.spec.replicas` theo CPU | **Drift dự kiến từ controller** nếu field ownership chưa được tách | Phân định owner, giới hạn ignore trên đúng field |
| ROS stack đang update qua change set được duyệt | **Thay đổi trong quy trình** | Đợi update hoàn thành; không kích hoạt rollback song song |
| Terraform provider đổi giá trị computed sau update | Có thể là **noise/schema normalization** | Kiểm tra provider version và rule compare |
| OSS bucket chuyển thành PublicReadWrite trái policy | **Compliance violation** và có thể đồng thời là IaC drift | Ưu tiên containment, audit, review chính sách |
| ECS bị thay qua Auto Scaling Group | Có thể là hành vi **theo controller** | Quản lý ESS/Launch Template, không import từng ECS ephemeral |
| Resource bị xóa ngoài stack hoặc state | **Drift nghiêm trọng** | Xác minh người xóa, backup/DR, kế hoạch tái tạo |

Một hệ thống có thể **không có Terraform diff** nhưng vẫn **không tuân thủ Cloud Config**. Ví dụ HCL đang khai báo một OSS bucket public; Terraform thấy đúng desired code nên plan trống, trong khi compliance rule đánh giá bucket không phù hợp. Cần **cả hai phép đo**.

### 2.3. Mô hình ranh giới ownership

Một physical resource hoặc một field có thể được nhiều controller *đọc*, nhưng nên chỉ có **một owner được phép ghi** trong trạng thái bình thường:

```text
VPC / vSwitch / Security Group / ECS templates  -> Terraform hoặc ROS
ACK Deployment image, probes, resources          -> GitOps/Argo CD
ACK Deployment replicas khi có HPA               -> HPA controller
Ứng dụng / business config secrets               -> Secrets Manager + controller chuyên trách
RDS/OSS data lifecycle                           -> Dịch vụ dữ liệu + policy riêng
Cloud Config / ActionTrail                        -> Quan sát, audit, compliance
Break-glass operator                              -> Ngoại lệ ngắn hạn, có ticket + thời hạn
```

**Không bắt hai controller liên tục sửa cùng một thuộc tính**. Hiện tượng “thay xong bị đổi lại” có thể là xung đột ownership, không phải controller lỗi.

## 3. Thiết kế mô hình quản trị drift theo tài sản

### 3.1. Inventory trước, detector sau

Nếu chỉ chạy `terraform plan` trong một workspace, bạn bỏ sót tài nguyên tạo ngoài state. Trước tiên lập danh mục tài sản từ ECS/OSS/RDS/VPC/ACK và Alibaba Cloud Config; map vào IaC owner.

| Trường | Ví dụ | Công dụng |
| --- | --- | --- |
| `asset_id` | `sg-example123` | Khóa đối chiếu physical resource |
| `resource_type` | `ALIYUN::ECS::SecurityGroup` | Xác định công cụ hỗ trợ |
| `account/region` | `prod / ap-southeast-1` | Không nhầm tài nguyên trùng tên |
| `environment` | `production` | Chọn SLA và approval |
| `business_owner` | `order-platform` | Chịu trách nhiệm tác động nghiệp vụ |
| `config_owner` | `network-iac` | Nơi lưu desired config |
| `controller` | Terraform workspace `network-prod` | Nguồn quản lý trạng thái |
| `desired_revision` | Git SHA / ROS stack version | Tái tạo desired state |
| `managed_fields` | SG inbound rules, tags | Phạm vi so sánh thực sự |
| `criticality` | high | Ưu tiên xử lý |
| `approved_exception` | `CHG-2026-042`, hết hạn 2 giờ | Tránh cảnh báo giả trong incident |
| `last_verified_at` | UTC timestamp | Đánh giá mức độ mới của bằng chứng |

Hãy tính tỷ lệ **coverage** theo tất cả tài nguyên quan trọng đang tồn tại, không chỉ theo số tài nguyên được công cụ IaC quản lý. Một tài nguyên không có owner cần được đưa vào **unmanaged inventory**, không được coi là “không drift”.

### 3.2. Tách theo phạm vi quản lý

- **Cloud infrastructure:** VPC, Security Group, ECS launch/config, SLB/ALB, OSS policy, RDS instance, RAM permissions.
- **Cluster infrastructure:** ACK add-ons, node pools, CRDs, namespaces, network policies.
- **Workload GitOps:** Deployments, Services, Ingress, ConfigMaps, HPA, rollout policy.
- **Data and runtime:** dữ liệu RDS, object OSS, OS packages, application flags và phiên bản schema; không phải mọi thứ được Terraform/ROS/Argo CD đọc ra.
- **Compliance:** Internet exposure, encryption/backup, logging, IAM MFA, public access và những quy tắc do Cloud Config/CSPM đánh giá.

Không áp một thuật toán diff JSON vào mọi loại tài nguyên; cần **schema-aware comparison** và nguồn bằng chứng riêng cho thuộc tính runtime.

### 3.3. Gán mức độ rủi ro

Đề xuất phân loại trước khi xây tự động hóa:

| Severity nội bộ | Ví dụ | Nguyên tắc phản ứng |
| --- | --- | --- |
| **Critical** | OSS public write, RAM AdministratorAccess cấp sai, SG mở cổng quản trị public trên host nhạy cảm | Triage tức thời, containment có thẩm quyền, mở incident |
| **High** | RDS backup/encryption bị tắt, SG network rule mở rộng trái chuẩn | Ưu tiên trong ngày theo SLO tổ chức, đánh giá blast radius |
| **Medium** | ECS instance type/tag owner thay không qua PR, giảm số replica cố định | Ticket + review theo change window |
| **Low/noise** | Tag không bảo mật do hệ thống tự sinh, property provider normalize | Ghi nhận, cải thiện detector/owner mapping |

Mức trên là **gợi ý quản trị**, không phải chuẩn scoring chính thức của Alibaba Cloud. Trong thực tế phải xét dữ liệu nhạy cảm, exploitability, exposure, business criticality, kiểm soát bù và khả năng rollback.

## 4. Bốn công cụ chính và giới hạn phát hiện

| Công cụ | So sánh gì? | Dùng tốt cho | Điểm mù |
| --- | --- | --- | --- |
| **Terraform plan** | HCL desired với remote state sau refresh theo provider schema | VPC/ECS/OSS/RDS/RAM được Terraform quản lý | Tài nguyên chưa import; field provider không quản lý hoặc `ignore_changes` |
| **ROS DetectStackDrift** | Template/stack với thuộc tính thực tế được hỗ trợ | ROS stacks và resource/stack group drift | Chỉ một số resource types/properties/states hỗ trợ |
| **Argo CD diff/health** | Manifest Git render với Kubernetes live objects | ACK manifests, image, config, resource presence | Runtime/state, field ignore, data, CRDs/controller khác |
| **Alibaba Cloud Config** | Snapshot tài nguyên, lịch cấu hình và quy tắc compliance | Quét nhiều account/region và policy baseline | Không đại diện cho toàn bộ IaC desired; scope resource hỗ trợ |
| **ActionTrail** | API control-plane events và identity | Tìm actor/operation, timeline root cause | Không thay trạng thái live; coverage/retention phụ thuộc cấu hình |
| **SLS, CloudMonitor, ARMS** | Logs, metrics và traces tác động hệ thống | Xác minh health và SLO sau remediation | Không quyết định config nào đúng về mặt policy |

Điểm mạnh đến từ **kết hợp bằng chứng**: IaC nói nên như thế nào, API nói đang thế nào, Config nói có tuân thủ không, ActionTrail nói ai đã thao tác và observability nói thay đổi ảnh hưởng dịch vụ ra sao.

## 5. Terraform: phát hiện drift an toàn

### 5.1. `plan` thường và `plan -refresh-only`

Với workspace đã quản lý resource:

- `terraform plan` mặc định làm mới remote objects, sau đó lập kế hoạch đưa cloud về **HCL desired**. Khi HCL thay đổi chưa apply, plan có thể có diff dù không có out-of-band drift.
- `terraform plan -refresh-only` cho biết **state sẽ được cập nhật thế nào** nếu đồng bộ với remote objects; chế độ này **không thực hiện thay đổi remote** và **không ghi state mới** khi chỉ chạy plan.
- `terraform apply -refresh-only` sẽ thay đổi **state** theo observed resource (và outputs liên quan), **không sửa remote resource** bằng chế độ đó; chỉ thực hiện sau khi đã review và chấp nhận hệ quả đối với state.
- `terraform refresh` là lệnh cũ tự cập nhật state, hiện đã deprecated; không dùng thay `plan -refresh-only` trong job detection.
- `-refresh=false` có thể bỏ qua remote changes; không phù hợp cho bài toán phát hiện drift.

**Các lệnh chỉ quan sát:**

```bash
# Chạy trong đúng workspace, với backend state đã cấu hình an toàn.
terraform init -input=false
terraform validate

# So sánh remote với state đang ghi nhận (read-only plan).
terraform plan -refresh-only -input=false -no-color

# So sánh actual với HCL desired (read-only plan).
terraform plan -input=false -no-color
```

`plan` có thể làm lộ thông tin nhạy cảm trong stdout/artifact. Không đưa plan/state vào log CI public. IAM cho job detection cần đọc provider resources, đọc state và khóa state nếu backend yêu cầu; không mặc định có quyền `Delete*` hoặc `Update*` đối với tài nguyên cloud.

### 5.2. `-detailed-exitcode` trong CI

Terraform trả mã:

| Exit | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `0` | Plan thành công, không có diff | Ghi trạng thái kiểm tra |
| `1` | Plan lỗi; **không có kết luận** về drift | Alert pipeline/detection failure |
| `2` | Plan thành công, **có diff** | Tạo finding để phân loại; không tự apply |

Bash mẫu chỉ xuất **summary**, giữ report ở nơi có quyền:

```bash
set +e
terraform plan -refresh-only -detailed-exitcode \
  -input=false -no-color > drift-report.txt 2>&1
rc=$?
set -e

case "$rc" in
  0)
    echo "Terraform drift check: no state changes reported"
    ;;
  1)
    echo "Terraform drift check FAILED; inspect secure report"
    exit 1
    ;;
  2)
    echo "Terraform drift check found differences; create review ticket"
    ;;
  *)
    echo "Unexpected Terraform exit code: $rc"
    exit "$rc"
    ;;
esac
```

**Exit 2 không đồng nghĩa cấu hình có lỗi bảo mật**. Có thể do provider chuẩn hóa thuộc tính, tag do controller tạo, resource bị xóa, HCL thay đổi chưa apply hoặc dữ liệu stale. Với detection của production, lưu hash/revision và **review toàn bộ plan** trước bất kỳ remediation nào.

### 5.3. Ví dụ SG rule mở sai nguồn

Định nghĩa mong muốn (mang tính minh họa theo provider đã pin):

```hcl
resource "alicloud_security_group_rule" "admin_ssh" {
  type              = "ingress"
  ip_protocol       = "tcp"
  port_range        = "22/22"
  security_group_id = var.admin_security_group_id
  cidr_ip           = var.approved_admin_cidr
  policy            = "accept"
}
```

`var.approved_admin_cidr` phải là **dải IP quản trị được phê duyệt**, không phải `0.0.0.0/0`. Nếu ai đó đổi rule ngoài IaC thành một nguồn rộng hơn, Terraform plan có thể hiển thị update/replace tùy schema. Nếu rule được thêm hoàn toàn **ngoài các resource Terraform quản lý**, plan có thể **không thấy rule mới** khi provider không sở hữu toàn bộ collection; cần kiểm tra Cloud Config/ActionTrail và security group API đầy đủ.

**Không kết luận:** “Terraform plan báo No changes nên không có cổng mới mở.” Đó là lỗi phổ biến khi quên phạm vi **cái gì được quản lý**.

### 5.4. Trạng thái và locking

State backend (ví dụ **OSS** kết hợp **Tablestore locking** khi cấu hình hỗ trợ) phải bảo vệ quyền đọc/ghi, có versioning và kiểm soát đồng thời. Không dùng `-lock=false` để vượt lock đang được người khác nắm giữ. Không gọi `terraform state rm` để làm drift “biến mất”, vì điều đó chỉ bỏ quản lý tài nguyên ra khỏi state và có thể khiến nó bị bỏ mặc.

## 6. ROS: drift của Stack và Resource

### 6.1. Khả năng và điều kiện

**Alibaba Cloud Resource Orchestration Service (ROS)** dùng template YAML/JSON để quản lý stack. ROS cho phép:

- **DetectStackDrift:** so sánh stack với cấu hình thực tế.
- **DetectStackResourceDrift:** kiểm tra resource cụ thể theo điều kiện đã thực hiện stack-level detection.
- **Detect drift on a stack group:** đánh giá các stack thành viên khi resource type được hỗ trợ.
- **View drift details:** expected/actual properties cho các resource được kiểm tra.

Theo tài liệu ROS hiện hành, drift detection chỉ hỗ trợ **một số trạng thái stack** như `CREATE_COMPLETE`, `UPDATE_COMPLETE`, `UPDATE_FAILED`, `ROLLBACK_COMPLETE` và các trạng thái khác được công bố; **không phải mọi resource type/property** đều hỗ trợ. Xem giới hạn trước khi đặt kỳ vọng cho hệ thống.

### 6.2. Quy trình read-only trên console

1. Vào **ROS → Stacks**, chọn đúng tài khoản/region.
2. Mở stack, chọn tab **Drift** và **Detect Stack Drift**.
3. Đợi quá trình phát hiện hoàn tất; lời gọi khởi chạy thành công chưa đồng nghĩa kiểm tra thành công.
4. Xem **Stack Drift Status**, các **Resource Drift Status** và **View Drift Details**.
5. Đối chiếu logical ID, physical resource ID, thuộc tính expected và actual.
6. Ghi kết quả vào ticket với stack version, owner, UTC time và link chứng cứ.

Ví dụ lệnh khởi chạy (cần Alibaba Cloud CLI đã đăng nhập bằng identity được ủy quyền):

```bash
aliyun ros DetectStackDrift \
  --RegionId ap-southeast-1 \
  --StackId "<actual-stack-id>"
```

Đây là **lệnh khởi tạo tác vụ kiểm tra**, không phải lệnh sửa stack. Tra tiếp **GetStackDriftDetectionStatus** và **ListStackResourceDrifts** (hoặc các màn hình tương đương) để lấy kết quả; đừng báo `IN_SYNC` từ mã HTTP thành công.

### 6.3. Diễn giải drift statuses

| Trạng thái | Ý nghĩa | Gợi ý |
| --- | --- | --- |
| `IN_SYNC` | Thuộc tính hỗ trợ kiểm tra khớp template | Không bao gồm thuộc tính ngoài scope |
| `MODIFIED` | Có thuộc tính hiện tại khác expected | Xem before/after và nguồn thay đổi |
| `DELETED` | Resource vật lý bị xóa ngoài ROS | Đánh giá khôi phục và phụ thuộc |
| `NOT_CHECKED` | Resource chưa được kiểm tra | Không tính là compliant |
| `DETECTION_IN_PROGRESS` | Tác vụ đang chạy | Chờ kết quả |
| `DETECTION_FAILED` | Tác vụ hoặc một số resource gặp lỗi | Mở finding “blind spot”, không coi là sạch drift |

Với stack group, cần phân biệt **drift do thao tác ngoài ROS** với **stack member được cập nhật qua ROS**. Template của stack member khác template nhóm không nhất thiết được báo giống một external drift, nên phải theo dõi cả cấu hình quản lý stack group.

### 6.4. Sửa drift trong ROS

- **Actual → template:** update stack/change set để đưa resource về template mong muốn, review dependency và downtime.
- **Template → actual:** khi thay đổi live là hợp lệ, dùng cơ chế cập nhật template hoặc `UpdateStackTemplateByResources` cho trường hợp được hỗ trợ; chạy drift detection trước và review template mới sau đó.
- **Ngoài scope:** nếu resource không hỗ trợ drift, dùng Cloud Config/API/health checks và ghi rõ coverage gap.

Không dùng **Correct template** để hợp thức hóa security violation mà chưa qua người quản lý policy. Một stack có trạng thái `IN_SYNC` cũng có thể đang mô tả cấu hình **không an toàn**, nếu template gốc vốn sai.

## 7. ACK GitOps: drift trong Kubernetes

### 7.1. Hai trạng thái không được đánh đồng

Với **Argo CD** trên ACK hoặc **ACK One GitOps**, ứng dụng có:

- **Sync status:** `Synced` hay `OutOfSync` khi live manifests khác cấu hình render từ Git.
- **Health status:** `Healthy`, `Progressing`, `Degraded`, `Missing` hoặc `Unknown` tùy resource/health assessment.

Một ứng dụng **Synced + Degraded** có manifest đúng nhưng Pod `CrashLoopBackOff`, pull image thất bại hoặc probe lỗi. Một ứng dụng **OutOfSync + Healthy** có thể là thay đổi image hợp lệ chưa sync hoặc drift live. Cần cả hai góc nhìn.

Kiểm tra trong phiên Argo CD đã xác thực:

```bash
# Read-only đối với ứng dụng do Argo CD quản lý.
argocd app get order-api-production
argocd app diff order-api-production

# Quan sát workload thật trên ACK.
kubectl get deployment order-api -n order-production
kubectl describe deployment order-api -n order-production
```

**ACK One GitOps** có thể quản lý Argo CD tại Fleet/control plane, nên lệnh truy cập và location Application CR khác cài đặt Argo CD tự quản trên cluster; lấy context/kubeconfig đúng nơi.

### 7.2. `selfHeal`, `prune` và rủi ro tự sửa

```yaml
# Chỉ là ví dụ một phần Argo CD Application.
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
```

- `enabled` cho phép auto sync.
- `selfHeal` cho phép controller sửa live drift về Git trong phạm vi quản lý và điều kiện sync.
- `prune: false` không tự xóa resource biến mất khỏi Git; an toàn hơn cho giai đoạn adoption.
- `prune: true` có thể xóa resource khỏi ACK khi không còn trong Git; cực kỳ thận trọng với PVC/CRD và resource stateful.
- `ignoreDifferences` giúp bỏ qua các field do controller khác sở hữu, nhưng dùng quá rộng sẽ che rủi ro.

**Break-glass trên ACK:** nếu SRE tạm sửa Deployment để cứu dịch vụ, một ứng dụng bật `selfHeal` có thể ghi đè thay đổi đó rất nhanh. Phải có quy trình khóa/điều chỉnh auto-sync tạm thời theo nguồn Application/ApplicationSet, ticket, thời hạn và PR đưa desired state về thực tế. Với ApplicationSet, sửa trực tiếp child Application có thể bị ApplicationSet controller ghi lại.

### 7.3. HPA không phải drift phải “sửa” mỗi phút

Nếu `HorizontalPodAutoscaler` sở hữu `Deployment.spec.replicas`, không để GitOps liên tục đặt lại replicas. Một lựa chọn là không khai báo replicas cố định trên resource do HPA quản lý hoặc chỉ ignore đúng field đó.

Ví dụ giới hạn ignore ở **một Deployment**:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: order-api
      namespace: order-production
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

Chỉ áp dụng sau khi xác minh đúng resource owner và version Argo CD. `ignoreDifferences` ảnh hưởng phép so sánh; `RespectIgnoreDifferences=true` giúp sync tôn trọng field được ignore theo điều kiện hỗ trợ. Không ignore toàn bộ `spec` vì image, quyền, networking hoặc security context có thể bị thay đổi trái phép mà không báo drift.

## 8. Alibaba Cloud Config: theo dõi thay đổi và tuân thủ

### 8.1. Cloud Config bổ sung gì cho IaC?

**Alibaba Cloud Config** giám sát **resource configurations** được hỗ trợ, ghi lịch thay đổi/quan hệ và đánh giá compliance qua rules. Công cụ này rất hữu ích để phát hiện vấn đề **ngoài phạm vi Terraform/ROS/Argo CD**, ví dụ bucket OSS do ai đó tạo mới hoặc Security Group không thuộc một workspace quản lý.

Các chức năng quan trọng:

- **Global Resources:** tìm tài nguyên theo ID, region, type và account group.
- **Historical Configuration Changes:** xem before/after của core configuration, thay đổi quan hệ và Operation Log liên quan ActionTrail.
- **Compliance Timeline:** lịch kết quả đánh giá của rule sau các lần kích hoạt.
- **Rule Evaluation:** kiểm tra một chuẩn cụ thể như bucket không public write, RAM policy và RDS backup.
- **Remediation:** một số rule có template remediation qua **Operation Orchestration Service (OOS)** hoặc custom remediation qua **Function Compute (FC)** khi cấu hình và quyền cho phép.

**Quan trọng:** Cloud Config **chỉ giám sát các resource types đang nằm trong monitoring scope**. Nếu loại tài nguyên bị bỏ khỏi phạm vi hoặc chưa được hỗ trợ, không có lịch thay đổi mới cho loại đó.

### 8.2. Giới hạn thời gian và bằng chứng

Theo hướng dẫn Cloud Config tháng 6/2026, cấu hình và quan hệ được kiểm tra theo **chu kỳ khoảng 10 phút**. Một cấu hình bị sửa rồi hoàn tác **trong cùng khoảng kiểm tra** có thể không tạo node lịch sử. Đừng coi Cloud Config là công cụ phát hiện từng sự kiện realtime tuyệt đối; bổ sung **ActionTrail**, alert sự kiện, security controls và audit khi cần.

Phân biệt:

1. **Configuration history** trả lời tài nguyên **đã được quan sát khác nhau ở những thời điểm nào**.
2. **Compliance history** trả lời rule **đã đánh giá pass/fail khi nào**, không phải mọi attribute diff.
3. **ActionTrail** trả lời thao tác API và danh tính liên quan, có thể cho bằng chứng khi Config không ghi node do thay đổi quá ngắn.
4. **Terraform/ROS/GitOps** trả lời chênh lệch với desired khai báo riêng của từng owner.

### 8.3. Quy trình điều tra từ Cloud Config

1. Mở **Cloud Config → Resources → Global Resources**, chọn account group/region đúng.
2. Tìm physical ID, kiểm tra **Monitoring** và các thuộc tính hiện tại.
3. Mở **Historical Configuration Changes**, xem thay đổi core config/relationship và thời điểm UTC.
4. Mở **Operation Log** hoặc ActionTrail event gắn với node thay đổi nếu có.
5. Xem **Compliance Timeline** và rule violation tương ứng.
6. Mở HCL/template/Git revision của owner để xác định desired state tại thời điểm đó.
7. Tạo finding có chứng cứ: physical ID, property, expected/actual, actor, ticket/change window, thời điểm và risk level.
8. Nếu không có node Config nhưng ActionTrail ghi API call, kiểm tra giới hạn chu kỳ, monitoring scope và thao tác rollback nhanh.

### 8.4. Auto-remediation có thể gây gián đoạn

Cloud Config hỗ trợ template remediation qua **OOS** và custom remediation qua **Function Compute**, nhưng việc bật tự sửa không phải lựa chọn mặc định cho mọi rule.

Ví dụ nếu một bucket OSS cần public access cho một kịch bản được phê duyệt, rule tự sửa **Bucket ACL thành Private** có thể làm gián đoạn client. Cần review cách **khóa truy cập sai** mà vẫn giữ dịch vụ hợp lệ; với drift mạng/identity/stateful resource, thường chọn **manual remediation** trước.

**Đề xuất:** chỉ cân nhắc tự sửa rule đơn giản, có phạm vi hẹp, hành động idempotent, có test/rollback và owner duyệt. Với rule có nguy cơ `destroy`, thay SG/RAM hàng loạt, restart ECS/RDS, **không bật auto-remediation** chỉ để tăng compliance percentage.

## 9. ActionTrail và truy vết nguyên nhân

**ActionTrail** là nguồn audit các API control-plane trong Alibaba Cloud. Khi phát hiện drift, truy:

- `eventTime` / thời điểm UTC.
- `eventName` / thao tác API liên quan.
- `userIdentity` (RAM user/role/service identity).
- Resource ID, account, region, source IP, error code và request ID nếu được cung cấp.
- Có sự kiện `UpdateSecurityGroupRule`, thay ACL, sửa RAM policy, sửa RDS backup settings, hoặc thay đổi được công cụ ghi nhận không?
- Liên hệ với `Git PR`, deployment pipeline run, ROS stack events, Terraform apply audit và incident ticket.

**Lưu ý** API event tên cụ thể thay đổi theo sản phẩm; đừng chỉ tìm một tên `Modify*` duy nhất mà bỏ qua các API tạo/xóa rule hoặc batch actions. Một RAM role có thể được nhiều workload dùng: phải kết hợp session/CI identity và thời gian để quy trách nhiệm chính xác, không suy người thật chỉ từ tên role.

Ví dụ dòng thời gian điều tra:

```text
09:01 UTC   CHG-471 được phê duyệt cho rollback order-api
09:04 UTC   ActionTrail ghi API thay Security Group
09:06 UTC   CloudMonitor ghi traffic qua gateway thay đổi
09:10 UTC   Cloud Config ghi node khác cấu hình mong muốn
09:12 UTC   Terraform scheduled plan báo diff
09:15 UTC   SRE xác nhận thay đổi liên quan CHG-471; hết hạn 10:00
09:35 UTC   PR sửa IaC hoặc kế hoạch revert được review
10:05 UTC   Kiểm tra Config/plan và smoke test pass
```

Các mốc là **dữ liệu mô phỏng**; trong thực tế sự kiện có thể trễ và clock lệch. Không tin một nguồn duy nhất khi xây timeline.

## 10. Vòng đời xử lý drift có kiểm toán

### 10.1. Luồng chuẩn

```mermaid
flowchart TD
    A["Detection: plan / ROS / Argo / Config"] --> B["Tạo finding + deduplicate"]
    B --> C["Xác minh asset, owner, expected/actual, evidence"]
    C --> D["Tìm change/incident và ActionTrail"]
    D --> E{"Là thay đổi hợp lệ?"}
    E -->|Không| F["Đánh giá severity, containment nếu nguy hiểm"]
    E -->|Có| G{"Có trở thành chuẩn mới?"}
    E -->|Noise/controller-owned| H["Sửa detector/owner mapping"]
    G -->|Có| I["PR cập nhật desired state"]
    G -->|Không| J["Lập kế hoạch revert khi hết exception"]
    F --> K["Review plan/change set + backup"]
    J --> K
    I --> L["Review Git + policy + approvals"]
    K --> M["Apply/sync có kiểm soát"]
    L --> M
    M --> N["Verify config + health + drift rescan"]
    H --> N
    N --> O["Đóng finding, audit, cập nhật playbook"]
```

Định nghĩa trạng thái nội bộ cho mỗi finding:

```text
NEW -> TRIAGED -> ACKNOWLEDGED -> PLAN_APPROVED
    -> IN_REMEDIATION -> VERIFYING -> RESOLVED

Ngoại lệ: FALSE_POSITIVE / ACCEPTED_RISK_WITH_EXPIRY / BLOCKED
Nếu verify fail: REOPEN -> TRIAGED
```

**Không tự đóng finding khi người vận hành nhấn Ignore, Correct Template hay plan trống**. Phải có bằng chứng rằng phần cấu hình được quản lý đã khớp hoặc exception được phê duyệt còn hiệu lực.

### 10.2. Ba hướng reconcile

| Hướng | Ý nghĩa | Khi chọn | Kiểm soát |
| --- | --- | --- | --- |
| **Actual → desired** | Dùng Terraform apply, ROS change set hoặc Argo sync để đưa live về cấu hình đã duyệt | Thay đổi trái policy, break-glass đã hết hạn | Blast radius, backup/rollback, approval, health check |
| **Desired → actual** | Tạo PR cập nhật HCL/ROS template/Kustomize theo thay đổi live đã được phê duyệt | Thay đổi incident hữu ích và sẽ giữ lâu dài | Security review; không hợp thức hóa sai phạm |
| **Thay ownership** | Bỏ quản lý property/resource trong một controller và giao cho owner khác | ASG/HPA/controller mới tiếp quản | Bàn giao rõ, không để orphan resource |

Chọn hướng xử lý bằng **nguồn có thẩm quyền và quyết định risk owner**, không chỉ bằng lệnh có thể làm cho dashboard xanh nhanh nhất.

### 10.3. Mẫu ticket drift

```yaml
finding_id: DRIFT-2026-0042
detected_at_utc: 2026-11-29T09:12:00Z
source: terraform-refresh-plan
account: prod-example
region: ap-southeast-1
resource_type: alicloud_security_group_rule
physical_id: <scoped-resource-id>
config_owner: network-platform
business_owner: order-api
desired_revision: <git-commit-sha>
property: cidr_ip
expected: 10.20.0.0/16
actual: 0.0.0.0/0
risk: HIGH
change_reference: CHG-471
decision: revert_after_approved_window
approver: <role-name>
expiry_utc: 2026-11-29T10:00:00Z
verification:
  - terraform-plan
  - cloud-config-state
  - application-smoke-test
```

Mẫu này minh họa schema; không đưa full state, secrets, AccessKey hay dữ liệu nhạy cảm vào ticket phổ thông. Nếu cần đính kèm plan/state, dùng kho bảo mật có RAM quyền hạn.

## 11. Break-glass và thay đổi khẩn cấp

Không phải sự cố nào cũng cho phép chờ một pipeline đầy đủ. Ví dụ tấn công vào cổng quản trị đang diễn ra, nhóm bảo mật có thể phải chặn traffic ngay qua console theo **emergency change procedure** đã được chấp thuận.

Một quy trình break-glass tối thiểu:

1. **Kích hoạt:** ghi incident ID, người chỉ huy, tài nguyên, lý do và mức nguy hiểm.
2. **Quyền:** dùng RAM role khẩn cấp có MFA/just-in-time access, session ghi audit, không chia sẻ root credentials.
3. **Thời hạn:** quy định `exception_until` và ai chịu trách nhiệm khôi phục/cập nhật IaC.
4. **Giới hạn:** chỉ đổi đúng thuộc tính cần containment, không sửa rộng vì thuận tiện.
5. **Thông báo:** báo chủ sở hữu IaC/Argo CD trước nếu hành động có thể bị `selfHeal` hoặc pipeline ghi đè.
6. **Bảo toàn chứng cứ:** ActionTrail, screenshot/metadata tối thiểu, event IDs, CloudMonitor/SLS metrics.
7. **Hậu kiểm:** trong cửa sổ hậu sự cố, PR cập nhật desired state hoặc revert live về chuẩn; peer review và drift rescan.
8. **Thu hồi:** gỡ quyền break-glass khi hết hạn, đóng exception và tổ chức postmortem khi cần.

**Nguy cơ đặc biệt:** nếu auto-heal của Config/OOS, Argo CD hoặc Terraform automation vẫn chạy, nó có thể hoàn tác thao tác cứu sự cố ngay lập tức. Cần cơ chế **pause có thời hạn, owner và audit** trước khi cho phép sửa live. Không “tắt toàn bộ monitoring” hay xóa detector để tránh cảnh báo.

## 12. Tự động hóa detection nhưng tách remediation

### 12.1. Kiến trúc job định kỳ

```mermaid
flowchart LR
    SCH["Scheduler / CI schedule"] --> ENUM["Inventory theo account, region, owner"]
    ENUM --> READ["Read-only Terraform/ROS/Argo/Config"]
    READ --> NORM["Normalize & deduplicate"]
    NORM --> RISK["Severity + policy + exception check"]
    RISK --> TICKET["Ticket, alert, dashboard"]
    TICKET --> APPROVE["Change review"]
    APPROVE --> APPLY["IaC/GitOps remediation pipeline riêng"]
    APPLY --> CHECK["Verify + rescan + business SLO"]
    CHECK --> TICKET
```

Giữa hai pipeline:

- **Detection identity:** quyền đọc Cloud API/Kubernetes, Git state/ROS drift và cấu hình; không có quyền sửa resource.
- **Remediation identity:** chỉ quyền cần thay đổi trong phạm vi đã phê duyệt, kích hoạt có điều kiện và ghi ActionTrail/Git/CI audit.
- **Scheduler:** theo mức quan trọng; ví dụ production critical kiểm tra thường xuyên hơn staging, có jitter để tránh gọi API burst.
- **Alert routing:** security drift gửi security on-call, availability/cost drift gửi SRE và application owner.
- **Data storage:** lưu finding summary trong SLS/DB hoặc hệ thống ticket có retention và quyền phù hợp; không ghi binary Terraform state vào log công khai.

### 12.2. Tránh race condition

Nếu chạy kiểm tra ngay khi Terraform apply/ROS stack update/Argo rollout đang diễn ra, bạn có thể thấy diff tạm thời và tạo false positive. Thiết kế:

1. Tôn trọng Terraform remote **state lock** và tránh can thiệp khi có apply.
2. Với ROS, đợi stack về trạng thái ổn định trước `DetectStackDrift`.
3. Với ACK GitOps, đọc operation/sync status, tránh khởi tạo rollback khi rollout chưa kết thúc.
4. Có debounce/“pending verification” cho drift ít nghiêm trọng, nhưng **không trì hoãn** cảnh báo Critical exposure.
5. Ghi rõ detection time và consistency window; không xóa bằng chứng của transient drift.

**Đừng chỉ dùng một global timer** cho mọi API. Rate limits, tính năng và vùng hỗ trợ khác nhau, nên hãy chia batch và retry có backoff giới hạn.

### 12.3. Tại sao không tự động `terraform apply` từ exit code 2?

Exit code 2 chỉ nói **có diff**; trong diff có thể có:

- ECS `instance_type` cần replacement.
- Security Group rule mở cổng để phục vụ một incident hợp lệ.
- RDS/OSS property có nguy cơ downtime hoặc data loss.
- HCL vừa được review nhưng chưa đến lịch triển khai.
- Thay đổi chỉ do provider normalize.

Một job auto-apply sẽ biến drift detector thành hệ thống thay đổi production không qua review. Nên giữ human approval cho các resource quan trọng và chỉ auto-remediate hành động đã được kiểm chứng **an toàn, idempotent, dễ rollback** trong scope hẹp.

## 13. Runbook: ba tình huống cụ thể

### 13.1. Security Group bị mở SSH rộng

**Dấu hiệu:** Cloud Config rule báo public administration exposure; Terraform plan báo inbound CIDR thay đổi, ActionTrail có API thay rule.

**Các bước:**

1. Xác định physical SG ID, các ECS đang gắn, region, business owner và thời điểm thay đổi.
2. Kiểm tra cổng có thực sự reachable từ Internet dựa trên network topology, SG/NACL, EIP/ALB/bastion, **không suy chỉ từ một rule**.
3. Nếu trái policy và nguy hiểm, kích hoạt security incident/containment theo thẩm quyền; hạn chế nguồn SSH về dải quản trị đã được duyệt.
4. Đọc ActionTrail để tìm actor và ticket, kiểm tra có break-glass hợp lệ không.
5. So sánh toàn bộ SG rules và HCL owner; phân biệt rule được thêm mới ngoài state với rule được Terraform quản lý.
6. Review plan/change set, đảm bảo không xóa rule hợp lệ hoặc thay resource gây mất kết nối ứng dụng.
7. Thực hiện sửa qua IaC hoặc emergency path, kiểm tra SSH bastion vẫn truy cập, traffic API và CloudMonitor.
8. Chạy lại Terraform plan/Cloud Config rule; cập nhật owner, ticket và policy chống tái diễn.

**Không làm:** chạy `terraform destroy`, mở tất cả inbound để “test”, hoặc cập nhật HCL thành `0.0.0.0/0` chỉ để hết diff.

### 13.2. ACK Deployment liên tục báo `OutOfSync`

**Dấu hiệu:** Argo CD báo `OutOfSync` mỗi vài phút; workload vẫn `Healthy`.

**Các bước:**

1. Xem `argocd app diff`, tìm đúng JSON pointer/field chênh lệch.
2. Nếu là `/spec/replicas` và có HPA sở hữu, xác nhận desired policy của HPA và tách field ownership.
3. Nếu là `image`, `securityContext`, `serviceAccountName` hoặc `NetworkPolicy`, coi đó là drift cần review, **không ignore**.
4. Đối chiếu Git SHA, Argo sync history, Kubernetes audit/events và người thao tác `kubectl`.
5. Chọn sửa Git, sync cluster hay sửa phạm vi ignore một cách tối thiểu; kiểm tra ApplicationSet nếu có.
6. Chạy health/smoke test, xác minh `Synced` sau thời gian ổn định và `Healthy` đúng nghĩa.

**Không làm:** đặt `ignoreDifferences` cho toàn bộ `spec` hoặc tắt auto sync mãi mãi vì một field do HPA điều chỉnh.

### 13.3. OSS bucket public do thay đổi ngoài IaC

**Dấu hiệu:** Cloud Config đánh giá bucket `NON_COMPLIANT`, Terraform plan không có diff.

**Các bước:**

1. Xác định bucket/account/region, quyền public theo **ACL, bucket policy** và các cơ chế khác; không chỉ xem một flag.
2. Kiểm tra tính hợp lệ của public access theo nghiệp vụ và classification dữ liệu.
3. Dùng Cloud Config lịch cấu hình và ActionTrail để xác định API/identity liên quan.
4. Điều tra Terraform scope: bucket không thuộc state, hoặc provider không quản lý field tương ứng, hoặc policy do nguồn khác sở hữu.
5. Nếu là vi phạm, chặn public access theo policy/incident plan, kiểm tra ứng dụng có yêu cầu public read thật không để tránh sự cố lan rộng.
6. Cập nhật HCL/ROS/cloud policy để desired state mô tả **đủ** bucket ACL/policy/public-access controls; thêm compliance test ngăn tái diễn.
7. Verify bucket private/authorized read hoạt động, SLS/CloudMonitor không có lỗi mới, Cloud Config re-evaluation pass.

**Không làm:** chỉ chạy `terraform plan -refresh-only` rồi thông báo “đã an toàn”. Plan trống và compliance pass là hai phép kiểm tra độc lập.

## 14. Drift và rủi ro dữ liệu/stateful services

Không mọi cấu hình có thể rollback bằng cách áp manifest cũ. Ví dụ:

- **RDS:** thay encryption/backup/instance family có thể cần thao tác migration, restart, backup và khả năng tương thích.
- **OSS:** thay ACL/policy có thể cắt quyền ứng dụng; xóa bucket hoặc lifecycle rule có thể làm mất object không khôi phục được.
- **ECS:** thay instance type, disk, networking có thể làm reboot/replace, ảnh hưởng IP và volume.
- **ACK:** prune PVC/CRD/operator có thể phá vỡ lưu trữ hoặc workload; Git revert không khôi phục dữ liệu đã mất.
- **RAM/KMS:** thay quyền hoặc disable key có thể khiến ứng dụng mất khả năng đọc secret/dữ liệu mã hóa.

Đánh giá **blast radius** trước khi sửa:

| Nhóm thay đổi | Cần backup/check gì? | Cách xác minh |
| --- | --- | --- |
| SG/VPC routing | Route/allowlist, bastion, health checks | Network reachability và 5xx/latency |
| ECS node/instance | Snapshot/AMI/backup, health SLB, ASG capacity | Instance status, traffic, data persistence |
| OSS policy/lifecycle | Bucket versioning/backup theo policy và quyền đọc | Object access, ứng dụng, compliance |
| RDS config | Snapshot, recovery point, replica/migration plan | DB health, query latency, ứng dụng |
| ACK Deployment | Manifest revision, image digest, readiness probe | Rollout, `Healthy`, business smoke test |
| RAM/KMS | Key/policy recovery path và danh tính dự phòng | Authorized flow & audit, không lộ dữ liệu |

Một thao tác **correct template** có thể hết drift nhưng vẫn để lại hệ thống trong trạng thái không tuân thủ. Ngược lại, một thao tác **apply** đưa về Git có thể phá production khi Git chưa cập nhật sau incident. Quy trình chính là xác định đúng nguồn chuẩn, đánh giá phụ thuộc và thử rollback.

## 15. Quyền truy cập và an toàn của hệ thống quản trị drift

- **RAM:** detection role chỉ có quyền `Describe/Get/List` tương ứng, scope theo resource/account khi hỗ trợ; quyền remediation tách riêng và có approval.
- **Kubernetes RBAC:** Argo/Flux service account chỉ có quyền cập nhật namespace/kind cần quản lý; developer không mặc định là cluster-admin.
- **Git:** branch protection, CODEOWNERS, PR checks, audit; “cập nhật desired” là thay đổi production tiềm ẩn dù chưa apply.
- **Terraform state:** OSS backend/private, encryption, versioning, locking, credential ngắn hạn; state và plan có thể chứa secrets.
- **ROS:** giới hạn quyền update/delete stack, tách người detect và người execute change set.
- **Cloud Config remediation:** OOS/FC có quyền tác động thật; quản lý service-linked role và scope correction.
- **ActionTrail/SLS:** giới hạn quyền xem events chứa IP/identity, kiểm tra retention và tamper resistance.
- **Secret/KMS:** không đưa AccessKey, DB password hoặc plaintext Secret vào HCL/YAML/plan report.
- **Cross-account:** dùng Resource Directory/account groups và delegated roles theo policy, tránh dùng một credential quản trị tập trung không giới hạn.

Một hệ thống detection bị mất quyền đọc hoặc backend state lỗi phải báo **DETECTION_FAILED** và đưa vào dashboard như rủi ro mất giám sát, không mặc định trả `No drift`.

## 16. Các KPI và SLO quan trọng

### 16.1. Đo coverage đúng mẫu số

Giả sử có **200 tài nguyên production quan trọng**, trong đó:

- 150 tài nguyên nằm trong Terraform/ROS/GitOps và có detector chạy thành công.
- 20 tài nguyên được Cloud Config rule kiểm tra nhưng không nằm trong IaC.
- 15 tài nguyên có owner nhưng detector lỗi/không hỗ trợ.
- 15 tài nguyên chưa có owner rõ ràng.

```text
Detected coverage theo mục tiêu nội bộ:
  = (150 + 20) / 200 = 85%

Detection gap:
  = (15 + 15) / 200 = 15%

Không được kết luận "100% drift-free" từ
150 tài nguyên mà công cụ IaC đã nhìn thấy.
```

**Ví dụ định nghĩa khác nhau:** “IaC managed coverage” là `150/200 = 75%`, còn “baseline monitored coverage” có thể gồm thêm Cloud Config. Cần công bố rõ định nghĩa và không cộng trùng asset được hai detector kiểm tra.

### 16.2. KPI vận hành

| KPI | Công thức/ý nghĩa | Dùng để |
| --- | --- | --- |
| **Asset detection coverage** | Tài nguyên được kiểm tra thành công / tài nguyên thuộc scope | Thấy blind spot |
| **Critical drift open count** | Số drift Critical chưa có kết luận | Ưu tiên security incidents |
| **Mean time to detect (MTTD)** | Phát hiện lần đầu – thời điểm thay đổi ước tính | Đo latency monitoring |
| **Mean time to acknowledge (MTTA)** | Owner xác nhận – thời điểm alert | Đo phản ứng vận hành |
| **Mean/median time to remediate (MTTR)** | Verify resolved – detection | Đo tốc độ sửa |
| **SLA compliance** | Finding giải quyết trong hạn / tổng finding đến hạn | Kiểm soát quy trình |
| **Recurring drift rate** | Số finding cùng root cause tái xuất hiện | Tìm controller conflict/process gap |
| **Unauthorized changes** | Số thay đổi ngoài IaC không có ticket | Đo hygiene/break-glass |
| **Detection failure ratio** | Lần kiểm tra lỗi / tổng job chạy | Đo độ tin cậy detector |
| **Exception expiry violation** | Exception đã hết hạn nhưng chưa reconcile | Tránh ngoại lệ vĩnh viễn |
| **Remediation incident rate** | Incident do remediation gây ra / số lần sửa | Cân bằng compliance và availability |

Đề xuất SLO học tập: **Critical internet exposure** được xác nhận và điều phối sớm theo playbook, finding mức Medium được review trong một chu kỳ làm việc, exception tự hết hạn và có người chịu trách nhiệm. **Không áp ngưỡng chung cho mọi đội**; mức phản ứng phải phù hợp risk appetite và khả năng 24/7 của tổ chức.

### 16.3. Chi phí drift management

Chi phí không chỉ ở công cụ:

- API read/quota và job runner CPU khi chạy nhiều Terraform/ROS/Config scans.
- Cloud Config rule evaluations/remediation, ActionTrail/SLS archive, CloudMonitor/ARMS metrics theo tính năng.
- GitOps controller reconciliation và Kubernetes API requests.
- Backup/snapshot/DR trước remediation, staging/canary environment.
- Thời gian kỹ sư xử lý false positives và incident do auto-fix sai.

Tối ưu bằng cách **phân mức kiểm tra**, deduplicate findings, tránh đánh giá lại liên tục các field đã được controller quản lý, lưu summary thay vì full state và theo dõi chi phí per account. Không giảm tần suất kiểm tra các tài nguyên bảo mật Critical chỉ để tiết kiệm quota mà không có kiểm soát thay thế.

## 17. Thiết kế lịch vận hành định kỳ

Ví dụ bảng lịch (các mức chỉ mang tính tham khảo):

| Hoạt động | Tần suất gợi ý | Người chịu trách nhiệm | Đầu ra |
| --- | --- | --- | --- |
| Cloud Config compliance checks | Theo rule/triggers được hỗ trợ | Security | Vi phạm và historical timeline |
| Terraform read-only drift plan | Hằng ngày hoặc thường xuyên hơn cho critical stacks | Platform/IaC owner | Plan summary, detection status |
| ROS stack drift detection | Theo thay đổi/hằng ngày hoặc tuần tùy risk | ROS stack owner | Drift status và details |
| Argo CD sync/health check | Controller liên tục, alert theo SLO | Application SRE | OutOfSync/Degraded |
| Review Critical findings | Ngay khi phát hiện theo on-call | Security + service owner | Ticket/incident action |
| Review exceptions/break-glass | Mỗi ngày cho các ngoại lệ đang mở | Change manager | Expiry và plan reconcile |
| Review unmanaged assets | Hằng tuần | Cloud governance | Owner mapping và gap backlog |
| Drill drift & rollback staging | Hằng tháng/quý | Platform + SRE | Evidence, cải thiện runbook |

**Điều phối thời gian:** tránh chạy drift scan đồng thời với maintenance đang apply, trừ khi cần phát hiện sự cố Critical. Dùng state lock, check operation status và API backoff để giảm false positives/throttling.

## 18. Thực hành: phát hiện và xử lý drift end-to-end

**Mục tiêu lab:** tạo môi trường staging có VPC, Security Group, một ECS hoặc OSS bucket, có thể có ACK workload. Các thay đổi chỉ thực hiện trong sandbox/tài nguyên được phép. Nếu không có quyền tài khoản, dùng JSON fixture/snapshot giả lập và ghi rõ đây là **mô phỏng**, không khẳng định đã thử thật với Alibaba Cloud.

### Phần A — dựng inventory và ownership

1. Chọn tối thiểu **5 tài nguyên**, ghi account/region/physical ID/owner/desired revision.
2. Xác định đâu là Terraform/ROS, đâu là GitOps, đâu là controller như HPA và đâu là unmanaged.
3. Xây bảng field owner, ví dụ SG ingress do network-team, Deployment image do GitOps và replicas do HPA.
4. Xác định 3 compliance rules cần có (OSS private, cổng quản trị không public, backup RDS) và ghi công cụ đo.

### Phần B — Terraform drift

1. Dùng workspace đã quản lý **một resource staging**, remote state bảo vệ và credentials chỉ đọc.
2. Chạy `terraform plan -refresh-only` và `terraform plan`, ghi timestamp và Git SHA.
3. Sửa **một tag không nhạy cảm** của tài nguyên lab bằng console (không thử mở cổng nguy hiểm).
4. Chạy lại hai lệnh, ghi diff và ý nghĩa theo state/desired.
5. Đưa actual về desired bằng change đã review, hoặc sửa HCL thành trạng thái mới khi được duyệt.
6. Xác minh plan trống và ứng dụng không bị ảnh hưởng.

### Phần C — ROS và Cloud Config

1. Chọn một ROS stack staging có resource type được hỗ trợ.
2. Chạy **DetectStackDrift**, đợi task hoàn thành, lưu expected/actual property.
3. Xem cùng resource trong **Cloud Config Historical Configuration Changes** và compliance rule; so sánh hai nguồn.
4. Nếu có thay đổi console hợp lệ, chọn **Correct template** hay **Update stack** sau review; giải thích vì sao.
5. Ghi một trường hợp Cloud Config giám sát nhưng ROS không hỗ trợ để thấy coverage gap.

### Phần D — GitOps ACK

1. Trên ACK staging có Argo CD/ACK One GitOps, chọn Deployment có image do Git quản lý.
2. Kiểm tra `argocd app get/diff` và Kubernetes health.
3. Mô phỏng thay đổi một annotation không nhạy cảm qua API được phép; quan sát `OutOfSync` và self-heal policy.
4. Với HPA, thử thay replica load hợp lệ; so sánh hành vi khi controller owner đã được khai báo đúng với khi tranh ownership.
5. Giải quyết bằng PR/sync hoặc ownership config, không ignore mọi field.

### Phần E — quy trình change management

1. Tạo một **finding ticket** như mục 10.3, gắn actor, change ID, source evidence, severity, owner, deadline.
2. Chọn một hướng xử lý: actual → desired, desired → actual hoặc ownership handoff; lập backup/rollback/checklist verification.
3. Giả lập break-glass có hạn 30 phút, xác minh exception không còn hiệu lực sau hạn và không bị bỏ quên.
4. Ghi KPI: detector coverage, thời gian detect/triage/reconcile và số lần detector lỗi.
5. Viết báo cáo sự cố ngắn nêu **root cause** và biện pháp ngăn tái diễn (RAM least privilege, PR gate, policy-as-code, quy trình release).

**Tiêu chí đạt:** người học biết chứng minh **drift là gì và không là gì**, phát hiện bằng công cụ phù hợp, truy nguồn actor từ ActionTrail/Git/ROS events, không trộn trạng thái policy với IaC plan, có change approval/rollback, xác minh tài nguyên và ứng dụng sau sửa, đồng thời chỉ ra rõ **phạm vi chưa được detector bao phủ**.

## 19. Checklist triển khai vào vận hành

- [ ] Inventory đầy đủ theo account/region/resource type và có owner.
- [ ] Mỗi resource/field có một writer chính thức; tránh Terraform/ROS/GitOps/ASG/HPA tranh quyền.
- [ ] Mọi desired config có Git revision/ROS stack version có thể truy xuất.
- [ ] Detection jobs tách quyền với remediation, không dùng static root AccessKey.
- [ ] Terraform state/plan bảo vệ bằng OSS backend, encryption/locking/permission phù hợp.
- [ ] ROS drift check chỉ báo `IN_SYNC` cho các loại resource/field được hỗ trợ.
- [ ] Argo CD phân biệt `Synced` với `Healthy` và hiểu rủi ro `selfHeal`/`prune`.
- [ ] Cloud Config monitoring scope/compliance rules được kiểm tra, biết chu kỳ và điểm mù.
- [ ] ActionTrail và logs có thời hạn lưu và quyền truy cập phù hợp để truy vết.
- [ ] Drift Critical được ưu tiên; exception có owner, ticket và expiry.
- [ ] Không auto-apply plan có replace/destroy hoặc đổi network/data/identity quan trọng.
- [ ] Mỗi remediation có review, backup/rollback, smoke test và drift rescan.
- [ ] Có cảnh báo khi detector lỗi hoặc tài nguyên chưa có owner.
- [ ] Đo coverage, MTTD, MTTR, recurrence và chi phí xử lý drift.
- [ ] Tập diễn tập break-glass và khôi phục trên staging định kỳ.

## 20. Câu hỏi ôn tập

1. Tại sao một kết quả `terraform plan: No changes` không đảm bảo OSS bucket đang tuân thủ policy?
2. `terraform plan -refresh-only` khác `terraform apply -refresh-only` ở chỗ nào?
3. ROS stack `IN_SYNC` có chứng minh mọi thuộc tính ECS/VPC đều an toàn không?
4. Vì sao Cloud Config có thể không thấy một thay đổi bị sửa rồi hoàn tác trong vài phút?
5. Khi Argo CD OutOfSync vì HPA đổi replicas, nên chỉnh desired ownership hay lập tức sync lại?
6. Điều gì xảy ra nếu auto-remediation từ Config và Terraform cùng quản lý một SG rule?
7. Tại sao cần ActionTrail cùng với Cloud Config timeline để điều tra sự cố?
8. Nếu một thay đổi production qua console là break-glass hợp lệ, nên revert resource hay cập nhật Git?
9. Vì sao PR chỉnh ROS template thành actual có thể nguy hiểm ngay cả khi drift status sau đó xanh?
10. Tại sao việc xóa resource khỏi Terraform state không được xem là khắc phục configuration drift?
11. Làm thế nào phân biệt detection failure với "không có drift" trong báo cáo quản trị?
12. KPI nào phản ánh **blind spot** của hệ thống drift monitoring tốt hơn số lượng finding đã đóng?

## Tài liệu tham khảo chính thức

- [HashiCorp Terraform — `terraform plan`](https://developer.hashicorp.com/terraform/cli/commands/plan): refresh-only, detailed exitcode và phân biệt các chế độ lập kế hoạch.
- [HashiCorp Terraform — `terraform refresh`](https://developer.hashicorp.com/terraform/cli/commands/refresh): vì sao lệnh cũ bị deprecated và rủi ro cập nhật state tự động.
- [Alibaba Cloud ROS — Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack): trạng thái stack, điều kiện và thao tác drift.
- [Alibaba Cloud ROS — Detect drift on a resource](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-resource): điều kiện, logical resource và giới hạn.
- [Alibaba Cloud ROS — Detect drift on a stack group](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack-group): đánh giá trên nhóm stack.
- [Alibaba Cloud ROS — `UpdateStackTemplateByResources`](https://www.alibabacloud.com/help/en/ros/developer-reference/api-ros-2019-09-10-updatestacktemplatebyresources): sửa template theo resource actual sau drift detection.
- [Alibaba Cloud Config — Overview](https://www.alibabacloud.com/help/en/cloud-config/latest/what-is-cloud-config): giám sát cloud resource, change history và compliance.
- [Alibaba Cloud Config — Monitoring scope](https://www.alibabacloud.com/help/en/cloud-config/latest/monitoring-scope-overview): tài nguyên được/không được giám sát.
- [Alibaba Cloud Config — Configuration change history](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-configuration-timeline-of-a-resource): các node thay đổi, chu kỳ quan sát và liên hệ ActionTrail.
- [Alibaba Cloud Config — Compliance timeline](https://www.alibabacloud.com/help/en/cloud-config/latest/global-resources-view-the-compliance-timeline-of-a-resource): rule evaluations và trạng thái compliance.
- [Alibaba Cloud Config — Remediation overview](https://www.alibabacloud.com/help/en/cloud-config/latest/remediation-settings-overview): OOS/Function Compute remediation và tác động nghiệp vụ.
- [Alibaba Cloud ActionTrail — Query events](https://www.alibabacloud.com/help/en/actiontrail/user-guide/query-events-in-the-alibaba-cloud-management-console): audit API change trong ECS/Cloud Config.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): `selfHeal`, `prune` và điều kiện auto sync.
- [Argo CD — Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/): ignore differences theo field và ownership.

*Tài liệu được biên soạn cho bài học của module `CLOUD_PROVIDERS_ALIBABA`, tham khảo tài liệu cập nhật đến **29/11/2026**. Các tên API, feature flags, billing, region/edition và resource types được hỗ trợ có thể thay đổi; cần đối chiếu console/tài liệu ứng với môi trường trước khi vận hành production. Bài này hoàn thành bước viết nội dung; vòng Content QA chuyên môn là bước riêng của quy trình học liệu.*

