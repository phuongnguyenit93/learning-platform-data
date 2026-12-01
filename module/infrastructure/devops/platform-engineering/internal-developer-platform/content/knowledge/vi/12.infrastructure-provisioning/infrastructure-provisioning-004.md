# Xem trước thay đổi, chi phí và thao tác phá hủy trước khi áp dụng

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là một sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Khả năng xem trước giúp developer và người vận hành quyết định có áp dụng một thay đổi hạ tầng hay không, dựa trên tác động, chi phí và rủi ro có thể quan sát được.

## 1. Tại sao self-service cần bước xem trước?

Nhóm phát triển **billing** muốn tăng dung lượng lưu trữ của **invoice-api** và đổi lớp tài nguyên compute từ **small** sang **medium** cho môi trường production. Trong developer portal, họ chỉ đổi hai tham số và bấm **Preview**.

Nhưng ở tầng hạ tầng, những thay đổi đơn giản này có thể dẫn đến các kết quả khác nhau:

- Tăng CPU/RAM có thể chỉ cần rolling update, nhưng cũng có thể làm workload không lập lịch được vì thiếu capacity.
- Đổi storage class có thể hỗ trợ mở rộng tại chỗ, hoặc phải tạo volume mới và chuyển dữ liệu.
- Đổi một thuộc tính tên, vùng hoặc định danh của tài nguyên có thể khiến IaC dự kiến **thay thế tài nguyên** (destroy rồi create, hoặc create rồi destroy).
- Chi phí cố định có thể tăng; chi phí vận hành thực tế còn phụ thuộc autoscaling, lưu lượng mạng, dung lượng dữ liệu và mức sử dụng.

Nếu IDP thực hiện ngay khi nhận request, developer có thể biết hậu quả **sau** khi dịch vụ gián đoạn hoặc dữ liệu bị ảnh hưởng. Một golden path trưởng thành cần cung cấp khả năng **xem trước kết quả dự kiến, hiểu giới hạn của dự báo và thực thi các cơ chế kiểm soát trước khi apply**.

Trong bài này, **preview** (xem trước) là một **bản đánh giá thay đổi có cấu trúc**, bao gồm:

1. **Change plan:** những tài nguyên nào dự kiến được tạo, sửa, thay thế hoặc xóa.
2. **Impact assessment:** tác động lên dịch vụ, dữ liệu, quyền truy cập, khả năng sẵn sàng và quan hệ phụ thuộc.
3. **Cost estimate:** mức chi phí dự kiến cùng giả định và phần chưa tính được.
4. **Policy decision:** thay đổi hợp lệ, cần phê duyệt hay bị từ chối.
5. **Approval/application contract:** ai có quyền chấp thuận, bản plan còn hiệu lực bao lâu và điều kiện bắt buộc trước khi áp dụng.

**Preview không phải lời bảo đảm tuyệt đối về trạng thái tương lai.** Giá, capacity, trạng thái cloud và tài nguyên phụ thuộc có thể thay đổi. Nền tảng phải cho thấy độ tin cậy và phần chưa biết, đồng thời bảo vệ luồng apply khỏi việc dùng lại đánh giá đã lỗi thời.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa validate, plan, estimate, approve, apply và verify.
- Phân loại các thao tác create, update, replace, delete, no-op và mức độ tác động tương ứng.
- Xây dữ liệu preview chung cho module IaC, Kubernetes và managed service API.
- Tạo cách ước tính chi phí có giả định, mức độ bất định và chênh lệch trước/sau.
- Thiết kế policy bảo vệ thay đổi phá hủy dữ liệu hoặc tăng quyền truy cập.
- Chống tình trạng preview một kế hoạch nhưng apply một kế hoạch khác.
- Đo trải nghiệm developer và độ tin cậy của khả năng xem trước.

## 2. Preview nằm ở đâu trong hành trình IDP?

Một developer có thể tự phục vụ hạ tầng qua **service catalog**, **template**, **portal**, **CLI**, **self-service API** hoặc **GitOps**. Dù điểm truy cập nào được sử dụng, các quyết định quan trọng phải được đưa về một control plane chung.

~~~mermaid
flowchart TD
    A["Developer: portal / CLI / Git"] --> B["Request + danh tính + contract version"]
    B --> C["Validate schema, quyền, policy, quota"]
    C -->|Không hợp lệ| X["Rejected: field, lý do, cách sửa"]
    C -->|Hợp lệ| D["Resolve capability -> provisioner"]
    D --> E["Đọc trạng thái và tạo dự thảo plan"]
    E --> F["Phân tích diff + blast radius + chi phí"]
    F --> G["Policy gate: allow / approval / deny"]
    G -->|Deny| Y["Blocked: giải thích điều kiện"]
    G -->|Approval| H["Gửi quyết định cho người có thẩm quyền"]
    G -->|Allow| I["Đóng băng snapshot và cho phép apply"]
    H -->|Được duyệt| I
    H -->|Từ chối| Y
    I --> J["Revalidate, lock, apply đúng plan"]
    J --> K["Observe + verify trạng thái thực"]
    K --> L["Publish status, outputs, actual cost"]
~~~

Các bước cần hiểu riêng:

| Bước | Kết quả | Chưa được kết luận |
|---|---|---|
| **Validate** | Request đúng cấu trúc, thuộc quyền người gửi và hợp chính sách đầu vào | Backend chắc chắn cấp phát được |
| **Resolve** | Đã chọn capability implementation, phiên bản và vùng phù hợp | Plan thực tế sẽ không có hành động nguy hiểm |
| **Plan** | Dự kiến backend sẽ thay đổi những tài nguyên và thuộc tính nào | Mọi hành động dự báo sẽ diễn ra nguyên vẹn |
| **Estimate** | Chi phí và tác động dự kiến với giả định minh bạch | Đây là hóa đơn cuối cùng hoặc cam kết không gián đoạn |
| **Approve** | Người có thẩm quyền đồng ý với **bản plan cụ thể** | Backend không thể phát sinh lỗi khi apply |
| **Apply** | Workflow thực hiện hành động theo điều kiện đã duyệt | Trạng thái cuối đã đạt Ready |
| **Verify** | Đã quan sát được điều kiện chất lượng, an toàn và đầu ra cần thiết | Logic nghiệp vụ ứng dụng đã được kiểm thử đầy đủ, trừ khi có bước kiểm thử tương ứng |

Tách các bước này giúp IDP có thể **reject sớm**, **review rủi ro có căn cứ** và **giải thích trạng thái** thay vì chỉ trả thông báo “Creating…” rồi “Done”.

### Phân biệt preview của ứng dụng với preview hạ tầng

Một thay đổi template có thể tác động đồng thời đến **mã ứng dụng**, **pipeline** và **hạ tầng**. Ví dụ, đổi runtime profile có thể sinh pull request thay manifest triển khai và tạo plan IaC đổi node pool.

Preview hạ tầng tập trung vào **trạng thái tài nguyên và hợp đồng vận hành**. Nếu bước deploy ứng dụng là một phần của workflow, preview có thể đưa thêm tác động phát hành, nhưng phải chỉ rõ phần nào đã được plan chính xác, phần nào vẫn là ước lượng. Không gộp kết quả lint source code với bằng chứng an toàn của storage operation.

## 3. Định nghĩa change plan và loại hành động

Một change plan tốt phải thống nhất về **ngữ nghĩa** giữa backend, dù dữ liệu gốc đến từ Terraform/OpenTofu, cloud API, Kubernetes diff hay một service provisioner nội bộ.

### Các loại hành động cơ bản

| Hành động | Ý nghĩa | Ví dụ | Điều cần đánh giá |
|---|---|---|---|
| **Create** | Tạo tài nguyên chưa có | Tạo bucket mới | Quota, chi phí mới, quyền được tạo |
| **Update in-place** | Sửa thuộc tính trên tài nguyên hiện tại | Tăng maxReplicas | Restart, drift, thay policy, capacity |
| **Replace** | Tài nguyên cũ bị thay bằng tài nguyên mới | Đổi thuộc tính bất biến của volume | Downtime, migration, backup, dữ liệu, tên/địa chỉ |
| **Delete** | Thu hồi hoặc xóa tài nguyên | Xóa môi trường dev hết hạn | Data retention, dependency, khả năng khôi phục |
| **No-op** | Không phát hiện thay đổi cần apply theo cơ chế plan | Request giống trạng thái hiện có | Plan có đủ refresh, drift check và scope không? |
| **Read/External** | Tra cứu tài nguyên hoặc phụ thuộc bên ngoài | Tra cứu VPC, KMS key | Quyền truy cập, trạng thái nguồn, tính ổn định |

