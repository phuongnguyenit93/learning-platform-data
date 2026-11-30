# Cập nhật phụ thuộc có kiểm soát bằng terraform init -upgrade

## 1. Vì sao cần kiểm soát việc nâng cấp phụ thuộc?

Một Terraform root module có thể phụ thuộc vào nhiều provider và module. Provider cung cấp các resource/data source để làm việc với nền tảng cloud; module đóng gói cấu hình có thể tái sử dụng. Khi các phụ thuộc được nâng cấp, schema, default, validation hoặc cách provider gọi API có thể thay đổi. Một lần nâng cấp vì thế có thể làm plan khác đi, khiến resource được cập nhật, thay thế hoặc xóa.

`terraform init -upgrade` giúp chọn phiên bản mới hơn cho các provider và module trong phạm vi version constraint đã khai báo. Lệnh này hữu ích khi nhóm chủ động cập nhật phụ thuộc, nhưng không nên chạy như một bước vô điều kiện trước mọi lần apply. Cần xác định phiên bản đích, review thay đổi dependency, kiểm thử plan và chỉ triển khai sau khi đánh giá tác động.

Quy trình nâng cấp có kiểm soát cần trả lời được:

- Phụ thuộc nào sẽ được cập nhật và vì sao?
- Phiên bản mới có nằm trong phạm vi hỗ trợ của root module và module con không?
- Provider lock file thay đổi như thế nào?
- Module Registry hoặc Git source được chọn ở phiên bản/ref nào?
- Plan có thay đổi resource address, replacement, destroy hoặc quyền truy cập không?
- Các môi trường thấp đã được kiểm thử trước production chưa?
- Có thể quay lại phiên bản trước ở giai đoạn nào và cần giữ bằng chứng gì?

## 2. Phân biệt các loại phiên bản

Không phải mọi dependency đều được quản lý theo cùng một cách:

| Thành phần | Cách xác định phiên bản | Nơi kiểm soát chính |
| --- | --- | --- |
| Terraform CLI | `required_version` và công cụ cài đặt CLI | Môi trường chạy/CI image/toolchain |
| Provider | `required_providers` và version constraint | `.terraform.lock.hcl` của root module |
| Module từ Registry | `version` trong module block | Version constraint trong HCL; không có module selection trong provider lock file |
| Module từ Git | `ref` trong source URL | Tag hoặc commit ref trong module block |
| Module local | Đường dẫn `source` | Nội dung repository tại đường dẫn đó |
| Backend | Khối `backend` hoặc cấu hình backend | Cấu hình backend và quy trình `terraform init` riêng |

Điểm cần nhớ: `.terraform.lock.hcl` khóa lựa chọn provider, không khóa phiên bản module. Module Registry cần được pin bằng `version` constraint; Git module cần dùng ref phù hợp. Terraform CLI cũng được quản lý riêng và không tự nâng cấp chỉ vì chạy `terraform init -upgrade`.

## 3. terraform init và terraform init -upgrade khác nhau thế nào?

Lệnh thông thường:

```bash
terraform init
```

`terraform init` khởi tạo thư mục làm việc, cài provider và tải module cần thiết. Với provider, nếu root module đã có `.terraform.lock.hcl`, Terraform sử dụng lựa chọn phiên bản đã khóa khi lựa chọn đó vẫn thỏa mãn constraint hiện tại. Điều này giúp các lần khởi tạo tiếp theo nhất quán hơn.

Khi cần chủ động cập nhật dependency:

```bash
terraform init -upgrade
```

`-upgrade` yêu cầu Terraform xem xét các phiên bản mới hơn thỏa mãn version constraint cho provider và module. Đối với provider, Terraform có thể chọn phiên bản mới thay cho lựa chọn đang ghi trong lock file và cập nhật `.terraform.lock.hcl`. Đối với module, Terraform tải phiên bản phù hợp mới theo source/version constraint đã khai báo.

Lệnh này không sửa version constraint trong HCL. Nếu constraint giới hạn provider dưới `6.0`, `-upgrade` không tự chuyển provider sang `6.x`. Nếu muốn mở rộng phạm vi, cần thay đổi constraint có chủ đích, review và kiểm thử riêng.

