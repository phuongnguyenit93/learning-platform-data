# Xử lý lỗi YAML, thụt dòng, dấu nháy và kiểu dữ liệu khi viết Ansible

Một playbook Ansible có thể thất bại ngay từ lúc tải file, trước khi SSH tới máy đích. Chẳng hạn, thông báo `mapping values are not allowed in this context` xuất hiện vì một giá trị chứa dấu hai chấm và dấu cách; `did not find expected key` có thể do thụt dòng không nhất quán; hoặc playbook phân tích cú pháp thành công nhưng một biến `"false"` lại là **chuỗi**, không phải boolean. Những lỗi này nhìn nhỏ nhưng trong tự động hóa hạ tầng có thể làm task chạy sai điều kiện, đặt sai quyền tệp hoặc triển khai nhầm cấu hình lên nhiều máy.

Bài học thuộc chương **Chẩn đoán** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Chúng ta sẽ xử lý có hệ thống các lỗi YAML, thụt dòng, dấu nháy và kiểu dữ liệu trong bối cảnh inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault và quy trình kiểm tra thay đổi trước khi chạy.

**Nguyên tắc:** phân biệt ba tầng lỗi: **(1) YAML có parse được không; (2) Ansible có hiểu cấu trúc playbook và module không; (3) giá trị sau khi được diễn giải có đúng kiểu và đúng ý nghĩa vận hành không**. Chỉ sửa đúng dòng mà parser chỉ ra chưa chắc đã xử lý được nguyên nhân gốc.

> Phạm vi ví dụ là Ansible trên Linux/POSIX, kèm một số trường hợp Windows. Các snippet lỗi được đánh dấu **SAI — chỉ để đọc**, không phải playbook nên chạy. Dùng máy lab và dữ liệu giả trước khi thử với hạ tầng thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc thông báo lỗi YAML và khoanh vùng theo dòng, cột, mapping, sequence và scalar.
2. Viết đúng thụt dòng cho `plays`, `tasks`, `module arguments`, `vars`, `loop` và `when`.
3. Biết khi nào cần dấu nháy đơn, nháy kép hoặc block scalar `|`/`>`.
4. Xử lý đúng các chuỗi chứa `: `, ` #`, ký tự đặc biệt, dấu gạch chéo ngược và biểu thức Jinja2 `{{ ... }}`.
5. Phân biệt string, integer, float, boolean, null, list và dictionary; nhận biết cách YAML loader diễn giải các scalar có thể gây bất ngờ.
6. Hiểu lý do nên quote `mode: "0644"` và vì sao `-e key=value` thường cho giá trị dạng string.
7. Phân biệt lỗi parser YAML, lỗi schema của Ansible, lỗi template/undefined variable và lỗi module runtime.
8. Dùng `ansible-playbook --syntax-check`, `ansible-lint`, `yamllint` và assertions theo đúng khả năng từng công cụ.
9. Sửa một playbook có nhiều lỗi theo quy trình an toàn, không cần chạy thay đổi production.
10. Thiết kế checklist kiểm tra trước khi đưa YAML vào CI/CD.

## 2. Ba lớp kiểm tra: đừng nhầm thông báo lỗi

~~~mermaid
flowchart TD
    A["Đọc file .yml/.yaml"] --> B{"YAML parser có hiểu không?"}
    B -- Không --> C["Sai thụt dòng / dấu nháy / : / # / cấu trúc YAML"]
    B -- Có --> D{"Ansible hiểu playbook & module?"}
    D -- Không --> E["Sai tên khóa / sai kiểu argument / thiếu collection / cú pháp Jinja"]
    D -- Có --> F{"Dữ liệu & hành vi đúng kỳ vọng?"}
    F -- Không --> G["String vs boolean / số / list / mode / biến undefined / môi trường"]
    F -- Có --> H["Thử check/diff, staging và postconditions"]
~~~

| Tầng | Dấu hiệu | Ví dụ nguyên nhân | Công cụ giúp phát hiện |
|---|---|---|---|
| **YAML parser** | `mapping values are not allowed here`, `expected <block end>` | Thiếu dấu nháy, sai thụt dòng, tab | `yamllint`, parser, `--syntax-check` |
| **Ansible structure** | `not a valid attribute for a Play`, `conflicting action statements` | Task đặt sai mức, tên module sai, arguments sai chỗ | `ansible-playbook --syntax-check`, `ansible-lint` |
| **Variable/template** | `undefined variable`, `unsupported operand type` | Jinja2 sai, biến sai kiểu, inventory ghi đè | `assert`, `debug` có kiểm soát, staging |
| **Module/runtime** | `Invalid value for ...`, permission denied, command failed | Giá trị YAML hợp lệ nhưng không phù hợp môi trường đích | Module docs, `--check` nếu hỗ trợ, lab |
| **Semantics** | Không báo lỗi nhưng cấu hình sai | `"false"` được dùng như truthy string, mode bị diễn giải khác | Type checks, hậu kiểm, review |

Ví dụ `mode: 644` là **YAML hợp lệ** nhưng không mô tả chuỗi quyền POSIX như người viết thường nghĩ; lỗi có thể chỉ lộ khi module áp dụng. Tương tự, `when: app_enabled` có thể chạy khác kỳ vọng nếu `app_enabled` là chuỗi thay vì boolean.

### Khi parser chỉ sai một dòng

Dòng được báo thường là **nơi parser nhận ra sự mâu thuẫn**, không nhất thiết là nơi bắt đầu sai. Với một dấu nháy chưa đóng, parser có thể báo lỗi ở vài dòng sau. Hãy xem **5–10 dòng trước** và toàn bộ block gần nhất; kiểm tra dấu `-`, dấu `:`, dấu mở/đóng và mức thụt dòng.

## 3. YAML nền tảng: mapping, sequence và scalar

YAML chủ yếu kết hợp ba loại cấu trúc:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Mapping** (dictionary) | Cặp `key: value` | `name: web01` |
| **Sequence** (list) | Danh sách các phần tử bắt đầu `- ` | `- web01` |
| **Scalar** | Một giá trị như string, số, boolean, null | `"nginx"`, `8080`, `true` |

Một playbook Ansible thông thường là **sequence các plays**, mỗi play là một mapping; `tasks` lại chứa sequence các task mappings.

~~~yaml
---
- name: Triển khai cấu hình đơn giản
  hosts: app_servers
  become: true

  vars:
    app_port: 8080
    app_packages:
      - nginx
      - curl

  tasks:
    - name: Cài các gói được khai báo
      ansible.builtin.package:
        name: "{{ app_packages }}"
        state: present

    - name: Ghi giá trị cổng vào file minh họa
      ansible.builtin.copy:
        content: "port={{ app_port }}\n"
        dest: /etc/example-app-port
        owner: root
        group: root
        mode: "0644"
~~~

Hãy chú ý **các mức thụt dòng**:

- `- name: Triển khai...` mở một play.
- `hosts`, `become`, `vars` và `tasks` là các khóa **cùng cấp** trong play.
- `app_port` và `app_packages` nằm **bên trong `vars`**.
- `- name: Cài...` mở một task trong sequence `tasks`.
- `ansible.builtin.package` nằm cùng cấp với `name` của task.
- `name` và `state` là arguments của module `package` nên thụt sâu hơn tên module.