**Replace** phải được xem như một loại tác động riêng, kể cả khi backend biểu diễn nó bằng cặp delete/create. Với Terraform/OpenTofu, biểu diễn kế hoạch dạng máy có thể cho thấy thứ tự hành động **["delete", "create"]** hoặc **["create", "delete"]**, tùy cơ chế thực thi; không được chỉ đếm một hành động “update” để che giấu việc tài nguyên cũ sẽ bị xóa.

Mọi **delete** không nhất thiết gây mất dữ liệu: xóa pod có thể được controller thay thế an toàn, còn xóa bucket chứa chứng từ có thể không phục hồi được. Ngược lại, một **update in-place** như sửa firewall sang phạm vi mở rộng cũng có thể có rủi ro bảo mật lớn hơn một lần xóa tài nguyên tạm. Do đó, **loại hành động và mức rủi ro phải được đánh giá riêng**.

### Trạng thái thực và phạm vi tính toán plan

Để tạo diff có ý nghĩa, IDP cần biết:

- **Desired state:** tài nguyên và thuộc tính developer muốn có, kèm baseline do platform kiểm soát.
- **Recorded state:** trạng thái gần nhất mà provisioner đang quản lý.
- **Observed actual state:** trạng thái thực được đọc từ cloud/cluster/service khi lập plan.
- **External dependencies:** tài nguyên bên ngoài phạm vi quản lý có thể ảnh hưởng kết quả.

Ví dụ, IaC state cho rằng bucket có chế độ private nhưng người vận hành đã vô tình mở public bằng console. Nếu preview bỏ qua làm mới trạng thái hoặc không chạy compliance check, một diff “No changes” không chứng minh bucket đang an toàn. Cần công bố **scope, thời điểm quan sát và giới hạn cập nhật trạng thái**.

## 4. Hợp đồng preview dùng chung cho self-service

Một IDP không nên buộc developer học ba kiểu output riêng để xem tác động của compute, mạng và lưu trữ. Có thể tạo **preview contract** độc lập với công cụ backend.

Ví dụ minh họa sau **không phải chuẩn của một IDP hay cloud provider cụ thể**:

~~~yaml
apiVersion: platform.example.org/v1
kind: InfrastructureChangePreview
metadata:
  previewId: prev-invoice-prod-042
  resourceRef: environment://billing/invoice-api-prod
  requestedBy: user://billing/developer
spec:
  requestRevision: "git:9cf21d7"
  contractVersion: "v1"
  baselineVersion: "production-v4"
status:
  phase: AwaitingApproval
  generatedAt: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-01T09:30:00Z"
  planDigest: "sha256:example-digest-not-a-real-hash"
  actions:
    - resourceRef: compute://billing/invoice-api-prod
      action: update
      fieldsChanged: [profile]
      impact: rolling-update-expected
    - resourceRef: storage://billing/invoice-api-prod/invoices
      action: replace
      fieldsChanged: [storageClass]
      impact: data-migration-required
  risk:
    level: critical
    reasons:
      - STORAGE_REPLACEMENT
      - POSSIBLE_DATA_LOSS
  cost:
    currency: USD
    period: month
    currentEstimate: 120
    projectedEstimate: 168
    deltaEstimate: 48
    confidence: partial
    exclusions: [egress, backup-overage]
  policy:
    decision: approval-required
    requirements:
      - verified-backup
      - migration-plan
      - approval-from-service-owner
      - approval-from-platform-operator
~~~

Các giá trị tiền, thời điểm, ID và loại policy ở đây chỉ là **ví dụ**. Trong thực tế, muốn truyền metadata an toàn cần xác thực người gọi, phân quyền khi truy xuất preview và lưu snapshot/digest tại phía server; không tin một tệp YAML do client tự khai báo có trường **approval-required** hoặc **approvedBy**.

Hợp đồng nên có những nhóm trường tối thiểu:

| Nhóm | Thông tin nên công bố |
|---|---|
| **Định danh** | Preview ID, operation/request ID, resource, owner, environment |
| **Snapshot** | Revision yêu cầu, catalog/contract version, baseline/policy version, implementation version |
| **Nguồn dữ liệu** | Loại backend, thời điểm refresh, phạm vi plan, dữ liệu còn thiếu |
| **Actions** | Tài nguyên, loại hành động, trường thay đổi, thuộc tính nhạy cảm được che |
| **Risk** | Mức tác động, lý do, nhóm tài nguyên phụ thuộc, rủi ro dữ liệu/gián đoạn |
| **Cost** | Đơn vị tiền, kỳ ước tính, current/projected/delta, giả định, coverage và phần chưa biết |
| **Policy** | Allow, deny hoặc cần approval; điều kiện được áp dụng |
| **Integrity** | Plan ID/digest, hạn hiệu lực, điều kiện để kiểm tra lại trước apply |
| **Outputs** | Dự báo endpoint hoặc resource reference nếu có thể; chỉ xuất kết quả thực khi đã verify |

### Hiển thị theo nhu cầu developer

Portal nên có **bản tóm tắt dễ đọc** và **chi tiết có thể mở rộng**. Ví dụ:

> **2 tài nguyên bị ảnh hưởng:** 1 update compute, 1 replace storage.  
> **Rủi ro:** Có thể gián đoạn dịch vụ và cần chuyển dữ liệu.  
> **Chi phí ước tính:** tăng 48 USD/tháng trong phần đã dự báo; chưa tính egress và backup vượt hạn mức.  
> **Trạng thái:** Chưa được phép áp dụng; cần backup, migration plan và hai phê duyệt theo policy ví dụ.

Developer có thể xem thêm diff cụ thể và giải thích lý do thay thế. Với dữ liệu nhạy cảm, UI chỉ nên hiển thị **tên trường, loại thay đổi, vùng ảnh hưởng và đường dẫn hỗ trợ** thay vì lộ token hoặc toàn bộ nội dung state.

## 5. Xây preview từ Terraform/OpenTofu plan

Terraform và OpenTofu đều hỗ trợ ý tưởng **plan trước, apply sau**, nhưng chi tiết phiên bản, plugin, provider và cơ chế tích hợp cần được kiểm tra theo triển khai thực tế. Không nên coi output terminal dễ đọc là giao diện máy ổn định; IDP cần adapter có trách nhiệm dịch plan sang contract chung.

### Quy trình minh họa

~~~bash
# Chạy bên trong runner được platform kiểm soát, với state backend và quyền đã cấu hình
terraform init -input=false
terraform plan -input=false -out=tfplan
terraform show -json tfplan > plan.json

# Chỉ sau khi đã validate policy, approval và tính toàn vẹn của kế hoạch:
terraform apply -input=false tfplan
~~~

Lệnh trên là **quy trình minh họa**, chưa đủ cấu hình provider, backend, biến, workspace và quyền thực thi để chạy độc lập. Trong hệ thống thực, IDP không được tự động chạy lệnh cuối chỉ vì plan vừa được tạo; phải hoàn tất chính sách phê duyệt và các kiểm tra ngay trước apply.

**Cảnh báo về dữ liệu bí mật:** tệp saved plan, JSON plan và Terraform state có thể chứa giá trị nhạy cảm, kể cả khi giao diện đánh dấu một số output là sensitive. Lưu ở kho có kiểm soát, mã hóa, TTL, quyền tối thiểu; không đăng toàn bộ **plan.json** lên pull request, gửi qua chat hoặc trả trực tiếp cho mọi developer.

### Đọc ý nghĩa của thay đổi

Một phần dữ liệu plan minh họa đã lược giản:

~~~json
{
  "resource_changes": [
    {
      "address": "module.invoice_bucket.some_resource",
      "type": "some_resource",
      "name": "invoice_files",
      "change": {
        "actions": ["delete", "create"],
        "before": {
          "storage_class": "standard"
        },
        "after": {
          "storage_class": "archive"
        },
        "after_unknown": {}
      }
    }
  ]
}
~~~

Dữ liệu trên chỉ nhằm minh họa **cách đọc actions và before/after**. Tên resource **some_resource** không tương ứng với một resource provider có thật. JSON thực có thể có nhiều thuộc tính hơn, các giá trị chưa xác định, trường nhạy cảm và cấu trúc thay đổi tùy công cụ/provider.

Adapter nên chuẩn hóa:

1. **Resource address và ownership:** ánh xạ địa chỉ module/provider tới resource reference trong service catalog.
2. **Action kind:** create, update, replace, delete, no-op và các trường hợp đọc data source.
3. **Changed fields:** trích tên thuộc tính có thay đổi; che hoặc băm đúng cách thông tin không được công bố.
4. **Reason/risk:** tại sao replace, phụ thuộc nào bị ảnh hưởng, khả năng bảo vệ dữ liệu ra sao.
5. **Unknown values:** thuộc tính chưa xác định ở giai đoạn plan phải được báo là chưa biết, không tự điền giá trị giả.
6. **Plan identity:** liên kết với artifact được lưu giữ an toàn, config revision, state/version và policy version.

### Một số khác biệt dễ bỏ qua

- **“Plan: 1 to add, 0 to change, 1 to destroy”** có thể biểu diễn một tài nguyên bị thay thế, không nhất thiết là hai tài nguyên độc lập.
- **Không có thay đổi** có thể chỉ đúng cho phạm vi plan và trạng thái mà công cụ đã nhìn thấy; chưa chứng minh toàn bộ hệ thống không có drift.
- **Known after apply** là giá trị chưa được xác định; không nên dùng nó làm số đo chi phí chính xác.
- **Create-before-destroy** có thể giảm thời gian gián đoạn ở một số loại tài nguyên, nhưng không bảo đảm phù hợp nếu tên tài nguyên phải duy nhất, backend không có capacity hoặc dữ liệu cần migration.
- **Targeted plan/apply** và bỏ làm mới trạng thái là công cụ đặc biệt, có thể tạo bản xem trước chưa bao quát phụ thuộc. Nếu sử dụng, UI phải hiển thị rõ scope và lý do.

Nên kiểm tra policy trên **plan đã chuẩn hóa** và trên **lớp trạng thái thực** có liên quan. Chỉ kiểm tra YAML request không đủ để phát hiện thao tác replace phát sinh từ quy tắc provider.

## 6. Xem trước với Kubernetes và managed service API

Không phải backend nào cũng trả được một plan như IaC. Đừng xây UI giả vờ mọi thay đổi đều có cùng độ chắc chắn.

### Kubernetes

Đối với Kubernetes, một phương pháp phổ biến là so sánh desired manifest với trạng thái đã quan sát, kết hợp dry-run/admission hoặc công cụ diff thích hợp. Có thể đánh giá thay đổi Deployment, Service, Ingress, NetworkPolicy hoặc các custom resource.

Cần nhớ:

- Thay một field Deployment có thể dẫn tới rollout pod và ảnh hưởng sẵn sàng, dù đối tượng Deployment không bị xóa.
- Một CRD có thể tạo resource bên ngoài cụm qua operator; diff YAML của CRD **không đủ** để suy ra toàn bộ tác động cloud.
- Validating/mutating admission có thể tác động tới effective config; cần thể hiện giá trị sau defaulting/mutation theo khả năng.
- Server-side dry-run và client-side validation có phạm vi khác nhau. Không coi kết quả dry-run là lời bảo đảm mọi controller phụ thuộc đã thực thi thành công.
- Nếu controller có status/conditions riêng, adapter cần biết khi nào một thay đổi thực sự Ready.

### Managed service API

Một API cấp database, queue hoặc bucket có thể có **dry-run/validate/estimate**, nhưng nhiều API chỉ có thao tác create/update và không cung cấp một diff đáng tin cậy.

Khi đó, preview phải dùng **mô hình thay đổi từ hợp đồng dịch vụ**, ví dụ:

- Nếu tăng dung lượng database là thao tác update được API hỗ trợ, mô tả tác động đã biết.
- Nếu đổi region đòi tạo instance mới, trình bày là migration/replace theo thiết kế của service.
- Nếu provider không trả được ước lượng downtime, đánh dấu **unknown** và dùng policy yêu cầu review khi cần.
- Nếu service cấp tài nguyên qua workflow bất đồng bộ, plan phải dẫn đến operation mà IDP có thể quan sát được sau apply.

Một cách thiết kế adapter:

~~~text
interface ChangePreviewProvider {
    validate(desired, identity, policy) -> ValidationResult
    preview(desired, observed, context) -> ChangePreview
    assessCost(changePreview, priceContext) -> CostEstimate
    apply(approvedPreviewRef, idempotencyKey) -> OperationRef
    observe(operationRef) -> ObservedState
}
~~~

Đây là pseudocode cho **hợp đồng nội bộ**, không phải API chuẩn của một sản phẩm. Nếu adapter chỉ cung cấp dự báo một phần, trường **coverage/confidence** phải thể hiện điều đó. Không được trả “safe” chỉ vì không đủ dữ liệu để phát hiện rủi ro.

## 7. Hiểu tác động phá hủy: delete, replace và thay đổi gián tiếp

Điểm cốt lõi của preview không phải đơn thuần phát hiện từ **delete**, mà là trả lời: **điều gì người dùng có thể mất, gián đoạn hoặc bị thay đổi ngoài ý muốn?**

### Ma trận tác động

| Tài nguyên/thao tác | Nguy cơ chính | Kiểm tra quan trọng |
|---|---|---|
| Xóa environment dev tạm | Mất compute, endpoint, quyền kết nối | TTL, owner, phụ thuộc, dữ liệu còn giữ |
| Xóa bucket chứa dữ liệu | Mất dữ liệu và lịch sử phiên bản | Retention, object lock, backup, quyền xóa |
| Replace persistent volume | Gián đoạn hoặc mất dữ liệu nếu không migration | Snapshot, phương án di chuyển, khả năng attach |
| Replace database instance | Downtime, mất thay đổi chưa đồng bộ | RPO/RTO, backup restore, cutover, kết nối ứng dụng |
| Update ingress từ internal sang public | Mở phạm vi tấn công | TLS, auth, WAF/gateway, phê duyệt bảo mật |
| Sửa IAM policy | Mở hoặc chặn quyền trên tài nguyên | So sánh quyền hiệu lực, blast radius, least privilege |
| Đổi route hoặc DNS | Mất kết nối hoặc đi sai đích | Cây phụ thuộc, TTL DNS, cách quay lại |
| Thu hẹp quota/scale | Không đủ năng lực xử lý tải | SLO, autoscaling, tình trạng đang chạy |
| Đổi region | Độ trễ, compliance, di chuyển dữ liệu | Data residency, replication, chi phí egress |
| Xóa tài nguyên dùng chung | Ảnh hưởng nhiều service/team | Ownership, consumer inventory, phụ thuộc ngược |

### Xây blast radius từ dependency graph

Một resource có thể được chia sẻ bởi nhiều dịch vụ. Ví dụ, **shared-egress-gateway** phục vụ ba service; xóa gateway sẽ ảnh hưởng hơn một environment.

~~~mermaid
flowchart LR
    Gateway["Shared egress gateway"] --> A["billing-api"]
    Gateway --> B["report-worker"]
    Gateway --> C["partner-sync"]
    A --> D["Đối tác thanh toán"]
    B --> E["Object storage"]
    C --> F["Đối tác đồng bộ"]
~~~

Preview cần truy vấn **service catalog và quan hệ phụ thuộc có thể tin cậy** để nêu ít nhất các consumer đã biết. Nếu inventory chưa đầy đủ, hiển thị **“có thể có consumer ngoài phạm vi được ghi nhận”** thay vì khẳng định thay đổi chỉ ảnh hưởng service hiện tại.

