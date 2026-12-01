# Khai báo biến trong play, task và tệp biến

## Mục tiêu bài học

Ansible giúp tự động hóa cấu hình hạ tầng cho nhiều máy bằng inventory, playbook, module và Jinja2. Trong thực tế, cùng một playbook có thể triển khai ứng dụng ở môi trường `dev`, `staging` và `production`; máy web và máy cơ sở dữ liệu lại có cổng, gói phần mềm, đường dẫn và quyền kết nối khác nhau. **Biến (variables)** cho phép tách những giá trị thay đổi đó khỏi logic của tác vụ, để playbook dễ đọc và có thể tái sử dụng.

Bài học thuộc chương **Biến**, tập trung vào cách **khai báo biến trong play, trong task và trong tệp YAML riêng**. Những cơ chế liên quan như inventory vars, `include_vars`, `register`, `set_fact` và `--extra-vars` được giới thiệu để bạn biết chọn nơi đặt biến phù hợp, tránh trùng tên và dự đoán giá trị thực tế khi Ansible thực thi.

Hoàn thành bài học, bạn có thể:

- Viết đúng `vars:` ở cấp play và task, dùng Jinja2 để tham chiếu giá trị.
- Tách biến sang `vars_files:` và tổ chức `group_vars/`, `host_vars/` theo môi trường hoặc host.
- Dùng các kiểu dữ liệu YAML cơ bản, danh sách và dictionary đúng mục đích.
- Phân biệt biến chỉ có hiệu lực trong một task với biến gắn vào host và các biến truyền từ dòng lệnh.
- Kiểm tra dữ liệu trước khi cấu hình nhiều máy, xử lý trường hợp biến bị thiếu hoặc ghi đè ngoài dự kiến.

## 1. Biến xuất hiện ở đâu trong một playbook?

Trong Ansible, **biến là dữ liệu được đặt tên** mà playbook, template hoặc module có thể sử dụng. Ví dụ một nhóm máy ứng dụng cần cùng cấu hình `app_name` nhưng cổng lắng nghe khác nhau theo môi trường.

Sơ đồ khái niệm:

```text
Inventory / group_vars / host_vars
                 │
        ┌────────┴─────────┐
        │                  │
  vars_files và vars   Biến điều khiển
      của play          từ --extra-vars
        │                  │
        └────────┬─────────┘
                 │
          Ansible xác định
       giá trị có hiệu lực
                 │
        ┌────────┴────────┐
        │                 │
  task vars (nếu có)   Jinja2 / module
        │                 │
        └────────┬────────┘
                 │
    Tác vụ sử dụng giá trị
    trên host được chọn
```

Sơ đồ mô tả các nguồn và bước sử dụng biến; đây **không phải thứ tự ưu tiên đầy đủ** của Ansible. Thứ tự cụ thể phụ thuộc vị trí khai báo, loại biến và quy tắc precedence.

| Nơi khai báo | Cú pháp | Phạm vi thường gặp | Khi nên dùng |
| --- | --- | --- | --- |
| Play | `vars:` ở cùng cấp với `hosts:`, `tasks:` | Các task trong play | Giá trị dùng chung cho một lượt triển khai |
| Task | `vars:` nằm trong một task | Task đó | Giá trị tạm thời hoặc cấu hình riêng cho một tác vụ |
| Tệp biến của play | `vars_files:` | Play nạp tệp | Tách cấu hình dài khỏi playbook |
| Inventory | Biến trên host hoặc group | Host/group | Giá trị riêng theo máy hoặc loại máy |
| `group_vars/`, `host_vars/` | Tệp YAML cạnh inventory/playbook | Nhóm hoặc host tương ứng | Cấu hình nhiều môi trường, nhiều máy |
| `include_vars` | Task nạp tệp YAML trong lúc chạy | Biến gắn với host hiện tại | Nạp có điều kiện hoặc theo ngữ cảnh |
| `set_fact`, `register` | Kết quả của task | Host ở thời điểm thực thi | Giá trị tính toán hoặc dữ liệu trả về |
| CLI extra vars | `-e` / `--extra-vars` | Lượt chạy playbook | Tham số đầu vào chủ động ghi đè các nguồn khác |

