# Phân biệt cấu hình nền tảng máy chủ và triển khai phiên bản ứng dụng

Một máy chủ đã được cài gói hệ điều hành, tạo tài khoản dịch vụ và cấu hình tường lửa **chưa đồng nghĩa** ứng dụng trên đó đang chạy đúng phiên bản. Ngược lại, đưa một bản ứng dụng mới lên máy **không thay thế** việc bảo đảm máy có runtime, quyền truy cập, thư mục và chính sách bảo mật phù hợp. Trong Ansible, cần hiểu rõ hai luồng công việc: **cấu hình nền tảng máy chủ** (*server baseline*) và **triển khai phiên bản ứng dụng** (*application release deployment*).

Bài học thuộc chương **Triển khai ứng dụng**, trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible: inventory, kết nối host, playbook, module, biến Jinja2, roles, collections, Vault, kiểm tra trước khi chạy và vận hành nhiều máy nhất quán. Chủ đề tập trung vào cách phân định trách nhiệm và phối hợp hai luồng khi triển khai dịch vụ thật.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân loại một thay đổi thuộc **nền tảng máy chủ**, **phiên bản ứng dụng** hay cần phối hợp cả hai.
- Tổ chức playbook/role và biến Ansible theo vòng đời thay đổi.
- Phân biệt cấu hình theo môi trường, artifact theo phiên bản và bí mật cần bảo vệ.
- Triển khai một release có version và checksum rõ ràng, kiểm tra sức khỏe và giới hạn rollout nhiều máy.
- Hiểu điểm mạnh, giới hạn của idempotency, `--check` và rollback.

## 2. Hai mục đích, hai nhịp thay đổi

**Cấu hình nền tảng máy chủ** trả lời: «Máy chủ cần đáp ứng những điều kiện gì để chạy và quản lý ứng dụng an toàn?»

Ví dụ: gói OS, runtime nền, tài khoản hệ thống, thư mục và quyền file, mạng/tường lửa, hệ thống log, monitoring agent và service unit.

**Triển khai phiên bản ứng dụng** trả lời: «Máy/nhóm máy này cần chạy chính xác bản ứng dụng nào, và làm sao đưa bản đó vào phục vụ?»

Ví dụ: nhận version và digest từ CI, tải artifact bất biến, kiểm tra checksum, chuẩn bị một release directory, kích hoạt version, restart/reload theo điều kiện, xác minh sức khỏe và dừng rollout nếu có lỗi.

| Tiêu chí | Nền tảng máy chủ | Phiên bản ứng dụng |
| --- | --- | --- |
| Mục tiêu | Tạo điều kiện chạy ứng dụng | Đưa một release cụ thể vào phục vụ |
| Đối tượng | Host, OS, runtime, user, service unit, network | Artifact, version, checksum, process, traffic |
| Nhịp thay đổi | Tương đối ít, gắn với vòng đời hạ tầng | Thường xuyên, gắn với phát hành phần mềm |
| Đầu vào chính | OS, nhóm host, baseline policy, runtime version | Release version, digest, môi trường |
| Kiểm tra đạt | Host đáp ứng baseline và đúng quyền | Process chạy đúng bản, health check đạt |
| Phương án quay lui | Hoàn nguyên cấu hình hoặc tái tạo host | Chuyển về release đã biết tốt, xử lý traffic |
| Rủi ro | Thay đổi runtime làm hỏng ứng dụng cũ | Lỗi release, downtime, schema không tương thích |

Một nhóm có thể triển khai nhiều release mỗi tuần nhưng chỉ nâng cấp baseline vài lần một quý. Trộn hai luồng làm mỗi lần phát hành trở thành một thay đổi rộng lên OS, khó đánh giá rủi ro và khó quay lui.

## 3. Phân loại công việc thường gặp

