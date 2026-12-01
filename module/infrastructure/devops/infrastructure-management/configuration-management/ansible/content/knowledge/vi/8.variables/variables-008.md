# Phân biệt role defaults và role vars trong Ansible

## 1. Hai nơi khai báo biến cùng nằm trong một role nhưng có mục đích khác nhau

Ansible cho phép đóng gói các task, handler, template, tệp và biến thành **role** để tái sử dụng cấu hình hạ tầng. Một role có thể có hai tệp trông rất giống nhau:

- `roles/<role_name>/defaults/main.yml`: khai báo **giá trị mặc định**, được thiết kế để người dùng role ghi đè khi cần.
- `roles/<role_name>/vars/main.yml`: khai báo **biến của role có độ ưu tiên cao hơn**, phù hợp với những giá trị triển khai mà người viết role muốn kiểm soát chặt hơn.

Hai tệp đều chứa YAML ánh xạ tên biến tới giá trị; khác biệt lớn nhất nằm ở **thứ tự ưu tiên (variable precedence)**. Nếu hai nguồn cùng khai báo một tên biến, giá trị ở `vars/main.yml` thường thắng `defaults/main.yml`. Tuy nhiên, biến trong `vars/main.yml` cũng **không bất biến**: một số nguồn ưu tiên cao hơn vẫn có thể ghi đè.

Ví dụ, role cấu hình Nginx có thể cho phép người sử dụng chọn cổng nghe bằng `web_listen_port` trong `defaults/main.yml`. Nếu người viết lại khai báo `web_listen_port` trong `vars/main.yml`, giá trị từ `group_vars` hoặc `host_vars` thông thường sẽ không còn ghi đè được như mong đợi.

Trong hệ thống quản lý nhiều máy bằng Ansible, đây là lý do cần phân biệt rõ **tham số cấu hình được phép thay đổi theo môi trường** với **giá trị nội bộ do role quản lý**.

| Tiêu chí | `defaults/main.yml` | `vars/main.yml` |
|---|---|---|
| Mục đích chính | Cung cấp giá trị mặc định dễ tùy chỉnh | Cung cấp giá trị nội bộ hoặc ít dự kiến tùy chỉnh |
| Độ ưu tiên | Thấp nhất trong các nguồn biến thông thường của Ansible | Cao hơn inventory vars và play vars trong sơ đồ ưu tiên phổ biến |
| Ghi đè từ `group_vars` / `host_vars` | Có, nếu cùng tên biến | Thông thường không |
| Ghi đè bằng play vars | Có | Thông thường không |
| Ghi đè bằng role parameters hoặc `-e` | Có | Có thể |
| Ví dụ phù hợp | Cổng dịch vụ, đường dẫn cấu hình có thể thay đổi, tùy chọn tính năng | Bảng tên gói cố định, giá trị trung gian do role định nghĩa |
| Tệp tự được nạp | `defaults/main.yml` khi role được sử dụng | `vars/main.yml` khi role được sử dụng |

**Điểm quan trọng:** `vars` trong tên thư mục `roles/.../vars/` không đồng nghĩa với khóa `vars:` ở cấp play hoặc task. Chúng có thể cùng tạo biến Ansible nhưng thuộc **nguồn ưu tiên khác nhau**.

## 2. Cấu trúc role và cách Ansible nạp biến

Một role tên `web_config` có thể được tổ chức như sau:

~~~text
roles/
└── web_config/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    └── templates/
        └── site.conf.j2
~~~

Role dùng `defaults/main.yml` và `vars/main.yml` theo quy ước. Khi được nạp, những biến này có thể được tham chiếu trong task và template Jinja2 của role. Việc role được gọi qua `roles:`, `import_role` hay `include_role` còn ảnh hưởng **thời điểm và phạm vi công khai biến** cho các task ở bên ngoài role; vấn đề này sẽ được phân tích riêng ở phần sau.

Ví dụ giá trị **muốn cho phép tùy chỉnh**:

~~~yaml
# roles/web_config/defaults/main.yml
web_listen_port: 80
web_service_enabled: true
web_channel: default
~~~

