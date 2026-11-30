# Chạy fmt, validate và kiểm thử trước khi tạo plan

Một thay đổi Terraform nên được kiểm tra qua nhiều lớp trước khi tạo plan để triển khai. Định dạng HCL nhất quán giúp reviewer đọc diff dễ hơn; validation phát hiện lỗi cấu trúc và tham chiếu; test xác minh hành vi cấu hình theo các tình huống đã định nghĩa. Sau các bước này, nhóm mới tạo plan trên backend và môi trường đích để xem Terraform dự kiến thay đổi những gì.

Các bước kiểm tra có mục tiêu và mức tác động khác nhau. `terraform fmt -check` chỉ kiểm tra định dạng. `terraform validate` kiểm tra cấu hình và schema provider sau khi dependency đã được khởi tạo. `terraform test` chạy các test case, có thể chỉ lập plan với mock provider hoặc có thể tạo hạ tầng thật tùy cách viết test. `terraform plan` đọc state và gọi provider để tính toán thay đổi; nó không thay thế các bước kiểm tra mã nguồn trước đó.

Bài này trình bày thứ tự chạy fmt, init, validate, test và plan; cách tổ chức test file, sử dụng mock provider, kiểm tra biến và output, cô lập test có tạo hạ tầng thật, xử lý exit code trong CI và bảo vệ plan artifact. Mục tiêu là xây dựng pipeline có phản hồi sớm, tái lập được và kiểm soát rõ khi nào cần credential hoặc quyền thay đổi hạ tầng.

## 1. Vì sao cần kiểm tra trước khi tạo plan?

Terraform configuration là mã nguồn mô tả hạ tầng. Một lỗi nhỏ trong HCL, kiểu dữ liệu, tham chiếu module hoặc điều kiện có thể làm plan thất bại hoặc đề xuất thay đổi ngoài ý muốn. Nếu chỉ phát hiện lỗi sau khi đã tạo plan, nhóm đã tốn thời gian tải dependency, truy cập backend và gọi API provider.

Các bước pre-plan giúp phát hiện lỗi theo lớp:

| Bước | Mục tiêu | Phạm vi chính |
| --- | --- | --- |
| Format | Chuẩn hóa cách trình bày HCL | Khoảng trắng, căn lề và bố cục |
| Init | Cài provider, tải module và chuẩn bị working directory | Dependency và backend tùy chế độ |
| Validate | Kiểm tra cấu trúc, tham chiếu và kiểu theo schema | Tính hợp lệ tĩnh của cấu hình |
| Test | Kiểm tra hành vi theo các kịch bản được viết | Input, output, resource graph và hành vi được test |
| Plan | Tính toán thay đổi dự kiến trên state/môi trường hiện tại | Drift, create/update/replace/destroy |

Format, validate và test không chứng minh rằng một thay đổi chắc chắn an toàn để triển khai. Chúng bổ sung bằng chứng cho review; plan vẫn cần được đọc và phê duyệt theo mức độ ảnh hưởng.

## 2. Chọn đúng thư mục làm việc

Terraform chạy trên một root module. Root module là thư mục chứa các file cấu hình cấp cao mà nhóm dùng để gọi lệnh Terraform; các module con được tham chiếu từ đó.

Trước khi chạy lệnh, xác nhận:

- Đang ở đúng thư mục root module.
- Các module local được tham chiếu đúng đường dẫn.
- File biến và cấu hình môi trường được chọn đúng.
- Phiên bản Terraform CLI phù hợp với dự án.
- Không vô tình chạy lệnh trong thư mục module con nếu module con không phải điểm triển khai độc lập.

Ví dụ cấu trúc:

```text
infrastructure/
  environments/
    production/
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
  modules/
    network/
    compute/
```

Trong ví dụ, `environments/production` là root module khi nhóm triển khai production. Các thư mục trong `modules` là module con được root module gọi.

## 3. Kiểm soát phiên bản Terraform CLI

Nên khai báo giới hạn phiên bản CLI mà cấu hình hỗ trợ:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

Ví dụ này đặt mức tối thiểu 1.6.0 vì dự án sử dụng Terraform test framework. Chọn constraint theo tính năng thực tế của dự án; không sao chép phiên bản ví dụ nếu mã cần tính năng mới hơn.

CI nên cài đúng phiên bản đã được phê duyệt và ghi phiên bản vào log. Developer và runner cần dùng phiên bản tương thích để tránh khác biệt về parser, test framework hoặc hành vi provider.

