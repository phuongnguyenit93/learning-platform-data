# Hiểu thời điểm chạy và cơ chế gộp thông báo

## Mục tiêu bài học

Trong Ansible, một task có thể cập nhật file cấu hình, còn một task khác cần khởi động lại dịch vụ để nạp cấu hình mới. Nếu task cấu hình không thay đổi gì, việc restart dịch vụ là không cần thiết. **Handler** giải quyết việc này bằng cơ chế nhận thông báo (`notify`) từ những task có thay đổi và chạy ở thời điểm phù hợp.

Sau bài học, bạn có thể:

- Giải thích vòng đời handler: được thông báo, vào hàng đợi, gộp thông báo và chạy ở cuối play.
- Dùng `notify` để kích hoạt handler chỉ khi task có trạng thái `changed`.
- Phân biệt số lần task gửi thông báo với số lần handler thực sự chạy trên từng host.
- Hiểu thứ tự chạy handler, phạm vi theo host và lý do một handler có thể chạy khác thời điểm với task đã thông báo.
- Dùng `listen` để nhiều handler cùng lắng nghe một chủ đề thông báo; thiết kế tên topic ổn định.
- Chủ động xử lý hàng đợi bằng `meta: flush_handlers` khi một task phía sau cần kết quả từ handler.
- Xử lý hành vi handler khi task thất bại, với `force_handlers`, `changed_when` và các điều kiện.
- Xây dựng playbook có thể kiểm tra trên localhost, sau đó áp dụng an toàn cho dịch vụ thật trong hệ thống tự động hóa cấu hình hạ tầng bằng Ansible.

## 1. Handler giải quyết vấn đề gì?

Giả sử playbook quản lý hai file cấu hình cho một dịch vụ web. Khi một file đổi, dịch vụ cần reload. Nếu file không đổi, reload vô ích và có thể gây gián đoạn.

Nếu gọi service trực tiếp sau mỗi lần copy, playbook có thể restart nhiều lần:

```yaml
tasks:
  - name: Copy web configuration
    ansible.builtin.copy:
      src: files/site.conf
      dest: /etc/example/site.conf
    notify: Reload web service

  - name: Copy TLS configuration
    ansible.builtin.copy:
      src: files/tls.conf
      dest: /etc/example/tls.conf

  - name: Restart service directly
    ansible.builtin.service:
      name: example-web
      state: restarted
```

Task cuối chạy mỗi lần playbook đi tới nó, kể cả khi file không thay đổi. Handler giúp nối **thay đổi thực tế** với **hành động phản ứng**:

```text
Task copy file cấu hình
       |
       | changed?
       +---- no ----------------------> Không notify
       |
       +---- yes ---- notify ---------+
                                      |
Task khác cũng notify cùng handler --+
                                      |
                                      v
                              Hàng đợi handler
                                      |
                         Cuối play hoặc flush_handlers
                                      |
                                      v
                               Handler chạy
                               (mỗi host một lần
                                trong đợt xử lý)
```

Một handler thường dùng cho các việc như:

- Reload/restart dịch vụ sau khi file cấu hình được cập nhật.
- Chạy lệnh làm mới cache sau khi một thành phần thay đổi.
- Nạp lại cấu hình daemon sau khi thay đổi file.
- Kích hoạt một bước phản ứng có điều kiện sau khi một hoặc nhiều task báo thay đổi.

**Nguyên tắc:** task mô tả thay đổi trạng thái mong muốn; handler mô tả phản ứng cần thiết khi thay đổi đó thực sự xảy ra.

## 2. Cấu trúc handler trong playbook

Handler được khai báo trong phần `handlers:` ở cấp play, song song với `tasks:`:

```yaml
---
- name: Quan ly dich vu web
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Copy file cau hinh
      ansible.builtin.copy:
        src: files/site.conf
        dest: /etc/example/site.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload example web

  handlers:
    - name: Reload example web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Các điểm quan trọng:

- Task gửi thông báo bằng `notify: Reload example web`.
- Handler có tên `Reload example web`; tên phải khớp với tên được thông báo nếu dùng cách gọi theo tên.
- Handler không chạy ngay tại dòng `notify`; Ansible xếp nó vào hàng đợi.
- Nếu task copy trả `ok` vì file đã đúng, handler không được thông báo.
- Nếu task copy trả `changed`, handler được thông báo và sẽ chạy vào thời điểm xử lý handler.

Tên handler nên ngắn, mô tả hành động và đủ duy nhất trong play. Tránh dùng cùng tên handler cho hai hành động khác nhau vì handler được quản lý theo tên và có thể bị xung đột.

## 3. Khi nào một task gửi notify?

**Một task chỉ notify handler khi task được thực thi và kết quả của nó báo `changed: true`.** Điều kiện này là mấu chốt để handler không chạy vô ích.

| Trạng thái task | Có gửi notify? | Giải thích |
| --- | --- | --- |
| `changed` | Có | Task báo đã tạo/cập nhật trạng thái |
| `ok` | Không | Task chạy thành công nhưng không đổi trạng thái |
| `skipped` | Không | Task không thực thi vì điều kiện hoặc cơ chế bỏ qua |
| `failed` | Không theo kết quả thay đổi thành công | Task thất bại; không xem là một thay đổi hoàn tất để notify |
| `unreachable` | Không | Không thực thi thành công trên host |

Ví dụ:

```yaml
tasks:
  - name: Ensure application directory
    ansible.builtin.file:
      path: /opt/example
      state: directory
      mode: "0755"
    notify: Refresh application

handlers:
  - name: Refresh application
    ansible.builtin.debug:
      msg: "Application directory changed; refresh requested."
```

Lần chạy đầu, nếu thư mục chưa tồn tại thì task có thể báo `changed` và handler được gọi. Lần chạy sau, nếu thư mục và mode đã đúng, task thường báo `ok`, nên handler không chạy.

**Handler không kiểm tra lại nội dung task đã thay đổi.** Nó chỉ phản ứng theo trạng thái thay đổi mà Ansible nhận được từ task. Vì vậy, nếu dùng `changed_when: true` cho một lệnh chỉ đọc, có thể khiến handler chạy không cần thiết. Ngược lại, `changed_when: false` đặt nhầm cho task thực sự thay đổi có thể ngăn handler chạy.

## 4. Cơ chế gộp thông báo: một handler được gọi nhiều lần vẫn chạy một lần

Giả sử có ba task cập nhật ba file khác nhau và đều notify cùng handler:

```yaml
tasks:
  - name: Copy main configuration
    ansible.builtin.copy:
      src: files/main.conf
      dest: /etc/example/main.conf
    notify: Reload example service

  - name: Copy upstream configuration
    ansible.builtin.copy:
      src: files/upstream.conf
      dest: /etc/example/upstream.conf
    notify: Reload example service

  - name: Copy TLS configuration
    ansible.builtin.copy:
      src: files/tls.conf
      dest: /etc/example/tls.conf
    notify: Reload example service

handlers:
  - name: Reload example service
    ansible.builtin.service:
      name: example
      state: reloaded
```

Nếu cả ba task đều thay đổi trên cùng host, handler `Reload example service` chỉ được đưa vào hàng đợi một lần. Khi xử lý handler, Ansible chạy nó **một lần trên host đó**, thay vì reload ba lần.

| Kết quả các task trên một host | Số lần notify phát sinh | Số lần handler chạy trong lần xử lý hàng đợi |
| --- | ---: | ---: |
| Cả ba task đều `changed` | 3 | 1 |
| Hai task `changed`, một task `ok` | 2 | 1 |
| Một task `changed`, hai task `skipped` | 1 | 1 |
| Cả ba task `ok` | 0 | 0 |
| Cả ba task `skipped` | 0 | 0 |

Đây là **gộp thông báo theo handler trên từng host**. Nếu play chạy trên 10 host và cả 10 host đều có thay đổi, handler thường chạy một lần trên mỗi host có thông báo, không phải một lần duy nhất cho toàn bộ play.

### 4.1. Hàng đợi handler là theo host

Mỗi host có trạng thái thực thi và thông báo của riêng nó. Ví dụ:

| Host | Kết quả task copy | Handler được xếp hàng? |
| --- | --- | --- |
| `web01` | `changed` | Có |
| `web02` | `ok` | Không |
| `web03` | `changed` | Có |

Khi đến thời điểm chạy handler, Ansible thực thi handler trên `web01` và `web03`; `web02` không chạy handler này. Không suy luận một host có thay đổi thì mọi host trong group cũng cần reload.

### 4.2. Một handler nhận nhiều thông báo khác nhau

Một handler có thể được notify bởi nhiều task. Tên handler cần giống nhau hoặc các task cùng notify một topic `listen`. Ansible gộp các thông báo trùng tới cùng handler trong hàng đợi hiện tại.

Gộp không có nghĩa là bỏ qua sự khác nhau giữa host: cùng handler có thể chạy trên một số host mà không chạy trên những host còn lại.

## 5. Handler chạy vào thời điểm nào?

Mặc định, handler được xử lý **ở cuối mỗi play**, sau khi các task thông thường của play đã hoàn thành. Ansible không chạy handler ngay khi task notify kết thúc.

Ví dụ:

```yaml
---
- name: Cap nhat cau hinh va kiem tra
  hosts: web
  gather_facts: false

  tasks:
    - name: Update first file
      ansible.builtin.debug:
        msg: "Simulate first configuration update"
      changed_when: true
      notify: Reload service

    - name: Run another task before handler
      ansible.builtin.debug:
        msg: "This task runs before the handler by default."

    - name: Update second file
      ansible.builtin.debug:
        msg: "Simulate second configuration update"
      changed_when: true
      notify: Reload service

    - name: Continue normal task sequence
      ansible.builtin.debug:
        msg: "Normal tasks finish before handler."

  handlers:
    - name: Reload service
      ansible.builtin.debug:
        msg: "Handler runs at the end of this play."
