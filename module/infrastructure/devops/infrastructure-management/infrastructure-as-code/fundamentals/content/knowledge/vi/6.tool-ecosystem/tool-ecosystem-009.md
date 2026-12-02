# Phân định trách nhiệm khi phối hợp nhiều công cụ trong một hệ thống

Một hệ thống Infrastructure as Code (IaC) hiếm khi chỉ dùng một công cụ. Nhóm có thể dùng Terraform hoặc OpenTofu để tạo tài nguyên cloud, Packer để đóng gói image, Ansible để cấu hình hệ điều hành, Kubernetes để điều phối workload, CI/CD để chạy quy trình, secret manager để giữ bí mật và các công cụ quan sát để theo dõi hoạt động.

Mỗi công cụ giải quyết một phần bài toán. Nếu nhiều công cụ cùng quản lý một tài nguyên hoặc cùng quyết định một cấu hình, hệ thống dễ xuất hiện xung đột: công cụ này ghi đè thay đổi của công cụ kia, state không phản ánh đúng thực tế, hoặc không ai chịu trách nhiệm khi triển khai thất bại. Vì vậy, khi phối hợp nhiều công cụ, cần phân định rõ ai sở hữu trạng thái nào, công cụ nào được phép thay đổi, dữ liệu nào được bàn giao và cách xác minh kết quả.

## 1. Vì sao cần phân định trách nhiệm?

Một công cụ IaC có thể tạo máy ảo, nhưng chưa chắc là công cụ phù hợp để quản lý mọi tệp cấu hình bên trong máy. Ansible có thể cấu hình dịch vụ trên máy ảo, nhưng không nhất thiết nên tự tạo lại mạng cloud nếu Terraform đã chịu trách nhiệm cho phần đó. Kubernetes có thể duy trì số replica của ứng dụng, trong khi Terraform quản lý cụm Kubernetes và các tài nguyên nền tảng bên dưới.

Nếu ranh giới không rõ, các vấn đề sau thường xuất hiện:

- **Hai nguồn cùng ghi một trạng thái:** Terraform cập nhật một security group trong khi một script khác sửa trực tiếp rule của nó. Lần apply sau có thể xóa thay đổi thủ công hoặc tạo drift liên tục.
- **Vòng lặp ghi đè:** Ansible sửa tệp cấu hình, nhưng một script khởi động khác lại tạo tệp từ mẫu cũ. Kết quả phụ thuộc vào thứ tự chạy.
- **State bị chia cắt hoặc không đầy đủ:** công cụ IaC theo dõi tài nguyên cloud, còn thao tác ngoài thay đổi tài nguyên mà state không biết đến.
- **Trách nhiệm bị bỏ trống:** pipeline đã tạo image nhưng không rõ ai kiểm tra lỗ hổng; hoặc cụm đã được tạo nhưng không ai chịu trách nhiệm cập nhật phiên bản addon.
- **Khó điều tra sự cố:** log từ nhiều công cụ không liên kết bằng cùng mã thay đổi, commit hoặc định danh triển khai.

Mục tiêu của phân định trách nhiệm là làm cho mỗi trạng thái có chủ sở hữu rõ ràng, mỗi lần bàn giao có hợp đồng cụ thể và toàn bộ quy trình có thể truy vết từ yêu cầu đến kết quả.

## 2. Phân nhóm công cụ theo trách nhiệm chính

Các công cụ có thể được phân loại theo phần vòng đời mà chúng chịu trách nhiệm. Tên sản phẩm chỉ là ví dụ; ranh giới trách nhiệm mới là điều cần thống nhất trong kiến trúc.

