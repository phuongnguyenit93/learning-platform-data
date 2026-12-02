# Thiết lập cron hoặc bộ định thời theo module phù hợp trong Ansible

## 1. Bài toán lập lịch

Máy chủ thường cần chạy công việc theo lịch: sao lưu, dọn file tạm, đồng bộ dữ liệu, làm mới chứng thư hoặc tạo báo cáo. Khi quản lý nhiều máy bằng Ansible, lịch cần được khai báo theo cách có thể áp dụng lại, kiểm tra được và không tạo mục trùng sau mỗi lượt chạy.

Trên Linux, hai cơ chế thường gặp là **cron** và **systemd timer**:

- **Cron** quản lý lịch trong crontab của user hoặc hệ thống. Ansible có module chuyên dụng `ansible.builtin.cron`.
- **systemd timer** là unit của systemd, thường kích hoạt một service unit. Ansible triển khai file `.timer` và `.service` bằng `template` hoặc `copy`, sau đó dùng `ansible.builtin.systemd_service` để nạp lại, enable và start timer.

Cron thích hợp với lịch đơn giản và có độ tương thích rộng. Systemd timer phù hợp khi máy dùng systemd và cần quản lý tác vụ như service, theo dõi trạng thái qua journal, gắn dependency, chạy bù một lịch `OnCalendar` bị lỡ hoặc thêm độ trễ ngẫu nhiên để giảm tải đồng thời.

## 2. Chọn cron hay systemd timer?

| Tiêu chí | Cron | systemd timer |
|---|---|---|
| Định nghĩa lịch | Dòng crontab | Unit `.timer` kích hoạt `.service` |
| Module Ansible | `ansible.builtin.cron` | `template`/`copy` + `ansible.builtin.systemd_service` |
| Nhật ký | Phụ thuộc cron daemon, syslog và script | Trạng thái unit và journal của service |
| Chạy bù lúc máy tắt | Không mặc định chạy bù | Có thể dùng `Persistent=true` với `OnCalendar` |
| Dependency/service | Thường tự xử lý trong script | Có thể dùng dependency và thuộc tính service |
| Điều kiện | Cron implementation hoạt động | Máy đang chạy systemd và hỗ trợ tính năng cần dùng |

Không có lựa chọn chung cho mọi máy. Không cài systemd timer trong container hoặc hệ thống không chạy systemd chỉ để dùng chung một playbook.

~~~mermaid
flowchart TD
    A["Cần chạy tác vụ định kỳ"] --> B{"Managed node có systemd?"}
    B -->|"Không"| C["Cron hoặc scheduler của nền tảng"]
    B -->|"Có"| D{"Cần service unit, journal,<br/>dependency hoặc Persistent?"}
    D -->|"Có"| E["systemd timer + service"]
    D -->|"Không"| F{"Cron là chuẩn vận hành?"}
    F -->|"Có"| G["ansible.builtin.cron"]
    F -->|"Không"| E
    C --> H["Xác minh user, timezone,<br/>môi trường và log"]
    E --> H
    G --> H
~~~

## 3. Quản lý cron bằng module chuyên dụng

### 3.1. Cấu trúc dòng cron

Crontab truyền thống có năm trường:

~~~text
minute hour day month weekday command
~~~

Ví dụ:

~~~cron
15 2 * * * /usr/local/sbin/backup-db
~~~

Lịch này chạy lúc 02:15 mỗi ngày theo cách diễn giải thời gian của cron trên máy đích. Phải xác minh timezone của managed node; không mặc định tất cả máy dùng UTC hoặc cùng giờ địa phương.

| Biểu thức | Ý nghĩa thông dụng |
|---|---|
| `0 * * * *` | Đầu mỗi giờ |
| `30 1 * * *` | Mỗi ngày lúc 01:30 |
| `*/10 * * * *` | Mỗi 10 phút |
| `0 3 * * 0` | Chủ nhật lúc 03:00 trên các cron phổ biến; 0 hoặc 7 thường đại diện Chủ nhật |
| `@reboot` | Khi cron implementation xử lý sự kiện khởi động |

