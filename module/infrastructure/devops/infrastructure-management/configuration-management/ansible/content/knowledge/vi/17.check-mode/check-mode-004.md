# Phân biệt --syntax-check với xác minh hành vi thực tế

## 1. Mục tiêu bài học

Một playbook Ansible có thể **đúng cú pháp YAML nhưng vẫn triển khai sai**: inventory chọn nhầm host, biến Jinja2 tạo ra đường dẫn không mong muốn, tài khoản không có quyền, module không hỗ trợ tham số, dịch vụ không khởi động hoặc cấu hình mới khiến ứng dụng trả lỗi. Ngược lại, một lần chạy thành công trên localhost cũng chưa đủ chứng minh playbook an toàn khi chạy trên hàng trăm máy khác nhau.

Bài học thuộc chương **Chế độ kiểm tra** trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Nội dung kết nối inventory, connection, playbook, modules, biến Jinja2, roles và collections với quy trình kiểm tra trước khi áp dụng thay đổi lên hạ tầng.

Sau bài này, bạn có thể:

1. Giải thích chính xác `ansible-playbook --syntax-check` kiểm tra những gì và không kiểm tra những gì.
2. Phân biệt `--syntax-check`, `--list-hosts`, `--list-tasks`, `--check` và `--diff`.
3. Dùng `assert`, `validate`, health check và kiểm thử trên môi trường thử nghiệm để xác minh hành vi.
4. Nhận biết giới hạn của check mode, module không hỗ trợ check mode và các task phụ thuộc vào kết quả runtime.
5. Xây dựng quy trình kiểm tra theo nhiều lớp, tăng dần mức độ gần với production.
6. Đọc kết quả và quyết định khi nào được phép chuyển sang bước triển khai tiếp theo.

**Nguyên tắc:** mỗi phép kiểm tra chỉ cung cấp một loại bằng chứng. Không dùng một kết quả `syntax-check` thành công để kết luận rằng playbook sẽ kết nối được, dữ liệu đúng hoặc ứng dụng hoạt động.

## 2. Các lớp kiểm tra và câu hỏi mà chúng trả lời

| Lớp | Công cụ/biện pháp | Câu hỏi chính | Có chạy thay đổi thật? |
| --- | --- | --- | --- |
| 1. Phân tích cú pháp | `--syntax-check` | Playbook có thể được parse và cấu trúc cơ bản có hợp lệ không? | Không chạy các task triển khai |
| 2. Phạm vi thực thi | `--list-hosts`, `--list-tasks`, `ansible-inventory` | Sẽ nhắm host nào, task nào? | Không |
| 3. Chất lượng tĩnh | `ansible-lint`, review, kiểm tra YAML | Có lỗi quy ước, cấu hình dễ gây lỗi hoặc vấn đề có thể phát hiện tĩnh không? | Không thực thi playbook |
| 4. Mô phỏng | `--check`, `--diff` | Module có hỗ trợ dự đoán thay đổi gì? | Không với task được check mode hỗ trợ; không bảo đảm toàn play an toàn tuyệt đối |
| 5. Ràng buộc dữ liệu | `assert`, `validate`, kiểm tra schema | Đầu vào và nội dung cấu hình có đáp ứng hợp đồng đã đặt ra không? | Tùy vị trí và module; validator thường chạy kiểm tra trên file tạm |
| 6. Thực thi thử | Local lab, VM/staging, integration test | Module, quyền, kết nối và ứng dụng có thực sự hoạt động không? | Có thể có thay đổi trong môi trường thử |
| 7. Xác nhận sau triển khai | Health check, metric, log, smoke test | Dịch vụ sau thay đổi có đạt tiêu chí vận hành không? | Có, sau khi thay đổi đã được áp dụng |

Một pipeline tốt không nhất thiết phải chạy mọi lớp cho mọi thay đổi. Nhưng phải chọn bằng chứng phù hợp với **mức tác động, phạm vi host, khả năng rollback và loại module**.

## 3. `--syntax-check` kiểm tra điều gì?

