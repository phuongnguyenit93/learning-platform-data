# Phân biệt reload và restart theo khả năng dịch vụ

## 1. Mục tiêu bài học

Khi Ansible triển khai file cấu hình, tiến trình dịch vụ có thể vẫn giữ cấu hình cũ trong bộ nhớ. Automation vì thế cần yêu cầu dịch vụ **nạp lại cấu hình (reload)** hoặc **khởi động lại (restart)**. Chọn sai hành động có thể khiến thay đổi chưa có hiệu lực, ngắt kết nối đang hoạt động hoặc restart không cần thiết trên nhiều máy.

Bài học thuộc chương **Handlers** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Nội dung kết nối task quản lý file/template, biến Jinja2, inventory, connection và rollout trên nhiều managed nodes.

Sau bài học, bạn có thể:

1. Giải thích reload và restart khác nhau về mục đích, vòng đời tiến trình và mức gián đoạn.
2. Xác định dịch vụ có hỗ trợ reload cấu hình hay phải restart để nhận thay đổi.
3. Dùng handler với `notify` để chỉ thực hiện hành động sau khi task báo `changed`.
4. Hiểu cơ chế gộp thông báo, thứ tự handler, `listen` và `meta: flush_handlers`.
5. Phân biệt `state: reloaded`/`restarted` với `daemon_reload` của systemd.
6. Thiết kế rollout theo lô, kiểm tra cấu hình và health check để giảm rủi ro trên nhiều host.

> **Quy tắc:** chọn reload hay restart dựa trên khả năng thật của ứng dụng và loại cấu hình vừa đổi. Tên file hay tên service không đủ để kết luận.

## 2. Reload và restart là gì?

**Reload** yêu cầu dịch vụ nạp lại cấu hình hoặc làm mới trạng thái theo cơ chế do ứng dụng cung cấp. Nhiều ứng dụng giữ tiến trình chính và xử lý kết nối đang hoạt động trong khi nạp cấu hình. Tuy vậy, cách reload khác nhau theo sản phẩm: có ứng dụng graceful, có ứng dụng chỉ nạp một phần thiết lập, và có ứng dụng không hỗ trợ reload.

**Restart** dừng rồi khởi động lại dịch vụ. Tiến trình thường được tạo mới, đọc cấu hình từ đầu và khởi tạo lại trạng thái trong bộ nhớ. Restart cần thiết khi thay đổi không được áp dụng qua reload hoặc tài liệu yêu cầu tiến trình mới. Nó có thể ngắt kết nối, request đang xử lý và tạo thời gian khởi động.

| Tiêu chí | Reload | Restart |
| --- | --- | --- |
| Mục đích | Nạp lại cấu hình/trạng thái được dịch vụ hỗ trợ | Dừng và khởi động lại tiến trình/service |
| Tiến trình | Có thể giữ tiến trình chính hoặc dùng cơ chế graceful | Thường tạo tiến trình mới |
| Kết nối đang mở | Có thể được giữ, chuyển giao hoặc bị đóng tùy ứng dụng | Có nguy cơ bị ngắt khi dừng service |
| Thời gian tác động | Thường ngắn hơn, tùy ứng dụng | Có thể dài hơn do shutdown/startup/warm-up |
| Phạm vi cấu hình | Chỉ những thiết lập mà reload hỗ trợ | Thường đọc lại toàn bộ cấu hình lúc startup |
| Rủi ro | Nghĩ rằng mọi thiết lập đã áp dụng dù reload chỉ hỗ trợ một phần | Gián đoạn dịch vụ hoặc restart đồng thời nhiều node |

**Reload không mặc định là không downtime.** Ứng dụng có thể tạo worker mới, đóng kết nối cũ hoặc ngừng nhận request trong một khoảng ngắn. Ngược lại, restart theo rolling deployment sau load balancer có thể không gây downtime cho người dùng. Cần xác minh hành vi thực tế.

