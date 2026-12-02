# Phân biệt lỗi task, host không kết nối được và lỗi cú pháp trong Ansible

Khi chạy playbook trên nhiều máy, một thông báo lỗi chưa đủ để kết luận hệ thống gặp vấn đề gì. Ansible có thể đã kết nối được nhưng module thực thi thất bại; cũng có thể không thiết lập được SSH/WinRM tới host; hoặc playbook chứa YAML sai nên chưa có task nào được thực thi.

Ba tình huống này có **thời điểm phát sinh, dấu hiệu nhận biết và cách xử lý khác nhau**:

- **Lỗi task (failed):** Ansible đã thực thi task và nhận kết quả thất bại, hoặc điều kiện `failed_when` đánh giá kết quả là thất bại.
- **Host không kết nối được (unreachable):** Ansible không thể giao tiếp với host qua connection plugin cần thiết để thực hiện task.
- **Lỗi cú pháp (syntax/parse error):** Ansible không thể phân tích playbook, YAML, cấu trúc task hoặc nội dung được nạp; quá trình thực thi có thể dừng trước khi chạy task.

Bài học thuộc chương **Xử lý lỗi** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ học cách đọc trạng thái và recap, phân loại nguyên nhân, dùng `block/rescue/always`, `failed_when`, `ignore_errors`, `ignore_unreachable`, xác minh kết nối và kiểm tra cú pháp trước khi triển khai. Mục tiêu là xử lý lỗi có chủ đích, giữ được bằng chứng và tránh biến một lượt chạy có lỗi thành báo cáo thành công giả.

## 1. Ba loại lỗi xảy ra ở ba giai đoạn khác nhau

```text
                 Chạy ansible-playbook
                         │
                         ▼
              Parse YAML / playbook / task
                         │
             ┌───────────┴───────────┐
             │                       │
          Parse lỗi              Parse thành công
             │                       │
             ▼                       ▼
       Dừng trước task         Chọn host từ inventory
                                     │
                                     ▼
                           Thiết lập connection
                                     │
                       ┌─────────────┴─────────────┐
                       │                           │
                 Không kết nối được          Kết nối thành công
                       │                           │
                       ▼                           ▼
                  UNREACHABLE                 Thực thi module
                                                   │
                                      ┌────────────┴───────────┐
                                      │                        │
                                   Thành công               Task failed
                                      │                        │
                                      ▼                        ▼
                                     OK                    FAILED / rescue
```

| Loại | Parse playbook? | Kết nối tới host? | Task được thực thi? | Dấu hiệu thường gặp |
| --- | --- | --- | --- | --- |
| Lỗi cú pháp | Không hoàn tất | Không liên quan | Thường chưa bắt đầu | `ERROR!`, lỗi YAML, lỗi parse |
| Host không kết nối được | Có | Không | Không thể thực thi module trên host đó | `UNREACHABLE!`, `unreachable=1` |
| Lỗi task | Có | Thường có | Có | `FAILED!`, `failed=1` |

Đây là phân loại theo giai đoạn chính. Trong cùng một lượt chạy, mỗi host có thể gặp một loại lỗi khác nhau; một playbook cũng có thể vừa có task failed vừa có host unreachable. Cần đọc đúng task và host cụ thể thay vì suy luận từ một dòng tổng kết.

## 2. Hiểu trạng thái task và PLAY RECAP

Ansible hiển thị kết quả từng task trên từng host và phần `PLAY RECAP` ở cuối. Ví dụ minh họa:

```text
PLAY RECAP ********************************************************
web01 : ok=3  changed=1  unreachable=0  failed=0  skipped=1  rescued=0  ignored=0
web02 : ok=2  changed=0  unreachable=1  failed=0  skipped=0  rescued=0  ignored=0
web03 : ok=2  changed=1  unreachable=0  failed=1  skipped=0  rescued=0  ignored=0
```