**Không đánh giá rủi ro chỉ theo số lượng tài nguyên.** Một thay đổi duy nhất với bảng route production dùng chung có thể nguy hiểm hơn việc tạo hàng chục bucket mới trong dev.

### Dữ liệu và chính sách xóa

Trước một thao tác replace hoặc delete đối với tài nguyên có dữ liệu, cần xác định rõ:

1. **Có dữ liệu phải giữ không?** Theo hợp đồng, quyền sở hữu và quy định.
2. **Có bản sao lưu hợp lệ không?** Biết bản sao lưu gần nhất, trạng thái và khả năng truy xuất.
3. **Khôi phục đã được kiểm chứng chưa?** Có thể cần diễn tập restore; “backup job thành công” không đồng nghĩa dữ liệu khôi phục được.
4. **Mục tiêu RPO/RTO có thể đáp ứng không?** Nếu đã cam kết mức cụ thể, plan migration phải được đối chiếu.
5. **Ai có quyền phê duyệt rủi ro còn lại?** Phân biệt service owner, data owner, platform operator và security approver.
6. **Thời điểm thao tác có phù hợp không?** Change window, sự kiện kinh doanh và độ sẵn sàng của đội vận hành.
7. **Đường khôi phục là gì?** Trước và sau khi thay nguồn dữ liệu, các bước có thể hoặc không thể đảo ngược.

Chỉ định cờ **destroyAllowed: true** trong manifest developer không đủ chứng minh các điều kiện trên.

## 8. Phân loại rủi ro và áp dụng policy gate

Một risk engine tốt sử dụng **quy tắc có thể giải thích** và có phiên bản. Ví dụ nội bộ minh họa:

| Mức độ | Ví dụ | Kiểm soát |
|---|---|---|
| **Low** | Tạo namespace dev theo profile chuẩn | Tự áp dụng sau kiểm tra policy |
| **Medium** | Tăng compute profile staging có chi phí đáng kể | Preview và xác nhận của chủ sở hữu; có thể đặt hạn mức |
| **High** | Mở public ingress production hoặc thay đổi IAM nhạy cảm | Review bởi bên có thẩm quyền theo policy |
| **Critical** | Xóa database production, replace storage chứa dữ liệu | Chặn tới khi có backup/migration plan và phê duyệt phù hợp |
| **Unknown** | Backend không thể xác định tác động lên dữ liệu dùng chung | Không xếp mặc định là Low; chuyển review hoặc chặn |

Mức và hành động là **quy tắc minh họa**, không phải luật chung. Một tổ chức có thể yêu cầu approval nhiều cấp với production nhưng cho phép tự động xử lý các thay đổi đã được chứng minh an toàn.

### Các yếu tố quyết định mức rủi ro

- **Environment:** production, staging, dev; không tự động coi mọi resource trong dev đều không quan trọng.
- **Resource criticality:** dữ liệu không thể tái tạo, quyền quản trị, mạng dùng chung, dịch vụ phục vụ khách hàng.
- **Action severity:** create/update/replace/delete, quyền được thêm hay thu hồi.
- **Blast radius:** số consumer, phụ thuộc, mức độ dùng chung.
- **Reversibility:** có thể rollback hay phải migration/restore; độ chắc chắn khi khôi phục.
- **Compliance:** data residency, retention, mã hóa, audit, approval bắt buộc.
- **Cost impact:** chênh lệch chi phí, vượt ngân sách, cam kết hợp đồng.
- **Evidence quality:** nguồn plan, thời điểm refresh, phạm vi quan sát, dữ liệu chưa biết.

Ví dụ policy bằng pseudocode:

~~~text
evaluate(preview, context):
    if preview.containsUnapprovedPublicExposure:
        return DENY("PUBLIC_EXPOSURE_POLICY")

    if preview.deletesDataBearingProductionResource:
        require("data-owner-approval")
        require("verified-restore-evidence")
        require("approved-migration-or-deletion-plan")

    if preview.unknownCriticalImpact:
        return REVIEW_REQUIRED("INSUFFICIENT_IMPACT_EVIDENCE")

    if preview.projectedCostAboveAuthorizedBudget:
        require("budget-owner-approval")

    if anyRequiredEvidenceMissing:
        return APPROVAL_REQUIRED(missingRequirements)

    return ALLOW
~~~

Quy tắc production phải được định nghĩa theo **resource type và data classification**, không chỉ theo chuỗi tên environment. Bằng chứng approval phải được lưu bằng hệ thống tin cậy, liên kết với **plan ID/digest** cụ thể và hết hiệu lực khi plan thay đổi.

### Phân quyền và tách trách nhiệm

Một developer có thể có quyền tạo preview mà chưa được phép apply. Một team admin có thể phê duyệt ngân sách nhưng không có quyền bỏ qua policy bảo mật. Với thay đổi phá hủy, tổ chức có thể yêu cầu **người phê duyệt độc lập** với người yêu cầu để kiểm soát rủi ro.

Không lấy trường **approvedBy** từ request người dùng làm bằng chứng phê duyệt. Quyết định phải đến từ workflow xác thực, được kiểm tra cả **đúng người, đúng quyền, đúng resource, đúng plan, đúng thời hạn**.

## 9. Ước tính chi phí: dự báo chênh lệch, không chỉ con số tổng

Đối với developer, thông tin hữu ích thường là **“thay đổi này sẽ tăng bao nhiêu mỗi tháng và vì sao?”**, thay vì một bảng giá hạ tầng dài.

Một cost preview tối thiểu nên có:

- **Current estimate:** chi phí dự báo nếu giữ cấu hình hiện tại theo kỳ so sánh.
- **Projected estimate:** chi phí dự báo của cấu hình mới với cùng giả định.
- **Delta:** projected trừ current; dương là tăng, âm là giảm.
- **Cost dimensions:** compute, storage, requests, data transfer, backup, managed-service fee, license nếu có.
- **Time horizon:** theo giờ, ngày hoặc tháng; xác định rõ mô hình số giờ/tháng.
- **Price context:** vùng, loại giá, chiết khấu được tính hay chưa, đồng tiền, thời điểm bảng giá.
- **Coverage và unknowns:** hạng mục chưa ước tính hoặc dữ liệu sử dụng chưa có.
- **One-time cost:** migration, chuyển dữ liệu, snapshot, tài nguyên chạy song song trong cutover.

### Công thức cơ bản

Với tài nguyên có chi phí tuyến tính theo giờ, có thể dùng:

~~~text
monthlyComputeEstimate
  = hourlyPricePerReplica * averageActiveReplicas * assumedHoursPerMonth

monthlyStorageEstimate
  = unitStoragePricePerGiBMonth * averageStoredGiB

deltaEstimate
  = projectedTotalEstimate - currentTotalEstimate
~~~

Đây là mô hình học tập; không phải tất cả cloud billing đều tuyến tính hoặc dựa trên replica. Một số dịch vụ tính theo request, CPU thực tiêu thụ, số phiên bản dữ liệu, IOPS, provisioned throughput, vùng địa lý hoặc mức cam kết.

### Ví dụ tính chi phí có số cụ thể

Giả sử một **bảng giá giả định** cho ví dụ, không tương ứng với bất kỳ nhà cung cấp thực tế nào:

- CPU: **0,04 USD/vCPU/giờ**.
- Memory: **0,005 USD/GiB/giờ**.
- Mỗi replica profile **small** yêu cầu **0,5 vCPU và 1 GiB**.
- Mỗi replica profile **medium** yêu cầu **1 vCPU và 2 GiB**.
- Dịch vụ chạy liên tục; lấy **730 giờ/tháng** để đơn giản hóa.
- Storage object: **0,02 USD/GiB/tháng**; giả sử trung bình 100 GiB trong tháng.

Với **hai replica small**:

~~~text
Giá một replica/giờ
  = 0,5 * 0,04 + 1 * 0,005
  = 0,025 USD

Compute/tháng
  = 2 * 0,025 * 730
  = 36,50 USD

Storage/tháng
  = 100 * 0,02
  = 2,00 USD