Dòng `---` bắt đầu một YAML document; thường nên dùng để các file rõ ràng, dù không phải file Ansible nào cũng bắt buộc có nó. `...` có thể đánh dấu kết thúc document. Không dùng `---` giữa hai task trong cùng playbook để “ngăn cách cho đẹp”: đó là bắt đầu một document mới và có thể không tương thích với ngữ cảnh loader dự kiến.

## 4. Thụt dòng: dùng khoảng trắng, không dùng TAB

YAML diễn giải **cấu trúc từ khoảng trắng đầu dòng**. Tab không được dùng để thụt đầu dòng trong indentation của YAML. Quy ước nhất quán thông dụng là **2 spaces mỗi cấp**.

### Ví dụ sai và đúng

**SAI — module bị đặt sai cấp:**

~~~yaml
---
- hosts: app_servers
  tasks:
  - name: Cài Nginx
  ansible.builtin.package:
    name: nginx
    state: present
~~~

Ở đây `ansible.builtin.package` không nằm bên trong mapping của task. Tùy parser và chính xác mức indent, file có thể không parse được hoặc Ansible báo action/module không đúng chỗ.

**ĐÚNG — rõ ràng từng cấp:**

~~~yaml
---
- name: Cấu hình web servers
  hosts: app_servers

  tasks:
    - name: Cài Nginx
      ansible.builtin.package:
        name: nginx
        state: present
~~~

### Dấu gạch đầu dòng `-` phải nằm đúng vị trí

**SAI — các phần tử list không cùng cấp:**

~~~yaml
app_packages:
  - nginx
    - curl
~~~

**ĐÚNG:**

~~~yaml
app_packages:
  - nginx
  - curl
~~~

Dấu `-` mở một phần tử list; nếu phần tử là mapping, các khóa bổ sung của mapping phải nằm đúng mức:

~~~yaml
users:
  - name: alice
    uid: 2001
    shell: /bin/bash
  - name: bob
    uid: 2002
    shell: /bin/bash
~~~

### Mẹo kiểm tra indent khi diff

- Hiển thị whitespace trong editor để thấy Tab và spaces.
- Khi copy từ tài liệu/chat, kiểm tra dấu Tab đầu dòng đã bị chèn hay chưa.
- Không “sửa” bằng cách thụt toàn bộ file lên/xuống một mức; YAML không có một số indent cố định cho mọi cấu trúc.
- Xem **thứ bậc key**: `tasks` phải chứa list, còn `ansible.builtin.file` phải chứa một mapping arguments.
- Phân biệt space **đầu dòng** (cấu trúc YAML) với space trong chuỗi được quote hoặc trong `|` block (dữ liệu).

## 5. Dấu hai chấm và dấu thăng: các ký tự có ý nghĩa đặc biệt

Trong **plain scalar** (chuỗi không quote), YAML có một số ký tự/phối hợp ký tự đặc biệt:

- `: ` (dấu hai chấm sau đó là khoảng trắng) thường biểu thị ranh giới mapping.
- ` #` (khoảng trắng rồi `#`) bắt đầu comment.
- Một số ký tự đầu chuỗi như `[`, `{`, `*`, `&`, `!`, `%`, `#`, `@` hoặc dấu backtick có ý nghĩa đặc biệt/được dành riêng.

### Trường hợp chứa `: `

**SAI:**

~~~yaml
- name: Ghi trạng thái
  ansible.builtin.debug:
    msg: Kết quả: thành công
~~~

Parser có thể hiểu `Kết quả: thành công` như một cặp key/value lồng bên trong, thay vì text.

**ĐÚNG:**

~~~yaml
- name: Ghi trạng thái
  ansible.builtin.debug:
    msg: "Kết quả: thành công"
~~~

Dấu hai chấm không phải lúc nào cũng cần quote: `url: https://example.invalid/api` thường là plain scalar hợp lệ vì dấu `:` trong `https://` không theo sau bởi khoảng trắng. Nhưng để dễ review và nhất quán, nên quote các giá trị phức tạp, nhất là câu có `: ` hoặc trailing `:`.

### Trường hợp chứa ` #`

~~~yaml
# SAI NGỮ NGHĨA: chỉ lưu "Release", phần sau là comment
release_label: Release #12

# ĐÚNG: giữ nguyên cả dấu # và số bản phát hành
release_label: "Release #12"
~~~

Khi `#` nằm trong chuỗi quote, nó không mở comment. Với chuỗi không quote, `abc#12` có thể vẫn được giữ là text vì không có khoảng trắng trước `#`, nhưng đừng dựa vào hình thức dễ gây nhầm này.

### Giá trị bắt đầu bằng ký tự đặc biệt

~~~yaml
# SAI: có thể bị xem như token YAML đặc biệt
pattern: [A-Z]+

# ĐÚNG: pattern là string literal
pattern: '[A-Z]+'
~~~

Một tên chứa ký tự `*` ở đầu có thể bị diễn giải thành **YAML alias**; `&` có thể khai báo anchor; `!` là dấu tag. Nếu ý định là string, hãy quote toàn giá trị.

## 6. Dấu nháy đơn, nháy kép và chuỗi không quote

| Cách viết | Hành vi | Nên dùng khi |
|---|---|---|
| `name: nginx` | Plain scalar, có khả năng suy luận kiểu | Chuỗi đơn giản không có ký tự nhập nhằng |
| `name: 'nginx'` | Chuỗi, backslash được giữ nguyên | Windows paths, regex, chuỗi cần tránh escape |
| `name: "nginx"` | Chuỗi, **hiểu YAML escape sequences** như `\n`, `\t` | Muốn xuống dòng/tab hoặc escape `"` |
| `name: \|` | Chuỗi đa dòng giữ xuống dòng | Script, thông báo, nội dung file |
| `name: >` | Chuỗi đa dòng gộp phần lớn newline thành space | Mô tả dài hoặc biểu thức có thể ngắt dòng |

### Nháy đơn: không dùng backslash để escape dấu nháy đơn

**SAI:**

~~~yaml
message: 'it's ready'
~~~

**ĐÚNG:**

~~~yaml
message: 'it''s ready'
~~~

Trong YAML single-quoted scalar, hai dấu nháy đơn liên tiếp `''` biểu diễn một dấu nháy đơn trong dữ liệu. Backslash thường được giữ là ký tự bình thường.

### Nháy kép: backslash là escape

~~~yaml
# Sau khi parse: chứa ký tự xuống dòng giữa hello và world
message: "hello\nworld"

# Giữ literal hai ký tự backslash và n
message_literal: "hello\\nworld"
~~~

**SAI** khi cố escape dấu nháy đơn theo thói quen nhiều ngôn ngữ:

~~~yaml
# YAML không định nghĩa \' là escape hợp lệ bên trong nháy kép
message: "it's \' ready"
~~~

Trong chuỗi nháy kép, muốn đưa dấu nháy kép thật thì dùng `\"`. Trên Windows, chuỗi nháy kép phải escape backslash nếu parser có thể hiểu nó thành sequence.

### Cẩn trọng với Windows path

~~~yaml
# ĐÚNG: single quotes giữ dấu \ nguyên vẹn
win_path: 'C:\Temp\new\config.ini'

# ĐÚNG: escape backslash nếu dùng nháy kép
win_path_escaped: "C:\\Temp\\new\\config.ini"

# RỦI RO: \n trong double quotes có thể thành newline
win_path_bad: "C:\new\config.ini"
~~~

Windows path trong một chuỗi YAML có thể **parse được nhưng mang giá trị khác** nếu chứa escape hợp lệ, hoặc báo lỗi escape không hợp lệ. Kiểm tra giá trị thực tế sau parse, không chỉ xem có lỗi syntax hay không.

