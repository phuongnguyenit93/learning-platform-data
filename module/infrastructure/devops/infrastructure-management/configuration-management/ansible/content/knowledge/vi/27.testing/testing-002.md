# Áp dụng `yamllint` và `ansible-lint` theo quy ước dự án

## 1. Mục tiêu: đưa kiểm tra chất lượng Ansible thành quy trình nhất quán

Ansible thường dùng YAML để mô tả inventory, playbook, role, biến, handler và cấu hình collections. Một tệp YAML có thể **đúng cú pháp nhưng vẫn triển khai sai**: chẳng hạn tác vụ dùng `shell` dù đã có module idempotent, quyền file nhạy cảm không được khai báo hoặc role tham chiếu module không tồn tại. Ngược lại, một tác vụ Ansible có ý nghĩa đúng nhưng lại khó review vì thụt lề, khoảng trắng và cách đặt tên không thống nhất.

Đối với hệ thống quản lý cấu hình nhiều máy, những khác biệt nhỏ này tích lũy thành rủi ro thực: CI nhận kết quả khác máy lập trình viên, playbook chỉ thất bại khi đến staging hoặc production, và người review khó phân biệt thay đổi chức năng với thay đổi định dạng.

Hai công cụ giải quyết hai lớp vấn đề bổ trợ nhau:

| Công cụ | Kiểm tra chính | Ví dụ vấn đề | Điều **không** bảo đảm |
|---|---|---|---|
| **`yamllint`** | Cú pháp và quy ước trình bày YAML | Thụt lề, dòng quá dài, khóa trùng, dấu cách thừa, boolean `yes`/`no` | Không hiểu đầy đủ module Ansible, kết nối SSH, idempotency hoặc kết quả chạy trên host |
| **`ansible-lint`** | Cấu trúc, mẫu viết và quy tắc chất lượng dành cho Ansible | Task thiếu `name`, module bị deprecated, rủi ro quyền file, lạm dụng `shell`, tên module không rõ ràng (tùy profile) | Không chứng minh playbook an toàn khi chạy thật hoặc tất cả trạng thái trên host đều đúng |
| **`ansible-playbook --syntax-check`** | Khả năng Ansible nạp và phân tích playbook | Cấu trúc play/task sai, action không nhận diện, tham số không phù hợp trong quá trình load | Không kiểm thử kết nối, hành vi runtime hay đầy đủ nhánh động |
| **`--check` / kiểm thử tích hợp** | Dự đoán và quan sát hành vi thay đổi ở môi trường thích hợp | Cấu hình khác thực tế, task cần dữ liệu runtime, handler không chạy như mong đợi | Check mode không được mọi module hỗ trợ đầy đủ |

`ansible-lint` **đã tích hợp kiểm tra YAML qua quy tắc `yaml` dựa trên thư viện yamllint**, nhưng nó dùng một cấu hình mặc định riêng nếu dự án không cung cấp `.yamllint`. Vì vậy, khi muốn chạy cả hai công cụ độc lập, nhóm nên lưu **một cấu hình `.yamllint` dùng chung** để giảm mâu thuẫn giữa kết quả hai lệnh.

Sau bài học, bạn có thể xây dựng quy ước YAML/Ansible có version control, áp dụng kiểm tra tại máy cá nhân và CI, đọc mã lỗi, xử lý ngoại lệ có kiểm soát và nhận biết giới hạn của lint trước khi triển khai nhiều máy.

## 2. Tổ chức dự án để mọi người kiểm tra cùng một chuẩn

Ví dụ một repository quản trị hạ tầng:

```text
ansible-infra/
├── .yamllint                   # quy tắc định dạng YAML
├── .ansible-lint               # quy tắc và profile Ansible
├── ansible.cfg
├── requirements.yml            # collections cần thiết (nếu có)
├── requirements-dev.txt        # công cụ kiểm thử, ghim phiên bản trong dự án thật
├── inventories/
│   ├── development/
│   │   └── hosts.yml
│   ├── staging/
│   │   └── hosts.yml
│   └── production/
│       └── hosts.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── baseline/
        └── tasks/
            └── main.yml
```

Với cấu trúc này, `yamllint` có thể xem các tệp YAML của inventory, biến, playbook và role. `ansible-lint` tập trung đánh giá **nội dung Ansible** theo cách nó nhận diện từng loại tệp; không nên xem việc một tệp `inventories/.../hosts.yml` không có lỗi từ `ansible-lint` là bằng chứng mọi biến inventory hợp lệ ở runtime.

Các tệp `.yamllint`, `.ansible-lint` và quy định phiên bản công cụ nên được commit cùng mã Ansible. Khi quy tắc thay đổi, thay đổi đó được review như một phần của dự án. Thực thi lệnh từ **thư mục gốc repository** để công cụ tìm đúng cấu hình, role, collection và phụ thuộc.

## 3. Cài công cụ trong môi trường điều khiển dành cho kiểm thử

