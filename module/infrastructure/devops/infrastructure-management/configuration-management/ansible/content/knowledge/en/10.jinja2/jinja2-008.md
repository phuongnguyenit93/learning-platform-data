# Sử dụng lookup và query với nhận thức về nơi dữ liệu được đọc

Trong Ansible, biến Jinja2 có thể đến từ inventory, facts của máy đích, kết quả module hoặc dữ liệu được **tra cứu trong lúc playbook chạy**. Hai hàm `lookup()` và `query()` giúp gọi **lookup plugin** để lấy dữ liệu từ file, biến môi trường, danh sách tên host, hệ thống quản lý bí mật hoặc những nguồn khác.

Điểm dễ gây nhầm nhất là **lookup plugin được thực thi ở phía máy điều khiển Ansible (control node hoặc execution environment)**. Ví dụ, `lookup('ansible.builtin.file', '/etc/app.conf')` đọc file ở phía chạy Ansible; nó không tự SSH đến từng máy được quản lý để đọc `/etc/app.conf` của máy đó. Tương tự, `lookup('ansible.builtin.env', 'HOME')` đọc biến môi trường của tiến trình chạy Ansible, không phải `HOME` của tài khoản SSH trên managed node.

Bài này thuộc phần **Jinja2** trong chương trình tự động hóa cấu hình hạ tầng bằng Ansible. Sau bài, bạn sẽ phân biệt được nơi dữ liệu được đọc, chọn đúng `lookup` hoặc `query`, dùng kết quả với `loop`, quản lý đường dẫn và bí mật, đồng thời kiểm tra dữ liệu đúng nguồn trước khi triển khai playbook trên nhiều host.

## 1. Phân biệt nơi xử lý Jinja2 và nơi module thực thi

Trong tình huống quản lý Linux qua SSH, mô hình đơn giản:

```text
Control node / Ansible Execution Environment
  ├── Playbook, inventory, templates, collections
  ├── Jinja2 đánh giá biểu thức và gọi lookup/query plugin
  │     ├── lookup('ansible.builtin.file', ...): file ở phía control
  │     ├── lookup('ansible.builtin.env', ...): environment ở phía control
  │     └── query('ansible.builtin.fileglob', ...): file ở phía control
  │
  └── Connection plugin (ví dụ SSH)
          │
          ├── Managed node: web01
          │     ├── /etc/os-release
          │     └── ansible.builtin.slurp / stat / command ...
          │
          └── Managed node: web02
                ├── /etc/os-release
                └── ansible.builtin.slurp / stat / command ...
```

Có hai câu hỏi khác nhau cần trả lời khi đọc một task:

1. **Biểu thức Jinja2 lấy dữ liệu từ đâu?** Với lookup plugin thông thường, plugin chạy trên control node/EE. Tùy plugin, dữ liệu có thể là file hoặc biến môi trường cục bộ, hay thông tin lấy từ một dịch vụ bên ngoài mà control node kết nối tới.
2. **Module thay đổi/quan sát tài nguyên ở đâu?** Với một task thông thường trong play chạy qua SSH, module như `ansible.builtin.stat` hoặc `ansible.builtin.slurp` thao tác trên managed node đang được xử lý.

Ví dụ:

```yaml
- name: Doc file tren control node vao bien
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', '/etc/hostname') }}"

- name: Kiem tra file tren managed node
  ansible.builtin.stat:
    path: /etc/hostname
  register: host_file
```

Task đầu dùng file ở **control node**. Task thứ hai kiểm tra file ở **managed node** và lưu thông tin vào `host_file`. Nếu có ba managed nodes, task đầu có thể trả cùng một nội dung file cục bộ cho cả ba host, còn task sau trả kết quả riêng từ từng host.

**Lưu ý:** Mô hình trên nói về lookup và module trong cấu hình mặc định phổ biến. Các lookup plugin có thể liên hệ hệ thống ngoài (Vault, API, DNS...) qua mạng; dữ liệu không nhất thiết *được lưu* trên control node, nhưng quá trình gọi plugin diễn ra từ phía control node/EE.

## 2. lookup() và query() giống và khác nhau thế nào?

Cả hai đều gọi **lookup plugin**, ví dụ:

```jinja2
{{ lookup('ansible.builtin.env', 'HOME') }}
{{ query('ansible.builtin.fileglob', '/opt/configs/*.yml') }}
```

Trong Ansible, `query()` được cung cấp như một cách gọi lookup plugin với kết quả **dạng danh sách**. `lookup()` theo mặc định thường trả kết quả **dạng chuỗi** phù hợp để chèn vào thông báo hoặc biến vô hướng; nếu plugin tạo nhiều phần tử, kiểu trả về mặc định có thể không phù hợp để đưa thẳng vào vòng lặp.

