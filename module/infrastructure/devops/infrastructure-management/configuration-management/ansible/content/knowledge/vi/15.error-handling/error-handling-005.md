# Nhóm tác vụ bằng `block` với `rescue` và `always`

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả cấu trúc `block`, `rescue` và `always` cùng thứ tự thực thi của chúng.
- Gom task có chung điều kiện, quyền nâng cao, biến môi trường hoặc tags trong một block.
- Dùng `rescue` để phản ứng với task trả trạng thái `failed`, đọc `ansible_failed_task` và `ansible_failed_result`, rồi phục hồi hoặc báo lỗi.
- Dùng `always` cho việc hoàn tất như xóa tài nguyên tạm và ghi nhận kết quả.
- Phân biệt lỗi task, lỗi kết nối `unreachable` và lỗi định nghĩa task không hợp lệ.
- Thiết kế cơ chế xử lý lỗi không che giấu sự cố, có kiểm tra sau rollback và phù hợp khi triển khai nhiều host.

## 1. Vì sao cần nhóm tác vụ?

Một quy trình triển khai thường gồm nhiều bước: chuẩn bị thư mục, sao lưu cấu hình, cập nhật file, kiểm tra cấu hình và khởi động dịch vụ. Nếu một bước giữa quy trình thất bại, người vận hành có thể cần khôi phục cấu hình trước đó. Dù thành công hay thất bại, một số việc như xóa file tạm hoặc ghi nhận trạng thái vẫn cần được thực hiện.

Ansible cung cấp cấu trúc block gồm ba phần:

- `block`: các task chính chạy theo thứ tự.
- `rescue`: các task xử lý khi một task trong block trả trạng thái `failed`.
- `always`: các task hoàn tất được chạy sau phần block/rescue khi host còn trong luồng thực thi.

```text
                 block
                   |
            Task A thanh cong
                   |
            Task B that bai
                   |
                   v
                 rescue
                   |
          +--------+---------+
          |                  |
     Xu ly thanh cong   Xu ly that bai
          |                  |
          +--------+---------+
                   |
                   v
                 always
                   |
           Ghi nhan / don dep
                   |
                   v
             Task tiep theo
```

Sơ đồ mô tả trường hợp một task trong block trả `failed`. Nếu tất cả task trong block thành công, Ansible bỏ qua rescue và đi tiếp tới always.

Block nhóm task theo luồng xử lý. Nó không tự lặp dữ liệu, không tạo giao dịch nguyên tử và không tự rollback các thay đổi đã diễn ra.

## 2. Cú pháp cơ bản

```yaml
tasks:
  - name: Deploy with error handling
    block:
      - name: Main operation
        ansible.builtin.debug:
          msg: "Run the primary operation"

    rescue:
      - name: Recover after a failed task
        ansible.builtin.debug:
          msg: "Run recovery steps"

    always:
      - name: Finalize the operation
        ansible.builtin.debug:
          msg: "Run finalization steps"
```

Mỗi phần chứa một danh sách task theo cấu trúc playbook thông thường.

| Thành phần | Khi nào chạy? | Mục đích |
| --- | --- | --- |
| `block` | Theo luồng bình thường, từ trên xuống | Thực hiện các bước chính |
| `rescue` | Khi một task trong block trả `failed` | Khôi phục, thu thập lỗi hoặc xử lý sự cố |
| `always` | Sau block/rescue theo luồng thực thi | Dọn dẹp và ghi nhận kết quả cuối |

Nên đặt tên rõ cho block và từng task để log dễ đọc. `rescue` và `always` đều là phần tùy chọn; nếu chỉ cần gom task và kế thừa directives, block có thể đứng độc lập.

### 2.1. Dùng block để kế thừa directives

```yaml
- name: Configure the application
  block:
    - name: Create application directory
      ansible.builtin.file:
        path: /opt/example-app
        state: directory
        owner: app
        group: app
        mode: "0755"

    - name: Deploy application configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0644"
  become: true
```

