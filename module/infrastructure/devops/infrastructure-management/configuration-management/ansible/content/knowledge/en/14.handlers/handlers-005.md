# Kiểm soát thứ tự handler và tránh trùng tên giữa các role trong Ansible

Trong Ansible, nhiều task có thể cập nhật các tệp cấu hình liên quan tới cùng một dịch vụ. Nếu mỗi task đều restart dịch vụ ngay sau khi ghi tệp, playbook có thể tạo nhiều lần gián đoạn hoặc restart khi những tệp liên quan chưa được cập nhật đầy đủ. **Handler** giải quyết tình huống này: task gửi thông báo khi báo trạng thái `changed`, còn handler được chạy tại điểm xử lý handler của play.

Khi playbook có nhiều role, handlers không nằm kín trong namespace riêng của từng role. Ansible đưa chúng vào **phạm vi handler chung của play**. Vì vậy, tên handler trùng nhau có thể khiến một handler che khuất handler khác; thứ tự nạp role và thứ tự định nghĩa handler quyết định handler nào được chọn. Bài này tập trung vào cách kiểm soát thứ tự và đặt tên để một thay đổi cấu hình kích hoạt đúng hành động, đúng số lần và đúng thời điểm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích thời điểm handler được thực thi và vì sao nhiều lần notify thường chỉ tạo một lần chạy trong cùng một lượt flush.
- Phân biệt thứ tự **notify** với thứ tự **định nghĩa handler**.
- Mô tả thứ tự nạp handler từ `roles:`, phần `handlers:`, `import_role` và `include_role`.
- Nhận diện xung đột tên handler giữa các role và hiểu quy tắc handler được nạp sau che khuất handler trước.
- Thiết kế tên handler duy nhất, dùng `listen` topic để tách bên phát thông báo khỏi hành động cụ thể.
- Sử dụng `meta: flush_handlers` khi cần chạy handler sớm và hiểu tác động của lỗi task.
- Kiểm tra luồng notify/handler bằng playbook lab trên localhost.

## 1. Handler hoạt động theo cơ chế notify

Handler là task đặc biệt được gọi thông qua thông báo. Một task thường dùng từ khóa `notify` để báo cho handler khi task **thực sự báo changed**:

```yaml
---
- name: Cap nhat cau hinh web
  hosts: web
  become: true
  tasks:
    - name: Tao cau hinh nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      notify: Restart nginx service

  handlers:
    - name: Restart nginx service
      ansible.builtin.service:
        name: nginx
        state: restarted
```

Nếu template không thay đổi nội dung đích, task thường báo `ok` và không gửi notify. Khi tệp thay đổi, task báo `changed`, thông báo được đưa vào hàng đợi và handler chạy ở điểm xử lý handler của play. Cách này giúp tránh restart không cần thiết.

```text
Task cập nhật cấu hình
       |
       | changed?
       +---- Không ----> Không notify handler
       |
       +---- Có -------> Đưa handler vào hàng đợi
                              |
                              v
                   Đến điểm flush handler
                              |
                              v
                       Handler được chạy
```

**Handler không phải task chạy ngay sau task đã notify.** Theo mặc định, Ansible thực thi handlers theo các điểm flush trong play. Điều này cho phép nhiều task cập nhật các tệp khác nhau rồi mới restart dịch vụ một lần.

## 2. Thứ tự thực thi handler

### 2.1. Handler chạy theo thứ tự định nghĩa, không theo thứ tự notify

Giả sử một task thông báo hai handler:

```yaml
tasks:
  - name: Cap nhat hai nhom cau hinh
    ansible.builtin.debug:
      msg: "Gia lap thay doi cau hinh"
    changed_when: true
    notify:
      - Restart database service
      - Reload web service

handlers:
  - name: Reload web service
    ansible.builtin.debug:
      msg: "Handler 1: reload web"

  - name: Restart database service
    ansible.builtin.debug:
      msg: "Handler 2: restart database"
```

Khi handler được flush, thứ tự thực thi là **Reload web service trước, Restart database service sau**, vì handler được định nghĩa theo thứ tự đó trong danh sách `handlers`. Danh sách ở `notify` chỉ xác định handler/topic nào được đánh dấu để chạy; nó không sắp xếp lại danh sách handler.

