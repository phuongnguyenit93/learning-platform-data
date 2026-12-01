# Chuyển cấu hình đã kiểm chứng qua staging trước production

Khi dùng Ansible trong CI/CD, mục tiêu không chỉ là tự động chạy `ansible-playbook` sau mỗi lần commit. Điều quan trọng hơn là **đưa đúng thay đổi đã được kiểm chứng ở staging sang production**, có bằng chứng kiểm tra, quyền phê duyệt, phạm vi tác động rõ ràng và đường phục hồi khi sự cố xảy ra. Một playbook chạy thành công trên laptop chưa đủ để chứng minh cấu hình mới phù hợp với môi trường sản xuất.

Bài thuộc chương **Tích hợp CI/CD** của module quản lý cấu hình hạ tầng bằng Ansible. Các kỹ năng về inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault và kiểm tra trước khi áp dụng được ghép thành quy trình phát hành cấu hình nhất quán cho nhiều máy, từ kiểm tra tĩnh qua staging đến production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **promotion** là gì, khác với việc chạy lại một playbook tự do trên production ở điểm nào.
- Xác định **những gì phải giữ bất biến** (Git commit, nội dung playbook/role, phiên bản công cụ, artifact) và **những gì được phép khác theo môi trường** (inventory, hostname, endpoint, secret).
- Thiết kế pipeline gồm kiểm tra tĩnh, kiểm tra thay đổi dự kiến, áp dụng staging, kiểm thử thực tế, phê duyệt và rollout production theo batch.
- Tạo **evidence/gate** để chỉ cho phép triển khai production sau khi staging đạt tiêu chí được định nghĩa trước.
- Viết playbook Ansible có biến đầu vào, hậu kiểm và điều kiện dừng, đồng thời hiểu giới hạn của `--check`, `--diff` và trạng thái task.
- Chuẩn bị kế hoạch phát hiện drift, rollback và quản lý bí mật giữa các môi trường.

## 2. Promotion không phải sao chép nguyên trạng staging sang production

**Promotion** là đưa **cùng một thay đổi nguồn đã được kiểm tra** từ một môi trường sang môi trường tiếp theo, dưới một quy trình kiểm soát rõ ràng. Với Infrastructure as Code và Ansible, thứ được promote chủ yếu là **mã playbook/role/template**, phiên bản collection/Execution Environment và metadata phát hành; không phải toàn bộ file đã render hoặc bí mật của staging.

| Thành phần | Giữ nguyên khi promote? | Lý do |
| --- | --- | --- |
| Git commit của playbook/role/template | **Có** | Bảo đảm đúng nội dung đã review và thử nghiệm |
| Version của collection/ansible-core và EE image | **Có, theo hợp đồng phát hành** | Giảm khác biệt do môi trường thực thi |
| Artifact ứng dụng hoặc package version/digest gắn với lần triển khai | **Có, nếu được triển khai cùng thay đổi** | Không build lại nội dung khác cho production |
| Inventory host của staging và production | **Không** | Hai môi trường có thiết bị, mạng, số host riêng |
| Cấu hình cần khác theo môi trường | **Có thể khác, nhưng phải được kiểm soát** | Hostname, URL, size, port hoặc tham số vận hành khác |
| Mật khẩu/token của staging và production | **Phải tách biệt** | Giới hạn quyền và tác động khi lộ bí mật |
| Quyền phê duyệt và cửa sổ thay đổi | **Khác theo chính sách** | Production thường cần kiểm soát chặt hơn |

Ví dụ cùng template Jinja2 tạo hai file khác nhau:

~~~jinja2
# templates/widget.ini.j2
[service]
environment={{ deploy_environment }}
port={{ widget_port }}
upstream={{ widget_upstream }}
~~~

Ở staging, `widget_upstream` có thể là endpoint thử nghiệm; ở production, nó trỏ tới dịch vụ thật. Điều cần giữ bất biến là **template, logic Ansible và hợp đồng biến**, không phải giá trị endpoint staging. Một lần chạy staging thành công chứng minh mã nguồn phù hợp **với dữ liệu và điều kiện staging đã dùng**; nó không tự chứng minh mọi tham số riêng của production đều đúng.

## 3. Bộ nhận dạng phát hành cấu hình đáng tin cậy

Nên tạo một **configuration release identity** cho mỗi lần thay đổi:

~~~text
Configuration release
  ├── Git commit SHA          : phiên bản playbook/role/template
  ├── Execution Environment  : image digest/phiên bản đã kiểm chứng
  ├── ansible-core           : phiên bản trong EE
  ├── collections/roles      : phiên bản hoặc nội dung đã khóa
  ├── input schema           : các biến cần có và giới hạn hợp lệ
  ├── environment            : staging / production
  ├── inventory reference    : tập host đã duyệt
  ├── test evidence          : static + staging + post-check
  └── approval/change ID     : người và thời điểm cho phép promote
~~~

**Git SHA không phải ảnh chụp toàn bộ kết quả chạy.** Nếu CI tải collection phiên bản mới nhất, chạy image chứa công cụ vừa được cập nhật hoặc đọc template từ branch đang thay đổi, cùng SHA vẫn có thể cho kết quả khác. Cần khóa hoặc ghi lại **toàn bộ thành phần thực thi có ảnh hưởng**.