| Công việc | Luồng phù hợp | Giải thích |
| --- | --- | --- |
| Tạo user `widget` và thư mục `/var/lib/widget` | Nền tảng | Điều kiện ổn định qua nhiều bản phát hành |
| Cài `ca-certificates`, `tar` và monitoring agent | Nền tảng | Phụ thuộc hệ điều hành và chính sách host |
| Cài runtime Java/Node.js/Python dùng chung trên host | Nền tảng | Nếu runtime được chuẩn hóa và nâng cấp riêng |
| Đóng gói runtime vào container image có digest | Release | Runtime là một phần của artifact được phát hành |
| Cài unit `systemd` với chính sách restart | Nền tảng | Hợp đồng chạy ứng dụng ở host |
| Thay `ExecStart` do định dạng binary đổi | Phối hợp | Cần baseline và release tương thích |
| Tải `widget-1.8.3.tar.gz` theo SHA-256 | Release | Gắn với version cụ thể |
| Đổi symlink `current` và restart ứng dụng | Release | Kích hoạt mã ứng dụng mới |
| Thay firewall, proxy, load balancer route nền | Nền tảng | Chính sách kết nối của hạ tầng |
| Thay API port hoặc config format trong version mới | Phối hợp | Phải bảo đảm bên cung cấp và bên tiêu thụ đồng bộ |
| Đổi token truy cập database | Quản trị bí mật, phối hợp | Cần cập nhật dịch vụ cấp và dịch vụ sử dụng |
| Database schema migration | Phát hành có kế hoạch riêng | Tác động dữ liệu bền vững, rollback khó |
| Kiểm tra `/health` sau kích hoạt | Release | Xác minh ứng dụng mới sẵn sàng |

Quy tắc thực tế: **phân loại theo vòng đời, quyền sở hữu và mức độ gắn với version**, không dựa vào tên module Ansible. Một task `ansible.builtin.template` có thể render unit hệ thống (nền tảng) hoặc cấu hình tương thích một release mới (phát hành).

## 4. Kiến trúc playbook và role tham chiếu

Một dự án Ansible có thể tách hai luồng rõ ràng:

~~~text
ansible-project/
├── ansible.cfg
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
├── playbooks/
│   ├── platform.yml              # Baseline của host
│   └── deploy-widget.yml         # Phiên bản ứng dụng
├── roles/
│   ├── host_baseline/            # OS, user, SSH, logging
│   ├── widget_platform/          # Runtime, layout, service unit
│   └── widget_release/           # Artifact, activation, health check
└── requirements.yml              # Collections/roles cần dùng
~~~

Luồng triển khai:

~~~text
   Inventory + group_vars
             |
             v
       Platform playbook
             |
             v
   Host sẵn sàng chạy ứng dụng
             |
             +-------------------------+
                                       |
  CI build + test                      |
         |                             |
         v                             v
  Artifact + digest  ---------->  Release playbook
                                       |
                                       v
                                Kích hoạt từng host
                                       |
                                Health check đạt?
                                 /           \
                               Có            Không
                               |               |
                               v               v
                         Host kế tiếp     Dừng rollout/
                                         xử lý rollback
~~~

Build artifact một lần trong CI, kiểm tra và công bố **cùng một digest** để dùng ở staging và production. Hạn chế build lại từ mã nguồn riêng trên từng host vì như vậy cùng tên version có thể cho ra binary khác nhau.

## 5. Ví dụ: ứng dụng `widget` chạy trên Linux với `systemd`

Giả sử ứng dụng được phát hành dạng archive:

~~~text
widget-linux-amd64.tar.gz
└── bin/
    └── widget-server    # Binary chạy HTTP trên cổng 8080
~~~

Pipeline build đưa artifact vào kho có đường dẫn gồm version, đồng thời công bố SHA-256. Hệ thống cần:

- Tài khoản `widget` không có shell tương tác.
- Các release tại `/opt/widget/releases/<version>`.
- `/opt/widget/current` trỏ tới release đang phục vụ.
- Unit `systemd` dùng `/opt/widget/current/bin/widget-server`.
- Nhiều host được cập nhật theo batch và chỉ tiếp tục khi health check đạt.

Đây là ví dụ cho Linux có `systemd`; trên container/Kubernetes, việc kích hoạt và kiểm tra phiên bản có công cụ khác. Giả định kết nối SSH, interpreter Python phục vụ Ansible và quyền `become` đã được chuẩn bị trước.

### 5.1. Inventory và cấu hình theo môi trường

Ví dụ `inventories/staging/hosts.yml`:

~~~yaml
---
all:
  children:
    widget_servers:
      hosts:
        app01.example.invalid:
          ansible_host: 192.0.2.11
        app02.example.invalid:
          ansible_host: 192.0.2.12
~~~

