# Kiểm kê ansible-core, Python, collections và plugin đang sử dụng

Trước khi nâng cấp Ansible, câu hỏi đầu tiên không phải “cài phiên bản mới nhất bằng lệnh nào?” mà là **“hệ thống hiện đang chạy những thành phần nào, từ nguồn nào, ở đâu và dùng vào việc gì?”**. Cùng một repository playbook có thể chạy thành công trên laptop nhưng thất bại trong CI hoặc AWX vì Python khác phiên bản, collection ở đường dẫn khác, connection plugin bị đổi hoặc execution environment (EE) chưa có dependency cần thiết. Nếu chưa lập bản kiểm kê, việc nâng cấp dễ trở thành thử–sai trực tiếp trên hạ tầng.

Bài thuộc chương **Nâng cấp** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung kết nối inventory, kết nối, playbook, modules, Jinja2, roles, collections, Ansible Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán. Trọng tâm là tạo một **baseline có thể kiểm chứng** cho `ansible-core`, Python, collections và các loại plugin đang thực sự được dùng, rồi sử dụng baseline ấy để đánh giá nâng cấp và phát hiện sai lệch giữa các môi trường.

> **Nguyên tắc:** Phải tách **“đang cài”**, **“có thể được Ansible tìm thấy”**, **“được mã nguồn tham chiếu”** và **“đã thực sự được nạp/chạy trong một job”**. Bốn trạng thái này không đồng nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định đúng `ansible-core`, Python executable, virtual environment, file `ansible.cfg` và collection paths của **môi trường thực thi thật**.
- Phân biệt `ansible-core` với gói cộng đồng `ansible` và với các Ansible collections.
- Lập danh sách collections đã cài cùng **phiên bản và vị trí cài đặt**, sau đó xác định collection nào thực sự cần cho project.
- Phân loại và tra cứu các plugin **module/action, connection, inventory, callback, lookup, filter, test, strategy, cache, become và vars**.
- Dùng `ansible-doc` và `ansible-config` để xác minh plugin FQCN, nguồn phân giải và các cấu hình liên quan.
- Kiểm tra Python ở **control node/EE** khác với Python trên **Linux managed node**; hiểu khác biệt với Windows hoặc thiết bị mạng.
- Viết manifest baseline không chứa bí mật, ghi lại dependency và ma trận tương thích trước nâng cấp.
- Chạy các bước xác minh an toàn, so sánh kết quả trước–sau, xác định lỗi và lên kế hoạch rollback.

## 2. Vì sao cần kiểm kê trước khi nâng cấp?

Nâng `ansible-core` hoặc một collection có thể ảnh hưởng tới nhiều lớp:

```mermaid
flowchart LR
    G["Git: Playbooks / Roles / Inventory"] --> R["Ansible Runtime<br/>Python + ansible-core"]
    R --> C["Collections + Plugins"]
    C --> D["Controller-side dependencies<br/>Python libraries + OS tools"]
    D --> N["Managed nodes / APIs<br/>Linux, Windows, Network, Cloud"]
    R --> N
```

| Thành phần thay đổi | Rủi ro thường gặp |
| --- | --- |
| `ansible-core` | Thay đổi Python support, plugin API, behavior của modules builtin, deprecations |
| Python trên controller | Package hoặc extension không tương thích, interpreter trong virtualenv khác |
| Collections | Module/plugin bị đổi tên, chuyển namespace, bỏ tham số, thêm dependency |
| Connection plugins | SSH, WinRM, NETCONF hoặc API authentication khác hành vi |
| Inventory plugins | Host/group được tạo khác, cache hoặc biến kết nối thay đổi |
| Filter/lookup plugins | Jinja2 expression hoặc dependency Python bị lỗi tại runtime |
| Callback/strategy plugins | Log, event, vòng chạy host/task hoặc CI output thay đổi |
| Python trên managed node | Module remote không chạy được dù controller vẫn khởi động |
| EE image hoặc AWX job | Job dùng image khác với môi trường laptop đã kiểm thử |

Ví dụ một role dùng `community.general.json_query`. Trên laptop, filter chạy được vì `community.general` và `jmespath` đã có. Trong EE mới, collection có thể được cài nhưng Python không có `jmespath`; playbook chỉ thất bại ở task thực sự dùng filter. Nếu kiểm kê chỉ nhìn dòng `ansible --version`, nhóm vận hành sẽ bỏ sót nguyên nhân.

## 3. Phân biệt các lớp phải ghi nhận

| Lớp | Kiểm kê những gì? | Quan sát bằng gì? |
| --- | --- | --- |
| **Controller runtime** | `ansible-core`, Python executable/version, venv, config file | `ansible --version`, Python, `ansible-config` |
| **Ansible distribution** | Gói `ansible` nếu có, gói `ansible-core` và nguồn cài | `python -m pip show`, package metadata |
| **Collections** | Tên `namespace.name`, version, install path, FQCN đang gọi | `ansible-galaxy collection list`, `ansible-doc`, rà Git |
| **Plugins** | Loại, FQCN, file nguồn, điều kiện kích hoạt | `ansible-doc -t ...`, `-F`, config/playbook |
| **Python dependencies** | Gói như `jmespath`, `boto3`, `pywinrm`, `ncclient` | `python -m pip show` trong runtime |
| **System dependencies** | SSH client, Kerberos tools, thư viện hệ thống | Package manager/kiểm tra executable trong EE |
| **Inventory và kết nối** | Inventory source/plugin, host groups, connection vars | `ansible-inventory`, `ansible-config` |
| **Managed nodes** | OS, Python/PowerShell, connection và version runtime của host | `setup`, `raw`, công cụ của hệ điều hành |
| **Điều phối job** | AWX/Controller job, EE image digest, SCM revision, credentials | AWX Job Details/API và metadata triển khai |

`ansible-core` là engine Ansible. Gói `ansible` của cộng đồng có thể phân phối engine cùng một tập collection, nhưng **không phải mọi bản `ansible-core` đều cài kèm các collection bên ngoài `ansible.builtin`**. Collection có vòng đời phiên bản độc lập; không được suy version collection từ version `ansible-core`.

## 4. Môi trường nào mới là môi trường đang dùng?

Khi một tổ chức có laptop, CI và AWX, việc chạy lệnh `ansible --version` trên laptop chỉ chứng minh **laptop đang dùng gì**.

```mermaid
flowchart TD
    A["Mã playbook trong Git"] --> L["Laptop developer<br/>venv A"]
    A --> C["CI runner<br/>EE image B"]
    A --> W["AWX Controller<br/>EE image C"]
    L --> H["Managed hosts"]
    C --> H
    W --> H
```

Trước khi kiểm kê, hãy xác định:

1. Playbook **được thực thi ở đâu**: local shell, Python virtualenv, CI container, AWX execution node hay EE image?
2. Python process nào đang chạy Ansible?
3. Repo được checkout ở commit nào, inventory nào được nạp?
4. Collections được tìm theo những đường dẫn nào; có thư mục collection của project ghi đè bản toàn hệ thống không?
5. Module chạy trực tiếp trên controller hay chạy từ xa trên managed node?

### Chú ý `delegate_to: localhost`

