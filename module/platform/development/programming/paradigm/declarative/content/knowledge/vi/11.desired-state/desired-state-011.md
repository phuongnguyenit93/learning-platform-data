# Ví dụ từ công cụ hạ tầng đến bộ điều khiển tài nguyên

## 1. Một mục tiêu, nhiều cách mô tả

Giả sử một nhóm cần triển khai dịch vụ web có ba bản sao, dùng một phiên bản image xác định, mở cổng HTTPS và có đủ tài nguyên để phục vụ yêu cầu. Có thể đạt mục tiêu này bằng nhiều công cụ:

- Công cụ Infrastructure as Code (IaC) mô tả máy ảo, mạng, đĩa và các tài nguyên cloud cần tạo.
- Công cụ quản lý cấu hình mô tả package, file cấu hình và service cần có trên máy.
- Công cụ điều phối container mô tả service, network, volume và số container mong muốn.
- Nền tảng điều khiển tài nguyên mô tả Deployment, Service, Secret hoặc một custom resource; các controller liên tục điều chỉnh trạng thái thực tế.

Các công cụ này đều có thể dùng cách khai báo: người dùng mô tả tài nguyên hoặc trạng thái đích, còn công cụ quyết định chuỗi thao tác để đạt mục tiêu. Tuy nhiên, chúng khác nhau về phạm vi quản lý, thời điểm chạy, cách lưu trạng thái và cách phản ứng khi tài nguyên thay đổi sau lần triển khai đầu tiên.

Một điểm cần giữ rõ: **khai báo mô tả điều cần đạt; engine hoặc controller quyết định cách thực hiện**. Tính khai báo không có nghĩa bên dưới không có các bước tuần tự, API, vòng lặp hay thao tác có tác dụng phụ.

## 2. Bản đồ các lớp trong một hệ thống hạ tầng

Một dịch vụ thường đi qua nhiều lớp:

~~~text
Mục tiêu sản phẩm
  "Dịch vụ checkout chạy ổn định"
          |
          v
Đặc tả hạ tầng (IaC)
  mạng, máy, đĩa, load balancer
          |
          v
Đặc tả cấu hình máy
  package, user, file cấu hình, service
          |
          v
Đặc tả workload
  image, replicas, ports, resources
          |
          v
Bộ điều khiển tài nguyên
  observe -> diff -> act -> observe
          |
          v
Tài nguyên và tiến trình thực tế
  VM, container, network, storage
          |
          v
Kiểm tra readiness và khả năng phục vụ
~~~

Các lớp có thể được quản lý bởi những công cụ khác nhau. IaC có thể tạo cluster; hệ thống cấu hình cài agent; nền tảng điều phối chạy workload; controller ứng dụng có thể tạo database hoặc cấu hình một dịch vụ bên ngoài. Ranh giới trách nhiệm cần được xác định để các công cụ không cùng ghi đè một tài nguyên.

## 3. Infrastructure as Code: mô tả tài nguyên hạ tầng

IaC cho phép mô tả tài nguyên bằng file có thể lưu trong version control, review và tái sử dụng. Ví dụ HCL theo phong cách Terraform:

~~~hcl
variable "ami_id" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "checkout-web"
  }
}
~~~

Đặc tả trên mô tả một instance với image và loại máy mong muốn. Người viết không cần tự viết từng lệnh gọi API để tạo máy, gắn metadata rồi lưu ID vào file riêng. Provider và engine IaC thực hiện các bước tương ứng.

### Plan và apply

Một quy trình IaC điển hình có các bước:

1. Đọc cấu hình và biến đầu vào.
2. Nạp provider cùng schema tài nguyên.
3. Đọc state đã lưu và có thể refresh thông tin từ provider.
4. Xây dựng kế hoạch thay đổi giữa cấu hình, state và trạng thái thực tế được quan sát.
5. Hiển thị tài nguyên sẽ tạo, cập nhật, giữ nguyên hoặc xóa.
6. Sau khi được chấp thuận theo quy trình, apply kế hoạch bằng các lời gọi API.
7. Lưu state mới cùng các thuộc tính mà provider trả về.

Plan giúp người vận hành xem trước tác động. Ví dụ, thay đổi một thuộc tính có thể cập nhật tại chỗ; thay đổi khác có thể buộc thay thế tài nguyên. Người review cần chú ý cả hành động phá hủy, phụ thuộc và phạm vi ảnh hưởng.