Lệnh:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
```

yêu cầu Ansible đọc playbook và thực hiện kiểm tra cú pháp/cấu trúc trước khi chạy các task. Nó hữu ích để phát hiện sớm các vấn đề như:

- YAML sai thụt lề hoặc mapping/list không hợp lệ.
- Cấu trúc play/task sai định dạng.
- Một số tên keyword hoặc cách khai báo không được Ansible chấp nhận.
- Lỗi parse trong các phần playbook mà Ansible có thể nạp ở bước kiểm tra.
- Một số lỗi tham chiếu role/include/import có thể phát hiện khi Ansible xử lý nội dung liên quan.

Nếu lệnh kết thúc với mã thoát `0`, đó là bằng chứng rằng **bước syntax check đã qua** trong môi trường Ansible hiện tại. Đây chưa phải bằng chứng rằng task sẽ chạy thành công.

### Ví dụ playbook sai cú pháp

```yaml
---
- name: Kiểm tra cấu trúc task
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo thư mục
      ansible.builtin.file:
        path: /tmp/syntax-lab
        state: directory
       mode: '0755'
```

Khóa `mode` bị thụt lề sai so với các tham số khác. Chạy:

```bash
ansible-playbook -i 'localhost,' broken.yml --syntax-check
```

Ansible sẽ báo lỗi parse YAML hoặc cấu trúc tương ứng. Sửa lại:

```yaml
---
- name: Kiểm tra cấu trúc task
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo thư mục
      ansible.builtin.file:
        path: /tmp/syntax-lab
        state: directory
        mode: '0755'
```

Bây giờ cú pháp có thể qua kiểm tra, nhưng **chưa có thư mục nào được tạo** bởi lệnh `--syntax-check`.

### Ví dụ cú pháp đúng nhưng cấu hình có thể sai

```yaml
- name: Tạo thư mục
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    mode: '0755'
```

Cấu trúc trên hợp lệ. Tuy nhiên khi chạy thật có thể thất bại nếu user không có quyền ghi `/opt`. Hoặc task chạy thành công nhưng tạo thư mục ở máy không đúng do inventory/host pattern sai. Đây là các vấn đề thuộc **runtime và phạm vi thực thi**, không phải cú pháp YAML.

## 4. Những điều `--syntax-check` không chứng minh

| Điều cần biết | Vì sao syntax check không đủ? | Cách xác minh phù hợp |
| --- | --- | --- |
| Host có tồn tại và đúng phạm vi không | Parse playbook không chứng minh lựa chọn inventory như mong muốn | `ansible-inventory` và `--list-hosts` |
| SSH/WinRM có kết nối được không | Syntax check không thực hiện phiên kết nối đầy đủ đến từng managed node | `ansible ping`, `wait_for_connection` hoặc chạy task thử |
| Python/interpreter trên managed node có phù hợp không | Không chạy module từ xa để xác nhận runtime | Kiểm tra interpreter và chạy module thử trên host đại diện |
| Biến có giá trị đúng không | Giá trị có thể đến từ inventory, Vault, extra vars hoặc facts chỉ có lúc chạy | `assert`, debug có kiểm soát và kiểm tra nguồn biến |
| Module có chạy được trên OS đó không | Parse không chứng minh gói phụ thuộc, quyền và hành vi module | Chạy module trong lab/staging tương đương |
| File cấu hình có hợp lệ không | YAML của playbook không phải cú pháp của file Nginx/JSON/systemd/application | `validate` hoặc công cụ kiểm tra riêng của ứng dụng |
| Dịch vụ có khởi động và hoạt động không | Không thực thi task restart/reload hay request tới service | Health check, smoke test, log và metric |
| Playbook có idempotent không | Không chạy hai lượt để so sánh trạng thái | Chạy thực trên môi trường thử và chạy lại để quan sát `changed` |
| Tác vụ có tác dụng phụ an toàn không | Không đánh giá API, database hay lệnh ngoài | Test tích hợp, lock/idempotency và review vận hành |
| Secret có bị lộ trong output không | Syntax check không mô phỏng toàn bộ log thực thi | Review `diff`/`no_log`, CI logs và secret handling |

Ngoài ra, các cấu trúc include/vars được giải quyết động ở runtime có thể khiến một số lỗi chỉ xuất hiện khi nhánh thực thi tương ứng được chạy. Kết quả syntax check không thay cho việc kiểm tra mọi inventory, biến và tổ hợp tham số có thể dùng trong môi trường thật.

## 5. Kiểm tra phạm vi trước khi kiểm tra hành vi

Trước khi mô phỏng hoặc chạy task, cần biết play nhắm tới những máy nào. Một playbook đúng cú pháp vẫn có thể tác động nhầm production nếu inventory hoặc host pattern được chọn sai.

### 5.1. Kiểm tra inventory

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --list
```

