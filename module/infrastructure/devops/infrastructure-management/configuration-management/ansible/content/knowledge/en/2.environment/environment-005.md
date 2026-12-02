# Tổ chức thư mục inventory, playbook, roles và collections trong Ansible

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt chức năng của **inventory**, **playbook**, **role** và **collection** trong một dự án Ansible.
- Đề xuất cấu trúc thư mục dễ kiểm soát cho nhiều môi trường như `dev`, `staging`, `production`.
- Tổ chức `group_vars`, `host_vars`, `defaults`, `tasks`, `handlers`, `templates` và các tệp cấu hình theo đúng phạm vi trách nhiệm.
- Tạo một dự án mẫu triển khai Nginx với cấu hình khác nhau theo môi trường mà vẫn dùng chung role.
- Kiểm tra inventory, giới hạn máy đích, xem trước thay đổi và quản lý phụ thuộc collection khi làm việc nhóm hoặc qua CI/CD.

## 1. Vì sao cách đặt thư mục ảnh hưởng đến vận hành?

Một nhóm DevOps có thể bắt đầu với một tệp `hosts.ini` và một playbook `site.yml`. Khi số lượng máy tăng, cùng một thay đổi cần áp dụng cho nhiều môi trường, nhiều vai trò máy và các phiên bản ứng dụng khác nhau. Nếu toàn bộ thông tin bị trộn vào một playbook, những câu hỏi tưởng đơn giản sẽ khó trả lời: máy production nằm ở đâu, biến nào thuộc môi trường, logic cấu hình Nginx nằm ở đâu, một role đang phụ thuộc module từ collection nào, hay ai đã sửa giá trị nhạy cảm?

**Tổ chức thư mục là cách thể hiện ranh giới trách nhiệm của hệ thống.** Với module học về tự động hóa cấu hình hạ tầng bằng Ansible, cấu trúc tốt phải giúp đội ngũ quản lý nhiều máy nhất quán, dùng chung logic và kiểm tra thay đổi trước khi chạy.

Ví dụ, một đội quản lý hai môi trường:

| Thành phần | `dev` | `production` |
| --- | --- | --- |
| Máy web | `web-dev-01` | `web-prod-01`, `web-prod-02` |
| Cổng HTTP của website thử nghiệm | `8080` | `80` |
| Tên hiển thị | “Website DEV” | “Website Production” |
| Cách cài Nginx, tạo tệp cấu hình, quản lý service | Giống nhau | Giống nhau |

Ở đây, **inventory và biến** mô tả các máy cùng sự khác biệt theo môi trường; **role** chứa cách cấu hình Nginx; **playbook** quyết định chạy role đó trên nhóm máy nào. Nếu sử dụng các module/plugin ngoài phần cốt lõi của Ansible, **collection** giúp quản lý nguồn phân phối và phiên bản của chúng.

## 2. Bốn khái niệm cốt lõi và mối quan hệ

| Thành phần | Trả lời câu hỏi | Thường lưu ở đâu? |
| --- | --- | --- |
| **Inventory** | *Chạy trên máy nào, máy được nhóm ra sao?* | `inventories/<moi-truong>/hosts.yml` |
| **Playbook** | *Chạy những công việc hoặc role nào, theo trình tự gì?* | `playbooks/*.yml` |
| **Role** | *Thực hiện một trách nhiệm cấu hình như thế nào?* | `roles/<ten-role>/` |
| **Collection** | *Module, plugin, role được đóng gói và phân phối bởi ai, theo phiên bản nào?* | Collection cài qua Ansible Galaxy hoặc thư mục `ansible_collections/<namespace>/<name>/` |

Không nên nhầm **role** với **collection**. Role là đơn vị tái sử dụng theo chức năng, chẳng hạn `nginx_web`. Collection là đơn vị đóng gói theo namespace, có thể chứa nhiều role, module, plugin và tài liệu. Một role có thể nằm trong thư mục `roles/` của dự án hoặc nằm bên trong một collection.

```mermaid
flowchart TD
    A["Playbook: site.yml"] --> B["Inventory: dev hoặc production"]
    A --> C["Role: nginx_web"]
    B --> D["Máy được chọn và biến theo môi trường"]
    C --> E["Tasks / handlers / templates / defaults"]
    E --> F["Module ansible.builtin hoặc collection khác"]
    D --> G["Chạy tác vụ trên các managed nodes"]
    F --> G
```

