# Vai trò minh họa của Ansible và các công cụ quản lý cấu hình

Một máy chủ được tạo thành công chưa có nghĩa là nó đã sẵn sàng chạy ứng dụng. Máy có thể còn thiếu người dùng dịch vụ, gói phần mềm, cấu hình hệ điều hành, chứng thư, agent giám sát hoặc quy tắc bảo mật. Nếu kỹ sư tự thực hiện các bước này bằng lệnh thủ công, những máy chủ cùng vai trò có thể dần khác nhau. Khi cần dựng lại môi trường hoặc mở rộng số lượng máy, nhóm phải lặp lại nhiều thao tác và khó biết cấu hình nào là chuẩn.

**Quản lý cấu hình (configuration management) là cách mô tả, áp dụng và duy trì cấu hình mong muốn của hệ thống bằng mã và công cụ tự động hóa.** Ansible là một công cụ tiêu biểu: nó kết nối tới máy hoặc dịch vụ đích, thực thi các module để đưa cấu hình về trạng thái mong muốn và có thể tổ chức công việc thành playbook, role và inventory. Các công cụ như Puppet, Chef, Salt và PowerShell Desired State Configuration (DSC) cũng giải quyết bài toán duy trì cấu hình, với mô hình thực thi và cách quản lý khác nhau.

Trong quy trình Infrastructure as Code (IaC), các công cụ quản lý cấu hình thường phối hợp với công cụ cấp phát hạ tầng. Công cụ cấp phát tạo máy, mạng và lưu trữ; công cụ quản lý cấu hình chuẩn bị hệ điều hành, dịch vụ và phần mềm trên các máy đó. Ranh giới này có thể thay đổi theo nền tảng, nhưng mỗi tài nguyên hoặc thuộc tính cần có chủ sở hữu rõ ràng để tránh các hệ thống tự động ghi đè lẫn nhau.

## Quản lý cấu hình nằm ở đâu trong IaC?

IaC bao gồm cách mô tả và quản lý hạ tầng bằng mã. Trong thực tế, vòng đời hạ tầng thường có nhiều lớp:

1. **Cấp phát tài nguyên:** tạo mạng, subnet, máy ảo, volume, tài khoản cloud, load balancer hoặc cụm máy.
2. **Chuẩn bị hệ điều hành:** tạo người dùng, cài gói, cấu hình dịch vụ nền, chứng thư, firewall cục bộ và agent.
3. **Triển khai ứng dụng:** cài hoặc cập nhật ứng dụng, cấu hình runtime, tạo systemd service hoặc cấu hình container runtime.
4. **Vận hành và duy trì:** kiểm tra cấu hình, áp dụng bản vá, xoay vòng chứng thư, cập nhật agent và sửa sai lệch.

Ansible thường được dùng nhiều ở lớp chuẩn bị hệ điều hành, triển khai phần mềm và vận hành. Nó cũng có thể gọi API để cấp phát tài nguyên cloud hoặc điều phối các bước giữa nhiều hệ thống. Terraform, OpenTofu, CloudFormation, Bicep hoặc công cụ tương tự thường tập trung vào vòng đời tài nguyên hạ tầng và quan hệ phụ thuộc giữa chúng.

| Công việc | Ví dụ | Công cụ thường phù hợp |
|---|---|---|
| Cấp phát hạ tầng | Tạo VPC, subnet, máy ảo, volume và IAM role | Terraform/OpenTofu, CloudFormation, Bicep, Pulumi |
| Cấu hình máy chủ | Tạo user, cài Nginx, cấu hình SSH, quản lý file và service | Ansible, Puppet, Chef, Salt, PowerShell DSC |
| Xây dựng image chuẩn | Cài sẵn gói và cấu hình cơ bản vào image máy ảo | Packer kết hợp script hoặc công cụ quản lý cấu hình |
| Triển khai ứng dụng | Cập nhật package, file cấu hình, service hoặc workload | Ansible, pipeline CI/CD, Kubernetes/GitOps tùy nền tảng |
| Kiểm tra trạng thái | Kiểm tra service, phiên bản, quyền và cấu hình thực tế | Ansible, công cụ kiểm thử, hệ thống giám sát và policy |