| Tiêu chí | `lookup()` | `query()` |
| --- | --- | --- |
| Công dụng | Tra cứu dữ liệu bằng lookup plugin | Tra cứu qua cùng hệ thống lookup plugin |
| Dạng kết quả mặc định | Thường là chuỗi, phụ thuộc plugin và ngữ cảnh | Danh sách các kết quả |
| Dùng trong `loop` | Dùng `wantlist=True` nếu cần danh sách | Thường là lựa chọn thuận tiện |
| Ví dụ | `lookup('ansible.builtin.env', 'HOME')` | `query('ansible.builtin.fileglob', pattern)` |
| Nơi plugin chạy | Phía control node/EE | Phía control node/EE |
| Có tự kết nối SSH để đọc file máy đích? | Không | Không |

Khi muốn `lookup()` trả **danh sách**, dùng `wantlist=True`:

```yaml
- name: Lay danh sach file bang lookup
  ansible.builtin.debug:
    msg: >-
      {{ lookup('ansible.builtin.fileglob',
                playbook_dir ~ '/files/*.txt',
                wantlist=True) }}
```

Cách này tương đương về mục đích nhận danh sách với:

```yaml
- name: Lay danh sach file bang query
  ansible.builtin.debug:
    msg: >-
      {{ query('ansible.builtin.fileglob',
               playbook_dir ~ '/files/*.txt') }}
```

`query()` không phải là lệnh truy vấn SQL hay API riêng của Ansible. Nó vẫn dùng tên lookup plugin ở đối số đầu tiên và các tham số tương ứng với plugin đó.

### 2.1. Chọn cách gọi theo nhu cầu thực tế

- **Một giá trị vô hướng:** `lookup('ansible.builtin.env', 'APP_ENV')` có thể phù hợp.
- **Nhiều file, nhiều host hoặc nhiều phần tử cho `loop`:** ưu tiên `query(...)` hoặc `lookup(..., wantlist=True)`.
- **Dữ liệu từ máy đích:** xem xét các module như `ansible.builtin.slurp`, `ansible.builtin.stat` hoặc `ansible.builtin.command`; chỉ dùng lookup phù hợp khi cần nguồn do lookup plugin cung cấp.
- **Dữ liệu bí mật:** dùng lookup plugin/Vault hoặc cơ chế secret manager thích hợp, đồng thời bảo vệ đầu ra và quyền truy cập.

Đọc tài liệu **đúng lookup plugin** trước khi suy luận định dạng kết quả. Danh sách do `query()` trả về có thể chứa chuỗi, dictionary hoặc đối tượng theo ngữ nghĩa plugin; `query()` chỉ đảm bảo dạng bao ngoài là danh sách.

## 3. Đọc file trên control node bằng ansible.builtin.file

Một ví dụ rất phổ biến là sử dụng nội dung file cục bộ để tạo thông báo hoặc cấu hình.

Giả sử dự án:

```text
ansible-jinja2-lab/
├── inventory.ini
├── site.yml
└── files/
    └── banner.txt
```

Nội dung file `files/banner.txt`:

```text
Ung dung demo-api - moi truong lab
```

Trong playbook, dùng:

```yaml
- name: Lay noi dung banner tren control node
  ansible.builtin.set_fact:
    banner_content: >-
      {{ lookup('ansible.builtin.file', playbook_dir ~ '/files/banner.txt') }}

- name: Hien thi banner
  ansible.builtin.debug:
    var: banner_content
```

`playbook_dir` là biến đặc biệt chứa thư mục của playbook; toán tử `~` trong Jinja2 nối chuỗi. Cách viết này làm rõ **đường dẫn file ở phía control node**. Plugin `ansible.builtin.file` đọc nội dung file thành chuỗi. Tùy tham số plugin, việc loại bỏ ký tự xuống dòng hoặc khoảng trắng ở đầu/cuối có thể xảy ra; đừng mặc định nó giữ nguyên từng byte.

### 3.1. Đường dẫn tương đối và ngữ cảnh role

Viết `lookup('ansible.builtin.file', 'files/banner.txt')` thường hoạt động khi file nằm trong đường tìm kiếm mà Ansible xác định dựa trên **playbook hoặc role đang chạy**. Nó **không đơn giản đồng nghĩa** đường dẫn tương đối với nơi bạn đứng trong terminal.

Khi refactor task vào role, đường tìm file có thể chịu ngữ cảnh role. Để tránh nhầm trong ví dụ lab, bài này dùng `playbook_dir ~ '/files/banner.txt'`. Với role tái sử dụng, hãy tận dụng cấu trúc file của role và cơ chế tìm đường dẫn đã được Ansible định nghĩa; khi cần có thể quan sát biến `ansible_search_path` để chẩn đoán.

### 3.2. Kết hợp lookup với module copy

Dùng nội dung file ở control node để tạo file trên managed node:

```yaml
- name: Ghi banner vao managed node
  ansible.builtin.copy:
    dest: /tmp/demo-banner.txt
    content: "{{ lookup('ansible.builtin.file', playbook_dir ~ '/files/banner.txt') }}"
    mode: "0644"
```

