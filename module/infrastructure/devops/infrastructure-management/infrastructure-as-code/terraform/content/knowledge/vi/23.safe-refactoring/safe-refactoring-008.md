# Xử lý thay đổi địa chỉ provider và lệnh state replace-provider

Provider source address xác định nguồn cung cấp plugin mà Terraform sử dụng để quản lý resource. Trong vòng đời dự án, nhóm có thể cần chuyển từ provider chính thức sang fork nội bộ, đổi namespace, chuyển registry hoặc thay đổi nhà phân phối plugin. Khi đó, cấu hình HCL và state phải cùng tham chiếu tới provider mới. Nếu chỉ sửa source address trong cấu hình mà không xử lý state, Terraform có thể báo không tìm thấy provider cũ hoặc không thể đọc resource đã được quản lý.

Lệnh **terraform state replace-provider** hỗ trợ thay provider source address được ghi trong state. Đây là thao tác migration metadata của state, không phải thao tác thay thế resource trên cloud. Lệnh không tự sửa HCL, không cài provider mới, không đổi tên resource type và không chứng minh provider mới tương thích với state cũ.

Bài học này giải thích cấu trúc provider address, phạm vi của lệnh replace-provider, cách chuẩn bị cấu hình và lock file, quy trình migration theo từng state, cách xác minh kết quả và các trường hợp cần phương án chuyển đổi khác.

## 1. Provider source address là gì?

Terraform dùng provider plugin để giao tiếp với nền tảng hoặc dịch vụ bên ngoài. Mỗi provider được xác định bằng source address, thường có dạng:

~~~text
[hostname/]namespace/type
~~~

Trong đó:

- **hostname** là registry cung cấp provider.
- **namespace** là tổ chức hoặc publisher sở hữu provider.
- **type** là tên provider.

Ví dụ:

~~~text
registry.terraform.io/hashicorp/aws
registry.terraform.io/hashicorp/random
registry.terraform.io/acme/aws
registry.example.com/platform/aws
~~~

Nếu không ghi hostname, Terraform thường hiểu provider source thuộc registry mặc định là registry.terraform.io. Trong state, provider source address thường được biểu diễn đầy đủ với hostname.

### 1.1. Phân biệt local name và source address

Trong cấu hình Terraform, tên đứng trước dấu bằng trong required_providers là **local name**. Nó là tên mà module dùng để tham chiếu provider. Giá trị source mới là provider source address.

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Trong ví dụ:

- **aws** là local name trong module.
- **hashicorp/aws** là source address được khai báo.
- **>= 5.0, < 6.0** là constraint phiên bản provider.

Local name không phải namespace của registry. Nhiều provider có thể có local name khác nhau trong các module, nhưng mỗi module phải khai báo source address để Terraform biết plugin cần tải.

### 1.2. Vì sao đổi namespace không nhất thiết phải đổi local name?

Giả sử tổ chức chuyển từ provider chính thức sang fork nội bộ có cùng resource types và schema tương thích. Có thể giữ local name **aws** và chỉ đổi source:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Các resource block vẫn có thể giữ nguyên:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.90.0.0/16"
}
~~~

Cách này giữ ổn định local name và resource type prefix. Nó giúp giảm phạm vi thay đổi trong HCL khi mục tiêu chỉ là chuyển nguồn provider.

Điều này chỉ phù hợp nếu provider mới thực sự cung cấp resource types, data sources và schema tương thích. Việc hai provider cùng có tên type là aws không tự chứng minh chúng có thể dùng chung state.

### 1.3. Provider address và provider configuration address

Một module có thể khai báo nhiều provider configuration bằng alias:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
~~~

Resource có thể sử dụng provider mặc định hoặc alias thông qua cấu hình module. Provider source address xác định plugin; provider configuration và alias xác định cấu hình cụ thể được sử dụng, chẳng hạn region hoặc account.

Lệnh replace-provider thay source address gắn với provider trong state. Nó không phải lệnh đổi tên alias, đổi region, đổi account hoặc thay mapping trong block providers của module.

## 2. Những tình huống cần thay provider source address

Một số tình huống phổ biến:

- Chuyển từ provider trên public registry sang fork do tổ chức duy trì.
- Đổi namespace sau khi provider được chuyển giao cho publisher khác.
- Chuyển provider sang private registry.
- Thay source address theo chính sách quản trị plugin.
- Hợp nhất các repository provider sau một đợt tái cấu trúc.
- Chuyển sang provider được tổ chức build, ký và phân phối nội bộ.