Một quy trình có thể dùng Terraform tạo máy ảo và Ansible cấu hình máy sau khi máy đã sẵn sàng. Trong trường hợp khác, Ansible có thể dùng collection của nhà cung cấp để tạo máy ảo rồi tiếp tục cấu hình chúng. Lựa chọn nào cũng cần xác định rõ công cụ nào sở hữu tài nguyên, cách truyền đầu ra giữa các bước và cách xử lý khi một bước thất bại.

## Ansible là gì?

Ansible là nền tảng tự động hóa mã nguồn mở, thường được dùng để quản lý cấu hình, triển khai ứng dụng và điều phối tác vụ. Người dùng mô tả công việc trong playbook YAML. Ansible đọc inventory để biết cần thao tác trên máy hoặc nhóm máy nào, sau đó kết nối tới các máy đích và gọi module thực hiện từng tác vụ.

Một đặc điểm phổ biến của Ansible là mô hình **agentless** đối với các máy Linux/Unix: control node kết nối qua SSH và thực thi module trên máy đích, không cần cài một agent Ansible thường trú. Đối với Windows, Ansible thường dùng WinRM hoặc cơ chế kết nối được hỗ trợ để thực thi tác vụ PowerShell. Nhiều module dành cho hệ POSIX cần Python trên managed node; một số thao tác bootstrap có thể dùng `raw` trước khi Python sẵn sàng.

Các thành phần chính gồm:

- **Control node:** máy chạy lệnh Ansible hoặc job của nền tảng điều khiển.
- **Managed node:** máy chủ, thiết bị hoặc endpoint mà Ansible quản lý.
- **Inventory:** danh sách host, nhóm host và biến áp dụng cho chúng; có thể là tệp tĩnh hoặc nguồn động.
- **Playbook:** tệp YAML mô tả một hay nhiều play, gồm mục tiêu và danh sách task.
- **Task:** một bước công việc, thường gọi một module với các tham số cụ thể.
- **Module:** đơn vị thực hiện công việc như cài package, quản lý file, tạo user hoặc điều khiển service.
- **Role:** cách đóng gói task, handler, template, file, biến và metadata để tái sử dụng.
- **Collection:** gói phân phối module, plugin, role và nội dung liên quan, thường do cộng đồng hoặc nhà cung cấp duy trì.
- **Plugin:** mở rộng cách Ansible kết nối, đọc inventory, xử lý dữ liệu, ghi log hoặc thực thi.

## Luồng hoạt động của Ansible

Ansible thường hoạt động theo mô hình push: control node đọc cấu hình và chủ động kết nối tới các máy đích. Luồng cơ bản như sau:

```mermaid
flowchart TD
    A[Playbook YAML] --> C[Ansible control node]
    B[Inventory và variables] --> C
    C --> D[SSH, WinRM hoặc connection plugin]
    D --> E[Managed nodes]
    E --> F[Module thực hiện task]
    F --> G[Trả kết quả changed, ok hoặc failed]
    G --> H[Handler và task tiếp theo]
    H --> I[Summary và log thực thi]
```

Trình tự điển hình:

1. Người vận hành chọn inventory, playbook, biến và thông tin xác thực.
2. Ansible phân tích YAML, xác định nhóm host và thứ tự thực hiện task.
3. Control node kết nối tới managed node qua connection plugin, thường là SSH với Linux hoặc WinRM với Windows.
4. Ansible gửi module và tham số cần thiết, module thực hiện thay đổi trên máy đích rồi trả kết quả.
5. Ansible đánh dấu task là `ok`, `changed`, `failed` hoặc trạng thái liên quan; handler được gọi nếu có task thông báo.
6. Cuối lần chạy, Ansible hiển thị tổng kết theo host và trả mã thoát để pipeline quyết định bước tiếp theo.

Với một số plugin hoặc loại kết nối, cách truyền module và thực thi có thể khác. Tuy nhiên, người vận hành vẫn mô tả mục tiêu và task ở playbook, còn Ansible điều phối việc áp dụng lên các host phù hợp.

## Inventory: xác định máy nào cần được quản lý

