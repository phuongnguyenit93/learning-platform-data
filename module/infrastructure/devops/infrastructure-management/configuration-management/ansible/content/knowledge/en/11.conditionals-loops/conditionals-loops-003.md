# Rẽ nhánh theo facts, nhóm host và kết quả tác vụ trong Ansible

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích cách **`when`** giúp một playbook chọn task phù hợp với điều kiện thực tế thay vì chạy mọi thao tác trên mọi máy.
- Rẽ nhánh theo **facts** của hệ điều hành, phiên bản, package manager và các điều kiện đã được xác minh.
- Dựa vào **`group_names`**, **`groups`** và **`inventory_hostname`** để phân biệt máy web, worker hoặc nhóm triển khai canary.
- Dùng **`register`** để đọc kết quả task, kiểm tra `rc`, `stdout`, `changed`, `failed`, `skipped` và đưa ra hành động tiếp theo.
- Kết hợp điều kiện với **`loop`**, hiểu điều kiện được xét cho từng phần tử và cách xử lý kết quả vòng lặp.
- Kiểm tra phạm vi và chạy thử có kiểm soát trước khi áp dụng thay đổi trên nhiều máy bằng Ansible.

## 1. Vì sao cần rẽ nhánh trong playbook?

Một hệ thống DevOps có thể dùng cùng kho Ansible để quản lý nhiều máy: máy web chạy Ubuntu, máy web chạy RHEL và máy worker không cần Nginx. Những máy này có thể dùng chung cách tiếp cận inventory, kết nối, module và role, nhưng không phải task nào cũng phù hợp với mọi host.

Ví dụ, người vận hành muốn:

1. Cài Nginx bằng **APT** nếu máy web dùng họ Debian.
2. Cài Nginx bằng **DNF** nếu máy web dùng họ Red Hat đã có repository phù hợp.
3. Không động tới Nginx trên máy worker.
4. Kiểm tra cấu hình Nginx sau khi cài rồi **chỉ tiếp tục** khi lệnh kiểm tra thành công.
5. Ưu tiên thử thay đổi trên nhóm **canary** trước khi áp dụng cho tất cả máy web.

Nếu tạo một playbook riêng cho mọi tổ hợp hệ điều hành, nhóm và trạng thái, dự án dễ lặp logic, khó bảo trì. **Rẽ nhánh có điều kiện** cho phép giữ một luồng quản lý cấu hình chung nhưng quyết định task nào chạy dựa trên dữ liệu được cung cấp ở thời điểm thực thi.

```mermaid
flowchart TD
    A["Playbook chọn host từ inventory"] --> B["Thu thập facts nếu cần"]
    B --> C{"Host thuộc nhóm web?"}
    C -->|"Không"| D["Bỏ qua task cấu hình web"]
    C -->|"Có"| E{"OS family?"}
    E -->|"Debian"| F["Quản lý gói bằng apt"]
    E -->|"RedHat"| G["Quản lý gói bằng dnf"]
    F --> H["Kiểm tra cấu hình"]
    G --> H
    H --> I{"Kết quả kiểm tra hợp lệ?"}
    I -->|"Có"| J["Quản lý dịch vụ"]
    I -->|"Không"| K["Báo lỗi, không tiếp tục rollout"]
```

Ansible xử lý điều kiện **theo từng host** ở ngữ cảnh của task. Hai host trong cùng một play có thể có kết quả khác nhau: `web-ubuntu-01` chạy task APT, còn `web-rhel-01` bỏ qua task APT rồi chạy task DNF. Điều kiện không tự thay đổi tập host do `hosts:` chọn; chúng quyết định task nào được thực thi trên từng host đã chọn.

## 2. Nguyên tắc viết điều kiện với `when`

Trong một task, thêm khóa `when` và một biểu thức điều kiện:

```yaml
- name: Cài Nginx trên máy Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  become: true
  when: ansible_facts['os_family'] == 'Debian'
```

Ở đây, Ansible **không chạy task** trên host có `os_family` khác `Debian`. Task bị bỏ qua thường xuất hiện với trạng thái `skipped`.

**Quan trọng:** `when` nhận **biểu thức Jinja2 trực tiếp**, không cần đặt cặp `{{ ... }}` xung quanh.

```yaml
# Đúng:
when: ansible_facts['os_family'] == 'Debian'

# Không khuyến khích:
when: "{{ ansible_facts['os_family'] == 'Debian' }}"
```

Cặp `{{ ... }}` phù hợp khi **chèn giá trị** vào chuỗi hoặc tham số, chẳng hạn `msg: "Máy {{ inventory_hostname }}"`. Điều kiện trong `when`, `failed_when`, `changed_when` và `until` thường được đánh giá như biểu thức trực tiếp.

### 2.1. Điều kiện AND dưới dạng danh sách

Khi một task chỉ được chạy nếu host thuộc nhóm `web` **và** hệ điều hành thuộc họ Debian:

```yaml
- name: Cài Nginx cho web Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  become: true
  when:
    - "'web' in group_names"
    - ansible_facts['os_family'] == 'Debian'
```

Danh sách dưới `when` mang nghĩa **AND**: tất cả biểu thức phải đúng. Viết mỗi điều kiện trên một dòng giúp review và chẩn đoán dễ hơn chuỗi điều kiện dài.

### 2.2. Điều kiện OR và nhóm biểu thức

Khi muốn task chạy cho hai môi trường thử nghiệm `dev` và `staging`:

```yaml
- name: Thông báo khi ở môi trường không phải production
  ansible.builtin.debug:
    msg: "Môi trường thử nghiệm: {{ deployment_environment }}"
  when: deployment_environment in ['dev', 'staging']
```

Hoặc biểu diễn rõ `or`:

```yaml
when: deployment_environment == 'dev' or deployment_environment == 'staging'
```

Với điều kiện phức tạp, dùng ngoặc để tránh hiểu nhầm:

```yaml
when: >
  ('web' in group_names)
  and (deployment_environment in ['dev', 'staging'])
  and (app_enabled | bool)
```

