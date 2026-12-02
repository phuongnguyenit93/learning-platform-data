# Tránh phụ thuộc ẩn vào thời gian, máy chạy hoặc dữ liệu ngoài

Một cấu hình Infrastructure as Code (IaC) có thể được lưu trong Git và dùng lại ở nhiều môi trường. Tuy nhiên, cùng một mã nguồn chưa chắc tạo ra cùng một kế hoạch thay đổi nếu kết quả còn phụ thuộc vào thời điểm chạy, máy thực thi hoặc dữ liệu lấy từ hệ thống bên ngoài. Một lần chạy trên máy cá nhân có thể chọn phiên bản image mới nhất; pipeline chạy vào ngày khác có thể nhận một giá trị khác; một script cục bộ có thể hoạt động trên Windows nhưng thất bại trên runner Linux.

Những yếu tố này là **phụ thuộc ẩn** khi chúng ảnh hưởng đến kết quả nhưng không được khai báo rõ ràng trong đầu vào, phiên bản hoặc hợp đồng của cấu hình. Chúng làm cho việc tái tạo môi trường khó dự đoán, khiến kế hoạch thay đổi khác nhau giữa các lần chạy và làm tăng rủi ro khi triển khai.

Trong module DEVOPS_IAC_FUNDAMENTALS, mục tiêu là mô tả trạng thái hạ tầng mong muốn, quản lý phụ thuộc và state, rồi phát hiện sai lệch cấu hình để tái tạo môi trường nhất quán. Muốn đạt mục tiêu đó, mã IaC cần làm rõ những giá trị nào được phép thay đổi, giá trị nào phải được cố định và môi trường thực thi nào được xem là chuẩn.

## Tính xác định và khả năng tái lập

Một quy trình IaC có tính xác định khi cùng một mã, cùng phiên bản công cụ và cùng bộ đầu vào được kiểm soát sẽ tạo ra kết quả có thể dự đoán. Khả năng tái lập là khả năng chạy lại quy trình trong một môi trường được chuẩn bị tương đương và thu được kết quả phù hợp với mục tiêu đã định.

Hai khái niệm liên quan nhưng không hoàn toàn giống nhau:

- **Tính xác định (determinism):** một bộ đầu vào đã xác định dẫn đến cùng kết quả theo quy tắc của công cụ.
- **Tính tái lập (reproducibility):** nhóm có thể dựng lại kết quả trong một lần chạy khác bằng cách tái tạo mã, công cụ, đầu vào và những điều kiện phụ thuộc cần thiết.
- **Tính hội tụ (convergence):** khi hạ tầng lệch khỏi trạng thái khai báo, lần chạy tiếp theo có thể đưa nó trở lại trạng thái mong muốn.
- **Tính lặp an toàn (idempotency):** chạy lại cùng thao tác với cùng điều kiện không tạo thêm thay đổi ngoài dự kiến sau khi trạng thái đã đạt mục tiêu.

Ví dụ, một cấu hình khai báo máy ảo có kích thước cố định và một image ID cụ thể thường dễ dự đoán hơn cấu hình luôn tìm image mới nhất. Cấu hình thứ hai có thể hợp lệ nếu nhóm chủ động muốn cập nhật theo image mới, nhưng khi đó việc cập nhật phải được coi là đầu vào thay đổi có kiểm soát, có review và có lịch sử.

Một cấu hình có thể không hoàn toàn cố định mà vẫn tái lập được nếu các giá trị biến động được truyền vào một cách tường minh. Chẳng hạn, thời điểm bắt đầu bảo trì hoặc phiên bản image có thể thay đổi theo từng lần phát hành; điều quan trọng là giá trị đã chọn được ghi nhận, kiểm tra và gắn với lần triển khai tương ứng.

## Ba nguồn phụ thuộc ẩn thường gặp

| Nguồn phụ thuộc | Ví dụ | Hệ quả khi không kiểm soát |
|---|---|---|
| Thời gian | `timestamp()`, ngày hiện tại, múi giờ máy chạy, lịch hết hạn | Plan thay đổi giữa các lần chạy; tài nguyên bị thay thế liên tục hoặc lịch triển khai khác nhau |
| Máy thực thi | Hệ điều hành, shell, đường dẫn, thư mục hiện hành, biến môi trường, phiên bản CLI | Máy cá nhân và CI tạo kết quả khác nhau; script không chạy được trên runner khác |
| Dữ liệu bên ngoài | Image `latest`, nhánh Git thay đổi, API động, DNS, tệp tải từ URL, secret xoay vòng | Cùng mã nhưng nhận dữ liệu khác; phụ thuộc có thể mất, đổi hoặc không truy cập được |

