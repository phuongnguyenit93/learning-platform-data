# Nhận diện rủi ro đưa bí mật vào user data và template

Terraform thường truyền cấu hình khởi động tới máy ảo hoặc dịch vụ khi tạo hạ tầng. Trên AWS, dữ liệu này có thể nằm trong user data; Azure có custom data hoặc extension settings; Google Cloud có startup script và metadata. Template giúp tạo cấu hình theo môi trường hoặc instance, nhưng khi được render, toàn bộ kết quả trở thành dữ liệu đầu vào cho provider và API của nền tảng.

Nếu chèn password, API token, private key hoặc credential vào user data hay template, bí mật có thể xuất hiện trong mã nguồn, file variables, kết quả render, plan, Terraform state, API request, metadata của máy, cloud-init log, process arguments hoặc log bootstrap. Đánh dấu biến là `sensitive` chỉ che một số cách hiển thị; nó không tự loại giá trị khỏi state, plan hay dữ liệu đã gửi tới cloud.

Nguyên tắc an toàn là **không dùng user data hoặc template làm kênh phân phối secret lâu dài**. Hãy truyền cấu hình không nhạy cảm và secret reference; cấp danh tính cho workload; để ứng dụng hoặc bootstrap agent lấy secret trực tiếp từ secret manager khi chạy. Nếu hệ thống cũ buộc phải truyền bí mật khi provisioning, cần đánh giá toàn bộ nơi lưu trữ, giới hạn quyền, rút ngắn thời gian tồn tại và có quy trình rotation.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thuộc chương **Khởi tạo và cấu hình máy**. Nội dung giải thích user data, cloud-init và template; các đường rò rỉ từ Terraform tới nền tảng; cách dùng template an toàn; workload identity và secret manager; bảo vệ state/plan/log; cùng quy trình đánh giá và xử lý khi bí mật bị lộ.

## 1. User data và template được dùng để làm gì?

User data là dữ liệu cấu hình hoặc script được cung cấp cho compute instance khi khởi tạo. Nền tảng hoặc agent bên trong máy có thể đọc dữ liệu này để cài package, tạo file cấu hình, đăng ký dịch vụ, thiết lập monitoring hoặc chạy tác vụ bootstrap.

Template là mẫu văn bản có placeholder. Terraform có thể render template bằng hàm `templatefile` hoặc tạo chuỗi trực tiếp trong HCL. Kết quả render thường được truyền tới thuộc tính resource như user data, custom data, startup script hoặc extension configuration.

Mục đích phù hợp thường gồm cài package và agent, thiết lập endpoint hoặc region không nhạy cảm, ghi cấu hình ứng dụng không chứa credential, đăng ký service theo môi trường, kích hoạt script lấy secret bằng workload identity, hoặc truyền secret identifier để workload tự truy cập.

Những dữ liệu không nên đặt trực tiếp vào user data/template gồm database password, API key, bearer token, SSH private key, cloud access key, service principal secret, certificate private key, password quản trị và credential của hệ thống bên ngoài.

### 1.1. User data không phải secret store

User data thường được lưu hoặc chuyển qua control plane của cloud và có thể được truy cập bởi principal có quyền đọc cấu hình instance. Tùy nền tảng, dữ liệu còn có thể được cung cấp cho máy qua metadata service, cloud-init hoặc agent khởi tạo.

Do đó, user data cần được xem là dữ liệu cấu hình có thể bị đọc bởi thành phần vận hành phù hợp, không phải vùng lưu bí mật được bảo vệ như secret manager. Không nên giả định dữ liệu chỉ tồn tại vài giây khi máy boot. Nền tảng, metadata, image, snapshot, log và backup có thể giữ lại bản sao.

### 1.2. Template không làm dữ liệu an toàn hơn

Template chỉ thay placeholder bằng giá trị. File template có thể không chứa password, nhưng nếu Terraform render password vào đó thì kết quả vẫn là secret.

