# Sử dụng meta: flush_handlers khi cần áp dụng cấu hình sớm

## 1. Khi nào cần flush handler sớm?

Ansible handlers là các task đặc biệt thường được gọi khi một task khác báo **changed** và gửi thông báo qua `notify`. Cơ chế này rất hữu ích cho các thao tác chỉ cần thực hiện khi cấu hình thay đổi, chẳng hạn reload dịch vụ sau khi ghi file hoặc restart một daemon sau khi cài plugin.

Theo luồng thông thường, handler được Ansible xử lý tại các checkpoint của play, sau những phần task tương ứng. Vì vậy, task vừa thay đổi cấu hình có thể kết thúc trong khi dịch vụ chưa reload. Nếu những task kế tiếp cần sử dụng cấu hình mới ngay trong cùng play, có thể đặt:

```yaml
- name: Áp dụng các handler đã được thông báo ngay tại đây
  ansible.builtin.meta: flush_handlers
```

`ansible.builtin.meta: flush_handlers` yêu cầu Ansible chạy **các handler đang chờ được thông báo** tại vị trí này. Đây là một điểm đồng bộ có chủ đích giữa “đã ghi cấu hình” và “dịch vụ đã xử lý cấu hình”. Ví dụ: cập nhật file cấu hình Nginx → flush handler reload Nginx → gọi health endpoint để xác minh → tiếp tục các bước triển khai phụ thuộc vào cấu hình mới.

Sau bài học, người học có thể:

- Giải thích vì sao handler không chạy ngay sau task gửi `notify`.
- Phân biệt checkpoint handler tự động với checkpoint chủ động bằng `meta: flush_handlers`.
- Đặt flush đúng vị trí trong chuỗi task và dự đoán các handler nào sẽ chạy.
- Hiểu cơ chế gộp thông báo, thứ tự handler, nhiều lần flush và tương tác với `serial`.
- Xử lý an toàn khi task thất bại, handler bị bỏ qua hoặc cần `force_handlers`.
- Thiết kế playbook có kiểm tra sau reload/restart và tránh flush quá thường xuyên.

**Nguyên tắc:** chỉ flush khi một bước tiếp theo thật sự cần dịch vụ đã áp dụng cấu hình mới. Flush quá sớm hoặc quá nhiều có thể làm dịch vụ reload/restart nhiều lần, tăng thời gian triển khai và tạo thêm điểm gián đoạn.

## 2. Cách Ansible tiếp nhận notify và xếp hàng handler

### 2.1. Handler chỉ được thông báo khi task báo changed

Ví dụ:

```yaml
---
- name: Cập nhật cấu hình dịch vụ
  hosts: app
  become: true
  tasks:
    - name: Ghi cấu hình ứng dụng
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example-app/app.conf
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

Khi template tạo hoặc thay đổi nội dung/metadata được quản lý, task báo `changed` và gửi thông báo. Ansible đưa handler tương ứng vào hàng đợi. Nếu tệp đã đúng trạng thái và task báo `ok`, handler không được thông báo và sẽ không chạy chỉ vì nó được khai báo trong phần `handlers`.

Một handler có thể nhận thông báo từ nhiều task:

```yaml
tasks:
  - name: Cập nhật tệp cấu hình chính
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example-app/app.conf
    notify: Restart example app

  - name: Cập nhật danh sách module
    ansible.builtin.copy:
      src: files/modules.list
      dest: /etc/example-app/modules.list
    notify: Restart example app
```

Nếu cả hai task báo `changed` trước cùng một lần xử lý handler, handler `Restart example app` thông thường chỉ được chạy **một lần trên host đó trong checkpoint ấy**. Cơ chế này gộp nhiều thay đổi cần cùng một hành động áp dụng cấu hình.

### 2.2. Luồng hoạt động

```mermaid
flowchart TD
    A["Task thay đổi tài nguyên"]
    B{"Task báo changed?"}
    C["Không notify"]
    D["Đưa handler vào hàng đợi của host"]
    E["Tiếp tục task bình thường"]
    F{"Đến checkpoint handler?"}
    G["Handler đang chờ được chạy"]
    H["Dịch vụ reload/restart hoặc hành động áp dụng"]
    I["Tiếp tục phần play kế tiếp"]
    A --> B
    B -- "Không" --> C --> E
    B -- "Có" --> D --> E
    E --> F
    F -- "Chưa, nếu có flush sớm" --> E
    F -- "Có" --> G --> H --> I