Inventory định nghĩa các host và nhóm host. Việc nhóm máy giúp áp dụng cùng một playbook cho các máy có vai trò giống nhau, chẳng hạn web, database, bastion hoặc monitoring. Inventory cũng có thể chứa biến như cổng SSH, user kết nối, môi trường hoặc nhóm ứng dụng.

Ví dụ inventory YAML:

```yaml
all:
  children:
    web:
      hosts:
        web-01.example.internal:
        web-02.example.internal:
      vars:
        ansible_user: deploy
        app_environment: production
    database:
      hosts:
        db-01.example.internal:
      vars:
        ansible_user: dbadmin
```

Có thể chạy lệnh sau để xem cấu trúc inventory:

```bash
ansible-inventory -i inventory/production.yml --graph
```

Inventory không nhất thiết phải chứa địa chỉ cố định. Dynamic inventory plugin có thể truy vấn API cloud, CMDB hoặc nền tảng ảo hóa để lấy danh sách máy theo tag, account, project hoặc thuộc tính khác. Khi dùng nguồn động, cần kiểm soát quyền truy cập, lọc đúng môi trường và hiểu thời điểm dữ liệu được truy vấn. Một thay đổi tag ngoài dự kiến có thể làm host bị đưa vào hoặc loại khỏi nhóm quản lý.

Không nên đưa mật khẩu hoặc private key dạng văn bản thuần vào inventory. Có thể tham chiếu credential được cấp từ môi trường thực thi hoặc secret manager, và giới hạn quyền đọc inventory theo vai trò vận hành.

## Playbook, task và module

Playbook là tệp YAML mô tả một hoặc nhiều play. Mỗi play xác định host đích, tùy chọn kết nối, biến và danh sách task. Task thường gọi module chuyên dụng để mô tả trạng thái cần đạt.

Ví dụ playbook cài Nginx và bảo đảm dịch vụ đang chạy:

```yaml
---
- name: Configure web servers
  hosts: web
  become: true
  tasks:
    - name: Install Nginx
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure Nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

Trong ví dụ:

- `hosts: web` chọn các máy thuộc nhóm `web` trong inventory.
- `become: true` yêu cầu nâng quyền cho những task cần quyền quản trị; cơ chế cụ thể phụ thuộc cấu hình máy đích.
- `ansible.builtin.package` dùng package manager phù hợp với hệ điều hành để bảo đảm Nginx đã được cài.
- `state: present` biểu thị package cần tồn tại; nếu đã cài đúng, module thường không báo thay đổi.
- `ansible.builtin.service` bảo đảm service được bật khi khởi động và đang chạy.

Module giúp mô tả mục tiêu theo ngữ nghĩa. Ví dụ `file` có thể bảo đảm quyền và chủ sở hữu của tệp; `user` quản lý tài khoản; `template` dựng file từ mẫu; `copy` chuyển tệp; `systemd_service` điều khiển service systemd; `uri` gọi HTTP API; các collection khác bổ sung module cho cloud, database, thiết bị mạng hoặc nền tảng ảo hóa.

Ưu tiên module chuyên dụng thay vì ghép lệnh shell khi module đã hỗ trợ công việc. Module thường hiểu trạng thái hiện tại và có thể xác định liệu có cần thay đổi hay không, nhờ đó playbook dễ đọc, dễ kiểm tra và an toàn hơn khi chạy lại.

## Idempotency và khả năng hội tụ

Một playbook quản lý cấu hình tốt thường hướng tới tính idempotent: chạy lại cùng tác vụ với cùng đầu vào không tiếp tục tạo thay đổi không cần thiết khi máy đã đạt trạng thái mong muốn. Tính chất này giúp pipeline có thể chạy định kỳ hoặc chạy lại sau lỗi mà giảm nguy cơ tạo tác động lặp.

Ví dụ:

```yaml
- name: Ensure application account exists
  ansible.builtin.user:
    name: appsvc
    system: true
    shell: /usr/sbin/nologin
    state: present