Plan là dự đoán dựa trên cấu hình, state, dữ liệu provider và thời điểm lập kế hoạch. Trạng thái cloud có thể thay đổi trước hoặc trong khi apply; API có thể lỗi hoặc một phần thao tác đã hoàn tất. Vì vậy, apply vẫn cần xử lý lỗi, refresh và lần chạy tiếp theo.

### State của IaC

State liên kết địa chỉ tài nguyên trong cấu hình với đối tượng thực tế do provider quản lý. Nó thường chứa ID và thuộc tính cần thiết để tính thay đổi ở lần chạy sau.

State có vai trò quan trọng:

- Cho biết tài nguyên nào thuộc phạm vi quản lý của cấu hình.
- Giúp phát hiện thuộc tính đã thay đổi ngoài công cụ.
- Hỗ trợ tính dependency và thứ tự thực hiện.
- Giúp cập nhật hoặc xóa đúng đối tượng đã tạo trước đó.

State không đơn thuần là bản sao đầy đủ và luôn mới của cloud. Nó có thể bị cũ, mất đồng bộ hoặc chứa dữ liệu nhạy cảm tùy provider và cấu hình. Backend state cần được bảo vệ, phân quyền, sao lưu và khóa phù hợp khi nhiều người cùng chạy thao tác.

### Dependency graph

IaC engine thường xây đồ thị phụ thuộc từ tham chiếu giữa tài nguyên. Ví dụ, máy ảo cần subnet và security group; load balancer cần các subnet; target group cần instance hoặc service đích.

~~~text
VPC
 |
+--> Subnet ------+
 |                |
+--> SecurityGroup+--> Instance --> TargetGroup --> Listener
~~~

Các tài nguyên độc lập có thể được tạo song song. Tài nguyên phụ thuộc phải chờ đầu vào cần thiết. Nếu có chu trình phụ thuộc, engine có thể không xây dựng được thứ tự thực hiện hợp lệ.

Đồ thị này mô tả phụ thuộc tạo và cập nhật. Nó không nhất thiết phản ánh mọi phụ thuộc vận hành, chẳng hạn ứng dụng chỉ Ready sau khi database đã chạy migration.

## 4. Quản lý cấu hình: khai báo trạng thái package và service

Công cụ quản lý cấu hình thường mô tả trạng thái cần có trên một máy. Ví dụ Ansible:

~~~yaml
- name: Configure web server
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

Task đầu yêu cầu package nginx phải được cài. Task sau yêu cầu service được bật khi khởi động và đang chạy. Module quyết định cần gọi package manager hoặc service manager như thế nào trên hệ điều hành đích.

### Declarative module bên trong playbook tuần tự

Playbook vẫn có thứ tự task: task cài package chạy trước task bật service. Nhưng mỗi module có thể khai báo trạng thái đích của tài nguyên mà nó quản lý.

Đây là một dạng kết hợp:

- Cấu trúc playbook điều phối các nhóm công việc theo thứ tự.
- Module nhận trạng thái mong muốn và tự xác định thao tác cần thiết.
- Handler hoặc điều kiện có thể chỉ chạy khi một file cấu hình thay đổi.

Vì vậy, không nên gọi toàn bộ playbook là một mô hình liên tục reconcile như Kubernetes controller. Thông thường playbook chỉ chạy khi được gọi. Sau khi hoàn tất, nó không tự thức dậy liên tục để sửa mọi drift, trừ khi có một cơ chế điều phối hoặc agent khác chạy lại.

### Idempotent module

Module tốt thường kiểm tra trạng thái hiện tại và chỉ thay đổi khi cần. Chạy lại task yêu cầu package ở trạng thái present thường không cài lại package nếu nó đã có. Chạy lại task yêu cầu service started không nên tạo thêm service thứ hai.

Tính idempotent giúp playbook có thể chạy lặp để đưa máy về trạng thái mong muốn. Tuy nhiên, không phải mọi module hoặc lệnh shell tùy ý đều có bảo đảm này. Một task gọi lệnh tăng số đếm hoặc append dòng không kiểm tra có thể tạo thay đổi lặp ngoài ý muốn.

## 5. Docker Compose: mô tả các service liên quan

Docker Compose cho phép mô tả các container, network, volume và quan hệ giữa chúng trong một file cấu hình. Ví dụ:

~~~yaml
services:
  web:
    image: example/checkout:v4
    ports:
      - "8080:8080"
    depends_on:
      - db

  db:
    image: postgres:16
    volumes:
      - database-data:/var/lib/postgresql/data