Tổng phần đã ước tính
  = 38,50 USD/tháng
~~~

Nếu đổi sang **hai replica medium** và giữ storage như cũ:

~~~text
Giá một replica/giờ
  = 1 * 0,04 + 2 * 0,005
  = 0,050 USD

Compute/tháng
  = 2 * 0,050 * 730
  = 73,00 USD

Storage/tháng
  = 2,00 USD

Tổng phần đã ước tính
  = 75,00 USD/tháng

Delta
  = 75,00 - 38,50
  = +36,50 USD/tháng
~~~

Ví dụ này **chưa tính** chi phí mạng, request lưu trữ, backup, logging, monitoring, snapshot, overhead của cụm, chiết khấu, thuế và thay đổi theo mức tải. Nếu autoscaler tăng từ hai lên bốn replica, chi phí compute tương ứng sẽ thay đổi đáng kể. IDP nên cung cấp **kịch bản** hoặc khoảng khi mức sử dụng biến động.

### Hiển thị khoảng dự báo khi autoscaling

Nếu dự kiến có từ **2 đến 4 replica medium** với giả định mức sử dụng các replica ổn định suốt kỳ:

| Kịch bản minh họa | Replica trung bình | Compute/tháng | Cộng storage 2 USD |
|---|---:|---:|---:|
| Tải thấp | 2 | 73,00 USD | 75,00 USD |
| Tải trung bình | 3 | 109,50 USD | 111,50 USD |
| Tải cao | 4 | 146,00 USD | 148,00 USD |

Đây là **biên kịch bản**, không phải khoảng tin cậy thống kê. Để dự báo có cơ sở hơn, platform team có thể sử dụng telemetry lịch sử, tần suất scale, peak hours và seasonality; đồng thời nêu rõ mô hình và dữ liệu đầu vào.

### Phải ước tính cả chi phí tạm thời khi migration

Nếu thay thế database bằng cách tạo instance mới rồi đồng bộ dữ liệu, trong vài giờ/ngày có thể phải trả tiền cho cả **instance cũ và mới**, cùng snapshot và băng thông truyền dữ liệu. Kế hoạch preview nên cho thấy:

- Chi phí vận hành ổn định sau thay đổi.
- Chi phí phát sinh một lần.
- Chi phí chạy song song trong cutover.
- Khả năng chi phí tạm thời tiếp tục tăng nếu migration kéo dài.

Không nên chỉ so sánh **giá hằng tháng của tài nguyên đích** rồi bỏ qua chi phí chuyển đổi.

## 10. Hạn chế của ước tính chi phí và cách truyền đạt

Không phải mọi nguồn giá đều có thể ghép trực tiếp thành một tổng chính xác. Một bộ phận dữ liệu sử dụng có thể chưa biết ở thời điểm plan.

| Nguồn sai lệch | Ví dụ | Cách thể hiện |
|---|---|---|
| **Usage chưa biết** | Số request hoặc egress tương lai | Estimate theo kịch bản; đánh dấu excluded/unknown |
| **Autoscaling** | Replica trung bình thay đổi theo tải | Khoảng chi phí min/expected/max kèm giả định |
| **Giá theo vùng hoặc cấu hình** | Region, storage tier, throughput | Dùng bảng giá đúng context và ghi ngày hiệu lực |
| **Discount/commitment** | Reserved capacity, enterprise agreement | Phân biệt list price và net estimate nếu có dữ liệu |
| **Phí một lần** | Migration, data transfer, snapshot | Tách one-time khỏi recurring |
| **Resource dùng chung** | Cluster, NAT, observability | Nêu phương pháp phân bổ hoặc phần chưa tính |
| **Dữ liệu tăng trưởng** | Storage sau 3 tháng lớn hơn hiện tại | Dự báo theo tăng trưởng và giữ dữ liệu |
| **Provider thay đổi bảng giá** | Phí/đơn vị thay đổi giữa preview và apply | Lưu price catalog version, refresh khi cần |
| **Hóa đơn thực** | Billing theo usage và quy tắc riêng | So sánh estimate với actual; không hứa chính xác tuyệt đối |

Một cost preview không có giá cho một resource quan trọng phải thể hiện **partial** hoặc **unknown**. Không đặt giá chưa biết là **0 USD**, vì sẽ gây hiểu lầm trong quyết định ngân sách.

**Ước tính chi phí và policy ngân sách khác nhau.** Một preview có thể cho thấy delta tăng 36,50 USD/tháng, nhưng quyền chi tiêu chỉ được quyết định sau khi kiểm tra budget/team allowance và chính sách phê duyệt. Một dự báo nằm dưới ngưỡng vẫn cần kiểm tra các rủi ro phá hủy độc lập.

## 11. Ngữ nghĩa approval: duyệt đúng bản thay đổi

Một lỗi nghiêm trọng là tạo preview trong pull request, được duyệt, nhưng đến khi chạy pipeline lại **tạo plan mới** với diff khác mà không xin review lại.

Quy trình nên ràng buộc:

1. **Identity:** ai yêu cầu, cho team/environment/resource nào.
2. **Input revision:** commit SHA hoặc request generation; version của template, capability và baseline.
3. **Resolved implementation:** module IaC, provider/adapter version và mapping revision.
4. **Observed state version:** snapshot hoặc dấu mốc trạng thái đủ để phát hiện stale plan.
5. **Plan artifact identity:** digest bất biến của đúng nội dung đã review.
6. **Policy/approval decision:** approver, lý do, điều kiện và thời hạn gắn với plan digest.
7. **Apply preconditions:** plan chưa hết hạn, quyền còn hợp lệ, state chưa thay đổi trái giả định và quota/policy quan trọng vẫn thỏa.

### Time-of-check/time-of-use (TOCTOU)

Giả sử:

- 09:00: developer xem preview tăng 2 lên 4 replica, trạng thái hiện tại đã refresh.
- 09:05: SRE chỉnh trực tiếp cấu hình autoscaling trong lúc xử lý sự cố.
- 09:10: developer được phê duyệt preview lúc 09:00.
- 09:20: pipeline apply.

Nếu không phát hiện khác biệt giữa **lúc kiểm tra** và **lúc dùng**, apply có thể ghi đè thay đổi khẩn cấp hoặc tác động khác kế hoạch.

Hệ thống nên **từ chối plan lỗi thời** và yêu cầu preview mới khi phát hiện input revision, state/version hoặc policy bắt buộc đã thay đổi đáng kể. Với workflow có saved plan, phải áp dụng chính artifact được phê duyệt và dùng cơ chế state locking/stale plan detection; đồng thời vẫn kiểm tra các điều kiện thực tế mà plan không thể bảo đảm.

### Ví dụ quy tắc xử lý plan

~~~text
apply(previewId, actor):
    preview = loadTrustedPreview(previewId)

    require(actor.hasPermission("apply", preview.resourceRef))
    require(preview.isApprovedOrAutoAllowed())
    require(preview.approvalBoundTo(preview.planDigest))
    require(now < preview.expiresAt)
    require(currentRequestRevision == preview.requestRevision)
    require(currentPolicyAllows(preview.resourceRef))

    lock(preview.resourceRef)
    try:
        require(statePreconditionsStillHold(preview))
        executeApprovedPlanArtifact(preview.planDigest)
        observeAndVerify()
    finally:
        unlock(preview.resourceRef)
~~~

Pseudocode chỉ biểu diễn **nguyên tắc**, không bảo đảm giao dịch nguyên tử trên nhiều cloud API. Để chống race condition khi có nhiều worker, khóa và điều kiện state phải được quản lý theo backend có cơ chế đồng bộ phù hợp; bản thân API cũng cần idempotency.

### Plan hết hạn nhưng approval còn đó?

Nếu plan bị invalidate, phê duyệt cũ **không tự chuyển** sang plan mới có nội dung khác. Có thể cho phép phê duyệt lại theo quy trình ngắn gọn khi chỉ thay đổi không đáng kể, nhưng đó vẫn phải là **quy tắc có thể kiểm chứng**, thay vì tự tái sử dụng quyết định cũ.

## 12. Quy trình preview trong GitOps và pull request

