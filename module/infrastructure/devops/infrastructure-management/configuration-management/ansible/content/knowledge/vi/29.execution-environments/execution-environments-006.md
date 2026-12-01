# Chạy playbook hoặc kiểm tra inventory bằng `ansible-navigator`

## 1. `ansible-navigator` giải quyết vấn đề gì?

Trong quản lý cấu hình hạ tầng bằng Ansible, một playbook không chỉ phụ thuộc vào file YAML. Nó còn cần đúng `ansible-core`, collections, connection plugins, Python SDK, thư viện hệ thống, inventory và secrets. Khi cùng playbook được chạy từ laptop, CI runner hoặc máy điều khiển vận hành, sự khác biệt giữa các môi trường đó có thể khiến kết quả thay đổi.

**`ansible-navigator`** cung cấp một giao diện dòng lệnh và **giao diện văn bản tương tác (TUI)** để chạy playbook, duyệt inventory, xem tài liệu plugin, xem collections và phân tích kết quả Ansible. Navigator có thể điều khiển Ansible chạy **bên trong Execution Environment (EE)** — container image đóng gói Ansible và các dependencies — hoặc chạy bằng Ansible được cài trực tiếp trên máy điều khiển.

Hai thao tác trung tâm của bài học:

```bash
# Tương ứng ansible-playbook: chạy một playbook
ansible-navigator run playbooks/check.yml -i inventories/lab/hosts.yml

# Tương ứng ansible-inventory: xem một inventory
ansible-navigator inventory -i inventories/lab/hosts.yml
```

Sau bài học, bạn sẽ có thể:

- Chọn giữa **TUI (`interactive`)** để điều tra kết quả và **`stdout`** để ghi log hoặc chạy CI/CD.
- Chạy playbook bằng `ansible-navigator run` với inventory, check mode, diff và giới hạn host xác định.
- Kiểm tra inventory bằng `ansible-navigator inventory --graph`, `--list`, `--host` và so sánh với `--list-hosts` của playbook.
- Chạy cùng một playbook **trong EE** hoặc **không dùng EE**, nhận diện sự khác nhau về Python, collections, filesystem và localhost.
- Tổ chức cấu hình Navigator, bảo vệ secrets, ghi nhận artifacts và xử lý những lỗi thường gặp khi vận hành nhiều máy.

> **Giới hạn bài học:** Ví dụ thực hành dùng một inventory **lab chỉ kết nối local** và một playbook chỉ `assert`/`debug`, không thay đổi máy production. Muốn kết nối host thật cần chuẩn bị mạng, credentials và quyền truy cập phù hợp; kiểm tra inventory không đồng nghĩa được phép triển khai.

## 2. Phân biệt Navigator, Ansible và Execution Environment

```mermaid
flowchart TD
    A[Người dùng hoặc CI] --> B[ansible-navigator trên controller]
    B --> C{Dùng EE?}
    C -->|Có| D[Podman hoặc Docker chạy EE image]
    C -->|Không| E[Ansible và dependencies cài trên controller]
    D --> F[Đọc inventory và playbook]
    E --> F
    F --> G[Thực hiện module qua connection plugins]
    G --> H[localhost hoặc các host được quản lý]
```

| Thành phần | Chức năng | Điểm cần nhớ |
|---|---|---|
| `ansible-navigator` | Giao diện chạy/quan sát nội dung Ansible | Không tự thay thế playbook, inventory hoặc chính sách quyền truy cập |
| `ansible-core` | Engine và các module/plugin built-in | Phải có trong EE hoặc trên controller nếu tắt EE |
| Execution Environment | Container image chứa runtime Ansible, collections, Python/system dependencies | Image nào được chạy sẽ quyết định phần lớn môi trường thực thi |
| Podman/Docker | Container engine khởi chạy EE | Phải được cài và runner có quyền sử dụng |
| Inventory | Danh sách host, groups, host/group vars | Luôn chỉ rõ `-i` và xác minh tập host thực sự được chọn |
| Connection plugin | Cách module truy cập host | `local`, `ssh`, `winrm`, `network_cli`... cần đúng theo host |
| TUI/`stdout` | Hai cách xem đầu ra Navigator | **Không** quyết định quyền hay host được quản lý |

`ansible-navigator` **thường bật EE theo mặc định** và tự tìm container engine (thường ưu tiên Podman rồi Docker). Đây là hành vi đáng chú ý: máy cá nhân có `ansible-core` và collections đã cài nhưng Navigator vẫn có thể dùng **phiên bản khác nằm trong EE**, không phải phiên bản trên host. Khi tắt EE, điều ngược lại xảy ra: runtime của máy điều khiển sẽ được dùng.

### Một bảng đối chiếu lệnh