Điều này quan trọng khi có phụ thuộc vận hành. Nếu một handler cần chạy trước handler khác, hãy tổ chức danh sách handler theo thứ tự mong muốn hoặc thiết kế một handler điều phối rõ ràng. Không cố điều khiển thứ tự bằng cách đổi thứ tự tên trong `notify`.

### 2.2. Nhiều notify tới cùng handler thường chỉ chạy một lần

```yaml
tasks:
  - name: Cap nhat file cau hinh ung dung
    ansible.builtin.debug:
      msg: "Gia lap thay doi file app"
    changed_when: true
    notify: Restart app service

  - name: Cap nhat file cau hinh proxy
    ansible.builtin.debug:
      msg: "Gia lap thay doi file proxy"
    changed_when: true
    notify: Restart app service

handlers:
  - name: Restart app service
    ansible.builtin.debug:
      msg: "Restart app mot lan"
```

Hai task có thể cùng notify một handler. Ansible gộp thông báo trùng trong hàng đợi của một đợt flush, nên handler chỉ chạy một lần thay vì restart hai lần. Đây là một trong các lợi ích chính của handler.

Sau khi handler đã chạy, nếu task phía sau tiếp tục thay đổi và notify lại, handler có thể được chạy lại ở lần flush tiếp theo. Không nên hiểu quy tắc gộp là "một handler chỉ chạy tối đa một lần trong toàn bộ play".

### 2.3. Các điểm flush tự động trong play

Ansible xử lý handlers sau những phần chính của một play theo thứ tự:

1. Sau `pre_tasks`: chạy các handler được notify từ phần chuẩn bị.
2. Sau phần `roles` và `tasks`: chạy các handler được notify từ roles/tasks.
3. Sau `post_tasks`: chạy các handler được notify từ phần hậu xử lý.

```text
pre_tasks
   |
   +--> flush handlers được notify
   |
roles:
   |
tasks:
   |
   +--> flush handlers được notify
   |
post_tasks:
   |
   +--> flush handlers được notify
   |
Kết thúc play
```

Nếu phần `roles:` trong play notify handler, handler thường được xử lý tại điểm flush sau phần `tasks:`, không phải ngay sau từng role. Các quy tắc liên quan đến role dependencies, tags, import/include được Ansible xử lý theo thứ tự thực thi role của play.

### 2.4. Chạy sớm với `meta: flush_handlers`

Trong một số quy trình, task tiếp theo cần dịch vụ đã được reload/restart sau khi cấu hình cập nhật. Khi đó, dùng:

```yaml
tasks:
  - name: Cap nhat cau hinh
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example/app.conf
    notify: Reload example app

  - name: Chay cac handler da notify ngay bay gio
    ansible.builtin.meta: flush_handlers

  - name: Kiem tra endpoint sau reload
    ansible.builtin.uri:
      url: http://127.0.0.1:8080/health
      status_code: 200
      return_content: true
```

`meta: flush_handlers` chạy các handler đang chờ tại thời điểm đó. Sau khi flush, một task khác có thể notify lại cùng handler và handler sẽ được chạy ở đợt tiếp theo.

Không nên chèn `flush_handlers` sau mọi task. Chỉ dùng khi có ranh giới phụ thuộc rõ ràng, ví dụ phải reload cấu hình trước khi kiểm tra endpoint hoặc trước khi tiếp tục một bước triển khai.

## 3. Handler có phạm vi chung trong một play

Đây là điểm quan trọng khi tổ chức nhiều role:

**Tên handler không được cô lập trong namespace riêng của từng role.** Handlers từ role, phần `handlers:` của play và các role được import/include đều được đưa vào phạm vi handler của play theo thứ tự nạp.

Vì vậy, hai role cùng khai báo:

```yaml
handlers:
  - name: Restart service
    ansible.builtin.service:
      name: service-a
      state: restarted
```

có nguy cơ xung đột nếu một role khác cũng có handler tên `Restart service`. Khi trùng tên, **handler được nạp sau cùng sẽ che khuất handler cùng tên được nạp trước**. Một task notify bằng tên đó có thể gọi handler không phải role mà tác giả task dự định.

### 3.1. Vì sao trùng tên dễ gây lỗi?

Giả sử play dùng hai role:

```yaml
- name: Cau hinh may ung dung
  hosts: app
  roles:
    - role: vendor.frontend
    - role: company.backend
  tasks:
    - name: Cap nhat cau hinh
      ansible.builtin.debug:
        msg: "File da thay doi"
      changed_when: true
      notify: Restart service
```

`vendor.frontend` khai báo handler `Restart service` cho Nginx; `company.backend` cũng khai báo handler `Restart service` cho ứng dụng Java. Vì handler của hai role cùng nằm trong scope play, handler nạp sau có thể ghi đè handler nạp trước. Task không thể diễn đạt rõ nó muốn restart Nginx hay Java bằng một tên chung mơ hồ.

Kết quả nguy hiểm không nhất thiết là play báo lỗi. Play có thể chạy thành công nhưng **thực hiện nhầm thao tác**. Đây là lý do cần đặt tên handler duy nhất ngay từ đầu.

### 3.2. Thứ tự nạp handler vào play

Theo tài liệu Ansible hiện hành, các handler được thêm vào scope chung theo thứ tự:

1. Handlers từ các role khai báo trong `roles:` của play.
2. Handlers trong phần `handlers:` trực tiếp của play.
3. Handlers từ role được nạp tĩnh qua task `import_role`.
4. Handlers từ role được nạp động qua task `include_role`; chúng chỉ có mặt ở runtime sau khi task include được thực thi.

Với tên trùng, handler nạp sau trong thứ tự trên là handler có thể được notify và thực thi. Với `include_role`, cần chú ý thời điểm include đã chạy: trước đó handler của role được include động có thể chưa tồn tại trong play.

```text
Play bắt đầu
    |
    v
Handlers từ roles:
    |
    v
Handlers của play
    |
    v
Handlers từ import_role (tĩnh)
    |
    v
Task include_role chạy?
    |
    +---- Có ----> Nạp handlers của role động vào scope
    |
    v
Các task notify handler
    |
    v
Handler trùng tên: mục được nạp sau có thể che mục trước
```

Không nên dựa vào thứ tự nạp này như một kỹ thuật điều phối role. Hãy tránh tên trùng để playbook không phụ thuộc vào một chi tiết nạp nội bộ khó nhận ra khi thêm role mới.

### 3.3. Notify handler trong role bằng tên có định danh

Nếu có lý do phải gọi handler của một role cụ thể và tên của nó có khả năng xung đột, Ansible hỗ trợ dạng:

```yaml
- name: Thong bao handler cua role frontend
  ansible.builtin.debug:
    msg: "Frontend config changed"
  changed_when: true
  notify: "vendor.frontend : Restart service"
```

Cấu trúc là `role_name : handler_name`. Thay `vendor.frontend` bằng tên role thực tế trong playbook. Đây là cách tham chiếu rõ hơn khi cần gọi handler từ role; **đặt tên handler duy nhất vẫn là lựa chọn tốt nhất** để giảm phụ thuộc chéo giữa role.

## 4. Đặt tên handler duy nhất và dễ hiểu

Tên handler nên mô tả cả **hành động** và **thành phần sở hữu**.

| Tên dễ xung đột | Tên nên dùng |
| --- | --- |
| `Restart service` | `frontend : Restart nginx` |
| `Reload config` | `backend_api : Reload gunicorn` |
| `Restart database` | `postgresql : Restart database` |
| `Reload proxy` | `edge_proxy : Validate and reload haproxy` |

Với tên handler, nên tuân thủ các nguyên tắc:

- Dùng tiền tố role hoặc component để tạo tính duy nhất trên toàn play.
- Diễn đạt rõ `restart`, `reload`, `validate and reload` thay vì tên chung chung như `Update`.
- Tránh dựa vào biến runtime trong handler name. Ansible xử lý tên handler sớm; nếu biến chưa có tại thời điểm templating, play có thể lỗi.
- Để biến cấu hình trong **tham số của handler**, ví dụ `name: "{{ web_service_name }}"`, thay vì đặt biến trong `name:` của handler.
- Giữ tên handler ổn định để task notify và tài liệu role dễ theo dõi.

Ví dụ:

```yaml
handlers:
  - name: company.web : Restart web service
    ansible.builtin.service:
      name: "{{ web_service_name | default('nginx') }}"
      state: restarted
```

Tên handler có tiền tố role/component; biến nằm ở tham số module. Nếu `web_service_name` có thể sai hoặc rỗng, hãy xác thực giá trị bằng `assert` hoặc khai báo role default hợp lý trước khi handler được gọi.