**Phân biệt từ đầu:** `vars:` lưu dữ liệu, còn `tasks:` chứa các bước thực thi. Biến `ansible_user` hoặc `ansible_connection` có thể điều khiển cách kết nối; chúng vẫn là **biến** và tham gia quy tắc ưu tiên biến, dù tên gọi liên quan trực tiếp tới hành vi của Ansible.

## 2. Khai báo biến ở cấp play bằng `vars:`

Một play mô tả nhóm host mục tiêu và các task chạy trên nhóm đó. Khối `vars:` đặt ở **cấp play**, ngang hàng với `hosts:` và `tasks:`; mỗi biến khai báo dưới dạng cặp `tên: giá trị`.

Ví dụ tệp `01-play-vars.yml` chạy an toàn trên máy điều khiển:

```yaml
---
- name: Thử biến ở cấp play
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    app_name: order-api
    app_port: 8080
    deployment_env: staging
    service_enabled: true

  tasks:
    - name: Hiển thị cấu hình dùng chung
      ansible.builtin.debug:
        msg: >-
          {{ app_name }} chạy ở môi trường {{ deployment_env }}
          trên cổng {{ app_port }},
          enabled={{ service_enabled }}

    - name: Kiểm tra kiểu và giá trị cấu hình
      ansible.builtin.assert:
        that:
          - app_port | int > 0
          - service_enabled | bool
        fail_msg: Cấu hình play không hợp lệ
```

Chạy trên control node đã cài Ansible:

```bash
ansible-playbook 01-play-vars.yml --syntax-check
ansible-playbook 01-play-vars.yml
```

Bạn không cần máy chủ SSH vì play chọn `localhost` và kết nối local. Module `ansible.builtin.debug` và `ansible.builtin.assert` giúp kiểm tra biến mà không cần thay đổi cấu hình hệ thống.

Từ ví dụ trên:

- `app_name`, `app_port`, `deployment_env` và `service_enabled` có thể được tham chiếu bởi **cả hai task** của play.
- Giá trị `8080` được YAML đọc là số nguyên; `true` là boolean, khác với chuỗi ký tự `"true"`.
- Nếu một play khác nằm trong cùng tệp, các biến chỉ định nghĩa dưới `vars:` của play đầu **không tự động trở thành biến của play sau**.

### Tham chiếu bằng Jinja2

Ansible dùng biểu thức Jinja2 để chèn và biến đổi giá trị:

```yaml
vars:
  app_name: order-api
  deployment_env: staging

tasks:
  - name: In tên dịch vụ
    ansible.builtin.debug:
      msg: "{{ app_name }}-{{ deployment_env }}"
```

Kết quả hiển thị là `order-api-staging`. Khi một giá trị YAML **bắt đầu bằng** biểu thức `{{ ... }}`, nên đặt toàn bộ giá trị trong dấu nháy kép để YAML có thể parse hợp lệ, như `msg: "{{ app_name }}"`.

Trong trường `msg` và cấu hình template, Jinja2 xử lý biến tại thời điểm task cần sử dụng; không cần lặp cấu hình theo từng máy nếu mỗi máy đã có giá trị hostvars tương ứng.

## 3. Khai báo biến chỉ cho một task

Một biến được đặt dưới `vars:` của **task** có hiệu lực trong ngữ cảnh thực thi của task đó, và có thể ghi đè giá trị cùng tên ở play trong chính task này.

Ví dụ `02-task-vars.yml`:

```yaml
---
- name: So sánh play vars và task vars
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    release_channel: stable
    app_port: 8080

  tasks:
    - name: Giá trị trước khi ghi đè
      ansible.builtin.debug:
        msg: "channel={{ release_channel }}, port={{ app_port }}"

    - name: Chỉ task này chọn kênh canary
      ansible.builtin.debug:
        msg: "channel={{ release_channel }}, port={{ app_port }}"
      vars:
        release_channel: canary
        app_port: 9090

    - name: Giá trị sau task canary
      ansible.builtin.debug:
        msg: "channel={{ release_channel }}, port={{ app_port }}"
```

Chạy:

```bash
ansible-playbook 02-task-vars.yml
```

Kết quả dự kiến theo thứ tự:

| Task | `release_channel` | `app_port` |
| --- | --- | --- |
| Trước khi ghi đè | `stable` | `8080` |
| Task có `vars:` riêng | `canary` | `9090` |
| Sau task có `vars:` riêng | `stable` | `8080` |

Đây là ví dụ về **phạm vi**. Task vars thích hợp khi một task cần cấu hình khác, hoặc khi cấu hình có ý nghĩa cục bộ và không nên ảnh hưởng các tác vụ khác.

Có thể gắn `vars:` vào một `block:` để nhiều task trong block dùng chung giá trị. Khi tách logic thành nhiều task có cùng dữ liệu, một block hoặc biến cấp play thường dễ đọc hơn việc sao chép cùng giá trị nhiều lần.

**Lưu ý về ưu tiên:** task vars thường có ưu tiên cao hơn play vars, nhưng không phải nguồn cao nhất. Ví dụ biến truyền qua `-e` có thể ghi đè cả hai; giá trị do `set_fact` hoặc `include_vars` tạo ra cũng có các quy tắc precedence riêng.

## 4. Tách biến khỏi playbook bằng `vars_files:`

Khi một play dùng nhiều biến cấu hình, giữ tất cả dưới `vars:` làm tệp playbook dài và khó tái sử dụng. `vars_files:` cho phép khai báo danh sách **tệp YAML chứa biến** cần nạp cho play.

Giả sử cấu trúc dự án:

```text
ansible-lab/
├── deploy.yml
└── vars/
    ├── common.yml
    └── staging.yml
```

Nội dung `vars/common.yml`:

```yaml
---
app_name: order-api
app_user: appsvc
config_dir: /etc/order-api
health_path: /health
```

Nội dung `vars/staging.yml`:

```yaml
---
deployment_env: staging
app_port: 8080
log_level: info
```

Nội dung `deploy.yml`:

```yaml
---
- name: Nạp biến từ tệp YAML
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars_files:
    - vars/common.yml
    - vars/staging.yml

  tasks:
    - name: Xem cấu hình sau khi nạp
      ansible.builtin.debug:
        msg:
          - "App: {{ app_name }}"
          - "Environment: {{ deployment_env }}"
          - "Port: {{ app_port }}"
          - "Config: {{ config_dir }}/app.yml"
```

Chạy từ thư mục `ansible-lab/`:

```bash
ansible-playbook deploy.yml --syntax-check
ansible-playbook deploy.yml
```

Tệp dùng với `vars_files` nên chứa **mapping** tên biến → giá trị (không phải danh sách task). Các đường dẫn tương đối trong ví dụ được Ansible xử lý trong ngữ cảnh playbook, giúp mã nguồn có thể được mang sang môi trường CI cùng cấu trúc thư mục.

Khi có nhiều tệp, hãy hạn chế khai báo trùng key. Nếu hai tệp trong `vars_files` định nghĩa cùng biến, thứ tự và quy tắc nạp có thể quyết định giá trị được chọn; code review sẽ dễ hơn nếu một biến có **một nơi định nghĩa có chủ đích**.

### `vars:` khác `vars_files:` ở điểm nào?

| `vars:` | `vars_files:` |
| --- | --- |
| Định nghĩa trực tiếp một mapping trong play | Liệt kê đường dẫn tới các tệp mapping |
| Tốt cho một số ít giá trị gắn chặt với play | Tốt cho cấu hình dài hoặc bộ biến theo môi trường |
| Dễ thấy giá trị ngay bên task | Dễ chia sẻ bộ cấu hình giữa nhiều play |
| Khi trùng tên với vars_files, thường ưu tiên thấp hơn vars_files | Có mức ưu tiên riêng, không đơn giản chỉ theo thứ tự dòng xuất hiện trong YAML |

Trong thứ tự precedence mặc định được tài liệu Ansible mô tả, **play vars_files** cao hơn **play vars**. Vì vậy, đừng kỳ vọng đặt `vars: app_port: 9090` trong play sẽ ghi đè `app_port: 8080` của tệp đã được liệt kê ở `vars_files:`. Nếu cố ý cần giá trị khác, hãy chọn nguồn thích hợp và kiểm tra kết quả thật.

