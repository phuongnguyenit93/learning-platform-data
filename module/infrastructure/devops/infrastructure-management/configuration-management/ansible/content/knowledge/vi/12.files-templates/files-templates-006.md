# Kiểm tra cú pháp cấu hình bằng validate trước khi thay thế

## Mục tiêu bài học

Ansible thường được dùng để đưa tệp cấu hình lên hàng chục hoặc hàng trăm máy Linux: cấu hình Nginx, SSH, sudoers, ứng dụng nội bộ hay các dịch vụ nền. Module `ansible.builtin.template` cho phép dựng nội dung từ biến và mẫu Jinja2; `ansible.builtin.copy` chuyển nội dung hoặc tệp đến máy đích. Nhưng việc tạo ra một tệp **đúng cú pháp YAML/Jinja2** không bảo đảm cấu hình **được dịch vụ đích chấp nhận**.

Một lỗi nhỏ như thiếu dấu ngoặc, sai cấu trúc JSON hoặc một chỉ thị không hợp lệ có thể khiến dịch vụ không khởi động lại được. Tham số **`validate`** giúp chạy một lệnh kiểm tra trên **tệp cấu hình tạm thời ở managed node**, trước khi Ansible ghi đè tệp đang dùng. Chỉ khi lệnh kiểm tra trả mã thoát thành công, module mới tiếp tục thao tác đưa tệp vào đích theo cơ chế của nó.

Bài học thuộc chương **Tệp và mẫu** trong nội dung tự động hóa cấu hình hạ tầng bằng Ansible. Sau bài học, bạn có thể:

- Giải thích trình tự render/copy → tạo tệp tạm → chạy `validate` → thay thế tệp đích, và phân biệt validate với `--check`, `--diff`, `backup`.
- Dùng `validate: "lệnh_kiểm_tra %s"` với `ansible.builtin.template` hoặc `ansible.builtin.copy`.
- Chọn công cụ kiểm tra phù hợp: `python3 -m json.tool` cho JSON, `visudo -cf` cho sudoers, `nginx -t -c` cho cấu hình Nginx trong điều kiện phù hợp.
- Thực hành một cấu hình hợp lệ và một cấu hình sai; xác nhận trường hợp sai **không thay thế** tệp đang dùng.
- Thiết kế quy trình an toàn hơn khi chỉnh cấu hình trên nhiều máy, có quyền phù hợp, bản sao dự phòng và handler chỉ kích hoạt sau thay đổi thành công.

## 1. Vì sao cần kiểm tra cấu hình trước khi thay thế?

Giả sử nhóm vận hành triển khai cấu hình JSON của một ứng dụng. Tệp hiện tại hợp lệ:

```json
{
  "service": "order-api",
  "port": 8080,
  "enabled": true
}
```

Một thay đổi vô ý sinh ra JSON thiếu dấu ngoặc đóng:

```json
{
  "service": "order-api",
  "port": 9090,
  "enabled": true
```

Nếu tệp lỗi được ghi đè lên cấu hình đang hoạt động rồi hệ thống khởi động lại, ứng dụng có thể từ chối chạy. Việc playbook đã render Jinja2 thành công chỉ chứng minh biểu thức template được xử lý; nó **không có nghĩa cấu hình của ứng dụng hợp lệ**.

Với tham số `validate`, trình tự mong muốn:

```text
Control node                             Managed node
------------                             ------------
Đọc inventory, vars
      |
Render mẫu Jinja2 (template)
hoặc chuẩn bị nội dung (copy)
      |
      +------ truyền dữ liệu -----------> Tệp tạm của module
                                          |
                                          | chạy validator
                                          | ví dụ: python3 -m json.tool <tệp_tạm>
                                          v
                                     Mã thoát?
                                      /     \
                                   khác 0     0
                                    /         \
                            FAIL, giữ file    Tiếp tục cập nhật
                             đích cũ          đích nếu cần
                                                 |
                                                 v
                                        notify handler nếu changed
```

Đây là một **hàng rào kiểm tra trước thay thế**. Nó không tự động đảm bảo ứng dụng chạy đúng sau reload, không phát hiện mọi lỗi nghiệp vụ và không phải cơ chế rollback đầy đủ.

### Phân biệt các lớp kiểm tra

