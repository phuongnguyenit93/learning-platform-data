# Quản lý đường dẫn cài đặt và tránh xung đột phiên bản Ansible Collections

## 1. Vì sao quản lý đường dẫn và phiên bản là một phần của quản lý cấu hình?

Trong tự động hóa hạ tầng bằng Ansible, cùng một playbook có thể chạy trên máy cá nhân, máy điều khiển trong CI/CD hoặc một **Execution Environment** (EE) dùng bởi nền tảng automation. Nếu mỗi môi trường tải phiên bản collection khác nhau, các module, plugin, role và hành vi mặc định có thể thay đổi dù playbook không đổi. Một collection mới cũng có thể yêu cầu `ansible-core` mới hơn môi trường đang chạy.

Ví dụ, dự án A đã kiểm thử với `ansible.posix` phiên bản `2.1.0`, còn dự án B dùng một phiên bản khác. Khi cả hai dùng chung collection cài dưới tài khoản hệ thống, việc nâng cấp phục vụ B có thể khiến lần chạy tiếp theo của A dùng mã chưa được kiểm thử. Để vận hành nhiều máy nhất quán, nhóm cần xác định **collection được cài ở đâu, Ansible sẽ tìm ở đâu, chọn phiên bản nào và dùng đúng bản đó trong CI/production hay không**.

Sau bài học này, bạn sẽ có thể:

- Phân biệt **đường dẫn cài collection** với **đường dẫn Ansible tìm collection**, và phân biệt chúng với `roles_path`.
- Cấu hình `collections_path` / `ANSIBLE_COLLECTIONS_PATH`, cài collection cạnh playbook và xác minh thứ tự tìm kiếm.
- Khai báo phiên bản collection trong `requirements.yml`, cài lại môi trường có thể tái tạo và nhận diện xung đột phiên bản.
- Dùng FQCN, các lệnh kiểm tra và môi trường cô lập để giảm rủi ro khi vận hành nhiều máy.

> **Bối cảnh phiên bản:** Ví dụ dùng cú pháp `ansible-core` hiện đại, trong đó cấu hình khuyến nghị là `collections_path` (dạng số ít) và biến môi trường `ANSIBLE_COLLECTIONS_PATH`. Tên số nhiều `collections_paths` / `ANSIBLE_COLLECTIONS_PATHS` xuất hiện trong tài liệu cũ nhưng đã bị loại bỏ trên các bản mới. Kiểm tra `ansible --version` và `ansible-config` tại môi trường thực tế trước khi áp dụng.

## 2. Hiểu đúng cấu trúc và vị trí của một collection

Collection là đơn vị phân phối có tên theo mẫu **`namespace.collection`**, ví dụ `ansible.posix`. Bên trong có thể chứa `plugins/modules`, `plugins/lookup`, `roles`, `playbooks`, `meta` và nhiều loại nội dung khác.

Một collection tên `ansible.posix` được đặt theo cấu trúc:

```text
<collection-root>/
└── ansible_collections/
    └── ansible/
        └── posix/
            ├── MANIFEST.json
            ├── meta/
            └── plugins/
                └── modules/
                    └── sysctl.py
```

`<collection-root>` là **đường dẫn gốc** khai báo cho trình cài và trình tìm kiếm, chẳng hạn `~/.ansible/collections` hoặc `./collections`. Ansible tiếp tục tìm xuống `ansible_collections/<namespace>/<collection>`. Khi cài bằng `ansible-galaxy collection install -p ./collections`, lệnh sẽ tự tạo phần `ansible_collections` bên trong `./collections` nếu cần. **Không đặt `collections_path` trỏ đến thẳng thư mục `ansible_collections/ansible/posix`.**

Ví dụ phân biệt các khái niệm:

| Khái niệm | Dùng cho | Ví dụ |
|---|---|---|
| Collection root | Nơi tìm các namespace và collection con | `./collections` |
| Thư mục collection thực tế | Mã của một collection cụ thể | `./collections/ansible_collections/ansible/posix` |
| FQCN (Fully Qualified Collection Name) của module | Xác định plugin trong playbook | `ansible.posix.sysctl` |
| `roles_path` | Tìm những role kiểu độc lập, không phải đường dẫn collection root | `./roles` |
| `collections:` trong play | Khai báo thứ tự tìm kiếm cho một số tên plugin/role dạng ngắn | `collections: [ansible.posix]` |

