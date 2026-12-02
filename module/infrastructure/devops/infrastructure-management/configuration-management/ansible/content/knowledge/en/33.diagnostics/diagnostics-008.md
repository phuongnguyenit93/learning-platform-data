# Chẩn đoán task luôn changed hoặc handler không chạy

Trong một playbook Ansible quản lý cấu hình, có hai biểu hiện gây khó chịu nhưng nguyên nhân có thể khác hẳn nhau:

- **Task luôn báo `changed`** mặc dù người vận hành cho rằng cấu hình không có gì mới. Lượt chạy nào cũng có thay đổi, khiến báo cáo khó đọc, service có thể bị restart không cần thiết và không thể chứng minh tính idempotent.
- **Handler không chạy** dù người vận hành đã viết `notify` để reload hoặc restart ứng dụng. File mới được triển khai nhưng tiến trình vẫn dùng cấu hình cũ, dẫn đến tình trạng “Ansible chạy xanh mà dịch vụ chưa cập nhật”.

Bài học thuộc chương **Chẩn đoán** của module tự động hóa cấu hình hạ tầng bằng Ansible. Trọng tâm là hiểu **ai quyết định giá trị `changed`, khi nào Ansible phát notification, khi nào handler được thực thi**, rồi truy vết lỗi dựa trên inventory, biến Jinja2, playbook, roles, collections và kết quả của từng host. Chúng ta cũng sẽ áp dụng cách chạy lại, `--check`, `--diff`, `register` và các bước kiểm tra an toàn để vận hành nhiều máy nhất quán.

Sau bài học, bạn sẽ biết cách:

1. Phân biệt **thay đổi thật**, **thay đổi được báo sai** và **thay đổi hợp lệ do drift**.
2. Xác định task/host đang gây `changed` qua kết quả chạy và metadata module.
3. Chỉnh `command`, `shell`, template, package và service để chỉ báo thay đổi khi cần.
4. Chẩn đoán notification không được gửi, không được xử lý hoặc handler gặp lỗi.
5. Dùng `listen`, `meta: flush_handlers` và `force_handlers` đúng ngữ cảnh.
6. Thử nghiệm trên localhost hoặc staging trước khi áp dụng cơ chế restart trên production.

## 1. Hai câu hỏi cần tách ra trước khi sửa

Khi một playbook gặp hiện tượng bất thường, trước tiên hãy xác định vấn đề thuộc loại nào.

| Hiện tượng | Câu hỏi đầu tiên | Hướng kiểm tra |
| --- | --- | --- |
| Task báo `changed` mọi lần | Module/task đang thật sự sửa trạng thái hay chỉ báo mặc định? | `register`, `changed_when`, `--diff`, dữ liệu đầu vào |
| Task template báo `ok`, handler không chạy | Có thay đổi để phát `notify` không? | Kết quả `changed=false` của template |
| Task báo `changed` nhưng handler không chạy | Notification có được gửi và handler có được xử lý tới điểm flush không? | `notify`, `when`, error, scope, handlers, flush |
| Handler chạy nhưng dịch vụ không áp dụng cấu hình | Lệnh reload/restart có hiệu lực và dịch vụ có sẵn sàng không? | Module service, log, trạng thái service, health check |
| Chỉ một số host lỗi | Host vars, trạng thái và thứ tự batch có khác nhau không? | Recap theo host, inventory, facts, `serial` |
| Check mode thấy handler nhưng chạy thật không thấy | Dự đoán `changed` trong check mode có khác thực tế không? | Chạy thật trên lab/staging, so sánh kết quả |

**Điểm nền tảng:** handler không được gọi vì tên của nó xuất hiện trong file YAML. Handler được đưa vào hàng chờ khi một task **thực sự chạy, thành công và báo `changed=true`** rồi có `notify` hợp lệ. Việc xử lý notification còn phụ thuộc luồng thực thi và lỗi của play.

```mermaid
flowchart TD
    A["Task chạy trên một host"] --> B{"Task được thực thi?"}
    B -- "Không: skipped" --> X["Không có notification từ task này"]
    B -- "Có" --> C{"Task thành công?"}
    C -- "Không" --> Y["Xử lý lỗi; handler có thể không được chạy"]
    C -- "Có" --> D{"changed = true?"}
    D -- "Không" --> X
    D -- "Có" --> E{"Có notify tới handler/listen topic?"}
    E -- "Không" --> Z["Task đổi trạng thái nhưng không yêu cầu handler"]
    E -- "Có" --> F["Handler được đưa vào hàng chờ của host"]
    F --> G["Flush handlers tại mốc xử lý"]
    G --> H["Handler chạy nếu điều kiện và trạng thái host cho phép"]
```

Một task báo `changed` nhưng không có `notify` không thể tự kích hoạt handler. Ngược lại, một task có `notify` nhưng không thay đổi sẽ không tạo notification theo quy tắc thông thường.

## 2. Ý nghĩa của `ok`, `changed`, `failed` và `skipped`

Ansible gửi các tác vụ đến host và nhận kết quả module ở dạng có cấu trúc. Một task có thể trả các trường như:

```yaml
changed: true
failed: false
msg: "Configuration file updated"
```

Đây là cấu trúc minh họa. Module cụ thể có thể trả thêm `diff`, `stdout`, `stderr`, `rc`, `stat` hoặc các trường riêng.

| Kết quả | Diễn giải | Tác động tới handler |
| --- | --- | --- |
| `ok` / `changed: false` | Task thành công, không báo thay đổi | Thông thường không `notify` |
| `changed` / `changed: true` | Task thành công và báo thay đổi | Nếu có `notify` thì handler được queue |
| `skipped` | Task không được chạy do `when`, tags hoặc điều kiện khác | Task đó không phát notification |
| `failed` | Task thất bại | Không giả định notification được gửi; cần xem lỗi |
| `unreachable` | Controller không thể kết nối host | Không thể trông chờ handler xử lý trên host bị mất kết nối |