### Quote toàn biểu thức Jinja2 khi bắt đầu giá trị

**SAI:**

~~~yaml
vars:
  app_dest: {{ install_root }}/app.conf
~~~

YAML thấy dấu `{` ở đầu và có thể xem đây là cú pháp flow mapping.

**ĐÚNG:**

~~~yaml
vars:
  app_dest: "{{ install_root }}/app.conf"
~~~

Đừng quote **chỉ một phần** của giá trị. Toàn bộ scalar cần được quote, ví dụ `"{{ install_root }}/app.conf"`.

**Lưu ý về kiểu dữ liệu:** dấu nháy trong YAML khiến giá trị gốc được parser nhận là quoted scalar; sau đó Ansible có thể tiếp tục đánh giá Jinja2 và trong một số ngữ cảnh giữ hoặc chuyển kiểu native của kết quả. Do đó, đừng suy luận mọi `"{{ some_var }}"` cuối cùng đều là chuỗi; khi cần kiểu xác định, hãy kiểm tra dữ liệu đã được render và schema module.

## 7. YAML block scalars: `|`, `>` và ký tự xuống dòng

Các task như `shell` hoặc `copy.content` thường chứa văn bản nhiều dòng. YAML có hai style quan trọng:

- `|` (*literal*): giữ lại dấu xuống dòng giữa các dòng.
- `>` (*folded*): phần lớn các dấu xuống dòng đơn được gộp thành space (các dòng trống vẫn có ý nghĩa).
- `|-` hoặc `>-`: bỏ trailing newline cuối chuỗi.
- `|+` hoặc `>+`: giữ các newline ở cuối.

### Dùng `|` cho script có nhiều lệnh

~~~yaml
- name: Chạy script nhiều dòng trong lab
  ansible.builtin.shell: |
    set -eu
    echo "First"
    echo "Second"
  changed_when: false
~~~

Với `shell: |`, mỗi dòng giữ vai trò của nó trong script. Nhưng `shell` có nguy cơ từ dữ liệu không tin cậy: không nối input PR/extra-vars vào script một cách tùy tiện, và nếu không cần shell nên dùng module chuyên dụng hoặc `command.argv`.

### Dùng `>` khi muốn gộp thành một dòng dài

~~~yaml
- name: Ghi một thông báo
  ansible.builtin.debug:
    msg: >-
      Kết nối SSH chưa sẵn sàng;
      kiểm tra DNS, firewall và thông tin xác thực
      trước khi chạy lại.
~~~

Giá trị thực tế trở thành một chuỗi trên một dòng, với spaces giữa các đoạn. `>-` không thêm newline cuối.

**Không dùng `>` cho những chỗ thứ tự newline có ý nghĩa**, ví dụ nhiều lệnh shell riêng biệt hoặc định dạng config yêu cầu mỗi directive một dòng. Nếu dùng `copy.content` để tạo file, lựa chọn `|` và `|-` có thể làm checksum khác nhau chỉ vì **có hoặc không có ký tự xuống dòng cuối file**.

### Thụt dòng trong block scalar là một phần của dữ liệu

~~~yaml
- name: Viết file cấu hình demo
  ansible.builtin.copy:
    dest: /tmp/example-app.conf
    content: |
      port=8080
      enabled=true
    mode: "0644"
~~~

Các dòng `port=...` và `enabled=...` phải được thụt sâu hơn `content: |`. Phần thụt chung dùng để xác định block được loại khỏi dữ liệu; khoảng trắng **bổ sung** bên trong block có thể vẫn được giữ.

## 8. Kiểu dữ liệu: string, integer, float, boolean, null, list và mapping

Một YAML parser có thể tự diễn giải scalar **không quote** thành kiểu không phải chuỗi. Bên cạnh đó, Ansible còn xử lý Jinja2 và chuyển kiểu theo từng module. Vì vậy lỗi kiểu dữ liệu có thể xảy ra **dù YAML parse thành công**.

~~~yaml
---
# String
service_name: nginx
service_name_quoted: "nginx"
version_label: "01.20"

# Integer và float
service_port: 8080
timeout_seconds: 2.5

# Boolean
feature_enabled: true
feature_disabled: false

# Null
optional_override: null

# List
allowed_ports:
  - 80
  - 443

# Mapping
connection:
  host: app01.example.invalid
  port: 22
~~~

| Giá trị | Kiểu mong muốn | Sai lầm hay gặp |
|---|---|---|
| `8080` | Integer | Ghi `"8080"` rồi so với số mà không kiểm tra |
| `"8080"` | String | Tưởng YAML tự hiểu là integer |
| `true` | Boolean | Nhầm `"true"` là boolean |
| `false` | Boolean | Dùng `"false"` trong `when` như thể false |
| `null` hoặc `~` | Null | Xem `is defined` là đủ để kết luận có giá trị |
| `[]` | List rỗng | Nhầm với chuỗi `"[]"` |
| `{}` | Mapping rỗng | Nhầm với chuỗi `"{}"` |
| `"01"` | String | Bỏ quote dẫn đến kiểu/giá trị số ngoài dự kiến |
| `"1.10"` | String phiên bản | Viết `1.10` khiến bị coi là số, mất ý nghĩa version |

### Không dùng boolean dạng nhập nhằng trong YAML

Ansible sử dụng loader dựa trên YAML/PyYAML và nhiều ngữ cảnh có **quy tắc tương thích YAML 1.1**. Các từ như `yes`, `no`, `on`, `off` có thể bị suy luận thành boolean khi không quote. Các parser YAML 1.2 hoặc công cụ khác có thể xử lý khác.

~~~yaml
# TRÁNH làm label người dùng với ý định chuỗi nếu không quote
release_state: on
backup_policy: off

# ĐÚNG cho chuỗi / nhãn
release_state: "on"
backup_policy: "off"

# ĐÚNG cho boolean nghiệp vụ
backup_enabled: false
feature_enabled: true
~~~

Để nhất quán và tương thích lint, hãy dùng `true` và `false` viết thường cho boolean; quote các từ `"yes"`, `"on"` nếu thật sự muốn string.

**Key cũng có thể bị suy luận kiểu.** Ví dụ một mapping dùng key `on:` có thể được một YAML 1.1 loader hiểu khác kỳ vọng. Trong các file workflow của nền tảng khác, quy tắc parser có thể khác; không sao chép kết luận về YAML loader của Ansible sang mọi sản phẩm.

### Phân biệt biến undefined và null

~~~yaml
# Key đã tồn tại nhưng giá trị null
api_token: null
~~~

- `api_token is defined`: đúng, vì biến **được khai báo**.
- `api_token is none`: đúng, vì giá trị là null.
- `api_token | length > 0`: có thể lỗi với null.

Nếu secret là bắt buộc, nên kiểm tra **cả việc được định nghĩa và có giá trị dùng được**, đồng thời tránh in secret ra log.

## 9. Quyền file dạng bát phân: luôn quote `mode`

Một lỗi vận hành có hậu quả bảo mật là đặt mode sai do nhầm **số nguyên thập phân** và **quyền POSIX dạng bát phân**.

~~~yaml
# NÊN DÙNG: mode là string mô tả quyền octal
- name: Đặt quyền file config
  ansible.builtin.file:
    path: /etc/example-app/app.conf
    owner: root
    group: root
    mode: "0644"

- name: Đặt quyền thư mục
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