- `--graph` giúp quan sát nhóm host và quan hệ inventory.
- `--list` hiển thị dữ liệu inventory đã được Ansible xử lý; output có thể chứa địa chỉ, user và biến nhạy cảm nên cần kiểm soát log.

Khi dùng dynamic inventory, kiểm tra nguồn cloud/CMDB, filter và cache theo quy trình riêng. `--list` có thể gọi plugin hoặc API để tạo inventory, nên đây là bước có thể tương tác với nguồn bên ngoài dù chưa chạy task cấu hình.

### 5.2. Kiểm tra host pattern

```bash
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Lệnh này liệt kê host sẽ được chọn theo các play. Đối chiếu kết quả với danh sách đã phê duyệt. Không chạy tiếp khi một nhóm production, database hoặc host ngoài phạm vi xuất hiện ngoài dự kiến.

### 5.3. Kiểm tra task sẽ được nạp

```bash
ansible-playbook -i inventory.ini site.yml --list-tasks
```

Lệnh liệt kê task theo nội dung playbook/role mà Ansible có thể xác định ở giai đoạn đó. Với include động, một số task chỉ được nạp khi runtime có đủ điều kiện/biến, do vậy danh sách không phải luôn là bản đồ đầy đủ của mọi nhánh có thể chạy.

### 5.4. Kết hợp thành preflight

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --list-tasks
```

Ba lệnh này lần lượt kiểm tra parse, phạm vi host và danh sách task có thể liệt kê. Chúng **không sửa cấu hình máy đích**, nhưng việc xử lý inventory động có thể tương tác với API/nguồn inventory như đã nêu.

## 6. `--check` không giống `--syntax-check`

`--check` còn được gọi là **check mode** hoặc chế độ dự đoán. Nó yêu cầu các module hỗ trợ check mode mô phỏng xem có thay đổi cần thực hiện hay không mà không áp dụng thay đổi đó theo hành vi được hỗ trợ.

```bash
ansible-playbook -i 'localhost,' site.yml --check
```

So sánh:

| Thuộc tính | `--syntax-check` | `--check` |
| --- | --- | --- |
| Phân tích YAML/cấu trúc playbook | Có | Có khi playbook được nạp |
| Thực hiện logic task | Không | Có với hành vi check-mode của task/module |
| Kết nối và chạy module từ xa | Không phải xác minh đầy đủ | Có thể cần kết nối và chạy module theo check-mode |
| Dự đoán trạng thái file | Không | Có nếu module hỗ trợ |
| Bảo đảm không mọi tác dụng phụ | Không áp dụng vì task không chạy | Không; module/task không hỗ trợ có thể vẫn gây tác dụng |
| Xác nhận ứng dụng hoạt động | Không | Không |

**Check mode không phải sandbox an toàn tuyệt đối.** Module có thể hỗ trợ đầy đủ, hỗ trợ một phần, hoặc không hỗ trợ. Những task dùng `command`/`shell`, plugin tùy biến, API bên ngoài và logic phụ thuộc biến đăng ký cần được đánh giá cẩn thận. Không giả định mọi task đều không có side effect chỉ vì lệnh có `--check`.

### 6.1. Module hỗ trợ check mode

Các module khai báo trạng thái mong muốn như `ansible.builtin.copy`, `template` và `file` thường có thể dự đoán thay đổi. Ví dụ:

```yaml
- name: Dự đoán tạo thư mục
  ansible.builtin.file:
    path: /tmp/check-mode-lab
    state: directory
    mode: '0755'
```