Một task được delegate tới `localhost` có thể thực thi ở **bên trong EE container** nếu job đang chạy bằng EE. Cài Python package ở máy vật lý ngoài container sẽ không tự bổ sung dependency cho task đó. Ngược lại, một module Python chạy qua SSH trên Linux managed node có thể cần Python ở **managed node** dù controller đã có đầy đủ package.

Với Windows managed node, các module Windows phổ biến dùng PowerShell và kết nối WinRM/PSRP; không được áp yêu cầu Python remote Linux cho mọi Windows host. Với thiết bị mạng, nhiều module/plugin chạy logic ở controller và giao tiếp qua CLI, NETCONF hoặc HTTP API. **Danh mục dependencies phải ghi rõ vị trí sử dụng**.

## 5. Kiểm kê `ansible-core` và Python tại controller

Trên **đúng môi trường thực thi**, bắt đầu bằng các lệnh chỉ đọc:

```bash
ansible --version
ansible-playbook --version
python3 --version
python3 -m pip --version
```

Một phần output `ansible --version` thường chứa:

```text
ansible [core <VERSION>]
  config file = <PATH_TO_CONFIG>
  configured module search path = [...]
  ansible python module location = <PATH_TO_PACKAGE>
  ansible collection location = <COLLECTION_PATHS>
  executable location = <PATH_TO_EXECUTABLE>
  python version = <VERSION> (<PYTHON_EXECUTABLE>)
```

Các chuỗi trong dấu góc là **placeholder**, không phải kết quả của một môi trường thật. Tên trường/định dạng có thể thay đổi theo phiên bản Ansible.

**Ghi lại tối thiểu:** version `ansible-core`, executable `ansible`, đường dẫn Python mà Ansible sử dụng, config file, module/collection search paths và loại runtime (venv, container, EE). Nếu `python3` trên shell trỏ tới interpreter khác với `python version` trong output của Ansible, phải dùng đúng interpreter của Ansible để điều tra dependency.

### Kiểm tra Python thật trong một virtualenv

```bash
python3 -c 'import sys; print(sys.version); print(sys.executable)'
python3 -m pip show ansible-core ansible
```

Trong môi trường virtualenv mà `ansible` dùng Python riêng, nên kích hoạt đúng virtualenv **trước** khi chạy các lệnh trên. `pip show` chỉ cho biết gói có trong interpreter được gọi, không xác nhận Ansible của một EE khác đang sử dụng nó.

Với một hệ có nhiều phiên bản Python, có thể kiểm tra qua Python tương ứng:

```bash
# Chỉ là ví dụ nếu môi trường có python3.12:
python3.12 -m pip show ansible-core
```

Không tự cài thêm hoặc nâng `ansible-core` trong quá trình **kiểm kê**. Các lệnh `pip install --upgrade` phải thuộc một bước nâng cấp riêng đã qua review.

## 6. Phân biệt Python controller và Python managed node

| Vị trí | Python dùng làm gì? | Cần ghi nhận |
| --- | --- | --- |
| Controller/EE | Chạy Ansible, filter/lookup/action/connection plugins, API clients | Interpreter, version, packages cần cho plugins |
| Linux managed node | Chạy nhiều Ansible modules qua SSH | `ansible_python_interpreter`, Python version, OS |
| Windows managed node | Windows modules qua PowerShell/WinRM/PSRP | Windows/PowerShell version và remoting requirements |
| Network device | CLI/NETCONF/API theo collection và plugin | Network OS, firmware và dependency phía controller |

Trên một **Linux lab host** đã kết nối được và có Python phù hợp:

```bash
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.setup \
  -a 'filter=ansible_python*'
```

Các dữ liệu thường cho biết Python executable/version phía managed host. Nếu muốn kiểm tra thêm distribution, sử dụng `ansible.builtin.setup` với filter phù hợp hoặc playbook đọc `ansible_facts.distribution`. Việc chạy `setup` cần connection, credentials và một Python remote đủ tương thích.

Nếu chính việc **thiếu Python** làm module `setup` thất bại, một lệnh `ansible.builtin.raw` có thể hỗ trợ bước chẩn đoán ban đầu trên **Linux/Unix host qua SSH**:

```bash
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.raw \
  -a 'command -v python3; python3 --version' \
  -b
```

`raw` không phụ thuộc Python module subsystem trên target theo cách các module thông thường cần. Tuy nhiên lệnh này vẫn cần shell/connection và quyền tương ứng; `-b` chỉ dùng khi thật sự cần nâng quyền, không phải yêu cầu bắt buộc. **Không áp dụng nguyên xi cho Windows/thiết bị mạng.**

Trong inventory có thể đặt:

```yaml
---
ansible_python_interpreter: /usr/bin/python3
```

Đây là **đường dẫn trên managed node**, không phải đường dẫn Python bên trong EE. Đặt cứng interpreter không tồn tại sẽ khiến remote modules thất bại dù controller có Python mới. Khi không có lý do đặc biệt, để Ansible tự phát hiện interpreter là một lựa chọn, nhưng vẫn cần xác minh trên OS cũ và sau nâng cấp.

## 7. Đọc cấu hình Ansible đang có hiệu lực

Cùng một máy có thể chứa nhiều `ansible.cfg`; Ansible chọn file cấu hình theo thứ tự tìm kiếm và có thể bị ảnh hưởng bởi `ANSIBLE_CONFIG` hoặc biến môi trường khác. Vì vậy, trước khi kết luận plugin path hoặc inventory source:

```bash
ansible --version
ansible-config view
ansible-config dump --only-changed
```

- `ansible-config view` hiển thị nội dung file config được chọn theo runtime hiện tại.
- `ansible-config dump --only-changed` cho thấy những thiết lập không ở mặc định và thường cung cấp thông tin về nguồn cấu hình.
- `ansible --version` giúp kiểm tra config path/collection paths và Python mà Ansible đang dùng.

**Lưu ý bảo mật:** file cấu hình hoặc output có thể chứa URL nội bộ, đường dẫn secret hoặc giá trị nhạy cảm nếu tổ chức đã cấu hình không đúng chỗ. Không đăng nguyên output lên issue công khai; kiểm tra và lược bỏ thông tin nhạy cảm trước khi lưu artifact.

Các thiết lập đáng rà soát gồm:

| Nhóm | Điều cần xác minh |
| --- | --- |
| Config selection | `ANSIBLE_CONFIG`, current working directory, config file đang nạp |
| Inventory | `inventory` mặc định, `enable_plugins`, inventory plugin options và cache |
| Collections | Collection search paths, custom collections trong project/EE |
| Plugin paths | Các đường dẫn module, callback, filter, lookup, action, vars plugins |
| Runtime behavior | `stdout_callback`, `strategy`, `forks`, timeout, fact caching |
| Security | Host key checking, privilege escalation, Vault identity sources |

Không dựa vào **tên khóa cấu hình truyền miệng** nếu version khác nhau; `ansible-config list` giúp tra các option đang được phiên bản đó chấp nhận.

## 8. Kiểm kê collections đã cài

Trên controller hoặc **bên trong EE thực thi job**:

```bash
ansible-galaxy collection list
```

Đầu ra thường nhóm theo **đường dẫn cài đặt** rồi liệt kê collection và version. Ví dụ minh họa:

```text
# /home/runner/.ansible/collections/ansible_collections
Collection         Version
-----------------  -------
ansible.posix       <INSTALLED_VERSION>
community.general   <INSTALLED_VERSION>
community.docker    <INSTALLED_VERSION>
```

**Không chép các placeholders vào báo cáo như số phiên bản thật.** Chỉ điền version đã được lệnh chạy trong môi trường tương ứng xác nhận.

Những câu hỏi cần trả lời:

1. Collection `namespace.name` nào được cài?
2. Nó nằm ở đường dẫn nào: system-wide, user profile, project-local, EE image?
3. Có **nhiều bản cùng tên trong các collection paths khác nhau** không?
4. Bộ engine `ansible-core` hiện tại có nằm trong phạm vi hỗ trợ của collection không?
5. Collection có dependencies đến collections khác hoặc Python/system packages nào?
6. Repository có thực sự tham chiếu module/plugin từ collection đó không?

Ansible có thể tìm collection theo các paths được cấu hình. **Một collection xuất hiện trong danh sách nhưng không nằm trên đường tìm kiếm thực của job** có thể không được sử dụng. Nếu có nhiều bản ở nhiều paths, thứ tự phân giải có thể khiến job nạp bản khác với bản người vận hành nghĩ đã nâng cấp.

### Kiểm tra chính xác một collection

```bash
ansible-galaxy collection list community.general
ansible-galaxy collection list ansible.posix
```

Muốn biết một module từ collection có thể được Ansible giải quyết hay không:

```bash
ansible-doc community.general.json_query
ansible-doc ansible.posix.authorized_key
```

**Lưu ý:** `community.general.json_query` là **filter plugin**, không phải module. Do đó cần gọi đúng loại plugin:

```bash
ansible-doc -t filter community.general.json_query
ansible-doc -t module ansible.posix.authorized_key
```

Nếu lệnh `ansible-doc -t filter ...` tìm thấy plugin, mới kết luận Ansible trong môi trường đó có thể phân giải FQCN filter; điều này vẫn **không chứng minh Python `jmespath` đã sẵn sàng** hoặc filter đã thực thi trong một job thật.

## 9. Plugin là gì, khác module và collection ra sao?

**Collection** là gói phân phối nội dung Ansible. **Plugin** là thành phần mở rộng một hành vi cụ thể của Ansible. **Module** là đơn vị tác vụ Ansible có thể gọi trong playbook; một số loại plugin (như action, connection, filter) phối hợp với module để thực thi.

| Loại | Dùng để làm gì? | Ví dụ FQCN hoặc tên |
| --- | --- | --- |
| **Module** | Quản lý trạng thái file, package, service, API | `ansible.builtin.copy`, `ansible.builtin.apt` |
| **Action** | Xử lý logic điều phối task phía controller | `ansible.builtin.copy` có action plugin tương ứng |
| **Connection** | Chọn cách kết nối host | `ansible.builtin.ssh`, `ansible.builtin.local`, `ansible.builtin.winrm` |
| **Inventory** | Đọc/tạo hosts và groups | `ansible.builtin.ini`, `ansible.builtin.yaml`, `ansible.builtin.auto` |
| **Callback** | Định dạng/ghi nhận sự kiện Ansible | `ansible.builtin.default` |
| **Strategy** | Quyết định cách phối hợp tasks và hosts | `ansible.builtin.linear`, `ansible.builtin.free` |
| **Lookup** | Đọc dữ liệu ở controller trong Jinja2 | `ansible.builtin.env`, `ansible.builtin.file` |
| **Filter** | Biến đổi dữ liệu trong Jinja2 | `ansible.builtin.combine`, `community.general.json_query` |
| **Test** | Kiểm tra điều kiện trong Jinja2 | `ansible.builtin.defined`, `ansible.builtin.match` |
| **Become** | Thực hiện nâng quyền | `ansible.builtin.sudo` |
| **Cache** | Lưu facts hoặc dữ liệu plugin theo cơ chế caching | `ansible.builtin.jsonfile` |
| **Vars** | Nạp/biến đổi nguồn variables | `ansible.builtin.host_group_vars` |

Mỗi plugin có một **loại** và tên. Vì vậy chỉ biết chuỗi `default` hoặc `file` là chưa đủ: có thể có nhiều plugin cùng tên thuộc các loại khác nhau. **Ghi FQCN cộng với loại plugin**, không chỉ tên ngắn, sẽ giúp đối chiếu khi nâng cấp.

Một playbook ghi:

```yaml
- name: Kiểm tra kết nối Linux
  hosts: linux
  tasks:
    - name: Verify Python module execution
      ansible.builtin.ping:
```

`ansible.builtin.ping` là **module**, không phải connection plugin. Nó chạy qua connection plugin mà inventory/play đã chọn, thường là SSH với Linux. Đổi connection plugin có thể khiến module không hoạt động dù bản thân module không thay đổi.

## 10. Liệt kê và xem nguồn plugin bằng `ansible-doc`

Công cụ `ansible-doc` cho phép tra **module và nhiều loại plugin** trong đúng môi trường Ansible đang dùng.

```bash
# Liệt kê module (danh sách có thể rất dài).
ansible-doc -t module -l

# Liệt kê connection và inventory plugins.
ansible-doc -t connection -l
ansible-doc -t inventory -l

# Liệt kê filter, lookup và callback plugins.
ansible-doc -t filter -l
ansible-doc -t lookup -l
ansible-doc -t callback -l

# Liệt kê strategy, become và cache plugins.
ansible-doc -t strategy -l
ansible-doc -t become -l
ansible-doc -t cache -l
```

Để tra **một plugin cụ thể**:

```bash
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t inventory ansible.builtin.yaml
ansible-doc -t filter ansible.builtin.combine
ansible-doc -t lookup ansible.builtin.env
ansible-doc -t strategy ansible.builtin.linear
```

Để xem tên plugin và file nguồn:

```bash
ansible-doc -t connection -F
ansible-doc -t filter -F
ansible-doc -t inventory -F
```

Tùy chọn `-F` (hay `--list_files`) giúp định vị file plugin được tìm thấy trong các đường dẫn search hiện tại. Nó hữu ích khi có plugin custom cùng tên trong project hoặc nhiều collection paths. **File có thể được tìm thấy không có nghĩa đã được nạp hoặc thực thi**; muốn chứng minh đã dùng, cần quan sát task và cấu hình runtime.

Nếu Ansible báo không tìm thấy plugin, kiểm tra:

- Loại `-t` có đúng không (module khác filter)?
- FQCN có đúng namespace và tên plugin?
- Collection có được cài trong runtime/EE này không?
- Plugin đang bị đổi tên/deprecate/redirect theo release notes?
- Search path hoặc cấu hình `enable_plugins` có cho phép plugin đó không?

## 11. Chỉ liệt kê plugin có sẵn chưa đủ để biết plugin đang dùng

Ví dụ một EE có 250 modules và 15 connection plugins, nhưng playbook chỉ gọi một phần nhỏ. Khi nâng cấp, cần lập danh sách theo **mức độ bằng chứng**:

| Mức | Bằng chứng | Có thể kết luận |
| --- | --- | --- |
| A | `ansible-doc -l` liệt kê plugin | Plugin **có thể được tìm thấy** |
| B | `git grep` thấy FQCN/cấu hình plugin | Project **tham chiếu** plugin trong mã nguồn |
| C | `--syntax-check` hoặc `--list-tasks` giải quyết cấu trúc | Một phần cấu trúc **có thể được phân tích** |
| D | Job staging thực thi task/connection/filter và pass | Plugin **đã được sử dụng trong một tình huống thực** |
| E | AWX/CI production job có revision, inventory, EE digest và events | Có bằng chứng plugin thuộc **luồng chạy cụ thể** |

Các hạn chế quan trọng:

- `--list-tasks` không nhất thiết liệt kê đầy đủ tasks được nạp động bằng `include_tasks`/`include_role`.
- `when`, tags, host groups và runtime variables khiến một plugin có thể chỉ được gọi ở một nhánh hiếm.
- FQCN có thể nằm trong role, inventory plugin YAML, collection metadata, template Jinja2 hoặc một plugin khác.
- Plugin custom có thể được gọi bằng **tên ngắn**, nên `git grep` theo FQCN không tìm thấy.
- Một plugin có thể được chọn **ngầm định** từ mặc định của Ansible hoặc file `ansible.cfg`.

Vì vậy baseline nên có hai cột khác nhau: **“installed/resolved”** và **“referenced/executed”**.

## 12. Dò nguồn plugin và module từ repository

Trong **repository của dự án mà bạn được phép kiểm tra**:

```bash
# Tìm những namespace và FQCN thường gặp.
git grep -n 'ansible.builtin\|ansible.posix\|community.general' -- .

# Tìm cấu hình connection/strategy/callback/inventory.
git grep -n 'ansible_connection\|ansible_network_os\|strategy:\|plugin:' -- .

# Tìm template/filter/lookup và các câu gọi roles động.
git grep -n 'lookup(\|query(\|include_role:\|include_tasks:' -- .
```

**Giới hạn:** `git grep` chỉ tìm nội dung được Git theo dõi. Nó không thấy secrets hoặc extra vars từ AWX, dynamic inventory nhận từ API, tasks tải động ngoài repository, file untracked hoặc cấu hình runtime bên ngoài project. Ngoài ra, đây là tìm theo chuỗi ký tự, không phải parser hiểu mọi cấu trúc YAML/Jinja2.

Đối với một playbook có sẵn trong repo, kiểm tra sơ bộ:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks
```

Các file `inventories/staging/hosts.yml` và `playbooks/site.yml` ở đây **là tên minh họa**, chỉ chạy được nếu project của bạn thật sự có chúng. Cần kiểm tra inventory không vô tình nhắm tới production. Các lệnh trên không phải phép thử đầy đủ cho plugin được nạp động khi chạy.

### Đọc log để đối chiếu nguồn phân giải

Khi cần chẩn đoán trên **lab/staging**:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit lab-host-01 -vv
```

Mức verbosity cao có thể cung cấp gợi ý về plugin, connection, task và module path. Tuy nhiên, **log không phải bản kê plugin hoàn chỉnh** và có thể chứa đường dẫn nội bộ, hostname, token hoặc dữ liệu nhạy cảm. Không chuyển `-vvvv` thành mặc định CI để “thu thập mọi thứ”.

## 13. Kiểm kê inventory plugins và connection plugins

Hai loại plugin này đặc biệt dễ bị bỏ sót vì một project có thể **không gọi chúng trong danh sách tasks**.

### Inventory plugin

Một file inventory động có thể chứa:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
keyed_groups:
  - key: tags.Environment
    prefix: env
```

Đây là ví dụ cấu hình inventory AWS EC2, **không tự truy cập cloud nếu chưa có credentials, collection và API access**. Nó yêu cầu `amazon.aws` và Python/API dependencies theo phiên bản plugin. Một inventory dạng `plugin: ...` cho thấy **chủng loại plugin đang được cấu hình**.

Kiểm tra:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-inventory -i inventories/staging/aws_ec2.yml --graph
```

Vì `ansible-inventory` có thể thực sự gọi cloud API/đọc inventory động, chỉ dùng credentials và phạm vi được phép. Lệnh `--list` hoặc `--host` có thể in hostnames, network addresses và biến nhạy cảm, nên tránh lưu dump không được kiểm soát.

### Connection plugin

Các host có thể dùng connection khác nhau:

```yaml
---
all:
  children:
    linux:
      hosts:
        linux-01:
          ansible_host: 192.0.2.10
      vars:
        ansible_connection: ansible.builtin.ssh

    windows:
      hosts:
        win-01:
          ansible_host: 192.0.2.20
      vars:
        ansible_connection: ansible.builtin.winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
```

Các IP là **địa chỉ ví dụ trong tài liệu**, không phải đích có thể kết nối. Windows còn cần remoting, TLS/cert và authentication đúng.

Kiểm tra metadata plugin:

```bash
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t connection ansible.builtin.winrm
```

**Quan trọng:** trong thực tế `ansible_connection` có thể đến từ group_vars/host_vars, play vars, extra vars hoặc plugin inventory. Đọc file inventory ban đầu chưa bảo đảm bạn biết **giá trị hiệu lực tại task**; khi điều tra, phải xem precedence và job launch variables tương ứng.

## 14. Kiểm kê filter, lookup và action plugins

### Filter plugin

Ví dụ task:

```yaml
- name: Đọc tên host từ dữ liệu có cấu trúc
  ansible.builtin.set_fact:
    names: "{{ servers | community.general.json_query('[].name') }}"
```

Các thành phần liên quan gồm:

- `ansible.builtin.set_fact`: module/action được task gọi.
- `community.general.json_query`: filter plugin.
- `jmespath`: Python library filter có thể yêu cầu trên **controller/EE**.

Chỉ kiểm tra `ansible-doc -t module ansible.builtin.set_fact` sẽ không phát hiện dependency `jmespath`; phải xem toàn bộ Jinja expression và `ansible-doc -t filter community.general.json_query`.

### Lookup plugin

```yaml
- name: Chỉ minh họa đọc biến môi trường không bí mật
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'LANG', default='unset') }}"
```

`ansible.builtin.env` là lookup ở môi trường Ansible controller/EE. Nó không tự đọc biến môi trường của remote Linux host. Trong môi trường có secret, **không dùng debug để in toàn bộ môi trường**.

### Action plugin

Action plugin có thể điều phối hoạt động ở **phía controller**, ngay cả khi module có tác động trên managed node. Ví dụ `ansible.builtin.copy` có quá trình xử lý file từ controller đến remote. Khi thay đổi phiên bản collection hoặc plugin custom, lỗi có thể xảy ra ở action/connection layer chứ không phải module Python bên remote.

Trong bản kiểm kê, ghi rõ **module FQCN**, action plugin liên quan (nếu cần), kết nối, và dependency/path. Với một nhiệm vụ phức tạp, biểu đồ phụ thuộc có thể là:

```text
playbook task
    ├── action/module: ansible.builtin.copy
    ├── connection: ansible.builtin.ssh
    ├── privilege escalation: ansible.builtin.sudo
    ├── controller runtime: ansible-core + Python
    └── target: Linux + Python + quyền filesystem
```

## 15. Xây dựng một lab kiểm kê an toàn và có thể tái tạo

Tổ chức một project minh họa:

```text
ansible-upgrade-audit/
├── ansible.cfg
├── collections/
│   └── requirements.yml
├── inventories/
│   └── lab/
│       └── hosts.yml
└── playbooks/
    └── smoke-local.yml
```

Lab này chỉ chạy với **localhost**, giúp người học kiểm tra controller runtime và plugin mà không cần mở kết nối đến production.

### `ansible.cfg`

```ini
[defaults]
inventory = ./inventories/lab/hosts.yml
stdout_callback = ansible.builtin.default
```

### `inventories/lab/hosts.yml`

```yaml
---
all:
  children:
    local_test:
      hosts:
        localhost:
          ansible_connection: ansible.builtin.local
```

### `playbooks/smoke-local.yml`

```yaml
---
- name: Kiểm tra controller-side plugins cơ bản
  hosts: local_test
  gather_facts: false

  vars:
    base_config:
      port: 8080
      logging:
        level: info
        format: json
    overrides:
      logging:
        level: debug

  tasks:
    - name: Ghép dictionary bằng builtin filter
      ansible.builtin.set_fact:
        effective_config: >-
          {{
            base_config
            | ansible.builtin.combine(overrides, recursive=True)
          }}

    - name: Xác minh filter trả dữ liệu đúng
      ansible.builtin.assert:
        that:
          - effective_config.port == 8080
          - effective_config.logging.level == 'debug'
          - effective_config.logging.format == 'json'

    - name: Xem biến môi trường không nhạy cảm
      ansible.builtin.debug:
        msg: "LANG={{ lookup('ansible.builtin.env', 'LANG', default='unset') }}"
```

Smoke test này xác nhận các builtin plugins và Ansible runtime có thể xử lý một playbook đơn giản. **Nó không kiểm tra SSH đến managed nodes, WinRM, network device plugins, collection ngoài, secrets hoặc toàn bộ role của project**.

### Chạy lab

```bash
ansible --version
ansible-doc -t connection ansible.builtin.local
ansible-doc -t filter ansible.builtin.combine
ansible-doc -t lookup ansible.builtin.env

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/smoke-local.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/smoke-local.yml
```

Chạy từ **thư mục gốc project** để đường dẫn trong `ansible.cfg` và inventory tương ứng. Nếu `ansible.cfg` khác được ưu tiên qua `ANSIBLE_CONFIG`, hãy xác minh runtime trước. Đây là ví dụ học tập, không phải lời khẳng định playbook đã được thực thi trong workspace của người đọc.

## 16. Từ “đang cài” tới “đang dùng”: lập dependency map

Sau khi rà mã nguồn và các jobs đại diện, xây dựng ma trận:

| Nhu cầu trong playbook | Module/plugin | Nằm ở đâu? | Phụ thuộc thêm | Bằng chứng |
| --- | --- | --- | --- | --- |
| Quản lý file Linux | `ansible.builtin.copy` | `ansible-core` | Python remote phù hợp | Role + job staging |
| Thao tác SSH | `ansible.builtin.ssh` | `ansible-core` | SSH client, credentials | Inventory/config + connection logs |
| Quản lý firewall | `ansible.posix.firewalld` | `ansible.posix` | Dependencies module trên remote OS | Role + test host |
| Lọc JSON bằng JMESPath | `community.general.json_query` | `community.general` | `jmespath` trong controller/EE | Jinja expression + runtime task |
| Dynamic AWS inventory | `amazon.aws.aws_ec2` | `amazon.aws` | AWS SDK/credentials phù hợp | Inventory config + inventory sync |
| Quản lý Windows | `ansible.windows.win_service` | `ansible.windows` | PowerShell/WinRM và client deps | Windows play + AWX job |
| Network CLI | `ansible.netcommon.network_cli` | `ansible.netcommon` | SSH/terminal plugin theo platform | Inventory + network job |

Các dòng là **mẫu minh họa**, không chứng minh project cụ thể đã cài hoặc sử dụng chúng. Với mỗi dòng thực tế, phải xác nhận phiên bản và loại dependency đúng theo **module/plugin documentation của collection đang dùng**.

### Cách ghi mức độ chắc chắn

Một cột `evidence_level` có thể nhận:

- `installed`: collection/plugin có trong môi trường.
- `resolved`: `ansible-doc` tìm thấy với FQCN/path đúng.
- `referenced`: mã nguồn/config dự án tham chiếu.
- `executed_staging`: đã thực thi trên lab/staging.
- `executed_production`: có Job ID/revision/EE image và bằng chứng runtime.

Không nâng mức độ từ `installed` lên `executed_production` chỉ vì tên plugin xuất hiện trong báo cáo liệt kê plugins.

## 17. Lưu baseline thành bản ghi có cấu trúc

Một bản kiểm kê đủ dùng cho review nâng cấp có thể là YAML:

```yaml
---
baseline:
  captured_at: "2030-01-15T02:00:00Z"
  environment: staging
  runtime: execution_environment
  source_revision: "REPLACE_WITH_REAL_COMMIT_SHA"
  execution_environment_image: "REPLACE_WITH_REAL_IMAGE_DIGEST"

  controller:
    ansible_core: "REPLACE_WITH_OBSERVED_VERSION"
    python_version: "REPLACE_WITH_OBSERVED_VERSION"
    python_executable: "REPLACE_WITH_OBSERVED_PATH"
    config_file: "REPLACE_WITH_OBSERVED_PATH"

  collections:
    - fqcn: ansible.posix
      version: "REPLACE_WITH_INSTALLED_VERSION"
      location: "REPLACE_WITH_COLLECTION_PATH"
      evidence: referenced

  plugins:
    - type: connection
      fqcn: ansible.builtin.ssh
      source: "REPLACE_WITH_RESOLVED_PLUGIN_PATH"
      evidence: executed_staging
    - type: filter
      fqcn: ansible.builtin.combine
      source: "REPLACE_WITH_RESOLVED_PLUGIN_PATH"
      evidence: executed_staging

  targets:
    - inventory_hostname: "linux-lab-01"
      os: "REPLACE_WITH_OBSERVED_OS"
      remote_python: "REPLACE_WITH_OBSERVED_REMOTE_PYTHON"
      evidence: "REPLACE_WITH_JOB_ID"
```

**Lưu ý:** toàn bộ chuỗi `REPLACE_WITH_...` là placeholders. Không chép chúng vào hồ sơ rồi gọi là baseline thật. Thời điểm `2030-01-15` chỉ là dữ liệu ví dụ; dùng timestamp thực tế của lần thu thập. Nếu không dùng EE, ghi đúng `runtime: virtualenv` hoặc môi trường thật thay vì điền một image digest không tồn tại.

Nên tách bản **manifest metadata** khỏi các artifacts nhạy cảm. Trong manifest, tránh lưu mật khẩu, raw inventory dump, SSH private keys, Vault password, tokens hoặc toàn bộ environment variables. Nếu cần lưu kết quả máy đích, chỉ ghi dữ liệu kỹ thuật tối thiểu theo chính sách bảo mật.

## 18. Khóa version và quản lý nguồn dependency

Sau khi biết chính xác những thành phần **đang dùng**, tạo hoặc cập nhật một file `collections/requirements.yml`:

```yaml
---
collections:
  - name: ansible.posix
    version: "==X.Y.Z"
  - name: community.general
    version: "==A.B.C"
```