Không nên dùng replace-provider chỉ vì muốn đổi tên một resource hoặc đổi alias provider. Trước tiên xác định chính xác thành phần nào thay đổi: source address, local name, alias, resource type hay schema.

### 2.1. Ví dụ chuyển sang provider fork

Trước migration, root module dùng:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Sau migration, root module chuyển sang:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

State cũ vẫn có thể ghi nhận provider source address là:

~~~text
registry.terraform.io/hashicorp/aws
~~~

State cần được cập nhật sang:

~~~text
registry.terraform.io/acme/aws
~~~

Lệnh replace-provider thực hiện việc thay source address trong state. Nó không tự kiểm tra toàn bộ hành vi của fork và không tự sửa các module đang khai báo source cũ.

### 2.2. Đổi provider source không đồng nghĩa thay resource

Nếu provider mới tương thích với state cũ, resource hiện có vẫn là cùng các đối tượng trên nền tảng. Mục tiêu là để Terraform tiếp tục quản lý chúng bằng provider source mới.

Nếu provider mới thay đổi resource type, schema hoặc cách diễn giải state, có thể cần quy trình migration phức tạp hơn. Không xem replace-provider là công cụ chuyển đổi schema tổng quát.

## 3. Phạm vi và tác động của terraform state replace-provider

Cú pháp tổng quát:

~~~bash
terraform state replace-provider FROM_PROVIDER_FQN TO_PROVIDER_FQN
~~~

Trong đó:

- **FROM_PROVIDER_FQN** là provider source address hiện được ghi trong state.
- **TO_PROVIDER_FQN** là provider source address mới.

Ví dụ:

~~~bash
terraform state replace-provider registry.terraform.io/hashicorp/aws registry.terraform.io/acme/aws
~~~

Terraform yêu cầu xác nhận trước khi ghi state. Sau khi xác nhận, lệnh thay provider source address cho các resource trong state đang tham chiếu source cũ.

### 3.1. Lệnh tác động tới toàn bộ state hiện tại

Lệnh không nhận địa chỉ resource để chỉ thay một resource đơn lẻ. Nó thay provider source address trong phạm vi state đang được chọn, áp dụng cho các resource có liên kết với provider nguồn.

Vì vậy, trước khi chạy phải xác định:

- Root module hiện tại.
- Backend và workspace đang chọn.
- State location thực tế.
- Provider source cũ và mới.
- Những resource trong state đang dùng provider cũ.
- Có resource nào cần tiếp tục dùng provider khác hay không.

Nếu một state chứa resource thuộc nhiều module nhưng cùng dùng provider source cũ, lệnh có thể cập nhật các tham chiếu đó trong cùng state. Nếu cần tách phạm vi theo state, phải chạy migration trong từng root module/state phù hợp.

### 3.2. Lệnh thay đổi gì?

Lệnh cập nhật provider source address được ghi trong state để Terraform liên kết resource với provider source mới.

Nó không tự:

- Sửa block required_providers trong HCL.
- Sửa provider source trong child module.
- Cài hoặc tải provider mới.
- Cập nhật constraint phiên bản.
- Cập nhật provider configuration, alias, region hoặc credential.
- Đổi tên resource type hoặc resource address.
- Chuyển resource sang state khác.
- Thay đổi resource thực tế trên cloud.
- Bảo đảm schema hoặc dữ liệu state tương thích.

Đây là lý do migration phải có cả thay đổi cấu hình, cài provider, cập nhật state và review plan.

### 3.3. Phân biệt với các lệnh state khác

| Lệnh | Mục đích |
|---|---|
| **terraform state replace-provider** | Thay provider source address được tham chiếu trong state |
| **terraform state mv** | Di chuyển địa chỉ resource/module trong state |
| **terraform state rm** | Xóa liên kết resource khỏi state, không tự xóa đối tượng thực tế |
| **terraform import** | Ghi nhận một đối tượng hiện có vào địa chỉ resource trong state |
| **terraform state list** | Liệt kê địa chỉ resource trong state |
| **terraform state show** | Hiển thị thông tin một resource trong state |

Không dùng state mv để đổi provider source address. Không dùng state rm rồi import lại chỉ vì đổi namespace provider nếu replace-provider và provider mới tương thích đáp ứng được yêu cầu.

## 4. Điều kiện trước khi migration

Thay đổi provider source có thể ảnh hưởng mọi resource trong state. Cần chuẩn bị trước để tránh làm gián đoạn quy trình quản lý hạ tầng.

### 4.1. Xác nhận provider đích

