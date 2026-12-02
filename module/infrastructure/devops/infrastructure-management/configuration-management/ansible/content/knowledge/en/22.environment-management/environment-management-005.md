# Kiểm tra ma trận giá trị hiệu lực trước khi chạy

Trong quản lý cấu hình hạ tầng bằng Ansible, cùng một playbook hoặc role có thể triển khai trên **dev**, **staging** và **production**, nhưng các giá trị biến thực sự mà task sử dụng không nhất thiết giống giá trị ở file người vận hành vừa sửa. Một biến có thể được khai báo trong inventory, kế thừa từ nhóm host, ghi đè trong host_vars, đặt lại ở play, role hoặc extra vars. Nếu không kiểm tra trước, ứng dụng production có thể nhận nhầm địa chỉ database dev, cổng dịch vụ không mong muốn hoặc chế độ debug quá chi tiết.

**Ma trận giá trị hiệu lực** (*effective values matrix*) là bảng so sánh giá trị cuối cùng của các biến quan trọng trên **từng host thuộc từng môi trường** với một baseline đã được phê duyệt. Bài học thuộc chương **Quản lý môi trường** của module Ansible, gắn kỹ năng này với inventory, playbook, biến Jinja2, roles, collections, Vault và kiểm tra thay đổi trước khi vận hành nhiều máy.

Mục tiêu sau bài học: biết xác định giá trị hiệu lực và nguồn ghi đè, tổ chức baseline theo môi trường, dùng **ansible-inventory** quan sát biến được hợp nhất, dùng **ansible.builtin.assert** chặn sai cấu hình ngay trước deployment, và tránh làm lộ secrets trong quá trình kiểm tra.

## 1. Giá trị hiệu lực khác giá trị khai báo ở một file

**Giá trị hiệu lực** của một biến là giá trị Ansible thực sự nhìn thấy khi một task đánh giá biến đó trên một host, sau khi đã xét các nguồn biến và thứ tự ưu tiên.

Ví dụ, nếu cùng một biến xuất hiện ở ba nguồn:

~~~yaml
# roles/web_app/defaults/main.yml
app_port: 8080
~~~

~~~yaml
# inventories/prod/group_vars/all.yml
app_port: 8443
~~~

~~~yaml
# inventories/prod/host_vars/app-prod-02.yml
app_port: 9443
~~~

Trong tình huống thông thường, host production không có override dùng 8443, còn host app-prod-02 dùng 9443. Tuy vậy, nếu playbook khai báo thêm biến cấp play hoặc pipeline truyền extra vars, task vẫn có thể thấy giá trị khác. Do đó đọc một file riêng lẻ không đủ để xác nhận trạng thái cuối.

Cần trả lời ba câu hỏi trước khi chạy: **host nào** chịu tác động, **biến nào** task thực sự sử dụng và **giá trị đó** có khớp chính sách môi trường không.

### Chọn biến đưa vào ma trận

| Biến | Mục đích | Điều kiện cần kiểm tra |
| --- | --- | --- |
| **app_environment** | Định danh dev/staging/prod | Phải đúng môi trường đang triển khai |
| **app_port** | Cổng ứng dụng | Là số nguyên 1–65535 và khớp baseline |
| **app_db_endpoint** | Địa chỉ database | Prod không trỏ sang tài nguyên dev |
| **app_tls_enabled** | Bật TLS | Đúng kiểu boolean và chính sách |
| **app_log_level** | Cấp độ log | Thuộc danh sách được chấp nhận |
| **app_deploy_batch** | Số host mỗi đợt | Số nguyên dương, phù hợp độ rủi ro |
| **vault_app_db_password** | Credential nhạy cảm | Chỉ kiểm tra tồn tại/khả dụng, không hiển thị plaintext |

Với secret, tuyệt đối không tạo một bảng so sánh chứa password/token thực. Có thể kiểm tra sự hiện diện và khả năng sử dụng bằng các task được che log hoặc kiểm tra hậu điều kiện của dịch vụ.

## 2. Ma trận kỳ vọng cho hai môi trường