**Tại sao không dùng `mode: 644`?** Giá trị không quote `644` là integer theo cách parse thông thường; module có thể diễn giải integer ấy khác ý định octal. `mode: 0644` cũng phụ thuộc vào quy tắc octal của loader/kiểu dữ liệu và dễ không nhất quán, nhất là khi chuyển YAML sang JSON hoặc khi giá trị đi qua biến.

Ansible và ansible-lint đều khuyến nghị quote octal values để giá trị rõ ràng hơn. Đối với secret, ví dụ thường là `"0600"`; với directory chỉ owner được truy cập, `"0700"`. **Không chọn mode quá rộng chỉ để làm task chạy thành công.**

### Quyền file không chỉ là cú pháp

Nếu file chứa private key hoặc token, `"0644"` có thể vẫn **quá rộng** dù parser và module hoàn toàn thành công. Cần đánh giá owner/group/mode theo mục đích, chứ không chỉ kiểm tra file YAML hợp lệ.

## 10. `-e key=value` và kiểu của extra-vars

Đây là nguồn lỗi khó thấy khi chạy playbook từ terminal hoặc CI:

~~~bash
# Giá trị extra-vars dạng key=value thường được nhận là string
ansible-playbook -i inventory.ini playbooks/site.yml \
  -e 'app_port=8080 feature_enabled=false'
~~~

Trong tình huống này, `app_port` và `feature_enabled` có thể là **strings**, không nhất thiết có kiểu integer/boolean như khai báo trong YAML.

Cách cấp extra-vars có kiểu rõ ràng:

~~~bash
# JSON object giữ kiểu số và boolean
ansible-playbook -i inventory.ini playbooks/site.yml \
  -e '{"app_port":8080,"feature_enabled":false}'
~~~

Hoặc file `site-vars.yml`:

~~~yaml
---
app_port: 8080
feature_enabled: false
allowed_hosts:
  - app01
  - app02
~~~

Chạy:

~~~bash
ansible-playbook -i inventory.ini playbooks/site.yml -e @site-vars.yml
~~~

**Không truyền credential literal trong `-e` trên command line.** Password có thể lộ qua shell history, process list hoặc log pipeline. Hãy dùng Vault/secret manager với quyền phù hợp, và không in dữ liệu đã giải mã.

### Vì sao không nên ép kiểu bừa bãi?

~~~yaml
# Có thể che giấu input sai nếu người viết dùng int với default ngầm
port: "{{ input_port | int }}"
~~~

Nếu `input_port` là chữ không hợp lệ, filter chuyển kiểu có thể cho ra giá trị mặc định ngoài ý muốn, thay vì báo lỗi rõ. Khi cần chấp nhận số dạng string, kiểm tra regex/chính sách **trước khi chuyển** và dùng `assert` sau chuyển đổi. Nếu schema yêu cầu số nguyên, tốt hơn yêu cầu input là integer ngay từ nguồn.

## 11. Jinja2: YAML hợp lệ chưa chắc biểu thức hợp lệ

YAML quyết định cấu trúc trước; Ansible/Jinja2 xử lý template theo ngữ cảnh thực thi. Hai lớp có thể báo lỗi rất khác nhau.

### Ví dụ 1 — Biến bắt đầu một scalar

~~~yaml
# SAI YAML
dest: {{ config_root }}/app.ini

# ĐÚNG YAML
dest: "{{ config_root }}/app.ini"
~~~

### Ví dụ 2 — Điều kiện `when` không cần `{{ ... }}`

~~~yaml
# KHÔNG NÊN: tạo conditional warning
when: "{{ feature_enabled }}"

# ĐÚNG nếu feature_enabled thật sự là boolean
when: feature_enabled

# Khi dữ liệu đến từ chuỗi và chủ động chấp nhận chuyển đổi
when: feature_enabled | bool
~~~

Với `when`, `failed_when`, `changed_when`, `until` và `assert.that`, Ansible đã đánh giá biểu thức điều kiện; không chèn `{{ ... }}` như khi dựng nội dung file.

**Đừng dùng `| bool` như phép thay thế cho schema của một API nghiêm ngặt.** Nếu caller phải truyền boolean thực, assert `is boolean` để nhận biết dữ liệu sai kiểu thay vì âm thầm nhận chuỗi.

### Ví dụ 3 — Biến chưa được định nghĩa

~~~yaml
- name: Kiểm tra biến bắt buộc trước khi sử dụng
  ansible.builtin.assert:
    that:
      - config_root is defined
    fail_msg: "Thiếu config_root; kiểm tra inventory và vars_files."

- name: Tạo thư mục cấu hình
  ansible.builtin.file:
    path: "{{ config_root }}"
    state: directory
    mode: "0755"
~~~

`default()` phù hợp với **giá trị tùy chọn** có fallback đã duyệt. Không nên dùng `default('/etc/production')` để che thiếu biến môi trường quan trọng rồi tình cờ ghi vào production path.

### Ví dụ 4 — Chuỗi chứa dấu Jinja2 thực sự là dữ liệu

Nếu secret hoặc config literal chứa `{{ ... }}`, Ansible có thể cố evaluate ở một số ngữ cảnh. Với dữ liệu đã xác định phải được giữ nguyên, có thể dùng YAML tag `!unsafe`:

~~~yaml
literal_template_text: !unsafe '{{ should_remain_literal }}'
~~~

`!unsafe` tránh việc template lại chuỗi đó; nó **không** bảo vệ khi chuỗi sau này bị đưa vào shell hoặc nơi có ngữ pháp khác. Không dùng `!unsafe` thay cho kiểm soát secret, biến và quyền thực thi.

## 12. Dữ liệu collection, role và inventory có cấu trúc riêng

**Không phải mọi file YAML trong một dự án Ansible đều có schema giống playbook.**

| File | Root structure thường gặp | Lỗi hay gặp |
|---|---|---|
| `playbooks/site.yml` | Sequence các plays | Bỏ `-` trước play, `tasks` bị viết thành mapping |
| `roles/myrole/tasks/main.yml` | Sequence các tasks | Thêm `hosts`/`tasks` vào role task file |
| `roles/myrole/defaults/main.yml` | Mapping biến | Viết dạng list task |
| `group_vars/all.yml` | Mapping biến | Bọc `vars:` không đúng mục đích |
| `requirements.yml` cho Galaxy | Mapping chứa `collections`/`roles` dạng list | Viết sai tên key hoặc phiên bản không hợp lệ |
| YAML inventory | Mapping `all/children/hosts/vars` | Đặt host ở sai cấp hoặc thiếu mapping |
| `meta/argument_specs.yml` | Mapping theo argument specs schema | Sai loại field hoặc nhầm task structure |

### Ví dụ role tasks bị bao sai

**SAI** trong `roles/nginx/tasks/main.yml`:

~~~yaml
---
- hosts: app_servers
  tasks:
    - name: Cài Nginx
      ansible.builtin.package:
        name: nginx
        state: present
~~~

Role task file phải chứa **sequence task**, không phải sequence play có `hosts`.

**ĐÚNG** trong role:

~~~yaml
---
- name: Cài Nginx
  ansible.builtin.package:
    name: nginx
    state: present
~~~

Playbook gọi role:

~~~yaml
---
- name: Cấu hình app servers
  hosts: app_servers
  become: true
  roles:
    - nginx
~~~

Đây là lỗi **schema Ansible**, không hẳn là lỗi cú pháp YAML. Parser có thể chấp nhận cả hai ví dụ, nhưng chỉ một cấu trúc phù hợp với loại file mà Ansible đang tải.