```mermaid
flowchart TD
    A["File cấu hình thay đổi"] --> B["Task copy/template báo changed"]
    B --> C["notify handler"]
    C --> D{"Dịch vụ hỗ trợ reload thay đổi này?"}
    D -->|Có| E["state: reloaded"]
    D -->|Không / cần process mới| F["state: restarted"]
    E --> G["Health check"]
    F --> G
    G --> H{"Dịch vụ đạt tiêu chí?"}
    H -->|Có| I["Tiếp tục rollout"]
    H -->|Không| J["Dừng batch, chẩn đoán hoặc rollback"]
```

## 3. Xác định khả năng của dịch vụ trước khi chọn hành động

Hãy kiểm tra ba lớp:

1. **Tài liệu ứng dụng:** loại cấu hình nào hỗ trợ reload; loại nào chỉ đọc lúc startup; reload có graceful không; có cần kiểm tra cú pháp trước không.
2. **Service manager/unit:** systemd unit có khai báo `ExecReload` không? Init script hoặc supervisor có lệnh reload không? Service manager có thể chỉ chuyển lệnh tới ứng dụng.
3. **Kiểm thử trên môi trường tương đương:** xác minh log, PID, socket, kết nối đang mở, health endpoint và cấu hình có hiệu lực sau hành động.

| Loại thay đổi | Hướng xử lý thường gặp | Cần xác minh |
| --- | --- | --- |
| Nginx virtual host hoặc directive hỗ trợ reload | Reload sau khi `nginx -t` thành công | Phiên bản, directive và cách reload graceful |
| Binary, runtime hoặc plugin chỉ nạp lúc startup | Thường restart | Tài liệu ứng dụng và quy trình nâng cấp |
| Biến môi trường trong systemd unit | Thường cần daemon reload rồi restart service | systemd phải đọc lại unit; tiến trình mới phải nhận environment |
| Tham số ứng dụng chỉ đọc lúc startup | Restart | Có API reload/runtime update thay thế hay không |
| Log level có API quản trị runtime | Có thể cập nhật qua API, không cần service reload | API có xác thực và audit đúng không |
| Chứng thư TLS | Reload hoặc restart tùy ứng dụng | Kết nối TLS mới có dùng certificate mới không |

Các hàng trên là gợi ý điều tra, không phải quy tắc áp dụng cho mọi sản phẩm. Một dịch vụ có thể reload được file A nhưng cần restart khi file B thay đổi.

## 4. Handler và notify trong Ansible

**Handler** là task đặc biệt thường dùng cho hành động chỉ cần thực hiện sau khi một task khác báo có thay đổi. Task gửi thông báo bằng `notify`; handler mặc định được thực thi ở cuối phần task của play.

Ví dụ:

```yaml
---
- name: Deploy Nginx configuration
  hosts: web_servers
  become: true

  tasks:
    - name: Triển khai cấu hình Nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

- `template` báo `changed` khi nội dung hoặc metadata đích cần thay.
- `notify: Reload nginx` gửi thông báo tới handler trùng tên.
- Nếu file đã đúng trạng thái và task báo `ok`, handler không được gọi.
- `validate` kiểm tra file tạm trước khi task cài nội dung mới vào đích.
- Handler dùng `ansible.builtin.service` để yêu cầu service manager reload.

**Handler không tự chạy chỉ vì được khai báo.** Nó cần được notify bởi task changed. Đặt handler trong `handlers:` cùng cấp với `tasks:` của play.

### Vì sao dùng handler?

Nếu ba file cùng cần reload một dịch vụ và mỗi task gọi restart trực tiếp, dịch vụ có thể restart ba lần. Handler gộp các thông báo trùng tên và thực hiện hành động một lần trong chu kỳ xử lý đó trên mỗi host.

```yaml
tasks:
  - name: Cập nhật cấu hình chính
    ansible.builtin.template:
      src: templates/main.conf.j2
      dest: /etc/myapp/main.conf
    notify: Restart myapp

  - name: Cập nhật cấu hình logging
    ansible.builtin.template:
      src: templates/logging.conf.j2
      dest: /etc/myapp/logging.conf
    notify: Restart myapp

  - name: Cập nhật cấu hình worker
    ansible.builtin.template:
      src: templates/worker.conf.j2
      dest: /etc/myapp/worker.conf
    notify: Restart myapp

