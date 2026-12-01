# Vai trò của handler trong phản ứng với thay đổi trong Ansible

Trong một playbook Ansible, việc cập nhật file cấu hình chưa chắc đã làm dịch vụ đang chạy nhận cấu hình mới. Ví dụ, task dùng `ansible.builtin.template` render file Nginx thành công, nhưng tiến trình Nginx vẫn có thể tiếp tục sử dụng cấu hình đã nạp trước đó. Bạn cần một hành động tiếp theo như **reload dịch vụ**, chỉ thực hiện khi nội dung cấu hình thực sự thay đổi.

Ansible cung cấp **handler** cho tình huống này. Task gửi thông báo bằng `notify` khi nó báo trạng thái `changed`; handler tương ứng được đưa vào danh sách chờ và chạy tại thời điểm xử lý handler. Nhờ đó, nhiều task có thể cùng yêu cầu một hành động, nhưng hành động đó được thực hiện **một lần trên mỗi host trong mỗi lượt xử lý handler**, thay vì lặp lại ngay sau từng task.

Bài thuộc chương **Handlers** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ hiểu vai trò của handler trong phản ứng với thay đổi, cách kết hợp `notify` và `changed`, gom nhiều thông báo, đặt tên và chia sẻ handler bằng `listen`, chủ động gọi bằng `meta: flush_handlers`, xử lý lỗi bằng `force_handlers` và phối hợp handler với template, module, role तथा rolling deployment trên nhiều host.

## 1. Handler giải quyết vấn đề gì?

Hãy xem một playbook có hai task quản lý cấu hình:

1. Render `/etc/nginx/nginx.conf` bằng template.
2. Render `/etc/nginx/conf.d/catalog.conf` bằng template.

Nếu mỗi task hoàn thành và đều gọi `service: state: reloaded` ngay sau đó, Nginx có thể bị reload hai lần trong cùng một lượt chạy. Điều này tạo thêm thao tác không cần thiết, đặc biệt khi cấu hình thay đổi nhiều file.

Handler cho phép hai task **chỉ thông báo ý định reload**. Ansible ghi nhận handler cần chạy; đến điểm xử lý handler, nó thực thi hành động đó một lần trên host đã được thông báo.

```text
Task cập nhật nginx.conf ───┐
                            ├── notify "Reload nginx"
Task cập nhật catalog.conf ┘
                                    │
                         Task báo changed?
                                    │
                                    ▼
                         Handler được đánh dấu
                                    │
                  Các task khác tiếp tục hoàn thành
                                    │
                                    ▼
                         Xử lý handler tại điểm flush
                                    │
                                    ▼
                            Reload nginx một lần
```

Cơ chế này mang lại ba lợi ích:

- **Phản ứng theo thay đổi:** chỉ chạy hành động phụ khi task nguồn thật sự báo `changed`.
- **Gom thông báo:** nhiều task trên cùng host có thể yêu cầu cùng một handler nhưng handler không bị chạy lặp nhiều lần trong cùng một lượt flush.
- **Tách trách nhiệm:** task mô tả trạng thái file/gói/tài nguyên; handler mô tả hành động cần thực hiện sau thay đổi, chẳng hạn reload hoặc restart service.

Handler không phải một loại module đặc biệt. Một handler là **task được khai báo trong phần `handlers`**, dùng module Ansible giống task thông thường nhưng được kích hoạt thông qua cơ chế notification.

## 2. Cú pháp cơ bản: `notify` và `handlers`

Ví dụ tối giản:

```yaml
---
- name: Quản lý cấu hình Nginx
  hosts: webservers
  become: true

  tasks:
    - name: Render cấu hình Nginx
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Giải thích:

- `tasks` chứa task render template.
- `notify: Reload nginx` tham chiếu handler có `name: Reload nginx`.
- `handlers` chứa định nghĩa hành động reload.
- Handler chỉ được đưa vào hàng chờ khi task nguồn báo `changed`.

Nếu nội dung file đã đúng và metadata không đổi, module `template` thường báo `ok`. Khi đó handler không được thông báo và Nginx không bị reload.

Nếu nội dung template khác file đích, task báo `changed`; handler được kích hoạt khi đến thời điểm xử lý handler.

### Handler không chạy ngay sau task gửi notify

Với một play thông thường, handler được xử lý sau khi Ansible hoàn tất các task trong phần play tương ứng, theo các điểm flush mặc định. Vì vậy, giữa task gửi thông báo và handler có thể còn nhiều task khác tiếp tục chạy.

Điều này rất quan trọng khi task tiếp theo phụ thuộc vào hành động của handler. Nếu phải đảm bảo reload hoặc restart hoàn tất trước task kế tiếp, bạn cần chủ động gọi `meta: flush_handlers` tại vị trí phù hợp (xem phần 7).

### Một host có handler riêng trong trạng thái riêng

Thông báo handler được theo dõi **theo từng host**. Nếu `web01` có template thay đổi còn `web02` không thay đổi, handler được kích hoạt trên `web01`, không tự động chạy trên `web02`.

Ví dụ:

| Host | Kết quả task template | Handler |
| --- | --- | --- |
| `web01` | `changed` | Được đưa vào hàng chờ |
| `web02` | `ok` | Không được thông báo |
| `web03` | `changed` | Được đưa vào hàng chờ |

Một handler được định nghĩa một lần trong play có thể phục vụ nhiều host; Ansible thực thi nó trên host đã thông báo. Đừng nhầm “một handler definition” với “một lần chạy toàn cụm”.

## 3. Khi nào task gửi thông báo handler?

Điều kiện cốt lõi là task nguồn phải **báo `changed`**. Trạng thái thay đổi do module trả về, hoặc do bạn điều khiển bằng `changed_when` nếu cần.

### 3.1. Module có khả năng nhận biết trạng thái

Những module khai báo như `template`, `copy`, `lineinfile`, `file` hay `package` thường có thể so sánh trạng thái thực tế với trạng thái mong muốn.

Ví dụ:

```yaml
- name: Đảm bảo cấu hình ứng dụng đúng
  ansible.builtin.copy:
    src: app.conf
    dest: /etc/catalog/app.conf
    owner: root
    group: root
    mode: '0640'
  notify: Restart catalog
```

Nếu file cần tạo hoặc nội dung/metadata phải thay đổi, task báo `changed` và thông báo handler. Nếu file đã đúng, task thường báo `ok`.

### 3.2. Lệnh shell/command không tự biết trạng thái nghiệp vụ

Với `ansible.builtin.command` hoặc `ansible.builtin.shell`, Ansible thường không thể biết lệnh có thật sự làm thay đổi hệ thống hay không chỉ từ nội dung lệnh.

Ví dụ:

```yaml
- name: Ví dụ lệnh kiểm tra chỉ đọc
  ansible.builtin.command: nginx -t
  register: nginx_test
  changed_when: false
```

`nginx -t` là kiểm tra cú pháp; task không thay đổi hệ thống nên đặt `changed_when: false` là phù hợp. Nó không gửi handler vì không báo `changed`.

Nếu một lệnh có tác dụng phụ:

```yaml
- name: Lệnh tùy biến có thể sửa cấu hình
  ansible.builtin.command: /usr/local/bin/update-catalog
  notify: Restart catalog
```

Ansible có thể báo `changed` theo mặc định cho lệnh được thực thi, kể cả khi kết quả nghiệp vụ không thay đổi. Handler vì vậy có thể chạy mỗi lần playbook gọi lệnh. Trong trường hợp này, cần **mô tả chính xác điều kiện thay đổi** bằng module chuyên dụng, guard hoặc `changed_when` có căn cứ.

Ví dụ dùng `creates` để chỉ khởi chạy khi file đánh dấu chưa tồn tại:

```yaml
- name: Khởi tạo catalog một lần nếu chưa có dấu hoàn thành
  ansible.builtin.command:
    cmd: /usr/local/bin/catalog-init
    creates: /var/lib/catalog/.initialized
  notify: Restart catalog
```

Điều này giả định chương trình `catalog-init` tạo file `.initialized` **sau khi khởi tạo thành công**. Nếu dấu hoàn thành không đáng tin cậy, guard có thể bỏ qua tác vụ cần thiết. Hãy kiểm tra trạng thái thực tế và ưu tiên module khai báo.

### 3.3. Không dùng `changed_when: false` để che thay đổi

Ví dụ sai về ý định:

```yaml
- name: Lệnh thực sự sửa cấu hình nhưng bị che trạng thái
  ansible.builtin.shell: "echo 'port=8443' >> /etc/catalog/app.conf"
  changed_when: false
  notify: Restart catalog