Cần đánh giá ba lớp: template source trong repository, giá trị input Terraform sử dụng, và rendered output truyền cho provider hoặc hệ thống bên ngoài. Bảo vệ source template là cần thiết nhưng chưa đủ; rủi ro thường xuất hiện ở rendered output.

## 2. Luồng dữ liệu và các điểm có thể rò rỉ

Khi Terraform đưa user data lên cloud, dữ liệu đi qua nhiều thành phần. Mỗi điểm có thể tạo thêm bản sao hoặc bề mặt truy cập.

```mermaid
flowchart TD
    A["HCL, tfvars, environment"]
    B["Terraform expression / templatefile"]
    C["Rendered user data"]
    D["Plan và saved plan"]
    E["Terraform state"]
    F["Provider API request"]
    G["Cloud control plane / instance metadata"]
    H["cloud-init hoặc startup agent"]
    I["Bootstrap logs và file trên máy"]
    J["Application process"]
    A --> B --> C
    C --> D
    C --> E
    C --> F --> G --> H --> I
    H --> J
```

Sơ đồ thể hiện vị trí cần đánh giá, không khẳng định mọi provider hoặc cloud lưu dữ liệu theo cùng một cách. Hành vi cụ thể phụ thuộc schema provider, API, nền tảng và cấu hình logging.

### 2.1. Repository và file biến

Secret có thể bị commit trong `terraform.tfvars`, `*.auto.tfvars`, YAML/JSON được đọc bằng `file` hoặc `yamldecode`, template có giá trị mặc định, shell script nhúng trong HCL hoặc file generated khi build.

Thêm file vào `.gitignore` chỉ ngăn một số file chưa được track được commit trong tương lai. Nó không xóa giá trị đã có trong Git history, pull request, cache hoặc artifact.

### 2.2. Plan và saved plan

Terraform plan có thể chứa input và giá trị đã render. Saved plan cần được xem là dữ liệu nhạy cảm vì nó có thể mang theo giá trị cấu hình, kể cả khi CLI che chúng trên màn hình.

Không đưa plan file hoặc JSON plan lên issue công khai, chat, artifact không giới hạn quyền hoặc log pipeline. Nếu cần review plan, dùng kho artifact có access control, retention và provenance phù hợp.

### 2.3. Terraform state

Provider có thể lưu giá trị user data hoặc rendered configuration vào state theo schema resource. Khi đó, người có quyền đọc state có thể lấy secret đã được nội suy vào dữ liệu.

`sensitive = true` không bảo đảm giá trị không xuất hiện trong state. State local, remote backend, state version, backup và state download đều cần được xem là dữ liệu nhạy cảm.

### 2.4. Cloud control plane và metadata

Tùy nền tảng, user data hoặc startup metadata có thể được đọc qua API quản trị, console, metadata endpoint hoặc công cụ vận hành. Principal có quyền mô tả instance hoặc truy cập metadata có thể có khả năng đọc dữ liệu bootstrap.

Metadata service cũng cần được bảo vệ. Cấu hình không an toàn có thể tạo điều kiện cho workload bị xâm nhập lấy thông tin hoặc token mà nó không nên có. Dùng cơ chế bảo vệ metadata phù hợp nền tảng và chỉ cấp quyền identity cần thiết.

### 2.5. cloud-init, startup script và log

Bootstrap script có thể ghi nội dung nhạy cảm ra log cloud-init, startup service, console output, file cấu hình, shell history, process arguments, log package manager, crash dump hoặc diagnostic bundle.

Ngay cả khi script xóa file sau khi chạy, log hoặc bản sao đã gửi tới hệ thống quan sát có thể vẫn còn. Không in secret ra stdout/stderr và không bật shell tracing khi xử lý credential.

## 3. Rủi ro khi nội suy secret trực tiếp vào user data