`required_version` kiểm soát Terraform CLI, không khóa provider. Provider được khai báo trong `required_providers` và lựa chọn cụ thể được ghi trong `.terraform.lock.hcl`.

## 4. Chạy terraform fmt ở chế độ kiểm tra

`terraform fmt` chuẩn hóa định dạng các file HCL. Trong CI, nên dùng chế độ kiểm tra để job không tự sửa file mà chỉ báo nếu repository chưa được format:

```bash
terraform fmt -check -recursive
```

Các tùy chọn:

- `-check` yêu cầu Terraform kiểm tra định dạng và trả mã thoát khác 0 nếu có file cần format.
- `-recursive` áp dụng kiểm tra cho các thư mục con.

Trên máy phát triển, có thể tự format:

```bash
terraform fmt -recursive
```

Lệnh này ghi thay đổi vào file. Hãy xem Git diff và commit kết quả format cùng thay đổi cấu hình có liên quan. Không dùng lệnh format tự động trong job review rồi bỏ qua việc kiểm tra file đã bị sửa.

Format không kiểm tra logic, quyền IAM, drift hay khả năng tạo tài nguyên. Một cấu hình có thể được format đúng nhưng vẫn sai về hành vi.

## 5. Khởi tạo dependency trước validate

`terraform validate` cần working directory đã được khởi tạo để Terraform có thể truy cập module và schema provider. Trong job kiểm tra tĩnh, có thể khởi tạo mà không cấu hình backend:

```bash
terraform init -backend=false -input=false -lockfile=readonly
```

Ý nghĩa:

- `-backend=false` bỏ qua cấu hình backend từ xa trong job này.
- `-input=false` không chờ câu trả lời tương tác trong CI.
- `-lockfile=readonly` yêu cầu dùng lựa chọn provider đã ghi trong lock file và không tự cập nhật lock file.

Lệnh vẫn có thể tải module và cài provider. Do đó cần xác minh source/version của dependency và chỉ cho phép truy cập registry hoặc mirror được phê duyệt. Không cấp cloud credential production chỉ để tải schema và validate nếu dự án không cần chúng.

Job plan triển khai thực tế cần khởi tạo backend theo cấu hình môi trường sau khi các bước kiểm tra độc lập đã đạt. Không dùng kết quả validate không backend như bằng chứng rằng backend production hoặc quyền truy cập state đã hoạt động.

## 6. Chạy terraform validate

Sau init:

```bash
terraform validate
```

Validate kiểm tra cấu hình có hợp lệ về cú pháp và cấu trúc hay không. Nó có thể phát hiện:

- HCL không hợp lệ.
- Block hoặc argument không được hỗ trợ.
- Tham chiếu tới tên resource, variable, local hoặc output không tồn tại.
- Kiểu dữ liệu không tương thích.
- Cấu hình resource/data source không phù hợp schema provider đã cài.
- Một số lỗi module và biểu thức có thể xác định mà không cần trạng thái hạ tầng.

Validate không tạo plan, không kiểm tra drift và không chứng minh API cloud sẽ chấp nhận thay đổi. Nó cũng không xác nhận credential có quyền triển khai hoặc tài nguyên thực tế đang tồn tại.

Nếu validate thất bại, đọc thông báo và sửa lỗi ở HCL hoặc dependency. Không tiếp tục tạo plan chỉ để xem có lỗi khác hay không trong cùng một pipeline triển khai.

## 7. Validate không thay thế plan

Có những vấn đề chỉ xuất hiện khi Terraform biết giá trị input, state và trạng thái từ provider. Ví dụ:

- Một resource có thể cần replace do thuộc tính không thể cập nhật tại chỗ.
- Một data source có thể không tìm thấy đối tượng trên cloud.
- Credential có thể thiếu quyền đọc API.
- Tài nguyên đã bị xóa ngoài Terraform.
- Giá trị computed chỉ biết sau khi provider đọc hoặc tạo resource.
- Một biểu thức hợp lệ về kiểu vẫn có thể tạo cấu hình không phù hợp với mục tiêu vận hành.

Những tình huống này không được validate tĩnh giải quyết đầy đủ. Plan là bước tiếp theo để tính toán hành động trên state và môi trường cụ thể.

## 8. Tổ chức test file của Terraform

Terraform test framework sử dụng file có hậu tố `_test.tftest.hcl` hoặc `.tftest.hcl` để khai báo test. File test chứa các block như `run`, `assert`, `variables` và có thể chứa cấu hình mock provider.