Đừng viết danh sách các dòng `when` rồi mặc định đó là OR: các dòng trong danh sách được nối bằng AND. Có thể chọn kiểm tra theo `in`, `and`, `or`, `not` tùy ý nghĩa nghiệp vụ.

### 2.3. Biến chưa tồn tại và biến boolean

Nếu giá trị không bắt buộc, có thể dùng filter `default`:

```yaml
- name: Chạy bước phụ khi được bật
  ansible.builtin.debug:
    msg: "Đã bật bước phụ"
  when: enable_optional_step | default(false) | bool
```

`default(false)` ngăn lỗi khi biến `enable_optional_step` chưa được định nghĩa. `bool` giúp diễn giải giá trị boolean từ những nguồn được Ansible hỗ trợ, nhưng không phải là phép kiểm tra dữ liệu đầu vào toàn diện.

Nếu một biến là yêu cầu bắt buộc, việc lặng lẽ mặc định `false` có thể che mất cấu hình sai. Trong trường hợp đó, dùng `ansible.builtin.assert` để kiểm tra biến, kiểu và miền giá trị trước khi chạy các task có tác động lớn.

## 3. Rẽ nhánh theo facts của hệ điều hành

**Facts** là dữ liệu Ansible thu thập hoặc nhận từ các nguồn facts, ví dụ họ hệ điều hành, tên bản phân phối, kiến trúc, bộ nhớ, interface mạng và package manager.

Thông thường play có `gather_facts: true` (mặc định với nhiều play Linux thông thường) sẽ chạy bước thu thập facts trước các task:

```yaml
---
- name: Xem thông tin hệ điều hành
  hosts: all
  gather_facts: true
  tasks:
    - name: Hiển thị OS family và distribution
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          family={{ ansible_facts['os_family'] }},
          distro={{ ansible_facts['distribution'] }}
```

Trên Ubuntu, `ansible_facts['os_family']` thường là `Debian`; trên RHEL, thường là `RedHat`. Điều kiện dựa trên **facts thực tế của managed node**, không nên chỉ đoán từ tên host kiểu `web-ubuntu-01`.

### 3.1. Phân biệt `os_family` và `distribution`

| Fact | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `ansible_facts['os_family']` | Nhóm hệ điều hành | `Debian`, `RedHat` |
| `ansible_facts['distribution']` | Tên bản phân phối | `Ubuntu`, `Debian`, `RedHat`, `Rocky` |
| `ansible_facts['distribution_major_version']` | Phiên bản lớn của distro | `22`, `9` theo hệ thống |
| `ansible_facts['pkg_mgr']` | Package manager Ansible nhận diện | `apt`, `dnf` trong môi trường phù hợp |

Ví dụ chọn task riêng khi distribution là Ubuntu:

```yaml
- name: Tác vụ chỉ áp dụng cho Ubuntu
  ansible.builtin.debug:
    msg: "Máy dùng Ubuntu"
  when: ansible_facts['distribution'] == 'Ubuntu'
```

Nếu mục tiêu là dùng chung task trên Ubuntu và Debian, kiểm tra `os_family == 'Debian'` thường phù hợp hơn so với liệt kê từng distribution. Ngược lại, nếu cấu hình phụ thuộc một phiên bản cụ thể, chỉ dùng `os_family` là quá rộng.

### 3.2. Ví dụ chia nhánh theo APT và DNF

```yaml
- name: Đảm bảo Nginx đã được cài trên web Debian
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true
  when:
    - "'web' in group_names"
    - ansible_facts['os_family'] == 'Debian'

- name: Đảm bảo Nginx đã được cài trên web Red Hat
  ansible.builtin.dnf:
    name: nginx
    state: present
  become: true
  when:
    - "'web' in group_names"
    - ansible_facts['os_family'] == 'RedHat'
```

Ví dụ yêu cầu máy có Python phù hợp cho các module, quyền nâng cao và kho gói cung cấp `nginx`. Với RHEL hoặc bản tương thích, tên gói/repository có thể phụ thuộc bản phân phối và cách cấu hình kho; **có fact `RedHat` không đồng nghĩa chắc chắn cài được gói**. Trong nhiều trường hợp không cần tùy chọn đặc thù, module `ansible.builtin.package` có thể giúp giảm rẽ nhánh bằng cách sử dụng package manager phù hợp.

### 3.3. Nếu không thu thập facts?

Khi `gather_facts: false`, không được giả định các trường `ansible_facts['os_family']` đã tồn tại. Một số môi trường có fact cache hoặc nguồn facts khác, nhưng điều này phải được cấu hình rõ.

Nếu cần facts chỉ từ một bước sau đó, có thể gọi:

```yaml
- name: Thu thập facts khi cần
  ansible.builtin.setup:

- name: Xác định họ hệ điều hành
  ansible.builtin.debug:
    msg: "{{ ansible_facts['os_family'] }}"
```

Trong playbook dùng `gather_facts: false`, task `setup` phải được thực thi **trước** task sử dụng OS facts. Với máy Linux tối giản chưa có Python, cần bootstrap interpreter trước; `setup` cũng là module Python và không thể tự chạy trên máy chưa có runtime phù hợp.

### 3.4. Đừng dùng điều kiện để che hệ điều hành chưa được hỗ trợ

Nếu role chỉ hỗ trợ Debian/RedHat, tốt hơn là dừng rõ ràng trên host ngoài phạm vi:

```yaml
- name: Chặn hệ điều hành chưa được hỗ trợ cho máy web
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Role web chưa hỗ trợ họ hệ điều hành của host này"
  when: "'web' in group_names"
```

Nếu chỉ viết hai task APT/DNF rồi bỏ qua tất cả trường hợp khác, playbook có thể kết thúc mà không cấu hình gì cho máy ngoài hai họ OS đó. Một bước `assert` biến lỗi phạm vi hỗ trợ thành thông báo rõ thay vì “thành công nhưng không làm gì”.

## 4. Rẽ nhánh theo nhóm inventory

Một host có thể nằm trong nhiều nhóm đồng thời, chẳng hạn:

- `web` biểu thị chức năng máy.
- `production` biểu thị môi trường.
- `canary` biểu thị đợt triển khai thử trước.

