# Đăng ký kết quả module bằng register trong Ansible

## 1. Vì sao phải lưu kết quả của một task?

Trong playbook, tác vụ sau thường phụ thuộc vào kết quả của tác vụ trước. Chẳng hạn, trước khi tải lại Nginx, người vận hành cần biết file cấu hình có tồn tại không, lệnh kiểm tra cú pháp thành công không và có máy nào đang gặp lỗi. Khi playbook tác động tới nhiều host, cùng một task có thể thành công trên máy này nhưng thất bại hoặc bị bỏ qua trên máy khác.

Keyword **`register`** lấy **cấu trúc kết quả của task** và đặt vào một biến có tên để các task sau sử dụng trong biểu thức Jinja2, `when`, `debug`, `until` hoặc các bước xử lý lỗi. Giá trị này xuất phát từ lần thực thi vừa diễn ra, khác với biến cấu hình được định nghĩa sẵn trong inventory.

Bài thuộc chương **Biến** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kỹ thuật `register` là nền tảng để liên kết inventory, kết nối managed node, playbook, module, biến Jinja2 và roles/collections; nó còn giúp quan sát kết quả kiểm tra thay đổi trước khi vận hành nhiều máy nhất quán. Khi kết quả chứa bí mật, cần kết hợp kiểm soát log với Vault hoặc hệ thống quản lý secret.

Sau bài, bạn sẽ biết cách:

1. Lưu và đọc kết quả module theo từng host.
2. Phân biệt `changed`, `failed`, `skipped`, `rc`, `stdout`, `stderr` và dữ liệu riêng từng module.
3. Dùng `register` với `when`, `failed_when`, `changed_when`, `loop` và `until`.
4. Xử lý kết quả bị bỏ qua, thất bại hoặc thiếu trường một cách có chủ đích.
5. Tránh nhầm registered variable với biến cố định, fact cache và dữ liệu dùng chung giữa các host.

## 2. Cú pháp tối thiểu

`register` là keyword ở **cấp task**, ngang hàng với tên module, `name` và `when`:

```yaml
---
- name: Kiểm tra trạng thái file cấu hình Nginx
  hosts: web
  gather_facts: false
  tasks:
    - name: Đọc metadata file cấu hình Nginx
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      register: nginx_config_stat

    - name: Hiển thị file cấu hình có tồn tại hay không
      ansible.builtin.debug:
        msg: "File tồn tại: {{ nginx_config_stat.stat.exists }}"
```

Task đầu sử dụng module `ansible.builtin.stat` để thu thập metadata của file trên managed node Linux/Unix. Kết quả được gán vào **`nginx_config_stat`**. Task thứ hai đọc trường lồng nhau `stat.exists`, thường có giá trị boolean `true` hoặc `false`.

```mermaid
flowchart TD
    A["Task gọi module stat"] --> B["Module trả dữ liệu riêng cho từng host"]
    B --> C["register: nginx_config_stat"]
    C --> D["Task sau đọc nginx_config_stat.stat.exists"]
    D --> E{"Điều kiện when"}
    E -->|"true"| F["Thực thi task"]
    E -->|"false"| G["Bỏ qua task"]
```

Trong ví dụ, `nginx_config_stat` là **tên biến** chứ không phải file để Ansible ghi kết quả. Nó có hiệu lực từ khi task được xử lý và thường được dùng ở các task phía sau. Tên biến nên mô tả nguồn và ý nghĩa kết quả, ví dụ `nginx_syntax_result`, `config_file_stat`, `health_response`; tránh đăng ký mọi thứ vào một biến chung `result` rồi vô tình ghi đè.

Các biến Ansible có tên hợp lệ thường bắt đầu bằng chữ hoặc dấu gạch dưới và chứa chữ, số, dấu gạch dưới. Không dùng dấu gạch ngang hoặc tên trùng với tên biến đặc biệt của Ansible.

## 3. Kết quả được đăng ký có cấu trúc gì?

Phần lớn module trả về một **dictionary** có trạng thái chung và các trường riêng. Ví dụ kết quả rút gọn của `ansible.builtin.stat`:

```yaml
nginx_config_stat:
  changed: false
  failed: false
  stat:
    exists: true
    isreg: true
    mode: "0644"
```

