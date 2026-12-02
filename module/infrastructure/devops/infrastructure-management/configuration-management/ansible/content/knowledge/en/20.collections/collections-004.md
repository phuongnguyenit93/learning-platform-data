# Cài đặt role và collection qua ansible-galaxy

Khi tự động hóa cấu hình hạ tầng bằng Ansible, ta thường sử dụng lại nội dung đã có: **role** để đóng gói một trách nhiệm cấu hình và **collection** để phân phối các module, plugin, role và playbook theo một namespace. Công cụ dòng lệnh `ansible-galaxy` giúp tải, quản lý phiên bản và kiểm tra các thành phần này.

Bài học thuộc chương **Collections**, tập trung vào việc **cài đặt role và collection qua `ansible-galaxy`**, sau đó dùng chúng trong playbook triển khai nhiều máy nhất quán. Đầu ra thực hành là một dự án có `requirements.yml`, đường dẫn cài đặt rõ ràng, cách xác nhận nội dung đã cài và quy trình giảm rủi ro trước khi chạy lên máy thật.

> **Phân biệt thao tác:** `ansible-galaxy install` tải nội dung Ansible về **máy điều khiển**; nó **không chạy playbook** và không tự cấu hình máy đích. Muốn cấu hình host, ta vẫn dùng `ansible-playbook` cùng inventory, kết nối SSH và quyền cần thiết.

## 1. Role và collection khác nhau thế nào?

| Tiêu chí | Role độc lập | Collection |
| --- | --- | --- |
| Mục đích | Tổ chức các tác vụ, biến, template và handler cho một trách nhiệm cấu hình. | Phân phối nhiều loại nội dung Ansible dưới một namespace. |
| Tên điển hình | `geerlingguy.apache` trên Galaxy, hoặc `nginx_static_site` trong dự án. | `community.general`, `ansible.posix`. |
| Lệnh cài | `ansible-galaxy role install` | `ansible-galaxy collection install` |
| Đường dẫn mặc định thường gặp | `~/.ansible/roles/` | `~/.ansible/collections/ansible_collections/` |
| Cách tham chiếu trong playbook | `roles: [geerlingguy.apache]` | FQCN như `community.general.timezone` hoặc `namespace.collection.role_name` với role nằm trong collection. |

**Role nằm trong collection** khác với **role độc lập tải bằng lệnh `role install`**. Khi cài một collection, các role thuộc collection đó (nếu có) cũng nằm trong gói collection; không cần cài riêng bằng `role install`. Cấu trúc điển hình:

```text
# Role độc lập
~/.ansible/roles/geerlingguy.apache/

# Collection chứa module, plugin, role...
~/.ansible/collections/ansible_collections/community/general/
```

FQCN (*fully qualified collection name*) có ba thành phần khi gọi module: `namespace.collection.module`. Chẳng hạn `community.general.timezone`. Một role thuộc collection thường được gọi bằng `namespace.collection.role_name`. Dùng FQCN giúp tránh nhầm tên khi nhiều collection có module hoặc role trùng tên.

## 2. Kiểm tra môi trường trước khi cài

`ansible-galaxy` được cung cấp cùng Ansible. Chạy trên **control node** (máy điều khiển Ansible):

```bash
ansible --version
ansible-galaxy --version
ansible-galaxy role install --help
ansible-galaxy collection install --help
```

Trước khi lấy nội dung từ Galaxy hoặc nguồn bên ngoài, cần xác định:

1. **Nguồn cung cấp:** Ansible Galaxy công khai (`https://galaxy.ansible.com`) hay máy chủ Galaxy/Automation Hub nội bộ.
2. **Tên và phiên bản:** kiểm tra phiên bản phát hành, thời điểm cập nhật, license và ghi chú tương thích với phiên bản `ansible-core` đang dùng.
3. **Đường dẫn cài đặt:** chia sẻ trên tài khoản người dùng hay giữ bản phụ thuộc ngay trong repository dự án.
4. **Điều kiện chạy:** role/collection có thể cần quyền `become`, các gói hệ điều hành hoặc thư viện Python bổ sung trên control node hay managed node. Cài bằng Galaxy chưa bảo đảm các phụ thuộc ngoài Ansible đã có sẵn.

