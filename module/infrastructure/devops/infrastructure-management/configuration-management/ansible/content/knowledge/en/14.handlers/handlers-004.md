# Dùng listen để gom các phản ứng theo chủ đề trong Ansible

## 1. Bài toán: nhiều thay đổi, một phản ứng vận hành

Một playbook có thể cập nhật nhiều file cấu hình cùng thuộc một dịch vụ. Ví dụ Nginx có file cấu hình chính, virtual host và file giới hạn kết nối. Khi một hoặc nhiều file thay đổi, dịch vụ thường chỉ cần **reload một lần** sau khi tất cả file đã được triển khai.

Nếu mỗi task tự gọi module service để reload, dịch vụ có thể bị reload nhiều lần trong một play. Điều này kéo dài thời gian triển khai và tạo những lần chuyển trạng thái không cần thiết. Ansible dùng **handler** để gom các phản ứng chỉ cần thực hiện khi task báo trạng thái `changed`.

Keyword **`listen`** cho phép một hoặc nhiều handler đăng ký lắng nghe cùng một **topic**. Task chỉ cần `notify` topic đó; tất cả handler lắng nghe topic được đưa vào hàng đợi. Tên nội bộ của từng handler mô tả hành động cụ thể, còn topic biểu đạt sự kiện hoặc nhóm thay đổi.

Bài học thuộc chương **Handlers** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kỹ thuật này giúp nối thao tác file/template, module, biến Jinja2, roles/collections và kiểm tra thay đổi thành một chuỗi triển khai có thể dự đoán. Mô-đun hướng tới vận hành cấu hình hạ tầng nhất quán; vì vậy việc gom phản ứng và tránh restart thừa là kỹ năng quan trọng.

Sau bài học, bạn có thể:

1. Phân biệt tên handler và topic trong `listen`.
2. Dùng một `notify` để kích hoạt nhiều handler cùng chủ đề.
3. Hiểu thời điểm handler chạy, cơ chế gộp thông báo và thứ tự khai báo.
4. Dùng `meta: flush_handlers` khi task sau phụ thuộc handler đã chạy.
5. Tổ chức topic ổn định trong playbook và roles, tránh xung đột tên.
6. Hiểu tác động của loop, điều kiện và lỗi host đến handler đã được thông báo.

## 2. Handler hoạt động như thế nào?

Một **task thông thường** chạy theo thứ tự trong playbook. Một **handler** là task đặc biệt được khai báo dưới khóa `handlers` và chỉ được đưa vào hàng đợi khi task gửi `notify` tương ứng sau khi báo trạng thái `changed`.

```mermaid
flowchart TD
    A["Task triển khai cấu hình"] --> B{"Task báo changed?"}
    B -->|"Không: ok hoặc skipped"| C["Không gửi notify"]
    B -->|"Có"| D["notify: topic"]
    D --> E["Đưa các handler listen topic vào hàng đợi"]
    E --> F["Tiếp tục task còn lại"]
    F --> G["Đến điểm flush handlers"]
    G --> H["Chạy handler đã notify theo thứ tự khai báo"]
```

Ví dụ tối giản:

```yaml
---
- name: Duy trì cấu hình web server
  hosts: web
  become: true
  tasks:
    - name: Triển khai file cấu hình Nginx
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
      notify: reload web service

  handlers:
    - name: Reload Nginx sau khi cấu hình thay đổi
      ansible.builtin.service:
        name: nginx
        state: reloaded
      listen: reload web service
```

`notify: reload web service` gửi **topic** tên `reload web service`. Handler có tên `Reload Nginx sau khi cấu hình thay đổi` và đăng ký lắng nghe topic đó. Nếu template không làm thay đổi nội dung file, task thông thường báo `ok` và không phát sinh thông báo mới. Nếu file thay đổi, Ansible đưa handler vào hàng đợi và chạy tại điểm flush phù hợp.

