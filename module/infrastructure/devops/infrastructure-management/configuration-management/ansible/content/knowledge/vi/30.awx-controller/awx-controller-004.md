# Khai báo inventory, nguồn đồng bộ và credentials trong AWX/Automation Controller

Khi chạy Ansible trên máy cá nhân, người vận hành thường chỉ định trực tiếp `-i inventory.yml`, SSH key, mật khẩu Vault và playbook. Trong hệ thống có nhiều nhóm, hàng chục inventory và hàng trăm máy, cách chạy này khó kiểm soát quyền, khó đồng bộ danh sách máy và khó xác định ai đã sử dụng credential nào. **AWX** và **Red Hat Ansible Automation Controller** bổ sung giao diện quản lý, API, phân quyền, lịch chạy và lịch sử job để tập trung các công việc đó.

Bài học thuộc chương **AWX và Controller** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nó kết nối các kiến thức về inventory, kết nối, playbook, biến Jinja2, roles, collections, Vault và kiểm tra trước khi chạy vào một quy trình quản trị tập trung. Chủ đề là **khai báo inventory, cấu hình nguồn đồng bộ và chọn đúng credentials**; mục tiêu không phải bấm qua các màn hình cho xong mà là hiểu dữ liệu đi từ đâu, quyền nào cần thiết và khi nào một job thực sự được phép kết nối máy đích.

> **Phạm vi phiên bản:** AWX là dự án upstream; Automation Controller là sản phẩm trong hệ sinh thái Red Hat Ansible Automation Platform. Tên menu, đường dẫn điều hướng, khả năng và chính sách quyền có thể khác giữa các bản phát hành. Những bước giao diện dưới đây mô tả **khái niệm và trường cấu hình thường gặp**; cần đối chiếu với bản AWX/Controller mà tổ chức cài đặt.

Sau bài này, bạn có thể:

- Phân biệt **Organization**, **Project**, **Inventory**, **Host**, **Group**, **Inventory Source**, **Credential**, **Execution Environment** và **Job Template**.
- Khai báo inventory thủ công hoặc đồng bộ từ repository SCM/cloud theo một hợp đồng dữ liệu rõ ràng.
- Thiết lập luồng **Project update → Inventory source sync → kiểm tra host → Job Template launch**.
- Chọn credential cho SCM, nguồn inventory cloud, kết nối máy đích và giải mã Ansible Vault mà không nhập bí mật vào inventory.
- Kiểm soát lỗi đồng bộ, biến host/group, quyền truy cập, phạm vi job và lịch sử thực thi.
- Thiết kế inventory lab, kiểm thử trước khi triển khai và tránh vô tình nhắm production.

## 1. Bức tranh tổng thể

```mermaid
flowchart TD
    R["Git/SCM: playbook, roles, inventory files"] --> P["Project trong AWX/Controller"]
    CLOUD["Cloud API: VM, tags, trạng thái"] --> SRC["Inventory Source / Sync"]
    P --> SRC
    SRC --> INV["Inventory: groups + hosts + variables"]
    MANUAL["Host/group khai báo thủ công"] --> INV
    P --> JT["Job Template"]
    INV --> JT
    EE["Execution Environment: ansible-core + collections"] --> JT
    SSH["Machine credential"] --> JT
    VAULT["Vault credential"] --> JT
    JT --> JOB["Job chạy playbook theo quyền được cấp"]
    JOB --> NODE["Managed hosts"]
    SCM["Source Control credential"] --> P
    CLOUDC["Cloud provider credential"] --> SRC
```

Một job Ansible cần ít nhất **mã playbook**, **danh sách host**, **môi trường thực thi phù hợp** và **quyền kết nối tới các host**. AWX/Controller giúp quản trị bốn mảnh này thành các đối tượng có thể tái sử dụng và gán quyền.

| Đối tượng | Nó đại diện cho gì? | Ví dụ |
| --- | --- | --- |
| **Organization** | Ranh giới quản trị để tổ chức dự án, inventory, credential và người dùng/nhóm | `Platform-Lab` |
| **Project** | Mã nguồn playbook/roles/collections từ Git hoặc nguồn được cấu hình | Repository `infra-ansible` |
| **Inventory** | Tập host/group và variables Ansible sẽ dùng khi chạy | `lab-app`, `staging-app`, `prod-app` |
| **Host** | Máy hoặc thiết bị logic trong inventory | `app-lab-01` |
| **Group** | Nhóm host được target qua `hosts:` hoặc host pattern | `app`, `db`, `web` |
| **Inventory Source** | Nguồn cung cấp hoặc cập nhật host/group/vars vào inventory | File trong Project, AWS EC2 plugin |
| **Credential** | Dữ liệu xác thực và cơ chế cấp bí mật cho một công việc | SCM, Machine, Cloud, Vault |
| **Execution Environment (EE)** | Môi trường chạy Ansible có các dependencies | Image chứa `ansible-core`, `amazon.aws` |
| **Job Template** | Cấu hình lặp lại được để launch một playbook | `Check lab connectivity` |
| **Job** | Một lần chạy cụ thể, lưu trạng thái, output và thông tin liên quan | Lần chạy của template lúc 09:00 |

