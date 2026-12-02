# Phân biệt ignore_errors, ignore_unreachable và xử lý phục hồi

## Mục tiêu bài học

Trong vận hành Ansible, lỗi có thể đến từ một task chạy sai, một dịch vụ chưa sẵn sàng, quyền truy cập không đủ, hoặc máy đích mất kết nối. Mỗi loại lỗi cần một cách phản ứng khác nhau. Sau bài học, bạn có thể:

- Phân biệt task **failed** với host **UNREACHABLE**, hiểu phạm vi của `ignore_errors` và `ignore_unreachable`.
- Chọn đúng nơi đặt tùy chọn bỏ qua lỗi: ở task hoặc play, và đánh giá ảnh hưởng tới các task phía sau.
- Dùng `block`, `rescue`, `always` để tổ chức quy trình xử lý khi task thất bại.
- Hiểu giới hạn của `rescue` đối với lỗi kết nối và cách đưa host đã bị loại khỏi play trở lại bằng `meta: clear_host_errors`.
- Điều chỉnh kết quả bằng `failed_when`, `changed_when`, retry và điều kiện `until`.
- Chọn giữa bỏ qua lỗi, phục hồi, dừng play, dừng toàn bộ lượt chạy hoặc tiếp tục các host còn lại.
- Viết quy trình xử lý lỗi có thể kiểm tra trên localhost trước khi áp dụng vào playbook quản lý hạ tầng thật.

Module Ansible giúp tự động hóa cấu hình qua inventory, kết nối, playbook, module, biến Jinja2, roles, collections và Vault. Một quy trình vận hành tin cậy cần thể hiện rõ **lỗi nào có thể bỏ qua, lỗi nào cần khắc phục, và khi nào phải dừng triển khai**. Bỏ qua lỗi thiếu kiểm soát có thể làm playbook báo thành công dù cấu hình chưa đạt trạng thái mong muốn.

## 1. Phân biệt task failed và host unreachable

Ansible xử lý riêng hai tình huống chính:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **FAILED** | Ansible thực thi được task nhưng task báo lỗi hoặc điều kiện thất bại | Lệnh trả exit code khác 0, module không cài được package, assert không đạt |
| **UNREACHABLE** | Ansible không thể thực hiện kết nối tới host để tiếp tục thực thi | SSH timeout, sai khóa, DNS không phân giải, connection plugin không kết nối được |
| **SKIPPED** | Task không chạy do điều kiện, tag hoặc cơ chế bỏ qua | `when` trả false |
| **OK** | Task chạy thành công, không báo thay đổi | Kiểm tra trạng thái đã đúng |
| **CHANGED** | Task chạy thành công và báo đã thay đổi trạng thái | Tạo file, cập nhật package hoặc metadata |

Ví dụ task thất bại do lệnh trả mã khác 0:

```yaml
- name: Kiem tra lenh co the that bai
  ansible.builtin.command:
    argv:
      - /usr/bin/false
```

Module command có thể chạy trên host nhưng nhận mã thoát khác 0, vì vậy Ansible đánh dấu task là `FAILED`.

Ngược lại, nếu SSH không kết nối được, task chưa thể chạy trên managed node. Ansible đánh dấu host là `UNREACHABLE` và thông thường loại host đó khỏi các task tiếp theo trong play.

```text
                    Task được giao chạy
                           |
                           v
                 Ansible kết nối host?
                      /          \
                    Có            Không
                    |               |
                    v               v
              Chạy module       UNREACHABLE
                    |           Host bị loại khỏi
             Module thành công?  play hiện tại
                /       \
              Có         Không
              |            |
              v            v
             OK          FAILED
```

**Khác biệt cốt lõi:** `ignore_errors` xử lý kết quả failed của task; `ignore_unreachable` xử lý trạng thái không kết nối được host. Hai tùy chọn không thay thế cho nhau.

## 2. ignore_errors: bỏ qua task failed

`ignore_errors: true` yêu cầu Ansible tiếp tục chạy các task sau trên host khi một task đã thực thi nhưng báo failed, trong phạm vi tùy chọn được đặt.

Ví dụ:

```yaml
---
- name: Tiep tuc sau task that bai
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Thu chay lenh false
      ansible.builtin.command:
        argv:
          - /usr/bin/false
      ignore_errors: true

    - name: Task sau van duoc thuc thi
      ansible.builtin.debug:
        msg: "Play tiep tuc sau task failed."
```

Chạy trên môi trường POSIX có `/usr/bin/false`:

```bash
ansible-playbook -i localhost, ignore-errors.yml
```

Task đầu vẫn được ghi nhận failed/ignored trong kết quả; task kế tiếp tiếp tục. Tùy cách hiển thị recap và phiên bản, host có thể vẫn thể hiện số task ignored. **Bỏ qua lỗi không có nghĩa lỗi chưa từng xảy ra hoặc nguyên nhân đã được khắc phục.**

### 2.1. Khi nào phù hợp?

Có thể cân nhắc `ignore_errors` khi task là phép kiểm tra tùy chọn, một bước dò tìm không bắt buộc, hoặc kết quả lỗi đã được xử lý theo logic khác. Tuy vậy, nếu thất bại cần được nhận biết để đưa ra quyết định, hãy dùng `register` và kiểm tra kết quả thay vì chỉ bỏ qua.

Ví dụ kiểm tra một file tùy chọn:

```yaml
- name: Doc thong tin file tuy chon
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /opt/example/optional.flag
  register: optional_file_check
  changed_when: false
  failed_when: false

- name: Thong bao file khong ton tai
  ansible.builtin.debug:
    msg: "Optional flag is absent."
  when: optional_file_check.rc != 0
```

Ở đây `failed_when: false` làm task không bị xem là failed với mọi mã trả về. Nó phù hợp khi mã khác 0 được thiết kế như tín hiệu kiểm tra. Nhưng nếu lệnh có thể thất bại do nguyên nhân khác (ví dụ không có quyền thực thi), cách xử lý này có thể che mất lỗi ngoài dự kiến. Trong trường hợp đó, kiểm tra mã trả về rõ ràng và fail với những lỗi không được chấp nhận.

### 2.2. Những gì ignore_errors không xử lý

`ignore_errors` không phải cơ chế bắt mọi lỗi. Nó không bảo vệ khỏi:

- Host unreachable do SSH/WinRM hoặc connection plugin.
- Lỗi phân tích cú pháp playbook/YAML xảy ra trước khi task chạy.
- Lỗi không thể tạo task hoặc lỗi undefined xảy ra trong giai đoạn xử lý trước thực thi theo cách tùy chọn này không kiểm soát.
- Những sự cố khiến Ansible không thể chạy tiếp quy trình điều khiển.
- Một task thất bại nhưng làm dữ liệu hoặc hệ thống ở trạng thái không an toàn.

Vì vậy, không nên đặt `ignore_errors: true` toàn cục để “cho playbook chạy hết”. Điều đó làm giảm khả năng phát hiện lỗi triển khai thật.

## 3. ignore_unreachable: bỏ qua host không kết nối được

`ignore_unreachable: true` cho phép playbook tiếp tục các task tiếp theo đối với host bị đánh dấu unreachable, theo phạm vi áp dụng và các lần thử kết nối tiếp theo.

Ví dụ:

```yaml
---
- name: Bo qua host unreachable trong buoc tuy chon
  hosts: lab
  gather_facts: false

  tasks:
    - name: Thu ket noi host
      ansible.builtin.ping:
      ignore_unreachable: true

    - name: Ghi nhan host tiep tuc trong play
      ansible.builtin.debug:
        msg: "Host van nam trong luong dieu khien."
```

Lệnh `ansible.builtin.ping` ở đây là module kiểm tra Ansible qua connection, không phải ICMP. Nếu host không kết nối được, task được đánh dấu unreachable nhưng tùy chọn cho phép tiếp tục luồng task thay vì loại host theo cách mặc định.

**Không nên hiểu rằng `ignore_unreachable` đã sửa kết nối.** Nếu SSH vẫn timeout hoặc thông tin xác thực sai, task remote tiếp theo vẫn có thể unreachable. Tùy chọn chỉ thay đổi việc xử lý trạng thái lỗi trong play.

### 3.1. Phạm vi task và play

Có thể đặt ở task:

```yaml
- name: Mot buoc ket noi co the khong san sang
  ansible.builtin.ping:
  ignore_unreachable: true
```