Lệnh cũng không tự apply resource. Nó cập nhật dependency được cài trong thư mục làm việc và có thể cập nhật lock file; thay đổi hạ tầng chỉ xảy ra ở bước apply. Dù vậy, phiên bản dependency mới có thể làm plan khác đi nên cần review trước khi triển khai.

## 4. Khai báo version constraint cho provider

Provider version constraint được khai báo trong `required_providers`:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40, < 6.0"
    }
  }
}
```

Ví dụ này cho phép Terraform chọn phiên bản AWS provider từ `5.40.0` trở lên nhưng nhỏ hơn `6.0.0`, tùy cách diễn giải constraint và phiên bản có sẵn. `required_version` là ràng buộc Terraform CLI, còn `required_providers` là ràng buộc provider.

Một số toán tử thường dùng:

| Constraint | Ý nghĩa |
| --- | --- |
| `= 5.42.0` | Chỉ chấp nhận đúng phiên bản 5.42.0 |
| `>= 5.40.0` | Chấp nhận phiên bản từ 5.40.0 trở lên |
| `< 6.0.0` | Chấp nhận phiên bản nhỏ hơn 6.0.0 |
| `~> 5.40` | Chấp nhận từ 5.40.0 đến trước 6.0.0 |
| `~> 5.40.0` | Chấp nhận từ 5.40.0 đến trước 5.41.0 |

Toán tử `~>` là pessimistic constraint. Số thành phần phiên bản được ghi có ảnh hưởng đến giới hạn trên, vì vậy cần viết đúng mức độ mở rộng mong muốn.

Không nên đặt constraint quá rộng mà chưa kiểm thử, cũng không nên khóa cứng mọi provider ở một patch version nếu không có yêu cầu cụ thể. Một constraint có giới hạn major rõ ràng thường giúp nhận bản vá và cập nhật tương thích trong khi yêu cầu review riêng khi có major release.

## 5. Vai trò của .terraform.lock.hcl

Root module có thể có tệp `.terraform.lock.hcl` để ghi nhận lựa chọn provider cụ thể và các checksum xác minh gói provider. Ví dụ rút gọn:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.42.0"
  constraints = ">= 5.40, < 6.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

Đây là ví dụ minh họa; không tự viết hoặc sửa checksum bằng tay. Terraform tạo và cập nhật lock file khi khởi tạo dependency. Tệp này nên được commit cùng root module để các thành viên và CI sử dụng cùng lựa chọn provider.

Lock file giúp bảo đảm tính nhất quán của provider package và kiểm tra checksum. Nó không chứng minh cấu hình an toàn, không khóa module Registry và không thay thế việc pin phiên bản Terraform CLI.

Khi chạy `terraform init -upgrade`, hãy xem diff của `.terraform.lock.hcl` để biết provider nào đổi phiên bản và checksum nào được cập nhật. Nếu lock file thay đổi ngoài dự kiến, cần tìm nguyên nhân trước khi commit.

## 6. Module version không được khóa trong provider lock file

Module Registry khai báo source và version constraint ngay trong module block:

```hcl
module "network" {
  source  = "example/network/aws"
  version = "~> 2.3"

