# Phụ thuộc ẩn qua script, tệp cục bộ và tài nguyên ngoài phạm vi

Infrastructure as Code (IaC) xây dựng đồ thị phụ thuộc từ các quan hệ mà cấu hình thể hiện. Khi một tài nguyên tham chiếu thuộc tính của tài nguyên khác, công cụ có thể biết tài nguyên nào cần được xử lý trước. Tuy nhiên, không phải mọi quan hệ cần thiết đều xuất hiện trong biểu thức cấu hình. Một script có thể đọc tệp do bước khác tạo ra; một lệnh CLI có thể truy vấn endpoint của dịch vụ; một tài nguyên có thể cần DNS, quyền hoặc hệ thống bên ngoài đã sẵn sàng. Những quan hệ này là **phụ thuộc ẩn** nếu công cụ IaC không nhận biết được chúng.

Phụ thuộc ẩn thường gây lỗi dạng race condition: một bước chạy trước khi dữ liệu hoặc tài nguyên mà nó cần đã sẵn sàng. Trong module **DEVOPS_IAC_FUNDAMENTALS**, cần nhận diện và biểu diễn các quan hệ đó để đồ thị thực thi phản ánh đúng trình tự, state quản lý đúng phạm vi và quy trình CI/CD có thể tái tạo môi trường nhất quán.

## Đồ thị phụ thuộc chỉ biết những gì cấu hình thể hiện

Với Terraform, các tham chiếu giữa tài nguyên tạo ra phụ thuộc ngầm. Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
```

Biểu thức `aws_vpc.main.id` vừa truyền dữ liệu vừa cho Terraform biết subnet phụ thuộc VPC. Công cụ có thể tạo VPC trước rồi mới tạo subnet.

Ngược lại, nếu quan hệ chỉ nằm trong nội dung của script, tên tệp hoặc một quy ước vận hành bên ngoài, Terraform không tự phân tích được. Công cụ không đọc và suy luận ý nghĩa của mọi câu lệnh shell, nội dung file hoặc thao tác thủ công để xây dựng đồ thị. Người viết cấu hình phải biểu diễn những quan hệ quan trọng đó bằng tham chiếu, `depends_on`, data source hoặc cơ chế điều phối phù hợp.

## Phụ thuộc ẩn qua script

### Script gọi CLI hoặc API

Giả sử một script cấu hình máy chủ cần endpoint của database vừa được tạo:

```hcl
resource "aws_db_instance" "app" {
  identifier          = "orders-db"
  engine              = "postgres"
  instance_class      = "db.t3.micro"
  allocated_storage  = 20
  username            = "app_user"
  password            = var.database_password
  skip_final_snapshot = true
}