Giả sử hạ tầng có hai máy dev và hai máy prod. Nhóm duyệt baseline sau:

| Environment | Host | Port | Log level | TLS | Batch |
| --- | --- | ---: | --- | --- | ---: |
| dev | app-dev-01 | 8081 | debug | false | 2 |
| dev | app-dev-02 | 8082 | debug | false | 2 |
| prod | app-prod-01 | 8443 | warn | true | 1 |
| prod | app-prod-02 | 8443 | info | true | 1 |

Đây là **giá trị giả định phục vụ bài học**, không phải chính sách bắt buộc với mọi hệ thống. Hai host trong cùng môi trường có thể khác nhau có chủ đích, chẳng hạn app-dev-02 thử cổng 8082. Sự khác biệt cần được ghi nhận rõ, không nên bị bỏ qua chỉ vì cùng thuộc nhóm dev.

Một bảng kiểm tra vận hành thực tế còn nên ghi **kiểu dữ liệu, nguồn ghi đè, người phê duyệt, trạng thái PASS/FAIL, phiên bản inventory/role và thời điểm kiểm tra**. Baseline phải được review độc lập; nếu sinh giá trị kỳ vọng từ chính giá trị đang kiểm tra thì một lỗi cấu hình có thể làm cả hai cột sai giống nhau.

## 3. Tạo inventory tách biệt theo môi trường

Dùng project minh họa:

~~~text
ansible-project/
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   ├── group_vars/
│   │   │   ├── all.yml
│   │   │   └── app.yml
│   │   └── host_vars/
│   │       └── app-dev-02.yml
│   └── prod/
│       ├── hosts.yml
│       ├── group_vars/
│       │   ├── all.yml
│       │   └── app.yml
│       └── host_vars/
│           └── app-prod-02.yml
└── verify-effective-vars.yml
~~~

### 3.1. Cấu hình dev

~~~yaml
# inventories/dev/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-dev-01:
          ansible_host: 192.0.2.11
        app-dev-02:
          ansible_host: 192.0.2.12
~~~

~~~yaml
# inventories/dev/group_vars/all.yml
---
app_environment: dev
app_port: 8080
app_log_level: debug
app_tls_enabled: false
app_db_endpoint: "dev-db.example.invalid"
~~~

~~~yaml
# inventories/dev/group_vars/app.yml
---
app_port: 8081
app_deploy_batch: 2
~~~

~~~yaml
# inventories/dev/host_vars/app-dev-02.yml
---
app_port: 8082
~~~

**Kết quả dự kiến:** app-dev-01 có cổng 8081 từ group_vars/app.yml, trong khi app-dev-02 có cổng 8082 do host_vars ghi đè. Cả hai nhận environment, log level, TLS và endpoint từ group_vars/all.yml.

### 3.2. Cấu hình prod

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 192.0.2.21
        app-prod-02:
          ansible_host: 192.0.2.22
~~~

~~~yaml
# inventories/prod/group_vars/all.yml
---
app_environment: prod
app_port: 8443
app_log_level: warn
app_tls_enabled: true
app_db_endpoint: "prod-db.example.invalid"
~~~

~~~yaml
# inventories/prod/group_vars/app.yml
---
app_deploy_batch: 1
~~~

~~~yaml
# inventories/prod/host_vars/app-prod-02.yml
---
app_log_level: info
~~~

Hai host prod đều dùng cổng 8443, bật TLS và trỏ về database prod, nhưng app-prod-02 ghi đè log level thành info. Dải 192.0.2.0/24 và miền example.invalid là dữ liệu dành cho tài liệu, không đại diện cho host hoặc database có thật.

Việc đặt các thư mục group_vars/host_vars cạnh inventory giúp Ansible nạp biến nhóm/host theo cơ chế thông thường của các plugin và vars plugin mặc định. Với cấu hình Ansible đặc biệt, cần xác minh chính nguồn biến thực tế đang được nạp.

## 4. Hiểu precedence trước khi tin vào kết quả

Đối với các nguồn đang dùng trong ví dụ, có thể ghi nhớ một sơ đồ ưu tiên đơn giản:

~~~text
Role defaults (dễ ghi đè)
       ↓
Inventory: group_vars/all
       ↓
Inventory: group_vars/app
       ↓
Inventory: host_vars/host
       ↓
Play vars, vars_files và các nguồn có ưu tiên cao hơn
       ↓
Task vars / biến được nạp động tùy ngữ cảnh
       ↓
Extra vars (-e: rất cao)
~~~

Sơ đồ trên chỉ minh họa **một phần** quy tắc Ansible; không phải danh sách precedence đầy đủ. Vai trò của role vars, block vars, include_vars, set_fact, registered vars và các plugin có thể làm thay đổi kết quả thực tế.

Các điểm cần chú ý:

- **Role defaults** thường ở mức thấp; nên đặt các đầu vào cho phép ghi đè ở đây.
- **Host vars** có thể ghi đè giá trị group vars tương ứng, như ví dụ app-dev-02.
- **Host thuộc nhiều nhóm:** khi nhiều nhóm cùng cấp đặt một biến, cần xét quy tắc hợp nhất, quan hệ cha/con và khi thích hợp là **ansible_group_priority** được xác định trong inventory.
- **Play vars và vars_files** thường ghi đè các giá trị từ inventory; chỉ xem inventory chưa thể thấy hết.
- **Extra vars** có độ ưu tiên rất cao và dễ gây lệch kỳ vọng nếu pipeline thêm tham số trong bước deploy.
- **Biến kết nối** như ansible_user, ansible_connection, ansible_become chịu ảnh hưởng của các quy tắc biến/cấu hình riêng; không nên mặc nhiên suy luận rằng tham số CLI luôn thắng mọi biến inventory.

Với các biến tác động đến production, nên dùng một bảng ghi rõ nơi nào **được phép ghi đè** và ai được phê duyệt. Tránh cùng một biến xuất hiện không có chủ đích ở nhiều nguồn với ưu tiên khó hiểu.

## 5. Quan sát snapshot inventory đã hợp nhất

Từ thư mục ansible-project, chạy:

~~~bash
# Xác nhận tên và cấu trúc nhóm
ansible-inventory -i inventories/dev/hosts.yml --graph
ansible-inventory -i inventories/prod/hosts.yml --graph

# Quan sát kết quả biến từ inventory cho từng host
ansible-inventory -i inventories/dev/hosts.yml --host app-dev-01 --yaml
ansible-inventory -i inventories/dev/hosts.yml --host app-dev-02 --yaml
ansible-inventory -i inventories/prod/hosts.yml --host app-prod-02 --yaml
~~~

Với dữ liệu mẫu, những trường trọng yếu trên app-dev-02 có ý nghĩa tương đương:

~~~yaml
ansible_host: 192.0.2.12
app_environment: dev
app_port: 8082
app_log_level: debug
app_tls_enabled: false
app_db_endpoint: dev-db.example.invalid
app_deploy_batch: 2
~~~

Phần trên là **đầu ra dự kiến**, chưa phải kết quả đã chạy trên máy thật.

Lệnh **ansible-inventory --host** thích hợp để kiểm tra cách các biến inventory và group_vars/host_vars được nạp, nhưng có giới hạn quan trọng: nó không chạy playbook, nên thường **không phản ánh play vars, role vars, include_vars hay set_fact chỉ xuất hiện trong quá trình chạy playbook**. Nó cũng không tự xác định giá trị có đúng baseline nghiệp vụ hay không.

Nếu inventory chứa secret, đầu ra các lệnh **--host** và **--list** có thể chứa thông tin nhạy cảm. Chỉ đọc tại môi trường tin cậy; không sao chép bản dump toàn bộ vào ticket, artifact hoặc log CI công khai.

## 6. Kiểm tra bằng playbook assert và baseline độc lập

Để xác thực, tạo file **verify-effective-vars.yml**. Playbook chứa bảng **expected_by_host** được review riêng, rồi dùng **ansible.builtin.assert** so sánh giá trị hiệu lực trên mỗi host.