Địa chỉ `192.0.2.0/24` và tên miền `.invalid` chỉ để minh họa, không phải máy chủ thật. Tệp `inventories/staging/group_vars/widget_servers.yml`:

~~~yaml
---
widget_listen_port: 8080
widget_health_path: /health
widget_artifact_base_url: https://artifacts.example.invalid/widget
~~~

Các biến dùng chung cho host có thể đặt ở `group_vars`. Secret như database password hay API token phải dùng Ansible Vault/secret manager với quyền hạn phù hợp, không đưa vào URL artifact hoặc tham số CLI dễ lưu trong log.

### 5.2. Playbook cấu hình nền tảng

Ví dụ `playbooks/platform.yml`:

~~~yaml
---
- name: Chuẩn bị nền tảng chạy widget
  hosts: widget_servers
  become: true
  gather_facts: true

  tasks:
    - name: Cài công cụ OS cần thiết
      ansible.builtin.package:
        name:
          - ca-certificates
          - tar
        state: present

    - name: Tạo service account
      ansible.builtin.user:
        name: widget
        system: true
        create_home: false
        shell: /usr/sbin/nologin
        state: present

    - name: Tạo thư mục chứa release
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - /opt/widget
        - /opt/widget/releases

    - name: Tạo thư mục dữ liệu của ứng dụng
      ansible.builtin.file:
        path: /var/lib/widget
        state: directory
        owner: widget
        group: widget
        mode: "0750"

    - name: Cài systemd unit ổn định qua các release
      ansible.builtin.copy:
        dest: /etc/systemd/system/widget.service
        owner: root
        group: root
        mode: "0644"
        content: |
          [Unit]
          Description=Widget application
          After=network-online.target

          [Service]
          Type=simple
          User=widget
          Group=widget
          WorkingDirectory=/var/lib/widget
          ExecStart=/opt/widget/current/bin/widget-server --port 8080
          Restart=on-failure
          RestartSec=3

          [Install]
          WantedBy=multi-user.target
      notify: Reload systemd

  handlers:
    - name: Reload systemd
      ansible.builtin.systemd_service:
        daemon_reload: true
~~~

Playbook chuẩn bị **điều kiện chạy**, chưa khởi động ứng dụng: đường dẫn `current` có thể chưa tồn tại trước lần deploy đầu tiên. Khi dùng thật, cấu hình `--port` nên được render từ biến đầu vào đã kiểm tra, và cần quản lý tường lửa/reverse proxy, quyền file cũng như những package phụ thuộc chính xác cho distro.

Lần cài đặt đầu chạy platform trước release; các lần nâng cấp OS/runtime về sau có thể được kiểm tra và áp dụng theo nhịp riêng, sau khi xác minh tương thích với phiên bản đang chạy.

### 5.3. Playbook triển khai version

Ví dụ `playbooks/deploy-widget.yml`:

~~~yaml
---
- name: Đưa widget release vào phục vụ theo từng host
  hosts: widget_servers
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    widget_release_dir: "/opt/widget/releases/{{ widget_version }}"
    widget_archive: "/var/tmp/widget-{{ widget_version }}.tar.gz"
    widget_artifact_url: >-
      {{ widget_artifact_base_url }}/{{ widget_version }}/widget-linux-amd64.tar.gz

  tasks:
    - name: Xác thực dữ liệu nhận từ release manifest
      ansible.builtin.assert:
        that:
          - (widget_version | default('')) is match('^[0-9]+[.][0-9]+[.][0-9]+$')
          - (widget_sha256 | default('')) is match('^[0-9a-fA-F]{64}$')
        fail_msg: "Cần widget_version dạng x.y.z và SHA-256 hợp lệ"

    - name: Tải artifact và đối chiếu SHA-256
      ansible.builtin.get_url:
        url: "{{ widget_artifact_url }}"
        dest: "{{ widget_archive }}"
        checksum: "sha256:{{ widget_sha256 }}"
        mode: "0644"

    - name: Tạo thư mục release của phiên bản
      ansible.builtin.file:
        path: "{{ widget_release_dir }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Giải nén release
      ansible.builtin.unarchive:
        src: "{{ widget_archive }}"
        dest: "{{ widget_release_dir }}"
        remote_src: true
        creates: "{{ widget_release_dir }}/bin/widget-server"

    - name: Kích hoạt phiên bản mới
      ansible.builtin.file:
        src: "{{ widget_release_dir }}"
        dest: /opt/widget/current
        state: link
        force: true
        follow: false
      notify: Restart widget

    - name: Chạy handler restart trước health check
      ansible.builtin.meta: flush_handlers

    - name: Đảm bảo service được khởi động
      ansible.builtin.systemd_service:
        name: widget
        enabled: true
        state: started

    - name: Chờ socket lắng nghe
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: 8080
        timeout: 60

    - name: Kiểm tra sức khỏe ứng dụng
      ansible.builtin.uri:
        url: "http://127.0.0.1:8080{{ widget_health_path }}"
        status_code: 200
        return_content: false
      register: widget_health
      retries: 10
      delay: 3
      until: (widget_health.status | default(0)) == 200

  handlers:
    - name: Restart widget
      ansible.builtin.systemd_service:
        name: widget
        state: restarted