handlers:
  - name: Restart myapp
    ansible.builtin.service:
      name: myapp
      state: restarted
```

Nếu cả ba task thay đổi, handler chỉ chạy một lần ở cuối chu kỳ. Nếu không task nào báo changed, không có notification và không có restart.

## 5. Chọn `state: reloaded` hay `state: restarted`

Hai module phổ biến là `ansible.builtin.service` (tổng quát) và `ansible.builtin.systemd_service` (systemd).

- **`state: reloaded`** yêu cầu service nạp lại cấu hình. Theo tài liệu module, hành động này có thể **khởi động service nếu nó đang dừng**. Không nên giả định nó chỉ gửi reload khi service đang running.
- **`state: restarted`** luôn thực hiện chu trình restart theo semantics module.
- **`state: started`** và `state: stopped` là trạng thái idempotent: module chỉ hành động khi trạng thái hiện tại chưa đúng.
- Task thành công ở service manager không bảo đảm ứng dụng đã áp dụng mọi thiết lập. Cần health check hoặc kiểm tra chức năng.

### 5.1. Module service tổng quát

```yaml
- name: Reload web service sau thay đổi cấu hình
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

`ansible.builtin.service` phù hợp khi muốn dùng interface tổng quát và để Ansible phát hiện service manager. Dù vậy phải xác minh hệ điều hành, service thực tế và khả năng reload của nó.

### 5.2. Module systemd chuyên biệt

```yaml
- name: Reload dịch vụ chạy dưới systemd
  ansible.builtin.systemd_service:
    name: nginx.service
    state: reloaded
```

Với systemd, hành vi reload phụ thuộc unit và lệnh reload mà ứng dụng cung cấp. Nếu unit không khai báo thao tác reload phù hợp, yêu cầu này có thể thất bại hoặc không đáp ứng ý định.

### 5.3. `daemon_reload` không phải reload ứng dụng

```yaml
- name: Yêu cầu systemd đọc lại unit definitions
  ansible.builtin.systemd_service:
    daemon_reload: true

- name: Restart để tiến trình mới đọc cấu hình unit
  ansible.builtin.systemd_service:
    name: myapp.service
    state: restarted
```

- `daemon_reload: true` yêu cầu **systemd manager** chạy thao tác tương đương `systemctl daemon-reload` để đọc lại unit files và dependency definitions.
- `state: reloaded` yêu cầu **service** nạp lại cấu hình theo khả năng của ứng dụng.
- `state: restarted` dừng và khởi động lại service để tạo tiến trình mới.

Khi sửa file unit ở `/etc/systemd/system/`, systemd cần đọc lại unit definition. Nếu thay đổi liên quan tới environment hoặc command line của tiến trình, thường cần restart để process mới nhận giá trị. Chỉ chạy `daemon_reload` không tự restart service và không tương đương reload cấu hình ứng dụng.

## 6. Tách handler reload và restart theo loại thay đổi

Một play có thể quản lý cả file cấu hình ứng dụng lẫn systemd unit. Hai loại thay đổi có hành động khác nhau nên tách handler:

```yaml
---
- name: Cấu hình MyApp
  hosts: app_servers
  become: true

  tasks:
    - name: Triển khai cấu hình ứng dụng
      ansible.builtin.template:
        src: templates/myapp.yml.j2
        dest: /etc/myapp/config.yml
        owner: root
        group: root
        mode: '0640'
        validate: '/usr/local/bin/myapp --check-config %s'
      notify: Reload myapp

    - name: Cập nhật systemd unit
      ansible.builtin.template:
        src: templates/myapp.service.j2
        dest: /etc/systemd/system/myapp.service
        owner: root
        group: root
        mode: '0644'
      notify:
        - Reload systemd manager
        - Restart myapp

  handlers:
    - name: Reload myapp
      ansible.builtin.systemd_service:
        name: myapp.service
        state: reloaded

    - name: Reload systemd manager
      ansible.builtin.systemd_service:
        daemon_reload: true

    - name: Restart myapp
      ansible.builtin.systemd_service:
        name: myapp.service
        state: restarted
```

Khi unit file đổi, hai handler chạy theo **thứ tự khai báo trong `handlers`**, không theo thứ tự tên trong `notify`. Vì vậy systemd manager đọc lại unit trước, rồi service restart. Khi chỉ file cấu hình ứng dụng đổi, handler reload app chạy mà không cần daemon reload.

Trên môi trường thật, cần kiểm tra unit và validator trước triển khai. Validator của template chạy trên managed node với file tạm; bảo đảm binary tồn tại và lệnh không sửa file.

## 7. Handler chỉ chạy khi task báo changed

| Kết quả task | Handler được gọi? | Ý nghĩa |
| --- | --- | --- |
| `changed` | Có | Module báo nội dung/metadata cần thay |
| `ok` | Không | Trạng thái đã đúng |
| `skipped` | Không | Điều kiện không cho task chạy |
| `failed` | Thông thường không có notification hoàn tất thành công | Phải xử lý lỗi riêng |
| Task thay đổi nhưng `changed_when: false` | Không | Báo cáo bị ép thành không đổi, có thể che thay đổi thật |

Không đặt `changed_when: false` cho task cấu hình thật nếu handler cần chạy. Ngược lại, với lệnh chỉ đọc trạng thái, có thể dùng `changed_when: false` để không tạo notification không cần thiết.

### Notification được gộp theo host

Nếu nhiều task cùng notify `Reload nginx`, Ansible gộp notification và chạy handler một lần trong chu kỳ đó **trên từng host**. Nếu `web01` đổi file còn `web02` không đổi, handler chạy trên `web01` mà không tự chạy trên `web02`.

```mermaid
flowchart TD
    A["Task A: template file 1"] --> D["notify: Reload app"]
    B["Task B: template file 2"] --> D
    C["Task C: template file 3"] --> D
    D --> E["Một notification đang chờ trên host"]
    E --> F["Cuối section tasks hoặc flush_handlers"]
    F --> G["Handler chạy một lần"]
```

Nếu handler đã chạy sau một lần flush, rồi được notify lại bởi task sau, nó có thể chạy thêm ở lần xử lý tiếp theo.

## 8. Thứ tự handler và topic `listen`

Handler chạy theo **thứ tự xuất hiện trong `handlers`**, không theo thứ tự task gửi notify. Có thể notify nhiều handler trong một task:

```yaml
tasks:
  - name: Cập nhật cấu hình
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/myapp/app.conf
    notify:
      - Validate app config
      - Reload app

handlers:
  - name: Validate app config
    ansible.builtin.command:
      argv:
        - /usr/local/bin/myapp
        - --check-config
        - /etc/myapp/app.conf
    changed_when: false

  - name: Reload app
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

Ansible vẫn chạy handler theo thứ tự định nghĩa. Tuy nhiên, nếu mục tiêu là ngăn file lỗi được cài vào đích, dùng `validate` ngay trên task template; handler validator ở đây chạy **sau khi file đã thay** nên không bảo vệ bước thay thế ban đầu.

### Dùng topic `listen`

`listen` cho phép handler lắng nghe một topic thay vì chỉ được gọi theo tên:

```yaml
tasks:
  - name: Cập nhật cấu hình của ứng dụng
    ansible.builtin.template:
      src: templates/combined.conf.j2
      dest: /etc/myapp/combined.conf
    notify: Refresh myapp