```

Trong ví dụ này `changed_when: true` được dùng để mô phỏng task thay đổi nhằm quan sát vòng đời handler; trong cấu hình thực tế, chỉ dùng changed status phản ánh đúng hành động.

Trình tự kỳ vọng:

1. Task thứ nhất báo changed và notify handler.
2. Task tiếp theo vẫn chạy; handler chưa chạy.
3. Task thứ hai tiếp tục notify cùng handler, thông báo được gộp.
4. Các task thường còn lại trong play hoàn thành.
5. Handler chạy một lần trên host đã nhận thông báo.

### 5.1. Nhiều play trong cùng một playbook

Handler được xử lý ở cuối **play tương ứng**, không chờ toàn bộ playbook kết thúc. Nếu một playbook có:

```yaml
- name: Configure web
  hosts: web
  tasks:
    - name: Update configuration
      ansible.builtin.copy:
        src: files/site.conf
        dest: /etc/example/site.conf
      notify: Reload web
  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded

- name: Verify application
  hosts: web
  tasks:
    - name: Check application
      ansible.builtin.debug:
        msg: "The next play starts after prior play handlers are processed."
```

Handler của play đầu được xử lý trước khi play kế tiếp bắt đầu. Điều này hữu ích khi play sau cần dịch vụ đã nạp cấu hình mới. Tuy nhiên, nếu play đầu bị giới hạn host hoặc một host lỗi, hãy xem xét phạm vi host thực tế và chính sách xử lý lỗi.

## 6. Thứ tự thực thi handler

Handler chạy theo **thứ tự chúng được định nghĩa trong phần handlers**, không theo thứ tự task đã gửi notify.

Ví dụ:

```yaml
tasks:
  - name: Update config
    ansible.builtin.debug:
      msg: "changed"
    changed_when: true
    notify:
      - Restart application
      - Reload proxy

handlers:
  - name: Reload proxy
    ansible.builtin.debug:
      msg: "1 - Reload proxy"

  - name: Restart application
    ansible.builtin.debug:
      msg: "2 - Restart application"
```

Mặc dù task ghi `Restart application` trước `Reload proxy` trong danh sách notify, handler được xử lý theo thứ tự phần khai báo handler: `Reload proxy` trước rồi `Restart application`.

Vì vậy, nếu thứ tự phụ thuộc nghiệp vụ, hãy sắp xếp thứ tự handlers rõ ràng hoặc thiết kế topic/phụ thuộc phù hợp. Không dùng thứ tự các phần tử trong `notify` để giả định thứ tự chạy.

### 6.1. Handler có thể được khai báo qua roles và includes

Trong playbook có roles, handler có thể được nạp từ handler files của role. Handler có tên trùng có thể bị ghi đè theo quy tắc nạp handler; vì vậy nên dùng tên có namespace, ví dụ:

- `webserver : reload nginx`
- `database : reload postgresql`
- `monitoring : refresh agent`

Khi thiết kế role tái sử dụng, topic `listen` thường ổn định hơn việc buộc task bên ngoài biết chính xác tên handler bên trong role.

## 7. Dùng listen để nhiều handler lắng nghe cùng một topic

Thay vì notify trực tiếp tên handler, task có thể gửi một **topic**. Nhiều handler có thể cùng lắng nghe topic đó bằng `listen`.

```yaml
tasks:
  - name: Copy configuration
    ansible.builtin.copy:
      src: files/site.conf
      dest: /etc/example/site.conf
    notify: example service changed