Ansible cung cấp hai biến quan trọng:

| Biến | Ý nghĩa |
| --- | --- |
| `group_names` | Danh sách tên những nhóm mà **host hiện tại** là thành viên; thường không bao gồm nhóm đặc biệt `all` |
| `groups` | Dictionary ánh xạ **tên nhóm → danh sách tên host** trong inventory |
| `inventory_hostname` | Tên logic của host hiện tại trong inventory, có thể khác `ansible_host` |

### 4.1. Kiểm tra membership qua `group_names`

```yaml
- name: Chỉ xử lý các node web
  ansible.builtin.debug:
    msg: "Tôi thuộc nhóm web"
  when: "'web' in group_names"
```

Điều kiện này có thể dùng trên một play chọn `hosts: all`, nhưng một play chỉ dành cho web thường có thể viết `hosts: web` để **thu hẹp phạm vi ngay từ đầu**. `when` không phải cơ chế thay thế việc chọn đúng máy đích.

### 4.2. Kiểm tra membership qua `groups`

Để đánh dấu các máy canary:

```yaml
- name: Thông báo trên host canary
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} thuộc đợt canary"
  when: inventory_hostname in groups.get('canary', [])
```

`groups.get('canary', [])` trả về danh sách rỗng nếu inventory không có nhóm `canary`, tránh lỗi khi truy cập `groups['canary']` trong trường hợp nhóm không tồn tại. Với một nhóm bắt buộc, nên **kiểm tra nhóm có tồn tại** thay vì luôn mặc định rỗng và bỏ qua lặng lẽ.

Ví dụ phân biệt:

```yaml
- name: Xác minh inventory có nhóm canary khi rollout yêu cầu
  ansible.builtin.assert:
    that:
      - "'canary' in groups"
      - groups['canary'] | length > 0
    fail_msg: "Không có nhóm canary hợp lệ để thử rollout"
```

Task này hữu ích khi workflow có yêu cầu bắt buộc về nhóm canary. Nếu nhiều host cùng chạy `assert`, mỗi host sẽ kiểm tra bản inventory mà Ansible đã nạp; trong pipeline có thể cấu trúc thành play kiểm tra trên control node hoặc dùng cơ chế `run_once` khi cần, nhưng phải hiểu rõ ngữ cảnh của từng play.

### 4.3. Phân biệt nhóm host với fact

`group_names` và `groups` xuất phát từ inventory mà Ansible tải; chúng **không đòi hỏi chạy `setup`** chỉ để biết membership. Ngược lại, `ansible_facts['os_family']` dựa vào dữ liệu thu thập từ host hoặc nguồn facts đã có.

Với inventory động (cloud plugin, CMDB script), nhóm có thể được tạo từ tag hoặc metadata. Khi tag đổi, tập host và `group_names` có thể thay đổi ở lần tải inventory kế tiếp. Trước khi triển khai, dùng `ansible-inventory --graph` và `ansible-playbook --list-hosts` để nhìn đúng phạm vi.

**Lưu ý bảo mật:** tên nhóm là metadata phục vụ tổ chức và điều kiện, không tự trở thành cơ chế phân quyền. Ai được phép sửa inventory/tag, ai được cấp credential và host nào có thể kết nối vẫn cần được quản lý riêng.

## 5. Rẽ nhánh theo kết quả task với `register`

Ngoài facts và inventory, Ansible còn có thể dùng **kết quả của một task trước** để quyết định task sau. Dùng `register` để lưu result object:

```yaml
- name: Kiểm tra tệp cấu hình Nginx có tồn tại không
  ansible.builtin.stat:
    path: /etc/nginx/nginx.conf
  register: nginx_config_stat

- name: Thông báo khi đã có cấu hình
  ansible.builtin.debug:
    msg: "Đã tìm thấy /etc/nginx/nginx.conf"
  when: nginx_config_stat.stat.exists | default(false)
```

`stat` là module đọc metadata; kết quả nằm trong `nginx_config_stat.stat`. Task thứ hai chỉ chạy nếu khóa `exists` là true, với giá trị dự phòng false cho trường hợp dữ liệu không có như dự kiến.

### 5.1. Những trường kết quả thường gặp

| Trường hoặc test | Khi nào có ích | Lưu ý |
| --- | --- | --- |
| `result.changed` | Biết module có báo thay đổi không | Không mọi thay đổi đều được module phát hiện; tùy ngữ nghĩa module |
| `result.failed` | Biết task có được đánh dấu thất bại không | Task thất bại thông thường khiến host ngừng chạy các task tiếp theo, trừ khi có xử lý |
| `result.skipped` | Biết task được bỏ qua không | Task bị skip có thể không có các khóa output như `rc` |
| `result.rc` | Mã thoát lệnh (ví dụ `command`/`shell`) | Không có trên mọi module |
| `result.stdout` / `stderr` | Đầu ra chuẩn/đầu ra lỗi của lệnh | Có thể chứa dữ liệu nhạy cảm |
| `result.results` | Kết quả của từng phần tử trong một task `loop` | Không phải cấu trúc bắt buộc của task không có loop |
| `result is changed` | Kiểm tra trạng thái Ansible đã báo thay đổi | Ansible cung cấp test riêng cho result |
| `result is failed` / `is skipped` / `is succeeded` | Phân nhánh theo trạng thái result | Kiểm tra nhánh skip riêng khi cần dữ liệu cụ thể của task |

Không dùng `result.rc == 0` cho mọi loại module, vì `apt`, `file` hay `stat` không nhất thiết trả về `rc`. Chọn trường dựa trên **hợp đồng trả về của module**.

### 5.2. Ví dụ dùng `changed` để thông báo bước tiếp theo

```yaml
- name: Đặt nội dung cấu hình demo
  ansible.builtin.copy:
    content: "environment=dev\n"
    dest: /tmp/ansible-branch-demo.conf
    mode: "0644"
  register: copied_config

- name: Ghi nhận khi nội dung đã đổi
  ansible.builtin.debug:
    msg: "Cấu hình demo vừa thay đổi"
  when: copied_config is changed
```