Các nguồn này thường kết hợp với nhau. Ví dụ, một script chạy trên máy cá nhân lấy ngày hiện tại theo múi giờ cục bộ, gọi API công cộng và ghi kết quả vào cấu hình. Kết quả khi chạy trên runner khác có thể khác vì thời gian, mạng, quyền truy cập và phản hồi API đều thay đổi.

## Tránh phụ thuộc ngầm vào thời gian

Thời gian là dữ liệu biến động tự nhiên. Các hàm đọc thời điểm hiện tại, ngày hiện tại hoặc thời gian hết hạn có thể làm cho cấu hình tạo ra giá trị khác nhau ở mỗi lần chạy. Điều này phù hợp với một số yêu cầu nghiệp vụ, nhưng cần phân biệt giá trị thời gian là một đầu vào có chủ đích hay chỉ là thông tin được lấy ngẫu nhiên tại thời điểm thực thi.

### Không dùng thời điểm hiện tại làm giá trị thay đổi tài nguyên ở mọi lần plan

Ví dụ sau tạo ra một giá trị mới mỗi lần Terraform đánh giá biểu thức:

```hcl
resource "terraform_data" "deployment_marker" {
  triggers_replace = [timestamp()]
}
```

`timestamp()` trả về thời điểm hiện tại. Vì giá trị này thay đổi giữa các lần chạy, Terraform sẽ thấy điều kiện thay thế thay đổi và có thể đề xuất thay thế tài nguyên ở mỗi lần plan. Nếu mục đích chỉ là ghi nhận thời điểm triển khai, cách này khiến plan luôn có thay đổi và làm mất ý nghĩa của việc phát hiện thay đổi thực sự.

Hãy truyền một mã phát hành hoặc giá trị thời gian đã được quyết định trước thành đầu vào:

```hcl
variable "deployment_revision" {
  description = "Mã phát hành được pipeline lựa chọn"
  type        = string
}

resource "terraform_data" "deployment_marker" {
  input            = var.deployment_revision
  triggers_replace = [var.deployment_revision]
}
```

Pipeline chỉ cập nhật `deployment_revision` khi có một bản phát hành mới. Giá trị này được ghi trong biến đầu vào hoặc metadata của lần chạy, nên người review có thể biết thay đổi nào làm tài nguyên được thay thế.

Nếu cần lưu dấu thời gian, hãy tạo dấu thời gian tại bước phát hành và truyền nó như một đầu vào đã ghi nhận. Không nên để mỗi lần plan tự sinh thời điểm mới nếu thời điểm đó không phải điều kiện thay đổi hạ tầng.

### Quy định múi giờ và thời điểm một cách tường minh

Không nên dựa vào múi giờ mặc định của máy chạy để xác định cửa sổ bảo trì, ngày hết hạn hoặc tên tài nguyên. Một pipeline chạy trong container UTC và máy cá nhân dùng múi giờ Việt Nam có thể tính ra ngày hoặc giờ khác nhau gần thời điểm chuyển ngày.

Với lịch vận hành, hãy khai báo rõ:

- Mốc thời gian theo chuẩn thống nhất, thường là UTC hoặc một giá trị có offset rõ ràng.
- Múi giờ theo tên IANA nếu yêu cầu nghiệp vụ gắn với giờ địa phương, ví dụ `Asia/Ho_Chi_Minh`.
- Quy tắc xử lý khi giờ mùa hè được áp dụng ở khu vực liên quan.
- Thời hạn hiệu lực và hành động cần thực hiện khi thời hạn đến.

Thời gian là đầu vào hợp lệ khi nó thực sự điều khiển lịch hoặc vòng đời tài nguyên. Khi đó, hãy lưu và review giá trị đã chọn như các đầu vào khác.

### Dùng giá trị ngẫu nhiên có vòng đời rõ ràng

Một số tài nguyên cần hậu tố ngẫu nhiên để tránh trùng tên. Tránh gọi một script tự tạo chuỗi ngẫu nhiên mới mỗi lần plan. Với Terraform, có thể dùng resource sinh giá trị ngẫu nhiên và để state lưu kết quả; chỉ thay đổi giá trị khi các điều kiện `keepers` được thay đổi có chủ đích.

