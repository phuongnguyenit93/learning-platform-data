# Kết hợp Terraform với image bất biến hoặc công cụ quản lý cấu hình

Terraform mô tả và quản lý hạ tầng: mạng, máy ảo, đĩa, quyền truy cập và các tài nguyên liên quan. Khi một máy đã được tạo, hệ điều hành và phần mềm bên trong máy vẫn cần được chuẩn bị, cập nhật và kiểm tra. Có thể giải quyết phần này bằng cách tạo **image bất biến** đã được kiểm thử trước khi triển khai, hoặc dùng **công cụ quản lý cấu hình** để đưa máy đang chạy về trạng thái mong muốn.

Hai cách tiếp cận có thể phối hợp với Terraform trong cùng một quy trình. Điều quan trọng là xác định rõ công cụ nào sở hữu từng phần trạng thái, cách phát hành phiên bản, và cách thay thế máy an toàn khi cấu hình thay đổi.

Sau bài học, người học có thể:

- Phân biệt trách nhiệm của Terraform, quy trình tạo image và công cụ quản lý cấu hình.
- Thiết kế luồng tạo image, kiểm thử, phát hành và truyền định danh image vào Terraform.
- Kết nối hạ tầng do Terraform tạo với Ansible hoặc công cụ tương tự.
- Chọn cách tiếp cận phù hợp, xử lý cập nhật, thay thế máy, bí mật và sai lệch cấu hình.

## 1. Phân chia trách nhiệm giữa các công cụ

Một máy chủ có ít nhất hai lớp cần quản lý:

| Lớp | Ví dụ | Trách nhiệm phù hợp |
|---|---|---|
| Hạ tầng | VPC, subnet, security group, instance, disk, load balancer, IAM role | Terraform |
| Hệ điều hành và phần mềm | Gói hệ thống, runtime, agent, cấu hình dịch vụ, ứng dụng | Image pipeline hoặc công cụ quản lý cấu hình |

Terraform có thể khởi tạo máy và truyền dữ liệu khởi động, nhưng không nên trở thành công cụ cài đặt và duy trì mọi gói phần mềm trên máy. Những thay đổi bên trong máy thường có vòng đời, cách kiểm thử và cơ chế phục hồi khác với tài nguyên hạ tầng.

Ví dụ, Terraform có thể tạo một nhóm máy ứng dụng trong subnet riêng, gắn security group và instance profile. Image pipeline chuẩn bị sẵn hệ điều hành, runtime và agent giám sát. Khi triển khai, Terraform tham chiếu image đã phát hành. Nếu mỗi môi trường cần một vài giá trị riêng, Ansible có thể cấu hình chúng sau khi máy khởi động và sẵn sàng kết nối.

## 2. Dùng image bất biến

### 2.1. Image bất biến là gì?

Image bất biến (*immutable image*) là bản mẫu máy đã được chuẩn bị và kiểm thử trước khi đưa vào môi trường chạy. Image thường chứa hệ điều hành đã vá, gói nền tảng, runtime, agent và các thành phần phần mềm ít thay đổi theo từng môi trường. Khi cần nâng cấp, nhóm phát triển tạo image phiên bản mới rồi triển khai máy mới từ image đó.

Image được xem là bất biến trong giai đoạn vận hành: không đăng nhập vào từng máy để sửa thủ công rồi coi máy đó là phiên bản mới. Thay đổi cần đi qua quy trình tạo image, kiểm thử, phát hành và triển khai. Cách làm này giúp các máy cùng phiên bản bắt đầu từ một nền tảng nhất quán và dễ truy vết.

Một công cụ thường dùng để xây dựng image là HashiCorp Packer. Packer tạo artifact cho nền tảng đích, chẳng hạn AMI trên AWS hoặc image trên nền tảng ảo hóa khác. Terraform sau đó sử dụng ID của artifact đã được phát hành. Hai công cụ có vai trò nối tiếp nhau: Packer tạo image; Terraform triển khai hạ tầng sử dụng image.

### 2.2. Luồng tạo và phát hành image