## 5. Cấu trúc dữ liệu YAML trong biến

Một giá trị biến có thể là chuỗi, số, boolean, danh sách hoặc dictionary. Dùng cấu trúc đúng giúp Jinja2 truy cập trường rõ ràng và dễ bổ sung biến theo thời gian.

Ví dụ:

```yaml
---
app_name: order-api
app_port: 8080
service_enabled: true
retry_count: 3

allowed_ports:
  - 8080
  - 8443

app:
  name: order-api
  port: 8080
  runtime:
    user: appsvc
    group: appsvc

environment:
  name: staging
  logging:
    level: info
```

Khi sử dụng:

```yaml
tasks:
  - name: Đọc các giá trị có cấu trúc
    ansible.builtin.debug:
      msg:
        - "Application: {{ app.name }}"
        - "Port: {{ app.port }}"
        - "Run as: {{ app.runtime.user }}"
        - "First allowed port: {{ allowed_ports[0] }}"
        - "Log level: {{ environment['logging']['level'] }}"
```

Chỉ ví dụ *khối tasks* ở trên cần đặt dưới một play phù hợp có nạp các biến. Với dictionary, có thể dùng `app.name`, nhưng cú pháp ngoặc vuông như `app['name']` an toàn hơn khi key trùng tên thuộc tính hoặc method của Python, chẳng hạn `items` hay `keys`.

**Kiểu dữ liệu cần chú ý:**

- Chuỗi chứa dấu `:` kết hợp khoảng trắng hoặc ký tự YAML đặc biệt nên đặt trong dấu nháy.
- Giá trị `true`/`false` không có nháy thường được YAML parse thành boolean; `"true"` và `"false"` là chuỗi.
- Cổng, số lần thử lại hay giới hạn worker nên giữ dạng số thay vì chuỗi nếu module mong đợi integer.
- Nếu muốn giá trị null, sử dụng `null` theo cú pháp YAML. Đừng nhầm `null` với chuỗi `"null"`.
- Tên biến nên dễ đọc, thống nhất, ví dụ `app_port`, `app_user`; tránh dùng tên bắt đầu bằng ký tự không hợp lệ hoặc tên biến đặc biệt của Ansible.

Các module có thể chuyển kiểu giá trị khi nhận tham số, nhưng không nên phụ thuộc vào chuyển kiểu ngầm. Khi tính toán trong Jinja2, dùng filter có chủ đích như `| int`, `| bool` hoặc `| default(...)`.

## 6. Cấu hình theo nhóm máy bằng `group_vars` và `host_vars`

Trường hợp có nhiều máy và môi trường, đặt mọi biến trong `vars_files` cho từng play có thể khiến thông tin riêng từng host bị trộn vào logic triển khai. Ansible hỗ trợ các thư mục đặc biệt:

- `group_vars/`: biến dành cho nhóm trong inventory, ví dụ `web`, `database`, `staging`.
- `host_vars/`: biến dành cho host cụ thể, ví dụ `web01`.
- `group_vars/all.yml`: biến chung cho mọi host khi được loader tìm thấy theo đường dẫn quy định.

Một cấu trúc minh họa:

```text
ansible-lab/
├── inventory.ini
├── site.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
└── host_vars/
    └── web01.yml
```