Giả sử manifest của **invoice-api-prod** được quản lý trong Git. Developer mở pull request tăng compute profile và đổi storage class.

Một workflow hợp lý:

1. CI kiểm tra schema, quyền ownership, policy và các ràng buộc đầu vào.
2. Resolver chọn đúng version implementation và tạo plan trong môi trường bảo vệ.
3. Adapter phân tích diff, giá, rủi ro và dependency graph.
4. Bot đăng **tóm tắt đã lọc** lên pull request, kèm đường dẫn xem preview chi tiết có phân quyền; không đăng raw plan/state chứa secret.
5. Policy gate xác định ai phải phê duyệt; review **plan** và review **source code** có thể là hai quyền riêng.
6. Khi merge hoặc khi bấm Apply, workflow xác minh commit/plan/version và các preconditions; nếu không khớp thì chạy preview mới và xin approval theo quy tắc.
7. Apply theo operation ID, quan sát status; công bố kết quả ở portal và pull request.
8. Sau apply, chạy kiểm tra drift/compliance và cập nhật catalog/cost allocation.

Điều quan trọng là **trạng thái phê duyệt source code chưa đủ cho thao tác phá hủy** nếu thay đổi backend chưa được đánh giá. Ngược lại, không nên buộc developer nhận nhiều phê duyệt trùng lặp cho một thay đổi low-risk đã được chính sách cho tự động áp dụng.

### Thông báo trên pull request: nội dung nào nên hiển thị?

~~~text
Infrastructure Preview — invoice-api-prod

Input revision: git:9cf21d7
Plan ID: prev-invoice-prod-042
Status: APPROVAL_REQUIRED

Compute: UPDATE small -> medium
Storage: REPLACE standard -> archive
Potential impact: DATA_MIGRATION_REQUIRED, SERVICE_DISRUPTION_POSSIBLE
Estimated recurring delta: +48 USD/month (partial)
Unknown costs: egress, backup overage
Required evidence: verified backup, migration plan
Required approvers: service owner, platform operator

Apply permission: BLOCKED until conditions are satisfied
Preview expires: 2026-12-01 09:30 UTC
~~~

Đây là **mẫu thông báo minh họa**, không phải kế hoạch thực của một hệ thống. Nếu chi phí chưa tính được, không được bỏ dòng đó chỉ để hiển thị tổng chi phí có vẻ thấp hơn.

## 13. Vòng đời và API cho một preview

Nhiều IDP cung cấp preview như một **operation có tuổi thọ hữu hạn**. Một API minh họa:

~~~http
POST /v1/environments/invoice-api-prod/previews
Content-Type: application/json
Idempotency-Key: invoice-prod-preview-042

{
  "desiredRevision": "git:9cf21d7",
  "reason": "Upgrade capacity and storage tier"
}

HTTP/1.1 202 Accepted
Location: /v1/previews/prev-invoice-prod-042

{ "previewId": "prev-invoice-prod-042", "phase": "Planning" }
~~~

~~~http
GET /v1/previews/prev-invoice-prod-042

HTTP/1.1 200 OK
Content-Type: application/json

{
  "previewId": "prev-invoice-prod-042",
  "phase": "AwaitingApproval",
  "actionSummary": {
    "create": 0,
    "update": 1,
    "replace": 1,
    "delete": 0
  },
  "cost": {
    "monthlyDeltaEstimate": 48,
    "currency": "USD",
    "coverage": "partial"
  },
  "risks": ["STORAGE_REPLACEMENT", "POSSIBLE_DATA_LOSS"]
}
~~~

### Các trạng thái nên tách rõ

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Planning
    Planning --> PlanFailed: Không tạo được plan
    Planning --> PolicyReview: Plan có dữ liệu đánh giá
    PolicyReview --> Denied: Vi phạm policy
    PolicyReview --> Approved: Auto-allow / được duyệt
    PolicyReview --> AwaitingApproval: Thiếu phê duyệt
    AwaitingApproval --> Approved: Phê duyệt đúng plan
    AwaitingApproval --> Rejected: Bị từ chối
    AwaitingApproval --> Expired: Quá hạn
    Approved --> Applying: Đủ điều kiện apply
    Approved --> Expired: Plan lỗi thời
    Applying --> Verifying: Backend đã thực hiện
    Applying --> ApplyFailed: Apply thất bại
    Verifying --> Completed: Conditions đạt
    Verifying --> ApplyFailed: Không đạt conditions
    Denied --> [*]
    Rejected --> [*]
    Expired --> [*]
    PlanFailed --> [*]
    Completed --> [*]
    ApplyFailed --> [*]
~~~

Không nhất thiết mọi IDP dùng chính xác những tên trạng thái trên. Điều quan trọng là **preview được tạo thành công** không đồng nghĩa **đã được duyệt**, và **apply thành công theo API** không đồng nghĩa **resource đã Ready**.

API cần công bố cách xử lý preview mới cho cùng request, hủy preview cũ, idempotency key, retry, TTL, quyền xem dữ liệu, mã lỗi và hành vi khi requester rời tổ chức hoặc mất quyền trước apply.

### Các mã lỗi hữu ích

| Mã minh họa | Tình huống | Phản hồi cho người dùng |
|---|---|---|
| PREVIEW_UNAVAILABLE | Provisioner không tạo được plan đủ tin cậy | Nêu backend chưa hỗ trợ, thử lại hoặc chuyển review |
| POLICY_DENIED | Hành động vi phạm guardrail bắt buộc | Nêu ràng buộc và hướng đổi cấu hình |
| APPROVAL_REQUIRED | Thiếu phê duyệt bắt buộc | Nêu loại phê duyệt và nơi thực hiện |
| PLAN_EXPIRED | Preview đã quá TTL | Yêu cầu tạo preview mới |
| PLAN_STALE | Request/state đã thay đổi | Nêu revision thay đổi và hướng so sánh lại |
| COST_ESTIMATE_PARTIAL | Chưa có dữ liệu giá quan trọng | Công bố phần chưa tính; có thể cần review |
| REPLACEMENT_REQUIRES_MIGRATION | Thay resource có dữ liệu | Yêu cầu kế hoạch migration, backup và xác nhận |
| SHARED_DEPENDENCY_IMPACT | Tài nguyên liên quan nhiều service | Danh sách consumer đã biết và owner cần duyệt |
| PROVIDER_APPLY_FAILED | Backend lỗi khi thực thi | Operation ID, trạng thái một phần và kênh hỗ trợ |

Không nên trả một lỗi **“Permission denied”** chung khi hệ thống thực ra cần người có thẩm quyền khác phê duyệt; thông tin cụ thể giúp người dùng đi tiếp. Tuy nhiên, không tiết lộ topology, secrets hoặc dữ liệu của team khác ngoài phạm vi được cấp quyền.

## 14. Thao tác phá hủy: xác nhận, backup, migration và rollback

**Phê duyệt thao tác phá hủy là cần thiết ở nhiều môi trường nhưng không thể thay thế kế hoạch kỹ thuật bảo toàn dữ liệu.**

### Trường hợp 1: xóa tài nguyên không có dữ liệu quan trọng

Ví dụ một workload dev chỉ xử lý dữ liệu giả lập, có TTL và có thể tạo lại từ template. IDP có thể cho self-service delete sau khi kiểm tra ownership, trạng thái phụ thuộc và chính sách. Nếu có tài nguyên lưu trữ gắn vào, vẫn phải kiểm tra class và retention: compute tạm không đồng nghĩa mọi dữ liệu cũng tạm.

### Trường hợp 2: replace volume chứa dữ liệu

Preview cho thấy một thay đổi storage class dẫn đến replace volume. Quy trình nên yêu cầu:

- Xác định workload nào đang sử dụng volume, chế độ attach và downtime dự kiến.
- Xác định snapshot/backup gần nhất và kiểm chứng khả năng restore theo cam kết.
- Chuẩn bị volume đích, chuyển dữ liệu và kiểm tra checksum hoặc cách xác nhận tính toàn vẹn phù hợp.
- Kiểm thử kết nối ứng dụng tới storage mới, xác định thời điểm cutover.
- Giữ volume cũ trong thời gian bảo vệ đã thỏa thuận nếu được phép.
- Chỉ xóa tài nguyên cũ theo **deletion policy** đã được phê duyệt.

