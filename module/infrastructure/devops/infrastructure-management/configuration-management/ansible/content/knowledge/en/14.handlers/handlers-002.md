# Kích hoạt handler bằng notify khi task báo changed

Trong Ansible, một task có thể cập nhật file cấu hình, cài package hoặc thay đổi tài nguyên trên máy đích. Sau khi cấu hình thay đổi, dịch vụ liên quan thường cần reload hoặc restart để đọc trạng thái mới. Nếu đặt một task restart ngay sau task cấu hình, dịch vụ có thể bị restart ở mọi lần chạy playbook, kể cả khi file không thay đổi.

**Handler** giải quyết tình huống này. Một task dùng từ khóa **`notify`** để thông báo handler khi task đó báo **`changed`**. Ansible ghi nhận thông báo và chạy handler ở thời điểm xử lý handler của play, thường sau khi các task thông thường hoàn tất. Nhờ đó, thao tác như reload dịch vụ chỉ xảy ra khi có thay đổi thực sự được Ansible ghi nhận.

Bài học thuộc chương **Handlers** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ hiểu quan hệ giữa `notify`, trạng thái `changed`, cách Ansible gom nhiều thông báo, thứ tự chạy handler, `listen`, `changed_when`, `flush_handlers` và cách kiểm tra hành vi này khi triển khai cấu hình trên một hoặc nhiều máy.

## 1. Handler là gì và khác task thông thường ra sao?

Handler là một task đặc biệt được khai báo dưới khóa `handlers:` của play (hoặc trong các vị trí handler hợp lệ của role). Handler được gọi thông qua tên hoặc chủ đề mà task khác thông báo bằng `notify`.

Ví dụ tối giản:

```yaml
---
- name: Cau hinh web server
  hosts: web
  become: true

  tasks:
    - name: Cap nhat cau hinh nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Cách đọc:

- Task `Cap nhat cau hinh nginx` dùng module `template` để render và triển khai file.
- Nếu module báo **`changed: true`**, Ansible đưa handler `Reload nginx` vào danh sách cần chạy của host đó.
- Nếu file đích đã giống nội dung mới, module thường báo `changed: false`, nên handler không được kích hoạt.
- Handler chạy trong giai đoạn handler của play, sau nhóm task thông thường, trừ khi luồng thực thi gọi `meta: flush_handlers` để chạy sớm.

Sơ đồ:

```text
Task template/copy
       |
       v
Module có báo changed?
       |
   +---+---+
   |       |
  No      Yes
   |       |
   v       v
Không    notify handler
notify       |
             v
       Ansible ghi nhận
       handler cho host
             |
             v
     Đến giai đoạn handler
             |
             v
        Reload service
```

Điểm cốt lõi: **`notify` không có nghĩa chạy handler ngay tại dòng task đó**. Nó ghi nhận một yêu cầu xử lý handler ở thời điểm thích hợp.

## 2. Điều kiện kích hoạt: task phải báo changed

### 2.1. changed là tín hiệu để notify

Một task chỉ notify handler khi Ansible đánh giá task đó có thay đổi. Với module quản lý trạng thái như `copy`, `template`, `file`, module thường so sánh trạng thái hiện tại và trạng thái mong muốn.

Ví dụ:

```yaml
tasks:
  - name: Dam bao thu muc ung dung ton tai
    ansible.builtin.file:
      path: /opt/demo-api
      state: directory
      owner: root
      group: root
      mode: "0755"
    become: true
    notify: Restart demo-api
```

Nếu thư mục chưa có hoặc thuộc tính cần thay đổi, task có thể báo `changed` và notify. Nếu thư mục đã đúng trạng thái, task thường báo `ok` với `changed: false`; handler không chạy.

Trong ví dụ vận hành thật, việc thay đổi quyền thư mục có thể ảnh hưởng ứng dụng. Hãy chọn đường dẫn và owner/group đúng chính sách trước khi áp dụng.

### 2.2. Task báo ok thì handler không chạy

Ví dụ sau dùng `debug`, một task không thay đổi trạng thái:

```yaml
tasks:
  - name: In thong tin ung dung
    ansible.builtin.debug:
      msg: "Ung dung demo"
    notify: Restart demo-api