`become: true` ở cấp block được các task bên trong kế thừa. Có thể đặt các chỉ thị phù hợp khác ở cấp block như `when`, `environment`, `tags` hoặc các tùy chọn nâng quyền. Một số directives được đánh giá ở từng task, không phải chỉ một lần trước khi vào block.

## 3. Luồng thực thi chi tiết

Giả sử block có bốn task:

1. Tạo thư mục ứng dụng.
2. Render file cấu hình.
3. Chạy lệnh kiểm tra cấu hình.
4. Khởi động dịch vụ.

Nếu task thứ ba trả `failed`:

- Task 1 và 2 đã chạy không tự được hoàn tác.
- Ansible dừng các task còn lại trong block trên host đó.
- Các task trong rescue được chạy theo thứ tự.
- Sau rescue, các task trong always được chạy nếu host còn khả năng thực thi.
- Sau block, Ansible tiếp tục theo kết quả và chính sách xử lý lỗi.

```text
block:
  task 1: ok
  task 2: changed
  task 3: failed
  task 4: khong chay

rescue:
  task R1: ok
  task R2: ok

always:
  task A1: ok
  task A2: ok
```

Nếu rescue thành công, Ansible xem lỗi gốc đã được xử lý cho luồng chạy và tiếp tục như thể task block thất bại đã được giải quyết. Tuy nhiên, thống kê vẫn phản ánh số lỗi được rescue, thường qua trường `rescued` trong `PLAY RECAP`. Vì vậy, rescue thành công không có nghĩa không hề xảy ra sự cố.

Nếu task trong rescue lại thất bại, các task còn lại trong rescue dừng trên host đó; always vẫn được thực hiện nếu host còn hoạt động. Sau đó host có thể kết thúc ở trạng thái failed.

## 4. Giới hạn: rescue không xử lý mọi lỗi

Đây là điểm quan trọng nhất khi thiết kế error handling.

`rescue` chỉ được kích hoạt khi task trong block trả về trạng thái `failed`. Lỗi do host không kết nối được hoặc do định nghĩa task không hợp lệ không kích hoạt nhánh rescue/always theo cơ chế block.

| Nhóm sự cố | Ví dụ | Kích hoạt rescue/always? | Hướng xử lý |
| --- | --- | --- | --- |
| Task trả `failed` | Lệnh trả mã thoát khác 0, module từ chối cấu hình | Có thể kích hoạt rescue; sau đó always | Khôi phục hoặc báo lỗi |
| Host `unreachable` | SSH timeout, sai cổng, DNS không phân giải | Không | Sửa kết nối, inventory, credential |
| Task definition không hợp lệ | Sai tên module, cấu trúc task sai | Không | Sửa playbook, collection, cú pháp |

Ví dụ một lệnh chạy được nhưng trả mã thoát khác 0:

```yaml
- name: Check application configuration
  ansible.builtin.command: /usr/sbin/example-check --config /etc/example-app/app.conf
  changed_when: false
```

Nếu chương trình thực thi được nhưng trả mã khác 0, module command thường trả failed và có thể kích hoạt rescue. Ngược lại, nếu Ansible không kết nối được host, module không thể thực thi trên máy đích. Rescue không sửa mạng, DNS, SSH hay credential.

### 4.1. `failed_when` quyết định trạng thái task

Có thể định nghĩa điều kiện lỗi theo hợp đồng của chương trình:

```yaml
- name: Run a health check with an explicit failure condition
  ansible.builtin.command: /usr/local/bin/app-health-check
  register: health_result
  changed_when: false
  failed_when: health_result.rc not in [0, 2]
```

Ví dụ giả định mã thoát 0 và 2 là kết quả chấp nhận được. Mọi mã khác làm task trả failed và có thể kích hoạt rescue. Nếu đặt `failed_when: false` một cách tùy tiện, lỗi sẽ không kích hoạt rescue như mong đợi. Điều kiện phải phản ánh kết quả nghiệp vụ thực tế.

### 4.2. Không nhầm với `ignore_errors`

