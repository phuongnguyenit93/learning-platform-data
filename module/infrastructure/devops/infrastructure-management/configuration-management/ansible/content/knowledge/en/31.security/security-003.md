# Đánh giá ranh giới tin cậy của lookup, template và plugin trong Ansible

Ansible thường được xem là công cụ “chạy YAML”, nhưng một playbook không chỉ chứa dữ liệu tĩnh. Khi Ansible xử lý inventory, biến, biểu thức Jinja2, `lookup`, filter và các plugin, một phần logic được **thực thi ngay trên máy điều khiển (controller)** hoặc trong **Execution Environment (EE)** của hệ thống tự động hóa. Một biến xuất phát từ pull request, một template được tải từ repository chưa kiểm duyệt hoặc một collection không rõ nguồn gốc có thể đi qua ranh giới giữa **dữ liệu không tin cậy** và **mã có quyền truy cập tài nguyên nhạy cảm**.

Chẳng hạn, người vận hành dùng Ansible Vault để bảo vệ mật khẩu production nhưng chạy playbook được sửa bởi người không có quyền production. Nếu playbook có thể gọi lookup/plugin tùy ý trong job đang giữ credential production, việc không cho người sửa playbook xem trực tiếp mật khẩu **không đủ** để tạo ranh giới an toàn. Tương tự, một tên file template được ghép từ dữ liệu bên ngoài hoặc một lệnh shell được dựng từ biến inventory có thể làm thay đổi phạm vi dữ liệu được đọc hoặc lệnh được thực thi.

Bài học thuộc chương **Bảo mật** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nội dung dựa trên kiến thức về inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault và vận hành nhiều máy. Mục tiêu là đánh giá **ai kiểm soát từng đầu vào, đoạn mã nào được chạy ở đâu, mã đó có quyền gì và dữ liệu nhạy cảm có thể đi đến đâu**.

Sau bài này, bạn có thể:

- Phân biệt dữ liệu đầu vào, biểu thức Jinja2, template, lookup, filter và plugin thực thi.
- Vẽ luồng dữ liệu từ inventory/SCM/API tới controller, managed node, logs và file đích.
- Giải thích vì sao lookup `file`, `env` và đặc biệt `pipe` phải được đánh giá theo quyền của controller/EE.
- Nhận diện rủi ro khi tên template, đường dẫn, host pattern, lệnh hoặc tên plugin bị điều khiển bởi nguồn không tin cậy.
- Thiết kế các biện pháp như allowlist, cấu trúc dữ liệu cố định, `command.argv`, `!unsafe`, `no_log`, phân quyền và kiểm duyệt dependencies.
- Xác định giới hạn của Ansible Vault, `--check`, YAML lint và FQCN đối với bảo mật.

## 1. Ranh giới tin cậy là gì?

**Ranh giới tin cậy (trust boundary)** là nơi dữ liệu hoặc mã từ một bên có mức quyền thấp hơn được đưa vào một thành phần có mức quyền cao hơn. Câu hỏi không đơn giản là “đầu vào có hợp lệ về YAML không?”, mà là “đầu vào này có thể khiến hệ thống thực hiện một hành vi mà chủ sở hữu quyền cao hơn không chủ đích cho phép không?”.

Trong Ansible, ví dụ về ranh giới:

- Nội dung của pull request từ cộng tác viên đi vào playbook do runner production thực thi.
- Biến inventory lấy từ cloud tags hoặc CMDB đi vào Jinja2 và tạo đường dẫn file/lệnh.
- Tên file được người dùng nhập đi vào `lookup('file', ...)` trên controller.
- Một collection được tải từ registry đi vào **plugin search path** của EE có quyền tiếp cận credentials.
- Giá trị bí mật được giải mã từ Vault đi vào một template, module, callback hoặc CI log.

```mermaid
flowchart LR
    U["Nguồn đầu vào<br/>SCM, inventory, API, survey, extra vars"] --> V["Biến + biểu thức Jinja2"]
    V --> L["Lookup / filter / template / plugin"]
    E["Controller / Execution Environment<br/>file, env, token, SSH key, quyền mạng"] --> L
    L --> A["Task / module / kết nối"]
    A --> H["Managed hosts"]
    A --> O["Stdout, callback, log, artifact"]
    L --> O
```

Sơ đồ không khẳng định mọi plugin đều có cùng hành vi. Nó cho thấy nơi phải kiểm soát **mã được chạy và dữ liệu được đọc**. Đối với một task dùng plugin trên controller, mức quyền của plugin phụ thuộc vào môi trường thực thi và credential được cấp cho job; nó không được giới hạn tự động theo mức quyền của người đã cung cấp một biến.

### Bốn câu hỏi khi phân tích một biểu thức

1. **Ai kiểm soát nó?** Người sửa được Git? Người đặt `-e`? Nguồn cloud tag? Một service account? Người duyệt release?
2. **Nó được diễn giải như thế nào?** Là một chuỗi dữ liệu thuần, biểu thức Jinja2, đường dẫn, tên plugin, lệnh shell hay nội dung YAML mà Ansible sẽ parse?
3. **Nó chạy ở đâu, với quyền gì?** Controller/EE, managed node, bộ điều khiển cloud API hay tiến trình ngoài Ansible?
4. **Hậu quả có thể quan sát được?** Đọc file trên controller, thay đổi host, rò rỉ vào log, gọi API bên ngoài hay ghi đè cấu hình?

Không thể trả lời đầy đủ bằng việc chỉ nhìn file playbook. Cần biết ai được sửa repository, job chạy dưới danh tính nào, các collection được nạp từ đâu và hệ thống nào giữ bí mật.

## 2. Phân loại nguồn dữ liệu theo độ tin cậy

| Nguồn đầu vào | Ví dụ | Có thể tin cậy đến đâu? |
| --- | --- | --- |
| Mã playbook/role trên branch được bảo vệ | `roles/web/tasks/main.yml` đã review | Chỉ tin trong phạm vi quy trình review và quyền sửa branch thực sự được cưỡng chế. |
| Inventory lưu trong SCM | Tên host, biến `app_port`, `profile` | Có thể bị sửa qua PR; cần kiểm tra đầu vào ngay cả khi YAML hợp lệ. |
| Dynamic inventory từ cloud API | Tags, hostnames, metadata | Cloud account có thể có nhiều người/quy trình sửa tags; không coi tags là mã tin cậy. |
| Extra vars hoặc AWX survey | `deployment_env`, `config_profile` | Người có quyền launch có thể kiểm soát giá trị; không mặc định được quyền chọn đường dẫn/plugin tùy ý. |
| Bí mật do Vault/secret manager cấp | `db_password`, token API | Giá trị được xác thực/cấp phát theo chính sách, nhưng vẫn phải bảo vệ cách sử dụng và đầu ra. |
| Template từ collection bên thứ ba | `.j2`, filter plugin, lookup plugin | Là mã hoặc dữ liệu có thể được diễn giải; cần kiểm duyệt nguồn và phiên bản. |
| Giá trị trả về từ một task | `register`, output của command/API | Có thể chứa dữ liệu bên ngoài, nội dung không kiểm soát hoặc secret; không tự “sạch” chỉ vì ở trong biến Ansible. |