volumes:
  database-data:
~~~

File mô tả hai service và volume cần có. Lệnh triển khai của Compose đọc mô hình này rồi tạo hoặc cập nhật các container, network và volume tương ứng.

depends_on mô tả quan hệ khởi động giữa các service ở mức Compose. Nó không tự chứng minh database đã sẵn sàng xử lý truy vấn; ứng dụng vẫn cần retry kết nối hoặc dùng health condition phù hợp với phiên bản và cấu hình Compose.

### Phạm vi điều khiển của Compose

Compose phù hợp để mô tả một ứng dụng nhiều container trên một môi trường Docker. Nó giúp tái lập cấu hình service và các phụ thuộc cần thiết. Tuy nhiên, mô hình triển khai thông thường của Compose không giống một control plane phân tán liên tục quan sát toàn bộ cluster và tự điều phối nhiều node.

Một số hành vi như tự khởi động lại container phụ thuộc restart policy và Docker Engine. Cần phân biệt restart policy với một controller tổng quát có thể tính lại trạng thái mong muốn, tạo tài nguyên thay thế, phân phối trên nhiều node và quản lý phụ thuộc ở quy mô cluster.

## 6. Kubernetes manifest: khai báo workload mong muốn

Trong Kubernetes, người dùng thường khai báo đối tượng API. Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: web
          image: example/checkout:v4
          ports:
            - containerPort: 8080
~~~

Đặc tả nói rằng Deployment checkout cần ba replica của Pod theo template đã cho. Người dùng không trực tiếp tạo từng Pod bằng một chuỗi lệnh. API server lưu đối tượng mong muốn; các controller và thành phần điều khiển khác phối hợp đưa cluster về trạng thái tương ứng.

### Nhiều controller phối hợp

Một luồng đơn giản:

1. Người dùng gửi Deployment tới API server.
2. Deployment controller quan sát Deployment và tạo hoặc cập nhật ReplicaSet phù hợp.
3. ReplicaSet controller bảo đảm số Pod khớp với replica count.
4. Scheduler gán Pod chưa có node vào node phù hợp.
5. Kubelet trên node yêu cầu runtime tạo container và kiểm tra trạng thái.
6. Readiness probe cùng các điều kiện khác phản ánh Pod đã sẵn sàng hay chưa.
7. Controller tiếp tục quan sát và xử lý nếu số replica hoặc trạng thái Pod thay đổi.

Mỗi thành phần có trách nhiệm riêng. Deployment controller không trực tiếp khởi chạy tiến trình bên trong container; nó điều khiển đối tượng API trung gian để các thành phần khác thực hiện.

### Service và cơ chế tìm đích

Một Service có thể mô tả cách truy cập nhóm Pod bằng selector và port. EndpointSlice hoặc cơ chế tương ứng phản ánh các endpoint đủ điều kiện theo trạng thái và chính sách của nền tảng.

Do đó, việc tạo Service thành công không có nghĩa đã có backend sẵn sàng. Nếu chưa có Pod phù hợp hoặc Pod chưa Ready, client có thể chưa có endpoint có thể nhận lưu lượng.

## 7. Từ manifest đến custom resource controller

Kubernetes có thể mở rộng bằng Custom Resource Definition (CRD). CRD thêm một kiểu tài nguyên API; custom controller theo dõi các đối tượng thuộc kiểu đó và thực hiện logic nghiệp vụ tương ứng.

Ví dụ một custom resource mô tả database:

~~~yaml
apiVersion: platform.example.io/v1
kind: ManagedDatabase
metadata:
  name: orders
spec:
  engine: postgres
  version: "16"
  storage: 100Gi
  replicas: 2
~~~

Người dùng khai báo loại database, phiên bản, dung lượng và số bản sao. Custom controller có thể:

- Kiểm tra các trường và chính sách.
- Tạo tài nguyên cloud hoặc workload cần thiết.
- Tạo Secret hoặc cấu hình kết nối.
- Theo dõi tiến trình khởi tạo và replication.
- Cập nhật status để phản ánh endpoint, trạng thái sẵn sàng hoặc lỗi.
- Tiếp tục reconcile khi cấu hình hoặc trạng thái phụ thuộc thay đổi.

Đây là cách đóng gói một quy trình vận hành phức tạp thành một tài nguyên có API khai báo. Người dùng thao tác với ManagedDatabase; controller chịu trách nhiệm phối hợp các bước triển khai cụ thể.