**Không mặc định tin tưởng mọi package công khai.** Với hạ tầng thật, nên chọn nguồn đã được kiểm tra, cố định phiên bản, rà soát role/tasks và thử nghiệm trên staging trước khi cho phép quyền cao.

## 3. Cài một role từ Ansible Galaxy

Cú pháp:

```bash
ansible-galaxy role install <namespace.role_name>
```

Ví dụ dùng role Apache được minh họa trong tài liệu Ansible:

```bash
# Cài phiên bản mới nhất được Galaxy cung cấp tại thời điểm chạy
ansible-galaxy role install geerlingguy.apache

# Cài một phiên bản cụ thể (ví dụ phiên bản trong tài liệu chính thức)
ansible-galaxy role install geerlingguy.apache,3.2.0

# Liệt kê các role mà Ansible tìm thấy
ansible-galaxy role list
```

Phần sau dấu phẩy ở lệnh thứ hai là **phiên bản role**; với role cài từ Galaxy, đây thường là release tag đã được công bố. Role không hỗ trợ biểu thức khoảng phiên bản kiểu `>=1.0.0,<2.0.0` như collection.

Có thể cài role ngay trong dự án:

```bash
mkdir -p roles
ansible-galaxy role install geerlingguy.apache,3.2.0 --roles-path ./roles
ansible-galaxy role list --roles-path ./roles
```

Tùy hệ điều hành và cấu hình, Ansible mặc định tìm role trong những thư mục như `~/.ansible/roles`, `/usr/share/ansible/roles`, `/etc/ansible/roles`. Tùy chọn `--roles-path` (viết ngắn `-p`) giúp người vận hành kiểm soát nơi cài. Playbook phải sử dụng cùng đường dẫn tìm role, thông qua thư mục `roles/` bên cạnh playbook, `roles_path` trong `ansible.cfg` hoặc cấu hình tương đương.

### Role lấy từ Git

Với role chưa phát hành trên Galaxy, có thể chỉ nguồn Git:

```bash
ansible-galaxy role install \
  git+https://github.com/geerlingguy/ansible-role-apache.git,3.2.0 \
  --roles-path ./roles
```

Ở nguồn SCM, phần phiên bản có thể là tag, nhánh hoặc commit hợp lệ. Dùng **commit cố định** khi cần tái lập chính xác; dùng nhánh di động như `main` có thể lấy mã khác nhau giữa các lần chạy. Với kho riêng, ưu tiên xác thực SSH hoặc cơ chế quản lý credential thích hợp; không đưa token hoặc mật khẩu vào URL lưu trong Git hay lịch sử shell.

## 4. Cài một collection từ Galaxy

Cú pháp:

```bash
ansible-galaxy collection install <namespace.collection>
```

Ví dụ:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection list
ansible-doc community.general.timezone
```

`collection list` hiển thị nội dung và phiên bản cài tại các đường dẫn Ansible nhận diện. `ansible-doc` giúp xác nhận module dự kiến có sẵn và xem tham số của nó.

**Chỉ định phiên bản collection** có cú pháp khác role: thêm dấu hai chấm và biểu thức phiên bản.

```bash
# Phiên bản cụ thể; ví dụ, chỉ dùng khi phù hợp ansible-core hiện tại
ansible-galaxy collection install 'community.general:==10.0.0'

# Khoảng phiên bản; dùng dấu nháy để shell không diễn giải < hoặc >
ansible-galaxy collection install 'community.general:>=10.0.0,<11.0.0'

