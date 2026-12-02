# Lịch nâng cấp công cụ, provider và thành phần dùng chung

Hệ thống Infrastructure as Code (IaC) phụ thuộc vào nhiều thành phần có vòng đời phát hành riêng: Terraform CLI, provider, module dùng chung, policy, plugin và các công cụ kiểm tra trong pipeline. Nếu mỗi nhóm tự nâng cấp vào một thời điểm khác nhau, cùng một mã có thể tạo ra kết quả khác nhau giữa máy cá nhân và CI/CD. Ngược lại, giữ mọi thành phần ở phiên bản cũ quá lâu có thể khiến tổ chức bỏ lỡ bản vá bảo mật, sửa lỗi và khả năng tương thích mới.

Một lịch nâng cấp có quản trị giúp tổ chức biết đang dùng phiên bản nào, thành phần nào sắp hết hỗ trợ, ai chịu trách nhiệm đánh giá và khi nào thay đổi được triển khai. Lịch này cần cân bằng giữa tính ổn định và nhu cầu cập nhật, đồng thời cung cấp quy trình kiểm thử, phê duyệt và phục hồi rõ ràng.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, quản trị phiên bản giúp các nhóm duy trì cấu hình có thể tái lập, giảm drift giữa môi trường và phối hợp thay đổi module/provider dùng chung. Bài viết tập trung vào cách lập inventory, pin phiên bản, xây dựng lịch nâng cấp và triển khai nâng cấp theo từng giai đoạn.

## 1. Những thành phần cần quản lý phiên bản

Một repository IaC có thể sử dụng nhiều loại dependency. Mỗi loại có cách khai báo, khóa phiên bản và rủi ro nâng cấp khác nhau.

| Thành phần | Ví dụ | Cách quản lý phiên bản thường dùng |
|---|---|---|
| IaC CLI | Terraform CLI hoặc OpenTofu CLI | Pin phiên bản trong cấu hình công cụ, image runner hoặc version manager |
| Provider | AWS, Azure, Google Cloud provider | `required_providers`, version constraint và dependency lock file |
| Module | Network, IAM, database, logging module | Registry version hoặc Git tag/commit được xác định rõ |
| Policy | OPA/Rego, Sentinel, policy bundle | Version control, test và release version riêng |
| Công cụ kiểm tra | TFLint, Checkov, Trivy | Pin phiên bản binary, container image hoặc action |
| Pipeline/runtime | Runner image, action, plugin, script | Pin image/action và quản lý thay đổi theo release |
| Shared component | Module nền tảng, template hoặc wrapper | Owner, versioning, changelog và chính sách tương thích |

Không nên coi tất cả các thành phần này được khóa bởi một file duy nhất. Ví dụ, `.terraform.lock.hcl` khóa lựa chọn provider và checksum tương ứng; nó không khóa phiên bản Terraform CLI hoặc phiên bản của các remote module.

## 2. Vì sao cần lịch nâng cấp có quản trị?

Nâng cấp có thể mang lại:

- bản vá bảo mật cho CLI, provider và công cụ phụ trợ;
- sửa lỗi provider/API, cải thiện độ ổn định và hiệu năng;
- hỗ trợ dịch vụ, thuộc tính hoặc tính năng mới của nền tảng cloud;
- cải thiện schema, diagnostics và trải nghiệm phát triển;
- loại bỏ dependency đã hết hỗ trợ hoặc không còn tương thích;
- chuẩn hóa môi trường chạy giữa máy phát triển và CI/CD.

Nhưng nâng cấp không được kiểm soát có thể gây:

- thay đổi schema hoặc default khiến plan xuất hiện nhiều diff;
- provider thay đổi cách đọc, ghi hoặc chuyển đổi state;
- module mới thay đổi input/output hoặc hành vi tài nguyên;
- pipeline chạy phiên bản CLI khác với phiên bản đã dùng để review;
- một thay đổi shared module ảnh hưởng đồng thời nhiều dịch vụ;
- rollback khó khăn nếu state hoặc tài nguyên đã được cập nhật theo phiên bản mới.

Lịch nâng cấp biến hoạt động cập nhật thành quy trình có thể dự đoán: có inventory, có owner, có thời hạn xem xét và có bằng chứng kiểm thử trước khi phát hành.