```

Nếu tài khoản `appsvc` đã tồn tại với các thuộc tính được khai báo, module thường trả `ok`; nếu chưa tồn tại hoặc thuộc tính khác, module cập nhật và trả `changed`.

Không phải mọi task đều tự động idempotent. Các module `command` và `shell` thực thi lệnh tùy ý nên Ansible không thể luôn biết lệnh đó có làm thay đổi hệ thống hay không. Ví dụ, lệnh tạo thư mục có thể thất bại nếu thư mục đã tồn tại, hoặc lệnh thêm một dòng vào file có thể tạo bản ghi trùng ở mỗi lần chạy.

Nếu bắt buộc dùng command, hãy khai báo điều kiện thay đổi và kiểm tra kết quả rõ ràng. Ví dụ:

```yaml
- name: Create application marker once
  ansible.builtin.command:
    cmd: /usr/local/bin/app-init --create-marker
    creates: /var/lib/example-app/initialized
```

Ansible bỏ qua lệnh khi đường dẫn trong `creates` đã tồn tại. Đây chỉ là ví dụ phù hợp khi marker phản ánh đúng việc khởi tạo đã hoàn thành. Với tác vụ phức tạp, nên dùng module chuyên dụng hoặc viết module có khả năng kiểm tra trạng thái trước khi thay đổi.

Các thuộc tính `changed_when` và `failed_when` có thể giúp diễn giải mã thoát và đầu ra của lệnh, nhưng chúng không tự làm cho một lệnh trở nên idempotent. Người viết cần xác định điều kiện thật sự biểu thị thay đổi và lỗi.

Hội tụ cấu hình là quá trình đưa hệ thống từ trạng thái hiện tại về trạng thái được mô tả. Ansible thường thực hiện hội tụ khi playbook được chạy. Nếu một người sửa file cấu hình hoặc dừng service thủ công, lần chạy tiếp theo có thể phát hiện và khôi phục trạng thái theo playbook, tùy module và phạm vi task.

## Template, biến và handler

Biến giúp dùng chung playbook cho nhiều môi trường. Thay vì viết riêng file cấu hình production và staging, nhóm có thể dùng cùng một template và cung cấp các giá trị khác nhau qua group variables, host variables hoặc biến pipeline.

Ví dụ template `templates/app.conf.j2`:

```jinja2
server_name {{ app_server_name }};
listen {{ app_listen_port }};
environment {{ app_environment }};
```

Task triển khai template và chỉ khởi động lại dịch vụ khi file thay đổi:

```yaml
---
- name: Configure example application
  hosts: app
  become: true
  tasks:
    - name: Deploy application configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0640"
      notify: Restart example application

  handlers:
    - name: Restart example application
      ansible.builtin.service:
        name: example-app
        state: restarted
```

Handler chỉ chạy khi task gửi `notify` báo thay đổi và thường được thực thi ở cuối phần task thích hợp của play. Cách này tránh restart dịch vụ sau mỗi lần chạy playbook khi file không thay đổi.

Các biến cần có giá trị mặc định hợp lý và validation phù hợp. Tránh để một biến quan trọng âm thầm nhận giá trị rỗng hoặc giá trị mặc định không an toàn. Với cấu hình môi trường, nên tách giá trị không nhạy cảm theo nhóm hoặc môi trường, còn bí mật được lấy từ kho bí mật.

## Role và Collection: tổ chức nội dung có thể tái sử dụng

Khi playbook lớn dần, nhóm nên đóng gói các tác vụ theo vai trò máy chủ hoặc chức năng. Role chuẩn hóa cách lưu task, handler, template, file, biến mặc định và metadata.

Ví dụ cấu trúc role:

```text
roles/
  web_server/
    defaults/
      main.yml
    handlers/
      main.yml
    tasks/
      main.yml
    templates/
      nginx.conf.j2
    files/
    vars/
    meta/
```

Role `web_server` có thể cài Nginx, tạo cấu hình, bật service và mở các bước kiểm tra. Playbook gọi role bằng tên, truyền biến theo môi trường và kết hợp với role khác như `monitoring_agent` hoặc `firewall`.

Collection mở rộng cách phân phối nội dung Ansible. Ví dụ `ansible.posix` cung cấp module và plugin cho một số hệ thống POSIX; `community.general` có nhiều module cộng đồng; các nhà cung cấp cloud có collection riêng. Cần khai báo collection cần dùng trong tệp requirements và ghim phiên bản đã kiểm thử.

Ví dụ `collections/requirements.yml`:

```yaml
---
collections:
  - name: ansible.posix
    version: "1.6.2"
  - name: community.general
    version: "10.0.0"
