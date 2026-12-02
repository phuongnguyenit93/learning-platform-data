# Hiểu phạm vi mô phỏng của --check theo mức hỗ trợ module

Trước khi triển khai playbook lên nhiều máy, người vận hành cần biết Ansible dự kiến thay đổi những gì. Chế độ **check mode** được kích hoạt bằng tùy chọn dòng lệnh **`--check`**, cho phép một số module đánh giá trạng thái hiện tại và dự đoán thay đổi mà không áp dụng thay đổi đó lên managed node.

Tuy nhiên, check mode **không phải bản sao hoàn chỉnh của lần chạy thật và cũng không phải sandbox bảo đảm không có side effect**. Mức mô phỏng phụ thuộc từng module, từng task và dữ liệu có sẵn ở thời điểm chạy. Có module hỗ trợ đầy đủ, có module chỉ hỗ trợ một phần, có module không hỗ trợ. Task phụ thuộc kết quả của task trước có thể bị skip hoặc đưa ra nhánh điều kiện khác vì trạng thái dự đoán không giống dữ liệu thực thi.

Bài này thuộc chương **Chế độ kiểm tra** của module Ansible, tập trung vào cách đọc đúng phạm vi mô phỏng của `--check` theo mức hỗ trợ module. Bạn sẽ biết cách kết hợp check mode với diff mode, hiểu `register`, `when`, handler, `check_mode` ở cấp task và kiểm tra trên lab trước khi mở rộng rollout. Mục tiêu là dùng kết quả mô phỏng như một tín hiệu review hữu ích, đồng thời nhận diện rõ những phần vẫn cần xác minh bằng lần chạy có kiểm soát.

## 1. Check mode là gì?

Chạy playbook với:

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Ansible đặt lần chạy vào **check mode**. Các module có hỗ trợ chế độ này có thể kiểm tra trạng thái hiện tại rồi dự đoán task có tạo thay đổi hay không. Ví dụ, module `ansible.builtin.copy` có thể so sánh nội dung nguồn với file đích và báo rằng nó sẽ thay đổi file nếu chạy thật.

Một kết quả mô phỏng có thể trông như:

```text
TASK [Tao file cau hinh]
changed: [web01]

PLAY RECAP
web01 : ok=1 changed=1 unreachable=0 failed=0
```

Trong check mode, `changed` ở đây có nghĩa **module dự đoán có thay đổi nếu áp dụng**, không có nghĩa file đã được ghi thành công trên hệ thống. Cần đọc output cùng với tên module, hỗ trợ check mode và điều kiện task.

### 1.1. Check mode hữu ích cho việc gì?

- Ước lượng task quản lý trạng thái nào có khả năng thay đổi.
- Phát hiện một số lỗi cấu hình, tham số, đường dẫn hoặc dữ liệu đầu vào trước khi chạy thật.
- Xem phạm vi thay đổi dự kiến khi kết hợp `--diff`.
- Thu hẹp rollout bằng `--limit` để review một nhóm hoặc một host trước.
- Hỗ trợ quy trình pull request, phê duyệt thay đổi và kiểm tra hạ tầng định kỳ.

### 1.2. Check mode không bảo đảm điều gì?

- Không bảo đảm mọi task đều được thực thi và mô phỏng đầy đủ.
- Không bảo đảm mọi biểu thức `when` nhìn thấy kết quả tương tự lần chạy thật.
- Không chứng minh một service sẽ khởi động, ứng dụng sẽ hoạt động hoặc API sẽ trả kết quả đúng.
- Không bảo đảm không có side effect từ module, lookup, plugin hoặc task bị buộc chạy thật.
- Không thay thế kiểm tra quyền, kết nối, kiểm thử trên môi trường staging và phương án rollback.
- Không tự xác nhận nội dung bí mật an toàn để hiển thị trong diff hoặc log.

**Cách hiểu đúng:** `--check` là một chế độ chạy có hành vi mô phỏng theo khả năng của từng thành phần Ansible. Kết quả giúp review, nhưng cần xem chính xác task nào đã được mô phỏng, task nào bị bỏ qua và task nào vẫn cần kiểm tra riêng.

## 2. Cách bật check mode và giới hạn phạm vi chạy

