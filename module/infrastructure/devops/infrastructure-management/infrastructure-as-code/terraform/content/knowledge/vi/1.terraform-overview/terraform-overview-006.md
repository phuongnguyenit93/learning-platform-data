# Phân biệt Terraform với công cụ quản lý cấu hình và điều phối triển khai

## Bối cảnh: ba lớp công việc trong quản lý hạ tầng

Trong thực hành quản lý hạ tầng bằng Terraform và HCL, cần phân biệt ba loại công việc thường xuất hiện cùng nhau: tạo và quản lý tài nguyên hạ tầng, cấu hình hệ điều hành hoặc phần mềm trên máy, và điều phối việc triển khai cũng như vận hành ứng dụng. Các công cụ ở ba nhóm này có thể tích hợp với nhau, nhưng chúng giải quyết những câu hỏi khác nhau.

Terraform là công cụ **Infrastructure as Code (IaC)**. Ta mô tả trạng thái mong muốn của hạ tầng bằng HCL, khai báo provider và resource, rồi dùng quy trình `plan` và `apply` để xem xét và thực hiện thay đổi. Terraform duy trì state để liên kết các resource trong cấu hình với những đối tượng thực tế do nhà cung cấp quản lý. Nhờ đó, thay đổi hạ tầng có thể được xem xét, lặp lại và đưa vào quy trình kiểm soát phiên bản.

Trong phạm vi module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, Terraform là trọng tâm để quản lý vòng đời hạ tầng: từ provider, resource và module đến đồ thị phụ thuộc, state, backend, khóa state, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD. Để dùng Terraform đúng chỗ, cần hiểu nó khác gì với công cụ quản lý cấu hình và công cụ điều phối triển khai.

## Terraform: khai báo và quản lý vòng đời tài nguyên hạ tầng

Terraform tập trung trả lời câu hỏi: **Những tài nguyên hạ tầng nào cần tồn tại, với thuộc tính nào và có quan hệ phụ thuộc ra sao?** Tài nguyên có thể là mạng ảo, subnet, firewall rule, máy ảo, bucket lưu trữ, cơ sở dữ liệu được quản lý, cụm Kubernetes, bản ghi DNS hoặc quyền truy cập trên một nền tảng.

Một cấu hình Terraform thường có các thành phần sau:

- **Provider** kết nối Terraform với API của một nền tảng, chẳng hạn nhà cung cấp đám mây, dịch vụ DNS hoặc một hệ thống khác.
- **Resource** mô tả một đối tượng mà provider có thể tạo, đọc, cập nhật hoặc xóa.
- **Module** gom các resource và đầu vào liên quan thành một đơn vị có thể tái sử dụng, ví dụ module mạng hoặc module cơ sở dữ liệu.
- **State** ghi nhận ánh xạ giữa địa chỉ resource trong cấu hình và đối tượng thực tế, cùng các thuộc tính Terraform cần để lập kế hoạch thay đổi.
- **Đồ thị phụ thuộc** thể hiện thứ tự mà Terraform cần tuân theo khi thực hiện các thao tác. Terraform suy ra phần lớn quan hệ từ các tham chiếu giữa resource; `depends_on` chỉ nên dùng khi có phụ thuộc thực tế mà tham chiếu không thể biểu đạt.

Ví dụ, một cấu hình nhỏ khai báo bucket lưu trữ trên AWS:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type = string
}