`yamllint` và `ansible-lint` là công cụ chạy ở **máy điều khiển/CI**, không cần cài vào tất cả máy được quản lý. Có thể thử nghiệm trong Python virtual environment:

```bash
# Trên Linux/macOS, từ thư mục gốc dự án
python3 -m venv .venv
. .venv/bin/activate

# Lần đầu khám phá công cụ; với CI cần ghim phiên bản tương thích
python -m pip install --upgrade pip
python -m pip install ansible-core yamllint ansible-lint

ansible --version
yamllint --version
ansible-lint --version
```

Trên Windows, script kích hoạt virtual environment sẽ khác và **Ansible controller thông thường cần chạy trên hệ điều hành được Ansible hỗ trợ** (ví dụ Linux/WSL/container); không nên suy luận các lệnh Linux trên chạy nguyên dạng trong PowerShell.

Trong dự án thực, chọn và **ghim bộ phiên bản đã kiểm thử cùng nhau** vào `requirements-dev.txt`, rồi dùng:

```bash
python -m pip install -r requirements-dev.txt
```

Nếu playbook cần collection từ Galaxy, cài những collection đã được chốt phiên bản trước khi lint:

```bash
ansible-galaxy collection install -r requirements.yml
```

Tên `requirements.yml` ở đây tuân theo định dạng của Ansible Galaxy; nó không thay thế `requirements-dev.txt` của pip. Những ví dụ chỉ sử dụng `ansible.builtin.*` có thể không cần collection bổ sung; nếu dự án dùng `ansible.posix`, `community.general`, `cisco.ios`... thì controller/CI cần có đúng các collections để `ansible-lint` phân giải module và chạy syntax check. Hãy xem `ansible --version`, `ansible-galaxy collection list` và tài liệu tương thích khi nâng cấp.

## 4. Thiết lập quy ước YAML bằng `.yamllint`

Tại thư mục gốc, tạo tệp `.yamllint` với quy tắc chung cho nhóm:

```yaml
# .yamllint
---
extends: default

rules:
  document-start:
    present: true
    level: warning

  indentation:
    spaces: 2
    indent-sequences: consistent

  line-length:
    max: 120
    level: warning

  truthy:
    allowed-values: ['true', 'false']
    check-keys: false

  trailing-spaces: enable
  key-duplicates: enable
  new-line-at-end-of-file: enable
```

Đây là **ví dụ một chính sách nhóm**, không phải chính sách mặc định bắt buộc của Ansible. Nhóm có thể chọn độ rộng dòng khác và chuyển `level: warning` thành `error` sau khi đã chuẩn hóa code. `extends: default` giữ các quy tắc khác của yamllint, như dấu hai chấm và dấu phẩy, trừ những phần được ghi đè.

Ý nghĩa các điểm chính:

| Quy tắc | Quy ước đề xuất | Vì sao có ích |
|---|---|---|
| `document-start` | Khuyến nghị đầu tài liệu có `---` | Dễ nhận biết ranh giới tài liệu; có thể giữ `warning` khi chuyển đổi repository cũ |
| `indentation` | Hai dấu cách, không dùng tab | Dễ review play/task/vars lồng nhau |
| `line-length` | Giới hạn cảnh báo 120 ký tự | Giảm khó khăn khi review diff; không ép tách các biểu thức bất khả phân tách |
| `truthy` | Ưu tiên `true`/`false` | Giảm nhập nhằng các biểu diễn `yes`/`no`, `on`/`off` của YAML |
| `key-duplicates` | Không cho phép trùng khóa mapping | Tránh giá trị bị che bởi khóa cùng tên |
| `trailing-spaces` | Không có khoảng trắng cuối dòng | Diff sạch, tránh lỗi trình bày khó nhận ra |
| `new-line-at-end-of-file` | Luôn có newline cuối tệp | Dễ ghép file, review và xử lý bằng công cụ |

Hai khóa dạng `true` và `false` trong `.yamllint` là **kiểu boolean YAML**, còn hai phần tử `'true'`, `'false'` trong danh sách `allowed-values` là **chuỗi** quy định văn bản được chấp nhận. Việc trích dẫn các chuỗi này giúp ví dụ rõ nghĩa khi được một YAML parser khác xử lý.

### Lưu ý khi dự án dùng nhiều định dạng YAML

YAML dùng cho `group_vars`, inventory và playbook được Ansible phân tích với các quy tắc riêng. Jinja2 template xuất ra YAML, tệp Helm/Kubernetes và các file Vault đã mã hóa có thể cần cách kiểm tra khác. Đừng nới lỏng toàn bộ `.yamllint` chỉ vì một loại file được sinh tự động cần ngoại lệ; hãy giới hạn phạm vi lint hoặc cấu hình `ignore` theo đường dẫn có lý do rõ ràng.

Ví dụ policy để bỏ qua output sinh tự động nhưng vẫn lint mã nguồn:

```yaml
# Minh họa phần có thể bổ sung vào .yamllint nếu có thư mục generated/
ignore: |
  generated/
```