resource "terraform_data" "configure_host" {
  provisioner "local-exec" {
    command = "${path.module}/scripts/configure-host.sh"
  }
}
```

Trong ví dụ này, script có thể tự gọi AWS CLI để tìm database theo tên. Nhưng nội dung script nằm ngoài biểu thức tài nguyên nên Terraform không biết `configure_host` cần database. Hai resource không có cạnh phụ thuộc chỉ vì người đọc hiểu quan hệ đó. Terraform có thể chạy provisioner trước khi database sẵn sàng.

Một cách tốt hơn là truyền dữ liệu qua cấu hình và thể hiện quan hệ trong graph:

```hcl
resource "terraform_data" "configure_host" {
  triggers_replace = {
    database_address = aws_db_instance.app.address
  }

  provisioner "local-exec" {
    command = "${path.module}/scripts/configure-host.sh"

    environment = {
      DATABASE_HOST = aws_db_instance.app.address
      DATABASE_PORT = tostring(aws_db_instance.app.port)
    }
  }
}
```

Các tham chiếu `aws_db_instance.app.address` và `.port` tạo quan hệ phụ thuộc rõ ràng. `terraform_data` là resource tích hợp của Terraform dùng để gắn dữ liệu hoặc hành động vào vòng đời quản lý; `triggers_replace` làm resource được thay thế khi các giá trị trigger thay đổi. Ví dụ này minh họa cách biểu diễn quan hệ và kích hoạt lại cấu hình khi endpoint đổi. Trong môi trường thực tế, cần đánh giá kỹ việc chạy provisioner, xử lý lỗi và tính idempotent của script.

Nếu script phụ thuộc một tài nguyên nhưng không cần đọc thuộc tính của nó, có thể dùng `depends_on` để khai báo thứ tự:

```hcl
resource "terraform_data" "post_database_setup" {
  depends_on = [aws_db_instance.app]

  provisioner "local-exec" {
    command = "${path.module}/scripts/post-database-setup.sh"
  }
}
```

`depends_on` nói rằng thao tác được khai báo phải đợi resource được chỉ định theo quan hệ phụ thuộc của Terraform. Nó không tự kiểm tra database có chấp nhận kết nối hay chưa. Nếu API database báo cấp phát hoàn tất trước khi endpoint thực sự sẵn sàng, script vẫn cần waiter hoặc health check có timeout.

### Vì sao provisioner cần được dùng thận trọng?

`local-exec` chạy lệnh trên máy thực thi Terraform; `remote-exec` chạy lệnh trên máy từ xa thông qua kết nối được cấu hình. Provisioner có thể hữu ích cho thao tác đặc thù, nhưng Terraform không quản lý đầy đủ mọi tác động bên trong script. Nếu script cài package, tạo người dùng hoặc thay đổi một hệ thống ngoài phạm vi, state của Terraform không tự ghi nhận chi tiết các thay đổi đó.

Các rủi ro thường gặp:

- Script đọc biến môi trường hoặc file cấu hình mà graph không biết.
- Script gọi CLI để tạo tài nguyên trùng với tài nguyên đã được provider quản lý.
- Script chạy thành công một phần rồi lỗi, khiến lần chạy sau không biết phần nào đã hoàn tất.
- Script thay đổi trạng thái ngoài Terraform nhưng không có cơ chế drift detection tương ứng.
- Máy chạy Terraform khác nhau có môi trường, công cụ CLI, quyền và đường dẫn file khác nhau.

Ưu tiên resource/provider chuyên dụng, data source, module hoặc công cụ quản lý cấu hình khi chúng biểu diễn được công việc. Nếu cần script, hãy truyền đầu vào tường minh, khai báo phụ thuộc, bảo đảm script chạy lặp an toàn, kiểm tra mã thoát và ghi log có thể truy vết.

## Phụ thuộc ẩn qua tệp cục bộ

### Script đọc một file do bước khác tạo

Một script có thể đọc `generated/database.env` để lấy endpoint. Nếu file được tạo bởi một bước khác trong pipeline hoặc bởi một resource, nhưng cấu hình chỉ gọi script với một đường dẫn cố định, Terraform không thể tự suy ra rằng script cần file đó.

Ví dụ thiếu quan hệ:

```hcl
resource "terraform_data" "write_config" {
  provisioner "local-exec" {
    command = "./scripts/write-database-config.sh"
  }
}

resource "terraform_data" "start_service" {
  provisioner "local-exec" {
    command = "./scripts/start-service.sh generated/database.env"
  }
}
```

Tên file xuất hiện trong chuỗi lệnh nhưng không phải tham chiếu đến resource `write_config`. Terraform không phân tích nội dung lệnh để tự tạo cạnh phụ thuộc; `start_service` có thể chạy trước khi file tồn tại.

Nếu phải duy trì cách làm này, cần thể hiện thứ tự rõ ràng:

```hcl
resource "terraform_data" "start_service" {
  depends_on = [terraform_data.write_config]

  provisioner "local-exec" {
    command = "./scripts/start-service.sh generated/database.env"
  }
}
```

Tuy vậy, việc phụ thuộc vào một file trên filesystem vẫn cần kiểm tra rằng cả hai bước chạy trên cùng máy hoặc cùng workspace có chia sẻ file. Nếu runner của pipeline thay đổi giữa các job, đường dẫn tương đối có thể trỏ đến hai filesystem khác nhau.

### Mô hình hóa file như một tài nguyên

Khi file là một đầu ra cần quản lý, có thể dùng resource phù hợp, ví dụ `local_file` từ provider `hashicorp/local`. Tham chiếu thuộc tính của resource file giúp thể hiện quan hệ với dữ liệu được tạo:

```hcl
resource "local_file" "database_config" {
  filename = "${path.module}/generated/database.env"
  content  = <<-EOT
    DATABASE_HOST=${aws_db_instance.app.address}
    DATABASE_PORT=${aws_db_instance.app.port}
  EOT
}

