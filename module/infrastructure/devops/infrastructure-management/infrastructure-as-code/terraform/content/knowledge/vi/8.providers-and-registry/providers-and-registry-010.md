# Kiểm tra độ tin cậy, checksum và chính sách sử dụng provider

Provider là thành phần mở rộng giúp Terraform giao tiếp với API của nền tảng hoặc dịch vụ bên ngoài. Một provider có thể tạo, đọc, cập nhật và xóa tài nguyên; vì vậy việc chọn nhầm provider, tải gói không đáng tin cậy hoặc dùng phiên bản không được kiểm soát có thể ảnh hưởng trực tiếp đến hạ tầng và dữ liệu vận hành.

Trong module Terraform, độ tin cậy của provider cần được kiểm soát ở cả nguồn phát hành, tính toàn vẹn của gói cài đặt và chính sách phiên bản được phép sử dụng. Registry giúp tìm và phân phối provider; chữ ký và checksum hỗ trợ xác minh nguồn gốc, tính toàn vẹn; còn required_providers, .terraform.lock.hcl, cấu hình cài đặt và quy trình CI/CD giúp tổ chức thực thi chính sách nhất quán.

## 1. Provider đến từ đâu và vì sao cần xác minh?

Provider là plugin mà Terraform CLI cài đặt để hiểu schema và gọi API của một nền tảng. Ví dụ, provider AWS quản lý tài nguyên AWS; provider Kubernetes tương tác với Kubernetes API; provider nội bộ có thể tích hợp với hệ thống riêng của tổ chức.

Provider thường được phân phối qua Terraform Registry hoặc một registry riêng. Địa chỉ nguồn provider có cấu trúc:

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

Trong ví dụ:

- aws ở bên trái là local name mà cấu hình dùng để tham chiếu provider.
- hashicorp/aws là source address gồm namespace và loại provider.
- ~> 5.0 là version constraint giới hạn các phiên bản được phép chọn.

Một source address đầy đủ có thể gồm hostname, namespace và type, ví dụ registry.terraform.io/hashicorp/aws. Khi hostname mặc định là Terraform Registry, có thể viết dạng rút gọn hashicorp/aws.

Không nên chỉ dựa vào local name như aws để xác định danh tính provider. Local name là tên dùng trong module; source address mới cho biết Terraform cần tải plugin từ nhà phát hành nào. Hai provider khác nhau có thể được đặt local name giống nhau trong hai module khác nhau, nhưng source address quyết định mã plugin thực tế.

Việc xác minh provider quan trọng vì provider có quyền sử dụng thông tin xác thực được cấu hình và thực hiện các thao tác API theo quyền đó. Trước khi thêm provider vào module, cần xác nhận:

- Source address có đúng nhà phát hành dự kiến hay không.
- Trang Registry, tài liệu, repository và lịch sử phát hành có phù hợp với nhu cầu hay không.
- Nhà phát hành và mức xác minh của provider có đáp ứng chính sách tổ chức hay không.
- Phiên bản được chọn có được hỗ trợ và có lịch sử thay đổi phù hợp hay không.
- Gói cài đặt có được xác minh chữ ký/checksum theo cơ chế của Terraform hay không.

## 2. Đọc thông tin provider trên Registry

Terraform Registry hiển thị provider theo namespace và type. Trang provider thường cung cấp mô tả, tài liệu cấu hình, danh sách resource/data source, các phiên bản phát hành, thông tin nguồn mã và thông tin xác minh nhà phát hành.

Khi đánh giá provider, hãy xem xét các yếu tố sau:

| Nội dung cần xem | Câu hỏi kiểm tra |
| --- | --- |
| Source address | Hostname, namespace và type có đúng provider cần dùng không? |
| Publisher | Provider do HashiCorp, đối tác hay cộng đồng phát hành? |
| Verification badge | Registry có hiển thị trạng thái xác minh nhà phát hành không? |
| Tài liệu | Resource, data source, cấu hình và ví dụ có đầy đủ, phù hợp phiên bản không? |
| Release history | Provider có được duy trì, có ghi chú thay đổi và quy trình phát hành rõ ràng không? |
| Repository | Mã nguồn, issue và cách tiếp nhận báo cáo bảo mật có minh bạch không? |
| Version compatibility | Phiên bản có tương thích với Terraform CLI và các module đang dùng không? |