**Đặc biệt:** mức độ tin cậy không chỉ phụ thuộc nơi lưu. Một file YAML có mặt trong repository nội bộ vẫn có thể do PR chưa review tạo ra. Ngược lại, một giá trị từ API đáng tin về danh tính vẫn có thể chứa ký tự đặc biệt hoặc không đáp ứng hợp đồng dữ liệu của task.

## 3. Lookup chạy ở đâu và có quyền gì?

Lookup plugin được dùng trong biểu thức Jinja2 để lấy dữ liệu từ nguồn bên ngoài biểu thức. Các lookup thường được **thực thi trên controller** (hoặc môi trường EE nơi Ansible đang chạy), không phải trên managed host như một module Linux thông thường.

Ví dụ:

```yaml
---
- name: Minh họa lookup chạy ở phía controller
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    sample_path: "{{ playbook_dir }}/data/message.txt"

  tasks:
    - name: Đọc tệp ở phía controller bằng lookup
      ansible.builtin.set_fact:
        sample_text: "{{ lookup('ansible.builtin.file', sample_path) }}"

    - name: Chỉ thông báo số ký tự, không in dữ liệu nguồn
      ansible.builtin.debug:
        msg: "Đã đọc {{ sample_text | length }} ký tự từ dữ liệu lab."
```

Playbook giả định `data/message.txt` đã được tạo tại thư mục bên cạnh playbook. Dù `hosts` đổi thành một máy từ xa, `lookup('ansible.builtin.file', ...)` vẫn đọc **đường dẫn trên controller/EE**. Nó không tương đương với module `ansible.builtin.slurp` hoặc một task đọc file trên managed node.

### Một số lookup thường gặp

| Lookup | Nguồn dữ liệu hoặc tác động | Ranh giới cần xem |
| --- | --- | --- |
| `ansible.builtin.file` | Đọc nội dung file trên controller | Đường dẫn có bị điều khiển từ biến không? File có chứa bí mật? |
| `ansible.builtin.env` | Đọc biến môi trường của tiến trình Ansible | EE/runner đang chứa credentials hoặc metadata gì? |
| `ansible.builtin.pipe` | Thực thi lệnh và lấy output ở phía controller | Chuỗi lệnh được dựng từ nguồn nào, có ký tự shell hoặc tác động phụ không? |
| `ansible.builtin.password` | Có thể quản lý mật khẩu được sinh/lưu trong file cục bộ | File đầu ra nằm đâu, ai đọc được, có được dọn đúng không? |
| Lookup của collection khác | API, secret store, file hoặc dịch vụ tùy plugin | Mã plugin và phạm vi credential được cấp có được kiểm duyệt không? |

Không nên dựa vào tên “lookup” để kết luận nó là thao tác **chỉ đọc**. Một lookup/plugin có thể thực thi mã, gọi mạng hoặc có tác động phụ tùy cách triển khai. Nếu collection chứa plugin tùy biến, mã của plugin cần được xem như một phần của cơ sở mã tin cậy.

### 3.1. Nguy cơ với `env`

Ví dụ đọc biến không nhạy cảm:

```yaml
- name: Đọc nhãn môi trường được runner cấp
  ansible.builtin.debug:
    msg: >-
      Nhãn build: {{
        lookup('ansible.builtin.env', 'BUILD_LABEL', default='local')
      }}
```

Giá trị trả về nằm trong môi trường của **controller/EE**, không phải biến môi trường của dịch vụ đang chạy trên managed host. Nếu job được cấp token hoặc mật khẩu qua environment, lookup/plugin chạy trong cùng phạm vi có thể có cơ hội đọc những biến mà tiến trình được phép truy cập.

Không in `env` vô chọn lọc, không đưa secret vào debug và không đặt tất cả credentials của mọi môi trường chung một runner rồi chỉ dựa vào một nhãn `deployment_env`.

### 3.2. Nguy cơ với `pipe`

Biểu thức sau minh họa một anti-pattern:

```yaml
# KHÔNG dùng mô hình này với giá trị do người dùng kiểm soát.
report: "{{ lookup('ansible.builtin.pipe', 'some-tool --name ' ~ report_name) }}"
```

Nếu `report_name` đến từ survey, dynamic inventory hoặc một nguồn chưa được kiểm tra, nó có thể làm thay đổi cách chuỗi lệnh được xử lý. Đặc biệt, `pipe` thực thi lệnh **trên controller**, nơi có thể có quyền/credential nhạy cảm hơn nhiều managed node. Đưa chuỗi từ nguồn không tin cậy thẳng vào lệnh là một nguy cơ **command injection**.

**Cách xử lý ưu tiên:** không dùng `pipe` cho tác vụ có thể thực hiện bằng module khai báo trạng thái, lookup chuyên biệt với tham số tách biệt hoặc một bước đã được thiết kế để không diễn giải input thành lệnh. Nếu bắt buộc gọi chương trình, hãy xác định trước danh sách thao tác cho phép, kiểm tra kiểu dữ liệu, tránh shell và dùng tham số tách biệt khi công cụ hỗ trợ.

Không coi thao tác `| quote` đơn lẻ là cơ chế bảo mật hoàn chỉnh cho mọi chuỗi lệnh. Nó hỗ trợ quoting đối số trong những trường hợp phù hợp, nhưng không sửa được thiết kế cho phép người dùng chọn chương trình, shell snippet hoặc tùy ý thao tác trên controller.

## 4. Jinja2 template không tự biến dữ liệu lạ thành đáng tin cậy

Jinja2 được dùng để thay biến trong YAML, kết xuất file cấu hình và xử lý biểu thức. Trong Ansible, nhiều giá trị như `{{ app_port }}`, `{{ lookup(...) }}` hay `{{ hostvars[...] }}` được đánh giá khi task chuẩn bị tham số. Template `.j2` thường được **render ở phía controller**, sau đó nội dung được chuyển đến đích theo module hoặc action tương ứng.

Ví dụ template thông thường:

**`templates/service.conf.j2`**

