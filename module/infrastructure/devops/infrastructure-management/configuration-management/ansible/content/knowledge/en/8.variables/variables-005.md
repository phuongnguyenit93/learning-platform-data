# Tạo dữ liệu bằng set_fact và nạp tệp bằng include_vars

Khi tự động hóa cấu hình hạ tầng bằng Ansible, bạn thường cần nhiều hơn các biến cố định khai báo trong inventory. Ví dụ, cùng một playbook có thể triển khai môi trường `dev` và `prod`, tính địa chỉ ứng dụng từ hostname, hoặc kết hợp cấu hình chung với ngoại lệ của từng môi trường. Hai module **`ansible.builtin.set_fact`** và **`ansible.builtin.include_vars`** giúp xử lý những nhu cầu này ngay khi playbook đang chạy.

- **`set_fact`**: tạo hoặc cập nhật biến gắn với từng host từ các giá trị và biểu thức Jinja2 tại thời điểm task thực thi.
- **`include_vars`**: nạp biến từ tệp hoặc thư mục YAML/JSON trên **control node** tại thời điểm task thực thi; có thể chọn tệp động theo điều kiện hoặc biến môi trường.

Bài học thuộc chương **Biến** của module Ansible về inventory, kết nối, playbook, modules và Jinja2. Mục tiêu là biết chọn đúng cơ chế tạo và nạp dữ liệu để playbook dễ bảo trì, tránh xung đột ưu tiên biến, quản lý bí mật với Vault và kiểm tra hành vi trước khi triển khai nhiều máy.

**Sau bài học, bạn có thể:** viết task `set_fact` và `include_vars` đúng cú pháp FQCN; phân biệt biến động với biến khai báo trước; chọn đường dẫn file theo cấu trúc dự án; xác minh biến hiệu lực trên từng host; hiểu phạm vi host, độ ưu tiên và giới hạn cache; xử lý những lỗi thường gặp.

## 1. Cần hiểu biến Ansible trước khi dùng hai module

Ansible có nhiều nguồn biến. Không phải mọi nguồn đều được đọc vào cùng một thời điểm hoặc có cùng độ ưu tiên.

| Cơ chế | Dữ liệu xuất phát từ đâu? | Khi nào thích hợp? |
| --- | --- | --- |
| `group_vars/`, `host_vars/` | File biến gắn với group/host trong inventory | Chính sách chung và ngoại lệ theo host, theo môi trường |
| `vars:` | Biến khai báo trong play, block hoặc task | Giá trị đã biết khi viết playbook, trong phạm vi phù hợp |
| `vars_files:` | Danh sách file biến khai báo tại play | Bộ file biến đã xác định cho play, cần ít điều khiển theo task |
| `ansible.builtin.include_vars` | File hoặc thư mục được chọn khi task chạy | Nạp dữ liệu theo điều kiện, vòng lặp hoặc tên môi trường |
| `ansible.builtin.set_fact` | Biểu thức và dữ liệu tính được tại lúc task chạy | Tạo giá trị dẫn xuất, hợp nhất cấu hình hoặc lưu trạng thái xử lý |
| `register` | Kết quả trả về của một task | Đọc `stdout`, `rc`, `changed` hoặc dữ liệu module trả về |
| `--extra-vars` / `-e` | Tham số truyền lúc chạy Ansible | Ghi đè cấu hình đầu vào có chủ đích; có độ ưu tiên rất cao |

Ví dụ, khi một task `stat` trả về thông tin tệp, bạn dùng **`register`** để lưu kết quả đó; nếu muốn biến đổi thông tin thành một giá trị như `config_present`, bạn có thể dùng **`set_fact`**. Nếu muốn đưa hàng chục thông số môi trường từ YAML vào play, **`include_vars`** giúp tránh viết lại chúng trong task.

> Quy tắc thực hành: dùng inventory hoặc file biến cho **dữ liệu cấu hình ổn định**; dùng `include_vars` cho **thời điểm và nguồn nạp dữ liệu**; dùng `set_fact` cho **giá trị thực sự cần tính trong quá trình chạy**.

## 2. Tạo dữ liệu bằng ansible.builtin.set_fact

### 2.1. Cú pháp cơ bản

`set_fact` là module tích hợp trong `ansible-core`, gọi bằng FQCN `ansible.builtin.set_fact`:

```yaml
---
- name: Tao bien khi playbook chay
  hosts: all
  gather_facts: false

  tasks:
    - name: Tao ten hien thi theo host
      ansible.builtin.set_fact:
        display_name: "node-{{ inventory_hostname }}"

    - name: In bien vua tao
      ansible.builtin.debug:
        msg: "{{ display_name }}"
```

`inventory_hostname` là tên host trong inventory. Mỗi host sẽ có `display_name` riêng, ví dụ `node-web01` và `node-web02`. Task `set_fact` **không đổi hostname hệ điều hành**, không tạo file trên máy đích và không ghi cấu hình trực tiếp; nó tạo biến Ansible trong ngữ cảnh thực thi.

Thông thường các biến được tạo bởi `set_fact` được dùng cho **các task tiếp theo** của cùng host trong lần chạy playbook đó. Giá trị được tính và gán khi task chạy, thay vì trở thành một biểu thức tự tính lại liên tục nếu biến nguồn sau đó thay đổi.

### 2.2. Tính toán bằng Jinja2

Giả sử bạn có các biến sau:

```yaml
vars:
  base_port: 8000
  port_offset: 81
  environment_name: dev
```

Bạn có thể tạo dữ liệu dẫn xuất:

```yaml
- name: Tinh gia tri su dung trong task sau
  ansible.builtin.set_fact:
    effective_port: "{{ (base_port | int) + (port_offset | int) }}"
    service_label: "{{ environment_name }}-{{ inventory_hostname }}"
```

Sau task, `effective_port` biểu diễn giá trị tính được `8081`; `service_label` mang tên môi trường và host. Bộ lọc `int` giúp ép kiểu trước phép cộng khi giá trị đầu vào có thể là chuỗi (ví dụ nhận từ tham số CLI).

Nếu đầu vào có thể thiếu, dùng `default` **khi thực sự có một mặc định hợp lệ**:

```yaml
- name: Lay cong neu khong co gia tri cau hinh
  ansible.builtin.set_fact:
    effective_port: "{{ app_port | default(8080) | int }}"
```

Không nên dùng `default` để che giấu lỗi thiếu biến bắt buộc. Với giá trị cần có, ưu tiên `ansible.builtin.assert` để báo lỗi rõ ràng.

### 2.3. Tạo dictionary và list

`set_fact` có thể tạo cấu trúc dữ liệu, không chỉ một chuỗi:

```yaml
- name: Tao cau hinh logic cho tung host
  ansible.builtin.set_fact:
    runtime_config:
      host: "{{ inventory_hostname }}"
      service_name: demo-api
      listen_port: 8080
      log_enabled: true
      allowed_networks:
        - 10.0.0.0/8
        - 172.16.0.0/12
```

Truy cập các trường sau đó:

```yaml
- name: Xem port
  ansible.builtin.debug:
    msg: "{{ runtime_config.service_name }} listen={{ runtime_config.listen_port }}"

- name: Xem danh sach mang duoc phep
  ansible.builtin.debug:
    var: runtime_config.allowed_networks
```

Cấu trúc có tên như `runtime_config` giảm nguy cơ va chạm với những biến quá chung chung (`port`, `name`, `path`) khi nhiều roles cùng chạy trên một host.

### 2.4. Hợp nhất cấu hình bằng combine

Giả sử bạn có cấu hình mặc định và phần ghi đè theo môi trường:

```yaml
vars:
  default_config:
    server:
      port: 8080
      tls_enabled: false
    logging:
      level: INFO
  environment_overrides:
    server:
      port: 8443
```

Nếu muốn **giữ nguyên** trường `server.tls_enabled` và chỉ ghi đè `server.port`, có thể dùng bộ lọc Jinja2 `combine` với `recursive=True`:

```yaml
- name: Hop nhat cau hinh theo cau truc long nhau
  ansible.builtin.set_fact:
    effective_config: >-
      {{ default_config | combine(environment_overrides, recursive=True) }}
```

Kết quả dự kiến:

```yaml
server:
  port: 8443
  tls_enabled: false
logging:
  level: INFO
```

Cách hợp nhất này được chỉ định **tường minh bằng filter**. Đừng nhầm nó với quy tắc ưu tiên biến của Ansible: khi một nguồn có ưu tiên cao định nghĩa lại một biến dictionary cùng tên, bạn không nên mặc định Ansible sẽ hợp nhất sâu từng khóa con.

### 2.5. set_fact khác register ở điểm nào?

Ví dụ, muốn kiểm tra xem file cấu hình có tồn tại:

```yaml
- name: Kiem tra file
  ansible.builtin.stat:
    path: /etc/os-release
  register: os_release_result

- name: Chuyen ket qua thanh bien nghiep vu
  ansible.builtin.set_fact:
    os_release_present: "{{ os_release_result.stat.exists | default(false) }}"

- name: In gia tri da xu ly
  ansible.builtin.debug:
    var: os_release_present
```

`register` giữ **kết quả module**, trong đó có thể có `stat`, `changed`, `failed` hoặc các trường khác. `set_fact` tạo **biến mới do bạn đặt tên**. Cả hai đều có phạm vi liên quan đến host, nhưng không thay thế hoàn toàn vai trò của nhau.

Ví dụ trên cần có máy đích đủ điều kiện để chạy `stat`; các ví dụ chỉ dùng `set_fact` và `debug` trong lab ở mục 5 có thể chạy với kết nối local.

## 3. Nạp dữ liệu bằng ansible.builtin.include_vars

### 3.1. Nạp một file YAML

Giả sử dự án có file `vars/app.yml`:

```yaml
---
app_name: demo-api
app_port: 8080
log_level: INFO
```

Dùng `include_vars`:

```yaml
- name: Nap bien ung dung tu file
  ansible.builtin.include_vars:
    file: vars/app.yml

- name: Doc bien vua nap
  ansible.builtin.debug:
    msg: "{{ app_name }}:{{ app_port }}"
```

Trong trường hợp này, các khóa trong `vars/app.yml` (`app_name`, `app_port`, `log_level`) trở thành biến mà các task tiếp theo có thể tham chiếu.

**Điểm thiết yếu:** `include_vars` lấy file từ môi trường chạy Ansible (control node, hoặc execution environment) theo cơ chế tìm đường dẫn của Ansible. Nó **không tự SSH vào managed node để đọc file nằm trên máy đích**. Nếu muốn đọc nội dung file từ máy đích, bạn cần module phù hợp khác, ví dụ `slurp` trong trường hợp thích hợp.

