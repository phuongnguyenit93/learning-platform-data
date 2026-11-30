# Sử dụng user data hoặc cloud-init cho khởi tạo phù hợp

## 1. Vai trò của user data và cloud-init

Khi tạo máy ảo, Terraform có thể khai báo CPU, memory, image, network interface và disk. Nhưng một instance vừa khởi động thường vẫn cần các bước cấu hình hệ điều hành và ứng dụng: cài package, tạo thư mục, ghi file cấu hình, bật service, đăng ký agent giám sát hoặc lấy cấu hình runtime.

Trên Amazon EC2, **user data** là cơ chế truyền dữ liệu hoặc script vào instance khi khởi chạy. Trên nhiều Linux image, **cloud-init** đọc user data và thực hiện các tác vụ khởi tạo theo các giai đoạn boot. User data là đầu vào; cloud-init là một trong những thành phần có thể diễn giải và thực thi đầu vào đó.

Các cơ chế này phù hợp với bootstrap ban đầu và cấu hình nhỏ, có thể lặp lại. Chúng không thay thế hoàn toàn image baking, configuration management hoặc hệ thống orchestration khi máy cần thay đổi cấu hình liên tục trong suốt vòng đời.

## 2. Chọn đúng công cụ cho từng lớp cấu hình

| Cơ chế | Phù hợp với | Ví dụ |
| --- | --- | --- |
| Machine image | Phần mềm nền tảng và cấu hình ổn định, dùng chung | OS đã vá, runtime, agent tiêu chuẩn |
| EC2 user data | Bootstrap theo instance hoặc lần khởi chạy | Ghi cấu hình môi trường, gọi script khởi tạo |
| cloud-init | Cấu hình Linux theo module và giai đoạn boot | Cài package, ghi file, tạo user, chạy lệnh |
| Configuration management | Cấu hình dài hạn, nhiều lần và có kiểm soát trạng thái | Ansible, Puppet, Chef hoặc công cụ nội bộ |
| Application deployment system | Phát hành và cập nhật ứng dụng | CI/CD, container platform, deployment agent |

Một mẫu kiến trúc thường dùng là bake phần mềm nền vào image, dùng cloud-init để cấu hình các giá trị theo môi trường và đăng ký máy vào hệ thống quản lý, sau đó để deployment system quản lý vòng đời ứng dụng.

Không nên đưa toàn bộ quá trình cài đặt lớn, tải nhiều gigabyte hoặc migration dữ liệu vào user data. Bootstrapping quá dài làm tăng thời gian instance sẵn sàng và khiến lỗi khởi động khó điều tra.

## 3. Vòng đời user data trên EC2

Trên Linux image có cloud-init, user data thường được xử lý trong các giai đoạn khởi động. Các module cloud-init có thể chạy ở các giai đoạn khác nhau, ví dụ nhận diện nguồn dữ liệu, cấu hình mạng, cấu hình hệ thống và giai đoạn cuối.

Với shell script user data thông thường, cloud-init thường thực thi script một lần cho mỗi instance. Việc reboot máy không đồng nghĩa script sẽ tự chạy lại. cloud-init có các cơ chế khác như per-boot hoặc boothook, nhưng chúng có semantics riêng và chỉ nên dùng khi thật sự cần.

Trên Windows EC2, cơ chế xử lý user data phụ thuộc image và agent như EC2Launch/EC2Launch v2. Không giả định cú pháp cloud-config của Linux sẽ chạy trực tiếp trên Windows. Hãy kiểm tra tài liệu image và agent đang dùng.

Điều cần nhớ:

- User data không phải một daemon giám sát cấu hình liên tục.
- Script chạy lần đầu có thể không chạy lại sau reboot.
- Thay đổi user data trong Terraform không có nghĩa cấu hình đã được áp dụng theo cách mong muốn trên instance đang chạy.
- Muốn thay đổi lặp lại và có thể hội tụ trạng thái, cần script idempotent hoặc công cụ cấu hình phù hợp.