Cron có quy tắc riêng khi đồng thời đặt trường ngày trong tháng và ngày trong tuần. Hãy xem tài liệu cron implementation trên nền tảng thay vì tự suy luận.

### 3.2. Tạo lịch có định danh

Ví dụ playbook `cron-backup.yml`:

~~~yaml
---
- name: Lập lịch sao lưu hằng ngày
  hosts: database
  become: true
  tasks:
    - name: Kiểm tra script sao lưu tồn tại
      ansible.builtin.stat:
        path: /usr/local/sbin/backup-db
      register: backup_script

    - name: Dừng nếu thiếu script
      ansible.builtin.assert:
        that:
          - backup_script.stat.exists
          - backup_script.stat.isreg
        fail_msg: "Không tìm thấy script sao lưu"

    - name: Lập lịch lúc 02:15 cho root
      ansible.builtin.cron:
        name: "backup database"
        user: root
        minute: "15"
        hour: "2"
        job: "/usr/local/sbin/backup-db >> /var/log/backup-db.log 2>&1"
        state: present
~~~

Module `ansible.builtin.cron` quản lý một mục được nhận diện bằng `name` trong crontab của user. Khi chạy lại, module có thể cập nhật mục đã quản lý thay vì nối thêm một dòng mới. Đây là lợi thế idempotent so với dùng `shell` để append vào crontab thủ công.

Ví dụ giả định nhóm `database` có trong inventory, script đã được triển khai và có quyền thực thi, user `root` được phép sở hữu lịch, thư mục log tồn tại và có chính sách xoay vòng. Trong production, cần quản lý cả nội dung script, owner, mode và phụ thuộc; kiểm tra `stat.exists` chỉ là một bước.

### 3.3. Lịch theo ngày hoặc lịch đặc biệt

~~~yaml
- name: Lập lịch báo cáo vào thứ Hai lúc 06:30
  ansible.builtin.cron:
    name: "weekly report"
    user: report
    minute: "30"
    hour: "6"
    weekday: "1"
    job: "/usr/local/bin/weekly-report"
    state: present

- name: Chạy khởi tạo khi boot bằng cron
  ansible.builtin.cron:
    name: "boot initialization"
    user: root
    special_time: reboot
    job: "/usr/local/sbin/initialize-host"
    state: present
~~~

`special_time` hỗ trợ các lựa chọn như `reboot`, `hourly`, `daily`, `weekly`, `monthly` và `yearly`. Kiểm tra tài liệu module theo phiên bản Ansible đang dùng. Với khởi tạo nền tảng, cloud-init hoặc service unit có thể phù hợp hơn.

### 3.4. Môi trường của cron

Cron không chạy trong phiên terminal tương tác. `PATH`, `HOME`, locale, working directory và biến môi trường có thể khác. Dùng đường dẫn tuyệt đối và thiết lập môi trường cần thiết.

~~~yaml
- name: Đặt PATH cho crontab user report
  ansible.builtin.cron:
    name: "PATH"
    env: true
    user: report
    job: "/usr/local/bin:/usr/bin:/bin"
    state: present

- name: Lập lịch báo cáo
  ansible.builtin.cron:
    name: "daily report"
    user: report
    minute: "0"
    hour: "7"
    job: "/usr/local/bin/daily-report"
    state: present
~~~

Với `env: true`, tên biến môi trường đặt tại `name`, giá trị tại `job`. Dòng môi trường áp dụng cho các mục phù hợp phía sau trong cùng crontab. Không đặt token hoặc mật khẩu trực tiếp trong crontab nếu chúng có thể lộ qua cấu hình, backup hoặc log; dùng Vault/secret manager và quyền truy cập phù hợp.

### 3.5. Gỡ một lịch

~~~yaml
- name: Gỡ lịch sao lưu cũ
  ansible.builtin.cron:
    name: "backup database"
    user: root
    state: absent
~~~

Gỡ đúng mục theo định danh. Không dùng `crontab -r` nếu chỉ muốn bỏ một lịch, vì lệnh đó có thể xóa cả các mục do nhóm khác quản lý.

