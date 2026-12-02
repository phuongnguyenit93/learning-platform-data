# Kiểm tra đường lỗi, phục hồi và giới hạn mô phỏng bằng container trong Ansible

## 1. Vì sao kiểm thử Ansible phải bao gồm đường lỗi?

Một playbook cấu hình hạ tầng thường trông đúng khi mọi điều kiện thuận lợi: máy truy cập được, gói phần mềm tải về thành công, cấu hình hợp lệ và dịch vụ khởi động như dự kiến. Tuy nhiên trong vận hành nhiều máy, những điều kiện này có thể bị phá vỡ giữa chừng. Mạng bị gián đoạn, một package repository trả lỗi, file cấu hình có giá trị sai, task chuyển đổi dữ liệu thất bại hoặc một host không đủ quyền. Chỉ chạy playbook trên đường thành công (*happy path*) sẽ bỏ sót những rủi ro ảnh hưởng trực tiếp đến khả năng phục hồi hệ thống.

Trong chương **Kiểm thử** của lộ trình quản lý cấu hình hạ tầng bằng Ansible, cần kiểm tra ba nhóm hành vi:

1. **Đường lỗi (*failure path*):** Một task bị lỗi như thế nào? Ansible tiếp tục, dừng host hay dừng toàn bộ đợt chạy? Các task và handler nào thực sự được gọi?
2. **Phục hồi (*recovery*):** Sau một lỗi có thể đưa cấu hình về trạng thái đã biết, ghi nhận sự cố và dừng rollout đúng lúc không? Phục hồi có được kiểm chứng bằng trạng thái thật không?
3. **Giới hạn mô phỏng:** Container, check mode hoặc môi trường thử nghiệm có thể xác nhận điều gì, và các yếu tố nào cần chuyển sang VM, staging hoặc hạ tầng gần production để kiểm tra?

Mục tiêu là xây dựng kiểm thử có **đầu vào rõ, lỗi được tiêm có kiểm soát, trạng thái kỳ vọng và bằng chứng**. Bài gồm một lab trên `localhost` không cần root và một kịch bản Molecule với Docker để minh họa kiểm thử role, idempotency, drift và hồi phục.

> **Quy tắc an toàn của bài thực hành:** Chỉ tiêm lỗi trong thư mục tạm của lab hoặc container thử nghiệm được cấp phép. Các ví dụ cố ý làm một task thất bại chỉ để quan sát cơ chế xử lý của Ansible; không chạy chúng trên inventory production, dịch vụ dùng chung hoặc host chứa dữ liệu thật.

## 2. Phân loại lỗi trước khi viết cơ chế cứu hộ

Không phải mọi lỗi đều có cùng ý nghĩa đối với Ansible:

| Tình huống | Trạng thái/biểu hiện | Hành vi cần nhận biết | Kiểm thử tiêu biểu |
| --- | --- | --- | --- |
| Task trả `failed` | Module trả lỗi, `assert` không đạt, `fail` được gọi, hoặc `failed_when` đánh giá thành true. | Task trong `block` có thể kích hoạt `rescue`. | Tiêm lỗi sau khi ghi một file mới và kiểm tra phục hồi. |
| Host `UNREACHABLE` | SSH/WinRM/PSRP không thể thiết lập phiên hoặc thực thi module. | Không phải lỗi task thông thường; `rescue`/`always` của block **không được bảo đảm chạy** khi host unreachable. | Chặn đường mạng giữa controller và VM thử nghiệm, quan sát recap. |
| Lỗi cú pháp/định nghĩa task | YAML sai, tên module sai hoặc các lỗi không thể phân tích playbook. | Ansible có thể dừng trước khi vào block; `rescue` không xử lý được. | `--syntax-check`, `ansible-lint` trước thực thi. |
| Task bị `skipped` | Điều kiện `when` không thỏa hoặc tag/limit loại task. | Không đồng nghĩa `failed`; không kích hoạt `rescue`. | Chạy một nhánh `when` false và kiểm tra task không xảy ra. |
| Task `changed` và đã `notify` | Một thay đổi được ghi nhận, handler được xếp lịch. | Handler thường chạy ở điểm xử lý sau đó; thất bại trước thời điểm đó có thể ngăn handler chạy. | Thay file, tiêm lỗi trước flush, kiểm tra trạng thái dịch vụ. |
| `ignore_errors: true` | Task vẫn có thể báo thất bại nhưng play tiếp tục. | Việc tiếp tục **không tự chứng minh** hệ thống đã hồi phục; có thể che lỗi cần dừng rollout. | So sánh với `block`/`rescue` có kiểm tra hậu điều kiện. |
| Lỗi biến/configuration ở runtime | Biến bắt buộc thiếu, giá trị biến sai kiểu hoặc template không render được. | Có thể thất bại trước khi vào task có cơ chế phục hồi. | `assert` đầu vào và kiểm thử các biến cố ý không hợp lệ. |

Theo tài liệu Ansible, `rescue` xử lý task đã vào trạng thái `failed` trong `block`. Lỗi task không hợp lệ và host `UNREACHABLE` không kích hoạt `rescue` hoặc `always` theo cơ chế thông thường; muốn thử lại host unreachable cần các biện pháp kết nối/điều phối riêng như `meta: clear_host_errors` khi thích hợp.

Một playbook có thể có `rescued=1` trong recap và **exit code thành công** khi tất cả tác vụ `rescue` hoàn tất. Vì thế test phải đánh giá cả **trạng thái hệ thống sau phục hồi** và **ý nghĩa nghiệp vụ của lỗi đã xảy ra**, không chỉ nhìn một mã thoát.

## 3. Tầng kiểm thử: từ cú pháp tới môi trường thật

Không nên đẩy mọi phép kiểm thử vào cùng một container. Mỗi tầng có giá trị và giới hạn riêng:

| Tầng | Công cụ | Điều kiểm chứng được | Giới hạn |
| --- | --- | --- | --- |
| Tĩnh | `ansible-playbook --syntax-check`, `ansible-lint`, review YAML | Cú pháp playbook, cấu trúc cơ bản, một số anti-pattern. | Không chạy module, không kiểm tra mạng/service. |
| Dự đoán thay đổi | `--check --diff` trên inventory lab | Thay đổi module có hỗ trợ check/diff mode dự kiến thực hiện. | Không thay thế việc cài thật và kiểm tra sau thay đổi; một số module không mô phỏng đầy đủ. |
| Thực thi cục bộ | `hosts: localhost`, `connection: local` | Flow điều kiện, `block`/`rescue`, file, biến, phép assert. | Không mô phỏng SSH, systemd, reboot hoặc cloud API. |
| Role/component | Molecule + Docker/Podman | Converge, idempotency, trạng thái file, một số thao tác package/process và drift có thể mô phỏng. | Container chia sẻ kernel, thường thiếu systemd/PID 1, capability và mạng tương đương VM. |
| Tích hợp | VM thử nghiệm hoặc môi trường staging gần production | SSH/WinRM, systemd, reboot, package dependency, ACL, networking và các tình huống thực hơn. | Tốn công và chi phí; vẫn khác production về tải, topology hoặc dữ liệu. |
| Rollout có kiểm soát | Canary, `serial`, health check, quan sát cảnh báo | Hành vi trên nền tảng thật, điều kiện dừng và quy trình người vận hành. | Không bảo đảm đã kiểm thử mọi sự cố hiếm gặp. |