| Ansible CLI truyền thống | Giao diện Navigator | Công dụng |
|---|---|---|
| `ansible-playbook site.yml -i hosts.yml` | `ansible-navigator run site.yml -i hosts.yml` | Chạy playbook |
| `ansible-inventory -i hosts.yml --graph` | `ansible-navigator inventory -i hosts.yml --graph --mode stdout` | Xem cây nhóm và host |
| `ansible-inventory -i hosts.yml --list` | `ansible-navigator inventory -i hosts.yml --list --mode stdout` | Xem dữ liệu inventory dạng JSON |
| `ansible-config dump` | `ansible-navigator config dump --mode stdout` | Kiểm tra cấu hình Ansible có hiệu lực |
| `ansible-doc ansible.builtin.copy` | `ansible-navigator doc ansible.builtin.copy` | Xem tài liệu module |
| `ansible-galaxy collection list` | `ansible-navigator exec -- ansible-galaxy collection list` | Xem collections **bên trong EE** |

Các lệnh `inventory --list` hoặc `--host` có thể hiển thị hostvars nhạy cảm. Chỉ chạy và lưu đầu ra trong môi trường được cấp quyền, không coi kết quả là dữ liệu công khai.

## 3. Chuẩn bị controller trước khi thử Navigator

### 3.1. Yêu cầu cơ bản

Nếu chạy qua EE, cần:

1. Một hệ điều hành/ môi trường được Navigator hỗ trợ (ví dụ Linux hoặc Windows thông qua WSL2).
2. Python và `ansible-navigator` trên máy điều khiển.
3. **Podman hoặc Docker** có thể chạy container; lúc lấy EE image lần đầu thường cần quyền truy cập registry.
4. Một EE image phù hợp với playbook, chứa `ansible-core`, collections và libraries cần thiết.

Trong lab Linux có sẵn Python và container engine, có thể cài Navigator vào virtual environment riêng:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ansible-navigator

ansible-navigator --version
podman --version            # Nếu dùng Podman
# Hoặc: docker --version   # Nếu dùng Docker
```

Không cần cài `ansible-core` trực tiếp trên host để **chạy qua EE đã có Ansible**. Nhưng nếu dùng `--execution-environment false`, chính host phải có `ansible-core` và dependencies liên quan. Trong dự án thật, hãy **ghim phiên bản Navigator và image digest** đã kiểm thử thay vì cài `latest` không có kiểm soát.

### 3.2. Chọn image cho lab

Ansible Community cung cấp một số image EE dùng thử. Ví dụ từ tài liệu chính thức:

```text
ghcr.io/ansible-community/community-ee-minimal:latest
```

Image `community-ee-minimal` chủ yếu chứa `ansible-core`; `community-ee-base` có thêm một số collections. **Tag `latest` thích hợp để học nhưng không tạo tính tái lập nghiêm ngặt**: lần pull sau có thể cho ra nội dung mới. Trong CI/production, dùng một image nội bộ hoặc image có digest dạng `image@sha256:<digest-đã-xác-minh>` và ghi nhận phiên bản Ansible/collections trong image đó.

Ví dụ chạy một playbook lab với image cộng đồng sẽ xuất hiện ở mục 7. Không dùng image chưa được tin cậy để mount secrets hoặc SSH credentials production.

## 4. Xây dựng project mẫu để kiểm tra inventory và playbook

Giả sử đang đứng tại thư mục gốc `navigator-lab/`. Tạo cấu trúc:

```text
navigator-lab/
├── ansible-navigator.yml
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── playbooks/
│   └── check.yml
└── .gitignore
```

Ví dụ inventory chỉ chứa **một alias chạy local**:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    app:
      hosts:
        ee-lab-01:
          ansible_connection: local
```

Tệp biến môi trường thử nghiệm:

```yaml
# inventories/lab/group_vars/all.yml
---
lab_environment: lab
lab_listen_port: 18080
lab_feature_enabled: true
```

Vì `ansible_connection: local`, các task chạy trong **Ansible runtime đang được dùng**. Nếu bật EE, `local` là **bên trong container EE**, không phải máy developer nằm ngoài container. Đây là chi tiết rất quan trọng khi task đọc filesystem, phiên bản Python hoặc environment variables.

Không đưa địa chỉ IP production, mật khẩu hoặc SSH key vào inventory này. Các host cho development/staging/production cần có inventory và credential riêng; ví dụ lab chỉ phục vụ việc học cách chọn host và xem kết quả.

### 4.1. Playbook không làm thay đổi host thật

```yaml
# playbooks/check.yml
---
- name: Xác minh inventory lab trước khi thực thi automation
  hosts: app
  gather_facts: false
  become: false

  tasks:
    - name: Đảm bảo đang chọn đúng inventory chỉ có một host local
      ansible.builtin.assert:
        that:
          - inventory_hostname == 'ee-lab-01'
          - ansible_connection == 'local'
          - groups['app'] | length == 1
          - lab_environment == 'lab'
          - lab_listen_port | int == 18080
          - lab_feature_enabled | bool
        fail_msg: 'Inventory hoặc biến lab không đúng dữ liệu dự kiến'

    - name: Báo thông tin có thể công khai của lab
      ansible.builtin.debug:
        msg: >-
          Đang kiểm tra {{ inventory_hostname }},
          môi trường={{ lab_environment }},
          port={{ lab_listen_port }}
```

