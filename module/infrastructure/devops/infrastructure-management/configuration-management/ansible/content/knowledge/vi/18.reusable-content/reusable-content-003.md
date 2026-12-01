# Tái sử dụng task bằng import_tasks và include_tasks trong Ansible

## 1. Vì sao cần tách task thành các tệp dùng lại?

Khi playbook phát triển, nhiều bước thường xuất hiện lặp lại: kiểm tra điều kiện trước triển khai, cài dependency, tạo thư mục, ghi cấu hình, xác minh dịch vụ hoặc dọn tài nguyên. Nếu chép cùng một nhóm task vào nhiều playbook, mỗi lần sửa phải cập nhật nhiều nơi và dễ tạo ra hành vi khác nhau giữa các môi trường.

Ansible cho phép chia task thành các tệp YAML riêng rồi nạp vào playbook bằng hai cơ chế chính:

- **`ansible.builtin.import_tasks`**: nạp tĩnh (static reuse). Ansible xử lý nội dung tệp task trong giai đoạn phân tích playbook.
- **`ansible.builtin.include_tasks`**: nạp động (dynamic reuse). Ansible xử lý include khi tới task đó trong quá trình chạy.

Cả hai giúp tái sử dụng task, nhưng cách Ansible nhìn thấy và áp dụng điều kiện, vòng lặp, tag hoặc biến có khác biệt. Chọn đúng cơ chế giúp playbook dễ dự đoán và dễ điều tra hơn.

Trong module Ansible, việc tái sử dụng task là một phần của tổ chức playbook, role và collections. Một task file thường tập trung vào một trách nhiệm nhỏ, ví dụ `install.yml`, `configure.yml`, `validate.yml` hoặc `cleanup.yml`; playbook chịu trách nhiệm điều phối thứ tự và truyền dữ liệu.

~~~mermaid
flowchart TD
    P["site.yml"] --> D{"Cách nạp task?"}
    D -->|"import_tasks"| S["Nạp tĩnh khi parse"]
    D -->|"include_tasks"| Y["Nạp động khi thực thi"]
    S --> T["Tasks được mở rộng vào play"]
    Y --> R["Đánh giá include tại runtime"]
    T --> X["Thực thi task"]
    R --> X
~~~

## 2. import_tasks: nạp tĩnh

Ví dụ cấu trúc:

~~~text
ansible-project/
├── site.yml
└── tasks/
    ├── preflight.yml
    └── deploy.yml
~~~

Tệp `tasks/preflight.yml`:

~~~yaml
- name: Kiểm tra biến tên ứng dụng
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name | length > 0
    fail_msg: "Cần khai báo app_name"

- name: Kiểm tra cổng ứng dụng
  ansible.builtin.assert:
    that:
      - app_port is defined
      - app_port | int >= 1
      - app_port | int <= 65535
    fail_msg: "app_port phải nằm trong khoảng 1 đến 65535"
~~~

Tệp `site.yml`:

~~~yaml
---
- name: Triển khai ứng dụng
  hosts: app
  gather_facts: true
  vars:
    app_name: catalog-api
    app_port: 8080
  tasks:
    - name: Nạp các bước kiểm tra trước
      ansible.builtin.import_tasks: tasks/preflight.yml

    - name: Nạp các bước triển khai
      ansible.builtin.import_tasks: tasks/deploy.yml
~~~

Khi Ansible phân tích playbook, các task trong `preflight.yml` và `deploy.yml` được mở rộng như thể chúng được viết trực tiếp trong danh sách `tasks` của play. Các task được import là một phần của cấu trúc playbook đã phân tích.

Đặc điểm thường gặp của `import_tasks`:
- Nội dung tệp được nạp trước giai đoạn thực thi task.
- Có thể xem các task đã import trong `--list-tasks`.
- Điều kiện `when` đặt trên import được áp dụng cho từng task được import.
- Không thể đặt `loop` trực tiếp lên một `import_tasks` theo cách áp dụng vòng lặp cho mỗi lần import; khi cần include task file theo từng item, thường dùng `include_tasks`.
- Đường dẫn file cần được xác định trong giai đoạn parse, nên không thể dựa vào một registered variable được tạo ra trong lúc chạy để chọn tên file import.