### 3.2. Dùng name để giữ biến trong một namespace

Khi nạp nhiều file, dễ gặp những khóa phổ biến như `port` hoặc `name`. Tham số `name` giúp gom các khóa nạp được vào một dictionary thay vì rải ở cấp cao nhất:

```yaml
- name: Nap bien co namespace
  ansible.builtin.include_vars:
    file: vars/app.yml
    name: app_config

- name: Xem cau hinh ung dung
  ansible.builtin.debug:
    msg: "{{ app_config.app_name }}:{{ app_config.app_port }}"
```

Lúc này, các trường được dùng qua `app_config.app_name`, `app_config.app_port`. Việc nạp bằng `name: app_config` **không đồng nghĩa** tự tạo biến cấp cao nhất `app_port`.

Đây là quy ước phù hợp với cấu hình lớn: đặt tên dictionary theo mục đích (`app_config`, `db_config`, `feature_config`) và truy cập các giá trị dưới dictionary tương ứng.

### 3.3. Chọn tệp động theo môi trường

`include_vars` là một **task**, nên có thể dùng biểu thức Jinja2, điều kiện `when` và vòng lặp giống nhiều task khác.

```yaml
- name: Nap file theo moi truong
  ansible.builtin.include_vars:
    file: "vars/env/{{ target_env }}.yml"
    name: environment_config
```

Với `target_env: dev`, task nạp `vars/env/dev.yml`; với `target_env: prod`, task nạp `vars/env/prod.yml`.

Nếu `target_env` nhận từ CLI hoặc nguồn không hoàn toàn tin cậy, **kiểm tra danh sách giá trị được phép** trước khi dùng biến tạo đường dẫn:

```yaml
- name: Xac minh moi truong duoc ho tro
  ansible.builtin.assert:
    that:
      - target_env in ['dev', 'prod']
    fail_msg: "Chi ho tro dev hoac prod"
```

Không ghép tên file từ dữ liệu tùy ý rồi nạp thẳng; input có thể gây nạp sai file hoặc khiến playbook xử lý dữ liệu ngoài phạm vi dự kiến.

### 3.4. Nạp cả thư mục

Có thể dùng tham số `dir` thay cho `file`:

```yaml
- name: Nap cac file cau hinh tinh nang
  ansible.builtin.include_vars:
    dir: vars/features
    extensions:
      - yml
      - yaml
    name: feature_config
```

Ansible sẽ đọc các file phù hợp trong thư mục và hợp nhất biến theo cách của module `include_vars`. Module hỗ trợ các tùy chọn như `depth` (độ sâu tìm kiếm), `files_matching` (lọc theo tên file) và `ignore_files` (bỏ qua một số file); kiểm tra tài liệu của phiên bản đang dùng khi cần.

**Không nên định nghĩa cùng một khóa trong nhiều file rồi dựa vào thứ tự đọc** để quyết định giá trị cuối cùng. Nếu nhiều file chứa `app_port`, hãy tách phạm vi, đổi tên khóa hoặc quy định quá trình hợp nhất cụ thể. Việc nạp theo thư mục mặc định có thể đi vào các thư mục con; chọn `depth` rõ ràng khi cấu trúc có nhiều tầng.

### 3.5. Đường dẫn tương đối phụ thuộc vị trí task

Với task `include_vars` viết trực tiếp trong playbook, đường dẫn tương đối thường được tìm theo ngữ cảnh thư mục playbook. Khi task nằm trong role, Ansible ưu tiên cách tìm file theo cấu trúc của role, trong đó thư mục `vars/` của role là nơi thường dùng cho `include_vars`.

Ví dụ role:

```text
roles/
  web/
    tasks/
      main.yml
    vars/
      tuning.yml
```

Task trong `roles/web/tasks/main.yml` có thể viết:

```yaml
- name: Nap bien cua role
  ansible.builtin.include_vars:
    file: tuning.yml
    name: web_tuning
```

Ansible tìm file theo cơ chế tìm đường dẫn của role. Tránh phụ thuộc vào **thư mục hiện hành của terminal** để đoán file nào sẽ được nạp; khi phát sinh lỗi đường dẫn, kiểm tra vị trí task, loại `file`/`dir`, vị trí file thật và ngữ cảnh role/playbook.

### 3.6. include_vars và vars_files khác nhau thế nào?

`vars_files` là từ khóa cấp **play**, còn `include_vars` là một **task**:

```yaml
---
- name: Vi du vars_files
  hosts: all
  vars_files:
    - vars/app.yml
  tasks:
    - name: In ten ung dung
      ansible.builtin.debug:
        var: app_name
```

So với:

```yaml
---
- name: Vi du include_vars
  hosts: all
  tasks:
    - name: Nap bien khi den task
      ansible.builtin.include_vars:
        file: vars/app.yml
    - name: In ten ung dung
      ansible.builtin.debug:
        var: app_name
```

Hai cách có thể mang đến cùng giá trị khi cấu hình đơn giản, nhưng **thời điểm và ngữ cảnh** khác nhau. `include_vars` đặc biệt phù hợp khi cần nạp tùy điều kiện, nạp nhiều file trong vòng lặp hoặc quyết định tên file sau khi một task trước đó đã tính toán biến.

## 4. Thời điểm thực thi và phạm vi biến