```

Hàng đợi handler được quản lý theo host. Nếu `web01` thay đổi file còn `web02` không thay đổi, chỉ `web01` có handler được notify. Điều này quan trọng khi play chạy trên nhiều host: không phải mọi host đều nhất thiết reload dịch vụ ở cùng một thời điểm.

## 3. Các checkpoint handler tự động trong play

Trong một play thông thường, Ansible xử lý handler ở những điểm chính sau:

1. Sau khi các `pre_tasks` hoàn tất.
2. Sau khi phần `roles` và `tasks` hoàn tất.
3. Sau khi `post_tasks` hoàn tất.

Các phần này tạo checkpoint để handler được notify trong từng giai đoạn có thể chạy trước khi play tiếp tục. Các handler cũng có thể được xử lý sớm hơn tại vị trí `meta: flush_handlers` xuất hiện.

Ví dụ cấu trúc hợp lệ:

```yaml
---
- name: Các giai đoạn trong một play
  hosts: app
  gather_facts: false
  pre_tasks:
    - name: Kiểm tra điều kiện đầu vào
      ansible.builtin.debug:
        msg: "pre_tasks"
  tasks:
    - name: Cập nhật file do Ansible quản lý
      ansible.builtin.copy:
        content: "setting=true\n"
        dest: /tmp/example-app-setting.conf
      notify: Apply example app configuration
  post_tasks:
    - name: Xác minh giai đoạn sau task
      ansible.builtin.debug:
        msg: "post_tasks"
  handlers:
    - name: Apply example app configuration
      ansible.builtin.debug:
        msg: "Handler được xử lý tại checkpoint"
```

Trong ví dụ đúng, task ở `tasks` notify handler. Handler sẽ được xử lý ở checkpoint sau phần `roles`/`tasks`, trước khi `post_tasks` chạy; sau đó Ansible còn checkpoint sau `post_tasks` nếu có handler mới được notify trong giai đoạn đó. Việc hiểu checkpoint giúp xác định có cần thêm flush thủ công hay không.

## 4. `meta: flush_handlers` làm gì?

### 4.1. Chạy các handler đang chờ ngay tại vị trí task meta

```yaml
tasks:
  - name: Ghi file cấu hình proxy
    ansible.builtin.template:
      src: templates/proxy.conf.j2
      dest: /etc/nginx/conf.d/proxy.conf
    notify: Reload Nginx

  - name: Chạy handler ngay sau khi cập nhật cấu hình
    ansible.builtin.meta: flush_handlers

  - name: Kiểm tra endpoint sau reload
    ansible.builtin.uri:
      url: http://127.0.0.1/health
      status_code: 200
```

Nếu template báo `changed`, `Reload Nginx` được đưa vào hàng đợi. Task meta yêu cầu chạy handler đã chờ **trước khi** Ansible thực hiện task kiểm tra HTTP. Nếu template không thay đổi, hàng đợi rỗng và việc flush không khiến handler chạy.

`flush_handlers` không phải lệnh “chạy tất cả handler đã khai báo”. Nó chỉ xử lý những handler đã được notify và đang chờ vào thời điểm đó. Một handler chưa từng được thông báo sẽ không chạy. Cũng không cần gọi flush nếu không có task tiếp theo phụ thuộc vào việc áp dụng thay đổi ngay.

### 4.2. Flush là checkpoint của hàng đợi, không phải gọi tên một handler

```yaml
- name: Yêu cầu xử lý mọi handler đang chờ
  ansible.builtin.meta: flush_handlers