**Tên handler và topic không phải cùng một khái niệm.** Task có thể notify trực tiếp tên handler, hoặc notify một topic mà nhiều handler cùng lắng nghe. Khi dùng topic, task không cần biết nội bộ có bao nhiêu handler.

## 3. Gom nhiều handler bằng một listen topic

Một sự kiện cấu hình có thể yêu cầu nhiều phản ứng. Ví dụ: reload Nginx, làm mới agent giám sát và ghi nhận sự kiện triển khai. Ta có thể gom chúng bằng một topic:

```yaml
---
- name: Triển khai cấu hình web và làm mới dịch vụ liên quan
  hosts: web
  become: true
  tasks:
    - name: Triển khai cấu hình Nginx chính
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: '0644'
      notify: web_configuration_changed

    - name: Triển khai cấu hình virtual host
      ansible.builtin.template:
        src: site.conf.j2
        dest: /etc/nginx/conf.d/site.conf
        mode: '0644'
      notify: web_configuration_changed

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
      listen: web_configuration_changed

    - name: Refresh monitoring agent
      ansible.builtin.service:
        name: monitoring-agent
        state: reloaded
      listen: web_configuration_changed

    - name: Record configuration event
      ansible.builtin.debug:
        msg: "Cấu hình web đã thay đổi trên {{ inventory_hostname }}"
      listen: web_configuration_changed
```

Khi một task notify `web_configuration_changed`, cả ba handler đều được đưa vào hàng đợi. Điều này rất hữu ích khi nhiều thành phần cần phản ứng với cùng sự kiện. Tuy nhiên, topic chỉ là cơ chế **gom thông báo**, không phải workflow engine để bảo đảm quan hệ phụ thuộc giữa các handler.

Ví dụ trên chỉ minh họa topic. Trong hệ thống thật, không nên reload agent giám sát nếu thay đổi Nginx không liên quan tới nó; hãy thiết kế topic theo đúng ngữ nghĩa và phạm vi phản ứng.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `notify` | Sự kiện nào cần phản ứng? | `web_configuration_changed` |
| `listen` | Handler nào quan tâm sự kiện? | `listen: web_configuration_changed` |
| Handler `name` | Hành động cụ thể là gì? | `Reload Nginx` |
| Module và tham số | Hành vi kỹ thuật thực tế | `service: name=nginx, state=reloaded` |

Topic nên ngắn, ổn định và mô tả một sự kiện rõ nghĩa, ví dụ `nginx_configuration_changed`, `tls_certificate_rotated` hoặc `application_binary_updated`. Tránh các topic quá chung như `restart` hoặc `changed`.

## 4. Listen tách sự kiện khỏi tên handler

Giả sử role ứng dụng có handler:

```yaml
handlers:
  - name: Restart app-api service
    ansible.builtin.service:
      name: app-api
      state: restarted
    listen: application_configuration_changed
```

Task gửi topic:

```yaml
tasks:
  - name: Triển khai cấu hình app-api
    ansible.builtin.template:
      src: app-api.yml.j2
      dest: /etc/app-api/config.yml
    notify: application_configuration_changed
```

Task không cần biết tên handler `Restart app-api service`. Nếu sau này bổ sung handler làm mới cache, topic vẫn có thể giữ nguyên:

```yaml
handlers:
  - name: Restart app-api service
    ansible.builtin.service:
      name: app-api
      state: restarted
    listen: application_configuration_changed

  - name: Refresh app-api proxy
    ansible.builtin.service:
      name: app-api-proxy
      state: reloaded
    listen: application_configuration_changed
```

Khi task notify `application_configuration_changed`, cả hai handler được thông báo. Cách này giúp các role giao tiếp bằng **sự kiện** thay vì phụ thuộc tên nội bộ.

### Listen topic không hỗ trợ templating

Tên handler có thể chứa biến theo quy tắc templating của Ansible, nhưng **`listen` topic không được template**. Hãy dùng một chuỗi literal ổn định:

```yaml
listen: application_configuration_changed
```

Không dùng:

```yaml
listen: "{{ application_name }}_configuration_changed"
```

Nếu tên service thay đổi theo host, giữ topic là chuỗi tĩnh và đặt biến ở tham số module:

```yaml
handlers:
  - name: Restart application service
    ansible.builtin.service:
      name: "{{ application_service_name }}"
      state: restarted
    listen: application_configuration_changed
```

Như vậy topic ổn định, còn `application_service_name` được lấy theo biến của host. Bảo đảm biến đã tồn tại trước khi handler cần chạy.

## 5. Một task có thể notify nhiều topic

`notify` chấp nhận một tên handler/topic hoặc một danh sách:

```yaml
- name: Triển khai cấu hình ứng dụng
  ansible.builtin.template:
    src: app.yml.j2
    dest: /etc/app/app.yml
  notify:
    - application_configuration_changed
    - application_secrets_reference_changed
```

Ví dụ giả định cả hai topic đã có handler lắng nghe trong cùng play. Task chỉ phát thông báo; nó không cần biết topic sẽ kích hoạt những hành động nào.

Một handler cũng có thể lắng nghe một topic được nhiều task sử dụng:

```yaml
handlers:
  - name: Reload reverse proxy
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web_stack_changed

  - name: Refresh application cache
    ansible.builtin.command:
      cmd: /usr/local/bin/app-cache refresh
    changed_when: false
    listen: web_stack_changed

  - name: Record web stack event
    ansible.builtin.debug:
      msg: "Web stack configuration changed"
    listen: web_stack_changed
```

Đoạn trên minh họa cơ chế topic; các lệnh phải tồn tại và đúng với môi trường thật. `changed_when: false` chỉ phù hợp nếu thao tác refresh được xem như bước không cần báo trạng thái thay đổi; nếu nó thực sự thay đổi trạng thái có ý nghĩa, phải báo changed đúng với thực tế.

## 6. Handler chạy lúc nào và theo thứ tự nào?

Mặc định, handler chạy tại các điểm flush sau khi một section của play hoàn tất. Thông thường:

1. Handler được notify trong `pre_tasks` được flush sau section `pre_tasks`.
2. Handler được notify trong section `roles`/`tasks` được flush sau section này.
3. Handler được notify trong `post_tasks` được flush sau `post_tasks`.

Nếu một handler nhận nhiều thông báo trước cùng điểm flush, nó chỉ chạy **một lần** tại điểm đó. Nếu handler được notify lại sau một lần flush đã hoàn thành, nó có thể chạy thêm lần nữa tại điểm flush sau.

### Thứ tự khai báo quyết định thứ tự thực thi

```yaml
tasks:
  - name: Triển khai hai file liên quan
    ansible.builtin.copy:
      src: "{{ item.src }}"
      dest: "{{ item.dest }}"
    loop:
      - src: files/a.conf
        dest: /etc/app/a.conf
      - src: files/b.conf
        dest: /etc/app/b.conf
    notify:
      - Reload app service
      - Refresh app cache

handlers:
  - name: Refresh app cache
    ansible.builtin.command:
      cmd: /usr/local/bin/app-cache refresh
    changed_when: false

  - name: Reload app service
    ansible.builtin.service:
      name: app
      state: reloaded
```

Khi task loop báo changed, cả hai handler được thông báo. Thứ tự chạy là **Refresh app cache trước**, sau đó **Reload app service**, vì chúng được khai báo theo thứ tự trong `handlers`. Thứ tự liệt kê trong `notify` không quyết định thứ tự thực thi. Nếu nghiệp vụ cần thứ tự phụ thuộc, hãy sắp xếp phần `handlers` phù hợp hoặc dùng task tường minh và `meta: flush_handlers` tại vị trí cần thiết.

### Một handler được notify nhiều lần vẫn chỉ chạy một lần