**Đừng nhầm Inventory và Inventory Source:** inventory là tập host/group mà job dùng; source là cách làm mới dữ liệu đó. Một inventory có thể có host tạo thủ công hoặc từ nguồn đồng bộ, và chính sách xử lý chúng phải được xác định rõ.

## 2. Ba dòng dữ liệu và quyền tách biệt

Có ít nhất ba hoạt động cần credential khác nhau:

1. **Project update:** Controller tải mã từ repository private. Nó cần **Source Control credential** có quyền đọc repository.
2. **Inventory sync:** Controller đọc tệp inventory trong Project hoặc gọi cloud API để tìm host. Nếu gọi cloud, nó cần **cloud credential** có quyền truy vấn đúng tài nguyên.
3. **Job launch:** Controller kết nối tới host để chạy playbook. Nó cần **Machine credential** (ví dụ SSH key/password) hoặc credential kết nối phù hợp với loại thiết bị; nếu playbook dùng biến Vault thì còn cần **Vault credential**.

| Tác vụ | Đầu vào | Quyền cần thiết | Đầu ra |
| --- | --- | --- | --- |
| Đồng bộ Project | Git URL, branch/revision | Quyền đọc mã nguồn, deploy key/token | Playbook và tệp inventory được cập nhật |
| Đồng bộ Inventory Source từ SCM | Project đã cập nhật, đường dẫn source | Quyền đọc Project và thực thi inventory sync | Host, group, variables được nạp |
| Đồng bộ Inventory Source từ cloud | Query/plugin config, credentials cloud | Quyền đọc API cloud, ví dụ list/describe instances | Host/group phản ánh cloud ở thời điểm sync |
| Chạy Job Template | Playbook, inventory, EE, credentials | Quyền launch và quyền kết nối host | Job result và thay đổi trên máy đích |

Ví dụ, việc đồng bộ AWS EC2 thành công chứng minh Controller **liệt kê được instance** qua API, chứ **không chứng minh** Controller SSH được vào instance. Ngược lại, một SSH key đúng cũng không thay thế quyền đọc private Git repository khi Project cần update.

### Credential có hai vòng đời

- **Lưu trữ/cấp phát:** AWX/Controller quản lý credential và quyền sử dụng chúng qua cơ chế bảo vệ dữ liệu, role/permissions và quy trình cấp phát của nền tảng.
- **Thực thi:** giá trị nhạy cảm được cấp cho công việc cần thiết. Module, playbook, script con, stdout hoặc callback không an toàn vẫn có thể làm lộ bí mật sau khi nhận được.

Không có nghĩa là “credential được nhập trong AWX thì mọi task đều tự động an toàn”. Vẫn phải dùng `no_log: true` khi xử lý bí mật, kiểm soát người xem job output, không in credential bằng `debug` và giới hạn quyền runner/EE.

## 3. Khai báo inventory thủ công

Inventory thủ công phù hợp cho lab nhỏ, thiết bị ít thay đổi hoặc nhóm máy cần quản lý có chủ đích. Giả sử ta có hai VM Ubuntu thử nghiệm:

| Host logic | IP quản trị giả định | Group |
| --- | --- | --- |
| `app-lab-01` | `192.0.2.21` | `app` |
| `app-lab-02` | `192.0.2.22` | `app` |

Địa chỉ `192.0.2.0/24` thuộc dải dành cho tài liệu; thay bằng host lab được phép truy cập nếu thực hành.

### Các bước khái niệm trên giao diện

1. Tạo/chọn Organization `Platform-Lab` nếu tài khoản có quyền tương ứng.
2. Trong khu vực **Inventories**, tạo inventory thường có tên `lab-app`, gán đúng Organization.
3. Tạo Group `app`; thêm hai Host hoặc tạo Host trước rồi liên kết vào Group.
4. Ở Host Variables, chỉ thêm dữ liệu không nhạy cảm như `ansible_host`, có thể thêm `ansible_port` nếu cần.
5. Ở Group Variables, đặt cấu hình chung như `ansible_connection: ssh` hoặc các biến ứng dụng không nhạy cảm.
6. Kiểm tra bảng host/group, trạng thái enable của host và phạm vi mà Job Template sẽ chọn.

Ví dụ nội dung **host variables** của `app-lab-01`:

```yaml
ansible_host: 192.0.2.21
```

Ví dụ **group variables** của `app` khi các máy là Linux SSH:

```yaml
ansible_connection: ansible.builtin.ssh
ansible_python_interpreter: /usr/bin/python3
```

Biến `ansible_python_interpreter` phải được điều chỉnh theo image thực tế; không nên ép `/usr/bin/python3` nếu máy đích chưa có đường dẫn này. Tên user và thông tin đăng nhập có thể được cấp qua Machine credential của Job Template thay vì ghi cố định vào inventory.

### Cấu trúc tương đương dưới dạng file

Trong một dự án Ansible thông thường, inventory trên có thể được mô tả bằng YAML:

```yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.21
        app-lab-02:
          ansible_host: 192.0.2.22
      vars:
        ansible_connection: ansible.builtin.ssh
```

**Giá trị tương đương về mặt dữ liệu không đồng nghĩa Controller tự đồng bộ hai phía.** Nếu quản lý thủ công trên UI, file Git sẽ không tự thay đổi. Nếu dùng source từ Git, UI sẽ phản ánh dữ liệu theo chính sách sync; việc chỉnh tay có thể tạo xung đột.

