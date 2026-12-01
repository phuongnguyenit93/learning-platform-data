# Ghim phiên bản công cụ và phụ thuộc để tái lập môi trường Ansible

## 1. Tại sao môi trường Ansible cần được tái lập?

Trong quản lý hạ tầng, một playbook thường được chạy ở nhiều nơi: máy của người phát triển, máy CI, control node của nhóm vận hành và môi trường khôi phục sự cố. Nếu những nơi này dùng các phiên bản Ansible, Python, collection hoặc thư viện khác nhau, cùng một commit playbook có thể chạy khác nhau. Chẳng hạn, một module có thể thay đổi tham số giữa hai phiên bản collection, một filter phụ thuộc thư viện Python chưa được cài trên CI, hoặc phiên bản Ansible mới không còn hỗ trợ phiên bản Python đang có trên máy đích.

**Ghim phiên bản (version pinning)** là ghi lại chính xác bản phát hành hoặc định danh bất biến của một thành phần để những lần cài đặt sau dùng cùng đầu vào. **Tái lập môi trường (reproducibility)** là khả năng dựng lại môi trường có cùng thành phần, cấu hình và các điều kiện cần thiết, từ đó đạt hành vi có thể dự đoán và kiểm chứng.

Hai khái niệm liên quan nhưng không đồng nhất: chỉ ghim `ansible-core` không đủ để tái lập cách chạy playbook nếu collection, thư viện Python, cấu hình kết nối và hệ điều hành vẫn thay đổi.

Sau bài này, người học có thể:

- Xác định các lớp phụ thuộc tác động đến một lần chạy `ansible-playbook`.
- Phân biệt bản phát hành `ansible-core` với gói `ansible`, collections, roles và Python packages.
- Tổ chức tệp khai báo cùng tệp khóa phụ thuộc, cài đặt vào môi trường tách biệt và xác minh phiên bản thực chạy.
- Hiểu giới hạn của pin trực tiếp: phụ thuộc gián tiếp, Git tag, image tag, hệ điều hành và registry vẫn có thể tạo sai khác.
- Áp dụng quy trình nâng cấp có kiểm soát, kiểm tra trước khi thay đổi hạ tầng và lưu vết kết quả.

## 2. Các lớp phiên bản cần quản lý

Một lần chạy Ansible đi qua nhiều lớp. Cần xác định lớp nào thuộc control node và lớp nào thuộc máy đích trước khi quyết định cách ghim:

```mermaid
flowchart TD
    A["Mã nguồn: playbook, inventory, biến, template, ansible.cfg"]
    B["Môi trường control node: OS/container + Python + ansible-core"]
    C["Phụ thuộc nội dung: collections + roles + plugins"]
    D["Thư viện Python: Jinja2, PyYAML, SDK/API, dependency gián tiếp"]
    E["Kết nối: SSH/WinRM, become, khóa truy cập và cấu hình"]
    F["Máy đích: OS, Python/interpreter, package manager, dịch vụ"]
    G["Kết quả: task, changed, failed, cấu hình thực tế"]
    A --> B --> C --> D --> E --> F --> G
```

| Lớp | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| **Phiên bản mã nguồn** | Playbook, inventory, `ansible.cfg`, templates | Git commit/tag và quy trình review. |
| **Python trên control node** | Python 3.11, môi trường `venv` | Chọn phiên bản Python cụ thể; dùng image đã ghim digest nếu cần độ tái lập cao. |
| **Ansible engine** | `ansible-core` | Ghim phiên bản Python package và thư viện phụ thuộc bằng lockfile. |
| **Collections** | `ansible.posix`, `community.general` | Khai báo phiên bản rõ ràng trong Galaxy requirements; kiểm tra cả dependency gián tiếp. |
| **Roles** | Role từ Galaxy hoặc Git | Ghim bản phát hành hoặc commit Git cụ thể; quản lý nguồn tải. |
| **Python SDK và plugin** | `boto3`, `requests`, thư viện cần cho module/filter | Ghim ở đúng môi trường Python mà code chạy; khóa dependency gián tiếp nếu có. |
| **Máy đích** | Python interpreter, gói hệ điều hành, phiên bản dịch vụ | Quy định baseline OS, repository/snapshot và phiên bản gói khi nghiệp vụ cần. |
| **Nguồn artifact** | PyPI, Galaxy, Git repository, container registry | Kiểm soát tính sẵn có, checksum/digest, mirror và khả năng dùng offline. |

