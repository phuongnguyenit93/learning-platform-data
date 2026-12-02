# Đánh giá task có check_mode: false ngay cả khi chạy --check trong Ansible

## 1. Vì sao có task phải chạy thật trong một lần kiểm tra?

Chế độ `--check` của Ansible giúp dự báo thay đổi mà playbook có thể tạo ra mà không áp dụng phần lớn thay đổi đó lên managed node. Đây là bước hữu ích trước khi triển khai cấu hình hạ tầng. Tuy nhiên, một số bước kiểm tra cần **thực thi lệnh thật để trả về kết quả đáng tin cậy**, ngay cả khi phần còn lại của playbook đang chạy ở check mode.

Ví dụ, sau khi dựng file cấu hình Nginx ở chế độ kiểm tra, ta có thể muốn chạy `nginx -t` để xác minh cú pháp. Nếu task dùng `ansible.builtin.command` và không có tham số `creates`/`removes`, Ansible thường bỏ qua lệnh này khi chạy `--check`, vì command không thể dự đoán an toàn side effect của một lệnh tùy ý. Khi đó, người vận hành cần một cách khai báo rõ rằng **riêng task kiểm tra này phải chạy bình thường**.

Keyword **`check_mode: false`** cung cấp ngoại lệ đó. Task được thực thi như khi chạy bình thường ngay cả khi playbook được gọi với `--check`. Điều này hữu ích cho lệnh xác minh chỉ đọc, nhưng cũng có thể gây thay đổi thật nếu task chứa thao tác ghi, xóa, restart hoặc gọi API có side effect.

Bài học thuộc chương **Chế độ kiểm tra** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nội dung liên kết inventory, playbook, module, biến Jinja2, roles/collections, kiểm soát bí mật với Vault và quy trình kiểm tra thay đổi trước khi vận hành nhiều máy.

Sau bài học, bạn có thể:

1. Giải thích `check_mode: false` hoạt động ở cấp task như thế nào.
2. Phân biệt trạng thái check mode của playbook với chế độ thực thi của một task cụ thể.
3. Dùng `ansible_check_mode` để điều chỉnh logic theo ngữ cảnh kiểm tra.
4. Kết hợp `check_mode: false` với `register`, `when`, `assert` và validator.
5. Nhận diện rủi ro khi ép một task có side effect chạy thật trong `--check`.
6. Thiết kế ngoại lệ hẹp, có tên rõ ràng và có bằng chứng xác minh.

## 2. Check mode mặc định và ngoại lệ ở cấp task

Khi chạy:

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Ansible đặt playbook vào **check mode**. Các module có hỗ trợ chế độ này có thể mô phỏng trạng thái thay đổi mà không áp dụng thay đổi thật. Một số module không hỗ trợ check mode sẽ bị bỏ qua hoặc không thể cung cấp kết quả đầy đủ. Khả năng mô phỏng là thuộc tính của từng module, không phải mọi task đều có một bản mô phỏng chính xác.

Nếu một task khai báo:

```yaml
- name: Chạy validator cấu hình Nginx thật
  ansible.builtin.command:
    cmd: nginx -t
  check_mode: false
  changed_when: false
```

Task đó **opt out khỏi check mode** và chạy như khi không có `--check`. Playbook vẫn ở check mode; chỉ task này được ép thực thi bình thường.

| Cách chạy | Task không override | Task có check_mode: true | Task có check_mode: false |
| --- | --- | --- | --- |
| Chạy bình thường | Chạy bình thường | Ép chạy check mode | Chạy bình thường |
| Chạy với --check | Phụ thuộc hỗ trợ của module | Chạy check mode | Chạy bình thường, có thể tạo side effect |

`check_mode: false` là **quyết định ở cấp task**, không phải tùy chọn tắt check mode cho toàn playbook. Nó cũng không phải một cơ chế giả lập hay “chỉ chạy validator”; Ansible thực hiện chính module/action với tham số đã khai báo.