## 8. Cấu trúc spec/status của một tài nguyên

Một API desired state thường tách phần người dùng yêu cầu khỏi phần controller quan sát và báo cáo:

~~~yaml
spec:
  replicas: 3
  image: example/checkout:v4

status:
  observedGeneration: 7
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReplicaNotReady
~~~

Đây là ví dụ khái niệm. Trong Kubernetes API, spec là phần mô tả mong muốn; status phản ánh kết quả quan sát và tiến trình xử lý. Người dùng thường thay đổi spec, còn controller cập nhật status theo quyền và hợp đồng API.

Tách spec và status giúp tránh nhầm lẫn giữa yêu cầu và kết quả. Nếu spec yêu cầu ba replica nhưng status chỉ báo hai replica Ready, hệ thống đang tiếp tục hội tụ hoặc bị cản trở.

### Generation và observedGeneration

Khi spec thay đổi, generation có thể tăng. Controller ghi nhận observedGeneration để cho biết nó đã xử lý tới phiên bản mong muốn nào. Nếu generation hiện tại là 8 nhưng observedGeneration vẫn là 7, status cũ chưa chứng minh cấu hình mới đã được áp dụng.

API nên định nghĩa rõ condition nào được tính cho generation nào. Nếu không, giao diện có thể hiển thị Ready cũ trong khi controller chưa xử lý yêu cầu mới.

## 9. Vòng reconcile của custom controller

Một controller thường được đánh thức khi có sự kiện tạo, cập nhật hoặc xóa đối tượng, hoặc khi một tài nguyên phụ thuộc thay đổi. Event thường đưa khóa tài nguyên vào work queue; reconcile đọc trạng thái mới nhất theo khóa đó.

Pseudocode:

~~~text
reconcile(key):
    desired = read_custom_resource(key)
    if desired does not exist:
        handle_deletion_or_cleanup(key)
        return

    observed = observe_managed_resources(key)
    validation = validate(desired.spec)
    if validation failed:
        update_status(condition = InvalidSpec)
        return

    plan = calculate_difference(desired.spec, observed)
    apply_required_changes(plan)

    latest = observe_managed_resources(key)
    update_status_from(latest)

    if not satisfies_desired_state(desired.spec, latest):
        requeue_with_policy(key)
~~~

Controller không nên giả định trạng thái quan sát trước hành động vẫn còn đúng sau khi gọi API. Tài nguyên có thể bị thay đổi đồng thời hoặc cập nhật chậm; vì vậy cần quan sát lại và xử lý conflict.

### Một lần reconcile không nhất thiết hoàn tất mọi việc

Reconcile có thể chỉ tạo một tài nguyên trung gian rồi kết thúc. Sự kiện tiếp theo sẽ kích hoạt vòng mới khi trạng thái thay đổi. Ví dụ, controller tạo một database instance; nhà cung cấp cần vài phút để cấp phát; sau đó event hoặc lần poll tiếp theo cho biết instance đã sẵn sàng để controller cấu hình replication.

Thiết kế controller theo các bước nhỏ giúp retry và phục hồi sau khi tiến trình khởi động lại. Trạng thái tiến độ nên được suy ra từ tài nguyên thực tế và status có kiểm soát, không dựa hoàn toàn vào biến trong bộ nhớ của một process.

## 10. So sánh các công cụ theo phạm vi và vòng đời

| Công cụ/mô hình | Đối tượng mô tả | Cách chạy điển hình | Cơ chế sau khi chạy |
| --- | --- | --- | --- |
| Terraform/IaC | Tài nguyên hạ tầng và quan hệ phụ thuộc | Plan rồi apply | State và lần plan/apply tiếp theo phát hiện thay đổi |
| Ansible/configuration management | Package, file, user, service trên máy | Chạy playbook hoặc job | Có thể chạy lại để hội tụ; không mặc định là controller liên tục |
| Docker Compose | Nhóm container, network, volume trên môi trường Docker | Compose up/down | Docker Engine duy trì một số hành vi runtime; Compose thường được gọi lại để cập nhật cấu hình |
| Kubernetes built-in controllers | Deployment, ReplicaSet, Service và tài nguyên API | Controller loops liên tục | Watch/event, queue và reconciliation |
| Custom resource controller | Tài nguyên nghiệp vụ mở rộng | Reconcile theo sự kiện và retry | Theo dõi liên tục tài nguyên do controller quản lý |
| SQL query engine | Tập dữ liệu cần truy vấn | Parse, plan, execute khi query được gửi | Trả kết quả truy vấn; không tự duy trì desired infrastructure |