Trước tiên cần biết provider mới là gì và được phân phối từ đâu:

- Source address đầy đủ.
- Publisher/namespace sở hữu.
- Registry hoặc mirror được sử dụng.
- Phiên bản provider được hỗ trợ.
- Nguồn phát hành và quy trình xác minh checksum/signature theo chính sách.
- Resource types và data sources tương thích.
- Tài liệu migration hoặc breaking changes.

Nếu provider đích nằm trong private registry, xác nhận runner và máy phát triển có thể xác thực và tải đúng binary.

### 4.2. Xác nhận khả năng tương thích state

Đối chiếu provider cũ và mới:

- Resource type có cùng tên và ý nghĩa không?
- Attribute schema có tương thích không?
- Provider mới có đọc được state do provider cũ ghi không?
- Có yêu cầu state migration hoặc phiên bản trung gian không?
- Data source có thay đổi hành vi hoặc kiểu dữ liệu không?
- Có breaking change trong phiên bản provider đích không?
- Các resource quan trọng có cần xử lý riêng không?

Một fork được tạo từ provider cũ có thể tương thích, nhưng vẫn phải kiểm tra phiên bản và thay đổi cụ thể. Provider mới có cùng tên resource không có nghĩa mọi trường trong state đều có thể được diễn giải giống nhau.

### 4.3. Xác nhận ownership và quyền

Xác định ai chịu trách nhiệm cho:

- Root module và state.
- Provider source mới.
- Credential/role dùng để truy cập cloud.
- Private registry hoặc mirror.
- Review và approval migration.
- Khôi phục state nếu có vấn đề.

Không để một người tự đổi provider source và state của production nếu quy trình yêu cầu review độc lập.

### 4.4. Xác định tất cả root module liên quan

Một tổ chức có thể có nhiều root module sử dụng cùng provider source. Mỗi root module có thể có state riêng.

Lập danh sách các root module phải migration. Không giả định chạy replace-provider trong một thư mục sẽ cập nhật tất cả state của repository hoặc toàn tổ chức.

Ví dụ:

| Root module | State | Provider source hiện tại | Migration |
|---|---|---|---|
| network-prod | network production state | hashicorp/aws | Có |
| app-prod | application production state | hashicorp/aws | Có |
| audit-tools | audit state | hashicorp/aws | Có |
| legacy-test | test state | hashicorp/aws | Xem xét riêng |

Danh sách này là kế hoạch điều phối; mỗi state cần được xác minh đúng backend/workspace trước khi thao tác.

## 5. Sao lưu và khóa state trước khi thay đổi

State là dữ liệu quan trọng và có thể chứa thông tin nhạy cảm. Trước migration, cần xác nhận có thể khôi phục state về trạng thái trước thao tác.

### 5.1. Sao lưu state

Với remote backend, ưu tiên dùng versioning/snapshot hoặc cơ chế backup của dịch vụ. Có thể lấy bản state hiện tại bằng:

~~~bash
terraform state pull
~~~

Lệnh xuất nội dung state ra đầu ra chuẩn. Nếu lưu thành file, phải đặt file trong kho được bảo vệ, giới hạn quyền đọc và không đưa vào Git hoặc log CI công khai.

State backup cần gắn với:

- Root module.
- Backend và workspace.
- Thời điểm sao lưu.
- Provider source cũ.
- Người thực hiện.
- Change request hoặc migration ID.

Không chia sẻ state dump trong ticket hoặc chat thông thường.

### 5.2. Ngăn thao tác cạnh tranh

Trong cửa sổ migration:

- Thông báo cho các nhóm sử dụng state.
- Tạm dừng pipeline plan/apply có thể ghi state theo quy trình.
- Xác nhận không có apply hoặc state operation đang chạy.
- Dùng backend locking bình thường.
- Chọn thời gian migration phù hợp với môi trường.
- Chỉ định một người điều phối thao tác.

State locking bảo vệ thao tác trong thời gian Terraform giữ lock. Nó không thay thế việc điều phối pipeline và con người trong toàn bộ khoảng thời gian migration.

### 5.3. Xác nhận backend và workspace

Trước khi chạy lệnh:

~~~bash
terraform workspace show
terraform state list
terraform providers
~~~

Các lệnh giúp xác nhận workspace, resource hiện có và provider requirements được suy ra từ cấu hình. Đối chiếu với change request và state inventory.

Nếu backend, workspace hoặc account không đúng, dừng trước khi chạy replace-provider. Không dựa vào tên thư mục để đoán state đang được chọn.