### Khi nào không nên dùng inventory thủ công?

Nếu cloud autoscaling thường xuyên tạo/hủy instance hoặc địa chỉ IP thay đổi sau redeploy, inventory nhập tay dễ lỗi thời. Khi đó nên dùng inventory source từ cloud hoặc nguồn cấu hình được quản lý bằng mã, kèm quy trình đồng bộ và kiểm tra trạng thái.

## 4. Đồng bộ inventory từ Project/SCM

Khi nhóm muốn review thay đổi inventory bằng pull request, có thể đặt file inventory trong cùng repository với playbook hoặc repository cấu hình riêng.

Ví dụ:

```text
infra-ansible/
├── inventories/
│   ├── lab/
│   │   └── hosts.yml
│   └── prod/
│       └── hosts.yml
├── roles/
│   └── baseline/
│       └── tasks/main.yml
├── preflight.yml
└── deploy.yml
```

**`inventories/lab/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.21
        app-lab-02:
          ansible_host: 192.0.2.22
```

Trong UI AWX/Controller, luồng cấu hình khái niệm:

1. Tạo **Project** `infra-ansible` với **SCM Type** phù hợp, Git URL, branch/revision và Source Control credential nếu repository riêng tư.
2. Chạy **Project Update** để Controller lấy đúng version của repository và xác minh nó có `inventories/lab/hosts.yml`.
3. Tạo Inventory `lab-app` trong Organization.
4. Thêm **Inventory Source** loại **Sourced from a Project** (tên hiển thị tùy phiên bản), chọn Project đã cập nhật và đường dẫn `inventories/lab/hosts.yml`.
5. Chạy **Inventory Source Update/Sync** rồi kiểm tra group `app` có đúng hai host và địa chỉ tương ứng.
6. Tạo Job Template chỉ định Project, Inventory `lab-app`, playbook và credential phù hợp.

Đường dẫn source phải là tệp mà phiên bản Controller và inventory plugin có thể đọc. Cần dùng **đường dẫn tương đối trong Project**, không đưa đường dẫn tuyệt đối từ máy cá nhân vào Source Path.

### Project update khác Inventory sync

Hai giai đoạn không đồng nghĩa:

```mermaid
flowchart LR
    G["Git commit mới"] --> PU["Project Update"]
    PU --> FILE["File inventory mới trên Project"]
    FILE --> IS["Inventory Source Sync"]
    IS --> H["Host/group trong Inventory"]
    H --> J["Job Template Launch"]
```

Nếu Git đã đổi `app-lab-02` thành IP khác nhưng Controller **chưa cập nhật Project hoặc chưa sync Inventory Source**, job có thể vẫn dùng danh sách cũ. Tương tự, `Project Update` thành công không tự bảo đảm Inventory Source đã sync lại, trừ khi workflow và tùy chọn update đã được cấu hình cho điều đó.

### Chính sách cập nhật cần lựa chọn rõ

Một số bản AWX/Controller có các tùy chọn tương tự:

- **Update on launch:** cập nhật nguồn khi template/job liên quan khởi chạy, theo chính sách cache của Controller.
- **Cache timeout:** tránh đồng bộ lại quá thường xuyên nhưng đồng thời chấp nhận một khoảng thời gian dữ liệu có thể cũ.
- **Scheduled update:** đồng bộ theo lịch, hữu ích cho cloud discovery hoặc inventory dùng thường xuyên.
- **Overwrite / overwrite variables:** xử lý các host/group/vars từ nguồn khi đồng bộ lại; có thể làm mất dữ liệu nhập tay hoặc thay đổi cách hợp nhất dữ liệu.

Tên tùy chọn và ngữ nghĩa cụ thể phải được kiểm tra theo phiên bản được triển khai. **Không bật overwrite một cách máy móc trên inventory pha trộn nguồn tự động và chỉnh sửa thủ công.**

## 5. Inventory động từ cloud: đồng bộ theo trạng thái thực tế

Một inventory source có thể truy vấn cloud API để tìm máy phù hợp. Trong nhiều cấu hình hiện đại, một cách triển khai là **inventory plugin file nằm trong Project**, còn Controller chạy source update bằng Execution Environment có collection tương ứng và cloud credential được cấp cho source.

Giả sử muốn tìm các EC2 instance đang chạy tại vùng `ap-southeast-1` có tags `Environment=lab` và `Role=app`.

**`inventories/lab/aws_ec2.yml`**

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1

filters:
  "tag:Environment": lab
  "tag:Role": app
  instance-state-name: running

hostnames:
  - instance-id

compose:
  ansible_host: private_ip_address

keyed_groups:
  - prefix: role
    key: tags.Role
  - prefix: env
    key: tags.Environment