~~~

Các bước đáng chú ý:

1. `widget_version` và `widget_sha256` do pipeline phát hành cung cấp; digest phải được kiểm chứng từ nguồn artifact đáng tin cậy.
2. `get_url` tải đúng artifact và từ chối nội dung có checksum khác.
3. Mỗi version dùng một thư mục riêng, giúp giữ lại các release cũ để xem xét rollback.
4. Symlink `current` chọn bản đang chạy; thay symlink sẽ thông báo handler restart.
5. `meta: flush_handlers` thực thi restart **trước** `wait_for`/`uri`. Nếu để handler chạy cuối play, health check có thể kiểm tra process cũ.
6. `serial: 1` triển khai tuần tự; `any_errors_fatal: true` giúp dừng rollout khi có lỗi, nhưng không tự hoàn nguyên host đã cập nhật.

Chạy minh họa:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/deploy-widget.yml \
  -e widget_version=1.8.3 \
  -e widget_sha256=<sha256-64-ky-tu-da-kiem-chung>
~~~

Chuỗi `<sha256-64-ky-tu-da-kiem-chung>` là placeholder, phải thay bằng checksum 64 ký tự hex của đúng artifact. Với PowerShell, dùng lệnh một dòng hoặc ký tự nối dòng phù hợp thay vì `\\` của Bash.

**Giới hạn của mẫu:** artifact cần chứa file thực thi ở `bin/widget-server`; quyền thực thi và kiến trúc CPU phải đúng. `unarchive` dùng `creates` chỉ là cách đơn giản tránh giải nén lại, nhưng file có thể xuất hiện từ lần giải nén dở dang. Môi trường sản xuất nên giải nén vào thư mục staging riêng, kiểm tra đầy đủ và chỉ đánh dấu hoàn tất sau khi xác minh toàn bộ release. Kiểm tra `127.0.0.1` chưa chứng minh ứng dụng truy cập được từ load balancer hay người dùng cuối.

## 6. Idempotency ở hai luồng có ý nghĩa gì?

Với baseline, `ansible.builtin.user` và `ansible.builtin.package` mô tả **trạng thái cần có**. Chạy lại khi host đã đúng trạng thái thường không gây thay đổi.

Với release, nếu `/opt/widget/current` đã trỏ đúng `/opt/widget/releases/1.8.3`, task `file` không cần đổi symlink; handler restart không được gọi từ task này. Ngược lại, đổi `widget_version` sẽ chuyển symlink và kích hoạt phiên bản khác.

Tuy nhiên, **idempotency không đồng nghĩa với phát hành an toàn**:

- Artifact bị ghi đè dù giữ nguyên tên version làm nội dung khó dự đoán. Nên phát hành artifact bất biến và xác thực bằng digest.
- Một task `shell: systemctl restart widget` chạy vô điều kiện sẽ restart mọi lần, kể cả khi không đổi version.
- Một playbook báo `ok` hoặc `changed` chưa chứng minh API hoạt động đúng nghiệp vụ.
- Database migration, queue consumer hoặc tác động ngoài hệ thống có thể tiếp tục thay đổi trạng thái dù Ansible đã hoàn thành.

Ansible kiểm soát thao tác cấu hình; tiêu chí **release thành công** còn cần health checks, logs, metrics và kiểm tra chức năng.

## 7. Phân biệt artifact, config và secret