Ví dụ dưới đây minh họa cách làm không an toàn:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  user_data = <<-USERDATA
    #!/bin/bash
    cat > /etc/application/database.env <<'EOF'
    DATABASE_PASSWORD=`D`{var.database_password}
    EOF
  USERDATA
}
```

Dù biến được đánh dấu `sensitive`, Terraform vẫn phải tạo giá trị user data để gửi tới provider. Nếu resource schema lưu thuộc tính này, state có thể giữ rendered content; saved plan cũng có thể chứa giá trị. Cloud control plane và máy instance có thể lưu thêm bản sao.

Người có quyền đọc state hoặc plan có thể lấy password; người có quyền đọc user data qua API hoặc console có thể xem nội dung; file trên máy có thể bị đọc bởi process có quyền phù hợp; cloud-init log hoặc console output có thể ghi lại nội dung. Khi password đổi, Terraform có thể cập nhật user data hoặc thay thế instance tùy resource/provider behavior.

Không nên dựa vào việc biến được mask trong terminal để kết luận secret đã được bảo vệ.

### 3.1. Cùng rủi ro khi dùng templatefile

Template source:

```text
#!/bin/bash
cat > /etc/application/database.env <<'EOF'
DATABASE_PASSWORD=`D`{database_password}
EOF
```

Terraform render template:

```hcl
locals {
  rendered_user_data = templatefile(
    format("%s/templates/application.sh.tftpl", path.module),
    {
      database_password = var.database_password
    }
  )
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  user_data     = local.rendered_user_data
}
```

Tách template ra file giúp source code dễ đọc và tái sử dụng, nhưng không thay đổi rủi ro của rendered output. Giá trị password vẫn đi qua Terraform và được đưa vào user data.

### 3.2. Rủi ro từ shell và quoting

Nếu secret chứa dấu nháy, ký tự xuống dòng, ký tự dollar, backtick hoặc chuỗi có ý nghĩa với shell, nội suy trực tiếp có thể gây lỗi hoặc command injection.

Không tự ghép shell command từ input chưa được kiểm soát. Dùng định dạng cấu hình phù hợp, quoting đúng và validation cho dữ liệu không nhạy cảm. Quoting tốt chỉ xử lý cú pháp; nó không giải quyết vấn đề secret bị lưu trong state, plan hoặc metadata.

## 4. Các cách đưa secret vào template cần tránh

| Cách làm | Rủi ro |
|---|---|
| Nội suy biến password vào heredoc | Secret nằm trong rendered user data |
| Đọc secret bằng data source rồi đưa vào template | Giá trị data source có thể nằm trong state/plan và rendered output |
| Đọc secret từ file bằng `file` | Secret đi qua Terraform expression và có thể vào plan/state |
| Truyền secret qua `templatefile` vars | Template render thành chuỗi chứa secret |
| Dùng `local-exec` để ghi secret vào file | Secret có thể xuất hiện trong command, process list, log và filesystem |
| Dùng `remote-exec` để gửi password qua SSH | Secret đi qua command/channel và có thể vào log |
| Ghi secret vào `user_data` rồi xóa file | Metadata, state hoặc log vẫn có thể giữ bản sao |
| Đưa secret vào environment variable rồi dump env | Log hoặc diagnostic output có thể làm lộ giá trị |
| Dùng output sensitive để chuyển secret sang module khác | Giá trị vẫn có thể tồn tại trong state |
| Lưu secret trong image hoặc snapshot | Bản sao tiếp tục tồn tại sau khi instance thay đổi |

### 4.1. Data source không tự làm secret an toàn

Ví dụ data source đọc secret từ AWS Secrets Manager:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}
```

Nếu sau đó tham chiếu `secret_string` trong user data, giá trị đã đi qua Terraform. Data source có thể đưa giá trị vào state; việc đánh dấu output là sensitive không tự loại bỏ dữ liệu đó.

Nếu workload có thể đọc secret bằng IAM role, chỉ truyền ARN hoặc secret identifier vào cấu hình runtime.

### 4.2. Provisioner không phải secret delivery system

`local-exec` và `remote-exec` phục vụ một số tác vụ provision, không phải cơ chế quản lý secret. Secret truyền qua command line, script, SSH hoặc environment có thể lộ trong process list, shell history, logs và file tạm.