## 4. Quản lý systemd timer bằng unit files

### 4.1. Quan hệ giữa timer và service

Một systemd timer thường kích hoạt một service unit tương ứng. Ví dụ `cleanup.timer` kích hoạt `cleanup.service`: service mô tả **làm gì**, timer mô tả **khi nào chạy**.

~~~mermaid
flowchart TD
    A["systemd quản lý cleanup.timer"] --> B["Đến thời điểm OnCalendar"]
    B --> C["Kích hoạt cleanup.service"]
    C --> D["ExecStart chạy script"]
    D --> E["Exit status và journal"]
    E --> F["Hậu kiểm"]
~~~

Unit cục bộ thường được quản lý ở `/etc/systemd/system/`. Ansible có thể kết xuất unit qua template hoặc triển khai file tĩnh bằng copy.

### 4.2. Service unit

Tệp `templates/cleanup.service.j2`:

~~~ini
[Unit]
Description=Cleanup temporary application files

[Service]
Type=oneshot
User={{ cleanup_user }}
Group={{ cleanup_group }}
ExecStart=/usr/local/sbin/cleanup-app
~~~

`Type=oneshot` phù hợp tác vụ chạy rồi kết thúc. Nếu script chạy lâu, có thể cần `TimeoutStartSec`, `WorkingDirectory`, `EnvironmentFile`, giới hạn tài nguyên và chính sách bảo mật. Không đặt secret trực tiếp trong `ExecStart` vì nội dung lệnh có thể lộ trong thông tin tiến trình hoặc log.

### 4.3. Timer unit

Tệp `templates/cleanup.timer.j2`:

~~~ini
[Unit]
Description=Run application cleanup every day

[Timer]
OnCalendar=*-*-* 03:20:00
Persistent=true
RandomizedDelaySec=5m
Unit=cleanup.service

[Install]
WantedBy=timers.target
~~~

- `OnCalendar=*-*-* 03:20:00`: kích hoạt mỗi ngày lúc 03:20 theo lịch systemd.
- `Persistent=true`: với timer dựa trên thời gian thực như `OnCalendar`, systemd có thể kích hoạt service sau khi timer hoạt động lại nếu đã bỏ lỡ ít nhất một lần lịch trong lúc máy tắt.
- `RandomizedDelaySec=5m`: thêm độ trễ ngẫu nhiên trong giới hạn cấu hình để tránh nhiều máy cùng tạo tải.
- `Unit=cleanup.service`: chỉ định service được kích hoạt.

`Persistent=true` không tạo hàng đợi cho từng mốc lịch bị lỡ. Nó thường chỉ kích hoạt một lần khi phát hiện đã bỏ lỡ ít nhất một lần. Nếu nghiệp vụ cần xử lý đầy đủ backlog, hãy thiết kế cơ chế backlog riêng.

### 4.4. Triển khai và bật timer bằng Ansible

Ví dụ playbook `systemd-cleanup.yml`:

~~~yaml
---
- name: Thiết lập systemd timer
  hosts: app_servers
  become: true
  vars:
    cleanup_user: app
    cleanup_group: app
  tasks:
    - name: Kiểm tra systemd runtime
      ansible.builtin.stat:
        path: /run/systemd/system
      register: systemd_runtime

    - name: Yêu cầu máy đang chạy systemd
      ansible.builtin.assert:
        that:
          - systemd_runtime.stat.isdir | default(false)
        fail_msg: "Host này không chạy systemd"

    - name: Triển khai service unit
      ansible.builtin.template:
        src: templates/cleanup.service.j2
        dest: /etc/systemd/system/cleanup.service
        owner: root
        group: root
        mode: "0644"

    - name: Triển khai timer unit
      ansible.builtin.template:
        src: templates/cleanup.timer.j2
        dest: /etc/systemd/system/cleanup.timer
        owner: root
        group: root
        mode: "0644"

    - name: Nạp lại systemd và bật timer
      ansible.builtin.systemd_service:
        name: cleanup.timer
        daemon_reload: true
        enabled: true
        state: started
