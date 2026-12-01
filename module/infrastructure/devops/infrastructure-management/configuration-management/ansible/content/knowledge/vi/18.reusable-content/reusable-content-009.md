# Thiết kế giao diện đầu vào rõ ràng trước khi chuyển tác vụ thành role

> **Chương:** Tái sử dụng  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible: inventory, kết nối đến máy đích, playbook, module, biến và Jinja2, tổ chức roles/collections, Vault, kiểm tra thay đổi và vận hành nhiều máy nhất quán.

## 1. Vì sao phải thiết kế đầu vào trước khi tạo role?

Một playbook thường bắt đầu bằng vài tác vụ cụ thể: cài gói, tạo thư mục, sinh tệp cấu hình từ template, bật dịch vụ. Khi cùng quy trình cần chạy ở môi trường thử nghiệm, staging và production, ta có thể muốn chuyển các tác vụ đó thành một **role** để tái sử dụng.

Tuy nhiên, **đưa nhiều task vào thư mục `roles/<ten_role>/tasks/main.yml` chưa đủ để có một role tốt**. Nếu role vẫn đọc những biến có tên mơ hồ, ngầm dựa vào inventory của dự án đầu tiên hoặc buộc người dùng sửa trực tiếp template, nó chỉ chuyển nơi chứa mã, chưa tạo được thành phần tái sử dụng.

Giao diện đầu vào (input interface, hay *contract*) của role trả lời năm câu hỏi:

1. Người gọi phải cung cấp thông tin nào?
2. Thông tin nào có giá trị mặc định hợp lý, có thể ghi đè?
3. Mỗi biến có kiểu dữ liệu, miền giá trị và ý nghĩa nghiệp vụ gì?
4. Biến nào là chi tiết nội bộ mà người gọi không cần biết?
5. Role phát hiện và thông báo cấu hình sai như thế nào, trước khi thay đổi hệ thống?

Khi có giao diện rõ ràng, người vận hành có thể truyền cùng một hợp đồng đầu vào từ nhiều inventory, playbook hoặc collection khác nhau mà vẫn dự đoán được kết quả.

### Mục tiêu sau bài học

Sau khi học, bạn có thể:

- Nhận diện các giá trị đang bị viết cứng và những phụ thuộc ngầm trong một nhóm task.
- Chọn biến bắt buộc, biến tùy chọn và giá trị mặc định cho role.
- Thiết kế tên biến có phạm vi rõ ràng, định nghĩa kiểu và quy tắc kiểm tra.
- Mô tả hợp đồng bằng `defaults/main.yml`, `meta/argument_specs.yml` và kiểm tra nghiệp vụ bổ sung.
- Gọi một role từ playbook/inventory, kiểm thử giá trị hợp lệ và không hợp lệ trước khi áp dụng trên nhiều máy.
- Đánh giá khi nào nên mở rộng giao diện role, khi nào nên giữ chi tiết triển khai ở bên trong.

## 2. Nhìn các task hiện tại như một thành phần có đầu vào

Giả sử nhóm DevOps cấu hình Nginx làm reverse proxy trước một ứng dụng chạy cổng 3000. Bản đầu tiên của playbook có thể như sau:

~~~yaml
# playbooks/proxy-before.yml
- name: Cấu hình reverse proxy cho ứng dụng
  hosts: edge
  become: true

  tasks:
    - name: Cài Nginx
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Bảo đảm Nginx đang chạy
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Tạo cấu hình proxy
      ansible.builtin.copy:
        dest: /etc/nginx/conf.d/managed-proxy.conf
        owner: root
        group: root
        mode: "0644"
        content: |
          server {
              listen 8080;
              server_name _;
              location / {
                  proxy_pass http://127.0.0.1:3000;
              }
          }
      notify: Nạp lại Nginx

  handlers:
    - name: Nạp lại Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
~~~

Ví dụ giả định các máy thuộc nhóm inventory `edge` chạy Linux, có gói/dịch vụ `nginx` và cấu hình Nginx chính nạp các tệp trong `/etc/nginx/conf.d/*.conf`. Đó là **điều kiện áp dụng của role**, cần được ghi lại; không nên giả vờ rằng chỉ cần đổi tên biến là role chạy được trên mọi hệ điều hành.

