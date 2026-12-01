# Phân biệt import tĩnh và include động

Khi một playbook lớn dần, việc đặt toàn bộ task trong một file khiến nội dung khó đọc, khó kiểm thử và khó tái sử dụng. Ansible cho phép chia nhỏ playbook thành các tệp task, playbook con và roles, sau đó ghép chúng lại bằng hai họ từ khóa: **`import_*`** và **`include_*`**.

Điểm khác biệt cốt lõi nằm ở **thời điểm Ansible nạp nội dung**:

- **Import tĩnh (static import)** được Ansible xử lý khi phân tích playbook. Các task được import trở thành một phần của cấu trúc playbook đã mở rộng trước khi thực thi.
- **Include động (dynamic include)** được xử lý trong lúc play đang chạy. Ansible chỉ nạp nội dung được include khi task include đó được thực thi.

Khác biệt này ảnh hưởng đến điều kiện `when`, tags, vòng lặp, biến, thứ tự hiển thị trong output và khả năng lựa chọn nội dung theo dữ liệu runtime. Bài học thuộc chương **Tái sử dụng** của module Ansible về quản lý cấu hình hạ tầng bằng inventory, playbook, roles, collections và Jinja2. Mục tiêu là chọn đúng kiểu ghép nội dung, chia sẻ task/role có kiểm soát và giữ playbook dễ đọc khi phát triển từ một máy lab lên nhiều nhóm máy.

## 1. Hai cách tái sử dụng nội dung trong Ansible

Một playbook có thể tách công việc thành những phần có trách nhiệm rõ ràng:

```text
site.yml
  |
  +-- tasks/common.yml
  |
  +-- tasks/web.yml
  |
  +-- roles/
       +-- baseline/
       +-- nginx/
       +-- monitoring/
```

Ansible hỗ trợ các từ khóa chính sau:

| Cú pháp | Loại | Nội dung được nạp |
| --- | --- | --- |
| `ansible.builtin.import_tasks` | Import tĩnh | Tệp task |
| `ansible.builtin.include_tasks` | Include động | Tệp task |
| `ansible.builtin.import_role` | Import tĩnh | Role |
| `ansible.builtin.include_role` | Include động | Role |
| `import_playbook` | Import tĩnh | Playbook khác ở cấp playbook |

Các từ khóa import/include có tên gần giống nhau nhưng không thể thay thế máy móc. Khi lựa chọn, hãy trả lời câu hỏi: **Nội dung cần được xác định ngay khi Ansible phân tích playbook, hay chỉ biết được trong lúc play đang chạy?**

## 2. Import tĩnh và include động hoạt động ở thời điểm nào?

### 2.1. Import tĩnh

Với `import_tasks`, Ansible đọc tệp task và mở rộng các task vào cấu trúc playbook trong giai đoạn phân tích. Ví dụ:

```yaml
---
- name: Cau hinh web
  hosts: web

  tasks:
    - name: Nap cac task chuan bi
      ansible.builtin.import_tasks: tasks/prepare.yml

    - name: Nap cac task web
      ansible.builtin.import_tasks: tasks/web.yml
```

Giả sử `tasks/prepare.yml` chứa:

```yaml
- name: Tao thu muc ung dung
  ansible.builtin.file:
    path: /opt/demo-app
    state: directory
    mode: "0755"

- name: Tao thu muc log
  ansible.builtin.file:
    path: /var/log/demo-app
    state: directory
    mode: "0755"
```

Sau khi import tĩnh, hai task trên được xem như các task của play tại vị trí import. Khi xem cấu trúc task hoặc dùng công cụ phân tích playbook, nội dung import tĩnh thường có thể được nhìn thấy từ trước khi thực thi.

### 2.2. Include động

Với `include_tasks`, Ansible thực thi một task include; khi task đó đến lượt chạy và điều kiện của nó đạt, Ansible mới nạp các task trong tệp được chỉ định:

```yaml
---
- name: Cau hinh ung dung
  hosts: all

  tasks:
    - name: Chon nhom task theo he dieu hanh
      ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] }}.yml"
      when: ansible_facts['os_family'] is defined
```

Nếu `os_family` là `Debian`, Ansible có thể nạp `tasks/Debian.yml`; nếu là `RedHat`, nó có thể nạp `tasks/RedHat.yml`. Vì tên tệp được quyết định bằng biến có sẵn lúc chạy, include động phù hợp với nội dung được lựa chọn theo dữ liệu runtime.

### 2.3. Sơ đồ quyết định

```text
Playbook được phân tích
        |
        +-- import_tasks / import_role
        |       |
        |       v
        |   Mở rộng nội dung tĩnh
        |       |
        |       v
        |   Thực thi các task đã mở rộng
        |
        +-- include_tasks / include_role
                |
                v
          Chờ task include đến lượt
                |
                v
          Đánh giá điều kiện/biến
                |
                v
          Nạp nội dung được chọn
                |
                v
          Thực thi các task được include
```

Sự khác biệt về thời điểm nạp là cơ sở để hiểu các quy tắc tiếp theo về `when`, `loop`, tags và biến.

## 3. import_tasks: tách task khi cấu trúc đã biết

### 3.1. Cú pháp cơ bản

Giả sử cấu trúc:

```text
project/
├── site.yml
└── tasks/
    ├── common.yml
    └── web.yml
```

Trong `site.yml`:

```yaml
---
- name: Cau hinh web
  hosts: web
  become: true

  tasks:
    - name: Nap task chung
      ansible.builtin.import_tasks: tasks/common.yml

    - name: Nap task web
      ansible.builtin.import_tasks: tasks/web.yml
```

`import_tasks` chỉ ghép task vào play; bản thân nó không tạo một play mới hoặc một phạm vi host riêng. Các task được import sử dụng host pattern, connection, privilege và strategy của play chứa chúng, trừ khi từng task có thiết lập phù hợp khác.

### 3.2. Điều kiện when trên import

Với import tĩnh, điều kiện `when` gắn trên import được áp dụng cho **từng task được import**. Mỗi task được đánh giá điều kiện khi đến lượt thực thi.

```yaml
- name: Import cac task neu host la Debian
  ansible.builtin.import_tasks: tasks/debian.yml
  when: ansible_facts['os_family'] == 'Debian'
```

Điều này khác cách nhiều người mới hình dung là điều kiện chỉ kiểm tra một lần trước khi cả tệp chạy. Nếu task đầu tiên trong `debian.yml` thay đổi biến mà task tiếp theo dùng trong điều kiện, kết quả điều kiện của task sau có thể khác.

Ví dụ:

```yaml
# tasks/example.yml
- name: Dat bien da san sang
  ansible.builtin.set_fact:
    package_phase_ready: true

- name: Buoc chi chay khi phase chua san sang
  ansible.builtin.debug:
    msg: "Buoc nay co the bi skip sau khi task truoc dat bien"
  when: not (package_phase_ready | default(false))
```

Nếu import tệp với `when: package_phase_ready is not defined`, điều kiện được gắn lên từng task. Task đầu có thể chạy và thiết lập biến; task sau được đánh giá lại và có thể bị skip.

Vì vậy, khi điều kiện chỉ nhằm quyết định **có nạp cả nhóm task hay không**, include động thường dễ diễn đạt hơn.

### 3.3. Tham số và biến

Bạn có thể truyền biến vào nội dung task qua từ khóa `vars` trên import:

```yaml
- name: Import task voi tham so moi truong
  ansible.builtin.import_tasks: tasks/app.yml
  vars:
    app_environment: staging
    app_port: 8081
```

Trong tệp task, sử dụng `app_environment` và `app_port` như biến thông thường. Lưu ý biến vẫn tuân theo hệ thống precedence và phạm vi biến Ansible; import không tạo namespace tự động.