### Luồng quyết định

```mermaid
flowchart TD
    A["Chạy ansible-playbook --check"] --> B["Playbook ở check mode"]
    B --> C["Ansible đọc task"]
    C --> D{"Task có check_mode override?"}
    D -->|"Không"| E["Dùng check mode của playbook"]
    D -->|"check_mode: true"| F["Ép task chạy ở check mode"]
    D -->|"check_mode: false"| G["Ép task chạy bình thường"]
    E --> H["Module mô phỏng, bỏ qua hoặc xử lý theo hỗ trợ"]
    F --> H
    G --> I["Module thực thi thật và có thể thay đổi hệ thống"]
```

## 3. Ví dụ: chạy nginx -t trong khi playbook dùng --check

```yaml
---
- name: Kiểm tra thay đổi cấu hình Nginx
  hosts: web
  become: true
  tasks:
    - name: Dự báo nội dung file cấu hình mới
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/site.conf
        owner: root
        group: root
        mode: '0644'

    - name: Chạy nginx -t để kiểm tra cú pháp thực tế
      ansible.builtin.command:
        cmd: nginx -t
      check_mode: false
      changed_when: false
```

Khi chạy `--check`:

1. Task template sử dụng khả năng check mode của module để dự đoán file có thể thay đổi; nội dung file không được ghi theo hành vi check mode thông thường.
2. Task `nginx -t` được ép chạy thật. Validator đọc cấu hình **đang có trên managed node** ở thời điểm đó và trả kết quả thực thi thực tế.
3. Vì file mới chưa được ghi trong check mode, lệnh validator có thể đang kiểm tra **file cũ**, không phải nội dung dự kiến từ template.

Đây là giới hạn rất quan trọng. `check_mode: false` giúp validator chạy thật, nhưng không tự làm cho output template dự kiến xuất hiện trên managed node. Nếu muốn kiểm tra chính nội dung được render, cần một chiến lược khác: render vào file tạm có kiểm soát rồi validate file tạm, hoặc dùng tham số `validate` của module template trong lần triển khai thật. Không mặc định rằng `nginx -t` ở ví dụ này đã xác minh nội dung dự kiến của template trong check mode.

### Khi nào lệnh kiểm tra là an toàn?

`nginx -t` là lệnh xác minh cú pháp, không chủ ý thay đổi cấu hình đang chạy. Tuy vậy, phải hiểu chính xác chương trình được gọi. Không lấy một lệnh có tên “check”, “validate” hoặc “test” làm bằng chứng rằng nó không có side effect.

Trước khi đặt `check_mode: false`, xác định:

- Lệnh có ghi file, sửa database, restart service hoặc cập nhật trạng thái từ xa không?
- Lệnh có thể gửi request POST/PUT/DELETE tới API không?
- Lệnh có đọc bí mật và in chúng ra stdout/stderr không?
- Lệnh có chạy trên tất cả host trong inventory hoặc được delegate sang máy khác không?
- Nếu chạy lại nhiều lần, có gây tác động trùng lặp không?

## 4. Phân biệt check_mode của task với ansible_check_mode

Ansible cung cấp biến đặc biệt `ansible_check_mode` để biết playbook invocation hiện tại có đang ở check mode hay không. Biến phản ánh ngữ cảnh của lần chạy playbook:

```yaml
- name: Hiển thị trạng thái check mode
  ansible.builtin.debug:
    msg: "Playbook check mode = {{ ansible_check_mode }}"
```

Trong lần chạy bình thường, `ansible_check_mode` là `false`; khi gọi `ansible-playbook --check`, nó là `true`.

Điểm cần phân biệt:

- `ansible_check_mode` mô tả **ngữ cảnh của lần chạy playbook**.
- `check_mode: false` ép **task cụ thể** chạy theo chế độ bình thường.
- Đừng giả định `check_mode: false` làm biến `ansible_check_mode` trở thành `false` cho toàn playbook. Nó vẫn biểu đạt playbook được gọi trong check mode.