Ví dụ này chỉ chạy **assert** và **debug**, tắt fact gathering, không triển khai tệp hay quản lý service. Do đó có thể thử với địa chỉ IP minh họa mà không cần kết nối SSH tới các host đó.

~~~yaml
# verify-effective-vars.yml
---
- name: Xác nhận giá trị hiệu lực của nhóm app
  hosts: app
  gather_facts: false

  vars:
    expected_by_host:
      app-dev-01:
        app_environment: dev
        app_port: 8081
        app_log_level: debug
        app_tls_enabled: false
        app_db_endpoint: "dev-db.example.invalid"
        app_deploy_batch: 2

      app-dev-02:
        app_environment: dev
        app_port: 8082
        app_log_level: debug
        app_tls_enabled: false
        app_db_endpoint: "dev-db.example.invalid"
        app_deploy_batch: 2

      app-prod-01:
        app_environment: prod
        app_port: 8443
        app_log_level: warn
        app_tls_enabled: true
        app_db_endpoint: "prod-db.example.invalid"
        app_deploy_batch: 1

      app-prod-02:
        app_environment: prod
        app_port: 8443
        app_log_level: info
        app_tls_enabled: true
        app_db_endpoint: "prod-db.example.invalid"
        app_deploy_batch: 1

  tasks:
    - name: Host có mặt trong baseline đã duyệt
      ansible.builtin.assert:
        that:
          - inventory_hostname in expected_by_host
        fail_msg: >-
          Host {{ inventory_hostname }} chưa có trong ma trận kỳ vọng.

    - name: Xác thực kiểu và miền giá trị
      ansible.builtin.assert:
        that:
          - app_environment in ['dev', 'prod']
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_tls_enabled is boolean
          - app_log_level in ['debug', 'info', 'warn', 'error']
          - app_deploy_batch is integer
          - app_deploy_batch >= 1
          - app_db_endpoint is string
          - app_db_endpoint | length > 0
        fail_msg: >-
          Một biến trên {{ inventory_hostname }} sai kiểu hoặc ngoài miền hợp lệ.

    - name: Đối chiếu giá trị hiệu lực với baseline theo host
      ansible.builtin.assert:
        that:
          - app_environment == expected_by_host[inventory_hostname].app_environment
          - app_port == expected_by_host[inventory_hostname].app_port
          - app_log_level == expected_by_host[inventory_hostname].app_log_level
          - app_tls_enabled == expected_by_host[inventory_hostname].app_tls_enabled
          - app_db_endpoint == expected_by_host[inventory_hostname].app_db_endpoint
          - app_deploy_batch == expected_by_host[inventory_hostname].app_deploy_batch
        fail_msg: >-
          Giá trị của {{ inventory_hostname }} không khớp ma trận đã phê duyệt.

    - name: Hiển thị tóm tắt các giá trị công khai
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          environment: "{{ app_environment }}"
          port: "{{ app_port }}"
          log_level: "{{ app_log_level }}"
          tls_enabled: "{{ app_tls_enabled }}"
          db_endpoint: "{{ app_db_endpoint }}"
          deploy_batch: "{{ app_deploy_batch }}"
~~~

Các phép kiểm tra được tách thành bước **phạm vi**, **kiểu/miền**, rồi **so sánh baseline**, để thông báo lỗi dễ diễn giải. Phần debug chỉ in dữ liệu ví dụ không nhạy cảm; khi áp dụng thật cần rà soát lại các trường có thể đưa vào log.

### Thực thi trên dev và prod

~~~bash
# Kiểm tra cú pháp và host mục tiêu của dev
ansible-playbook -i inventories/dev/hosts.yml verify-effective-vars.yml --syntax-check
ansible-playbook -i inventories/dev/hosts.yml verify-effective-vars.yml --list-hosts

# Chạy preflight dev
ansible-playbook -i inventories/dev/hosts.yml verify-effective-vars.yml

# Chạy preflight prod (inventory khác)
ansible-playbook -i inventories/prod/hosts.yml verify-effective-vars.yml
~~~