Không được tự động bỏ qua `inventories/` hay `group_vars/` chỉ vì chúng khác playbook: đây vẫn là dữ liệu cấu hình quan trọng cần kiểm tra cú pháp và quy ước. Nếu lưu nguyên tệp Vault ở trạng thái đã mã hóa, phân biệt bản mã với YAML plaintext khi chọn phạm vi kiểm tra.

## 5. Thiết lập `.ansible-lint`: profile, quy tắc và ngoại lệ

`ansible-lint` đọc `.ansible-lint` hoặc các tên cấu hình được hỗ trợ như `.ansible-lint.yml`, `.ansible-lint.yaml`. Để có kiểm tra cơ bản đủ chặt cho một dự án vận hành hạ tầng, có thể chọn profile `safety`:

```yaml
# .ansible-lint
---
profile: safety
strict: true
offline: true

# Loại trừ tệp do công cụ sinh, không loại trừ playbook/role/inventory thật.
exclude_paths:
  - .cache/
  - .venv/

# Bảo đảm quy tắc yaml được đưa vào quá trình lint.
enable_list:
  - yaml
```

Với `offline: true`, linter **không tự tải collection từ `requirements.yml` và không cập nhật schema qua mạng**. Điều này giúp quá trình CI có đầu vào ổn định hơn, nhưng có nghĩa đội triển khai phải **cài trước** collections/roles cần thiết và các phiên bản tương thích. Nếu môi trường CI thiếu module, lỗi `syntax-check`/`load-failure` không thể giải quyết chỉ bằng cách tắt lint.

`strict: true` khiến các cảnh báo được xem nghiêm ngặt hơn khi quyết định mã thoát; nếu dự án đang ở giai đoạn áp dụng ban đầu, có thể giảm độ nghiêm ngặt tạm thời và nâng lên khi đã xử lý hết cảnh báo. Với `enable_list: [yaml]`, nên bảo đảm môi trường đã cài thư viện yamllint để các lỗi YAML được báo nhất quán.

### 5.1. Các profile kiểm tra tăng dần

Ansible-lint hiện có hệ thống profile theo mức độ áp dụng, mỗi mức bao gồm yêu cầu từ các mức trước:

| Profile | Trọng tâm | Nên dùng khi |
|---|---|---|
| `min` | Có thể tải và phân tích cấu trúc Ansible, quy tắc bắt buộc | Bắt đầu rà soát một kho cũ có nhiều lỗi |
| `basic` | Tên task, schema, định dạng YAML và lỗi viết Ansible thông dụng | Chuẩn hóa repository nội bộ ban đầu |
| `moderate` | Tính dễ đọc, cách đặt tên bổ sung | Muốn nâng chất lượng review và bảo trì |
| `safety` | Tránh một số thao tác khó dự đoán, rủi ro quyền file, giá trị latest | Playbook quản trị nhiều máy hoặc production |
| `shared` | Quy ước dùng lại và phân phối nội dung Ansible | Đóng gói role/collection để chia sẻ |
| `production` | Những yêu cầu nâng cao cho nội dung được phân phối/chứng nhận | Repository đáp ứng tiêu chuẩn nghiêm ngặt nhất được dự án chọn |

Một khác biệt dễ nhầm: **quy tắc `fqcn` thuộc profile `production` trong danh sách profile hiện hành**, vì vậy chọn `safety` không đồng nghĩa linter chắc chắn từ chối mọi tên module ngắn. Nhóm vẫn có thể chọn **quy ước viết FQCN** (`ansible.builtin.copy`, `ansible.builtin.template`, `community.general.*`) trong review ngay khi chưa bật profile `production`. Kiểm tra profile/rules của phiên bản thực đang dùng bằng:

```bash
ansible-lint -P    # Các profile hiện được hỗ trợ
ansible-lint -L    # Các rule khả dụng
ansible-lint -T    # Các rule và tag liên quan
```

Không mặc định mọi phiên bản ansible-lint có cùng danh sách rule và phân nhóm. Khi nâng cấp, review thay đổi output của lint như một thay đổi trong quy ước dự án.

### 5.2. Quy tắc nào nên quan tâm trước?

| Rule hoặc nhóm rule | Vấn đề | Cách xử lý thường gặp |
|---|---|---|
| `yaml[...]` | YAML sai format, thụt lề, key trùng, trích dẫn giá trị | Sửa theo `.yamllint` đã thống nhất |
| `name` | Play/task thiếu tên, tên không theo quy ước | Thêm `name` có ý nghĩa mô tả hành động |
| `syntax-check` | Ansible không load được cấu trúc hoặc action | Sửa YAML/Ansible, cài dependency, xem biến và đường dẫn |
| `deprecated-module` | Dùng module đã lỗi thời | Chuyển sang module đang được hỗ trợ |
| `command-instead-of-shell` | Dùng shell khi chỉ cần thực thi lệnh | Xem `command` hay module chuyên dụng có phù hợp hơn không |
| `risky-file-permissions` | Tạo tệp/thư mục mà không kiểm soát quyền | Khai báo `mode`, owner/group và chính sách phù hợp |
| `risky-octal` | Cách ghi số octal gây hiểu sai | Đặt mode có dấu nháy, ví dụ `'0640'` |
| `package-latest` | Dùng phiên bản package chưa kiểm soát | Ghim phiên bản hoặc xác định chính sách update |
| `fqcn` | Tên module ngắn có thể nhập nhằng | Viết `ansible.builtin.*` hoặc FQCN collection |