Chạy `--check` có thể báo task `changed` nếu thư mục chưa tồn tại, dù file system chưa được thay đổi thật. Trên một số task phụ thuộc kết quả task trước, check mode có thể không cung cấp đủ trạng thái giả lập để xác định kết quả tiếp theo.

### 6.2. Module không hỗ trợ hoặc hỗ trợ hạn chế

Một module không hỗ trợ check mode có thể bị bỏ qua trong lần chạy check hoặc không dự đoán tác động như bạn mong đợi. Một module hỗ trợ một phần có thể chỉ kiểm tra được một số trạng thái.

Đọc tài liệu module, đặc biệt phần:

- `Attributes` hoặc thông tin `check_mode`.
- `diff_mode` nếu cần xem khác biệt.
- `Support: full/partial/none` (tùy cách tài liệu hiển thị).
- Tham số riêng và các hạn chế theo OS.

Không có một kết quả check mode duy nhất chứng minh tất cả module trong một playbook được mô phỏng đầy đủ.

## 7. `--diff` chỉ hiển thị khác biệt, không tự biến thành dry run

Dùng:

```bash
ansible-playbook -i inventory.ini site.yml --diff
```

`--diff` yêu cầu module có hỗ trợ trình bày khác biệt giữa trạng thái trước và sau. Nếu không kèm `--check`, playbook vẫn có thể **áp dụng thay đổi thật**.

| Lệnh | Mục đích | Có thay đổi thật? |
| --- | --- | --- |
| `site.yml --diff` | Chạy và hiển thị diff | **Có thể có** |
| `site.yml --check --diff` | Dự đoán và hiển thị diff dự kiến | Không đối với task được check mode hỗ trợ |
| `site.yml --check` | Dự đoán trạng thái, không yêu cầu hiển thị nội dung diff | Không đối với task được hỗ trợ |

Diff có thể tiết lộ nội dung file cũ và mới, bao gồm password/token nếu task không được bảo vệ. Với task nhạy cảm, cân nhắc `diff: false` và `no_log: true` ở cấp task, kiểm tra log của controller/CI và tránh in registered results có secret.

**Không bật `--diff` toàn cục một cách tùy tiện** trên playbook chứa credential, private key, file Vault đã render hoặc cấu hình nội bộ nhạy cảm.

## 8. Vì sao check mode đôi khi không mô phỏng được chuỗi task?

Ví dụ:

```yaml
---
- name: Ví dụ phụ thuộc kết quả runtime
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo dữ liệu demo
      ansible.builtin.command:
        argv:
          - /usr/bin/printf
          - '{"ready": true}\n'
      register: generated
      changed_when: false

    - name: Kiểm tra dữ liệu vừa tạo
      ansible.builtin.assert:
        that:
          - (generated.stdout | from_json).ready
```

Ở lần chạy thật, task đầu có thể tạo `stdout` để task sau kiểm tra. Trong check mode, `command` có thể không chạy như thường lệ; biến `generated.stdout` có thể không có hoặc không phản ánh dữ liệu thật. Do vậy task `assert` sau đó có thể skip, fail vì undefined hoặc không chứng minh được logic runtime như mong muốn.

Đây là ví dụ minh họa hạn chế của việc phụ thuộc vào dữ liệu sinh ra từ task không được thực thi trong check mode. Cách giải quyết:

- Kiểm tra độc lập biểu thức và dữ liệu đầu vào bằng fixture xác định.
- Dùng `assert` để kiểm tra những biến đã có và hợp lệ.
- Kiểm thử chuỗi task thực tế trên localhost/staging.
- Không tự thêm default làm cho mọi giá trị thiếu thành hợp lệ; điều đó có thể che lỗi.

Có thể dùng `check_mode` trong task để phát hiện hiện tại Ansible đang chạy mô phỏng hay thực thi bình thường; module có thể có logic riêng phù hợp từng chế độ.

## 9. Dùng `assert` để xác minh hợp đồng dữ liệu