# Cài vào thư mục của dự án
mkdir -p collections
ansible-galaxy collection install 'community.general:==10.0.0' -p ./collections
ansible-galaxy collection list -p ./collections
```

Với `-p ./collections`, cấu trúc kết quả là `./collections/ansible_collections/community/general/`. Ansible thêm tầng `ansible_collections` tự động nếu đường dẫn đích chưa kết thúc ở tầng đó.

**Chọn phiên bản tương thích.** Số `10.0.0` ở đây là phiên bản minh họa cách khóa phụ thuộc, không phải phiên bản được khuyến nghị cho mọi dự án. Hãy kiểm tra ghi chú `requires_ansible` của collection và bộ Ansible đang triển khai. Phiên bản collection cài thủ công **không tự cập nhật** khi nâng cấp `ansible` hoặc `ansible-core`.

Để nâng cấp collection sau khi đã đánh giá ảnh hưởng:

```bash
ansible-galaxy collection install community.general --upgrade
```

Không dùng `--upgrade` tùy tiện trong pipeline production vì phiên bản mới có thể thay đổi API hoặc yêu cầu Ansible. Với môi trường được kiểm soát, ưu tiên sửa phiên bản trong `requirements.yml`, đánh giá thay đổi, rồi cài lại theo file.

## 5. Quản lý phụ thuộc bằng requirements.yml

Cài thủ công từng lệnh dễ khiến máy phát triển, CI và staging sử dụng các phiên bản khác nhau. `requirements.yml` là bản kê khai phụ thuộc có thể đưa vào quản lý phiên bản. Một file có thể khai báo **cả roles và collections**.

Tạo `requirements.yml` ở gốc dự án:

```yaml
---
roles:
  - name: geerlingguy.apache
    version: "3.2.0"

collections:
  - name: community.general
    version: "10.0.0"
```

Đây là các phiên bản ví dụ; khi dùng trong dự án thực tế, xác nhận chúng có sẵn và tương thích với `ansible-core`, hệ điều hành và các module dự kiến.

Nếu dùng **đường dẫn cài mặc định**, có thể cài cả hai nhóm:

```bash
ansible-galaxy install -r requirements.yml
```

Nếu muốn **đặt role và collection vào hai thư mục riêng trong dự án**, hãy chạy hai lệnh rõ ràng:

```bash
mkdir -p roles collections

ansible-galaxy role install \
  -r requirements.yml \
  --roles-path ./roles

ansible-galaxy collection install \
  -r requirements.yml \
  --collections-path ./collections
```

Mỗi lệnh chỉ xử lý **một loại nội dung**:

- `ansible-galaxy role install -r ...` đọc phần `roles`.
- `ansible-galaxy collection install -r ...` đọc phần `collections`.
- `ansible-galaxy install -r ...` có thể xử lý **cả hai** nếu dùng đường dẫn mặc định.

**Chú ý:** Tài liệu chính thức cảnh báo rằng khi cài đồng thời role và collection từ một `requirements.yml` nhưng kèm đường dẫn cài tùy chỉnh, phần collection có thể bị bỏ qua. Vì vậy, với dự án cần hai đường dẫn riêng, hãy sử dụng **hai lệnh chuyên biệt** ở trên, không dựa vào một lệnh cài kết hợp.

### Khác biệt về version trong requirements.yml

| Yếu tố | Role | Collection |
| --- | --- | --- |
| Tên ví dụ | `geerlingguy.apache` | `community.general` |
| Khóa trong file | `roles` | `collections` |
| Khóa phiên bản | `version: "3.2.0"` | `version: "10.0.0"` |
| Khoảng phiên bản | Không hỗ trợ khoảng phiên bản. | Hỗ trợ biểu thức như `">=10.0.0,<11.0.0"`. |
| Nguồn | Galaxy hoặc Git/SCM, có thể dùng `src`. | Galaxy, artifact, thư mục nguồn, Git, tùy `name`/`type`/`source`. |

Trong môi trường cần tính tái lập, **khóa phiên bản chính xác**, lưu file yêu cầu trong Git và nâng cấp qua quy trình kiểm thử. Hạn chế dùng `version: "*"` hoặc để trống phiên bản nếu mục tiêu là cấu hình hạ tầng nhất quán qua thời gian.

### Dự án ví dụ

```text
ansible-project/
├── ansible.cfg
├── inventory.ini
├── requirements.yml
├── site.yml
├── roles/
│   └── geerlingguy.apache/
└── collections/
    └── ansible_collections/
        └── community/
            └── general/