Ví dụ:

```hcl
resource "random_id" "bucket_suffix" {
  byte_length = 4

  keepers = {
    environment = var.environment
    purpose     = "application-artifacts"
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "${var.name_prefix}-${random_id.bucket_suffix.hex}"
}
```

Giá trị ngẫu nhiên được ghi trong state và giữ ổn định khi các giá trị `keepers` không đổi. Nếu cần tạo lại tên, hãy thay đổi đầu vào có chủ đích và review kế hoạch thay thế. Cần bảo vệ state vì nó có thể chứa định danh và thuộc tính nhạy cảm của tài nguyên.

## Tránh phụ thuộc vào máy thực thi

Máy chạy IaC có thể là máy cá nhân, máy ảo CI, container runner hoặc một runner tự quản lý trong mạng nội bộ. Mỗi môi trường có thể khác về hệ điều hành, kiến trúc CPU, shell, đường dẫn, thư mục làm việc, biến môi trường, chứng thư, proxy, phiên bản CLI và thông tin xác thực.

Nếu cấu hình vô tình dùng những khác biệt này làm đầu vào, cùng mã nguồn có thể tạo ra kết quả khác nhau hoặc chỉ chạy được trên một máy cụ thể.

### Làm rõ đường dẫn và thư mục làm việc

Trong Terraform, `path.cwd` tham chiếu thư mục làm việc hiện tại của tiến trình; giá trị này phụ thuộc vào nơi người dùng hoặc pipeline gọi lệnh. `path.module` tham chiếu thư mục của module hiện tại và thường phù hợp hơn khi đọc tệp đi kèm module. `path.root` tham chiếu thư mục của root module.

Ví dụ phụ thuộc vào thư mục gọi lệnh:

```hcl
locals {
  config = file("${path.cwd}/config/production.json")
}
```

Nếu người dùng chạy Terraform từ một thư mục khác, đường dẫn có thể không còn tồn tại hoặc trỏ tới một tệp khác. Khi tệp thuộc về module, có thể dùng:

```hcl
locals {
  config = file("${path.module}/files/production.json")
}
```

Tệp cấu hình cần được lưu cùng module và quản lý phiên bản. Với tệp do pipeline tạo, hãy đưa đường dẫn hoặc nội dung vào qua giao diện đầu vào đã định nghĩa, kiểm tra sự tồn tại và ghi nhận nguồn tạo tệp.

Không nên giả định rằng `path.module` là một đường dẫn tuyệt đối giống nhau trên mọi máy. Mục tiêu là tham chiếu tới nội dung thuộc module theo cách ổn định, không đưa đường dẫn của máy cá nhân vào cấu hình tài nguyên.

### Hạn chế script phụ thuộc shell và phần mềm cài trên máy

Các provisioner như `local-exec` chạy lệnh trên máy thực thi Terraform. Lệnh có thể phụ thuộc PowerShell, Bash, `curl`, Python, một CLI riêng, biến môi trường hoặc quyền của tài khoản hiện tại.

Ví dụ sau phụ thuộc vào lệnh `bash` và `kubectl` có sẵn trên máy:

```hcl
resource "terraform_data" "configure_cluster" {
  provisioner "local-exec" {
    command = "bash scripts/configure-cluster.sh"
  }
}
```

Nếu phải dùng script, cần quản lý script cùng mã nguồn, xác định shell và phiên bản runtime, khóa dependency, kiểm tra quyền thực thi và bảo đảm script có thể chạy lại an toàn. Script nên nhận tham số rõ ràng, trả mã lỗi đáng tin cậy và không phụ thuộc vào file cấu hình riêng chỉ tồn tại trên một máy.

Với thao tác có provider hoặc API chuyên dụng, ưu tiên resource/data source tương ứng. Provisioner thường khó mô hình hóa trạng thái, phụ thuộc và phục hồi hơn tài nguyên khai báo. Tránh dùng `local-exec` như một cách che giấu các thay đổi hạ tầng nằm ngoài state.

### Khóa phiên bản công cụ và môi trường thực thi

Một runner có thể tự động cài phiên bản Terraform mới nhất hoặc provider mới nhất. Khi hành vi hoặc schema thay đổi, cùng cấu hình có thể tạo plan khác. Hãy quản lý phiên bản công cụ như một phần của đầu vào triển khai.

