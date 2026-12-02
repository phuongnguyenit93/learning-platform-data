# Thực thi đúng mã nguồn, tham số và kết quả đã được phê duyệt

Trong quy trình Infrastructure as Code (IaC), một bản plan được review chỉ có giá trị khi bước apply thực thi đúng nội dung đã được xem xét. Nếu pipeline tạo plan từ một commit nhưng apply từ branch đã thay đổi, dùng bộ tham số khác, chuyển sang backend khác hoặc tải nhầm artifact, quyết định phê duyệt không còn gắn với thay đổi thực tế.

Mục tiêu của tích hợp CI/CD an toàn là giữ được mối liên kết có thể kiểm chứng giữa mã nguồn, phiên bản module/provider, tham số môi trường, state, plan, phê duyệt và kết quả apply. Mỗi bước cần ghi nhận định danh đầu vào và tạo ra artifact có nguồn gốc rõ ràng. Khi bất kỳ thành phần quan trọng nào thay đổi, pipeline phải đánh giá lại và yêu cầu review phù hợp.

## 1. Vì sao phải thực thi đúng nội dung đã được phê duyệt?

Một thay đổi IaC không chỉ được xác định bởi file `.tf`. Kết quả còn phụ thuộc vào:

- Commit và nội dung repository tại thời điểm tạo plan.
- Phiên bản Terraform/OpenTofu, provider và module.
- Các tệp biến, biến môi trường và tham số dòng lệnh.
- Workspace, backend, state và danh tính cloud.
- Dữ liệu mà data source/provider đọc được tại thời điểm plan.
- Policy, phê duyệt và artifact plan được tạo ra.

Nếu một yếu tố thay đổi giữa review và apply, kết quả thực tế có thể khác với điều người phê duyệt đã xem.

Ví dụ: pull request được review với `instance_type = "t3.small"`, nhưng pipeline apply lấy tệp biến production mới hơn có `instance_type = "m7i.large"`. Dù commit không đổi, tham số đã đổi và chi phí triển khai có thể khác đáng kể. Tương tự, nếu apply chạy `terraform plan` lại thay vì dùng saved plan đã duyệt, plan mới có thể chứa hành động replace hoặc destroy chưa được review.

## 2. Xác định bộ đầu vào của một lần triển khai

Trước khi chạy plan, pipeline cần xác định một bộ đầu vào đầy đủ. Có thể xem đây là “deployment input set” của một lần triển khai.

| Thành phần | Định danh cần ghi nhận | Cách giữ ổn định |
|---|---|---|
| Mã nguồn | Commit SHA và repository | Checkout đúng commit; không checkout lại branch mutable ở job apply |
| Module IaC | Registry version hoặc Git ref bất biến | Pin version/tag bất biến hoặc commit SHA |
| Terraform/OpenTofu | Phiên bản CLI | Cố định phiên bản trong toolchain |
| Provider | Phiên bản đã giải quyết | Commit `.terraform.lock.hcl` và kiểm tra checksum |
| Runtime CI | Container/runner image digest hoặc phiên bản image | Dùng image đã pin, tránh tag `latest` |
| Tham số môi trường | Tên và phiên bản tệp biến, hoặc digest của bộ tham số | Lưu trong Git hoặc artifact được quản lý và review |
| Bí mật | Secret reference và phiên bản/rotation metadata nếu phù hợp | Lấy từ secret manager bằng quyền ngắn hạn; không đưa secret value vào log |
| Root module/backend | Đường dẫn root module, workspace, backend key và account/project | Xác minh trước plan và apply |
| Policy | Policy bundle/version và kết quả đánh giá | Pin phiên bản và gắn kết quả với plan |

Không nhất thiết mọi giá trị phải được ghi nguyên văn vào báo cáo. Bí mật cần được tham chiếu bằng ID hoặc version, không in ra log. Tuy nhiên, pipeline cần đủ thông tin để chứng minh apply sử dụng đúng nguồn bí mật và đúng môi trường đã được phê duyệt.

## 3. Checkout đúng commit, không dựa vào branch có thể thay đổi

Tên branch như `main`, `release` hoặc `production` là tham chiếu có thể trỏ đến commit khác theo thời gian. Khi một job tạo plan và một job khác apply, pipeline nên truyền commit SHA đã được kiểm tra và checkout lại đúng SHA đó.