Nếu cần nhiều bộ giá trị cho cùng một nhóm task ở runtime, `include_tasks` kết hợp `loop` thường phù hợp hơn.

## 4. include_tasks: nạp task theo điều kiện hoặc dữ liệu runtime

### 4.1. Include theo điều kiện

```yaml
- name: Chi nap task cau hinh nginx khi duoc bat
  ansible.builtin.include_tasks: tasks/configure-nginx.yml
  when: enable_nginx | default(false) | bool
```

Ở đây điều kiện được áp dụng cho **task include**. Nếu điều kiện sai, tệp task không được nạp và các task bên trong không được thực thi.

Đây là khác biệt quan trọng với điều kiện đặt trên `import_tasks`, vốn được áp dụng cho từng task được import.

### 4.2. Include theo biến tên tệp

```yaml
- name: Chon task theo OS family
  ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] }}.yml"
```

Biến `ansible_facts['os_family']` được dùng để chọn tệp tại thời điểm task include chạy. Cần bảo đảm tệp tương ứng tồn tại và giá trị biến thuộc tập được hỗ trợ.

Nếu tên tệp được hình thành từ input không tin cậy, hãy whitelist trước:

```yaml
- name: Kiem tra OS family duoc ho tro
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "OS family chua duoc role ho tro"

- name: Nap task theo OS family
  ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] }}.yml"
```

Whitelist ngăn việc chọn đường dẫn tùy ý và làm rõ phạm vi nền tảng mà dự án hỗ trợ.

### 4.3. Include cùng biến

```yaml
- name: Nap task voi tham so
  ansible.builtin.include_tasks:
    file: tasks/configure-app.yml
    apply:
      become: true
      tags:
        - application
  vars:
    app_name: billing-api
    app_port: 8080
```

Trong ví dụ, `vars` truyền dữ liệu cho task được include. Khối `apply` áp dụng một số thuộc tính task cho các task bên trong; ở đây yêu cầu chúng dùng privilege escalation và nhận tag `application`. Cần phân biệt tag của chính task include với tag được áp dụng cho các task con; mục 8 giải thích cụ thể hơn.

## 5. Khác biệt quan trọng của when giữa import và include

Đây là một trong những khác biệt ngữ nghĩa có ảnh hưởng lớn nhất.

### 5.1. when trên import được áp dụng lên từng task con

```yaml
- name: Import task neu app chua duoc bat
  ansible.builtin.import_tasks: tasks/app.yml
  when: not (app_enabled | default(false))
```

Ansible áp dụng điều kiện cho mỗi task sau khi mở rộng import. Nếu một task thay đổi `app_enabled`, điều kiện ở task tiếp theo có thể cho kết quả khác.

### 5.2. when trên include chỉ quyết định có nạp nội dung không

```yaml
- name: Nap nhom task khi app chua duoc bat
  ansible.builtin.include_tasks: tasks/app.yml
  when: not (app_enabled | default(false))
```

Điều kiện chỉ kiểm tra task include. Khi điều kiện đạt, các task bên trong được nạp và chạy theo cấu hình riêng của chúng; điều kiện không tự động được gắn lên từng task con.

### 5.3. So sánh

| Trường hợp | `import_tasks` | `include_tasks` |
| --- | --- | --- |
| `when` ở dòng import/include | Được gắn vào từng task được import | Đánh giá trên task include |
| Một task con thay đổi biến điều kiện | Task con tiếp theo có thể được đánh giá lại và bị skip | Các task con vẫn tiếp tục, trừ khi bản thân có điều kiện |
| Mục đích phù hợp | Áp dụng điều kiện chung lên các task được import | Chọn có nạp cả nhóm task hay không |
| Chọn file bằng biến runtime | Hạn chế do import cần cấu trúc tĩnh | Phù hợp với đường dẫn động |