Luồng thực tế là: người vận hành hoặc pipeline chọn **inventory** bằng `-i`, Ansible đọc **playbook**, áp dụng biến và gọi các **role/task** trên máy được chọn. Task sử dụng các **module** phù hợp. Cách tổ chức phải giúp nhìn rõ cả bốn yếu tố trước khi chạy lệnh.

## 3. Cấu trúc thư mục được đề xuất

Đối với một dự án Ansible độc lập, có nhiều môi trường và một số role nội bộ, có thể bắt đầu như sau:

```text
ansible-project/
├── ansible.cfg
├── requirements.yml
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   ├── group_vars/
│   │   │   ├── all.yml
│   │   │   └── web.yml
│   │   └── host_vars/
│   │       └── web-dev-01.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           ├── all.yml
│           └── web.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── nginx_web/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── templates/
            ├── default-site.conf.j2
            └── index.html.j2
```

Đây là **một quy ước dự án**, không phải cấu trúc duy nhất được Ansible chấp nhận. Dù dùng cách nào, đội ngũ cần nhất quán về nơi lưu inventory, cách đặt tên, nguồn biến và đường dẫn tìm role/collection.

Ý nghĩa các thư mục:

- `inventories/`: chia danh sách máy và biến theo từng môi trường. Chọn đúng đường dẫn với `-i` để giảm nguy cơ thao tác nhầm.
- `group_vars/`: các biến áp dụng cho nhóm inventory, ví dụ nhóm `web`. `all.yml` dùng cho nhóm đặc biệt `all`, áp dụng với mọi máy trong inventory tương ứng.
- `host_vars/`: biến riêng cho từng máy, chỉ sử dụng khi máy thực sự khác với những máy cùng nhóm.
- `playbooks/`: điểm vào của các luồng công việc như cấu hình máy web, máy database, cập nhật chứng chỉ.
- `roles/`: logic có thể tái sử dụng, tách độc lập khỏi danh sách máy và môi trường.
- `requirements.yml`: khai báo **phụ thuộc bên ngoài** như collections/roles để các máy phát triển và CI cài cùng nguồn phụ thuộc.
- `ansible.cfg`: thiết lập chung cho dự án, chẳng hạn đường dẫn tìm role.

Đặc biệt, ví dụ **không đặt inventory production làm mặc định** trong `ansible.cfg`. Người chạy luôn truyền `-i` tường minh để nhìn thấy môi trường đang tác động ngay trong câu lệnh. Đây là một quyết định vận hành hữu ích, không phải giới hạn kỹ thuật bắt buộc của Ansible.

## 4. Inventory: phân tách máy đích và biến môi trường

### 4.1. Mỗi môi trường có inventory riêng

Tệp `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-dev-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
```

Tệp `inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 198.51.100.31
          ansible_user: deploy
        web-prod-02:
          ansible_host: 198.51.100.32
          ansible_user: deploy
```

Các địa chỉ IP thuộc dải dành cho tài liệu minh họa; khi thực hành phải thay bằng IP hoặc DNS của máy thử nghiệm mà bạn được phép quản lý. `web-dev-01` là tên inventory, còn `ansible_host` là địa chỉ kết nối thực tế. `ansible_user` chọn tài khoản dùng để kết nối qua SSH. Khi không được cấp sẵn quyền, tài khoản đó cần được cấu hình xác thực và nâng quyền phù hợp với task.

Cả hai inventory đều có nhóm `web`. Nhờ vậy, cùng một playbook `hosts: web` có thể dùng cho hai môi trường; sự khác biệt phụ thuộc inventory được chọn tại thời điểm chạy.

### 4.2. Biến nhóm mô tả sự khác nhau của môi trường

Tệp `inventories/dev/group_vars/all.yml`:

```yaml
---
deployment_environment: dev
```

Tệp `inventories/dev/group_vars/web.yml`:

```yaml
---
nginx_web_port: 8080
nginx_web_page_title: "Website DEV"
```