`collections:` trong playbook **không cài collection** và **không chọn phiên bản**. Nó chỉ ảnh hưởng việc phân giải những tên chưa viết đầy đủ. Với role nằm trong collection, có thể gọi bằng tên đầy đủ `namespace.collection.role_name`; với module, dùng `namespace.collection.module_name`.

## 3. Các nơi cài đặt thường gặp và thứ tự tìm kiếm

Ansible thường tìm collection tại các root mặc định tương tự:

```text
~/.ansible/collections
/usr/share/ansible/collections
```

Giá trị mặc định thực tế phụ thuộc phiên bản Ansible và cấu hình máy điều khiển. Collection được cài bằng `ansible-galaxy collection install` không kèm `-p` thường vào root mặc định đầu tiên, theo cấu hình `COLLECTIONS_PATHS` nội bộ của Ansible.

Trong thực tế có bốn chiến lược triển khai phổ biến:

| Cách bố trí | Ưu điểm | Rủi ro / điều kiện |
|---|---|---|
| `~/.ansible/collections` của người dùng | Thao tác nhanh, không cần quyền hệ thống | Nhiều project cùng tài khoản có thể dùng chung collection; khó tái tạo phiên bản |
| `/usr/share/ansible/collections` của hệ thống | Tiện cho máy điều khiển dùng chung | Nâng cấp có thể ảnh hưởng nhiều project; cần quản lý quyền và lịch phát hành |
| `./collections` cạnh playbook | Tách dự án, dễ kiểm thử và tái tạo | Phải cài đúng từ `requirements.yml`; cần đồng bộ với cấu hình tìm kiếm |
| Execution Environment | Đóng gói Ansible, collections và thư viện phụ thuộc | Phải xây dựng, kiểm thử và ghim image/digest của môi trường |

### Thứ tự ưu tiên không giống bộ giải phụ thuộc phiên bản

Nếu cùng một FQCN của collection tồn tại ở **nhiều root**, kết quả nạp phụ thuộc vào đường dẫn Ansible sử dụng và thứ tự tìm kiếm. Ansible **không tự đọc yêu cầu phiên bản của dự án rồi chọn bản phù hợp ở thời điểm chạy playbook**. Với một vị trí cài, `ansible-galaxy` cũng không duy trì nhiều phiên bản của cùng một collection cạnh nhau như các package manager tạo nhiều virtual environment.

Ví dụ, hai thư mục sau đều chứa `ansible.posix`:

```text
/opt/project-a/collections/ansible_collections/ansible/posix
~/.ansible/collections/ansible_collections/ansible/posix
```

Nếu dự án A dự kiến dùng bản cục bộ nhưng Ansible được cấu hình tìm ở root dùng chung trước, playbook có thể sử dụng bản khác dự kiến. Chỉ nhìn vào việc `ansible-galaxy collection install` đã thành công **chưa đủ**: phải kiểm tra cả vị trí cài đặt và cấu hình lúc chạy.

## 4. Cấu hình `collections_path` để chỉ rõ đường dẫn

Đặt tệp `ansible.cfg` trong thư mục dự án:

```ini
# ansible.cfg
[defaults]
collections_path = ./collections
```

Đối với các tùy chọn đường dẫn trong `ansible.cfg`, giá trị tương đối như `./collections` thường được tính theo vị trí của **tệp cấu hình đang được sử dụng**. Với ví dụ này, Ansible sẽ tìm dưới `./collections/ansible_collections/`. Đây là cách đơn giản để giảm phụ thuộc vào các bản collection cài sẵn trong tài khoản người chạy.

Bạn cũng có thể dùng biến môi trường:

```bash
# Ví dụ trong shell Linux/macOS, chạy từ thư mục dự án
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"
ansible-playbook -i inventory.ini deploy.yml --syntax-check
```

Khi đưa ra **nhiều root**, sử dụng dấu `:` để phân tách các đường dẫn trên Linux/macOS; thứ tự là quan trọng:

```bash
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections:$HOME/.ansible/collections"
```