| Trường | Ý nghĩa |
| --- | --- |
| `ok` | Số kết quả task được xử lý thành công, gồm cả task không cần thay đổi |
| `changed` | Số kết quả task báo đã làm thay đổi trạng thái |
| `unreachable` | Số kết quả host không thể kết nối để thực thi |
| `failed` | Số task bị đánh dấu thất bại |
| `skipped` | Số task bị bỏ qua bởi điều kiện, tag hoặc cơ chế thực thi |
| `rescued` | Số task lỗi được xử lý qua nhánh `rescue` |
| `ignored` | Số lỗi được bỏ qua theo cơ chế ignore tương ứng |

Các bộ đếm giúp nhận diện host có vấn đề nhưng không thay thế thông báo lỗi chi tiết. Một host có `failed=0` nhưng `unreachable=1` vẫn chưa được triển khai thành công.

**Không nhầm trạng thái Ansible với sức khỏe ứng dụng.** Một task service có thể hoàn thành nhưng endpoint vẫn lỗi; ngược lại, `changed=0` không chứng minh cấu hình đúng nếu task dùng `changed_when` sai. Với dịch vụ quan trọng, cần thêm health check, metric hoặc truy vấn xác minh độc lập ngoài recap.

## 3. Lỗi cú pháp: phát hiện trước khi task chạy

Lỗi cú pháp xuất hiện khi Ansible không thể đọc hoặc phân tích playbook/task đúng cách. Nguyên nhân thường gặp:

- YAML thụt lề sai, dùng tab hoặc đặt dấu hai chấm không phù hợp.
- `tasks`, `handlers`, `vars` hoặc `block` đặt sai cấp.
- Thiếu dấu nháy hoặc giá trị YAML bị phân tích thành kiểu dữ liệu ngoài dự kiến.
- Tên module sai hoặc cấu trúc tham số không hợp lệ.
- Biểu thức Jinja2 không hợp lệ tại vị trí được parse.
- `include` hoặc `import` trỏ tới file không tồn tại hoặc file được nạp có lỗi cú pháp.

Ví dụ YAML sai:

```yaml
---
- name: Cài công cụ
  hosts: webservers
  tasks:
    - name: Cài curl
      ansible.builtin.package:
      name: curl
        state: present
```

Trường `name` bị thụt lề sai cấp so với `ansible.builtin.package`. Cấu trúc đúng:

```yaml
---
- name: Cài công cụ
  hosts: webservers
  tasks:
    - name: Cài curl
      ansible.builtin.package:
        name: curl
        state: present
```

### Kiểm tra cú pháp mà không thực thi task

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check
```

Lệnh `--syntax-check` yêu cầu Ansible parse/kiểm tra cấu trúc playbook nhưng không chạy task triển khai. Đây là bước nên đặt trong CI hoặc thực hiện trước khi thay đổi hệ thống.

Có thể bổ sung các bước xác minh phạm vi:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks
```

`--list-hosts` cho biết host pattern chọn những máy nào; `--list-tasks` cho biết danh sách task mà Ansible dự định chạy. Chúng hữu ích để review phạm vi nhưng không thay thế syntax check hoặc kiểm thử môi trường.

### Vì sao `block/rescue` không bắt được lỗi cú pháp?

`block/rescue/always` là cơ chế xử lý lỗi trong **luồng thực thi task**. Nếu playbook không parse được, Ansible chưa chạy tới block để có cơ hội gọi `rescue`. Vì vậy không thể dùng block để bắt YAML parse error của chính file chứa block đó. Hãy sửa nội dung, rồi chạy lại `--syntax-check` và công cụ lint phù hợp.

**Syntax check không bảo đảm mọi thứ sẽ chạy thành công.** Nó không xác minh đầy đủ biến runtime, quyền, kết nối, repository, đường dẫn trên máy đích hoặc hành vi của ứng dụng.

## 4. Lỗi task: module đã được gọi nhưng kết quả thất bại

Lỗi task xảy ra khi Ansible thực thi task và kết quả bị đánh dấu `failed`. Nguyên nhân có thể là:

- Gói không có trong repository hoặc package manager trả lỗi.
- File đích không có quyền ghi.
- Module nhận tham số sai hoặc không tìm thấy resource.
- Lệnh trả mã thoát khác 0.
- `failed_when` đánh giá kết quả là thất bại.
- Validation cấu hình thất bại hoặc dịch vụ không khởi động.

Ví dụ lệnh kiểm tra file bắt buộc:

```yaml
- name: Kiểm tra file cấu hình bắt buộc
  ansible.builtin.command: test -f /etc/catalog/catalog.yml
```

Nếu file không tồn tại, `test` trả mã khác 0 và task bị đánh dấu failed. Đây có thể là kết quả đúng nếu file thật sự bắt buộc; nếu file tùy chọn, cần biểu đạt điều kiện phù hợp.

### Host bị loại khỏi phần còn lại của play sau lỗi task

Theo hành vi mặc định, khi task thất bại trên một host, Ansible loại host đó khỏi vòng thực thi các task tiếp theo của play. Những host khác có thể tiếp tục. Playbook không tự rollback các task đã hoàn thành trước lỗi.

Ví dụ:
- `web01` cài package thành công.
- `web02` cài package thành công nhưng render template thất bại.
- `web03` vẫn có thể thực hiện task tiếp theo nếu không có chính sách dừng chung.

Hãy thiết kế trạng thái có thể chạy lại, nhận diện host lỗi và ghi nhận thay đổi đã xảy ra trước điểm thất bại.

## 5. Định nghĩa chính xác `failed_when` và `changed_when`

Với module `command`/`shell`, Ansible thường dựa vào exit code để xác định thất bại. Khi chương trình có quy ước riêng, bạn có thể mô tả rõ điều kiện.

Ví dụ:

```yaml
- name: Kiểm tra trạng thái đồng bộ
  ansible.builtin.command: /usr/local/bin/catalog-sync --status
  register: sync_status
  changed_when: false
  failed_when: sync_status.rc not in [0, 2]
```

Ví dụ giả định công cụ trả:
- `rc=0`: hoạt động bình thường.
- `rc=2`: trạng thái chưa đồng bộ nhưng không phải lỗi kiểm tra.
- Mã khác: lỗi thực sự.

Đây là quy ước của chương trình giả định; phải thay bằng tài liệu và kết quả thực tế. `changed_when: false` phù hợp vì lệnh `--status` chỉ đọc. Với lệnh thay đổi dữ liệu, không đặt `changed_when: false` chỉ để recap đẹp.

### Nhiều điều kiện trong `failed_when`

Khi dùng danh sách điều kiện, các biểu thức được nối theo logic **AND**:

```yaml
- name: Kiểm tra kết quả công cụ
  ansible.builtin.command: /usr/local/bin/catalog-check
  register: check_result
  changed_when: false
  failed_when:
    - check_result.rc != 0
    - "'FATAL' in check_result.stdout"
```

Task chỉ bị đánh dấu failed khi **cả hai điều kiện** đều đúng. Nếu muốn thất bại khi một trong hai điều kiện xảy ra, viết biểu thức `or` rõ ràng:

```yaml
failed_when: check_result.rc != 0 or 'FATAL' in check_result.stdout
```

Chọn logic theo hợp đồng của chương trình. Biểu thức sai có thể khiến lỗi nghiêm trọng bị bỏ lọt hoặc khiến playbook dừng dù kết quả hợp lệ.

## 6. Khác biệt giữa `ignore_errors` và `ignore_unreachable`

Hai keyword này xử lý hai loại kết quả khác nhau:

| Keyword | Bỏ qua loại nào? | Không giải quyết được |
| --- | --- | --- |
| `ignore_errors: true` | Task đã thực thi và trả kết quả failed | Host unreachable, lỗi cú pháp hoặc lỗi parse trước thực thi |
| `ignore_unreachable: true` | Kết quả host không thể kết nối ở task áp dụng | Lỗi cú pháp hoặc task failed thông thường |

Ví dụ bỏ qua một công cụ tùy chọn:

```yaml
- name: Kiểm tra công cụ có thể chưa được cài
  ansible.builtin.command: /usr/bin/optional-tool --version
  register: optional_version
  changed_when: false
  failed_when: false
```

Đoạn này chỉ hợp lý nếu việc không có công cụ là tình huống chấp nhận được và task tiếp theo có logic phân nhánh. Trong ví dụ, `failed_when: false` đã thay đổi định nghĩa lỗi; thêm `ignore_errors` sẽ dư thừa. Cách tốt hơn thường là kiểm tra package/file tồn tại hoặc đặt điều kiện thất bại đúng với hợp đồng công cụ.