## 5. Dùng `listen` topic để tách thông báo khỏi tên handler

`listen` cho phép một hoặc nhiều handler lắng nghe cùng một **topic**. Task notify topic; nó không cần biết tên thật của từng handler.

```yaml
tasks:
  - name: Cap nhat frontend config
    ansible.builtin.debug:
      msg: "Frontend config changed"
    changed_when: true
    notify: Restart web stack

handlers:
  - name: frontend : Restart nginx
    ansible.builtin.debug:
      msg: "Restart nginx"
    listen: Restart web stack

  - name: backend : Restart application
    ansible.builtin.debug:
      msg: "Restart backend"
    listen: Restart web stack
```

Khi task notify `Restart web stack`, **tất cả handlers lắng nghe topic đó** được đưa vào hàng đợi. Tên handler có thể khác nhau và vẫn duy nhất trên toàn play.

### 5.1. Vì sao topic hữu ích khi có nhiều role?

Giả sử một thay đổi chứng thư yêu cầu reload cả proxy và web service. Task sở hữu nội dung chứng thư chỉ cần notify một topic:

```yaml
tasks:
  - name: Cap nhat certificate bundle
    ansible.builtin.copy:
      src: files/site-chain.pem
      dest: /etc/example/tls/site-chain.pem
      mode: "0644"
    notify: Reload services using site certificate
```

Các role liên quan có thể định nghĩa handlers riêng:

```yaml
# Trong role edge_proxy
handlers:
  - name: edge_proxy : Reload proxy
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: Reload services using site certificate
```

```yaml
# Trong role application
handlers:
  - name: application : Reload web application
    ansible.builtin.service:
      name: catalog-web
      state: reloaded
    listen: Reload services using site certificate
```

Như vậy, task không cần phụ thuộc vào tên handler nội bộ của từng role. Khi thêm một thành phần mới cần reload, có thể thêm listener cho topic, không phải sửa tất cả task đang notify topic.

**Lưu ý:** `listen` topic cũng có phạm vi chung của play và không hỗ trợ templating trong tên topic. Đặt topic ổn định, có nghĩa rõ ràng; tránh dùng chuỗi quá chung như `restart` dễ kích hoạt nhiều thành phần ngoài dự kiến.

### 5.2. Notify nhiều handler bằng tên và bằng topic

Một task có thể notify danh sách handler:

```yaml
notify:
  - edge_proxy : Validate proxy config
  - Reload services using site certificate
```

Điều này có thể notify handler tên cụ thể và đồng thời notify topic. Hãy dùng một mô hình nhất quán, tránh vô tình gọi cùng một handler qua cả tên và topic nếu không cần. Ansible quản lý thông báo pending; thiết kế dễ đọc nhất vẫn là chọn một đầu mối notify phù hợp với ý nghĩa thay đổi.

## 6. Thứ tự khi nhiều handler cùng được notify

Khi nhiều handler cùng được notify trong một play, Ansible chạy chúng theo thứ tự **định nghĩa handler**, kể cả handler được kích hoạt qua `listen` topic. Thứ tự các topic trong `notify` không sắp xếp thứ tự thực thi.

Ví dụ muốn kiểm tra cú pháp proxy trước khi reload:

```yaml
handlers:
  - name: edge_proxy : Validate nginx configuration
    ansible.builtin.command:
      argv:
        - nginx
        - -t
    changed_when: false
    listen: Refresh edge proxy

  - name: edge_proxy : Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: Refresh edge proxy
```

Handler validate được định nghĩa trước nên được chạy trước handler reload. Nếu validation thất bại, handler reload sau đó không nên được xem là bước an toàn để tiếp tục. Trong hệ thống thật, nên tổ chức validation trước khi thay file đích bằng tham số `validate` của các module hỗ trợ như `template` hoặc `copy`. Khi module hỗ trợ, cách này có thể ngăn cấu hình không hợp lệ ghi đè file đang hoạt động.

## 7. Handler và vòng lặp

Nếu một task có vòng lặp notify handler, một lượt lặp báo `changed` có thể kích hoạt thông báo. Dù nhiều phần tử thay đổi, cùng một handler thường chỉ được chạy một lần tại lần flush tiếp theo:

```yaml
tasks:
  - name: Cap nhat cac file cau hinh
    ansible.builtin.template:
      src: "{{ item.src }}"
      dest: "{{ item.dest }}"
      mode: "0644"
    loop:
      - {src: app.conf.j2, dest: /etc/example/app.conf}
      - {src: proxy.conf.j2, dest: /etc/example/proxy.conf}
    notify: example : Reload service

handlers:
  - name: example : Reload service
    ansible.builtin.service:
      name: example
      state: reloaded
```

Nếu có ít nhất một template báo `changed`, handler được notify. Nếu không phần tử nào thay đổi, không có notify mới. Kết quả task có loop nằm trong `register.results` nếu được đăng ký; việc handler được notify không làm thay đổi cấu trúc đó.

Với nhiều service khác nhau cần handler khác nhau, nên tách task hoặc dùng topic/logic rõ ràng thay vì gán một handler chung không phù hợp cho mọi phần tử.

## 8. Handler khi task thất bại

Mặc định, nếu một host đã notify handler nhưng sau đó một task khác trên host đó thất bại, handler đang chờ có thể **không chạy trên host đó**. Điều này tránh tiếp tục áp dụng thay đổi khi play đã gặp lỗi, nhưng đôi khi để dịch vụ ở trạng thái cấu hình trên đĩa đã đổi mà chưa reload.

Có thể dùng `force_handlers: true` ở cấp play:

```yaml
- name: Cap nhat dich vu co force handlers
  hosts: web
  force_handlers: true
  tasks:
    - name: Cap nhat file
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example/app.conf
      notify: example : Reload app

    - name: Buoc kiem tra co the that bai
      ansible.builtin.command:
        argv: ["/usr/local/bin/check-app-state"]

  handlers:
    - name: example : Reload app
      ansible.builtin.service:
        name: example
        state: reloaded
```

`force_handlers` khiến các handler đã được notify vẫn được thực thi ngay cả khi có task thất bại trên host. Tuy nhiên, **host unreachable** hoặc không thể kết nối vẫn không thể chạy handler. Cũng không nên bật `force_handlers` theo thói quen: nếu task thất bại vì file cấu hình sai, buộc reload có thể làm dịch vụ ngừng hoạt động. Chỉ dùng sau khi đánh giá rõ ràng thứ tự validation, tính an toàn của cấu hình và quy trình rollback.

## 9. Tránh tên handler động và các bẫy thường gặp

### 9.1. Không đưa biến runtime vào tên handler

Tránh:

```yaml
handlers:
  - name: Restart "{{ service_name }}"
    ansible.builtin.service:
      name: "{{ service_name }}"
      state: restarted
```

Tên handler được template sớm. Nếu `service_name` chưa tồn tại vào lúc Ansible nạp handler, play có thể thất bại trước khi task thiết lập biến chạy. Hơn nữa, thay đổi biến giữa play không tạo ra một handler mới với tên mới.

Nên giữ tên cố định và dùng biến trong tham số:

```yaml
handlers:
  - name: application : Restart service
    ansible.builtin.service:
      name: "{{ service_name | mandatory }}"
      state: restarted
```

### 9.2. Trùng tên không phải cơ chế gọi nhiều handler

Không khai báo nhiều handler cùng tên với hy vọng notify một tên sẽ chạy tất cả. Handler nạp sau có thể che khuất handler trước. Nếu cần một thông báo kích hoạt nhiều hành động, dùng các tên duy nhất kết hợp chung `listen` topic.

### 9.3. Handler được gọi qua tên role

Khi phải gọi handler bên trong role cụ thể, cú pháp role-qualified có thể hữu ích:

```yaml
notify: "company.backend : Restart application"
```

Tên role cần khớp tên mà Ansible nhận diện. Đây là công cụ xử lý trường hợp đặc biệt, không thay thế quy ước đặt tên rõ ràng.

### 9.4. Giới hạn include/import trong handlers

Ansible có giới hạn với `include_tasks` và `import_tasks` khi dùng trong handlers. Notify một dynamic include có thể chạy các task bên trong include, nhưng không thể notify trực tiếp một handler được định nghĩa bên trong dynamic include. Static import được xử lý trước khi play chạy theo cách khác. Với workflow phức tạp, hãy tham khảo tài liệu handlers của phiên bản đang triển khai và tránh lồng cơ chế include nếu không cần thiết.

