# Đọc plan, xử lý replacement và bảo vệ tài nguyên có dữ liệu

Trong **Infrastructure as Code (IaC)**, một thay đổi nhỏ trong tệp Terraform có thể tạo ra hậu quả rất lớn: đổi thuộc tính của ECS gây tạo lại máy, đổi tên OSS bucket khiến đối tượng mới không chứa dữ liệu cũ, hoặc chỉnh cấu hình RDS làm một database đang phục vụ production bị thay thế. Thông báo `Plan: 1 to add, 0 to change, 1 to destroy` không phải là một thay đổi “nhỏ” nếu tài nguyên bị hủy là cơ sở dữ liệu chứa đơn hàng của khách hàng.

Bài thuộc chương **IaC và tự động hóa** của module **CLOUD_PROVIDERS_ALIBABA**. Trong mục tiêu xây dựng, vận hành Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến ACK/container, serverless, tích hợp sự kiện, bảo mật, quan sát và chi phí, bài tập trung vào việc **đọc plan, nhận diện replacement, chặn thay đổi phá hủy và triển khai migration có kiểm chứng**. Ví dụ dùng **Terraform CLI và Terraform Provider for Alibaba Cloud**. Với ROS (Resource Orchestration Service) hoặc công cụ IaC khác, nguyên tắc bảo vệ vẫn đúng nhưng tên lệnh, output và semantics khác nhau.

**Nguyên tắc xuyên suốt:** Không chấp thuận một plan chỉ vì cú pháp hợp lệ hoặc không có lỗi provider. Phải biết **tài nguyên thật**, **dữ liệu có trên đó**, **hành động dự định**, **lý do replacement**, **đường khôi phục** và **ai được phép phê duyệt**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Terraform **configuration**, **state**, **remote Alibaba Cloud resource** và **execution plan**.
2. Đọc các ký hiệu `+`, `~`, `-`, `-/+`, `+/-`; diễn giải `forces replacement`, `known after apply`, drift và các thay đổi phụ thuộc.
3. Đọc saved plan bằng `terraform show` và JSON `resource_changes[].change.actions`, `replace_paths`, `after_unknown` để phát hiện delete/replacement tự động.
4. Xác định rủi ro của `ForceNew` trong provider schema; không mặc định sửa tên, Zone hoặc engine sẽ là in-place update.
5. Phân biệt `prevent_destroy`, `create_before_destroy`, `ignore_changes`, `replace_triggered_by` và các giới hạn rất quan trọng của từng cơ chế.
6. Dùng `moved`, `import` và cách gỡ quản lý khỏi state đúng mục đích để **không phá hủy tài nguyên chỉ vì refactor địa chỉ Terraform**.
7. Bảo vệ RDS, OSS, ECS data disk và ACK persistent volumes bằng nhiều lớp: Terraform lifecycle, cloud-side deletion protection, versioning/snapshot/backup và policy CI.
8. Viết quy trình migration/blue–green cho tài nguyên bắt buộc thay thế, kiểm chứng RPO/RTO, chuyển traffic và rollback.
9. Tạo pipeline plan → máy đọc chính sách → người duyệt → apply cùng saved plan, có state locking và audit.
10. Chẩn đoán unexpected replacement và thực hiện bài thực hành hoàn toàn trong sandbox.

## 2. Mô hình ba trạng thái và quyết định của Terraform

~~~mermaid
flowchart LR
    H["Terraform configuration (.tf)"] --> P["terraform plan"]
    S["Terraform state / workspace"] --> P
    C["Alibaba Cloud remote APIs"] --> P
    P --> R["Execution plan / change graph"]
    R --> G{"Review + risk gate"}
    G -->|"Reject"| FIX["Sửa code / import / moved / migration"]
    FIX --> P
    G -->|"Approve"| A["terraform apply saved plan"]
    A --> C
    A --> S
~~~

- **Configuration**: mục tiêu mong muốn trong HCL, gồm resource blocks, module references, variables và lifecycle.
- **State**: bản ghi Terraform ánh xạ **resource address** tới **remote resource ID** và attributes đã biết, ví dụ `alicloud_db_instance.orders` → RDS instance ID. State **không phải** bản backup dữ liệu RDS/OSS.
- **Remote resources**: ECS instance, OSS bucket, RDS DB, VPC, security groups và các đối tượng Alibaba Cloud đang tồn tại.
- **Plan**: quyết định thay đổi trạng thái remote dựa trên config, state và kết quả refresh/API đọc tài nguyên. Plan là **dự định tại thời điểm tính toán**, không bảo đảm không ai sửa cloud ở nơi khác sau đó.
- **Provider**: biết API/thuộc tính nào được update tại chỗ và thuộc tính nào cần create lại. Chính provider schema và remote APIs quyết định nhiều trường hợp `ForceNew`.

Một thay đổi đích có thể kéo theo thay đổi hàng loạt vì Terraform tạo **dependency graph**. Ví dụ thay ECS instance có thể làm đổi EIP association, disk attachment, DNS record hoặc backend server group dù source code HCL chỉ thay một dòng.

## 3. Đọc ký hiệu plan: điều nguy hiểm nhất không phải số lượng dòng

| Ký hiệu trong human-readable plan | Ý nghĩa | Mức cảnh giác |
|---|---|---|
| `+ create` | Tạo resource mới | Kiểm tra quota/chi phí, IAM/region/network |
| `~ update in-place` | Sửa resource hiện có | Vẫn có thể làm downtime, đổi chính sách truy cập hoặc dữ liệu |
| `- destroy` | Hủy resource quản lý | **Cần chứng minh dữ liệu/side effect đã được bảo vệ** |
| `-/+ destroy and then create replacement` | Xóa resource cũ **trước**, sau đó tạo lại | **Rủi ro downtime/mất dữ liệu rất cao** |
| `+/- create replacement then destroy` | Tạo mới trước rồi xóa resource cũ | Vẫn phải thực hiện copy/cutover dữ liệu, kiểm tra name/quota |
| `<= read` | Đọc data source | Có thể tạo unknown values làm thay đổi tài nguyên phụ thuộc |
| `(known after apply)` | Giá trị chưa được xác định khi plan | Chưa đủ thông tin để xác nhận mọi attribute an toàn |
| `# forces replacement` | Attribute làm provider yêu cầu replacement | Cần đọc chính xác field và lý do |

Ví dụ **mang tính minh họa về format**, không phải output thu được từ account thật:

~~~text
Terraform will perform the following actions:

  # alicloud_oss_bucket.archive must be replaced
-/+ resource "alicloud_oss_bucket" "archive" {
      ~ bucket = "orders-prod-existing" -> "orders-prod-new" # forces replacement
        id     = "orders-prod-existing" -> (known after apply)
        # ...
    }

Plan: 1 to add, 0 to change, 1 to destroy.
~~~

Vấn đề: bucket mới **không tự có các object của bucket cũ**. Nếu provider có thể xóa bucket cũ thì dữ liệu có nguy cơ biến mất hoặc bị bỏ lại ngoài quản lý, tùy dữ liệu/bucket policy/`force_destroy`. Đây không phải thao tác rename bucket trong place; `bucket` của `alicloud_oss_bucket` được khai báo **ForceNew** trong provider.

### 3.1. `~ update in-place` không đồng nghĩa không gián đoạn

- Đổi instance type/zone/network của một dịch vụ có thể cần restart/cutover hoặc thay đổi endpoint ngay cả khi Terraform hiển thị `update`.
- Đổi security group rule có thể cắt lưu lượng production lập tức.
- Đổi OSS bucket ACL/bucket policy có thể làm dữ liệu public hoặc khiến app bị AccessDenied.
- Đổi RDS maintenance/backups/SSL/cấu hình có thể gây switchover/restart tùy thao tác/edition.

Vì vậy review phải xét **tác động nghiệp vụ và cách provider thực thi**, không chỉ đọc màu xanh/vàng/đỏ.

### 3.2. `delete` và `replace` khác nhau

- **Delete-only**: resource bị hủy vì đã bỏ khỏi config, giảm `count`/`for_each`, hoặc destroy có chủ đích.
- **Replacement**: Terraform muốn giữ một resource address nhưng đổi remote object qua chuỗi delete/create hoặc create/delete.
- **Tainted/`-replace`**: thao tác thay thế có thể do người vận hành chủ động yêu cầu, **không phải do một field ForceNew**.
- **State move**: địa chỉ Terraform đổi nhưng remote ID có thể giữ nguyên; dùng `moved` đúng cách để tránh delete/create không cần thiết.

## 4. Vì sao tài nguyên bị replacement?

Những nguồn phổ biến:

1. **ForceNew attribute**: provider không hỗ trợ cập nhật một thuộc tính từ API, ví dụ đổi tên `alicloud_oss_bucket.bucket` hoặc `engine` của `alicloud_db_instance`.
2. **Resource address thay đổi**: rename label/module, đổi key `for_each`, chuyển `count` sang `for_each` mà thiếu `moved`/state migration.
3. **`terraform plan -replace=ADDRESS`**: người vận hành yêu cầu chủ động rebuild.
4. **`replace_triggered_by`**: lifecycle rule yêu cầu thay resource khi nguồn được chỉ định thay đổi.
5. **Resource đang tainted**: Terraform ghi nhận object cần thay thế vì lỗi provisioning hoặc thao tác đánh dấu trước đó.
6. **Resource biến mất khỏi cloud**: refresh phát hiện object không còn, plan có thể `create` hoặc điều chỉnh dependencies.
7. **Drift ngoài Terraform**: console/API khác sửa resource, config bị lệch khiến plan dự tính khôi phục/replacement.
8. **Provider upgrade/schema change**: cùng config nhưng provider version mới tính khác; cần đọc release notes, lockfile và plan diff.

Khi thấy replacement, **không đoán ngay là lỗi Terraform**. Đọc `# forces replacement` trong plan hoặc `change.replace_paths` trong JSON, so với tài liệu provider được pin bằng `.terraform.lock.hcl`, xác nhận remote resource identity và phân loại tác động.

### 4.1. Ví dụ thay đổi rất nhỏ nhưng rất nguy hiểm

| Resource Alibaba Cloud | Thuộc tính/tình huống | Khả năng xử lý | Rủi ro |
|---|---|---|---|
| OSS bucket | `bucket` (tên toàn cục) | **ForceNew** theo provider | Mất đường tham chiếu, phải copy data và cập nhật URL |
| OSS bucket | `redundancy_type` LRS ↔ ZRS | **ForceNew** theo provider version hiện tại được tài liệu hóa | Có thể phải lập bucket mới và migrate |
| RDS DB instance | `engine` MySQL → PostgreSQL | **ForceNew** | Cần migration dữ liệu/schema, không phải tự đổi engine |
| RDS DB instance | Chọn instance type/storage | Tùy thuộc tính, phiên bản provider/instance; có thể **update** nhưng gây gián đoạn | Đo maintenance/restart, backup |
| ECS instance | Image/zone/name/network | Tùy resource schema và tổ hợp thuộc tính | Rebuild, mất ephemeral data, EIP/private IP thay |
| ECS data disk | Đổi cách attachment/`delete_with_instance` | Tùy schema/provider | Disk bị xóa theo instance, mất dữ liệu |
| ACK PV/PVC | Đổi StorageClass hoặc immutable PVC spec | Có thể không update được, cần migration | Volume/data continuity bị ảnh hưởng |

Chỉ kết luận ForceNew cho **thuộc tính đã kiểm tra trong phiên bản provider thực**, không sao chép máy móc từ module hoặc Cloud khác. Chính sách đội vận hành cần đánh dấu **mọi resource có dữ liệu** là cần duyệt thủ công dù plan là update hay replacement.

## 5. Một plan thật nên được đọc theo thứ tự nào?

Khi nhận output:

~~~text
Terraform used the selected providers to generate
the following execution plan.

  # module.data.alicloud_db_instance.orders will be updated in-place
  ~ resource "alicloud_db_instance" "orders" {
      ~ instance_type = "old-class" -> "new-class"
        # ...
    }

  # module.storage.alicloud_oss_bucket.archive must be replaced
-/+ resource "alicloud_oss_bucket" "archive" {
      ~ bucket = "old" -> "new" # forces replacement
        # ...
    }

Plan: 1 to add, 1 to change, 1 to destroy.
~~~

Dùng quy trình:

1. **Đọc header, provider version, backend và workspace**: có đang chạy đúng cloud account, Region, workspace production không?
2. **Đọc mọi resources bị `destroy` hoặc `replace` trước**; chúng quyết định mức rủi ro tối đa.
3. Đọc **resource address và remote ID**, không chỉ tên người đặt. Resource có thể ở nested module hoặc key `for_each`.
4. Xem `before → after`, riêng field có `# forces replacement`.
5. Xác định **downstream dependents**: ECS attachment, EIP, RDS read replicas, OSS policy, ARMS monitoring, DNS/API endpoints.
6. Đối chiếu plan với **đề xuất thay đổi**: mọi resource trong plan có chủ đích không?
7. Đánh giá **chi phí/quota/downtime và data preservation**.
8. Chỉ sau cùng mới xem tổng `Plan: N to add, N to change, N to destroy`.

**Không chấp nhận** câu “chỉ có 1 destroy nên ổn” nếu chưa biết object thật có chứa dữ liệu hoặc có cơ chế khôi phục.

## 6. Các lệnh tạo và phân tích plan an toàn

Các lệnh sau chỉ là mẫu để chạy **trong môi trường Terraform workspace được phân quyền**, không tự apply production:

~~~bash
terraform version
terraform init -input=false -lockfile=readonly
terraform fmt -check
terraform validate

# Plan để kiểm tra, chưa thay cloud resource:
terraform plan -input=false -out=tfplan

# Đọc output con người:
terraform show -no-color tfplan

# JSON cho policy engine và kiểm thử tự động:
terraform show -json tfplan > plan.json
~~~

`terraform plan` thường **đọc trạng thái từ cloud** và có thể làm mới giá trị trong lập kế hoạch, nhưng không thực hiện tác động create/update/delete theo plan bình thường. `terraform show -json` với **saved plan** có thể lộ values nhạy cảm, kể cả những giá trị bị ẩn trong human-readable UI. Coi `tfplan`, `plan.json`, state, logs CI và artifacts chứa secrets là **tài sản nhạy cảm**; không commit, không tải public, không đẩy vào review comment chưa lọc.

### 6.1. Exit code dành cho CI

~~~bash
set +e
terraform plan -input=false -detailed-exitcode -out=tfplan
status=$?
set -e

case "$status" in
  0) echo "No changes" ;;
  1) echo "Terraform plan failed" >&2; exit 1 ;;
  2) echo "Changes planned: must pass policy and approval" ;;
  *) echo "Unexpected terraform status" >&2; exit 1 ;;
esac
~~~

Theo Terraform CLI: `-detailed-exitcode` trả `0` khi không có thay đổi, `1` khi lỗi và `2` khi có thay đổi. Giá trị `2` không có nghĩa “đã an toàn”; chỉ cho biết plan **có diff**.

### 6.2. Phân tích JSON thay vì regex output

Trong JSON của `terraform show -json tfplan`:

~~~json
{
  "resource_changes": [
    {
      "address": "alicloud_oss_bucket.archive",
      "mode": "managed",
      "type": "alicloud_oss_bucket",
      "change": {
        "actions": ["delete", "create"],
        "replace_paths": [["bucket"]],
        "before": {"bucket": "orders-old"},
        "after": {"bucket": "orders-new"},
        "after_unknown": {"id": true}
      }
    }
  ]
}
~~~

Đây là **một mẩu JSON đã rút gọn** để diễn giải schema, không phải output hoàn chỉnh từ Terraform. Các trường quan trọng:

| JSON field | Dùng để |
|---|---|
| `resource_changes[].address` | Định vị resource và module/key |
| `mode` | Phân biệt managed resource với data source |
| `type` | Nhận diện RDS/OSS/ECS và service khác |
| `change.actions` | `["no-op"]`, `["create"]`, `["update"]`, `["delete"]`, `["delete","create"]` hoặc `["create","delete"]` |
| `change.replace_paths` | Những attribute dẫn tới replacement khi có thể suy ra |
| `change.before` | Giá trị trước thay đổi |
| `change.after` | Giá trị sau thay đổi đã biết |
| `change.after_unknown` | Các giá trị chỉ biết sau khi apply |
| `change.before_sensitive/after_sensitive` | Chỉ dẫn trường nào cần xử lý như sensitive |
| `action_reason` | Gợi ý nguyên nhân, ví dụ do config/taint |
| `planned_values` | Snapshot planned resource values, cũng có thể chứa dữ liệu nhạy cảm |

Với một replacement, hai thứ tự cơ bản là `["delete","create"]` và `["create","delete"]`. Không chỉ lọc equality `actions == ["delete"]`, vì như vậy **bỏ sót mọi replacement**.

### 6.3. Lệnh `jq` kiểm tra những object sẽ bị xóa

