# Truyền biến, vòng lặp và điều kiện vào nội dung được tái sử dụng

Trong Ansible, một nhóm tác vụ thường phải chạy trên nhiều máy, nhiều dịch vụ hoặc nhiều môi trường với cấu hình khác nhau. Nếu sao chép cùng các tác vụ vào từng playbook, việc sửa lỗi và bảo trì sẽ khó kiểm soát. Cách làm hiệu quả hơn là **tách tác vụ hoặc role dùng chung**, sau đó truyền dữ liệu và quyết định khi nào chúng được thực thi.

Bài học thuộc chương **Tái sử dụng**, tập trung vào ba kỹ thuật kết hợp với nhau:

- **Truyền biến:** tham số hóa nội dung dùng chung bằng `vars`, biến mặc định của role và biểu thức Jinja2.
- **Vòng lặp:** dùng một tệp tác vụ hoặc role cho từng phần tử của danh sách.
- **Điều kiện:** chỉ gọi hoặc chỉ thực thi những tác vụ phù hợp với inventory, môi trường và trạng thái thực tế.

Sau bài học, bạn có thể thiết kế nội dung Ansible tái sử dụng được, phân biệt cách hoạt động của `import_*` và `include_*`, tránh xung đột biến vòng lặp, và kiểm tra thay đổi trước khi áp dụng lên nhiều máy.

## 1. Chọn đúng cơ chế tái sử dụng

Ansible cung cấp hai nhóm cơ chế: **nhập tĩnh (static import)** khi phân tích playbook và **bao gồm động (dynamic include)** khi thực thi.

| Cơ chế | Thời điểm xử lý | Truyền `vars` | `loop` trên lời gọi | Ý nghĩa của `when` trên lời gọi |
| --- | --- | --- | --- | --- |
| `ansible.builtin.import_tasks` | Khi phân tích playbook | Có | Không | Điều kiện được áp lên từng tác vụ đã nhập |
| `ansible.builtin.include_tasks` | Khi chạy đến lời gọi | Có | Có | Quyết định có tải tệp tác vụ tại thời điểm đó hay không |
| `ansible.builtin.import_role` | Khi phân tích playbook | Có | Không | Điều kiện được áp lên các tác vụ của role |
| `ansible.builtin.include_role` | Khi chạy đến lời gọi | Có | Có | Quyết định có gọi role tại thời điểm đó hay không |

Phân biệt trên cũng áp dụng khi nội dung được đóng gói trong `roles/` hay cài dưới dạng collection. Tên module dạng FQCN như `ansible.builtin.include_tasks` giúp playbook dễ đọc và giảm nhầm lẫn với các module trùng tên.

**Quy tắc chọn nhanh:**

1. Chọn `import_tasks` hoặc `import_role` khi biết trước nội dung cần chạy, muốn mở rộng danh sách tác vụ từ lúc phân tích playbook và không cần lặp lời gọi.
2. Chọn `include_tasks` hoặc `include_role` khi muốn chạy lại nội dung cho từng phần tử, chọn tệp động theo biến tại thời điểm chạy, hoặc chỉ quyết định có nạp nội dung khi thỏa điều kiện.
3. Nếu chỉ muốn lặp **một tác vụ**, đặt `loop` trực tiếp lên tác vụ đó. Chỉ dùng include động khi cần lặp **cả nhóm tác vụ** hoặc role.

Lưu ý: Các tác vụ con của dynamic include không hiện đầy đủ trong kết quả liệt kê tác vụ trước khi chạy, vì chúng chỉ được nạp lúc thực thi.

## 2. Truyền biến vào tệp tác vụ dùng chung

Giả sử nhiều dịch vụ cần cùng một bước kiểm tra cổng cấu hình. Ta tách phần dùng chung thành `tasks/show_service.yml` và truyền giá trị ở lời gọi.

**`site.yml`**