**Luồng dữ liệu:** nội dung `files/banner.txt` được lookup đọc ở control node, Ansible truyền giá trị đó tới module `copy`, rồi module ghi file **trên managed node**. Hai bước này có vị trí thực thi khác nhau.

Với nhu cầu **chỉ sao chép nguyên file**, cách ngắn và rõ hơn là dùng trực tiếp `ansible.builtin.copy` với `src` và `dest`:

```yaml
- name: Sao chep file co san len managed node
  ansible.builtin.copy:
    src: files/banner.txt
    dest: /tmp/demo-banner.txt
    mode: "0644"
```

Không cần gọi `lookup('file')` cho mọi thao tác copy. Dùng lookup khi **thực sự cần nội dung file như một giá trị** để kết hợp vào template, biến hoặc biểu thức.

### 3.3. Lỗi thường gặp khi file không tồn tại

Nếu `files/banner.txt` chưa có trên control node, lookup `file` sẽ báo lỗi tìm file. Việc file có mặt trên managed node **không sửa được** lỗi này. Hãy kiểm tra:

1. Vị trí file thực tế ở control node/EE.
2. Thư mục playbook, role và `ansible_search_path`.
3. Quyền đọc file của tiến trình chạy Ansible.
4. Đường dẫn được tạo từ biến Jinja2 có đúng môi trường không.

Không nên dùng một giá trị mặc định tùy tiện để che lỗi khi file là đầu vào bắt buộc của cấu hình.

## 4. Đọc biến môi trường của control node bằng ansible.builtin.env

Một lookup khác là `ansible.builtin.env`:

```yaml
- name: Xem HOME cua moi truong chay Ansible
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'HOME') }}"
```

Nó đọc `HOME` của **tiến trình đang chạy Ansible**. Trong CI hoặc Ansible Execution Environment dạng container, kết quả có thể là thư mục home **bên trong container/runner**, không phải thư mục home trên máy phát triển và không phải home của `ansible_user` trên managed node.

### 4.1. Biến môi trường không phải biến inventory

| Biểu thức | Dữ liệu đọc từ đâu? |
| --- | --- |
| `lookup('ansible.builtin.env', 'HOME')` | Environment của tiến trình chạy Ansible ở control node/EE |
| `ansible_user` | Biến cấu hình người dùng kết nối, có thể từ inventory và các nguồn ưu tiên khác |
| `ansible_facts['env']` (nếu đã gather facts) | Fact về môi trường được thu thập từ **managed node** |
| `inventory_hostname` | Tên host logic trong inventory |

Đừng dùng giá trị của `lookup('env', 'HOME')` để suy luận đường dẫn home của tài khoản SSH `deploy` trên máy đích. Tương tự, biến môi trường của tiến trình Ansible trong CI có thể không giống biến môi trường của shell tương tác trên control node.

### 4.2. Xử lý biến môi trường thiếu

Khi biến môi trường chưa được đặt, lookup `env` thường trả về chuỗi rỗng theo mặc định. Bạn có thể dùng:

```yaml
- name: Lay moi truong voi fallback
  ansible.builtin.set_fact:
    target_env: >-
      {{ lookup('ansible.builtin.env', 'DEPLOY_ENV') | default('dev', true) }}
```

Tham số `true` của filter `default` cho phép dùng fallback ngay cả khi đầu vào là chuỗi rỗng. Nếu `DEPLOY_ENV` bắt buộc, hãy dừng bằng `ansible.builtin.assert` thay vì tự chọn môi trường, đặc biệt khi thao tác có thể thay đổi hạ tầng.

Với cấu hình nhạy cảm như môi trường production, nên xác định rõ nguồn giá trị và kiểm tra giá trị bằng whitelist `['dev', 'staging', 'prod']` trước khi xây đường dẫn hoặc chọn inventory.

## 5. Dùng query() với fileglob và loop

Một bài toán thường gặp là triển khai nhiều file cấu hình có sẵn trên control node. Lookup plugin `ansible.builtin.fileglob` tìm tên file khớp một mẫu glob **ở phía control node**.

Giả sử dự án có:

```text
ansible-jinja2-lab/
└── files/
    ├── alpha.conf
    ├── beta.conf
    └── readme.txt
```

Dùng `query()` để lấy **danh sách đường dẫn** file `.conf`:

```yaml
- name: Liet ke file cau hinh cuc bo
  ansible.builtin.debug:
    msg: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

Dùng trong `loop`:

```yaml
- name: Chep cac file .conf tu control node len managed node
  ansible.builtin.copy:
    src: "{{ item }}"
    dest: "/tmp/{{ item | basename }}"
    mode: "0644"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

Trong lệnh này:

- `query('ansible.builtin.fileglob', ...)` trả danh sách các file phù hợp **ở control node**.
- `loop` chạy task cho từng phần tử, biến `item` chứa đường dẫn file nguồn.
- `ansible.builtin.copy` lấy `src` từ control node và ghi file `dest` **trên mỗi managed node được chọn**.
- `basename` lấy tên file cuối cùng để đặt tên file đích.