`ignore_errors: true` cho phép tiếp tục sau một task trả failed, nhưng không tự phục hồi tài nguyên. Nó không xử lý lỗi unreachable, lỗi định nghĩa task hoặc lỗi cú pháp. Dùng rescue khi cần thực hiện hành động phục hồi có chủ đích; chỉ ignore khi lỗi không ảnh hưởng luồng và đã có phương án xử lý rõ ràng.

## 5. Đọc lỗi bằng special variables

Trong phần rescue, Ansible cung cấp hai biến đặc biệt:

- `ansible_failed_task`: đối tượng task trả failed và kích hoạt rescue. Tên task đọc bằng `ansible_failed_task.name`.
- `ansible_failed_result`: kết quả trả về của task thất bại, tương tự dữ liệu một biến register.

Ví dụ:

```yaml
- name: Run validation with diagnostic handling
  block:
    - name: Validate application configuration
      ansible.builtin.command: /usr/local/bin/app-config-check
      changed_when: false

  rescue:
    - name: Report the failed task
      ansible.builtin.debug:
        msg:
          - "Failed task: {{ ansible_failed_task.name }}"
          - "Failure message: {{ ansible_failed_result.msg | default('No message returned') }}"
```

Ví dụ giả định chương trình có trên máy đích và có thể trả mã lỗi. Trong hệ thống thật, không in password, token hoặc nội dung cấu hình nhạy cảm ra log.

### 5.1. Phân nhánh theo task thất bại

```yaml
rescue:
  - name: Recover when configuration validation failed
    ansible.builtin.debug:
      msg: "Restore the previous configuration before retrying."
    when: ansible_failed_task.name == 'Validate application configuration'

  - name: Record an unexpected failure
    ansible.builtin.debug:
      msg: "Manual investigation is required."
    when: ansible_failed_task.name != 'Validate application configuration'
```

Tên task được dùng để minh họa. Trong dự án thật, có thể xem thêm module hoặc dữ liệu lỗi để chọn cách khôi phục phù hợp. Không nên áp dụng cùng một lệnh rollback cho mọi nguyên nhân.

### 5.2. Block lồng nhau

Có thể đặt block bên trong block để tách phạm vi phục hồi:

```yaml
- name: Deploy with nested error handling
  block:
    - name: Main deployment section
      block:
        - name: Run a validation step
          ansible.builtin.command: /usr/local/bin/app-check
          changed_when: false
      rescue:
        - name: Handle validation-specific failure
          ansible.builtin.debug:
            msg: "The inner block handled its validation error."

  rescue:
    - name: Handle an outer deployment failure
      ansible.builtin.debug:
        msg: "An unhandled failure reached the outer block."
```

Nếu inner rescue xử lý thành công, outer rescue không được kích hoạt chỉ vì lỗi ban đầu đó. Từ `ansible-core 2.14`, `ansible_failed_task` và `ansible_failed_result` được truyền từ block bên trong sang rescue của block ngoài khi lỗi chưa được xử lý ở trong. Nếu phụ thuộc hành vi này, hãy chốt phiên bản Ansible tương ứng.

## 6. Dùng `always` cho dọn dẹp và hoàn tất

Always phù hợp với các thao tác cần chạy sau luồng chính, miễn host còn khả năng thực thi:

- Xóa file tạm hoặc thư mục staging của lượt chạy.
- Ghi nhận kết quả và thời điểm hoàn tất.
- Thu hồi lock hoặc dừng tiến trình kiểm thử.
- Thu thập thông tin chẩn đoán không chứa secret.
- Giải phóng tài nguyên tạm được tạo cho tác vụ.

Ví dụ:

```yaml
- name: Run a temporary operation
  block:
    - name: Create a temporary marker
      ansible.builtin.copy:
        dest: /tmp/example-deploy.marker
        content: "deployment started"
        mode: "0600"

    - name: Validate application
      ansible.builtin.command: /usr/local/bin/app-check
      changed_when: false

  always:
    - name: Remove the temporary marker
      ansible.builtin.file:
        path: /tmp/example-deploy.marker
        state: absent
```