## 6. Cập nhật provider source trong cấu hình

Trước khi thay provider reference trong state, cần xác định mọi nơi khai báo provider source cũ.

### 6.1. Cập nhật root module

Ví dụ trước:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Ví dụ sau:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Local name **aws** được giữ nguyên. Provider configuration vẫn có thể dùng block provider aws và resource type vẫn có prefix aws_ nếu provider mới cung cấp các type tương ứng.

### 6.2. Cập nhật child module

Mỗi module có required_providers riêng. Nếu module con khai báo source cũ, cần cập nhật module đó hoặc nâng cấp sang phiên bản module đã hỗ trợ provider source mới.

Ví dụ trong child module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Nếu module đến từ registry bên ngoài và không thể chỉnh trực tiếp, lựa chọn thường là:

- Nâng cấp lên module version đã hỗ trợ provider mới.
- Dùng fork module có thay đổi source address đã review.
- Chuyển source sang repository nội bộ.
- Hoãn migration nếu module chưa tương thích.

Không sửa file đã tải trong thư mục .terraform để thay đổi source. Đó là dữ liệu làm việc được Terraform tạo ra; thay đổi cần nằm trong nguồn module được quản lý.

### 6.3. Giữ local name ổn định khi chỉ đổi source

Nếu mục tiêu chỉ là đổi namespace/source, giữ local name thường giảm phạm vi migration:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "acme/aws"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

Nếu đổi cả local name, chẳng hạn từ aws sang cloud, đó là một thay đổi riêng liên quan tới tên tham chiếu trong HCL, provider mapping và resource type naming. Lệnh replace-provider không tự thực hiện việc đổi local name. Không gộp hai loại refactor nếu chưa có kế hoạch và kiểm thử riêng.

### 6.4. Kiểm tra provider mapping và alias

Nếu root module có nhiều provider configuration:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}

module "replica" {
  source = "./modules/replica"

  providers = {
    aws = aws.dr
  }
}
~~~

Sau khi đổi source, kiểm tra provider requirements và mapping vẫn hợp lệ. Alias **dr** vẫn là tên cấu hình cục bộ; replace-provider không đổi alias hoặc region.

## 7. Khởi tạo provider mới và lock file

Sau khi cập nhật source address trong cấu hình, chạy init để Terraform tải provider theo source mới và xử lý dependency lock file.

~~~bash
terraform init
~~~

Nếu dự án dùng private registry, cần xác nhận authentication, hostname, credentials và provider installation mirror được cấu hình đúng.

### 7.1. Vai trò của .terraform.lock.hcl

Lock file ghi nhận lựa chọn provider version và checksum cho provider source address. Khi source address đổi, lock file cần phản ánh provider mới.

Không sửa lock file bằng tay để đổi namespace. Dùng terraform init để Terraform cập nhật theo cấu hình, sau đó review diff của lock file.

Ví dụ một thay đổi có thể bao gồm:

- Bỏ entry provider source cũ nếu không còn được yêu cầu.
- Thêm entry cho provider source mới.
- Ghi version được chọn.
- Ghi checksum tương ứng với các package provider.

Chi tiết thay đổi phụ thuộc cấu hình và trạng thái lock file hiện tại.

### 7.2. Khi nào dùng -upgrade?

**terraform init -upgrade** cho phép Terraform nâng cấp các provider và module trong phạm vi constraint. Nếu mục tiêu chỉ là đổi source address, không nên thêm -upgrade một cách tùy tiện vì nó có thể cập nhật thêm dependency ngoài phạm vi migration.

Dùng init thông thường trước. Chỉ dùng -upgrade khi có chủ đích nâng version và đã review phạm vi tác động.

### 7.3. Kiểm tra source và version được chọn

Sau init, có thể kiểm tra:

~~~bash
terraform providers
terraform version
~~~

Đối chiếu source address trong kết quả với provider đích. Kiểm tra lock file trong pull request và xác nhận phiên bản được chọn đúng chính sách.

Không dùng **-lockfile=readonly** trong bước cần cập nhật lock file. Tùy chọn đó yêu cầu lock file không bị thay đổi và có thể làm init thất bại nếu source mới chưa được ghi nhận.

## 8. Thực hiện terraform state replace-provider

Khi cấu hình đã trỏ tới provider mới và provider đã được cài, có thể cập nhật provider reference trong state.

Ví dụ chuyển từ HashiCorp AWS provider sang fork nội bộ:

~~~bash
terraform state replace-provider registry.terraform.io/hashicorp/aws registry.terraform.io/acme/aws
~~~

