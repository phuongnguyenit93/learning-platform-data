# Thiết kế môi trường kiểm thử cô lập và thông tin xác thực tối thiểu

## 1. Vì sao môi trường kiểm thử cần được cô lập?

Terraform có thể tạo, cập nhật và hủy tài nguyên thật thông qua provider. Một bài kiểm thử dùng `apply` vì vậy có thể tạo máy ảo, mạng, database, bucket hoặc thay đổi quyền truy cập trên cloud. Nếu kiểm thử dùng nhầm account production, state dùng chung hoặc credential quá rộng, lỗi trong test có thể ảnh hưởng dịch vụ đang chạy và dữ liệu thật.

Môi trường kiểm thử an toàn cần giới hạn được ba phạm vi:

- **Phạm vi tài nguyên:** test chỉ tạo và thay đổi tài nguyên trong account/project/subscription, network và region được cấp.
- **Phạm vi state:** test có state riêng, backend riêng hoặc key/path riêng, locking và quyền truy cập phù hợp.
- **Phạm vi danh tính:** mỗi job chỉ nhận quyền cần thiết cho đúng bước, đúng môi trường và đúng thời gian.

Mục tiêu không chỉ là tránh lỗi xóa nhầm. Một môi trường cô lập còn giúp test có thể lặp lại, không phụ thuộc vào dữ liệu hoặc thao tác của người khác, có thể dọn dẹp và truy vết sau mỗi lần chạy.

## 2. Các lớp cô lập trong kiến trúc kiểm thử

Một kiến trúc tham khảo có thể tổ chức như sau:

```mermaid
flowchart TD
  A[Pull request / CI job] --> B[Short-lived workload identity]
  B --> C[Dedicated test account or project]
  C --> D[Isolated test network and synthetic data]
  A --> E[Test-only state backend and unique key]
  A --> F[Terraform validate / mock tests]
  A --> G[Integration apply in sandbox]
  G --> H[Verification and test evidence]
  H --> I[Destroy / cleanup / TTL check]
```

Các lớp nên được thiết kế độc lập để một lỗi ở một lớp không mở rộng quyền ở lớp khác:

| Lớp | Cách cô lập | Rủi ro được giảm thiểu |
| --- | --- | --- |
| Cloud boundary | Account/project/subscription riêng | Tác động nhầm production hoặc môi trường khác |
| Network | VPC/VNet/subnet riêng, route và egress hạn chế | Kết nối ngoài ý muốn tới hệ thống thật |
| Data | Dữ liệu tổng hợp hoặc đã ẩn danh | Lộ dữ liệu khách hàng hoặc bí mật sản xuất |
| Terraform state | Backend/key riêng, locking và versioning | Ghi đè hoặc làm hỏng state dùng chung |
| Identity | Role/service account riêng, quyền tối thiểu | Credential test có quyền quá rộng |
| CI/CD | Protected environment và trust policy | Pull request không đáng tin cậy nhận quyền triển khai |
| Lifecycle | Tag, TTL và cleanup có kiểm tra | Tài nguyên test tồn tại lâu và phát sinh chi phí |

Không nhất thiết mọi bài test đều cần một account mới. Có thể dùng account sandbox dùng chung nếu mỗi lần chạy có phạm vi tài nguyên, state, danh tính và quota riêng. Với kiểm thử có rủi ro cao hoặc dữ liệu nhạy cảm, account/project riêng thường tạo ranh giới rõ hơn.

## 3. Chọn loại kiểm thử trước khi cấp quyền cloud

Không phải mọi kiểm thử Terraform đều cần credential có thể tạo tài nguyên thật. Chọn lớp test phù hợp trước giúp giảm quyền cần cấp:

| Loại kiểm thử | Ví dụ | Quyền cloud cần thiết |
| --- | --- | --- |
| Format/static validation | `terraform fmt`, `terraform validate` | Không cần credential cloud |
| Module test với mock provider | Kiểm tra input, output và logic plan | Thường không cần credential cloud |
| Plan với provider thật | Đọc metadata, refresh resource và data source | Quyền đọc phù hợp, cùng quyền đọc state/backend |
| Integration apply | Tạo resource thật trong sandbox | Quyền tạo/cập nhật giới hạn trong sandbox |
| Cleanup/destroy | Xóa resource do test tạo | Quyền xóa giới hạn trong sandbox |