Đoạn này là **dữ liệu minh họa**, không phải toàn bộ output mà mọi bản Ansible đều trả về.

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `changed` | Task được đánh dấu đã thay đổi trạng thái | Có thể ảnh hưởng recap và handler được notify |
| `failed` | Task được đánh dấu thất bại | Task lỗi thường khiến host dừng các task tiếp theo |
| `skipped` | Task bị bỏ qua, thường do điều kiện `when` | Không mặc định có dữ liệu của module đã bị bỏ qua |
| `msg` | Thông báo do module hoặc Ansible tạo | Nội dung thay đổi tùy loại lỗi |
| `rc` | Mã thoát của một số module gọi lệnh | Có ở `command`/`shell`; không bảo đảm trên `stat` |
| `stdout` / `stdout_lines` | Chuỗi output chuẩn hoặc mảng các dòng | Chỉ có khi module cung cấp |
| `stderr` / `stderr_lines` | Output lỗi hoặc mảng các dòng | Lệnh thành công vẫn có thể ghi thông báo vào stderr |
| `stat` | Dictionary metadata của file từ module `stat` | `stat.exists` có ý nghĩa khác `rc` |
| `results` | Danh sách kết quả của từng phần tử `loop` | Phân biệt với kết quả task đơn |
| `attempts` | Số lần thử trong task dùng `until` | Phụ thuộc task/cơ chế retry |

Không thể dùng một schema cố định cho mọi module. Với `ansible.builtin.command` có thể đọc `rc`, `stdout` và `stderr`; với `ansible.builtin.stat`, bạn chủ yếu đọc `stat`. Tài liệu từng module có mục **Return Values**:

```bash
ansible-doc ansible.builtin.stat
ansible-doc ansible.builtin.command
ansible-doc ansible.builtin.uri
```

### Truy cập thuộc tính lồng nhau

Với một key thông thường, hai cách sau tương đương:

```yaml
msg: "{{ nginx_config_stat.stat.exists }}"
```

```yaml
msg: "{{ nginx_config_stat['stat']['exists'] }}"
```

Dấu chấm ngắn gọn; cú pháp ngoặc vuông hữu ích khi key chứa ký tự đặc biệt hoặc trùng tên thuộc tính của dictionary. Với trường không chắc tồn tại:

```yaml
msg: "Kích thước file: {{ nginx_config_stat.stat.size | default('không có') }}"
```

`default(...)` giúp xử lý trường thiếu, nhưng khi dữ liệu đó là điều kiện bắt buộc của nghiệp vụ, bạn nên dùng `assert` hoặc `fail` thay vì lặng lẽ thay thế bằng giá trị có thể gây hiểu lầm.

## 4. Ví dụ thực hành đầy đủ: kiểm tra Nginx và quyết định bước sau

Giả sử có hai managed node Linux được phép quản lý, kết nối SSH và Python phù hợp. Inventory minh họa `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
```

Các IP thuộc dải dành cho tài liệu, cần đổi thành địa chỉ thật nếu thực hành. File `check-nginx.yml`:

```yaml
---
- name: Kiểm tra file và cú pháp cấu hình Nginx
  hosts: web
  gather_facts: false

  tasks:
    - name: Đọc trạng thái file cấu hình Nginx
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      register: nginx_config_stat

    - name: Báo host đã có file cấu hình
      ansible.builtin.debug:
        msg: "Đã tìm thấy nginx.conf trên {{ inventory_hostname }}"
      when: nginx_config_stat.stat.exists | default(false)

    - name: Báo host chưa có file cấu hình
      ansible.builtin.debug:
        msg: "Chưa có nginx.conf trên {{ inventory_hostname }}"
      when: not (nginx_config_stat.stat.exists | default(false))

    - name: Kiểm tra cú pháp Nginx nếu có file cấu hình
      ansible.builtin.command:
        cmd: nginx -t
      register: nginx_syntax_result
      changed_when: false
      failed_when: false
      when: nginx_config_stat.stat.exists | default(false)

    - name: Dừng nếu lệnh kiểm tra cú pháp trả lỗi
      ansible.builtin.fail:
        msg: >-
          Cú pháp Nginx không hợp lệ:
          {{ nginx_syntax_result.stderr
             | default(nginx_syntax_result.msg | default('Không có chi tiết')) }}
      when:
        - nginx_syntax_result is not skipped
        - (nginx_syntax_result.rc | default(1) | int) != 0
```

Đọc lần lượt:

1. `stat` lấy thông tin file trên **từng host** và đăng ký vào `nginx_config_stat`.
2. Hai task `debug` dùng các điều kiện đối lập để mô tả trạng thái file. Host không có file không thực hiện `nginx -t`.
3. Task `command` dùng `changed_when: false` vì kiểm tra cú pháp là một tác vụ đọc, không nhằm thay đổi cấu hình.
4. `failed_when: false` được dùng **có chủ đích** để giữ kết quả lệnh và giao trách nhiệm báo lỗi cho task `fail` tiếp theo. Nó không làm cấu hình sai trở thành hợp lệ.
5. Khi task `command` bị bỏ qua vì thiếu file, kết quả đăng ký có thể chứa `skipped: true` nhưng không có `rc`. Điều kiện `is not skipped` bảo vệ nhánh kiểm tra mã lỗi; với task đã chạy nhưng thiếu `rc`, `default(1)` khiến kiểm tra báo lỗi thay vì mặc định coi là thành công.

Đây là bài tập về `register`, chưa phải quy trình kiểm tra triển khai hoàn chỉnh. Nếu thiếu file, ví dụ chỉ thông báo; trong môi trường sản xuất có thể cần dừng triển khai hoặc cài Nginx ở bước riêng. Khi chạy `--check`, module `command` không có `creates`/`removes` thường có thể bị skip; kiểm tra cú pháp chưa chắc đã thực sự được thực hiện. Với một bước bắt buộc, cần thiết kế cơ chế xác minh trong môi trường được kiểm soát.

## 5. Đọc rc, stdout và stderr từ command/shell

`ansible.builtin.command` và `ansible.builtin.shell` thường trả về mã thoát và các luồng output của chương trình. Ví dụ:

```yaml
- name: Đọc phiên bản Nginx
  ansible.builtin.command:
    cmd: nginx -v
  register: nginx_version_result
  changed_when: false
  failed_when: false

- name: Hiển thị mã thoát và thông tin phiên bản
  ansible.builtin.debug:
    msg:
      - "rc={{ nginx_version_result.rc | default('không có') }}"
      - "stdout={{ nginx_version_result.stdout | default('') }}"
      - "stderr={{ nginx_version_result.stderr | default('') }}"
```

Nginx thường ghi thông tin phiên bản vào **`stderr`**, dù lệnh thành công. Kết quả rút gọn có thể là:

```yaml
nginx_version_result:
  changed: false
  failed: false
  rc: 0
  stdout: ""
  stderr: "nginx version: nginx/1.x.y"
```

Nếu không có chương trình `nginx`, module có thể cung cấp cấu trúc lỗi khác; `rc` hay `stderr` không được bảo đảm xuất hiện trong **mọi kiểu thất bại**. Luôn đọc Return Values và kiểm tra field trước khi truy cập.

**Ưu tiên module chuyên dụng:** dùng `stat` để kiểm tra file, `package_facts` cho thông tin gói, `service_facts` cho service, `uri` cho endpoint HTTP. Dùng `command` khi cần chạy chương trình cụ thể và không cần tính năng shell; nếu phải dùng `shell` vì pipe/redirect, xử lý dữ liệu đầu vào cẩn thận.

## 6. Điều kiện theo trạng thái registered variable

Ansible hỗ trợ các Jinja2 tests để quyết định bước tiếp theo từ kết quả task:

| Điều kiện | Đọc là | Ví dụ sử dụng |
| --- | --- | --- |
| `result is changed` | Task có báo thay đổi | In thông báo hoặc chạy kiểm tra bổ sung |
| `result is succeeded` | Task thành công | Tiếp tục cấu hình phụ thuộc |
| `result is failed` | Task thất bại | Xử lý lỗi theo nhánh có chủ đích |
| `result is skipped` | Task bị bỏ qua | Tránh dùng trường module chưa trả về |
| `result.rc == 0` | Lệnh có mã thoát bằng 0 | Chỉ khi `rc` thực sự tồn tại |
| `result.changed | default(false)` | Đọc cờ changed có fallback | Xử lý dữ liệu không đồng nhất |

Ví dụ các task dưới đây giả định đã có task trước đăng ký `package_result` và playbook vẫn tiếp tục xử lý:

```yaml
- name: Ghi nhận gói đã thay đổi
  ansible.builtin.debug:
    msg: "Trạng thái package được cập nhật"
  when: package_result is changed

- name: Ghi nhận thao tác bị bỏ qua
  ansible.builtin.debug:
    msg: "Task package không chạy trên host này"
  when: package_result is skipped
```

Với `when`, viết **biểu thức thuần**: `when: package_result is changed`; không bọc thành `when: "{{ package_result is changed }}"`. Khi task bị bỏ qua do điều kiện `when`, Ansible thông thường vẫn đăng ký kết quả `skipped`. Khi task thất bại, kết quả lỗi cũng thường được đăng ký, **nhưng task sau không nhất thiết có cơ hội chạy** vì host có thể đã bị dừng.

Ngoại lệ quan trọng: nếu task tạo biến không được thực thi vì **lọc tags**, registered variable có thể không được tạo. Biến cũng chưa tồn tại trên host khác hoặc trước thời điểm task chạy.

Mẫu kiểm tra có phòng vệ:

```yaml
- name: In output khi bước kiểm tra đã thực hiện
  ansible.builtin.debug:
    msg: "{{ check_result.stdout | default('') }}"
  when:
    - check_result is defined
    - check_result is not skipped
```

Khi một điều kiện trong danh sách `when` là false, task được bỏ qua; nên kiểm tra `is defined` trước khi đọc thuộc tính. Nếu giá trị có thể mang kiểu string, bool, int, hãy so sánh đúng kiểu dữ liệu thay vì đoán qua chuỗi hiển thị.

## 7. Task failed: muốn đọc kết quả phải tổ chức luồng lỗi

Giả sử:

```yaml
- name: Kiểm tra cú pháp ứng dụng
  ansible.builtin.command:
    cmd: /usr/local/bin/myapp --check-config
  register: app_check
  changed_when: false

- name: Ghi nhận lý do thất bại
  ansible.builtin.debug:
    msg: "{{ app_check.stderr | default(app_check.msg | default('lỗi')) }}"
  when: app_check is failed
```

Nếu task đầu thất bại theo cơ chế mặc định, Ansible thường ngừng chạy các task sau cho host đó; vì vậy chỉ viết `when: app_check is failed` ở task sau **không đủ** để bảo đảm xử lý lỗi.

Dùng `block`/`rescue` khi cần đọc kết quả lỗi và dừng bằng thông báo dễ hiểu:

```yaml
- name: Kiểm tra và xử lý lỗi cú pháp ứng dụng
  block:
    - name: Gọi chương trình xác minh cấu hình
      ansible.builtin.command:
        cmd: /usr/local/bin/myapp --check-config
      register: app_check
      changed_when: false

  rescue:
    - name: Hiển thị nguyên nhân lỗi nếu có
      ansible.builtin.debug:
        msg: "{{ app_check.stderr | default(app_check.msg | default('Không có chi tiết')) }}"

    - name: Dừng vì cấu hình không đạt yêu cầu
      ansible.builtin.fail:
        msg: "Ứng dụng có cấu hình không hợp lệ"
```

Đây là trích đoạn trong `tasks` của một play và giả định chương trình kiểm tra tồn tại. `rescue` xử lý những lỗi task mà Ansible cho phép cứu; không bắt được tất cả lỗi kết nối host hoặc lỗi cú pháp playbook. Một hướng khác là `ignore_errors: true` hoặc `failed_when: false` rồi phân nhánh rõ ràng, nhưng không nên sử dụng để che giấu lỗi không được xử lý.

`register` chỉ **lưu trạng thái**; `failed_when` quyết định tiêu chí thất bại; `changed_when` quyết định tiêu chí báo thay đổi; `when` quyết định có chạy task; `notify` kích hoạt handler khi task báo changed. Chúng có vai trò khác nhau.

## 8. register khác notify và changed_when như thế nào?

Ví dụ triển khai template:

```yaml
# Trích đoạn nằm trong tasks của một play
- name: Triển khai cấu hình ứng dụng từ template
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/myapp/app.conf
    mode: "0640"
  register: deploy_config_result
  notify: Tải lại myapp

- name: Thông báo file cấu hình vừa thay đổi
  ansible.builtin.debug:
    msg: "Cấu hình myapp đã được cập nhật"
  when: deploy_config_result is changed
```

Handler cần được khai báo trong `handlers` của **cùng play**, ví dụ:

```yaml
handlers:
  - name: Tải lại myapp
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

Task `template` báo `changed` khi cần thay file; `notify` sẽ đánh dấu handler cần chạy theo cơ chế Ansible. `register` giúp task debug hoặc một nhánh khác **quan sát** cờ changed, nhưng **handler không cần register để hoạt động**. Đoạn ví dụ cần có file `app.conf.j2` và service `myapp` thật nếu muốn chạy.

Một lệnh chỉ đọc trạng thái nên dùng module phù hợp hoặc `changed_when: false` thay vì đánh dấu thay đổi giả, vì thay đổi giả làm recap khó tin và có thể kích hoạt handler không cần thiết.

## 9. register với loop: trường results

Với `loop`, kết quả có thêm danh sách **`results`**, mỗi phần tử ứng với một item. Đây là điểm khác biệt quan trọng giữa task thường và task lặp:

```yaml
---
- name: Kiểm tra các đường dẫn cấu hình trên Linux
  hosts: web
  gather_facts: false
  tasks:
    - name: Đọc trạng thái nhiều đường dẫn
      ansible.builtin.stat:
        path: "{{ item }}"
      loop:
        - /etc/hosts
        - /etc/passwd
        - /etc/myapp/missing.conf
      register: file_checks

    - name: Hiển thị từng kết quả kiểm tra
      ansible.builtin.debug:
        msg: "{{ item.item }}: exists={{ item.stat.exists | default(false) }}"
      loop: "{{ file_checks.results }}"
      loop_control:
        label: "{{ item.item }}"
```

Ví dụ hình dạng dữ liệu trả về, đã rút gọn:

```yaml
file_checks:
  changed: false
  failed: false
  results:
    - item: /etc/hosts
      changed: false
      stat: {exists: true}
    - item: /etc/passwd
      changed: false
      stat: {exists: true}
    - item: /etc/myapp/missing.conf
      changed: false
      stat: {exists: false}
```

Ở vòng lặp thứ hai, `item` chính là **một kết quả của vòng lặp trước**; `item.item` chứa đường dẫn gốc, còn `item.stat.exists` chứa thuộc tính từ module. Không dùng `file_checks.stat.exists` vì kết quả của từng lần chạy nằm trong `results`.

Nếu task vòng lặp có `when` và một số item bị bỏ qua, kết quả từng item có thể chứa `skipped: true` mà thiếu `stat`. Lọc trước khi đọc:

```yaml
- name: Chỉ hiện những item thực sự được kiểm tra
  ansible.builtin.debug:
    msg: "{{ item.item }}: {{ item.stat.exists | default(false) }}"
  loop: "{{ file_checks.results }}"
  loop_control:
    label: "{{ item.item }}"
  when: not (item.skipped | default(false))
```

Ở cấp ngoài, `file_checks.changed`/`failed` tóm tắt toàn bộ vòng lặp: nếu ít nhất một item thay đổi hoặc thất bại thì trạng thái tổng thể có thể phản ánh điều đó; `skipped` tổng thể thông thường chỉ true khi **mọi item** đều bị bỏ qua. Để xác định chính xác item có vấn đề, luôn duyệt `results`.

## 10. register với until và retries

Đối với dịch vụ khởi động chưa kịp, bạn có thể dùng `until` để kiểm tra lặp lại:

```yaml
- name: Chờ ứng dụng trả HTTP 200 ở endpoint sức khỏe
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    timeout: 5
  register: health_result
  until: health_result.status | default(0) == 200
  retries: 5
  delay: 3

- name: Ghi nhận số lần thử của health check
  ansible.builtin.debug:
    msg: "Số lần thử: {{ health_result.attempts | default(1) }}"
```

Khi chạy theo cách trên, `uri` được thực thi **trên managed node**; địa chỉ `127.0.0.1` là loopback của node đó. Muốn kiểm tra từ control node phải thiết kế `delegate_to` và quyền mạng phù hợp. Sau khi kết thúc, `health_result` chứa kết quả cuối cùng và thường có `attempts`. `register` chỉ giữ kết quả; chính `until`, `retries` và `delay` tạo hành vi thử lại.

Task vẫn có thể thất bại nếu hết số lần thử mà điều kiện chưa đạt. Nếu cần xử lý thất bại, dùng luồng lỗi như phần 7. Khi chạy check mode, kiểm tra khả năng hỗ trợ của từng module; không cho rằng mọi health check đều thực sự chạy trong chế độ đó.

## 11. Phạm vi của registered variable

Registered variable là **biến gắn với host**, tồn tại trong bộ nhớ trong phần còn lại của một lần chạy playbook, kể cả play sau trên cùng host. Nó không tự trở thành biến chung cho toàn inventory và không được tự động cache để dùng ở lần chạy `ansible-playbook` sau.

```mermaid
flowchart TB
    P["Một play có register: config_stat"] --> H1["web01"]
    P --> H2["web02"]
    H1 --> R1["config_stat của web01<br/>stat.exists=true"]
    H2 --> R2["config_stat của web02<br/>stat.exists=false"]
