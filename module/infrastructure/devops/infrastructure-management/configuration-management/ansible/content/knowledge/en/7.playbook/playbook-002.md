# Đặt tên play và task để diễn giải mục đích thay đổi trong Ansible

## 1. Vì sao tên play và task là một phần của thiết kế tự động hóa?

Khi đọc một playbook, người vận hành cần hiểu **hệ thống nào đang được tác động, trạng thái nào cần đạt và vì sao bước đó tồn tại**. Khi chạy playbook, họ còn cần biết bước nào thành công, bước nào có thay đổi, bước nào bị bỏ qua hoặc thất bại. Trường `name` của **play** và **task** giúp truyền đạt những thông tin ấy ngay trong mã YAML và trong đầu ra thực thi Ansible.

Trong mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, người học xây dựng năng lực tự động hóa cấu hình qua inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault và các bước kiểm tra thay đổi. Đặt tên rõ ràng là một thói quen xuyên suốt: khi playbook chạy trên nhiều máy, log có tên giàu ý nghĩa sẽ giúp rà soát phạm vi thay đổi, phân tích lỗi và phối hợp vận hành nhất quán.

So sánh hai dòng log minh họa:

```text
TASK [Run command] *******************************************
TASK [Kiểm tra cú pháp cấu hình Nginx trước khi tải lại] *******
```

Dòng thứ hai giúp người đọc đoán được mục đích và vị trí của task trong quy trình. Để biết chính xác điều gì xảy ra, vẫn cần nhìn vào module, tham số, điều kiện và trạng thái trả về: tên là **tài liệu vận hành**, không thay thế logic chương trình.

Sau bài này, bạn có thể:

1. Phân biệt ý nghĩa `name` ở cấp play, task, block và handler.
2. Đặt tên hướng tới **mục tiêu và trạng thái mong muốn**, tránh các tên chung chung như “Run”, “Task 1” hoặc “Fix”.
3. Viết playbook có đầu ra dễ đọc khi chạy trên nhiều host, kể cả task dùng loop và handler.
4. Hiểu tác động của tên task với `--list-tasks`, `--step`, `--start-at-task` và công cụ `ansible-lint`.
5. Review tên trong playbook và role để phát hiện phạm vi mơ hồ, ngụ ý sai hoặc làm lộ dữ liệu nhạy cảm.

## 2. Trường name nằm ở đâu?

Một **playbook** thường là danh sách các **play** theo thứ tự. Mỗi play chỉ định tập máy đích bằng `hosts`, sau đó chứa các task và có thể chứa handlers, pre_tasks, post_tasks hoặc roles. Trường `name` có thể xuất hiện ở nhiều cấp:

```yaml
---
- name: Duy trì cấu hình web server của môi trường production  # Tên play
  hosts: web_prod
  become: true
  tasks:
    - name: Bảo đảm gói Nginx đã được cài đặt             # Tên task
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Thực hiện các bước kiểm tra cấu hình          # Tên block
      block:
        - name: Kiểm tra cú pháp file cấu hình Nginx      # Tên task trong block
          ansible.builtin.command:
            cmd: nginx -t
          changed_when: false
```

| Cấp | `name` mô tả điều gì? | Khi quan sát thực thi |
| --- | --- | --- |
| **Play** | Mục tiêu chung và tập hệ thống được tác động | Xuất hiện ở tiêu đề `PLAY [...]`; tập host thực tế lấy từ `hosts` và inventory |
| **Task** | Một trạng thái hoặc thao tác cụ thể cần thực hiện | Xuất hiện trong `TASK [...]`; kết quả riêng cho từng host có thể là `ok`, `changed`, `failed`, `skipped`... |
| **Block** | Mục tiêu chung của nhóm task, nhất là khi có `rescue` hoặc `always` | Giúp đọc mã và diễn giải ý định của các bước liên quan; log mặc định chủ yếu hiển thị tên các task bên trong |
| **Handler** | Hành động phản ứng khi được `notify` sau một thay đổi | Xuất hiện dưới nhãn `RUNNING HANDLER [...]` khi handler được kích hoạt |

Ansible **cho phép bỏ `name` ở nhiều cấp**, nhưng tài liệu chính thức khuyến nghị đặt tên cho plays, tasks và blocks để dễ đọc, bảo trì và debug. `ansible-lint` còn có những quy tắc kiểm tra riêng về tên.

### Tên khác với phần quyết định hành vi

Trong ví dụ:

```yaml
- name: Bảo đảm gói Nginx đã được cài đặt
  ansible.builtin.apt:
    name: nginx
    state: present
```

Trường `- name` đầu tiên là tên task cho người đọc; `name: nginx` nằm trong tham số của module `ansible.builtin.apt`, chỉ định **tên gói** cần cài. Hai trường tuy cùng tên `name` nhưng có **vai trò khác nhau và nằm ở hai cấp YAML khác nhau**.

Nếu đổi tên task thành “Xóa Nginx” nhưng vẫn giữ `state: present`, Ansible **vẫn bảo đảm gói được cài**. Tên task không thay thế điều kiện thực thi, module hoặc tham số. Cách đặt tên phải luôn khớp hành vi thật để tránh đánh lừa người vận hành.

## 3. Một tên tốt trả lời được ba câu hỏi

Thay vì mô tả thao tác quá chung, hãy thử xây tên bằng công thức:

**Động từ/Trạng thái mong muốn + Đối tượng + Ngữ cảnh hoặc mục đích quan trọng**.

Ví dụ:

- **Bảo đảm Nginx đã được cài đặt trên các máy web**.
- **Duy trì cấu hình NTP theo máy chủ thời gian của tổ chức**.
- **Triển khai file cấu hình ứng dụng từ template đã được duyệt**.
- **Kiểm tra cú pháp Nginx trước khi tải lại cấu hình**.

Đây là **quy tắc diễn đạt**, không phải cú pháp bắt buộc của Ansible. Không cần ép mọi tên có đủ ba thành phần nếu ngữ cảnh đã rõ.

| Tên mơ hồ | Tên dễ hiểu hơn | Lý do |
| --- | --- | --- |
| `Setup` | `Bảo đảm Nginx đã được cài đặt trên web server` | Nêu đối tượng và trạng thái kỳ vọng |
| `Copy file` | `Triển khai cấu hình reverse proxy từ template` | Biết file phục vụ mục đích gì |
| `Run script` | `Kiểm tra quyền truy cập thư mục dữ liệu trước khi triển khai` | Nêu lý do cần chạy |
| `Update` | `Cập nhật chỉ số giới hạn kết nối Nginx` | Chỉ ra phần cấu hình sẽ thay đổi |
| `Restart` | `Tải lại Nginx khi cấu hình được cập nhật` | Phân biệt restart với reload và điều kiện kích hoạt |
| `Task 3` | `Bảo đảm tài khoản dịch vụ deploy tồn tại` | Có thể tra cứu trong log mà không phải mở file |
| `Config` | `Duy trì cấu hình logging cho web production` | Cho biết phạm vi và lĩnh vực cấu hình |

Tên task nên đúng mức chi tiết:

- **Quá ngắn:** “Install”, “Configure” hoặc “Fix” khó phân biệt khi có hàng chục task.
- **Quá dài:** liệt kê đủ đường dẫn, tham số và bối cảnh kỹ thuật vào tên làm log khó đọc; thông tin chi tiết đã có trong module.
- **Quá hứa hẹn:** “Bảo đảm ứng dụng hoàn toàn an toàn” khi task chỉ thiết lập một quyền file khiến người đọc hiểu sai mức bảo đảm.
- **Quá gắn triển khai:** “Chạy lệnh apt install nginx” mô tả công cụ hiện tại; “Bảo đảm gói Nginx đã được cài đặt” mô tả trạng thái mong muốn và dễ giữ ý nghĩa nếu module thay đổi.

### Chọn động từ nhất quán

| Động từ/nhóm diễn đạt | Dùng khi | Ví dụ |
| --- | --- | --- |
| **Bảo đảm / Duy trì** | Module kiểm tra và áp dụng trạng thái mong muốn, có thể không cần thay đổi khi chạy lại | `Bảo đảm dịch vụ Nginx đang chạy` |
| **Triển khai / Đồng bộ** | Đưa artifact, file hoặc template đến vị trí cần thiết | `Triển khai cấu hình ứng dụng từ template` |
| **Kiểm tra / Xác minh** | Task chủ yếu đọc hoặc xác nhận điều kiện | `Kiểm tra cú pháp cấu hình trước khi reload` |
| **Tạo / Xóa / Thu hồi** | Thao tác vòng đời cần được gọi tên chính xác | `Thu hồi tài khoản vận hành đã hết quyền` |
| **Tải lại / Khởi động lại** | Handler hoặc task điều khiển dịch vụ theo tác động cụ thể | `Tải lại Nginx sau khi file cấu hình đổi` |
| **Ghi nhận / Thông báo** | Task phục vụ quan sát, không trực tiếp cấu hình dịch vụ | `Ghi nhận phiên bản cấu hình đã triển khai` |