Nếu muốn tất cả task con của include đều nhận cùng điều kiện, đặt `when` trực tiếp trên các task con, dùng `apply` khi phù hợp với thuộc tính được hỗ trợ hoặc tổ chức block bên trong file task. Không nhầm `when` trên include với `when` được kế thừa bởi task con.

## 6. Vòng lặp: include_tasks linh hoạt hơn import_tasks

### 6.1. Loop với include_tasks

```yaml
- name: Nap task cho tung ung dung
  ansible.builtin.include_tasks: tasks/app.yml
  loop:
    - {name: api, port: 8080}
    - {name: admin, port: 9090}
  loop_control:
    loop_var: app_item
```

Trong `tasks/app.yml`:

```yaml
- name: In thong tin ung dung
  ansible.builtin.debug:
    msg: "{{ app_item.name }} listen {{ app_item.port }}"
```

Mỗi phần tử vòng lặp kích hoạt một lần include động; các task trong file dùng biến `app_item` của lần include tương ứng. Dùng `loop_control.loop_var` giúp tránh xung đột với biến `item` mặc định của vòng lặp bên trong file task.

### 6.2. Vì sao import_tasks không dùng loop giống include_tasks?

Import tĩnh được mở rộng khi phân tích playbook, nên cấu trúc task phải biết trước. Ansible không xử lý `loop` trực tiếp trên `import_tasks` theo cách lặp một lần import cho từng item như include động.

Nếu cần lặp nhóm task với tham số khác nhau, dùng `include_tasks` kết hợp `loop`, hoặc đóng gói logic trong role phù hợp rồi gọi role theo cấu trúc hỗ trợ.

### 6.3. Vòng lặp lồng nhau

Nếu file task được include có vòng lặp riêng, luôn đặt tên biến khác nhau:

```yaml
- name: Nap task cho tung app
  ansible.builtin.include_tasks: tasks/app-users.yml
  loop: "{{ applications }}"
  loop_control:
    loop_var: app_item
```

Trong `tasks/app-users.yml`:

```yaml
- name: Tao tung user cua app
  ansible.builtin.debug:
    msg: "app={{ app_item.name }} user={{ user_item }}"
  loop: "{{ app_item.users }}"
  loop_control:
    loop_var: user_item
```

Nếu cả hai vòng đều sử dụng `item`, biến vòng trong có thể che khuất giá trị vòng ngoài và khiến biểu thức khó hiểu hoặc sai.

## 7. import_role và include_role

Roles đóng gói tasks, handlers, defaults, vars, templates, files và metadata theo cấu trúc chuẩn của Ansible. Bạn có thể nạp role tĩnh hoặc động.

### 7.1. import_role: nạp role tĩnh

```yaml
- name: Import role nginx
  ansible.builtin.import_role:
    name: nginx
```

Ansible đưa nội dung role vào play trong giai đoạn phân tích. Cách này phù hợp khi cấu trúc role được biết trước, muốn nội dung hiển thị như một phần của playbook và không cần lặp/nạp role động.

### 7.2. include_role: nạp role động

```yaml
- name: Chon role theo bien runtime
  ansible.builtin.include_role:
    name: "{{ selected_role }}"
  when: enable_component | bool
```

Role được chọn và nạp khi task include đến lượt chạy. Phù hợp khi tên role, điều kiện hoặc tham số chỉ được quyết định tại runtime.

Tên role nên đến từ tập giá trị đã kiểm soát. Không lấy tùy ý một chuỗi từ input bên ngoài rồi nạp role bất kỳ.

### 7.3. Bảng so sánh