Mỗi rule được bật theo profile và cấu hình tương ứng; bảng trên mô tả **những lỗi cần nhận biết**, không khẳng định tất cả đều bật trong profile mẫu.

## 6. Ví dụ từ playbook khó bảo trì đến playbook đạt quy ước

Một tác vụ YAML sau đây có thể được YAML parser chấp nhận nhưng không đạt quy ước Ansible tốt:

```yaml
# playbooks/site.yml - ví dụ cần sửa
- hosts: web
  tasks:
    - shell: mkdir -p /etc/example-app
```

Các vấn đề:

- Play không có `name` rõ ràng, task cũng không có `name`.
- `shell` được dùng cho công việc mà `ansible.builtin.file` có module idempotent phù hợp.
- Không khai báo quyền truy cập thư mục, dễ phụ thuộc vào umask/ngữ cảnh thực thi.
- Tên module không có FQCN, khó đối chiếu source nếu dự án dùng nhiều collections.

Một phiên bản tốt hơn:

```yaml
# playbooks/site.yml - ví dụ đã sửa
---
- name: Chuẩn bị thư mục ứng dụng trên máy web
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Bảo đảm thư mục cấu hình tồn tại với quyền phù hợp
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: '0755'
```

`ansible.builtin.file` kiểm tra trạng thái thư mục và chỉ thay đổi khi cần, làm playbook dễ chạy lặp lại. Quyền `0755` ở đây chỉ là ví dụ cho **thư mục không chứa secrets**; nếu chứa cấu hình nhạy cảm cần chọn quyền chặt hơn như `0750` và nhóm ứng dụng phù hợp. Không lấy một mode dùng chung cho mọi loại tệp.

Khi đọc output, bạn sẽ thấy các mã như `name[missing]`, `yaml[indentation]`, `risky-file-permissions` hoặc `fqcn[action-core]` **tùy phiên bản, profile và đường dẫn file**. Không dựa vào một câu chữ cố định của thông báo lỗi; đọc **rule ID, tệp, dòng và mục đích rule** để xác định sửa đúng.

## 7. Những lỗi YAML điển hình và cách chỉnh

### 7.1. Thụt lề và khoảng trắng

```yaml
# Không theo quy ước 2 khoảng trắng
---
- name: Chạy ví dụ
  hosts: all
  tasks:
   - name: Thông báo
     ansible.builtin.debug:
       msg: hello
```

```yaml
# Đúng thụt lề nhất quán
---
- name: Chạy ví dụ
  hosts: all
  tasks:
    - name: Thông báo
      ansible.builtin.debug:
        msg: hello
```

Trong tài liệu học, phần code minh họa đầu tiên cố tình chứa lỗi `yamllint` để người học nhận biết và sửa; không đưa nó vào playbook được chạy thật.

### 7.2. Khóa trùng nhau

```yaml
# Sai: hai khóa cùng tên trong một mapping
---
http_port: 8080
http_port: 9090
```

Tùy YAML parser, giá trị ở khóa đầu có thể bị che lấp hoặc lỗi được báo. `yamllint` với `key-duplicates` giúp phát hiện sớm. Sửa thành một khóa có giá trị thống nhất; nếu hai cổng có ý nghĩa khác nhau, dùng tên biến khác nhau.

### 7.3. Giá trị boolean và quyền file

```yaml
# Không nên: yes/no, mode dạng số có thể bị diễn giải khác nhau
---
feature_enabled: yes
file_mode: 0640
```

```yaml
# Theo quy ước rõ ràng
---
feature_enabled: true
file_mode: '0640'
```

Boolean nên viết `true`/`false`, quyền file nên ghi dạng **chuỗi trích dẫn** để tránh sự khác nhau của YAML 1.1/1.2 và cách diễn giải số octal. Với Ansible, cách này đặc biệt quan trọng ở `ansible.builtin.file`, `copy` và `template`.

### 7.4. Dòng dài và Jinja2

```yaml
---
- name: Thông báo địa chỉ dịch vụ
  ansible.builtin.debug:
    msg: >-
      Dịch vụ {{ service_name }} tại {{ service_host }}
      đang sử dụng môi trường {{ environment_name }}
```

Dùng `>-` để diễn đạt chuỗi nhiều dòng trong YAML mà không kéo dài một dòng quá mức. Tuy nhiên, **folding** sẽ thay dòng mới bằng khoảng trắng trong nhiều trường hợp; nếu ứng dụng đòi giữ nguyên newline, dùng `|`/`|-` đúng mục đích và kiểm thử đầu ra.