## 10. Bài thực hành: kiểm tra thứ tự và tên handler trên localhost

Bài lab dùng các task `debug` và `meta: flush_handlers` trên localhost. Nó không restart dịch vụ hoặc thay đổi file hệ thống, phù hợp để quan sát hàng đợi và thứ tự handler. Cần cài `ansible-core` trong môi trường Linux/macOS hoặc POSIX có Python phù hợp.

### Bước 1 — Tạo playbook quan sát thứ tự

```bash
mkdir -p ~/ansible-handlers-lab
cd ~/ansible-handlers-lab

cat > handler-order.yml <<'EOF'
---
- name: Quan sat thu tu handler va notify
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Task A notify hai handler
      ansible.builtin.debug:
        msg: "Task A changed"
      changed_when: true
      notify:
        - lab : Handler second in notify
        - lab : Handler first in definition

    - name: Task B notify lai handler dau tien
      ansible.builtin.debug:
        msg: "Task B changed"
      changed_when: true
      notify: lab : Handler first in definition

    - name: Flush cac handler dang cho
      ansible.builtin.meta: flush_handlers

  handlers:
    - name: lab : Handler first in definition
      ansible.builtin.debug:
        msg: "EXECUTE first in definition"

    - name: lab : Handler second in notify
      ansible.builtin.debug:
        msg: "EXECUTE second in definition"
EOF
```

### Bước 2 — Kiểm tra và chạy

```bash
ansible-playbook -i 'localhost,' handler-order.yml --syntax-check
ansible-playbook -i 'localhost,' handler-order.yml
```

Quan sát:

- Cả task A và B đều báo changed và notify handler đầu tiên.
- Handler được định nghĩa đầu tiên chạy trước, dù task A liệt kê nó sau trong `notify`.
- Handler đầu tiên chỉ chạy một lần trong lần flush này, dù đã được notify hai lần.
- Handler thứ hai chạy sau theo thứ tự định nghĩa.

### Bước 3 — Thử thông báo qua topic

Tạo một bản sao playbook hoặc chỉnh phần handlers:

```yaml
handlers:
  - name: lab : Action A
    ansible.builtin.debug:
      msg: "Action A"
    listen: Refresh lab components

  - name: lab : Action B
    ansible.builtin.debug:
      msg: "Action B"
    listen: Refresh lab components
```

Đổi `notify` của task thành `Refresh lab components`. Một task notify topic sẽ kích hoạt cả hai handler listener; thứ tự chạy vẫn là thứ tự định nghĩa.

### Bước 4 — Quan sát flush sớm và flush cuối play

Đặt thêm một task `debug` sau `meta: flush_handlers` và một task khác notify lại handler sau điểm flush. Chạy playbook để thấy handler có thể chạy ở điểm flush đầu và lại chạy thêm ở lần flush cuối nếu được notify lần nữa.

### Bước 5 — Thảo luận xung đột tên giữa các role