handlers:
  - name: Reload API workers
    ansible.builtin.service:
      name: myapp-api
      state: reloaded
    listen: Refresh myapp

  - name: Reload background workers
    ansible.builtin.service:
      name: myapp-worker
      state: reloaded
    listen: Refresh myapp
```

Một task notify topic `Refresh myapp` sẽ kích hoạt cả hai handler đang listen. Chỉ gom chung khi cả hai dịch vụ hỗ trợ reload; nếu một bên cần restart, tách topic/handler theo khả năng riêng. Dùng topic ổn định, dễ đọc; không dựa vào biến Jinja2 để tạo topic động.

## 9. `meta: flush_handlers`: chạy handler sớm

Mặc định handler chạy ở cuối phần task của play. Khi cần xác nhận dịch vụ giữa play, dùng `ansible.builtin.meta: flush_handlers`:

```yaml
---
- name: Triển khai và kiểm tra dịch vụ
  hosts: app_servers
  become: true

  tasks:
    - name: Ghi cấu hình
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
        validate: '/usr/local/bin/myapp --check-config %s'
      notify: Reload myapp

    - name: Chạy các handler đã được notify
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200

  handlers:
    - name: Reload myapp
      ansible.builtin.service:
        name: myapp
        state: reloaded
```

Luồng: task đổi file → notify → flush chạy handler đang chờ → health check. Nếu handler thất bại, host thông thường sẽ fail và không đi tiếp như một lượt triển khai thành công.

Không flush sau mọi task một cách máy móc. Nhiều task cùng notify một handler có thể được gộp thành một lần chạy nếu để handler chờ tới cuối phần tasks. Flush sớm rồi tiếp tục đổi file có thể làm handler chạy thêm lần nữa.

## 10. Handler sau lỗi và `force_handlers`

Mặc định, nếu host có task failed sau khi handler được notify nhưng trước lúc handler chạy, handler có thể bị bỏ qua. Điều này tránh thực hiện tiếp hành động trên host đang ở trạng thái lỗi chưa rõ.

`force_handlers` có thể yêu cầu handler đã notify vẫn chạy dù task sau đó thất bại. Nhưng đây không phải cách để làm job luôn xanh: handler có thể reload/restart service trong khi dependency hoặc một phần cấu hình đang lỗi.

```yaml
- name: Cập nhật cấu hình có kiểm soát
  hosts: app_servers
  force_handlers: false

  tasks:
    - name: Ghi file cấu hình
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
      notify: Reload myapp

    - name: Kiểm tra dependency
      ansible.builtin.command:
        argv:
          - /usr/local/bin/check-dependency
      changed_when: false

  handlers:
    - name: Reload myapp
      ansible.builtin.service:
        name: myapp
        state: reloaded
```

Chỉ cân nhắc `force_handlers: true` khi hành động handler an toàn ngay cả sau lỗi; đồng thời cần health check, rollback hoặc phương án phục hồi. `UNREACHABLE` và lỗi inventory/kết nối cần xử lý riêng.

## 11. Lab trên localhost: quan sát notify chỉ chạy một lần

Lab tạo hai file cấu hình giả lập trong `/tmp` và dùng handler `debug` thay cho reload service thật. Nó **không dừng hay khởi động dịch vụ hệ điều hành**.

Tạo file `handlers-lab.yml`:

```yaml
---
- name: Thực hành notify và handler trên localhost
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Đặt cấu hình ứng dụng giả lập
      ansible.builtin.copy:
        dest: /tmp/ansible-handlers-lab.conf
        content: |
          app_name=demo
          log_level=info
        mode: '0600'
      notify: Simulate reload app

    - name: Đặt cấu hình logging giả lập
      ansible.builtin.copy:
        dest: /tmp/ansible-handlers-lab-logging.conf
        content: |
          log_format=json
          log_destination=stdout
        mode: '0600'
      notify: Simulate reload app

  handlers:
    - name: Simulate reload app
      ansible.builtin.debug:
        msg: >-
          Handler được gọi vì ít nhất một task cấu hình báo changed.
          Trong môi trường thật hãy thay bằng module service phù hợp.
