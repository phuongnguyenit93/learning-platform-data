# Provider, plugin, module và thư viện mở rộng

Một công cụ Infrastructure as Code (IaC) hiếm khi hoạt động độc lập. Để quản lý nhiều nền tảng và tái sử dụng cấu hình, công cụ thường dựa vào một hệ sinh thái gồm **provider**, **plugin**, **module** và **thư viện mở rộng**. Các thành phần này bổ sung khả năng kết nối API, mở rộng chức năng, đóng gói cấu hình và cung cấp abstraction để nhóm không phải xây dựng mọi thứ từ đầu.

Các thuật ngữ trên thường xuất hiện cùng nhau nhưng đảm nhiệm những vai trò khác nhau. Provider kết nối công cụ với nền tảng đích; plugin là cơ chế mở rộng do công cụ tải và thực thi; module đóng gói cấu hình có thể tái sử dụng; thư viện cung cấp mã và API để chương trình hoặc module sử dụng. Hiểu ranh giới giữa chúng giúp lựa chọn dependency phù hợp, kiểm soát phiên bản và tránh nhầm lẫn khi tổ chức dự án.

## 1. Vai trò của từng thành phần

### Provider: kết nối công cụ với nền tảng

Provider là thành phần cung cấp khả năng quản lý một nền tảng hoặc dịch vụ thông qua API của nền tảng đó. Provider thường khai báo những loại tài nguyên và data source mà công cụ có thể sử dụng, cùng schema mô tả thuộc tính, kiểu dữ liệu, trường bắt buộc và hành vi vòng đời.

Trong Terraform hoặc OpenTofu, provider xử lý các thao tác như tạo, đọc, cập nhật và xóa tài nguyên. Ví dụ, provider AWS cung cấp các loại tài nguyên để quản lý VPC, subnet, máy ảo, bucket và nhiều dịch vụ AWS khác. Provider Azure hoặc Google Cloud cung cấp khả năng tương ứng cho hệ sinh thái của mình.

Provider thường đảm nhiệm:

- Khai báo loại tài nguyên và data source mà cấu hình có thể tham chiếu.
- Xác thực và thiết lập kết nối đến API của nền tảng.
- Chuyển các thao tác của engine IaC thành yêu cầu API phù hợp.
- Đọc trạng thái hiện tại và trả kết quả cho công cụ.
- Xác định cách xử lý thuộc tính, lỗi và các thao tác vòng đời theo schema của provider.

Provider không phải là mã cấu hình hạ tầng. Nó cung cấp khả năng để công cụ hiểu và thao tác với loại tài nguyên. Người viết vẫn cần khai báo resource, biến, thuộc tính và quan hệ phụ thuộc trong dự án.

### Plugin: cơ chế mở rộng của công cụ

Plugin là chương trình hoặc gói mở rộng được một công cụ chủ tải để bổ sung chức năng. Tùy hệ sinh thái, plugin có thể kết nối nền tảng, bổ sung loại tác vụ, đọc inventory, xử lý dữ liệu, thay đổi cách kết nối hoặc mở rộng khả năng kiểm tra.

Trong Terraform, provider được triển khai dưới dạng plugin. Vì vậy, mọi provider Terraform đều là một loại plugin, nhưng từ plugin có phạm vi rộng hơn trong các hệ sinh thái khác. Trong Ansible, plugin có thể thuộc nhiều loại như module, inventory, lookup, filter, callback, connection hoặc strategy. Những plugin này bổ sung chức năng khác nhau cho Ansible.

Plugin thường được công cụ tải hoặc phát hiện theo cơ chế riêng. Công cụ có thể chạy plugin trong tiến trình riêng, giao tiếp qua giao thức xác định và quản lý phiên bản tương thích. Do plugin có thể thực hiện thao tác trên hạ tầng hoặc đọc dữ liệu môi trường, nguồn tải và quyền thực thi cần được kiểm soát.

### Module: đơn vị đóng gói và tái sử dụng

Trong Terraform hoặc OpenTofu, module là một tập hợp các tệp cấu hình IaC được tổ chức thành một đơn vị có đầu vào, tài nguyên bên trong và đầu ra. Module giúp nhóm đóng gói một chức năng hạ tầng, chẳng hạn mạng ứng dụng, cụm Kubernetes, bucket lưu log hoặc nhóm máy chủ.

