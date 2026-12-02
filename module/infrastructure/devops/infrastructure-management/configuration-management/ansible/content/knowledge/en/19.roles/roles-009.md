# Thiết kế role Ansible hỗ trợ nhiều hệ điều hành có giới hạn rõ ràng

Trong quản lý cấu hình hạ tầng, cùng một nhiệm vụ như đồng bộ thời gian, cấu hình web server hoặc cài agent giám sát thường phải chạy trên nhiều bản phân phối Linux. Một role Ansible tốt cho phép tái sử dụng cùng giao diện cấu hình trên các máy khác nhau, nhưng **không nên tự nhận hỗ trợ mọi hệ điều hành**. Tên gói, đường dẫn tệp, tên dịch vụ, hệ thống quản lý dịch vụ, kho phần mềm và chính sách bảo mật có thể khác nhau; đoán sai dễ dẫn tới cấu hình lỗi hoặc thay đổi ngoài ý muốn.

Bài học thuộc chương **Roles** trong mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nó mở rộng kiến thức về inventory, kết nối, playbook, module, biến/Jinja2 và tổ chức role để triển khai nhất quán trên nhiều máy. Trọng tâm là **thiết kế hợp đồng hỗ trợ rõ ràng, tách khác biệt giữa các hệ điều hành và dừng có thông báo khi gặp nền tảng chưa được kiểm chứng**.

Sau khi học, bạn có thể:

- Xác định ma trận hệ điều hành/phiên bản mà role thực sự hỗ trợ, cùng các điều kiện tiên quyết.
- Phân biệt **biến cấu hình công khai** của role với **dữ liệu triển khai nội bộ** theo hệ điều hành.
- Sử dụng facts để xác định nền tảng và chọn package, service, đường dẫn cấu hình tương ứng.
- Viết role tự chứa với `defaults`, `vars`, `tasks`, `templates`, `handlers` và từ chối môi trường không hỗ trợ ngay từ đầu.
- Lập kế hoạch kiểm tra idempotency, check mode và triển khai canary trước khi vận hành nhiều máy.

## 1. Vì sao “hỗ trợ nhiều OS” cần có ranh giới?

Giả sử công ty có máy chạy Debian, Ubuntu và Rocky Linux. Cùng ứng dụng Chrony phục vụ đồng bộ thời gian, nhưng đường dẫn cấu hình và tên đơn vị dịch vụ có thể khác:

| Nền tảng dự kiến | Gói | Tệp cấu hình | Dịch vụ systemd |
| --- | --- | --- | --- |
| Debian 12 | `chrony` | `/etc/chrony/chrony.conf` | `chrony` |
| Ubuntu 22.04 LTS, 24.04 LTS | `chrony` | `/etc/chrony/chrony.conf` | `chrony` |
| Rocky Linux 9 | `chrony` | `/etc/chrony.conf` | `chronyd` |
| AlmaLinux 9 | `chrony` | `/etc/chrony.conf` | `chronyd` |

Đây là **ma trận hỗ trợ của ví dụ**, không phải tuyên bố mọi phiên bản của các bản phân phối đều tương thích. Đường dẫn và tên dịch vụ cần được xác thực lại bằng thử nghiệm trên image thực tế mà tổ chức sử dụng.

Role sẽ chỉ hỗ trợ các nền tảng trong bảng, với những giả định:

1. Host đích là Linux và dùng **systemd**.
2. Play có `gather_facts: true` để đọc được thông tin hệ điều hành.
3. Host có Python/SSH và quyền `become` phù hợp để cài gói và ghi tệp hệ thống.
4. Gói `chrony` tồn tại trong các repository **đã cấu hình**; role này không tự thêm repository.
5. Các NTP pool được chỉ định có thể được phân giải DNS và kết nối theo chính sách mạng.

Nếu một giả định không thỏa, role phải báo lỗi có thể hành động được hoặc yêu cầu người vận hành xử lý điều kiện tiên quyết. Chẳng hạn, `ansible_facts['os_family'] == 'RedHat'` không đủ để khẳng định role chạy được trên **mọi** bản phân phối thuộc họ Red Hat; các bản Fedora, CentOS Stream hoặc phiên bản RHEL khác không tự động nằm trong phạm vi.