```yaml
- name: Truyền tham số cho tác vụ dùng chung
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Kiểm tra thông số API
      ansible.builtin.import_tasks: tasks/show_service.yml
      vars:
        service_name: api
        service_port: 8080

    - name: Kiểm tra thông số dashboard
      ansible.builtin.import_tasks: tasks/show_service.yml
      vars:
        service_name: dashboard
        service_port: 3000
```

**`tasks/show_service.yml`**

```yaml
- name: Hiển thị cấu hình dịch vụ
  ansible.builtin.debug:
    msg: "Dịch vụ {{ service_name }} sử dụng cổng {{ service_port }}"
```

Hai lời gọi cùng sử dụng một tệp nhưng nhận dữ liệu khác nhau. Trong thực tế, các biến này có thể được dùng bởi `ansible.builtin.template`, `ansible.builtin.package` hoặc các module quản lý service để tạo cấu hình nhất quán trên nhiều host.

Các điểm cần chú ý:

- `vars` đặt cùng cấp với `ansible.builtin.import_tasks` hoặc `ansible.builtin.include_tasks`, **không** đặt thụt vào bên trong tham số `file`.
- Khi cả giá trị YAML là biểu thức Jinja2, viết `"{{ some_variable }}"` trong dấu nháy để YAML phân tích đúng.
- Biến được cung cấp qua `vars` của lời gọi là dữ liệu đầu vào cho nội dung được tái sử dụng. Hãy đặt tên có ý nghĩa, ví dụ `service_port` thay vì `port`, và ghi rõ biến nào bắt buộc.
- Nếu biến tùy chọn, dùng `default` khi cần: `{{ service_port | default(80) }}`. Không sử dụng mặc định tùy tiện cho dữ liệu cần được xác nhận, như mật khẩu, địa chỉ máy chủ hoặc cổng triển khai bắt buộc.

Có thể thay `import_tasks` bằng `include_tasks` trong ví dụ trên; kết quả `debug` tương tự, nhưng thời điểm nạp tệp và cách áp dụng điều kiện sẽ khác.

## 3. Lặp toàn bộ nhóm tác vụ bằng `include_tasks`

`loop` không dùng trực tiếp trên `import_tasks`. Để lặp nhiều bước cho từng dịch vụ, hãy đặt vòng lặp lên `include_tasks`; mỗi lượt sẽ thực thi nội dung tệp với biến vòng lặp tương ứng.

Ví dụ dưới đây **chạy được trên máy cục bộ** và chỉ in thông tin, chưa chỉnh sửa hệ thống. Cấu trúc giả định:

```text
demo/
├── site.yml
└── tasks/
    └── describe_application.yml
```

**`site.yml`**

```yaml
- name: Lặp nhóm tác vụ cho từng ứng dụng
  hosts: localhost
  gather_facts: false

  vars:
    applications:
      - name: api
        port: 8080
        enabled: true
        backends:
          - api-01
          - api-02
      - name: worker
        port: 9090
        enabled: false
        backends:
          - worker-01
      - name: portal
        port: 3000
        enabled: true
        backends:
          - portal-01

  tasks:
    - name: Xử lý ứng dụng đã bật
      ansible.builtin.include_tasks:
        file: tasks/describe_application.yml
      loop: "{{ applications }}"
      loop_control:
        loop_var: app
        label: "{{ app.name }}"
      when: app.enabled | default(false) | bool
      vars:
        application_name: "{{ app.name }}"
        application_port: "{{ app.port }}"
```

**`tasks/describe_application.yml`**

```yaml
- name: Thông báo cấu hình ứng dụng
  ansible.builtin.debug:
    msg: "{{ application_name }} lắng nghe trên cổng {{ application_port }}"

- name: Liệt kê backend của ứng dụng
  ansible.builtin.debug:
    msg: "{{ application_name }} sử dụng backend {{ backend_host }}"
  loop: "{{ app.backends | default([]) }}"
  loop_control:
    loop_var: backend_host
    label: "{{ backend_host }}"
```

Chạy từ thư mục `demo/`:

```bash
ansible-playbook -i localhost, -c local site.yml
```

Diễn biến mong đợi:

1. `loop` lấy từng phần tử của `applications` và gán cho biến `app`.
2. `when` được kiểm tra **cho mỗi phần tử của vòng lặp tại lời gọi include**. `api` và `portal` được nạp; `worker` bị bỏ qua vì `enabled: false`.
3. Lời gọi truyền `application_name` và `application_port` cho tệp tác vụ dùng chung. Hai tác vụ trong tệp chạy cho mỗi ứng dụng đã bật.
4. Vòng lặp phía trong sử dụng `backend_host` để in từng backend của ứng dụng hiện tại.

Kết quả về mặt nội dung là thông báo ứng dụng `api` ở cổng `8080` cùng hai backend, rồi `portal` ở cổng `3000` cùng một backend; không có tác vụ con nào được thực thi cho `worker`.

### Tại sao nên dùng `loop_control.loop_var`?

Nếu không khai báo `loop_var`, Ansible mặc định dùng biến `item`. Khi tệp được include có một vòng lặp khác cũng dùng `item`, các vòng lặp lồng nhau có thể xung đột hoặc làm việc tham chiếu biến trở nên mơ hồ.

Dùng tên khác nhau cho từng cấp:

```yaml
# Vòng lặp bên ngoài
loop_control:
  loop_var: app

# Vòng lặp bên trong tệp được include
loop_control:
  loop_var: backend_host
```

Tùy chọn `label` chỉ làm ngắn thông tin hiển thị cho từng lượt lặp, **không** ẩn dữ liệu nhạy cảm. Với mật khẩu hoặc token, lưu trong Ansible Vault và cân nhắc `no_log: true` ở tác vụ xử lý bí mật.

## 4. Điều kiện `when`: khác biệt quan trọng giữa import và include

`when` nhận biểu thức điều kiện trực tiếp, **không cần bao bằng `{{ }}`**.

### 4.1. Điều kiện trên dynamic include

```yaml
- name: Nạp tác vụ cấu hình khi tính năng được bật
  ansible.builtin.include_tasks:
    file: tasks/configure_feature.yml
  when: feature_enabled | default(false) | bool
```

Ansible kiểm tra `feature_enabled` tại lúc chạy tới `include_tasks`. Nếu điều kiện sai, tệp không được nạp trong lượt đó. Nếu điều kiện đúng, các tác vụ trong tệp được nạp và thực thi theo điều kiện riêng của chúng; `when` ở lời gọi include **không tự động được sao chép** lên từng tác vụ con.

Điều này hữu ích khi bạn muốn quyết định **có gọi cả quy trình hay không**, ví dụ chỉ triển khai TLS cho môi trường được khai báo có chứng chỉ.

### 4.2. Điều kiện trên static import

```yaml
- name: Nhập các bước cấu hình tính năng
  ansible.builtin.import_tasks: tasks/configure_feature.yml
  when: feature_enabled | default(false) | bool
```

Với `import_tasks`, Ansible mở rộng nội dung tệp khi phân tích playbook và gắn điều kiện vào **từng tác vụ được nhập**. Điều kiện được đánh giá khi từng tác vụ đến lượt chạy.

Khác biệt sẽ thấy rõ nếu một tác vụ trong tệp thay đổi biến dùng làm điều kiện:

**`tasks/enable_feature.yml`**

```yaml
- name: Bật trạng thái tính năng
  ansible.builtin.set_fact:
    feature_enabled: true

- name: Xác nhận hoàn tất
  ansible.builtin.debug:
    msg: "Đã xử lý tính năng"
```

Giả sử `feature_enabled` ban đầu là `false`:

```yaml
- name: Nhập tĩnh khi tính năng chưa bật
  ansible.builtin.import_tasks: tasks/enable_feature.yml
  when: not (feature_enabled | bool)
```

Tác vụ `set_fact` chạy trước và đặt `feature_enabled: true`. Đến tác vụ `debug`, điều kiện nhập tĩnh được đánh giá lại và trở thành sai, nên `debug` bị bỏ qua.