Các công cụ có thể được kết hợp trong cùng quy trình. Chẳng hạn IaC tạo cluster, Ansible chuẩn bị một số máy, Kubernetes quản lý workload và custom controller quản lý database. Cần tránh để nhiều công cụ cùng sở hữu một trường cấu hình hoặc cùng xóa tài nguyên của nhau.

## 11. Plan/apply và continuous reconciliation khác nhau thế nào?

Plan/apply thường có ranh giới rõ: người vận hành hoặc pipeline tạo kế hoạch, review, rồi apply một lần. Sau đó state được cập nhật. Muốn phát hiện và sửa drift, cần chạy lại plan/apply hoặc có một cơ chế tự động gọi quy trình này.

Continuous reconciliation hoạt động như một vòng điều khiển thường trực. Controller được đánh thức bởi event hoặc lịch retry, quan sát trạng thái và tính hành động tiếp theo. Nếu tài nguyên bị xóa hoặc lệch sau khi đã Ready, controller có thể phát hiện và khôi phục.

| Khía cạnh | Plan/apply | Continuous reconciliation |
| --- | --- | --- |
| Thời điểm quyết định | Trước mỗi lần apply | Lặp lại theo event/poll/retry |
| Review thay đổi | Thường có plan để review trước | Có thể có admission/policy và audit; không nhất thiết có một plan tổng thể để người duyệt từng lần |
| Drift sau triển khai | Phát hiện ở lần chạy hoặc refresh sau | Có thể phát hiện ở vòng quan sát tiếp theo |
| Trạng thái trung gian | Theo dõi trong lần apply và kết quả công cụ | Thường biểu diễn bằng conditions/status liên tục |
| Phục hồi | Chạy lại plan/apply hoặc workflow | Reconcile lại khi có sự kiện hoặc retry |
| Rủi ro chính | Plan cũ, state lệch, thao tác phá hủy | Dao động, retry quá mức, nhiều writer và hành động lặp |

Không có mô hình nào tự động phù hợp với mọi tài nguyên. Một số thay đổi hạ tầng cần review và phê duyệt trước khi thực hiện; một số trạng thái runtime cần được tự động sửa nhanh để duy trì dịch vụ.

## 12. Cùng một mục tiêu được mô tả ở nhiều lớp

Yêu cầu: dịch vụ checkout cần chạy ba bản sao với image phiên bản v4.

**Ở lớp hạ tầng**, IaC mô tả node pool, mạng và load balancer. Nó đảm bảo cluster hoặc máy chủ có năng lực để chạy workload.

**Ở lớp cấu hình máy**, công cụ quản lý cấu hình có thể cài runtime, agent giám sát và cấu hình hệ điều hành trên các node.

**Ở lớp workload**, Kubernetes Deployment khai báo replicas bằng 3 và image v4. Deployment controller theo dõi ReplicaSet và Pod.

**Ở lớp ứng dụng**, custom controller có thể đảm bảo database schema tương thích với phiên bản v4, tạo credential và cập nhật trạng thái database.

Các lớp có thể có dependency:

~~~text
Network + Node Pool
        |
        v
Kubernetes Cluster
        |
        +------------------+
        |                  |
        v                  v
Node Configuration    Managed Database
        |                  |
        +--------+---------+
                 |
                 v
          Checkout Workload
                 |
                 v
             Ready
~~~

Đồ thị thực tế cần phân biệt phụ thuộc cứng và điều kiện readiness. Workload có thể được tạo trước khi database Ready, nhưng chưa nên nhận lưu lượng nếu ứng dụng bắt buộc phải kết nối database.

## 13. Dependency và thứ tự thực thi

Đặc tả khai báo thường mô tả quan hệ dữ liệu hoặc phụ thuộc thay vì thứ tự lệnh. Engine suy ra thứ tự phù hợp từ các quan hệ đó.

Ví dụ:

- Instance tham chiếu subnet nên subnet phải tồn tại trước.
- Workload tham chiếu Secret nên Secret cần có trước khi container khởi động thành công.
- Service selector cần khớp label của Pod để tìm backend.
- Một custom database resource cần storage trước khi khởi tạo database engine.