### Hợp đồng của role

Một role nên công bố:

| Nội dung | Ví dụ hợp đồng |
| --- | --- |
| Mục đích | Cài Chrony, quản lý cấu hình client NTP, bật và chạy dịch vụ. |
| Đầu vào công khai | `time_sync_ntp_pools`: danh sách tên DNS hoặc địa chỉ IPv4 hợp lệ để dùng cho các dòng `pool`. |
| Mặc định | Hai pool công khai do ví dụ chọn. |
| Nền tảng | Chỉ Debian 12, Ubuntu 22.04/24.04 LTS, Rocky Linux 9, AlmaLinux 9. |
| Quyền yêu cầu | Kết nối Ansible, thu thập facts, `become: true`, hệ thống quản lý dịch vụ systemd. |
| Thay đổi được thực hiện | Cài gói `chrony`, quản lý toàn bộ tệp cấu hình chỉ định, bật và chạy dịch vụ. |
| Không nằm trong trách nhiệm | Cấp repository, mở firewall, cấu hình NTP server, quản trị DNS, bí mật kết nối và hỗ trợ OS khác. |
| Khi gặp OS không hỗ trợ | Dừng rõ ràng trước các task cài đặt/cấu hình. |

**Giới hạn rõ ràng là một tính năng của role**: giúp reviewer, người vận hành và pipeline dự đoán việc gì sẽ xảy ra thay vì để playbook chạy sai một phần.

## 2. Cấu trúc role và nguyên tắc phân tách trách nhiệm

Ta xây dựng role có tên `time_sync`:

```text
project/
├── inventory.ini
├── site.yml
└── roles/
    └── time_sync/
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── templates/
        │   └── chrony.conf.j2
        └── handlers/
            └── main.yml
```

Trách nhiệm của mỗi thành phần:

- `defaults/main.yml`: **API công khai**, chứa giá trị mặc định có thể được người sử dụng role ghi đè từ inventory hoặc play.
- `vars/main.yml`: dữ liệu **nội bộ** như ánh xạ distro → tên package/service/config path. Biến trong `vars` thường có độ ưu tiên cao hơn `defaults`; không nên nhét các tùy chọn người dùng cần ghi đè vào đây.
- `tasks/main.yml`: kiểm tra điều kiện, cài gói, ghi cấu hình và quản lý trạng thái dịch vụ theo thứ tự.
- `templates/chrony.conf.j2`: biểu diễn cấu hình dùng chung với các giá trị thay đổi theo nền tảng.
- `handlers/main.yml`: khởi động lại dịch vụ **khi có thay đổi được thông báo**, thay vì restart mỗi lần chạy.

Tên biến bắt đầu bằng `time_sync_` để giảm nguy cơ đụng tên với role khác. Theo quy ước của bài, biến có dấu `__` như `time_sync__platforms` là biến nội bộ; đây là quy ước đặt tên của đội ngũ, không phải cơ chế bảo mật hay cú pháp đặc biệt của Ansible.

## 3. Triển khai role mẫu: Chrony trên bốn nhóm nền tảng đã kiểm thử

### 3.1. Đặt đầu vào công khai trong `defaults/main.yml`

```yaml
---
# Role chỉ cấu hình Chrony ở chế độ client.
# Danh sách hỗ trợ tên DNS hoặc IPv4, không hỗ trợ tùy chọn NTP bổ sung.
time_sync_ntp_pools:
  - 0.pool.ntp.org
  - 1.pool.ntp.org
```

Người vận hành có thể thay nguồn NTP theo chính sách của tổ chức mà không sửa mã role:

```yaml
# Ví dụ đầu vào do play hoặc inventory cung cấp
time_sync_ntp_pools:
  - ntp1.example.org
  - ntp2.example.org
```

`example.org` ở đây là tên minh họa; phải thay bằng endpoint NTP hợp lệ trong hệ thống thực tế.