Ưu tiên cloud-init chỉ cài agent hoặc cấu hình không nhạy cảm; để agent/workload lấy secret bằng identity. Nếu cần công cụ cấu hình chuyên biệt, dùng secret integration của công cụ đó với quyền và audit phù hợp.

## 5. Dùng template cho cấu hình không nhạy cảm

Template vẫn hữu ích khi nội dung chỉ chứa cấu hình không nhạy cảm. Có thể truyền tên môi trường, endpoint, port, region và secret reference.

Template file:

```text
#!/bin/bash
set -euo pipefail

install -d -m 0755 /etc/application

cat > /etc/application/runtime.conf <<'EOF'
ENVIRONMENT=`D`{environment}
REGION=`D`{region}
API_ENDPOINT=`D`{api_endpoint}
DATABASE_SECRET_ARN=`D`{database_secret_arn}
EOF

systemctl enable application-bootstrap.service
systemctl start application-bootstrap.service
```

Terraform:

```hcl
locals {
  rendered_user_data = templatefile(
    format("%s/templates/runtime.sh.tftpl", path.module),
    {
      environment          = var.environment
      region               = var.region
      api_endpoint         = var.api_endpoint
      database_secret_arn = aws_secretsmanager_secret.database.arn
    }
  )
}

resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  iam_instance_profile        = aws_iam_instance_profile.application.name
  user_data                   = local.rendered_user_data
  user_data_replace_on_change = true
}
```

Ví dụ chỉ truyền identifier của secret và thông tin cấu hình không nhạy cảm. Instance profile cần gắn IAM role với quyền đọc đúng secret. Ứng dụng hoặc bootstrap service dùng AWS SDK để lấy secret khi cần.

Nếu dùng nền tảng khác, chọn resource/identity tương đương: Managed Identity trên Azure, service account/workload identity trên Google Cloud hoặc cơ chế identity được hỗ trợ.

### 5.1. Giới hạn quyền của bootstrap identity

Role của instance chỉ nên đọc secret cần thiết. Không cấp quyền list/read toàn bộ secret store nếu workload chỉ cần một secret.

Tách role theo application, môi trường và nhiệm vụ. Instance development không nên dùng identity có thể đọc secret production.

### 5.2. Tránh ghi secret ra file lâu dài

Nếu ứng dụng có thể đọc secret trực tiếp từ secret manager, hãy để SDK lấy secret và giữ trong memory theo nhu cầu. Nếu buộc phải dùng file, chỉ tạo file trong runtime với quyền owner-only; không đưa nội dung vào image, snapshot hoặc backup không cần thiết; không log nội dung; xóa file theo vòng đời phù hợp; xác định cách reload khi rotation; giới hạn quyền đọc file và host.

Xóa file không thay thế rotation nếu secret đã bị lộ hoặc xuất hiện trong log.

## 6. Workload identity và secret manager lúc runtime

Mô hình được ưu tiên là Terraform tạo network, compute, role/policy và secret reference; secret value được quản lý bởi secret manager hoặc quy trình bảo mật riêng. Khi máy khởi động, workload dùng identity do nền tảng cấp để lấy credential ngắn hạn và đọc secret.

```mermaid
flowchart TD
    A["Terraform"]
    B["Tạo instance và workload identity"]
    C["Cấp quyền đọc một secret cụ thể"]
    D["User data chứa secret reference"]
    E["Workload khởi động"]
    F["Metadata / identity endpoint"]
    G["Credential ngắn hạn"]
    H["Secret manager"]
    I["Ứng dụng dùng secret trong runtime"]
    A --> B
    A --> C
    A --> D
    D --> E
    B --> F --> G
    E --> G --> H --> I
```

Terraform không cần đọc secret value trong luồng này. Nó chỉ quản lý quyền và thông tin tham chiếu; workload xác thực trực tiếp với secret manager.

### 6.1. Ví dụ với AWS instance profile

Một role có thể được tạo với policy chỉ đọc một secret:

```hcl
resource "aws_iam_role" "application" {
  name = "application-runtime-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_policy" "read_database_secret" {
  name = "application-read-database-secret"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = aws_secretsmanager_secret.database.arn
    }]
  })
}

resource "aws_iam_role_policy_attachment" "application_secret" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.read_database_secret.arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application-runtime-profile"
  role = aws_iam_role.application.name
}
```

Đây là ví dụ rút gọn về identity và quyền. Cần cấu hình trust, encryption key permissions nếu secret dùng KMS customer-managed key, logging và resource lifecycle phù hợp môi trường.

### 6.2. Azure Managed Identity

Với Azure, gắn system-assigned hoặc user-assigned Managed Identity cho compute resource. Cấp role phù hợp trên đúng Key Vault hoặc secret scope. User data chỉ truyền tên vault/secret hoặc URI không chứa secret value.

Ứng dụng dùng Azure SDK và DefaultAzureCredential hoặc cơ chế identity tương ứng để lấy token và đọc secret. Không đưa client secret vào custom data hay extension settings.

### 6.3. Google Cloud service account

Với Google Cloud, gắn service account phù hợp cho VM hoặc workload. Cấp quyền Secret Manager Secret Accessor trên secret cụ thể. Startup script truyền secret resource name; ứng dụng dùng ADC và Google client library để đọc secret.

Không lưu service account key JSON trong startup script, metadata hoặc image.

## 7. Terraform sensitive, ephemeral và write-only: giới hạn cần hiểu

Terraform có các tính năng giúp giảm hiển thị hoặc giảm lưu trữ một số giá trị nhạy cảm. Chúng hữu ích nhưng không biến user data thành secret store.

### 7.1. Sensitive chỉ che hiển thị

```hcl
variable "bootstrap_password" {
  type      = string
  sensitive = true
}
```

`sensitive = true` giúp Terraform che giá trị trong một số output CLI và giao diện. Nhưng khi giá trị được gán vào argument resource thông thường, provider có thể ghi nó vào state. Saved plan cũng có thể chứa giá trị.

Sensitive không đồng nghĩa với việc không lưu trong state, không có trong saved plan, không gửi tới cloud API, không xuất hiện trong user data/metadata hoặc không xuất hiện trong cloud-init log.

### 7.2. Ephemeral value không ngăn cloud lưu user data

Terraform hỗ trợ ephemeral values và ephemeral resources trong các ngữ cảnh được phép. Chúng có thể tránh lưu giá trị tạm thời trong state/plan của Terraform.

Tuy nhiên, nếu ephemeral value được gửi tới API dưới dạng user data, custom data hoặc startup metadata, nền tảng đích vẫn có thể lưu giá trị đó. Ephemeral chỉ xử lý cách Terraform quản lý giá trị; nó không thay đổi hành vi lưu trữ của cloud resource.

### 7.3. Write-only argument cũng không giải quyết retention phía cloud

Write-only argument, khi provider hỗ trợ, có thể gửi giá trị tới resource mà không đọc ngược giá trị đó vào state. Điều này giảm một bề mặt lưu trữ trong Terraform.

Nhưng nếu argument đại diện cho user data mà cloud control plane giữ lại, secret vẫn có thể tồn tại ở phía cloud. Phải kiểm tra resource schema, API behavior và khả năng đọc lại user data trước khi quyết định.

### 7.4. Bảng so sánh

| Cơ chế | Tác dụng | Có giải quyết secret trong user data không? |
|---|---|---|
| `sensitive = true` | Che một số hiển thị của Terraform | Không |
| Ephemeral value | Giảm lưu giá trị trong state/plan ở ngữ cảnh được phép | Không, cloud vẫn có thể lưu |
| Write-only argument | Provider không đọc ngược giá trị vào state theo schema | Không, cloud vẫn có thể lưu |
| Secret reference | Chỉ truyền vị trí/tên secret | Có thể tránh đưa secret value vào user data |
| Workload identity | Cấp credential ngắn hạn cho workload | Hướng ưu tiên để workload lấy secret runtime |

