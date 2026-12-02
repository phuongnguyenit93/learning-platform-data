# Khai báo required_version cho Terraform CLI

Terraform configuration có thể phụ thuộc vào những tính năng chỉ xuất hiện trong một số phiên bản Terraform CLI. Nếu máy của kỹ sư và runner CI/CD dùng các phiên bản khác nhau, cùng một repository có thể cho kết quả kiểm tra khác nhau hoặc không chạy được trên một số môi trường. Khai báo ràng buộc phiên bản giúp Terraform từ chối chạy cấu hình với CLI không đáp ứng yêu cầu đã xác định.

Thuộc tính **required_version** nằm trong khối **terraform** và mô tả dải phiên bản Terraform CLI mà cấu hình hỗ trợ. Nó giúp nhóm công bố phiên bản tối thiểu, giới hạn các phiên bản chưa được hỗ trợ và làm rõ kế hoạch nâng cấp. Thuộc tính này không tự tải hoặc cài Terraform; việc chọn binary vẫn do người vận hành, công cụ quản lý phiên bản hoặc pipeline đảm nhiệm.

Bài học này giải thích cú pháp ràng buộc phiên bản, cách chọn giới hạn phù hợp, cách các module phối hợp yêu cầu phiên bản và quy trình đồng bộ Terraform CLI giữa máy phát triển với CI/CD.

## 1. Vì sao cần khai báo phiên bản Terraform CLI?

Terraform CLI gồm Terraform Core và các thành phần đi kèm để đọc cấu hình, lập kế hoạch, điều phối provider và thực hiện thao tác state. Các phiên bản khác nhau có thể bổ sung cú pháp HCL, tính năng ngôn ngữ, tùy chọn CLI hoặc thay đổi hành vi.

Một cấu hình sử dụng tính năng mới có thể không chạy trên CLI cũ. Ví dụ, nếu module dùng một cú pháp chỉ được hỗ trợ từ một phiên bản nhất định, người dùng phiên bản cũ có thể nhận lỗi parse hoặc lỗi kiểm tra cấu hình.

Ràng buộc phiên bản giúp:

- Công bố phiên bản Terraform tối thiểu cần có.
- Ngăn chạy cấu hình với phiên bản nằm ngoài dải được dự án hỗ trợ.
- Đồng bộ kỳ vọng giữa máy phát triển và pipeline.
- Hạn chế việc vô tình dùng một major version chưa được kiểm thử.
- Hỗ trợ quy trình nâng cấp có kế hoạch và có review.

Không có ràng buộc phiên bản, người dùng có thể tự chạy một CLI rất cũ hoặc rất mới mà repository chưa được kiểm tra với phiên bản đó. Kết quả là lỗi có thể xuất hiện muộn trong plan/apply hoặc hành vi giữa các môi trường không nhất quán.

## 2. Khai báo required_version ở đâu?

Khai báo trong khối **terraform** của một module:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Ví dụ trên cho phép Terraform CLI từ 1.6.0 trở lên nhưng thấp hơn 2.0.0. Các điều kiện cách nhau bằng dấu phẩy được hiểu là phải thỏa mãn đồng thời.

Một root module thực tế có thể khai báo cả phiên bản CLI và provider:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Hai loại yêu cầu này kiểm soát hai thành phần khác nhau:

- **required_version** giới hạn phiên bản Terraform CLI.
- **required_providers** xác định provider source và các phiên bản provider được phép sử dụng.

Không đặt **required_version** bên trong block **required_providers**. Nó là thuộc tính trực tiếp của block **terraform**.

### 2.1. Một ví dụ root module đầy đủ hơn

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = ">= 3.6.0, < 4.0.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

Cấu hình này nói rằng root module cần Terraform CLI trong dải 1.6.x trở lên nhưng chưa hỗ trợ 2.x; AWS provider phải thuộc nhánh tương thích 5.x theo constraint đã khai báo; Random provider cần từ 3.6.0 tới trước 4.0.0.