### 3.2. Cô lập khác biệt của OS trong `vars/main.yml`

```yaml
---
time_sync__platforms:
  Debian:
    package: chrony
    service: chrony
    config_path: /etc/chrony/chrony.conf
    drift_path: /var/lib/chrony/chrony.drift

  Ubuntu:
    package: chrony
    service: chrony
    config_path: /etc/chrony/chrony.conf
    drift_path: /var/lib/chrony/chrony.drift

  Rocky:
    package: chrony
    service: chronyd
    config_path: /etc/chrony.conf
    drift_path: /var/lib/chrony/drift

  AlmaLinux:
    package: chrony
    service: chronyd
    config_path: /etc/chrony.conf
    drift_path: /var/lib/chrony/drift
```

Các khóa `Debian`, `Ubuntu`, `Rocky`, `AlmaLinux` được đối chiếu với fact `ansible_facts['distribution']`. Role không dựa vào tên group inventory để đoán OS; inventory có thể dùng để **chọn host**, còn facts từ host được dùng để **kiểm chứng khả năng hỗ trợ**.

Khi chỉ khác nhau vài giá trị dữ liệu, bảng ánh xạ này dễ đọc và tránh nhân bản hàng loạt task. Nếu khác nhau cả quy trình (ví dụ một distro cần cấu hình repository, quản lý SELinux hoặc viết nhiều file đặc thù), nên tách thêm `tasks/<platform>.yml`, các template riêng hoặc role chuyên biệt thay vì nhồi mọi thứ vào một khối điều kiện dài.

### 3.3. Xác thực ranh giới trước khi thay đổi hệ thống: `tasks/main.yml`

Đoạn dưới đây là **toàn bộ nội dung** `roles/time_sync/tasks/main.yml`:

```yaml
---
- name: Từ chối OS hoặc trình quản lý dịch vụ không hỗ trợ
  ansible.builtin.assert:
    that:
      - ansible_facts['service_mgr'] == 'systemd'
      - >-
        (ansible_facts['distribution'] == 'Debian'
         and ansible_facts['distribution_major_version'] == '12')
        or
        (ansible_facts['distribution'] == 'Ubuntu'
         and ansible_facts['distribution_version'] in ['22.04', '24.04'])
        or
        (ansible_facts['distribution'] in ['Rocky', 'AlmaLinux']
         and ansible_facts['distribution_major_version'] == '9')
    fail_msg: >-
      Role time_sync chỉ hỗ trợ Debian 12, Ubuntu 22.04/24.04 LTS,
      Rocky Linux 9 và AlmaLinux 9 với systemd.
      Host hiện tại: {{ ansible_facts['distribution'] }}
      {{ ansible_facts['distribution_version'] }},
      service_mgr={{ ansible_facts['service_mgr'] }}.
    success_msg: "Hệ điều hành nằm trong ma trận hỗ trợ."
  tags: [always]

- name: Kiểm tra cấu hình NTP đầu vào
  ansible.builtin.assert:
    that:
      - time_sync_ntp_pools is sequence
      - time_sync_ntp_pools is not string
      - time_sync_ntp_pools | length > 0
      - >-
        (time_sync_ntp_pools |
         select('match', '^[A-Za-z0-9.-]+$') |
         list | length) == (time_sync_ntp_pools | length)
    fail_msg: >-
      time_sync_ntp_pools phải là danh sách không rỗng gồm các tên DNS
      hoặc địa chỉ IPv4, không chứa dấu cách hay tùy chọn chrony.
  tags: [always]

- name: Cài gói Chrony phù hợp với distro
  ansible.builtin.package:
    name: "{{ time_sync__platforms[ansible_facts['distribution']].package }}"
    state: present
  tags: [install]

- name: Ghi cấu hình client Chrony
  ansible.builtin.template:
    src: chrony.conf.j2
    dest: "{{ time_sync__platforms[ansible_facts['distribution']].config_path }}"
    owner: root
    group: root
    mode: "0644"
  notify: Restart time synchronization
  tags: [configure]

- name: Bật và khởi chạy Chrony
  ansible.builtin.systemd_service:
    name: "{{ time_sync__platforms[ansible_facts['distribution']].service }}"
    enabled: true
    state: started
  tags: [service]
```

