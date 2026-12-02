# Phân biệt role độc lập và role nằm trong collection

Trong Ansible, **role** là đơn vị tái sử dụng giúp gom những thành phần cùng phục vụ một chức năng: task, handler, biến, giá trị mặc định, template và file tĩnh. Một role cấu hình máy chủ web có thể được gọi từ nhiều playbook và áp dụng cho nhiều nhóm máy mà không phải sao chép logic triển khai.

Role có thể được phân phối dưới dạng **role độc lập** (standalone role) hoặc **role nằm trong collection** (collection role). Hai hình thức thường có **cách viết task và hành vi thực thi tương tự nhau**; khác biệt chủ yếu nằm ở **nơi lưu trữ, cách định danh, cơ chế cài đặt, quản lý phụ thuộc và phát hành phiên bản**.

Đây là kiến thức nền của chương **Collections**, nằm trong lộ trình quản lý cấu hình hạ tầng bằng Ansible: sau khi làm quen inventory, kết nối, playbook, module, biến Jinja2 và roles, người học cần chọn cách đóng gói nội dung phù hợp để triển khai nhất quán trên nhiều máy và trong pipeline tự động hóa.

## 1. Mục tiêu

Sau bài này, bạn có thể:

- Nhận biết role độc lập và role trong collection qua đường dẫn và cấu trúc thư mục.
- Gọi đúng role bằng tên ngắn hoặc tên định danh đầy đủ (FQCN).
- Phân biệt cách cài standalone role qua `ansible-galaxy role` với cách cài cả collection qua `ansible-galaxy collection`.
- Hiểu phạm vi phiên bản và phụ thuộc của từng hình thức phân phối.
- Tự tạo ví dụ chạy trên `localhost`, xử lý những lỗi thường gặp và chọn cách tổ chức cho một dự án DevOps.

## 2. Role là gì và những gì vẫn giống nhau?

Một role thông thường có cấu trúc:

```text
webserver/
├── tasks/
│   └── main.yml
├── handlers/
│   └── main.yml
├── defaults/
│   └── main.yml
├── vars/
│   └── main.yml
├── templates/
├── files/
└── meta/
    └── main.yml
```

Các thư mục có chức năng:

| Vị trí | Vai trò |
| --- | --- |
| `tasks/main.yml` | Điểm vào chính của các task trong role. |
| `handlers/main.yml` | Handler được gọi bằng `notify`, chẳng hạn khởi động lại dịch vụ. |
| `defaults/main.yml` | Các giá trị mặc định có mức ưu tiên biến thấp, thường dùng để cho phép cấu hình từ bên ngoài. |
| `vars/main.yml` | Biến thuộc role, có mức ưu tiên cao hơn role defaults. |
| `templates/` | Mẫu Jinja2 để tạo file cấu hình. |
| `files/` | File tĩnh phục vụ `copy` hoặc tác vụ khác. |
| `meta/main.yml` | Metadata và quan hệ phụ thuộc role khi cần. |

Không bắt buộc mọi role đều có đầy đủ các thư mục trên. Đối với role đơn giản, `tasks/main.yml` là điểm vào cốt lõi; Ansible bỏ qua những thư mục tùy chọn không tồn tại.

**Đặc điểm giữ nguyên khi role được đưa vào collection:** bên trong `roles/webserver/` của collection, file `tasks/main.yml` vẫn chứa các task Ansible thông thường; role vẫn dùng defaults, handlers, templates và variables. Các quy tắc về thực thi role, thứ tự ưu tiên biến, `when`, tags, `import_role` và `include_role` không tự đổi chỉ vì role thuộc collection.

## 3. Role độc lập: tổ chức riêng và tìm qua role search path

**Role độc lập** là một role nằm trong thư mục roles của project hoặc trong một vị trí thuộc *role search path* của Ansible. Ví dụ:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── webserver/
        ├── defaults/main.yml
        ├── tasks/main.yml
        └── handlers/main.yml
```

Nếu thư mục `roles/` ở cạnh playbook, có thể gọi role bằng tên ngắn:

```yaml
---
- name: Cấu hình máy chủ web
  hosts: web
  become: true
  roles:
    - role: webserver
```

Ngoài mục `roles:`, bạn cũng có thể dùng:

```yaml
tasks:
  - name: Nạp role cấu hình web lúc chạy
    ansible.builtin.include_role:
      name: webserver