`X.Y.Z` và `A.B.C` là **ký hiệu thay thế**: phải thay bằng version có thật, phù hợp với `ansible-core` và đã được kiểm thử. Không thể cài một manifest còn placeholders. Với môi trường thực, có thể dùng:

```bash
ansible-galaxy collection install -r collections/requirements.yml
ansible-galaxy collection list
```

**Nhưng đây là hành động cài đặt/thay đổi môi trường**, không phải bước kiểm kê chỉ đọc. Chỉ chạy nó khi chuẩn bị môi trường mới hoặc trong phase nâng cấp đã được phê duyệt.

Các thành phần khác cần khóa riêng:

| Dependency | Nơi quản lý |
| --- | --- |
| `ansible-core` và `ansible-runner` | Python requirements hoặc EE definition |
| Collections | `collections/requirements.yml` |
| Python libraries | `requirements.txt`, project/collection metadata, lockfile phù hợp |
| System packages | Dockerfile/Containerfile, `bindep.txt` hoặc OS package policy |
| Base image | EE/Containerfile, tag/digest theo registry |
| Roles ngoài collections | Roles requirements, version/tag/commit được duyệt |
| Host OS/Python | Asset inventory, golden image, OS lifecycle policy |
| Plugins custom | Git revision/artifact và path của chính plugin |

**Pin chỉ tên collection chưa đủ.** Cần xét cả transitive dependencies, base image, Python interpreter và package repository. Một bản collection mới có thể yêu cầu `ansible-core` cao hơn; một Python mới có thể không còn được `ansible-core` cũ hỗ trợ.

## 19. Đối chiếu ma trận tương thích trước khi nâng cấp

Trang **Releases and maintenance** chính thức của Ansible cung cấp vòng đời `ansible-core` và bảng Python hỗ trợ cho **control node và target node**. Các con số thay đổi theo release, nên tra đúng tài liệu cho **phiên bản nguồn** và **phiên bản muốn nâng**.

Ví dụ những câu hỏi bắt buộc:

1. Phiên bản `ansible-core` mục tiêu còn được bảo trì không?
2. Python hiện có trong EE hoặc virtualenv có được engine mục tiêu hỗ trợ không?
3. Python của các **Linux managed nodes** có thuộc phạm vi target Python được hỗ trợ không?
4. Collections trong dự án có công bố hỗ trợ phiên bản `ansible-core` mới không?
5. Các module/connection plugins có deprecation, thay đổi tham số hoặc loại bỏ tính năng không?
6. Network OS/Windows/Cloud API có còn tương thích với collection và authentication method không?
7. Execution Environment Builder/Runner hoặc nền tảng AWX có yêu cầu riêng về EE image không?

### Mẫu bảng compatibility

| Thành phần | Baseline | Candidate | Bằng chứng phải kiểm tra |
| --- | --- | --- | --- |
| `ansible-core` | Phiên bản quan sát được | Phiên bản mục tiêu | Release notes, porting guide |
| Controller Python | Interpreter/version thật | Interpreter/version mới | Official support matrix |
| Target Python | Theo từng nhóm OS/host | Giữ nguyên hoặc nâng | Target support matrix |
| `community.general` | Version đang dùng | Version dự kiến | Collection documentation/changelog |
| `ansible.posix` | Version đang dùng | Version dự kiến | Module compatibility và requirements |
| Connection plugin | SSH/WinRM/NETCONF đang dùng | Phiên bản/plugin mới | Plugin docs và thực thi staging |
| EE/CI | Image digest đang dùng | Image digest ứng viên | Build log, smoke test, job ID |

Không nâng tất cả các lớp cùng lúc nếu khó cô lập nguyên nhân. Một cách giảm rủi ro là giữ nguyên inventory và playbook, dựng **EE image ứng viên** có version mới, chạy cùng bộ tests, đối chiếu kết quả trước khi thay EE đang phục vụ production.

## 20. Kiểm kê plugin custom và plugin bị redirect/deprecated

Nhiều dự án có các thư mục plugin riêng như:

```text
project/
├── filter_plugins/
├── lookup_plugins/
├── callback_plugins/
├── action_plugins/
├── library/
└── collections/
```

Đây là các vị trí **thường gặp**, không phải danh sách đầy đủ hay bắt buộc của mọi project. Plugin có thể nằm trong role hoặc collection và được phân phối bằng artifact riêng.

Trước nâng cấp, cần ghi:

- File nguồn và Git revision của plugin custom.
- Plugin type, tên/FQCN và nơi được gọi.
- Python imports, Ansible plugin APIs hoặc cấu hình mà plugin dựa vào.
- Có plugin builtin/collection trùng tên và cạnh tranh search path hay không.
- Có tên alias/redirect/deprecation được khai báo trong collection metadata hay không.

`ansible-doc -F` và `ansible-doc -t ...` giúp tìm plugin ở runtime đã cài; cần phối hợp đọc cấu hình project và kiểm thử thật để xác nhận plugin nào được chọn. Một plugin custom hoạt động ở `ansible-core` cũ có thể thất bại ở phiên bản mới nếu API nội bộ thay đổi.

**Không chỉ thay FQCN trong YAML vì tên plugin mới trông tương tự**. Đọc porting guide và documentation để kiểm tra thay đổi ngữ nghĩa, đặc biệt với network, cloud, security và custom callbacks.

## 21. Kiểm kê AWX/Controller và Execution Environment

Trong AWX/Automation Controller, **Job Details** mới là nơi cho biết lần thực thi cụ thể dùng project, inventory, credentials và EE nào. Bản cài Ansible ở máy phát triển không đại diện cho môi trường này.

Với mỗi job quan trọng, cần thu:

- **Job ID**, thời điểm, Job Template/Workflow.
- **SCM revision** và Project sync state; tránh nhầm commit trên laptop.
- **Inventory** và nhóm host thật sự chạy; xác định `--limit`/launch variables nếu có quyền.
- **Execution Environment image/tag/digest** hoặc runtime được Controller chỉ định.
- **`ansible-core` và Python bên trong image**, collections và plugin sources.
- **Credentials** theo loại/phạm vi, không thu giá trị secret.
- **Task/host events**, các lỗi modules, deprecation warnings và kết quả health.

Một EE image có thể chứa nhiều collection không được job sử dụng. Ngược lại một job có thể dùng plugin tự động thông qua inventory configuration mà không có FQCN xuất hiện trong playbook. Vì vậy nên giữ thông tin của **job thực tế** cạnh manifest của image.

### Kiểm tra trực tiếp bên trong EE image