| Lớp kiểm tra | Công cụ / ví dụ | Điều chứng minh được |
| --- | --- | --- |
| Cú pháp playbook | `ansible-playbook --syntax-check` | Cấu trúc playbook, các phần Ansible phân tích ở bước đó |
| Biến đầu vào | `ansible.builtin.assert` | Giá trị cổng, môi trường hoặc dữ liệu đầu vào đáp ứng điều kiện |
| Nội dung cấu hình chuẩn bị ghi | `validate` với công cụ của định dạng/dịch vụ | Tệp tạm được validator chấp nhận theo phạm vi của lệnh |
| Dự báo thay đổi | `ansible-playbook --check --diff` | Dự kiến tác động/khác biệt nếu module hỗ trợ |
| Sau khi thay đổi | Handler, smoke test, health check | Dịch vụ thực sự nạp lại/chạy và đáp ứng yêu cầu ở thời điểm kiểm tra |

Các lớp này **bổ sung** cho nhau. Ví dụ, cấu hình Nginx có thể qua `nginx -t` nhưng dịch vụ vẫn có lỗi truy cập upstream sau khi nạp; cần kiểm tra HTTP/health riêng.

## 2. Cú pháp và điều kiện hoạt động của validate

Tham số `validate` được hỗ trợ trong những module chỉnh sửa tệp như `ansible.builtin.template` và `ansible.builtin.copy`. Giá trị là **lệnh kiểm tra** chứa placeholder bắt buộc `%s`.

Ví dụ:

```yaml
- name: Ghi tệp JSON có kiểm tra cú pháp
  ansible.builtin.copy:
    content: '{"enabled": true, "port": 8080}'
    dest: /etc/example/app.json
    owner: root
    group: root
    mode: "0644"
    validate: "python3 -m json.tool %s"
  become: true
```

Ý nghĩa từng thành phần:

- `content`: nội dung file mới; dùng `template` thay cho `copy.content` khi cần kết xuất Jinja2 phức tạp.
- `dest`: đường dẫn cấu hình **cuối cùng** trên managed node.
- `owner`, `group`, `mode`: quyền sở hữu và chế độ file cần xác định rõ.
- `validate`: lệnh mà module chạy **trên managed node** với đường dẫn tệp tạm thay cho `%s`.
- `become: true`: chạy tác vụ với quyền được cấp để ghi file bảo vệ như `/etc/example/app.json`.

**Những quy tắc quan trọng:**

1. `%s` phải xuất hiện trong lệnh. Module thay nó bằng đường dẫn tệp tạm do Ansible tạo, **không phải** đường dẫn `dest`.
2. Validator phải tồn tại trên **máy thực thi tác vụ**. Với SSH tới Linux, đó là Linux managed node; với `connection: local`, đó là controller. Cài validator trên controller không giúp được nếu task đang chạy qua SSH trên host khác.
3. Trình validator phải trả về **exit code 0 khi chấp nhận**, mã khác 0 khi từ chối. Chỉ in chữ “OK” nhưng trả 0 cả lúc lỗi thì `validate` không bảo vệ được tệp.
4. Lệnh `validate` được gọi an toàn **không thông qua shell thông thường**. Các cú pháp shell như `|`, `>`, `&&` hoặc mở rộng biến môi trường không được xử lý như một lệnh Bash. Nếu cần nhiều bước, tạo một **script kiểm tra riêng đã được triển khai và tin cậy** rồi gọi script đó với `%s`.
5. Nếu validator trả mã lỗi, module sẽ thất bại và **không thực hiện bước thay thế đích bằng nội dung mới** trong tác vụ đó. Điều này không tự hoàn tác các task khác đã chạy thành công trước đó.

Bạn không cần tự tạo hoặc xóa tệp tạm. Module chịu trách nhiệm về vòng đời tệp tạm dùng trong quy trình thao tác của nó.

## 3. Ví dụ template: kiểm tra sudoers bằng visudo

Một trường hợp điển hình là chính sách `sudoers`. Sai cú pháp có thể làm hỏng quyền nâng cấp đặc quyền của tài khoản vận hành; vì vậy cần tránh ghi trực tiếp tệp mà không kiểm tra.

Với Linux hỗ trợ `sudo` và `visudo`, có thể quản lý **một file drop-in riêng** thay vì ghi đè `/etc/sudoers`. Đây là ví dụ thay đổi quyền nhạy cảm: chỉ áp dụng trong lab/staging với chính sách sudoers được quản trị viên phê duyệt và có phương án khôi phục quyền truy cập.

Bố trí dự án minh họa:

```text
ansible-project/
  inventory.ini
  sudo-policy.yml
  templates/
    app-deploy.sudoers.j2
```

Nội dung `templates/app-deploy.sudoers.j2`:

```jinja2
# Managed by Ansible. Do not edit manually.
{{ deploy_user }} ALL=(root) NOPASSWD: /usr/bin/systemctl restart {{ app_unit }}
```

Nội dung `sudo-policy.yml`:

```yaml
---
- name: Triển khai sudoers drop-in có kiểm tra cú pháp
  hosts: linux_lab
  gather_facts: false
  become: true

  vars:
    deploy_user: deploy
    app_unit: order-api.service

  tasks:
    - name: Ràng buộc input trước khi dựng chính sách
      ansible.builtin.assert:
        that:
          - deploy_user is match('^[a-z_][a-z0-9_-]*$')
          - app_unit is match('^[a-zA-Z0-9_.@-]+\.service$')

    - name: Cập nhật quyền sudo theo cấu hình đã duyệt
      ansible.builtin.template:
        src: templates/app-deploy.sudoers.j2
        dest: /etc/sudoers.d/app-deploy
        owner: root
        group: root
        mode: "0440"
        backup: true
        validate: "/usr/sbin/visudo -cf %s"
```

Phân tích:

- `template` dựng nội dung theo `deploy_user` và `app_unit` ở controller, rồi chuyển bản tạm đến máy đích.
- `visudo -cf %s` yêu cầu `visudo` kiểm tra syntax của **file tạm** trước khi thay thế `/etc/sudoers.d/app-deploy`.
- `mode: "0440"` giới hạn quyền file chính sách; đường dẫn `/etc/sudoers.d` cần tồn tại và được cấu hình include đúng trong sudoers chính.
- `backup: true` giữ bản sao tệp đích cũ khi có thay đổi theo hành vi của module. Backup không đồng nghĩa có cơ chế phục hồi tự động.
- `assert` kiểm tra định dạng input; nó không thay thế kiểm tra syntax thật của `visudo` và cũng không chứng minh chính sách cho quyền đúng như thiết kế.

Trước khi triển khai, bảo đảm `/usr/sbin/visudo` tồn tại trên host đích. Đường dẫn thực tế có thể khác giữa các bản phân phối; hãy xác minh bằng công cụ quản trị trên máy tương ứng. Đảm bảo daemon sudo có thể đọc fragment và vẫn giữ **phương án truy cập quản trị dự phòng**.

Chạy kiểm tra trong môi trường được phép:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini sudo-policy.yml --syntax-check
ansible-playbook -i inventory.ini sudo-policy.yml --list-hosts
ansible-playbook -i inventory.ini sudo-policy.yml --check --diff --limit lab01
```

`--check --diff` giúp quan sát sự khác biệt dự kiến nhưng **không thay thế việc chạy và xác minh validator trong thực tế**, nhất là khi module hoặc đường dẫn trên host có hành vi khác ở check mode. Sau khi áp dụng thật trên host thử nghiệm và kiểm tra quyền sudo với quản trị viên, mới mở rộng phạm vi.

**Giới hạn cần hiểu:** kiểm tra một drop-in bằng `visudo -cf %s` xác nhận cú pháp của candidate, không tự chứng minh toàn bộ chính sách sudoers cuối cùng sau khi gộp các file có đúng quyền mong muốn, không có dòng chính sách khác xung đột hoặc một dịch vụ cụ thể đã tồn tại. Cần xác minh thực tế bằng `visudo -c` với cấu hình chính, kiểm tra quyền có kiểm soát (ví dụ `sudo -l` cho user được phép) và review bảo mật.

## 4. Ví dụ cấu hình Nginx: validate rồi mới reload

Với Nginx, công cụ quen thuộc là `nginx -t`. Trường hợp thay **tệp cấu hình chính**, ta có thể yêu cầu Nginx kiểm tra candidate qua `-c`:

```yaml
---
- name: Quản lý cấu hình chính của Nginx
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Kiểm tra cấu hình tạm trước khi ghi nginx.conf
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/sbin/nginx -t -c %s"
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Trình tự cần quan sát:**

1. `template` render file mới và chuyển bản tạm tới host web.
2. `nginx -t -c %s` thử phân tích candidate. Khi validator trả mã lỗi, task không thay thế file đích và **không phát notification mới từ task thất bại**.
3. Nếu validation thành công và nội dung mới thực sự khác trạng thái hiện tại, module cập nhật file và task ở trạng thái `changed`.
4. Task `changed` có `notify` đưa handler vào hàng đợi; Ansible thực thi handler ở thời điểm flush phù hợp (thường cuối play), trừ khi có hành vi flush được cấu hình khác.
5. Sau reload cần kiểm tra dịch vụ hoạt động, route và ứng dụng phía sau.