### Inventory YAML phải đúng cấu trúc

~~~yaml
---
all:
  children:
    app_servers:
      hosts:
        app01:
          ansible_host: 192.0.2.21
        app02:
          ansible_host: 192.0.2.22
      vars:
        ansible_user: deploy
~~~

Các địa chỉ trong `192.0.2.0/24` là địa chỉ tài liệu, không phải máy thật. Thực tế phải bảo vệ inventory và tránh in `ansible_password` trong log CI. Nếu inventory dynamic, lỗi YAML có thể chỉ là một phần; còn có thể có lỗi plugin hoặc nguồn dữ liệu bên ngoài.

## 13. Đọc lỗi thực tế: quy trình từng bước

Đừng sửa ngẫu nhiên nhiều dòng cho đến khi `--syntax-check` hết báo lỗi. Áp dụng trình tự:

1. **Sao lưu/truy vết bản đang sửa trong Git.** Biết thay đổi nào vừa gây lỗi.
2. **Đọc trọn phần đầu và cuối thông báo lỗi**, ghi lại file, dòng/cột và nội dung message. Không chỉ copy dòng cuối.
3. **Xác định lớp lỗi:** YAML parse, Ansible schema, Jinja/undefined, module/runtime.
4. **Xem block quanh vị trí báo lỗi**: mức thụt dòng, dấu gạch, quote, `: `, ` #`, scalar đa dòng.
5. **Sửa nhỏ nhất có thể**, không thay nhiều nhóm cấu hình không liên quan.
6. **Chạy lại kiểm tra tĩnh** trên đúng playbook/inventory/collection.
7. **Đối chiếu kiểu biến và context**: source của extra-vars, group_vars, host_vars, Vault, Jinja.
8. **Thử trên lab/staging**, sau đó kiểm tra `--check --diff` trong phạm vi module hỗ trợ.
9. **Xác minh postconditions** sau khi chạy thật, rồi mới triển khai nhiều máy.

### Các thông báo điển hình và câu hỏi cần hỏi

| Thông báo / dấu hiệu | Chẩn đoán ban đầu | Câu hỏi tiếp theo |
|---|---|---|
| `mapping values are not allowed in this context` | Plain scalar có `: ` hoặc mapping sai cấp | Có quên quote `msg`, `name`, URL/text? |
| `could not find expected ':'` | Mapping key/value chưa hoàn chỉnh | Dấu hai chấm ở dòng trước, quote chưa đóng? |
| `did not find expected key` | Thụt dòng, dấu quote hoặc block scope | Dòng báo lỗi có nằm dưới đúng `tasks`/module? |
| `found character '\\t' that cannot start any token` | Tab indent | Editor có tabs ở đầu dòng? |
| `expected <block end>, but found '-'` | Dấu list ở cấp không hợp lệ | `- name` đang thuộc list nào? |
| `conflicting action statements` | Một task có nhiều action keys sai cấp | Module có nằm cùng cấp với module khác? |
| `not a valid attribute for a Play` | Key task bị đặt ở play level | Có quên `tasks:` hoặc thụt sai? |
| `couldn't resolve module/action` | Module FQCN sai, thiếu collection, import | Đã cài collection tương thích chưa? |
| `'foo' is undefined` | Biến chưa có tại thời điểm evaluate | Đúng inventory/vars precedence? |
| `unsupported operand type(s)` | Kiểu biến sai hoặc biểu thức dùng sai toán tử | Có string từ `-e` thay vì integer không? |
| File quyền khác mong đợi | Octal mode bị parse không rõ | `mode` đã là `"0644"` chưa? |
| Task chạy dù biến là `"false"` | String vs boolean, conditional coercion | Nguồn biến và schema thực tế? |

Thông điệp cụ thể có thể khác theo `ansible-core`, parser, plugin và phiên bản Python; bảng trên là dấu hiệu định hướng, không phải ánh xạ tuyệt đối.

## 14. Công cụ kiểm tra: chạy theo mức độ rủi ro tăng dần

### 14.1. `yamllint`: cấu trúc YAML và style

~~~bash
# Chạy trong thư mục dự án có yamllint được cài
yamllint playbooks/site.yml
yamllint group_vars/all.yml
~~~

`yamllint` giúp tìm lỗi indentation, trailing spaces, duplicate keys, cú pháp YAML và một số phong cách. Nhưng **YAML hợp lệ không có nghĩa Ansible playbook hợp lệ**. Một số file chứa YAML có cú pháp/kiểu được Ansible chấp nhận nhưng bị lint policy cảnh báo; hãy hiểu cảnh báo và cập nhật policy có kiểm soát.

### 14.2. `ansible-playbook --syntax-check`

~~~bash
ansible-playbook \
  -i inventories/lab/hosts.yml \
  playbooks/site.yml \
  --syntax-check
~~~

Kiểm tra cấu trúc playbook, module/action ở mức Ansible có thể xác minh và khả năng tải một số dependency. Nó **không thực sự áp dụng trạng thái đích**, không bảo đảm host SSH thành công và không chứng minh mọi template runtime đã được render đúng.

### 14.3. `ansible-lint`

~~~bash
ansible-lint playbooks/site.yml
~~~

`ansible-lint` kết hợp kiểm tra cú pháp với nhiều quy tắc Ansible/YAML, như FQCN, risky file permissions, lỗi kiểu phổ biến và cấu trúc role. Nó có thể cần collections/inventory/phụ thuộc được cài đủ để load playbook. Lỗi `syntax-check` thường chặn các rule tiếp theo; **sửa parse/load trước rồi mới xử lý style**.

### 14.4. Kiểm tra inventory có kiểm soát

~~~bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --list-hosts
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --list-tasks
~~~

Những lệnh này hữu ích để xem scope thực thi. **Tránh xuất `ansible-inventory --list` không giới hạn ra log công khai** vì biến trong inventory có thể chứa credential hoặc thông tin hạ tầng nhạy cảm. Dynamic inventory hoặc plugin vẫn có thể cần thực thi logic trên control node khi đọc inventory; job PR phải chạy trong runner cô lập.

### 14.5. `--check --diff` và staging

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --check --diff --limit app01
~~~

`--check` chỉ mô phỏng ở các module có hỗ trợ; `--diff` có thể chứa dữ liệu bí mật nếu task render file nhạy cảm. Sau khi pass, vẫn cần **chạy thật trên lab/staging** để xác minh mode, checksum, service và hành vi.

### Thứ tự hợp lý

~~~mermaid
flowchart LR
    A["Review whitespace + quote"] --> B["yamllint"]
    B --> C["syntax-check"]
    C --> D["ansible-lint"]
    D --> E["Kiểm tra inventory, vars, module docs"]
    E --> F["check/diff trên lab"]
    F --> G["Apply staging + postconditions"]
~~~

Đừng kích hoạt deploy production chỉ vì `syntax-check` thành công. Cần kiểm soát quyền, inventory, secret, network và quy trình phê duyệt tương ứng.

## 15. Assertions cho kiểu dữ liệu trước khi cấu hình

Để chuyển lỗi từ “task sau này thất bại mơ hồ” thành thông báo rõ ràng, dùng `ansible.builtin.assert` ngay trước thay đổi:

~~~yaml
---
- name: Kiểm tra dữ liệu đầu vào cho ứng dụng mẫu
  hosts: app_servers
  gather_facts: false

  vars:
    app_port: 8080
    app_enabled: true
    app_allowed_hosts:
      - app01
      - app02
    app_config:
      log_level: info

  tasks:
    - name: Xác minh kiểu và phạm vi biến
      ansible.builtin.assert:
        that:
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_enabled is boolean
          - app_allowed_hosts is sequence
          - app_allowed_hosts is not string
          - app_allowed_hosts is not mapping
          - app_config is mapping
          - app_config.log_level in ['debug', 'info', 'warn', 'error']
        fail_msg: "Biến đầu vào sai kiểu hoặc ngoài phạm vi hợp lệ."
        quiet: true
~~~

**Điểm quan trọng:**

- `app_port is integer` phân biệt số `8080` với chuỗi `"8080"`.
- `app_enabled is boolean` phân biệt `true` với `"true"`.
- `sequence` có thể phù hợp với chuỗi trong một số kiểm tra Jinja, nên bổ sung `is not string` và `is not mapping` khi muốn list thực sự.
- `app_config is mapping` kiểm tra cấu trúc dictionary trước khi truy cập key của nó.

Với biến có thể chưa khai báo, hãy thêm một assertion `is defined` riêng trước khi dùng giá trị, ví dụ:

~~~yaml
- name: Bắt buộc biến env_name phải tồn tại
  ansible.builtin.assert:
    that:
      - env_name is defined
    fail_msg: "Thiếu env_name."

- name: Chỉ cho phép các môi trường đã duyệt
  ansible.builtin.assert:
    that:
      - env_name in ['lab', 'staging', 'production']
~~~

Không in giá trị token/password trong `fail_msg`, `debug` hoặc `register`. Với secret có thể cân nhắc `no_log: true`; nó che output Ansible thông thường, không có nghĩa plaintext không từng xuất hiện trong bộ nhớ.

## 16. Case study: sửa một playbook lỗi từng lớp

Ta xét một playbook triển khai file cấu hình ứng dụng mẫu. **Không chạy phiên bản lỗi**.

### 16.1. Bản lỗi — ba lớp trộn lẫn

~~~yaml
# SAI: chỉ đọc để chẩn đoán
- name: Deploy demo
  hosts: app_servers
  vars:
    app_port: "8080"
    app_enabled: "false"
    dest_root: {{ config_root }}
  tasks:
    - name: Write config: service
      ansible.builtin.copy:
      content: "port={{ app_port }}\n"
        dest: "{{ dest_root }}/app.conf"
        mode: 644
    - name: Restart service
      ansible.builtin.service:
        name: demo-app
        state: restarted
      when: app_enabled
~~~

Các vấn đề:

1. `dest_root: {{ config_root }}` bắt đầu scalar bằng `{` nhưng không quote → **lỗi YAML parse**.
2. `- name: Write config: service` chứa `: ` và không quote cả giá trị → có thể **lỗi YAML parse**.
3. `content` thụt không đủ so với `ansible.builtin.copy` → **sai cấu trúc mapping/module arguments**.
4. `app_port: "8080"` là string trong YAML, không phải integer.
5. `app_enabled: "false"` là string; dùng trực tiếp trong `when` là **sai kiểu/ngữ nghĩa** so với dự định boolean.
6. `mode: 644` không phải cách ghi rõ quyền bát phân `0644`.
7. `config_root` chưa chắc được định nghĩa.
8. Không có kiểm tra file/permission sau copy, cũng không xác minh `demo-app` thật sự tồn tại.
9. Task restart service có thể không phù hợp lab; không nên tự restart dịch vụ chưa cài.

### 16.2. Bản sửa — parse, schema, hành vi

Giả định các máy lab Linux họ Debian có Python và Ansible có thể `become`. Ví dụ cố ý **không restart service thật** để tránh phụ thuộc chưa được tạo.

~~~yaml
---
- name: Cấu hình file mẫu sau khi kiểm tra đầu vào
  hosts: app_servers
  gather_facts: false
  become: true
  serial: 1

  vars:
    config_root: /etc/example-diagnostics
    app_port: 8080
    app_enabled: false
    expected_content: "port={{ app_port }}\nenabled={{ app_enabled | lower }}\n"

  pre_tasks:
    - name: Kiểm tra schema biến trước khi ghi file
      ansible.builtin.assert:
        that:
          - config_root is string
          - config_root == '/etc/example-diagnostics'
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_enabled is boolean
        fail_msg: "Biến đầu vào chưa đúng kiểu hoặc phạm vi."
        quiet: true

    - name: Kiểm tra kiểu đối tượng của thư mục đích
      ansible.builtin.stat:
        path: "{{ config_root }}"
        follow: false
      register: config_root_before

    - name: Không thay một symlink hoặc file thường bằng thư mục
      ansible.builtin.assert:
        that:
          - >
            not config_root_before.stat.exists or
            (config_root_before.stat.isdir | default(false))
        fail_msg: "Đích /etc/example-diagnostics bị chiếm bởi đối tượng khác."

  tasks:
    - name: Tạo thư mục cấu hình
      ansible.builtin.file:
        path: "{{ config_root }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Ghi file cấu hình mẫu
      ansible.builtin.copy:
        content: "{{ expected_content }}"
        dest: "{{ config_root }}/app.conf"
        owner: root
        group: root
        mode: "0644"

    - name: Đọc file sau khi apply thật
      ansible.builtin.stat:
        path: "{{ config_root }}/app.conf"
        checksum_algorithm: sha256
        follow: false
      register: config_after
      when: not ansible_check_mode

    - name: Xác minh file và kiểu, quyền, checksum
      ansible.builtin.assert:
        that:
          - config_after.stat.isreg | default(false)
          - config_after.stat.mode | default('') == '0644'
          - config_after.stat.pw_name | default('') == 'root'
          - config_after.stat.checksum | default('') == (expected_content | hash('sha256'))
        fail_msg: "File được ghi nhưng không đạt postconditions."
      when: not ansible_check_mode
~~~

**Tại sao bản sửa an toàn hơn?**

- `app_port` là số thật, `app_enabled` là boolean thật; assertions yêu cầu đúng kiểu trước khi tạo file.
- `config_root` cố định dưới `/etc`, không nhận đường dẫn tùy ý từ người dùng.
- `copy.content` được dựng từ dữ liệu có kiểm tra; Jinja2 render cổng và boolean theo cấu trúc mong muốn.
- `mode` được quote theo octal notation.
- `stat follow: false` xác minh đích thư mục không phải symlink trước khi ghi.
- Postcondition so checksum SHA-256, loại file, mode và owner; không chỉ nhìn `changed`.
- `when: not ansible_check_mode` tránh kết luận sai khi `--check` chưa tạo file thực.
- `serial: 1` giúp áp dụng từng host. Đây là điều kiện giảm tác động, không thay thế kiểm thử dịch vụ hoặc rollback.

**Giới hạn ví dụ:** Nếu `config_root` có thể bị một tiến trình khác thay đổi giữa `stat` và `file/copy`, vẫn có race; cần kiểm soát owner/quyền của thư mục cha, không chạy trên cây writable bởi user không tin cậy. Nội dung này là file cấu hình **không có secret**; với token/password cần mode hẹp hơn và `no_log`/`diff: false` phù hợp.

### 16.3. Kiểm tra trước khi apply

Giả sử file được lưu là `playbooks/diagnostics-demo.yml` và inventory lab là `inventory.ini`:

~~~bash
# Kiểm tra YAML và chính sách style
yamllint playbooks/diagnostics-demo.yml