```

**`ansible.cfg`** tại gốc dự án:

```ini
[defaults]
roles_path = ./roles
collections_path = ./collections
inventory = ./inventory.ini
```

Lệnh `--roles-path ./roles` và `--collections-path ./collections` điều khiển quá trình **cài đặt**; `roles_path` và `collections_path` trong `ansible.cfg` điều khiển nơi **Ansible tìm nội dung khi chạy**. Hai phía phải tương ứng. Các đường dẫn tương đối của cấu hình Ansible được diễn giải theo vị trí file cấu hình, giúp repository dễ chuyển sang máy khác.

Trên một số cấu trúc dự án, Ansible có thể tự nhận diện `roles/` và `collections/ansible_collections/` cạnh playbook; khai báo tường minh trong cấu hình giúp nhóm phát triển ít phụ thuộc vào vị trí chạy lệnh. Kiểm tra file cấu hình đang được nạp bằng `ansible --version` và kết quả cấu hình hiệu lực bằng `ansible-config dump --only-changed`.

## 6. Sử dụng sau khi cài đặt

Giả sử inventory có nhóm `web` gồm các máy Linux thử nghiệm mà bạn quản trị, có Python và quyền tăng đặc quyền phù hợp:

**`inventory.ini`**

```ini
[web]
web01.example.net ansible_user=deploy
web02.example.net ansible_user=deploy
```

**`site.yml`**

```yaml
---
- name: Cấu hình máy web và múi giờ
  hosts: web
  become: true

  roles:
    - geerlingguy.apache

  tasks:
    - name: Đặt múi giờ cho máy Linux
      community.general.timezone:
        name: Asia/Ho_Chi_Minh
```

`roles:` tải role độc lập `geerlingguy.apache` đã cài. `community.general.timezone` là module thuộc collection `community.general`, được gọi bằng **FQCN**, nên tên module không phụ thuộc vào giá trị `collections:` của playbook. Tác vụ timezone đòi quyền phù hợp và công cụ hệ thống tùy bản phân phối Linux; hãy xem `ansible-doc community.general.timezone` để kiểm tra điều kiện trước khi chạy.

**Nếu cần gọi role nằm bên trong collection**, tên có dạng ba thành phần:

```yaml
---
- name: Ví dụ cú pháp role nằm trong collection
  hosts: all
  tasks:
    - name: Nạp role thuộc collection của tổ chức
      ansible.builtin.import_role:
        name: my_namespace.my_collection.my_role
```

Đoạn thứ hai chỉ minh họa cú pháp. `my_namespace.my_collection.my_role` là **tên giả định**, không phải role đã được cài ở ví dụ này. Khi thực hành, hãy thay bằng một role thật tồn tại trong collection mà bạn đã lựa chọn.

## 7. Kiểm tra kết quả trước khi chạy nhiều máy

Thực hiện từ thư mục dự án:

```bash
# Xác nhận hai nhóm phụ thuộc đã cài tại nơi mong đợi
ansible-galaxy role list -p ./roles
ansible-galaxy collection list -p ./collections

# Xem tài liệu module từ collection đã cài
ansible-doc community.general.timezone

# Đảm bảo Ansible đọc đúng cấu hình và inventory
ansible --version
ansible-inventory -i inventory.ini --graph

# Kiểm tra cú pháp playbook và tên role/module
ansible-playbook site.yml --syntax-check

# Giới hạn máy và dự báo thay đổi
ansible-playbook site.yml --list-hosts
ansible-playbook site.yml --check --diff --limit web01.example.net

# Chạy trên một host kiểm thử sau khi rà soát
ansible-playbook site.yml --limit web01.example.net