Module `copy` thường báo `changed` khi nội dung hoặc thuộc tính file đích khác trạng thái yêu cầu. Lần chạy sau với cùng dữ liệu có thể chỉ báo `ok`, nên task debug chỉ chạy khi Ansible thấy thay đổi.

Nếu mục tiêu thực sự là **reload dịch vụ khi cấu hình đổi**, trong playbook nên ưu tiên `notify` và **handler** thay vì tự rải nhiều điều kiện `when: copied_config is changed`:

```yaml
tasks:
  - name: Cập nhật cấu hình Nginx
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
      mode: "0644"
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Đây là **đoạn minh họa trong một play**; để chạy phải đặt `tasks`/`handlers` bên trong play có `hosts`, cung cấp template hợp lệ và kiểm tra cú pháp Nginx trước reload. Handler có cơ chế gộp thông báo, phù hợp khi nhiều task cùng thay đổi file và chỉ cần reload một lần.

### 5.3. Kết quả của một lệnh kiểm tra có thể thất bại

Giả sử muốn chạy `nginx -t` để kiểm tra cấu hình, nhưng cần **thu thập mã thoát rồi tự đưa ra thông báo rõ**:

```yaml
- name: Kiểm tra cú pháp Nginx, lưu kết quả để đánh giá
  ansible.builtin.command:
    argv:
      - /usr/sbin/nginx
      - -t
  register: nginx_validation
  changed_when: false
  failed_when: false

- name: Chặn khi cấu hình Nginx không hợp lệ
  ansible.builtin.assert:
    that:
      - nginx_validation.rc == 0
    fail_msg: "nginx -t thất bại; cần sửa cấu hình trước khi tiếp tục"
```

Điểm quan trọng:

1. `command` trả `rc`, `stdout`, `stderr`; mã thoát `0` thường là thành công.
2. `changed_when: false` nói rõ lệnh kiểm tra chỉ đọc, không nên báo thay đổi. Nếu lệnh có tác dụng phụ, không được đặt false chỉ để làm đẹp kết quả.
3. `failed_when: false` giữ kết quả để task `assert` phía sau đánh giá mã thoát. **Nó không làm cấu hình sai trở thành đúng**; cần một bước assert/fail tiếp theo để pipeline dừng khi kết quả không hợp lệ.
4. Ví dụ giả định Nginx đã cài, đường dẫn `/usr/sbin/nginx` đúng và lệnh kiểm tra được phép thực thi. Nếu máy không có Nginx, cần chặn ở bước trước hoặc dùng điều kiện phù hợp.

**Không nhầm trạng thái result với `rc`.** Khi có `failed_when: false`, task có thể được đánh dấu thành công về mặt Ansible dù `nginx_validation.rc` khác 0. Vì thế kiểm tra `nginx_validation is succeeded` lúc này **không thay thế** việc xác minh `rc == 0`.

### 5.4. Task bị skip có thể không có kết quả bạn mong đợi

Ví dụ:

```yaml
- name: Chỉ kiểm tra Nginx trên máy web
  ansible.builtin.command:
    argv:
      - /usr/sbin/nginx
      - -t
  changed_when: false
  register: nginx_probe
  when: "'web' in group_names"

- name: In kết quả khi lệnh thực sự đã chạy thành công
  ansible.builtin.debug:
    msg: "Nginx syntax check đã thành công"
  when:
    - nginx_probe is defined
    - not (nginx_probe is skipped)
    - nginx_probe.rc == 0
```

Với host không thuộc nhóm `web`, task kiểm tra được skip và result có thể không có khóa `rc`. Điều kiện thứ hai ngăn việc đọc trường `rc` khi chưa chạy lệnh. Dùng nhiều dòng `when` cũng giúp thể hiện thứ tự kiểm tra và ý định an toàn.

Nếu lệnh kiểm tra thất bại bình thường mà không có `failed_when: false` hoặc cơ chế xử lý lỗi, Ansible thường dừng các task tiếp theo trên host đó; `debug` phía sau sẽ không chạy. Đây là hành vi **đúng để chặn quy trình khi có lỗi**, không cần tắt cờ fail một cách mặc định.

## 6. Điều kiện trong vòng lặp

Chủ đề “điều kiện và vòng lặp” thường xuất hiện cùng lúc khi quản lý nhiều file, user hoặc package. `loop` cho Ansible một danh sách phần tử; `item` là biến đại diện phần tử hiện tại.

### 6.1. Chọn phần tử trong `loop` bằng `when`

Giả sử muốn tạo những thư mục được đánh dấu `enabled: true`:

```yaml
- name: Chỉ tạo thư mục đã bật
  ansible.builtin.file:
    path: "{{ item.path }}"
    state: directory
    mode: "0755"
  loop:
    - path: /tmp/ansible-demo/logs
      enabled: true
    - path: /tmp/ansible-demo/archive
      enabled: false
    - path: /tmp/ansible-demo/cache
      enabled: true
  loop_control:
    label: "{{ item.path }}"
  when: item.enabled | bool
```

**Điều kiện `when` được đánh giá cho từng phần tử của loop.** Trong ví dụ, thư mục `logs` và `cache` có thể được tạo, còn `archive` bị skip. Vì path có thư mục cha chung `/tmp/ansible-demo`, với `state=directory` Ansible có thể tạo thư mục cha khi cần, tùy quyền và hiện trạng file system.

`loop_control.label` làm output dễ đọc hơn khi mỗi `item` là dictionary dài. Nó **không tự che dữ liệu nhạy cảm**; nếu item chứa password hoặc token, cần xem xét `no_log: true` và quy định log.

### 6.2. Kết quả task loop nằm trong `results`

Ví dụ kiểm tra hai file cấu hình:

```yaml
- name: Đọc trạng thái các file cấu hình
  ansible.builtin.stat:
    path: "{{ item }}"
  loop:
    - /etc/nginx/nginx.conf
    - /etc/nginx/mime.types
  register: config_checks
  loop_control:
    label: "{{ item }}"

