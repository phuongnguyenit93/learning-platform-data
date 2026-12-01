# Đánh giá force_handlers và ảnh hưởng khi play gặp lỗi

## Mục tiêu bài học

Trong Ansible, handler thường dùng để reload hoặc restart dịch vụ sau khi một task thay đổi cấu hình. Cơ chế này tránh khởi động lại dịch vụ khi file không đổi. Tuy nhiên, handler mặc định chỉ chạy ở thời điểm flush thích hợp (thường cuối play), và một host đã rơi vào trạng thái failed có thể không chạy những handler đang chờ. Điều này tạo ra tình huống: file cấu hình đã thay đổi nhưng dịch vụ vẫn chạy với cấu hình cũ.

Tùy chọn **`force_handlers`** thay đổi cách Ansible xử lý hàng đợi handler khi task trên host gặp lỗi. Khi bật, Ansible cố gắng chạy các handler đã được notify ngay cả khi host đã bị đánh dấu failed do một task khác. Đây là công cụ hữu ích khi cần hoàn tất reload/restart sau một thay đổi thành công; đồng thời nó có thể khiến hệ thống tiếp tục thực hiện hành động dù play vừa phát hiện sự cố.

Sau bài học, bạn có thể:

- Mô tả vòng đời handler: notify, queue, chạy một lần theo host và thời điểm flush.
- Phân biệt hành vi mặc định với `force_handlers: true`, cấu hình mặc định và tùy chọn CLI.
- Xác định trường hợp handler vẫn không thể chạy, đặc biệt khi host unreachable hoặc chính handler thất bại.
- Phân tích ảnh hưởng của `ignore_errors`, `rescue`, `any_errors_fatal`, `max_fail_percentage`, `serial` và `meta: flush_handlers`.
- Thiết kế playbook có validate, handler, health check và phương án khôi phục.

## 1. Handler hoạt động như thế nào?

Handler là một task đặc biệt được kích hoạt bằng từ khóa `notify`. Nó không chạy chỉ vì xuất hiện trong phần handlers; nó được đưa vào hàng đợi khi một task báo trạng thái **changed** và notify tên handler tương ứng.

Ví dụ:

```yaml
---
- name: Cập nhật cấu hình ứng dụng
  hosts: app
  become: true

  tasks:
    - name: Đưa cấu hình mới lên máy
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0640"
      notify: Reload example app

  handlers:
    - name: Reload example app
      ansible.builtin.service:
        name: example-app
        state: reloaded
```

Luồng xử lý:

```text
Task template chạy trên host
        |
        | File thực sự thay đổi?
        +----------------------+
        | Có                  | Không
        v                     v
notify handler          không notify
        |
        v
handler vào hàng đợi theo host
        |
        | tới thời điểm flush
        v
Ansible chạy handler đã được notify
```

Các quy tắc cần nhớ:

- Handler chỉ được notify khi task báo **changed**. Nếu template có nội dung giống file đích và module trả `ok`, nó không được notify từ lần chạy đó.
- Handler được gom theo host. Cùng một handler được notify nhiều lần trong play thường chỉ chạy một lần ở lần flush tương ứng.
- Handler chạy theo thứ tự khai báo trong phần handlers, không theo thứ tự task notify chúng.
- Handler thường chạy cuối play; có thể gọi hàng đợi hiện tại bằng `ansible.builtin.meta: flush_handlers`.
- Với `listen`, nhiều handler có thể lắng nghe chung một topic; chúng vẫn tuân theo cơ chế hàng đợi và thứ tự handler.

Handler tránh reload dư thừa, nhưng tạo khoảng thời gian giữa lúc file được thay thế và lúc dịch vụ nhận cấu hình mới. Nếu một task khác thất bại trong khoảng thời gian này, cần hiểu hành vi mặc định và `force_handlers`.

## 2. Hành vi mặc định khi một host gặp lỗi

Mặc định, nếu một task thất bại và lỗi không được xử lý, host thường chuyển sang trạng thái failed. Các handler đang chờ trên host đó thường bị bỏ qua. Các host khác vẫn có thể tiếp tục tùy chiến lược và chính sách dừng lỗi.

Ví dụ:

```yaml
---
- name: Quan sát handler bị bỏ qua khi host failed
  hosts: app
  gather_facts: false

  tasks:
    - name: Thay đổi file cấu hình giả lập
      ansible.builtin.copy:
        content: "mode=updated\n"
        dest: /tmp/handler-lab.conf
        mode: "0600"
      notify: Restart lab service

    - name: Mô phỏng lỗi sau notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Restart lab service
      ansible.builtin.debug:
        msg: "Handler được gọi để mô phỏng reload"
```

Giải thích:

1. Nếu `copy` thực sự tạo hoặc thay đổi file, handler được notify.
2. Task `command: /usr/bin/false` trả mã thoát khác 0, khiến host failed nếu lỗi không được xử lý.
3. Khi tới thời điểm chạy handler, handler đang chờ trên host failed bị bỏ qua theo hành vi mặc định.
4. Trong thực tế, file có thể đã thay đổi nhưng service chưa reload, làm trạng thái file và runtime không nhất quán.

Không chạy ví dụ cố tình thất bại này trên host sản xuất. Có thể chuyển play sang localhost, kết nối local và dùng file lab để quan sát an toàn.

## 3. Bật force_handlers

Có ba cách cấu hình phổ biến.

### Cấp play

```yaml
---
- name: Buộc xử lý handler đã notify trong play này
  hosts: app
  force_handlers: true
  gather_facts: false

  tasks:
    - name: Thay đổi file cấu hình
      ansible.builtin.copy:
        content: "mode=updated\n"
        dest: /tmp/handler-lab.conf
        mode: "0600"
      notify: Restart lab service

    - name: Mô phỏng lỗi sau notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Restart lab service
      ansible.builtin.debug:
        msg: "Handler được thực hiện dù host đã failed"
```

`force_handlers: true` áp dụng cho play này. Khi Ansible tới thời điểm flush, nó cố chạy các handler đã notify dù host đã failed do một task khác.

### Cấu hình mặc định trong ansible.cfg

```ini
[defaults]
force_handlers = True
```

Cấu hình này có phạm vi rộng hơn: các play dùng file cấu hình đó có thể chịu tác động. Chỉ bật toàn cục nếu nhóm đã hiểu hậu quả và muốn chính sách nhất quán.

### Tùy chọn dòng lệnh

Có thể bật trong một lượt chạy:

```bash
ansible-playbook -i inventory.ini site.yml --force-handlers
```

Tùy chọn CLI hữu ích khi thử một playbook mà không sửa file cấu hình. Khi vận hành, hãy ghi nhận force handler được bật từ play, cấu hình hay dòng lệnh; đừng phụ thuộc cấu hình trên máy cá nhân mà pipeline CI không có.

### So sánh hành vi

| Tình huống | Mặc định | Khi `force_handlers` bật |
| --- | --- | --- |
| Task đã notify, không có task lỗi | Handler chạy ở thời điểm flush | Hành vi tương tự |
| Task đã notify, task sau trên cùng host thất bại | Handler có thể bị bỏ qua | Ansible cố chạy handler đã notify |
| Task không notify vì không changed | Không có handler trong hàng đợi | Vẫn không có handler để ép chạy |
| Host unreachable | Không thể chạy handler | Vẫn không thể chạy handler trên host unreachable |
| Chính handler thất bại | Handler báo lỗi | Vẫn là lỗi; force không làm handler thành công |
| Task thay đổi cấu hình thất bại trước khi ghi | Không có notification thành công | Không có handler để ép chạy |

**Force không có nghĩa là bỏ qua mọi lỗi.** Nó tác động tới việc có bỏ qua handler đã notify vì host failed hay không. Nó không sửa lỗi kết nối, không tạo notification chưa từng tồn tại và không làm một handler lỗi trở nên thành công.

## 4. Các ngoại lệ quan trọng

### Host unreachable

Khi connection plugin không thể liên lạc với host, Ansible không có đường thực thi task trên host đó. `force_handlers` không biến một host mất kết nối thành host có thể chạy lệnh. Dù handler đã được notify trước đó, Ansible cũng không thể thực thi handler khi host vẫn unreachable.

Ví dụ, file đã được cập nhật nhưng ngay sau đó SSH mất kết nối. Handler restart không thể chạy từ controller. Cần khôi phục kết nối, xác minh trạng thái máy và thiết kế bước chạy lại/khôi phục phù hợp. Không báo rằng force đã bảo đảm reload.

### Handler thất bại