Các biện pháp thực tế:

- Khai báo phiên bản Terraform/OpenTofu mà dự án hỗ trợ trong `required_version`.
- Khai báo constraint cho provider trong `required_providers` và commit lock file `.terraform.lock.hcl`.
- Chọn phiên bản module cụ thể hoặc một revision Git bất biến; tránh tham chiếu nhánh có thể thay đổi như `main` cho triển khai cần tái lập.
- Dùng image runner hoặc container toolchain đã khóa phiên bản CLI, shell và các tiện ích cần thiết.
- Cấu hình rõ region, project, subscription, account và endpoint trong provider hoặc biến đầu vào; không dựa vào giá trị mặc định ngầm của CLI.
- Chuẩn hóa locale, encoding, timezone và biến môi trường có ảnh hưởng tới kết quả.
- Ghi nhận phiên bản công cụ và image runner trong log pipeline để truy vết.

Ví dụ khai báo provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Constraint cho phép dự án chọn các phiên bản tương thích trong phạm vi đã định; lock file ghi lại phiên bản cụ thể và checksum được chọn để các lần khởi tạo sau dùng nhất quán. Trong CI, có thể chạy `terraform init -lockfile=readonly` để báo lỗi nếu lock file cần thay đổi thay vì tự cập nhật nó ngoài quy trình review.

### Quản lý thông tin xác thực tường minh

Thông tin xác thực thường đến từ biến môi trường, profile CLI, danh tính máy hoặc secret manager. Đây là phụ thuộc cần thiết nhưng phải được quản lý rõ ràng.

- Ưu tiên workload identity, role hoặc thông tin xác thực ngắn hạn thay cho khóa dài hạn.
- Tách danh tính và quyền theo môi trường, pipeline và phạm vi tài nguyên.
- Tránh phụ thuộc vào profile mặc định của người chạy; cấu hình danh tính triển khai rõ trong runner.
- Không ghi token hoặc mật khẩu vào mã, tệp biến được commit, log hoặc đầu ra lệnh.
- Không giả định đánh dấu `sensitive` sẽ loại bỏ bí mật khỏi state. State và file plan cần được bảo vệ bằng quyền truy cập, mã hóa và chính sách lưu giữ phù hợp.

## Kiểm soát dữ liệu lấy từ bên ngoài

IaC thường đọc dữ liệu từ cloud API, hệ thống DNS, Git, registry, secret manager, dịch vụ CMDB hoặc các endpoint HTTP. Data source giúp kết nối với những hệ thống này, nhưng dữ liệu có thể thay đổi độc lập với mã nguồn.

Một số ví dụ:

- Tìm image theo tên `latest` hoặc bộ lọc `most_recent`.
- Tải một tệp cấu hình từ URL không có phiên bản hoặc checksum.
- Lấy module từ nhánh Git đang phát triển.
- Truy vấn API trả về danh sách máy chủ hoặc dải IP thay đổi theo thời gian.
- Tra cứu DNS để lấy địa chỉ IP hiện tại rồi ghi trực tiếp địa chỉ đó vào firewall.
- Đọc secret có cơ chế tự xoay vòng rồi lưu giá trị vào state.

Những dữ liệu này không nhất thiết phải bị loại bỏ. Cần quyết định dữ liệu nào phải ổn định cho một lần triển khai, dữ liệu nào được phép động và cách xác minh tính hợp lệ của nó.

### Tránh tham chiếu phiên bản có thể thay đổi

Ví dụ chọn AMI mới nhất theo tên:

```hcl
data "aws_ami" "application" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["amzn2-ami-hvm-*-x86_64-gp2"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.application.id
  instance_type = var.instance_type
}
```

Khi nhà cung cấp phát hành image mới khớp bộ lọc, lần plan tiếp theo có thể đề xuất thay image của máy ảo. Điều đó có thể là hành vi mong muốn trong quy trình cập nhật image, nhưng không nên xảy ra ngoài dự kiến.

Với môi trường cần tái lập, hãy truyền image ID đã được kiểm thử và phê duyệt:

```hcl
variable "application_ami_id" {
  description = "AMI đã được kiểm thử và phê duyệt cho môi trường này"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.application_ami_id
  instance_type = var.instance_type
}
```