`terraform validate` kiểm tra cấu trúc và tính hợp lệ nội bộ; nó không chứng minh API cloud chấp nhận mọi cấu hình. Mock provider hữu ích để kiểm tra logic mà không gọi API thật, nhưng không thay thế integration test khi cần xác minh hành vi provider hoặc dịch vụ.

Hãy dùng test không cần cloud credential cho phần lớn phản hồi nhanh trên pull request. Chỉ những test cần xác minh API thật mới được cấp danh tính sandbox, và danh tính đó chỉ được sử dụng trong job tương ứng.

## 4. Tách account, project hoặc subscription kiểm thử

Một sandbox riêng giúp giới hạn phạm vi tác động của `terraform apply` và `terraform destroy`. Nên áp dụng các nguyên tắc:

- Không dùng credential production cho test.
- Không để role test assume role production.
- Không cấu hình peering hoặc route mặc định cho phép test truy cập mạng production nếu không có yêu cầu được phê duyệt.
- Dùng quota, budget và giới hạn region để ngăn test tạo tài nguyên vượt phạm vi.
- Bật audit log để biết principal nào đã tạo hoặc xóa tài nguyên.
- Dùng policy cấp tổ chức để chặn loại tài nguyên hoặc thao tác không được phép.

Ví dụ cấu trúc logic:

```text
organization/
  account-dev/
    terraform state: dev
    identity: terraform-dev
  account-test/
    terraform state: test
    identity: terraform-test
  account-prod/
    terraform state: production
    identity: terraform-production
```

Các tên trên chỉ minh họa. Cách chia account phụ thuộc nền tảng cloud và mô hình quản trị của tổ chức. Điều quan trọng là danh tính test không có quyền truy cập production, kể cả khi người viết HCL thay đổi workspace hoặc biến đầu vào.

## 5. Cô lập network và dữ liệu kiểm thử

Một sandbox vẫn có thể gây ảnh hưởng nếu được kết nối rộng với mạng thật. Nên tạo VPC/VNet hoặc network segment riêng cho test, chỉ mở các luồng cần thiết và kiểm soát egress tới dịch vụ bên ngoài.

Các điểm cần kiểm tra:

- Không có route tới subnet production trừ khi có yêu cầu tích hợp đã được duyệt.
- Security group/firewall chỉ mở cổng và nguồn cần cho test.
- Không dùng public IP hoặc public endpoint nếu bài test không yêu cầu.
- Hạn chế quyền truy cập metadata service và endpoint quản trị.
- Không cho phép test runner truy cập tùy ý vào database hoặc secret store production.
- Có thể xóa network test mà không ảnh hưởng shared network.

Ưu tiên dữ liệu tổng hợp (synthetic data) được tạo riêng cho test. Nếu cần dùng dữ liệu gần với production, phải áp dụng quy trình phê duyệt, ẩn danh, giảm trường dữ liệu và giới hạn quyền truy cập. Không sao chép snapshot chứa thông tin nhạy cảm sang sandbox chỉ vì thuận tiện.

## 6. Cô lập Terraform state theo lần chạy

State test không được dùng chung với state production. Với integration test, tạo backend hoặc object key riêng cho mỗi môi trường và nếu phù hợp, mỗi pipeline run.

Ví dụ cấu hình backend S3 dùng key riêng cho test:

```hcl
terraform {
  backend "s3" {
    bucket       = "org-terraform-test-state"
    key          = "terraform-testing/network-test.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Ví dụ này minh họa backend S3 hiện đại có native lock file. Tùy chọn `use_lockfile` được hỗ trợ từ Terraform 1.10.0; nếu dùng phiên bản cũ hơn, cần chọn cơ chế locking tương thích và không được bỏ khóa chỉ để test chạy tiếp. Cấu hình backend cụ thể cần phù hợp với phiên bản Terraform và chính sách nền tảng đang dùng. Không sao chép bucket hoặc key production vào ví dụ test.

Với test chạy song song, key cố định có thể tạo xung đột hoặc khiến các lần chạy dùng chung state. Có thể tạo key riêng theo run ID, ví dụ `runs/<run-id>/terraform.tfstate`, rồi xóa state/backend object theo quy trình cleanup sau khi đã lưu bằng chứng cần thiết.

Workspace có thể giúp tách state trong một backend, nhưng tên workspace không phải ranh giới bảo mật. Quyền đọc/ghi backend mới quyết định ai có thể truy cập state. Với test nhạy cảm, dùng backend/key riêng và role chỉ có quyền với vùng state của test.

## 7. Locking, backup và quyền truy cập backend

State backend cần được bảo vệ để các job test không ghi đồng thời vào cùng state và không đọc được state ngoài phạm vi cần thiết.

- Bật state locking nếu backend hỗ trợ.
- Bật encryption at rest và bảo vệ đường truyền.
- Dùng versioning hoặc backup để có thể phục hồi sau thao tác nhầm.
- Giới hạn quyền đọc, ghi, liệt kê và xóa state theo từng môi trường.
- Không cấp quyền xóa toàn bộ bucket/container chỉ để job cleanup xóa một state test.
- Ghi lại backend identity, state key, workspace và pipeline run ID trong metadata.

Quyền backend và quyền provider là hai phạm vi khác nhau. Một role không có quyền tạo máy chủ vẫn có thể đọc state chứa địa chỉ nội bộ hoặc giá trị nhạy cảm nếu backend cấp quyền. Ngược lại, provider identity có quyền tạo resource không đồng nghĩa identity đó cần quyền đọc mọi state.

State backup cũng là dữ liệu nhạy cảm. Không commit state, không đính kèm state vào log công khai và không dùng một bản backup production làm fixture cho test thông thường.

## 8. Thiết kế danh tính tối thiểu theo từng giai đoạn

Một pipeline có thể tách danh tính theo giai đoạn thay vì dùng một credential toàn quyền:

| Giai đoạn | Quyền cần thiết | Quyền không nên có |
| --- | --- | --- |
| Format/validate/mock test | Quyền đọc source code và dependency | Không cần cloud credential |
| Plan với provider thật | Đọc state và đọc resource/data cần refresh | Không cần quyền tạo/xóa resource nếu chỉ kiểm tra |
| Integration apply | Tạo/cập nhật đúng loại resource trong sandbox | Không có quyền trên production hoặc account khác |
| Cleanup | Xóa tài nguyên test thuộc run được chỉ định | Không xóa shared resource hoặc tài nguyên ngoài run |
| Audit/report | Đọc kết quả test và metadata cần thiết | Không cần quyền thay đổi hạ tầng |

Quyền plan thực tế phụ thuộc provider và data source. Một số API đọc yêu cầu quyền bổ sung; vì vậy hãy kiểm tra log AccessDenied và bổ sung đúng action/resource cần thiết, không cấp policy quản trị rộng chỉ để làm test xanh.

Nếu apply và destroy được thực hiện ở các job khác nhau, job cleanup cần danh tính có quyền xóa đúng phạm vi test. Nếu dùng cùng role cho cả hai, giới hạn role trong account sandbox và resource scope được bảo vệ bởi tag/condition hoặc policy tương đương.

## 9. Ưu tiên credential ngắn hạn và workload identity

Không lưu access key dài hạn trong repository, file `.tfvars`, image runner hoặc biến CI có thể bị đọc bởi pull request không đáng tin cậy. Ưu tiên workload identity/OIDC để CI nhận credential ngắn hạn từ cloud provider.

Một luồng tổng quát:

1. CI job nhận token OIDC từ nền tảng CI.
2. Cloud identity provider xác minh issuer, audience và claims.
3. Trust policy chỉ cho repository, branch, workflow hoặc protected environment được chỉ định assume role.
4. Cloud cấp credential ngắn hạn với quyền giới hạn cho sandbox.
5. Credential hết hạn sau job hoặc sau khoảng thời gian ngắn đã cấu hình.

Trust policy cần ràng buộc chặt các claim như repository, ref, branch, environment và audience theo khả năng nền tảng. Không chỉ kiểm tra tên repository nếu nhiều nhánh hoặc workflow có mức tin cậy khác nhau.

Nếu chưa thể dùng OIDC, lưu secret trong secret manager hoặc kho secrets của CI có quyền truy cập giới hạn, luân chuyển định kỳ và không in ra log. Đây là phương án chuyển tiếp; cần tránh credential dùng chung giữa dev/test/prod.

## 10. Ví dụ cấu hình provider không chứa credential

Provider nên lấy credential từ cơ chế xác thực của môi trường chạy, thay vì hardcode trong HCL:

```hcl
variable "aws_region" {
  description = "Region dùng cho môi trường kiểm thử"
  type        = string
  default     = "ap-southeast-1"
}