Thông thường, bạn nên dùng **một root riêng cho dự án** để phát hiện sớm collection còn thiếu, thay vì tự động rơi về một bản không được kiểm soát trong root chung. Nếu có chủ đích dùng nhiều root, hãy ghi lại lý do và thứ tự ưu tiên.

### Xác minh file cấu hình nào đang được dùng

Ansible tìm `ansible.cfg` theo thứ tự phổ biến: `ANSIBLE_CONFIG` (nếu được đặt) → `ansible.cfg` trong thư mục làm việc → `~/.ansible.cfg` → `/etc/ansible/ansible.cfg`, rồi dùng **tệp đầu tiên tìm được**. Vì vậy, chạy lệnh từ thư mục khác, hoặc có biến `ANSIBLE_CONFIG` trong CI, có thể thay đổi đường dẫn tìm collection.

```bash
ansible --version
ansible-config dump --only-changed
ansible-config dump | grep '^COLLECTIONS_PATHS'
```

`ansible --version` cho biết tệp config đang nạp và phiên bản `ansible-core`. `ansible-config dump --only-changed` giúp thấy các thiết lập đã ghi đè; câu lệnh cuối xem trực tiếp thiết lập đường dẫn collection hiệu lực. Tên **key nội bộ** được hiển thị trong đầu ra `dump` có thể vẫn là `COLLECTIONS_PATHS`, trong khi **key phải viết trong `ansible.cfg`** là `collections_path`.

> **Lưu ý cấu hình:** Biến môi trường có thể ghi đè thiết lập trong `ansible.cfg`. Nếu cấu hình dự án trông đúng mà collection bị nạp sai, trước hết hãy kiểm tra `ANSIBLE_CONFIG`, `ANSIBLE_COLLECTIONS_PATH`, thư mục đang đứng và kết quả `ansible-config dump`.

## 5. Cài collection cạnh playbook: ví dụ tái tạo được

Giả sử nhóm có dự án quản lý cấu hình máy Linux:

```text
infra-web/
├── ansible.cfg
├── requirements.yml
├── inventory.ini
├── deploy.yml
└── collections/
    └── ansible_collections/
        └── ansible/
            └── posix/
                └── ...
```

`requirements.yml` là hợp đồng đầu vào để toàn bộ nhóm dùng cùng phiên bản collection:

```yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: "==2.1.0"
```

Phiên bản `2.1.0` là một bản phát hành có thật của `ansible.posix`, được chọn **làm ví dụ ghim phiên bản**; không mặc định đây là bản phù hợp cho mọi dự án. Khi triển khai thật, chọn bản đã được kiểm thử và kiểm tra điều kiện `requires_ansible` của collection với `ansible-core` đang sử dụng.

Tệp `ansible.cfg` của dự án:

```ini
[defaults]
collections_path = ./collections
```

Từ thư mục `infra-web/`, cài theo danh sách phụ thuộc:

```bash
ansible-galaxy collection install -r requirements.yml -p ./collections
```

`-p` / `--collections-path` là **đích cài**, khác với thiết lập `collections_path` dùng lúc Ansible **tìm để chạy**. Hai giá trị cần nhất quán. Nếu `-p` trỏ đến nơi không có trong cấu hình tìm kiếm, Ansible có thể cảnh báo và không tìm được collection khi thực thi. Hãy tạo cấu trúc trên bằng lệnh cài đặt thay vì tự đặt file sai cấp thư mục.

Kiểm tra:

```bash
# Xem những phiên bản nằm trong root dự án
ansible-galaxy collection list -p ./collections

# Xem help của module có tên đầy đủ trong collection
ansible-doc -t module ansible.posix.sysctl
```

Khi lệnh `ansible-doc` tìm được module trong cùng môi trường Ansible sẽ chạy playbook, đó là dấu hiệu đường dẫn tìm collection đang phù hợp. Tuy nhiên, lệnh này **không thay thế kiểm tra phiên bản** bằng `ansible-galaxy collection list` và kiểm tra nguồn cài; nếu có hai bản ở hai đường dẫn, cần xem danh sách theo từng root.

Ví dụ về cách sử dụng plugin với FQCN trong playbook (chỉ chạy trên máy Linux phù hợp và sau khi hiểu tác động của cấu hình sysctl):