```mermaid
flowchart LR
    A[Source và cấu hình nền] --> B[Image pipeline]
    B --> C[Quét và kiểm thử image]
    C --> D[Phát hành image có phiên bản]
    D --> E[Truyền image ID vào Terraform]
    E --> F[Plan và triển khai máy mới]
    F --> G[Health check và theo dõi]
    G -->|Đạt| H[Phục vụ lưu lượng]
    G -->|Không đạt| I[Rollback về image ổn định]
```

Một quy trình điển hình gồm các bước:

1. Lưu định nghĩa image, script cài đặt và cấu hình nền trong hệ thống quản lý phiên bản.
2. Pipeline lấy image nền đã được phê duyệt, cài các thành phần cần thiết và tạo image mới.
3. Chạy kiểm tra: image khởi động được, dịch vụ cần thiết hoạt động, gói có lỗ hổng nghiêm trọng đã được xử lý và agent có thể gửi dữ liệu.
4. Gắn phiên bản hoặc mã build vào image, lưu metadata và phát hành ID image.
5. Chuyển ID đó cho pipeline Terraform dưới dạng biến đầu vào.
6. Xem kế hoạch thay đổi, triển khai theo từng đợt, kiểm tra sức khỏe rồi mới mở rộng lưu lượng.

Không nên chọn image mới nhất một cách tự động trong lần triển khai production. Nếu bộ lọc image thay đổi kết quả theo thời gian, cùng một cấu hình Terraform có thể tạo ra những máy khác nhau ở hai lần chạy. Hãy ghim một ID hoặc phiên bản cụ thể, sau đó chủ động nâng cấp biến đầu vào khi image mới đã qua kiểm thử.

### 2.3. Tham chiếu image trong Terraform

Ví dụ sau dùng AWS provider và `aws_instance`. ID image được truyền từ pipeline thay vì tìm image mới nhất trong mỗi lần áp dụng:

```hcl
variable "image_id" {
  description = "ID của image đã được kiểm thử và phê duyệt"
  type        = string
}

variable "image_version" {
  description = "Phiên bản image để truy vết triển khai"
  type        = string
}

variable "instance_type" {
  description = "Loại máy ảo cho workload"
  type        = string
  default     = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.image_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name         = "app-server"
    ImageVersion = var.image_version
    ManagedBy    = "Terraform"
  }
}

output "app_instance_id" {
  value = aws_instance.app.id
}
```

Pipeline có thể cung cấp các biến qua `-var`, file `.tfvars` được tạo trong bước triển khai, hoặc cơ chế truyền biến của hệ thống CI/CD. Ví dụ file biến cho một lần phát hành:

```hcl
image_id      = "ami-0123456789abcdef0"
image_version = "2026.11.1"
instance_type = "t3.small"
```

ID trong ví dụ chỉ là giá trị minh họa. Image thực tế phải tồn tại trong đúng tài khoản và region, đồng thời tương thích với loại instance, kiến trúc CPU, thiết bị lưu trữ và yêu cầu khởi động của workload.

Khi trường `ami` đổi, AWS provider thường cần thay thế instance để máy mới khởi động từ image mới. Vì vậy, cần đọc kỹ Terraform plan. Với dịch vụ cần duy trì tính sẵn sàng, hãy triển khai qua Auto Scaling Group, launch template, rolling update hoặc blue/green deployment. Không nên giả định rằng thay một instance đơn lẻ sẽ không gây gián đoạn.

## 3. Dùng công cụ quản lý cấu hình

### 3.1. Vai trò và cách hoạt động

Công cụ quản lý cấu hình đưa hệ điều hành và phần mềm về trạng thái được mô tả. Một số lựa chọn phổ biến:

- **Ansible**: kết nối tới máy qua SSH hoặc WinRM, thực thi playbook và hỗ trợ mô tả tác vụ theo hướng idempotent.
- **Puppet**: dùng mô hình agent hoặc agentless tùy kiến trúc, duy trì trạng thái tài nguyên qua các lần hội tụ.
- **Chef**: mô tả cấu hình bằng recipe và cookbook, thường triển khai qua agent.
- **Salt**: quản lý trạng thái và điều phối lệnh trên nhiều máy.