variable "test_account_id" {
  description = "Account ID sandbox được pipeline cung cấp"
  type        = string
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.test_account_id]
}
```

Trong CI, AWS provider có thể lấy credential ngắn hạn từ OIDC-assumed role hoặc credential chain của AWS SDK. `allowed_account_ids` là một guardrail giúp phát hiện cấu hình nhầm account, nhưng không thay thế IAM: nếu người chạy có thể sửa cả account ID hoặc nhận credential của account khác, điều kiện HCL không tự tạo ranh giới bảo mật.

Không viết `access_key`, `secret_key` hoặc session token trực tiếp vào provider block. Không dùng `terraform.workspace` làm căn cứ duy nhất để chọn credential hay xác định quyền production.

## 11. Cẩn trọng với pull request và mã nguồn không đáng tin cậy

Pull request từ fork hoặc contributor chưa được tin cậy có thể sửa Terraform, script, provider source hoặc external data source. Nếu CI cấp cloud credential cho job đó, mã nguồn thay đổi có thể tìm cách sử dụng credential hoặc gọi API ngoài dự kiến.

Các biện pháp nên áp dụng:

- Chạy format, static validation và mock tests trên pull request không đáng tin cậy mà không cấp cloud secrets.
- Chỉ chạy integration test có credential sau khi kiểm tra nguồn PR và chính sách tin cậy.
- Không cấp quyền production cho job chạy trên branch chưa được bảo vệ.
- Dùng protected environment và required reviewers trước khi cấp danh tính apply.
- Tách job plan/read-only khỏi job apply/write.
- Hạn chế quyền runner, filesystem, network egress và quyền đọc secret.
- Không chạy script từ pull request trong cùng job có credential nhạy cảm.

Một workflow an toàn có thể chạy kiểm tra không cần credential cho mọi PR, sau đó chạy integration test trong sandbox sau approval hoặc sau khi merge vào branch được bảo vệ.

## 12. Phân biệt mock tests với integration tests

Mock provider cho phép kiểm tra logic cấu hình mà không gọi API cloud thật. Ví dụ với Terraform hỗ trợ mock provider:

```hcl
mock_provider "aws" {}