```

Ở đây:

- `amazon.aws.aws_ec2` được cung cấp bởi collection `amazon.aws`, **không thuộc `ansible.builtin`**.
- `regions` và `filters` giới hạn tập tài nguyên được đọc. Không chọn toàn bộ tài khoản cloud rồi hy vọng `--limit` sẽ luôn bảo vệ production.
- `hostnames: instance-id` dùng ID ổn định trong vòng đời mỗi instance, giảm nguy cơ trùng tên tag `Name`.
- `compose.ansible_host` lấy private IP; Controller/EE cần có đường mạng đến private subnet.
- `keyed_groups` tạo group dựa vào tag, ví dụ `role_app`, `env_lab` nếu các tags tồn tại như dự kiến.

**Điều kiện bắt buộc:** source được chạy trong EE có `amazon.aws` và các thư viện cloud SDK tương thích. Credential AWS nên có quyền đọc cần thiết, ví dụ mô tả instance/tag, thay vì quyền tạo/xóa tùy tiện. Việc sử dụng instance role/workload identity có thể được ưu tiên khi hạ tầng hỗ trợ; không hardcode AWS access key trong file plugin.

### Cloud source có phải lúc nào cũng chính xác?

Không. Nó là ảnh chụp trạng thái ở **thời điểm đồng bộ**. Instance mới từ autoscaling, máy vừa bị hủy hoặc IP vừa đổi có thể chưa phản ánh trong Inventory của Controller nếu source chưa sync lại. Một source update thất bại cũng không đồng nghĩa Controller đã xóa sạch dữ liệu inventory cũ.

| Hiện tượng | Nguyên nhân có thể | Kiểm tra cần thực hiện |
| --- | --- | --- |
| Không thấy máy mới | Chưa sync, filter tag sai, sai region | Thời điểm source update, query và trạng thái VM |
| Không có host nào | Credential cloud thiếu quyền, sai account/region, tag không khớp | Job log sync và quyền cloud |
| Host có nhưng SSH lỗi | Private IP không reachable, SSH key sai, security group chặn | Mạng từ EE đến host, Machine credential |
| Tên host/group khác dự kiến | Cấu hình `hostnames`, `keyed_groups` | Kết quả plugin, tên group thật |
| Host đã xóa vẫn xuất hiện | Inventory source chưa chạy hoặc dữ liệu stale | Trạng thái sync, cache, overwrite policy |
| Sync thành công nhưng Job Template thiếu host | Job chọn inventory khác, limit sai, host bị disable | Inventory được chọn và host pattern |

Nếu dùng dynamic inventory trên một môi trường autoscaling rất nhanh, có thể cần chiến lược cập nhật thường xuyên hơn, chạy theo đợt nhỏ hoặc mô hình image/bootstrap/agent phù hợp. Inventory source không biến Ansible thành công cụ quản lý vòng đời EC2 thay Terraform hoặc autoscaling group.

## 6. Credentials: dùng đúng loại cho đúng bước

Credential là đối tượng được gán cho Project, Inventory Source, Job Template hoặc hoạt động liên quan theo khả năng của bản Controller. Một credential được lưu ở AWX/Controller có thể được chia quyền **Use** cho người/nhóm cần chạy job mà không nhất thiết cho phép họ xem bản rõ bí mật. Tuy nhiên, người có quyền sửa playbook/job đủ rộng vẫn có thể cố làm lộ dữ liệu trong quá trình chạy; cần kết hợp phân quyền Project, Job Template và môi trường thực thi.

### 6.1. Source Control credential

Sử dụng khi Controller cần đọc Git repository private. Ví dụ credential chứa deploy key hoặc token chỉ có quyền **read** repository.

Không dùng một personal access token có quyền sửa toàn bộ organization nếu chỉ cần checkout playbook. Cũng không lưu Git token vào `group_vars` rồi mong Project Update tự dùng được nó.

### 6.2. Machine credential

Dùng cho kết nối Ansible tới máy Linux/Unix qua SSH, bao gồm username, SSH private key/password và các thông tin nâng quyền khi cần. Một Machine credential có thể chứa thông tin privilege escalation phù hợp với chính sách.

Khi Project Sync và Inventory Sync đều thành công nhưng playbook vẫn báo `UNREACHABLE`, cần kiểm tra **Machine credential, host key, SSH port, mạng và Python trên host**, chứ không chỉ tìm lỗi ở inventory source.

Trong một số hệ thống, cùng một nhóm host vẫn cần credential khác nhau theo môi trường hoặc loại máy. Nên tách `lab-ssh`, `staging-ssh`, `prod-ssh` để quyền production không bị cấp cho job lab chỉ vì dùng chung playbook.

### 6.3. Vault credential

Dùng khi playbook hoặc inventory có **file/giá trị được Ansible Vault mã hóa**. Controller cung cấp mật khẩu giải mã ở thời điểm chạy; nếu sử dụng nhiều vault ID thì cần cấu hình credential/nhãn tương ứng theo khả năng phiên bản.

Ví dụ repository chứa `group_vars/app/vault.yml` đã mã hóa. Có Vault credential giúp job giải mã file khi nạp biến; nó **không** tạo biến `app_db_password` nếu file/nguồn biến không khai báo biến ấy, và cũng không tự biến mọi `debug` thành an toàn.

### 6.4. Cloud credential

Dùng khi Inventory Source hoặc playbook cần gọi cloud API. Ví dụ một credential AWS chỉ có quyền liệt kê EC2 instances dùng cho source sync. Nếu playbook có nhiệm vụ quản trị cloud resource, cần đánh giá quyền riêng cho job đó; không mặc định cấp quyền `AdministratorAccess` cho inventory discovery.

Một nguồn inventory cloud và Job Template chạy trên các máy được tìm thấy có thể sử dụng **hai credential hoàn toàn độc lập**: cloud read-only để tìm host, Machine credential để SSH vào host.

### 6.5. Credential tùy biến và thông tin khác

AWX/Controller có thể hỗ trợ **custom credential types** để kết nối với secret manager hoặc inject dữ liệu theo định dạng riêng. Đây là lựa chọn khi hệ thống dùng nguồn secret tập trung; phải review định nghĩa injectors, biến môi trường, file tạm, RBAC và quyền job. Không tạo credential type tùy biến chỉ để đưa mọi bí mật vào một biến môi trường chung mà không có giới hạn.

| Loại credential | Gắn với | Không dùng thay cho |
| --- | --- | --- |
| Source Control | Git Project update | SSH đến managed host |
| Machine | Job kết nối Linux/Unix | Quyền đọc cloud API |
| Vault | Giải mã nội dung Vault trong job | Mật khẩu đăng nhập SSH nếu không được khai báo khác |
| Cloud provider | Inventory Source cloud hoặc module cloud theo quyền | Mật khẩu Ansible Vault |
| Custom | Tích hợp nguồn xác thực chuyên biệt | Cơ chế phân quyền ngoài AWX/Controller |

**Nguyên tắc:** credential của pha nào chỉ được cấp ở pha đó với quyền tối thiểu. Tên credential như `prod-ssh` là nhãn quản trị, không thay thế việc thực sự giới hạn IAM, SSH, network ACL hoặc quyền User/Team.

## 7. Execution Environment cũng là một phụ thuộc bắt buộc

Execution Environment (EE) là môi trường chạy Ansible, thường được đóng gói thành container image. Nó phải có `ansible-core`, các Ansible collections, plugin và Python dependencies thích hợp cho loại job.

Ví dụ:

- Playbook chỉ dùng `ansible.builtin.file`, `package`, `service` trên Ubuntu có thể dùng một EE cơ bản tương thích.
- Inventory Source dùng `amazon.aws.aws_ec2` yêu cầu EE có `amazon.aws` và SDK cloud phù hợp.
- Playbook quản lý Cisco IOS yêu cầu `cisco.ios`, `ansible.netcommon` và cách kết nối `network_cli` thích hợp.

**Phân biệt hai nơi chạy:** một EE có thể được dùng cho Inventory Source update, một EE khác cho Job Template. Nếu source sync thiếu plugin nhưng job EE có plugin, job vẫn không khắc phục được lỗi nguồn inventory. Và ngược lại, source update thành công không chứng minh job EE có module mà playbook yêu cầu.

Đối với môi trường production, nên pin EE image theo tag bất biến/digest đã được kiểm thử, ghi nhận version collection và quản lý cập nhật image có kiểm soát. Tránh phụ thuộc vào image `latest` có thể đổi giữa hai lần launch.

## 8. Job Template: nối Project, Inventory và Credentials

Sau khi khai báo inventory và sources, Job Template là nơi kết hợp những thành phần thành một lần chạy được phép.

Ví dụ Job Template `Check lab connectivity`:

| Trường khái niệm | Giá trị minh họa |
| --- | --- |
| Name | `Check lab connectivity` |
| Job Type | `Run` |
| Project | `infra-ansible` |
| Inventory | `lab-app` |
| Playbook | `preflight.yml` |
| Execution Environment | EE đã cài Ansible dependencies |
| Credentials | `lab-ssh` và Vault credential nếu cần |
| Limit | Có thể `app-lab-01` để thử canary |
| Verbosity | Mức log vừa đủ, tránh lộ dữ liệu nhạy cảm |

### `preflight.yml`: kiểm tra đúng phạm vi trước thay đổi

```yaml
---
- name: Kiểm tra kết nối ứng dụng ở lab
  hosts: app
  gather_facts: false

  pre_tasks:
    - name: Chặn inventory sai phạm vi ví dụ
      ansible.builtin.assert:
        that:
          - inventory_hostname is match('^app-lab-[0-9]+$')
          - ansible_host is defined
        fail_msg: "Host hoặc biến kết nối không đúng inventory lab."

  tasks:
    - name: Chờ Ansible kết nối được
      ansible.builtin.wait_for_connection:
        timeout: 45

    - name: Thu thập facts tối thiểu trên Linux
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Hiển thị tên host và bản phân phối
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['distribution'] }}
```

Playbook chỉ dùng để đọc/kiểm tra; nó giả định host đích là Linux có Python, SSH và tài khoản đủ quyền để gọi `setup`. `wait_for_connection` chỉ kiểm chứng khả năng kết nối Ansible, không xác minh ứng dụng khỏe hoặc người dùng cuối truy cập được.

Điều kiện regex `app-lab-*` ở ví dụ là chốt **kiểm tra tình cờ chọn sai host**, không phải ACL: người có quyền sửa playbook hoặc inventory có thể đổi điều kiện. Quyền production phải được cưỡng chế bởi AWX/Controller RBAC, credential, runner, network và hệ thống quản trị máy đích.

Nếu muốn thử tương đương ngoài Controller với file SCM:

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml preflight.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml preflight.yml --list-hosts
```

