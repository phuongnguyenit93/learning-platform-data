# Phân biệt AWX và Automation Controller trong Ansible Automation Platform

Một playbook Ansible có thể chạy thành công từ terminal của kỹ sư nhưng việc vận hành hàng trăm máy, phân quyền giữa nhiều nhóm, cấp credential an toàn, đặt lịch, theo dõi lịch sử và phê duyệt triển khai cần thêm một lớp điều phối. **AWX** và **Automation Controller** cùng giải quyết nhiều bài toán đó, nhưng **không phải hai tên gọi hoàn toàn đồng nghĩa**. Một bên là dự án nguồn mở cộng đồng; bên kia là thành phần sản phẩm được Red Hat cung cấp trong **Red Hat Ansible Automation Platform (AAP)**, với hệ sinh thái, vòng đời và phạm vi hỗ trợ của sản phẩm doanh nghiệp.

Bài thuộc chương **AWX và Controller** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible: quản lý inventory, kết nối, playbook, module, biến Jinja2, roles và collections, bảo vệ bí mật bằng Vault, kiểm tra thay đổi trước khi chạy và triển khai nhất quán trên nhiều máy. Trọng tâm là **phân biệt khái niệm, năng lực chung, khác biệt về vận hành và cách lựa chọn**, không coi UI hay khả năng tạo Job Template là sự thay thế cho kiến thức Ansible nền tảng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mối quan hệ giữa **ansible-core/ansible-playbook**, **AWX**, **Automation Controller** và **Ansible Automation Platform**.
- Phân biệt upstream nguồn mở với thành phần sản phẩm doanh nghiệp, bao gồm vòng đời phát hành, hỗ trợ và khả năng triển khai.
- Mô tả các khái niệm chung như **Organization, Project, Inventory, Credential, Execution Environment, Job Template, Job, Workflow, Schedule và RBAC**.
- Thiết kế một luồng chạy playbook có kiểm soát qua giao diện/API/CI, từ Git project và inventory đến kết quả job và hậu kiểm.
- Nhận biết rủi ro khi đưa AWX sang Automation Controller, hoặc khi giả định tính tương thích API và phiên bản.
- Chọn nền tảng phù hợp với yêu cầu lab, nhóm nhỏ và hệ thống cần hỗ trợ doanh nghiệp.

## 2. Bản đồ khái niệm: cái gì là công cụ chạy, cái gì là nền tảng điều phối?

~~~text
                Người vận hành / CI/CD / API
                           |
                  Chọn template, cấp quyền,
                  lên lịch, theo dõi kết quả
                           |
             +-------------+-------------+
             |                           |
             v                           v
      AWX (upstream)            Red Hat Ansible
      dự án cộng đồng           Automation Platform
             |                           |
             |                   Automation Controller
             |                    + các thành phần AAP
             |                           |
             +-------------+-------------+
                           |
                  Job + Inventory + Credential
                       + Project + EE
                           |
                  ansible-core và collections
                           |
                   SSH / WinRM / API /
                     network_cli / ...
                           |
                 Linux, Windows, Network,
                   cloud, ứng dụng, API
~~~

Sơ đồ chỉ thể hiện **vai trò logic**, không đồng nghĩa AWX và AAP chia sẻ cùng một hệ thống thực thi hoặc cùng một phiên bản mã. Cách các job được phân phối đến execution node, container và control plane phụ thuộc kiến trúc cũng như phiên bản từng sản phẩm.

### 2.1. Ansible CLI / ansible-core

`ansible-core` chứa engine và các công cụ như `ansible-playbook` để thực thi automation. Một kỹ sư có thể chạy:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/configure.yml \
  --check --diff
~~~

Lệnh này cần playbook, inventory, biến và khả năng xác thực/kết nối phù hợp. CLI không tự cung cấp một cổng web chung với hệ thống người dùng, Job Template, RBAC theo tổ chức, lịch chạy, audit hay workflow approval như một nền tảng điều phối.

**Điểm cốt lõi:** AWX/Automation Controller **không thay thế ngôn ngữ và module Ansible**. Chúng điều phối cách nạp project, lấy inventory/credential, chọn môi trường thực thi, chạy automation và lưu kết quả.

### 2.2. AWX là gì?

**AWX** là dự án nguồn mở upstream trong hệ sinh thái Ansible, cung cấp giao diện web, REST API và khả năng điều phối công việc Ansible. Nó thường được dùng để thử nghiệm các luồng điều phối, quản lý job, lịch, workflow và phân quyền; AWX có cộng đồng và nhịp phát triển riêng.

Các điểm cần nhớ:

- **Nguồn mở, phát triển theo cộng đồng:** có mã nguồn và hệ sinh thái đóng góp upstream; không đồng nghĩa có hợp đồng hỗ trợ doanh nghiệp.
- **Triển khai:** các kiến trúc AWX hiện đại thường dùng **AWX Operator** trên Kubernetes/OpenShift, kèm các thành phần vận hành cần thiết; chi tiết theo tài liệu của phiên bản AWX/Operator được chọn.
- **Tính năng, API và phiên bản:** một tính năng trong nhánh AWX không nhất thiết xuất hiện y hệt trong bản Automation Controller đã phát hành, hoặc ngược lại.
- **Vòng đời:** nhịp thay đổi cộng đồng có thể khác hoàn toàn chính sách phát hành, bảo trì, bảo mật và hỗ trợ của Red Hat AAP.

Không nên diễn giải AWX là «bản dùng thử bị giới hạn tính năng» của Automation Controller. Nó là **dự án upstream** có mục đích và cách vận hành riêng.

### 2.3. Automation Controller là gì?