Tệp `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

Tệp `group_vars/all.yml`:

```yaml
---
deployment_env: staging
app_name: order-api
```

Tệp `group_vars/web.yml`:

```yaml
---
app_port: 8080
app_user: appsvc
```

Tệp `host_vars/web01.yml`:

```yaml
---
app_port: 8081
```

Với cấu trúc này, `web01` có `app_port: 8081`, còn `web02` có `app_port: 8080` trong trường hợp không có nguồn biến ưu tiên cao hơn. Cả hai có `app_name: order-api` và `deployment_env: staging`.

Lệnh kiểm tra inventory:

```bash
ansible-inventory -i inventory.ini --host web01
ansible-inventory -i inventory.ini --host web02
ansible-inventory -i inventory.ini --graph
```

Các lệnh trên chỉ đọc dữ liệu inventory và các biến host/group đã được nạp; **chúng không thể hiện mọi biến khai báo ở play hoặc task**, vì playbook chưa được thực thi. Lệnh này hữu ích để phát hiện sai chính tả tên group, host và kiểm tra giá trị hostvars trước khi chạy.

Các thư mục `group_vars` và `host_vars` có thể được nạp tương đối so với **inventory source** hoặc thư mục playbook theo quy tắc loader; hãy chuẩn hóa layout trong nhóm và CI. Khi một host thuộc nhiều group cùng khai báo một biến, quy tắc ưu tiên group, parent/child và cơ chế hợp nhất quyết định giá trị. Nên tránh những xung đột như vậy nếu không có lý do rõ ràng.

## 7. Nạp biến khi đang chạy bằng `ansible.builtin.include_vars`

`vars_files` khai báo ở cấp play. Nếu cần nạp một tệp **trong một task**, chẳng hạn chọn cấu hình theo môi trường hoặc kiểm tra điều kiện trước khi nạp, có thể dùng module/action `ansible.builtin.include_vars`.

Ví dụ, `vars/region-apac.yml`:

```yaml
---
region_code: ap-southeast-1
ntp_server: time.example.net
```

Task:

```yaml
tasks:
  - name: Nạp cấu hình APAC vào namespace riêng
    ansible.builtin.include_vars:
      file: vars/region-apac.yml
      name: region_config

  - name: Hiển thị cấu hình đã nạp
    ansible.builtin.debug:
      msg: >-
        Region={{ region_config.region_code }},
        NTP={{ region_config.ntp_server }}
```

Sử dụng `name: region_config` khiến các key của tệp được đặt trong một dictionary, giúp tránh đè biến toàn cục như `ntp_server`. Nếu bỏ `name`, các key sẽ được nạp trực tiếp thành biến cho host trong ngữ cảnh Ansible.

Ví dụ này có thể đặt trong play `hosts: localhost`, `connection: local`, `gather_facts: false` để tự kiểm tra mà không cần máy từ xa.

**Phân biệt thêm hai cơ chế liên quan:**

| Cơ chế | Khi tạo giá trị | Phạm vi/đặc điểm |
| --- | --- | --- |
| `vars_files` | Play nạp tệp biến | Dữ liệu áp dụng trong play |
| `include_vars` | Task chạy và nạp tệp | Biến gắn với host; có thể dùng cho các task/play sau trong cùng lượt chạy |
| `register` | Task nhận kết quả thực thi | Biến kết quả gắn với host, thường gồm `stdout`, `rc`, `changed`, ... tùy module |
| `set_fact` | Task tính hoặc gán giá trị | Tạo biến gắn với host; có precedence cao trong lượt chạy và có cơ chế cache riêng |

`set_fact` phù hợp với kết quả được tính trong quá trình chạy. Nó không thay thế việc lưu **cấu hình nguồn có thể review** trong YAML. Đừng dùng `set_fact` để làm cho hệ thống phụ thuộc vào một chuỗi tác vụ ngầm định khó theo dõi.

## 8. Phạm vi và mức ưu tiên khi biến bị trùng tên

Ansible không đơn giản chọn giá trị xuất hiện cuối cùng trong toàn dự án. Nguồn biến có **độ ưu tiên (variable precedence)**; một giá trị cùng tên ở nguồn ưu tiên cao có thể ghi đè giá trị ở nguồn thấp hơn.

Đối với các vị trí học trong bài, sơ đồ rút gọn sau hữu ích để đọc, từ *ưu tiên thấp hơn* tới *cao hơn* trong cấu hình mặc định:

```text
Inventory group_vars
      ↓
Inventory host_vars
      ↓
Play vars
      ↓
Play vars_files
      ↓
Task vars
      ↓
include_vars / set_fact (quy tắc riêng)
      ↓