- name: Báo file cấu hình không tồn tại
  ansible.builtin.debug:
    msg: "Thiếu file {{ item.item }}"
  loop: "{{ config_checks.results | default([]) }}"
  loop_control:
    label: "{{ item.item }}"
  when:
    - not (item is skipped)
    - not (item.stat.exists | default(false))
```

Ở task đầu, mỗi lần lặp có dữ liệu `item` và `stat` tương ứng; `register` gom chúng vào `config_checks.results`. Task thứ hai lặp qua **các kết quả**, nên `item.item` chính là đường dẫn gốc mà task `stat` đã kiểm tra.

Để dùng tình huống này trong play chạy trên mọi nhóm máy, cần thêm điều kiện nhóm `web` ở task `stat` và task báo kết quả; nếu task đầu bị skip, các phần tử kết quả có thể thiếu `stat`. Điều kiện `not (item is skipped)` giúp tránh đọc như thể module đã chạy, nhưng vẫn phải thiết kế nhánh thích hợp cho từng host.

Nếu **bắt buộc** file phải tồn tại, `debug` chỉ đưa thông tin và không dừng triển khai. Hãy dùng `ansible.builtin.assert` hoặc `ansible.builtin.fail` để bảo đảm pipeline báo thất bại khi vi phạm điều kiện.

### 6.3. Không nhầm vòng lặp với số host

`loop` lặp qua **danh sách phần tử trên một host đang được chọn**; Ansible còn song song thực thi task trên nhiều host theo cơ chế forks/strategy. Ví dụ 3 host, mỗi host có 4 phần tử trong `loop`, về mặt ý định có thể có tới 12 lượt xử lý item, nhưng số lượt thực tế phụ thuộc `when`, kết nối và việc task có bị skip/fail.

`--limit` thu hẹp tập host, không tự giảm số item trong `loop`. `loop_control.label` chỉ thay đổi cách hiển thị từng item, không tạo chu kỳ retry hoặc cơ chế lặp trên host khác.

## 7. Khi cần đợi một điều kiện: `until`, `retries`, `delay`

`when` quyết định **có chạy task hay không**. `until` quyết định **có chạy lại task để chờ điều kiện đạt được hay không**.

Ví dụ chờ endpoint health của ứng dụng web trả HTTP 200 trên chính host đó:

```yaml
- name: Chờ health endpoint của ứng dụng
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    return_content: false
  register: health_check
  until: health_check.status == 200
  retries: 5
  delay: 3
  when: "'web' in group_names"
```

- `register` lưu kết quả từng lần thử và kết quả cuối theo cách module/Ansible công bố.
- `until` kiểm tra điều kiện thành công sau mỗi lần thử; nếu chưa đạt, Ansible có thể thử lại theo `retries` và `delay`.
- `when` quyết định task này có áp dụng cho host hiện tại hay không.
- Module `uri` thực hiện kết nối HTTP từ nơi module đang chạy; trong ví dụ, URL loopback hướng đến máy đích Linux nếu task không được delegate sang nơi khác.

Đây là ví dụ giả định ứng dụng đã chạy ở cổng `8080`. Nếu dịch vụ chưa khởi động, endpoint không tồn tại hoặc mạng bị chặn, task có thể thất bại sau các lần thử. Không sử dụng retry vô hạn để che lỗi triển khai.

`until` và `when` là **điều kiện độc lập**: task có thể bị skip hoàn toàn vì `when` false; nếu đủ điều kiện chạy, `until` mới điều khiển việc lặp lại trên host đó.

## 8. Kịch bản thực hành tổng hợp

Ta xây dựng một playbook thử nghiệm trên ba máy: một web Ubuntu, một web RHEL và một worker. Một máy web được gắn thêm nhóm `canary`. Mục tiêu là chọn đúng module cài đặt cho hệ điều hành, xác minh cấu hình Nginx trước khi quản lý dịch vụ và hiển thị kết quả canary.

### 8.1. Cấu trúc tối giản

```text
ansible-branch-demo/
├── inventories/
│   └── staging/
│       └── hosts.yml
└── playbooks/
    └── site.yml
```

Tệp `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-ubuntu-01:
          ansible_host: 192.0.2.11
          ansible_user: deploy
        web-rhel-01:
          ansible_host: 192.0.2.12
          ansible_user: deploy
    workers:
      hosts:
        worker-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
    canary:
      hosts:
        web-ubuntu-01: {}
```

Các IP thuộc dải dành cho tài liệu; thay bằng địa chỉ các máy thử nghiệm có quyền quản lý. Nhóm `canary` chứa `web-ubuntu-01` đồng thời với nhóm `web`. Tên host chỉ gợi ý loại OS; **facts thu thập thật** mới quyết định rẽ nhánh.

Điều kiện thực thi: control node có Ansible; managed nodes có SSH, Python tương thích, quyền `sudo` cho người dùng đã cấu hình; host web có repository cài được Nginx và hệ thống dịch vụ phù hợp. Không chạy bài thực hành trên máy đang phục vụ production nếu chưa đánh giá tác động cài gói và khởi chạy dịch vụ.

### 8.2. Playbook tổng hợp

Tạo `playbooks/site.yml`:

```yaml
---
- name: Cấu hình có điều kiện trên nhiều loại máy
  hosts: all
  gather_facts: true
  become: true

  tasks:
    - name: Thông báo host và các nhóm của nó
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} thuộc {{ group_names | join(', ') }}
          và có OS family {{ ansible_facts['os_family'] }}

    - name: Xác nhận các máy web dùng họ OS được hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: "Máy web dùng họ hệ điều hành chưa được hỗ trợ"
      when: "'web' in group_names"

    - name: Cài Nginx trên web Debian
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600
      when:
        - "'web' in group_names"
        - ansible_facts['os_family'] == 'Debian'
      register: nginx_apt_install

    - name: Cài Nginx trên web Red Hat
      ansible.builtin.dnf:
        name: nginx
        state: present
      when:
        - "'web' in group_names"
        - ansible_facts['os_family'] == 'RedHat'
      register: nginx_dnf_install

    - name: Đọc trạng thái tệp cấu hình Nginx
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      when: "'web' in group_names"
      register: nginx_config_stat

    - name: Xác nhận file cấu hình Nginx tồn tại
      ansible.builtin.assert:
        that:
          - nginx_config_stat.stat.exists | default(false)
        fail_msg: "Thiếu /etc/nginx/nginx.conf sau khi cài Nginx"
      when: "'web' in group_names"

    - name: Kiểm tra cú pháp cấu hình Nginx
      ansible.builtin.command:
        argv:
          - /usr/sbin/nginx
          - -t
      register: nginx_validation
      changed_when: false
      failed_when: false
      when:
        - "'web' in group_names"
        - not ansible_check_mode

    - name: Chặn khi Nginx không vượt qua kiểm tra cú pháp
      ansible.builtin.assert:
        that:
          - nginx_validation.rc == 0
        fail_msg: "nginx -t thất bại; không tiếp tục chạy dịch vụ"
      when:
        - "'web' in group_names"
        - not ansible_check_mode
        - nginx_validation is defined
        - not (nginx_validation is skipped)

    - name: Bật và khởi chạy Nginx sau khi cấu hình hợp lệ
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
      when:
        - "'web' in group_names"
        - not ansible_check_mode
        - nginx_validation is defined
        - not (nginx_validation is skipped)
        - nginx_validation.rc == 0

    - name: Thông báo đối với host canary
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} nằm trong nhóm canary"
      when:
        - "'web' in group_names"
        - inventory_hostname in groups.get('canary', [])
