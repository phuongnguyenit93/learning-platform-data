# Phân biệt Ansible với shell script, Terraform và công cụ điều phối container

## 1. Vì sao cần phân biệt các công cụ?

Khi triển khai một ứng dụng lên hàng chục hoặc hàng trăm máy, nhóm vận hành thường phải giải quyết nhiều việc khác nhau: tạo máy chủ và mạng, cài gói phần mềm, ghi tệp cấu hình, khởi động dịch vụ, triển khai phiên bản ứng dụng và giữ cho các bản sao ứng dụng luôn hoạt động. Những việc này liên quan với nhau nhưng không cùng một bài toán.

**Ansible** tập trung vào tự động hóa cấu hình và tác vụ vận hành hạ tầng. Với *inventory*, *playbook*, các *module* và biến có thể kết hợp với Jinja2, Ansible giúp quản lý nhiều máy theo một quy trình có thể lặp lại. Các *roles* và *collections* giúp tái sử dụng nội dung; Ansible Vault giúp mã hóa dữ liệu nhạy cảm khi lưu trữ. Ansible cũng hỗ trợ kiểm tra một phần thay đổi dự kiến trước khi chạy thật.

Để quyết định khi nào dùng Ansible, cần so sánh nó với ba nhóm công cụ thường gặp:

- **Shell script**: thực thi một chuỗi lệnh do người viết điều khiển.
- **Terraform**: khai báo và quản lý vòng đời tài nguyên hạ tầng thông qua các provider và state.
- **Công cụ điều phối container**, điển hình là Kubernetes: triển khai, lên lịch và liên tục điều hòa trạng thái workload container trong cụm.

Mục tiêu của bài này là nhận diện đúng phạm vi từng công cụ, hiểu sự khác nhau giữa việc *chạy tác vụ một lần* và *duy trì trạng thái mong muốn*, đồng thời biết cách kết hợp chúng trong một hệ thống thực tế.

## 2. Bốn công cụ giải quyết bốn lớp công việc

Giả sử cần vận hành dịch vụ web có ba bản sao, chạy trên các máy ảo trong một môi trường cloud:

1. **Tạo hạ tầng**: cấp máy ảo, subnet, security group, load balancer. Terraform thường phù hợp với lớp này.
2. **Cấu hình máy**: cài gói, tạo tài khoản dịch vụ, đặt cấu hình hệ điều hành, cấu hình phần mềm và xử lý tác vụ bảo trì. Đây là thế mạnh của Ansible.
3. **Thực thi thao tác nhỏ**: kiểm tra log, gọi lệnh quản trị hoặc chạy một script ngắn có phạm vi rõ ràng. Shell script thường là lựa chọn nhanh.
4. **Vận hành container**: phân phối bản sao ứng dụng lên các node, theo dõi Pod, khởi tạo lại bản sao bị lỗi và triển khai phiên bản mới. Kubernetes thường đảm nhiệm.

Đây là ranh giới theo **trách nhiệm chủ đạo**, không phải giới hạn kỹ thuật cứng. Ansible có module gọi API cloud, Terraform có provider quản lý một số tài nguyên Kubernetes, còn Ansible có thể triển khai đối tượng Kubernetes. Việc một công cụ *có thể* làm một tác vụ không đồng nghĩa nó luôn là công cụ *phù hợp nhất* để sở hữu vòng đời tác vụ đó.