### 4.1. Dữ liệu chỉ có sau task tạo/nạp

Các task chạy theo thứ tự được khai báo trong play. Ví dụ:

```yaml
tasks:
  - name: Tao bien moi
    ansible.builtin.set_fact:
      build_label: "release-{{ inventory_hostname }}"

  - name: Dung bien vua tao
    ansible.builtin.debug:
      var: build_label
```

Nếu đảo thứ tự và tham chiếu `build_label` trước task `set_fact`, Ansible có thể báo biến chưa được định nghĩa. Tương tự, `include_vars` phải được thực thi trước khi một task cần dùng những biến mà file đó cung cấp.

Một task bị **`when` bỏ qua** sẽ không tạo/nạp biến như bạn kỳ vọng. Khi có nhánh điều kiện, nên xác định rõ biến có thể tồn tại hay không; dùng `assert` khi dữ liệu đó bắt buộc.

### 4.2. set_fact gắn với host hiện tại

Giả sử inventory có `web01` và `web02`:

```yaml
- name: Tao nhan rieng cho tung host
  ansible.builtin.set_fact:
    host_label: "{{ inventory_hostname }}-ready"
```

Giá trị `host_label` của `web01` là `web01-ready`, còn của `web02` là `web02-ready`. `set_fact` không tạo biến global dùng chung cho mọi host theo nghĩa một giá trị duy nhất.

Trong những trường hợp phù hợp, có thể tra biến của host khác qua `hostvars['web02']['host_label']`, **nhưng chỉ khi biến đã được tạo cho host đó**. Đừng dựa vào thứ tự chạy song song để đọc dữ liệu chưa sẵn sàng từ host khác, nhất là khi dùng `serial` hoặc chia nhóm thực thi.

`include_vars` cũng được chạy theo ngữ cảnh host đang được xử lý: file được nạp vào biến dành cho host đó. Có thể cho các host nạp file khác nhau qua điều kiện và biến riêng, nhưng phải kiểm tra để tránh dữ liệu môi trường bị trộn lẫn.

### 4.3. Chạy lại playbook có giữ biến không?

Mặc định, các biến do `set_fact` tạo ra tồn tại trong **lần chạy Ansible hiện tại** và có thể dùng ở những play tiếp theo trong cùng lần chạy cho host đó. Chúng **không tự trở thành một tệp cấu hình trên máy đích**, cũng không tự tồn tại vĩnh viễn qua một lần chạy `ansible-playbook` mới.

Nếu muốn dữ liệu dùng lại qua nhiều lần chạy, cần cân nhắc **fact caching**, nguồn dữ liệu bền vững hoặc file cấu hình được quản lý có chủ đích. Phần `cacheable` sẽ được giải thích riêng ở mục 7.

## 5. Thực hành trọn vẹn: nạp dev/prod rồi tạo cấu hình hiệu lực

Ví dụ này thiết kế để **chạy được trên localhost** với một inventory nhỏ, không cần VM bên ngoài hoặc thay đổi file cấu hình hệ thống. Bạn vẫn sử dụng đúng cấu trúc playbook, FQCN và Jinja2 như khi quản lý nhiều máy Linux qua SSH.

### 5.1. Cấu trúc thư mục

```text
ansible-variables-lab/
├── inventory.ini
├── site.yml
└── vars/
    ├── common.yml
    └── env/
        ├── dev.yml
        └── prod.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

`ansible_connection=local` yêu cầu Ansible chạy các thao tác cần thực thi trên control node. Trong bài này, các task chính là `include_vars`, `set_fact`, `assert` và `debug`, không thay đổi trạng thái hệ điều hành.

### 5.2. Khai báo file biến chung

File `vars/common.yml`:

```yaml
---
service_name: demo-api
base_dir: /opt/demo-api
health_path: /health
```

Đây là thông số **ổn định** của ứng dụng. Không cần đặt lại chúng trong mỗi file môi trường.

### 5.3. Tạo dữ liệu dev và prod

File `vars/env/dev.yml`:

```yaml
---
environment_name: dev
app_port: 8081
replicas: 1
enable_debug: true
```

File `vars/env/prod.yml`:

```yaml
---
environment_name: prod
app_port: 9080
replicas: 3
enable_debug: false
```

Cả hai tệp có **cùng cấu trúc biến**, chỉ khác giá trị. Điều này giúp playbook tạo `effective_config` bằng cùng một công thức, thay vì phải viết hai nhánh cấu hình gần giống nhau.

### 5.4. Viết playbook site.yml

```yaml
---
- name: Tao cau hinh ung dung tu file bien
  hosts: lab
  gather_facts: false

  vars:
    target_env: dev

  tasks:
    - name: Chi cho phep chon moi truong hop le
      ansible.builtin.assert:
        that:
          - target_env in ['dev', 'prod']
        fail_msg: "target_env phai la dev hoac prod"

    - name: Nap bien chung
      ansible.builtin.include_vars:
        file: vars/common.yml
        name: common_config

    - name: Nap bien cua moi truong da chon
      ansible.builtin.include_vars:
        file: "vars/env/{{ target_env }}.yml"
        name: env_config

    - name: Kiem tra port hop le
      ansible.builtin.assert:
        that:
          - "(env_config.app_port | int) >= 1"
          - "(env_config.app_port | int) <= 65535"
        fail_msg: "app_port phai nam trong khoang 1..65535"

    - name: Tao cau hinh cuoi cung
      ansible.builtin.set_fact:
        effective_config:
          service: "{{ common_config.service_name }}"
          environment: "{{ env_config.environment_name }}"
          listen_port: "{{ env_config.app_port }}"
          replicas: "{{ env_config.replicas }}"
          debug: "{{ env_config.enable_debug }}"
          work_dir: "{{ common_config.base_dir }}"
          health_path: "{{ common_config.health_path }}"

    - name: In cau hinh hieu luc
      ansible.builtin.debug:
        var: effective_config