Nếu máy có Podman và image được cho phép chạy:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'ansible --version && ansible-galaxy collection list'
```

Image `localhost/ansible-ee-lab:0.1` là ví dụ; cần thay bằng tag/digest thật của runtime đang khảo sát. Lệnh này **chỉ kiểm tra image mà bạn chỉ định**, không chứng minh Controller job đã dùng đúng image đó. Cũng phải kiểm tra runtime env/volume mounts/collection paths khi khởi chạy job.

Không mount SSH private key, Vault password hoặc production credential vào container chỉ để kiểm tra version.

## 22. Kiểm tra trước–sau nâng cấp

Một bộ kiểm tra nên tăng dần mức độ tác động:

| Mức | Thao tác | Mục tiêu |
| --- | --- | --- |
| 1 | `ansible --version`, Python, collection list | Runtime đã dùng đúng phiên bản candidate? |
| 2 | `ansible-config dump --only-changed` | Config/plugin paths có thay đổi ngoài ý muốn không? |
| 3 | `ansible-doc -t ...` cho FQCN trọng yếu | Module/plugin còn được phân giải không? |
| 4 | `ansible-playbook --syntax-check` | Playbook có lỗi phân tích/syntax/deprecation rõ ràng không? |
| 5 | `--list-hosts` và `--list-tasks` | Có thay đổi phạm vi host/tasks dự kiến không? |
| 6 | Smoke test localhost | Builtin filters/lookup/action tối thiểu còn hoạt động không? |
| 7 | Molecule/unit/integration tests | Role và plugin có hành vi mong đợi không? |
| 8 | `--check --diff` khi an toàn | Dự đoán thay đổi trên staging |
| 9 | Canary/staging run thật | Kết nối, package, service và API có hoạt động không? |
| 10 | Rollout có giới hạn, health checks | Candidate an toàn trên môi trường rộng hơn không? |

**Giới hạn của `--check`:** không phải module nào cũng hỗ trợ check mode, và có task đặt `check_mode: false` có thể thực thi thật ngay cả khi chạy `--check`. `--diff` có thể để lộ nội dung cấu hình nhạy cảm. Không dùng các tùy chọn đó trên production như một phép thử “không có rủi ro” nếu chưa đọc playbook và chính sách của tổ chức.

### Lưu bằng chứng so sánh

Một biên bản nên chứa:

```text
Change ID / PR:
Commit SHA:
Source EE digest / candidate EE digest:
Source ansible-core / candidate ansible-core:
Source Python / candidate Python:
Collection version differences:
Plugin changed/redirected/removed:
Inventory and targeted hosts:
Syntax + smoke + role test results:
Staging Job ID / outcome:
Rollback image/version:
Reviewer and approval:
```

Chỉ ghi **thực tế được quan sát**. Nếu chưa chạy staging, để trạng thái “chưa kiểm chứng”, không điền “PASS” theo dự đoán.

## 23. Tình huống chẩn đoán: lỗi sau khi đổi EE

Giả sử team thay EE cũ bằng image mới. Các playbook Linux bình thường vẫn chạy, nhưng một job dùng `community.general.json_query` thất bại khi xử lý dữ liệu API.

### Đường điều tra đề xuất

1. Lấy AWX Job ID, SCM revision và **digest EE của job thất bại**.
2. Trong **image cũ và image mới**, ghi `ansible --version`, `python --version` và collection list.
3. Dùng `ansible-doc -t filter community.general.json_query` để xác định filter được phân giải ở image mới.
4. Kiểm tra Python interpreter trong image và dependency `jmespath` bằng cách import trong cùng Python.
5. Nếu thiếu package hoặc version không tương thích, sửa `requirements.txt`/EE definition, xây image ứng viên mới; không pip install trực tiếp trong container job production.
6. Chạy smoke test chứa Jinja filter và assertions ở staging.
7. Đưa candidate vào rollout có kiểm soát, giữ khả năng quay lại digest trước đó.

### Bảng phân biệt bằng chứng

| Quan sát | Kết luận hợp lý |
| --- | --- |
| Collection có trong `ansible-galaxy collection list` | Collection được cài/tìm thấy ở một path |
| `ansible-doc -t filter ...` chạy được | FQCN filter được phân giải và có tài liệu |
| `import jmespath` chạy được trong Python EE | Python dependency có ở interpreter được kiểm tra |
| Smoke test với `json_query` pass | Filter hoạt động với dữ liệu thử nghiệm |
| Job staging thật pass | Plugin đã hoạt động trong tình huống staging |
| Job production pass và có health check | Có bằng chứng tốt hơn về luồng vận hành cụ thể |

Không suy ra “mọi collection đều tương thích” chỉ từ một smoke test duy nhất; cần kiểm tra những nhánh và nền tảng thực sự nằm trong phạm vi nâng cấp.

## 24. Những lỗi kiểm kê thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Laptop báo Ansible mới, AWX job vẫn dùng cũ | AWX đang chạy EE khác | Kiểm tra image/tag/digest trong Job Details |
| `python3 -m pip show ansible-core` không thấy nhưng `ansible` chạy được | `ansible` dùng interpreter/venv khác | Xem `ansible --version`, executable và Python path |
| `ansible-galaxy collection list` thấy collection nhưng `ansible-doc` không giải quyết | Search path, namespace/version hoặc runtime khác | Kiểm tra đúng môi trường và paths |
| `ansible-doc community.general.json_query` báo không có module | Filter bị tra nhầm loại plugin | Dùng `ansible-doc -t filter ...` |
| Plugin tìm được nhưng task fail import Python | Thiếu package hoặc sai Python interpreter | Kiểm tra dependencies trong đúng runtime |
| Collection version khác giữa hai CI runners | Requirements không pin, cache/EE khác | Dùng cùng artifact/version/digest |
| `ansible-inventory` cho nhóm host khác | Inventory plugin, cache, source order, credentials | Đối chiếu nguồn/plugin và configuration |
| `ansible_user`/connection khác dự kiến | Biến inventory/extra vars có precedence cao | Kiểm tra biến hiệu lực và launch inputs |
| Remote module lỗi syntax Python | Target Python cũ ngoài phạm vi hỗ trợ | Đọc target Python support matrix, chuẩn bị host |
| Bộ lọc Jinja chạy ở laptop nhưng fail trên EE | Python/filter collections khác | Chạy smoke test bên trong EE |
| Callback output khác sau nâng cấp | Callback plugin/deprecation/config thay đổi | Ghi phiên bản và `stdout_callback` |
| Bật verbosity cao làm lộ bí mật | Log chứa vars/module output nhạy cảm | Lược bỏ dữ liệu, bảo vệ log và `no_log` |

## 25. Bảo mật và phạm vi khi lập baseline

Một bản kiểm kê kỹ thuật có thể chứa hostnames, địa chỉ IP, tài khoản, đường dẫn keys, endpoint nội bộ và log kết nối. Cần:

- Chỉ kiểm kê **môi trường đã được phép quản lý** và giới hạn command theo inventory/lab.
- Không chạy `pip install --upgrade`, `ansible-galaxy collection install` hoặc sửa `ansible.cfg` trong bước quan sát.
- Không ghi Vault password, SSH key, API token, extra vars chứa secret hoặc nội dung đầy đủ của inventory vào artifact.
- Dùng `no_log: true` cho tasks nhạy cảm; tránh in `hostvars[inventory_hostname]` hoặc toàn bộ môi trường.
- Lưu manifest trong nơi có phân quyền, tách metadata khỏi evidence có dữ liệu nhạy cảm.
- Khi chạy `-vvv`/`-vvvv`, xem trước nguy cơ lộ credential và hạn chế artifact logs.
- Kiểm tra nguồn/phát hành của collection và image, đặc biệt khi nâng plugin kết nối hoặc cloud API.

**Không cần có credential production để biết `ansible-core` hoặc collection version của một EE image.** Dùng lệnh chỉ đọc trong image. Muốn chứng minh plugin hoạt động ở production, chọn nguồn evidence theo RBAC và chính sách của tổ chức.

## 26. Bài tập thực hành

### Bài tập A — Hai Python khác nhau

Một CI runner có:

```text
python3 --version            → Python A
ansible --version            → ansible-core X; Python B
python3 -m pip show jmespath → package tồn tại
```

Nhưng task `community.general.json_query` báo không tìm thấy `jmespath`.

**Câu hỏi:** có thể kết luận filter hỏng không?

**Gợi ý đáp án:** Chưa. Python A và B khác nhau; dependency có ở Python A không bảo đảm Python B thấy nó. Kiểm tra interpreter của Ansible trong EE/venv, import `jmespath` ở chính interpreter ấy, và FQCN filter bằng `ansible-doc -t filter`.

### Bài tập B — Collection cài nhưng chưa dùng

`ansible-galaxy collection list` cho thấy `community.docker`, nhưng repository hiện chỉ quản lý cấu hình Linux qua `ansible.builtin.copy` và `ansible.builtin.service`.

**Câu hỏi:** ghi `community.docker` vào mục “đang sử dụng” được không?

**Gợi ý đáp án:** Chỉ có thể ghi **installed**. Cần xem mã nguồn/roles/CI jobs có tham chiếu hoặc dùng `community.docker` không, và nếu có thì mức evidence tương ứng. Một collection được cài không tự chứng minh nó cần thiết cho dự án.

### Bài tập C — Plugin được tìm thấy ở hai đường dẫn

Một máy có hai bản `ansible.posix` ở hai collection paths; sau nâng cấp lệnh `ansible-galaxy collection list` vẫn thấy bản mới, nhưng job chạy giống bản cũ.

**Câu hỏi:** kiểm tra gì?

**Gợi ý đáp án:** Xác minh **runtime thật** (EE/laptop), thứ tự collection paths, FQCN được giải quyết và file nguồn qua `ansible-doc -F` nếu phù hợp; ghi version/path thực và thử lại trên cùng môi trường của job. Không chỉ dựa vào bản mới xuất hiện ở một vị trí cài đặt.

### Bài tập D — Managed host Python quá cũ

Controller nâng `ansible-core` thành công và syntax-check pass. Một số máy Linux cũ không chạy được `ansible.builtin.setup`.

**Câu hỏi:** sao việc nâng Python controller chưa đủ?

**Gợi ý đáp án:** Remote Linux modules cần Python phù hợp **ở managed node**. Xem Python target support matrix của version `ansible-core` mới, dùng `raw` trên lab nếu phù hợp để quan sát Python hiện có, sau đó chuẩn bị interpreter/OS theo kế hoạch. Syntax-check không thực thi remote module.

### Bài tập E — Callback và inventory plugin

Sau khi đổi EE, AWX hiển thị output khác và inventory từ cloud thiếu một nhóm host.

**Câu hỏi:** kiểm kê bổ sung những gì?

**Gợi ý đáp án:** Callback plugin và `stdout_callback`, inventory plugin FQCN/version, inventory plugin configuration, cache và Python/cloud SDK dependencies, cùng EE digest/SCM revision của job. Kiểm tra inventory sync và events thật; không tự kết luận lỗi do `ansible-core`.

## 27. Checklist kiểm kê trước khi phê duyệt nâng cấp

- [ ] Xác định **đúng runtime thực thi job**: laptop/venv/CI/EE/AWX.
- [ ] Ghi version `ansible-core`, Python executable và Python version trong runtime.
- [ ] Ghi `ansible.cfg` hiệu lực, config/collection/plugin paths, environment overrides.
- [ ] Phân biệt gói `ansible` và `ansible-core`, xác định nguồn phân phối.
- [ ] Có danh sách collections **tên, version, path** từ môi trường thật.
- [ ] Có danh sách FQCN thực sự được project tham chiếu, không đánh đồng với các plugins có sẵn.
- [ ] Đã dùng `ansible-doc` để xác minh module và đúng plugin type.
- [ ] Đã rà connection, inventory, filter, lookup, callback, strategy, become và custom plugins.
- [ ] Đã xác định các Python/system dependencies của module/plugin quan trọng.
- [ ] Đã kiểm kê Python/OS ở **Linux managed nodes** và yêu cầu PowerShell/network OS ở các nền tảng khác.
- [ ] Đã ghi inventory sources, host groups, config/vars plugin và nguồn extra vars của AWX/CI.
- [ ] Có SCM revision, EE image digest, Job ID và kết quả smoke/integration tests đại diện.
- [ ] Đã đối chiếu source/candidate versions với support matrix và porting guides chính thức.
- [ ] Đã pin phiên bản phù hợp trong requirements/EE definition, phân biệt baseline với candidate.
- [ ] Đã kiểm tra syntax, host list, smoke tests và các nhánh quan trọng trên staging.
- [ ] Có kế hoạch rollback image/version và xử lý những host/plugin không tương thích.
- [ ] Không thu thập hoặc đăng secrets, inventory dumps hay verbose logs không được bảo vệ.
- [ ] Báo cáo phản ánh **bằng chứng thật**, ghi rõ trường chưa xác nhận thay vì suy đoán.

## Ghi nhớ

- **Kiểm kê trước khi nâng cấp** phải bao gồm `ansible-core`, Python, collections và **các plugin đang sử dụng**, không chỉ lệnh `ansible --version`.
- **Nơi thực thi quyết định dependencies**: Python/collections trong controller/EE khác với Python trên remote Linux hoặc PowerShell trên Windows.
- **Installed, resolved, referenced và executed là bốn mức bằng chứng khác nhau**.
- `ansible-galaxy collection list` giúp thấy tên/version/path, `ansible-doc -t` giúp tra đúng loại plugin, `-F` giúp tìm file nguồn.
- **Connection, inventory, filter và callback plugins có thể hoạt động mà không hiện như module task**; phải rà cấu hình, inventory và các biểu thức Jinja2.
- **Baseline có revision/digest/Job ID và manifest** giúp so sánh trước–sau nâng cấp; pin version và thử trên staging giúp giảm rủi ro.
- **Không nhầm syntax-check với kiểm chứng runtime**, và không đưa secrets vào báo cáo kiểm kê.

### Tài liệu tham khảo

- [Ansible — ansible command-line tool](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html): version, config file, Python và module search path.
- [Ansible — ansible-doc](https://docs.ansible.com/projects/ansible/latest/cli/ansible-doc.html): tra module/plugin theo type, `--list` và `--list_files`.
- [Ansible — ansible-galaxy](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html): `collection list`, cài collection và tùy chọn CLI.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): `requirements.yml`, version constraints và collection paths.
- [Ansible — ansible-config](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html): đọc cấu hình và thiết lập đang có hiệu lực.
- [Ansible — Releases and maintenance](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html): Python support matrix cho controller/target và vòng đời `ansible-core`.
- [Ansible — Connection plugins](https://docs.ansible.com/projects/ansible/latest/plugins/connection.html): plugin selection và `ansible-doc -t connection`.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): inventory plugin types, caching và `ansible-doc -t inventory`.
- [Ansible — Plugin overview](https://docs.ansible.com/projects/ansible/latest/plugins/plugins.html): plugin types, tên và cách sử dụng.
- [Ansible — Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/): runtime dependencies và EE images.
- [Ansible — Validating tasks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn check/diff mode.