CLI extra vars (-e)
```

Đây là **sơ đồ rút gọn**, không phải bảng precedence đầy đủ: Ansible còn role defaults, role vars, play vars_prompt, block vars, các biến cached facts, include parameters và nhiều nguồn khác. Vị trí giữa `include_vars`, `set_fact`, `register` và role parameters phải tra tài liệu khi có xung đột thật.

Ví dụ, nếu inventory host `web01` định nghĩa `app_port: 8081` và play lại có `vars: app_port: 9000`, giá trị play vars thường thắng host vars. Nếu trong cùng play có thêm `vars_files` khai báo `app_port: 9100`, nguồn `vars_files` sẽ thắng play vars trong thứ tự mặc định. Nếu một task có `vars: app_port: 9200`, task đó sẽ thấy `9200` trừ khi còn nguồn ưu tiên cao hơn.

### Dùng `--extra-vars` để truyền tham số lúc chạy

Ansible hỗ trợ `-e`/`--extra-vars` để người chạy cung cấp biến mới hoặc chủ động ghi đè cấu hình:

```bash
# Giá trị key=value dạng CLI được hiểu như chuỗi
ansible-playbook 01-play-vars.yml -e "deployment_env=dev"

# Khi cần kiểu số và boolean, dùng JSON object
ansible-playbook 01-play-vars.yml -e '{"app_port": 9090, "service_enabled": false}'
```

**Chú ý:** `-e key=value` thường cho giá trị kiểu **string**; với số, boolean hoặc cấu trúc lồng nhau, dùng cú pháp JSON/YAML hoặc tệp biến để giữ kiểu dữ liệu rõ ràng. Ví dụ `-e @overrides.yml` yêu cầu có tệp riêng chứa mapping biến.

Do `-e` có ưu tiên rất cao, nó thích hợp cho tham số do pipeline kiểm soát, nhưng cũng có thể ghi đè ngoài ý muốn cấu hình được review. Không dùng nó để đưa mật khẩu vào lệnh chạy dễ bị ghi lịch sử hoặc xuất hiện trong log. Các biến chứa bí mật phải được quản lý với Ansible Vault hoặc secret manager phù hợp.

### Phạm vi và vòng đời khác nhau

| Loại biến | Có hiệu lực ở đâu? | Có mặc nhiên tồn tại ở play khác? |
| --- | --- | --- |
| Play vars / task vars | Play hoặc task khai báo chúng | Không |
| Vars từ inventory | Host/group được nạp | Có, khi host được sử dụng trong cùng lượt chạy |
| `include_vars`, `set_fact`, `register` | Host gắn với task thực thi | Thường có, trong cùng lượt chạy, sau khi task tạo giá trị |
| `--extra-vars` | Lượt chạy playbook | Có, trong phạm vi lượt chạy |

Những giá trị tạo trong task chỉ có sau khi task chạy trên host tương ứng; nếu một task bị `when` bỏ qua, hoặc kết quả không được tạo vì lỗi, truy cập biến có thể cần xử lý thiếu giá trị. Không suy rằng biến `register` luôn có cùng các trường khi task thành công, thất bại hoặc bị bỏ qua.

## 9. Kiểm tra biến an toàn với Jinja2 và task assert

Biến đầu vào do inventory, người vận hành hoặc CI cung cấp cần được kiểm tra trước khi Ansible thay đổi cấu hình. Ví dụ:

```yaml
---
- name: Kiểm tra biến cấu hình ứng dụng
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    app_name: order-api
    app_port: 8080
    deployment_env: staging
    allowed_environments:
      - dev
      - staging
      - production

  tasks:
    - name: Xác nhận biến đầy đủ và hợp lệ
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_name | length > 0
          - app_port | int >= 1
          - app_port | int <= 65535
          - deployment_env in allowed_environments

    - name: In cấu hình không chứa bí mật
      ansible.builtin.debug:
        msg: >-
          {{ app_name }} ở {{ deployment_env }}
          sẽ lắng nghe tại cổng {{ app_port }}

    - name: Dùng giá trị mặc định khi thiếu biến tùy chọn
      ansible.builtin.debug:
        msg: "{{ log_level | default('info') }}"