```

**Ý nghĩa từng task:**

1. `assert` từ chối `target_env` ngoài danh sách cho phép trước khi tên đó được dùng tạo đường dẫn file.
2. `include_vars` nạp `common.yml` vào dictionary `common_config`.
3. `include_vars` tiếp tục nạp đúng file `dev.yml` hoặc `prod.yml` vào `env_config`.
4. `assert` kiểm tra port trước khi dữ liệu được sử dụng cho triển khai cấu hình.
5. `set_fact` tạo dictionary `effective_config` bằng cách kết hợp dữ liệu hai nguồn.
6. `debug` cho thấy giá trị đang được sử dụng, hỗ trợ kiểm tra trước khi triển khai thật.

Trong tình huống này, **không có task ghi file hoặc chạy service trên Linux**. Việc in `effective_config` là bằng chứng mô hình dữ liệu đã được nạp và tính đúng, chứ chưa phải bằng chứng một ứng dụng đã được cấu hình.

### 5.5. Kiểm tra cú pháp và chạy

Từ thư mục `ansible-variables-lab/`:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

Với `target_env: dev`, kết quả debug **về mặt giá trị** tương đương:

```yaml
effective_config:
  service: demo-api
  environment: dev
  listen_port: 8081
  replicas: 1
  debug: true
  work_dir: /opt/demo-api
  health_path: /health
```

Định dạng hiển thị và kiểu biểu diễn số/boolean trong callback có thể khác tùy phiên bản và cấu hình Ansible; hãy kiểm tra **ý nghĩa giá trị** chứ không phụ thuộc vào thứ tự từng dòng output.

Chạy lại với `prod` bằng cách ghi đè biến đầu vào:

```bash
ansible-playbook -i inventory.ini site.yml -e 'target_env=prod'
```

Khi đó bạn kỳ vọng `environment: prod`, `listen_port: 9080`, `replicas: 3` và `debug: false`. Vì `target_env` đến từ extra vars, giá trị CLI ghi đè `target_env: dev` ở play.

Thử đầu vào không hợp lệ để thấy `assert` dừng sớm:

```bash
ansible-playbook -i inventory.ini site.yml -e 'target_env=unknown'
```

Kết quả kỳ vọng là task xác nhận môi trường **`FAILED`** với thông báo rõ ràng, và các task nạp file không được chạy. Đây là lỗi dự kiến của bài lab; không có lý do tạo file `vars/env/unknown.yml`.

### 5.6. Dùng kết quả trong task cấu hình thật

Khi đã có `effective_config`, một role có thể tham chiếu các trường như:

```yaml
- name: In endpoint du kien
  ansible.builtin.debug:
    msg: >-
      http://127.0.0.1:{{ effective_config.listen_port }}{{ effective_config.health_path }}
```

Trong dự án triển khai thật, bạn sẽ truyền dữ liệu đó cho các module phù hợp như `ansible.builtin.template`, `ansible.builtin.copy`, `ansible.builtin.package` hoặc module dịch vụ. Hãy áp dụng mô hình **kiểm tra dữ liệu trước → kiểm tra thay đổi → triển khai giới hạn host → xác minh**, thay vì dùng `set_fact` để thay cho các module quản lý trạng thái hệ thống.

## 6. Thứ tự ưu tiên: include_vars và set_fact có ghi đè biến cũ không?

Trong cùng một playbook, nhiều nguồn có thể định nghĩa một khóa giống nhau. Với các mức ưu tiên thông thường, biến do **`include_vars` nạp ở task** có ưu tiên cao hơn nhiều biến inventory và biến play; biến do **`set_fact` tạo trong lần chạy** thường có ưu tiên cao hơn biến từ `include_vars`; **`--extra-vars`** có độ ưu tiên rất cao.

Ví dụ:

```yaml
---
- name: Minh hoa uu tien bien
  hosts: lab
  gather_facts: false

  vars:
    app_port: 8000

  tasks:
    - name: Nap file co app_port 8081
      ansible.builtin.include_vars:
        file: vars/env/dev.yml

    - name: Tao app_port 9000 khi runtime
      ansible.builtin.set_fact:
        app_port: 9000

    - name: In app_port dang hieu luc
      ansible.builtin.debug:
        var: app_port
