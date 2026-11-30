# Lựa chọn image hoặc template và kiểm soát tính tái hiện

Khi Terraform tạo máy chủ, cấu hình HCL thường tham chiếu tới một machine image hoặc một launch template. Image cung cấp hệ điều hành và trạng thái phần mềm nền; template mô tả cách khởi chạy máy chủ như image được dùng, loại máy, ổ đĩa, network interface, metadata và user data. Nếu cấu hình chỉ chọn image mới nhất hoặc template version mặc định, cùng một commit Terraform có thể tạo ra hạ tầng khác nhau ở những lần chạy khác nhau.

Tính tái hiện đòi hỏi nhóm xác định rõ artifact nào được triển khai, cách artifact được tạo và kiểm tra, phiên bản template nào được sử dụng, cùng các tham số runtime có thể làm thay đổi kết quả. Với môi trường quan trọng, image nên được tạo theo pipeline có kiểm soát, kiểm thử và phát hành dưới một định danh bất biến; Terraform nhận đúng định danh đã được phê duyệt.

Bài này hướng dẫn cách phân biệt image với template, đặt tiêu chí lựa chọn image, khám phá image bằng data source, pin image ID và template version, xây dựng golden image, quản lý vòng đời và triển khai có thể tái tạo. Các ví dụ dùng AWS AMI và EC2 Launch Template để minh họa; nguyên tắc tương tự áp dụng cho image và template trên các nền tảng cloud khác.

## 1. Phân biệt machine image và launch template

Machine image là artifact dùng để khởi động một máy tính ảo. Tùy nền tảng, nó có thể bao gồm hệ điều hành, boot configuration, package, agent, cấu hình bảo mật và snapshot của ổ đĩa gốc. Trên AWS, machine image phổ biến là Amazon Machine Image (AMI).

Launch template là bản mô tả tham số khởi chạy một hoặc nhiều instance. Template thường tham chiếu image và khai báo instance type, storage mapping, network interface, security group, IAM instance profile, metadata options, user data và các thiết lập khác.

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Image | Máy khởi động từ hệ điều hành và phần mềm nền nào? | AMI Ubuntu LTS đã cài agent và bản vá |
| Launch template | Máy được khởi chạy với cấu hình phần cứng và runtime nào? | EC2 type, subnet, security group, IAM profile, user data |
| Terraform module | Quy tắc và cấu trúc tài nguyên được tái sử dụng ra sao? | Module tạo Auto Scaling Group và Launch Template |
| Terraform state | Terraform đang quản lý những đối tượng từ xa nào? | ID của launch template, instance và version resource |

Image và template giải quyết hai lớp khác nhau. Một template có thể được cập nhật để trỏ sang image mới; một image có thể được dùng bởi nhiều template hoặc nhiều nhóm workload.

## 2. Những lớp quyết định tính tái hiện

Cùng một file HCL chưa chắc tạo ra cùng một máy chủ. Kết quả còn phụ thuộc vào:

- Image ID hoặc image version được chọn.
- Template version và cấu hình của template.
- Provider version và hành vi API của cloud.
- Region, account/project/subscription và kiến trúc CPU.
- Variable, secret, user data và dữ liệu được tải trong lúc boot.
- Package repository, URL hoặc artifact bên ngoài mà bootstrap script sử dụng.
- Quy tắc triển khai như rolling update, capacity và thời điểm thay thế instance.

Có thể xem tính tái hiện theo chuỗi:

```mermaid
flowchart TD
  A[Source code và build recipe] --> B[Image artifact bất biến]
  B --> C[Image ID theo region/account]
  D[Template source và parameters] --> E[Template version]
  C --> E
  E --> F[Terraform plan đã review]
  G[Provider lock và input đã pin] --> F
  F --> H[Apply và instance]
  H --> I[Kiểm tra runtime và ghi evidence]
```

Muốn tái tạo kết quả, nhóm cần lưu lại định danh image/template và các input quan trọng cùng commit, provider lock file và plan đã duyệt. Chỉ lưu HCL mà không lưu định danh artifact có thể không đủ.

