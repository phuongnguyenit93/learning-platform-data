# Xử lý lỗi collection, FQCN và đường dẫn tìm kiếm trong Ansible

Một playbook Ansible có thể chạy tốt trên laptop nhưng thất bại trong CI hoặc AWX/Automation Controller với thông báo `couldn't resolve module/action`. Một role có thể tồn tại trong Git nhưng Ansible vẫn báo `the role was not found`. Hoặc collection đã được cài nhưng plugin vẫn không tải được vì đang chạy bằng một phiên bản `ansible-core`, một môi trường Python hoặc một **Execution Environment (EE)** khác.

Những tình huống này có điểm chung: **tên mà playbook yêu cầu, mã plugin có thật và đường dẫn mà tiến trình Ansible đang tìm kiếm chưa khớp với nhau**. Sửa bằng cách cài lại mọi package ngẫu nhiên thường chỉ che lỗi ở một máy, khiến môi trường kế tiếp tiếp tục thất bại.

Bài học thuộc chương **Chẩn đoán** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Chúng ta kết hợp kiến thức inventory, playbook, module, Jinja2, roles, collections, Vault và vận hành nhiều host để xây dựng quy trình xác định chính xác: **Ansible đang chạy ở đâu, tìm plugin ở đâu, tìm theo tên nào và vì sao không tải được mã đã tìm thấy**.

Sau bài này, bạn có thể:

- Phân biệt collection, role, module, action, lookup, filter, connection và inventory plugin.
- Viết FQCN (*Fully Qualified Collection Name*) đúng dạng `namespace.collection.plugin`.
- Đọc thông báo lỗi để phân biệt **không tìm được plugin**, **đường dẫn sai**, **phiên bản không tương thích** và **dependency runtime bị thiếu**.
- Dùng `ansible --version`, `ansible-galaxy collection list`, `ansible-doc`, `ansible-config` và `--syntax-check` để thu thập bằng chứng.
- Hiểu cấu trúc `ansible_collections/<namespace>/<collection>`, cấu hình `collections_path`, `ANSIBLE_COLLECTIONS_PATH` và `ansible.cfg`.
- Khắc phục khác biệt giữa terminal cá nhân, virtual environment, CI runner và EE của AWX/Controller.
- Chuẩn hóa dependencies và kiểm tra trước khi rollout mà không cài bừa hoặc sửa quyền hệ thống không cần thiết.

## 1. Ba lớp cần tách khi chẩn đoán

Trước khi chạy lệnh, xác định lỗi đang nằm ở lớp nào:

| Lớp | Câu hỏi | Ví dụ nguyên nhân |
| --- | --- | --- |
| **Định danh** | Tên trong playbook có đúng plugin type, namespace, collection và plugin không? | Gõ nhầm `community.general.ini_fle`; dùng tên role như module |
| **Khám phá (discovery)** | Phiên Ansible hiện tại có nhìn thấy collection/role ở đường dẫn nó tìm kiếm không? | Collection cài cho user khác, `collections_path` sai, chạy trong EE khác |
| **Nạp và thực thi (load/runtime)** | Tìm được mã rồi thì phiên bản, Python dependency, plugin redirect và API có tương thích không? | SDK chưa cài trong EE, collection đòi `ansible-core` mới hơn |

Đây là ba bước khác nhau. Một collection xuất hiện trong danh sách cài đặt **chưa đủ** chứng minh module mà bạn gọi tồn tại trong phiên bản đó; một module tìm thấy qua `ansible-doc` **chưa đủ** chứng minh nó chạy được trên host với Python hoặc quyền phù hợp.

```mermaid
flowchart TD
    A["Playbook dùng tên plugin"] --> B{"Tên/FQCN và loại plugin đúng?"}
    B -->|Không| N["Sửa namespace, collection, tên và plugin type"]
    B -->|Có| C{"Collection/role được nhìn thấy?"}
    C -->|Không| P["Kiểm tra cài đặt, path, config, EE"]
    C -->|Có| D{"Nạp plugin và dependencies thành công?"}
    D -->|Không| V["Kiểm tra version, redirect, Python/SDK"]
    D -->|Có| E["Kiểm tra module args, host, quyền, mạng và trạng thái"]
```

**Nguyên tắc:** lỗi “không tìm thấy module” không nên được xử lý bằng cách sửa quyền SSH trên managed host; lỗi “thiếu Python package ở controller” không tự biến mất khi cài cùng package lên host từ xa.

## 2. Hiểu chính xác collection và FQCN

Collection là gói phân phối có thể chứa modules, roles, plugins, tài liệu và metadata. Tên collection có dạng **`namespace.collection`**; tên đầy đủ của module hoặc plugin trong collection thường là:

```text
namespace.collection.plugin_name
```

Ví dụ:

| Thành phần | FQCN | Ghi chú |
| --- | --- | --- |
| Module có sẵn trong Ansible | `ansible.builtin.copy` | Thuộc namespace `ansible.builtin` |
| Module thuộc collection cộng đồng | `community.general.ini_file` | Cần collection `community.general` phù hợp |
| Module của Cisco IOS | `cisco.ios.ios_command` | Cần `cisco.ios` và kết nối mạng phù hợp |
| Lookup plugin có sẵn | `ansible.builtin.file` | Sử dụng trong `lookup(...)` |
| Inventory plugin AWS | `amazon.aws.aws_ec2` | Dùng trong inventory source có `plugin:` |
| Role thuộc collection | `acme.platform.web` | Đây là tên role, không mặc định là tên module |

Tránh nhầm **`ansible.builtin`** với một collection bên ngoài cần cài riêng từ Galaxy. Các built-in plugins là thành phần đi cùng bản `ansible-core` được sử dụng; khả năng và phiên bản của chúng phụ thuộc bản `ansible-core`.

### 2.1. FQCN đúng không có nghĩa mọi nơi dùng cùng một cú pháp

Trong danh sách task:

```yaml
- name: Đặt thuộc tính file
  ansible.builtin.file:
    path: /tmp/example-app
    state: directory
    mode: "0755"
```

Đây là **module/action ở vị trí task**. Còn một lookup được gọi trong biểu thức:

```yaml
- name: Đọc thông tin từ biến môi trường của controller
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'BUILD_LABEL', default='lab') }}"
```

`ansible.builtin.env` là **lookup plugin**, không phải một module được gọi trực tiếp như `ansible.builtin.file`. Truy vấn tài liệu bằng đúng loại plugin để không nhầm lỗi “không tìm thấy” với “bạn đang hỏi sai loại”.

```bash
# Module
ansible-doc -t module ansible.builtin.file

# Lookup
ansible-doc -t lookup ansible.builtin.env

# Các plugin type được bản Ansible hiện tại hỗ trợ
ansible-doc --help
```

Một số plugin type hoặc tính năng của `ansible-doc` thay đổi theo bản Ansible; **bản đang chạy** là nguồn có thẩm quyền để xác nhận những lựa chọn được hỗ trợ.