Các lệnh trên chỉ kiểm tra cấu trúc/phạm vi; để chạy playbook thật cần Machine credential và kết nối phù hợp. AWX/Controller launch sử dụng inventory và credential **được gán cho Job Template**, không tự dùng SSH key trong terminal cá nhân.

## 9. Quy trình đúng: cập nhật mã, đồng bộ host rồi mới launch

Một quy trình phát hành an toàn hơn là:

```mermaid
flowchart TD
    A["Pull request: playbook/role/inventory"] --> B["Review + kiểm thử/lint"]
    B --> C["Project Update theo revision đã duyệt"]
    C --> D["Inventory Source Sync"]
    D --> E{"Source update thành công?"}
    E -->|Không| X["Dừng, kiểm tra quyền, plugin, log sync"]
    E -->|Có| F["Xem nhóm, số host, IP, thay đổi so với lần trước"]
    F --> G{"Host scope có hợp lệ?"}
    G -->|Không| X
    G -->|Có| H["Job Template: syntax / list hosts / canary"]
    H --> I{"Kết nối / kiểm tra đạt?"}
    I -->|Không| X
    I -->|Có| J["Triển khai theo batch và quan sát kết quả"]
```

**Điểm kiểm tra quan trọng** là số host. Nếu nguồn đồng bộ trước đó trả 20 host mà lần này trả 0, không được tiếp tục job triển khai chỉ vì thao tác sync trả thông báo “không có thay đổi” hoặc vì inventory trong UI vẫn hiện dữ liệu cũ.