# Sau đó mới triển khai theo nhóm host phù hợp
ansible-playbook site.yml --limit web
```

`--check --diff` dự báo thay đổi đối với các module hỗ trợ; một số tác vụ hoặc ứng xử động của role có thể không mô phỏng đầy đủ. `--syntax-check` không bảo đảm khả năng kết nối SSH, quyền `sudo`, cài dependency hệ thống hoặc kết quả thành công trên host thật. Chạy thử ít nhất một máy và đọc kết quả trước khi mở rộng phạm vi.

Ansible có lệnh kiểm chứng collection:

```bash
ansible-galaxy collection verify community.general
```

Lệnh này so sánh nội dung collection đã cài với bản trên máy chủ Galaxy được cấu hình, với điều kiện collection ở đường dẫn có thể tìm thấy và còn tồn tại trên nguồn. Đây là **kiểm tra tính toàn vẹn nội dung**, không thay thế kiểm tra lỗ hổng hay tương thích runtime; lệnh cũng **không kiểm tra các dependency** của collection. Nếu dùng đường dẫn cài tùy chỉnh, cần cấu hình `collections_path` để Ansible tìm thấy đúng bản đã cài.

## 8. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `the role '...' was not found` | Role chưa cài, tên sai hoặc `roles_path` trỏ sai. | Dùng `ansible-galaxy role list -p ./roles` và xem `ansible.cfg`. |
| `couldn't resolve module/action 'community.general...'` | Collection thiếu, sai FQCN hoặc đường tìm collection không khớp. | Dùng `collection list`, `ansible-doc`, kiểm tra `collections_path`. |
| Lệnh cài requirements chỉ có roles hoặc chỉ có collections | Dùng lệnh cài chuyên biệt hoặc cấu hình đường dẫn tùy chỉnh với lệnh kết hợp. | Cài từng loại bằng `role install -r` và `collection install -r`. |
| Không tìm thấy phiên bản yêu cầu | Ghi sai version, phiên bản bị gỡ hoặc không phù hợp nguồn Galaxy. | Kiểm tra trang phát hành, chỉnh `requirements.yml`, bảo đảm nguồn đúng. |
| Lỗi kết nối, proxy, chứng chỉ hoặc truy cập private Galaxy | DNS/proxy/TLS/credential hoặc máy chủ nội bộ. | Kiểm tra mạng, chứng chỉ CA đáng tin cậy và xác thực an toàn. |
| Cài thành công nhưng tác vụ lỗi trên máy đích | Thiếu package, thư viện Python, quyền hoặc hỗ trợ OS. | Đọc README/module docs, chuẩn bị dependency, thử trên staging. |
| Máy CI chạy khác máy phát triển | Dùng version mới nhất ngầm định, hoặc CI dùng `ansible.cfg`/đường dẫn khác. | Khóa phiên bản, tái lập cùng lệnh cài và kiểm tra cấu hình hiệu lực. |

Đừng khắc phục sự cố TLS bằng cách thêm `--ignore-certs` như một cấu hình thường trực; nên sửa chuỗi chứng chỉ hoặc cấu hình CA tin cậy. Tránh lạm dụng `--force` vì nó ghi đè nội dung đã cài; muốn thay phiên bản hãy cập nhật requirements, kiểm thử và cài lại có kiểm soát.

## 9. Ghi nhớ quy trình vận hành chuẩn

Một luồng cài đặt có thể tái lập cho nhóm DevOps:

```mermaid
flowchart TD
    A["Chọn nguồn, role/collection, phiên bản"] --> B["Ghi requirements.yml vào Git"]
    B --> C["Cài role vào roles/"]
    B --> D["Cài collection vào collections/"]
    C --> E["Xác nhận list và ansible-doc"]
    D --> E
    E --> F["syntax-check / list-hosts / check --diff"]
    F --> G["Thử trên một host staging"]
    G --> H["Triển khai có kiểm soát theo nhóm host"]
```

**Checklist thực hành:**

- [ ] Xác định rõ loại nội dung cần cài: role độc lập hay collection.
- [ ] Kiểm tra tên package, nguồn phát hành, license, phiên bản và mức tương thích `ansible-core`.
- [ ] Ghi phụ thuộc của dự án vào `requirements.yml`, khóa phiên bản phù hợp.
- [ ] Cài đúng phần `roles` và `collections`, đặc biệt khi dùng các đường dẫn cài riêng.
- [ ] Kiểm tra `roles_path`, `collections_path` và FQCN của module/role.
- [ ] Xác nhận cài đặt bằng `ansible-galaxy ... list`, `ansible-doc` và kiểm tra syntax.
- [ ] Đọc thay đổi dự kiến bằng `--check --diff`, triển khai thử trên số ít host trước khi vận hành diện rộng.
- [ ] Không đưa token, khóa hoặc bí mật lên Git; quản lý chúng với cơ chế phù hợp như Ansible Vault và hạ tầng quản lý bí mật của tổ chức.

Sau khi nắm vững cách cài role và collection qua `ansible-galaxy`, người vận hành có thể tái sử dụng thành phần đã được kiểm tra, đồng bộ nội dung giữa máy phát triển và CI/CD, và giảm chênh lệch cấu hình giữa nhiều máy chủ.

### Tài liệu chính thức

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Galaxy User Guide: installing roles](https://docs.ansible.com/projects/ansible/latest/galaxy/user_guide.html)
- [Ansible — ansible-galaxy CLI reference](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html)
- [Ansible — Using collections in a playbook](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