Ví dụ giá trị **role chủ động kiểm soát**:

~~~yaml
# roles/web_config/vars/main.yml
web_package_name: nginx
web_channel: stable
~~~

Đối với `web_channel`, cả hai tệp cùng khai báo biến. Khi role sử dụng biến này mà không có nguồn ưu tiên cao hơn `role vars`, giá trị có hiệu lực là **`stable`**, không phải `default`.

Đây là tình huống có chủ đích để minh họa ưu tiên. Trong role thật, việc định nghĩa trùng một biến ở `defaults` và `vars` thường làm khó người sử dụng; nên xác định rõ biến nào được phép tùy chỉnh để tránh đặt trùng.

## 3. Thứ tự ưu tiên: role defaults thấp, role vars cao nhưng không cao nhất

Ansible có nhiều nguồn biến, với quy tắc ưu tiên riêng. Bảng sau chỉ trích **các nguồn liên quan đến bài học**, sắp từ thấp lên cao trong các tình huống phổ biến:

| Nguồn biến | Ví dụ | So với role defaults và role vars |
|---|---|---|
| **Role defaults** | `roles/web_config/defaults/main.yml` | Mức rất thấp; dễ bị ghi đè |
| Inventory group vars | `group_vars/web.yml` | Thắng role defaults, thường thua role vars |
| Inventory host vars | `host_vars/web01.yml` | Thắng role defaults, thường thua role vars |
| Play vars / vars files | `vars:` hoặc `vars_files:` trong play | Thắng role defaults, thường thua role vars |
| **Role vars** | `roles/web_config/vars/main.yml` | Cao hơn các nguồn inventory và play ở trên |
| Biến cấp block/task và một số biến tạo trong lúc chạy | `vars:` ở task, `set_fact`, `include_vars` | Có thể cao hơn role vars, tùy đúng loại nguồn |
| Role parameters | Biến truyền khi gọi role | Có độ ưu tiên cao; có thể ghi đè role vars |
| Extra vars | `ansible-playbook ... -e ...` | Cao nhất trong các nguồn biến thông thường |

~~~mermaid
flowchart BT
    D["Role defaults<br/>defaults/main.yml"] --> I["Inventory group_vars / host_vars"]
    I --> P["Play vars / vars_files"]
    P --> V["Role vars<br/>vars/main.yml"]
    V --> T["Task vars, một số biến runtime"]
    T --> R["Role parameters"]
    R --> E["Extra vars: -e"]
~~~

Sơ đồ thể hiện xu hướng ưu tiên cho **cùng một biến** trong các ngữ cảnh tương ứng, không phải toàn bộ danh sách precedence. Một số nguồn như facts, registered variables, include parameters và biến trong role dependencies có thứ tự riêng; khi gặp tình huống phức tạp, cần kiểm tra quy tắc ưu tiên phù hợp với phiên bản Ansible đang chạy.

Hai nguyên tắc không được nhầm:

1. **Độ ưu tiên** trả lời: nếu cùng một tên biến có nhiều giá trị khả dụng, giá trị nguồn nào được chọn?
2. **Phạm vi và thời điểm khả dụng** trả lời: biến có tồn tại tại play/task đang xét hay chưa?

Một biến có ưu tiên cao nhưng không nằm trong phạm vi của task hiện tại thì không tham gia quyết định giá trị cho task ấy. Đặc biệt, không nên mặc định mọi biến của role đều chỉ nằm trong role, vì cách gọi role và thiết lập công khai biến có thể khiến chúng được nhìn thấy ở các task khác.

### Đừng nhầm với ưu tiên cấu hình và tùy chọn dòng lệnh

`ansible.cfg`, biến môi trường `ANSIBLE_*` và tùy chọn như `-u`, `-f` là **nguồn điều khiển cấu hình hoặc CLI**. Trong khi đó `role defaults` và `role vars` thuộc **hệ thống biến Ansible**. Một số biến đặc biệt, chẳng hạn `ansible_user`, còn điều khiển kết nối và có thể ưu tiên hơn tùy chọn `-u`.