| Tiêu chí | Shell script | Ansible | Terraform | Kubernetes (ví dụ về điều phối container) |
|---|---|---|---|---|
| Bài toán chủ đạo | Tự động chạy lệnh và thao tác hệ thống | Cấu hình máy, ứng dụng, tác vụ vận hành nhiều đích | Khởi tạo, thay đổi và hủy tài nguyên hạ tầng | Triển khai và duy trì workload container trong cụm |
| Đầu vào thường gặp | Tệp `.sh`, biến môi trường, tham số | Inventory, playbook YAML, roles, biến, modules | Cấu hình HCL, provider, state | Manifest YAML, API server, các controller |
| Cách mô tả công việc | Thường là các bước tuần tự | Tác vụ dùng module và trạng thái mong muốn; cũng hỗ trợ chạy lệnh | Khai báo tài nguyên và thuộc tính mong muốn | Khai báo trạng thái workload mong muốn |
| Theo dõi trạng thái | Do người viết script tự triển khai nếu cần | Kiểm tra trạng thái đích khi thực thi; thông thường không dùng state tập trung kiểu Terraform | Lưu state ánh xạ cấu hình với tài nguyên thực tế | Lưu trạng thái đối tượng trong control plane; controller liên tục đối chiếu |
| Khi nào phát hiện sai lệch? | Khi script thực hiện bước kiểm tra tương ứng | Khi chạy lại playbook hoặc khi được hệ thống khác kích hoạt | Khi chạy plan/apply và làm mới trạng thái theo khả năng của provider | Liên tục qua vòng lặp điều hòa của các controller |
| Phương thức tương tác thường gặp | Shell trên máy thực thi | SSH/WinRM, API hoặc kết nối tùy plugin | API của cloud/dịch vụ thông qua provider | Kubernetes API và các thành phần control plane |
| Ví dụ | Lọc log và tạo báo cáo | Bảo đảm Nginx được cài, cấu hình và bật trên 200 máy | Tạo 200 VM và cấu hình mạng cho chúng | Duy trì ba Pod của một Deployment |

**Điểm phân biệt quan trọng:** *khai báo trạng thái mong muốn* và *duy trì trạng thái đó liên tục* không phải cùng một tính chất. Ansible có thể mô tả trạng thái mong muốn của một package nhưng thường cần được chạy lại để phát hiện sai lệch. Terraform so sánh cấu hình và trạng thái khi chạy plan/apply. Kubernetes có các controller chủ động điều hòa trạng thái workload trong lúc cụm hoạt động.

## 3. Ansible và shell script: từ chuỗi lệnh đến quản lý cấu hình có cấu trúc

### 3.1. Shell script mạnh ở đâu?

Một script Bash có thể cài Nginx trên máy Ubuntu hoặc Debian:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y nginx
sudo systemctl enable --now nginx
~~~

Script này dễ đọc, dễ chạy và hữu ích với một máy hoặc một tác vụ ngắn. Một số lệnh bên trong, chẳng hạn `apt-get install`, đã có khả năng tránh cài lại gói không cần thiết. Vì thế **không đúng** khi nói mọi shell script đều thiếu tính lặp lại an toàn (*idempotence*).

Tuy nhiên, nếu cần chạy trên 200 máy với các hệ điều hành, biến cấu hình và quyền truy cập khác nhau, người viết script thường phải tự xử lý vòng lặp qua máy, kết nối, lỗi từng host, điều kiện trước/sau, phân nhóm máy và báo cáo kết quả. Các thao tác như nối thêm một dòng bằng `>>` còn có thể tạo dữ liệu trùng khi chạy lại nếu không có kiểm tra.

### 3.2. Ansible biểu diễn cùng mục tiêu như thế nào?

Tạo inventory (ví dụ: `inventory.ini`):

~~~ini
[web]
web-01.example.internal
web-02.example.internal
~~~

Playbook (ví dụ: `site.yml`):

~~~yaml
---
- name: Bảo đảm máy web có Nginx
  hosts: web
  become: true
  tasks:
    - name: Cài đặt Nginx
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Bật dịch vụ và bảo đảm Nginx đang chạy
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

Lệnh chạy:

~~~bash
ansible-playbook -i inventory.ini site.yml
~~~

Ví dụ giả định máy đích dùng Ubuntu/Debian, Ansible kết nối được đến máy và tài khoản điều khiển có quyền nâng lên `root` thông qua `become`. Trong thực tế cần cấu hình thông tin SSH/WinRM, xác thực và các phụ thuộc phù hợp với hệ điều hành đích.