| Nhóm dữ liệu | Ví dụ | Nơi quản lý phù hợp |
| --- | --- | --- |
| Baseline host | OS user, runtime, thư mục, giới hạn tài nguyên | Inventory, group/host vars, roles nền tảng |
| Release metadata | Version `1.8.3`, artifact URL, checksum/digest | CI/CD, manifest phát hành, release role |
| Cấu hình theo môi trường | DB hostname, port, feature flags | Inventory hoặc hệ thống cấu hình được kiểm soát |
| Secret | DB password, API token, private key | Ansible Vault hoặc secret manager với quyền tách biệt |

Một artifact **được build một lần** có thể đi qua nhiều môi trường; các tham số theo staging/production được cấp riêng. Nếu build lại binary khác nhau cho mỗi môi trường mà vẫn dùng chung version, khó kiểm toán và rollback.

Không đưa mật khẩu vào artifact, repository, lệnh shell được log, output `debug` hoặc bản diff cấu hình. Các task đọc/render bí mật cần đánh giá việc sử dụng `no_log: true` và quyền truy cập file đã triển khai. Vault bảo vệ dữ liệu ở trạng thái lưu trữ, nhưng không tự che plaintext do playbook in ra khi chạy.

## 8. Triển khai nhiều host: rolling, canary và blue/green

**Rolling deployment** thay đổi từng host hoặc từng nhóm nhỏ. Trình tự điển hình:

~~~text
Host 1: Rút khỏi LB -> Triển khai -> Health check -> Cho nhận traffic
Host 2: Rút khỏi LB -> Triển khai -> Health check -> Cho nhận traffic
Host 3: Rút khỏi LB -> Triển khai -> Health check -> Cho nhận traffic
~~~

`serial: 1` giúp giới hạn số host thực thi trong một batch nhưng **không tự rút host khỏi load balancer**. Phải dùng module/API của LB để drain/rejoin và kiểm soát đủ capacity phục vụ người dùng trong lúc nâng cấp.

**Canary** đưa một phần nhỏ traffic vào version mới và so sánh error rate/latency trước khi mở rộng; **blue/green** chuẩn bị cả cụm cũ và cụm mới rồi chuyển traffic khi đạt tiêu chí. Ansible có thể chuẩn bị máy và điều phối API, nhưng cơ chế traffic routing phụ thuộc hạ tầng phục vụ.

Rolling/canary chỉ an toàn nếu các version cũ/mới và database/API cùng tồn tại tương thích trong giai đoạn chuyển tiếp. Nếu ứng dụng dùng session lưu cục bộ, cần giải pháp duy trì trạng thái khi chuyển host.

## 9. Rollback phiên bản và giới hạn

Nếu release `1.8.2` vẫn tồn tại, có thể chạy lại playbook với version và digest của `1.8.2` để cập nhật `current`, restart và kiểm tra sức khỏe:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/deploy-widget.yml \
  -e widget_version=1.8.2 \
  -e widget_sha256=<sha256-thuc-te-cua-1.8.2>
~~~

Phải giữ release manifest/digest trước đó và có quyền đọc artifact cũ. Rollback symlink hoặc container digest chỉ đảo **mã đang chạy**; nó không tự đảo ngược:

- Database schema/data migration đã thực hiện.
- Giao dịch gửi tới hệ thống khác, job nền, queue message đã xử lý.
- Secret, API contract, cấu hình, OS/runtime đã nâng cấp không tương thích với bản cũ.
- Traffic/session và dữ liệu đã được ghi bởi version mới.

Với database, nên thiết kế migration theo hướng **expand–migrate–contract**, hỗ trợ tồn tại song song các phiên bản khi cần; có kế hoạch backup/restore hoặc forward fix và kiểm tra kỹ trước khi thu hẹp schema.

## 10. Kiểm tra trước mỗi loại thay đổi

### 10.1. Kiểm tra nền tảng

Trước khi áp dụng baseline, đối chiếu inventory, OS/distro, package, runtime, quyền user, firewall, connection và dịch vụ đang chạy. Lệnh tham khảo:

~~~bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/platform.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/platform.yml --check --diff
~~~

`--syntax-check` kiểm tra các vấn đề cú pháp/khả năng phân tích playbook; `--check --diff` mô phỏng thay đổi ở các module hỗ trợ, không chứng minh mọi thay đổi sẽ chạy thành công. Hãy kiểm tra trên staging hoặc tập host đại diện trước.

### 10.2. Kiểm tra release