Playbook sử dụng `assert` và `debug`, không cài package hay chỉnh sửa dịch vụ. Điều kiện `groups['app'] | length == 1` hữu ích cho lab nhưng **không phải biện pháp phân quyền**: người sửa được playbook hoặc chọn inventory khác có thể sửa/bỏ điều kiện. Trong hệ thống thật, vẫn cần cơ chế giới hạn credentials và phê duyệt job riêng.

### 4.2. `ansible.cfg` tối thiểu

```ini
# ansible.cfg
[defaults]
retry_files_enabled = False
host_key_checking = True
```

Vì ví dụ truyền `-i` trong mọi lệnh nên không cần thiết lập inventory mặc định. Với môi trường thật, **đừng để production là inventory mặc định** của lệnh dùng để kiểm thử. Khi chạy trong EE, hãy đặt `ansible.cfg` ở root project được Navigator mount hoặc chỉ rõ và mount file config khác theo hướng dẫn.

## 5. Cấu hình `ansible-navigator.yml` cho project

Navigator tìm file cấu hình tại đường dẫn được chỉ rõ bởi `ANSIBLE_NAVIGATOR_CONFIG`, rồi đến file **`ansible-navigator.yml`/`.yaml`/`.json` trong thư mục làm việc**, hoặc file có **dấu chấm ở đầu tên** trong thư mục home. Tệp project **không** mang tên `.ansible-navigator.yml`.

```yaml
# ansible-navigator.yml
---
ansible-navigator:
  mode: stdout
  execution-environment:
    enabled: true
    container-engine: auto
    image: ghcr.io/ansible-community/community-ee-minimal:latest
    pull:
      policy: missing
  playbook-artifact:
    enable: false
```

Giải thích:

| Thuộc tính | Ý nghĩa |
|---|---|
| `mode: stdout` | Dùng đầu ra văn bản có thể lưu trong log CI |
| `execution-environment.enabled: true` | Chạy Ansible bên trong container EE |
| `container-engine: auto` | Tự phát hiện Podman/Docker khả dụng |
| `image: ...` | Chỉ định image EE; bản lab dùng tag `latest` |
| `pull.policy: missing` | Chỉ tải image khi chưa có bản local |
| `playbook-artifact.enable: false` | Không tự sinh artifact JSON trong lab để tránh file rác |

Đặt `playbook-artifact.enable: true` nếu cần lưu trạng thái từng task để xem lại; khi đó nên chỉ định thư mục artifact an toàn, chính sách giữ/xóa và không đưa secret vào file đó. Trong lab này, các task không có secrets nên bật artifact để thử cũng được.

Kiểm tra settings hiệu lực, vì biến môi trường và CLI có thể **ghi đè** file project:

```bash
# Chạy từ root navigator-lab/
ansible-navigator settings --effective
ansible-navigator settings --sources
```

Thứ tự ưu tiên thường là mặc định nội bộ → settings file → `ANSIBLE_NAVIGATOR_*` → tham số CLI → lệnh tương tác trong TUI. Một biến như `ANSIBLE_NAVIGATOR_EXECUTION_ENVIRONMENT_IMAGE` có thể khiến Navigator dùng image khác với tệp YAML. Kiểm tra settings thực tế khi máy dev và CI có kết quả không giống nhau.

### 5.1. Khi nào dùng file cấu hình, khi nào dùng CLI?

File project là nơi định nghĩa **mặc định ổn định và có review**. CLI phù hợp khi đang debug hoặc cần ghi đè có chủ đích. Ví dụ:

```bash
# Ghi đè mode stdout thành TUI cho buổi điều tra
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --mode interactive

# Ghi đè image chỉ cho một lần chạy lab
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --execution-environment-image ghcr.io/ansible-community/community-ee-minimal:latest \
  --mode stdout --graph
```

Nếu CI đòi tái lập, không nên dựa vào việc mỗi thành viên tự nhớ đặt `--execution-environment-image` khác nhau. Hãy ghi image digest vào cấu hình hoặc dùng environment variable được pipeline kiểm soát và ghi nhận trong log đã biên tập an toàn.

## 6. Kiểm tra inventory bằng `ansible-navigator inventory`

Đây là bước nên chạy **trước mọi lần deploy**, vì muốn thay đổi hạ tầng nhất quán thì trước hết phải biết chính xác những máy nào được chọn.

### 6.1. Xem cây nhóm và các host

```bash
ansible-navigator inventory \
  -i inventories/lab/hosts.yml \
  --graph --mode stdout
```

Kết quả có ý nghĩa tương tự:

```text
@all:
  |--@ungrouped:
  |--@app:
  |  |--ee-lab-01
```

Đây là **output minh họa**. Cấu trúc và khoảng trắng có thể khác giữa phiên bản công cụ, nhưng phải có đúng nhóm `app` với alias `ee-lab-01`. `--graph` là kiểm tra dễ đọc và thường không hiển thị đầy đủ hostvars.

### 6.2. Xem dữ liệu inventory ở dạng đầy đủ