Nếu các file được tạo chính xác như ví dụ, mỗi host sẽ vượt qua các assert. Nếu có host chưa được phê duyệt trong baseline, giá trị sai kiểu hoặc vượt giới hạn, hoặc khác kỳ vọng, playbook sẽ trả trạng thái lỗi để pipeline có thể dừng bước deploy.

**Vì sao không thể chỉ dùng preflight độc lập?** File minh họa kiểm tra inventory và các biến trong chính play này. Nếu playbook triển khai thực tế lại nạp vars_files, role vars, include_vars hoặc set_fact, chúng có thể làm đổi biến sau khi preflight độc lập kết thúc. Với hệ thống thật, nên đặt cùng các assert **ngay trước các task có tác động**, hoặc bảo đảm preflight nạp đúng tập nguồn biến và version role/collection mà triển khai sẽ dùng.

## 7. Thử cố tình tạo sai lệch để xem preflight phát hiện

### 7.1. Ghi đè bằng extra vars

~~~bash
ansible-playbook -i inventories/dev/hosts.yml \
  verify-effective-vars.yml \
  --limit app-dev-01 \
  --extra-vars '{"app_port": 9999}'
~~~

Lệnh đưa vào số nguyên 9999 bằng cú pháp JSON, vì vậy kiểm tra kiểu có thể vẫn PASS nhưng phép đối chiếu kỳ vọng 8081 phải **FAIL**. Cách truyền **-e app_port=9999** dạng key=value thường tạo giá trị chuỗi; kiểm tra kiểu nguyên cũng có thể FAIL. Đây là lý do cần kiểm tra cả **kiểu** và **giá trị**.

Tất cả task trong ví dụ chỉ là assert/debug, nên việc thử sai lệch không sửa cấu hình host.

### 7.2. Ghi đè bằng host_vars

Chỉnh giá trị mẫu trong **inventories/prod/host_vars/app-prod-02.yml** thành:

~~~yaml
---
app_log_level: debug
~~~

Khi chạy preflight prod, app-prod-02 sẽ có log level khác baseline info, khiến assert đối chiếu thất bại. Nếu đổi log level là chủ đích, người chịu trách nhiệm phải review và sửa baseline; nếu là nhầm lẫn, khôi phục inventory. Không nên tự động sửa baseline theo giá trị actual chỉ để chuyển FAIL thành PASS.

### 7.3. Ghi đè trong play hoặc role

Giả sử playbook triển khai có:

~~~yaml
- name: Deploy ứng dụng
  hosts: app
  vars:
    app_port: 9000
  roles:
    - web_app
~~~

Ngay cả khi **ansible-inventory --host app-prod-01** hiển thị 8443, các task trong play có thể thấy 9000. Khi role còn tạo biến tính toán qua Jinja2 hoặc set_fact, giá trị thực được sử dụng có thể thay đổi nữa.

Hướng xử lý là đặt bước xác thực gần **vị trí dùng biến** (trước task template, service hoặc deployment), dùng cùng tập biến và ngữ cảnh. Nếu role hỗ trợ một biến cuối riêng, ví dụ **app_effective_port**, hãy kiểm tra giá trị đã chuẩn hóa đó cùng biến đầu vào.

### 7.4. Kết quả render Jinja2 cũng phải phù hợp

Giả sử template có:

~~~jinja2
listen_port={{ app_port | int }}
tls_enabled={{ app_tls_enabled | ternary('yes', 'no') }}
~~~

Một chuỗi **"8443"** vẫn có thể được filter **int** chuyển thành 8443 khi render. Nhưng nếu chính sách yêu cầu input là integer, đây vẫn là sai kiểu. Hãy kiểm tra biến **trước khi render**, đồng thời kiểm tra đầu ra template nếu ứng dụng đòi cú pháp hoặc logic bổ sung.

## 8. Kiểm tra secret trong môi trường mà không làm lộ bí mật

Một số giá trị hiệu lực quan trọng nhất lại là dữ liệu cần được bảo vệ bởi **Ansible Vault** hoặc một secret manager. Không dùng **debug** để in password, không lưu giá trị vào ma trận và không đưa dump hostvars đầy đủ vào log pipeline.