Terraform sẽ kiểm tra các ràng buộc khi xử lý cấu hình. Nếu phiên bản CLI hiện tại không thỏa mãn, Terraform báo lỗi và yêu cầu dùng phiên bản phù hợp.

## 3. Cú pháp version constraint

Giá trị **required_version** là một chuỗi constraint. Terraform hỗ trợ các toán tử so sánh phổ biến:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| **=** | Bằng đúng phiên bản | = 1.10.5 |
| **!=** | Loại trừ phiên bản | != 1.9.0 |
| **>** | Lớn hơn | > 1.6.0 |
| **>=** | Lớn hơn hoặc bằng | >= 1.6.0 |
| **<** | Nhỏ hơn | < 2.0.0 |
| **<=** | Nhỏ hơn hoặc bằng | <= 1.10.5 |
| **~>** | Pessimistic constraint, giới hạn theo phần phiên bản đã chỉ định | ~> 1.6.0 |

Có thể kết hợp nhiều điều kiện bằng dấu phẩy. Terraform chỉ chấp nhận một phiên bản khi phiên bản đó đáp ứng tất cả điều kiện trong chuỗi.

### 3.1. Giới hạn phiên bản tối thiểu

Ví dụ:

~~~hcl
terraform {
  required_version = ">= 1.6.0"
}
~~~

Cấu hình chấp nhận phiên bản 1.6.0 và các phiên bản mới hơn. Cách này phù hợp khi dự án chỉ cần bảo đảm một tính năng có từ phiên bản tối thiểu và đã có chính sách kiểm thử các phiên bản mới.

Tuy nhiên, chỉ đặt giới hạn dưới có thể cho phép cả major version mới mà nhóm chưa đánh giá. Nếu tổ chức chưa kiểm thử major mới, nên thêm giới hạn trên.

### 3.2. Giới hạn cả phiên bản tối thiểu và tối đa

Ví dụ:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Ràng buộc này cho phép các phiên bản từ 1.6.0 đến trước 2.0.0. Nó thường phù hợp với repository muốn nhận các bản phát hành tương thích trong cùng major, đồng thời yêu cầu đánh giá riêng khi Terraform chuyển sang major tiếp theo.

Giới hạn trên không thay thế việc kiểm thử. Một minor release vẫn có thể thay đổi hành vi theo cách ảnh hưởng tới cấu hình hoặc provider cụ thể; nhóm cần kiểm thử phiên bản mới trong pipeline trước khi sử dụng rộng rãi.

### 3.3. Khóa chính xác một phiên bản

Có thể yêu cầu đúng một phiên bản:

~~~hcl
terraform {
  required_version = "= 1.10.5"
}
~~~

Cách này làm rõ mọi môi trường phải dùng đúng Terraform 1.10.5. Nó hữu ích khi dự án cần tái tạo một môi trường kiểm thử cố định hoặc đang trong giai đoạn nâng cấp có kiểm soát.

Nhược điểm là mọi bản vá hoặc bản phát hành mới đều bị từ chối cho tới khi constraint được cập nhật. Nếu nhóm chọn pin chính xác, cần có người theo dõi bản vá bảo mật, lỗi và kế hoạch nâng cấp; tránh để pin trở thành rào cản khiến CLI quá cũ tồn tại lâu.

### 3.4. Dùng toán tử pessimistic ~>

Toán tử **~>** đặt một giới hạn trên dựa vào số thành phần phiên bản được viết.

Ví dụ:

~~~hcl
terraform {
  required_version = "~> 1.6.0"
}
~~~

Ràng buộc này tương đương dải từ 1.6.0 tới trước 1.7.0. Nó cho phép các bản patch trong nhánh 1.6, nhưng không tự chấp nhận 1.7.

Nếu viết:

~~~hcl
terraform {
  required_version = "~> 1.6"
}
~~~

Ràng buộc này tương đương dải từ 1.6.0 tới trước 2.0.0. Phần phiên bản cuối cùng được chỉ định quyết định độ rộng của dải cho phép.