**Không được mặc định** rằng tạo mới trước xóa cũ là đủ an toàn nếu ứng dụng ghi dữ liệu đồng thời, phụ thuộc ID bất biến hoặc cần bảo đảm tính nhất quán.

### Trường hợp 3: đổi database production

Một plan có thể hiển thị create new instance + modify DNS + delete old instance. Nhiều bước phụ thuộc, trạng thái dữ liệu đang ghi và RPO/RTO khiến đây là **migration workflow**, không chỉ là Terraform apply.

Cần thiết kế thời điểm đóng/mở ghi, đồng bộ dữ liệu, health checks, rollback window, khả năng đổi kết nối và quy tắc xóa bản cũ. Nếu dữ liệu đã ghi lên database mới, quay trở lại instance cũ có thể làm mất dữ liệu nếu không có chiến lược đồng bộ ngược. **Rollback không phải mặc định là nghịch đảo của apply**.

### Trường hợp 4: thay chính sách mạng hoặc quyền

Thay đổi từ private sang public hoặc mở rộng IAM policy có thể không chứa action delete nhưng vẫn phải qua security impact review. Preview phải hiển thị **chênh lệch quyền hiệu lực** và vùng truy cập, đặc biệt khi thay đổi áp dụng cho tài nguyên dùng chung.

## 15. Reconcile sau apply và quản lý sai lệch

Mọi preview đều mang tính thời điểm. Sau apply, IDP nên **đối chiếu predicted với actual**:

| Khía cạnh | Preview dự báo | Sau apply cần đo |
|---|---|---|
| Tài nguyên | Create/update/replace/delete nào sẽ xảy ra | Resource inventory thực tế và loại thao tác đã thực hiện |
| Trạng thái | Tài nguyên dự kiến Ready | Conditions, endpoint, quyền, backup, health |
| Dữ liệu | Không mất dữ liệu theo kế hoạch migration | Bằng chứng restore, integrity, replication nếu áp dụng |
| Quyền truy cập | Private, giới hạn caller và egress | Effective network/IAM policy |
| Chi phí | Current/projected/delta | Actual billing/usage sau một khoảng theo dõi |
| Rủi ro | Gián đoạn dự kiến, tác động consumer | Incident, rollback, áp dụng ngoài phạm vi plan |
| Audit | Ai duyệt plan nào | Log phê duyệt và implementation/version thực thi |

Nếu apply thất bại một phần, trạng thái phải cho biết **tài nguyên nào đang tồn tại** và bước nào cần retry hoặc compensation. Đừng tự động xóa dữ liệu để “rollback sạch” nếu chưa có policy phù hợp.

### Drift và thao tác ngoài luồng

Khi quản trị viên thay đổi tài nguyên ngoài IDP, preview sau có thể phát hiện drift. Hệ thống cần phân biệt drift rủi ro cao (mở bucket public), thay đổi break-glass có chủ đích và giá trị do provider tự sinh. Tùy mức độ, workflow có thể cảnh báo, yêu cầu review hoặc tự reconcile.

Với thay đổi bảo mật nghiêm trọng, cần có kiểm soát **runtime** phù hợp; không thể chỉ trông vào lần preview tiếp theo để phát hiện vấn đề đã xảy ra.

## 16. UX của bản xem trước: ngắn gọn trước, chi tiết khi cần

Phần lớn developer chỉ muốn biết **có thể áp dụng không và vì sao**. Giao diện cần ưu tiên thông tin có khả năng thay đổi quyết định:

1. **Kết luận có điều kiện:** Allowed, Approval required, Blocked hoặc Preview incomplete.
2. **Tóm tắt thay đổi:** bao nhiêu create, update, replace, delete; tài nguyên nào bị ảnh hưởng.
3. **Rủi ro cần chú ý:** mất dữ liệu, downtime, mở quyền, tác động phụ thuộc.
4. **Chi phí:** current, projected, delta và phần chưa tính; khi có biến động nên hiển thị kịch bản.
5. **Việc cần làm:** sửa request, cung cấp migration plan, xem backup, xin approval hoặc refresh preview.
6. **Thông tin chi tiết:** diff theo resource/field, version, timestamp, điều kiện plan, log và link tới service catalog/runbook.

Màu sắc và biểu tượng có thể giúp nhận diện tác động, nhưng không nên là dấu hiệu duy nhất. Các từ như **Replace** và **Possible data loss** phải xuất hiện rõ bằng văn bản; người dùng cần đọc được trên CLI và API.

### Phân biệt chưa biết với không có rủi ro

Khi backend không hỗ trợ dự báo một thao tác, giao diện phải dùng nhãn **Unknown impact**, kèm tên giới hạn và người sở hữu việc đánh giá. Không hiển thị “0 resources impacted” chỉ vì adapter trả danh sách trống do lỗi.

Một plan **no-op** cũng cần mô tả đã kiểm tra gì. Có thể toàn bộ desired state trùng recorded state nhưng một dependency bên ngoài đã hỏng; preview không thay thế health check và compliance scan.

## 17. Kiểm thử năng lực preview

Lớp xem trước cần được kiểm thử như một **hợp đồng sản phẩm và cơ chế bảo vệ**.

### Ma trận kiểm thử

| Kịch bản | Kết quả kỳ vọng |
|---|---|
| Request tạo mới hợp lệ | Preview liệt kê create, giá ước tính, policy |
| Tăng replica trong quota | Update không bị gán nhầm thành replace |
| Đổi thuộc tính immutable | Phát hiện replace và cảnh báo tương ứng |
| Xóa storage có dữ liệu | Policy yêu cầu bằng chứng và approval phù hợp |
| Xóa workload stateless dev | Đánh giá theo owner/TTL và policy đã công bố |
| Tăng quyền IAM / mở public ingress | Security impact hiện rõ ngay cả khi chỉ update |
| Unknown cost dimension | Coverage partial/unknown, không tính bằng 0 |
| Nhiều consumer của resource dùng chung | Preview nêu dependency và blast radius đã biết |
| Terraform plan chứa sensitive values | API/comment preview lọc dữ liệu, raw artifact được bảo vệ |
| Preview xong nhưng Git commit đổi | Apply chặn plan stale, yêu cầu preview lại |
| Approval dành cho digest cũ | Không áp dụng plan khác |
| Preview TTL hết hạn | Không tiếp tục apply |
| Backend apply thất bại nửa chừng | Operation nêu trạng thái một phần, retry an toàn |
| API retry cùng idempotency key | Không tạo operation/resource trùng |
| Plan hiện no-op nhưng có drift | Không khẳng định hệ thống an toàn chỉ dựa trên no-op |
| Portal, API và GitOps | Kết quả risk/approval nhất quán khi input và context giống nhau |

### Phân tầng kiểm thử

- **Unit tests:** chuẩn hóa actions, tính chi phí, phân loại risk, condition của policy, thông điệp lỗi.
- **Contract tests:** backend adapter trả đầy đủ định nghĩa action, unknown fields, output và khả năng xử lý stale state.
- **Integration tests:** với sandbox, tạo/update/replace/delete thực và xác nhận preview phản ánh tác động.
- **Failure-injection:** provider timeout, state lock conflict, thay input revision, mất approval, cost provider không phản hồi.
- **Security tests:** cố truy cập plan của team khác, bypass approval, gửi plan digest giả, lộ sensitive data qua log/PR.
- **Data safety tests:** thao tác xóa có retention, backup fail, migration không có rollback và phụ thuộc dùng chung.

Không nên viết test chỉ để so sánh chuỗi “Approved” mà không kiểm tra **đúng tài nguyên, đúng plan revision và đúng người phê duyệt**.

## 18. Vận hành và đo trải nghiệm nhà phát triển

Khả năng preview tốt giúp giảm sự cố, nhưng nếu mọi request đơn giản mất nhiều giờ mới ra plan, trải nghiệm self-service vẫn kém. IDP cần cân bằng độ tin cậy với tốc độ.