## 4. Các định dạng user data phổ biến

cloud-init nhận diện định dạng nội dung dựa trên phần mở đầu và metadata của user data. Những định dạng thường gặp:

| Định dạng | Dấu hiệu | Công dụng |
| --- | --- | --- |
| Shell script | Bắt đầu bằng `#!` như `#!/bin/bash` | Chạy lệnh bootstrap tuần tự |
| cloud-config | Bắt đầu bằng `#cloud-config` | Khai báo package, file, user, service và lệnh |
| MIME multipart | Header MIME với nhiều part | Kết hợp cloud-config, shell script và nội dung khác |
| boothook | `#cloud-boothook` | Tác vụ rất sớm trong quá trình boot; cần hiểu rõ tần suất chạy |
| Include | `#include` | Lấy thêm nội dung từ nguồn được chỉ định; cần kiểm soát nguồn và tính sẵn sàng |

Chọn định dạng đơn giản nhất đáp ứng nhu cầu. Với nhiều file cấu hình và package, cloud-config thường dễ đọc và có cấu trúc hơn một shell script dài.

## 5. Shell script user data

Ví dụ script bootstrap một máy Linux cài Nginx:

```bash
#!/bin/bash
set -euo pipefail

if ! command -v nginx >/dev/null 2>&1; then
  if command -v dnf >/dev/null 2>&1; then
    dnf install -y nginx
  elif command -v yum >/dev/null 2>&1; then
    yum install -y nginx
  elif command -v apt-get >/dev/null 2>&1; then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y nginx
  else
    echo "Unsupported package manager" >&2
    exit 1
  fi
fi

systemctl enable nginx
systemctl start nginx
```

Script kiểm tra package trước khi cài để giảm thao tác lặp lại. Ví dụ vẫn cần được điều chỉnh theo Linux distribution, repository và cách quản lý package của tổ chức. `set -euo pipefail` giúp một số lỗi làm script dừng sớm, nhưng không thay thế kiểm tra kết quả từng bước.

Tránh giả định mọi image đều dùng cùng package manager hoặc tên service. Nếu dùng Amazon Linux, Ubuntu hoặc image tùy chỉnh, hãy kiểm tra package/service name trong image tương ứng.

## 6. cloud-config để khai báo package, file và service

cloud-config cho phép khai báo các bước cấu hình theo cấu trúc YAML:

```yaml
#cloud-config
package_update: true
packages:
  - nginx

write_files:
  - path: /etc/nginx/conf.d/health.conf
    owner: root:root
    permissions: '0644'
    content: |
      server {
        listen 8080;
        location /health {
          return 200 'ok';
        }
      }

runcmd:
  - [systemctl, enable, nginx]
  - [systemctl, restart, nginx]
```

`packages` yêu cầu package repository có thể truy cập. `write_files` tạo file với owner và permission đã khai báo. `runcmd` chạy lệnh ở giai đoạn cuối của cloud-init; lệnh được thực thi trong ngữ cảnh root trên Linux image thông thường.

Ví dụ giả định Nginx và systemd có mặt trên image. Hãy kiểm tra cú pháp cloud-config bằng công cụ của phiên bản cloud-init trên image và xác minh file cấu hình hợp lệ trước khi restart service.

## 7. Tạo user và file cấu hình có kiểm soát

cloud-config có thể tạo user, thêm SSH key công khai và thiết lập quyền thư mục. Ví dụ:

```yaml
#cloud-config
users:
  - default
  - name: deploy
    gecos: Deployment user
    groups: [adm]
    shell: /bin/bash
    sudo: ["ALL=(ALL) NOPASSWD:/usr/bin/systemctl restart example-app"]
    ssh_authorized_keys:
      - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExamplePublicKey deploy@example

write_files:
  - path: /etc/example-app/environment
    owner: root:root
    permissions: '0640'
    content: |
      APP_ENV=staging
      LOG_LEVEL=info
```