Quy trình nên đảm bảo:

1. Pull request được tạo từ một commit cụ thể.
2. Các kiểm tra và plan chạy trên commit đó.
3. Sau khi merge, pipeline ghi nhận commit SHA thực sự được merge.
4. Plan production được tạo từ commit đã merge hoặc commit release được chỉ định.
5. Job apply dùng cùng commit SHA và artifact tương ứng, không lấy nội dung mới nhất từ branch.

Nếu có commit mới được merge sau khi plan được tạo, pipeline không nên âm thầm dùng plan cũ cho một trạng thái mã khác. Hãy tạo plan mới, chạy policy lại và yêu cầu phê duyệt mới nếu nội dung thay đổi ảnh hưởng đến quyết định trước đó.

## 4. Khóa phiên bản công cụ, provider và module

Kết quả plan có thể thay đổi khi phiên bản Terraform, provider hoặc module thay đổi. Vì vậy, môi trường CI cần dùng toolchain có thể tái tạo.

Ví dụ khóa phiên bản Terraform:

```hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Ràng buộc phiên bản ở trên minh họa một khoảng tương thích, không cố định một bản cụ thể. `.terraform.lock.hcl` ghi nhận phiên bản provider đã được giải quyết và checksum; tệp này thường cần được commit để các lần chạy sử dụng cùng lựa chọn provider. Khi nâng cấp provider, tạo pull request riêng, review thay đổi schema và plan trước khi đưa vào pipeline production.

Với module bên ngoài, nên pin phiên bản registry hoặc Git ref bất biến. Tránh dùng nhánh Git thay đổi liên tục làm nguồn module cho một release đã được duyệt. Nếu dùng container runner, hãy pin image digest hoặc phiên bản đã kiểm soát thay vì chỉ dùng tag có thể bị cập nhật.

## 5. Quản lý tham số để tránh thay đổi giữa plan và apply

Tham số môi trường có thể đến từ `*.tfvars`, `TF_VAR_*`, tham số `-var`, hệ thống CI variables hoặc secret manager. Pipeline cần quy định nguồn nào được phép cung cấp từng giá trị và cách xử lý khi cùng một biến xuất hiện ở nhiều nguồn.

Một cấu trúc có thể tổ chức như sau:

```text
infra/
  modules/
  environments/
    dev/
      terraform.tfvars
    staging/
      terraform.tfvars
    production/
      terraform.tfvars
```

Các tệp biến không chứa bí mật có thể được version hóa trong Git để review cùng mã. Giá trị nhạy cảm nên lấy từ secret manager hoặc cơ chế biến được bảo vệ của CI/CD; không commit secret vào tệp biến.

Các kiểm soát cần có:

- Xác định rõ root module và đúng tệp biến của môi trường đích.
- Không để runner tái sử dụng biến hoặc tệp tạm từ job trước.
- Ghi nhận nguồn cung cấp các biến quan trọng và giá trị không nhạy cảm đã chọn.
- Không cho phép job apply tự thêm `-var` ngoài bộ tham số đã review.
- Nếu tham số thay đổi, tạo plan mới và đánh giá lại.
- Không in secret value, token hoặc private key vào log để chứng minh đầu vào.

Với các tham số quan trọng như account, region, CIDR, public access, instance size và backup retention, nên dùng validation và policy để phát hiện giá trị ngoài phạm vi được phép.

## 6. Dùng saved plan để gắn review với apply

Terraform hỗ trợ lưu kế hoạch bằng `-out` và áp dụng trực tiếp tệp plan đó. Đây là cách phổ biến để bảo đảm job apply thực thi đúng kế hoạch đã được review.

Ví dụ:

```bash
# Job plan
terraform init -input=false
terraform validate
terraform plan \
  -input=false \
  -var-file="environments/production/terraform.tfvars" \
  -out="tfplan"