handlers:
  - name: Restart demo-api
    ansible.builtin.service:
      name: demo-api
      state: restarted
```

Task debug thường báo `ok` và `changed: false`; vì vậy handler không được gọi chỉ bởi task này. Viết `notify` không tự biến task thành changed.

### 2.3. Một task có thể notify nhiều handler

Bạn có thể thông báo nhiều handler từ một task:

```yaml
tasks:
  - name: Cap nhat cau hinh proxy
    ansible.builtin.template:
      src: templates/proxy.conf.j2
      dest: /etc/demo-proxy/proxy.conf
      mode: "0644"
    notify:
      - Validate proxy configuration
      - Reload demo-proxy
```

Nếu task báo changed, cả hai handler được đánh dấu cần chạy cho host đó. Trình tự thực thi handler thông thường dựa trên **thứ tự khai báo trong danh sách handlers**, không dựa trên thứ tự tên trong danh sách `notify`. Vì vậy, nếu handler validate phải chạy trước reload, hãy khai báo theo đúng thứ tự trong `handlers:` và kiểm tra luồng thực thi.

### 2.4. Nhiều task notify cùng handler thì handler chỉ chạy một lần

Giả sử hai file cấu hình đều notify `Reload nginx`:

```yaml
tasks:
  - name: Cap nhat nginx.conf
    ansible.builtin.template:
      src: templates/nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: Reload nginx

  - name: Cap nhat mime.types
    ansible.builtin.copy:
      src: files/mime.types
      dest: /etc/nginx/mime.types
    notify: Reload nginx
```

Nếu cả hai task đều changed, Ansible thường **gom thông báo** và chạy handler `Reload nginx` một lần trong giai đoạn handler kế tiếp của host đó. Điều này tránh reload dịch vụ hai lần chỉ vì hai file liên quan cùng thay đổi trong một đợt.

Cơ chế gom thông báo là theo **host**. Khi play nhắm tới nhiều host, mỗi host có trạng thái notify và handler execution riêng; host có file changed có thể chạy handler, host khác không changed thì không.

## 3. Handler chạy khi nào và theo thứ tự nào?

### 3.1. Chạy ở cuối nhóm task thông thường

Thông thường, handler được chạy sau khi Ansible hoàn thành các task thông thường trong một section của play. Bạn không đặt handler như task thông thường để gọi nó trực tiếp tại một vị trí tùy ý.

Ví dụ:

```yaml
---
- name: Vi du thoi diem chay handler
  hosts: web
  tasks:
    - name: Cap nhat file A
      ansible.builtin.copy:
        content: "A\n"
        dest: /tmp/a.conf
      notify: Reload demo

    - name: Cap nhat file B
      ansible.builtin.copy:
        content: "B\n"
        dest: /tmp/b.conf
      notify: Reload demo

    - name: Task thong thuong tiep theo
      ansible.builtin.debug:
        msg: "Task nay thuong chay truoc handler"

  handlers:
    - name: Reload demo
      ansible.builtin.debug:
        msg: "Handler chay sau cac task thong thuong"
```

Khi file A hoặc B thay đổi, handler được ghi nhận. Task debug thông thường vẫn chạy trước khi handler được xử lý. Không nên giả định handler đã chạy ngay sau task đầu tiên.

### 3.2. Thứ tự handler theo khai báo

Nếu một task notify hai handler, Ansible chạy handler theo thứ tự trong danh sách handler mà play đã nạp, không theo thứ tự phần tử trong `notify`.

```yaml
handlers:
  - name: Validate service configuration
    ansible.builtin.command:
      argv: ["/usr/sbin/nginx", "-t"]
    changed_when: false

  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Cách khai báo này đặt bước kiểm tra trước bước reload. Tuy nhiên, lệnh validate phải đúng với hệ thống và file cấu hình cụ thể. Nếu validate thất bại, cần xác định rõ handler sau có được chạy hay không theo luồng lỗi và chính sách force handlers; đừng dùng handler validate như cơ chế rollback.