```

Dù lệnh nối thêm dòng có thể thay đổi file, `changed_when: false` làm task báo `ok`. Vì vậy handler không được thông báo. Những lượt sau có thể tiếp tục nối lặp dòng, nhưng output vẫn không phản ánh thay đổi.

`changed_when` chỉ nên diễn tả thay đổi thật. Nếu mục tiêu là bảo đảm một cấu hình có giá trị cụ thể, ưu tiên `lineinfile`, `template` hoặc `copy`.

## 4. Nhiều task thông báo cùng một handler

Đây là trường hợp sử dụng handler phổ biến nhất: nhiều nguồn cấu hình khác nhau cùng yêu cầu reload một dịch vụ.

```yaml
---
- name: Quản lý Nginx
  hosts: webservers
  become: true

  tasks:
    - name: Render file cấu hình chính
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

    - name: Render virtual host catalog
      ansible.builtin.template:
        src: catalog.conf.j2
        dest: /etc/nginx/conf.d/catalog.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

    - name: Render giới hạn truy cập
      ansible.builtin.template:
        src: access.conf.j2
        dest: /etc/nginx/conf.d/access.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Giả sử cả ba file thay đổi trên `web01`. Handler `Reload nginx` được đưa vào hàng chờ của host này; đến điểm xử lý, nó chỉ chạy một lần. Nếu chỉ hai file thay đổi, handler vẫn chỉ chạy một lần. Nếu không file nào thay đổi, handler không chạy.

**Ansible loại bỏ thông báo trùng cho cùng handler trên cùng host trước một điểm xử lý handler.** Hãy coi đây là cơ chế gom hành động, không phải đảm bảo “một lần duy nhất trong toàn bộ vòng đời playbook”: nếu handler được kích hoạt lại sau một lần flush và có thay đổi mới, nó có thể chạy thêm lần nữa ở điểm flush tiếp theo.

### Một handler nhưng nhiều task có thể thông báo

| Task | Kết quả | Thông báo |
| --- | --- | --- |
| Template cấu hình chính | `changed` | `Reload nginx` |
| Template virtual host | `changed` | `Reload nginx` |
| Copy cấu hình access | `ok` | Không có |
| Template TLS | `changed` | `Reload nginx` |
| Điểm flush | — | `Reload nginx` một lần trên host |

Việc gom thông báo đặc biệt hữu ích khi một lần triển khai có nhiều file cấu hình cùng ảnh hưởng một daemon. Nó giảm thao tác reload lặp, nhưng vẫn cần kiểm tra **toàn bộ cấu hình** trước khi reload để tránh nạp một phần cấu hình không hợp lệ.

## 5. Thứ tự xử lý handler

Handler được xử lý theo **thứ tự khai báo trong danh sách `handlers`**, không phải thứ tự task đã gửi `notify`.

Ví dụ:

```yaml
handlers:
  - name: Validate nginx configuration
    ansible.builtin.command: nginx -t
    changed_when: false

  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Task notify có thể xuất hiện theo bất cứ thứ tự nào, nhưng handler sẽ chạy theo thứ tự được định nghĩa trong danh sách. Tuy vậy, ví dụ trên chỉ đúng nếu bạn thực sự cần hai handler; thông thường nên **validate cấu hình ngay tại task cập nhật file bằng tham số `validate` của module `template`**, hoặc dùng một task validate rõ ràng trước khi gọi reload.

Không nên dựa vào thứ tự `notify` để ép handler chạy theo ý muốn. Nếu có phụ thuộc, hãy đặt định nghĩa handler theo thứ tự phù hợp, hoặc tách task thường và handler sao cho luồng thực thi rõ ràng.

### Tránh trùng tên handler

Tên handler được dùng như định danh trong cơ chế notification. Nếu các role hoặc play khai báo handler trùng tên, việc tìm handler có thể bị ảnh hưởng bởi thứ tự nạp handler; một handler cùng tên có thể che khuất handler khác.

Nên đặt tên đủ rõ phạm vi, ví dụ:

- `nginx | reload service`
- `catalog | restart application`
- `firewalld | reload rules`

Có thể dùng các tên handler mang ý nghĩa kỹ thuật thống nhất trong dự án, miễn tránh va chạm và tên notify dễ kiểm tra.

## 6. Dùng `listen` để tạo notification topic

Khi nhiều task không cần biết tên handler triển khai cụ thể, có thể dùng `listen`. Đây là cơ chế đăng ký một handler nghe một **topic** thay vì task phải tham chiếu trực tiếp tên handler.

Ví dụ:

```yaml
tasks:
  - name: Cập nhật cấu hình nginx chính
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: nginx configuration changed

  - name: Cập nhật virtual host
    ansible.builtin.template:
      src: catalog.conf.j2
      dest: /etc/nginx/conf.d/catalog.conf
    notify: nginx configuration changed