SSH key trong ví dụ là placeholder công khai. Không đặt private key hoặc password vào user data. Cấu hình sudo nên giới hạn command cụ thể; không cấp `NOPASSWD:ALL` chỉ để đơn giản hóa bootstrap.

Nếu user hoặc file đã tồn tại trong image, hãy xác định rõ cloud-init sẽ cập nhật hay giữ nguyên theo module và cấu hình. Không dùng user data để thay thế quy trình quản lý danh tính tập trung.

## 8. Truyền user data vào aws_instance

Với AWS provider, `aws_instance.user_data` nhận nội dung user data dạng văn bản; provider xử lý encoding cần thiết khi gửi lên API. Ví dụ dùng `templatefile`:

```hcl
variable "app_environment" {
  type        = string
  description = "Môi trường của ứng dụng"
}

locals {
  user_data = templatefile("${path.module}/templates/bootstrap.sh.tftpl", {
    app_environment = var.app_environment
  })
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id

  user_data = local.user_data
}
```

Tách template ra file giúp HCL dễ đọc và cho phép review script độc lập. `templatefile` chỉ thay thế biến trong template; nó không kiểm tra shell syntax hoặc bảo đảm script an toàn.

## 9. Truyền user data vào launch template

Với `aws_launch_template`, thuộc tính `user_data` cần nội dung đã Base64 encode:

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "app-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  user_data = base64encode(templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
    app_environment = var.app_environment
  }))
}
```

Phân biệt hai trường hợp để tránh double encoding:

- `aws_instance.user_data`: truyền nội dung dạng text theo schema provider.
- `aws_launch_template.user_data`: truyền chuỗi Base64 theo API launch template.

Base64 chỉ là encoding, không phải encryption. Bất kỳ ai có quyền đọc user data từ metadata/API hoặc đọc Terraform state/plan liên quan đều có thể giải mã nội dung nếu có quyền phù hợp. Không dùng Base64 để bảo vệ secret.

## 10. Dùng templatefile an toàn

Template giúp truyền giá trị theo môi trường mà không nhân bản nhiều file gần giống nhau:

```bash
#!/bin/bash
set -euo pipefail

