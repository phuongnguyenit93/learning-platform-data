# Tài nguyên đã được tạo khác với dịch vụ đã sẵn sàng sử dụng

Khi triển khai hạ tầng bằng Infrastructure as Code (IaC), một lệnh tạo máy ảo hoặc cơ sở dữ liệu có thể kết thúc thành công trong khi ứng dụng vẫn chưa thể sử dụng. Máy ảo đã có trạng thái `running` nhưng hệ điều hành còn đang khởi tạo; cổng SSH đã mở nhưng dịch vụ web chưa tải xong cấu hình; cơ sở dữ liệu đã được cấp phát nhưng chưa hoàn tất phục hồi dữ liệu; load balancer đã tồn tại nhưng chưa có backend khỏe mạnh.

**Tài nguyên được tạo thành công không đồng nghĩa dịch vụ đã sẵn sàng phục vụ yêu cầu.** Tạo tài nguyên là một bước trong vòng đời hạ tầng. Readiness còn phụ thuộc vào quá trình khởi động hệ điều hành, cài đặt và cấu hình phần mềm, kết nối mạng, phụ thuộc dữ liệu, kiểm tra sức khỏe và khả năng xử lý yêu cầu thực tế.

Trong IaC, dependency graph giúp sắp xếp thứ tự thao tác giữa các tài nguyên. Tuy nhiên, một cạnh phụ thuộc chỉ bảo đảm công cụ thực hiện thao tác theo thứ tự mà nó hiểu; cạnh đó không tự chứng minh dịch vụ ở tầng ứng dụng đã sẵn sàng. Muốn điều phối đúng, nhóm phải xác định rõ điều kiện hoàn thành ở từng lớp và kiểm tra readiness bằng tín hiệu phù hợp.

## Phân biệt tạo tài nguyên và readiness

Một lần triển khai thường đi qua nhiều trạng thái. Các trạng thái này có thể được nền tảng biểu diễn bằng tên khác nhau, nhưng về mặt vận hành có thể phân biệt như sau:

| Giai đoạn | Điều gì đã xảy ra? | Điều gì vẫn có thể chưa sẵn sàng? |
|---|---|---|
| Yêu cầu được chấp nhận | API nhận yêu cầu tạo hoặc cập nhật tài nguyên | Tài nguyên có thể chưa tồn tại hoặc chưa được cấp phát |
| Tài nguyên được cấp phát | Nền tảng đã tạo đối tượng và cấp định danh | Tài nguyên có thể đang ở trạng thái provisioning hoặc pending |
| Control plane báo sẵn sàng | API nền tảng báo tài nguyên đạt trạng thái mục tiêu, ví dụ `available` hoặc `active` | Hệ điều hành, agent hoặc data plane có thể chưa hoạt động |
| Hệ điều hành có thể truy cập | Máy phản hồi qua SSH, WinRM hoặc giao thức quản trị | Cloud-init, package, cấu hình và ứng dụng có thể còn đang khởi động |
| Tiến trình ứng dụng đang chạy | Service hoặc container đã khởi động | Ứng dụng có thể chưa kết nối được database, cache hoặc dịch vụ bên ngoài |
| Readiness đạt yêu cầu | Health check xác nhận ứng dụng có thể nhận loại lưu lượng dự kiến | Các chức năng khác hoặc một số phụ thuộc tùy chọn vẫn có thể chưa hoạt động |

Ví dụ, API cloud có thể trả về thông tin một máy ảo với trạng thái `running`. Trạng thái này thường nói rằng máy đã được khởi động ở lớp nền tảng. Nó không khẳng định cloud-init đã chạy xong, package đã được cài, cấu hình ứng dụng hợp lệ hoặc endpoint HTTP trả về phản hồi đúng.

Tương tự, một dịch vụ cơ sở dữ liệu được nhà cung cấp báo `available` có thể đã sẵn sàng ở lớp dịch vụ được quản lý. Tuy vậy, ứng dụng vẫn có thể không kết nối được do security group, DNS, route, tài khoản, quyền database hoặc giới hạn kết nối. Cần kiểm tra điều kiện mà ứng dụng thực sự cần.

## Các lớp readiness cần xem xét

Readiness không phải một trạng thái duy nhất áp dụng cho mọi hệ thống. Tùy tài nguyên và mục đích sử dụng, nhóm có thể cần xác minh một hoặc nhiều lớp:

1. **Control-plane readiness:** API quản lý của nhà cung cấp báo tài nguyên đã hoàn tất provisioning và có thể được cấu hình tiếp.
2. **Network readiness:** DNS phân giải đúng, route tồn tại, firewall cho phép lưu lượng và endpoint có thể được tiếp cận từ vùng chạy ứng dụng.
3. **Machine readiness:** máy đã khởi động, hệ điều hành hoạt động và giao thức quản trị như SSH hoặc WinRM phản hồi.
4. **Bootstrap readiness:** cloud-init, startup script, agent hoặc quá trình cài đặt ban đầu đã hoàn tất.
5. **Process readiness:** tiến trình ứng dụng đã chạy và không thoát ngay sau khi khởi động.
6. **Dependency readiness:** ứng dụng kết nối được tới database, cache, message broker, DNS, secret manager hoặc dịch vụ mà nó cần.
7. **Application readiness:** endpoint hoặc phép kiểm tra nghiệp vụ xác nhận ứng dụng có thể xử lý yêu cầu theo điều kiện đã định.
8. **Traffic readiness:** load balancer, ingress hoặc service discovery đã nhận diện instance là khỏe mạnh và có thể chuyển lưu lượng tới đó.

Không phải mọi lần triển khai đều cần chờ tất cả các lớp. Ví dụ, một module chỉ tạo bucket lưu trữ có thể chỉ cần xác minh API và quyền truy cập. Một cụm ứng dụng web có thể cần đợi node, network plugin, DNS, storage, workload và ingress cùng hoạt động. Điều kiện chờ nên gắn với mục đích của bước tiếp theo.

## Dependency graph điều khiển thứ tự, không tự chứng minh dịch vụ khỏe

Dependency graph là đồ thị mô tả quan hệ giữa tài nguyên hoặc thao tác. Trong Terraform, một tham chiếu thuộc tính giữa các resource thường tạo ra phụ thuộc ngầm. `depends_on` có thể khai báo phụ thuộc tường minh khi quan hệ không thể hiện qua tham chiếu dữ liệu.

Ví dụ, subnet tham chiếu ID của VPC nên Terraform biết VPC cần được tạo trước subnet. Một instance tham chiếu subnet và security group nên các tài nguyên đó được tạo trước khi instance được cấu hình. Đồ thị cũng giúp Terraform xác định thứ tự cập nhật và hủy tài nguyên.

```mermaid
flowchart TD
    A[VPC] --> B[Subnet]
    A --> C[Security group]
    B --> D[Virtual machine]
    C --> D
    D --> E[Operating system bootstrap]
    E --> F[Application process]
    F --> G[Application readiness check]
    G --> H[Load balancer traffic]
```

Các cạnh từ VPC tới subnet và từ subnet/security group tới máy ảo có thể được biểu diễn trực tiếp bằng tham chiếu tài nguyên trong IaC. Những bước như bootstrap hệ điều hành, khởi động ứng dụng và kiểm tra endpoint thường thuộc một quy trình cấu hình hoặc triển khai khác. Không phải tất cả các bước này đều là resource trong Terraform graph.

Một lệnh `terraform apply` thành công thường có nghĩa provider đã hoàn tất các thao tác mà resource đó yêu cầu và Terraform đã cập nhật state. Provider có thể thực hiện polling hoặc waiter để chờ API nền tảng báo trạng thái phù hợp. Tuy nhiên, mức chờ đó phụ thuộc vào từng provider và resource. Ngay cả khi provider chờ đến trạng thái `running` hoặc `available`, đó vẫn thường là trạng thái vòng đời do control plane báo cáo, không phải kết quả kiểm thử nghiệp vụ của ứng dụng.

Vì vậy, cần phân biệt:

- **Dependency của tài nguyên:** tài nguyên A phải tồn tại hoặc được cấu hình trước khi thao tác với B.
- **Điều kiện sẵn sàng của dịch vụ:** một endpoint hoặc phép kiểm tra cụ thể phải thành công trước khi chuyển sang bước tiếp theo.
- **Điều kiện chấp nhận triển khai:** hệ thống phải đáp ứng tiêu chí về chức năng, hiệu năng hoặc độ sẵn sàng trước khi nhận lưu lượng sản xuất.

Một đồ thị tài nguyên đúng là nền tảng cần thiết, nhưng readiness phải được kiểm chứng ở lớp tương ứng.

## Tham chiếu ngầm và `depends_on` trong Terraform