**Tại sao phải kiểm tra sớm?** Nếu truy cập ngay `time_sync__platforms[ansible_facts['distribution']]` trên một distro chưa có trong bảng, lỗi sẽ chỉ là kiểu “dictionary has no attribute/key”. `assert` đặt trước các task thay đổi giúp thông báo rõ **đang hỗ trợ những nền tảng nào** và **host nào đang bị từ chối**.

Kiểm tra hệ điều hành và kiểm tra input mang tag `always` để chúng vẫn được chọn khi người vận hành dùng `--tags install`, `--tags configure` hoặc `--tags service`. Như mọi tag, `always` vẫn có thể bị bỏ qua có chủ đích bằng `--skip-tags always`; nó không phải hàng rào bảo mật.

Ở đây `ansible_facts['distribution_major_version']` được so sánh với chuỗi vì facts phiên bản thường là giá trị chuỗi. Với Ubuntu, kiểm tra phiên bản **chính xác** `22.04` hoặc `24.04` để không vô tình cho phép các bản phát hành khác chỉ vì chúng có cùng số major. Nếu cần hỗ trợ thêm phiên bản, hãy cập nhật ma trận, điều kiện và bộ kiểm thử cùng lúc.

Biểu thức kiểm tra đầu vào chỉ chấp nhận tập ký tự giới hạn để ngăn người sử dụng nhét cả chỉ thị Chrony vào tên pool. Với role sản xuất, nên kiểm chứng thêm hostname/IP, độ dài và quy tắc cấu hình nội bộ; bài mẫu cố ý giới hạn đầu vào ở các tên nguồn NTP đơn giản.

### 3.4. Tạo template `templates/chrony.conf.j2`

```jinja2
# Managed by Ansible role time_sync.
# Thay đổi thủ công sẽ bị ghi đè khi chạy lại playbook.
{% for pool in time_sync_ntp_pools %}
pool {{ pool }} iburst
{% endfor %}
driftfile {{ time_sync__platforms[ansible_facts['distribution']].drift_path }}
makestep 1.0 3
rtcsync
```

Nhờ Jinja2, nguồn NTP đến từ biến công khai, còn đường dẫn lưu drift lấy từ ánh xạ theo distro. Ví dụ trên quản lý **toàn bộ** tệp cấu hình, nên có chủ đích loại bỏ nội dung mặc định do gói hệ điều hành cung cấp. Nếu môi trường cần giữ các chỉ thị bổ sung (nguồn NTP do DHCP, cơ chế logging, khóa, chính sách bảo mật hoặc integration khác), phải xây dựng template đầy đủ theo từng nền tảng và kiểm thử tác động trước khi dùng thật.

### 3.5. Tạo handler `handlers/main.yml`

```yaml
---
- name: Restart time synchronization
  ansible.builtin.systemd_service:
    name: "{{ time_sync__platforms[ansible_facts['distribution']].service }}"
    state: restarted
```

Task `template` chỉ thông báo (`notify`) handler khi nội dung hoặc thuộc tính tệp có thay đổi. Nếu không có thay đổi, handler không phải restart dịch vụ chỉ vì playbook được chạy lại. Đây là một phần quan trọng của **idempotency**.

`ansible.builtin.systemd_service` phù hợp vì hợp đồng role yêu cầu systemd. Nếu muốn hỗ trợ SysVinit/OpenRC trong tương lai, phải thiết kế lại lớp quản lý dịch vụ và bổ sung kiểm thử, không chỉ đổi điều kiện `assert`.

## 4. Sử dụng role từ playbook và inventory

**`site.yml`**

```yaml
---
- name: Cấu hình đồng bộ thời gian cho các host được hỗ trợ
  hosts: time_clients
  gather_facts: true
  become: true

  roles:
    - role: time_sync
      vars:
        time_sync_ntp_pools:
          - ntp1.example.org
          - ntp2.example.org
```