```

Bạn không truyền tên handler vào `flush_handlers`. Nếu có ba handler đã được thông báo, Ansible xử lý tất cả handler đang chờ theo thứ tự định nghĩa handler, không phải thứ tự các task gửi thông báo. Cần thiết kế các handler không phụ thuộc một thứ tự ngẫu nhiên dựa trên thứ tự notify.

Nếu chỉ muốn một dịch vụ được reload sớm, hãy đặt điểm flush sau task liên quan. Tuy vậy, nếu trước đó một task khác đã notify handler cho dịch vụ khác, **handler đó cũng nằm trong hàng đợi và sẽ được xử lý tại cùng lần flush**. Vì vậy, hãy quản lý rõ thời điểm notify và không dùng flush như cơ chế gọi riêng một handler.

### 4.3. Sau flush, handler có thể được notify lại

Một host có thể chạy cùng handler nhiều lần trong một play nếu handler được notify, được flush, rồi một thay đổi mới lại notify handler và đến checkpoint tiếp theo:

```yaml
tasks:
  - name: Cập nhật cấu hình giai đoạn một
    ansible.builtin.copy:
      content: "stage=one\n"
      dest: /tmp/example-stage.conf
    notify: Apply stage

  - name: Áp dụng giai đoạn một trước bước kiểm tra
    ansible.builtin.meta: flush_handlers

  - name: Cập nhật nội dung giai đoạn hai
    ansible.builtin.copy:
      content: "stage=two\n"
      dest: /tmp/example-stage.conf
    notify: Apply stage

  - name: Áp dụng giai đoạn hai
    ansible.builtin.meta: flush_handlers

handlers:
  - name: Apply stage
    ansible.builtin.debug:
      msg: "Áp dụng thay đổi đã được thông báo"
```

Nếu hai task copy đều báo `changed` thì handler có thể chạy ở cả hai lần flush. Đây là hành vi có chủ đích khi từng giai đoạn cần được áp dụng trước khi bước tiếp theo bắt đầu. Tuy nhiên, nếu reload dịch vụ tốn kém hoặc gây gián đoạn, hãy cân nhắc gộp thay đổi rồi flush một lần.

## 5. Ví dụ thực tế: cập nhật cấu hình, reload sớm, rồi health check

Giả sử nhóm vận hành sở hữu một file cấu hình drop-in của Nginx và cần xác nhận dịch vụ hoạt động sau khi thay đổi. Địa chỉ kiểm tra là loopback để kiểm tra dịch vụ tại từng host, không mở endpoint ra Internet.

**Cấu trúc dự án:**

```text
ansible-project/
├── inventory.ini
├── site.yml
└── templates/
    └── app-proxy.conf.j2
```

**`templates/app-proxy.conf.j2`:**

```nginx
server {
    listen 8080;
    server_name _;

    location /health {
        default_type text/plain;
        return 200 "ready";
    }
}
```

**`site.yml`:**

```yaml
---
- name: Triển khai cấu hình Nginx và xác minh trước các bước tiếp theo
  hosts: web
  become: true
  gather_facts: false
  serial: 1

  tasks:
    - name: Bảo đảm thư mục drop-in tồn tại
      ansible.builtin.file:
        path: /etc/nginx/conf.d
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render cấu hình proxy cho host hiện tại
      ansible.builtin.template:
        src: templates/app-proxy.conf.j2
        dest: /etc/nginx/conf.d/app-proxy.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Reload Nginx

    - name: Áp dụng thay đổi được thông báo trước khi kiểm tra
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra health endpoint sau reload
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        status_code: 200
        return_content: true
      register: health_check
      retries: 5
      delay: 2
      until: health_check.status == 200

    - name: Ghi nhận nội dung trả về
      ansible.builtin.assert:
        that:
          - health_check.content | trim == 'ready'

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Playbook giả định:

- Managed node đã cài Nginx, service `nginx` tồn tại và cấu trúc `conf.d` được Nginx include.
- Cấu hình gốc của Nginx hợp lệ; file mới không xung đột với server block khác.
- Nginx đã chạy trước khi handler reload; lệnh `state: reloaded` có ý nghĩa với service đang hoạt động.
- Host có quyền ghi thư mục, quyền sudo và Ansible có thể kết nối.

Trong môi trường thật, nên thêm bước validate cấu hình Nginx (`nginx -t`) **trước khi handler reload**, chẳng hạn dùng `validate` của `template` với lệnh kiểm tra phù hợp với cấu trúc Nginx trên host. Health check chỉ nên chạy sau handler, vì đó mới là lúc dịch vụ được yêu cầu nạp file vừa ghi. `serial: 1` làm cho ví dụ xử lý từng host theo batch một máy; nó không đảm bảo toàn bộ fleet được cập nhật đồng thời.

### Trình tự của playbook