### when trên import được áp dụng cho từng task

~~~yaml
- name: Import bước cài package khi host là Debian
  ansible.builtin.import_tasks: tasks/install-debian.yml
  when: ansible_facts['os_family'] == 'Debian'
~~~

Điều kiện được gắn lên các task được import. Nó được đánh giá khi từng task chạy. Nếu một task bên trong import thay đổi biến ảnh hưởng tới điều kiện, kết quả điều kiện của task tiếp theo có thể khác.

Không nên đọc điều kiện trên import như một guard chỉ đánh giá một lần trước khi toàn bộ tệp chạy. Nó được áp dụng tới những task đã được mở rộng.

## 3. include_tasks: nạp động

`include_tasks` được xử lý khi Ansible thực thi tới vị trí include. Tên file có thể được tính từ biến có sẵn lúc runtime:

~~~yaml
- name: Chọn task theo môi trường
  ansible.builtin.include_tasks: "tasks/{{ deployment_environment }}.yml"
~~~

Cấu trúc:

~~~text
ansible-project/
├── site.yml
└── tasks/
    ├── deploy-staging.yml
    └── deploy-production.yml
~~~

~~~yaml
---
- name: Triển khai theo môi trường
  hosts: app
  gather_facts: true
  vars:
    deployment_environment: staging
  tasks:
    - name: Nạp task file theo môi trường đang chọn
      ansible.builtin.include_tasks:
        file: "tasks/deploy-{{ deployment_environment }}.yml"
~~~

Ansible chỉ nạp tệp được chọn khi task include được thực thi. Nếu biến không hợp lệ hoặc file không tồn tại, include sẽ lỗi tại thời điểm chạy; do đó cần xác thực giá trị môi trường trước.

Đặc điểm thường gặp của `include_tasks`:
- Nội dung được nạp động khi tới task include.
- Có thể đặt `loop` trực tiếp trên include để lặp qua nhiều task file hoặc truyền nhiều bộ biến.
- Có thể dùng `when` trên include để quyết định có nạp tệp hay không.
- `when` trên include áp dụng cho chính include; nó không tự động được chép thành điều kiện riêng lên mọi task bên trong như static import.
- Các task bên trong include động không luôn hiện trong danh sách task tĩnh; cần kiểm tra từng nhánh runtime trong môi trường thử nghiệm.

## 4. So sánh import_tasks và include_tasks

| Tiêu chí | `import_tasks` | `include_tasks` |
|---|---|---|
| Cách nạp | Static, khi parse playbook | Dynamic, lúc thực thi |
| Chọn file bằng biến runtime | Không phù hợp | Phù hợp |
| `loop` trực tiếp trên lời gọi | Không hỗ trợ như dynamic include | Hỗ trợ |
| `when` trên lời gọi | Áp dụng lên từng task được import | Điều kiện quyết định include có chạy |
| Tag | Tag ở import được áp dụng cho task được import | Tag ở include điều khiển include; muốn truyền tag vào task con dùng `apply` |
| Hiển thị task | Task đã import thường hiện trong cấu trúc parse/list | Task con được nạp khi chạy nên có thể không hiện đầy đủ trong static listing |
| Debug cấu trúc | Dễ xem trước toàn bộ task | Phụ thuộc nhánh runtime được chọn |
| Trường hợp phù hợp | Chuỗi bước cố định | Chọn nhánh runtime, lặp theo item hoặc điều kiện động |

Đây là khác biệt về mô hình nạp, không phải quy tắc rằng import luôn nhanh hơn hoặc include luôn linh hoạt hơn trong mọi dự án. Hãy chọn theo nhu cầu điều phối cụ thể.

## 5. Truyền biến và phạm vi dữ liệu