### 2.1. Bật từ dòng lệnh

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Có thể kết hợp với giới hạn host:

```bash
ansible-playbook -i inventory.ini site.yml \
  --limit web01 --check
```

`--limit` chỉ thu hẹp tập host mà playbook áp dụng. Nó không làm tăng mức hỗ trợ check mode của module.

### 2.2. Kết hợp syntax-check và list-hosts

Hai lệnh sau phục vụ mục tiêu khác với check mode:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

- `--syntax-check` kiểm tra cú pháp và một số vấn đề cấu trúc của playbook.
- `--list-hosts` liệt kê host mà playbook chọn.
- `--check` chạy playbook theo chế độ mô phỏng mà module hỗ trợ.

Không lệnh nào trong ba lệnh này chứng minh ứng dụng sau triển khai hoạt động đúng. Một quy trình review thường dùng cả ba để kiểm tra những khía cạnh khác nhau.

### 2.3. Kiểm tra cấu hình hiệu lực

Có thể xem cấu hình Ansible đang dùng:

```bash
ansible --version
ansible-config dump --only-changed
```

Đặc biệt khi chạy trong CI hoặc Execution Environment, hãy xác nhận đúng phiên bản `ansible-core`, inventory, plugin và cấu hình đang được dùng. Kết quả local của máy phát triển có thể khác runner của pipeline.

## 3. Mức hỗ trợ check mode của module

Ansible mô tả khả năng hỗ trợ check mode trong tài liệu từng module. Về thực hành, hãy phân biệt ba nhóm:

| Mức hỗ trợ | Hành vi | Cách đọc kết quả |
| --- | --- | --- |
| Hỗ trợ đầy đủ hoặc phù hợp với mục đích module | Module có thể kiểm tra trạng thái và dự đoán thay đổi mà không áp dụng thay đổi được quản lý | Kết quả `ok`/`changed` có giá trị dự báo, nhưng vẫn cần xác minh điều kiện thực tế |
| Hỗ trợ một phần | Module chỉ mô phỏng một số trường hợp hoặc dựa vào dữ liệu có sẵn | Đọc ghi chú check mode trong tài liệu; không suy rộng kết quả sang mọi nhánh |
| Không hỗ trợ | Task có thể bị bỏ qua trong check mode hoặc không có dự báo hữu ích | Không thấy task chạy không có nghĩa lần chạy thật không làm gì |

Tài liệu module thường ghi mục **Check mode** hoặc `check_mode`. Tùy phiên bản, module có thể đánh dấu khả năng hỗ trợ là `full`, `partial` hoặc `none`. Luôn tra cứu phiên bản đang cài.

### 3.1. Các module quản lý trạng thái thường có ích trong check mode

Các module như:

- `ansible.builtin.copy`
- `ansible.builtin.template`
- `ansible.builtin.file`
- `ansible.builtin.lineinfile`
- `ansible.builtin.package`
- `ansible.builtin.service` hoặc `ansible.builtin.systemd_service`

thường có khả năng check mode được tài liệu hóa, nhưng không nên giả định mọi tham số và mọi trạng thái đều được mô phỏng giống nhau. Ví dụ, module quản lý file có thể dự đoán cần tạo file, còn module service không thể chứng minh tiến trình thật sẽ khởi động thành công chỉ bằng mô phỏng.

Tra cứu từng module:

```bash
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module ansible.builtin.template
ansible-doc -t module ansible.builtin.service
ansible-doc -t module ansible.builtin.command
```

Đọc phần **Attributes** và ghi chú **check mode** trong output. Không dựa vào trí nhớ rằng một module "thường có hỗ trợ" để kết luận một task cụ thể được mô phỏng đầy đủ.

### 3.2. Module không hỗ trợ hoặc chỉ hỗ trợ một phần

Nếu module không hỗ trợ check mode, task có thể bị skip khi play chạy với `--check`. Nếu module hỗ trợ một phần, nó có thể bỏ qua một hành động hoặc dựa vào dữ liệu hiện tại mà không mô phỏng đầy đủ chuỗi thao tác.

Điều này tạo ra một nguy cơ: output tổng thể có thể có `failed=0`, nhưng một task quan trọng chưa thực sự được kiểm tra. Vì vậy, khi review, hãy nhìn cả danh sách task đã chạy, task skipped và thông báo module; đừng chỉ dựa vào Play Recap.