`fileglob` không phải lệnh liệt kê file trên managed node và không phải công cụ tìm đệ quy qua mọi thư mục con. Hãy kiểm tra mẫu glob và đường dẫn cụ thể trước khi dùng cho những thay đổi cấu hình.

### 5.1. Vì sao query phù hợp với loop?

Nếu viết:

```yaml
loop: "{{ lookup('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

lookup mặc định thường trả **chuỗi** thay vì danh sách, làm `loop` không nhận được kiểu dữ liệu như mong đợi.

Hai cách được khuyến nghị:

```yaml
# Cach 1: query tra danh sach
loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

```yaml
# Cach 2: lookup kem wantlist
loop: "{{ lookup('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf', wantlist=True) }}"
```

Đây là lý do nhiều dự án chọn `query()` làm mặc định khi gọi lookup plugin để tạo dữ liệu cho `loop`.

### 5.2. Dữ liệu trong danh sách có thể khác nhau theo plugin

`query()` chỉ nói rằng **giá trị trả về là danh sách**. Ví dụ `fileglob` trả danh sách đường dẫn; `ansible.builtin.sequence` trả các phần tử của một dãy; plugin khác có thể trả object. Trước khi dùng `item.path` hay `item.name`, hãy kiểm tra dạng từng phần tử mà plugin thực sự trả về.

Ví dụ một dãy đơn giản độc lập với file trên đĩa:

```yaml
- name: Hien thi ba so trong mot day
  ansible.builtin.debug:
    msg: "Lan {{ item }}"
  loop: "{{ query('ansible.builtin.sequence', 'start=1 end=3') }}"
```

Kết quả là ba lần hiển thị tương ứng các phần tử từ 1 đến 3. Để làm phép cộng hoặc so sánh số, chuyển kiểu theo mục đích vì phần tử của một số plugin có thể là chuỗi.

## 6. Đọc dữ liệu trên managed node: dùng module phù hợp

Đây là phần phân biệt quan trọng nhất.

### 6.1. File trên control node và file trên managed node

Giả sử trên control node có:

```text
/etc/demo-api/config.yml
```

Và trên máy `web01` cũng có đường dẫn cùng tên. Hai file này có thể có **nội dung khác nhau**.

```yaml
- name: Doc file tren control node
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', '/etc/demo-api/config.yml') }}"

- name: Kiem tra file tren web01
  ansible.builtin.stat:
    path: /etc/demo-api/config.yml
  register: remote_config_stat
```

Task `stat` chỉ cho bạn thuộc tính, sự tồn tại, checksum nếu có; nó **không trực tiếp trả nội dung file**. Muốn lấy nội dung file từ máy đích, sử dụng module `ansible.builtin.slurp` trong trường hợp phù hợp.

### 6.2. Đọc nội dung từ managed node bằng slurp

```yaml
- name: Lay noi dung /etc/os-release tu tung host Linux
  ansible.builtin.slurp:
    src: /etc/os-release
  register: remote_os_release

- name: In dong dau sau khi giai ma
  ansible.builtin.debug:
    msg: "{{ (remote_os_release.content | b64decode).splitlines()[0] }}"
```

`slurp` đọc file **trên managed node** rồi trả nội dung được mã hóa base64 vào trường `content`. Filter `b64decode` trong Jinja2 giải mã về chuỗi để xử lý trên phía Ansible. Với file nhị phân, cần thận trọng vì giải mã thành chuỗi có thể không phù hợp; `slurp` cũng cần đủ bộ nhớ để giữ dữ liệu đã mã hóa.

Nếu đang nạp file nhạy cảm trên managed node, tránh `debug` nội dung và sử dụng `no_log: true` cho task cần bảo vệ đầu ra.

### 6.3. Dùng fetch nếu muốn đưa file về control node

Khi mục tiêu là **sao chép file từ managed node về control node**, dùng `ansible.builtin.fetch`:

```yaml
- name: Lay file trang thai tu managed node ve control node
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: collected/
```

Theo cách dùng mặc định, Ansible có thể tạo cấu trúc thư mục dưới `collected/` để phân biệt các host nguồn và đường dẫn tương ứng. `fetch` phục vụ thu thập file, còn `slurp` phù hợp khi bạn cần dữ liệu nội dung ngay trong biến của playbook.

| Nhu cầu | Cơ chế nên dùng | Nơi đọc dữ liệu |
| --- | --- | --- |
| Lấy chuỗi từ `files/banner.txt` của dự án | `lookup('ansible.builtin.file', ...)` | Control node/EE |
| Lấy biến môi trường của runner | `lookup('ansible.builtin.env', ...)` | Control node/EE |
| Liệt kê các file theo glob của dự án | `query('ansible.builtin.fileglob', ...)` | Control node/EE |
| Kiểm tra file `/etc/os-release` trên host | `ansible.builtin.stat` | Managed node |
| Đọc nội dung file trên host vào biến | `ansible.builtin.slurp` | Managed node |
| Sao chép file từ host về máy điều khiển | `ansible.builtin.fetch` | Managed node → Control node |