```bash
ansible-navigator inventory \
  -i inventories/lab/hosts.yml \
  --list --mode stdout
```

Kết quả JSON có thông tin nhóm, host và các hostvars như `ansible_connection`, `lab_environment`, `lab_listen_port`. Có thể lọc, phân tích trong CI để xác nhận số lượng host và giá trị không nhạy cảm. **Không upload nguyên JSON của inventory production lên artifact công khai**: `--list` có thể chứa tài khoản, hostnames nội bộ hoặc secret trong hostvars.

### 6.3. Xem biến của một host

```bash
ansible-navigator inventory \
  -i inventories/lab/hosts.yml \
  --host ee-lab-01 --mode stdout
```

`--host` phù hợp để xác nhận giá trị biến cuối của một host, từ đó phát hiện sai nguồn `group_vars`/`host_vars` hoặc giá trị bị ghi đè. Với inventory lab, nên thấy `ansible_connection: local`, `lab_environment: lab` và `lab_listen_port: 18080`.

Nếu kết quả thiếu các biến này, kiểm tra đường dẫn `inventories/lab/group_vars/all.yml`, tên biến và file inventory đang dùng. Nếu output chứa biến bí mật ngoài mong đợi, **dừng việc ghi log/đăng artifact** và rà soát cách quản lý secrets.

### 6.4. Mở TUI để khám phá inventory

```bash
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --mode interactive
```

Trong TUI, dùng `Enter` hoặc phím số được hiển thị để đi sâu vào nhóm/host, `Esc` để quay lại, `/` để lọc và `:help` để xem hướng dẫn. Bạn có thể dùng `:inventory <path>` để mở nguồn inventory khác trong phiên tương tác. Chỉ làm việc này trên môi trường có quyền đọc nguồn tương ứng, không coi TUI là một vùng an toàn đặc biệt khi xem secrets.

## 7. Chạy playbook bằng `ansible-navigator run`

### 7.1. Chạy trực tiếp và xem kết quả dạng stdout

Từ root của `navigator-lab/`:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout
```

Theo cấu hình ở mục 5, Navigator khởi chạy EE image, nạp playbook/inventory từ project và thực thi hai task `assert`/`debug`. Kết quả thành công thường có `ok` cho các task và recap với `failed=0`. **Đừng coi kết quả lab thành công là bằng chứng có quyền triển khai production**: trong ví dụ không có kết nối SSH, WinRM hay dịch vụ thật.

Nếu image chưa được tải trước đó, `pull.policy: missing` cho phép tải từ registry. Với image nội bộ/digest, phải đảm bảo runner có quyền registry và đã được phê duyệt nguồn image.

### 7.2. Xem kết quả ở chế độ tương tác

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode interactive
```

TUI hiển thị playbook, play, kết quả theo host và task; có thể đi sâu để quan sát thông tin task. Những thao tác thường dùng:

| Phím/lệnh | Tác dụng |
|---|---|
| `Enter`, số của mục | Đi sâu vào mục đang hiển thị |
| `Esc` hoặc `:back` | Quay về cấp trước |
| `/` hoặc `:filter` | Lọc kết quả |
| `:help` | Xem danh sách lệnh và phím tắt |
| `:log` | Xem log Navigator |
| `:quit` | Thoát phiên |
| `:rr` | Chạy lại playbook gần nhất (khi có chủ đích) |

**Cẩn thận với `:rr`:** trên playbook thay đổi hạ tầng thật, chạy lại có thể kích hoạt tác vụ ngoài mong đợi. Chỉ dùng khi rõ playbook, inventory, biến và quyền đang có hiệu lực.

### 7.3. Kiểm tra danh sách máy đích trước khi chạy

`ansible-navigator inventory --graph` cho biết **inventory chứa gì**; nó chưa cho biết playbook với `hosts: ...`, `--limit`, `when` và pattern sẽ nhắm đến tập host nào. Vì vậy hãy xem thêm `--list-hosts`:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout -- --list-hosts
```

Trong CLI Navigator, dấu **`--`** phân tách phần tùy chọn Navigator với **tham số truyền trực tiếp cho `ansible-playbook`**. Với lệnh `--list-hosts`, nội dung này chỉ in tập host được chọn cho các play và không áp dụng thay đổi. Trong ví dụ lab, chỉ một alias `ee-lab-01` được chọn.

### 7.4. Kiểm tra cú pháp trước khi thực thi

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout -- --syntax-check
```

`--syntax-check` giúp phát hiện lỗi cú pháp, cấu trúc hoặc một số vấn đề khi load nội dung Ansible. Nó **không thực thi toàn bộ logic** và không chứng minh task sẽ chạy thành công trên hệ điều hành đích. Kết hợp với `yamllint`, `ansible-lint`, test lab và kiểm thử tích hợp nếu dự án yêu cầu.

### 7.5. Dự đoán thay đổi và giới hạn host

Với playbook thực sự có task thay đổi được module hỗ trợ, dùng:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout \
  --check --diff --limit ee-lab-01