```

Với role được phân phối riêng trên Ansible Galaxy, tên có thể mang định dạng kiểu `author.role`, ví dụ `geerlingguy.nginx`. Đây là **tên role trên Galaxy**, không tự động có nghĩa role đó thuộc một collection. Điều cần kiểm tra là role đã được cài theo cơ chế nào và thư mục thực tế nằm ở đâu.

Các nguồn tìm role độc lập thường gồm thư mục `roles/` gần playbook, các vị trí được cấu hình qua `roles_path`/`ANSIBLE_ROLES_PATH` và các thư mục role mặc định của môi trường Ansible. Nếu có nhiều role trùng tên trong các đường dẫn tìm kiếm, việc chọn role phụ thuộc thứ tự tra cứu của môi trường.

### Tạo và quản lý role độc lập

```bash
# Tạo skeleton role độc lập trong thư mục roles của project.
ansible-galaxy role init webserver --init-path roles

# Liệt kê role đã cài trong một đường dẫn xác định.
ansible-galaxy role list --roles-path ./roles

# Cài role Galaxy từ tệp requirements dành cho role.
ansible-galaxy role install -r requirements-roles.yml --roles-path ./roles
```

Ví dụ `requirements-roles.yml` (tên và phiên bản minh họa):

```yaml
---
roles:
  - name: ten_tac_gia.webserver
    version: "1.2.0"
```

Thay tên/phiên bản bằng role thực sự đã xuất bản hoặc nguồn Git hợp lệ khi áp dụng vào dự án thật. Role độc lập thường có lịch phát hành và phiên bản riêng biệt; dự án có thể chỉ cập nhật role web mà không phải cập nhật những role khác.

## 4. Role trong collection: nằm dưới namespace và tên collection

**Collection** là gói phân phối Ansible chứa nhiều loại nội dung: roles, modules, plugins, playbooks, tài liệu và metadata. Thư mục collection có cặp định danh `namespace.collection`, ví dụ `acme.platform`; đây là tên minh họa cho nội dung nội bộ của một tổ chức.

```text
ansible-project/
├── site.yml
└── collections/
    └── ansible_collections/
        └── acme/
            └── platform/
                ├── galaxy.yml
                ├── roles/
                │   └── webserver/
                │       ├── defaults/main.yml
                │       ├── tasks/main.yml
                │       └── handlers/main.yml
                ├── plugins/
                │   └── modules/
                └── docs/
```

Trong đó:

- `acme`: namespace của collection.
- `platform`: tên collection.
- `webserver`: tên role nằm trong collection.
- `galaxy.yml`: metadata phát hành **collection**, gồm tên, namespace, version và các thông tin liên quan.

Tên đầy đủ của role theo dạng **`namespace.collection.role`**:

```yaml
---
- name: Dùng role được đóng gói trong collection
  hosts: web
  become: true
  roles:
    - role: acme.platform.webserver
```

Hoặc dùng cùng tên đầy đủ khi nạp role trong danh sách task:

```yaml
tasks:
  - name: Nạp role của collection
    ansible.builtin.include_role:
      name: acme.platform.webserver
```

Trong một số ngữ cảnh, `collections:` ở cấp play giúp Ansible phân giải tên ngắn. Tuy nhiên, cách dễ đọc và ít nhầm lẫn nhất khi dùng collection role trong playbook là **ghi đầy đủ `acme.platform.webserver`**. Việc chỉ khai báo `collections: [acme.platform]` không cài collection và cũng không bảo đảm mọi môi trường có đúng nội dung đó.

### Tạo và quản lý collection

```bash
# Tạo skeleton collection vào đường dẫn chuẩn của project.
ansible-galaxy collection init acme.platform \
  --init-path collections/ansible_collections

# Tạo role nằm dưới collection vừa tạo.
ansible-galaxy role init webserver \
  --init-path collections/ansible_collections/acme/platform/roles

# Kiểm tra collection khả dụng trong đường dẫn project.
ansible-galaxy collection list --collections-path ./collections
```

Phần `galaxy.yml` do lệnh khởi tạo sinh ra chứa metadata collection; cần hoàn thiện metadata trước khi build và xuất bản. Sau khi hoàn thiện, có thể đóng gói:

```bash
ansible-galaxy collection build \
  collections/ansible_collections/acme/platform \
  --output-path dist