APP_ENV='${app_environment}'
install -d -m 0755 /opt/example-app
printf 'APP_ENV=%s\n' "$APP_ENV" > /etc/example-app.env
```

Trong Terraform:

```hcl
locals {
  rendered_user_data = templatefile("${path.module}/templates/bootstrap.sh.tftpl", {
    app_environment = var.app_environment
  })
}
```

Chỉ truyền các giá trị đã được kiểm soát. Nếu biến có thể chứa ký tự shell đặc biệt, không nội suy trực tiếp vào lệnh shell mà không escape/validate đúng ngữ cảnh. Với cấu hình phức tạp, ưu tiên file cấu hình có định dạng và parser phù hợp thay vì ghép chuỗi shell tùy tiện.

Không đưa password, token hoặc private key vào biến template. Các giá trị nội suy có thể đi vào user data, Terraform state, saved plan, instance metadata hoặc log bootstrap.

## 11. Giới hạn kích thước và độ phức tạp

EC2 giới hạn user data ở mức 16 KiB trước khi Base64 encoding đối với user data thông thường. Khi nội dung vượt giới hạn, API có thể từ chối request hoặc cấu hình không được truyền như mong đợi. Cần kiểm tra giới hạn hiện hành của dịch vụ và provider trước khi phát hành.

Nếu bootstrap dài:

- Bake package và script ổn định vào AMI.
- Lưu script không nhạy cảm trong artifact/repository có version và integrity.
- Tải script từ endpoint nội bộ có xác thực bằng instance role.
- Chia quá trình thành bootstrap nhỏ và deployment step có thể retry.
- Tránh tải script từ URL công cộng không xác minh checksum/chữ ký.

Không dùng user data làm kho lưu trữ file lớn hoặc truyền binary. Điều đó làm boot chậm, khó audit và có thể vượt giới hạn API.

## 12. Thiết kế script idempotent

Idempotent nghĩa là chạy lại cùng một bước không làm hệ thống rơi vào trạng thái sai hoặc tạo thêm tác dụng phụ không cần thiết. Dù user data thông thường chỉ chạy một lần, script vẫn nên an toàn khi được gọi lại bởi người vận hành hoặc một cơ chế retry.

Một số kỹ thuật:

- Kiểm tra package/service/file trước khi tạo hoặc cài.
- Dùng `install -d` thay vì giả định thư mục chưa tồn tại.
- Ghi file theo nội dung xác định và permission rõ ràng.
- Không tạo user hoặc rule trùng lặp mỗi lần chạy.
- Kiểm tra exit code của lệnh và dừng khi có lỗi thực sự.
- Dùng lock hoặc cơ chế chống chạy đồng thời nếu có nhiều tác nhân.
- Tách bước có thể retry khỏi bước không thể đảo ngược như migration dữ liệu.

Ví dụ ghi file theo trạng thái mong muốn:

```bash
install -d -m 0755 /etc/example-app
cat > /etc/example-app/app.conf <<'EOF'
environment=staging
log_level=info
EOF
chmod 0640 /etc/example-app/app.conf
chown root:root /etc/example-app/app.conf
```

Lệnh ghi file có thể chạy nhiều lần với cùng kết quả. Tuy nhiên, trước khi restart ứng dụng, nên kiểm tra cấu hình và cân nhắc chỉ restart khi nội dung thay đổi.

## 13. Tách bootstrap khỏi cấu hình dài hạn

Bootstrap nên hoàn thành những bước tối thiểu để máy tham gia hệ thống:

1. Xác minh hệ điều hành và metadata môi trường.
2. Cài hoặc kích hoạt agent nền tảng cần thiết.
3. Tạo thư mục và file cấu hình không nhạy cảm.
4. Thiết lập quyền và service account.
5. Đăng ký instance vào hệ thống quản lý/giám sát.
6. Báo trạng thái sẵn sàng cho hệ thống deployment.

Các thay đổi ứng dụng tiếp theo nên được triển khai bởi CI/CD hoặc configuration management. Nếu mọi release đều yêu cầu thay đổi user data và thay instance, thời gian triển khai và rủi ro vận hành sẽ tăng.

Với workload cần khả năng tái tạo nhanh, cân nhắc xây AMI bất biến chứa runtime và package đã kiểm tra. User data chỉ nhận cấu hình theo môi trường, không cài đặt lại toàn bộ stack ở mỗi lần khởi chạy.

## 14. Không đặt secret trong user data

User data không phải secret store. Trên EC2, user data có thể được đọc qua instance metadata/API bởi principal có quyền phù hợp; nội dung cũng có thể xuất hiện trong Terraform state/plan hoặc log cloud-init.

Không truyền trực tiếp:

- Database password.
- API token hoặc cloud access key dài hạn.
- Private SSH key hoặc TLS private key.
- Credential của registry hoặc artifact repository.
- Secret manager token có thời hạn dài.

Thay vào đó, gắn IAM instance profile/role có quyền tối thiểu để máy tự lấy secret lúc runtime từ AWS Secrets Manager, Systems Manager Parameter Store hoặc dịch vụ tương đương. Nếu dùng workload identity, giới hạn role theo resource và hành động cần thiết, bật audit và rotation.

Không cho rằng `sensitive = true` hoặc `base64encode()` bảo vệ user data. Sensitive chủ yếu che một số hiển thị Terraform; Base64 chỉ chuyển đổi biểu diễn dữ liệu. Secret vẫn có thể được lưu hoặc đọc ở những nơi khác.

## 15. IAM và quyền truy cập runtime

Nếu bootstrap cần tải artifact hoặc lấy cấu hình, nên dùng instance role thay vì nhúng access key vào script.

Ví dụ gắn instance profile:

```hcl
resource "aws_iam_instance_profile" "app" {
  name = "application-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  user_data = local.user_data
}
```

IAM role cần policy chỉ cho phép đọc đúng secret/artifact và ghi đúng log/metric cần thiết. Không cấp `AdministratorAccess` chỉ để script bootstrap chạy được.

Nếu instance dùng IMDS, bật IMDSv2 theo yêu cầu bảo mật và cấu hình hop limit phù hợp với môi trường. Ứng dụng trong container hoặc network namespace có thể cần đánh giá riêng khả năng truy cập metadata endpoint.

## 16. Phụ thuộc mạng trong quá trình bootstrap

cloud-init có thể cần truy cập package repository, artifact registry, secret manager, DNS hoặc endpoint quản trị. Một instance ở private subnet không tự nhiên có kết nối tới các dịch vụ đó.

Trước khi dùng user data để tải package/script, kiểm tra:

- Route table và NAT/proxy hoặc VPC endpoint cần thiết.
- DNS resolver và hostname của endpoint.
- Security group, NACL và firewall egress.
- IAM permission và endpoint policy.
- TLS certificate trust và thời gian hệ thống.
- Package repository có sẵn trong region/network không.
- Dịch vụ đích đã sẵn sàng trước khi bootstrap gọi tới chưa.

Nếu bootstrap phụ thuộc Internet công cộng, hãy cân nhắc mirror nội bộ hoặc private endpoint để giảm biến động và bề mặt tấn công. Retry có backoff cho lỗi tạm thời; không retry vô hạn khi credential hoặc policy sai.

## 17. Thay đổi user data và vòng đời instance

Thay đổi user data trong Terraform không có cùng một hành vi cho mọi resource/provider. Với AWS `aws_instance`, provider có tùy chọn `user_data_replace_on_change` để điều khiển việc thay đổi user data có yêu cầu replacement instance hay không. Khi không bật replacement, thay đổi có thể dẫn đến stop/start theo semantics provider; hãy kiểm tra tài liệu đúng phiên bản AWS provider và plan trước khi apply.

Ví dụ:

```hcl
resource "aws_instance" "app" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  user_data                   = local.user_data
  user_data_replace_on_change = true
}
```

Khi bật `user_data_replace_on_change`, thay đổi user data có thể tạo instance mới và hủy instance cũ theo kế hoạch Terraform. Cần có health check, load balancer/drain và chiến lược lưu dữ liệu phù hợp trước khi áp dụng.

Không nên bật replacement cho máy có stateful data gắn cứng mà chưa thiết kế migration. Với máy thuộc ASG, nên quản lý rollout qua launch template version và instance refresh thay vì thao tác thủ công từng instance.

## 18. User data trong Launch Template và Auto Scaling Group

Khi user data nằm trong launch template, thay đổi nội dung sẽ tạo version mới của launch template. ASG có thể tham chiếu `$Latest`, `$Default` hoặc một version cụ thể. Tuy nhiên, việc ASG tham chiếu version mới không tự đảm bảo tất cả instance đang chạy đã được thay thế ngay.

Có thể cấu hình instance refresh để rollout instance theo chính sách:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  desired_capacity    = 2
  max_size             = 6
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  instance_refresh {
    strategy = "Rolling"

    preferences {
      min_healthy_percentage = 75
      instance_warmup        = 180
    }
  }
}
```