```

`--check` mô phỏng trạng thái, `--diff` giúp thấy khác biệt trước/sau nếu module hỗ trợ, và `--limit` chỉ **thu hẹp** tập host đã chọn từ `-i`. Trong playbook lab gồm `assert`/`debug`, không có thay đổi để hiển thị ở diff; ví dụ chỉ minh họa cú pháp. Với config chứa secret, `--diff` có thể làm lộ dữ liệu: đặt `no_log: true` và/hoặc `diff: false` trên task nhạy cảm, giới hạn quyền xem output.

**Không nhầm `--limit` với lựa chọn môi trường:** Nếu `-i` trỏ production, `--limit app` vẫn chọn các host app của production. Luôn xác minh file inventory trước, rồi mới giới hạn máy hoặc batch triển khai.

## 8. Chạy Navigator không dùng EE

Trong môi trường không có container engine, hoặc khi đang kiểm tra một cài đặt `ansible-core` trên controller, có thể tắt EE rõ ràng:

```bash
# Chỉ hoạt động khi máy controller đã cài ansible-core/collections cần thiết
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --execution-environment false --graph --mode stdout

ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --execution-environment false --mode stdout
```

Khi tắt EE, việc cài `ansible-navigator` **không đảm bảo** đã có `ansible-core`, collections, SDK của plugin. Cần chuẩn bị một virtual environment hoặc cấu hình hệ thống phù hợp:

```bash
# Chỉ là ví dụ môi trường phát triển; dự án thật cần ghim version
python -m pip install ansible-core
ansible --version
ansible-galaxy collection list
```

So sánh hai chế độ:

| Tiêu chí | `--execution-environment true` | `--execution-environment false` |
|---|---|---|
| Runtime Ansible | Trong image EE | Trong Python/environment của host controller |
| Container engine | Cần Podman/Docker phù hợp | Không cần container engine |
| Collections | Chủ yếu theo nội dung image và paths được mount | Theo cài đặt và paths của controller |
| File `localhost` nhìn thấy | Filesystem của container (cộng mount) | Filesystem host controller |
| Thư viện Python cho modules/plugins | Theo môi trường trong EE | Theo môi trường Python host |
| Tái lập cho CI/CD | Tốt khi image/digest và dữ liệu đầu vào được kiểm soát | Phụ thuộc việc lock dependencies và kiểm soát host |

Một lỗi khó phát hiện là **cài collection lên host nhưng vẫn chạy qua EE**, khiến Navigator không tìm được plugin. Cài thêm Python SDK lên host cũng không sửa được lỗi thư viện thiếu **trong EE**. Hãy dùng `ansible-navigator collections`, `images`, `config` hoặc `exec` để xem đúng môi trường đang thực thi.

## 9. Kiểm tra nội dung EE, cấu hình và collections

Một số lệnh hỗ trợ điều tra mà không chạy playbook:

```bash
# Xem các image có thể sử dụng trong môi trường container
ansible-navigator images --mode stdout

# Xem collection có trong runtime mà Navigator sử dụng
ansible-navigator collections --mode stdout

# Xem Ansible config đang có hiệu lực bên trong runtime
ansible-navigator config dump --mode stdout

# Xem tài liệu của một module builtin
ansible-navigator doc ansible.builtin.debug --mode stdout

# Kiểm tra thông tin phiên bản Ansible từ bên trong EE
ansible-navigator exec --mode stdout -- ansible --version
```

`exec` chạy command **trong EE**, không nên dùng để chạy shell script không tin cậy hoặc in environment chứa secrets. Nếu đang tắt EE, `exec` không phải phương thức tương đương để chạy trong host; muốn xem môi trường local, dùng các lệnh `ansible --version`, `ansible-galaxy collection list` trực tiếp ở controller.

### Collection và đường dẫn khi ở trong EE

Đường dẫn project được Navigator mount phục vụ đọc playbook/inventory trong EE, nhưng **không phải mọi đường dẫn trên host đều tồn tại trong container**. Khi role/collection/custom plugin nằm ngoài project hoặc file `ansible.cfg` trỏ tới một path tuyệt đối của host, container có thể không nhìn thấy và playbook sẽ thất bại. Có ba cách thường dùng:

1. Đóng gói collection, role và Python dependencies vào EE đã được xây và kiểm thử.
2. Đặt những file cần thiết dưới project được Navigator mount và dùng đường dẫn được kiểm tra từ EE.
3. Cấu hình volume mounts được cấp phép cho tài nguyên thực sự cần từ ngoài project, với quyền đọc/ghi tối thiểu.

Với production, ưu tiên image EE đã ghim digest và có nội dung nhất quán; không cài package từ mạng động mỗi lần `run`. Cách này giúp CI và controller khác nhau có thể dùng cùng bộ module và SDK.

## 10. Quản lý artifacts và xem lại một phiên chạy

Navigator có thể tạo **playbook artifact JSON** chứa diễn tiến các play, task, host và output. Artifacts giúp review kết quả sau khi playbook hoàn thành hoặc trao đổi log giữa nhóm, nhưng không phải mọi loại dữ liệu đều an toàn để công khai.

Để bật artifact cho một lần chạy **lab không có secret**:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout \
  --playbook-artifact-enable true
```