handlers:
  - name: Validate and reload nginx
    listen: nginx configuration changed
    ansible.builtin.command: nginx -t
    changed_when: false

  - name: Reload nginx service
    listen: nginx configuration changed
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Ở đây các task gửi topic `nginx configuration changed`. Các handler cùng `listen` topic đó sẽ được kích hoạt khi có notification tương ứng. Cách này giúp task nguồn ít phụ thuộc vào tên nội bộ handler.

**Chú ý quan trọng:** trong ví dụ trên, hai handler nghe cùng topic được thực thi theo thứ tự khai báo handler. Nhưng kiểm tra bằng `command: nginx -t` chỉ là task báo `ok`, không tự bảo đảm file vừa được render đã hợp lệ trước khi thay thế nếu validation diễn ra sau khi file thật đã thay đổi. Với `template`, lựa chọn phù hợp hơn là dùng tham số `validate` để kiểm tra file tạm trước khi thay thế file đích; xem ví dụ ở phần 8.

`listen` đặc biệt hữu ích khi một thay đổi cần kích hoạt **nhiều hành động có liên quan** hoặc khi role muốn công bố một topic ổn định cho playbook bên ngoài. Tuy nhiên, không nên gắn quá nhiều handler vào một topic nếu trình tự và hậu quả của từng hành động chưa rõ.

### Handler trong role và topic dùng chung

Role có thể khai báo handler nội bộ rồi để các task bên ngoài thông báo bằng topic mà role công bố. Điều này giảm phụ thuộc vào tên handler của role. Tuy nhiên, phải bảo đảm role đã được nạp vào play trước khi notification có thể tìm thấy handler phù hợp; kiểm tra thứ tự nạp role/handler nếu xảy ra lỗi “handler not found”.

## 7. Chủ động chạy handler bằng `meta: flush_handlers`

Thông thường handler chờ đến điểm flush mặc định. Có lúc bạn cần **áp dụng thay đổi ngay giữa play**, chẳng hạn:

1. Render file cấu hình.
2. Reload service.
3. Gọi API health check để xác nhận service đã nhận cấu hình.
4. Chỉ khi thành công mới tiếp tục bước triển khai tiếp theo.

Dùng `ansible.builtin.meta` với `flush_handlers`:

```yaml
---
- name: Cập nhật và kiểm tra Nginx
  hosts: webservers
  become: true

  tasks:
    - name: Render cấu hình Nginx
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

    - name: Buộc xử lý các handler đã được thông báo
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra endpoint sau reload
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Điểm quan trọng:

- `flush_handlers` chỉ chạy **những handler đang chờ**, không gọi tất cả handler đã khai báo.
- Sau khi flush, handler đã được xử lý sẽ không còn nằm trong hàng chờ của điểm flush đó.
- Nếu task sau đó lại có thay đổi và notify cùng handler, handler có thể được đưa vào hàng chờ cho điểm xử lý tiếp theo.
- Các handler được thông báo bởi các task trước điểm flush được xử lý theo thứ tự handler.
- `uri` trong ví dụ kiểm tra endpoint từ host đang chạy task; nếu cần kiểm tra qua load balancer hoặc từ control node, cân nhắc `delegate_to` và đường mạng tương ứng.

`flush_handlers` không thay thế kiểm thử cấu hình. Ví dụ dùng `validate` để kiểm tra file tạm trước khi ghi đè file thật; nếu validation thất bại, task template thất bại và không notify handler.

### Khi nào nên flush sớm?

| Tình huống | Có nên flush sớm? | Lý do |
| --- | --- | --- |
| Nhiều file config cùng đổi, reload một lần cuối play | Thường không cần | Cơ chế mặc định đã gom thông báo |
| Đổi config rồi cần health check ngay trước task sau | Có thể cần | Task kế tiếp phải quan sát trạng thái sau reload |
| Đổi file nhiều đợt, mỗi đợt có xác minh riêng | Có thể dùng | Tạo ranh giới rõ giữa thay đổi và kiểm tra |
| Flush sau mọi task template | Thường không nên | Làm mất lợi ích gom thông báo, reload nhiều lần |

## 8. Kết hợp handler với `template` và kiểm tra cấu hình

Một quy trình chuẩn cho dịch vụ thường gồm:

1. Render file cấu hình mong muốn.
2. Kiểm tra cú pháp nội dung ứng viên.
3. Nếu file thay đổi và hợp lệ, notify handler.
4. Handler reload hoặc restart dịch vụ.
5. Kiểm tra dịch vụ/endpoint sau hành động.

Ví dụ cho Nginx:

```yaml
---
- name: Quản lý cấu hình Nginx có handler
  hosts: webservers
  become: true
  gather_facts: false

  tasks:
    - name: Render cấu hình chính
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        backup: true
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

    - name: Render cấu hình ứng dụng
      ansible.builtin.template:
        src: catalog.conf.j2
        dest: /etc/nginx/conf.d/catalog.conf
        owner: root
        group: root
        mode: '0644'
        backup: true
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