Riêng `-e` xuất hiện trên dòng lệnh nhưng thực chất **cấp extra vars**, nên không được xếp chung đơn giản với mọi tùy chọn CLI khác.

## 4. Thực hành đầy đủ: quan sát biến nào thắng trên localhost

Bài thực hành này chạy module `debug` trên control node, không cần SSH tới máy thật hoặc cài Nginx. Người học chỉ cần một môi trường có Ansible và quyền tạo các tệp YAML trong thư mục thực hành.

### 4.1. Cấu trúc thư mục

~~~text
ansible-role-demo/
├── inventory.yml
├── site.yml
├── group_vars/
│   └── all.yml
└── roles/
    └── web_config/
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        └── tasks/
            └── main.yml
~~~

Các tệp `group_vars/all.yml` và `roles/web_config/...` được đặt đúng quy ước để Ansible nạp biến và role theo cấu trúc dự án.

### 4.2. Inventory local

~~~yaml
# inventory.yml
all:
  hosts:
    localhost:
      ansible_connection: local
~~~

`ansible_connection: local` yêu cầu Ansible thực thi trên control node, không mở kết nối SSH tới host ngoài.

### 4.3. Role defaults: biến nên được phép ghi đè

~~~yaml
# roles/web_config/defaults/main.yml
web_listen_port: 80
web_channel: default
web_service_enabled: true
~~~

Giá trị ở đây là fallback: nếu người gọi role không cung cấp giá trị khác với ưu tiên cao hơn, role dùng cổng 80, kênh `default` và trạng thái bật dịch vụ.

### 4.4. Role vars: biến có ưu tiên cao hơn

~~~yaml
# roles/web_config/vars/main.yml
web_package_name: nginx
web_channel: stable
~~~

`web_package_name` chỉ xuất hiện ở role vars. `web_channel` có chủ đích trùng tên với biến ở role defaults để minh họa xung đột.

### 4.5. Biến của nhóm `all`

~~~yaml
# group_vars/all.yml
web_listen_port: 8080
web_channel: staging
~~~

Vì `localhost` thuộc nhóm `all`, hai biến này có thể áp dụng cho host. Chúng có ưu tiên cao hơn role defaults nhưng không cao bằng role vars.

### 4.6. Playbook khai báo play vars và gọi role

~~~yaml
# site.yml
---
- name: Kiểm tra độ ưu tiên biến trong role
  hosts: localhost
  gather_facts: false
  vars:
    web_listen_port: 9090
    web_channel: candidate
  roles:
    - role: web_config
~~~

`web_listen_port` và `web_channel` được đặt trong `vars:` của **play**, khác với `roles/web_config/vars/main.yml`.

### 4.7. Task của role quan sát kết quả

~~~yaml
# roles/web_config/tasks/main.yml
- name: Hiển thị giá trị biến có hiệu lực
  ansible.builtin.debug:
    msg:
      package_name: "{{ web_package_name }}"
      listen_port: "{{ web_listen_port }}"
      channel: "{{ web_channel }}"
      service_enabled: "{{ web_service_enabled }}"
~~~

Chạy từ thư mục `ansible-role-demo`:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

Kết quả minh họa của task `debug`:

~~~text
ok: [localhost] => {
    "msg": {
        "package_name": "nginx",
        "listen_port": "9090",
        "channel": "stable",
        "service_enabled": "True"
    }
}
~~~

Trong `msg`, các biểu thức Jinja2 được đặt bên trong chuỗi trích dẫn nên kết quả có thể hiển thị thành chuỗi. Điều cần quan sát là **giá trị được chọn theo nguồn**, không phải suy luận kiểu dữ liệu từ ví dụ hiển thị này.

| Tên biến | Các nguồn có khai báo | Giá trị quan sát | Lý do |
|---|---|---|---|
| `web_listen_port` | Defaults = 80, group vars = 8080, play vars = 9090 | **9090** | Play vars thắng hai nguồn thấp hơn |
| `web_channel` | Defaults = default, group vars = staging, play vars = candidate, role vars = stable | **stable** | Role vars thắng play vars, group vars và defaults |
| `web_package_name` | Role vars = nginx | **nginx** | Chỉ có một nguồn |
| `web_service_enabled` | Defaults = true | **true** | Không có nguồn nào ghi đè |