Ví dụ recap:

```text
PLAY RECAP *************************************************************
web-01 : ok=12 changed=3 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
web-02 : ok=12 changed=0 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

Chỉ số `changed=3` của `web-01` không tự nói **task nào** thay đổi. Muốn chẩn đoán phải xem các task phát sinh `changed` trên chính host đó. Đừng ép `changed=0` để làm đẹp recap: nếu task thực sự ghi file/restart service, việc báo `ok` giả có thể còn nguy hiểm hơn.

## 3. Chạy lại để phân biệt drift với thay đổi lặp thừa

**Idempotence** nghĩa là khi host đã ở trạng thái mong muốn, chạy lại cùng cấu hình và cùng đầu vào sẽ không cần tạo thêm thay đổi. Cách thử hữu ích:

1. Xác nhận host cần chạy bằng `--list-hosts`.
2. Kiểm tra cú pháp và phiên bản collection/role.
3. Chạy lượt đầu trên lab/staging, quan sát các task `changed`.
4. Kiểm tra file, service và endpoint thực tế đã đạt trạng thái mong muốn.
5. Chạy **lượt thứ hai trên cùng host, cùng inventory, cùng biến, cùng mã nguồn và phụ thuộc**.
6. Nếu lượt hai tiếp tục báo `changed`, truy nguyên từng task.
7. Nếu phát hiện file bị ai đó sửa tay giữa hai lượt, đó là **drift**; việc Ansible sửa lại ở lượt sau có thể hoàn toàn hợp lý.

Không so sánh kết quả của hai host khác nhau rồi kết luận playbook không idempotent. Cũng không so sánh hai lượt khi pipeline tự cập nhật artifact version, token, timestamp hoặc inventory ở giữa.

### `--check` có chứng minh được idempotence không?

Không đầy đủ. `--check` dự đoán thay đổi dựa trên khả năng hỗ trợ của module. Một số task bị skip, một số lệnh có dự đoán không chính xác, và một số tác vụ được cấu hình `check_mode: false` có thể vẫn chạy thật. Phép thử quan trọng nhất là **hai lượt chạy thật trên môi trường thử nghiệm được phép**, kèm kiểm chứng trạng thái cuối.

## 4. Lab an toàn trên localhost: quan sát handler đúng quy tắc

Ví dụ này chỉ thao tác trong thư mục `sandbox` nằm cạnh playbook. Không cần SSH tới máy khác, không sửa `/etc`, không cài package và không khởi động lại service thật.

Cấu trúc:

```text
diagnostics-lab/
├── site.yml
└── templates/
    └── demo.conf.j2
```

**`site.yml`**

```yaml
---
- name: Kiểm chứng notification trên localhost
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    demo_dir: "{{ playbook_dir }}/sandbox"
    demo_port: 8080
    demo_log_level: info

  tasks:
    - name: Bảo đảm thư mục demo tồn tại
      ansible.builtin.file:
        path: "{{ demo_dir }}"
        state: directory
        mode: "0755"

    - name: Render cấu hình demo
      ansible.builtin.template:
        src: templates/demo.conf.j2
        dest: "{{ demo_dir }}/demo.conf"
        mode: "0644"
      register: render_result
      notify: demo configuration updated

    - name: Hiển thị cờ thay đổi của template
      ansible.builtin.debug:
        msg: "Template changed={{ render_result.changed | default(false) }}"

    - name: Xác nhận file demo tồn tại
      ansible.builtin.stat:
        path: "{{ demo_dir }}/demo.conf"
      register: demo_file

    - name: Kiểm tra kết quả
      ansible.builtin.assert:
        that:
          - demo_file.stat.exists
          - demo_file.stat.isreg

  handlers:
    - name: Thông báo áp dụng cấu hình trong lab
      ansible.builtin.debug:
        msg: "Handler chạy vì nội dung cấu hình đã thay đổi"
      listen: demo configuration updated
```

**`templates/demo.conf.j2`**

```jinja2
listen_port = {{ demo_port }}
log_level = {{ demo_log_level }}
```

Chạy từ thư mục `diagnostics-lab/`:

```bash
ansible-playbook -i localhost, -c local site.yml --syntax-check
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

Dấu phẩy trong `localhost,` khiến Ansible xem đó là inventory host nội tuyến, không phải tên file. Vì `site.yml` đã chọn `connection: local`, lab không đòi kết nối SSH từ xa.

### Quan sát dự kiến

| Tình trạng | Task `file` | Task `template` | Handler |
| --- | --- | --- | --- |
| Lượt đầu, `sandbox` chưa có | `changed` | `changed` | Chạy một lần ở mốc xử lý |
| Lượt hai, đầu vào không đổi | `ok` | `ok` | Không chạy |
| Sửa tay file trong `sandbox`, chạy lại | `ok` | `changed` | Chạy để ghi nhận thay đổi |
| Đổi `demo_port` có chủ đích | `ok` | `changed` | Chạy |

Handler ở đây chỉ dùng `debug`, không restart service. Nó kiểm chứng **notification và lịch xử lý handler** mà không gây gián đoạn.

Bạn có thể tạo drift an toàn trong lab:

```bash
printf 'listen_port = 9999\nlog_level = debug\n' > sandbox/demo.conf
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

Lượt sau sửa tay sẽ khôi phục nội dung Jinja2 và gọi handler. Lượt kế tiếp khi không còn drift sẽ không báo template changed, nên không gọi handler. Không thực hiện hành động sửa tay tương tự trên file production chỉ để chứng minh quy tắc.

## 5. Nguyên nhân 1: `command` và `shell` báo changed mặc định

Module `ansible.builtin.command` và `ansible.builtin.shell` thực thi lệnh, nhưng Ansible thường không thể tự biết câu lệnh đã thật sự sửa trạng thái hay chỉ đọc.

Ví dụ:

```yaml
- name: Đọc phiên bản kernel
  ansible.builtin.command: uname -r
  register: kernel_result