~~~

`daemon_reload: true` yêu cầu systemd đọc lại unit files. `enabled: true` bật timer khi khởi động; `state: started` khởi động timer ngay. Đây là ba khía cạnh riêng: file đã được triển khai, manager đã nạp file và timer đã được enable/started.

Ví dụ giả định user/group `app` đã tồn tại, script `/usr/local/sbin/cleanup-app` được triển khai có quyền thực thi, và host thực sự dùng systemd. Hãy kiểm tra script và quyền trước khi bật timer; nếu service gọi file chưa tồn tại, timer vẫn có thể active nhưng job sẽ thất bại lúc kích hoạt.

## 5. Các kiểu trigger systemd timer

| Thuộc tính | Ý nghĩa | Tình huống |
|---|---|---|
| `OnCalendar=` | Lịch theo thời gian thực | Báo cáo theo ngày/tuần |
| `OnBootSec=` | Khoảng thời gian sau boot | Chạy vài phút sau khởi động |
| `OnStartupSec=` | Sau khi systemd manager khởi động | Tác vụ gắn với vòng đời manager |
| `OnUnitActiveSec=` | Từ lần kích hoạt unit trước | Chu kỳ tương đối |
| `OnUnitInactiveSec=` | Từ khi unit inactive | Chờ sau khi tác vụ hoàn tất |
| `Persistent=` | Xử lý lịch OnCalendar bị lỡ | Máy tắt đúng thời điểm đến hạn |
| `RandomizedDelaySec=` | Thêm độ trễ ngẫu nhiên | Giảm tải đồng thời |
| `AccuracySec=` | Khoảng chính xác/gom sự kiện timer | Cân bằng độ chính xác và hiệu quả đánh thức |

Kiểm tra biểu thức lịch:

~~~bash
systemd-analyze calendar "*-*-* 03:20:00"
systemd-analyze calendar "Mon..Fri *-*-* 07:30:00"
~~~

Lệnh phân tích cú pháp lịch không chứng minh timer sẽ chạy trong môi trường thực. Nếu lịch phụ thuộc timezone nghiệp vụ hoặc DST, cần xác minh timezone hệ thống và thử các mốc chuyển giờ. `OnCalendar` dựa trên đồng hồ thời gian thực; `OnUnitActiveSec`/`OnUnitInactiveSec` diễn tả khoảng thời gian tương đối. Không kết hợp nhiều trigger mà chưa hiểu cách chúng tác động.

## 6. Chọn scheduler theo host

Với nhiều hệ điều hành/init system, cần xác minh host trước khi chọn nhánh:

~~~yaml
---
- name: Chọn scheduler cho ứng dụng
  hosts: app_servers
  gather_facts: true
  become: true
  tasks:
    - name: Kiểm tra facts cơ bản
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['system'] is defined
        fail_msg: "Không đủ facts để lựa chọn scheduler"

    - name: Cấu hình cron theo lựa chọn
      ansible.builtin.cron:
        name: "app cleanup"
        user: app
        minute: "0"
        hour: "4"
        job: "/usr/local/sbin/cleanup-app"
        state: present
      when: scheduler_type | default('cron') == 'cron'

    - name: Kiểm tra systemd runtime nếu được chọn
      ansible.builtin.stat:
        path: /run/systemd/system
      register: systemd_runtime
      when: scheduler_type | default('cron') == 'systemd'

    - name: Dừng nếu chọn systemd trên máy không chạy systemd
      ansible.builtin.assert:
        that:
          - systemd_runtime.stat.isdir | default(false)
        fail_msg: "Không thể dùng systemd timer trên host này"
      when: scheduler_type | default('cron') == 'systemd'
~~~

Đây là khung lựa chọn, không phải role hoàn chỉnh. `ansible_facts['system'] == 'Linux'` không đủ chứng minh host đang chạy systemd. Kiểm tra `/run/systemd/system` là một tín hiệu, vẫn cần xác minh service manager và tính năng hỗ trợ. Cron cũng cần daemon tương ứng được cài và hoạt động.