Có thể dùng `ansible_check_mode` để chọn nhánh logic:

```yaml
- name: Thông báo đang chạy quy trình kiểm tra
  ansible.builtin.debug:
    msg: "Đang thực hiện kiểm tra trước triển khai"
  when: ansible_check_mode

- name: Thông báo khi triển khai bình thường
  ansible.builtin.debug:
    msg: "Đang chạy quy trình áp dụng cấu hình"
  when: not ansible_check_mode
```

Ví dụ này chỉ hiển thị thông báo. Khi một task có `check_mode: false` chạy trong playbook `--check`, không dùng `ansible_check_mode` để kết luận task đó đã bị mô phỏng; phải đọc chính override của task.

### Chỉ chạy validator bổ sung trong lần kiểm tra

```yaml
- name: Chỉ chạy validator bổ sung trong lần kiểm tra
  ansible.builtin.command:
    cmd: /usr/local/bin/app-config-check --current
  check_mode: false
  changed_when: false
  when: ansible_check_mode
```

Trong lần chạy bình thường, điều kiện sai nên task được bỏ qua. Trong lần chạy `--check`, điều kiện đúng và task được ép thực thi thật. Bảo đảm validator là lệnh chỉ đọc và đầu ra không chứa secret.

## 5. check_mode: true và false

Task keyword cũng có thể dùng `check_mode: true` để buộc task chạy ở chế độ kiểm tra ngay cả khi playbook được gọi bình thường. Hai giá trị biểu đạt hai hướng override:

```yaml
tasks:
  - name: Luôn dự báo thay đổi file cấu hình
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/app/app.conf
    check_mode: true

  - name: Luôn chạy validator thật
    ansible.builtin.command:
      cmd: /usr/local/bin/app-config-check /etc/app/app.conf
    check_mode: false
    changed_when: false
```

Ở ví dụ này, task template luôn ở chế độ kiểm tra; task validator luôn thực thi bình thường. Kể cả khi playbook không dùng `--check`, hai task vẫn có hành vi khác nhau vì mỗi task đã có override riêng.

## 6. Kết hợp check_mode: false với register và assert

Một task thực thi thật có thể đăng ký kết quả để task sau dùng trong điều kiện hoặc xác minh:

```yaml
---
- name: Kiểm tra dung lượng filesystem trước thay đổi
  hosts: app
  gather_facts: false
  tasks:
    - name: Đọc dung lượng filesystem hiện tại
      ansible.builtin.command:
        cmd: df -P /var
      check_mode: false
      changed_when: false
      register: var_filesystem_result

    - name: Hiển thị kết quả đọc trạng thái
      ansible.builtin.debug:
        var: var_filesystem_result.stdout_lines

    - name: Xác nhận lệnh đọc đã trả kết quả
      ansible.builtin.assert:
        that:
          - var_filesystem_result.rc == 0
        fail_msg: "Không đọc được trạng thái filesystem /var"
```

Task `df -P /var` được thực thi thật dù playbook chạy `--check`, vì cần output để phân tích. `changed_when: false` phản ánh đúng bản chất lệnh đọc, không tạo changed giả. `register` lưu stdout/rc; task assert dùng kết quả thật để xác minh lệnh.

Tuy nhiên, `rc == 0` chỉ xác nhận lệnh chạy thành công; nó chưa đánh giá dung lượng còn lại có đủ hay không. Muốn kiểm tra điều kiện nghiệp vụ, cần parse dữ liệu có cấu trúc hoặc dùng module/fact phù hợp. Không nên dùng regex trên output text nếu module chuyên dụng cung cấp dữ liệu đáng tin cậy hơn.

### Cẩn trọng với registered variable từ task bị skip