handlers:
  - name: Reload web service
    ansible.builtin.service:
      name: example-web
      state: reloaded
    listen: example service changed

  - name: Refresh monitoring metadata
    ansible.builtin.debug:
      msg: "Monitoring metadata refresh requested."
    listen: example service changed
```

Khi task báo changed, cả hai handler cùng lắng nghe topic `example service changed` được đưa vào xử lý trên host đó. Mỗi handler có vòng đời và trạng thái gộp riêng.

Lợi ích:

- Task chỉ cần biết **sự kiện nghiệp vụ**: cấu hình dịch vụ đã đổi.
- Role có thể cung cấp một hoặc nhiều handler phản ứng mà không làm task phụ thuộc vào tên nội bộ của từng handler.
- Nhiều thành phần có thể cùng phản ứng với một sự kiện, chẳng hạn reload ứng dụng và refresh metadata giám sát.

### 7.1. Listen topic khác tên handler

Trong ví dụ:

- Tên handler là `Reload web service`.
- Topic được lắng nghe là `example service changed`.
- Task notify topic, không cần gọi tên handler.

Tên topic nên ổn định, duy nhất theo ý nghĩa và ít phụ thuộc implementation. Tránh dùng tên quá chung như `changed` hoặc `restart` vì có thể trùng với các handler khác.

### 7.2. Khi nào dùng tên handler, khi nào dùng listen?

| Cách gọi | Ưu điểm | Dùng khi |
| --- | --- | --- |
| `notify: Reload web service` | Rõ handler cụ thể | Playbook nhỏ, chỉ có một phản ứng |
| `notify: example service changed` cùng `listen` | Tách task khỏi handler, hỗ trợ nhiều consumer | Role/collection, nhiều phản ứng cùng một sự kiện |

Một handler có thể vừa có tên riêng vừa lắng nghe topic. Task có thể notify tên handler hoặc topic theo thiết kế. Tránh notify lặp cả tên handler và topic nếu chúng cùng đưa handler ấy vào một hàng đợi, vì không tăng tác dụng.

## 8. Chủ động chạy hàng đợi với meta: flush_handlers

Đôi khi bạn cần handler chạy **giữa play**, ví dụ cập nhật cấu hình, yêu cầu reload dịch vụ, rồi chạy task kiểm tra trạng thái dịch vụ ngay sau đó.

Dùng:

```yaml
- name: Update service configuration
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
  notify: Reload example service

- name: Flush all notified handlers now
  ansible.builtin.meta: flush_handlers

- name: Verify service after reload
  ansible.builtin.command:
    argv:
      - /usr/bin/systemctl
      - is-active
      - example-web
  register: service_state
  changed_when: false
```

Khi Ansible gặp `meta: flush_handlers`, tất cả handler đang chờ trên host tương ứng được xử lý theo thứ tự khai báo. Task tiếp theo chạy sau khi hàng đợi đó được xử lý.

**Flush không có nghĩa là chạy tất cả handler vô điều kiện.** Chỉ những handler đã nhận notify và đang chờ mới chạy. Nếu không task nào báo changed, flush không tự reload dịch vụ.

### 8.1. Sau flush, task mới vẫn có thể notify lại

Một play có thể có nhiều đợt cập nhật:

1. Task nhóm A notify handler.
2. `flush_handlers` chạy handler đang chờ.
3. Task nhóm B thay đổi cấu hình và notify lại.
4. Một lần flush sau hoặc cuối play xử lý thông báo mới.

Điều này hữu ích nếu một bước sau cần dịch vụ đã reload trước khi tiếp tục. Tuy nhiên, mỗi lần flush có thể tạo thêm một lần reload; chỉ dùng khi thứ tự phụ thuộc thật sự cần.

### 8.2. Flush theo host, không phải một lệnh restart toàn cụm

Handler vẫn thực thi trên từng host được notify. Nếu chỉ `web01` thay đổi, flush không tự khiến `web02` reload. Cơ chế này rất quan trọng khi triển khai nhiều máy theo nhóm hoặc rolling update.

## 9. Điều gì xảy ra khi một task thất bại sau notify?

Mặc định, nếu một host đã nhận notify handler nhưng sau đó **một task khác trên cùng host thất bại**, Ansible thường không chạy handler đã chờ trên host đó. Mục đích là tránh phản ứng trên một host đang ở trạng thái lỗi không hoàn chỉnh.

Ví dụ:

```yaml
tasks:
  - name: Update application config
    ansible.builtin.copy:
      src: files/app.conf
      dest: /etc/example/app.conf
    notify: Reload application

  - name: A later task fails
    ansible.builtin.command:
      argv:
        - /usr/bin/false