Có thể tổ chức role thành `tasks/cron.yml`, `tasks/systemd.yml` và `tasks/main.yml`. `main.yml` xác thực biến `scheduler_type`, kiểm tra nền tảng và include nhánh phù hợp. Không bật cả cron và systemd timer cho cùng công việc nếu không có lý do rõ ràng; chúng có thể gọi cùng script hai lần.

~~~yaml
- name: Xác minh loại scheduler
  ansible.builtin.assert:
    that:
      - scheduler_type | default('cron') in ['cron', 'systemd']
    fail_msg: "scheduler_type chỉ được là cron hoặc systemd"
~~~

## 7. Timezone, user và môi trường chạy

Cron và `OnCalendar` chịu ảnh hưởng bởi timezone trên managed node và cấu hình liên quan. Khi máy nằm ở nhiều vùng địa lý, thống nhất lịch theo giờ địa phương, timezone nghiệp vụ hoặc UTC nếu phù hợp.

~~~bash
timedatectl status
date
~~~

Các lệnh phụ thuộc hệ thống và có thể không tồn tại trên container tối giản. Không giả định tất cả host có timezone giống control node. Lịch qua DST cần được kiểm tra theo kỳ vọng nghiệp vụ.

Cron chỉ định user bằng tham số `user`; systemd service dùng `User=` và `Group=`. Áp dụng least privilege: tác vụ ứng dụng chạy bằng user ứng dụng nếu không cần root; chỉ dùng root khi thật sự phải truy cập tài nguyên hệ thống; kiểm soát quyền script, cấu hình, thư mục làm việc và log.

Job nền không có môi trường terminal tương tác. Dùng đường dẫn tuyệt đối; thiết lập `PATH`, `HOME`, locale và working directory nếu cần. Systemd service có thể dùng `WorkingDirectory=`, `Environment=` và `EnvironmentFile=`. File môi trường chứa secret cần quyền đọc hạn chế và không lưu trong repository ở dạng plaintext.

## 8. Kiểm tra trạng thái và hậu kiểm

### 8.1. Kiểm tra cron

~~~bash
crontab -u app -l
sudo crontab -l
~~~

Hai lệnh xem crontab của user app và root. Chúng chỉ xác nhận cấu hình lịch, không chứng minh job đã chạy thành công. Cần kiểm tra cron daemon, log theo implementation, output script và dấu hiệu nghiệp vụ.

### 8.2. Kiểm tra systemd timer

~~~bash
systemctl status cleanup.timer
systemctl list-timers --all
systemctl status cleanup.service
journalctl -u cleanup.service --since "today"
~~~

- `systemctl status cleanup.timer`: trạng thái timer và lần kích hoạt tiếp theo nếu có.
- `systemctl list-timers --all`: danh sách timer và lịch dự kiến.
- `systemctl status cleanup.service`: trạng thái service/lần chạy.
- `journalctl -u cleanup.service`: nhật ký service.

`active (waiting)` của timer thường có nghĩa timer đang chờ đến lần kích hoạt kế tiếp, không phải service đang chạy. Timer active cũng không chứng minh lần job gần nhất thành công.

### 8.3. Kiểm tra qua Ansible

~~~yaml
- name: Đọc trạng thái timer
  ansible.builtin.systemd_service:
    name: cleanup.timer
  register: timer_status
  changed_when: false

- name: Hiển thị ActiveState
  ansible.builtin.debug:
    var: timer_status.status.ActiveState
~~~

Cấu trúc kết quả cần được xác nhận theo phiên bản/module. Không giả định mọi trường có sẵn trên mọi nền tảng.

Hoặc dùng lệnh chỉ đọc:

~~~yaml
- name: Kiểm tra timer active
  ansible.builtin.command:
    argv:
      - systemctl
      - is-active
      - cleanup.timer
  register: timer_active
  changed_when: false
  failed_when: timer_active.rc != 0
~~~

Đây chỉ là kiểm tra trạng thái active. Hậu kiểm vẫn cần xác minh service, journal, exit code và dữ liệu đầu ra.

## 9. Idempotence và kiểm soát thay đổi