### 3.3. Handler có thể được gọi lại ở các giai đoạn khác nhau

Một play có thể có nhiều phần task như `pre_tasks`, `roles`, `tasks` và `post_tasks`. Handler đã được notify sẽ được xử lý ở các điểm kết thúc thích hợp giữa những phần này. Nếu cần chủ động chạy handler đã được notify ngay tại một vị trí, dùng `ansible.builtin.meta: flush_handlers` (xem mục 8).

## 4. Đặt tên handler và dùng FQCN nhất quán

Tên handler được tham chiếu bằng `notify` phải khớp với tên handler, trừ khi bạn sử dụng chủ đề `listen`.

```yaml
tasks:
  - name: Tao file nginx
    ansible.builtin.template:
      src: templates/nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Các lưu ý:

- Tên handler là nhãn trong playbook, không phải tên module.
- Module của handler nên dùng FQCN, ví dụ `ansible.builtin.service` hoặc `ansible.builtin.systemd_service`.
- Viết thống nhất tên handler để tránh lỗi sai chính tả hoặc khoảng trắng.
- Không khai báo nhiều handler cùng tên ở các nguồn khác nhau rồi dựa vào thứ tự nạp. Tên handler trong play cần rõ ràng và duy nhất theo thiết kế.
- Nếu handler nằm trong role, cách tham chiếu có thể chịu phạm vi và thứ tự nạp của role; dùng `listen` để tạo giao diện sự kiện rõ ràng khi cần.

### 4.1. Dùng listen để tạo chủ đề thông báo

Một handler có thể lắng nghe một topic bằng `listen`:

```yaml
tasks:
  - name: Cap nhat cau hinh web
    ansible.builtin.template:
      src: templates/web.conf.j2
      dest: /etc/nginx/conf.d/web.conf
    notify: web configuration changed

handlers:
  - name: Reload nginx after configuration update
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web configuration changed
```

`notify` gửi thông báo tới topic `web configuration changed`; handler có `listen` topic đó sẽ được kích hoạt. Cách này tách **tên sự kiện** khỏi **tên thao tác**. Một topic có thể được nhiều handler lắng nghe, chẳng hạn reload nginx và làm mới một cache liên quan.

### 4.2. Một topic có thể được nhiều handler lắng nghe

```yaml
handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web stack changed

  - name: Reload sidecar agent
    ansible.builtin.service:
      name: web-sidecar
      state: restarted
    listen: web stack changed
```

Khi task notify `web stack changed`, cả hai handler có thể được kích hoạt. Trình tự thực hiện vẫn tuân theo thứ tự handler được nạp/khai báo. Hãy đảm bảo các handler cùng nghe một topic thực sự cần chạy trong cùng tình huống; nếu một thao tác không liên quan, hãy tách topic để tránh restart ngoài ý muốn.

## 5. Dùng changed_when đúng cách với command và shell

Không phải module nào cũng biết chính xác nó đã làm thay đổi hệ thống hay chưa. Các module `ansible.builtin.command` và `ansible.builtin.shell` thường có thể báo `changed` khi lệnh được thực thi thành công, kể cả lệnh chỉ đọc dữ liệu.

### 5.1. changed_when: false cho thao tác chỉ đọc

```yaml
tasks:
  - name: Kiem tra phien ban nginx
    ansible.builtin.command:
      argv: [nginx, -v]
    register: nginx_version
    changed_when: false

  - name: Bao cao ket qua
    ansible.builtin.debug:
      var: nginx_version.stderr
```

Lệnh `nginx -v` chỉ đọc phiên bản; `changed_when: false` nói với Ansible rằng task không thay đổi trạng thái. Điều này đặc biệt quan trọng nếu task có `notify`: nếu không kiểm soát trạng thái, handler có thể bị kích hoạt chỉ vì lệnh được thực thi.

### 5.2. changed_when theo điều kiện kết quả

Một lệnh chuyên biệt có thể thay đổi dữ liệu và chỉ báo changed khi output/mã trả về cho biết có thay đổi. Ví dụ:

```yaml
- name: Chay cong cu cap nhat metadata
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-metadata
      - --report-status
  register: update_result
  changed_when: "'UPDATED' in update_result.stdout"
  notify: Reload application