**Automation Controller** là thành phần điều phối job trong **Red Hat Ansible Automation Platform**, trước đây dòng sản phẩm liên quan thường được biết với tên **Ansible Tower**. Controller cung cấp các khái niệm điều phối quen thuộc như project, inventory, credential, job template, workflow, scheduling, RBAC, API và lịch sử thực thi trong khuôn khổ nền tảng doanh nghiệp.

Các điểm khác AWX:

- Được phát hành, tài liệu hóa và hỗ trợ theo **phiên bản AAP** cũng như quyền lợi subscription được áp dụng.
- Có yêu cầu và tùy chọn **triển khai, nâng cấp, vận hành** theo kiến trúc hỗ trợ chính thức của phiên bản AAP đã chọn.
- Phối hợp với các thành phần khác của AAP như **private automation hub**, **execution environments**, **automation mesh** và các chức năng nền tảng liên quan tùy release.
- Có quy trình bảo trì, cập nhật bảo mật, tương thích và hỗ trợ theo chính sách sản phẩm, không dựa vào mức độ tương đồng của source code upstream.

Trong các phiên bản AAP mới, người dùng có thể đi qua **platform gateway/giao diện nền tảng hợp nhất** trước khi đến các tính năng điều phối Controller. Vì vậy, **URL, cách đăng nhập và đường dẫn API** có thể khác so với bài hướng dẫn AWX/Tower đời trước. Không giả định mọi màn hình của AWX và Automation Controller phải giống nhau.

### 2.4. Ansible Automation Platform lớn hơn Automation Controller

**Red Hat Ansible Automation Platform (AAP)** là **nền tảng sản phẩm**, còn **Automation Controller** là **một thành phần** của nền tảng. Những phần khác có thể bao gồm:

- **Execution Environments (EE):** image/container chứa ansible-core, collections và dependency cần cho job, giúp ổn định môi trường thực thi.
- **Private Automation Hub:** quản lý/phân phối nội dung automation và collection được tổ chức phê duyệt.
- **Automation Mesh / execution nodes:** cung cấp năng lực thực thi ở nhiều vùng mạng và kiểm soát cách job được phân phối.
- **Event-Driven Ansible:** xử lý rulebook và sự kiện để kích hoạt hành động, theo các thành phần và kiến trúc được hỗ trợ.
- **Các chức năng quản trị nền tảng:** danh tính, vận hành, quan sát, phân quyền và tích hợp khác tùy phiên bản AAP.

Do đó câu «đã có Controller nên đã có toàn bộ AAP» thường **không chính xác**. Cần hỏi bạn đang nói tới **sản phẩm toàn bộ**, **component Controller**, **một deployment**, hay **quyền sử dụng cụ thể** trong tổ chức.

## 3. Bảng so sánh AWX và Automation Controller

| Tiêu chí | AWX | Automation Controller trong AAP |
| --- | --- | --- |
| Bản chất | Dự án upstream nguồn mở | Thành phần sản phẩm thương mại của Red Hat AAP |
| Động lực phát triển | Cộng đồng và upstream contributors | Lộ trình phát hành, kiểm thử và hỗ trợ của sản phẩm |
| Giấy phép/quyền sử dụng | Theo giấy phép nguồn mở của dự án và dependencies | Theo điều khoản subscription/quyền lợi AAP áp dụng |
| Hỗ trợ khi gặp sự cố | Tài liệu/cộng đồng; hỗ trợ bên thứ ba nếu tự thỏa thuận | Hỗ trợ chính thức theo gói và phạm vi được Red Hat công bố |
| Cách triển khai | Phổ biến qua AWX Operator/Kubernetes, tùy bản phát hành | Các phương thức triển khai được AAP phiên bản đó hỗ trợ |
| Nâng cấp | Theo tài liệu AWX/Operator, cộng đồng chịu trách nhiệm vận hành | Theo tài liệu nâng cấp và khả năng hỗ trợ của AAP |
| Job Template, Inventory, Credential, API | Có các khái niệm điều phối tương ứng | Có, trong sản phẩm Controller |
| EE và dependency | Có thể dùng EE tùy kiến trúc và release | EE là phần quan trọng trong mô hình vận hành AAP |
| Governance | Tự xây dựng tiêu chuẩn, audit, backup, chính sách | Có cơ chế quản trị nền tảng và quy trình doanh nghiệp tùy release |
| Phù hợp điển hình | Lab, học tập, thử nghiệm cộng đồng, môi trường tự vận hành | Tổ chức cần cam kết hỗ trợ, lifecycle, compliance và mở rộng có kiểm soát |
| Mức độ tương thích | Không bảo đảm tương đương mọi release | Không phải «AWX đổi logo» hay upgrade AWX trực tiếp |

**Cảnh báo về phiên bản:** Bảng mô tả bản chất chung, không phải ma trận hỗ trợ chính thức của một release. Khi triển khai thật phải đối chiếu tài liệu **đúng phiên bản AWX, Automation Controller, AAP, ansible-core, collection và nền tảng OS/Kubernetes**.

## 4. Điểm giống nhau trong trải nghiệm điều phối

Người đã dùng AWX thường gặp các khái niệm quen thuộc trong Automation Controller. Tuy nhiên, vị trí menu, phạm vi quyền, trường cấu hình và quy trình xác thực có thể thay đổi theo version.