Ví dụ:

~~~bash
git rev-parse HEAD
ansible --version
ansible-galaxy collection list
~~~

Trong CI thực, dùng commit SHA do job checkout xác nhận (không dùng tên branch như `main` thay cho commit), ghi rõ EE image digest và phiên bản dependency. Nếu quy trình dùng artifact ngoài Git, tham chiếu bằng **digest hoặc version bất biến**; không sử dụng `latest` như một cam kết rằng staging và production chạy cùng nội dung.

## 4. Cấu trúc repository hỗ trợ promote

~~~text
ansible-config/
├── ansible.cfg
├── execution-environment.yml
├── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── web.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
├── playbooks/
│   ├── configure-web.yml
│   ├── verify-web.yml
│   └── templates/
│       └── health.conf.j2
└── ci/
    └── pipeline-definition       # Tên minh họa: cấu hình CI tùy hệ thống
~~~

Mỗi inventory chỉ chứa **đúng những host của môi trường đó**. Nếu chung code với production, không đặt secret production trực tiếp vào Git hoặc cùng nguồn mật khẩu của staging. Khi có nhiều role/collection, các file `requirements.yml` và cấu hình EE trở thành một phần đầu vào cần cố định trong lần promote.

### 4.1. Inventory staging

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    web:
      hosts:
        stage-web01.example.invalid:
          ansible_host: 192.0.2.21
        stage-web02.example.invalid:
          ansible_host: 192.0.2.22
~~~

~~~yaml
# inventories/staging/group_vars/web.yml
---
deploy_environment: staging
widget_port: 18080
widget_upstream: https://api.staging.example.invalid
~~~

### 4.2. Inventory production

~~~yaml
# inventories/production/hosts.yml
---
all:
  children:
    web:
      hosts:
        prod-web01.example.invalid:
          ansible_host: 198.51.100.21
        prod-web02.example.invalid:
          ansible_host: 198.51.100.22
        prod-web03.example.invalid:
          ansible_host: 198.51.100.23
~~~

~~~yaml
# inventories/production/group_vars/web.yml
---
deploy_environment: production
widget_port: 18080
widget_upstream: https://api.example.invalid
~~~

Các địa chỉ và tên miền chỉ dùng cho tài liệu, không trỏ đến hạ tầng thật. Dữ liệu inventory phải được thay bằng tập host được phép, đủ quyền kết nối và có khả năng phục hồi. Chênh lệch giữa staging/production về hostname, upstream hoặc quy mô là chủ đích; nhưng mỗi chênh lệch phải được xem xét như một **đầu vào môi trường có kiểm soát**.

## 5. Những gate cần có trước production

Một pipeline promotion thường đi qua các cổng kiểm soát sau:

| Gate | Hành động | Kết quả cần có |
| --- | --- | --- |
| **G1 – Review nguồn** | Pull request, review playbook/template/biến, kiểm tra quyền | Commit được phê duyệt, không lộ bí mật |
| **G2 – Static checks** | YAML parsing, `ansible-lint`, `--syntax-check`, kiểm tra inventory | Không có lỗi chặn triển khai |
| **G3 – Dự báo thay đổi** | `--check --diff` trên staging khi phù hợp | Phạm vi thay đổi dự kiến đã được hiểu |
| **G4 – Apply staging** | Thực thi cùng commit/EE trên staging | Playbook thành công, không có lỗi nghiêm trọng |
| **G5 – Post-check staging** | Kiểm tra service, port, TLS/API, đúng chức năng | Tiêu chí kỹ thuật và nghiệp vụ đạt |
| **G6 – Approval** | Duyệt bằng chứng, phạm vi host, cửa sổ và rollback | Quyết định cho phép production có dấu vết |
| **G7 – Production pre-check** | Kiểm tra host, drift, dependency, backup, kế hoạch | Đúng điều kiện thực tế để áp dụng |
| **G8 – Canary/rollout production** | Áp dụng theo batch, có health gate | Không có batch lỗi, có bằng chứng kiểm tra sau |
| **G9 – Closure** | Tổng hợp trạng thái, lưu evidence, cập nhật source of truth | Thay đổi được truy vết và có người chịu trách nhiệm |

**Không dùng kết quả `--check` làm điều kiện duy nhất của G4/G5.** Check mode không thực hiện đầy đủ những thay đổi trên host và không xác nhận dịch vụ đã nạp cấu hình mới. Staging phải có **apply thật và post-check thật** trong môi trường được phép.

## 6. Kiểm tra tĩnh và thay đổi dự kiến trước staging

Sau khi checkout đúng commit trong một môi trường Ansible đã khóa dependency:

~~~bash
# Kiểm tra host sẽ bị tác động
ansible-inventory -i inventories/staging/hosts.yml --graph

# Kiểm tra playbook và các rules lint đã được chốt
ansible-lint playbooks/configure-web.yml playbooks/verify-web.yml

# Phân tích cú pháp playbook
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

# Mô phỏng thay đổi trước khi apply (khi module hỗ trợ)
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --check --diff
~~~