```jinja2
[service]
port={{ service_port }}
log_level={{ service_log_level }}
```

Nếu `service_port` hay `service_log_level` đến từ nguồn không tin cậy, không nên đưa thẳng vào file cấu hình rồi giả định ứng dụng sẽ từ chối đầu vào không hợp lệ. Jinja2 chỉ chuyển dữ liệu thành văn bản; **nó không tự kiểm tra hợp đồng của ứng dụng đích**.

### 4.1. Đầu vào chưa kiểm tra có thể thay đổi cấu trúc file

Giả sử ứng dụng dùng định dạng `key=value`. Biến `service_log_level` nhận một chuỗi có ký tự xuống dòng. Khi render, giá trị có thể tạo thêm dòng cấu hình ngoài ý định. Đây không nhất thiết là lỗ hổng của Jinja2, mà là việc không xác định **ngữ pháp dữ liệu đầu vào** trước khi đưa nó vào ngôn ngữ cấu hình khác.

Ưu tiên:

1. Kiểm tra `service_log_level` thuộc allowlist như `debug`, `info`, `warn`, `error`.
2. Kiểm tra port là số nguyên trong khoảng được phép.
3. Sử dụng bộ sinh cấu hình/module chuyên biệt nếu có, thay vì tự ghép văn bản phức tạp.
4. Khi tạo JSON, dùng `to_json` hoặc `to_nice_json` trên cấu trúc dữ liệu phù hợp thay vì ghép dấu ngoặc và dấu nháy thủ công.
5. Khi đưa dữ liệu vào shell, tránh shell hoặc dùng `argv`, không nhầm escaping của JSON với escaping của shell.

Ví dụ kiểm tra đầu vào trong playbook:

```yaml
---
- name: Kiểm tra biến cấu hình trước khi tạo file
  hosts: app
  gather_facts: false

  pre_tasks:
    - name: Ràng buộc giá trị đầu vào
      ansible.builtin.assert:
        that:
          - service_log_level in ['debug', 'info', 'warn', 'error']
          - service_port is integer
          - service_port >= 1024
          - service_port <= 65535
        fail_msg: "Cấu hình dịch vụ không thỏa hợp đồng đầu vào."

  tasks:
    - name: Triển khai cấu hình qua template
      ansible.builtin.template:
        src: service.conf.j2
        dest: /etc/example-app/service.conf
        owner: root
        group: root
        mode: "0644"
      become: true
```

Đây là ví dụ khái niệm; `service_port is integer` chỉ thành công nếu biến thực sự có kiểu số nguyên, không phải chuỗi `"8080"`. Nếu nguồn inventory cung cấp chuỗi, cần chuyển đổi **có kiểm tra** theo hợp đồng, tránh dùng phép ép kiểu che đầu vào sai. Trong production nên xác minh thêm sự hiện diện của biến, file đích, cú pháp ứng dụng và readiness sau thay đổi.

### 4.2. Template path cũng là một đầu vào nhạy cảm

Anti-pattern:

```yaml
# Không cho người dùng tự chọn đường dẫn template tùy ý.
- name: Tạo cấu hình
  ansible.builtin.template:
    src: "{{ requested_template }}"
    dest: /etc/example-app/service.conf
```

Nếu `requested_template` do người gọi job hoặc dữ liệu inventory điều khiển, phạm vi tệp template được chọn có thể vượt khỏi thiết kế mong muốn, tùy đường tìm kiếm và cách xử lý đường dẫn. Đừng cho rằng chỉ vì tên cuối có `.j2` thì nội dung được bảo đảm an toàn.

Cách tốt hơn là **chỉ cho chọn một nhãn trong allowlist**, sau đó ánh xạ tới tệp template do repository tin cậy quản lý:

```yaml
vars:
  config_profiles:
    baseline: service-baseline.conf.j2
    hardened: service-hardened.conf.j2

tasks:
  - name: Chỉ nhận profile đã phê duyệt
    ansible.builtin.assert:
      that:
        - selected_profile is defined
        - selected_profile in ['baseline', 'hardened']

  - name: Tạo cấu hình từ template trong allowlist
    ansible.builtin.template:
      src: "{{ config_profiles[selected_profile] }}"
      dest: /etc/example-app/service.conf
      mode: "0644"
    become: true
```

Tuy nhiên, **allowlist bên trong playbook chỉ có ý nghĩa nếu người cấp biến không đồng thời được sửa chính playbook/role hoặc `config_profiles`**. Với job production, kiểm soát Git branch, Job Template, surveys/extra vars và quyền cập nhật Project là một phần của cùng ranh giới.

### 4.3. Tên file và đích ghi cần được kiểm soát riêng

Một template được chọn an toàn vẫn có thể gây hại nếu `dest` ghép từ biến ngoài:

```yaml
# Không đưa đường dẫn tùy ý từ survey thẳng vào đích ghi.
dest: "{{ user_selected_destination }}"
```

Nếu playbook chạy `become: true`, khả năng ghi phụ thuộc quyền nâng cấp trên managed node. Đường dẫn do người dùng cung cấp có thể khiến tệp bị ghi ra khỏi thư mục ứng dụng được phép. Hãy dùng đích cố định hoặc chỉ ánh xạ nhãn đã duyệt tới **đường dẫn cụ thể**; tránh cho người dùng tự quyết định cả nguồn template lẫn đích ghi.

## 5. Biểu thức Jinja2 trong dữ liệu không tin cậy

Một chuỗi chứa ký tự `{{ ... }}` có thể là **văn bản người dùng muốn lưu nguyên vẹn**, nhưng cũng có hình dạng của một biểu thức Jinja2. Cần phân biệt rõ **mã template mà nhà phát triển chủ động viết** và **văn bản người dùng cung cấp**.

Ví dụ dữ liệu chỉ nên được lưu theo nghĩa đen:

```yaml
---
help_text: !unsafe "Ví dụ cú pháp: {{ name }}"
```

Tag YAML `!unsafe` là một cơ chế Ansible hỗ trợ để đánh dấu giá trị **không nên bị templating trong một số luồng xử lý biến của Ansible**. Nó có ích khi người dùng thực sự muốn giữ chuỗi có dấu `{{ }}` dưới dạng nguyên văn.

Nhưng cần hiểu đúng:

- `!unsafe` **không phải** một sandbox hay hệ thống phân quyền.
- Nó **không** biến một file template `.j2` không tin cậy thành an toàn.
- Nó **không** ngăn một plugin tùy biến đọc secrets nếu plugin đó đã được cho thực thi.
- Nó **không** thay thế validation khi đưa chuỗi sang cú pháp ứng dụng, SQL, shell hoặc định dạng cấu hình khác.
- Nếu người dùng được sửa cả cách giá trị được sử dụng, họ có thể tìm đường khác để gây tác động.