```yaml
# deploy.yml
---
- name: Ví dụ dùng module trong collection đã ghim phiên bản
  hosts: linux
  become: true
  gather_facts: false
  tasks:
    - name: Cấu hình giới hạn hàng đợi kết nối
      ansible.posix.sysctl:
        name: net.core.somaxconn
        value: '1024'
        state: present
        reload: true
```

```bash
# Kiểm tra cú pháp trước
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Kiểm tra thay đổi dự kiến trên phạm vi máy được chọn
ansible-playbook -i inventory.ini deploy.yml --check --diff --limit linux
```

`ansible.posix.sysctl` là FQCN, nên không bị nhầm với module có cùng tên ngắn từ collection khác. Đặt `--limit` đủ hẹp trong môi trường thử nghiệm; kết quả `--check` phụ thuộc khả năng hỗ trợ check mode của module và không thay thế kiểm thử trên hệ thống thực.

## 6. Quản lý phiên bản bằng `requirements.yml`

### Cú pháp phiên bản và tác động

Ansible Galaxy cho phép mô tả phiên bản chính xác hoặc khoảng phiên bản:

```yaml
---
collections:
  - name: ansible.posix
    version: "==2.1.0"      # Chọn đúng bản đã kiểm thử
  # Ví dụ cú pháp tổng quát cho collection khác:
  # - name: example.namespace
  #   version: ">=1.2.0,<2.0.0"
```

| Ràng buộc | Ý nghĩa | Phù hợp với |
|---|---|---|
| `==2.1.0` | Chỉ cài bản `2.1.0` | Tái tạo môi trường trong CI / production |
| `>=1.2.0,<2.0.0` | Cài bản mới nhất thỏa phạm vi ở thời điểm cài | Thử nâng cấp trong dải phiên bản tương thích được chấp nhận |
| Không khai báo `version` | Dùng phiên bản mới nhất thỏa bộ giải phụ thuộc | Thử nghiệm ngắn hạn, chưa yêu cầu tái tạo |

Đối với quy trình triển khai nhiều máy cần kết quả nhất quán, **ghim phiên bản chính xác** trong `requirements.yml` và kiểm soát cả phiên bản `ansible-core`. Dùng khoảng phiên bản trong quá trình phát triển có thể giúp phát hiện bản mới, nhưng hai lần cài vào hai ngày khác nhau có thể chọn hai bản khác nhau. Khi đã kiểm thử và chấp nhận bản mới, cập nhật rõ ràng con số được ghim.

Lệnh cài trực tiếp tương đương:

```bash
ansible-galaxy collection install 'ansible.posix:==2.1.0' -p ./collections
```

Collection có thể có **dependencies** tới collection khác. Ghim một collection cấp cao không mặc nhiên ghim tất cả phiên bản phụ thuộc chuyển tiếp cho mọi lần dựng trong tương lai. Vì vậy, cần xem kết quả cài thực tế, kiểm tra giải quyết phụ thuộc và chuẩn hóa môi trường dùng để chạy. Khi có yêu cầu tái tạo nghiêm ngặt, hãy ghi nhận toàn bộ phiên bản đã giải quyết, bổ sung ràng buộc cần thiết và kiểm thử chúng cùng nhau.

### Ghim một phiên bản không đồng nghĩa đã nâng cấp thành công

Giả sử `./collections` đã có `ansible.posix` bản cũ. Chỉ sửa `requirements.yml` rồi chạy lại lệnh install **không nên được coi là bằng chứng** rằng bản trên đĩa đã được thay đúng. Hành vi giữ lại, bỏ qua hoặc thay thế một bản đã tồn tại phụ thuộc tùy chọn cài và trạng thái hiện tại. Cách dễ kiểm chứng nhất trong CI là dựng **thư mục đích sạch**, cài theo requirements và kiểm tra danh sách cài trước khi dùng.

Nếu cần cập nhật có chủ đích trên môi trường dùng lâu, tham khảo `ansible-galaxy collection install --help` cho các tùy chọn `--upgrade`, `--force` và xử lý dependencies. Tránh cập nhật âm thầm thư mục collection dùng chung giữa nhiều dự án.

## 7. Xung đột phiên bản: ba tình huống và cách giải quyết

### Tình huống A — Hai dự án cần hai phiên bản của cùng một collection