Nếu task không được chạy do `when` hoặc bị bỏ qua bởi check mode, registered result có thể chỉ chứa thông tin skipped và không có `rc`/`stdout`:

```yaml
- name: Chỉ xử lý kết quả khi validator đã chạy
  ansible.builtin.debug:
    msg: "{{ validator_result.stdout | default('không có output') }}"
  when:
    - validator_result is defined
    - validator_result is not skipped
```

Trong ví dụ `check_mode: false`, task command được ép chạy thật nếu điều kiện chọn task cho phép. Nhưng `when` sai, host unreachable hoặc lỗi kết nối vẫn có thể khiến dữ liệu không sẵn có.

## 7. Module hỗ trợ check mode không có nghĩa dự đoán hoàn hảo

Mỗi module có mức hỗ trợ check mode riêng:

- **Full support:** module có thể mô phỏng thay đổi và báo trạng thái dự kiến.
- **Partial support:** module chỉ mô phỏng được một phần hoặc cần dữ liệu phụ thuộc vào trạng thái trước đó.
- **No support:** module không thực hiện hoạt động bình thường trong check mode; Ansible có thể skip task hoặc không thể đưa ra dự báo hữu ích.

Ví dụ tổng quát:

| Module/nhóm module | Cách hiểu khi check mode |
| --- | --- |
| `ansible.builtin.template` | Có thể dự đoán thay đổi file và cung cấp diff khi module hỗ trợ |
| `ansible.builtin.file` | Có thể mô phỏng một số thay đổi filesystem |
| `ansible.builtin.service` | Có thể dự đoán trạng thái ở mức module, nhưng không chứng minh service thật sẽ khởi động thành công |
| `ansible.builtin.command` | Hỗ trợ hạn chế; với `creates`/`removes` có thể dự đoán một số trường hợp, còn lệnh tùy ý thường bị skip |
| Module gọi API bên ngoài | Phụ thuộc hỗ trợ check mode riêng của collection/module; không mặc định là không có side effect |

Ngay cả module hỗ trợ check mode cũng có thể thiếu dữ liệu cần thiết. Ví dụ task thứ nhất mô phỏng tạo file nhưng không thật sự tạo file; task thứ hai phụ thuộc file đó có thể không đọc được trạng thái dự kiến. Bởi vậy, check mode **không tương đương bản clone của hệ thống sau triển khai**.

`check_mode: false` giải quyết một số nhu cầu có task cần thực thi để thu thập dữ liệu hoặc kiểm tra trạng thái. Nó không biến toàn playbook thành một môi trường mô phỏng chính xác hơn.

## 8. Kết hợp với diff mode

`--diff` hiển thị khác biệt nội dung đối với các module hỗ trợ diff, thường hữu ích khi review file cấu hình:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` và `--diff` có mục tiêu khác nhau:

- `--check`: cố gắng dự đoán thay đổi mà không áp dụng.
- `--diff`: hiển thị nội dung khác biệt mà module hỗ trợ có thể cung cấp.
- `check_mode: false`: ép một task chạy bình thường bất kể check mode của playbook.

Một task có `check_mode: false` có thể tạo side effect thật ngay cả khi người vận hành gọi cả `--check --diff`. Đừng xem `--diff` như một hàng rào bảo vệ cho task đó.

Diff cũng có thể làm lộ mật khẩu, token, private key hoặc nội dung nhạy cảm của cấu hình. Khi task xử lý secret, dùng Vault/secret store, hạn chế output và cân nhắc `no_log: true` phù hợp. `no_log` không mã hóa file trên đĩa và không thay thế phân quyền ở hệ thống lưu trữ.

## 9. Thiết kế một ngoại lệ an toàn

Một task `check_mode: false` nên đáp ứng các nguyên tắc:

1. **Phạm vi nhỏ:** chỉ áp dụng ở đúng task cần thực thi thật.
2. **Mục đích rõ:** tên task nói rõ đây là lệnh đọc trạng thái hoặc validator.
3. **Không có side effect ngoài ý muốn:** kiểm tra hành vi của lệnh/module trong môi trường thử nghiệm.
4. **Kết quả có thể dùng:** đăng ký và xác minh return code/output nếu task sau phụ thuộc.
5. **Có giới hạn host:** tránh vô tình chạy validator trên toàn bộ inventory.
6. **Không lộ bí mật:** không in toàn bộ output có token/cấu hình nhạy cảm.
7. **Có giải thích:** comment ngắn vì sao task cần opt out khỏi check mode.

Ví dụ:

```yaml
- name: Xác minh cú pháp cấu hình hiện tại ngay cả khi chạy --check
  ansible.builtin.command:
    cmd: nginx -t
  check_mode: false
  changed_when: false
  register: nginx_validation