```

Task chỉ notify khi điều kiện `changed_when` đúng. Chuỗi `UPDATED` ở đây là **quy ước output giả định của công cụ**; bạn phải thay bằng điều kiện dựa trên kết quả thực tế và đáng tin cậy của chương trình.

Nếu công cụ trả mã thoát khác 0 khi không có thay đổi, phải định nghĩa `failed_when` phù hợp thay vì vô tình coi trạng thái đó là lỗi hoặc thành công. Không làm cho task luôn `changed: true` chỉ để handler chạy.

### 5.3. Không lạm dụng changed_when để che thay đổi thật

`changed_when: false` sẽ làm Ansible không ghi nhận task changed theo quy tắc bạn đặt, nên handler gắn với task đó sẽ không được notify. Nếu một lệnh thật sự sửa file hoặc thay đổi trạng thái, đặt `changed_when: false` có thể làm handler cần thiết không chạy.

Hãy chọn module quản lý trạng thái chuyên dụng như `copy`, `template`, `file`, `package`, `service` khi có thể. Nếu dùng command, xây điều kiện `changed_when` và `failed_when` có căn cứ.

## 6. changed, failed và skipped ảnh hưởng notify ra sao?

`notify` phụ thuộc vào trạng thái kết quả task:

| Trạng thái task | Handler có được notify không? | Lý do |
| --- | --- | --- |
| `changed: true` và task thành công | Có | Task báo trạng thái đã thay đổi |
| `changed: false` / `ok` | Không | Không có thay đổi được ghi nhận |
| `skipped` | Không | Task không thực thi phần thay đổi |
| `failed` | Thông thường không phát sinh notify mới cho task thất bại | Task không hoàn thành thành công theo luồng thông thường |
| `unreachable` | Không có kết quả module thành công để notify | Ansible không thực hiện được task trên host |

Một task thành công có thể notify handler rồi một task sau đó thất bại. Khi có lỗi trên host, handler đã notify thường **không chạy theo mặc định** trên host đó. Đây là điểm quan trọng khi file cấu hình có thể đã thay đổi nhưng dịch vụ chưa reload.

Có tùy chọn `force_handlers` ở play hoặc cấu hình điều khiển tương ứng để yêu cầu handlers đã được notify vẫn chạy ngay cả khi có task khác thất bại (trừ trường hợp host không reachable hoặc các điều kiện ngăn thực thi). Dùng tùy chọn này chỉ sau khi hiểu hậu quả: handler có thể reload một dịch vụ ngay cả khi bước kiểm tra tiếp theo đã thất bại.

Không nên suy ra “task failed thì mọi handler đã chờ đều bị xóa” trong mọi cấu hình; chính sách `force_handlers`, trạng thái unreachable và luồng lỗi ảnh hưởng kết quả. Hãy thử hành vi trên lab trước khi dùng trong quy trình triển khai.

## 7. Một handler được notify nhiều lần thì sao?

Ansible **khử trùng lặp thông báo handler** trong mỗi host và mỗi giai đoạn xử lý handler: dù nhiều task notify cùng handler, handler đó chỉ cần chạy một lần tại điểm xử lý tương ứng.

Ví dụ:

```yaml
tasks:
  - name: Cap nhat nginx.conf
    ansible.builtin.template:
      src: templates/nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: Reload nginx

  - name: Cap nhat upstream.conf
    ansible.builtin.template:
      src: templates/upstream.conf.j2
      dest: /etc/nginx/conf.d/upstream.conf
    notify: Reload nginx

  - name: Cap nhat mime.types
    ansible.builtin.copy:
      src: files/mime.types
      dest: /etc/nginx/mime.types
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Nếu ba file đều thay đổi trong một lần chạy trên một host, handler `Reload nginx` thường chỉ chạy một lần ở cuối giai đoạn task. Đây là cách gộp nhiều thay đổi để giảm thao tác không cần thiết.