Tệp `inventories/production/group_vars/all.yml`:

```yaml
---
deployment_environment: production
```

Tệp `inventories/production/group_vars/web.yml`:

```yaml
---
nginx_web_port: 80
nginx_web_page_title: "Website Production"
```

Tệp `inventories/dev/host_vars/web-dev-01.yml` (minh họa một ngoại lệ theo máy):

```yaml
---
nginx_web_page_title: "Website DEV - máy thử nghiệm 01"
```

Ansible có cơ chế nạp các biến `group_vars`/`host_vars` tương ứng khi các thư mục được đặt bên cạnh nguồn inventory như ví dụ. Tên `web.yml` khớp với nhóm `web`; `web-dev-01.yml` khớp với tên host. Nếu khai báo cùng `nginx_web_page_title` ở **role defaults**, `group_vars/web.yml` và `host_vars/web-dev-01.yml`, giá trị ở `host_vars` sẽ được dùng cho host đó trong tình huống minh họa này. Tuy nhiên, Ansible có **nhiều mức ưu tiên biến** khác như play vars và extra vars; không nên suy rằng `host_vars` luôn thắng mọi nguồn biến.

**Quy tắc chọn cấp độ biến:** dùng `group_vars` cho quy ước của cả nhóm, `host_vars` cho ngoại lệ có lý do, `defaults` của role cho giá trị mặc định có thể ghi đè. Càng ít ngoại lệ theo từng máy, việc phát hiện lệch cấu hình càng dễ.

### 4.3. Xác minh danh sách máy trước khi chạy

Từ thư mục gốc `ansible-project/`:

```bash
ansible-inventory -i inventories/dev/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph
```

Lệnh `--graph` giúp nhìn cấu trúc nhóm và host. Khi cần xem biến cụ thể, có thể dùng `ansible-inventory -i inventories/dev/hosts.yml --host web-dev-01`; cần cẩn thận khi lưu hoặc chia sẻ đầu ra vì một số biến inventory có thể chứa thông tin nhạy cảm.

## 5. Playbook: điểm vào thể hiện ý định triển khai

Tệp `playbooks/site.yml`:

```yaml
---
- name: Cấu hình máy chủ web bằng role dùng chung
  hosts: web
  become: true
  roles:
    - nginx_web
```

Playbook này không chứa danh sách IP, không ghi cứng cổng web hoặc tên môi trường. Nó chỉ chọn nhóm `web`, yêu cầu nâng quyền cho các tác vụ hệ thống và gọi role `nginx_web`. Đường dẫn tìm role được cấu hình ở phần tiếp theo.

Nếu sau này thêm nhóm `database`, một playbook riêng có thể chọn `hosts: database` và gọi role `postgresql`. Những hoạt động phức tạp hơn có thể chia thành `site.yml`, `deploy.yml`, `maintenance.yml` hay nhiều playbook theo trách nhiệm. Tên file là quy ước của dự án, không có ý nghĩa đặc biệt với Ansible trừ khi được tham chiếu trong lệnh hoặc qua cơ chế import.

## 6. Role: đóng gói logic cấu hình Nginx

Role tự động nạp các tệp chuẩn như `tasks/main.yml`, `defaults/main.yml`, `handlers/main.yml` khi chúng tồn tại. Điều này cho phép tách **logic thực hiện**, **giá trị mặc định** và **phản ứng khi cấu hình thay đổi**.

### 6.1. Giá trị mặc định

Tệp `roles/nginx_web/defaults/main.yml`:

```yaml
---
nginx_web_port: 80
nginx_web_page_title: "Website được quản lý bằng Ansible"
```

Giá trị trong role defaults có độ ưu tiên thấp; inventory có thể thay đổi mà không cần sao chép hay sửa mã task của role. Tiền tố `nginx_web_` giúp tránh xung đột tên biến khi dự án có nhiều role.

### 6.2. Các task của role

Tệp `roles/nginx_web/tasks/main.yml`:

```yaml
---
- name: Đảm bảo gói Nginx đã được cài
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Quản lý cấu hình site Nginx
  ansible.builtin.template:
    src: default-site.conf.j2
    dest: /etc/nginx/sites-available/default
    owner: root
    group: root
    mode: "0644"
  notify: Reload nginx

- name: Tạo trang HTML theo biến inventory
  ansible.builtin.template:
    src: index.html.j2
    dest: /var/www/html/index.html
    owner: root
    group: root
    mode: "0644"

- name: Đảm bảo dịch vụ Nginx được bật và đang chạy
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
```

Module `ansible.builtin.apt` trong ví dụ này dành cho Ubuntu/Debian. Với hệ điều hành khác, cần điều chỉnh module hoặc tách task theo họ hệ điều hành. `ansible.builtin.template` lấy file từ thư mục `templates/` của role và kết xuất biểu thức Jinja2; điều này phù hợp khi cổng hoặc nội dung phải khác theo môi trường.

### 6.3. Template dùng chung với giá trị biến

Tệp `roles/nginx_web/templates/default-site.conf.j2`:

```nginx
server {
    listen {{ nginx_web_port }};
    server_name _;
    root /var/www/html;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Tệp `roles/nginx_web/templates/index.html.j2`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>{{ nginx_web_page_title }}</title>
</head>
<body>
  <h1>{{ nginx_web_page_title }}</h1>
  <p>Môi trường: {{ deployment_environment }}</p>
  <p>Máy Ansible: {{ inventory_hostname }}</p>
</body>
</html>
```

Trong lần chạy với `-i inventories/dev/hosts.yml`, Ansible lấy cổng `8080` từ `group_vars/web.yml`, giá trị `deployment_environment` từ `group_vars/all.yml`, và tiêu đề đặc biệt của `web-dev-01` từ `host_vars`. Khi chọn inventory production, template dùng cổng `80` và tiêu đề production. **Cùng một role**, không cần rẽ nhánh bằng tên môi trường bên trong các task.

Ví dụ ghi đè cấu hình site mặc định của gói Nginx và trang HTML mặc định. Chỉ nên chạy trên máy thử nghiệm chuyên dùng cho bài thực hành; nếu máy đã chạy website khác, hãy thiết kế site riêng, cổng và đường dẫn phù hợp trước khi áp dụng.

### 6.4. Handler chỉ chạy khi có thay đổi được thông báo

Tệp `roles/nginx_web/handlers/main.yml`:

```yaml
---
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

Task quản lý tệp `default-site.conf.j2` có `notify: Reload nginx`. Khi nội dung cấu hình thực tế thay đổi và task báo `changed`, handler sẽ được kích hoạt; Ansible thường chạy handler sau các task của play, mỗi handler được thông báo chỉ chạy một lần ở lượt xử lý tương ứng. Trang HTML thay đổi không cần reload Nginx nên task tạo trang không gửi thông báo.

Trong môi trường vận hành thật, nên thêm cơ chế kiểm tra tính hợp lệ của cấu hình Nginx trước khi reload. Với dự án lớn, các role còn có thể sử dụng `files/` cho tệp sao chép nguyên trạng, `meta/` cho metadata/phụ thuộc, `vars/` cho biến nội bộ có độ ưu tiên cao, và `tests/` để kiểm tra role. Không nhất thiết tạo mọi thư mục ngay khi khởi tạo.

## 7. Cấu hình đường dẫn role và collection

Tệp `ansible.cfg` đặt ở gốc dự án:

```ini
[defaults]
roles_path = ./roles
```

Trong cấu trúc ví dụ, playbook nằm trong `playbooks/`, còn role nằm ở `roles/` bên cạnh. Cấu hình `roles_path` giúp Ansible tìm được role khi chạy từ dự án. Ansible có thứ tự tìm tệp cấu hình riêng, chịu ảnh hưởng của biến môi trường, thư mục làm việc và cài đặt người dùng; khi chạy trong CI, nên kiểm tra cấu hình thực sự đang được sử dụng và cố định working directory.

### 7.1. Collection được cài từ bên ngoài

Các module dùng trong role mẫu đều là `ansible.builtin`, thuộc thành phần lõi của Ansible, nên không cần tải collection bên ngoài để hiểu hoặc thử ví dụ Nginx. Nếu dự án sử dụng module từ `community.general` hay collection của nhà cung cấp cloud, hãy khai báo chúng ở `requirements.yml` để mọi người và pipeline có thể tái tạo cùng bộ phụ thuộc.

Ví dụ `requirements.yml` cho một dự án **có thêm nhu cầu dùng community.general**:

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

```bash
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list
```

Phiên bản `10.0.0` chỉ minh họa cách khóa phiên bản; khi áp dụng cần chọn phiên bản đã được kiểm thử và tương thích với bản `ansible-core` đang sử dụng. Nếu cần cài role bên ngoài, `requirements.yml` cũng có thể có mục `roles:` riêng, và có thể dùng `ansible-galaxy role install -r requirements.yml --roles-path roles` để cài các role đó. Không cần cài thêm collection nào cho ví dụ Nginx ở trên.

### 7.2. Đặt tên FQCN để tránh nhầm module

Module trong playbook được gọi bằng **Fully Qualified Collection Name (FQCN)**:

```yaml
- name: Minh họa tên module đầy đủ
  ansible.builtin.copy:
    src: sample.txt
    dest: /tmp/sample.txt
    mode: "0644"