Tính idempotent có nghĩa là chạy cùng một cấu hình nhiều lần vẫn hướng máy về cùng trạng thái mong muốn, thay vì tạo thêm thay đổi không cần thiết ở mỗi lần chạy. Đây là đặc tính quan trọng để có thể chạy lại sau lỗi mạng hoặc khi một phần triển khai thất bại.

Terraform chịu trách nhiệm tạo máy, địa chỉ mạng, quyền và các phụ thuộc hạ tầng. Công cụ quản lý cấu hình chịu trách nhiệm cài gói, tạo file cấu hình, quản lý dịch vụ và triển khai các thành phần bên trong máy. Kết quả Terraform có thể cung cấp địa chỉ hoặc ID máy cho bước quản lý cấu hình.

### 3.2. Kết nối Terraform với Ansible

Ví dụ Terraform xuất địa chỉ IP riêng của máy:

```hcl
output "app_private_ip" {
  description = "Địa chỉ riêng để cấu hình máy ứng dụng"
  value       = aws_instance.app.private_ip
}
```

Sau khi Terraform tạo máy, pipeline lấy output và tạo inventory cho Ansible. Với một máy đơn lẻ, inventory tĩnh có thể có dạng:

```ini
[app]
10.0.2.15 ansible_user=ubuntu
```

Trong môi trường thật, địa chỉ nên được lấy trực tiếp từ output hoặc inventory động, tránh chép tay. Một playbook đơn giản có thể cài và bật dịch vụ:

```yaml
---
- name: Configure application hosts
  hosts: app
  become: true
  tasks:
    - name: Install application runtime
      ansible.builtin.apt:
        name: openjdk-21-jre-headless
        state: present
        update_cache: true

    - name: Ensure application service is enabled
      ansible.builtin.service:
        name: app-service
        enabled: true
        state: started
```

Tên gói và dịch vụ chỉ mang tính minh họa, cần thay theo hệ điều hành và ứng dụng thực tế. Trước khi chạy playbook, pipeline phải chờ máy hoàn tất khởi động, có đường mạng phù hợp và cho phép kết nối quản trị. Có thể dùng cơ chế chờ kết nối của Ansible hoặc health check riêng; chỉ việc Terraform báo tạo instance thành công chưa chứng minh rằng SSH hay dịch vụ bên trong đã sẵn sàng.

Luồng CI/CD thường có dạng:

```text
terraform init
terraform plan
terraform apply
terraform output -json
Tạo inventory từ output
Chờ máy sẵn sàng
ansible-playbook -i inventory.ini configure.yml
Kiểm tra dịch vụ và health endpoint
```

Trong pipeline thực tế, mỗi bước cần kiểm tra mã thoát và lưu log phù hợp. Nếu cấu hình thất bại, hệ thống phải xác định rõ có thể chạy lại playbook, cần sửa image, hay phải thay thế máy. Tránh để pipeline báo triển khai thành công chỉ vì bước `terraform apply` hoàn tất.

### 3.3. Chọn phạm vi cho cloud-init và user data

Terraform thường có thể truyền `user_data` hoặc dữ liệu khởi động tương tự để cloud-init thực hiện cấu hình ban đầu. Cách này hữu ích cho các thao tác bootstrap nhỏ như tạo dấu hiệu nhận diện máy, cài chứng thư công khai, đăng ký agent hoặc khởi chạy bước cấu hình tiếp theo.

Giữ phần bootstrap ngắn, có thể kiểm tra và có cơ chế retry phù hợp. Một script dài cài toàn bộ ứng dụng trong `user_data` dễ trở thành hệ thống quản lý cấu hình khó theo dõi: lỗi xảy ra sau khi instance đã được tạo, log nằm trên máy, và thay đổi script có thể kéo theo thay thế hoặc cập nhật tài nguyên tùy provider. Với cấu hình phức tạp, hãy chuyển phần việc sang image pipeline hoặc công cụ quản lý cấu hình chuyên dụng.