| Nhóm công cụ | Trách nhiệm chính | Ví dụ | Đầu ra thường bàn giao |
|---|---|---|---|
| Quản lý mã và phiên bản | Lưu mã nguồn, lịch sử, review và phiên bản phát hành | Git, GitHub, GitLab | Commit, tag, pull request |
| IaC/provisioning | Tạo và quản lý vòng đời tài nguyên nền tảng | Terraform, OpenTofu, Pulumi, CloudFormation | VPC, subnet, máy ảo, cluster, database, output tài nguyên |
| Image building | Tạo image máy hoặc artifact nền tảng đã chuẩn hóa | Packer, image pipeline của cloud | Image ID, phiên bản image, metadata và kết quả kiểm tra |
| Configuration management | Đưa hệ điều hành và cấu hình máy về trạng thái mong muốn | Ansible, Chef, Puppet | Gói phần mềm, tệp cấu hình, dịch vụ và kết quả hội tụ |
| Container build và registry | Đóng gói ứng dụng và lưu artifact có phiên bản | Docker/BuildKit, OCI registry | Image digest, tag bất biến, SBOM |
| Orchestration | Quản lý workload và trạng thái mong muốn ở tầng ứng dụng | Kubernetes, Nomad | Deployment, Service, Job, trạng thái rollout |
| CI/CD | Điều phối kiểm tra, phê duyệt và thực thi các bước | GitHub Actions, GitLab CI, Jenkins | Pipeline run, artifact, trạng thái triển khai |
| Secret management | Lưu, cấp phát, xoay vòng và kiểm soát truy cập bí mật | Vault, cloud secret manager | Secret reference, lease hoặc credential ngắn hạn |
| Policy/security | Kiểm tra quy định, cấu hình và rủi ro bảo mật | OPA, Checkov, tfsec, Trivy | Kết quả policy, finding, quyết định cho phép/chặn |
| Observability | Thu thập và hiển thị log, metric, trace, cảnh báo | Prometheus, Grafana, OpenTelemetry, cloud monitoring | Dashboard, alert, telemetry và bằng chứng vận hành |

Không phải hệ thống nào cũng cần mọi nhóm công cụ. Một nhóm nhỏ có thể dùng một nền tảng tích hợp nhiều chức năng; một tổ chức lớn có thể dùng sản phẩm riêng cho từng trách nhiệm. Dù chọn cách nào, ranh giới sở hữu trạng thái vẫn cần được ghi lại.

## 3. Xác định nguồn sự thật cho từng loại trạng thái

“Nguồn sự thật” (*source of truth*) là nơi được xem là chuẩn để biết trạng thái mong muốn hoặc trạng thái đã được ghi nhận của một thành phần. Mỗi loại trạng thái nên có một nguồn chuẩn được xác định rõ.

| Loại trạng thái | Nguồn chuẩn nên xác định | Công cụ thực thi hoặc đọc trạng thái |
|---|---|---|
| Mã hạ tầng và giá trị cấu hình theo môi trường | Repository Git và quy tắc quản lý biến | Terraform/OpenTofu/Pulumi |
| Ánh xạ tài nguyên IaC đang quản lý | State backend của công cụ IaC | Công cụ IaC và provider |
| Image máy chủ đã được phê duyệt | Image catalog hoặc artifact registry | Packer/image pipeline và provisioning |
| Cấu hình hệ điều hành | Mã cấu hình được quản lý trong Git | Ansible/Chef/Puppet hoặc image build |
| Image container | Artifact registry, định danh bằng digest | Build pipeline và container runtime |
| Trạng thái workload Kubernetes | Manifest hoặc Helm chart được quản lý trong Git, cùng trạng thái cluster | Kubernetes API và controller |
| Giá trị bí mật | Secret manager | Workload identity, pipeline hoặc ứng dụng được cấp quyền |
| Quy định bảo mật | Repository policy hoặc hệ thống governance được phê duyệt | Policy engine và CI/CD |
| Trạng thái hoạt động thực tế | Telemetry và hệ thống quan sát | Agent, collector, monitoring backend |

Không nên nhầm state của IaC với nguồn chuẩn duy nhất của mọi dữ liệu. State là dữ liệu công cụ dùng để ánh xạ và quản lý tài nguyên; mã nguồn thể hiện trạng thái mong muốn; provider cung cấp thông tin về tài nguyên thực tế. Secret manager giữ giá trị bí mật, còn repository thường chỉ chứa tham chiếu đến bí mật đó.

Đối với Kubernetes, Git có thể lưu manifest mong muốn, còn Kubernetes API lưu trạng thái hiện tại và các controller liên tục điều chỉnh workload để đạt trạng thái mong muốn. Đây là mô hình GitOps phổ biến. Terraform có thể quản lý cluster và một số tài nguyên nền tảng, trong khi một công cụ GitOps như Argo CD hoặc Flux quản lý workload bên trong cluster. Cần phân định rõ đối tượng nào thuộc mỗi bên.