Tuy nhiên, không phải mọi phụ thuộc đều được công cụ tự suy ra. Tham chiếu tường minh giúp IaC xây dependency graph; controller cần watch và kiểm tra tài nguyên phụ thuộc; playbook có thể cần thứ tự task rõ ràng.

### Phân biệt dependency với readiness

Dependency có thể chỉ yêu cầu đối tượng tồn tại. Readiness thường yêu cầu đối tượng đã đạt khả năng phục vụ. Một database Pod đã tồn tại nhưng chưa hoàn tất recovery có thể chưa sẵn sàng cho ứng dụng.

Khi thiết kế, hãy nói rõ phụ thuộc cần:

- Đã được khai báo.
- Đã được tạo.
- Đã có endpoint hoặc credential.
- Đã sẵn sàng xử lý yêu cầu.
- Đã vượt qua kiểm tra nghiệp vụ.

Nếu chỉ kiểm tra sự tồn tại, hệ thống có thể tiến quá sớm và tạo lỗi dây chuyền.

## 14. Drift và quyền sở hữu tài nguyên

Drift xuất hiện khi trạng thái thực tế khác với cấu hình khai báo. Ví dụ:

- Người vận hành sửa trực tiếp instance size trên cloud console.
- Một script thay file cấu hình trên máy sau khi Ansible chạy.
- Người dùng sửa replica count trực tiếp trên cluster.
- Một controller khác cập nhật cùng một trường.

Trước khi tự động sửa drift, cần xác định ai sở hữu trường hoặc tài nguyên đó. Có thể chọn:

- Revert về cấu hình khai báo.
- Adopt thay đổi và cập nhật nguồn khai báo.
- Chỉ cảnh báo.
- Yêu cầu phê duyệt hoặc xử lý thủ công.

IaC thường dựa vào state và provider refresh để phát hiện khác biệt. Kubernetes dùng spec/status cùng cơ chế quản lý trường; nhiều controller có thể cùng quản lý một object nhưng cần ownership rõ ràng. Công cụ cấu hình có thể phát hiện drift khi chạy lại playbook hoặc bằng một hệ thống audit riêng.

## 15. Xóa tài nguyên và vòng đời

Một đặc tả khai báo cần định nghĩa cả việc tạo, cập nhật và xóa. Nếu bỏ một tài nguyên khỏi cấu hình, ý nghĩa có thể là:

- Không còn quản lý tài nguyên đó.
- Xóa tài nguyên thực tế.
- Chuyển quyền quản lý cho hệ thống khác.
- Giữ tài nguyên nhưng ngừng quản lý một số trường.

Các công cụ không nhất thiết có cùng chính sách. IaC có thể đề xuất destroy tài nguyên khi nó không còn trong cấu hình, tùy state và lifecycle setting. Kubernetes có thể xóa object và garbage collection xử lý dependent objects theo owner reference và propagation policy. Một custom controller có thể cần finalizer để hoàn tất cleanup bên ngoài trước khi object bị xóa hẳn.

Đối với database, volume hoặc dữ liệu người dùng, xóa tài nguyên có thể gây mất dữ liệu không thể khôi phục. Cần chính sách retention, snapshot, backup, protect/destroy guard và review rõ ràng.

### Finalizer trong custom controller

Finalizer cho phép controller thực hiện cleanup trước khi object bị xóa hoàn toàn. Ví dụ, khi ManagedDatabase bị xóa, controller có thể:

1. Đặt trạng thái Deleting.
2. Ngừng tạo kết nối mới hoặc ngừng reconcile workload phụ thuộc.
3. Xóa endpoint, credential hoặc tài nguyên cloud theo chính sách.
4. Giữ database hoặc snapshot nếu retention yêu cầu.
5. Chỉ gỡ finalizer sau khi cleanup đã hoàn tất hoặc có quyết định rõ ràng về lỗi.

Nếu cleanup thất bại, object có thể tiếp tục ở trạng thái đang xóa. Status cần nêu lý do để người vận hành không hiểu nhầm là hệ thống bị treo vô cớ.

## 16. Policy và kiểm tra trước khi thực hiện

Đặc tả khai báo có thể được kiểm tra ở nhiều tầng:

- Schema validation: trường bắt buộc, kiểu dữ liệu, enum và cấu trúc.
- Semantic validation: giá trị có ý nghĩa và tương thích với các trường khác.
- Policy: tài nguyên có tuân thủ quy tắc bảo mật, chi phí và vận hành không.
- Admission: yêu cầu có được phép ghi vào API hay không.
- Runtime validation: trạng thái thực tế có đạt điều kiện sau khi áp dụng không.