```

Trong ví dụ riêng này, `debug` thông thường sẽ nhìn thấy **`9000`** vì biến `set_fact` đã đặt một giá trị có ưu tiên cao hơn. Nếu chạy kèm `-e 'app_port=9999'`, giá trị hiển thị thường là **`9999`** do extra vars ưu tiên cao hơn nữa.

Tuy nhiên, **không nên dùng việc ghi đè lặp lại cùng tên như một thiết kế chính**. Đặt cấu hình nguồn trong dictionary riêng (`app_config`, `env_config`) rồi tạo `effective_config` rõ ràng sẽ dễ đọc, dễ review và ít bất ngờ hơn.

### 6.1. Độ ưu tiên không chỉ phụ thuộc task chạy sau

Một trực giác sai thường gặp là “task khai báo sau cùng luôn thắng”. Quy tắc thực tế là **cấp ưu tiên biến** và ngữ cảnh thực thi quyết định giá trị nhìn thấy. Task sau không nhất thiết ghi đè được biến từ nguồn có độ ưu tiên cao hơn, ví dụ giá trị được truyền qua `--extra-vars`.

Cần tham chiếu thứ tự ưu tiên biến của đúng phiên bản Ansible khi phải xử lý xung đột phức tạp giữa role defaults, inventory vars, play vars, `include_vars`, `set_fact`, role parameters và extra vars.

### 6.2. Dictionary có thể bị thay toàn bộ

Ví dụ inventory chứa:

```yaml
app_config:
  port: 8080
  logging:
    level: INFO
```

Sau đó một nguồn ưu tiên cao hơn khai báo:

```yaml
app_config:
  port: 9080
```

Đừng mặc định `app_config.logging.level` vẫn tồn tại do Ansible tự hợp nhất các dictionary từ mọi nguồn. Nếu muốn hợp nhất cấu trúc lồng nhau, hãy dùng các dictionary **tên khác nhau** và phép `combine(..., recursive=True)` một cách chủ đích.

## 7. cacheable trong set_fact và giới hạn lưu qua nhiều lần chạy

`set_fact` có tham số `cacheable: true`:

```yaml
- name: Tao fact co the duoc cache
  ansible.builtin.set_fact:
    discovered_role: "web"
    cacheable: true
```

Tham số này **không tự bật hệ thống lưu cache**. Để giữ thông tin qua nhiều lần chạy `ansible-playbook`, bạn còn cần một **fact cache plugin phù hợp được cấu hình và kích hoạt**. Nếu không có fact cache bền vững, đừng kỳ vọng giá trị `discovered_role` còn tồn tại sau khi tiến trình kết thúc.

Một điểm nâng cao dễ gây nhầm: khi dùng `cacheable: true`, Ansible tạo hai biểu diễn của biến: một **host variable** có ưu tiên cao phục vụ lần chạy hiện tại và một **ansible_fact** có độ ưu tiên thấp hơn để sử dụng trong cơ chế fact caching. Vì vậy, giá trị cache được khôi phục ở lần chạy sau có thể chịu quy tắc ưu tiên khác với biến `set_fact` đang hoạt động trong lần chạy hiện tại.

`ansible.builtin.meta: clear_facts` xóa những Ansible facts mà cơ chế đó quản lý, **không nhất thiết xóa bản host variable có độ ưu tiên cao** vừa được `set_fact` tạo trong cùng lần chạy. Đừng dùng `clear_facts` như cách “reset mọi biến runtime”.

| Câu hỏi | `set_fact` mặc định | `set_fact` với `cacheable: true` |
| --- | --- | --- |
| Có dùng được ở task tiếp theo cùng host? | Có | Có |
| Có tự tạo file cấu hình trên managed node? | Không | Không |
| Có tự tồn tại sau lần chạy mới? | Không | Chỉ khi cơ chế fact caching phù hợp được cấu hình và lưu được |
| Có thể gặp vấn đề precedence? | Có | Có; đặc biệt khác biệt giữa host var và cached fact |

**Thiết kế phù hợp:** dùng `set_fact` để tính dữ liệu ngắn hạn trong phiên chạy; khi cần state dùng lâu dài, phải quyết định rõ nguồn lưu trữ bền vững, vòng đời của dữ liệu và quyền truy cập. Không dùng cache cho bí mật trừ khi cơ chế lưu trữ, mã hóa và phân quyền đã được đánh giá đầy đủ.

## 8. Bảo mật khi nạp file và tạo biến

Cả hai module thường xử lý **dữ liệu cấu hình**, trong đó có thể chứa password, token hoặc certificate. Việc nạp hoặc gán biến **không tự động che giấu dữ liệu khỏi mọi log**.

### 8.1. Dùng Vault cho dữ liệu nhạy cảm

Giả sử một file biến chứa mật khẩu ứng dụng. Thay vì lưu văn bản thuần trong Git, có thể dùng Ansible Vault để mã hóa file:

```bash
ansible-vault create --vault-id dev@prompt vars/env/dev-secrets.yml
```

Nội dung YAML được nhập qua trình biên tập của Vault, nhưng file được lưu ở dạng mã hóa. Khi nạp bằng `include_vars`, phải cung cấp vault identity hoặc cơ chế giải mã tương ứng trong môi trường thực thi:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
```

Đây chỉ là minh họa cơ chế Vault. Playbook lab ở mục 5 **không cần file secret**, nên không có lý do phải tạo hoặc nạp `dev-secrets.yml` để chạy lab đó.

### 8.2. Không in biến nhạy cảm

Với task có thể hiển thị dữ liệu nhạy cảm, dùng `no_log: true` và tránh `debug` giá trị secret:

```yaml
- name: Nap cau hinh nhay cam
  ansible.builtin.include_vars:
    file: vars/env/dev-secrets.yml
    name: secret_config
  no_log: true
```