Ví dụ bỏ qua tạm thời host không kết nối được:

```yaml
- name: Kiểm tra một host có thể đang bảo trì
  ansible.builtin.ping:
  ignore_unreachable: true
```

Host unreachable không tự nhiên có thể thực hiện task tiếp theo; Ansible vẫn chưa có kết nối để chạy module. Keyword điều khiển cách Ansible xử lý kết quả unreachable trong phạm vi thực thi tiếp theo. Nếu mục tiêu là khôi phục host, cần sửa nguyên nhân kết nối và cân nhắc kích hoạt lại host trong play sau.

**Không dùng ignore một cách mặc định.** Bỏ qua lỗi có thể hợp lệ trong bước thăm dò tùy chọn; với cài đặt, cấu hình, bảo mật hoặc kiểm tra bắt buộc, nó có thể tạo trạng thái triển khai không đồng nhất mà pipeline vẫn tiếp tục.

## 7. Host không kết nối được: nhận diện và điều tra `UNREACHABLE`

Unreachable có nghĩa Ansible không thể giao tiếp với host qua connection plugin hoặc không thể hoàn tất thao tác kết nối cần thiết. Các nguyên nhân phổ biến:

- DNS không phân giải hoặc `ansible_host` sai.
- Host tắt, reboot, mất mạng hoặc route/firewall chặn.
- SSH/WinRM không lắng nghe hoặc sai port.
- Sai user, private key, mật khẩu hoặc phương thức xác thực.
- Host key không phù hợp khi SSH kiểm tra định danh.
- Proxy/bastion/jump host có vấn đề.
- Môi trường remote hoặc privilege escalation có timeout.
- Python hay thành phần cần cho module thiếu; một số trường hợp này có thể được báo dưới dạng task/module failure chứ không phải lỗi kết nối thuần túy.

Ví dụ output:

```text
web02 | UNREACHABLE! => {
    "changed": false,
    "msg": "Failed to connect to the host via ssh: Connection timed out",
    "unreachable": true
}
```

Đây không phải lỗi cú pháp và cũng không phải module `apt`/`service` đã thực thi thất bại. Trước tiên hãy điều tra đường kết nối.

### Bước điều tra từ control node

Kiểm tra inventory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --host web02
```

Xác nhận `ansible_host`, `ansible_port`, `ansible_user`, connection plugin và đường dẫn key nếu được khai báo.

Thử kết nối Ansible:

```bash
ansible -i inventories/staging/hosts.yml web02 \
  -m ansible.builtin.ping -vvv
```

`ansible.builtin.ping` không phải ICMP ping; nó kiểm tra khả năng Ansible kết nối và chạy module trên host. `-vvv` cung cấp log chi tiết hơn về kết nối. Output có thể chứa thông tin nội bộ nên cần kiểm soát quyền truy cập log.

Nếu dùng SSH, có thể kiểm tra độc lập:

```bash
ssh -vvv -i ~/.ssh/ansible_deploy deploy@web02.example.net
```

Lệnh này chỉ phù hợp nếu chính sách SSH cho phép và địa chỉ/user/key khớp inventory. Không tắt host key checking hoặc hạ mức bảo mật SSH chỉ để biến lỗi thành kết nối thành công.

### Khôi phục host sau unreachable

Quy trình nên là:

1. Sửa nguyên nhân: DNS, route, firewall, SSH service, key, user hoặc bastion.
2. Xác minh kết nối độc lập từ control node.
3. Trong playbook phù hợp, dùng cơ chế xóa trạng thái host lỗi cho những play tiếp theo nếu thật sự cần.
4. Chạy lại task cần thiết với inventory và `--limit` rõ ràng.
5. Xác minh trạng thái trên host, không chỉ dựa vào việc host đã xuất hiện lại trong recap.

Ansible có meta action:

```yaml
- name: Kích hoạt lại host failed/unreachable cho các play tiếp theo
  ansible.builtin.meta: clear_host_errors