## 3. Lập inventory phiên bản và xác định owner

Không thể quản lý những dependency mà tổ chức không biết mình đang dùng. Bước đầu tiên là lập danh sách thành phần theo repository, root module, môi trường và nhóm sở hữu.

Thông tin inventory nên có:

- tên thành phần, loại và nguồn phân phối;
- phiên bản hiện tại và constraint đang khai báo;
- phiên bản mới nhất được tổ chức cho phép hoặc khuyến nghị;
- repository, root module và môi trường đang sử dụng;
- owner chịu trách nhiệm đánh giá và nâng cấp;
- ngày cập nhật gần nhất và kỳ nâng cấp dự kiến;
- trạng thái hỗ trợ, deprecation và advisory bảo mật liên quan;
- dependency hoặc module khác bị ảnh hưởng;
- kết quả kiểm thử và trạng thái triển khai theo môi trường.

Ví dụ một bảng inventory:

| Thành phần | Phiên bản hiện tại | Phiên bản mục tiêu | Owner | Phạm vi | Trạng thái |
|---|---|---|---|---|---|
| Terraform CLI | 1.6.x | 1.8.x | Platform | Các root module | Đang đánh giá |
| AWS provider | 5.x | 5.y | Cloud foundation | Network, compute | Đã kiểm thử staging |
| Network module | 2.3.0 | 2.4.0 | Network team | Dev, staging, prod | Chờ rollout |
| TFLint | 0.x | 0.y | Developer platform | CI pipelines | Đã lên lịch |

Các số phiên bản trong bảng chỉ minh họa cách ghi nhận, không phải khuyến nghị phiên bản hiện tại. Inventory thực tế cần được tạo từ lock file, cấu hình module, pipeline và hệ thống quản lý dependency của tổ chức.

### Xác định nguồn sự thật

Nên thống nhất nơi lưu inventory hoặc dashboard dependency để các nhóm không duy trì nhiều danh sách mâu thuẫn. Repository vẫn là nguồn sự thật cho constraint và lock file của từng root module; inventory tập trung giúp tổng hợp phạm vi, owner và tiến độ.

Không tự động coi phiên bản mới nhất trên registry là phiên bản được phép dùng. Tổ chức có thể cần một phiên bản đã qua kiểm thử, được chứng nhận hoặc tương thích với các thành phần khác.

## 4. Pin phiên bản Terraform CLI

Terraform CLI điều khiển cách đọc cấu hình, khởi tạo dependency, tạo plan và thao tác state. Nếu máy cá nhân và CI dùng các phiên bản khác nhau, kết quả kiểm tra hoặc hành vi có thể khác.

Có thể khai báo ràng buộc phiên bản CLI trong block `terraform`:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

Constraint trên là ví dụ minh họa. Dự án cần chọn dải phiên bản tương thích và được tổ chức hỗ trợ. `required_version` giúp Terraform từ chối CLI không đáp ứng constraint, nhưng không tự cài đặt đúng phiên bản.

Để bảo đảm mọi môi trường dùng cùng phiên bản, có thể:

- pin phiên bản trong tool version manager như `tfenv`, `tenv` hoặc công cụ nội bộ;
- pin phiên bản CLI trong container image của runner;
- khai báo phiên bản cụ thể trong pipeline setup action/task;
- ghi nhận `terraform version` trong log build;
- cập nhật máy phát triển và CI theo cùng một lịch.

Không nên dùng tag container trôi nổi như `latest` cho pipeline production. Dùng phiên bản cụ thể hoặc image digest đã được kiểm tra để có thể tái lập môi trường chạy.

## 5. Quản lý phiên bản provider và dependency lock file

Provider là thành phần thực hiện giao tiếp với API của nền tảng. Thay đổi provider có thể ảnh hưởng schema, default, validation, cách refresh và cách quản lý state.

Khai báo provider source và constraint trong `required_providers`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Constraint `~> 5.0` cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc pessimistic constraint của Terraform. Cần đọc kỹ ý nghĩa constraint thay vì giả định nó khóa một phiên bản cụ thể.

### Vai trò của `.terraform.lock.hcl`