```

Dù `uname -r` chỉ đọc thông tin, task có thể báo `changed` mỗi lượt. Nếu task này có `notify`, nó còn có thể gọi handler không cần thiết.

### Sửa đúng với task chỉ đọc

```yaml
- name: Đọc phiên bản kernel nhưng không đánh dấu thay đổi
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_result
  changed_when: false
```

`changed_when: false` là khai báo rằng thao tác **không thay đổi trạng thái**. Chỉ dùng khi nhận định đó thực sự đúng. Đừng đặt `changed_when: false` lên một lệnh cài package, sửa file hoặc restart service để che thay đổi thật.

### Dùng `creates` hoặc `removes` khi có điều kiện cụ thể

Ví dụ trên host Linux lab, tác vụ chỉ tạo marker nếu marker chưa tồn tại:

```yaml
- name: Tạo marker sau khi khởi tạo lần đầu
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - "{{ demo_dir }}/initialized.marker"
    creates: "{{ demo_dir }}/initialized.marker"
```

`creates` khiến lệnh được bỏ qua nếu đường dẫn đã tồn tại. Cơ chế này hữu ích cho thao tác một lần, nhưng **marker tồn tại chưa chứng minh toàn bộ công việc trước đó thành công**. Khi có module quản lý trạng thái chuyên dụng như `file`, `package`, `lineinfile` hoặc `template`, thường nên ưu tiên module đó.

### Kiểm tra exit code và báo changed có điều kiện

Một lệnh có giao thức rõ ràng có thể dùng `register` kết hợp `changed_when` hoặc `failed_when`. Ví dụ:

```yaml
- name: Kiểm tra trạng thái ứng dụng bằng lệnh chỉ đọc
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /etc/demo-app/config.yml
  register: config_check
  changed_when: false
  failed_when: config_check.rc not in [0, 1]
```

Lệnh trả `0` khi file có, `1` khi không có. Task được thiết kế để **không coi tình huống file thiếu là lỗi thực thi**, và không giả định nó đã sửa file. Nếu cần quản lý file, hãy thêm task trạng thái riêng. Trên host thực, đường dẫn có thể khác; ví dụ chỉ minh họa cách diễn giải `rc`.

**Lưu ý:** `failed_when` và `changed_when` ảnh hưởng cách Ansible phân loại kết quả, không bảo đảm nội dung hoặc hậu quả bên ngoài của câu lệnh.

## 6. Nguyên nhân 2: file template thay đổi ở mọi lượt

`ansible.builtin.template` thường so sánh nội dung render với file đích. Nếu byte file sau render thay đổi mỗi lần, task báo `changed` và phát notification.

Một nguồn thay đổi giả phổ biến là Jinja2 chèn **thời gian hiện tại**:

```jinja2
service_name = demo-api
generated_at = {{ now().isoformat() }}
```

Mỗi lần chạy có giá trị `generated_at` mới, do đó file bị ghi lại và handler có thể restart dịch vụ dù tham số hoạt động không đổi.

### Dùng đầu vào phiên bản ổn định

```yaml
# group_vars/web.yml
demo_release_version: '1.4.2'
demo_port: 8080
```

```jinja2
service_name = demo-api
release_version = {{ demo_release_version }}
listen_port = {{ demo_port }}
```

Khi `demo_release_version` và `demo_port` giữ nguyên, nội dung template không cần thay đổi. Nếu có release mới, `changed` là hợp lý.

Những nguyên nhân khác:

- Gắn UUID/giá trị ngẫu nhiên được sinh mới cho mỗi lượt.
- Danh sách từ API hoặc plugin không ổn định thứ tự, rồi render trực tiếp.
- Chèn `ansible_date_time` hoặc thời gian build luôn khác vào file cấu hình.
- Dữ liệu `lookup` lấy từ một nguồn bên ngoài đang thay đổi.
- Secret rotation làm biến đầu vào đổi thật.
- Một tác vụ hoặc agent khác thay cùng file, tạo **drift lặp**.
- Mode/owner/group mong muốn bị một hệ thống khác thay lại giữa hai lượt.

**Cần phân biệt:** nếu file bị thay đổi bởi công cụ khác giữa hai lần chạy, `template` có thể đúng khi báo `changed`. Vấn đề lúc đó là **hai nguồn quản lý tranh chấp một tài nguyên**, không phải bản thân template không idempotent.

### Debug template an toàn

Với file **không chứa bí mật**, có thể chạy `--diff`:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --diff
```

Nhìn phần `before/after` để xác định giá trị nào thực sự khác. Đừng lưu diff file chứa password, token hoặc dữ liệu nhạy cảm. Với template có secret, dùng `no_log: true` và kiểm tra checksum/metadata theo chính sách thay vì in toàn bộ nội dung.

## 7. Nguyên nhân 3: service luôn restart hoặc reload

Đây là khác biệt lớn giữa các trạng thái service:

| Trạng thái | Ngữ nghĩa thường gặp | Hệ quả trong lượt chạy sau |
| --- | --- | --- |
| `started` | Bảo đảm dịch vụ đang chạy | Thường không thay đổi nếu đã chạy |
| `stopped` | Bảo đảm dịch vụ đã dừng | Thường không thay đổi nếu đã dừng |
| `restarted` | Yêu cầu restart khi task chạy | Có thể restart **mỗi lượt** |
| `reloaded` | Yêu cầu reload khi task chạy | Có thể reload **mỗi lượt** |

Ví dụ dễ gây gián đoạn:

```yaml
- name: Sai trong playbook chạy định kỳ - luôn restart
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

Nếu service tồn tại và task thực thi, nó yêu cầu restart bất kể file cấu hình có thay đổi không. Cách tổ chức phổ biến hơn:

**`roles/demo_app/tasks/main.yml`**

```yaml
---
- name: Cập nhật cấu hình demo app
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    owner: root
    group: root
    mode: "0644"
  notify: Restart demo app

- name: Bảo đảm dịch vụ đang chạy
  ansible.builtin.service:
    name: demo-app
    state: started
    enabled: true