resource "terraform_data" "consume_config" {
  triggers_replace = {
    config_content = local_file.database_config.content
  }

  depends_on = [local_file.database_config]

  provisioner "local-exec" {
    command = "${path.module}/scripts/start-service.sh ${local_file.database_config.filename}"
  }
}
```

Ở đây file được quản lý như một resource; nội dung file tham chiếu endpoint của database và `consume_config` phụ thuộc file đó. Ví dụ chỉ phù hợp khi file thực sự cần tồn tại trên máy chạy provider `local` và script chạy trong cùng môi trường filesystem. Provider `local` quản lý file trên máy thực thi Terraform, vì vậy remote execution, nhiều runner hoặc job tách biệt cần cơ chế truyền artifact riêng.

Không nên dùng file tạm làm kênh truyền dữ liệu giữa các module nếu có thể truyền trực tiếp bằng input/output. Với Terraform, các hàm như `file`, `templatefile`, `fileset` và `filesha256` đọc filesystem khi cấu hình được đánh giá; chúng không tạo node tài nguyên trong dependency graph. Đặc biệt, không thể dựa vào `templatefile` để đọc một file sẽ được tạo bởi resource trong cùng lần apply, vì hàm cần file có sẵn khi Terraform bắt đầu đánh giá cấu hình.

### Tệp được sửa ngoài Terraform

Nếu người vận hành hoặc một job khác chỉnh sửa file sau khi Terraform đã chạy, thay đổi đó có thể không được state theo dõi như một tài nguyên. Các hàm đọc file có thể trả nội dung khác ở lần plan sau, nhưng chỉ khi giá trị đọc được tham gia vào thuộc tính hoặc trigger mà Terraform theo dõi thì thay đổi mới ảnh hưởng đến graph/kế hoạch tương ứng.

Với file cấu hình do ứng dụng sử dụng, hãy xác định chủ sở hữu: Terraform, công cụ quản lý cấu hình, pipeline đóng gói artifact hay ứng dụng. Tránh để nhiều công cụ cùng ghi một file. Nếu file được tạo trong CI, lưu nó như artifact có phiên bản và truyền qua cơ chế artifact của pipeline thay vì giả định nó tồn tại trên mọi runner.

## Phụ thuộc vào tài nguyên ngoài phạm vi quản lý

Không phải mọi tài nguyên mà một hệ thống cần đều nằm trong cùng một cấu hình hoặc state. Một VPC dùng chung, DNS zone, secret, IAM role, database do nhóm khác quản lý hoặc dịch vụ SaaS có thể nằm ngoài phạm vi của module hiện tại.

Các ví dụ thường gặp:

- Một subnet cần VPC đã được tạo bởi nhóm network.
- Một ứng dụng cần DNS record do nhóm platform quản lý.
- Một workload cần IAM role hoặc policy đã được phê duyệt ở hệ thống danh tính.
- Một dịch vụ cần secret hoặc certificate được cấp bởi secret manager.
- Một pipeline cần endpoint của database được quản lý trong một Terraform state khác.
- Một script cần API bên thứ ba hoạt động và có quyền truy cập hợp lệ.

Terraform không tự tạo được thứ tự giữa những thao tác thuộc các state độc lập hoặc hệ thống ngoài Terraform. Một tham chiếu đến giá trị đã biết không đảm bảo quy trình tạo ra giá trị đó đã chạy xong trong lần triển khai hiện tại.

### Dùng data source để đọc tài nguyên có sẵn

Nếu tài nguyên ngoài phạm vi đã tồn tại và provider có data source phù hợp, có thể truy vấn tài nguyên rồi tham chiếu thuộc tính:

```hcl
variable "shared_vpc_id" {
  type = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_subnet" "application" {
  vpc_id     = data.aws_vpc.shared.id
  cidr_block = "10.50.10.0/24"
}
```

Data source giúp xác nhận và đọc thông tin VPC hiện có. Resource subnet tham chiếu ID đã đọc nên Terraform biết subnet cần thông tin VPC. Data source không sở hữu vòng đời của VPC: nó không tạo, cập nhật hoặc xóa VPC đó.

Nếu data source cần đọc sau khi một resource khác được tạo hoặc cập nhật, có thể khai báo `depends_on` trên data source khi quan hệ đó thực sự tồn tại. Cần chú ý rằng Terraform có thể trì hoãn việc đọc data source đến apply nếu phụ thuộc chưa được biết ở plan; khi đó một số giá trị có thể chưa xác định trong plan.

Data source cũng không phải phép kiểm tra readiness tổng quát. Truy vấn thấy một đối tượng tồn tại không đồng nghĩa endpoint của nó đã hoạt động, quyền đã lan truyền hoặc ứng dụng phụ thuộc đã sẵn sàng. Hãy thêm phép kiểm tra đúng với điều kiện cần thiết.

### Tài nguyên thuộc Terraform state khác

Có thể chia hạ tầng thành nhiều state theo ranh giới sở hữu, môi trường hoặc quyền hạn. Ví dụ, nhóm network quản lý VPC và subnet; nhóm application quản lý workload. State của nhóm application có thể đọc một số output của state network thông qua `terraform_remote_state`:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  application_subnet_ids = data.terraform_remote_state.network.outputs.application_subnet_ids
}
```