Hoặc đặt ở cấp play để áp dụng cho các task trong play:

```yaml
- name: Play co chinh sach bo qua unreachable
  hosts: lab
  ignore_unreachable: true
  gather_facts: false
  tasks:
    - name: Kiem tra host
      ansible.builtin.ping:
```

Dùng ở cấp task khi chỉ một thao tác được phép bỏ qua kết nối. Dùng ở cấp play khi chính sách cho toàn bộ play đã được xác định rõ. Tránh cấu hình rộng hơn nhu cầu vì nó có thể làm các task quản trị sau đó tiếp tục chạy trên host đang mất kết nối.

## 4. So sánh hai tùy chọn

| Tiêu chí | `ignore_errors` | `ignore_unreachable` |
| --- | --- | --- |
| Xử lý | Task failed | Host unreachable |
| Task đã thực thi được chưa? | Có, task đã có kết quả failed | Kết nối thất bại nên module không thực thi bình thường |
| Task tiếp theo trên host | Tiếp tục theo luồng play | Có thể tiếp tục luồng điều khiển, nhưng kết nối lại vẫn có thể thất bại |
| Sửa nguyên nhân lỗi? | Không | Không |
| Ví dụ | Lệnh trả rc=1 | SSH timeout |
| Phù hợp | Thất bại được xác định là không chặn | Host tạm thời không khả dụng và việc bỏ qua được chấp thuận |

Không dùng hai cờ này như một “công tắc an toàn”. Hãy ghi nhận kết quả, phân loại lỗi và đặt điều kiện dừng rõ ràng khi tác vụ là bắt buộc.

## 5. Đọc kết quả bằng register và kiểm tra nguyên nhân

Nếu một bước có thể thất bại nhưng playbook vẫn phải ra quyết định, dùng `register`:

```yaml
- name: Kiem tra endpoint tuy chon
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /etc/example/optional.conf
  register: optional_check
  changed_when: false
  failed_when: false

- name: Ghi nhan ket qua
  ansible.builtin.debug:
    msg: "rc={{ optional_check.rc }}"
```

Đối với một task thực thi thành công, `register` thường chứa `rc`, `stdout`, `stderr` và các metadata liên quan. Từ đó, bạn có thể chia lỗi thành các trường hợp chấp nhận được và không chấp nhận được.

Ví dụ chỉ chấp nhận rc 0 hoặc 1:

```yaml
- name: Kiem tra file va phan loai ket qua
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /etc/example/optional.conf
  register: file_check
  changed_when: false
  failed_when: file_check.rc not in [0, 1]
```

Mã 0 nghĩa là file tồn tại; mã 1 nghĩa là file không tồn tại. Các mã khác được xem là lỗi cần dừng. Đây là kiểm tra có chủ đích, tốt hơn việc cho phép mọi lỗi trôi qua.

### 5.1. failed_when và biểu thức nhiều điều kiện

`failed_when` quyết định khi nào Ansible xem task là failed. Ví dụ:

```yaml
- name: Run health check
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-health
  register: health
  changed_when: false
  failed_when: health.rc != 0 or 'unhealthy' in health.stdout
```

Task failed khi mã trả về khác 0 **hoặc** output chứa từ `unhealthy`.

Khi dùng danh sách điều kiện:

```yaml
failed_when:
  - result.rc != 0
  - "'fatal' in result.stderr"
```

Các phần tử trong danh sách `failed_when` được kết hợp bằng **AND**: chỉ khi cả hai biểu thức đúng thì task mới bị đánh dấu failed. Nếu mục đích là OR, hãy đặt `or` trong cùng một biểu thức như ví dụ phía trên.

Tương tự, `changed_when` kiểm soát trạng thái changed; nó không chữa lỗi hoặc quyết định một host có được giữ lại sau unreachable hay không.

## 6. Dùng block, rescue và always để phục hồi task failed

`block` gom các task thành một nhóm. Khi một task trong block thất bại, Ansible có thể chạy các task trong `rescue` để xử lý, sau đó chạy `always` cho phần việc cần thực hiện dù block thành công hay thất bại.

```text
block:
  Task A
  Task B (failed)
       |
       v
    rescue
  Khắc phục / ghi nhận
       |
       v
    always
  Thu thập / dọn dẹp
```