```

**`roles/demo_app/handlers/main.yml`**

```yaml
---
- name: Restart demo app
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

Ví dụ này yêu cầu service `demo-app` thật trên host lab và quyền phù hợp; **không chạy nguyên xi lên một máy không có ứng dụng đó**.

Với vai trò thực tế, handler có thể dùng `reloaded` nếu ứng dụng hỗ trợ reload cấu hình an toàn. Đừng thay restart bằng reload khi chưa xác minh dịch vụ có cơ chế reload và các tham số mới thực sự được nạp.

## 8. Nguyên nhân 4: task có `notify` nhưng không hề changed

Xem đoạn code:

```yaml
- name: Bảo đảm file cấu hình đã đúng
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Restart demo app
```

Nếu file đích đã đúng nội dung, module trả `changed: false`. Không có notification mới, vì thế handler **không chạy**. Đây là hành vi **đúng**.

Trước khi kết luận handler lỗi, hãy hỏi:

1. Task nguồn có chạy hay bị `skipped`?
2. Task có báo `changed: true` hay `changed: false`?
3. Có `changed_when: false` hoặc logic biến kết quả thành `ok` không?
4. Input template có thật sự khác không?
5. Handler có cần chạy ngay cả khi file không đổi không? Nếu có, đó có phải một tác vụ điều khiển trạng thái độc lập thay vì handler?

Nếu cần bảo đảm service chạy ở mọi lượt mà không restart thừa, thêm task `service: state=started`. **Không ép template báo changed giả** chỉ để gọi handler.

### `notify` ở task nào có ý nghĩa?

Notification nên gắn với task **thực sự làm thay đổi phần cấu hình yêu cầu reload/restart**. Nếu bạn đặt `notify` trên một task `debug` hoặc `command` chỉ đọc nhưng task đó luôn báo changed, handler sẽ chạy sai nguyên nhân.

Một task có vòng lặp có thể báo changed nếu một hoặc nhiều item thay đổi; notification cho handler thường được gộp cho host trong cùng đợt flush, không cần tự gọi handler riêng cho từng item.

## 9. Nguyên nhân 5: sai tên handler, thiếu handler hoặc trùng định nghĩa

Ansible cần tìm được một handler tương ứng với tên được `notify` tham chiếu, hoặc một handler đăng ký lắng nghe topic bằng `listen`.

Ví dụ đúng:

```yaml
tasks:
  - name: Render app config
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/demo-app/app.conf
    notify: app config changed

handlers:
  - name: Reload application configuration
    ansible.builtin.service:
      name: demo-app
      state: reloaded
    listen: app config changed
```

Ở đây, `notify: app config changed` **không cần trùng với tên hiển thị** `Reload application configuration` vì handler đã đăng ký `listen` đúng topic.

Nếu không có handler tên `app config changed` và cũng không có handler lắng nghe topic đó, Ansible có thể báo lỗi handler không tìm thấy khi task thực sự notify (tùy cấu hình lỗi handler). Không giả định handler không chạy trong im lặng: cần đọc log task và thông báo lỗi.

### Tránh trùng tên giữa các role

Trong playbook lớn, nhiều role có thể định nghĩa handler cùng tên như `Restart nginx`. Handler là một không gian tên đặc biệt của play; định nghĩa trùng có thể che khuất hoặc thay đổi handler nào được giải quyết dựa trên thứ tự nạp.

Nên:

- Đặt tên có phạm vi rõ: `web_frontend : restart service` hoặc dùng topic `listen` mang tên duy nhất như `web_frontend.config_changed`.
- Rà soát handlers trong role và những role phụ thuộc.
- Xác nhận handler đã được nạp trong play nơi notification phát sinh.
- Với role tái sử dụng, mô tả công khai danh sách các topic mà role hỗ trợ.

Ví dụ topic riêng:

```yaml
notify: web_frontend.config_changed
```

Và ở handler tương ứng:

```yaml
listen: web_frontend.config_changed
```

Đây là **chuỗi tên tùy chọn do nhóm định nghĩa**, không phải một từ khóa hoặc FQCN module được Ansible tự hiểu.

## 10. Nguyên nhân 6: handler đang chờ tới mốc flush

Một notification đã được queue **không có nghĩa handler chạy ngay sau task nguồn**.

Thông thường Ansible tự xử lý handlers ở những mốc sau `pre_tasks`, khối `roles/tasks` và `post_tasks` trong play. Thứ tự thực thi handlers dựa trên **thứ tự handler được định nghĩa/nạp**, không phải thứ tự `notify` xuất hiện.

Ví dụ:

```yaml
- name: Render cấu hình dịch vụ
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Restart demo app

- name: Kiểm tra ứng dụng ngay lập tức
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
```

Trong cùng `tasks`, bước health ở ví dụ có thể chạy **trước khi handler restart**. Nếu health yêu cầu service đã nạp cấu hình mới, cần điều phối điểm xử lý.

### Dùng `meta: flush_handlers` khi có phụ thuộc rõ

```yaml
- name: Render cấu hình ứng dụng
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Restart demo app

- name: Thực thi các handler đã được notify trước health check
  ansible.builtin.meta: flush_handlers

- name: Kiểm tra ứng dụng sau khi áp dụng cấu hình
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    retries: 6
    delay: 3
  register: app_health
  until: app_health.status == 200
```

`flush_handlers` chỉ chạy **những handler đã được notify và còn pending**; nó không khiến handler chạy khi task nguồn `changed=false`.

Nếu một task notify cùng handler sau mốc flush, Ansible có thể queue handler cho mốc xử lý tiếp theo. Nhưng đừng dùng nhiều lần `flush_handlers` để chữa thiếu hiểu biết về thứ tự phụ thuộc; thiết kế play rõ ràng và chỉ đặt flush ở điểm thật sự cần.

## 11. Nguyên nhân 7: lỗi xảy ra trước khi handler được xử lý

Một tình huống:

1. Task template thay file, gửi `notify`.
2. Task tiếp theo lỗi trước khi tới mốc handler.
3. Host bị đánh dấu thất bại và handler pending có thể không được thực thi theo hành vi mặc định.

Kết quả: **file đã đổi nhưng service chưa restart**, một trạng thái triển khai dở dang cần được phát hiện.

### `force_handlers` giúp gì?

Trong playbook có thể khai:

```yaml
---
- name: Cấu hình ứng dụng với chính sách xử lý handler khi có lỗi
  hosts: web
  become: true
  force_handlers: true

  tasks:
    - name: Render cấu hình
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/demo-app/app.conf
      notify: Restart demo app

    - name: Một bước khác của play
      ansible.builtin.debug:
        msg: "Bước kiểm tra không thay đổi trạng thái"

  handlers:
    - name: Restart demo app
      ansible.builtin.service:
        name: demo-app
        state: restarted
```

`force_handlers: true` yêu cầu Ansible vẫn xử lý handler đã được notify cho host có task thất bại, trong các tình huống hỗ trợ. **Nó không bảo đảm handler có thể chạy nếu host unreachable**, không tự phục hồi kết nối và không sửa nguyên nhân task thất bại.

Ngoài `force_handlers` cấp play, có tùy chọn CLI `--force-handlers` và cấu hình mặc định tương ứng. Đây là chính sách vận hành cần đánh giá: đôi khi bắt buộc restart để áp dụng file mới; nhưng cũng có trường hợp cấu hình đang dở dang khiến restart lúc đó tăng rủi ro. Hãy chọn dựa trên thiết kế transaction, trình tự task và phương án rollback.

### Khi nào không nên dùng `force_handlers` theo phản xạ?

- Khi chỉ một phần cấu hình được cập nhật, còn phần phụ thuộc khác chưa có.
- Khi reload/restart có thể khiến ứng dụng đọc file chưa hợp lệ.
- Khi thay đổi schema/database cần một bước kiểm tra tương thích trước khi restart.
- Khi job dùng thay đổi có khả năng làm gián đoạn dịch vụ quan trọng.

Ở những trường hợp đó, cân nhắc validate cấu hình trước khi ghi, kiểm tra điều kiện trước khi notify, triển khai theo batch và đặt mốc flush đúng nơi. `force_handlers` không thay thế chiến lược triển khai an toàn.

## 12. Nguyên nhân 8: `when`, tags, `--start-at-task` và phạm vi chạy

Handler có thể được định nghĩa đúng nhưng không nhận notification vì task nguồn **không được chọn để chạy**.

Ví dụ:

```yaml
- name: Cập nhật cấu hình trên host thuộc nhóm web
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  when: inventory_hostname in groups.get('web', [])
  notify: Restart demo app
```

Nếu host không nằm trong nhóm `web`, task bị skip và không notify. Tương tự, khi dùng `--tags` hoặc `--skip-tags`, có thể task nguồn không chạy. Nếu gọi `--start-at-task`, những task trước vị trí bắt đầu bị bỏ qua, nên các notification mà chúng lẽ ra phát ra cũng không tồn tại.

Các bước xác minh:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-tasks

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-tags
```

`--list-tasks` và `--list-tags` hữu ích nhưng không hiển thị đầy đủ mọi task được nạp động cho mọi điều kiện runtime. Cần xem log chạy thật và các biểu thức `when` liên quan.

### Chẩn đoán trên nhiều host

Nếu `web-01` notify và `web-02` không notify, hãy so sánh:

- Kết quả template `changed` của từng host.
- Biến `group_vars`/`host_vars` và mức ưu tiên biến.
- Host có bị bỏ qua bởi `when` hoặc tags?
- File đích trên hai host có cùng nội dung/owner/mode không?
- Host có thất bại hoặc unreachable trước lúc flush không?
- Playbook có `serial` hoặc nhiều batch khiến thời điểm xử lý khác nhau không?

Handler pending được quản lý **theo host**. Một host có notification không có nghĩa toàn bộ nhóm host phải chạy handler.

## 13. Debug bằng `register`, `assert` và log an toàn

Thay vì tăng verbosity toàn cục ngay lập tức, hãy thu thập tín hiệu của task nguồn:

```yaml
- name: Render cấu hình
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    mode: "0644"
  register: template_result
  notify: Restart demo app

- name: Hiển thị trạng thái an toàn của template
  ansible.builtin.debug:
    msg:
      host: "{{ inventory_hostname }}"
      changed: "{{ template_result.changed | default(false) }}"
      failed: "{{ template_result.failed | default(false) }}"
      skipped: "{{ template_result.skipped | default(false) }}"
```

Ví dụ `debug` chỉ in cờ trạng thái; tránh `debug: var=template_result` khi task liên quan secret, vì cấu trúc kết quả có thể chứa dữ liệu nhạy cảm.

Để xác minh một điều kiện “file phải có” không sửa tài nguyên:

```yaml
- name: Đọc thông tin file cấu hình
  ansible.builtin.stat:
    path: /etc/demo-app/app.conf
  register: app_conf_stat

- name: Xác nhận file cấu hình tồn tại
  ansible.builtin.assert:
    that:
      - app_conf_stat.stat.exists
      - app_conf_stat.stat.isreg
    fail_msg: "Thiếu file cấu hình; kiểm tra task render"
```

Với Windows, dùng các module chuyên dụng tương ứng như `ansible.windows.win_stat` hoặc `ansible.windows.win_template`. Không áp dụng máy móc đường dẫn `/etc` và module Linux lên host Windows.

### Dùng verbosity khi cần

Trên **host thử nghiệm không có secret nhạy cảm trong output**, có thể tăng thông tin:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 -vv
```

Đọc thứ tự task, notify, kết quả và trạng thái lỗi. `-vv`, `-vvv` hoặc callback chi tiết hơn có thể làm lộ đường dẫn, nội dung lệnh, biến hoặc message. Đừng bật verbosity cao trong CI/production rồi mặc định upload log rộng rãi. Sử dụng `no_log` đúng nơi và secret manager/Vault để bảo vệ dữ liệu.