### 2.2. Ngắn tên module khi nào có thể gây mơ hồ?

Một playbook có thể dùng tên ngắn như `copy` hoặc `ini_file`, nhưng việc xác định module theo tên ngắn còn phụ thuộc không gian tìm kiếm, collections được khai báo và các loại redirect liên quan.

```yaml
- name: Dễ đọc và rõ nguồn
  community.general.ini_file:
    path: /tmp/app.ini
    section: app
    option: enabled
    value: "true"
    mode: "0644"
```

So với:

```yaml
- name: Phụ thuộc vào ngữ cảnh phân giải tên
  ini_file:
    path: /tmp/app.ini
    section: app
    option: enabled
    value: "true"
```

Trong hai ví dụ, tên `ini_file` ở dạng ngắn chỉ hoạt động nếu ngữ cảnh phân giải của phiên Ansible dẫn đến plugin cần dùng. Với mã có thể tái sử dụng, **ưu tiên FQCN** để giảm mơ hồ và hỗ trợ review dependency.

Tuy nhiên, **FQCN không tự cài collection** và không chứng minh mã của collection đáng tin; nó chỉ định rõ plugin mà mã yêu cầu.

## 3. Bản đồ đường dẫn tìm kiếm

Collection được tổ chức theo cấu trúc quy ước:

```text
<collection-search-root>/
└── ansible_collections/
    └── community/
        └── general/
            ├── galaxy.yml
            ├── plugins/
            │   └── modules/
            │       └── ini_file.py
            └── ...
```

**Điểm dễ sai nhất:** `collections_path` hoặc `ANSIBLE_COLLECTIONS_PATH` cần trỏ đến **thư mục cha chứa `ansible_collections`**, không phải trực tiếp đến `ansible_collections/community/general` hay `plugins/modules`.

Ví dụ một dự án cài dependencies tại:

```text
project/
├── ansible.cfg
├── collections/
│   └── requirements.yml
└── .ansible/
    └── collections/
        └── ansible_collections/
            └── community/
                └── general/
```

Đường dẫn search root là:

```text
project/.ansible/collections
```

chứ không phải:

```text
project/.ansible/collections/ansible_collections/community/general
```

### 3.1. Nơi Ansible thường tìm collections

Các vị trí thường dùng gồm đường dẫn dành cho collection trong home của user chạy Ansible và các đường dẫn system-wide theo cấu hình. Ngoài ra có thể có collection được đóng gói theo project hoặc EE. **Không nên dựa vào một danh sách đường dẫn mặc định cố định**: giá trị có thể khác giữa các bản `ansible-core`, môi trường container và cấu hình của tổ chức.

Để xác định phiên đang chạy:

```bash
ansible --version
ansible-config dump --only-changed
ansible-config list
ansible-galaxy collection list
```

`ansible --version` cho biết bản Ansible, file cấu hình được dùng, module search path và các đường dẫn liên quan; không nên trích một dòng duy nhất rồi bỏ qua nguồn cấu hình.

`ansible-config dump --only-changed` hiển thị những cấu hình khác mặc định theo môi trường hiện tại; nếu không thấy đường dẫn bạn dự kiến, kiểm tra lại biến môi trường và file `ansible.cfg` đang được nạp. `ansible-config list` giúp xem tên setting được bản `ansible-core` hiện tại hỗ trợ.

### 3.2. `collections_path` và biến môi trường

Trong những bản `ansible-core` hiện đại, cấu hình collection search path thường xuất hiện với tên `collections_path` trong phần `[defaults]`, và biến môi trường tương ứng là `ANSIBLE_COLLECTIONS_PATH`. **Tên dạng số nhiều `ANSIBLE_COLLECTIONS_PATHS` đã xuất hiện ở các bản cũ và có thể bị deprecate/loại bỏ**; không sao chép cấu hình cũ mà không kiểm tra phiên bản.

Ví dụ `ansible.cfg` đặt tại thư mục gốc dự án:

```ini
[defaults]
collections_path = ./.ansible/collections
```

Khi chạy trong môi trường shell Unix, có thể chỉ định tạm thời:

```bash
ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections" \
  ansible-playbook -i inventory.ini site.yml --syntax-check
```

Không đặt hai giá trị cấu hình khác nhau rồi ngạc nhiên vì Ansible chọn một cái: biến môi trường có thể ghi đè file config tùy theo hệ thống ưu tiên cấu hình. Nếu cần nhiều root, dùng cú pháp phân tách danh sách đường dẫn theo nền tảng (`:` trên Unix, thường `;` trên Windows) và xác nhận bằng `ansible-config dump` của phiên bản cụ thể.

Đường dẫn tương đối trong cấu hình được Ansible xử lý theo ngữ cảnh file cấu hình và version; muốn tránh nhầm ở CI, có thể dùng đường dẫn tuyệt đối hoặc kiểm tra effective config trước khi chạy. **Đừng thiết lập `ANSIBLE_COLLECTIONS_PATH` thành đường dẫn của gói `community.general`**; nó là đường dẫn gốc để trình tìm kiếm đi vào `ansible_collections/<namespace>/<collection>`.

### 3.3. Tìm nhầm do chạy dưới user khác

Ví dụ developer cài collection trong thư mục home cá nhân, nhưng CI job chạy bằng user `runner` hoặc AWX dùng EE container khác. `ansible-galaxy collection list` trên laptop sẽ thấy collection, còn job thực thi không thấy gì.

Một số nguyên nhân:

- Cài collection vào `~/.ansible/collections` của **user A**, chạy Ansible bằng **user B**.
- Dùng `sudo ansible-playbook` trên controller khiến home/path và environment thay đổi. Không dùng `sudo` trên controller như cách sửa mặc định; với các task cần nâng quyền trên host, ưu tiên `become`.
- Cài collection bên ngoài container, còn job chạy trong container không mount thư mục đó.
- Tạo virtual environment Python mới nhưng vẫn gọi executable `ansible-playbook` từ bản cài đặt khác.
- Working directory thay đổi làm Ansible chọn một `ansible.cfg` khác.

Đừng chữa triệu chứng bằng cách `chmod -R 777` hoặc cài lại toàn bộ dependencies bằng quyền root. Cần biết **chính xác danh tính và filesystem của tiến trình đang chạy**.

## 4. Thứ tự kiểm tra khi gặp `couldn't resolve module/action`

Thông báo ví dụ:

```text
ERROR! couldn't resolve module/action 'community.general.ini_file'
```

Nó có thể do collection chưa cài, cài sai path, gõ tên sai, plugin bị thay đổi giữa các phiên bản hoặc ngữ cảnh chạy không đúng. Làm theo thứ tự dưới đây để thu hẹp nguyên nhân:

### Bước 1 — Xác định đúng phiên Ansible

```bash
ansible --version
ansible-playbook --version
ansible-galaxy --version
```