Sau khi khởi tạo, Terraform ghi lựa chọn provider cụ thể và checksum vào `.terraform.lock.hcl`. Nên commit file này cùng root module để các lần `terraform init` có thể sử dụng cùng lựa chọn đã được xác nhận.

Trong CI, có thể dùng:

```shell
terraform init -lockfile=readonly
```

Tùy chọn này yêu cầu không tự cập nhật dependency lock file. Nếu constraint hoặc provider selection cần thay đổi, pipeline sẽ báo để nhóm cập nhật có chủ đích trong pull request.

### Khi nào dùng `terraform init -upgrade`?

```shell
terraform init -upgrade
```

Lệnh này yêu cầu Terraform tìm các phiên bản provider và module mới hơn phù hợp với các constraint đã khai báo, rồi cập nhật lựa chọn dependency khi cần. Nó không nâng cấp Terraform CLI. Việc chạy `-upgrade` có thể thay đổi `.terraform.lock.hcl` và lựa chọn module, vì vậy nên thực hiện trong nhánh nâng cấp riêng, xem diff và kiểm thử trước khi merge.

Không chạy `terraform init -upgrade` như bước mặc định của mọi pipeline triển khai. Nếu dependency tự thay đổi theo thời điểm chạy, cùng một commit có thể tạo kết quả khác nhau giữa hai lần triển khai.

### Lock file không khóa mọi dependency

`.terraform.lock.hcl` áp dụng cho provider. Phiên bản module cần được quản lý qua khai báo module source, version constraint hoặc ref của Git. Terraform CLI cũng cần được pin riêng. Cần kiểm soát từng lớp dependency để có thể tái lập toàn bộ toolchain.

## 6. Quản lý phiên bản module dùng chung

Module dùng chung có thể ảnh hưởng đến nhiều repository và dịch vụ. Vì vậy, module cần có owner, quy tắc phát hành, changelog, kiểm thử và chính sách tương thích.

Với module từ Terraform Registry, có thể khai báo version:

```hcl
module "network" {
  source  = "example-org/network/cloud"
  version = "2.4.1"

  environment = var.environment
  cidr_block  = var.network_cidr
}
```

Với source Git, có thể tham chiếu tag hoặc commit đã xác định:

```hcl
module "network" {
  source = "git::https://example.com/platform/iac-modules.git//network?ref=v2.4.1"
}
```

Đối với triển khai quan trọng, tránh tham chiếu branch thay đổi liên tục như `main` hoặc `develop`. Tag release nên được bảo vệ để không bị di chuyển; nếu cần mức xác định cao hơn, dùng commit SHA đã được xác minh.

### Semantic Versioning cho module

Nếu module tuân theo Semantic Versioning (SemVer), cách tăng phiên bản thường là:

- **Patch:** sửa lỗi tương thích ngược, không chủ ý thay đổi giao diện.
- **Minor:** thêm tính năng tương thích ngược.
- **Major:** thay đổi phá vỡ tương thích, yêu cầu consumer điều chỉnh.

Ví dụ, `2.4.1` có thể tăng thành `2.4.2` cho bản sửa lỗi hoặc `2.5.0` cho tính năng mới tương thích ngược. Thay đổi input bắt buộc, đổi kiểu output hoặc đổi hành vi resource có thể cần major release. SemVer chỉ hữu ích nếu nhóm tuân thủ và kiểm thử đúng cam kết tương thích.

### Giao diện module là hợp đồng

Các thành phần cần được xem là API của module:

- input variable: tên, kiểu, default và validation;
- output: tên, kiểu và ý nghĩa;
- resource behavior: naming, lifecycle và các thuộc tính có thể gây replacement;
- provider requirements và alias;
- các giả định về network, identity, region và môi trường.

Thay đổi giao diện cần có changelog, migration note và ví dụ cập nhật cho consumer. Không nên đổi output hoặc xóa input mà không tìm hiểu những repository đang sử dụng module.

## 7. Xây dựng lịch nâng cấp

Lịch nâng cấp nên có nhịp định kỳ và cơ chế xử lý khẩn cấp. Không có một tần suất duy nhất phù hợp với mọi thành phần; nhịp độ phụ thuộc vào mức độ quan trọng, tốc độ phát hành upstream, yêu cầu bảo mật và năng lực kiểm thử.

