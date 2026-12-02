# Khai báo phụ thuộc role và kiểm soát thứ tự áp dụng

Trong Ansible, **role** đóng gói các tác vụ cấu hình có cùng trách nhiệm, ví dụ thiết lập nền hệ điều hành, cài runtime, cấu hình ứng dụng và bật giám sát. Khi một role chỉ hoạt động đúng sau khi role khác hoàn thành các bước chuẩn bị, ta cần mô tả **phụ thuộc role** và tổ chức **thứ tự thực thi** một cách có chủ đích.

Bài học thuộc chương **Roles** của lộ trình quản trị cấu hình hạ tầng bằng Ansible. Bạn sẽ học cách khai báo `dependencies` trong `meta/main.yml`, truyền tham số cho role phụ thuộc, xác định thứ tự chạy giữa `pre_tasks`, `roles`, `tasks` và `post_tasks`, lựa chọn `import_role` hoặc `include_role` khi cần điều phối động, và tránh những lỗi phát sinh từ việc role bị gọi trùng hoặc handler chạy muộn.

## 1. Phụ thuộc role giải quyết vấn đề gì?

Giả sử một máy web cần hoàn thành ba công việc:

1. Áp dụng cấu hình hệ thống cơ bản, chẳng hạn tạo thư mục và người dùng vận hành.
2. Chuẩn bị runtime để dịch vụ có thể chạy.
3. Triển khai và cấu hình ứng dụng.

Nếu gộp mọi thứ vào một role rất lớn, mỗi thay đổi có thể ảnh hưởng cả quy trình. Nếu tách thành nhiều role nhưng không ghi rõ quan hệ, người gọi playbook phải nhớ thứ tự bắt buộc.

Ansible cho phép role `application` tuyên bố rằng nó **phụ thuộc** vào `system_baseline` và `app_runtime`. Khi `application` được gọi, các role phụ thuộc được xử lý trước phần tác vụ chính của `application`.

```mermaid
flowchart TD
    P["Playbook gọi application"] --> A["Role application"]
    A --> B["Phụ thuộc: system_baseline"]
    A --> C["Phụ thuộc: app_runtime"]
    B --> D["Tác vụ application"]
    C --> D
```

Sơ đồ thể hiện quan hệ tiên quyết: `system_baseline` và `app_runtime` phải được xử lý trước khi bắt đầu tác vụ của `application`. Thứ tự giữa nhiều dependency được xác định bằng thứ tự khai báo và cách Ansible giải quyết các phụ thuộc lồng nhau.

**Phân biệt quan trọng:** phụ thuộc role là một quan hệ **thực thi tác vụ**. Để sử dụng role, role đó vẫn phải được tìm thấy trong đường dẫn role hoặc collection đang có. Trong dự án thực tế, hãy quản lý nguồn và phiên bản cài đặt thông qua `requirements.yml`, collection và quy trình triển khai tương ứng.

## 2. Khai báo `dependencies` trong `meta/main.yml`

Mỗi role có thể định nghĩa metadata tại:

```text
roles/
└── application/
    ├── defaults/
    │   └── main.yml
    ├── meta/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    └── templates/
```

Trong `roles/application/meta/main.yml`, trường `dependencies` chứa danh sách role phải được xử lý trước `application`:

```yaml
---
dependencies:
  - role: system_baseline
  - role: app_runtime
```

Khi playbook gọi `application`, Ansible giải quyết và chạy các role phụ thuộc trước khi thực hiện `roles/application/tasks/main.yml`. Với nhiều phần tử không có quan hệ lồng nhau, Ansible xử lý các dependency theo thứ tự trong danh sách.

Có thể truyền biến tại từng dependency:

```yaml
---
dependencies:
  - role: system_baseline
    vars:
      baseline_profile: web
  - role: app_runtime
    vars:
      runtime_family: python
      runtime_major: "3"
```