| Khái niệm | Dùng để làm gì? | Câu hỏi khi thiết kế |
| --- | --- | --- |
| **Organization** | Phân nhóm đối tượng quản trị/đơn vị vận hành | Nhóm nào quản lý project, inventory, credential? |
| **User / Team / Role** | Xác định ai được xem, sửa, chạy hoặc quản lý | Ai được launch production, ai được duyệt? |
| **Project** | Lấy automation content từ Git/SCM hoặc nguồn hỗ trợ | Revision nào được chạy? Repo nào được tin cậy? |
| **Inventory** | Xác định host, nhóm, biến và inventory source | Chạy vào staging hay production? |
| **Credential** | Cấp phương thức xác thực cho SCM, host, cloud/API | Secret được cất và cấp khi nào? |
| **Execution Environment** | Cung cấp runtime cho job | Image và collection version nào được dùng? |
| **Job Template** | Đóng gói cấu hình một lần chạy có thể tái sử dụng | Playbook, inventory, credential, limit, EE là gì? |
| **Job** | Một lần launch cụ thể với trạng thái/log | Ai chạy, lúc nào, với revision và biến nào? |
| **Workflow Job Template** | Nối nhiều job/approval/nhánh điều kiện | Gate nào phải đạt trước deploy production? |
| **Schedule** | Khởi chạy theo lịch | Công việc nào lặp lại và ai chịu trách nhiệm? |
| **Notification** | Thông báo kết quả/sự kiện | Ai cần biết khi job fail? |
| **API / Webhook** | Cho CI/CD hoặc hệ thống khác điều khiển workflow | Quyền token, nguồn event và audit ra sao? |

Một **Job Template** là cấu hình có thể chạy nhiều lần; **Job** là kết quả của **một lần thực thi cụ thể**. Thay template không làm thay đổi lịch sử job đã chạy. Tương tự, **Workflow Job Template** là đồ thị quy trình, còn **workflow job** là một lượt chạy của đồ thị ấy.

## 5. Luồng công việc từ Git đến một job

~~~text
              Git repository
           (playbooks, roles, ...)
                     |
                Project sync
                     |
                     v
                   Project
                     |
      +--------------+----------------+
      |              |                |
      v              v                v
  Inventory       Credential     Execution Environment
  + variables     + access       + collections
      |              |                |
      +--------------+----------------+
                     |
                     v
                 Job Template
                     |
            Launch / Schedule / API
                     |
                     v
                    Job
                     |
            ansible-core + plugins
                     |
           Linux / Windows / Network
                     |
                     v
           Job events + logs + status
~~~

Trình tự vận hành thường gồm:

1. **Đồng bộ project:** hệ thống đọc playbook/role từ nguồn SCM với quyền truy cập phù hợp. Nội dung nào được lấy phụ thuộc cấu hình project, branch/revision và thời điểm sync.
2. **Xác định inventory:** chọn đúng host/nhóm và các biến cần có. Inventory động có thể cần refresh từ cloud/CMDB trước khi chạy.
3. **Cấp credential:** chọn đúng kết nối SSH/WinRM/cloud/API hoặc Vault credential, không paste mật khẩu vào extra vars.
4. **Chọn EE:** image chứa ansible-core, collections và thư viện cần thiết cho module đang chạy.
5. **Cấu hình template:** playbook, project, inventory, credentials, EE, limit, tags, verbosity, các input được phép.
6. **Launch:** bằng UI, lịch hoặc API; hệ thống tạo một job với thông tin lần chạy.
7. **Thu thập kết quả:** theo dõi trạng thái, stdout/events, host failures, changed tasks và kiểm tra nghiệp vụ sau job.

**Điểm rất quan trọng:** Controller/AWX điều phối **job**; trạng thái `successful` của job không tự bảo đảm ứng dụng, mạng hoặc hạ tầng đang khỏe. Playbook nên chứa các bước kiểm tra chức năng, hoặc workflow phải chạy job hậu kiểm riêng và dừng nếu fail.

## 6. Ví dụ tự chứa: dùng cùng playbook trong AWX hoặc Controller

Giả sử đội vận hành cần xác minh Nginx đã được cài và dịch vụ web trên nhóm máy Linux hoạt động. Mã nguồn sau đây không phụ thuộc AWX hoặc Automation Controller: đây là **Ansible playbook thông thường**.

### 6.1. Cấu trúc repository

~~~text
ansible-service-ops/
├── inventories/
│   └── lab/
│       └── hosts.yml
├── playbooks/
│   └── verify-web.yml
└── requirements.yml
~~~

Ví dụ inventory chỉ dành cho lab:

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    web_servers:
      hosts:
        web01.example.invalid:
          ansible_host: 192.0.2.31
        web02.example.invalid:
          ansible_host: 192.0.2.32
~~~

Hostnames `.invalid` và địa chỉ `192.0.2.0/24` dùng cho tài liệu, không phải hạ tầng thật. Phải thay bằng inventory được phép và cấu hình kết nối/credential phù hợp.

### 6.2. Playbook hậu kiểm dịch vụ

~~~yaml
# playbooks/verify-web.yml
---
- name: Xác minh dịch vụ HTTP trên từng host
  hosts: web_servers
  gather_facts: false
  become: true
  serial: 1

  vars:
    web_port: 8080
    health_path: /health
    expected_health_body: ready

  tasks:
    - name: Thu thập trạng thái dịch vụ
      ansible.builtin.service_facts:

    - name: Xác nhận dịch vụ Nginx đang chạy
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - "ansible_facts.services['nginx.service'].state == 'running'"
        fail_msg: "Nginx chưa chạy trên host"

    - name: Chờ HTTP listener
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ web_port }}"
        timeout: 30

    - name: Kiểm tra HTTP status và nội dung
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ web_port }}{{ health_path }}"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: local_health
      changed_when: false
      retries: 5
      delay: 3
      until: >-
        (local_health.status | default(0)) == 200 and
        (local_health.content | default('') | trim) == expected_health_body
~~~

Đoạn mẫu **chỉ đọc/kiểm tra**, không tự cài Nginx hoặc tạo `/health`. Lab phải có Nginx đang chạy trên cổng 8080 và endpoint trả `ready` như hợp đồng minh họa. Trong ứng dụng thật, hãy bổ sung kiểm tra TLS, readiness, version và endpoint nghiệp vụ tại đúng điểm quan sát.

### 6.3. Chạy từ CLI để hiểu phần lõi