```

| Trường hợp | Điều cần nhớ |
| --- | --- |
| Task chạy trên nhiều host | Mỗi host có giá trị `config_stat` của riêng nó |
| Task đăng ký lại cùng tên trên cùng host | Giá trị trước có thể bị ghi đè |
| Play kế tiếp cùng lần chạy | Có thể dùng biến đã đăng ký trên host tương ứng nếu chưa bị ghi đè |
| Chạy playbook mới | Không tự có lại registered variable của lần trước |
| Đọc kết quả host khác qua `hostvars` | Chỉ hợp lệ khi kết quả của host đó đã sẵn có và được phép truy cập |
| Task dùng `delegate_to` | Task có thể chạy ở node khác nhưng kết quả đăng ký thông thường thuộc ngữ cảnh host gốc; cần phân biệt với `delegate_facts` |

So sánh:

- **`vars` / inventory variables:** giá trị do người viết hoặc nguồn inventory khai báo, phù hợp cho cấu hình mong muốn.
- **`register`:** kết quả một task vừa thực hiện, phù hợp cho quan sát trạng thái và quyết định theo kết quả.
- **`ansible.builtin.set_fact`:** tạo biến cho host từ biểu thức được tính ở thời điểm chạy.
- **`ansible_facts`:** các facts do Ansible thu thập hoặc module cung cấp; có cơ chế cache riêng khi được cấu hình, khác với `register`.

Khi chỉ cần đọc kết quả một module, dùng `register` trực tiếp. Dùng `set_fact` khi có nhu cầu chuyển đổi thành biến khác có ý nghĩa nghiệp vụ hoặc cấu trúc rõ ràng.

## 12. Debug kết quả mà không tiết lộ bí mật

Trong môi trường thực hành:

```yaml
- name: Xem nội dung kết quả đã đăng ký
  ansible.builtin.debug:
    var: nginx_config_stat
```

Với `debug: var`, không cần viết `{{ nginx_config_stat }}`. Trong môi trường vận hành, tốt hơn chỉ hiển thị thông tin cần thiết:

```yaml
- name: Hiển thị duy nhất trạng thái tồn tại của file
  ansible.builtin.debug:
    msg: "exists={{ nginx_config_stat.stat.exists | default(false) }}"