Trước khi deploy, xác minh version/digest, kết quả build/test/scan, khả năng tương thích với runtime và schema, health endpoint, batch size, kế hoạch xử lý lỗi/rollback. Kiểm tra cú pháp:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-widget.yml \
  -e widget_version=1.8.3 \
  -e widget_sha256=<sha256-64-ky-tu-da-kiem-chung> \
  --syntax-check
~~~

Với playbook release, `--check` có giới hạn: task mô phỏng tạo thư mục/tải artifact có thể không tạo điều kiện để task sau chạy, đặc biệt ở lần cài đầu. Cần triển khai thử có kiểm soát trong môi trường tương đương. `--diff` có nguy cơ lộ nội dung template chứa secret; bảo vệ output phù hợp.

## 11. Khi hai luồng bắt buộc phối hợp

Có những thay đổi không thể tách hoàn toàn. Ví dụ `widget 2.0` yêu cầu runtime và cổng mới:

1. Kiểm tra mức độ tương thích giữa runtime cũ/mới và khả năng chạy song song.
2. Chuẩn bị baseline hoặc nhóm host mới đáp ứng runtime mới; thêm cổng/tuyến mạng mới trước.
3. Kiểm tra version hiện hành còn chạy được trên baseline trong giai đoạn chuyển tiếp.
4. Triển khai `widget 2.0` theo canary/batch, kiểm tra endpoint và quan sát metrics.
5. Chuyển traffic, giữ đường quay lui rồi mới loại bỏ cổng/runtime cũ khi an toàn.

Nếu runtime mới không tương thích với version cũ, nâng OS package tại chỗ rồi mới deploy có thể gây downtime. Khi đó dựng nhóm host mới hoặc đóng gói runtime cùng container image có thể phù hợp hơn.

Tương tự, thay database schema phải thiết kế thứ tự tương thích cho cả bản cũ và bản mới. Không nên coi việc «Ansible chạy xanh» là đủ để kết luận quá trình thay đổi đã an toàn.

## 12. Chẩn đoán lỗi theo đúng lớp

| Triệu chứng | Nghi ngờ | Cách xử lý |
| --- | --- | --- |
| Không SSH/become được | Kết nối, baseline | Inventory, user, key, quyền, network |
| Không tìm thấy module | Ansible collection/EE | FQCN, collection paths, phiên bản |
| Thiếu `tar`, user hoặc thư mục | Baseline | Role OS package, user, file permissions |
| URL artifact lỗi hoặc SHA-256 sai | Release | Artifact repository, manifest, digest |
| Không có `current/bin/widget-server` | Release/contract artifact | Layout archive, giải nén, symlink, executable bit |
| Unit `systemd` còn `ExecStart` cũ | Baseline/phối hợp | Template unit, `daemon_reload`, restart |
| Service active nhưng `/health` thất bại | Release hoặc phụ thuộc | Logs, DB/API, config, startup time |
| Một nhóm host chạy, nhóm khác lỗi | Drift baseline | OS/runtime/package versions, host vars |
| Rollback binary nhưng DB không tương thích | Phối hợp/schema | Migration contract, quy trình khôi phục |
| Deploy báo thành công nhưng khách hàng lỗi | Quan sát vận hành | Kiểm tra end-to-end, traffic, metrics, logs |

Để sửa một cách bền vững, ghi lại **host, expected version, observed version, lỗi cụ thể và trạng thái baseline**. Sửa từ nguồn biến/playbook/manifest để các lần chạy tiếp theo hội tụ; hạn chế SSH sửa tay từng máy làm tăng drift.

## 13. Thực hành tốt khi tổ chức Ansible

- **Tách role theo trách nhiệm:** `host_baseline` quản OS, `widget_platform` quản runtime/unit/layout; `widget_release` quản version/artifact/activation/health. Có thể khai báo hợp đồng biến bằng `meta/argument_specs.yml`.
- **Version và digest bất biến:** kiểm tra checksum, ghi lại artifact đã triển khai và không ghi đè nội dung cùng version.
- **Chỉ cấp quyền cần thiết:** `become` cho thay đổi cần đặc quyền; ứng dụng chạy bằng service account hạn chế quyền; bảo vệ file bí mật.
- **Theo dõi version thực tế:** kiểm tra endpoint version, log, metrics hoặc trạng thái tiến trình. Symlink đúng chưa bảo đảm process đã restart đúng.
- **Giảm phạm vi ảnh hưởng:** thử staging, đặt `serial`/ngưỡng dừng, phối hợp drain/rejoin traffic trước khi đi rộng.
- **Chọn orchestration phù hợp:** với Kubernetes, deployment controller, readiness probe và rollout API quản nhiều phần vòng đời app; Ansible vẫn có thể chuẩn bị cluster, quản cấu hình hoặc gọi API tương ứng.

