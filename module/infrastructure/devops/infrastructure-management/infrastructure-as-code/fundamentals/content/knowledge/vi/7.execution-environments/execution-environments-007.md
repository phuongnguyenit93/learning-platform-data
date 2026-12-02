# Quản lý phiên bản công cụ, provider và tệp khóa phụ thuộc

Một dự án Infrastructure as Code (IaC) không chỉ phụ thuộc vào mã nguồn. Kết quả triển khai còn phụ thuộc vào phiên bản chương trình thực thi, provider, module và các thành phần mà chúng sử dụng. Nếu máy của lập trình viên, máy CI và môi trường production chạy các phiên bản khác nhau, cùng một cấu hình có thể được phân tích, lập kế hoạch hoặc áp dụng theo cách khác nhau.

Quản lý phiên bản giúp nhóm biết chính xác công cụ nào đã tạo ra một kế hoạch, provider nào đã chuyển cấu hình thành lời gọi API và những dependency nào được sử dụng. Tệp khóa phụ thuộc (dependency lock file) ghi nhận lựa chọn phiên bản cụ thể của một số dependency để các lần khởi tạo dự án có thể tái lập. Đây là phần quan trọng trong việc tổ chức mã IaC, rà soát thay đổi và xây dựng pipeline CI/CD an toàn của module DEVOPS_IAC_FUNDAMENTALS.

## 1. Những thành phần cần quản lý phiên bản

Một dự án IaC thường có nhiều lớp phiên bản. Cần phân biệt chúng vì mỗi lớp có cơ chế khai báo và khóa riêng.

| Thành phần | Vai trò | Cách kiểm soát thường dùng |
| --- | --- | --- |
| Công cụ IaC | Phân tích cấu hình, tạo plan, quản lý state và điều phối thao tác | Ràng buộc phiên bản trong mã; cài đặt phiên bản cụ thể trong máy hoặc container CI |
| Provider | Kết nối mô hình tài nguyên với API của nền tảng | Khai báo source và version constraint; ghi nhận phiên bản đã chọn trong lock file |
| Module | Đóng gói cấu hình và logic tái sử dụng | Khóa phiên bản module registry hoặc Git ref; kiểm soát mã nguồn local |
| Plugin và thành phần bổ trợ | Mở rộng hoặc hỗ trợ quy trình thực thi | Khóa phiên bản theo cơ chế của công cụ hoặc môi trường build |
| Dịch vụ/API đích | Nền tảng nhận yêu cầu tạo và cập nhật tài nguyên | Ghi nhận phiên bản API nếu có thể; kiểm thử thay đổi và xác minh hành vi thực tế |

Không phải tất cả thành phần đều được một tệp khóa duy nhất quản lý. Ví dụ với Terraform, tệp .terraform.lock.hcl khóa lựa chọn phiên bản provider và checksum của các gói provider. Tệp này không khóa phiên bản Terraform CLI và cũng không phải tệp khóa phiên bản module. Những phần đó cần được quản lý bằng cơ chế riêng.

## 2. Quản lý phiên bản công cụ IaC

Công cụ IaC quyết định cách đọc cú pháp, diễn giải biểu thức, xử lý state, tạo kế hoạch và thực hiện quy trình. Một phiên bản mới có thể bổ sung tính năng, sửa lỗi, thay đổi hành vi hoặc ngừng hỗ trợ một số cấu hình cũ.

Với Terraform, có thể khai báo phạm vi phiên bản CLI được hỗ trợ bằng required_version:

~~~hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"
}
~~~

Ràng buộc này giúp từ chối phiên bản nằm ngoài phạm vi tương thích. Nó không tự cài đặt một phiên bản cụ thể và không ghi nhận phiên bản thực tế đã dùng. Pipeline vẫn cần chọn rõ phiên bản Terraform, chẳng hạn thông qua image container đã ghim phiên bản, công cụ quản lý phiên bản hoặc bước cài đặt có kiểm tra.

Trong một quy trình cần tái lập chặt chẽ, nên ghi nhận phiên bản CLI chính xác được dùng cho mỗi lần plan và apply. Nếu dùng container, có thể ghim image bằng tag phiên bản cụ thể và tốt hơn nữa là digest bất biến. Nếu dùng công cụ quản lý phiên bản, cần bảo đảm cả máy phát triển lẫn CI đọc cùng cấu hình phiên bản.