Đường dẫn cố định trong ví dụ có thể va chạm với tác vụ khác. Trong production nên dùng thư mục tạm riêng có định danh cho từng lượt chạy, giới hạn quyền và chỉ xóa đúng tài nguyên do chính play tạo ra.

**Always không phải bảo đảm tuyệt đối.** Lỗi task definition không hợp lệ và host unreachable không kích hoạt nhánh always của block. Nếu cần cleanup ngay cả khi host mất kết nối, hãy thiết kế cơ chế bên ngoài playbook như lease tự hết hạn, cleanup phía controller hoặc quy trình phục hồi độc lập.

Task cleanup cũng có thể thất bại do quyền, filesystem read-only hoặc tài nguyên đã biến mất. Không tự động ignore mọi lỗi cleanup; phải ghi nhận nếu tài nguyên chưa được giải phóng.

## 7. Directives ở cấp block

Một số chỉ thị đặt ở cấp block được các task bên trong kế thừa, ví dụ:

- `become`, `become_user` và tùy chọn nâng quyền.
- `when` để đánh giá điều kiện cho các task trong block.
- `environment` để đặt biến môi trường.
- `tags` để nhóm task theo mục đích.
- Các directives khác mà Ansible hỗ trợ ở cấp task/block.

Ví dụ:

```yaml
- name: Maintain the application service
  block:
    - name: Install application
      ansible.builtin.package:
        name: example-app
        state: present

    - name: Deploy service configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        mode: "0644"

    - name: Ensure the service is running
      ansible.builtin.service:
        name: example-app
        state: started

  become: true
  when: ansible_facts['os_family'] in ['Debian', 'RedHat']
  tags:
    - application
```

Điều kiện `when` ở cấp block được đánh giá cho từng task; nó không phải điều kiện chỉ được tính đúng một lần trước khi vào block. Nếu biến thay đổi trong quá trình chạy, cần hiểu thời điểm đánh giá của từng task.

Block nhóm một đơn vị task; nó không thay thế role hoặc play. Khi quy trình lớn, hãy tách thành role hoặc file task có ranh giới rõ ràng, rồi dùng block ở nơi cần xử lý lỗi chung.

## 8. Phục hồi thay đổi và rollback có kiểm soát

`rescue` không tự rollback. Người viết phải cung cấp các task phục hồi phù hợp với ứng dụng và dữ liệu. Một quy trình thường gồm:

1. Lưu phiên bản cấu hình hoặc release hiện tại.
2. Thử triển khai cấu hình mới.
3. Kiểm tra cú pháp và health check.
4. Nếu lỗi, khôi phục phiên bản trước.
5. Kiểm tra trạng thái sau restore.
6. Dù thành công hay thất bại, giải phóng tài nguyên tạm.

Mẫu cấu trúc minh họa:

```yaml
- name: Deploy configuration with recovery
  block:
    - name: Save the current configuration
      ansible.builtin.copy:
        src: /etc/example-app/app.conf
        dest: /var/backups/example-app/app.conf.previous
        remote_src: true
        mode: preserve
      become: true

    - name: Deploy the new configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0644"
      become: true

    - name: Validate the new configuration
      ansible.builtin.command: /usr/local/bin/example-app --check-config
      changed_when: false

    - name: Restart the application
      ansible.builtin.service:
        name: example-app
        state: restarted
      become: true

  rescue:
    - name: Restore the previous configuration
      ansible.builtin.copy:
        src: /var/backups/example-app/app.conf.previous
        dest: /etc/example-app/app.conf
        remote_src: true
        owner: root
        group: root
        mode: "0644"
      become: true

    - name: Recheck restored configuration
      ansible.builtin.command: /usr/local/bin/example-app --check-config
      changed_when: false

    - name: Restart with restored configuration
      ansible.builtin.service:
        name: example-app
        state: restarted
      become: true

  always:
    - name: Record finalization
      ansible.builtin.debug:
        msg: "Deployment block reached finalization."
```