Như vậy, cùng một role `app_runtime` có thể phục vụ nhiều ứng dụng với dữ liệu khác nhau. Các giá trị được truyền qua `vars` phải phù hợp với hợp đồng biến của role nhận.

**Lưu ý về dữ liệu đầu vào:** đặt giá trị có thể tùy chỉnh trong `defaults/main.yml` của role và kiểm tra giá trị bắt buộc bằng `ansible.builtin.assert`. Tránh để role phụ thuộc phải đoán biến từ một inventory không được tài liệu hóa. Thứ tự ưu tiên biến của Ansible vẫn áp dụng; `vars` ở dependency không phải nơi duy nhất có thể định nghĩa cùng một tên biến.

## 3. Ví dụ chạy được: ba role và thứ tự áp dụng

Ví dụ sau dùng `ansible.builtin.debug` và `ansible.builtin.assert` để kiểm chứng thứ tự, vì vậy không chỉnh sửa hệ thống. Có thể chạy trên `localhost` mà không cần máy chủ từ xa.

Tạo cấu trúc:

```text
role-order-demo/
├── site.yml
└── roles/
    ├── system_baseline/
    │   └── tasks/
    │       └── main.yml
    ├── app_runtime/
    │   └── tasks/
    │       └── main.yml
    └── application/
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── main.yml
        └── tasks/
            └── main.yml
```

**`site.yml`**

```yaml
---
- name: Quan sát thứ tự chạy role phụ thuộc
  hosts: localhost
  gather_facts: false

  roles:
    - role: application
      vars:
        app_name: inventory-api
```

**`roles/application/defaults/main.yml`**

```yaml
---
app_port: 8080
```

**`roles/application/meta/main.yml`**

```yaml
---
dependencies:
  - role: system_baseline
  - role: app_runtime
    vars:
      runtime_family: python
```

**`roles/system_baseline/tasks/main.yml`**

```yaml
---
- name: Giai đoạn 1 - chuẩn bị hệ thống
  ansible.builtin.debug:
    msg: "01 - system_baseline: chuẩn bị các điều kiện chung"
```

**`roles/app_runtime/tasks/main.yml`**

```yaml
---
- name: Kiểm tra tham số runtime
  ansible.builtin.assert:
    that:
      - runtime_family is defined
      - runtime_family | length > 0

- name: Giai đoạn 2 - chuẩn bị runtime
  ansible.builtin.debug:
    msg: "02 - app_runtime: {{ runtime_family }}"
```

**`roles/application/tasks/main.yml`**

```yaml
---
- name: Kiểm tra tên ứng dụng
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name | length > 0

- name: Giai đoạn 3 - cấu hình ứng dụng
  ansible.builtin.debug:
    msg: "03 - application: {{ app_name }} tại cổng {{ app_port }}"
```

Đứng trong thư mục `role-order-demo/` và chạy:

```bash
ansible-playbook -i localhost, -c local site.yml
```

Các thông báo `debug` xuất hiện theo thứ tự:

```text
01 - system_baseline: chuẩn bị các điều kiện chung
02 - app_runtime: python
03 - application: inventory-api tại cổng 8080
```

Tại sao lại như vậy?

- Playbook chỉ yêu cầu chạy `application`.
- Ansible đọc metadata của `application` và xác định hai dependency.
- `system_baseline` chạy trước, tiếp theo là `app_runtime`; giá trị `runtime_family` đã được truyền ở metadata.
- Chỉ sau khi xử lý các dependency, Ansible mới thực hiện tác vụ chính của `application`.
- Biến `app_port` nhận mặc định `8080` từ `defaults/main.yml`, còn `app_name` đến từ lời gọi role.

Nếu bỏ danh sách `dependencies`, Ansible không còn biết rằng `application` cần hai role trên. Đó là lý do dependency nên mô tả một quan hệ tiên quyết thật sự thay vì chỉ là một lựa chọn trình bày.