Điều dễ gây bất ngờ là `web_channel: candidate` trong playbook **không** thắng `web_channel: stable` trong role vars. Nếu `web_channel` là tham số mà người triển khai cần thay đổi giữa staging và production, vị trí khai báo ở `vars/main.yml` đang cản trở thiết kế đó.

## 5. Ghi đè bằng extra vars và role parameters

### 5.1. Dùng `-e` cho một lần chạy

Tạo tệp biến:

~~~yaml
# override.yml
web_listen_port: 7070
web_channel: canary
~~~

Chạy:

~~~bash
ansible-playbook -i inventory.yml site.yml -e @override.yml
~~~

Khi đó:

- `web_listen_port = 7070` thắng play vars `9090`.
- `web_channel = canary` thắng role vars `stable`.
- `web_package_name = nginx` và `web_service_enabled = true` vẫn giữ nguyên.

Extra vars có ưu tiên cao nhất trong hệ thống biến Ansible nên **có thể ghi đè cả role vars**. Vì vậy, không được coi `vars/main.yml` là nơi khai báo hằng số tuyệt đối hoặc nơi bắt buộc phải bảo vệ bí mật.

Với dữ liệu có kiểu số, boolean hoặc cấu trúc phức tạp, tệp YAML/JSON như ví dụ giúp giữ kiểu dữ liệu tốt hơn cách truyền `-e "web_listen_port=7070"`. Dạng `key=value` trên CLI thường cung cấp giá trị chuỗi.

### 5.2. Truyền biến khi gọi role

Ansible cho phép truyền tham số vào role:

~~~yaml
---
- name: Cấu hình web theo lựa chọn của playbook
  hosts: localhost
  gather_facts: false
  roles:
    - role: web_config
      vars:
        web_channel: canary
        web_listen_port: 7070
~~~

Trong trường hợp này, các giá trị được truyền trực tiếp khi gọi role có ưu tiên cao hơn `vars/main.yml` của chính role, nên role có thể quan sát `web_channel = canary`. Đây là một cách rõ ràng để tùy chỉnh **lần gọi role cụ thể**.

Tuy vậy, nếu cần mọi playbook hoặc mỗi nhóm host dễ dàng ghi đè `web_channel` từ inventory, giải pháp tự nhiên hơn là thiết kế biến đó trong **role defaults**, thay vì buộc mỗi nơi gọi phải truyền role parameters.

## 6. Chọn đúng vị trí cho một biến khi viết role

Một cách quyết định thực dụng là hỏi: **người dùng role có cần thay đổi biến này theo máy, môi trường hoặc lần triển khai không?**

| Nhu cầu | Vị trí nên xem xét | Ví dụ |
|---|---|---|
| Cấu hình dịch vụ có thể tùy chỉnh | `defaults/main.yml` | `web_listen_port`, `web_service_enabled` |
| Giá trị hợp lý cho đa số môi trường nhưng cho phép ghi đè | `defaults/main.yml` | `web_config_dir`, `web_worker_processes` |
| Bảng ánh xạ nội bộ role sử dụng để tính giá trị | `vars/main.yml` | `web_package_by_os` |
| Giá trị theo môi trường/nhóm host | `group_vars/` hoặc `host_vars/` | Cổng staging, hostname, đường dẫn đặc thù |
| Giá trị dùng riêng trong một play/task | `vars:` tại play/task phù hợp | `deployment_batch`, ngữ cảnh thao tác |
| Giá trị cấp riêng khi gọi một role | Role parameters | Tên site trong một lần gọi role |
| Ghi đè cho một lần thực thi | `-e` / `--extra-vars` | Mã phát hành chọn từ pipeline |
| Giá trị nhạy cảm | Vault hoặc nguồn bí mật được kiểm soát | Mật khẩu, khóa, token |

Ví dụ về bảng nội bộ trong role vars:

~~~yaml
# roles/web_config/vars/main.yml
web_package_by_os:
  Debian: nginx
  RedHat: nginx