| Bước | Điều xảy ra | Hệ quả |
| --- | --- | --- |
| Tạo thư mục | Task `file` bảo đảm `conf.d` tồn tại | Nếu không thay đổi, không có handler |
| Render template | Tệp mới được tạo hoặc cập nhật | Chỉ khi `changed` thì notify `Reload Nginx` |
| Flush | Ansible xử lý handler đang chờ trên host | Nginx reload trước khi task tiếp theo chạy |
| Health check | `uri` gọi endpoint cục bộ | Phát hiện lỗi dịch vụ/cấu hình đã áp dụng |
| Assert | Kiểm tra nội dung trả về | Đảm bảo endpoint không chỉ trả status 200 mà còn đúng nội dung |

Nếu lần chạy thứ hai không thay đổi file, handler không được notify và flush không reload Nginx. Health check vẫn chạy để xác minh dịch vụ hiện tại. Đây là cách dùng handler idempotent: chỉ áp dụng lại cấu hình khi nội dung thay đổi, nhưng vẫn có thể xác nhận sức khỏe sau đó.

## 6. Thứ tự và phạm vi handler

### 6.1. Thứ tự thực thi handler là thứ tự định nghĩa

Khi nhiều handler đang chờ trên cùng host, Ansible chạy chúng theo **thứ tự chúng được định nghĩa trong danh sách handlers**, không phải theo thứ tự notify. Ví dụ:

```yaml
handlers:
  - name: Validate dependent service
    ansible.builtin.command: /usr/local/bin/check-dependent-config
    changed_when: false

  - name: Restart dependent service
    ansible.builtin.service:
      name: dependent-service
      state: restarted
```

Nếu hai handler được notify, handler kiểm tra sẽ chạy trước restart vì vị trí định nghĩa. Hãy tổ chức danh sách theo quan hệ phụ thuộc nếu thiết kế đó an toàn. Trong nhiều trường hợp, bước kiểm tra nên là **task thường trước flush** để nếu validation thất bại thì handler restart chưa chạy.

### 6.2. Một handler nhận notify từ nhiều tên qua `listen`

Có thể gom nhiều thông báo vào một topic:

```yaml
tasks:
  - name: Cập nhật tệp ứng dụng
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example-app/app.conf
    notify: restart application stack

handlers:
  - name: Restart example app
    ansible.builtin.service:
      name: example-app
      state: restarted
    listen: restart application stack

  - name: Refresh application proxy
    ansible.builtin.service:
      name: example-proxy
      state: reloaded
    listen: restart application stack
```

`listen` cho phép nhiều handler đăng ký cùng một topic. Khi task notify topic và báo `changed`, các handler lắng nghe topic đó có thể được xếp hàng. Một lần flush có thể xử lý cả hai; thứ tự chạy phụ thuộc vị trí định nghĩa. Dùng topic tên rõ ràng, tránh đăng ký quá nhiều handler không liên quan vào một topic chung.

### 6.3. Host độc lập, batch và `serial`

Handlers được xếp hàng theo host. Khi dùng `serial`, mỗi batch có tập host riêng; handler được xử lý tại các checkpoint của batch hiện tại trước khi Ansible chuyển sang batch kế tiếp. Ví dụ `serial: 1`:

```text
Batch 1: web01
  cập nhật file -> notify -> flush/reload -> health check

Batch 2: web02
  cập nhật file -> notify -> flush/reload -> health check

Batch 3: web03
  cập nhật file -> notify -> flush/reload -> health check
```

Mỗi host có kết quả riêng. Nếu `web02` không thay đổi file, không có reload tại host đó, dù `web01` vừa reload. Không nên dùng handler như một bộ điều phối toàn cụm; cần hệ thống orchestration/rolling deploy phù hợp nếu có yêu cầu đồng bộ hoặc failover giữa các máy.

## 7. Thất bại trước hoặc sau flush

### 7.1. Task lỗi trước checkpoint

Theo mặc định, nếu một host gặp task failed, các task tiếp theo của host đó thường không chạy; handler đã được notify trước đó **có thể không được xử lý**. Điều này quan trọng khi playbook vừa sửa file cấu hình, sau đó một task kiểm tra khác lỗi trước lúc handler được flush: file có thể đã thay đổi trên đĩa nhưng dịch vụ chưa reload.

Ví dụ:

```yaml
tasks:
  - name: Ghi file cấu hình
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example-app/app.conf
    notify: Restart example app

  - name: Kiểm tra điều kiện nghiệp vụ
    ansible.builtin.command: /usr/local/bin/verify-upstream
    changed_when: false
```