Một mô hình tham khảo:

| Chu kỳ | Hoạt động | Kết quả mong đợi |
|---|---|---|
| Hàng tuần | Theo dõi advisory bảo mật, lỗi nghiêm trọng và thông báo deprecation | Danh sách vấn đề cần xử lý khẩn cấp |
| Hàng tháng | Rà soát phiên bản CLI/provider/module và dependency đã quá hạn | Backlog nâng cấp có owner và ưu tiên |
| Hàng quý | Thực hiện đợt nâng cấp có kế hoạch, kiểm thử và rollout theo môi trường | Các dependency được cập nhật theo baseline mới |
| Trước khi hết hỗ trợ | Lập kế hoạch migration và kiểm tra tương thích | Không phụ thuộc vào phiên bản đã hết hỗ trợ |
| Khi có lỗ hổng nghiêm trọng | Đánh giá tác động và phát hành bản vá ngoài chu kỳ | Giảm thời gian phơi nhiễm rủi ro |

Đây là lịch mẫu. Tổ chức cần điều chỉnh theo chính sách bảo mật, yêu cầu vận hành và lịch phát hành của từng dịch vụ.

### Ưu tiên nâng cấp

Có thể xếp hạng theo:

1. Mức độ nghiêm trọng của lỗ hổng hoặc lỗi ảnh hưởng production.
2. Thời điểm hết hỗ trợ hoặc deprecation của phiên bản hiện tại.
3. Mức độ ảnh hưởng đến state, resource schema và API.
4. Số lượng repository/module đang dùng thành phần đó.
5. Khả năng kiểm thử và phương án phục hồi.
6. Lợi ích vận hành hoặc tính năng cần thiết.

Không nên ưu tiên chỉ dựa trên việc phiên bản mới có số lớn hơn. Một bản cập nhật bảo mật nhỏ có thể quan trọng hơn một major release nhiều tính năng nhưng có rủi ro migration cao.

## 8. Quy trình nâng cấp theo từng bước

Một nâng cấp nên đi qua các bước có thể lặp lại:

1. **Inventory:** xác định thành phần, phiên bản hiện tại, constraint, lock file và consumer.
2. **Impact analysis:** đọc release notes, deprecation, breaking changes và yêu cầu phiên bản tối thiểu.
3. **Compatibility check:** kiểm tra khả năng tương thích giữa CLI, provider, module và pipeline.
4. **Upgrade branch:** thực hiện thay đổi trong branch hoặc pull request riêng.
5. **Dependency update:** thay constraint/ref và cập nhật lock file có chủ đích.
6. **Static checks:** chạy format, validate, lint, policy và unit/module tests.
7. **Plan review:** tạo plan trong môi trường đại diện, kiểm tra create/update/replace/destroy.
8. **Canary rollout:** thử ở development hoặc một phạm vi ít rủi ro.
9. **Staged promotion:** mở rộng sang test, staging rồi production theo approval.
10. **Post-upgrade verification:** xác minh state, resource, monitoring và pipeline.
11. **Inventory update:** ghi nhận phiên bản mới, owner, kết quả và ngày rà soát tiếp theo.

Nếu một bước phát hiện thay đổi ngoài dự kiến, dừng nâng cấp phạm vi đó và điều tra. Không gộp nhiều major upgrade độc lập vào một thay đổi lớn nếu chưa có lý do và khả năng khoanh vùng rõ ràng.

## 9. Kiểm thử tương thích trước khi rollout

Nâng cấp CLI, provider hoặc module cần bộ kiểm thử phù hợp với loại thay đổi.

### Kiểm tra công cụ và cấu hình

- xác nhận phiên bản CLI thực tế trong local và CI;
- chạy `terraform fmt -check`;
- khởi tạo dependency theo lock file dự kiến;
- chạy `terraform validate`;
- chạy linter, policy và security scan;
- kiểm tra các root module và module consumer bị ảnh hưởng.

### Kiểm tra plan

Plan sau nâng cấp có thể khác do provider schema, default hoặc cách refresh. Cần phân loại:

- diff dự kiến do thay đổi cấu hình có chủ đích;
- diff do provider đọc lại thuộc tính khác;
- replacement do thuộc tính ForceNew hoặc thay đổi schema;
- destroy/create không mong muốn;
- thay đổi quyền, network, encryption hoặc retention;
- output hoặc input module thay đổi.

Không apply chỉ vì validate đã PASS. Plan cần được review theo đúng môi trường và state.

### Kiểm thử module dùng chung

Với module được nhiều nhóm sử dụng, cần test:

- input hợp lệ và input không hợp lệ;
- default behavior và các nhánh cấu hình quan trọng;
- output và contract với consumer;
- tài nguyên tạo mới và cập nhật;
- lifecycle behavior, replacement và destroy;
- policy/security baseline;
- ví dụ sử dụng từ ít nhất một consumer đại diện.

Có thể dùng fixture hoặc test root module riêng để kiểm tra tương thích mà không tác động production. Nếu test cần tạo cloud resource, dùng account sandbox, quyền giới hạn và cleanup có kiểm soát.

## 10. Rollout theo môi trường

Không nên nâng cấp đồng loạt mọi môi trường cùng lúc nếu thành phần có thể ảnh hưởng đến resource schema hoặc state. Một thứ tự thường dùng là:

1. **Development:** xác minh toolchain, module và provider hoạt động.
2. **Test:** chạy integration, policy, security và regression tests.
3. **Staging:** diễn tập plan/apply và kiểm tra quy trình phát hành gần production.
4. **Production canary:** triển khai một phạm vi nhỏ hoặc một dịch vụ đại diện nếu kiến trúc cho phép.
5. **Production rollout:** mở rộng theo lịch, theo dõi và dừng nếu xuất hiện tín hiệu bất thường.

Mỗi môi trường cần plan riêng vì state, biến, quyền và tài nguyên thực tế khác nhau. Không dùng plan của development để apply production. Cùng một phiên bản dependency có thể được promotion qua các môi trường, nhưng plan phải được tạo từ đúng state và đầu vào của từng môi trường.

### Chọn canary phù hợp

Canary nên đại diện được cho loại resource và hành vi cần kiểm tra, nhưng có phạm vi ảnh hưởng hạn chế. Nếu nâng cấp provider quản lý network dùng chung, thử trên một môi trường có network tương tự nhưng ít consumer hơn có thể giúp phát hiện lỗi trước khi production thay đổi.

Không phải mọi nâng cấp đều cần thay đổi tài nguyên. Có thể nâng phiên bản CLI/provider, chạy validate và plan để chứng minh không có thay đổi ngoài dự kiến trước khi quyết định rollout apply.

## 11. Quản trị thay đổi shared module

Shared module là thành phần có thể được nhiều nhóm dùng cùng lúc. Một bản phát hành mới có thể ảnh hưởng đến nhiều dịch vụ ngay cả khi chỉ một nhóm maintain module.

Để quản trị tốt:

- chỉ định maintainer và owner kỹ thuật;
- dùng version tag bất biến hoặc release registry;
- duy trì changelog và migration guide;
- kiểm thử module trước khi phát hành;
- xác định consumer và phiên bản đang sử dụng;
- thông báo deprecation trước khi loại bỏ input/output;
- hỗ trợ giai đoạn chuyển tiếp có thời hạn;
- theo dõi adoption và các consumer còn ở phiên bản cũ.

### Deprecation policy

Khi cần thay thế một input hoặc output, có thể đi theo các bước:

1. Đánh dấu thành phần cũ là deprecated và công bố thành phần thay thế.
2. Giữ tương thích trong một hoặc nhiều release nếu khả thi.
3. Cung cấp ví dụ migration và thời hạn hỗ trợ.
4. Thông báo các consumer và owner liên quan.
5. Theo dõi mức độ sử dụng phiên bản cũ.
6. Chỉ loại bỏ trong major release theo chính sách đã công bố.

Không nên âm thầm thay đổi default hoặc xóa input bắt buộc trong một patch release. Nếu thay đổi có thể dẫn đến replacement hoặc thay đổi quyền, cần nêu rõ trong release note và kiểm thử bằng plan của consumer đại diện.

## 12. Xử lý nâng cấp lỗi và phương án phục hồi