**Cảnh báo về `nginx -t -c %s`:** validator của Nginx có thể đọc thêm các file `include`, certificate, đường dẫn log hoặc các cấu hình được resolve theo prefix/working directory. Khi ứng dụng có nhiều fragment liên kết với nhau, việc kiểm tra riêng một file tạm **không nhất thiết đại diện cho cấu hình tích hợp cuối cùng**. Ngoài ra `nginx -t` có thể yêu cầu quyền truy cập đường dẫn/hệ thống nhất định, nên cần kiểm tra validator trong đúng môi trường trước khi áp dụng.

Với một fragment dưới `/etc/nginx/conf.d/`, nếu validator chỉ kiểm tra cú pháp file riêng mà không nạp toàn bộ cây config thì có thể bỏ sót lỗi liên quan. Một cách thực tế là bố trí cấu hình staged đầy đủ ở một thư mục tạm phù hợp để kiểm tra, hoặc dùng quy trình triển khai nhiều file có bước kiểm tra cuối và rollback rõ ràng. Không giả định `validate: "nginx -t"` tự biết đường dẫn file tạm: nó cần một lệnh **thực sự dùng `%s`** theo yêu cầu module.

## 5. Thực hành tự chứa: validate JSON trên localhost

Phần này không cần máy Linux từ xa và không thay đổi cấu hình dịch vụ thật. Bạn cần Ansible và Python 3 ở máy đang chạy `ansible-playbook`. Chúng ta sẽ chứng minh tệp hợp lệ được ghi vào đích, còn nội dung JSON lỗi bị từ chối và tệp hợp lệ cũ được giữ.

Thư mục minh họa:

```text
validate-lab/
  validate-json.yml
  lab-output/           # playbook tạo tự động
    app.json            # playbook tạo tự động
```

Lưu playbook sau thành `validate-json.yml`:

```yaml
---
- name: Thực hành xác minh tệp JSON trước thay thế
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_dir: "{{ playbook_dir }}/lab-output"
    config_file: "{{ lab_dir }}/app.json"

  tasks:
    - name: Chuẩn bị thư mục thử nghiệm
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0700"

    - name: Tạo nội dung JSON đúng cú pháp có validate
      ansible.builtin.copy:
        dest: "{{ config_file }}"
        content: '{"service":"order-api","port":8080,"enabled":true}'
        mode: "0600"
        validate: "python3 -m json.tool %s"

    - name: Thử thay bằng JSON lỗi, dự kiến bị từ chối
      ansible.builtin.copy:
        dest: "{{ config_file }}"
        content: '{"service":"order-api","port":9090,'
        mode: "0600"
        validate: "python3 -m json.tool %s"
      register: invalid_copy
      ignore_errors: true

    - name: Đọc nội dung tệp đích sau lần thử bị từ chối
      ansible.builtin.slurp:
        src: "{{ config_file }}"
      register: current_file

    - name: Xác nhận validator từ chối file lỗi và giữ file cũ
      ansible.builtin.assert:
        that:
          - invalid_copy is failed
          - (current_file.content | b64decode | from_json).port == 8080
          - (current_file.content | b64decode | from_json).enabled
        success_msg: Validate từ chối cấu hình lỗi; file JSON cũ còn nguyên
```

Chạy:

```bash
ansible-playbook validate-json.yml --syntax-check
ansible-playbook validate-json.yml
```

Kết quả dự kiến: task cố ghi JSON lỗi báo **FAILED** do validator phát hiện cú pháp không hợp lệ; vì task dùng `ignore_errors: true` chỉ trong bài thử, playbook vẫn có thể chạy các bước kiểm chứng tiếp theo. Task `assert` thành công nếu nội dung file đích vẫn là cấu hình hợp lệ ban đầu với `port = 8080`.

**Lưu ý khi thực hành:**

- Mục tiêu của `ignore_errors: true` chỉ là **quan sát lỗi có chủ đích**. Không dùng tùy chọn này để che lỗi validate trong playbook production, vì sẽ cho phép các task sau chạy khi cấu hình chưa được cập nhật như dự kiến.
- Nếu Python 3 chỉ có ở đường dẫn riêng, thay `python3` trong `validate` bằng đường dẫn đã được xác nhận tại máy thực thi; module không dùng biến `ansible_python_interpreter` để tự chuyển tên binary trong lệnh validator.
- Đoạn kiểm tra `from_json` sẽ báo lỗi nếu file đích thực sự không phải JSON hợp lệ, giúp làm rõ liệu protection có hoạt động hay không.
- Đối với tệp đã tồn tại, chạy lại playbook sẽ có bước đưa nó về nội dung hợp lệ ban đầu trước khi thử nội dung lỗi. Vì vậy đây là lab tái chạy được mà không cần sửa tay file.
- Bài thử chạy trên localhost. Khi chuyển sang managed node qua SSH, validator và các tệp tạm sẽ nằm **trên managed node**.