| Constraint | Dải phiên bản được chấp nhận |
|---|---|
| **~> 1.6.0** | >= 1.6.0 và < 1.7.0 |
| **~> 1.6** | >= 1.6.0 và < 2.0.0 |
| **~> 1.10.2** | >= 1.10.2 và < 1.11.0 |

Không chọn **~>** theo thói quen. Hãy quyết định rõ nhóm muốn cho phép cập nhật patch hay cả minor release.

### 3.5. Loại trừ một phiên bản cụ thể

Khi một phiên bản có lỗi đã được xác định, có thể loại trừ nó:

~~~hcl
terraform {
  required_version = ">= 1.6.0, != 1.8.2, < 2.0.0"
}
~~~

Constraint này cho phép các phiên bản thỏa mãn giới hạn chung nhưng loại trừ 1.8.2. Đây là cách xử lý có mục tiêu khi cần tránh một bản phát hành cụ thể; cần ghi lý do trong issue hoặc tài liệu nâng cấp để nhóm biết khi nào có thể bỏ ngoại lệ.

Không nên tích lũy nhiều điều kiện loại trừ mà không có ngày xem xét lại. Khi nguyên nhân không còn, dọn constraint trong một thay đổi có review.

## 4. Chọn dải phiên bản phù hợp

Một constraint tốt cân bằng giữa khả năng tương thích và tính linh hoạt. Nó cần thể hiện phiên bản tối thiểu mà cấu hình thật sự cần, đồng thời giới hạn phạm vi mà nhóm chưa sẵn sàng hỗ trợ.

Có ba cách chọn thường gặp:

| Chiến lược | Ví dụ | Khi phù hợp |
|---|---|---|
| Dải mở từ mức tối thiểu | >= 1.6.0 | Dự án kiểm thử liên tục các phiên bản mới và chấp nhận major mới theo chính sách |
| Dải trong một major | >= 1.6.0, < 2.0.0 | Dự án muốn nhận các phiên bản 1.x sau khi kiểm thử |
| Pin chính xác | = 1.10.5 | Pipeline hoặc môi trường cần một phiên bản cố định trong giai đoạn xác định |

### 4.1. Chọn mức tối thiểu dựa trên tính năng đang dùng

Nếu module dùng cú pháp hoặc tính năng chỉ có từ một phiên bản nhất định, required_version cần đặt mức tối thiểu tương ứng. Không đặt thấp hơn chỉ để trông có vẻ tương thích rộng; người dùng CLI cũ sẽ gặp lỗi khi parse hoặc chạy cấu hình.

Ngược lại, không nâng mức tối thiểu chỉ vì nhóm đang cài phiên bản mới nhất. Nếu cấu hình vẫn chạy tốt trên một phiên bản thấp hơn mà tổ chức muốn hỗ trợ, hãy cân nhắc giữ mức tối thiểu thấp hơn và kiểm thử nó.

### 4.2. Chọn giới hạn trên theo chính sách hỗ trợ

Giới hạn trên thường được đặt trước major tiếp theo:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Khi Terraform phát hành 2.x, cấu hình sẽ yêu cầu đánh giá và cập nhật constraint trước khi dùng major mới. Điều này tạo điểm kiểm soát cho việc kiểm thử syntax, provider, pipeline và quy trình state.

Nếu tổ chức có chính sách kiểm thử và chấp nhận major mới tự động, có thể chọn dải khác. Quan trọng là constraint phản ánh phạm vi thực tế đã được hỗ trợ.

### 4.3. Không nhầm constraint với phiên bản đang cài

**required_version** chỉ mô tả phiên bản được phép. Nó không cho biết máy hiện đang dùng phiên bản nào và không cài phiên bản đó.

Kiểm tra binary hiện tại bằng:

~~~bash
terraform version
~~~

Đầu ra ví dụ:

~~~text
Terraform v1.10.5
on linux_amd64
~~~