```

Không in nguyên biến đăng ký khi module trả về token, mật khẩu, thông tin khách hàng, nội dung nhạy cảm hoặc tham số API. `no_log: true` hạn chế ghi log của task nhạy cảm, **nhưng nếu bạn cố ý in biến đã register ở task sau, bí mật vẫn có thể lộ**. Giữ dữ liệu nhạy cảm trong Vault/secret manager và kiểm soát quyền đọc log CI. `loop_control.label` chỉ làm gọn log, không phải cơ chế che mật khẩu.

## 13. Sai sót thường gặp

| Dấu hiệu | Nguyên nhân | Cách kiểm tra/sửa |
| --- | --- | --- |
| `'dict object' has no attribute 'stdout'` | Module không có `stdout`, task bị skip hoặc lỗi kiểu khác | Xem Return Values, dùng `is defined`/`default(...)` |
| `'check_result' is undefined` | Task đăng ký chưa chạy, bị lọc tags, hoặc đang ở host khác | Kiểm tra thứ tự và scope; dùng `check_result is defined` |
| `result.rc` gây lỗi sau `when` | Task bị skip nên không có `rc` | Kiểm tra `result is not skipped` trước |
| Task báo lỗi nhưng nhánh `is failed` không chạy | Host đã dừng do lỗi ở task trước | Dùng `block/rescue` hoặc cơ chế tiếp tục có chủ đích |
| `stdout` rỗng dù có thông báo | Chương trình ghi sang `stderr` | Đọc cả `rc`/`stderr` |
| `file_checks.stat.exists` không tồn tại | Kết quả task có loop nằm trong `results` | Duyệt `file_checks.results` |
| Lệnh kiểm tra luôn báo changed | `command`/`shell` không tự biết trạng thái idempotent | Dùng module chuyên dụng hoặc `changed_when: false` khi chỉ đọc |
| Dữ liệu sai host | Nhầm registered variable là biến chung | Kiểm tra `inventory_hostname`, `run_once` và delegation |
| Log bị lộ secret | In nguyên kết quả/loop item chứa secret | Dùng `no_log` đúng chỗ, giới hạn `debug` và quản trị log |

Khi điều kiện dựa trên `register` không hoạt động, hãy kiểm tra theo thứ tự **task có được thực thi không → module trả về gì → biến tồn tại trên host nào → biểu thức đọc đúng trường và kiểu dữ liệu không**. Đừng sửa điều kiện Jinja2 trước khi xác nhận dữ liệu đầu vào.

## 14. Bài tập tự kiểm chứng

Thực hành trên managed node Linux đã được cấp quyền, dùng inventory của môi trường thử nghiệm:

1. **File hiện có:** dùng `stat` kiểm tra `/etc/hosts`, đăng ký `hosts_file_info`, in `hosts_file_info.stat.exists`.
2. **File không có:** đổi đường dẫn sang một file giả định chưa tồn tại; dùng `when` thông báo phù hợp hoặc `fail` nếu đó là file bắt buộc.
3. **Kết quả command:** chạy `/usr/bin/id` với `changed_when: false`, đăng ký `identity_result` và in `rc`, `stdout`.
4. **Task skipped:** thêm `when: false` ở task có register và kiểm tra `result is skipped`. Giải thích vì sao không được mặc định truy cập `rc`.
5. **Vòng lặp:** dùng `stat` kiểm tra ba đường dẫn, duyệt `file_checks.results` và hiển thị từng `item.item` cùng `item.stat.exists`.
6. **Thử lại:** dùng `uri` với `until` để kiểm tra một health endpoint thử nghiệm, quan sát `attempts`.
7. **An toàn log:** thay `debug: var` hiển thị toàn bộ kết quả bằng một dòng chỉ chứa thông tin cần thiết; giải thích cách bảo vệ secret nếu module có token.

**Tiêu chí hoàn thành:** bạn xác định đúng cấu trúc return của ít nhất hai module, dùng `register` để quyết định task tiếp theo, xử lý skipped/failed mà không đọc field thiếu, và giải thích được khác biệt giữa `result` của task đơn với `results` của task có loop.

## 15. Ghi chú về phiên bản Ansible mới

Cú pháp `register: ten_bien` được dùng rộng rãi. Từ **ansible-core 2.21**, tài liệu còn giới thiệu *register projections*: đăng ký nhiều biến bằng một mapping và dùng biến task ngầm định `_task`. Đây là tính năng bổ sung, chỉ dùng sau khi xác nhận control node hỗ trợ.

```yaml
# Ví dụ dành cho ansible-core 2.21 trở lên
- name: Đọc tên tài khoản đang chạy
  ansible.builtin.command:
    cmd: id -un
  changed_when: false
  register:
    command_result: _task.result
    account_name: _task.result.stdout | trim
```

Trong mapping `register`, giá trị là **biểu thức Jinja2 không có `{{ ... }}`**. `_task` là biến dành riêng của Ansible; không tự khai báo biến mới trùng tên. Nếu cần tính tương thích với các phiên bản cũ, tiếp tục dùng dạng `register: command_result` rồi xử lý `command_result.stdout | trim` ở task sau.

```bash
ansible --version
ansible-doc ansible.builtin.command
```

## Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): registered variables, phạm vi theo host và vòng đời dữ liệu.
- [Ansible — Common Return Values](https://docs.ansible.com/projects/ansible/latest/reference_appendices/common_return_values.html): các trường chung và phần return riêng của module.
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when`, kiểm tra trạng thái `changed`/`failed`/`skipped`/`succeeded`.
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): `register` với `results` và `until`/`attempts`.
- [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `changed_when`, `failed_when`, `ignore_errors`.
- [Ansible — stat module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): metadata file và `stat.exists`.
- [Ansible — debug module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html): cách sử dụng `var` và `msg`.