~~~bash
ansible-playbook -i inventories/lab/hosts.yml playbooks/verify-web.yml \
  --syntax-check

ansible-playbook -i inventories/lab/hosts.yml playbooks/verify-web.yml
~~~

Lệnh chạy được khi máy điều khiển có ansible-core, quyền kết nối và inventory thật. Controller/AWX sử dụng **cùng logic playbook**, nhưng cấu hình nguồn project, inventory, credential và EE qua đối tượng của nền tảng thay cho việc ghép mọi tham số bằng CLI.

### 6.4. Tạo các đối tượng điều phối trong giao diện

Quy trình ở mức khái niệm, dùng cho **cả AWX và Automation Controller**; nhãn menu có thể khác theo phiên bản:

1. Tạo hoặc chọn **Organization** phù hợp để gom các tài nguyên quản trị.
2. Tạo **Project** trỏ đến Git repo chứa `playbooks/verify-web.yml`; cấp SCM credential nếu repo riêng tư. Đồng bộ project và xác nhận đúng revision.
3. Tạo **Inventory** chứa nhóm `web_servers` hoặc cấu hình inventory source lấy từ nguồn được phép. Đối chiếu số host và địa chỉ quản trị.
4. Cấp **Machine Credential** cho các host Linux với quyền tối thiểu. Nếu cần `become`, kiểm soát quyền và dữ liệu xác thực; không ghi mật khẩu trong Git.
5. Chọn **Execution Environment** có ansible-core/collection/phụ thuộc phù hợp với playbook.
6. Tạo **Job Template**: đặt tên `Verify Web - Lab`, chọn Project, playbook `playbooks/verify-web.yml`, Inventory lab, Credential và EE.
7. Chỉ cấp quyền **Execute/Launch** cho người hoặc service account cần chạy template.
8. Launch với giới hạn host thử nghiệm; kiểm tra event stream, trạng thái job, host failures và nội dung hậu kiểm.

Nếu có workflow, có thể nối một Job Template **Apply Configuration** với **Verify Web** bằng nhánh chỉ tiếp tục khi apply thành công. Cần lưu ý **apply successful** vẫn chưa đủ cho production; chính job hậu kiểm phải có tiêu chí chức năng rõ ràng.

## 7. Execution Environment và vì sao cùng playbook có thể cho kết quả khác nhau

Một playbook có thể chạy trên laptop nhưng lỗi trong Controller/AWX do job chạy ở **Execution Environment** khác:

- Thiếu collection cần cho FQCN, ví dụ `ansible.windows` hoặc `cisco.ios`.
- Thiếu Python SDK phía controller/EE, ví dụ thư viện client cho cloud provider.
- Phiên bản ansible-core hoặc collection khác, nên tham số/module thay đổi hành vi.
- Không tìm thấy `ansible.cfg`, template, file hoặc custom plugin trong project/repository.
- EE không có chứng chỉ CA, DNS, proxy hoặc đường mạng đến API cần gọi.
- Inventory và credentials của job không giống lệnh CLI trên laptop.

Ví dụ một tệp dependency cho project dùng Windows và network (chỉ là minh họa):

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.windows
  - name: ansible.netcommon
  - name: cisco.ios
~~~

Khi vận hành thật, pin phiên bản collection/EE đã được kiểm thử. Một tệp `requirements.yml` trong repo **không tự bảo đảm** image EE đang chạy đã chứa các collection đó: cần quy trình build/publish EE hoặc cài dependency đúng cơ chế của nền tảng được hỗ trợ.

**Nguyên tắc khả năng tái hiện:** ghi lại Git revision, EE image digest hoặc tag được quản lý, phiên bản collection, inventory snapshot/nguồn dữ liệu và các biến đầu vào (không tiết lộ secret). Điều này quan trọng cả ở AWX lẫn Automation Controller.

## 8. Job Templates, Workflows và CI/CD

### 8.1. Job Template phù hợp công việc đơn lẻ

Ví dụ: một Job Template `Configure NTP - Staging` áp dụng cấu hình NTP, một Job Template `Verify Time Sync` kiểm tra dịch vụ và sai lệch thời gian. Cả hai có thể chạy qua UI hoặc API nếu quyền được cấp.

Một Job Template nên cố định hoặc giới hạn:

- Project/revision và playbook được phép.
- Inventory/môi trường, credentials và EE tương ứng.
- Các input người launch được phép thay đổi (limit, tags, prompt/survey, variables theo policy).
- Timeout, verbosity và yêu cầu kiểm tra/approval phù hợp.

**Không bật quyền sửa tùy ý mọi extra vars hoặc inventory** cho người chỉ có nhiệm vụ chạy automation. Biến override có thể làm thay đổi host, đường dẫn, URL hoặc hành vi task ngoài dự kiến.

### 8.2. Workflow Job Template phù hợp quy trình nhiều bước

~~~text
         Source revision đã review
                    |
                    v
             Static checks
                    |
                    v
             Staging apply
                    |
                    v
           Staging post-check
                    |
                PASS?
              /       \
            Không      Có
             |          |
             v          v
        Dừng/báo lỗi  Approval
                        |
                        v
                  Production pre-check
                        |
                        v
                    Canary apply
                        |
                        v
                   Post-check
                        |
                        v
                 Rollout tiếp / dừng
~~~

AWX và Automation Controller đều có các khái niệm workflow, tuy nhiên **node type, approval, inventory/credential prompt, giao diện và hành vi error handling phụ thuộc release**. Quy trình approval còn phụ thuộc chính sách doanh nghiệp; một nút approval trong UI không thay thế kiểm tra quyền, change window và bằng chứng staging.

### 8.3. Trigger từ CI qua API hoặc webhook

CI/CD có thể yêu cầu AWX/Controller launch một job sau khi commit được duyệt. Tốt nhất là:

1. CI cố định **Git SHA** cần triển khai.
2. Hệ thống điều phối xác nhận Project/SCM revision đã được sync đúng (hoặc có cách gắn job với revision theo khả năng nền tảng).
3. CI gọi API/webhook với credential **đủ quyền launch template đó**, không phải admin toàn hệ thống.
4. CI theo dõi trạng thái **Job** và chỉ tiếp tục nếu hậu kiểm đạt; không coi mã HTTP 2xx khi gửi yêu cầu là job thành công.
5. Ghi lại Job ID, revision, inventory, EE, approval và status để truy vết.

Ví dụ API trong những triển khai hỗ trợ **Controller-compatible API `/api/v2`**:

~~~bash
# Ví dụ giao diện HTTP, chưa phải lệnh hoàn chỉnh cho mọi release
# AUTH_TOKEN phải được cấp an toàn, không ghi vào Git/log.
curl --request POST \
  --url "https://controller.example.invalid/api/v2/job_templates/42/launch/" \
  --header "Authorization: Bearer $AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{}'
~~~

`42` là **ID minh họa**. API thực tế, loại token và đường dẫn có thể khác theo AWX, Automation Controller hoặc AAP có platform gateway. Cần tra API reference cho đúng release và endpoint mà tổ chức đã triển khai, đồng thời kiểm tra response chứa Job ID/định danh lượt chạy. Không đưa token vào script được commit hoặc log verbose.

## 9. Inventory động, sync và nguy cơ chạy sai phạm vi

Một điểm mạnh của các nền tảng điều phối là quản lý nhiều inventory/source và cập nhật từ cloud, CMDB hoặc hệ thống khác. Tuy nhiên dữ liệu nguồn có thể thay đổi giữa lúc review và lúc launch.

Ví dụ:

- Job hôm qua chạy vào 10 host, hôm nay source sync bổ sung 3 host.
- Một tag cloud bị gán sai khiến máy production xuất hiện trong inventory staging.
- Host bị đổi group vars và nhận credential/endpoint không phù hợp.

Biện pháp cần thiết:

1. Xem **danh sách host cuối cùng** trước khi áp dụng thay đổi rủi ro cao.
2. Dùng `limit` và canary/batch; xét thêm topology/HA, không chỉ đếm host.
3. Kiểm soát lịch Project sync và Inventory source sync.
4. Xác thực host labels, môi trường và các biến quan trọng ở bước pre-check.
5. Lưu evidence theo lượt Job, gồm thời điểm, revision, inventory source/host scope.

Một Job Template được cấu hình đúng không có nghĩa inventory luôn đúng: **data của inventory** cũng là đầu vào phát hành cần review.

## 10. Credentials, Vault, RBAC và trách nhiệm bảo mật

AWX/Automation Controller giúp **lưu, cấp và truyền credentials** đến job theo cơ chế nền tảng. Nhưng việc có credential object không tự khiến mọi thao tác trở nên an toàn.

| Rủi ro | Biện pháp |
| --- | --- |
| Người dùng có quyền launch job được phép nạp mã không tin cậy | Hạn chế quyền sửa Project/SCM, review code và ràng buộc template |
| Mật khẩu SSH/WinRM/Vault xuất hiện trong output | Dùng loại credential phù hợp, `no_log: true` và bảo vệ job log |
| Job staging dùng credential production | Tách inventory/credential/permission theo môi trường |
| Token API có quyền quá rộng | Cấp quyền tối thiểu, thời hạn phù hợp, lưu trong secret manager |
| Sửa extra vars để thay scope | Giới hạn survey/prompts và xác thực biến đầu vào |
| Backup Controller chứa dữ liệu nhạy cảm | Mã hóa, phân quyền, kiểm soát retention và thử restore |
| EE image chứa secret | Không bake secret vào image; cấp tại thời điểm chạy |
| Worker/execution node ở mạng không an toàn | Bảo vệ transport, runtime, registry và đường kết nối đến host |

### 10.1. Phân biệt credential của nền tảng và Ansible Vault

- **Credential object** của AWX/Controller là cách nền tảng quản lý dữ liệu đăng nhập hoặc token cho một job.
- **Ansible Vault** là cơ chế mã hóa biến/tệp nhạy cảm trong source of truth; để giải mã khi chạy vẫn cần cung cấp **mật khẩu Vault** đúng.
- Hai cơ chế có thể **phối hợp**: một credential loại Vault được gắn với Job Template để giải mã dữ liệu được mã hóa.
- Với nhiều Vault ID, cần cấp đúng các nguồn mật khẩu cho tập bí mật mà job thực sự đọc, theo khả năng cấu hình và phiên bản hệ thống đang dùng.

Không lưu mật khẩu Vault trong file `group_vars` plaintext chỉ vì job chạy qua giao diện có đăng nhập. Cũng không coi việc có `no_log: true` là bằng chứng mọi đường tiết lộ đã bị chặn: debug, callback, custom module, template, command output và ứng dụng đích vẫn cần được kiểm tra.

### 10.2. RBAC không đồng nghĩa cách ly tuyệt đối

RBAC có thể kiểm soát người được sửa project, launch template, quản inventory hoặc cấp credential. Nhưng **job code** vẫn là một biên giới tin cậy quan trọng: nếu ai đó có thể thay playbook được gắn credential có đặc quyền, họ có thể viết task thực hiện hành động vượt ngoài mục tiêu ban đầu hoặc cố làm lộ dữ liệu runtime.

Trong triển khai doanh nghiệp, cần:

- Review và ký duyệt thay đổi SCM, hạn chế branch/tag được dùng cho production.
- Tách người **viết mã**, người **cấp quyền chạy production** và người **quản lý credential** khi chính sách yêu cầu.
- Giới hạn automation service account, token và đường truy cập mạng.
- Giữ nhật ký truy vết có kiểm soát, không trộn credentials của các môi trường.
- Thử nghiệm các tình huống bị từ chối quyền như một phần kiểm soát an ninh.