## 14. Vai trò của `changed_when`: chữa đúng hay che lỗi?

`changed_when` cho phép bạn định nghĩa tiêu chí changed từ kết quả:

```yaml
- name: Gọi công cụ bên ngoài có mã trả về riêng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/demo-configurator
      - --apply
  register: config_result
  changed_when: config_result.rc == 10
  failed_when: config_result.rc not in [0, 10]
```

**Giả định của ví dụ:** chương trình demo có hợp đồng: exit code `0` = không đổi, `10` = đã áp dụng thay đổi, các mã khác = lỗi. Đây không phải quy ước chung của Linux hay Ansible. Chỉ dùng khi công cụ thật có tài liệu chính xác về exit code; nếu không, áp dụng điều kiện như trên có thể che giấu lỗi.

Nếu task có `notify`, giá trị `changed` sau đánh giá điều kiện này quyết định có gửi notification hay không. Vì vậy, sửa sai `changed_when` có thể trực tiếp gây hiện tượng “handler luôn chạy” hoặc “handler không bao giờ chạy”.

Ví dụ **sai nguy hiểm**:

```yaml
- name: Không nên - ghi file nhưng luôn báo ok
  ansible.builtin.shell: "echo value > /etc/demo-app/app.conf"
  changed_when: false
  notify: Restart demo app
```

Lệnh vẫn ghi file nhưng `changed=false` làm handler không được notify. **Không sửa lỗi idempotence bằng cách ép mọi task về `ok`.** Thay bằng module trạng thái hoặc xác định changed từ kết quả thực.

## 15. Mẫu xử lý handler cho role có nhiều file cấu hình

Một ứng dụng có thể cần reload khi **bất kỳ file nào trong nhiều file** thay đổi. Thay vì tạo handler restart cho từng file, dùng cùng một topic `listen`.

**`roles/web_config/tasks/main.yml`**

```yaml
---
- name: Render file chính
  ansible.builtin.template:
    src: main.conf.j2
    dest: /etc/demo-app/main.conf
    mode: "0644"
  notify: web_config.changed

- name: Render cấu hình endpoint
  ansible.builtin.template:
    src: endpoints.conf.j2
    dest: /etc/demo-app/endpoints.conf
    mode: "0644"
  notify: web_config.changed
```

**`roles/web_config/handlers/main.yml`**

```yaml
---
- name: Reload demo application
  ansible.builtin.service:
    name: demo-app
    state: reloaded
  listen: web_config.changed
```

Với hai task thay file trên cùng host, handler sẽ được **gộp và chạy một lần trong đợt flush**. Với lượt hai không có file nào đổi, handler không chạy.

**Điều kiện thực tế:** thư mục/file, service và cú pháp cấu hình phải phù hợp; tài khoản cần quyền; ứng dụng phải hỗ trợ reload. Trên production nên có bước validate cấu hình trước khi kích hoạt handler, vì Ansible chỉ biết file thay đổi chứ không chứng minh nội dung hợp lệ với ứng dụng.

### Thêm kiểm tra cú pháp trước khi áp dụng

Với module `template` có tham số `validate`, có thể yêu cầu kiểm tra file tạm trước khi thay file đích nếu chương trình đích hỗ trợ validate file riêng:

```yaml
- name: Render cấu hình web với validate
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    mode: "0644"
    validate: "nginx -t -c %s"
  notify: Reload nginx
```

Lệnh validate thực tế phụ thuộc bản phân phối, binary path và cách Nginx kiểm tra toàn bộ cấu hình. `%s` là vị trí Ansible đưa đường dẫn file tạm. Nếu lệnh validate yêu cầu các file include/ngữ cảnh chỉ có ở file đích, cần kiểm tra mô hình validate phù hợp; không giả định mọi chương trình chấp nhận file tạm độc lập.

Handler:

```yaml
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

Ví dụ này **có thể ảnh hưởng dịch vụ thật**. Chỉ dùng trên môi trường đã được phê duyệt và có health check phù hợp. Validation giúp giảm rủi ro, không bảo đảm mọi thay đổi cấu hình đều an toàn về nghiệp vụ.

## 16. Windows và các module ngoài core có gì khác?

Nguyên tắc `changed`/`notify` áp dụng chung cho Ansible, nhưng **module cụ thể quyết định cách báo changed**.

Ví dụ lệnh chỉ đọc trên Windows:

```yaml
- name: Đọc phiên bản PowerShell
  ansible.windows.win_command: powershell.exe -NoProfile -Command "$PSVersionTable.PSVersion.ToString()"
  register: ps_version
  changed_when: false
```

Nếu dùng `ansible.windows.win_powershell`, script có thể thiết lập `$Ansible.Changed = $false` khi bảo đảm chỉ đọc. Với module cấu hình Windows, nên dùng `ansible.windows.win_template`, `win_service` và các module trạng thái phù hợp, thay vì luôn gọi `win_shell` rồi nhận changed mặc định.

Các collection bên ngoài có thể có phiên bản và ngữ nghĩa changed khác nhau. Khi một task đột nhiên đổi hành vi sau nâng cấp collection, so sánh **bản trước/sau, tài liệu module và output job**. Không gán chung mọi trường hợp changed cho Ansible Core khi task nằm trong một collection bên ngoài.

## 17. Quy trình chẩn đoán khi handler không chạy

Áp dụng chuỗi câu hỏi theo thứ tự thay vì sửa nhiều thứ cùng lúc:

```mermaid
flowchart TD
    A["Handler không thấy trong log"] --> B{"Task nguồn có chạy?"}
    B -- "Không" --> C["Kiểm when, tags, limit, start-at-task"]
    B -- "Có" --> D{"Task nguồn báo changed?"}
    D -- "Không" --> E["Đây thường là hành vi đúng; kiểm tra diff/changed_when"]
    D -- "Có" --> F{"notify trỏ đúng handler hoặc listen topic?"}
    F -- "Không" --> G["Sửa tên, topic, scope handler"]
    F -- "Có" --> H{"Đã tới mốc flush?"}
    H -- "Chưa" --> I["Xem thứ tự tasks, flush_handlers khi cần"]
    H -- "Rồi" --> J{"Host có failed/unreachable?"}
    J -- "Có" --> K["Xem lỗi, chính sách force_handlers và kết nối"]
    J -- "Không" --> L["Xem handler when, tags, module result và health"]