Terraform hiển thị xác nhận về việc thay đổi provider source trong state. Đọc kỹ thông tin, kiểm tra đúng FROM và TO address, sau đó xác nhận theo quy trình change đã được duyệt.

### 8.1. Thực hiện trong đúng root module

Lệnh sử dụng backend/state context của root module hiện tại. Vì vậy:

1. Chuyển vào đúng thư mục root module.
2. Khởi tạo đúng backend configuration.
3. Chọn đúng workspace.
4. Xác minh state list và provider requirements.
5. Chạy replace-provider với source cũ và mới đã xác minh.
6. Ghi lại kết quả và thời điểm thao tác.

Nếu root module dùng remote backend, Terraform sẽ thao tác trên state ở backend đó theo cấu hình hiện tại. Không chạy lệnh từ một root module khác chỉ vì chúng nằm trong cùng repository.

### 8.2. Chạy riêng cho từng state

Nếu có ba root module với ba state riêng, cần thực hiện migration cho từng state theo kế hoạch:

~~~text
network-prod state:
  hashicorp/aws -> acme/aws

application-prod state:
  hashicorp/aws -> acme/aws

audit state:
  hashicorp/aws -> acme/aws
~~~

Mỗi lần cần xác minh lại backend, workspace, source cũ và state backup. Không giả định một lệnh cập nhật tất cả state trong repository.

### 8.3. Xác nhận trước khi chấp nhận

Trước khi xác nhận lệnh, kiểm tra:

- Source cũ có đúng là source trong state không?
- Source mới có đúng hostname, namespace và type không?
- State hiện tại có đúng môi trường không?
- Có resource nào trong state cần giữ provider cũ không?
- Provider mới đã được cài và kiểm tra không?
- Có backup state có thể khôi phục không?
- Người review đã chấp thuận toàn bộ phạm vi thay đổi chưa?

Nếu có điểm nào chưa rõ, dừng và xác minh thay vì xác nhận lệnh.

## 9. Xác minh sau replace-provider

Sau khi lệnh hoàn tất, kiểm tra state và plan. Không coi thông báo thành công của lệnh là kết thúc migration.

### 9.1. Kiểm tra provider requirements

~~~bash
terraform providers
~~~

Kết quả cần phản ánh source address mới trong các module liên quan. Nếu còn source cũ, tìm module nào chưa cập nhật required_providers hoặc module source đang được tải.

### 9.2. Kiểm tra state

~~~bash
terraform state list
terraform state show aws_vpc.main
~~~

Địa chỉ resource vẫn nên giữ nguyên nếu migration chỉ đổi provider source. Kiểm tra resource quan trọng có còn trong state và thuộc tính thiết yếu có thể đọc được.

Lệnh state show chỉ hiển thị thông tin state; không chứng minh toàn bộ schema hoặc hành vi provider mới đều tương thích. Cần tiếp tục plan.

### 9.3. Tạo plan mới

~~~bash
terraform plan
~~~

Đọc plan để xác nhận:

- Terraform không đề xuất tạo lại toàn bộ resource.
- Không có destroy hoặc replacement ngoài dự kiến.
- Thuộc tính không thay đổi ngoài mục tiêu migration.
- Data source vẫn đọc được.
- Provider mới có thể refresh resource.
- Không có lỗi schema hoặc lỗi đọc state.
- Mọi diff đều được giải thích và review.

Nếu provider mới có default hoặc normalization khác, plan có thể hiển thị update. Không apply chỉ để làm plan sạch; cần hiểu nguyên nhân và đánh giá tác động.

### 9.4. No changes không thay thế kiểm thử

Plan báo No changes là tín hiệu tốt cho thấy cấu hình và trạng thái quan sát được đang khớp. Tuy nhiên, vẫn cần kiểm tra resource quan trọng, data source, pipeline và quy trình vận hành trong môi trường phù hợp.

Với provider fork hoặc private provider, nên kiểm thử các thao tác đọc, plan và các test phù hợp trên môi trường không quan trọng trước khi chuyển production.

## 10. Provider schema và tương thích state

State chứa dữ liệu mà provider đã ghi khi quản lý resource. Provider mới cần hiểu dữ liệu đó hoặc có cơ chế nâng cấp state phù hợp.

### 10.1. Giữ nguyên resource type chưa đủ

Hai provider có thể cùng cung cấp resource type **aws_instance**, nhưng schema và cách diễn giải thuộc tính có thể khác nhau.

Cần kiểm tra:

- Kiểu dữ liệu của attribute.
- Required/optional/computed flags.
- Default và normalization.
- Sensitive attributes.
- Nested block và collection semantics.
- State upgrader hoặc migration logic.
- Các thay đổi có thể buộc replacement.

Nếu provider mới không đọc được state cũ, replace-provider chỉ đổi địa chỉ source và có thể khiến refresh/plan thất bại. Khi đó cần phương án migration riêng từ provider owner.

### 10.2. Kiểm tra tài liệu và release notes

Đọc release notes của provider mới, đặc biệt:

- Breaking changes.
- Resource type bị đổi tên hoặc xóa.
- Attribute thay đổi kiểu.
- State migration requirement.
- Thay đổi import identity.
- Thay đổi default hoặc API behavior.
- Yêu cầu Terraform CLI tối thiểu.

Không dựa vào việc provider mới được fork từ provider cũ để mặc định mọi phiên bản tương thích.

### 10.3. Khi resource type khác nhau

Nếu provider mới sử dụng resource type khác, replace-provider không đổi tên resource type trong HCL hoặc state. Cần xác định phương án riêng, có thể gồm moved block, state mv, import vào địa chỉ mới hoặc quy trình chuyển đổi do provider cung cấp.

Mỗi phương án có tác động khác nhau. Không kết hợp đổi provider source và đổi resource address trong cùng một bước nếu chưa có kế hoạch kiểm thử rõ.

## 11. Thay đổi provider source trong module dùng chung

Một provider source có thể được khai báo ở nhiều module. Nếu chỉ root module đổi source mà child module vẫn yêu cầu source cũ, Terraform có thể tải cả hai provider source trong cùng cấu hình.

### 11.1. Rà soát tất cả module

Kiểm tra từng module được gọi:

- Root module.
- Child module cục bộ.
- Module từ registry.
- Module từ Git.
- Module nội bộ được dùng chung giữa repository.

Mỗi module khai báo required_providers cần được đánh giá. Provider local name có thể giống nhau nhưng source address khác nhau.

### 11.2. Cập nhật module registry hoặc Git source

Nếu module bên ngoài chưa hỗ trợ provider mới, cần nâng cấp hoặc chuyển sang module version/fork đã được kiểm tra. Không sửa trực tiếp module cache trong .terraform.

Ghi rõ module source/version được chọn và review thay đổi tương thích trước khi chạy init.

### 11.3. Kiểm tra provider requirements sau khi tải module

Sau init, dùng:

~~~bash
terraform providers
~~~

Kết quả giúp nhận diện module nào yêu cầu provider source nào. Nếu vẫn thấy source cũ, chưa hoàn tất migration cấu hình. Không chạy replace-provider rồi cho rằng cấu hình đã được cập nhật tự động.

## 12. Xử lý khi migration thất bại

Nếu lệnh hoặc bước xác minh thất bại, dừng apply và bảo toàn state để điều tra.

### 12.1. Không tìm thấy provider source mới

Nguyên nhân có thể là:

- Source address sai.
- Private registry chưa xác thực.
- Provider chưa được publish.
- Runner không truy cập registry/mirror.
- Version constraint không có phiên bản thỏa mãn.
- Provider installation configuration chặn nguồn mới.

Kiểm tra hostname, namespace, type, credentials và registry/mirror. Không đổi state sang một source address chưa thể cài.

### 12.2. State vẫn tham chiếu provider cũ

Có thể lệnh chưa chạy trên đúng backend/workspace hoặc migration chưa hoàn tất. Xác minh state context và chạy lại quy trình sau khi hiểu trạng thái hiện tại.

Không chạy lặp lại một cách mù quáng. Ghi nhận source address hiện tại trong state và xác nhận thao tác trước đã hoàn tất hay chưa.

### 12.3. Provider mới không đọc được state

Nếu refresh hoặc plan báo lỗi schema/state:

1. Dừng apply.
2. Giữ log lỗi đã loại bỏ secret.
3. Xác định resource type và provider version gây lỗi.
4. Đối chiếu tài liệu migration của provider mới.
5. Trao đổi với owner provider.
6. Chọn phiên bản tương thích hoặc quy trình chuyển state được hỗ trợ.
7. Chỉ khôi phục backup theo kế hoạch đã được review.

Không chỉnh sửa JSON state bằng tay để thay schema hoặc xóa thuộc tính lỗi nếu không có quy trình được hỗ trợ.

### 12.4. Plan có replacement hoặc destroy