```

Điểm cần quan sát:

- Các task cài đặt chỉ chạy trên **nhóm web** và đúng `os_family`. `worker-01` không chạy những task Nginx.
- Task `assert` kiểm tra loại OS trước bước cài gói, giảm nguy cơ “đi qua hết playbook nhưng không hề được cấu hình”.
- `register` ở task APT/DNF lưu kết quả cài gói; ví dụ này chưa dùng chúng để điều khiển service vì bước quyết định quan trọng hơn là **kiểm tra cấu hình Nginx**.
- Task `stat` và `assert` xác nhận tệp cấu hình tồn tại. Lệnh `nginx -t` tiếp tục kiểm tra nội dung; `failed_when: false` giúp lưu mã thoát để `assert` đưa ra thông báo rõ.
- Task quản lý service chỉ chạy khi cú pháp cấu hình đã đạt yêu cầu. Trong check mode, các task kiểm tra lệnh thật và quản lý service được bỏ qua có chủ đích; điều đó **không có nghĩa đã xác minh ứng dụng chạy được**.
- Nhóm `canary` chỉ dùng cho thông báo. Để **giới hạn rollout thật**, phải chỉ định inventory/pattern/`--limit` phù hợp từ dòng lệnh hoặc thiết kế play riêng cho giai đoạn canary.

Một cách mở rộng sau bài học là chuyển các task web thành role, tách biến theo `group_vars`/`host_vars`, dùng template Jinja2 cho cấu hình ứng dụng và handler để reload khi template thay đổi. Các collection bên ngoài có thể cung cấp module chuyên biệt theo nền tảng. Ranh giới này giúp tái sử dụng logic mà không cần tạo playbook khác nhau cho từng host.

### 8.3. Kiểm tra trước khi chạy

Từ thư mục gốc `ansible-branch-demo/`:

```bash
# Nhìn rõ nguồn inventory, nhóm web/workers/canary.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Kiểm tra cú pháp và liệt kê host/task có thể xác định tĩnh.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks

# Xem trước trên nhóm canary, có xét giới hạn của check mode.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit canary --check --diff
```

`--syntax-check` có thể phát hiện lỗi cú pháp/cấu trúc nhưng không thực thi các nhánh `when` trên máy. `--list-tasks` vẫn có thể hiển thị task sẽ bị skip khi chạy. `--check` có thể dự đoán thay đổi trên những module hỗ trợ, nhưng module `command` không thực hiện kiểm tra runtime như lần chạy thật, vì vậy playbook đã chủ động skip phần `nginx -t` trong check mode.

Một lần check mode trên máy mới chưa cài Nginx cũng không cài thật gói Nginx; task `stat` sau đó có thể thấy file cấu hình chưa tồn tại và `assert` báo lỗi. Đây là giới hạn của việc mô phỏng nhiều task có phụ thuộc lẫn nhau, **không chứng minh lần chạy thật sẽ thất bại**.

### 8.4. Chạy thật theo đợt và xác minh

Sau khi xác nhận đúng môi trường và có quyền triển khai:

```bash
# Đợt 1: chạy trên canary.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit canary

# Kiểm tra kết quả, sau đó mới mở rộng sang các host web.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web

# Nếu muốn thử riêng máy web RHEL:
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web-rhel-01
```

Nếu chạy trên `--limit canary`, play `hosts: all` sẽ chỉ còn `web-ubuntu-01`. Nhóm worker không được cấu hình trong đợt này. Khi chạy `--limit web`, hai web host đều được chọn nhưng mỗi host tự đi theo nhánh OS riêng. Lưu ý lệnh `--limit web` ở ví dụ sẽ **chạy lại canary** cùng host còn lại; các module theo trạng thái mong muốn hỗ trợ giảm thay đổi lặp, song việc cài gói/khởi chạy dịch vụ vẫn cần giám sát.

Sau khi chạy, xác minh Nginx có cài đúng, tệp cấu hình hợp lệ, dịch vụ đang chạy và ứng dụng phục vụ đúng mục tiêu. `assert` trong playbook mới kiểm tra một số tiền đề; nó chưa thay thế health check từ góc nhìn người dùng, kiểm tra bảo mật hoặc khả năng rollback.

## 9. Tình huống mở rộng: kết quả task quyết định một nhánh khác

### 9.1. Kiểm tra file trước khi đưa cấu hình mới vào

Với máy có thể chưa có tệp cấu hình ứng dụng:

```yaml
- name: Kiểm tra sự tồn tại của cấu hình cũ
  ansible.builtin.stat:
    path: /etc/myapp/config.yml
  register: old_config