| Chỉ số | Định nghĩa gợi ý | Câu hỏi cải tiến |
|---|---|---|
| **Preview latency p50/p95** | Từ yêu cầu hợp lệ đến khi có plan, cost, policy | Resolver hay provider nào gây chậm? |
| **Preview completion rate** | Tỷ lệ yêu cầu hợp lệ tạo được preview đủ thông tin | Backend nào thiếu preview adapter? |
| **Cost coverage** | Tỷ lệ hạng mục có ước tính thay vì unknown | Cần bổ sung price/usage data nào? |
| **Estimate accuracy** | Sai lệch giữa dự báo và actual theo kỳ đo | Dự báo scale/egress có quá lạc quan? |
| **Destructive change caught** | Số replace/delete rủi ro cao được nêu và xử lý trước apply | Guardrails có hoạt động không? |
| **Approval cycle time** | Thời gian từ preview chờ duyệt tới quyết định | Loại approval nào đang cản self-service? |
| **Stale-plan rejection rate** | Tỷ lệ apply bị chặn do preview lỗi thời | TTL, concurrency và UX cần tối ưu ra sao? |
| **Unexpected change rate** | Thao tác thực khác dự kiến trong phạm vi kiểm soát | Adapter/preview còn thiếu điều kiện nào? |
| **Change failure rate** | Tỷ lệ apply dẫn đến lỗi tài nguyên/dịch vụ | Cần cải thiện plan, test hoặc rollback? |
| **Developer satisfaction** | Mức dễ hiểu rủi ro, chi phí, lý do bị chặn | Tóm tắt và tài liệu có đủ rõ? |

Nên phân tách **rejected do policy**, **preview unavailable**, **approval waiting** và **apply failed**. Chúng dẫn đến các hành động cải thiện khác nhau. Ví dụ, tỷ lệ approval chờ lâu có thể chỉ ra lộ trình chuẩn cần được tự động hóa thêm, còn preview thiếu cost coverage cần cải thiện hệ thống giá và dữ liệu sử dụng.

Một SLO như **95% preview cho yêu cầu dev chuẩn sẵn sàng trong 60 giây** chỉ là **ví dụ cách xác định mục tiêu**, không phải con số chuẩn dùng cho mọi nền tảng. Giá trị thật phải dựa trên độ phức tạp resource, thời gian backend, yêu cầu bảo vệ và nhu cầu developer.

## 19. Tình huống thực hành: thay profile compute và xóa storage

Nhóm **analytics** sở hữu một worker production và một bucket chứa dữ liệu tổng hợp. Họ muốn:

- Đổi profile compute từ **small** lên **medium**.
- Thay một bucket đang dùng bằng bucket mới ở region khác.
- Xóa bucket cũ ngay sau khi tạo bucket mới.
- Giữ quyền kết nối nội bộ như hiện tại.

Preview cho thấy:

~~~yaml
# Dữ liệu preview minh họa
environment: prod
resourceChanges:
  - resource: analytics-worker
    action: update
    impact: rolling-update-possible
  - resource: analytics-results-old
    action: delete
    impact: contains-data
  - resource: analytics-results-new
    action: create
    impact: new-region
costEstimate:
  recurringDelta: "+32 USD/month"
  oneTimeMigration: unknown
  exclusions:
    - cross-region-data-transfer
    - temporary-dual-storage
policy:
  decision: approval-required
  reasons:
    - PRODUCTION_DATA_DELETE
    - CROSS_REGION_MIGRATION
    - INCOMPLETE_MIGRATION_COST
~~~

### Câu hỏi

1. Kết quả nào trong preview giúp xác định mức độ nguy hiểm hơn phần tăng compute?
2. Bản ước tính “+32 USD/tháng” còn thiếu những khoản nào và có đủ để quyết định ngân sách chưa?
3. Vì sao tạo bucket mới thành công không đồng nghĩa có thể xóa bucket cũ?
4. Khi nào cần đánh giá region về data residency và chuyển dữ liệu?
5. Nếu sau approval developer đổi region đích, IDP phải xử lý plan/approval ra sao?
6. Những condition nào phải đạt trước khi đánh dấu resource mới Ready?
7. Sau apply, làm sao xác nhận dữ liệu và quyền truy cập đã chuyển đúng?

### Gợi ý phân tích

Rủi ro chính là **xóa bucket chứa dữ liệu production**, **chuyển vùng dữ liệu** và **khả năng service đọc/ghi vào dữ liệu mới**, không chỉ sự tăng compute. Cần xác định backup/restore, tính toàn vẹn dữ liệu, chính sách retention, ràng buộc cư trú dữ liệu, phương án chuyển đổi và kiểm soát quyền. Chi phí migration, băng thông qua vùng, storage song song và backup vẫn chưa biết.

Nếu region đổi sau approval, plan cũ đã hết tính toàn vẹn với request và phải được tạo/duyệt lại theo chính sách. Ready chỉ nên công bố khi resource đích, ràng buộc quyền, dữ liệu cần thiết, endpoint và điều kiện vận hành đã được xác minh. Bucket cũ chỉ được xóa sau những bước và thời hạn bảo vệ đã cam kết.

Một lời giải tốt cung cấp **quyết định có lý do**, danh sách việc phải làm và điều kiện chứng minh an toàn. Chỉ trả “nhấn Apply sau khi review Terraform plan” là chưa đủ.

## 20. Checklist nghiệm thu cho khả năng xem trước

- [ ] Mọi yêu cầu cấp phát/thay đổi có thể tạo preview trước apply, hoặc được thông báo rõ khả năng và giới hạn.
- [ ] Preview liên kết được với resource, owner, environment, contract version và request revision.
- [ ] Action taxonomy phân biệt create, update, replace, delete, no-op, unknown.
- [ ] Replace và delete có đánh giá dữ liệu, downtime, quyền, phụ thuộc và khả năng khôi phục.
- [ ] Các quyền mới hoặc thay đổi mạng rủi ro cao được nêu ngay cả khi backend chỉ ghi action update.
- [ ] Cost estimate gồm current, projected, delta, currency, kỳ tính, giả định, mức bao phủ và chi phí một lần.
- [ ] Không biến cost unknown thành 0 hoặc cam kết estimate bằng hóa đơn thực.
- [ ] Policy gate có kết quả allow/deny/approval-required và lý do có thể xử lý.
- [ ] Approval gắn với đúng plan digest, resource, người có quyền và thời hạn.
- [ ] Apply kiểm tra plan stale, revision, state, policy và các điều kiện quan trọng trước khi thực hiện.
- [ ] Saved plan/state/JSON raw được bảo vệ vì có thể chứa thông tin nhạy cảm.
- [ ] API, portal, GitOps hiển thị kết quả nhất quán và có quyền truy cập phù hợp.
- [ ] Operation idempotent; retry, partial failure, compensation và rollback có chính sách theo tài nguyên.
- [ ] Sau apply có observe/verify, lưu bằng chứng predicted-vs-actual, audit và cập nhật service catalog.
- [ ] Có contract tests, security tests, migration tests và failure-injection cho luồng phá hủy.
- [ ] Có chỉ số preview latency, cost coverage, approval delay, unexpected changes và trải nghiệm developer.

### Kết luận

Xem trước thay đổi, chi phí và thao tác phá hủy là một **năng lực sản phẩm** của Internal Developer Platform. Nó giúp developer hiểu một yêu cầu tự phục vụ sẽ được chuyển thành những hành động gì, tác động tới đâu và có thể tiêu tốn bao nhiêu, trước khi dùng quyền để tạo, sửa hay xóa tài nguyên.

Một preview đáng tin cậy phải **nêu rõ điều đã biết và điều chưa biết**, tách thay đổi cấu hình khỏi tác động dữ liệu, gắn approval với đúng phiên bản plan và xác minh trạng thái sau apply. Khi đó, các lộ trình chuẩn của IDP vừa có thể thực hiện nhanh những thao tác an toàn, vừa giữ được kiểm soát đối với thay đổi tốn kém, phá hủy hoặc ảnh hưởng nhiều dịch vụ.