```

`meta: clear_host_errors` xóa trạng thái failed/unreachable để host được xem xét lại trong các play tiếp theo của lượt chạy. Nó **không sửa DNS, khởi động SSH hoặc tự tạo kết nối thành công**. Phải khắc phục điều kiện bên ngoài trước khi host có thể thực thi task.

Với persistent connection, có thể cần đóng kết nối hiện tại để lần sau thiết lập lại:

```yaml
- name: Reset persistent connection
  ansible.builtin.meta: reset_connection
```

`reset_connection` đóng kết nối persistent để Ansible tạo kết nối mới khi cần; nó không thay thế việc sửa mạng hoặc xác thực.

## 8. Xử lý lỗi bằng `block`, `rescue` và `always`

Ba phần này giúp nhóm task và xác định hành động khi một task **thất bại trong quá trình thực thi**:

- `block`: nhóm các task chính.
- `rescue`: chạy khi task trong block gặp lỗi phù hợp để rescue.
- `always`: chạy sau block/rescue dù block thành công hay thất bại, phù hợp cho ghi nhận hoặc dọn dẹp cần thiết.

Ví dụ:

```yaml
---
- name: Triển khai ứng dụng có nhánh xử lý lỗi
  hosts: appservers
  become: true

  tasks:
    - name: Cập nhật ứng dụng
      block:
        - name: Render cấu hình
          ansible.builtin.template:
            src: catalog.yml.j2
            dest: /etc/catalog/catalog.yml
            owner: root
            group: root
            mode: '0640'
            validate: '/usr/local/bin/catalog --check-config %s'

        - name: Khởi động lại dịch vụ catalog
          ansible.builtin.service:
            name: catalog
            state: restarted

        - name: Kiểm tra endpoint cục bộ
          ansible.builtin.uri:
            url: http://127.0.0.1:8080/health
            status_code: 200

      rescue:
        - name: Ghi nhận host triển khai thất bại
          ansible.builtin.debug:
            msg: "Triển khai thất bại trên {{ inventory_hostname }}; cần điều tra."

        - name: Giữ kết quả ở trạng thái thất bại
          ansible.builtin.fail:
            msg: "Không thể xác nhận ứng dụng catalog hoạt động bình thường."

      always:
        - name: Ghi thông tin kết thúc luồng kiểm tra
          ansible.builtin.debug:
            msg: "Đã kết thúc luồng triển khai trên {{ inventory_hostname }}"
```

Ví dụ này chỉ minh họa luồng điều khiển. Task `rescue` gọi `fail` để lượt chạy vẫn kết thúc với lỗi sau khi ghi nhận. Nếu muốn coi lỗi đã được phục hồi và tiếp tục, hãy thiết kế nhánh rescue thực sự khôi phục trạng thái, kiểm chứng lại, rồi mới kết thúc rescue mà không phát sinh lỗi mới.

### Những điều rescue không làm

`rescue` không phải try/catch tổng quát:

- Lỗi YAML/parser khiến playbook không bắt đầu thực thi nên block không thể cứu.
- Host unreachable không tương đương task failed thông thường và không phải trường hợp rescue đáng tin cậy.
- Lỗi ngoài block không được block này xử lý.
- Lỗi ở task rescue có thể khiến host tiếp tục failed.
- File hoặc dịch vụ đã thay đổi trước điểm lỗi không tự động được rollback.

Nếu cần giữ trạng thái thành công/thất bại rõ ràng, hãy ghi nhận nguyên nhân và kết quả rescue bằng biến hoặc hệ thống logging được phê duyệt. Đừng chỉ dùng `debug` rồi để pipeline hiểu nhầm là triển khai hoàn tất.

## 9. Kiểm soát phạm vi lỗi toàn play và đợt triển khai

Mặc định, lỗi trên một host không nhất thiết dừng mọi host khác. Một số keyword điều khiển hành vi:

| Cơ chế | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `any_errors_fatal: true` | Play | Dừng play trên các host còn lại khi xảy ra lỗi fatal theo quy tắc Ansible |
| `max_fail_percentage` | Play/batch | Dừng khi tỷ lệ host thất bại vượt ngưỡng được cấu hình |
| `serial` | Play | Chia host thành từng lô; ảnh hưởng nhịp thực thi và xử lý lỗi |
| `ignore_errors` | Task | Bỏ qua một số kết quả failed của task |
| `ignore_unreachable` | Task hoặc play | Bỏ qua xử lý host unreachable theo keyword |
| `block/rescue` | Nhóm task trên host | Thực hiện nhánh xử lý khi task trong block thất bại |

Ví dụ dừng đợt triển khai khi có lỗi:

```yaml
---
- name: Rolling deployment có kiểm soát lỗi
  hosts: webservers
  become: true
  serial: 2
  any_errors_fatal: true

  tasks:
    - name: Cập nhật cấu hình web
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

    - name: Kiểm tra dịch vụ web
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Đây là ví dụ kiểm soát lỗi, không phải quy trình production đầy đủ. `any_errors_fatal` không tự hoàn tác thay đổi ở batch đã hoàn thành; `serial` không tự drain host khỏi load balancer; health check cục bộ không thay thế kiểm tra từ góc nhìn người dùng. Cần chuẩn bị backup/version, health check phù hợp và phương án khôi phục.