Nếu thay `import_tasks` bằng `include_tasks` với cùng `when`, điều kiện chỉ quyết định việc nạp tệp; sau khi được nạp, cả `set_fact` lẫn `debug` trong ví dụ sẽ chạy. Vì vậy, **không được giả định import và include tương đương khi có `when`**.

Với `import_role` và `include_role`, nguyên tắc về điều kiện ở lời gọi cũng tương ứng: import áp điều kiện xuống tác vụ của role, include quyết định việc gọi role.

## 5. Truyền biến và lặp một role

Khi nhóm tác vụ có cấu trúc lớn, nhiều tệp `tasks`, `templates`, `handlers` hoặc `defaults`, nên đóng gói thành **role** thay vì tạo một tệp tác vụ khổng lồ. Role có thể được gọi nhiều lần với bộ tham số khác nhau.

Ví dụ cấu trúc role tối giản:

```text
roles/
└── configure_app/
    ├── defaults/
    │   └── main.yml
    └── tasks/
        └── main.yml
deploy.yml
```

**`roles/configure_app/defaults/main.yml`**

```yaml
configured_app_port: 80
```

**`roles/configure_app/tasks/main.yml`**

```yaml
- name: Kiểm tra dữ liệu đầu vào của role
  ansible.builtin.assert:
    that:
      - configured_app_name is defined
      - configured_app_name | length > 0
      - configured_app_port | int > 0
    fail_msg: "Thiếu tên ứng dụng hoặc cổng không hợp lệ"

- name: Minh họa cấu hình ứng dụng
  ansible.builtin.debug:
    msg: "Cấu hình {{ configured_app_name }} trên cổng {{ configured_app_port }}"
```

**`deploy.yml`** (giả sử biến `applications` đã được khai báo trong play hoặc inventory):

```yaml
- name: Gọi lại role cho các ứng dụng được bật
  hosts: web
  become: true

  tasks:
    - name: Cấu hình từng ứng dụng
      ansible.builtin.include_role:
        name: configure_app
      loop: "{{ applications }}"
      loop_control:
        loop_var: app
        label: "{{ app.name }}"
      when: app.enabled | default(false) | bool
      vars:
        configured_app_name: "{{ app.name }}"
        configured_app_port: "{{ app.port | default(80) }}"
```

`defaults/main.yml` xác định giá trị mặc định của role; tham số truyền bằng `vars` tại lời gọi có thể ghi đè giá trị mặc định này. Tệp `tasks/main.yml` tự kiểm tra đầu vào bắt buộc bằng `assert` để lỗi xuất hiện sớm và dễ hiểu.

Nếu chỉ cần dùng role một lần với nội dung đã biết trước, bạn cũng có thể dùng:

```yaml
- name: Nhập role cấu hình chung
  ansible.builtin.import_role:
    name: configure_app
  vars:
    configured_app_name: intranet
    configured_app_port: 8080
```

Không đặt `loop` lên `import_role`. Khi cần lặp toàn bộ role, hãy dùng `include_role` như ví dụ trên.

**Về phạm vi biến:** biến nhận qua `vars` tại lời gọi có thể ảnh hưởng đến các tác vụ bên trong tệp hoặc role. Tuy nhiên, các quy tắc ưu tiên biến của Ansible còn phụ thuộc nơi khai báo (inventory, play, role defaults, extra vars, …). Trong một nội dung tái sử dụng, hãy có hợp đồng tham số rõ ràng, dùng tên biến nhất quán và tránh phụ thuộc vào việc vô tình trùng tên với biến ở nơi gọi.

## 6. Ghép biến, vòng lặp và điều kiện trong cấu hình hạ tầng thực tế

Khi quản lý hạ tầng nhiều máy, dữ liệu có thể lấy từ inventory hoặc `group_vars` và được truyền cho nhóm tác vụ chung. Chẳng hạn:

```yaml
# group_vars/web.yml
web_services:
  - name: frontend
    listen_port: 8080
    deploy: true
  - name: admin
    listen_port: 8081
    deploy: false
```