### Phân biệt `ansible` và `ansible-core`

- **`ansible-core`** cung cấp chương trình điều khiển (`ansible-playbook`, `ansible-galaxy`...), các plugin và module thuộc `ansible.builtin`.
- **`ansible`** là gói cộng đồng phân phối `ansible-core` cùng tập hợp collections được tuyển chọn theo bản phát hành của nó. Phiên bản gói `ansible` và phiên bản `ansible-core` không dùng chung hệ số phiên bản.
- **Collection** là đơn vị phân phối module, plugin, role và tài liệu trong namespace, chẳng hạn `ansible.posix`. Một collection có vòng đời phát hành riêng.
- **Role** là cách đóng gói tasks, handlers, defaults, templates và files để tái sử dụng; có thể đến từ Galaxy, Git hoặc mã nguồn nội bộ.

Hai chiến lược thông dụng là dùng `ansible` ở một phiên bản cụ thể, hoặc dùng **`ansible-core` cộng với danh sách collections tường minh**. Bài này minh họa chiến lược thứ hai để nhìn rõ phụ thuộc nào đang được sử dụng. Không nên lắp lẫn hai cách mà thiếu lý do và kiểm tra phiên bản tương thích.

## 3. Xây dựng bộ tệp tái lập của một dự án

Ví dụ giả định một dự án quản lý máy Linux với module trong `ansible.builtin` và collection `ansible.posix`. Dự án lưu các khai báo dưới quyền quản lý Git:

```text
ansible-project/
├── requirements.in
├── requirements.lock.txt       # Sinh từ requirements.in; commit vào Git
├── galaxy-requirements.yml
├── ansible.cfg
├── inventory.ini
├── site.yml
├── collections/                # Phụ thuộc tải về, có thể tạo lại
└── roles/                      # Phụ thuộc tải về, có thể tạo lại
```

Các phiên bản trong ví dụ dưới đây chỉ minh họa **cú pháp ghim**. Khi dùng cho dự án thật, hãy chọn bản phát hành còn được hỗ trợ và kiểm tra ma trận tương thích của Ansible, Python, collections, máy đích tại thời điểm triển khai.

### 3.1. Ghim `ansible-core` và khóa Python dependencies

**`requirements.in`** khai báo phụ thuộc Python cấp trực tiếp:

```text
# Ví dụ minh họa: thay bằng phiên bản đã được nhóm kiểm chứng
ansible-core==2.18.6
```

Ký hiệu `==` yêu cầu đúng phiên bản đã chọn. Tuy nhiên, `ansible-core` còn kéo theo những gói khác như Jinja2 hoặc PyYAML. Nếu chỉ khóa phụ thuộc trực tiếp mà để dependency gián tiếp tự cập nhật, lần cài sau có thể tạo ra một bộ phiên bản khác. Có thể sinh một **requirements lockfile** ghi cả phụ thuộc gián tiếp và hash của các gói phát hành.

Trên Linux/macOS với Python 3.11 đã được cung cấp sẵn, ví dụ dùng `pip-tools` để tạo lockfile:

```bash
# Môi trường riêng cho công cụ tạo lockfile
python3.11 -m venv .venv-lock
. .venv-lock/bin/activate
python -m pip install "pip-tools==7.4.1"
pip-compile --generate-hashes --output-file requirements.lock.txt requirements.in
deactivate
```

`requirements.lock.txt` là **tệp do công cụ sinh**, có danh sách phiên bản đã giải quyết và hash tương ứng; không tự viết một lockfile giả chỉ có vài dòng phụ thuộc trực tiếp. Đưa tệp này vào Git để mỗi người dựng cùng bộ Python packages. Trên Windows, dùng `py -3.11 -m venv` và cách kích hoạt `venv` thích hợp với PowerShell/CMD.

Khi dựng môi trường thực chạy, tạo `venv` mới và cài từ lockfile:

```bash
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m pip check
ansible-playbook --version
```

`--require-hashes` buộc pip đối chiếu hash được khai báo, giúp phát hiện artifact không đúng với bản đã khóa. Tệp khóa có hash phải bao phủ **mọi** dependency cần cài; nếu bộ package/wheel không có sẵn trên nền tảng mới, thao tác có thể thất bại và cần giải quyết lại có kiểm soát. Lockfile Python không tự cố định hệ điều hành, `pip` hoặc bản build Python, vì vậy môi trường CI cần thống nhất cả những yếu tố đó.

> **Lưu ý thực hành:** `pip freeze` có thể ghi lại phiên bản các gói trong một `venv` sạch, nhưng bản ghi đó không mặc nhiên có checksum và không giải quyết vấn đề artifact đã thay đổi hoặc nền tảng khác. Dùng lockfile được tạo từ tập khai báo nhỏ sẽ dễ review hơn.

### 3.2. Ghim collections và roles

**`galaxy-requirements.yml`** khai báo các phụ thuộc được cài qua Ansible Galaxy:

```yaml
---
collections:
  - name: ansible.posix
    version: "1.6.2"

roles:
  - src: geerlingguy.nginx
    name: nginx_role
    version: "3.2.0"
```

Tách biệt rõ `collections` và `roles`: chúng là hai kiểu nội dung Ansible, có cách cài và cách được tham chiếu khác nhau. Đặt phiên bản trong dấu nháy giúp YAML đọc nhất quán, đặc biệt với chuỗi phiên bản hoặc dải phiên bản. Ở ví dụ này, chọn phiên bản **cụ thể** thay vì một khoảng như `>=1.0.0` để giảm khả năng cài các bản khác nhau qua thời gian.

Cài bộ dependency vào thư mục thuộc dự án:

```bash
ansible-galaxy collection install -r galaxy-requirements.yml -p ./collections
ansible-galaxy role install -r galaxy-requirements.yml -p ./roles
```

Đường dẫn `./collections` chứa cấu trúc `ansible_collections/<namespace>/<name>` do Galaxy tạo ra. Thư mục `./roles` chứa role đã cài. Các đường dẫn này giúp tách phụ thuộc giữa các dự án khi cấu hình chạy và playbook cùng trỏ tới đúng thư mục.

**`ansible.cfg`** minh họa cấu hình thuộc dự án:

```ini
[defaults]
inventory = ./inventory.ini
roles_path = ./roles
collections_path = ./collections
```

Chạy lệnh từ thư mục gốc dự án và xác nhận **file cấu hình thực sự đang có hiệu lực**, vì Ansible còn có cơ chế tìm `ansible.cfg` và nguồn cấu hình ưu tiên khác. Nếu dùng image/Execution Environment riêng, cần sao chép đúng nội dung, mount đúng đường dẫn và xác thực search path trong môi trường đó.

**Giới hạn cần hiểu:** việc ghim một collection trực tiếp trong `galaxy-requirements.yml` chưa nhất thiết đóng băng tất cả collection mà nó phụ thuộc. Một dependency được khai báo theo khoảng phiên bản có thể được giải quyết khác khi cài lại. Nếu yêu cầu tái lập chặt, cần xác định, kiểm chứng và ghim cả các dependency gián tiếp, hoặc dựng bộ artifact đã kiểm duyệt trong kho nội bộ cùng checksum. Đối với role lấy từ Git, ghim **commit hash bất biến** thường đáng tin hơn tên nhánh; một tag có thể bị thay đổi ở nguồn nếu quy trình của nhà phát hành cho phép.

## 4. Kiểm soát đúng môi trường thực thi

Ghim phiên bản chỉ có ý nghĩa khi mỗi lần chạy sử dụng **đúng nơi đã cài** các phụ thuộc.

### 4.1. Không trộn Python của control node và managed node