## 8. Bảo vệ state, plan, backend và artifact

Vì user data có thể chứa rendered content, cần bảo vệ Terraform artifacts như dữ liệu nhạy cảm ngay cả khi module không chủ ý truyền secret.

- Dùng remote backend có encryption at rest, TLS và access control.
- Giới hạn quyền đọc state theo workspace, environment và team.
- Bảo vệ state versions và backup.
- Không commit state, saved plan hoặc plan JSON.
- Hạn chế quyền đọc artifact pipeline.
- Dùng retention phù hợp cho plan và logs.
- Không gửi plan/state vào chat, ticket hoặc kho công khai.
- Kiểm tra provider debug logs trước khi bật ở production.
- Không dùng output để in user data đã render.
- Tách quyền Terraform execution khỏi workload identity.

Nếu secret từng được đưa vào state, cần xử lý state history và backup theo quy trình incident. Xóa giá trị khỏi cấu hình hiện tại không tự loại nó khỏi state version cũ.

## 9. Bảo vệ cloud-init và startup script trên máy

Ngay cả khi user data không chứa secret, script bootstrap vẫn có thể tạo ra rủi ro nếu không được kiểm soát.

### 9.1. Không bật debug output khi xử lý credential

Tránh `set -x` trong đoạn script có thể đọc token/password. Không dùng `echo`, `cat` hoặc lệnh debug để in secret. Không chuyển secret qua command-line argument nếu process list có thể hiển thị.

Nếu SDK hoặc CLI có debug mode, chỉ bật trong môi trường test và loại bỏ dữ liệu nhạy cảm trước khi chia sẻ log.

### 9.2. Bảo vệ file và permission

Nếu bootstrap phải tạo file cấu hình, tạo thư mục với quyền tối thiểu; đặt owner/group phù hợp; dùng mode hạn chế, ví dụ `0600` cho file chứa secret; không đặt secret trong web root hoặc thư mục dùng chung; không đưa file vào image/snapshot nếu không cần; đặt chính sách cleanup và rotation.

Permission trên file chỉ giới hạn truy cập trong guest OS; nó không bảo vệ state, plan, cloud metadata hoặc backup bên ngoài máy.

### 9.3. Bảo vệ metadata endpoint

Cấu hình metadata service theo khuyến nghị nền tảng. Với AWS, cân nhắc bắt buộc IMDSv2 và giới hạn hop limit phù hợp workload. Trên nền tảng khác, áp dụng cơ chế bảo vệ metadata/identity endpoint tương ứng.

Chỉ cấp instance hoặc pod identity quyền cần thiết. Không cho workload không tin cậy truy cập token của workload khác thông qua proxy, shared network namespace hoặc cấu hình host sai.

## 10. Quản lý thay đổi và vòng đời user data

Thay đổi user data có thể kích hoạt hành vi khác nhau tùy resource và provider: cập nhật metadata, reboot hoặc thay thế instance. Cần đọc tài liệu resource cụ thể và xem plan trước khi apply.

Ví dụ AWS EC2:

```hcl
resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  user_data                   = local.rendered_user_data
  user_data_replace_on_change = true
}
```

Việc chọn replacement hay cập nhật tại chỗ là quyết định vận hành. Nếu thay đổi user data có thể thay instance, hãy kiểm tra Auto Scaling Group hoặc rollout, health check, capacity dự phòng, volume data lifecycle, maintenance window và rollback.

Không nên cố giữ secret trong user data để tránh restart. Hãy thiết kế ứng dụng có khả năng refresh credential và rollout an toàn.

## 11. Xử lý khi phát hiện secret đã bị đưa vào user data/template

Nếu phát hiện secret từng được nội suy vào user data, hãy xem đó là sự cố lộ credential tiềm tàng, kể cả khi chưa có bằng chứng bị truy cập.