# Job apply sau khi được phê duyệt
terraform apply -input=false "tfplan"
```

Job apply phải sử dụng đúng binary plan đã được tạo và phê duyệt. Không nên chạy lại `terraform apply` không có tên plan nếu mục tiêu là áp dụng đúng nội dung review; lệnh đó sẽ tạo và thực thi một kế hoạch mới theo trạng thái và đầu vào tại thời điểm chạy.

Saved plan gắn với trạng thái và đầu vào tại thời điểm tạo. Nếu state đã thay đổi, plan có thể bị từ chối là stale. Khi đó cần tạo plan mới, chạy lại policy và review. Không nên tìm cách bỏ qua kiểm tra stale hoặc ép áp dụng một plan không còn phù hợp.

Saved plan có thể chứa dữ liệu nhạy cảm. Hãy lưu trong artifact store có phân quyền, mã hóa và thời hạn lưu ngắn; không đính kèm plan vào pull request công khai hoặc in toàn bộ nội dung vào log.

## 7. Gắn phê duyệt với đúng plan và đúng môi trường

Phê duyệt cần chỉ rõ người duyệt đã xem thay đổi nào. Một trạng thái “approved” chung cho pipeline có thể không đủ nếu plan, tham số hoặc môi trường có thể thay đổi sau đó.

Bằng chứng phê duyệt nên liên kết với:

- Commit SHA và repository.
- Môi trường, account/project và root module.
- Plan artifact ID hoặc hash.
- Bộ tham số hoặc phiên bản cấu hình môi trường.
- Policy bundle/version và kết quả policy check.
- Người phê duyệt, thời điểm và lý do nếu cần.

Nếu plan được tạo lại, artifact hash thay đổi hoặc đầu vào quan trọng thay đổi, phê duyệt cũ không còn tự động áp dụng. Pipeline cần yêu cầu review lại theo chính sách.

Với production, nên dùng protected environment hoặc cơ chế approval tương đương. Người tạo thay đổi không nên tự phê duyệt thay đổi nhạy cảm của chính mình nếu quy định yêu cầu separation of duties.

## 8. Kiểm tra nguồn gốc artifact và tính toàn vẹn

Artifact của pipeline gồm saved plan, module package, image, báo cáo policy và bằng chứng kiểm thử. Mỗi artifact nên có định danh bất biến và thông tin nguồn gốc.

Các biện pháp hữu ích:

- Tạo checksum hoặc hash cho plan và artifact quan trọng.
- Gắn artifact với commit SHA, pipeline run ID và môi trường.
- Lưu artifact trong kho có kiểm soát quyền ghi/đọc và audit.
- Hạn chế ai có thể thay thế artifact sau khi review.
- Dùng chữ ký hoặc provenance attestation khi nền tảng hỗ trợ.
- Apply đúng artifact đã được xác minh, không tải một file có cùng tên từ nguồn không tin cậy.
- Giữ log về phiên bản toolchain, module và policy đã dùng.

Checksum giúp phát hiện artifact bị thay đổi so với giá trị đã ghi nhận, nhưng chỉ hữu ích khi nguồn chứa checksum cũng đáng tin cậy. Nếu cùng một tài khoản hoặc job có thể thay cả artifact lẫn checksum sau phê duyệt, cần bổ sung quyền tách biệt, chữ ký hoặc kho artifact bất biến.

## 9. Phân tách quyền giữa các job CI/CD

Pipeline thường có nhiều giai đoạn với yêu cầu quyền khác nhau:

| Job | Nhiệm vụ | Quyền nên có |
|---|---|---|
| Validate/test | Format, validate, lint, unit test | Đọc repository; không cần quyền cloud production |
| Plan | Đọc state và tài nguyên, tạo saved plan | Quyền đọc provider cần thiết và backend lock/read; không cần quyền apply nếu có thể tách |
| Policy | Phân tích plan và kiểm tra guardrail | Đọc plan artifact đã bảo vệ; không cần quyền thay đổi hạ tầng |
| Approval | Review plan và xác nhận thay đổi | Quyền xem bằng chứng và ghi nhận quyết định; không cần credential cloud |
| Apply | Áp dụng saved plan đã duyệt | Quyền ghi đúng tài nguyên/môi trường và backend cần thiết |
| Verify | Kiểm tra output, health và hành vi hệ thống | Ưu tiên quyền đọc; chỉ cấp quyền ghi nếu test cần và có cleanup |

Plan job có thể cần quyền đọc state và tạo/xóa lock backend; điều này không đồng nghĩa nó cần quyền thay đổi tài nguyên. Apply job cần quyền ghi nhưng chỉ trong phạm vi được giao. Tách các vai trò làm giảm khả năng một pull request không tin cậy có thể trực tiếp thay đổi production.

Ưu tiên OIDC federation hoặc workload identity để cấp credential ngắn hạn. Trust policy cần ràng buộc repository, branch/tag, audience và protected environment. Không cấp credential production cho pipeline từ fork hoặc branch chưa được tin cậy.

## 10. Ví dụ pipeline triển khai có kiểm soát

Một luồng tham khảo:

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Checkout commit SHA]
    B --> C[Format, validate, test]
    C --> D[Plan với toolchain và tham số đã pin]
    D --> E[Policy check trên saved plan]
    E --> F[Review đúng plan artifact]
    F --> G{Được phê duyệt?}
    G -->|Không| H[Yêu cầu sửa đổi]
    G -->|Có| I[Xác minh artifact, commit và environment]
    I --> J[Apply đúng saved plan]
    J --> K[Post-apply verification]
    K --> L[Lưu kết quả và provenance]
```