Không dựa vào việc Ansible có hoặc không đánh giá lại một chuỗi trong mọi trường hợp để chứng minh bảo mật. Hành vi templating còn phụ thuộc loại biến, cách truyền dữ liệu, plugin và phiên bản. Cách bền vững là **không cho nguồn không tin cậy điều khiển mã template được thực thi**, đồng thời kiểm tra dữ liệu trước khi đưa vào các cú pháp khác.

### Jinja2 `raw` cũng không phải biện pháp phân quyền

Trong file `.j2`, có thể dùng:

```jinja2
{% raw %}
Ví dụ cho người đọc: {{ user_name }}
{% endraw %}
```

`raw` nói với Jinja2 không diễn giải biểu thức nằm trong đoạn đó của **template tin cậy**. Nó không cho phép bạn an toàn nạp một template hoàn toàn do người khác viết để thực thi trong job giữ credential production.

## 6. Plugin là mã thực thi, không đơn thuần là dữ liệu

Trong hệ sinh thái Ansible, nhiều loại plugin có thể được nạp trong quá trình xử lý playbook:

| Loại | Vai trò thường gặp | Điều cần đánh giá |
| --- | --- | --- |
| **Lookup plugin** | Đọc file, môi trường, secret/API hoặc thực hiện thao tác khác từ biểu thức | Quyền trên controller/EE, dữ liệu ngoài, tác động phụ |
| **Filter/test plugin** | Xử lý dữ liệu Jinja2 | Là mã Python được nạp; không mặc định vô hại |
| **Action plugin** | Điều phối logic ở phía controller cho task | Quyền truy cập file, secrets, kết nối, tham số |
| **Connection plugin** | Thiết lập cách trao đổi với managed host | Danh tính, khóa, host verification, đích kết nối |
| **Inventory plugin** | Tạo host/group từ nguồn tĩnh/động | Query cloud, nguồn API, tên host và biến bị điều khiển |
| **Vars plugin** | Bổ sung nguồn biến cho playbook | Nguồn dữ liệu, precedence, khả năng ghi đè |
| **Callback plugin** | Ghi nhận/trình bày kết quả job | Secrets trong output, điểm đến log/telemetry |
| **Module bên thứ ba** | Quản lý tài nguyên trên host/API | Nơi thực thi module, phạm vi thay đổi, nguồn package |

Không phải mọi thành phần này đều chạy ở cùng nơi: nhiều module Linux chạy trên managed node, còn lookup/filter/action và phần điều phối plugin thường chạy trên controller/EE. Các thiết bị mạng và module cloud có mô hình thực thi khác. **Muốn biết tác động phải tra chính module/plugin và môi trường được sử dụng**, không chỉ dựa vào tên module.

### 6.1. Rủi ro chuỗi cung ứng collections

Ví dụ playbook dùng:

```yaml
- name: Thao tác bằng module thuộc collection ngoài
  acme.platform.configure_service:
    name: example
    state: present
```

Tên `acme.platform.configure_service` là minh họa. Vì collection chứa mã, việc cài collection mới hoặc nâng phiên bản mà không kiểm tra có thể khiến job thực thi một implementation khác. Trên controller/EE có secrets và network access, một plugin độc hại hoặc bị xâm phạm có thể tạo ra hậu quả lớn.

Biện pháp:

1. Chỉ dùng collection từ nguồn được phép, xác minh publisher và cơ chế phân phối theo chính sách.
2. **Pin phiên bản** dependency và Execution Environment; review thay đổi dependency như thay đổi source code.
3. Kiểm soát `ANSIBLE_COLLECTIONS_PATH`, plugin paths, `ansible.cfg` và các đường tìm kiếm để tránh nạp mã từ vị trí không được phê duyệt.
4. Dùng FQCN để giảm nhầm tên module/plugin, nhưng **FQCN không bảo đảm nội dung mã của collection đáng tin**.
5. Kiểm soát quyền sửa artifact, image registry, runner và cách build EE; kiểm tra provenance/scan theo khả năng tổ chức.
6. Không cấp credential production cho workflow chạy mã pull request chưa được kiểm duyệt.

### 6.2. Plugin path là một ranh giới kỹ thuật

Ansible có nhiều cách phát hiện plugins/collections, bao gồm đường dẫn cấu hình và môi trường. Nếu một thư mục do người ít quyền ghi được nhưng lại nằm trong plugin search path của job production, họ có thể có cơ hội đưa mã vào quá trình thực thi.

Vì vậy kiểm tra không chỉ `requirements.yml`, mà cả:

- `ansible.cfg` được job sử dụng có xuất xứ tin cậy không?
- Có biến môi trường hoặc đường dẫn plugin nào bị người gọi job ghi đè không?
- Execution Environment có được build/push từ pipeline được kiểm duyệt không?
- Workspace chứa plugin hoặc collection có bị chia sẻ với job không tin cậy không?
- Cùng một FQCN có thể được nạp từ nguồn cũ hoặc sai nơi trong runner không?

Một job báo `ansible --version` đúng không chứng minh plugin search paths an toàn. Cần kiểm tra cấu hình hiệu lực và provenance của artifact thực thi.

## 7. Phân biệt quyền của người cung cấp dữ liệu và quyền của job

Trường hợp rất quan trọng trong CI/CD và AWX/Controller:

```text
Người A: được mở pull request, không có quyền production
Người B: có quyền phê duyệt merge hoặc release
Job prod: có Machine credential, Vault password hoặc cloud token
```

Nếu workflow production lấy playbook/template/plugin trực tiếp từ PR của A rồi chạy với secrets của job, người A có thể gây ảnh hưởng vượt quyền thông qua **mã được chạy**, dù họ không được xem trực tiếp secret trên giao diện CI.

```mermaid
flowchart TD
    PR["PR / dependency chưa tin cậy"] --> REV{"Review, policy và phiên bản cố định?"}
    REV -->|Không| TEST["Chạy thử cô lập, không cấp secrets prod"]
    REV -->|Có| MAIN["Artifact hoặc commit đã duyệt"]
    MAIN --> APPROVE{"Cổng phê duyệt production"}
    APPROVE -->|Đạt| PROD["Runner / EE có quyền production"]
    PROD --> JOB["Thực thi playbook + plugin"]
```

**Nguyên tắc:** kiểm soát **mã được phép chạy** và **dữ liệu được phép truyền vào mã đó**. Chỉ ẩn password khỏi người sửa code là chưa đủ nếu họ có thể làm job được cấp quyền chạy logic không được duyệt.