File artifact thường được tạo cạnh playbook với tên chứa timestamp, theo chính sách hiện hành. Có thể dùng đường dẫn được ghi trong output hoặc file cấu hình để tìm đúng artifact của lần chạy. Để mở lại:

```bash
# Thay bằng đường dẫn file JSON thực sự do Navigator đã sinh
ansible-navigator replay path/to/actual-artifact.json
```

Lệnh `replay` **đọc artifact** để phân tích; nó không chạy lại playbook. Trong TUI, có thể dùng `:replay <path>` để mở và xem các task. Điều này khác với `:rr`, là **chạy lại playbook**.

**Bảo vệ artifact:** tệp có thể chứa thông tin hệ thống, biến đã debug, task results và đôi khi secrets nếu playbook/log được viết không cẩn thận. Với pipeline chỉ cần pass/fail, có thể giữ `playbook-artifact.enable: false`; nếu cần audit thì chỉ lưu vào vùng có quyền phù hợp, đặt retention và quy trình xóa. `no_log: true` giảm rủi ro lộ secrets trong task result nhưng không thay thế việc đánh giá callback/plugins và mọi điểm ghi log.

## 11. Secrets, Vault, SSH và quyền truy cập thiết bị thật

Khi chuyển từ lab local sang nhiều host Linux/Windows/network, Navigator phải được cấp đúng credentials. Một EE không mặc nhiên mang theo mọi biến môi trường, file Vault hoặc file bên ngoài project của host controller.

### 11.1. Dùng Vault hoặc secret manager

Trong inventory/playbook thật, bí mật nên được lưu mã hóa bằng **Ansible Vault** hoặc lấy từ secret manager; không đặt vào `-e db_password=...` trên command line. Nếu playbook cần nhập password tương tác, Navigator có tùy chọn `--enable-prompts`, theo tài liệu hiện hành sẽ **chuyển sang stdout** và **vô hiệu hóa tạo playbook artifacts** để xử lý prompt.

```bash
# Cú pháp minh họa, chỉ dùng trên inventory lab/staging được cấp phép
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --enable-prompts --mode stdout \
  -- --ask-vault-pass
```

Đoạn trên cần file `playbooks/site.yml`, inventory staging và credentials **thực sự được cấp quyền**; không phải phần của lab local ở mục 4. Với job CI không tương tác, thường cung cấp khóa giải mã qua secret manager/credential injection hoặc file/command được mount an toàn vào EE thay cho prompt. Tuyệt đối không commit password file vào Git hoặc bật verbose để in secrets.

### 11.2. SSH keys và volume mounts

Navigator hỗ trợ chuyển tiếp SSH agent và mount thông tin SSH theo chính sách runtime, nhưng cần kiểm tra bản Navigator/engine và quyền của runner. Nếu playbook dùng SSH key bên ngoài project, secret file hoặc custom CA, hãy thiết kế mounts với quyền tối thiểu và **xác minh đường dẫn bên trong container**, không tắt xác minh host key/TLS để vượt lỗi.

Khi truy cập hệ thống sản xuất, không mount toàn bộ thư mục home hay secret store vào EE nếu chỉ cần một khóa. Container image và code có quyền đọc mount có thể truy cập dữ liệu đó. Cần tách job dev/staging/production, dùng credentials riêng và tuân thủ quy trình phê duyệt.

### 11.3. Chạy kiểm tra trước khi thay đổi thật

Một chuỗi có ý nghĩa khi đã có inventory staging:

```bash
# Xem host được inventory nạp
ansible-navigator inventory -i inventories/staging/hosts.yml \
  --graph --mode stdout

# Xem playbook sẽ nhắm host nào
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout -- --list-hosts

# Kiểm tra cấu trúc playbook
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout -- --syntax-check

# Dự đoán thay đổi trên một nhóm nhỏ đã chọn
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout --check --diff --limit app
```

Thực thi những lệnh này chỉ khi đã có project, credentials và quyền phù hợp; `--check` vẫn có thể kết nối tới host thật và một số module không hỗ trợ đầy đủ. Với production phải có approval và rollback/health check, không tự động chạy thật chỉ vì syntax check đã pass.

## 12. Quy trình CI/CD dùng `ansible-navigator`

Chế độ `stdout` phù hợp cho pipeline vì có output văn bản và mã thoát để job đánh giá. Một pipeline lab **chỉ đọc inventory và chạy task vô hại** có thể theo luồng:

```mermaid
flowchart TD
    A[Checkout một commit] --> B[Chuẩn bị Navigator và image EE đã xác minh]
    B --> C[Đọc settings và thông tin image]
    C --> D[Kiểm tra inventory lab bằng graph]
    D --> E[Kiểm tra list-hosts]
    E --> F[Syntax check playbook]
    F --> G[Chạy playbook assert và debug]
    G --> H{Kết quả có failed=0?}
    H -->|Không| I[Fail job và điều tra]
    H -->|Có| J[Cho phép bước kiểm thử tích hợp riêng]
```