| Nhu cầu | import_role | include_role |
| --- | --- | --- |
| Nạp tĩnh một role biết trước | Phù hợp | Có thể dùng nhưng không cần tính động |
| Chọn role bằng biến runtime | Không phù hợp với import tĩnh | Phù hợp |
| Lặp role với nhiều tham số | Không dùng loop trực tiếp theo cách include | Hỗ trợ loop trên task include |
| when tại dòng gọi | Áp dụng theo cơ chế import lên task role được import | Quyết định có include role hay không |
| apply một số thuộc tính lên task con | Dùng thuộc tính import phù hợp | Có tham số `apply` cho thuộc tính task được hỗ trợ |
| Vai trò trong output/task listing | Task role mở rộng tĩnh | Task include thể hiện việc nạp động |

Ví dụ loop trên role:

```yaml
- name: Cai dat nhieu thanh phan qua cung role
  ansible.builtin.include_role:
    name: install_component
  loop:
    - {component: api, version: "1.2"}
    - {component: worker, version: "2.0"}
  loop_control:
    loop_var: component_item
```

Trong role, biến `component_item` có thể được dùng nếu được truyền vào scope phù hợp. Với nội dung role được tái sử dụng nhiều nơi, nên xác định rõ interface biến trong defaults/vars và tránh phụ thuộc tên biến loop ngầm.

## 8. Tags và apply khi dùng include động

Tags là một điểm dễ gây bất ngờ. Với import tĩnh, tags trên import được áp dụng xuống các task được import. Với include động, tag đặt trên task include điều khiển việc chạy chính include đó; không tự động có nghĩa các task con đều mang tag tương tự.

### 8.1. Tags trên import

```yaml
- name: Import cau hinh web
  ansible.builtin.import_tasks: tasks/web.yml
  tags:
    - web
```

Tag `web` được kế thừa bởi các task import. Khi chạy:

```bash
ansible-playbook site.yml --tags web
```

các task được import với tag tương ứng có thể được chọn theo cơ chế tag filtering.

### 8.2. Tags trên include động

```yaml
- name: Include task cau hinh web
  ansible.builtin.include_tasks: tasks/web.yml
  tags:
    - web
```

Ở đây tag gắn lên **task include**. Để tag cũng áp dụng cho các task bên trong, dùng `apply`:

```yaml
- name: Include task va ap dung tag cho task con
  ansible.builtin.include_tasks:
    file: tasks/web.yml
    apply:
      tags:
        - web
  tags:
    - web
```

Tag ngoài giúp chọn task include; `apply.tags` gắn tag cho task con sau khi được nạp. Khi review tag, hãy kiểm tra cả hai lớp để tránh tình huống include bị chọn nhưng task con không được chạy theo lựa chọn tag như mong đợi.

### 8.3. Apply privilege hoặc thuộc tính khác

`apply` cũng có thể truyền một số thuộc tính task tới các task được include, ví dụ:

```yaml
- name: Include nhom task voi become
  ansible.builtin.include_tasks:
    file: tasks/system-config.yml
    apply:
      become: true
      tags:
        - system
  tags:
    - system
```

Không phải mọi thuộc tính đều được hỗ trợ theo cùng cách. Hãy xem tài liệu `ansible.builtin.include_tasks` của phiên bản đang dùng để biết các thuộc tính hợp lệ của `apply`.

## 9. import_playbook: ghép playbook ở cấp cao nhất

`import_playbook` dùng để ghép một playbook vào playbook khác. Nó khác `import_tasks` ở chỗ nội dung import là **một hoặc nhiều play**, không phải danh sách task bên trong một play.

Ví dụ:

```yaml
---
- name: Import playbook baseline
  ansible.builtin.import_playbook: playbooks/baseline.yml

- name: Import playbook application
  ansible.builtin.import_playbook: playbooks/application.yml
```

Các file được import chứa play riêng:

```yaml
---
- name: Cau hinh baseline
  hosts: all
  tasks:
    - name: Tao thu muc chung
      ansible.builtin.file:
        path: /opt/company
        state: directory
```