**`inventory.ini`**

```ini
[time_clients]
app-canary ansible_host=192.0.2.10 ansible_user=ansible
app-02     ansible_host=192.0.2.11 ansible_user=ansible
```

Các địa chỉ trong dải `192.0.2.0/24` được dùng để **minh họa tài liệu**. Khi thực hành, hãy thay host, địa chỉ, SSH user và NTP pools bằng giá trị thực trong môi trường thử nghiệm đã được phép vận hành.

Gọi role bằng `roles:` giúp playbook gọn: người vận hành chỉ thấy nhóm host, quyền thực thi và API đầu vào. Role chịu trách nhiệm về cách áp dụng cấu hình lên từng OS. Không cần tách hai playbook chỉ vì tên đơn vị dịch vụ khác nhau.

**Không thay đổi cấu hình trực tiếp từ inventory dựa trên dự đoán OS:** các nhóm như `[debian]`/`[redhat]` có thể hữu ích để tổ chức host, nhưng dữ liệu inventory có thể sai hoặc bị bỏ cập nhật. Role vẫn phải kiểm tra facts từ máy đích.

## 5. Khi nào dùng ánh xạ dữ liệu, khi nào tách task theo OS?

Có ba cấp độ phổ biến:

| Mức khác biệt giữa OS | Lựa chọn thiết kế | Ví dụ |
| --- | --- | --- |
| Chỉ khác tên gói, dịch vụ, đường dẫn | Một tập task + bảng ánh xạ trong `vars` | Role `time_sync` bên trên. |
| Khác một số thao tác cài đặt, tệp hoặc thứ tự bước | Task chung + các file task riêng theo distro/họ OS | Cần thêm cấu hình repository hoặc policy SELinux. |
| Khác sản phẩm, ngữ nghĩa hoặc chính sách vận hành | Role riêng hoặc giao diện trừu tượng cấp cao hơn | Quản lý dịch vụ hệ thống trên Linux và Windows. |

Nếu cần tách phần việc đặc thù, hãy dùng điều kiện **đã được ràng buộc bằng kiểm tra hỗ trợ**:

```yaml
# Ví dụ ý tưởng mở rộng trong tasks/main.yml sau assert
- name: Cấu hình riêng cho Debian
  ansible.builtin.include_tasks: Debian.yml
  when: ansible_facts['distribution'] == 'Debian'

- name: Cấu hình riêng cho Rocky Linux
  ansible.builtin.include_tasks: Rocky.yml
  when: ansible_facts['distribution'] == 'Rocky'
```

Các file `Debian.yml`/`Rocky.yml` **không thuộc bộ file mẫu Chrony đã triển khai ở mục 3**; đó chỉ là ví dụ kiến trúc cho lúc cần mở rộng. `include_tasks` được nạp động nên nếu kết hợp với `--tags`, cần lưu ý tag trên include **không tự động kế thừa** vào các task bên trong. Có thể dùng `apply.tags` hoặc tag nội bộ và cấu hình đường vào include phù hợp.

Đừng vội thêm các điều kiện kiểu:

```yaml
when: ansible_facts['os_family'] in ['Debian', 'RedHat']
```

và coi đó là bảo đảm hỗ trợ: cùng `os_family` vẫn có thể khác phiên bản package, cơ chế bảo mật hoặc đường dẫn. Dùng `os_family` để **nhóm logic đã được kiểm chứng**; dùng `distribution` và `distribution_version`/`distribution_major_version` khi cần xác định chính xác phạm vi.

## 6. Thiết kế để role có thể bảo trì

### 6.1. Phân biệt API công khai và triển khai nội bộ

Người sử dụng role nên truyền những thứ mang ý nghĩa nghiệp vụ như `time_sync_ntp_pools`. Họ thường **không** cần truyền `service: chronyd` hay `config_path: /etc/chrony.conf`, vì đó là chi tiết của từng nền tảng và là phần role phải xác định chính xác.