~~~

Và tham số được phép tùy chỉnh:

~~~yaml
# roles/web_config/defaults/main.yml
web_listen_port: 80
web_server_name: _
web_service_enabled: true
~~~

Task có thể dùng facts đã thu thập để chọn gói phù hợp theo hệ điều hành:

~~~yaml
- name: Cài gói web theo họ hệ điều hành
  ansible.builtin.package:
    name: "{{ web_package_by_os[ansible_facts['os_family']] }}"
    state: present
~~~

Đoạn task này chỉ phù hợp khi `ansible_facts['os_family']` đã tồn tại và ánh xạ có key cho hệ điều hành đó; trong play thật phải thu thập facts hoặc cung cấp dữ liệu tương ứng. Bảng ở role vars có thể được ghi đè bởi nguồn ưu tiên cao hơn nhưng **không được xem là API cấu hình chính** của role.

### Cách sửa role khi inventory không ghi đè được

Giả sử đội vận hành muốn `group_vars/staging.yml` đặt `web_channel: staging` nhưng luôn thấy `stable` trong log.

Nguyên nhân có thể là role đã khai báo:

~~~yaml
# roles/web_config/vars/main.yml
web_channel: stable
~~~

Nếu `web_channel` được định nghĩa là **tham số có thể tùy chỉnh**, cách sửa thiết kế là bỏ biến đó khỏi `vars/main.yml` và đưa giá trị mặc định vào `defaults/main.yml`:

~~~yaml
# roles/web_config/defaults/main.yml
web_channel: stable
~~~

Khi đó, các giá trị từ `group_vars`, `host_vars` hoặc play vars có thể thắng `stable`. Trong ví dụ ở phần 4, play vars `web_channel: candidate` sẽ trở thành giá trị có hiệu lực khi không có nguồn cao hơn. Đây là thay đổi về **hợp đồng sử dụng role**, không chỉ là chuyển vị trí tệp.

## 7. Phạm vi biến của role và nguy cơ trùng tên

Độ ưu tiên không đồng nghĩa với việc role có vùng tên độc lập. Biến Ansible có thể được nhìn thấy bên ngoài role tùy cách gọi:

- Role khai báo tĩnh qua `roles:` hoặc `import_role` có cơ chế công khai defaults/vars ra play, phụ thuộc tùy chọn và cấu hình phiên bản Ansible.
- `ansible.builtin.include_role` nạp role động; tùy chọn `public` ảnh hưởng việc defaults/vars của role có được công khai cho các task tiếp theo trong play hay không.
- Khi một biến được đưa vào phạm vi của task khác, nó có thể xung đột với biến cùng tên ở nơi đó.

Ví dụ dùng role động:

~~~yaml
- name: Ví dụ role được include động
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Nạp role web_config
      ansible.builtin.include_role:
        name: web_config
        public: false
~~~

`public: false` giúp hạn chế xuất defaults/vars của role cho những task phía sau theo cơ chế của `include_role`. Nó **không biến các biến thành bí mật** và cũng không xóa những giá trị đã tồn tại độc lập ở inventory, play hoặc nguồn khác.

**Khuyến nghị đặt tên:** dùng tiền tố phản ánh role, chẳng hạn `web_listen_port`, `web_package_by_os`, `web_channel`. Tên chung chung như `port`, `user` hoặc `config` dễ va chạm khi nhiều role cùng tham gia một playbook.

Trong hệ thống thực tế, có thể dùng `ansible-doc ansible.builtin.include_role` để xem các tham số hỗ trợ trong phiên bản Ansible đang dùng, đặc biệt khi cần kiểm soát cách công khai biến.

## 8. Lưu ý về biến cấu trúc, Jinja2 và cách ghi đè

### Biến dạng dictionary không phải lúc nào cũng được ghép từng trường

Giả sử defaults có:

~~~yaml
# roles/web_config/defaults/main.yml
web_settings:
  port: 80
  access_log: true
~~~

Inventory ghi đè:

~~~yaml
# group_vars/all.yml
web_settings:
  port: 8080
~~~