**Phân biệt trạng thái với sự kiện:** với `ansible.builtin.service: state: started`, tên “Bảo đảm dịch vụ đang chạy” chính xác hơn “Khởi động lại dịch vụ” vì module không yêu cầu restart. Ngược lại, `state: restarted` thực sự yêu cầu khởi động lại, kể cả khi dịch vụ đang hoạt động.

## 4. Cách đặt tên ở cấp play

Play là **đơn vị điều phối**: nó kết hợp mục đích chung với một tập host và các tác vụ. Tên play nên cho phép người đọc nhận ra giai đoạn, đối tượng hoặc kết quả mong muốn mà chưa cần mở từng task.

Ví dụ một triển khai gồm nhiều play:

```yaml
---
- name: Chuẩn bị cấu hình nền cho các máy web production
  hosts: web_prod
  become: true
  tasks:
    - name: Bảo đảm gói Nginx được cài đặt
      ansible.builtin.package:
        name: nginx
        state: present

- name: Kiểm tra trạng thái dịch vụ trên các máy web production
  hosts: web_prod
  gather_facts: false
  tasks:
    - name: Đọc trạng thái dịch vụ Nginx để xác minh triển khai
      ansible.builtin.command:
        cmd: systemctl is-active nginx
      changed_when: false
```

Ví dụ giả định managed node sử dụng systemd và có Nginx; play đầu cần quyền cài gói, play thứ hai chạy lệnh kiểm tra. Trong hệ thống khác, cần thay module và phương thức kiểm tra phù hợp. Việc đặt tên play “Kiểm tra...” giúp đọc log phân biệt rõ **giai đoạn thay đổi** với **giai đoạn xác minh**.

Một số câu hỏi nên tự đặt trước khi chốt tên play:

1. Phạm vi đang chạy thuộc nhóm **web**, **database** hay toàn bộ hạ tầng?
2. Đây là bước **cài đặt ban đầu**, **duy trì trạng thái**, **chuyển đổi** hay **xác minh**?
3. Nếu có nhiều môi trường, tên có cần phân biệt **production/staging** không?
4. Khi chạy từng play theo thứ tự, tên của chúng có kể được tiến trình thay đổi không?

Tên play vẫn chỉ là **mô tả**; `hosts` và inventory mới quyết định tập máy thực tế. Một play tên “Triển khai production” nhưng có `hosts: all` sẽ vẫn nhắm đến tất cả host được chọn theo inventory và các giới hạn chạy tương ứng. Luôn kiểm tra host pattern thay vì tin vào tên.

## 5. Ví dụ hoàn chỉnh: playbook có tên rõ mục đích

Giả sử tổ chức dùng hai máy Ubuntu thuộc nhóm `web_prod`; control node đã cài Ansible, SSH kết nối được và tài khoản có quyền `sudo`. Đây là ví dụ cấu hình Nginx có thể sử dụng trong môi trường thử nghiệm được phép quản lý.

**File `inventory.ini`** minh họa:

```ini
[web_prod]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
```

Các địa chỉ `192.0.2.x` là IP dành cho tài liệu; cần thay bằng địa chỉ máy thật khi muốn chạy. Bản thân ví dụ không chứa khóa riêng hoặc mật khẩu.

**File `site.yml`:**