Không phải mọi nâng cấp đều có thể rollback bằng cách đổi lại số phiên bản. Provider mới có thể đã ghi state theo schema mới, module mới có thể đã thay đổi tài nguyên hoặc migration đã làm thay đổi dữ liệu.

Trước khi nâng cấp có rủi ro cao, cần:

- sao lưu state và xác nhận backend versioning/restore;
- lưu commit, lock file và phiên bản toolchain trước nâng cấp;
- lưu plan artifact và kết quả kiểm thử;
- xác định tài nguyên hoặc schema có thể bị replacement;
- chuẩn bị phương án roll-forward hoặc rollback riêng;
- xác định người quyết định dừng rollout.

### Rollback không phải lúc nào cũng là downgrade

Có thể rollback mã module hoặc pipeline nếu chưa thay đổi state/tài nguyên theo cách không tương thích. Nhưng sau khi provider hoặc Terraform ghi state mới, phiên bản cũ có thể không đọc được hoặc không hiểu schema đã cập nhật. Không tự ý downgrade provider/CLI và apply ngay.

Khi gặp lỗi:

1. Dừng rollout ở các môi trường tiếp theo.
2. Giữ log, state hiện tại, backup và artifact để điều tra.
3. Xác định lỗi nằm ở CLI, provider, module, policy hay API nền tảng.
4. Đánh giá state và tài nguyên đã thay đổi đến đâu.
5. Chọn roll-forward bằng bản sửa hoặc rollback theo hướng dẫn tương thích.
6. Chạy plan mới và review toàn bộ tác động trước khi apply.
7. Chỉ tiếp tục rollout khi canary và kiểm thử đạt.

Nếu nâng cấp có thay đổi dữ liệu hoặc resource replacement, phương án phục hồi cần bao gồm backup dữ liệu và dịch vụ, không chỉ state IaC.

## 13. Tích hợp lịch nâng cấp vào CI/CD

CI/CD có thể tự động phát hiện dependency cũ, mở pull request nâng cấp và chạy kiểm tra. Tuy nhiên, việc tự động tạo pull request không đồng nghĩa tự động merge hoặc apply production.

Một pipeline nâng cấp có thể gồm:

```mermaid
flowchart TD
    A[Inventory và lịch rà soát] --> B[Phát hiện bản cập nhật hoặc advisory]
    B --> C[Đánh giá release notes và compatibility]
    C --> D[Pull Request nâng cấp]
    D --> E[Format, Validate, Lint và Security Scan]
    E --> F[Module Tests và Plan Review]
    F --> G{Đạt kiểm thử và phê duyệt?}
    G -- Không --> H[Điều tra hoặc hoãn nâng cấp]
    G -- Có --> I[Rollout Development/Test]
    I --> J[Staging và Canary]
    J --> K[Production theo change window]
    K --> L[Verification và cập nhật Inventory]
```

### Tự động hóa phù hợp

- công cụ dependency update tạo pull request với phiên bản mới;
- CI chạy format, init theo lock file, validate, lint và policy;
- test module và integration chạy trên fixture hoặc sandbox;
- plan được lưu thành artifact có kiểm soát;
- CODEOWNERS hoặc reviewer rule yêu cầu maintainer xem thay đổi dependency;
- approval gate và concurrency control bảo vệ production;
- dashboard tổng hợp phiên bản, trạng thái nâng cấp và dependency sắp hết hỗ trợ.

Không để bot tự động cập nhật constraint, merge và apply production mà không có giới hạn, đặc biệt với major release hoặc provider quản lý tài nguyên quan trọng.

## 14. Trách nhiệm và phối hợp giữa các nhóm

Một lịch nâng cấp cần phân định ai duy trì thành phần, ai đánh giá ảnh hưởng và ai cho phép rollout.

| Vai trò | Trách nhiệm |
|---|---|
| Platform/tooling owner | Duy trì baseline CLI, runner image và công cụ kiểm tra |
| Provider/module maintainer | Đánh giá release note, compatibility, migration và phát hành phiên bản |
| Service owner | Xác nhận tác động lên workload, dữ liệu và lịch triển khai |
| Security team | Đánh giá advisory, policy và ngoại lệ rủi ro |
| Reviewer | Kiểm tra diff, lock file, plan và bằng chứng test |
| Release approver | Phê duyệt thời điểm và phạm vi rollout theo môi trường |
| CI/CD owner | Duy trì automation, artifact, identity và audit trail |