Dừng trước apply. Kiểm tra provider schema, default, state migration, resource identity và cấu hình HCL. Nếu diff là do provider mới thay đổi hành vi, cần đánh giá độc lập trước khi quyết định chấp nhận.

### 12.5. Khôi phục state

Nếu cần quay lại source cũ, có thể phải khôi phục state backup hoặc dùng replace-provider theo chiều ngược lại, tùy tình trạng state và provider. Chỉ thực hiện khi đã xác nhận provider cũ vẫn khả dụng và state hiện tại tương thích.

Khôi phục state cũ có thể làm mất các cập nhật state xảy ra sau backup. Trước khi restore, đối chiếu lịch sử thao tác và trạng thái hạ tầng thực tế. Không dùng restore như một thao tác undo đơn giản.

## 13. Kế hoạch migration theo từng giai đoạn

Một quy trình migration có kiểm soát có thể chia thành các giai đoạn:

### Giai đoạn 1 — Discovery

- Liệt kê root module và state sử dụng provider cũ.
- Xác định module source và version.
- Ghi lại provider source hiện tại.
- Xác định provider đích và compatibility.
- Chỉ định owner và reviewer.

### Giai đoạn 2 — Prepare

- Chuẩn bị registry/mirror và quyền truy cập.
- Sao lưu state.
- Chốt cửa sổ thay đổi.
- Cập nhật required_providers trong các module.
- Cập nhật provider module version nếu cần.
- Chạy init và review lock file.

### Giai đoạn 3 — State migration

- Xác nhận đúng backend/workspace.
- Chạy state replace-provider cho từng state.
- Xác nhận kết quả và lưu audit record.
- Không chạy apply nếu plan chưa được review.

### Giai đoạn 4 — Validation

- Kiểm tra terraform providers.
- Kiểm tra state list và resource quan trọng.
- Chạy plan.
- Đánh giá diff, refresh và data source.
- Kiểm thử trên môi trường thấp hơn.

### Giai đoạn 5 — Rollout

- Migration staging trước production.
- Theo dõi lỗi provider và pipeline.
- Xác nhận owner nhận trách nhiệm provider mới.
- Cập nhật README, runbook và incident guide.
- Đóng change request sau khi hoàn tất xác minh.

~~~mermaid
flowchart TD
    A["Discovery: module, state, owner"] --> B["Prepare: provider đích, backup, HCL"]
    B --> C["terraform init và review lock file"]
    C --> D["state replace-provider từng state"]
    D --> E["Kiểm tra state và terraform providers"]
    E --> F["Plan và review diff"]
    F --> G{"Tương thích và plan an toàn?"}
    G -->|"Không"| H["Dừng, điều tra hoặc phục hồi"]
    G -->|"Có"| I["Rollout staging rồi production"]
    I --> J["Cập nhật runbook và audit"]
~~~

## 14. Các ví dụ thực tế

### Tình huống 1: Chuyển từ public provider sang fork nội bộ

Tổ chức duy trì fork provider AWS vì cần bản vá riêng. Fork giữ local name aws, resource types và state schema tương thích với phiên bản đang dùng.

Quy trình:

1. Xác nhận source address và version fork.
2. Cập nhật required_providers trong root và child modules.
3. Chạy init để tải fork và cập nhật lock file.
4. Backup state.
5. Chạy replace-provider cho từng state.
6. Chạy providers, state list và plan.
7. Kiểm thử staging rồi mới chuyển production.

### Tình huống 2: Đổi hostname registry

Provider được chuyển từ registry mặc định sang private registry. Resource type và schema giữ tương thích, nhưng source address thay đổi hostname.

Cần cập nhật source trong tất cả module và bảo đảm runner có quyền truy cập private registry. Sau đó thực hiện replace-provider từ FQN cũ sang FQN mới trong từng state.

### Tình huống 3: Chỉ một module vẫn yêu cầu source cũ

Root module đã đổi sang provider mới, nhưng một child module từ registry vẫn khai báo source cũ. Terraform có thể xem đây là hai provider source riêng.

Cách xử lý là nâng cấp child module hoặc dùng phiên bản đã được cập nhật. Sau đó chạy init và kiểm tra terraform providers để bảo đảm toàn bộ cấu hình sử dụng source mong muốn.

### Tình huống 4: Provider mới thay đổi resource schema

Sau migration, plan báo nhiều thuộc tính thay đổi hoặc yêu cầu replacement. Không apply ngay. Kiểm tra release notes, schema và state upgrader. Nếu provider mới không tương thích, quay lại phiên bản được hỗ trợ hoặc thực hiện migration riêng có hướng dẫn.