Ví dụ script Linux/CI từ root `navigator-lab` sau khi Navigator và engine đã được cài, image đã được phê duyệt:

```bash
#!/usr/bin/env bash
set -euo pipefail

INVENTORY='inventories/lab/hosts.yml'
PLAYBOOK='playbooks/check.yml'

# Chỉ đọc dữ liệu và kiểm tra trước khi chạy playbook
ansible-navigator settings --effective
ansible-navigator inventory -i "$INVENTORY" --graph --mode stdout
ansible-navigator run "$PLAYBOOK" -i "$INVENTORY" \
  --mode stdout -- --list-hosts
ansible-navigator run "$PLAYBOOK" -i "$INVENTORY" \
  --mode stdout -- --syntax-check

# Playbook lab chỉ có assert/debug và không dùng become
ansible-navigator run "$PLAYBOOK" -i "$INVENTORY" --mode stdout
```

Script này vẫn cần kiểm tra **đường dẫn làm việc** và cấu hình Navigator thực tế: nếu `ANSIBLE_NAVIGATOR_CONFIG` trỏ tới file khác, hoặc image đã bị thay qua environment variable, kết quả có thể không như dự kiến. Trong pipeline nghiêm ngặt, dùng image **digest**, khóa phiên bản Navigator/engine và ghi lại các versions/collections từ chính EE. Không dùng `--pull-policy always` với tag không bất biến nếu mục tiêu là tái lập chính xác.

Thêm quality gate `yamllint`, `ansible-lint`, test role trên staging và check mode khi hệ thống yêu cầu. `ansible-navigator` là công cụ thực thi và quan sát, **không thay thế toàn bộ quy trình kiểm thử phần mềm hay chính sách thay đổi hạ tầng**.

## 13. Lỗi thường gặp khi dùng `ansible-navigator`

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| `ansible-navigator: command not found` | Chưa cài Navigator hoặc virtual environment chưa được kích hoạt | Cài trong venv và kiểm tra `ansible-navigator --version` |
| Không tìm thấy Podman/Docker | EE bật nhưng container engine chưa có/không truy cập được | Cài và cấu hình engine; hoặc dùng `--execution-environment false` khi host có Ansible và dependencies |
| Image không pull được | Sai image, registry hạn chế mạng, chưa login hoặc policy `never` | Kiểm tra reference, quyền registry, pull policy và image được phê duyệt |
| Playbook chạy `localhost` nhưng không thấy file trên host | `local` đang ở trong filesystem **EE container** | Đặt file dưới project mount, cấu hình mount có quyền hoặc tắt EE khi phù hợp |
| `couldn't resolve module/action` | Collection có trên host nhưng không có trong EE, hoặc paths khác | Xem `ansible-navigator collections`, `exec -- ansible-galaxy collection list`, image và cấu hình collection paths |
| `No inventory was parsed` hoặc không có host | Đường dẫn `-i` sai, file không được mount, plugin thiếu | Chạy `inventory --graph`, kiểm tra paths/EE/collection và cú pháp inventory |
| Playbook không thấy group vars | Sai thư mục `group_vars` hoặc inventory khác dự kiến | Kiểm tra `--host`, `--list`; đặt file vars cạnh inventory đúng quy ước |
| TUI báo lỗi trong CI | Terminal job không hỗ trợ giao diện tương tác | Dùng `--mode stdout` và không gọi các lệnh yêu cầu TTY |
| `--check` vẫn tác động mạng hoặc fail | Check mode không được module hỗ trợ đầy đủ hoặc vẫn cần kết nối | Dùng lab/staging, hiểu module và xác minh `--list-hosts` trước |
| `--list` in ra dữ liệu nhạy cảm | Hostvars chứa secrets hoặc connection details | Không lưu/in inventory JSON production vào log; dùng `--graph` khi chỉ cần danh sách nhóm |
| Kết quả dev và CI khác nhau | Image, config, Python, collections hoặc pull policy khác | Ghim image digest, versions, kiểm tra `settings --sources` và runtime bên trong EE |
| Nhiều artifact JSON xuất hiện | Navigator có thể tạo playbook artifact theo mặc định | Đặt `playbook-artifact.enable: false`, hoặc cấu hình thư mục và retention phù hợp |
| Thiếu password Vault trong EE | File/env chứa khóa không được mount hoặc không được chuyển vào container | Dùng secret injection/volume mount phù hợp quyền, `--enable-prompts` trong phiên tương tác hoặc cơ chế quản lý khóa đã duyệt |

Khi cần chẩn đoán lỗi, hãy kiểm tra **bốn lớp theo thứ tự**: (1) file cấu hình Navigator, (2) image/runtime đang chạy, (3) inventory & biến được nạp, (4) playbook/module và quyền truy cập host. Cách này nhanh hơn việc đổi tùy tiện các tham số cho tới khi task hết báo lỗi.

## 14. Bài tập thực hành

### Bài 1 — Dựng lab và xem hai góc nhìn inventory