Ví dụ chỉ minh họa cấu trúc; chọn min healthy percentage, warmup, checkpoints và skip matching theo SLO, health check và capacity thực tế. Kiểm tra hành vi provider/ASG version để tránh tạo refresh ngoài ý muốn ở mỗi lần plan.

Trước rollout, xác minh instance mới có thể hoàn tất bootstrap, đăng ký target group và đạt health check. Giữ đủ capacity trong quá trình thay thế và có phương án dừng/rollback khi instance mới không healthy.

## 19. Windows user data

Windows EC2 thường dùng EC2Launch hoặc agent tương ứng của image để xử lý user data. Một số image hỗ trợ định dạng PowerShell như:

```powershell
<powershell>
$ErrorActionPreference = "Stop"

New-Item -ItemType Directory -Force -Path "C:\ProgramData\ExampleApp" | Out-Null
Set-Content -Path "C:\ProgramData\ExampleApp\environment.txt" -Value "staging"

if (Get-Service -Name "ExampleService" -ErrorAction SilentlyContinue) {
    Set-Service -Name "ExampleService" -StartupType Automatic
    Start-Service -Name "ExampleService"
}
</powershell>
```

Cú pháp và tần suất thực thi phụ thuộc EC2Launch version, cấu hình agent và metadata của image. Kiểm tra tài liệu Windows image để biết user data chạy ở lần launch, lần boot hay theo cấu hình task; không áp dụng mặc định Linux cloud-init.

