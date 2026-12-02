# Quan hệ giữa inventory, play, task, module, plugin và role trong Ansible

## 1. Nhìn Ansible như một hệ thống thực thi cấu hình

Khi quản lý vài máy chủ, ta có thể đăng nhập SSH và chạy lệnh thủ công. Khi quản lý hàng chục hoặc hàng trăm máy, cách đó khó lặp lại, khó kiểm tra và dễ khiến các máy lệch cấu hình. Ansible cho phép mô tả **trạng thái mong muốn** bằng YAML rồi áp dụng mô tả ấy lên những máy phù hợp.

Để đọc và thiết kế một hệ thống Ansible, cần phân biệt sáu khái niệm có quan hệ chặt chẽ:

- **Inventory** cho biết Ansible có thể quản lý những máy nào, chúng thuộc nhóm nào và một số thông tin để kết nối đến chúng.
- **Play** chọn một tập máy từ inventory và xác định công việc cần áp dụng lên tập máy đó.
- **Task** là một bước công việc trong play hoặc trong role, chẳng hạn bảo đảm gói Nginx đã được cài.
- **Module** cung cấp thao tác mà task yêu cầu, chẳng hạn quản lý gói, tệp, dịch vụ hoặc tài khoản.
- **Plugin** mở rộng cách Ansible lấy inventory, kết nối, xử lý dữ liệu, chuẩn bị thực thi và trình bày kết quả.
- **Role** đóng gói nhiều task cùng biến, handler, template và tài nguyên liên quan để tái sử dụng một chức năng cấu hình.

**Playbook** là tệp YAML chứa một hoặc nhiều play. Vì vậy, playbook là nơi tổ chức các play, còn inventory là nguồn dữ liệu về các máy được quản lý. Hai thành phần này phối hợp với nhau khi chạy `ansible-playbook`.

~~~mermaid
flowchart TD
    BOOK["Playbook: site.yml"] --> PLAY["Play: hosts = web"]
    INV["Inventory: web01, web02 thuộc nhóm web"] -->|"Chọn máy khớp hosts"| PLAY
    PLAY --> ROLE["Role: nginx"]
    PLAY --> DIRECT["Task trực tiếp trong play"]
    ROLE --> ROLE_TASK["Các task trong role"]
    DIRECT --> MODULE["Module: service, apt, template..."]
    ROLE_TASK --> MODULE
    PLUGINS["Plugins: inventory, connection, action, filter, callback..."] -.-> INV
    PLUGINS -. "Hỗ trợ quá trình thực thi" .-> PLAY
    PLUGINS -. "Hỗ trợ xử lý và gọi hành động" .-> ROLE_TASK
~~~

Sơ đồ thể hiện **quan hệ tổ chức và phụ thuộc**, không phải một chuỗi thực thi cứng nhắc. Chẳng hạn, plugin kết nối có thể được Ansible sử dụng trong suốt quá trình chạy, còn plugin filter xử lý biểu thức khi Ansible dựng dữ liệu hoặc mẫu Jinja2.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Inventory | Có những máy/nhóm máy nào? | Nhóm `web` gồm `web01`, `web02` |
| Play | Áp dụng công việc lên nhóm máy nào và trong ngữ cảnh gì? | `hosts: web`, `become: true` |
| Task | Cần thực hiện bước cấu hình nào? | “Bảo đảm dịch vụ Nginx đang chạy” |
| Module | Thao tác cụ thể được thực hiện bằng cách nào? | `ansible.builtin.service` |
| Plugin | Ansible tìm máy, kết nối, xử lý và điều phối ra sao? | Plugin SSH, inventory, filter, callback |
| Role | Đóng gói chức năng cấu hình để dùng lại như thế nào? | Role `nginx` gồm task, handler, template |

## 2. Inventory cung cấp đối tượng quản lý; play chọn đối tượng

Inventory có thể được viết dưới dạng INI, YAML hoặc được tạo động qua inventory plugin. Inventory thường chứa:

- **Host**: tên logic của một máy, như `web01`.
- **Group**: tập host, như `web` hoặc `database`; một host có thể thuộc nhiều group.
- **Biến inventory**: dữ liệu theo host/group như `ansible_host`, `ansible_user` và các giá trị cấu hình riêng.