Ở đây, `state: present` yêu cầu gói tồn tại; `state: started` yêu cầu dịch vụ đang chạy; `enabled: true` yêu cầu bật cùng hệ thống khi khởi động. Khi chạy lại, module sẽ kiểm tra trạng thái hiện tại và thông thường chỉ báo `changed` nếu thực sự cần tác động. Ansible báo kết quả theo từng host và tác vụ, giúp tìm nơi cấu hình thất bại.

Điều đó đem lại ba lợi ích thực tế:

- **Quản lý theo nhóm đích**: inventory xác định host, nhóm host và các biến tương ứng.
- **Tái sử dụng và tổ chức**: playbook chia thành tasks, handlers, roles; collections đóng gói module và plugin.
- **Cấu hình có điều kiện**: biến và template Jinja2 cho phép một định nghĩa phục vụ nhiều môi trường mà vẫn kiểm soát được khác biệt.

Ansible không tự động làm mọi tác vụ trở nên idempotent. Nếu dùng `ansible.builtin.shell` hoặc `ansible.builtin.command` để chạy lệnh có tác dụng phụ, người viết vẫn phải kiểm soát điều kiện chạy, ví dụ bằng `creates`, `removes`, `changed_when` hoặc chuyển sang module chuyên dụng. Ngay cả module hỗ trợ check mode cũng có giới hạn; không thể giả định mọi tác vụ mô phỏng chính xác thay đổi trong mọi trường hợp.

### 3.3. Chọn công cụ nào?

Dùng shell script khi thao tác nhỏ, có phạm vi hẹp, cần tận dụng trực tiếp công cụ dòng lệnh hoặc một script đã được kiểm chứng. Dùng Ansible khi cần cấu hình nhất quán nhiều host, quản lý quyền truy cập, phân nhóm môi trường, tái sử dụng logic, biết đích nào đã thay đổi và có quy trình chạy lặp lại.

Trong Ansible vẫn có thể gọi script nếu cần. Khi làm như vậy, script là **một bước trong quy trình quản lý cấu hình**, và chính bước đó vẫn phải được thiết kế để chạy lại an toàn.

## 4. Ansible và Terraform: cấu hình máy hay quản lý vòng đời hạ tầng?

Terraform là công cụ Infrastructure as Code thường được dùng để khai báo tài nguyên như VM, VPC, mạng, load balancer, tài khoản dịch vụ và các tài nguyên quản lý qua API. Ví dụ rút gọn:

~~~hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "web-01"
  }
}
~~~

Đây chỉ là một đoạn minh họa; cấu hình chạy thực tế còn cần provider, region, biến `ami_id`, quyền truy cập và các thiết lập mạng phù hợp. Terraform dùng provider để làm việc với API, tạo kế hoạch thay đổi qua `terraform plan` và áp dụng bằng `terraform apply`. Nó duy trì **state** để ánh xạ resource khai báo với tài nguyên đang được quản lý. State cần được lưu trữ và bảo vệ cẩn thận vì có thể chứa dữ liệu nhạy cảm.

Ansible không cần một Terraform-style state file trung tâm cho các module cấu hình thông thường. Khi chạy, nó kiểm tra trạng thái tại máy hoặc dịch vụ đích và thực hiện phần việc cần thiết. Từ đó:

| Yêu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tạo VM, subnet, security group mới | Terraform | Quản lý vòng đời và các quan hệ giữa tài nguyên qua API |
| Cài Nginx, cấu hình SSH, tạo tài khoản trên VM đã có | Ansible | Quản lý trạng thái của hệ điều hành và dịch vụ bên trong máy |
| Thay đổi số lượng VM theo cấu hình hạ tầng | Terraform | Lập kế hoạch tạo/xóa/thay thế tài nguyên dựa trên cấu hình và state |
| Cập nhật tệp cấu hình và khởi động lại một dịch vụ trên nhiều host | Ansible | Tác vụ cấu hình theo host, có thể dùng handler để chỉ khởi động lại khi cần |
| Một thao tác chẩn đoán đơn lẻ | Shell | Chi phí chuẩn bị thấp, dễ quan sát lệnh được chạy |