Remote state data source đọc output đã được state network công bố. Nó không tự chạy `terraform apply` cho state network và cũng không tạo thứ tự triển khai giữa hai pipeline. Quy trình CI/CD hoặc hệ thống orchestration cần bảo đảm network được triển khai và output đã cập nhật trước khi application sử dụng chúng.

Quyền đọc remote state có thể rộng hơn quyền đọc riêng một output vì backend thường phải cấp quyền truy cập state object. Không đưa bí mật vào output chỉ để chia sẻ giữa state; cân nhắc secret manager hoặc API/service catalog có phân quyền phù hợp.

### Tích hợp dịch vụ bên ngoài

Khi phụ thuộc vào API, DNS, secret manager hoặc dịch vụ do hệ thống khác sở hữu, hãy xác định một hợp đồng tích hợp rõ:

- Định danh tài nguyên hoặc dịch vụ cần sử dụng.
- Endpoint/API và phương thức xác thực.
- Điều kiện sẵn sàng cần kiểm tra.
- Timeout, retry và cách phân loại lỗi.
- Người hoặc nhóm sở hữu tài nguyên.
- Cách nhận thông báo khi tài nguyên thay đổi hoặc bị thu hồi.

Nếu provider có data source hoặc resource phù hợp, ưu tiên dùng chúng để biểu diễn quan hệ. Nếu không, có thể đặt bước kiểm tra ở pipeline hoặc dùng một integration service được quản lý. Không nên để script tự suy đoán tài nguyên theo tên hoặc truy vấn một môi trường mặc định không được khai báo.

## Cách biểu diễn phụ thuộc ẩn

Có nhiều cách đưa quan hệ ẩn vào mô hình thực thi. Chọn cách phù hợp với loại dữ liệu và quyền sở hữu:

| Loại phụ thuộc | Cách biểu diễn nên ưu tiên | Lưu ý |
| --- | --- | --- |
| Tài nguyên do cùng cấu hình quản lý | Tham chiếu thuộc tính trực tiếp | Tạo phụ thuộc ngầm và truyền dữ liệu |
| Chỉ cần thứ tự, không có thuộc tính để tham chiếu | `depends_on` | Dùng có chủ đích; không thay thế readiness check |
| Tài nguyên đã tồn tại ngoài cấu hình | Data source hoặc input có xác thực | Chỉ đọc, không quản lý vòng đời đối tượng ngoài |
| Dữ liệu từ state khác | Output/remote state hoặc API chia sẻ | Pipeline phải điều phối thứ tự giữa các state |
| File được tạo trong cùng môi trường thực thi | Resource quản lý file và tham chiếu/depends_on | Xác nhận runner có chung filesystem |
| File/artifact qua nhiều job CI | Artifact store của pipeline | Dùng phiên bản hoặc checksum ổn định |
| Tác vụ CLI/API đặc thù | Script được điều phối rõ và có trigger/đầu vào | Bảo đảm idempotence, timeout và logging |
| Dịch vụ phải đạt readiness | Waiter, polling hoặc health check | Kiểm tra điều kiện thực tế thay vì chỉ chờ thứ tự |

Không phải phụ thuộc nào cũng cần một resource Terraform. Một số quan hệ phù hợp hơn ở cấp pipeline hoặc hợp đồng dịch vụ. Mục tiêu là để nơi thực thi chịu trách nhiệm có đủ thông tin để chờ đúng điều kiện và dừng an toàn khi phụ thuộc không đáp ứng.

## `depends_on` nên dùng khi nào?