Tạo cây thư mục mục 4. Chạy `ansible-navigator inventory -i inventories/lab/hosts.yml --graph --mode stdout`, rồi `--host ee-lab-01 --mode stdout`. Giải thích sự khác biệt giữa **cây nhóm/host** và **bộ biến hiệu lực của một host**. Xác nhận alias `ee-lab-01`, `ansible_connection: local`, `lab_environment: lab`.

### Bài 2 — Chạy playbook bằng stdout và TUI

Chạy `playbooks/check.yml` với `--mode stdout`; ghi lại số task `ok` và `failed`. Chạy lại với `--mode interactive`, sử dụng `Enter`/`Esc`/`:help` để xem kết quả chi tiết. Giải thích tại sao CI phù hợp stdout hơn TUI và tại sao cả hai chế độ vẫn chọn **cùng inventory**.

### Bài 3 — Phát hiện lệnh chọn nhầm máy

Cho lệnh:

```bash
ansible-navigator run playbooks/site.yml \
  -i inventories/production/hosts.yml \
  --mode stdout --check --limit app
```

Hãy trả lời: môi trường nào đang được chọn? `--limit app` có chuyển sang lab không? Bước nào cần thực hiện **trước** khi dùng lệnh trên?

**Gợi ý:** `-i` vẫn chọn **production**; `--limit` chỉ thu hẹp host trong production. Trước tiên phải xác minh quyền truy cập, inventory bằng `--graph`, playbook bằng `--list-hosts` và chính sách phê duyệt. Không coi `--check` là cơ chế bảo vệ tuyệt đối.

### Bài 4 — So sánh EE với chạy local

Trên môi trường lab được phép, dùng image EE cộng đồng, sau đó thử cùng playbook với `--execution-environment false` **sau khi đã cài ansible-core trên controller**. Dùng `ansible-navigator config dump`, `collections` và `ansible --version` tương ứng để xác định runtime/collections đến từ đâu. Giải thích vì sao một collection có trên laptop nhưng không nhất thiết có trong EE.

### Bài 5 — Xây dựng quy trình kiểm tra đầu vào cho CI

Thiết kế một job kiểm tra inventory và playbook staging gồm các bước: pin image digest, kiểm tra config hiệu lực, kiểm tra `--graph`, `--list-hosts`, syntax check, `--check --diff` trên một host đã được cấp quyền, sau đó lưu báo cáo không chứa secrets. Nêu rõ khi nào bắt buộc chờ phê duyệt trước khi chạy thật.

## 15. Checklist trước khi dùng Navigator cho triển khai nhiều máy

- [ ] Đã biết `ansible-navigator` chạy qua EE hay runtime trên controller; không nhầm lẫn phiên bản Ansible.
- [ ] EE image, `ansible-core`, collections và Python/system dependencies được lựa chọn và kiểm thử cùng nhau.
- [ ] Image của CI/production được ghim bằng digest đáng tin cậy, không dựa vào tag `latest` đang thay đổi.
- [ ] `ansible-navigator.yml` được review; settings hiệu lực và nguồn ghi đè đã được kiểm tra.
- [ ] Chạy `inventory --graph` và `run -- --list-hosts` với **đúng một inventory môi trường**.
- [ ] Biết rõ `ansible_connection: local` trong EE chạy **bên trong container**, không phải host ngoài container.
- [ ] Có syntax check, lint, check mode và bài thử nghiệm phù hợp trước khi triển khai thật.
- [ ] `--diff`, `inventory --list`, `--host`, TUI và playbook artifacts không làm lộ secrets ra log hoặc hệ thống không được cấp quyền.
- [ ] Credentials, SSH keys, Vault IDs và mounts có quyền tối thiểu, tách biệt giữa lab/staging/production.
- [ ] Production có quy trình phê duyệt, rollout theo batch, health check và rollback; không dựa vào Navigator để thay thế chính sách an toàn.

## Tài liệu tham khảo chính thức

- [Ansible Navigator — Trang giới thiệu và lệnh mẫu](https://github.com/ansible/ansible-navigator): các chế độ TUI/stdout, subcommands `run`, `inventory`, `config`, `collections` và EE.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): tên file config, thứ tự nạp và các tùy chọn EE, inventory, artifacts.
- [Ansible Navigator — Subcommands](https://docs.ansible.com/projects/navigator/subcommands/): ánh xạ `ansible-playbook`/`ansible-inventory` sang `run`/`inventory`.
- [Ansible Developer Tools — Navigator reference](https://ansible.github.io/vscode-ansible/python-tools/ansible-navigator/reference/): `--graph`, `--host`, check/diff, passthrough `--`, phím TUI và quản lý secrets/volume mounts.
- [Ansible — Running an Execution Environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): chạy playbook local/remote qua EE và lưu ý về `localhost`.
- [Ansible — Community EE images](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_community_ee_image.html): hình ảnh `community-ee-minimal` và `community-ee-base` để thử nghiệm.
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn mô phỏng và nguy cơ lộ thông tin qua diff.