**Ví dụ kết hợp:** Terraform tạo máy, mạng và địa chỉ truy cập; đầu ra của Terraform hoặc inventory động giúp Ansible xác định các máy mới; Ansible cài package, đặt template cấu hình và khởi động ứng dụng. Hai công cụ cùng xuất hiện trong một pipeline nhưng có **chủ sở hữu tài nguyên** rõ ràng để tránh cấu hình bị hai công cụ sửa qua lại.

Không nên hiểu “Terraform chỉ tạo VM” hay “Ansible không tạo được tài nguyên cloud” theo nghĩa tuyệt đối. Ansible có các collection/module cho dịch vụ cloud; Terraform có provider quản lý nhiều loại đối tượng ngoài VM, kể cả Kubernetes. Quyết định phụ thuộc vào tài nguyên cần quản lý, cách theo dõi vòng đời, khả năng kiểm tra trước thay đổi và cơ chế bàn giao vận hành.

**Lưu ý về drift:** Terraform có thể phát hiện khác biệt giữa cấu hình, state và tài nguyên thực trong quá trình plan/refresh tùy provider; nó không mặc định giám sát rồi tự sửa liên tục. Ansible cũng không tự sửa máy vừa bị chỉnh tay nếu chưa có lượt chạy playbook kế tiếp.

## 5. Ansible và công cụ điều phối container: máy chủ và workload

Một **container runtime** như Docker Engine chạy container trên một máy. Docker Compose mô tả và vận hành nhiều container, mạng và volume cho một ứng dụng, thường trong phạm vi một máy. **Kubernetes** là hệ thống điều phối cụm: người vận hành khai báo workload qua API, scheduler chọn node phù hợp, còn controller theo dõi và điều hòa số bản sao cùng trạng thái đã khai báo.

Ví dụ Deployment Kubernetes:

~~~yaml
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
          image: nginx:1.27
          ports:
            - containerPort: 80
~~~

Manifest yêu cầu ba bản sao Pod chạy container từ một image đã khai báo. Nếu một Pod bị mất, controller của Kubernetes sẽ cố gắng tạo Pod thay thế để tiến gần trạng thái mong muốn. Việc đạt đủ ba bản sao còn phụ thuộc vào tài nguyên node, quyền truy cập image và sức khỏe cụm. Trong môi trường production, nên ghim image bằng phiên bản bất biến hoặc digest phù hợp để kiểm soát chính xác bản phát hành.

Điểm này khác với playbook Ansible: nếu playbook vừa bảo đảm Nginx chạy trên một VM rồi dịch vụ bị dừng, Ansible thường **không tự phát hiện và khởi động lại** cho đến khi có lượt chạy tiếp theo hoặc một hệ thống giám sát/điều phối khác kích hoạt tác vụ. Ngược lại, Kubernetes không thay thế các bước cấu hình mọi máy vật lý hay VM bên dưới; nhóm vận hành vẫn cần phương tiện quản lý node, hệ điều hành, bản vá và hệ thống ngoài cụm.

| Tình huống | Ansible | Kubernetes |
|---|---|---|
| Cài công cụ hệ thống trên VM | Rất phù hợp khi host thuộc phạm vi quản lý | Không phải nhiệm vụ chính của Deployment |
| Phân phối ba bản sao ứng dụng container lên nhiều node | Có thể thao tác qua module/API, nhưng không cung cấp sẵn vòng lặp điều hòa của cụm | Tính năng cốt lõi |
| Khôi phục bản sao workload sau khi Pod bị hỏng | Chỉ khi có playbook hoặc cơ chế khác được kích hoạt | Controller chủ động xử lý theo trạng thái mong muốn |
| Cấu hình tài khoản, SSH, package trên máy không chạy Kubernetes | Phù hợp | Ngoài phạm vi chủ đạo |
| Cập nhật một Deployment | Có thể gọi Kubernetes API bằng collection phù hợp | Nhận thay đổi và điều hòa rollout theo manifest |