## 8. Chạy lint theo thứ tự có thể chẩn đoán

Chạy các lệnh sau tại **gốc repository**, nơi có `.yamllint` và `.ansible-lint`:

```bash
# 1. Kiểm tra toàn bộ YAML thuộc phạm vi yamllint
yamllint -c .yamllint .

# 2. Kiểm tra nội dung Ansible theo cấu hình dự án
ansible-lint -c .ansible-lint

# 3. Kiểm tra trực tiếp một playbook cùng inventory development
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/site.yml --syntax-check

# 4. Xác nhận máy đích trước khi chạy thay đổi thật
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/site.yml --list-hosts
```

**Điểm khác biệt:** `yamllint` xử lý file YAML; `ansible-lint` nhận diện nội dung Ansible và trong đó còn dùng Ansible syntax check. Lệnh thứ ba chủ động chỉ định **inventory cụ thể** để tránh một số lỗi chỉ xuất hiện khi không có biến/host theo môi trường. Syntax check vẫn không đánh giá đầy đủ kết quả của `include_tasks`, `include_role` hoặc biến chỉ có lúc runtime.

Trong một job CI có nhiều inventory, có thể chạy syntax check cho playbook dưới từng môi trường quan trọng (development, staging, production). Vì syntax check không thay đổi host, bước này có thể được chạy trước khi triển khai, với điều kiện các secrets và dependency cần để load playbook đã được cấp phát theo chính sách CI.

### `yamllint` và `ansible-lint` trả exit code thế nào?

Ở chế độ thông thường, `yamllint` trả trạng thái lỗi khi có **error**; warning có thể chưa làm lệnh thất bại. Có thể bật `yamllint --strict` (`-s`) để warning cũng làm CI thất bại; khi chỉ có warning, mã thoát có thể khác với trường hợp có error. `ansible-lint` có `--strict` và tùy chọn `strict: true` trong file cấu hình để tăng mức xử lý cảnh báo.

```bash
# Sau khi nhóm đã chấp thuận chính sách strict
yamllint --strict -c .yamllint .
ansible-lint --strict -c .ansible-lint
```

Với tập quy tắc mẫu, `document-start` và `line-length` đang ở mức warning. Lệnh `yamllint --strict` sẽ biến những cảnh báo này thành lý do không đạt gate. Vì vậy, nhóm cần thống nhất thời điểm chuyển CI sang strict để tránh phát sinh hàng trăm cảnh báo cũ cùng lúc.

## 9. Kết hợp `yamllint` và `ansible-lint` mà không để chúng xung đột

Ansible-lint có quy tắc `yaml` và **cấu hình mặc định riêng** để tương thích với công cụ format của nó. Ví dụ, mặc định của ansible-lint có thể không bắt buộc `---` ở đầu file, còn yamllint default lại có thể cảnh báo. Nếu không thống nhất, developer có thể thấy `yamllint` báo lỗi trong khi `ansible-lint` vẫn đạt hoặc ngược lại.

Quy trình hợp lý:

1. Đặt `.yamllint` ở root và chọn chính sách được nhóm review.
2. Chạy `yamllint -c .yamllint .` để áp dụng cho mọi YAML được chọn.
3. Cho `ansible-lint` đọc cùng `.yamllint`, giữ quy tắc `yaml` được kích hoạt và đảm bảo thư viện yamllint đã cài.
4. Khi công cụ báo khác nhau, kiểm tra nó có đang đọc **đúng file cấu hình** hay không bằng `-c` hoặc `--yamllint-file`, và kiểm tra phiên bản công cụ.

```bash
# Chỉ rõ cấu hình yamllint cho ansible-lint khi cần chẩn đoán
ansible-lint --yamllint-file .yamllint -c .ansible-lint
```

`ansible-lint` có thể báo tag dạng `yaml[line-length]` thay vì thông điệp gốc `line-length` của `yamllint`. Đây là hai cách trình bày rule, không phải hai loại lỗi độc lập. Tránh tắt `yaml` trong `.ansible-lint` chỉ để bỏ qua những cảnh báo đã biết; sửa chính sách chung hoặc code ở đúng nơi.

## 10. Làm việc với `--fix` và ngoại lệ có kiểm soát

`ansible-lint --fix` có thể tự động **viết lại YAML trên đĩa** và áp dụng những phép chuyển đổi của các rule hỗ trợ. Đây không phải lệnh chỉ đọc.

```bash
# Chỉ dùng trên branch làm việc đã được review phạm vi thay đổi
ansible-lint --fix playbooks/site.yml

# Kiểm tra diff, rồi chạy lại hai công cụ ở chế độ đọc
yamllint -c .yamllint .
ansible-lint -c .ansible-lint
```

Khi dùng trên repository đang có thay đổi chưa được commit, hãy kiểm tra working tree trước và sau, vì auto-fix có thể thay đổi định dạng hoặc cấu trúc dù mục đích ban đầu chỉ là sửa vài cảnh báo. Không chạy `--fix` mặc định trong job CI kiểm tra chất lượng: CI nên **phát hiện lỗi và trả mã thất bại**, còn sửa code là thao tác trong nhánh phát triển cần được review.