```

Ví dụ này chỉ minh họa cú pháp FQCN; nếu thực thi task thì phải chuẩn bị tệp `sample.txt` phù hợp. Tên `ansible.builtin.copy` xác định rõ module thuộc collection nào. Với module bên ngoài, FQCN có dạng `<namespace>.<collection>.<module>`. Cách viết tường minh giúp hạn chế xung đột tên module giữa các collection và khiến nội dung dễ review hơn.

### 7.3. Nếu tự phát triển collection nội bộ

Khi nhiều dự án cùng chia sẻ module, plugin hoặc role nội bộ, có thể đóng gói thành collection với namespace của tổ chức. Một dạng tổ chức thường gặp:

```text
collections/
└── ansible_collections/
    └── acme/
        └── infrastructure/
            ├── galaxy.yml
            ├── roles/
            │   └── nginx_web/
            ├── plugins/
            │   └── modules/
            └── README.md
```

`acme` và `infrastructure` là tên giả định. Role khi đó có thể được tham chiếu bằng tên đầy đủ `acme.infrastructure.nginx_web`, miễn là collection nằm ở đường dẫn tìm kiếm được Ansible nhận diện hoặc đã được cài đúng cách. Đây là **phương án mở rộng** khi cần phân phối riêng, quản lý phiên bản và tái sử dụng giữa nhiều repository; dự án nhỏ có thể giữ role nội bộ ở `roles/` để dễ phát triển.

Không nên đặt tất cả logic vào collection chỉ vì dự án sử dụng Ansible. Collection tạo thêm vòng đời xây dựng, kiểm thử, phát hành và quản lý tương thích; chỉ nên tách khi lợi ích tái sử dụng và phân phối rõ ràng.

## 8. Quy trình chạy thử theo từng môi trường

Từ gốc `ansible-project/`, với Ansible đã được cài trên control node, các máy đích có thể kết nối SSH và tài khoản có quyền `sudo`:

```bash
# 1. Xác minh inventory và nhóm máy
ansible-inventory -i inventories/dev/hosts.yml --graph

# 2. Xem đúng host mà playbook sẽ tác động
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml --list-hosts

# 3. Kiểm tra cú pháp playbook
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml --syntax-check

# 4. Xem trước thay đổi; kết quả tùy mức hỗ trợ của module
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml --check --diff

# 5. Chạy thật ở dev
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml

# 6. Chạy lại để xem các task có còn báo changed không
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml
```

Khi cấu hình đã được áp dụng và điều kiện không đổi, các task theo trạng thái mong muốn thường báo `ok` trong lần chạy sau. Đây là tính **idempotent**, giúp chạy lại playbook an toàn hơn trong phần lớn trường hợp. Dẫu vậy, việc cài package, nâng quyền, kết nối mạng hoặc reload dịch vụ vẫn có thể thất bại; cần xem kết quả thật thay vì dựa hoàn toàn vào giả định.

Sau khi kiểm tra trên máy thử nghiệm, có thể truy cập trang demo bằng `http://<IP-may-dev>:8080/` nếu mạng và firewall cho phép. Với production, cổng mẫu là `80` và cần xác nhận máy thực sự dành cho role này.