**Không đánh đồng container với điều phối container.** Dockerfile mô tả cách xây image; Docker Engine chạy container; Compose tổ chức ứng dụng nhiều container ở phạm vi nhất định; Kubernetes quản lý workload trên cụm. Chúng phục vụ các lớp trách nhiệm khác nhau.

## 6. Phối hợp các công cụ trong một quy trình triển khai

Một quy trình thực tế có thể chia như sau:

~~~mermaid
flowchart TD
    A["Khai báo mạng, VM và tài nguyên cloud<br/>Terraform"] --> B["Cấu hình OS, tài khoản, package<br/>Ansible"]
    B --> C["Chuẩn bị node hoặc nền tảng chạy ứng dụng"]
    D["Build, kiểm thử và phát hành image<br/>CI/CD + container tooling"] --> E["Cập nhật khai báo workload"]
    C --> E
    E --> F["Kubernetes điều hòa các Pod<br/>và triển khai phiên bản mới"]
    G["Shell script nhỏ: kiểm tra, xử lý dữ liệu,<br/>tác vụ phụ trợ"] -.-> B
    G -.-> D
~~~

Đây là một kiến trúc **tham khảo**, không phải chuỗi bắt buộc. Ví dụ, nếu ứng dụng chạy trực tiếp trên VM, Ansible có thể triển khai cấu hình và dịch vụ mà không cần Kubernetes. Nếu cloud cung cấp Kubernetes managed service, Terraform có thể quản lý tài nguyên cụm, còn Ansible chỉ cần tham gia các phần máy chủ hoặc công việc vận hành khác.

Để tránh các công cụ tranh nhau quản lý một thuộc tính, hãy xác định **nguồn cấu hình chính** và **công cụ chịu trách nhiệm** cho từng nhóm tài nguyên. Chẳng hạn: Terraform quản lý VM; Ansible quản lý package và file trên VM; Kubernetes quản lý số bản sao ứng dụng và rollout. Nếu một thuộc tính được sửa đồng thời từ nhiều nơi, lần chạy sau có thể đảo ngược thay đổi trước đó.

## 7. Kiểm tra thay đổi và vận hành an toàn

Một khác biệt thiết thực là cách xem trước tác động:

| Công cụ | Lệnh/khả năng tham khảo | Cần hiểu đúng |
|---|---|---|
| Shell/Bash | `bash -n script.sh` | Kiểm tra cú pháp; **không** mô phỏng tác dụng phụ của script |
| Ansible | `ansible-playbook -i inventory.ini site.yml --syntax-check` | Kiểm tra cú pháp playbook, không xác nhận cấu hình thực sẽ thành công |
| Ansible | `ansible-playbook -i inventory.ini site.yml --check --diff --limit staging` | Ước lượng thay đổi trên nhóm staging; mức độ hỗ trợ check/diff phụ thuộc module và tác vụ |
| Terraform | `terraform plan` | Hiển thị kế hoạch đối với tài nguyên mà cấu hình/state/provider quản lý; cần xem kỹ các thao tác replace/destroy |
| Kubernetes | `kubectl diff -f deployment.yaml` và `kubectl apply --dry-run=server -f deployment.yaml` | So sánh/kiểm tra tài nguyên qua API; không bảo đảm mọi tình huống vận hành sẽ thành công |