Ví dụ:

```yaml
---
- name: Xu ly loi trong mot quy trinh
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Quy trinh co phuc hoi
      block:
        - name: Buoc chuan bi
          ansible.builtin.debug:
            msg: "Prepare operation"

        - name: Buoc co the that bai
          ansible.builtin.command:
            argv:
              - /usr/bin/false

      rescue:
        - name: Ghi nhan va xu ly loi
          ansible.builtin.debug:
            msg: "Block failed; rescue section is running."

      always:
        - name: Don dep hoac ghi nhat ky
          ansible.builtin.debug:
            msg: "Always section runs after block/rescue."
```

Trong ví dụ lab, task `false` thất bại; `rescue` chạy; tiếp đó `always` chạy. Vì `rescue` xử lý được lỗi theo luồng Ansible, play có thể tiếp tục sau block. Nhưng điều đó **không tự chứng minh nghiệp vụ đã phục hồi thành công**; nếu cần thất bại vẫn phải làm play dừng, hãy dùng `fail` sau bước kiểm tra hoặc để điều kiện xác minh quyết định.

### 6.1. Rescue phải thực sự phục hồi

Không nên chỉ ghi log rồi coi lỗi đã được khắc phục. Ví dụ:

```yaml
rescue:
  - name: Thu phuc hoi dich vu
    ansible.builtin.service:
      name: example-web
      state: started
    register: recovery_result

  - name: Xac nhan phuc hoi thanh cong
    ansible.builtin.assert:
      that:
        - recovery_result is succeeded
      fail_msg: "Khong the phuc hoi dich vu."
```

Ở tình huống thực tế, một task service thành công chưa chắc service phục vụ đúng; cần health check phù hợp. Nếu task rescue thất bại, block vẫn có thể làm host failed.

### 6.2. Lỗi nào không kích hoạt rescue?

Một giới hạn rất quan trọng: **lỗi unreachable không kích hoạt nhánh rescue theo cách task failed thông thường**. Khi Ansible không thể liên lạc với host, nó không thể thực hiện task cứu hộ trên chính host đó. Tương tự, lỗi phân tích cú pháp hoặc một số lỗi điều khiển trước khi task chạy không phải là loại lỗi mà block/rescue xử lý.

Vì vậy:
- Dùng `block/rescue` cho lỗi task có thể thực thi và có kế hoạch khắc phục.
- Dùng `ignore_unreachable` khi chính sách cho phép tạm bỏ qua host không kết nối.
- Dùng `meta: clear_host_errors` khi cần đưa host bị lỗi/unreachable trở lại luồng xử lý trong play tiếp theo.
- Khôi phục DNS, mạng, SSH, credential hoặc dịch vụ kết nối bằng quy trình vận hành thích hợp; rescue không tự mở lại kết nối.

## 7. always: dọn dẹp và ghi nhận kết quả

`always` thường dùng cho những công việc cần chạy sau block dù phần task chính thành công hay rơi vào rescue: ghi log, dọn tệp tạm, thu thập metadata hoặc đóng một bước điều phối.

Ví dụ:

```yaml
- name: Bao dam ghi nhan ket thuc quy trinh
  block:
    - name: Thuc hien cong viec
      ansible.builtin.debug:
        msg: "Work completed."

  rescue:
    - name: Ghi nhan that bai
      ansible.builtin.debug:
        msg: "Work failed."

  always:
    - name: Ghi nhan ket thuc
      ansible.builtin.debug:
        msg: "End of workflow."
```

Cần hiểu phạm vi chính xác: `always` là phần của cơ chế block/rescue và chạy theo các đường xử lý task mà Ansible kiểm soát được. Khi host unreachable, Ansible không thể thực thi tác vụ remote trên host đó, nên **không xem always như bảo đảm dọn dẹp được mọi tình huống mất kết nối**.

Nếu cần dọn tài nguyên trên control node hoặc hệ thống ngoài, hãy thiết kế task chạy trên host thích hợp (ví dụ delegate tới localhost) và xác định rõ dữ liệu nào đã được tạo trước khi lỗi xảy ra.

## 8. Đưa host lỗi trở lại với meta: clear_host_errors