```yaml
tasks:
  - name: Triển khai cấu hình Nginx chính
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: reload web service

  - name: Triển khai virtual host
    ansible.builtin.template:
      src: site.conf.j2
      dest: /etc/nginx/conf.d/site.conf
    notify: reload web service

  - name: Triển khai cấu hình TLS
    ansible.builtin.template:
      src: tls.conf.j2
      dest: /etc/nginx/conf.d/tls.conf
    notify: reload web service

handlers:
  - name: Reload Nginx sau khi các file cấu hình thay đổi
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: reload web service
```

Nếu một hoặc cả ba file thay đổi, handler reload chỉ chạy một lần tại điểm flush gần nhất. Nếu không file nào thay đổi, không có thông báo mới và handler không chạy.

### Một item loop thay đổi có thể kích hoạt tất cả handler cùng topic

```yaml
- name: Triển khai file cấu hình dịch vụ
  ansible.builtin.template:
    src: "{{ item }}.j2"
    dest: "/etc/systemd/system/{{ item }}.service"
  loop:
    - api
    - worker
  notify: restart application services

handlers:
  - name: Restart API
    ansible.builtin.service:
      name: api
      state: restarted
    listen: restart application services

  - name: Restart worker
    ansible.builtin.service:
      name: worker
      state: restarted
    listen: restart application services
```

Nếu **bất kỳ item nào** trong task loop báo `changed`, trạng thái tổng thể task được đánh dấu changed và topic được notify. Kết quả là **tất cả handler lắng nghe topic** có thể chạy, kể cả khi chỉ file `api` thay đổi mà `worker` không thay đổi. Đây là hành vi ở cấp task, không phải cơ chế tự giữ ngữ cảnh item cho từng handler.

Nếu cần handler chỉ tác động dịch vụ có file tương ứng thay đổi, hãy tách task và topic theo từng dịch vụ hoặc thiết kế cấu trúc task phù hợp. Không giả định listen topic tự lọc theo item.

## 7. Dùng meta: flush_handlers để chạy sớm

Nếu task tiếp theo phụ thuộc vào dịch vụ đã reload, có thể yêu cầu Ansible chạy các handler đang chờ tại vị trí cụ thể:

```yaml
---
- name: Cập nhật cấu hình và kiểm tra Nginx sau reload
  hosts: web
  become: true
  tasks:
    - name: Triển khai cấu hình Nginx
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: '0644'
      notify: reload web service

    - name: Chạy các handler đã được notify
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra endpoint sau reload
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
        return_content: false

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
      listen: reload web service
```

`ansible.builtin.meta: flush_handlers` yêu cầu Ansible thực thi ngay những handler đã được notify và đang chờ. Nó **không chạy tất cả handler** trong play; nếu chưa có thông báo nào thì không có handler nào được kích hoạt. Sau khi flush, handler có thể được notify lại từ task sau và chạy thêm lần nữa ở điểm flush tiếp theo.

Đoạn kiểm tra `127.0.0.1` chạy trên managed node hiện tại; đó là loopback của node, không phải control node. Endpoint `/health` chỉ là ví dụ và cần tồn tại trong ứng dụng thật.

**Nên flush sớm khi:**

- Task kế tiếp cần dịch vụ đã reload/restart.
- Muốn xác minh một thay đổi trước khi tiếp tục nhiều thay đổi khác.
- Play được chia thành các giai đoạn có checkpoint rõ ràng.

Không flush sau mỗi task chỉ để “chắc chắn handler chạy”: làm vậy mất lợi ích gom thay đổi và có thể tạo nhiều lần reload/restart không cần thiết.

## 8. Task thất bại sau notify: handler có chạy không?

Theo mặc định, nếu một task notify handler rồi task sau đó thất bại trên cùng host, Ansible thường **không chạy handler đang chờ** trên host đó. File trên đĩa có thể đã thay đổi nhưng dịch vụ vẫn chạy cấu hình cũ.