```

### Các câu hỏi kiểm tra cụ thể

1. **Chọn đúng host chưa?** Xem `--list-hosts`, `--limit`, inventory plugin, `serial`.
2. **Task nguồn có thực thi?** Xem `skipped`, `when`, tags và điều kiện về biến.
3. **Task nguồn có changed thật?** Xem `register.changed` và diff an toàn.
4. **Notification có đúng tên/topic?** Kiểm tra `notify` và `handlers[].name/listen`.
5. **Handler đã được nạp?** Kiểm tra play-level handlers, roles và các định nghĩa trùng.
6. **Đã tới mốc flush?** Nếu health cần sau reload, cân nhắc `meta: flush_handlers`.
7. **Có lỗi ở giữa?** Xem task fail/unreachable và quyết định về `force_handlers`.
8. **Handler bản thân có chạy thành công?** Có thể handler chạy rồi fail, hoặc có `when` ngăn thực thi.
9. **Dịch vụ đã áp dụng thay đổi?** Kiểm tra logs, config syntax và health; không chỉ xem changed.
10. **Có phụ thuộc biến động?** Kiểm tra nguồn Git/collection, group_vars, Vault và task khác sửa cùng file.

Nếu handler thực sự không có notification, hãy sửa **task phát sinh thay đổi** hoặc cách đặt `notify`. Nếu có notification nhưng chưa flush, hãy sửa **thứ tự thực thi**. Nếu handler đã chạy nhưng ứng dụng vẫn lỗi, tập trung vào **service và hậu kiểm**. Tránh gọi handler bằng cách tạo thay đổi giả rồi không hiểu nguyên nhân.

## 18. Chẩn đoán trong CI/CD và nhiều host

CI thường lưu một bản ghi gồm commit, phiên bản Ansible/collection, inventory, lệnh thực thi, exit code và `PLAY RECAP`. Khi có lỗi handler, ghi thêm **task nguồn và từng host có changed** thay vì chỉ tổng số changed.

Ví dụ các lệnh kiểm tra trước triển khai trên staging:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml \
  --limit web-lab-01 --check --diff
```

**`--diff` chỉ dùng khi output không chứa secret.** Nếu template dùng Ansible Vault, vẫn có thể tiết lộ nội dung đã giải mã ở bước render. Hãy đặt `no_log: true` đúng task và không upload log/hostvars chứa bí mật.