```yaml
---
- name: Duy trì Nginx và cấu hình HTTP chung trên web production
  hosts: web_prod
  become: true

  tasks:
    - name: Bảo đảm gói Nginx đã được cài đặt
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true

    - name: Bảo đảm dịch vụ Nginx đang chạy và tự khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Triển khai giới hạn dung lượng request HTTP
      ansible.builtin.copy:
        dest: /etc/nginx/conf.d/30-request-size.conf
        content: |
          # Managed by Ansible
          client_max_body_size 10m;
        owner: root
        group: root
        mode: '0644'
      notify: Tải lại Nginx khi cấu hình HTTP thay đổi

  handlers:
    - name: Tải lại Nginx khi cấu hình HTTP thay đổi
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Phân tích cách tên kể câu chuyện thay đổi:**

| Tên | Điều người vận hành đọc được |
| --- | --- |
| `Duy trì Nginx và cấu hình HTTP chung trên web production` | Play tác động đến các web server thuộc production để duy trì dịch vụ và cấu hình |
| `Bảo đảm gói Nginx đã được cài đặt` | Gói có thể đã tồn tại; mục tiêu là `state: present`, không phải buộc cài lại |
| `Bảo đảm dịch vụ Nginx đang chạy và tự khởi động` | Đúng với `state: started` và `enabled: true` |
| `Triển khai giới hạn dung lượng request HTTP` | Thao tác ghi file có mục đích điều chỉnh giới hạn request |
| `Tải lại Nginx khi cấu hình HTTP thay đổi` | Handler reload Nginx khi được notify vì task báo `changed` |

Handler được khai báo trong `handlers`. Task `copy` dùng `notify` với tên handler. Khi file không thay đổi, task copy thông thường báo `ok` và không tự phát sinh thông báo mới tới handler. Khi file thay đổi, Ansible đánh dấu handler cần chạy; handler mặc định được chạy ở điểm flush thích hợp của play. Ví dụ này gọi **reload**, không phải restart, nên tên phải phản ánh đúng hành vi `state: reloaded`.

Lưu ý `content` trong ví dụ phù hợp cho một directive Nginx được khai báo trong ngữ cảnh `http` qua `conf.d` của bản cài thông dụng. Với cấu trúc Nginx khác, cần xác minh file nào được include và chạy kiểm tra cú pháp trước khi đưa vào hệ thống thật. Dùng `template` thay `copy` khi nội dung có biến Jinja2; mục tiêu đặt tên vẫn như nhau.

### Tên xuất hiện trong đầu ra như thế nào?

Một số dòng **minh họa hình thức** của output:

```text
PLAY [Duy trì Nginx và cấu hình HTTP chung trên web production] ***

TASK [Bảo đảm gói Nginx đã được cài đặt] ***********************
ok: [web01]
changed: [web02]

TASK [Triển khai giới hạn dung lượng request HTTP] *************
changed: [web01]
ok: [web02]

RUNNING HANDLER [Tải lại Nginx khi cấu hình HTTP thay đổi] ******
changed: [web01]
```

Giá trị `ok` hoặc `changed` trong ví dụ chỉ để đọc cấu trúc log; kết quả thật phụ thuộc trạng thái từng máy và phiên bản Ansible. Tên nhất quán giúp nhanh chóng liên hệ từng dòng output với task trong mã nguồn.

## 6. Viết lại task mơ hồ thành task diễn đạt trạng thái

### 6.1. Trước: tên chỉ nói “làm gì đó”

```yaml
---
- hosts: web_prod
  become: true
  tasks:
    - name: Setup
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Service
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Play không có tên. Hai task đúng cú pháp nhưng phần `name` không cho biết gói hoặc trạng thái dịch vụ, nên log sẽ khó phân biệt khi playbook có nhiều gói và dịch vụ.

### 6.2. Sau: tên phù hợp hành vi và mục đích

```yaml
---
- name: Chuẩn bị và duy trì Nginx trên web production
  hosts: web_prod
  become: true
  tasks:
    - name: Bảo đảm gói Nginx hiện diện trên máy web
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Bảo đảm Nginx đang chạy và tự khởi động cùng hệ thống
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Ở bản sau, logic module không đổi; chỉ đặt tên để làm rõ **mục tiêu chung** và **trạng thái của từng bước**. Nếu muốn thay hành vi thật, cần sửa module hoặc tham số tương ứng và kiểm thử riêng.

## 7. Đặt tên cho vòng lặp: một task, nhiều đối tượng

Task dùng `loop` có thể áp dụng cho nhiều đối tượng. Nếu tên chung là “Create group”, người xem log chưa biết đối tượng nào đang được xử lý. Có hai kỹ thuật bổ trợ:

1. Đặt tên task mô tả mục tiêu của **toàn bộ vòng lặp**.
2. Dùng `loop_control.label` để rút gọn thông tin của **từng phần tử** trong log.

Ví dụ:

```yaml
- name: Bảo đảm các nhóm dịch vụ tồn tại với GID được quy định
  ansible.builtin.group:
    name: "{{ item.name }}"
    gid: "{{ item.gid }}"
    state: present
  loop:
    - name: appsvc
      gid: 2501
    - name: monitor
      gid: 2502
  loop_control:
    label: "{{ item.name }}"