```yaml
tasks:
  - name: Triển khai cấu hình ứng dụng
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/app/app.conf
    notify: restart app

  - name: Kiểm tra điều kiện triển khai tiếp theo
    ansible.builtin.command:
      cmd: /usr/local/bin/app-preflight

handlers:
  - name: Restart app
    ansible.builtin.service:
      name: app
      state: restarted
    listen: restart app
```

Nếu `app-preflight` thất bại, handler có thể không chạy theo hành vi mặc định. Cần thiết kế chính sách lỗi rõ ràng.

Có thể dùng `force_handlers: true` ở play, tùy chọn `--force-handlers` hoặc thiết lập tương ứng trong `ansible.cfg` để yêu cầu chạy handler đã notify ngay cả khi có task thất bại. Tuy nhiên, **force handlers không bảo đảm chạy được khi host unreachable hoặc lỗi kết nối ngăn thực thi**; và nó cũng không tự làm cho file cấu hình sai trở thành hợp lệ.

Ví dụ:

```yaml
---
- name: Triển khai web config với chính sách handler được ép chạy
  hosts: web
  force_handlers: true
  tasks:
    - name: Triển khai cấu hình đã chuẩn bị
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
      notify: reload nginx
```

Đây chỉ minh họa vị trí của `force_handlers`. Với Nginx thật, nên kiểm tra cú pháp file đã render trước khi reload. Force handler là quyết định chính sách lỗi, không thay thế validator, rescue hay rollback.

## 9. Tên handler, phạm vi play và roles

Handler có phạm vi **toàn play**, kể cả khi được định nghĩa trong `handlers/main.yml` của role. Task từ role khác hoặc từ play có thể notify handler đã được nạp trong play đó.

### Tên handler cần duy nhất

Nếu nhiều handler cùng `name`, handler được nạp sau có thể che khuất handler nạp trước khi tra cứu theo tên. Điều này dễ xảy ra khi nhiều role đều đặt tên chung như `Restart service`.

Nên đặt tên có ngữ nghĩa và duy nhất:

- `Reload Nginx after web configuration update`
- `Reload HAProxy after backend configuration update`
- `Restart payment API after runtime settings change`

Khi cần chỉ rõ handler của role, có thể dùng dạng `role_name : handler_name` trong `notify`, với tên role và handler thực tế đã được nạp:

```yaml
- name: Notify handler được cung cấp bởi role nginx
  ansible.builtin.debug:
    msg: "Ví dụ minh họa cách định danh handler"
  notify: nginx : Reload Nginx after web configuration update
```

Với `listen`, thường nên ưu tiên topic ổn định để giao tiếp giữa roles, nhưng cần tránh topic chung chung khiến quá nhiều handler bị kích hoạt ngoài ý muốn.

### Thứ tự nạp handler

Handlers được thêm vào phạm vi play theo thứ tự:

1. Handler từ các role trong khóa `roles:`.
2. Handler khai báo trực tiếp ở phần `handlers:` của play.
3. Handler từ role được nạp tĩnh qua `import_role`.
4. Handler từ role được nạp động qua `include_role` sau khi task include đã chạy.

Vì thế, khi hai role khai báo tên handler trùng nhau, kết quả tra cứu phụ thuộc thứ tự nạp. Dùng tên duy nhất hoặc định danh role để tránh phụ thuộc vào chi tiết này.

### Ví dụ hai role cùng lắng nghe topic

```text
roles/
  nginx/
    tasks/main.yml
    handlers/main.yml
  monitoring/
    tasks/main.yml
    handlers/main.yml
site.yml
```

File `roles/nginx/handlers/main.yml`:

```yaml
---
- name: Reload Nginx after web configuration change
  ansible.builtin.service:
    name: nginx
    state: reloaded
  listen: web_stack_configuration_changed
```

File `roles/monitoring/handlers/main.yml`:

```yaml
---
- name: Refresh monitoring discovery after web configuration change
  ansible.builtin.service:
    name: monitoring-agent
    state: reloaded
  listen: web_stack_configuration_changed
```