Với production:

1. Review revision của Project, bao gồm cả đường dẫn inventory/plugin file.
2. Chạy đồng bộ Project và Inventory Source theo thứ tự; ghi nhận revision và thời điểm sync.
3. Xác minh danh sách host/group trên Controller và sự khác biệt trước/sau sync.
4. Xác nhận các credentials/EE mà job sẽ sử dụng đúng môi trường.
5. Chạy canary hoặc playbook kiểm tra trước thay đổi; chỉ mở rộng nếu đạt.
6. Đặt approval gate và khóa triển khai đồng thời ở workflow hoặc hệ điều phối phù hợp.
7. Theo dõi job output và trạng thái ứng dụng thực, không chỉ kết quả `successful` của job.

Một bản AWX/Controller có thể hỗ trợ **Workflow Job Template** để nối Project Update, Inventory Source Update, approval và Job Template; các node/khả năng chính xác cần được kiểm tra theo phiên bản. Dù dùng workflow hay CI bên ngoài, hãy bảo đảm **source update failure là điều kiện chặn deploy**.

## 10. Tránh xung đột giữa dữ liệu thủ công và nguồn đồng bộ

Trong một inventory có nhiều nguồn dữ liệu, ba tình huống cần phân biệt:

### 10.1. Host được tạo thủ công rồi nguồn cloud cũng trả về cùng host

Nếu tên host trùng hoặc gần giống nhau, có thể phát sinh ghi đè hoặc trộn biến theo cách không mong muốn, tùy inventory parser và chính sách source. Không nên cho nhiều nguồn cùng sở hữu một tập host trừ khi đã có quy tắc hợp nhất và kiểm thử cụ thể.

**Gợi ý thiết kế:** một inventory `lab-static` cho máy cố định, một inventory `lab-cloud` cho discovery; khi cần nhiều nguồn hãy chọn mô hình kết hợp rõ ràng, tránh tưởng rằng cùng tên group đồng nghĩa cùng quyền sở hữu.

### 10.2. Chỉnh tay một biến có nguồn gốc từ Git

Ví dụ sửa `ansible_host` trực tiếp trong UI để chữa lỗi khẩn cấp. Source sync sau đó có thể ghi lại giá trị từ Git, hoặc giữ khác biệt ngoài ý định tùy tùy chọn overwrite.

**Gợi ý:** với inventory được quản lý từ Git, sửa dữ liệu nguồn qua pull request rồi sync; nếu có ngoại lệ tạm thời, ghi nhận owner, thời hạn và kế hoạch hợp nhất lại.

### 10.3. Source bị lỗi nhưng inventory cũ vẫn còn

Một lần sync lỗi không tự chứng minh dữ liệu inventory hiện tại đúng. Khi nguồn cloud/API không phản hồi, job có thể tiếp tục dùng host list cũ nếu workflow không có điều kiện chặn.

**Gợi ý:** theo dõi trạng thái và thời điểm đồng bộ cuối cùng; yêu cầu freshness threshold trước khi launch các job nhạy cảm.

## 11. Phân quyền RBAC theo đối tượng và môi trường

Nên phân biệt nhóm **quản trị đối tượng AWX**, nhóm **được phép dùng credential** và nhóm **được phép launch Job Template**. Một người được phép chạy job production không nhất thiết cần xem private key, sửa SCM Project hoặc đổi inventory source.

| Vai trò minh họa | Project | Inventory | Credential | Job Template |
| --- | --- | --- | --- | --- |
| Nhóm phát triển lab | Xem/sửa Project lab theo quy trình | Xem inventory lab | Dùng `lab-ssh` khi cần | Launch job lab |
| Nhóm QA/staging | Đọc project đã duyệt | Xem inventory staging | Dùng credential staging | Launch staging |
| Nhóm vận hành production | Quyền theo trách nhiệm | Quản lý/kiểm tra inventory prod | Dùng production credentials theo phân quyền | Launch production theo approval |
| Service account inventory sync | Đọc Project hoặc cloud theo nguồn | Cập nhật source cụ thể | Cloud credential read-only | Không mặc định được launch deploy |
| Quản trị nền tảng Controller | Quản lý nền tảng/RBAC | Theo chức năng quản trị | Quyền nhạy cảm được kiểm soát bổ sung | Theo chính sách vận hành |