Vì sao điều này quan trọng? Nếu bạn viết playbook kiểm tra 100 máy nhưng dùng `lookup('file', '/etc/os-release')`, bạn có thể vô tình đọc **một file duy nhất ở control node** 100 lần rồi tưởng là đã kiểm tra hệ điều hành của 100 máy.

## 7. delegate_to, become và connection có thay nơi lookup đọc dữ liệu không?

Một số task được `delegate_to` để chạy module trên host khác. Nhưng **lookup plugin vẫn được đánh giá từ phía Ansible control node/EE**, không tự chuyển quá trình đọc file cục bộ sang host được delegate.

Ví dụ:

```yaml
- name: Thuc thi debug duoc delegate
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'HOME') }}"
  delegate_to: web02
```

Biểu thức `lookup('env', 'HOME')` vẫn đọc biến môi trường **ở nơi Ansible đang chạy**. Việc delegate module/task không biến nó thành `HOME` của `web02`.

Tương tự:

```yaml
- name: Kiem tra file voi become
  ansible.builtin.stat:
    path: /etc/shadow
  become: true
  register: protected_file
```

`become: true` thay quyền thực thi module trên managed node theo cơ chế được cấu hình; nó **không cấp thêm quyền đọc file cục bộ của control node cho lookup plugin**.

Một số điều cần phân biệt:

- `delegate_to` thay **host thực thi tác vụ/module** khi task và module hỗ trợ delegation; nó không biến lookup cục bộ thành đọc file từ host delegate.
- `become` ảnh hưởng quyền ở **ngữ cảnh thực thi module được nâng quyền**; nó không thay đổi danh tính của tiến trình Ansible đang đọc file bằng lookup.
- `ansible_connection=local` khiến module thông thường chạy tại control node; khi đó cả file của module và file của lookup có thể nằm trên cùng một máy. Điều này dễ che nhầm lẫn khi chuyển lab sang máy Linux được quản lý qua SSH.
- Một lookup plugin kết nối dịch vụ bên ngoài vẫn thực hiện kết nối từ phía control node/EE theo cấu hình và quyền của plugin.

## 8. Kết hợp lookup với inventory, hostvars và biến Jinja2

Lookup có thể dùng giá trị biến hiện tại để chọn file hoặc nguồn dữ liệu; khi một play chạy trên nhiều host, biểu thức được đánh giá trong ngữ cảnh biến của từng host.

Ví dụ inventory:

```ini
[web]
web01 ansible_host=192.0.2.11 environment_name=dev
web02 ansible_host=192.0.2.12 environment_name=prod
```

Thư mục dự án:

```text
ansible-jinja2-lab/
└── files/
    ├── dev-banner.txt
    └── prod-banner.txt
```

Task:

```yaml
- name: Doc banner dung voi moi truong cua host
  ansible.builtin.set_fact:
    banner_for_host: >-
      {{ lookup('ansible.builtin.file',
                playbook_dir ~ '/files/' ~ environment_name ~ '-banner.txt') }}
```

Khi chạy trên `web01`, lookup có thể chọn `dev-banner.txt`; khi chạy trên `web02`, nó chọn `prod-banner.txt`. **Cả hai file vẫn được đọc trên control node**, chứ không nằm trên hai máy web.

### 8.1. Kiểm tra biến trước khi ghép thành đường dẫn

Không nên dùng trực tiếp một tên môi trường không kiểm soát để ghép đường dẫn file. Nên xác nhận trước:

```yaml
- name: Xac nhan moi truong duoc phep
  ansible.builtin.assert:
    that:
      - environment_name in ['dev', 'prod']
    fail_msg: "Chi chap nhan dev hoac prod"
```

Sau đó mới gọi `lookup('file', ...)`. Điều này tránh lỗi chọn nhầm file và làm rõ phạm vi môi trường mà dự án cho phép.

### 8.2. Đọc danh sách host qua query

Lookup plugin `ansible.builtin.inventory_hostnames` có thể tra tên host phù hợp một host pattern:

```yaml
- name: Hien thi cac host trong nhom web
  ansible.builtin.debug:
    msg: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
  run_once: true
```

Đây là **danh sách tên inventory**, không phải tập IP được quét trên mạng. Trong nhiều trường hợp, bạn cũng có thể sử dụng biến đặc biệt `groups['web']` thay vì gọi lookup, nếu cấu trúc inventory hiện tại đã cung cấp dữ liệu cần thiết.

Đừng suy luận `inventory_hostname` bằng `ansible_host`: tên host trong inventory là khóa logic; `ansible_host` là endpoint kết nối có thể thay đổi.

## 9. Bảo mật: lookup không tự làm dữ liệu trở nên an toàn

Nhiều lookup plugin được dùng để truy xuất secret từ môi trường, Vault hoặc dịch vụ quản lý bí mật. Chúng vẫn cần được kiểm soát như bất kỳ nguồn dữ liệu nhạy cảm nào.