`import_playbook` được dùng ở cấp playbook, không đặt bên trong `tasks:` của một play. Ansible không có cặp `include_playbook` động tương đương trong cách dùng thông thường. Nếu cần điều phối nội dung theo runtime bên trong một play, hãy xem xét `include_tasks` hoặc `include_role`.

## 10. Biến, handlers và phạm vi tái sử dụng

### 10.1. Biến truyền vào nội dung import/include

Cả import và include đều có thể sử dụng biến trong ngữ cảnh play/role. Khi cần truyền tham số, dùng `vars` một cách rõ ràng:

```yaml
- name: Include task voi tham so app
  ansible.builtin.include_tasks: tasks/app.yml
  vars:
    app_name: reporting-api
    app_port: 8088
```

Trong file task, các biến này có thể được sử dụng trực tiếp. Tuy nhiên, Ansible có hệ thống precedence; một biến có cùng tên từ nguồn có ưu tiên cao hơn có thể ảnh hưởng kết quả. Để tránh xung đột, dùng tiền tố theo role hoặc component, ví dụ `reporting_app_port`.

### 10.2. Handlers trong file task được tái sử dụng

Không đặt mục `handlers:` bên trong một file task được nạp bằng `import_tasks` hoặc `include_tasks`; file task chứa các task. Handler nên được khai báo trong phần `handlers:` của play hoặc trong cấu trúc `handlers/main.yml` của role.

Task được import/include có thể notify handler đã được nạp trong play:

```yaml
- name: Cap nhat file app
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Reload demo app
```

Trong play:

```yaml
handlers:
  - name: Reload demo app
    ansible.builtin.service:
      name: demo-app
      state: reloaded
```

Handler được xử lý theo quy tắc chung của Ansible; import/include không tự tạo một hệ thống handler riêng.

### 10.3. Import/include không tạo process hay host mới

Một lỗi hiểu nhầm là nghĩ include tạo một phiên Ansible riêng hoặc chạy trên control node. Thực tế, task được nạp trở thành một phần của play hiện tại và chạy theo host, connection, privilege, strategy, tags và các thuộc tính áp dụng tại ngữ cảnh đó.

Sự khác nhau import/include nằm ở **thời điểm nạp và cách thuộc tính được áp dụng**, không phải nơi module thực thi.

## 11. Quy tắc lựa chọn theo tình huống

| Tình huống | Lựa chọn gợi ý | Lý do |
| --- | --- | --- |
| Tách một danh sách task cố định thành file riêng | `import_tasks` | Cấu trúc tĩnh, dễ phân tích |
| Nạp một tập task chỉ khi biến runtime đạt điều kiện | `include_tasks` | Điều kiện điều khiển việc nạp nhóm task |
| Chọn file task theo OS family/facts | `include_tasks` | Có thể quyết định đường dẫn lúc chạy |
| Chạy cùng nhóm task cho từng phần tử cấu hình | `include_tasks` + `loop` | Nạp task động theo từng item |
| Role nền tảng luôn chạy trong play | `import_role` hoặc khai báo role trong play | Nội dung biết trước |
| Chọn role theo biến runtime | `include_role` | Có thể tính tên role khi chạy |
| Chia playbook thành các playbook cấp cao | `import_playbook` | Ghép các play tĩnh |
| Muốn tag trên import lan xuống task con | `import_tasks`/ `import_role` | Thuộc tính được kế thừa theo cơ chế import |
| Muốn tag trên dynamic include áp dụng xuống task con | `include_tasks`/ `include_role` với `apply.tags` | Chỉ rõ tag của task con |

Quy tắc thực hành dễ nhớ:

- Chọn **import** khi cấu trúc đã biết và cần mở rộng tĩnh.
- Chọn **include** khi cần quyết định nội dung trong lúc thực thi, có điều kiện hoặc lặp.
- Nếu không có nhu cầu động, chọn phương án đơn giản nhất và giữ quy ước thống nhất trong repository.

## 12. Bài thực hành: so sánh import và include