Tham chiếu trực tiếp thường tốt hơn vì thể hiện cả thứ tự và dữ liệu cần thiết. `depends_on` phù hợp khi có quan hệ hành vi nhưng không có thuộc tính nào được tham chiếu trong biểu thức.

Ví dụ, một policy được tạo trước khi script kiểm tra quyền truy cập, nhưng script chỉ dùng thông tin xác thực và không đọc thuộc tính policy:

```hcl
resource "aws_iam_role_policy" "app_access" {
  name = "app-access"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = "arn:aws:s3:::company-artifacts/*"
    }]
  })
}

resource "terraform_data" "verify_access" {
  depends_on = [aws_iam_role_policy.app_access]

  provisioner "local-exec" {
    command = "${path.module}/scripts/verify-access.sh"
  }
}
```

Quan hệ này giúp Terraform sắp xếp bước kiểm tra sau policy. Tuy nhiên, IAM policy có thể cần thời gian để lan truyền. Script vẫn nên thực hiện kiểm tra có retry và timeout thay vì chỉ gọi API một lần ngay sau khi resource hoàn tất.

Tránh dùng `depends_on` rộng cho cả module nếu chỉ một resource cụ thể cần chờ. Phụ thuộc quá rộng có thể khiến Terraform trì hoãn data source, làm nhiều giá trị trở thành unknown trong plan và khiến kế hoạch kém chính xác. Khai báo cạnh phụ thuộc gần nơi cần thiết nhất.

## Kiểm tra và chẩn đoán phụ thuộc bị thiếu

Khi gặp lỗi lúc apply, hãy xác định liệu nguyên nhân có phải thứ tự thực thi sai hay không. Dấu hiệu thường gặp:

- Script báo không tìm thấy file dù bước tạo file có trong cùng cấu hình.
- API trả `NotFound`, `AccessDenied` hoặc trạng thái chưa sẵn sàng ngay sau khi resource khác báo thành công.
- Chạy lại plan/apply thì thành công mà không sửa mã, cho thấy có thể tồn tại race condition hoặc độ trễ lan truyền.
- Một job CI chạy độc lập thành công, nhưng khi chạy song song với job khác lại thất bại.
- Thay đổi output ở state khác không được phản ánh vì pipeline tiêu thụ output cũ.
- `terraform graph` không thể hiện quan hệ mà nhóm nghĩ đã được thiết lập vì quan hệ đó chỉ tồn tại trong script hoặc quy ước thủ công.

Quy trình chẩn đoán:

1. Xác định bước thất bại và dữ liệu/tài nguyên mà bước đó cần.
2. Tìm nguồn cung cấp dữ liệu: resource cùng state, data source, file cục bộ, biến môi trường, state khác hay hệ thống ngoài.
3. Kiểm tra graph hiện tại bằng `terraform graph` hoặc plan để xem cạnh phụ thuộc đã được thể hiện chưa.
4. Kiểm tra script và pipeline xem có đọc file, gọi CLI/API hoặc dùng output bên ngoài mà không khai báo điều kiện chờ không.
5. Bổ sung tham chiếu, `depends_on`, data source, artifact dependency hoặc stage gate phù hợp.
6. Thêm readiness check, timeout và retry có giới hạn nếu phụ thuộc có tính bất đồng bộ.
7. Chạy lại trong môi trường thử nghiệm, gồm cả trường hợp chạy song song và trường hợp dependency chưa sẵn sàng.

`terraform graph` hữu ích để quan sát quan hệ mà Terraform biết, nhưng không thể tự phát hiện logic ẩn bên trong script hay hệ thống ngoài. Cần kết hợp review mã script, sơ đồ pipeline và tài liệu về ranh giới sở hữu tài nguyên.

## Tổ chức phụ thuộc qua CI/CD

Khi hạ tầng được chia thành nhiều state hoặc repository, thứ tự phụ thuộc thường phải được thể hiện ở pipeline. Ví dụ:

```mermaid
flowchart TD
    A[Pipeline Network] --> B[Apply network state]
    B --> C[Publish network outputs]
    C --> D[Pipeline Application]
    D --> E[Read outputs and validate dependencies]
    E --> F[Plan and review application state]
    F --> G[Apply application state]
    G --> H[Deploy workload]
    H --> I[Readiness and smoke tests]
```