Nếu phiên bản thực tế không đáp ứng constraint, cần cài/chọn binary khác theo công cụ quản lý môi trường của tổ chức.

## 5. required_version được kiểm tra như thế nào?

Terraform đọc cấu hình và so sánh phiên bản CLI đang chạy với các constraint trong module. Khi có ràng buộc không thỏa mãn, Terraform dừng thao tác và hiển thị lỗi.

Ví dụ một module yêu cầu:

~~~hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"
}
~~~

Nếu máy đang chạy Terraform 1.6.6, phiên bản đó thấp hơn mức tối thiểu. Thông báo lỗi có thể có dạng:

~~~text
Error: Unsupported Terraform Core version

This configuration does not support Terraform version 1.6.6.
A version satisfying the configured constraint is required.
~~~

Nội dung chính xác của lỗi phụ thuộc phiên bản Terraform và vị trí constraint. Cách xử lý là chuyển sang CLI đáp ứng tất cả yêu cầu, hoặc thay đổi constraint trong một thay đổi có chủ đích sau khi xác nhận cấu hình thực sự hỗ trợ phiên bản đó.

### 5.1. Constraint có thể xuất hiện ở nhiều module

Root module có thể gọi nhiều child module. Mỗi module có thể khai báo **required_version** riêng. Phiên bản CLI đang chạy phải thỏa mãn các constraint áp dụng cho toàn bộ cấu hình đã tải.

Ví dụ:

~~~text
root module:       >= 1.6.0, < 2.0.0
module.network:    >= 1.5.0, < 2.0.0
module.database:   >= 1.8.0, < 2.0.0
module.monitoring: >= 1.7.0, < 2.0.0
~~~

Trong ví dụ này, dải hợp lệ chung bắt đầu từ 1.8.0 và thấp hơn 2.0.0. Dù root module cho phép từ 1.6.0, module database nâng mức tối thiểu thực tế lên 1.8.0.

Nếu các constraint không có giao nhau, không có phiên bản Terraform CLI nào đáp ứng được toàn bộ cấu hình. Ví dụ một module yêu cầu dưới 1.6.0 trong khi module khác yêu cầu từ 1.8.0 trở lên. Cần điều chỉnh version requirement hoặc chọn phiên bản module tương thích.

### 5.2. Root module cần thể hiện yêu cầu vận hành

Child module nên khai báo mức tối thiểu cần cho chính module đó. Root module nên khai báo dải phiên bản mà đội triển khai đã chọn và kiểm thử.

Việc này giúp người dùng nhìn vào root module biết công cụ nào cần có để triển khai môi trường. Nếu một child module mới nâng mức tối thiểu, root module cần đánh giá thay đổi đó trước khi cập nhật.

## 6. Phân biệt required_version với required_providers

Đây là hai cấu hình thường bị nhầm vì đều chứa version constraint.

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

| Tiêu chí | required_version | required_providers |
|---|---|---|
| Đối tượng | Terraform CLI/Core | Plugin provider |
| Vị trí | Trực tiếp trong block terraform | Bên trong required_providers |
| Ví dụ | >= 1.6.0, < 2.0.0 | >= 5.0, < 6.0 |
| Mục đích | Giới hạn phiên bản CLI | Giới hạn phiên bản provider được phép chọn |
| Lock file | Không khóa phiên bản CLI | Provider selection được ghi trong .terraform.lock.hcl |
| Cài đặt | Do người vận hành/toolchain chọn CLI | terraform init cài provider phù hợp |

### 6.1. Lock file không thay thế required_version

Tệp **.terraform.lock.hcl** ghi nhận lựa chọn provider và checksum của provider. Nó không phải lock file cho Terraform CLI.

Do đó, repository có lock file vẫn cần cách quản lý phiên bản Terraform CLI riêng. Có thể dùng required_version trong HCL để kiểm tra tương thích, đồng thời dùng công cụ quản lý phiên bản hoặc cấu hình runner để chọn binary cụ thể.