```

Kiểm tra trước:

```bash
ansible --version
ansible-playbook -i 'localhost,' handlers-lab.yml --syntax-check
ansible-playbook -i 'localhost,' handlers-lab.yml --list-hosts
ansible-playbook -i 'localhost,' handlers-lab.yml --list-tasks
```

Chạy lần đầu:

```bash
ansible-playbook -i 'localhost,' handlers-lab.yml
```

Nếu hai file chưa tồn tại, cả hai task copy có thể báo changed và cùng notify handler. Handler debug chỉ xuất hiện **một lần** ở cuối play trên localhost.

Chạy lại:

```bash
ansible-playbook -i 'localhost,' handlers-lab.yml
```

Khi nội dung và mode đã đúng, hai task thường báo ok, không có notification mới, do đó handler không xuất hiện. Thay `log_level=info` thành `log_level=debug` rồi chạy lại để quan sát handler được gọi một lần.

Lab chỉ mô phỏng notification, không kiểm chứng một service thật có reload thành công. Khi thay debug bằng service module, phải dùng service tồn tại và đã xác minh khả năng reload.

## 12. Ví dụ triển khai thực tế

### 12.1. Reload Nginx sau khi template đổi

```yaml
---
- name: Áp dụng cấu hình Nginx
  hosts: web_servers
  become: true

  tasks:
    - name: Kiểm tra và triển khai nginx.conf
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Ví dụ giả định binary và đường dẫn cấu hình phù hợp hệ thống. Cần chỉnh theo distro/container và layout thực tế. Sau reload, kiểm tra HTTP/TLS health và error log; validator thành công mới chứng minh cú pháp hợp lệ, chưa chứng minh toàn bộ request hoạt động.

### 12.2. Restart khi biến môi trường chỉ đọc lúc startup

```yaml
---
- name: Cập nhật runtime settings của ứng dụng
  hosts: app_servers
  become: true

  tasks:
    - name: Thay file environment được đọc khi khởi động
      ansible.builtin.template:
        src: templates/myapp.env.j2
        dest: /etc/myapp/myapp.env
        owner: root
        group: root
        mode: '0640'
      notify: Restart myapp

  handlers:
    - name: Restart myapp
      ansible.builtin.systemd_service:
        name: myapp.service
        state: restarted
```

Ví dụ giả định ứng dụng chỉ đọc environment lúc startup. Nếu dịch vụ có API reload runtime, hãy kiểm tra tài liệu. Restart có thể ngắt request nếu không có traffic drain hoặc cluster strategy.

### 12.3. Sửa systemd unit: daemon reload rồi restart

```yaml
- name: Cập nhật systemd unit của ứng dụng
  ansible.builtin.template:
    src: templates/myapp.service.j2
    dest: /etc/systemd/system/myapp.service
    owner: root
    group: root
    mode: '0644'
  notify:
    - Reload systemd manager
    - Restart myapp

handlers:
  - name: Reload systemd manager
    ansible.builtin.systemd_service:
      daemon_reload: true

  - name: Restart myapp
    ansible.builtin.systemd_service:
      name: myapp.service
      state: restarted
```

Đoạn trên là phần task và handlers đặt trong play tương ứng. Daemon reload được định nghĩa trước restart nên systemd đọc lại unit trước khi tiến trình mới được tạo. Nếu chỉ sửa file cấu hình ứng dụng mà unit không đổi, không cần daemon reload.

## 13. Rollout nhiều host có kiểm soát

Với cụm web/application, restart đồng thời có thể giảm capacity hoặc làm mất quorum. Có thể dùng `serial` cùng handler và health check:

```yaml
---
- name: Rollout cấu hình theo từng node
  hosts: app_servers
  serial: 1
  become: true

  tasks:
    - name: Triển khai và validate cấu hình
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
        owner: root
        group: root
        mode: '0640'
        validate: '/usr/local/bin/myapp --check-config %s'
      notify: Restart myapp

    - name: Chạy handler trước health check
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra dịch vụ sau restart
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        timeout: 3
      register: health
      retries: 5
      delay: 2
      until: (health.status | default(0) | int) == 200

  handlers:
    - name: Restart myapp
      ansible.builtin.service:
        name: myapp
        state: restarted
```

`serial: 1` giúp xử lý từng host theo batch một máy. Handler được flush trước health check; chỉ tiếp tục luồng play khi bước kiểm tra đạt. Đây là mẫu cấu trúc: cần xác nhận inventory, service, endpoint, cơ chế dừng và rollback thật sự phù hợp.

Trước rollout:

- Xác nhận host pattern bằng `--list-hosts`.
- Chọn batch size theo capacity, quorum và giới hạn lỗi chấp nhận được.
- Kiểm tra cấu hình trước khi thay file; health check phải phản ánh readiness thật, không chỉ HTTP 200 nếu ứng dụng có trạng thái khác.
- Dừng rollout khi host không đạt; không restart các node kế tiếp khi node hiện tại chưa sẵn sàng.
- Ghi nhận host, handler đã chạy và kết quả health check; tránh đưa credential vào logs.

## 14. Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| File changed nhưng handler không chạy | Sai tên notify, handler không được nạp, hoặc task bị ép `changed_when: false` | Đối chiếu tên/topic, task result và cấu trúc play |
| Handler chạy dù nội dung không đổi | Metadata như owner/mode khác hoặc task báo changed sai | Kiểm tra kết quả module và metadata |
| Reload thành công nhưng app vẫn dùng config cũ | Ứng dụng không reload loại thiết lập đó hoặc process giữ state cũ | Đọc tài liệu service; xác minh cấu hình hiệu lực; restart nếu cần |
| `state: reloaded` khởi động service đang stopped | Module có thể start service khi nó chưa chạy | Kiểm tra trạng thái và chính sách trước khi chọn hành động |
| Restart gây mất request | Không có drain/rolling strategy hoặc shutdown không graceful | Dùng serial, load balancer drain và readiness check |
| systemd không nhận unit mới | Chưa yêu cầu `daemon_reload: true` | Thêm daemon reload trước restart |
| daemon reload xong nhưng app dùng environment cũ | Process cũ chưa được tạo lại | Restart service theo yêu cầu |
| Handler bị bỏ qua sau task failed | Host failed trước thời điểm chạy handler | Sửa lỗi hoặc thiết kế rescue; chỉ force khi an toàn |
| Một topic làm restart nhầm service | Topic gom các hành động không đồng nhất | Tách topic/handler theo capability |
| Reload không được hỗ trợ | Unit/service không có hành động reload phù hợp | Dùng hành động ứng dụng hỗ trợ, có thể là restart |

Trước khi sửa, hãy kiểm tra: task nguồn có changed không; notify có trùng tên handler/topic không; ứng dụng có reload cho **đúng loại thay đổi** không; service đang stopped hay running; và sau handler có health check xác nhận kết quả chưa?

## 15. Bài tập vận dụng

### Bài 1. Chọn reload hay restart

Ứng dụng hỗ trợ nạp lại log level qua SIGHUP, nhưng biến môi trường `JAVA_OPTS` chỉ đọc lúc startup. Xử lý hai file thế nào?

**Đáp án:** file log level có thể notify handler reload nếu tài liệu xác nhận SIGHUP áp dụng đúng thiết lập. File environment cần notify restart. Không gộp hai hành động nếu mức gián đoạn khác nhau.

### Bài 2. Nhiều task cùng notify