### Dấu hiệu kiểm chứng đáng tin cậy

Đừng chỉ kết luận dựa vào dòng `PLAY RECAP` cuối cùng. Hãy kiểm tra:

| Quan sát | Ý nghĩa |
| --- | --- |
| Task ghi JSON hợp lệ có `ok`/`changed` | Candidate hợp lệ, trạng thái đích đáp ứng yêu cầu |
| Task ghi JSON lỗi có `FAILED` | Validator trả về lỗi; cần đọc thông báo chi tiết |
| Task đọc file bằng `slurp` thành công | File đích vẫn tồn tại để kiểm tra |
| `assert` kiểm tra `port == 8080` thành công | Tệp cũ chưa bị nội dung lỗi thay thế |
| Chạy lại và nhận kết quả tương tự | Quy trình lab có thể lặp lại |

Nếu file đích không tồn tại ban đầu và validate thất bại, đừng kỳ vọng file đích mới được tạo; giữ nguyên trạng thái đích nghĩa là **không có bản cập nhật mới**. Nếu tệp có sẵn và validation thất bại, nó giữ nội dung trước tác vụ, trừ tác động từ quy trình khác đồng thời.

## 6. Template, copy, lineinfile: chọn module nào?

| Bài toán | Module | Dạng dữ liệu và khả năng validate |
| --- | --- | --- |
| Sinh toàn bộ file từ biến Jinja2 | `ansible.builtin.template` | `src` mẫu trên controller, `dest` ở managed node, `validate` kiểm tra candidate |
| Gửi một tệp hoặc nội dung tương đối tĩnh | `ansible.builtin.copy` | `src` hoặc `content`, `dest`, `validate` trước thay thế |
| Sửa một dòng trong file hiện có | `ansible.builtin.lineinfile` | Có thể dùng `validate` để kiểm tra **toàn bộ nội dung candidate** sau chỉnh sửa |
| Thay nhiều dòng theo regexp | `ansible.builtin.replace` | Có thể dùng `validate` với cấu hình candidate trước khi ghi |
| Chỉ quản lý quyền hoặc sự tồn tại file | `ansible.builtin.file` | Không có nội dung để render; không dùng `validate` như các module trên |

Dù dùng module nào, hãy đọc tài liệu tương ứng với phiên bản `ansible-core` đang chạy để biết tham số và điều kiện hỗ trợ. Với file cấu hình có cấu trúc, quản lý **toàn bộ file bằng `template`** thường dễ review hơn nhiều thay đổi `regexp` chồng chéo. Ngược lại, file do một dịch vụ khác quản lý có thể cần chiến lược sửa phần nhỏ để không ghi đè nội dung của hệ thống đó.

Ví dụ sửa một dòng trên máy lab:

```yaml
- name: Chỉ chỉnh đường dẫn log nếu toàn file vẫn hợp lệ
  ansible.builtin.lineinfile:
    path: /etc/example/app.conf
    regexp: '^log_level='
    line: 'log_level=info'
    backup: true
    validate: "/usr/local/bin/check-app-conf %s"
  become: true
```

`check-app-conf` ở đây là **validator do ứng dụng cung cấp hoặc đội vận hành xây dựng**, không phải công cụ mặc định của Ansible. Phải có executable ở đúng máy đích, định nghĩa rõ exit code và kiểm thử trong môi trường staging trước khi sử dụng. Không thể chỉ thêm chuỗi `validate: ...` với một chương trình không tồn tại mà mong module tự hiểu định dạng ứng dụng.

## 7. validate hoạt động ở đâu và với quyền nào?

Cần phân biệt ba địa điểm:

1. **Control node:** nơi Ansible nạp inventory, Jinja2 variables và template nguồn. Với `template`, phần render mẫu được thực hiện từ controller rồi nội dung được chuyển đến host.
2. **Managed node:** nơi module chuẩn bị file tạm, chạy lệnh `validate` và thực hiện thao tác thay thế vào `dest`.
3. **Dịch vụ đích:** tiến trình thực tế sẽ đọc file đích sau khi config được cập nhật; có thể phải reload/restart mới nhận cấu hình mới.