`ansible-lint` cần được cài và cấu hình theo policy của dự án. Các lệnh chỉ chạy được khi playbook/template đã tồn tại, các dependencies được cài trong EE/runner và inventory kết nối hợp lệ ở những bước cần tương tác host.

Đọc diff **theo tác động nghiệp vụ**: việc thay một cổng, một ACL hoặc một biến Jinja2 ở template có thể ảnh hưởng nhiều ứng dụng dù diff chỉ một dòng. Lọc các thay đổi ngoài phạm vi, host không mong đợi hoặc biến có giá trị không phù hợp.

**Bảo vệ diff:** `--diff` có thể hiển thị nội dung của file và template, kể cả dữ liệu nhạy cảm. Các task có secret cần thiết kế `no_log: true`, bảo vệ quyền xem log CI và tránh lưu output dưới dạng artifact công khai.

## 7. Ví dụ: kiểm chứng cấu hình web trên staging trước khi đưa sang production

Xét một ví dụ lab dùng Linux có Nginx và `systemd`, kết nối SSH đã sẵn sàng. Mục tiêu là cài **một health endpoint mẫu trên cổng 18080**, không phải deploy ứng dụng thật. Mẫu minh họa cách gắn revision của playbook với một lần áp dụng cấu hình và xác minh hành vi sau reload.

### 7.1. Template dùng chung cho hai môi trường

Tạo `playbooks/templates/health.conf.j2`:

~~~nginx
server {
    listen {{ widget_port }};
    server_name _;

    location = /health {
        default_type text/plain;
        add_header Cache-Control "no-store";
        return 200 "ready";
    }
}
~~~

Đây là endpoint mẫu trả chuỗi cố định để minh họa **sự sẵn sàng của cấu hình Nginx**; nó không chứng minh upstream `widget_upstream` hoặc ứng dụng nghiệp vụ thật hoạt động. Với ứng dụng thực tế, bổ sung readiness/health thực và kiểm tra đường đi end-to-end.

### 7.2. Playbook apply có validation và hậu kiểm cục bộ

Tạo `playbooks/configure-web.yml`:

~~~yaml
---
- name: Cấu hình web và xác nhận thay đổi trên từng host
  hosts: web
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    config_revision: "{{ lookup('ansible.builtin.env', 'CONFIG_REVISION') }}"

  pre_tasks:
    - name: Bảo đảm input của lần promote hợp lệ
      ansible.builtin.assert:
        that:
          - config_revision is match('^[0-9a-fA-F]{40}$')
          - deploy_environment in ['staging', 'production']
          - (widget_port | int) >= 1024
          - (widget_port | int) <= 65535
        fail_msg: "Thiếu revision hoặc biến môi trường không hợp lệ"

  tasks:
    - name: Bảo đảm nginx đã được cài
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Bảo đảm nginx đã chạy
      ansible.builtin.systemd_service:
        name: nginx
        enabled: true
        state: started

    - name: Render cấu hình từ commit đã được duyệt
      ansible.builtin.template:
        src: templates/health.conf.j2
        dest: /etc/nginx/conf.d/widget-health.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Reload nginx

    - name: Kiểm tra cú pháp cấu hình nginx trước reload
      ansible.builtin.command: nginx -t
      changed_when: false

    - name: Áp dụng handler trước khi thử dịch vụ
      ansible.builtin.meta: flush_handlers

    - name: Chờ cổng HTTP trên host
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ widget_port }}"
        timeout: 30

    - name: Kiểm tra response của cấu hình đã áp dụng
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ widget_port }}/health"
        status_code: 200
        return_content: true
        timeout: 5
      register: local_health
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (local_health.status | default(0)) == 200 and
        (local_health.content | default('') | trim) == 'ready'

    - name: Ghi revision của cấu hình sau khi post-check thành công
      ansible.builtin.copy:
        dest: /etc/nginx/widget-config-revision
        content: "{{ config_revision }}\n"
        owner: root
        group: root
        mode: "0644"

  handlers:
    - name: Reload nginx
      ansible.builtin.systemd_service:
        name: nginx
        state: reloaded
~~~

**Phân tích:**

1. `CONFIG_REVISION` phải là một commit SHA 40 ký tự do CI xác nhận sau checkout, không phải một chuỗi do người chạy tùy ý đoán.
2. Inventory quyết định host nào và biến môi trường nào được nạp; template/playbook giữ nguyên cho staging và production.
3. Cấu hình được ghi, rồi `nginx -t` kiểm tra cú pháp trước reload; handler chỉ được gọi khi template thay đổi.
4. `meta: flush_handlers` bảo đảm Nginx áp dụng cấu hình **trước** khi `wait_for` và `uri` kiểm tra.
5. Khi health check đạt, file revision ghi nhận **commit mà playbook này vừa áp dụng thành công theo các phép kiểm tra hiện có**.
6. `serial: 1` kiểm soát tác động theo host; lỗi ở một host ngăn việc tiếp tục theo cấu hình `any_errors_fatal`, nhưng không tự quay lại nội dung cũ.