`max_fail_percentage` hữu ích khi chấp nhận một tỷ lệ lỗi có giới hạn, nhưng cần hiểu cách tính và mối liên hệ với `serial`. Đặt ngưỡng dựa trên capacity và khả năng chịu lỗi của dịch vụ, không chọn tùy ý.

## 10. Chọn công cụ kiểm tra theo loại lỗi

| Mục tiêu | Công cụ | Điều nó giúp xác minh |
| --- | --- | --- |
| Parse/syntax | `ansible-playbook --syntax-check` | Cấu trúc playbook có thể được phân tích |
| Phạm vi host | `ansible-inventory --graph`, `--list-hosts` | Host/group được chọn |
| Kết nối module | `ansible ... -m ansible.builtin.ping` | Connection và khả năng chạy module trên host |
| Log chi tiết | `-v`, `-vv`, `-vvv` | Thêm thông tin điều tra task/connection |
| Dự đoán thay đổi | `--check --diff` | Mô phỏng trong phạm vi module hỗ trợ |
| Kiểm tra chất lượng | `ansible-lint` | Quy tắc phong cách và một số vấn đề Ansible-specific |
| Xác nhận nghiệp vụ | Health check, API, metric, test ứng dụng | Ứng dụng có hoạt động theo yêu cầu hay không |

Quy trình preflight:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible -i inventories/staging/hosts.yml webservers \
  -m ansible.builtin.ping

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web01 --check --diff
```

Đọc output theo trình tự:

1. Inventory có đúng host/group?
2. Playbook parse thành công?
3. Host pattern chọn đúng máy?
4. Control node kết nối được với host?
5. Module có hỗ trợ check mode và dự đoán phù hợp?
6. Sau khi chạy thật ở staging, dịch vụ có đạt yêu cầu nghiệp vụ?

`--check` không bảo đảm mọi task được mô phỏng đầy đủ. Ví dụ task cài package có thể chưa thực sự tạo file cần thiết cho task tiếp theo; module `command`/`shell` cũng có giới hạn. `--diff` có thể làm lộ mật khẩu, token hoặc dữ liệu cấu hình nhạy cảm; chỉ bật khi phạm vi và log được kiểm soát.

## 11. Đọc log và truy nguyên nguyên nhân

Một kết quả task thường chứa các trường có ích:

- `msg`: thông báo lỗi hoặc mô tả kết quả.
- `rc`: mã trả về của lệnh khi module cung cấp.
- `stdout`, `stderr`: đầu ra chuẩn và lỗi chuẩn của chương trình.
- `exception`: thông tin ngoại lệ trong một số kết quả/module.
- `invocation`: thông tin lời gọi module khi output/debug hiển thị.
- `unreachable`: dấu hiệu host không kết nối được.

Ví dụ task ghi nhận kết quả lệnh:

```yaml
- name: Kiểm tra cú pháp cấu hình catalog
  ansible.builtin.command: /usr/local/bin/catalog --check-config
  register: config_check
  changed_when: false
  failed_when: config_check.rc != 0