Trước khi triển khai production, kiểm tra **đúng inventory**, **đúng số lượng máy**, **đúng phiên bản phụ thuộc** và **đúng nội dung thay đổi**. Có thể triển khai theo từng máy bằng `--limit`:

```bash
# Chỉ xử lý một máy production để kiểm tra bước đầu
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --limit web-prod-01 \
  --check --diff
```

Sau bước xem trước này, một lần chạy thật trên máy được chọn vẫn phải được phê duyệt theo quy trình của tổ chức. `--check` chỉ mô phỏng các thay đổi mà module hỗ trợ; nó không bảo đảm mọi lỗi runtime hoặc phụ thuộc sẽ xuất hiện trước. Có thể kết hợp CI/CD, review, Ansible Lint, kiểm thử trên môi trường tương đồng, giới hạn theo nhóm máy và theo dõi sau triển khai.

## 9. Quy tắc quản trị dự án khi nhiều người cùng làm

### 9.1. Cố định trách nhiệm, không tạo nhiều nguồn sự thật

- **Inventory** định nghĩa máy và nhóm máy; hạn chế ghi IP trực tiếp trong role hoặc playbook.
- **`group_vars` và `host_vars`** định nghĩa dữ liệu triển khai; không sao chép toàn bộ role chỉ để đổi cổng hoặc tên ứng dụng.
- **`defaults`** định nghĩa giá trị có thể ghi đè; tránh dùng `vars/main.yml` cho những cấu hình mà người gọi thường phải thay đổi vì độ ưu tiên của role vars cao hơn role defaults.
- **Role** đảm nhận một trách nhiệm rõ ràng, đặt tên task cụ thể và sử dụng module FQCN.
- **`requirements.yml`** ghi rõ phụ thuộc ngoài dự án; nâng phiên bản cần đi cùng kiểm thử và review.

### 9.2. Bảo vệ dữ liệu bí mật

Không đưa khóa SSH riêng, mật khẩu production hoặc token chưa mã hóa vào `group_vars`, `host_vars`, template hay Git. Với biến nhạy cảm có thể dùng **Ansible Vault** để mã hóa tệp hoặc giá trị; trong hệ thống lớn có thể tích hợp secret manager. Không ghi bí mật vào output và cân nhắc `no_log: true` trên task có khả năng xuất dữ liệu nhạy cảm. Vault bảo vệ dữ liệu khi lưu trữ ở dạng mã hóa, còn quyền truy cập khóa giải mã, log và môi trường chạy vẫn cần quản lý riêng.

### 9.3. Giữ ranh giới dev và production

Chọn inventory tường minh, kiểm tra `--list-hosts`, giới hạn phạm vi bằng `--limit` khi cần và lưu lịch sử pipeline tương ứng với commit cấu hình. Nếu cùng một host xuất hiện ở nhiều inventory, cần quy định rõ lý do, trách nhiệm và biến nào được áp dụng; cấu hình trùng lặp không có kiểm soát khiến khó dự đoán kết quả.

### 9.4. Đặt tên và quản lý sự phát triển

Ưu tiên tên thư mục, nhóm và biến diễn đạt chức năng như `web`, `database`, `nginx_web_port`. Dùng chữ thường và dấu gạch dưới cho role/biến để dễ đọc; đặt tên host sao cho nhất quán với naming convention của đội. Chỉ tách thêm playbook, role hay collection khi thực sự có ranh giới trách nhiệm hoặc nhu cầu dùng lại rõ ràng. Với dự án lớn, có thể thêm `docs/`, `tests/`, thư mục kiểm tra trong CI và hướng dẫn chạy để người mới không phải suy đoán môi trường mặc định.