`--syntax-check` không kiểm tra nội dung biến có đúng ý nghĩa hay không. `ansible.builtin.assert` giúp dừng play sớm nếu điều kiện tiên quyết không đạt.

Ví dụ:

```yaml
---
- name: Kiểm tra biến trước khi triển khai
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_port: "8080"
    app_name: "catalog"

  tasks:
    - name: Xác nhận tên ứng dụng
      ansible.builtin.assert:
        that:
          - app_name is string
          - (app_name | trim | length) > 0
        fail_msg: "app_name phải là chuỗi không rỗng"

    - name: Xác nhận cổng là số hợp lệ
      ansible.builtin.assert:
        that:
          - app_port is string
          - app_port is match('^[0-9]+$')
          - (app_port | int) >= 1
          - (app_port | int) <= 65535
        fail_msg: "app_port phải là số nguyên từ 1 đến 65535"
```

`assert` chạy trong quá trình thực thi task; `--syntax-check` không đánh giá các điều kiện trên dữ liệu runtime. Khi chạy bằng `--check`, assert vẫn có thể được thực hiện nếu biến cần thiết đã có, nhưng không chứng minh các task tạo ra dữ liệu trong runtime sẽ thành công.

Với biến đến từ inventory, Vault, API hoặc extra vars, cần xác định nguồn và tính ưu tiên biến theo quy tắc Ansible; không chỉ kiểm tra tên biến đã tồn tại.

## 10. Xác minh cấu hình bằng validator thực của ứng dụng

Một file cấu hình có thể là YAML/JSON hợp lệ nhưng không đáp ứng schema ứng dụng. Nên dùng validator chuyên biệt khi module hỗ trợ.

Ví dụ template Nginx:

```yaml
- name: Cài Nginx config sau khi test cú pháp
  ansible.builtin.template:
    src: templates/nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    owner: root
    group: root
    mode: '0644'
    validate: '/usr/sbin/nginx -t -c %s'
  become: true
  notify: Reload nginx
```

`validate` của `copy`/`template` đưa đường dẫn file tạm vào vị trí `%s` và chạy chương trình kiểm tra trên **managed node**. Nếu validator thất bại, nội dung mới không được thay thế vào đích theo quy trình của module. Lệnh validator phải có trên máy đích và không được giả định có shell expansion, pipe hoặc redirection như bash.

Validator chứng minh đúng phần nó kiểm tra, ví dụ cú pháp Nginx. Nó chưa chắc chứng minh kết nối upstream, chứng thư, quyền đọc file include hoặc request thật sẽ thành công. Cần bổ sung integration/health check phù hợp.

## 11. Thực hành: một quy trình kiểm tra tăng dần trên localhost

Lab này dùng module `debug`, `assert` và `copy` trên `localhost`. File ghi thử là `/tmp/ansible-check-mode-lab.txt`, không chứa secret; không restart dịch vụ và không cần SSH đến máy khác.

Tạo file `check-mode-lab.yml`:

```yaml
---
- name: Thực hành phân biệt syntax check và runtime
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: catalog
    app_port: "8080"
    lab_path: /tmp/ansible-check-mode-lab.txt

  tasks:
    - name: Xác nhận biến trước khi dùng
      ansible.builtin.assert:
        that:
          - app_name is string
          - app_name | length > 0
          - app_port is match('^[0-9]+$')
          - (app_port | int) >= 1
          - (app_port | int) <= 65535

    - name: Tạo file cấu hình lab
      ansible.builtin.copy:
        dest: "{{ lab_path }}"
        content: |
          app={{ app_name }}
          port={{ app_port | int }}
        mode: '0600'
      register: config_file

    - name: Xác minh kết quả sau khi ghi
      ansible.builtin.assert:
        that:
          - config_file is succeeded
          - config_file.dest == lab_path

    - name: Báo trạng thái task
      ansible.builtin.debug:
        msg:
          - "changed={{ config_file.changed }}"
          - "destination={{ config_file.dest }}"
```

### 11.1. Kiểm tra cú pháp trước

```bash
ansible --version
ansible-playbook -i 'localhost,' check-mode-lab.yml --syntax-check
```