`no_log` hỗ trợ giảm lộ dữ liệu từ output task, nhưng **không thay thế quản lý secret**, phân quyền người vận hành, bảo vệ fact cache hoặc kiểm soát hệ thống log bên ngoài.

Ngoài ra, `--check --diff` không bảo đảm che được giá trị trong nội dung file cấu hình. Không phát tán diff hay log nếu có secrets.

### 8.3. Bảo vệ đường dẫn file động

Nếu `include_vars` lấy tên file từ một biến, hãy kiểm tra biến được phép thuộc những giá trị nào. Phương pháp ở mục 5 sử dụng `assert` trước khi nạp `vars/env/{{ target_env }}.yml`.

Trong dự án thực tế, môi trường được phép (`dev`, `staging`, `prod`), quyền truy cập repository và bước review thay đổi thường quan trọng hơn việc chỉ tin rằng tên file do người chạy nhập là hợp lệ.

## 9. Kiểm tra kết quả và chẩn đoán lỗi

### 9.1. Lệnh kiểm tra đề xuất

Với cấu trúc dự án ở mục 5:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml -e 'target_env=dev'
ansible-playbook -i inventory.ini site.yml -e 'target_env=prod'
```

`--syntax-check` giúp tìm lỗi cú pháp playbook và nhiều lỗi cấu trúc; với `include_vars` **động**, file được chọn khi task thực thi nên cú pháp/giá trị thực tế của mọi nhánh chưa chắc đã được kiểm tra chỉ bằng `--syntax-check`. Vì vậy, chạy riêng những môi trường cần hỗ trợ trong lab là bước cần thiết.

Task `debug` hiển thị `effective_config` là cách kiểm tra dữ liệu đầu ra. Nếu dùng dữ liệu này để cấu hình máy Linux, mới cần kiểm tra tiếp kết nối, quyền, trạng thái file/dịch vụ và chế độ `--check --diff` theo module cụ thể.

### 9.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Could not find or access` file | Sai đường dẫn `file`/`dir`, tên môi trường hoặc vị trí task trong role | Kiểm tra đường dẫn thực tế, thư mục playbook/role và giá trị biến chọn file |
| YAML parser error | Thụt lề, tab, quote hoặc cấu trúc trong file biến không hợp lệ | Kiểm tra YAML tại file được nạp và lần chạy phát sinh lỗi |
| `'app_config' is undefined` | Task include chưa chạy, bị `when` bỏ qua hoặc dùng tên namespace khác | Kiểm tra thứ tự task, điều kiện, `name:` của `include_vars` |
| `'dict object' has no attribute 'app_port'` | File nạp thiếu khóa `app_port` hoặc cấu trúc thay đổi | Xem file nguồn và validate bằng `assert` trước khi dùng |
| Giá trị không như mong đợi | Biến bị nguồn có ưu tiên cao hơn ghi đè, hoặc set_fact đặt cùng tên | Kiểm tra `-e`, nguồn inventory, include_vars, set_fact và tên khóa |
| `target_env=unknown` thất bại ở assert | Tên môi trường không thuộc tập cho phép | Chọn `dev` hoặc `prod`; cập nhật danh sách có review nếu thêm môi trường |
| File Vault không giải mã được | Thiếu/mismatch vault identity hoặc mật khẩu | Cấp đúng `--vault-id` theo chính sách, kiểm tra cấu hình Vault |
| Host không nhìn thấy biến của host khác | Host kia chưa chạy task set_fact hoặc không nằm trong inventory | Kiểm tra host pattern, thứ tự task và thời điểm truy cập `hostvars` |
| Tưởng biến được lưu qua lần chạy khác | Không bật fact caching hoặc biến chỉ là dữ liệu runtime | Cấu hình fact cache khi cần, hoặc quản lý state bền vững riêng |
| `debug` lộ giá trị secret | In trực tiếp toàn bộ dictionary chứa dữ liệu nhạy cảm | Không debug secrets; dùng `no_log` khi phù hợp, tách output công khai |

### 9.3. Cách điều tra theo thứ tự

Khi `effective_config` sai, hãy xác định vấn đề theo chuỗi:

```text
Tên host trong inventory
        |
        v
Giá trị target_env / điều kiện assert
        |
        v
Đường dẫn file được include_vars lựa chọn
        |
        v
Cấu trúc biến (name, key, kiểu dữ liệu)
        |
        v
Biểu thức set_fact và filter Jinja2
        |
        v
Nguồn có precedence cao hơn (ví dụ -e)
        |
        v
Task sử dụng effective_config
```

Phân biệt **lỗi dữ liệu biến** với **lỗi kết nối hay module trên managed node**. Playbook có thể tạo `effective_config` thành công ở control node nhưng sau đó thất bại khi role cố ghi file hoặc khởi động service ở máy đích vì thiếu quyền hoặc đường mạng.

## 10. Bài tập kiểm tra kiến thức

### Bài 1 — Tính giá trị sau set_fact

Cho:

```yaml
vars:
  base_port: 8000
  offset: 12

tasks:
  - name: Tinh port
    ansible.builtin.set_fact:
      final_port: "{{ (base_port | int) + (offset | int) }}"

  - name: In port
    ansible.builtin.debug:
      var: final_port
```

**Câu hỏi:** `final_port` có giá trị bao nhiêu? Giá trị này được tính ở thời điểm nào?

**Đáp án:** `8012`. `set_fact` tính và gán khi task chạy trên host tương ứng, sau đó các task tiếp theo dùng giá trị đã gán.