## 10. Lỗi thường gặp và cách phát hiện

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Playbook báo không tìm thấy role `nginx_web` | Đặt role sai chỗ hoặc `roles_path` không trỏ tới thư mục phù hợp | Xác minh `ansible.cfg`, working directory và đường dẫn role |
| `hosts: web` không chọn máy nào | Inventory đang chọn không có nhóm `web`, hoặc nhóm có tên khác | Dùng `ansible-inventory --graph` và `--list-hosts` |
| Biến không đổi khi chuyển môi trường | Đang trỏ sai `-i`, tên nhóm/host không khớp tên `group_vars`/`host_vars`, hoặc biến bị ghi đè ở nơi khác | Kiểm tra inventory đang dùng và vị trí khai báo biến |
| Cổng Nginx đúng trên dev nhưng sai trên production | Cấu hình bị ghi cứng trong task/template hoặc biến production thiếu | Đưa cổng vào role defaults và `group_vars/web.yml` của từng môi trường |
| Một task không tìm thấy module | Chưa cài collection, phiên bản không phù hợp hoặc dùng sai FQCN | Kiểm tra `requirements.yml`, `ansible-galaxy collection list` và tên module |
| Chạy lại luôn báo `changed` | Task không idempotent hoặc có nguồn dữ liệu thay đổi mỗi lần chạy | Kiểm tra module, điều kiện và template thay vì chỉ dựa vào output tổng kết |
| `--check` chạy được nhưng chạy thật thất bại | Module hỗ trợ check mode hạn chế, thiếu đặc quyền/phụ thuộc hoặc thay đổi gây lỗi runtime | Kiểm thử trên máy thử nghiệm, kiểm tra cấu hình dịch vụ và triển khai theo đợt |

## 11. Bài tập áp dụng

**Bài tập 1 — Thêm môi trường staging.** Từ cấu trúc mẫu, hãy thêm `inventories/staging/hosts.yml`, `group_vars/all.yml`, `group_vars/web.yml`. Cấu hình nhóm `web`, đặt cổng `8081`, tên website “Website STAGING” và dùng lại nguyên `roles/nginx_web/` cùng `playbooks/site.yml`. Viết lệnh `--list-hosts` và `--check --diff` cho staging.

**Bài tập 2 — Giảm ngoại lệ host.** Giả sử có 20 máy web mà 18 máy dùng chung `nginx_web_page_title`, còn hai máy dùng giá trị khác. Bạn sẽ lưu từng biến ở `defaults`, `group_vars` hay `host_vars`? Giải thích vì sao cách đó giúp tránh lặp và dễ review.

**Bài tập 3 — Phụ thuộc bên ngoài.** Một role mới dùng module của `community.general`. Hãy chỉ ra nơi khai báo dependency, lệnh cài collection và cách gọi module bằng FQCN. Giải thích rủi ro nếu mỗi người cài một phiên bản khác nhau.

**Bài tập 4 — Kiểm soát thay đổi.** Một đồng nghiệp chuẩn bị chạy playbook với inventory production. Hãy liệt kê các lệnh giúp xác định máy đích, kiểm tra cú pháp, xem trước thay đổi và giới hạn chỉ một máy; giải thích hạn chế của check mode.

**Gợi ý tự đối chiếu:** (1) staging có inventory và biến riêng, role/playbook giữ nguyên; thêm `-i inventories/staging/hosts.yml` vào lệnh. (2) lưu giá trị chung ở `group_vars/web.yml`, chỉ dùng `host_vars` cho hai ngoại lệ; role defaults giữ giá trị dự phòng. (3) quản lý ở `requirements.yml`, cài bằng `ansible-galaxy collection install -r requirements.yml`, gọi theo dạng `namespace.collection.module` và khóa phiên bản đã kiểm thử. (4) lần lượt dùng `ansible-inventory --graph`, `--list-hosts`, `--syntax-check`, `--check --diff`, `--limit`; check mode không thay thế chạy thử thực tế trên staging.

## Tổng kết

Trong Ansible, **inventory quyết định máy đích và biến môi trường**, **playbook diễn đạt ý định thực thi**, **role gom logic cấu hình có thể tái sử dụng**, còn **collection đóng gói và phân phối thành phần dùng chung**. Tổ chức rõ những ranh giới này giúp mở rộng từ một máy thử nghiệm sang nhiều nhóm máy, kiểm soát sự khác biệt giữa môi trường và đưa thay đổi vào quy trình review, kiểm tra và vận hành có thể lặp lại. Từ cấu trúc nền tảng này, bạn có thể học sâu hơn về quản lý biến Jinja2, roles, collections, Vault và cách thiết kế playbook nhất quán cho hạ tầng thực tế.