Biến có thể được truyền từ play, inventory, role defaults, task vars hoặc tham số include. Task file được nạp trong cùng ngữ cảnh host/play nên có thể truy cập các biến phù hợp theo quy tắc precedence của Ansible.

Tệp `tasks/create-directory.yml`:

~~~yaml
- name: Tạo thư mục ứng dụng
  ansible.builtin.file:
    path: "{{ app_root }}"
    state: directory
    owner: "{{ app_user }}"
    group: "{{ app_group }}"
    mode: '0750'
  become: true
~~~

Nạp bằng import:

~~~yaml
- name: Tạo thư mục theo cấu hình role
  ansible.builtin.import_tasks: tasks/create-directory.yml
~~~

Hoặc truyền biến vào include:

~~~yaml
- name: Tạo thư mục cho từng component
  ansible.builtin.include_tasks:
    file: tasks/create-directory.yml
    apply:
      tags:
        - directories
  vars:
    app_root: "{{ component.root }}"
    app_user: "{{ component.user }}"
    app_group: "{{ component.group }}"
  loop: "{{ app_components }}"
  loop_control:
    loop_var: component
    label: "{{ component.name }}"
~~~

Trong ví dụ dynamic include, biến `component` thay đổi theo từng item và các task trong tệp được include nhận bộ biến tương ứng của lần lặp đó. Dùng `loop_var` có tên riêng giúp tránh xung đột với biến `item` của một loop lồng bên trong task file.

Khi nhiều task file cùng dùng một biến, hãy thống nhất tên và nguồn của biến. Không tạo nhiều biến trùng ý nghĩa chỉ vì từng file được viết riêng.

## 6. Vòng lặp với include_tasks

Một use case quan trọng của `include_tasks` là chạy cùng một nhóm task cho từng đối tượng có cấu hình khác nhau.

~~~yaml
applications:
  - name: catalog
    root: /opt/catalog
    port: 8080
  - name: billing
    root: /opt/billing
    port: 8081
~~~

Playbook:

~~~yaml
- name: Cấu hình nhiều ứng dụng
  hosts: app
  tasks:
    - name: Áp dụng bộ task cho từng ứng dụng
      ansible.builtin.include_tasks: tasks/configure-app.yml
      loop: "{{ applications }}"
      loop_control:
        loop_var: application
        label: "{{ application.name }}"
      vars:
        app_name: "{{ application.name }}"
        app_root: "{{ application.root }}"
        app_port: "{{ application.port }}"
~~~

Tệp `tasks/configure-app.yml`:

~~~yaml
- name: Tạo thư mục ứng dụng
  ansible.builtin.file:
    path: "{{ app_root }}"
    state: directory
    mode: '0750'
  become: true

- name: Ghi thông tin cổng
  ansible.builtin.copy:
    dest: "{{ app_root }}/port.txt"
    content: "{{ app_port }}\n"
    mode: '0640'
  become: true

- name: Hiển thị ứng dụng đã cấu hình
  ansible.builtin.debug:
    msg: "{{ app_name }} sử dụng cổng {{ app_port }}"
~~~

Với mỗi phần tử, Ansible include cùng task file nhưng cung cấp bộ biến khác. Đây là cách tái sử dụng một chuỗi thao tác cho nhiều đối tượng có cấu trúc giống nhau.

`import_tasks` không thể được lặp trực tiếp như một dynamic include. Nếu cần lặp một nhóm task, dùng `include_tasks` hoặc thiết kế lại dữ liệu/role để tránh sao chép.

## 7. Điều khiển tags bằng apply

Tag giúp chạy chọn lọc một phần playbook. Với static import, tag trên import được áp dụng cho các task được import. Với dynamic include, tag trên include chủ yếu điều khiển việc thực thi include; để truyền một tag vào các task được nạp, dùng `apply`.

~~~yaml
- name: Nạp tác vụ cấu hình
  ansible.builtin.include_tasks:
    file: tasks/configure.yml
    apply:
      tags:
        - configure
  tags:
    - configure
~~~