~~~bash
# In ra địa chỉ, loại, chuỗi actions và replace_paths.
jq -r '
  .resource_changes[]?
  | select(.mode == "managed")
  | select((.change.actions // []) | index("delete"))
  | [
      .address,
      .type,
      (.change.actions | join(",")),
      ((.change.replace_paths // []) | tojson)
    ]
  | @tsv
' plan.json
~~~

Đầu ra chỉ nên dùng với plan đã được xử lý trong môi trường bảo mật. **`jq -r` không tự redaction secrets**; đoạn trên có chủ đích không in `before`/`after`. Khi cần review thêm fields, chạy nội bộ và cho phép người có quyền truy cập đúng mức.

### 6.4. Fail-closed gate cho destructive actions

~~~bash
# Kịch bản shell CI minh họa. Cần jq, plan.json đã tạo.
# Nếu có BẤT KỲ managed resource action nào chứa "delete",
# dừng để security/owner review thay vì tự apply.

if jq -e '
  .resource_changes[]?
  | select(.mode == "managed")
  | select((.change.actions // []) | index("delete"))
' plan.json >/dev/null; then
  echo "BLOCKED: plan contains delete or replacement" >&2
  exit 20
fi

echo "No Terraform-managed delete action detected"
~~~

Đây chỉ là **gate bước đầu**. Nó chưa bảo vệ khỏi: update thay đổi IAM/bucket policy công khai, RDS backup bị tắt, disable encryption, network outage, tác động side effect của provider, external changes hay apply chạy ngoài CI. Production cần thêm policy theo resource class, owner approval và API constraints ở cloud.

## 7. Cần hiểu `known after apply`, drift và provider schema

`(known after apply)` nghĩa là provider chưa thể xác định một attribute trong quá trình plan — thường là ID mới, endpoint hoặc giá trị do API cấp sau khi tạo. Đây **không** phải bảo đảm attribute sẽ giữ nguyên hoặc khác. Nếu một field quan trọng cho security/network/data path còn unknown, cần thêm constraint/condition hoặc quy trình xác minh sau apply.

### 7.1. Drift phát sinh thế nào?

Ví dụ người vận hành chỉnh OSS bucket ACL trong console nhưng HCL vẫn khai báo policy cũ. Terraform refresh, phát hiện drift và plan có thể đề nghị **revert** thay đổi ngoài Terraform. Nếu đó là một hotfix để chặn public access, apply tự động có thể vô tình mở lại quyền!

Quy trình:

1. Ghi nhận **ai thay đổi gì** bằng ActionTrail/audit/issue log.
2. Chạy `terraform plan` với refresh thông thường để xem khác biệt.
3. Xác định source of truth: code, trạng thái cloud hoặc chính sách sự cố đã được duyệt.
4. Hợp nhất config đúng với trạng thái mong muốn, chạy plan lại.
5. Không dùng `-refresh=false` để “ẩn drift” khi đang xử lý một thay đổi nhạy cảm.

### 7.2. `terraform plan -refresh-only` không phải cách chữa mọi diff

`-refresh-only` nhằm **đồng bộ state với remote** mà không đề nghị đổi remote resources theo cấu hình trong chế độ đó; nó không khiến cấu hình HCL tự động đúng. Dùng để kiểm kê/đồng bộ những thay đổi ngoài Terraform đã được chấp nhận, sau đó vẫn cần plan thường để xem có tiếp tục định sửa remote không.

Không dùng refresh-only để im lặng nuốt một thay đổi nguy hiểm trong production rồi cho rằng “plan đã sạch”. Nếu HCL vẫn sai, plan thường có thể đề nghị reverse drift ở lượt sau.

### 7.3. Provider version và ForceNew

Một thuộc tính có thể là ForceNew ở provider version này nhưng update ở version khác. Đọc docs của **version đang pin** trong `.terraform.lock.hcl` và upgrade path; không chỉ dựa vào `latest`. Khi đổi major version:

- Đọc release notes và breaking changes.
- Chạy plan trong sandbox/staging trước.
- Ghi version trước/sau và mọi resource bị unexpected replace.
- Nếu change graph có replacement không chủ đích, dừng để đánh giá, **không tự thêm ignore_changes cho toàn bộ resource**.

## 8. `prevent_destroy`: chốt chặn hữu ích, không phải phép màu

Một ví dụ với **bucket lưu dữ liệu**:

~~~hcl
resource "alicloud_oss_bucket" "archive" {
  # Phải là tên OSS bucket hợp lệ và duy nhất toàn cục.
  bucket        = "company-prod-orders-unique-name"
  force_destroy = false

  lifecycle {
    prevent_destroy = true
  }
}
~~~

- `prevent_destroy = true` khiến Terraform từ chối plan/apply yêu cầu **destroy object khi resource block có lifecycle này vẫn hiện diện**. Nó có tác dụng với replacement bao gồm delete.
- `force_destroy = false` của provider OSS ngăn cơ chế tự xóa sạch object khi destroy bucket. **Không bảo vệ bucket rỗng khỏi bị xóa**, và không ngăn người có RAM quyền truy cập xóa object theo cách khác.
- Đây là **defense in depth**, không thay thế backup, versioning/retention hoặc review.

**Giới hạn rất quan trọng:** nếu xóa cả `resource` block khỏi configuration (hoặc đổi module/count mà block không còn), chính lifecycle `prevent_destroy` cũng biến mất khỏi config, nên **không còn bảo đảm ngăn Terraform hủy remote object**. Cần thêm gate ở CI dựa trên plan JSON, IAM guardrails, approval và các cơ chế protection ở Alibaba Cloud.

Đừng nghĩ thay bằng `prevent_destroy = var.protect` để bật/tắt linh hoạt: lifecycle arguments được Terraform xử lý sớm, thường yêu cầu **literal values**, không nhận expression động như các thuộc tính bình thường. Dùng module/architecture/phê duyệt để quản trị trạng thái bảo vệ.

## 9. `create_before_destroy`: có thể giảm downtime nhưng không tự migrate dữ liệu

~~~hcl
resource "alicloud_instance" "api" {
  # Các arguments ECS hợp lệ phải bổ sung theo instance type,
  # image, vSwitch, security groups và provider version.
  # Đây là trích đoạn lifecycle để giảng giải, không phải manifest chạy ngay.

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Khi provider yêu cầu replacement, lifecycle trên yêu cầu **tạo remote object mới trước khi xóa object cũ**, nếu API/quota/constraint cho phép.

**Giới hạn:**

1. Nếu name hoặc resource ID **phải unique**, tạo mới trước có thể lỗi do resource cũ vẫn giữ tên.
2. Cần đủ **quota, vCPU, IP, disk, EIP, load balancer target capacity và ngân sách** để hai resource cùng tồn tại.
3. Terraform có thể truyền quy tắc create-before-destroy tới dependencies trong graph; phải đọc **toàn bộ plan**, không chỉ một resource.
4. Chỉ tạo object mới không có nghĩa database/object data/instance runtime đã được sao chép.
5. Với RDS/OSS cùng tên hoặc có data residency, migration có thể đòi hỏi **resource mới với tên khác + replica/restore/copy + cutover**, không phải bật lifecycle là xong.
6. Trong một số resource, thao tác đổi endpoint/attachment sau đó vẫn gây downtime dù object mới tạo trước.

Đối với database quan trọng, **blue–green migration có kiểm soát** thường đáng tin hơn create-before-destroy tự động ở một resource duy nhất.

## 10. `ignore_changes` và `replace_triggered_by`: dùng đúng mục đích

### 10.1. `ignore_changes`

~~~hcl
resource "alicloud_oss_bucket" "archive" {
  bucket = "company-prod-orders-unique-name"

  lifecycle {
    prevent_destroy = true
    ignore_changes  = [tags]
  }
}
~~~

Ví dụ bỏ qua drift của `tags` khi tags được hệ inventory tập trung khác quản lý. **Không** dùng `ignore_changes = all` hay ignore `bucket`/`engine`/security-critical attributes để che sai lệch mà không giải thích ownership. Nếu một tool khác và Terraform cùng điều khiển một thuộc tính, cần xác lập **chủ sở hữu duy nhất**.

Tài liệu provider `alicloud_oss_bucket` mới khuyến nghị khi dùng **standalone sub-resources** như `alicloud_oss_bucket_policy`, `alicloud_oss_bucket_acl` hoặc `alicloud_oss_bucket_versioning` song song với bucket resource, phải quản lý `ignore_changes` đúng các inline attributes tương ứng để tránh perpetual diffs. Không vừa khai báo policy inline vừa có sub-resource riêng mà không hiểu tương tác.

`ignore_changes` ảnh hưởng việc tính plan, **không tự bảo vệ dữ liệu trong Alibaba Cloud** và không ngăn ai sửa thông số trên console.

### 10.2. `replace_triggered_by`

~~~hcl
# Pseudocode Terraform lifecycle (không phải resource hoàn chỉnh):
lifecycle {
  replace_triggered_by = [
    alicloud_instance.bootstrap_marker.id
  ]
}
~~~

Thuộc tính này chủ động tạo replacement khi đối tượng tham chiếu thay đổi; vì vậy có thể rất nguy hiểm với resource có dữ liệu. Không dùng nó cho RDS/OSS chỉ để “đảm bảo mọi thứ refresh cùng lúc”. Đọc change graph để xác định replacement do field hay dependency-triggered lifecycle.

## 11. Refactor Terraform address không phải thay cloud resource

### 11.1. Dùng `moved` cho rename trong state

Giả sử đổi label HCL của bucket:

~~~hcl
# Trước:
# resource "alicloud_oss_bucket" "old_name" { ... }

# Sau:
resource "alicloud_oss_bucket" "archive" {
  bucket = "company-prod-orders-unique-name"

  lifecycle {
    prevent_destroy = true
  }
}

moved {
  from = alicloud_oss_bucket.old_name
  to   = alicloud_oss_bucket.archive
}
~~~

Terraform sẽ ánh xạ **resource address cũ sang mới** trước khi lập plan, giữ remote bucket ID khi không có thay đổi nào khác yêu cầu replace. Cần giữ `moved` trong module đủ lâu cho các môi trường/state chưa chạy bản mới; xóa block quá sớm là breaking change đối với workspaces còn dùng địa chỉ cũ.

**Không** nhầm `moved` với đổi tên **bucket trên Alibaba Cloud**: block chỉ đổi địa chỉ quản lý trong Terraform state, **không** rename remote bucket.

### 11.2. `for_each` key ổn định hơn chỉ số `count`

~~~hcl
# Ví dụ key ổn định, tài nguyên cấu hình đầy đủ nằm trong module.
module "service" {
  source   = "./modules/ecs-service"
  for_each = {
    api    = { role = "api" }
    worker = { role = "worker" }
  }

  role = each.value.role
}
~~~

Nếu dùng `count` dựa vào list và xóa phần tử đầu, các index `[0]`, `[1]` thay đổi, có thể khiến nhiều remote objects bị lệch hoặc replacement. `for_each` dùng key ổn định tránh một loại churn nhưng **đổi key** cũng tạo đổi address. Khi refactor, dùng `moved` chính xác theo instance address.

### 11.3. Dùng `import` cho resource đã tồn tại

Nếu một OSS bucket hoặc RDS instance do console tạo sẵn nhưng Terraform state không có nó, không để Terraform tạo resource mới rồi “đụng tên”:

~~~hcl
# Chỉ minh họa việc nhận ownership, ID phải là resource thật.
import {
  to = alicloud_oss_bucket.archive
  id = "company-prod-orders-unique-name"
}
~~~

Phải có `resource "alicloud_oss_bucket" "archive"` với cấu hình tương thích và đúng provider/Region. Chạy `terraform plan` để xác nhận **import không kèm update/destroy ngoài ý muốn**, rồi apply khi được duyệt. Với RDS dùng **instance ID** theo provider docs, không phải một tên tự nghĩ. Import không copy dữ liệu: nó **đưa remote resource hiện có vào quản lý Terraform**.

### 11.4. `terraform state rm` hoặc `removed { destroy = false }`

Khi muốn Terraform **ngừng quản lý** một object mà không xóa nó, có thể dùng cơ chế bỏ khỏi state (có phê duyệt, backup state và chính sách Terraform version tương ứng). Đây không phải “cách xóa lỗi plan”:

- Nếu configuration vẫn còn resource block, plan tiếp theo có thể đề nghị tạo object mới vì state không còn ánh xạ.
- Remote object vẫn tồn tại và **có thể tiếp tục phát sinh phí**.
- Bỏ quản lý làm mất cơ chế phát hiện drift/áp policy của Terraform cho tài nguyên đó.
- Thao tác trên state phải thực hiện với locking, kiểm toán và quy trình phục hồi; không dùng trong khi pipeline khác đang apply.

Trong Terraform hỗ trợ `removed` block với `lifecycle { destroy = false }`, có thể thể hiện ý định “remove khỏi quản lý, không destroy remote” bằng cấu hình; kiểm tra phiên bản Terraform trước khi áp. Không dùng `removed` như giải pháp mặc định cho tất cả replacement.

## 12. Bảo vệ OSS bucket có dữ liệu

### 12.1. Rủi ro đặc thù của OSS

- Tên bucket là namespace dùng chung/duy nhất: đổi `bucket` gây resource replacement.
- `force_destroy = true` trong `alicloud_oss_bucket` cho phép provider **xóa các objects trong bucket** để hủy bucket; dữ liệu đó có thể không phục hồi. Với production data, **giữ false**, kết hợp `prevent_destroy`.
- OSS versioning giúp giữ phiên bản objects khi update/delete nhưng **không tương đương backup độc lập**; policies/lifecycle, quyền admin hoặc sự cố khác vẫn có thể xóa phiên bản.
- OSS Object Lock/WORM, retention, cross-region replication và backup có điều kiện hỗ trợ theo loại bucket/storage/region; chọn theo yêu cầu chứ không bật bừa.
- Bucket policy, ACL, CORS, lifecycle expiration và encryption thay đổi có thể làm **mất quyền truy cập hoặc tự động hết hạn dữ liệu** dù không có `destroy`.
- Thay bucket làm thay đổi endpoint, signed URLs, IAM resource ARNs, CDN origin và ứng dụng Java SDK.

### 12.2. Mẫu Terraform OSS có guardrail

~~~hcl
resource "alicloud_oss_bucket" "archive" {
  bucket        = "company-prod-orders-unique-name"
  force_destroy = false

  # Nếu dùng sub-resource riêng cho versioning/ACL/policy,
  # theo đúng provider docs phải tránh quản lý trùng inline settings.
  lifecycle {
    prevent_destroy = true
  }
}
~~~

Để bảo vệ dữ liệu thực, bổ sung **bucket versioning và backup/replication được phê duyệt**, policy chống xóa ngoài chủ đích, RAM least privilege, monitoring cho delete operations, đánh giá lifecycle expirations và restoration test. Quan trọng: versioning của bucket có thể được quản lý bằng resource `alicloud_oss_bucket_versioning` theo provider version tương ứng; không đồng thời quản lý cùng thuộc tính trong bucket resource mà bỏ qua khuyến nghị `ignore_changes` của provider.

### 12.3. Quy trình khi cần đổi bucket

1. **Không chấp thuận replacement tự động** của bucket production chỉ để đổi tên hoặc redundancy.
2. Tạo bucket mới tên khác trong Region/zone và storage class theo kế hoạch; bật encryption/versioning/policies trước khi copy.
3. Copy dữ liệu qua OSS tools/replication/batch job có kiểm toán, giữ metadata, content type, ACL/object policy, encryption và versioning phù hợp.
4. Kiểm tra số objects/versions, checksums/hash nếu workflow hỗ trợ và danh sách prefix quan trọng; chỉ so tổng GB là chưa đủ.
5. Cập nhật ứng dụng Java, CDN origin, signed URL logic, event triggers và IAM policies để đọc bucket mới.
6. Nếu vẫn có writes, cần **dual-write/CDC/replication hoặc freeze writes** đủ lâu để không mất dữ liệu cuối.
7. Cutover và chạy read/write tests, kiểm chứng observability, rollback pointer và RPO/RTO.
8. Giữ bucket cũ dưới bảo vệ trong thời gian retention/cutover, sau đó chỉ xóa theo **yêu cầu tiêu hủy có owner/approval và backup verification**.

**create_before_destroy không tự di chuyển một byte object nào.**

## 13. Bảo vệ RDS: database có thể xóa được khác với database phục hồi được

### 13.1. Lớp phòng vệ RDS

| Lớp | Biện pháp | Giới hạn |
|---|---|---|
| Terraform config | `prevent_destroy = true` | Mất hiệu lực nếu resource block bị xóa khỏi config |
| Alibaba Cloud RDS | `deletion_protection = true` khi engine/charge type hỗ trợ | Không bảo vệ khỏi dữ liệu bị xóa bởi SQL hoặc quyền admin |
| Provider behavior | `force_delete = false` với Prepaid khi phù hợp | Provider có semantics đặc biệt về xóa subscription instance |
| Backup | Automatic/manual backup, backup retention phù hợp | Backup không có giá trị nếu không khôi phục thử |
| DR | Read replica, cross-region backup/replication, DTS theo workload | Khác nhau về RPO/RTO, không tự đồng bộ mọi external side effect |
| Permissions | RAM least privilege, DB roles, approval | Người có quyền admin vẫn có thể làm hỏng dữ liệu |
| Observability | RDS audit, slow query, CloudMonitor/ARMS alerts | Chỉ phát hiện, không tự ngăn mất dữ liệu |

### 13.2. Ví dụ lifecycle và cloud-side deletion protection

~~~hcl
# Trích đoạn resource, phải bổ sung engine version, instance type,
# storage, VPC/vSwitch, security rules... theo provider/Region thực.
resource "alicloud_db_instance" "orders" {
  engine                = "MySQL"
  engine_version        = "8.0"
  instance_charge_type  = "Postpaid"
  deletion_protection   = true
  force_delete          = false

  lifecycle {
    prevent_destroy = true
  }
}
~~~

**Đây là trích đoạn minh họa bảo vệ, không phải cấu hình provision hoàn chỉnh.** `deletion_protection` trong provider hiện được mô tả có hiệu lực cho **Postpaid/Serverless** và các engine được liệt kê (MySQL, PostgreSQL, MariaDB, MSSQL); không áp mặc định cho mọi phiên bản/edition hoặc Prepaid. `force_delete` liên quan đường xóa **Prepaid** trong provider, không phải cờ backup.

Theo tài liệu provider mới, hủy `alicloud_db_instance` dạng **Prepaid/Subscription** có semantics riêng: mặc định Terraform không hủy được như Postpaid; việc loại resource khỏi config có thể khiến nó **bị bỏ khỏi state nhưng remote instance còn tồn tại**. Muốn hủy có thể cần `force_delete = true` dẫn đến **chuyển Prepaid sang Postpaid và thanh toán phần subscription còn lại trước khi xóa**, tùy version/provider. Tuyệt đối không bật `force_delete` để giải quyết đơn giản lỗi plan nếu chưa xem hậu quả **mất dữ liệu và billing**.

### 13.3. ForceNew engine và chiến lược migration

`engine` của `alicloud_db_instance` là ForceNew. Chuyển MySQL → PostgreSQL không thể dựa vào HCL đổi `engine` rồi apply và chờ dữ liệu tự chuyển. Cần:

- Thiết kế schema mapping, kiểu dữ liệu, indexes, stored procedures, character sets/time zones.
- Tạo **RDS mới** và cơ chế migration phù hợp (DTS/ETL/backup export/restore theo hỗ trợ), thử rehearsal.
- Đo lag và khả năng giữ consistency cho writes, chọn cutover/freeze window.
- Xác minh account/privileges, TLS/CA, app JDBC URL, Hikari, OSS hooks, queue consumers.
- Chạy consistency checks và smoke/load tests.
- Giữ RDS cũ read-only/protected theo plan rollback; tiêu hủy sau thời hạn và approvals.

Khi cần thay instance class/storage, dù provider có thể hỗ trợ update tại chỗ, tài liệu RDS cảnh báo thao tác resize/migration có thể kéo dài và ảnh hưởng kết nối. **In-place không bảo đảm zero downtime.**

## 14. ECS, EIP và data disk: tách stateless compute khỏi stateful storage

Trong hệ thống Java, OS image, application jar/container và host có thể **thay thế được**, còn dữ liệu phải tồn tại độc lập:

- Không lưu dữ liệu nghiệp vụ quan trọng chỉ trên **system disk** hoặc instance local temporary disk nếu kiến trúc yêu cầu persist.
- Đặt dữ liệu trong RDS/OSS hoặc **separate cloud data disk** phù hợp, có snapshots/backups.
- Với `alicloud_ecs_disk` (thay cho resource `alicloud_disk` đã deprecated), kiểm tra **`delete_with_instance`**, disk category, zone và attachment semantics của provider trước khi rebuild ECS.
- Đảm bảo disk không thể gắn đồng thời theo cách gây corruption; mount, filesystem UUID và application stop/read-only phải có trình tự.
- Snapshot ECS disk có consistency khác nhau: snapshot crash-consistent không mặc nhiên application-consistent với đang ghi database; phối hợp quiesce/application checkpoint khi cần.
- EIP/DNS/private IP/backend server group có thể đổi khi instance replace; hãy thiết kế **stable entrypoint (ALB/DNS/service discovery)** thay vì IP ECS cố định.

### 14.1. Thay ECS API an toàn khác thay ECS chứa dữ liệu

**Stateless API worker**: có thể dùng create-before-destroy/rolling Deployment nếu còn quota, load balancer registration, draining và health checks phù hợp; nhưng cần kiểm tra stateful caches/sessions.

**Stateful workload**: cần backup, snapshot, disk migration và application shutdown; không dựa vào `create_before_destroy` để mang disk/data tới instance mới. Nếu app kết nối OSS/RDS qua IAM/RAM role, xem role/instance profile có đúng sau khi tạo instance mới.

## 15. ACK, PersistentVolume và StatefulSet: rủi ro khi đổi storage

Các tài nguyên ACK/Kubernetes có stateful data: PersistentVolume (PV), PersistentVolumeClaim (PVC), StatefulSet, volume snapshots, storage classes và cloud disks. Một thay đổi Terraform/Helm/YAML có thể tạo lại PVC hoặc đổi claim identity, khiến volume dữ liệu cũ không được mount hoặc bị xóa theo **reclaimPolicy**.

Cần kiểm tra:

1. StorageClass và volume provisioner của ACK; khả năng hỗ trợ snapshot/expand/migrate.
2. **`reclaimPolicy: Delete` vs `Retain`** của PV — tác động của xóa PVC khác nhau.
3. PVC namespace/name, accessMode, topology/zone, disk ID, size và mount paths.
4. StatefulSet identity/ordinal, headless service, ordered rollout và quiesce strategy.
5. Backup ứng dụng/DB/PVC, không chỉ snapshot block storage không nhất quán.
6. Giữ bản backup và PV cũ đủ thời hạn sau migration.
7. Giới hạn RAM/Kubernetes RBAC cho người có thể delete PVC/PV/StorageClass.

Một volume có `Retain` không tự được mount lại vào Pod sau refactor và không xóa mọi rủi ro; dữ liệu vẫn cần cơ chế import/rebind đúng và backup đã được test. Không apply các thay đổi PVC có delete/replacement trong production chỉ vì UI báo “1 resource replaced”.

## 16. Backup, RPO, RTO và bằng chứng khôi phục

Trước mọi delete/replacement với tài nguyên có dữ liệu, hỏi:

| Câu hỏi | Bằng chứng mong đợi |
|---|---|
| **Có backup không?** | Backup/snapshot ID, storage location, timestamp, status thành công |
| **Backup đầy đủ không?** | Bao gồm DB records, OSS objects/versions, encryption keys/metadata, configs và dependencies |
| **Backup còn truy cập được không?** | KMS/RAM permissions, account/Region, retention và immutability |
| **Khôi phục mất bao lâu?** | RTO mục tiêu và kết quả diễn tập restore gần nhất |
| **Có thể mất bao nhiêu dữ liệu?** | RPO mục tiêu và replication lag/cutover strategy |
| **Ứng dụng có dùng lại được không?** | Health checks, schema version, IAM, endpoints, integrations, end-to-end business tests |
| **Rollback có an toàn không?** | Có điểm quay lại, dữ liệu mới tạo sau cutover xử lý ra sao, khi nào không thể rollback đơn giản |
| **Ai phê duyệt?** | Owner dữ liệu, on-call/SRE, security và change ticket |

Đặt `prevent_destroy` không tạo backup; bật RDS automatic backup mà không thực hiện **restore drill** cũng không chứng minh đáp ứng RTO. Với dữ liệu tài chính/đơn hàng, **consistency giữa RDS, OSS và message/event stream** có thể quan trọng hơn restore một tài nguyên độc lập.

### 16.1. PITR và log replication

Nếu RDS có **point-in-time recovery (PITR)**/binlog/backup liên quan, xác minh engine/edition/retention và recovery window có thể khôi phục tại thời điểm cần. Không suy ra mọi phiên bản RDS hỗ trợ cùng recovery granularity. Với OSS, object versions và replication cũng có độ trễ/retention khác nhau; phải ghi lại giới hạn phục hồi trong kế hoạch.

## 17. Replacement có chủ đích: thiết kế blue–green migration

~~~mermaid
flowchart TD
    S["Current production: Blue RDS/OSS/ECS"] --> B["Verified backup + rollback point"]
    B --> N["Create Green resource mới"]
    N --> COPY["Migrate/copy/replicate dữ liệu"]
    COPY --> VERIFY["Integrity + security + perf check"]
    VERIFY --> FREEZE["Quiesce writes / close delta"]
    FREEZE --> SWITCH["Switch app config/DNS/traffic"]
    SWITCH --> OBS["Monitor error, latency, consistency"]
    OBS --> DEC{"Go/No-Go"}
    DEC -->|"Go"| HOLD["Giữ Blue protected trong retention"]
    DEC -->|"Rollback"| REVERT["Khôi phục traffic và đối soát writes"]
    HOLD --> DELETE["Sunset Blue sau approval độc lập"]
~~~

Đây là **quy trình nghiệp vụ**, không phải việc Terraform tự thực hiện toàn bộ. Terraform có thể tạo hạ tầng Green và cập nhật references, nhưng **copy database/OSS objects, CDC, quiesce, consistency checks, rollback dữ liệu** thường cần runbook/pipeline và công cụ chuyên dụng (RDS/DTS/OSS batch/SDK).

### 17.1. Các điểm không thể bỏ qua

- Dùng resource mới có **ID/name khác** khi Cloud yêu cầu unique; tránh thử tạo cùng một OSS bucket name.
- Nếu dữ liệu ghi liên tục, snapshot ban đầu sẽ **lỗi thời** trước cutover; cần delta synchronization hoặc maintenance freeze.
- Read replicas có replication lag; không coi replica là backup độc lập hay xác nhận mọi writes đã tới replica.
- Khi đổi RDS endpoint, ứng dụng Java có connection pools và DNS caching; cần restart/drain/reload phù hợp.
- Event consumers/async jobs có thể tiếp tục ghi vào Blue sau cutover; phải xử lý từng nguồn write.
- Rollback sau khi đã ghi dữ liệu mới vào Green có thể cần **reverse migration hoặc reconciliation**, không chỉ quay DNS.
- Sau khi giữ Blue cho rollback, phải giới hạn quyền/chi phí và có ngày sunset rõ.

## 18. Pipeline CI/CD an toàn: plan, guardrails, approval, apply

Một quy trình Terraform có thể gồm:

~~~mermaid
flowchart LR
    PR["Pull request"] --> STATIC["fmt/validate/lint/secret scan"]
    STATIC --> PLAN["terraform plan -out=tfplan"]
    PLAN --> JSON["terraform show -json"]
    JSON --> POLICY["Policy gate: deletes/replacements/data protection"]
    POLICY -->|"Blocked"| REJECT["Sửa code/migration"]
    POLICY -->|"Allowed"| REVIEW["Owner + SRE approval"]
    REVIEW --> APPLY["terraform apply tfplan"]
    APPLY --> POST["Post-apply verification + drift monitor"]
    POST --> AUDIT["Audit + inventory + backup evidence"]
~~~

### 18.1. Những gate tối thiểu

| Gate | Kiểm tra | Kết quả khi vi phạm |
|---|---|---|
| Context | Account/Region/workspace/provider version đúng | Fail |
| Policy | Không có unmanaged delete/replacement ngoài change ticket | Fail |
| Data resource | OSS/RDS/data disk/PVC không bị hủy mà thiếu approval/backup | Fail |
| Security | Không mở public SG/OSS bucket policy ngoài policy | Fail |
| Cost/quota | Resource mới, sizing, peak overlap nằm trong budget | Fail/manual approval |
| Change window | RDS resize/switchover/migration có lịch | Manual approval |
| Snapshot/restore | Có verified backup và restore drill với data resource | Manual approval |
| Secrets | `tfplan`/state storage encrypted, access controlled, TTL | Fail |
| Ownership | Resource và migration có owner, rollback | Fail |
| Observability | Monitoring, health checks, alert và test plan | Manual approval |

### 18.2. Apply đúng plan đã duyệt

~~~bash
# Sau kiểm tra và approve đúng artifact tfplan đã tạo:
terraform apply -input=false tfplan

# Chỉ sau khi hoàn tất mới lập plan mới để đối chiếu drift:
terraform plan -input=false
~~~

`terraform apply tfplan` dùng **saved plan** đã tạo, tránh việc bước apply tự lập một plan khác không được xem xét. Tuy nhiên, nếu state thay đổi giữa lúc plan/apply, Terraform có thể từ chối saved plan vì stale; automation nên tạo plan mới để review **lại**, không ép bỏ kiểm tra. Cần giữ **state locking** và cấm deploy song song cùng workspace.

Không dùng `terraform apply -auto-approve` chạy trực tiếp trên merge nếu chưa có policy gate và kiểm soát quyền; không cho PR từ nguồn không tin cậy truy cập credentials của production khi chạy plan.

### 18.3. Plan file và state là secrets

`terraform show -json tfplan` có thể chứa dữ liệu **sensitive ở mức raw**, kể cả UI Terraform che trong terminal. Vận hành:

- Lưu backend state hỗ trợ locking/phiên bản/permission và encryption.
- Chỉ pipeline role có quyền cần thiết; không dùng AccessKey admin trong repo.
- Saved plan artifact chỉ chuyển giữa các job được phép trong cùng trust boundary; encrypted at rest và TTL ngắn.
- Redact review summary để chỉ in address, actions, replace_paths và fields phi nhạy cảm.
- Không upload plan.json/state/tfplan lên issue, Slack, public CI logs hoặc hệ thống AI không được cấp quyền.
- Kiểm tra cả output variables vì có thể vô tình chứa password/token.
- Đưa thay đổi provider/lockfile vào PR riêng khi có thể, review drift từ upgrade.

## 19. Policy-as-code cho dữ liệu: đừng chỉ lọc theo tên resource

Một filter JSON “mọi `alicloud_db_instance` phải không bị delete” là điểm bắt đầu. Tuy nhiên hệ thống thực còn nhiều data resources:

- `alicloud_db_instance`, databases/accounts, proxies/read replicas.
- `alicloud_oss_bucket`, bucket versioning/policy/lifecycle và object replication.
- `alicloud_ecs_disk` và disk attachment, ECS image/snapshot, file systems.
- ACK PVC/PV, StatefulSet volume claims, NAS/OSSFS.
- Redis/Tair/ClickHouse hoặc message service có persistent state.
- KMS keys/secrets liên quan tới **khả năng giải mã backup**.
- Security group/network resources mà xóa sẽ cắt đường tới data resources.

Nên đặt **classification tags** như `data_classification=critical`, `environment=prod`, `owner=team-data`, nhưng **không tin tags là nguồn duy nhất**: người làm thay đổi có thể xóa tags ngay trong plan. Gate nên kết hợp **resource types, module paths, metadata inventory độc lập và cloud-side classification**.

### 19.1. Quyết định theo mức rủi ro

| Loại thay đổi | Sandbox | Production |
|---|---|---|
| Create stateless ECS worker | Có thể auto sau policy | Approval theo nhóm và quota |
| Update tags | Có thể tự động | Kiểm tra compliance/tags ownership |
| ECS replacement stateless | Test rollout | SRE/owner review và canary |
| RDS update class/storage | Benchmark + backup | DBA/SRE approval, change window và rollback |
| OSS bucket replacement | Chặn, đòi migration | **Block tự động**, chỉ migration có duyệt |
| RDS engine replacement | Chặn | **Block tự động**, yêu cầu data migration runbook |
| Disk/PVC deletion | Chặn mặc định | **Block**, yêu cầu backup+approval+retention |
| Change force_destroy/force_delete | Chặn và cảnh báo | **Critical deny** trừ quy trình tiêu hủy riêng |
| Remove prevent_destroy/deletion_protection | Chặn theo policy | Critical review; có thể là dấu hiệu lách guardrail |
| IAM/OSS policy public exposure | Security review | Security policy must pass, không phụ thuộc destroy action |

**Giới hạn:** Policy-as-code có thể không nhận biết mọi side effect của API; con người vẫn phải review attributes và hậu quả dự kiến, đặc biệt với RDS/OSS.

## 20. Runbook khi plan có replacement bất ngờ

1. **Dừng pipeline** và lưu plan digest/metadata có kiểm soát; không apply thử để “xem sao”.
2. Xác nhận đúng **backend, workspace, Alibaba Cloud account, Region và provider version**.
3. Tra remote resource ID trong state/plan; đối chiếu cloud console và data inventory (không sửa thủ công lúc chưa hiểu).
4. Lọc `change.actions` và `replace_paths`, kiểm tra `# forces replacement`, `action_reason`.
5. So sánh commit diff, modules, variable values, `for_each`/`count` keys, provider lockfile.
6. Xem drift ngoài Terraform, các lần manual change và quyền của operator.
7. Hỏi: có cần `moved` cho rename? Có cần `import` cho remote đã tồn tại?
8. Nếu replacement thực sự bắt buộc, yêu cầu **backup, migration/blue–green, cost/quota, owner approval và downtime window**.
9. Tạo plan mới sau khi chỉnh HCL; chạy policy gate và review lại **toàn bộ changed resources**.
10. Chỉ apply saved plan đã được duyệt; giám sát post-apply, xác minh RDS/OSS/API health, reconciliation.
11. Nếu lỗi, rollback theo runbook; không xóa Blue trong lúc chưa chứng minh dữ liệu mới nhất đã có.
12. Ghi RCA nếu replacement xuất phát từ module/provider upgrade gây unintended impact.

### 20.1. Các câu hỏi chẩn đoán hữu ích

- Đây là **một remote object hiện có** hay Terraform address đang bị đổi do refactor?
- Resource chứa **dữ liệu độc nhất** hay có thể build lại từ artifact?
- Plan xóa resource trước hay tạo mới trước?
- Có **unknown attributes** ảnh hưởng endpoint/security/quota không?
- RDS/OSS backup có thể restore vào account/Region đúng chính sách không?
- Có client/consumer nào vẫn viết vào object cũ khi cutover?
- Cloud-side deletion protection đang bật và được ai quản trị?
- Trong trường hợp apply thất bại giữa chừng, resources có thể ở trạng thái **partially updated** nào?

## 21. Các lỗi phổ biến khiến mất dữ liệu khi dùng IaC

1. **Chỉ xem tổng Plan add/change/destroy**, không đọc resource address.
2. **Bỏ qua `-/+` vì tưởng Terraform tự copy dữ liệu.**
3. **Cho rằng create-before-destroy tự tạo Blue–Green migration.**
4. **Đổi OSS bucket name như đổi alias/DNS** dù `bucket` là ForceNew.
5. **Dùng `force_destroy=true` cho OSS production để “cleanup cho nhanh”.**
6. **Bật `force_delete=true` trên RDS subscription mà không xem billing và tác động dữ liệu.**
7. **Tin tuyệt đối `prevent_destroy` khi resource block có thể bị xóa khỏi config.**
8. **Không có provider lockfile và upgrade âm thầm**, dẫn tới plan drift.
9. **Rename Terraform resource label mà không có `moved`**, Terraform hiểu là delete/create.
10. **Dùng `terraform state rm` để xóa lỗi plan** mà không nhận ra remote vẫn tồn tại và sẽ mất quản lý.
11. **Dùng `-refresh=false` để che thay đổi ngoài Terraform**, dẫn tới config áp lại sai.
12. **Dùng `ignore_changes=all` cho critical resources** khiến mất khả năng phát hiện drift.
13. **Lưu state/plan.json ở artifact public**, làm lộ mật khẩu, endpoints hoặc token.
14. **Không khóa state**, hai pipeline apply song song lên cùng workspace.
15. **Nhầm snapshot với backup có thể khôi phục hoàn toàn**, không có restore drill.
16. **Xóa PVC khi reclaimPolicy=Delete** mà không kiểm tra disk/storage behavior.
17. **Xóa Blue ngay khi Green tạo xong**, trước khi copy delta/cutover và xác nhận traffic.
18. **Quay DNS về Blue khi Green đã nhận writes** mà không đối soát dữ liệu.
19. **Để IAM của CI quá rộng**, một lỗi HCL có thể xóa mọi data resources.
20. **Chỉ test application response** mà không xác minh object versions, DB row counts và business invariants.
21. **Không tính chi phí overlap Blue–Green**, gây thiếu quota hoặc vượt budget.
22. **Không ghi lại object ID và owner**, khiến không biết resource nào có thể xóa sau migration.

## 22. Bài thực hành: đọc và chặn kế hoạch phá hủy trong Alibaba Cloud

**Bối cảnh:** nhóm Java có một API chạy ECS/ACK và một OSS bucket `orders-docs-sandbox` để lưu hóa đơn; database RDS MySQL dùng cho đơn hàng. Bài làm với **sandbox riêng**, dữ liệu giả và role hạn chế. Tuyệt đối không dùng production bucket/RDS cho thử nghiệm replacement.

### Phần A — Baseline

1. Tạo Terraform workspace riêng, cấu hình provider Alibaba Cloud Region/account sandbox bằng identity có quyền tối thiểu.
2. Tạo OSS bucket test với `force_destroy=false`, `prevent_destroy=true`, có thể bật versioning theo provider docs.
3. Có RDS sandbox hoặc một “mock resource” để thảo luận dữ liệu nhạy cảm; không bắt buộc provision RDS thật nếu không được cấp quota/chi phí.
4. Chạy `terraform init`, `validate` và `plan -out=tfplan`; xem output và remote IDs.
5. Tạo 3–5 object dữ liệu giả trong bucket để quan sát lifecycle mà không dùng dữ liệu thật.

### Phần B — Tạo replacement có chủ đích trong plan

1. Đổi `bucket` từ tên sandbox cũ sang tên sandbox mới trong HCL.
2. Chạy plan, tìm `-/+` và `# forces replacement`.
3. Kiểm tra `prevent_destroy` có khiến Terraform báo lỗi khi lên kế hoạch hủy hay không.
4. **Không xóa guardrail chỉ để hoàn thành bài lab.** Tạo một sandbox khác không chứa dữ liệu hoặc kiểm tra qua code sample offline nếu muốn xem replacement mechanics.
5. Lưu một bản JSON/snapshot review chỉ gồm resource address, actions, replace_paths — không in các sensitive values.

### Phần C — Refactor không phá hủy

1. Giữ nguyên remote bucket name.
2. Đổi label Terraform `alicloud_oss_bucket.old` sang `alicloud_oss_bucket.archive`.
3. Thêm `moved` block, chạy plan và xác nhận **không có delete/create của remote bucket** chỉ vì rename HCL.
4. Giải thích khác nhau giữa đổi **label** và đổi **`bucket`** thật.

### Phần D — CI gate và migration simulation

1. Tạo saved plan và plan JSON trong secret-protected workspace.
2. Chạy `jq` lọc bất kỳ `change.actions` chứa `delete`; pipeline **fail-closed** khi phát hiện replacement/destroy.
3. Thử resource stateless ECS thay đổi: phân loại có thể dùng rolling/canary sau review.
4. Lập **runbook giả lập** cho OSS bucket migration và RDS engine migration: backup/restore, copy/CDC, read-write verification, cutover, rollback, retention.
5. Tính peak cost/quota của 2 resource đồng thời và thời gian giữ Blue.
6. Dọn sandbox bằng quy trình riêng có chứng từ, kiểm tra chỉ xóa data **giả** đã được phê duyệt.

### Phần E — Bài nộp

Cung cấp:

- Một output plan đã **redact secrets**, liệt kê resource addresses/action/type.
- Bảng chỉ rõ resource nào in-place, replace hoặc destroy và lý do.
- Ảnh chụp/mô tả rule bảo vệ Terraform và cloud-side deletion protection phù hợp.
- Một ví dụ `moved` ngăn replacement không cần thiết.
- Một `jq`/policy rule chặn destructive actions.
- Runbook backup/restore/cutover/rollback và report RPO/RTO.
- Bằng chứng post-change verification, cleanup sandbox và ước tính chi phí.

**Tiêu chí đạt:** không có resource dữ liệu production bị xóa, mọi replacement được nhận diện trước apply, không dùng plan thô làm public artifact, và người học giải thích được giới hạn của các guardrails.

## 23. Ma trận kiểm thử kỹ thuật

| Test ID | Trường hợp | Kết quả phải thấy |
|---|---|---|
| P01 | Terraform config hợp lệ nhưng không đổi gì | Plan no-op, exit 0 với detailed exitcode |
| P02 | Thay tag bình thường | `~ update` hoặc behavior theo provider/version |
| P03 | Đổi `alicloud_oss_bucket.bucket` | `replace`/`ForceNew` |
| P04 | Đổi `alicloud_db_instance.engine` | ForceNew và yêu cầu migration |
| P05 | OSS có `prevent_destroy` và kế hoạch delete | Terraform từ chối destroy theo lifecycle |
| P06 | Xóa cả resource block có prevent_destroy | Guardrail có thể không còn; CI gate phải chặn |
| P07 | `force_destroy=true` xuất hiện trong plan | Critical policy violation/approval |
| P08 | RDS `deletion_protection=true` trên loại hỗ trợ | Cloud-side bảo vệ xóa theo semantics sản phẩm |
| P09 | RDS `force_delete=true` với Prepaid | Critical billing/data review, không auto-apply |
| P10 | `create_before_destroy=true` với tên unique | Kiểm tra collision/quota, không coi an toàn mặc định |
| P11 | Thêm `moved` khi rename Terraform label | Remote object giữ ID, không delete/create ngoài ý muốn |
| P12 | Rename label không có `moved` | Plan có thể đề nghị delete/create |
| P13 | Import bucket/RDS có sẵn | Nhận vào state, không tự tạo/xóa |
| P14 | Bỏ state nhưng HCL vẫn có resource | Plan mới có thể đề nghị create |
| P15 | Provider upgrade | Kiểm tra unexpected replace và diff |
| P16 | Drift do console | Refresh/plan phát hiện và review, không áp ngược hotfix bừa |
| P17 | `terraform plan -refresh-only` | Không thay remote trong mode này, vẫn cần reconciliation HCL |
| P18 | CI JSON có `["delete","create"]` | Gate phát hiện delete, chặn tự động |
| P19 | CI JSON có `["create","delete"]` | Gate vẫn phát hiện delete, không chỉ exact match |
| P20 | CI JSON có `["update"]` thay security policy | Additional security policy kiểm tra, không chỉ delete filter |
| P21 | Saved plan bị thay state trước apply | Stale plan bị từ chối hoặc phải re-plan/review |
| P22 | Object data copy OSS thiếu metadata | Verification fail, chưa cutover |
| P23 | RDS replication lag chưa về ngưỡng | Chưa cutover Green |
| P24 | Blue–Green nhận writes mới sau cutover | Rollback cần reconciliation, không chỉ đổi DNS |
| P25 | PVC/PV `reclaimPolicy=Delete` | Data risk gate cảnh báo |
| P26 | State/plan artifact public | Security gate fail |
| P27 | Backup có nhưng restore drill thất bại | Không được chấp thuận destructive migration |
| P28 | Thêm Region/instance sau thay đổi | Kiểm tra quota và billing overlap |
| P29 | Apply chạy song song cùng workspace | State lock/CI concurrency control ngăn xung đột |
| P30 | Cleanup sandbox | Chỉ xóa đúng resources và dữ liệu giả đã xác minh |

## 24. Checklist trước khi duyệt `terraform apply`

- [ ] Đã xác nhận Alibaba Cloud account, Region, workspace và provider version.
- [ ] Đã có change ticket/owner cho mọi resource trong plan.
- [ ] Đã đọc **tất cả** `delete`/`replace`, không chỉ tổng plan.
- [ ] Đã kiểm tra `replace_paths`, `action_reason` và các giá trị `after_unknown` quan trọng.
- [ ] Đã phân loại stateful/stateless và dữ liệu/khả năng khôi phục của từng resource.
- [ ] Đã xem dependencies, attachment, DNS, IAM, RDS/OSS endpoints và tác động tới ứng dụng Java.
- [ ] Với RDS/OSS/disk/PVC, `prevent_destroy` và cloud-side protection được cấu hình phù hợp.
- [ ] Không có `force_destroy=true`/`force_delete=true` ngoài quy trình tiêu hủy đã duyệt.
- [ ] Có backup/snapshot/replication, verified restore, RPO/RTO và owner.
- [ ] Thay RDS engine, OSS bucket name hay PVC không dùng apply replacement trực tiếp khi chưa migration.
- [ ] Refactor module/address dùng `moved`; import resources đã tồn tại thay vì create ngoài ý muốn.
- [ ] Đã xem drift/prod console changes và provider upgrade impact.
- [ ] Có CI policy gate cho destructive/security-critical changes, và manual approval.
- [ ] Có quota/budget cho giai đoạn create-before-destroy hoặc Blue–Green.
- [ ] Đã giới hạn IAM của pipeline, bảo vệ secrets/state/saved plan và khóa concurrency.
- [ ] Có canary, health checks, monitoring và rollback/cutover strategy.
- [ ] Apply **đúng saved plan đã duyệt**, không tự động tạo plan khác trong job apply.
- [ ] Sau apply có verification, audit và cập nhật inventory/backup/retention.

## 25. Câu hỏi tự kiểm tra

1. State file khác backup RDS/OSS ở điểm nào?
2. Ký hiệu `-/+` khác `+/-` về thứ tự và rủi ro?
3. Vì sao `Plan: 1 to add, 0 to change, 1 to destroy` không đồng nghĩa thay đổi nhỏ?
4. `# forces replacement` và `change.replace_paths` giúp xác định điều gì?
5. Khi `actions=["create","delete"]`, CI filter `actions==["delete"]` có bắt được không?
6. Vì sao thay bucket name không phải rename in-place của OSS?
7. Nếu `force_destroy=false`, có bảo vệ được bucket rỗng khỏi xóa không?
8. `prevent_destroy` bảo vệ trong trường hợp resource block bị xóa khỏi config không?
9. `create_before_destroy` có tự copy dữ liệu RDS/OSS không?
10. Đổi label HCL và đổi remote resource name khác nhau ra sao?
11. Khi nào dùng `moved`, khi nào dùng `import`?
12. Vì sao dùng `terraform state rm` để “chữa plan đỏ” có thể tạo resource mồ côi?
13. `deletion_protection` RDS áp cho charge type/engine nào theo tài liệu provider?
14. `force_delete=true` với subscription RDS có thể tác động đến billing như thế nào?
15. Vì sao `refresh-only` không làm HCL tự đúng?
16. `ignore_changes` có thể gây hậu quả bảo mật gì khi cấu hình quá rộng?
17. Với ECS system disk, điều gì cần kiểm tra trước khi replacement?
18. ReclaimPolicy của Kubernetes PV ảnh hưởng điều gì?
19. RPO/RTO và restore drill liên quan gì tới approval delete?
20. Vì sao chỉ lưu plan.json vào GitHub artifact public là rủi ro?
21. Khi nào cần dual-write/CDC khi chuyển DB/OSS sang tài nguyên mới?
22. Sau cutover, rollback có thể cần reconciliation vì sao?
23. Nếu provider update là in-place, vì sao vẫn cần kiểm thử downtime?
24. Một CI gate chỉ chặn delete có đủ để ngăn public OSS bucket không?
25. Trước khi xóa Blue RDS/OSS, cần có bằng chứng gì để đảm bảo dữ liệu không mất?

## 26. Tài liệu tham khảo chính thức

Tài liệu được sử dụng theo Terraform CLI/Provider Alibaba Cloud hiện hành; **luôn đối chiếu version pin** trong lockfile và sản phẩm/Region/edition thật.

### Terraform plan, state, lifecycle

- [HashiCorp — terraform plan command](https://developer.hashicorp.com/terraform/cli/commands/plan) — ý nghĩa ký hiệu plan, `-detailed-exitcode`, `-refresh-only`, `-replace`, saved plans và limitations.
- [HashiCorp — terraform show command](https://developer.hashicorp.com/terraform/cli/commands/show) — xem plan/state ở dạng người đọc hoặc JSON và rủi ro sensitive values.
- [HashiCorp — Terraform JSON output format](https://developer.hashicorp.com/terraform/internals/json-format) — `resource_changes`, `actions`, `replace_paths`, `after_unknown`, sensitive flags.
- [HashiCorp — Lifecycle meta-argument](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle) — `prevent_destroy`, `create_before_destroy`, `ignore_changes`, `replace_triggered_by`.
- [HashiCorp — Resource block reference](https://developer.hashicorp.com/terraform/language/block/resource) — lifecycle protection và trường hợp bị loại resource config.
- [HashiCorp — Refactor modules with moved](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring) — đổi address mà giữ remote object.
- [HashiCorp — Import block reference](https://developer.hashicorp.com/terraform/language/block/import) — import remote resource đã tồn tại vào state.
- [HashiCorp — Import resource tutorial](https://developer.hashicorp.com/terraform/language/import/single-resource) — import plan/apply, cấu hình HCL tương ứng.
- [HashiCorp — Remove resource from state](https://developer.hashicorp.com/terraform/language/state/remove) — bỏ quản lý mà không tự hủy remote object theo workflow hỗ trợ.
- [HashiCorp — Terraform state locking](https://developer.hashicorp.com/terraform/language/state/locking) — concurrency và chống state corruption.

### Alibaba Cloud Terraform và bảo vệ dữ liệu

- [Terraform Registry — alicloud_oss_bucket](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/oss_bucket) — `bucket` ForceNew, `force_destroy`, versioning, redundancy và standalone sub-resources.
- [Terraform Registry — alicloud_db_instance](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/db_instance) — `engine` ForceNew, `deletion_protection`, `force_delete` và điều kiện Prepaid/Postpaid.
- [Terraform Registry — alicloud_instance](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/instance) — ECS resource, thuộc tính và replace behavior theo version.
- [Terraform Registry — alicloud_ecs_disk](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/ecs_disk) — cloud disk lifecycle, phiên bản thay thế `alicloud_disk` cũ.
- [Terraform Registry — alicloud_ecs_disk_attachment](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/ecs_disk_attachment) — attachment và `delete_with_instance`.
- [Alibaba Cloud RDS — Backup and recovery](https://www.alibabacloud.com/help/en/rds/) — retention, restore, migration và change impacts theo engine.
- [Alibaba Cloud OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/versioning-overview) — quản lý versions và phục hồi object theo policy.
- [Alibaba Cloud OSS — Object Lock](https://www.alibabacloud.com/help/en/oss/user-guide/overview-37) — retention/WORM khi hỗ trợ.
- [Alibaba Cloud ECS — Snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-4) — snapshot disk và phục hồi.
- [Alibaba Cloud ACK — Persistent storage](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-disk-volumes) — disk/PV/PVC và storage class lifecycle.
- [Alibaba Cloud Resource Orchestration Service](https://www.alibabacloud.com/help/en/ros/) — khái niệm quản lý IaC trong dịch vụ native, không đồng nhất semantics với Terraform.

**Ghi nhớ:** plan là **đề xuất thay đổi hạ tầng**, không phải bằng chứng thay đổi an toàn. Với tài nguyên có dữ liệu, hãy nhận diện `delete/replacement`, kiểm tra nguyên nhân và dependency, dùng **nhiều lớp bảo vệ**, chỉ thực hiện migration có **verified backup + cutover/rollback**, phê duyệt theo policy và kiểm tra dữ liệu ứng dụng sau apply.