- name: Hiển thị thông báo nếu kiểm tra đạt
  ansible.builtin.debug:
    msg: "{{ config_check.stdout }}"
```

Nếu `rc` khác 0, task thất bại và task sau trên host đó không chạy theo mặc định. Đừng in output nếu nó có thể chứa secret hoặc thông tin nội bộ.

Verbose để điều tra:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml -vvv
```

`-vvv` hữu ích khi điều tra SSH, interpreter discovery, module transfer hoặc invocation. Không mặc định bật verbose cao trong log công khai vì có thể tiết lộ đường dẫn, username, hostname, đối số và dữ liệu nội bộ.

### Bảo vệ log bí mật

`no_log: true` có thể ngăn Ansible hiển thị dữ liệu task trong output thông thường, nhưng không phải biện pháp bảo mật toàn diện cho mọi logging, callback tùy biến hoặc debug chủ động. Không đưa secret vào command line, task name, URL hiển thị hoặc `debug`; dùng Ansible Vault/secret manager và bảo vệ quyền truy cập log.

## 12. Những lỗi xử lý thường gặp và cách tránh

| Cách xử lý chưa phù hợp | Vì sao sai | Thay bằng |
| --- | --- | --- |
| Dùng `ignore_errors` để bỏ qua SSH timeout | Đây là lỗi unreachable, không phải task failed thông thường | `ignore_unreachable` nếu thật sự chấp nhận, rồi sửa kết nối |
| Dùng `block/rescue` để bắt YAML lỗi | Parser dừng trước khi chạy block | `--syntax-check`, sửa YAML, lint |
| Bỏ qua tất cả lỗi để play tiếp tục | Có thể tạo hệ thống ở trạng thái nửa hoàn thành | Phân loại lỗi, rescue có kiểm chứng hoặc dừng |
| `failed_when: false` cho lệnh thay đổi | Che lỗi thật và làm recap sai | Định nghĩa điều kiện dựa trên hợp đồng công cụ |
| Chỉ nhìn `failed=0` | Host vẫn có thể unreachable hoặc task bị skip | Đọc unreachable, skipped, ignored, phạm vi host và health check |
| Chạy lại toàn fleet ngay sau lỗi | Có thể lặp tác động hoặc mở rộng lỗi | Xác định host/task lỗi, giới hạn `--limit`, kiểm tra idempotence |
| Tắt SSH host key checking để hết lỗi | Giảm bảo vệ trước giả mạo máy chủ | Cập nhật/đối chiếu `known_hosts` theo quy trình |
| Dùng `meta: clear_host_errors` mà chưa sửa mạng | Host được đưa lại vào phạm vi nhưng vẫn không kết nối | Khắc phục DNS/network/SSH trước, sau đó kích hoạt lại |
| Cho rằng rescue đã rollback | Rescue chỉ chạy task bạn định nghĩa | Viết rollback có chủ đích và xác minh |
| Bật `force_handlers` trong mọi play | Handler có thể chạy sau lỗi khi trạng thái chưa an toàn | Chỉ bật khi hiểu rõ hậu quả và validation |

## 13. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: nhận diện ba loại lỗi

Trong môi trường lab có quyền quản lý, chuẩn bị playbook:

```yaml
---
- name: Thực hành phân loại lỗi
  hosts: lab
  gather_facts: false

  tasks:
    - name: Task thành công
      ansible.builtin.debug:
        msg: "Bắt đầu kiểm tra"

    - name: Task cố tình thất bại
      ansible.builtin.command: /bin/false

    - name: Task phía sau lỗi
      ansible.builtin.debug:
        msg: "Task này thường không chạy trên host đã failed"
```

Chạy playbook và quan sát `failed`. Thêm `block/rescue/always` để ghi nhận lỗi và giải thích recap thay đổi thế nào.

Tạo một bản sao trong lab có YAML thụt lề sai rồi chạy `--syntax-check`; xác định vì sao không có task nào thực thi. Khôi phục cú pháp sau thử nghiệm.

Tách một host lab khỏi mạng hoặc dùng địa chỉ/port không thể kết nối trong inventory thử nghiệm; chạy module ping để quan sát `UNREACHABLE`. Không cố ý chặn đường kết nối đến control node hoặc máy production.