```

Tệp phát hành là một archive collection; người dùng cài **toàn bộ collection**, không cài riêng `acme.platform.webserver` bằng `ansible-galaxy role install`.

Ví dụ `requirements-collections.yml` sử dụng một collection đã được xuất bản (tên, phiên bản cần thay theo nhu cầu thực):

```yaml
---
collections:
  - name: acme.platform
    version: "1.2.0"
```

```bash
ansible-galaxy collection install \
  -r requirements-collections.yml \
  --collections-path ./collections
```

Lệnh này chỉ thành công khi collection tương ứng có trên nguồn phân phối đang cấu hình hoặc bạn trỏ tới một archive/Git source hợp lệ. Tên `acme.platform` trong bài chỉ là dữ liệu minh họa.

## 5. Bảng so sánh trực tiếp

| Tiêu chí | Role độc lập | Role nằm trong collection |
| --- | --- | --- |
| Đơn vị phân phối | Một role riêng lẻ | Cả collection, có thể chứa nhiều role và plugin |
| Vị trí thường gặp | `roles/webserver/` | `collections/ansible_collections/acme/platform/roles/webserver/` |
| Tên gọi điển hình | `webserver` hoặc tên Galaxy `author.role` | `acme.platform.webserver` |
| Cài từ Galaxy | `ansible-galaxy role install` | `ansible-galaxy collection install` |
| Liệt kê nội dung đã cài | `ansible-galaxy role list` | `ansible-galaxy collection list` |
| Metadata phát hành | Thông tin của từng role/nguồn role | `galaxy.yml` ở gốc collection |
| Phạm vi phiên bản | Version của từng role | Version của cả collection |
| Thành phần kèm theo | Cấu trúc role | Nhiều roles, modules, plugins và tài liệu cùng namespace |
| Tham chiếu plugin/module | Thường dùng plugin đã có hoặc FQCN từ collection cài riêng | Có thể phát hành plugin cùng collection để các role sử dụng |
| Cách thực thi task | Task/handler/defaults của role | Vẫn là task/handler/defaults của role |

**Sự khác nhau cốt lõi:** collection giúp quản lý **một tập nội dung Ansible liên quan** dưới cùng namespace và lịch phát hành, trong khi standalone role phù hợp để phân phối **một vai trò riêng biệt**.

Không nên suy luận rằng role trong collection tự động chạy nhanh hơn, được bảo mật hơn hoặc không còn tương thích với `include_role`. Hiệu quả, bảo mật và khả năng tương thích còn phụ thuộc vào cách viết role, phiên bản Ansible, plugins và môi trường chạy.

## 6. Thực hành trên localhost: cùng một role, hai cách đóng gói

Thí nghiệm này chỉ in thông điệp bằng `ansible.builtin.debug`, không sửa hệ điều hành. Giả sử đã cài Ansible và tạo một thư mục làm việc tên `lab/`.

### Bước 1 — Tạo cấu trúc hai role

Tại thư mục `lab/`:

```bash
ansible-galaxy role init webserver --init-path roles
ansible-galaxy collection init acme.platform \
  --init-path collections/ansible_collections
ansible-galaxy role init webserver \
  --init-path collections/ansible_collections/acme/platform/roles
```

Cấu trúc cần có:

```text
lab/
├── roles/
│   └── webserver/
│       ├── defaults/main.yml
│       └── tasks/main.yml
├── collections/
│   └── ansible_collections/
│       └── acme/
│           └── platform/
│               ├── galaxy.yml
│               └── roles/
│                   └── webserver/
│                       ├── defaults/main.yml
│                       └── tasks/main.yml
├── standalone.yml
└── collection.yml
```

### Bước 2 — Viết cùng nội dung vào hai role

Trong **cả hai** file `defaults/main.yml`, ghi:

```yaml
---
web_listen_port: 8080
```

Trong **cả hai** file `tasks/main.yml`, ghi:

```yaml
---
- name: Thông báo cổng của ứng dụng
  ansible.builtin.debug:
    msg: "Đang cấu hình web trên cổng {{ web_listen_port }}"
```

Đây là cùng một logic task. Trong thực tế, có thể triển khai bằng `ansible.builtin.template`, `ansible.builtin.package`, `ansible.builtin.service` và dùng handlers để cập nhật cấu hình, nhưng `debug` giúp ví dụ an toàn và tập trung vào cách Ansible tìm role.

### Bước 3 — Gọi standalone role

Tạo file `standalone.yml` ngay dưới `lab/`:

```yaml
---
- name: Thử role độc lập
  hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: webserver
      vars:
        web_listen_port: 8081