Ví dụ cấu trúc:

```text
modules/
  network/
    main.tf
    variables.tf
    outputs.tf
    network_test.tftest.hcl
```

Test file nên nằm gần module được kiểm thử để người bảo trì dễ tìm. Với root module có nhiều môi trường, tổ chức test theo hành vi hoặc nhóm cấu hình, đồng thời bảo đảm test không dùng nhầm backend production.

Terraform test framework được giới thiệu trong Terraform 1.6.0. Nếu dự án dùng mock provider, cần phiên bản Terraform hỗ trợ tính năng mocking tương ứng; mocking provider được bổ sung trong Terraform 1.7.0.

## 9. Cấu trúc cơ bản của run block

Một test file có thể khai báo:

```hcl
run "network_has_private_subnets" {
  command = plan

  assert {
    condition     = length(module.network.private_subnet_ids) >= 2
    error_message = "Network cần ít nhất hai private subnet."
  }
}
```

`run` đặt tên cho một kịch bản kiểm thử. `command = plan` yêu cầu Terraform tạo plan cho cấu hình test mà không apply thay đổi lên hạ tầng. Trong run block, assertion kiểm tra kết quả có đạt điều kiện mong đợi hay không.

Một run block có thể truyền input bằng block `variables`:

```hcl
run "production_network" {
  command = plan

  variables {
    environment  = "production"
    subnet_count = 2
  }
}
```

Ví dụ chỉ minh họa cách truyền giá trị; root module phải có các variable tương ứng và test cần assertion phù hợp để xác minh kết quả.

## 10. Hiểu khác biệt giữa plan test và apply test

Run block hỗ trợ hai chế độ chính:

- `command = plan` kiểm tra kế hoạch Terraform tạo ra mà không thực hiện thay đổi resource từ xa.
- `command = apply` thực hiện apply trong phạm vi test và có thể tạo hạ tầng thật nếu dùng provider thật.

Khi không khai báo command, Terraform test mặc định thực hiện apply. Vì vậy, hãy ghi rõ command trong mỗi run block; dùng plan cho kiểm tra không cần thay đổi hạ tầng và chỉ dùng apply test trong môi trường thử nghiệm đã cô lập.

Apply test có thể phát sinh chi phí, tạo tài nguyên trong tài khoản cloud và phụ thuộc quyền thực tế. Terraform cố gắng dọn tài nguyên được tạo trong quá trình test sau khi test hoàn tất, nhưng nhóm vẫn cần kiểm tra tài nguyên còn sót lại khi test thất bại hoặc cleanup không thành công.

Không chạy apply test trên production. Dùng tài khoản thử nghiệm, region riêng, naming/tag nhận diện, quota phù hợp và chính sách dọn dẹp.

## 11. Kiểm thử với mock provider

Mock provider cho phép test sử dụng dữ liệu giả thay vì gọi API cloud thật. Cơ chế này phù hợp với unit test cho logic cấu hình, output, điều kiện và cách resource được khai báo.

Ví dụ minh họa:

```hcl
mock_provider "aws" {}

run "network_output_is_populated" {
  command = plan

  assert {
    condition     = length(module.network.private_subnet_ids) >= 0
    error_message = "Output private_subnet_ids phải là một danh sách."
  }
}
```

Mock provider tạo dữ liệu giả cho provider thay vì gọi API thật. Trong thực tế, hãy override giá trị cần thiết để assertion có ý nghĩa; điều kiện ví dụ trên chỉ minh họa cú pháp và chưa kiểm tra được một ngưỡng kiến trúc hữu ích.

Mocking giúp test nhanh và ít phụ thuộc môi trường, nhưng không chứng minh resource sẽ được cloud chấp nhận hoặc provider thật trả dữ liệu giống mock. Vẫn cần một lớp integration test có kiểm soát khi thay đổi liên quan tới API/provider.

## 12. Dùng override để kiểm soát dữ liệu test

Terraform test hỗ trợ các block override để thay thế dữ liệu provider trong quá trình kiểm thử. Nhờ đó, nhóm có thể tạo tình huống xác định mà không cần tạo resource thật.

Ví dụ minh họa override một data source:

```hcl
mock_provider "aws" {
  override_data {
    target = data.aws_ami.base

    values = {
      id           = "ami-0123456789abcdef0"
      architecture = "x86_64"
    }
  }
}
```