```yaml
# playbook.yml
- name: Cấu hình các dịch vụ web trên nhóm máy đích
  hosts: web
  become: true

  tasks:
    - name: Áp cấu hình cho dịch vụ được chọn
      ansible.builtin.include_tasks:
        file: tasks/configure_web_service.yml
      loop: "{{ web_services | default([]) }}"
      loop_control:
        loop_var: web_service
        label: "{{ web_service.name }}"
      when: web_service.deploy | default(false) | bool
      vars:
        config_name: "{{ web_service.name }}"
        config_port: "{{ web_service.listen_port }}"
```

```yaml
# tasks/configure_web_service.yml
- name: Kiểm tra cổng trước khi tạo cấu hình
  ansible.builtin.assert:
    that:
      - config_port | int >= 1
      - config_port | int <= 65535
    fail_msg: "Cổng {{ config_port }} không hợp lệ"

- name: Tạo tệp cấu hình cho dịch vụ
  ansible.builtin.template:
    src: templates/web-service.conf.j2
    dest: "/etc/example-services/{{ config_name }}.conf"
    owner: root
    group: root
    mode: "0644"
```

```jinja2
{# templates/web-service.conf.j2 #}
service_name = {{ config_name }}
listen_port = {{ config_port }}
```

Ví dụ giả định các host thuộc nhóm `web`, đường dẫn `/etc/example-services/` và chương trình đọc tệp cấu hình đã tồn tại. Trong dự án thật, cần bảo đảm thư mục đích tồn tại (ví dụ qua `ansible.builtin.file`) và khai báo handler nếu dịch vụ phải được reload sau khi tệp đổi. Mục đích ở đây là minh họa: **inventory cung cấp danh sách; `loop` chọn từng dịch vụ; `when` lọc dịch vụ; `vars` biến mỗi lượt thành tham số cho tệp chung; Jinja2 tạo cấu hình phù hợp.**

Lối thiết kế này tránh nhân bản playbook cho từng host. Khi số lượng host tăng lên, Ansible vẫn thực thi logic nhất quán theo inventory, quyền kết nối và biến của từng nhóm máy.

## 7. Lưu ý khi gắn tags, debug và kiểm tra thay đổi

- **Tags và include động:** tag đặt trên `include_tasks` chỉ gắn với tác vụ include. Nếu muốn tag áp lên các tác vụ con, dùng `apply` đồng thời tag cho lời gọi include để chúng được chọn khi chạy `--tags`:

  ```yaml
  - name: Chạy nhóm tác vụ cấu hình
    ansible.builtin.include_tasks:
      file: tasks/configure_feature.yml
      apply:
        tags: configure
    tags: configure
  ```

- **Báo cáo kết quả:** `register` trên include ghi kết quả của tác vụ include, không thay cho kết quả của từng module bên trong. Nếu cần phân tích kết quả `template` hoặc `command`, đăng ký biến tại chính tác vụ đó trong tệp được include.
- **Dữ liệu nhạy cảm:** dùng Ansible Vault để bảo vệ biến bí mật và `no_log: true` với tác vụ có thể in giá trị nhạy cảm. `loop_control.label` không phải cơ chế bảo mật.
- **Đường dẫn tệp động:** `include_tasks` có thể chọn tệp tại thời điểm chạy, còn `import_tasks` cần xác định nội dung khi phân tích playbook. Đừng dùng dữ liệu chỉ xuất hiện sau khi chạy một tác vụ trước đó để quyết định đường dẫn nhập tĩnh.
- **Kiểm tra trước khi áp dụng:** kết hợp `--syntax-check`, `--check` và `--diff`. Dynamic include có thể không được kiểm tra hết trong bước phân tích tĩnh; cần chạy thử trên inventory an toàn và nhớ rằng khả năng check mode còn phụ thuộc module.

Ví dụ lệnh kiểm tra cho playbook triển khai thực tế:

```bash
ansible-playbook -i inventory.ini playbook.yml --syntax-check
ansible-playbook -i inventory.ini playbook.yml --check --diff
ansible-playbook -i inventory.ini playbook.yml --limit staging
```