## 4. Thiết lập ranh giới sở hữu tài nguyên

Một nguyên tắc dễ áp dụng là mỗi tài nguyên hoặc nhóm trạng thái có một chủ sở hữu chính chịu trách nhiệm ghi. Công cụ khác có thể đọc, kiểm tra hoặc cung cấp dữ liệu đầu vào, nhưng chỉ thay đổi trạng thái khi có một hợp đồng bàn giao rõ ràng.

Ví dụ về phân định trách nhiệm:

| Thành phần | Chủ sở hữu chính | Vai trò của công cụ khác |
|---|---|---|
| VPC, subnet, route table | IaC provisioning | Policy engine kiểm tra; monitoring đọc log mạng |
| Máy ảo và đĩa gắn kèm | IaC provisioning | Configuration management cấu hình bên trong máy |
| Image máy ảo | Image pipeline | IaC tham chiếu image ID đã phê duyệt |
| Tệp cấu hình ứng dụng trên máy | Configuration management hoặc image build, chọn một mô hình | IaC cung cấp địa chỉ và metadata máy |
| Kubernetes cluster và node pool | IaC provisioning hoặc nền tảng cloud | GitOps quản lý workload |
| Deployment, Service, ConfigMap của ứng dụng | GitOps/Kubernetes controller | CI/CD build image và cập nhật tham chiếu digest |
| Giá trị secret | Secret manager | IaC hoặc manifest chỉ tham chiếu secret, không lưu giá trị |
| Quyết định policy | Policy-as-code/governance | CI/CD thực thi kết quả policy |
| Log, metric và trace | Observability platform | Các công cụ khác phát telemetry |

Có thể có nhiều ngoại lệ tùy kiến trúc. Ví dụ, một tổ chức có thể dùng Terraform để quản lý một số đối tượng Kubernetes, nhưng khi đó phải tránh để GitOps cũng quản lý chính các đối tượng ấy. Cần liệt kê rõ loại tài nguyên, namespace hoặc phạm vi được giao cho từng controller.

Tránh để hai công cụ cùng khai báo một tài nguyên với hai định nghĩa khác nhau. Nếu cần chuyển quyền sở hữu, phải có kế hoạch chuyển giao: xác định state cũ, import hoặc loại bỏ quản lý theo cách an toàn, xác nhận công cụ mới nhận đúng tài nguyên, rồi mới ngừng cơ chế cũ. Không để hai pipeline cùng apply trong thời gian chuyển tiếp nếu chưa có khóa và quy trình phối hợp.

## 5. Bàn giao giữa các công cụ bằng hợp đồng rõ ràng

Mỗi bước trong toolchain nên xác định đầu vào, đầu ra, phiên bản, điều kiện thành công và bên chịu trách nhiệm. Không nên bàn giao chỉ bằng cách gửi một tag dễ thay đổi hoặc dựa vào tên tài nguyên được đoán từ môi trường.

Một hợp đồng bàn giao có thể gồm:

- **Định danh:** resource ID, image digest, commit SHA, release ID hoặc secret reference.
- **Phiên bản:** phiên bản module, provider, công cụ, image nền và schema đầu vào.
- **Thông số:** region, environment, network ID, subnet ID, workload name hoặc cấu hình không nhạy cảm.
- **Bằng chứng:** kết quả kiểm thử, scan, policy evaluation, plan đã duyệt và trạng thái rollout.
- **Bảo mật:** danh tính thực thi, phạm vi quyền, cách lấy secret và nơi lưu artifact.
- **Điều kiện bàn giao:** bước trước phải đạt tiêu chí nào thì bước sau mới được chạy.
- **Chủ sở hữu khi lỗi:** nhóm nào xử lý lỗi build, provisioning, configuration, deployment hoặc runtime.

Ví dụ, image pipeline bàn giao image ID cùng metadata phiên bản và kết quả scan. IaC nhận image ID làm biến đầu vào và tạo máy chủ từ image đã phê duyệt. Configuration management tiếp nhận địa chỉ máy và danh tính truy cập để cấu hình phần còn lại. Pipeline chỉ triển khai khi các bước trước có kết quả hợp lệ.