Trong một repo role thật, hãy xem mỗi role có `handlers/main.yml` với những tên chung như `Restart service`, `Reload config` hay không. Không cần chạy hai role có handler trùng tên trong production để kiểm chứng. Hãy đổi tên theo tiền tố role, hoặc tạo topic `listen` ổn định và tên handler riêng trước khi kết hợp các role.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Handler không chạy dù task đã chạy | Task báo `ok`, không phải `changed`; tên notify sai; handler chưa được nạp. | Kiểm tra trạng thái task, tên/topic và thứ tự nạp role/include. |
| Handler chạy sai dịch vụ | Hai role khai báo trùng tên; handler nạp sau che khuất handler trước. | Đặt tên duy nhất, dùng role-qualified name khi cần hoặc `listen` topic. |
| Handler chạy theo thứ tự bất ngờ | Nhầm thứ tự trong `notify` là thứ tự thực thi. | Sắp xếp định nghĩa handler theo trình tự mong muốn. |
| Handler restart nhiều lần | Có nhiều điểm flush hoặc cùng handler được notify lại sau lần flush trước. | Xem vị trí `meta: flush_handlers` và các task notify về sau. |
| Một topic kích hoạt nhiều handler ngoài dự kiến | Topic quá chung hoặc có nhiều listener trong scope play. | Đặt tên topic có phạm vi thành phần/mục đích cụ thể; rà soát listener. |
| Handler từ `include_role` không được nhận notify trước đó | Role động chưa được include nên handler chưa có trong runtime. | Chỉ notify sau khi include role; hoặc dùng cấu trúc role/import phù hợp. |
| Handler không chạy sau task thất bại | Mặc định Ansible có thể bỏ handlers pending trên host đã failed. | Xác định có nên dùng `force_handlers`; sửa nguyên nhân hoặc rollback trước khi chạy. |
| `force_handlers: true` vẫn không chạy trên một host | Host unreachable hoặc kết nối không khả dụng. | Khôi phục kết nối; force không làm một host unreachable có thể thực thi. |
| Play lỗi do biến trong tên handler | Tên handler được template trước khi biến sẵn sàng. | Dùng tên cố định và đặt biến trong tham số handler. |
| Notify handler bên trong dynamic include không hoạt động | Handler con chưa được nạp hoặc không thể notify trực tiếp. | Thiết kế handler ở scope phù hợp và xem giới hạn include/import. |
| Dịch vụ không được reload dù config đổi | Handler sai tên, module báo changed sai hoặc notify topic không khớp. | Kiểm tra task changed, quan hệ notify/listen và handler output. |
| Log hiển thị dữ liệu nhạy cảm | Output hoặc tham số chứa token, mật khẩu hay metadata nội bộ. | Không ghi secrets vào debug, dùng Vault, `no_log` và giới hạn quyền xem log. |

## 12. Checklist thiết kế handler cho nhiều role

1. Mỗi handler có tên duy nhất trên toàn play, có tiền tố role hoặc component.
2. Task chỉ notify khi tài nguyên thực sự thay đổi; không đặt `changed_when: true` để ép handler chạy trong playbook production.
3. Nếu một thay đổi cần nhiều hành động, cân nhắc `listen` topic có tên cụ thể.
4. Thứ tự handler được sắp trong phần định nghĩa, không dựa vào thứ tự trong `notify`.
5. Đặt `meta: flush_handlers` tại đúng ranh giới phụ thuộc; tránh flush tùy tiện.
6. Không đưa biến chưa sẵn sàng vào tên handler; sử dụng biến trong tham số module.
7. Kiểm tra handlers từ role, `import_role`, `include_role` và phần handlers của play để phát hiện xung đột.
8. Đánh giá kỹ `force_handlers`; reload sau lỗi có thể làm dịch vụ gián đoạn nếu config không hợp lệ.
9. Với cấu hình quan trọng, validate trước khi reload và chuẩn bị rollback.
10. Không in secrets trong task/handler debug hoặc log; dùng Vault và `no_log` khi cần.

## 13. Câu hỏi tự kiểm tra

1. Vì sao handler không chạy ngay sau task đã notify?
2. Nếu hai task cùng notify một handler trước điểm flush, thông thường handler chạy bao nhiêu lần?
3. Khi `notify` liệt kê handler B trước handler A nhưng A được định nghĩa trước, handler nào chạy trước?
4. Vì sao hai role không nên cùng khai báo handler `Restart service`?
5. Thứ tự nạp handlers từ `roles:`, phần `handlers:`, `import_role` và `include_role` là gì?
6. Dùng `listen` giải quyết vấn đề gì khi một thay đổi cần kích hoạt nhiều role?
7. `listen` topic có thể dùng Jinja2 để tạo tên động không?
8. `meta: flush_handlers` có tác dụng gì và khi nào nên dùng?
9. `force_handlers: true` có thể bảo đảm handler chạy trên host unreachable không?
10. Nếu muốn gọi một handler cụ thể từ role, dạng tên notify nào được hỗ trợ?

**Gợi ý trả lời:** (1) Handler được gom hàng đợi và chạy tại điểm flush; (2) một lần trong cùng lượt flush; (3) A; (4) handler scope chung, tên nạp sau có thể che handler trước; (5) roles, handlers của play, import_role, rồi include_role khi được nạp runtime; (6) tách topic khỏi tên handler và cho nhiều listener cùng phản ứng; (7) không; (8) chạy sớm handlers đang chờ tại điểm đó; (9) không, host phải kết nối được; (10) `role_name : handler_name`.

## Tài liệu tham khảo

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Reusing roles: roles, import_role and include_role](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — Playbook keywords: force_handlers](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