```

Trong output, tên task mô tả ý định chung; label giúp hiển thị `appsvc` hoặc `monitor` thay vì in toàn bộ mapping. Dùng FQCN `ansible.builtin.group` để biết chính xác module được gọi. Ví dụ yêu cầu môi trường Linux/Unix hỗ trợ module quản lý group và quyền phù hợp.

Bạn cũng có thể đưa biến vào cuối tên task:

```yaml
- name: Bảo đảm gói ứng dụng hiện diện - {{ item }}
  ansible.builtin.package:
    name: "{{ item }}"
    state: present
  loop:
    - curl
    - git
```

Tuy nhiên, **đặt tên tĩnh rồi dùng `loop_control.label` thường đáng tin cậy hơn** khi người xem cần tìm task trong log, công cụ tự động hoặc `--start-at-task`. Ansible Lint có quy tắc `name[template]` khuyến nghị, nếu phải dùng biểu thức Jinja2 trong tên, hãy đặt phần template **cuối tên** và giữ một tiền tố tĩnh nhận diện được task; vẫn cần thận trọng vì có những tình huống tên không render được tại thời điểm công cụ phân tích hoặc chạy.

**Lưu ý bảo mật:** `loop_control.label` chỉ giảm độ dài output, **không phải** biện pháp che bí mật. Nếu item có password/token hoặc module xử lý secret, cân nhắc `no_log: true` và chính sách log tương ứng. Không chèn bí mật vào `name` vì tên có thể được lưu trong log và báo cáo thực thi.

## 8. Tên block, rescue, always: diễn giải chuỗi xử lý lỗi

Khi một quy trình có nhiều bước hoặc đường xử lý lỗi, đặt tên cho block cùng các task bên trong giúp người vận hành nhận ra ý định của từng nhánh.

```yaml
- name: Kiểm tra cấu hình Nginx với thông báo lỗi rõ ràng
  block:
    - name: Xác minh cú pháp cấu hình Nginx
      ansible.builtin.command:
        cmd: nginx -t
      changed_when: false

    - name: Ghi nhận trạng thái cú pháp đã hợp lệ
      ansible.builtin.debug:
        msg: "Cấu hình Nginx hợp lệ"

  rescue:
    - name: Thông báo cấu hình Nginx không đạt kiểm tra cú pháp
      ansible.builtin.debug:
        msg: "Cần kiểm tra log Nginx và sửa cấu hình trước khi reload"

    - name: Dừng play trên host có cấu hình Nginx sai
      ansible.builtin.fail:
        msg: "Kiểm tra cú pháp Nginx thất bại"

  always:
    - name: Ghi nhận đã kết thúc bước xác minh cấu hình
      ansible.builtin.debug:
        msg: "Đã xử lý xong bước kiểm tra trên host"
```

Trong ví dụ, `command` dùng `changed_when: false` vì mục đích là kiểm tra và không yêu cầu thay đổi cấu hình. Nhánh `rescue` được kích hoạt khi task trong `block` báo lỗi thuộc loại có thể xử lý; không nên kỳ vọng `rescue` bắt mọi lỗi kết nối hoặc lỗi cú pháp của playbook. Phần `always` chạy sau xử lý thành công hoặc thất bại theo cơ chế block của Ansible. Đoạn mã giả định có Nginx và không nên dùng để thay thế quy trình kiểm tra deploy thật.

Tên block thể hiện **mục đích quy trình**, các tên task nêu rõ **hành vi từng bước**, còn task `fail` làm cho play tiếp tục báo thất bại thay vì vô tình che giấu lỗi.

## 9. Đặt tên handler, include_tasks, import_tasks và roles

### 9.1. Handler có tên gắn với notify

Tên handler thường được dùng làm định danh trong `notify`, vì vậy đổi tên handler phải kiểm tra các chỗ tham chiếu. Một handler name chung như `Restart service` có thể trùng khi nhiều role cùng cung cấp handler. Trong phạm vi một play, tên handler nên rõ và duy nhất.

```yaml
tasks:
  - name: Triển khai file cấu hình ứng dụng từ template
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/myapp/app.conf
      mode: '0644'
    notify: app_configuration_changed

handlers:
  - name: Khởi động lại dịch vụ myapp sau khi cấu hình đổi
    listen: app_configuration_changed
    ansible.builtin.service:
      name: myapp
      state: restarted