Khi quản lý bí mật, Ansible Vault giúp mã hóa dữ liệu trong file hoặc biến được lưu trữ, nhưng **không tự ngăn** secret xuất hiện trong log của tác vụ. Cần phân quyền phù hợp, tránh đưa secret vào đầu ra và cân nhắc `no_log: true` cho những tác vụ nhạy cảm. Tương tự, Terraform state và thông tin xác thực Kubernetes phải được bảo vệ, kiểm soát truy cập và xử lý theo chính sách của hệ thống.

Với thay đổi diện rộng, nên chạy thử trên nhóm staging hoặc một tập host nhỏ, kiểm tra kết quả, rồi mở rộng phạm vi. Riêng Ansible có thể dùng `--limit` để giới hạn máy đích, chia inventory theo môi trường và dùng handlers để chỉ khởi động lại dịch vụ khi thay đổi cấu hình thực sự xảy ra.

## 8. Cách lựa chọn qua tình huống

**Tình huống A:** Mỗi sáng cần tổng hợp dung lượng đĩa từ log của một máy. Một script ngắn, có lịch chạy và cơ chế báo lỗi rõ ràng thường đủ. Nếu phải thu thập từ hàng trăm máy với inventory và xác thực thống nhất, Ansible có thể làm lớp điều phối tác vụ.

**Tình huống B:** Doanh nghiệp có 150 VM cần cùng chính sách cấu hình SSH, bản vá package và dịch vụ giám sát. Ansible phù hợp vì có thể nhóm host, quản lý template/biến, tổ chức roles và chạy lại để sửa sai lệch.

**Tình huống C:** Cần tạo ba subnet, load balancer và 20 VM cloud theo môi trường. Terraform phù hợp vì có kế hoạch thay đổi, state và vòng đời tài nguyên rõ ràng. Sau khi tạo xong, có thể bàn giao danh sách host cho Ansible cấu hình.

**Tình huống D:** Ứng dụng container phải duy trì sáu bản sao, thay Pod lỗi và rollout phiên bản mới trên một cụm nhiều node. Kubernetes phù hợp cho trạng thái workload; Ansible vẫn có thể quản lý những thành phần máy chủ ngoài cơ chế điều hòa của Kubernetes.

**Tình huống E:** Cần cập nhật Nginx trên VM rồi chạy một lệnh kiểm tra sức khỏe HTTP. Ansible có thể quản lý cấu hình và chạy bước kiểm tra; shell command có thể được gọi trong playbook khi module chuyên dụng chưa đáp ứng nhu cầu. Cần xác định điều kiện thành công và trạng thái thay đổi chính xác, đặc biệt nếu lệnh không idempotent.

### Tự kiểm tra

1. Vì sao chạy lại một playbook có `state: present` thường an toàn hơn việc cứ nối thêm nội dung vào file bằng `>>`? Trong trường hợp nào cả hai cách vẫn có thể an toàn?
2. Terraform đã tạo VM thành công nhưng Nginx trên VM bị dừng. Vì sao `terraform plan` không nhất thiết khởi động lại Nginx?
3. Khi một Pod bị xóa, controller Kubernetes và playbook Ansible khác nhau thế nào về thời điểm phản ứng?
4. Nếu muốn tạo VM bằng Terraform và cài Nginx bằng Ansible, bạn sẽ lấy danh sách host từ đâu và phân định trách nhiệm quản lý các thuộc tính như thế nào?

**Gợi ý đối chiếu:** (1) Module kiểm tra trạng thái trước khi thay đổi; shell cũng có thể an toàn nếu tự kiểm tra điều kiện. (2) Terraform thường quản lý tài nguyên VM qua API, không sở hữu trạng thái process Nginx bên trong VM. (3) Kubernetes liên tục điều hòa workload; Ansible thường phản ứng khi playbook được chạy. (4) Có thể dùng output của Terraform hoặc inventory động; Terraform sở hữu tài nguyên VM, Ansible sở hữu cấu hình hệ điều hành và dịch vụ trên VM.