## 14. Tình huống thực tế: hậu quả khi trộn hai luồng

Đội vận hành dùng một playbook vừa nâng runtime/OS package, vừa đổi firewall, vừa tải `widget 1.9.0` và restart đồng loạt 12 máy. Sau khi một số host đã cập nhật, lỗi tương thích với runtime mới xuất hiện. Quay lại artifact `1.8.3` vẫn không cứu được service vì baseline trên các máy đó đã đổi.

Phương án cải tiến: tách nâng runtime thành thay đổi **nền tảng** có kiểm tra compatibility riêng; kiểm thử cả `1.8.3` và `1.9.0` trên baseline mới hoặc dựng host mới nếu không thể chạy song song. Sau đó triển khai artifact `1.9.0` theo batch có health checks, giữ digest bản cũ và kế hoạch rollback tính cả DB, config và traffic.

Khi hai nhịp thay đổi được kiểm soát riêng, nhóm biết rõ **cần quay lui phiên bản, cấu hình nền hay cả hai** nếu có sự cố.

## 15. Bài tập thực hành

1. **Phân loại:** Với tạo user, cài `nginx`, thay proxy port, tải artifact `v2.3.1`, đổi symlink, chạy migration và kiểm tra `/health`, hãy phân vào baseline/release/phối hợp và giải thích.
2. **Thiết kế role:** Xác định input, task, output và điều kiện tiền đề của `host_baseline`, `widget_platform` và `widget_release`. Đề xuất tham số `widget_version`, `widget_sha256`.
3. **Triển khai thử:** Với host/VM và artifact thử nghiệm không chứa bí mật, chạy playbook nền tảng rồi release, kiểm tra service, symlink và endpoint.
4. **Kiểm tra idempotency:** Chạy lại cùng version, ghi nhận task `ok`/`changed` và handler; sau đó đổi version và giải thích sự khác biệt.
5. **Thử lỗi:** Cung cấp SHA-256 sai hoặc artifact không có binary; xác minh rollout dừng. Đề xuất cách bổ sung staging directory, kiểm tra nội dung và marker hoàn tất để tránh giải nén dở dang.
6. **Lên kế hoạch tương thích:** Nếu version mới đổi runtime, port và schema database, hãy vẽ thứ tự chuẩn bị nền tảng, deploy, chuyển traffic, kiểm tra và khôi phục.

## 16. Câu hỏi tự kiểm tra

**Hỏi:** Đã cài OS package và systemd unit thành công thì ứng dụng đã được triển khai chưa?

**Đáp:** Chưa chắc. Host mới đạt điều kiện chạy; vẫn cần artifact/version, bước kích hoạt và kiểm tra ứng dụng.

**Hỏi:** Vì sao không đặt version ứng dụng cố định trong role baseline?

**Đáp:** Vì release có vòng đời thay đổi nhanh hơn baseline; tách ra giúp deploy và rollback độc lập.

**Hỏi:** `serial: 1` đủ để đạt zero-downtime?

**Đáp:** Không. Còn cần đủ capacity, cơ chế drain/rejoin traffic, readiness, kiểm soát session và khả năng tương thích bản cũ/mới.

**Hỏi:** Rollback symlink có khôi phục toàn bộ hệ thống?

**Đáp:** Không. Nó chỉ thay code đang chạy; dữ liệu, database migration, secret, traffic và thay đổi OS có thể vẫn ở trạng thái mới.

**Ghi nhớ:** **Cấu hình nền tảng máy chủ** tạo điều kiện cho ứng dụng chạy ổn định; **triển khai phiên bản ứng dụng** chọn, kích hoạt và xác minh một release cụ thể. Tách trách nhiệm, nhịp thay đổi, kiểm tra sức khỏe và kế hoạch rollback trong Ansible giúp vận hành nhiều host nhất quán và giảm rủi ro khi phát hành.