```

Lưu thành `validate.yml` và chạy:

```bash
ansible-playbook validate.yml --syntax-check
ansible-playbook validate.yml
```

Task `assert` sẽ thất bại sớm nếu cấu hình không đáp ứng điều kiện. Với `-e '{"app_port": 70000}'`, điều kiện giới hạn cổng bị vi phạm; đó là lỗi đầu vào cần sửa trước khi triển khai. Filter `default('info')` cung cấp giá trị khi `log_level` chưa được định nghĩa; nếu biến có giá trị rỗng hoặc false, hành vi có thể khác, nên kiểm tra rõ yêu cầu nghiệp vụ.

Không in dữ liệu nhạy cảm bằng `debug`. Khi một task dùng mật khẩu, token hoặc thông tin bí mật, hãy bảo vệ dữ liệu nguồn và cân nhắc `no_log: true` cho task phù hợp. `no_log` giảm nguy cơ lộ trong log Ansible, nhưng không tự mã hóa bí mật lưu trong tệp.

## 10. Thực hành tổng hợp: dùng một playbook cho nhiều môi trường

**Tình huống:** nhóm vận hành triển khai một ứng dụng lên cụm Linux. Mỗi môi trường có cổng, log level và nhóm host khác nhau; cấu trúc playbook nên được tái sử dụng mà không sao chép nguyên task.

Bố trí đề xuất:

```text
ansible-project/
├── inventory/
│   ├── staging.ini
│   └── production.ini
├── group_vars/
│   └── all.yml
├── vars/
│   ├── staging.yml
│   └── production.yml
└── site.yml
```

Ví dụ tệp `vars/staging.yml`:

```yaml
---
deployment_env: staging
app_port: 8080
log_level: debug
```

Ví dụ tệp `vars/production.yml`:

```yaml
---
deployment_env: production
app_port: 8088
log_level: warning
```

Tạo hai inventory minh họa. Tệp `inventory/staging.ini`:

```ini
[app]
staging-web01 ansible_host=192.0.2.11 ansible_user=deploy
```

Tệp `inventory/production.ini`:

```ini
[app]
prod-web01 ansible_host=192.0.2.21 ansible_user=deploy
```

Hai địa chỉ `192.0.2.x` thuộc dải IP dành cho tài liệu, chỉ để minh họa. Các task `assert` và `debug` trong ví dụ bên dưới không cần mở SSH hoặc thay đổi host. Để bổ sung module cấu hình thật, bạn phải thay chúng bằng địa chỉ máy được phép quản lý và xác nhận quyền kết nối.

Tệp `site.yml` dưới đây minh họa nạp biến theo một giá trị đầu vào đã được chỉ định trước:

```yaml
---
- name: Kiểm tra cấu hình theo môi trường
  hosts: all
  gather_facts: false

  vars:
    target_env: staging

  vars_files:
    - "vars/{{ target_env }}.yml"

  tasks:
    - name: Xác nhận môi trường hợp lệ
      ansible.builtin.assert:
        that:
          - deployment_env == target_env
          - app_port | int >= 1
          - app_port | int <= 65535

    - name: In cấu hình sẽ áp dụng
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          Environment={{ deployment_env }},
          Port={{ app_port }},
          Log={{ log_level }}
```

Với tệp inventory chỉ định danh sách host và nhóm, có thể kiểm tra trước:

```bash
ansible-inventory -i inventory/staging.ini --graph
ansible-playbook -i inventory/staging.ini site.yml --syntax-check
ansible-playbook -i inventory/staging.ini site.yml --list-hosts