## 4. Ví dụ quan trọng: command và shell có check mode một phần

`ansible.builtin.command` và `ansible.builtin.shell` không thể nói chung rằng một lệnh bất kỳ an toàn để chạy hay có thể dự đoán side effect của nó. Vì thế, check mode của chúng có giới hạn.

### 4.1. Task command thông thường có thể bị skip

Ví dụ:

```yaml
- name: Chay lenh cap nhat metadata
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-metadata
      - --apply
```

Trong check mode, task command không có thông tin dự đoán phù hợp thường bị bỏ qua vì Ansible không biết lệnh sẽ sửa những gì. Khi chạy thật, chương trình vẫn có thể thực thi và thay đổi hệ thống.

Không được hiểu output `skipping` là chương trình không cần chạy hoặc thao tác không có tác động.

### 4.2. creates và removes hỗ trợ dự đoán một số trường hợp

Module command có thể sử dụng `creates` hoặc `removes` để có tín hiệu trạng thái:

```yaml
- name: Tao marker neu chua ton tai
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - /tmp/ansible-check-demo.marker
    creates: /tmp/ansible-check-demo.marker
```

Khi file `creates` đã tồn tại, Ansible biết lệnh sẽ không cần chạy theo logic của module. Khi file chưa tồn tại, check mode có thể dự đoán task sẽ thay đổi mà không thực thi lệnh tạo file.

Tuy nhiên, `creates` chỉ biểu diễn điều kiện dựa trên sự tồn tại của file; nó không phân tích nội dung marker, không xác nhận file có đúng dữ liệu và không chứng minh chương trình sẽ thành công khi chạy thật.

Tương tự, `removes` cho phép kiểm tra điều kiện dựa trên sự tồn tại của đường dẫn cần xóa. Hãy đọc tài liệu module trước khi dựa vào các điều kiện này trong quy trình quan trọng.

### 4.3. Tránh dùng shell chỉ để có check mode

Nếu có module chuyên dụng quản lý trạng thái, hãy ưu tiên module đó. Ví dụ dùng `ansible.builtin.file` để đảm bảo thư mục tồn tại thường rõ ràng và dễ dự đoán hơn gọi `mkdir -p` bằng shell.

```yaml
- name: Dam bao thu muc ton tai
  ansible.builtin.file:
    path: /opt/demo-api
    state: directory
    mode: "0755"
```

Module chuyên dụng thường mô tả trạng thái mong muốn, có cơ chế idempotence và hỗ trợ check/diff tốt hơn so với lệnh shell tổng quát.

## 5. Check mode ảnh hưởng đến register và when như thế nào?

Một vấn đề tinh tế là task tiếp theo có thể phụ thuộc vào kết quả của task trước. Nếu task trước bị skip hoặc chỉ dự đoán một phần, biến `register` không nhất thiết có cấu trúc và dữ liệu giống lần chạy thật.

Ví dụ:

```yaml
- name: Chay cong cu kiem tra
  ansible.builtin.command:
    argv: [/usr/local/bin/app-check]
  register: app_check

- name: Hien thi neu kiem tra thanh cong
  ansible.builtin.debug:
    msg: "Application passed"
  when: app_check.rc == 0
```

Nếu task command bị skip trong check mode, không thể giả định `app_check.rc` có giá trị như khi chương trình chạy thật. Task debug có thể bị skip hoặc điều kiện không đánh giá được như mong đợi.

### 5.1. Dùng biến ansible_check_mode

Ansible cung cấp biến đặc biệt `ansible_check_mode` để biết playbook có đang ở check mode hay không:

```yaml
- name: Bao cao che do chay
  ansible.builtin.debug:
    msg: >-
      {{ 'Dang check mode' if ansible_check_mode
         else 'Dang chay binh thuong' }}
```

Bạn có thể dùng nó trong điều kiện:

```yaml
- name: Chi chay buoc kiem tra phu khi khong o check mode
  ansible.builtin.command:
    argv:
      - /usr/local/bin/verify-live-state
  when: not ansible_check_mode
  changed_when: false
```