### 6.2. Nâng cấp provider và nâng cấp CLI là hai thay đổi riêng

Khi nâng cấp provider, nhóm có thể cập nhật constraint trong required_providers và chạy init để cập nhật lock file theo quy trình.

Khi nâng cấp Terraform CLI, nhóm cần cập nhật toolchain hoặc cấu hình runner, kiểm tra required_version và kiểm thử lại cấu hình. Không dùng **terraform init -upgrade** như cách nâng cấp Terraform CLI; tùy chọn đó tập trung vào việc chọn phiên bản provider mới thỏa mãn constraint.

## 7. Quản lý Terraform CLI trên máy phát triển

Mọi thành viên nên biết phiên bản CLI đang dùng và cách chuyển sang phiên bản được dự án yêu cầu.

### 7.1. Kiểm tra phiên bản hiện tại

~~~bash
terraform version
~~~

Có thể dùng đầu ra JSON cho công cụ tự động:

~~~bash
terraform version -json
~~~

Dữ liệu phiên bản giúp script hoặc pipeline kiểm tra binary. Khi chia sẻ thông tin lỗi, hãy ghi cả phiên bản CLI và hệ điều hành/kiến trúc nếu điều đó ảnh hưởng tới khả năng tái hiện.

### 7.2. Dùng version manager hoặc cài đặt được quản lý

Nhóm có thể sử dụng một công cụ quản lý phiên bản Terraform hoặc cơ chế cài đặt nội bộ. Một số lựa chọn phổ biến là tfenv, tenv, asdf hoặc mise; cách cấu hình và hỗ trợ tùy phiên bản công cụ.

Có thể lưu phiên bản mong muốn trong tệp cấu hình của tool manager. Tên tệp và cú pháp phụ thuộc công cụ; ví dụ một số công cụ dùng tệp **.terraform-version**. Đây là quy ước của tool manager, không phải thuộc tính mà Terraform Core tự đọc như required_version.

Một quy trình cài đặt nên:

1. Đọc phiên bản hoặc dải yêu cầu trong repository.
2. Chọn phiên bản CLI đã được nhóm hỗ trợ.
3. Cài hoặc kích hoạt binary tương ứng.
4. Chạy terraform version để xác nhận.
5. Chạy init và validate trong root module.
6. Báo lỗi nếu phiên bản không khớp.

Không tự tải binary từ một nguồn không được tổ chức phê duyệt. Với môi trường doanh nghiệp, dùng mirror hoặc quy trình phân phối đã được kiểm soát.

### 7.3. Giữ cấu hình máy phát triển gần với CI

Máy phát triển và CI nên dùng cùng phiên bản CLI hoặc các phiên bản đã được xác định là tương thích. Nếu developer dùng 1.10.5 còn pipeline dùng 1.6.6, họ có thể không tái hiện được lỗi hoặc hành vi của pipeline.

Có thể ghi phiên bản toolchain trong tài liệu dự án, cấu hình dev container hoặc file của version manager. Cần cập nhật các thông tin này cùng lúc khi nâng cấp.

## 8. Khai báo phiên bản trong CI/CD

CI/CD là nơi quan trọng để thực thi chính sách phiên bản một cách nhất quán. Pipeline cần chọn phiên bản Terraform trước khi chạy init, validate, plan hoặc apply.

Một pipeline có thể thực hiện:

~~~bash
terraform version
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
~~~

Các bước trên giả định runner đã cài phiên bản Terraform được chọn và đang ở đúng root module. Trong pipeline thực tế, công cụ cài đặt có thể là action, container image, runner image hoặc script nội bộ.

### 8.1. Pin phiên bản trong runner

Nếu pipeline cần kết quả tái lập, hãy pin Terraform CLI version trong cấu hình runner hoặc container image. Khi đổi version, cập nhật cấu hình pipeline cùng với kiểm thử tương thích.