## 4. Chọn image bất biến hay quản lý cấu hình?

| Tiêu chí | Image bất biến | Công cụ quản lý cấu hình |
|---|---|---|
| Thời điểm áp dụng | Trước khi máy được tạo | Sau khi máy đã khởi động hoặc trong quá trình vận hành |
| Trạng thái máy | Bắt đầu từ image đã chuẩn hóa | Hội tụ dần về cấu hình mong muốn |
| Tính nhất quán | Cao nếu cùng dùng một phiên bản image | Phụ thuộc playbook, agent, kết nối và thứ tự tác vụ |
| Tốc độ khởi tạo | Thường nhanh hơn vì phần lớn thành phần đã có sẵn | Có thể lâu hơn do cài đặt và cấu hình khi triển khai |
| Cập nhật | Tạo image mới rồi triển khai máy mới | Chạy cấu hình mới trên máy hiện có hoặc máy mới |
| Phù hợp | Nền tảng ổn định, workload cần khởi động nhanh và dễ rollback | Cấu hình thay đổi thường xuyên, nhiều môi trường hoặc cần hội tụ trạng thái |
| Chi phí vận hành | Cần pipeline build, kiểm thử và lưu giữ nhiều phiên bản image | Cần duy trì inventory, quyền truy cập, agent hoặc kết nối quản trị |

Hãy ưu tiên image bất biến khi cần tính lặp lại cao, thời gian khởi động ngắn, kiểm soát bản vá và khả năng thay thế máy theo phiên bản. Hãy dùng công cụ quản lý cấu hình khi cấu hình thay đổi thường xuyên, cần hội tụ nhiều máy đang chạy, hoặc cần quản lý những khác biệt theo môi trường.

Mô hình kết hợp thường thực tế: image chứa hệ điều hành đã vá, runtime và agent nền; công cụ quản lý cấu hình thiết lập giá trị riêng của môi trường, đăng ký dịch vụ và điều chỉnh cấu hình ứng dụng. Cần thống nhất quyền sở hữu từng thuộc tính. Ví dụ, nếu image pipeline và Ansible đều cài hoặc ghim phiên bản cùng một gói, hai quy trình có thể ghi đè kết quả của nhau.

## 5. Tránh dùng provisioner làm công cụ quản lý cấu hình chính

Terraform có `local-exec` và `remote-exec` provisioner để chạy lệnh cục bộ hoặc trên máy từ xa. Chúng có thể hữu ích trong một số tình huống đặc biệt, nhưng không phải lựa chọn mặc định để cài đặt và duy trì phần mềm.

Provisioner thường có các giới hạn sau:

- Terraform không hiểu đầy đủ trạng thái bên trong máy do lệnh tùy ý tạo ra.
- Lỗi kết nối hoặc lỗi script có thể khiến tài nguyên đã tạo nhưng quá trình cấu hình dở dang.
- Việc chạy lại, retry và xử lý drift khó dự đoán hơn tài nguyên Terraform thông thường.
- Thông tin kết nối và bí mật có thể bị lộ trong cấu hình, log hoặc state nếu truyền không cẩn thận.

Ưu tiên image đã chuẩn hóa, cloud-init cho bootstrap nhỏ, hoặc công cụ quản lý cấu hình cho các tác vụ cần hội tụ. Chỉ dùng provisioner khi không có cơ chế phù hợp hơn và đã xác định rõ cách xử lý lỗi, chạy lại và bảo vệ thông tin truy cập.

## 6. Quản lý bí mật, phiên bản và độ tin cậy

Image và cấu hình máy có thể chứa thông tin nhạy cảm nếu quy trình không được thiết kế cẩn thận. Hãy áp dụng các nguyên tắc sau:

- Không đóng gói mật khẩu, private key, token truy cập hoặc credential dài hạn vào image. Image có thể được sao chép và lưu giữ lâu sau khi bí mật đã bị thu hồi.
- Không truyền bí mật trực tiếp qua `user_data` nếu nền tảng lưu dữ liệu này trong metadata, log hoặc Terraform state. Dùng secret manager và quyền truy cập theo vai trò để máy lấy bí mật khi cần.
- Không coi `sensitive = true` là cơ chế mã hóa state. Thuộc tính này chủ yếu hạn chế hiển thị trong một số đầu ra; state vẫn cần backend an toàn, mã hóa, kiểm soát quyền và cơ chế khóa phù hợp.
- Dùng instance profile hoặc danh tính workload với quyền tối thiểu thay cho credential tĩnh.
- Gắn phiên bản image, mã commit, thời điểm build và kết quả kiểm thử vào metadata để truy nguyên máy đang chạy từ artifact nào.
- Quét lỗ hổng, kiểm tra chữ ký hoặc nguồn gốc artifact theo khả năng của nền tảng; có lịch tạo lại image để nhận bản vá hệ điều hành và thư viện.
- Giữ lại image ổn định trước đó trong thời gian rollback, đồng thời có chính sách loại bỏ image cũ để tránh tích lũy artifact không còn được hỗ trợ.

Đối với cập nhật, cần phân biệt hai việc: thay đổi hạ tầng và thay đổi phần mềm. Terraform plan cho biết tài nguyên nào sẽ tạo, sửa hoặc thay thế; kiểm thử ứng dụng và health check xác nhận máy mới có thể phục vụ. Chỉ chuyển lưu lượng sau khi máy mới vượt qua các kiểm tra cần thiết.

## 7. Quy trình triển khai mẫu

Một quy trình có thể được tổ chức theo thứ tự sau:

1. **Xác định ranh giới quản lý.** Liệt kê tài nguyên do Terraform sở hữu, thành phần nằm trong image và cấu hình do Ansible hoặc công cụ tương tự quản lý.
2. **Tạo image có thể truy vết.** Build từ định nghĩa đã quản lý phiên bản, ghim image nền và công cụ build, sau đó gắn phiên bản duy nhất.
3. **Kiểm thử trước khi phát hành.** Khởi chạy máy thử từ image, kiểm tra dịch vụ, quyền, bản vá, agent và khả năng quan sát.
4. **Phát hành artifact.** Đưa image vào registry hoặc catalog của nền tảng, ghi lại ID, region, kiến trúc và metadata build.
5. **Cập nhật đầu vào Terraform.** Truyền ID image đã duyệt vào biến, chạy plan và xem kỹ các thay đổi có thể thay thế instance.
6. **Triển khai có kiểm soát.** Dùng rolling update hoặc blue/green nếu workload cần duy trì dịch vụ; giới hạn số máy thay thế đồng thời.
7. **Cấu hình phần còn lại.** Khi máy sẵn sàng, tạo inventory và chạy công cụ quản lý cấu hình cho các giá trị theo môi trường.
8. **Xác nhận và lưu bằng chứng.** Kiểm tra health endpoint, log, metric và phiên bản image thực tế; chỉ hoàn tất phát hành khi tiêu chí đạt.
9. **Rollback khi cần.** Chuyển lại image hoặc phiên bản cấu hình đã biết là tốt, sau đó phân tích nguyên nhân trước khi phát hành lại.

### Ví dụ về một lần nâng cấp

Giả sử ứng dụng đang chạy trên image `2026.10.3`. Nhóm vận hành cần cập nhật bản vá hệ điều hành và nâng runtime. Pipeline tạo image `2026.11.1`, chạy kiểm thử rồi phát hành AMI mới. Pipeline triển khai cập nhật `image_id` và `image_version` trong đầu vào Terraform.

Terraform plan cho thấy các instance hiện tại cần được thay thế. Nhóm vận hành xác nhận chiến lược rolling update có đủ dung lượng dự phòng, triển khai một nhóm nhỏ trước, kiểm tra health endpoint và log. Nếu đạt, tiếp tục thay các nhóm còn lại. Nếu không đạt, dừng rollout và khôi phục launch template hoặc cấu hình triển khai trỏ về image `2026.10.3`. Không sửa trực tiếp máy mới để che lỗi của image; hãy sửa quy trình build hoặc cấu hình nguồn rồi phát hành phiên bản tiếp theo.