Cần thận trọng: điều kiện `when: not ansible_check_mode` khiến task **không được kiểm tra trong check mode**. Nó có thể phù hợp với bước chỉ có ý nghĩa khi hệ thống đã được thay đổi thật, nhưng không được xem là đã xác minh task đó an toàn hoặc đúng.

### 5.2. Phân nhánh cho check mode

Một số playbook có thể cần thực hiện bước đọc trạng thái thay thế khi ở check mode:

```yaml
- name: Doc trang thai bang command khi chay that
  ansible.builtin.command:
    argv: [/usr/local/bin/app-status, --json]
  register: app_status
  changed_when: false
  when: not ansible_check_mode

- name: Bao cao rang trang thai live chua duoc doc
  ansible.builtin.debug:
    msg: "Check mode: bo qua truy van trang thai phu thuoc thay doi live"
  when: ansible_check_mode
```

Đây là một cách làm rõ giới hạn dữ liệu, không phải mô phỏng thay thế. Nếu task sau cần `app_status`, hãy điều chỉnh logic để không truy cập dữ liệu chưa được tạo trong check mode hoặc cung cấp một dữ liệu đầu vào mô phỏng rõ ràng.

### 5.3. Không đặt default giả để che trạng thái chưa được kiểm tra

Tránh mẫu như:

```yaml
when: app_status.rc | default(0) == 0
```

nếu `rc` chưa có vì task trước bị skip. Mặc định 0 có thể khiến playbook hiểu nhầm "kiểm tra đã thành công". Thay vào đó, kiểm tra `ansible_check_mode`, `is skipped` hoặc điều kiện tồn tại phù hợp; ghi rõ trạng thái chưa được đánh giá.

## 6. Check mode ở cấp task bằng check_mode

Bạn có thể điều chỉnh hành vi check mode cho một task bằng thuộc tính `check_mode`.

### 6.1. Buộc task chỉ chạy theo chế độ mô phỏng

```yaml
- name: Luon mo phong task nay
  ansible.builtin.copy:
    content: "demo\n"
    dest: /tmp/ansible-check-mode.txt
  check_mode: true
```

`check_mode: true` buộc task chạy theo check mode ngay cả khi playbook đang được chạy bình thường. Module vẫn cần hỗ trợ để có thể dự đoán hữu ích; điều này không làm module không hỗ trợ trở nên mô phỏng đầy đủ.

### 6.2. Buộc task chạy thật kể cả khi playbook dùng --check

```yaml
- name: Lay mot thong tin can thiet bang lenh chi doc
  ansible.builtin.command:
    argv: [/usr/bin/hostname]
  register: controller_target_name
  changed_when: false
  check_mode: false
```

`check_mode: false` yêu cầu task này chạy bình thường ngay cả khi toàn playbook được gọi bằng `--check`. Điều đó **có nghĩa task có thể thực thi thật** trong một lượt mà người vận hành tưởng đang chỉ mô phỏng.

Chỉ dùng khi hành động đã được chứng minh là chỉ đọc, có tác động chấp nhận được và thật sự cần để cung cấp dữ liệu cho các task khác. Không đặt `check_mode: false` trên task restart, xóa file, thay đổi tài khoản hoặc lệnh triển khai chỉ để "check mode chạy đủ task".

### 6.3. Bảng quyết định

| Thuộc tính | Tác dụng |
| --- | --- |
| Không khai báo | Tuân theo chế độ chạy chung của playbook |
| `check_mode: true` | Buộc task ở chế độ check |
| `check_mode: false` | Buộc task chạy bình thường, kể cả khi toàn playbook đang `--check` |

Trước khi dùng hai giá trị tường minh, hãy hỏi: task có thể tạo thay đổi không, có đọc secret không, có kết nối ra hệ thống ngoài không và output của nó có được log không?

## 7. Diff mode: xem nội dung thay đổi dự kiến

Tùy chọn **`--diff`** yêu cầu Ansible hiển thị khác biệt cho các module hỗ trợ diff mode. Nó thường hữu ích với module quản lý file như `copy`, `template`, `lineinfile` hoặc những module có khả năng báo diff.

Chạy kết hợp:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

Kết quả có thể thể hiện nội dung hiện tại và nội dung dự kiến. Nhờ vậy, người review kiểm tra được những thay đổi cụ thể thay vì chỉ thấy task có thể `changed`.