### Quyền cần giới hạn theo chức năng

| Danh tính hoặc đối tượng | Quyền nên xem xét | Rủi ro nếu quá rộng |
| --- | --- | --- |
| Người sửa playbook/role | Quyền mở PR, review, merge | Có thể đưa logic chạy với quyền prod |
| Người sửa inventory/survey | Chọn host, profile, cấu hình cho phép | Có thể mở rộng đích hoặc điều khiển template path |
| Người sửa CI workflow | Thay bước job/EE/credential injection | Có thể làm lộ secrets hoặc bỏ qua gate |
| AWX Job Template editor | Thay Project/Inventory/extra vars/credentials tùy permission | Dẫn job có quyền cao chạy trên đích ngoài phạm vi |
| Runner/Execution Environment | File, env, network, process, token | Một plugin có thể lợi dụng quyền runner |
| Managed host user/become | Quyền đọc/ghi trên máy đích | Task nhập sai dữ liệu có thể ghi file quan trọng |

Trong thiết kế mạnh, job dev không được nhận prod secrets; production release phải được gắn commit/collection/EE đã kiểm thử và phê duyệt, đồng thời quyền sửa Job Template không được rộng tới mức vô hiệu hóa chính quy trình phê duyệt.

## 8. Phân biệt lookup với module chạy trên managed host

Một lỗi tư duy phổ biến là “Ansible đang chạy `hosts: web` nên mọi file và lệnh đều được thực thi trên `web`”. Thực tế cần xét **task cụ thể**.

```yaml
---
- name: So sánh nơi thực thi
  hosts: web
  gather_facts: false

  tasks:
    - name: Đọc file trên controller
      ansible.builtin.set_fact:
        controller_content: >-
          {{ lookup('ansible.builtin.file', playbook_dir ~ '/data/banner.txt') }}

    - name: Kiểm tra file trên managed host
      ansible.builtin.stat:
        path: /etc/example-app/banner.txt
      register: remote_file

    - name: Thông báo kết quả không chứa nội dung file
      ansible.builtin.debug:
        msg: >-
          Dữ liệu controller có {{ controller_content | length }} ký tự;
          file trên host tồn tại: {{ remote_file.stat.exists }}
```

Điều kiện của ví dụ: `data/banner.txt` nằm cạnh playbook trên controller, và inventory có group `web` được phép kiểm tra. File lookup **không** tự truy cập `/etc/example-app/banner.txt` của host; task `stat` mới kiểm tra file trên host. `set_fact` lưu một bản của nội dung lookup trong biến host tương ứng; tránh đặt secret vào đó nếu không có chính sách về lưu giữ và log.

Trong một số job, Ansible có thể đánh giá lookup theo từng host trong lúc templating, và plugin được thực thi trong quá trình đó. Không suy ra rằng lookup chỉ chạy một lần cho cả playbook, hay chắc chắn có cache. Nếu lookup có tác động phụ hoặc gọi API tốn phí, thiết kế cách lấy và phân phối dữ liệu rõ ràng.

## 9. Lab an toàn: dùng allowlist, template và lookup trên localhost

Để quan sát ranh giới mà không cần SSH, root hay dữ liệu thật, ta tạo một dự án lab **riêng**, chỉ viết vào thư mục `.trust-boundary-lab` cạnh playbook. Mục tiêu là từ một input `selected_profile` chọn **một trong hai template tin cậy**; một lookup chỉ đọc dữ liệu lab cố định.

### 9.1. Cấu trúc

```text
ansible-trust-lab/
├── safe.yml
├── data/
│   └── banner.txt
└── templates/
    ├── config-baseline.j2
    └── config-hardened.j2
```

**`data/banner.txt`**

```text
Mẫu dữ liệu lab không chứa bí mật.
```

**`templates/config-baseline.j2`**

```jinja2
profile=baseline
banner={{ safe_banner }}
```

**`templates/config-hardened.j2`**

```jinja2
profile=hardened
banner={{ safe_banner }}
```

### 9.2. Playbook `safe.yml`

```yaml
---
- name: Ví dụ kiểm soát ranh giới dữ liệu và template
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    selected_profile: baseline
    allowed_profiles:
      baseline: config-baseline.j2
      hardened: config-hardened.j2
    sandbox_dir: "{{ playbook_dir }}/.trust-boundary-lab"
    lab_banner_path: "{{ playbook_dir }}/data/banner.txt"

  tasks:
    - name: Ràng buộc lựa chọn profile theo allowlist
      ansible.builtin.assert:
        that:
          - selected_profile in ['baseline', 'hardened']
        fail_msg: "selected_profile phải thuộc allowlist."

    - name: Đọc tệp dữ liệu do project tin cậy quản lý
      ansible.builtin.set_fact:
        safe_banner: "{{ lookup('ansible.builtin.file', lab_banner_path) }}"

    - name: Chuẩn bị thư mục đầu ra riêng cho lab
      ansible.builtin.file:
        path: "{{ sandbox_dir }}"
        state: directory
        mode: "0700"

    - name: Tạo file từ template đã được chọn trong allowlist
      ansible.builtin.template:
        src: "{{ allowed_profiles[selected_profile] }}"
        dest: "{{ sandbox_dir }}/service.conf"
        mode: "0600"

    - name: Kiểm tra file đã tồn tại với quyền thích hợp
      ansible.builtin.stat:
        path: "{{ sandbox_dir }}/service.conf"
      register: generated_config

    - name: Xác minh hậu điều kiện của bài lab
      ansible.builtin.assert:
        that:
          - generated_config.stat.exists
          - generated_config.stat.isreg
          - generated_config.stat.mode == '0600'
```

`src` nhận tệp **được ánh xạ từ allowlist**, không nhận đường dẫn tùy ý của người chạy. `dest` là đường dẫn cố định dưới workspace lab. `lookup('file')` chỉ đọc `data/banner.txt` do dự án kiểm soát. Bài lab không có secrets hay quyền nâng cấp.

**Lưu ý quan trọng về nguồn biến:** `selected_profile` được khai báo trong `vars`, trong khi Ansible có quy tắc ưu tiên biến phức tạp và một số nguồn như extra vars có độ ưu tiên cao. Người chạy có thể thử ghi đè `selected_profile` bằng `-e`. Tính an toàn trong ví dụ đến từ **phép kiểm allowlist và không cho input tự chọn path**, không phải từ giả định khai báo dưới `vars` là bất biến. Trong hệ thống thật, người có quyền sửa toàn bộ playbook còn có thể sửa chính `allowed_profiles`, nên cần bảo vệ source code.