**Giới hạn quan trọng của mẫu:** `widget-config-revision` là marker vận hành do Ansible ghi, **không phải bằng chứng mật mã** và cũng không thay cho kiểm tra phiên bản ứng dụng thực. Nếu Nginx không include `/etc/nginx/conf.d/*.conf`, hoặc cổng 18080 đã bị dịch vụ khác chiếm, phải điều chỉnh và xác minh trước. Nếu `nginx -t` thất bại sau khi template đã được ghi, tệp trên disk có thể đã thay đổi dù process vẫn chạy config cũ; một playbook sản xuất nên có cơ chế candidate validation, backup có thể phục hồi và runbook rollback được thử nghiệm.

### 7.3. Đặt revision vào quá trình staging

Ví dụ với shell Bash:

~~~bash
# Thực hiện sau khi CI checkout đúng commit muốn phát hành
export CONFIG_REVISION="$(git rev-parse HEAD)"

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

# Giai đoạn staging: áp dụng thật sau khi đã xem diff/phê duyệt
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml
~~~

Chạy lần thứ hai với cùng revision và cùng biến có thể giúp kiểm tra idempotency: khi trạng thái đã đúng, nhiều task nên trả `ok`. Tuy nhiên, cần xem output thực tế của từng module và xác minh những task có thể vẫn `changed` do metadata hoặc điều kiện runtime.

## 8. Playbook verify-only: bằng chứng để cho phép promote

Một bài kiểm tra tách riêng không nên tự sửa cấu hình. Nó có thể chạy sau apply, trong quá trình chờ duyệt production hoặc khi điều tra sự cố.

Tạo `playbooks/verify-web.yml`:

~~~yaml
---
- name: Xác minh cấu hình web của một revision đã kiểm tra
  hosts: web
  gather_facts: false
  serial: 1

  vars:
    config_revision: "{{ lookup('ansible.builtin.env', 'CONFIG_REVISION') }}"

  tasks:
    - name: Đọc revision đã được playbook apply ghi
      ansible.builtin.slurp:
        src: /etc/nginx/widget-config-revision
      register: revision_file

    - name: Xác nhận đúng commit đã áp dụng
      ansible.builtin.assert:
        that:
          - (revision_file.content | b64decode | trim) == config_revision
        fail_msg: "Host chưa ghi nhận đúng revision của lần promote"

    - name: Kiểm tra health từ chính host
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ widget_port }}/health"
        status_code: 200
        return_content: true
        timeout: 5
      register: health
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (health.status | default(0)) == 200 and
        (health.content | default('') | trim) == 'ready'
~~~

Thực thi trên staging:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-web.yml
~~~

**Giải thích giới hạn:** revision marker chỉ chứng minh tệp do automation lưu khi đã đạt health check **của ví dụ**, không xác minh tất cả dependency hoặc tính nguyên vẹn của mỗi file cấu hình. Một playbook thực tế nên kiểm tra dữ liệu cấu hình đã render, service version, ứng dụng và các luồng kết nối quan trọng; có thể bổ sung checksum/config hash hoặc chữ ký từ hệ thống phát hành.

### 8.1. Kiểm tra từ đường đi tương tự người dùng

Kiểm tra localhost thành công chưa chứng minh TLS, DNS, firewall hoặc load balancer hoạt động. Cần thêm phép thử từ bên ngoài host hoặc từ dịch vụ kiểm thử có đường mạng phù hợp:

~~~yaml
# Task chạy trong play dành cho localhost/CI test runner
- name: Thử endpoint HTTPS từ runner được phép
  ansible.builtin.uri:
    url: "{{ public_health_url }}"
    method: GET
    status_code: 200
    validate_certs: true
    timeout: 10
    return_content: true
  register: public_health
  changed_when: false
  retries: 3
  delay: 5
  until: (public_health.status | default(0)) == 200
~~~

`public_health_url` do môi trường cung cấp, ví dụ một URL HTTPS staging thực có chứng chỉ được tin cậy. Task này không thay thế phần cấu hình TLS/LB; nó chỉ là kiểm tra từ vị trí mà runner nhìn thấy. Nếu URL trỏ tới load balancer phục vụ nhiều backend, HTTP 200 chưa chứng minh từng host đã được cập nhật; kết hợp probe theo host, version/config marker và telemetry phù hợp.

## 9. Thiết kế pipeline CI/CD theo các giai đoạn

Luồng tổng thể:

~~~text
Git commit đã review
        |
        v
Static: YAML, lint, syntax, inventory preview
        |
        v
Staging pre-check + --check/--diff
        |
        v
Staging apply đúng commit/EE
        |
        v
Staging post-check: service, API, version, test smoke
        |
      Gate PASS? ---- Không ---> Dừng, báo lỗi, sửa trên branch/commit mới
        |
       Có
        |
        v
Lưu evidence + duyệt production + cửa sổ triển khai
        |
        v
Prod pre-check: drift, quyền, backup, plan, inventory
        |
        v
Prod canary -> post-check -> batch tiếp theo
        |
      Gate PASS? ---- Không ---> Dừng rollout + khôi phục theo runbook
        |
       Có
        |
        v
Ghi nhận release/config revision và đóng change
~~~

Một khai báo pipeline dạng **pseudocode độc lập nhà cung cấp**:

~~~yaml
# Pseudocode - không phải cú pháp chạy trực tiếp của GitHub Actions/GitLab
pipeline:
  source_commit: "<git-sha-da-duyet>"
  execution_environment: "<image-digest-da-khoa>"
  stages:
    - name: validate
      commands: [lint, syntax_check, preview_inventory]
    - name: staging
      commands: [precheck, check_diff, apply, verify, save_evidence]
      require_all_pass: true
    - name: production_approval
      requires: [staging_passed, authorized_approver, change_window]
    - name: production
      commands: [precheck, canary_apply, canary_verify, rollout, verify]
      stop_on_failure: true
~~~

Khi hiện thực vào GitHub Actions, GitLab CI, Jenkins hoặc nền tảng khác, dùng job dependencies/needs để production chỉ được bắt đầu **sau** khi staging hoàn tất thành công; cấu hình environment protection/manual approval theo quyền được tổ chức chấp nhận. Hãy lưu revision, checksum EE, host scope, output kiểm tra đã lọc dữ liệu nhạy cảm và quyết định phê duyệt thành artifact/bản ghi không thể tùy ý sửa.

**Quan trọng với CI nhiều runner:** nếu staging và production chạy trên hai runner khác nhau, phải bảo đảm cả hai checkout **đúng cùng commit** và dùng cùng EE image digest đã được kiểm chứng. Không thực hiện lại `git pull main` sau khi phê duyệt rồi vô tình phát hành một commit khác; không dùng package manager tự nâng phiên bản dependency khi promotion đang diễn ra.

## 10. Khóa quyền và bí mật theo từng môi trường

Một pipeline có thể chạy cùng playbook nhưng phải sử dụng **nguồn bí mật tách biệt**:

| Phạm vi | Runner/job được cấp | Không nên được cấp |
| --- | --- | --- |
| Validate/lint | Quyền đọc repository, toolchain | Mật khẩu host production |
| Staging apply | Inventory staging, credentials staging | Mật khẩu Vault/SSH production |
| Production approval | Quyền xem evidence, phê duyệt change | Secret thô nếu không cần |
| Production apply | Credentials production trong thời gian chạy, inventory production | Quyền sửa các hệ thống ngoài phạm vi change |
| Verify-only | Quyền đọc/kiểm thử tối thiểu | Quyền quản trị rộng nếu không cần |

Ansible Vault có thể mã hóa các biến theo môi trường với Vault ID khác nhau, ví dụ `staging` và `production`. CI cung cấp nguồn mật khẩu đúng môi trường qua secret manager hoặc runner được bảo vệ; không lưu plaintext password trong repository, file requirements hay output của `--diff`.

**Một lưu ý bảo mật quan trọng:** tham số `--extra-vars`/`-e` dễ xuất hiện trong lịch sử lệnh hoặc metadata của job. Chỉ đặt các thông tin **không nhạy cảm** như revision hoặc rollout size trên CLI; mật khẩu/token cần lấy từ nguồn bí mật đáng tin cậy, dùng `no_log: true` và giới hạn quyền xem logs khi task có thể tiết lộ dữ liệu.

Khi dùng Ansible Execution Environment, đường dẫn nguồn mật khẩu có thể tồn tại trên runner nhưng **không tự xuất hiện trong container**. Pipeline phải mount/cấp bí mật theo cơ chế an toàn, bảo đảm dùng đúng Python và collection trong EE; không nhúng bí mật sản xuất vào image.

## 11. Phê duyệt production dựa trên bằng chứng cụ thể

Một quyết định approve hữu ích nên gắn với một thay đổi **có thể xem xét**, chứ không đơn giản là nút «Run»:

- **Identity:** commit SHA, phiên bản Ansible/collections, EE digest, artifact checksum (nếu có).
- **Scope:** inventory production, số lượng host, batch size, nhóm dịch vụ và đối tượng cấu hình thay đổi.
- **Diff:** khác biệt dự kiến sau khi render với biến production; mọi giá trị nhạy cảm đã được che.
- **Staging evidence:** apply log, post-check, kết quả smoke/integration test, chỉ số lỗi/latency và thời điểm chạy.
- **Production readiness:** baseline, drift, backup, capacity, khả năng canary, người xử lý sự cố và lịch change.
- **Recovery:** bản cấu hình trước đó, cách hoàn nguyên, điều kiện dừng và giới hạn rollback.

Staging «đã chạy xanh tuần trước» không đủ nếu lúc đó test trên commit khác, EE image khác hoặc bộ kiểm tra không bao phủ phần thay đổi hiện tại. Mỗi approval phải liên kết với **đúng release identity** được đưa lên production.

Khi code thay đổi sau staging, pipeline phải xử lý đó là **một ứng viên mới**, không sử dụng kết quả test của commit cũ để tuyên bố commit mới đã được kiểm chứng. Thay đổi inventory/biến production ngoài kế hoạch cũng cần review và pre-check mới tương ứng.

## 12. Pre-check production: phát hiện drift trước khi áp dụng

Ngay cả khi cùng mã nguồn, production có thể đang khác staging do sửa tay, package version, số lượng host, chính sách mạng hoặc lần deploy trước thất bại. Vì vậy phải có bước tiền kiểm:

1. **Đúng phạm vi:** đối chiếu inventory, `--list-hosts`, số host và quan hệ HA/load balancer.
2. **Baseline phù hợp:** hệ điều hành, runtime, service, file quan trọng, schema/phiên bản phần mềm đang chạy.
3. **Drift:** thay đổi ngoài source of truth được nhận diện và xử lý, không ghi đè mù.
4. **Kết nối và quyền:** SSH/WinRM/PSRP hoặc network API hoạt động, đường cứu hộ còn sẵn.
5. **Phụ thuộc:** database, DNS, API, ổ đĩa, capacity và monitoring đủ điều kiện.
6. **Recovery:** backup/snapshot có thể phục hồi theo đúng nền tảng, người trực và ngưỡng dừng rõ ràng.

Các lệnh chỉ phạm vi và dự báo:

~~~bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --list-hosts

ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --syntax-check

# Kiểm tra dự kiến với cấu hình production, theo module hỗ trợ
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --check --diff
~~~

Vì playbook mẫu nhận `CONFIG_REVISION` qua biến môi trường của CI, runner phải cấp biến đó ở cả các bước trên. Giá trị này phải khớp chính xác commit đã được duyệt.

**Không tự động bỏ qua drift bằng `force` hoặc task xóa file để «đưa mọi host về chuẩn».** Nếu production có sửa đổi chưa được duyệt, hãy dừng, so sánh với change request và quyết định rõ là giữ, hoàn nguyên hay đưa thay đổi vào source of truth.

## 13. Áp dụng production có kiểm soát: canary, batch và hậu kiểm

Sau approval, chạy một thiết bị/host canary phù hợp thay vì cập nhật mọi máy ngay lập tức. Ví dụ cho Linux web host:

~~~bash
export CONFIG_REVISION="$(git rev-parse HEAD)"

# Chạy canary đã được chỉ định trong change plan
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --limit prod-web01.example.invalid

ansible-playbook -i inventories/production/hosts.yml \
  playbooks/verify-web.yml --limit prod-web01.example.invalid
~~~

Sau khi canary đạt kiểm tra tại host **và** đường người dùng/LB, mở rộng rollout cho tập host còn lại theo kế hoạch. Ví dụ playbook có `serial: 1` nên kiểm soát từng host trong lượt áp dụng, nhưng **không tự drain/rejoin traffic**; phải tích hợp API load balancer, readiness hoặc cơ chế orchestrator nếu uptime là yêu cầu.

Nếu muốn điều khiển cỡ batch, khai báo rõ biến `rollout_serial`, dùng nó trong playbook:

~~~yaml
# Ví dụ thay cho dòng serial: 1 trong playbook áp dụng
serial: "{{ rollout_serial | default(1) }}"
~~~

Với nhiều host, có thể dùng `serial: 1`, `serial: 2` hoặc tỷ lệ phần trăm tùy topology và khả năng phục vụ. **Không triển khai đồng thời các thành viên active/standby** nếu hệ thống yêu cầu tuần tự; `serial` một mình không hiểu topology.

Post-check production nên gồm:

- Service/process, port, config marker, version thực tế của ứng dụng nếu có.
- Readiness và chức năng cốt lõi, bao gồm dependency quan trọng.
- DNS, TLS và API từ một điểm quan sát phù hợp với người dùng.
- Metrics về tỷ lệ lỗi, độ trễ, khả năng tải và alert mới so với baseline.
- Kiểm tra không có host nào bị bỏ sót hoặc vẫn giữ revision ngoài kế hoạch.

Chỉ kết thúc lần promotion khi kết quả theo đúng tiêu chí được định nghĩa trước, không dựa vào việc tất cả task Ansible đã trả màu xanh.

## 14. Khi staging thành công nhưng production thất bại

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Cùng commit nhưng diff production khác dự kiến | Biến/host/group vars hoặc baseline khác | So sánh input, phát hiện drift trước apply |
| Staging khỏe, production không tải được collection | Runner/EE khác phiên bản hoặc thiếu dependencies | So sánh EE digest và collection list |
| Playbook áp dụng được nhưng Nginx không reload | Config xung đột, service manager, handler/lệnh kiểm tra | Xem `nginx -t`, logs, process và config path |
| Mã 200 nhưng route người dùng lỗi | LB, DNS, TLS, firewall, upstream | Kiểm tra từ phía ngoài và từng backend |
| Canary đạt, batch tiếp theo lỗi | Drift một nhóm host, capacity, HA phụ thuộc | Dừng rollout, phân nhóm và điều tra nguyên nhân |
| Job CI thiếu biến bí mật | Secret store, policy môi trường, mount vào EE | Kiểm tra cấp quyền đúng môi trường, không in secret |
| Staging test qua nhưng prod có database schema khác | Phụ thuộc dữ liệu khác, migration chưa tương thích | Pre-check schema và hợp đồng tương thích |
| Chạy lại pipeline sau phê duyệt lại lấy code mới | Checkout branch thay vì SHA | Cố định commit/digest và gắn approval vào identity |
| `--check` qua nhưng deploy thật fail | Check mode không mô phỏng toàn bộ runtime | Dựa vào staging apply/test thật và production canary |
| Tất cả host báo `ok` nhưng config sai revision | Khâu ghi marker hoặc xác minh phiên bản thiếu | Dùng verify-only và đối chiếu release manifest |