Trong ví dụ:
- `tags` ở ngoài include giúp chọn chính task include.
- `apply.tags` đưa tag `configure` vào các task bên trong được nạp.

Nếu chỉ đặt `tags` ở ngoài, task con có thể không mang tag theo cách mong muốn. Khi xây dựng playbook có nhiều tag, hãy kiểm tra bằng `--list-tasks`, `--list-tags` và chạy thử với `--tags` trong môi trường không gây tác động.

Có thể áp dụng thêm các thuộc tính task được hỗ trợ qua `apply`, nhưng chỉ dùng những thuộc tính phù hợp với nhu cầu.

## 8. Khi nào nên chọn import và khi nào chọn include?

**Ưu tiên import_tasks khi:**
- Danh sách bước là cố định và biết trước khi parse playbook.
- Muốn cấu trúc task được mở rộng rõ ràng trong kết quả phân tích.
- Cần dùng điều kiện import như một thuộc tính được áp dụng tới các task con.
- Muốn tái sử dụng chuỗi bước cố định mà không cần loop trên lời gọi.

**Ưu tiên include_tasks khi:**
- Tên task file phụ thuộc vào biến runtime.
- Muốn loop một bộ task trên nhiều component, ứng dụng hoặc môi trường.
- Muốn nạp nhánh task theo kết quả của điều kiện lúc chạy.
- Muốn chia nhỏ workflow mà chỉ nạp phần cần thiết khi tới nhánh đó.

Không cần dùng cả hai trong mọi playbook. Một dự án có thể dùng import cho các bước nền tảng cố định và include cho các nhánh runtime, nhưng cần quy ước rõ để người đọc hiểu vì sao mỗi nơi chọn cơ chế đó.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Import file lỗi trước khi task chạy | File path không xác định trong giai đoạn parse hoặc file không tồn tại | Kiểm tra đường dẫn tĩnh và cấu trúc dự án |
| Include không tìm thấy file khi runtime | Biến chọn file sai hoặc nhánh được chọn không có file | Assert biến và chuẩn hóa tên file |
| Điều kiện trên import được đánh giá lặp | `when` áp dụng cho các task được import | Nếu cần điều kiện ở bước nạp, cân nhắc dynamic include |
| Điều kiện include không áp dụng cho task con | `when` trên include chỉ quyết định việc include | Đặt when trong task file hoặc dùng apply khi phù hợp |
| Tag chọn include nhưng không chọn task con | Thiếu `apply.tags` | Dùng apply và thử `--tags` |
| Loop lồng nhau dùng nhầm item | Tên loop var mặc định bị ghi đè | Đặt `loop_var` riêng |
| Biến trong task file không có giá trị | Chưa truyền vars hoặc biến không tồn tại trong scope | Kiểm tra nguồn biến và assert trước include |
| Include lồng nhau quá sâu | Chia nhỏ quá mức hoặc include nhiều tầng | Gom theo trách nhiệm, giới hạn độ sâu và đặt tên rõ |
| Chạy lại tạo thay đổi không mong muốn | Task file không idempotent | Thiết kế module/state phù hợp và kiểm tra changed/ok |

### Chú ý đường dẫn task file

Đường dẫn tương đối được Ansible phân giải theo ngữ cảnh tìm kiếm task/role và playbook. Trong role, đặt task file dưới `roles/<role>/tasks/` và tham chiếu theo cấu trúc role. Tránh giả định đường dẫn tương đối luôn tính từ thư mục làm việc shell của người chạy.

## 10. Kết hợp với roles và collections

`import_tasks`/`include_tasks` giúp tái sử dụng ở cấp task file. Khi nhóm tác vụ tạo thành một đơn vị có defaults, handlers, templates, files, vars và metadata, hãy cân nhắc đóng gói thành **role**.

~~~text
roles/
└── app_runtime/
    ├── defaults/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── tasks/
    │   ├── main.yml
    │   ├── preflight.yml
    │   ├── install.yml
    │   └── configure.yml
    └── templates/
        └── app.conf.j2
~~~

`tasks/main.yml` có thể dùng import hoặc include:

~~~yaml
- name: Kiểm tra điều kiện trước triển khai
  ansible.builtin.import_tasks: preflight.yml

- name: Cài runtime theo hệ điều hành
  ansible.builtin.include_tasks: "install-{{ ansible_facts['os_family'] | lower }}.yml"

- name: Render cấu hình runtime
  ansible.builtin.import_tasks: configure.yml
~~~

Các bước tiền kiểm và cấu hình là chuỗi cố định nên import tĩnh; bước cài đặt chọn task file theo facts lúc thực thi nên include động. Cần bảo đảm các tệp cài đặt theo OS thực sự tồn tại và có điều kiện hỗ trợ rõ ràng cho distro ngoài phạm vi.

Khi role được dùng trong nhiều dự án, có thể đóng gói role vào collection cùng plugin, module hoặc filter liên quan. Việc dùng task include không tự biến task file thành collection; đó là quyết định cấu trúc phân phối riêng.

Ansible còn có `import_role` và `include_role` để tái sử dụng toàn bộ role:
- `import_role` là static role reuse.
- `include_role` là dynamic role reuse và có thể kết hợp loop/điều kiện runtime.

Chọn task file khi chỉ cần chia nhỏ chuỗi thao tác trong cùng role/play. Chọn role khi cần đơn vị cấu hình có thể tái sử dụng, có defaults và handlers riêng.

## 11. Tác động lên handlers và thứ tự thực thi

Task file được import/include vẫn chạy theo thứ tự playbook tại vị trí gọi. Nếu một task bên trong gửi `notify` tới handler, handler được gọi theo tên trong ngữ cảnh play/role phù hợp và thường chạy ở cuối play theo quy tắc handler.

~~~yaml
- name: Render cấu hình proxy
  ansible.builtin.template:
    src: proxy.conf.j2
    dest: /etc/example-proxy/proxy.conf
    mode: '0644'
  become: true
  notify: Restart example proxy
~~~

Handler tương ứng:

~~~yaml
handlers:
  - name: Restart example proxy
    ansible.builtin.service:
      name: example-proxy
      state: restarted
    become: true
~~~

Khi task file được lặp nhiều lần và các task cùng notify một handler, Ansible thường gộp lần notify theo cơ chế handler thay vì restart một lần cho mỗi item. Điều này có thể giúp tránh restart lặp. Nếu mỗi component cần handler riêng, hãy thiết kế tên handler và luồng điều phối có chủ đích.

## 12. Ví dụ thực hành hoàn chỉnh trên localhost

Tạo cấu trúc:

~~~text
task-reuse-lab/
├── site.yml
└── tasks/
    ├── preflight.yml
    ├── configure-component.yml
    └── summary.yml
~~~

Tệp `site.yml`:

~~~yaml
---
- name: Học tái sử dụng task với include_tasks và import_tasks
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    lab_root: "{{ playbook_dir }}/task-reuse-lab-output"
    components:
      - name: catalog
        port: 8080
      - name: billing
        port: 8081

  tasks:
    - name: Nạp tiền kiểm tĩnh
      ansible.builtin.import_tasks: tasks/preflight.yml

    - name: Tạo cấu hình cho từng component
      ansible.builtin.include_tasks:
        file: tasks/configure-component.yml
      loop: "{{ components }}"
      loop_control:
        loop_var: component
        label: "{{ component.name }}"
      vars:
        component_name: "{{ component.name }}"
        component_port: "{{ component.port }}"

    - name: Nạp phần tổng kết tĩnh
      ansible.builtin.import_tasks: tasks/summary.yml
~~~

Tệp `tasks/preflight.yml`:

~~~yaml
- name: Xác nhận danh sách component không rỗng
  ansible.builtin.assert:
    that:
      - components is sequence
      - components is not string
      - components | length > 0
    fail_msg: "Cần ít nhất một component"
~~~

Tệp `tasks/configure-component.yml`:

~~~yaml
- name: Tạo thư mục component
  ansible.builtin.file:
    path: "{{ lab_root }}/{{ component_name }}"
    state: directory
    mode: '0750'

