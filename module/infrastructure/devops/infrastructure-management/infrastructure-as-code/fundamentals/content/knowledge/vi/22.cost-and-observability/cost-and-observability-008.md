# Liên kết phiên bản mã với thay đổi hạ tầng để điều tra

Khi một dịch vụ chậm đi, chi phí cloud tăng đột ngột hoặc một tài nguyên biến mất, nhóm vận hành cần biết thay đổi nào đã xảy ra, ai hoặc pipeline nào thực hiện, mã nguồn nào tạo ra thay đổi và tác động bắt đầu từ thời điểm nào. Nếu log ứng dụng, cloud audit log, Terraform plan, lịch sử Git và dữ liệu chi phí không thể liên kết với nhau, việc điều tra dễ biến thành suy đoán.

Với Infrastructure as Code (IaC), mỗi lần triển khai nên có một định danh thay đổi xuyên suốt. Định danh đó liên kết repository và commit, phiên bản module/provider, plan đã review, môi trường đích, pipeline run, danh tính thực thi và kết quả apply. Hạ tầng, telemetry và dữ liệu chi phí cần mang đủ metadata để lần ngược về lần triển khai liên quan.

Mục tiêu không phải gắn mọi thông tin vào mọi log hoặc mọi resource. Cần chọn một tập metadata ổn định, có chủ sở hữu và có thể tra cứu; sau đó liên kết các hệ thống bằng ID và mốc thời gian. Cách này hỗ trợ điều tra sự cố, xác định nguồn gốc cấu hình, phân bổ chi phí và đánh giá tác động của một thay đổi.

## Vì sao cần liên kết mã nguồn với thay đổi hạ tầng?

Một thay đổi IaC có thể tác động đồng thời đến nhiều lớp:

- **Mã nguồn:** commit, pull request, module và phiên bản provider.
- **Kế hoạch:** tài nguyên được tạo, cập nhật, thay thế hoặc hủy trong plan.
- **Thực thi:** pipeline run, danh tính, môi trường, account/project và thời điểm apply.
- **Hạ tầng:** resource ID, tag, cấu hình thực tế và sự kiện API của cloud.
- **Quan sát:** log, metric, trace, deployment marker và cảnh báo.
- **Chi phí:** mức sử dụng, billing record, owner, service, environment và cost center.

Ví dụ, hóa đơn compute của một dịch vụ tăng sau khi triển khai. Nếu resource có tag service, environment, owner và deployment ID; pipeline lưu commit và plan hash; dashboard hiển thị thời điểm triển khai; cloud audit log ghi lại instance type được thay đổi, nhóm có thể xác định lần triển khai có liên quan và đo chi phí trước/sau. Nếu chỉ có một tag `Name` hoặc một log “deployment succeeded”, khó xác định chính xác nguồn gốc thay đổi.

Một hệ thống truy vết cần trả lời: tài nguyên được quản lý bởi repository/module nào; commit hoặc release nào đã tạo cấu hình; plan nào được review và ai phê duyệt; pipeline run nào đã apply bằng danh tính nào; cloud API nào đã thay đổi resource; telemetry nào bắt đầu khác thường; chi phí tăng thuộc dịch vụ hoặc resource nào; và tài nguyên có còn khớp với mã nguồn hiện hành không.

Không phải câu hỏi nào cũng có thể trả lời từ một hệ thống duy nhất. Cần xây dựng liên kết giữa các nguồn dữ liệu, đồng thời lưu nguồn gốc và giới hạn của từng bằng chứng.

## Thiết kế định danh triển khai