Registry có thể phân biệt provider chính thức, provider của đối tác và provider cộng đồng. Nhãn hoặc trạng thái xác minh giúp người dùng hiểu ai phát hành và mức độ xác nhận danh tính mà Registry cung cấp. Điều đó không thay thế việc đánh giá chất lượng mã, quyền truy cập, lịch sử bảo trì hoặc mức phù hợp với môi trường của tổ chức.

Không nên nhầm lẫn giữa việc provider xuất hiện trên Registry với việc provider đã được tổ chức phê duyệt. Một provider có thể được công khai và tải được nhưng vẫn không nằm trong danh sách được phép dùng ở môi trường sản xuất.

## 3. Chữ ký phát hành và checksum bảo vệ điều gì?

Chữ ký và checksum hỗ trợ xác minh hai khía cạnh liên quan nhưng khác nhau:

- **Chữ ký phát hành** giúp xác minh gói hoặc metadata phát hành được ký bởi khóa của nhà phát hành tương ứng. Đây là một phần của cơ chế xác nhận nguồn gốc.
- **Checksum** là giá trị băm tính từ nội dung gói. Khi tải gói, Terraform có thể so sánh checksum với giá trị đã được tin cậy để phát hiện nội dung bị thay đổi hoặc không khớp.

Nếu checksum của gói tải về khác checksum đã ghi nhận, Terraform không nên cài đặt gói đó như thể nó là cùng một bản phát hành. Sự khác biệt có thể do lỗi truyền tải, gói bị thay đổi, nguồn phân phối không đồng nhất hoặc dấu hiệu can thiệp cần điều tra.

Checksum không chứng minh provider không có lỗ hổng hay mã độc. Nó chỉ cho biết nội dung đang dùng có khớp với nội dung được tham chiếu bởi checksum tin cậy hay không. Một provider hợp lệ về chữ ký và checksum vẫn cần được đánh giá về quyền truy cập, chất lượng, bảo trì và rủi ro vận hành.

Tương tự, việc xác minh chữ ký chỉ có ý nghĩa khi khóa công khai được tin cậy và gắn đúng với nhà phát hành mong đợi. Khi Terraform thông báo khóa ký không được nhận diện hoặc chữ ký không hợp lệ, không nên bỏ qua cảnh báo chỉ để tiếp tục cài đặt.

## 4. File khóa provider .terraform.lock.hcl

Khi chạy terraform init, Terraform chọn phiên bản provider phù hợp với các version constraint trong cấu hình và ghi nhận lựa chọn đó vào .terraform.lock.hcl. File này lưu thông tin provider source address, phiên bản đã chọn và các checksum dùng để xác minh những gói tương ứng.

Ví dụ rút gọn về cấu trúc file khóa:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.90.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

Các chuỗi hash trong ví dụ đã được rút gọn để minh họa. File thật do Terraform tạo sẽ chứa các giá trị đầy đủ. Không tự điền hoặc sửa checksum bằng tay.

File khóa có các vai trò chính:

- Ghi lại phiên bản provider đã được chọn để các lần khởi tạo tiếp theo dùng cùng lựa chọn.
- Ghi lại checksum đã tin cậy để kiểm tra gói provider tải về.
- Giúp các thành viên trong nhóm và CI sử dụng cùng dependency đã được review.
- Làm rõ thay đổi phiên bản provider qua diff trong hệ thống quản lý mã nguồn.

.terraform.lock.hcl thường nên được commit vào repository cùng cấu hình Terraform. Khi một thành viên chạy terraform init, Terraform đọc file khóa và ưu tiên cài đúng phiên bản đã ghi nếu phiên bản đó vẫn đáp ứng cấu hình và có thể tải từ nguồn cài đặt được chọn.

File khóa chỉ quản lý dependency provider. Nó không phải file state, không chứa cấu hình resource và không khóa phiên bản module con. Module có cơ chế khai báo nguồn và phiên bản riêng; cần quản lý module dependency theo quy tắc phù hợp của module source.