- name: Ghi cổng component
  ansible.builtin.copy:
    dest: "{{ lab_root }}/{{ component_name }}/port.txt"
    content: "{{ component_port }}\n"
    mode: '0640'

- name: Hiển thị component đã cấu hình
  ansible.builtin.debug:
    msg: "{{ component_name }} sử dụng cổng {{ component_port }}"
~~~

Tệp `tasks/summary.yml`:

~~~yaml
- name: Hiển thị vị trí đầu ra
  ansible.builtin.debug:
    msg: "Các cấu hình được tạo dưới {{ lab_root }}"
~~~

Chạy trong thư mục dự án:

~~~bash
ansible-playbook -i 'localhost,' -c local site.yml --syntax-check
ansible-playbook -i 'localhost,' -c local site.yml
ansible-playbook -i 'localhost,' -c local site.yml
~~~

Quan sát:
- `preflight.yml` và `summary.yml` được import tĩnh.
- `configure-component.yml` được include động cho mỗi phần tử của `components`.
- Mỗi lần lặp có biến `component_name` và `component_port` riêng.
- Lần chạy thứ hai không cần tạo lại nội dung khác nếu đầu vào không đổi; module file/copy giữ trạng thái ổn định.

Bài thực hành chỉ tạo thư mục bên dưới `task-reuse-lab-output` trong dự án. Muốn dọn, chỉ xóa đúng thư mục đầu ra sau khi xác nhận không chứa dữ liệu cần giữ.

## 13. Kiểm tra và gỡ lỗi

~~~bash
# Kiểm tra cú pháp
ansible-playbook -i 'localhost,' -c local site.yml --syntax-check

# Xem task và tag mà Ansible phân tích được
ansible-playbook -i 'localhost,' -c local site.yml --list-tasks
ansible-playbook -i 'localhost,' -c local site.yml --list-tags

# Thử lọc theo tag trên môi trường lab
ansible-playbook -i 'localhost,' -c local site.yml --tags configure
~~~

Danh sách task có thể không thể hiện đầy đủ task con của dynamic include, vì nội dung đó chỉ được nạp khi include chạy. Khi cần, dùng verbosity phù hợp và xem log thực thi để biết include nào được chọn, file nào được nạp và biến nào được truyền.

Không dùng `--list-tasks` làm bằng chứng rằng tất cả nhánh runtime đều hợp lệ. Cần kiểm thử từng giá trị biến có thể chọn file và từng nhánh điều kiện quan trọng.

## 14. Checklist thiết kế task file có thể tái sử dụng

Trước khi tách một nhóm task ra file riêng, hãy xác định:

1. **Trách nhiệm:** nhóm task có một mục tiêu rõ ràng như preflight, install, configure hoặc cleanup không?
2. **Loại nạp:** cấu trúc cố định thì dùng import; cần chọn file hoặc loop lúc runtime thì dùng include.
3. **Đầu vào:** các biến bắt buộc có tên, kiểu và giá trị mặc định rõ ràng chưa?
4. **Phạm vi:** task file có phụ thuộc inventory, facts, become hoặc handler nào không?
5. **Tag/when:** chính sách có được áp dụng đúng lên include hay task con không?
6. **Idempotence:** chạy lặp lại có đưa host về cùng trạng thái không?
7. **Độ sâu:** include/import có lồng nhau quá nhiều khiến luồng khó theo dõi không?
8. **Kiểm thử:** đã chạy syntax check và thử mỗi nhánh runtime quan trọng chưa?

`import_tasks` phù hợp với những nhóm task cố định, có thể nạp khi phân tích playbook. `include_tasks` phù hợp với nhóm task được chọn hoặc lặp tại runtime. Khi phân tách theo trách nhiệm, truyền biến rõ ràng và kiểm tra tag/when đúng cơ chế, playbook sẽ dễ tái sử dụng, giảm sao chép và dễ bảo trì hơn trên nhiều môi trường.