```

Không viết `check_mode: false` ở mọi task chỉ để “check mode chạy hết”. Làm vậy vô hiệu hóa mục đích kiểm tra và có thể thực thi thay đổi thật trong một lệnh mà người vận hành tưởng là an toàn.

### Ví dụ cần tránh

```yaml
- name: Cài package dù playbook chạy --check
  ansible.builtin.package:
    name: nginx
    state: present
  check_mode: false
```

Task này sẽ cài package thật ngay cả khi người vận hành gọi `--check`. Đây là thay đổi trực tiếp lên managed node và không phải một bước kiểm tra. Chỉ dùng ngoại lệ nếu đó thực sự là yêu cầu đã được phê duyệt, có phạm vi và cửa sổ thay đổi phù hợp; không dùng nó làm ví dụ mặc định cho dry run.

Tương tự, không ép các task sau chạy thật nếu chúng:

- Restart/reboot service hoặc host.
- Xóa file, user, package hoặc dữ liệu.
- Gọi API tạo/xóa tài nguyên.
- Chạy migration hoặc command ghi dữ liệu.
- Thay đổi firewall, routing, credential hoặc quyền truy cập.

## 10. Đặt task ngoại lệ trong playbook và role

Nếu một role cần validator thật trong check mode, hãy giữ ngoại lệ bên cạnh task mà nó phục vụ và viết tên rõ ràng:

```yaml
# roles/nginx/tasks/validate.yml
---
- name: Run Nginx syntax validator even in check mode
  ansible.builtin.command:
    cmd: nginx -t
  check_mode: false
  changed_when: false
  register: nginx_syntax_result

- name: Stop if the current Nginx configuration is invalid
  ansible.builtin.assert:
    that:
      - nginx_syntax_result.rc == 0
    fail_msg: "Nginx configuration validation failed"
```

Task có thể được gọi từ role:

```yaml
- name: Validate Nginx configuration
  ansible.builtin.import_tasks: validate.yml