Ưu tiên biểu diễn dependency bằng tham chiếu thuộc tính. Ví dụ:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.40.1.0/24"
}
```

Terraform suy ra subnet phụ thuộc vào VPC thông qua `aws_vpc.application.id`. Khi tạo, VPC được xử lý trước subnet; khi hủy, thứ tự được đảo lại để subnet được hủy trước VPC.

`depends_on` dành cho phụ thuộc thật sự nhưng không thể hiện qua tham chiếu thuộc tính. Ví dụ, một instance cần một policy attachment được áp dụng trước khi khởi động để workload có quyền lấy dữ liệu từ dịch vụ khác:

```hcl
resource "aws_iam_role_policy_attachment" "application_access" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application_access.arn
}

resource "aws_instance" "application" {
  ami                  = var.application_ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application_access
  ]
}
```

Đoạn mã minh họa quan hệ thứ tự giữa attachment và instance. Nó không bảo đảm ứng dụng bên trong instance đã lấy được credential hoặc gọi API thành công. Sau khi máy khởi động, vẫn cần kiểm tra danh tính runtime và quyền truy cập thật.

Không nên thêm `depends_on` vào mọi resource chỉ để làm đồ thị có vẻ rõ ràng. Phụ thuộc quá rộng có thể làm plan khó hiểu, giảm khả năng chạy song song và khiến thay đổi ở một tài nguyên kéo theo việc đọc lại hoặc cập nhật nhiều tài nguyên không liên quan. Dùng tham chiếu dữ liệu khi có thể và chỉ dùng phụ thuộc tường minh khi có lý do kỹ thuật rõ ràng.

## Provider waiter và timeout

Nhiều provider có cơ chế chờ trạng thái của tài nguyên sau khi gửi yêu cầu tạo, cập nhật hoặc xóa. Ví dụ, provider có thể polling API đến khi máy ảo đạt trạng thái `running`, database đạt `available` hoặc một cụm đạt trạng thái hoạt động.

Các waiter này hữu ích vì API của cloud thường xử lý bất đồng bộ: yêu cầu tạo tài nguyên được chấp nhận trước, quá trình provisioning diễn ra sau. Provider có thể không trả về ngay mà chờ trạng thái mục tiêu trong một khoảng thời gian.

Resource cũng có thể cho phép cấu hình timeout cho các thao tác create, update hoặc delete. Timeout cần phù hợp với thời gian provisioning thực tế và giới hạn pipeline. Đặt timeout quá ngắn tạo lỗi giả khi dịch vụ đang khởi tạo bình thường; đặt quá dài khiến pipeline treo lâu khi tài nguyên thực sự gặp sự cố.

Ví dụ cấu hình timeout theo cú pháp mà một số resource/provider hỗ trợ:

```hcl
resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = var.database_instance_class
  allocated_storage = 50

  username = var.database_username
  password = var.database_password

  timeouts {
    create = "90m"
    update = "90m"
    delete = "90m"
  }
}
```

Đây là ví dụ rút gọn về ý tưởng timeout; cấu hình database thực tế cần bổ sung các thuộc tính bắt buộc, quản lý secret an toàn và kiểm tra khả năng của phiên bản provider đang dùng. Không phải resource nào cũng hỗ trợ khối `timeouts` hoặc cùng tên thao tác.

Ngay cả khi provider waiter hoàn tất, nhóm vẫn cần kiểm tra các điều kiện ngoài phạm vi waiter như kết nối ứng dụng, schema database, quyền truy cập hoặc health endpoint.

## Vì sao chờ cổng mở vẫn chưa đủ?

Một phép kiểm tra TCP có thể xác nhận cổng đang lắng nghe. Điều đó không nhất thiết chứng minh dịch vụ xử lý yêu cầu đúng.

Ví dụ, cổng 8080 có thể đã mở nhưng:

- Ứng dụng chưa tải xong cấu hình hoặc chưa kết nối được database.
- Web server trả mã lỗi 500 vì thiếu biến môi trường.
- Tiến trình đang khởi động nhưng chưa nạp dữ liệu hoặc cache.
- Endpoint chỉ phản hồi ở node cục bộ nhưng load balancer không thể truy cập.
- Ứng dụng trả HTTP 200 cho trang gốc dù chức năng nghiệp vụ chính đang lỗi.

Vì vậy, nên dùng nhiều cấp kiểm tra phù hợp:

| Phép kiểm tra | Xác nhận điều gì? | Giới hạn |
|---|---|---|
| DNS lookup | Tên dịch vụ phân giải được | Không chứng minh endpoint có thể kết nối |
| TCP connect | Có thể thiết lập kết nối tới cổng | Không chứng minh giao thức hoặc ứng dụng hoạt động đúng |
| SSH/WinRM check | Có thể truy cập máy để quản trị | Không chứng minh ứng dụng đã sẵn sàng |
| HTTP health endpoint | Ứng dụng trả trạng thái theo hợp đồng health check | Phụ thuộc chất lượng endpoint và các dependency mà nó kiểm tra |
| Synthetic transaction | Một luồng nghiệp vụ đại diện có thể hoàn tất | Tốn thời gian hơn và cần dữ liệu kiểm thử an toàn |
| Load balancer health | Backend được load balancer đánh giá là đủ khỏe để nhận lưu lượng | Có thể khác với khả năng xử lý của toàn bộ nghiệp vụ |

Health endpoint nên phản ánh đúng mục đích. Endpoint readiness có thể kiểm tra những phụ thuộc bắt buộc như database hoặc message broker. Endpoint liveness nên xác định tiến trình còn hoạt động và có thể tiếp tục chạy. Không nên để liveness phụ thuộc quá nhiều vào dịch vụ bên ngoài, vì sự cố ở một dependency có thể khiến nhiều instance cùng bị khởi động lại và làm tình hình nghiêm trọng hơn.

## Chờ máy và dịch vụ bằng Ansible

Sau khi IaC tạo máy ảo, một công cụ quản lý cấu hình như Ansible có thể đợi máy sẵn sàng kết nối rồi mới cài đặt hoặc kiểm tra ứng dụng. Module `wait_for` có thể chờ cổng TCP, file hoặc điều kiện liên quan trên host.

Ví dụ chờ SSH mở từ control node:

```yaml
---
- name: Wait for new web hosts
  hosts: web
  gather_facts: false
  tasks:
    - name: Wait until SSH is reachable
      ansible.builtin.wait_for:
        host: "{{ ansible_host | default(inventory_hostname) }}"
        port: 22
        state: started
        delay: 5
        timeout: 300
      delegate_to: localhost
      become: false