### 7.1. Ví dụ template

```yaml
- name: Tao file app.conf tu template
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /tmp/app.conf
    owner: root
    group: root
    mode: "0644"
```

Trong check/diff mode, module có thể render template ở control node, so sánh với file đích trên managed node và hiển thị phần khác biệt nếu module hỗ trợ. Đây là thông tin review hữu ích để xem biến Jinja2 đã tạo cấu hình đúng chưa.

### 7.2. Diff có giới hạn

- Không phải module nào cũng hỗ trợ diff mode.
- Không có diff không đồng nghĩa không có thay đổi.
- Một số module chỉ cung cấp thông tin diff trong một số điều kiện.
- Diff của một file lớn có thể khó review hoặc tạo output rất dài.
- Dữ liệu bí mật có thể xuất hiện trong phần diff nếu không được bảo vệ.

Không dùng `--diff` một cách vô điều kiện trong pipeline có xử lý mật khẩu, token, khóa riêng, connection string hoặc file chứa thông tin nhạy cảm.

### 7.3. Bảo vệ dữ liệu bằng no_log

Ví dụ một task template có thể chứa dữ liệu bí mật:

```yaml
- name: Tao cau hinh co secret
  ansible.builtin.template:
    src: templates/secret-app.conf.j2
    dest: /etc/demo-api/secret-app.conf
    mode: "0600"
  no_log: true
```

`no_log: true` giúp hạn chế output task chứa dữ liệu nhạy cảm. Tuy vậy, cần hiểu chính sách log/callback của môi trường và kiểm thử để chắc chắn dữ liệu không bị in ở một đường khác. Nó không mã hóa file đích; hãy dùng Ansible Vault hoặc secret manager để bảo vệ dữ liệu khi lưu trữ và phân phối.

## 8. Handler trong check mode

Handler được kích hoạt bởi task notify khi task báo changed. Trong check mode, một module có hỗ trợ có thể **dự đoán** changed; do đó handler có thể được notify trong mô phỏng.

Ví dụ:

```yaml
tasks:
  - name: Tao file cau hinh
    ansible.builtin.copy:
      content: "mode=demo\n"
      dest: /tmp/demo.conf
    notify: Simulate reload

handlers:
  - name: Simulate reload
    ansible.builtin.debug:
      msg: "Handler duoc notify"
```

Nếu copy dự đoán file sẽ thay đổi, handler có thể được đưa vào danh sách chờ. Nhưng nếu handler dùng module không hỗ trợ check mode, nó có thể bị skip hoặc không tạo ra dự báo hữu ích.

**Không giả định handler đã restart service thật** chỉ vì output check mode có dòng handler. Hãy phân biệt:

- Task nguồn đã dự đoán changed.
- Handler được notify trong luồng mô phỏng.
- Module của handler có hỗ trợ check mode hay không.
- Lần chạy thật có hoàn tất và service có hoạt động đúng không.

Khi cần kiểm tra service sau thay đổi, chạy thử trên staging/lab và xác minh bằng health check sau khi thực thi thật.

## 9. Những task có thể tạo side effect dù bạn đang review

Check mode không nên được coi là một ranh giới bảo mật tuyệt đối. Một playbook có thể gọi lookup plugin, plugin bên ngoài hoặc task bị ép chạy thật. Những thành phần đó có thể đọc file, kết nối dịch vụ ngoài hoặc thực hiện thao tác không được mô phỏng theo cách bạn kỳ vọng.

### 9.1. Lookup và dữ liệu control node

Các lookup plugin thông thường được thực thi phía control node/Execution Environment. Ví dụ `lookup('ansible.builtin.file', ...)` đọc file cục bộ. Check mode không biến mọi lookup thành thao tác mô phỏng; plugin vẫn có thể được đánh giá để tạo dữ liệu cho task.

Nếu lookup gọi dịch vụ ngoài hoặc đọc secret, kiểm tra quyền, log, network access và thời điểm thực thi của plugin đó.

### 9.2. Command/shell và task bị buộc chạy thật

Task có `check_mode: false` vẫn chạy bình thường trong lượt `--check`. Ngoài ra, một số plugin/action có hành vi riêng. Không suy đoán an toàn chỉ từ việc command line có `--check`.