Nếu handler được chạy nhưng lệnh reload/restart trả lỗi, host vẫn có trạng thái lỗi và Ansible báo handler task thất bại. `force_handlers` không bỏ qua lỗi trong chính handler.

```yaml
handlers:
  - name: Reload service
    ansible.builtin.service:
      name: example-app
      state: reloaded
```

Nếu service không tồn tại, cấu hình không hợp lệ hoặc quyền nâng cấp không đủ, handler thất bại như task thông thường. Hãy chẩn đoán nguyên nhân và thực hiện quy trình khôi phục. Không thêm `ignore_errors: true` cho handler chỉ để play recap trông thành công.

## 5. Thực hành localhost: so sánh mặc định và force_handlers

Bài lab sử dụng file trong thư mục project và handler `debug`; không cần SSH hoặc restart dịch vụ thật. Tạo `handler-default.yml`:

```yaml
---
- name: Mô phỏng handler mặc định khi host thất bại
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  force_handlers: false

  tasks:
    - name: Tạo hoặc cập nhật file lab
      ansible.builtin.copy:
        content: "version=2\n"
        dest: "{{ playbook_dir }}/handler-lab.conf"
        mode: "0600"
      notify: Report handler execution

    - name: Mô phỏng lỗi sau notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Report handler execution
      ansible.builtin.debug:
        msg: "Handler đã chạy"
```

Tạo `handler-force.yml` với cùng nội dung nhưng đặt `force_handlers: true`:

```yaml
---
- name: Mô phỏng handler khi force_handlers được bật
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  force_handlers: true

  tasks:
    - name: Tạo hoặc cập nhật file lab
      ansible.builtin.copy:
        content: "version=2\n"
        dest: "{{ playbook_dir }}/handler-lab.conf"
        mode: "0600"
      notify: Report handler execution

    - name: Mô phỏng lỗi sau notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Report handler execution
      ansible.builtin.debug:
        msg: "Handler đã chạy nhờ force_handlers"
```

Chạy từng file trên hệ Linux/macOS/WSL có `/usr/bin/false`:

```bash
ansible-playbook handler-default.yml --syntax-check
ansible-playbook handler-default.yml

ansible-playbook handler-force.yml --syntax-check
ansible-playbook handler-force.yml
```

Kết quả dự kiến khi file lab thực sự được tạo/cập nhật:

- Với `handler-default.yml`, task copy báo changed, notify handler; task `false` làm host failed; handler thường bị bỏ qua.
- Với `handler-force.yml`, task copy báo changed và notify handler; task `false` vẫn làm host failed, nhưng handler debug được gọi khi flush hàng đợi.
- Cả hai lượt chạy vẫn có thể kết thúc failed do task mô phỏng lỗi. Handler chạy không xóa lỗi trước đó và không biến play thành thành công.

**Lưu ý khi chạy lại:** nếu file đã chứa đúng `version=2`, copy có thể trả `ok` thay vì `changed`, do đó không notify handler. Hãy xóa file lab trước lần chạy thử mới hoặc đổi version để đảm bảo notification phát sinh.

Nếu hệ điều hành không có `/usr/bin/false`, thay bằng lệnh trả mã thoát khác 0 phù hợp. Chỉ dùng dữ liệu lab, không thay lệnh mô phỏng bằng thao tác phá hủy hay gây lỗi trên host thật.

## 6. Ảnh hưởng của ignore_errors, rescue và failed state

Không phải mọi task báo lỗi đều dẫn tới trạng thái host failed theo cùng cách. Cách xử lý lỗi quyết định Ansible có tiếp tục và handler được chạy như thế nào.

### ignore_errors

Với `ignore_errors: true`, task thất bại được bỏ qua; host không bị loại khỏi luồng chạy chỉ vì lỗi đó. Các handler đã notify có thể vẫn chạy theo hành vi bình thường.

```yaml
- name: Lỗi được bỏ qua có chủ đích trong lab
  ansible.builtin.command: /usr/bin/false
  ignore_errors: true
```

Đây không phải cách xử lý phù hợp cho lỗi triển khai quan trọng. Chỉ dùng khi lỗi đã được dự kiến và có bước kiểm tra tiếp theo. Bỏ qua lỗi validate hoặc reload có thể để hệ thống ở trạng thái không nhất quán.

### block/rescue