## 11. Kiến trúc triển khai và vận hành khác nhau ở đâu?

### 11.1. AWX

AWX hiện đại thường được triển khai cùng **AWX Operator** lên một cluster Kubernetes/OpenShift. Bạn phải quan tâm đến:

- Năng lực và phiên bản cluster, operator và image.
- Database, persistent storage, secret, ingress/TLS và network policy.
- Khả năng sao lưu/khôi phục, nâng cấp và cấu hình high availability phù hợp release.
- Registry chứa EE, quyền pull image và kết nối từ job đến host mục tiêu.
- Log/monitoring, capacity và quy trình xử lý sự cố trong môi trường tự vận hành.

**Không xem tutorial AWX của phiên bản cũ như một quy trình cài đặt được hỗ trợ cho release hiện tại.** Phải khớp AWX version, Operator version và nền tảng Kubernetes cùng dependencies. AWX không tự trở thành sản phẩm có SLA Red Hat chỉ vì nó chạy trên OpenShift.

### 11.2. Automation Controller trong AAP

Khi triển khai AAP, lựa chọn topology/installer/operator phải theo **phương thức được Red Hat hỗ trợ cho phiên bản AAP cụ thể**. Kiến trúc có thể bao gồm gateway, controller, execution nodes/mesh, private automation hub và các thành phần quản trị tùy nhu cầu.

Những yêu cầu thường xuất hiện:

- Subscription/quyền sử dụng và phạm vi hỗ trợ được tổ chức phê duyệt.
- Ma trận OS, database, Kubernetes/OpenShift hoặc nền tảng triển khai được chứng nhận/hỗ trợ.
- Tách control plane/execution capacity theo vùng mạng và yêu cầu quản trị.
- Quy trình backup/restore, upgrade, bảo trì bảo mật và giám sát nền tảng.
- Tích hợp hệ thống danh tính, credential/secret manager và chính sách audit.
- Đồng nhất EE giữa staging và production; quản nội dung qua registry/hub được kiểm soát.

Không suy ra cấu hình backup hay tài liệu vận hành của AWX sẽ dùng nguyên văn cho AAP. **Cùng khái niệm Job Template không có nghĩa cùng sơ đồ database, endpoints, cách backup, quy trình upgrade hay chính sách hỗ trợ.**

## 12. So sánh theo nhu cầu tổ chức

| Câu hỏi ra quyết định | AWX thường phù hợp khi... | Automation Controller/AAP thường phù hợp khi... |
| --- | --- | --- |
| Mục tiêu chính | Học, thử nghiệm upstream, phát triển automation tự vận hành | Chuẩn hóa vận hành doanh nghiệp và có quy trình hỗ trợ |
| Đội vận hành | Có năng lực tự quản Kubernetes/operator và tự xử lý sự cố | Cần sản phẩm, lifecycle và hỗ trợ chính thức theo subscription |
| Chính sách thay đổi | Chấp nhận nhịp thay đổi cộng đồng với thử nghiệm nội bộ | Cần chu kỳ phát hành/hỗ trợ theo bản đã chọn |
| Audit/compliance | Có thể tự xây tích hợp và bằng chứng đáp ứng | Cần đánh giá tính năng/quyền lợi AAP và chính sách nội bộ |
| Nội dung automation | Tự quản collections, images và chất lượng | Muốn dùng hệ sinh thái nội dung, hub và hỗ trợ được cung cấp trong AAP |
| Hệ thống quan trọng | Chấp nhận rủi ro, tự thiết kế đường phục hồi | Cần cam kết thương mại, kiến trúc được hỗ trợ và SLA tương ứng |

Không có nghĩa AWX **không thể dùng trong production**, cũng không có nghĩa mua AAP sẽ **tự động bảo đảm không có downtime**. Lựa chọn phụ thuộc rủi ro được chấp nhận, năng lực tự vận hành, yêu cầu bảo mật/compliance và giá trị hỗ trợ. Hãy phân biệt **năng lực kỹ thuật** với **cam kết hỗ trợ sản phẩm**.

## 13. Chuyển từ AWX sang Automation Controller: đừng coi là upgrade một bước

Nếu tổ chức đã có nhiều AWX Job Template, inventory và credential rồi muốn chuyển sang AAP, cần lập kế hoạch **migration**, không đơn giản trỏ operator sang một image có tên khác.

### 13.1. Đánh giá nguồn

Kiểm kê các đối tượng và ràng buộc:

- Organizations, users/teams, RBAC và hệ thống SSO.
- Projects, SCM credentials, branch/revision, webhooks.
- Inventories, inventory sources, host/group vars và cập nhật động.
- Credentials, Vault IDs và liên kết với secret manager.
- Job Templates, Workflow Templates, schedules và notifications.
- Execution Environments, registries, collections, custom plugins.
- API integrations của CI/CD, callback/launch tokens và cách lấy job results.
- History/log/metadata cần lưu giữ vì yêu cầu vận hành hoặc kiểm toán.

Một phần có thể tạo lại qua API hoặc công cụ phù hợp, nhưng không mặc định tất cả được export/import hoàn chỉnh, nhất là **secrets**, **job history**, quyền, schema hoặc API của phiên bản khác.

### 13.2. Đánh giá đích

Chọn AAP release được hỗ trợ, thiết kế gateway/authentication, Controller topology, EE, inventory source và mô hình credential tương ứng. Tra tài liệu **đúng version** về migration/upgrade, API endpoints, quyền và khả năng tương thích.

### 13.3. Thử migration trong môi trường cách ly