Một module có thể:

- Nhận giá trị đầu vào thông qua biến.
- Khai báo một hoặc nhiều tài nguyên.
- Sử dụng module con hoặc data source.
- Công bố giá trị đầu ra để module khác sử dụng.
- Đóng gói quy ước và mặc định phù hợp với một mục đích triển khai.

Module giúp người gọi làm việc ở mức khái niệm cao hơn. Thay vì lặp lại nhiều resource block cho mỗi môi trường, nhóm có thể gọi cùng module với các đầu vào khác nhau.

Thuật ngữ module có thể mang nghĩa khác tùy công cụ. Trong Ansible, module là đơn vị thực hiện một tác vụ cụ thể, ví dụ sao chép file, quản lý package hoặc tạo người dùng. Các module Ansible thuộc hệ thống plugin và thường được phân phối qua collection. Vì vậy, Ansible module không tương đương trực tiếp với Terraform module.

### Thư viện mở rộng: API và abstraction có thể dùng lại

Thư viện là tập hợp mã, hàm, lớp, kiểu dữ liệu hoặc abstraction mà chương trình sử dụng. Trong các framework IaC dựa trên ngôn ngữ lập trình tổng quát, thư viện cung cấp API để mô tả tài nguyên và xây dựng cấu hình.

Ví dụ:

- Pulumi cung cấp SDK theo ngôn ngữ như TypeScript, Python, Go và C# để định nghĩa tài nguyên.
- AWS CDK cung cấp các construct và thư viện để mô tả tài nguyên AWS bằng ngôn ngữ lập trình được hỗ trợ.
- Một nhóm có thể xây dựng thư viện nội bộ chứa quy tắc đặt tên, tag, cấu hình mạng chuẩn hoặc các abstraction dùng chung.

Thư viện thường được quản lý bằng hệ thống package của ngôn ngữ như npm, PyPI, NuGet hoặc Go modules. Nó có thể phụ thuộc vào SDK hoặc provider package, nhưng bản thân thư viện không nhất thiết là plugin thực thi trực tiếp với engine IaC.

## 2. Quan hệ giữa provider, plugin, module và thư viện

Các thành phần có thể kết hợp trong cùng một quy trình nhưng nằm ở những lớp khác nhau:

~~~mermaid
flowchart TD
    A["Mã cấu hình của dự án"] --> B["Module gốc"]
    B --> C["Module tái sử dụng"]
    B --> D["Thư viện / SDK"]
    C --> E["Resource và data source"]
    D --> E
    E --> F["Engine IaC"]
    F --> G["Provider plugin"]
    G --> H["API nền tảng"]
    H --> I["Tài nguyên thực tế"]
~~~

Trong mô hình Terraform:

1. Người dùng viết module gốc và có thể gọi các module con.
2. Các module khai báo resource và data source theo schema do provider cung cấp.
3. Terraform khởi tạo dependency và tải provider plugin phù hợp.
4. Engine lập kế hoạch, điều phối provider và thực thi thao tác.
5. Provider gọi API nền tảng và trả kết quả để Terraform cập nhật state.

Trong mô hình Pulumi, chương trình dùng SDK hoặc package để khai báo tài nguyên. Engine Pulumi phối hợp với provider plugin tương ứng để thực hiện thao tác. Package ngôn ngữ và provider plugin có liên hệ nhưng không phải cùng một thành phần.

Trong Ansible, playbook gọi module để thực hiện task. Module là một loại plugin; collection có thể đóng gói module, inventory plugin, lookup plugin, filter plugin, role và tài liệu. Mô hình này khác với cách Terraform dùng module để đóng gói một cấu hình hạ tầng.

## 3. Provider trong Terraform và OpenTofu

### Khai báo provider và nguồn cung cấp

Terraform và OpenTofu dùng khối required_providers để xác định provider mà module cần, nguồn tải và ràng buộc phiên bản. Ví dụ:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Trong ví dụ, aws là tên cục bộ của provider trong module; hashicorp/aws là địa chỉ nguồn provider trên registry; ràng buộc phiên bản giới hạn những phiên bản có thể được chọn. Mỗi module có thể khai báo yêu cầu provider mà nó cần.