Nếu task trong `block` thất bại và phần `rescue` chạy thành công, Ansible coi lỗi đã được xử lý để tiếp tục luồng play. Điều này khác với ép handler chạy trên host vẫn failed.

```yaml
- name: Thay đổi cấu hình có nhánh xử lý lỗi
  block:
    - name: Kiểm tra cấu hình trước
      ansible.builtin.command: /usr/local/bin/check-app-config
      changed_when: false

    - name: Công việc tiếp theo
      ansible.builtin.debug:
        msg: "Candidate đã qua kiểm tra"
  rescue:
    - name: Ghi nhận lỗi để điều tra
      ansible.builtin.debug:
        msg: "Kiểm tra thất bại, cần dừng và khôi phục"
```

Ví dụ chỉ minh họa cấu trúc; task debug không tự khôi phục file. Trong triển khai thật, rescue cần hành động cụ thể đã kiểm thử và không được che giấu trạng thái nguy hiểm.

Nếu handler đã được notify trước block và rescue khôi phục cấu hình cũ, hãy đánh giá có nên reload cấu hình cũ hay không. Handler đang chờ có thể nạp cấu hình mới không mong muốn nếu không được thiết kế lại. Force handlers không thay thế trình tự rollback.

## 7. Thời điểm chạy handler và meta: flush_handlers

Handler thường chạy ở cuối play. Nếu cần reload dịch vụ ngay sau một nhóm task, có thể gọi:

```yaml
- name: Chạy ngay các handler đã notify
  ansible.builtin.meta: flush_handlers
```

Ví dụ:

```yaml
tasks:
  - name: Đưa file cấu hình lên máy
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example/app.conf
    notify: Reload example app

  - name: Flush handler đang chờ
    ansible.builtin.meta: flush_handlers

  - name: Kiểm tra dịch vụ sau reload
    ansible.builtin.service_facts:
```

Khi `flush_handlers` được gọi, các handler đang chờ ở thời điểm đó chạy. Handler được notify sau lần flush sẽ chờ tới lần flush tiếp theo hoặc cuối play.

`flush_handlers` không tự bật `force_handlers`. Nếu host đã failed trước khi flush, quy tắc handler mặc định vẫn cần được xem xét. Nếu cần force, hãy cấu hình ở play hoặc lượt chạy phù hợp.

Thứ tự là một phần của thiết kế. Nếu task sau reload có thể làm play fail, flush trước task đó giúp áp dụng cấu hình sớm hơn. Nhưng nếu health check sau reload thất bại, play vẫn báo lỗi; handler không tự hoàn tác reload.

## 8. Ảnh hưởng với serial, any_errors_fatal và max_fail_percentage

Trong play nhiều host, `force_handlers` áp dụng cho handler đã notify trên những host tương ứng. Các chiến lược điều phối lỗi quyết định play còn tiếp tục tới đâu.

### serial

`serial` chia danh sách host thành từng batch. Ví dụ `serial: 2` với cụm 10 host sẽ xử lý từng nhóm 2 host. Handler được xử lý ở cuối batch theo luồng thực thi của play trước khi chuyển batch tiếp theo.