Nếu tổ chức thực sự cần cho phép ghi đè đường dẫn hoặc tên dịch vụ, hãy coi đó là **API nâng cao**, thêm cơ chế kiểm tra và ghi rõ trách nhiệm hỗ trợ. Cho phép ghi đè tùy ý có thể khiến một cấu hình không được kiểm thử trông như vẫn được role hỗ trợ.

### 6.2. Công khai ma trận hỗ trợ như một phần của tài liệu

Với role dùng qua Git/Ansible Galaxy, nên đưa ma trận vào tài liệu role và khai báo `galaxy_info.platforms` trong `meta/main.yml` ở mức công cụ hỗ trợ. Metadata **không tự động chặn** việc chạy trên hệ điều hành không hỗ trợ; điều kiện runtime ở `tasks/main.yml` mới thể hiện quy tắc từ chối.

Ngoài OS, tài liệu cần nói rõ phiên bản `ansible-core` được kiểm thử, phiên bản Python trên controller/managed nodes, yêu cầu kết nối, quyền `become`, repo gói và các phụ thuộc collection. Nếu role dùng module ngoài `ansible.builtin`, phải khai báo collection hoặc cài đặt tương ứng. Role ví dụ này chỉ dùng module built-in và filter Jinja cơ bản.

### 6.3. Cân nhắc tính tương thích của cấu hình

Một cấu trúc role “đa OS” không nhất thiết phải dùng **một template duy nhất**. Nhiều dự án chọn:

```text
templates/
├── chrony-Debian.conf.j2
└── chrony-RedHat.conf.j2
```

và chỉ dùng chung biến NTP pools. Nếu hai OS có cấu hình mặc định hoặc chính sách bảo mật khác nhau đáng kể, việc tách template là hợp lý. Kiểm tra tài liệu gói của từng bản phân phối trước khi quyết định dùng chung template.

### 6.4. Không giấu lỗi bằng “bỏ qua” hoặc mặc định mơ hồ

Những cách sau thường tạo ra rủi ro:

```yaml
# Ví dụ cần tránh: fallback làm cho distro lạ trông như Debian.
config_path: "{{ path_map.get(ansible_facts['distribution'], '/etc/chrony/chrony.conf') }}"
```

```yaml
# Ví dụ cần tránh: báo lỗi không hỗ trợ nhưng vẫn tiếp tục.
ignore_errors: true
```

Nếu chưa có bằng chứng hỗ trợ một distro, hãy **fail rõ ràng**. Sau khi bổ sung test và xác minh đường dẫn, service, package, template, mới thêm distro vào ma trận.

## 7. Kiểm tra trước khi chạy trên nhiều máy

Một quy trình vận hành tốt phải tách **kiểm tra mã role**, **kiểm tra trên OS được hỗ trợ**, **thử trên canary** và **mở rộng triển khai**.

### Bước 1: Kiểm tra cú pháp và phạm vi

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --list-tasks
```

`--syntax-check` không chứng minh task thành công trên mọi distro. `--list-hosts` giúp xác định inventory/host pattern, còn `--list-tasks` cung cấp hình dung bước thực thi; các nội dung include động có thể chưa được liệt kê đầy đủ.

### Bước 2: Thử trên host canary

```bash
# Quan sát thay đổi dự kiến nếu module hỗ trợ check/diff
ansible-playbook -i inventory.ini site.yml --limit app-canary --check --diff

# Chạy thật trên máy thử nghiệm đã được phê duyệt
ansible-playbook -i inventory.ini site.yml --limit app-canary