### Phân biệt các loại ID

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| Repository | `acme/platform-infrastructure` | Xác định nơi lưu mã IaC |
| Commit SHA | `7a91d0e4...` | Xác định chính xác phiên bản mã nguồn |
| Pull request/release | `PR-1842`, `release-2026.12.02.1` | Liên kết quyết định review và phát hành |
| Module version/ref | `network-module@2.4.1` | Xác định thành phần tái sử dụng |
| Provider lock digest | `sha256:...` | Xác định lựa chọn provider đã khóa |
| Plan ID/hash | `plan-prod-00421`, `sha256:...` | Liên kết plan đã review với artifact thực thi |
| Deployment ID | `deploy-20261202-00421` | Định danh một lần triển khai xuyên hệ thống |
| Pipeline run ID | `run-88421` | Truy vết job và log CI/CD |
| Resource ID | ARN, resource ID hoặc project resource name | Liên kết thay đổi với đối tượng cloud cụ thể |
| Cloud event/request ID | Event ID hoặc API request ID | Tra cứu sự kiện control plane |

Không nên dùng commit SHA làm định danh duy nhất cho mọi thứ. Một commit có thể được triển khai nhiều lần vào dev, staging và production; cùng một commit cũng có thể tạo nhiều plan theo state hoặc biến khác nhau. Deployment ID cần phân biệt từng lần thực thi, còn commit SHA xác định nguồn mã.

### Manifest triển khai

Pipeline có thể tạo manifest máy đọc được cho mỗi lần plan/apply. Manifest nên chứa metadata, không chứa secret hoặc toàn bộ state.

```json
{
  "deployment_id": "deploy-20261202-00421",
  "repository": "acme/platform-infrastructure",
  "commit_sha": "7a91d0e4c2b6f83a7c1d5e9f0a2b4c6d8e0f1234",
  "pull_request": "PR-1842",
  "environment": "production",
  "service": "catalog-api",
  "module_refs": ["network-module@2.4.1", "database-module@3.1.0"],
  "terraform_version": "1.9.8",
  "provider_lock_digest": "sha256:<lockfile-digest>",
  "plan_id": "plan-prod-00421",
  "plan_sha256": "<saved-plan-digest>",
  "state_key": "production/catalog/terraform.tfstate",
  "workspace": "default",
  "account_id": "333333333333",
  "region": "ap-southeast-1",
  "pipeline_run_id": "run-88421",
  "started_at": "2026-12-02T09:15:00Z",
  "applied_at": "2026-12-02T09:42:00Z",
  "result": "applied"
}
```

Các giá trị chỉ minh họa. Manifest thực tế cần được tạo tự động từ thông tin pipeline và môi trường đã xác minh. Account ID hoặc tên resource có thể là thông tin nội bộ; chỉ lưu trong kho có quyền truy cập phù hợp. Không đưa password, token, private key hoặc secret value vào manifest.

Có thể tính digest cho plan và policy bundle để kiểm tra artifact được dùng ở bước apply có giống artifact đã review hay không:

```bash
sha256sum tfplan > tfplan.sha256
sha256sum -c tfplan.sha256
```

Hash giúp phát hiện nội dung bị thay đổi, nhưng không xác thực người tạo và không che nội dung. Cần lưu digest cùng deployment ID trong manifest hoặc approval record được bảo vệ. Khi cần xác thực nguồn gốc mạnh hơn, có thể dùng chữ ký hoặc attestation từ pipeline identity.

## Gắn metadata vào tài nguyên IaC

### Nhóm tag phục vụ truy vết và phân bổ chi phí

Tag giúp liên kết resource với dịch vụ, nhóm sở hữu và môi trường. Một bộ tag phổ biến:

| Tag | Ví dụ | Mục đích |
| --- | --- | --- |
| `service` | `catalog-api` | Nhóm tài nguyên theo dịch vụ |
| `environment` | `production` | Phân biệt dev/staging/prod |
| `owner` | `team-commerce` | Xác định nhóm chịu trách nhiệm |
| `cost_center` | `CC-4201` | Phân bổ chi phí nội bộ |
| `managed_by` | `terraform` | Nhận biết tài nguyên được quản lý bằng IaC |
| `iac_repository` | `acme/platform-infrastructure` | Trỏ về repository nguồn |
| `iac_module` | `database` | Nhận biết module tạo resource |
| `iac_commit` | `7a91d0e4` | Gợi ý commit đã triển khai |
| `deployment_id` | `deploy-20261202-00421` | Liên kết với lần triển khai cụ thể |