Khối provider cấu hình cách kết nối với nền tảng:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}
~~~

Thông tin xác thực nên được cung cấp qua cơ chế danh tính của môi trường, biến môi trường, profile, role hoặc dịch vụ quản lý bí mật phù hợp. Tránh ghi access key hoặc secret trực tiếp vào mã nguồn. Provider có thể cần nhiều thông tin cấu hình khác nhau tùy nền tảng.

### Nhiều cấu hình cho cùng một provider

Một dự án có thể cần quản lý nhiều vùng, tài khoản hoặc môi trường. Terraform hỗ trợ alias để khai báo nhiều cấu hình provider cùng loại:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "disaster_recovery"
  region = "ap-southeast-2"
}
~~~

Khi gọi module con, cấu hình provider có thể được truyền rõ ràng:

~~~hcl
module "recovery_network" {
  source = "./modules/network"

  providers = {
    aws = aws.disaster_recovery
  }

  cidr_block = "10.40.0.0/16"
}
~~~

Việc truyền provider giúp module con thao tác đúng tài khoản hoặc vùng đã chọn. Cần rà soát alias và danh tính xác thực trước khi áp dụng để tránh tạo tài nguyên nhầm môi trường.

### Cố định và cập nhật phiên bản provider

Ràng buộc phiên bản trong cấu hình quy định phạm vi được phép. Tệp .terraform.lock.hcl ghi nhận phiên bản provider cụ thể được chọn cùng thông tin kiểm tra nguồn gói. Tệp khóa giúp các lần khởi tạo trong nhóm và CI/CD sử dụng cùng dependency đã được xác nhận.

Khi nâng cấp provider, nhóm nên:

1. Xem ghi chú phát hành và thay đổi không tương thích.
2. Điều chỉnh ràng buộc phiên bản có chủ đích.
3. Chạy lệnh khởi tạo với quy trình cập nhật dependency phù hợp.
4. Rà soát tệp khóa provider sau khi nâng cấp.
5. Chạy validate, kiểm thử và plan trên môi trường phù hợp.
6. Đánh giá thay đổi vòng đời tài nguyên trước khi apply.

Không nên cập nhật provider tự động trên môi trường sản xuất mà không kiểm tra tác động của schema và hành vi mới.

## 4. Module Terraform: đóng gói cấu hình hạ tầng

Một module Terraform có thể gồm các tệp main.tf, variables.tf, outputs.tf và các tệp hỗ trợ khác. Đây là quy ước tổ chức phổ biến; Terraform không bắt buộc phải chia đúng các tên tệp này.

Ví dụ module mạng đơn giản:

~~~hcl
variable "cidr_block" {
  type        = string
  description = "CIDR block for the network"
}

resource "aws_vpc" "this" {
  cidr_block = var.cidr_block
}

output "vpc_id" {
  value = aws_vpc.this.id
}
~~~

Module gốc có thể gọi module mạng:

~~~hcl
module "application_network" {
  source     = "./modules/network"
  cidr_block = "10.50.0.0/16"
}
~~~

Module gốc truyền đầu vào cidr_block. Module con tạo VPC và công bố vpc_id để thành phần khác tham chiếu. Nhờ đó, chi tiết triển khai mạng nằm trong module con, còn module gốc thể hiện cấu trúc tổng thể.

### Nguồn module

Module có thể được lấy từ:

- Thư mục cục bộ trong repository.
- Terraform Registry hoặc registry tương thích.
- Repository Git.
- Kho lưu trữ hoặc nguồn nội bộ được tổ chức quản lý.

Ví dụ tham chiếu module từ registry:

~~~hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.60.0.0/16"
}
~~~

Với module bên ngoài, cần kiểm tra nhà phát hành, mã nguồn, tài liệu, phiên bản, biến đầu vào, output và các tài nguyên mà module tạo ra. Không nên chọn module chỉ vì tên hoặc số lượt tải. Cần xem nó có phù hợp với quy ước bảo mật, naming, tagging và vòng đời của tổ chức không.

