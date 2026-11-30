# Quản lý quyền truy cập, danh tính dịch vụ và thông tin khởi tạo

## Mục tiêu

Một máy ảo hoặc workload cần danh tính để gọi API cloud, đọc secret, ghi log, truy cập object storage hoặc kết nối dịch vụ nội bộ. Đồng thời, khi máy được tạo, nó thường cần một số bước khởi tạo như cài agent, tạo thư mục, cấu hình service và đăng ký health check. Nếu dùng access key dài hạn, mật khẩu hoặc private key nhúng trực tiếp vào Terraform hay user data, những thông tin này có thể xuất hiện trong state, plan, metadata, log hoặc bản sao lưu.

Terraform có thể tạo service identity, gán policy và liên kết danh tính đó với compute resource. Hạ tầng nên cấp danh tính cho workload để workload lấy credential tạm thời từ metadata service hoặc cơ chế federation của nền tảng. Thông tin khởi tạo nên mô tả cách cài đặt và cấu hình không bí mật; secret được lấy lúc runtime từ secret manager bằng quyền tối thiểu.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Máy chủ và lưu trữ`, bài này tập trung quản lý quyền truy cập, danh tính dịch vụ và dữ liệu bootstrap để compute resource có thể khởi động an toàn và chỉ được phép truy cập đúng tài nguyên cần thiết.

Sau khi hoàn thành, bạn có thể:

- Phân biệt danh tính con người, danh tính pipeline và danh tính workload.
- Giải thích vai trò, policy, service account, managed identity và instance profile.
- Cấp quyền theo nguyên tắc least privilege và giới hạn theo resource/action.
- Gắn danh tính dịch vụ vào máy ảo hoặc workload bằng Terraform.
- Để ứng dụng lấy credential ngắn hạn thay vì lưu access key dài hạn.
- Thiết kế user data/cloud-init để khởi tạo máy mà không nhúng secret.
- Tách cấu hình bootstrap khỏi secret và dữ liệu nhạy cảm.
- Hiểu rủi ro của SSH key, provisioner, metadata và log khởi tạo.
- Quản lý rotation, revoke và thay đổi quyền của service identity.
- Kiểm tra quyền truy cập, bootstrap status và state trước khi apply production.

## Ba loại danh tính trong quy trình hạ tầng

Một hệ thống thường có nhiều identity khác nhau. Không nên dùng chung một credential cho người vận hành, CI pipeline và ứng dụng đang chạy.

| Danh tính | Ai hoặc thành phần sử dụng? | Ví dụ | Quyền điển hình |
|---|---|---|---|
| Human identity | Developer, operator, administrator | SSO user, federated role | Đăng nhập, review, vận hành theo vai trò |
| CI/CD identity | Pipeline tạo plan/apply hoặc triển khai image | OIDC federated role, service principal | Đọc state, gọi API Terraform hoặc triển khai theo môi trường |
| Workload identity | Ứng dụng chạy trên VM/container/function | Instance role, managed identity, service account | Đọc một secret, ghi log hoặc truy cập một bucket |

Workload identity là danh tính mà ứng dụng sử dụng khi chạy. Terraform tạo và gắn danh tính đó vào compute resource, còn nền tảng cloud cấp credential tạm thời cho workload khi nó cần gọi API. Ứng dụng không cần biết hoặc lưu access key dài hạn.

### Tách quyền theo vai trò

- Developer cần quyền đọc cấu hình và xem plan; không mặc định cần quyền đọc secret production.
- CI plan identity cần quyền đọc state và đọc tài nguyên theo phạm vi workspace; không nhất thiết có quyền ghi hạ tầng.
- CI apply identity cần quyền ghi đúng account/project và state đã được phê duyệt.
- Workload identity chỉ cần quyền runtime của ứng dụng, ví dụ đọc một secret hoặc ghi vào một log group.
- Security/platform administrator quản lý policy, trust relationship, key và audit.

Nếu một ứng dụng bị xâm nhập, phạm vi thiệt hại phụ thuộc quyền của workload identity. Một role có quyền quản trị toàn account biến sự cố ứng dụng thành sự cố toàn môi trường. Vì vậy, hãy giới hạn từng identity theo service, môi trường và resource cụ thể.

## Service identity, role và policy

Tên gọi khác nhau giữa các cloud, nhưng các thành phần thường có ý nghĩa tương tự:

| Khái niệm | AWS | Azure | Google Cloud |
|---|---|---|---|
| Danh tính workload | IAM role gắn với compute | Managed identity | Service account hoặc Workload Identity |
| Quyền truy cập | IAM policy | Azure RBAC role assignment | IAM role binding |
| Credential runtime | Temporary STS credentials qua instance metadata | Token từ managed identity endpoint | Credential ngắn hạn qua metadata server hoặc federation |
| Gắn với compute | Instance profile | System-assigned/user-assigned identity | Service account gắn vào VM/workload |

Một service identity thường có hai phần cần phân biệt:

1. **Trust relationship:** xác định ai hoặc dịch vụ nào được phép nhận/đóng vai danh tính.
2. **Permission policy:** xác định danh tính đó được làm gì trên tài nguyên nào.

Trust policy đúng không có nghĩa permission policy đã an toàn. Ngược lại, policy giới hạn tốt cũng vô ích nếu trust relationship cho phép một principal không mong muốn nhận role.

## Nguyên tắc least privilege

Least privilege có nghĩa chỉ cấp đúng quyền, trên đúng tài nguyên, trong đúng thời gian cần thiết. Khi thiết kế policy, kiểm tra ít nhất bốn chiều:

- **Principal:** identity nào được dùng?
- **Action:** API action nào được phép?
- **Resource:** quyền áp dụng cho resource ARN/ID nào?
- **Condition:** có thể giới hạn theo account, region, tag, network, encryption context hoặc thời gian không?

Ví dụ một ứng dụng chỉ cần đọc một secret:

```hcl
resource "aws_iam_role_policy" "read_database_secret" {
  name = "read-orders-database-secret"
  role = aws_iam_role.application.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = var.database_secret_arn
    }]
  })
}
```

Policy chỉ cho phép đọc secret có ARN được truyền vào. Nếu secret được mã hóa bằng customer-managed KMS key, workload có thể cần quyền `kms:Decrypt` trên đúng key và key policy phải cho phép principal đó. Không cấp `secretsmanager:*`, `kms:*` hoặc `Resource = "*"` nếu ứng dụng chỉ cần một secret cụ thể.

### Quyền đọc và quyền ghi

Tách quyền read/write khi có thể. Một ứng dụng chỉ đọc cấu hình không cần quyền xóa secret; một agent chỉ ghi log không cần quyền đọc database. Với CI/CD, tách plan role và apply role để job tạo plan không thể tự ý thay đổi hạ tầng.

### Phân tách môi trường

Không dùng chung một service identity production cho development và staging. Tách account/project, role, secret và resource scope giúp tránh việc workload ở môi trường thấp truy cập dữ liệu production.

### Không dùng wildcard theo thói quen

Wildcard trong `Action` hoặc `Resource` làm tăng phạm vi quyền. Nếu cần wildcard do số lượng resource động, giới hạn bằng path, prefix, tag condition hoặc account boundary. Review policy sau mỗi lần thêm quyền và loại bỏ quyền không còn sử dụng.

## Gắn IAM role vào EC2 bằng Terraform

Với AWS, EC2 instance thường nhận IAM role thông qua instance profile. Ứng dụng trong instance sử dụng AWS SDK credential provider chain để lấy temporary credentials từ instance metadata service (IMDS), thay vì đọc access key từ file cấu hình.

### Tạo trust policy cho EC2

```hcl
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "application" {
  name               = "orders-application-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_instance_profile" "application" {
  name = "orders-application-profile"
  role = aws_iam_role.application.name
}
```

Trust policy cho phép EC2 service assume role. Instance profile là cơ chế gắn role vào EC2 instance. Không đặt access key trong `aws_instance`, user data hoặc file cấu hình ứng dụng.

### Gắn role cho compute resource

```hcl
resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  iam_instance_profile        = aws_iam_instance_profile.application.name
  associate_public_ip_address = false

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  user_data = templatefile("${path.module}/cloud-init.yaml.tftpl", {
    application_name = "orders-api"
    log_level        = var.log_level
  })
}
```

Ví dụ yêu cầu IMDSv2 bằng token và giới hạn hop limit cho metadata endpoint. Giá trị hop limit cần được kiểm tra theo kiến trúc mạng/container của workload; không tăng tùy tiện. `user_data` chỉ truyền cấu hình không bí mật.

### Ứng dụng lấy credential lúc runtime

Ứng dụng nên sử dụng AWS SDK mặc định hoặc credential provider chain. SDK tự lấy temporary credentials từ instance profile và làm mới theo vòng đời credential. Không tự đọc token metadata rồi ghi vào log, không lưu credential vào file `.env`, và không copy temporary credentials sang máy khác.

Nếu workload cần đọc secret:

1. Terraform tạo role và policy cho phép đọc đúng secret ARN.
2. EC2 nhận role qua instance profile.
3. Ứng dụng dùng SDK gọi Secrets Manager khi khởi động hoặc khi cần.
4. Secret được giữ trong memory theo thời gian tối thiểu và không ghi ra log.
5. Secret manager/credential rotation cập nhật giá trị; ứng dụng có cơ chế refresh hoặc restart phù hợp.

Terraform quản lý quyền và tham chiếu secret; ứng dụng lấy giá trị secret khi chạy. Cách này tránh đưa secret value vào Terraform variable, data source hoặc state nếu không cần thiết.

## Managed identity trên Azure

Azure Managed Identity cho phép workload nhận token từ nền tảng mà không phải lưu client secret trong cấu hình. Có hai loại phổ biến:

- **System-assigned:** vòng đời identity gắn với resource; xóa resource thì identity cũng bị xóa.
- **User-assigned:** identity tồn tại độc lập và có thể gắn vào nhiều resource theo thiết kế.

Ví dụ tạo Linux VM với system-assigned identity và cấp quyền đọc một secret trong Key Vault:

```hcl
resource "azurerm_linux_virtual_machine" "application" {
  name                = "orders-api"
  resource_group_name = var.resource_group_name
  location            = var.location
  size                = var.vm_size
  admin_username      = var.admin_username

  network_interface_ids = [azurerm_network_interface.application.id]

  identity {
    type = "SystemAssigned"
  }

  admin_ssh_key {
    username   = var.admin_username
    public_key = var.admin_ssh_public_key
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Premium_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts"
    version   = "latest"
  }
}