handlers:
  - name: Reload application
    ansible.builtin.debug:
      msg: "Would reload application"
```

Nếu task copy báo changed và task `false` thất bại, host trở thành failed; handler đang chờ có thể không được chạy theo mặc định. Hệ thống có thể đang có file cấu hình mới nhưng dịch vụ chưa nạp file đó. Đây là tình huống cần xử lý trong thiết kế playbook.

### 9.1. force_handlers

Có thể dùng `force_handlers: true` ở cấp play:

```yaml
- name: Update and apply service configuration
  hosts: web
  force_handlers: true
  tasks:
    - name: Update config
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
      notify: Reload application

    - name: A later task fails
      ansible.builtin.command:
        argv:
          - /usr/bin/false

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

Với `force_handlers: true`, handler đã được notify có thể vẫn chạy ngay cả khi task khác trên host thất bại. Có thể cấu hình ở play hoặc qua thiết lập phù hợp của Ansible.

**Giới hạn:** force handlers không giúp thực thi trên host không thể kết nối (`UNREACHABLE`). Nó cũng không biến handler chưa được notify thành handler cần chạy. Cần xem xét liệu reload trong trạng thái triển khai không hoàn chỉnh có an toàn hay không trước khi bật tùy chọn này.

### 9.2. Chọn chính sách theo dịch vụ

| Tình huống | Hướng xử lý |
| --- | --- |
| File mới hợp lệ, task kiểm tra không liên quan bị lỗi | Có thể cần handler chạy để dịch vụ không giữ cấu hình cũ |
| File có thể chưa hoàn chỉnh hoặc tác vụ chuẩn bị thất bại | Không nên tự động force reload khi chưa xác thực |
| Host mất kết nối sau notify | Không thể dựa vào force_handlers để chạy từ xa |
| Playbook có bước validate cấu hình | Thực hiện validation trước khi cho phép reload; dùng thứ tự task/handler phù hợp |

Đối với dịch vụ quan trọng, cách tốt hơn là kiểm tra cú pháp trước khi thay file bằng tham số `validate` của module copy/template (nếu công cụ hỗ trợ), hoặc tách bước validate và apply rõ ràng.

## 10. Handler, changed_when và failed_when

Handler phụ thuộc vào trạng thái changed của task gửi notify. Vì vậy, dùng `changed_when` hoặc `failed_when` cần rất cẩn thận.

### 10.1. changed_when: false ngăn notify

Ví dụ lệnh chỉ đọc:

```yaml
- name: Read service version
  ansible.builtin.command:
    argv:
      - /usr/bin/example
      - --version
  register: version_result
  changed_when: false
  notify: Refresh service
```

Task được đánh dấu không đổi, nên notify không phát sinh dù lệnh đã chạy. Nếu dùng `changed_when: false` cho một task thật sự cập nhật cấu hình, handler sẽ không chạy theo mong muốn.

### 10.2. changed_when có điều kiện

Nếu một lệnh tự quản lý thay đổi và Ansible không thể suy ra trạng thái, có thể xác định rõ:

```yaml
- name: Run configuration command
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-config
      - apply
  register: config_result
  changed_when: "'updated' in config_result.stdout"
  notify: Reload application
```

Trong ví dụ, chỉ khi output chứa `updated` thì task báo changed và notify. Điều kiện phải phản ánh kết quả thật của công cụ; không chọn một chuỗi tùy ý chỉ để kích hoạt handler.

### 10.3. failed_when không phải cơ chế notify

`failed_when` quyết định kết quả task có bị xem là failed hay không; nó không thay thế logic changed. Một task không failed nhưng changed false vẫn không notify. Một task có changed true nhưng sau đó host bị failed có thể khiến handler bị bỏ qua theo chính sách mặc định.