### Bài thực hành 2: phân biệt hai keyword ignore

Tạo hai task độc lập trong lab:
- Một task chạy được nhưng trả exit code khác 0.
- Một task hướng tới host lab không kết nối được.

Thử `ignore_errors: true` ở task thứ nhất và `ignore_unreachable: true` ở task thứ hai. Đối chiếu output để thấy chúng không thay thế cho nhau. Sau cùng, gỡ các keyword ignore và xác định trạng thái đúng mà pipeline nên báo.

### Bài thực hành 3: xử lý lỗi có kiểm chứng

1. Viết playbook có `block` gồm render file và restart service trong lab.
2. Dùng `validate` để kiểm tra file cấu hình trước khi thay thế.
3. Thêm task health check sau restart.
4. Thử một lỗi health check có kiểm soát.
5. Trong `rescue`, ghi nguyên nhân và thực hiện bước khôi phục đã được thiết kế.
6. Sau khôi phục, xác nhận file và service thực sự trở về trạng thái hợp lệ; không chỉ in thông báo thành công.
7. Dùng `always` để ghi việc kết thúc luồng kiểm tra.

Chỉ thực hiện các bước gây lỗi có chủ đích trong lab hoặc môi trường được phép. Không thử làm mất kết nối SSH hay phá cấu hình trên production.

### Câu hỏi tự kiểm tra

**1. `FAILED` khác `UNREACHABLE` ở đâu?**  
`FAILED` là task đã được thực thi nhưng thất bại theo kết quả module hoặc `failed_when`. `UNREACHABLE` là Ansible không thể kết nối với host để thực thi task.

**2. `ignore_errors: true` có bỏ qua SSH timeout không?**  
Không. SSH timeout thường là unreachable; keyword liên quan là `ignore_unreachable` nếu việc bỏ qua có chủ đích.

**3. `block/rescue` có bắt được lỗi YAML parse không?**  
Không. YAML/playbook phải parse được trước khi Ansible chạy task trong block.

**4. Vì sao nên chạy `--syntax-check` trước triển khai?**  
Để phát hiện nhiều lỗi parse/cấu trúc trước khi task có khả năng thay đổi hệ thống.

**5. `meta: clear_host_errors` có sửa lỗi mạng không?**  
Không. Nó xóa trạng thái failed/unreachable để host được xem xét lại ở các play tiếp theo; điều kiện kết nối thực tế vẫn phải được khắc phục.

**6. Khi `failed_when` là danh sách nhiều biểu thức, chúng được kết hợp thế nào?**  
Các điều kiện trong danh sách được kết hợp theo logic AND. Nếu muốn một trong nhiều điều kiện gây thất bại, viết biểu thức OR rõ ràng.

**7. `rescue` đã chạy nghĩa là triển khai thành công chưa?**  
Chưa. Rescue chỉ cho biết nhánh xử lý lỗi được thực thi. Cần kiểm chứng trạng thái sau khôi phục và quyết định rõ lượt chạy phải được coi là thành công hay thất bại.

**8. `failed=0` có đủ để kết luận toàn bộ fleet đã được xử lý không?**  
Không. Phải kiểm tra `unreachable`, `skipped`, `ignored`, tập host ban đầu và health check. Host unreachable có thể không có task failed nhưng vẫn chưa được quản lý.

Kỹ năng xử lý lỗi tốt trong Ansible bắt đầu từ việc **phân loại đúng lỗi ở đúng giai đoạn**. Lỗi cú pháp cần được phát hiện trước khi chạy; lỗi task cần được điều khiển bằng điều kiện và nhánh phục hồi có kiểm chứng; lỗi unreachable cần được điều tra ở tầng kết nối rồi mới kích hoạt lại host. Kết hợp inventory rõ ràng, kiểm tra trước triển khai, logging an toàn và chiến lược chạy lại idempotent sẽ giúp đưa playbook trở về trạng thái nhất quán mà vẫn giữ bằng chứng về những gì đã xảy ra.

## Tài liệu tham khảo chính thức

- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Validating playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html#verifying-playbooks)
- [Ansible — Blocks: error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible — ansible-playbook command line](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