resource "azurerm_role_assignment" "read_secret" {
  scope                = var.key_vault_secret_scope
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_linux_virtual_machine.application.identity[0].principal_id
}
```

Đây là ví dụ minh họa; cần khóa phiên bản AzureRM provider và xác minh role phù hợp với mô hình permission của Key Vault đang dùng. Scope nên là secret hoặc vault cần thiết, không mặc định gán role ở subscription nếu workload chỉ cần một secret.

Ứng dụng trong VM dùng Azure Identity SDK/Managed Identity credential để lấy token. Không tạo client secret cho ứng dụng nếu managed identity đáp ứng được yêu cầu.

## Service account trên Google Cloud

Google Cloud cho phép gắn service account vào Compute Engine VM hoặc workload. VM dùng metadata server để lấy access token ngắn hạn cho service account được gắn.

Ví dụ tạo service account và cấp quyền đọc secret:

```hcl
resource "google_service_account" "application" {
  account_id   = "orders-application"
  display_name = "Orders application workload identity"
}

resource "google_secret_manager_secret_iam_member" "read_database_secret" {
  project   = var.project_id
  secret_id = var.database_secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.application.email}"
}
```

Gắn service account vào Compute Engine VM:

```hcl
resource "google_compute_instance" "application" {
  name         = "orders-api"
  machine_type = var.machine_type
  zone         = var.zone

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
    }
  }

  network_interface {
    network = var.network_name
  }

  service_account {
    email  = google_service_account.application.email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}