Một host unreachable thường bị loại khỏi các task tiếp theo của play hiện tại. Nếu muốn thử lại ở một play sau sau khi đã có cơ hội khôi phục kết nối, có thể dùng:

```yaml
- name: Play xu ly host ban dau
  hosts: lab
  gather_facts: false
  tasks:
    - name: Thu ping nhung khong dung play chi vi host unreachable
      ansible.builtin.ping:
      ignore_unreachable: true

- name: Dua host loi tro lai va thu lai
  hosts: lab
  gather_facts: false
  tasks:
    - name: Xoa trang thai failed va unreachable
      ansible.builtin.meta: clear_host_errors

    - name: Thu ket noi lai
      ansible.builtin.ping:
```

`meta: clear_host_errors` xóa trạng thái failed/unreachable để host được xem xét lại trong **các play tiếp theo**. Nó không thay đổi mạng, không sửa SSH key và không bảo đảm lần ping tiếp theo thành công.

Trình tự xử lý đúng thường là:

1. Ghi nhận host nào unreachable và nguyên nhân từ output/log.
2. Đảm bảo đã xử lý điều kiện bên ngoài nếu có thể: DNS, network, firewall, SSH daemon, credential, bastion.
3. Trong play phù hợp, dùng `meta: clear_host_errors` để reset trạng thái host.
4. Thực hiện task kiểm tra kết nối lại.
5. Chỉ tiếp tục task quản trị khi connection và các điều kiện tiên quyết đạt.

Nếu không có hành động khắc phục nào diễn ra, clear trạng thái chỉ khiến Ansible thử lại trên một host vốn vẫn không thể kết nối.

## 9. Kết hợp retries, delay và until cho lỗi tạm thời

Không phải mọi lỗi đều cần ignore. Một dịch vụ có thể cần vài giây để khởi động, endpoint health chưa phản hồi ngay, hoặc file lock tạm thời còn tồn tại. Khi lỗi **có khả năng tự hết trong một khoảng thời gian xác định**, dùng retry với `until`:

```yaml
- name: Cho doi endpoint san sang
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
  register: health_result
  retries: 10
  delay: 3
  until: health_result.status == 200
```

Ansible chạy lại task đến khi điều kiện `until` đúng hoặc hết số lần thử. Ví dụ này chạy trên managed node nơi task được thực thi; URL localhost là localhost của host đó, không mặc định là control node.

Các tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `retries` | Số lần thử tối đa |
| `delay` | Thời gian chờ giữa các lần thử |
| `until` | Điều kiện dừng retry khi biểu thức đúng |
| `register` | Giữ kết quả của lần thử gần nhất để điều kiện và task sau dùng |

Nếu hết retry mà điều kiện vẫn sai, task vẫn failed, trừ khi có một chính sách xử lý khác. Không dùng `ignore_errors` thay cho retry nếu lỗi thực chất là trạng thái tạm thời có thể đợi.

### 9.1. Retry không sửa lỗi vĩnh viễn

Retry phù hợp khi kỳ vọng dịch vụ sẽ sẵn sàng trong thời gian hữu hạn. Nó không giải quyết:
- Sai URL hoặc sai port.
- Firewall chặn vĩnh viễn.
- Credential sai.
- Service chưa được cài.
- Lỗi cấu hình khiến tiến trình không thể khởi động.

Đặt tổng thời gian retry có chủ đích. Ví dụ `10` lần thử, mỗi lần cách `3` giây, sẽ làm task có thể chờ khoảng vài chục giây, chưa tính thời gian thực thi từng lần. Tùy version và semantics của Ansible, lần chạy đầu cũng được tính vào số lần thử; xem output và tài liệu phiên bản đang sử dụng.

### 9.2. force_handlers là chính sách handler, không phải ignore lỗi

Nếu một task đã notify handler nhưng task sau đó trên cùng host thất bại, handler thường không chạy theo mặc định. Có thể cân nhắc `force_handlers: true`:

```yaml
- name: Apply configuration with explicit handler policy
  hosts: web
  force_handlers: true
  tasks:
    - name: Update configuration
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
      notify: Reload application

    - name: A later validation task may fail
      ansible.builtin.command:
        argv:
          - /usr/local/bin/app-validate-state

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

`force_handlers` quyết định handler đã được notify có được chạy sau task failed hay không; nó **không** bỏ qua lỗi task, không phục hồi file sai và không bảo đảm chạy được trên host unreachable. Chỉ bật khi hành động handler an toàn ngay cả trong trạng thái triển khai có lỗi. Nếu task validation phát hiện file cấu hình sai, phải thiết kế thứ tự validate trước khi thay thế hoặc có rollback phù hợp; không dùng force để reload một cấu hình chưa được xác nhận.

## 10. Quyết định phạm vi lỗi: tiếp tục host, dừng play hay dừng toàn bộ

Ngoài bỏ qua lỗi, Ansible có các cơ chế điều khiển phạm vi triển khai:

| Cơ chế | Tác động |
| --- | --- |
| `ignore_errors` | Bỏ qua task failed và tiếp tục trên host |
| `ignore_unreachable` | Tiếp tục luồng xử lý khi host unreachable theo phạm vi được đặt |
| `any_errors_fatal: true` | Một lỗi fatal có thể khiến play dừng trên các host theo chính sách Ansible |
| `max_fail_percentage` | Dừng play khi tỷ lệ host failed vượt ngưỡng cấu hình |
| `serial` | Chia host thành các batch để triển khai tuần tự/giới hạn |
| `meta: end_host` | Kết thúc play cho host hiện tại mà không xem toàn play là lỗi |
| `meta: end_play` | Kết thúc play hiện tại |
| `meta: clear_host_errors` | Xóa trạng thái failed/unreachable để host có thể tham gia play sau |

Ví dụ giới hạn rollout theo batch:

```yaml
- name: Rollout tung nhom nho
  hosts: web
  serial: 2
  max_fail_percentage: 25
  tasks:
    - name: Kiem tra dich vu
      ansible.builtin.debug:
        msg: "Check host before rollout."
```

`max_fail_percentage` tính trên batch đang chạy khi kết hợp với `serial`; cần đọc đúng cách tính để không vô tình cho phép quá nhiều host thất bại. Trong môi trường quan trọng, kết hợp rollout nhỏ, health check, dừng khi vượt ngưỡng và quy trình rollback.

Ví dụ kết thúc một host có chủ đích:

```yaml
- name: Bo qua host khong thuoc pham vi deploy
  ansible.builtin.meta: end_host
```

Dùng `end_host` khi host không đủ điều kiện và việc bỏ qua đã được quyết định rõ; nếu host bị sai cấu hình bắt buộc, có thể nên `assert` thất bại thay vì kết thúc âm thầm.

## 11. Lab tự chứa: kiểm tra ignore_errors và block/rescue/always

Ví dụ dưới đây chạy trên localhost, không cần SSH và không thay đổi dịch vụ. Nó dùng `/usr/bin/false` trên môi trường POSIX để tạo một task thất bại có kiểm soát.

Tạo `error-handling-lab.yml`:

```yaml
---
- name: Quan sat failed va rescue
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Bo qua mot task failed duoc chu dong tao
      ansible.builtin.command:
        argv:
          - /usr/bin/false
      ignore_errors: true
      register: ignored_result

    - name: Xac nhan task tiep theo chay
      ansible.builtin.debug:
        msg: "Ignore errors allowed the play to continue."

    - name: Thu block rescue
      block:
        - name: Tao task failed trong block
          ansible.builtin.command:
            argv:
              - /usr/bin/false

      rescue:
        - name: Ghi nhan da vao rescue
          ansible.builtin.debug:
            msg: "Rescue section was executed."

      always:
        - name: Ghi nhan always
          ansible.builtin.debug:
            msg: "Always section was executed."

    - name: Ket thuc lab
      ansible.builtin.debug:
        msg: "Lab completed."