```mermaid
flowchart TD
    A[Git: mã nguồn và yêu cầu] --> B[CI: kiểm tra, test, policy]
    B --> C[Image pipeline: build và scan]
    C --> D[Artifact registry: image ID/digest]
    D --> E[IaC: provision tài nguyên]
    E --> F[Outputs: resource IDs, endpoints]
    F --> G[Configuration management]
    G --> H[Deployment pipeline]
    H --> I[Runtime platform / Kubernetes]
    I --> J[Observability và xác minh]
    K[Secret manager] --> G
    K --> H
```

Sơ đồ mô tả một luồng tham khảo. Tùy hệ thống, configuration management có thể được thay bằng image đã cấu hình sẵn; workload Kubernetes có thể được triển khai qua GitOps thay vì job CI/CD trực tiếp. Dù dùng luồng nào, định danh artifact và trạng thái bàn giao cần được lưu lại.

## 6. Ví dụ: phối hợp Packer, Terraform, Ansible và CI/CD

Giả sử nhóm cần triển khai một dịch vụ web trên máy ảo cloud. Có thể phân công như sau:

1. **Packer** xây dựng image máy chủ từ image nền đã phê duyệt. Image được cài agent giám sát, gói runtime cơ bản và bản vá cần thiết. Pipeline kiểm tra image, quét lỗ hổng và phát hành image ID.
2. **Terraform** tạo VPC, subnet, security group, role, load balancer và máy ảo từ image ID được bàn giao. State lưu ở backend dùng chung có khóa và kiểm soát truy cập.
3. **Ansible** cấu hình ứng dụng hoặc các thuộc tính hệ điều hành còn thay đổi theo môi trường. Ansible nhận địa chỉ máy, nhóm inventory và quyền truy cập ngắn hạn từ pipeline.
4. **Secret manager** cấp bí mật theo danh tính của pipeline hoặc workload. Git chỉ chứa secret reference, không chứa giá trị bí mật.
5. **CI/CD** điều phối kiểm tra, plan, phê duyệt, apply, cấu hình và xác minh. Mỗi lần chạy gắn với commit và release ID.
6. **Observability** kiểm tra máy chủ, endpoint, độ trễ, tỷ lệ lỗi và log sau triển khai. Kết quả được liên kết với release ID để điều tra nếu có sự cố.

Một cách tổ chức repository có thể là:

```text
platform/
  images/
    web-server.pkr.hcl
  infrastructure/
    modules/
      network/
      compute/
    environments/
      dev/
      production/
  configuration/
    ansible.cfg
    playbooks/
      web-server.yml
    roles/
  policies/
  pipelines/
  docs/
```

Thư mục chỉ là ví dụ. Một tổ chức có thể tách repository theo nhóm hoặc theo vòng đời phát hành. Điều cần giữ là các artifact được phiên bản hóa, đầu vào và đầu ra được công bố, quyền truy cập được giới hạn và người sở hữu từng thành phần được xác định.

### Ví dụ hợp đồng đầu ra

Image pipeline có thể phát hành metadata dạng JSON để job IaC sử dụng:

```json
{
  "image_id": "ami-0123456789abcdef0",
  "image_version": "web-base-2026.12.02",
  "source_commit": "4f8a1c2",
  "scan_status": "passed"
}
```

Đây là dữ liệu minh họa, không phải ID hoặc phiên bản dùng cho môi trường thật. Pipeline cần xác minh `scan_status` đạt và image ID thuộc đúng tài khoản/vùng trước khi truyền cho Terraform. Với container, nên bàn giao image digest thay vì chỉ dùng tag có thể bị ghi đè.

Terraform có thể nhận image ID qua biến:

```hcl
variable "approved_image_id" {
  description = "Image ID đã được image pipeline phê duyệt"
  type        = string
}

resource "aws_instance" "web" {
  ami           = var.approved_image_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id
}
```

Sau khi apply, Terraform xuất resource ID và địa chỉ cần thiết cho bước cấu hình:

```hcl
output "web_instance_ids" {
  value = [aws_instance.web.id]
}
```

Output không nên chứa bí mật. Nếu công cụ cần thông tin nhạy cảm ở bước sau, hãy truyền secret reference hoặc cấp quyền truy cập trực tiếp đến secret manager thay vì xuất giá trị bí mật qua log pipeline.

## 7. Phối hợp state, state backend và vòng đời