## 11. Handler có thể dùng biến và become

Handler là task Ansible nên có thể dùng module, biến, điều kiện và quyền nâng cao như task thông thường.

```yaml
handlers:
  - name: Reload selected daemon
    ansible.builtin.service:
      name: "{{ service_name }}"
      state: reloaded
    become: true
    when: service_name is defined
```

Khi dùng biến trong handler:

- Biến được giải quyết theo host và ngữ cảnh thực thi handler.
- Nếu biến bắt buộc, nên xác thực trước khi gửi notify; không nên để handler đến cuối play mới phát hiện thiếu dữ liệu.
- Cùng handler có thể chạy trên nhiều host với giá trị biến khác nhau.
- Với bí mật, không in ra output và áp dụng chính sách `no_log` phù hợp.

Nếu một handler cần chạy trên một host đặc biệt hoặc được delegate, hãy xác định rõ host gốc, host được ủy quyền và nơi dịch vụ thực sự tồn tại. `notify` được phát sinh trong ngữ cảnh host của task; không giả định một host notify sẽ tự tạo phản ứng trên một host khác.

## 12. Handler trong roles và collections

Khi tổ chức tự động hóa thành role, phần task và handler thường được tách riêng:

```text
roles/
└── webserver/
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── templates/
    │   └── site.conf.j2
    └── defaults/
        └── main.yml
```

Trong `roles/webserver/tasks/main.yml`:

```yaml
- name: Deploy site configuration
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/example/site.conf
    owner: root
    group: root
    mode: "0644"
  notify: webserver : reload service
```

Trong `roles/webserver/handlers/main.yml`:

```yaml
- name: Reload webserver service
  ansible.builtin.service:
    name: example-web
    state: reloaded
  listen: webserver : reload service
```

Topic có namespace giúp hạn chế xung đột khi nhiều role được nạp cùng lúc. Cũng có thể dùng tên handler đầy đủ theo quy tắc Ansible, nhưng `listen` giúp tách giao diện sự kiện của role khỏi tên hành động nội bộ.

**Lưu ý:** Handler do role cung cấp chỉ có thể được notify khi role/handler đã được nạp vào play theo thứ tự phù hợp. Nếu một task notify tên handler chưa được Ansible biết, sẽ có lỗi không tìm thấy handler hoặc không xử lý được notify. Tổ chức thứ tự role/include và tên topic rõ ràng để tránh lỗi này.

## 13. Bài lab tự chứa trên localhost: quan sát notify và gộp thông báo

Ví dụ này không cần SSH đến máy thật. Nó dùng `debug` và `changed_when: true` để **mô phỏng task có thay đổi**, qua đó chỉ quan sát cơ chế handler. Không dùng kiểu ép changed này trong task chỉ đọc hoặc trong cấu hình thực tế.

Tạo file `handlers-lab.yml`:

```yaml
---
- name: Quan sat thoi diem va gop notify
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Simulate first config change
      ansible.builtin.debug:
        msg: "First configuration updated"
      changed_when: true
      notify: Apply service reaction

    - name: Simulate second config change
      ansible.builtin.debug:
        msg: "Second configuration updated"
      changed_when: true
      notify: Apply service reaction

    - name: Simulate a task with no change
      ansible.builtin.debug:
        msg: "Nothing changed here"
      changed_when: false
      notify: Apply service reaction

    - name: Normal task before handlers
      ansible.builtin.debug:
        msg: "Normal task runs before the handler."

  handlers:
    - name: Print one merged reaction
      ansible.builtin.debug:
        msg: "Handler executed once after two notifications."
      listen: Apply service reaction
```

Chạy:

```bash
ansible-playbook -i localhost, handlers-lab.yml
```

Kết quả cần quan sát:

1. Hai task đầu báo changed; cả hai notify cùng topic.
2. Task thứ ba báo ok do `changed_when: false`, nên không thêm thông báo.
3. Task bình thường cuối chạy trước handler.
4. Handler được thực thi một lần trên localhost ở cuối play.

Đây là mô phỏng luồng notify, không khởi động/reload dịch vụ thật. Khi dùng service module, cần môi trường có service manager và quyền phù hợp.

### 13.1. Thử flush_handlers

Thay phần task bằng:

```yaml
tasks:
  - name: Simulate configuration update
    ansible.builtin.debug:
      msg: "Configuration changed"
    changed_when: true
    notify: Apply service reaction

  - name: Flush handler queue
    ansible.builtin.meta: flush_handlers

  - name: Task after flush
    ansible.builtin.debug:
      msg: "This runs after handler."
```

Giữ phần `handlers:` như ví dụ trước. Kết quả mong đợi là handler in thông báo **trước** task `Task after flush`. Bỏ `flush_handlers`, handler sẽ chạy sau các task bình thường ở cuối play.

### 13.2. Thử gộp notify trên nhiều host

Có thể tạo inventory localhost logic nhiều alias để học về phạm vi, nhưng cần lưu ý mỗi alias là một inventory host riêng. Trong triển khai thật, hãy dùng các managed node có kết nối riêng để quan sát handler được chạy trên từng host. Nguyên tắc là: mỗi host có hàng đợi riêng; các notify trùng cùng handler trên một host được gộp, nhưng những host khác có changed vẫn chạy handler của chính chúng.

## 14. Chẩn đoán lỗi handler thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Task báo changed nhưng handler không chạy | Task thất bại sau notify, handler bị bỏ qua do host failed; handler không được nạp; notify sai tên/topic | Kiểm tra log theo host, tên handler/listen và failure policy |
| Task copy báo ok nên handler không chạy | File đã đúng nội dung/metadata | Đây là hành vi mong đợi; xác minh file có thực sự cần thay đổi |
| Handler chạy nhiều lần trong một play | Nhiều handler khác nhau cùng được kích hoạt, hoặc có nhiều đợt flush/notify sau flush | Xem chính xác handler nào chạy và các mốc flush |
| Handler chạy cuối play thay vì ngay sau notify | Đó là mặc định | Thêm `meta: flush_handlers` nếu task sau cần handler đã hoàn thành |
| Handler chạy sai thứ tự mong đợi | Handler xử lý theo thứ tự khai báo, không theo thứ tự notify | Sắp xếp phần `handlers:` hoặc thiết kế topic rõ |
| Một host reload dù file trên host đó không đổi | Task báo changed không chính xác hoặc task khác trên host cũng notify | Kiểm tra `changed_when`, tất cả task notify và host result |
| Handler không chạy trên host bị unreachable | Không có kết nối để thực thi handler | Khôi phục connection và xử lý host theo quy trình riêng |
| Notify topic không kích hoạt handler | Tên topic không khớp `listen` hoặc handler chưa được nạp | Đối chiếu tên chính xác, role order và play scope |
| Handler được notify từ task trong loop | Nhiều item thay đổi nhưng cùng một handler được gộp | Đây là hành vi hữu ích; handler thường chạy một lần trên host |
| Dùng `force_handlers` nhưng vẫn không xử lý được host mất kết nối | force không vượt qua trạng thái unreachable | Khôi phục kết nối hoặc lên kế hoạch xử lý host riêng |
| Handler reload khi cấu hình sai | Task gửi notify trước khi validate thành công hoặc validator không có | Validate trước khi triển khai/notify; chỉ reload khi file hợp lệ |
| `changed_when: false` khiến service không reload | Task thay đổi bị ép báo không đổi | Sửa logic changed status để phản ánh thay đổi thực |

Khi debug, bắt đầu từ ba câu hỏi:

1. Task gửi notify có thực sự báo `changed` trên host đó không?
2. Handler hoặc topic đã được nạp và tên có khớp chính xác không?
3. Host có bị failed/unreachable trước thời điểm xử lý handler không?

Nếu cả ba câu trả lời đều đúng theo thiết kế, hãy xem handler có điều kiện `when`, task có `flush_handlers`, thứ tự handler và các nguồn notify khác.

## 15. Quy trình thiết kế handler an toàn cho dịch vụ thật

Với một dịch vụ production, nên tổ chức chuỗi công việc:

1. **Render/copy file cấu hình** vào đúng đường dẫn và quyền.
2. **Validate file** bằng công cụ phù hợp trước khi áp dụng, nếu module hỗ trợ `validate`.
3. Chỉ khi file thay đổi thành công, **notify một topic** mang ý nghĩa như `example service config changed`.
4. Để handler **reload** dịch vụ vào cuối play, tránh nhiều lần reload cho nhiều file.
5. Nếu task kế tiếp cần dịch vụ đã nạp cấu hình mới, dùng `meta: flush_handlers` tại vị trí có chủ đích.
6. Sau handler, kiểm tra trạng thái hoặc health endpoint.
7. Khi rollout nhiều host, kết hợp `serial`, `max_fail_percentage`, giới hạn host và chiến lược rollback phù hợp; không dùng flush tùy tiện khiến mỗi host reload quá sớm.
8. Kiểm soát `force_handlers`: chỉ bật khi đã đánh giá tác động của việc handler chạy sau lỗi.