1. Dựng hoặc cấp môi trường Controller thử nghiệm.
2. Đồng bộ project và inventories vào phạm vi staging/lab, không cấp credential production sớm.
3. Ánh xạ users, teams, RBAC và secret sources.
4. Đối chiếu Job Template, các biến được prompt và workflow branch behavior.
5. Kiểm thử các job đại diện: Linux, Windows, network, cloud, Vault, collection đặc thù.
6. So sánh kết quả và thời gian chạy với môi trường nguồn; ghi nhận những khác biệt về EE, API và connectivity.
7. Chuẩn bị cutover plan, freeze, rollback và các bước thu hồi token/credential cũ.

Đừng xóa AWX ngay khi job đầu tiên trên AAP thành công; cần xác nhận các lịch chạy, webhook, thông báo và hệ thống gọi API thực sự đã chuyển đúng. Nếu hai hệ thống cùng tự động hóa một host, cần tránh **đồng thời ghi cấu hình** từ AWX cũ và Controller mới.

## 14. Những nhầm lẫn phổ biến

**Nhầm lẫn 1: «AWX là bản miễn phí nhưng y hệt Controller».** Không. AWX là dự án upstream, không bảo đảm đồng bộ phát hành/tính năng/API với bản AAP doanh nghiệp cụ thể.

**Nhầm lẫn 2: «Automation Controller chính là toàn bộ Ansible Automation Platform».** Không. AAP bao gồm những thành phần và chức năng khác ngoài Controller.

**Nhầm lẫn 3: «Có UI là không cần hiểu Ansible».** Sai. Inventory, biến, roles, collections, idempotency, check mode và lỗi module vẫn quyết định tính đúng của job.

**Nhầm lẫn 4: «Job successful nghĩa là production hoạt động».** Sai. Phải thêm post-check, kiểm tra từ đường người dùng, version, dependency và metrics.

**Nhầm lẫn 5: «Cùng project và playbook thì chạy đâu cũng giống».** Không. EE, inventory, secret, network, API và thời điểm sync có thể khác.

**Nhầm lẫn 6: «Credential trong Controller tuyệt đối không thể bị lộ».** Sai. RBAC và cơ chế cấp secret giảm rủi ro nhưng code/EE/job/log vẫn nằm trong mô hình tin cậy và cần được bảo vệ.

**Nhầm lẫn 7: «Chuyển AWX sang AAP chỉ cần import database».** Không thể giả định như vậy. Cần kiểm tra khả năng migration, schema, API và phương pháp được phiên bản đích hỗ trợ.

**Nhầm lẫn 8: «Automation Controller chỉ là lịch chạy cron».** Không. Nó quản tập hợp đối tượng automation, phân quyền, credentials, inventories, workflows, job events, API và các hoạt động điều phối khác.

**Nhầm lẫn 9: «AWX dùng được một tính năng thì AAP bản nào cũng có».** Không. Luôn kiểm tra đúng release, subscription và khả năng hỗ trợ.

**Nhầm lẫn 10: «Vì có Controller, không cần CI/CD hoặc Git».** Không. Git review, lint, test, version pinning, artifact provenance và approval vẫn là các gate quan trọng của promotion.

## 15. Một kịch bản vận hành thực tế

Một nhóm DevOps quản lý 120 host Linux/Windows và một số router. Ban đầu mỗi người dùng máy cá nhân để chạy playbook, nên khó biết ai đã đổi cấu hình, dùng inventory nào và lần chạy có kiểm tra hậu triển khai hay không. Nhóm cân nhắc AWX và Automation Controller.

### 15.1. Thử nghiệm với AWX

Nhóm dựng AWX trong lab, kết nối Git project, tạo inventories theo nhóm máy, cấp credentials thử nghiệm, cấu hình EE có collections Windows/network và chạy Job Templates. Nhờ đó nhóm học cách:

- Quản lý một nguồn playbook dùng chung.
- Gắn người/team với quyền Execute trên template thử nghiệm.
- Lưu lịch sử job và kiểm tra host/task bị lỗi.
- Nối apply và verify thành workflow, thử giới hạn host, báo lỗi và dừng triển khai.

Nhóm cũng nhận trách nhiệm tự nâng cấp/operator, bảo vệ database, backup, xử lý sự cố và theo dõi các thay đổi release upstream.

### 15.2. Đánh giá AAP cho vận hành production

Khi triển khai toàn tổ chức, nhóm bổ sung yêu cầu hỗ trợ chính thức, bảo trì dài hạn, tuân thủ nội bộ, quản lý image/collections và khả năng mở rộng vùng mạng. Nhóm đánh giá Automation Controller **trong tổng thể AAP**, không chỉ so sánh nút bấm UI. Quyết định cuối còn phụ thuộc license/subscription, kiến trúc hỗ trợ được chọn, phương án vận hành và năng lực của đội.

### 15.3. Quy trình chung dù chọn sản phẩm nào

~~~text
Review Git change
      |
      v
Build/test EE + static checks
      |
      v
Staging job -> functional verify
      |
      v
Production approval + pre-check
      |
      v
Canary job -> verify -> rollout
      |
      v
Record Job ID + Git SHA + inventory + EE + result
~~~

Giá trị chính của AWX/Controller ở đây là **điều phối và quản trị quy trình**; chất lượng triển khai vẫn dựa vào playbook, inventory đúng, credential được cấp đúng, kiểm tra chức năng và phương án phục hồi.

## 16. Checklist triển khai thực tế

### 16.1. Chọn công cụ

1. Tổ chức cần dự án upstream tự vận hành hay một component trong sản phẩm AAP có hỗ trợ?
2. Các yêu cầu audit, compliance, lifecycle, tính sẵn sàng và support response đã được xác định chưa?
3. Đội có năng lực quản Kubernetes/operator, database, image registry, backup và nâng cấp không?
4. Phiên bản AWX/AAP dự định dùng có tương thích với OS, cluster, collections, EE và API integrations không?
5. Các chi phí sở hữu gồm hạ tầng, vận hành, support, đào tạo và thay đổi quy trình đã được đánh giá chưa?