Không dựa vào một tag container thay đổi liên tục nếu tag đó không bảo đảm phiên bản cố định. Có thể dùng image tag theo version cụ thể hoặc digest theo chính sách của tổ chức.

### 8.2. Kiểm tra required_version trước plan

Pipeline nên dừng sớm nếu binary không đáp ứng constraint. Terraform cũng kiểm tra constraint khi xử lý cấu hình, nhưng bước kiểm tra version tường minh giúp log CI dễ hiểu và giảm thời gian điều tra.

Ví dụ log kỳ vọng:

~~~text
Terraform CLI: 1.10.5
Required constraint: >= 1.6.0, < 2.0.0
Version check: PASS
~~~

Đây là log minh họa. Không nhất thiết phải viết script riêng nếu pipeline hoặc công cụ hiện có đã thực hiện kiểm tra tương đương.

### 8.3. Tách toolchain theo repository hoặc root module

Một tổ chức có thể có nhiều repository Terraform dùng các dải CLI khác nhau. Không nên giả định một phiên bản cài toàn cục luôn phù hợp với mọi dự án.

Cần ghi rõ phiên bản hoặc dải phiên bản theo repository/root module. Pipeline của mỗi dự án nên đọc cấu hình tương ứng và cài đúng binary trước khi thực hiện thao tác.

## 9. Nâng cấp required_version có kiểm soát

Nâng cấp Terraform CLI là thay đổi toolchain có thể ảnh hưởng parser, provider interaction, plan và workflow. Không nên chỉ thay con số trong HCL rồi cho rằng mọi môi trường đã được nâng cấp.

Một quy trình có kiểm soát:

1. **Xác định mục tiêu:** chọn phiên bản mới và lý do nâng cấp.
2. **Đọc thông tin phát hành:** xem release notes và các thay đổi liên quan.
3. **Kiểm tra provider:** xác nhận provider hiện tại hỗ trợ phiên bản Terraform mới.
4. **Kiểm tra module:** rà soát required_version của root và child module.
5. **Cập nhật constraint:** điều chỉnh dải phiên bản trong HCL.
6. **Cập nhật toolchain:** thay phiên bản trong runner, container hoặc version manager.
7. **Kiểm tra cấu hình:** chạy fmt, init và validate.
8. **Tạo plan:** kiểm tra diff trên môi trường thử nghiệm.
9. **Review:** đánh giá replacement, destroy, thay đổi state và khác biệt ngoài dự kiến.
10. **Triển khai theo giai đoạn:** nâng cấp dev/staging trước production.
11. **Cập nhật tài liệu:** ghi phiên bản hỗ trợ, cách cài và kết quả kiểm thử.

### 9.1. Ví dụ thay đổi constraint

Trước khi nâng cấp:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Sau khi nhóm quyết định nâng mức tối thiểu lên 1.10.0:

~~~hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"
}
~~~

Thay đổi này khiến người dùng CLI 1.6.x không còn đáp ứng yêu cầu. Cần cập nhật môi trường phát triển, runner CI/CD và tài liệu hướng dẫn cùng lúc.

### 9.2. Không hạ mức tối thiểu chỉ để bỏ qua lỗi

Nếu CLI mới báo lỗi do provider hoặc module không tương thích, không tự động giảm required_version. Trước tiên cần xác định nguyên nhân là cú pháp Terraform, provider, module source, backend hay pipeline.

Chỉ hạ constraint khi đã xác minh cấu hình thật sự hỗ trợ phiên bản thấp hơn và kiểm thử trên phiên bản đó. Nếu module dùng tính năng mới, hạ constraint không làm tính năng đó biến mất và có thể khiến người dùng gặp lỗi khó hiểu.

## 10. Phối hợp required_version giữa các module

Một repository có nhiều module nên thống nhất chính sách phiên bản.

Ví dụ:

~~~text
root module:       >= 1.8.0, < 2.0.0
module.network:    >= 1.6.0, < 2.0.0
module.database:   >= 1.8.0, < 2.0.0
module.monitoring: >= 1.7.0, < 2.0.0
~~~