Khi chạy thật trên staging, thực hiện hai lượt với cùng đầu vào:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01
```

Lượt hai dự kiến không cần thay đổi nếu trạng thái và inputs giữ nguyên. Tuy nhiên, **mọi task cần thay đổi thật để sửa drift vẫn phải được báo đúng**, và handler cần chạy khi những file cấu hình liên quan thực sự đổi.

Với nhiều host, `serial: 1` có thể giúp kiểm tra từng batch trước khi mở rộng. Nhưng `serial` không tự làm load-balancer drain, không bảo đảm ứng dụng sẵn sàng và không tự rollback khi handler restart lỗi. Những cơ chế đó phải được thiết kế riêng theo dịch vụ.

### Bằng chứng nên lưu mà không làm lộ bí mật

| Bằng chứng | Giá trị chẩn đoán | Lưu ý |
| --- | --- | --- |
| Commit và phiên bản collection | Xác định code/module đã chạy | Rà soát đường dẫn nội bộ |
| Inventory source và limit | Xác định host chịu ảnh hưởng | Hạn chế người xem danh sách nội bộ |
| Task name/host/changed/failed | Truy tìm task gây notification | Không lưu biến bí mật |
| Handler được notify và thời điểm flush | Xác định thứ tự và vấn đề điều phối | Dựa trên log/event được phép |
| Service health | Xác nhận ứng dụng thực sự sẵn sàng | Tránh lưu response chứa token |
| Diff file không nhạy cảm | Xác định thay đổi cấu hình | Không lưu diff của secret |
| Mã thoát job | Phân biệt job thành công/thất bại | Không nuốt lỗi với `|| true` |

## 19. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân điển hình | Cách xử lý |
| --- | --- | --- |
| `command` báo changed mỗi lượt | Module không biết lệnh chỉ đọc | Dùng module facts hoặc `changed_when: false` nếu thực sự không sửa |
| Task append file liên tục | `shell` ghi nối không kiểm tra trạng thái | Dùng `lineinfile`, `blockinfile` hoặc `template` |
| Template báo changed dù vars không đổi | Timestamp/UUID, thứ tự dữ liệu không ổn định, drift | Cố định input, chuẩn hóa render, tìm công cụ sửa cạnh tranh |
| `service` restart mọi lần | Task `state: restarted` đặt trong tasks chính | Chuyển restart vào handler và dùng `state: started` cho trạng thái nền |
| Handler không chạy ở lượt hai | Task template `changed: false` | Đây thường là hành vi đúng |
| Handler không chạy dù file khác | Task nguồn bị skip hoặc `changed_when: false` | Kiểm tra `when`, tags và kết quả module |
| Handler bị báo không tìm thấy | Sai `notify`/`listen` hoặc handler chưa nạp | Sửa topic, scope và tên handler |
| Handler chạy không phải handler mong muốn | Handler trùng tên ở nhiều role | Đặt topic/tên rõ phạm vi, rà soát thứ tự nạp |
| Handler không chạy trước health | Chưa tới mốc flush | Đặt `meta: flush_handlers` khi có phụ thuộc |
| Handler pending bị bỏ vì lỗi khác | Task fail trước mốc xử lý | Xem nguyên nhân và đánh giá `force_handlers` |
| Handler không thể thực thi | Host unreachable hoặc handler tự fail | Kiểm tra SSH/WinRM, log và service |
| `--check` khác kết quả chạy thật | Module dự đoán changed khác | Dùng thử nghiệm thực tế trên staging |
| Một host restart, host khác không | Khác file, vars, group hoặc drift | Phân tích kết quả theo host |
| Handler chạy nhưng app không ready | Reload không hiệu lực hoặc dịch vụ lỗi | Kiểm tra syntax, state, event log và health |
| Recap `changed=0` dù command sửa file | Đặt `changed_when: false` sai | Bỏ cờ giả, chuyển sang module trạng thái |
| Log CI không có task nguồn | Lưu chỉ recap hoặc callback quá ít thông tin | Lưu event/task metadata có kiểm soát |

## 20. Bài tập thực hành

**Bài 1 — Kiểm chứng notification cơ bản.** Tạo lab từ mục 4 và chạy hai lượt. Ghi số task `changed`, kết quả `render_result.changed` và số lần handler `Thông báo áp dụng cấu hình trong lab` chạy ở từng lượt. Giải thích sự khác biệt.

**Bài 2 — Drift và hội tụ.** Sửa `sandbox/demo.conf` để port khác template, chạy lại rồi chạy tiếp một lượt. Phân biệt thay đổi hợp lệ do drift và thay đổi lặp thừa.

**Bài 3 — `command` chỉ đọc.** Thêm task `uname -r` trên controller Linux. Quan sát changed rồi thêm `changed_when: false`. Giải thích tại sao không áp dụng cách này cho task ghi file.

**Bài 4 — Template có timestamp.** Thêm một dòng `generated_at = {{ now().isoformat() }}` vào template; chạy hai lượt và quan sát handler. Thay bằng biến version ổn định rồi thử lại.

**Bài 5 — Sai tên notification.** Đổi `notify` sang một tên không tồn tại trong lab, chỉnh lại cho khớp `listen` và quan sát lỗi/khả năng thực thi handler khi file thay đổi.

**Bài 6 — Thứ tự flush.** Thêm task debug nằm ngay sau template và trước `meta: flush_handlers`. Quan sát khác biệt giữa task debug và handler; xác định vì sao health check có thể chạy quá sớm.

**Bài 7 — Handler và lỗi ở giữa.** Trên môi trường lab có dịch vụ mô phỏng phù hợp, tạo một task lỗi sau template nhưng trước mốc flush. So sánh hành vi mặc định và `force_handlers: true`, giải thích tại sao kết quả vẫn không bảo đảm handler chạy trên unreachable host.

**Bài 8 — Hai file, một handler.** Tạo role có hai template đều `notify` tới cùng topic `listen`. Thay cả hai file trong cùng lượt và xác nhận handler chỉ xử lý một lần cho host trong cùng mốc flush.

**Bài 9 — Nhiều host.** Dùng hai VM staging được phép, chạy playbook với `serial: 1` và ghi kết quả changed/handler theo host. Giải thích vì sao việc một host thay đổi không buộc host còn lại restart.

**Bài 10 — An toàn log.** Dùng token giả lập trong template lab, xác định nguy cơ từ `--diff`, `debug` và verbosity; thiết kế bản ghi chẩn đoán chỉ chứa task name/host/changed/health mà không in nội dung secret.

### Câu hỏi tự đánh giá

1. Task có `notify` nhưng `changed: false` sẽ khiến handler được chạy không?
2. `changed_when: false` có làm lệnh ngừng sửa hệ thống không?
3. Khi nào `changed=1` là hợp lệ dù bạn đang kiểm thử idempotence?
4. Vì sao `state: restarted` trong tasks chính có thể gây downtime mỗi lần chạy?
5. `listen` giúp gì khi tên của handler và topic notification khác nhau?
6. Handler chạy theo thứ tự notification hay thứ tự handler được định nghĩa?
7. `meta: flush_handlers` có buộc handler chạy nếu chưa notification không?
8. `force_handlers` có xử lý được host mất kết nối không?
9. Vì sao template chứa timestamp hiện tại thường khiến handler luôn chạy?
10. Vì sao `--check` không thay thế được hai lượt chạy thật trên lab?
11. Nếu handler đã chạy nhưng endpoint trả 500, bước chẩn đoán tiếp theo là gì?
12. Tại sao cần đọc kết quả theo từng host khi inventory có nhiều group và `serial`?
13. Khi nào nên dùng `creates` thay vì `changed_when: false`?
14. Vì sao không nên upload diff chứa file bí mật vào artifact CI?

## Ghi nhớ

- **Handler chỉ được notify từ task được thực thi thành công và báo `changed=true`**. Có `notify` trong YAML chưa đủ để handler chạy.
- **Task luôn changed** thường do module câu lệnh, service restart vô điều kiện, template có dữ liệu biến động hoặc công cụ khác tạo drift; phải tìm nguyên nhân thật trước khi chỉnh báo cáo.
- **Handler không chạy** có thể là hành vi đúng khi không có thay đổi, hoặc do task skip, notify sai, chưa tới flush, thất bại giữa play hay host unreachable.
- **`listen` giúp tổ chức topic**, `meta: flush_handlers` điều phối thời điểm áp dụng, và `force_handlers` hỗ trợ xử lý notification sau một số lỗi nhưng không thay thế phục hồi kết nối.
- **Chẩn đoán trên cùng host với đầu vào cố định**, dùng `register`, `--diff` an toàn, recap theo host và hậu kiểm file/service/health để phân biệt false changed với lỗi triển khai.
- **Không ép toàn bộ `changed` về false và không in secret vào log**: kết quả trung thực cùng quy trình kiểm thử staging giúp vận hành Ansible nhất quán và an toàn.