`validate` chạy lệnh kiểm tra trên file tạm do module cung cấp qua placeholder `%s` trước khi thay file đích. Đường dẫn `/usr/sbin/nginx` là ví dụ; xác minh binary thật trên hệ điều hành đang quản lý. Các file include của Nginx và đường dẫn trong cấu hình cũng cần tồn tại phù hợp để kiểm tra thành công.

Nếu hai task cùng thay đổi trên một host, handler reload được gom và thực thi một lần tại điểm flush mặc định. Nếu file thứ hai không hợp lệ, task thất bại; do đó phải hiểu rõ cơ chế lỗi và `force_handlers` (phần 10) trước khi chọn chính sách triển khai.

**Không nhất thiết task nào cũng cần handler.** Thay đổi một file dữ liệu mà ứng dụng tự đọc theo từng request có thể không cần reload; còn thay đổi file cấu hình cần daemon nạp lại mới cần notify. Quyết định dựa trên cách ứng dụng thực sự tiếp nhận cấu hình.

## 9. Handler theo từng host và theo lô `serial`

Khi play có `serial`, handler được xử lý theo **các batch host**. Ví dụ có năm máy web và `serial: 2`, Ansible lần lượt xử lý các lô tối đa hai host; các handler được thông báo trong lô được xử lý tại điểm flush của lô trước khi play tiếp tục sang lô sau.

```yaml
---
- name: Rolling update nginx
  hosts: webservers
  become: true
  serial: 2
  strategy: linear

  tasks:
    - name: Cập nhật cấu hình trên từng host
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Với năm host:

| Batch | Host | Handler |
| --- | --- | --- |
| 1 | `web01`, `web02` | Mỗi host có thay đổi đều reload một lần ở điểm xử lý của batch |
| 2 | `web03`, `web04` | Tương tự, dựa trên changed/notify riêng từng host |
| 3 | `web05` | Handler chạy nếu host này có thông báo |

Đây là một phần của **rolling update**: handler reload được xử lý theo host và batch, không phải một lần toàn bộ fleet. `serial` không tự động drain host khỏi load balancer, kiểm tra đủ capacity hay rollback nếu reload lỗi. Các bước này phải được thiết kế trong playbook/runbook và phù hợp kiến trúc dịch vụ.

### Handler có được chia sẻ giữa các host không?

Một host không tự động thông báo handler trên host khác. Nếu `web01` đổi cấu hình, handler chạy trên `web01`; `web02` chỉ chạy handler nếu nó cũng có task nguồn báo `changed` và gửi notification.

Nếu có một hành động toàn cục trên control node (ví dụ gọi API cập nhật trạng thái deployment), thiết kế một play hoặc bước điều phối riêng để chạy đúng phạm vi, thay vì mong handler host này kích hoạt trên host kia.

## 10. Điều gì xảy ra khi task thất bại sau khi đã notify?

Đây là một tình huống vận hành cần quyết định rõ. Giả sử:

1. Task template thay đổi file và notify handler reload.
2. Task tiếp theo kiểm tra một điều kiện khác rồi thất bại.
3. Theo mặc định, handler trên host đó có thể **không được chạy** vì host đã gặp failure.

Hệ quả là file cấu hình trên đĩa đã thay đổi, nhưng dịch vụ vẫn dùng cấu hình cũ. Trạng thái này có thể kéo dài nếu bạn không điều tra và xử lý.

### `force_handlers`

Ansible hỗ trợ `force_handlers` để yêu cầu thực thi handler đã được notify ngay cả khi task khác trên host thất bại:

```yaml
---
- name: Play minh họa force_handlers
  hosts: webservers
  force_handlers: true

  tasks:
    - name: Cập nhật cấu hình
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
      notify: Reload nginx

    - name: Task minh họa có thể lỗi
      ansible.builtin.command: /usr/local/bin/check-application
      changed_when: false

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