Không nên append cron bằng shell:

~~~yaml
- name: Thêm cron bằng shell
  ansible.builtin.shell: |
    echo "15 2 * * * /usr/local/sbin/backup-db" >> /etc/crontab
~~~

Mỗi lượt chạy có thể nối thêm dòng. Dùng `ansible.builtin.cron` với `name` ổn định và `state: present` để quản lý một mục.

Kiểm tra trước triển khai:

~~~bash
ansible-playbook -i inventory.ini cron-backup.yml --syntax-check
ansible-playbook -i inventory.ini cron-backup.yml --limit database01 --list-hosts
ansible-playbook -i inventory.ini cron-backup.yml --limit database01 --check --diff
~~~

`--syntax-check` kiểm tra cấu trúc playbook, không xác minh cron daemon. `--list-hosts` cho biết phạm vi host. `--check --diff` ước lượng thay đổi mà module hỗ trợ; không phải mọi task đều mô phỏng đầy đủ. Với systemd unit, cần xem diff nội dung service/timer rồi xác minh unit trên máy đích.

Triển khai theo canary: thử một host, xác minh lịch và user, kích hoạt job có chủ đích trong môi trường an toàn, xem exit status/log/output, rồi mới mở rộng. Không bật lịch đồng loạt toàn fleet trước khi hiểu runtime và khả năng chạy đồng thời.

## 10. Chống chạy chồng, timeout và xử lý lỗi

**Cấu hình lịch idempotent khác với công việc idempotent.** Module cron có thể giữ đúng một mục; systemd module có thể giữ timer enabled/started. Nhưng script vẫn có thể gây trùng dữ liệu hoặc chạy chồng khi lần trước chưa xong.

Ví dụ dùng `flock` trên Linux:

~~~cron
*/10 * * * * /usr/bin/flock -n /run/lock/app-cleanup.lock /usr/local/sbin/cleanup-app
~~~

`flock -n` thử lấy khóa không chờ; nếu tiến trình khác đang giữ khóa, lần gọi mới không chạy phần lệnh. Cách này phụ thuộc tiện ích `flock`, filesystem và quyền đối với file lock. Cần quyết định cách xử lý exit code khi không lấy được khóa.

Với systemd service, có thể đặt `TimeoutStartSec=`. Script vẫn cần chịu được retry và lỗi một phần. Trả mã thoát khác 0 khi tác vụ thực sự thất bại, ghi log có timestamp nhưng không ghi secret, dùng logrotate/journald retention và cảnh báo khi job quá hạn hoặc thất bại liên tiếp.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Cron job không chạy | Daemon không hoạt động, sai crontab, user bị giới hạn | Kiểm tra cron/crond, crontab, log và policy |
| Chạy tay được nhưng cron lỗi | PATH/HOME/working directory khác | Dùng đường dẫn tuyệt đối, thiết lập môi trường |
| Lịch bị nhân bản | Dùng shell append | Quản lý bằng module cron có name |
| Chạy sai giờ | Timezone, DST hoặc cách hiểu trường ngày | Kiểm tra timezone và cron implementation |
| User chạy job có quyền quá cao | Chọn root không cần thiết | Dùng user ứng dụng, cấp quyền tối thiểu |
| Timer không xuất hiện | Sai đường dẫn unit hoặc chưa daemon reload | Xem unit, reload và kiểm tra status |
| Timer active nhưng service lỗi | Script thiếu, quyền sai, dependency chưa sẵn sàng | Xem status, journal và exit code |
| OnCalendar sai cú pháp | Biểu thức không hợp lệ | Dùng systemd-analyze calendar |
| Persistent không chạy từng lần đã lỡ | Persistent không phải backlog queue | Thiết kế backlog riêng nếu cần |
| Nhiều máy cùng tạo tải | Lịch đồng bộ thời điểm | Dùng RandomizedDelaySec hoặc chia đợt |
| Job chạy chồng | Lần trước chưa hoàn tất | Lock, timeout và kiểm soát concurrency |
| Secret lộ trong log | Đưa bí mật vào lệnh/output | Vault/secret manager, hạn chế quyền và no_log |