```

Chạy:

```bash
ansible-playbook -i localhost, standalone.yml
```

Task của `roles/webserver` sẽ in thông điệp với cổng `8081` vì playbook đã ghi đè giá trị mặc định trong role.

### Bước 4 — Gọi role trong collection

Tạo file `collection.yml`:

```yaml
---
- name: Thử role trong collection
  hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: acme.platform.webserver
      vars:
        web_listen_port: 9090
```

Chạy từ thư mục `lab/`:

```bash
ansible-playbook -i localhost, collection.yml
```

Task nằm tại `collections/ansible_collections/acme/platform/roles/webserver/tasks/main.yml` sẽ in thông điệp với cổng `9090`. Cấu trúc `collections/ansible_collections/` đặt cạnh playbook là một vị trí Ansible hỗ trợ tìm collection. Nếu project dùng vị trí khác, cần cấu hình đường dẫn collection phù hợp, chẳng hạn `ANSIBLE_COLLECTIONS_PATH` hoặc `collections_path`.

**Quan sát then chốt:** cùng `tasks/main.yml` và `defaults/main.yml` nhưng hai playbook dùng tên role khác nhau. Tên đầy đủ `acme.platform.webserver` trỏ đến role nằm trong collection, thay vì dựa vào việc tìm `webserver` trong role search path.

## 7. Phiên bản, phụ thuộc và khả năng tái sử dụng

### Phiên bản được quản lý ở cấp nào?

Với standalone role, một dự án có thể khai báo:

```yaml
---
roles:
  - name: example_author.webserver
    version: "2.1.0"
  - name: example_author.monitoring
    version: "1.4.0"
```

Hai phiên bản là độc lập (các tên giả định minh họa cấu trúc).

Với collection:

```yaml
---
collections:
  - name: acme.platform
    version: "2.1.0"
```

Phiên bản `2.1.0` là phiên bản của **toàn bộ `acme.platform`**, bao gồm mọi role và plugin được phát hành trong gói đó. Không có cơ chế Galaxy tiêu chuẩn để yêu cầu riêng `acme.platform.webserver` ở một version và `acme.platform.monitoring` ở version khác trong **cùng một collection** đang cài đặt.

Khi thay phiên bản collection, cần đọc changelog và xác minh những thành phần phụ thuộc vào collection đó; nâng một gói có thể ảnh hưởng đồng thời đến nhiều role/plugin.

### Phụ thuộc của role khác phụ thuộc của collection

Role có thể khai báo role dependencies trong `meta/main.yml`:

```yaml
---
dependencies:
  - role: common
```

Đối với collection, file `galaxy.yml` có thể khai báo dependencies ở **cấp collection** (ví dụ một collection khác mà gói cần). Đây là quan hệ phụ thuộc ở mức phân phối, không có nghĩa tất cả các role trong collection sẽ chạy task của các role phụ thuộc ở mỗi lần thực thi.

Một role bên trong collection vẫn có thể có `meta/main.yml` riêng và khai báo role dependencies như role thông thường. Cần phân biệt:

- **Dependency khi cài gói:** một collection cần collection khác để dùng plugin/role liên quan.
- **Dependency khi thực thi role:** một role yêu cầu role khác trong quy trình chạy.

Nên khai báo và khóa phiên bản các dependency ở project hoặc execution environment để tránh việc máy của người phát triển và pipeline CI sử dụng phiên bản khác nhau.

### Phân biệt tên Galaxy và FQCN

Định danh như `example_author.webserver` trong phần `roles:` của requirements là cách Galaxy thường đặt tên standalone role. Định danh `acme.platform.webserver` là FQCN của một role nằm trong collection, gồm **ba thành phần**. Đừng chọn lệnh cài đặt chỉ dựa vào cảm giác tên có dấu chấm; hãy xem nội dung được phát hành là role hay collection.

## 8. Dùng import, include và tags có khác không?

Không. Hai dạng role đều có thể dùng `roles:`, `ansible.builtin.import_role` (nạp tĩnh) hoặc `ansible.builtin.include_role` (nạp động), miễn là Ansible tìm được role:

```yaml
---
- name: Ví dụ gọi role theo từng thời điểm
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Import role độc lập khi phân tích playbook
      ansible.builtin.import_role:
        name: webserver

    - name: Include role trong collection khi chạy
      ansible.builtin.include_role:
        name: acme.platform.webserver