run "plans_network_without_cloud_credentials" {
  command = plan

  variables {
    name       = "test-network"
    cidr_block = "10.80.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.80.0.0/16"
    error_message = "VPC phải sử dụng CIDR đã truyền vào."
  }
}
```

Ví dụ giả định module có các biến và resource tương ứng. Mock phù hợp để kiểm tra validation, biểu thức, output và cấu trúc plan. Nó không xác nhận quyền IAM thật, quota, API behavior hoặc khả năng tạo resource của cloud.

Integration test dùng provider thật và cần account sandbox, state riêng, credential giới hạn, network và cleanup. Chỉ chạy lớp test này khi cần xác minh hành vi mà mock không thể chứng minh.

## 13. Dùng terraform test có kiểm soát

Terraform có framework `terraform test` với các tệp `.tftest.hcl` hoặc `.tftest.json` từ Terraform 1.6.0. Test có thể dùng `command = plan` hoặc `command = apply`. Cú pháp `mock_provider` được hỗ trợ từ Terraform 1.7.0; hãy xác nhận `required_version` của dự án đáp ứng tính năng đang dùng.

- Test plan với mock provider thường không cần cloud credential.
- Test plan với provider thật có thể gọi API đọc và cần credential đọc.
- Test apply với provider thật có thể tạo resource thật và cần quyền ghi.

Ví dụ test chỉ lập plan:

```hcl
run "validates_test_network" {
  command = plan

  variables {
    name       = "isolated-test"
    cidr_block = "10.81.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.81.0.0/16"
    error_message = "CIDR trong plan không khớp với đầu vào."
  }
}
```

Khi test có apply, framework có cơ chế cleanup các tài nguyên do test tạo sau khi chạy. Tuy nhiên, cleanup có thể thất bại do timeout, quyền bị thu hồi, lỗi provider hoặc sự cố cloud. Vì vậy, vẫn cần kiểm tra tài nguyên sau test và có quy trình dọn dẹp độc lập.

Không chạy apply test trong production. Tách account, backend/state và danh tính để một test lỗi không thể xóa tài nguyên thật hoặc ghi vào state production.

## 14. Quản lý secret và dữ liệu nhạy cảm

Các giá trị nhạy cảm có thể đi vào Terraform qua environment variable, secret manager, provider credential chain hoặc input variable. Cần kiểm soát cả nguồn cấp và nơi dữ liệu được lưu.

- Không commit secret trong `.tfvars`, `.tf` hoặc example.
- Không truyền secret qua command-line argument nếu có nguy cơ bị ghi vào process list/log.
- Không in toàn bộ `terraform output -json`, plan JSON hoặc state vào log công khai.
- Hạn chế quyền truy cập saved plan, state backup và artifact.
- Dùng dữ liệu giả lập hoặc đã ẩn danh trong integration test.
- Đánh dấu input/output `sensitive = true` khi phù hợp để giảm hiển thị vô ý.
- Xóa/rotate credential ngắn hạn theo vòng đời job và policy.

`sensitive = true` chỉ kiểm soát cách Terraform hiển thị một số giá trị. Nó không mã hóa state, không xóa giá trị khỏi saved plan và không thay thế quyền backend hoặc artifact store. Phải coi state và plan là dữ liệu nhạy cảm ngay cả khi output đã được đánh dấu sensitive.

## 15. Thiết kế resource test dễ nhận diện và dọn dẹp

Mọi tài nguyên do integration test tạo nên có metadata giúp xác định chủ sở hữu và thời hạn tồn tại. Ví dụ:

```hcl
locals {
  test_tags = {
    ManagedBy = "TerraformTest"
    TestRun   = var.test_run_id
    Owner     = var.test_owner
    ExpiresAt = var.expires_at
  }
}
```

Các biến `test_run_id`, `test_owner` và `expires_at` cần được pipeline cung cấp. Provider/resource cụ thể có thể dùng tags, labels hoặc metadata tương ứng.

Quy trình cleanup nên:

1. Xác định chính xác state và run ID cần dọn.
2. Kiểm tra resource address và tag/label thuộc test run đó.
3. Tạo plan destroy hoặc chạy destroy theo quy trình đã phê duyệt.
4. Xác nhận không có resource shared hoặc persistent fixture trong phạm vi xóa.
5. Kiểm tra cloud inventory sau cleanup.
6. Ghi nhận resource còn sót và tạo cảnh báo nếu cleanup thất bại.

Có thể dùng TTL controller hoặc scheduled janitor để tìm resource test hết hạn. Công cụ cleanup phải kiểm tra tag, owner, account và run ID; không xóa chỉ dựa trên tên resource hoặc một prefix dễ trùng.

## 16. Quản lý concurrency và state cho test song song

Khi nhiều test chạy đồng thời, mỗi run nên có state key và tên resource riêng. Điều này tránh một test ghi đè state của test khác hoặc cleanup nhầm tài nguyên.

Ví dụ quy ước:

```text
state/test-runs/<pipeline-run-id>/terraform.tfstate
resource-name: test-<pipeline-run-id>-<resource>
tag TestRun=<pipeline-run-id>
```

Pipeline nên dùng concurrency group theo state identity. Nếu hai bước cần dùng chung một state, chúng phải được tuần tự hóa hoặc phối hợp qua locking. Không tắt locking để tăng tốc test.

Nếu test dùng shared fixture, hãy tách fixture khỏi tài nguyên ephemeral của từng run và chỉ cho phép một quy trình owner quản lý fixture đó. Cleanup theo run ID không được xóa fixture dùng chung.

## 17. Giới hạn chi phí, quota và phạm vi tài nguyên

Một test lặp nhiều lần có thể tạo chi phí đáng kể, đặc biệt với NAT Gateway, load balancer, database, IP công cộng hoặc tài nguyên chạy lâu. Sandbox cần có giới hạn:

- Budget và cảnh báo chi phí theo account/project hoặc tag test.
- Quota giới hạn số lượng instance, volume, IP và API call.
- Danh sách region và loại resource được phép.
- Thời hạn tối đa cho tài nguyên ephemeral.
- Giới hạn số test integration chạy song song.
- Cơ chế dừng job khi vượt ngân sách hoặc phát hiện vòng lặp tạo tài nguyên.

Không giả định destroy luôn hoàn lại toàn bộ chi phí. Một số dịch vụ tính phí theo thời gian sử dụng, request, lưu trữ hoặc dữ liệu truyền; snapshot và log có thể tồn tại sau khi resource chính đã bị xóa.

## 18. Audit và quan sát môi trường kiểm thử

Mỗi lần test cần có metadata đủ để tái lập và điều tra:

| Trường | Mục đích |
| --- | --- |
| Repository, commit SHA, PR ID | Xác định mã nguồn được kiểm thử |
| Pipeline run ID | Liên kết resource, state và log với lần chạy |
| Test type | Phân biệt mock, plan-only và live integration |
| Cloud account/project/subscription | Xác định ranh giới tài nguyên |
| Workload identity / role | Truy vết danh tính đã nhận quyền |
| Backend/state key/workspace | Xác định state được sử dụng |
| Terraform/provider version | Tái lập môi trường công cụ |
| Resource tags và expiry | Nhận diện và dọn dẹp tài nguyên test |
| Apply/destroy result | Biết test có tạo và dọn tài nguyên thành công không |
| Artifact/log references | Lưu bằng chứng mà không sao chép secret vào ticket |

Cloud audit log nên được giữ để truy vết thao tác thực tế. Nếu test role tạo resource ngoài phạm vi hoặc cố truy cập production, cần có cảnh báo từ IAM/policy và quy trình xử lý tương ứng.

## 19. Quy trình thiết kế và vận hành một môi trường test

Một quy trình thực hành có thể gồm:

1. Phân loại test: static, mock, plan với provider thật hay integration apply.
2. Chọn account/project/subscription sandbox phù hợp với mức rủi ro.
3. Tạo network và dữ liệu test riêng, không phụ thuộc dữ liệu production.
4. Cấp workload identity ngắn hạn với quyền tối thiểu cho đúng bước.
5. Cấu hình backend/state key riêng, locking và encryption.
6. Chạy format, validate và mock tests trước khi cần cloud credential.
7. Với integration test, xác minh account, role, quota và plan trước apply.
8. Gắn tag/run ID/owner/expiry cho resource được tạo.
9. Kiểm tra kết quả và lưu artifact/log có kiểm soát quyền.
10. Destroy tài nguyên ephemeral, kiểm tra cloud inventory và state.
11. Cảnh báo nếu cleanup thất bại hoặc còn resource quá hạn.
12. Thu hồi credential và cập nhật audit record.

## 20. Checklist đánh giá môi trường kiểm thử

- [ ] Test được phân loại rõ và chỉ dùng cloud credential khi thật sự cần.
- [ ] Account/project/subscription test tách khỏi production.
- [ ] Role test không thể assume role hoặc truy cập tài nguyên production.
- [ ] Network và dữ liệu test được cô lập; không sao chép dữ liệu nhạy cảm tùy tiện.
- [ ] Backend/state key riêng, có locking, encryption và backup phù hợp.
- [ ] Workspace không được xem là ranh giới bảo mật duy nhất.
- [ ] CI dùng OIDC/workload identity hoặc credential ngắn hạn.
- [ ] Pull request không đáng tin cậy không nhận cloud secrets.
- [ ] Quyền plan, apply và cleanup được giới hạn theo giai đoạn.
- [ ] State, saved plan, log và secret được bảo vệ.
- [ ] Resource test có run ID, owner và expiry.
- [ ] Có cleanup và xác minh tài nguyên còn sót sau test.
- [ ] Có budget, quota và giới hạn concurrency.
- [ ] Audit log liên kết commit, pipeline, identity, state và resource.

## 21. Kết luận

Môi trường Terraform test an toàn cần cô lập cloud account/project, network, dữ liệu, state và danh tính triển khai. Hãy ưu tiên static validation và mock provider khi không cần gọi API thật; chỉ dùng integration apply trong sandbox với state riêng và credential ngắn hạn có quyền tối thiểu. Tách quyền đọc/plan khỏi quyền apply/cleanup, bảo vệ backend và artifact như dữ liệu nhạy cảm, đồng thời không cấp secret cho pull request không đáng tin cậy.

Mỗi resource test cần có owner, run ID và thời hạn tồn tại; cleanup phải xác minh đúng phạm vi và kiểm tra tài nguyên còn sót. Khi kết hợp account isolation, workload identity, backend access control, policy, quota và audit log, nhóm có thể kiểm thử Terraform lặp lại mà giảm nguy cơ tác động production, lộ credential hoặc phát sinh tài nguyên ngoài kiểm soát.