Một pipeline cần thực hiện các bước sau:

1. Checkout đúng commit và xác minh repository/ref.
2. Cài đúng phiên bản Terraform/OpenTofu, provider và module.
3. Nạp đúng tham số môi trường; xác thực backend, account và region.
4. Chạy format, validate, test và policy check phù hợp.
5. Tạo saved plan và lưu artifact an toàn.
6. Review plan, policy findings và phạm vi tài nguyên.
7. Gắn approval với plan hash, commit và môi trường.
8. Apply đúng saved plan bằng danh tính có quyền phù hợp.
9. Kiểm tra output, trạng thái tài nguyên và hành vi hệ thống.
10. Lưu bằng chứng và trạng thái triển khai.

## 11. Ví dụ kiểm tra tính nhất quán trước apply

Một job apply có thể xác minh metadata artifact trước khi gọi Terraform. Đoạn shell dưới đây chỉ minh họa logic; cách lấy metadata và hash phụ thuộc CI provider:

```bash
set -euo pipefail

# Các giá trị này được truyền từ metadata artifact đã được bảo vệ.
test "$(git rev-parse HEAD)" = "$APPROVED_COMMIT_SHA"
test "$DEPLOY_ENVIRONMENT" = "production"
test "$(sha256sum tfplan | cut -d ' ' -f 1)" = "$APPROVED_PLAN_SHA256"

# Áp dụng đúng saved plan đã được review.
terraform apply -input=false tfplan
```

Ví dụ này giả định biến metadata đến từ một nguồn tin cậy và job đã checkout đúng commit. Nếu người dùng có thể tự đặt `APPROVED_PLAN_SHA256` hoặc thay cả plan lẫn metadata, phép so sánh không tạo ra ranh giới tin cậy. Trong hệ thống thật, metadata phê duyệt nên được bảo vệ bởi CI platform hoặc hệ thống artifact/provenance độc lập với job tải artifact.

Không đưa secret vào biến được in ra log. Các lệnh kiểm tra nên chỉ xuất kết quả boolean hoặc định danh không nhạy cảm.

## 12. Xử lý khi đầu vào hoặc artifact thay đổi

Trong quy trình triển khai, có thể xảy ra các trường hợp:

| Thay đổi phát hiện được | Hành động phù hợp |
|---|---|
| Có commit mới sau khi plan được tạo | Checkout commit mới, tạo plan và review lại |
| Module/provider version thay đổi | Khởi tạo lại, tạo plan mới và chạy policy/test lại |
| Tệp biến hoặc biến môi trường thay đổi | Xác định nguồn override, tạo plan mới và yêu cầu approval mới nếu ảnh hưởng |
| State thay đổi bởi một lần apply khác | Không dùng plan stale; tạo plan mới |
| Plan hash không khớp approval record | Dừng apply và điều tra artifact/provenance |
| Backend, workspace hoặc account không đúng | Dừng ngay trước khi gọi provider; xác minh môi trường đích |
| Policy bundle thay đổi sau review | Chạy lại policy trên plan và đánh giá lại quyết định |
| Secret version thay đổi | Xác định tác động; nếu secret là đầu vào ảnh hưởng resource/plan, tạo plan và review lại |