```

Các số phiên bản trên chỉ minh họa cách khai báo; dự án cần chọn phiên bản phù hợp với Ansible Core, Python và môi trường thực thi đang dùng. Không nên để pipeline tự cài phiên bản mới nhất của mọi collection ở mỗi lần chạy.

## Ansible trong quy trình cấp phát và cấu hình hạ tầng

Một mô hình thường gặp là công cụ IaC tạo máy, sau đó Ansible cấu hình máy đó. Đầu ra từ công cụ cấp phát như địa chỉ IP, hostname, nhóm máy hoặc ID tài nguyên được chuyển sang inventory hoặc nguồn inventory động.

```mermaid
flowchart TD
    A[Mã Terraform/OpenTofu] --> B[Plan và review]
    B --> C[Apply hạ tầng]
    C --> D[Máy ảo, mạng và volume sẵn sàng]
    D --> E[Inventory Ansible]
    E --> F[Playbook cấu hình hệ điều hành]
    F --> G[Cài runtime và ứng dụng]
    G --> H[Kiểm tra service và giám sát]
```

Ví dụ trình tự ở mức pipeline:

```bash
terraform init -lockfile=readonly
terraform plan -out=tfplan
terraform apply tfplan
ansible-inventory -i inventory/production.yml --graph
ansible-playbook -i inventory/production.yml site.yml --syntax-check
ansible-playbook -i inventory/production.yml site.yml
```

Đây là luồng khái quát; cách truyền đầu ra Terraform sang inventory cần được thiết kế cụ thể cho dự án. Không nên phân tích output bằng cách lấy chuỗi không ổn định hoặc ghi credential vào file tạm không được bảo vệ. Pipeline nên kiểm tra máy đã sẵn sàng kết nối trước khi chạy Ansible và xử lý rõ trường hợp apply thành công nhưng cấu hình máy thất bại.

Ansible cũng có thể tự cấp phát tài nguyên bằng các collection của cloud provider. Nếu dùng cách đó, hãy xác định liệu Ansible có thực sự là nguồn sự thật cho vòng đời tài nguyên hay chỉ chạy một tác vụ provisioning. Với tài nguyên cần quản lý lâu dài, cần có cơ chế inventory, kiểm tra trạng thái, xử lý thay đổi và xóa tài nguyên rõ ràng. Không nên để hai công cụ cùng sở hữu một máy ảo hoặc một quy tắc firewall mà không có phân chia thuộc tính được thiết kế trước.

## Quản lý bí mật và quyền truy cập

Playbook thường cần SSH key, mật khẩu, token API, database password hoặc credential cloud. Các giá trị này không được lưu dưới dạng văn bản thuần trong repository.

Ansible Vault có thể mã hóa tệp hoặc biến chứa dữ liệu nhạy cảm trong repository. Khi chạy, Ansible giải mã nội dung bằng mật khẩu hoặc nguồn khóa được cấu hình. Vault giúp bảo vệ dữ liệu khi lưu trữ, nhưng không thay thế quản lý quyền truy cập, luân chuyển khóa, bảo vệ log hoặc kiểm soát máy thực thi.

Các nguyên tắc cần áp dụng:

- Dùng SSH key hoặc danh tính ngắn hạn cho kết nối khi nền tảng hỗ trợ; tránh dùng chung một tài khoản quản trị cho mọi job.
- Lưu credential trong secret manager hoặc Ansible Vault, giới hạn người có thể giải mã.
- Không truyền secret qua command-line argument có thể xuất hiện trong process list hoặc log.
- Dùng `no_log: true` cho task có thể in ra dữ liệu nhạy cảm; kiểm tra cả callback plugin và log của hệ thống điều khiển.
- Giới hạn `become` ở play hoặc task thực sự cần quyền nâng cao.
- Tách quyền theo nhóm host và môi trường; không cho playbook ứng dụng quyền sửa toàn bộ hạ tầng nếu không cần.
- Kiểm soát quyền đọc inventory, Vault password, private key, collection và repository.
- Xoay vòng credential và thu hồi quyền khi có thay đổi nhân sự hoặc nghi ngờ lộ bí mật.

Ví dụ dùng Vault cho một biến:

```yaml
database_password: !vault |
  $ANSIBLE_VAULT;1.1;AES256
  ENCRYPTED_DATA_PLACEHOLDER