Nếu dùng `meta: flush_handlers` giữa các nhóm task, một handler có thể chạy trước, sau đó lại được notify bởi một task thay đổi ở giai đoạn sau và chạy một lần nữa ở lần flush/điểm handler kế tiếp. Vì vậy, "chỉ một lần" được hiểu theo **mỗi lần xử lý thông báo**, không phải chỉ một lần trong toàn bộ vòng đời playbook bất kể có bao nhiêu lần flush.

## 8. Chủ động chạy handler bằng meta: flush_handlers

Có trường hợp bạn muốn handler chạy **trước khi task tiếp theo** thực thi, chẳng hạn cấu hình mới cần được reload trước bước kiểm tra health. Khi đó:

```yaml
tasks:
  - name: Cap nhat cau hinh ung dung
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/demo-api/app.conf
    notify: Reload demo-api

  - name: Chay handler da duoc notify
    ansible.builtin.meta: flush_handlers

  - name: Kiem tra endpoint sau reload
    ansible.builtin.uri:
      url: http://127.0.0.1:8080/health
      status_code: 200
```

`ansible.builtin.meta: flush_handlers` chạy những handler đang chờ của host tại thời điểm đó. Nó không tự gọi tất cả handler vô điều kiện; chỉ những handler đã được notify và còn chờ mới được xử lý.

Các lưu ý:

- Nếu không task nào changed/notify, `flush_handlers` không có handler liên quan để chạy.
- Handler đã chạy ở lần flush này có thể được notify lại bởi task thay đổi sau đó.
- Handler được chạy theo thứ tự handler đã nạp.
- Nếu handler thất bại, luồng task tiếp theo bị ảnh hưởng theo chính sách lỗi của Ansible.
- Không đặt flush sau từng task chỉ vì muốn nhìn thấy log; cách đó có thể làm dịch vụ reload nhiều lần, triệt tiêu lợi ích gom thông báo.

**Khi nên dùng:** có ranh giới rõ ràng giữa thay đổi cấu hình và bước cần kiểm chứng ngay sau khi thay đổi. **Khi không nên dùng:** chỉ để ép một handler chạy mà không có task nào thực sự changed hoặc notify.

## 9. Notify handler qua role và tái sử dụng bằng listen

Khi dự án lớn, nhiều role có thể cập nhật thành phần cùng một stack. Thay vì phụ thuộc vào tên handler nội bộ của role khác, có thể thống nhất topic bằng `listen`.

Ví dụ task trong role `web_config`:

```yaml
- name: Cap nhat cau hinh website
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/nginx/conf.d/site.conf
  notify: web stack changed
```

Handler ở role `web_service`:

```yaml
handlers:
  - name: Reload web service
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web stack changed
```

Topic `web stack changed` là giao diện sự kiện. Role tạo cấu hình không cần phụ thuộc chặt vào tên cụ thể `Reload web service`. Nếu sau này hệ thống chuyển từ nginx sang một service khác, có thể giữ topic nếu hợp đồng sự kiện vẫn đúng.

Tuy nhiên, cần hiểu thứ tự nạp role và handler trong play; handler được nạp từ roles/imports/include theo quy tắc Ansible. Không đặt hai handler trùng tên rồi kỳ vọng notify luôn chọn đúng một cách trực quan. Dùng tên mô tả, topic riêng và kiểm tra kết quả bằng playbook mẫu.

## 10. Kiểm tra handler trong chế độ check và đọc output

Chạy playbook với:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

Ý nghĩa:

- `--syntax-check` kiểm tra nhiều lỗi cú pháp và cấu trúc playbook.
- `--list-hosts` cho biết host nào sẽ được chọn.
- `--limit web01` thu hẹp phạm vi về host thử nghiệm.
- `--check` yêu cầu mô phỏng thay đổi khi module hỗ trợ.
- `--diff` hiển thị khác biệt nếu module hỗ trợ và có dữ liệu diff.

Trong check mode, module có thể dự báo changed dù file chưa thực sự được ghi. Do đó task notify có thể được đánh dấu cần handler trong mô phỏng, nhưng **điều đó không chứng minh handler sẽ thành công khi chạy thật**. Một số task/handler có thể bị skip hoặc không mô phỏng đầy đủ; hãy kiểm tra tài liệu module.