### 9.1. Tránh in secret trong debug hoặc log

Không làm:

```yaml
# VI DU KHONG NEN DUNG VOI BI MAT THAT
- name: In gia tri nhay cam
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'APP_SECRET') }}"
```

Thay vào đó, chỉ truyền bí mật đến task cần nó, hạn chế output bằng `no_log: true` khi thích hợp và dùng cơ chế quản lý bí mật như Ansible Vault hoặc secret manager của tổ chức.

`no_log` giúp giảm dữ liệu lộ qua output task, nhưng không thay thế việc bảo vệ process environment, file, quyền sử dụng secret và hệ thống giám sát/log bên ngoài.

### 9.2. Đường dẫn và lệnh được tạo từ biến

Nếu một plugin chấp nhận đường dẫn, biểu thức hoặc lệnh, hãy xem giá trị đầu vào có thể bị điều khiển hay không. Đặc biệt, plugin `ansible.builtin.pipe` có thể chạy một lệnh **trên control node**. Không được đưa chuỗi lệnh do người dùng hoặc dữ liệu không tin cậy tạo ra vào đó mà không có thiết kế bảo vệ phù hợp.

Khi đặt giá trị lookup vào tham số lệnh shell trên managed node, cũng phải kiểm tra việc escaping và chọn module chuyên dụng thay cho shell nếu có thể. Dữ liệu do lookup trả về **không đương nhiên đáng tin cậy**, kể cả khi nó đến từ một hệ thống tích hợp.

### 9.3. Khác biệt quyền giữa máy cục bộ và máy đích

Nếu lookup đọc file cục bộ, quyền kiểm soát là của tiến trình Ansible ở control node/EE. Nếu module `slurp` đọc file trên managed node, quyền truy cập phụ thuộc tài khoản thực thi module và cấu hình `become`.

Không nên khắc phục lỗi lookup `file` bằng cách thêm `become: true` rồi mong nó đọc được file của root trên controller: đây là hai ngữ cảnh quyền khác nhau.

## 10. Thực hành: kiểm tra nơi dữ liệu thực sự được đọc

Bài lab đầu tiên dùng **localhost** để bạn kiểm tra cú pháp lookup và query ngay cả khi chưa có VM. Sau đó có một bài đối chiếu qua SSH để thấy rõ khác biệt với managed node.

### 10.1. Tạo cấu trúc lab

```text
ansible-jinja2-lab/
├── inventory.ini
├── site.yml
└── files/
    ├── banner.txt
    ├── alpha.conf
    └── beta.conf
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

File `files/banner.txt`:

```text
Cau hinh duoc quan ly tu control node
```

File `files/alpha.conf`:

```ini
name=alpha
```

File `files/beta.conf`:

```ini
name=beta
```

### 10.2. Viết playbook quan sát lookup/query

File `site.yml`:

```yaml
---
- name: Kiem tra lookup va query
  hosts: lab
  gather_facts: false

  tasks:
    - name: Lay chuoi tu file tren controller
      ansible.builtin.set_fact:
        banner_text: >-
          {{ lookup('ansible.builtin.file',
                    playbook_dir ~ '/files/banner.txt') }}

    - name: Lay danh sach file conf tren controller
      ansible.builtin.set_fact:
        conf_files: >-
          {{ query('ansible.builtin.fileglob',
                   playbook_dir ~ '/files/*.conf') }}

    - name: Xac minh gia tri da doc
      ansible.builtin.assert:
        that:
          - "'control node' in banner_text"
          - "conf_files | length == 2"
        fail_msg: "Thieu banner hoac file *.conf trong thu muc files"

    - name: In ket qua khong nhay cam
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          banner: "{{ banner_text }}"
          matched_files: "{{ conf_files | map('basename') | list }}"

    - name: Duyet tung file conf bang query
      ansible.builtin.debug:
        msg: "File: {{ item | basename }}"
      loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

Những điểm cần quan sát:

- `banner_text` chứa nội dung file `files/banner.txt` của control node.
- `conf_files` là danh sách hai file `.conf` do `query('fileglob')` trả về.
- Task `assert` kiểm tra dữ liệu mong đợi, không đổi cấu hình hệ thống.
- `map('basename') | list` biến danh sách đường dẫn thành danh sách tên file dễ đọc.
- Task cuối duyệt từng file bằng `loop`, không SSH để tìm file trên managed node.

### 10.3. Kiểm tra và chạy

Từ thư mục `ansible-jinja2-lab/`:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

Khi thành công, bạn sẽ thấy `assert` báo đạt, `banner` chứa câu "Cau hinh duoc quan ly tu control node" và `matched_files` chứa `alpha.conf`, `beta.conf`. Thứ tự hiện ra có thể thay đổi theo hệ thống file và callback; bài này chỉ kiểm tra số lượng và tên.