# Kiểm tra playbook/module load
ansible-playbook -i inventory.ini \
  playbooks/diagnostics-demo.yml --syntax-check

# Chạy linter Ansible
ansible-lint playbooks/diagnostics-demo.yml

# Mô phỏng thay đổi ở một host lab
ansible-playbook -i inventory.ini \
  playbooks/diagnostics-demo.yml --check --diff --limit app01

# Sau khi đã kiểm tra môi trường lab, mới apply thật
ansible-playbook -i inventory.ini \
  playbooks/diagnostics-demo.yml --limit app01
~~~

Lưu ý việc chạy `--check` không chứng minh file cuối đã có; hãy chạy postcondition sau lần áp dụng thật. `--diff` có thể hiện nội dung file nên không dùng bừa bãi với secret.

## 17. Lỗi khó thấy khác: duplicate keys, anchors và merge

### Duplicate mapping keys

~~~yaml
# SAI: cùng một key xuất hiện hai lần
vars:
  app_port: 8080
  app_port: 9090
~~~

Một số parser có thể chấp nhận và dùng giá trị sau cùng, hoặc cảnh báo/lỗi tùy cấu hình. Không dựa vào hành vi đó; **mỗi mapping key nên chỉ xuất hiện một lần**. `ansible-lint`/`yamllint` có thể giúp phát hiện duplicate keys, giảm nguy cơ biến bị ghi đè âm thầm.

### YAML anchors và aliases

~~~yaml
---
common_options: &common_options
  owner: root
  group: root
  mode: "0644"

example_file:
  <<: *common_options
  path: /etc/example-app/app.conf
~~~

Đây là ví dụ YAML mapping có dùng anchor `&common_options`, alias `*common_options` và merge key `<<`. Khi được loader hỗ trợ, chúng có thể giảm trùng lặp dữ liệu. Tuy nhiên:

- Anchor/alias có phạm vi tài liệu YAML; không dùng như cách tham chiếu biến Ansible giữa các file khác nhau.
- Các file/tool khác YAML có thể áp dụng quy tắc loader khác nhau.
- Khi debug, hãy xác định giá trị **sau merge**, không chỉ đọc block gốc.
- Khi mô hình Ansible phức tạp, Jinja2 vars/defaults hoặc cấu trúc role rõ ràng thường dễ bảo trì hơn việc lạm dụng alias.

### Lists vs dictionaries ở vị trí cần list

~~~yaml
# SAI về cấu trúc Ansible: tasks không phải list
tasks:
  name: Ping
  ansible.builtin.ping:

# ĐÚNG
tasks:
  - name: Ping
    ansible.builtin.ping:
~~~

YAML có thể parse cả hai, nhưng Ansible yêu cầu `tasks` là sequence. Đây là ví dụ tiêu biểu về lý do **không dừng ở yamllint**.

## 18. Những tình huống thực tế đáng lưu ý

### Tình huống A — YAML có biến kiểu string và điều kiện “ngược”

~~~yaml
vars:
  should_restart: "false"

tasks:
  - name: Restart service nếu được phép
    ansible.builtin.service:
      name: nginx
      state: restarted
    when: should_restart
~~~

Biến `"false"` là string, không phải boolean. Các phiên bản Ansible có thể cảnh báo hoặc xử lý điều kiện không boolean khác nhau; **không dựa vào sự ép kiểu ngầm**. Sửa nguồn:

~~~yaml
vars:
  should_restart: false
~~~

Và nếu biến do CI cấp, validate `is boolean` hoặc quy ước chuyển đổi rõ ràng.

### Tình huống B — Trailing whitespace không làm syntax fail nhưng làm lint fail

~~~yaml
# Một file có khoảng trắng ở cuối dòng có thể vẫn parse được.
# Editor có thể hiển thị trailing spaces khi bật "render whitespace".
~~~

Đây là lỗi style cần dọn cho nhất quán, không phải bằng chứng task sai. `yamllint` và quy tắc YAML của `ansible-lint` có thể giúp chặn chúng từ CI.

### Tình huống C — YAML parser thành công nhưng module yêu cầu string/list

~~~yaml
- name: Ví dụ kỳ vọng danh sách package
  ansible.builtin.package:
    name:
      - nginx
      - curl
    state: present
~~~

Đa số module cho phép một số dạng input, nhưng từng argument có **schema của module riêng**. Xem `ansible-doc -t module ansible.builtin.package` hoặc tài liệu collection đang dùng. Không tự đoán vì YAML hợp lệ nên module chấp nhận mọi kiểu.

### Tình huống D — Ký tự đặc biệt trong SSH key hoặc mật khẩu Vault

Không paste secret vào YAML plaintext chỉ để vượt lỗi quote. Dùng Vault:

~~~bash
# Cấp Vault password bằng prompt, không đưa plaintext secret vào history
ansible-vault create --vault-id prod@prompt group_vars/production/vault.yml
~~~

Trước khi đặt dữ liệu bí mật vào vars, bảo đảm giá trị có format và kiểu đúng; secret có ký tự `#`, `:`, dấu quote hoặc `{{ ... }}` cần được xử lý đúng dưới dạng string literal. Không dùng `debug: var=ansible_password` hoặc gửi nội dung Vault đã giải mã lên log CI.

### Tình huống E — Lỗi đến từ collection/plugin chứ không phải YAML

Thông báo `couldn't resolve module/action 'vendor.collection.module'` không nhất thiết liên quan dấu nháy. Có thể collection chưa được cài, FQCN sai, version yêu cầu mới, dependency hoặc execution environment khác. Kiểm tra:

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.copy
~~~

Không cài collection tùy ý lên production Controller để sửa một lỗi. Hãy cập nhật `requirements.yml` và EE image có kiểm soát, test trước khi phát hành.

### Tình huống F — Playbook chạy được từ laptop nhưng CI lỗi

Khác biệt thường gồm:

- Phiên bản `ansible-core`, Jinja2, PyYAML hoặc collections.
- File path tương đối, thư mục làm việc và `ansible.cfg` khác nhau.
- CI truyền extra-vars bằng `key=value` thay vì JSON/YAML, dẫn đến sai kiểu.
- Inventory/host_vars được tải khác nhau, hoặc có biến ưu tiên cao hơn.
- Chứng chỉ/SSH key/WinRM credential hoặc network riêng.
- Runner có policy lint chặt hơn cấu hình của laptop.

Để giảm sai khác, dùng **Execution Environment cố định theo image digest** trên laptop, CI và Controller, cùng project Git commit và manifest dependency đã được duyệt. Nhưng kể cả cùng EE, inventory, secret, network và target state vẫn cần kiểm tra.

## 19. Checklist sửa YAML trước khi mở pull request