## 3. Đặt tiêu chí chọn image trước khi tìm kiếm

Không chọn image chỉ dựa trên tên hoặc ngày tạo gần nhất. Hãy xác định yêu cầu workload trước:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Hệ điều hành | Linux distribution hay Windows? Phiên bản còn được hỗ trợ không? |
| Kiến trúc CPU | x86_64 hay arm64? Instance type có hỗ trợ không? |
| Region và account | Image có sẵn trong region/account đích không? Có cần copy hoặc share không? |
| Boot mode | BIOS hay UEFI? Có yêu cầu Secure Boot không? |
| Root device | EBS-backed hay instance store? Dung lượng và loại volume nào? |
| Virtualization | HVM hoặc loại ảo hóa mà instance family hỗ trợ |
| Driver và agent | Có driver network/storage, SSM/monitoring/security agent cần thiết không? |
| Bảo mật | Bản vá, hardening baseline, encryption và scan kết quả ra sao? |
| License | Image hoặc phần mềm cài sẵn có yêu cầu license riêng không? |
| Workload | Có cần GPU, runtime, container engine hoặc package đặc thù không? |
| Hỗ trợ | Image còn được publisher hỗ trợ và có chính sách cập nhật không? |

Tiêu chí nên được ghi thành contract của workload hoặc module input. Điều này giúp reviewer biết vì sao một image được chấp nhận và tránh chọn một image chỉ vì nó khớp tên tìm kiếm.

## 4. Khám phá AMI bằng data source

AWS provider có data source `aws_ami` để tìm AMI theo owner và filter. Ví dụ:

```hcl
data "aws_ami" "approved_base" {
  owners      = ["123456789012"]
  most_recent = true

  filter {
    name   = "name"
    values = ["org-app-base-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }

  filter {
    name   = "root-device-type"
    values = ["ebs"]
  }
}
```

Ví dụ giới hạn owner vào account phát hành nội bộ, tên image, kiến trúc, trạng thái và loại root device. Cần bổ sung các filter phù hợp với boot mode, virtualization type hoặc workload. Không dùng owner wildcard hoặc filter tên quá rộng nếu chưa xác minh nguồn.

Data source này trả về AMI phù hợp với filter tại thời điểm đọc. Khi có image mới phù hợp hơn, kết quả có thể đổi. Vì vậy, `most_recent = true` thuận tiện cho môi trường thử nghiệm hoặc quy trình tự cập nhật có chủ đích, nhưng có thể làm giảm tính tái hiện nếu dùng trực tiếp trong production.

## 5. Vì sao most_recent không đảm bảo kết quả ổn định?

Với `most_recent = true`, Terraform chọn image mới nhất trong tập kết quả mà provider nhìn thấy ở lần đọc đó. Nếu pipeline chạy hôm nay và ngày mai, một image mới được publish giữa hai lần chạy có thể làm data source trả về ID khác dù commit HCL không đổi.

Hệ quả có thể gồm:

- Plan mới đề xuất thay instance hoặc launch template.
- Image mới có package, kernel hoặc agent khác.
- Một bản phát hành chưa hoàn tất kiểm thử được chọn sớm.
- Hai môi trường được triển khai từ cùng commit nhưng dùng image khác nhau.
- Rollback khó tái hiện nếu image cũ đã bị deregister hoặc không còn quyền truy cập.

Nếu muốn tự động chọn image mới nhất, hãy biến việc cập nhật thành một thay đổi có kiểm soát: pipeline phát hiện image mới, kiểm tra metadata và scan, chạy test, sau đó cập nhật image ID đã phê duyệt trong cấu hình. Không để lần apply production tự động đổi image chỉ vì data source tìm thấy một kết quả mới.

## 6. Pin image ID trong cấu hình

Với môi trường cần tái hiện, truyền image ID đã được phê duyệt thành input:

```hcl
variable "ami_id" {
  description = "AMI ID đã được kiểm thử và phê duyệt cho môi trường này"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Giá trị có thể được truyền từ biến môi trường hoặc file tfvars được quản lý an toàn. Nếu ID là dữ liệu công khai, nó có thể được ghi trong cấu hình; nếu pipeline cần quản lý theo môi trường, hãy lưu mapping trong nguồn cấu hình có review.

Pin ID giúp xác định chính xác image mà Terraform sẽ yêu cầu. Khi muốn nâng cấp image, tạo pull request thay ID, kèm build record, test result, scan và lý do cập nhật. Reviewer có thể nhìn thấy thay đổi artifact ngay trong diff.

## 7. Image ID có phạm vi theo region và account

AMI ID của AWS có phạm vi region. Một AMI tồn tại trong region này không mặc nhiên có cùng ID hoặc sẵn có ở region khác. Nếu workload triển khai nhiều region, quy trình phát hành image cần copy AMI và snapshot liên quan sang từng region, sau đó ghi nhận ID tương ứng.

Ví dụ mapping:

```hcl
variable "ami_by_region" {
  type = map(string)
}

provider "aws" {
  region = var.aws_region
}

resource "aws_instance" "application" {
  ami           = var.ami_by_region[var.aws_region]
  instance_type = "t3.small"
}
```

Hãy xác thực map có key cho mọi region được phép triển khai. Nếu dùng provider alias cho nhiều region, từng resource/data source phải gắn với provider đúng region. Với AMI private, xác nhận account đích có quyền launch và có quyền giải mã snapshot bằng KMS key phù hợp.

## 8. Lọc image theo owner và metadata đáng tin cậy

Khi dùng data source để khám phá image, hãy xác minh:

- Owner ID hoặc publisher đã được phê duyệt.
- Tên image theo quy ước phát hành.
- Kiến trúc và trạng thái available.
- Ngày tạo và image deprecation nếu có.
- Root device, boot mode và virtualization type.
- Snapshot encryption và KMS key.
- Tag thể hiện build pipeline, source revision và patch baseline.
- Image có được chia sẻ đúng account/organization không.

Tên image và tag là metadata có thể được người phát hành sửa tùy quyền. Chúng giúp lọc và nhận diện, nhưng không thay thế kiểm tra owner, build provenance hoặc chữ ký/attestation nếu nền tảng hỗ trợ.

Không dùng filter tên làm bằng chứng duy nhất rằng image thuộc tổ chức. Kết hợp owner identity, quyền publish, metadata và quy trình phê duyệt.

## 9. Xây dựng golden image theo pipeline

Golden image là image nền được tổ chức xây dựng và duy trì theo baseline thống nhất. Một pipeline tạo image thường gồm:

1. Chọn base image từ publisher đáng tin cậy và ghi lại ID/version.
2. Cài bản vá hệ điều hành theo một thời điểm hoặc snapshot package repository xác định.
3. Cài agent, runtime và package được workload yêu cầu.
4. Áp dụng hardening baseline và cấu hình logging.
5. Quét lỗ hổng, package và cấu hình.
6. Chạy test boot, network, storage và smoke test ứng dụng.
7. Ghi build ID, source revision, tool version và danh sách package.
8. Publish image vào account/registry được kiểm soát.
9. Copy/share image tới các region/account mục tiêu.
10. Phê duyệt image và phát hành mapping ID cho Terraform.

Có thể dùng Packer hoặc hệ thống image builder của cloud để tự động hóa. Build recipe và script phải được version control; pipeline cần pin plugin, package và nguồn tải để hạn chế kết quả thay đổi theo thời gian.

## 10. Ghi provenance cho image

Mỗi image phát hành nên có metadata đủ để truy ngược:

| Metadata | Mục đích |
| --- | --- |
| Image ID và region | Định danh artifact được triển khai |
| Base image ID/version | Biết nguồn ban đầu |
| Source commit | Truy ngược build recipe và script |
| Build pipeline/run ID | Xác định lần tạo image |
| Build tool version | Tái hiện môi trường build |
| Package inventory hoặc SBOM | Biết phần mềm có trong image |
| Patch baseline/time | Biết mức cập nhật bảo mật |
| Scan/test result | Bằng chứng chất lượng và bảo mật |
| Publisher/owner | Xác định bên chịu trách nhiệm |
| Approval/change ID | Liên kết quyết định phát hành |

Có thể lưu các thông tin này trong tag, image catalog hoặc artifact manifest. Không nhét toàn bộ SBOM hoặc báo cáo dài vào tag; dùng một artifact reference ổn định để tra cứu.

## 11. Quản lý bản vá mà vẫn giữ tính tái hiện

Image cố định giúp tái hiện nhưng không có nghĩa nên giữ image lỗi thời vô thời hạn. Khi có bản vá bảo mật, tạo image mới thay vì sửa thủ công từng máy:

- Build image mới từ base image và package version đã xác định.
- Ghi rõ CVE hoặc yêu cầu thay đổi được xử lý.
- Chạy scan và test.
- Phát hành image mới với ID mới.
- Cập nhật cấu hình Terraform qua pull request.
- Rollout theo nhóm nhỏ và theo dõi health.
- Giữ image trước đó trong thời hạn rollback phù hợp.

Tính bất biến của artifact cho phép nhóm biết chính xác phiên bản nào đang chạy, đồng thời vẫn có thể nâng cấp có kiểm soát. Không nên dùng tag `latest` như một chính sách vá tự động cho production.

## 12. Phân biệt image version với image ID

Một số cloud cung cấp tên, alias hoặc version label để tham chiếu image. Alias như `latest`, `current` hoặc một family name có thể trỏ tới image khác theo thời gian. ID cụ thể thường xác định một artifact chính xác hơn, nhưng vẫn cần bảo đảm image và snapshot không bị xóa hoặc mất quyền truy cập.

Khi nền tảng hỗ trợ image version bất biến, ghi rõ version. Nếu chỉ có ID theo region/account, quản lý mapping ID trong repository hoặc catalog phát hành. Ghi cả publisher, region và metadata để tránh nhầm ID giữa các môi trường.

Không nhầm version của image với version của Terraform provider. Provider lock file khóa package provider; nó không khóa nội dung AMI, VM image hoặc template được tham chiếu.

## 13. Phân biệt template source và template version

Template source là cấu hình khai báo cách máy được khởi chạy. Trên AWS, EC2 Launch Template có version history; mỗi lần tạo version mới, template giữ lại version trước đó.

Ví dụ:

```hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  metadata_options {
    http_tokens = "required"
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      encrypted             = true
      volume_size           = 30
      volume_type           = "gp3"
      delete_on_termination = true
    }
  }
}
```

Ví dụ minh họa template ghim image ID qua input, bật IMDSv2 và mã hóa root volume. Cần bổ sung network, IAM instance profile, security group và user data theo yêu cầu workload.

Template version là kết quả của một lần cập nhật template. Khi triển khai, hãy ghi nhận version cụ thể mà Auto Scaling Group hoặc cơ chế launch sử dụng.

## 14. Tránh tham chiếu template version động

AWS Launch Template cho phép tham chiếu `$Latest` hoặc `$Default` trong một số cấu hình tiêu thụ template. Các giá trị này có thể trỏ sang version khác khi template được cập nhật hoặc default version thay đổi.

Với workload cần tái hiện, ưu tiên truyền version số cụ thể đã được phê duyệt. Ví dụ:

```hcl
variable "launch_template_version" {
  description = "Version số của launch template đã qua review"
  type        = string
}