Script PowerShell cũng cần idempotent, kiểm tra exit status và không ghi secret vào transcript hoặc log. Dùng execution policy và quyền hệ thống theo tiêu chuẩn của tổ chức.

## 20. Kiểm tra cú pháp và thử nghiệm trước triển khai

Trước khi đưa user data vào production:

1. Kiểm tra HCL bằng `terraform fmt` và `terraform validate`.
2. Render template với giá trị mẫu và review nội dung cuối cùng.
3. Với cloud-config, dùng `cloud-init schema` nếu phiên bản cloud-init trên image hỗ trợ.
4. Kiểm tra shell script bằng shellcheck hoặc công cụ lint phù hợp nếu có trong quy trình.
5. Tạo instance thử nghiệm trong sandbox hoặc account test.
6. Xác minh package, file, permission, user và service sau boot.
7. Thử reboot để xác nhận tác vụ không chạy lặp ngoài ý muốn.
8. Thử lỗi mạng/package repository và xác nhận retry/failure behavior.
9. Kiểm tra log, metadata và state để bảo đảm không lộ secret.
10. Kiểm tra thay đổi user data có gây stop/start hoặc replacement đúng như dự kiến.

Không chạy thử script bootstrap trực tiếp trên production chỉ để xem cú pháp có đúng không. Dùng image và dữ liệu giả trong môi trường có thể hủy bỏ.

## 21. Theo dõi và chẩn đoán cloud-init

Trên Linux có cloud-init, các lệnh và file sau thường hữu ích:

```bash
cloud-init status --long
sudo cloud-init analyze show
sudo tail -n 200 /var/log/cloud-init.log
sudo tail -n 200 /var/log/cloud-init-output.log
sudo journalctl -u cloud-final --no-pager
```

Đường dẫn và command có thể khác theo image/cloud-init version. `cloud-init.log` chứa log chi tiết của các module; `cloud-init-output.log` thường chứa stdout/stderr của tác vụ. Kiểm tra cả system journal và log của package manager/service khi cần.

Khi bootstrap thất bại, kiểm tra theo thứ tự:

- User data có được truyền đúng và đúng định dạng không?
- cloud-init có nhận diện và parse được nội dung không?
- Module chạy ở giai đoạn nào và đã chạy chưa?
- Package repository/DNS/network có truy cập được không?
- IAM role có quyền cần thiết không?
- Lệnh có đúng với distribution và service manager không?
- File permission, disk space và filesystem có đáp ứng không?
- Script có dừng sớm do `set -e` hoặc command trả exit code khác 0 không?

Trên Windows, xem log của EC2Launch/agent trong thư mục log do phiên bản image quy định và kiểm tra Windows Event Log. Không áp dụng đường dẫn log Linux cho Windows.