```

Task này xác nhận control node có thể mở kết nối TCP tới SSH. Nó chưa xác nhận đăng nhập thành công hoặc ứng dụng đã sẵn sàng. Sau bước đó, Ansible có thể thu thập facts, cấu hình máy và chạy health check.

Ví dụ kiểm tra endpoint readiness cục bộ của ứng dụng:

```yaml
- name: Wait for application readiness
  hosts: web
  gather_facts: false
  tasks:
    - name: Check application health endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health/ready
        method: GET
        status_code: 200
        return_content: false
      register: app_health
      retries: 30
      delay: 10
      until: app_health.status == 200
```

Task thứ hai chờ endpoint trả HTTP 200, tối đa khoảng thời gian do số lần thử và độ trễ quyết định. Endpoint phải được thiết kế để trả trạng thái phù hợp với readiness. Nếu ứng dụng dùng HTTPS, cần kiểm tra chứng thư theo trust store đúng thay vì tắt xác minh TLS.

Khi chạy qua Ansible, cần phân biệt timeout của việc chờ cổng, timeout của HTTP request và tổng thời gian job. Nếu không giới hạn từng lớp, một host lỗi có thể giữ pipeline quá lâu. Nên ghi lại host, endpoint và lỗi cuối cùng để hỗ trợ chẩn đoán.

## Cloud-init và startup script

Cloud-init hoặc startup script thường được dùng để thực hiện công việc khởi tạo máy khi boot lần đầu: tạo user, cài package, ghi file cấu hình, đăng ký agent hoặc khởi động ứng dụng. API cloud có thể báo instance đã chạy trong khi cloud-init vẫn đang thực hiện các bước này.

Nếu bước triển khai tiếp theo phụ thuộc vào cloud-init, cần có tín hiệu hoàn thành rõ ràng. Trên một số hệ Linux dùng cloud-init, có thể kiểm tra trạng thái bằng:

```bash
cloud-init status --wait
```

Lệnh này chờ các giai đoạn cloud-init kết thúc và trả trạng thái. Cần xác minh hệ điều hành image có cài cloud-init và phiên bản hỗ trợ tùy chọn này. Nếu startup script do nền tảng khác quản lý, dùng cơ chế trạng thái hoặc log tương ứng.

Không nên chỉ đợi một khoảng thời gian cố định rồi giả định bootstrap đã hoàn tất. Thời gian cài package có thể thay đổi theo tải hệ thống, tốc độ mirror, kích thước image hoặc sự cố mạng. Một tín hiệu hoàn tất có ý nghĩa giúp phát hiện cả trường hợp thành công lẫn thất bại.

Startup script cũng cần được thiết kế để chạy an toàn theo mô hình của nền tảng. Nếu script có thể chạy lại, hãy bảo đảm thao tác idempotent hoặc ghi nhận trạng thái hoàn thành. Nếu nó chỉ chạy một lần, cần có quy trình sửa lỗi và chạy lại có kiểm soát.

## Kubernetes readiness, startup và liveness probes

Trong Kubernetes, trạng thái Pod `Running` không đồng nghĩa container đã sẵn sàng nhận traffic. Kubernetes cung cấp ba loại probe chính để đánh giá vòng đời container:

- **Startup probe:** dùng cho ứng dụng khởi động chậm. Khi startup probe chưa thành công, kubelet chưa chạy liveness và readiness probe cho container đó.
- **Readiness probe:** xác định container có sẵn sàng nhận lưu lượng hay không. Pod chưa Ready thường không được đưa vào danh sách endpoint phục vụ của Service.
- **Liveness probe:** xác định container có cần được khởi động lại hay không khi tiến trình bị treo hoặc không thể phục hồi theo cách ứng dụng tự xử lý.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example.invalid/web:1.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Đây là cấu hình minh họa; image và endpoint phải được thay bằng giá trị thật. Startup probe cho phép ứng dụng có thời gian khởi động dài. Readiness probe kiểm tra khả năng nhận traffic. Liveness probe chỉ nên kiểm tra tiến trình có còn hoạt động và có thể tự phục hồi hay không.

Nếu readiness probe thất bại, Kubernetes có thể giữ Pod ở trạng thái chưa Ready và ngừng gửi lưu lượng qua Service tới Pod đó, trong khi container vẫn tiếp tục chạy. Nếu liveness probe thất bại liên tục vượt ngưỡng, kubelet có thể khởi động lại container. Cấu hình probe quá nhạy hoặc kiểm tra phụ thuộc ngoài không phù hợp có thể tạo vòng lặp restart và làm giảm khả năng phục vụ.

## Readiness của các dịch vụ phụ thuộc

Một ứng dụng có thể cần nhiều dịch vụ khác nhau trước khi được coi là sẵn sàng. Cần phân biệt dependency bắt buộc với dependency tùy chọn.

Ví dụ một ứng dụng web có thể phụ thuộc vào:

| Phụ thuộc | Điều kiện cần kiểm tra | Hành động khi chưa sẵn sàng |
|---|---|---|
| DNS | Tên database hoặc API phân giải đúng | Retry theo giới hạn, kiểm tra resolver và zone |
| Database | Kết nối được, xác thực thành công, schema tương thích | Chờ database, chạy migration theo quy trình riêng hoặc dừng triển khai |
| Cache | Kết nối được nếu cache là bắt buộc | Chờ endpoint hoặc dùng chế độ degraded nếu thiết kế cho phép |
| Message broker | Kết nối và xác nhận quyền publish/consume | Chờ broker hoặc giữ consumer ở trạng thái chưa sẵn sàng |
| Secret manager | Lấy được secret cần thiết bằng danh tính workload | Kiểm tra IAM, endpoint và quyền đọc; không ghi secret vào log |
| Object storage | Có thể truy cập bucket/container cần dùng | Kiểm tra policy, endpoint và quyền truy cập |
| Load balancer | Backend được đánh giá healthy | Kiểm tra health path, security rules và kết nối giữa các vùng |

Không nên để mọi dependency đều làm ứng dụng mất readiness nếu ứng dụng có thể tiếp tục phục vụ một phần chức năng. Ví dụ, nếu dịch vụ gửi email tạm thời không hoạt động nhưng không ảnh hưởng tới chức năng đọc dữ liệu, ứng dụng có thể tiếp tục nhận traffic và đưa tác vụ email vào hàng đợi. Ngược lại, nếu database là nguồn dữ liệu bắt buộc, readiness có thể cần phản ánh tình trạng kết nối database.

Readiness cần phù hợp với cách hệ thống xử lý lỗi. Nếu mỗi Pod đều kiểm tra một dịch vụ bên ngoài không ổn định và đánh dấu NotReady cùng lúc, toàn bộ ứng dụng có thể bị loại khỏi load balancer dù bản thân tiến trình vẫn hoạt động. Hãy thiết kế timeout, retry, circuit breaker và degraded mode phù hợp.

## Eventual consistency và độ trễ lan truyền

Một số nền tảng cập nhật trạng thái qua nhiều dịch vụ nội bộ. API có thể xác nhận một thay đổi đã được chấp nhận, nhưng các thành phần khác cần thời gian để nhìn thấy thay đổi đó. Đây là một dạng eventual consistency.

Ví dụ:

- Quy tắc firewall đã được tạo nhưng chưa áp dụng tới mọi node mạng.
- DNS record đã được cập nhật nhưng resolver hoặc cache vẫn giữ giá trị cũ.
- IAM policy đã được gắn nhưng quyền mới chưa có hiệu lực ở mọi API.
- Load balancer đã có target mới nhưng health check cần nhiều chu kỳ để đánh dấu target healthy.
- Database đã báo available nhưng quá trình khởi tạo schema hoặc đồng bộ dữ liệu vẫn đang chạy.

Vì vậy, không nên giả định một thao tác API trả thành công đồng nghĩa mọi thành phần đã quan sát được kết quả. Cần dùng waiter hoặc health check ở đúng điểm cần thiết, và thiết kế retry có giới hạn.

Retry nên có backoff để tránh gửi quá nhiều yêu cầu khi dịch vụ đang quá tải. Với các hệ thống phân tán, có thể thêm jitter để nhiều client không đồng loạt retry cùng thời điểm. Phân biệt lỗi tạm thời như timeout hoặc HTTP 503 với lỗi vĩnh viễn như cấu hình sai, quyền bị từ chối hoặc endpoint không tồn tại. Retry vô hạn không làm một cấu hình sai trở nên đúng.

## `time_sleep` không thay thế readiness check

Một cách làm dễ gặp là thêm một khoảng chờ cố định sau khi tạo tài nguyên:

```hcl
resource "time_sleep" "wait_for_boot" {
  depends_on      = [aws_instance.application]
  create_duration = "120s"
}
```

Resource này chờ đủ 120 giây sau dependency được xử lý. Nó không kiểm tra SSH, cloud-init, tiến trình ứng dụng hoặc health endpoint. Nếu máy khởi động trong 20 giây, pipeline vẫn chờ dư; nếu ứng dụng cần 5 phút hoặc đang lỗi, hết 120 giây vẫn không có bằng chứng readiness.

`time_sleep` có thể hữu ích trong một số tình huống đặc thù khi cần tạo khoảng đệm cho một hệ thống có độ trễ lan truyền đã biết và chưa có cơ chế quan sát tốt hơn. Tuy nhiên, không nên dùng nó làm tiêu chí duy nhất để xác nhận dịch vụ sẵn sàng. Ưu tiên waiter do provider hỗ trợ, tín hiệu trạng thái của nền tảng hoặc health check có ý nghĩa.

## Tổ chức các bước triển khai theo giai đoạn

Một quy trình IaC và triển khai ứng dụng có thể chia thành các giai đoạn để mỗi giai đoạn kiểm tra một loại readiness:

1. **Provision:** tạo network, security rules, máy, database, storage và các tài nguyên nền tảng.
2. **Wait for infrastructure:** chờ provider waiter hoặc API báo tài nguyên đạt trạng thái cần thiết.
3. **Bootstrap:** chờ cloud-init/startup script, SSH/WinRM và cài đặt cấu hình hệ điều hành.
4. **Deploy:** cài hoặc khởi chạy ứng dụng, cung cấp secret và cấu hình runtime.
5. **Verify application:** kiểm tra health endpoint, dependency bắt buộc và hành vi đại diện.
6. **Enable traffic:** đăng ký target hoặc mở lưu lượng khi instance đã healthy.
7. **Observe:** theo dõi lỗi, latency, log, metric và tình trạng sau khi nhận traffic.

```mermaid
flowchart TD
    A[Terraform plan/apply] --> B[Provider xác nhận tài nguyên]
    B --> C[Chờ máy và bootstrap]
    C --> D[Ansible hoặc cloud-init hoàn tất]
    D --> E[Triển khai ứng dụng]
    E --> F[Health check và dependency check]
    F --> G{Readiness đạt?}
    G -- Chưa --> H[Retry có giới hạn hoặc dừng để chẩn đoán]
    H --> F
    G -- Đạt --> I[Đưa vào load balancer]
    I --> J[Giám sát sau triển khai]