# Chạy lại để kiểm tra không phát sinh thay đổi khi cấu hình giữ nguyên
ansible-playbook -i inventory.ini site.yml --limit app-canary
```

Ở lần chạy ổn định thứ hai, các task nên báo `ok`, không phát sinh thay đổi và không kích hoạt handler restart. Đây là phép thử **idempotency** cơ bản. `--check` có giới hạn: trên host mới chưa cài gói, task cài đặt mô phỏng có thể không tạo ra thư mục đích cần cho task template tiếp theo, khiến check mode thất bại hoặc kết quả không đầy đủ. Khi đó cần kiểm thử trong máy ảo/container có vòng đời phù hợp.

### Bước 3: Kiểm tra cả trường hợp phải thất bại

| Trường hợp | Kỳ vọng |
| --- | --- |
| Debian 12 với systemd, nguồn NTP hợp lệ | Role chạy thành công. |
| Ubuntu 22.04/24.04 với systemd | Role chạy thành công. |
| Rocky Linux 9 hoặc AlmaLinux 9 | Dùng cấu hình `/etc/chrony.conf` và service `chronyd`. |
| Ubuntu 20.04, Debian 11 hoặc bản OS khác chưa thêm ma trận | `assert` thất bại trước khi thay đổi máy. |
| Host không dùng systemd | `assert` thất bại rõ lý do. |
| `time_sync_ntp_pools: []` hoặc một chuỗi thay vì danh sách | `assert` thất bại với hướng dẫn chỉnh input. |
| Host chưa cấu hình repository chứa Chrony | Task cài package thất bại; kiểm tra repo thay vì bỏ qua lỗi. |
| Chạy role hai lần trên host không đổi | Lần thứ hai không có thay đổi ngoài dự kiến; không restart vô cớ. |

Một pipeline chất lượng có thể dùng `ansible-lint` để phát hiện vấn đề phổ biến và Molecule/VM/container cho ma trận test, miễn là công cụ thử nghiệm thực sự mô phỏng đủ package manager, systemd, quyền truy cập và hành vi dịch vụ. Container tối giản không có systemd **không đại diện** cho môi trường mà role này tuyên bố hỗ trợ.

### Bước 4: Mở rộng theo nhóm host

Sau canary, dùng inventory để triển khai dần theo môi trường:

```bash
# Ví dụ khi inventory thật có nhóm time_clients và máy canary đúng tên
ansible-playbook -i inventory.ini site.yml --limit app-canary
ansible-playbook -i inventory.ini site.yml --limit time_clients
```

Với hạ tầng lớn, có thể dùng `serial` ở play để xử lý theo từng đợt, phối hợp với lịch bảo trì và hệ thống quan sát. `--limit` chọn **máy nào** được cấu hình, còn tags chọn **task nào**; hai chiều này độc lập và không thay thế kiểm tra ranh giới OS. Luôn nhớ một lần chạy chỉ có `--tags configure` có thể phụ thuộc vào việc package đã tồn tại từ trước.

Khi dùng Ansible Vault hoặc biến bí mật cho các dịch vụ khác, chỉ đặt dữ liệu nhạy cảm tại nguồn có kiểm soát, tránh đưa bí mật vào `vars/main.yml` hoặc log `--diff`. Role Chrony mẫu chỉ dùng endpoint NTP công khai và không cần lưu bí mật.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ kiểm tra `os_family` | Distro hoặc phiên bản chưa thử nghiệm vẫn được xử lý như đã hỗ trợ. | Dùng ma trận distro/version cụ thể và kiểm thử từng mục. |
| Dùng đường dẫn Ubuntu cho mọi Linux | Template ghi sai chỗ trên RHEL-like. | Ánh xạ `config_path` theo distro hoặc tách template. |
| Luôn gọi dịch vụ là `chrony` | Trên Rocky/AlmaLinux thường là `chronyd`. | Ánh xạ tên service theo nền tảng. |
| Viết biến đầu vào công khai ở `vars/main.yml` | Khó ghi đè theo play/inventory do ưu tiên biến. | Đặt default tùy biến trong `defaults/main.yml`. |
| Trộn quá nhiều `when` trong mỗi task | Khó biết nhánh nào đã được kiểm thử. | Dùng map cho khác biệt nhỏ, file task riêng cho luồng khác lớn. |
| Có fallback ngầm cho distro không nhận diện | Dễ thực thi cấu hình sai hoặc phá hành vi mặc định. | Fail trước khi thay đổi nếu nền tảng ngoài ma trận. |
| Restart dịch vụ ở mọi lần chạy | Gây gián đoạn không cần thiết và khó giữ idempotency. | `notify` handler khi template thay đổi. |
| Chạy `--check` rồi coi như đã kiểm thử xong | Check mode không mô phỏng đầy đủ các tác động dịch vụ/package. | Kiểm thử thực tế trên canary và chạy lặp lại. |
| Coi metadata là chính sách chặn OS | Role vẫn có thể được gọi trên môi trường ngoài công bố. | Kiểm tra runtime bằng `assert`. |

## 9. Bài tập áp dụng

**Bài tập 1 — Thêm một nền tảng.** Đội vận hành muốn dùng role trên Debian 13. Bạn sẽ thay đổi gì?

> Cần xác minh package, tên dịch vụ, vị trí cấu hình/drift, chính sách mặc định và khả năng tương thích của template trên Debian 13; bổ sung nó vào ma trận hỗ trợ, sửa biểu thức `assert`, cập nhật metadata/tài liệu và thêm test idempotency cho Debian 13. Không chỉ thay `== '12'` thành điều kiện “bất kỳ Debian”.

**Bài tập 2 — Phát hiện lỗi dữ liệu.** Host được nhận diện là `Rocky`, major `9`, `service_mgr: systemd`, nhưng người quản trị nhập `time_sync_ntp_pools: "0.pool.ntp.org"`. Role nên làm gì?

> Báo lỗi input ở bước `assert` vì đây là chuỗi đơn, không phải danh sách. Điều kiện nền tảng hợp lệ không có nghĩa tất cả đầu vào đều hợp lệ.

**Bài tập 3 — Đường dẫn khác biệt.** Tại sao không đặt `config_path` là biến public bắt buộc cho mọi người gọi role?

> Vì người dùng role không cần biết chi tiết distro để sử dụng chức năng đồng bộ thời gian. Role đã có ma trận và mapping nội bộ; việc mở ghi đè tùy ý làm tăng số trường hợp cần hỗ trợ và kiểm thử.

**Bài tập 4 — Triển khai có chọn lọc.** Vì sao `--tags configure --limit app-canary` vẫn có thể lỗi ngay trên OS được hỗ trợ?

> `--tags configure` có thể bỏ qua bước cài gói; nếu Chrony chưa được cài, thư mục/tệp đích có thể không tồn tại. Ranh giới OS và ranh giới **trạng thái tiên quyết** là hai việc riêng. Trên máy mới, nên chạy đầy đủ role ở canary.

**Bài tập 5 — Mở rộng khả năng.** Một yêu cầu mới đòi triển khai role trên Windows. Có nên đưa `Windows` vào `time_sync__platforms` rồi đổi tên service?

> Không. Windows có cơ chế package, đường dẫn, cấu hình dịch vụ, kết nối và module quản lý khác. Hãy đánh giá role riêng hoặc giao diện điều phối cao hơn, xác định hợp đồng và thử nghiệm độc lập.

## 10. Các nguyên tắc cần ghi nhớ

1. **Phạm vi hỗ trợ phải có bằng chứng:** công bố distro, phiên bản, init system, điều kiện tiên quyết và kiểm thử tương ứng.
2. **Dùng facts để xác minh:** inventory chọn host, còn điều kiện trong role bảo vệ việc chọn cách triển khai phù hợp.
3. **Tách API và chi tiết hệ thống:** `defaults` dành cho cấu hình người dùng; `vars`/template/task giữ thông tin nội bộ theo OS.
4. **Fail sớm và có thông báo:** đừng mặc định OS lạ giống OS quen hoặc bỏ qua lỗi.
5. **Kiểm tra trên mỗi nền tảng được hứa hỗ trợ:** cú pháp, check mode, chạy thực tế, lặp lại để xác nhận idempotency và thử nghiệm tình huống không hỗ trợ.

Tài liệu tham khảo: [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html), [Ansible facts](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_vars_facts.html), [Ansible variable precedence](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_variables.html), [Ansible check mode và diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html).