Những giá trị có thể thay đổi giữa các môi trường là cổng nghe, tên máy chủ ảo và địa chỉ/cổng ứng dụng phía sau. Ngược lại, cách cài Nginx, đường dẫn tệp do role quản lý và thao tác reload có thể là chi tiết nội bộ của phiên bản role này.

Một cách phân tích ban đầu:

| Thông tin trong task | Vai trò | Quyết định thiết kế |
|---|---|---|
| `127.0.0.1` (máy ứng dụng) | Thay đổi theo triển khai | Đầu vào **bắt buộc** |
| `3000` (cổng ứng dụng) | Thay đổi theo triển khai | Đầu vào **bắt buộc** |
| `8080` (cổng proxy) | Có mặc định thông dụng cho ví dụ | Đầu vào **tùy chọn**, mặc định 8080 |
| `_` (tên virtual host) | Có thể dùng mặc định của Nginx | Đầu vào **tùy chọn**, mặc định `_` |
| `/etc/nginx/conf.d/managed-proxy.conf` | Tệp role sở hữu | **Chi tiết nội bộ**, chưa cần mở thành biến |
| Tên gói/dịch vụ `nginx` | Phụ thuộc nền tảng đã công bố | **Chi tiết nội bộ** trong phạm vi Linux đã hỗ trợ |
| `hosts: edge`, `become: true` | Chính sách triển khai/quyền của play | Trách nhiệm **playbook**, không nhúng vào interface của role |

Điểm quan trọng: **không biến mọi tham số của mọi module thành một biến public**. Một role có hàng chục nút chỉnh không có quy tắc rõ ràng sẽ khó dùng hơn một role có bốn đầu vào được giải thích đầy đủ.

## 3. Định nghĩa hợp đồng trước khi viết mã role

### 3.1. Lập bảng đầu vào

Chọn một tiền tố thống nhất, chẳng hạn `reverse_proxy_`, để hạn chế đụng tên với biến từ play, inventory hoặc role khác. Hợp đồng đề xuất:

| Biến public | Kiểu | Bắt buộc | Mặc định | Ý nghĩa và ràng buộc |
|---|---|---|---|---|
| `reverse_proxy_upstream_host` | Chuỗi | Có | Không có | Hostname hoặc IP của ứng dụng đích, không kèm `http://` hay cổng, không để rỗng |
| `reverse_proxy_upstream_port` | Số nguyên | Có | Không có | Cổng TCP của ứng dụng; từ 1 đến 65535 |
| `reverse_proxy_listen_port` | Số nguyên | Không | `8080` | Cổng Nginx lắng nghe; từ 1 đến 65535 |
| `reverse_proxy_server_name` | Chuỗi | Không | `"_"` | Tên virtual host trong Nginx; `_` dùng cho ví dụ mặc định |

Hai biến upstream là bắt buộc vì **tự đoán backend có thể chuyển lưu lượng sang sai dịch vụ**. Với cổng nghe và server name, nhóm đã có lựa chọn mặc định an toàn trong phạm vi bài toán. Không dùng mặc định giả như `CHANGEME` cho biến bắt buộc rồi coi đó là cấu hình hợp lệ.

Bảng còn nói rõ **đơn vị và cấu trúc**. Nếu cho phép `reverse_proxy_upstream_host` chứa cả URL và đồng thời nhận `reverse_proxy_upstream_port`, người gọi có thể truyền `http://api:3000` cùng cổng `3001`; hợp đồng trở nên mâu thuẫn. Chọn một cách biểu diễn và giữ nhất quán.

### 3.2. Phân loại public, internal và môi trường thực thi

- **Public input:** những biến được cam kết trong bảng; người gọi có thể thay đổi và kỳ vọng role xử lý.
- **Internal implementation:** tên task, template, handler, đường dẫn do role tự quản lý; có thể thay đổi nội bộ mà không phá hợp đồng.
- **Execution context:** nhóm máy, inventory, kết nối SSH, `become`, giới hạn chạy và cách cấp quyền; playbook/inventory điều phối.
- **Sensitive input:** nếu sau này role thêm token, mật khẩu hoặc private key, cần thiết kế luồng cung cấp riêng với Ansible Vault, kiểm soát quyền và `no_log` ở các task thích hợp. Ví dụ reverse proxy hiện tại **không cần bí mật** nên không tự thêm biến mật khẩu cho đủ danh sách.