Nếu chỉ chạy `--syntax-check`, bạn chưa kiểm chứng được các file đang tồn tại đúng đường dẫn hoặc dữ liệu trong chúng thỏa mãn điều kiện của bài lab. Việc lookup có thể xảy ra khi template được đánh giá **lúc thực thi**, nên chạy lab thật là bước kiểm chứng cần thiết.

### 10.4. Đối chiếu với managed node qua SSH

Với một VM Linux thử nghiệm được phép quản lý, giả sử inventory bổ sung:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
```

Địa chỉ `192.0.2.11` chỉ dùng minh họa; thay bằng VM lab thực. Tạo một playbook khác để chạy trên `web01`:

```yaml
---
- name: Kiem tra file cua managed node
  hosts: web
  gather_facts: false

  tasks:
    - name: Lay hostname tu file tren managed node
      ansible.builtin.slurp:
        src: /etc/hostname
      register: remote_hostname_file

    - name: So sanh hai nguon file
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          controller_file: "{{ lookup('ansible.builtin.file', playbook_dir ~ '/files/banner.txt') }}"
          managed_hostname: "{{ remote_hostname_file.content | b64decode | trim }}"
```

`controller_file` lấy từ file của **control node**; `managed_hostname` lấy từ file của **web01**. Đây là bằng chứng trực tiếp rằng hai cơ chế đọc dữ liệu từ hai nơi khác nhau.

Với hệ thống cần bảo vệ dữ liệu, không dùng `debug` để in nội dung file nhạy cảm. Ví dụ này chọn banner lab và hostname để minh họa.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `lookup('file', '/etc/hostname')` trả tên máy điều khiển | `file` đọc trên control node, không đọc từ từng managed node | Dùng `slurp` hoặc module thích hợp nếu cần nội dung ở host đích |
| `lookup('env', 'HOME')` khác `HOME` khi SSH vào host | Lookup đọc environment của runner/EE | Phân biệt env của control node với fact hoặc lệnh trên managed node |
| `fileglob` trả danh sách rỗng | Pattern không khớp file trên control node hoặc sai ngữ cảnh đường dẫn | Kiểm tra đường dẫn, `playbook_dir`, quyền đọc và file hiện có |
| `loop` báo cần list nhưng nhận string | Dùng `lookup()` mặc định với plugin trả nhiều phần tử | Dùng `query()` hoặc `lookup(..., wantlist=True)` |
| `Could not locate file in lookup` | Sai đường dẫn tương đối, thiếu file, thiếu quyền đọc tại controller | Xem vị trí file trong playbook/role và `ansible_search_path` |
| Lỗi lookup xảy ra dù SSH tới host thành công | Plugin bị lỗi khi chạy ở controller, độc lập với kết nối SSH của module | Kiểm tra controller/EE và nguồn dữ liệu của plugin |
| `delegate_to` mà lookup vẫn đọc file cũ | Delegation không di chuyển lookup sang delegate host | Dùng module trên delegate host nếu cần file ở đó |
| `become` không giúp lookup đọc được file | `become` áp dụng cho module phía managed node | Sửa quyền đọc tại controller hoặc chọn nguồn dữ liệu đúng |
| Module `slurp` trả dữ liệu khó đọc | Nội dung được base64 encode | Dùng `b64decode` cho văn bản phù hợp; giữ an toàn khi hiển thị |
| Lookup đọc được secret nhưng lộ qua log | Dùng `debug` hoặc diff/output không được bảo vệ | Tránh in secret, dùng `no_log` khi thích hợp và quản lý secret |
| Chạy trên CI thì lookup báo thiếu file | File chưa được đưa vào runner/Execution Environment hoặc đường dẫn khác | Kiểm tra artifact, mount, checkout và collection/plugin path |
| Lỗi `lookup plugin not found` | Sai FQCN, thiếu collection hoặc không đúng môi trường chạy Ansible | Kiểm tra `ansible-doc -t lookup <FQCN>`, `ansible-galaxy collection list` |

Khi chẩn đoán, hãy xác định thứ tự:

```text
Giá trị cần lấy là gì?
        |
        v
Nó nằm trên control node, managed node hay dịch vụ ngoài?
        |
        +-- Control node/EE --> lookup/query phù hợp
        |
        +-- Managed node ---> module stat/slurp/fetch/command theo mục đích
        |
        +-- Dịch vụ ngoài --> lookup/collection hoặc API plugin thích hợp
        |
        v
Đường dẫn, quyền, định dạng và kiểu dữ liệu
        |
        v
Dùng đúng kết quả string/list trong Jinja2, loop và module
```

Đừng sửa biến `inventory_hostname` hay vô hiệu hóa kiểm tra SSH khi lỗi thực sự xuất phát từ việc lookup tìm sai file trên control node.

## 12. Bài tập tự đánh giá

### Bài 1 — Xác định nguồn dữ liệu

Một play chạy trên `web01` và `web02` với task:

```yaml
- name: Doc hostname bang file lookup
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', '/etc/hostname') }}"
```

**Câu hỏi:** Nó in hostname của `web01` và `web02` hay giá trị từ đâu?

**Đáp án:** Nó đọc file `/etc/hostname` tại control node/EE. Nếu cần hostname thực của từng host, hãy dùng facts phù hợp (ví dụ `ansible_facts['hostname']` sau khi gather facts) hoặc `slurp`/`command` trên host đích.

### Bài 2 — Query và loop

```yaml
- name: Lap qua cac file
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