**Mẫu này cần điều chỉnh trước khi dùng thật.** Nó giả định file cấu hình cũ tồn tại, thư mục backup đã có và lệnh kiểm tra hợp lệ. Nếu đây là cài mới, bước backup sẽ thất bại và rescue không có file để restore. Production cần xử lý riêng trường hợp chưa có cấu hình cũ.

Với nhiều ứng dụng, triển khai vào thư mục release có phiên bản rồi chuyển symlink/current release sau khi kiểm tra thường dễ rollback hơn ghi đè trực tiếp cấu hình đang chạy. Dù chọn cách nào, phải kiểm tra cả trạng thái sau phục hồi.

### 8.1. Những điều cần xác minh sau rollback

- Backup được tạo trên đúng host và đúng phiên bản chưa?
- File backup có quyền/owner phù hợp không?
- Có tác vụ khác đang cập nhật cùng file không?
- Dịch vụ đã nạp lại cấu hình cũ chưa?
- Health check sau restore có thành công không?
- Nếu task restore thất bại, playbook có báo rõ cần can thiệp thủ công không?

Không báo triển khai thành công chỉ vì rescue đã chạy; phải xác nhận trạng thái đích.

## 9. Kết hợp với handlers

Handler thường chạy ở cuối play khi được task thông báo qua `notify`. Nếu một task đã báo `changed` nhưng task khác sau đó thất bại trên cùng host, handler mặc định có thể không chạy trên host failed. Điều này có thể để file cấu hình mới nằm trên đĩa trong khi dịch vụ chưa nạp cấu hình mới.

Có thể cân nhắc `force_handlers: true` ở play, `--force-handlers` khi chạy CLI hoặc flush handlers có chủ đích trong rescue:

```yaml
- name: Deploy and flush notified handlers during recovery
  block:
    - name: Update application configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
      notify: Restart example app

    - name: Validate deployment
      ansible.builtin.command: /usr/local/bin/example-app --check-config
      changed_when: false

  rescue:
    - name: Run handlers already notified
      ansible.builtin.meta: flush_handlers

  handlers:
    - name: Restart example app
      ansible.builtin.service:
        name: example-app
        state: restarted
      become: true
```

Ví dụ chỉ minh họa việc chạy handler đã được notify bằng `meta: flush_handlers`. Cần đánh giá trạng thái cấu hình trước khi restart; restart không tự sửa được một file cấu hình sai. Ngay cả khi bật force handlers, host unreachable vẫn có thể ngăn handler thực thi.

## 10. Ảnh hưởng tới PLAY RECAP và chính sách dừng play

Khi rescue thành công, lỗi gốc được xử lý để luồng chạy tiếp, nhưng thống kê vẫn ghi nhận số sự cố đã được rescue.

Ví dụ recap minh họa:

```text
PLAY RECAP ************************************************************
localhost : ok=5 changed=1 unreachable=0 failed=0 skipped=0 rescued=1 ignored=0
```

Số liệu phụ thuộc nội dung play và callback. Điểm cần nhớ là `rescued=1` cho biết đã có task thất bại được xử lý qua rescue. Không chỉ nhìn `failed=0` rồi kết luận không có sự cố.

### 10.1. `any_errors_fatal`

Nếu một lỗi chưa được xử lý phải dừng play trên tất cả host, có thể dùng:

```yaml
- name: Critical maintenance
  hosts: all
  any_errors_fatal: true

  tasks:
    - name: Check a critical precondition
      block:
        - name: Verify maintenance readiness
          ansible.builtin.command: /usr/local/bin/check-maintenance-ready
          changed_when: false
      rescue:
        - name: Stop when recovery cannot make the host safe
          ansible.builtin.fail:
            msg: "Critical precondition failed; stop the rollout."
```

`any_errors_fatal` áp dụng cho lỗi task chưa được xử lý. Nếu rescue thành công, lỗi gốc được coi là đã xử lý để tiếp tục. Nếu rescue gọi fail hoặc một task phục hồi khác thất bại, lỗi chưa được xử lý có thể lan tới play theo chính sách.