```

OAuth scope `cloud-platform` cho phép VM gọi các API thuộc scope này, nhưng quyền thực tế vẫn bị giới hạn bởi IAM roles gắn với service account. Hãy cấp IAM role hẹp như `roles/secretmanager.secretAccessor` trên đúng secret thay vì cấp quyền project-wide không cần thiết. Không tải service account key JSON xuống máy ảo nếu workload có thể sử dụng attached service account hoặc Workload Identity Federation.

Với GKE, ưu tiên Workload Identity Federation for GKE để gắn Kubernetes ServiceAccount với Google Cloud IAM principal theo mapping được quản lý. Điều này giúp mỗi workload có identity riêng mà không cần mount key JSON vào Pod.

## Thông tin khởi tạo: user data và cloud-init

Khi compute instance khởi động lần đầu, nền tảng có thể cung cấp dữ liệu bootstrap như script, cloud-config, hostname, package list hoặc cấu hình service. Trên nhiều cloud, dữ liệu này được gọi là user data, custom data hoặc startup script.

Bootstrap nên thực hiện các tác vụ có thể lặp lại an toàn:

- Cài package và agent từ repository đã được phê duyệt.
- Tạo thư mục và file cấu hình không bí mật.
- Cấu hình quyền file, systemd unit và service.
- Đăng ký monitoring/logging agent.
- Cấu hình ứng dụng lấy secret qua workload identity.
- Ghi nhận trạng thái bootstrap và báo health check.

Bootstrap không nên chứa password, token, private key hoặc access key. User data thường có thể được đọc qua API/console/metadata theo quyền của nền tảng và có thể được lưu trong Terraform state hoặc log. Đánh dấu một biến là `sensitive` không tự mã hóa user data.

### Ví dụ cloud-init không chứa secret

File `cloud-init.yaml.tftpl`:

```yaml
#cloud-config
package_update: true
packages:
  - curl
  - jq