Ghi nhận:

- Version `ansible-core`/Ansible package.
- Executable và Python interpreter đang sử dụng.
- `config file` nào đang được đọc.
- Collection/module locations được hiển thị.
- Có đang chạy trong virtual environment, container hoặc runner không.

Nếu `ansible-playbook` thuộc một bản khác `ansible-galaxy` mà bạn vừa dùng để cài collection, việc cài đặt có thể đi sai môi trường. Gọi executable bằng đường dẫn hoặc sử dụng đúng virtual environment để hai thao tác nhất quán.

### Bước 2 — Xác minh tên collection/module

```bash
ansible-doc -t module community.general.ini_file
```

Nếu tài liệu hiển thị đúng module, bước **phân giải tên** ít nhất hoạt động trong môi trường bạn đang kiểm tra. Nếu không, tiếp tục kiểm tra collection và đường dẫn.

Để xác định `ini_file` là module, không phải role hoặc lookup, tra trang tài liệu module và chú ý tên FQCN; với module `ansible.builtin.copy` nên hỏi:

```bash
ansible-doc -t module ansible.builtin.copy
```

Nếu built-in hoạt động nhưng module community không, tập trung vào discovery/collection thay vì cài lại `ansible-core` ngay.

### Bước 3 — Collection có ở path hiện tại không?

```bash
ansible-galaxy collection list

# Giới hạn đến root mà dự án mong đợi
ansible-galaxy collection list -p ./.ansible/collections
```

Nếu không xuất hiện `community.general` trong root được yêu cầu, cần cài vào đúng root hoặc điều chỉnh search path. Nếu có, xác minh **version thực tế** và module mà version đó cung cấp. Một số plugins có thể bị đổi tên, redirect hoặc loại bỏ khi nâng cấp.

**Lưu ý:** `collection list -p` kiểm tra nội dung trong một root chỉ định; nó không chứng minh `ansible-playbook` đang dùng cùng search path. Cần đối chiếu với `ansible --version` và effective config.

### Bước 4 — Kiểm tra config đang có hiệu lực

```bash
ansible-config dump --only-changed
ansible-config list
```

Xem đường dẫn collection, plugin paths và file config được nạp. Nếu có `ANSIBLE_CONFIG`, giá trị này có thể chỉ định file config khác. Nếu đang chạy từ thư mục khác, Ansible có thể nạp config khác theo thứ tự tìm kiếm.

### Bước 5 — Kiểm tra khả năng phân tích playbook

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-tasks
```

`--syntax-check` có thể phát hiện lỗi tên module/role hoặc cú pháp mà không thực thi các thao tác cấu hình trên host. Tuy nhiên, nó vẫn cần **đúng môi trường và dependencies** cho những bước parse/load liên quan, không thay thế kiểm thử runtime. `--list-tasks` cho biết task tĩnh mà Ansible có thể liệt kê, không nhất thiết cho thấy mọi task chỉ được include động khi chạy.

### Bước 6 — Nếu tìm thấy module nhưng vẫn lỗi khi chạy

Khi `ansible-doc` thành công và `--syntax-check` qua được nhưng runtime thất bại, hãy xem lỗi **thực sự**:

- `No module named ...`: thiếu Python library tại nơi plugin/module chạy.
- `unsupported parameter`: module đã được nhận diện nhưng tên/tham số không tương thích version.
- `unreachable`: host/connection/auth/network, không phải search path module.
- `permission denied`: quyền filesystem hoặc quyền tài nguyên liên quan.
- Error về collection runtime metadata: có thể do version, redirect hoặc tính tương thích của collection/`ansible-core`.

Chẩn đoán tiếp theo phụ thuộc vào **lớp thực thi**, không mặc định là lỗi collection.

## 5. `ansible.cfg` được tìm như thế nào?

Việc cài collection đúng thư mục mà playbook vẫn không tìm thấy thường xuất phát từ file config không được nạp. Ansible có thứ tự tìm config nhất định, điển hình gồm:

1. File được chỉ định bởi biến môi trường `ANSIBLE_CONFIG`.
2. `ansible.cfg` trong current working directory nếu phù hợp với điều kiện bảo mật của Ansible.
3. File cấu hình ở home user.
4. File cấu hình hệ thống.

Chi tiết cần xác nhận với phiên bản Ansible hiện tại, vì Ansible có cơ chế **không tự nạp `ansible.cfg` từ current directory khi thư mục đó không an toàn theo chính sách của nó**. Không khắc phục bằng cách mở rộng quyền ghi thư mục; điều đó có thể cho người không tin cậy thay mã/plugin được nạp.

Ví dụ dự án:

```text
ansible-project/
├── ansible.cfg
├── inventory.ini
├── site.yml
├── collections/
│   └── requirements.yml
└── .ansible/
    └── collections/
```

Chạy từ thư mục gốc:

```bash
ansible --version
ansible-config dump --only-changed
```

Nếu `config file` trong kết quả **khác** `ansible-project/ansible.cfg`, cần tìm nguyên nhân thay vì sửa tiếp tệp mà Ansible không đọc.

### Không nhầm collection path với role/module paths

| Loại đường dẫn | Mục đích | Có thay thế collection path không? |
| --- | --- | --- |
| `collections_path` / `ANSIBLE_COLLECTIONS_PATH` | Tìm collections theo `namespace.collection` | **Có**, đây là nơi cần cho collections |
| `roles_path` / `ANSIBLE_ROLES_PATH` | Tìm standalone roles theo tên thường | **Không** thay collection search root |
| `library` / `ANSIBLE_LIBRARY` | Tìm module plugin rời theo quy ước legacy | **Không** phải nơi cài nguyên collection |
| `lookup_plugins`, `filter_plugins` và đường dẫn plugin tương ứng | Tìm plugin rời theo loại | **Không** thay bố cục collection chuẩn |
| `ANSIBLE_CONFIG` | Chọn file config Ansible | Không phải đường dẫn collection |
| `PYTHONPATH` | Tìm Python modules/packages | Không phải cấu trúc collection Galaxy |

Không cố sửa lỗi `community.general.ini_file` bằng cách đưa đường dẫn `.../community/general/plugins/modules` vào `ANSIBLE_ROLES_PATH` hoặc `PYTHONPATH`. Việc tìm collection và nạp các thư viện Python phụ thuộc là **hai cơ chế khác nhau**.

## 6. Cài collection đúng chỗ, đúng version

Một dự án tái lập được nên khai báo dependency trong `collections/requirements.yml`, thay vì mỗi người tự chạy câu lệnh cài bản mới nhất.

Ví dụ:

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

Phiên bản trên chỉ là **ví dụ về cách pin version**, không bảo đảm tương thích với mọi bản `ansible-core` hoặc mọi dự án. Khi làm thật, chọn phiên bản đã kiểm thử và được tổ chức cho phép, kiểm tra metadata hỗ trợ.

Trên shell Unix từ gốc dự án:

```bash
# Cài vào root riêng của dự án
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