## 5. Terraform kiểm tra checksum trong quá trình init

Khi khởi tạo thư mục làm việc, terraform init đọc các khai báo required_providers, xác định nguồn cài đặt, chọn phiên bản và tải plugin nếu cần. Với provider có file khóa, Terraform kiểm tra gói tải về với checksum đã lưu trước khi sử dụng.

Quy trình cơ bản:

```bash
terraform init
```

Nếu file khóa chưa có provider tương ứng, Terraform cần lấy thông tin phát hành và checksum từ nguồn phân phối được cấu hình, sau đó ghi lựa chọn và các hash vào file khóa. Với provider đã có trong lock file, Terraform dùng lựa chọn đó và xác minh gói tải về.

Trong quá trình init, cần đọc thông báo xác minh nhà phát hành, chữ ký và checksum. Nếu Terraform báo checksum không khớp, chữ ký không hợp lệ hoặc không thể xác minh nguồn, hãy dừng quy trình và điều tra nguồn gói, mirror, file khóa và thay đổi vừa xảy ra.

Không nên xử lý lỗi checksum bằng cách xóa file khóa rồi chạy init lại một cách máy móc. Làm vậy có thể khiến Terraform chọn một phiên bản hoặc checksum mới mà chưa qua review. Trước hết cần xác định vì sao checksum khác nhau và đối chiếu với nguồn phát hành chính thức hoặc mirror được tổ chức phê duyệt.

## 6. Hai loại checksum thường gặp trong lock file

File .terraform.lock.hcl có thể chứa nhiều dạng hash cho một provider package. Hai tiền tố thường gặp là:

| Tiền tố | Ý nghĩa khái quát |
| --- | --- |
| h1: | Hash nội dung package theo định dạng hash của Go module |
| zh: | Hash của gói phân phối dạng ZIP |

Một file khóa có thể chứa checksum cho nhiều nền tảng hoặc nhiều dạng xác minh. Điều này giúp nhóm làm việc trên các hệ điều hành khác nhau vẫn có thể xác minh gói provider tương ứng mà không cần thay đổi file khóa mỗi lần chuyển máy.

Không nên tự tính một chuỗi hash rồi chèn vào lock file chỉ vì nó có vẻ đúng định dạng. Hash phải đến từ quy trình tin cậy mà Terraform sử dụng hoặc từ nguồn phân phối được xác minh. File khóa là dữ liệu bảo đảm tính nhất quán dependency, vì vậy mọi thay đổi cần được review như thay đổi mã nguồn.

## 7. Chuẩn bị checksum cho nhiều nền tảng

Một nhóm có thể chạy Terraform trên Windows, Linux và macOS, trong khi CI chỉ dùng Linux. Provider thường phát hành package riêng cho từng hệ điều hành và kiến trúc CPU. Để lock file có checksum cho các nền tảng cần hỗ trợ, có thể dùng terraform providers lock.