Không nên tiếp tục chỉ vì tên artifact vẫn là `tfplan` hoặc trạng thái pull request vẫn là approved. Tên file và trạng thái chung không chứng minh nội dung artifact còn giống bản đã được duyệt.

## 13. Xác minh sau apply và lưu bằng chứng

Apply thành công chỉ xác nhận công cụ đã hoàn thành các thao tác theo plan. Pipeline cần kiểm tra:

- Output có đúng resource ID/endpoint và đúng môi trường không?
- Provider có báo tài nguyên ở trạng thái mong muốn không?
- DNS, TLS, network và IAM có hoạt động theo thiết kế không?
- Health/readiness check và smoke test có đạt không?
- Metric, log và alert có cho thấy hệ thống ổn định không?
- Có drift hoặc thay đổi ngoài dự kiến ngay sau apply không?

Bằng chứng triển khai nên liên kết commit SHA, plan hash, module/provider version, parameter set ID, policy result, approval identity, pipeline run ID và kết quả xác minh. Không nhúng state, saved plan hoặc secret vào báo cáo không được bảo vệ.

## 14. Những lỗi thường gặp khi tích hợp CI/CD với IaC

| Lỗi | Hệ quả | Cách kiểm soát |
|---|---|---|
| Plan từ commit A, apply từ branch mới nhất | Apply nội dung chưa được review | Checkout và xác minh commit SHA |
| Tạo plan lại ở job apply | Hành động thực thi khác bản đã duyệt | Apply saved plan đã review |
| Job apply dùng tệp biến khác | Thay đổi cấu hình ngoài dự kiến | Pin bộ tham số và xác minh nguồn override |
| Dùng module/provider chưa pin | Kết quả plan có thể thay đổi giữa các lần chạy | Pin version và commit lock file |
| Approval chỉ gắn với pipeline, không gắn plan | Artifact có thể thay đổi sau phê duyệt | Gắn approval với plan hash và metadata |
| Artifact có thể bị ghi đè | Apply nhầm nội dung | Kho artifact có kiểm soát, checksum/signature |
| Plan job có quyền apply | Pull request không tin cậy có thể thay đổi hạ tầng | Tách quyền plan/apply |
| Dùng cùng credential cho mọi môi trường | Sự cố dev có thể ảnh hưởng production | Role riêng và credential ngắn hạn |
| Bỏ qua stale plan hoặc policy failure | Thực thi kế hoạch không còn hợp lệ | Dừng, tạo plan mới và review lại |
| Không xác minh sau apply | Hạ tầng tạo xong nhưng dịch vụ không hoạt động | Post-apply tests và observability |

## 15. Danh sách kiểm tra trước khi bật pipeline apply

- [ ] Commit SHA được xác định và giữ nguyên từ plan đến apply.
- [ ] Terraform/OpenTofu, provider, module và runner image được pin phiên bản.
- [ ] Bộ tham số môi trường được xác định, review và bảo vệ.
- [ ] Backend, workspace, account/project và region được xác minh ở cả plan và apply.
- [ ] Saved plan được lưu trong artifact store có kiểm soát và có định danh/hash.
- [ ] Policy check chạy trên đúng saved plan sẽ được apply.
- [ ] Approval gắn với commit, plan hash, môi trường và policy result.
- [ ] Thay đổi đầu vào hoặc state làm mất hiệu lực plan/approval theo quy tắc đã định.
- [ ] Job plan, policy, approval, apply và verify có quyền riêng phù hợp.
- [ ] Credential ngắn hạn và trust policy CI được giới hạn theo repository/ref/environment.
- [ ] Job apply xác minh artifact trước khi thực thi và dùng đúng saved plan.
- [ ] Có post-apply verification và lưu provenance/bằng chứng không chứa bí mật.

CI/CD chỉ tạo ra quy trình IaC đáng tin cậy khi quyết định phê duyệt được gắn với chính xác những gì sẽ chạy. Giữ nguyên commit, phiên bản công cụ, bộ tham số, backend và saved plan giúp tránh việc pipeline vô tình thực thi một thay đổi khác. Kết hợp định danh artifact, phê duyệt có phạm vi, quyền tối thiểu và xác minh sau apply giúp mỗi lần triển khai có thể kiểm chứng từ nguồn mã đến trạng thái hạ tầng cuối cùng.