```text
project-a/
├── ansible.cfg            # collections_path = ./collections
├── requirements.yml       # ansible.posix == 2.1.0
└── collections/ansible_collections/ansible/posix/

project-b/
├── ansible.cfg            # collections_path = ./collections
├── requirements.yml       # Phiên bản khác, được dự án B kiểm thử
└── collections/ansible_collections/ansible/posix/
```

Đây là hai môi trường **tách biệt**: mỗi dự án cài collection riêng, dùng cấu hình riêng và chạy từ thư mục/cấu hình tương ứng. Nếu hai pipeline cùng chạy trên một máy điều khiển, cần bảo đảm từng pipeline mang đúng `ansible.cfg` và không thiết lập `ANSIBLE_COLLECTIONS_PATH` chung trỏ đến phiên bản của dự án khác.

Nếu cần độ cách ly cao hơn, mỗi dự án dùng một container/Execution Environment được ghim phiên bản. Đây là cách phù hợp khi hai dự án còn cần phiên bản `ansible-core` hoặc thư viện Python khác nhau.

### Tình huống B — Hai collection phụ thuộc vào các phiên bản không tương thích

Ví dụ giả định: collection X yêu cầu `shared.utils` thuộc nhánh `1.x`, còn collection Y chỉ hỗ trợ `shared.utils` từ nhánh `2.x`. Việc cài cả X và Y vào một root không thể bảo đảm thỏa hai ràng buộc nếu không tồn tại một phiên bản chung.

Cách xử lý tuần tự:

1. Xem thông báo lỗi bộ giải phụ thuộc và metadata dependencies của từng collection.
2. Tìm cặp phiên bản X/Y có cùng miền phụ thuộc hợp lệ; kiểm tra release notes trước khi thay.
3. Nếu không có miền chung, tách hai workflow sang các environment độc lập thay vì ép cài một phiên bản để che lỗi.
4. Cài thử trong môi trường sạch, ghi nhận phiên bản cuối cùng và chạy lại playbook ở `--check` hoặc thử nghiệm tích hợp phù hợp.

Ép ghi đè một dependency có thể giúp quá trình cài kết thúc nhưng lại gây lỗi khi thực thi module, plugin hoặc role. Tính tái tạo yêu cầu kiểm soát **cả đồ thị phụ thuộc**, không chỉ phiên bản được ghi ở đầu requirements.

### Tình huống C — Module trùng tên ngắn giữa các collection

Giả sử hai collection đều cung cấp plugin tên `manage_config`. Gọi plugin chỉ bằng `manage_config` làm kết quả phụ thuộc vào search path và `collections:` đang có hiệu lực. Hãy gọi trực tiếp bằng FQCN:

```yaml
- name: Gọi plugin cụ thể, tránh nhập nhằng
  example_namespace.example_collection.manage_config:
    path: /tmp/example.conf
```

Đây là cú pháp **minh họa**, không phải plugin được bảo đảm tồn tại. Trong playbook thật, thay bằng tên FQCN và các tham số được xác nhận trong tài liệu của collection đã cài. Với các module tích hợp sẵn, dùng dạng rõ ràng như `ansible.builtin.copy` và `ansible.builtin.template`.

**Phân biệt hai loại xung đột:** FQCN giúp phân biệt **hai plugin thuộc hai namespace/collection khác nhau**. Nó **không tự chọn phiên bản** nếu có hai bản của **cùng một** `namespace.collection` ở hai root. Trường hợp sau phải giải quyết bằng cài đặt và cấu hình môi trường.

## 8. Bẫy của `collections:` và role trong playbook

Một cách viết ngắn thường thấy:

```yaml
- name: Ví dụ khai báo search path ngắn
  hosts: linux
  collections:
    - ansible.posix
  tasks:
    - name: Sử dụng sysctl với tên module ngắn
      sysctl:
        name: net.core.somaxconn
        value: '1024'
        state: present
```

Cú pháp trên có thể phân giải `sysctl` theo danh sách collection, nhưng trong code dùng lâu dài nên ưu tiên **`ansible.posix.sysctl`** vì thấy rõ nguồn plugin ngay ở task. Quan trọng hơn, role được gọi bởi playbook **không tự kế thừa** danh sách `collections:` ở cấp play để phân giải plugin bên trong role. Role có thể thiết lập search order riêng trong `meta/main.yml` hoặc dùng FQCN cho task của mình.