### 9.3. Chạy kiểm tra

```bash
# Kiểm tra cú pháp, không ghi ra host
ansible-playbook -i localhost, safe.yml --syntax-check

# Chọn profile hợp lệ
ansible-playbook -i localhost, safe.yml -e selected_profile=baseline

# Thử profile hợp lệ còn lại
ansible-playbook -i localhost, safe.yml -e selected_profile=hardened

# Thử giá trị ngoài allowlist: playbook phải dừng trước task tạo file
ansible-playbook -i localhost, safe.yml -e selected_profile=unknown
```

Sau hai lần chạy hợp lệ, xem nội dung `.trust-boundary-lab/service.conf` nếu muốn. Với lần chạy có `unknown`, task `assert` phải thất bại và các task sau không được chạy; **tệp từ những lần chạy hợp lệ trước đó vẫn có thể tồn tại**, không nên nhầm việc file còn tồn tại với việc task tạo file đã chạy trong lần không hợp lệ.

Chỉ dùng thư mục test được kiểm soát và dữ liệu giả. Nếu muốn dọn artifact, xóa riêng `.trust-boundary-lab` sau khi xác định đúng đường dẫn; không dùng task xóa đệ quy trên đường dẫn có thể bị ghi đè từ đầu vào không tin cậy.

### Bài lab này chứng minh gì và không chứng minh gì?

**Chứng minh được:** selected profile nằm trong danh sách cho phép, template source không lấy trực tiếp đường dẫn do người dùng cung cấp, quyền file đầu ra được kiểm tra và lookup đọc file controller.

**Chưa chứng minh được:** plugin/collection chưa được kiểm toán có an toàn không; pipeline có bảo vệ Git không; không ai khác có quyền sửa workspace không; dữ liệu ứng dụng có an toàn trong mọi định dạng không; job production có quyền tối thiểu không. Đó là các tầng cần kiểm tra riêng.

## 10. Khi cần chạy lệnh: tránh shell nếu có thể

Một task dùng `ansible.builtin.shell` với nội dung ghép chuỗi từ input chưa kiểm tra có thể dẫn đến command injection trên **managed host**. Một lookup `pipe` với chuỗi tương tự lại có thể thực thi trên **controller**. Cả hai đều cần thiết kế phòng vệ, nhưng phạm vi ảnh hưởng khác nhau.

Ví dụ **không khuyến nghị**:

```yaml
# Anti-pattern: đối số được ghép vào shell command.
- name: Kiểm tra file theo input chưa tin cậy
  ansible.builtin.shell: "test -f {{ user_path }}"
  changed_when: false
```

Giải pháp tốt nhất khi chỉ cần biết file có tồn tại là module `stat`:

```yaml
- name: Kiểm tra file cụ thể mà role sở hữu
  ansible.builtin.stat:
    path: /etc/example-app/service.conf
  register: service_conf
```

Nếu bắt buộc gọi chương trình ngoài, có thể sử dụng `ansible.builtin.command` với `argv` để truyền các tham số **tách biệt**, không thông qua shell:

```yaml
- name: Gọi chương trình với đối số đã kiểm tra
  ansible.builtin.command:
    argv:
      - /usr/bin/stat
      - --
      - /etc/example-app/service.conf
  changed_when: false
```

Tuy nhiên, dùng `argv` chỉ loại bỏ lớp diễn giải của shell; nó không chứng minh **đường dẫn, hành động và chương trình được chọn** đã được cấp phép. Một chương trình vẫn có thể diễn giải input thành option hoặc cú pháp riêng. Với đường dẫn do người dùng điều khiển, hãy giới hạn vùng file được phép và kiểm tra input thay vì chỉ dựa vào quoting.

## 11. Secrets, Vault và việc rò rỉ qua template hoặc callback

Ansible Vault bảo vệ **nội dung đã mã hóa khi lưu trữ**. Khi playbook cần dùng mật khẩu DB trong template, Ansible phải giải mã giá trị đó:

```jinja2
# templates/app.env.j2
APP_DB_USER={{ app_db_user }}
APP_DB_PASSWORD={{ app_db_password }}
```

Task:

```yaml
- name: Tạo tệp cấu hình có bí mật trên managed host
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/example-app/app.env
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
  diff: false
```

Điểm cần hiểu:

- Nội dung có thể là bản rõ trên controller trong quá trình render và ở **file đích trên managed host**.
- `no_log: true` hạn chế đầu ra nhạy cảm của task trong cơ chế log thông thường; nó **không mã hóa file đích** và không phải lớp bảo vệ tuyệt đối trước plugin/tiến trình độc hại.
- `diff: false` giảm nguy cơ in thay đổi bí mật khi chạy `--diff`.
- Quyền file `0600` hạn chế người đọc file nếu mô hình user phù hợp; phải xác định ứng dụng có quyền đọc cần thiết.
- Callback hoặc logger bên ngoài có thể có cơ chế ghi dữ liệu riêng; cần kiểm duyệt và giới hạn quyền của chúng.

### Plugin độc hại có thể làm gì?

Một plugin được nạp và cho chạy với quyền của controller/EE có thể có cơ hội truy cập file, biến môi trường hoặc kết nối mạng mà tiến trình được phép dùng. Không phải cứ gọi `lookup` là plugin độc hại, nhưng **việc nạp mã không tin cậy vào job đang giữ prod secrets là vượt ranh giới tin cậy**.

Vì thế phải đồng thời bảo vệ:

1. **Nguồn mã:** playbook, roles, templates, collections, `ansible.cfg`, plugin paths.
2. **Môi trường:** runner/EE được cô lập, không chứa bí mật của môi trường không liên quan.
3. **Đầu vào:** inventory, extra vars, surveys, API data có validation phù hợp.
4. **Đầu ra:** stdout, callback, artifacts, file đích và backup.
5. **Quyền triển khai:** ai được launch job, sửa workflow, gắn credential hoặc đổi inventory.

## 12. Chuỗi cung ứng và CI: khi nào một PR được phép dùng secrets?

Giả sử nhóm dùng GitHub Actions hoặc AWX Controller. Một PR từ nhánh không tin cậy có thể thay đổi:

- `roles/example/tasks/main.yml`
- `templates/app.env.j2`
- `requirements.yml` thêm một collection mới
- `ansible.cfg` hoặc đường dẫn plugin
- script sinh inventory hoặc bước workflow triển khai