Pipeline cập nhật `application_ami_id` trong một thay đổi có review sau khi image mới đã qua kiểm thử. Cách này tạo mối liên hệ rõ giữa mã nguồn, image được chọn và lần triển khai.

Với container, nên tham chiếu image bằng digest thay vì chỉ dùng tag có thể ghi đè. Với module Git, chọn phiên bản hoặc commit cụ thể. Với tệp tải về, kiểm tra checksum hoặc chữ ký. Với package, dùng lock file và kho artifact có kiểm soát.

### Xác định hợp đồng với API bên ngoài

Nếu cần lấy dữ liệu động từ API, hãy ghi rõ:

- Endpoint và phiên bản API được hỗ trợ.
- Cấu trúc dữ liệu đầu vào/đầu ra và kiểu dữ liệu mong đợi.
- Cách xác thực và quyền tối thiểu.
- Timeout, retry, giới hạn tốc độ và hành vi khi API không khả dụng.
- Quy tắc kiểm tra dữ liệu thiếu, sai kiểu hoặc nằm ngoài phạm vi hợp lệ.
- Thời điểm dữ liệu được đọc và liệu giá trị đã đọc có cần được cố định cho lần apply hay không.

Không nên coi một phản hồi API thành công là dữ liệu đáng tin cậy tuyệt đối. Cần kiểm tra schema và các ràng buộc nghiệp vụ trước khi dùng kết quả để tạo hoặc xóa tài nguyên. Khi API không trả về dữ liệu hợp lệ, quy trình nên dừng rõ ràng thay vì âm thầm dùng giá trị mặc định nguy hiểm.

### Phân biệt dữ liệu động với dữ liệu cần tái lập

Một số dữ liệu cần cập nhật thường xuyên như danh sách IP cho phép, chứng thư, thông tin tài khoản hoặc trạng thái quota. Hãy phân loại theo mục đích:

| Loại dữ liệu | Cách quản lý phù hợp |
|---|---|
| Phiên bản phần mềm/image dùng cho một lần phát hành | Ghim version, ID hoặc digest; cập nhật qua pull request |
| Cấu hình môi trường như region, CIDR, kích thước máy | Truyền qua biến có kiểu, kiểm tra validation và lưu theo môi trường |
| Dữ liệu tham chiếu thay đổi nhưng cần kiểm toán | Lưu snapshot hoặc phiên bản dữ liệu đã chọn, ghi nguồn và thời điểm truy vấn |
| Dữ liệu phải luôn mới như secret hoặc endpoint dịch vụ | Truy xuất qua cơ chế runtime có quyền kiểm soát; tránh sao chép giá trị nhạy cảm vào state nếu không cần |
| Dữ liệu không quan trọng cho việc tạo tài nguyên | Chỉ dùng cho quan sát hoặc báo cáo, không để nó quyết định thay đổi hạ tầng |

Đối với secret xoay vòng, hãy cân nhắc để ứng dụng hoặc workload lấy secret trực tiếp từ secret manager lúc chạy. Nếu Terraform đọc secret rồi truyền vào thuộc tính tài nguyên, giá trị có thể xuất hiện trong state hoặc plan dù đầu ra CLI được đánh dấu nhạy cảm. Khi cần tạo hoặc thay đổi quyền truy cập secret, IaC có thể quản lý policy và tham chiếu, còn dữ liệu bí mật được quản lý trong hệ thống chuyên dụng.

## Khai báo phụ thuộc rõ ràng

Một nguồn phụ thuộc ẩn thường xuất hiện khi cấu hình dùng một giá trị mà không thể hiện rõ nguồn tạo ra nó. Ví dụ, script giả định mạng đã được tạo trước, nhưng mã không có tham chiếu giữa hai tài nguyên; một lệnh chạy thành công chỉ vì người vận hành đã đăng nhập đúng tài khoản; hoặc module đọc một tệp từ thư mục hiện hành mà không khai báo trong giao diện đầu vào.

Hãy làm rõ phụ thuộc qua các cơ chế phù hợp:

- Dùng tham chiếu trực tiếp giữa resource để công cụ suy ra thứ tự và quan hệ dữ liệu.
- Dùng output có tên và kiểu rõ ràng để chia sẻ giá trị giữa module hoặc stack.
- Dùng data source cho tài nguyên do hệ thống khác sở hữu, kèm điều kiện kiểm tra dữ liệu trả về.
- Dùng `depends_on` khi có phụ thuộc thực sự nhưng không được biểu diễn bằng tham chiếu thuộc tính; không dùng nó để che giấu một quy trình thủ công chưa được mô hình hóa.
- Truyền các giá trị môi trường qua biến đầu vào, có kiểu và validation.
- Ghi rõ phiên bản provider, module và artifact bên ngoài.