Do đó, có hai lớp cần quản lý riêng:

- **Lớp cài đặt:** `requirements.yml`, `ansible-galaxy collection install`, đường dẫn root và các phiên bản.
- **Lớp tham chiếu:** FQCN trong playbook, role và Jinja2 plugins để chỉ rõ implementation muốn dùng.

Một lớp không thay thế lớp còn lại.

## 9. Quy trình khuyến nghị cho nhóm DevOps và CI/CD

Một quy trình có thể áp dụng cho nhiều máy và nhiều thành viên:

```mermaid
flowchart TD
    A[Chọn ansible-core và collection tương thích] --> B[Ghim phiên bản trong requirements.yml]
    B --> C[Tạo môi trường mới và collection root riêng]
    C --> D[Cài bằng ansible-galaxy]
    D --> E[Kiểm tra paths và phiên bản đã cài]
    E --> F[Kiểm tra cú pháp và --check trên nhóm thử nghiệm]
    F --> G[Phê duyệt và triển khai theo đợt]
    G --> H[Ghi nhận phiên bản môi trường đã triển khai]
```

Ví dụ các lệnh kiểm tra trong một job chạy từ thư mục project đã có inventory và có Ansible phù hợp:

```bash
# 1. Kiểm tra phiên bản engine và nơi nạp cấu hình
ansible --version
ansible-config dump --only-changed

# 2. Cài vào đường dẫn riêng của dự án (môi trường mới)
ansible-galaxy collection install -r requirements.yml -p ./collections

# 3. Kiểm tra phiên bản collection thực sự có trên đĩa
ansible-galaxy collection list -p ./collections

# 4. Kiểm tra Ansible có phân giải được module cần dùng
ansible-doc -t module ansible.posix.sysctl

# 5. Kiểm tra playbook trước khi triển khai
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml --check --diff --limit linux
```

`--check` và `--diff` có thể cần bảo vệ thông tin bí mật: những task render tệp có mật khẩu, token hoặc dữ liệu nhạy cảm không nên để lộ qua output CI. Dùng Ansible Vault hoặc cơ chế secrets được phê duyệt, và đặt `no_log: true` cho task phù hợp; lưu ý `no_log` cũng làm giảm khả năng quan sát khi gỡ lỗi.

Trong pipeline nghiêm ngặt hơn, nên chuẩn hóa toàn bộ **Execution Environment**, gồm phiên bản `ansible-core`, collections, thư viện Python cần cho plugins và image digest. `requirements.yml` chỉ quản lý phần collection; nó **không ghim thay thế** phiên bản Ansible engine hay toàn bộ Python dependencies của controller. Các dependency chạy trên managed node cũng phải được chuẩn bị đúng nơi thực thi.

## 10. Chẩn đoán lỗi đường dẫn và phiên bản