| Câu hỏi kiểm tra | Việc cần làm |
|---|---|
| Indent chỉ dùng spaces và có một quy ước? | Bật whitespace, chạy yamllint |
| Mỗi sequence có dấu `-` đúng cấp? | Kiểm tra plays, tasks, loops và values |
| Có text chứa `: ` hoặc ` #` không? | Quote toàn scalar |
| Giá trị bắt đầu `{{ ... }}` đã được quote? | Dùng `"{{ var }}"` hoặc `'{{ var }}'` hợp lệ |
| Có đường dẫn Windows chứa backslash? | Dùng nháy đơn hoặc escape nháy kép |
| `|`/`>` có đúng yêu cầu newline? | So nội dung output và checksum |
| Boolean viết `true`/`false`, không phải `"false"`? | Kiểm tra schema type |
| Số phiên bản, mã bắt đầu bằng 0 có được quote? | Tránh coercion không mong muốn |
| Mode POSIX ở dạng `"0644"`/`"0755"`? | Đánh giá luôn quyền thực tế |
| Mọi `tasks` là list, `vars` là mapping? | Phân biệt schema từng loại file |
| Extra-vars từ CI có giữ kiểu? | Dùng JSON hoặc `-e @vars.yml` |
| Có duplicate keys hoặc alias khó hiểu? | Bật rule lint và review |
| `when`, `failed_when`, `assert.that` không chèn `{{ }}`? | Viết biểu thức Jinja trực tiếp |
| Có biến bắt buộc bị undefined/null? | Preflight assertions, fallback có chủ đích |
| `yamllint`, `--syntax-check`, `ansible-lint` pass? | Chặn merge khi lỗi |
| Có thử trên lab và kiểm tra postconditions? | Không dừng ở kiểm tra syntax |
| Output/diff/log có thể chứa secret? | Bật no_log/diff false phù hợp, bảo vệ CI |

## 20. Bài thực hành

### Bài 1 — Tìm lỗi thụt dòng

Cho snippet:

~~~yaml
- name: Lab
  hosts: app_servers
  tasks:
    - name: Tạo thư mục
    ansible.builtin.file:
      path: /tmp/demo
      state: directory
~~~

Hãy sửa để `ansible.builtin.file` là action của task và arguments nằm dưới module. Giải thích mối quan hệ giữa `tasks`, `- name` và `path`.

### Bài 2 — Tìm lỗi quote và `: `

~~~yaml
- name: Báo trạng thái
  ansible.builtin.debug:
    msg: Result: config updated # ok
~~~

Viết lại để output chứa nguyên văn `Result: config updated # ok` và không bị YAML hiểu thành mapping/comment.

### Bài 3 — Dự đoán kiểu của YAML values

Hãy phân loại các giá trị sau thành string, integer, boolean, float hoặc null theo kỳ vọng của loader Ansible, rồi chỉ rõ giá trị nào cần quote để giữ nguyên text:

~~~yaml
port: 8080
port_string: "8080"
enabled: false
enabled_string: "false"
release: "01.20"
optional: null
label: "on"
~~~

### Bài 4 — Phân biệt lỗi parse và lỗi schema

~~~yaml
---
- name: Example
  hosts: localhost
  tasks:
    name: Ping
    ansible.builtin.ping:
~~~

YAML có thể parse không? Ansible có chấp nhận `tasks` là mapping không? Hãy sửa rồi kiểm tra bằng `--syntax-check`.

### Bài 5 — Kiểm tra kiểu extra-vars

Viết một playbook dùng `assert` yêu cầu `app_port is integer` và `app_enabled is boolean`. So sánh khi chạy bằng `-e 'app_port=8080 app_enabled=false'` với `-e '{"app_port":8080,"app_enabled":false}'`. Giải thích vì sao kết quả khác nhau.

### Bài 6 — Chẩn đoán mode file

Một task dùng `mode: 644` cho file chứa token. Hãy nêu hai vấn đề riêng: **kiểu và cơ số** của giá trị YAML, và **quyền 0644 không phù hợp cho secret**. Viết lại với mode phù hợp, owner/group, Vault và output không lộ dữ liệu.

### Bài 7 — Phân biệt `|` và `>`

Tạo hai task `copy.content`, một dùng `|` và một dùng `>-`, với hai dòng text. So sánh số ký tự xuống dòng trong file kết quả và checksum. Trả lời vì sao việc này quan trọng cho file cấu hình.

### Bài 8 — Chẩn đoán playbook nhiều lỗi

Dùng bản lỗi ở mục 16, sửa tuần tự: YAML parse → thụt dòng → kiểu biến → mode → preflight → postcondition. Ghi rõ mỗi lần sửa giải quyết lỗi thuộc **tầng** nào.

### Câu hỏi ôn tập

1. YAML parser báo lỗi tại dòng N có chứng minh dòng N luôn là nguyên nhân gốc?
2. Vì sao Tab không thể dùng làm YAML indentation?
3. Khi nào nên quote một plain scalar chứa dấu hai chấm?
4. `"false"` có phải boolean không?
5. Vì sao `mode: "0644"` an toàn hơn `mode: 644`?
6. Dùng `-e key=value` có giữ kiểu boolean nguyên vẹn như file YAML không?
7. Khi giá trị bắt đầu bằng `{{ some_var }}`, cần làm gì?
8. Vì sao `when` không cần cặp `{{ }}`?
9. Khác nhau giữa `shell: |` và `shell: >` là gì?
10. `yamllint` pass có đồng nghĩa Ansible module sẽ chạy đúng?
11. `--syntax-check` có kiểm tra service đã hoạt động trên host không?
12. Vì sao nên kiểm tra hậu điều kiện dù playbook đã có `changed: true`?

**Gợi ý trả lời:** (1) Không; (2) YAML dùng spaces cho indentation; (3) khi có `: ` hoặc dễ nhập nhằng; (4) không, là string; (5) tránh nhầm integer/octal và giữ cú pháp rõ; (6) thường không, giá trị dạng string; (7) quote toàn scalar; (8) điều kiện đã là biểu thức Jinja; (9) literal giữ dòng, folded gộp nhiều newline; (10) không; (11) không; (12) trạng thái báo của module không chứng minh kết quả vận hành thật.

## 21. Kết luận

Các lỗi YAML trong Ansible không chỉ là chuyện dấu cách hoặc dấu nháy. Một bản YAML có thể **parse thành công mà vẫn sai cấu trúc playbook**, và playbook có thể **qua syntax-check nhưng sai kiểu dữ liệu khi chạy**. Những lỗi như boolean bị biến thành string, file mode không được quote, thông số bị extra-vars ghi đè hoặc Jinja2 render sai có thể tạo hậu quả hạ tầng nghiêm trọng.

Hãy xử lý theo trình tự: **xác định tầng lỗi → xem block liên quan → sửa nhỏ nhất → lint → syntax-check → xác minh kiểu biến → check/diff có kiểm soát → thử lab/staging → hậu kiểm**. Kết hợp quy ước indentation, quoting, asserts, Vault và Execution Environment cố định để dự án Ansible dễ đọc, dễ kiểm thử và vận hành nhất quán trên nhiều máy.

## Tài liệu chính thức để đọc thêm

- [Ansible — YAML Syntax](https://docs.ansible.com/projects/ansible/latest/reference_appendices/YAMLSyntax.html): mapping, sequence, dấu nháy, `: `, ` #`, block scalar và gotchas.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): quote biến Jinja2, kiểu dữ liệu, nơi khai báo và precedence.
- [Ansible — Advanced playbook syntax](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_advanced_syntax.html): `!unsafe` và cú pháp YAML nâng cao.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, expressions và thông báo lỗi.
- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm tra schema và điều kiện tiên quyết.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): xác minh file, mode, owner và checksum.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn kiểm tra trước khi thực thi.
- [Ansible Lint — YAML rule](https://docs.ansible.com/projects/lint/rules/yaml/): quy tắc indentation, duplicate keys, octal values và truthy values.
- [Ansible Lint — Syntax-check rule](https://docs.ansible.com/projects/lint/rules/syntax-check/): điều kiện tải playbook hợp lệ trước các bước lint tiếp theo.
- [Ansible — Windows path formatting](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_usage.html): xử lý dấu backslash và dấu nháy trong Windows YAML.