AWX/Controller có các role/permission cụ thể theo object và phiên bản. Bảng trên là **mục tiêu thiết kế**, không phải tên role API chính xác. Khi áp dụng, hãy dùng các quyền tối thiểu có sẵn (ví dụ read/use/execute/update phù hợp) và kiểm thử bằng tài khoản thật thuộc từng nhóm.

### Những quyền dễ bị bỏ sót

- Quyền sửa **Job Template** có thể thay đổi playbook, inventory hoặc biến đầu vào nếu cấu hình cho phép.
- Quyền sửa **Project/SCM branch** có thể thay nội dung playbook chạy dưới credentials mạnh.
- Quyền sửa **Inventory Source** có thể mở rộng tập host được khám phá.
- Quyền xem **Job Output** có thể tiếp xúc với dữ liệu nhạy cảm nếu task logging sai.
- `--limit`, survey hoặc extra vars **không phải** cơ chế cấp quyền; chúng chỉ là dữ liệu điều khiển chạy.
- Một template dùng cùng Machine credential prod cho nhiều inventory có thể vô tình mở rộng phạm vi được SSH nếu quyền credential quá rộng.

Không nên cho phép một job nhận inventory, credential và playbook hoàn toàn tự do từ input người dùng rồi gắn credential production, nếu chưa có cơ chế validate/approval ở bên ngoài.

## 12. Troubleshooting: tìm đúng lớp bị lỗi

| Triệu chứng | Lớp cần xem trước | Cách kiểm tra |
| --- | --- | --- |
| Project update thất bại | SCM URL/branch/credential, mạng, Git | Project Update job output, quyền đọc repository |
| Project đã mới nhưng host list cũ | Inventory Source | Source update có chạy sau Project Update không, cache timeout |
| Inventory Source báo plugin not found | EE/collection dành cho source sync | Có `amazon.aws` và SDK tương thích trong EE không |
| Cloud sync báo access denied | Cloud credential/policy | IAM, account, region, quyền mô tả resource |
| Sync ra 0 host | Filter/grouping/tag/region | So sánh với cloud API, test plugin trên môi trường an toàn |
| Host có trong UI nhưng job báo “no hosts matched” | Job Template inventory/host pattern | Kiểm tra inventory được chọn, group `app`/`role_app`, limit, enable |
| Job báo `UNREACHABLE` | Machine credential/mạng | SSH user/key/port/host key, subnet, firewall, bastion |
| Playbook báo `Decryption failed` | Vault credential/nhãn/mật khẩu | File được mã hóa bằng nguồn nào, job có đúng Vault credential không |
| Module Ansible không tìm thấy | Job EE/collection | EE image, version dependency, FQCN module |
| Job thành công nhưng cấu hình sai | Playbook/vars/role và verify | Fact, biến ưu tiên, kiểm tra hậu điều kiện trên host |
| Sync xóa host hoặc biến không mong muốn | Overwrite/owner của Inventory Source | Chính sách sync và các thay đổi của nguồn |
| Không thấy credential trong lựa chọn của người dùng | RBAC/organization/credential type | Quyền use, scope, đối tượng đã được chia quyền |

### Checklist kiểm tra một lỗi kết nối

Ví dụ `app-lab-01` xuất hiện trong Inventory nhưng Job Template `Check lab connectivity` báo `UNREACHABLE`. Điều tra theo thứ tự:

1. Host có đang **enabled**, đúng `ansible_host` và thuộc group mà playbook target?
2. Job Template có đang chọn **đúng inventory `lab-app`**, không phải `prod-app`?
3. Machine credential có đúng username/SSH key và được gán cho job?
4. EE/controller có đường mạng tới `192.0.2.21:22` hoặc port thực tế?
5. SSH host key và chính sách xác thực có phù hợp? Không tắt host-key checking để che vấn đề.
6. Nếu SSH thành công nhưng module lỗi, máy đích có Python phù hợp không?
7. Khi kết nối được, role/playbook có khai báo become và quyền sudo tương ứng không?

Đây là các tầng khác nhau. **Không sửa inventory source** chỉ vì job không có SSH key đúng, và **không cấp thêm quyền cloud admin** chỉ để xử lý lỗi `UNREACHABLE`.

## 13. Tình huống thực hành

**Tình huống 1 — Hai credential khác nhau.** Project đọc repository private đã sync thành công, nhưng `preflight.yml` không SSH được máy lab. Có thể kết luận credential SCM đã sai không?

> **Gợi ý:** Không. SCM credential đã thực hiện nhiệm vụ tải mã; job cần Machine credential, kết nối mạng và điều kiện trên host riêng.

**Tình huống 2 — Source update cũ.** Một VM mới đã được cloud autoscaling tạo nhưng không thấy trong Inventory. Chỉ chạy Project Update có đủ không?

> **Gợi ý:** Chưa chắc. Nếu Inventory Source truy vấn cloud, phải chạy source sync hoặc theo lịch phù hợp để nạp kết quả discovery mới, đồng thời kiểm tra filter/tag/region và trạng thái nguồn.