```

Giữ file task validator riêng giúp reviewer tìm được ngoại lệ mà không cần quét toàn bộ playbook. Nếu task dùng biến host hoặc file cụ thể, đặt điều kiện và register ngay trong cùng phạm vi để tránh tham chiếu biến chưa tồn tại.

Trong role dùng nhiều hệ điều hành, điều kiện `when` nên chọn module/lệnh đúng nền tảng. Validator `nginx -t` không phù hợp với Windows; hãy tách task theo OS hoặc dùng biến đường dẫn validator đã được xác minh.

## 11. Check mode với role, handler và vòng lặp

### Role và import/include

`check_mode: false` ở task bên trong role vẫn áp dụng cho task đó khi role được gọi trong playbook `--check`. Vì vậy cần review cả task được nạp qua `import_tasks`, `include_tasks`, `import_role` hoặc `include_role`; người đọc playbook chính có thể không thấy ngoại lệ ở file task con.

Đặt tên task để dễ tìm, ví dụ:

- `Run read-only configuration validator even in check mode`
- `Collect current service status during check run`

Không đặt một ngoại lệ ở task include/role một cách rộng nếu chỉ một task con cần thực thi thật, trừ khi đã hiểu rõ phạm vi override.

### Handler

Handler thường chỉ được đưa vào hàng đợi khi task báo changed. Trong check mode, task mô phỏng có thể báo changed dự kiến và notify handler; việc handler thực thi phụ thuộc check mode của handler/module và luồng play. Nếu handler được đặt `check_mode: false`, nó có thể thực hiện restart/reload thật trong lần chạy `--check`. Đây là rủi ro lớn.

Không dùng `check_mode: false` trên handler restart/reboot chỉ để kiểm tra nó có chạy được hay không. Hãy dùng task validator chỉ đọc, hoặc một môi trường thử nghiệm có thể chấp nhận restart.

### Loop

Task loop có `check_mode: false` sẽ thực thi module bình thường cho từng item được điều kiện chọn. Một danh sách có hàng trăm item có thể tạo hàng trăm lần thực thi thật dù playbook đang chạy `--check`.

Giới hạn phạm vi bằng host pattern, `--limit`, `serial` hoặc điều kiện theo item. Đừng dùng `check_mode: false` trên task loop thay đổi nhiều tài nguyên nếu mục tiêu chỉ là xem dự kiến thay đổi.

## 12. Kiểm tra và chẩn đoán task override

Khi một task dường như thay đổi hệ thống trong lần chạy check mode, hãy xác định:

1. Playbook có được gọi với `--check` không?
2. Task có `check_mode: false` trực tiếp hoặc thông qua cấu trúc task liên quan không?
3. Module có hỗ trợ check mode không?
4. Có `when`, loop, delegation hoặc include ảnh hưởng phạm vi thực thi không?
5. Task có gọi command/API có side effect không?
6. `changed_when` có phản ánh đúng hành động thực tế không?
7. Có handler nào được notify và handler đó có override check mode không?

Các lệnh kiểm tra:

```bash
# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xác nhận phạm vi host
ansible-playbook -i inventory.ini site.yml --list-hosts

# Chạy check mode và diff sau khi review các task override
ansible-playbook -i inventory.ini site.yml --check --diff