```text
Controller              Linux managed node                 Service
    |                          |                                |
template.j2 + vars             |                                |
    +--- render/send --------> temporary candidate             |
                               |                                |
                               +-- validate %s                 |
                               |    ├─ failed --> stop         |
                               |    └─ passed                   |
                               +-- replace dest (if changed)   |
                               |                                |
                               +-- notify/reload (if changed) -->| read config
                                                                | health check
```

Với `become: true`, module và lệnh validate có thể thực thi trong ngữ cảnh nâng quyền của task. Điều này quan trọng với `visudo`, Nginx hoặc file trong `/etc`. Nhưng bật `become` không tạo ra binary validator, không cấp quyền ngoài sudoers và không sửa lỗi môi trường.

Ngoài ra, `validate` được thực thi trên **candidate tạm**, thường nằm ở đường dẫn khác so với file cấu hình thật. Nếu công cụ kiểm tra dựa vào **tên file, thư mục gốc, file include tương đối hoặc quyền của chính file đích**, kết quả có thể khác hành vi sau triển khai. Đó là giới hạn thiết kế cần được kiểm thử, không phải lý do bỏ validate.

### Quyền và bảo mật file

- Khai báo `owner`, `group` và `mode` rõ ràng; với file chứa credential, cần mode hạn chế hơn `0644`.
- Tránh đưa secret vào log validate; validator có thể in thông tin tệp đang được kiểm tra khi thất bại.
- Dùng `no_log: true` cho task có bí mật khi phù hợp, và Ansible Vault hoặc secret manager để quản lý dữ liệu nguồn.
- Không vô hiệu hóa kiểm tra quyền hoặc bỏ xác minh TLS chỉ để validator chạy qua.
- Tránh cấu hình `unsafe_writes: true` trừ khi đã hiểu rủi ro và thật sự bị giới hạn bởi filesystem/container; cơ chế ghi không an toàn có thể tạo khoảng thời gian file chưa hoàn chỉnh cho tiến trình khác đọc.

## 8. Phân biệt validate với check mode, diff mode và backup

Một playbook đáng tin cậy thường kết hợp nhiều cơ chế:

| Cơ chế | Hoạt động | Không đảm bảo |
| --- | --- | --- |
| `validate` | Dùng lệnh validator kiểm tra file tạm trước thay thế | Ứng dụng chạy khỏe sau reload; correctness ngoài phạm vi validator |
| `--syntax-check` | Kiểm tra cấu trúc playbook | Cấu hình ứng dụng đã render hợp lệ |
| `--check` | Mô phỏng thay đổi nơi module hỗ trợ | Thực thi y hệt production hoặc chạy validator trong mọi trường hợp |
| `--diff` | Hiển thị thay đổi nội dung khi module hỗ trợ | Không lộ bí mật và không gây tác dụng phụ |
| `backup: true` | Giữ bản sao file cũ theo hành vi module | Tự khôi phục khi lỗi; transaction toàn bộ hạ tầng |
| `notify` + handler | Reload/restart theo sự kiện thay đổi | Kiểm tra ứng dụng khỏe sau reload hoặc không có lỗi khác |
| Health check | Kiểm tra tác động thực sau triển khai | Bao quát mọi ca nghiệp vụ |

Ví dụ một đoạn cấu hình production có kiểm tra đầy đủ:

```yaml
- name: Cập nhật cấu hình có validate và sao lưu
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
    backup: true
    validate: "/usr/local/bin/check-app-conf %s"
  become: true
  notify: Reload example app
```

Lệnh `/usr/local/bin/check-app-conf` phải được chuẩn bị sẵn theo yêu cầu của hệ thống, không thuộc Ansible mặc định. Khi file đã hợp lệ và không có khác biệt, module có thể trả `ok`, handler không được notify từ task này; khi nội dung đổi thành công, module có thể trả `changed` và handler được yêu cầu.

**Chú ý quan trọng:** trong một play có nhiều task, handler có thể đã được notify bởi **task khác**. Do đó không thể suy luận rằng “một task validate thất bại thì handler chắc chắn không bao giờ chạy”; phải xem toàn bộ luồng task và cách xử lý lỗi/handlers của playbook.

## 9. Trình tự triển khai nhiều máy có kiểm soát

Đối với cấu hình có ảnh hưởng sản xuất, không nên chạy ngay lên tất cả hosts chỉ vì đã có `validate`.

Một quy trình khuyến nghị:

1. **Chọn đúng host:** xem `ansible-inventory --graph` và `ansible-playbook --list-hosts`; tách staging/production.
2. **Kiểm tra input:** dùng `assert` cho biến quan trọng như hostname, port, backend, danh sách path/certificate.
3. **Kiểm tra ở lab/staging:** chạy validator bằng tay với candidate tương tự để xác nhận exit code và đường dẫn include.
4. **Chạy Ansible syntax/check/diff:** đánh giá sự khác biệt dự kiến; không đặt niềm tin duy nhất vào check mode.
5. **Thử áp dụng thật trên một host:** `--limit web01`, bật `backup: true`, xác minh thay đổi và health check.
6. **Mở rộng có kiểm soát:** nếu cần rollout từng lô, dùng playbook với `serial` và handler; đánh giá mức song song `forks` và sức chịu tải.
7. **Quan sát và phục hồi:** ghi nhận kết quả kiểm tra, backup path nếu có, xây dựng thủ tục revert; dùng các chỉ số ứng dụng sau reload để quyết định tiếp tục.

Ví dụ các lệnh chuẩn bị:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini deploy-config.yml --syntax-check
ansible-playbook -i inventory.ini deploy-config.yml --list-hosts
ansible-playbook -i inventory.ini deploy-config.yml --check --diff --limit web01
ansible-playbook -i inventory.ini deploy-config.yml --limit web01
```

Dùng `--diff` thận trọng khi cấu hình có secrets: diff có thể đưa nội dung file vào log/CI. Có thể cấu hình `diff: false` cho task nhạy cảm và quản lý `no_log` theo chính sách.

## 10. Giới hạn của validate và những trường hợp cần thiết kế riêng

`validate` rất hữu ích nhưng không phải một cơ chế xác thực toàn diện:

- **Chỉ kiểm tra những gì validator biết:** JSON parser không xác nhận giá trị `port` có được ứng dụng hỗ trợ, cổng đã bị chiếm hoặc tài khoản có quyền.
- **Đường dẫn tạm khác đích:** validator có thể phụ thuộc tên file, đường dẫn include, quyền hoặc thư mục làm việc; cần kiểm tra trong ngữ cảnh tương đương sau triển khai.
- **Nhiều tệp liên quan:** nếu hai template phải thay đổi cùng nhau, validate từng candidate không tạo thành transaction nhất quán. Cần quy trình staging toàn bộ cấu hình và kiểm tra trước khi chuyển đổi.
- **Không bảo đảm reload thành công:** dịch vụ có thể thất bại vì tình trạng runtime dù cấu hình hợp lệ.
- **Không tự động rollback:** `backup: true` chỉ lưu bản cũ; phục hồi là bước riêng có xác nhận.
- **Không thay cho phân quyền:** validator không ngăn chạy nhầm host nếu inventory hoặc `--limit` sai.
- **Không tự động chống chạy đồng thời:** một pipeline khác có thể chỉnh cùng file sau thời điểm kiểm tra. Cần điều phối thay đổi và kiểm soát quyền ghi.
- **Lệnh kiểm tra có thể tạo tác dụng phụ:** chỉ dùng công cụ hoặc script đã review, ưu tiên chế độ chỉ kiểm tra thay vì khởi chạy/restart dịch vụ trong validator.

Ví dụ các trường hợp cần thêm bước chuyên dụng: cấu hình Nginx tham chiếu certificate chưa được triển khai; cấu hình HAProxy chỉ hợp lệ khi tập backend phù hợp; cấu hình database có syntax đúng nhưng chưa có người dùng/extension cần thiết; chính sách sudoers có cú pháp đúng nhưng quyền quá rộng. Những kiểm tra này cần vượt ra ngoài một validator theo file.

## 11. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Module báo `validate must contain %s` | Lệnh không có placeholder | Thêm `%s` tại vị trí đối số đường dẫn candidate |
| `No such file or directory` khi chạy validator | Binary không tồn tại trên host hoặc đường dẫn khác | Kiểm tra cài đặt và đường dẫn trên managed node, không chỉ controller |
| Validation thất bại dù nội dung trông đúng | Validator đọc include hoặc file phụ, yêu cầu quyền, schema đặc thù | Chạy validator trên file tạm tương đương trong staging, đọc exit code và thông báo |
| Có `|`/`&&`/`>` trong validate nhưng lệnh không hoạt động | Module không chạy lệnh qua shell | Dùng script wrapper tin cậy nhận đường dẫn `%s` |
| File đích không thay đổi sau task | Validator trả nonzero hoặc nội dung đã giống file hiện tại | Phân biệt `failed` và `ok`, đọc task result |
| Task dùng `connection: local` nhưng validator kiểm tra nhầm controller | Tác vụ đang thực thi tại localhost | Kiểm tra `ansible_connection`, `delegate_to` và host pattern |
| `visudo` báo lỗi hoặc bị từ chối quyền | Sudoers fragment lỗi, quyền không phù hợp | Xác minh command, cú pháp, quyền root và chính sách sudoers |
| `nginx -t -c %s` qua nhưng reload lỗi | Cấu hình phụ thuộc runtime, file include/cert, permission hoặc trạng thái daemon | Kiểm tra tích hợp toàn bộ config, journal/log và health check |
| Check mode không thể xác nhận validator chạy như production | Module chỉ mô phỏng hoặc không có candidate thực | Test áp dụng trên staging, không dùng `--check` làm bằng chứng cuối |
| Backup có nhưng không có rollback | Backup không tự thực hiện phục hồi | Thiết kế thao tác restore rõ ràng, xác minh nội dung và quyền file |
| Output/diff làm lộ thông tin bí mật | Nội dung file chứa token/password | Giới hạn logs, `no_log`/`diff: false` cho task phù hợp, dùng secret manager |
| Kết quả khác nhau giữa web01 và web02 | Phiên bản validator, thư viện hoặc config phụ trợ khác nhau | Kiểm tra phiên bản và phụ thuộc ở từng host, chuẩn hóa trước rollout |

Nếu lỗi khó xác định, hãy thử với **một host đã được phép quản lý**, bật mức verbosity vừa đủ, xem thông báo validator và xác định nó chạy trên máy nào. Không sao chép nguyên log có thông tin nhạy cảm vào issue công khai.

## 12. Bài tập củng cố

1. Tạo thư mục lab và chạy `validate-json.yml` ở phần 5. Giải thích vì sao task JSON lỗi được ghi nhận `failed` nhưng file đích vẫn chứa `port: 8080`.
2. Đổi validator của JSON thành chuỗi thiếu `%s`, quan sát lỗi và giải thích vai trò placeholder.
3. Thay JSON hợp lệ bằng JSON lỗi trong task đầu tiên (chỉ ở lab), quan sát module có tạo ra cấu hình đích mới không.
4. Viết một task `template` cho cấu hình ứng dụng sử dụng Jinja2 và bổ sung `validate: "/usr/local/bin/check-app-conf %s"`. Mô tả điều kiện cần có trên managed node và cách kiểm tra exit code.
5. Giải thích điểm khác nhau giữa `ansible-playbook --syntax-check`, `--check`, `--diff` và `validate`. Với service có stateful data, cần thêm kiểm tra gì sau reload?
6. Với sudoers fragment, giải thích vì sao `visudo -cf %s` có thể phát hiện lỗi cú pháp nhưng chưa chứng minh toàn bộ chính sách phân quyền an toàn.
7. Với một cấu hình Nginx tham chiếu file include và certificate, đề xuất cách thử nghiệm staged đầy đủ thay vì chỉ dựa vào kiểm tra một file.
8. Khi có 50 host production, mô tả cách dùng inventory, `--limit`, `serial`, `backup`, validator và health check để mở rộng thay đổi an toàn.
9. Chỉ ra vấn đề bảo mật khi bật `--diff` cho một template chứa mật khẩu và nêu cách tránh ghi secrets vào log.

**Tiêu chí hoàn thành:** bạn cấu hình được `validate` với `%s`, hiểu validator chạy trên candidate tại nơi thực thi module, chứng minh cấu hình lỗi không thay thế file đích, phân biệt validation với check/diff/backup và biết kết hợp xác thực đầu vào, rollout theo phạm vi cùng kiểm tra runtime trước khi triển khai nhiều máy.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.template](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/template_module.html): `validate`, `backup` và `unsafe_writes` khi render template.
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/copy_module.html): sao chép nội dung với lệnh validation.
- [Ansible — ansible.builtin.lineinfile](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/lineinfile_module.html): kiểm tra syntax khi sửa từng dòng.
- [Ansible — ansible.builtin.replace](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/replace_module.html): kiểm tra nội dung file ứng viên khi thay thế nhiều dòng.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html): cơ chế mô phỏng và xem khác biệt.
- [Ansible — Error handling and handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): hậu quả khi task thất bại và xử lý handler.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html): xử lý bí mật trong tệp biến/template.