Phiên bản CLI tối thiểu thực tế phải đáp ứng mức cao nhất trong các module đã gọi. Trong ví dụ, phiên bản thấp nhất có thể dùng là 1.8.0.

Nếu module dùng chung được nhiều root module gọi, module owner cần thông báo khi tăng required_version để các nhóm tiêu thụ có thời gian cập nhật toolchain.

### 10.1. Tránh constraint mâu thuẫn

Ví dụ sau không có phiên bản giao nhau:

~~~text
root module:    >= 1.8.0, < 2.0.0
module.legacy:  >= 1.3.0, < 1.6.0
~~~

Root module cần ít nhất 1.8.0 nhưng module legacy chỉ cho phép thấp hơn 1.6.0. Terraform không thể tìm một CLI thỏa mãn cả hai.

Cách xử lý:

- Nâng cấp module legacy lên phiên bản tương thích.
- Dùng phiên bản module khác có dải required_version phù hợp.
- Nếu module legacy không còn cần thiết, loại bỏ nó theo quy trình refactor.
- Điều chỉnh constraint chỉ khi có bằng chứng tương thích.

Không sửa constraint của một module dùng chung mà chưa trao đổi với owner và các nhóm tiêu thụ.

### 10.2. Module con nên khai báo mức tối thiểu cần thiết

Module con nên đặt required_version theo tính năng mà chính module đó sử dụng. Nếu nó không cần tính năng mới, không nên nâng mức tối thiểu chỉ vì root module hiện tại dùng CLI mới hơn.

Ngược lại, nếu module dùng một tính năng mới, cần khai báo phiên bản tối thiểu rõ ràng. Điều này giúp người gọi phát hiện yêu cầu ngay khi kết hợp module.

## 11. Phân biệt required_version với các cơ chế version khác

Trong một dự án Terraform, có nhiều lớp phiên bản cùng tồn tại:

| Thành phần | Cách quản lý | Phạm vi |
|---|---|---|
| Terraform CLI | required_version và toolchain/version manager | Binary chạy Terraform |
| Provider | required_providers và .terraform.lock.hcl | Plugin giao tiếp với nền tảng |
| Module registry | source và version trong module block | Phiên bản module được tải |
| Git module | source với ref/tag/commit | Revision module trong repository |
| Container image | image tag/digest | Môi trường thực thi pipeline |
| Runner/OS | Image hoặc cấu hình runner | Hệ điều hành và công cụ phụ trợ |

Các cơ chế này bổ sung cho nhau. Ví dụ, một pipeline có thể pin container image chứa Terraform 1.10.5, root module khai báo >= 1.10.0 và < 2.0.0, provider được khóa trong .terraform.lock.hcl và module registry được pin version cụ thể.

Nếu chỉ khai báo required_version, bạn chưa khóa provider hoặc module. Nếu chỉ khóa provider, bạn chưa bảo đảm CLI đáp ứng yêu cầu.

## 12. Lỗi thường gặp khi dùng required_version

### Dùng phiên bản CLI thấp hơn mức tối thiểu

Terraform báo Unsupported Terraform Core version hoặc lỗi tương tự. Kiểm tra bằng terraform version và cài/kích hoạt phiên bản đáp ứng constraint.

### Chỉ đặt giới hạn dưới mà quên chính sách major

Constraint >= 1.6.0 có thể chấp nhận major version mới. Nếu tổ chức cần review major trước khi hỗ trợ, thêm giới hạn trên như < 2.0.0.

### Dùng ~> với phạm vi rộng hơn dự định

**~> 1.6** và **~> 1.6.0** có giới hạn trên khác nhau. Viết đủ số thành phần phiên bản và kiểm tra dải kết quả trước khi commit.

### Nhầm required_version với provider version

required_version kiểm soát Terraform CLI. Provider version được khai báo trong required_providers và lựa chọn cụ thể được ghi trong lock file.