# Kiểm tra tài liệu module
ansible-doc ansible.builtin.command
ansible-doc ansible.builtin.template
```

`--syntax-check` không thực thi task và không phát hiện mọi side effect. `--list-hosts` chỉ cho biết host được chọn. Trước khi chạy `--check`, phải rà soát những task `check_mode: false` và cả handler liên quan; check mode không làm các ngoại lệ trở nên an toàn tự động.

## 13. Sai lầm thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Task command bị skip trong `--check` | Module không thể dự đoán lệnh tùy ý | Chỉ đặt `check_mode: false` nếu lệnh đã được xác nhận an toàn |
| Task làm thay đổi hệ thống dù dùng `--check` | Có `check_mode: false` hoặc logic khác thực thi side effect | Review task override và lệnh được gọi |
| Validator chạy nhưng kiểm tra file cũ | Task tạo file trước đó chỉ mô phỏng trong check mode | Render/validate file tạm hoặc phân biệt kiểm tra trạng thái hiện tại với nội dung dự kiến |
| `ansible_check_mode` vẫn là true | Biến phản ánh invocation của playbook, không phải override task | Không dùng biến này để kết luận task được mô phỏng |
| Task sau thiếu `rc`/`stdout` | Validator bị skip, lỗi kết nối hoặc biến chưa được tạo | Kiểm tra `is defined`, `is not skipped` và return values |
| Một loop tạo nhiều thay đổi thật | `check_mode: false` áp dụng cho từng item | Giới hạn danh sách/host hoặc bỏ override |
| Handler restart dịch vụ trong `--check` | Handler có override `check_mode: false` hoặc được kích hoạt trong luồng thực thi | Không ép handler có side effect chạy trong dry run |
| Diff hiển thị secret | File chứa dữ liệu nhạy cảm và output diff được ghi log | Dùng `no_log` phù hợp, bảo vệ log và tránh in secret |
| Check mode không dự đoán được chuỗi task | Task sau phụ thuộc trạng thái mà task trước chưa tạo thật | Xem hỗ trợ module và tách kiểm tra khỏi thay đổi |

## 14. Quy trình review an toàn

Trước khi chấp nhận một task `check_mode: false`, reviewer nên làm rõ:

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Vì sao task cần chạy thật trong `--check`? | Validator/đọc trạng thái cần output không có trong mô phỏng |
| Task có side effect không? | Tài liệu module, lệnh và thử nghiệm trong môi trường lab |
| Phạm vi có nhỏ không? | Một task cụ thể, host pattern giới hạn, không loop rộng ngoài ý muốn |
| Output có được kiểm tra không? | `register`, return code, assert hoặc điều kiện rõ ràng |
| Có lộ bí mật không? | Kiểm soát stdout/stderr, diff, log và `no_log` |
| Handler liên quan có an toàn không? | Không restart/reboot ngoài ý muốn |
| Người vận hành có nhận biết ngoại lệ không? | Task name/comment nói rõ hành vi chạy thật |

Nếu không chứng minh được task là cần thiết và an toàn khi thực thi thật, hãy bỏ `check_mode: false` và chọn cách kiểm tra khác. Một check run có thể bỏ qua task chưa hỗ trợ là thông tin quan trọng; không nên xóa dấu hiệu đó bằng cách ép mọi task chạy.

## 15. Bài tập thực hành

Sử dụng VM Linux thử nghiệm hoặc playbook chỉ đọc trên máy đã được cấp quyền. Không dùng ví dụ cài/xóa package hoặc restart service trên production.

1. **Quan sát biến:** tạo task debug `ansible_check_mode`, chạy bình thường và với `--check`; ghi lại hai giá trị.
2. **Command mặc định:** chạy `command: nginx -t` không có override trong `--check`; quan sát hành vi module và giải thích vì sao task có thể bị skip.
3. **Task exception:** thêm `check_mode: false`, `changed_when: false`, `register`; chạy lại `--check` và xác nhận validator thật đã trả kết quả.
4. **Phân biệt file cũ/mới:** thêm task template ở phía trước; giải thích vì sao validator task-level không nhất thiết nhìn thấy file dự kiến từ check mode.
5. **Ép check mode:** đặt `check_mode: true` cho task template và chạy playbook bình thường; giải thích vì sao task vẫn không áp dụng thay đổi.
6. **Rủi ro side effect:** trong lab, phân tích task package/service/API có `check_mode: false`; mô tả tác động dù gọi `--check`. Không chạy hành động phá hủy để thử.
7. **Loop và handler:** tạo task đọc trạng thái cho nhiều item với `check_mode: false`; giới hạn host và giải thích số lần thực thi. Kiểm tra handler có thể gây side effect ra sao.
8. **Review playbook:** tìm mọi task có `check_mode: false`, ghi mục đích, module, lệnh, host phạm vi, output và rủi ro.

**Tiêu chí hoàn thành:** bạn giải thích được sự khác biệt giữa check mode của playbook và override của task, viết được validator chỉ đọc chạy thật trong lần `--check`, nhận diện trường hợp validator không nhìn thấy nội dung template dự kiến, và xác định được các ngoại lệ có thể làm thay đổi hệ thống.

## 16. Tài liệu tham khảo chính thức

- [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): biến `ansible_check_mode` và ngữ cảnh thực thi.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): check mode, diff mode, hỗ trợ module và task `check_mode` override.
- [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): keyword `check_mode` ở cấp task.
- [Ansible — ansible.builtin.command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): hạn chế dự đoán của command và tham số `creates`/`removes`.
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): check mode, diff và `validate` trước khi ghi file đích.