# Lượt thử production: người vận hành phải chọn đúng inventory
ansible-playbook -i inventory/production.ini site.yml -e "target_env=production" --list-hosts
```

**Không tự động chạy thay đổi production chỉ vì biến `target_env` mang giá trị `production`.** Tên môi trường trong biến không ràng buộc máy nào được chọn; **inventory và host pattern** mới quyết định tập host. Cần kiểm tra cả hai để tránh chạy cấu hình production trên host staging hoặc ngược lại.

Tệp `site.yml` chỉ thực hiện kiểm tra và in dữ liệu, chưa chỉnh sửa máy đích. Trong playbook triển khai thật, những task thay đổi cấu hình nên dùng module phù hợp như `ansible.builtin.template`, `ansible.builtin.package`, `ansible.builtin.service`; đánh giá `--check --diff` ở nơi module hỗ trợ và giới hạn phạm vi với `--limit` trước khi mở rộng.

**Bài tập tự kiểm tra:**

1. Sửa `02-task-vars.yml` để chỉ task thứ hai dùng `app_port: 7070`. Quan sát task thứ ba có tiếp tục thấy giá trị play hay không.
2. Đưa `app_name` và `app_port` ra hai tệp dưới `vars/`, nạp bằng `vars_files` và chứng minh giá trị được đọc đúng.
3. Tạo `group_vars/web.yml` và `host_vars/web01.yml`, kiểm tra `ansible-inventory --host web01` và `--host web02`.
4. Truyền `-e '{"app_port": 9091}'` vào bài kiểm tra và giải thích vì sao giá trị này có thể ghi đè play/task vars.
5. Giải thích rủi ro nếu một biến tên `app_port` xuất hiện ở cả play, `vars_files`, `group_vars` và extra vars mà không có quy ước.
6. Khi làm việc với token API hoặc mật khẩu kết nối, đề xuất cách lưu trữ bằng Vault/secret manager và cách tránh để lộ dữ liệu khi debug.

**Tiêu chí hoàn thành:** bạn khai báo đúng biến ở play/task, dùng tệp biến có cấu trúc, giải thích được phạm vi và ưu tiên cơ bản, sử dụng Jinja2 an toàn, đồng thời kiểm chứng biến và danh sách host trước khi chạy playbook trên nhiều máy.

## 11. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra / cách xử lý |
| --- | --- | --- |
| `'app_name' is undefined` | Sai tên biến, tệp chưa nạp, task trước chưa tạo biến | Xác nhận tên key và phạm vi; dùng `is defined` trước khi truy cập nếu biến có thể vắng |
| Không tìm được tệp trong `vars_files` | Sai đường dẫn hoặc tệp không nằm trong thư mục dự kiến | Kiểm tra đường dẫn tương đối với playbook và chính tả; giữ cấu trúc thư mục nhất quán |
| Biến task được in ở task sau nhưng có giá trị play | `vars:` ở task chỉ áp dụng cho task đó | Chuyển giá trị lên play hoặc dùng cơ chế host-scoped có chủ đích |
| Giá trị bị ghi đè ngoài dự kiến | Trùng key trong `group_vars`, `host_vars`, `vars_files`, `-e` | Xem đầy đủ nguồn và precedence; giảm số nơi định nghĩa một biến |
| `8080` và `"8080"` gây kết quả khác nhau | Kiểu số và chuỗi khác nhau | Dùng YAML đúng kiểu, kiểm tra bằng `type_debug` và filter `int` khi tính toán |
| YAML parse error quanh `{{ var }}` | Biểu thức Jinja2 ở đầu giá trị không được quote | Dùng `msg: "{{ var }}"` thay vì `msg: {{ var }}` |
| Tệp YAML chứa danh sách task trong `vars_files` | Tệp biến phải là mapping tên → giá trị | Tách task ra playbook hoặc role task file |
| `ansible-inventory --host` không thấy play vars | Lệnh này kiểm tra inventory, không chạy playbook | Dùng `debug`/`assert` trong playbook để xác minh play vars |
| Debug in mật khẩu hoặc token | Log và cấu hình có chứa secret | Không in secret, dùng Vault/secret manager và `no_log: true` cho task thích hợp |
| Chạy đúng biến môi trường nhưng sai máy đích | Host pattern hoặc inventory không khớp với môi trường | Kiểm tra `--list-hosts`, `--limit`, inventory và kết quả hợp nhất trước khi chạy |

Khi có xung đột khó phân tích, hãy bắt đầu từ một biến, một host và một play. Kiểm tra dữ liệu inventory trước, rồi in **những giá trị không nhạy cảm** ngay trong ngữ cảnh task đang sử dụng biến. Cách này làm rõ nơi dữ liệu được nạp và có hiệu lực mà không cần đoán theo thứ tự dòng của YAML.

## Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): khai báo, phạm vi, cấu trúc và thứ tự ưu tiên của biến.
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): mối quan hệ giữa cấu hình, tùy chọn CLI, keyword và variables.
- [Ansible — Organizing host and group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): nạp biến từ inventory, `group_vars` và `host_vars`.
- [Ansible — include_vars module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_vars_module.html): nạp biến động từ tệp và đặt namespace.
- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html): biểu thức và filter trong template.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): mã hóa dữ liệu nhạy cảm trong dự án.