Một ví dụ khung:

```yaml
---
- name: Deploy validated service configuration
  hosts: web
  become: true
  serial: 1
  gather_facts: false

  tasks:
    - name: Install service configuration
      ansible.builtin.copy:
        src: files/example.conf
        dest: /etc/example/example.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/bin/example-web --check-config %s"
      notify: Reload example web

    - name: Validate and apply queued changes before health check
      ansible.builtin.meta: flush_handlers

    - name: Check service state
      ansible.builtin.command:
        argv:
          - /usr/bin/systemctl
          - is-active
          - example-web
      changed_when: false
      register: web_state
      failed_when: web_state.rc != 0

  handlers:
    - name: Reload example web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Đây là khung minh họa; đường dẫn validator, service name và khả năng reload phụ thuộc phần mềm/cấu hình thật. Thay bằng giá trị hợp lệ trong môi trường thử nghiệm trước. Nếu module copy không thể validate theo lệnh tương ứng, cần tách bước kiểm tra phù hợp trước khi task thay file.

### 15.1. Vì sao không đặt restart trực tiếp sau từng file?

Nếu có năm file cấu hình cùng ảnh hưởng đến một daemon, năm task copy có thể đều notify cùng handler. Gộp thông báo làm daemon chỉ reload một lần ở cuối play, giảm thao tác và tránh tải lại dịch vụ khi cấu hình chưa được cập nhật đầy đủ.

Tuy vậy, nếu file đầu cần reload trước khi có thể xử lý file kế tiếp, đây có thể là hai đợt thay đổi có chủ ý. Khi đó chia nhóm task và đặt flush tại ranh giới cần thiết.

## 16. Câu hỏi tự kiểm tra

Trước khi chạy trên dịch vụ thật, kiểm tra cú pháp và danh sách host:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

Check mode chỉ mô phỏng những module hỗ trợ chế độ này; handler/service và task phụ thuộc trạng thái trước đó có thể không phản ánh đầy đủ lượt chạy thật. Diff có thể tiết lộ nội dung file nhạy cảm, vì vậy phải kiểm soát output hoặc tắt diff cho task có secret.

1. Handler được xếp hàng khi nào: lúc task bắt đầu, lúc task kết thúc hay chỉ khi task báo changed?
2. Ba task trên cùng host cùng notify một handler thì handler chạy bao nhiêu lần trong cùng một đợt xử lý?
3. Vì sao một handler có thể chạy trên web01 nhưng không chạy trên web02?
4. Mặc định handler được chạy ở đâu trong play?
5. Vì sao thứ tự handler chạy không nhất thiết theo thứ tự trong danh sách notify?
6. `listen` giúp tách task khỏi handler như thế nào?
7. `meta: flush_handlers` có chạy tất cả handler hay chỉ handler đang chờ?
8. Sau một lần flush, task sau có thể notify handler lần nữa không?
9. Khi task sau notify bị failed, handler được xử lý thế nào theo mặc định?
10. `force_handlers: true` có thể khắc phục host unreachable không?
11. Vì sao `changed_when: false` có thể làm task cấu hình không kích hoạt handler?
12. Khi triển khai service, tại sao cần validate cấu hình trước khi reload?
13. Nếu một role muốn phát thông báo cho nhiều consumer, nên dùng tên handler trực tiếp hay topic `listen`?
14. Vì sao handler nên được thiết kế theo host và không giả định một notify thay đổi toàn bộ cụm?

**Tiêu chí hoàn thành:** Bạn có thể dự đoán đúng host và thời điểm handler chạy, giải thích cơ chế gộp notify, chọn giữa tên handler và topic listen, chủ động flush khi cần, và xử lý failure/force_handlers có đánh giá rủi ro.

## Tài liệu tham khảo

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Defining handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html#defining-handlers)
- [Ansible — Running handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html#running-handlers)
- [Ansible — Handler insertion order](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html#handler-insertion-order)
- [Ansible — Error handling and force handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — ansible.builtin.service](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