Thứ tự khuyến nghị: **syntax/lint → test logic nhỏ → role/container → VM/staging → canary/production có phê duyệt**. Việc một container pass chỉ cho biết những điều đã được đo trong điều kiện container. Với role quản lý service hệ thống hoặc kernel, VM/staging là bước xác minh cần thiết.

```mermaid
flowchart TD
    A["Thay đổi role / playbook"] --> B["Syntax + lint"]
    B --> C["Test đường thành công và đường lỗi"]
    C --> D["Molecule: converge + idempotence + verify"]
    D --> E["Molecule: side effect → sửa drift → verify"]
    E --> F{"Có yếu tố host/kernel/systemd/SSH?"}
    F -->|Có| G["VM / staging integration test"]
    F -->|Không| H["Kiểm tra acceptance và giới hạn phạm vi"]
    G --> H
    H --> I["Canary + quan sát trước rollout"]
```

## 4. Thiết kế hợp đồng kiểm thử negative path

Mỗi trường hợp kiểm thử cần xác định **lỗi được tiêm ở đâu**, **kết quả mong đợi** và **bằng chứng nào chứng minh được kết quả**. Ví dụ với một role cập nhật file cấu hình ứng dụng:

| Kịch bản | Điểm tiêm lỗi | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| Bình thường | Không tiêm lỗi. | File đích thành cấu hình mới; health check pass. | `slurp`/`stat`, phép `assert`. |
| File ứng dụng không hợp lệ | Task kiểm tra cú pháp trả failed. | `rescue` phục hồi file cũ; không dùng cấu hình lỗi. | So sánh checksum/nội dung trước–sau; log tên failed task. |
| Thiếu quyền ghi | Thực thi với tài khoản không có quyền. | Task thất bại có thông báo rõ; không âm thầm bỏ qua. | Exit code, owner/mode file trước–sau. |
| Không kết nối được | Chặn SSH tới một VM lab. | Host được đánh dấu unreachable, workflow không giả định đã rollback qua host. | `UNREACHABLE`, kết quả kết nối, canary bị dừng. |
| Handler có notify nhưng task sau failed | Thay file rồi gây lỗi trước flush. | Xác định chính xác handler có/không chạy theo cấu hình. | Log handler, trạng thái service/file. |
| Drift sau converge | Một test sửa file thành giá trị khác mong muốn. | Converge tiếp theo đưa file về desired state. | `changed` khi sửa lại; verify pass. |
| Chạy lại không đổi đầu vào | Converge hai lần. | Lần thứ hai không có thay đổi ngoài ý muốn. | Idempotence check của Molecule; recap. |
| Dependency mất tạm thời | Endpoint giả lập trả lỗi rồi hồi phục. | Retry có giới hạn và error message sau khi hết số lượt. | Số lần thử, trạng thái endpoint. |

Đặc biệt phân biệt **phục hồi thao tác đã làm** với **tiếp tục rollout**. Nếu Ansible đã chép file cũ trở lại thành công nhưng lỗi xác minh deployment vẫn là sự cố nghiêm trọng, playbook có thể cần **thất bại có chủ đích sau phục hồi** để pipeline dừng. Nếu chỉ dùng `rescue` rồi trả thành công, CI có thể đánh dấu xanh dù ứng dụng mới không được triển khai.

## 5. Cơ chế block, rescue và always trong Ansible

`block` gom một chuỗi task; `rescue` xử lý lỗi task xảy ra bên trong block; `always` dành cho công việc thường cần thực hiện sau block dù thành công hay thất bại trong phạm vi cơ chế block.

```yaml
---
- name: Minh họa cấu trúc xử lý lỗi
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Thực hiện công việc có khả năng thất bại
      block:
        - name: Kiểm tra đầu vào
          ansible.builtin.assert:
            that:
              - candidate_version | default('') | length > 0

        - name: Giả lập lỗi ngay sau khi kiểm tra
          ansible.builtin.fail:
            msg: "Lỗi có kiểm soát để kiểm thử rescue"
          when: inject_failure | default(false) | bool

      rescue:
        - name: Ghi nhận task gây lỗi (không chứa secret)
          ansible.builtin.debug:
            msg: "Đã bắt lỗi tại: {{ ansible_failed_task.name }}"

      always:
        - name: Báo kết thúc xử lý block
          ansible.builtin.debug:
            msg: "Đã đi qua vùng xử lý có kiểm soát."
```

`ansible_failed_task.name` và `ansible_failed_result` cho phép truy cập thông tin lỗi trong `rescue`. Không in toàn bộ `ansible_failed_result` nếu task chứa mật khẩu, token hoặc cấu hình nhạy cảm.

Hai giới hạn cần ghi nhớ:

- `rescue` **không** phải câu lệnh `try/catch` bảo đảm xử lý mọi lỗi. Host `UNREACHABLE` và lỗi định nghĩa task có thể ngăn các bước cứu hộ thực thi; nơi không thể truy cập host, không thể chắc chắn ghi lại file ngay trên host.
- Khi `rescue` thành công, Ansible coi task được cứu hộ là đã xử lý đối với tiến trình play và `any_errors_fatal`/`max_fail_percentage` thường không bị kích hoạt bởi lỗi đã được cứu. Vì vậy nếu deployment không đạt điều kiện nghiệm thu, cần **tái phát tín hiệu thất bại** sau khi phục hồi nếu chính sách yêu cầu dừng rollout.

`always` hữu ích để phát ra metadata không nhạy cảm, thu thập kết quả nếu còn truy cập được hoặc dọn các tài nguyên tạm không ảnh hưởng tới khả năng điều tra. Đừng xóa bản backup cần phục hồi trong `always` trước khi xác nhận thực sự đã trở lại trạng thái an toàn.

## 6. Lab chạy được trên localhost: tiêm lỗi và phục hồi file

Ví dụ dưới đây chỉ tạo file trong thư mục `/tmp/ansible-failure-lab` của controller Linux, không yêu cầu root hay tác động dịch vụ thật. Nó có hai chế độ:

- `inject_failure=true`: ghi cấu hình candidate, cố tình báo lỗi, phục hồi lại nội dung stable và xác minh.
- `inject_failure=false`: áp dụng candidate, không chạy rescue, xác minh nội dung mới.

Tạo `playbooks/failure_path_lab.yml`:

```yaml
---
- name: Kiểm tra lỗi và phục hồi file trong vùng thử nghiệm
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-failure-lab
    inject_failure: true
    abort_after_recovery: false

  tasks:
    - name: Tạo thư mục lab
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0700"

    - name: Tạo cấu hình ban đầu biết trước
      ansible.builtin.copy:
        content: "mode=stable\n"
        dest: "{{ lab_dir }}/app.conf"
        mode: "0600"

    - name: Khởi tạo cờ kiểm tra phục hồi
      ansible.builtin.set_fact:
        rollback_executed: false

    - name: Áp dụng candidate và kiểm tra đường lỗi
      block:
        - name: Sao lưu file cũ ở chính host thử nghiệm
          ansible.builtin.copy:
            src: "{{ lab_dir }}/app.conf"
            dest: "{{ lab_dir }}/app.conf.bak"
            remote_src: true
            mode: "0600"

        - name: Viết cấu hình candidate
          ansible.builtin.copy:
            content: "mode=candidate\n"
            dest: "{{ lab_dir }}/app.conf"
            mode: "0600"

        - name: Tiêm lỗi có kiểm soát
          ansible.builtin.fail:
            msg: "Simulated failure after writing candidate."
          when: inject_failure | bool

        - name: Kiểm tra cấu hình candidate hợp lệ
          ansible.builtin.command:
            argv:
              - grep
              - -Fxq
              - mode=candidate
              - "{{ lab_dir }}/app.conf"
          changed_when: false

      rescue:
        - name: Khôi phục từ bản backup đã tạo
          ansible.builtin.copy:
            src: "{{ lab_dir }}/app.conf.bak"
            dest: "{{ lab_dir }}/app.conf"
            remote_src: true
            mode: "0600"

        - name: Đánh dấu đã chạy nhánh phục hồi
          ansible.builtin.set_fact:
            rollback_executed: true

        - name: Yêu cầu pipeline dừng nếu policy bắt buộc
          ansible.builtin.fail:
            msg: "Đã phục hồi cấu hình cũ; triển khai candidate thất bại."
          when: abort_after_recovery | bool

      always:
        - name: Kiểm tra vẫn có file cấu hình sau block
          ansible.builtin.stat:
            path: "{{ lab_dir }}/app.conf"
          register: config_stat

        - name: Xác nhận file sau block tồn tại
          ansible.builtin.assert:
            that:
              - config_stat.stat.exists
              - config_stat.stat.isreg

    - name: Đọc lại nội dung thực tế
      ansible.builtin.slurp:
        src: "{{ lab_dir }}/app.conf"
      register: config_after

    - name: Xác nhận đúng trạng thái sau thử nghiệm
      ansible.builtin.assert:
        that:
          - >-
            (config_after.content | b64decode | trim) ==
            ('mode=stable' if inject_failure | bool else 'mode=candidate')
          - (rollback_executed | bool) == (inject_failure | bool)
        success_msg: "Trạng thái file và nhánh xử lý phù hợp với kịch bản."
```

Lưu ý triển khai lab:

1. `copy.remote_src: true` yêu cầu Ansible đọc **file đã có trên host đang chạy task**, trong ví dụ là localhost. `app.conf.bak` phải được tạo thành công **trước** khi ghi candidate.
2. `fail` là lỗi có chủ đích sau khi cập nhật, cho phép kiểm chứng nhánh `rescue`. Nó không mô phỏng một lỗi mất điện, mất SSH hoặc crash của OS.
3. `slurp` đọc nội dung file thành chuỗi Base64; `b64decode` kết hợp `trim` cho phép so sánh với nội dung mong đợi. Test so sánh **kết quả cuối cùng**, không chỉ dựa vào thông báo đã chạy rescue.
4. `abort_after_recovery: false` mặc định dùng cho bài lab để tiếp tục đến các phép assert. Nếu bật `true`, play thất bại có chủ đích **sau khi restore**, và các task assert sau block sẽ không chạy. Đây là mẫu cần cân nhắc trong pipeline production: báo lỗi thật để chặn rollout.
5. Task chuẩn bị ghi lại `mode=stable` trước mỗi lần chạy. Đây là **fixture cố ý reset** để tạo cùng điều kiện test, nên không sử dụng playbook lab này như một bài kiểm tra idempotence. Phần Molecule bên dưới có kịch bản riêng cho idempotency.

Chạy trên Linux controller:

```bash
# Kịch bản có lỗi: rescue khôi phục mode=stable và test pass.
ansible-playbook -i localhost, playbooks/failure_path_lab.yml

# Kịch bản thành công: không chạy rescue, file thành mode=candidate.
ansible-playbook -i localhost, playbooks/failure_path_lab.yml \
  -e inject_failure=false

# Kịch bản policy nghiêm ngặt: rollback xong nhưng play phải fail.
ansible-playbook -i localhost, playbooks/failure_path_lab.yml \
  -e inject_failure=true -e abort_after_recovery=true
```

Khi chạy kịch bản thứ ba, kết quả play thất bại là **đúng kỳ vọng của phép kiểm thử lỗi**, nhưng phải xác minh file thực tế đã được khôi phục trong một bước kiểm tra độc lập nếu task assertion không còn chạy. Có thể gọi lệnh chỉ đọc sau đây trên máy lab:

```bash
cat /tmp/ansible-failure-lab/app.conf
# Kỳ vọng: mode=stable
```

Trong dự án thật, thay `fail` giả lập bằng kiểm chứng hợp lệ của file cấu hình (ví dụ lệnh kiểm tra cú pháp ứng dụng) và thay thư mục lab bằng đường dẫn được quản lý có backup/restore phù hợp. Với file không tồn tại trước đó, ACL đặc biệt, SELinux context hoặc ứng dụng có state ngoài file, cần thiết kế rollback riêng; ví dụ này chỉ minh họa hoàn nguyên **một file** đã tồn tại.

## 7. Cách định nghĩa một thất bại và kiểm tra retry

Không phải module nào cũng đánh giá chính xác lỗi nghiệp vụ mặc định. `failed_when` dùng để xác định kết quả task phải được xem là failed theo điều kiện ứng dụng, còn `changed_when` điều chỉnh đánh giá changed cho task chỉ đọc.

Ví dụ một lệnh xác minh trả mã thoát khác 0:

```yaml
- name: Chạy công cụ kiểm tra cấu hình
  ansible.builtin.command:
    argv:
      - /usr/local/bin/my-service
      - --check-config
      - /etc/my-service/app.conf
  register: config_validation
  changed_when: false
  failed_when: config_validation.rc != 0
```

Đường dẫn ứng dụng chỉ để minh họa; file thực và công cụ phải tồn tại trong hệ thống tương ứng. Không chuyển `failed_when: false` thành chính sách chung, vì như vậy lỗi kiểm chứng có thể bị ẩn.

Với dependency có thể chưa sẵn sàng trong thời gian ngắn, dùng `until` cùng giới hạn thử lại:

```yaml
- name: Kiểm tra endpoint trong cửa sổ khởi động giới hạn
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    return_content: false
  register: health
  retries: 6
  delay: 5
  until: health.status | default(0) == 200
```