### Cho rằng required_version tự cài Terraform

Terraform chỉ kiểm tra phiên bản đang chạy. Dùng tool manager, runner image hoặc cơ chế phân phối nội bộ để cài binary phù hợp.

### Root module và child module khai báo constraint không giao nhau

Khi các module yêu cầu dải khác nhau, không có CLI đáp ứng tất cả. Kiểm tra module source/version và điều chỉnh theo compatibility đã xác minh.

### Chỉ nâng constraint mà không nâng pipeline

Developer có thể cài CLI mới nhưng CI vẫn dùng bản cũ. Cập nhật toolchain trong repository và runner cùng lúc.

### Hạ constraint để né lỗi

Hạ mức tối thiểu không giải quyết việc cấu hình đang sử dụng tính năng mới. Xác định nguyên nhân và kiểm tra khả năng tương thích trước khi thay đổi.

### Pin chính xác nhưng không có lịch nâng cấp

Pin chính xác giúp môi trường nhất quán trong ngắn hạn, nhưng có thể giữ dự án ở bản cũ. Gắn pin với kế hoạch rà soát và cập nhật định kỳ.

## 13. Checklist review required_version

Trước khi merge thay đổi liên quan phiên bản Terraform CLI, kiểm tra:

- [ ] required_version nằm trực tiếp trong block terraform.
- [ ] Phiên bản tối thiểu phản ánh các tính năng cấu hình thực sự sử dụng.
- [ ] Giới hạn trên phù hợp với chính sách major version.
- [ ] Dải constraint có thể đọc và giải thích được.
- [ ] required_version của các child module có giao nhau.
- [ ] Phiên bản Terraform trong máy phát triển đã được cập nhật.
- [ ] CI/CD runner hoặc container image dùng phiên bản phù hợp.
- [ ] Provider và module source đã được kiểm tra tương thích.
- [ ] Lock file provider được giữ và review đúng quy trình.
- [ ] Plan trên môi trường thử nghiệm không có thay đổi ngoài dự kiến.
- [ ] README/runbook hướng dẫn cài hoặc kích hoạt đúng phiên bản.
- [ ] Có owner và lịch rà soát cho lần nâng cấp tiếp theo.

## 14. Quy trình chuẩn để bắt đầu một root module

Một quy trình ngắn có thể giúp xác nhận CLI và cấu hình trước khi plan:

~~~bash
terraform version
terraform init -lockfile=readonly
terraform validate
terraform plan
~~~

Trước khi chạy:

1. Xác nhận thư mục hiện tại là root module cần triển khai.
2. Kiểm tra phiên bản Terraform CLI đáp ứng required_version.
3. Xác nhận backend, workspace, account và region.
4. Dùng lock file provider đã được review.
5. Đọc kết quả validate và plan trước khi quyết định apply.

Trong CI/CD, cần lưu lại phiên bản CLI và commit SHA cùng kết quả plan để có thể truy vết. Không đưa credential hoặc state nhạy cảm vào log.

## 15. Ghi nhớ

**required_version** là ràng buộc phiên bản Terraform CLI trong block terraform. Có thể dùng **>=**, **<**, **=**, **!=** và **~>** để mô tả dải phiên bản. Các điều kiện cách nhau bằng dấu phẩy phải được thỏa mãn đồng thời.

Chọn mức tối thiểu theo tính năng cấu hình sử dụng, giới hạn trên theo chính sách hỗ trợ và pin chính xác khi có nhu cầu kiểm soát toolchain chặt. Các required_version trong root module và child module phải có dải giao nhau; phiên bản CLI đang chạy phải đáp ứng tất cả yêu cầu.

required_version không cài hoặc khóa binary, không thay thế required_providers và .terraform.lock.hcl. Hãy kết hợp ràng buộc HCL với version manager hoặc runner image, kiểm thử nâng cấp trên môi trường thấp hơn trước production và cập nhật hướng dẫn cho cả developer lẫn CI/CD.