Ba template cùng notify `Reload nginx` trên một host. Handler chạy bao nhiêu lần ở cuối play?

**Đáp án:** thông thường một lần trong chu kỳ handler trên host. Nếu flush handler rồi task sau tiếp tục thay file và notify lại, handler có thể chạy thêm.

### Bài 3. daemon_reload có cập nhật process environment không?

Bạn sửa systemd unit và chạy `daemon_reload: true` nhưng ứng dụng vẫn dùng environment cũ. Vì sao?

**Đáp án:** systemd manager chỉ đọc lại unit definition. Process đang chạy không tự nhận environment mới; thường cần restart để tạo tiến trình mới.

### Bài 4. Service đang stopped khi yêu cầu reload

Điều gì có thể xảy ra khi gọi `state: reloaded`?

**Đáp án:** theo semantics module, service có thể được khởi động nếu đang dừng. Nếu không được phép tự start, cần kiểm tra trạng thái và thiết kế điều kiện/hành động riêng.

### Bài 5. Handler bị bỏ qua sau lỗi

Task template notify handler, sau đó task dependency failed. Vì sao handler có thể không chạy?

**Đáp án:** mặc định handler có thể bị bỏ qua trên host đã failed. `force_handlers` thay đổi hành vi nhưng chỉ dùng nếu hành động handler an toàn trong trạng thái đó.

### Bài 6. Một topic cho hai service

Một thay đổi cần reload API và worker. Có thể dùng `listen` chung không?

**Đáp án:** có, nếu cả hai service hỗ trợ reload. Đặt cùng topic trên hai handler và notify topic; nếu một bên cần restart, tách topic/handler.

### Bài 7. Rollout ba node, mỗi lần một node

**Đáp án:** dùng `serial: 1`, template có validator, notify handler restart, flush handler sau thay đổi, rồi health check. Chỉ chuyển node tiếp theo khi node hiện tại đạt; cần cơ chế dừng/rollback và kiểm tra quorum/capacity.

### Checklist tự đánh giá

- [ ] Phân biệt reload và restart theo khả năng thực tế của service.
- [ ] Xác minh ứng dụng hỗ trợ reload cho loại thay đổi đang triển khai.
- [ ] Viết task dùng `notify` và handler đúng cấp YAML.
- [ ] Hiểu notification được gộp và handler chạy theo thứ tự định nghĩa.
- [ ] Biết dùng `listen` và `meta: flush_handlers` có chủ đích.
- [ ] Phân biệt `state: reloaded`, `state: restarted` và `daemon_reload`.
- [ ] Hiểu handler có thể bị bỏ qua sau failure và cân nhắc `force_handlers` an toàn.
- [ ] Dùng `serial`, health check và rollback khi rollout nhiều máy.

## 16. Tài liệu tham khảo chính thức

1. [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, gộp notification, thứ tự handler, `listen` và `flush_handlers`.
2. [`ansible.builtin.service` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_module.html): `started`, `stopped`, `reloaded` và `restarted`; hành vi khi service đang dừng.
3. [`ansible.builtin.systemd_service` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/systemd_service_module.html): `daemon_reload` và trạng thái systemd unit.
4. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `notify`, `force_handlers`, `serial` và các keyword.
5. [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): handler sau lỗi và `force_handlers`.
6. [Ansible — Strategies and rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial` và rollout theo batch.
7. [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): kiểm tra thay đổi trước khi áp dụng.
8. [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`/`rescue` cho quy trình phục hồi.

**Nguyên tắc áp dụng:** chọn reload khi dịch vụ hỗ trợ nạp đúng phần cấu hình vừa đổi; chọn restart khi cần tiến trình mới; với systemd unit, tách việc manager đọc lại unit khỏi việc service nhận cấu hình mới. Kết hợp notification dựa trên thay đổi, health check và rollout theo lô để tránh restart không cần thiết trên toàn hạ tầng.