Theo cách xử lý mặc định thông thường, **toàn bộ dictionary `web_settings` được thay bởi giá trị có độ ưu tiên cao hơn**; không nên mặc định `access_log: true` vẫn được giữ lại. Vì thế, template tham chiếu `web_settings.access_log` có thể gặp giá trị không xác định.

Các phương án thiết kế gồm khai báo từng tùy chọn thành biến riêng, cung cấp đầy đủ cấu trúc khi ghi đè hoặc kết hợp dictionary **có chủ đích** bằng filter Jinja2 phù hợp:

~~~yaml
# roles/web_config/defaults/main.yml
web_settings_defaults:
  port: 80
  access_log: true
web_settings_overrides: {}
~~~

~~~yaml
# task hoặc nơi dùng biến
- name: Hiển thị cấu hình sau khi ghép
  ansible.builtin.debug:
    var: web_settings_defaults | combine(web_settings_overrides)
~~~

Với cách này, inventory chỉ cần đặt `web_settings_overrides`. Filter `combine` ghép hai dictionary một cách tường minh; nếu cần ghép sâu nhiều tầng, phải chọn tùy chọn tương ứng và kiểm tra kết quả.

### Biến có thể chứa biểu thức Jinja2

Ví dụ mặc định:

~~~yaml
# roles/web_config/defaults/main.yml
web_site_root: "/srv/www/{{ inventory_hostname }}"
~~~

Khi biến được sử dụng trong task/template phù hợp, `inventory_hostname` phản ánh host logic đang được xử lý. Kết quả có thể khác giữa các máy dù cùng lấy giá trị từ role defaults.

Không nên suy từ việc biến xuất hiện trong YAML rằng mọi biểu thức đã được tính ngay khi tệp được nạp. Nhiều giá trị được Ansible template khi sử dụng trong đúng ngữ cảnh. Với biểu thức tham chiếu biến khác, cần chú ý biến bị ghi đè hoặc chưa định nghĩa.

## 9. Bảo mật: role vars không phải nơi khóa bí mật

Do có ưu tiên cao, `vars/main.yml` đôi khi bị hiểu nhầm là nơi cất các giá trị “không cho thay đổi”. Đây không phải cơ chế kiểm soát truy cập:

- Biến trong role vars vẫn có thể bị ghi đè bằng extra vars hoặc các nguồn ưu tiên cao phù hợp.
- Giá trị nằm trong YAML plaintext có thể bị đọc từ repository, artifact hoặc bản sao lưu.
- Một task `debug` hoặc output có mức verbose cao có thể vô tình hiển thị bí mật.
- Dữ liệu từ inventory động hoặc kho secrets vẫn cần được kiểm soát quyền truy cập và log.

Đối với mật khẩu, token hay khóa, sử dụng **Ansible Vault** hoặc giải pháp quản lý bí mật phù hợp, sau đó hạn chế log và dùng `no_log: true` cho các task cần thiết. Quyết định đặt biến trong defaults hay vars chủ yếu dựa trên **khả năng tùy chỉnh và precedence**, không phải mức độ bí mật.

Với nhiều môi trường, cũng nên hạn chế dùng `-e password=...` ở dạng chuỗi rõ, vì shell history và công cụ quan sát tiến trình có thể làm lộ giá trị.

## 10. Chẩn đoán khi biến không nhận giá trị mong muốn

Khi role chạy sai cổng hoặc sai tên gói dù đã cập nhật `host_vars`, nên kiểm tra lần lượt:

1. **Xác định biến thực tế được dùng:** task hoặc template đang tham chiếu `web_listen_port`, `web_channel` hay một biến khác?
2. **Tìm tất cả nguồn của cùng tên biến trong phạm vi được phép kiểm tra:** role defaults, role vars, inventory, group vars, host vars, play vars, task vars, role parameters, extra vars.
3. **So sánh độ ưu tiên:** nếu biến có mặt trong role vars, việc đổi giá trị ở group vars thường không đủ.
4. **Xét ngữ cảnh:** host nào, play/task nào và role được gọi qua `roles`, `import_role` hay `include_role`?
5. **Kiểm tra giá trị tại điểm sử dụng:** thêm task debug tạm thời cho các giá trị không nhạy cảm.
6. **Kiểm tra biến được truyền lúc chạy:** `-e` hoặc tham số role có thể làm kết quả khác với inventory.