### Bài 2 — Namespace khi include_vars

File `vars/service.yml`:

```yaml
---
service_name: report-api
service_port: 8080
```

Task:

```yaml
- name: Nap bien
  ansible.builtin.include_vars:
    file: vars/service.yml
    name: service_config
```

**Câu hỏi:** Nên dùng `service_port` hay `service_config.service_port` ở task sau?

**Đáp án:** `service_config.service_port`; tham số `name:` gom những khóa vừa nạp vào dictionary `service_config`.

### Bài 3 — Xung đột ưu tiên

Play đặt `app_port: 8000`. Task `include_vars` nạp `app_port: 8081`. Task `set_fact` gán `app_port: 9000`. Người vận hành chạy kèm `-e 'app_port=9999'`.

**Câu hỏi:** Biến `app_port` có giá trị hiệu lực nào khi một task `debug` đọc nó?

**Đáp án:** `9999`, vì extra vars có ưu tiên rất cao. Nếu bỏ `-e`, `set_fact` thường làm giá trị hiệu lực là `9000` trong trường hợp này.

### Bài 4 — Nạp file dev hoặc prod

Bạn có `vars/env/dev.yml` và `vars/env/prod.yml`. Hãy viết task chỉ cho phép chọn đúng hai môi trường và nạp file phù hợp dưới tên `runtime_env`.

**Một lời giải:**

```yaml
- name: Xac minh moi truong
  ansible.builtin.assert:
    that:
      - target_env in ['dev', 'prod']

- name: Nap bien moi truong
  ansible.builtin.include_vars:
    file: "vars/env/{{ target_env }}.yml"
    name: runtime_env
```

Sau đó, có thể đọc `runtime_env.environment_name` nếu file tương ứng khai báo khóa `environment_name`.

### Bài 5 — Thực hành kiểm tra cache

**Câu hỏi:** Nếu thêm `cacheable: true` vào task `set_fact` nhưng chưa cấu hình fact cache bền vững, liệu lần chạy playbook mới có bảo đảm đọc lại giá trị cũ không?

**Đáp án:** Không. `cacheable: true` chỉ đánh dấu dữ liệu đủ điều kiện cache theo cơ chế Ansible; cần có fact cache được cấu hình phù hợp để giữ dữ liệu qua nhiều lần chạy.

### Bài 6 — Xác định đúng module

**Câu hỏi:** Bạn muốn đọc một YAML có sẵn trên **managed node**. Có nên dùng `ansible.builtin.include_vars` với `file:` trỏ thẳng tới đường dẫn trên managed node không?

**Đáp án:** Không. `include_vars` nạp file theo ngữ cảnh filesystem của control node/EE. Muốn lấy nội dung từ managed node, dùng module phù hợp như `slurp` rồi giải mã và xử lý dữ liệu theo nhu cầu; việc xử lý dữ liệu nhạy cảm cần được kiểm soát cẩn thận.

## 11. Checklist trước khi áp dụng trong dự án thật

- [ ] Dữ liệu nguồn ổn định nằm đúng nơi (inventory, `group_vars`, `host_vars` hoặc file biến), không bị sao chép khắp nhiều task.
- [ ] `include_vars` dùng đúng `file` hoặc `dir` và đường dẫn phù hợp với playbook/role.
- [ ] Khi nạp nhiều file, ưu tiên `name:` để giữ dữ liệu trong dictionary có ngữ nghĩa.
- [ ] Tên file động được kiểm tra bằng `assert` hoặc quy tắc lựa chọn chặt chẽ.
- [ ] Các task cần dùng biến chạy **sau** task tạo/nạp biến; đã xét trường hợp task `include_vars` bị skip.
- [ ] `set_fact` chỉ tạo giá trị dẫn xuất cần thiết, tránh đặt lại trùng tên với quá nhiều nguồn biến khác.
- [ ] Có kiểm tra kiểu dữ liệu và miền giá trị cho port, đường dẫn, danh sách, tên môi trường hoặc dữ liệu nghiệp vụ bắt buộc.
- [ ] Đã hiểu độ ưu tiên của `set_fact`, `include_vars` và `--extra-vars`, kể cả trường hợp dictionary ghi đè.
- [ ] Không mặc định `set_fact` lưu dữ liệu bền vững; nếu dùng `cacheable`, fact cache đã được thiết kế và kiểm tra.
- [ ] Các biến bí mật được bảo vệ bằng Vault/secret manager và không bị in trong `debug` hoặc log.
- [ ] Đã chạy thử từng môi trường với `ansible-playbook --syntax-check` và thực thi lab để kiểm tra cả những file được nạp động.
- [ ] Trước khi dùng dữ liệu để thay đổi hệ thống, đã giới hạn host, kiểm tra module hỗ trợ `--check --diff` và xác minh trạng thái sau áp dụng.

**Ghi nhớ:** `ansible.builtin.include_vars` quyết định **dữ liệu được nạp từ đâu và khi nào**, còn `ansible.builtin.set_fact` quyết định **giá trị mới được tính và gắn với host như thế nào**. Khi kết hợp chúng với inventory, Jinja2, roles, collections và Vault một cách có cấu trúc, bạn có thể dùng cùng một playbook cho nhiều máy và môi trường mà vẫn kiểm soát được nguồn dữ liệu, quyền truy cập và kết quả cấu hình.