## 4. Phụ thuộc lồng nhau và thứ tự giải quyết

Phụ thuộc có thể nhiều tầng: `application` cần `app_runtime`, còn `app_runtime` cần `system_baseline`.

Ví dụ:

**`roles/app_runtime/meta/main.yml`**

```yaml
---
dependencies:
  - role: system_baseline
```

**`roles/application/meta/main.yml`**

```yaml
---
dependencies:
  - role: app_runtime
    vars:
      runtime_family: python
```

Trong trường hợp này, thứ tự logic là:

```text
system_baseline  ->  app_runtime  ->  application
```

Ansible giải quyết dependency của role trước khi thực thi role đó. Vì vậy quan hệ lồng nhau được xử lý đệ quy. Tránh cấu trúc vòng như `role_a -> role_b -> role_a`, vì nó biểu hiện thiết kế phụ thuộc không hợp lệ và làm quy trình khó vận hành.

Nên đặt dependency tại **role thực sự có yêu cầu tiên quyết**. Chẳng hạn nếu `app_runtime` luôn cần `system_baseline` để hoạt động thì khai báo tại `app_runtime`; không yêu cầu mọi playbook sử dụng `app_runtime` tự nhớ thêm role khác.

Tuy nhiên, đừng biến một role dùng chung thành bộ điều phối của toàn bộ hệ thống. Một role `system_baseline` nên thực hiện công việc nền rõ ràng, còn một role triển khai ứng dụng có thể phụ thuộc các thành phần đó theo nhu cầu.

## 5. Phân biệt thứ tự của playbook và thứ tự dependency

Ở cấp play, Ansible có các nhóm tác vụ theo thứ tự chính:

| Thành phần trong play | Thứ tự tương đối | Mục đích thường gặp |
| --- | --- | --- |
| `pre_tasks` | Trước các role khai báo trong `roles` | Tiền kiểm, chuẩn bị biến hoặc điều kiện |
| `roles` | Sau `pre_tasks`, trước `tasks` | Chạy role được liệt kê, kèm các dependency cần thiết |
| `tasks` | Sau nhóm `roles` | Các bước điều phối bổ sung, có thể gọi role bằng include/import |
| `post_tasks` | Sau `tasks` | Hậu kiểm, tổng hợp kết quả |

Ví dụ:

```yaml
---
- name: Kết hợp các giai đoạn trong play
  hosts: localhost
  gather_facts: false

  pre_tasks:
    - name: Tiền kiểm
      ansible.builtin.debug:
        msg: "A - pre_tasks"

  roles:
    - role: application

  tasks:
    - name: Công việc sau các role tĩnh
      ansible.builtin.debug:
        msg: "B - tasks"

  post_tasks:
    - name: Hậu kiểm
      ansible.builtin.debug:
        msg: "C - post_tasks"
```

Các dependency của `application` sẽ chạy trong giai đoạn xử lý `roles`, trước tác vụ chính của role. `pre_tasks` chạy trước giai đoạn đó, còn `tasks` và `post_tasks` ở phía sau.

**Handler có lịch riêng:** tác vụ được `notify` không khiến handler chạy ngay. Ansible thường xử lý handler ở những điểm đồng bộ sau các giai đoạn `pre_tasks`, `roles/tasks` và `post_tasks`; có thể yêu cầu chạy handler đã được notify sớm hơn bằng `ansible.builtin.meta: flush_handlers`. Xem phần 8 để tránh hiểu nhầm rằng role chạy xong nghĩa là mọi handler của role đã hoàn tất.

## 6. `roles`, `import_role` và `include_role` khác nhau thế nào?

Một role có thể được sử dụng theo nhiều cách, tùy yêu cầu điều phối.