Một thành phần dùng chung cần có kênh thông báo thay đổi, lịch release và nơi công bố migration guide. Các nhóm consumer cần biết thời hạn nâng cấp và cách yêu cầu hỗ trợ khi gặp vấn đề tương thích.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng phiên bản CLI trôi nổi | Local và CI có thể chạy khác nhau | Pin phiên bản CLI và ghi nhận trong pipeline |
| Không commit `.terraform.lock.hcl` | Provider selection có thể thay đổi giữa các lần init | Commit lock file cho root module và kiểm tra readonly trong CI |
| Nghĩ lock file khóa cả module và CLI | Dependency khác vẫn có thể thay đổi | Quản lý riêng CLI, provider và module |
| Chạy `init -upgrade` trong mọi pipeline | Dependency có thể thay đổi ngoài pull request | Chỉ upgrade trong nhánh nâng cấp được review |
| Dùng module source trỏ vào branch | Nội dung module có thể đổi mà không đổi cấu hình consumer | Pin registry version, tag hoặc commit SHA |
| Gộp nhiều major upgrade trong một pull request | Khó xác định nguyên nhân khi test/plan thay đổi | Chia nhỏ theo thành phần hoặc rủi ro |
| Rollout thẳng production | Phát hiện lỗi quá muộn và phạm vi ảnh hưởng lớn | Canary và promotion qua môi trường |
| Downgrade provider ngay sau lỗi | State có thể đã dùng schema mới | Đánh giá tương thích state và phương án phục hồi trước |
| Không có deprecation policy | Consumer bị bất ngờ khi module thay đổi | Công bố thời hạn, migration guide và major release |
| Không theo dõi owner/consumer | Dependency cũ tồn tại không ai chịu trách nhiệm | Duy trì inventory và adoption dashboard |

## 16. Quy trình thực hành đề xuất

Khi tổ chức lịch nâng cấp cho một module IaC, hãy thực hiện:

1. Lập inventory Terraform CLI, provider, module, policy và công cụ pipeline.
2. Gán owner và xác định root module/consumer bị ảnh hưởng.
3. Pin phiên bản CLI, provider và module theo chính sách.
4. Theo dõi advisory, deprecation và release notes theo lịch.
5. Ưu tiên bản vá bảo mật và dependency sắp hết hỗ trợ.
6. Tạo pull request riêng cho nâng cấp, cập nhật lock file có chủ đích.
7. Chạy format, validate, lint, security scan, module tests và plan.
8. Rollout qua development, test, staging và canary trước production.
9. Theo dõi state, tài nguyên, lỗi pipeline và sức khỏe dịch vụ sau nâng cấp.
10. Cập nhật inventory, changelog, migration guide và lịch rà soát tiếp theo.

## 17. Tự kiểm tra

Một tổ chức đang dùng nhiều phiên bản Terraform CLI, AWS provider và network module trong các repository khác nhau. Hãy trả lời:

- Inventory cần ghi nhận những trường nào để xác định owner và consumer?
- Vì sao `required_version` không tự cài đúng Terraform CLI cho runner?
- `.terraform.lock.hcl` khóa thành phần nào và không khóa thành phần nào?
- Khi nào nên dùng `terraform init -upgrade` và vì sao không nên dùng trong mọi deployment?
- Module dùng chung nên áp dụng SemVer và deprecation policy như thế nào?
- Những kiểm thử nào cần chạy trước khi nâng provider quản lý network production?
- Vì sao cần plan riêng cho từng môi trường sau khi nâng cấp?
- Khi provider mới đã cập nhật state, vì sao downgrade có thể không an toàn?
- Ai phê duyệt rollout và ai chịu trách nhiệm cập nhật inventory?

Quản trị lịch nâng cấp giúp tổ chức duy trì dependency có hỗ trợ, có thể tái lập và được kiểm thử trước khi triển khai. Khi mỗi thành phần có owner, phiên bản được pin, thay đổi được phát hành theo giai đoạn và consumer được thông báo rõ, các nhóm có thể nâng cấp thường xuyên mà vẫn giữ được tính ổn định của hạ tầng.