## 8. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Máy chạy image cũ | Pipeline chưa truyền ID mới, dùng sai workspace hoặc sai region | Kiểm tra biến đầu vào, Terraform plan, tag và ID image trên máy thực tế |
| Máy mới tạo nhưng Ansible không kết nối được | Máy chưa hoàn tất boot, route hoặc security group chưa đúng, SSH chưa sẵn sàng | Kiểm tra trạng thái instance, route, rule mạng và dùng bước chờ kết nối trước playbook |
| Playbook chạy nhiều lần tạo thay đổi lặp | Task không idempotent hoặc script tự thêm cấu hình mỗi lần | Dùng module quản lý trạng thái, kiểm tra điều kiện trước khi sửa và chạy lại để xác nhận không có diff ngoài dự kiến |
| Terraform plan thay thế nhiều máy ngoài dự kiến | Image ID, thuộc tính force replacement hoặc đầu vào dùng chung đã thay đổi | Đọc từng resource trong plan, xác định phạm vi rollout và chia nhỏ thay đổi |
| Máy bị drift sau triển khai | Có thao tác thủ công hoặc nhiều công cụ cùng quản lý một thuộc tính | Xác định chủ sở hữu, đưa thay đổi vào nguồn cấu hình chuẩn và loại bỏ thao tác ghi đè |
| Rollout gây gián đoạn | Thay instance đơn lẻ trực tiếp hoặc thiếu dung lượng dự phòng | Dùng rolling/blue-green, kiểm tra capacity, health check và điều kiện chuyển lưu lượng |

## 9. Thực hành thiết kế

Một nhóm cần triển khai 12 máy ứng dụng ở hai môi trường staging và production. Các máy cần cùng hệ điều hành, runtime, agent giám sát; mỗi môi trường có endpoint dịch vụ và một số tham số riêng. Nhóm muốn cập nhật bản vá theo đợt và có thể quay lại phiên bản trước nếu health check thất bại.

Hãy đề xuất thiết kế theo các câu hỏi sau:

1. Thành phần nào nên được đóng gói trong image? Thành phần nào nên cấu hình sau khi máy khởi động?
2. Pipeline image cần lưu những metadata nào để Terraform có thể triển khai đúng artifact?
3. Terraform nên nhận image ID và phiên bản qua cơ chế nào? Cần xem những gì trong plan trước khi áp dụng?
4. Ansible hoặc công cụ tương đương lấy danh sách máy từ đâu và xác nhận máy sẵn sàng như thế nào?
5. Cách rollout nào phù hợp để staging kiểm tra trước production? Điều kiện nào cho phép chuyển sang đợt tiếp theo?
6. Nếu một đợt rollout thất bại, nhóm quay lại phiên bản nào và cần lưu lại bằng chứng gì?

Một lời giải hợp lý sẽ dùng image chung đã được kiểm thử cho hệ điều hành, runtime và agent; Terraform tạo tài nguyên và tham chiếu ID image được ghim; công cụ quản lý cấu hình thiết lập tham số theo môi trường; pipeline triển khai theo từng đợt và chỉ tiếp tục khi health check đạt. Bí mật được lấy từ secret manager bằng danh tính workload, không lưu trong image. Nhóm giữ lại image trước đó cùng metadata để rollback và truy nguyên.

## 10. Ghi nhớ

Terraform quản lý vòng đời hạ tầng và kết nối các tài nguyên thành một hệ thống. Image bất biến chuẩn hóa trạng thái ban đầu của máy; công cụ quản lý cấu hình đưa máy về trạng thái mong muốn sau khi khởi động. Có thể kết hợp hai cách tiếp cận, miễn là mỗi thuộc tính có chủ sở hữu rõ ràng, image được ghim phiên bản, pipeline kiểm thử trước phát hành và quá trình thay thế máy có health check cùng phương án rollback.