Không dùng diff để in file có password, token hoặc private key. Với task xử lý bí mật, thiết kế `no_log: true` và quản lý dữ liệu qua Vault/secret manager.

### 10.1. Đọc output theo host

Khi play chạy trên nhiều host, notify và handler được theo dõi riêng từng host. Ví dụ:

```text
TASK [Cap nhat cau hinh nginx] ********
changed: [web01]
ok: [web02]

RUNNING HANDLER [Reload nginx] ********
changed: [web01]
```

Cách hiểu:

- `web01` có cấu hình thay đổi và đã notify handler.
- `web02` không thay đổi nên không notify.
- Handler được chạy trên `web01`, không phải tự động chạy trên tất cả host trong group.

Nếu output chứa `changed` ở task cấu hình nhưng không thấy `RUNNING HANDLER`, hãy kiểm tra: notify có đúng tên/topic không, handler có được nạp vào play không, task/host có gặp lỗi sau đó không, có bị điều kiện skip không và có dùng `force_handlers` hay không.

## 11. Bài thực hành: chỉ reload khi file cấu hình thay đổi

Bài lab dưới đây dùng `localhost` và một file trong `/tmp` để quan sát cơ chế notify. Nó **không cần cài nginx hay chạy dịch vụ hệ thống**: handler là task `debug` nhằm mô phỏng hành động reload để bạn chỉ tập trung kiểm tra sự kiện.

### 11.1. Cấu trúc lab

```text
ansible-handlers-lab/
├── inventory.ini
└── site.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

### 11.2. Playbook site.yml

```yaml
---
- name: Minh hoa notify theo changed
  hosts: lab
  gather_facts: false

  vars:
    app_message: "version-1"

  tasks:
    - name: Cap nhat file cau hinh demo
      ansible.builtin.copy:
        dest: /tmp/ansible-handler-demo.conf
        content: |
          app_message={{ app_message }}
        mode: "0644"
      notify: Simulate reload demo

    - name: Task thong thuong chay truoc handler
      ansible.builtin.debug:
        msg: "Da hoan tat cac task cau hinh"

  handlers:
    - name: Simulate reload demo
      ansible.builtin.debug:
        msg: "Handler duoc kich hoat vi file cau hinh changed"
```

Handler debug không restart một dịch vụ thật; nó giúp nhìn rõ thời điểm handler được gọi. Task copy ghi file trên localhost trong thư mục tạm.

### 11.3. Chạy lần đầu và lần thứ hai

Chạy:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

Ở lần chạy đầu, nếu file chưa tồn tại hoặc khác nội dung, task copy thường báo `changed`, sau đó handler `Simulate reload demo` được chạy.

Chạy lại cùng playbook:

```bash
ansible-playbook -i inventory.ini site.yml
```

Vì nội dung file đã đúng, copy thường báo `ok` với `changed: false`; handler không xuất hiện trong output lần này. Đây là điều kiện kiểm chứng chính của bài lab.

### 11.4. Thử tạo thay đổi có chủ đích

Đổi:

```yaml
app_message: "version-1"
```

thành:

```yaml
app_message: "version-2"
```

Chạy lại. Task copy sẽ cập nhật file và notify handler; handler mô phỏng reload được chạy. Đọc theo thứ tự: **task copy changed → handler được chạy**.

Bạn có thể mở rộng lab bằng cách thêm task copy thứ hai cùng `notify: Simulate reload demo`. Nếu cả hai file cùng thay đổi, cùng một handler vẫn chỉ được chạy một lần tại giai đoạn xử lý handler của host, trừ khi bạn flush rồi lại phát sinh notify mới.

### 11.5. Thử flush_handlers

Thêm ngay sau task copy:

```yaml
    - name: Chay handler truoc task kiem tra
      ansible.builtin.meta: flush_handlers