resource "aws_autoscaling_group" "application" {
  name = "application-asg"

  launch_template {
    id      = aws_launch_template.application.id
    version = var.launch_template_version
  }
}
```

Trong triển khai thực tế, version cần tương ứng với template đã tồn tại và đã được kiểm thử. Nếu Terraform tạo version mới cùng lúc, phải xác định rõ version đầu ra được truyền sang consumer; tránh nhập một giá trị cũ hoặc tham chiếu động mà không có approval.

## 15. Kiểm soát các tham số template

Một template có thể làm thay đổi đáng kể hành vi máy chủ dù image không đổi. Review các tham số:

- Instance type, CPU architecture và accelerator.
- Network interface, subnet, security group và public IP.
- IAM instance profile và quyền workload.
- Root/data volume, encryption, IOPS, throughput và delete policy.
- Metadata service options và hop limit.
- User data, cloud-init và bootstrap script.
- Shutdown behavior, monitoring và placement.
- Key pair hoặc cơ chế truy cập quản trị.

Nên quản lý các tham số quan trọng bằng input có kiểu dữ liệu và validation. Không để một template tự chọn giá trị từ môi trường ngoài mà không ghi lại trong cấu hình.

## 16. User data có thể phá tính tái hiện

Image ID và template version cố định vẫn chưa đủ nếu user data tải phần mềm mới nhất lúc boot. Ví dụ, script gọi package repository không pin version có thể cài các gói khác nhau vào những ngày khác nhau.

Các nguồn không ổn định thường gặp:

- `apt-get upgrade` hoặc `yum update` không khóa package set.
- Tải installer từ URL trỏ tới bản mới nhất.
- Clone Git branch mặc định thay vì commit.
- Kéo container image bằng tag `latest`.
- Lấy cấu hình từ endpoint thay đổi mà không lưu revision.
- Phụ thuộc DNS hoặc repository mirror không được quản lý.

Để cải thiện tính tái hiện, đưa package và cấu hình đã kiểm thử vào image; pin phiên bản artifact; dùng repository snapshot; hoặc lưu manifest của dependency. Bootstrap nên ngắn, có thể chạy lặp lại an toàn và ghi log không chứa secret.

## 17. Làm cho bootstrap idempotent

Bootstrap idempotent có thể chạy nhiều lần mà không tạo trạng thái sai hoặc lặp side effect không mong muốn. Script nên:

- Kiểm tra trạng thái hiện tại trước khi thay đổi.
- Khai báo version package rõ ràng.
- Không tạo user, file hoặc rule trùng lặp.
- Xử lý lỗi và exit code rõ ràng.
- Không ghi secret vào log.
- Có timeout và retry phù hợp.
- Tách cấu hình môi trường khỏi mã cài đặt.

Nếu bootstrap phụ thuộc một API hoặc artifact ngoài, ghi version và checksum của nội dung được tải. Khi có thay đổi, phát hành phiên bản image/template mới thay vì dựa vào một URL mutable.

## 18. Kiểm thử image trước khi phát hành

Image mới cần được kiểm thử trước khi cung cấp cho Terraform production:

1. Khởi chạy máy thử nghiệm từ image.
2. Xác nhận boot và cloud-init hoàn tất.
3. Kiểm tra kiến trúc, kernel, driver và filesystem.
4. Xác nhận agent bảo mật, monitoring và logging hoạt động.
5. Kiểm tra user, SSH policy, firewall và metadata access.
6. Chạy vulnerability scan và compliance baseline.
7. Chạy smoke test cho workload.
8. Xác nhận dữ liệu nhạy cảm hoặc credential build không nằm trong image.
9. Ghi kết quả test cùng image ID và build ID.
10. Hủy môi trường test theo quy trình cleanup.

Test phải chạy trên chính image artifact dự định phát hành. Nếu build lại sau test, artifact mới cần được kiểm tra lại; không suy ra kết quả test cũ áp dụng cho image mới.

## 19. Quản lý encryption và snapshot của image

Với image dựa trên snapshot, cần kiểm tra encryption của snapshot gốc và quyền dùng KMS key. Một image có thể được share nhưng consumer vẫn không launch được nếu không có quyền giải mã snapshot hoặc key policy không cho phép.

Khi copy image giữa region/account:

- Xác định image và snapshot nguồn.
- Xác nhận copy có giữ encryption theo yêu cầu.
- Chọn KMS key ở region đích.
- Cập nhật key policy và grant phù hợp.
- Ghi lại image ID mới ở region đích.
- Kiểm tra quyền launch từ account tiêu thụ.
- Giữ liên kết giữa source build ID và các bản copy.

Không đưa KMS key material hoặc secret vào Terraform output/evidence. Chỉ tham chiếu key ID/ARN và metadata cần thiết.

## 20. Quản lý deprecation và vòng đời image

Image có thể bị publisher đánh dấu deprecated, ngừng hỗ trợ hoặc xóa. Nhóm cần có chính sách:

- Thời hạn hỗ trợ cho từng image family.
- Chu kỳ rebuild và vá bảo mật.
- Cách thông báo image sắp hết hỗ trợ.
- Thời hạn giữ image cũ để rollback.
- Quy trình retire image khi không còn instance sử dụng.
- Kiểm tra snapshot và chi phí lưu trữ liên quan.

Không deregister image cũ ngay sau rollout. Xác nhận không còn workload cần rollback và snapshot không còn dependency trước khi xóa theo chính sách.

## 21. Cập nhật image mà không làm gián đoạn dịch vụ

Thay image thường làm instance cần được thay thế hoặc refresh. Với Auto Scaling Group, có thể sử dụng instance refresh hoặc chiến lược rolling deployment để thay máy theo từng đợt.

Trước rollout:

- Xác định capacity tối thiểu và tối đa trong lúc thay thế.
- Kiểm tra health check và load balancer integration.
- Xác định batch size, warm-up và thời gian chờ.
- Kiểm tra khả năng rollback về launch template version trước.
- Xác nhận dữ liệu ứng dụng không phụ thuộc ổ đĩa ephemeral của instance.
- Đánh giá chi phí tăng tạm thời khi chạy song song hai nhóm máy.

`create_before_destroy` có thể hữu ích với một số resource, nhưng không tự bảo đảm rolling update an toàn. Cần dùng cơ chế triển khai phù hợp với resource và xác nhận capacity, quota, tên và dependency.

## 22. Dùng module input để làm rõ contract image/template

Module nên nhận image và template version qua input tường minh thay vì tự tìm image mới nhất:

```hcl
variable "machine_image" {
  description = "Artifact image đã được phê duyệt"
  type = object({
    id           = string
    architecture = string
    release      = string
  })

  validation {
    condition     = contains(["x86_64", "arm64"], var.machine_image.architecture)
    error_message = "architecture phải là x86_64 hoặc arm64."
  }
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.machine_image.id
  instance_type = var.instance_type
}
```

Contract giúp module caller cung cấp ID và metadata đi kèm để review. Tuy nhiên, validation trong HCL không xác minh image ID thực sự thuộc owner đã phê duyệt; việc đó cần được kiểm tra qua catalog, pipeline hoặc policy gate.

## 23. Kiểm tra image/template trong plan

Khi review plan, chú ý các thay đổi:

- AMI ID đổi sang image mới.
- Launch template tạo version mới.
- Auto Scaling Group chuyển sang version khác.
- Instance bị replace do image hoặc thuộc tính immutable đổi.
- Root volume thay đổi kích thước, encryption hoặc delete behavior.
- User data thay đổi và có thể kích hoạt replacement/update.
- Instance type thay đổi kiến trúc hoặc năng lực máy.

Plan cần được đối chiếu với change request và build evidence của image. Một image ID mới không tự chứng minh image đã được test; reviewer cần có link tới scan/test report và approval.

Nếu plan có replacement, xác định downtime, capacity, data persistence, health check và rollback trước apply. Không chỉ dựa vào số lượng resource create/destroy ở phần tổng kết.

## 24. Lưu bằng chứng để tái tạo lần triển khai

Với mỗi lần phát hành, lưu các thông tin:

- Commit HCL và Terraform CLI version.
- Provider lock file và module revisions.
- Image ID theo region/account.
- Image build ID, base image và source commit.
- SBOM, scan và test result.
- Launch template ID và version số.
- Input đã sử dụng, trừ secret.
- Plan artifact hash và approval.
- Apply run, state version và kết quả health check.

Không lưu raw secret hoặc state vào manifest. Dùng artifact ID, hash và liên kết tới kho lưu trữ được bảo vệ. Nếu cần rollback, xác định image/template version cũ vẫn còn sẵn và quyền truy cập vẫn hợp lệ.

## 25. Những anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| `most_recent = true` trong production | Kết quả có thể đổi giữa hai lần plan | Pin image ID đã phê duyệt |
| Filter image theo tên quá rộng | Có thể chọn sai owner hoặc bản build | Filter owner và metadata, kiểm tra provenance |
| Dùng `latest` cho template/image | Alias có thể trỏ tới nội dung mới | Ghi ID/version cụ thể |
| Template consumer dùng `$Latest` | Version được chọn có thể thay đổi | Pin version số đã review |
| User data tải package mới nhất | Máy tạo sau có thể khác máy trước | Pin package hoặc bake vào image |
| Rebuild image sau khi test mà không test lại | Bằng chứng không khớp artifact | Test đúng artifact cuối cùng |
| Xóa image cũ ngay sau rollout | Mất khả năng rollback | Giữ theo retention policy |
| Dùng cùng image ID cho mọi region | ID có thể không tồn tại ở region đích | Quản lý mapping theo region |
| Chỉ dựa vào tag `approved` | Tag có thể bị sửa | Kiểm tra owner, provenance và approval record |

## 26. Quy trình chọn và phát hành image/template

Một quy trình có thể áp dụng:

1. Xác định OS, architecture, region, boot mode, storage và workload requirements.
2. Chọn base image từ publisher đã được phê duyệt.
3. Build golden image từ recipe và dependency đã pin.
4. Quét bảo mật, tạo SBOM và chạy test trên artifact cuối cùng.
5. Ghi provenance và publish image bất biến.
6. Copy/share image tới region/account mục tiêu và ghi ID tương ứng.
7. Cập nhật Terraform input bằng image ID đã duyệt.
8. Tạo template version mới với tham số đã review.
9. Pin template version số trong consumer.
10. Tạo plan, đánh giá replacement/rollout và phê duyệt.
11. Apply theo chiến lược rollout có health check.
12. Ghi nhận image/template version, state và kết quả sau triển khai.
13. Giữ artifact trước đó theo chính sách rollback và retire khi hết hạn.

## 27. Checklist trước khi triển khai

- [ ] Đã xác định yêu cầu OS, architecture, boot mode và workload.
- [ ] Image owner/publisher và nguồn phát hành được xác minh.
- [ ] Image ID cụ thể được pin cho từng region/account.
- [ ] Không phụ thuộc `most_recent` hoặc alias động ngoài quy trình đã duyệt.
- [ ] Image có build ID, source revision và provenance.
- [ ] Có SBOM, vulnerability scan và test result cho đúng artifact.
- [ ] Snapshot encryption và KMS permissions đã được kiểm tra.
- [ ] Template source và version số đã được xác định.
- [ ] User data không tải dependency mutable hoặc không pin.
- [ ] Instance type tương thích với architecture và image.
- [ ] Plan replacement và tác động dữ liệu/downtime đã được review.
- [ ] Có capacity, health check và rollback strategy.
- [ ] Image cũ được giữ theo retention policy.
- [ ] Artifact, plan và evidence được bảo vệ.

## 28. Tự kiểm tra mức độ hiểu bài

1. Machine image và launch template khác nhau ở vai trò nào?
2. Vì sao `most_recent = true` có thể làm hai lần apply từ cùng commit tạo ra máy khác nhau?
3. Khi nào nên pin image ID thay vì dùng data source tìm image?
4. Vì sao AMI ID cần mapping theo region?
5. Golden image pipeline cần lưu những provenance metadata nào?
6. Provider lock file có khóa nội dung image không?
7. Vì sao template version động như `$Latest` làm giảm tính tái hiện?
8. User data có thể làm kết quả boot khác nhau dù image và template không đổi như thế nào?
9. Cần kiểm tra gì khi copy AMI mã hóa sang region/account khác?
10. Vì sao phải test đúng image artifact cuối cùng trước khi publish?
11. Những điều kiện nào cần đánh giá khi rollout image mới?
12. Bằng chứng nào giúp tái tạo một lần triển khai cụ thể?

Khi trả lời được các câu hỏi này, người học có thể lựa chọn image và template theo tiêu chí rõ ràng, quản lý artifact theo phiên bản bất biến, giảm phụ thuộc vào dữ liệu thay đổi theo thời gian và tái tạo môi trường Terraform với kết quả có thể giải thích, kiểm tra và rollback.