Tag phục vụ chi phí nên tương đối ổn định, chẳng hạn `service`, `owner`, `environment` và `cost_center`. Tag phục vụ nguồn gốc thay đổi như `iac_commit` hoặc `deployment_id` có thể thay đổi theo lần triển khai. Không nên dùng commit SHA làm chiều phân bổ chi phí duy nhất vì nó có độ biến động cao và một tài nguyên có thể tồn tại qua nhiều commit.

### Dùng local values để chuẩn hóa tag

```hcl
variable "environment" { type = string }
variable "service_name" { type = string }
variable "owner" { type = string }
variable "cost_center" { type = string }
variable "deployment_id" { type = string }
variable "git_commit" { type = string }

locals {
  common_tags = {
    service       = var.service_name
    environment   = var.environment
    owner         = var.owner
    cost_center   = var.cost_center
    managed_by    = "terraform"
    iac_commit    = var.git_commit
    deployment_id = var.deployment_id
  }
}

resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name
  tags   = local.common_tags
}
```

Ví dụ dùng AWS provider và S3. Trong môi trường thật, cần kiểm tra tag key/value được dịch vụ hỗ trợ, giới hạn độ dài và quy tắc ký tự. Một số tài nguyên không hỗ trợ tag hoặc chỉ hỗ trợ một phần tag; cần có cách truy vết bổ sung qua inventory và manifest.

Với AWS provider, `default_tags` có thể áp dụng tag chung cho nhiều tài nguyên được provider hỗ trợ:

```hcl
provider "aws" {
  region = var.region

  default_tags {
    tags = {
      service     = var.service_name
      environment = var.environment
      owner       = var.owner
      cost_center = var.cost_center
      managed_by  = "terraform"
    }
  }
}
```

Tag riêng của resource có thể bổ sung hoặc ghi đè theo quy tắc provider. Cần đọc tài liệu phiên bản provider và kiểm tra tài nguyên thực tế để xác nhận tag đã được áp dụng. Không giả định mọi resource hoặc dịch vụ đều nhận `default_tags`.

Không đưa secret, email cá nhân, dữ liệu khách hàng hoặc thông tin có thể xác thực vào tag. Tag có thể được hiển thị trong console, API, billing export, inventory và log.

### Kiểm soát tag bắt buộc

Terraform validation có thể kiểm tra đầu vào:

```hcl
variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}
```

Policy as Code có thể yêu cầu resource production phải có `owner`, `service` và `cost_center`. Ngoài kiểm tra mã nguồn, cần quét inventory thực tế để phát hiện tài nguyên thiếu tag hoặc được tạo ngoài Terraform.

## Liên kết commit với pipeline plan và apply

### Checkout commit bất biến

Tên branch có thể di chuyển. Plan job và apply job nên dùng cùng commit SHA bất biến, không chỉ checkout tên nhánh như `main`. Nếu mã nguồn thay đổi sau khi plan được tạo, cần tạo plan mới và review lại.

### Ghi nhận đầu vào và phụ thuộc

Manifest cần ghi phiên bản Terraform, provider lockfile digest, module Registry version hoặc Git ref/commit, file biến không bí mật và policy bundle version. Nếu một giá trị đầu vào nhạy cảm ảnh hưởng đến plan, chỉ ghi ID/version của secret nếu được phép; không ghi giá trị.

### Liên kết saved plan với deployment ID

Khi tạo plan, pipeline sinh deployment ID và plan ID, lưu hash của saved plan và metadata môi trường. Khi apply, pipeline tải đúng artifact đã phê duyệt, xác minh hash, xác minh account/project, region, backend và workspace, rồi ghi kết quả vào cùng deployment record.

```text
Git commit SHA
      |
      v
CI plan job ----> deployment_id + plan_id + plan_hash
      |                              |
      v                              v
Policy scan + review ----------> Approval record
                                     |
                                     v
                                Apply job
                                     |
                                     v
                          Cloud API audit events
                                     |
                                     v
                         Resource ID + deployment ID
```