Lệnh không tạo file lab. Nếu cú pháp sai, dừng và sửa trước khi tiếp tục.

### 11.2. Xem phạm vi và task

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml --list-hosts
ansible-playbook -i 'localhost,' check-mode-lab.yml --list-tasks
```

Kỳ vọng host được liệt kê là `localhost`; các task là assert, copy, assert và debug. Chưa có file được tạo bởi hai lệnh list này.

### 11.3. Mô phỏng check mode

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml --check
```

`assert` có thể xác minh các biến đã khai báo. `copy` trong check mode dự đoán có thay đổi nếu file chưa tồn tại, nhưng **không ghi file thật** nếu module hỗ trợ check mode. Assert sau copy phụ thuộc vào biến `register` mà copy trả trong chế độ mô phỏng; các trường có thể khác so với chạy thật. Nếu một kiểm tra phụ thuộc vào trạng thái file sau khi ghi, hãy xác minh ở lần chạy runtime riêng.

### 11.4. Mô phỏng kèm diff

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml --check --diff
```

Vì dữ liệu lab không nhạy cảm, có thể quan sát nội dung dự kiến. Không dùng lệnh tương tự trên playbook có secret nếu chưa tắt diff phù hợp.

### 11.5. Chạy thật trong môi trường lab

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml
```

Lúc này module `copy` tạo file trong `/tmp`. Hai assert xác minh kết quả runtime và debug báo trạng thái.