write_files:
  - path: /etc/orders-api/app.env
    owner: root:root
    permissions: "0640"
    content: |
      APP_NAME=${application_name}
      LOG_LEVEL=${log_level}

runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, orders-api]
  - [systemctl, start, orders-api]
```

File này chỉ chứa tên ứng dụng và mức log. Ứng dụng lấy database password hoặc API token từ secret manager khi chạy bằng identity được gắn vào VM. Trong ví dụ thực tế, cần cài đặt service unit và application package trước khi enable/start; bootstrap phải xử lý lỗi và retry phù hợp.

### Bootstrap phải idempotent

Idempotent có nghĩa chạy lại bước cấu hình không làm hệ thống rơi vào trạng thái sai hoặc tạo tác dụng phụ lặp lại. Ví dụ:

- Tạo thư mục bằng lệnh tương đương `mkdir -p`.
- Kiểm tra package đã cài trước khi cài lại nếu package manager không bảo đảm idempotence.
- Dùng configuration management để quản lý file/service state.
- Không tạo user, credential hoặc resource trùng mỗi lần script chạy.
- Ghi trạng thái hoàn tất sau khi từng bước đã thành công.
- Dùng retry có giới hạn cho thao tác phụ thuộc network.

Terraform không tự bảo đảm user data chỉ chạy một lần theo mọi nền tảng. Hành vi khi instance reboot, thay user data hoặc thay resource phụ thuộc provider và cloud. Hãy thiết kế script dựa trên semantics thực tế và kiểm tra log bootstrap trên máy.

## Tách bootstrap khỏi secret

Một anti-pattern là nội suy secret vào user data:

```hcl
# Không nên: secret có thể được lưu trong state, plan và metadata.
resource "aws_instance" "unsafe" {
  ami           = var.ami_id
  instance_type = var.instance_type

  user_data = <<-EOF
    #!/bin/bash
    export DATABASE_PASSWORD="${var.database_password}"
    ./start-application.sh
  EOF
}
```

Ngay cả khi `var.database_password` có `sensitive = true`, giá trị vẫn có thể đi vào thuộc tính `user_data`, Terraform state, plan hoặc API metadata. Sensitive chủ yếu che output hiển thị; nó không biến user data thành secret store.

Thiết kế an toàn hơn:

1. Terraform tạo service identity và quyền đọc đúng secret.
2. Terraform truyền secret ARN/ID hoặc tên tham chiếu không bí mật vào bootstrap.
3. Instance khởi động và lấy credential ngắn hạn từ metadata identity.
4. Ứng dụng gọi secret manager để lấy secret khi runtime.
5. Secret không được ghi vào stdout, file world-readable hoặc crash report.

Nếu nền tảng hỗ trợ ephemeral credential hoặc secret injection qua hệ thống runtime, ưu tiên cơ chế đó. Nếu một secret buộc phải được provision ở bước Terraform, kiểm tra provider có write-only argument phù hợp và bảo vệ state/plan theo yêu cầu.

## Truy cập metadata service an toàn

Metadata service có thể cung cấp instance identity, network metadata và temporary credentials. Vì credential metadata có thể cấp quyền cho workload, phải hạn chế đường truy cập:

- Bật phiên bản metadata yêu cầu token nếu nền tảng hỗ trợ (ví dụ AWS IMDSv2).
- Giới hạn hop limit và network path phù hợp với kiến trúc container.
- Không expose metadata endpoint qua proxy hoặc application endpoint công khai.
- Chặn truy cập metadata từ workload không được phép nếu nền tảng hỗ trợ.
- Không ghi token metadata hoặc credential trả về vào log.
- Không chuyển credential sang process/host khác ngoài phạm vi workload.
- Dùng SDK chính thức để tự xử lý credential refresh và endpoint.

Nếu chạy nhiều container trên cùng VM, cần đánh giá liệu một container bị xâm nhập có thể lấy role credential dùng chung hay không. Khi cần ranh giới identity riêng cho từng workload, dùng platform hỗ trợ workload identity cấp Pod/container thay vì một role chung cho cả host.

## Truy cập máy chủ: SSH key và phương án không cần key dài hạn

Một số hệ thống vẫn cần SSH để debug hoặc bootstrap. Không đặt private key trong HCL, `.tfvars`, repository hoặc user data. Terraform có thể quản lý public key hoặc tham chiếu identity, còn private key phải được cấp và lưu trong hệ thống credential được bảo vệ.

Ưu tiên:

- AWS Systems Manager Session Manager thay cho SSH inbound khi phù hợp.
- Azure Bastion hoặc cơ chế truy cập có kiểm soát của tổ chức.
- Google Cloud OS Login hoặc IAP TCP forwarding.
- SSH certificate/key ngắn hạn được cấp theo danh tính người dùng.
- Just-in-time access với approval và audit.

Nếu phải dùng SSH key:

- Mỗi người hoặc workload có key riêng.
- Public key được gắn vào đúng user/host cần thiết.
- Private key không xuất hiện trong state hoặc log.
- Thu hồi key khi người dùng/workload không còn cần quyền.
- Không chia sẻ một private key tĩnh giữa nhiều môi trường.
- Giới hạn network source, user, command và thời hạn nếu có thể.

## Provisioner và bootstrap script

Terraform provisioner như `local-exec`, `remote-exec` hoặc `file` có thể thực thi lệnh hoặc sao chép file trong quá trình resource lifecycle. Provisioner làm tăng phụ thuộc vào runner, kết nối SSH/WinRM và xử lý lỗi. Ưu tiên cloud-init, image baking, configuration management hoặc cơ chế native của cloud trước khi dùng provisioner.

Nếu phải dùng provisioner:

- Không nội suy password/token vào command line.
- Không bật shell tracing (`set -x`) ở đoạn xử lý secret.
- Truyền thông tin không bí mật qua environment hoặc file cấu hình được bảo vệ.
- Giữ stdout/stderr tối giản và không in environment.
- Dùng credential ngắn hạn, giới hạn quyền và thu hồi sau tác vụ.
- Hiểu rằng việc cancel provisioner không bảo đảm rollback những thao tác đã hoàn tất.

Provisioner không nên là nơi cấp credential lâu dài cho ứng dụng. Hãy dùng workload identity và secret manager ở runtime.

## Terraform state, plan và thông tin khởi tạo

Các thuộc tính sau có thể xuất hiện trong Terraform state/plan hoặc API metadata tùy resource/provider:

- User data/custom data và cloud-init payload.
- Tên service account, role ARN, principal ID và policy document.
- SSH public key và một số thông tin kết nối.
- Secret value nếu được truyền vào thuộc tính thông thường hoặc data source.
- Environment variable, startup script hoặc template đã render.

Public key, role ID và secret reference thường không phải secret như private key/password, nhưng vẫn có thể là metadata nội bộ. Phân loại theo chính sách tổ chức.

Biện pháp bảo vệ:

1. Mã hóa backend state và plan artifact.
2. Giới hạn quyền đọc state theo workspace/môi trường.
3. Không output secret hoặc toàn bộ user data nếu không cần.
4. Bảo vệ log bootstrap và serial console output.
5. Đặt retention cho plan, artifact, cloud-init log và backup.
6. Review thay đổi IAM policy như thay đổi bảo mật trọng yếu.
7. Audit thao tác assume role, đọc secret và thay đổi permission.

## Rotation và thu hồi danh tính

Danh tính và quyền truy cập cũng có vòng đời. Khi workload đổi chủ, bị xâm nhập hoặc ngừng hoạt động, cần thu hồi quyền phù hợp:

- Gỡ role/managed identity/service account khỏi compute resource nếu không còn cần.
- Xóa role assignment hoặc IAM binding không còn dùng.
- Rotate/revoke access key tĩnh nếu từng được sử dụng; ưu tiên loại bỏ hẳn key tĩnh.
- Rotate secret trong secret manager và cập nhật ứng dụng để refresh.
- Thu hồi SSH key/certificate và session.
- Kiểm tra audit log để xác định identity đã truy cập tài nguyên nào.
- Xóa service identity cũ sau khi xác nhận không còn dependency.

Không xóa role chỉ vì một instance bị thay thế nếu identity đó còn được workload khác sử dụng. Với user-assigned identity hoặc service account dùng chung, kiểm tra consumer trước khi thay đổi.

### Thay đổi quyền có kiểm soát

Khi mở rộng permission:

1. Xác định API action và resource scope chính xác.
2. Cập nhật policy bằng Terraform.
3. Review plan và policy diff.
4. Apply theo approval phù hợp.
5. Kiểm tra workload thực sự cần và chỉ dùng quyền mới đó.
6. Theo dõi audit log và loại bỏ quyền thừa.

Khi thu hẹp permission, kiểm tra dependency và log sử dụng trước khi xóa để tránh gián đoạn. Không giữ quyền rộng vô thời hạn chỉ vì lo một tác vụ cũ có thể cần.

## Kiểm tra sau khi khởi tạo

Một VM ở trạng thái `running` chưa chắc bootstrap thành công hoặc identity hoạt động đúng. Cần kiểm tra theo nhiều lớp:

| Lớp | Điều cần xác minh | Ví dụ bằng chứng |
|---|---|---|
| Compute | Instance đã tạo và gắn đúng network/profile | Resource attributes và cloud inventory |
| Identity | Role/service account/managed identity đúng principal | Instance profile, principal ID, attached identity |
| Permission | Chỉ có action/resource cần thiết | IAM policy review, role assignment và policy simulation |
| Metadata | Endpoint/token requirement đúng | IMDS settings hoặc workload identity configuration |
| Bootstrap | Script/cloud-init chạy hết và không có lỗi | Cloud-init status, startup logs, systemd status |
| Secret access | Workload đọc đúng secret bằng identity của nó | Audit log secret manager và application health |
| Logging | Không có secret trong output | Log review và masking/retention settings |
| Network | Chỉ endpoint cần thiết có thể truy cập | Security group, firewall, route và egress policy |

Không in credential để chứng minh identity hoạt động. Dùng API identity introspection an toàn, audit log hoặc kiểm tra một thao tác read-only có kết quả không nhạy cảm.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Ứng dụng không lấy được credential | Role chưa gắn, instance profile sai hoặc metadata endpoint bị chặn | Kiểm tra attachment, trust relationship và metadata configuration |
| `AccessDenied` khi đọc secret | Policy thiếu action/resource hoặc KMS key policy chưa cho phép | Xác minh ARN, action và quyền decrypt trên đúng key |
| Workload đọc được quá nhiều secret | Policy dùng wildcard hoặc role chia sẻ quá rộng | Thu hẹp resource scope, tách identity theo service/environment |
| Managed identity chưa có quyền ngay sau tạo | Role assignment chưa hoàn tất hoặc propagation delay | Kiểm tra dependency, retry có giới hạn và xác minh principal ID |
| Cloud-init thất bại | Package repository/network unavailable, script không idempotent hoặc sai format | Kiểm tra cloud-init logs, dependency network và chạy lại an toàn |
| Thay user data nhưng instance không cập nhật như mong đợi | Provider/cloud có semantics replace hoặc update riêng | Kiểm tra provider docs và plan; chọn lifecycle phù hợp |
| Secret xuất hiện trong state | Secret được nội suy vào user data/resource argument hoặc data source | Rotate secret, loại bỏ khỏi cấu hình và bảo vệ/đánh giá state history |
| SSH không truy cập được | Network rule, key/user hoặc access path sai | Kiểm tra firewall, public key, Bastion/Session Manager và audit |
| Container lấy được host credential ngoài ý muốn | Metadata endpoint dùng chung hoặc hop limit quá rộng | Cô lập workload, giới hạn metadata access và dùng identity riêng |
| Policy update làm ứng dụng lỗi | Permission bị thu hẹp trước khi kiểm tra dependency | Đọc audit usage, rollout theo giai đoạn và có rollback plan |
| Instance chạy nhưng service không healthy | Bootstrap chỉ tạo VM, chưa bảo đảm service khởi động | Kiểm tra systemd/application logs, health check và readiness |

## Checklist review identity và bootstrap

- [ ] Human, CI/CD và workload identities được tách riêng.
- [ ] Mỗi workload có role/service account/managed identity theo nhu cầu riêng.
- [ ] Trust relationship chỉ cho principal/service cần thiết assume identity.
- [ ] IAM policy giới hạn action, resource và condition.
- [ ] Không dùng access key dài hạn trong HCL, tfvars, user data hoặc repository.
- [ ] Compute resource được gắn identity bằng instance profile/managed identity/service account.
- [ ] Metadata service được bảo vệ; token/hop limit được cấu hình theo kiến trúc.
- [ ] Ứng dụng dùng SDK hoặc identity library để lấy credential tạm thời.
- [ ] Secret được đọc từ secret manager ở runtime và không ghi vào log.
- [ ] User data/cloud-init chỉ chứa cấu hình không bí mật.
- [ ] Bootstrap script idempotent, có kiểm tra lỗi và health signal.
- [ ] Không dùng provisioner nếu có cơ chế native phù hợp hơn.
- [ ] SSH/private key được cấp ngắn hạn và có quy trình thu hồi.
- [ ] State, plan, user data và bootstrap logs được bảo vệ.
- [ ] Có rotation/revoke và audit cho identity, policy và secret.
- [ ] Đã kiểm tra quyền thực tế và bootstrap status sau khi tạo compute resource.

## Bài tự kiểm tra

1. Human identity, CI identity và workload identity khác nhau ở mục đích nào?
2. Trust policy khác permission policy như thế nào?
3. Vì sao EC2 nên dùng instance profile thay vì access key trong user data?
4. Managed identity trên Azure và service account trên Google Cloud giải quyết vấn đề gì?
5. Least privilege cần giới hạn những chiều nào của policy?
6. Vì sao user data có thể làm lộ secret dù variable được đánh dấu `sensitive`?
7. Bootstrap script cần idempotent để xử lý tình huống nào?
8. Metadata service có thể tạo rủi ro gì khi nhiều container dùng chung VM?
9. Khi nào nên dùng Session Manager/Bastion/OS Login thay cho SSH key tĩnh?
10. Khi thu hồi một service identity, cần kiểm tra gì để tránh gián đoạn workload khác?

Bạn hoàn thành bài khi có thể dùng Terraform tạo một compute resource với service identity quyền tối thiểu, thiết kế bootstrap không chứa secret, để ứng dụng lấy credential tạm thời và secret từ nền tảng, rồi xác minh identity, quyền, bootstrap status và log sau triển khai.

Trong Terraform, hãy để Terraform quản lý identity, policy và liên kết với compute resource; để cloud platform cấp credential tạm thời cho workload; và để user data/cloud-init chỉ thực hiện khởi tạo không bí mật. Không nhúng access key hoặc secret vào HCL, state, plan hay bootstrap payload. Tách quyền theo service và môi trường, giới hạn metadata access, kiểm tra bootstrap thực tế và duy trì quy trình rotation/revoke có audit.

## Tài liệu tham khảo

- [AWS: IAM roles for Amazon EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html)
- [AWS: Configure instance metadata options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [Azure: Managed identities for Azure resources](https://learn.microsoft.com/azure/active-directory/managed-identities-azure-resources/overview)
- [Google Cloud: Service accounts](https://cloud.google.com/iam/docs/service-accounts)
- [Terraform: Sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Provisioners](https://developer.hashicorp.com/terraform/language/resources/provisioners/syntax)