variable "bucket_name" {
  type = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Purpose = "centralized-logs"
  }
}
```

Địa chỉ `aws_s3_bucket.logs` là tên resource trong cấu hình. Provider AWS chuyển yêu cầu của Terraform thành thao tác qua API AWS. Khi một resource khác tham chiếu thuộc tính của bucket, Terraform có thể suy ra quan hệ phụ thuộc từ tham chiếu đó và sắp xếp thứ tự thực hiện phù hợp.

Quy trình làm việc phổ biến gồm:

1. `terraform init` khởi tạo thư mục làm việc, tải provider và chuẩn bị backend đã cấu hình.
2. `terraform fmt` chuẩn hóa định dạng HCL; có thể dùng `terraform fmt -check` trong CI để kiểm tra.
3. `terraform validate` kiểm tra cấu trúc và tính hợp lệ của cấu hình trong ngữ cảnh provider đã cài đặt.
4. `terraform plan` đối chiếu cấu hình với state và thông tin đọc được từ nền tảng, sau đó trình bày các thay đổi dự kiến.
5. `terraform apply` thực hiện kế hoạch thay đổi sau khi được phê duyệt theo quy trình của nhóm.

Trong môi trường tự động hóa, có thể lưu kế hoạch bằng `terraform plan -out=tfplan` rồi áp dụng chính kế hoạch đã được xem xét bằng `terraform apply tfplan`. Cách làm này giúp giảm rủi ro kế hoạch bị thay đổi giữa bước review và bước thực thi. Nhóm vẫn cần kiểm soát quyền chạy pipeline, thông tin xác thực và thời điểm áp dụng.

Terraform cũng hỗ trợ phát hiện **drift**: trạng thái thực tế của tài nguyên đã khác với cấu hình hoặc state do có thay đổi ngoài quy trình Terraform. Khi chạy plan, Terraform làm mới thông tin từ provider trong phạm vi thao tác của mình và chỉ ra thay đổi cần xử lý. Nhóm cần xác định thay đổi ngoài luồng là chủ ý hay sự cố, sau đó cập nhật cấu hình hoặc đưa tài nguyên về trạng thái mong muốn qua một kế hoạch được xem xét.

State là dữ liệu vận hành quan trọng. Nó có thể chứa giá trị nhạy cảm, vì vậy cần bảo vệ quyền truy cập, mã hóa khi lưu trữ và truyền tải, cũng như có cơ chế sao lưu hoặc phiên bản hóa phù hợp. Với nhóm nhiều người hoặc pipeline dùng chung, nên dùng remote backend có hỗ trợ khóa state để tránh nhiều tiến trình cùng ghi state. Khả năng khóa phụ thuộc backend được chọn; không nên giả định mọi backend đều có cùng cơ chế. Không đưa state hoặc thông tin bí mật vào kho mã nguồn công khai.

## Công cụ quản lý cấu hình: chuẩn hóa trạng thái bên trong máy

Công cụ quản lý cấu hình (configuration management) tập trung trả lời câu hỏi: **Một máy hoặc môi trường đã cài đúng phần mềm, thiết lập và chính sách cần thiết chưa?** Công việc thường bao gồm cài gói, tạo người dùng, quản lý file cấu hình, thiết lập dịch vụ, áp dụng bản vá và bảo đảm một nhóm máy có cấu hình nhất quán.

Các công cụ thường gặp gồm Ansible, Puppet, Chef và Salt. Tùy công cụ, cách mô tả có thể thiên về tác vụ, trạng thái khai báo hoặc mô hình kết hợp. Điểm chung là chúng quản lý cấu hình bên trong máy hoặc trên các node được quản lý. Chúng thường được dùng sau khi máy ảo hoặc máy chủ đã được tạo, nhưng cũng có thể hỗ trợ một số thao tác cấp phát tài nguyên thông qua module hay plugin.

Ví dụ, sau khi Terraform tạo một máy ảo Linux, Ansible có thể:

- cài Nginx và các gói hệ thống cần thiết;
- tạo tài khoản dịch vụ và phân quyền thư mục;
- triển khai file cấu hình Nginx từ template;
- bật dịch vụ và xác minh dịch vụ đang chạy.

Đây là phần việc khác với việc tạo máy ảo, subnet hay security group. Terraform quản lý vòng đời của các tài nguyên đó qua API của nền tảng; Ansible quản lý trạng thái phần mềm và hệ điều hành trên máy, thường thông qua SSH hoặc cơ chế kết nối tương ứng.

Ranh giới không tuyệt đối. Ansible có thể gọi API để tạo máy ảo hoặc điều phối nhiều bước tự động hóa; Terraform cũng có provider quản lý một số cấu hình ở tầng nền tảng. Tuy nhiên, dùng Terraform để chạy hàng loạt lệnh cài đặt bên trong máy thường làm cấu hình khó dự đoán và khó quản lý hơn. Provisioner của Terraform có phạm vi sử dụng hạn chế; với khởi tạo máy mới, nên cân nhắc image đã chuẩn bị, cloud-init hoặc một công cụ quản lý cấu hình chuyên dụng.

## Công cụ điều phối triển khai: phối hợp các bước và trạng thái chạy ứng dụng

Công cụ điều phối triển khai (deployment orchestration) trả lời câu hỏi: **Các thành phần cần được triển khai theo trình tự nào, chạy ở đâu, mở rộng ra sao và làm thế nào để duy trì dịch vụ khi có thay đổi?** Tùy tầng hệ thống, công việc này có thể do pipeline CI/CD, nền tảng điều phối container hoặc công cụ GitOps đảm nhiệm.

Một số ví dụ tiêu biểu:

- **Pipeline CI/CD** như GitHub Actions hoặc GitLab CI phối hợp các bước kiểm thử, đóng gói, phê duyệt và triển khai. Pipeline có thể chạy Terraform để thay đổi hạ tầng, sau đó gọi quy trình phát hành ứng dụng.
- **Kubernetes** điều phối workload container tại thời gian chạy: lập lịch Pod lên node, duy trì số bản sao mong muốn, khởi động lại workload theo chính sách và hỗ trợ cập nhật ứng dụng.
- **Helm** đóng gói và cấu hình các manifest Kubernetes để triển khai ứng dụng theo phiên bản.
- **Argo CD** hỗ trợ GitOps bằng cách theo dõi trạng thái khai báo trong Git và đồng bộ tài nguyên Kubernetes về trạng thái đó.

Terraform có thể tạo cụm Kubernetes, node pool, mạng, quyền truy cập và một số tài nguyên Kubernetes thông qua provider. Tuy vậy, việc giữ ứng dụng có đủ số Pod, thay thế Pod lỗi hay phân phối lưu lượng là trách nhiệm của Kubernetes ở thời gian chạy. Đồ thị phụ thuộc của Terraform chỉ điều phối thứ tự các thao tác trong một lần thực thi kế hoạch; nó không thay thế bộ điều khiển liên tục của Kubernetes hoặc quy trình phát hành ứng dụng.

## So sánh theo mục tiêu và phạm vi quản lý

| Tiêu chí | Terraform | Quản lý cấu hình | Điều phối triển khai |
|---|---|---|---|
| Câu hỏi chính | Tài nguyên hạ tầng nào cần tồn tại và có thuộc tính gì? | Máy cần cài đặt và cấu hình những gì? | Các thành phần được phát hành, chạy và phối hợp như thế nào? |
| Đối tượng thường quản lý | Mạng, máy ảo, quyền, lưu trữ, cơ sở dữ liệu, cụm nền tảng | Gói phần mềm, file, tài khoản, dịch vụ, thiết lập hệ điều hành | Pipeline, workload, Pod, bản phát hành, rollout, trạng thái ứng dụng |
| Cách tương tác phổ biến | Provider gọi API của nền tảng | Agent, SSH, WinRM hoặc API của node | API điều khiển, pipeline, bộ điều khiển liên tục hoặc GitOps |
| Trạng thái được quan tâm | State Terraform và trạng thái tài nguyên từ provider | Cấu hình thực tế trên từng máy hoặc node | Trạng thái triển khai, trạng thái workload và tiến trình phát hành |
| Ví dụ công cụ | Terraform | Ansible, Puppet, Chef, Salt | Kubernetes, Helm, Argo CD, GitHub Actions, GitLab CI |
| Kết quả điển hình | Hạ tầng được tạo hoặc cập nhật theo kế hoạch | Máy có cấu hình phần mềm nhất quán | Ứng dụng được phát hành và duy trì theo chính sách vận hành |

Bảng trên mô tả trọng tâm thường gặp, không phải giới hạn tuyệt đối của từng sản phẩm. Một công cụ có thể đảm nhiệm nhiều vai trò. Chẳng hạn, Ansible vừa quản lý cấu hình vừa có thể điều phối chuỗi tác vụ; pipeline CI/CD có thể gọi cả Terraform lẫn Ansible; Terraform có thể quản lý tài nguyên trên nhiều nền tảng thông qua provider. Khi chọn công cụ, hãy xét đối tượng cần quản lý, vòng đời của đối tượng và nơi nhóm muốn đặt nguồn trạng thái chuẩn.

## Ví dụ phối hợp trong một quy trình triển khai

Giả sử nhóm cần triển khai một dịch vụ web trên Kubernetes chạy trong đám mây. Có thể chia trách nhiệm như sau:

1. **Terraform tạo nền tảng:** khai báo mạng, subnet, quyền truy cập, cụm Kubernetes và node pool. Cấu hình được review qua `plan`, áp dụng có kiểm soát, state lưu trong remote backend phù hợp.
2. **Công cụ quản lý cấu hình chuẩn bị máy khi cần:** nếu nhóm có máy ảo tự quản lý bên ngoài node pool, Ansible có thể cài gói, cấu hình hệ điều hành, thiết lập giám sát và bảo đảm dịch vụ nền tảng hoạt động. Với máy hoặc image mới, cloud-init hay quy trình tạo image cũng có thể đảm nhiệm phần khởi tạo.
3. **Pipeline xây dựng và kiểm thử ứng dụng:** pipeline chạy unit test, kiểm tra bảo mật, tạo image container và đẩy image lên registry.
4. **Công cụ triển khai cập nhật workload:** Helm hoặc Argo CD cập nhật manifest; Kubernetes lập lịch Pod, duy trì số bản sao và thực hiện rollout theo cấu hình.
5. **Theo dõi và xử lý thay đổi:** nhóm quan sát tình trạng ứng dụng, kiểm tra drift của hạ tầng bằng Terraform plan và quản lý mỗi thay đổi qua đúng quy trình sở hữu của nó.

Trong quy trình này, Terraform tạo và thay đổi nền tảng để ứng dụng có nơi chạy. Công cụ quản lý cấu hình chuẩn hóa các máy thuộc phạm vi của nó. Pipeline và nền tảng điều phối triển khai đưa phiên bản ứng dụng đến môi trường chạy và duy trì workload. Các bước liên kết với nhau, nhưng mỗi bước có đối tượng và trạng thái cần kiểm soát riêng.

## Chọn công cụ theo loại thay đổi

Khi nhận một yêu cầu thay đổi, có thể bắt đầu bằng cách xác định đối tượng trực tiếp bị thay đổi:

- Nếu cần thêm subnet, điều chỉnh rule mạng, tạo bucket hoặc thay đổi cấu hình cụm nền tảng, hãy xem xét Terraform và provider tương ứng.
- Nếu cần cài thêm gói, thay file cấu hình, tạo tài khoản hoặc sửa dịch vụ trên máy chủ, hãy xem xét công cụ quản lý cấu hình.
- Nếu cần phát hành phiên bản ứng dụng, tăng số bản sao, cập nhật workload, kiểm soát rollout hoặc phối hợp kiểm thử và phê duyệt, hãy xem xét pipeline CI/CD và nền tảng điều phối triển khai phù hợp.
- Nếu một yêu cầu đi qua nhiều lớp, hãy tách thành các thay đổi có chủ sở hữu và nguồn trạng thái rõ ràng, sau đó kết nối chúng bằng pipeline hoặc giao diện tự động hóa.

Ví dụ, yêu cầu “tăng khả năng chịu tải của dịch vụ” có thể bao gồm tăng kích thước node hoặc bổ sung node pool (thay đổi hạ tầng qua Terraform), điều chỉnh tham số hệ điều hành trên máy tự quản lý (quản lý cấu hình), và tăng số bản sao ứng dụng (điều phối workload qua Kubernetes). Cần xác định đúng lớp cho từng thay đổi để tránh hai công cụ cùng cố gắng quản lý một thuộc tính hoặc làm cho trạng thái thực tế khó giải thích.

## Những nhầm lẫn thường gặp

**Coi Terraform là công cụ cài đặt và cấu hình mọi thứ.** Terraform có thể khởi chạy lệnh thông qua một số cơ chế, nhưng mục tiêu chính của nó là quản lý tài nguyên qua provider và state. Các tác vụ cấu hình bên trong máy thường phù hợp hơn với cloud-init, image dựng sẵn hoặc công cụ quản lý cấu hình.

**Coi `depends_on` là bộ điều phối toàn bộ triển khai.** `depends_on` bổ sung quan hệ phụ thuộc giữa các resource trong đồ thị Terraform. Nó không quản lý sức khỏe ứng dụng, chờ rollout ổn định, tự phục hồi workload hay điều phối quy trình phát hành nhiều giai đoạn.

**Dùng Terraform để quản lý từng thay đổi ngắn hạn của workload.** Những đối tượng có vòng đời động như Pod thường do Kubernetes quản lý. Terraform phù hợp hơn với nền tảng và tài nguyên có vòng đời hạ tầng; nếu dùng provider để quản lý tài nguyên Kubernetes, cần phân định rõ phần nào do Terraform sở hữu và phần nào do công cụ GitOps hoặc bộ điều khiển ứng dụng sở hữu.

**Cho rằng chạy `apply` là hoàn tất triển khai ứng dụng.** `apply` hoàn tất các thay đổi trong kế hoạch Terraform khi thao tác thành công. Điều đó không tự chứng minh ứng dụng đã khởi động đúng, đáp ứng kiểm tra sức khỏe hoặc phục vụ lưu lượng. Các kiểm tra sau triển khai cần thuộc quy trình CI/CD và hệ thống quan sát phù hợp.

**Bỏ qua state và thay đổi ngoài luồng.** Khi nhiều người cùng thao tác hoặc có người chỉnh sửa tài nguyên trực tiếp trên giao diện nhà cung cấp, state và thực tế có thể lệch nhau. Remote backend, khóa state, quyền truy cập phù hợp và kiểm tra plan giúp giảm xung đột; drift cần được điều tra và xử lý có chủ đích.

## Kết luận

Terraform quản lý vòng đời tài nguyên hạ tầng bằng cấu hình HCL, provider, resource, module và state. Công cụ quản lý cấu hình chuẩn hóa phần mềm và thiết lập bên trong máy. Công cụ điều phối triển khai phối hợp việc phát hành và duy trì ứng dụng ở thời gian chạy. Hiểu rõ đối tượng và trạng thái của từng lớp giúp nhóm thiết kế quy trình IaC và CI/CD có thể kiểm tra, kiểm soát thay đổi, phát hiện drift và vận hành nhất quán.