Ví dụ:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  -platform=darwin_arm64
```

Lệnh này yêu cầu Terraform truy xuất thông tin checksum cho các nền tảng được chỉ định và cập nhật file khóa. Các platform string phải tương ứng với môi trường thật của nhóm. Chỉ thêm nền tảng mà nhóm hoặc pipeline cần sử dụng.

Sau khi chạy lệnh, hãy review diff của .terraform.lock.hcl, kiểm tra provider source address, version và hash được thêm. Không chấp nhận thay đổi file khóa chỉ dựa trên việc lệnh kết thúc thành công; vẫn cần xác minh nguồn provider và lý do cập nhật.

## 8. Quản lý version constraint và cập nhật provider

Version constraint trong required_providers xác định phạm vi phiên bản mà Terraform được phép chọn. Ví dụ:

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

Constraint ~> 5.0 cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc pessimistic constraint. Có thể dùng constraint chặt hơn hoặc rộng hơn tùy chính sách, nhưng cần hiểu phạm vi cập nhật mà nó cho phép.

Ví dụ một số cách viết:

| Constraint | Ý nghĩa sử dụng |
| --- | --- |
| = 5.90.0 | Chỉ chấp nhận đúng phiên bản này |
| ~> 5.90 | Cho phép các bản vá trong nhánh 5.90.x |
| ~> 5.0 | Cho phép các bản phát hành phù hợp trong nhánh 5.x |
| >= 5.0, < 6.0 | Cho phép phạm vi từ 5.0 đến trước 6.0 |

Version constraint và lock file bổ sung cho nhau. Constraint xác định những phiên bản được phép; lock file ghi lại phiên bản cụ thể đã chọn cùng checksum. Chỉ constraint rộng không bảo đảm mọi máy sẽ dùng cùng phiên bản nếu không quản lý lock file.

Khi chủ động cập nhật provider, dùng:

```bash
terraform init -upgrade
```

-upgrade yêu cầu Terraform tìm phiên bản mới hơn phù hợp với các constraint và cập nhật file khóa. Đây là thao tác thay đổi dependency, nên cần được thực hiện có chủ đích, kiểm tra release notes và review diff lock file. Không nên chạy -upgrade tự động trong mọi lần triển khai sản xuất vì có thể làm thay đổi provider giữa các lần chạy.

Trong CI, có thể dùng chế độ chỉ đọc file khóa:

```bash
terraform init -lockfile=readonly
```

Chế độ này yêu cầu Terraform không cập nhật lock file. Nếu cấu hình đòi hỏi thay đổi file khóa, init sẽ báo lỗi để nhóm xử lý thay đổi dependency riêng và review trước.

## 9. Xem provider nào đang được module sử dụng

Lệnh terraform providers hiển thị provider requirements được tìm thấy trong cấu hình và module dependency:

```bash
terraform providers
```

Lệnh này hữu ích khi kiểm tra một module có đang phụ thuộc vào provider nào, source address nào được yêu cầu và provider nào đến từ module con. Khi thêm module mới, hãy xem lại danh sách để phát hiện provider ngoài danh sách phê duyệt hoặc source address không mong muốn.

Có thể kết hợp kiểm tra file cấu hình và lock file trong pull request:

- Tìm các block required_providers mới hoặc bị thay đổi.
- So sánh source address với danh sách cho phép.
- Kiểm tra version constraint có phù hợp với chính sách cập nhật không.
- Xem phiên bản và checksum thay đổi trong .terraform.lock.hcl.
- Xác nhận tài liệu và release notes của provider.

## 10. Cấu hình nguồn cài đặt provider và mirror

Terraform CLI có thể lấy provider trực tiếp từ Registry hoặc thông qua filesystem/network mirror. Tổ chức có thể dùng mirror để kiểm soát nguồn phân phối, lưu gói đã phê duyệt và giảm phụ thuộc vào việc mỗi máy phát triển tự truy cập Internet.

Quy tắc cài đặt provider được cấu hình trong CLI configuration, thường là ~/.terraformrc trên Linux/macOS hoặc terraform.rc trong thư mục cấu hình người dùng trên Windows. Có thể chỉ định tệp cấu hình khác bằng biến môi trường TF_CLI_CONFIG_FILE.

Ví dụ minh họa dùng network mirror cho các provider được chỉ định và dùng nguồn trực tiếp cho những provider khác:

```hcl
provider_installation {
  network_mirror {
    url = "https://terraform-mirror.example.com/"

    include = [
      "registry.terraform.io/hashicorp/*",
      "registry.terraform.io/acme-platform/*",
    ]
  }

  direct {
    exclude = [
      "registry.terraform.io/hashicorp/*",
      "registry.terraform.io/acme-platform/*",
    ]
  }
}
```

Đây là ví dụ cấu hình CLI ở máy hoặc runner; URL mirror phải là endpoint tương thích với giao thức network mirror của Terraform. Các source address trong include và exclude cần khớp với namespace provider thực tế.

Mirror giúp kiểm soát nơi tải gói, nhưng không tự chứng minh mọi gói trong mirror đều an toàn. Quy trình đồng bộ mirror cần xác minh nguồn gốc, checksum và phiên bản trước khi đưa package vào kho dùng chung. Hạn chế quyền ghi mirror và lưu log thay đổi để có thể truy vết.

## 11. Chính sách cho phép và từ chối provider

Một tổ chức có thể xây dựng allowlist provider để chỉ những source address được phê duyệt mới được sử dụng trong môi trường phát triển hoặc CI/CD.

Một chính sách thực tế có thể gồm:

- Chỉ cho phép provider chính thức hoặc provider nội bộ đã qua review.
- Yêu cầu source address đầy đủ, không dựa vào suy đoán từ local name.
- Giới hạn version constraint theo major version đã được kiểm thử.
- Yêu cầu commit .terraform.lock.hcl.
- Dùng mirror nội bộ cho provider được phép trong môi trường CI.
- Chặn hoặc yêu cầu phê duyệt riêng với provider cộng đồng chưa được đánh giá.
- Review mọi thay đổi required_providers và lock file trong pull request.

Có thể thực thi một phần chính sách nguồn cài đặt bằng provider_installation trong CLI configuration. Đối với môi trường tổ chức, nên kết hợp với quy tắc repository, quyền phê duyệt pull request, runner được quản lý và chính sách của nền tảng Terraform đang sử dụng.

Chính sách phải nêu rõ ai có quyền phê duyệt provider mới, ai được cập nhật mirror, cách xử lý lỗ hổng bảo mật và thời gian loại bỏ phiên bản không còn được hỗ trợ. Một danh sách cho phép chỉ có giá trị khi được duy trì và áp dụng nhất quán trên các môi trường.

## 12. Tích hợp kiểm soát provider vào CI/CD

Pipeline nên phát hiện thay đổi provider trước khi chạy plan hoặc apply. Một quy trình tham khảo:

```text
Pull request
    |
    v