### Tình huống 5: Repository có nhiều state

Một repository có network, application và observability root module, mỗi module dùng backend riêng. Lệnh replace-provider chạy ở network root chỉ cập nhật network state. Cần lặp quy trình đã review cho từng state còn lại.

## 15. Những cách xử lý sai cần tránh

### Chỉ sửa required_providers rồi apply

State vẫn có thể tham chiếu provider source cũ. Cần hoàn tất migration state và xác minh trước khi apply.

### Chỉ chạy replace-provider mà không sửa HCL

Cấu hình vẫn yêu cầu provider cũ; Terraform có thể tải lại source cũ hoặc báo provider requirement không khớp. Cập nhật tất cả module trước khi kết thúc migration.

### Nghĩ lệnh sẽ cập nhật mọi state trong repository

Lệnh chỉ thao tác state được chọn bởi root module/backend/workspace hiện tại. Lập danh sách và xử lý từng state.

### Nhầm source address với local name

Đổi namespace/source không bắt buộc đổi local name. Giữ local name ổn định khi chỉ chuyển provider source để giảm phạm vi thay đổi.

### Bỏ qua lock file

Lock file cần phản ánh provider source và version được chọn. Chạy init, review diff và commit lock file theo chính sách.

### Dùng init -upgrade không cần thiết

Upgrade có thể chọn phiên bản mới cho nhiều dependency. Nếu chỉ đổi source, dùng init thông thường trước và review riêng mọi nâng cấp.

### Chạy trên production mà không có backup

Thao tác state có thể ảnh hưởng toàn bộ resource dùng provider cũ trong state. Xác nhận backup, locking, approval và kế hoạch phục hồi.

### Cho rằng No changes chứng minh provider mới hoàn toàn an toàn

Plan không có diff là tín hiệu tích cực nhưng không thay thế kiểm thử resource quan trọng, data source, pipeline và hành vi vận hành.

### Chỉnh sửa state JSON trực tiếp

Không chỉnh state thủ công để đổi source address. Dùng lệnh Terraform hỗ trợ và giữ backup có thể khôi phục.

## 16. Checklist trước và sau migration

### Trước migration

- [ ] Xác định đầy đủ provider source cũ và mới.
- [ ] Giữ nguyên local name nếu mục tiêu chỉ đổi source.
- [ ] Kiểm tra provider đích và phiên bản tương thích.
- [ ] Kiểm tra resource types, schema và state migration.
- [ ] Rà soát required_providers trong root và child modules.
- [ ] Xác định module registry/Git cần nâng cấp.
- [ ] Xác nhận private registry hoặc mirror truy cập được.
- [ ] Xác nhận đúng root module, backend và workspace.
- [ ] Backup state và biết quy trình phục hồi.
- [ ] Tạm dừng thao tác cạnh tranh và có approval.

### Sau migration

- [ ] terraform state replace-provider hoàn tất trong đúng state.
- [ ] terraform providers hiển thị source mong muốn.
- [ ] State list vẫn có các resource dự kiến.
- [ ] Resource quan trọng đọc được bằng provider mới.
- [ ] Plan không có create/destroy/replacement ngoài dự kiến.
- [ ] Lock file phản ánh provider source/version mới.
- [ ] Các module con không còn source cũ ngoài chủ đích.
- [ ] Pipeline CI/CD chạy bằng đúng provider và credential.
- [ ] Staging được xác minh trước production.
- [ ] Runbook, ownership và audit record được cập nhật.

## 17. Ghi nhớ

Provider source address xác định plugin theo hostname, namespace và type. Local name trong required_providers là tên module dùng để tham chiếu provider. Khi chỉ đổi source, thường nên giữ local name và resource addresses ổn định.

**terraform state replace-provider FROM_PROVIDER_FQN TO_PROVIDER_FQN** thay provider source address trong state đang được chọn. Lệnh không sửa HCL, không cài provider, không cập nhật lock file, không đổi resource type và không tự chuyển mọi state trong repository. Phải cập nhật required_providers ở root và child modules, chạy init để cài provider mới và cập nhật lock file, rồi thực hiện state migration trong đúng backend/workspace.

Trước khi chạy, xác nhận provider mới tương thích với resource types và state cũ, sao lưu state, ngăn thao tác cạnh tranh và có approval. Sau migration, kiểm tra provider requirements, state, resource quan trọng và plan. Nếu xuất hiện replacement, destroy hoặc lỗi schema chưa giải thích được, dừng apply và xử lý theo quy trình migration hoặc phục hồi đã được review.