```

Sau đó thêm task debug khác để quan sát thứ tự. Khi file changed, handler chạy tại điểm flush thay vì đợi cuối phần task thông thường. Khi file không changed, không có handler chờ để chạy.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| File changed nhưng handler không chạy | Sai tên notify/topic, handler chưa được nạp hoặc bị skip | So sánh chính xác tên/topic, kiểm tra vị trí khai báo handler và điều kiện |
| Handler chạy mọi lần | Task luôn báo changed, ví dụ command/shell không đặt changed_when đúng | Dùng module idempotent hoặc định nghĩa changed_when có căn cứ |
| Handler chạy nhiều lần sau khi flush | Có notify mới sau lần flush trước | Kiểm tra các điểm flush và task thay đổi phát sinh sau đó |
| Handler không chạy sau task lỗi | Host thất bại trước giai đoạn handler và mặc định không force handlers | Kiểm tra lỗi; cân nhắc force_handlers khi an toàn và phù hợp |
| Một host chạy handler, host khác không | Chỉ host thứ nhất có task changed | Đây là hành vi theo host; so sánh output từng host |
| Handler không tìm thấy | Tên handler/topic viết sai hoặc handler chưa nằm trong scope play | Kiểm tra handler đã được nạp, dùng tên/topic duy nhất |
| Nhiều handler chạy sai thứ tự mong muốn | Nhầm thứ tự notify với thứ tự khai báo handler | Sắp xếp khai báo handlers theo trình tự cần thiết |
| Dùng listen nhưng không chạy | Topic notify không khớp listen hoặc handler không được nạp | Đối chiếu chuỗi topic, kiểm tra role/import/include |
| changed_when false làm mất reload | Task thật sự thay đổi nhưng bị ép báo không changed | Chọn module idempotent hoặc viết điều kiện changed_when đúng |
| Check mode dự báo khác kết quả thật | Module không hỗ trợ đầy đủ check mode hoặc task phụ thuộc trạng thái chưa có | Đọc tài liệu module, thử trên lab và xác minh sau thực thi |
| File đã thay đổi nhưng dịch vụ chưa reload | Handler bị lỗi, bị skip hoặc chưa tới điểm flush | Xem RUNNING HANDLER, status và log dịch vụ |

### 12.1. Trình tự điều tra

```text
Task cấu hình có chạy không?
          |
          v
Kết quả task có changed: true?
          |
          +-- Không --> Kiểm tra idempotence / changed_when
          |
          +-- Có
              |
              v
         notify tên/topic đúng?
              |
              v
         Handler đã được nạp?
              |
              v
         Host có lỗi trước giai đoạn handler?
              |
              v
         Handler có chạy và thành công?
              |
              v
         Service thực tế đã reload/restart chưa?