Review required_providers và source address
    |
    v
Kiểm tra version constraint và lock file
    |
    v
terraform init -lockfile=readonly
    |
    v
terraform validate
    |
    v
terraform plan
    |
    v
Review kế hoạch và phê duyệt triển khai
```

Trong pipeline:

1. Kiểm tra các provider mới có nằm trong allowlist hay không.
2. Yêu cầu lock file đã được commit và phù hợp với cấu hình.
3. Chạy terraform init -lockfile=readonly để phát hiện lock file thiếu hoặc cần cập nhật.
4. Chạy terraform validate và terraform plan trong runner có nguồn cài đặt được kiểm soát.
5. Lưu log xác minh provider và artifact plan theo chính sách bảo mật của tổ chức.
6. Chỉ triển khai sau khi thay đổi dependency và kế hoạch hạ tầng được review.

Việc nâng cấp provider nên diễn ra trong pull request riêng hoặc phạm vi thay đổi có thể đánh giá rõ ràng. Nhóm có thể chạy kiểm thử trong môi trường phát triển trước, sau đó mới cập nhật lock file và đưa phiên bản đã kiểm tra vào pipeline sản xuất.

## 13. Xử lý tình huống xác minh thất bại

Khi Terraform báo lỗi liên quan đến chữ ký hoặc checksum, cần giữ nguyên bằng chứng và xác định nguyên nhân trước khi tiếp tục.

| Tình huống | Việc cần kiểm tra |
| --- | --- |
| Checksum không khớp | Provider package tải về, lock file, mirror và nguồn phát hành |
| Chữ ký không xác minh được | Khóa ký, thông tin publisher và metadata phát hành |
| Provider source không đúng | required_providers, namespace, hostname và module con |
| Lock file thay đổi bất ngờ | Diff file khóa, lệnh init đã chạy và version constraint |
| Provider không có package cho platform | Hệ điều hành/kiến trúc runner và danh sách platform được khóa |
| Mirror không có provider | Quy trình đồng bộ, include/exclude và source address |

Quy trình xử lý:

1. Dừng bước triển khai phụ thuộc vào provider chưa xác minh.
2. Lưu thông báo lỗi, source address, phiên bản và môi trường chạy.
3. Kiểm tra thay đổi gần nhất trong required_providers và .terraform.lock.hcl.
4. Đối chiếu gói và checksum với Registry hoặc mirror được tổ chức tin cậy.
5. Xác nhận khóa ký hoặc thông tin publisher qua kênh đáng tin cậy nếu có cảnh báo về chữ ký.
6. Chỉ cập nhật lock file hoặc mirror sau khi đã xác định được nguyên nhân và có review.

Không nên tắt xác minh, xóa lock file, tải binary từ một URL không rõ nguồn hoặc chấp nhận khóa ký mới chỉ để làm pipeline chạy tiếp. Nếu cần thay đổi nguồn tin cậy, thay đổi đó phải được phê duyệt và ghi lại theo quy trình quản trị dependency.

## 14. Những nhầm lẫn thường gặp

**Provider có trên Registry nghĩa là tổ chức đã phê duyệt.** Không đúng. Registry là nơi phân phối và cung cấp thông tin; allowlist nội bộ quyết định provider nào được phép dùng.

**Checksum đúng nghĩa là provider an toàn tuyệt đối.** Không đúng. Checksum xác minh tính toàn vẹn so với giá trị tin cậy, không chứng minh mã không có lỗ hổng.

**Version constraint đã đủ để mọi máy dùng cùng phiên bản.** Không đúng. Constraint đặt phạm vi được phép; lock file ghi phiên bản cụ thể và checksum để giữ lựa chọn nhất quán.

**Xóa .terraform.lock.hcl là cách xử lý lỗi checksum.** Không đúng. Việc xóa file khóa có thể khiến Terraform chọn dependency mới mà chưa được review.

**terraform init -upgrade chỉ tải lại đúng phiên bản cũ.** Không đúng. Lệnh này có thể chọn phiên bản mới hơn nằm trong constraint và cập nhật lock file.

**Lock file khóa cả provider lẫn module.** Không đúng. .terraform.lock.hcl khóa lựa chọn provider; module dependency cần được quản lý bằng nguồn và phiên bản module.

**Dùng mirror là không cần kiểm tra chữ ký và checksum.** Không đúng. Mirror thay đổi nơi phân phối, không loại bỏ yêu cầu xác minh tính toàn vẹn và nguồn gốc.

## 15. Checklist quản trị provider

Trước khi thêm hoặc cập nhật provider, hãy xác nhận:

- [ ] Source address và namespace đúng với nhà phát hành dự kiến.
- [ ] Publisher, tài liệu và lịch sử phát hành đã được đánh giá.
- [ ] Provider nằm trong danh sách được phép sử dụng của nhóm.
- [ ] Version constraint thể hiện phạm vi cập nhật có chủ đích.
- [ ] .terraform.lock.hcl được tạo/cập nhật bởi Terraform và được review.
- [ ] Checksum có cho các nền tảng mà nhóm và CI cần dùng.
- [ ] Nguồn cài đặt hoặc mirror nằm trong phạm vi kiểm soát.
- [ ] CI chạy init ở chế độ phù hợp với chính sách lock file.
- [ ] Thay đổi provider được kiểm thử và phê duyệt trước khi apply.
- [ ] Có quy trình xử lý khi chữ ký, checksum hoặc nguồn phát hành bị cảnh báo.

Checklist này nên được điều chỉnh theo mô hình vận hành, công cụ registry, nền tảng CI/CD và yêu cầu bảo mật của tổ chức.

## 16. Tự kiểm tra mức độ hiểu bài

1. Vì sao cần kiểm tra source address thay vì chỉ nhìn local name của provider?
2. Chữ ký phát hành và checksum hỗ trợ xác minh những khía cạnh nào? Chúng không chứng minh được điều gì?
3. .terraform.lock.hcl lưu thông tin gì và vì sao nên commit file này?
4. Version constraint khác lock file ở điểm nào?
5. Khi nào nên dùng terraform init -upgrade, và vì sao không nên dùng nó như mặc định trong mọi lần triển khai?
6. terraform init -lockfile=readonly giúp kiểm soát điều gì trong CI?
7. Vì sao sử dụng network mirror vẫn cần xác minh checksum và quản lý quyền ghi mirror?
8. Cần làm gì khi Terraform báo checksum không khớp hoặc chữ ký provider không xác minh được?

Khi trả lời được các câu hỏi này, người học có thể đánh giá nguồn provider, giải thích vai trò của chữ ký và checksum, quản lý phiên bản qua lock file, cấu hình nguồn cài đặt và đưa chính sách sử dụng provider vào quy trình CI/CD.