Đối với biến mật khẩu, có thể kiểm tra sự hiện diện và kiểu mà không in giá trị:

~~~yaml
- name: Kiểm tra secret đã được cung cấp
  ansible.builtin.assert:
    that:
      - vault_app_db_password is defined
      - vault_app_db_password is string
      - vault_app_db_password | length > 0
    quiet: true
    fail_msg: Thiếu credential cho môi trường đang chạy.
  no_log: true
~~~

Đây là đoạn task để đưa vào play **đã nạp đúng biến bí mật**. Nếu mật khẩu được mã hóa bằng Vault, phải cung cấp đúng nguồn khóa khi chạy playbook, ví dụ **--vault-id prod@prompt**. Nhãn Vault ID giúp tổ chức nguồn khóa nhưng không thay thế kiểm soát quyền truy cập thực sự.

Kiểm tra **biến có tồn tại** không chứng minh credential đó còn hợp lệ với database hoặc API; khi cần, bổ sung bước kiểm tra kết nối chuyên biệt, giữ **no_log** và thông báo lỗi không chứa bí mật. Ngoài ra phải bảo vệ file cấu hình được render trên managed node, quyền truy cập CI, log và bản sao lưu.

## 9. Tích hợp ma trận vào quy trình thay đổi hạ tầng

Một quy trình phù hợp cho môi trường production có thể như sau:

~~~mermaid
flowchart TD
    A[Chọn môi trường và inventory] --> B[Xem host mục tiêu]
    B --> C[Quan sát biến inventory]
    C --> D[Đối chiếu ma trận bằng assert]
    D --> E{Tất cả host PASS?}
    E -- Không --> F[Dừng và sửa hoặc phê duyệt lại baseline]
    E -- Có --> G[Kiểm tra playbook và dự đoán thay đổi]
    G --> H{Thay đổi phù hợp?}
    H -- Không --> F
    H -- Có --> I[Triển khai canary]
    I --> J[Kiểm tra hậu triển khai]
    J --> K[Mở rộng theo đợt]
~~~

Ví dụ lệnh cho một playbook triển khai **site.yml** đã được xây dựng riêng:

~~~bash
# 1. Kiểm tra đúng inventory và danh sách host
ansible-playbook -i inventories/prod/hosts.yml \
  verify-effective-vars.yml --list-hosts

# 2. So sánh toàn bộ host prod với baseline
ansible-playbook -i inventories/prod/hosts.yml \
  verify-effective-vars.yml

# 3. Kiểm tra cú pháp playbook triển khai thật
ansible-playbook -i inventories/prod/hosts.yml \
  site.yml --syntax-check

# 4. Mô phỏng thay đổi trên canary, nếu module hỗ trợ
ansible-playbook -i inventories/prod/hosts.yml \
  site.yml --limit app-prod-01 --check --diff

# 5. Áp dụng thật sau khi đã đánh giá kết quả
ansible-playbook -i inventories/prod/hosts.yml \
  site.yml --limit app-prod-01
~~~

Lệnh từ bước 3 cần **site.yml**, connection, quyền become và các collections/roles thực tế; file này không nằm trong ví dụ project tối thiểu. Khi có Vault, thêm nguồn khóa và xử lý đầu ra diff an toàn. **--check** không bảo đảm mô phỏng đầy đủ mọi module hoặc toàn bộ tác dụng phụ, nên vẫn cần môi trường thử nghiệm phù hợp và triển khai theo đợt.

Để kết quả preflight còn hiệu lực tại lúc deploy, pipeline phải giữ ổn định **inventory revision, extra vars, phiên bản role/collection, cấu hình Ansible và nguồn khóa** giữa các bước. Nếu sau bước kiểm tra có người sửa biến hoặc pipeline áp dụng extra vars mới, cần kiểm tra lại.