```

Chạy:

```bash
ansible-playbook -i localhost, error-handling-lab.yml
```

Kết quả cần quan sát:
- Task đầu failed nhưng được ignore; task kế tiếp vẫn chạy.
- Task failed trong block làm Ansible chạy rescue.
- Sau rescue, phần always chạy.
- Play tiếp tục đến task kết thúc vì rescue đã xử lý luồng failure theo cách của Ansible.

`/usr/bin/false` là lệnh POSIX; nếu môi trường không có đường dẫn đó, thay bằng một chương trình trả exit code khác 0 phù hợp. Không dùng bài lab này như mẫu xử lý lỗi trong production nếu chưa thay phần mô phỏng bằng hành động phục hồi thật và validation.

## 12. Mô phỏng unreachable và cách tiếp cận an toàn

Lỗi unreachable cần một connection thực sự không thành công; không thể mô phỏng chính xác chỉ bằng một module local. Trong môi trường lab có inventory SSH, hãy dùng một host thử nghiệm được phép quản lý với địa chỉ hoặc port không hoạt động:

```ini
[unreachable_lab]
offline01 ansible_host=192.0.2.250 ansible_user=labuser ansible_port=2222
```

Địa chỉ này dành cho tài liệu, không trỏ tới máy thật. Không chạy ví dụ trên hệ thống production. Ví dụ play:

```yaml
---
- name: Quan sat ignore_unreachable
  hosts: unreachable_lab
  gather_facts: false

  tasks:
    - name: Thu ket noi
      ansible.builtin.ping:
      ignore_unreachable: true

    - name: Ghi nhan luong tiep tuc
      ansible.builtin.debug:
        msg: "Ansible continued task flow after unreachable."