Nếu hết số lần retry mà không đạt điều kiện, task vẫn thất bại. Điều này quan trọng: retry là để xử lý **trạng thái đang chuyển tiếp**, không phải cho phép hệ thống chạy mãi trong tình trạng lỗi. Đặt timeout theo SLO và đặc tính ứng dụng; không dùng các vòng chờ vô hạn.

Nếu muốn kiểm tra nhánh thất bại của retry trong lab, dùng một HTTP endpoint mô phỏng trả 503 và đo số lần thử, thời gian timeout và tín hiệu lỗi. Không chặn kết nối của dịch vụ production hoặc dùng endpoint thật của bên thứ ba để tạo lỗi hàng loạt.

## 8. Handlers, lỗi sau notify và tín hiệu dừng rollout

Ansible thường xử lý handlers tại các điểm nhất định sau task/role hoặc khi dùng `meta: flush_handlers`. Một task có `notify` chỉ lên lịch handler nếu task báo `changed`. Nếu host có lỗi task chưa cứu hộ trước khi handler chạy, handler được thông báo có thể không được chạy theo mặc định.

```yaml
---
- name: Minh họa thứ tự notify và lỗi
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Thay một file cấu hình lab
      ansible.builtin.copy:
        content: "feature=enabled\n"
        dest: /tmp/ansible-handler-lab.conf
        mode: "0600"
      notify: Signal configuration applied

    - name: Gây lỗi thử nghiệm có kiểm soát
      ansible.builtin.fail:
        msg: "Giả lập lỗi sau notify."
      when: inject_failure | default(false) | bool

  handlers:
    - name: Signal configuration applied
      ansible.builtin.debug:
        msg: "Đã xử lý handler cho cấu hình được thay đổi."
```

Khi chạy với `inject_failure=true`, quan sát xem handler có được gọi không. Lưu ý: lần chạy thứ hai với cùng nội dung file có thể không có `changed` nên không notify ngay cả khi task tiếp theo không lỗi; nếu cần kiểm tra hành vi handler, **reset fixture** hoặc đổi nội dung file trước mỗi phép thử một cách có kiểm soát.

Có thể yêu cầu chạy handlers đã notify trên host có task failure bằng `--force-handlers` hoặc `force_handlers: true` trong play. Tuy nhiên **force_handlers không thể thực thi handler trên host đã unreachable**. Với dịch vụ như Nginx, việc ép restart khi cấu hình chưa được validate có thể khiến tình trạng xấu hơn; lựa chọn đúng là kiểm tra cấu hình và xác nhận hoàn nguyên trước khi reload/restart.

Trong `rescue`, `meta: flush_handlers` có thể kích hoạt các handler đang chờ sau khi file đã được restore, nhưng nó flush **mọi handler đang chờ của play**, không chỉ một handler của role. Hãy thiết kế thứ tự và điều kiện rõ ràng khi một play chứa nhiều role.

`any_errors_fatal: true` giúp dừng các host/lô khác khi gặp lỗi không được cứu hộ; `serial: 1` có thể giới hạn rollout từng máy. Hai tùy chọn này **không tự rollback** host đã áp dụng thay đổi, và một lỗi đã được `rescue` xử lý thành công có thể không kích hoạt dừng toàn đợt. Nếu yêu cầu nghiệp vụ là “bất kỳ deploy thất bại nào cũng chặn tiếp tục”, hãy trả về trạng thái failed sau khi phục hồi và kiểm chứng.

## 9. Molecule kiểm thử role và đường lỗi như thế nào?

**Molecule** tổ chức vòng đời kiểm thử Ansible role/playbook. Một *scenario* có thể tạo môi trường tạm, chạy role, đo idempotency, tạo lỗi/drift có chủ đích, xác minh kết quả rồi dọn môi trường.

| Action | Mục đích | Điều nên kiểm tra |
| --- | --- | --- |
| `dependency` | Nạp role/collection phụ thuộc. | Đúng thư viện, phiên bản và module. |
| `create` | Tạo container hoặc VM dùng cho test. | Đích test tồn tại, connection plugin hoạt động. |
| `prepare` | Chuẩn bị dữ liệu/điều kiện cho test. | Fixture rõ ràng và lặp lại được. |
| `converge` | Chạy role/playbook cần kiểm thử. | Đạt trạng thái mong muốn. |
| `idempotence` | Chạy lại với input không đổi. | Không phát sinh thay đổi không cần thiết. |
| `side_effect` | Cố ý tạo drift, gián đoạn hoặc lỗi đã kiểm soát. | Trạng thái bị can thiệp thực sự đã xuất hiện. |
| `verify` | Kiểm tra trạng thái trên host/container. | Hậu điều kiện đạt bằng phép `assert`/công cụ test. |
| `cleanup` và `destroy` | Dọn tài nguyên test. | Không để instance/volume hoặc dữ liệu phụ gây ảnh hưởng. |

Một test sequence có thể là:

```text
dependency → destroy → create → converge → idempotence
                         ↓
                      verify
                         ↓
             side_effect (tạo drift)
                         ↓
              converge → idempotence → verify → destroy
```