Một số vi phạm có thể không được tự sửa, ví dụ không thể suy ra tên task đúng nghiệp vụ, quyền file phù hợp hoặc một lệnh shell có thể thay bằng module nào. Đó là quyết định của người thiết kế playbook.

### Khi cần bỏ qua một quy tắc vì lý do cụ thể

Đối với một file legacy chưa thể sửa ngay, `ansible-lint` cho phép khai báo ignore theo **tệp + mã rule** trong `.ansible-lint-ignore`:

```text
# .ansible-lint-ignore — ví dụ ngoại lệ có thời hạn
playbooks/legacy.yml name[missing] # TODO: chuẩn hóa tên task sau migration
```

Theo hành vi hiện hành, các ignore này thường vẫn xuất hiện dưới dạng cảnh báo không gây thất bại. Điều đó giúp nhóm theo dõi nợ kỹ thuật và xóa ngoại lệ sau khi sửa xong. Không dùng `skip_list` toàn cục cho các rule quan trọng chỉ vì một file cũ có vấn đề; cách đó có thể che lỗi trên tất cả playbook mới.

Nếu trường hợp cụ thể được rule cho phép, `# noqa: <rule-id>` có thể đặt tại vị trí tương ứng theo tài liệu ansible-lint. Ngoại lệ nên có lý do review, chủ sở hữu và kế hoạch xử lý. Một rule bắt buộc như `syntax-check` không thể bị bỏ qua đơn giản như rule style: phải sửa Ansible hoặc chuẩn bị dependency đúng để load được playbook.

## 11. Chạy tự động trước commit bằng `pre-commit`

Nếu repository dùng `pre-commit`, có thể cấu hình hai hook **local** dựa trên virtual environment đã chuẩn bị. Mẫu sau minh họa cách chạy từ cùng thư mục dự án, không cần pin một version hook bên ngoài:

```yaml
# .pre-commit-config.yaml — mẫu để thêm vào repository thật
---
repos:
  - repo: local
    hooks:
      - id: yaml-style
        name: Kiểm tra quy ước YAML
        entry: yamllint -c .yamllint
        language: system
        types: [yaml]

      - id: ansible-quality
        name: Kiểm tra nội dung Ansible
        entry: ansible-lint -c .ansible-lint
        language: system
        pass_filenames: false
        always_run: true
```

```bash
python -m pip install pre-commit
pre-commit install
pre-commit run --all-files
```

`language: system` nghĩa là hook dùng chính những executable có trong `PATH`; các thành viên và runner cần chuẩn bị **cùng bộ phiên bản công cụ và collection** để có kết quả ổn định. `pass_filenames: false` khiến hook ansible-lint chạy quét dự án thay vì chỉ xử lý những file đang staged; đánh đổi là thời gian lâu hơn, nhưng giúp không bỏ qua tác động giữa các role/playbook. `pre-commit` là lớp phản hồi sớm; CI vẫn nên chạy lint độc lập để không phụ thuộc việc developer có cài hook hay không.

## 12. Đưa lint thành quality gate trong CI/CD

Một pipeline tối thiểu nên có chuỗi công việc:

```mermaid
flowchart TD
    A[Push hoặc pull request] --> B[Chuẩn bị controller và dependency được ghim]
    B --> C[Chạy yamllint theo .yamllint]
    C --> D{YAML đạt?}
    D -->|Không| E[Trả lỗi CI và yêu cầu sửa]
    D -->|Có| F[Chạy ansible-lint theo .ansible-lint]
    F --> G{Ansible lint đạt?}
    G -->|Không| E
    G -->|Có| H[Syntax check và test phù hợp]
    H --> I{Kiểm thử đạt?}
    I -->|Không| E
    I -->|Có| J[Cho phép xem xét triển khai]
```

Ví dụ một script job chạy trong **môi trường CI Linux**, đã tải source repository và cài dependencies theo file thực tế của dự án:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy từ root repository, trong môi trường có Python và Ansible.
python -m pip install -r requirements-dev.txt

# Chỉ cần nếu dự án thực sự có requirements.yml cho collections.
ansible-galaxy collection install -r requirements.yml

yamllint --strict -c .yamllint .
ansible-lint --strict -c .ansible-lint

ansible-playbook -i inventories/development/hosts.yml \
  playbooks/site.yml --syntax-check