```yaml
---
- name: Triển khai theo từng lô
  hosts: web
  serial: 2
  force_handlers: true
  become: true

  tasks:
    - name: Cập nhật cấu hình
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

    - name: Kiểm tra bước tiền triển khai
      ansible.builtin.command: /usr/local/bin/check-deployment-prerequisites
      changed_when: false

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Nếu host trong batch fail sau khi đã notify, force có thể cố chạy handler trên host đó nếu host vẫn truy cập được. Các host khác/batch sau chịu ảnh hưởng của chiến lược và chính sách dừng lỗi. Không suy rằng một lỗi luôn dừng ngay toàn bộ inventory: mặc định Ansible thường tiếp tục trên host còn lại trừ khi có cấu hình khác.

### any_errors_fatal

`any_errors_fatal: true` khiến lỗi chưa được xử lý trên một host có thể dừng play cho tất cả host đang thực hiện sau khi hoàn tất task gây lỗi trong batch/chiến lược tương ứng.

Nó kiểm soát phạm vi dừng play, không thay thế `force_handlers`. Khi phối hợp cả hai, cần hiểu Ansible vẫn có thể chạy handler đã notify trên host có thể truy cập theo force policy, trong khi các host khác không tiếp tục task sau đó.

### max_fail_percentage

`max_fail_percentage` đặt ngưỡng phần trăm host thất bại trong một batch trước khi Ansible dừng play. Giá trị tính theo batch và chiến lược thực thi; phải kiểm thử với số host thực tế. Nó không tự quyết định handler nào chạy.

### Bảng phân biệt

| Cơ chế | Kiểm soát điều gì? | Không làm gì? |
| --- | --- | --- |
| `force_handlers` | Có cố chạy handler đã notify khi host failed không | Không khôi phục host unreachable; không bỏ qua lỗi handler |
| `serial` | Chia host thành từng batch | Không rollback batch trước |
| `any_errors_fatal` | Dừng play trên diện rộng khi có lỗi chưa xử lý | Không tự chọn handler cần chạy |
| `max_fail_percentage` | Ngưỡng host lỗi trước khi dừng theo batch | Không giới hạn worker và không thay thế health check |
| `--forks` | Mức song song worker | Không xác định batch rollout |
| `throttle` | Giới hạn số host đồng thời của một task | Không thay thế handler hoặc rollback |

## 9. Dùng listen và nhiều handler

Một task có thể notify theo topic `listen`:

```yaml
tasks:
  - name: Triển khai file cấu hình
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example/app.conf
    notify: Apply application configuration

handlers:
  - name: Reload web service
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: Apply application configuration

  - name: Restart worker service
    ansible.builtin.service:
      name: order-worker
      state: restarted
    listen: Apply application configuration
```

Một notification tới topic có thể xếp cả hai handler vào hàng đợi trên host. Nếu host sau đó failed và force được bật, Ansible cố chạy các handler đã notify theo quy tắc handler. Có thể có nhiều hành động reload/restart dù task khác vừa lỗi.

Không tạo topic quá rộng nếu các dịch vụ có dependency hoặc thứ tự khởi động khác nhau. Chỉ notify handler thật sự cần thiết. Nếu một handler thất bại, các handler tiếp theo và play có thể chịu ảnh hưởng; không giả định force sẽ chạy hết mọi tác vụ bất kể handler trước lỗi.

## 10. Thiết kế playbook an toàn khi bật force_handlers

Bật force handler hữu ích khi reload là bước bắt buộc để runtime khớp file mới. Nhưng nếu play gặp lỗi liên quan an toàn hoặc dữ liệu, ép reload có thể làm hệ thống nạp cấu hình không mong muốn.

Nguyên tắc:

- **Validate trước thay thế:** dùng `template.validate` hoặc công cụ kiểm tra dịch vụ để từ chối file sai.
- **Notify đúng sự kiện:** chỉ notify khi task thực sự thay đổi cấu hình.
- **Health check sau reload:** service active chưa bảo đảm ứng dụng khỏe.
- **Backup và rollback:** backup file cũ, xây dựng và thử nghiệm bước phục hồi; handler không phải rollback.
- **Giới hạn rollout:** dùng `serial` và canary trước khi mở rộng toàn cụm.
- **Phân loại lỗi:** lỗi telemetry khác lỗi validate hoặc kiểm tra an toàn; cân nhắc có nên force sau mỗi loại lỗi.
- **Bảo vệ secret:** không để token/mật khẩu xuất hiện trong output handler hoặc log.

Khung ví dụ:

```yaml
---
- name: Triển khai cấu hình web có kiểm soát
  hosts: web
  serial: 1
  force_handlers: true
  become: true

  tasks:
    - name: Cập nhật cấu hình đã validate
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

    - name: Flush handler trước health check
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra web endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
      register: health_result
      retries: 5
      delay: 2
      until: health_result.status == 200

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Đây là khung minh họa; thay validator, service và endpoint theo hệ thống. Nếu health check thất bại sau handler, host vẫn failed nhưng reload đã diễn ra. Cần dừng rollout, xem log/backup và chạy quy trình rollback có kiểm soát.