Ví dụ policy:

- Không cho tạo volume công khai.
- Không cho dùng image tag latest trong môi trường production.
- Replica tối thiểu là hai đối với dịch vụ quan trọng.
- Tài nguyên phải có owner, cost center và môi trường.
- Không được xóa database có retention lock.

Kiểm tra sớm giúp từ chối yêu cầu không hợp lệ trước khi tạo tác dụng phụ. Tuy vậy, policy có thể thay đổi và trạng thái runtime có thể đổi sau validation; hệ thống vẫn cần kiểm tra quyền và điều kiện cần thiết tại thời điểm hành động.

## 17. GitOps: Git làm nguồn khai báo có kiểm soát

GitOps là một cách vận hành trong đó cấu hình khai báo được lưu trong Git, thay đổi đi qua review và hệ thống tự động đồng bộ trạng thái từ repository tới môi trường đích.

Một luồng điển hình:

1. Developer sửa manifest hoặc IaC.
2. Pull request chạy format, lint, schema validation, policy check và plan nếu phù hợp.
3. Người có thẩm quyền review diff, đặc biệt thao tác phá hủy.
4. Sau khi merge, hệ thống triển khai hoặc controller GitOps quan sát commit mới.
5. Controller đồng bộ cấu hình tới cluster.
6. Status và health phản ánh tiến trình hội tụ.

Git lưu lịch sử thay đổi mong muốn và hỗ trợ review. Nó không tự đảm bảo môi trường đã hội tụ; controller vẫn cần quyền, phụ thuộc, tài nguyên và cơ chế quan sát phù hợp.

### Pull và push

Trong mô hình pull, agent/controller trong môi trường đích chủ động lấy cấu hình từ Git rồi áp dụng. Trong mô hình push, pipeline bên ngoài gửi thay đổi tới môi trường. Mỗi cách có đặc điểm riêng về mạng, quyền truy cập, audit và ranh giới tin cậy.

Không nên cấp quyền rộng cho pipeline hoặc controller chỉ để triển khai thuận tiện. Credential cần được giới hạn theo môi trường, phạm vi tài nguyên và thời hạn sử dụng.

## 18. Khi nào khai báo không đủ?

Một đặc tả khai báo vẫn có thể cần mã imperative ở bên dưới hoặc một quy trình phối hợp bên ngoài. Một số tình huống:

- Migration dữ liệu cần thứ tự và điều kiện giao dịch.
- Thao tác yêu cầu người phê duyệt hoặc xác nhận thủ công.
- Dịch vụ ngoài không cung cấp API idempotent hoặc không có trạng thái quan sát được.
- Một quy trình cần xử lý compensation sau nhiều bước không thể rollback.
- Thuật toán cần tính toán tùy biến mà DSL hiện tại không biểu diễn được.

Khi đó có thể dùng workflow hoặc operator để điều phối các bước, nhưng vẫn giữ đầu vào và trạng thái kết quả ở dạng có cấu trúc. Mục tiêu là làm rõ hợp đồng và khả năng phục hồi, không phải ép mọi thao tác vào một file khai báo duy nhất.

## 19. Kiểm thử đặc tả và công cụ triển khai

Một quy trình kiểm thử nên bao gồm:

1. **Parse/schema:** file cấu hình có hợp lệ không?
2. **Semantic validation:** tham chiếu, kiểu, giá trị và dependency có đúng không?
3. **Policy test:** cấu hình có vi phạm quy tắc bảo mật hoặc chi phí không?
4. **Plan/dry-run:** công cụ dự định tạo, cập nhật hoặc xóa những gì?
5. **Integration test:** provider, API hoặc cluster có thực hiện đúng không?
6. **Convergence test:** sau khi apply, trạng thái thực tế có đạt điều kiện mong muốn không?
7. **Drift test:** thay đổi ngoài công cụ có được phát hiện và xử lý đúng chính sách không?
8. **Failure test:** timeout, mất kết nối, controller restart hoặc thao tác một phần có được phục hồi không?
9. **Deletion test:** tài nguyên có dữ liệu có được bảo vệ theo retention policy không?

Plan hoặc dry-run rất hữu ích nhưng không thay thế kiểm thử runtime. Một kế hoạch hợp lệ có thể thất bại khi provider từ chối quota, registry không truy cập được hoặc workload không vượt readiness.