`ansible-playbook` chạy từ Python trên control node. Nhưng một module Python được chuyển đến managed node thường chạy với interpreter trên **máy đích**. Chẳng hạn:

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deployer ansible_python_interpreter=/usr/bin/python3
```

`ansible_python_interpreter` chỉ **đường dẫn** interpreter được chọn; nó không khẳng định Python ở đường dẫn đó luôn cùng phiên bản trên mọi máy. Muốn có baseline thật sự, còn phải kiểm soát bản Python mà hệ điều hành cài đặt, chính sách cập nhật và khả năng tương thích với `ansible-core`/module đang dùng.

Ngoài ra, một module tích hợp dịch vụ đám mây có thể cần SDK Python trên control node, managed node hoặc máy thực thi theo `delegate_to`. Ví dụ, gói `boto3` phải được cài **đúng interpreter mà module yêu cầu**, không phải cứ cài vào `venv` trên control node là xong. Luôn xem tài liệu yêu cầu riêng của từng module/collection.

### 4.2. Ghim nền tảng và nguồn gói

Một hệ thống được tái lập ở mức cao còn cần xác định:

- **Hệ điều hành và kiến trúc**: bản phân phối Linux, kiến trúc CPU, các thư viện hệ thống như OpenSSL.
- **Nguồn gói hệ điều hành**: kho APT/YUM và thời điểm snapshot; cài `state: present` chỉ bảo đảm có gói, không luôn bảo đảm đúng phiên bản.
- **Runtime và image**: với Execution Environment hoặc container, ghim image theo **digest `sha256`** của artifact đã kiểm duyệt; một tag có thể trỏ đến image mới.
- **Nguồn phụ thuộc**: registry, mirror, artifact repository và checksum; giữ artifact nội bộ khi cần chạy offline hoặc khôi phục sau sự cố.
- **Cấu hình thực thi**: SSH/WinRM, `become`, proxy, biến môi trường, `ansible.cfg`, inventory và plugin được chọn.

Ansible Automation Execution Environment là một lựa chọn để đóng gói `ansible-core`, collections và các dependency hệ thống/Python vào một image chạy nhất quán. Có thể dùng `ansible-builder` để mô tả và dựng image từ definition đã version-control, nhưng vẫn phải kiểm soát phiên bản base image và nguồn artifact thì mới đạt độ tái lập mong muốn.

## 5. Quy trình dựng lại và xác minh từng lớp

Giả sử đã clone đúng Git commit và sẵn Python 3.11, luồng triển khai trên một control node mới có thể là:

```bash
# 1. Dựng môi trường Python sạch
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m pip check

# 2. Cài nội dung Ansible theo manifest đã review
ansible-galaxy collection install -r galaxy-requirements.yml -p ./collections
ansible-galaxy role install -r galaxy-requirements.yml -p ./roles

# 3. Ghi nhận phiên bản và cấu hình Ansible đang thực dùng
ansible-playbook --version
ansible-config dump --only-changed
ansible-galaxy collection list
ansible-galaxy role list -p ./roles

# 4. Xác nhận inventory và kiểm tra playbook trước khi chạy
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Trong thực tế, nếu `collections/` và `roles/` đã chứa bản cài từ lần trước, kết quả có thể phụ thuộc vào trạng thái sẵn có. Để **xác minh khả năng tái lập**, hãy thực hiện quy trình trong một workspace hoặc image sạch, dựng mới từ commit và manifest/lockfile đang xét. Không cần xóa hoặc ghi đè thư mục dependency của một dự án đang hoạt động để làm phép thử.

Sau khi các kiểm tra tĩnh đạt yêu cầu, chọn một máy thử nghiệm hoặc giới hạn một host:

```bash
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

`--check` cố gắng dự đoán thay đổi mà không thực thi thay đổi đối với những module hỗ trợ; `--diff` hiển thị khác biệt với module có hỗ trợ diff. **Đây không phải bằng chứng playbook sẽ chạy thật thành công**: một module có thể không hỗ trợ check mode, và thao tác giả lập cài gói không tạo điều kiện tiên quyết cho task tiếp theo. Cần chạy thử có kiểm soát trên môi trường đại diện và xác minh trạng thái dịch vụ sau khi chạy.

### Cách xác định môi trường có thực sự đúng bản đã ghim

| Cần xác minh | Lệnh hoặc dấu hiệu | Vấn đề phát hiện |
| --- | --- | --- |
| Interpreter và `ansible-core` | `ansible-playbook --version` | Ansible đang chạy từ `venv` hay bản cài toàn hệ thống, và bản Python nào. |
| Bộ Python packages | `python -m pip check`, so lockfile | Dependency Python thiếu hoặc xung đột. |
| Collection đã cài | `ansible-galaxy collection list` | Thiếu collection, sai phiên bản hoặc cài ở đường dẫn ngoài dự kiến. |
| Role đã cài | `ansible-galaxy role list -p ./roles` | Thiếu role, sai vị trí hoặc sai version. |
| Cấu hình hiệu lực | `ansible-config dump --only-changed` | Đường dẫn inventory, collections, roles và cấu hình bị override. |
| Phạm vi máy đích | `ansible-inventory --graph`, `--list-hosts` | Sai group/host, trỏ nhầm môi trường. |
| Cú pháp playbook | `--syntax-check` | Lỗi cấu trúc cơ bản trước khi kết nối và thay đổi máy. |

**Đo độ tái lập bằng bằng chứng:** lưu lại Git commit, phiên bản Python, checksum hoặc digest image, lockfile, bộ collections/roles đã giải quyết và log kiểm tra quan trọng. Không cần đưa mật khẩu, private key, Vault password hoặc token vào log.

## 6. Những điểm thường làm mất khả năng tái lập

| Tình huống | Vì sao phát sinh sai khác | Cách xử lý |
| --- | --- | --- |
| `pip install ansible-core` không ghim phiên bản | Thời điểm cài quyết định bản được chọn. | Ghi chính xác phiên bản và dùng lockfile cho dependency Python. |
| Chỉ ghim dependency cấp cao | Thư viện/collection gián tiếp vẫn có thể được nâng cấp. | Khóa toàn bộ dependency cần thiết hoặc phân phối artifact đã kiểm duyệt. |
| Dùng `latest` cho image hoặc branch Git | Định danh có thể trỏ đến nội dung mới. | Ghim digest/commit; ghi rõ chính sách cập nhật. |
| Chạy `ansible-playbook` bản global | Bỏ qua phiên bản đã cài trong `venv`. | Kích hoạt đúng `venv`, xác minh đường dẫn và output `--version`. |
| Có nhiều bản collection cùng tồn tại | Ansible có thể nạp bản theo search path khác dự kiến. | Kiểm soát `collections_path`, dựng trong môi trường sạch và đối chiếu phiên bản. |
| Bản Python control node đúng nhưng máy đích khác | Module yêu cầu Python/SDK khác không có trên host. | Tách baseline controller/managed node, kiểm tra từng interpreter cần thiết. |
| Ghim Ansible nhưng không ghim OS packages | Update kho hệ điều hành có thể đổi phiên bản Nginx, Python, OpenSSL. | Ghim package/snapshot khi yêu cầu, kiểm thử trên baseline OS cụ thể. |
| Chỉ kiểm tra `--syntax-check` | Cú pháp đúng vẫn có thể sai biến, quyền truy cập hoặc hành vi runtime. | Kết hợp kiểm tra tĩnh, môi trường thử, `--check` nếu được hỗ trợ và nghiệm thu thực tế. |

Một lỗi dễ gặp là **nâng phiên bản collection mà không nâng phiên bản `ansible-core` tương thích**, hoặc ngược lại. Phiên bản mới có thể yêu cầu Python/controller cao hơn, đổi hành vi module, deprecate option hoặc thay đổi plugin. Trước khi đổi pin, cần đọc release notes, tài liệu hỗ trợ và chạy thử những playbook thực sự dùng thành phần đó.

## 7. Nâng cấp có kiểm soát thay vì để phụ thuộc tự trôi

Một quy trình nâng cấp thích hợp cho nhóm DevOps:

1. **Đề xuất thay đổi cụ thể:** ví dụ đổi đúng một phiên bản `ansible-core` hoặc collection được sử dụng; mô tả lý do, bản vá bảo mật, tính năng và phạm vi tác động.
2. **Kiểm tra tính tương thích:** đối chiếu phiên bản Python control node, Python managed node, yêu cầu collections/roles, hệ điều hành và những plugin đang gọi.
3. **Cập nhật khai báo và lockfile:** sửa tệp nguồn, sinh lại `requirements.lock.txt` bằng quy trình đã chuẩn hóa; cập nhật Galaxy manifest và bộ artifact đã khóa nếu cần.
4. **Dựng lại trên môi trường sạch:** kiểm tra `pip check`, danh sách collections/roles, cấu hình Ansible, cú pháp playbook và các kiểm thử phù hợp với dự án.
5. **Kiểm tra thay đổi trên môi trường đại diện:** thử `--check --diff` khi module hỗ trợ, sau đó chạy thật trên host thử nghiệm; quan sát trạng thái dịch vụ và các task `changed` bất thường.
6. **Review và triển khai từng đợt:** lưu Git commit, lockfile, kết quả test, digest image; áp dụng giới hạn host hoặc `serial` khi phù hợp, theo dõi và có phương án quay về artifact/commit đã được kiểm chứng.

Nếu một bản mới tạo lỗi, quay về **bộ công cụ, manifest và image đã lưu của lần triển khai tốt trước đó** giúp tái lập môi trường điều khiển cũ. Điều đó không có nghĩa các thay đổi đã thực hiện trên managed node được tự động rollback; phục hồi cấu hình, dữ liệu hoặc dịch vụ phải có kế hoạch riêng.

### Bí mật và quản lý dependency

Khả năng tái lập không yêu cầu ghi bí mật vào Git hoặc file lock. Có thể lưu các giá trị cần được quản lý dưới dạng **Ansible Vault** đã mã hóa, còn mật khẩu Vault và token tải artifact phải được cấp qua kênh bảo mật phù hợp của môi trường chạy. Khi dùng `--diff` hoặc lưu log CI, xem xét `no_log: true` / `diff: false` cho task xử lý bí mật. Phiên bản đã được ghim giúp kiểm soát thay đổi nhưng **không tự chứng minh thành phần an toàn**; vẫn cần theo dõi lỗ hổng và nâng cấp có kiểm chứng.

## 8. Bài thực hành tự kiểm tra

**Tình huống:** Nhóm A chạy playbook thành công trên máy cá nhân nhưng CI báo `couldn't resolve module/action 'ansible.posix.mount'`. Máy cá nhân có `ansible.posix` đã cài từ trước; CI chỉ chạy `pip install ansible-core`.