```

Giữa `import_role` và `include_role`, quy tắc về thời điểm nạp và kế thừa tags khác nhau; đó là khác biệt giữa **static import** và **dynamic include**, chứ không phải khác biệt giữa standalone role và collection role. Đặc biệt, `--list-tasks` có thể không mở rộng những task của `include_role` như với `import_role`.

Các role dùng biến Jinja2, Vault và handlers theo cách tương tự bất kể kiểu đóng gói. Việc đặt role vào collection không tự mã hóa secrets hay làm chúng an toàn hơn. Những biến bí mật vẫn cần được quản lý qua Ansible Vault hoặc hệ thống bí mật phù hợp và không nên ghi giá trị nhạy cảm trực tiếp vào task/defaults trong mã nguồn.

## 9. Chọn standalone role hay collection cho dự án?

| Tình huống | Cân nhắc |
| --- | --- |
| Chỉ cần một role cấu hình dịch vụ nhỏ và muốn quản lý bản phát hành riêng | **Standalone role** thường đủ đơn giản. |
| Một nhóm sở hữu nhiều role liên quan (web, monitoring, firewall), cùng plugin nội bộ | **Collection** cung cấp namespace và bản phát hành chung. |
| Phát triển module/filter/lookup plugin riêng kèm các role sử dụng chúng | **Collection** giúp phân phối cùng các plugin đó. |
| Dự án lâu năm đã có roles đơn lẻ ổn định | Có thể tiếp tục dùng standalone role; không cần di chuyển chỉ để đổi cấu trúc thư mục. |
| Nhiều đội dùng cùng tên role phổ biến như `common` hay `webserver` | **FQCN của collection role** giúp chỉ rõ nguồn và hạn chế nhầm tên. |
| Muốn cập nhật các role theo nhịp phát hành độc lập | Nhiều standalone roles hoặc tách thành các collection phù hợp có thể linh hoạt hơn một collection lớn. |

Trong thực tế, **một playbook có thể dùng cả hai loại**. Chẳng hạn, role tự viết cho một ứng dụng nằm trong `roles/app`, còn collection nội bộ `acme.platform` cung cấp role chung và các plugin cho nhiều team. Việc tái sử dụng có giá trị nhất khi interface của role rõ ràng: tên biến đầu vào, giá trị mặc định, tác động lên máy đích, handlers và phiên bản được hỗ trợ.

## 10. Xử lý các lỗi thường gặp

### `the role 'webserver' was not found`

Nguyên nhân có thể là `roles/webserver` chưa tồn tại, playbook nằm ở vị trí khác dự định, hoặc cấu hình `roles_path` không chứa role.

Hướng kiểm tra: xác định thư mục `roles/webserver/tasks/main.yml`, chạy `ansible-galaxy role list` với đúng đường dẫn nếu role được cài từ Galaxy, rồi sửa đường dẫn hoặc tên role. Nếu role thuộc collection, gọi bằng FQCN của nó.

### `the role 'acme.platform.webserver' was not found`

Nguyên nhân có thể là chưa cài collection, cài sai nơi, thiếu role `roles/webserver` bên trong collection, hoặc gõ sai namespace/collection/role.

Hướng kiểm tra: `ansible-galaxy collection list`, đường dẫn `collections/ansible_collections/acme/platform/roles/webserver/`, cách playbook được chạy và các biến/thiết lập đường dẫn collection. Với tên giả định `acme.platform` trong bài, cần tự tạo skeleton collection trước.

### Đã cài collection nhưng chạy `ansible-galaxy role list` không thấy role

Lệnh role list là công cụ kiểm tra standalone roles. Role nằm trong collection là nội dung **bên trong gói collection** nên hãy kiểm tra bằng `ansible-galaxy collection list` và cấu trúc thư mục đã cài. Đừng kỳ vọng mọi collection role xuất hiện như một standalone role.

### Hai role cùng tên và playbook chạy nhầm role

Dùng FQCN khi gọi role trong collection; với standalone role, kiểm tra `roles_path` và thư mục dự án. Tránh đặt tên ngắn trùng nhau trong các vị trí tra cứu nếu nhóm không kiểm soát được thứ tự tìm kiếm.

### Role trong collection gọi plugin không thấy

Phải bảo đảm module/plugin đã có trong collection đúng phiên bản và tham chiếu chính xác tới namespace. Khi nghi ngờ, dùng FQCN của module như `ansible.builtin.template` hoặc `acme.platform.ten_module`, đồng thời kiểm tra tính tương thích với `ansible-core` đang chạy.

## 11. Kiểm tra trước khi đưa vào pipeline

Đối với dự án triển khai cấu hình nhiều máy, áp dụng chung quy trình kiểm tra:

1. Kiểm tra role và collection thực sự tồn tại trong các đường dẫn mà CI/execution environment sử dụng.
2. Khóa các phiên bản trong requirements hoặc ảnh execution environment; lưu ý role version và collection version không cùng một phạm vi.
3. Chạy `ansible-playbook --syntax-check` với inventory, biến và playbook thích hợp.
4. Chạy `--check --diff` khi module hỗ trợ, trên inventory thử nghiệm hoặc tập máy nhỏ; check mode không mô phỏng hoàn hảo mọi module và mọi nhánh logic.
5. Kiểm tra cách role xử lý defaults, biến Jinja2, handlers và dữ liệu Vault theo cùng tiêu chuẩn, bất kể role được phân phối theo hình thức nào.

Ví dụ:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff --limit staging
```

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Thư mục nào thể hiện rõ nhất một role nằm trong collection?