Lab sử dụng `localhost` và các task `debug` để quan sát hành vi mà không thay đổi hệ thống.

### 12.1. Cấu trúc thư mục

```text
ansible-reuse-lab/
├── inventory.ini
├── site-import.yml
├── site-include.yml
└── tasks/
    ├── static-tasks.yml
    └── dynamic-tasks.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

File `tasks/static-tasks.yml`:

```yaml
- name: Task static thu nhat
  ansible.builtin.debug:
    msg: "static task one"

- name: Task static thu hai
  ansible.builtin.debug:
    msg: "static task two"
```

File `tasks/dynamic-tasks.yml`:

```yaml
- name: Task dynamic theo bien
  ansible.builtin.debug:
    msg: "dynamic component={{ component_name }}"
```

### 12.2. Playbook import

File `site-import.yml`:

```yaml
---
- name: Demo static import
  hosts: lab
  gather_facts: false

  tasks:
    - name: Import static tasks
      ansible.builtin.import_tasks: tasks/static-tasks.yml
      tags:
        - static-demo
```

Các task trong file được mở rộng tĩnh. Có thể quan sát với:

```bash
ansible-playbook -i inventory.ini site-import.yml --list-tasks
ansible-playbook -i inventory.ini site-import.yml --list-tags
ansible-playbook -i inventory.ini site-import.yml --syntax-check
ansible-playbook -i inventory.ini site-import.yml
```

### 12.3. Playbook include

File `site-include.yml`:

```yaml
---
- name: Demo dynamic include
  hosts: lab
  gather_facts: false

  vars:
    components:
      - api
      - worker

  tasks:
    - name: Include task cho tung component
      ansible.builtin.include_tasks: tasks/dynamic-tasks.yml
      loop: "{{ components }}"
      loop_control:
        loop_var: component_name
```

Chạy:

```bash
ansible-playbook -i inventory.ini site-include.yml --list-tasks
ansible-playbook -i inventory.ini site-include.yml --syntax-check
ansible-playbook -i inventory.ini site-include.yml
```

Output sẽ có task include và các lần include tương ứng với `api`, `worker`. Công cụ `--list-tasks` thường không thể hiện đầy đủ task động chưa được nạp trong cùng cách như import tĩnh; đây là khác biệt có thể quan sát khi review cấu trúc.

### 12.4. Thử khác biệt when

Tạo biến:

```yaml
vars:
  run_group: false
```

Với include:

```yaml
- name: Chi nap neu run_group true
  ansible.builtin.include_tasks: tasks/static-tasks.yml
  when: run_group | bool
```

Khi `run_group` false, tệp không được nạp. Với import cùng điều kiện, nội dung task được import tĩnh và điều kiện được áp dụng lên từng task. Hãy so sánh output để quan sát sự khác nhau.

### 12.5. Kiểm tra an toàn

Lab chỉ sử dụng `debug`, `assert` và include/import task file; không cài package hoặc sửa cấu hình hệ thống. Trước khi áp dụng mẫu tương tự vào role triển khai thật, hãy thay debug bằng module phù hợp và kiểm tra host/điều kiện/biến đầu vào.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Import báo file không tồn tại trước khi chạy task | Import tĩnh cần cấu trúc/file xác định khi phân tích | Kiểm tra đường dẫn và search path; dùng include nếu cần chọn file runtime |
| Tên file động không được resolve với import | Import cần nội dung tĩnh, biến runtime chưa có | Chuyển sang `include_tasks` |
| Task con vẫn được đánh giá when sau khi task trước thay đổi biến | `when` trên import được áp dụng lên từng task | Dùng include nếu chỉ muốn điều kiện quyết định nạp nhóm task |
| Include được chọn nhưng task con không có tag mong đợi | Tag của include không tự động được hiểu là tag task con | Dùng `apply.tags` và tag trên include khi cần |
| Loop không hoạt động trên import_tasks | Import tĩnh không lặp theo cách include động | Dùng `include_tasks` kết hợp loop |
| Biến item bị ghi đè | Vòng lặp ngoài/trong cùng dùng tên mặc định | Đặt `loop_control.loop_var` riêng |
| Role được chọn sai hoặc không nạp | Tên role runtime không hợp lệ hoặc chưa được cài | Whitelist role, kiểm tra collections/roles path |
| Handler không được tìm thấy | Handler chưa được nạp trong play/role hoặc tên notify sai | Kiểm tra khai báo handler và cách nạp role |
| Tag chọn include nhưng bỏ task con | Thiếu `apply.tags` | Áp dụng tag cho task con qua `apply` |
| Task dynamic không xuất hiện trong list-tasks | Nội dung chỉ được nạp ở runtime | Chạy trong điều kiện lab phù hợp, xem output runtime |
| Thứ tự role/task khó hiểu | Trộn import/include và nhiều nguồn nạp | Chuẩn hóa cấu trúc và dùng tên task mô tả rõ mục đích |
| Biến truyền vào có giá trị bất ngờ | Precedence hoặc tên biến trùng nguồn khác | Dùng tiền tố biến và kiểm tra nguồn giá trị |

### 13.1. Quy trình chẩn đoán

```text
Tệp task/role có tồn tại và tìm được?
           |
           v