`force_handlers: true` thay đổi chính sách xử lý: handler đã được thông báo vẫn được chạy sau khi host có task thất bại, miễn host còn có thể truy cập và handler thực thi được. Nó **không bảo đảm chạy trên host unreachable** hoặc khi chính handler gặp lỗi.

Không phải mọi play đều nên bật `force_handlers`. Nếu task thất bại vì phát hiện cấu hình không đạt điều kiện cần thiết, việc tiếp tục reload có thể không an toàn. `force_handlers` nên được chọn theo **ngữ nghĩa thay đổi** và mức độ cần đồng bộ file trên đĩa với tiến trình đang chạy.

### Chọn chiến lược lỗi phù hợp

| Tình huống | Hành vi nên cân nhắc |
| --- | --- |
| File cấu hình đổi hợp lệ, task kiểm tra phụ không quan trọng thất bại | Có thể cần `force_handlers` để dịch vụ nạp cấu hình mới |
| File đổi nhưng validation thất bại | Module template không thay file và không notify; không reload |
| Service unreachable | Không thể đảm bảo handler chạy |
| Handler reload thất bại | Host cần được xem là không hoàn tất triển khai; điều tra service và config |
| Muốn dừng toàn đợt khi một host gặp lỗi | Xem `any_errors_fatal`, `max_fail_percentage` và chiến lược batch phù hợp |
| Cần khôi phục cấu hình cũ | Chuẩn bị backup/version và task rollback có chủ đích; handler không tự rollback |

**Handler không phải cơ chế rollback.** Nó chỉ thực thi hành động phản ứng đã định nghĩa. Nếu reload thất bại sau khi file được thay, cần một quy trình khôi phục file hoặc artifact và xác minh service.

## 11. `changed_when` và `failed_when` ảnh hưởng handler thế nào?

Handler phụ thuộc vào trạng thái task nguồn, do đó điều kiện báo trạng thái phải chính xác.

Ví dụ task kiểm tra chỉ đọc:

```yaml
- name: Kiểm tra trạng thái nginx
  ansible.builtin.command: nginx -t
  register: nginx_syntax
  changed_when: false
```

Task luôn báo `ok` khi lệnh thành công; không kích hoạt handler. Nếu cú pháp sai, task có thể thất bại theo exit code của chương trình.

Một task lệnh tùy biến có thể khai báo thay đổi khi output chỉ rõ có cập nhật:

```yaml
- name: Đồng bộ cấu hình bằng công cụ chuyên dụng
  ansible.builtin.command: /usr/local/bin/catalog-sync
  register: sync_result
  changed_when: "'updated' in sync_result.stdout"
  notify: Restart catalog
```

Đây chỉ là ví dụ khi công cụ **được kiểm chứng trả output có định dạng ổn định**. Nếu nó đổi cấu hình nhưng không in từ `updated`, handler sẽ không được thông báo. Nếu nó in chuỗi đó khi không có thay đổi, handler sẽ chạy thừa.

`failed_when` quyết định task được coi là thất bại trong trường hợp nào, còn `changed_when` xác định có báo thay đổi hay không. Hai trường này có thể cùng xuất hiện; không nên dùng `failed_when: false` để che lỗi hoặc `changed_when: false` để đạt recap đẹp.

## 12. Tổ chức handler trong role

Khi playbook lớn dần, nên đặt handler trong cấu trúc role tiêu chuẩn:

```text
roles/
  nginx/
    tasks/
      main.yml
    handlers/
      main.yml
    templates/
      nginx.conf.j2
      catalog.conf.j2
```