| Dấu hiệu | Khả năng thường gặp | Kiểm tra / hướng xử lý |
|---|---|---|
| `couldn't resolve module/action` | Collection chưa cài hoặc root cài không nằm trong search path | Kiểm tra `ansible-galaxy collection list -p`, `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, FQCN và `ansible-doc` |
| Cài thành công nhưng chạy vẫn nhận bản cũ | Có bản khác trên search path; môi trường dùng config khác; cài vào root không mong muốn | Xem `ansible --version`, `ansible-config dump`, liệt kê collection theo từng root; cô lập root |
| Người A chạy được, CI thất bại | `requirements.yml`/root/version khác hoặc CI dùng `ansible-core` khác | Cài trong môi trường mới từ cùng dependencies và ghim engine phù hợp |
| Install báo không thỏa dependency | Các ràng buộc version trong đồ thị phụ thuộc mâu thuẫn | Tìm tập phiên bản tương thích; nếu không có, tách environment |
| Cảnh báo `requires_ansible` | Collection yêu cầu phiên bản `ansible-core` ngoài phạm vi được hỗ trợ | Xem metadata/release notes và chọn cặp phiên bản phù hợp, không bỏ qua cảnh báo |
| Module có tên ngắn nhưng chạy sai plugin | Search order của `collections:` hoặc plugin trùng tên | Dùng FQCN của module; với plugin Jinja2 như lookup/filter càng cần ghi rõ FQCN |
| `ansible.cfg` dường như bị bỏ qua | Đang chạy khác CWD, `ANSIBLE_CONFIG` ghi đè, hoặc CWD có quyền ghi không an toàn | Kiểm tra đường dẫn config qua `ansible --version` và các biến môi trường |
| Cài bằng `-p` nhưng Ansible cảnh báo đường dẫn | Root đích cài không nằm trong paths được cấu hình | Đồng bộ `-p ./collections` với `[defaults] collections_path = ./collections` |

### Checklist trước khi chấp nhận thay đổi phiên bản

- [ ] Đã chọn phiên bản `ansible-core` phù hợp với `requires_ansible` của collection và các collection phụ thuộc.
- [ ] `requirements.yml` ghi rõ các collection chính, nguồn tin cậy và phiên bản đã kiểm thử.
- [ ] Việc cài đặt diễn ra trong root riêng hoặc Execution Environment có thể tái tạo.
- [ ] `ansible-config dump` và `ansible-galaxy collection list` phản ánh đúng root và bản dự kiến.
- [ ] Playbook/role tham chiếu module bằng FQCN để tránh xung đột tên.
- [ ] Đã chạy syntax check, check mode/diff phù hợp, và thử nghiệm trên tập máy giới hạn.
- [ ] Đã ghi nhận phiên bản môi trường để có thể quay lại bản trước khi rollout gặp sự cố.

## 11. Bài tập thực hành

**Bài 1 — Tạo project riêng cho collection**

Tạo một thư mục thử nghiệm có `ansible.cfg` với `collections_path = ./collections` và `requirements.yml` ghim `ansible.posix` `2.1.0`. Chạy `ansible-galaxy collection install -r requirements.yml -p ./collections`, sau đó tự xác minh cấu trúc `collections/ansible_collections/ansible/posix` và kết quả `ansible-galaxy collection list -p ./collections`.

**Bài 2 — Phát hiện nguồn nạp plugin**

Trong thư mục dự án, chạy `ansible --version`, `ansible-config dump --only-changed` và `ansible-doc -t module ansible.posix.sysctl`. Giải thích vai trò của ba lệnh: kiểm tra engine/config, đường dẫn cài hiệu lực và khả năng tìm thấy module. Thử sửa `ANSIBLE_COLLECTIONS_PATH` trỏ sang một root riêng **khác** trong shell thử nghiệm, rồi quan sát sự khác biệt. Sau khi thử, hoàn nguyên biến môi trường.

**Bài 3 — Mô phỏng xung đột giữa hai dự án**

Tạo `project-a` và `project-b`, mỗi dự án có một `ansible.cfg`, một `requirements.yml` và thư mục `collections/` riêng. Chọn hai phiên bản `ansible.posix` khác nhau nhưng phù hợp với `ansible-core` của máy thử nghiệm. Cài từng dự án, đối chiếu `ansible-galaxy collection list -p` và giải thích vì sao mỗi pipeline phải nạp đúng cấu hình của mình. Không cần chạy playbook có tác dụng thay đổi host để quan sát vấn đề phiên bản.

**Câu hỏi tự kiểm tra:** `requirements.yml` ghi `ansible.posix == 2.1.0`, nhưng khi chạy playbook lại dùng bản khác. Hãy nêu ba nguyên nhân có thể xảy ra.

*Gợi ý:* Bản mới chưa được cài thực sự vào root cần dùng; Ansible dùng root khác với root đã cài; hoặc cấu hình thực tế bị ghi đè bởi `ANSIBLE_CONFIG`/`ANSIBLE_COLLECTIONS_PATH`. Việc dùng FQCN sẽ không tự sửa được ba nguyên nhân này.

## Tài liệu tham khảo chính thức

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): cách cài bằng Galaxy, `-p`, thư mục cạnh playbook, requirements và ràng buộc phiên bản.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, thứ tự cấu hình và `requires_ansible` mismatch.
- [Ansible — Using collections in a playbook](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html): FQCN, `collections:` và phạm vi tìm kiếm trong role.
- [Ansible — ansible.posix repository](https://github.com/ansible-collections/ansible.posix): các phiên bản, yêu cầu tương thích và ví dụ plugin của collection.