Không phải cloud API nào cũng ghi trực tiếp deployment ID tùy ý. Nếu dịch vụ không hỗ trợ truyền metadata vào event, có thể liên kết bằng principal/role, session name, request ID, resource ID và khoảng thời gian của pipeline run. Tag resource với deployment ID là một đường liên kết bổ sung, không thay thế audit log.

### Session name và workload identity

Nếu cloud hỗ trợ session name hoặc session tags, pipeline có thể đưa deployment ID hoặc run ID vào danh tính phiên. Khi audit log ghi nhận principal/session, người điều tra có thể tìm các API call do lần triển khai đó thực hiện.

Không đưa secret vào session name hoặc claim. Dùng ID ngắn, không chứa dữ liệu nhạy cảm và bảo đảm độ dài/ký tự phù hợp với nền tảng. Cần kiểm tra cách CI OIDC claims được ánh xạ vào trust policy để không cho pull request không tin cậy đảm nhận role production.

## Liên kết với cloud audit log và inventory

### Audit log ghi lại điều gì?

Cloud audit log thường ghi nhận hoạt động control plane như tạo, sửa, xóa tài nguyên, principal thực hiện, thời gian và một số chi tiết request. Ví dụ:

- AWS CloudTrail ghi lại API activity của AWS account.
- Azure Activity Log ghi lại hoạt động ở cấp subscription/resource.
- Google Cloud Audit Logs ghi lại hoạt động quản trị và truy cập dữ liệu theo loại log được bật.

Phạm vi, thời hạn và chi tiết log phụ thuộc dịch vụ, loại event, cấu hình audit và quyền truy cập. Không phải mọi thay đổi dữ liệu bên trong ứng dụng đều xuất hiện trong control-plane audit log.

### Từ pipeline run đến API event

Để nối một lần apply với audit log, lưu các trường sau khi có thể: deployment ID và pipeline run ID; principal, role hoặc workload identity; session name hoặc request ID; account/project/subscription và region; resource ID; thời gian job; kết quả apply và resource address trong plan.

Khi điều tra, tìm audit event theo principal và khoảng thời gian trước, sau đó đối chiếu resource ID, API action và request ID. Một lần Terraform apply có thể tạo nhiều API call; một API call cũng có thể được provider thực hiện bất đồng bộ hoặc gọi lại. Không giả định một resource block tương ứng chính xác một audit event.

### Inventory và cấu hình thực tế

Cloud inventory hoặc configuration service giúp trả lời resource nào đang tồn tại, tag hiện tại là gì, cấu hình đang ở trạng thái nào và ai sở hữu. Đây là nguồn bổ sung cho Terraform state.

Terraform state là góc nhìn của một state cụ thể; inventory có thể thấy tài nguyên được tạo thủ công hoặc bởi hệ thống khác. Khi điều tra, đối chiếu cả mã, state và inventory để tránh bỏ sót tài nguyên ngoài IaC hoặc resource đã bị thay đổi trực tiếp.

## Liên kết với logs, metrics và traces

### Metadata triển khai trong telemetry

Ứng dụng nên phát metadata giúp phân biệt phiên bản đang chạy, ví dụ `service.name`, `service.version`, `deployment.environment.name`, `deployment.id` và `service.instance.id`. Tên thuộc tính cần tuân theo schema của nền tảng observability. Nếu dùng OpenTelemetry, ưu tiên semantic conventions được phiên bản SDK hỗ trợ; thuộc tính tùy chỉnh phải có quy ước thống nhất.

Không nhất thiết đưa commit SHA đầy đủ vào mọi metric label. Giá trị cardinality cao có thể làm tăng chi phí lưu trữ và truy vấn. Có thể đặt commit SHA hoặc deployment ID trong log, trace resource attribute, deployment event hoặc metadata dashboard; metric chỉ dùng các chiều ổn định như service, environment và region nếu phù hợp.