Không nên chỉ dựa vào phiên bản mới nhất có sẵn trên máy. Một lần chạy với phiên bản mới có thể tạo plan khác, phát hiện thay đổi schema state hoặc yêu cầu nâng cấp cấu hình. Việc nâng cấp công cụ cần được xem như một thay đổi có kiểm soát: đọc ghi chú phát hành, kiểm tra tương thích provider và module, chạy validate, tạo plan trong môi trường thử nghiệm và lưu kết quả rà soát.

## 3. Khai báo và ràng buộc phiên bản provider

Provider là thành phần triển khai giao tiếp giữa IaC và API của nền tảng. Provider xác định tài nguyên, data source, thuộc tính, quy tắc chuyển đổi và cách đọc trạng thái thực tế. Vì vậy, thay đổi phiên bản provider có thể ảnh hưởng trực tiếp đến kế hoạch và thao tác với hạ tầng.

Trong Terraform, provider thường được khai báo trong khối required_providers:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}
~~~

Thuộc tính source xác định địa chỉ nguồn provider, thường gồm namespace và tên provider. Thuộc tính version đặt ra tập phiên bản được chấp nhận. Công cụ sẽ chọn một phiên bản phù hợp với ràng buộc và các dependency liên quan.

### 3.1. Hiểu version constraint

Ràng buộc phiên bản xác định tập phiên bản mà dự án cho phép sử dụng. Một vài dạng thường gặp:

| Ràng buộc | Ý nghĩa khái quát |
| --- | --- |
| >= 5.20.0 | Chấp nhận phiên bản từ 5.20.0 trở lên |
| < 6.0.0 | Chấp nhận phiên bản thấp hơn 6.0.0 |
| >= 5.20.0, < 6.0.0 | Giới hạn trong nhánh tương thích 5.x từ 5.20.0 |
| ~> 5.20.0 | Chấp nhận từ 5.20.0 đến trước 5.21.0 |
| ~> 5.20 | Chấp nhận từ 5.20.0 đến trước 6.0.0 |
| = 5.20.1 | Chỉ chấp nhận đúng phiên bản 5.20.1 |

Ràng buộc rộng giúp dự án tiếp nhận bản sửa lỗi mới dễ hơn nhưng cũng mở rộng phạm vi phiên bản có thể được chọn khi khởi tạo dependency. Ràng buộc hẹp giúp giới hạn thay đổi, nhưng có thể khiến dự án bỏ lỡ bản vá hoặc yêu cầu nâng cấp thường xuyên hơn.

Một cách làm phổ biến là dùng ràng buộc tương thích có chủ đích trong mã nguồn, sau đó dùng lock file để ghi lại phiên bản cụ thể đã được chọn. Khi muốn cập nhật, nhóm thực hiện nâng cấp có chủ đích, kiểm thử và review thay đổi lock file.

### 3.2. Provider có thể ảnh hưởng tới state

Provider không chỉ tạo tài nguyên mà còn đọc lại trạng thái của chúng. Phiên bản mới có thể thay đổi schema, cách chuẩn hóa thuộc tính hoặc cách biểu diễn một giá trị trong state. Một số thay đổi có thể khiến Terraform cần nâng cấp dữ liệu state hoặc đề xuất thay thế tài nguyên.

Trước khi nâng cấp provider, cần đọc ghi chú phát hành và kiểm tra hướng dẫn nâng cấp state nếu có. Nên sao lưu state theo quy trình của backend, thử nghiệm trên môi trường đại diện và rà soát các thay đổi create, update, replace hoặc destroy trong plan.

## 4. Tệp khóa phụ thuộc của Terraform

Khi chạy terraform init, Terraform giải quyết các ràng buộc provider, chọn phiên bản phù hợp và ghi lựa chọn đó vào .terraform.lock.hcl. Tệp khóa lưu địa chỉ provider, phiên bản đã chọn và các checksum dùng để xác minh gói provider tải về.

Ví dụ rút gọn về cấu trúc:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.20.1"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:..."
  ]
}
~~~

Các chuỗi checksum trong ví dụ chỉ minh họa cấu trúc; giá trị thực tế do Terraform tạo và xác minh. Không tự viết hoặc sửa checksum bằng tay.

### 4.1. Vì sao cần commit lock file?

Nếu dự án chỉ có version constraint mà không có lock file, hai lần terraform init ở hai thời điểm có thể chọn hai phiên bản provider khác nhau miễn là cả hai đều thỏa mãn ràng buộc. Khi lock file được commit, các thành viên và pipeline có thể dùng cùng lựa chọn provider đã được ghi nhận.

Vì vậy, với dự án Terraform dùng chung, .terraform.lock.hcl thường cần được đưa vào hệ thống quản lý phiên bản cùng mã nguồn. Khi review pull request, thay đổi lock file là tín hiệu cho biết lựa chọn provider đã thay đổi và cần được kiểm tra.