1. **Ngăn phát tán thêm:** dừng pipeline hoặc apply tiếp tục render secret.
2. **Xác định secret:** loại credential, owner, hệ thống đích và quyền mà nó cấp.
3. **Rotate/revoke:** vô hiệu hóa credential cũ và tạo giá trị mới.
4. **Chuyển sang runtime retrieval:** dùng workload identity và secret manager.
5. **Xác định bản sao:** repository history, plan, state versions, backend backup, cloud metadata, console output, cloud-init logs và artifact.
6. **Giới hạn truy cập:** bảo vệ hoặc thu hồi quyền truy cập các bản sao có chứa secret.
7. **Kiểm tra audit:** tìm API access, secret retrieval, instance access và hoạt động bất thường.
8. **Cập nhật resource:** loại secret khỏi user data và triển khai theo rollout đã review.
9. **Lưu bằng chứng:** ghi thời gian, phạm vi, hành động rotate và người chịu trách nhiệm.
10. **Rà soát nguyên nhân:** kiểm tra module, template, pipeline và review rule để ngăn tái diễn.

Không chỉ xóa secret khỏi file template rồi kết thúc. Giá trị cũ vẫn cần được rotate nếu đã đi qua hệ thống hoặc log có thể truy cập.

## 12. Kiểm tra tự động để ngăn secret đi vào user data

### 12.1. Kiểm tra source code và template

Dùng secret scanning cho HCL, tfvars, template `.tftpl`, shell script, cloud-init YAML, file JSON/YAML dùng làm user data, pipeline configuration và generated files trước khi đóng gói artifact.

Pattern matching có thể phát hiện token hoặc private key phổ biến nhưng không chứng minh source an toàn. Secret scanning cần kết hợp với kiểm tra luồng dữ liệu.

### 12.2. Kiểm tra plan

Nếu pipeline có policy-as-code, có thể kiểm tra các thuộc tính user data/custom data/startup script theo provider schema và quy tắc tổ chức. Tránh đưa plan JSON chứa dữ liệu nhạy cảm vào log của policy engine.

Policy nên chặn hoặc yêu cầu review khi user data chứa chuỗi trông giống credential, template nhận input nhạy cảm, resource được cấp identity quá rộng, workload không có secret retrieval path hoặc user data bị thay đổi ngoài quy trình review.

### 12.3. Không dựa hoàn toàn vào tên biến

Tên như `password`, `token` hoặc `secret` giúp phát hiện nhưng secret có thể được đặt tên khác hoặc encode. Cần kiểm tra cả nguồn dữ liệu và đích sử dụng.

Đánh giá data flow từ variable/data source tới resource argument đáng tin cậy hơn chỉ tìm chuỗi tên biến.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Biến được mask nhưng secret vẫn trong state | Nhầm sensitive với không lưu trữ | Loại secret khỏi user data và bảo vệ state history |
| Secret xuất hiện trong plan artifact | Terraform render secret vào resource argument | Chuyển sang secret reference và runtime identity |
| Secret lộ trong cloud-init log | Script in biến hoặc chạy shell trace | Bỏ debug output, rotate secret và kiểm tra log |
| Template source sạch nhưng rendered content có secret | Placeholder được truyền secret value | Thay input bằng secret identifier |
| Secret còn sau khi xóa khỏi template | Cloud metadata, state version hoặc backup giữ bản sao | Kiểm kê bản sao, giới hạn truy cập và rotate |
| Instance thay thế khi user data đổi | Provider/resource lifecycle yêu cầu replacement | Review plan, dùng rollout và health check |
| Workload không đọc được secret runtime | Identity trust hoặc IAM scope sai | Kiểm tra identity, audience, role và secret resource |
| Workload đọc được quá nhiều secret | Policy dùng wildcard hoặc identity dùng chung | Tách identity và giới hạn secret scope |
| File secret có permission quá rộng | Bootstrap tạo file với mode mặc định | Dùng owner/group và mode hạn chế, kiểm tra cleanup |
| Plan policy không phát hiện secret | Chỉ kiểm tra tên biến hoặc pattern đơn giản | Bổ sung data-flow analysis và secret scanning |
| Rotation làm ứng dụng mất kết nối | Workload không refresh credential | Thiết kế refresh, overlap hoặc rolling restart |
| Secret vẫn nằm trong Git history | Chỉ xóa file ở commit mới | Rotate secret và xử lý repository history theo incident process |