### 9.3. Những rủi ro khác

- Task có thể đọc file hoặc metadata nhạy cảm rồi đưa vào biến/log.
- Một plugin tùy chỉnh có thể không tuân thủ hành vi mô phỏng mà bạn mong đợi.
- API hoặc dịch vụ ngoài có thể nhận truy vấn/ghi log/đếm request ngay cả khi module chính mô phỏng thay đổi.
- Biến và điều kiện runtime có thể thay đổi nhánh thực thi.
- Module có thể không mô phỏng được tác động phụ của một quy trình nhiều bước.

Vì thế, trước khi chạy `--check`, hãy review playbook, plugin và task có `check_mode: false`; không xem tùy chọn CLI là lớp bảo vệ thay thế cho review quyền và side effect.

## 10. Bài lab: quan sát check mode và diff mode

Lab dùng `localhost` với kết nối local và file trong `/tmp`. Nó giúp xem dự đoán của module `copy` mà không cần VM từ xa.

### 10.1. Cấu trúc dự án

```text
ansible-check-mode-lab/
├── inventory.ini
└── site.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

### 10.2. Playbook site.yml

```yaml
---
- name: Quan sat check mode va diff mode
  hosts: lab
  gather_facts: false

  vars:
    demo_content: |
      application: demo-api
      environment: lab
      port: 8080

  tasks:
    - name: Dam bao file cau hinh co noi dung mong muon
      ansible.builtin.copy:
        dest: /tmp/ansible-check-mode-lab.yml
        content: "{{ demo_content }}"
        mode: "0644"
      register: config_copy
      notify: Simulate reload

    - name: Bao cao che do va ket qua du bao
      ansible.builtin.debug:
        msg:
          check_mode: "{{ ansible_check_mode }}"
          changed_predicted_or_applied: "{{ config_copy.changed | default(false) }}"

  handlers:
    - name: Simulate reload
      ansible.builtin.debug:
        msg: "Handler duoc notify boi task copy"
```

Handler dùng `debug` để minh họa luồng notify; lab không khởi động hoặc reload dịch vụ hệ thống.

### 10.3. Chạy syntax check và check/diff

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff
```

Nếu file đích chưa tồn tại, copy có thể báo dự kiến `changed` và diff thể hiện nội dung dự kiến. Tuy nhiên, task copy không ghi file trong check mode. Handler debug có thể được notify tùy hành vi mô phỏng của module và phiên bản.

Đọc giá trị `check_mode` trong debug: nó cho biết playbook thực sự chạy trong chế độ kiểm tra. Trường `changed_predicted_or_applied` ở đây biểu diễn cờ `changed` mà module trả về trong chế độ hiện hành; khi `--check`, hãy đọc nó như dự báo.

### 10.4. Chạy thật rồi chạy lại

Chạy bình thường:

```bash
ansible-playbook -i inventory.ini site.yml
```

Lần đầu, file được tạo và task copy thường báo changed; handler debug được chạy. Chạy lại lần thứ hai:

```bash
ansible-playbook -i inventory.ini site.yml
```

Nếu nội dung vẫn giống nhau, copy thường báo `changed: false` và handler không chạy. Lúc này bạn có thể chạy lại:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

Nếu trạng thái thật đã khớp, check mode thường dự đoán không cần thay đổi. Như vậy, bạn quan sát được sự khác biệt giữa **dự đoán trước khi áp dụng** và **xác nhận trạng thái đã đạt sau lần chạy thật**.

### 10.5. Thử command có creates

Thêm task:

```yaml
- name: Du doan tao marker neu chua ton tai
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - /tmp/ansible-check-mode-lab.marker
    creates: /tmp/ansible-check-mode-lab.marker
```

Trong check mode, Ansible có thể dự đoán lệnh cần chạy khi marker chưa tồn tại mà không thực hiện `touch`. Chạy thật mới tạo marker. Sau đó check mode có thể nhận biết file đã tồn tại và dự đoán lệnh không cần chạy.

Hãy kiểm tra file bằng `stat` hoặc lệnh chỉ đọc sau lần chạy thật. Không dùng check mode để kết luận chương trình bất kỳ đã thực thi thành công.