```

Đoạn trên là **mẫu pipeline**: muốn chạy nguyên dạng phải tạo `requirements-dev.txt`, `requirements.yml` có nội dung tương ứng và `site.yml` hợp lệ. Khi không dùng collection ngoài `ansible.builtin`, có thể bỏ bước cài Galaxy. Không nên đưa secrets production vào một job chỉ làm lint. Nếu syntax check cần biến/secret ở môi trường nào, cấp đúng quyền và giá trị kiểm thử được phép; tránh thay bằng secrets production cho tiện.

Với nhiều playbook, bổ sung vòng kiểm tra syntax có danh sách được quản lý hoặc workflow có thể nhận diện từng playbook. Chỉ chạy một `site.yml` **không chứng minh tất cả playbook trong repo đều hợp lệ**. Job CI cần chạy trên các phiên bản `ansible-core` và collections mà dự án thực sự hỗ trợ, đồng thời xem xét kiểm thử tích hợp sau lint.

### Giữ output hữu ích cho người review

```bash
# Định dạng dễ tích hợp tool review khi cần
ansible-lint -f pep8 -c .ansible-lint
```

Ansible-lint còn hỗ trợ đầu ra như SARIF/JSON tùy phiên bản; chọn định dạng được hệ thống CI hỗ trợ và kiểm tra `ansible-lint --help`. Đưa cảnh báo đúng tên file, dòng và rule vào kết quả review giúp người viết sửa lỗi dễ hơn. Không đưa mật khẩu Vault, `hostvars` hoặc nội dung cấu hình nhạy cảm lên output chất lượng mã.

## 13. Kết hợp lint với kiểm tra thay đổi trước khi triển khai

Lint là **bước kiểm tra tĩnh**, không phải giấy phép cho playbook thay đổi hạ tầng production. Trình tự có ý nghĩa là:

1. **Kiểm tra cách viết:** `yamllint` và `ansible-lint` chạy trên mã nguồn đã chuẩn hóa.
2. **Kiểm tra tính load được:** `ansible-playbook --syntax-check` với config và collections phù hợp.
3. **Kiểm tra tập máy đích:** `ansible-inventory --graph`, `ansible-playbook --list-hosts` với đúng inventory development, staging hoặc production.
4. **Dự đoán thay đổi:** `ansible-playbook --check --diff` trên nhóm máy thử nghiệm, nhận biết các module không hỗ trợ check mode đầy đủ.
5. **Thử nghiệm có kiểm soát:** chạy trên lab/staging; nếu có hệ thống ứng dụng, kiểm tra service, port, logs và kết quả nghiệp vụ.
6. **Triển khai theo đợt:** đặt `serial`, giới hạn host, bảo vệ credentials production và có rollback/health check.

```bash
# Ví dụ kiểm tra một playbook đã lint xong trên lab được phép
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff --limit web
```

`--check` và `--diff` có thể truy cập hoặc hiển thị dữ liệu nhạy cảm từ template, module hay callback. Với tác vụ xử lý secrets, sử dụng Vault/secret manager và `no_log: true` phù hợp; vẫn phải bảo vệ quyền CI và log controller. Kết quả lint tốt không làm giảm yêu cầu chọn đúng inventory và quản lý quyền truy cập.

## 14. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng khắc phục |
|---|---|---|
| `yamllint` báo lỗi, `ansible-lint` lại không | Hai công cụ dùng cấu hình YAML khác nhau hoặc scan phạm vi khác nhau | Chỉ rõ `.yamllint`, kiểm tra `.ansible-lint` và file đang được quét |
| Cảnh báo `document-start` trong nhiều file cũ | Quy tắc yêu cầu `---` nhưng code cũ chưa theo | Chọn thời gian chuyển đổi, thêm `---` có review hoặc tạm giữ warning |
| `yaml[truthy]` do `yes`/`no` | Cách ghi boolean không theo quy ước | Đổi sang `true`/`false` nếu thật sự là boolean; nếu muốn string thì trích dẫn |
| `yaml[key-duplicates]` | Trùng khóa YAML cùng cấp | Xóa khóa thừa, xác định giá trị đúng; không dựa vào parser chọn khóa sau |
| `fqcn[action-core]`/rule liên quan FQCN | Dùng tên module ngắn trong profile bật rule này | Chuyển sang `ansible.builtin.*` hoặc tên collection đầy đủ |
| `risky-file-permissions` | Tạo file hoặc thư mục không có mode rõ ràng | Khai báo owner/group/mode phù hợp theo tính nhạy cảm |
| `syntax-check` / `load-failure` | Không tìm thấy role/collection, lỗi YAML/Ansible, cấu hình sai | Cài dependency, kiểm tra `ANSIBLE_CONFIG`, `roles_path`, `collections_path` và câu lỗi gốc |
| Lint đạt trên laptop nhưng thất bại CI | Phiên bản tool, collections, đường dẫn hoặc biến môi trường khác | Ghim dependencies, chạy từ root, đồng bộ cấu hình và kiểm tra tool versions |
| `ansible-lint --fix` sửa nhiều file | Tự động format và áp dụng transforms lên mã nguồn | Chỉ chạy trên branch cho phép sửa, review diff và chạy lại lint |
| CI thất bại vì warning khi bật strict | `.yamllint` có rule ở mức warning, `--strict` coi warning là vấn đề | Quyết định chính sách warning/error nhất quán, xử lý vi phạm trước khi bật strict |
| Lint báo module thiếu khi chạy offline | Collections chưa được cài trước hoặc đường dẫn không đúng | Cài Galaxy requirements bằng phiên bản đã ghim trước khi chạy ansible-lint |

## 15. Bài tập thực hành

### Bài 1 — Phát hiện và sửa lỗi YAML

Tạo `inventories/development/group_vars/all.yml` **trong thư mục lab của bạn** với các khóa sau:

```yaml
---
app_port: 8080
app_enabled: yes
app_port: 9090
```

Chạy `yamllint -c .yamllint inventories/development/group_vars/all.yml`. Hãy giải thích vì sao `app_enabled` nên viết `true` hoặc trích dẫn `'yes'` nếu là chuỗi, đồng thời sửa khóa `app_port` trùng. Kết quả cuối phải chỉ có một `app_port` hợp lệ và không còn lỗi quy tắc đã bật.

### Bài 2 — Viết lại task theo chuẩn Ansible

Cho task:

```yaml
- shell: mkdir -p /etc/example-app
```

Hãy sửa thành task có `name`, dùng `ansible.builtin.file`, khai báo `state: directory`, quyền file và `become` khi cần. Chạy `ansible-lint` với profile đã thống nhất. Giải thích vì sao module chuyên dụng thường idempotent hơn lệnh shell tự viết.

### Bài 3 — So sánh hai profile

Trên cùng một thư mục code thử nghiệm, chạy:

```bash
ansible-lint --profile basic playbooks/site.yml
ansible-lint --profile safety playbooks/site.yml
```

So sánh các rule phát sinh và xác định những kiểm tra được thêm ở profile `safety` (ví dụ các rule về quyền file và các thao tác không xác định). Giải thích vì sao nhóm có thể tăng mức nghiêm ngặt qua từng đợt thay vì chặn tất cả thay đổi của repository cũ ngay ngày đầu.

### Bài 4 — Thiết kế quality gate

Viết kế hoạch CI cho repository có hai playbook `setup.yml`, `deploy.yml` và ba inventory `development`, `staging`, `production`. Nêu rõ:

- Các lệnh `yamllint`, `ansible-lint` và syntax check cần chạy từ đâu.
- Phiên bản công cụ và collections được giữ nhất quán bằng cách nào.
- Việc gặp warning ở strict mode sẽ dẫn tới quyết định pass/fail ra sao.
- Vì sao cả ba bước lint/syntax check vẫn chưa đủ để cho phép triển khai production.

**Đáp án định hướng:** chạy lint từ root, ghim dependencies, bật quality gate theo quy ước đã review; lặp syntax check cho từng playbook có liên quan, xác minh host/inventory và chỉ chạy rollout sau các bước kiểm tra thay đổi, quyền CI và phê duyệt tương ứng.

## 16. Checklist khi đưa `yamllint` và `ansible-lint` vào dự án

- [ ] `.yamllint` và `.ansible-lint` được commit trong repository và mọi người dùng cùng cấu hình.
- [ ] Phiên bản Python, `ansible-core`, `yamllint`, `ansible-lint` và collections được lựa chọn, kiểm tra tương thích và ghim theo chính sách dự án.
- [ ] Quy ước indentation, boolean, độ dài dòng, tên task/role/biến và FQCN được ghi rõ.
- [ ] `yamllint` quét các YAML quan trọng; `ansible-lint` kiểm tra playbook và roles thực tế.
- [ ] CI chạy lint ở chế độ không sửa file và fail khi vi phạm theo chính sách strict.
- [ ] Ngoại lệ chỉ áp dụng theo file/rule có giải thích, được review và có kế hoạch loại bỏ.
- [ ] Có bước syntax check cho những playbook được hỗ trợ cùng dependencies phù hợp.
- [ ] Có bước xác nhận inventory, host, check mode hoặc kiểm thử tích hợp trước khi chạy thật.
- [ ] Secrets được bảo vệ trong Vault/secret manager; log và diff không làm lộ thông tin nhạy cảm.

## Tài liệu tham khảo chính thức

- [yamllint — Configuration](https://yamllint.readthedocs.io/en/stable/configuration.html): cấu hình `.yamllint`, `extends`, `rules`, `ignore` và `--strict`.
- [yamllint — Rules](https://yamllint.readthedocs.io/en/stable/rules.html): danh sách quy tắc và tham số chi tiết.
- [Ansible Lint — Configuration](https://docs.ansible.com/projects/lint/configuring/): `.ansible-lint`, `enable_list`, `exclude_paths`, `offline`, ngoại lệ và pre-commit.
- [Ansible Lint — Profiles](https://docs.ansible.com/projects/lint/profiles/): các mức `min`, `basic`, `moderate`, `safety`, `shared`, `production`.
- [Ansible Lint — Using](https://docs.ansible.com/projects/lint/usage/): CLI, `--strict`, `--fix`, định dạng output và syntax check.
- [Ansible Lint — YAML rule](https://docs.ansible.com/projects/lint/rules/yaml/): tích hợp yamllint và tùy chỉnh rule theo `.yamllint`.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn của `--check`/`--diff` khi vận hành hạ tầng.