## 22. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Script không chạy | Sai định dạng, thiếu shebang hoặc cloud-init không hoạt động | Kiểm tra user data và cloud-init status/log |
| Script chạy lại sau mỗi reboot ngoài dự kiến | Dùng per-boot/boothook hoặc cấu hình agent khác mặc định | Kiểm tra module và frequency semantics |
| Script chỉ chạy một lần dù muốn cập nhật | User data mặc định không phải configuration management liên tục | Dùng công cụ cấu hình hoặc deployment agent |
| `terraform init/plan` không thấy thay đổi như mong đợi | Resource/provider có semantics riêng với user data | Kiểm tra diff, provider version và thuộc tính replace-on-change |
| Launch template mới nhưng máy cũ vẫn chạy | Chưa có instance refresh/rollout | Cấu hình refresh và health checks |
| Package install timeout | Không có route, DNS, NAT/endpoint hoặc repository lỗi | Kiểm tra network/IAM và dùng mirror phù hợp |
| cloud-config YAML parse lỗi | Indentation, kiểu dữ liệu hoặc schema sai | Validate bằng cloud-init version của image |
| User data vượt giới hạn | Script/template quá lớn | Bake vào AMI hoặc tải artifact đã xác minh |
| Secret xuất hiện trong metadata/log/state | Nội suy secret vào user data hoặc command | Rotate secret và chuyển sang runtime retrieval |
| Script thành công trên một distro nhưng lỗi distro khác | Package manager/service name khác nhau | Pin image family và test từng image |

## 23. Checklist thiết kế user data/cloud-init

- [ ] User data chỉ thực hiện bootstrap cần thiết, không thay toàn bộ hệ thống quản lý cấu hình.
- [ ] Đã chọn đúng định dạng shell, cloud-config, MIME hoặc Windows user data.
- [ ] Đã hiểu tần suất chạy và hành vi sau reboot của image/agent.
- [ ] Script có kiểm tra lỗi và idempotent ở mức cần thiết.
- [ ] Package, repository, DNS và network dependencies được xác minh.
- [ ] Template chỉ nhận input đã kiểm soát và không nội suy secret.
- [ ] Không đặt password/token/private key trong user data.
- [ ] Instance role dùng least privilege để lấy secret hoặc artifact runtime.
- [ ] Phân biệt `aws_instance.user_data` với Base64 user data của launch template.
- [ ] Không nhầm Base64 với encryption.
- [ ] Nội dung nằm trong giới hạn user data và không chứa payload lớn.
- [ ] Đã review hành vi stop/start/replacement khi user data thay đổi.
- [ ] ASG có chiến lược instance refresh và health check phù hợp.
- [ ] Đã test trên image/account sandbox và kiểm tra log sau boot.
- [ ] Có cách quan sát bootstrap failure và retry/rollback.

## 24. Kết luận

User data là đầu vào bootstrap cho instance; cloud-init trên Linux có thể diễn giải nội dung đó theo các định dạng shell, cloud-config hoặc MIME và chạy theo các giai đoạn boot. Terraform có thể truyền nội dung qua `aws_instance.user_data` hoặc qua `aws_launch_template.user_data`, nhưng hai resource có yêu cầu encoding khác nhau. Thay đổi user data cũng có thể dẫn tới stop/start, replacement hoặc launch template version mới tùy resource và cấu hình rollout.

Hãy giữ bootstrap nhỏ, có kiểm soát lỗi và idempotent; bake phần mềm nền vào image khi phù hợp; dùng instance role để lấy secret lúc runtime thay vì nhúng credential vào user data. Với nhóm máy, kết hợp launch template version, instance refresh và health check để rollout an toàn. Kiểm thử trên sandbox, đọc cloud-init/agent log và xác minh kết quả sau boot giúp biến quá trình khởi tạo thành một phần có thể tái lập và quan sát được của hạ tầng Terraform.