Ví dụ một inventory YAML tĩnh:

~~~yaml
# inventory.yml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          ansible_user: deploy
        web02:
          ansible_host: 192.0.2.11
          ansible_user: deploy
~~~

`web01` và `web02` là tên host trong Ansible; `ansible_host` xác định địa chỉ kết nối thực tế. Các địa chỉ `192.0.2.x` ở đây chỉ dùng để minh họa tài liệu, không đại diện cho máy chủ có thể kết nối.

Một play chọn nhóm bằng khóa `hosts`:

~~~yaml
- name: Cấu hình máy chủ web
  hosts: web
  gather_facts: true
  become: true
  tasks:
    - name: Bảo đảm Nginx đang chạy
      ansible.builtin.service:
        name: nginx
        state: started
~~~

Với inventory trên, play sẽ hướng đến cả `web01` lẫn `web02`. Một play khác trong cùng playbook có thể dùng `hosts: database` để làm việc với nhóm khác. Khi chạy, tùy chọn `--limit web01` thu hẹp tập host được chọn; nó không sửa nội dung inventory hay playbook.

Inventory **không tự thực hiện task**. Nó chỉ mô tả đối tượng và dữ liệu. Play là nơi kết nối đối tượng đó với công việc. Giá trị biến inventory, biến của play, biến role và các nguồn biến khác sẽ được Ansible kết hợp theo quy tắc độ ưu tiên biến; không nên giả định mọi biến trong inventory luôn thắng hoặc luôn thua mọi nguồn khác.

## 3. Play tổ chức quá trình thực thi; task mô tả từng bước

Một play thường xác định:

- `hosts`: host pattern cần quản lý.
- `become`: có cần nâng quyền trên máy được quản lý hay không.
- `gather_facts`: có thu thập thông tin hệ thống trước các task hay không.
- `vars`: các biến dùng trong play.
- `pre_tasks`, `roles`, `tasks` và `post_tasks`: các nhóm công việc.

**Task** mô tả một hành động có tên, module hoặc action cần gọi, cùng tham số. Task cũng có thể có `when` (điều kiện), `loop` (lặp qua dữ liệu), `register` (lưu kết quả), `notify` (báo handler), `tags` hoặc `delegate_to`.

Ví dụ:

~~~yaml
tasks:
  - name: Bảo đảm gói Nginx đã được cài
    ansible.builtin.apt:
      name: nginx
      state: present
    when: ansible_facts['os_family'] == 'Debian'
~~~

Ở đây:

1. `name` giải thích mục đích của task trong log.
2. `ansible.builtin.apt` xác định module dùng để quản lý gói.
3. `name: nginx` và `state: present` là tham số đầu vào của module.
4. `when` quyết định task có chạy trên một host cụ thể hay bị bỏ qua.

Task **không tương đương với một lệnh shell**. Nhiều module làm việc theo trạng thái mong muốn: nếu gói đã được cài đúng, chạy lại task sẽ không cần cài lần nữa. Đây là tính *idempotence* (chạy lặp mà không tạo thêm thay đổi không cần thiết), một nguyên tắc trọng tâm khi tự động hóa cấu hình. Tuy nhiên, không phải module hay lệnh tùy ý nào cũng tự bảo đảm tính chất này.

Ansible thực hiện task theo các host được chọn; với chiến lược mặc định `linear`, Ansible thường xử lý cùng một bước trên các host trong đợt trước khi chuyển sang bước tiếp theo. Các host có thể được xử lý song song theo cấu hình `forks` và `serial`. Vì thế, “task thứ nhất rồi task thứ hai” là thứ tự logic của play, không có nghĩa mỗi host luôn được xử lý hoàn toàn tuần tự từng máy một.

## 4. Module thực hiện thao tác; plugin hỗ trợ và mở rộng cơ chế thực thi

### Module là gì?

Module là thành phần thực hiện thao tác mà task yêu cầu. Một số module thường gặp:

| Module (FQCN) | Công việc |
|---|---|
| `ansible.builtin.apt` | Quản lý gói trên hệ Debian/Ubuntu |
| `ansible.builtin.dnf` | Quản lý gói trên hệ dùng DNF |
| `ansible.builtin.copy` | Sao chép nội dung/tệp đến host đích |
| `ansible.builtin.template` | Dựng mẫu Jinja2 và triển khai tệp |
| `ansible.builtin.file` | Quản lý thuộc tính, quyền, liên kết và sự tồn tại của tệp/thư mục |
| `ansible.builtin.service` | Quản lý trạng thái dịch vụ |
| `ansible.builtin.user` | Quản lý tài khoản người dùng |

Tên dạng `namespace.collection.module` được gọi là **Fully Qualified Collection Name (FQCN)**. Dùng FQCN giúp tránh nhập nhằng khi có nhiều collection cung cấp tên ngắn giống nhau.

Phần lớn module phục vụ quản lý host đích và thực thi tại môi trường host đó, thông qua cơ chế kết nối do Ansible thiết lập. Tuy nhiên, vị trí thực thi phụ thuộc module/action và các tùy chọn như `delegate_to` hoặc `connection: local`. Không nên áp dụng máy móc quy tắc “mọi module luôn chạy ở máy từ xa”.

### Plugin khác module ở điểm nào?

Plugin là cơ chế mở rộng hoạt động của Ansible. Các loại plugin đảm nhiệm nhiều việc khác nhau:

| Loại plugin | Vai trò trong luồng Ansible |
|---|---|
| Inventory plugin | Tạo danh sách host/group từ nguồn tĩnh hoặc hệ thống bên ngoài |
| Connection plugin | Thiết lập cách Ansible giao tiếp với host, ví dụ qua SSH hoặc WinRM |
| Action plugin | Chuẩn bị/phối hợp xử lý task trên control node, có thể gọi module ở host đích |
| Lookup plugin | Đọc dữ liệu từ nguồn phía control node để dùng trong biểu thức Jinja2 |
| Filter plugin | Biến đổi giá trị trong biểu thức Jinja2, ví dụ chuyển kiểu hoặc xử lý danh sách |
| Become plugin | Hỗ trợ chuyển quyền khi task cần tài khoản có đặc quyền |
| Strategy plugin | Quyết định cách sắp lịch task giữa các host |
| Callback plugin | Xử lý cách ghi log, hiển thị kết quả hoặc phát sự kiện |

**Control node** là nơi chạy lệnh Ansible; **managed node** là host mà Ansible quản lý. Ví dụ, khi dùng `ansible.builtin.template`, biểu thức Jinja2 được dựng ở control node rồi nội dung được đưa đến host đích. Action plugin có thể tham gia chuẩn bị công việc này. Trong khi đó, plugin connection chịu trách nhiệm giao tiếp với host. Các plugin vì vậy tham gia vào nhiều điểm của luồng thực thi, chứ không phải một “bước plugin” duy nhất đứng sau module.

Cách phân biệt hữu ích khi đọc playbook: **task nêu ý định, module cung cấp thao tác, plugin cung cấp cơ chế để Ansible thực hiện thao tác ấy trong môi trường cụ thể**. Một số hành động có xử lý đáng kể ở action plugin; vì vậy ranh giới “module làm hết, plugin chỉ phụ trợ” cũng không tuyệt đối.

## 5. Role gom các task thành một chức năng cấu hình dùng lại

Khi một playbook có nhiều task cài gói, đặt cấu hình, khởi động dịch vụ và xử lý thay đổi, nhét tất cả vào `tasks` sẽ nhanh chóng khó bảo trì. Role tổ chức chúng thành các tệp có nhiệm vụ rõ ràng:

~~~text
ansible-demo/
├── inventory.yml
├── site.yml
└── roles/
    └── nginx/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── templates/
            └── site.conf.j2
~~~

Một role có thể còn có `files/`, `vars/`, `meta/` và các thư mục khác. Những mục chính trong ví dụ:

- `tasks/main.yml`: các task được role thực hiện.
- `defaults/main.yml`: giá trị mặc định có độ ưu tiên thấp, thuận tiện để bên gọi tùy chỉnh.
- `handlers/main.yml`: các tác vụ được kích hoạt qua `notify`, thường dùng để reload/restart dịch vụ sau khi cấu hình thay đổi.
- `templates/`: mẫu Jinja2 mà task có thể triển khai đến host.

Role có thể được gọi trong play qua `roles:` hoặc bằng các cách như `ansible.builtin.import_role` và `ansible.builtin.include_role`. Role **không phải module**: role chứa những task, và mỗi task lại sử dụng module/action phù hợp.

## 6. Ví dụ xuyên suốt: từ inventory tới Nginx chạy trên hai máy

Giả sử `web01` và `web02` là hai máy Ubuntu/Debian đã có kết nối SSH, quyền `sudo` phù hợp, và cần được cấu hình Nginx theo cùng một mẫu. Ta dùng `inventory.yml` ở mục 2, sau đó tạo các tệp sau.

**Tệp `site.yml` — một play áp dụng role và task trực tiếp:**

~~~yaml
- name: Chuẩn hóa các máy chủ web
  hosts: web
  become: true
  gather_facts: true
  vars:
    nginx_port: 8080
  roles:
    - nginx
  tasks:
    - name: Bảo đảm Nginx được bật và đang chạy
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

**Tệp `roles/nginx/defaults/main.yml` — giá trị mặc định của role:**

~~~yaml
nginx_port: 80
~~~

Trong ví dụ này, `nginx_port: 8080` ở `vars` của play ghi đè giá trị mặc định `80` của role. Đây là ví dụ cụ thể về độ ưu tiên biến; Ansible còn có nhiều nguồn biến khác với quy tắc riêng.

**Tệp `roles/nginx/tasks/main.yml` — task thực hiện cấu hình:**

~~~yaml
- name: Cài gói Nginx
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true

- name: Triển khai cấu hình Nginx từ template
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/nginx/conf.d/ansible-demo.conf
    owner: root
    group: root
    mode: '0644'
  notify: Reload nginx
~~~

**Tệp `roles/nginx/templates/site.conf.j2` — mẫu cấu hình:**

~~~nginx
server {
    listen {{ nginx_port }};
    server_name _;

    location / {
        return 200 "Configured by Ansible\n";
    }
}
~~~

**Tệp `roles/nginx/handlers/main.yml` — xử lý khi cấu hình đổi:**

~~~yaml
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
~~~

Ví dụ dùng module `apt` nên dành cho Debian/Ubuntu. Với hệ điều hành khác, cần thay cách cài gói và có thể thay cả đường dẫn cấu hình. Người thực hành phải thay IP minh họa bằng IP thật và bảo đảm Nginx chấp nhận cấu hình được tạo trên hệ thống của mình.

### Ansible xử lý ví dụ này ra sao?

1. `ansible-playbook` đọc `site.yml` và nạp inventory được chỉ định.
2. `hosts: web` chọn `web01` và `web02` từ inventory. Plugin kết nối được dùng để liên lạc với từng máy; `become: true` yêu cầu nâng quyền cho những bước thích hợp.
3. Với `gather_facts: true`, Ansible thu thập dữ liệu hệ thống trước các task thông thường.
4. Trong play này, role `nginx` chạy trước phần `tasks` trực tiếp. Task `apt` bảo đảm gói đã cài; task `template` dựng nội dung với `nginx_port = 8080` rồi cập nhật tệp trên host nếu cần.
5. Nếu template làm thay đổi tệp, `notify: Reload nginx` đánh dấu handler. Handler thường chạy ở mốc xử lý handler của play, không chạy ngay lập tức sau mỗi thông báo; nhiều thông báo cùng tên có thể gộp thành một lần chạy cho mỗi host.
6. Task trực tiếp trong play dùng module `service` để bảo đảm Nginx được bật khi khởi động và đang chạy.
7. Handler được thông báo sẽ reload Nginx; callback plugin trình bày kết quả `ok`, `changed`, `skipped` hoặc `failed` của từng host.