### Deployment marker trên dashboard

Dashboard nên hiển thị thời điểm triển khai như một annotation hoặc event trên biểu đồ. Khi latency hoặc error rate tăng sau một lần deploy, người điều tra có thể so sánh đường thời gian với deployment marker.

Marker có thể chứa service/environment, deployment ID và commit rút gọn, pipeline run link, thời điểm bắt đầu/kết thúc, kết quả triển khai và link tới plan summary hoặc change record được bảo vệ. Không đưa raw plan hoặc secret vào annotation.

### Correlation ID trong logs và traces

Log và trace nên mang thông tin dịch vụ, môi trường, phiên bản và trace/span ID. Khi một yêu cầu người dùng gặp lỗi, có thể lần theo trace tới dịch vụ, đối chiếu service version và deployment marker gần thời điểm đó, rồi tìm pipeline run và commit tương ứng.

Không dùng deployment ID thay cho trace ID. Trace ID nhận diện một luồng xử lý request; deployment ID nhận diện một lần thay đổi. Hai loại ID có thể liên kết qua metadata nhưng có vòng đời và cardinality khác nhau.

### Tránh cardinality cao trong metric

Không nên thêm commit SHA, request ID, user ID hoặc resource ID duy nhất làm label cho mọi metric nếu hệ thống metric không được thiết kế cho cardinality đó. Số lượng time series có thể tăng nhanh, làm tăng chi phí và giảm hiệu năng truy vấn.

| Metadata | Nơi phù hợp thường gặp | Lý do |
| --- | --- | --- |
| Service, environment, region | Metric labels và dashboard filters | Số giá trị tương đối ổn định |
| Service version | Deployment marker, log, trace; metric nếu số phiên bản đồng thời được kiểm soát | Hỗ trợ so sánh phiên bản |
| Commit SHA | Log, trace metadata, deployment record | Thay đổi thường xuyên, hữu ích cho truy vết |
| Deployment ID | Log, trace, event và deployment store | Định danh một lần triển khai |
| Request/trace ID | Log và trace | Cardinality cao, dùng để truy vết từng request |
| Resource ID | Inventory, cloud audit và log theo nhu cầu | Có thể có số lượng lớn |

## Liên kết với dữ liệu chi phí

### Cost allocation cần tag ổn định

Dữ liệu billing thường được tổng hợp theo tài khoản, dịch vụ cloud, SKU, region, usage type, resource ID hoặc tag được nhà cung cấp hỗ trợ. Để phân bổ cho nhóm và dịch vụ, cần chuẩn hóa các tag như `service`, `environment`, `owner`/`team`, `cost_center`, `application` và `managed_by`.

Các tag dùng cho cost allocation nên có từ điển giá trị và quy trình kiểm tra. Nếu cùng một nhóm lúc ghi `team-commerce`, lúc ghi `commerce-team`, báo cáo sẽ bị chia nhỏ. Một số nền tảng yêu cầu kích hoạt tag làm chiều cost allocation trước khi tag xuất hiện trong báo cáo. Có thể có độ trễ giữa lúc gắn tag và lúc dữ liệu billing được tổng hợp.

### Phân biệt tag chi phí và metadata thay đổi

Tag `cost_center` hoặc `service` giúp gom chi phí qua nhiều lần triển khai. Tag `iac_commit` hoặc `deployment_id` giúp tìm nguồn gốc thay đổi nhưng có thể thay đổi thường xuyên. Nếu dùng chúng làm chiều cost allocation chính, báo cáo có thể bị phân mảnh theo từng deploy.

Nên giữ chiều chi phí ổn định và lưu lịch sử mapping giữa deployment ID, commit và resource ID trong deployment inventory. Khi phân tích chi phí tăng sau một lần triển khai, kết hợp cost record theo resource với lịch sử thay đổi, thay vì trông chờ billing export có commit SHA.

### Tài nguyên dùng chung và chi phí gián tiếp