**Câu hỏi:** Danh sách file lấy ở đâu? `item` là gì?

**Đáp án:** Plugin liệt kê file khớp `*.conf` trên control node/EE. Mỗi `item` là một phần tử trong danh sách kết quả, với `fileglob` thường là đường dẫn file.

### Bài 3 — Đọc biến môi trường

**Câu hỏi:** Nếu Ansible chạy trong CI container với `HOME=/runner`, còn SSH user trên host có `HOME=/home/deploy`, `lookup('ansible.builtin.env', 'HOME')` cho giá trị nào?

**Đáp án:** Giá trị từ environment của tiến trình Ansible, ở đây là `/runner` nếu CI container đặt như mô tả.

### Bài 4 — Nhận dạng kiểu dữ liệu

**Câu hỏi:** Trong `loop`, vì sao `query('ansible.builtin.fileglob', ...) ` thường hợp lý hơn `lookup('ansible.builtin.fileglob', ...)`?

**Đáp án:** `loop` cần một danh sách. `query()` trả danh sách, còn `lookup()` mặc định thường trả chuỗi; cũng có thể dùng `lookup(..., wantlist=True)`.

### Bài 5 — Quyền và delegation

**Câu hỏi:** Một task có `delegate_to: web02` và `become: true` gọi `lookup('ansible.builtin.file', '/root/secret.txt')`. Nó có tự đọc file root trên `web02` không?

**Đáp án:** Không. Lookup vẫn được thực hiện từ phía control node/EE; quyền của tiến trình Ansible ở đó quyết định khả năng đọc file cục bộ. Nếu thật sự cần file trên host delegate, thiết kế một task dùng module phù hợp ở host đó và bảo vệ dữ liệu.

### Bài 6 — Chọn đúng giải pháp

Bạn cần đọc `/etc/demo-api/app.conf` trên 50 máy và so sánh với cấu hình mong muốn trong repository.

**Đề xuất:** Dùng file/tên biến trong repository làm **nguồn cấu hình mong muốn**. Lấy trạng thái thực tế ở từng managed node bằng module phù hợp (`stat`, `slurp` hoặc module chuyên dụng). So sánh kết quả trong playbook rồi dùng module có tính idempotent như `template`/`copy` khi cần áp dụng thay đổi có kiểm soát. Không dùng `lookup('file')` rồi coi đó là nội dung của tất cả managed nodes.

## 13. Checklist trước khi dùng lookup/query trong dự án

- [ ] Xác định chính xác dữ liệu nằm ở **control node/EE**, **managed node** hay một **dịch vụ bên ngoài**.
- [ ] Chọn đúng lookup plugin bằng FQCN và kiểm tra tài liệu, chẳng hạn `ansible-doc -t lookup ansible.builtin.file`.
- [ ] Khi dùng `loop`, truyền **list** bằng `query()` hoặc `lookup(..., wantlist=True)`.
- [ ] Với file cục bộ, kiểm tra đường dẫn trong ngữ cảnh playbook/role, có thể dùng `playbook_dir` và `ansible_search_path`.
- [ ] Với file trên máy đích, dùng module như `stat`, `slurp` hoặc `fetch` theo nhu cầu.
- [ ] Không giả định `delegate_to` hoặc `become` chuyển nơi lookup đọc file.
- [ ] Xác minh biến môi trường của **runner/EE**, đặc biệt khi chạy trong CI hoặc container.
- [ ] Dùng `assert` để kiểm tra các giá trị đầu vào có ảnh hưởng tới môi trường hoặc đường dẫn.
- [ ] Tránh in secrets hoặc giá trị lookup nhạy cảm; bảo vệ log bằng `no_log` và quản lý bí mật phù hợp.
- [ ] Phân biệt dữ liệu kết quả của plugin (chuỗi, danh sách, dictionary) trước khi dùng filter, vòng lặp hoặc module.
- [ ] Đã thử trong lab, xem `--syntax-check`, chạy trên host giới hạn và dùng `--check --diff` khi kiểm tra tác vụ thay đổi mà module hỗ trợ.

**Ghi nhớ:** `lookup()` và `query()` là cách Ansible dùng Jinja2 để tra cứu dữ liệu từ phía control node/Execution Environment. Tên plugin quyết định dữ liệu được lấy từ file, môi trường, inventory hay hệ thống ngoài. Hiểu đúng **nơi dữ liệu thực sự được đọc** sẽ giúp bạn thiết kế playbook, Jinja2, roles và quy trình kiểm tra cấu hình nhiều host chính xác, dễ tái lập và an toàn hơn.