Hai role cùng lắng nghe `web_stack_configuration_changed`. Khi một task đã được nạp notify topic này, các handler trong play đã đăng ký topic sẽ nhận thông báo. Đây là cách tạo hợp đồng sự kiện giữa các thành phần mà task không cần biết tên handler bên trong từng role.

**Phạm vi global có hệ quả quan trọng:** topic là giao diện chung của play. Nếu nhiều role dùng cùng một topic, phải thống nhất ý nghĩa và biết handler nào sẽ được kích hoạt. Không đặt topic chung chung như `restart` hoặc `changed`.

## 10. Chọn notify theo tên hay theo topic?

| Cách | Nội dung notify | Khi phù hợp |
| --- | --- | --- |
| Theo tên handler | `notify: Reload Nginx after config update` | Một hành động cụ thể, tên ổn định và chỉ cần một handler |
| Theo topic `listen` | `notify: web_stack_configuration_changed` | Nhiều handler cùng phản ứng một sự kiện hoặc cần tách giao diện sự kiện khỏi tên nội bộ |

Khi dùng topic, task chỉ biết `web_stack_configuration_changed`. Nếu thêm hoặc bỏ handler mà ý nghĩa sự kiện không đổi, task không cần sửa. Tuy nhiên, topic không biểu diễn quan hệ phụ thuộc thứ tự giữa handler. Nếu handler thứ hai chỉ được chạy khi handler thứ nhất thành công, hãy thiết kế các task tường minh sau khi kiểm tra điều kiện thay vì gom cả hai vào một topic rồi trông chờ thứ tự.

## 11. Những ngộ nhận thường gặp

**“Task thành công là handler chạy.”** Không đúng. Handler chỉ được notify khi task báo `changed`. Task báo `ok` không gửi thông báo mới.

**“Notify nhiều lần thì handler chạy nhiều lần.”** Không đúng trước cùng điểm flush. Một handler được notify nhiều lần vẫn chỉ chạy một lần tại điểm đó.

**“Thứ tự notify quyết định thứ tự chạy.”** Không đúng. Handler chạy theo thứ tự khai báo trong tập handler đã được nạp.

**“Listen thay thế hoàn toàn tên handler.”** Không đúng. Handler vẫn có `name` riêng; `listen` bổ sung topic mà handler lắng nghe.

**“Một topic chỉ được một handler lắng nghe.”** Không đúng. Nhiều handler có thể cùng lắng nghe một topic; tất cả handler phù hợp sẽ được đưa vào hàng đợi khi topic được notify.

**“Listen topic có thể dùng biến Jinja2.”** Không đúng. Topic không được templating. Hãy dùng chuỗi literal và đặt biến trong tham số module của handler.

**“Force handlers bảo đảm handler chạy dù host mất kết nối.”** Không đúng. Host unreachable có thể ngăn Ansible thực thi handler; cần đường phục hồi ngoài băng.

**“Handler trong role chỉ dùng được bên trong role.”** Không đúng. Handler được nạp vào phạm vi play; điều đó thuận lợi cho tái sử dụng nhưng cũng có rủi ro xung đột tên/topic.

## 12. Bài thực hành: gom phản ứng sau thay đổi Nginx

Tạo thư mục dự án:

```text
handler-lab/
├── inventory.ini
├── site.yml
└── templates/
    ├── nginx.conf.j2
    └── site.conf.j2
```

File `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
```

Các địa chỉ `192.0.2.x` chỉ dùng cho tài liệu. Thay bằng máy Linux thử nghiệm đã được cấp quyền trước khi thực thi.

File `site.yml`:

```yaml
---
- name: Duy trì cấu hình Nginx và gom phản ứng theo sự kiện
  hosts: web
  become: true
  vars:
    nginx_listen_port: 8080
    nginx_server_name: example.invalid

  tasks:
    - name: Triển khai cấu hình website
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/site.conf
        owner: root
        group: root
        mode: '0644'
      notify: nginx_configuration_changed

    - name: Kiểm tra cú pháp Nginx trước khi flush handler
      ansible.builtin.command:
        cmd: nginx -t
      changed_when: false

    - name: Chạy các handler đã được notify sau khi xác minh
      ansible.builtin.meta: flush_handlers

    - name: Thu thập trạng thái service
      ansible.builtin.service_facts:

    - name: Xác nhận Nginx đang chạy
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - ansible_facts.services['nginx.service'].state == 'running'

  handlers:
    - name: Reload Nginx sau khi cấu hình thay đổi
      ansible.builtin.service:
        name: nginx
        state: reloaded
      listen: nginx_configuration_changed

    - name: Ghi nhận sự kiện cập nhật cấu hình
      ansible.builtin.debug:
        msg: "Nginx configuration changed on {{ inventory_hostname }}"
      listen: nginx_configuration_changed
```

File `templates/site.conf.j2`:

```jinja2
server {
    listen {{ nginx_listen_port }};
    server_name {{ nginx_server_name }};
    location / {
        return 200 "Ansible managed\n";
    }
}
```

Đây là ví dụ học tập, cần có Nginx và cấu hình include phù hợp. File `nginx.conf` chính phải chứa các directive nền cần thiết. Task `nginx -t` chạy trước `flush_handlers` để xác minh cú pháp file đã triển khai; nếu kiểm tra thất bại, host dừng trước khi handler reload được flush theo luồng mặc định.

Chạy trên control node:

```bash
# Kiểm tra cú pháp
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xác nhận host sẽ bị tác động
ansible-playbook -i inventory.ini site.yml --list-hosts

# Thử trên một máy đã được cấp quyền
ansible-playbook -i inventory.ini site.yml --limit web01
```

Sau lần đầu, sửa một giá trị trong template rồi chạy lại. Quan sát handler được kích hoạt khi file thay đổi; chạy lần nữa khi nội dung không đổi và xác nhận handler không chạy. Nếu chưa có Nginx, hãy thử cơ chế `listen` bằng playbook chỉ chứa module `debug`.

## 13. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Handler không chạy | Task không báo changed; notify không khớp tên/topic; handler chưa được nạp | Kiểm tra kết quả changed, chính tả và phạm vi play |
| Topic được notify nhưng không handler phản ứng | Không có handler đã nạp nào có `listen` đúng topic | Đối chiếu literal topic và thời điểm nạp role |
| Handler chạy nhiều hơn mong đợi | Có nhiều điểm flush hoặc handler được notify lại sau flush trước | Kiểm tra `meta: flush_handlers` và section của play |
| Một topic restart quá nhiều service | Có quá nhiều handler nghe topic hoặc topic quá chung | Chia topic theo sự kiện cụ thể |
| Một item loop đổi làm nhiều service restart | Task loop báo changed ở cấp toàn task | Tách task/topic theo dịch vụ nếu cần độc lập |
| Handler chạy theo thứ tự khác danh sách notify | Handler theo thứ tự khai báo | Sắp xếp lại phần `handlers` hoặc dùng task tường minh |
| Role kích hoạt nhầm handler | Trùng tên hoặc topic global | Đặt tên duy nhất, dùng namespace hoặc topic có quy ước |
| Handler không chạy sau task lỗi | Hành vi mặc định bỏ qua handler trên host failed | Xử lý lỗi; cân nhắc `force_handlers` sau khi đánh giá |
| Handler không chạy vì host unreachable | Ansible không kết nối được tới node | Kiểm tra mạng, transport và đường phục hồi ngoài băng |
| Topic không nhận biến | `listen` không hỗ trợ templating | Dùng topic literal, để biến trong tham số module |
| Reload dù file sai cú pháp | Handler được notify mà chưa có bước validate thành công | Chạy validator trước flush hoặc thiết kế luồng lỗi rõ ràng |

Quy trình điều tra:

1. Kiểm tra task nguồn có báo `changed` không.
2. Xác nhận task đã gửi đúng tên handler hoặc topic.
3. Tìm handler đã được nạp có tên/topic tương ứng.
4. Kiểm tra task đã đến điểm flush nào và handler có chạy trước đó không.
5. Xác định host có failed/unreachable sau khi notify hay không.
6. Đối chiếu thứ tự khai báo handler và các handler khác cùng topic.
7. Xác minh module handler có thực hiện đúng hành động trên hệ điều hành đích.

Log `NOTIFIED HANDLER` và `RUNNING HANDLER` tùy callback/verbosity có thể giúp theo dõi hàng đợi và thời điểm thực thi. Đừng chỉ dựa vào việc có tên topic trong log để kết luận service đã reload thành công; cần xem kết quả module hoặc health check.

## 14. Checklist thiết kế topic và handler

| Câu hỏi | Tiêu chí |
| --- | --- |
| Topic có mô tả sự kiện rõ không? | Ví dụ `nginx_configuration_changed`, không phải `changed` |
| Mỗi handler có tên riêng có ý nghĩa không? | Tên diễn đạt hành động thực tế và duy nhất trong play |
| Handler có thực sự cần phản ứng cùng sự kiện không? | Không gom hành động không liên quan |
| Task chỉ notify khi có thay đổi thật không? | Module idempotent và `changed_when` phản ánh đúng |
| Thứ tự handler có phù hợp không? | Thứ tự khai báo phản ánh hành động dự kiến |
| Có cần flush sớm không? | Chỉ flush khi task sau phụ thuộc handler đã chạy |
| Lỗi sau notify được xử lý thế nào? | Có chính sách phù hợp; không bật force mù quáng |
| Có xung đột từ roles không? | Dùng tên duy nhất hoặc topic được quy ước chung |
| Có nguy cơ restart thừa do loop không? | Hiểu task-level changed và chia topic khi cần |
| Có lộ dữ liệu không? | Không đưa secret vào topic, tên handler hoặc log |

## 15. Bài tập tự kiểm chứng

1. Tạo một task template gửi `notify: app_configuration_changed` và hai handler khác tên cùng `listen` topic. Giải thích vì sao cả hai được chạy khi file đổi.
2. Cho hai task khác nhau notify cùng một handler trước khi handler được flush. Dự đoán số lần handler chạy.
3. Đảo thứ tự khai báo hai handler và quan sát thứ tự thực thi; giải thích vì sao danh sách notify không quyết định thứ tự.
4. Thêm `ansible.builtin.meta: flush_handlers` giữa hai task và dự đoán tại sao handler có thể chạy hai lần nếu được notify lại ở phần sau.
5. Thử `listen: "{{ service_name }}_changed"` trong môi trường lab. Sửa topic thành chuỗi literal và giải thích khác biệt.
6. Tạo task có `loop` và `notify` topic chung; chỉ một item thay đổi nhưng xác định tất cả handler cùng topic có thể chạy như thế nào.
7. Mô phỏng task sau notify bị fail. So sánh hành vi mặc định với `force_handlers: true` trên môi trường thử nghiệm; giải thích vì sao force không cứu được host unreachable.
8. Đưa hai handler vào hai role riêng và cho cùng lắng nghe topic chung; xác định rủi ro phạm vi global và cách đặt topic có chủ đích.

**Tiêu chí hoàn thành:** bạn mô tả được quan hệ task → notify → topic → nhiều handler, biết thời điểm flush và cơ chế gộp, giải thích tác động của loop/failed host và tổ chức topic không xung đột giữa các role.

## 16. Tài liệu tham khảo chính thức

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, `listen`, deduplication, thứ tự handler, phạm vi play và handlers trong roles.
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html): `flush_handlers` và các hành động điều khiển play.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): hành vi handler khi task lỗi, `force_handlers` và host unreachable.
- [Ansible — Defining changed](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html#defining-changed): điều chỉnh trạng thái changed để notify đúng lúc.
- [Ansible — Reusing roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): tổ chức tasks/handlers trong roles và cách nạp role.