Nếu task kiểm tra lỗi, host có thể dừng trước checkpoint mặc định. Khi thiết kế cần tránh trạng thái file đã đổi nhưng dịch vụ còn chạy cấu hình cũ, hãy:

- Validate nội dung mới **trước khi thay file** nếu module hỗ trợ.
- Dùng flush tại vị trí thích hợp ngay sau các task chuẩn bị thành công.
- Có health check và phương án rollback khi reload hoặc kiểm tra hậu triển khai lỗi.

Không nên flush trước khi một bước validate bắt buộc hoàn tất; flush sẽ áp dụng tất cả handler đang chờ, có thể khiến dịch vụ nạp cấu hình sai.

### 7.2. `force_handlers` và giới hạn

Có thể yêu cầu handler tiếp tục chạy ngay cả khi host có task thất bại trước đó bằng:

```yaml
- name: Play có chính sách chạy handler sau lỗi task
  hosts: web
  force_handlers: true
  tasks:
    # tasks và handlers
```

`force_handlers` có thể hữu ích nếu một thay đổi được notify trước khi task khác lỗi và handler vẫn cần thực hiện để đưa dịch vụ về trạng thái nhất quán. Tuy nhiên, nó **không chữa lỗi** và không có nghĩa mọi handler luôn chạy bất kể host không kết nối được. Nếu host unreachable, Ansible không thể thực thi handler từ xa trên host đó.

Chỉ bật force khi handler có thể chạy an toàn sau lỗi. Một task notify “reload config” nhưng cấu hình chưa validate có thể khiến dịch vụ hỏng hơn nếu force handler thực hiện sau lỗi kiểm tra. Ưu tiên thứ tự task và validate trước.

### 7.3. Lỗi tại chính handler

Nếu handler reload/restart thất bại, host báo lỗi tại handler và task kế tiếp của host thường không tiếp tục. Health check sau flush chỉ chạy khi handler hoàn tất. Cần đọc output handler, log dịch vụ và kiểm tra cấu hình, sau đó xử lý rollback hoặc sửa lỗi có kiểm soát.

Nếu handler chạy ở một checkpoint tự động hoặc flush thủ công, bản chất lỗi handler vẫn giống nhau: **lệnh áp dụng cấu hình thất bại**. Không nên bỏ qua bằng `ignore_errors` nếu dịch vụ chưa thực sự hoạt động.

## 8. Quy tắc thiết kế khi dùng flush_handlers

| Nên làm | Tránh |
| --- | --- |
| Flush sau khi một nhóm thay đổi liên quan hoàn thành và đã validate | Flush sau từng dòng hoặc từng file nếu các thay đổi có thể gộp |
| Đặt health check ngay sau flush khi bước sau phụ thuộc dịch vụ mới | Giả định task template thành công có nghĩa dịch vụ đã nạp cấu hình |
| Đảm bảo handler idempotent hoặc có hành vi lặp an toàn | Restart dịch vụ nhiều lần cho cùng một batch thay đổi |
| Dùng handler name/topic rõ nghĩa | Dùng một topic quá rộng khiến flush tác động nhiều dịch vụ không liên quan |
| Xem xét handler queue trên từng host và từng batch | Giả định flush trên một host áp dụng cho toàn bộ fleet |
| Validate trước reload/restart khi có thể | Dùng `force_handlers` để vượt qua một lỗi validation chưa được xử lý |
| Giữ một nguồn sự thật cho file cấu hình | Để agent khác ghi file sau khi Ansible đã flush |

**Một flush có thể chạy nhiều handler** đang chờ từ nhiều task, và handler có thể chạy lại ở checkpoint sau nếu được notify lại sau lần flush trước. Hãy xem flush như một điểm áp dụng cấu hình có chủ đích, không phải một câu lệnh gọi dịch vụ tùy tiện.