Phiên bản module từ registry có thể được cố định bằng thuộc tính version. Với nguồn Git, nên tham chiếu tag hoặc commit cụ thể thay vì nhánh thay đổi liên tục khi cần tính tái lập. Tệp khóa provider không thay thế việc cố định phiên bản module; hai loại dependency cần được quản lý riêng.

## 5. Module trong Ansible và hệ sinh thái collection

Trong Ansible, module là đơn vị thực thi một hành động trên host hoặc thông qua API. Ví dụ, module copy quản lý file, package quản lý gói phần mềm và service quản lý trạng thái dịch vụ.

Playbook có thể gọi module bằng tên đầy đủ:

~~~yaml
- name: Ensure application directory exists
  hosts: app
  become: true
  tasks:
    - name: Create application directory
      ansible.builtin.file:
        path: /opt/example-app
        state: directory
        owner: app
        group: app
        mode: "0750"
~~~

Tên ansible.builtin.file xác định module file thuộc collection built-in. Dùng tên đầy đủ (Fully Qualified Collection Name - FQCN) giúp xác định chính xác namespace và giảm nhầm lẫn khi nhiều collection cung cấp module có tên giống nhau.

Collection là gói phân phối có thể chứa:

- Module để thực hiện tác vụ.
- Plugin như inventory, lookup, filter, callback và connection.
- Role để tái sử dụng tập hợp tác vụ và cấu hình.
- Playbook, tài liệu và metadata phụ thuộc.

Collection có thể được cài từ Ansible Galaxy hoặc nguồn nội bộ. Tệp requirements.yml có thể ghi nhận collection và phiên bản cần dùng để môi trường phát triển và pipeline cài đặt dependency nhất quán.

Điểm cần nhớ là module Ansible là plugin thực thi task, còn module Terraform là đơn vị cấu hình gồm resource, data source và các module con. Khi đọc tài liệu của công cụ, cần xác định thuật ngữ đang được dùng theo hệ sinh thái nào.

## 6. Thư viện, SDK và construct trong IaC dựa trên ngôn ngữ lập trình

### SDK và provider package

Với Pulumi, người dùng viết chương trình bằng ngôn ngữ được hỗ trợ và import package cung cấp API tài nguyên. Ví dụ, package @pulumi/aws cung cấp các lớp và kiểu dữ liệu để định nghĩa tài nguyên AWS trong TypeScript.

~~~typescript
import * as aws from "@pulumi/aws";

const logsBucket = new aws.s3.Bucket("application-logs", {
    tags: {
        Purpose: "application-logs",
        ManagedBy: "pulumi",
    },
});

export const bucketName = logsBucket.bucket;
~~~

Package SDK cung cấp API ở tầng ngôn ngữ. Engine Pulumi phối hợp với provider plugin để thực hiện thao tác trên nền tảng. Khi nâng cấp package, cần kiểm tra phiên bản SDK, provider plugin tương thích, thay đổi API và kế hoạch tài nguyên.

### Construct và thư viện abstraction

AWS CDK dùng construct để biểu diễn một hoặc nhiều tài nguyên theo mức trừu tượng khác nhau. Một construct có thể đại diện cho một tài nguyên cơ bản hoặc một thành phần kiến trúc gồm nhiều tài nguyên liên quan. Thư viện construct giúp tái sử dụng quy ước và mẫu triển khai.

Ví dụ, một construct nội bộ có thể đóng gói bucket với mã hóa, chặn truy cập công khai, lifecycle rule và tag bắt buộc. Nhóm ứng dụng chỉ cần cung cấp tên và chính sách lưu trữ được cho phép.

Abstraction cần giữ cho hành vi có thể hiểu và kiểm tra. Nếu construct ẩn quá nhiều thuộc tính quan trọng hoặc tạo ra tài nguyên ngoài dự kiến, người vận hành khó rà soát kế hoạch và xử lý sự cố. Thư viện tốt nên công bố đầu vào, đầu ra, mặc định và những tài nguyên mà nó tạo ra.

## 7. Phân biệt dependency và cách quản lý phiên bản

Một dự án IaC có thể đồng thời phụ thuộc vào nhiều loại gói:

| Dependency | Vai trò | Cách quản lý thường gặp |
|---|---|---|
| Provider plugin | Kết nối API và quản lý tài nguyên | Ràng buộc phiên bản và tệp khóa của Terraform/OpenTofu |
| Terraform module | Đóng gói cấu hình tái sử dụng | Cố định version từ registry hoặc tag/commit từ Git |
| Ansible collection | Phân phối module, plugin, role và tài liệu | requirements.yml và phiên bản collection |
| SDK hoặc thư viện ngôn ngữ | Cung cấp API, kiểu dữ liệu và abstraction | Package manager và lockfile của ngôn ngữ |
| Runtime hoặc công cụ CLI | Thực thi chương trình hoặc điều phối IaC | Phiên bản công cụ được cài và kiểm soát trong CI/CD |

Các lockfile có mục đích khác nhau. Ví dụ, package-lock.json của npm ghi nhận cây dependency JavaScript; requirements lock của hệ sinh thái Python có thể khóa package theo công cụ được chọn; .terraform.lock.hcl ghi nhận provider Terraform. Không nên cho rằng một tệp khóa duy nhất bao phủ tất cả dependency trong dự án.

Một quy trình dependency có kiểm soát nên:

- Cố định phiên bản hoặc phạm vi phiên bản theo chính sách của nhóm.
- Ghi nhận nguồn tải và danh tính nhà phát hành.
- Dùng registry hoặc mirror đáng tin cậy, có thể kiểm soát nội bộ.
- Kiểm tra checksum hoặc chữ ký khi hệ sinh thái hỗ trợ.
- Rà soát changelog, cảnh báo bảo mật và thay đổi tương thích trước khi nâng cấp.
- Chạy kiểm thử và plan sau khi thay đổi dependency.
- Ghi nhận dependency trực tiếp và gián tiếp để dễ truy vết.

## 8. Bảo mật chuỗi cung ứng của hệ sinh thái mở rộng

Provider, plugin, module và thư viện đều có thể ảnh hưởng trực tiếp đến hạ tầng. Một dependency độc hại hoặc bị xâm phạm có thể đọc thông tin xác thực, thay đổi cấu hình, tạo tài nguyên ngoài dự kiến hoặc làm lộ dữ liệu trong quá trình chạy.

Các thực hành cần áp dụng:

1. **Xác minh nguồn:** ưu tiên nguồn phát hành chính thức hoặc registry nội bộ đã được rà soát; kiểm tra namespace và chủ sở hữu để tránh nhầm gói.
2. **Cố định phiên bản:** tránh dùng nhánh hoặc phiên bản trôi nổi cho các dependency quan trọng.
3. **Kiểm tra tính toàn vẹn:** sử dụng checksum, chữ ký hoặc cơ chế xác minh mà công cụ cung cấp.
4. **Rà soát mã nguồn:** xem lịch sử, thay đổi gần đây, quyền yêu cầu và các hành vi thực thi trước khi đưa dependency mới vào dự án.
5. **Giới hạn quyền:** cấp quyền tối thiểu cho danh tính chạy IaC; tách quyền đọc/plan và apply nếu quy trình cho phép.
6. **Bảo vệ bí mật:** không nhúng token, private key hoặc mật khẩu vào module, thư viện hay repository; lấy secret từ kho bí mật trong lúc thực thi.
7. **Theo dõi lỗ hổng:** cập nhật dependency khi có bản vá phù hợp và kiểm thử lại trước khi triển khai.
8. **Lưu vết:** ghi nhận phiên bản công cụ, provider, module, collection và package trong kết quả pipeline.

Không nên coi một module hoặc plugin phổ biến là mặc nhiên an toàn. Mức độ tin cậy cần dựa trên nguồn, quyền thực thi, lịch sử bảo trì, quy trình phát hành và mức độ phù hợp với môi trường.

## 9. Lựa chọn và tổ chức thành phần mở rộng

Khi chọn thành phần cho một dự án, hãy xác định trước nhu cầu:

| Nhu cầu | Thành phần cần xem xét | Câu hỏi rà soát |
|---|---|---|
| Quản lý một nền tảng mới | Provider hoặc plugin kết nối | Có đủ resource, data source và thao tác vòng đời không? |
| Tái sử dụng một kiến trúc hạ tầng | Module Terraform hoặc construct library | Đầu vào, đầu ra và tài nguyên được tạo có rõ ràng không? |
| Thực hiện tác vụ cấu hình máy chủ | Module hoặc collection Ansible | Module có lũy đẳng và hỗ trợ host mục tiêu không? |
| Dùng ngôn ngữ lập trình để mô tả tài nguyên | SDK hoặc thư viện IaC | API có ổn định, kiểu dữ liệu rõ và có tài liệu không? |
| Chuẩn hóa quy ước nội bộ | Module, role hoặc thư viện dùng chung | Có kiểm thử, phiên bản và chủ sở hữu bảo trì không? |

Nên bắt đầu từ chức năng nhỏ và có ranh giới rõ. Nếu nhiều dự án cùng cần tạo mạng theo một chuẩn, có thể xây dựng module mạng nội bộ. Nếu các task Ansible thường lặp lại, có thể đóng gói thành role hoặc collection. Nếu nhiều chương trình Pulumi cùng cần một cấu hình bảo mật, có thể tạo construct hoặc thư viện dùng chung.

Mỗi thành phần dùng chung cần có chủ sở hữu, tài liệu, chính sách tương thích và quy trình phát hành. Thay đổi module hoặc thư viện có thể ảnh hưởng nhiều dự án; vì vậy cần versioning và thông tin thay đổi để bên sử dụng nâng cấp có chủ đích.

## 10. Ví dụ về một dự án sử dụng nhiều lớp dependency

Giả sử nhóm xây dựng hạ tầng cho một ứng dụng web trên AWS:

1. Terraform dùng AWS provider để quản lý VPC, subnet, security group, máy chủ và bucket.
2. Module mạng nội bộ đóng gói VPC, subnet và route theo chuẩn của tổ chức.
3. Module lưu trữ tạo bucket với mã hóa, chặn truy cập công khai và lifecycle rule.
4. Ansible dùng collection phù hợp để cài package và cấu hình dịch vụ trên máy chủ.
5. Một thư viện hoặc construct dùng chung có thể cung cấp quy tắc tag và cấu hình bảo mật chuẩn cho các dự án viết bằng Pulumi hoặc CDK.
6. Pipeline cài dependency từ nguồn đã xác định, kiểm tra phiên bản, validate cấu hình, tạo plan và yêu cầu phê duyệt trước khi apply.

Trong ví dụ này, mỗi thành phần có một vai trò. Provider kết nối Terraform với AWS; Terraform module đóng gói cấu hình tài nguyên; Ansible module thực hiện task trên máy chủ; collection phân phối các module và plugin Ansible; thư viện hoặc construct cung cấp abstraction cho chương trình. Việc phân định rõ giúp tránh để hai công cụ cùng quản lý một thuộc tính hoặc cùng sở hữu vòng đời của một tài nguyên.

## 11. Nguyên tắc duy trì hệ sinh thái IaC

- Chọn provider và plugin theo nền tảng, API và vòng đời tài nguyên thực sự cần quản lý.
- Phân biệt module theo từng công cụ; ghi rõ đầu vào, đầu ra, tài nguyên được tạo và phạm vi sở hữu.
- Dùng thư viện để chia sẻ abstraction có ích, giữ API nhỏ và hành vi dễ quan sát.
- Cố định phiên bản provider, module, collection, SDK, runtime và công cụ CLI theo cơ chế tương ứng.
- Kiểm tra nguồn, tính toàn vẹn, quyền thực thi và lịch sử bảo trì của dependency.
- Bảo vệ state và secret vì plugin hoặc provider có thể tiếp cận dữ liệu trong quá trình chạy.
- Kiểm thử module và thư viện dùng chung trước khi phát hành; kiểm tra lại plan khi nâng cấp.
- Ghi nhận phiên bản dependency trong CI/CD để có thể truy vết và tái tạo môi trường.

Provider, plugin, module và thư viện mở rộng tạo nên khả năng kết nối và tái sử dụng của hệ sinh thái IaC. Khi hiểu đúng vai trò từng thành phần và quản lý dependency có kiểm soát, nhóm có thể mở rộng phạm vi tự động hóa mà vẫn giữ cấu hình dễ đọc, thay đổi có thể rà soát và quy trình triển khai đáng tin cậy.