## 11. Chẩn đoán khi kết quả mô phỏng khác lần chạy thật

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Task biến mất hoặc bị skipped trong check mode | Module không hỗ trợ check mode hoặc không đủ thông tin mô phỏng | Tra `ansible-doc`, xác định task cần kiểm tra riêng |
| Check mode báo changed nhưng file không đổi | Đây là dự đoán, task không áp dụng thay đổi | Chạy bình thường trong lab/staging rồi xác minh file |
| Task sau báo biến register undefined | Task trước bị skip hoặc kết quả không có trường dự kiến | Rà `when`, kiểm tra `ansible_check_mode`, tránh truy cập field chưa có |
| Nhánh when khác lần chạy thật | Điều kiện dựa trên trạng thái chỉ có sau khi thay đổi thật | Tách bước dự đoán với bước xác minh live; không giả định dữ liệu giống nhau |
| Command không có kết quả check mode | Command/shell không cung cấp đủ `creates`/`removes` hoặc không hỗ trợ mô phỏng đầy đủ | Dùng module idempotent, hoặc thiết kế phép kiểm tra chỉ đọc riêng |
| Service handler không chạy như kỳ vọng | Module handler có mức hỗ trợ check mode khác hoặc task nguồn không báo changed | Tra tài liệu cả module nguồn và handler; thử trong staging |
| Diff trống dù task changed | Module không hỗ trợ diff hoặc không có nội dung diff | Không suy luận không có thay đổi; xem module documentation |
| Diff lộ password/token | Nội dung nhạy cảm được đưa vào output | Hạn chế diff, dùng `no_log`, Vault/secret manager và rà log |
| Check mode vẫn gọi một lệnh | Task có `check_mode: false` hoặc plugin có hành vi riêng | Review tất cả task/plugin được gọi và quyền thực thi |
| Syntax-check đạt nhưng check mode lỗi | Cú pháp hợp lệ nhưng dữ liệu runtime, kết nối hoặc module có vấn đề | Kiểm tra output từng task và môi trường thực thi |
| Check mode đạt nhưng chạy thật thất bại | Mô phỏng không xác minh service, API, permission hoặc side effect hoàn chỉnh | Chạy thử thực tế trên staging, kiểm tra health và log |

### 11.1. Quy trình điều tra

```text
Task có xuất hiện trong output?
          |
          +-- Không --> Kiểm tra when, tags, host pattern
          |             và check-mode support
          |
          v
Module có hỗ trợ check mode?
          |
          v
Kết quả là dự đoán hay trạng thái thật?
          |
          v
register/when/handler có phụ thuộc task bị skip?
          |
          v
Có check_mode: false hoặc plugin side effect?
          |
          v
Đối chiếu lần chạy staging và trạng thái managed node
```

## 12. Quy trình review thay đổi có kiểm soát

Check mode có giá trị nhất khi được đặt trong quy trình nhiều bước:

1. **Xem phạm vi:** xác nhận inventory, nhóm host và `--limit`.
2. **Kiểm tra cấu trúc:** chạy `--syntax-check`; xem `--list-hosts`.
3. **Review mô phỏng:** chạy `--check` để xem module dự đoán task nào changed, skipped hoặc failed.
4. **Review nội dung:** thêm `--diff` với những file không chứa bí mật và module hỗ trợ.
5. **Đọc hỗ trợ module:** xác định task quan trọng nào partial/none, task nào bị buộc chạy thật.
6. **Thử trong staging:** chạy thật với phạm vi hẹp, kiểm tra trạng thái ứng dụng và log.
7. **Rollout có kiểm soát:** dùng `serial`, `--limit`, health check và quy trình rollback.
8. **Xác minh sau áp dụng:** đọc trạng thái file, service, endpoint và kết quả nghiệp vụ.