```

Kết quả dự kiến: task ping báo unreachable; task debug có thể vẫn được xét trong luồng play nhờ tùy chọn bỏ qua. Nhưng task remote tiếp theo vẫn không thực hiện thành công khi host chưa thể kết nối.

Để thử phục hồi sau khi connection được sửa trong môi trường lab, tổ chức play tiếp theo có `meta: clear_host_errors` và ping lại như mục 8. Bài học cần ghi nhận rằng **reset trạng thái Ansible và khôi phục mạng/SSH là hai việc độc lập**.

## 13. Những lỗi thường gặp khi xử lý lỗi

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Dùng `ignore_errors` nhưng host vẫn bị loại vì SSH timeout | Lỗi là unreachable, không phải task failed thông thường | Dùng chính sách `ignore_unreachable` nếu cho phép, sau đó xử lý kết nối |
| Dùng `ignore_unreachable` nhưng task tiếp theo tiếp tục unreachable | Tùy chọn không sửa connection | Khôi phục DNS/network/SSH/credentials, thử kết nối lại |
| `rescue` không chạy sau SSH timeout | Unreachable không kích hoạt rescue như task failed | Xử lý ngoài host và dùng play sau để clear/retry |
| `always` không dọn được file trên host mất kết nối | Không thể chạy task remote khi host unreachable | Đặt cleanup ở nơi có thể truy cập hoặc xử lý sau khi phục hồi |
| Playbook báo thành công dù có task lỗi | `ignore_errors` hoặc `failed_when: false` che mất lỗi | Ghi nhận kết quả và kiểm tra lỗi được chấp nhận; fail nếu lỗi ngoài dự kiến |
| Handler không chạy sau một task notify rồi task sau failed | Host failed trước khi handler chạy | Đánh giá `force_handlers` và tính an toàn của reload |
| Retry mãi hoặc chờ quá lâu | `retries` lớn, delay không phù hợp, điều kiện until sai | Xác định thời hạn hữu hạn, health check chính xác |
| `failed_when` trong list không đúng ý OR | Các mục list được kết hợp bằng AND | Viết một biểu thức có `or` nếu cần |
| Rescue chạy nhưng triển khai vẫn sai | Rescue chỉ chạy task đã khai báo, không tự đảm bảo phục hồi nghiệp vụ | Kiểm tra kết quả rescue và dùng assert/health check |
| clear_host_errors nhưng host vẫn không vào được | Trạng thái Ansible đã reset nhưng network/auth chưa sửa | Kiểm tra kết nối thật và thông tin xác thực |
| Một host lỗi làm dừng rollout không mong muốn | any_errors_fatal/max_fail_percentage/serial hoặc strategy | Rà chính sách rollout và phạm vi dừng |
| Dùng end_host để che lỗi bắt buộc | Host bị bỏ qua nhưng dữ liệu chưa đạt yêu cầu | Dùng assert/fail nếu lỗi phải chặn triển khai |

Quy trình chẩn đoán có thứ tự:
1. Đọc trạng thái task: failed, unreachable, skipped hay changed.
2. Nếu failed, xem rc/stdout/stderr và điều kiện failed_when.
3. Nếu unreachable, kiểm tra connection plugin, DNS/IP, port, SSH/WinRM, key, user và become.
4. Chỉ chọn ignore nếu chính sách cho phép tiếp tục; nếu không, giữ lỗi để play dừng.
5. Nếu rescue, xác nhận hành động phục hồi thật sự thành công.
6. Trước khi cho host chạy lại, khôi phục kết nối, clear trạng thái nếu cần và kiểm tra lại.

## 14. Quy trình thiết kế error handling cho production

Một playbook vận hành hệ thống thật nên xác định chính sách cho từng nhóm lỗi:

- **Lỗi đầu vào bắt buộc:** Dùng `assert` để dừng sớm; không ignore.
- **Lỗi kiểm tra tùy chọn:** Dùng `register`, phân loại mã trả về và chỉ chấp nhận lỗi đã dự kiến.
- **Lỗi task có thể phục hồi:** Dùng `block/rescue/always`, sau rescue phải xác minh trạng thái.
- **Lỗi kết nối:** Dùng chiến lược retry hoặc `ignore_unreachable` chỉ trong phạm vi phù hợp; sau khi mạng được sửa, clear host errors và thử kết nối lại.
- **Lỗi triển khai theo batch:** Dùng `serial` và ngưỡng lỗi để giới hạn phạm vi ảnh hưởng.
- **Dịch vụ thay đổi cấu hình:** Chỉ notify handler khi task báo changed; validate file trước reload và xem xét force_handlers.
- **Bí mật và log:** Không in token/password trong debug hoặc output lỗi; dùng Vault, secret manager và `no_log` thích hợp.

Một checklist ngắn trước khi chạy:
1. Xác định những task nào là bắt buộc và những task nào có thể bỏ qua.
2. Xác định loại failure có thể gặp: task failed hay connection unreachable.
3. Chọn cơ chế tương ứng; tránh đặt ignore toàn play nếu chỉ một task là tùy chọn.
4. Ghi lại kết quả, không che giấu lỗi không được phép.
5. Kiểm thử trên localhost hoặc host lab; xác minh chính sách khi nhiều host cùng gặp lỗi.
6. Chạy `--syntax-check`, xem `--list-hosts` và dùng `--check --diff` khi module hỗ trợ trước thay đổi thật.
7. Đặt ngưỡng rollout/rollback và người chịu trách nhiệm xử lý host mất kết nối.

## 15. Câu hỏi tự kiểm tra

1. `ignore_errors` và `ignore_unreachable` xử lý hai trạng thái khác nhau nào?
2. Vì sao ignore task failed không có nghĩa Ansible sẽ tiếp tục được trên host SSH timeout?
3. Khi task trong block thất bại, Ansible thực hiện rescue và always theo trình tự nào?
4. Vì sao unreachable không được rescue như một task failed thông thường?
5. `meta: clear_host_errors` có sửa SSH hoặc firewall không?
6. Tại sao nên kiểm tra kết quả rescue thay vì chỉ in thông báo đã phục hồi?
7. Khi nào một lỗi kiểm tra file có thể được xem là kết quả hợp lệ thay vì failed?
8. Danh sách điều kiện `failed_when` kết hợp bằng AND hay OR?
9. Khi nào dùng retries/`until` tốt hơn ignore_errors?
10. `force_handlers` và `ignore_unreachable` giải quyết những vấn đề khác nhau như thế nào?
11. Vì sao ignore lỗi rộng có thể tạo ra một bản triển khai không đồng nhất giữa các host?
12. Khi triển khai production theo batch, `serial` và `max_fail_percentage` giúp giới hạn rủi ro ra sao?

**Tiêu chí hoàn thành:** Bạn phân loại đúng task failed và host unreachable, sử dụng ignore đúng phạm vi, có thể phục hồi lỗi task bằng block/rescue/always, biết cách kiểm tra lại host sau mất kết nối, và thiết kế quy tắc dừng/tiếp tục có kiểm soát.

## Tài liệu tham khảo

- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible — Special variables and meta tasks](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Retry task until condition](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html#retrying-a-task-until-a-condition-is-met)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