**Tình huống 3 — Một nguồn hai owner.** Nhóm vừa dùng file inventory từ Git vừa chỉnh `ansible_host` thủ công trong UI. Sau lần sync, IP quay lại giá trị cũ. Nên xử lý gì?

> **Gợi ý:** Xác định source of truth và chính sách overwrite. Nếu Git sở hữu host variables, sửa trong repository theo quy trình review rồi sync, tránh duy trì hai nơi ghi.

**Tình huống 4 — Nhầm quyền Vault.** Job có Machine credential đăng nhập được máy nhưng báo không giải mã được `group_vars/app/vault.yml`. Vì sao?

> **Gợi ý:** Machine credential phục vụ kết nối máy; job cần đúng Vault credential/mật khẩu/nhãn để giải mã tệp đã mã hóa.

**Tình huống 5 — Sync AWS thành công nhưng job không thấy `app`.** Inventory plugin tạo nhóm `role_app`, còn playbook có `hosts: app`. Điều gì xảy ra?

> **Gợi ý:** Host pattern `app` có thể không khớp nhóm thực tế. Cần xác minh nhóm được tạo và chỉnh playbook hoặc quy ước grouping một cách có chủ đích.

**Tình huống 6 — Job prod từ tài khoản dev.** Một developer được quyền sửa Project production và được phép launch template dùng credential production, dù không xem được mật khẩu. Có rủi ro không?

> **Gợi ý:** Có. Người đó có thể sửa mã chạy dưới credential mạnh để gây tác động hoặc lộ dữ liệu runtime. Phải bảo vệ SCM branch, Project, Job Template, quyền launch và môi trường runner cùng lúc.

**Tình huống 7 — Plugin thiếu trong EE.** Source có `plugin: amazon.aws.aws_ec2`, nhưng inventory sync báo không nhận ra plugin. Nên đưa token AWS vào host vars để thử không?

> **Gợi ý:** Không. Kiểm tra EE của source sync, collection `amazon.aws`, SDK và quyền đọc cloud của credential. Token trong host vars không giải quyết việc plugin không được cài và còn tăng nguy cơ lộ bí mật.

**Tình huống 8 — Một sync trả về 0 host.** Có nên lập tức chạy Job Template deploy sau khi đồng bộ inventory để “xem lỗi gì” không?

> **Gợi ý:** Không. Phải kiểm tra trạng thái source, nguyên nhân 0 host, phạm vi và dữ liệu cũ. Với production, nguồn đồng bộ bất thường là điều kiện chặn deployment.

## 14. Checklist cấu hình trước khi launch

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Organization và quyền | Đúng môi trường và nhóm quản trị |
| Project | Đúng repository, branch/commit và source credential |
| Inventory | Đúng tên, group/host, không trộn lab với production |
| Inventory Source | Loại nguồn, source path/query, credential và EE đúng |
| Update/Sync | Thành công, thời gian đủ mới, không xóa/nhân đôi host bất ngờ |
| Host scope | Số host và group khớp dự kiến; có thể chạy canary |
| Machine credential | Kết nối được đích, quyền tối thiểu |
| Vault credential | Chỉ cấp khi cần giải mã; nhãn/mật khẩu phù hợp |
| Job EE | Có `ansible-core`, collections, modules/SDK cần thiết |
| Job Template | Chọn đúng Project, Inventory, playbook, credential |
| Logging | Không in secret, kiểm soát quyền xem output/artifacts |
| Production policy | Có review, approval, lock triển khai và runbook |

## 15. Những điều cần ghi nhớ

1. **Inventory là tập host/group; Inventory Source là cơ chế làm mới tập ấy.** Việc có một Project mới không tự chứng minh danh sách host đã cập nhật.
2. **Credentials gắn với nhiệm vụ:** Source Control để đọc Git, cloud credential để tìm máy, Machine để kết nối, Vault để giải mã dữ liệu.
3. **Execution Environment quyết định module/plugin có thể chạy.** Nguồn inventory động và job thực thi có thể cần các dependencies khác nhau.
4. **Đừng trộn nguồn dữ liệu không có quy tắc:** host nhập tay, file Git và cloud discovery cần owner và chính sách sync/overwrite cụ thể.
5. **Đồng bộ thành công không đồng nghĩa triển khai an toàn:** phải kiểm tra số host, đúng inventory, SSH quyền, canary, hậu điều kiện và tác động thực tế.
6. **RBAC cần bảo vệ cả quyền sửa mã và launch**, không chỉ che mật khẩu. Những người sửa được playbook chạy dưới quyền prod có thể ảnh hưởng tới prod.
7. **Phân tách môi trường và kiểm soát bí mật:** dùng credential độc lập cho lab/staging/prod, bảo vệ job output, áp dụng approval và chống chạy đồng thời khi cần.

Tài liệu tham khảo: [AWX documentation](https://ansible.readthedocs.io/projects/awx/), [AWX User Guide](https://ansible.readthedocs.io/projects/awx/en/latest/userguide/index.html), [Red Hat Ansible Automation Platform documentation](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/), [Ansible Inventory Guide](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html), [Ansible dynamic inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_dynamic_inventory.html), [Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html).