Không nên đặt một biến công khai trong `vars/main.yml` chỉ vì đó là nơi dễ tìm. Các biến khai báo ở `defaults/main.yml` có độ ưu tiên thấp và được thiết kế để người gọi ghi đè; biến trong `vars/main.yml` có độ ưu tiên cao hơn, thích hợp cho giá trị nội bộ khó thay đổi. Vẫn phải xét toàn bộ quy tắc *variable precedence* của Ansible khi các nguồn biến chồng nhau.

### 3.3. Đặt điều kiện chấp nhận rõ ràng

Trước khi chuyển task, hãy ghi ra hành vi mong đợi của role:

- Thiếu `reverse_proxy_upstream_host` hoặc `reverse_proxy_upstream_port` → lỗi đầu vào, không chạy các task cấu hình.
- Cổng bằng 0 hoặc lớn hơn 65535 → lỗi giải thích rõ giá trị không hợp lệ.
- Đổi từ backend A sang backend B → tệp cấu hình cập nhật và chỉ thông báo handler khi nội dung thay đổi.
- Chạy lại với cùng đầu vào → không tạo thay đổi cấu hình không cần thiết (idempotence).
- Dùng `--check --diff` → có thể xem trước những thay đổi mà các module hỗ trợ mô phỏng; đây không phải bằng chứng chắc chắn toàn bộ lần chạy thật sẽ thành công.

Một cách hình dung luồng trách nhiệm:

~~~mermaid
flowchart LR
    A["Inventory / playbook"] -->|"Truyền đầu vào public"| B["Giao diện role"]
    B --> C["Kiểm tra kiểu, bắt buộc, miền giá trị"]
    C -->|"Hợp lệ"| D["Tasks và Jinja2 templates"]
    D --> E["Handlers khi cấu hình thay đổi"]
    C -->|"Không hợp lệ"| F["Thông báo lỗi sớm"]
~~~

## 4. Hiện thực role từ hợp đồng đã thống nhất

Một cấu trúc tối thiểu cho ví dụ:

~~~text
project/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── edge.yml
├── playbooks/
│   └── reverse-proxy.yml
└── roles/
    └── reverse_proxy/
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── argument_specs.yml
        ├── tasks/
        │   └── main.yml
        ├── templates/
        │   └── managed-proxy.conf.j2
        └── handlers/
            └── main.yml
~~~

Đây là các **đoạn mã minh họa bên trong bài học**; đường dẫn cụ thể khi triển khai phải phù hợp repository và phiên bản Ansible của nhóm.

### 4.1. Khai báo mặc định trong `defaults/main.yml`

~~~yaml
# roles/reverse_proxy/defaults/main.yml
---
reverse_proxy_listen_port: 8080
reverse_proxy_server_name: "_"
~~~

Không khai báo mặc định cho hai biến bắt buộc. Nhờ vậy việc thiếu backend không bị che giấu bằng một giá trị vô tình phù hợp ở môi trường phát triển.

### 4.2. Mô tả và kiểm tra giao diện bằng argument specs

Với Ansible Core có hỗ trợ role argument specification (từ 2.11), role có thể khai báo các tùy chọn của entry point `main` trong `meta/argument_specs.yml`:

~~~yaml
# roles/reverse_proxy/meta/argument_specs.yml
---
argument_specs:
  main:
    short_description: "Cài đặt và cấu hình Nginx reverse proxy"
    description:
      - "Tạo một virtual host proxy tới backend được chỉ định."
    options:
      reverse_proxy_upstream_host:
        type: str
        required: true
        description:
          - "Hostname hoặc địa chỉ IP của backend, không kèm scheme hay port."
      reverse_proxy_upstream_port:
        type: int
        required: true
        description:
          - "Cổng TCP của backend."
      reverse_proxy_listen_port:
        type: int
        required: false
        default: 8080
        description:
          - "Cổng lắng nghe của Nginx."
      reverse_proxy_server_name:
        type: str
        required: false
        default: "_"
        description:
          - "Giá trị server_name của virtual host."
~~~