Molecule có hai thế hệ cấu hình dễ gặp trong tài liệu: cấu hình driver kiểu cũ và cấu hình **Ansible-native** hiện hành. Có thể quản lý Docker bằng playbook `create.yml`/`destroy.yml` dùng `community.docker`, không nhất thiết phải cài thêm Molecule Docker driver plugin. Khi sao chép ví dụ, đối chiếu [Molecule Workflow](https://docs.ansible.com/projects/molecule/workflow/) và phiên bản `molecule --version` của dự án, tránh trộn cấu trúc không tương thích.

Kiểm tra trên controller Linux đã có Ansible, Molecule, Docker daemon và quyền truy cập Docker được cấp:

```bash
ansible --version
molecule --version
molecule --help
docker version
ansible-galaxy collection list community.docker
```

`community.docker` là collection bổ sung, không mặc nhiên có trong `ansible-core`. Plugin `community.docker.docker` dùng Docker CLI để thực thi task bên trong container, vì thế runner cần Docker CLI và quyền kết nối daemon tương ứng. Docker socket cấp quyền rất mạnh trên host: chỉ dùng runner thử nghiệm được quản lý.

## 10. Scenario Molecule Docker đầy đủ: converge, idempotence, cố ý tạo drift và phục hồi

Ta tạo role mẫu tên `safe_config` có một trạng thái mong muốn duy nhất: file `/tmp/safe_config.conf` bên trong container luôn chứa `mode=stable`. Scenario này sẽ chạy role hai lần, tiêm drift `mode=drift`, sau đó chạy role lại để chứng minh có thể tự sửa sai lệch.

### 10.1. Cấu trúc dự án

```text
safe_config/
├── tasks/
│   └── main.yml
└── molecule/
    └── default/
        ├── molecule.yml
        ├── requirements.yml
        ├── inventory/
        │   └── hosts.yml
        ├── create.yml
        ├── destroy.yml
        ├── converge.yml
        ├── side_effect.yml
        └── verify.yml
```

`tasks/main.yml`:

```yaml
---
- name: Giữ nội dung cấu hình mẫu ở trạng thái mong muốn
  ansible.builtin.copy:
    content: "mode=stable\n"
    dest: /tmp/safe_config.conf
    mode: "0644"
```

Role này dùng `copy` nên nếu nội dung và quyền không đổi, lần chạy sau phải báo `ok` thay cho `changed`. Nó không yêu cầu systemd hoặc root, phù hợp với container tối giản.

### 10.2. Cấu hình Molecule Ansible-native

`molecule/default/molecule.yml`:

```yaml
---
ansible:
  cfg:
    defaults:
      roles_path: ${MOLECULE_PROJECT_DIRECTORY}/../
  executor:
    args:
      ansible_playbook:
        - --inventory=inventory/

dependency:
  name: galaxy
  options:
    requirements-file: ${MOLECULE_SCENARIO_DIRECTORY}/requirements.yml

scenario:
  test_sequence:
    - dependency
    - destroy
    - create
    - converge
    - idempotence
    - verify
    - side_effect
    - converge
    - idempotence
    - verify
    - destroy
```

`molecule/default/requirements.yml`:

```yaml
---
collections:
  - name: community.docker
```

`molecule/default/inventory/hosts.yml`:

```yaml
---
all:
  children:
    molecule:
      hosts:
        molecule-python:
          ansible_connection: community.docker.docker
          ansible_python_interpreter: /usr/local/bin/python
          container_image: python:3.12-slim-bookworm
```

`MOLECULE_PROJECT_DIRECTORY` trỏ đến thư mục role `safe_config` trong cấu trúc này; đường dẫn `roles_path` trỏ về thư mục cha có role. `MOLECULE_SCENARIO_DIRECTORY` cho phép trỏ tới requirements của scenario. Mẫu inventory yêu cầu container được đặt tên đúng `molecule-python` để connection plugin truy cập.

Image `python:3.12-slim-bookworm` chứa Python phù hợp cho task `copy` và `slurp`; trong CI production nên pin digest được duyệt để test tái lập. Không suy luận image này có systemd, SSH, apt services hoặc kernel riêng.

### 10.3. Provision và xóa container qua playbook

`molecule/default/create.yml`:

```yaml
---
- name: Tạo container thử nghiệm
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Đảm bảo container Molecule đang chạy
      community.docker.docker_container:
        name: "{{ item }}"
        image: "{{ hostvars[item].container_image }}"
        command: sleep infinity
        state: started
      loop: "{{ groups['molecule'] }}"

    - name: Chờ connection plugin có thể thực thi task
      ansible.builtin.wait_for_connection:
        timeout: 45
      delegate_to: "{{ item }}"
      loop: "{{ groups['molecule'] }}"
```

`molecule/default/destroy.yml`:

```yaml
---
- name: Xóa container test do scenario sở hữu
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Dừng và xóa container
      community.docker.docker_container:
        name: "{{ item }}"
        state: absent
      loop: "{{ groups['molecule'] }}"
```

Các task trên gọi Docker API từ controller. `community.docker.docker` dùng Docker CLI để chạy Ansible module trong container, **không cần cài SSH daemon** bên trong. `wait_for_connection` kiểm tra khả năng thực thi thật, tránh coi container `started` đồng nghĩa module chạy được.

### 10.4. Chạy role, rồi kiểm tra trạng thái

`molecule/default/converge.yml`:

```yaml
---
- name: Áp dụng role lên container
  hosts: molecule
  gather_facts: false

  roles:
    - safe_config
```

`molecule/default/verify.yml`:

```yaml
---
- name: Kiểm chứng file đích có đúng nội dung
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Đọc nội dung file cấu hình từ container
      ansible.builtin.slurp:
        src: /tmp/safe_config.conf
      register: file_result

    - name: Xác nhận trạng thái mong muốn
      ansible.builtin.assert:
        that:
          - (file_result.content | b64decode | trim) == 'mode=stable'
        fail_msg: "File cấu hình không ở trạng thái mode=stable."
```

`verify` phải kiểm chứng **file thực tế**. Một task `debug` chỉ in câu “role đã chạy” không chứng minh file đúng.

### 10.5. Side effect: cố ý sửa sai file để đánh giá reconciliation

`molecule/default/side_effect.yml`:

```yaml
---
- name: Tạo drift trong môi trường thử nghiệm
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Cố tình đưa file vào trạng thái sai
      ansible.builtin.copy:
        content: "mode=drift\n"
        dest: /tmp/safe_config.conf
        mode: "0644"

    - name: Đọc lại file sau khi gây drift
      ansible.builtin.slurp:
        src: /tmp/safe_config.conf
      register: drift_result

    - name: Bảo đảm đã tiêm drift thành công
      ansible.builtin.assert:
        that:
          - (drift_result.content | b64decode | trim) == 'mode=drift'
```

Chuỗi test có hai mục tiêu rõ ràng:

1. `converge` lần đầu làm file đúng; `idempotence` phải xác nhận lần hai không đổi.
2. `side_effect` làm file sai; `converge` lần tiếp theo phải khôi phục `mode=stable`, rồi `idempotence` và `verify` xác nhận trạng thái ổn định.

Đây là phép thử **sửa drift**, khác với thử **rollback về cấu hình trước khi triển khai lỗi** ở phần 6. Trong role production có cả hai khả năng, nên kiểm thử riêng từng cơ chế.

### 10.6. Lệnh chạy và giới hạn kết luận

Tại thư mục `safe_config`:

```bash
# Xem workflow được cấu hình.
molecule matrix test

# Chạy scenario đầy đủ.
molecule test

# Nếu cần điều tra trong runner thử nghiệm.
molecule --debug test
```

Molecule có thể sử dụng `-s default` hoặc `--scenario-name default` khi cần chọn scenario; kiểm tra cú pháp bằng `molecule --help` của phiên bản đang dùng.

Test pass khi: container được tạo và kết nối, converge đặt file đúng, idempotence pass, side-effect thực sự ghi sai file, converge sau đó sửa lại, verify pass và destroy dọn được container. Nếu một bước fail, đánh giá đúng nguyên nhân: thiếu Docker daemon/CLI, image pull, quyền socket, phiên bản collection, tên role, inventory hoặc code của role.

Việc test pass **chỉ chứng minh logic được đo trong container này**, không bảo đảm service systemd, reboot, networking đa host hay cloud IAM trong production đã đúng.

## 11. Giới hạn mô phỏng: container khác VM ở đâu?

Container là môi trường thực thi có namespace/cgroup/capability riêng nhưng **chia sẻ kernel với host** trong mô hình phổ biến. Nhiều image chạy một tiến trình chính thay vì boot một hệ điều hành đầy đủ. Vì vậy role xử lý file có thể test rất tốt trong container, còn role quản trị service/boot/kernel cần môi trường khác.

| Chủ đề | Container thường giúp kiểm tra | Điều cần VM/staging hoặc môi trường tích hợp |
| --- | --- | --- |
| File và template | `copy`, `template`, biến Jinja2, mode, checksum. | SELinux/AppArmor, ACL phức tạp, mount NFS/SMB, persistent storage thực. |
| Gói hệ điều hành | Một số tác vụ apt/dnf trong image có package manager. | Package/kernel upgrade, dependency service, reboot và OS image thực tế. |
| Service/handler | Luồng notify và logic xử lý lỗi; daemon đơn giản không cần init. | `systemd` PID 1, socket activation, unit dependencies, service recovery sau reboot. |
| Mạng | HTTP nội bộ container hoặc network test. | Firewall host/VPC, routing, VPN, load balancer, DNS/TLS thật, network partition. |
| Kernel và thiết bị | Logic userspace, syscalls được container cho phép. | Kernel module, udev, sysctl host, device, cgroups và reboot thật. |
| SSH/WinRM | Có thể tạo daemon riêng để kiểm thử một phần. | Kerberos/AD, UAC, host keys/WinRM policy, quyền và đường mạng nhiều vùng. |
| Cloud API | Mock/stub, kiểm tra tham số và điều kiện branch. | IAM, quota, eventual consistency, fault domain, chi phí thực, lỗi provider. |
| High availability | Một vài thành phần/mạng giả lập. | Quorum, fencing, failover stateful, mất availability zone và persistent volumes. |

**Ví dụ systemd:** container `python:3.12-slim-bookworm` chạy `sleep infinity` không có systemd làm PID 1. Module `ansible.builtin.systemd_service` có thể báo hệ thống chưa boot bằng systemd. Kết quả đó phản ánh **giới hạn fixture container**, chưa chứng minh role lỗi trên một VM Ubuntu có systemd. Nếu bắt buộc kiểm thử logic unit/restart, dùng VM hoặc thiết kế container có init/cgroup phù hợp sau khi đánh giá quyền.

Chạy container với `--privileged` có thể làm một số test “xanh” nhưng tăng quyền truy cập host rất mạnh. Không mặc định bật privileged cho mọi scenario. Đặc biệt, Docker socket mount và container privileged trên runner CI có thể cho phép kiểm soát môi trường runner; phải áp dụng nguyên tắc least privilege.

## 12. Check mode, diff mode và khác biệt với rollback

`ansible-playbook --check` yêu cầu module hỗ trợ **dự đoán thay đổi**. `--diff` cho biết chênh lệch trước/sau với các module có hỗ trợ. Chúng phù hợp để đánh giá tác động trước khi triển khai, nhưng không thay thế Molecule chạy thật hoặc test VM.

```bash
ansible-playbook -i inventories/lab.ini playbooks/site.yml \
  --syntax-check

ansible-playbook -i inventories/lab.ini playbooks/site.yml \
  --check --diff --limit lab-01
```

Giới hạn cần ghi vào test plan:

- Module không hỗ trợ check mode có thể bị bỏ qua hoặc không báo thay đổi, khiến task phụ thuộc `register` không có dữ liệu như khi chạy thật.
- Task chủ động đặt `check_mode: false` có thể **thực thi thật** dù CLI dùng `--check`. Kiểm tra kỹ các ngoại lệ.
- `--diff` có thể tiết lộ password, token hoặc nội dung file cấu hình trong log. Dùng `diff: false` và `no_log: true` khi tác vụ có secret; bảo vệ log runner.
- Check mode không thể chứng minh đã reboot thành công, rollback database, khôi phục service hay thực thi đúng retry trên dependency thật.
- Không coi recap `changed=0` trong check mode là bằng chứng mọi máy đã tuân thủ cấu hình; kết quả phụ thuộc hỗ trợ từng module.

Ví dụ nhiệm vụ chứa secret:

```yaml
- name: Cập nhật cấu hình chứa token
  ansible.builtin.template:
    src: app.secret.conf.j2
    dest: /etc/my-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

File `app.secret.conf.j2`, thư mục `/etc/my-app` và secret được cung cấp phải thuộc môi trường thử nghiệm phù hợp; đây là mẫu thiết kế, không phải một thao tác lab mặc định. Vault bảo vệ secret khi lưu trữ; không tự bảo vệ mọi log và file kết quả sau giải mã.

## 13. Retry, rollback và reconciliation: ba kết quả khác nhau

- **Retry:** thử lại một thao tác tạm lỗi, giới hạn theo số lượt và thời gian. Ví dụ endpoint trả 503 trong thời gian khởi động.
- **Rollback:** khôi phục phiên bản file, ứng dụng hoặc cấu hình trước đó khi thay đổi mới thất bại. Restore file không tự rollback database migration hoặc package upgrade.
- **Recovery:** đưa dịch vụ trở về trạng thái an toàn qua rollback, failover, khởi động lại hoặc sửa dependency.
- **Reconciliation:** chạy lại desired state để sửa drift do thay đổi thủ công hay tác động ngoài, như Molecule scenario ở phần 10.

```mermaid
flowchart TD
    A["Áp dụng thay đổi"] --> B{"Health check đạt?"}
    B -->|Có| C["Ghi nhận release thành công"]
    B -->|Không| D{"Lỗi có thể tạm thời?"}
    D -->|Có| E["Retry giới hạn"]
    E --> B
    D -->|Không| F["Recovery / rollback có kiểm chứng"]
    F --> G{"Hệ thống đã trở lại an toàn?"}
    G -->|Có| H["Báo deploy thất bại, dừng rollout nếu policy yêu cầu"]
    G -->|Không| I["Báo incident, không tiếp tục"]
```

Nếu một role rollback file cấu hình nhưng đã thực hiện migration thay đổi schema không tương thích ngược, thao tác copy backup chưa chắc đủ. Test plan phải chỉ rõ các side effect khó hoàn tác: cập nhật package, xóa tài nguyên, xoay secret, đổi firewall, di chuyển traffic, database và persistent volume.

Sau rollback, hãy kiểm tra **hậu điều kiện** bằng phép đo thực tế (syntax file, trạng thái dịch vụ, HTTP health, quyền file, dữ liệu). Một task `copy` báo `changed` chỉ chứng minh file đã được cập nhật theo module, không chứng minh dịch vụ hoạt động đúng.

## 14. Kiểm thử UNREACHABLE khác lỗi task bình thường

Một host bị `UNREACHABLE` xảy ra khi connection plugin không thể thiết lập hoặc sử dụng kết nối SSH/WinRM/PSRP. Không nên mô phỏng trạng thái này bằng `ansible.builtin.fail`: module `fail` trả lỗi **task**, trong khi unreachable là thất bại **kết nối**.

Trong một VM lab cô lập, có thể thử unreachable bằng cách dùng sai cổng/địa chỉ inventory hoặc cấu hình network rule chỉ dành cho máy thử nghiệm. Cần quan sát:

1. Task của host báo `UNREACHABLE`, những task tiếp theo trên host đó không thể chạy bình thường.
2. `rescue`/`always` **không bảo đảm chạy** vì không còn khả năng thực thi module trên host.
3. `ansible.builtin.wait_for_connection` có thể chờ cho kết nối trở lại trong một khoảng thời gian hữu hạn; khi hết timeout cần báo failed rõ.
4. `meta: clear_host_errors` có thể làm Ansible cho host bị lỗi/unreachable tham gia các tác vụ/play kế tiếp, **sau khi** nguyên nhân kết nối đã được khắc phục. Nó không tự mở firewall hoặc sửa credential.
5. Hệ thống điều phối/CI phải ghi nhận thất bại và dừng rollout theo chính sách mà không phụ thuộc host mất kết nối có chạy được task báo cáo hay không.

Ví dụ Play dành cho một VM thử nghiệm:

```yaml
---
- name: Chỉ cấu hình sau khi host đã thật sự kết nối được
  hosts: lab_hosts
  gather_facts: false

  tasks:
    - name: Chờ Ansible có thể thực thi module trên host
      ansible.builtin.wait_for_connection:
        timeout: 60
        sleep: 5

    - name: Chạy role sau khi kết nối thành công
      ansible.builtin.include_role:
        name: app_baseline
```

`lab_hosts` và `app_baseline` là ví dụ, cần được khai báo trong inventory/repository của lab thực tế. `wait_for_connection` không tự sửa network hoặc SSH; nó chỉ đợi đến khi điều kiện kết nối thỏa mãn. Không thêm `ignore_unreachable: true` lên toàn play chỉ để tiếp tục với các host chưa được kiểm chứng.

Với nhiều host, dùng `serial`/canary để giới hạn phạm vi. Không vô hiệu hóa SSH, WinRM hoặc firewall trên production chỉ để thử nhánh unreachable; phải có khả năng khôi phục ngoài băng nếu cố ý thử network failure trên VM.

## 15. Ma trận thử nghiệm cho role triển khai trên nhiều máy

Một bộ kiểm thử thực tế cần thay đổi đầu vào theo các trục có rủi ro cao:

| Trục | Các trường hợp nên có | Phép đo |
| --- | --- | --- |
| OS/phiên bản | Ubuntu/Debian hoặc RHEL được role hỗ trợ; bản tối thiểu và bản gần mới nhất. | Chọn package manager/module đúng, cấu hình thực chạy được. |
| Inventory | Một host, canary, nhóm nhiều máy, cấu hình staging. | Không chạy lạc host; `--limit` và `serial` giữ đúng phạm vi. |
| Quyền | Có/không có `become`; ACL file hoặc service account sai. | Task thất bại rõ, không chạy tiếp khi không đủ quyền. |
| Dữ liệu đầu vào | Biến hợp lệ, thiếu biến, sai kiểu, file nguồn không tồn tại. | Validation `assert` rõ ràng và không phá trạng thái cũ. |
| Idempotency | Converge một lần và hai lần liên tiếp. | Lần hai không phát sinh thay đổi nếu đầu vào không đổi. |
| Đường lỗi | File cấu hình hỏng, command trả rc khác 0, dependency 503, hết thời gian chờ. | `rescue`/retry/dừng rollout đúng hợp đồng. |
| Phục hồi | Backup tồn tại, backup thiếu, rollback thất bại, rollback pass nhưng release fail. | Hậu điều kiện được kiểm tra, trạng thái lỗi vẫn được thông báo đúng. |
| Secrets | Vault variable, template nhạy cảm, callback và diff mode. | Không lộ mật khẩu/token trong log hoặc artifact, file mode đúng. |
| Kết nối | Container/local, SSH/WinRM trên VM, host unreachable. | Phân biệt connection failure và module failure. |
| Concurrent rollout | Host đầu tiên failed, host giữa batch failed, host cuối pass. | Stop condition và người nhận cảnh báo chính xác. |

Không cần tạo tích Descartes của mọi trục cho một role nhỏ. Chọn kịch bản ưu tiên theo **mức độ nghiêm trọng và khả năng xảy ra**. Ví dụ role chỉ render file tĩnh nên tập trung `template`, quyền và idempotency; role Nginx cần thêm `nginx -t`, reload handler, HTTP health và khả năng rollback trên máy có service thật.

Mỗi phép thử nên ghi lại: commit/role version, phiên bản collection/Ansible, image digest hoặc VM template, dữ liệu đầu vào (không chứa secret), lỗi được tiêm, kết quả assert, thời gian, exit status và điều kiện cleanup. Nếu test chỉ pass sau khi tăng timeout rất lớn, cần điều tra điều kiện môi trường trước khi thay đổi timeout production.

## 16. Đưa kiểm thử đường lỗi vào CI/CD

Một pipeline có thể sử dụng các gate theo độ sâu:

```text
Pull request
  ├─ Gate 1: YAML, --syntax-check, ansible-lint
  ├─ Gate 2: Unit/logic test (localhost + assert)
  ├─ Gate 3: Molecule container
  │    ├─ converge
  │    ├─ idempotence
  │    ├─ side_effect
  │    └─ verify
  ├─ Gate 4: Integration trên VM/staging
  │    ├─ SSH / WinRM / quyền
  │    ├─ service + reboot / network
  │    └─ lỗi + recovery thật
  └─ Gate 5: Canary có phê duyệt → rollout theo lô
```

Trong pipeline, mỗi gate có **điều kiện chấp nhận rõ ràng**. Lỗi được tiêm có chủ đích có thể xuất hiện trong log, nhưng test chỉ được xem là pass khi hậu điều kiện thỏa mãn. Nếu lỗi **không được mong đợi**, pipeline phải dừng. Không dùng `ignore_errors: true` ở tầng cao để làm tất cả kịch bản luôn xanh.

Phần bảo mật và vận hành CI:

- Dùng Docker runner biệt lập với quyền hạn thấp nhất; không mount SSH private key hoặc Docker socket vào container trừ khi thật sự cần và đã đánh giá tác động.
- Pin image/collection/Ansible version thích hợp; thay phiên bản có chủ đích và ghi nhận kết quả.
- Cấp cloud/IAM credentials tạm thời, chỉ cho test account và resource scope được phép khi integration test thực sự cần gọi API.
- Tách inventory lab/staging khỏi production; kiểm tra `--list-hosts` trước các phép thử có thay đổi thật.
- Xóa container/volume/resource sau test; khi runner chết giữa chừng cần có quy trình tìm và dọn resource gắn run ID để tránh chi phí/rò rỉ.
- Lưu artifact và log ở nơi có quyền phù hợp, không xuất giá trị Vault, SSH key hoặc secret đã render.

Một điều kiện dừng quan trọng: nếu test âm tính xác nhận rollback cấu hình cũ thành công nhưng deployment candidate không đạt, trạng thái pipeline phải theo **policy release**. Trong đa số rollout, cần dừng triển khai candidate dù hệ thống đang được khôi phục; không coi “đã cứu hộ” đồng nghĩa “đã triển khai bản mới thành công”.

## 17. Lỗi thường gặp trong kiểm thử

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Molecule không tìm thấy role | `roles_path` hoặc tên role không đúng cấu trúc scenario. | Kiểm tra đường dẫn tương ứng `MOLECULE_PROJECT_DIRECTORY` và cách gọi role. |
| Container đã chạy nhưng `copy` lỗi Python | Image không có interpreter phù hợp, hoặc `ansible_python_interpreter` sai. | Dùng image có Python, đối chiếu interpreter trong inventory. |
| Task systemd thất bại trong container | Không có `systemd` chạy như PID 1 hoặc cgroup chưa phù hợp. | Dùng VM/integration test cho service thay vì ép mọi test vào container. |
| `idempotence` báo changed lần hai | Module `shell` luôn changed, template có timestamp không ổn định, task chưa khai báo trạng thái. | Sửa nguyên nhân, dùng module idempotent và `changed_when` đúng mục đích. |
| Test drift pass dù role không sửa file | Verify chỉ xem log, không đọc file cuối. | Đọc trạng thái thực bằng `slurp`/`stat` và `assert`. |
| `rescue` không chạy sau mất SSH | Host `UNREACHABLE`, không phải task failed bình thường. | Điều phối từ controller, phân biệt loại lỗi và cơ chế kết nối. |
| CI pass dù thay đổi ứng dụng thất bại | `rescue` thành công làm play không báo lỗi release theo policy. | Re-raise failure sau khi rollback và verify nếu cần dừng pipeline. |
| `--check` pass nhưng chạy thật lỗi | Module check mode không đủ, dependency chỉ xuất hiện khi thay đổi thật. | Chạy trên lab/VM và canary; không suy luận check mode là thực thi thành công. |
| `--diff` làm lộ secret | Template chứa token được in ra output. | Vault + `diff: false` + `no_log` + phân quyền artifact. |
| Test chạy không kết thúc | Retry/timeout không giới hạn, lỗi bị bỏ qua. | Đặt retry/time budget và fail condition cụ thể. |
| Container test tác động host CI | Runner có Docker socket, `--privileged` hoặc mount ngoài phạm vi. | Giảm quyền, tách runner, dùng VM khi cần capability. |
| Restore file báo thành công nhưng ứng dụng vẫn lỗi | Chỉ phục hồi file mà chưa validate/reload/kiểm tra dependency. | Thêm kiểm chứng hậu điều kiện và quy trình incident khi phục hồi không hoàn tất. |

## 18. Bài tập thực hành

**Bài A — Negative path trên localhost.** Chạy `failure_path_lab.yml` với `inject_failure=true` và `false`. Ghi nhận nội dung `app.conf` sau mỗi lần và cờ `rollback_executed`. Bật `abort_after_recovery=true` để quan sát trường hợp rollback thành công nhưng play vẫn phải báo thất bại.

**Bài B — Phân biệt failed và unreachable.** Thiết kế hai phép thử: `ansible.builtin.fail` trong `block` và host SSH không tới được trong VM lab. Dự đoán `rescue`/`always` và recap khác nhau ra sao. Giải thích vì sao không thể coi trường hợp thứ hai là rollback thành công.

**Bài C — Kiểm tra Molecule.** Tạo role `safe_config` và scenario Docker như phần 10. Chạy `molecule test`. Sau đó cố ý sửa role để không khôi phục `mode=stable` khi drift xảy ra; verify phải thất bại. Khôi phục role đúng và chạy lại test.

**Bài D — Giới hạn container.** Một role tạo file unit systemd, bật service và yêu cầu reboot. Lập bảng việc nào kiểm tra được trong container thường, việc nào cần VM. Trình bày lý do không nên bật container privileged một cách tùy tiện.

**Bài E — Handler và policy.** Cấu hình một task `copy` có `notify`, rồi tiêm lỗi trước khi handler được flush. So sánh hành vi khi có hoặc không có `--force-handlers`. Đánh giá vì sao không nên ép reload service thật khi file cấu hình chưa được kiểm tra cú pháp.

**Bài F — Rollout nhiều host.** Một nhóm ba host chạy theo `serial: 1`; host canary gặp lỗi, rollback thành công nhưng bản mới không được duyệt. Thiết kế tín hiệu pipeline để không tiếp tục host thứ hai; mô tả thông tin cần lưu để người trực vận hành điều tra.

**Câu hỏi tự đánh giá:**

1. Vì sao test chỉ có đường thành công không đủ cho playbook cấu hình hạ tầng?
2. `block`/`rescue` xử lý loại lỗi nào và vì sao không phải biện pháp xử lý mất kết nối?
3. Khi nào phải báo failed sau khi rollback đã thành công?
4. `idempotence` khác với `drift repair` và `rollback` ở điểm nào?
5. Tại sao `side_effect` cần có phép assert chứng minh fixture lỗi đã xuất hiện?
6. Những giới hạn nào khiến Docker container không thay thế VM cho service/reboot?
7. Vì sao `--check --diff` không thay cho test thực thi?
8. Tại sao phải giới hạn `retries`/`delay` khi kiểm tra endpoint không healthy?
9. `force_handlers` có thể giúp ích khi nào, và rủi ro của nó là gì?
10. Những phép đo nào chứng minh hệ thống thực sự đã phục hồi?

## 19. Tài liệu tham khảo

- [Ansible Community Documentation — Blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always`, `ansible_failed_task` và `ansible_failed_result`.
- [Ansible Community Documentation — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `ignore_unreachable`, `clear_host_errors` và handler khi host failed.
- [Ansible Community Documentation — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): điều kiện và giới hạn của mô phỏng.
- [Ansible Molecule — Workflow Reference](https://docs.ansible.com/projects/molecule/workflow/): vòng đời `create`, `converge`, `idempotence`, `side_effect`, `verify`.
- [Ansible Molecule — Test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): cấu trúc scenario, cách cấu hình inventory, test sequence và verify.
- [Ansible Molecule — Using Docker containers](https://docs.ansible.com/projects/molecule/examples/docker/): tạo Docker test instances bằng Ansible playbook.
- [Ansible Molecule — Configuration](https://docs.ansible.com/projects/molecule/configuration/): tùy biến test sequence, nhiều side effects và verify.
- [Ansible Community Documentation — community.docker.docker connection](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_connection.html): thực thi task trong container bằng Docker CLI.
- [Ansible Community Documentation — community.docker.docker_container](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): quản lý vòng đời Docker container thử nghiệm.
- [Ansible Community Documentation — wait_for_connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): chờ khả năng kết nối Ansible thực tế.

**Ghi nhớ:** Kiểm thử Ansible phải bao gồm cả đường thành công, thất bại có kiểm soát, phục hồi được kiểm chứng và tín hiệu dừng rollout. Molecule với container giúp kiểm tra logic role, idempotence và sửa drift nhanh; những yêu cầu phụ thuộc systemd, kernel, quyền hệ thống, kết nối và reboot phải được xác nhận trên VM hoặc môi trường tích hợp thích hợp trước khi triển khai nhiều máy.