## 11. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| File đã đổi nhưng service chưa reload | Host failed sau notification, force chưa bật | Xem task template có changed, notification và trạng thái host |
| Bật force nhưng handler không chạy | Host unreachable hoặc chưa có notification | Kiểm tra kết nối và result task notify |
| Handler chạy dù task khác thất bại | Force bật trong play/config/CLI | Xem cấu hình thực tế; đánh giá handler có an toàn sau lỗi đó không |
| Play vẫn failed dù handler chạy | Lỗi task trước vẫn được ghi nhận | Đọc play recap và lỗi đầu tiên |
| Handler báo FAILED | Lệnh reload/service/quyền/validator sai | Chẩn đoán riêng handler, service log và cấu hình |
| Nhiều handler chạy cho một notification | Nhiều handler listen chung topic | Kiểm tra danh sách handler và thứ tự khai báo |
| Handler chạy sớm | Có `meta: flush_handlers` | Tìm vị trí flush và notifications trước đó |
| Host unreachable không thể force | Không có kết nối để thực thi lệnh | Khôi phục mạng/SSH rồi xác minh lại |
| Handler không được gọi khi file không đổi | Module trả ok thay vì changed | Đây là idempotence bình thường; kiểm tra nội dung file |
| Batch tiếp tục/dừng ngoài dự kiến | `serial`, `any_errors_fatal`, `max_fail_percentage` | Kiểm tra số host/batch và chính sách dừng |
| Rescue thành công nhưng mong force chạy | Lỗi đã được xử lý, trạng thái host khác giả định | Xem flow block/rescue và notification |
| Force reload cấu hình sau lỗi không liên quan | Handler đã notify trước lỗi khác | Phân loại lỗi, validate, cân nhắc rollback và thời điểm flush |

Chuỗi chẩn đoán:

```text
1. Task thay đổi có báo changed không?
2. Task đó có notify đúng tên/topic handler không?
3. Handler có nằm trong hàng đợi của host đó không?
4. Host failed hoặc unreachable trước thời điểm flush chưa?
5. force_handlers có được bật trong play/config/CLI không?
6. Handler có được thực thi và bản thân nó có failed không?
7. Service và endpoint có khỏe sau reload không?
```

Không kết luận handler không chạy do force sai trước khi kiểm tra notification và kết nối. Nếu handler chạy nhưng ứng dụng không khỏe, lỗi có thể ở cấu hình runtime hoặc dependency chứ không phải cơ chế handler.

## 12. Bài thực hành tự kiểm tra

Thực hiện trong localhost/lab, không restart service thật:

1. Chạy `handler-default.yml` và `handler-force.yml`. Ghi nhận task changed, task failed, handler có được gọi hay không và vì sao play vẫn failed.
2. Xóa `handler-lab.conf` trước mỗi lần chạy để task copy tạo notification. Sau đó chạy lại khi file không đổi và giải thích vì sao handler không được notify.
3. Tắt `force_handlers: true`, bật tùy chọn `--force-handlers` trên CLI. So sánh hành vi.
4. Thay task mô phỏng lỗi bằng task có `ignore_errors: true`; giải thích trạng thái host và hàng đợi handler.
5. Tạo play có `block/rescue` sau task notify. So sánh lỗi được rescue thành công và lỗi chưa được xử lý.
6. Đặt `meta: flush_handlers` ngay sau task notify, rồi đặt task lỗi sau đó. So sánh với handler chạy ở cuối play.
7. Tạo hai handler cùng `listen` một topic, bật force, rồi thêm task lỗi. Liệt kê các hành động có thể xảy ra và rủi ro khi handler thất bại.
8. Giải thích vì sao host unreachable không thể được force handler chạy và cần làm gì khi host quay lại.
9. Với cụm web 6 máy, so sánh `serial: 1` và `serial: 3` khi kết hợp force, any_errors_fatal và health check; nêu điều kiện dừng rollout.
10. Thiết kế playbook thực tế có template validation, backup, notify reload, flush, health check và rollback.

**Tiêu chí hoàn thành:** bạn dự đoán được handler nào chạy sau mỗi loại lỗi, giải thích giới hạn của force_handlers, phân biệt lỗi task với lỗi handler/unreachable và thiết kế được quy trình có kiểm tra cấu hình, giới hạn rollout cùng phương án phục hồi.

## Tài liệu tham khảo

- [Ansible — Handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_handlers.html): notification, hàng đợi handler, listen, flush và force_handlers.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): failed/unreachable, ignore_errors, rescue và any_errors_fatal.
- [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): serial, forks và throttle.
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/meta_module.html): flush_handlers và điều khiển play.
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/ansible/latest/cli/ansible-playbook.html): tùy chọn --force-handlers và điều khiển lượt chạy.