# Kiểm tra root và phiên bản đã cài
ansible-galaxy collection list -p ./.ansible/collections

# Chỉ định Ansible dùng chính root này
ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections" \
  ansible-doc -t module community.general.ini_file
```

Lệnh cài bằng `-p` sẽ tạo bố cục bên dưới root mà `ansible-galaxy` quản lý; đừng tự copy file `ini_file.py` sang `library/` rồi gọi đó là đã cài collection. Nếu cần dùng nhiều root, cấu hình một cách rõ ràng và kiểm chứng bằng lệnh `ansible-doc` trong **cùng môi trường**.

### Cài được collection chưa chắc đã chạy được

Kết quả `ansible-galaxy collection list` cho biết tên và version xuất hiện trong bộ tìm kiếm hoặc root được chỉ định, nhưng không kiểm tra đủ mọi điều kiện:

- Plugin có thực sự tồn tại trong phiên bản collection đó không?
- `ansible-core` có đáp ứng phiên bản tối thiểu mà collection yêu cầu không?
- Python libraries/SDK bên trong EE hoặc trên managed node có đầy đủ không?
- Thiết bị, hệ điều hành, API và credentials có phù hợp không?
- Job có đang dùng đúng bản EE/project vừa được kiểm tra không?

Sau khi cài phải **xác nhận FQCN bằng `ansible-doc` và thử playbook nhỏ trong môi trường tương ứng**. Với production, pin cả `ansible-core` và EE để tránh sự thay đổi không chủ đích.

## 7. Role thường và role nằm trong collection là hai cách tìm khác nhau

Một lỗi thường gặp là:

```text
ERROR! the role 'baseline' was not found
```

Không nên kết luận rằng `community.general` bị thiếu. Role có thể nằm trong thư mục standalone hoặc một collection khác.

### 7.1. Standalone role

Ví dụ:

```text
project/
├── roles/
│   └── baseline/
│       └── tasks/main.yml
└── site.yml
```

Task:

```yaml
- name: Thiết lập cấu hình nền
  hosts: app
  roles:
    - baseline
```

Ansible tìm `baseline` theo cơ chế role search path phù hợp. Nếu role nằm ngoài vị trí mặc định, có thể cần `roles_path` hoặc cài role qua `ansible-galaxy role install`. Cần kiểm tra `ansible.cfg`, working directory và đường dẫn thực tế.

### 7.2. Role đóng gói trong collection

Ví dụ:

```text
collections-root/
└── ansible_collections/
    └── acme/
        └── platform/
            └── roles/
                └── baseline/
                    └── tasks/main.yml
```

Lời gọi nên dùng:

```yaml
- name: Cấu hình từ collection role
  hosts: app
  roles:
    - acme.platform.baseline
```

Muốn tìm role này, Ansible phải nhìn thấy collection `acme.platform` trong collection search root. **Không** dùng `ANSIBLE_ROLES_PATH` trỏ thẳng tới `acme/platform/roles` làm cách cài đặt chính của collection; cách đó tách role khỏi cấu trúc collection và có thể làm hỏng các tham chiếu FQCN hoặc phụ thuộc của nó.

### 7.3. `include_role` và module/action không hoán đổi

Đúng:

```yaml
- name: Gọi role trong collection
  ansible.builtin.include_role:
    name: acme.platform.baseline
```

Không đúng nếu `baseline` thực chất là role:

```yaml
# Sai ý nghĩa: chỉ hợp lệ nếu thật sự có module tên này
- name: Gọi nhầm role như module
  acme.platform.baseline:
    state: present
```

Khi kiểm tra lỗi, luôn hỏi: **đây là role, module, lookup, filter hay inventory plugin?** Mỗi loại có cú pháp gọi và cách phân giải khác nhau.

### 7.4. Tác dụng và giới hạn của khóa `collections:`

Ansible cho phép khai báo danh sách collection liên quan trong một số ngữ cảnh play, ví dụ:

```yaml
- name: Play có ngữ cảnh tìm tên ngắn
  hosts: app
  collections:
    - community.general
  tasks:
    - name: Module dùng short name theo ngữ cảnh
      ini_file:
        path: /tmp/app.ini
        section: app
        option: enabled
        value: "true"
```

Đây là cách chỉ định **thứ tự/ngữ cảnh tìm tên ngắn**, không tự tải `community.general` và không phải cơ chế tải tất cả plugin bất kỳ. Trong code có thể tái sử dụng hoặc review bảo mật, thường **ưu tiên viết FQCN trong task**; nếu collection thiếu, tên ngắn vẫn không giúp được.

Lưu ý `collections` keyword trong play không tự động áp dụng theo mọi cách gọi role/kiểu plugin hoặc mọi phiên bản Ansible. Nếu một role nằm trong collection và định nghĩa riêng ngữ cảnh collection, nên xem tài liệu và dùng FQCN ở những chỗ cần rõ ràng.

## 8. Khác biệt giữa không tìm được collection và thiếu Python dependency

Đây là một trong những nguồn nhầm lẫn thường xuyên nhất.

### Tình huống A: không tìm thấy tên module

```text
ERROR! couldn't resolve module/action 'amazon.aws.ec2_instance_info'
```

Cần kiểm tra collection `amazon.aws`, module có đúng FQCN không, cài ở đâu và path nào được nạp. **Chưa cần sửa boto3 trên managed host** nếu Ansible thậm chí không phân giải được tên module.

### Tình huống B: đã phân giải được module nhưng import SDK lỗi

```text
Failed to import the required Python library (boto3 or botocore) ...
```

Với module cloud, SDK thường cần ở **nơi Python thực thi module** (nhiều module cloud được chạy trên controller/EE khi `delegate_to: localhost`, nhưng không phải tất cả tự động làm như vậy). Cần xem thông báo lỗi và vị trí thực thi task để cài đúng dependency. Không suy luận rằng cài boto3 trên laptop sẽ sửa một job thực thi trong EE khác.

Với module Linux thực thi qua SSH, dependency có thể cần trên **managed host** và Python interpreter được chọn bởi Ansible trên host đó. Với lookup/filter/action plugin, dependency thường cần trên **controller/EE**.

| Thành phần | Thường hoạt động ở đâu? | Vấn đề thường gặp |
| --- | --- | --- |
| Lookup/filter plugin | Controller/Execution Environment | Thiếu thư viện Python trong EE |
| Action plugin | Controller/Execution Environment | Plugin search path, API `ansible-core`, dependency |
| Module Linux qua SSH | Managed host | Python/interpreter/library trên máy đích |
| Module cloud với `delegate_to: localhost` | Controller/Execution Environment | Cloud SDK, credentials, network egress trong EE |
| Network module/connection | Controller/EE trao đổi với thiết bị theo connection plugin | Driver/collections/network OS, thư viện liên quan |

### Python interpreter cũng là một phần môi trường

Ví dụ khi Python package đã được cài nhưng plugin vẫn báo thiếu:

```bash
# Kiểm tra Python hiện tại, nơi có thể khác Python của Ansible
python3 -c "import sys; print(sys.executable)"