Tệp `roles/nginx/tasks/main.yml`:

```yaml
---
- name: Render cấu hình Nginx
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    validate: '/usr/sbin/nginx -t -c %s'
  notify: Reload nginx
```

Tệp `roles/nginx/handlers/main.yml`:

```yaml
---
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

Playbook gọi role:

```yaml
---
- name: Áp dụng role Nginx
  hosts: webservers
  become: true
  roles:
    - nginx
```

Ansible tự nạp handler của role khi role được sử dụng trong play. Handler role có thể được kích hoạt từ task ngoài role nếu handler đã được nạp và tên/topic đúng.

Với role chia sẻ giữa nhiều hệ thống, có thể chọn dịch vụ qua biến defaults hoặc facts; nhưng handler cũng phải dùng đúng tên service. Nếu từng OS có hành vi reload khác nhau, đặt mapping và kiểm thử ở role, không để playbook bên ngoài đoán.

### Tách handler theo hành động

Không nên tạo handler quá tổng quát kiểu `Restart everything`. Hãy mô tả đúng hành động:

- `Reload nginx`: nạp lại cấu hình mà không yêu cầu restart toàn tiến trình nếu dịch vụ hỗ trợ.
- `Restart catalog worker`: khởi động lại worker khi binary hoặc cấu hình không thể reload.
- `Reload systemd daemon`: dùng khi unit file systemd thay đổi và cần `daemon_reload`.
- `Restart sshd`: tác động tới dịch vụ truy cập từ xa, cần kiểm tra đặc biệt để không tự khóa đường quản trị.

Mỗi handler nên có phạm vi tác động rõ ràng và chỉ được notify bởi những task có thay đổi liên quan.

## 13. Các lỗi thường gặp với handler

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| File đã đổi nhưng handler không chạy | Task nguồn báo `ok` hoặc `changed_when: false` | Kiểm tra trạng thái task và điều kiện `changed_when` |
| Handler chạy mỗi lần playbook | Lệnh `shell/command` luôn báo changed | Dùng module idempotent, guard hoặc điều kiện changed chính xác |
| Handler chạy hai lần trong cùng lượt | Có nhiều điểm flush hoặc thay đổi mới sau flush | Rà lại notification và vị trí `flush_handlers` |
| Không tìm thấy handler | Sai tên notify, handler chưa được nạp hoặc khác phạm vi | Kiểm tra tên, role và thứ tự nạp handler |
| Handler chạy sai thứ tự mong muốn | Nhầm thứ tự notify với thứ tự khai báo | Sắp xếp danh sách handler và dùng task/flush nếu cần |
| Reload xảy ra trước khi cấu hình hợp lệ | Chưa dùng tham số validate hoặc kiểm tra quá muộn | Validate file ứng viên trước khi thay thế |
| Handler không chạy sau task failure | Host đã failed và mặc định bỏ qua handler | Đánh giá `force_handlers`; không bật máy móc |
| Handler không chạy trên host mất kết nối | Host unreachable | Khôi phục kết nối rồi chạy lại và xác minh trạng thái |
| Handler role bị trùng tên | Nhiều role khai báo tên handler giống nhau | Đặt tên duy nhất theo component/role |
| `listen` topic không kích hoạt | Sai tên topic hoặc handler chưa được nạp | Đối chiếu chính xác chuỗi topic và scope |
| Handler reload thành công nhưng ứng dụng vẫn lỗi | Reload không tương đương health check | Kiểm tra endpoint, metric, log và cấu hình thực tế |
| Nghĩ handler tự rollback file | Handler chỉ thực hiện hành động được mô tả | Thiết kế backup/version và quy trình khôi phục riêng |

### Quy trình điều tra

```text
Task nguồn có thực sự chạy?
        │
        ▼
Task báo changed hay ok/skipped/failed?
        │
        ├── ok/skipped → Không có notification mới
        │
        └── changed
              │
              ▼
          Notify đúng tên/topic?
              │
              ▼
          Handler đã được nạp?
              │
              ▼
          Có điểm flush chưa?
              │
              ▼
          Host có failure/unreachable?
              │
              ▼
          Handler có chạy và thành công?
              │
              ▼
          Service/endpoint đã phản ánh cấu hình?