### 10.2. `serial` và `max_fail_percentage`

Trong rolling deployment có thể giới hạn số host lỗi theo từng batch:

```yaml
- name: Rolling deployment with a failure threshold
  hosts: web
  serial: 10
  max_fail_percentage: 20

  tasks:
    - name: Illustrative deployment step
      ansible.builtin.debug:
        msg: "A real deployment task would run here."
```

Ví dụ chỉ minh họa cấu hình batch. `max_fail_percentage` áp dụng theo batch khi dùng `serial`. Ngưỡng phải bị vượt quá mới kích hoạt dừng; không chỉ bằng ngưỡng. Lỗi đã được rescue thành công không được tính như một lỗi chưa xử lý cho quyết định ngưỡng.

## 11. Thực hành trên localhost

Bài tập tạo lỗi có chủ đích bằng module `ansible.builtin.fail`, không cần SSH hoặc hạ tầng bên ngoài. Ta sẽ quan sát task trong block dừng, rescue chạy và always được thực thi.

Lưu file `block-rescue-demo.yml`:

```yaml
---
- name: Practice block, rescue and always
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    simulate_failure: true
    practice_dir: /tmp/ansible-block-rescue-demo

  pre_tasks:
    - name: Prepare the practice directory
      ansible.builtin.file:
        path: "{{ practice_dir }}"
        state: directory
        mode: "0700"

  tasks:
    - name: Demonstrate recovery and finalization
      block:
        - name: Create a marker before the operation
          ansible.builtin.copy:
            dest: "{{ practice_dir }}/started.txt"
            content: "The block started."
            mode: "0600"

        - name: Simulate a failed operation
          ansible.builtin.fail:
            msg: "Intentional failure to activate rescue."
          when: simulate_failure | bool

        - name: This task will not run after the failure
          ansible.builtin.debug:
            msg: "This message should not appear."

      rescue:
        - name: Display the failed task name
          ansible.builtin.debug:
            msg: "Failed task: {{ ansible_failed_task.name }}"

        - name: Display the failure reason
          ansible.builtin.debug:
            msg: "{{ ansible_failed_result.msg | default('No message') }}"

        - name: Write a recovery marker
          ansible.builtin.copy:
            dest: "{{ practice_dir }}/rescued.txt"
            content: "The rescue section completed."
            mode: "0600"

      always:
        - name: Announce finalization
          ansible.builtin.debug:
            msg: "The always section has been reached."

        - name: Remove the temporary start marker
          ansible.builtin.file:
            path: "{{ practice_dir }}/started.txt"
            state: absent

    - name: Verify the rescue marker
      ansible.builtin.stat:
        path: "{{ practice_dir }}/rescued.txt"
      register: recovery_marker

    - name: Confirm recovery was recorded
      ansible.builtin.assert:
        that:
          - "recovery_marker.stat.exists"
        fail_msg: "The rescue marker was not created."

  post_tasks:
    - name: Remove the exercise directory
      ansible.builtin.file:
        path: "{{ practice_dir }}"
        state: absent
```

Playbook tạo thư mục riêng trong `/tmp/ansible-block-rescue-demo`, ghi marker, mô phỏng lỗi, ghi marker phục hồi rồi xóa thư mục ở post_tasks. Nếu đường dẫn này đang chứa dữ liệu của bạn, hãy đổi `practice_dir` sang thư mục riêng trước khi chạy; task cuối sẽ xóa toàn bộ thư mục đó.

### 11.1. Kiểm tra cú pháp và danh sách host

```bash
ansible-playbook -i 'localhost,' block-rescue-demo.yml --syntax-check
ansible-playbook -i 'localhost,' block-rescue-demo.yml --list-hosts
```

Dấu phẩy trong `'localhost,'` là inventory inline. `connection: local` không cần SSH.

### 11.2. Chạy và quan sát

```bash
ansible-playbook -i 'localhost,' block-rescue-demo.yml
```