# Kiểm tra dependency trong đúng môi trường đang chạy plugin
python3 -c "import jmespath; print(jmespath.__version__)"
```

Hai lệnh trên là ví dụ chẩn đoán **bên trong môi trường có vấn đề**. Việc kiểm tra từ một Python khác với Python của Ansible có thể cho kết luận sai. Không cài `pip` bừa vào system Python hoặc môi trường production đang chạy; nên cập nhật dependency manifest và rebuild EE/virtual environment sau khi xác minh nguyên nhân.

### Version compatibility và plugin redirect

Collections có metadata về yêu cầu `ansible-core`; một số plugin có đường dẫn redirect hoặc đã bị đổi tên trong quá trình phát triển. Một tên module từng được tài liệu cũ nhắc tới có thể không tồn tại trong version mới.

Khi đó:

1. Ghi nhận chính xác version `ansible-core` và collection đang dùng.
2. Xem tài liệu **đúng version collection**, không chỉ trang mới nhất.
3. Kiểm tra module/plugin có còn tồn tại, đổi tên hoặc redirect không.
4. Nâng/hạ dependency theo ma trận tương thích và kiểm thử trước khi đổi production.
5. Pin versions trong `requirements.yml` và EE, tránh phụ thuộc vào `latest`.

Không nên sửa lỗi không tương thích bằng cách tạo một module giả cùng tên hoặc copy một file Python ngoài cây collection để “cho Ansible thấy”, vì nó phá tính tái lập và có thể che lỗi plugin lâu dài.

## 9. AWX/Automation Controller: local đúng, job vẫn thất bại

Trong AWX/Automation Controller, Job Template có thể chạy playbook trong **Execution Environment container image**. Source code Project, inventory và credentials được đưa vào job theo cơ chế của Controller. Collections/SDK mà job cần phải có **trong EE hoặc đường dẫn mà job thực sự được cấu hình sử dụng**.

```mermaid
flowchart LR
    LAP["Laptop: đã cài community.general"] --> WORK["Playbook trong Git"]
    WORK --> PROJ["AWX Project"]
    PROJ --> JOB["Job Template"]
    EE["EE image: ansible-core + collections + SDK"] --> JOB
    JOB --> HOST["Managed hosts"]
```

Điểm quan trọng: collection có trên laptop **không được tự động sao chép** vào image của EE chỉ vì Project checkout cùng Git repository.

### Quy trình chẩn đoán job AWX

1. Xác minh **Job Template** đang chọn Project, revision, Inventory và **Execution Environment** nào.
2. Ghi lại version EE image/digest; đừng chỉ dựa vào tag `latest` có thể đã thay đổi.
3. Kiểm tra dependencies đã được đưa vào EE khi build, gồm `ansible-core`, collections và thư viện Python/SDK.
4. Xem Project Update có tải commit/branch mới không; nếu collection/requirements thay đổi nhưng EE không rebuild, job vẫn có thể thiếu code.
5. Kiểm tra collection path và effective config **bên trong job/EE**, không chỉ trên máy chủ cài AWX.
6. Thử `ansible-doc` hoặc một job chẩn đoán tối thiểu trong **cùng EE**, theo khả năng truy cập và chính sách của Controller.
7. Nếu là Inventory Source dùng plugin cloud, kiểm tra **EE dành cho source sync**, có thể khác EE chạy Job Template.
8. Ghi lại lỗi `couldn't resolve`, `No module named`, `unreachable` hoặc `unsupported parameters` để chọn lớp xử lý tiếp theo.

Không cài collection trực tiếp bằng `pip`/`ansible-galaxy` vào container đang chạy rồi coi như đã sửa bền vững. Thay đổi có thể mất khi EE được thay bằng container khác. **Sửa dependency manifest, build và phát hành EE mới**, cập nhật Job Template/Inventory Source một cách có kiểm soát.

### Hai EE có thể có trạng thái khác nhau

| Hoạt động | EE cần gì? | Lỗi mẫu |
| --- | --- | --- |
| Inventory Source đồng bộ EC2 | `amazon.aws` + SDK và credential cloud read-only | Sync báo không tìm được inventory plugin |
| Job Template cấu hình Linux | Modules của role và các collection phụ thuộc | Playbook báo không tìm được `community.general.ini_file` |
| Job Template cấu hình thiết bị mạng | `ansible.netcommon`, collection nền tảng, connection plugin | Không giải quyết được network module hoặc network OS |

Kết quả Project sync thành công **không chứng minh** cả Inventory Source EE và Job EE có đủ dependencies.

## 10. Lab: tái hiện và sửa lỗi collection path

Bài lab này chỉ viết một file INI trong thư mục làm việc riêng, không SSH, không dùng `become` và không chỉnh production. Nó phù hợp để thấy rõ đường dẫn tìm kiếm hơn là chỉ đọc định nghĩa.

### 10.1. Tạo cấu trúc

```text
collection-path-lab/
├── ansible.cfg
├── inventory.ini
├── site.yml
├── collections/
│   └── requirements.yml
└── .ansible/
    └── collections/          # Sinh sau bước install
```

**`inventory.ini`**

```ini
[lab]
localhost ansible_connection=local
```

**`ansible.cfg`**

```ini
[defaults]
inventory = ./inventory.ini
collections_path = ./.ansible/collections
```

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

**`site.yml`**

```yaml
---
- name: Thử gọi module từ community.general
  hosts: lab
  gather_facts: false

  vars:
    output_dir: "{{ playbook_dir }}/.diag-work"

  tasks:
    - name: Tạo thư mục kiểm tra
      ansible.builtin.file:
        path: "{{ output_dir }}"
        state: directory
        mode: "0700"

    - name: Ghi một giá trị INI bằng module ngoài ansible.builtin
      community.general.ini_file:
        path: "{{ output_dir }}/app.ini"
        section: app
        option: enabled
        value: "true"
        mode: "0600"

    - name: Xác minh file đã được tạo
      ansible.builtin.stat:
        path: "{{ output_dir }}/app.ini"
      register: ini_stat

    - name: Yêu cầu file đúng quyền
      ansible.builtin.assert:
        that:
          - ini_stat.stat.exists
          - ini_stat.stat.isreg
          - ini_stat.stat.mode == '0600'
```

Nếu phiên bản/module `ini_file` được dùng có hành vi khác, hãy kiểm tra tài liệu version đó. Đây là bài lab mô phỏng, không phải cam kết chạy được với mọi bản Ansible và OS.

### 10.2. Chẩn đoán trước và sau khi cài

Chạy từ thư mục `collection-path-lab`:

```bash
# Xác nhận phiên Ansible và file config
ansible --version
ansible-config dump --only-changed

# Kiểm tra module trước khi cài; có thể đã có từ môi trường khác
ansible-doc -t module community.general.ini_file

# Cài đúng root theo manifest
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

# Kiểm tra danh sách collection tại root này
ansible-galaxy collection list -p ./.ansible/collections

# Kiểm tra khả năng phân giải và parse trong cùng môi trường
ansible-doc -t module community.general.ini_file
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts

# Chỉ chạy trên localhost được định nghĩa trong lab
ansible-playbook -i inventory.ini site.yml
```

Kết quả mong đợi:

- Trước khi cài có thể báo không tìm được module nếu không có `community.general` từ nguồn khác.
- Sau khi cài đúng, `ansible-galaxy collection list -p` phải liệt kê collection.
- `ansible-doc` phải phân giải được module.
- `--syntax-check` và playbook phải đọc được task `community.general.ini_file`.
- File `.diag-work/app.ini` được tạo trong thư mục bài lab với mode `0600`.

**Lưu ý:** bạn chỉ biết đã tái hiện lỗi “thiếu collection” nếu môi trường ban đầu thực sự chưa có plugin đó. Nếu máy đã cài `community.general` ở một root khác, bước trước install có thể thành công. Muốn kiểm thử cô lập, dùng virtual environment/EE test riêng và kiểm tra search path hiệu lực, không cố xóa collections toàn cục trên máy dùng chung.

### 10.3. Bài tập lỗi đường dẫn

Để hiểu nguyên nhân, so sánh bằng lời hai cấu hình sau (không cần chạy trên production):

```text
ĐÚNG: collections_path = /workspace/lab/.ansible/collections
      /workspace/lab/.ansible/collections/ansible_collections/community/general/

SAI:  collections_path = /workspace/lab/.ansible/collections/ansible_collections/community/general
      (đã trỏ vào chính thư mục collection, không phải root)
```

Nếu bạn vô tình đặt đường dẫn sai trong `ansible.cfg`, `ansible-doc` có thể không tìm thấy module. Khôi phục path cha đúng, chạy lại `ansible-config dump --only-changed`, `ansible-doc` và `--syntax-check`.

**Không cần xóa hoặc cài lại collection** nếu file đã nằm đúng cây thư mục và chỉ có biến cấu hình đang sai.

## 11. Case study: bốn lỗi có vẻ giống nhau nhưng cách xử lý khác nhau

### Case 1 — Gõ nhầm FQCN

**Triệu chứng:**

```yaml
- name: Quản lý INI
  community.general.ini_fle:
    path: /tmp/demo.ini
    section: app
    option: enabled
    value: "true"
```

Ansible báo không giải quyết được `community.general.ini_fle`. Collection có thể đã được cài đúng.

**Chẩn đoán:** so sánh tên với tài liệu `ansible-doc -t module community.general.ini_file`. Tên module đúng là `ini_file`, không phải `ini_fle`.

**Khắc phục:** sửa FQCN. Không thay đổi search path hoặc cài thêm collection nếu đã xác nhận đây là lỗi gõ.

### Case 2 — Cài đúng collection nhưng sai root

**Triệu chứng:** `ansible-galaxy collection list -p /opt/ansible/collections` cho thấy collection, nhưng job không tìm thấy module.

**Chẩn đoán:** `ansible --version` và `ansible-config dump --only-changed` cho biết job đang tìm ở root khác; có thể là `~/.ansible/collections` của user CI hoặc một đường dẫn đã bị môi trường ghi đè.

**Khắc phục:** thiết lập collection search root để trỏ tới **thư mục cha của `ansible_collections`**, hoặc cài bằng manifest vào root mà job thực sự dùng. Không trỏ tới `plugins/modules`, không mở quyền toàn hệ thống.

### Case 3 — Laptop chạy được, AWX job không chạy được

**Triệu chứng:** `ansible-doc -t module community.general.ini_file` thành công trên laptop, nhưng AWX Job Template báo không tìm thấy module.

**Chẩn đoán:** laptop và EE không cùng môi trường. Xem digest EE, Job Template, dependencies cài trong EE, `ansible-core`/collection versions và cấu hình search path trong job.

**Khắc phục:** thêm dependency vào quá trình build EE, phát hành EE image đã kiểm thử, gán lại vào Job Template hoặc source phù hợp. Không sửa bằng cách cài collection vào laptop lần nữa.

### Case 4 — Plugin tìm được nhưng SDK thiếu

**Triệu chứng:** `ansible-doc` và `--syntax-check` thành công, runtime báo thiếu `boto3`/`jmespath` hoặc Python dependency khác.

**Chẩn đoán:** xác định plugin/module thật sự chạy trên controller hay managed node; tìm Python interpreter và environment nơi dependency cần được cài. Ví dụ một filter cần `jmespath` trong EE, một module remote có thể cần library trên host.

**Khắc phục:** pin và cài thư viện cần thiết vào **đúng môi trường** bằng manifest/rebuild, thay vì cài `pip` thử ở một host không liên quan.

## 12. Khi tên module có nhưng tham số không tương thích

Ví dụ một module được nạp thành công nhưng task báo:

```text
Unsupported parameters for (some.collection.module) module: ...
```

Đây không phải lỗi discovery cơ bản. Nó cho biết Ansible đã xác định được module/action đủ để kiểm tra tham số, nhưng task truyền tham số không hợp đồng module ở phiên bản đang dùng.

Hướng xử lý:

1. Ghi lại FQCN và version collection thực tế.
2. Đọc `ansible-doc -t module <FQCN>` tại đúng môi trường job.
3. Xem **options** được module hỗ trợ, kiểu dữ liệu, giá trị mặc định và behavior theo phiên bản.
4. So sánh playbook với tài liệu đúng version; một blog cũ có thể dùng tham số đã đổi tên.
5. Nếu dùng short name trước đó, chuyển sang FQCN để tránh vô tình phân giải sang module cùng tên ở collection khác.
6. Kiểm tra bằng `--syntax-check`, rồi test an toàn trên host/fixture được phép.

**Không sửa bằng cách bỏ qua lỗi tham số** hoặc cố truyền mọi giá trị trong `extra_vars` khi module không nhận chúng. Nếu cần hành vi khác, hãy dùng module đúng hoặc cập nhật playbook có kiểm thử.

## 13. Các lỗi đặc thù với lookup, filter và inventory plugin

### 13.1. Lookup/filter plugin không nằm ở plugin type `module`

Ví dụ lookup:

```yaml
- name: Đọc file trên controller
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', playbook_dir ~ '/data.txt') }}"
```

Để kiểm tra:

```bash
ansible-doc -t lookup ansible.builtin.file
```

Truy vấn module `ansible.builtin.file` bằng `-t module` sẽ trả về tài liệu **module file**, một thành phần khác trùng phần tên cuối; điều đó không chứng minh lookup đang được dùng có vấn đề hay không.