Ví dụ, tham chiếu ID của mạng trong tài nguyên subnet giúp Terraform biết subnet phụ thuộc vào mạng:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id            = aws_vpc.application.id
  cidr_block        = var.subnet_cidr
  availability_zone = var.availability_zone
}
```

Quan hệ `aws_vpc.application.id` thể hiện phụ thuộc dữ liệu và thứ tự tạo. Không cần dựa vào việc người vận hành chạy lệnh tạo VPC trước bằng tay.

Nếu hai stack có state riêng, cần trao đổi đầu ra qua giao diện có kiểm soát, chẳng hạn output đã công bố, registry cấu hình hoặc API nội bộ. Tránh đọc trực tiếp tệp state của stack khác nếu không có hợp đồng ổn định, vì cấu trúc nội bộ state không phải giao diện tích hợp tốt.

## State, plan và apply trong quy trình tái lập

State giúp công cụ IaC ánh xạ khai báo trong mã với tài nguyên đã được quản lý. State không tự loại bỏ phụ thuộc ẩn; nếu mã dùng giá trị thay đổi theo thời gian hoặc dữ liệu bên ngoài, plan vẫn có thể khác giữa các lần chạy.

Để giữ mối liên hệ giữa thay đổi đã review và thay đổi được áp dụng, pipeline nên tạo plan từ một phiên bản mã và bộ đầu vào cụ thể, lưu plan như artifact được bảo vệ, rồi áp dụng chính plan đó sau khi được phê duyệt.

Ví dụ quy trình Terraform:

```bash
terraform init -lockfile=readonly
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
```

Các lệnh này minh họa luồng cơ bản. Pipeline thực tế cần phân tách job plan và apply, kiểm soát quyền phê duyệt, lưu plan artifact an toàn và bảo đảm apply dùng đúng artifact đã review. Plan file có thể chứa dữ liệu nhạy cảm hoặc thông tin hạ tầng, vì vậy phải giới hạn quyền tải xuống và thời gian lưu.

Plan đã lưu cũng có thể không còn phù hợp nếu state hoặc điều kiện bên ngoài thay đổi trước khi apply. Khi Terraform từ chối một plan đã lỗi thời hoặc dữ liệu đầu vào không còn hợp lệ, cần tạo plan mới và review lại. Không nên bỏ qua cảnh báo để cố áp dụng một kế hoạch cũ.

Trong môi trường nhiều người làm việc, backend state cần kiểm soát truy cập và locking nếu được hỗ trợ. Locking ngăn nhiều tiến trình cùng cập nhật một state tại một thời điểm; nó không thay thế việc phân quyền hoặc phối hợp các thay đổi xuyên nhiều state. Cần sao lưu state và kiểm soát quy trình phục hồi.

## Tổ chức pipeline và runner nhất quán

Runner là một phần của môi trường thực thi và cần được quản lý như một phụ thuộc của quy trình IaC. Một pipeline tái lập nên xác định rõ:

1. Image hoặc máy runner, hệ điều hành và kiến trúc CPU.
2. Phiên bản Terraform/OpenTofu, provider, CLI phụ trợ và runtime của script.
3. Cách cài dependency, lock file và nguồn package đáng tin cậy.
4. Thư mục làm việc, đường dẫn module, locale, encoding và timezone.
5. Danh tính, quyền, biến môi trường và cách truy cập secret.
6. Mạng, DNS, proxy, chứng thư và endpoint cần thiết.
7. Cách tạo, lưu, phê duyệt và áp dụng plan artifact.
8. Log, metadata và kết quả kiểm tra được lưu để truy vết.

Ví dụ, nhóm có thể đóng gói toolchain IaC trong một container runner đã khóa phiên bản. Container không tự làm cho mọi phụ thuộc biến mất: runner vẫn cần quyền cloud, mạng tới API, dữ liệu đầu vào và backend state. Tuy nhiên, nó giúp chuẩn hóa phiên bản CLI, shell và thư viện giữa máy cá nhân và CI.

Không nên đưa thông tin xác thực dài hạn vào image runner. Hãy cấp danh tính ngắn hạn lúc chạy và thu hồi khi job kết thúc. Nếu runner tự quản lý chạy trong mạng nội bộ, cần cập nhật bản vá, giới hạn quyền truy cập, theo dõi log và thay thế image theo quy trình.

## Kiểm thử khả năng tái lập

Kiểm tra cú pháp thành công chưa chứng minh rằng cấu hình có thể chạy ổn định trên một máy khác hoặc vào thời điểm khác. Cần kiểm tra các phụ thuộc và giả định trong quy trình.

Một số kiểm tra có thể áp dụng:

- **Kiểm tra đầu vào:** xác nhận biến bắt buộc, kiểu dữ liệu, miền giá trị, region, account và phiên bản artifact.
- **Kiểm tra phiên bản:** xác nhận CLI, provider và module được chọn đúng lock file hoặc constraint.
- **Kiểm tra đường dẫn:** chạy từ thư mục làm việc chuẩn và xác nhận tệp module được tham chiếu đúng.
- **Kiểm tra môi trường sạch:** chạy trong runner mới hoặc container sạch để phát hiện dependency chỉ tồn tại trên máy cá nhân.
- **Kiểm tra plan lặp lại:** với cùng mã, state và đầu vào, tạo plan nhiều lần để tìm thay đổi ngoài dự kiến; điều tra các giá trị động hoặc data source có kết quả khác nhau.
- **Kiểm tra dữ liệu ngoài:** xác minh schema, checksum, version và hành vi khi API timeout hoặc trả dữ liệu không hợp lệ.
- **Kiểm tra hội tụ:** sau khi apply, chạy plan lại để xác nhận không còn thay đổi ngoài dự kiến.
- **Kiểm tra phục hồi:** xác minh state backup, khả năng import tài nguyên hiện có và quy trình xử lý khi apply dừng giữa chừng.

Một quy trình tham khảo:

```mermaid
flowchart TD
    A[Mã IaC và bộ đầu vào đã khai báo] --> B[Runner chuẩn hóa và khóa phiên bản]
    B --> C[Validate, policy và kiểm tra phụ thuộc]
    C --> D[Tạo plan]
    D --> E[Review thay đổi và dữ liệu đầu vào]
    E --> F{Phê duyệt?}
    F -- Không --> G[Sửa mã hoặc đầu vào]
    G --> A
    F -- Có --> H[Apply plan đã duyệt]
    H --> I[Kiểm tra trạng thái và dịch vụ]
    I --> J[Plan lại để xác minh hội tụ]