Không nên chạy phiên bản PR đó trong job đã được cấp mật khẩu Vault production, SSH key prod hay cloud token mạnh. Việc “chỉ chạy `--syntax-check`” hoặc “chỉ chạy Molecule” cũng có thể liên quan đến việc Ansible nạp plugin/config tùy quá trình, nên các công việc đối với mã chưa tin cậy cần chạy trong môi trường **không được cấp prod secrets**, với quyền file/mạng giới hạn.

Quy trình đề xuất:

```mermaid
flowchart TD
    A["PR / input ngoài vùng tin cậy"] --> B["Lint, test, review trong runner cô lập"]
    B --> C{"Mã, template, dependencies đạt?"}
    C -->|Không| X["Từ chối hoặc sửa"]
    C -->|Có| D["Merge vào branch được bảo vệ"]
    D --> E["Build/pin Execution Environment + collections"]
    E --> F["Phê duyệt release, inventory, đích và artifact"]
    F --> G["Job prod nhận riêng credentials cần thiết"]
    G --> H["Canary, health checks, rollout và audit"]
```

**Điểm kiểm soát quan trọng:** quyền của người sửa workflow và người có thể gắn secrets vào job cũng cần được bảo vệ. Cấm người xem secret trực tiếp nhưng cho họ toàn quyền sửa mã được job production chạy thì không tạo được phân tách tin cậy đáng kể.

### Checklist review dependency mới

| Câu hỏi | Hướng đánh giá |
| --- | --- |
| Collection/plugin có thực sự cần? | Ưu tiên `ansible.builtin` hoặc dependency đã duyệt khi đáp ứng yêu cầu. |
| Ai phát hành và nguồn ở đâu? | Xác minh nguồn và quy trình phát hành phù hợp. |
| Phiên bản có cố định? | Pin version, kiểm tra thay đổi khi nâng cấp. |
| Plugin chạy ở đâu? | Controller/EE hay managed node/API; có thể đọc secrets nào? |
| Có tác động phụ không? | Ghi file, network call, sửa resource, callback đưa dữ liệu đi nơi khác. |
| Có thể chọn plugin bằng dữ liệu người dùng? | Không cho nguồn thấp quyền điều khiển plugin name/path trực tiếp. |
| EE có nhiều quyền hơn nhu cầu? | Tách dev/staging/prod, giới hạn IAM, SSH và egress. |
| Có test và log đủ an toàn? | Test logic bằng dữ liệu giả, không xuất secrets vào artifact. |

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Rủi ro | Phương án tốt hơn |
| --- | --- | --- |
| “YAML hợp lệ nên dữ liệu an toàn” | YAML vẫn chứa string dùng làm lệnh/path/biểu thức | Validate hợp đồng dữ liệu và nơi tiêu thụ. |
| Cho survey chọn `template_src` hoặc `dest` tùy ý | Người gọi có thể hướng đọc/ghi ngoài phạm vi role | Dùng profile allowlist ánh xạ nguồn/đích cố định. |
| Nối biến vào `shell` hoặc `lookup('pipe')` | Command injection trên host hoặc controller | Dùng module chuyên biệt, `command.argv`, kiểm tra đối số. |
| In tất cả `hostvars` hoặc environment để debug | Có thể lộ secrets hoặc metadata nhạy cảm | In trường ít nhạy cảm, dùng `no_log` phù hợp. |
| Coi Ansible Vault là sandbox của plugin | Plugin chạy sau giải mã có thể thấy dữ liệu theo quyền job | Bảo vệ mã nguồn/plugin và quyền EE. |
| Dùng `!unsafe` để “tin cậy hóa” template bên ngoài | Vẫn là mã không được duyệt nếu nạp template/plugin đó | Không cho template/collection không tin cậy chạy trong job có secrets. |
| Chỉ pin FQCN, không kiểm tra nguồn collection | Cùng tên không chứng minh mã được phát hành an toàn | Pin artifact/version/provenance và bảo vệ paths. |
| Chạy PR không review trên runner có prod credentials | Mã không tin cậy chạy ở quyền cao | Tách runner test và runner release, bảo vệ approvals. |
| Tắt host-key verification để chạy nhanh | Tăng nguy cơ kết nối tới đích không đúng | Quản lý SSH host keys theo chính sách. |
| Cho extra vars tùy ý ghi đè biến điều khiển bảo mật | Người gọi có thể nới phạm vi nguồn/đích | Cố định cấu hình nhạy cảm trong mã được bảo vệ; giới hạn input. |
| Tin `--check` hoặc lint là bài kiểm tra an ninh đầy đủ | Không đánh giá được toàn bộ tác động runtime/plugin | Review threat model, kiểm thử môi trường và quyền thật. |
| Bật `--diff` cho file có secret | Bản rõ có thể đi vào CI output | Dùng `diff: false`, `no_log: true` và log policy. |

## 14. Quy trình đánh giá ranh giới tin cậy cho một role

Khi review role mới hoặc một collection được đưa vào CI, hãy đi theo trình tự:

1. **Liệt kê entry points:** `vars`, `group_vars`, `host_vars`, `extra vars`, survey, dynamic inventory, API, file bên ngoài.
2. **Đánh dấu nơi diễn giải:** `lookup`, `query`, `filter`, `.j2`, `include_tasks`, `template src`, `shell`, `command`, `uri`, callback và các plugin đặc thù.
3. **Phân loại đầu vào:** do code tin cậy sở hữu, do người dùng nhập, do API bên ngoài trả về hay là secret được cấp phát.
4. **Xác định nơi thực thi:** controller/EE, managed host, dịch vụ cloud hoặc thiết bị mạng; nắm quyền filesystem, network, process và credential ở mỗi nơi.
5. **Khoanh phạm vi dữ liệu:** allowlist giá trị, host group, profile, path và module; tránh input tùy ý chọn file/lệnh/plugin.
6. **Kiểm tra outputs và side effects:** stdout, log CI, callback, file render, file tạm, backup, tác động lên host.
7. **Kiểm tra nguồn plugin/dependencies:** pin versions và kiểm tra môi trường load plugin; FQCN chỉ giúp định danh, không phải giấy chứng nhận an toàn.
8. **Thử tình huống lỗi:** input ngoài allowlist, giá trị thiếu, dấu xuống dòng, đường dẫn sai, plugin không có quyền, secret không được cấp.
9. **Kiểm tra phân quyền thực:** ai sửa được Project, Job Template, runner, inventory, EE, credentials; đảm bảo PR không tin cậy không chạy với production secrets.
10. **Lưu bằng chứng và chủ sở hữu:** người phê duyệt, release/commit, phiên bản collection, scope host, job run và kết quả test, không kèm bí mật bản rõ.

### Mẫu threat model ngắn