Mỗi công cụ có thể duy trì một loại trạng thái riêng. Terraform có state backend; Kubernetes có trạng thái đối tượng trong API server; Ansible thường không dùng state tập trung theo cùng mô hình mà hội tụ máy đích khi playbook chạy; image pipeline phát hành artifact bất biến; secret manager quản lý phiên bản và vòng đời bí mật.

Không nên gộp mọi trạng thái vào một nơi chỉ để đơn giản hóa. Thay vào đó, cần xác định:

- Công cụ nào là chủ sở hữu của từng loại tài nguyên hoặc cấu hình.
- State được lưu ở đâu, ai có quyền đọc/ghi và cơ chế khóa hoặc điều phối là gì.
- Artifact và state có thể liên kết bằng commit, release ID hoặc deployment ID nào.
- Khi tài nguyên bị thay thế hoặc xóa, công cụ nào cập nhật inventory, DNS, monitoring và quyền truy cập liên quan.
- Cách xử lý khi một bước đã thành công nhưng bước sau thất bại.

Ví dụ, Terraform có thể tạo máy ảo thành công nhưng Ansible thất bại khi cấu hình ứng dụng. Không nên xóa máy ảo theo phản xạ nếu tài nguyên đó vẫn hợp lệ. Pipeline cần ghi nhận bước provisioning đã thành công, điều tra lỗi cấu hình và chạy lại bước Ansible theo cách an toàn. Nếu quyết định hủy toàn bộ release, phải có quy trình bù rõ ràng cho từng hệ thống.

Khi tách state Terraform theo module hoặc môi trường, cần chọn ranh giới theo quyền sở hữu, vòng đời, quyền truy cập và tần suất thay đổi. Tránh chia state quá nhỏ khiến nhiều output và pipeline phụ thuộc lẫn nhau; cũng tránh một state quá lớn khiến mọi thay đổi nhỏ đều có phạm vi tác động rộng.

## 8. Bảo mật trong hệ sinh thái nhiều công cụ

Mỗi công cụ và mỗi lần bàn giao tạo thêm một ranh giới bảo mật. Một pipeline có thể đọc mã, lấy bí mật, tạo image, thay đổi hạ tầng và triển khai ứng dụng; quyền của pipeline vì vậy cần được thiết kế cẩn thận.

Các nguyên tắc cần duy trì:

- **Danh tính riêng cho từng bước:** image build, plan, apply, configuration và deployment không nhất thiết cần cùng một quyền.
- **Quyền tối thiểu:** giới hạn quyền theo môi trường và tài nguyên; tránh dùng credential quản trị toàn tài khoản cho mọi job.
- **Credential ngắn hạn:** ưu tiên workload identity hoặc cơ chế federation thay cho khóa cloud dài hạn lưu trong CI variables.
- **Bí mật ngoài repository:** chỉ lưu secret reference trong mã; lấy giá trị từ secret manager khi job hoặc workload cần.
- **Artifact có nguồn gốc:** ghi nhận commit nguồn, phiên bản công cụ, kết quả scan và digest của artifact.
- **Log an toàn:** không in token, private key, secret value, state hoặc plan nhạy cảm vào log có quyền truy cập rộng.
- **Phê duyệt theo rủi ro:** thay đổi production, quyền truy cập, mạng và tài nguyên dữ liệu cần kiểm soát tương xứng.

Policy engine có thể kiểm tra cấu hình ở nhiều điểm: mã IaC trước plan, plan trước apply, image sau build và manifest trước khi đưa vào cluster. Cần tránh chỉ kiểm tra một lần ở đầu pipeline nếu artifact hoặc cấu hình có thể bị thay đổi sau đó.

## 9. Observability và trách nhiệm vận hành

Observability cung cấp bằng chứng về trạng thái thực tế, nhưng không nên tự động trở thành một nguồn ghi cấu hình hạ tầng khác nếu chưa có thiết kế rõ. Monitoring có thể phát hiện máy chủ thiếu health check hoặc workload crash loop; hệ thống tự phục hồi hoặc autoscaling có thể điều chỉnh một số trạng thái runtime theo chính sách đã khai báo.