Dùng import hay include?
           |
           v
Nội dung cần biết lúc parse hay runtime?
           |
           v
when áp dụng ở dòng import/include hay task con?
           |
           v
loop, loop_var, tags/apply có đúng?
           |
           v
Biến/handler/role được nạp trong scope phù hợp?
           |
           v
Chạy lab và kiểm tra output thực tế
```

Đừng đổi import thành include chỉ để "làm cho chạy" mà chưa hiểu tác động tới điều kiện, tags hoặc loop. Thay đổi kiểu nạp nội dung có thể làm khác số task, thời điểm nạp và kết quả khi playbook chạy nhiều host.

## 14. Checklist khi thiết kế nội dung tái sử dụng

- [ ] Xác định cấu trúc task/role đã biết từ trước hay chỉ chọn được ở runtime.
- [ ] Dùng `import_tasks`/`import_role` cho nội dung tĩnh và `include_tasks`/`include_role` khi cần động.
- [ ] Dùng `import_playbook` ở cấp playbook để ghép các play, không đặt trong danh sách task.
- [ ] Rà sự khác biệt `when`: import áp dụng lên task được import; include điều khiển task include.
- [ ] Khi lặp nhóm task/role, dùng include động và đặt `loop_control.loop_var` có ý nghĩa.
- [ ] Nếu cần tag xuống task con của dynamic include, khai báo `apply.tags`; phân biệt tag include và tag task con.
- [ ] Truyền biến rõ ràng, dùng tiền tố tránh xung đột precedence.
- [ ] Tổ chức handler tại play/role đúng cấu trúc; task được import/include chỉ notify handler đã được nạp.
- [ ] Whitelist tên tệp hoặc role được chọn bằng biến runtime.
- [ ] Kiểm tra paths, role/collection dependencies và phiên bản Ansible.
- [ ] Thử `--syntax-check`, `--list-tasks`, `--list-tags` và chạy lab; nhớ dynamic content có thể không hiện đầy đủ ở bước listing.
- [ ] Xác minh hành vi theo host, điều kiện, tags và kết quả thực tế trước khi áp dụng lên môi trường rộng.

**Ghi nhớ:** `import_*` mở rộng nội dung tĩnh khi Ansible phân tích playbook; `include_*` nạp nội dung động khi task được thực thi. Lựa chọn đúng giúp bạn kiểm soát thời điểm nạp task/role, giữ logic `when`, vòng lặp và tags đúng ý nghĩa, đồng thời làm playbook có cấu trúc rõ ràng và tái sử dụng được trong nhiều môi trường.