```

Trong pipeline, có thể tách job provisioning và job cấu hình/triển khai. Job sau nhận output đã được kiểm tra từ job trước, ví dụ địa chỉ máy, tên DNS hoặc ID cluster. Việc chuyển output cần bảo vệ dữ liệu nhạy cảm và tránh phụ thuộc vào định dạng log không ổn định.

Terraform tập trung quản lý vòng đời tài nguyên và dependency graph của nó. Việc điều phối cài đặt ứng dụng, chờ endpoint và kiểm thử nghiệp vụ thường phù hợp hơn với công cụ quản lý cấu hình, pipeline triển khai, hệ thống điều phối hoặc test runner chuyên dụng. Điều này giúp mỗi lớp chịu trách nhiệm cho loại trạng thái mà nó có thể quan sát đáng tin cậy.

## Xử lý timeout và triển khai dở dang

Một lần triển khai có thể thành công ở một số bước rồi thất bại ở bước readiness. Ví dụ, máy ảo đã được tạo và state đã cập nhật, nhưng cloud-init thất bại khi tải package. Nếu chạy lại toàn bộ pipeline, công cụ cần nhận diện máy hiện có và tiếp tục cấu hình thay vì tạo máy trùng.

Để xử lý trạng thái dở dang:

- Thiết kế task bootstrap và cấu hình có thể chạy lại an toàn.
- Ghi rõ bước nào đã hoàn tất và bước nào thất bại; giữ log đủ để xác định nguyên nhân.
- Dùng timeout theo từng lớp: provisioning, kết nối máy, bootstrap, ứng dụng và health check.
- Retry có giới hạn cho lỗi tạm thời; dừng sớm với lỗi cấu hình hoặc quyền không thể tự phục hồi.
- Tránh xóa tài nguyên đã tạo chỉ vì một health check thất bại, trừ khi quy trình rollback xác định rõ hành động đó an toàn.
- Có cách tiếp tục từ trạng thái hiện tại và cách khôi phục dịch vụ nếu thay đổi gây gián đoạn.
- Kiểm tra lại readiness sau khi sửa lỗi trước khi mở traffic.

Không nên dùng timeout dài để che giấu lỗi khởi động. Nếu một service liên tục không đạt readiness, cần trả lỗi có ngữ cảnh như endpoint không phản hồi, chứng thư không hợp lệ, database từ chối kết nối hoặc schema migration thất bại.

## Quan sát và chẩn đoán readiness

Readiness check cần cung cấp đủ thông tin để người vận hành phân biệt tài nguyên chưa được tạo, máy chưa truy cập được và ứng dụng không khỏe. Một bộ tín hiệu hữu ích gồm:

- **Trạng thái nền tảng:** trạng thái resource từ API cloud hoặc nền tảng ảo hóa, thời gian provisioning và lỗi từ control plane.
- **Trạng thái máy:** thời điểm boot, cloud-init log, SSH/WinRM, CPU, bộ nhớ, disk và agent.
- **Trạng thái ứng dụng:** process status, readiness endpoint, startup time, exception và log ứng dụng.
- **Trạng thái dependency:** lỗi kết nối database, cache, broker, DNS, secret manager và storage.
- **Trạng thái traffic:** health target, tỷ lệ request thành công, latency, số kết nối và lỗi 4xx/5xx.
- **Thông tin triển khai:** commit, image digest, plan ID, phiên bản module, thời điểm apply và người phê duyệt.

Health endpoint nên trả trạng thái có ý nghĩa và tránh tiết lộ thông tin nhạy cảm. Không trả password, connection string, token hoặc chi tiết nội bộ không cần thiết trong body phản hồi. Log cần ghi mã lỗi và dependency liên quan nhưng không in secret.

## Ví dụ tổng hợp: triển khai một dịch vụ web

Giả sử nhóm dùng Terraform để tạo VPC, subnet, security group, ba máy ảo và một load balancer. Ansible cấu hình Nginx và ứng dụng. Load balancer chỉ nên gửi traffic tới máy đã vượt qua health check.

Luồng triển khai:

1. Terraform tạo VPC, subnet và security group. Các tham chiếu resource xác định quan hệ phụ thuộc.
2. Terraform tạo máy ảo và load balancer. Provider chờ trạng thái vòng đời mà API cloud hỗ trợ.
3. Pipeline lấy địa chỉ máy từ output, kiểm tra DNS/route và chờ SSH mở.
4. Ansible chạy bootstrap, cài runtime, triển khai cấu hình và khởi động ứng dụng.
5. Ansible gọi `/health/ready` cho từng máy, retry theo timeout đã định.
6. Load balancer health check đánh giá target theo endpoint và ngưỡng cấu hình.
7. Chỉ khi target healthy, nhóm xác nhận lưu lượng có thể được chuyển tới máy đó.
8. Sau triển khai, pipeline hoặc hệ thống giám sát theo dõi tỷ lệ lỗi, latency và trạng thái dependency.

Nếu máy ảo ở trạng thái `running` nhưng `/health/ready` trả 503 vì database chưa sẵn sàng, pipeline không nên coi bước triển khai đã hoàn tất. Nhóm cần xác định database đang provisioning, mạng chưa cho phép kết nối hay thông tin xác thực sai. Khi nguyên nhân được khắc phục, health check có thể chạy lại và target được đưa vào phục vụ.

Trong thiết kế này, dependency graph Terraform điều phối tài nguyên nền tảng; Ansible điều phối cấu hình máy; health check ứng dụng xác nhận khả năng phục vụ; load balancer kiểm soát đường traffic. Mỗi bước xác minh một điều kiện riêng và cung cấp tín hiệu rõ ràng cho bước tiếp theo.

## Những sai lầm thường gặp

- **Coi `apply` thành công là ứng dụng đã sẵn sàng:** provider có thể chỉ chờ trạng thái control plane. Thêm kiểm tra ở lớp máy và ứng dụng.
- **Dùng `depends_on` thay cho health check:** phụ thuộc chỉ điều khiển thứ tự thao tác. Dùng tín hiệu readiness để xác nhận dịch vụ.
- **Chỉ kiểm tra cổng TCP:** cổng mở không chứng minh ứng dụng xử lý yêu cầu đúng. Kiểm tra endpoint hoặc giao dịch đại diện.
- **Chờ một khoảng cố định:** thời gian khởi động biến động và sleep không phát hiện lỗi. Dùng waiter hoặc điều kiện có timeout.
- **Đưa mọi dependency vào readiness:** một dịch vụ tùy chọn bị lỗi có thể làm toàn bộ ứng dụng ngừng nhận traffic. Phân biệt dependency bắt buộc và chức năng có thể degraded.
- **Dùng liveness để kiểm tra dependency bên ngoài:** sự cố database có thể làm mọi container restart liên tục. Đặt logic dependency phù hợp trong readiness hoặc circuit breaker.
- **Retry vô hạn:** pipeline có thể bị treo và che giấu lỗi cấu hình. Dùng giới hạn, backoff và thông báo nguyên nhân.
- **Không xử lý trạng thái dở dang:** tài nguyên đã tạo nhưng bootstrap thất bại có thể bị tạo trùng khi chạy lại. Thiết kế thao tác idempotent và quy trình tiếp tục.
- **Mở traffic trước health check:** instance chưa sẵn sàng có thể nhận request và làm tăng lỗi người dùng. Chỉ đăng ký hoặc mở traffic sau khi đạt tiêu chí.
- **Health endpoint luôn trả 200:** kiểm tra không phản ánh trạng thái thật. Xác định rõ điều kiện readiness và kiểm thử endpoint.

## Checklist xác nhận dịch vụ sẵn sàng

Trước khi chuyển sang bước triển khai hoặc mở traffic, hãy xác nhận những điều kiện phù hợp với hệ thống:

- API nền tảng báo tài nguyên đạt trạng thái mục tiêu và không còn thao tác provisioning đang chờ.
- DNS, route, firewall và security rules cho phép luồng kết nối cần thiết.
- Máy có thể truy cập qua giao thức quản trị nếu bước tiếp theo cần cấu hình từ xa.
- Cloud-init hoặc startup script đã hoàn tất và không báo lỗi chưa xử lý.
- Package, runtime, chứng thư, file cấu hình và service đã ở trạng thái mong muốn.
- Ứng dụng phản hồi health endpoint theo hợp đồng readiness.
- Các dependency bắt buộc có thể được truy cập bằng danh tính runtime.
- Load balancer hoặc service discovery đánh dấu instance healthy.
- Timeout và retry có giới hạn; lỗi cuối cùng có thông tin đủ để chẩn đoán.
- Log, metric và thông tin phiên bản triển khai đã được ghi nhận.
- Có phương án tiếp tục, rollback hoặc phục hồi khi một bước readiness thất bại.

## Kết luận

Dependency graph giúp IaC sắp xếp thứ tự tạo, cập nhật và hủy tài nguyên. Trạng thái tài nguyên do provider hoặc API báo cáo chỉ xác nhận điều kiện ở lớp mà nền tảng quản lý. Máy, hệ điều hành, bootstrap, ứng dụng và các dependency có thể cần thêm thời gian cùng những phép kiểm tra riêng trước khi sẵn sàng nhận traffic.

Để triển khai đáng tin cậy, hãy kết hợp tham chiếu resource và `depends_on` cho quan hệ hạ tầng, waiter/timeout cho vòng đời tài nguyên, công cụ cấu hình để chuẩn bị máy, health check để xác nhận ứng dụng và kiểm tra load balancer trước khi mở lưu lượng. Khi mỗi giai đoạn có điều kiện hoàn thành rõ ràng, pipeline có thể phát hiện lỗi đúng lớp, tiếp tục an toàn sau thất bại và tránh nhầm lẫn giữa “đã tạo” với “đã sẵn sàng sử dụng”.