Phải xác định ranh giới giữa điều chỉnh tự động ở runtime và cấu hình do IaC sở hữu. Ví dụ, autoscaler có thể thay đổi số replica Kubernetes trong giới hạn min/max do manifest khai báo. Terraform không nên liên tục ghi đè trường replica nếu controller khác chịu trách nhiệm điều chỉnh số lượng đó. Tương tự, autoscaling group có thể thay đổi số máy thực tế trong phạm vi min/max; IaC thường quản lý chính sách và giới hạn, không cố định số instance đang chạy tại từng thời điểm.

Để dễ điều tra, các công cụ nên ghi nhận những định danh chung như:

- Commit SHA hoặc release tag.
- Pipeline run ID và deployment ID.
- Môi trường, vùng triển khai và service name.
- Image digest hoặc image ID.
- IaC workspace/state hoặc resource group tương ứng.
- Thời điểm, người hoặc danh tính thực thi và kết quả.

Khi có sự cố, các định danh này giúp nối log từ CI/CD, IaC, configuration management, cloud audit log và ứng dụng. Nhóm có thể xác định thay đổi nào đi trước sự cố, công cụ nào thực hiện và trạng thái nào cần khôi phục.

## 10. Các anti-pattern khi phối hợp nhiều công cụ

| Anti-pattern | Hệ quả | Cách xử lý |
|---|---|---|
| Terraform và script cùng sửa một security group | Drift và ghi đè lẫn nhau | Chỉ định một chủ sở hữu; công cụ khác chỉ đọc hoặc cung cấp đề xuất |
| Terraform và GitOps cùng quản lý một Deployment | Hai controller liên tục tranh quyền cập nhật | Chia rõ cluster infrastructure và workload ownership |
| CI pipeline chứa credential quản trị dùng chung | Khó truy vết và phạm vi ảnh hưởng lớn | Tách danh tính theo job, quyền tối thiểu và credential ngắn hạn |
| Dùng tag image có thể thay đổi làm đầu vào production | Cùng một commit có thể triển khai artifact khác nhau | Pin digest hoặc ID artifact bất biến |
| Truyền output nhạy cảm qua log hoặc artifact | Lộ bí mật và dữ liệu state | Dùng secret reference và kênh truyền được bảo vệ |
| Nhiều pipeline apply cùng state | Xung đột cập nhật hoặc khóa state | Dùng state locking và giới hạn concurrency |
| Không có chủ sở hữu cho bước sau provisioning | Tài nguyên được tạo nhưng ứng dụng không sẵn sàng | Xác định owner, SLA và điều kiện bàn giao cho từng bước |
| Monitoring tự sửa cấu hình mà không có quy tắc | Thay đổi khó truy vết và xung đột với IaC | Ghi rõ phạm vi self-healing và đồng bộ trạng thái mong muốn |

## 11. Danh sách kiểm tra thiết kế toolchain

- [ ] Mỗi loại tài nguyên và trạng thái có chủ sở hữu chính.
- [ ] Không có hai công cụ cùng ghi một tài nguyên nếu chưa có cơ chế điều phối được thiết kế rõ.
- [ ] Source of truth cho mã, state, image, secret, policy và runtime đã được xác định.
- [ ] Đầu vào và đầu ra giữa các bước có schema, phiên bản và định danh ổn định.
- [ ] Pipeline liên kết commit, artifact, plan, apply và deployment bằng ID có thể truy vết.
- [ ] Quyền của từng job và workload được giới hạn theo nhiệm vụ.
- [ ] Bí mật không đi qua Git, log hoặc artifact không được bảo vệ.
- [ ] State backend có phân quyền, mã hóa, khóa và sao lưu phù hợp.
- [ ] Có quy trình xử lý lỗi một phần và chuyển giao quyền sở hữu tài nguyên.
- [ ] Observability xác minh trạng thái sau triển khai và cung cấp bằng chứng điều tra.

Một hệ sinh thái IaC hiệu quả không phụ thuộc vào số lượng công cụ mà phụ thuộc vào cách chúng phối hợp. Khi mỗi công cụ có phạm vi sở hữu rõ ràng, nguồn sự thật được thống nhất và các bước bàn giao có hợp đồng kiểm chứng được, nhóm có thể kết hợp provisioning, cấu hình, triển khai, bảo mật và quan sát mà vẫn giữ hệ thống dễ kiểm soát, tái tạo và vận hành.