Lock file cũng chứa checksum để Terraform xác minh gói provider tải về phù hợp với những nội dung đã được ghi nhận. Cơ chế này giúp phát hiện gói không khớp với checksum đã khóa. Nó không thay thế việc kiểm tra nguồn provider, bảo vệ kho mã nguồn hoặc quản lý quyền truy cập.

### 4.2. Những gì lock file không khóa

Trong Terraform, .terraform.lock.hcl tập trung vào provider. Tệp này không khóa:

- Phiên bản Terraform CLI đang chạy.
- Phiên bản module được lấy từ Terraform Registry hoặc Git.
- Phiên bản dịch vụ đích hay hành vi API mà nhà cung cấp thay đổi ở phía máy chủ.
- Giá trị đầu vào, biến môi trường, secret hoặc mọi dữ liệu runtime của một lần triển khai.

Module cần được kiểm soát riêng. Với module từ registry, có thể khai báo version cụ thể hoặc một phạm vi phù hợp với chính sách nâng cấp. Với module từ Git, nên tham chiếu tag hoặc commit xác định thay vì nhánh có thể thay đổi. Với module local, phiên bản cần được quản lý thông qua lịch sử và quy trình phát hành của kho mã nguồn.

Thư mục .terraform chứa các dependency đã tải và dữ liệu làm việc cục bộ. Thông thường không commit thư mục này; cần commit lock file để chia sẻ lựa chọn provider, đồng thời dùng cơ chế cache riêng của CI nếu muốn tăng tốc tải dependency.

## 5. Khởi tạo dependency và cập nhật lock file

Một số lệnh Terraform thường dùng:

~~~bash
# Khởi tạo backend và tải provider/module theo cấu hình hiện tại
terraform init

# Kiểm tra cấu hình
terraform validate

# Chỉ nâng cấp lựa chọn dependency trong phạm vi version constraint
terraform init -upgrade

# Tạo hoặc bổ sung checksum cho các nền tảng cụ thể
terraform providers lock -platform=linux_amd64 -platform=windows_amd64

# Khởi tạo trong CI và từ chối thay đổi lock file
terraform init -lockfile=readonly
~~~

Ý nghĩa và cách dùng:

- terraform init chuẩn bị thư mục làm việc, khởi tạo backend và cài dependency. Nếu lock file đã tồn tại và hợp lệ, Terraform dùng các phiên bản provider đã khóa.
- terraform init -upgrade yêu cầu Terraform cập nhật lựa chọn provider trong lock file và nâng cấp các module theo nguồn cùng ràng buộc phiên bản đã khai báo. Phiên bản module không được ghi trong .terraform.lock.hcl. Đây là thao tác nâng cấp, nên thực hiện trong nhánh thay đổi riêng và review diff của lock file cùng các dependency đã tải.
- terraform providers lock có thể bổ sung checksum cho các nền tảng cần hỗ trợ, hữu ích khi nhóm phát triển trên nhiều hệ điều hành hoặc pipeline chạy trên nhiều kiến trúc.
- terraform init -lockfile=readonly yêu cầu khởi tạo mà không sửa lock file. Nếu dependency hiện tại không phù hợp với lock file hoặc cần cập nhật lock file, quá trình init sẽ báo lỗi để nhóm xử lý thay đổi có chủ đích.

Không nên chạy -upgrade một cách tự động trong mọi pipeline triển khai. Nếu CI tự cập nhật provider ở mỗi lần chạy, cùng một commit có thể dùng dependency khác nhau theo thời điểm. Thay đổi dependency nên được tạo, kiểm thử và review trước khi đưa vào pipeline apply.

## 6. Quy trình nâng cấp phiên bản có kiểm soát

Nâng cấp công cụ hoặc provider có thể làm thay đổi cách đọc cấu hình, state và API. Một quy trình có kiểm soát thường gồm:

1. **Xác định lý do nâng cấp.** Ví dụ cần bản vá bảo mật, sửa lỗi provider, hỗ trợ thuộc tính mới hoặc tương thích với phiên bản công cụ.
2. **Đọc ghi chú phát hành.** Tìm breaking changes, thay đổi schema, thuộc tính deprecated, thay đổi mặc định và yêu cầu nâng cấp state.
3. **Kiểm tra ràng buộc.** Xác định version constraint hiện tại có cho phép phiên bản đích hay cần sửa.
4. **Tạo thay đổi dependency riêng.** Cập nhật phiên bản công cụ trong cấu hình môi trường; chạy init -upgrade để cập nhật provider lock file khi phù hợp.
5. **Kiểm tra diff.** Xem provider nào thay đổi, phiên bản cũ/mới, checksum và thay đổi cấu hình liên quan.
6. **Chạy kiểm tra tĩnh.** Thực hiện format, validate, lint và các kiểm tra policy cần thiết.
7. **Tạo plan trên môi trường thử nghiệm.** Rà soát các thay đổi cập nhật, thay thế hoặc xóa tài nguyên; kiểm tra tác động với dữ liệu và dịch vụ phụ thuộc.
8. **Kiểm thử hành vi.** Áp dụng trong môi trường đại diện, kiểm tra kết nối, quyền, mã hóa, sao lưu và sức khỏe ứng dụng.
9. **Phê duyệt và phát hành.** Merge lock file cùng thay đổi cấu hình sau khi các kiểm tra đạt yêu cầu.
10. **Theo dõi sau nâng cấp.** Quan sát lỗi provider, cảnh báo, drift và hành vi dịch vụ sau khi apply.

Nếu nâng cấp Terraform CLI và provider cùng lúc, việc tìm nguyên nhân khi có lỗi sẽ khó hơn. Khi có thể, nên tách các thay đổi lớn để dễ đánh giá tác động. Với bản nâng cấp bảo mật khẩn cấp, nhóm vẫn cần ghi nhận lý do, kiểm tra tương thích và có kế hoạch rollback phù hợp.

## 7. Tích hợp quản lý phiên bản vào CI/CD

CI cần dùng cùng phiên bản công cụ và dependency đã được review trong kho mã nguồn. Một pipeline kiểm tra pull request có thể thực hiện:

~~~bash
# Ví dụ chuỗi kiểm tra trong thư mục root module
terraform version
terraform init -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform plan
~~~

Đối với pipeline triển khai, cần dùng cùng phiên bản công cụ và lock file đã được kiểm tra. Plan nên được lưu cùng commit, môi trường, đầu vào không nhạy cảm và thông tin phiên bản. Trước khi apply, cần xác minh plan vẫn phù hợp với state và điều kiện hiện tại theo quy trình của nhóm.

Một số nguyên tắc quan trọng:

- **Cài đặt công cụ có thể tái lập:** pin phiên bản CLI hoặc dùng container image có phiên bản/digest cố định.
- **Dùng lock file đã commit:** CI không tự chọn provider mới ngoài thay đổi được review.
- **Không lộ bí mật:** không ghi secret vào log, artifact plan hoặc metadata pipeline; bảo vệ file plan và state theo quyền phù hợp.
- **Tách kiểm tra và apply:** pull request tạo plan để review; apply chỉ chạy ở môi trường được bảo vệ sau khi đáp ứng điều kiện phê duyệt.
- **Giữ cùng dependency giữa các bước:** tránh tạo plan bằng một bộ phiên bản rồi apply bằng bộ phiên bản khác.
- **Lưu bằng chứng:** ghi nhận phiên bản CLI, provider, module, commit mã nguồn và kết quả kiểm tra để truy vết.

Tệp lock file không thay thế việc pin CLI. Nếu lock file ghi provider phiên bản 5.20.1 nhưng máy CI chạy một phiên bản Terraform khác với máy phát triển, hành vi của công cụ vẫn có thể khác. Pipeline cần quản lý cả hai lớp.

## 8. Nhiều hệ điều hành và kiến trúc triển khai

Provider thường được phân phối dưới dạng gói riêng cho từng hệ điều hành và kiến trúc CPU. Một nhóm có thể phát triển trên Windows x86_64 nhưng chạy CI trên Linux x86_64, hoặc triển khai từ runner ARM64.

Lock file ghi checksum cho các gói provider được xác minh. Khi dự án cần chạy trên nhiều nền tảng, có thể chuẩn bị checksum cho từng nền tảng được hỗ trợ bằng lệnh providers lock với các tùy chọn platform. Việc này giúp người dùng trên nền tảng khác có thể xác minh gói provider bằng lock file đã commit.

Không nên giả định một provider có sẵn cho mọi kiến trúc hoặc mọi hệ điều hành. Cần kiểm tra nền tảng được provider hỗ trợ, thử init trên runner đại diện và thống nhất phiên bản công cụ giữa các môi trường.

## 9. Phân biệt lock file, cache và state

Ba khái niệm này thường bị nhầm lẫn:

| Thành phần | Mục đích | Có nên chia sẻ/commit? |
| --- | --- | --- |
| Lock file | Ghi nhận lựa chọn phiên bản provider và checksum | Thường commit vào kho mã nguồn |
| Dependency cache | Lưu gói đã tải để giảm thời gian cài đặt | Có thể cache trong CI; không thay thế lock file |
| State | Ghi nhận ánh xạ và thuộc tính tài nguyên do IaC quản lý | Lưu ở backend phù hợp, bảo vệ quyền truy cập; không commit tùy tiện vào repo |
| Thư mục làm việc .terraform | Lưu dependency đã cài và dữ liệu làm việc cục bộ | Thông thường không commit |

Cache chỉ giúp tải nhanh hơn. Cache bị xóa không làm mất lựa chọn phiên bản nếu lock file còn nguyên; ngược lại, cache có thể chứa gói cũ hoặc không đáng tin cậy nên vẫn cần checksum và cơ chế xác minh.

State phản ánh các tài nguyên được công cụ quản lý và có thể chứa dữ liệu nhạy cảm. Nó cần được sao lưu, khóa và phân quyền phù hợp. Lock file không chứa state và không thể thay thế backend state.

## 10. Những lỗi thường gặp khi quản lý phiên bản

**Chỉ khai báo version constraint mà không commit lock file.** Các lần init có thể chọn phiên bản provider khác nhau trong cùng phạm vi. Hãy commit lock file và dùng chế độ readonly trong CI triển khai.

**Nghĩ rằng lock file khóa cả Terraform CLI và module.** Lock file của Terraform chủ yếu khóa provider. Hãy pin CLI và quản lý phiên bản module bằng cơ chế riêng.

**Tự sửa lock file hoặc checksum bằng tay.** Điều này có thể làm sai thông tin xác minh. Hãy để Terraform tạo và cập nhật lock file bằng các lệnh phù hợp.

**Chạy init -upgrade trong mọi lần deploy.** Pipeline có thể tự tiếp nhận phiên bản mới mà chưa qua review. Hãy tạo một thay đổi nâng cấp riêng, kiểm thử và commit lock file.

**Dùng ràng buộc provider quá rộng mà không có quy trình nâng cấp.** Dự án có thể nhận thay đổi không dự kiến ở lần init sau. Hãy chọn phạm vi tương thích có chủ đích và kiểm soát việc cập nhật.

**Dùng nhánh Git thay vì ref xác định cho module.** Nội dung module có thể thay đổi dù mã gọi module không đổi. Hãy tham chiếu tag hoặc commit cụ thể.

**Tạo plan và apply bằng hai bộ phiên bản khác nhau.** Kết quả apply có thể không còn tương ứng với plan đã review. Hãy giữ nguyên công cụ và dependency giữa hai bước.

**Chỉ kiểm tra lock file mà không đọc plan.** Phiên bản dependency giống nhau không bảo đảm thay đổi hạ tầng an toàn. Hãy rà soát tác động tài nguyên và kiểm thử sau nâng cấp.

## 11. Checklist trước khi phát hành thay đổi dependency

- Phiên bản công cụ IaC được xác định rõ và CI dùng cùng phiên bản đã kiểm tra chưa?
- Các provider có source address và version constraint phù hợp không?
- Lock file đã được tạo, review và commit chưa?
- Module registry hoặc Git dependency đã được ghim phiên bản hoặc ref xác định chưa?
- Các nền tảng CI và máy phát triển cần hỗ trợ đã có checksum provider phù hợp chưa?
- Ghi chú phát hành và thay đổi tương thích đã được xem xét chưa?
- Plan có phát sinh replace, destroy hoặc thay đổi quyền, mạng, dữ liệu ngoài dự kiến không?
- State đã được sao lưu theo quy trình trước khi nâng cấp có ảnh hưởng schema chưa?
- Pipeline có dùng lock file readonly và tránh tự nâng cấp dependency khi deploy không?
- Có kiểm thử sau nâng cấp và bằng chứng phiên bản để truy vết không?

## Kết luận

Quản lý phiên bản IaC cần bao phủ công cụ thực thi, provider, module và môi trường chạy. Mỗi lớp có cơ chế riêng: ràng buộc phiên bản giúp xác định phạm vi tương thích; lock file ghi nhận lựa chọn provider cụ thể và checksum; pipeline pin phiên bản CLI; module cần được ghim bằng version hoặc Git ref xác định.

Khi lock file được commit, CI sử dụng dependency ở chế độ kiểm soát, và nâng cấp được thực hiện qua quy trình review, plan và kiểm thử, nhóm có thể tái lập kết quả tốt hơn và phát hiện sớm thay đổi do dependency. Điều này giúp các lần triển khai IaC nhất quán, có thể truy vết và an toàn hơn.