Với filter từ collection, hãy kiểm tra plugin type `filter` nếu bản `ansible-doc` hiện tại hỗ trợ và xác định các Python dependencies của filter.

### 13.2. Inventory plugin không được gọi như module

File inventory động có thể dùng:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
```

Đây là **inventory source**, không phải một task chạy `amazon.aws.aws_ec2:`. Chẩn đoán bằng:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-inventory -i inventory.aws_ec2.yml --graph
```

Tên file trong lệnh là ví dụ; khi thực hành, nó phải tồn tại và đúng tên/định dạng mà inventory plugin AWS chấp nhận. Cần cài collection `amazon.aws`, SDK phù hợp, quyền cloud read-only và network access. `ansible-inventory` lỗi có thể xuất phát từ credentials/API hoặc tên file/source config, không nhất thiết từ thiếu collection.

### 13.3. Filter cần thư viện Python bên ngoài

Một số filter có thể yêu cầu thư viện như `jmespath` trong Python của controller/EE. Đừng nhầm filter này với module remote. Khi nhận lỗi import, tìm dependency chính xác trong tài liệu plugin và kiểm tra trong **môi trường thực thi filter**.

Tương tự, một plugin cung cấp bởi `ansible.builtin` không tự bảo đảm tất cả thư viện Python ngoài `ansible-core` đã có sẵn nếu plugin yêu cầu phụ thuộc riêng.

## 14. Chẩn đoán có phương pháp: ghi lại bằng chứng tối thiểu

Khi gửi một bug report cho nhóm platform hoặc maintainer, tránh chỉ gửi ảnh một dòng `couldn't resolve`. Ghi lại những thông tin giúp tái hiện:

| Thông tin | Ví dụ hoặc cách lấy |
| --- | --- |
| Job/environment | Laptop, CI runner, AWX EE name/digest |
| `ansible-core` version | `ansible --version` |
| Config đang được nạp | Dòng `config file` từ `ansible --version` |
| Collections paths | `ansible-config dump --only-changed` và config liên quan |
| Collection/version thực tế | `ansible-galaxy collection list` |
| Plugin FQCN và loại | `community.general.ini_file` / module |
| Tài liệu có giải được không | `ansible-doc -t module community.general.ini_file` |
| Bước thất bại | parse/syntax, collection discovery, import, thực thi remote |
| Đường dẫn nguồn | Project root, `collections/requirements.yml`, CWD của job |
| Kết quả thử tối thiểu | `--syntax-check` của playbook nhỏ |

Không gửi **Vault password, private SSH key, cloud token, nguyên file state hoặc inventory nhạy cảm** chỉ để chẩn đoán. Có thể thay hostname/IP bằng dữ liệu giả, ẩn token và chỉ chia sẻ cấu trúc đường dẫn cần thiết.

### Bộ lệnh chẩn đoán ngắn

```bash
# Chạy trong CHÍNH môi trường gặp lỗi
ansible --version
ansible-config dump --only-changed
ansible-galaxy collection list

# Thay đúng FQCN và plugin type
ansible-doc -t module community.general.ini_file

# Chạy với project/inventory đã xác định
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Trong CI/EE, các lệnh nên được thực thi bằng một **job chẩn đoán không làm thay đổi production**. Một số tổ chức không cho shell trực tiếp vào EE; khi đó dùng thông tin build EE, manifest, logs hoặc workflow chẩn đoán được cấp phép, không cố phá cơ chế cô lập.

## 15. Quy trình ra quyết định nhanh

```mermaid
flowchart TD
    A["Lỗi plugin / collection / role"] --> B["Ghi FQCN, plugin type, ansible --version"]
    B --> C{"ansible-doc nhận diện plugin?"}
    C -->|Không| D["Kiểm tra tên + plugin type"]
    D --> E{"Collection/role có trên đường tìm kiếm?"}
    E -->|Không| F["Cài đúng dependency và sửa path"]
    E -->|Có| G["Kiểm tra config, redirect và version"]
    C -->|Có| H{"Lỗi lúc runtime/import?"}
    H -->|Có| I["Kiểm tra SDK/Python/EE và nơi thực thi"]
    H -->|Không| J["Kiểm tra args, inventory, kết nối và quyền"]
    F --> K["Chạy lại ansible-doc + syntax-check"]
    G --> K
    I --> K
    J --> K