```

Không phải mọi plan lặp lại đều phải giống từng byte. Một số provider trả về thuộc tính computed hoặc metadata thay đổi mà không làm thay đổi tài nguyên thực tế. Cần phân biệt khác biệt không ảnh hưởng với thay đổi có tác động; mục tiêu là không có hành động tạo, cập nhật, thay thế hoặc xóa ngoài dự kiến.

## Ví dụ: cùng một mã chạy trên máy cá nhân và CI

Giả sử một module đọc tệp cấu hình bằng `path.cwd`, gọi một script Python để tìm subnet khả dụng và lấy image mới nhất từ API cloud. Trên máy của kỹ sư, thư mục hiện hành có tệp JSON, Python đã cài, profile cloud đã đăng nhập và API trả về image ID A. Trong CI, runner làm việc ở thư mục khác, Python có phiên bản khác, profile không tồn tại và image mới nhất đã là ID B.

Kết quả có thể khác ở cả ba nguồn: đường dẫn, môi trường thực thi và dữ liệu bên ngoài. Cách khắc phục là:

1. Đưa tệp cấu hình cần thiết vào module hoặc truyền dữ liệu qua biến đầu vào có validation.
2. Thay script tự dò subnet bằng data source/provider phù hợp hoặc một bước chuẩn bị có hợp đồng đầu ra rõ ràng.
3. Ghim image ID đã được kiểm thử và phê duyệt trong biến môi trường.
4. Khóa phiên bản Terraform, provider, runtime và dependency; chạy trên runner chuẩn hóa.
5. Tạo plan, review và apply đúng plan đã duyệt; lưu metadata của lần chạy.
6. Chạy plan sau apply để xác nhận hạ tầng đã hội tụ.

Sau khi loại bỏ các giả định ngầm, máy cá nhân và CI có thể sử dụng cùng bộ mã và đầu vào đã kiểm soát. Nếu môi trường đích khác nhau, khác biệt cần được thể hiện qua biến như region, CIDR, account hoặc kích thước tài nguyên, thay vì phụ thuộc vào profile mặc định của máy.

## Những sai lầm thường gặp

- **Dùng `timestamp()` để ép tài nguyên thay thế:** plan sẽ liên tục có thay đổi vì giá trị thời gian luôn mới. Dùng revision hoặc đầu vào phát hành rõ ràng.
- **Dựa vào thư mục hiện hành:** `path.cwd` có thể khác giữa máy cá nhân và CI. Đặt tệp cạnh module hoặc truyền đường dẫn qua giao diện đã xác định.
- **Dùng `latest` cho triển khai cần tái lập:** kết quả phụ thuộc thời điểm truy vấn. Ghim image ID, digest hoặc phiên bản đã kiểm thử.
- **Không commit lock file:** provider có thể được giải quyết sang phiên bản khác ở lần init sau. Quản lý constraint và lock file trong Git.
- **Dùng nhánh Git thay đổi liên tục cho module quan trọng:** nội dung module có thể đổi mà không có thay đổi trong repository gọi. Ghim version hoặc commit.
- **Dựa vào profile mặc định:** máy cá nhân và runner có thể đăng nhập vào account khác. Cấu hình danh tính và phạm vi quyền rõ ràng.
- **Dùng script cục bộ không khai báo runtime:** lệnh có thể phụ thuộc shell, Python hoặc CLI chỉ có trên một máy. Đóng gói và khóa runtime, hoặc dùng provider chuyên dụng.
- **Lưu secret đọc từ API vào state mà không đánh giá:** state có thể giữ giá trị nhạy cảm lâu hơn dự kiến. Ưu tiên tham chiếu secret và truy xuất lúc chạy.
- **Áp dụng plan cũ sau khi điều kiện thay đổi:** state hoặc dữ liệu bên ngoài có thể đã khác. Tạo plan mới và review lại khi plan không còn hợp lệ.
- **Coi plan rỗng là bằng chứng toàn hệ thống không drift:** provider chỉ quan sát được những thuộc tính nó hỗ trợ. Kết hợp với giám sát, kiểm tra cấu hình và quy trình kiểm toán phù hợp.

## Checklist thiết kế cấu hình có thể tái lập

Trước khi đưa module IaC vào sử dụng chung, hãy xác nhận:

- Mọi giá trị ảnh hưởng tới tài nguyên đều có nguồn rõ ràng: biến, local, output, data source hoặc thuộc tính resource được tham chiếu.
- Giá trị phụ thuộc thời gian, ngẫu nhiên hoặc lịch vận hành được truyền và lưu theo cách có chủ đích.
- Không có đường dẫn, shell, profile hoặc công cụ ngầm chỉ tồn tại trên máy của người viết.
- Phiên bản CLI, provider, module, image và package cần thiết được khóa hoặc ghi nhận.
- Dữ liệu ngoài có schema, phiên bản, checksum hoặc quy tắc xác minh phù hợp.
- Secret được cấp qua cơ chế bảo mật và không vô tình xuất hiện trong Git, log, plan hoặc state không được bảo vệ.
- Phụ thuộc giữa tài nguyên và stack được khai báo, có chủ sở hữu và có thứ tự triển khai rõ ràng.
- Pipeline chạy trên runner chuẩn hóa, tạo plan để review và apply đúng plan được phê duyệt.
- Có bước xác minh sau apply, phát hiện drift và phương án phục hồi state.

## Kết luận

Phụ thuộc vào thời gian, máy thực thi và dữ liệu ngoài có thể khiến cùng một mã IaC tạo ra kế hoạch hoặc kết quả khác nhau. Để môi trường có thể tái tạo, nhóm cần biến các phụ thuộc đó thành đầu vào tường minh, khóa những phiên bản cần ổn định, chuẩn hóa runner, kiểm tra dữ liệu bên ngoài và quản lý state cùng plan theo quy trình có kiểm soát.

Khi mọi nguồn thay đổi đều có chủ sở hữu và được ghi nhận, mã IaC trở nên dễ review hơn, plan phản ánh đúng ý định triển khai hơn và việc phát hiện drift có ý nghĩa hơn. Đây là nền tảng để tổ chức hạ tầng nhất quán qua nhiều môi trường và tích hợp IaC an toàn vào CI/CD.