## 14. Quy trình thiết kế user data/template an toàn

1. **Liệt kê dữ liệu cần bootstrap:** phân biệt cấu hình công khai, metadata nội bộ và secret.
2. **Xác định đích lưu trữ:** user data, metadata, file guest OS, log, state, plan và artifact.
3. **Loại secret value:** thay bằng secret identifier hoặc workload identity.
4. **Thiết kế identity:** cấp role/service account riêng cho workload.
5. **Giới hạn quyền:** chỉ đọc secret cần thiết, đúng môi trường.
6. **Viết template:** chỉ nhận biến không nhạy cảm và secret reference.
7. **Kiểm tra quoting:** tránh shell injection, debug output và command argument leakage.
8. **Kiểm tra Terraform state/plan:** đánh giá provider schema và resource behavior.
9. **Kiểm tra cloud behavior:** xác minh API/metadata có lưu user data và ai có thể đọc.
10. **Thêm policy/scanning:** kiểm tra HCL, template, rendered output và plan.
11. **Kiểm thử bootstrap:** xác nhận workload lấy secret runtime và không log value.
12. **Kiểm thử rotation:** xác nhận ứng dụng refresh credential không cần đưa secret vào user data.
13. **Review rollout:** đánh giá instance replacement, availability và rollback.
14. **Theo dõi và audit:** ghi nhận truy cập metadata, secret manager, state và pipeline.

## Checklist

- [ ] Đã phân loại dữ liệu user data thành cấu hình không nhạy cảm và secret.
- [ ] Không hard-code password, token, private key hoặc access key trong HCL/template.
- [ ] Không truyền secret value qua `templatefile`, heredoc hoặc user data.
- [ ] Không đọc secret bằng data source chỉ để nội suy vào bootstrap.
- [ ] Không dùng `local-exec`/`remote-exec` làm kênh phân phối secret.
- [ ] Đã đánh giá rendered output, plan, state và provider schema.
- [ ] Không nhầm `sensitive` với không lưu trữ.
- [ ] Đã hiểu ephemeral/write-only không ngăn cloud lưu user data.
- [ ] User data chỉ chứa cấu hình không nhạy cảm và secret reference khi cần.
- [ ] Workload có identity riêng và quyền đọc secret tối thiểu.
- [ ] Secret được lấy từ secret manager lúc runtime.
- [ ] Bootstrap script không in secret và không bật shell tracing khi xử lý credential.
- [ ] File runtime có owner/group và permission hạn chế nếu buộc phải tạo.
- [ ] Metadata endpoint được bảo vệ theo khuyến nghị nền tảng.
- [ ] State, plan, logs, artifacts và backup có access control phù hợp.
- [ ] Có quy trình rotation, revoke và xử lý bản sao khi secret bị lộ.
- [ ] Đã đánh giá instance replacement và rollout khi user data đổi.
- [ ] Có secret scanning và policy kiểm tra user data/template.
- [ ] Đã kiểm thử runtime retrieval và rotation trong môi trường cô lập.

## Tài liệu tham khảo

- [Terraform: Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Ephemeral Values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
- [Terraform: templatefile Function](https://developer.hashicorp.com/terraform/language/functions/templatefile)
- [Terraform: AWS Provider - aws_instance](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
- [AWS EC2: User Data and Instance Metadata](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html)
- [AWS: Configure Instance Metadata Options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html)
- [Azure: Custom Data and Cloud-init](https://learn.microsoft.com/azure/virtual-machines/custom-data)
- [Azure Managed Identities](https://learn.microsoft.com/entra/identity/managed-identities-azure-resources/overview)
- [Google Cloud: Startup Scripts](https://cloud.google.com/compute/docs/instances/startup-scripts)
- [Google Cloud Secret Manager](https://cloud.google.com/secret-manager/docs/overview)