- name: Tạo bản dự phòng chỉ khi cấu hình cũ đã có
  ansible.builtin.copy:
    src: /etc/myapp/config.yml
    dest: /etc/myapp/config.yml.backup
    remote_src: true
    mode: "0600"
  become: true
  when: old_config.stat.exists | default(false)
```

`remote_src: true` báo module `copy` rằng nguồn nằm **trên managed node**, không phải control node. Đoạn này giả định quyền đọc/ghi phù hợp và chỉ minh họa điều kiện; bản dự phòng tĩnh với tên cố định không thay cho quy trình versioned backup/rollback khi cấu hình nhạy cảm hoặc thay đổi theo thời gian.

### 9.2. Kết quả lỗi của lệnh kiểm tra không đồng nghĩa lỗi kết nối

```yaml
- name: Kiểm tra có sử dụng systemd không
  ansible.builtin.command:
    argv:
      - /usr/bin/systemctl
      - is-system-running
  register: systemd_state
  changed_when: false
  failed_when: false

- name: Hiển thị trạng thái do systemctl trả về
  ansible.builtin.debug:
    msg: "systemd rc={{ systemd_state.rc }}, state={{ systemd_state.stdout | default('') }}"
```

Lệnh ví dụ có thể trả mã khác 0 khi systemd ở trạng thái `degraded`, khi không dùng systemd hoặc khi đường dẫn `/usr/bin/systemctl` không tồn tại. Nó không phải một phép thử “máy Linux khỏe hay không” được chuẩn hóa; chỉ dùng để minh họa cách giữ `rc` và `stdout`, rồi **diễn giải theo hợp đồng của lệnh** trước khi đưa ra quyết định.

Không tùy tiện đặt `ignore_errors: true` cho mọi task lỗi vì sẽ che các lỗi cấu hình thực sự. Nếu cần thử rồi tiếp tục theo nhánh lỗi, cân nhắc `failed_when` có chủ đích hoặc `block`/`rescue` để ghi nhận và xử lý minh bạch.

### 9.3. `block`, `rescue` và điều kiện cho một nhóm task

Khi nhiều task cùng có một điều kiện, có thể gắn `when` cho `block`:

```yaml
- name: Các bước chỉ dành cho web
  when: "'web' in group_names"
  block:
    - name: Xác minh đường dẫn cấu hình
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      register: config_info

    - name: Yêu cầu tệp cấu hình hiện diện
      ansible.builtin.assert:
        that:
          - config_info.stat.exists | default(false)
  rescue:
    - name: Ghi nhận lỗi chuẩn bị web
      ansible.builtin.debug:
        msg: "Khối xử lý web gặp lỗi trên {{ inventory_hostname }}"

    - name: Dừng host với thông báo rõ ràng
      ansible.builtin.fail:
        msg: "Không đủ điều kiện cấu hình máy web"