  name       = "catalog-staging"
  cidr_block = "10.70.0.0/16"
}
```

Với `version = "~> 2.3"`, Terraform có thể chọn các bản phát hành tương thích trong nhánh `2.x` theo constraint; lệnh `init -upgrade` có thể tải bản mới nhất thỏa mãn constraint. Nếu muốn khóa chính xác một bản Registry, có thể dùng version cụ thể như `2.3.4`.

Git module dùng ref trong source URL:

```hcl
module "network" {
  source = "git::https://github.com/example/terraform-network.git?ref=v2.3.4"
}
```

Tag phát hành giúp dễ đọc và quản lý, nhưng cần chính sách không di chuyển tag sau khi phát hành. Với yêu cầu tái lập nghiêm ngặt, có thể pin commit SHA bất biến. Nếu dùng branch như `ref=main`, nội dung có thể thay đổi theo thời gian và lần `init -upgrade` sau có thể lấy mã khác.

Local module source như `../../modules/network` lấy nội dung từ repository tại đường dẫn đó, không có trường `version`. Khi nội dung local thay đổi, cần review diff của mã nguồn và plan như các thay đổi module khác.

## 7. Chọn phạm vi nâng cấp trước khi chạy lệnh

Trước khi dùng `-upgrade`, xác định mục tiêu rõ ràng:

- Chỉ nâng patch/minor của một provider trong major đang hỗ trợ.
- Nâng module Registry lên bản phát hành mới trong cùng major.
- Nâng provider và module cùng lúc theo một đợt dependency maintenance.
- Đánh giá một major provider mới trong nhánh thử nghiệm.
- Cập nhật ref Git tới tag hoặc commit mới.

Không nên gom quá nhiều thay đổi không liên quan vào một PR. Nếu provider major và module major cùng đổi, rất khó xác định dependency nào gây ra khác biệt trong plan hoặc lỗi test.

Một cách kiểm soát tốt là nâng cấp từng nhóm phụ thuộc, chạy test và review kết quả, sau đó mới chuyển sang nhóm tiếp theo. Với module có nhiều provider hoặc nhiều module con, có thể chia thành nhiều PR để giảm phạm vi rủi ro.

## 8. Quy trình nâng cấp provider có kiểm soát

Quy trình đề xuất cho provider:

1. Tạo nhánh riêng cho dependency update.
2. Kiểm tra `required_providers` và phiên bản hiện tại trong `.terraform.lock.hcl`.
3. Đọc changelog của provider giữa phiên bản hiện tại và phiên bản đích.
4. Xác nhận phiên bản mới vẫn nằm trong dải tương thích của Terraform CLI và module con.
5. Chạy `terraform init -upgrade` trong root module cần cập nhật.
6. Review diff `.terraform.lock.hcl` và xác nhận chỉ provider dự kiến thay đổi.
7. Chạy `terraform validate`, test module và plan trong môi trường phù hợp.
8. Kiểm tra resource replacement, destroy, thuộc tính đổi default và hành vi provider.
9. Commit lock file cùng thay đổi có chủ đích.
10. Merge sau khi CI và review đạt yêu cầu.

Ví dụ:

```bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

`terraform providers` hiển thị cây phụ thuộc provider trong cấu hình. Lệnh này giúp xác định module nào yêu cầu provider nào khi xảy ra xung đột version constraint.

Không apply chỉ vì `terraform init -upgrade` hoàn tất thành công. Init chỉ chứng minh dependency có thể được giải quyết và cài đặt; plan mới cho thấy tác động lên state và tài nguyên.

## 9. Quy trình nâng cấp module có kiểm soát

Đối với module Registry hoặc Git:

1. Xác định module source và phiên bản/ref đang sử dụng.
2. Đọc changelog, release notes và upgrade guide của module.
3. Kiểm tra thay đổi input/output, default, provider requirements và resource address.
4. Cập nhật version constraint hoặc Git ref trong module block.
5. Chạy `terraform init -upgrade` để tải module theo source/version mới.
6. Kiểm tra các module được tải và diff HCL của root module.
7. Chạy validate, examples/tests và plan.
8. Kiểm tra `moved` blocks, thay đổi địa chỉ state, replacement và destroy.
9. Thử nghiệm ở dev/staging trước production.
10. Ghi lại phiên bản cũ/mới và các bước migration cần thiết.

Lưu ý: `.terraform.lock.hcl` không ghi lựa chọn phiên bản module. Để biết chính xác module nào được dùng, cần kiểm soát source/version trong HCL và lưu thông tin dependency trong quy trình build/release nếu cần.

Nếu module dùng Git branch thay vì tag/commit, cần hiểu rằng nội dung có thể thay đổi mà source URL không đổi. Đối với triển khai production, ưu tiên ref bất biến và review thay đổi mã nguồn module.

## 10. Khi nào không nên dùng -upgrade?

Không chạy `terraform init -upgrade` như thói quen trong mỗi pipeline plan/apply production. Nếu mục tiêu là tái lập môi trường đã được review, pipeline nên dùng lock file đã commit và chạy `terraform init` bình thường.