Hãy trả lời:

1. Nhóm đã ghim được lớp nào và còn thiếu lớp nào?
2. Nên thêm khai báo vào tệp nào, và CI cần gọi lệnh gì để cài dependency đó?
3. Tại sao kết quả vẫn có thể khác nếu hai lần cài trỏ đến các `collections_path` khác nhau?
4. Vì sao chỉ ghi `ansible.posix: >=1.0.0` chưa đủ để bảo đảm mọi lần cài chọn cùng phiên bản?
5. Khi yêu cầu độ tái lập rất cao, ngoài `requirements.lock.txt` và `galaxy-requirements.yml`, cần kiểm soát thêm những đầu vào nào?

**Đáp án gợi ý:** (1) CI chỉ cài engine Ansible, còn thiếu collection cung cấp module. (2) Khai báo `ansible.posix` với phiên bản cụ thể trong `galaxy-requirements.yml` và chạy `ansible-galaxy collection install -r galaxy-requirements.yml -p ./collections`. (3) Ansible có thể tìm module ở một bản collection khác hoặc không thấy collection. (4) Dải phiên bản cho phép bộ giải dependency chọn bản khác ở các thời điểm khác nhau. (5) Kiểm soát Python/OS, bản image theo digest, dependency gián tiếp, nguồn và checksum artifact, cấu hình runtime, interpreter và baseline máy đích.

## Tài liệu tham khảo

- [Ansible — Installation guide](https://docs.ansible.com/projects/ansible/latest/installation_guide/index.html)
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Installing roles](https://docs.ansible.com/projects/ansible/latest/galaxy/user_guide.html)
- [Ansible — Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html)
- [Ansible — Using execution environments](https://docs.ansible.com/projects/ansible-builder/latest/)
- [pip — Secure installs and hash-checking mode](https://pip.pypa.io/en/stable/topics/secure-installs/)