Chạy lại:

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml
```

Nếu nội dung và mode đã đúng, `copy` thường báo `ok`/`changed: false`. Đây là một bằng chứng về idempotency trên môi trường lab. Nó không chứng minh cùng kết quả trên một OS khác, tài khoản khác hoặc filesystem khác.

### 11.6. Thử dữ liệu sai

Thay `app_port: "8080"` bằng `app_port: "eight"` rồi chạy lab. Task assert đầu tiên sẽ failed trước khi task copy được thực hiện. Sửa lại dữ liệu hợp lệ sau thử nghiệm.

Điều này chứng minh `assert` có thể chặn đầu vào không đáp ứng hợp đồng. Nó khác `syntax-check`: cả hai cùng có ích nhưng kiểm tra hai lớp khác nhau.

## 12. Kiểm thử thực tế cho playbook nhiều host

Sau lab localhost, cần kiểm thử trên môi trường gần với production hơn:

1. **Chọn host đại diện:** có OS, phiên bản package, connection, user và quyền tương đương nhóm triển khai.
2. **Dùng inventory và biến thực tế:** kiểm tra group_vars/host_vars, extra vars, Vault ID và collections đúng phiên bản.
3. **Chạy preflight:** `--syntax-check`, `--list-hosts`, `--list-tasks` và kiểm tra nguồn inventory.
4. **Chạy check mode:** chỉ xem kết quả như dự đoán của module hỗ trợ; ghi nhận task bị skip hoặc không thể dự đoán.
5. **Chạy staging:** thực thi task trong môi trường có thể khôi phục, quan sát changed, log, handler và dịch vụ.
6. **Kiểm tra sau thay đổi:** xác nhận file, permission, service state, API/health, metrics và log.
7. **Chạy lại:** xem task có idempotent không; thay đổi lặp lại không được tạo drift hoặc restart vô hạn.
8. **Mở rollout có kiểm soát:** giới hạn host, batch, cửa sổ thay đổi và ngưỡng dừng.

Ví dụ lệnh chọn một host đại diện:

```bash
ansible-playbook -i inventory.ini site.yml --limit app01 --syntax-check
ansible-playbook -i inventory.ini site.yml --limit app01 --list-hosts
ansible-playbook -i inventory.ini site.yml --limit app01 --check
```

Lưu ý: `--limit` ảnh hưởng host được chọn khi chạy playbook; không thay thế review toàn bộ inventory. Khi đã qua staging và được phép triển khai, dùng batch phù hợp và health checks.

## 13. `ansible-lint` và review tĩnh bổ sung

`--syntax-check` không kiểm tra mọi quy ước chất lượng. `ansible-lint` có thể phát hiện một số vấn đề về style, FQCN, task naming, risky shell usage và cấu trúc tùy rule set/version.

Chạy trong project đã cài ansible-lint:

```bash
ansible-lint
```

Hoặc giới hạn file:

```bash
ansible-lint site.yml
```

Kết quả phụ thuộc phiên bản ansible-lint, cấu hình project, profile và rule được bật. Không nên tắt hàng loạt rule khi gặp cảnh báo; hãy hiểu nguyên nhân và điều chỉnh có chủ đích.

Review thủ công vẫn cần thiết với:

- Host pattern và biến có thể mở rộng ngoài phạm vi dự kiến.
- `become`, quyền file và secret handling.
- Task `command`/`shell` có tác dụng phụ hoặc không idempotent.
- Handler có thể restart nhiều service hoặc ảnh hưởng quorum.
- Điều kiện `when`, loops và retry có thể bỏ qua hoặc nhân tác động.
- Các task không hỗ trợ check mode hoặc dựa vào dữ liệu runtime.
- `run_once`, `serial`, delegation và tác dụng phụ ở hệ thống bên ngoài.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế | Cách khắc phục |
| --- | --- | --- |
| Syntax check qua nghĩa playbook chạy được | Chỉ parse/cấu trúc; runtime, quyền, kết nối chưa được xác nhận | Chạy thêm inventory, check mode và staging |
| Check mode giống sandbox | Module không hỗ trợ hoặc task ngoài Ansible vẫn có thể có tác dụng | Đọc check_mode support và kiểm thử riêng |
| Có `--diff` là không thay đổi gì | Diff không tự dry-run; thiếu `--check` vẫn có thể thay file thật | Dùng `--check --diff` có kiểm soát |
| Một task báo changed trong check mode nghĩa là đã đổi file | Đây là dự đoán | Chạy thật trong lab/staging để xác nhận |
| Tất cả module đều hỗ trợ check mode | Support có thể full/partial/none | Tra tài liệu module cụ thể |
| Assert pass nghĩa dịch vụ khỏe | Assert chỉ kiểm tra biểu thức/dữ liệu được đưa vào | Gọi health endpoint hoặc smoke test |
| JSON/YAML syntax đúng nghĩa cấu hình đúng | Chưa xác nhận schema và ngữ nghĩa ứng dụng | Dùng validator chuyên biệt và integration test |
| Chạy thành công lần đầu nghĩa idempotent | Cần chạy lại và so sánh kết quả | Chạy ít nhất hai lượt trên staging |
| Chỉ cần test localhost là đủ | Môi trường OS, quyền, network và service có thể khác | Kiểm thử host đại diện và staging tương đương |
| Log diff không chứa secret vì dùng Vault | Template được render thành plaintext ở runtime | `diff: false`, `no_log: true` và kiểm soát output |

## 15. Bài tập vận dụng có đáp án

### Bài 1. Phân biệt cú pháp và quyền

Playbook sau qua `--syntax-check` nhưng khi chạy thật lỗi permission:

```yaml
- name: Tạo thư mục ứng dụng
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
```

**Câu hỏi:** Vì sao? Bổ sung cách xác minh.

**Đáp án:** cú pháp đúng không chứng minh user có quyền ghi `/opt`. Cần kiểm tra connection user, quyền filesystem và có thể dùng `become: true` theo chính sách. Thực thi trên staging/host đại diện để xác nhận.

### Bài 2. Chọn lệnh kiểm tra phù hợp

Bạn cần biết playbook sẽ chọn những host nào, chưa cần chạy task.

**Đáp án:** dùng `ansible-playbook site.yml --list-hosts` và đối chiếu inventory; `--syntax-check` trả lời câu hỏi parse, không phải danh sách host.

### Bài 3. Check mode dự đoán changed

`copy` báo changed trong `--check` vì file chưa có. File có được tạo không?

**Đáp án:** không, nếu module hỗ trợ check mode như dự kiến. `changed` ở đây là dự đoán trạng thái sau nếu chạy thật, không phải bằng chứng file đã được ghi.

### Bài 4. Tại sao diff có thể thay đổi thật?

Bạn chạy:

```bash
ansible-playbook -i inventory.ini site.yml --diff
```

**Đáp án:** `--diff` chỉ yêu cầu hiển thị khác biệt, không tự bật check mode. Playbook vẫn có thể thực hiện thay đổi; dùng `--check --diff` khi cần mô phỏng và module hỗ trợ.

### Bài 5. Một assert pass có đủ không?

Task assert xác nhận `app_port` trong dải 1–65535, nhưng application không bind được port.

**Đáp án:** assert đã kiểm tra miền số theo điều kiện viết ra; nó không kiểm tra port có bị chiếm, quyền bind, firewall hoặc service startup. Cần kiểm thử ứng dụng và health check sau triển khai.

### Bài 6. Chuỗi task phụ thuộc register

Task `command` tạo stdout, task sau parse JSON. Khi chạy `--check`, task sau lỗi biến undefined. Vì sao?

**Đáp án:** command có thể không được thực thi trong check mode, nên `register` không có dữ liệu runtime như lần chạy thật. Cần kiểm tra fixture đầu vào riêng và chạy chuỗi task trên staging/local lab.

### Bài 7. Chọn bằng chứng cho file cấu hình

Bạn cần chắc file Nginx mới có cú pháp hợp lệ trước khi đặt vào đích.

**Đáp án:** dùng `validate` trên task `template`/`copy` với lệnh `nginx -t` trỏ vào `%s`; sau đó reload theo handler và kiểm tra health. `--syntax-check` chỉ kiểm tra cú pháp playbook, không kiểm tra nội dung Nginx.

### Bài 8. Vì sao cần chạy lần hai?

Playbook copy file chạy thành công lần đầu. Có thể kết luận idempotent không?

**Đáp án:** chưa. Chạy lại trên cùng trạng thái và xem có báo changed ngoài dự kiến hay không. Kiểm tra thêm handler, service và tài nguyên bên ngoài để xác định có tác dụng phụ lặp không.

### Checklist tự đánh giá

- [ ] Tôi hiểu `--syntax-check` chỉ xác minh parse/cấu trúc cơ bản, không chạy task.
- [ ] Tôi kiểm tra inventory và host pattern trước khi chạy.
- [ ] Tôi phân biệt `--check` với `--diff` và không dùng diff một mình như dry run.
- [ ] Tôi tra check-mode support của module trước khi tin vào kết quả dự đoán.
- [ ] Tôi dùng `assert` để kiểm tra dữ liệu và `validate` để kiểm tra file theo công cụ thật.
- [ ] Tôi kiểm tra kết nối, quyền, OS và dependency bằng staging hoặc host đại diện.
- [ ] Tôi xác minh dịch vụ sau thay đổi bằng health check/log/metric.
- [ ] Tôi chạy lại để quan sát idempotency và kiểm soát secret trong output.

## 16. Tài liệu tham khảo chính thức

1. [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html): tùy chọn `--syntax-check`, `--list-hosts`, `--list-tasks`, `--check` và `--diff`.
2. [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): hành vi check/diff mode, giới hạn và `ansible_check_mode`.
3. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): keyword `check_mode`, `diff` và điều khiển task.
4. [Ansible — Inventory plugins and ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): xem dữ liệu và cấu trúc inventory.
5. [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): xử lý failed/unreachable trong play.
6. [`ansible.builtin.assert` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): xác minh biểu thức và điều kiện dữ liệu.
7. [`ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): `validate` và hỗ trợ check/diff mode.
8. [Ansible Lint documentation](https://docs.ansible.com/projects/lint/): quy tắc kiểm tra tĩnh và cấu hình lint.

**Nguyên tắc áp dụng:** `--syntax-check` trả lời “playbook có thể được parse không?”. `--check` trả lời “những module hỗ trợ dự đoán thay đổi gì?”. Xác minh hành vi thực tế còn cần kiểm tra đúng host, đúng biến, kết nối, quyền, validator, staging và health check. Hãy ghép các lớp bằng chứng phù hợp trước khi mở rộng rollout sang toàn bộ hạ tầng.