Các tình huống không nên nâng cấp tự động:

- Chỉ cần khởi tạo lại workspace với các provider đã khóa.
- Chạy production apply từ commit đã được phê duyệt.
- Chưa review changelog hoặc tác động của phiên bản mới.
- Chưa có kiểm thử cho provider/module mới.
- CI có thể tự chọn phiên bản mới nhất trong constraint và làm plan thay đổi bất ngờ.
- Lock file thay đổi ngoài PR hoặc không có người chịu trách nhiệm review.

Trong CI, có thể dùng chế độ chỉ đọc lock file:

```bash
terraform init -lockfile=readonly
```

Chế độ này ngăn Terraform ghi thay đổi vào lock file trong lần init và giúp phát hiện khi dependency selection cần được cập nhật. Quy trình nâng cấp nên chạy riêng trong PR dependency update, cập nhật lock file, review và commit trước khi pipeline triển khai dùng chế độ readonly.

## 11. Kiểm tra tác động sau khi nâng cấp

Sau khi dependency được cập nhật, không chỉ xem lệnh init có thành công. Cần đánh giá các lớp:

| Lớp | Điều cần kiểm tra |
| --- | --- |
| Cấu hình | `terraform validate` và các validation của module có đạt không? |
| Provider schema | Thuộc tính resource/data source có bị đổi tên, bỏ hoặc đổi kiểu không? |
| Default | Giá trị mặc định mới có làm thay đổi hạ tầng hiện hữu không? |
| Resource lifecycle | Có resource nào bị replacement hoặc destroy không? |
| State | Có thay đổi resource address hoặc yêu cầu migration không? |
| API behavior | Provider mới có thay đổi cách gọi API hoặc xử lý lỗi không? |
| Output | Output có đổi tên, kiểu hoặc giá trị không? |
| Bảo mật | Quyền IAM, encryption, network hoặc secret có thay đổi không? |
| Chi phí | Có resource mới hoặc thay đổi capacity/tính phí không? |

Đặc biệt, provider mới có thể làm rõ hoặc thay đổi cách đọc một thuộc tính từ API, dẫn đến plan phát hiện drift. Cần xác định đó là thay đổi thật trên cloud, thay đổi cách provider biểu diễn dữ liệu hay thay đổi cấu hình mong muốn.

## 12. Kiểm tra checksum cho nhiều nền tảng

Provider lock file chứa checksum để xác minh provider package. Nếu nhóm chạy Terraform trên nhiều hệ điều hành/kiến trúc, cần bảo đảm lock file có checksum phù hợp với các nền tảng đó.

Có thể dùng `terraform providers lock` để bổ sung checksum cho các platform mục tiêu:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

Lệnh này tải hoặc xác minh thông tin checksum từ nguồn provider phù hợp và cập nhật lock file. Review diff trước khi commit. Không tự thêm hash không xác minh hoặc lấy checksum từ nguồn không đáng tin cậy.

Việc thêm platform checksum không nhất thiết nâng phiên bản provider. Nó giúp các máy/runner trên các nền tảng được liệt kê cài cùng provider version đã khóa.

## 13. Xử lý xung đột version constraint

Một root module có thể gọi nhiều module con, mỗi module con lại yêu cầu dải provider khác nhau. Terraform cần tìm một phiên bản thỏa mãn tất cả các constraint. Nếu không có phiên bản chung, `terraform init` sẽ báo lỗi.

Ví dụ:

```hcl
# Root module
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

Nếu một module con yêu cầu `>= 6.0`, không có phiên bản AWS provider nào thỏa mãn đồng thời hai dải. `-upgrade` không thể tự giải quyết xung đột logic này.

Quy trình xử lý:

1. Chạy `terraform providers` để xem module nào đưa ra constraint.
2. Đọc yêu cầu tương thích của module con.
3. Xác định có thể nâng module con, giữ provider cũ hoặc thay đổi root constraint không.
4. Kiểm tra các module khác và phạm vi hỗ trợ của provider.
5. Tạo PR thay đổi constraint/module version có chủ đích.
6. Chạy lại init, test và plan để xác nhận giải pháp.

Không xóa lock file để “thử lại” khi constraint đang xung đột. Lock file ghi nhận lựa chọn phiên bản; nó không tạo ra xung đột constraint giữa các module.

## 14. Backend migration không phải dependency upgrade

`terraform init -upgrade` tập trung nâng cấp provider và module. Nó không phải cách thay đổi backend hoặc di chuyển state.

Khi cấu hình backend thay đổi, Terraform có thể yêu cầu `-reconfigure` hoặc `-migrate-state` tùy mục đích:

- `terraform init -reconfigure` khởi tạo lại backend theo cấu hình mới mà không di chuyển state từ backend cũ.
- `terraform init -migrate-state` yêu cầu Terraform di chuyển state sang backend mới theo quy trình migration.

Đây là các thao tác có tác động đến nơi lưu state, quyền truy cập và locking. Không gộp backend migration vào một PR nâng provider/module nếu không cần thiết. Hãy có backup, xác minh nguồn/đích, kiểm tra workspace và plan sau migration.

## 15. Rollback khi nâng cấp dependency gây vấn đề

Nếu phát hiện vấn đề trước khi apply:

1. Dừng pipeline triển khai.
2. Giữ lại log, plan và diff lock file để điều tra.
3. Khôi phục version constraint/module ref và `.terraform.lock.hcl` về phiên bản đã biết tốt trong nhánh sửa lỗi.
4. Chạy `terraform init` để cài lại dependency theo lock file/constraint đã khôi phục.
5. Chạy validate, test và plan để xác nhận không còn thay đổi ngoài dự kiến.
6. Review lại trước khi tiếp tục triển khai.

Nếu dependency mới đã được apply vào hạ tầng, quay lại phiên bản cũ không tự đảo ngược các thay đổi resource hoặc state. Provider cũ có thể không hiểu state/thuộc tính mới hoặc lập kế hoạch thay đổi ngược. Cần đánh giá plan, changelog và khả năng tương thích trước khi downgrade; đôi khi forward-fix an toàn hơn rollback.

Giữ lại lock file và module ref trước nâng cấp, plan đã duyệt, apply log và bản backup state theo chính sách. Không chỉnh sửa state thủ công chỉ để làm phiên bản cũ hoạt động trở lại.

## 16. Tổ chức dependency update trong CI/CD

Một pipeline có thể chia thành hai luồng:

**Luồng triển khai thông thường:**

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

Luồng này dùng dependency selection đã được commit và review. Sau đó plan được phê duyệt và apply đúng saved plan theo quy trình môi trường.

**Luồng cập nhật dependency:**

```bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan -out=tfplan
```

Luồng này chạy trong nhánh/PR riêng. Người review kiểm tra `.terraform.lock.hcl`, module version/ref, changelog, test result và plan. Chỉ merge khi thay đổi đã được chấp thuận.

Automation có thể tạo PR định kỳ để đề xuất dependency update, nhưng không nên tự merge hoặc apply mọi bản nâng cấp mà không xét mức độ rủi ro. Provider/module mới có thể thay đổi resource lifecycle hoặc hành vi API.

## 17. Ví dụ thực hành nâng provider có kiểm soát

Giả sử root module đang dùng AWS provider `5.42.0`, với constraint `>= 5.40, < 6.0`. Nhóm muốn nhận bản cập nhật mới trong major `5.x`.

Quy trình thực hành:

1. Tạo nhánh `chore/upgrade-aws-provider`.
2. Ghi lại version hiện tại trong `.terraform.lock.hcl`.
3. Đọc release notes từ `5.42.0` đến phiên bản mới dự kiến.
4. Chạy `terraform init -upgrade`.
5. Kiểm tra diff lock file để xác nhận AWS provider đã đổi đúng phạm vi.
6. Chạy `terraform providers` và `terraform validate`.
7. Chạy module/example tests và tạo plan trong môi trường dev.
8. Kiểm tra replacement, destroy, IAM, network, encryption và output.
9. Commit HCL/lock file có liên quan vào PR và yêu cầu review.
10. Sau khi merge, pipeline triển khai thông thường dùng `terraform init -lockfile=readonly` và apply saved plan đã duyệt.

Các phiên bản và tên nhánh trong ví dụ chỉ minh họa. Hãy thay bằng phiên bản thực tế được tổ chức hỗ trợ. Nếu muốn nâng sang major `6.x`, cần đánh giá constraint, changelog và compatibility riêng, không chỉ bỏ giới hạn `< 6.0` rồi chạy init.

## 18. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chạy `init -upgrade` trước mọi apply | Dependency có thể đổi ngoài PR đã review | Dùng init bình thường và lock file đã commit cho triển khai |
| Nghĩ lock file khóa module | Module Registry có thể được cập nhật theo constraint | Pin module bằng `version` hoặc Git ref bất biến |
| Xóa `.terraform.lock.hcl` để cập nhật | Mất lựa chọn provider đã được review | Dùng `terraform init -upgrade` và review diff lock file |
| Constraint quá rộng | Có thể nhận phiên bản chưa kiểm thử | Công bố dải hỗ trợ có căn cứ và kiểm tra ma trận |
| Constraint quá hẹp | Bỏ lỡ bản vá hoặc gây xung đột với module con | Điều chỉnh constraint theo compatibility evidence |
| Gộp nhiều major upgrade trong một PR | Khó xác định nguyên nhân plan/test thay đổi | Tách provider, module và major upgrade thành các bước |
| Không đọc changelog | Bỏ sót breaking change hoặc hành vi mới | Đọc release notes và migration guide trước nâng cấp |
| Chỉ kiểm tra init thành công | Không phát hiện replacement/destroy trong plan | Chạy test và review plan đầy đủ |
| Dùng Git branch thay vì ref bất biến | Cùng source URL có thể tải nội dung khác ở lần sau | Pin tag phát hành có chính sách bất biến hoặc commit SHA |
| Nhầm backend migration với upgrade | Có thể tác động nhầm vị trí state | Tách quy trình `-reconfigure`/`-migrate-state` và backup |

## 19. Checklist trước khi merge dependency upgrade

- [ ] Mục tiêu và phạm vi nâng cấp đã được nêu trong PR.
- [ ] Terraform CLI version được quản lý riêng và vẫn đáp ứng `required_version`.
- [ ] Provider constraints được xem xét cùng yêu cầu của module con.
- [ ] Module Registry version hoặc Git ref được pin rõ ràng.
- [ ] Đã đọc changelog/release notes của dependency được nâng cấp.
- [ ] `terraform init -upgrade` chạy trong nhánh cập nhật riêng.
- [ ] Diff `.terraform.lock.hcl` chỉ chứa provider selection/checksum dự kiến.
- [ ] Đã kiểm tra module source/version vì module không được ghi trong provider lock file.
- [ ] Format, validate, module tests và examples đạt.
- [ ] Plan đã được review về replacement, destroy, security và cost.
- [ ] Đã thử nghiệm ở môi trường thấp trước production.
- [ ] Có phương án rollback/forward-fix và backup phù hợp.
- [ ] Pipeline triển khai thông thường dùng lock file đã commit, không tự upgrade.

## 20. Kết luận

`terraform init -upgrade` là công cụ để chủ động chọn phiên bản mới hơn cho provider và module trong phạm vi version constraint. Với provider, lệnh có thể cập nhật lựa chọn và checksum trong `.terraform.lock.hcl`; với module, phiên bản được chọn theo `version` constraint của Registry hoặc Git ref. Provider lock file không khóa module và lệnh này không nâng cấp Terraform CLI.

Hãy thực hiện nâng cấp trong nhánh/PR riêng, đọc changelog, kiểm tra constraint và lock file, chạy validate/test/plan rồi đánh giá replacement, destroy, bảo mật và chi phí. Trong pipeline triển khai thông thường, dùng lock file đã commit với `terraform init -lockfile=readonly` để giữ dependency selection ổn định. Khi nâng cấp theo từng bước có review và bằng chứng, nhóm có thể nhận bản vá và tính năng mới mà vẫn kiểm soát được tác động lên hạ tầng.