### 16.2. Chuẩn hóa automation content

1. Playbook/role/template nằm trong Git; review và test trước khi deploy.
2. Ghi Git SHA, image digest, collection versions và các đầu vào quan trọng.
3. Tách inventory staging/production và kiểm soát inventory sync.
4. Tách credentials/Vault IDs và RBAC theo vai trò/môi trường.
5. Dùng EE tin cậy, có dependency và kết nối phù hợp.
6. Định nghĩa Job Template có input validation, limit và verbosity an toàn.

### 16.3. Vận hành và giám sát

1. Kiểm tra sự kiện Job, host failures, lỗi module và kết quả hậu kiểm.
2. Cấu hình thông báo fail và người trực theo mức độ tác động.
3. Bảo vệ log, database, backup và API tokens.
4. Thử phục hồi Controller/AWX trong môi trường kiểm soát.
5. Xác minh workflow staging/approval/production và phương án rollback.
6. Theo dõi năng lực job/execution capacity, network reachability và độ ổn định EE.

## 17. Bài tập thực hành

1. **Vẽ sơ đồ khái niệm:** phân biệt `ansible-core`, AWX, Automation Controller, AAP, EE, inventory và credentials; đánh dấu thành phần chạy playbook, thành phần điều phối và thành phần quản trị nền tảng.
2. **So sánh quyết định chọn:** lập bảng tiêu chí cho một lab 10 host, một startup có 40 host và một tổ chức yêu cầu support/compliance; giải thích lựa chọn thay vì chỉ dựa vào chi phí license.
3. **Tạo Job Template trong lab:** dùng playbook `verify-web.yml`, project Git, inventory và machine credential thử nghiệm; chạy job và quan sát trạng thái/host events.
4. **Thử lỗi EE:** dùng một playbook yêu cầu collection chưa cài trong EE thử nghiệm; ghi nhận lỗi rồi đề xuất cách thêm collection và khóa version.
5. **Phân quyền:** tạo nhóm chỉ được Execute một Job Template staging. Giải thích vì sao không nên đồng thời cấp quyền Edit Project hoặc credential production.
6. **Thiết kế workflow:** mô tả gate `staging apply → staging verify → approval → production canary → verify`, gồm trạng thái lỗi và cách ngừng rollout.
7. **Kiểm tra tính tái hiện:** với một Job đã chạy, liệt kê dữ liệu cần ghi để có thể điều tra: commit, EE digest, inventory source, credential type, job ID, kết quả verify và thời điểm.
8. **Lập kế hoạch migration:** giả sử đang có AWX với hai Organizations, 30 Job Templates và API webhook. Xác định những dữ liệu cần kiểm kê và những điểm phải thử trước khi chuyển sang AAP.

## 18. Câu hỏi tự kiểm tra

**Hỏi:** AWX và Automation Controller có phải chỉ là hai giao diện khác tên cho cùng một bản cài đặt không?

**Đáp:** Không. AWX là dự án upstream nguồn mở; Automation Controller là thành phần sản phẩm của Red Hat AAP. Hai hệ thống có khái niệm tương đồng nhưng vòng đời, hỗ trợ, cách triển khai và tính tương thích theo phiên bản không nhất thiết giống nhau.

**Hỏi:** Có Automation Controller nghĩa là đã có toàn bộ Ansible Automation Platform?

**Đáp:** Không. Controller là một thành phần; AAP còn có các thành phần về EE, nội dung, execution topology, event-driven automation và quản trị nền tảng tùy phiên bản.

**Hỏi:** Một Job Template khác một Job thế nào?

**Đáp:** Job Template là cấu hình cho những lần thực thi có thể tái sử dụng; Job là một lần chạy cụ thể có thời điểm, đầu vào và kết quả riêng.

**Hỏi:** Vì sao cùng Git playbook chạy từ laptop thành công nhưng chạy trên AWX/Controller lại lỗi?

**Đáp:** EE, ansible-core/collections, inventory, credentials, network, CA/proxy hoặc source revision có thể khác nhau. Phải so sánh chính xác môi trường chạy và đầu vào.

**Hỏi:** Có nên xem thành công của Job là bằng chứng ứng dụng đã chạy tốt không?

**Đáp:** Không đủ. Nên kiểm tra service, port, readiness, version, API chức năng và đường đi người dùng theo yêu cầu ứng dụng.

**Hỏi:** Có thể chuyển trực tiếp database AWX sang AAP và coi đó là một nâng cấp được hỗ trợ không?

**Đáp:** Không được giả định. Phải dựa vào hướng dẫn migration/upgrade của phiên bản đích, đánh giá tương thích của dữ liệu, quyền, credentials, API và EE.

**Hỏi:** RBAC và credential store có loại bỏ nhu cầu kiểm tra playbook từ Git không?

**Đáp:** Không. Người có thể sửa code thực thi với credential mạnh vẫn có thể tạo thay đổi hoặc rò rỉ ngoài mục tiêu. Code review, giới hạn quyền và phân tách môi trường luôn quan trọng.

**Ghi nhớ:** **AWX là dự án upstream nguồn mở về điều phối Ansible; Automation Controller là thành phần điều phối trong Red Hat Ansible Automation Platform**, với vòng đời và hỗ trợ sản phẩm doanh nghiệp. Cả hai xây dựng trên các khái niệm playbook, inventory, credential, EE, Job Template và Job, nhưng việc chọn công cụ phải dựa trên **yêu cầu vận hành, hỗ trợ, bảo mật, khả năng tái hiện và kiểm tra kết quả**, không chỉ sự giống nhau của giao diện.