```

Điều kiện gắn với block áp dụng cho các task trong phạm vi block; `rescue` là luồng xử lý khi task trong block thất bại theo cơ chế của Ansible. `rescue` không phải sự bảo đảm mọi kiểu lỗi, đặc biệt các lỗi kết nối `UNREACHABLE` hoặc lỗi cú pháp không được xử lý giống thất bại thông thường của task. Đây là phương án tốt hơn việc “bỏ qua mọi lỗi” rồi cứ tiếp tục cấu hình trên máy có trạng thái không rõ.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Task dùng `ansible_facts['os_family']` báo undefined | Play đặt `gather_facts: false`, facts chưa được thu thập hoặc fact cache không có | Bật thu thập facts hoặc gọi `setup` trước khi đọc dữ liệu |
| Task chạy nhầm trên worker | `hosts: all` nhưng thiếu điều kiện `web` hoặc group sai | Xem `ansible-inventory --graph`, `--list-hosts` và `group_names` |
| Nhánh Debian/RedHat bị bỏ qua hết | Facts khác kỳ vọng hoặc OS chưa hỗ trợ | Debug OS facts an toàn, thêm `assert` để báo lỗi rõ |
| Điều kiện có dấu `{{ }}` gây warning | Dùng cú pháp render chuỗi trong trường `when` | Viết biểu thức trực tiếp trong `when` |
| Nhiều điều kiện tưởng là OR nhưng task không chạy | Các dòng trong `when: [ ... ]` được nối bằng AND | Dùng `or`/`in` hoặc ngoặc để thể hiện ý định |
| Truy cập `groups['canary']` báo undefined | Inventory không có nhóm `canary` | Dùng `groups.get('canary', [])` khi nhóm tùy chọn; dùng `assert` khi bắt buộc |
| Đọc `result.rc` bị lỗi | Task chưa chạy, bị skip hoặc module không trả `rc` | Kiểm tra `is skipped`, `is defined` và hợp đồng output module |
| Lệnh kiểm tra `rc != 0` nhưng pipeline không dừng | Đã đặt `failed_when: false` và quên bước assert/fail | Bổ sung `assert` hoặc `fail` để dừng ở điều kiện không hợp lệ |
| Task loop không lọc item đúng | Nhầm `when` được đánh giá một lần cho cả loop | Kiểm tra `item` và điều kiện của từng phần tử |
| Kết quả loop không có `results` như dự định | Task không chạy ở dạng loop hoặc bị skip khác kỳ vọng | Kiểm tra structure thực tế, dùng `default([])` đúng ngữ cảnh |
| `--syntax-check` pass nhưng task fail | Kiểm tra tĩnh không đánh giá trạng thái host, repository hoặc output runtime | Chạy trên staging và xác minh từng hậu điều kiện |
| Check mode báo thiếu file sau task cài gói | Check mode không cài thật nên task sau phụ thuộc file chưa tồn tại | Diễn giải giới hạn mô phỏng và kiểm thử trên host có thể khôi phục |
| Biến `when` viết như chuỗi `"false"` | Chuỗi không tương đương boolean có kiểu rõ | Khai báo YAML `true`/`false` và validate giá trị khi nhận từ nguồn ngoài |

## 11. Nguyên tắc vận hành an toàn

- **Thu hẹp từ ngoài vào trong:** chọn đúng inventory và `hosts:`/`--limit` trước khi dùng `when`. Điều kiện theo nhóm không thay cho quyền truy cập hoặc cơ chế xác nhận production.
- **Dùng facts phù hợp:** chỉ quyết định theo dữ liệu đã thu thập hoặc nguồn biến rõ ràng; không đoán OS từ tên máy. Ghi nhận phiên bản `ansible-core` và collection khi kết quả khác nhau giữa các runner.
- **Thử logic trên từng đại diện:** nếu có Debian và RedHat, thử trên host đại diện của cả hai. Một lần chạy thành công trên Ubuntu chưa kiểm tra được nhánh DNF.
- **Không che lỗi có ý nghĩa:** chỉ dùng `failed_when: false` hoặc `ignore_errors` khi có nhánh xử lý rõ; các điều kiện không thỏa phải được báo lỗi hoặc skip theo chính sách.
- **Phân biệt ý định và sự thật:** `register` phản ánh kết quả module, không thay thế kiểm chứng dịch vụ từ client hoặc kiểm tra trạng thái ứng dụng.
- **Bảo vệ dữ liệu:** kết quả `stdout`, `stderr` hoặc `debug` có thể chứa token, key hay cấu hình nhạy cảm. Dùng Ansible Vault/secret manager để quản lý nguồn bí mật, hạn chế log và cân nhắc `no_log: true` cho các task phù hợp.
- **Chuyển logic ổn định thành role:** khi số điều kiện tăng, tách tasks theo OS, nhóm và chức năng bằng role hoặc include/import có cấu trúc; dùng Jinja2 cho giá trị cấu hình, không nhồi mọi nhánh triển khai vào một template.
- **Kiểm tra trước, xác minh sau:** dùng `--syntax-check`, `--list-hosts`, `--list-tasks`, `--check --diff` khi phù hợp, triển khai canary và chạy lại để đánh giá idempotence. Không xem các lệnh này là chứng minh đầy đủ cho mọi nhánh điều kiện runtime.

## 12. Bài tập tự kiểm tra

**Bài 1 — Hai họ hệ điều hành.** Một play chọn `hosts: web`, inventory có một host Ubuntu và một host Rocky Linux. Hãy viết hai task cài Nginx dùng `apt`/`dnf` với `when` theo `os_family`, nêu điều kiện nào phải được đáp ứng trước khi task dùng facts.

**Bài 2 — AND và OR.** Bạn muốn chạy task nếu host thuộc nhóm `web` **và** môi trường là `dev` hoặc `staging`. Viết `when` đúng, giải thích vì sao ba dòng điều kiện độc lập không mặc nhiên có nghĩa OR.

**Bài 3 — Nhóm canary có thể không tồn tại.** Vì sao `inventory_hostname in groups['canary']` có thể lỗi? Viết điều kiện an toàn nếu nhóm tùy chọn và đề xuất cách chặn deploy nếu nhóm canary là bắt buộc.

**Bài 4 — Result object.** Một task `command` có `register: probe`, `changed_when: false`, `failed_when: false` và trả `rc=2`. Task có được Ansible đánh dấu failed ngay không? Cần kiểm tra gì ở task sau để dừng rollout?

**Bài 5 — Skip và undefined.** Tại sao một task bị skip do `when` có thể khiến `probe.rc` không đọc được? Viết điều kiện bảo đảm result đã tồn tại, không bị skip và có `rc=0`.

**Bài 6 — Vòng lặp.** Danh sách gồm ba dictionary với `enabled` lần lượt là true, false, true. Viết task `file` tạo thư mục theo `item.path` khi `enabled=true`. Có bao nhiêu item được xử lý thật?

**Bài 7 — Canary và mở rộng.** Inventory có nhóm `web` (10 host), nhóm `canary` (1 host cũng thuộc `web`). Hãy viết lệnh kiểm tra tập host, lệnh chạy thử canary và lệnh mở rộng web; giải thích vì sao nhóm `canary` không phải cơ chế phân quyền.

**Bài 8 — Lỗi check mode.** Lần chạy `--check` trên máy mới không cài Nginx thật nhưng task `stat` sau đó báo thiếu config. Điều này có chứng minh playbook sẽ thất bại khi chạy thật không? Làm sao kiểm tra hợp lý?

**Gợi ý đối chiếu:** (1) `when: ansible_facts['os_family'] == 'Debian'` hoặc `RedHat`, cần gather/setup trước. (2) `'web' in group_names and deployment_environment in ['dev','staging']`. (3) dùng `groups.get('canary', [])`, và `assert` khi cần nhóm bắt buộc. (4) task vẫn có thể được đánh dấu thành công vì `failed_when: false`; dùng `probe.rc == 0` trong `assert` hoặc `fail`. (5) kiểm tra `probe is defined`, `not (probe is skipped)` rồi `probe.rc == 0`. (6) hai item có `enabled=true` được chạy. (7) `--list-hosts`, `--limit canary` rồi `--limit web`; phân quyền là lớp riêng. (8) là giới hạn của check mode khi task phụ thuộc nhau, cần chạy thật trên staging có thể khôi phục và xác minh trạng thái.

## Tổng kết

Rẽ nhánh theo **facts**, **nhóm host** và **kết quả tác vụ** giúp một playbook Ansible mô tả đúng nhiều loại máy và trạng thái vận hành mà không sao chép quy trình cho từng trường hợp. `when` chọn task theo điều kiện; `ansible_facts` cung cấp dữ liệu hệ thống đã thu thập; `group_names`/`groups` biểu diễn cấu trúc inventory; `register` cho phép task sau dựa trên trạng thái và đầu ra của task trước. Khi kết hợp với `loop`, điều kiện được xét theo từng phần tử, còn `until` có thể lặp lại một tác vụ để chờ điều kiện đạt được. Luôn kiểm tra biến, phân biệt kết quả bị skip với lỗi thật, chọn đúng host, thử các nhánh trên môi trường đại diện và xác minh sau triển khai để duy trì cấu hình hạ tầng nhất quán, có thể kiểm chứng và an toàn hơn.