Ví dụ debug ở bên trong role:

~~~yaml
- name: Quan sát các giá trị không nhạy cảm
  ansible.builtin.debug:
    msg:
      host: "{{ inventory_hostname }}"
      web_listen_port: "{{ web_listen_port }}"
      web_channel: "{{ web_channel }}"
~~~

Để kiểm tra cú pháp và các host sẽ được chọn trước khi chạy:

~~~bash
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --list-hosts
~~~

Với ví dụ local trong bài, có thể chạy thật module `debug` mà không thay đổi hệ thống:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

`ansible-inventory -i inventory.yml --host localhost` giúp quan sát biến inventory nhưng **không cho biết đầy đủ mọi play vars hoặc role vars có hiệu lực tại task**. Khi cần xác minh thứ tự ưu tiên, hãy đối chiếu nguồn khai báo và xem giá trị ở chính task đang dùng nó.

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Đổi `group_vars` nhưng role vẫn dùng giá trị cũ | Cùng biến được khai báo trong `vars/main.yml` | Đưa biến có thể tùy chỉnh sang defaults hoặc truyền tham số role phù hợp |
| Biến trong `defaults` không xuất hiện như mong đợi | Đã bị inventory/play vars/role vars ghi đè | Xác định nguồn thắng theo precedence |
| `-e` thay được cả biến role vars | Extra vars có ưu tiên rất cao | Không dựa vào role vars như cơ chế bảo vệ giá trị |
| Biến xuất hiện ở task ngoài role | Defaults/vars của role được công khai theo cách gọi | Kiểm soát exposure và đặt tên biến có tiền tố |
| Override một trường làm mất trường khác của dictionary | Dictionary bị thay toàn bộ khi ghi đè | Tách biến hoặc ghép dictionary tường minh |
| Tên biến giống nhau giữa hai role | Không có namespace tách biệt bắt buộc | Dùng tên có tiền tố role và tránh xuất biến không cần thiết |
| In giá trị bí mật vào log | Dùng `debug`/verbosity không phù hợp | Dùng Vault, `no_log` và giới hạn log |

## 11. Bài thực hành củng cố

Sử dụng dự án `ansible-role-demo` ở phần 4 để kiểm tra từng tình huống:

1. Chạy playbook ban đầu. Ghi lại bốn giá trị quan sát được, đặc biệt phân biệt `web_listen_port = 9090` và `web_channel = stable`.
2. Xóa khai báo `web_listen_port` ở `vars:` của play. Chạy lại và giải thích vì sao giá trị trở thành **8080**.
3. Xóa tiếp khai báo `web_listen_port` trong `group_vars/all.yml`. Chạy lại và giải thích vì sao giá trị trở thành **80** từ role defaults.
4. Đưa `web_listen_port` trở lại play vars, rồi chạy với `-e @override.yml` để kiểm tra vì sao giá trị được chọn là **7070**.
5. Xóa khai báo `web_channel` trong `vars/main.yml` nhưng giữ giá trị trong `defaults/main.yml`. Chạy lại và xác định vai trò của play vars `candidate`.
6. Thêm tham số `web_channel: canary` ngay tại lời gọi role; so sánh kết quả với khai báo ở play vars.
7. Thử dictionary `web_settings` của phần 8 để thấy việc ghi đè dictionary có thể làm mất key không được khai báo lại.

Qua các tình huống trên, có thể rút ra quy tắc thiết kế trực tiếp: **đặt thông số mà người dùng role cần tùy chỉnh vào `defaults/main.yml`; đặt giá trị nội bộ ít cần ghi đè vào `vars/main.yml`; dùng role parameters hoặc extra vars khi cần điều chỉnh cho một lần gọi/chạy**. Kết hợp quy tắc này với inventory, biến Jinja2 và kiểm tra trước khi chạy sẽ giúp role được tái sử dụng nhất quán trên nhiều máy và môi trường.