Khi lỗi, cần trả lời: lỗi thuộc **nguồn cấu hình**, **biến môi trường**, **môi trường runner**, **host cụ thể**, **phụ thuộc bên ngoài** hay **chính sách rollout**? Phân loại đúng giúp sửa ở source of truth, không tạo thêm drift bằng cách SSH chỉnh tay.

## 15. Phục hồi và rollback trong quá trình promotion

Đổi lại commit hoặc chạy playbook cũ **không luôn đủ** để hoàn nguyên hệ thống. Phải tách ba khía cạnh:

1. **Revert cấu hình được quản lý:** áp dụng nội dung template/role đã biết tốt; xác minh service reload/restart và chức năng.
2. **Khôi phục trạng thái host:** nếu playbook thay package, firewall, user, OS/runtime hoặc service, cần kế hoạch phục hồi các thành phần đó.
3. **Dữ liệu/phụ thuộc:** database migration, external API, queue hoặc secret rotation có thể cần runbook và quyết định nghiệp vụ riêng.

Một quy trình rollback có kiểm soát:

~~~text
Post-check production FAIL
          |
          v
Dừng các host/batch tiếp theo
          |
          v
Xác nhận phạm vi, trạng thái và nguyên nhân
          |
          v
Còn kết nối/quyền phục hồi?
      /                 \
    Có                 Không
     |                   |
     v                   v
Apply bản đã          OOB/console/
biết tốt hoặc         cơ chế cứu hộ,
restore backup        xử lý sự cố
     |
     v
Xác minh config + service + chức năng + traffic
     |
     v
Lưu evidence/incident; không mở rộng rollout
~~~

Nếu dùng `block/rescue`, chỉ xử lý được những lỗi mà Ansible còn điều kiện thực thi; mất kết nối hoặc hỏng quyền quản trị có thể vượt ngoài khả năng chạy task rollback. Ansible không tự hiểu hành vi giao dịch của dịch vụ ngoài host.

Đối với bài mẫu Nginx, backup được `template backup: true` tạo có thể hỗ trợ khôi phục file. Tuy nhiên cần **truy xuất chính xác đường dẫn backup**, kiểm tra nội dung, phục hồi và chạy `nginx -t`/reload cùng health check. Bản file backup không tự đảo ngược package upgrade, firewall rule hoặc thao tác database.

**Đừng biến một lần rollback thành một deploy tự động không được giám sát.** Với production, trigger rollback nên dựa trên mức độ nghiêm trọng, rủi ro dữ liệu, tính tương thích và quyền/phê duyệt đã định nghĩa; nếu rollback không an toàn, ưu tiên dừng, cô lập và xử lý theo runbook.

## 16. Những lỗi thiết kế promotion phổ biến

**Sai lầm 1 – «Staging xanh thì push nhánh main vào production».** Nhánh có thể đã thay đổi giữa hai thời điểm. Hãy promote **đúng Git SHA** và khóa EE/dependency.

**Sai lầm 2 – «Copy file render của staging qua production».** File này có thể chứa URL, host, cổng hoặc secret của staging. Cần render **cùng template/commit** với biến production đã duyệt.

**Sai lầm 3 – «Chỉ cần `--syntax-check` và `--check --diff`».** Chúng không chứng minh restart, kết nối API hoặc chất lượng dịch vụ thực. Phải apply thật ở staging và chạy hậu kiểm.

**Sai lầm 4 – «Production chạy được trên một host tức là mọi host giống nhau».** Drift, phiên bản OS, quyền, dependencies và topology có thể khác. Cần canary/batch, kiểm tra từng nhóm và giới hạn lỗi.

**Sai lầm 5 – «Bí mật staging và production có thể dùng chung cho tiện».** Việc này mở rộng vùng rủi ro khi runner hoặc password bị lộ. Tách nguồn bí mật và quyền truy cập.

**Sai lầm 6 – «CI được phép chạy production là đã được phê duyệt».** Kỹ thuật kết nối thành công không tương đương phê duyệt thay đổi. Cần gate, audit, người quyết định và điều kiện bảo trì.

**Sai lầm 7 – «Chỉ cần đổi symlink/re-run playbook cũ là rollback xong».** Các tác động dữ liệu, package, API và schema có thể không đảo ngược tự động. Cần xác minh dịch vụ sau phục hồi.

**Sai lầm 8 – «Tất cả task có màu xanh nghĩa là release tốt».** Kiểm tra status code, response body, phiên bản, TLS, downstream dependencies và lỗi từ người dùng mới là bằng chứng chức năng.

## 17. Tình huống thực tế

Một đội vận hành 24 web host, chia thành staging và production. Trước đây, mỗi lần cấu hình thay đổi, người vận hành chỉnh template trên laptop rồi chạy ngay playbook production. Một lần thay đổi upstream gây lỗi HTTP 502 vì tên dịch vụ production khác staging; dù playbook báo thành công, giám sát ghi nhận người dùng bị gián đoạn.