```

Phần nội dung mã hóa ở đây chỉ là chỗ giữ chỗ minh họa. Trong dự án thực tế, dùng lệnh `ansible-vault encrypt` hoặc `ansible-vault encrypt_string` để tạo dữ liệu hợp lệ. Không sao chép chuỗi giữ chỗ này vào cấu hình chạy.

## Kiểm tra playbook trước khi áp dụng

Playbook thay đổi trực tiếp máy đang chạy dịch vụ. Cần kiểm tra cú pháp, phạm vi host, quyền và tác động trước khi thực thi.

Các lệnh thường dùng:

```bash
ansible-playbook -i inventory/production.yml site.yml --syntax-check
ansible-lint site.yml
ansible-playbook -i inventory/production.yml site.yml --list-hosts
ansible-playbook -i inventory/production.yml site.yml --list-tasks
ansible-playbook -i inventory/production.yml site.yml --check --diff
```

- `--syntax-check` kiểm tra cấu trúc playbook.
- `ansible-lint` phát hiện nhiều vấn đề về quy ước, cách dùng module và chất lượng playbook.
- `--list-hosts` và `--list-tasks` giúp review phạm vi và các task dự kiến.
- `--check` chạy ở chế độ kiểm tra mô phỏng đối với module có hỗ trợ; `--diff` hiển thị khác biệt cho những module phù hợp.

Check mode không phải bản mô phỏng hoàn hảo. Một số module không hỗ trợ check mode hoặc cần trạng thái do task trước tạo ra. Một task dùng `command` hoặc `shell` có thể không cho biết chính xác tác động. Diff có thể làm lộ nội dung file nhạy cảm nếu không kiểm soát log. Vì vậy, hãy kiểm tra tài liệu module, thử trong môi trường không sản xuất và review kết quả trước khi áp dụng.

Khi triển khai production, có thể giới hạn số host cập nhật cùng lúc bằng `serial`, chọn chiến lược dừng khi lỗi phù hợp và có health check giữa các đợt. Cần bảo đảm có phương án khôi phục nếu cấu hình mới làm dịch vụ không khởi động.

## Tích hợp Ansible vào CI/CD

Pipeline có thể chạy kiểm tra tĩnh ở pull request và chỉ áp dụng thay đổi sau khi được review. Một quy trình phổ biến:

1. Pull request thay đổi playbook, role, inventory hoặc biến cấu hình.
2. CI kiểm tra định dạng, cú pháp, ansible-lint và collection dependencies.
3. Pipeline kiểm tra danh sách host và task, xác minh inventory đúng môi trường.
4. Chạy check mode trên môi trường thử nghiệm hoặc tập host đại diện nếu module hỗ trợ.
5. Người có thẩm quyền review diff, phạm vi máy và các tác vụ có thể restart hoặc thay đổi bảo mật.
6. Sau khi merge và được phê duyệt, job triển khai lấy credential từ secret manager và chạy playbook trên nhóm host đã chọn.
7. Kiểm tra service, endpoint, log và metric sau khi cấu hình; ghi lại phiên bản repository và kết quả job.

Đối với hệ thống lớn, AWX hoặc Ansible Automation Platform có thể cung cấp giao diện điều khiển, job template, inventory, credential management, RBAC, lịch chạy và audit. Việc dùng nền tảng điều khiển không loại bỏ nhu cầu review mã, bảo vệ credential và kiểm soát quyền của managed node.

Để môi trường thực thi nhất quán, có thể đóng gói Ansible Core, Python, collection và dependency trong Execution Environment. Image thực thi nên được khóa phiên bản và cập nhật có kiểm soát. Nếu mỗi runner cài collection mới nhất tại thời điểm chạy, kết quả có thể thay đổi dù playbook không đổi.

## Những công cụ quản lý cấu hình khác

Ansible là một lựa chọn trong hệ sinh thái. Các công cụ khác có mô hình và thế mạnh riêng:

| Công cụ | Mô hình phổ biến | Đặc điểm chính |
|---|---|---|
| Ansible | Agentless, thường push từ control node | Playbook YAML, inventory, module, role; dễ bắt đầu với SSH/WinRM |
| Puppet | Thường dùng agent trên managed node theo mô hình pull | Agent định kỳ lấy catalog từ server và duy trì trạng thái khai báo |
| Chef | Agent-based với cookbook và recipe | Dùng Ruby DSL, node thường hội tụ cấu hình theo lần chạy Chef Client |
| Salt | Có thể dùng agent/minion hoặc một số chế độ agentless | Remote execution, state system và event-driven automation |
| PowerShell DSC | Quản lý cấu hình mong muốn, đặc biệt trong hệ sinh thái Windows; có các mô hình thực thi khác nhau theo phiên bản | Mô tả trạng thái cấu hình và áp dụng qua resource/provider DSC |

Các mô hình trên không hoàn toàn đồng nhất. Ansible thường kết nối từ control node khi chạy playbook; Puppet và Chef truyền thống dựa vào agent chạy trên node để định kỳ hội tụ; Salt hỗ trợ cả mô hình master/minion lẫn các cách kết nối khác. PowerShell DSC có nhiều thế hệ và cơ chế quản lý khác nhau, vì vậy cần xác định phiên bản và nền tảng đang sử dụng.

Việc chọn công cụ phụ thuộc vào số lượng máy, hệ điều hành, yêu cầu duy trì cấu hình liên tục, mạng quản trị, kỹ năng đội ngũ, khả năng tích hợp, mô hình bảo mật và chi phí vận hành. Một tổ chức có thể dùng Ansible cho máy chủ Linux, DSC cho cấu hình Windows và một công cụ IaC khác để quản lý cloud. Quan trọng là phân chia trách nhiệm và tiêu chuẩn hóa dữ liệu, inventory, quyền truy cập cùng quy trình thay đổi.

## Các lỗi thường gặp khi dùng Ansible

- **Dùng shell cho mọi việc:** lệnh tùy ý khó kiểm tra trạng thái và dễ tạo thay đổi lặp. Ưu tiên module chuyên dụng; nếu phải dùng shell/command, khai báo điều kiện và kết quả rõ ràng.
- **Không phân nhóm inventory:** chạy playbook trên `all` có thể ảnh hưởng nhầm máy. Dùng nhóm host cụ thể và review danh sách host trước khi áp dụng.
- **Ghi credential vào inventory:** repository có thể bị sao chép rộng. Dùng Vault hoặc secret manager và phân quyền tối thiểu.
- **Lạm dụng `become: true`:** mọi task đều chạy quyền cao làm tăng tác động khi playbook có lỗi. Chỉ nâng quyền ở phạm vi cần thiết.
- **Không kiểm soát phiên bản collection:** thay đổi module hoặc plugin có thể làm hành vi khác đi. Ghim dependency và kiểm thử nâng cấp.
- **Giả định check mode luôn phản ánh chính xác:** module có thể không hỗ trợ hoặc không mô phỏng đầy đủ. Thử trong môi trường staging và review tác động thực tế.
- **Restart dịch vụ ở mọi lần chạy:** cấu hình không thay đổi nhưng service vẫn bị gián đoạn. Dùng handler và notify theo thay đổi.
- **Không kiểm tra kết quả sau cấu hình:** task thành công không bảo đảm ứng dụng khỏe. Thêm health check và quan sát log/metric.
- **Để Ansible và công cụ khác cùng sửa một file hoặc thuộc tính:** các lần hội tụ có thể ghi đè lẫn nhau. Xác định một chủ sở hữu cấu hình cho từng tài nguyên.
- **Không xử lý trạng thái dở dang:** playbook có thể thất bại sau khi một số host đã được cập nhật. Thiết kế task có thể chạy lại, chia đợt triển khai và xác minh trước khi tiếp tục.

## Ví dụ tổng hợp: cấu hình một nhóm máy chủ web

Giả sử Terraform đã tạo ba máy ảo trong subnet riêng và xuất địa chỉ của chúng. Nhóm muốn cài Nginx, triển khai file cấu hình, bảo đảm service hoạt động và chỉ restart khi nội dung cấu hình thay đổi.

Inventory có thể được tạo từ đầu ra đã kiểm tra của Terraform hoặc từ dynamic inventory. Role `web_server` chứa task cài package, template cấu hình, handler restart và task xác minh. Biến theo môi trường quy định hostname và cổng lắng nghe. Credential SSH được cấp cho runner từ secret manager.

Luồng thực hiện:

1. Terraform tạo máy ảo, network security rules và danh tính cần thiết.
2. Pipeline chờ máy khởi động, kiểm tra SSH và xác nhận inventory có đúng ba máy.
3. Ansible chạy syntax check, lint, list-hosts và check mode nếu module hỗ trợ.
4. Sau review, Ansible áp dụng role trên nhóm `web` với số host triển khai đồng thời được giới hạn.
5. Module package bảo đảm Nginx đã cài; template ghi file cấu hình; handler restart Nginx nếu file thay đổi; service module bảo đảm dịch vụ đang chạy.
6. Pipeline kiểm tra HTTP health endpoint trên từng máy và qua load balancer.
7. Kết quả, commit, inventory snapshot và log job được lưu để truy vết.

Nếu lần chạy tiếp theo không có thay đổi, các task quản lý package, file và service thường trả `ok`, không restart Nginx. Nếu một người sửa file cấu hình trực tiếp trên máy, lần chạy Ansible tiếp theo có thể đưa file về nội dung trong template. Như vậy, role trở thành cách mô tả cấu hình chuẩn có thể tái sử dụng cho các máy web.

## Khi nào nên dùng Ansible?

Ansible phù hợp khi cần cấu hình nhiều máy hoặc thiết bị theo một quy trình có thể đọc, review và chạy lại; khi muốn triển khai phần mềm sau bước cấp phát; khi cần điều phối các tác vụ qua SSH/WinRM hoặc API; và khi đội ngũ muốn quản lý cấu hình bằng YAML, module và role.

Với số lượng máy nhỏ, thay đổi ít và cấu hình đơn giản, script có kiểm soát có thể đủ dùng. Khi yêu cầu duy trì trạng thái liên tục trên hàng nghìn node, tổ chức có thể cân nhắc mô hình agent-based hoặc nền tảng quản lý cấu hình tập trung. Cũng cần cân nhắc công cụ native của hệ điều hành hoặc nhà cung cấp nếu nó tích hợp tốt hơn với môi trường hiện có.

Trước khi lựa chọn, hãy xác định máy nào được quản lý, ai sở hữu cấu hình, cách kết nối, nguồn credential, phiên bản công cụ, tần suất hội tụ, phương án xử lý drift và cách kiểm tra sau thay đổi. Những yếu tố này quyết định khả năng vận hành lâu dài nhiều hơn việc chỉ chọn một công cụ có cú pháp dễ viết.

## Kết luận

Ansible minh họa cách công cụ quản lý cấu hình đưa trạng thái máy chủ về định nghĩa mong muốn thông qua inventory, playbook, module, role và handler. Mô hình agentless cùng SSH/WinRM giúp bắt đầu tự động hóa nhiều loại máy mà không cần cài một agent thường trú trong trường hợp phổ biến. Puppet, Chef, Salt và PowerShell DSC cung cấp những mô hình khác để duy trì cấu hình.

Khi kết hợp công cụ quản lý cấu hình với IaC, nhóm có thể cấp phát tài nguyên, chuẩn hóa hệ điều hành, triển khai ứng dụng và duy trì trạng thái theo một quy trình có thể review và truy vết. Để quy trình an toàn, cần ưu tiên module idempotent, khai báo phụ thuộc rõ ràng, bảo vệ bí mật, giới hạn quyền, khóa phiên bản công cụ và kiểm tra dịch vụ sau khi áp dụng.