```

Đi theo trình tự này giúp phân biệt lỗi do task không báo thay đổi, lỗi khai báo notification, lỗi nạp handler, lỗi host hoặc lỗi dịch vụ sau reload.

## 14. Thực hành và câu hỏi tự kiểm tra

### Bài thực hành: chỉ reload dịch vụ khi template đổi

Trên môi trường lab có Nginx và nhóm web thử nghiệm:

1. Tạo template `nginx.conf.j2` không chứa secret, với cấu hình hợp lệ.
2. Viết task `template` đặt file tại đường dẫn phù hợp; dùng `validate` với binary Nginx trên host thử nghiệm.
3. Thêm `notify: Reload nginx` và handler dùng `ansible.builtin.service` với `state: reloaded`.
4. Chạy lần đầu; quan sát task template báo `changed` và handler được gọi.
5. Chạy lần thứ hai mà không đổi đầu vào; task nên báo `ok` và handler không chạy.
6. Sửa một biến cấu hình có kiểm soát, chạy lại và xác minh handler được thông báo.
7. Thêm một template virtual host thứ hai cùng notify handler; thay đổi cả hai file trong một lượt và đếm số lần reload.
8. Thêm `meta: flush_handlers` giữa task cập nhật và health check; so sánh thời điểm handler chạy.
9. Trong lab, tạo một task sau notify có thể thất bại có kiểm soát; so sánh mặc định với `force_handlers`. Khôi phục trạng thái lab sau thử nghiệm.
10. Ghi nhận trường hợp file thay đổi nhưng reload thất bại; thiết kế cách khôi phục file và xác minh service.

Chỉ thực hiện các bước gây lỗi có chủ đích trong lab hoặc môi trường được phép. Không thử làm mất kết nối SSH hay cố tình phá cấu hình trên production.

### Câu hỏi tự kiểm tra

**1. Handler được kích hoạt khi nào?**  
Khi một task gửi `notify` và task đó báo `changed`; handler được đưa vào hàng chờ cho điểm xử lý tương ứng.

**2. Ba task cùng notify một handler trên một host thì handler chạy mấy lần tại cùng một điểm flush?**  
Một lần, vì Ansible gom notification trùng cho handler trên host đó.

**3. Task báo `ok` có thể kích hoạt handler không?**  
Không. Nếu không báo `changed` thì không tạo notification mới.

**4. Handler chạy ngay sau task notify không?**  
Không mặc định. Nó chạy ở điểm flush handler; có thể chủ động flush sớm bằng `meta: flush_handlers`.

**5. Thứ tự handler theo thứ tự notify hay thứ tự khai báo?**  
Theo thứ tự định nghĩa handler trong play/role sau khi nạp, không theo thứ tự task gửi notify.

**6. `listen` để làm gì?**  
Để handler đăng ký một notification topic; task có thể thông báo topic thay vì phụ thuộc trực tiếp vào tên handler.

**7. `run_once` có biến handler thành hành động toàn cụm không?**  
Không. Handler vẫn gắn với host được thông báo; `serial` và phạm vi play ảnh hưởng thời điểm xử lý theo batch.

**8. `force_handlers` có thể chạy handler trên host unreachable không?**  
Không bảo đảm. Host không còn kết nối để thực thi module thì handler không thể chạy bình thường.

**9. Handler có tự rollback cấu hình khi reload lỗi không?**  
Không. Cần thiết kế backup, phiên bản cấu hình trước và task/quy trình khôi phục riêng.

**10. Vì sao nên validate template trước khi notify reload?**  
Để không thay file đích bằng cấu hình sai rồi mới phát hiện khi dịch vụ reload. Tham số `validate` của module template cho phép kiểm tra file ứng viên trước khi thay thế.

Handler là cơ chế giúp playbook **phản ứng theo thay đổi có ý nghĩa**: cập nhật tài nguyên trước, rồi chỉ thực hiện hành động phụ khi cần. Dùng đúng `notify`, module idempotent, `listen`, `flush_handlers` và chính sách lỗi sẽ giảm thao tác reload/restart thừa, đồng thời làm rõ ranh giới giữa cấu hình trên đĩa và trạng thái dịch vụ đang chạy. Khi kết hợp với inventory, facts, biến Jinja2, roles và triển khai theo lô, handler giúp quản lý hạ tầng nhiều máy có thể dự đoán và kiểm tra được.

## Tài liệu tham khảo chính thức

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.meta module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