## 20. Quan sát và vận hành

Một hệ thống khai báo nên cung cấp đủ tín hiệu để trả lời:

- Đặc tả nào đang được áp dụng? Phiên bản hoặc commit nào?
- Công cụ đã lập kế hoạch gì?
- Tài nguyên nào đã tạo, cập nhật hoặc xóa?
- Trạng thái nào đang chờ hoặc bị chặn?
- Lỗi xảy ra ở validation, provider, controller hay runtime?
- Lần reconcile gần nhất là khi nào?
- Bao lâu từ lúc chấp nhận yêu cầu đến khi Ready?
- Drift được phát hiện và xử lý theo chính sách nào?

Log, metric và trace nên liên kết với resource ID, request ID, generation hoặc commit SHA. Tránh chỉ ghi thông báo chung như “apply failed” hoặc “reconcile error”; hãy ghi reason, loại lỗi, tài nguyên liên quan và khả năng retry.

## 21. Chọn công cụ theo yêu cầu

| Nhu cầu | Công cụ/mô hình phù hợp để xem xét | Lý do |
| --- | --- | --- |
| Tạo mạng, máy ảo, database managed | IaC | Mô tả tài nguyên cloud và dependency, có plan/state |
| Cấu hình package và service trên máy | Configuration management | Module có thể hội tụ package, file và service |
| Chạy ứng dụng nhiều container trên một máy | Docker Compose | Mô tả service, volume và network gọn |
| Điều phối workload trên cluster | Kubernetes | API khai báo và controller loops |
| Quản lý tài nguyên nghiệp vụ tùy biến | Custom resource/controller | Đóng gói logic vận hành sau một API có schema |
| Tính tập dữ liệu và quan hệ | SQL/query engine | Mô tả kết quả cần truy vấn |
| Suy diễn quan hệ từ fact | Logic/rule engine | Khai báo fact và quy tắc suy luận |
| Tìm cấu hình thỏa nhiều điều kiện | Constraint solver | Mô tả miền và ràng buộc, để solver tìm nghiệm |

Hãy chọn theo vòng đời và ranh giới quản lý. Không nên dùng một controller liên tục cho một thay đổi cần phê duyệt từng lần mà không có cơ chế approval. Ngược lại, không nên chỉ chạy một script một lần nếu trạng thái cần được duy trì trước drift liên tục.

## 22. Checklist thiết kế một tài nguyên khai báo

Khi tạo API hoặc cấu hình mới, hãy xác định:

1. Người dùng mô tả mục tiêu ở cấp tài nguyên nào?
2. Schema và giá trị mặc định được định nghĩa ra sao?
3. Trường nào là input; trường nào là output/status?
4. Công cụ nào là owner của tài nguyên và từng trường?
5. Dependency nào được suy ra tự động, dependency nào phải khai báo?
6. Hệ thống chạy một lần theo plan/apply hay reconcile liên tục?
7. Làm sao phát hiện drift và xử lý nhiều writer?
8. Điều kiện nào được xem là Ready hoặc hội tụ?
9. Lỗi nào retry, lỗi nào cần người sửa?
10. Hành động có idempotent và phục hồi được sau restart không?
11. Xóa tài nguyên có retention, finalizer hoặc approval không?
12. Có dry-run, policy test, integration test và convergence test không?
13. Log, metric và status có chỉ ra tiến độ cùng nguyên nhân lỗi không?

## Kết luận

Từ IaC, quản lý cấu hình và Docker Compose đến Kubernetes và custom resource controller, lập trình khai báo xuất hiện ở nhiều mức. IaC mô tả tài nguyên hạ tầng và thường dùng plan/apply cùng state; công cụ cấu hình mô tả package, file và service cần có; Compose mô tả nhóm container; controller điều phối liên tục quan sát và điều chỉnh tài nguyên theo spec.

Điểm chung là người dùng nêu trạng thái hoặc quan hệ cần đạt, còn công cụ triển khai cách thực hiện. Điểm khác biệt nằm ở phạm vi quản lý, thời điểm chạy, state, cơ chế xử lý drift, vòng đời và mức độ tự động hội tụ. Khi chọn đúng lớp công cụ, xác định rõ ownership, dependency, policy, deletion và quan sát vận hành, đặc tả khai báo trở thành một hợp đồng có thể review, kiểm thử và duy trì trong thực tế.