Nhóm cải tiến:

1. Mọi thay đổi qua pull request, review, static validation và commit SHA bất biến.
2. CI build/chọn Execution Environment có digest được kiểm soát, chạy lint, syntax và review diff.
3. Dùng đúng commit đó triển khai lên staging, chạy kiểm tra Nginx, readiness, endpoint TLS và một smoke test ứng dụng có database thử nghiệm.
4. Lưu evidence gồm commit, EE digest, inventory, phiên bản artifact và kết quả post-check.
5. Production job chỉ mở sau approval có quyền; pipeline xác thực production variables và pre-check riêng.
6. Triển khai một host canary, kiểm tra qua LB và telemetry, rồi mới rollout các host còn lại theo batch.
7. Nếu một host fail, dừng batch tiếp theo, khôi phục theo runbook và ghi incident; không tự đổi commit để «chữa nhanh» mà bỏ qua lại staging.

Điều quan trọng là nhóm không còn xem staging như một nơi «chạy thử cho có» mà như **nguồn bằng chứng có thể đối chiếu với chính thay đổi được đưa lên production**.

## 18. Bài tập thực hành

1. **Xác định bất biến:** lập bảng giữa Git commit, EE digest, collection version, inventory, URL upstream, Vault ID và mật khẩu. Phân loại thành nhóm giữ nguyên, khác theo môi trường hoặc phải cấp độc lập.
2. **Thiết kế pipeline:** vẽ các gate từ commit đến production; mô tả đầu ra cần lưu và điều kiện fail cho mỗi gate.
3. **Viết inventory:** tạo hai inventory lab với cùng playbook/template nhưng hostname và `widget_upstream` khác; giải thích vì sao không copy file render từ staging.
4. **Thực hành staging:** tạo VM/container lab có Nginx, chạy `--syntax-check`, `--check --diff`, apply và `verify-web.yml` bằng cùng `CONFIG_REVISION`. Ghi nhận giới hạn check mode.
5. **Kiểm thử drift:** sửa tay một tham số trên một host lab rồi thiết kế pre-check phát hiện khác biệt trước production. Đề xuất cách reconcile mà không ghi đè bất ngờ.
6. **Thử lỗi có kiểm soát:** khiến hậu kiểm trả kết quả sai và xác minh pipeline không cho phép production bắt đầu. Mô tả evidence cần thu để điều tra.
7. **Lên kế hoạch canary:** với hai nhóm web sau load balancer và yêu cầu uptime, thiết kế thứ tự drain/verify/rejoin, batch size, tiêu chí dừng và rollback.
8. **Đánh giá bảo mật:** kiểm tra pipeline không để lộ Vault password, token, template có bí mật hoặc output `--diff` nhạy cảm; đề xuất phân quyền runner staging/production.

## 19. Câu hỏi tự kiểm tra

**Hỏi:** Nếu staging pass với commit A, sau đó branch main có commit B, có thể deploy main lên production theo approval của A không?

**Đáp:** Không. Approval và test evidence phải gắn với **đúng commit**. Commit B là thay đổi mới, cần qua các gate tương ứng.

**Hỏi:** Vì sao cùng template lại render ra file khác nhau ở staging và production?

**Đáp:** Vì inventory và biến môi trường có thể khác nhau có chủ đích. Promotion giữ nguyên logic/template, còn dữ liệu theo môi trường phải được kiểm soát và xác minh riêng.

**Hỏi:** `--check --diff` qua có chứng minh cấu hình chạy tốt trong production?

**Đáp:** Không. Đó là phép dự báo thay đổi với giới hạn của module. Staging apply thật, post-check và production canary vẫn cần thiết.

**Hỏi:** Có thể đưa mật khẩu Vault production vào EE image để runner nào cũng deploy được không?

**Đáp:** Không nên. Secret production phải được cấp theo quyền và trong thời gian chạy phù hợp, không đóng gói vào image dùng chung hoặc commit trong Git.

**Hỏi:** Tại sao production cần pre-check khi staging đã được kiểm chứng?

**Đáp:** Vì baseline, host, DNS, dịch vụ phụ thuộc, dữ liệu và quyền trên production có thể khác; staging chỉ chứng minh thay đổi trên trạng thái staging đã đo.

**Hỏi:** Vì sao một task đã hoàn thành không đủ xác nhận promotion?

**Đáp:** Task success không chứng minh cấu hình đã có hiệu lực trên dịch vụ, route người dùng hoạt động hoặc phiên bản hiện hành đúng. Cần post-check kỹ thuật và chức năng tại các điểm quan sát thích hợp.

**Ghi nhớ:** Quy trình **staging → production** an toàn không phải là chạy lại một script vào môi trường lớn hơn, mà là **promote cùng thay đổi nguồn bất biến cùng môi trường thực thi được kiểm soát**, dựa trên staging apply/post-check đã đạt, approval có bằng chứng, production pre-check, rollout từng batch và phương án phục hồi thực tế. Như vậy Ansible mới trở thành công cụ quản lý cấu hình hạ tầng nhất quán thay vì chỉ là phương tiện gửi lệnh từ CI.