A. `roles/webserver/tasks/main.yml`  
B. `collections/ansible_collections/acme/platform/roles/webserver/tasks/main.yml`  
C. `tasks/webserver/main.yml`

**Đáp án:** B. Role thuộc namespace `acme` và collection `platform`.

**Câu 2.** Nếu muốn dùng role `webserver` ở đường dẫn của câu 1B, tên nào nên dùng để tham chiếu minh bạch trong playbook?

**Đáp án:** `acme.platform.webserver`.

**Câu 3.** Có hai role `webserver` và `monitoring` cùng nằm trong collection `acme.platform`. Có thể cài riêng `webserver` bản 1.0 và `monitoring` bản 2.0 bằng `ansible-galaxy collection install` đối với cùng bản cài collection không?

**Đáp án:** Không. Đơn vị phiên bản và cài đặt của Galaxy collection là **toàn bộ collection**. Muốn quản lý phiên bản riêng cần thiết kế thành các đơn vị phân phối khác phù hợp.

**Câu 4.** Khi chuyển role độc lập vào `roles/` của một collection, có phải thay mọi `ansible.builtin.debug` thành cách gọi module khác không?

**Đáp án:** Không. Logic Ansible vẫn hoạt động theo cơ chế role thông thường. Cần cập nhật đường dẫn đóng gói, metadata, cách cài đặt và các tham chiếu role theo FQCN.

**Câu 5.** Một playbook gọi `acme.platform.webserver` nhưng Ansible báo không tìm thấy. Nên kiểm tra những gì?

**Đáp án:** Collection `acme.platform` đã được cài/tạo chưa; vị trí `ansible_collections/acme/platform` có nằm trong collection search path không; thư mục `roles/webserver` và `tasks/main.yml` có tồn tại không; tên FQCN có chính xác không.

## Ghi nhớ

- **Standalone role:** thường nằm ở `roles/<role_name>/`, tìm qua role search path, cài và quản lý như một role riêng.
- **Collection role:** nằm trong `ansible_collections/<namespace>/<collection>/roles/<role_name>/`, gọi rõ ràng bằng `namespace.collection.role`, được cài và phát hành cùng toàn bộ collection.
- **Cơ chế bên trong role:** task, defaults, handlers, templates, biến Jinja2 và cách thực thi về cơ bản giữ nguyên.
- **Quản lý phiên bản:** standalone role có version riêng; collection role đi theo version của collection chứa nó.
- **Quyết định thiết kế:** chọn đơn vị phân phối theo phạm vi tái sử dụng, nhóm sở hữu, nhu cầu plugin và nhịp phát hành; các playbook có thể dùng đồng thời hai loại role.

### Tài liệu tham khảo

- [Ansible Documentation — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html): cấu trúc role và cách dùng `roles`, `import_role`, `include_role`.
- [Ansible Documentation — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using.html): cài đặt, đường dẫn và tham chiếu nội dung trong collection.
- [Ansible Documentation — Collection structure](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections_structure.html): bố cục namespace, collection, roles và plugins.
- [Ansible Documentation — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html): cài và quản lý roles, collections bằng Ansible Galaxy.