```

Đoạn này minh họa cú pháp, cần có template `app.conf.j2` và dịch vụ `myapp` trong môi trường thật. `listen` là **topic** cho các thông báo, cho phép task gửi `notify: app_configuration_changed` mà không phải tham chiếu trực tiếp tên hiển thị của handler. Cách này thuận lợi khi chỉnh câu chữ của tên handler. Tên trong `listen` phải đủ rõ để các role khác không gửi nhầm thông báo; topic không phải biến Jinja2. Một handler có thể được notify nhiều lần nhưng thường chỉ thực thi một lần tại điểm flush tương ứng.

### 9.2. Task nạp file hoặc role cũng cần tên

Khi playbook lớn, ta tách phần việc thành `tasks/*.yml` hoặc roles. Bước gọi các phần đó cần một tên diễn đạt mục đích:

```yaml
- name: Áp dụng các tác vụ cấu hình SSH theo chính sách hệ thống
  ansible.builtin.import_tasks: tasks/ssh-policy.yml

- name: Nạp tác vụ kiểm tra ứng dụng khi được yêu cầu
  ansible.builtin.include_tasks: tasks/app-health.yml
  when: run_app_health_checks | default(false) | bool
```

Hai file `tasks/ssh-policy.yml` và `tasks/app-health.yml` là **file giả định**; không có nghĩa Ansible tự tạo chúng. Các task bên trong mỗi file vẫn cần `name` riêng, ví dụ “Bảo đảm chỉ giao thức SSH được phép hoạt động” hoặc “Kiểm tra HTTP health endpoint của ứng dụng”.

`import_tasks` xử lý nội dung tĩnh khi phân tích playbook, còn `include_tasks` nạp nội dung động lúc chạy. Điều này ảnh hưởng khả năng liệt kê task trước chạy và `--start-at-task`: các task bên trong `include_*` động không được hỗ trợ làm điểm bắt đầu bằng `--start-at-task` theo cách của task tĩnh.

Nếu tổ chức nhiều role như `nginx`, `hardening` và `monitoring`, tên task nên nêu cả **chức năng** lẫn **đối tượng** để tránh nhiều dòng “Copy file” giống nhau. Có thể áp dụng tiền tố như “Nginx | …” hoặc “SSH | …” khi dự án lớn và nhiều role dùng tên tương tự; giữ quy ước nhất quán, đừng thêm tiền tố dài chỉ để trang trí.

## 10. Tên giúp debug và kiểm soát thay đổi như thế nào?

Sau khi tạo file inventory và playbook, các lệnh dưới đây chạy trên **control node**:

```bash
# Xác minh syntax của playbook, chưa thực thi task
ansible-playbook -i inventory.ini site.yml --syntax-check

# Kiểm tra các host thực sự được chọn theo từng play
ansible-playbook -i inventory.ini site.yml --list-hosts

# Liệt kê các task được xác định tĩnh trước khi chạy
ansible-playbook -i inventory.ini site.yml --list-tasks

# Mô phỏng những thay đổi có thể dự báo; xem diff nếu module hỗ trợ
ansible-playbook -i inventory.ini site.yml --check --diff

# Chạy tương tác, hỏi trước từng task (khi thực sự cần thao tác trên host)
ansible-playbook -i inventory.ini site.yml --step

# Bắt đầu từ một task tĩnh có tên khớp
ansible-playbook -i inventory.ini site.yml \
  --start-at-task "Triển khai giới hạn dung lượng request HTTP"
```

`--list-tasks` không thực thi module và hữu ích để đọc nhanh tên các task mà Ansible có thể xác định trước chạy; các task nạp động qua `include_tasks` có thể chưa xuất hiện đầy đủ. `--step` yêu cầu tương tác để xác nhận từng bước trước khi chạy. `--start-at-task` giúp tiếp tục từ task đã biết, nhưng việc bỏ qua các task trước có thể làm thiếu tiền điều kiện, và tùy chọn này không hoạt động với các task bên trong phần include động. Hãy hiểu trạng thái hệ thống trước khi dùng nó trong production.

Đặc biệt, **`--syntax-check` không xác nhận máy đích truy cập được hoặc hệ thống đáp ứng yêu cầu**, còn `--check` chỉ mô phỏng trong phạm vi module hỗ trợ. Tên tốt cải thiện khả năng rà soát nhưng không thay thế kiểm tra chức năng, idempotency, phân quyền hay đánh giá ảnh hưởng.

### Dùng ansible-lint để kiểm tra tên

Nếu đã cài `ansible-lint` trong môi trường phát triển hoặc CI, bạn có thể chạy:

```bash
ansible-lint site.yml
```

Nhóm quy tắc `name` của ansible-lint có thể phát hiện:

| Quy tắc | Vấn đề nhận diện |
| --- | --- |
| `name[missing]` | Task không có tên |
| `name[play]` | Play không có tên |
| `name[casing]` | Tên không bắt đầu theo quy ước chữ hoa |
| `name[unique]` | Tên task trùng trong một play |
| `name[template]` | Biểu thức Jinja2 nằm ở vị trí gây khó nhận diện task; nên đặt cuối tên nếu cần |
| `name[prefix]` | Quy ước tiền tố cho task trong file con, là quy tắc **tùy chọn** khi bật |

Lỗi chi tiết và việc quy tắc nào bật mặc định phụ thuộc phiên bản/cấu hình `ansible-lint`. `ansible-lint` là công cụ bổ sung, **không phải một action của `ansible-playbook`**; nếu chưa cài nó thì không thể chạy trực tiếp.

Tên trùng không nhất thiết khiến Ansible thực thi sai mọi trường hợp, nhưng nó gây khó tra log, tìm đúng task để debug và sử dụng `--start-at-task`. Với handler, trùng tên còn có thể khiến một handler che khuất handler khác trong phạm vi xử lý.

## 11. Giữ tên ổn định, đầy đủ và an toàn

### Quy ước nhất quán trong dự án

Hãy chọn một ngôn ngữ cho phần lớn tên play/task của mỗi dự án (ví dụ tiếng Việt trong tài liệu học hoặc tiếng Anh trong nhóm vận hành quốc tế) và một dạng ngữ pháp tương đối nhất quán. Có thể đặt tên bằng tiếng Việt có dấu vì YAML hỗ trợ Unicode; nên bảo đảm terminal, callback và hệ thống log hiển thị UTF-8 đúng.

Ưu tiên tên **ổn định qua nhiều lần chạy**. Tên chứa timestamp, ID tạm hoặc giá trị biến không có sẵn khi phân tích playbook sẽ gây khó tra cứu. Khi một task xử lý nhiều item, tên tĩnh kết hợp `loop_control.label` thường hữu ích hơn tên thay đổi với từng item.

### Không đưa secret vào tên

```yaml
# Không nên: nội dung password có thể bị render trong tên task/log
- name: Cap nhat mat khau thanh {{ database_password }}
  ansible.builtin.debug:
    msg: "Khong dung mau nay trong code thuc te"

# Nên: tên mô tả mục đích, không hiển thị secret
- name: Cập nhật mật khẩu tài khoản dịch vụ database
  ansible.builtin.debug:
    msg: "Ví dụ minh họa tên; task thực tế cần module quản lý mật khẩu"
  no_log: true
```

Ví dụ thứ hai chỉ minh họa **quy tắc đặt tên**; `debug` không đổi mật khẩu. Trong triển khai thật, dùng module chuyên dụng, Vault hoặc secret manager để quản lý dữ liệu và kiểm soát quyền xem log. `no_log: true` hạn chế lộ tham số/kết quả của task nhưng **không biến các tên, playbook và hệ thống log thành nơi an toàn để lưu mật khẩu**.

### Đừng để tên thay thế các cơ chế kỹ thuật khác

- **`name`:** mô tả ý định để người đọc và log nhận diện.
- **`tags`:** chọn tập task khi chạy bằng `--tags` hoặc `--skip-tags`.
- **`when`:** quyết định task có thực hiện trên từng host/iteration hay không.
- **`notify`:** kích hoạt handler khi task báo đã thay đổi.
- **`register`:** lưu kết quả để sử dụng ở task sau.
- **`changed_when` / `failed_when`:** điều chỉnh cách Ansible diễn giải kết quả.

Ví dụ, task có tên “Chỉ chạy trên production” **không tự có điều kiện**. Bạn phải chọn đúng `hosts` hoặc thêm điều kiện `when` phù hợp, rồi kiểm tra tập host. Nếu tên nói “Không gây thay đổi”, nhưng module thực hiện thay đổi và không có điều kiện đảm bảo điều đó, tên đang mô tả sai.

## 12. Checklist review tên trước khi đưa playbook vào CI

| Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- |
| Mọi play đã có tên chưa? | Nhìn tên hiểu mục tiêu chính và ngữ cảnh hoặc phạm vi cần thiết |
| Mọi task quan trọng đã có tên chưa? | Tên diễn đạt một hành động/trạng thái có thể quan sát, không phải “Step 1” |
| Tên có đúng module/parameters không? | `state: started` thì không gọi “restart”; `state: absent` thì nói “xóa/loại bỏ” |
| Có thể phân biệt hai task tương tự không? | Tránh tên trùng hoặc quá chung trong cùng play/role |
| Vòng lặp có dễ đọc log không? | Dùng `loop_control.label` phù hợp, không in toàn bộ cấu trúc lớn |
| Tên handler có ổn định và nhất quán với notify/listen không? | Đổi tên không làm sai liên kết thông báo |
| Có lộ bí mật hoặc dữ liệu nhạy cảm không? | Không có token, password, khóa riêng trong tên, label hoặc log |
| Các bước kiểm tra đã chạy chưa? | `--syntax-check`, `--list-hosts`, `--list-tasks` và lint nếu có |

## 13. Bài tập: từ tên chung chung đến tên có giá trị vận hành

Giả sử bạn được giao sửa playbook sau (chỉ là ví dụ để **review tên**, không cần chạy trên máy thật):

```yaml
---
- hosts: app
  become: true
  tasks:
    - name: Do stuff
      ansible.builtin.file:
        path: /var/log/myapp
        state: directory
        owner: myapp
        group: myapp
        mode: '0750'

    - name: Copy
      ansible.builtin.copy:
        src: files/myapp.conf
        dest: /etc/myapp/myapp.conf
        mode: '0640'
      notify: Restart

  handlers:
    - name: Restart
      ansible.builtin.service:
        name: myapp
        state: restarted
```

Bạn cần:

1. Đặt tên play diễn tả hoạt động **duy trì cấu hình và quyền thư mục ứng dụng** trên nhóm `app`.
2. Đổi tên hai task để nêu trạng thái đích: **thư mục log với chủ sở hữu/quyền yêu cầu**, **file cấu hình ứng dụng được triển khai**.
3. Đổi tên handler thành “Khởi động lại dịch vụ myapp khi cấu hình thay đổi”, đồng thời cập nhật `notify` tương ứng; hoặc dùng một `listen` topic ổn định.
4. Thêm một task đọc trạng thái dịch vụ mà không khai báo thay đổi giả, đặt tên “Kiểm tra trạng thái dịch vụ myapp sau triển khai”.
5. Chạy `--syntax-check` và `--list-tasks` nếu có môi trường Ansible, so sánh log dự kiến trước/sau theo khả năng phân biệt các bước.

Một lời giải phần tên của ba task chính có thể là:

```yaml
# Các dòng minh họa thuộc tính name ở đúng cấp cấu hình
- name: Bảo đảm thư mục log myapp có chủ sở hữu và quyền truy cập chuẩn
- name: Triển khai file cấu hình myapp đã được duyệt
- name: Khởi động lại dịch vụ myapp khi file cấu hình thay đổi
```

Ba dòng trên là **phác thảo tên**, không phải task hoàn chỉnh để thực thi; hãy đặt mỗi dòng `- name` vào task/handler tương ứng của ví dụ trước, giữ lại module và tham số hợp lệ.

**Tiêu chí hoàn thành:** một người chưa viết playbook có thể đọc danh sách tên play/task, nêu đúng ý định thay đổi và bước kiểm tra, xác định nơi cần tìm khi một task thất bại; người đó vẫn có thể đối chiếu tên với module/điều kiện để nhận ra những mô tả không đúng.

## Tài liệu tham khảo chính thức

- [Ansible — General tips: Always name plays, tasks, and blocks](https://docs.ansible.com/projects/ansible/latest/user_guide/playbooks_best_practices.html): hướng dẫn dùng tên dễ đọc và phục vụ debug.
- [Ansible — Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): cấu trúc playbook/play/task và ví dụ kết quả thực thi.
- [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): định nghĩa `name`, `notify`, `when`, `tags` và các keyword khác.
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): cách dùng `loop_control.label` để rút gọn thông tin khi lặp.
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, `listen` và cách đặt tên handler.
- [Ansible — Executing playbooks for troubleshooting](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_startnstep.html): `--start-at-task`, `--step` và giới hạn với include động.
- [Ansible Lint — Rule name](https://docs.ansible.com/projects/lint/rules/name/): kiểm tra tính đầy đủ, định dạng, tính duy nhất và Jinja2 trong tên.