Trong mô hình này, pipeline application chỉ bắt đầu sau khi network state đã được cập nhật và công bố output. Bước validate kiểm tra các tài nguyên bên ngoài cần thiết; bước apply application quản lý các tài nguyên thuộc state ứng dụng. Các pipeline nên truyền định danh phiên bản hoặc thông tin đầu ra có thể truy vết để tránh tiêu thụ nhầm output cũ.

Nếu hai nhóm có lịch phát hành độc lập, cần định nghĩa hợp đồng tương thích. Ví dụ, nhóm network thông báo trước khi thay subnet hoặc route; nhóm application xác nhận khả năng tương thích trước khi thay đổi được áp dụng. Không nên dựa vào một lần đọc remote state ngẫu nhiên để thay thế quy trình thay đổi giữa các nhóm.

## Những sai lầm thường gặp

- **Cho rằng Terraform đọc được nội dung script.** Công cụ không tự suy luận lệnh CLI/API hoặc file mà script sử dụng.
- **Cho rằng đường dẫn file trong chuỗi lệnh tạo phụ thuộc.** Một chuỗi như `generated/config.env` không phải tham chiếu đến resource tạo file.
- **Dùng `depends_on` để giải quyết mọi vấn đề readiness.** Thứ tự chạy không đảm bảo dịch vụ đã lan truyền cấu hình hoặc chấp nhận kết nối.
- **Dùng `templatefile` để đọc file sẽ được tạo trong cùng apply.** Hàm đọc file trong giai đoạn đánh giá cấu hình; nó không đợi resource tạo file.
- **Coi data source là quyền sở hữu tài nguyên.** Data source chỉ đọc thông tin; nó không quản lý vòng đời đối tượng được truy vấn.
- **Coi remote state là orchestration.** Remote state đọc output; pipeline vẫn cần bảo đảm state nguồn được cập nhật trước.
- **Giả định file cục bộ tồn tại trên mọi runner.** Filesystem của job hoặc máy thực thi có thể khác nhau.
- **Để script và Terraform cùng quản lý một tài nguyên.** Hai nguồn điều khiển có thể ghi đè lẫn nhau và tạo drift.
- **Bỏ qua timeout và retry.** Phụ thuộc bất đồng bộ cần điều kiện chờ có giới hạn và cách xử lý lỗi rõ ràng.

## Bài tập tự kiểm tra

Một cấu hình có ba bước: Terraform tạo database; script `generate-env.sh` đọc endpoint và ghi `runtime.env`; script `deploy.sh` đọc file đó để triển khai ứng dụng. Ngoài ra, database cần một secret do nhóm bảo mật quản lý ở hệ thống khác.

Hãy xác định các quan hệ chưa được biểu diễn và cách xử lý:

| Quan hệ | Có thể bị ẩn ở đâu? | Cách làm rõ |
| --- | --- | --- |
| Database phải sẵn sàng trước khi tạo file | Script có thể tự truy vấn API | Truyền endpoint qua output/biến và tạo tham chiếu; chờ readiness nếu cần |
| File `runtime.env` phải tồn tại trước deploy | Đường dẫn chỉ nằm trong lệnh shell | Quản lý file bằng resource/artifact và khai báo phụ thuộc giữa các bước |
| Secret phải tồn tại và có quyền đọc | Secret thuộc hệ thống ngoài | Dùng data source/API hoặc stage kiểm tra; không ghi secret vào state/log nếu không cần |
| Runner deploy phải nhận đúng file | Hai job có filesystem riêng | Lưu và tải artifact có phiên bản qua CI/CD |

Một thiết kế tốt sẽ truyền endpoint qua đầu ra có cấu trúc, lấy secret bằng danh tính được cấp quyền, lưu file cấu hình như artifact nếu cần và đặt stage deploy sau khi các điều kiện phụ thuộc đã đạt. Nếu dùng script trong Terraform, cần biểu diễn quan hệ với graph và bảo đảm script chạy lặp an toàn.

Khi rà soát một cấu hình IaC, hãy lần theo mọi đầu vào mà resource hoặc script sử dụng: thuộc tính resource, biến môi trường, file, CLI/API, state khác và dịch vụ ngoài. Nếu một bước cần dữ liệu hoặc trạng thái do bước khác tạo ra, hãy làm rõ quan hệ đó trong cấu hình hoặc pipeline. Đồ thị phụ thuộc đầy đủ giúp trình tự thực thi phản ánh đúng hệ thống thực tế và giảm lỗi do chạy quá sớm.