| Cách gọi | Xử lý | Vị trí trong luồng chạy | Vòng lặp trên lời gọi |
| --- | --- | --- | --- |
| `roles:` trong play | Khai báo role tĩnh | Giai đoạn role của play | Không dùng `loop` tại mục role |
| `ansible.builtin.import_role` | Nhập tĩnh, được mở rộng khi phân tích playbook | Vị trí khai báo trong `tasks` | Không |
| `ansible.builtin.include_role` | Bao gồm động khi thực thi tới tác vụ | Vị trí khai báo trong `tasks` | Có |

Ví dụ nhập role ở một vị trí xác định:

```yaml
- name: Thực thi runtime trước công việc tiếp theo
  ansible.builtin.import_role:
    name: app_runtime
  vars:
    runtime_family: python

- name: Kiểm tra mốc sau runtime
  ansible.builtin.debug:
    msg: "Đã xử lý các tác vụ runtime"
```

Ví dụ gọi động theo điều kiện:

```yaml
- name: Gọi role giám sát nếu được bật
  ansible.builtin.include_role:
    name: observability
  when: observability_enabled | default(false) | bool
```

Với `include_role`, điều kiện ở lời gọi quyết định có nạp role tại thời điểm đó. Với `import_role` và `roles:`, điều kiện gắn tại lời gọi tĩnh được áp cho các tác vụ của role khi chúng chạy; cần chú ý nếu một tác vụ thay đổi chính biến đang được kiểm tra.

**Dependency của một role không biến mất chỉ vì bạn gọi role bằng `include_role`**. Nếu role có `meta/main.yml` chứa `dependencies`, các phụ thuộc vẫn nằm trong cơ chế thực thi role. Tuy nhiên, mức độ tái sử dụng và tính lặp còn chịu tác động của cơ chế chống chạy trùng, cần xem phần kế tiếp.

## 7. Kiểm soát role bị gọi lặp

Một role nền tảng có thể được nhiều role khác tham chiếu:

```mermaid
flowchart TD
    A["application"] --> B["api_runtime"]
    A --> C["metrics_agent"]
    B --> D["system_baseline"]
    C --> D
```

Nếu Ansible luôn chạy lại `system_baseline` mỗi lần gặp một dependency, cùng bộ tác vụ có thể bị thực hiện dư thừa. Ansible có cơ chế **khử trùng lặp role** trong các tình huống gọi tĩnh và xử lý dependency: khi một role đã được chạy với cùng bộ tham số, Ansible có thể bỏ qua lần gọi trùng.

### 7.1. Những điều cần hiểu đúng

- Role cùng tên nhưng **bộ tham số khác nhau** có thể được xem là các lượt gọi khác nhau; không nên mặc định rằng mọi lần xuất hiện đều bị bỏ qua.
- Phân biệt **tham số role** với việc biến được khai báo ở nơi khác trong inventory, `vars` của play hay `extra vars`. Khi cần kiểm soát các lượt gọi, hãy truyền tham số rõ ràng và kiểm chứng bằng playbook nhỏ.
- Không dùng việc thay đổi `when` hoặc `tags` như một cách chắc chắn để buộc Ansible coi role là lượt chạy khác.
- Nếu thực sự cần chạy lại cùng role trong các ngữ cảnh có kiểm soát, có thể dùng `ansible.builtin.include_role` ở từng điểm thích hợp hoặc đặt metadata `allow_duplicates: true` trong role liên quan. Chỉ dùng khi tác vụ của role an toàn với việc chạy lặp.

Metadata cho phép trùng lặp:

```yaml
---
allow_duplicates: true
dependencies: []
```

`allow_duplicates` tác động đến việc role có được phép thực thi nhiều lần với cùng tham số theo cơ chế role hay không. Đây không phải giải pháp cho tác vụ không idempotent: role vẫn phải được thiết kế để chạy lại không gây hỏng cấu hình hay tạo tác dụng ngoài ý muốn.

### 7.2. Khi nào nên dùng `include_role` với `loop`?

Nếu một mẫu role cần cấu hình ba instance khác nhau, cách gọi động thể hiện rõ ý định:

```yaml
- name: Cấu hình từng instance
  ansible.builtin.include_role:
    name: application_instance
  loop: "{{ instances }}"
  loop_control:
    loop_var: instance
    label: "{{ instance.name }}"
  vars:
    instance_name: "{{ instance.name }}"
    instance_port: "{{ instance.port }}"
```

Ví dụ dữ liệu đầu vào:

```yaml
instances:
  - name: portal
    port: 8080
  - name: admin
    port: 8081
```

`include_role` có thể lặp tại lời gọi, trong khi `import_role` không hỗ trợ `loop` trên lời gọi. Với vòng lặp lồng nhau bên trong role, nên dùng `loop_control.loop_var` khác `instance` để tránh đè biến vòng lặp bên ngoài.

## 8. Phụ thuộc role không thay thế việc đồng bộ handler

Đây là lỗi điều phối dễ gặp trong môi trường production. Giả sử role `app_runtime` thay đổi tệp cấu hình dịch vụ và phát `notify` để restart; role `application` cần dịch vụ đã restart trước khi thực hiện bước kiểm tra kết nối.

Trong tác vụ của `app_runtime`:

```yaml
- name: Cập nhật cấu hình runtime
  ansible.builtin.template:
    src: runtime.conf.j2
    dest: /etc/example/runtime.conf
    owner: root
    group: root
    mode: "0644"
  notify: Restart example runtime
```

Và handler tương ứng:

```yaml
- name: Restart example runtime
  ansible.builtin.service:
    name: example-runtime
    state: restarted
```

Nếu `application` chỉ khai báo phụ thuộc `app_runtime`, Ansible đảm bảo **tác vụ cấu hình** của runtime được xử lý trước, nhưng không nhất thiết handler restart đã hoàn thành trước tác vụ ứng dụng. Handler chờ đến điểm được flush.

Khi cần đồng bộ rõ ràng ở giữa các giai đoạn, có thể điều phối các role dưới `tasks`:

```yaml
---
- name: Điều phối triển khai theo giai đoạn
  hosts: web
  become: true

  tasks:
    - name: Cấu hình runtime
      ansible.builtin.include_role:
        name: app_runtime

    - name: Thực thi các handler đang chờ
      ansible.builtin.meta: flush_handlers

    - name: Triển khai ứng dụng
      ansible.builtin.include_role:
        name: application
```

**Điều kiện của ví dụ:** đây là mẫu điều phối khi `application` **không đồng thời khai báo lại** `app_runtime` như một dependency; nếu có cả hai cơ chế, việc chạy trùng và cách xử lý dependency phải được xem xét riêng. `flush_handlers` thực thi **mọi handler đã được notify và đang chờ** tại thời điểm đó, không chỉ handler của `app_runtime`. Vì thế chỉ dùng ở mốc có chủ đích trong playbook.

Giải pháp khác là thiết kế role runtime sao cho nó bảo đảm trạng thái sẵn sàng bằng các tác vụ trực tiếp cần thiết, rồi mới cho role khác sử dụng. Chọn cách phù hợp với hợp đồng vận hành của role.

## 9. Tổ chức dependency trong dự án lớn

Với nhiều host và nhiều môi trường, nên tách ba loại quyết định:

| Câu hỏi | Nơi quản lý nên ưu tiên | Ví dụ |
| --- | --- | --- |
| Role này cần role nào để hoạt động? | `roles/<role>/meta/main.yml` | `application` cần `app_runtime` |
| Host hoặc môi trường nào dùng role? | Inventory, `group_vars` và playbook | Nhóm `web` dùng `application` |
| Quy trình triển khai cần những mốc đồng bộ nào? | `pre_tasks`, `tasks`, `post_tasks`, `include_role` và handler | Flush handler trước health check |

Ví dụ điều kiện bật giám sát theo môi trường:

```yaml
---
- name: Triển khai các role theo inventory
  hosts: web
  become: true

  roles:
    - role: application

  tasks:
    - name: Bật giám sát trên các máy đã chọn
      ansible.builtin.include_role:
        name: observability
      when: enable_observability | default(false) | bool
```

Biến `enable_observability` có thể được khai báo ở `group_vars` hoặc `host_vars` theo cấu trúc inventory. Role `application` tự quản lý phụ thuộc kỹ thuật bắt buộc, còn `observability` là bước tùy chọn phụ thuộc chính sách môi trường.

Khi sử dụng role từ collection, hãy tham chiếu tên đủ định danh khi phù hợp, ví dụ `company.platform.system_baseline`, đồng thời quản lý phiên bản collection trong tài liệu cài đặt. Tránh trộn lẫn câu hỏi “cài role/collection từ đâu?” với câu hỏi “role nào chạy trước?”.

### Hợp đồng của role phụ thuộc

Tối thiểu nên tài liệu hóa:

- **Đầu vào bắt buộc:** tên biến, kiểu dữ liệu, giá trị hợp lệ và nguồn khai báo.
- **Đầu vào tùy chọn:** mặc định tại `defaults/main.yml` và ý nghĩa của từng giá trị.
- **Tác động lên hệ thống:** package, file, service và handler mà role tạo hoặc thay đổi.
- **Điều kiện tiên quyết:** dependency role và trạng thái hệ thống cần có trước khi chạy.
- **Idempotence:** role có thể chạy lại an toàn hay có bước cần bảo vệ bằng `when` / kiểm tra hiện trạng.
- **Giới hạn nền tảng:** hệ điều hành, phiên bản Ansible, module, collection và quyền nâng cao cần thiết.

Đối với thao tác quản lý cấu hình nhiều máy, hợp đồng rõ ràng giúp giảm lỗi chỉ xuất hiện trong một nhóm host cụ thể.

## 10. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| Role chính chạy khi điều kiện hệ thống chưa được chuẩn bị | Thiếu dependency trong `meta/main.yml` hoặc khai báo dependency sai cấp | Kiểm tra `roles/<role>/meta/main.yml` và thứ tự gọi |
| Ansible báo không tìm được role phụ thuộc | Role chưa ở `roles_path` hoặc collection chưa được cung cấp | Kiểm tra cài đặt role/collection, tên FQCN và đường dẫn tra cứu |
| Một role chạy ít lượt hơn dự kiến | Cơ chế khử trùng lặp role với cùng tham số | Xem lại mục tiêu gọi lặp; cân nhắc `include_role` hoặc `allow_duplicates` khi phù hợp |
| Role nền chạy nhiều lần với biến khác nhau | Role được gọi với các bộ tham số khác nhau hoặc qua include động | Kiểm tra tham số truyền vào và khả năng chạy lặp an toàn |
| Tác vụ ứng dụng chạy trước khi service restart | Handler còn đang chờ sau thay đổi cấu hình | Điều phối `flush_handlers` đúng thời điểm hoặc sửa hợp đồng role |
| `when` hoạt động khác khi đổi import sang include | Import tĩnh áp điều kiện đến từng tác vụ, include động kiểm tra khi gọi | Chọn cơ chế dựa trên thời điểm muốn đánh giá điều kiện |
| Role phụ thuộc lẫn nhau khó bảo trì | Quan hệ vòng hoặc role không có trách nhiệm rõ ràng | Tách phần chung thành role độc lập, loại bỏ chu trình |
| Chạy đúng ở staging nhưng sai ở production | Khác inventory, giá trị biến, nền tảng hoặc quyền | So sánh inventory/vars, thử trên nhóm host nhỏ và kiểm tra quyền |

Có thể dùng:

```bash
# Xác nhận cấu trúc playbook và các nội dung tĩnh
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem thứ tự tác vụ Ansible có thể liệt kê trước khi chạy
ansible-playbook -i inventory.ini site.yml --list-tasks

# Kiểm tra thay đổi dự kiến, tùy khả năng check mode của từng module
ansible-playbook -i inventory.ini site.yml --check --diff

# Khi đã xác nhận phạm vi và có chủ đích chạy thật ở staging
ansible-playbook -i inventory.ini site.yml --limit staging
```

`--list-tasks` giúp quan sát các tác vụ đã xác định tĩnh; những tác vụ chỉ được nạp qua `include_role` khi thực thi có thể chưa xuất hiện đầy đủ. `--check` không phải mô phỏng tuyệt đối đối với mọi module, nên cần kiểm tra tài liệu module và thử nghiệm trên inventory phù hợp trước khi áp dụng hàng loạt.

## 11. Bài tập thực hành

**Bài 1 — Dependency căn bản.** Từ ví dụ mục 3, hoán đổi thứ tự `system_baseline` và `app_runtime` trong `roles/application/meta/main.yml`. Chạy lại và ghi nhận thứ tự các thông báo. Giải thích điều gì phụ thuộc thứ tự danh sách và điều gì phụ thuộc quan hệ tiên quyết.

**Bài 2 — Dependency lồng nhau.** Chuyển `system_baseline` sang `roles/app_runtime/meta/main.yml`, để `application` chỉ phụ thuộc `app_runtime`. Kiểm tra chuỗi `system_baseline → app_runtime → application`.

**Bài 3 — Truyền biến.** Cho `app_runtime` kiểm tra `runtime_family` bằng `assert` và in giá trị. Truyền lần lượt `python` và `nodejs` từ `meta/main.yml` của role gọi; dự đoán đầu ra.

**Bài 4 — Điều phối tùy điều kiện.** Dùng `include_role` và biến `enable_observability` để chạy role giám sát khi bật tính năng. Thử cả `true` và `false`.

**Bài 5 — Handler và các giai đoạn.** Tạo role thử nghiệm có tác vụ thay đổi file và notify handler. Quan sát thứ tự handler khi dùng `include_role`, rồi thêm `meta: flush_handlers` trước bước kiểm tra tiếp theo. Chỉ thử trên môi trường có quyền và tài nguyên do bạn kiểm soát.

### Câu hỏi tự đánh giá

1. Phụ thuộc role được khai báo ở tệp nào và có quan hệ gì với `roles:` trong playbook?
2. Khi `application` cần `app_runtime`, còn `app_runtime` cần `system_baseline`, thứ tự logic phải như thế nào?
3. Tại sao không thể dựa riêng vào dependency để khẳng định handler restart đã hoàn thành?
4. Khi nào `include_role` thuận tiện hơn `import_role`?
5. Tại sao cùng một role được tham chiếu ở nhiều nơi vẫn có thể không chạy đúng số lần xuất hiện trong YAML?

## Ghi nhớ

- Khai báo quan hệ **role phụ thuộc** trong `roles/<role>/meta/main.yml` bằng `dependencies`. Role phụ thuộc được xử lý trước tác vụ của role cần nó.
- Phân biệt **thứ tự giai đoạn** của play (`pre_tasks`, `roles`, `tasks`, `post_tasks`) với **thứ tự dependency** bên trong role.
- Dùng `import_role` cho lời gọi tĩnh, `include_role` khi cần gọi động theo điều kiện, theo vòng lặp hoặc tại một mốc điều phối cụ thể.
- Hiểu cơ chế **khử trùng lặp** và `allow_duplicates` trước khi yêu cầu một role chạy nhiều lần.
- Role đã thực hiện xong tác vụ chưa có nghĩa các **handler** đang chờ đã chạy xong; đồng bộ bằng `flush_handlers` khi thật sự cần.
- Kiểm tra thứ tự bằng ví dụ nhỏ, `--syntax-check`, `--list-tasks` và `--check --diff` trước khi triển khai trên nhiều máy.