## 9. Chẩn đoán và kiểm tra luồng handler

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Task template `changed` nhưng handler không chạy ngay | Đang chờ checkpoint mặc định hoặc chưa tới lệnh flush | Kiểm tra thứ tự task và các checkpoint của play |
| Flush chạy nhưng không có handler | Không có task báo `changed`/notify hoặc handler name/topic không khớp | Kiểm tra task result, `notify`, tên handler, `listen` |
| Handler chạy hai lần | Được notify lại sau lần flush đầu hoặc có hai checkpoint độc lập | Tìm các task notify, số lần flush và trạng thái từng task |
| Handler chạy theo thứ tự khác notify | Ansible thực thi theo thứ tự định nghĩa handler | Sắp xếp `handlers` theo trình tự cần thiết |
| Task sau flush vẫn thấy dịch vụ cũ | Handler không reload thành công hoặc dịch vụ nạp nguồn file khác | Đọc handler result, service logs, cấu hình include |
| Một host không chạy handler sau lỗi | Host đã failed hoặc unreachable trước checkpoint | Đọc recap, lỗi task và cân nhắc `force_handlers` chỉ khi an toàn |
| Flush làm reload dịch vụ không liên quan | Có handler khác cũng đang chờ trên host | Kiểm tra toàn bộ notify trước checkpoint, chia giai đoạn rõ hơn |
| Handler không được gọi do handler name động sai | Biến dùng trong handler name không có/khác lúc tải | Dùng tên/topic ổn định và kiểm tra biến ở lúc Ansible nạp handlers |

Các lệnh hỗ trợ quan sát:

```bash
# Kiểm tra cú pháp
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem task và handler có thể được liệt kê
ansible-playbook -i inventory.ini site.yml --list-tasks

# Chạy giới hạn host thử nghiệm để xem notify/handler
ansible-playbook -i inventory.ini site.yml --limit web01 -v

# Mô phỏng trước, nếu các module có hỗ trợ check mode
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

`--list-tasks` hữu ích để kiểm tra cấu trúc nhưng không thay thế runtime; handler có thể không xuất hiện như một task bình thường trong thứ tự liệt kê dự kiến vì nó được kích hoạt theo notify. `--check` có thể mô phỏng task thay đổi, nhưng không phải mọi module/service handler đều hỗ trợ dự đoán chính xác. Diff có thể tiết lộ nội dung cấu hình; bảo vệ log và sử dụng `no_log`/`diff: false` khi cần.

## 10. Bài tập tự kiểm tra

**Câu 1.** Một task template báo `changed` và notify `Reload app`. Vì sao task kế tiếp chưa chắc chạy sau khi dịch vụ đã reload?

**Câu 2.** Viết một task meta để chạy handler đang chờ ngay trước health check.

**Câu 3.** Hai task cùng notify một handler trước một lần flush. Handler thường chạy bao nhiêu lần trên mỗi host? Điều gì thay đổi nếu có lần notify mới sau flush?

**Câu 4.** Có handler H1 và H2 cùng đang chờ, nhưng H2 được notify trước H1. Ansible chạy theo thứ tự nào?

**Câu 5.** Tại sao `flush_handlers` có thể chạy một handler khác mà bạn không định gọi ở vị trí đó?

**Câu 6.** Khi một task lỗi sau khi notify handler, handler có chắc chạy không? `force_handlers` giải quyết trường hợp nào và không giải quyết được trường hợp nào?

**Câu 7.** Vì sao cần validate file cấu hình trước flush thay vì dựa vào health check sau reload?

**Câu 8.** Trong play có `serial: 1` với ba host, handler queue được xử lý thế nào qua các batch?

**Gợi ý đáp án:** (1) Handler được xếp hàng và chỉ chạy ở checkpoint tiếp theo hoặc khi flush; task sau có thể chạy trước nó. (2) `ansible.builtin.meta: flush_handlers`. (3) Thông thường một lần trong cùng chu kỳ flush trên host; nếu notify lại sau flush, có thể chạy ở checkpoint sau. (4) Thứ tự định nghĩa handler. (5) Flush chạy toàn bộ handler đã notify và đang chờ trên host, không nhận tên handler. (6) Mặc định host failed có thể bỏ qua handler; `force_handlers` yêu cầu chạy handler sau lỗi task nhưng không thể chạy trên host unreachable và có thể nguy hiểm nếu cấu hình chưa validate. (7) Validate trước giúp ngăn dịch vụ nạp cấu hình sai; health check chỉ phát hiện hậu quả sau khi đã áp dụng. (8) Mỗi batch xử lý handler ở checkpoint của batch đó trước khi chuyển tiếp; host khác có hàng đợi riêng.

## Tài liệu tham khảo

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — ansible.builtin.meta module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Playbook strategies and task execution](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