| Nguồn | Biểu thức/tác vụ | Chạy ở đâu | Quyền liên quan | Kiểm soát chính |
| --- | --- | --- | --- | --- |
| Inventory từ SCM | `selected_profile` → template src | Controller render, host nhận file | Read repo, write file đích | Allowlist và branch review |
| AWX survey | Đầu vào đường dẫn | Controller/host tùy task | Quyền job và `become` | Không cho path tùy ý; mapping cố định |
| File trên controller | `lookup('file')` | Controller/EE | Filesystem của runner | Đường dẫn cố định và permission |
| Environment của job | `lookup('env')` | Controller/EE | Secrets/environment cấp cho job | Secrets tối thiểu, tách runner |
| Chuỗi lệnh | `lookup('pipe')` | Controller/EE | Process/network/file | Tránh shell, không ghép input |
| Collection mới | Filter/action/lookup plugin | Controller/EE hoặc theo plugin | Mã và credentials job | Pin/review/provenance |
| Vault value | Jinja2 `template` | Render trên controller, file trên host | Vault key, file đích, logs | `no_log`, `diff: false`, quyền file |

## 15. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Trong playbook có `hosts: db` và `lookup('ansible.builtin.file', '/path/to/data')`. File được đọc trên máy database hay trên controller?

> **Trả lời:** Lookup file đọc từ phía controller/EE theo đường dẫn mà job thấy. Muốn đọc file trên máy database, cần dùng module thực thi trên managed node như `slurp` hoặc một thao tác phù hợp.

**Câu 2.** Người vận hành mã hóa `db_password` bằng Vault. Một PR chưa review được phép thêm filter plugin và chạy trong job có Vault credential production. Có ranh giới tin cậy bị vượt qua không?

> **Trả lời:** Có. Mã plugin không tin cậy được chạy trong môi trường có khả năng tiếp cận dữ liệu nhạy cảm sau giải mã. Cần chạy PR trong môi trường cô lập không có production secrets và chỉ phát hành mã đã review.

**Câu 3.** Một AWX survey cho phép người dùng nhập `template_src` rồi Job Template dùng biến đó làm `src`. Làm sao hạn chế phạm vi?

> **Trả lời:** Không cho nhập path tùy ý. Survey chỉ nhận nhãn trong allowlist, ví dụ `baseline` hoặc `hardened`; playbook ánh xạ nhãn sang template cố định trong mã được bảo vệ.

**Câu 4.** Vì sao `no_log: true` không đủ nếu người ít quyền có thể sửa toàn bộ playbook đang chạy dưới Machine/Vault credential production?

> **Trả lời:** Vì người đó có thể thay đổi cách dùng bí mật hoặc thêm task/plugin khác. `no_log` chỉ hạn chế một phần đầu ra của task đã đánh dấu, không phải cơ chế ngăn mã không tin cậy chạy.

**Câu 5.** `!unsafe` có công dụng gì? Nó có làm file `.j2` do bên ngoài gửi trở thành an toàn không?

> **Trả lời:** `!unsafe` giúp giữ một số chuỗi biến ở dạng literal thay vì bị Ansible templating. Nó không sandbox template/plugin và không thay thế kiểm duyệt nguồn mã.

**Câu 6.** Một role ghép `user_path` vào `ansible.builtin.shell`. Thay bằng `ansible.builtin.command.argv` đã đủ chưa?

> **Trả lời:** `argv` giúp tránh diễn giải shell, nhưng vẫn cần kiểm tra rằng chương trình, các đối số và đường dẫn nằm trong phạm vi được phép. Nếu chỉ kiểm tra file, ưu tiên module `stat`.

**Câu 7.** Collection được gọi bằng FQCN và đã khai báo phiên bản. Có cần bảo vệ đường dẫn plugin/Execution Environment không?

> **Trả lời:** Có. FQCN và version chỉ giúp định danh; vẫn cần bảo vệ nguồn artifact, dependency, EE, `ansible.cfg`, plugin search path và quyền cập nhật chúng.

**Câu 8.** Một callback plugin ghi toàn bộ kết quả task vào hệ thống log bên ngoài. Vì sao phải review cả callback, dù role chính chỉ cài package?

> **Trả lời:** Callback có thể tiếp nhận dữ liệu task và gửi sang nơi khác; kết quả task đôi khi chứa tham số hoặc thông tin nhạy cảm. Nơi nhận, quyền và chính sách lưu giữ logs là một ranh giới tin cậy riêng.

**Câu 9.** Dynamic inventory lấy `Role` từ cloud tag rồi dùng giá trị này chọn tên plugin hoặc tệp template tùy ý. Điểm rủi ro ở đâu?

> **Trả lời:** Người sửa tag có thể tác động đến quyết định thực thi có quyền cao hơn. Tag nên được coi là dữ liệu và được ánh xạ qua allowlist hoặc mapping tin cậy trước khi dùng chọn hành vi.

## 16. Những nguyên tắc cần ghi nhớ

1. **Không đồng nhất dữ liệu và mã:** YAML, inventory và template có thể chứa biểu thức được diễn giải trong quá trình Ansible chạy.
2. **Lookup và nhiều plugin chạy ở controller/EE:** file, biến môi trường, mạng và credentials ở đó là tài sản phải bảo vệ.
3. **Nguồn không tin cậy chỉ nên chọn dữ liệu trong hợp đồng đã duyệt**, không chọn lệnh, file, template path, plugin hay credential tùy ý.
4. **Jinja2 không thay hệ thống validation:** kiểm tra kiểu, allowlist, cấu trúc và escaping cho đúng định dạng đầu ra.
5. **`!unsafe`, FQCN, `no_log` và Vault là các lớp hỗ trợ có phạm vi giới hạn**, không phải sandbox hoặc IAM.
6. **An toàn của plugin phụ thuộc chuỗi cung ứng:** source code, version, môi trường thực thi, plugin paths và quyền sửa artifacts đều cần review.
7. **Bảo vệ CI/AWX từ mã nguồn đến credential:** không cho pull request chưa được tin cậy chạy trong môi trường có quyền production.
8. **Luôn xét cả đầu ra và tác động phụ:** log, callback, diff, file tạm, host đích và hệ thống bên ngoài đều có thể nhận dữ liệu sau khi giải mã.

Tài liệu tham khảo: [Ansible — Lookups](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_lookups.html), [Ansible — Working with plugins](https://docs.ansible.com/ansible/latest/plugins/plugins.html), [Ansible — Templating with Jinja2](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_templating.html), [Ansible — Advanced playbook syntax](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_advanced_syntax.html), [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html), [Ansible — Variable precedence](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html).