Lệnh minh họa:

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --limit web01 --check --diff
```

Đường dẫn ở trên là ví dụ cho repository có inventory staging. Hãy thay bằng cấu trúc thực tế của dự án.

### 12.1. Không dùng check mode làm tiêu chuẩn duy nhất để phê duyệt

Một thay đổi có thể cần kiểm tra ở nhiều lớp:

- Cấu hình render có đúng không?
- Module có dự đoán đúng không?
- Service có reload/restart thành công không?
- Endpoint có phản hồi đúng không?
- Metric và log có cho thấy ứng dụng ổn định không?
- Các host còn lại có thể tiếp tục phục vụ khi một batch đang cập nhật không?

Check mode chủ yếu hỗ trợ xem trước phần thay đổi mà Ansible/module biết cách mô phỏng. Các kiểm tra hoạt động của ứng dụng thường cần thực thi trên staging hoặc môi trường thử nghiệm phù hợp.

## 13. Bài tập tự kiểm tra

**Câu 1.** Chạy `--check` và task copy báo changed. File trên managed node đã được ghi chưa?

**Đáp án:** Chưa. `changed` là dự đoán trong check mode, không phải bằng chứng thay đổi đã được áp dụng.

**Câu 2.** Một task command bị skip trong check mode có chứng minh lệnh không cần thiết không?

**Đáp án:** Không. Module có thể không mô phỏng được lệnh. Cần xem hỗ trợ check mode và thiết kế kiểm tra riêng.

**Câu 3.** Vì sao `register` có thể không có `rc` trong check mode?

**Đáp án:** Task trước có thể bị skip hoặc không thực thi module theo cách tạo ra trường `rc`. Task sau phải tính tới trạng thái skipped và mode hiện hành.

**Câu 4.** `check_mode: false` có tác dụng gì khi chạy playbook với `--check`?

**Đáp án:** Buộc task cụ thể chạy bình thường. Task đó có thể tạo thay đổi thật, nên chỉ dùng cho hành động đã được đánh giá an toàn và cần thiết.

**Câu 5.** `--diff` có được bật vô điều kiện cho playbook có secret không?

**Đáp án:** Không. Diff có thể hiển thị dữ liệu nhạy cảm. Cần kiểm soát output, dùng `no_log` phù hợp và tránh diff file bí mật.

**Câu 6.** Nếu handler được notify trong check mode, có thể kết luận service đã restart thành công không?

**Đáp án:** Không. Handler cũng chịu ảnh hưởng check mode và hỗ trợ module; phải xác minh service trong lần chạy thật.

**Câu 7.** `syntax-check`, `check` và `diff` khác nhau thế nào?

**Đáp án:** Syntax-check kiểm tra cấu trúc/cú pháp; check mode mô phỏng task theo mức hỗ trợ; diff mode trình bày khác biệt cho module hỗ trợ.

## 14. Checklist trước khi dựa vào kết quả --check

- [ ] Đã xác minh inventory, host pattern và phạm vi `--limit`.
- [ ] Đã chạy `--syntax-check` và `--list-hosts` riêng.
- [ ] Đã tra mức hỗ trợ check mode của từng module quan trọng bằng tài liệu đúng phiên bản.
- [ ] Đã phân biệt task được mô phỏng, task partial và task skipped.
- [ ] Đã kiểm tra `command`/`shell`, `creates`, `removes` và các task có `check_mode: false`.
- [ ] Đã rà biểu thức `when`, dữ liệu `register` và các phụ thuộc có thể không tồn tại khi task trước bị skip.
- [ ] Đã kiểm tra handler được notify từ dự đoán changed và module handler có hỗ trợ phù hợp.
- [ ] Đã dùng `--diff` có chọn lọc; không làm lộ password, token, private key hay cấu hình bí mật.
- [ ] Đã kiểm tra lookup/plugin có thể đọc dữ liệu hoặc liên hệ dịch vụ ngoài.
- [ ] Đã thử task quan trọng trên localhost hoặc staging ở chế độ chạy phù hợp.
- [ ] Đã xác minh trạng thái thực tế và health sau khi áp dụng thay đổi.
- [ ] Có kế hoạch rollout theo batch và xử lý lỗi trước khi triển khai rộng.

**Ghi nhớ:** `--check` giúp Ansible dự đoán thay đổi theo mức hỗ trợ của từng module; `--diff` giúp review nội dung khác biệt khi module cung cấp. Kết quả mô phỏng không phải bằng chứng mọi task đã được kiểm tra hay hệ thống sẽ hoạt động đúng sau triển khai. Khi hiểu giới hạn module, đọc trạng thái skipped/changed, bảo vệ secret và xác minh trên staging, bạn có thể dùng check mode như một bước review đáng tin cậy trong quy trình vận hành hạ tầng.