Load balancer, NAT gateway, cluster, log platform, shared database hoặc network egress có thể phục vụ nhiều dịch vụ. Không phải lúc nào nhà cung cấp cũng gắn chi phí trực tiếp tới từng request hoặc team.

Có thể dùng quy tắc phân bổ nội bộ dựa trên mức sử dụng, dung lượng, request, số workload hoặc tỷ lệ đã thống nhất. Báo cáo cần phân biệt chi phí đo trực tiếp với chi phí phân bổ ước tính. Ghi rõ phương pháp và phiên bản quy tắc để người đọc hiểu vì sao số liệu được chia như vậy.

### Phát hiện thay đổi chi phí sau deploy

Khi chi phí tăng, điều tra theo các chiều: service/environment/owner/cost center; resource ID, cloud service, SKU, region và usage type; thời điểm bắt đầu tăng so với deployment marker; commit, plan và resource change; thay đổi instance size, replica count, storage, retention, logging hoặc egress; mức sử dụng và traffic trước/sau deploy.

Không kết luận một commit gây tăng chi phí chỉ vì thời điểm trùng nhau. Cần kiểm tra usage, thay đổi giá dịch vụ, traffic, dữ liệu tăng, autoscaling, workload khác và chi phí dùng chung.

## Lưu trữ mối liên kết và truy vấn điều tra

Một deployment inventory có thể lưu metadata của từng lần triển khai và các resource bị tác động. Có thể dùng database, log index hoặc artifact store có cấu trúc; quan trọng là ID và schema nhất quán.

| Bảng dữ liệu khái niệm | Khóa | Liên kết |
| --- | --- | --- |
| `deployments` | `deployment_id` | commit, pipeline run, environment, target, timestamps |
| `plans` | `plan_id` | deployment ID, plan hash, policy result, approval |
| `resources` | `resource_id` | service, owner, environment, cost center, IaC address |
| `resource_changes` | `change_id` | deployment ID, resource ID, action, before/after summary |
| `audit_events` | `event_id` | principal, request ID, resource ID, event time |
| `telemetry_events` | `event_id` hoặc trace ID | service, version, deployment marker, timestamp |
| `cost_records` | khóa billing của nguồn | resource/service/SKU, period, amount, allocation dimensions |

Đây là mô hình khái niệm, không yêu cầu dùng một schema vật lý như vậy. Cần lưu nguồn dữ liệu, thời điểm ingest, timezone và mức tin cậy để phân biệt event gốc với metadata được suy ra.

### Điều tra theo resource

1. Tra inventory để lấy tag, owner, service và IaC address.
2. Tra deployment inventory để tìm commit và deployment ID gần nhất đã tác động resource.
3. Tra plan summary để xem hành động được dự kiến và approval.
4. Tra cloud audit log theo resource ID, principal và khoảng thời gian.
5. Tra metric/log/trace của service sau thay đổi.
6. Tra billing record theo resource ID, usage type và kỳ tính phí.

### Điều tra theo commit

1. Tìm pipeline run và môi trường đã triển khai commit.
2. Liệt kê deployment ID, plan ID/hash và trạng thái apply.
3. Liệt kê resource address và resource ID bị thay đổi.
4. Đối chiếu audit event để xác minh thao tác thực tế.
5. Xem deployment marker, error rate, latency và usage quanh thời điểm triển khai.
6. So sánh chi phí theo service/resource trước và sau thay đổi.

Một commit có thể có nhiều lần triển khai. Phải lọc theo deployment ID, môi trường và state key để tránh gộp staging với production.

## Quy trình điều tra một thay đổi gây sự cố

Giả sử sau khi triển khai, latency tăng và chi phí compute tăng. Quy trình điều tra:

1. **Xác định cửa sổ thời gian và phạm vi:** ghi service, environment, region, thời điểm bất thường và resource liên quan. Chuẩn hóa timestamp theo UTC khi đối chiếu nhiều hệ thống.
2. **Tìm deployment marker:** xác định deployment ID, commit SHA, pipeline run ID và môi trường gần thời điểm latency tăng.
3. **Xem plan và resource change:** kiểm tra resource tạo/cập nhật/thay thế/hủy, instance size, autoscaling, route, database parameter, logging, retention và replica count.
4. **Xác minh audit log:** tìm cloud API event theo principal, resource ID, region và thời gian; ghi nhận thao tác thủ công hoặc pipeline khác.
5. **Đối chiếu telemetry:** so sánh latency, error rate, CPU, memory, request volume, queue depth và database connections; xem trace để xác định điểm nghẽn.
6. **Đối chiếu chi phí:** tra cost record theo service, resource ID, SKU, region và usage type; phân biệt tăng do cấu hình với tăng do traffic hoặc giá.
7. **Xác định quan hệ nhân quả:** tổng hợp bằng chứng về thay đổi, thời điểm và tác động. Chọn rollback, roll-forward hoặc sửa cấu hình dựa trên trạng thái thực tế.
8. **Ghi kết quả:** lưu root cause, resource, commit/deployment ID, audit event, dashboard, cost record và biện pháp khắc phục.

Không kết luận nguyên nhân chỉ từ tương quan thời gian. Một lần deploy có thể trùng với traffic tăng, thay đổi giá dịch vụ, autoscaling hoặc thay đổi ngoài IaC.

## Ví dụ liên kết metadata trong Terraform và CI/CD

### Khai báo biến nguồn gốc

```hcl
variable "service_name" { type = string }
variable "environment" { type = string }
variable "owner" { type = string }
variable "cost_center" { type = string }
variable "git_commit" { type = string }
variable "deployment_id" { type = string }

locals {
  resource_tags = {
    service       = var.service_name
    environment   = var.environment
    owner         = var.owner
    cost_center   = var.cost_center
    managed_by    = "terraform"
    iac_commit    = var.git_commit
    deployment_id = var.deployment_id
  }
}

resource "aws_s3_bucket" "application" {
  bucket = var.bucket_name
  tags   = local.resource_tags
}
```

Pipeline cần truyền `git_commit` từ commit SHA đang checkout và sinh `deployment_id` cho lần chạy. Không nhận các giá trị này từ input không tin cậy của pull request nếu job có quyền production. Nên xác minh format, độ dài và nguồn tạo ID.

### Tạo manifest trong pipeline

```yaml
jobs:
  plan:
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - generate-deployment-id:
          output: DEPLOYMENT_ID
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform plan -out=tfplan
      - run: sha256sum tfplan > tfplan.sha256
      - create-manifest:
          repository: $GIT_REPOSITORY
          commit: $DEPLOY_COMMIT_SHA
          deployment_id: $DEPLOYMENT_ID
          environment: $DEPLOY_ENVIRONMENT
          plan_hash_file: tfplan.sha256
      - publish-private-artifact:
          files: [tfplan, tfplan.sha256, deployment-manifest.json]

  apply:
    needs: plan
    steps:
      - download-approved-artifact: deployment-manifest
      - verify-plan-hash: tfplan.sha256
      - verify-target: account-region-backend-workspace
      - run: terraform apply -input=false tfplan
      - publish-deployment-event:
          deployment_id: $DEPLOYMENT_ID
          commit: $DEPLOY_COMMIT_SHA
          result: applied
```

Đây là pseudocode, không phải workflow chạy nguyên trạng. Cần bảo đảm output job plan được truyền bất biến sang apply, manifest được bảo vệ, ID không bị thay thế và apply job xác minh đúng artifact đã phê duyệt. Saved plan có thể chứa dữ liệu nhạy cảm nên phải lưu trong artifact store riêng tư.

## Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ gắn tag `Name` | Không biết owner, service, môi trường hoặc cost center | Chuẩn hóa bộ tag tối thiểu |
| Dùng commit SHA làm chiều cost allocation chính | Chi phí bị phân mảnh theo mỗi lần deploy | Dùng tag ổn định cho chi phí; lưu commit trong deployment inventory |
| Chỉ lưu branch name | Không xác định được mã thực tế | Lưu commit SHA và module/provider version |
| Chỉ lưu pipeline log | Khó nối log với resource và cloud API event | Dùng deployment ID, plan hash, resource ID và principal |
| Giả định mọi resource đều nhận tag | Một số dịch vụ không hỗ trợ hoặc không truyền tag | Kiểm tra inventory và dùng mapping bổ sung |
| Đưa commit SHA vào mọi metric label | Cardinality tăng và chi phí observability cao | Đưa commit vào log/trace/deployment event; metric dùng chiều ổn định |
| Kết luận chi phí tăng do deploy vì thời điểm trùng nhau | Bỏ qua traffic, giá dịch vụ, usage và shared cost | Đối chiếu billing, usage, telemetry và resource changes |
| Xem Terraform state là inventory đầy đủ | Bỏ sót resource tạo thủ công hoặc bởi hệ thống khác | Đối chiếu state với cloud inventory và audit |
| Đưa secret vào tag hoặc manifest | Rò rỉ qua console, billing export hoặc log | Chỉ lưu metadata không nhạy cảm |
| Không lưu thời điểm và timezone | Khó đối chiếu event giữa các hệ thống | Chuẩn hóa timestamp và đồng bộ đồng hồ |

## Checklist thiết kế khả năng truy vết

- Mỗi lần triển khai có deployment ID duy nhất không?
- Có lưu repository, commit SHA, PR/release, module ref và provider lock digest không?
- Plan ID/hash có liên kết với approval và apply không?
- Manifest có chỉ rõ environment, account/project, region, backend và workspace không?
- Pipeline identity hoặc session name có thể liên kết với cloud audit event không?
- Resource có tag service, owner, environment, cost center và managed_by không?
- Có lưu metadata nguồn gốc thay đổi ở nơi phù hợp mà không đưa secret vào tag không?
- Resource không hỗ trợ tag có được theo dõi bằng inventory hoặc mapping không?
- Dashboard có deployment marker và service version không?
- Logs/traces có metadata liên kết service, environment và deployment không?
- Metric có tránh chiều cardinality cao không cần thiết không?
- Billing export có các tag cost allocation đã được kích hoạt và chuẩn hóa không?
- Shared cost có quy tắc phân bổ và ghi rõ phần đo trực tiếp/ước tính không?
- Audit log, manifest, plan và cost record có thể truy vấn theo resource hoặc deployment ID không?
- Có retention, phân quyền và bảo vệ dữ liệu nhạy cảm cho các nguồn bằng chứng không?

## Checklist khi điều tra thay đổi và chi phí

- Đã xác định service, environment, region, resource ID và cửa sổ thời gian chưa?
- Có deployment marker hoặc pipeline run gần thời điểm bất thường không?
- Commit SHA và module/provider versions nào đã được triển khai?
- Plan nào được review và resource address nào bị thay đổi?
- Cloud audit event xác nhận API action và principal nào?
- Có thao tác thủ công hoặc pipeline khác trong cùng khoảng thời gian không?
- Latency, error rate, CPU, memory, request volume hoặc egress thay đổi thế nào?
- Cost record tăng ở resource, SKU, region hoặc usage type nào?
- Tag và cost allocation dimensions có đầy đủ, nhất quán không?
- Đã phân biệt tương quan thời gian với quan hệ nhân quả chưa?
- Root cause, bằng chứng, quyết định và remediation đã được lưu liên kết chưa?

Liên kết phiên bản mã với thay đổi hạ tầng giúp biến lịch sử triển khai thành dữ liệu có thể điều tra. Khi commit, plan, deployment ID, resource, cloud audit, telemetry và cost record có thể nối với nhau bằng định danh và thời gian nhất quán, nhóm vận hành có thể lần từ một bất thường tới thay đổi liên quan, kiểm chứng tác động thực tế và giải thích chi phí bằng bằng chứng thay vì suy đoán.