Khi role được gọi, Ansible tự thêm bước xác thực đối số theo specification trước các task chính: kiểm tra biến bắt buộc, kiểu và các ràng buộc mà specification hỗ trợ. Điều này giúp lỗi ở giao diện được báo tại nơi sử dụng. Trường `default` trong specification diễn giải hợp đồng; giá trị mặc định thực tế của role được định nghĩa ở `defaults/main.yml`, nên hai nơi phải khớp khi bảo trì.

**Giới hạn:** xác thực kiểu số nguyên không tự đảm bảo số nằm trong khoảng cổng TCP hợp lệ. Điều kiện dạng “1 đến 65535” cần kiểm tra thêm.

### 4.3. Kiểm tra ràng buộc nghiệp vụ rồi mới thay đổi hệ thống

~~~yaml
# roles/reverse_proxy/tasks/main.yml
---
- name: Kiểm tra đầu vào reverse proxy
  ansible.builtin.assert:
    that:
      - "reverse_proxy_upstream_host | trim | length > 0"
      - "reverse_proxy_upstream_port | int >= 1"
      - "reverse_proxy_upstream_port | int <= 65535"
      - "reverse_proxy_listen_port | int >= 1"
      - "reverse_proxy_listen_port | int <= 65535"
    fail_msg: >-
      reverse_proxy_upstream_host phải có giá trị;
      reverse_proxy_upstream_port và reverse_proxy_listen_port
      phải nằm trong khoảng 1..65535.

- name: Cài đặt Nginx
  ansible.builtin.package:
    name: nginx
    state: present

- name: Bảo đảm dịch vụ Nginx sẵn sàng
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true

- name: Cập nhật virtual host do role quản lý
  ansible.builtin.template:
    src: managed-proxy.conf.j2
    dest: /etc/nginx/conf.d/managed-proxy.conf
    owner: root
    group: root
    mode: "0644"
  notify: "Kiểm tra và nạp lại Nginx"
~~~

Kiểm tra được đặt trước mọi task thay đổi máy đích. Module `assert` diễn đạt quy tắc của role bằng lỗi có ý nghĩa với người vận hành. Với quy tắc phức tạp hơn (ví dụ TLS bật thì phải có đủ certificate và key), có thể bổ sung các khẳng định liên biến thay vì lặng lẽ sửa đầu vào sai.

### 4.4. Chỉ template hóa phần thuộc giao diện