Lệnh cuối là lệnh **chạy thật** trên nhóm `staging`, chỉ thực hiện khi đã xác nhận inventory, quyền truy cập, thay đổi dự kiến và quy trình triển khai của tổ chức.

## 8. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Báo lỗi khi đặt `loop` trên `import_tasks` hoặc `import_role` | Static import không hỗ trợ lặp lời gọi | Đổi sang `include_tasks` hoặc `include_role` |
| Tác vụ con không chạy như mong đợi với `when` | Nhầm điều kiện sao chép vào từng task của import với điều kiện tại lời gọi include | Xác định muốn lọc cả quy trình hay lọc từng task; đặt điều kiện đúng chỗ |
| Biến `item` thay đổi bất ngờ trong vòng lặp lồng nhau | Hai cấp vòng lặp dùng cùng tên mặc định | Đặt `loop_control.loop_var` riêng cho từng cấp |
| Lỗi `'variable' is undefined` | Tệp hoặc role dùng biến chưa truyền/không có mặc định | Kiểm tra hợp đồng biến, bổ sung `vars` hoặc dùng `assert` |
| Một role chạy đúng ở môi trường này nhưng sai ở môi trường khác | Giá trị biến chịu ảnh hưởng của inventory và độ ưu tiên biến | Kiểm tra nguồn biến, dùng tên rõ nghĩa và `ansible-inventory --host <host>` khi điều tra |
| Dùng `--tags` nhưng tác vụ trong include không chạy | Tag chỉ gắn với lời gọi include | Dùng `apply.tags` hoặc gắn tag tại các tác vụ con |

## 9. Bài tập thực hành

1. **Tham số hóa:** Tạo tệp `tasks/announce.yml` nhận `deployment_env` và `service_name`; gọi lại hai lần cho môi trường `dev` và `staging`. Xác nhận thông báo thay đổi theo biến truyền vào.
2. **Lặp có điều kiện:** Tạo danh sách ba dịch vụ, trong đó một dịch vụ có `enabled: false`. Dùng `include_tasks`, `loop_control.loop_var` và `when` để chỉ xử lý hai dịch vụ còn lại.
3. **Lặp lồng nhau:** Mỗi dịch vụ có danh sách endpoint. Trong tệp được include, lặp danh sách endpoint bằng một tên biến khác. Xác nhận tên dịch vụ bên ngoài vẫn chính xác.
4. **So sánh import/include:** Tạo tệp gồm một `set_fact` thay đổi biến điều kiện và một `debug` phía sau. Chạy hai phiên bản `import_tasks` và `include_tasks` với điều kiện ở lời gọi; giải thích vì sao kết quả khác.
5. **Vận hành an toàn:** Đổi ví dụ `debug` thành `template` tạo tệp cấu hình trên máy thử nghiệm. Chạy `--syntax-check` và `--check --diff`, sau đó mới quyết định chạy thật.

**Tiêu chí tự kiểm tra:** Bạn xác định được thời điểm nạp nội dung, biết biến nào là đầu vào của tệp/role, giải thích được vì sao `worker` bị bỏ qua trong ví dụ, không dùng `item` lẫn lộn giữa các vòng lặp và phân biệt đúng điều kiện của import với include.

## Ghi nhớ

- **`vars`** biến nội dung tái sử dụng thành những tác vụ hoặc role có tham số.
- **`include_tasks` / `include_role` + `loop`** giúp gọi lại *cả nhóm công việc* cho nhiều đối tượng.
- **`when` trên include** quyết định có nạp nội dung; **`when` trên import** được áp lên từng tác vụ đã nhập.
- **`loop_control.loop_var`** giúp dữ liệu trong vòng lặp lồng nhau rõ ràng và tránh xung đột.
- **Inventory, Vault, check mode và diff** giúp đưa các mẫu tái sử dụng vào vận hành hạ tầng nhiều máy một cách nhất quán và có kiểm soát.