## 10. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Inventory cho thấy port đúng, deployment dùng port khác | Play vars, role vars hoặc extra vars ghi đè | Assert trong đúng ngữ cảnh task dùng biến |
| Hai host cùng nhóm có giá trị khác nhau | Host vars hoặc group vars khác tác động | Kiểm tra từng host và ghi override có chủ đích |
| Port là chuỗi thay vì số | INI hoặc -e key=value làm mất kiểu mong đợi | Dùng YAML/JSON có kiểu rõ và assert schema |
| Host prod trỏ tới database dev | Nạp sai inventory/biến hoặc nhầm source | So sánh cả environment và endpoint |
| Preflight PASS nhưng task sau dùng biến khác | set_fact/include_vars được thực hiện về sau | Kiểm tra ngay trước tác động thực tế |
| Tất cả host PASS dù policy sai | Baseline sinh tự động từ actual | Dùng baseline được review độc lập |
| Biến secret lộ trên log | Dùng debug, dump hostvars hoặc diff nhạy cảm | Che output, dùng no_log và giới hạn quyền artifact |
| Host không xuất hiện trong preflight | Sai inventory, hosts pattern hoặc --limit | Kiểm tra --list-hosts và danh sách host kỳ vọng |
| Check mode PASS nhưng deploy thực tế lỗi | Module không mô phỏng hết side effect | Thử trên staging và triển khai canary |
| Giá trị từ nhóm phụ bất ngờ được áp dụng | Chồng nhiều group cùng cấp, group_priority khác kỳ vọng | Thiết kế hierarchy rõ và kiểm tra kết quả inventory |

## 11. Bài tập tự kiểm tra

**Bài 1 – Đọc ma trận.** Với inventory ở mục 3, xác định app_port, app_log_level, app_tls_enabled, app_deploy_batch cho từng host. Ghi rõ nguồn biến quyết định từng giá trị khác biệt.

**Bài 2 – Kiểm tra override host.** Đổi app_port trong host_vars/app-dev-02.yml thành 9090. Dự đoán đầu ra ansible-inventory và phép assert nào FAIL. Nếu thay đổi này được phê duyệt, baseline cần được cập nhật như thế nào?

**Bài 3 – Extra vars.** Chạy preflight dev với extra vars app_port=9999 ở dạng JSON và dạng key=value. So sánh điều kiện kiểu và điều kiện đối chiếu baseline sẽ phản ứng thế nào.

**Bài 4 – Thêm staging.** Tạo inventory staging riêng với hai host và bộ giá trị hợp lý cho môi trường trước production. Bổ sung host vào expected_by_host và thêm staging vào tập môi trường hợp lệ. Giải thích vì sao không nên sao chép toàn bộ cấu hình prod mà không review.

**Bài 5 – Role và Jinja2.** Một role có default app_port=8080 nhưng task template nhận biến được đặt ở play vars. Trình bày lý do ansible-inventory không đủ để kiểm tra và đề xuất vị trí đặt assert trong role.

**Bài 6 – Secrets.** Một đồng nghiệp đề xuất in toàn bộ hostvars để so sánh password giữa dev và prod. Thiết kế cách xác nhận credential có mặt, đúng nguồn khóa và dùng được mà không ghi plaintext vào ma trận.

## 12. Ghi nhớ

Ma trận giá trị hiệu lực cần kết hợp **môi trường, inventory, host, tên biến, kiểu, giá trị cuối, baseline độc lập và bằng chứng PASS/FAIL**. Dùng **ansible-inventory** để kiểm tra kết quả hợp nhất từ inventory; dùng **ansible.builtin.assert** trong đúng ngữ cảnh playbook hoặc role để xác nhận giá trị task sẽ thực sự sử dụng.

Đặc biệt, đừng bỏ qua **host_vars, play vars, extra vars, biến nạp động và Jinja2**, vì chúng có thể làm khác biệt giữa giá trị nhìn thấy trong file và kết quả triển khai. Giữ bí mật ngoài log, kiểm tra phạm vi host, áp dụng check mode khi phù hợp rồi triển khai canary. Cách làm này giúp hạ tầng dev, staging và production được quản lý nhất quán và giảm rủi ro sai cấu hình trên nhiều máy.