~~~jinja2
# roles/reverse_proxy/templates/managed-proxy.conf.j2
server {
    listen {{ reverse_proxy_listen_port }};
    server_name {{ reverse_proxy_server_name }};

    location / {
        proxy_pass http://{{ reverse_proxy_upstream_host }}:{{ reverse_proxy_upstream_port }};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

Các biểu thức Jinja2 nhận dữ liệu từ hợp đồng đã kiểm tra. Những chỉ dẫn Nginx cố định vẫn nằm trong template. Không sử dụng các biến mơ hồ như `host` hoặc `port` vì chúng dễ xung đột với các biến khác và khó truy ngược khi xem lỗi trên nhiều host.

Trong hệ thống thật, đầu vào dùng để sinh cấu hình dịch vụ nên được lấy từ nguồn cấu hình đáng tin cậy. Nếu muốn nhận tên host hoặc tên server từ người dùng không tin cậy, cần thêm quy tắc xác thực cú pháp phù hợp để tránh sinh tệp cấu hình sai.

### 4.5. Tách handler và chỉ chạy khi cần

~~~yaml
# roles/reverse_proxy/handlers/main.yml
---
- name: Kiểm tra cú pháp cấu hình Nginx
  ansible.builtin.command: nginx -t
  changed_when: false
  listen: "Kiểm tra và nạp lại Nginx"

- name: Nạp lại cấu hình Nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
  listen: "Kiểm tra và nạp lại Nginx"
~~~

Cả hai handler cùng lắng nghe một thông báo. Ansible chạy handler theo thứ tự định nghĩa, nên ở đây kiểm tra cú pháp `nginx -t` diễn ra trước khi reload. Nếu cú pháp sai, task kiểm tra thất bại và bước reload tiếp theo không được thực hiện trong luồng chạy thông thường.

Handler chạy khi task `template` báo có thay đổi, tránh reload không cần thiết trên mỗi lần playbook chạy. Ví dụ vẫn có giới hạn: tệp mới đã được ghi trước khi `nginx -t` chạy, nên vận hành production cần quy trình thử nghiệm và phương án rollback phù hợp. Trong check mode, lệnh kiểm tra không thay thế cho kiểm thử cấu hình được render ở lần chạy thật.

## 5. Cho người gọi dùng role mà không biết cấu trúc nội bộ

### 5.1. Tách dữ liệu từng môi trường khỏi role

Inventory xác định nhóm máy đích:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    edge:
      hosts:
        edge01.example.net:
        edge02.example.net:
~~~

Biến môi trường có thể đặt tại `inventory/group_vars/edge.yml`:

~~~yaml
# inventory/group_vars/edge.yml
---
app_backend_host: "10.20.0.15"
app_backend_port: 3000
~~~

Trong playbook, ánh xạ biến của môi trường sang **giao diện đã công bố**:

~~~yaml
# playbooks/reverse-proxy.yml
---
- name: Triển khai reverse proxy lên các máy edge
  hosts: edge
  become: true

  roles:
    - role: reverse_proxy
      vars:
        reverse_proxy_upstream_host: "{{ app_backend_host }}"
        reverse_proxy_upstream_port: "{{ app_backend_port }}"
        reverse_proxy_listen_port: 8080
        reverse_proxy_server_name: "app.example.net"
~~~

Cách ánh xạ này phân biệt hai loại tên: `app_backend_*` thuộc dự án/môi trường; `reverse_proxy_*` là hợp đồng của role. Ngày mai role có thể được dùng ở playbook khác, với một inventory khác, mà không cần đổi nội dung task/template.

Cũng có thể gọi role động khi cần điều kiện ở thời điểm thực thi:

~~~yaml
- name: Chỉ cấu hình proxy trên host được kích hoạt
  ansible.builtin.include_role:
    name: reverse_proxy
  vars:
    reverse_proxy_upstream_host: "{{ app_backend_host }}"
    reverse_proxy_upstream_port: "{{ app_backend_port }}"
  when: enable_reverse_proxy | default(false) | bool
~~~

`roles:` và `import_role` thường phù hợp với việc đưa role vào cấu trúc play một cách tĩnh; `include_role` là cách gọi động. Dù chọn cách gọi nào, hợp đồng đầu vào cần giữ cùng ý nghĩa. Khi dùng `include_role`, điều kiện của task bao quanh quyết định có đưa role vào chạy hay không.

### 5.2. Biến mặc định, biến bắt buộc và precedence

Xét ba lần gọi:

~~~yaml
# Hợp lệ: chỉ truyền hai biến bắt buộc, port nghe nhận mặc định 8080
vars:
  reverse_proxy_upstream_host: "10.20.0.15"
  reverse_proxy_upstream_port: 3000
~~~

~~~yaml
# Hợp lệ: ghi đè mặc định cho production
vars:
  reverse_proxy_upstream_host: "backend.prod.example.net"
  reverse_proxy_upstream_port: 8443
  reverse_proxy_listen_port: 9000
  reverse_proxy_server_name: "api.example.net"
~~~

~~~yaml
# Không hợp lệ: thiếu biến bắt buộc và port vượt miền cho phép
vars:
  reverse_proxy_listen_port: 70000
~~~

Ở ví dụ cuối, kiểm tra `required` báo thiếu backend; nếu bổ sung backend nhưng vẫn để cổng `70000`, `assert` sẽ chặn giá trị sai. Đây là lý do cần cả **kiểm tra giao diện** lẫn **kiểm tra nghiệp vụ**.

Ansible có nhiều nguồn biến như role defaults, inventory `group_vars/host_vars`, play vars, role vars và extra vars (`-e`), mỗi nguồn có thứ tự ưu tiên riêng. Khi có giá trị bất ngờ, hãy truy nguồn gốc biến và quy tắc precedence trước khi sửa task. Không nên thiết kế role dựa vào một biến toàn cục “tình cờ đã tồn tại” mà hợp đồng không nói đến.

## 6. Quy trình kiểm chứng trước khi áp dụng trên nhiều host

Thiết kế hợp đồng chỉ có giá trị khi được thử với cả dữ liệu hợp lệ và dữ liệu sai. Một quy trình thực hành cho ví dụ:

| Thứ tự | Kiểm tra | Mục đích |
|---|---|---|
| 1 | Xem inventory với `ansible-inventory --graph` | Chắc chắn nhóm `edge` chứa đúng máy |
| 2 | `ansible-playbook --syntax-check` | Phát hiện lỗi cú pháp playbook/role khi có thể |
| 3 | Cố ý bỏ biến bắt buộc ở môi trường thử | Xác minh lỗi `required` được báo trước khi cấu hình |
| 4 | Thử cổng `0`, `70000` | Xác minh ràng buộc 1..65535 |
| 5 | `--check --diff --limit` trên một máy | Xem trước thay đổi mà module có hỗ trợ |
| 6 | Áp dụng lên máy thử, kiểm tra Nginx và đường đi lưu lượng | Chứng minh cấu hình hoạt động đúng |
| 7 | Chạy lại cùng đầu vào | Phát hiện thay đổi lặp lại không cần thiết |
| 8 | Mở rộng `--limit` theo từng nhóm máy | Giảm phạm vi ảnh hưởng khi triển khai |

Các lệnh tham khảo, chạy từ thư mục `project/`:

~~~bash
ansible-inventory -i inventory/hosts.yml --graph

ansible-playbook -i inventory/hosts.yml \
  playbooks/reverse-proxy.yml --syntax-check

ansible-playbook -i inventory/hosts.yml \
  playbooks/reverse-proxy.yml --check --diff --limit edge01.example.net

ansible-playbook -i inventory/hosts.yml \
  playbooks/reverse-proxy.yml --limit edge01.example.net
~~~

Một số module không thể mô phỏng đầy đủ bằng check mode. Ví dụ trên máy chưa cài Nginx, bước mô phỏng cài gói không nhất thiết khiến bước phụ thuộc về sau có đủ điều kiện để chạy. Vì vậy, kết quả `--check` cần được hiểu đúng là **bản xem trước có giới hạn**, sau đó xác minh ở môi trường thử nghiệm thật. Không dùng `--diff` bừa bãi trên task có chứa bí mật vì phần khác biệt có thể lộ dữ liệu vào log.

Đối với những role cần cập nhật đồng loạt, nên kết hợp giới hạn phạm vi chạy, triển khai theo đợt (chẳng hạn `serial` ở playbook), handler và giám sát sau triển khai. Đây là điều kiện vận hành bên ngoài giao diện của role.

## 7. Sai lầm thường gặp khi trích xuất task thành role

| Dấu hiệu | Hậu quả | Cách sửa |
|---|---|---|
| Role đọc biến `app_port`, `host`, `env` nhưng không tài liệu hóa | Người gọi phải hiểu mã bên trong; dễ xung đột tên | Đặt tiền tố, công bố bảng biến và khai báo trong argument specs |
| Mọi biến đều có mặc định, kể cả hostname backend | Có thể cấu hình nhầm đích và chỉ phát hiện khi có traffic | Giữ các giá trị xác định đích quan trọng là bắt buộc |
| Copy nguyên task và viết cứng đường dẫn, cổng, tên môi trường | Role không tái sử dụng được | Tách biến thực sự khác biệt, giữ chi tiết nội bộ ổn định |
| Công khai mọi tùy chọn module như biến role | API quá rộng, bảo trì và tương thích khó | Chỉ mở biến phục vụ tình huống đã có nhu cầu |
| Đặt public input trong `vars/main.yml` | Người gọi khó ghi đè hơn dự kiến | Dùng `defaults/main.yml` cho default public |
| Kiểm tra giá trị sau khi đã cài gói/sửa tệp | Hệ thống bị thay đổi trước khi báo lỗi đầu vào | Kiểm tra ở đầu `tasks/main.yml` |
| Đặt token/mật khẩu thật trong defaults hoặc debug | Rò rỉ qua repository hay log | Dùng Vault/nguồn bí mật an toàn, cấp quyền, che log phù hợp |
| Dùng cùng một tên biến với nhiều kiểu ý nghĩa | Template hoặc task hiểu đầu vào không nhất quán | Chọn một cấu trúc/đơn vị rõ ràng, xác thực kiểu và ví dụ |
| Thay đổi tên hoặc ý nghĩa biến trong role đang dùng | Phá playbook và inventory cũ | Duy trì tương thích hoặc có quy trình phiên bản/chuyển đổi |

### Khi nào cần thêm một biến public?

Chỉ mở rộng giao diện sau khi trả lời được:

- Có ít nhất một nhu cầu triển khai thực tế cần thay đổi giá trị này không?
- Giá trị có ý nghĩa ổn định với **người dùng role**, thay vì chỉ là chi tiết của một task?
- Mặc định sẽ là gì và trường hợp nào bắt buộc truyền?
- Có quy tắc kết hợp với biến đã tồn tại không?
- Nếu sau này bỏ biến, những playbook nào có thể bị ảnh hưởng?

Ví dụ, thêm TLS không nên chỉ bổ sung biến `reverse_proxy_tls_enabled` rồi coi như xong. Giao diện mới còn phải xác định nguồn chứng chỉ/khóa, yêu cầu khi TLS bật, quyền truy cập bí mật, cách sinh cấu hình cổng HTTPS và cách kiểm tra trước reload. Nếu nhóm chưa hỗ trợ đầy đủ các tình huống đó, nên giữ phạm vi role hiện tại rõ ràng.

Nếu role được đóng gói vào **Ansible collection**, đường dẫn phân phối và cách gọi có thể chuyển sang tên đầy đủ dạng `namespace.collection.role_name`. Việc đóng gói không thay thế hợp đồng biến; ngược lại, API càng cần ổn định vì có thêm nhiều người gọi từ bên ngoài repository.

## 8. Bài tập tự thực hành

**Tình huống:** Nhóm có hai môi trường dùng chung role reverse proxy:

| Môi trường | Backend | Cổng backend | Cổng Nginx | Server name |
|---|---|---|---|---|
| staging | `10.10.2.12` | `3000` | `8080` | `staging.example.net` |
| production | `10.20.8.40` | `4000` | `80` | `app.example.net` |

Hãy làm lần lượt:

1. Viết hai bộ biến inventory (ví dụ `group_vars/staging.yml` và `group_vars/production.yml`) chứa các giá trị khác nhau, giữ cấu trúc role không đổi.
2. Truyền đầu vào cho role theo đúng bảng contract, không sửa trực tiếp `tasks/main.yml` hoặc template.
3. Thử bỏ `reverse_proxy_upstream_host` ở staging; giải thích tại sao đây là lỗi hợp đồng.
4. Thử đặt `reverse_proxy_listen_port: 65536`; chỉ ra lớp xác thực nào cần phát hiện.
5. Chạy xem trước trên một máy thử; sau khi áp dụng thật, chạy lại để kiểm tra tính nhất quán.
6. Giả sử cần thêm đường dẫn access log tùy chọn: quyết định xem có nên công khai biến mới không, mô tả tên, kiểu, mặc định và tác động đến các playbook hiện có.

**Tiêu chí tự đối chiếu:** Có một tập đầu vào public được mô tả rõ; biến bắt buộc không có mặc định giả; giá trị sai bị chặn sớm; các môi trường chỉ khác dữ liệu gọi role; chạy lặp lại không tạo thay đổi cấu hình vô cớ.

## 9. Ghi nhớ

Quy trình thiết kế tốt đi theo hướng **phân tích task → xác định điểm biến thiên → công bố hợp đồng đầu vào → kiểm tra hợp đồng → viết role → thử ở nhiều môi trường**. Đặt bước thiết kế giao diện lên trước việc di chuyển mã giúp role trở thành đơn vị tái sử dụng có thể hiểu và kiểm soát.

Trong Ansible, sự rõ ràng đó thể hiện đồng thời ở tên biến có tiền tố, `defaults/main.yml` dành cho giá trị public có mặc định, `meta/argument_specs.yml` dành cho kiểm tra hình dạng đầu vào, các `assert` cho ràng buộc nghiệp vụ, và playbook/inventory chịu trách nhiệm chọn máy cùng dữ liệu môi trường. Đây là nền tảng để mở rộng sang roles, collections, Vault và quản lý thay đổi trên nhiều máy một cách nhất quán.