Điểm quan trọng là **cùng một cấu trúc task được áp dụng cho các host phù hợp**, nhưng Ansible đánh giá thay đổi theo trạng thái thực tế của từng host. Một host đã đúng cấu hình có thể trả `ok` trong khi host còn thiếu cấu hình trả `changed`.

> **Lưu ý về thứ tự:** khi khai báo role bằng `roles:` như trên, các task của role thường chạy trước các task liệt kê dưới `tasks:`. Nếu muốn chèn role vào một vị trí cụ thể trong danh sách task, xem xét `import_role` hoặc `include_role` và nắm sự khác nhau giữa cách đưa vào tĩnh và động.

## 7. Kiểm tra từng lớp trước khi áp dụng thay đổi

Thay vì chạy ngay lên nhiều máy, nên kiểm tra theo thứ tự từ dữ liệu đến thực thi:

~~~bash
# 1. Xem inventory và cấu trúc nhóm/host
ansible-inventory -i inventory.yml --graph

# 2. Kiểm tra cú pháp playbook và việc nạp role
ansible-playbook -i inventory.yml site.yml --syntax-check

# 3. Xem play sẽ nhắm tới những host nào
ansible-playbook -i inventory.yml site.yml --list-hosts

# 4. Xem các task có thể liệt kê trước khi chạy
ansible-playbook -i inventory.yml site.yml --list-tasks

# 5. Ước lượng thay đổi, kèm diff khi module hỗ trợ
ansible-playbook -i inventory.yml site.yml --check --diff

# 6. Khi đã kiểm tra xong, mới thực thi
ansible-playbook -i inventory.yml site.yml
~~~

`--syntax-check` không chứng minh kết nối SSH thành công hay cấu hình Nginx hợp lệ. `--list-tasks` có thể không cho thấy đầy đủ các task được thêm động tại thời điểm chạy. `--check` và `--diff` cũng phụ thuộc mức hỗ trợ của từng module/action, nên không thay thế kiểm thử trên môi trường phù hợp.

Khi cần xác minh trên một host trước, có thể dùng:

~~~bash
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
~~~

Việc giới hạn host giúp đánh giá tác động ở quy mô nhỏ hơn, nhất là khi playbook dùng lại role cho nhiều nhóm máy.

## 8. Những nhầm lẫn thường gặp khi ghép sáu khái niệm

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Inventory quyết định phải cài gì.” | Inventory cung cấp host/group và biến; play cùng task/role quyết định công việc. |
| “Play và playbook là một.” | Playbook có thể chứa nhiều play; mỗi play có tập host và ngữ cảnh thực thi riêng. |
| “Một task là một role.” | Task là một bước; role có thể chứa nhiều task, handler, template và biến. |
| “Role tự thay thế module.” | Task trong role vẫn cần module/action để thực hiện thay đổi. |
| “Plugin là một lệnh cấu hình được ghi như task.” | Phần lớn plugin tham gia vào cơ chế chạy Ansible, chẳng hạn kết nối, lọc dữ liệu, inventory hoặc hiển thị log. |
| “Mọi task chạy đúng một lần trên toàn playbook.” | Task thường được đánh giá trên từng host khớp play; `loop`, điều kiện, delegation và các chiến lược thực thi làm thay đổi cách chạy thực tế. |
| “Chạy lại playbook luôn tạo thay đổi.” | Module quản lý trạng thái thường tránh thay đổi khi hệ thống đã đúng, nhưng tác vụ dùng lệnh tùy ý hoặc module không hỗ trợ đầy đủ vẫn có thể tạo thay đổi. |
| “Có `notify` là dịch vụ reload ngay.” | Handler được xếp lịch và thường chạy tại mốc xử lý handler; chỉ những host có thông báo phù hợp mới chạy handler đó. |

Khi phân tích một playbook bất kỳ, hãy lần lượt xác định **inventory có những host nào → play chọn host nào → role và task nào được thực hiện → mỗi task gọi module/action gì → plugin nào tham gia lấy dữ liệu, kết nối, xử lý và ghi nhận kết quả**. Cách lần vết này giúp tìm đúng chỗ khi cần chỉnh cấu hình, tái sử dụng role, kiểm tra thay đổi và khắc phục lỗi triển khai trên nhiều máy.