## 12. Checklist trước production

- [ ] Xác định cron daemon hay systemd thực sự hoạt động trên managed node.
- [ ] Chốt giờ, ngày, timezone, DST, độ trễ và yêu cầu chạy bù.
- [ ] Chọn user ít quyền nhất.
- [ ] Triển khai và kiểm tra script trước khi bật lịch.
- [ ] Dùng `ansible.builtin.cron` hoặc unit files + `ansible.builtin.systemd_service`.
- [ ] Chạy lại playbook để xác minh không nhân bản lịch hoặc tạo thay đổi thừa.
- [ ] Thử canary, kiểm tra log, exit code và output.
- [ ] Đánh giá chạy chồng, timeout, retry và tác động đồng thời.
- [ ] Bảo vệ secrets, file môi trường, backup và log.
- [ ] Hậu kiểm lần chạy gần nhất và cảnh báo khi job quá hạn/thất bại.

## 13. Bài tập thực hành và tự kiểm tra

### Tình huống A — Sao lưu hằng ngày

Bạn cần chạy `/usr/local/sbin/backup-db` mỗi ngày lúc 02:15 bằng user `backup`. Hãy viết task dùng `ansible.builtin.cron` sao cho chạy lại playbook không tạo lịch trùng.

**Gợi ý:** Dùng `name: "backup database"`, `user: backup`, `minute: "15"`, `hour: "2"`, `job` với đường dẫn tuyệt đối và `state: present`. Xác minh script và quyền.

### Tình huống B — Cleanup có chạy bù

Tác vụ chạy mỗi ngày lúc 03:20 trên máy dùng systemd. Nếu máy tắt đúng thời điểm đó, muốn systemd xem xét kích hoạt một lần khi máy hoạt động lại. Hãy đề xuất `.service` và `.timer`.

**Gợi ý:** Service dùng `Type=oneshot`, `User=`, `Group=`, `ExecStart=`; timer dùng `OnCalendar=*-*-* 03:20:00`, `Persistent=true`, `Unit=cleanup.service` và `WantedBy=timers.target`. Persistent không chạy bù riêng từng mốc lịch đã lỡ.

### Tình huống C — Chọn module

1. Sửa một mục crontab có tên của user report.
2. Cài systemd timer và bật nó khi boot.
3. Copy script giống hệt đến nhiều máy.
4. Xác minh timer đang active.

**Gợi ý:** (1) `ansible.builtin.cron`; (2) `template`/`copy` unit files và `ansible.builtin.systemd_service`; (3) `ansible.builtin.copy`; (4) `ansible.builtin.systemd_service` hoặc `systemctl is-active` và đánh giá kết quả.

### Câu hỏi tổng hợp

1. Vì sao append crontab bằng shell không idempotent?
2. `active (waiting)` của timer có chứng minh service lần gần nhất thành công không?
3. Giới hạn của `Persistent=true` là gì?
4. Vì sao phải xác định timezone trên managed node?
5. Làm thế nào giảm quyền của job đang chạy root?
6. Khi nào nên dùng `RandomizedDelaySec` hoặc chia fleet thành nhiều đợt?

**Gợi ý trả lời:** (1) Mỗi lượt chạy có thể nối thêm dòng. (2) Không, timer chỉ đang chờ lần kích hoạt tới. (3) Có thể kích hoạt một lần khi phát hiện lịch OnCalendar đã bị lỡ, không phải hàng đợi mọi lần. (4) Scheduler diễn giải lịch theo timezone của máy đích. (5) Chạy bằng user ứng dụng và cấp quyền tối thiểu. (6) Khi nhiều máy cùng đến hạn có thể gây tải đỉnh.

**Ghi nhớ:** Dùng `ansible.builtin.cron` cho crontab; dùng unit files kết hợp `ansible.builtin.systemd_service` cho systemd timer. Dù chọn cơ chế nào, phải quản lý user/quyền, môi trường, timezone, tính idempotent của cấu hình, chống chạy chồng và hậu kiểm chính tác vụ.