```

Không phải mọi lỗi đều cần sửa bằng cách nâng version. Quy trình dựa vào **bằng chứng** giúp giới hạn thay đổi tới thành phần thật sự hỏng, tránh biến một lỗi đường dẫn thành nâng cấp cả controller và làm ảnh hưởng những playbook khác.

## 16. Những anti-pattern cần tránh

| Thói quen | Vì sao nguy hiểm hoặc không hiệu quả? | Cách làm đúng |
| --- | --- | --- |
| Cứ lỗi là `ansible-galaxy collection install ...` mới nhất | Có thể tạo version khác và lặp lại ở CI | Pin dependency, xác định lỗi trước |
| Cài collection bằng user khác rồi chạy qua CI | Job không thấy home/path đó | Cài trong root/EE được job dùng |
| Trỏ `ANSIBLE_COLLECTIONS_PATH` vào `plugins/modules` | Sai cấu trúc collection | Trỏ tới cha của `ansible_collections` |
| Đổi `ANSIBLE_ROLES_PATH` để sửa lỗi module collection | Hai cơ chế tìm kiếm khác nhau | Dùng collections path cho FQCN |
| Coi `ansible-galaxy collection list` là test cuối | Plugin có thể thiếu hoặc không tương thích | Kết hợp `ansible-doc`, syntax, runtime test |
| Tưởng `collections:` tự cài dependencies | Đây chỉ là ngữ cảnh tên | Cài/bundle collection qua manifest |
| Cài SDK lên managed host khi lỗi lookup trong EE | Sai nơi Python chạy | Kiểm tra plugin execution context |
| Sửa dependencies trong container AWX đang chạy | Thay đổi không bền vững, job khác vẫn lỗi | Rebuild và pin EE image |
| Gọi role như module | Sai loại đối tượng | Dùng `roles:` hoặc `include_role` |
| Chạy bằng tên ngắn mơ hồ | Có thể phân giải sai module | Dùng FQCN |
| Thay `ansible.cfg` nhưng không kiểm tra file đang nạp | Cấu hình có thể bị bỏ qua | Xem `config file` và effective config |
| Mở quyền root/777 để “thử chạy” | Tăng rủi ro bảo mật, không chữa root cause | Sửa path/owner/dependencies chính xác |
| Chỉ chạy syntax check rồi khẳng định mọi thứ ổn | Không kiểm tra import/SDK/runtime/target | Thêm test phù hợp trong môi trường thật |
| In toàn bộ `env` hoặc config chứa token | Có thể lộ secrets vào CI logs | Chỉ ghi chứng cứ không nhạy cảm |

## 17. Bài tập tình huống

**Tình huống 1.** `ansible-doc -t module ansible.builtin.copy` thành công, nhưng `community.general.ini_file` không được nhận diện. Bước tiếp theo nên kiểm tra gì?

> **Gợi ý:** Ghi version Ansible, xem `community.general` đã được cài ở đâu với `ansible-galaxy collection list`, rồi so sánh root đó với `collections_path` trong effective config. Không mặc định lỗi SSH hoặc Python trên managed host.

**Tình huống 2.** Collection nằm ở `/workspace/.ansible/collections/ansible_collections/community/general`. Bạn phải đặt `ANSIBLE_COLLECTIONS_PATH` thành gì?

> **Gợi ý:** `/workspace/.ansible/collections` — thư mục cha chứa `ansible_collections`, không phải thư mục collection `general`.

**Tình huống 3.** Một role standalone `roles/baseline` bị lỗi “role not found”, nhưng nhóm lại thay `ANSIBLE_COLLECTIONS_PATH`. Vì sao cách này có thể sai?

> **Gợi ý:** Standalone role sử dụng role search path. Cần kiểm tra `roles_path`/project layout/working directory. Collection search root dùng cho role được đóng gói dưới `ansible_collections/<namespace>/<collection>/roles`.

**Tình huống 4.** Một playbook dùng `lookup('ansible.builtin.file', path)` nhưng người viết chạy `ansible-doc -t module ansible.builtin.file` để chẩn đoán. Tại sao kết quả không đủ?

> **Gợi ý:** Module `file` và lookup `file` là hai plugin khác nhau. Cần dùng `ansible-doc -t lookup ansible.builtin.file`.

**Tình huống 5.** Developer có `community.general` trên laptop và đã commit `requirements.yml`, nhưng AWX báo không tìm thấy module. Cần kiểm tra gì?

> **Gợi ý:** Job chạy trong EE nào, EE có bundle collection đó hay không, version `ansible-core`, Project update và search path của job. Commit requirements không tự bảo đảm EE đã được build với dependency.

**Tình huống 6.** `ansible-doc` tìm được module cloud nhưng runtime báo thiếu boto3. Đây còn là lỗi phân giải FQCN không?

> **Gợi ý:** Không nhất thiết. Đây là lỗi dependency trong môi trường thực thi module. Xác định nó chạy ở controller/EE hay managed host và cài SDK đúng nơi theo manifest.

**Tình huống 7.** Team đã cài collection vào root đúng, nhưng `ansible --version` báo `config file` khác dự kiến. Bạn nên làm gì?

> **Gợi ý:** Kiểm tra `ANSIBLE_CONFIG`, working directory, thứ tự tìm config và các setting hiệu lực; đừng tiếp tục sửa một `ansible.cfg` không được nạp.

**Tình huống 8.** Một task dùng `community.general.ini_file` báo `unsupported parameter` sau khi nâng collection. Sửa cách nào?

> **Gợi ý:** Xác minh version, đọc `ansible-doc` của module trong chính môi trường job và sửa tham số theo API mới hoặc pin lại version đã được kiểm thử. Không coi đây là lỗi path nếu module đã được phân giải.

**Tình huống 9.** Project AWX dùng inventory plugin AWS; Job Template EE có `amazon.aws`, nhưng source sync vẫn báo không tìm thấy plugin. Vì sao?

> **Gợi ý:** Inventory Source có thể dùng EE khác Job Template. Kiểm tra EE cho source sync, plugin, SDK và quyền cloud tương ứng.

**Tình huống 10.** Một đồng nghiệp muốn `chmod -R 777 ~/.ansible` để sửa lỗi permission khi cài collection. Bạn phản hồi thế nào?

> **Gợi ý:** Không mở quyền rộng như vậy. Xác định user thực thi, owner và root cài đặt mong muốn, sửa quyền tối thiểu hoặc cài vào workspace/EE phù hợp rồi kiểm tra lại.

## 18. Checklist trước khi kết luận lỗi đã được sửa

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| FQCN | Đúng namespace, collection, tên plugin và plugin type |
| Cài đặt | Collection/role có mặt ở đúng root/job |
| Version | `ansible-core`, collection và SDK tương thích |
| Cấu hình | `ansible.cfg` thực sự được nạp; effective path đúng |
| Directory layout | Root chứa `ansible_collections`, không trỏ thẳng package |
| CLI/CI/EE | Mọi môi trường cần chạy đều có cùng dependency contract |
| `ansible-doc` | Phân giải được plugin trong môi trường đích |
| `--syntax-check` | Parse playbook/role không còn lỗi resolution |
| Runtime test | Task phù hợp chạy đạt trên test host, không chỉ parse |
| Role/module API | Tham số và cách gọi đúng loại và phiên bản |
| Bảo mật | Không mở rộng quyền không cần thiết, không lộ credentials |
| Tái lập | Manifest và EE/build pipeline lưu đủ thông tin cần thiết |

## 19. Ghi nhớ

1. **Bắt đầu bằng tên plugin và môi trường đang chạy.** FQCN sai, collection thiếu và import SDK lỗi là ba nguyên nhân khác nhau.
2. **Collection search root là thư mục cha của `ansible_collections`.** Đây là nguyên nhân rất phổ biến khi cài bằng `-p` hoặc copy dependencies giữa môi trường.
3. **`ansible.cfg` chỉ có tác dụng khi thật sự được nạp.** Dùng `ansible --version` và `ansible-config dump --only-changed` để xác minh.
4. **FQCN làm rõ nguồn plugin, nhưng không cài hoặc kiểm duyệt collection.** Dùng manifest và pin version cho môi trường tái lập được.
5. **Role và module dùng hai cách gọi khác nhau.** Đừng sửa lỗi role bằng module path, hoặc gọi collection role như một action plugin.
6. **Phân biệt controller/EE với managed node.** Cài Python dependencies ở nơi code thực thi, không phải nơi thuận tiện nhất để chạy `pip`.
7. **AWX/Controller chạy theo EE và Job Template của nó.** Điều chạy được trên laptop không tự bảo đảm chạy được trong image.
8. **Chẩn đoán bằng bằng chứng, không bằng cài đặt thử ngẫu nhiên.** `ansible-doc` → collection paths → config → version/SDK → syntax/runtime test là chuỗi kiểm tra thực tế.

Tài liệu tham khảo: [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html), [Ansible — Installing collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_installing.html), [Ansible Galaxy collection CLI](https://docs.ansible.com/ansible/latest/cli/ansible-galaxy.html), [Ansible — Configuration settings](https://docs.ansible.com/ansible/latest/reference_appendices/config.html), [Ansible — ansible-doc](https://docs.ansible.com/ansible/latest/cli/ansible-doc.html), [Ansible — Configuring Ansible](https://docs.ansible.com/ansible/latest/installation_guide/intro_configuration.html), [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).