```

Sau khi handler báo thành công, vẫn cần xác minh trạng thái thực tế của dịch vụ và log. Một handler `debug` chỉ chứng minh luồng điều khiển; một handler `service` báo changed chưa tự chứng minh ứng dụng hoạt động đúng ở tầng nghiệp vụ.

## 13. Quy ước thiết kế cho dự án và nhiều host

- **Một sự kiện, một ý nghĩa:** topic như `web configuration changed` nên biểu thị một thay đổi nghiệp vụ có ý nghĩa rõ ràng.
- **Tách handler theo hành động:** `Reload nginx`, `Restart worker`, `Refresh proxy map` giúp output dễ đọc.
- **Không restart không cần thiết:** dùng `state: started` cho điều kiện dịch vụ đang chạy; dùng handler reload/restart theo thay đổi.
- **Kiểm tra cấu hình trước khi kích hoạt:** dùng tham số `validate` của module phù hợp hoặc task kiểm tra riêng có thể chứng minh cấu hình hợp lệ.
- **Gom nhiều thay đổi:** để nhiều task notify cùng một handler khi chúng cùng cần một lần reload.
- **Kiểm tra theo host:** một host changed không đồng nghĩa tất cả host đều cần handler.
- **Kiểm soát luồng lỗi:** hiểu tác động của `force_handlers`, `flush_handlers`, `serial` và unreachable trước khi triển khai.
- **Bảo vệ dữ liệu:** handler không phải nơi để in secret; tránh debug nội dung nhạy cảm và kiểm soát log.

Trong triển khai theo `serial`, play xử lý các nhóm host theo từng đợt. Handler được xử lý theo các ranh giới thực thi của play/đợt đó; đừng giả định mọi host trong toàn bộ inventory sẽ cùng reload một lần duy nhất. Hãy kiểm tra hành vi thực tế trên quy mô nhỏ khi thay đổi chiến lược triển khai.

## 14. Bài tập tự kiểm tra

**Câu 1.** Một task copy báo `ok` và `changed: false`, dù có `notify: Reload nginx`. Handler có chạy không?

**Đáp án:** Không. Task không báo changed, vì thế không phát sinh thông báo mới.

**Câu 2.** Hai task cùng notify `Reload nginx` và đều changed trên một host. Handler thường chạy bao nhiêu lần ở điểm xử lý tiếp theo?

**Đáp án:** Một lần, vì Ansible gom/deduplicate thông báo handler cho host trong giai đoạn đó.

**Câu 3.** Nếu một task notify hai handler, thứ tự handler chạy phụ thuộc vào thứ tự hai tên trong `notify` hay danh sách `handlers:`?

**Đáp án:** Theo thứ tự khai báo/nạp trong danh sách handler, không dựa vào thứ tự tên được liệt kê trong notify.

**Câu 4.** `changed_when: false` có thể ảnh hưởng tới notify thế nào?

**Đáp án:** Nó làm task được đánh giá không changed; do vậy handler gắn với task không được kích hoạt từ kết quả đó.

**Câu 5.** Khi nào nên dùng `meta: flush_handlers`?

**Đáp án:** Khi cần chạy handler đã notify trước một task kế tiếp phụ thuộc vào tác động của handler, chẳng hạn reload cấu hình rồi kiểm tra health ngay.

**Câu 6.** `listen: web stack changed` có nghĩa gì?

**Đáp án:** Handler đăng ký lắng nghe một topic; task notify topic đó có thể kích hoạt handler mà không cần biết tên handler nội bộ.

**Câu 7.** Task cấu hình changed nhưng một task sau đó failed trên cùng host. Handler đã notify có chắc chắn chạy không?

**Đáp án:** Không theo mặc định trong nhiều trường hợp. Cần xem trạng thái host và cấu hình `force_handlers`; host unreachable vẫn có thể ngăn handler thực thi.

## 15. Checklist trước khi chấp nhận handler trong playbook

- [ ] Task chỉ notify handler khi có thay đổi được ghi nhận (`changed: true`).
- [ ] Module quản lý trạng thái phù hợp được ưu tiên thay cho lệnh shell/command tùy ý.
- [ ] Với `command`/`shell`, `changed_when` và `failed_when` phản ánh đúng hợp đồng đầu ra của chương trình.
- [ ] Tên handler hoặc topic `listen` khớp chính xác với `notify`.
- [ ] Handler được khai báo ở đúng play/role và không có tên gây xung đột.
- [ ] Đã kiểm tra thứ tự khai báo handler khi nhiều handler cần chạy nối tiếp.
- [ ] Nhiều task cùng notify một handler không gây reload/restart lặp không cần thiết.
- [ ] `flush_handlers` chỉ dùng ở ranh giới thực sự cần, tránh phá vỡ cơ chế gom thay đổi.
- [ ] Đã cân nhắc lỗi giữa task và giai đoạn handler, cũng như tác động của `force_handlers`.
- [ ] Check mode/diff đã được sử dụng trong phạm vi module hỗ trợ; không xem mô phỏng là bằng chứng chạy thật.
- [ ] Đã xác minh trạng thái dịch vụ và log sau khi handler thực thi.
- [ ] Không để secret xuất hiện trong thông báo, debug, diff hoặc log handler.

**Ghi nhớ:** Handler biến sự kiện **task đã changed** thành một hành động theo sau như reload hoặc restart. Dùng `notify` đúng cách, hiểu việc gom thông báo theo host, sắp xếp handler có chủ đích và kiểm soát luồng lỗi giúp playbook chỉ thực hiện các thao tác dịch vụ cần thiết, giảm gián đoạn và giữ cấu hình nhất quán trên nhiều máy.