Địa chỉ target phải trỏ tới data source tồn tại trong cấu hình đang test; tên thuộc tính và kiểu dữ liệu phải phù hợp schema provider. Dữ liệu giả nên đủ nhỏ, rõ ràng và có ý nghĩa đối với assertion.

Không dùng ID giả như bằng chứng resource thực tế tồn tại. Mock chỉ xác minh logic cấu hình khi nhận dữ liệu đã định nghĩa.

## 13. Kiểm tra variable validation

Input variable có thể chứa validation để giới hạn giá trị được phép. Test nên xác minh cả trường hợp hợp lệ và trường hợp không hợp lệ:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment phải là development, staging hoặc production."
  }
}
```

Một test case hợp lệ có thể truyền `production`; test case âm có thể truyền `test` và xác nhận cấu hình bị từ chối. Khi viết test âm, cần mô tả rõ lỗi mong đợi và tránh để test thất bại vì một lỗi không liên quan.

Validation được Terraform đánh giá trong quá trình xử lý input. Validate tĩnh không thay thế việc chạy test với các bộ input cụ thể.

## 14. Kiểm tra output và quy tắc kiến trúc

Output thường là giao diện giữa module với root module hoặc hệ thống khác. Test có thể kiểm tra output tồn tại, định dạng đúng và phản ánh các quy tắc mong đợi.

Ví dụ:

```hcl
output "subnet_count" {
  value = length(aws_subnet.private)
}
```

Một test có thể xác nhận số subnet tối thiểu, CIDR không trùng hoặc output có định dạng đúng. Với mock provider, hãy cung cấp dữ liệu đầu vào có kiểm soát để kết quả test ổn định.

Tránh viết assertion luôn đúng hoặc chỉ kiểm tra điều kiện yếu như số lượng lớn hơn hoặc bằng 0 nếu mục tiêu thực tế cần ít nhất hai subnet. Assertion phải phản ánh tiêu chí mà nhóm muốn bảo vệ.

## 15. Kiểm tra precondition, postcondition và check

Terraform có nhiều cơ chế điều kiện:

- Variable validation kiểm tra input và có thể chặn khi không hợp lệ.
- Precondition kiểm tra điều kiện trước thao tác liên quan.
- Postcondition kiểm tra kết quả resource hoặc data source.
- Check assertion báo warning khi điều kiện quan sát không đạt và không chặn plan/apply.

Test có thể xác minh rằng cấu hình chứa các điều kiện đúng và các tình huống không đạt được xử lý như thiết kế. Đừng nhầm một check warning với lỗi chặn. Nếu quy tắc bảo mật phải ngăn triển khai, test cần chứng minh validation/precondition/policy gate thực sự chặn.

## 16. Chạy terraform test

Lệnh:

```bash
terraform test
```

Terraform tìm test file trong module đang chạy và thực thi các run block. Có thể chỉ định đường dẫn hoặc lọc test theo nhu cầu bằng các tùy chọn CLI được phiên bản Terraform hỗ trợ.

Để xem các tùy chọn của phiên bản cài đặt:

```bash
terraform test -help
```

Không nên giả định một tùy chọn lọc test có mặt ở mọi phiên bản. Pipeline cần pin CLI và dùng cú pháp tương thích với version constraint của dự án.

Khi test thất bại, đọc tên run block, assertion và thông báo lỗi. Xác định lỗi xuất phát từ cấu hình, mock data, provider, quyền API hay hạ tầng thử nghiệm.

## 17. Phân biệt unit test, integration test và plan

Các lớp kiểm tra có mục đích khác nhau:

| Lớp | Môi trường | Điều xác minh | Tác động |
| --- | --- | --- | --- |
| Format/validate | Local hoặc CI | Định dạng và cấu trúc cấu hình | Không tạo hạ tầng |
| Unit test với mock | CI cô lập | Logic input/output và cấu hình theo dữ liệu giả | Không gọi cloud API thật cho provider được mock |
| Integration test | Tài khoản thử nghiệm | Provider/API và hành vi với dịch vụ thật | Có thể tạo tài nguyên và phát sinh chi phí |
| Plan | State/backend của môi trường mục tiêu | Thay đổi dự kiến và drift | Đọc state/API; chưa apply thay đổi resource |

Một plan thành công không thay thế unit test. Một unit test thành công cũng không chứng minh plan production an toàn. Mỗi lớp trả lời một câu hỏi khác nhau.

## 18. Kiểm soát test tạo hạ tầng thật

Nếu test dùng provider thật và run block apply, cần thiết kế môi trường riêng:

- Dùng account/project/subscription thử nghiệm.
- Không trỏ backend tới state production.
- Dùng role có quyền giới hạn và credential ngắn hạn.
- Đặt tag nhận diện tài nguyên test.
- Đặt quota và giới hạn chi phí.
- Dùng tên tài nguyên duy nhất để tránh xung đột.
- Xác định thời gian timeout và quy trình cleanup.
- Kiểm tra tài nguyên còn sót lại sau khi test hoàn tất.

Test có thể thất bại giữa chừng do API timeout, quota hoặc dependency. Không dựa hoàn toàn vào cleanup tự động để bảo đảm không còn tài nguyên tính phí.

## 19. Tạo plan sau khi pre-plan checks đạt

Khi format, validate và test cần thiết đã đạt, job triển khai có thể khởi tạo backend thật và tạo plan:

```bash
terraform init -input=false -lockfile=readonly
terraform plan -input=false -out=tfplan
```

Trong môi trường CI, truyền biến và backend configuration qua cơ chế quản lý an toàn của pipeline. Không commit secret vào file tfvars hoặc command line.

Plan có thể refresh resource và gọi data source. Nó không apply thay đổi hạ tầng, nhưng có thể đọc API và tạo plan artifact chứa giá trị nhạy cảm. Chỉ chạy plan sau khi dependency đã được xác minh và runner được cấp quyền phù hợp.

## 20. Dùng detailed exit code trong CI

Terraform plan hỗ trợ tùy chọn `-detailed-exitcode` để phân biệt kết quả:

| Exit code | Ý nghĩa |
| --- | --- |
| 0 | Plan thành công, không có thay đổi cần thực hiện |
| 1 | Lỗi khi tạo plan |
| 2 | Plan thành công và có thay đổi |

Ví dụ:

```bash
terraform plan -detailed-exitcode -out=tfplan
```

Pipeline cần xử lý exit code 2 như một plan hợp lệ có thay đổi, không phải lỗi. Exit code 1 mới thể hiện plan thất bại. Với PowerShell hoặc runner khác, cần viết điều kiện tương ứng với shell và cách công cụ CI truyền exit code.

Không dùng exit code plan để suy ra test đã đạt; test phải là bước riêng và pipeline chỉ chạy plan khi các gate bắt buộc trước đó thành công.

## 21. Tổ chức pipeline pre-plan

Một pipeline cơ bản có thể chia thành các job:

1. Checkout commit cụ thể.
2. Cài Terraform CLI đúng version.
3. Chạy `terraform fmt -check -recursive`.
4. Chạy `terraform init -backend=false -input=false -lockfile=readonly`.
5. Chạy `terraform validate`.
6. Chạy unit test với mock provider.
7. Chạy integration test trong account thử nghiệm nếu thay đổi cần kiểm chứng API thật.
8. Chạy scanner tĩnh và policy checks của tổ chức.
9. Khởi tạo backend môi trường đích.
10. Chạy `terraform plan` và lưu artifact để review.

Các job độc lập có thể chạy song song nếu không chia sẻ working directory hoặc state. Các bước phụ thuộc như init trước validate/test phải được thực hiện theo thứ tự. Không để job apply chạy khi một gate bắt buộc chưa đạt.

## 22. Tách job kiểm tra khỏi job triển khai

Job format/validate/unit test nên dùng runner không có cloud credential nếu có thể. Job plan cần quyền đọc phù hợp và quyền truy cập backend state. Job apply cần quyền ghi và phải có phê duyệt.

| Job | Credential | Backend | Kết quả |
| --- | --- | --- | --- |
| Format | Không cần | Không | Báo file cần format |
| Validate | Thường không cần cloud credential | Tắt backend | Báo lỗi cấu trúc/schema |
| Unit test mock | Không cần credential cloud | State test cô lập | Báo lỗi logic/config |
| Integration test | Credential test giới hạn | State thử nghiệm | Xác minh API thật |
| Plan | Read-only API hoặc quyền đọc tối thiểu và quyền đọc state phù hợp | Backend mục tiêu | Plan artifact |
| Apply | Role triển khai theo môi trường, có phê duyệt | Backend mục tiêu | Thay đổi hạ tầng |

Một số data source hoặc provider có thể yêu cầu quyền đọc rộng hơn dự kiến; cần xem xét từng API thực tế. Không giả định mọi plan đều có thể chạy với một policy read-only chung.

## 23. Bảo vệ plan artifact và kết quả kiểm thử

Saved plan có thể chứa dữ liệu nhạy cảm, gồm giá trị variable, computed attributes và dữ liệu từ state. Áp dụng các biện pháp:

- Giới hạn người và job có thể tải plan artifact.
- Đặt retention ngắn theo yêu cầu review.
- Không in toàn bộ state hoặc plan vào log công khai.
- Truyền artifact giữa job bằng kênh bảo vệ và xác minh đúng commit.
- Không apply plan được tạo từ commit hoặc state khác với nội dung đã review.
- Hủy artifact theo chính sách sau khi kết thúc vòng triển khai.

Test output cũng có thể chứa endpoint, ID hoặc dữ liệu nhạy cảm. Không đưa secret vào assertion message. Khi test thất bại, lưu đủ thông tin chẩn đoán nhưng phải che credential.

## 24. Tránh các lỗi thường gặp

**Chạy validate trước init.** Terraform có thể thiếu module hoặc provider schema. Khởi tạo working directory phù hợp trước validate.

**Dùng init backend thật trong job chỉ cần validate.** Job có thể không cần quyền đọc state production. Cân nhắc `-backend=false` và runner không có cloud credential.

**Coi fmt là kiểm tra logic.** Format chỉ chuẩn hóa trình bày HCL; validate, test và plan mới kiểm tra các khía cạnh khác.

**Cho test apply chạy trên production.** Apply test có thể tạo và xóa tài nguyên thật. Dùng account thử nghiệm và state cô lập.

**Coi mock test là bằng chứng API thật hoạt động.** Mock không xác minh quyền, quota, API hoặc hành vi cloud thực tế.

**Coi validate thành công là plan chắc chắn thành công.** Plan còn phụ thuộc state, provider API, quyền và trạng thái thực tế.

**Xem exit code 2 của detailed plan là lỗi.** Đây là plan hợp lệ có thay đổi; pipeline cần phân loại riêng.

**Để pipeline tiếp tục sau test bắt buộc thất bại.** Gate bắt buộc phải dừng trước plan/apply nếu test không đạt.

## 25. Checklist trước khi tạo plan

- [ ] Đang chạy trong đúng root module và môi trường.
- [ ] Terraform CLI đúng phiên bản dự án yêu cầu.
- [ ] `terraform fmt -check -recursive` đã đạt.
- [ ] Dependency source và provider lock file đã được review.
- [ ] Init dùng đúng chế độ backend cho job kiểm tra.
- [ ] `terraform validate` đã đạt.
- [ ] Test file được phát hiện và chạy đúng root module.
- [ ] Unit test dùng mock provider khi không cần API thật.
- [ ] Integration test chỉ chạy trong account/state thử nghiệm.
- [ ] Test apply không trỏ vào production.
- [ ] CI xử lý đúng exit code và dừng khi gate bắt buộc thất bại.
- [ ] Plan chỉ chạy sau khi các pre-plan gate đạt.
- [ ] Credential plan/apply theo least privilege.
- [ ] Plan artifact và test output được bảo vệ.
- [ ] Reviewer có thể liên kết artifact với commit đã kiểm tra.

## 26. Tự kiểm tra mức độ hiểu bài

1. `terraform fmt -check -recursive` khác `terraform fmt -recursive` ở điểm nào?
2. Vì sao cần chạy init trước validate?
3. `terraform init -backend=false` phù hợp với loại job nào?
4. Validate kiểm tra được điều gì và không kiểm tra được điều gì?
5. Terraform test file có hậu tố nào và run block dùng để làm gì?
6. `command = plan` khác `command = apply` như thế nào?
7. Mock provider giúp kiểm thử điều gì và không chứng minh điều gì?
8. Vì sao apply test cần account và state riêng?
9. Exit code 2 của `terraform plan -detailed-exitcode` có nghĩa gì?
10. Vì sao plan artifact cần được bảo vệ như dữ liệu nhạy cảm?
11. Nên tách credential giữa validate, plan và apply như thế nào?
12. Những điều kiện nào phải đạt trước khi pipeline được phép tạo plan?

Khi trả lời được các câu hỏi này, người học có thể thiết kế chuỗi kiểm tra trước plan, phân biệt kiểm thử logic với kiểm thử API thật, tổ chức CI theo quyền tối thiểu và bảo đảm chỉ plan những thay đổi đã qua các gate cần thiết.