Luồng kết quả dự kiến:

```text
TASK [Create a marker before the operation] **************************
changed: [localhost]

TASK [Simulate a failed operation] ***********************************
fatal: [localhost]: FAILED! => {"msg": "Intentional failure..."}

TASK [Display the failed task name] **********************************
ok: [localhost] => {
    "msg": "Failed task: Simulate a failed operation"
}

TASK [Display the failure reason] ************************************
ok: [localhost] => {
    "msg": "Intentional failure to activate rescue."
}

TASK [Write a recovery marker] ****************************************
changed: [localhost]

TASK [Announce finalization] ******************************************
ok: [localhost] => {
    "msg": "The always section has been reached."
}

TASK [Remove the temporary start marker] *****************************
changed: [localhost]
```

Các bước sau block kiểm tra marker phục hồi rồi dọn thư mục. Khi rescue thành công, play có thể tiếp tục; recap vẫn có trường `rescued`.

### 11.3. Chạy không tạo lỗi

Đổi biến thành:

```yaml
simulate_failure: false
```

Task mô phỏng lỗi bị skipped do điều kiện false; task tiếp theo trong block chạy bình thường. Rescue không chạy vì không có lỗi; always vẫn chạy và dọn marker.

### 11.4. Quan sát rescue thất bại

Có thể tạm sửa một task trong rescue để chủ động gọi `ansible.builtin.fail`. Task sau trong rescue sẽ không chạy, nhưng always vẫn được thực hiện khi host còn khả năng. Sau khi thử, khôi phục nội dung gốc.

## 12. Lỗi thiết kế thường gặp

| Cách hiểu sai | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| Nghĩ rescue xử lý mọi lỗi | Rescue chỉ chạy khi task trả failed | Phân biệt failed, unreachable và lỗi định nghĩa |
| Dùng always để cleanup khi SSH mất kết nối | Host unreachable không kích hoạt always của block | Có cleanup ngoài host hoặc lease tự hết hạn |
| Cho rằng rescue tự rollback | Rescue chỉ chạy các task do người viết khai báo | Lưu trạng thái trước và viết restore có kiểm tra |
| Backup sau khi ghi đè file | Bản cũ đã mất | Backup trước hoặc dùng release có version |
| Ignore errors tràn lan | Che lỗi task, không phục hồi trạng thái | Dùng rescue theo nguyên nhân |
| Rescue thành công nghĩa là không có sự cố | Recap vẫn ghi rescued | Theo dõi rescued và lưu log điều tra |
| Cleanup dùng đường dẫn cố định chung | Có thể xóa dữ liệu lượt chạy khác | Dùng thư mục riêng có định danh và quyền hạn chế |
| Cleanup lỗi nhưng vẫn báo hoàn tất | Tài nguyên tạm có thể còn tồn tại | Kiểm tra kết quả cleanup |
| Handler không chạy sau lỗi | Handler mặc định có thể bị bỏ qua trên host failed | Cân nhắc force_handlers hoặc flush_handlers sau khi đánh giá |
| Một block quá lớn | Khó xác định ranh giới rollback | Chia block theo đơn vị nghiệp vụ |

### 12.1. Không biến rescue thành thành công giả

Một rescue chỉ in thông báo “continue” không chứng minh hệ thống đã phục hồi:

```yaml
rescue:
  - name: Ignore everything
    ansible.builtin.debug:
      msg: "Something failed, but continue."
```

Rescue có trách nhiệm nên thực hiện một việc rõ ràng: khôi phục, chọn phương án dự phòng, thu thập bằng chứng và dừng, hoặc đưa hệ thống về trạng thái an toàn. Nếu không thể khôi phục, hãy gọi `ansible.builtin.fail` với thông báo phù hợp thay vì âm thầm tiếp tục.

## 13. Quy trình áp dụng cho nhiều host

Trước lần triển khai thật, hãy xác định:

1. **Ranh giới block:** task nào tạo thành một đơn vị công việc cần khôi phục cùng nhau?
2. **Loại lỗi:** lỗi nào trả failed, lỗi nào là unreachable hoặc lỗi định nghĩa?
3. **Bằng chứng trước thay đổi:** backup, release hiện hành, checksum và thông tin cần phục hồi đã có chưa?
4. **Kế hoạch rescue:** task nào đưa host về trạng thái an toàn? Có kiểm tra sau restore không?
5. **Việc always:** tài nguyên tạm nào cần giải phóng? Cleanup có thể chạy ở host nào?
6. **Handler:** cấu hình đã đổi nhưng dịch vụ chưa restart thì trạng thái nào chấp nhận được?
7. **Chính sách rollout:** dùng serial, max_fail_percentage hay any_errors_fatal để quyết định dừng?
8. **Quan sát kết quả:** đọc log task, PLAY RECAP, rescued và lỗi cleanup; không chỉ nhìn failed=0.

Kết hợp các bước kiểm tra:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --list-hosts
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --check --diff
```

Check mode không mô phỏng hoàn hảo mọi module hoặc nhánh rescue. Module fail có thể vẫn trả trạng thái failed trong check mode; cleanup phụ thuộc tài nguyên chưa được tạo cũng có thể cho kết quả khác lúc chạy thật. Thử trên staging và đọc khả năng hỗ trợ của từng module.

Với triển khai nhạy cảm, lưu log theo host, phiên bản playbook/collection, inventory, người chạy và thời điểm. Không đưa secret vào log; dùng Vault/credential store và `no_log: true` có chọn lọc.

## 14. Câu hỏi tự kiểm tra

**1. Block có tác dụng gì khi không có rescue và always?**  
Nó vẫn nhóm task và cho phép task kế thừa directives ở cấp block.

**2. Khi nào rescue chạy?**  
Khi một task trong block trả trạng thái failed.

**3. Host unreachable có kích hoạt rescue hoặc always không?**  
Không theo cơ chế block thông thường. Cần xử lý kết nối và cơ chế phục hồi riêng.

**4. Always có bảo đảm cleanup khi task definition sai không?**  
Không. Lỗi định nghĩa task không hợp lệ không kích hoạt nhánh block.

**5. `ansible_failed_task.name` cho biết gì?**  
Tên task đã trả failed và kích hoạt rescue.

**6. `ansible_failed_result` dùng để làm gì?**  
Đọc kết quả trả về của task thất bại mà không cần đăng ký riêng task đó chỉ để sử dụng trong rescue.

**7. Rescue thành công có còn được ghi nhận trong recap không?**  
Có. Trường rescued thể hiện số lỗi được xử lý qua rescue.

**8. Rescue có tự khôi phục thay đổi trước khi lỗi không?**  
Không. Phải viết các task backup/restore hoặc chiến lược rollback cụ thể.

**9. Vì sao handler có thể không chạy sau lỗi task?**  
Mặc định handler được notify có thể không chạy trên host failed; có thể cân nhắc force_handlers hoặc flush_handlers.

**10. Cleanup trong always thất bại thì sao?**  
Task cleanup cũng có thể làm host thất bại; cần điều tra thay vì mặc định bỏ qua.

**11. Có nên dùng ignore_errors thay rescue?**  
Không. Ignore chỉ bỏ qua một số lỗi task; rescue cho phép thực hiện phục hồi có chủ đích.

**12. Rescue thành công có nghĩa triển khai hoàn toàn không có lỗi?**  
Không. Cần ghi nhận rescued, xác minh trạng thái sau phục hồi và quyết định có cảnh báo hoặc dừng rollout hay không.

## Tài liệu chính thức

- [Blocks — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): cú pháp block/rescue/always, directives kế thừa và giới hạn xử lý lỗi.
- [Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): ignore_errors, ignore_unreachable, handlers và chính sách dừng play.
- [Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): phạm vi và ý nghĩa các keyword, gồm any_errors_fatal và max_fail_percentage.
- [Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): notify, handler và thời điểm thực thi.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): dự đoán thay đổi và giới hạn check mode.
